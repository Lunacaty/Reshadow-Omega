"""Immutable episode-split column caches and bounded CUDA transfer staging."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import errno
import hashlib
import json
import mmap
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
    "head_idx": np.int64, "dyn_valid": np.bool_, "chosen_action": np.int64,
    "dyn_scalars": np.float32, "dyn_hand_transform": np.int64,
}


ACTION_COLUMNS = ("act_kind", "act_src", "act_dst", "act_feats", "legal_mask", "target_pol")
CONTINUATION_PAGE = 128
CURRENT_EPISODE = b"OTRAJ010"
LEGACY_V008_EPISODE = b"OTRAJ008"
OTRAJ010_EXTRA_FIELDS = ("head_idx", "dyn_valid", "chosen_action", "dyn_pad", "dyn_scalars", "dyn_hand_transform")


def wire_dtype(dtype, entity_width, action_width):
    widths = {"feats": entity_width, "entity_feats": entity_width, "act_feats": action_width}
    return np.dtype([(field, dtype[field].base, (*dtype[field].shape[:-1], widths[field]))
                     if field in widths else (field, dtype[field]) for field in dtype.names])


def episode_wire_dtype(dtype, version):
    if version == CURRENT_EPISODE:
        return dtype
    if version == LEGACY_V008_EPISODE:
        return np.dtype([(f, dtype[f]) for f in dtype.names if f not in OTRAJ010_EXTRA_FIELDS])
    raise ValueError(f"Unsupported episode format {version!r}; V5 requires {CURRENT_EPISODE!r} or {LEGACY_V008_EPISODE!r}")


class DecisionPages:
    """Index decision heads and join the action columns of their continuation pages."""

    def __init__(self, rows):
        self.rows = rows
        self.heads = np.flatnonzero((rows["phase_flag"] & CONTINUATION_PAGE) == 0)
        counts = np.diff(self.heads, append=len(rows))
        self.wide = {int(head): int(count) for head, count in zip(self.heads, counts) if count > 1}
        self.single = self.heads[counts == 1] if self.wide else self.heads
        self.wide_heads = np.fromiter(self.wide, dtype=np.int64, count=len(self.wide))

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
            tail = slice(int(head) + 1, int(head) + count)
            for field, padded in result.items():
                action_width = batch[field].shape[1]
                padded[row, action_width:count * action_width] = self.rows[field][tail].reshape(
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
            encoding = episode_wire_dtype(dtype, version)
            file_size = os.fstat(source.fileno()).st_size
            while header := source.read(12):
                if len(header) != 12:
                    raise ValueError(f"{path}: incomplete episode header")
                episode, count = struct.unpack("<qi", header)
                if episode in seen_ids or not 1 <= count <= 100_000:
                    raise ValueError(f"{path}: invalid or duplicate episode {episode}")
                seen_ids.add(episode)
                offset = source.tell()
                size = count * encoding.itemsize
                if offset + size > file_size:
                    raise ValueError(f"{path}: incomplete episode {episode}")
                raw = source.read(size)
                rows = episode_rows(raw, encoding, version)
                if encoding != dtype:
                    upgraded = np.zeros(len(rows), dtype=dtype)
                    for field in encoding.names:
                        upgraded[field] = rows[field]
                    if "chosen_action" in dtype.names:
                        upgraded["chosen_action"] = -1
                    if "dyn_hand_transform" in dtype.names:
                        upgraded["dyn_hand_transform"] = -100
                    rows = upgraded
                digest = hashlib.blake2s(raw if version != b"OTRAJ002" else rows.tobytes(), digest_size=16).digest()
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
    if not frames:
        return np.empty(0, dtype=dtype)
    chunks = [None] * len(frames)
    by_path = {}
    for idx, frame in enumerate(frames):
        by_path.setdefault(frame[2], []).append((idx, frame))
    for path, entries in by_path.items():
        with path.open("rb") as source:
            for idx, (_, _, _, offset, count, version, _) in entries:
                source.seek(offset)
                encoding = episode_wire_dtype(dtype, version)
                rows = episode_rows(source.read(count * encoding.itemsize), encoding, version)
                if encoding != dtype:
                    expanded = np.zeros(count, dtype=dtype)
                    for field in dtype.names:
                        values = rows[field]
                        if dtype[field] == encoding[field]:
                            expanded[field] = values
                        else:
                            expanded[field][..., :values.shape[-1]] = values
                    rows = expanded
                chunks[idx] = rows
    return np.concatenate(chunks)


def _file_stamp(path):
    info = path.stat()
    return [info.st_size, info.st_mtime_ns]


def load_columnar_splits(paths, dtype, cache_directory, split_sources=None, *, verify_cache=False):
    paths = [Path(path).resolve() for path in paths]
    split_sources = paths if split_sources is None else [Path(path).resolve() for path in split_sources]
    if len(set(split_sources)) != len(split_sources):
        raise ValueError("Duplicate trajectory source")
    if not set(paths).issubset(split_sources):
        raise ValueError("Selected trajectories must be present in the split sources")
    sidecars = [sidecar for path in split_sources
                if (sidecar := Path(str(path) + ".split-lineage.json")).is_file()]
    source_files = split_sources + sidecars
    stamps = {str(path): _file_stamp(path) for path in source_files}
    inputs = {"protocol": "episode-columns-v7", "dtype": repr(dtype.descr),
              "sources": stamps, "selected": sorted(map(str, paths))}
    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    root = Path(cache_directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    destination = root / fingerprint
    published = False
    if not (destination / "manifest.json").is_file():
        digests = {str(path): file_digest(path) for path in source_files}
        if len({digests[str(path)] for path in split_sources}) != len(split_sources):
            raise ValueError("Duplicate trajectory file content")
        selected = set(paths)
        groups = [[frame for frame in group if frame[2] in selected]
                  for group in split_episode_frames(split_sources, dtype)]
        if split_sources == paths and not all(groups):
            raise ValueError("Train and validation both require independent episodes")
        temporary = Path(tempfile.mkdtemp(prefix="columns-", dir=root))
        try:
            manifest = {"inputs": inputs, "sourceHashes": digests, "groups": [], "files": {}}
            for index, episodes in enumerate(groups):
                directory = temporary / str(index)
                directory.mkdir()
                ordered_eps = sorted(episodes, key=lambda entry: (entry[0], entry[1]))
                length = sum(entry[4] for entry in ordered_eps)
                if not length:
                    for field in dtype.names:
                        path = directory / (field + ".npy")
                        np.save(path, np.empty((0, *dtype[field].shape), dtype[field].base))
                else:
                    columns = {
                        field: np.lib.format.open_memmap(
                            directory / (field + ".npy"), mode="w+",
                            dtype=dtype[field].base, shape=(length, *dtype[field].shape),
                        )
                        for field in dtype.names
                    }
                    file_handles = {}
                    try:
                        start = 0
                        for _, _, path, offset, count, version, _ in ordered_eps:
                            encoding = episode_wire_dtype(dtype, version)
                            pair = file_handles.get(path)
                            if pair is None:
                                fh = open(path, "rb")
                                mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
                                pair = (fh, mm)
                                file_handles[path] = pair
                            rows = np.frombuffer(pair[1], dtype=encoding, count=count, offset=offset)
                            for field in dtype.names:
                                values = rows[field]
                                if field == "phase_flag":
                                    values = values.copy()
                                    if version == b"OTRAJ002":
                                        values |= 4
                                        values[(values >> 4) == 3] |= 8
                                    elif np.any((values & 4) == 0):
                                        raise ValueError("missing target validity in episode")
                                col = columns[field]
                                if encoding[field] == dtype[field]:
                                    col[start:start + count] = values
                                else:
                                    col[start:start + count] = 0
                                    col[start:start + count, ..., :values.shape[-1]] = values
                                values = None
                            rows = None
                            start += count
                    finally:
                        for fh, mm in file_handles.values():
                            mm.close()
                            fh.close()
                        file_handles.clear()
                        for col in list(columns.values()):
                            col.flush()
                            if getattr(col, "_mmap", None) is not None:
                                col._mmap.close()
                        columns.clear()
                        col = None
                for field in dtype.names:
                    relative = f"{index}/{field}.npy"
                    column_path = temporary / relative
                    manifest["files"][relative] = {"stamp": _file_stamp(column_path), "sha256": file_digest(column_path)}
                manifest["groups"].append({"rows": length, "episodes": len(ordered_eps),
                    "episodeIds": [[frame[0].hex(), frame[1], frame[6].hex()] for frame in ordered_eps]})
            if any(_file_stamp(path) != stamps[str(path)] for path in source_files):
                raise ValueError("Trajectory sources changed while building the column cache")
            (temporary / "manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
            try:
                os.rename(temporary, destination)
                published = True
            except OSError as exc:
                if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY) or not (destination / "manifest.json").is_file():
                    raise
        finally:
            if temporary.exists():
                if temporary.parent.resolve() != root or not temporary.name.startswith("columns-"):
                    raise ValueError("Invalid temporary column directory")
                shutil.rmtree(temporary)
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    if manifest["inputs"] != inputs:
        raise ValueError("Column cache identity mismatch")
    if not published:
        if verify_cache and any(file_digest(path) != manifest["sourceHashes"][str(path)] for path in source_files):
            raise ValueError("Column cache source checksum mismatch")
        for path, expected in manifest["files"].items():
            column_path = destination / path
            if _file_stamp(column_path) != expected["stamp"] or (verify_cache and file_digest(column_path) != expected["sha256"]):
                raise ValueError(f"Column cache checksum mismatch: {path}")
    datasets = [ColumnarRows(destination / str(index), dtype, entry["rows"])
                for index, entry in enumerate(manifest["groups"])]
    validation = datasets[1][:]
    datasets[1].close()
    return datasets[0], validation, *[entry["episodes"] for entry in manifest["groups"]]


class DoubleBufferedBatches:
    """Prefetch rows without consuming any training RNG or advancing its sampling cursor."""
    def __init__(self, rows, permutation, start, size, device, columns=None):
        if device.type != "cuda":
            raise ValueError("Pinned double buffering requires CUDA")
        self.rows, self.permutation, self.size, self.device = rows, permutation, size, device
        self.offset = start
        self.stream = torch.cuda.Stream(device=device)
        self.columns = columns
        self.target_dtypes = {}
        if columns is None:
            if isinstance(rows, ColumnarRows):
                examples = {}
                for field, target_np_dtype in COLUMN_TYPES.items():
                    col = rows.columns[field]
                    examples[field] = torch.from_numpy(np.empty(col.shape[1:], dtype=col.dtype))
                    self.target_dtypes[field] = torch.from_numpy(np.empty((), dtype=target_np_dtype)).dtype
            else:
                examples = {field: torch.from_numpy(np.empty(rows.dtype[field].shape, dtype=dtype))
                            for field, dtype in COLUMN_TYPES.items()}
        elif len(permutation) == 0:
            examples = {}
        else:
            examples = {field: fetch(rows, field, permutation[:1])[0] for field, fetch in columns.items()}
        self.buffers = [{field: torch.empty((size, *value.shape), dtype=value.dtype, pin_memory=True)
                         for field, value in examples.items()} for _ in range(2)]
        self.completed = [None, None]
        self.generation = 0
        self.prefetch = ThreadPoolExecutor(max_workers=1, thread_name_prefix="omega-prefetch")
        self.ready = self._next_transfer()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def _next_transfer(self):
        return self.prefetch.submit(self._schedule) if self.prefetch is not None else self._schedule()

    def close(self):
        if self.prefetch is not None:
            self.prefetch.shutdown(wait=True, cancel_futures=True)
            self.prefetch = None

    def _schedule(self):
        if self.offset >= len(self.permutation):
            return None
        start = self.offset
        self.offset += self.size
        indices = self.permutation[start:start + self.size]
        count = len(indices)
        slot = self.generation % 2
        self.generation += 1
        if self.completed[slot] is not None:
            self.completed[slot].synchronize()
        host = self.buffers[slot]
        if self.columns is not None:
            batch = None
            if isinstance(self.rows, OnlineColumnarView):
                self.rows.fetch_batch_into(self.columns, indices, host, count)
            else:
                idx_t = indices if isinstance(indices, torch.Tensor) else torch.as_tensor(indices, dtype=torch.long)
                for field, fetch in self.columns.items():
                    if isinstance(self.rows, dict) and field in self.rows and isinstance(self.rows[field], torch.Tensor):
                        torch.index_select(self.rows[field], 0, idx_t, out=host[field][:count])
                    else:
                        host[field][:count].copy_(fetch(self.rows, field, indices))
        elif isinstance(self.rows, ColumnarRows):
            batch = None
            for field in COLUMN_TYPES:
                col = self.rows.columns[field]
                dest = host[field][:count].numpy()
                np.take(col, indices, axis=0, out=dest, mode="clip")
        else:
            raw = self.rows[indices]
            batch = None
            for field, dtype in COLUMN_TYPES.items():
                col_arr = np.ascontiguousarray(raw[field], dtype=dtype)
                host[field][:count].copy_(torch.from_numpy(col_arr))
        with torch.cuda.stream(self.stream):
            columns = {}
            for field, value in host.items():
                gpu_val = value[:count].to(self.device, non_blocking=True)
                target_dt = self.target_dtypes.get(field)
                if target_dt is not None and gpu_val.dtype != target_dt:
                    gpu_val = gpu_val.to(target_dt)
                columns[field] = gpu_val
            event = torch.cuda.Event()
            event.record(self.stream)
        self.completed[slot] = event
        return start, indices, batch, columns, event

    def __iter__(self):
        return self

    def __next__(self):
        transfer = self.ready.result() if self.prefetch is not None else self.ready
        if transfer is None:
            self.close()
            self.ready = None
            raise StopIteration
        start, indices, batch, columns, event = transfer
        stream = torch.cuda.current_stream(self.device)
        stream.wait_event(event)
        for column in columns.values():
            column.record_stream(stream)
        self.ready = self._next_transfer()
        return start, indices, batch, columns


ONLINE_STATE_COLUMNS = (
    "card_indices", "pad_mask", "entity_feats", "own_deck_bag", "obs_opp_bag",
    "true_opp_hid_bag", "true_slot_cards", "aux_targets", "opp_clan_idx",
    "wdl_label", "outcome_valid", "terminal_reward",
)
ONLINE_LAZY_COLUMNS = (
    "entity_feats", "act_feats", "own_deck_bag", "obs_opp_bag", "true_opp_hid_bag",
)


class OnlineLazyColumn:
    """Lazy row-indexed column view supporting mmap-backed deferred decoding and state deduplication."""

    def __init__(self, array, row_indices: np.ndarray, page_to_state: np.ndarray | None = None, target_dtype=None,
                 storage=None):
        self._storage = storage
        self._array = array
        self._row_indices = row_indices
        self._page_to_state = page_to_state
        self._target_dtype = target_dtype

    @property
    def shape(self):
        return (len(self._row_indices), *self._array.shape[1:])

    @property
    def ndim(self):
        return len(self.shape)

    def __len__(self):
        return len(self._row_indices)

    def _resolve(self, key):
        if isinstance(key, torch.Tensor):
            key = key.detach().cpu().numpy()
        selected = self._row_indices[key]
        if self._page_to_state is not None:
            selected = self._page_to_state[selected]
        return selected

    def __getitem__(self, key):
        resolved = self._resolve(key)
        raw = self._array[resolved]
        if isinstance(raw, torch.Tensor):
            return raw.to(self._target_dtype) if self._target_dtype is not None else raw
        # Integer indexing can leave a row backed by the mmap, even after its view is closed.
        arr = np.array(raw, copy=True) if isinstance(raw, np.memmap) else np.ascontiguousarray(raw)
        t = torch.from_numpy(arr)
        return t.to(self._target_dtype) if self._target_dtype is not None else t

    def fetch_into(self, indices, out):
        resolved = self._resolve(indices)
        if isinstance(self._array, torch.Tensor):
            out_t = torch.from_numpy(out)
            if self._array.dtype == out_t.dtype:
                torch.index_select(self._array, 0, torch.from_numpy(resolved), out=out_t)
            else:
                out_t.copy_(torch.index_select(self._array, 0, torch.from_numpy(resolved)).to(out_t.dtype))
        else:
            # Resolved indices are in bounds. The default mode="raise" buffers out internally.
            np.take(self._array, resolved, axis=0, out=out, mode="clip")

    def materialize(self) -> torch.Tensor:
        return self[slice(None)]


class _OnlineColumns:
    """Keep the mappings open until the last view or lazy column releases them."""

    def __init__(self, columns):
        self.columns = columns

    def __del__(self):
        for column in self.columns.values():
            mmap = getattr(column, "_mmap", None)
            if mmap is not None:
                mmap.close()


class OnlineColumnarView:
    """Zero-copy index-sliced view over an online PPO dataset (in-memory or mmap columnar cache)."""

    def __init__(self, columns: dict, row_indices: np.ndarray | None = None,
                 page_to_state: np.ndarray | None = None, lazy_fields: set | None = None,
                 state_fields: set | None = None, *, storage=None):
        self._storage = _OnlineColumns(columns) if storage is None else storage
        self._columns = self._storage.columns
        first = next(iter(columns.values()))
        total_rows = len(page_to_state) if page_to_state is not None else len(first)
        if row_indices is None:
            self._row_indices = np.arange(total_rows, dtype=np.int64)
        else:
            self._row_indices = np.asarray(row_indices, dtype=np.int64)
        self._is_identity = row_indices is None or (
            len(self._row_indices) == total_rows
            and np.array_equal(self._row_indices, np.arange(total_rows, dtype=np.int64))
        )
        self._page_to_state = page_to_state
        self._lazy_fields = set(lazy_fields or ())
        self._state_fields = set(state_fields or ())
        self._materialized_cache: dict = {}

    def __len__(self):
        return len(self._columns)

    @property
    def num_rows(self) -> int:
        return len(self._row_indices)

    def keys(self):
        return self._columns.keys()

    def __iter__(self):
        return iter(self._columns)

    def __contains__(self, key):
        return key in self._columns

    def get(self, key, default=None):
        return self[key] if key in self._columns else default

    def items(self):
        return [(k, self[k]) for k in self._columns]

    def values(self):
        return [self[k] for k in self._columns]

    def select(self, mask_or_indices) -> "OnlineColumnarView":
        """Zero-copy index slice without duplicating underlying feature tensors or mmaps."""
        if isinstance(mask_or_indices, torch.Tensor):
            mask_or_indices = mask_or_indices.detach().cpu().numpy()
        idx = self._row_indices[mask_or_indices]
        return OnlineColumnarView(
            self._columns,
            row_indices=idx,
            page_to_state=self._page_to_state,
            lazy_fields=self._lazy_fields,
            state_fields=self._state_fields,
            storage=self._storage,
        )

    def lazy_column(self, key: str) -> OnlineLazyColumn:
        pts = self._page_to_state if key in self._state_fields else None
        return OnlineLazyColumn(self._columns[key], self._row_indices, page_to_state=pts, storage=self._storage)

    def fetch_rows(self, key: str, batch_indices) -> torch.Tensor:
        """Fetch only the requested row indices for a column (deferred decoding for large mmap columns)."""
        return self.lazy_column(key)[batch_indices]

    def fetch_into(self, key: str, indices, out: np.ndarray):
        self.lazy_column(key).fetch_into(indices, out)

    def fetch_batch_into(self, fields, indices, host_buffers: dict, count: int):
        """Resolve row/state indices once per batch instead of repeating per column."""
        if isinstance(indices, torch.Tensor):
            idx_np = indices.detach().cpu().numpy()
        else:
            idx_np = np.asarray(indices, dtype=np.int64)
        row_idx = idx_np if self._is_identity else self._row_indices[idx_np]
        state_idx = self._page_to_state[row_idx] if self._page_to_state is not None else row_idx
        row_idx_t = None
        state_idx_t = None
        for field in fields:
            col = self._columns[field]
            dest = host_buffers[field][:count]
            sel = state_idx if field in self._state_fields else row_idx
            if isinstance(col, torch.Tensor):
                if field in self._state_fields:
                    if state_idx_t is None:
                        state_idx_t = torch.from_numpy(state_idx)
                    sel_t = state_idx_t
                else:
                    if row_idx_t is None:
                        row_idx_t = torch.from_numpy(row_idx)
                    sel_t = row_idx_t
                if col.dtype == dest.dtype:
                    torch.index_select(col, 0, sel_t, out=dest)
                else:
                    dest.copy_(torch.index_select(col, 0, sel_t))
            else:
                np.take(col, sel, axis=0, out=dest.numpy(), mode="clip")

    def __getitem__(self, key: str):
        if key not in self._columns:
            raise KeyError(key)
        if key in self._materialized_cache:
            return self._materialized_cache[key]
        col = self._columns[key]
        if isinstance(col, torch.Tensor) and self._is_identity and key not in self._state_fields:
            return col
        t = self.lazy_column(key).materialize()
        if key not in self._lazy_fields:
            self._materialized_cache[key] = t
        return t

    def close(self):
        self._materialized_cache.clear()
        self._columns = {}
        self._page_to_state = None
        self._storage = None


def online_columnar_view(tensors):
    # 263.md 6.1：全单页时 O(N) 直接跳过昂贵的 2D np.unique 字典序排序
    if "page_count" in tensors and bool((tensors["page_count"] <= 1).all()):
        return OnlineColumnarView(tensors, page_to_state=None, lazy_fields=set(ONLINE_LAZY_COLUMNS),
                                  state_fields=set()), len(tensors["page_count"])
    keys = np.column_stack((tensors["file_idx"].numpy(), tensors["decision_id"].numpy()))
    _, heads, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    if len(heads) == len(keys):
        # Fast zero-copy path when all rows are single-page decisions.
        return OnlineColumnarView(tensors, page_to_state=None, lazy_fields=set(ONLINE_LAZY_COLUMNS),
                                  state_fields=set()), len(heads)
    page_zero = np.flatnonzero(tensors["page_index"].numpy() == 0)
    heads[inverse[page_zero]] = page_zero
    fields = set(ONLINE_STATE_COLUMNS) & tensors.keys()
    columns = {key: value[heads] if key in fields else value for key, value in tensors.items()}
    return OnlineColumnarView(columns, page_to_state=inverse, lazy_fields=set(ONLINE_LAZY_COLUMNS),
                              state_fields=fields), len(heads)


@contextmanager
def _online_cache_transaction(cache_path):
    transaction = cache_path.with_name(f".{cache_path.name}.online-cache")
    transaction.mkdir(parents=True, exist_ok=True)
    previous = transaction / "previous"
    if transaction.resolve() != transaction or previous.resolve() != previous:
        raise ValueError("Invalid online cache transaction path")
    with (transaction / "writer.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            import time as _time
            if lock.tell() == 0:
                lock.write(b"0")
                lock.flush()
            deadline = _time.monotonic() + 120.0
            while True:
                lock.seek(0)
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if _time.monotonic() >= deadline:
                        raise
                    _time.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        # Closing the file releases the lock even if the publisher was interrupted.
        if not cache_path.exists() and previous.exists():
            previous.rename(cache_path)
        yield previous


def write_online_columnar_cache(cache_dir, tensors: dict, source_fingerprints: dict | None = None,
                                *, dataset_meta: dict | None = None) -> Path:
    """Persist online OTRAJ tensors into a deduplicated columnar mmap cache with lineage & page indices."""
    cache_path = Path(cache_dir).resolve()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    page_index = tensors["page_index"].detach().cpu().numpy()
    num_rows = len(page_index)
    if num_rows == 0 or bool((page_index == 0).all()):
        head_positions = np.arange(num_rows, dtype=np.int64)
        page_to_state = head_positions
    else:
        file_idx_np = tensors["file_idx"].detach().cpu().numpy() if "file_idx" in tensors else np.zeros(num_rows, dtype=np.int64)
        dec_id_np = tensors["decision_id"].detach().cpu().numpy() if "decision_id" in tensors else np.arange(num_rows, dtype=np.int64)
        keys = np.column_stack((file_idx_np, dec_id_np))
        _, head_positions, page_to_state = np.unique(keys, axis=0, return_index=True, return_inverse=True)
        page_zero = np.flatnonzero(page_index == 0)
        if len(page_zero):
            head_positions[page_to_state[page_zero]] = page_zero
        head_positions = head_positions.astype(np.int64, copy=False)
        page_to_state = page_to_state.astype(np.int64, copy=False)

    state_fields = [k for k in ONLINE_STATE_COLUMNS if k in tensors]
    # Build lineage index: lineage_id -> [row_indices...]
    lineage_np = tensors["lineage_id"].detach().cpu().numpy()
    unique_lineages, unique_counts = np.unique(lineage_np, return_counts=True)
    lineage_counts = {int(lid): int(cnt) for lid, cnt in zip(unique_lineages, unique_counts)}

    stage = Path(tempfile.mkdtemp(prefix=".online-cache-", dir=str(cache_path.parent)))
    try:
        np.save(stage / "_page_to_state.npy", page_to_state, allow_pickle=False)
        np.save(stage / "_head_positions.npy", head_positions.astype(np.int64), allow_pickle=False)
        columns_meta = {}
        for key, value in tensors.items():
            arr = value.detach().cpu().numpy()
            if key in state_fields:
                arr_to_save = np.ascontiguousarray(arr[head_positions])
                dedup = True
            else:
                arr_to_save = np.ascontiguousarray(arr)
                dedup = False
            np.save(stage / f"{key}.npy", arr_to_save, allow_pickle=False)
            columns_meta[key] = {
                "dtype": str(arr_to_save.dtype),
                "shape": list(arr_to_save.shape),
                "deduplicatedState": dedup,
            }
        manifest = {
            "version": 1,
            "format": "omega-online-columnar-v1",
            "numRows": int(num_rows),
            "numUniqueStates": int(len(head_positions)),
            "stateDeduplicationRatio": float(len(head_positions) / max(num_rows, 1)),
            "stateFields": state_fields,
            "lazyFields": [k for k in ONLINE_LAZY_COLUMNS if k in tensors],
            "lineageCounts": lineage_counts,
            "sourceFingerprints": source_fingerprints or {},
            "columns": columns_meta,
        }
        if dataset_meta is not None:
            manifest["datasetMeta"] = dataset_meta
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
        with _online_cache_transaction(cache_path) as previous:
            if previous.exists():
                shutil.rmtree(previous)
            if cache_path.exists():
                cache_path.rename(previous)
            try:
                stage.rename(cache_path)
            except BaseException:
                if previous.exists():
                    previous.rename(cache_path)
                raise
            # A Windows reader can still hold a mapping. Retry cleanup at the next write.
            if previous.exists():
                shutil.rmtree(previous, ignore_errors=True)
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
    return cache_path


def load_online_columnar_cache(cache_dir) -> tuple[OnlineColumnarView, dict]:
    """Open a deduplicated online columnar cache with read-only mmaps for deferred batch decoding."""
    cache_path = Path(cache_dir).resolve()
    with _online_cache_transaction(cache_path):
        manifest = json.loads((cache_path / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("format") != "omega-online-columnar-v1":
            raise ValueError(f"Unsupported online columnar cache format: {manifest.get('format')}")
        page_to_state = np.load(cache_path / "_page_to_state.npy", allow_pickle=False)
        columns = {}
        storage = _OnlineColumns(columns)
        for key, meta in manifest["columns"].items():
            mmap_mode = "r" if meta["shape"][0] > 0 else None
            columns[key] = np.load(cache_path / f"{key}.npy", mmap_mode=mmap_mode, allow_pickle=False)
        view = OnlineColumnarView(
            columns,
            page_to_state=page_to_state,
            lazy_fields=set(manifest.get("lazyFields", ONLINE_LAZY_COLUMNS)),
            state_fields=set(manifest.get("stateFields", ONLINE_STATE_COLUMNS)),
            storage=storage,
        )
    return view, manifest
