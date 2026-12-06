import json
import math
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np
import torch

from omega_core import ACT_FEAT_DIM, FEAT_DIM
from test_audit_229_regressions import _make_v5_record
from train_policy_ppo import (
    OTRAJ006_MAGIC,
    OTRAJ009_MAGIC,
    _step_dtype_v6,
    _step_dtype_v9,
    file_sha256,
    audit_zero_shot_exposure,
    compute_gae_advantages,
    decision_action_support,
    decision_policy_stats,
    load_otraj004_dataset,
    write_otraj005_records,
)


class OnPolicyDecisionContracts(unittest.TestCase):
    def test_fp16_teacher_mask_and_selected_prefix_are_finite(self):
        from distill_snapshot_pool import ensemble_teacher_targets
        from train_policy_ppo import prefix_policy_logits

        class Teacher:
            def __call__(self, *args, **kwargs):
                return torch.tensor([[1., 0.]], dtype=torch.float16), None, torch.ones(1, 3), None, torch.ones(1, 2), None, None

        fields = ("card_indices", "pad_mask", "entity_feats", "own_deck_bag", "obs_opp_bag", "opp_clan_idx",
                  "act_kinds", "act_src", "act_dst", "act_feats")
        batch = dict.fromkeys(fields)
        batch["legal_mask"] = torch.tensor([[True, False]])
        targets, _, _ = ensemble_teacher_targets([Teacher()], batch)
        self.assertTrue(torch.equal(targets, torch.tensor([[1., 0.]])))

        class PrefixProbe:
            def __call__(self, *inputs, **kwargs):
                features = inputs[-2]
                return (features[:, :, 8] + 3 * features[:, :, 9],)

        batch = {field: torch.zeros((1, 4)) for field in fields}
        batch["act_feats"] = torch.zeros((1, 4, ACT_FEAT_DIM))
        batch["legal_mask"] = torch.ones((1, 4), dtype=torch.bool)
        logits = prefix_policy_logits(PrefixProbe(), batch, torch.tensor([1, 0, 0, 2]),
                                      torch.tensor([0, 3]), phase=2, maximum=2)
        torch.testing.assert_close(logits, torch.tensor([[0., 0., 0., 0.], [2., 1.5, 1.5, 1.5]]))

    def test_mulligan_uses_product_of_keep_toss_probabilities(self):
        logits = torch.tensor([0.0, math.log(3), math.log(4), 0.0], requires_grad=True)
        support, selected = decision_action_support(
            torch.ones(4, dtype=torch.bool), torch.tensor([10, 11, 10, 11]), torch.tensor([0, 1, 2, 0]), 1, 0, None,
        )
        logp, entropy, kl = decision_policy_stats(logits, logits.detach(), support, selected, 1.0)
        self.assertAlmostEqual(float(logp.exp().detach()), 0.75 * 0.8, places=6)
        self.assertGreater(float(entropy.detach()), 0)
        self.assertAlmostEqual(float(kl.detach()), 0.0)
        logp.backward()
        torch.testing.assert_close(logits.grad, torch.tensor([-0.25, 0.25, 0.2, -0.2]))

    def test_pending_selection_uses_stop_only_after_minimum(self):
        logits = torch.tensor([0.0, math.log(3), 0.0, math.log(2)])
        support, selected = decision_action_support(
            torch.ones(4, dtype=torch.bool), torch.tensor([8, 8, 8, 12]), torch.tensor([0, 1, 0, 2]), 2, 1, None,
        )
        self.assertEqual(support.tolist(), [[True, True, True, False], [True, False, True, True]])
        logp, _, _ = decision_policy_stats(logits, None, support, selected, 1.0)
        self.assertAlmostEqual(float(logp.exp()), 3 / 5 * 2 / 4, places=6)

    def test_reader_rejects_missing_page_and_impossible_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.otraj"
            missing = _make_v5_record(8, page_index=1, page_count=2)
            write_otraj005_records(path, 8, missing, "F")
            with self.assertRaisesRegex(ValueError, "incomplete or inconsistent"):
                load_otraj004_dataset([path], 8)

            row = np.zeros(1, dtype=_step_dtype_v6(8))
            base = _make_v5_record(8, action_count=3, chosen_local=1)
            for key in base.dtype.names:
                row[key] = base[key]
            row["phase_flag"] = 2
            row["act_kinds"][0, :3] = [8, 8, 12]
            row["selection_order"][0, 1:3] = [1, 2]
            row["min_selections"], row["max_selections"] = 1, 2
            header = OTRAJ006_MAGIC + struct.pack("<iiii", 8, FEAT_DIM, ACT_FEAT_DIM, 1)
            header += b"F".ljust(64, b"\0") + struct.pack("<fq", 1.0, 10)
            path.write_bytes(header + row.tobytes())
            data = load_otraj004_dataset([path], 8)
            self.assertEqual(data["online_steps"], 1)
            self.assertEqual(data["tensors"]["selection_order"][0, :3].tolist(), [0, 1, 2])
            row["selection_order"][0, 1:3] = [2, 1]
            row["chosen_local"] = 2
            path.write_bytes(header + row.tobytes())
            with self.assertRaisesRegex(ValueError, "selection bounds"):
                load_otraj004_dataset([path], 8)

    def test_distillation_admits_mixed_behavior_hashes_without_relaxing_rows(self):
        row = _make_v5_record(8)
        with tempfile.TemporaryDirectory() as directory:
            first, second = (Path(directory) / name for name in ("first.otraj", "second.otraj"))
            write_otraj005_records(first, 8, row, "A", run_id=1)
            write_otraj005_records(second, 8, row, "B", run_id=2)
            with self.assertRaisesRegex(ValueError, "Mixed behavior"):
                load_otraj004_dataset([first, second], 8)
            data = load_otraj004_dataset([first, second], 8, strict_fingerprint=False)
            self.assertEqual(data["online_steps"], 2)
            cache = Path(directory) / "cache"
            for reused in (False, True):
                dataset = load_otraj004_dataset([first, second], 8, strict_fingerprint=False, columnar_cache_dir=cache)
                try:
                    self.assertEqual(dataset["columnarCache"]["reused"], reused)
                finally:
                    dataset["tensors"].close()
            with self.assertRaisesRegex(ValueError, "Mixed behavior"):
                load_otraj004_dataset([first, second], 8, columnar_cache_dir=cache)
            with self.assertRaisesRegex(ValueError, "contract mismatch"):
                load_otraj004_dataset([first, second], 9, strict_fingerprint=False, columnar_cache_dir=cache)

    def test_column_cache_revalidates_changed_match_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rollout.otraj"
            cache = Path(directory) / "cache"
            row = _make_v5_record(8)
            write_otraj005_records(path, 8, row, "A", run_id=1)
            sidecar = Path(str(path) + ".matches.json")
            evidence = {"protocol": "omega-onpolicy-match-evidence-v1",
                        "trajectorySha256": file_sha256(path),
                        "matches": [{"episode": int(row["episode_id"][0]), "lineage": 17}]}
            sidecar.write_text(json.dumps(evidence), encoding="utf-8")
            first = load_otraj004_dataset([path], 8, columnar_cache_dir=cache)
            try:
                self.assertEqual(first["tensors"]["lineage_id"].tolist(), [17])
            finally:
                first["tensors"].close()

            evidence["protocol"] = "corrupted"
            sidecar.write_text(json.dumps(evidence), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid match evidence fingerprint"):
                load_otraj004_dataset([path], 8, columnar_cache_dir=cache)

    def test_otraj009_rejects_conflicting_outcome_rewards(self):
        v5 = _make_v5_record(8)
        row = np.zeros(1, dtype=_step_dtype_v9(8))
        for field in v5.dtype.names:
            row[field] = v5[field]
        row["true_slot_cards"] = -1
        header = OTRAJ009_MAGIC + struct.pack("<iiii", 8, FEAT_DIM, ACT_FEAT_DIM, len(row))
        header += b"A".ljust(64, b"\x00") + struct.pack("<fq", 1.0, 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rollout.otraj"
            path.write_bytes(header + row.tobytes())
            self.assertEqual(load_otraj004_dataset([path], 8)["online_steps"], 1)
            row["terminal_reward"] = 0.0
            path.write_bytes(header + row.tobytes())
            with self.assertRaisesRegex(ValueError, "terminal reward disagrees with WDL"):
                load_otraj004_dataset([path], 8)

    def test_turn_trace_preserves_credit_across_same_turn_actions(self):
        episode, players = torch.zeros(3, dtype=torch.long), torch.zeros(3, dtype=torch.long)
        values, rewards, valid = torch.zeros(3), torch.ones(3), torch.ones(3, dtype=torch.bool)
        turns = torch.tensor([1, 1, 2])
        _, returns = compute_gae_advantages(episode, players, values, rewards, valid, turns=turns,
                                          gae_lambda=0.5, lambda_per_turn=True)
        torch.testing.assert_close(returns, torch.tensor([0.5, 0.5, 1.0]))

    def test_holdout_core_requires_cards_on_the_same_side(self):
        tensors = {
            "card_indices": torch.tensor([[-4, 1], [-4, 1]]),
            "pad_mask": torch.tensor([[False, False], [False, True]]),
            "entity_feats": torch.tensor([[[1., -1.], [1., 1.]], [[1., -1.], [1., -1.]]]),
            "own_deck_bag": torch.zeros(2, 3),
            "obs_opp_bag": torch.zeros(2, 3),
            "true_opp_hid_bag": torch.tensor([[0., 0., 0.], [0., 1., 0.]]),
        }
        audit = audit_zero_shot_exposure(tensors, [], [[1, 2]])
        self.assertFalse(audit["clean"])
        self.assertEqual(audit["coreExposures"], [{"indices": [1, 2], "rows": 1}])
        self.assertEqual(audit_zero_shot_exposure(tensors, [1])["exposedRows"], 2)


if __name__ == "__main__":
    unittest.main()
