"""
针对 docs/229.md 全部 8 项审阅问题的永久回归测试套件：
  - P1-1: 任意温度 (0.5 / 1.0 / 2.0) 与跨页 (65 动作) PPO 概率重算比率 == 1.0
  - P1-2: 零样本留出卡暴露审计与 zero_shot_mask 零梯度隔离
  - P1-3: 旧 OTRAJ004 自动屏蔽全 0 血量维 & OTRAJ005 逐维 aux_valid_mask
  - P1-4: 错指纹、非法 chosen_local、NaN、跨文件同 episode_id GAE 隔离
  - P1-5: PfspLeague 21 连胜恒为 1.0 & 批量/逐局严格等价
  - P1-6: 课程切分去文件名依赖、拒收改名复制分片与重分片零泄漏
  - P1-7: cal_fit 与 cal_test 在 episode 级别严格无交集
"""

from __future__ import annotations

import os
import shutil
import struct
import tempfile
import unittest

import numpy as np
import torch
import torch.nn.functional as F

from calibrate_wdl_temperature import load_disjoint_val_partition
from distill_snapshot_pool import distill_multipage_decision
from omega_core import ACT_FEAT_DIM, FEAT_DIM, MAX_ACTIONS, MAX_TOKENS, ReshadowOmegaModel
from omega_optim import HybridMuonAdamW, ModelEma
from pfsp_league import PfspLeague
from test_v2_upgrades import make_synthetic_ast_bank as _tiny_ast_bank
from train_omega import build_traj_dtype, load_trajectory_splits
from train_policy_ppo import (
    _step_dtype,
    _step_dtype_v5,
    audit_zero_shot_exposure,
    compute_gae_advantages,
    load_otraj004_dataset,
    ppo_train_epoch,
    resolve_held_out_card_indices,
    verify_ppo_ratio_unity,
    write_otraj004_records,
    write_otraj005_records,
)


def _make_v5_record(num_cards: int, ep_id: int = 1, player: int = 0, step_idx: int = 0,
                    decision_id: int = 1, page_index: int = 0, page_count: int = 1,
                    action_count: int = 4, chosen_local: int = 0, is_online: int = 1,
                    old_logp: float = -1.0, aux_valid_mask: int = 0b1111) -> np.ndarray:
    dt5 = _step_dtype_v5(num_cards)
    rec = np.zeros(1, dtype=dt5)
    rec["episode_id"] = ep_id
    rec["player"] = player
    rec["turn"] = 3
    rec["phase_flag"] = 0
    rec["is_online"] = is_online
    rec["outcome_valid"] = 1
    rec["wdl_label"] = 2
    rec["opp_clan"] = 1
    rec["action_count"] = action_count
    rec["chosen_local"] = chosen_local
    rec["old_logp"] = old_logp
    rec["old_v"] = 0.55
    rec["terminal_reward"] = 1.0
    rec["aux_targets"][0] = np.array([0.0, -0.3, 0.5, 0.4], dtype=np.float32)
    rec["card_indices"][0, 0] = 0
    rec["pad_mask"][0, 0] = 1
    rec["own_deck_bag"][0, 0] = 3
    rec["legal_mask"][0, :action_count] = 1
    rec["aux_valid_mask"] = aux_valid_mask
    rec["step_index"] = step_idx
    rec["decision_id"] = decision_id
    rec["page_index"] = page_index
    rec["page_count"] = page_count
    return rec


