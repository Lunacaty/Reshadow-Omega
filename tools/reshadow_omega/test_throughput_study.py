import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bridge_checkpoint_sync import index_digest
from run_registered_evaluation import run_preflight
from run_throughput_study import backup_covers, validate_report


class ThroughputContracts(unittest.TestCase):
    def test_games_and_backend_are_validated_before_measuring_speed(self):
        counters = dict(cudaItems=42, simdItems=0, cudaFaults=0)
        matrix = dict(games=4, completedGames=4, invalidPairs=0, seconds=2, counters=counters,
            blocks=[dict(replays=[dict(sha256="trace")] * 4)], timing=dict(stages={}))
        self.assertEqual(validate_report("matrix", matrix, 4)["validGamesPerHour"], 7200)
        matrix["timing"]["stages"]["ecology-restored-games"] = dict(items=2)
        with self.assertRaisesRegex(ValueError, "Restored games"):
            validate_report("matrix", matrix, 4)
        matrix["timing"]["stages"]["ecology-restored-games"] = dict(items=0)
        counters["simdItems"] = 1
        with self.assertRaisesRegex(ValueError, "mixed or failed"):
            validate_report("matrix", matrix, 4)
        selfplay = dict(games=4, completeEpisodes=3, seconds=3, trajectory="frame-sha",
            currentCounters=dict(cudaItems=42, simdItems=0, cudaFaults=0), anchorCounters=None,
            timing=dict(stages={"selfplay-valid-games": dict(items=4)}))
        self.assertEqual(validate_report("selfplay", selfplay, 4)["validGames"], 4)
        selfplay["timing"]["stages"]["selfplay-valid-games"]["items"] = 3
        with self.assertRaisesRegex(ValueError, "exact valid-game budget"):
            validate_report("selfplay", selfplay, 4)

    def test_final_candidate_requires_locally_acknowledged_exact_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = dict(generation=5, files={"omega219-test/model.pt": dict(sha256="actual")})
            (root / "checkpoint-000005.json").write_text(json.dumps(manifest))
            (root / "acknowledged.json").write_text(json.dumps(dict(generation=5, indexSha256=index_digest(manifest))))
            self.assertTrue(backup_covers(root, {"/content/omega219-test/model.pt": "actual"}))
            self.assertFalse(backup_covers(root, {"/content/omega219-test/model.pt": "changed"}))
            manifest["files"]["omega219-test/model.pt"]["sha256"] = "changed"
            (root / "checkpoint-000005.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "acknowledgment differs"):
                backup_covers(root, {"/content/omega219-test/model.pt": "changed"})

    def test_preflight_is_once_only_and_tampering_blocks_sealed_work(self):
        from argparse import Namespace
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = Namespace(output=directory, assembly="assembly", dotnet="dotnet", reference="reference",
                             curricula="curricula", performance_games=20, performance_backup_directory=["backup"])
            status, runs, plan = {}, {11: dict(runDirectory="frozen-training")}, dict(trainingSeeds=[11])

            def completed(command, **kwargs):
                report = root / "throughput" / "throughput-status.json"
                report.parent.mkdir()
                report.write_text('{"state":"complete"}')
                self.assertEqual(command[command.index("--games") + 1], "20")
                self.assertEqual(command[command.index("--source-run") + 1], "frozen-training")

            with patch("run_registered_evaluation.subprocess.run", side_effect=completed) as launch:
                run_preflight(args, status, root / "status.json", runs, plan, {})
                run_preflight(args, status, root / "status.json", runs, plan, {})
                self.assertEqual(launch.call_count, 1)
                (root / "throughput" / "throughput-status.json").write_text('{"state":"changed"}')
                with self.assertRaisesRegex(ValueError, "evidence changed"):
                    run_preflight(args, status, root / "status.json", runs, plan, {})


if __name__ == "__main__":
    unittest.main()
