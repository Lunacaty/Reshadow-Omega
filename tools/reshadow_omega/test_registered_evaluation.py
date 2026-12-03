import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from run_generation_study import digest
from run_registered_evaluation import evaluate


class RegisteredEvaluationContracts(unittest.TestCase):
    def fixture(self, directory):
        root = Path(directory)
        plan = root / "plan"
        plan.mkdir()
        panels = {}
        for kind in "BCD":
            path = plan / f"panel-{kind}.json"
            path.write_text(json.dumps({"kind": kind}))
            panels[kind] = digest(path)
        roster = plan / "rosters.json"
        roster.write_text("{}")
        (plan / "plan.json").write_text(json.dumps(dict(panels=panels, rosterSha256=digest(roster), trainingSeeds=[11, 12, 13])))
        reference = root / "reference.rnet"
        for suffix in (".rnet", ".pt", "_base_vocab.json"):
            (root / ("reference" + suffix)).write_bytes(b"frozen reference")
        assembly = root / "assembly.dll"
        assembly.write_bytes(b"frozen executable")
        source = root / "train-11"
        source.mkdir()
        candidate = source / "candidate.json"
        candidate.write_text(json.dumps(dict(trainingRosterSha256=digest(roster), weightsSha256="frozen")))
        curricula = root / "curricula.json"
        curricula.write_text(json.dumps(dict(runs=[dict(seed=11, smoke=False, state="complete",
            runDirectory=str(source), candidateSha256=digest(candidate)), dict(seed=12, smoke=False, state="running")])))
        output = root / "evaluation"
        output.mkdir()
        return argparse.Namespace(plan=str(plan), curricula=str(curricula), reference=str(reference), assembly=str(assembly),
            dotnet="unused-dotnet", output=str(output), wait=False, verify_replays=True)

    def test_completed_seed_can_be_archived_without_opening_sealed_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.fixture(directory)

            def audit(command, **kwargs):
                Path(command[command.index("--output") + 1]).write_text('{"status":"passed"}')

            with patch("run_registered_evaluation.subprocess.run", side_effect=audit) as audits, \
                    patch("run_registered_evaluation.subprocess.Popen") as matches:
                with self.assertRaisesRegex(RuntimeError, "curricula are incomplete"):
                    evaluate(args)
                self.assertEqual(audits.call_count, 1)
                matches.assert_not_called()
            status = json.loads((Path(args.output) / "evaluation-status.json").read_text())
            self.assertTrue(Path(status["candidates"]["11"]["archive"]).exists())
            self.assertEqual(status["candidates"]["11"]["panels"], {})

    def test_panel_and_reference_vocabulary_changes_block_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            args = self.fixture(directory)
            (Path(args.plan) / "panel-C.json").write_text('{"changed":true}')
            with patch("run_registered_evaluation.subprocess.run") as audits:
                with self.assertRaisesRegex(ValueError, "sealed panel was modified"):
                    evaluate(args)
                audits.assert_not_called()
            (Path(directory) / "reference_base_vocab.json").write_bytes(b"different vocabulary")
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                evaluate(args)


if __name__ == "__main__":
    unittest.main()
