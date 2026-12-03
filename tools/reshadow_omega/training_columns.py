"""Immutable episode-split column caches and bounded CUDA transfer staging."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

import numpy as np
import torch

from training_state import file_digest


COLUMN_TYPES = {
    "phase_flag": np.int64, "card_idx": np.int64, "pad_mask": np.bool_, "feats": np.float32,
    "own_bag": np.float32, "opp_bag": np.float32, "opp_clan": np.int64,
    "act_kind": np.int64, "act_src": np.int64, "act_dst": np.int64, "act_feats": np.float32,
    "legal_mask": np.bool_, "target_pol": np.float32, "wdl": np.int64,
    "true_opp_hid_bag": np.float32, "true_slot_cards": np.int64, "aux_targets": np.float32,
}


ACTION_COLUMNS = ("act_kind", "act_src", "act_dst", "act_feats", "legal_mask", "target_pol")
CONTINUATION_PAGE = 128


class DecisionPages:
    """Index decision heads and join the action columns of their continuation pages."""

    def __init__(self, rows):
        self.rows = rows
        self.heads = np.flatnonzero((rows["phase_flag"] & CONTINUATION_PAGE) == 0)
        counts = np.diff(self.heads, append=len(rows))
        self.wide = {int(head): int(count) for head, count in zip(self.heads, counts) if count > 1}

    def width(self, heads):
        return max((self.wide.get(int(head), 1) for head in heads), default=1)

    def actions(self, batch, heads, width):
        result = {}
        for field in ACTION_COLUMNS:
            values = batch[field]
            shape = (len(values), width * values.shape[1], *values.shape[2:])
            padded = np.zeros(shape, dtype=values.dtype)
            padded[:, :values.shape[1]] = values
            result[field] = padded
        for row, head in enumerate(heads):
            count = self.wide.get(int(head), 1)
            if count == 1:
                continue
            tail = self.rows[int(head) + 1:int(head) + count]
            for field, padded in result.items():
                action_width = batch[field].shape[1]
                padded[row, action_width:count * action_width] = tail[field].reshape(
                    -1, *batch[field].shape[2:])
        return result


class ColumnarRows:
    def __init__(self, directory, dtype, length):
        self.dtype, self.length = dtype, length
        self.columns = {field: np.load(Path(directory) / (field + ".npy"), mmap_mode="r" if length else None, allow_pickle=False)
                        for field in dtype.names}
        for field, column in self.columns.items():
            if column.shape != (length, *dtype[field].shape) or column.dtype != dtype[field].base:
                raise ValueError(f"Column shape or type mismatch: {field}")

    def __len__(self):
        return self.length

    def close(self):
        """Release memory maps after all column views and consumers are finished."""
        for column in self.columns.values():
            if getattr(column, "_mmap", None) is not None:
                column._mmap.close()
        self.columns.clear()

    def __getitem__(self, key):
        if isinstance(key, str):
            return self.columns[key]
        shape = np.shape(self.columns[self.dtype.names[0]][key])
        result = np.empty(shape, dtype=self.dtype)
        for field, column in self.columns.items():
            result[field] = column[key]
        return result


def episode_rows(raw, dtype, version):
    rows = np.frombuffer(raw, dtype=dtype)
    if version == b"OTRAJ002":
        rows = rows.copy()
        phases = rows["phase_flag"]
        phases[(phases >> 4) == 3] |= 8
        phases |= 4
    elif np.any((rows["phase_flag"] & 4) == 0):
        raise ValueError("missing target validity in episode")
    continuation = np.flatnonzero(rows["phase_flag"] & CONTINUATION_PAGE)
    if len(continuation):
        action_width = rows.dtype["legal_mask"].shape[0]
        state_fields = ("wdl", "opp_clan", "card_idx", "pad_mask", "feats", "own_bag",
                        "opp_bag", "true_opp_hid_bag", "true_slot_cards", "aux_targets")
        for index in continuation:
            if (index == 0 or rows[index - 1]["act_cnt"] != action_width
                    or (int(rows[index]["phase_flag"]) & 127) != (int(rows[index - 1]["phase_flag"]) & 127)
                    or not 0 < rows[index]["act_cnt"] <= action_width
                    or any(not np.array_equal(rows[index - 1][field], rows[index][field], equal_nan=True)
                           for field in state_fields)):
                raise ValueError("Invalid continuation page in trajectory decision")
    return rows


def split_episode_frames(paths, dtype):
    paths = [Path(path).resolve() for path in paths]
    if len({path.name for path in paths}) != len(paths):
        raise ValueError("Duplicate trajectory source name")
    episodes = []
    seen_content = set()
    for path in paths:
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"{path}: required trajectory is missing or empty")
        seen_ids = set()
        lineage_path = Path(str(path) + ".split-lineage.json")
        lineage = json.loads(lineage_path.read_text(encoding="utf-8")) if lineage_path.is_file() else {}
        if not isinstance(lineage, dict) or any(not isinstance(key, str) or not isinstance(value, str) or not value
                                               for key, value in lineage.items()):
            raise ValueError(f"{path}: split lineage must map episode IDs to nonempty group names")
        with path.open("rb") as source:
            version = source.read(8)
            if version not in (b"OTRAJ002", b"OTRAJ003"):
                raise ValueError(f"{path}: explicit episode frames required")
            file_size = os.fstat(source.fileno()).st_size
            while header := source.read(12):
                if len(header) != 12:
                    raise ValueError(f"{path}: incomplete episode header")
                episode, count = struct.unpack("<qi", header)
                if episode in seen_ids or not 1 <= count <= 100_000:
                    raise ValueError(f"{path}: invalid or duplicate episode {episode}")
                seen_ids.add(episode)
                offset = source.tell()
                size = count * dtype.itemsize
                if offset + size > file_size:
                    raise ValueError(f"{path}: incomplete episode {episode}")
                raw = source.read(size)
                rows = episode_rows(raw, dtype, version)
                digest = hashlib.blake2s(raw if version == b"OTRAJ003" else rows.tobytes(), digest_size=16).digest()
                if digest in seen_content:
                    raise ValueError(f"{path}: duplicate episode content (episode={episode})")
                seen_content.add(digest)
                lineage_key = lineage.get(str(episode))
                if lineage_key is None and abs(episode) >= 1 << 32:
                    lineage_key = f"engine-episode:{episode}"
                group_key = hashlib.blake2s(lineage_key.encode(), digest_size=16).digest() if lineage_key else digest
                episodes.append((digest, episode, path, offset, count, version, group_key))
            if not seen_ids:
                raise ValueError(f"{path}: trajectory contains no episodes")
            if set(lineage) - {str(episode) for episode in seen_ids}:
                raise ValueError(f"{path}: split lineage includes unknown episode IDs")
    return partition_frames(episodes, lambda key: int.from_bytes(key[:4], "little") % 10 == 0)


def partition_frames(episodes, test_group):
    by_lineage = {}
    for frame in sorted(episodes):
        by_lineage.setdefault(frame[6], []).append(frame)
    groups = [[], []]
    for key, frames in sorted(by_lineage.items()):
        groups[int(test_group(key))].append(frames)
    if len(by_lineage) >= 2:
        if not groups[1]:
            groups[1].append(groups[0].pop(0))
        elif not groups[0]:
            groups[0].append(groups[1].pop())
    return [sorted(frame for collection in split for frame in collection) for split in groups]


def materialize_episode_frames(frames, dtype):
    chunks = []
    for _, _, path, offset, count, version, _ in frames:
        with path.open("rb") as source:
            source.seek(offset)
            chunks.append(episode_rows(source.read(count * dtype.itemsize), dtype, version))
    return np.concatenate(chunks) if chunks else np.empty(0, dtype=dtype)


def load_columnar_splits(paths, dtype, cache_directory, split_sources=None):
    paths = [Path(path).resolve() for path in paths]
    split_sources = paths if split_sources is None else [Path(path).resolve() for path in split_sources]
    if len(set(split_sources)) != len(split_sources):
        raise ValueError("Duplicate trajectory source")
    file_digests = {path: file_digest(path) for path in split_sources}
    if len(set(file_digests.values())) != len(file_digests):
        raise ValueError("Duplicate trajectory file content")
    inputs = {"protocol": "episode-columns-v6", "dtype": repr(dtype.descr),
              "sources": sorted(file_digests.values()),
              "selected": sorted(file_digests[path] for path in paths),
              "lineage": sorted([file_digests[path], file_digest(sidecar)]
                                for path in split_sources if (sidecar := Path(str(path) + ".split-lineage.json")).is_file())}
    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    root = Path(cache_directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    destination = root / fingerprint
    if not (destination / "manifest.json").is_file():
        selected = set(paths)
        groups = [[frame for frame in group if frame[2] in selected]
                  for group in split_episode_frames(split_sources, dtype)]
        if split_sources == paths and not all(groups):
            raise ValueError("Train and validation both require independent episodes")
        temporary = Path(tempfile.mkdtemp(prefix="columns-", dir=root))
        try:
            manifest = {"inputs": inputs, "groups": [], "files": {}}
            for index, episodes in enumerate(groups):
                directory = temporary / str(index)
                directory.mkdir()
                ordered_eps = sorted(episodes, key=lambda entry: (entry[0], entry[1]))
                length = sum(entry[4] for entry in ordered_eps)
                for field in dtype.names:
                    if not length:
                        path = directory / (field + ".npy")
                        np.save(path, np.empty((0, *dtype[field].shape), dtype[field].base))
                        manifest["files"][f"{index}/{field}.npy"] = file_digest(path)
                        continue
                    column = np.lib.format.open_memmap(directory / (field + ".npy"), mode="w+",
                        dtype=dtype[field].base, shape=(length, *dtype[field].shape))
                    start = 0
                    for _, _, path, offset, count, version, _ in ordered_eps:
                        rows = np.memmap(path, mode="r", dtype=dtype, offset=offset, shape=(count,))
                        values = rows[field]
                        if field == "phase_flag":
                            values = values.copy()
                            if version == b"OTRAJ002":
                                values |= 4
                                values[(values >> 4) == 3] |= 8
                            elif np.any((values & 4) == 0):
                                raise ValueError("missing target validity in episode")
                        column[start:start + count] = values
                        start += count
                    column.flush()
                    del column
                    relative = f"{index}/{field}.npy"
                    manifest["files"][relative] = file_digest(temporary / relative)
                manifest["groups"].append({"rows": length, "episodes": len(ordered_eps),
                    "episodeIds": [[frame[0].hex(), frame[1], frame[6].hex()] for frame in ordered_eps]})
            (temporary / "manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
            try:
                os.rename(temporary, destination)
            except FileExistsError:
                pass
        finally:
            if temporary.exists():
                if temporary.parent.resolve() != root or not temporary.name.startswith("columns-"):
                    raise ValueError("Invalid temporary column directory")
                shutil.rmtree(temporary)
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    if manifest["inputs"] != inputs:
        raise ValueError("Column cache identity mismatch")
    for path, expected in manifest["files"].items():
        if file_digest(destination / path) != expected:
            raise ValueError(f"Column cache checksum mismatch: {path}")
    datasets = [ColumnarRows(destination / str(index), dtype, entry["rows"])
                for index, entry in enumerate(manifest["groups"])]
    validation = datasets[1][:]
    datasets[1].close()
    return datasets[0], validation, *[entry["episodes"] for entry in manifest["groups"]]


class DoubleBufferedBatches:
    """Prefetch rows without consuming any training RNG or advancing its sampling cursor."""
    def __init__(self, rows, permutation, start, size, device):
        if device.type != "cuda":
            raise ValueError("Pinned double buffering requires CUDA")
        self.rows, self.permutation, self.size, self.device = rows, permutation, size, device
        self.offset = start
        self.stream = torch.cuda.Stream(device=device)
        self.buffers = [{field: torch.empty((size, *rows.dtype[field].shape),
            dtype=torch.from_numpy(np.empty((), dtype=dtype)).dtype, pin_memory=True)
            for field, dtype in COLUMN_TYPES.items()} for _ in range(2)]
        self.completed = [None, None]
        self.generation = 0
        self.ready = self._schedule()

    def _schedule(self):
        if self.offset >= len(self.permutation):
            return None
        start = self.offset
        self.offset += self.size
        indices = self.permutation[start:start + self.size]
        batch = self.rows[indices]
        slot = self.generation % 2
        self.generation += 1
        if self.completed[slot] is not None:
            self.completed[slot].synchronize()
        host = self.buffers[slot]
        for field, dtype in COLUMN_TYPES.items():
            host[field][:len(batch)].copy_(torch.from_numpy(batch[field].astype(dtype, copy=True)))
        with torch.cuda.stream(self.stream):
            columns = {field: value[:len(batch)].to(self.device, non_blocking=True) for field, value in host.items()}
            event = torch.cuda.Event()
            event.record(self.stream)
        self.completed[slot] = event
        return start, indices, batch, columns, event

    def __iter__(self):
        return self

    def __next__(self):
        if self.ready is None:
            raise StopIteration
        start, indices, batch, columns, event = self.ready
        stream = torch.cuda.current_stream(self.device)
        stream.wait_event(event)
        for column in columns.values():
            column.record_stream(stream)
        self.ready = self._schedule()
        return start, indices, batch, columns
