"""
Reshadow-Omega V2 全量自动化测试（覆盖 CUDA/RTX 4060 与 CPU）：
  1. V2 神经网络主干（RMSNorm + QK-Norm + SwiGLU + DeckAttentionPool + SemanticBeliefV2 + ActionSetAttention）
  2. 不对称特权 Critic（PrivilegedValueHead）与 HL-Gauss 分布辅助头梯度验证
  3. RNETv212 导出字节契约校验
  4. HybridMuonAdamW + ModelEma + learnability_weights
  5. OTRAJ004 读写契约 + GAE 归属 + 纯在线 PPO（含非在线行物理隔离）+ R-NaD EMA 磁体
  6. 跨代快照池集成蒸馏（distill_snapshot_pool）
  7. PFSP 优先虚拟自博弈对手池（pfsp_league）
"""

from __future__ import annotations

import json
import os
import struct
import tempfile
import unittest

import numpy as np
import torch

from distill_snapshot_pool import distill_step
from omega_core import (
    ACT_FEAT_DIM,
    FEAT_DIM,
    MAX_ACTIONS,
    MAX_TOKENS,
    ReshadowOmegaModel,
    hl_gauss_targets,
)
from omega_optim import HybridMuonAdamW, ModelEma, learnability_weights
from pfsp_league import PfspLeague
from train_policy_ppo import (
    _step_dtype,
    compute_gae_advantages,
    load_otraj004_dataset,
    ppo_train_epoch,
    write_otraj004_records,
)


def make_synthetic_ast_bank(num_cards: int = 16) -> dict:
    cards = []
    for i in range(num_cards):
        cards.append(
            {
                "index": i,
                "cardId": 10000 + i,
                "name": f"Card_{i}",
                "clan": "中立" if i % 4 == 0 else "精灵",
                "clanIdx": 0 if i % 4 == 0 else 1,
                "kindIdx": 0,
                "baseCost": (i % 7) + 1,
                "baseAtk": (i % 5) + 1,
                "baseLife": (i % 5) + 2,
                "isToken": i == num_cards - 1,
                "paceRole": 0.5,
                "burstRole": 0.0,
                "tokens": [{"typeId": 2 + (i % 5), "depth": 1, "parentIdx": 0, "value": float(i % 4)}],
                "orderedRules": f"(cost={(i % 7) + 1}) fanfare deal {i % 3 + 1}",
                "ruleDescription": f"deal {i % 3 + 1}",
            }
        )
    return {
        "poolId": "v2-test",
        "clans": ["中立", "精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者"],
        "tokenVocab": {"PAD": 0, "UNK": 1, "T2": 2, "T3": 3, "T4": 4, "T5": 5, "T6": 6},
        "cards": cards,
    }


def make_synthetic_batch(bsz: int, num_cards: int, device: torch.device) -> dict:
    card_indices = torch.full((bsz, MAX_TOKENS), -1, dtype=torch.long, device=device)
    card_indices[:, 3:10] = torch.randint(0, num_cards - 1, (bsz, 7), device=device)
    pad_mask = torch.ones((bsz, MAX_TOKENS), dtype=torch.bool, device=device)
    pad_mask[:, :12] = False
    entity_feats = torch.randn((bsz, MAX_TOKENS, FEAT_DIM), device=device) * 0.2
    entity_feats[:, 0, 24] = 0.0
    entity_feats[:, 10:12, 0] = 5.0  # hidden opponent hand slots
    own_deck_bag = torch.zeros((bsz, num_cards), device=device)
    own_deck_bag[:, :8] = 2.0
    obs_opp_bag = torch.zeros((bsz, num_cards), device=device)
    obs_opp_bag[:, :4] = 1.0
    opp_clan_idx = torch.ones((bsz,), dtype=torch.long, device=device)
    act_kinds = torch.randint(0, 6, (bsz, MAX_ACTIONS), device=device)
    act_src = torch.randint(0, 10, (bsz, MAX_ACTIONS), device=device)
    act_dst = torch.randint(0, 10, (bsz, MAX_ACTIONS), device=device)
    act_feats = torch.randn((bsz, MAX_ACTIONS, ACT_FEAT_DIM), device=device) * 0.2
    legal_mask = torch.zeros((bsz, MAX_ACTIONS), dtype=torch.bool, device=device)
    legal_mask[:, :8] = True
    return {
        "card_indices": card_indices,
        "pad_mask": pad_mask,
        "entity_feats": entity_feats,
        "own_deck_bag": own_deck_bag,
        "obs_opp_bag": obs_opp_bag,
        "opp_clan_idx": opp_clan_idx,
        "act_kinds": act_kinds,
        "act_src": act_src,
        "act_dst": act_dst,
        "act_feats": act_feats,
        "legal_mask": legal_mask,
    }


