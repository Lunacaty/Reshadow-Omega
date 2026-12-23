"""Native V10 transport and vectorized batch construction for V10 & V9 models."""
from __future__ import annotations

from dataclasses import dataclass
import mmap
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time
from typing import Optional

import numpy as np

HELLO = b"RV10LIVE"
HELLO_CACHED_ROLE = b"RV10LIV2"
HELLO_TELEMETRY = b"RV10LIV3"
HELLO_OPERATING_TELEMETRY = b"RV10LIV4"
HELLO_V106_PROBES = b"RV10LIV5"
OPERATING_TELEMETRY_DIM = 19
V106_PROBE_DIM = 8
V106_PROBE_CLIP = 8.0
OBS_MAGIC = 0x4F303156
OPTION_FIELDS = (
    "step",
    "kind",
    "entity_index",
    "mode_id",
    "native_index",
    "source_rule",
    "target_rule",
    "product_rule",
    "operator_rule",
    "multiplicity",
    "selected",
)
CANCEL_STEP = 7
EXTRA_OPT_DIM = 16
EP_TELEMETRY_DIM = 24
EP_TELEMETRY_FIELDS = (
    "turns",
    "steps",
    "hit_step_limit",
    "auto_end_turns",
    "max_combo",
    "max_turn_face_dmg",
    "zero_cost_avg_held_turns",
    "zero_cost_held_ge2_count",
    "fuse_count",
    "fuse_materials_total",
    "normal_evolves",
    "super_evolves",
    "p0_life",
    "p1_life",
    "p0_deck_count",
    "p0_cemetery_count",
    "p0_banished_count",
    "spells_played",
    "followers_played",
    "amulets_played",
    "fuse_transform_count",
    "lethal_turn",
    "max_option_width",
    "mulligan_tossed_count",
)
MAX_EVENTS_MODEL = 32
SPEC_DIMS = (98, 128, 32, 36)
INVALID, ONGOING, DRAW = -3, -2, -1

_OBS_HEADER_STRUCT = struct.Struct("<IiiiBiii")
_LANE_HEADER_STRUCT = struct.Struct("<8i")
_OPT_ROW_STRUCT = struct.Struct("<11i16f")
_OPT_ROW_DTYPE = np.dtype([("ints", "<i4", (11,)), ("floats", "<f4", (EXTRA_OPT_DIM,))])


def default_transport() -> str:
    return "shm" if sys.platform.startswith("linux") else "pipe"


def resolve_transport(transport: str) -> str:
    if transport == "auto":
        return default_transport()
    if transport not in ("pipe", "shm"):
        raise ValueError("V10 transport must be auto, pipe, or shm")
    return transport


def _read_exact(pipe, length, scratch=None):
    if isinstance(pipe, _ArenaReader):
        return pipe.read_slice(length)
    if scratch is not None and length <= len(scratch):
        view = memoryview(scratch)[:length]
        pos = 0
        while pos < length:
            n = pipe.readinto(view[pos:])
            if not n:
                raise EOFError(f"V10 bridge closed after {pos}/{length} bytes")
            pos += n
        return view
    buf = bytearray(length)
    view = memoryview(buf)
    pos = 0
    while pos < length:
        n = pipe.readinto(view[pos:])
        if not n:
            raise EOFError(f"V10 bridge closed after {pos}/{length} bytes")
        pos += n
    return buf


def _ints(pipe, n, scratch=None):
    if n == 0:
        return ()
    raw = _read_exact(pipe, n * 4, scratch)
    try:
        return struct.unpack(f"<{n}i", raw)
    finally:
        if isinstance(raw, memoryview):
            raw.release()


def _array(pipe, dtype, expected=None, scratch=None):
    n, = _ints(pipe, 1, scratch)
    if n < 0 or (expected is not None and expected != n):
        raise ValueError(f"V10 inconsistent array extent {n}, expected {expected}")
    byte_len = n * 4
    if isinstance(pipe, _ArenaReader):
        arr = pipe.read_ndarray(dtype, n)
        arr.flags.writeable = False
        return arr
    buf = bytearray(byte_len)
    view = memoryview(buf)
    pos = 0
    while pos < byte_len:
        got = pipe.readinto(view[pos:])
        if not got:
            raise EOFError(f"V10 bridge closed after {pos}/{byte_len} bytes")
        pos += got
    result = np.frombuffer(view.toreadonly(), dtype=dtype)
    result.flags.writeable = False
    return result


def _observation(pipe, scratch=None):
    hdr_raw = _read_exact(pipe, _OBS_HEADER_STRUCT.size, scratch)
    try:
        magic, version, seat, turn, prompt, e, t, a = _OBS_HEADER_STRUCT.unpack(hdr_raw)
    finally:
        if isinstance(hdr_raw, memoryview):
            hdr_raw.release()
    if magic != OBS_MAGIC or version != 1 or seat not in (0, 1) or prompt not in (0, 1):
        raise ValueError("Unsupported V10 canonical observation")
    if min(turn, e, t, a) < 0:
        raise ValueError("Negative V10 canonical observation dimension")
    g, de, dt, da = SPEC_DIMS
    f32, i32 = "<f4", "<i4"
    out = dict(seat=seat, turn=turn, is_choice_prompt=bool(prompt))
    out["global_vec"] = _array(pipe, f32, g, scratch)
    out["summary_snapshot"] = _array(pipe, f32, 16, scratch)
    out["entity"] = _array(pipe, f32, e * de, scratch).reshape(e, de)
    out["entity_rule"] = _array(pipe, i32, e, scratch)
    out["event"] = _array(pipe, f32, t * dt, scratch).reshape(t, dt)
    out["event_subject_rule"] = _array(pipe, i32, t, scratch)
    out["event_target_rule"] = _array(pipe, i32, t, scratch)
    out["legal"] = _array(pipe, f32, a * da, scratch).reshape(a, da)
    for name in ("subject", "target", "action_rule", "product_rule"):
        out[name] = _array(pipe, i32, a, scratch)
    ptr = out["material_ptr"] = _array(pipe, i32, a + 1, scratch)
    if ptr[0] or (ptr[1:] < ptr[:-1]).any():
        raise ValueError("Malformed V10 material pointers")
    out["material_idx"] = _array(pipe, i32, int(ptr[-1]), scratch)
    out["own_hand_rows"] = _array(pipe, i32, None, scratch)
    out["own_hand_held_turns"] = _array(pipe, i32, len(out["own_hand_rows"]), scratch)
    for key in ("subject", "target"):
        if ((out[key] < -1) | (out[key] >= e)).any():
            raise ValueError(f"V10 invalid {key} entity reference")
    if ((out["material_idx"] < 0) | (out["material_idx"] >= e)).any():
        raise ValueError("V10 invalid material entity reference")
    rows = out["own_hand_rows"]
    if ((rows < 0) | (rows >= e)).any() or (out["own_hand_held_turns"] < -1).any():
        raise ValueError("V10 invalid own-hand observation")
    return out


