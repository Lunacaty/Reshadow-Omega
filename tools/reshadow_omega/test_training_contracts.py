"""Focused regressions for trajectory compatibility and partial supervision."""
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

from train_omega import build_traj_dtype, load_trajectory_splits, terminal_head_losses, policy_target_loss
from training_columns import DecisionPages, OnlineColumnarView, split_episode_frames
from training_state import atomic_save, capture_rng, load_training_state, restore_rng


class TrainingContracts(unittest.TestCase):
    def test_shallow_roots_have_no_policy_gradient(self):
        logits = torch.zeros((2, 3), requires_grad=True)
        targets = torch.tensor([[0., 0., 0.], [0., 1., 0.]])
        loss = policy_target_loss(logits.log_softmax(dim=-1), targets)
        loss.backward()
        self.assertTrue(torch.equal(logits.grad[0], torch.zeros(3)))
        self.assertGreater(logits.grad[1].abs().sum().item(), 0)

    def test_optimizer_and_random_streams_resume_exactly(self):
        def step(model, optimizer, scheduler):
            optimizer.zero_grad()
            inputs = torch.rand((4, 3)) * np.random.uniform(.5, 1.5)
            model(inputs).square().mean().backward()
            optimizer.step()
            scheduler.step()
        torch.manual_seed(741)
        np.random.seed(382)
        model = torch.nn.Linear(3, 2)
        optimizer = torch.optim.AdamW(model.parameters(), lr=.02)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, 5)
        step(model, optimizer, scheduler)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "optimizer.pt"
            identity = {"hash": "fixture"}
            atomic_save({"version": 1, "identity": identity, "model": model.state_dict(),
                         "optimizer": optimizer.state_dict(), "scheduler": scheduler.state_dict(),
                         "rng": capture_rng()}, path)
            for _ in range(3):
                step(model, optimizer, scheduler)
            expected = {k: v.clone() for k, v in model.state_dict().items()}
            saved = load_training_state(path, identity)
            model.load_state_dict(saved["model"])
            optimizer.load_state_dict(saved["optimizer"])
            scheduler.load_state_dict(saved["scheduler"])
            restore_rng(saved["rng"])
            for _ in range(3):
                step(model, optimizer, scheduler)
            self.assertTrue(all(torch.equal(value, expected[key]) for key, value in model.state_dict().items()))
            with self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
                load_training_state(path, {"hash": "changed"})

    def write_episodes(self, directory, version, flags):
        path = Path(directory) / "fixture.otraj"
        from training_columns import episode_wire_dtype
        rows = np.zeros(1, dtype=episode_wire_dtype(build_traj_dtype(4), version))
        rows["phase_flag"] = flags
        rows["wdl"] = 2
        with path.open("wb") as output:
            output.write(version)
            for episode in (17, 18):
                output.write(struct.pack("<qi", episode, 1))
                rows["feats"][:, 0, 0] = episode / 100.0
                output.write(rows.tobytes())
        return path

    def test_reserialized_episode_cannot_cross_partitions(self):
        with tempfile.TemporaryDirectory() as directory:
            dtype = build_traj_dtype(4)
            first = self.write_episodes(directory, b"OTRAJ008", 4)
            second = Path(directory) / "renumbered.otraj"
            copied = bytearray(first.read_bytes())
            struct.pack_into("<q", copied, 8, 999)
            second.write_bytes(copied)
            for cache in (None, Path(directory) / "cache"):
                with self.assertRaisesRegex(ValueError, "duplicate episode content"):
                    load_trajectory_splits([first, second], dtype, cache)

    def test_wide_and_ordinary_decisions_share_one_batch_across_shards(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            dtype = build_traj_dtype(4)
            first, second = directory / "wide.otraj", directory / "narrow.otraj"
            rows = np.zeros(3, dtype=dtype)
            rows["phase_flag"] = [4, 132, 4]
            rows["act_cnt"] = [64, 1, 1]
            rows["legal_mask"][0] = 1
            rows["legal_mask"][1:, 0] = 1
            rows["target_pol"][1:, 0] = 1.
            rows["act_kind"][1, 0] = 9
            rows["feats"][2, 0, 0] = 1.
            first.write_bytes(b"OTRAJ008" + struct.pack("<qi", 91, 2) + rows[:2].tobytes())
            second.write_bytes(b"OTRAJ008" + struct.pack("<qi", 92, 1) + rows[2:].tobytes())
            a, b, _, _ = load_trajectory_splits([first, second], dtype)
            ca, cb, _, _ = load_trajectory_splits([second, first], dtype, directory / "cache")
            self.assertEqual((a.tobytes(), b.tobytes()), (ca[:].tobytes(), cb.tobytes()))
            ca.close()
            batch_rows = np.concatenate((a, b))
            pages = DecisionPages(batch_rows)
            batch = batch_rows[pages.heads]
            actions = pages.actions(batch, pages.heads, pages.width(pages.heads))
            self.assertEqual(len(batch), 2)
            wide = int(np.argmax(actions["legal_mask"].sum(axis=1)))
            self.assertEqual(actions["target_pol"][wide, 64], 1.)
            self.assertEqual(actions["act_kind"][wide, 64], 9)
            self.assertEqual(actions["legal_mask"][wide].sum(), 65)

    def test_shared_lineage_cannot_cross_any_partition(self):
        with tempfile.TemporaryDirectory() as directory:
            import json
            dtype = build_traj_dtype(4)
            path = Path(directory) / "grouped.otraj"
            rows = np.zeros(1, dtype=dtype)
            rows["phase_flag"] = 4
            with path.open("wb") as stream:
                stream.write(b"OTRAJ008")
                for i in range(8):
                    rows["feats"][0, 0, 0] = i
                    stream.write(struct.pack("<qi", i, 1) + rows.tobytes())
            Path(str(path) + ".split-lineage.json").write_text(json.dumps({str(i): str(i // 2) for i in range(8)}))
            groups = split_episode_frames([path], dtype)
            self.assertTrue(groups[0] and groups[1])
            self.assertFalse({row[6] for row in groups[0]} & {row[6] for row in groups[1]})

    def test_legacy_drill_outcomes_are_marked_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_episodes(directory, b"OTRAJ002", 3 << 4)
            train, validation, _, _ = load_trajectory_splits([str(path)], build_traj_dtype(4))
            rows = np.concatenate((train, validation))
            self.assertTrue(np.all((rows["phase_flag"] & 12) == 12))
            self.assertTrue(np.all((rows["phase_flag"] >> 4) == 3))
            self.assertTrue(np.all((rows["phase_flag"] & 3) == 0))

    def test_legacy_complete_games_keep_terminal_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_episodes(directory, b"OTRAJ002", 1 << 4)
            train, validation, _, _ = load_trajectory_splits([str(path)], build_traj_dtype(4))
            self.assertTrue(np.all((np.concatenate((train, validation))["phase_flag"] & 12) == 4))

    def test_new_frames_require_explicit_validity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_episodes(directory, b"OTRAJ008", 0)
            with self.assertRaisesRegex(ValueError, "missing target validity"):
                load_trajectory_splits([str(path)], build_traj_dtype(4))
            path = self.write_episodes(directory, b"OTRAJ008", 12)
            train, validation, _, _ = load_trajectory_splits([str(path)], build_traj_dtype(4))
            self.assertEqual(len(train) + len(validation), 2)

    def test_column_cache_preserves_episode_split_and_legacy_masks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_episodes(directory, b"OTRAJ002", 3 << 4)
            dtype = build_traj_dtype(4)
            expected_train, expected_val, train_count, val_count = load_trajectory_splits([str(path)], dtype)
            train, validation, actual_train_count, actual_val_count = load_trajectory_splits(
                [str(path)], dtype, str(Path(directory) / "columns"))
            self.assertEqual((train_count, val_count), (actual_train_count, actual_val_count))
            self.assertEqual(expected_train.tobytes(), train[:].tobytes())
            self.assertEqual(expected_val.tobytes(), validation.tobytes())
            self.assertEqual(expected_train[[0]].tobytes(), train[np.array([True])].tobytes())
            with patch("training_columns.file_digest", side_effect=AssertionError("Cache hit rehashed data")):
                train_again, _, _, _ = load_trajectory_splits([str(path)], dtype, str(Path(directory) / "columns"))
            self.assertEqual(expected_train.tobytes(), train_again[:].tobytes())
            train.close()
            train_again.close()
            column = next((Path(directory) / "columns").glob("*/0/wdl.npy"))
            original = column.stat()
            with column.open("r+b") as output:
                output.seek(-1, 2)
                output.write(b"\xff")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                load_trajectory_splits([str(path)], dtype, str(Path(directory) / "columns"))
            os.utime(column, ns=(original.st_atime_ns, original.st_mtime_ns))
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                load_trajectory_splits([str(path)], dtype, str(Path(directory) / "columns"), verify_cache=True)

    def test_online_cache_closes_after_final_view_with_retained_row(self):
        with tempfile.TemporaryDirectory() as directory:
            column = Path(directory) / "rows.npy"
            np.save(column, np.arange(6).reshape(3, 2))
            view = OnlineColumnarView({"rows": np.load(column, mmap_mode="r")})
            subset = view.select([0, 1])
            row = view.fetch_rows("rows", 1)
            view.close()
            torch.testing.assert_close(subset["rows"], torch.tensor([[0, 1], [2, 3]]))
            subset.close()
            column.unlink()
            torch.testing.assert_close(row, torch.tensor([2, 3]))

    def test_masked_terminal_heads_have_zero_gradient(self):
        logits = torch.zeros((2, 3), requires_grad=True)
        auxiliary = torch.zeros((2, 4), requires_grad=True)
        targets = torch.tensor([[float("nan")] * 4, [1.] * 4])
        valid = torch.tensor([False, True])
        outcome, future = terminal_head_losses(logits, torch.tensor([0, 2]), auxiliary, targets, valid)
        self.assertTrue(torch.isfinite(outcome + future))
        (outcome + future).backward()
        self.assertTrue(torch.equal(logits.grad[0], torch.zeros(3)))
        self.assertTrue(torch.equal(auxiliary.grad[0], torch.zeros(4)))
        self.assertGreater(logits.grad[1].abs().sum().item(), 0)
        self.assertGreater(auxiliary.grad[1].abs().sum().item(), 0)

    def test_all_unknown_outcomes_leave_policy_training_available(self):
        logits = torch.zeros((2, 3), requires_grad=True)
        auxiliary = torch.zeros((2, 4), requires_grad=True)
        outcome, future = terminal_head_losses(logits, torch.zeros(2, dtype=torch.long),
            auxiliary, torch.zeros((2, 4)), torch.zeros(2, dtype=torch.bool))
        (outcome + future).backward()
        self.assertEqual((outcome + future).item(), 0)
        self.assertEqual(logits.grad.abs().sum().item(), 0)
        self.assertEqual(auxiliary.grad.abs().sum().item(), 0)


if __name__ == "__main__":
    unittest.main()