class TestOmegaV2Upgrades(unittest.TestCase):
    def setUp(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.num_cards = 16
        self.ast_bank = make_synthetic_ast_bank(self.num_cards)

    def test_v2_model_forward_heads_and_rnetv212_export(self):
        self.assertEqual(ACT_FEAT_DIM, 28)
        model = ReshadowOmegaModel(self.ast_bank, d_model=64, n_heads=4, n_layers=2, arch_version=2).to(self.device)
        batch = make_synthetic_batch(4, self.num_cards, self.device)
        pol_l, wdl_l, wdl_p, d_post_l, d_post, slot_l, aux_p, critic = model(
            batch["card_indices"],
            batch["pad_mask"],
            batch["entity_feats"],
            batch["own_deck_bag"],
            batch["obs_opp_bag"],
            batch["opp_clan_idx"],
            batch["act_kinds"],
            batch["act_src"],
            batch["act_dst"],
            batch["act_feats"],
            batch["legal_mask"],
            training_mode=True,
            return_context=True,
        )
        self.assertEqual(pol_l.shape, (4, MAX_ACTIONS))
        self.assertEqual(wdl_l.shape, (4, 3))
        self.assertTrue(torch.allclose(wdl_p.sum(dim=-1), torch.ones(4, device=self.device), atol=1e-5))

        true_hid = torch.zeros((4, self.num_cards), device=self.device)
        true_hid[:, 4:8] = 1.0
        priv_wdl = model.compute_privileged_wdl(true_hid, context=critic)
        m_log, r_log = model.compute_hl_gauss_logits(critic)
        self.assertEqual(priv_wdl.shape, (4, 3))
        self.assertEqual(m_log.shape, (4, 15))
        self.assertEqual(r_log.shape, (4, 15))

        loss = pol_l[:, :8].mean() + wdl_l.mean() + priv_wdl.mean() + m_log.mean() + r_log.mean() + aux_p.mean()
        loss.backward()
        self.assertIsNotNone(model.action_attn.gate.grad)
        self.assertIsNotNone(model.deck_pool.queries.grad)

        with tempfile.TemporaryDirectory() as td:
            out_rnet = os.path.join(td, "v2.rnet")
            model.export_rnet(out_rnet)
            with open(out_rnet, "rb") as f:
                magic = f.read(8)
                hdr = struct.unpack("<iiiiiiiiii", f.read(40))
            self.assertEqual(magic, b"RNETv220")
            self.assertEqual(hdr[0], self.num_cards)
            self.assertEqual(hdr[5], ACT_FEAT_DIM)

    def test_muon_ema_otraj004_ppo_and_distillation(self):
        model = ReshadowOmegaModel(self.ast_bank, d_model=64, n_heads=4, n_layers=2, arch_version=2).to(self.device)
        opt = HybridMuonAdamW(model, lr_adam=3e-4, lr_muon=3e-3)
        self.assertGreater(opt.muon_param_count, 0)
        self.assertGreater(opt.adam_param_count, 0)
        ema = ModelEma(model, decay=0.99)

        dt = _step_dtype(self.num_cards)
        recs = np.zeros(12, dtype=dt)
        for i in range(12):
            recs[i]["episode_id"] = 100 + (i // 4)
            recs[i]["player"] = i % 2
            recs[i]["turn"] = 1 + (i % 4)
            recs[i]["phase_flag"] = 0
            # 前 10 行是在线策略行，最后 2 行模拟非在线教师行（必须被 PPO ratio 隔离）
            recs[i]["is_online"] = 1 if i < 10 else 0
            recs[i]["outcome_valid"] = 1
            recs[i]["wdl_label"] = 2 if (i % 2 == 0) else 0
            recs[i]["opp_clan"] = 1
            recs[i]["action_count"] = 6
            recs[i]["chosen_local"] = i % 6
            recs[i]["old_logp"] = -1.79
            recs[i]["old_v"] = 0.5
            recs[i]["terminal_reward"] = 1.0 if (i % 2 == 0) else 0.0
            recs[i]["card_indices"][:] = -1
            recs[i]["card_indices"][3:8] = np.arange(5)
            recs[i]["pad_mask"][:] = 1
            recs[i]["pad_mask"][:8] = 0
            recs[i]["own_deck_bag"][:6] = 2
            recs[i]["obs_opp_bag"][:3] = 1
            recs[i]["legal_mask"][:6] = 1
            recs[i]["true_opp_hid_bag"][3:7] = 1

        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "test.otraj004")
            write_otraj004_records(path, self.num_cards, recs, fingerprint="v2-unit-test")
            ds = load_otraj004_dataset([path], self.num_cards)
            self.assertEqual(ds["num_steps"], 12)
            self.assertEqual(ds["online_steps"], 10)

            t = ds["tensors"]
            adv, ret = compute_gae_advantages(
                t["episode_id"], t["player"], t["old_v"], t["terminal_reward"], t["outcome_valid"]
            )
            stats = ppo_train_epoch(model, ema, opt, t, adv, ret, self.device, batch_size=6)
            self.assertTrue(np.isfinite(stats["loss"]))
            self.assertGreater(ema.num_updates, 0)

            # 快照池集成蒸馏验证
            teacher1 = ReshadowOmegaModel(self.ast_bank, d_model=64, n_heads=4, n_layers=2, arch_version=2).to(self.device).eval()
            teacher2 = ReshadowOmegaModel(self.ast_bank, d_model=64, n_heads=4, n_layers=2, arch_version=2).to(self.device).eval()
            batch = make_synthetic_batch(4, self.num_cards, self.device)
            d_stats = distill_step(model, [teacher1, teacher2], batch, opt, ema=ema)
            self.assertTrue(np.isfinite(d_stats["loss"]))

    def test_pfsp_league_and_learnability_weights(self):
        w = learnability_weights(torch.tensor([0.05, 0.50, 0.95]))
        self.assertGreater(float(w[1]), float(w[0]) * 5.0)
        self.assertAlmostEqual(float(w.mean()), 1.0, places=4)

        league = PfspLeague(power=2.0, min_prob_floor=0.05)
        league.register("easy", "easy.pt", role="historical", step=1)
        league.register("hard", "hard.pt", role="historical", step=2)
        for _ in range(10):
            league.record_result("easy", 1.0)
            league.record_result("hard", 0.0)
        probs = league.sampling_probabilities()
        self.assertGreater(probs["hard"], probs["easy"] * 5.0)

    def test_227_gae_offline_isolation_and_dropout_free_ppo_forward(self):
        # 227 P1-4 永久回归：同局同玩家插入离线行并翻转离线行奖励，在线行优势不得有任何变化
        ep = torch.tensor([1, 1, 2, 2], dtype=torch.long)
        pl = torch.tensor([0, 0, 0, 0], dtype=torch.long)
        ov = torch.tensor([0.5, 0.5, 0.5, 0.5], dtype=torch.float32)
        ok = torch.tensor([True, True, True, True], dtype=torch.bool)
        is_on = torch.tensor([True, False, True, True], dtype=torch.bool)

        rew_a = torch.tensor([0.0, 0.0, 0.0, 1.0], dtype=torch.float32)
        rew_b = torch.tensor([0.0, 1.0, 0.0, 1.0], dtype=torch.float32)
        adv_a, _ = compute_gae_advantages(ep, pl, ov, rew_a, ok, is_online=is_on)
        adv_b, _ = compute_gae_advantages(ep, pl, ov, rew_b, ok, is_online=is_on)
        self.assertTrue(torch.allclose(adv_a[is_on], adv_b[is_on], atol=1e-7))
        self.assertEqual(float(adv_a[1]), 0.0)
        self.assertEqual(float(adv_b[1]), 0.0)

        # 227 §1 永久回归：apply_id_dropout=False 时 training_mode=True 策略 logits 完全确定可复现，且辅助头有梯度
        model = ReshadowOmegaModel(self.ast_bank, d_model=64, n_heads=4, n_layers=2, arch_version=2).to(self.device)
        batch = make_synthetic_batch(4, self.num_cards, self.device)
        p1, _, _, _, _, _, aux1 = model(
            batch["card_indices"], batch["pad_mask"], batch["entity_feats"],
            batch["own_deck_bag"], batch["obs_opp_bag"], batch["opp_clan_idx"],
            batch["act_kinds"], batch["act_src"], batch["act_dst"], batch["act_feats"],
            batch["legal_mask"], training_mode=True, apply_id_dropout=False,
        )
        p2, _, _, _, _, _, aux2 = model(
            batch["card_indices"], batch["pad_mask"], batch["entity_feats"],
            batch["own_deck_bag"], batch["obs_opp_bag"], batch["opp_clan_idx"],
            batch["act_kinds"], batch["act_src"], batch["act_dst"], batch["act_feats"],
            batch["legal_mask"], training_mode=True, apply_id_dropout=False,
        )
        self.assertTrue(torch.allclose(p1, p2, atol=1e-6))
        (aux1.mean() + p1[:, :8].mean()).backward()
        self.assertIsNotNone(model.aux_head[0].weight.grad)


if __name__ == "__main__":
    unittest.main()
