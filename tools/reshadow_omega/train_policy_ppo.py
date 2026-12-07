"""
Reshadow-Omega V2 纯在线策略 PPO + R-NaD EMA 磁体训练器（对应 223 §5 / §9.3、222 §3 与 229.md 全面加固）：
  - 兼容读取 OTRAJ004（自动屏蔽旧版全 0 血量辅助维）与 OTRAJ005（完整温度、多页决策分组、逐维 aux_valid_mask、run_id/step_index）；
  - 准入强校验：指纹核验、缺失 initCheckpoint 直接报错、逐行合法动作与有限值校验、跨文件/跨运行 GAE 隔离、零样本留出卡暴露审计；
  - 训练前阻塞式比率门禁：verify_ppo_ratio_unity 支持任意温度与跨页（>64 动作）精确 log_softmax 重算，超容差直接阻断首次参数更新；
  - 明确 Critic 契约：GAE(λ) 仅用于 PPO 策略优势估计，公开 WDL 头与特权 WDL 头统一使用终局 WDL 交叉熵监督（不混用未裁剪标量回报）；
  - 联合优化：
      1. Clipped PPO Surrogate Objective（支持 [4p(1-p)]^3 焦灼可学习度加权）
      2. 公开 WDL 价值交叉熵 + 不对称特权信息 Critic 交叉熵（推理零开销）
      3. R-NaD 磁体正则：KL(π_θ || π_EMA)，抑制 7 职业循环生态下的策略震荡
      4. KataGo 4 维 + HL-Gauss 分布辅助头（按 aux_valid_mask 逐维屏蔽未知标签梯度）
      5. OpponentBeliefNet 暗牌后验监督
"""

from __future__ import annotations

import argparse
import copy
import math
import hashlib
import json
import os
import struct
from collections import defaultdict
from contextlib import ExitStack
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch
import torch.nn.functional as F

from omega_core import (
    cuda_amp_dtype,
    smoothed_wdl_cross_entropy,
    ACT_FEAT_DIM,
    CEMETERY_FEATURE_START,
    DEFAULT_ARCH_VERSION,
    DEFAULT_D_MODEL,
    DEFAULT_N_HEADS,
    DEFAULT_N_LAYERS,
    FEAT_DIM,
    LEGACY_FEAT_DIM,
    MAX_ACTIONS,
    MAX_TOKENS,
    ReshadowOmegaModel,
    hl_gauss_targets,
    load_compatible_state_dict,
    use_checkpoint_semantics,
)
from omega_optim import HybridMuonAdamW, ModelEma
from search_reanalysis import load_search_advice
from training_columns import (
    DoubleBufferedBatches, online_columnar_view,
    OnlineColumnarView,
    load_online_columnar_cache,
    wire_dtype,
    write_online_columnar_cache,
)

OTRAJ004_MAGIC = b"OTRAJ004"
OTRAJ005_MAGIC = b"OTRAJ005"
OTRAJ006_MAGIC = b"OTRAJ006"
OTRAJ007_MAGIC = b"OTRAJ007"
OTRAJ009_MAGIC = b"OTRAJ009"


def _step_dtype(num_cards: int) -> np.dtype:
    return np.dtype(
        [
            ("episode_id", "<i8"),
            ("player", "u1"),
            ("turn", "<i2"),
            ("phase_flag", "u1"),
            ("is_online", "u1"),
            ("outcome_valid", "u1"),
            ("wdl_label", "u1"),
            ("opp_clan", "u1"),
            ("action_count", "<i2"),
            ("chosen_local", "<i2"),
            ("old_logp", "<f4"),
            ("old_v", "<f4"),
            ("terminal_reward", "<f4"),
            ("aux_targets", "<f4", (4,)),
            ("card_indices", "<i2", (MAX_TOKENS,)),
            ("pad_mask", "u1", (MAX_TOKENS,)),
            ("entity_feats", "<f4", (MAX_TOKENS, FEAT_DIM)),
            ("own_deck_bag", "u1", (num_cards,)),
            ("obs_opp_bag", "u1", (num_cards,)),
            ("act_kinds", "u1", (MAX_ACTIONS,)),
            ("act_src", "u1", (MAX_ACTIONS,)),
            ("act_dst", "u1", (MAX_ACTIONS,)),
            ("act_feats", "<f4", (MAX_ACTIONS, ACT_FEAT_DIM)),
            ("legal_mask", "u1", (MAX_ACTIONS,)),
            ("true_opp_hid_bag", "u1", (num_cards,)),
        ],
        align=False,
    )


def _step_dtype_v5(num_cards: int) -> np.dtype:
    base = list(_step_dtype(num_cards).descr)
    base.extend(
        [
            ("aux_valid_mask", "u1"),
            ("step_index", "<i4"),
            ("decision_id", "<i8"),
            ("page_index", "<i2"),
            ("page_count", "<i2"),
        ]
    )
    return np.dtype(base, align=False)


def _step_dtype_v6(num_cards: int) -> np.dtype:
    return np.dtype(_step_dtype_v5(num_cards).descr + [
        ("selection_order", "u1", (MAX_ACTIONS,)),
        ("min_selections", "<i2"),
        ("max_selections", "<i2"),
    ], align=False)


def _step_dtype_v7(num_cards: int) -> np.dtype:
    return np.dtype(_step_dtype_v6(num_cards).descr + [("true_slot_cards", "<i2", (MAX_TOKENS,))])


def _step_dtype_v9(num_cards: int) -> np.dtype:
    return np.dtype(_step_dtype_v7(num_cards).descr + [("old_action_logp", "<f4", (MAX_ACTIONS,))])


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def write_otraj004_records(path: str, num_cards: int, records: np.ndarray, fingerprint: str = ""):
    """Python 侧 OTRAJ004 写出工具（向后兼容旧测试）。"""
    dt = _step_dtype(num_cards)
    arr = np.asarray(records, dtype=dt)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fp_bytes = fingerprint.encode("utf-8")[:64].ljust(64, b"\x00")
    with open(path, "wb") as f:
        f.write(OTRAJ004_MAGIC)
        f.write(struct.pack("<iiii", num_cards, FEAT_DIM, ACT_FEAT_DIM, len(arr)))
        f.write(fp_bytes)
        f.write(arr.tobytes())


def write_otraj005_records(
    path: str,
    num_cards: int,
    records: np.ndarray,
    fingerprint: str = "",
    sampling_temperature: float = 1.0,
    run_id: int = 1,
):
    """Python 侧 OTRAJ005 写出工具（包含温度、run_id、逐维 aux_valid_mask 与多页决策元数据）。"""
    dt = _step_dtype_v5(num_cards)
    arr = np.asarray(records, dtype=dt)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fp_bytes = fingerprint.encode("utf-8")[:64].ljust(64, b"\x00")
    with open(path, "wb") as f:
        f.write(OTRAJ005_MAGIC)
        f.write(struct.pack("<iiii", num_cards, FEAT_DIM, ACT_FEAT_DIM, len(arr)))
        f.write(fp_bytes)
        f.write(struct.pack("<fq", float(sampling_temperature), int(run_id)))
        f.write(arr.tobytes())


def _unpack_aux_valid_mask(mask_u8: np.ndarray) -> np.ndarray:
    """将 u1 位掩码展开为 [N, 4] bool 矩阵（bit 0..3）。"""
    out = np.zeros((len(mask_u8), 4), dtype=np.bool_)
    for bit in range(4):
        out[:, bit] = ((mask_u8 >> bit) & 1) != 0
    return out


def validate_structured_selection(kinds, legal, order, phase, minimum, maximum, first):
    positions = np.flatnonzero(order)
    positions = positions[np.argsort(order[positions])]
    if (not len(positions) or not legal[positions].all() or positions[0] != first
            or not np.array_equal(order[positions], np.arange(1, len(positions) + 1))):
        raise ValueError("invalid ordered selection")
    if phase == 1:
        if (minimum or maximum or not np.array_equal(kinds[legal], np.tile([10, 11], len(positions)))
                or not np.array_equal(positions // 2, np.arange(len(positions)))
                or not np.array_equal(np.flatnonzero(legal), np.arange(2 * len(positions)))):
            raise ValueError("mulligan requires exactly one action for each keep/toss pair")
        return
    stops = np.flatnonzero(legal & (kinds == 12))
    stopped = len(stops) == 1 and positions[-1] == stops[0]
    count = len(positions) - stopped
    if (not 0 <= minimum <= maximum <= int(legal.sum()) - len(stops)
            or len(stops) != int(minimum < maximum)
            or (len(stops) and order[stops[0]] and not stopped)
            or (stopped and not minimum <= count < maximum)
            or (not stopped and count != maximum)):
        raise ValueError("pending choice violates its selection bounds")


def _fetch_rows(tensors, key: str, idx):
    if isinstance(tensors, OnlineColumnarView):
        return tensors.fetch_rows(key, idx)
    return tensors[key][idx]


def load_otraj004_dataset(
    paths: List[str],
    num_cards: int,
    expected_fingerprint: Optional[str] = None,
    strict: bool = True,
    strict_fingerprint: Optional[bool] = None,
    columnar_cache_dir: Optional[str] = None,
) -> dict:
    """Read online OTRAJ004 through OTRAJ007 and OTRAJ009 into deduplicated columns."""
    source_fp = {}
    cache_contract = {
        "version": 2,
        "numCards": num_cards,
        "strictValidation": bool(strict),
        "strictFingerprint": bool(strict if strict_fingerprint is None else strict_fingerprint),
    }
    if columnar_cache_dir and paths and all(os.path.isfile(p) for p in paths):
        for i, path in enumerate(paths):
            source = os.path.realpath(path)
            source_fp[f"{i}:{source}"] = file_sha256(path)
            evidence = str(path) + ".matches.json"
            if os.path.isfile(evidence):
                source_fp[f"{i}:{source}.matches.json"] = file_sha256(evidence)
        view = None
        try:
            view, cache_meta = load_online_columnar_cache(columnar_cache_dir)
            meta = cache_meta.get("datasetMeta") or {}
            fps = meta.get("fingerprints") or []
            fp_ok = (not cache_contract["strictFingerprint"] or expected_fingerprint is None
                     or (bool(fps) and all(fp == expected_fingerprint for fp in fps)))
            if (cache_meta.get("sourceFingerprints") == source_fp
                    and meta.get("loaderContract") == cache_contract and fp_ok
                    and (not cache_contract["strictFingerprint"] or len(set(fps)) == 1)
                    and cache_meta["numRows"] > 0):
                cached = {
                    "num_steps": int(cache_meta["numRows"]),
                    "online_steps": int(view["is_online"].sum().item()),
                    "fingerprints": fps,
                    "versions": meta.get("versions", []),
                    "tensors": view,
                    "columnarCache": {
                        "dir": str(columnar_cache_dir),
                        "reused": True,
                        "numUniqueStates": cache_meta["numUniqueStates"],
                        "stateDeduplicationRatio": cache_meta["stateDeduplicationRatio"],
                    },
                }
                view = None  # Ownership moves to the returned dataset.
                return cached
        except (OSError, ValueError, KeyError):
            pass
        finally:
            if view is not None:
                view.close()
    with ExitStack() as mappings:
        dataset = _load_online_columns(paths, num_cards, expected_fingerprint, strict, strict_fingerprint, mappings)
    if columnar_cache_dir and dataset["num_steps"] > 0:
        meta = {"fingerprints": dataset["fingerprints"], "versions": dataset["versions"],
                "loaderContract": cache_contract}
        write_online_columnar_cache(columnar_cache_dir, dataset["tensors"], source_fingerprints=source_fp,
                                    dataset_meta=meta)
        view, cache_meta = load_online_columnar_cache(columnar_cache_dir)
        if cache_meta["sourceFingerprints"] == source_fp and cache_meta.get("datasetMeta") == meta:
            dataset["tensors"] = view
            dataset["columnarCache"] = {
                "dir": str(columnar_cache_dir),
                "reused": False,
                "numUniqueStates": cache_meta["numUniqueStates"],
                "stateDeduplicationRatio": cache_meta["stateDeduplicationRatio"],
            }
            return dataset
        view.close()
    if dataset["num_steps"] > 0:
        # 265.md §四：无磁盘列缓存且跨页行占比 <5% 时跳过 CPU 全量哈希去重，直接用原张量字典
        t_raw = dataset["tensors"]
        multi_page_cnt = int((t_raw["page_count"] > 1).sum()) if "page_count" in t_raw else 0
        if multi_page_cnt > 0 and multi_page_cnt >= 0.05 * dataset["num_steps"]:
            view, unique_states = online_columnar_view(t_raw)
            dataset["tensors"] = view
            dataset["columnarCache"] = {"numUniqueStates": unique_states, "storage": "memory"}
        else:
            dataset["columnarCache"] = {"numUniqueStates": dataset["num_steps"], "storage": "direct"}
    return dataset


def _load_online_columns(paths, num_cards, expected_fingerprint, strict, strict_fingerprint, mappings):
    dt4 = _step_dtype(num_cards)
    dt5 = _step_dtype_v5(num_cards)
    dt6 = _step_dtype_v6(num_cards)
    dt7 = _step_dtype_v7(num_cards)
    dt9 = _step_dtype_v9(num_cards)

    chunks = []
    meta_file_idx = []
    meta_run_id = []
    meta_temp = []
    meta_aux_valid = []
    meta_step_idx = []
    meta_decision_id = []
    meta_page_idx = []
    meta_page_cnt = []
    meta_order = []
    meta_min = []
    meta_max = []
    meta_prefix = []
    meta_slots = []
    meta_action_logp = []
    meta_lineage = []
    fingerprints = []
    versions = []
    step_key_batches = []

    for file_i, p in enumerate(paths):
        if not os.path.isfile(p):
            raise FileNotFoundError(f"{p}: trajectory file does not exist")
        with open(p, "rb") as f:
            magic = f.read(8)
            if magic not in (OTRAJ004_MAGIC, OTRAJ005_MAGIC, OTRAJ006_MAGIC, OTRAJ007_MAGIC, OTRAJ009_MAGIC):
                raise ValueError(f"{p}: unsupported trajectory magic {magic!r}")
            hdr_cards, hdr_fdim, hdr_adim, count = struct.unpack("<iiii", f.read(16))
            fp = f.read(64).rstrip(b"\x00").decode("utf-8", errors="replace")
            if magic != OTRAJ004_MAGIC:
                sampling_temp, run_id = struct.unpack("<fq", f.read(12))
                dt = {OTRAJ005_MAGIC: dt5, OTRAJ006_MAGIC: dt6, OTRAJ007_MAGIC: dt7, OTRAJ009_MAGIC: dt9}[magic]
                ver = magic.decode("ascii")
            else:
                sampling_temp = 1.0
                run_id = file_i + 1
                dt = dt4
                ver = "OTRAJ004"

            widths = (hdr_fdim, hdr_adim)
            if hdr_cards != num_cards or widths != (FEAT_DIM, ACT_FEAT_DIM):
                raise ValueError(
                    f"{p}: {ver} contract mismatch (cards={hdr_cards}/{num_cards}, "
                    f"feat={hdr_fdim}/{FEAT_DIM}, act={hdr_adim}/{ACT_FEAT_DIM})"
                )
            if not np.isfinite(sampling_temp) or sampling_temp <= 0.0:
                raise ValueError(f"{p}: invalid sampling temperature {sampling_temp}")
            check_fp = strict if strict_fingerprint is None else bool(strict_fingerprint)
            if check_fp and expected_fingerprint is not None and fp != expected_fingerprint:
                raise ValueError(
                    f"{p}: behavior fingerprint mismatch (got={fp!r}, expected={expected_fingerprint!r})"
                )
            offset = f.tell()
            payload_bytes = os.fstat(f.fileno()).st_size - offset
            expected_bytes = count * dt.itemsize
            if count < 0 or payload_bytes != expected_bytes:
                raise ValueError(f"{p}: byte length {payload_bytes} != expected {expected_bytes}")

            fingerprints.append(fp)
            versions.append(ver)
            if count == 0:
                continue

            # The file format already exposes the columns as strided views. Materialize
            # each destination tensor once, after validation across every input shard.
            arr = np.memmap(f, mode="r", offset=offset, dtype=dt, shape=(count,))
            mappings.callback(arr._mmap.close)
            if magic != OTRAJ004_MAGIC:
                aux_valid_u8 = arr["aux_valid_mask"].copy()
                step_idx_arr = arr["step_index"].astype(np.int64)
                decision_id_arr = arr["decision_id"].astype(np.int64)
                page_idx_arr = arr["page_index"].astype(np.int64)
                page_cnt_arr = arr["page_count"].astype(np.int64)
            else:
                # 229.md P1-3：旧 OTRAJ004 的血量辅助两维写死了 0，强制屏蔽 bit 1 & bit 2 梯度
                aux_valid_u8 = np.full(count, 0b1001, dtype=np.uint8)
                step_idx_arr = np.arange(count, dtype=np.int64)
                decision_id_arr = np.arange(count, dtype=np.int64)
                page_idx_arr = np.zeros(count, dtype=np.int64)
                page_cnt_arr = np.ones(count, dtype=np.int64)

            selection = arr["selection_order"].copy() if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC, OTRAJ009_MAGIC) else np.zeros((count, MAX_ACTIONS), dtype=np.uint8)
            min_selections = arr["min_selections"].copy() if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC, OTRAJ009_MAGIC) else np.zeros(count, dtype=np.int16)
            slots = (arr["true_slot_cards"].copy() if magic in (OTRAJ007_MAGIC, OTRAJ009_MAGIC)
                     else np.full((count, MAX_TOKENS), -1, dtype=np.int16))
            action_logp = (arr["old_action_logp"].copy() if magic == OTRAJ009_MAGIC
                           else np.full((count, MAX_ACTIONS), np.nan, dtype=np.float32))
            if strict:
                if magic == OTRAJ009_MAGIC:
                    if not np.isfinite(action_logp).all() or np.any((action_logp > 0) | ((selection == 0) & (action_logp != 0))):
                        raise ValueError(f"{p}: invalid per-action behavior log probabilities")
                    valid = arr["outcome_valid"] == 1
                    labels = arr["wdl_label"]
                    invalid_outcomes = valid & ((labels > 2) | (arr["terminal_reward"] != labels * 0.5))
                    if invalid_outcomes.any():
                        row = int(np.flatnonzero(invalid_outcomes)[0])
                        raise ValueError(f"{p}:row {row}: terminal reward disagrees with WDL label")
                private_tokens = ((arr["card_indices"] == -1) & (arr["pad_mask"] == 0) &
                                  (np.abs(arr["entity_feats"][:, :, 0] - 5.) < .1))
                if np.any((slots < -1) | (slots >= num_cards) | ((slots >= 0) & ~private_tokens)):
                    raise ValueError(f"{p}: invalid hidden slot supervision")
                # 逐行严格准入校验（含 entity_feats / act_feats 全量有限值检查）
                non_finite = (
                    ~np.isfinite(arr["old_logp"])
                    | ~np.isfinite(arr["old_v"])
                    | ~np.isfinite(arr["terminal_reward"])
                    | ~np.isfinite(arr["aux_targets"]).all(axis=-1)
                    | ~np.isfinite(arr["entity_feats"]).all(axis=(1, 2))
                    | ~np.isfinite(arr["act_feats"]).all(axis=(1, 2))
                )
                if non_finite.any():
                    bad_row = int(np.nonzero(non_finite)[0][0])
                    raise ValueError(f"{p}:row {bad_row}: non-finite float input detected (scalar/aux/entity_feats/act_feats)")

                mask_counts = (arr["legal_mask"] != 0).sum(axis=-1)
                bad_cnt = arr["action_count"] != mask_counts
                if bad_cnt.any():
                    bad_row = int(np.nonzero(bad_cnt)[0][0])
                    raise ValueError(
                        f"{p}:row {bad_row}: action_count={int(arr['action_count'][bad_row])} "
                        f"!= legal_mask.sum()={int(mask_counts[bad_row])}"
                    )

                online_rows = np.flatnonzero(arr["is_online"] == 1)
                chosen = arr["chosen_local"][online_rows]
                invalid = (chosen < 0) | (chosen >= MAX_ACTIONS) | (
                    arr["legal_mask"][online_rows, np.clip(chosen, 0, MAX_ACTIONS - 1)] == 0)
                if invalid.any():
                    pos = np.flatnonzero(invalid)[0]
                    raise ValueError(f"{p}:row {online_rows[pos]}: chosen_local={chosen[pos]} is out of range or illegal under legal_mask")
                pages, page_indices = page_cnt_arr[online_rows], page_idx_arr[online_rows]
                invalid = (pages < 1) | (page_indices < 0) | (page_indices >= pages)
                if invalid.any():
                    pos = np.flatnonzero(invalid)[0]
                    raise ValueError(f"{p}:row {online_rows[pos]}: invalid page metadata page_index={page_indices[pos]}, page_count={pages[pos]}")
                if magic != OTRAJ004_MAGIC and len(online_rows):
                    keys = np.column_stack((np.full(len(online_rows), run_id, dtype=np.int64),
                                            arr["episode_id"][online_rows], arr["player"][online_rows],
                                            step_idx_arr[online_rows], page_indices))
                    step_key_batches.append((p, online_rows, keys))

                multi_pages = defaultdict(list)
                paged = (page_cnt_arr != 1) | (page_idx_arr != 0)
                for r_i in np.flatnonzero(paged):
                    multi_pages[int(decision_id_arr[r_i])].append(r_i)
                # Include a mislabeled single page with the same decision ID.
                if multi_pages:
                    paged_ids = np.fromiter(multi_pages, dtype=decision_id_arr.dtype, count=len(multi_pages))
                    for r_i in np.flatnonzero(~paged & np.isin(decision_id_arr, paged_ids)):
                        multi_pages[int(decision_id_arr[r_i])].append(r_i)
                shared_fields = (
                    "episode_id", "player", "turn", "phase_flag", "outcome_valid",
                    "wdl_label", "terminal_reward", "aux_targets",
                    "card_indices", "pad_mask", "entity_feats", "own_deck_bag",
                    "obs_opp_bag", "opp_clan", "true_opp_hid_bag",
                )
                for decision_id, rows in multi_pages.items():
                    first = rows[0]
                    pages = int(page_cnt_arr[first])
                    if (
                        pages < 2 or len(rows) != pages
                        or sorted(page_idx_arr[rows]) != list(range(pages))
                        or not (page_cnt_arr[rows] == pages).all()
                        or not (step_idx_arr[rows] == step_idx_arr[first]).all()
                        or np.count_nonzero(arr["is_online"][rows] == 1) != 1
                        or (mask_counts[rows] == 0).any()
                        or not (slots[rows] == slots[first]).all()
                        or any(not (arr[name][rows] == arr[name][first]).all()
                               for name in shared_fields)
                    ):
                        raise ValueError(f"{p}: incomplete or inconsistent pages for decision {decision_id}")

                if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC, OTRAJ009_MAGIC):
                    structured = (arr["phase_flag"] == 1) | (arr["phase_flag"] == 2)
                    if (selection[~structured] != 0).any():
                        raise ValueError(f"{p}: unexpected structured selection on a main-phase row")
                    for r_i in online_rows[structured[online_rows]]:
                        rows = multi_pages.get(int(decision_id_arr[r_i]), [r_i])
                        rows = sorted(rows, key=lambda row: int(page_idx_arr[row]))
                        try:
                            validate_structured_selection(
                                arr["act_kinds"][rows].reshape(-1),
                                arr["legal_mask"][rows].reshape(-1) != 0,
                                selection[rows].reshape(-1), int(arr["phase_flag"][r_i]),
                                int(min_selections[r_i]), int(arr["max_selections"][r_i]),
                                rows.index(r_i) * MAX_ACTIONS + int(arr["chosen_local"][r_i]),
                            )
                            if magic == OTRAJ009_MAGIC and not np.isclose(
                                action_logp[rows].sum(dtype=np.float64), arr["old_logp"][r_i], atol=1e-5
                            ):
                                raise ValueError("subdecision log probabilities do not sum to the joint log probability")
                            if not (min_selections[rows] == min_selections[r_i]).all() or not (
                                arr["max_selections"][rows] == arr["max_selections"][r_i]
                            ).all():
                                raise ValueError("inconsistent selection bounds across pages")
                        except ValueError as error:
                            raise ValueError(f"{p}:row {r_i}: {error}") from error

            evidence_path = str(p) + ".matches.json"
            if os.path.isfile(evidence_path):
                with open(evidence_path, encoding="utf-8") as source:
                    evidence = json.load(source)
                if (evidence.get("protocol") != "omega-onpolicy-match-evidence-v1"
                        or evidence["trajectorySha256"].upper() != file_sha256(p)):
                    raise ValueError(f"{p}: invalid match evidence fingerprint")
                match_lineages = {row["episode"]: row["lineage"] for row in evidence["matches"]}
                if len(match_lineages) != len(evidence["matches"]):
                    raise ValueError(f"{p}: duplicate episode in match evidence")
                try:
                    lineages = np.array([match_lineages[episode] for episode in arr["episode_id"]], dtype=np.int64)
                except KeyError as exc:
                    raise ValueError(f"{p}: episode missing from match evidence") from exc
            else:
                lineages = arr["episode_id"].copy()
            meta_lineage.append(lineages)
            chunks.append(arr)
            meta_file_idx.append(np.full(count, file_i, dtype=np.int64))
            meta_run_id.append(np.full(count, run_id, dtype=np.int64))
            meta_temp.append(np.full(count, float(sampling_temp), dtype=np.float32))
            meta_aux_valid.append(_unpack_aux_valid_mask(aux_valid_u8))
            meta_step_idx.append(step_idx_arr)
            meta_decision_id.append(decision_id_arr)
            meta_page_idx.append(page_idx_arr)
            meta_page_cnt.append(page_cnt_arr)
            meta_order.append(selection)
            meta_min.append(min_selections)
            meta_max.append(arr["max_selections"].copy() if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC, OTRAJ009_MAGIC)
                            else np.zeros(count, dtype=np.int16))
            meta_prefix.append(np.full(count, magic in (OTRAJ007_MAGIC, OTRAJ009_MAGIC), dtype=bool))
            meta_slots.append(slots)
            meta_action_logp.append(action_logp)

    if step_key_batches:
        keys = np.concatenate([batch for _, _, batch in step_key_batches])
        _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
        duplicates = np.flatnonzero(first[inverse] != np.arange(len(keys)))
        if len(duplicates):
            index = int(duplicates[0])
            key = tuple(map(int, keys[index]))
            for path, rows, _ in step_key_batches:
                if index < len(rows):
                    raise ValueError(f"{path}:row {rows[index]}: duplicate step key {key}")
                index -= len(rows)

    check_fp = strict if strict_fingerprint is None else bool(strict_fingerprint)
    if check_fp and len(set(fingerprints)) > 1 and expected_fingerprint is None:
        # 多文件训练时若指纹不一致，显式报错防止混入错策略数据（测试显式允许时可设 strict=False）
        raise ValueError(f"Mixed behavior fingerprints across trajectory files: {fingerprints}")

    if not chunks:
        return {
            "num_steps": 0,
            "online_steps": 0,
            "fingerprints": fingerprints,
            "versions": versions,
            "tensors": {},
        }

    def column(name, dtype=None):
        values = [chunk[name] for chunk in chunks]
        target = {"entity_feats": FEAT_DIM, "act_feats": ACT_FEAT_DIM}.get(name)
        if target is not None:
            values = [np.pad(value, ((0, 0), (0, 0), (0, target - value.shape[-1])))
                      if value.shape[-1] != target else value for value in values]
        return np.concatenate(values, dtype=dtype,
                              casting="unsafe" if dtype is np.bool_ else "same_kind")

    num_rows = sum(len(chunk) for chunk in chunks)
    file_idx_all = np.concatenate(meta_file_idx, axis=0)
    run_id_all = np.concatenate(meta_run_id, axis=0)
    temp_all = np.concatenate(meta_temp, axis=0)
    aux_valid_all = np.concatenate(meta_aux_valid, axis=0)
    step_idx_all = np.concatenate(meta_step_idx, axis=0)
    decision_id_all = np.concatenate(meta_decision_id, axis=0)
    page_idx_all = np.concatenate(meta_page_idx, axis=0)
    page_cnt_all = np.concatenate(meta_page_cnt, axis=0)

    chosen = column("chosen_local", np.int64)
    legal = column("legal_mask", np.bool_)
    valid = column("outcome_valid") == 1
    action_count = column("action_count", np.int64)
    safe = np.clip(chosen, 0, MAX_ACTIONS - 1)
    online_mask = ((column("is_online") == 1) & valid & (chosen >= 0) & (chosen < MAX_ACTIONS)
                   & legal[np.arange(num_rows), safe] & (action_count > 0))

    tensors = {
        "file_idx": torch.from_numpy(file_idx_all),
        "run_id": torch.from_numpy(run_id_all),
        "sampling_temperature": torch.from_numpy(temp_all),
        "aux_valid_mask": torch.from_numpy(aux_valid_all),
        "step_index": torch.from_numpy(step_idx_all),
        "decision_id": torch.from_numpy(decision_id_all),
        "page_index": torch.from_numpy(page_idx_all),
        "page_count": torch.from_numpy(page_cnt_all),
        "true_slot_cards": torch.from_numpy(np.concatenate(meta_slots).astype(np.int64)),
        "selection_order": torch.from_numpy(np.concatenate(meta_order)),
        "max_selections": torch.from_numpy(np.concatenate(meta_max).astype(np.int64)),
        "prefix_conditioned": torch.from_numpy(np.concatenate(meta_prefix)),
        "min_selections": torch.from_numpy(np.concatenate(meta_min).astype(np.int64)),
        "lineage_id": torch.from_numpy(np.concatenate(meta_lineage)),
        "episode_id": torch.from_numpy(column("episode_id", np.int64)),
        "player": torch.from_numpy(column("player", np.int64)),
        "turn": torch.from_numpy(column("turn", np.int64)),
        "phase_flag": torch.from_numpy(column("phase_flag", np.int64)),
        "is_online": torch.from_numpy(online_mask.astype(np.bool_)),
        "outcome_valid": torch.from_numpy(valid),
        "wdl_label": torch.from_numpy(column("wdl_label", np.int64)),
        "opp_clan_idx": torch.from_numpy(column("opp_clan", np.int64)),
        "action_count": torch.from_numpy(action_count),
        "chosen_local": torch.from_numpy(chosen),
        "old_logp": torch.from_numpy(column("old_logp", np.float32)),
        "old_action_logp": torch.from_numpy(np.concatenate(meta_action_logp)),
        "old_v": torch.from_numpy(column("old_v", np.float32)),
        "terminal_reward": torch.from_numpy(column("terminal_reward", np.float32)),
        "aux_targets": torch.from_numpy(column("aux_targets", np.float32)),
        "card_indices": torch.from_numpy(column("card_indices", np.int64)),
        "pad_mask": torch.from_numpy(column("pad_mask", np.bool_)),
        "entity_feats": torch.from_numpy(column("entity_feats", np.float32)),
        "own_deck_bag": torch.from_numpy(column("own_deck_bag", np.float32)),
        "obs_opp_bag": torch.from_numpy(column("obs_opp_bag", np.float32)),
        "act_kinds": torch.from_numpy(column("act_kinds", np.int64)),
        "act_src": torch.from_numpy(column("act_src", np.int64)),
        "act_dst": torch.from_numpy(column("act_dst", np.int64)),
        "act_feats": torch.from_numpy(column("act_feats", np.float32)),
        "legal_mask": torch.from_numpy(legal),
        "true_opp_hid_bag": torch.from_numpy(column("true_opp_hid_bag", np.float32)),
    }
    return {
        "num_steps": num_rows,
        "online_steps": int(online_mask.sum()),
        "fingerprints": fingerprints,
        "versions": versions,
        "tensors": tensors,
    }