class _ArenaReader:
    """Each Unix doorbell publishes one immutable-until-next-command payload."""

    def __init__(self, peer, filename):
        self._control = peer.makefile("rb", buffering=0)
        with open(filename, "rb") as src:
            self._arena = mmap.mmap(src.fileno(), 0, access=mmap.ACCESS_READ)
        self._position = self._end = 0

    def begin_frame(self):
        self.assert_frame_consumed()
        raw = _read_exact(self._control, 8)
        self._end, = struct.unpack("<Q", raw)
        if not 1 <= self._end <= len(self._arena):
            raise ValueError("V10 SHM invalid published frame length")
        self._position = 0

    def read_slice(self, count):
        if self._position + count > self._end:
            raise EOFError(f"V10 SHM frame ended at {self._position}/{self._end} (need {count})")
        pos = self._position
        self._position = pos + count
        return memoryview(self._arena)[pos : pos + count]

    def read_ndarray(self, dtype, count):
        dt = np.dtype(dtype)
        byte_len = count * dt.itemsize
        if self._position + byte_len > self._end:
            raise EOFError(f"V10 SHM frame ended at {self._position}/{self._end} (need {byte_len})")
        pos = self._position
        self._position = pos + byte_len
        # P0 fix: detach from mutable SHM ring buffer so saved frames/observations are never overwritten.
        return np.frombuffer(self._arena, dtype=dt, count=count, offset=pos).copy()

    def readinto(self, dst):
        if not len(dst) or self._position == self._end:
            return 0
        count = min(len(dst), self._end - self._position)
        buf = memoryview(self._arena)[self._position : self._position + count]
        try:
            dst[:count] = buf
        finally:
            buf.release()
        self._position += count
        return count

    def assert_frame_consumed(self):
        if self._position != self._end:
            raise ValueError("V10 SHM payload has unexpected trailing bytes")

    def close(self):
        self._arena.close()
        self._control.close()


def _read_v106_probe(pipe, scratch=None):
    flag_raw = _read_exact(pipe, 1, scratch)
    try:
        present = flag_raw[0]
    finally:
        if isinstance(flag_raw, memoryview):
            flag_raw.release()
    if present == 0:
        return None
    if present != 1:
        raise ValueError(f"Invalid V10.6 probe presence flag: {present}")
    meta = _ints(pipe, 9, scratch)
    (
        hand_count,
        is_critical_zero,
        hand_has_finisher,
        legal_zero_count,
        ledger_rem_finisher,
        ledger_rem_recycler,
        max_pp,
        room,
        neg_delta_count,
    ) = meta
    if hand_count < 0 or hand_count > 16:
        raise ValueError(f"Invalid V10.6 probe hand_count: {hand_count}")
    is_arena = isinstance(pipe, _ArenaReader)

    def _read_vec(dtype, count):
        if count == 0:
            return np.empty((0,), dtype=dtype)
        dt = np.dtype(dtype)
        if is_arena:
            arr = pipe.read_ndarray(dt, count)
        else:
            raw = _read_exact(pipe, count * dt.itemsize)
            arr = np.frombuffer(raw, dtype=dt).copy()
        arr.flags.writeable = False
        return arr

    hand_rows = _read_vec("<i4", hand_count)
    hand_ast_role = _read_vec("<i4", hand_count)
    hand_eff_cost = _read_vec("<i4", hand_count)
    raw_delta = _read_vec("<f4", hand_count * V106_PROBE_DIM).reshape(hand_count, V106_PROBE_DIM)
    valid_u8 = _read_vec("u1", hand_count * V106_PROBE_DIM).reshape(hand_count, V106_PROBE_DIM)
    valid = valid_u8 != 0
    valid.flags.writeable = False
    base_capacity = _read_vec("<f4", V106_PROBE_DIM)
    cond_valid = _read_vec("u1", V106_PROBE_DIM) != 0
    cond_valid.flags.writeable = False
    norm_target = np.clip(raw_delta, -V106_PROBE_CLIP, V106_PROBE_CLIP) / V106_PROBE_CLIP
    norm_target.flags.writeable = False
    return {
        "hand_count": int(hand_count),
        "is_critical_zero": bool(is_critical_zero),
        "hand_has_finisher": bool(hand_has_finisher),
        "legal_zero_count": int(legal_zero_count),
        "ledger_rem_finisher": int(ledger_rem_finisher),
        "ledger_rem_recycler": int(ledger_rem_recycler),
        "max_pp": int(max_pp),
        "room": int(room),
        "neg_delta_count": int(neg_delta_count),
        "hand_rows": hand_rows,
        "hand_ast_role": hand_ast_role,
        "hand_eff_cost": hand_eff_cost,
        "raw_delta": raw_delta,
        "norm_target": norm_target,
        "valid": valid,
        "base_capacity": base_capacity,
        "cond_valid": cond_valid,
    }


def default_arena_bytes(count: int) -> int:
    return max(64 * 1024 * 1024, int(count) * 256 * 1024)


