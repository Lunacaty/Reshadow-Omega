import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import bridge_checkpoint_sync as backup


class BridgeCheckpointContracts(unittest.TestCase):
    def test_failed_unacknowledged_snapshot_is_not_a_dependency(self):
        path = self.run / "model.pt"
        path.write_bytes(b"first state")
        first = self.snapshot()
        backup.apply_archive(first["archive"], self.local)
        remote = self.content / "backups"
        backup.acknowledge(remote, 1, backup.index_digest(first))
        path.write_bytes(b"state not downloaded")
        unpublished_locally = self.snapshot()
        path.write_bytes(b"latest desired state")
        latest = self.snapshot()
        self.assertEqual((latest["generation"], latest["previousGeneration"]), (3, 1))
        chain = backup.pending_chain(latest, 1, lambda generation: self.fail("Unacknowledged delta should be skipped"))
        self.assertEqual([item["generation"] for item in chain], [3])
        manifest_path = self.local / "local-manifest.json"
        original = manifest_path.read_bytes()
        altered = json.loads(original)
        altered["files"][next(iter(altered["files"]))]["sha256"] = "wrong-parent-index"
        manifest_path.write_text(json.dumps(altered))
        with self.assertRaisesRegex(ValueError, "parent index differs"):
            backup.apply_archive(latest["archive"], self.local)
        manifest_path.write_bytes(original)
        backup.apply_archive(latest["archive"], self.local)
        self.assertEqual((self.local / "content/source/game/.omega-work/train-one/model.pt").read_bytes(), b"latest desired state")
        backup.acknowledge(remote, 3, backup.index_digest(latest))
        with self.assertRaisesRegex(ValueError, "backwards"):
            backup.acknowledge(remote, 1, backup.index_digest(first))
        with self.assertRaisesRegex(ValueError, "index differs"):
            backup.acknowledge(remote, 3, "incorrect-checksum")

    def test_full_restore_roundtrip_and_existing_data_are_protected(self):
        self.root = self.content / "omega219-source"
        self.run = self.root / "game/.omega-work/train-one"
        self.run.mkdir(parents=True)
        config = json.loads(self.config.read_text())
        config["root"] = str(self.root)
        self.config.write_text(json.dumps(config))
        model = self.run / "model.pt"
        model.write_bytes(b"exact optimization checkpoint")
        record = self.snapshot()
        backup.apply_archive(record["archive"], self.local)
        bundle = self.directory / "restore.tgz"
        backup.bundle_backup(self.local, bundle)
        destination = self.directory / "new-instance"
        restored = backup.restore_bundle(bundle, destination)
        target = destination / "omega219-source/game/.omega-work/train-one/model.pt"
        self.assertEqual(target.read_bytes(), model.read_bytes())
        self.assertEqual(restored["restoredGeneration"], 1)
        backup.restore_bundle(bundle, destination)  # Identical partial restoration is resumable.
        target.write_bytes(b"another active run")
        with self.assertRaisesRegex(ValueError, "replace different existing data"):
            backup.restore_bundle(bundle, destination)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.content = self.directory / "remote"
        self.content.mkdir()
        self.root = self.content / "source"
        self.run = self.root / "game/.omega-work/train-one"
        self.run.mkdir(parents=True)
        self.plan = self.content / "plan"
        self.plan.mkdir()
        self.course = self.content / "course"
        self.course.mkdir()
        self.config = self.content / "config.json"
        self.config.write_text(json.dumps(dict(root=str(self.root), course=str(self.course),
            plan=str(self.plan), backup=str(self.content / "backups"), sourceArchive=str(self.content / "source.tgz"))))
        self.local = self.directory / "local"

    def snapshot(self):
        with patch.object(backup, "CONTENT_ROOT", self.content):
            return backup.snapshot(self.config)

    def test_incremental_restore_requires_every_generation(self):
        (self.run / "first.otraj").write_bytes(b"committed episode")
        first = self.snapshot()
        (self.run / "second.pt").write_bytes(b"optimizer state")
        second = self.snapshot()
        # A newly published snapshot must never hide an unacknowledged delta.
        with self.assertRaisesRegex(ValueError, "generation gap"):
            backup.apply_archive(second["archive"], self.local)
        backup.apply_archive(first["archive"], self.local)
        backup.apply_archive(second["archive"], self.local)
        self.assertEqual((self.local / "content/source/game/.omega-work/train-one/first.otraj").read_bytes(), b"committed episode")
        self.assertEqual((self.local / "content/source/game/.omega-work/train-one/second.pt").read_bytes(), b"optimizer state")
        third = self.snapshot()
        self.assertEqual(third["changed"], [])
        backup.apply_archive(third["archive"], self.local)
        self.assertEqual(json.loads((self.local / "local-manifest.json").read_text())["generation"], 3)

    def test_missing_unchanged_base_is_not_acknowledged(self):
        (self.run / "first.pt").write_bytes(b"weights")
        first = self.snapshot()
        backup.apply_archive(first["archive"], self.local)
        (self.local / "content/source/game/.omega-work/train-one/first.pt").unlink()
        second = self.snapshot()
        with self.assertRaisesRegex(ValueError, "base missing or corrupt"):
            backup.apply_archive(second["archive"], self.local)
        self.assertEqual(json.loads((self.local / "local-manifest.json").read_text())["generation"], 1)

    def test_corrupt_payload_and_path_escape_are_rejected(self):
        for name, payload, digest, expected in [
            ("model.pt", b"corrupt", backup.sha(b"correct"), "checksum"),
            ("../outside.pt", b"weights", backup.sha(b"weights"), "escaped")]:
            archive = self.directory / "invalid.tgz"
            manifest = dict(generation=1, previousGeneration=0, changed=[name],
                            files={name: dict(size=len(payload), sha256=digest)})
            with tarfile.open(archive, "w:gz") as package:
                data = json.dumps(manifest).encode()
                info = tarfile.TarInfo("manifest.json")
                info.size = len(data)
                package.addfile(info, io.BytesIO(data))
                info = tarfile.TarInfo("files/" + name)
                info.size = len(payload)
                package.addfile(info, io.BytesIO(payload))
            with self.assertRaisesRegex(ValueError, expected):
                backup.apply_archive(archive, self.local)
            self.assertFalse((self.local / "local-manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