def resolve_held_out_card_indices(ast_bank: dict, held_out_card_ids: Sequence[int], strict: bool = True) -> List[int]:
    """将卡牌 CardId 列表映射到 AST 卡表下标；strict=True 时拒绝任何未知 CardId。"""
    if not held_out_card_ids:
        return []
    cid_to_idx: Dict[int, int] = {}
    for idx, card in enumerate(ast_bank.get("cards", [])):
        cid = card.get("cardId", card.get("card_id"))
        if cid is not None:
            cid_to_idx[int(cid)] = idx
    indices = []
    missing = []
    for raw_cid in held_out_card_ids:
        c = int(raw_cid)
        if c in cid_to_idx:
            indices.append(cid_to_idx[c])
        else:
            missing.append(c)
    if strict and missing:
        raise ValueError(f"Unknown held-out card IDs not found in AST bank: {sorted(set(missing))}")
    return sorted(set(indices))


def audit_zero_shot_exposure(tensors: dict, held_out_indices: Sequence[int],
                             held_out_cores: Sequence[Sequence[int]] = ()) -> dict:
    """Check visible/hidden cards and complete held-out cores in bounded row blocks."""
    if not tensors or not (held_out_indices or held_out_cores):
        return {"heldOutCount": len(held_out_indices), "exposedIndices": [], "exposedRows": 0, "clean": True}
    ids = torch.tensor(sorted(set(map(int, held_out_indices))), dtype=torch.long)
    cores = [torch.tensor(core, dtype=torch.long) for core in held_out_cores]
    if any(len(set(core)) < 2 for core in held_out_cores):
        raise ValueError("A held-out core requires at least two distinct cards")
    exposed = torch.zeros(len(ids), dtype=torch.bool)
    core_rows = [0] * len(cores)
    exposed_rows = 0
    n = tensors.num_rows if isinstance(tensors, OnlineColumnarView) else len(tensors["card_indices"])
    for start in range(0, n, 2048):
        rows = slice(start, start + 2048)
        cards = _fetch_rows(tensors, "card_indices", rows).masked_fill(_fetch_rows(tensors, "pad_mask", rows), -1)
        cards = torch.where(cards <= -2, -2 - cards, cards)
        own_bag = _fetch_rows(tensors, "own_deck_bag", rows)
        observed = _fetch_rows(tensors, "obs_opp_bag", rows)
        hidden = _fetch_rows(tensors, "true_opp_hid_bag", rows)
        slots = _fetch_rows(tensors, "true_slot_cards", rows) if "true_slot_cards" in tensors else None
        feats = _fetch_rows(tensors, "entity_feats", rows)
        cemetery = feats[:, 0, CEMETERY_FEATURE_START:].long() - 1
        hits = ((cards[:, :, None] == ids).any(1) | (cemetery[:, :, None] == ids).any(1)
                | (own_bag[:, ids] > 0) | (observed[:, ids] > 0) | (hidden[:, ids] > 0))
        if slots is not None:
            hits |= (slots[:, :, None] == ids).any(1)
        exposed |= hits.any(0)
        row_hit = hits.any(1)
        owner = feats[:, :, 1]
        foe_visible = (owner <= 0) | (feats[:, :, 0] == 5)
        for i, core in enumerate(cores):
            matches = cards[:, :, None] == core
            ours = (own_bag[:, core] > 0) | (matches & (owner >= 0).unsqueeze(-1)).any(1)
            ours |= (cemetery[:, :2, None] == core).any(1)
            foe = (observed[:, core] > 0) | (hidden[:, core] > 0) | (matches & foe_visible.unsqueeze(-1)).any(1)
            if slots is not None:
                foe |= (slots[:, :, None] == core).any(1)
            foe |= (cemetery[:, 2:, None] == core).any(1)
            core_hit = ours.all(1) | foe.all(1)
            core_rows[i] += int(core_hit.sum())
            row_hit |= core_hit
        exposed_rows += int(row_hit.sum())

    return {
        "heldOutCount": len(ids),
        "exposedIndices": ids[exposed].tolist(),
        "exposedRows": exposed_rows,
        "coreExposures": [{"indices": list(core), "rows": count} for core, count in zip(held_out_cores, core_rows)],
        "clean": exposed_rows == 0,
    }


