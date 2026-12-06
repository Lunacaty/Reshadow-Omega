import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

from omega_core import MAX_ACTIONS, ReshadowOmegaModel
from search_reanalysis import SEARCH_PHASE, load_search_advice
from test_audit_232_regressions import _tiny_bank
from train_omega import build_traj_dtype
from training_columns import CONTINUATION_PAGE
from training_state import file_digest


class SearchReanalysisContracts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "search.otraj"
        self.manifest = Path(str(self.path) + ".reanalyze.json")
        self.bank = _tiny_bank(9)
        self.cards = len(self.bank["cards"])

    def write_teacher(self, invalid_probability=False):
        rows = np.zeros(3, dtype=build_traj_dtype(self.cards))
        rows["phase_flag"] = [SEARCH_PHASE, SEARCH_PHASE | CONTINUATION_PAGE, SEARCH_PHASE]
        rows["act_cnt"] = [MAX_ACTIONS, 1, 2]
        rows["card_idx"] = -1
        rows["true_slot_cards"] = -1
        rows["legal_mask"][0] = 1
        rows["legal_mask"][1, 0] = 1
        rows["legal_mask"][2, :2] = 1
        rows["target_pol"][0, 1] = 0.25
        rows["target_pol"][1, 0] = 0.75
        rows["target_pol"][2, 1] = 1.0
        rows["act_kind"][0, 1] = 1
        rows["act_kind"][1, 0] = 2
        if invalid_probability:
            rows["target_pol"][1, :2] = [0.5, 0.25]
        self.path.write_bytes(b"OTRAJ008" + struct.pack("<qi", 1, 2) + rows[:2].tobytes()
                              + struct.pack("<qi", 2, 1) + rows[2:].tobytes())
        self.manifest.write_text(json.dumps({
            "protocol": "omega-search-reanalysis-v1", "trajectorySha256": file_digest(self.path),
            "teacherFingerprint": "ABCD", "roots": [
                {"episode": 1, "lineage": 17, "value": 0.85},
                {"episode": 2, "lineage": 19, "value": 0.15},
            ],
        }), encoding="utf-8")

    def test_filters_validation_lineages_and_backpropagates_wide_search(self):
        self.write_teacher()
        advice = load_search_advice(self.path, self.cards, "ABCD", {19},
                                   lambda rows: {"clean": len(rows) == 2})
        self.assertEqual(advice.evidence["validationLineageExclusions"], 1)
        self.assertEqual(advice.pages.width(advice.pages.heads), 2)
        scheduled = advice.batches(updates=3, batch_size=8)
        self.assertEqual(list(scheduled), [0])
        self.assertEqual(scheduled[0].tolist(), [0])
        model = ReshadowOmegaModel(self.bank, d_model=32, n_heads=4, n_layers=1)
        tables = model.ast_enc.compute_card_tables()
        policy, value = advice.losses(model, np.array([0]), torch.device("cpu"), None, tables)
        (policy + value).backward()
        self.assertGreater(float(model.pol_out.weight.grad.abs().sum()), 0.0)
        self.assertGreater(float(model.wdl_out.weight.grad.abs().sum()), 0.0)

    def test_rejects_teacher_mismatch_and_illegal_probability(self):
        self.write_teacher()
        audit = lambda _: {"clean": True}
        with self.assertRaisesRegex(ValueError, "frozen teacher"):
            load_search_advice(self.path, self.cards, "WRONG", set(), audit)
        self.write_teacher(invalid_probability=True)
        with self.assertRaisesRegex(ValueError, "search probabilities"):
            load_search_advice(self.path, self.cards, "ABCD", set(), audit)
