import json
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np

from freeze_teacher_corpora import qualify
from train_omega import build_traj_dtype


class TeacherCorpusContracts(unittest.TestCase):
    def fixture(self, root):
        source = root / "source"
        source.mkdir()
        bank = dict(cards=[dict(cardId=i) for i in (101, 102, 103, 104)])
        roster = dict(train=[dict(key="frozen-deck")], heldOutCardIds=[104], heldOutCoreCombinations=[[101, 102]])
        (source / "sv2_01_ast_bank.json").write_text(json.dumps(bank))
        (source / "rosters.json").write_text(json.dumps(roster))
        rows = np.zeros(1, dtype=build_traj_dtype(4))
        rows["phase_flag"] = 4
        rows["card_idx"] = -1
        rows["pad_mask"] = 1
        rows["true_slot_cards"] = -1
        rows["own_bag"][0, 0] = 1
        for name, kind in (("stage4_bootstrap.otraj", "bc"), ("stage4_tactical_drills.otraj", "tactical-drills")):
            path = source / name
            path.write_bytes(b"OTRAJ003" + struct.pack("<qi", 1, 1) + rows.tobytes())
            Path(str(path) + ".capture.json").write_text(json.dumps(dict(kind=kind, weights=None, bank=bank,
                excluded=[104], excludedCores=[[101, 102]], decks=[dict(key="frozen-deck")], games=2, seed=919)))
        return source, rows

    def test_frozen_data_are_qualified_without_importing_models(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, _ = self.fixture(root)
            manifest = Path(qualify(source, 123, root / "qualified"))
            result = json.loads(manifest.read_text())
            self.assertEqual(result["trainingSeed"], 123)
            self.assertEqual(len(result["files"]), 2)
            self.assertTrue(all(value["acceptedEpisodes"] == 1 and value["rows"] == 1 for value in result["files"].values()))
            self.assertEqual(qualify(source, 123, root / "qualified"), str(manifest))
            capture = source / "stage4_bootstrap.otraj.capture.json"
            modified = json.loads(capture.read_text())
            modified["weights"] = ["neural-checkpoint"]
            capture.write_text(json.dumps(modified))
            with self.assertRaisesRegex(ValueError, "depends on learned weights"):
                qualify(source, 123, root / "invalid")

    def test_heldout_target_cannot_enter_a_portable_teacher_corpus(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, rows = self.fixture(root)
            rows["true_slot_cards"][0, 0] = 3
            (source / "stage4_bootstrap.otraj").write_bytes(b"OTRAJ003" + struct.pack("<qi", 1, 1) + rows.tobytes())
            with self.assertRaisesRegex(ValueError, "contains a held-out card or core"):
                qualify(source, 123, root / "invalid")


if __name__ == "__main__":
    unittest.main()