def compute_gae_advantages(
    episode_ids: torch.Tensor,
    players: torch.Tensor,
    old_v: torch.Tensor,
    terminal_rewards: torch.Tensor,
    outcome_valid: torch.Tensor,
    is_online: Optional[torch.Tensor] = None,
    gamma: float = 1.0,
    gae_lambda: float = 0.95,
    file_indices: Optional[torch.Tensor] = None,
    run_ids: Optional[torch.Tensor] = None,
    turns: Optional[torch.Tensor] = None,
    step_indices: Optional[torch.Tensor] = None,
    lambda_per_turn: bool = False,
    intra_turn_lambda: Optional[float] = None,
    phase_flags: Optional[torch.Tensor] = None,
    lineage_ids: Optional[torch.Tensor] = None,
    free_mask: Optional[torch.Tensor] = None,
    precomputed_groups: Optional[List[np.ndarray]] = None,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """
    按 (file_idx, run_id, episode_id, player) 序列并按 step_index 升序计算 GAE(λ) 优势：
      - 232.md 维度4 P0 修复：显式按 step_index 排序防并发乱序破坏递推；默认 gamma=1.0 与无折扣终局 WDL 严格对齐；
      - 若提供 is_online，则在 GAE 递推与均值/方差标准化之前彻底隔离所有离线/非在线/兄弟分页行；
      - 不同文件或不同 run_id 即使拥有相同 episode_id 也严格隔离，永不串成一局；
      - 若提供 turns，则执行按回合折扣（Turn-based Discounting）：同回合内连续动作 γ=1.0，跨回合时才乘 γ。
    """
    n = len(episode_ids)
    adv = torch.zeros(n, dtype=torch.float32)
    ret = torch.zeros(n, dtype=torch.float32)

    tn_np = turns.cpu().numpy() if turns is not None else None
    ok_np = outcome_valid.cpu().numpy().astype(bool)

    if precomputed_groups is not None:
        group_arrays = precomputed_groups
    else:
        ep_np = episode_ids.cpu().numpy()
        pl_np = players.cpu().numpy()
        fi_np = file_indices.cpu().numpy() if file_indices is not None else np.zeros(n, dtype=np.int64)
        rn_np = run_ids.cpu().numpy() if run_ids is not None else np.zeros(n, dtype=np.int64)
        ln_np = lineage_ids.cpu().numpy() if lineage_ids is not None else np.zeros(n, dtype=np.int64)
        si_np = step_indices.cpu().numpy() if step_indices is not None else None
        on_np = is_online.cpu().numpy().astype(bool) if is_online is not None else np.ones(n, dtype=bool)
        online_idx = np.flatnonzero(on_np)
        if len(online_idx) == 0:
            group_arrays = []
        else:
            sort_keys = (
                online_idx,
                si_np[online_idx] if si_np is not None else online_idx,
                pl_np[online_idx],
                ep_np[online_idx],
                ln_np[online_idx],
                rn_np[online_idx],
                fi_np[online_idx],
            )
            order = np.lexsort(sort_keys)
            ordered = online_idx[order]
            changed = (
                (fi_np[ordered[1:]] != fi_np[ordered[:-1]])
                | (rn_np[ordered[1:]] != rn_np[ordered[:-1]])
                | (ln_np[ordered[1:]] != ln_np[ordered[:-1]])
                | (ep_np[ordered[1:]] != ep_np[ordered[:-1]])
                | (pl_np[ordered[1:]] != pl_np[ordered[:-1]])
            )
            split_pts = np.flatnonzero(changed) + 1
            group_arrays = np.split(ordered, split_pts)

    v_np = old_v.cpu().numpy()
    r_np = terminal_rewards.cpu().numpy()
    free_np = free_mask.cpu().numpy().astype(bool) if free_mask is not None else None

    adv_np = np.zeros(n, dtype=np.float32)
    ret_np = np.zeros(n, dtype=np.float32)
    for idxs in group_arrays:
        t_len = len(idxs)
        if t_len == 0 or not ok_np[idxs[-1]]:
            continue
        # 263.md 4.2：跳过强制单动作步（action_count <= 1），避免空回合插入额外 lambda 衰减与伪自举噪声；保留终局奖励
        term_r = float(r_np[int(idxs[-1])])
        if free_np is not None:
            active_idxs = [int(i) for i in idxs if free_np[int(i)]]
            if not active_idxs:
                continue
        else:
            active_idxs = [int(i) for i in idxs]
        gae = 0.0
        a_len = len(active_idxs)
        for pos in range(a_len - 1, -1, -1):
            cur = active_idxs[pos]
            is_last = pos == a_len - 1
            reward = term_r if is_last else 0.0
            next_v = 0.0 if is_last else float(v_np[active_idxs[pos + 1]])
            same_turn = not is_last and tn_np is not None and tn_np[active_idxs[pos + 1]] == tn_np[cur]
            step_gamma = 1.0 if same_turn else gamma
            if same_turn:
                step_lambda = float(intra_turn_lambda) if intra_turn_lambda is not None else (1.0 if lambda_per_turn else gae_lambda)
            else:
                step_lambda = gae_lambda
            delta = reward + step_gamma * next_v - float(v_np[cur])
            gae = delta + step_gamma * step_lambda * gae
            adv_np[cur] = gae
            ret_np[cur] = gae + float(v_np[cur])
    adv = torch.from_numpy(adv_np)
    ret = torch.from_numpy(ret_np)

    norm_mask = outcome_valid.bool() & (is_online.bool() if is_online is not None else torch.ones(n, dtype=torch.bool))
    if free_mask is not None:
        norm_mask = norm_mask & free_mask.bool()
    if norm_mask.sum() > 1:
        raw_adv = adv.clone()
        global_vals = raw_adv[norm_mask]
        g_mean = global_vals.mean()
        g_std = global_vals.std(unbiased=False).clamp_min(0.1)
        adv[norm_mask] = (global_vals - g_mean) / g_std
        if phase_flags is not None:
            phases = phase_flags.cpu()
            prior_n = 256.0
            for phase in torch.unique(phases[norm_mask]):
                rows = norm_mask & (phases == phase)
                cnt = float(rows.sum())
                if cnt >= 16.0:
                    values = raw_adv[rows]
                    w = cnt / (cnt + prior_n)
                    p_mean = w * values.mean() + (1.0 - w) * g_mean
                    p_std = (w * values.std(unbiased=False) + (1.0 - w) * g_std).clamp_min(0.1)
                    # 防止换牌阶段 (phase==1) 因原始方差偏小被过度放大噪声
                    if int(phase) == 1:
                        p_std = torch.maximum(p_std, g_std)
                    adv[rows] = (values - p_mean) / p_std
    return adv, ret


def _build_multipage_groups(tensors: dict) -> Dict[Tuple[int, int], List[int]]:
    """为所有 page_count > 1 的决策按 (file_idx, decision_id) 索引全部页面行号（按 page_index 排序）。"""
    if "page_count" not in tensors:
        return {}
    pc = tensors["page_count"].cpu().numpy()
    multi_rows = np.nonzero(pc > 1)[0]
    if len(multi_rows) == 0:
        return {}
    fi = tensors["file_idx"].cpu().numpy()
    did = tensors["decision_id"].cpu().numpy()
    pi = tensors["page_index"].cpu().numpy()
    raw_groups: Dict[Tuple[int, int], List[Tuple[int, int]]] = defaultdict(list)
    for r in multi_rows:
        raw_groups[(int(fi[r]), int(did[r]))].append((int(pi[r]), int(r)))
    return {k: [r for _, r in sorted(v, key=lambda x: x[0])] for k, v in raw_groups.items()}


STATE_COLUMNS = ("card_indices", "pad_mask", "entity_feats", "own_deck_bag", "obs_opp_bag", "opp_clan_idx")
ACTION_COLUMNS = ("act_kinds", "act_src", "act_dst", "act_feats", "legal_mask")


def paged_actions(pages):
    return tuple(pages[k].reshape(1, -1, ACT_FEAT_DIM) if k == "act_feats" else pages[k].reshape(1, -1)
                 for k in ACTION_COLUMNS)


def forward_paged_decision(model, pages, **forward_options):
    """Score one complete action set. Trajectory pages share a single state."""
    return model(*(pages[k][:1] for k in STATE_COLUMNS), *paged_actions(pages), **forward_options)


def decision_action_support(legal, kinds, order, phase, minimum, chosen):
    """Return the action support at each sampled subdecision and its chosen index."""
    if order is None:
        return legal.unsqueeze(0), chosen.reshape(1)
    positions = torch.nonzero(order, as_tuple=True)[0]
    positions = positions[order[positions].argsort()]
    if phase == 1:
        slots = torch.arange(len(legal), device=legal.device) // 2
        return legal & (positions[:, None] // 2 == slots), positions
    ranks = order[positions, None]
    remaining = (order == 0) | (order >= ranks)
    may_select = (kinds != 12) | (ranks > minimum)
    return legal & remaining & may_select, positions


def prefix_action_tensors(pages, order, positions, phase, maximum):
    features = pages["act_feats"].reshape(1, -1, ACT_FEAT_DIM).expand(len(positions), -1, -1).clone()
    ranks = order[positions, None]
    prior = torch.where((order > 0) & (order < ranks), order, 0).float()
    capacity = positions.numel() if phase == 1 else maximum
    legal = pages["legal_mask"].reshape(1, -1).expand(len(positions), -1)
    features[:, :, 8] = prior / capacity
    features[:, :, 9] = ((ranks.float() - 1) / capacity) * legal
    size = len(positions)
    actions = tuple(pages[k].reshape(1, -1).expand(size, -1) for k in ("act_kinds", "act_src", "act_dst"))
    return (*actions, features, legal)


def single_page_prefix_actions(batch, owners, positions):
    """Reconstruct selected subdecisions from an already staged minibatch."""
    kinds, src, dst, feats, legal = (batch[key][owners] for key in ACTION_COLUMNS)
    order = batch["selection_order"][owners]
    ranks = order.gather(1, positions[:, None])
    mulligan = batch["phase_flag"][owners, None] == 1
    actions = torch.arange(legal.shape[-1], device=legal.device)
    same_slot = actions // 2 == positions[:, None] // 2
    remaining = (order == 0) | (order >= ranks)
    may_select = (kinds != 12) | (ranks > batch["min_selections"][owners, None])
    support = legal & torch.where(mulligan, same_slot, remaining & may_select)

    capacity = torch.where(mulligan, (order != 0).sum(dim=-1, keepdim=True),
                           batch["max_selections"][owners, None]).clamp_min(1)
    prefix = batch["prefix_conditioned"][owners, None]
    prior = torch.where((order > 0) & (order < ranks), order, 0)
    feats[:, :, 8] = torch.where(prefix, prior.float() / capacity, feats[:, :, 8])
    feats[:, :, 9] = torch.where(prefix, (ranks.float() - 1) / capacity * legal, feats[:, :, 9])
    return (kinds, src, dst, feats, legal), support


def prefix_policy_logits(model, pages, order, positions, phase, maximum, *, encoded_state=None, **options):
    actions = prefix_action_tensors(pages, order, positions, phase, maximum)
    size = len(positions)
    if encoded_state is not None or (hasattr(model, "encode_state") and hasattr(model, "score_actions")):
        x_single = encoded_state
        if x_single is None:
            x_single = model.encode_state(*(pages[k][:1] for k in STATE_COLUMNS), **options)[0]
        return model.score_actions(x_single.expand(size, -1, -1), *actions)[0]
    state = [pages[k][:1].expand(size, *pages[k].shape[1:]) for k in
             ("card_indices", "pad_mask", "entity_feats", "own_deck_bag", "obs_opp_bag", "opp_clan_idx")]
    return model(*state, *actions, **options)[0]


def selected_decision_logp(logits, mask, positions, temperature):
    log_dist = F.log_softmax((logits.float() / temperature).masked_fill(~mask, -1e9), dim=-1)
    return log_dist.gather(1, positions[:, None]).squeeze(-1)


def decision_policy_stats(logits, reference, mask, positions, temperature, normalize_entropy=False, return_entropy_control=False):
    log_dist = F.log_softmax((logits.float() / temperature).masked_fill(~mask, -1e9), dim=-1)
    chosen_logp = log_dist.gather(1, positions[:, None]).sum()
    if reference is None:
        return chosen_logp, None, None
    prob = log_dist.exp().masked_fill(~mask, 0.0)
    ref_log_dist = F.log_softmax((reference.float() / temperature).masked_fill(~mask, -1e9), dim=-1)
    safe_log_dist = log_dist.masked_fill(~mask, 0.0)
    # 仅对自由子步（legal > 1）归一化熵与磁铁 KL，避免强制单动作子步稀释多步正则权重
    free_mask = mask.sum(dim=-1) > 1
    free_f = free_mask.float()
    inv_free = 1.0 / free_f.sum().clamp_min(1.0)
    entropies = -(prob * safe_log_dist).sum(dim=-1) * free_f
    controlled_entropy = (entropies / mask.sum(dim=-1).clamp_min(2).log()).sum() * inv_free
    entropy = entropies.sum() * inv_free
    kl = ((prob * (log_dist - ref_log_dist).masked_fill(~mask, 0.0)).sum(dim=-1) * free_f).sum() * inv_free
    if return_entropy_control:
        return chosen_logp, entropy, kl, controlled_entropy
    return chosen_logp, controlled_entropy if normalize_entropy else entropy, kl


@torch.no_grad()
def verify_ppo_ratio_unity(
    model: ReshadowOmegaModel,
    tensors: dict,
    device: torch.device,
    batch_size: int = 128,
    zero_shot_mask: Optional[torch.Tensor] = None,
    wide_simd_replay: bool = False,
    mask_mulligan_heuristics: bool = False,
    value_tables=None,
    amp_dtype=None,
) -> dict:
    """
    用冻结模型在更新前分批重算在线步概率，校验 exp(new_logp - old_logp) ≈ 1.0：
      - 自动按每条样本记录的 sampling_temperature 缩放 logits；
      - 自动对 page_count > 1 的跨页决策汇总全部页面 logits 后再全局 log_softmax；
      - 作为训练前阻塞式门禁使用。
    """
    model.eval()
    online_idx = torch.nonzero(tensors["is_online"], as_tuple=False).squeeze(-1)
    if online_idx.numel() == 0:
        return {"count": 0, "meanRatio": 0.0, "maxAbsRatioErr": 0.0, "multiPageCount": 0}

    has_temp = "sampling_temperature" in tensors
    has_pages = "page_count" in tensors
    multi_groups = _build_multipage_groups(tensors)

    multipage = tensors["page_count"][online_idx] > 1 if has_pages else torch.zeros_like(online_idx, dtype=torch.bool)
    multipage_count = int(multipage.sum())
    structured = (tensors["selection_order"] != 0).any(dim=-1) if "selection_order" in tensors else None
    special = multipage if structured is None else multipage | structured[online_idx]
    single_rows = online_idx[~special]
    special_rows = online_idx[special].tolist()

    ratio_sum = 0.0
    max_err = 0.0
    worst_row = None
    tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
    options = dict(training_mode=False, apply_id_dropout=False, zero_shot_mask=zero_shot_mask,
                   precomputed_tables=tables)
    phase_stats = defaultdict(lambda: [0, 0., 0., 0., 0.])
    wide_model = None
    if wide_simd_replay and multipage_count and device.type == "cuda":
        wide_model = copy.deepcopy(model).cpu().eval()
        wide_tables = wide_model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
        wide_options = {**options, "precomputed_tables": wide_tables}

    def replay_state(replay_model, replay_device, inputs, indices, replay_options, *, defer_tables=None):
        with torch.autocast(device_type=replay_device.type, dtype=amp_dtype,
                            enabled=amp_dtype is not None and replay_device.type == "cuda"):
            state = replay_model.encode_state(*(inputs[k] for k in STATE_COLUMNS), **replay_options,
                                              output_mode=2, return_context=value_tables is not None)
            if value_tables is not None:
                public, private = value_tables
                if public is not None:
                    pub_v = state[2].float()
                    if defer_tables is not None:
                        defer_tables[0].append((indices, pub_v))
                    else:
                        public[indices] = pub_v.cpu()
                if private is not None:
                    bag = inputs.get("true_opp_hid_bag")
                    slots = inputs.get("true_slot_cards")
                    if bag is None:
                        bag = _fetch_rows(tensors, "true_opp_hid_bag", indices).to(replay_device)
                    if slots is None and "true_slot_cards" in tensors:
                        slots = _fetch_rows(tensors, "true_slot_cards", indices).to(replay_device)
                    logits = replay_model.compute_privileged_wdl(bag, slots, context=state[-1])
                    priv_v = F.softmax(logits.float(), dim=-1)
                    if defer_tables is not None:
                        defer_tables[1].append((indices, priv_v))
                    else:
                        private[indices] = priv_v.cpu()
        return state[0]

    def track(phases, ratios, log_ratios, weights=None):
        w_all = torch.ones_like(ratios) if weights is None else weights.to(dtype=ratios.dtype)
        for phase in torch.unique(phases).tolist():
            selected = phases == phase
            ratio = ratios[selected]
            values = phase_stats[int(phase)]
            values[0] += len(ratio)
            w = w_all[selected]
            w_sum = float(w.sum())
            if w_sum > 0.0:
                phase_log_ratio = log_ratios[selected]
                values[1] += float(((phase_log_ratio.expm1() - phase_log_ratio).clamp_min(0.0) * w).sum())
                values[2] += float((((ratio - 1).abs() > .2).to(dtype=w.dtype) * w).sum())
                values[4] += w_sum
            values[3] = max(values[3], float((ratio - 1).abs().max()))
    total = int(online_idx.numel())

    # 1) 单页快速批处理路径
    if len(single_rows):
        columns = (*STATE_COLUMNS, *ACTION_COLUMNS, "chosen_local", "old_logp")
        if has_temp:
            columns += ("sampling_temperature",)
        if mask_mulligan_heuristics:
            columns += ("phase_flag",)
        if value_tables is not None and value_tables[1] is not None:
            columns += tuple(k for k in ("true_opp_hid_bag", "true_slot_cards") if k in tensors)
        with ExitStack() as batch_scope:
            if device.type == "cuda":
                batches = batch_scope.enter_context(DoubleBufferedBatches(
                    tensors, single_rows, 0, batch_size, device, dict.fromkeys(columns, _fetch_rows)))
            else:
                batches = ((0, sub, None, {k: _fetch_rows(tensors, k, sub).to(device) for k in columns})
                           for sub in single_rows.split(batch_size))
            single_ratio_chunks = []
            single_log_chunks = []
            single_free_chunks = []
            single_sub_chunks = []
            deferred_val_tables = ([], []) if (value_tables is not None and device.type == "cuda") else None
            finite_ok = torch.ones((), device=device, dtype=torch.bool)
            for _, sub, _, b in batches:
                if mask_mulligan_heuristics:
                    b["act_feats"][:, :, 5:7].masked_fill_(b["phase_flag"][:, None, None] == 1, 0.0)
                if value_tables is None and amp_dtype is None:
                    pol_logits = model(*(b[k] for k in (*STATE_COLUMNS, *ACTION_COLUMNS)), **options, output_mode=2)[0]
                else:
                    x = replay_state(model, device, b, sub, options, defer_tables=deferred_val_tables)
                    with torch.autocast(device_type=device.type, dtype=amp_dtype,
                                        enabled=amp_dtype is not None and device.type == "cuda"):
                        pol_logits = model.score_actions(x, *(b[k] for k in ACTION_COLUMNS))[0]
                temp = b["sampling_temperature"].clamp_min(1e-4).unsqueeze(-1) if has_temp else 1.0
                scaled = (pol_logits.float() / temp).masked_fill(~b["legal_mask"], -1e9)
                logp = F.log_softmax(scaled, dim=-1).gather(1, b["chosen_local"].clamp(0, MAX_ACTIONS - 1).unsqueeze(-1)).squeeze(-1)
                log_ratios = (logp - b["old_logp"]).clamp(-10.0, 10.0)
                ratios = log_ratios.exp()
                free_weights = (b["legal_mask"].sum(dim=-1) > 1).float()
                finite_ok = finite_ok & pol_logits.isfinite().all() & ratios.isfinite().all()
                single_ratio_chunks.append(ratios)
                single_log_chunks.append(log_ratios)
                single_free_chunks.append(free_weights)
                single_sub_chunks.append(sub)
            if deferred_val_tables is not None:
                public, private = value_tables
                if public is not None and deferred_val_tables[0]:
                    pub_idx = torch.cat([idx for idx, _ in deferred_val_tables[0]], dim=0)
                    pub_all = torch.cat([val for _, val in deferred_val_tables[0]], dim=0).cpu()
                    public[pub_idx] = pub_all
                if private is not None and deferred_val_tables[1]:
                    priv_idx = torch.cat([idx for idx, _ in deferred_val_tables[1]], dim=0)
                    priv_all = torch.cat([val for _, val in deferred_val_tables[1]], dim=0).cpu()
                    private[priv_idx] = priv_all
            if single_ratio_chunks:
                if not bool(finite_ok.item()):
                    raise RuntimeError("verify_ppo_ratio_unity: non-finite policy logits or PPO ratios encountered on single-page batch")
                all_ratios = torch.cat(single_ratio_chunks, dim=0).cpu()
                all_logs = torch.cat(single_log_chunks, dim=0).cpu()
                all_free = torch.cat(single_free_chunks, dim=0).cpu()
                all_subs = torch.cat(single_sub_chunks, dim=0)
                track(tensors["phase_flag"][all_subs], all_ratios, all_logs, all_free)
                ratio_sum += float(all_ratios.sum())
                deviation, local_index = (all_ratios - 1.0).abs().max(dim=0)
                if (batch_max_err := float(deviation)) > max_err:
                    max_err = batch_max_err
                    worst_row = int(all_subs[int(local_index)])

    # Full-catalog and structured decisions: batch encode_state (+ privileged WDL) on GPU
    # instead of running batch_size=1 backbone forwards per Mulligan/PendingChoice row.
    gpu_special_meta = []
    cpu_special_meta = []
    for r in special_rows:
        key = (int(tensors["file_idx"][r]), int(tensors["decision_id"][r])) if has_pages else None
        group_rows = multi_groups.get(key, [r])
        cpu_wide = wide_model is not None and len(group_rows) > 1
        (cpu_special_meta if cpu_wide else gpu_special_meta).append((r, group_rows))

    def _finish_special_row(r, group_rows, pol_logits, mask, selected, order, temp_val, sub, *, finite_checked=False):
        nonlocal ratio_sum, max_err, worst_row
        if not finite_checked and not bool(torch.isfinite(pol_logits).all()):
            raise RuntimeError(f"verify_ppo_ratio_unity: non-finite policy logits on special decision {r}")
        step_logp = selected_decision_logp(pol_logits, mask, selected, temp_val)
        new_lp = float(step_logp.sum())
        old_lp = float(tensors["old_logp"][r])
        joint_log_ratio = new_lp - old_lp
        log_ratio = float(np.clip(joint_log_ratio, -10.0, 10.0))
        step_ratios = torch.tensor([log_ratio], dtype=torch.float32)
        step_weights = torch.tensor([1.0 if int(mask.sum(dim=-1).max()) > 1 else 0.0], dtype=torch.float32)
        if order is not None and "old_action_logp" in tensors:
            old_steps = tensors["old_action_logp"][sub].flatten()[selected]
            if old_steps.isfinite().all():
                step_ratios = (step_logp - old_steps).clamp(-10.0, 10.0)
                free_steps = (mask.sum(dim=-1) > 1).float()
                step_weights = free_steps / free_steps.sum().clamp_min(1.0)
        ratio_val = float(np.exp(log_ratio))
        track(tensors["phase_flag"][r:r + 1].expand_as(step_ratios), step_ratios.exp(), step_ratios, step_weights)
        if not np.isfinite(ratio_val):
            raise RuntimeError(f"verify_ppo_ratio_unity: non-finite ratio on multi-page row {r}")
        ratio_sum += ratio_val
        replay_error = max(abs(ratio_val - 1.0), float((step_ratios.exp() - 1.0).abs().max()))
        if replay_error > max_err:
            max_err = replay_error
            worst_row = r

    for start in range(0, len(gpu_special_meta), batch_size):
        chunk = gpu_special_meta[start:start + batch_size]
        chunk_rows = torch.tensor([r for r, _ in chunk], dtype=torch.long)
        state_b = {k: _fetch_rows(tensors, k, chunk_rows).to(device) for k in STATE_COLUMNS}
        x_chunk = replay_state(model, device, state_b, chunk_rows, options)
        with torch.autocast(device_type=device.type, dtype=amp_dtype,
                            enabled=amp_dtype is not None and device.type == "cuda"):
            replay = []
            for local_i, (r, group_rows) in enumerate(chunk):
                sub = torch.tensor(group_rows, dtype=torch.long)
                b = {k: _fetch_rows(tensors, k, sub) for k in ACTION_COLUMNS}
                phase = int(tensors["phase_flag"][r])
                if mask_mulligan_heuristics and phase == 1:
                    b["act_feats"][:, :, 5:7] = 0.0
                temp_val = float(tensors["sampling_temperature"][r].clamp_min(1e-4)) if has_temp else 1.0
                pos_in_group = group_rows.index(r)
                global_chosen = pos_in_group * MAX_ACTIONS + int(tensors["chosen_local"][r])
                order = tensors["selection_order"][sub].flatten() if structured is not None and structured[r] else None
                mask, selected = decision_action_support(
                    b["legal_mask"].flatten(), b["act_kinds"].flatten(), order,
                    phase, int(tensors["min_selections"][r]) if order is not None else 0,
                    torch.tensor(global_chosen),
                )
                prefix = order is not None and "prefix_conditioned" in tensors and tensors["prefix_conditioned"][r]
                if prefix:
                    actions = prefix_action_tensors(b, order, selected, phase, int(tensors["max_selections"][r]))
                else:
                    actions = paged_actions(b)
                replay.append((local_i, r, group_rows, actions, mask, selected, order, temp_val, sub))
            if replay:
                width = max(actions[-1].shape[1] for _, _, _, actions, *_ in replay)
                action_batch = tuple(
                    torch.cat([
                        F.pad(actions[col], (0, 0, 0, width - actions[col].shape[1]) if col == 3
                              else (0, width - actions[col].shape[1]))
                        for _, _, _, actions, *_ in replay
                    ]).to(device)
                    for col in range(len(ACTION_COLUMNS)))
                state_rows = torch.tensor(
                    [local_i for local_i, _, _, actions, *_ in replay for _ in range(actions[-1].shape[0])],
                    device=device, dtype=torch.long)
                special_logits_cpu = model.score_actions(x_chunk[state_rows], *action_batch)[0].float().cpu()
                if not bool(torch.isfinite(special_logits_cpu).all()):
                    raise RuntimeError("verify_ppo_ratio_unity: non-finite policy logits on special decision chunk")
                offset = 0
                for _, r, group_rows, actions, mask, selected, order, temp_val, sub in replay:
                    count = actions[-1].shape[0]
                    size = actions[-1].shape[1]
                    pol_logits = special_logits_cpu[offset:offset + count, :size]
                    offset += count
                    _finish_special_row(r, group_rows, pol_logits, mask, selected, order, temp_val, sub, finite_checked=True)

    for r, group_rows in cpu_special_meta:
        replay_model = wide_model
        replay_options = wide_options
        replay_device = torch.device("cpu")
        sub = torch.tensor(group_rows, dtype=torch.long)
        b = {k: _fetch_rows(tensors, k, sub).to(replay_device) for k in ACTION_COLUMNS}
        b.update({k: _fetch_rows(tensors, k, slice(r, r + 1)).to(replay_device) for k in STATE_COLUMNS})
        if mask_mulligan_heuristics and int(tensors["phase_flag"][r]) == 1:
            af = b["act_feats"].clone()
            af[:, :, 5:7] = 0.0
            b["act_feats"] = af
        temp_val = float(tensors["sampling_temperature"][r].clamp_min(1e-4)) if has_temp else 1.0
        pos_in_group = group_rows.index(r)
        global_chosen = pos_in_group * MAX_ACTIONS + int(tensors["chosen_local"][r])
        order = tensors["selection_order"][sub].flatten().to(replay_device) if structured is not None and structured[r] else None
        mask, selected = decision_action_support(
            b["legal_mask"].flatten(), b["act_kinds"].flatten(), order,
            int(tensors["phase_flag"][r]), int(tensors["min_selections"][r]) if order is not None else 0,
            torch.tensor(global_chosen, device=replay_device),
        )
        prefix = order is not None and "prefix_conditioned" in tensors and tensors["prefix_conditioned"][r]
        if value_tables is None and amp_dtype is None:
            if prefix:
                pol_logits = prefix_policy_logits(replay_model, b, order, selected, int(tensors["phase_flag"][r]),
                                                  int(tensors["max_selections"][r]), **replay_options)
            else:
                pol_logits = forward_paged_decision(replay_model, b, **replay_options)[0]
        else:
            x = replay_state(replay_model, replay_device, b, slice(r, r + 1), replay_options)
            if prefix:
                pol_logits = prefix_policy_logits(replay_model, b, order, selected, int(tensors["phase_flag"][r]),
                                                  int(tensors["max_selections"][r]), encoded_state=x)
            else:
                pol_logits = replay_model.score_actions(x, *paged_actions(b))[0]
        _finish_special_row(r, group_rows, pol_logits, mask, selected, order, temp_val, sub)

    return {
        "count": total,
        "meanRatio": ratio_sum / max(1, total),
        "maxAbsRatioErr": max_err,
        "worstRow": worst_row,
        "multiPageCount": multipage_count,
        "approxKl": sum(item[1] for item in phase_stats.values()) / max(1e-9, sum(item[4] for item in phase_stats.values())),
        "byPhase": {phase: {"count": count, "approxKl": kl / max(1e-9, weight_sum), "clipFractionAtPointTwo": clip / max(1e-9, weight_sum),
                            "maxAbsRatioErr": error}
                    for phase, (count, kl, clip, error, weight_sum) in phase_stats.items()},

    }


def _score_ordinary_policy(model, encoded, batch, rows, width):
    if not len(rows):
        return encoded.new_zeros(batch["legal_mask"].shape)
    actions = tuple(batch[key][:, :width] for key in ACTION_COLUMNS)
    all_ordinary = len(rows) == len(encoded)
    if all_ordinary:
        logits, _ = model.score_actions(encoded, *actions)
    else:
        logits, _ = model.score_actions(encoded[rows], *(column[rows] for column in actions))
    logits = logits.to(encoded.dtype)
    if width < MAX_ACTIONS:
        logits = F.pad(logits, (0, MAX_ACTIONS - width))
    if all_ordinary:
        return logits
    return encoded.new_zeros(batch["legal_mask"].shape).index_copy(0, rows, logits)


def ppo_train_epoch(
    model: ReshadowOmegaModel,
    ema: ModelEma,
    optimizer: HybridMuonAdamW,
    tensors: dict,
    advantages: torch.Tensor,
    returns: Optional[torch.Tensor],
    device: torch.device,
    batch_size: int = 64,
    clip_eps: float = 0.2,
    entropy_coef: float = 0.01,
    magnet_kl_coef: float = 0.05,
    priv_critic_coef: float = 0.5,
    aux_coef: float = 0.2,
    belief_coef: float = 0.25,
    use_learnability_weight: bool = True,
    zero_shot_mask: Optional[torch.Tensor] = None,
    target_kl: Optional[float] = None,
    kl_lr_target: Optional[float] = None,
    confident_prob_thresh: float = 0.92,
    confident_keep_prob: float = 1.0,
    id_residual_l2_coef: float = 1e-3,
    slot_belief_coef: float = 0.15,
    belief_count_coef: float = 0.05,
    dual_clip: Optional[float] = 3.0,
    public_critic_coef: float = 0.5,
    ast_consistency_coef: float = 0.0,
    lr_warmup_fraction: float = 0.0,
    target_entropy: Optional[float] = None,
    scaler: Optional[torch.amp.GradScaler] = None,
    search_advice=None,
    search_policy_coef: float = 0.2,
    search_value_coef: float = 0.25,
    search_batch_size: int = 16,
    public_wdl_targets: Optional[torch.Tensor] = None,
    priv_wdl_targets: Optional[torch.Tensor] = None,
    mask_mulligan_heuristics: bool = False,
    kl_lr_scale: float = 1.0,
    initial_kl: Optional[float] = None,
    policy_objective: str = "ppo",
    step_offset: int = 0,
    total_planned_steps: Optional[int] = None,
    max_legal_col_cpu: Optional[torch.Tensor] = None,
    initial_actor_stopped: bool = False,
    ema_logp_cache: Optional[Tuple[torch.Tensor, torch.Tensor]] = None,
) -> dict:
    """
    执行一轮纯在线 PPO，公开和特权价值头各自拟合同一个真实终局标签（或 EMA TD(lambda) 软目标）。
    """
    model.train()
    if policy_objective not in ("ppo", "spo") or clip_eps <= 0:
        raise ValueError("Policy objective requires ppo or spo and a positive clipEps")
    base_lrs = [(group, float(group["lr"])) for group in optimizer.param_groups]
    private_groups = optimizer.privileged.param_groups if optimizer.privileged is not None else ()
    private_group_ids = {id(group) for group in private_groups}
    kl_lr_scale = float(kl_lr_scale)
    has_temp = "sampling_temperature" in tensors
    has_aux_valid = "aux_valid_mask" in tensors
    has_pages = "page_count" in tensors
    multi_groups = _build_multipage_groups(tensors)
    structured = (tensors["selection_order"] != 0).any(dim=-1) if "selection_order" in tensors else None

    # 仅保留真实在线且终局有效的决策头（剔除多页兄弟续页与离线对手行，避免主干与特权 Critic 在零权重的离线行上白烧算力）
    valid_rows = tensors["outcome_valid"].bool() & tensors["is_online"].bool()
    train_indices = torch.nonzero(valid_rows, as_tuple=False).squeeze(-1)

    # 232.md 维度4 P1 修复：Confident Subsampling 仅作用于策略权重并乘 1/keep_prob IS 校正，
    # 绝不截断 WDL / 特权 Critic / 信念头样本，保证价值头校准无偏
    pol_is_weight_all = torch.ones(len(advantages), dtype=torch.float32)
    if confident_keep_prob < 1.0 and int(train_indices.numel()) > 0:
        kp = max(1e-3, float(confident_keep_prob))
        old_p = torch.exp(_fetch_rows(tensors, "old_logp", train_indices).clamp(-20.0, 0.0))
        ef_sub = _fetch_rows(tensors, "entity_feats", train_indices)
        phase_f = ef_sub[:, 0, 24]
        own_hp = ef_sub[:, 0, 3]
        foe_hp = ef_sub[:, 0, 4]
        is_exempt = (phase_f > 0.1) | (own_hp <= 0.5) | (foe_hp <= 0.5) | (~tensors["is_online"][train_indices])
        if has_pages:
            is_exempt = is_exempt | (tensors["page_count"][train_indices] > 1)
        is_easy_conf = (old_p > float(confident_prob_thresh)) & (~is_exempt)
        # Deterministic soft downweighting avoids 1/kp Horvitz-Thompson variance inflation while keeping full batch compute.
        sub_w = torch.where(is_easy_conf, torch.full_like(old_p, kp), torch.ones_like(old_p))
        pol_is_weight_all[train_indices] = sub_w

    n = int(train_indices.numel())
    # 264.md §3.2.3 + 267.md P1-5：三桶分块交错排布（纯主阶段 / 单页换牌抉择 / 宽页），
    # 让 85%-95% 纯主阶段 batch 完全跳过 GPU nonzero() 同步与 Epoch-1 极小批 ema.shadow 前向
    if n > 0:
        is_wide_all = (tensors["page_count"][train_indices] > 1) if has_pages else torch.zeros(n, dtype=torch.bool)
        is_struct_single_all = (
            (structured[train_indices] & tensors["is_online"][train_indices] & (~is_wide_all))
            if structured is not None else torch.zeros(n, dtype=torch.bool)
        )
        if bool(is_wide_all.any()) or bool(is_struct_single_all.any()):
            ord_tr = train_indices[(~is_wide_all) & (~is_struct_single_all)]
            spec_tr = train_indices[is_struct_single_all]
            wide_tr = train_indices[is_wide_all]
            full_chunks = []
            tail_chunks = []
            for src in (ord_tr, spec_tr, wide_tr):
                if len(src) == 0:
                    continue
                if len(src) > 1:
                    src = src[torch.randperm(len(src))]
                for i in range(0, len(src), batch_size):
                    c = src[i:i + batch_size]
                    (full_chunks if len(c) == batch_size else tail_chunks).append(c)
            if full_chunks:
                chunk_order = torch.randperm(len(full_chunks)).tolist()
                ordered_chunks = [full_chunks[i] for i in chunk_order] + tail_chunks
            else:
                ordered_chunks = tail_chunks
            perm = torch.cat(ordered_chunks, dim=0)
        else:
            perm = train_indices[torch.randperm(n)]
    else:
        perm = train_indices[torch.randperm(n)]
    search_batches = (search_advice.batches(math.ceil(n / batch_size), search_batch_size)
                      if search_advice is not None else {})
    totals = defaultdict(float)
    metric_totals = {}
    batches = 0
    ema_kl_val = initial_kl
    entropy_scale = entropy_coef
    brake_cooldown = 0
    use_amp = device.type == "cuda"
    amp_dtype = cuda_amp_dtype(device) if use_amp else torch.float16
    use_scaler = use_amp and amp_dtype == torch.float16
    if scaler is None:
        scaler = torch.amp.GradScaler("cuda", enabled=use_scaler)
    adam_params = [param for group in optimizer.adam.param_groups for param in group["params"]] if optimizer.adam else []
    muon_params = [param for group in optimizer.muon.param_groups for param in group["params"]] if optimizer.muon else []
    private_params = (
        [param for group in optimizer.privileged.param_groups for param in group["params"]]
        if optimizer.privileged is not None
        else []
    )

    optimization_columns = (*STATE_COLUMNS, *ACTION_COLUMNS, "chosen_local", "old_logp", "old_v",
                            "phase_flag", "is_online", "outcome_valid", "wdl_label", "terminal_reward",
                            "aux_targets", "true_opp_hid_bag")
    optimization_columns += tuple(k for k in ("sampling_temperature", "aux_valid_mask", "true_slot_cards",
                                              "selection_order", "min_selections", "max_selections",
                                              "prefix_conditioned", "old_action_logp") if k in tensors)
    ema_tables = None
    zs_dev = (
        zero_shot_mask.to(device=model.ast_enc.id_residual.device, dtype=torch.bool)
        if zero_shot_mask is not None else None
    )
    search_batch_list = list(search_batches.values()) if search_batches else []
    num_ppo_batches = max(1, math.ceil(n / batch_size))
    # 266.md P1-3：保留 265 循环均匀覆盖，但在极小残局池（单 epoch 重复超过 2 遍）时平滑衰减步权防过拟合
    reanalysis_step_scale = (
        min(1.0, 2.0 * len(search_batch_list) / num_ppo_batches) if search_batch_list else 1.0
    )
    has_action_count = "action_count" in tensors
    action_count_cpu = tensors["action_count"] if has_action_count else None
    if max_legal_col_cpu is None and use_amp and n > 0:
        # Precompute highest legal action index per row once if caller did not provide it.
        max_legal_col_cpu = torch.zeros(len(advantages), dtype=torch.int16)
        col_ids = torch.arange(MAX_ACTIONS, dtype=torch.int16)
        for chunk_idx in train_indices.split(4096):
            lm_chunk = _fetch_rows(tensors, "legal_mask", chunk_idx)
            max_legal_col_cpu[chunk_idx] = (lm_chunk.to(torch.int16) * (col_ids + 1)).amax(dim=-1)
    actor_stopped = bool(initial_actor_stopped)
    advantages_dev = advantages.to(device) if use_amp else advantages
    pol_is_weight_dev = pol_is_weight_all.to(device) if use_amp else pol_is_weight_all
    public_wdl_targets_dev = public_wdl_targets.to(device) if (use_amp and public_wdl_targets is not None) else public_wdl_targets
    priv_wdl_targets_dev = priv_wdl_targets.to(device) if (use_amp and priv_wdl_targets is not None) else priv_wdl_targets
    with ExitStack() as batch_scope:
        if use_amp:
            batch_iterator = batch_scope.enter_context(DoubleBufferedBatches(
                    tensors, perm, 0, batch_size, device, {key: _fetch_rows for key in optimization_columns}))
        else:
            chunks = perm.split(batch_size)
            batch_iterator = ((i * batch_size, idx, None, {k: _fetch_rows(tensors, k, idx) for k in optimization_columns})
                              for i, idx in enumerate(chunks))
        for batch_idx, (_, idx, _, b) in enumerate(batch_iterator):
            if mask_mulligan_heuristics and bool((tensors["phase_flag"][idx] == 1).any()):
                mull_rows = b["phase_flag"] == 1
                af = b["act_feats"].clone()
                af[:, :, 5:7].masked_fill_(mull_rows[:, None, None], 0.0)
                b["act_feats"] = af
            idx_dev = idx.to(device, non_blocking=use_amp)
            adv_b = advantages_dev[idx_dev] if use_amp else advantages_dev[idx].to(device)
            # 265.md §3.2.6：稀疏重分析批次在每个 epoch 内均匀循环覆盖全步，缩放保持 1.0，杜绝 4x 脉冲冲击与稀疏缩水
            search_indices = search_batch_list[batch_idx % len(search_batch_list)] if search_batch_list else None
            need_ast_consistency = ast_consistency_coef > 0.0 and batch_idx % 4 == 0


            special = torch.zeros(len(idx), dtype=torch.bool)
            wide = torch.zeros_like(special)
            if has_pages:
                wide = tensors["page_count"][idx] > 1
                special |= wide
            if structured is not None:
                special |= structured[idx]
            is_online_cpu = tensors["is_online"][idx]
            special &= is_online_cpu
            legal_mask = b["legal_mask"]
            free_online_cpu = (action_count_cpu[idx] > 1) if has_action_count else torch.ones(len(idx), dtype=torch.bool)
            ordinary_mask_cpu = (~special) & is_online_cpu & free_online_cpu
            ordinary_rows_cpu = ordinary_mask_cpu.nonzero(as_tuple=True)[0]
            ordinary_rows = ordinary_rows_cpu.to(device, non_blocking=use_amp)
            ordinary_width = MAX_ACTIONS
            if use_amp and len(ordinary_rows_cpu) and max_legal_col_cpu is not None:
                max_col = int(max_legal_col_cpu[idx[ordinary_rows_cpu]].max())
                if max_col > 0:
                    # Retain the highest legal index (masks can contain holes), rounded for CUDA kernels.
                    ordinary_width = 8 * ((max_col - 1) // 8 + 1)
            with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                if actor_stopped:
                    # 262.md P0-3：早停后用 no_grad 跑共享主干与信念网，仅在 detached CriticContext 上更新特权 Critic 与独立价值/辅助头，
                    # 彻底堵死 search_value_loss 与 bel_*/slot_loss 对 blocks/ast_enc 的无约束漂移并节省 ~70% 算力
                    with torch.no_grad():
                        x, _, wdl_probs, deck_post_logits, deck_posterior, slot_logits, _, critic = model.encode_state(
                            *(b[k] for k in STATE_COLUMNS),
                            training_mode=False,
                            apply_id_dropout=False,
                            zero_shot_mask=zero_shot_mask,
                            precomputed_tables=None,
                            output_mode=2,
                            return_context=True,
                            compute_aux=False,
                            detach_heads=True,
                        )
                    wdl_logits = model.wdl_out(F.silu(model.wdl_hid(critic.state_sum.detach())))
                    wdl_probs = F.softmax(wdl_logits.float(), dim=-1).to(wdl_logits.dtype)
                    aux_preds = model.aux_head(critic.state_sum.detach())
                    shared_tables = None
                else:
                    shared_tables = (model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
                                     if (search_indices is not None or need_ast_consistency) else None)
                    x, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits, aux_preds, critic = model.encode_state(
                        *(b[k] for k in STATE_COLUMNS),
                        training_mode=True,
                        apply_id_dropout=False,
                        zero_shot_mask=zero_shot_mask,
                        precomputed_tables=shared_tables,
                        return_context=True,
                        detach_heads=False,
                    )
                online_f = (b["is_online"] & b["outcome_valid"]).float()
                zero_s = wdl_logits.new_zeros((), dtype=torch.float32)
                if actor_stopped:
                    ppo_loss = ent_loss = magnet_loss = zero_s
                    probs = None
                else:
                    pol_logits = _score_ordinary_policy(model, x, b, ordinary_rows, ordinary_width)

                    # 1. 纯在线 PPO 比率、熵与 EMA KL（按 sampling_temperature 与全决策跨页严格对齐）
                    temp = b["sampling_temperature"].clamp_min(1e-4).unsqueeze(-1) if has_temp else 1.0
                    masked_logits = (pol_logits.float() / temp).masked_fill(~legal_mask, -1e9)
                    log_probs = F.log_softmax(masked_logits, dim=-1)
                    probs = F.softmax(masked_logits, dim=-1).masked_fill(~legal_mask, 0.0)
                    safe_chosen = b["chosen_local"].clamp(0, MAX_ACTIONS - 1)
                    new_logp = log_probs.gather(1, safe_chosen.unsqueeze(-1)).squeeze(-1)
                    entropy = -(probs * log_probs.masked_fill(~legal_mask, 0.0)).sum(dim=-1)
                    legal_count = legal_mask.sum(dim=-1)
                    free_steps = (legal_count > 1).float()
                    controlled_entropy = entropy.detach() / legal_count.clamp_min(2).log()

                    if magnet_kl_coef > 0.0 and (ordinary_rows.numel() or special.any()):
                        # 266.md P0-2 / P1-1：复用 L1450 idx_dev（消除 None 覆盖崩溃），并将 1D 命中位图留在 CPU 消除每批 GPU->CPU 同步
                        has_special = bool(special.any())
                        if ema_logp_cache is not None and ordinary_rows_cpu.numel():
                            ord_global_cpu = idx[ordinary_rows_cpu]
                            ord_cached_cpu = ema_logp_cache[1][ord_global_cpu]
                            if ord_cached_cpu.device.type != "cpu":
                                ord_cached_cpu = ord_cached_cpu.cpu()
                            need_ord_mask_cpu = ~ord_cached_cpu
                            all_ord_cached = bool(ord_cached_cpu.all())
                        else:
                            ord_cached_cpu = None
                            need_ord_mask_cpu = None
                            all_ord_cached = False
                        if all_ord_cached and not has_special:
                            ema_x = x.detach()
                            ema_logp = torch.zeros_like(log_probs)
                            ema_logp[ordinary_rows] = ema_logp_cache[0][idx_dev[ordinary_rows]].to(torch.float32)
                        else:
                            with torch.no_grad():
                                if ema_tables is None or (use_amp and batches % 32 == 0):
                                    ema_tables = ema.shadow.ast_enc.compute_card_tables(
                                        training_mode=False, zero_shot_mask=zero_shot_mask)
                                ema_need_mask_cpu = special.clone() if has_special else torch.zeros(len(idx), dtype=torch.bool)
                                uncached_ord_rows_cpu = ordinary_rows_cpu[need_ord_mask_cpu] if (need_ord_mask_cpu is not None) else ordinary_rows_cpu
                                if uncached_ord_rows_cpu.numel():
                                    ema_need_mask_cpu[uncached_ord_rows_cpu] = True
                                all_online = bool(ema_need_mask_cpu.all())
                                if all_online:
                                    ema_inputs = tuple(b[k] for k in STATE_COLUMNS)
                                else:
                                    online_rows = ema_need_mask_cpu.nonzero(as_tuple=True)[0].to(device, non_blocking=use_amp)
                                    ema_inputs = tuple(b[k][online_rows] for k in STATE_COLUMNS)
                                ema_x_online = ema.shadow.encode_state(
                                    *ema_inputs,
                                    training_mode=False,
                                    zero_shot_mask=zero_shot_mask,
                                    precomputed_tables=ema_tables, output_mode=2,
                                )[0]
                                ema_x = ema_x_online if all_online else x.new_zeros(x.shape, dtype=ema_x_online.dtype).index_copy(
                                    0, online_rows, ema_x_online)
                                ema_logp = torch.zeros_like(log_probs)
                                if ema_logp_cache is not None and ord_cached_cpu is not None and bool(ord_cached_cpu.any()):
                                    cached_ord_rows = ordinary_rows_cpu[ord_cached_cpu].to(device, non_blocking=use_amp)
                                    ema_logp[cached_ord_rows] = ema_logp_cache[0][idx_dev[cached_ord_rows]].to(torch.float32)
                                if uncached_ord_rows_cpu.numel():
                                    uncached_ord_rows = uncached_ord_rows_cpu.to(device, non_blocking=use_amp)
                                    ema_logits = _score_ordinary_policy(ema.shadow, ema_x, b, uncached_ord_rows, ordinary_width)
                                    uncached_temp = temp[uncached_ord_rows] if has_temp else temp
                                    uncached_logp = F.log_softmax(
                                        (ema_logits[uncached_ord_rows].float() / uncached_temp).masked_fill(~legal_mask[uncached_ord_rows], -1e9),
                                        dim=-1,
                                    )
                                    ema_logp[uncached_ord_rows] = uncached_logp
                                    if ema_logp_cache is not None:
                                        ema_logp_cache[0][idx_dev[uncached_ord_rows]] = uncached_logp.detach().to(torch.float16)
                                        if ema_logp_cache[1].device.type == "cpu":
                                            ema_logp_cache[1][idx[uncached_ord_rows_cpu]] = True
                                        else:
                                            ema_logp_cache[1][idx_dev[uncached_ord_rows]] = True
                        kl_per_step = (probs * (log_probs - ema_logp).masked_fill(~legal_mask, 0.0)).sum(dim=-1)
                    else:
                        ema_x = x.detach()
                        kl_per_step = torch.zeros(len(idx), dtype=torch.float32, device=device)

                    joint_steps = free_steps.clone()
                    if special.any():
                        action_owner = ordinary_rows
                        action_log_ratio = new_logp[ordinary_rows] - b["old_logp"][ordinary_rows]
                    else:
                        action_owner = torch.arange(len(idx), device=device)
                        action_log_ratio = new_logp - b["old_logp"]
                    action_mask = torch.ones_like(action_log_ratio)
                    clip_bound = torch.full_like(action_log_ratio, clip_eps)

                    has_prefix_columns = all(key in b for key in ("min_selections", "max_selections", "prefix_conditioned"))
                    single_rows = (special & ~wide).nonzero(as_tuple=True)[0] if has_prefix_columns else torch.empty(0, dtype=torch.long)
                    if single_rows.numel():
                        # 263.md 6.1：直接在 GPU 上对已预取的 b["selection_order"] 做 nonzero，消除 CPU 索引与 3 次小张量 H2D
                        single_rows_dev = single_rows.to(device, non_blocking=use_amp)
                        row_ids, positions = b["selection_order"][single_rows_dev].nonzero(as_tuple=True)
                        owners = single_rows_dev[row_ids]
                        actions, support = single_page_prefix_actions(b, owners, positions)
                        logits = model.score_actions(x[owners], *actions)[0]
                        with torch.no_grad():
                            reference = (ema.shadow.score_actions(ema_x[owners], *actions)[0]
                                         if magnet_kl_coef > 0.0 else logits.detach())
                        temperature = temp[owners] if has_temp else 1.0
                        logp = F.log_softmax((logits.float() / temperature).masked_fill(~support, -1e9), dim=-1)
                        ref_logp = F.log_softmax((reference.float() / temperature).masked_fill(~support, -1e9), dim=-1)
                        selected = logp.gather(1, positions[:, None]).squeeze(1)
                        prob = logp.exp().masked_fill(~support, 0.0)
                        n_legal = support.sum(dim=-1)
                        free = n_legal > 1
                        counts = new_logp.new_zeros(len(single_rows)).index_add(0, row_ids, free.float())
                        divisor = counts.clamp_min(1)
                        sub_entropy = -(prob * logp.masked_fill(~support, 0.0)).sum(dim=-1) * free
                        sub_kl = (prob * (logp - ref_logp).masked_fill(~support, 0.0)).sum(dim=-1) * free
                        entropy = entropy.index_copy(0, single_rows_dev, torch.zeros_like(counts).index_add(0, row_ids, sub_entropy) / divisor)
                        controlled = torch.zeros_like(counts).index_add(0, row_ids, sub_entropy.detach() / n_legal.clamp_min(2).log())
                        controlled_entropy = controlled_entropy.index_copy(0, single_rows_dev, controlled / divisor)
                        kl_per_step = kl_per_step.index_copy(0, single_rows_dev, torch.zeros_like(counts).index_add(0, row_ids, sub_kl) / divisor)
                        free_steps = free_steps.index_copy(0, single_rows_dev, (counts > 0).float())

                        old_steps = (b["old_action_logp"][owners, positions] if "old_action_logp" in b
                                     else torch.full_like(selected, torch.nan))
                        finite = old_steps.isfinite()
                        exact = torch.zeros_like(counts).index_add(0, row_ids, (~finite).float()) == 0
                        joint_steps = joint_steps.index_copy(0, single_rows_dev, torch.where(exact, counts, (counts > 0).float()))
                        joint_logp = torch.zeros_like(counts).index_add(0, row_ids, selected)
                        step_ratio = selected - torch.where(finite, old_steps, 0.0)
                        joint_ratio = joint_logp - b["old_logp"][single_rows_dev]
                        action_log_ratio = torch.cat((action_log_ratio, step_ratio, joint_ratio))
                        action_owner = torch.cat((action_owner, owners, single_rows_dev))
                        action_mask = torch.cat((action_mask, free & exact[row_ids], ~exact))
                        clip_bound = torch.cat((clip_bound, torch.full_like(step_ratio, clip_eps), divisor.sqrt() * clip_eps))

                    fallback_rows = (special & wide if has_prefix_columns else special).nonzero(as_tuple=True)[0]
                    if fallback_rows.numel():
                        policy_logs = []
                        policy_owners = []
                        policy_bounds = []
                        entropy_list = list(entropy.unbind(0))
                        controlled_list = list(controlled_entropy.unbind(0))
                        kl_list = list(kl_per_step.unbind(0))
                        replay = []
                        for local in fallback_rows.tolist():
                            row = int(idx[local])
                            key = (int(tensors["file_idx"][row]), int(tensors["decision_id"][row])) if has_pages else None
                            group = multi_groups.get(key, [row])
                            sub = torch.tensor(group, dtype=torch.long)
                            pages = {k: _fetch_rows(tensors, k, sub) for k in ACTION_COLUMNS}
                            phase = int(tensors["phase_flag"][row])
                            if mask_mulligan_heuristics and phase == 1:
                                pages["act_feats"][:, :, 5:7] = 0.0
                            order = tensors["selection_order"][sub].flatten() if structured is not None and structured[row] else None
                            chosen = group.index(row) * MAX_ACTIONS + int(tensors["chosen_local"][row])
                            support, selected = decision_action_support(
                                pages["legal_mask"].flatten(), pages["act_kinds"].flatten(), order, phase,
                                int(tensors["min_selections"][row]) if order is not None else 0, torch.tensor(chosen))
                            prefix = order is not None and "prefix_conditioned" in tensors and tensors["prefix_conditioned"][row]
                            if prefix:
                                actions = prefix_action_tensors(pages, order, selected, phase, int(tensors["max_selections"][row]))
                            else:
                                actions = paged_actions(pages)
                            old_steps = tensors["old_action_logp"][sub].flatten()[selected] if order is not None and "old_action_logp" in tensors else None
                            exact = old_steps is not None and bool(old_steps.isfinite().all())
                            t_value = float(tensors["sampling_temperature"][row].clamp_min(1e-4)) if has_temp else 1.0
                            replay.append((local, actions, support, selected, t_value, old_steps if exact else None))
                        width = max(actions[-1].shape[1] for _, actions, *_ in replay)
                        action_batch = tuple(
                            torch.cat([
                                F.pad(actions[col], (0, 0, 0, width - actions[col].shape[1]) if col == 3
                                      else (0, width - actions[col].shape[1]))
                                for _, actions, *_ in replay
                            ]).to(device, non_blocking=use_amp)
                            for col in range(len(ACTION_COLUMNS)))
                        state_rows = torch.tensor([local for local, actions, *_ in replay for _ in range(actions[-1].shape[0])],
                                                  device=device, dtype=torch.long)
                        special_logits = model.score_actions(x[state_rows], *action_batch)[0]
                        with torch.no_grad():
                            special_ref = (ema.shadow.score_actions(ema_x[state_rows], *action_batch)[0]
                                           if magnet_kl_coef > 0.0 else special_logits.detach())
                        offset = 0
                        for local, actions, support, selected, t_value, old_steps in replay:
                            count = actions[-1].shape[0]
                            size = actions[-1].shape[1]
                            logits = special_logits[offset:offset + count, :size]
                            reference = special_ref[offset:offset + count, :size]
                            offset += count
                            valid_choices = support.sum(dim=-1) > 1
                            free_steps[local] = float(valid_choices.any())
                            support = support.to(device, non_blocking=use_amp)
                            selected = selected.to(device, non_blocking=use_amp)
                            if old_steps is not None and valid_choices.any():
                                # Forced substeps carry probability one and do not dilute the actor update.
                                step = selected_decision_logp(logits, support, selected, t_value)
                                step = step - old_steps.to(device, non_blocking=use_amp)
                                free = valid_choices.nonzero(as_tuple=True)[0].to(device)
                                policy_logs.append(step[free])
                                n_free = int(free.numel())
                                policy_owners.extend([local] * n_free)
                                policy_bounds.extend([1.0] * n_free)
                                joint_steps[local] = n_free
                            elif valid_choices.any():
                                # Legacy trajectories store only the joint probability.
                                step = selected_decision_logp(logits, support, selected, t_value).sum() - b["old_logp"][local]
                                policy_logs.append(step.reshape(1))
                                policy_owners.append(local)
                                policy_bounds.append(math.sqrt(int(valid_choices.sum())))
                                joint_steps[local] = 1.0
                            else:
                                joint_steps[local] = 0.0
                            _, entropy_list[local], kl_list[local], controlled_list[local] = decision_policy_stats(
                                logits, reference, support, selected, t_value, return_entropy_control=True)
                        if policy_logs:
                            action_log_ratio = torch.cat([action_log_ratio, *policy_logs])
                            action_owner = torch.cat((action_owner, torch.tensor(policy_owners, device=device, dtype=torch.long)))
                            clip_bound = torch.cat((clip_bound, torch.tensor(policy_bounds, device=device) * clip_eps))
                            action_mask = torch.cat((action_mask, action_mask.new_ones(len(policy_owners))))
                        entropy = torch.stack(entropy_list)
                        controlled_entropy = torch.stack(controlled_list).detach()
                        kl_per_step = torch.stack(kl_list)
                    active_pol_f = online_f * (joint_steps > 0).float()
                    pol_is_b = pol_is_weight_dev[idx_dev] if use_amp else pol_is_weight_dev[idx].to(device)
                    # 236.md 3.2 修复：使用冻结 old_v 计算基础可学习权重，并对低血量/斩杀线/高优势跳变/换牌抉择步强制保底 >= 1.0，杜绝 6.7x 衰减关键斩杀步
                    if use_learnability_weight:
                        raw_learn = (4.0 * b["old_v"].float().clamp(0.01, 0.99) * (1.0 - b["old_v"].float().clamp(0.01, 0.99))).clamp_min(0.15)
                        online_mean = (raw_learn * online_f).sum() / online_f.sum().clamp_min(1.0)
                        w_learn = raw_learn / online_mean.clamp_min(1e-6)
                        own_hp = b["entity_feats"][:, 0, 3]
                        foe_hp = b["entity_feats"][:, 0, 4]
                        lethal_near = b["entity_feats"][:, 0, 38] >= 0.8
                        critical_mask = (own_hp <= 0.4) | (foe_hp <= 0.4) | lethal_near | (b["phase_flag"] != 0)
                        w_learn = torch.where(critical_mask, w_learn.clamp_min(1.0), w_learn)
                    else:
                        w_learn = torch.ones_like(online_f)
                    row_weight = active_pol_f * w_learn * pol_is_b
                    # Unified 1x-per-decision weighting across PPO/SPO, entropy, and magnet KL (excluding forced 1-action steps).
                    action_weight = row_weight[action_owner] * action_mask / joint_steps[action_owner].clamp_min(1.0)
                    step_w = row_weight
                    step_denom = action_weight.sum().clamp_min(1.0)
                    ent_denom = step_w.sum().clamp_min(1.0)
                    mag_denom = active_pol_f.sum().clamp_min(1.0)

                    # 262.md P0-6：严守 259 log_ratio 截断 ±1.5 (r∈[0.22, 4.48]) 防爆，但 dual_clip 仅用于 PPO，
                    # 避免 SPO 在 r=1.767 提前归零负优势拉回梯度
                    ratio_clamp = 1.5 if policy_objective == "spo" else 10.0
                    step_log_ratio = action_log_ratio.clamp(-ratio_clamp, ratio_clamp)
                    ratio = step_log_ratio.exp()
                    action_adv = adv_b[action_owner]
                    # 264.md §3.1.2：无分支加权去中心化，消除每批 GPU->CPU 同步
                    aw_sum = action_weight.sum()
                    w_mean = (action_adv * action_weight).sum() / aw_sum.clamp_min(1.0)
                    action_adv = torch.where(aw_sum > 1.0, action_adv - w_mean, action_adv)
                    surr1 = ratio * action_adv
                    surr2 = ratio.clamp(1.0 - clip_bound, 1.0 + clip_bound) * action_adv
                    dual_active = torch.zeros_like(action_adv, dtype=torch.bool)
                    if policy_objective == "spo":
                        deviation = (ratio - 1.0).abs()
                        quadratic = deviation.minimum(2.0 * clip_bound)
                        penalty = quadratic.square() / (2.0 * clip_bound) + 2.0 * (deviation - quadratic)
                        surrogate = surr1 - action_adv.abs() * penalty
                    else:
                        surrogate = torch.minimum(surr1, surr2)
                    if dual_clip is not None and policy_objective != "spo":
                        dual_bound = dual_clip * action_adv
                        dual_active = (action_adv < 0) & (surrogate < dual_bound)
                        surrogate = torch.where(action_adv < 0, torch.maximum(surrogate, dual_bound), surrogate)
                    ppo_loss = -(surrogate * action_weight).sum() / step_denom
                    ent_temp = temp.squeeze(-1) if has_temp else 1.0
                    ent_loss = -(entropy * ent_temp * step_w).sum() / ent_denom
                    temp_sq = (temp.squeeze(-1).square() if has_temp else 1.0)
                    # 263.md 4.2：magnet_loss 与 ppo_loss 对齐使用 step_w，消除一边倒局面 6.7x 磁体过拉
                    magnet_loss = (kl_per_step * temp_sq * step_w).sum() / ent_denom

                # GAE is an actor target. WDL heads learn observed terminal WDL or frozen EMA TD(lambda) distributions.
                out_denom = online_f.sum().clamp_min(1.0)
                wdl_lbl = b["wdl_label"].clamp(0, 2)
                if public_wdl_targets_dev is not None:
                    pub_tgt = (public_wdl_targets_dev[idx_dev] if use_amp else public_wdl_targets_dev[idx].to(device)).float()
                    wdl_ce = -(pub_tgt * F.log_softmax(wdl_logits.float(), dim=-1)).sum(dim=-1)
                else:
                    wdl_ce = smoothed_wdl_cross_entropy(wdl_logits, wdl_lbl)
                wdl_loss = (wdl_ce * online_f).sum() / out_denom

                priv_wdl_logits = model.compute_privileged_wdl(
                    b["true_opp_hid_bag"], b.get("true_slot_cards"), detach_public=bool(private_params), context=critic)
                if priv_wdl_targets_dev is not None:
                    priv_tgt = (priv_wdl_targets_dev[idx_dev] if use_amp else priv_wdl_targets_dev[idx].to(device)).float()
                    priv_ce = -(priv_tgt * F.log_softmax(priv_wdl_logits.float(), dim=-1)).sum(dim=-1)
                else:
                    priv_ce = smoothed_wdl_cross_entropy(priv_wdl_logits, wdl_lbl)
                priv_loss = (priv_ce * online_f).sum() / out_denom

                # 4. KataGo 4 维 + HL-Gauss 分布辅助损失（V5 修复：严格按 online_f 隔离离策略对手局）
                valid_out = b["outcome_valid"].float()
                aux_raw = F.smooth_l1_loss(aux_preds.float(), b["aux_targets"], reduction="none")
                if has_aux_valid:
                    aux_v = b["aux_valid_mask"].float() * online_f.unsqueeze(-1)
                else:
                    aux_v = online_f.unsqueeze(-1).expand_as(aux_raw)
                aux_denom = aux_v.sum().clamp_min(1.0)
                aux_loss = (aux_raw * aux_v).sum() / aux_denom

                margin_logits, rem_logits = model.compute_hl_gauss_logits(critic)
                life_margin_tgt = hl_gauss_targets(b["aux_targets"][:, 1] + b["aux_targets"][:, 2], -3.0, 3.0, 15)
                rem_turns_tgt = hl_gauss_targets(b["aux_targets"][:, 3], 0.0, 1.5, 15)
                margin_ce = -(life_margin_tgt * F.log_softmax(margin_logits.float(), dim=-1)).sum(dim=-1)
                rem_ce = -(rem_turns_tgt * F.log_softmax(rem_logits.float(), dim=-1)).sum(dim=-1)
                if has_aux_valid:
                    margin_w = (b["aux_valid_mask"][:, 1] & b["aux_valid_mask"][:, 2]).float() * online_f
                    rem_w = b["aux_valid_mask"][:, 3].float() * online_f
                else:
                    margin_w = online_f
                    rem_w = online_f
                hl_margin_loss = (margin_ce * margin_w).sum() / margin_w.sum().clamp_min(1.0)
                hl_rem_loss = (rem_ce * rem_w).sum() / rem_w.sum().clamp_min(1.0)
                hl_loss = hl_margin_loss + hl_rem_loss

                if actor_stopped:
                    bel_loss = count_loss = slot_loss = id_reg_loss = ast_loss = zero_s
                    search_kl = search_value_loss = zero_s
                    search_step_scale = 1.0
                else:
                    bel_valid = model.belief_candidates(b["opp_clan_idx"], b["obs_opp_bag"], zero_shot_mask) & b["outcome_valid"].bool().unsqueeze(-1)
                    bel_loss = model.belief_deck_loss(
                        deck_post_logits, b["true_opp_hid_bag"], b["obs_opp_bag"], bel_valid)
                    actual_count = (b["true_opp_hid_bag"] * bel_valid).sum(dim=1)
                    predicted_count = (deck_posterior.float() * bel_valid).sum(dim=1)
                    count_raw = F.smooth_l1_loss(predicted_count / 40., actual_count / 40., reduction="none")
                    count_loss = (count_raw * valid_out).sum() / valid_out.sum().clamp_min(1.0)
                    slot_loss = (model.belief_slot_loss(slot_logits, b.get("true_slot_cards"), bel_valid)
                                 if slot_belief_coef > 0. else bel_loss.new_zeros(()))

                    # 轻量 id_residual L2 正则（仅对批内活跃已知卡施加，避免每步侵蚀低频卡残差）
                    if id_residual_l2_coef > 0.0:
                        vis_ids = b["card_indices"]
                        visited = torch.zeros(model.num_cards, dtype=torch.float32, device=device)
                        visited.scatter_add_(0, vis_ids.clamp_min(0).flatten(),
                                             ((vis_ids >= 0) & ~b["pad_mask"]).flatten().float())
                        active = visited > 0
                        id_reg_loss = (model.ast_enc.id_residual.float().square().sum(dim=-1) * active).sum()
                        id_reg_loss = id_reg_loss / active.sum().clamp_min(1)
                    else:
                        id_reg_loss = bel_loss.new_zeros(())
                    ast_loss = bel_loss.new_zeros(())
                    if need_ast_consistency:
                        ordinary = ordinary_rows
                        if ordinary.numel():
                            ast_only = shared_tables[0]
                            ast_tables = ast_only, model.ast_enc.full_norm(ast_only)
                            ast_x = model.encode_state(*(b[k][ordinary] for k in STATE_COLUMNS),
                                                       zero_shot_mask=zero_shot_mask, precomputed_tables=ast_tables, output_mode=2)[0]
                            ast_logits, _ = model.score_actions(ast_x, *(b[k][ordinary, :ordinary_width] for k in ACTION_COLUMNS))
                            ast_temp = temp[ordinary] if has_temp else temp
                            ast_legal = legal_mask[ordinary, :ordinary_width]
                            ast_logp = F.log_softmax(
                                (ast_logits.float() / ast_temp).masked_fill(~ast_legal, -1e9), dim=-1)
                            divergence = F.kl_div(ast_logp, probs[ordinary, :ordinary_width].detach(), reduction="none").sum(dim=-1, keepdim=True)
                            ast_loss = (divergence * ast_temp ** 2).mean()

                    search_kl = search_value_loss = bel_loss.new_zeros(())
                    search_step_scale = reanalysis_step_scale
                    if search_indices is not None:
                        search_kl, search_value_loss = search_advice.losses(
                            model, search_indices, device, zero_shot_mask, shared_tables,
                            mask_mulligan_heuristics=mask_mulligan_heuristics)
                actor_scale = 0.0 if actor_stopped else 1.0
                loss = (
                    actor_scale * (ppo_loss + entropy_scale * ent_loss + magnet_kl_coef * magnet_loss
                                   + ast_consistency_coef * ast_loss + search_policy_coef * search_step_scale * search_kl)
                    + public_critic_coef * wdl_loss
                    + priv_critic_coef * priv_loss
                    + aux_coef * (aux_loss + 0.5 * hl_loss)
                    + belief_coef * bel_loss
                    + slot_belief_coef * slot_loss
                    + belief_count_coef * count_loss
                    + id_residual_l2_coef * id_reg_loss
                    + search_value_coef * search_step_scale * search_value_loss
                )

                with torch.no_grad():
                    online_denom = online_f.sum().clamp_min(1.0)
                    if actor_stopped:
                        approx_kl_b = clip_upper_b = clip_lower_b = clip_frac_b = dual_clip_b = zero_s
                        phase_gn_main = phase_gn_mull = phase_gn_choice = zero_s
                        raw_entropy_b = entropy_weight = observed_entropy = zero_s
                    else:
                        log_ratio = action_log_ratio.detach().clamp(-10.0, 10.0)
                        kl_b = (log_ratio.expm1() - log_ratio).clamp_min(0.0)
                        active_actions = active_pol_f[action_owner] * action_mask / joint_steps[action_owner].clamp_min(1.0)
                        action_denom = active_actions.sum().clamp_min(1.0)
                        approx_kl_b = (kl_b * active_actions).sum() / action_denom
                        clip_upper_b = ((ratio > 1.0 + clip_bound).float() * active_actions).sum() / action_denom
                        clip_lower_b = ((ratio < 1.0 - clip_bound).float() * active_actions).sum() / action_denom
                        clip_frac_b = clip_upper_b + clip_lower_b
                        dual_clip_b = (dual_active.float() * active_actions).sum() / action_denom
                        unclipped = (surr1 <= surr2) & (~dual_active)
                        if policy_objective == "spo":
                            slope = action_adv - action_adv.abs() * ((ratio - 1.0) / clip_bound).clamp(-2.0, 2.0)
                            slope = slope.masked_fill(action_log_ratio.abs() > ratio_clamp, 0.0)
                        else:
                            slope = torch.where(unclipped, action_adv, 0.0)
                        d_ppo_d_logp = ratio * slope * action_weight / step_denom
                        phase_b = b["phase_flag"][action_owner]
                        phase_gn_main = (d_ppo_d_logp * (phase_b == 0)).norm()
                        phase_gn_mull = (d_ppo_d_logp * (phase_b == 1)).norm()
                        phase_gn_choice = (d_ppo_d_logp * (phase_b == 2)).norm()
                        raw_entropy_b = (entropy.detach() * online_f).sum() / mag_denom
                        entropy_weight = (step_w * free_steps).sum()
                        observed_entropy = (controlled_entropy * step_w).sum() / entropy_weight.clamp_min(1e-9)
                    pred_v = wdl_probs.float()[:, 2] + 0.5 * wdl_probs.float()[:, 1]
                    y_true = b["terminal_reward"].float()
                    residual = y_true - pred_v
                    var_y = ((y_true - (y_true * online_f).sum() / online_denom).square() * online_f).sum() / online_denom
                    var_residual = ((residual - (residual * online_f).sum() / online_denom).square() * online_f).sum() / online_denom
                    ev_b = torch.where(var_y > 1e-6, (1 - var_residual / var_y.clamp_min(1e-6)).clamp(-1, 1), 0.0)

            schedule_scale = 1.0
            if lr_warmup_fraction > 0.0:
                planned = int(total_planned_steps) if total_planned_steps is not None else math.ceil(n / batch_size)
                global_step = int(step_offset) + batches
                warmup = max(1, math.ceil(planned * lr_warmup_fraction))
                if global_step < warmup:
                    schedule_scale = 0.2 + 0.8 * global_step / warmup
                else:
                    progress = min(1.0, (global_step - warmup) / max(1, planned - warmup - 1))
                    schedule_scale = 0.2 + 0.4 * (1.0 + math.cos(math.pi * progress))
            for group, base_lr in base_lrs:
                # 261.md 3.1 修复：actor_stopped 时绝不将共享主干 LR 弹回 1.0；特权 Critic 保持 1.0，共享主干维持 kl_lr_scale 且头部已 detach_heads
                scale = 1.0 if id(group) in private_group_ids else kl_lr_scale
                group["lr"] = base_lr * schedule_scale * scale
            optimizer.zero_grad()
            updated = True
            if use_scaler:
                scaler.scale(loss).backward()
                for part in optimizer.parts:
                    scaler.unscale_(part)
            else:
                loss.backward()
            if zs_dev is not None and model.ast_enc.id_residual.grad is not None:
                model.ast_enc.id_residual.grad[zs_dev] = 0.0
            norms = [torch.nn.utils.clip_grad_norm_(params, limit, error_if_nonfinite=not use_amp).to(device)
                     for params, limit in ((adam_params, 1.0), (muon_params, 10.0), (private_params, 1.0)) if params]
            # 249.md 2.1/2.2 修复：每步做单次融合标量同步，杜绝 BF16 下 75% 批次漏检 NaN/Inf 毒化权重、
            # 杜绝过时 ema_kl_val 双重触发 KL-LR 刹车，以及避免自适应熵控变慢 4x。
            cur_kl, entropy_reading, entropy_sample_weight, loss_value, *grad_values = torch.stack(
                (approx_kl_b, observed_entropy, entropy_weight, loss.detach(), *norms)).tolist()
            updated = all(math.isfinite(value) for value in (cur_kl, loss_value, *grad_values))
            if not updated and not use_amp:
                raise RuntimeError("Non-finite PPO loss, KL or gradient norm")
            if updated and not actor_stopped:
                ema_kl_val = cur_kl if ema_kl_val is None else (0.7 * ema_kl_val + 0.3 * cur_kl)
                # 268.md P1-3：极小尾批单步 KL 尖峰仅参与 ema_kl_val，不直接一票否决后续整轮 Actor 更新
                min_spike_rows = max(1, batch_size // 4)
                if target_kl is not None and target_kl > 0.0 and (
                    (batches >= 3 and ema_kl_val > target_kl)
                    or (len(idx) >= min_spike_rows and cur_kl > 2.5 * target_kl)
                ):
                    totals["early_stopped"] = cur_kl
                    totals["skipped_updates"] += 1
                    batches += 1
                    kl_lr_scale = max(0.25, kl_lr_scale * 0.85)
                    actor_stopped = True
                    # V5 修复：冻结 actor_scale=0.0，继续完成剩余批次的 Critic 更新而非 break 丢弃整轮价值学习！
                    if use_scaler:
                        scaler.update()
                    continue
            if updated:
                for part in optimizer.parts:
                    scaler.step(part) if use_scaler else part.step()
            if use_scaler:
                scaler.update()
            if zs_dev is not None:
                with torch.no_grad():
                    model.ast_enc.id_residual.data[zs_dev] = 0.0
            if updated and not actor_stopped:
                ema.update(model)
                if not use_amp:
                    ema_tables = None
            elif not updated:
                totals["skipped_updates"] += 1
                batches += 1
                continue

            metrics = {"loss": loss, "ppo": ppo_loss, "entropy": raw_entropy_b, "magnet_kl": magnet_loss,
                       "wdl": wdl_loss, "priv_wdl": priv_loss, "aux": aux_loss, "hl_gauss": hl_loss,
                       "belief": bel_loss, "belief_slots": slot_loss, "belief_count": count_loss,
                       "ast_consistency": ast_loss, "approx_kl": approx_kl_b, "clip_frac": clip_frac_b,
                       "clip_frac_upper": clip_upper_b, "clip_frac_lower": clip_lower_b,
                       "dual_clip_frac": dual_clip_b,
                       "phase_grad_main": phase_gn_main, "phase_grad_mulligan": phase_gn_mull,
                       "phase_grad_choice": phase_gn_choice, "explained_variance": ev_b}
            if search_indices is not None and not actor_stopped:
                metrics.update(search_kl=search_kl, search_value_loss=search_value_loss)
                totals["search_roots"] += len(search_indices)
                totals["search_batches"] += 1
            if updated and not actor_stopped:
                totals["actor_batches"] = totals.get("actor_batches", 0) + 1
            if updated and not actor_stopped and need_ast_consistency and ordinary_rows.numel():
                totals["ast_batches"] = totals.get("ast_batches", 0) + 1
            for name, value in metrics.items():
                if name not in metric_totals:
                    metric_totals[name] = torch.zeros((), device=device, dtype=torch.float64)
                metric_totals[name].add_(value.detach())
            if updated and not actor_stopped and target_entropy is not None and entropy_reading is not None and entropy_sample_weight > 0:
                entropy_scale = min(0.1, max(1e-5, entropy_scale * math.exp(0.1 * (target_entropy - entropy_reading))))
            batches += 1

            # 236.md 6.2 + 260 修复：双向自适应 KL-LR 调控仅在 actor 活跃时运行，严禁 actor_stopped 冻结 ema_kl_val 后连环刹车把 LR 砸死到 0.01
            if not actor_stopped:
                if brake_cooldown > 0:
                    brake_cooldown -= 1
                if kl_lr_target is not None and kl_lr_target > 0.0 and brake_cooldown == 0 and ema_kl_val is not None:
                    if ema_kl_val > float(kl_lr_target):
                        kl_lr_scale = max(0.25, kl_lr_scale * 0.7)
                        totals["lr_braked"] = totals.get("lr_braked", 0.0) + 1.0
                        brake_cooldown = 3
                    elif ema_kl_val < 0.35 * float(kl_lr_target) and (initial_kl is not None or batches >= 3):
                        kl_lr_scale = min(1.0, kl_lr_scale * 1.12)
                        brake_cooldown = 3

    for group, base_lr in base_lrs:
        group["lr"] = base_lr
    if metric_totals:
        totals.update(zip(metric_totals, torch.stack(tuple(metric_totals.values())).tolist()))
    search_batch_cnt = max(1, int(totals.get("search_batches", 0)))
    ast_batch_cnt = max(1, int(totals.get("ast_batches", 0)))
    actor_batch_cnt = max(1, int(totals.get("actor_batches", 0)))
    actor_metric_keys = {
        "ppo", "entropy", "magnet_kl", "approx_kl",
        "clip_frac", "clip_frac_upper", "clip_frac_lower", "dual_clip_frac",
        "phase_grad_main", "phase_grad_mulligan", "phase_grad_choice",
        "belief", "belief_slots", "belief_count",
    }
    out_stats = {}
    for k, v in totals.items():
        if k in ("early_stopped", "lr_braked", "search_batches", "ast_batches", "actor_batches"):
            continue
        elif k in ("search_kl", "search_value_loss"):
            out_stats[k] = v / search_batch_cnt
        elif k == "ast_consistency":
            out_stats[k] = v / ast_batch_cnt
        elif k in actor_metric_keys:
            out_stats[k] = v / actor_batch_cnt
        else:
            out_stats[k] = v / max(1, batches - int(totals.get("skipped_updates", 0)))
    for name in ("loss", "ppo", "wdl", "priv_wdl", "magnet_kl", "approx_kl", "clip_frac", "explained_variance"):
        out_stats.setdefault(name, 0.0)
    out_stats["recent_kl"] = ema_kl_val if ema_kl_val is not None else 0.0
    out_stats["kl_lr_scale"] = kl_lr_scale
    out_stats["entropy_coef"] = entropy_scale
    out_stats["early_stopped"] = "early_stopped" in totals
    out_stats["stop_batch_kl"] = totals.get("early_stopped")
    out_stats["lr_braked"] = int(totals.get("lr_braked", 0.0))
    out_stats["skipped_updates"] = int(totals.get("skipped_updates", 0.0))
    out_stats["optimizer_batches"] = batches - out_stats["skipped_updates"]
    out_stats["search_roots"] = int(totals.get("search_roots", 0))
    return out_stats


def split_validation_rollouts(tensors, fraction, seed):
    if not 0. <= fraction < 1.:
        raise ValueError("validationFraction must be in [0,1)")
    if not fraction:
        return tensors, None
    lineage = tensors["lineage_id"]
    candidates = torch.unique(lineage[tensors["is_online"]])
    if len(candidates) < 2:
        raise ValueError("Held-out PPO diagnostics require two complete rollout groups")
    generator = torch.Generator().manual_seed(seed)
    count = max(1, min(len(candidates) - 1, round(len(candidates) * fraction)))
    chosen = candidates[torch.randperm(len(candidates), generator=generator)[:count]]
    validation = torch.isin(lineage, chosen)
    view = tensors if isinstance(tensors, OnlineColumnarView) else OnlineColumnarView(tensors)
    return view.select(~validation), view.select(validation)


def compute_ema_td_lambda_wdl(
    ema_model: ReshadowOmegaModel,
    tensors,
    device: torch.device,
    td_lambda: float = 0.8,
    batch_size: int = 64,
    zero_shot_mask: Optional[torch.Tensor] = None,
    intra_turn_lambda: float = 1.0,
    precomputed_values: Optional[Tuple[torch.Tensor, torch.Tensor]] = None,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """Generate frozen EMA 3-class TD(lambda) targets for public and privileged WDL heads.

    Bootstraps strictly within the same (file, run, lineage, episode, player) trajectory ordered
    by step_index with turn-boundary awareness (intra_turn_lambda=1.0 within the same turn),
    while keeping the terminal step pinned to the true observed WDL one-hot label.
    """
    n = int(len(tensors["wdl_label"]))
    valid = tensors["outcome_valid"].bool()
    if "is_online" in tensors:
        valid = valid & tensors["is_online"].bool()
    online_rows = valid.nonzero(as_tuple=True)[0]
    use_precomputed = (
        precomputed_values is not None
        and precomputed_values[0] is not None
        and precomputed_values[1] is not None
        and len(precomputed_values[0]) == n
        and len(precomputed_values[1]) == n
        and (online_rows.numel() == 0 or (
            bool(precomputed_values[0][online_rows].isfinite().all())
            and bool(precomputed_values[1][online_rows].isfinite().all())
        ))
    )
    if use_precomputed:
        pub_probs = precomputed_values[0].float().cpu()
        priv_probs = precomputed_values[1].float().cpu()
    else:
        pub_probs = torch.zeros((n, 3), dtype=torch.float32)
        priv_probs = torch.zeros((n, 3), dtype=torch.float32)
        ema_model.eval()
        use_amp_td = device.type == "cuda"
        amp_dtype_td = cuda_amp_dtype(device) if use_amp_td else torch.float16
        with torch.no_grad(), torch.amp.autocast(device_type=device.type, dtype=amp_dtype_td, enabled=use_amp_td):
            cached_tables = ema_model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
            for idx in online_rows.split(batch_size):
                if not idx.numel():
                    break
                state_args = [_fetch_rows(tensors, k, idx).to(device) for k in STATE_COLUMNS]
                hid_bag = _fetch_rows(tensors, "true_opp_hid_bag", idx).to(device)
                slots = _fetch_rows(tensors, "true_slot_cards", idx).to(device) if "true_slot_cards" in tensors else None
                _, _, wdl_p, *_, critic = ema_model.encode_state(
                    *state_args, training_mode=False, apply_id_dropout=False,
                    zero_shot_mask=zero_shot_mask, precomputed_tables=cached_tables,
                    output_mode=2, return_context=True,
                )
                priv_logits = ema_model.compute_privileged_wdl(hid_bag, slots, context=critic)
                pub_probs[idx] = wdl_p.float().cpu()
                priv_probs[idx] = F.softmax(priv_logits.float(), dim=-1).cpu()

    wdl_lbl = tensors["wdl_label"].clamp(0, 2).long().cpu()
    one_hot = F.one_hot(wdl_lbl, num_classes=3).float()
    # 267.md P1-4：对齐 smoothed_wdl_cross_entropy 的 2% 对称终局标签平滑，防止 ema_td 终局/强制步过拟合尖峰
    opp_oh = F.one_hot(2 - wdl_lbl, num_classes=3).float()
    draw_sym = torch.tensor([0.5, 0.0, 0.5], dtype=torch.float32).expand_as(one_hot)
    smooth_other = torch.where((wdl_lbl == 1).unsqueeze(-1), draw_sym, opp_oh)
    smoothed_term = 0.98 * one_hot + 0.02 * smooth_other
    pub_targets = smoothed_term.clone()
    priv_targets = smoothed_term.clone()

    file_idx = tensors["file_idx"].tolist() if "file_idx" in tensors else [0] * n
    run_id = tensors["run_id"].tolist() if "run_id" in tensors else [0] * n
    lineage_id = tensors["lineage_id"].tolist() if "lineage_id" in tensors else [0] * n
    episode_id = tensors["episode_id"].tolist()
    player = tensors["player"].tolist()
    turns_list = tensors["turn"].tolist() if "turn" in tensors else None
    step_idx = tensors["step_index"].tolist() if "step_index" in tensors else list(range(n))
    page_idx = tensors["page_index"].tolist() if "page_index" in tensors else [0] * n
    def trajectory(row):
        return (file_idx[row], run_id[row], lineage_id[row], episode_id[row], player[row])

    # 265.md §3.2.5 + 267.md P1-4：跳过强制单动作步的 (1-lambda) 衰减，并在递推后令其继承同局下一自由步的软目标
    free_step_mask = (
        (tensors["action_count"] > 1) | ((tensors["page_count"] > 1) if "page_count" in tensors else False)
        if "action_count" in tensors else torch.ones(n, dtype=torch.bool)
    )
    groups: Dict[Tuple[int, int, int, int, int], List[Tuple[int, int, int]]] = defaultdict(list)
    forced_groups: Dict[Tuple[int, int, int, int, int], List[Tuple[int, int]]] = defaultdict(list)
    for row in online_rows.tolist():
        traj = trajectory(row)
        if bool(free_step_mask[row]):
            groups[traj].append((step_idx[row], page_idx[row], row))
        else:
            forced_groups[traj].append((step_idx[row], row))

    lam_cross = float(np.clip(td_lambda, 0.0, 1.0))
    lam_intra = float(np.clip(intra_turn_lambda, 0.0, 1.0))
    for traj, entries in groups.items():
        entries.sort(key=lambda item: (item[0], item[1], item[2]))
        step_groups: List[List[int]] = []
        free_steps: List[int] = []
        last_step = None
        for s_idx, _, r_idx in entries:
            if s_idx != last_step:
                step_groups.append([r_idx])
                free_steps.append(s_idx)
                last_step = s_idx
            else:
                step_groups[-1].append(r_idx)
        g_pub = smoothed_term[step_groups[-1][0]].clone()
        g_priv = smoothed_term[step_groups[-1][0]].clone()
        for r_idx in step_groups[-1]:
            pub_targets[r_idx] = g_pub
            priv_targets[r_idx] = g_priv
        for t_pos in range(len(step_groups) - 2, -1, -1):
            cur_head = step_groups[t_pos][0]
            next_head = step_groups[t_pos + 1][0]
            same_turn = turns_list is not None and int(turns_list[cur_head]) == int(turns_list[next_head])
            lam = lam_intra if same_turn else lam_cross
            g_pub = (1.0 - lam) * pub_probs[next_head] + lam * g_pub
            g_priv = (1.0 - lam) * priv_probs[next_head] + lam * g_priv
            g_pub = g_pub / g_pub.sum().clamp_min(1e-8)
            g_priv = g_priv / g_priv.sum().clamp_min(1e-8)
            for r_idx in step_groups[t_pos]:
                pub_targets[r_idx] = g_pub
                priv_targets[r_idx] = g_priv
        forced = forced_groups.get(traj)
        if forced:
            import bisect
            for f_step, f_row in forced:
                pos = bisect.bisect_right(free_steps, f_step)
                if pos < len(step_groups):
                    nxt_head = step_groups[pos][0]
                    pub_targets[f_row] = pub_targets[nxt_head]
                    priv_targets[f_row] = priv_targets[nxt_head]

    if "page_count" in tensors:
        wide_heads = {(trajectory(row), step_idx[row]): row for row in online_rows.tolist()
                      if int(tensors["page_count"][row]) > 1}
        continuation = (~valid & tensors["outcome_valid"].bool() & (tensors["page_count"] > 1))
        for row in continuation.nonzero(as_tuple=True)[0].tolist():
            head = wide_heads.get((trajectory(row), step_idx[row]))
            if head is not None:
                pub_targets[row] = pub_targets[head]
                priv_targets[row] = priv_targets[head]
    return pub_targets, priv_targets


def summarize_wdl_by_turn_buckets(
    turns: torch.Tensor,
    valid_mask: torch.Tensor,
    wdl_labels: torch.Tensor,
    wdl_probs: torch.Tensor,
) -> dict:
    """Summarize Brier score, NLL, and draw recall across T1-T3, T4-T6, and T7+ turn buckets."""
    turns_t = turns.long().cpu()
    valid_t = valid_mask.bool().cpu()
    labels_t = wdl_labels.clamp(0, 2).long().cpu()
    probs_t = wdl_probs.float().cpu().clamp(1e-7, 1.0)
    probs_t = probs_t / probs_t.sum(dim=-1, keepdim=True).clamp_min(1e-8)
    buckets = [
        ("T1-T3", valid_t & (turns_t <= 3)),
        ("T4-T6", valid_t & (turns_t >= 4) & (turns_t <= 6)),
        ("T7+", valid_t & (turns_t >= 7)),
        ("all", valid_t),
    ]
    out = {}
    for name, mask in buckets:
        cnt = int(mask.sum())
        if cnt == 0:
            out[name] = {"decisions": 0, "brier": None, "nll": None, "drawRecall": None, "drawCount": 0}
            continue
        p = probs_t[mask]
        y = labels_t[mask]
        y_oh = F.one_hot(y, num_classes=3).float()
        brier = float(((p - y_oh).square().sum(dim=-1)).mean())
        nll = float((-p.gather(1, y.unsqueeze(-1)).squeeze(-1).log()).mean())
        draw_mask = y == 1
        draw_cnt = int(draw_mask.sum())
        if draw_cnt > 0:
            pred_cls = p.argmax(dim=-1)
            draw_recall = float((pred_cls[draw_mask] == 1).float().mean())
            draw_mean_prob = float(p[draw_mask, 1].mean())
        else:
            draw_recall = None
            draw_mean_prob = None
        out[name] = {
            "decisions": cnt,
            "brier": brier,
            "nll": nll,
            "drawRecall": draw_recall,
            "drawMeanProb": draw_mean_prob,
            "drawCount": draw_cnt,
        }
    return out


def _to_cpu_clone(obj):
    if isinstance(obj, torch.Tensor):
        return obj.detach().cpu().clone()
    if isinstance(obj, dict):
        return {k: _to_cpu_clone(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_cpu_clone(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_to_cpu_clone(v) for v in obj)
    return copy.deepcopy(obj)


def snapshot_training_state(model: ReshadowOmegaModel, ema: ModelEma, opt: HybridMuonAdamW) -> dict:
    """Capture an in-memory CPU snapshot of weights, EMA shadow, and optimizer state for atomic rollback."""
    return {
        "model": _to_cpu_clone(model.state_dict()),
        "ema": _to_cpu_clone(ema.shadow.state_dict()),
        "ema_updates": int(ema.num_updates),
        "optimizer": _to_cpu_clone(opt.state_dict()),
    }


def restore_training_state(model: ReshadowOmegaModel, ema: ModelEma, opt: HybridMuonAdamW, snapshot: dict) -> None:
    """Atomically restore model weights, EMA shadow, and optimizer state from a snapshot."""
    device = next(model.parameters()).device
    model.load_state_dict({k: v.to(device) for k, v in snapshot["model"].items()})
    ema.shadow.load_state_dict({k: v.to(device) for k, v in snapshot["ema"].items()})
    ema.num_updates = int(snapshot["ema_updates"])
    opt.load_state_dict(copy.deepcopy(snapshot["optimizer"]))


def summarize_advantage(tensors, baseline, advantages):
    result = {}
    online = tensors["is_online"] & tensors["outcome_valid"]
    phases = tensors["phase_flag"]
    groups = [("all", online)] + [(phase, online & (phases == phase))
                                 for phase in torch.unique(phases[online]).tolist()]
    for phase, mask in groups:
        if not mask.any():
            continue
        reward = tensors["terminal_reward"][mask]
        residual = reward - baseline[mask]
        variance = float(reward.var(unbiased=False))
        advantage = advantages[mask]
        result[phase] = {
            "decisions": int(mask.sum()),
            "explainedVariance": 1. - float(residual.var(unbiased=False)) / variance if variance else None,
            "brierScore": float(residual.square().mean()),
            "advantageMeanToStd": float(advantage.mean() / advantage.std(unbiased=False).clamp_min(1e-6)),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description="Reshadow-Omega V2 On-Policy PPO Trainer")
    parser.add_argument("--manifest", required=True, help="JSON manifest path for PPO run")
    args = parser.parse_args()

    with open(args.manifest, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    with ExitStack() as resources:
        train(cfg, resources)


def train(cfg, resources):
    device = torch.device("cuda" if torch.cuda.is_available() and cfg.get("useCuda", True) else "cpu")
    if cfg.get("requireCuda", False) and device.type != "cuda":
        raise RuntimeError("The PPO manifest requires CUDA, but this PyTorch runtime cannot use it")
    if device.type == "cuda":
        strict_fp32_verify = os.environ.get("OMEGA_STRICT_FP32_VERIFY", "0") == "1"
        torch.set_float32_matmul_precision("highest" if strict_fp32_verify else "high")
        torch.backends.cudnn.allow_tf32 = not strict_fp32_verify
    with open(cfg["astBank"], "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    seed = int(cfg.get("seed", 20261202))
    torch.manual_seed(seed)
    np.random.seed(seed)

    init_ckpt = cfg.get("initCheckpoint")
    if init_ckpt and not os.path.isfile(init_ckpt):
        raise FileNotFoundError(f"initCheckpoint not found: {init_ckpt}")
    use_checkpoint_semantics(ast_bank, init_ckpt)
    model = ReshadowOmegaModel(
        ast_bank,
        d_model=int(cfg.get("dModel", DEFAULT_D_MODEL)),
        n_heads=int(cfg.get("nHeads", DEFAULT_N_HEADS)),
        n_layers=int(cfg.get("nLayers", DEFAULT_N_LAYERS)),
        arch_version=int(cfg.get("archVersion", DEFAULT_ARCH_VERSION)),
    ).to(device)

    if init_ckpt:
        load_compatible_state_dict(model, init_ckpt, ast_bank, device)

    expected_fp = cfg.get("expectedFingerprint")
    behavior_rnet = cfg.get("behaviorRnet")
    if not expected_fp and behavior_rnet:
        if not os.path.isfile(behavior_rnet):
            raise FileNotFoundError(f"behaviorRnet not found: {behavior_rnet}")
        expected_fp = file_sha256(behavior_rnet)

    dataset = load_otraj004_dataset(
        cfg["trajectories"],
        model.num_cards,
        expected_fingerprint=expected_fp,
        strict=bool(cfg.get("strictValidation", True)),
        columnar_cache_dir=cfg.get("columnarCacheDir"),
    )
    if isinstance(dataset["tensors"], OnlineColumnarView):
        resources.callback(dataset["tensors"].close)
    if dataset["online_steps"] == 0:
        raise RuntimeError("OTRAJ contains zero valid online steps for PPO training.")

    t = dataset.pop("tensors")

    # 零样本留出卡隔离与暴露审计（229.md P1-2）
    held_out_ids = cfg.get("heldOutCardIds", [])
    held_out_indices = resolve_held_out_card_indices(ast_bank, held_out_ids)
    held_out_cores = [resolve_held_out_card_indices(ast_bank, core) for core in cfg.get("heldOutCoreCombinations", [])]
    exposure_audit = audit_zero_shot_exposure(t, held_out_indices, held_out_cores)
    zero_shot_mask = None
    if held_out_indices:
        zero_shot_mask = torch.zeros(model.num_cards, dtype=torch.bool, device=device)
        zero_shot_mask[held_out_indices] = True
    if bool(cfg.get("enforceZeroShotIsolation", True)) and not exposure_audit["clean"]:
        raise ValueError(f"Zero-shot holdout isolation violated in PPO trajectories: {exposure_audit}")

    # 阻塞式冻结策略概率回放门禁（与 C# NativeSimdInferencer 共享同一 zero_shot_mask 候选集）
    wide_simd_replay = bool(cfg.get("wideSimdReplay", False))
    mask_mulligan_heuristics = bool(cfg.get("maskMulliganHeuristics", False))
    baseline_mode = cfg.get("advantageBaseline", "privileged" if cfg.get("usePrivilegedGae", True) else "public")
    if baseline_mode not in ("privileged", "public", "monte-carlo"):
        raise ValueError("advantageBaseline must be privileged, public or monte-carlo")
    compare = bool(cfg.get("compareGaeBaselines", False))
    want_ema_td = str(cfg.get("valueTargetMode", "terminal")) == "ema_td"
    initial_pub_values = torch.full((len(t["old_v"]), 3), float("nan")) if want_ema_td else None
    initial_values = torch.full((len(t["old_v"]), 3), float("nan")) if (baseline_mode == "privileged" or compare or want_ema_td) else None
    initial_panel = t
    verify_amp = (
        None if (device.type != "cuda" or os.environ.get("OMEGA_STRICT_FP32_VERIFY", "0") == "1")
        else cuda_amp_dtype(device)
    )
    pre_ratio_check = verify_ppo_ratio_unity(model, t, device, zero_shot_mask=zero_shot_mask,
                                            value_tables=(initial_pub_values, initial_values) if (initial_pub_values is not None or initial_values is not None) else None,
                                            wide_simd_replay=wide_simd_replay,
                                            mask_mulligan_heuristics=mask_mulligan_heuristics,
                                            amp_dtype=verify_amp)
    if device.type == "cuda":
        torch.set_float32_matmul_precision("high")
        torch.backends.cudnn.allow_tf32 = True
    ratio_tol = float(cfg.get("ratioTol", 1e-2))
    if bool(cfg.get("enforceRatioGate", True)):
        if not (np.isfinite(pre_ratio_check["meanRatio"]) and np.isfinite(pre_ratio_check["maxAbsRatioErr"])):
            raise RuntimeError(f"Pre-training PPO ratio unity gate FAILED: non-finite stats {pre_ratio_check}")
        if pre_ratio_check["maxAbsRatioErr"] > ratio_tol:
            raise RuntimeError(
                f"Pre-training PPO ratio unity gate FAILED: maxAbsRatioErr={pre_ratio_check['maxAbsRatioErr']:.6f} "
                f"> tol={ratio_tol:.6f} (meanRatio={pre_ratio_check['meanRatio']:.6f}, count={pre_ratio_check['count']}, "
                f"worstRow={pre_ratio_check['worstRow']}, phases={pre_ratio_check['byPhase']})"
            )

    # 231.md 维度4：优先使用特权 Critic 低方差基线 V_priv + 按回合折扣（Turn-based Discounting）计算 GAE
    t, validation = split_validation_rollouts(t, float(cfg.get("validationFraction", 0.)), seed + 1)
    for view in (t, validation):
        if isinstance(view, OnlineColumnarView):
            resources.callback(view.close)
    search_advice = None
    search_policy_coef = float(cfg.get("reanalyzePolicyCoef", 0.2))
    search_value_coef = float(cfg.get("reanalyzeValueCoef", 0.25))
    search_batch_size = int(cfg.get("reanalyzeBatchSize", 16))
    if cfg.get("reanalyzeTrajectory"):
        if (search_batch_size < 1 or any(not np.isfinite(coef) or coef < 0
                                        for coef in (search_policy_coef, search_value_coef))
                or search_policy_coef + search_value_coef <= 0.0):
            raise ValueError("Reanalysis requires a positive batch size and finite positive total loss weight")

        def audit_advice(rows):
            fields = {"card_indices": "card_idx", "pad_mask": "pad_mask", "entity_feats": "feats",
                      "own_deck_bag": "own_bag", "obs_opp_bag": "opp_bag",
                      "true_opp_hid_bag": "true_opp_hid_bag", "true_slot_cards": "true_slot_cards"}
            columns = {name: torch.from_numpy(rows[key].copy()) for name, key in fields.items()}
            columns["pad_mask"] = columns["pad_mask"].bool()
            return audit_zero_shot_exposure(columns, held_out_indices, held_out_cores)

        excluded_lineages = set() if validation is None else set(validation["lineage_id"].tolist())
        search_advice = load_search_advice(cfg["reanalyzeTrajectory"], model.num_cards, expected_fp,
                                           excluded_lineages, audit_advice)
    baselines = {"public": t["old_v"], "monte-carlo": torch.zeros_like(t["old_v"])}
    if "action_count" in t:
        gae_free_mask = (t["action_count"] > 1) | (t["page_count"] > 1) if "page_count" in t else (t["action_count"] > 1)
    else:
        gae_free_mask = None
    gae_online_idx = np.flatnonzero(t["is_online"].cpu().numpy().astype(bool))
    if len(gae_online_idx) == 0:
        gae_groups = []
    else:
        _fi = t["file_idx"].cpu().numpy()
        _rn = t["run_id"].cpu().numpy()
        _ln = t["lineage_id"].cpu().numpy() if "lineage_id" in t else np.zeros(len(t["episode_id"]), dtype=np.int64)
        _ep = t["episode_id"].cpu().numpy()
        _pl = t["player"].cpu().numpy()
        _si = t["step_index"].cpu().numpy()
        _ord = gae_online_idx[np.lexsort((
            gae_online_idx, _si[gae_online_idx], _pl[gae_online_idx], _ep[gae_online_idx],
            _ln[gae_online_idx], _rn[gae_online_idx], _fi[gae_online_idx],
        ))]
        _chg = (
            (_fi[_ord[1:]] != _fi[_ord[:-1]]) | (_rn[_ord[1:]] != _rn[_ord[:-1]])
            | (_ln[_ord[1:]] != _ln[_ord[:-1]]) | (_ep[_ord[1:]] != _ep[_ord[:-1]])
            | (_pl[_ord[1:]] != _pl[_ord[:-1]])
        )
        gae_groups = np.split(_ord, np.flatnonzero(_chg) + 1)

    def advantages_for(mode):
        return compute_gae_advantages(
            t["episode_id"], t["player"], baselines[mode], t["terminal_reward"], t["outcome_valid"],
            is_online=t["is_online"], gamma=float(cfg.get("gamma", 1.0)),
            gae_lambda=1. if mode == "monte-carlo" else float(cfg.get("gaeLambda", 0.95)),
            file_indices=t["file_idx"], run_ids=t["run_id"],
            turns=t["turn"] if cfg.get("turnBasedDiscount", True) else None,
            step_indices=t["step_index"], lambda_per_turn=bool(cfg.get("lambdaPerTurn", True)),
            intra_turn_lambda=cfg.get("intraTurnLambda"),
            phase_flags=t["phase_flag"] if bool(cfg.get("perPhaseAdvantageNorm", True)) else None,
            lineage_ids=t.get("lineage_id"),
            free_mask=gae_free_mask,
            precomputed_groups=gae_groups)

    opt = HybridMuonAdamW(
        model,
        lr_adam=float(cfg.get("lrAdam", 3e-4)),
        lr_muon=float(cfg.get("lrMuon", 4e-3)),
        weight_decay=float(cfg.get("weightDecay", 1e-2)),
        separate_privileged_critic=True,
    )
    # 236.md 3.1 修复：支持跨轮持久化 Optimizer + 慢速 R-NaD EMA 磁体状态，避免每轮重置丢失 Muon 动量与吞掉 60% 更新
    ema = ModelEma(
        model,
        decay=float(cfg.get("emaDecay", 0.997)),
        warmup_steps=int(cfg.get("emaWarmupSteps", 0)),
    )
    shared_state_path = cfg.get("trainerStatePath")
    state_in = cfg.get("trainerStateIn", shared_state_path)
    state_out = cfg.get("trainerStateOut", shared_state_path)
    initial_kl_lr_scale = 1.0
    saved_entropy_coef = None
    if state_in and ("trainerStateIn" in cfg or os.path.isfile(state_in)):
        saved_tr = torch.load(state_in, map_location=device, weights_only=True)
        if not init_ckpt or saved_tr.get("checkpointSha256") != file_sha256(init_ckpt):
            if "trainerStateIn" in cfg:
                raise ValueError("PPO trainer state does not belong to initCheckpoint")
            print("[ppo-v2] ignoring trainer state without a matching checkpoint fingerprint")
        else:
            opt_state = saved_tr["optimizer"]
            if opt_state.get("privileged") is not None:
                opt.load_state_dict(opt_state)
            else:
                legacy = HybridMuonAdamW(model, weight_decay=float(cfg.get("weightDecay", 1e-2)))
                legacy.load_state_dict(opt_state)
                for current, previous in ((opt.adam, legacy.adam), (opt.muon, legacy.muon)):
                    for group in current.param_groups:
                        current.state.update({p: previous.state[p] for p in group["params"] if p in previous.state})
            opt.set_lr_scale(1.0, float(cfg.get("lrAdam", 3e-4)), float(cfg.get("lrMuon", 4e-3)))
            ema.shadow.load_state_dict(saved_tr["ema"])
            ema.num_updates = int(saved_tr["ema_updates"])
            saved_kl_scale = float(saved_tr.get("kl_lr_scale", 1.0))
            if saved_tr.get("rolled_back", False):
                initial_kl_lr_scale = saved_kl_scale
            else:
                initial_kl_lr_scale = min(1.0, saved_kl_scale * 1.15)
            if "entropy_coef" in saved_tr and cfg.get("targetEntropy") is not None:
                saved_entropy_coef = float(saved_tr["entropy_coef"])
    elif cfg.get("klLrScale") is not None:
        initial_kl_lr_scale = max(0.25, min(1.0, float(cfg["klLrScale"])))

    rollback_max_val_kl = cfg.get("rollbackMaxValKl")
    rollback_max_ratio_err = cfg.get("rollbackMaxRatioErr")
    pre_update_snapshot = (
        snapshot_training_state(model, ema, opt)
        if validation is not None and (rollback_max_val_kl is not None or rollback_max_ratio_err is not None)
        else None
    )

    # The incoming checkpoint supplies the baseline before any rollout updates.
    effective_baseline_mode = baseline_mode
    computed_advs = {}
    if initial_values is not None or initial_pub_values is not None:
        if validation is not None:
            train_mask_panel = ~torch.isin(initial_panel["lineage_id"], validation["lineage_id"].unique())
            if initial_values is not None:
                initial_values = initial_values[train_mask_panel]
            if initial_pub_values is not None:
                initial_pub_values = initial_pub_values[train_mask_panel]
        if initial_values is not None:
            initial_scores = initial_values[:, 2] + 0.5 * initial_values[:, 1]
            baselines["privileged"] = torch.where(initial_scores.isfinite(), initial_scores, baselines["public"])
    if baseline_mode == "privileged":
        computed_advs["public"] = advantages_for("public")
        computed_advs["privileged"] = advantages_for("privileged")
        pub_ev = summarize_advantage(t, baselines["public"], computed_advs["public"][0]).get("all", {}).get("explainedVariance")
        priv_ev = summarize_advantage(t, baselines["privileged"], computed_advs["privileged"][0]).get("all", {}).get("explainedVariance")
        if pub_ev is not None and priv_ev is not None and float(priv_ev) < float(pub_ev) - 0.02:
            print(f"[ppo-v2] privileged critic EV ({priv_ev:.4f}) < public EV ({pub_ev:.4f}) - 0.02; falling back to public baseline")
            effective_baseline_mode = "public"
    adv, ret = computed_advs[effective_baseline_mode] if effective_baseline_mode in computed_advs else advantages_for(effective_baseline_mode)
    baseline_stats = {
        mode: summarize_advantage(
            t, baselines[mode],
            adv if mode == effective_baseline_mode else (
                computed_advs[mode][0] if mode in computed_advs else advantages_for(mode)[0]
            ),
        )
        for mode in (baselines if compare else [effective_baseline_mode])
    }

    epochs = int(cfg.get("epochs", 2))
    target_kl = cfg.get("targetKl", 0.05)
    history = []
    kl_lr_target = cfg.get("klLrTarget", 0.02)
    confident_prob_thresh = float(cfg.get("confidentProbThresh", 0.92))
    confident_keep_prob = float(cfg.get("confidentKeepProb", 1.0))
    use_amp = device.type == "cuda"
    amp_dtype = cuda_amp_dtype(device) if use_amp else torch.float16
    shared_scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))
    dual_clip = cfg.get("dualClip", 3.0)
    if dual_clip is not None and (not np.isfinite(dual_clip) or dual_clip <= 1.0):
        raise ValueError("dualClip must be finite and greater than 1, or null")
    target_entropy = cfg.get("targetEntropy")
    if target_entropy is not None and not 0.0 <= target_entropy <= 1.0:
        raise ValueError("targetEntropy must be in [0, 1] or null")
    value_target_mode = str(cfg.get("valueTargetMode", "terminal"))
    if value_target_mode not in ("terminal", "ema_td"):
        raise ValueError("valueTargetMode must be 'terminal' or 'ema_td'")
    pub_wdl_targets = priv_wdl_targets = None
    if value_target_mode == "ema_td":
        intra_lam = cfg.get("intraTurnLambda")
        # 264.md §3.1.3：直接复用 verify_ppo_ratio_unity 已算出的行为模型公/私价值表，省去整遍同步前向
        pub_wdl_targets, priv_wdl_targets = compute_ema_td_lambda_wdl(
            model, t, device,
            td_lambda=float(cfg.get("emaTdLambda", 0.8)),
            batch_size=int(cfg.get("batchSize", 128)),
            zero_shot_mask=zero_shot_mask,
            intra_turn_lambda=float(intra_lam) if intra_lam is not None else 1.0,
            precomputed_values=(initial_pub_values, initial_values),
        )
    entropy_coef = saved_entropy_coef if saved_entropy_coef is not None else float(cfg.get("entropyCoef", 0.01))
    initial_entropy_coef = entropy_coef
    kl_lr_scale = initial_kl_lr_scale
    recent_kl = None
    policy_objective = str(cfg.get("policyObjective") or ("spo" if model.omega_v4 else "ppo"))
    batch_sz = int(cfg.get("batchSize", 128))
    valid_mask_all = t["outcome_valid"].bool() if "outcome_valid" in t else torch.ones(len(adv), dtype=torch.bool)
    # 262.md P1-1 修复：与 ppo_train_epoch 严格同口径，仅统计在线且终局有效的决策行，防止 warmup 拉伸 1.5–2x
    train_row_count = int((t["is_online"].bool() & valid_mask_all).sum()) if "is_online" in t else int(valid_mask_all.sum())
    steps_per_ep = max(1, math.ceil(train_row_count / batch_sz))
    total_planned_steps = max(1, epochs * steps_per_ep)
    step_offset = 0
    max_legal_col_cpu = None
    if use_amp and train_row_count > 0:
        max_legal_col_cpu = torch.zeros(len(adv), dtype=torch.int16)
        col_ids = torch.arange(MAX_ACTIONS, dtype=torch.int16)
        online_tr_idx = torch.nonzero(valid_mask_all & (t["is_online"].bool() if "is_online" in t else valid_mask_all), as_tuple=False).squeeze(-1)
        for chunk_idx in online_tr_idx.split(4096):
            lm_chunk = _fetch_rows(t, "legal_mask", chunk_idx)
            max_legal_col_cpu[chunk_idx] = (lm_chunk.to(torch.int16) * (col_ids + 1)).amax(dim=-1)
    magnet_kl_val = float(cfg.get("magnetKlCoef", 0.05))
    ema_logp_cache = (
        (
            torch.zeros((len(adv), MAX_ACTIONS), dtype=torch.float16, device=device),
            torch.zeros(len(adv), dtype=torch.bool),
        )
        if (epochs > 1 and magnet_kl_val > 0.0) else None
    )
    actor_stopped_carry = False
    for ep in range(epochs):
        stats = ppo_train_epoch(
            model, ema, opt, t, adv, ret, device,
            batch_size=batch_sz,
            clip_eps=float(cfg.get("clipEps", 0.2)),
            entropy_coef=entropy_coef,
            magnet_kl_coef=magnet_kl_val,
            priv_critic_coef=float(cfg.get("privCriticCoef", 0.5)),
            aux_coef=float(cfg.get("auxCoef", 0.2)),
            belief_coef=float(cfg.get("beliefCoef", 0.25)),
            slot_belief_coef=float(cfg.get("slotBeliefCoef", 0.075)),
            belief_count_coef=float(cfg.get("beliefCountCoef", 0.05)),
            dual_clip=dual_clip,
            public_critic_coef=float(cfg.get("publicCriticCoef", 0.5)),
            ast_consistency_coef=float(cfg.get("astConsistencyCoef", 0.0)),
            lr_warmup_fraction=float(cfg.get("lrWarmupFraction", 0.0)),
            target_entropy=target_entropy,
            use_learnability_weight=bool(cfg.get("useLearnabilityWeight", True)),
            zero_shot_mask=zero_shot_mask,
            target_kl=float(target_kl) if target_kl is not None else None,
            kl_lr_target=float(kl_lr_target) if kl_lr_target is not None else None,
            confident_prob_thresh=confident_prob_thresh,
            confident_keep_prob=confident_keep_prob,
            id_residual_l2_coef=float(cfg.get("idResidualL2Coef", 1e-3)),
            scaler=shared_scaler,
            search_advice=(search_advice if ep == 0 else None),
            search_policy_coef=search_policy_coef,
            search_value_coef=search_value_coef,
            search_batch_size=search_batch_size,
            public_wdl_targets=pub_wdl_targets,
            priv_wdl_targets=priv_wdl_targets,
            mask_mulligan_heuristics=mask_mulligan_heuristics,
            kl_lr_scale=kl_lr_scale,
            initial_kl=recent_kl,
            policy_objective=policy_objective,
            step_offset=step_offset,
            total_planned_steps=total_planned_steps,
            max_legal_col_cpu=max_legal_col_cpu,
            initial_actor_stopped=actor_stopped_carry,
            ema_logp_cache=ema_logp_cache,
        )
        history.append(stats)
        entropy_coef = stats["entropy_coef"]
        kl_lr_scale = float(stats.get("kl_lr_scale", kl_lr_scale))
        recent_kl = stats["recent_kl"]
        step_offset += int(stats.get("optimizer_batches", 0)) + int(stats.get("skipped_updates", 0))
        print(
            f"[ppo-v2] epoch={ep+1}/{epochs} loss={stats['loss']:.4f} ppo={stats['ppo']:.4f} "
            f"wdl={stats['wdl']:.4f} priv={stats['priv_wdl']:.4f} kl={stats['magnet_kl']:.4f} "
            f"approx_kl={stats['approx_kl']:.4f} clip={stats['clip_frac']:.3f} ev={stats['explained_variance']:.3f}"
        )
        if stats.get("early_stopped") and not actor_stopped_carry:
            print(f"[ppo-v2] epoch {ep+1} actor stopped, continuing remaining epochs in critic-only mode, "
                  f"batch KL={stats['stop_batch_kl']:.5f}, recent KL={stats['recent_kl']:.5f}, target={target_kl}")
            actor_stopped_carry = True

    validation_stats = None
    atomic_rollback = {"enabled": pre_update_snapshot is not None, "triggered": False, "reason": None}
    eval_panel = validation if validation is not None else t
    eval_valid_mask = eval_panel["is_online"] & eval_panel["outcome_valid"]
    eval_n = len(eval_valid_mask)
    pub_eval_probs = torch.zeros((eval_n, 3), dtype=torch.float32)
    priv_eval_probs = torch.zeros((eval_n, 3), dtype=torch.float32)
    if validation is not None:
        if device.type == "cuda":
            torch.set_float32_matmul_precision("highest")
            torch.backends.cudnn.allow_tf32 = False
        post_dtype = amp_dtype if use_amp else None
        validation_stats = {"learner": verify_ppo_ratio_unity(
            model, validation, device, zero_shot_mask=zero_shot_mask, amp_dtype=post_dtype,
            wide_simd_replay=False, mask_mulligan_heuristics=mask_mulligan_heuristics,
            value_tables=(pub_eval_probs, priv_eval_probs))}
        if device.type == "cuda":
            torch.set_float32_matmul_precision("high")
            torch.backends.cudnn.allow_tf32 = True
        if pre_update_snapshot is not None:
            val_kl = validation_stats["learner"].get("approxKl")
            val_err = validation_stats["learner"].get("maxAbsRatioErr")
            reason = None
            if rollback_max_val_kl is not None and val_kl is not None and float(val_kl) > float(rollback_max_val_kl):
                reason = f"heldOutValKl={val_kl:.6f} > rollbackMaxValKl={float(rollback_max_val_kl):.6f}"
            elif rollback_max_ratio_err is not None and val_err is not None and float(val_err) > float(rollback_max_ratio_err):
                reason = f"heldOutRatioErr={val_err:.6f} > rollbackMaxRatioErr={float(rollback_max_ratio_err):.6f}"
            if reason is not None:
                restore_training_state(model, ema, opt, pre_update_snapshot)
                kl_lr_scale = max(0.25, initial_kl_lr_scale * 0.5)
                entropy_coef = initial_entropy_coef
                atomic_rollback["triggered"] = True
                atomic_rollback["reason"] = reason
                print(f"[ppo-v2] atomic rollback triggered: {reason} (decaying kl_lr_scale -> {kl_lr_scale:.4f})")

    bucket_eval_mask = eval_valid_mask
    run_post_buckets = validation is not None or bool(cfg.get("computePostTrainBuckets", False))
    if run_post_buckets and (validation is None or atomic_rollback["triggered"]):
        valid_idx = eval_valid_mask.nonzero(as_tuple=True)[0]
        if validation is None and len(valid_idx) > 2048:
            # Cap post-train diagnostic pass to <= 2048 rows when validation is disabled to save 25-33% GPU time.
            sample_gen = torch.Generator().manual_seed(int(cfg.get("seed", 0)) + 1337)
            valid_idx = valid_idx[torch.randperm(len(valid_idx), generator=sample_gen)[:2048]]
            bucket_eval_mask = torch.zeros_like(eval_valid_mask)
            bucket_eval_mask[valid_idx] = True
        model.eval()
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            eval_tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
            for indices in valid_idx.split(int(cfg.get("batchSize", 128))):
                if not len(indices):
                    continue
                state_args = [_fetch_rows(eval_panel, key, indices).to(device) for key in STATE_COLUMNS]
                bag = _fetch_rows(eval_panel, "true_opp_hid_bag", indices).to(device)
                slots = (_fetch_rows(eval_panel, "true_slot_cards", indices).to(device)
                         if "true_slot_cards" in eval_panel else None)
                state = model.encode_state(*state_args, zero_shot_mask=zero_shot_mask,
                                           precomputed_tables=eval_tables,
                                           output_mode=2, return_context=True)
                private = model.compute_privileged_wdl(bag, slots, context=state[-1])
                pub_eval_probs[indices] = state[2].float().cpu()
                priv_eval_probs[indices] = F.softmax(private.float(), dim=-1).cpu()
    if run_post_buckets:
        value_turn_buckets = {
            "panel": "validation" if validation is not None else "train",
            "public": summarize_wdl_by_turn_buckets(eval_panel["turn"], bucket_eval_mask, eval_panel["wdl_label"], pub_eval_probs),
            "privileged": summarize_wdl_by_turn_buckets(eval_panel["turn"], bucket_eval_mask, eval_panel["wdl_label"], priv_eval_probs),
        }
    else:
        value_turn_buckets = {"panel": "skipped", "public": {}, "privileged": {}}
    saved_parameters = [*model.named_parameters(), *ema.shadow.named_parameters()]
    finite = torch.stack([p.detach().isfinite().all() for _, p in saved_parameters]).tolist()
    for (name, _), is_finite in zip(saved_parameters, finite):
        if not is_finite:
            raise RuntimeError(f"Non-finite parameter detected before saving checkpoint: {name}")

    out_dir = cfg["outDir"]
    os.makedirs(out_dir, exist_ok=True)
    export_ema_rnet = bool(cfg.get("exportEmaRnet", True))
    raw_pt = os.path.join(out_dir, "policy_v2_raw.pt")
    raw_rnet = os.path.join(out_dir, "policy_v2_raw.rnet")
    ema_pt = os.path.join(out_dir, "policy_v2_ema.pt") if export_ema_rnet else None
    ema_rnet = os.path.join(out_dir, "policy_v2_ema.rnet") if export_ema_rnet else None
    if not atomic_rollback["triggered"]:
        torch.save(model.state_dict(), raw_pt)
        model.export_rnet(raw_rnet, zero_shot_mask=zero_shot_mask)
        if export_ema_rnet:
            torch.save(ema.shadow.state_dict(), ema_pt)
            ema.shadow.export_rnet(ema_rnet, zero_shot_mask=zero_shot_mask)
    if state_out:
        from training_state import atomic_save
        ckpt_for_hash = init_ckpt if (atomic_rollback["triggered"] and init_ckpt) else raw_pt
        atomic_save({
            "checkpointSha256": file_sha256(ckpt_for_hash) if (ckpt_for_hash and os.path.isfile(ckpt_for_hash)) else None,
            "optimizer": opt.state_dict(),
            "ema": ema.shadow.state_dict(),
            "ema_updates": ema.num_updates,
            "kl_lr_scale": kl_lr_scale,
            "entropy_coef": entropy_coef,
            "rolled_back": bool(atomic_rollback["triggered"]),
        }, state_out)

    pf = t["phase_flag"][t["is_online"]]
    phase_counts = {
        "main": int((pf == 0).sum().item()),
        "mulligan": int((pf == 1).sum().item()),
        "pendingChoice": int((pf == 2).sum().item()),
    }

    report = {
        "schema": "omega-ppo-v2-report",
        "advantageBaseline": effective_baseline_mode,
        "configuredAdvantageBaseline": baseline_mode,
        "advantageDiagnostics": baseline_stats,
        "criticWarmup": {"epochs": 0, "heldOutBefore": None, "heldOutAfter": None},
        "policyObjective": policy_objective,
        "searchReanalysis": search_advice.evidence if search_advice is not None else None,
        "heldOutPolicyDrift": validation_stats,
        "atomicRollback": atomic_rollback,
        "valueTargetMode": value_target_mode,
        "valueTurnBuckets": value_turn_buckets,
        "columnarCache": dataset.get("columnarCache"),
        "criticContract": (
            "ema-td-lambda-wdl-public-and-privileged"
            if value_target_mode == "ema_td"
            else "terminal-wdl-cross-entropy-public-and-privileged"
        ),
        "versions": dataset["versions"],
        "fingerprints": dataset["fingerprints"],
        "numSteps": dataset["num_steps"],
        "onlineSteps": dataset["online_steps"],
        "phaseCounts": phase_counts,
        "preRatioCheck": pre_ratio_check,
        "exposureAudit": exposure_audit,
        "muonParams": opt.muon_param_count,
        "adamParams": opt.adam_param_count,
        "history": history,
        "rawPt": None if atomic_rollback["triggered"] else raw_pt,
        "rawRnet": None if atomic_rollback["triggered"] else raw_rnet,
        "emaPt": None if atomic_rollback["triggered"] else ema_pt,
        "emaRnet": None if atomic_rollback["triggered"] else ema_rnet,
        "emaRnetSha256": file_sha256(ema_rnet) if (ema_rnet and os.path.isfile(ema_rnet)) else None,
    }
    with open(os.path.join(out_dir, "ppo-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
