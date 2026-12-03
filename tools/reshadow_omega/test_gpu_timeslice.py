import json
import multiprocessing
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from gpu_timeslice import gpu_slice


def hold_lease(directory, ready):
    with gpu_slice("inference", directory=directory):
        ready.set()
        multiprocessing.Event().wait(30)


class GpuTimesliceContracts(unittest.TestCase):
    def test_disabled_service_does_not_synchronize(self):
        with patch.dict(os.environ, {}, clear=True):
            with gpu_slice("learning", lambda: self.fail("Disabled arbitration synchronized")):
                pass

    @unittest.skipUnless(os.name == "posix", "Remote Linux microbatch arbitration")
    def test_nested_batch_and_exception_release_the_lease(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = []
            with self.assertRaisesRegex(RuntimeError, "kernel error"):
                with gpu_slice("learning", lambda: completed.append(True), directory):
                    with gpu_slice("learning", lambda: self.fail("Nested work acquired a second lease"), directory):
                        raise RuntimeError("kernel error")
            self.assertEqual(completed, [True])
            with gpu_slice("inference", directory=directory):
                pass
            log = [json.loads(line) for line in (Path(directory) / "service.jsonl").read_text().splitlines()]
            self.assertEqual([row["role"] for row in log], ["learning", "inference"])
            self.assertEqual(list(Path(directory).glob("*.pending")), [])

    @unittest.skipUnless(os.name == "posix", "Remote Linux microbatch arbitration")
    def test_dead_service_owner_does_not_strand_other_work(self):
        with tempfile.TemporaryDirectory() as directory:
            ready = multiprocessing.Event()
            worker = multiprocessing.Process(target=hold_lease, args=(directory, ready))
            worker.start()
            try:
                self.assertTrue(ready.wait(10), "Worker did not acquire the lease")
            finally:
                worker.terminate()
                worker.join(10)
            with gpu_slice("learning", directory=directory):
                pass
            self.assertEqual(list(Path(directory).glob("*.pending")), [])


if __name__ == "__main__":
    unittest.main()
