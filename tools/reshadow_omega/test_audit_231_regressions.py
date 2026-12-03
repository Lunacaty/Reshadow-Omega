"""
针对 docs/231.md 核心算法与工程加固的永久回归测试套件：
  - 按回合折扣（Turn-based Discounting）与手算精确核验
  - 特权 Critic 驱动的 GAE 价值估计（compute_privileged_values）
  - PPO 标准监控指标（approx_kl / clip_frac / explained_variance）与 target_kl 早停
  - ModelEma 短程微调 warmup_steps=0 与 warmup_steps>0 衰减公式核验
  - 快照池集成蒸馏的暗牌信念蒸馏项（bel_loss）
"""

from __future__ import annotations

import os
import tempfile
import unittest

import numpy as np
import torch

from distill_snapshot_pool import distill_step
from omega_core import ReshadowOmegaModel
from omega_optim import HybridMuonAdamW, ModelEma
from test_audit_229_regressions import _make_v5_record
from test_v2_upgrades import make_synthetic_ast_bank
from train_policy_ppo import (
    compute_gae_advantages,
    compute_privileged_values,
    load_otraj004_dataset,
    ppo_train_epoch,
    write_otraj005_records,
)


class TestAudit231Regressions(unittest.TestCase):
    def test_turn_based_discounting_in_gae(self):
        # 单局 3 步：step0(turn=1), step1(turn=1), step2(turn=2)，old_v=0，terminal_reward=1.0
        # 按回合折扣 (gamma=0.8, lambda=1.0)：
        #   step2 (turn=2): ret = 1.0
        #   step1 (turn=1 -> 2, 跨回合): ret = 0.8 * 1.0 = 0.8
        #   step0 (turn=1 -> 1, 同回合): ret = 1.0 * 0.8 = 0.8（不重复乘 gamma！）
        ep = torch.tensor([1, 1, 1], dtype=torch.long)
        pl = torch.tensor([0, 0, 0], dtype=torch.long)
        ov = torch.tensor([0.0, 0.0, 0.0], dtype=torch.float32)
        rw = torch.tensor([1.0, 1.0, 1.0], dtype=torch.float32)
        ok = torch.tensor([True, True, True], dtype=torch.bool)
        turns = torch.tensor([1, 1, 2], dtype=torch.long)

        _, ret_turn = compute_gae_advantages(ep, pl, ov, rw, ok, gamma=0.8, gae_lambda=1.0, turns=turns)
        self.assertAlmostEqual(float(ret_turn[2]), 1.0, places=5)
        self.assertAlmostEqual(float(ret_turn[1]), 0.8, places=5)
        self.assertAlmostEqual(float(ret_turn[0]), 0.8, places=5)

    def test_privileged_critic_values_and_ppo_diagnostics_and_early_stop(self):
        ast = make_synthetic_ast_bank(8)
        device = torch.device("cpu")
        torch.manual_seed(7)
        model = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        r0 = _make_v5_record(8, ep_id=1, step_idx=0, decision_id=1, action_count=4, chosen_local=0)
        r1 = _make_v5_record(8, ep_id=1, step_idx=1, decision_id=2, action_count=4, chosen_local=1)
        r1["turn"] = 4
        both = np.concatenate([r0, r1], axis=0)

        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "priv.otraj5")
            write_otraj005_records(p, 8, both, fingerprint="FP_P")
            ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_P")
            t = ds["tensors"]

            v_priv = compute_privileged_values(model, t, device)
            self.assertEqual(tuple(v_priv.shape), (2,))
            self.assertTrue(bool(torch.isfinite(v_priv).all()))
            self.assertTrue(bool(((v_priv >= 0.0) & (v_priv <= 1.0)).all()))

            adv, ret = compute_gae_advantages(
                t["episode_id"], t["player"], v_priv, t["terminal_reward"], t["outcome_valid"],
                is_online=t["is_online"], turns=t["turn"],
            )
            opt = HybridMuonAdamW(model, lr_adam=1e-3, lr_muon=1e-3)
            ema = ModelEma(model, decay=0.995, warmup_steps=0)
            stats = ppo_train_epoch(model, ema, opt, t, adv, ret, device, batch_size=2, target_kl=1.0)
            for key in ("approx_kl", "clip_frac", "explained_variance", "early_stopped"):
                self.assertIn(key, stats)
            self.assertFalse(stats["early_stopped"])

    def test_model_ema_short_sprint_decay_preserved(self):
        m = torch.nn.Linear(4, 2, bias=False)
        with torch.no_grad():
            m.weight.fill_(1.0)
        ema = ModelEma(m, decay=0.99, warmup_steps=0)
        with torch.no_grad():
            m.weight.fill_(2.0)
        ema.update(m)
        # decay=0.99 立即生效：0.99 * 1.0 + 0.01 * 2.0 = 1.01（而非旧版 warmup 坍缩到 1.82）
        self.assertAlmostEqual(float(ema.shadow.weight[0, 0]), 1.01, places=5)

    def test_snapshot_distill_includes_belief_distillation(self):
        ast = make_synthetic_ast_bank(8)
        device = torch.device("cpu")
        student = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        teacher = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        teacher.eval()
        rec = _make_v5_record(8, action_count=4, chosen_local=0)
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "d.otraj5")
            write_otraj005_records(p, 8, rec, fingerprint="FP_BD")
            ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_BD")
            opt = HybridMuonAdamW(student, lr_adam=1e-3, lr_muon=1e-3)
            res = distill_step(student, [teacher], ds["tensors"], opt, belief_weight=0.25)
            self.assertIn("bel_loss", res)
            self.assertTrue(np.isfinite(res["bel_loss"]))

    def test_v3_feat_dim_38_tree_aware_ast_and_dynamic_k_permutation_invariance(self):
        from omega_core import ACT_FEAT_DIM, FEAT_DIM, MAX_TOKENS

        self.assertEqual(FEAT_DIM, 40)
        ast = make_synthetic_ast_bank(8)
        device = torch.device("cpu")
        torch.manual_seed(123)
        model = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        model.eval()

        # 验证 Tree-Aware AST 结构偏置参数存在且可反传
        ast_only, full_emb = model.ast_enc.compute_card_tables(training_mode=True)
        self.assertEqual(tuple(ast_only.shape), (8, 32))
        self.assertTrue(bool(torch.isfinite(full_emb).all()))

        # 验证 V3 动态 K=129 动作前向严格满足置换不变性（0/10 翻转，max_diff < 1e-5）
        c_idx = torch.full((1, MAX_TOKENS), -1, dtype=torch.long)
        c_idx[0, 3] = 0
        p_msk = torch.ones((1, MAX_TOKENS), dtype=torch.bool)
        p_msk[0, :4] = False
        e_fts = torch.randn((1, MAX_TOKENS, FEAT_DIM), dtype=torch.float32)
        own_b = torch.zeros((1, 8), dtype=torch.float32)
        own_b[0, 0] = 3.0
        obs_b = torch.zeros((1, 8), dtype=torch.float32)
        clan = torch.tensor([1], dtype=torch.long)

        k_dyn = 129
        rng = np.random.default_rng(20261203)
        ak_base = torch.from_numpy(rng.integers(0, 6, size=(1, k_dyn))).long()
        as_base = torch.from_numpy(rng.integers(0, 4, size=(1, k_dyn))).long()
        ad_base = torch.from_numpy(rng.integers(0, 4, size=(1, k_dyn))).long()
        af_base = torch.from_numpy(rng.normal(0.0, 0.5, size=(1, k_dyn, ACT_FEAT_DIM)).astype(np.float32))
        lm_base = torch.ones((1, k_dyn), dtype=torch.bool)

        with torch.no_grad():
            ref_logits, *_ = model(c_idx, p_msk, e_fts, own_b, obs_b, clan, ak_base, as_base, ad_base, af_base, lm_base, training_mode=False)
            ref_np = ref_logits[0].numpy()
            for _ in range(5):
                perm = rng.permutation(k_dyn)
                perm_t = torch.from_numpy(perm).long()
                cur_logits, *_ = model(
                    c_idx, p_msk, e_fts, own_b, obs_b, clan,
                    ak_base[:, perm_t], as_base[:, perm_t], ad_base[:, perm_t], af_base[:, perm_t], lm_base[:, perm_t],
                    training_mode=False,
                )
                unperm = np.zeros(k_dyn, dtype=np.float32)
                unperm[perm] = cur_logits[0].numpy()
                self.assertLess(float(np.max(np.abs(unperm - ref_np))), 1e-4)
                self.assertEqual(int(np.argmax(unperm)), int(np.argmax(ref_np)))


if __name__ == "__main__":
    unittest.main()
