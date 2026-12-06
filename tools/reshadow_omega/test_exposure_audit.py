from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np

from audit_training_exposure import trajectory_exposure, core_exposure_rows, gradient_isolation
from omega_core import CEMETERY_FEATURE_START
from train_omega import build_traj_dtype


class ExposureAuditContracts(unittest.TestCase):
    def test_strict_card_claim_requires_all_learner_masks_and_verified_sources(self):
        inputs = dict(heldout_candidate_isolation="strict-v1", zero_shot_indices=[1],
                      source={"omega_core.py": "verified"}, init_ckpt=None, rnad_anchor=None)
        states = {"bc.pt": dict(identity=dict(inputs=inputs))}
        self.assertEqual(gradient_isolation(states, [1], "verified"), ("passed", []))
        self.assertEqual(gradient_isolation(states, [1], "other")[0], "missing-evidence")
        inputs["zero_shot_indices"] = [2]
        self.assertEqual(gradient_isolation(states, [1], "verified")[0], "failed")
        inputs["zero_shot_indices"] = [1]
        inputs["init_ckpt"] = [dict(name="unknown.pt")]
        self.assertEqual(gradient_isolation(states, [1], "verified")[0], "missing-evidence")
        inputs.pop("heldout_candidate_isolation")
        self.assertEqual(gradient_isolation(states, [1], "verified")[0], "failed")

    def test_core_isolation_checks_sides_semantics_and_true_slot_targets(self):
        data = np.zeros(6, dtype=build_traj_dtype(4))
        data["card_idx"] = -1
        data["true_slot_cards"] = -1
        data["pad_mask"] = 1
        data["own_bag"][:, 0] = 1
        data["opp_bag"][0, 1] = 1  # Different players alone do not form a core.
        data["card_idx"][1, 0] = -3  # Semantic encoding of card index 1.
        data["pad_mask"][1, 0] = 0
        data["feats"][1, 0, 1] = 1
        data["true_opp_hid_bag"][2, 0] = 1
        data["true_slot_cards"][2, 0] = 1
        data["card_idx"][3, 0] = 1  # Unknown-owner prompt candidate is conservative.
        data["pad_mask"][3, 0] = 0
        data["feats"][4, 0, CEMETERY_FEATURE_START] = 2  # Own cemetery completes the core.
        data["feats"][5, 0, CEMETERY_FEATURE_START + 2] = 2  # Opponent cemetery does not.
        matches = core_exposure_rows(data, [101, 102, 103, 104], [[101, 102]])
        self.assertEqual(matches[0].tolist(), [False, True, True, True, True, False])

    def fixture(self, directory):
        dtype = build_traj_dtype(4)
        data = np.zeros(2, dtype=dtype)
        data["phase_flag"] = 4
        data["card_idx"] = -1
        data["pad_mask"] = 1
        data["true_slot_cards"] = -1
        data["card_idx"][0, 0] = 0
        data["pad_mask"][0, 0] = 0
        # A structural held-out encoding in an independently split episode.
        data["card_idx"][1, 0] = -4
        data["pad_mask"][1, 0] = 0
        data["true_slot_cards"][1, 1] = 1
        data["own_bag"][1, 3] = 1
        path = Path(directory) / "all-episodes.otraj"
        with path.open("wb") as output:
            output.write(b"OTRAJ008")
            for index in range(2):
                output.write(struct.pack("<qi", index, 1))
                output.write(data[index].tobytes())
        return path, dtype

    def test_all_episodes_and_hidden_targets_are_audited(self):
        with tempfile.TemporaryDirectory() as directory:
            path, dtype = self.fixture(directory)
            report, exposed = trajectory_exposure(path, dtype, [101, 102, 103, 104])
            self.assertEqual((report["episodes"], report["rows"]), (2, 2))
            self.assertTrue(exposed.all())

    def test_truncated_or_duplicate_episode_cannot_certify_exposure(self):
        with tempfile.TemporaryDirectory() as directory:
            path, dtype = self.fixture(directory)
            original = path.read_bytes()
            path.write_bytes(original[:-1])
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                trajectory_exposure(path, dtype, [101, 102, 103, 104])
            frame = original[8:20 + dtype.itemsize]
            path.write_bytes(b"OTRAJ008" + frame + frame)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                trajectory_exposure(path, dtype, [101, 102, 103, 104])


if __name__ == "__main__":
    unittest.main()