class TestAudit229Regressions(unittest.TestCase):
    def test_p1_1_temperature_and_multipage_65_ratio_unity(self):
        ast = _tiny_ast_bank(8)
        device = torch.device("cpu")
        torch.manual_seed(42)
        model = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        model.eval()

        # 1) 测试 0.5 / 1.0 / 2.0 三档温度下的严格 ratio == 1.0
        for temp in (0.5, 1.0, 2.0):
            rec = _make_v5_record(8, action_count=5, chosen_local=2)
            with tempfile.TemporaryDirectory() as td:
                p = os.path.join(td, f"t_{temp}.otraj5")
                write_otraj005_records(p, 8, rec, fingerprint="FP_A", sampling_temperature=temp, run_id=10)
                ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_A")
                t = ds["tensors"]
                with torch.no_grad():
                    pl, _, _, _, _, _, _ = model(
                        t["card_indices"], t["pad_mask"], t["entity_feats"],
                        t["own_deck_bag"], t["obs_opp_bag"], t["opp_clan_idx"],
                        t["act_kinds"], t["act_src"], t["act_dst"], t["act_feats"],
                        t["legal_mask"], training_mode=False, apply_id_dropout=False,
                    )
                    scaled = (pl.float() / temp).masked_fill(~t["legal_mask"], -1e9)
                    exact_lp = float(F.log_softmax(scaled, dim=-1)[0, 2].item())
                rec["old_logp"] = exact_lp
                write_otraj005_records(p, 8, rec, fingerprint="FP_A", sampling_temperature=temp, run_id=10)
                ds2 = load_otraj004_dataset([p], 8, expected_fingerprint="FP_A")
                chk = verify_ppo_ratio_unity(model, ds2["tensors"], device)
                self.assertLess(chk["maxAbsRatioErr"], 1e-5, f"temp={temp} ratio err too large: {chk}")

        # 2) 测试 65 个合法动作跨页（page0=64 动作, page1=1 动作，选中第 65 个动作即 page1 local 0）
        p0 = _make_v5_record(8, decision_id=99, page_index=0, page_count=2, action_count=64, chosen_local=-1, is_online=0)
        p1 = _make_v5_record(8, decision_id=99, page_index=1, page_count=2, action_count=1, chosen_local=0, is_online=1)
        p1["act_feats"][0, 0, 0] = 0.77
        both = np.concatenate([p0, p1], axis=0)
        temp = 0.5
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "page65.otraj5")
            write_otraj005_records(path, 8, both, fingerprint="FP_P65", sampling_temperature=temp, run_id=11)
            ds = load_otraj004_dataset([path], 8, expected_fingerprint="FP_P65")
            t = ds["tensors"]
            with torch.no_grad():
                pl, _, _, _, _, _, _ = model(
                    t["card_indices"][:1], t["pad_mask"][:1], t["entity_feats"][:1],
                    t["own_deck_bag"][:1], t["obs_opp_bag"][:1], t["opp_clan_idx"][:1],
                    t["act_kinds"].reshape(1, -1), t["act_src"].reshape(1, -1), t["act_dst"].reshape(1, -1),
                    t["act_feats"].reshape(1, -1, ACT_FEAT_DIM),
                    t["legal_mask"].reshape(1, -1), training_mode=False, apply_id_dropout=False,
                )
                flat = (pl.float().flatten() / temp).masked_fill(~t["legal_mask"].flatten(), -1e9)
                exact_lp_64 = float(F.log_softmax(flat, dim=-1)[64].item())
            both[1]["old_logp"] = exact_lp_64
            write_otraj005_records(path, 8, both, fingerprint="FP_P65", sampling_temperature=temp, run_id=11)
            ds2 = load_otraj004_dataset([path], 8, expected_fingerprint="FP_P65")
            chk = verify_ppo_ratio_unity(model, ds2["tensors"], device)
            self.assertEqual(chk["multiPageCount"], 1)
            self.assertLess(chk["maxAbsRatioErr"], 1e-5, f"page65 ratio err: {chk}")

            # 确认跨页决策在 ppo_train_epoch 中可以正常反传
            adv, ret = compute_gae_advantages(
                ds2["tensors"]["episode_id"], ds2["tensors"]["player"], ds2["tensors"]["old_v"],
                ds2["tensors"]["terminal_reward"], ds2["tensors"]["outcome_valid"],
                is_online=ds2["tensors"]["is_online"],
                file_indices=ds2["tensors"]["file_idx"], run_ids=ds2["tensors"]["run_id"],
            )
            opt = HybridMuonAdamW(model, lr_adam=1e-3, lr_muon=1e-3)
            ema = ModelEma(model, decay=0.99)
            stats = ppo_train_epoch(model, ema, opt, ds2["tensors"], adv, ret, device, batch_size=4)
            self.assertTrue(np.isfinite(stats["loss"]))

            duplicate = _make_v5_record(8, decision_id=99, page_index=0, page_count=1,
                                        action_count=1, chosen_local=-1, is_online=0)
            write_otraj005_records(path, 8, np.concatenate([both, duplicate]), fingerprint="FP_P65",
                                   sampling_temperature=temp, run_id=11)
            with self.assertRaisesRegex(ValueError, "incomplete or inconsistent pages for decision 99"):
                load_otraj004_dataset([path], 8, expected_fingerprint="FP_P65")

    def test_p1_2_zero_shot_exposure_audit_and_zero_grad(self):
        ast = _tiny_ast_bank(8)
        device = torch.device("cpu")
        model = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        rec = _make_v5_record(8, action_count=4, chosen_local=0)
        rec["own_deck_bag"][0, 7] = 2  # 暴露留出卡 7
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "zs.otraj5")
            write_otraj005_records(p, 8, rec, fingerprint="FP_Z")
            ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_Z")
            audit = audit_zero_shot_exposure(ds["tensors"], [7])
            self.assertFalse(audit["clean"])
            self.assertEqual(audit["exposedIndices"], [7])

            # 清理留出卡后审计应通过，且 zero_shot_mask 保证留出卡嵌入零梯度
            rec["own_deck_bag"][0, 7] = 0
            write_otraj005_records(p, 8, rec, fingerprint="FP_Z")
            ds_clean = load_otraj004_dataset([p], 8, expected_fingerprint="FP_Z")
            self.assertTrue(audit_zero_shot_exposure(ds_clean["tensors"], [7])["clean"])

            zs_mask = torch.zeros(8, dtype=torch.bool)
            zs_mask[7] = True
            with torch.no_grad():
                model.ast_enc.id_residual.data[7] = 0.0
            adv = torch.ones(1, dtype=torch.float32)
            opt = HybridMuonAdamW(model, lr_adam=1e-3, lr_muon=1e-3, weight_decay=0.0)
            before_row7 = model.ast_enc.id_residual.data[7].clone()
            ema = ModelEma(model, decay=0.99)
            ppo_train_epoch(model, ema, opt, ds_clean["tensors"], adv, None, device, batch_size=1, zero_shot_mask=zs_mask)
            after_row7 = model.ast_enc.id_residual.data[7].clone()
            self.assertTrue(torch.allclose(before_row7, after_row7, atol=0.0))
            self.assertEqual(float(model.ast_enc.id_residual.grad[7].abs().max().item()), 0.0)

    def test_p1_3_legacy_otraj004_masks_blood_aux_dims(self):
        dt4 = _step_dtype(8)
        rec = np.zeros(2, dtype=dt4)
        rec["episode_id"] = 1
        rec["is_online"] = 1
        rec["outcome_valid"] = 1
        rec["action_count"] = 3
        rec["chosen_local"] = 0
        rec["legal_mask"][:, :3] = 1
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "old.otraj4")
            write_otraj004_records(p, 8, rec, fingerprint="FP_OLD")
            ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_OLD")
            av = ds["tensors"]["aux_valid_mask"]
            self.assertTrue(bool(av[:, 0].all()))
            self.assertFalse(bool(av[:, 1].any()))
            self.assertFalse(bool(av[:, 2].any()))
            self.assertTrue(bool(av[:, 3].all()))

    def test_p1_4_strict_admission_and_cross_file_gae_isolation(self):
        rec_ok = _make_v5_record(8, ep_id=42, step_idx=0, decision_id=1, action_count=3, chosen_local=1)
        with tempfile.TemporaryDirectory() as td:
            p1 = os.path.join(td, "f1.otraj5")
            p2 = os.path.join(td, "f2.otraj5")
            write_otraj005_records(p1, 8, rec_ok, fingerprint="FP_1", run_id=1)

            # 1) 指纹不匹配必须拒绝
            with self.assertRaises(ValueError):
                load_otraj004_dataset([p1], 8, expected_fingerprint="FP_WRONG")

            # 2) 非法 chosen_local=200 必须拒绝
            rec_bad_act = rec_ok.copy()
            rec_bad_act["chosen_local"] = 200
            write_otraj005_records(p2, 8, rec_bad_act, fingerprint="FP_1", run_id=2)
            with self.assertRaises(ValueError):
                load_otraj004_dataset([p2], 8, expected_fingerprint="FP_1")

            # 3) NaN old_logp 必须拒绝
            rec_nan = rec_ok.copy()
            rec_nan["old_logp"] = np.nan
            write_otraj005_records(p2, 8, rec_nan, fingerprint="FP_1", run_id=2)
            with self.assertRaises(ValueError):
                load_otraj004_dataset([p2], 8, expected_fingerprint="FP_1")

            # 4) 跨文件同 episode_id=42 的 GAE 必须严格隔离
            r_a = _make_v5_record(8, ep_id=42, step_idx=0, decision_id=1, action_count=3, chosen_local=0)
            r_b = _make_v5_record(8, ep_id=42, step_idx=0, decision_id=2, action_count=3, chosen_local=0)
            r_b["terminal_reward"] = 0.0
            write_otraj005_records(p1, 8, r_a, fingerprint="FP_1", run_id=1)
            write_otraj005_records(p2, 8, r_b, fingerprint="FP_1", run_id=2)
            ds = load_otraj004_dataset([p1, p2], 8, expected_fingerprint="FP_1")
            t = ds["tensors"]
            adv1, _ = compute_gae_advantages(
                t["episode_id"], t["player"], t["old_v"], t["terminal_reward"], t["outcome_valid"],
                is_online=t["is_online"], file_indices=t["file_idx"], run_ids=t["run_id"],
            )
            # 两个独立单步局：r_a reward=1.0 > old_v=0.55 => adv > 0；r_b reward=0.0 < old_v=0.55 => adv < 0
            self.assertGreater(float(adv1[0]), 0.0)
            self.assertLess(float(adv1[1]), 0.0)

    def test_p1_5_pfsp_league_win_rate_and_batch_equivalence(self):
        lg = PfspLeague()
        lg.register("op1", "a.rnet")
        for _ in range(25):
            lg.record_result("op1", 1.0, games=1)
        self.assertAlmostEqual(lg.opponents["op1"].win_rate, 1.0, places=9)
        self.assertEqual(lg.opponents["op1"].games, 25)

        lg_seq = PfspLeague()
        lg_seq.register("op", "a.rnet")
        for _ in range(40):
            lg_seq.record_result("op", 0.72, games=1, ema_alpha=0.1)

        lg_batch = PfspLeague()
        lg_batch.register("op", "a.rnet")
        lg_batch.record_result("op", 0.72, games=40, ema_alpha=0.1)

        self.assertEqual(lg_seq.opponents["op"].games, lg_batch.opponents["op"].games)
        self.assertAlmostEqual(lg_seq.opponents["op"].win_rate, lg_batch.opponents["op"].win_rate, places=7)

    def test_p1_6_and_p1_7_filename_independent_split_and_disjoint_calibration(self):
        dt = build_traj_dtype(4)
        with tempfile.TemporaryDirectory() as td:
            f_a = os.path.join(td, "shard_a.otraj")
            f_b = os.path.join(td, "shard_renamed.otraj")
            with open(f_a, "wb") as f:
                f.write(b"OTRAJ008")
                for ep in range(40):
                    row = np.zeros(2, dtype=dt)
                    row["phase_flag"] = 4
                    row["wdl"] = ep % 3
                    row["feats"][:, 0, 0] = float(ep) / 40.0
                    f.write(struct.pack("<qi", ep, 2))
                    f.write(row.tobytes())
            shutil.copyfile(f_a, f_b)

            # 1) 改名复制同内容分片必须被拒绝
            with self.assertRaises(ValueError):
                load_trajectory_splits([f_a, f_b], dt)

            # 2) 改名后单独加载必须得到字节级完全一致的训练/验证划分
            tr1, va1, tc1, vc1 = load_trajectory_splits([f_a], dt)
            tr2, va2, tc2, vc2 = load_trajectory_splits([f_b], dt)
            self.assertEqual((tc1, vc1), (tc2, vc2))
            self.assertTrue(np.array_equal(tr1, tr2))
            self.assertTrue(np.array_equal(va1, va2))

            # 3) P1-7: cal_fit 与 cal_test 在 episode 级别严格无交集
            fit_rows, fit_eps, fit_ids = load_disjoint_val_partition([f_a], dt, partition="fit")
            test_rows, test_eps, test_ids = load_disjoint_val_partition([f_a], dt, partition="test")
            self.assertGreater(fit_eps, 0)
            self.assertGreater(test_eps, 0)
            self.assertTrue(set(fit_ids).isdisjoint(set(test_ids)))
            self.assertEqual(len(fit_rows) + len(test_rows), len(va1))

    def test_nan_entity_feats_rejected_by_loader_and_ratio_gate(self):
        ast = _tiny_ast_bank(8)
        device = torch.device("cpu")
        model = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        rec = _make_v5_record(8, action_count=4, chosen_local=0)
        rec["entity_feats"][0, 0, 0] = np.nan
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "nan_feat.otraj5")
            write_otraj005_records(p, 8, rec, fingerprint="FP_N")
            with self.assertRaises(ValueError):
                load_otraj004_dataset([p], 8, expected_fingerprint="FP_N", strict=True)
            ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_N", strict=False)
            with self.assertRaises(RuntimeError):
                verify_ppo_ratio_unity(model, ds["tensors"], device)

    def test_zero_shot_belief_head_zero_grad_and_neg_ast_code_and_unknown_id(self):
        ast = _tiny_ast_bank(8)
        with self.assertRaises(ValueError):
            resolve_held_out_card_indices(ast, [99999999], strict=True)

        rec = _make_v5_record(8, action_count=4, chosen_local=0)
        # 索引 1 的 AST-only 负编码为 -(1 + 2) = -3，审计必须检出
        rec["card_indices"][0, 1] = -3
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "neg_ast.otraj5")
            write_otraj005_records(p, 8, rec, fingerprint="FP_NEG")
            ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_NEG")
            audit = audit_zero_shot_exposure(ds["tensors"], [1])
            self.assertFalse(audit["clean"])
            self.assertEqual(audit["exposedIndices"], [1])

            # 清除暴露后，验证留出卡 7 的 id_residual 与 belief_net.deck_head 输出行梯度严格为 0
            rec["card_indices"][0, 1] = 0
            rec["card_indices"][0, 5] = -1  # 暗手槽位激活暗手信念路径
            rec["pad_mask"][0, 5] = 1
            write_otraj005_records(p, 8, rec, fingerprint="FP_NEG")
            ds_clean = load_otraj004_dataset([p], 8, expected_fingerprint="FP_NEG")
            device = torch.device("cpu")
            model = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
            zs_mask = torch.zeros(8, dtype=torch.bool)
            zs_mask[7] = True
            opt = HybridMuonAdamW(model, lr_adam=1e-3, lr_muon=1e-3, weight_decay=0.0)
            ema = ModelEma(model, decay=0.99)
            ppo_train_epoch(model, ema, opt, ds_clean["tensors"], torch.ones(1), None, device, batch_size=1, zero_shot_mask=zs_mask)
            self.assertEqual(float(model.ast_enc.id_residual.grad[7].abs().max().item()), 0.0)
            self.assertEqual(float(model.bel_deck.weight.grad[7].abs().max().item()), 0.0)
            self.assertEqual(float(model.bel_deck.bias.grad[7].abs().item()), 0.0)

    def test_multipage_65_distillation_and_single_val_episode_rejection(self):
        ast = _tiny_ast_bank(8)
        device = torch.device("cpu")
        student = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        teacher = ReshadowOmegaModel(ast, d_model=32, n_heads=2, n_layers=1, arch_version=2).to(device)
        teacher.eval()
        p0 = _make_v5_record(8, decision_id=55, page_index=0, page_count=2, action_count=64, chosen_local=-1, is_online=0)
        p1 = _make_v5_record(8, decision_id=55, page_index=1, page_count=2, action_count=1, chosen_local=0, is_online=1)
        both = np.concatenate([p0, p1], axis=0)
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "mp65.otraj5")
            write_otraj005_records(p, 8, both, fingerprint="FP_D")
            ds = load_otraj004_dataset([p], 8, expected_fingerprint="FP_D")
            opt = HybridMuonAdamW(student, lr_adam=1e-3, lr_muon=1e-3)
            out = distill_multipage_decision(student, [teacher], ds["tensors"], opt, temperature=1.2)
            self.assertTrue(np.isfinite(out["loss"]))

            # 仅含 1 个验证 episode 时，fit 和 test 必须拒绝产出“独立验证”切分
            dt = build_traj_dtype(4)
            f_one = os.path.join(td, "one_val.otraj")
            with open(f_one, "wb") as f:
                f.write(b"OTRAJ008")
                for ep in range(2):
                    row = np.zeros(1, dtype=dt)
                    row["phase_flag"] = 4
                    row["feats"][0, 0, 0] = float(ep)
                    f.write(struct.pack("<qi", ep, 1))
                    f.write(row.tobytes())
            with self.assertRaises(ValueError):
                load_disjoint_val_partition([f_one], dt, partition="fit")
            with self.assertRaises(ValueError):
                load_disjoint_val_partition([f_one], dt, partition="test")


if __name__ == "__main__":
    unittest.main()