class V10Client:
    def __init__(
        self,
        dll,
        count,
        matchups=None,
        *,
        cwd=None,
        process_args=(),
        transport="pipe",
        arena_bytes=None,
        startup_timeout=90,
        crucible_full_heal_bot: bool = False,
        fixed_decks: bool = False,
        emit_v106_probes: bool = False,
    ):
        transport = resolve_transport(transport)
        self.transport = transport
        self.count = int(count)
        if self.count <= 0:
            raise ValueError("Expected at least one lane")
        if arena_bytes is None:
            arena_bytes = default_arena_bytes(self.count)
        if matchups is None:
            matchups = np.full((self.count, 3), -1, dtype="<i4")
        elif np.shape(matchups) == (self.count, 2):
            pairs = self._checked_ints(matchups, (self.count, 2))
            matchups = np.concatenate((pairs, np.full((self.count, 1), -1, dtype="<i4")), axis=1)
        else:
            matchups = self._checked_ints(matchups, (self.count, 3))
        if not np.isin(matchups[:, 2], (-1, 0, 1)).all():
            raise ValueError("legacySeat must be disabled (-1) or a valid seat")
        self._arena_dir = self._socket = self._reader = None
        self._process = None
        self._scratch = bytearray(65536)
        self.frames = []
        command = ["dotnet", str(Path(dll).resolve(strict=True))]
        proc_env = os.environ.copy()
        if crucible_full_heal_bot:
            proc_env["RESHADOW_V10_CRUCIBLE_BOT"] = "1"
        if fixed_decks:
            proc_env["RESHADOW_V10_FIXED_DECKS"] = "1"
        if emit_v106_probes:
            proc_env["RESHADOW_V106_PROBES"] = "1"
        try:
            if transport == "pipe":
                self._process = subprocess.Popen(
                    command + ["--v10-live", str(self.count), *map(str, process_args)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    cwd=cwd,
                    env=proc_env,
                )
                self._reader = self._process.stdout
            elif transport == "shm":
                if not sys.platform.startswith("linux") or arena_bytes < 4096:
                    raise ValueError("V10 SHM requires Linux and an arena of at least 4096 bytes")
                self._arena_dir = tempfile.TemporaryDirectory(prefix="rv10-", dir="/dev/shm")
                root = Path(self._arena_dir.name)
                frame, endpoint = root / "frame", root / "bell"
                self._process = subprocess.Popen(
                    command + ["--v10-shm", str(self.count), str(frame), str(endpoint), str(arena_bytes), *map(str, process_args)],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    cwd=cwd,
                    env=proc_env,
                )
                self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                deadline = time.monotonic() + startup_timeout
                while True:
                    try:
                        self._socket.connect(str(endpoint))
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        if self._process.poll() is not None or time.monotonic() >= deadline:
                            raise RuntimeError("V10 native SHM server did not start")
                        time.sleep(0.02)
                pid, uid, _ = struct.unpack("3i", self._socket.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                if uid != os.geteuid() or pid != self._process.pid:
                    raise PermissionError("Unexpected V10 SHM doorbell peer")
                self._reader = _ArenaReader(self._socket, frame)
                self._reader.begin_frame()
            else:
                raise ValueError("V10 transport must be pipe or shm")
            ver_raw = _read_exact(self._reader, 8, self._scratch)
            try:
                version = bytes(ver_raw)
            finally:
                if isinstance(ver_raw, memoryview):
                    ver_raw.release()
            if version not in (HELLO, HELLO_CACHED_ROLE, HELLO_TELEMETRY, HELLO_OPERATING_TELEMETRY, HELLO_V106_PROBES):
                raise ValueError("Wrong V10 bridge handshake")
            self._cached_role = version in (HELLO_CACHED_ROLE, HELLO_TELEMETRY, HELLO_OPERATING_TELEMETRY, HELLO_V106_PROBES)
            self._has_telemetry = version in (HELLO_TELEMETRY, HELLO_OPERATING_TELEMETRY, HELLO_V106_PROBES)
            self._has_operating_telemetry = version in (HELLO_OPERATING_TELEMETRY, HELLO_V106_PROBES)
            self._has_v106_probes = version == HELLO_V106_PROBES
            if _ints(self._reader, 1, self._scratch) != (self.count,):
                raise ValueError("V10 bridge lane count mismatch")
            if isinstance(self._reader, _ArenaReader):
                self._reader.assert_frame_consumed()
            self._write(matchups)
            self.frames = self._read_batch()
        except BaseException:
            self.close(graceful=False)
            raise

    @staticmethod
    def _checked_ints(values, shape):
        values = np.asarray(values)
        if values.shape != shape or values.dtype.kind not in "iu":
            raise ValueError(f"Expected integer values of shape {shape}")
        lim = np.iinfo(np.int32)
        if (values < lim.min).any() or (values > lim.max).any():
            raise ValueError("Outside protocol int32 range")
        return np.ascontiguousarray(values, dtype="<i4")

    def _write(self, values):
        payload = values.tobytes(order="C")
        if self._socket is not None:
            self._socket.sendall(payload)
        else:
            self._process.stdin.write(payload)
            self._process.stdin.flush()

    def _read_batch(self):
        pipe = self._reader
        scratch = self._scratch
        is_arena = isinstance(pipe, _ArenaReader)
        if is_arena:
            pipe.begin_frame()
        if _ints(pipe, 1, scratch) != (self.count,):
            raise ValueError("V10 step returned an unexpected lane count")
        frames = []
        for lane in range(self.count):
            hdr_raw = _read_exact(pipe, _LANE_HEADER_STRUCT.size, scratch)
            try:
                seat, deck, outcome, episode, n, minimum, maximum, turns = _LANE_HEADER_STRUCT.unpack(hdr_raw)
            finally:
                if isinstance(hdr_raw, memoryview):
                    hdr_raw.release()
            if seat not in (0, 1) or outcome not in (-3, -2, -1, 0, 1) or episode < 0 or n < 1:
                raise ValueError("Invalid V10 lane frame")
            if is_arena:
                prior = pipe.read_ndarray("<f4", 15)
                prior.flags.writeable = False
            else:
                prior = np.frombuffer(memoryview(_read_exact(pipe, 15 * 4)).toreadonly(), dtype="<f4")
                prior.flags.writeable = False
            if not np.isfinite(prior).all() or (prior < 0).any() or not np.isclose(prior.sum(dtype=np.float64), 1.0, atol=1e-5, rtol=0):
                raise ValueError("Invalid V10 publicly conditioned opponent roster prior")
            if self._cached_role:
                flag_raw = _read_exact(pipe, 1, scratch)
                try:
                    present = flag_raw[0]
                finally:
                    if isinstance(flag_raw, memoryview):
                        flag_raw.release()
            else:
                present = 1
            if present == 1:
                obs = _observation(pipe, scratch)
                v106_probe = _read_v106_probe(pipe, scratch) if self._has_v106_probes else None
            elif present == 0 and outcome == ONGOING and lane < len(self.frames):
                old = self.frames[lane]
                if old["episode"] != episode or old["seat"] != seat or old["deck"] != deck:
                    raise ValueError("V10 cached role attempted across game or actor boundary")
                obs = old["observation"]
                v106_probe = old.get("v106_probe")
            else:
                raise ValueError("Invalid V10 cached role presence flag")
            if seat != obs["seat"]:
                raise ValueError("V10 frame actor disagrees with role observation")
            native_count = len(obs["legal"])
            opt_mat = np.empty((n, 12), dtype=np.int32)
            opt_ext = np.empty((n, EXTRA_OPT_DIM), dtype=np.float32)
            options = []
            for j in range(n):
                row_raw = _read_exact(pipe, _OPT_ROW_STRUCT.size, scratch)
                try:
                    unpacked = _OPT_ROW_STRUCT.unpack(row_raw)
                finally:
                    if isinstance(row_raw, memoryview):
                        row_raw.release()
                vals = unpacked[:11]
                ext = unpacked[11:]
                count, = _ints(pipe, 1, scratch)
                if not 0 <= count <= native_count:
                    raise ValueError("V10 option has invalid native action support")
                if count == 0:
                    members = ()
                elif is_arena:
                    m_arr = pipe.read_ndarray("<i4", count)
                    if ((m_arr < 0) | (m_arr >= native_count)).any():
                        raise ValueError("V10 option has invalid/duplicate native leaf")
                    members = tuple(m_arr.tolist())
                    if len(set(members)) != count:
                        raise ValueError("V10 option has invalid/duplicate native leaf")
                else:
                    members = _ints(pipe, count, scratch)
                    if any(not 0 <= member < native_count for member in members) or len(set(members)) != count:
                        raise ValueError("V10 option has invalid/duplicate native leaf")
                if vals[0] == CANCEL_STEP and (
                    count != 0 or vals[1:9] != (-1,) * 8 or vals[9:] != (1, 0)
                    or any(o["step"] == CANCEL_STEP for o in options)
                    or not obs["is_choice_prompt"]
                ):
                    raise ValueError("Invalid V10 preaction CANCEL option")
                ni = vals[4]
                if ni < -1 or (ni >= 0 and count > 0 and members != (ni,)):
                    raise ValueError("V10 terminal prefix disagrees with its leaf support")
                if vals[9] < 1:
                    raise ValueError("V10 option multiplicity must be >= 1")
                opt_mat[j, :11] = vals
                opt_mat[j, 11] = count
                opt_ext[j] = ext
                opt = dict(zip(OPTION_FIELDS, vals))
                opt["native_indices"] = members
                opt["extra"] = ext
                options.append(opt)
            pn, = _ints(pipe, 1, scratch)
            if pn < 0:
                raise ValueError("Negative V10 prefix length")
            if pn > 0:
                if is_arena:
                    raw_pfx = pipe.read_ndarray(_OPT_ROW_DTYPE, pn)
                    pfx_mat = raw_pfx["ints"]
                    pfx_ext = raw_pfx["floats"]
                else:
                    raw_pfx = np.frombuffer(
                        _read_exact(pipe, pn * _OPT_ROW_STRUCT.size),
                        dtype=_OPT_ROW_DTYPE,
                    )
                    pfx_mat = raw_pfx["ints"]
                    pfx_ext = raw_pfx["floats"]
                prefix = []
                for row_i, row_f in zip(pfx_mat.tolist(), pfx_ext.tolist()):
                    if row_i[0] == CANCEL_STEP:
                        raise ValueError("V10 CANCEL cannot appear in a selection prefix")
                    item = dict(zip(OPTION_FIELDS, row_i))
                    item["extra"] = tuple(row_f)
                    prefix.append(item)
            else:
                pfx_mat = np.empty((0, 11), dtype=np.int32)
                pfx_ext = np.empty((0, EXTRA_OPT_DIM), dtype=np.float32)
                prefix = []
            ep_telemetry = None
            if self._has_telemetry and outcome != ONGOING:
                if is_arena:
                    ep_telemetry = pipe.read_ndarray("<f4", EP_TELEMETRY_DIM)
                    ep_telemetry.flags.writeable = False
                else:
                    ep_telemetry = np.frombuffer(
                        memoryview(_read_exact(pipe, EP_TELEMETRY_DIM * 4)).toreadonly(),
                        dtype="<f4",
                    )
                    ep_telemetry.flags.writeable = False
                if ep_telemetry.shape != (EP_TELEMETRY_DIM,) or not np.isfinite(ep_telemetry).all():
                    raise ValueError("Invalid V10 offline episode telemetry vector")
            operating_telemetry = None
            if self._has_operating_telemetry and outcome != ONGOING:
                operating_telemetry = _ints(pipe, OPERATING_TELEMETRY_DIM, self._scratch)
                if min(operating_telemetry) < 0 or operating_telemetry[2] not in (0, 1):
                    raise ValueError("Invalid V10 offline operating telemetry")
            frames.append(
                dict(
                    seat=seat,
                    deck=deck,
                    fresh=bool(present == 1),
                    v106_probe=v106_probe,
                    outcome=outcome,
                    episode=episode,
                    min_select=minimum,
                    max_select=maximum,
                    turn_actions=turns,
                    observation=obs,
                    options=options,
                    prefix=prefix,
                    opponent_prior=prior,
                    ep_telemetry=ep_telemetry,
                    operating_telemetry=operating_telemetry,
                    _opt_mat=opt_mat,
                    _opt_ext=opt_ext,
                    _pfx_mat=pfx_mat,
                    _pfx_ext=pfx_ext,
                )
            )
        if is_arena:
            pipe.assert_frame_consumed()
        return frames

    def step(self, actions):
        actions = self._checked_ints(actions, (self.count,))
        if (actions < 0).any() or any(a >= len(f["options"]) for a, f in zip(actions, self.frames)):
            raise ValueError("V10 action outside the real option menu")
        self._write(actions)
        self.frames = self._read_batch()
        return self.frames

    def close(self, *, graceful=True):
        proc = self._process
        if proc is not None and proc.poll() is None:
            if graceful:
                try:
                    self._write(np.full(self.count, -1, dtype="<i4"))
                    proc.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        if proc is not None and proc.stdin is not None:
            proc.stdin.close()
        if self._reader is not None:
            self._reader.close()
        if self._socket is not None:
            self._socket.close()
        if self._arena_dir is not None:
            self._arena_dir.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        self.close(graceful=exc_type is None)


def validate_rule_references(frames, rule_count):
    """Reject impossible rule bindings instead of silently mapping them to unknown."""
    if rule_count <= 0:
        raise ValueError("V10 rule table is empty")
    for frame in frames:
        obs = frame["observation"] if "observation" in frame else frame
        for name in ("entity_rule", "event_subject_rule", "event_target_rule", "action_rule", "product_rule"):
            values = obs[name]
            if ((values < -1) | (values >= rule_count)).any():
                raise ValueError(f"V10 {name} is outside the compiled rule table")
        opt_mat = frame.get("_opt_mat")
        if opt_mat is not None:
            rules = opt_mat[:, 5:9]
            if ((rules < -1) | (rules >= rule_count)).any():
                raise ValueError("V10 options rule is outside the compiled rule table")
        else:
            for option in frame.get("options", ()):
                for name in ("source_rule", "target_rule", "product_rule", "operator_rule"):
                    if not -1 <= option[name] < rule_count:
                        raise ValueError(f"V10 options.{name} is outside the compiled rule table")
        pfx_mat = frame.get("_pfx_mat")
        if pfx_mat is not None and len(pfx_mat) > 0:
            rules = pfx_mat[:, 5:9]
            if ((rules < -1) | (rules >= rule_count)).any():
                raise ValueError("V10 prefix rule is outside the compiled rule table")
        else:
            for option in frame.get("prefix", ()):
                for name in ("source_rule", "target_rule", "product_rule", "operator_rule"):
                    if not -1 <= option[name] < rule_count:
                        raise ValueError(f"V10 prefix.{name} is outside the compiled rule table")


@dataclass
class V10Batch:
    """Vectorized padded batch for standalone V10Model."""

    global_ctx: object          # [B, 119] float32
    entity: object              # [B, E, 128] float32
    entity_age: object          # [B, E, 2] float32
    entity_rule: object         # [B, E] int64
    entity_valid: object        # [B, E] bool
    event: object               # [B, T_ev, 32] float32
    event_subject_rule: object  # [B, T_ev] int64
    event_target_rule: object   # [B, T_ev] int64
    event_valid: object         # [B, T_ev] bool
    prefix_feat: object         # [B, P, 22] float32
    prefix_entity_index: object # [B, P] int64
    prefix_rules: object        # [B, P, 4] int64
    prefix_valid: object        # [B, P] bool
    option_feat: object         # [B, O, 29] float32
    option_entity_index: object # [B, O] int64
    option_native_index: object # [B, O] int64
    option_mode_id: object      # [B, O] int64
    option_rules: object        # [B, O, 4] int64
    option_valid: object        # [B, O] bool
    legal: Optional[object] = None        # [B, A, 36] float32
    legal_valid: Optional[object] = None  # [B, A] bool


def _extract_opt_matrix(options):
    if not options:
        return np.empty((0, 12), dtype=np.int32), np.empty((0, EXTRA_OPT_DIM), dtype=np.float32)
    mat = np.empty((len(options), 12), dtype=np.int32)
    ext = np.zeros((len(options), EXTRA_OPT_DIM), dtype=np.float32)
    for j, opt in enumerate(options):
        for k, field in enumerate(OPTION_FIELDS):
            mat[j, k] = int(opt.get(field, 1 if field == "multiplicity" else 0))
        mat[j, 11] = len(opt.get("native_indices", ())) if opt.get("native_indices") is not None else (1 if opt["native_index"] >= 0 else 0)
        if "extra" in opt and opt["extra"] is not None:
            ext[j] = np.asarray(opt["extra"], dtype=np.float32)[:EXTRA_OPT_DIM]
    return mat, ext


def _extract_pfx_matrix(prefix):
    if not prefix:
        return np.empty((0, 11), dtype=np.int32), np.empty((0, EXTRA_OPT_DIM), dtype=np.float32)
    mat = np.empty((len(prefix), 11), dtype=np.int32)
    ext = np.zeros((len(prefix), EXTRA_OPT_DIM), dtype=np.float32)
    for j, opt in enumerate(prefix):
        for k, field in enumerate(OPTION_FIELDS):
            mat[j, k] = int(opt.get(field, 1 if field == "multiplicity" else 0))
        if "extra" in opt and opt["extra"] is not None:
            ext[j] = np.asarray(opt["extra"], dtype=np.float32)[:EXTRA_OPT_DIM]
    return mat, ext


_CPU_HOST_POOL: dict[str, np.ndarray] = {}
_PINNED_HOST_RING: list[tuple[object, dict[str, object]]] = []
_PINNED_RING_SIZE = 4


def _acquire_host_buffers(shapes_and_dtypes: dict[str, tuple[tuple[int, ...], object]], *, use_pin: bool):
    import torch

    if not use_pin:
        arrays = {}
        for name, (shape, np_dtype) in shapes_and_dtypes.items():
            buf = _CPU_HOST_POOL.get(name)
            if buf is None or buf.dtype != np.dtype(np_dtype) or any(buf.shape[d] < shape[d] for d in range(len(shape))):
                alloc_shape = tuple(max(s, 1) for s in shape)
                buf = np.empty(alloc_shape, dtype=np_dtype)
                _CPU_HOST_POOL[name] = buf
            view = buf[tuple(slice(0, s) for s in shape)]
            arrays[name] = view
        return arrays, None

    # Reuse a page-locked host buffer slot only when its previous async H2D copy event has completed.
    slot_idx = None
    for idx, (ev, slot) in enumerate(_PINNED_HOST_RING):
        if ev is None or ev.query():
            slot_idx = idx
            break
    if slot_idx is None:
        if len(_PINNED_HOST_RING) < _PINNED_RING_SIZE:
            slot_idx = len(_PINNED_HOST_RING)
            _PINNED_HOST_RING.append((None, {}))
        else:
            ev, slot = _PINNED_HOST_RING[0]
            if ev is not None:
                ev.synchronize()
            slot_idx = 0

    _, slot = _PINNED_HOST_RING[slot_idx]
    arrays = {}
    tensors = {}
    torch_dtype_map = {
        np.float32: torch.float32,
        np.int64: torch.int64,
        bool: torch.bool,
    }
    for name, (shape, np_dtype) in shapes_and_dtypes.items():
        t_dtype = torch_dtype_map[np_dtype]
        backing = slot.get(name)
        if backing is None or backing.dtype != t_dtype or any(backing.shape[d] < shape[d] for d in range(len(shape))):
            alloc_shape = tuple(max(s, 1) for s in shape)
            backing = torch.empty(alloc_shape, dtype=t_dtype, pin_memory=True)
            slot[name] = backing
        t_view = backing[tuple(slice(0, s) for s in shape)]
        tensors[name] = t_view
        arrays[name] = t_view.numpy()
    return arrays, (slot_idx, tensors)


def collate_v10_frames(frames, device="cpu", *, rule_count=None, max_recent_events=MAX_EVENTS_MODEL):
    """Vectorized host collation for V10Model (preserves all wire events and packs AR options/prefix)."""
    import torch

    if not frames:
        raise ValueError("Cannot collate empty V10 frames")
    if rule_count is not None:
        validate_rule_references(frames, rule_count)

    g, de, dt, da = SPEC_DIMS
    batch = len(frames)
    obs_list = [f["observation"] for f in frames]
    opt_pairs = [
        (f["_opt_mat"], f["_opt_ext"]) if ("_opt_mat" in f and "_opt_ext" in f) else _extract_opt_matrix(f.get("options", ()))
        for f in frames
    ]
    pfx_pairs = [
        (f["_pfx_mat"], f["_pfx_ext"]) if ("_pfx_mat" in f and "_pfx_ext" in f) else _extract_pfx_matrix(f.get("prefix", ()))
        for f in frames
    ]
    opt_mats = [p[0] for p in opt_pairs]
    opt_exts = [p[1] for p in opt_pairs]
    pfx_mats = [p[0] for p in pfx_pairs]
    pfx_exts = [p[1] for p in pfx_pairs]

    es = max(1, max(len(o["entity"]) for o in obs_list))
    ts = max(1, max(len(o["event"]) for o in obs_list))
    ps = max((len(m) for m in pfx_mats), default=0)
    os_max = max(1, max(len(m) for m in opt_mats))
    acts = max((len(o["legal"]) for o in obs_list if "legal" in o and o["legal"] is not None), default=0)

    dev = torch.device(device)
    use_pin = dev.type == "cuda"

    specs = {
        "global_ctx": ((batch, g + 15 + 6), np.float32),
        "entity": ((batch, es, de), np.float32),
        "entity_age": ((batch, es, 2), np.float32),
        "entity_rule": ((batch, es), np.int64),
        "entity_valid": ((batch, es), bool),
        "event": ((batch, ts, dt), np.float32),
        "event_s_rule": ((batch, ts), np.int64),
        "event_t_rule": ((batch, ts), np.int64),
        "event_valid": ((batch, ts), bool),
        "prefix_feat": ((batch, ps, 6 + EXTRA_OPT_DIM), np.float32),
        "prefix_eidx": ((batch, ps), np.int64),
        "prefix_rules": ((batch, ps, 4), np.int64),
        "prefix_valid": ((batch, ps), bool),
        "option_feat": ((batch, os_max, 13 + EXTRA_OPT_DIM), np.float32),
        "option_eidx": ((batch, os_max), np.int64),
        "option_nidx": ((batch, os_max), np.int64),
        "option_mode": ((batch, os_max), np.int64),
        "option_rules": ((batch, os_max, 4), np.int64),
        "option_valid": ((batch, os_max), bool),
    }
    if acts > 0:
        specs["legal"] = ((batch, acts, da), np.float32)
        specs["legal_valid"] = ((batch, acts), bool)

    bufs, pin_meta = _acquire_host_buffers(specs, use_pin=use_pin)
    global_ctx = bufs["global_ctx"]
    entity = bufs["entity"]
    entity_age = bufs["entity_age"]
    entity_rule = bufs["entity_rule"]
    entity_valid = bufs["entity_valid"]
    event = bufs["event"]
    event_s_rule = bufs["event_s_rule"]
    event_t_rule = bufs["event_t_rule"]
    event_valid = bufs["event_valid"]
    prefix_feat = bufs["prefix_feat"]
    prefix_eidx = bufs["prefix_eidx"]
    prefix_rules = bufs["prefix_rules"]
    prefix_valid = bufs["prefix_valid"]
    option_feat = bufs["option_feat"]
    option_eidx = bufs["option_eidx"]
    option_nidx = bufs["option_nidx"]
    option_mode = bufs["option_mode"]
    option_rules = bufs["option_rules"]
    option_valid = bufs["option_valid"]
    legal = bufs.get("legal")
    legal_valid = bufs.get("legal_valid")

    global_ctx.fill(0.0)
    entity.fill(0.0)
    entity_age.fill(0.0)
    entity_rule.fill(-1)
    entity_valid.fill(False)
    event.fill(0.0)
    event_s_rule.fill(-1)
    event_t_rule.fill(-1)
    event_valid.fill(False)
    if ps > 0:
        prefix_feat.fill(0.0)
        prefix_eidx.fill(-1)
        prefix_rules.fill(-1)
        prefix_valid.fill(False)
    option_feat.fill(0.0)
    option_eidx.fill(-1)
    option_nidx.fill(-1)
    option_mode.fill(0)
    option_rules.fill(-1)
    option_valid.fill(False)
    if acts > 0:
        legal.fill(0.0)
        legal_valid.fill(False)

    for i, (f, o, om, oe, pm, pe) in enumerate(zip(frames, obs_list, opt_mats, opt_exts, pfx_mats, pfx_exts)):
        prior = np.asarray(f["opponent_prior"], dtype=np.float32)
        if prior.shape != (15,):
            raise ValueError("public prior width mismatch")
        plen = len(pm)
        global_ctx[i, :g] = o["global_vec"]
        global_ctx[i, g : g + 15] = prior
        global_ctx[i, g + 15] = f["min_select"] / 9.0
        global_ctx[i, g + 16] = f["max_select"] / 9.0
        global_ctx[i, g + 17] = plen / 9.0
        global_ctx[i, g + 18] = f["turn_actions"] / 48.0
        global_ctx[i, g + 19] = 1.0 if o.get("is_choice_prompt", False) else 0.0
        global_ctx[i, g + 20] = 1.0 if plen > 0 else 0.0

        en = len(o["entity"])
        if en > 0:
            entity[i, :en] = o["entity"]
            entity_rule[i, :en] = o["entity_rule"]
            entity_valid[i, :en] = True
            rows = np.asarray(o["own_hand_rows"], dtype=np.int64)
            ages = np.asarray(o["own_hand_held_turns"], dtype=np.int64)
            valid_ages = ages >= 0
            if valid_ages.any():
                vrows = rows[valid_ages]
                vages = ages[valid_ages]
                entity_age[i, vrows, 0] = np.minimum(8, vages) / 8.0
                entity_age[i, vrows, 1] = 1.0

        ev_len = len(o["event"])
        if ev_len > 0:
            take = ev_len
            start = ev_len - take
            event[i, :take] = o["event"][start:]
            event_s_rule[i, :take] = o["event_subject_rule"][start:]
            event_t_rule[i, :take] = o["event_target_rule"][start:]
            event_valid[i, :take] = True

        if plen > 0:
            prefix_valid[i, :plen] = True
            prefix_eidx[i, :plen] = pm[:, 2]
            prefix_rules[i, :plen] = pm[:, 5:9]
            prefix_feat[i, :plen, 0] = np.arange(1, plen + 1, dtype=np.float32) / 9.0
            prefix_feat[i, :plen, 1] = pm[:, 0] / 8.0
            prefix_feat[i, :plen, 2] = pm[:, 1] / 32.0
            prefix_feat[i, :plen, 3] = (pm[:, 3] + 1) / 32.0
            prefix_feat[i, :plen, 4] = np.minimum(64, np.maximum(1, pm[:, 9])) / 64.0
            prefix_feat[i, :plen, 5] = pm[:, 10].astype(np.float32)
            prefix_feat[i, :plen, 6 : 6 + EXTRA_OPT_DIM] = pe

        olen = len(om)
        if olen > 0:
            option_valid[i, :olen] = True
            option_eidx[i, :olen] = om[:, 2]
            option_nidx[i, :olen] = om[:, 4]
            option_mode[i, :olen] = np.clip(om[:, 3] + 1, 0, 16)
            option_rules[i, :olen] = om[:, 5:9]
            option_feat[i, :olen, 0] = om[:, 0] / 8.0
            option_feat[i, :olen, 1] = om[:, 1] / 32.0
            option_feat[i, :olen, 2] = (om[:, 2] + 1) / 128.0
            option_feat[i, :olen, 3] = (om[:, 3] + 1) / 32.0
            option_feat[i, :olen, 4] = (om[:, 4] >= 0).astype(np.float32)
            option_feat[i, :olen, 5] = (om[:, 5] >= 0).astype(np.float32)
            option_feat[i, :olen, 6] = (om[:, 6] >= 0).astype(np.float32)
            option_feat[i, :olen, 7] = (om[:, 7] >= 0).astype(np.float32)
            option_feat[i, :olen, 8] = (om[:, 8] >= 0).astype(np.float32)
            option_feat[i, :olen, 9] = np.minimum(64, np.maximum(1, om[:, 9])) / 64.0
            option_feat[i, :olen, 10] = om[:, 10].astype(np.float32)
            option_feat[i, :olen, 11] = np.minimum(64, om[:, 11]) / 64.0
            option_feat[i, :olen, 12] = np.log1p(np.maximum(1, om[:, 9])) / 4.0
            option_feat[i, :olen, 13 : 13 + EXTRA_OPT_DIM] = oe

        if acts > 0 and "legal" in o and o["legal"] is not None:
            alen = len(o["legal"])
            if alen > 0:
                legal[i, :alen] = o["legal"]
                legal_valid[i, :alen] = True

    if use_pin:
        slot_idx, tensors = pin_meta
        out = V10Batch(
            global_ctx=tensors["global_ctx"].to(dev, non_blocking=True),
            entity=tensors["entity"].to(dev, non_blocking=True),
            entity_age=tensors["entity_age"].to(dev, non_blocking=True),
            entity_rule=tensors["entity_rule"].to(dev, non_blocking=True),
            entity_valid=tensors["entity_valid"].to(dev, non_blocking=True),
            event=tensors["event"].to(dev, non_blocking=True),
            event_subject_rule=tensors["event_s_rule"].to(dev, non_blocking=True),
            event_target_rule=tensors["event_t_rule"].to(dev, non_blocking=True),
            event_valid=tensors["event_valid"].to(dev, non_blocking=True),
            prefix_feat=tensors["prefix_feat"].to(dev, non_blocking=True),
            prefix_entity_index=tensors["prefix_eidx"].to(dev, non_blocking=True),
            prefix_rules=tensors["prefix_rules"].to(dev, non_blocking=True),
            prefix_valid=tensors["prefix_valid"].to(dev, non_blocking=True),
            option_feat=tensors["option_feat"].to(dev, non_blocking=True),
            option_entity_index=tensors["option_eidx"].to(dev, non_blocking=True),
            option_native_index=tensors["option_nidx"].to(dev, non_blocking=True),
            option_mode_id=tensors["option_mode"].to(dev, non_blocking=True),
            option_rules=tensors["option_rules"].to(dev, non_blocking=True),
            option_valid=tensors["option_valid"].to(dev, non_blocking=True),
            legal=tensors["legal"].to(dev, non_blocking=True) if acts > 0 else None,
            legal_valid=tensors["legal_valid"].to(dev, non_blocking=True) if acts > 0 else None,
        )
        ev = torch.cuda.Event()
        ev.record(torch.cuda.current_stream(dev))
        _PINNED_HOST_RING[slot_idx] = (ev, _PINNED_HOST_RING[slot_idx][1])
        return out

    def to_cpu(arr):
        return torch.from_numpy(arr.copy()) if dev.type == "cpu" else torch.from_numpy(arr).to(dev)

    return V10Batch(
        global_ctx=to_cpu(global_ctx),
        entity=to_cpu(entity),
        entity_age=to_cpu(entity_age),
        entity_rule=to_cpu(entity_rule),
        entity_valid=to_cpu(entity_valid),
        event=to_cpu(event),
        event_subject_rule=to_cpu(event_s_rule),
        event_target_rule=to_cpu(event_t_rule),
        event_valid=to_cpu(event_valid),
        prefix_feat=to_cpu(prefix_feat),
        prefix_entity_index=to_cpu(prefix_eidx),
        prefix_rules=to_cpu(prefix_rules),
        prefix_valid=to_cpu(prefix_valid),
        option_feat=to_cpu(option_feat),
        option_entity_index=to_cpu(option_eidx),
        option_native_index=to_cpu(option_nidx),
        option_mode_id=to_cpu(option_mode),
        option_rules=to_cpu(option_rules),
        option_valid=to_cpu(option_valid),
        legal=to_cpu(legal) if acts > 0 else None,
        legal_valid=to_cpu(legal_valid) if acts > 0 else None,
    )


def collate_observations(frames, device="cpu", *, rule_count=None):
    """Pad only shapes; preserve every visible row and each lane's native menu (for V9 baseline)."""
    import torch
    from tools.reshadow_v9.schema import V9Batch

    if rule_count is not None:
        validate_rule_references(frames, rule_count)
    obs = [f["observation"] if "observation" in f else f for f in frames]
    if not obs:
        raise ValueError("Cannot collate empty V10 frames")
    g, de, dt, da = SPEC_DIMS
    batch = len(obs)
    es, ts, acts = [max(1, max(len(o[key]) for o in obs)) for key in ("entity", "event", "legal")]
    arrays = dict(global_vec=np.zeros((batch, g), dtype=np.float32))
    names = [
        ("entity", es, de, ("entity_rule",)),
        ("event", ts, dt, ("event_subject_rule", "event_target_rule")),
        ("legal", acts, da, ("subject", "target", "action_rule", "product_rule")),
    ]
    for key, extent, width, refs in names:
        arrays[key] = np.zeros((batch, extent, width), dtype=np.float32)
        arrays[key + "_valid"] = np.zeros((batch, extent), dtype=bool)
        for ref in refs:
            arrays[ref] = np.full((batch, extent), -1, dtype=np.int64)
    ptr = np.zeros(batch * acts + 1, dtype=np.int64)
    total, parts = 0, []
    for i, o in enumerate(obs):
        arrays["global_vec"][i] = o["global_vec"]
        for key, _, _, refs in names:
            n = len(o[key])
            arrays[key][i, :n] = o[key]
            arrays[key + "_valid"][i, :n] = True
            for ref in refs:
                arrays[ref][i, :n] = o[ref]
        n = len(o["legal"])
        ptr[i * acts : i * acts + n + 1] = o["material_ptr"] + total
        total += len(o["material_idx"])
        ptr[i * acts + n + 1 : (i + 1) * acts + 1] = total
        parts.append(o["material_idx"])
    arrays["material_ptr"] = ptr
    arrays["material_idx"] = np.concatenate(parts, dtype=np.int64)
    return V9Batch(**{name: torch.from_numpy(array).to(device) for name, array in arrays.items()})


def load_model_export(dll, device="cpu", *, cwd=None):
    """Use same compiled V9 rule graph, typed sidecar, and public pure-AST role flags as the live engine."""
    import json as _json
    import torch
    from tools.reshadow_v9.rule_tree import RuleProgram
    from tools.reshadow_v9.schema import V9RuleGraphData

    with tempfile.TemporaryDirectory(prefix="reshadow-v10-rules-") as folder:
        graph_json = Path(folder) / "graph.json"
        tree_json = Path(folder) / "tree.json"
        roles_json = Path(folder) / "roles.json"
        subprocess.run(
            ["dotnet", str(Path(dll).resolve(strict=True)), "--v10-export-rules", str(graph_json), str(tree_json), str(roles_json)],
            check=True,
            cwd=cwd,
        )
        graph = V9RuleGraphData.from_json(graph_json)
        graph.program = RuleProgram.read(tree_json, graph.rules_digest, len(graph.rule_to_node))
        roles = _json.loads(roles_json.read_text(encoding="utf-8"))
        graph = graph.to(device)
        graph.rule_is_finisher = torch.tensor(roles["rule_is_finisher"], dtype=torch.bool, device=device)
        graph.rule_is_recycler = torch.tensor(roles["rule_is_recycler"], dtype=torch.bool, device=device)
        return graph

