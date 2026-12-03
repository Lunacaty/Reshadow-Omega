import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

from run_generation_study import (WorkItem, WorkKind, assemble, episode_info, execute,
                                  quota_replacements, validate_release, study_lease, completed_result, digest)


class GenerationWorkflowContracts(unittest.TestCase):
    def test_recorded_file_hash_is_checked_before_reusing_completed_work(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / "source.pt", root / "result.txt"
            source.write_bytes(b"original frozen input")
            item = WorkItem("frozen-input", WorkKind.LEARNER, 0, None, {str(source): digest(source)},
                [sys.executable, "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('done')", str(target)],
                [str(target)])
            execute(root, item, os.environ.copy())
            source.write_bytes(b"changed frozen input")
            with self.assertRaisesRegex(ValueError, "snapshot changed"):
                execute(root, item, os.environ.copy())

    def test_only_one_writer_can_own_a_study(self):
        with tempfile.TemporaryDirectory() as directory:
            with study_lease(directory):
                with self.assertRaises(OSError):
                    with study_lease(directory):
                        self.fail("Concurrent writer entered the same experiment")
            with study_lease(directory):
                pass

    def test_complete_episode_and_row_quotas(self):
        fresh = [{"episode": i, "rows": 10, "version": 2} for i in range(3)]
        # One of four episodes is still most of the rows: it must be replaced.
        stale = [{"episode": 4, "rows": 100, "version": 1}]
        kept, rejected = quota_replacements(fresh, stale, .25)
        self.assertEqual(kept, [])
        self.assertEqual(rejected, stale)
        validate_release(2, fresh, .25)
        with self.assertRaisesRegex(ValueError, "quota"):
            validate_release(2, fresh + stale, .25)
        with self.assertRaisesRegex(ValueError, "lag"):
            validate_release(2, fresh + [{"episode": 5, "rows": 1, "version": 0}], .25)

    def test_exact_boundary_and_future_version(self):
        fresh = [{"episode": i, "rows": 10, "version": 2} for i in range(3)]
        stale = [{"episode": 4, "rows": 10, "version": 1}]
        self.assertEqual(quota_replacements(fresh, stale, .25), (stale, []))
        validate_release(2, fresh + stale, .25)
        with self.assertRaisesRegex(ValueError, "lag"):
            validate_release(2, [{"episode": 4, "rows": 10, "version": 3}], .25)

    def test_release_preserves_whole_frames_and_detects_corruption(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = [Path(directory) / name for name in ("first.episode", "second.episode")]
            for index, path in enumerate((first, second)):
                path.write_bytes(b"OTRAJ003" + struct.pack("<qi", 10 - index, 2) + bytes([index]) * 8)
            episodes = [episode_info(first), episode_info(second)]
            merged = Path(directory) / "release.otraj"
            assemble(merged, episodes)
            self.assertEqual(merged.read_bytes(), second.read_bytes() + first.read_bytes()[8:])
            with self.assertRaisesRegex(ValueError, "unique"):
                assemble(merged, [episodes[0], episodes[0]])
            first.write_bytes(first.read_bytes()[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "changed"):
                assemble(merged, episodes)

    def test_committed_work_is_not_reexecuted_or_silently_changed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "result.txt"
            command = [sys.executable, "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('result')", str(output)]
            work = WorkItem("test", WorkKind.SELFPLAY, 1, 0, {"model": "frozen"}, command, [str(output)])
            first = execute(root, work, os.environ.copy())
            second = execute(root, work, os.environ.copy())
            self.assertEqual(first, second)
            completed = {"candidate": str(output), "candidateSha256": digest(output), "elapsedSeconds": 99.5}
            (root / "result.json").write_text(json.dumps(completed))
            self.assertEqual(completed_result(root), completed)
            self.assertEqual(json.loads((root / "test.work.json").read_text())["item"]["behavior_version"], 0)
            output.write_text("changed")
            with self.assertRaisesRegex(ValueError, "changed"):
                execute(root, work, os.environ.copy())


if __name__ == "__main__":
    unittest.main()
