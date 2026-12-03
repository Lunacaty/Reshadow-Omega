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
import hashlib
import json
import os
import struct
from collections import defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch
import torch.nn.functional as F

from omega_core import (
    ACT_FEAT_DIM,
    DEFAULT_ARCH_VERSION,
    DEFAULT_D_MODEL,
    DEFAULT_N_HEADS,
    DEFAULT_N_LAYERS,
    FEAT_DIM,
    MAX_ACTIONS,
    MAX_TOKENS,
    ReshadowOmegaModel,
    hl_gauss_targets,
    load_compatible_state_dict,
    use_checkpoint_semantics,
)
from omega_optim import HybridMuonAdamW, ModelEma, learnability_weights

OTRAJ004_MAGIC = b"OTRAJ004"
OTRAJ005_MAGIC = b"OTRAJ005"
OTRAJ006_MAGIC = b"OTRAJ006"
OTRAJ007_MAGIC = b"OTRAJ007"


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


def load_otraj004_dataset(
    paths: List[str],
    num_cards: int,
    expected_fingerprint: Optional[str] = None,
    strict: bool = True,
    strict_fingerprint: Optional[bool] = None,
) -> dict:
    """
    读取一个或多个 OTRAJ004 / OTRAJ005 文件，执行严格准入校验并组装训练张量：
      - 校验魔数、卡数、特征维度与精确字节长度；
      - 校验行为模型指纹（若指定 expected_fingerprint）；
      - 逐行校验有限值、合法动作掩码与 action_count 一致性、重复步检测（报错精确到文件与行号）；
      - 旧版 OTRAJ004 自动屏蔽血量辅助维（aux_valid_mask = [1, 0, 0, 1]），避免训练常量 0。
    """
    dt4 = _step_dtype(num_cards)
    dt5 = _step_dtype_v5(num_cards)
    dt6 = _step_dtype_v6(num_cards)
    dt7 = _step_dtype_v7(num_cards)
    base_fields = list(dt4.names)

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
    meta_lineage = []
    fingerprints = []
    versions = []
    seen_step_keys = set()

    for file_i, p in enumerate(paths):
        if not os.path.isfile(p):
            raise FileNotFoundError(f"{p}: trajectory file does not exist")
        with open(p, "rb") as f:
            magic = f.read(8)
            if magic not in (OTRAJ004_MAGIC, OTRAJ005_MAGIC, OTRAJ006_MAGIC, OTRAJ007_MAGIC):
                raise ValueError(f"{p}: unsupported trajectory magic {magic!r}")
            hdr_cards, hdr_fdim, hdr_adim, count = struct.unpack("<iiii", f.read(16))
            fp = f.read(64).rstrip(b"\x00").decode("utf-8", errors="replace")
            if magic != OTRAJ004_MAGIC:
                sampling_temp, run_id = struct.unpack("<fq", f.read(12))
                dt = {OTRAJ005_MAGIC: dt5, OTRAJ006_MAGIC: dt6, OTRAJ007_MAGIC: dt7}[magic]
                ver = magic.decode("ascii")
            else:
                sampling_temp = 1.0
                run_id = file_i + 1
                dt = dt4
                ver = "OTRAJ004"

            if hdr_cards != num_cards or hdr_fdim != FEAT_DIM or hdr_adim != ACT_FEAT_DIM:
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
            raw = f.read()
            expected_bytes = count * dt.itemsize
            if len(raw) != expected_bytes:
                raise ValueError(f"{p}: byte length {len(raw)} != expected {expected_bytes}")

            fingerprints.append(fp)
            versions.append(ver)
            if count == 0:
                continue

            arr = np.frombuffer(raw, dtype=dt).copy()
            if magic != OTRAJ004_MAGIC:
                aux_valid_u8 = arr["aux_valid_mask"].copy()
                step_idx_arr = arr["step_index"].astype(np.int64)
                decision_id_arr = arr["decision_id"].astype(np.int64)
                page_idx_arr = arr["page_index"].astype(np.int64)
                page_cnt_arr = arr["page_count"].astype(np.int64)
                base_arr = np.empty(count, dtype=dt4)
                for fn in base_fields:
                    base_arr[fn] = arr[fn]
            else:
                # 229.md P1-3：旧 OTRAJ004 的血量辅助两维写死了 0，强制屏蔽 bit 1 & bit 2 梯度
                aux_valid_u8 = np.full(count, 0b1001, dtype=np.uint8)
                step_idx_arr = np.arange(count, dtype=np.int64)
                decision_id_arr = np.arange(count, dtype=np.int64)
                page_idx_arr = np.zeros(count, dtype=np.int64)
                page_cnt_arr = np.ones(count, dtype=np.int64)
                base_arr = arr

            selection = arr["selection_order"].copy() if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC) else np.zeros((count, MAX_ACTIONS), dtype=np.uint8)
            min_selections = arr["min_selections"].copy() if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC) else np.zeros(count, dtype=np.int16)
            slots = (arr["true_slot_cards"].copy() if magic == OTRAJ007_MAGIC
                     else np.full((count, MAX_TOKENS), -1, dtype=np.int16))
            if strict:
                private_tokens = ((base_arr["card_indices"] == -1) & (base_arr["pad_mask"] == 0) &
                                  (np.abs(base_arr["entity_feats"][:, :, 0] - 5.) < .1))
                if np.any((slots < -1) | (slots >= num_cards) | ((slots >= 0) & ~private_tokens)):
                    raise ValueError(f"{p}: invalid hidden slot supervision")
                # 逐行严格准入校验（含 entity_feats / act_feats 全量有限值检查）
                non_finite = (
                    ~np.isfinite(base_arr["old_logp"])
                    | ~np.isfinite(base_arr["old_v"])
                    | ~np.isfinite(base_arr["terminal_reward"])
                    | ~np.isfinite(base_arr["aux_targets"]).all(axis=-1)
                    | ~np.isfinite(base_arr["entity_feats"]).all(axis=(1, 2))
                    | ~np.isfinite(base_arr["act_feats"]).all(axis=(1, 2))
                )
                if non_finite.any():
                    bad_row = int(np.nonzero(non_finite)[0][0])
                    raise ValueError(f"{p}:row {bad_row}: non-finite float input detected (scalar/aux/entity_feats/act_feats)")

                mask_counts = (base_arr["legal_mask"] != 0).sum(axis=-1)
                bad_cnt = base_arr["action_count"] != mask_counts
                if bad_cnt.any():
                    bad_row = int(np.nonzero(bad_cnt)[0][0])
                    raise ValueError(
                        f"{p}:row {bad_row}: action_count={int(base_arr['action_count'][bad_row])} "
                        f"!= legal_mask.sum()={int(mask_counts[bad_row])}"
                    )

                online_rows = np.flatnonzero(base_arr["is_online"] == 1)
                for r_i in online_rows:
                    cl = int(base_arr["chosen_local"][r_i])
                    if cl < 0 or cl >= MAX_ACTIONS or base_arr["legal_mask"][r_i, cl] == 0:
                        raise ValueError(
                            f"{p}:row {int(r_i)}: chosen_local={cl} is out of range or illegal under legal_mask"
                        )
                    if page_cnt_arr[r_i] < 1 or page_idx_arr[r_i] < 0 or page_idx_arr[r_i] >= page_cnt_arr[r_i]:
                        raise ValueError(
                            f"{p}:row {int(r_i)}: invalid page metadata page_index={int(page_idx_arr[r_i])}, "
                            f"page_count={int(page_cnt_arr[r_i])}"
                        )
                    if magic != OTRAJ004_MAGIC:
                        skey = (int(run_id), int(base_arr["episode_id"][r_i]), int(base_arr["player"][r_i]),
                                int(step_idx_arr[r_i]), int(page_idx_arr[r_i]))
                        if skey in seen_step_keys:
                            raise ValueError(f"{p}:row {int(r_i)}: duplicate step key {skey}")
                        seen_step_keys.add(skey)

                multi_pages = defaultdict(list)
                for r_i in np.flatnonzero((page_cnt_arr != 1) | (page_idx_arr != 0)):
                    multi_pages[int(decision_id_arr[r_i])].append(r_i)
                # Include a mislabeled single page with the same decision ID.
                for r_i in np.flatnonzero((page_cnt_arr == 1) & (page_idx_arr == 0)):
                    if int(decision_id_arr[r_i]) in multi_pages:
                        multi_pages[int(decision_id_arr[r_i])].append(r_i)
                shared_fields = (
                    "episode_id", "player", "turn", "phase_flag", "outcome_valid",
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
                        or np.count_nonzero(base_arr["is_online"][rows] == 1) != 1
                        or (mask_counts[rows] == 0).any()
                        or any(not (base_arr[name][rows] == base_arr[name][first]).all()
                               for name in shared_fields)
                    ):
                        raise ValueError(f"{p}: incomplete or inconsistent pages for decision {decision_id}")

                if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC):
                    structured = (base_arr["phase_flag"] == 1) | (base_arr["phase_flag"] == 2)
                    if (selection[~structured] != 0).any():
                        raise ValueError(f"{p}: unexpected structured selection on a main-phase row")
                    for r_i in online_rows[structured[online_rows]]:
                        rows = multi_pages.get(int(decision_id_arr[r_i]), [r_i])
                        rows = sorted(rows, key=lambda row: int(page_idx_arr[row]))
                        try:
                            validate_structured_selection(
                                base_arr["act_kinds"][rows].reshape(-1),
                                base_arr["legal_mask"][rows].reshape(-1) != 0,
                                selection[rows].reshape(-1), int(base_arr["phase_flag"][r_i]),
                                int(min_selections[r_i]), int(arr["max_selections"][r_i]),
                                rows.index(r_i) * MAX_ACTIONS + int(base_arr["chosen_local"][r_i]),
                            )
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
                    lineages = np.array([match_lineages[episode] for episode in base_arr["episode_id"]], dtype=np.int64)
                except KeyError as exc:
                    raise ValueError(f"{p}: episode missing from match evidence") from exc
            else:
                lineages = base_arr["episode_id"].copy()
            meta_lineage.append(lineages)
            chunks.append(base_arr)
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
            meta_max.append(arr["max_selections"].copy() if magic in (OTRAJ006_MAGIC, OTRAJ007_MAGIC)
                            else np.zeros(count, dtype=np.int16))
            meta_prefix.append(np.full(count, magic == OTRAJ007_MAGIC, dtype=bool))
            meta_slots.append(slots)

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

    data = np.concatenate(chunks, axis=0)
    file_idx_all = np.concatenate(meta_file_idx, axis=0)
    run_id_all = np.concatenate(meta_run_id, axis=0)
    temp_all = np.concatenate(meta_temp, axis=0)
    aux_valid_all = np.concatenate(meta_aux_valid, axis=0)
    step_idx_all = np.concatenate(meta_step_idx, axis=0)
    decision_id_all = np.concatenate(meta_decision_id, axis=0)
    page_idx_all = np.concatenate(meta_page_idx, axis=0)
    page_cnt_all = np.concatenate(meta_page_cnt, axis=0)

    chosen_in_range = (data["chosen_local"] >= 0) & (data["chosen_local"] < MAX_ACTIONS)
    safe_cl = np.clip(data["chosen_local"], 0, MAX_ACTIONS - 1)
    chosen_is_legal = chosen_in_range & (data["legal_mask"][np.arange(len(data)), safe_cl] != 0)
    online_mask = (data["is_online"] == 1) & (data["outcome_valid"] == 1) & chosen_is_legal & (data["action_count"] > 0)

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
        "episode_id": torch.from_numpy(data["episode_id"].astype(np.int64)),
        "player": torch.from_numpy(data["player"].astype(np.int64)),
        "turn": torch.from_numpy(data["turn"].astype(np.int64)),
        "phase_flag": torch.from_numpy(data["phase_flag"].astype(np.int64)),
        "is_online": torch.from_numpy(online_mask.astype(np.bool_)),
        "outcome_valid": torch.from_numpy((data["outcome_valid"] == 1).astype(np.bool_)),
        "wdl_label": torch.from_numpy(data["wdl_label"].astype(np.int64)),
        "opp_clan_idx": torch.from_numpy(data["opp_clan"].astype(np.int64)),
        "action_count": torch.from_numpy(data["action_count"].astype(np.int64)),
        "chosen_local": torch.from_numpy(data["chosen_local"].astype(np.int64)),
        "old_logp": torch.from_numpy(data["old_logp"].astype(np.float32)),
        "old_v": torch.from_numpy(data["old_v"].astype(np.float32)),
        "terminal_reward": torch.from_numpy(data["terminal_reward"].astype(np.float32)),
        "aux_targets": torch.from_numpy(data["aux_targets"].astype(np.float32)),
        "card_indices": torch.from_numpy(data["card_indices"].astype(np.int64)),
        "pad_mask": torch.from_numpy(data["pad_mask"].astype(np.bool_)),
        "entity_feats": torch.from_numpy(data["entity_feats"].astype(np.float32)),
        "own_deck_bag": torch.from_numpy(data["own_deck_bag"].astype(np.float32)),
        "obs_opp_bag": torch.from_numpy(data["obs_opp_bag"].astype(np.float32)),
        "act_kinds": torch.from_numpy(data["act_kinds"].astype(np.int64)),
        "act_src": torch.from_numpy(data["act_src"].astype(np.int64)),
        "act_dst": torch.from_numpy(data["act_dst"].astype(np.int64)),
        "act_feats": torch.from_numpy(data["act_feats"].astype(np.float32)),
        "legal_mask": torch.from_numpy(data["legal_mask"].astype(np.bool_)),
        "true_opp_hid_bag": torch.from_numpy(data["true_opp_hid_bag"].astype(np.float32)),
    }
    return {
        "num_steps": int(len(data)),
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
    """扫描轨迹的可见实体槽位（含正下标 ci 与 AST-only 负编码 -(ci+2)）及三个牌袋字段，审计留出卡是否暴露。"""
    if not tensors or not (held_out_indices or held_out_cores):
        return {"heldOutCount": len(held_out_indices), "exposedIndices": [], "exposedRows": 0, "clean": True}
    idx_set = sorted(set(int(i) for i in held_out_indices))
    idx_t = torch.tensor(idx_set, dtype=torch.long)
    neg_ast_t = torch.tensor([-(i + 2) for i in idx_set], dtype=torch.long)

    c_idx = tensors["card_indices"].masked_fill(tensors["pad_mask"], -1)
    vis_hit = torch.isin(c_idx, idx_t).any(dim=-1) | torch.isin(c_idx, neg_ast_t).any(dim=-1)
    own_hit = (tensors["own_deck_bag"][:, idx_t] > 0).any(dim=-1)
    obs_hit = (tensors["obs_opp_bag"][:, idx_t] > 0).any(dim=-1)
    hid_hit = (tensors["true_opp_hid_bag"][:, idx_t] > 0).any(dim=-1)

    slots = tensors.get("true_slot_cards")
    hidden_slot_hit = torch.isin(slots, idx_t).any(dim=-1) if slots is not None else torch.zeros_like(hid_hit)
    row_hit = vis_hit | own_hit | obs_hit | hid_hit | hidden_slot_hit

    exposed = []
    for ci in idx_set:
        neg_code = -(ci + 2)
        if (
            bool((c_idx == ci).any())
            or bool((c_idx == neg_code).any())
            or bool((tensors["own_deck_bag"][:, ci] > 0).any())
            or bool((tensors["obs_opp_bag"][:, ci] > 0).any())
            or bool((tensors["true_opp_hid_bag"][:, ci] > 0).any())
            or (slots is not None and bool((slots == ci).any()))
        ):
            exposed.append(ci)

    core_exposures = []
    owner = tensors["entity_feats"][:, :, 1] if held_out_cores else None
    for core in held_out_cores:
        if len(set(core)) < 2:
            raise ValueError("A held-out core requires at least two distinct cards")
        indices = torch.tensor(core, dtype=torch.long)
        matches = (c_idx.unsqueeze(-1) == indices) | (c_idx.unsqueeze(-1) == -2 - indices)
        ours = (tensors["own_deck_bag"][:, indices] > 0) | (matches & (owner >= 0).unsqueeze(-1)).any(dim=1)
        foe_visible = (owner <= 0) | (tensors["entity_feats"][:, :, 0] == 5)
        foe = ((tensors["obs_opp_bag"][:, indices] > 0) | (tensors["true_opp_hid_bag"][:, indices] > 0)
               | (matches & foe_visible.unsqueeze(-1)).any(dim=1))
        if slots is not None:
            foe |= (slots.unsqueeze(-1) == indices).any(dim=1)
        core_hit = ours.all(dim=1) | foe.all(dim=1)
        core_exposures.append({"indices": list(core), "rows": int(core_hit.sum())})
        row_hit |= core_hit

    return {
        "heldOutCount": len(idx_set),
        "exposedIndices": exposed,
        "exposedRows": int(row_hit.sum().item()),
        "coreExposures": core_exposures,
        "clean": not bool(row_hit.any()),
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

    groups: Dict[Tuple[int, int, int, int], List[int]] = defaultdict(list)
    ep_np = episode_ids.cpu().numpy()
    pl_np = players.cpu().numpy()
    fi_np = file_indices.cpu().numpy() if file_indices is not None else np.zeros(n, dtype=np.int64)
    rn_np = run_ids.cpu().numpy() if run_ids is not None else np.zeros(n, dtype=np.int64)
    tn_np = turns.cpu().numpy() if turns is not None else None
    si_np = step_indices.cpu().numpy() if step_indices is not None else None
    on_np = is_online.cpu().numpy().astype(bool) if is_online is not None else np.ones(n, dtype=bool)
    ok_np = outcome_valid.cpu().numpy().astype(bool)

    for i in range(n):
        if not on_np[i]:
            continue
        groups[(int(fi_np[i]), int(rn_np[i]), int(ep_np[i]), int(pl_np[i]))].append(i)

    v_np = old_v.cpu().numpy()
    r_np = terminal_rewards.cpu().numpy()

    for _, idxs in groups.items():
        if not idxs:
            continue
        if si_np is not None and len(idxs) > 1:
            idxs.sort(key=lambda idx: (int(si_np[idx]), idx))
        if not ok_np[idxs[-1]]:
            continue
        gae = 0.0
        t_len = len(idxs)
        for pos in range(t_len - 1, -1, -1):
            cur = idxs[pos]
            is_last = pos == t_len - 1
            reward = float(r_np[cur]) if is_last else 0.0
            next_v = 0.0 if is_last else float(v_np[idxs[pos + 1]])
            same_turn = not is_last and tn_np is not None and tn_np[idxs[pos + 1]] == tn_np[cur]
            if not same_turn:
                step_gamma = gamma
            else:
                step_gamma = 1.0
            if same_turn:
                step_lambda = float(intra_turn_lambda) if intra_turn_lambda is not None else (1.0 if lambda_per_turn else gae_lambda)
            else:
                step_lambda = gae_lambda
            delta = reward + step_gamma * next_v - float(v_np[cur])
            gae = delta + step_gamma * step_lambda * gae
            adv[cur] = gae
            ret[cur] = gae + float(v_np[cur])

    norm_mask = outcome_valid.bool() & (is_online.bool() if is_online is not None else torch.ones(n, dtype=torch.bool))
    # 236.md 3.4 修复：当提供 phase_flags 且某阶段样本数 >= 32 时按阶段分别 Z-score 标准化，避免换牌/抉择梯度被主阶段淹没
    if phase_flags is not None and norm_mask.sum() > 1:
        pf_cpu = phase_flags.cpu()
        handled = torch.zeros(n, dtype=torch.bool)
        for ph in (0, 1, 2):
            pm = norm_mask & (pf_cpu == ph)
            if int(pm.sum()) >= 32:
                adv[pm] = (adv[pm] - adv[pm].mean()) / adv[pm].std().clamp_min(1e-6)
                handled |= pm
        rem = norm_mask & (~handled)
        if int(rem.sum()) > 1:
            adv[rem] = (adv[rem] - adv[rem].mean()) / adv[rem].std().clamp_min(1e-6)
    elif norm_mask.sum() > 1:
        mean_a = adv[norm_mask].mean()
        std_a = adv[norm_mask].std().clamp_min(1e-6)
        adv[norm_mask] = (adv[norm_mask] - mean_a) / std_a
    return adv, ret


@torch.no_grad()
def compute_privileged_values(
    model: ReshadowOmegaModel,
    tensors: dict,
    device: torch.device,
    batch_size: int = 128,
    zero_shot_mask: Optional[torch.Tensor] = None,
) -> torch.Tensor:
    """用冻结模型的特权 Critic（含对手真实暗牌袋）计算低方差基线价值 V_priv，用于 Asymmetric Actor-Critic GAE。"""
    model.eval()
    n = len(tensors["old_v"])
    v_priv = tensors["old_v"].clone().float()
    online_idx = torch.nonzero(tensors["is_online"], as_tuple=False).squeeze(-1)
    if online_idx.numel() == 0:
        return v_priv
    for start in range(0, int(online_idx.numel()), batch_size):
        sub = online_idx[start : start + batch_size]
        b = {k: v[sub].to(device) for k, v in tensors.items()}
        model(
            b["card_indices"], b["pad_mask"], b["entity_feats"],
            b["own_deck_bag"], b["obs_opp_bag"], b["opp_clan_idx"],
            b["act_kinds"], b["act_src"], b["act_dst"], b["act_feats"],
            b["legal_mask"], training_mode=True, apply_id_dropout=False,
            zero_shot_mask=zero_shot_mask,
        )
        priv_logits = model.compute_privileged_wdl(b["true_opp_hid_bag"], b.get("true_slot_cards"))
        priv_probs = F.softmax(priv_logits.float(), dim=-1)
        ws = (priv_probs[:, 2] + 0.5 * priv_probs[:, 1]).cpu()
        if bool(torch.isfinite(ws).all()):
            v_priv[sub] = ws
    return v_priv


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


def forward_paged_decision(model, pages, **forward_options):
    """Score one complete action set. Trajectory pages share a single state."""
    mask = pages["legal_mask"].reshape(1, -1)
    return model(
        pages["card_indices"][:1], pages["pad_mask"][:1], pages["entity_feats"][:1],
        pages["own_deck_bag"][:1], pages["obs_opp_bag"][:1], pages["opp_clan_idx"][:1],
        pages["act_kinds"].reshape(1, -1), pages["act_src"].reshape(1, -1),
        pages["act_dst"].reshape(1, -1),
        pages["act_feats"].reshape(1, -1, pages["act_feats"].shape[-1]),
        mask, **forward_options,
    )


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


def prefix_policy_logits(model, pages, order, positions, phase, maximum, **options):
    """Score each recorded choice using only the selections already made at that point.
    236.md 3.5 优化：仅运行 1 次 encode_state 信念网 + Transformer 主干，所有前缀步共享 x 批量通过 score_actions 打分。
    """
    features = pages["act_feats"].reshape(1, -1, ACT_FEAT_DIM).expand(len(positions), -1, -1).clone()
    ranks = order[positions, None]
    prior = torch.where((order > 0) & (order < ranks), order, 0).float()
    capacity = positions.numel() if phase == 1 else maximum
    legal = pages["legal_mask"].reshape(1, -1).expand(len(positions), -1)
    features[:, :, 8] = prior / capacity
    features[:, :, 9] = ((ranks.float() - 1) / capacity) * legal
    size = len(positions)
    actions = [pages[k].reshape(1, -1).expand(size, -1) for k in ("act_kinds", "act_src", "act_dst")]
    if hasattr(model, "encode_state") and hasattr(model, "score_actions"):
        state_single = [pages[k][:1] for k in
                        ("card_indices", "pad_mask", "entity_feats", "own_deck_bag", "obs_opp_bag", "opp_clan_idx")]
        x_single = model.encode_state(*state_single, **options)[0]
        return model.score_actions(x_single.expand(size, -1, -1), *actions, features, legal)[0]
    state = [pages[k][:1].expand(size, *pages[k].shape[1:]) for k in
             ("card_indices", "pad_mask", "entity_feats", "own_deck_bag", "obs_opp_bag", "opp_clan_idx")]
    return model(*state, *actions, features, legal, **options)[0]


def decision_policy_stats(logits, reference, mask, positions, temperature):
    log_dist = F.log_softmax((logits.float() / temperature).masked_fill(~mask, -1e9), dim=-1)
    chosen_logp = log_dist.gather(1, positions[:, None]).sum()
    if reference is None:
        return chosen_logp, None, None
    prob = log_dist.exp().masked_fill(~mask, 0.0)
    ref_log_dist = F.log_softmax((reference.float() / temperature).masked_fill(~mask, -1e9), dim=-1)
    safe_log_dist = log_dist.masked_fill(~mask, 0.0)
    # 235.md 维度4 修复：多选决策（如 3~4 步换牌/双选）按 1/k 归一化熵与 KL，避免其熵正则与磁铁 KL 权重被放大 k 倍
    inv_k = 1.0 / max(1, int(positions.numel()))
    entropy = -(prob * safe_log_dist).sum() * inv_k
    kl = (prob * (log_dist - ref_log_dist).masked_fill(~mask, 0.0)).sum() * inv_k
    return chosen_logp, entropy, kl


@torch.no_grad()
def verify_ppo_ratio_unity(
    model: ReshadowOmegaModel,
    tensors: dict,
    device: torch.device,
    batch_size: int = 128,
    zero_shot_mask: Optional[torch.Tensor] = None,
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

    single_rows = []
    special_rows = []
    multipage_count = 0
    structured = (tensors["selection_order"] != 0).any(dim=-1) if "selection_order" in tensors else None
    for r in online_idx.tolist():
        multi = has_pages and int(tensors["page_count"][r]) > 1
        multipage_count += int(multi)
        if multi or (structured is not None and structured[r]):
            special_rows.append(r)
        else:
            single_rows.append(r)

    ratio_sum = 0.0
    max_err = 0.0
    phase_stats = defaultdict(lambda: [0, 0., 0])

    def track(phases, ratios, log_ratios):
        for phase in torch.unique(phases).tolist():
            selected = phases == phase
            ratio = ratios[selected]
            values = phase_stats[int(phase)]
            values[0] += len(ratio)
            values[1] += float(((ratio - 1) - log_ratios[selected]).sum())
            values[2] += int(((ratio - 1).abs() > .2).sum())
    total = int(online_idx.numel())

    # 1) 单页快速批处理路径
    if single_rows:
        single_t = torch.tensor(single_rows, dtype=torch.long)
        for start in range(0, len(single_rows), batch_size):
            sub = single_t[start : start + batch_size]
            b = {k: v[sub].to(device) for k, v in tensors.items()}
            pol_logits, _, _, _, _, _, _ = model(
                b["card_indices"], b["pad_mask"], b["entity_feats"],
                b["own_deck_bag"], b["obs_opp_bag"], b["opp_clan_idx"],
                b["act_kinds"], b["act_src"], b["act_dst"], b["act_feats"],
                b["legal_mask"], training_mode=False, apply_id_dropout=False,
                zero_shot_mask=zero_shot_mask,
            )
            if not bool(torch.isfinite(pol_logits).all()):
                raise RuntimeError("verify_ppo_ratio_unity: non-finite policy logits encountered on single-page batch")
            temp = b["sampling_temperature"].clamp_min(1e-4).unsqueeze(-1) if has_temp else 1.0
            scaled = (pol_logits.float() / temp).masked_fill(~b["legal_mask"], -1e9)
            logp = F.log_softmax(scaled, dim=-1).gather(1, b["chosen_local"].clamp(0, MAX_ACTIONS - 1).unsqueeze(-1)).squeeze(-1)
            log_ratios = (logp - b["old_logp"]).clamp(-10.0, 10.0)
            ratios = torch.exp(log_ratios)
            track(b["phase_flag"], ratios, log_ratios)
            if not bool(torch.isfinite(ratios).all()):
                raise RuntimeError("verify_ppo_ratio_unity: non-finite PPO ratios encountered on single-page batch")
            ratio_sum += float(ratios.sum().cpu())
            batch_max_err = float((ratios - 1.0).abs().max().cpu())
            if not np.isfinite(batch_max_err):
                raise RuntimeError("verify_ppo_ratio_unity: non-finite maxAbsRatioErr")
            max_err = max(max_err, batch_max_err)

    # Full-catalog and structured decisions use one policy forward per decision.
    for r in special_rows:
        key = (int(tensors["file_idx"][r]), int(tensors["decision_id"][r]))
        group_rows = multi_groups.get(key, [r])
        sub = torch.tensor(group_rows, dtype=torch.long)
        b = {k: v[sub].to(device) for k, v in tensors.items()}
        pol_logits, _, _, _, _, _, _ = forward_paged_decision(
            model, b, training_mode=False, apply_id_dropout=False,
            zero_shot_mask=zero_shot_mask,
        )
        if not bool(torch.isfinite(pol_logits).all()):
            raise RuntimeError(f"verify_ppo_ratio_unity: non-finite policy logits on multi-page row {r}")
        temp_val = float(tensors["sampling_temperature"][r].clamp_min(1e-4)) if has_temp else 1.0
        pos_in_group = group_rows.index(r)
        global_chosen = pos_in_group * MAX_ACTIONS + int(tensors["chosen_local"][r])
        order = b["selection_order"].flatten() if structured is not None and structured[r] else None
        mask, selected = decision_action_support(
            b["legal_mask"].flatten(), b["act_kinds"].flatten(), order,
            int(tensors["phase_flag"][r]), int(tensors["min_selections"][r]) if order is not None else 0,
            torch.tensor(global_chosen, device=device),
        )
        if order is not None and "prefix_conditioned" in b and bool(b["prefix_conditioned"][0]):
            pol_logits = prefix_policy_logits(model, b, order, selected, int(b["phase_flag"][0]),
                int(b["max_selections"][0]), training_mode=False, zero_shot_mask=zero_shot_mask)
        value, _, _ = decision_policy_stats(pol_logits, None, mask, selected, temp_val)
        new_lp = float(value.cpu())
        old_lp = float(tensors["old_logp"][r])
        log_ratio = float(np.clip(new_lp - old_lp, -10.0, 10.0))
        ratio_val = float(np.exp(log_ratio))
        track(tensors["phase_flag"][r:r + 1], torch.tensor([ratio_val]), torch.tensor([log_ratio]))
        if not np.isfinite(ratio_val):
            raise RuntimeError(f"verify_ppo_ratio_unity: non-finite ratio on multi-page row {r}")
        ratio_sum += ratio_val
        max_err = max(max_err, abs(ratio_val - 1.0))

    return {
        "count": total,
        "meanRatio": ratio_sum / max(1, total),
        "maxAbsRatioErr": max_err,
        "multiPageCount": multipage_count,
        "approxKl": sum(item[1] for item in phase_stats.values()) / max(1, total),
        "byPhase": {phase: {"count": count, "approxKl": kl / count, "clipFractionAtPointTwo": clip / count}
                    for phase, (count, kl, clip) in phase_stats.items()},

    }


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
    id_residual_l2_coef: float = 1e-4,
    slot_belief_coef: float = 0.15,
    belief_count_coef: float = 0.05,
    td_wdl_alpha: float = 0.6,
    scaler: Optional[torch.amp.GradScaler] = None,
) -> dict:
    """
    执行一轮纯在线 PPO + R-NaD EMA 磁体 + 公开/特权混合 TD(λ)-WDL Critic + Masked BCE 信念训练。
    """
    model.train()
    base_lrs_adam = [float(pg["lr"]) for pg in optimizer.adam.param_groups]
    base_lrs_muon = [float(pg["lr"]) for pg in optimizer.muon.param_groups] if optimizer.muon is not None else []
    has_temp = "sampling_temperature" in tensors
    has_aux_valid = "aux_valid_mask" in tensors
    has_pages = "page_count" in tensors
    multi_groups = _build_multipage_groups(tensors)
    structured = (tensors["selection_order"] != 0).any(dim=-1) if "selection_order" in tensors else None

    # 过滤掉仅作为多页兄弟辅助的 page（chosen_local < 0 且 page_count > 1），主循环按决策行采样
    if has_pages:
        train_indices = torch.nonzero(
            (tensors["page_count"] <= 1) | tensors["is_online"],
            as_tuple=False,
        ).squeeze(-1)
    else:
        train_indices = torch.arange(len(advantages), dtype=torch.long)

    # 232.md 维度4 P1 修复：Confident Subsampling 仅作用于策略权重并乘 1/keep_prob IS 校正，
    # 绝不截断 WDL / 特权 Critic / 信念头样本，保证价值头校准无偏
    pol_is_weight_all = torch.ones(len(advantages), dtype=torch.float32)
    if confident_keep_prob < 1.0 and int(train_indices.numel()) > 0:
        kp = max(1e-3, float(confident_keep_prob))
        old_p = torch.exp(tensors["old_logp"][train_indices].clamp(-20.0, 0.0))
        phase_f = tensors["entity_feats"][train_indices, 0, 24]
        own_hp = tensors["entity_feats"][train_indices, 0, 3]
        foe_hp = tensors["entity_feats"][train_indices, 0, 4]
        is_exempt = (phase_f > 0.1) | (own_hp <= 0.5) | (foe_hp <= 0.5) | (~tensors["is_online"][train_indices])
        if has_pages:
            is_exempt = is_exempt | (tensors["page_count"][train_indices] > 1)
        is_easy_conf = (old_p > float(confident_prob_thresh)) & (~is_exempt)
        sampled_keep = torch.rand(len(train_indices)) < kp
        # 保留的高置信步乘以 1/kp 重要性权重，被跳过的步仅将策略权重置 0
        sub_w = torch.where(is_easy_conf, torch.where(sampled_keep, torch.full_like(old_p, 1.0 / kp), torch.zeros_like(old_p)), torch.ones_like(old_p))
        pol_is_weight_all[train_indices] = sub_w

    n = int(train_indices.numel())
    perm = train_indices[torch.randperm(n)]
    totals = defaultdict(float)
    batches = 0
    ema_kl_val = 0.0
    brake_cooldown = 0
    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    use_scaler = use_amp and amp_dtype == torch.float16
    if scaler is None:
        scaler = torch.amp.GradScaler("cuda", enabled=use_scaler)

    for start in range(0, n, batch_size):
        idx = perm[start : start + batch_size]
        b = {k: v[idx].to(device, non_blocking=use_amp) for k, v in tensors.items()}
        adv_b = advantages[idx].to(device, non_blocking=use_amp)
        ret_b = returns[idx].to(device, non_blocking=use_amp) if returns is not None else None

        legal_mask = b["legal_mask"]
        with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            pol_logits, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits, aux_preds = model(
                b["card_indices"],
                b["pad_mask"],
                b["entity_feats"],
                b["own_deck_bag"],
                b["obs_opp_bag"],
                b["opp_clan_idx"],
                b["act_kinds"],
                b["act_src"],
                b["act_dst"],
                b["act_feats"],
                legal_mask,
                training_mode=True,
                apply_id_dropout=False,
                zero_shot_mask=zero_shot_mask,
            )
            if not (bool(torch.isfinite(pol_logits).all()) and bool(torch.isfinite(wdl_logits).all())):
                raise RuntimeError("ppo_train_epoch: non-finite model forward logits encountered")

            # 1. 纯在线 PPO 比率、熵与 EMA KL（按 sampling_temperature 与全决策跨页严格对齐）
            temp = b["sampling_temperature"].clamp_min(1e-4).unsqueeze(-1) if has_temp else 1.0
            masked_logits = (pol_logits.float() / temp).masked_fill(~legal_mask, -1e9)
            log_probs = F.log_softmax(masked_logits, dim=-1)
            probs = F.softmax(masked_logits, dim=-1).masked_fill(~legal_mask, 0.0)
            safe_chosen = b["chosen_local"].clamp(0, MAX_ACTIONS - 1)
            new_logp = log_probs.gather(1, safe_chosen.unsqueeze(-1)).squeeze(-1)
            entropy = -(probs * log_probs.masked_fill(~legal_mask, 0.0)).sum(dim=-1)

            with torch.no_grad():
                ema_logits, _, _, _, _, _, _ = ema.shadow(
                    b["card_indices"],
                    b["pad_mask"],
                    b["entity_feats"],
                    b["own_deck_bag"],
                    b["obs_opp_bag"],
                    b["opp_clan_idx"],
                    b["act_kinds"],
                    b["act_src"],
                    b["act_dst"],
                    b["act_feats"],
                    legal_mask,
                    training_mode=False,
                    zero_shot_mask=zero_shot_mask,
                )
                ema_logp = F.log_softmax((ema_logits.float() / temp).masked_fill(~legal_mask, -1e9), dim=-1)
            kl_per_step = (probs * (log_probs - ema_logp).masked_fill(~legal_mask, 0.0)).sum(dim=-1)

            special = torch.zeros(len(idx), dtype=torch.bool)
            if has_pages:
                special |= tensors["page_count"][idx] > 1
            if structured is not None:
                special |= structured[idx]
            special &= tensors["is_online"][idx]
            if special.any():
                saved_state_sum = model._last_state_sum
                saved_full_emb = model._last_full_emb
                saved_x_cls = model._last_x_cls
                new_logp_list = list(new_logp.unbind(0))
                entropy_list = list(entropy.unbind(0))
                kl_list = list(kl_per_step.unbind(0))
                for local_b_i in special.nonzero(as_tuple=True)[0].tolist():
                    orig_r = int(idx[local_b_i])
                    if has_pages and int(tensors["page_count"][orig_r]) > 1:
                        key = (int(tensors["file_idx"][orig_r]), int(tensors["decision_id"][orig_r]))
                        g_rows = multi_groups.get(key, [orig_r])
                        sub_g = torch.tensor(g_rows, dtype=torch.long)
                        bg = {k: v[sub_g].to(device, non_blocking=use_amp) for k, v in tensors.items()}
                        gl, _, _, _, _, _, _ = forward_paged_decision(
                            model, bg, training_mode=False, apply_id_dropout=False,
                            zero_shot_mask=zero_shot_mask,
                        )
                        with torch.no_grad():
                            gl_ema, _, _, _, _, _, _ = forward_paged_decision(
                                ema.shadow, bg, training_mode=False,
                                zero_shot_mask=zero_shot_mask,
                            )
                        g_chosen = g_rows.index(orig_r) * MAX_ACTIONS + int(tensors["chosen_local"][orig_r])
                    else:
                        bg = {name: value[local_b_i] for name, value in b.items()}
                        gl, gl_ema = pol_logits[local_b_i], ema_logits[local_b_i]
                        g_chosen = int(tensors["chosen_local"][orig_r])
                    t_val = float(tensors["sampling_temperature"][orig_r].clamp_min(1e-4)) if has_temp else 1.0
                    order = bg["selection_order"].flatten() if structured is not None and structured[orig_r] else None
                    support, selected = decision_action_support(
                        bg["legal_mask"].flatten(), bg["act_kinds"].flatten(), order,
                        int(tensors["phase_flag"][orig_r]), int(tensors["min_selections"][orig_r]) if order is not None else 0,
                        torch.tensor(g_chosen, device=device),
                    )
                    if order is not None and "prefix_conditioned" in b and bool(b["prefix_conditioned"][local_b_i]):
                        pages = bg if bg["card_indices"].ndim == 2 else {key: value.unsqueeze(0) for key, value in bg.items()}
                        phase = int(tensors["phase_flag"][orig_r])
                        maximum = int(tensors["max_selections"][orig_r])
                        gl = prefix_policy_logits(model, pages, order, selected, phase, maximum,
                            training_mode=False, apply_id_dropout=False, zero_shot_mask=zero_shot_mask)
                        with torch.no_grad():
                            gl_ema = prefix_policy_logits(ema.shadow, pages, order, selected, phase, maximum,
                                training_mode=False, zero_shot_mask=zero_shot_mask)
                    new_logp_list[local_b_i], entropy_list[local_b_i], kl_list[local_b_i] = decision_policy_stats(
                        gl, gl_ema, support, selected, t_val,
                    )
                model._last_state_sum = saved_state_sum
                model._last_full_emb = saved_full_emb
                model._last_x_cls = saved_x_cls
                new_logp = torch.stack(new_logp_list, dim=0)
                entropy = torch.stack(entropy_list, dim=0)
                kl_per_step = torch.stack(kl_list, dim=0)

            online_f = (b["is_online"] & b["outcome_valid"]).float()
            pol_is_b = pol_is_weight_all[idx].to(device, non_blocking=use_amp)
            # 236.md 3.2 修复：使用冻结 old_v 计算基础可学习权重，并对低血量/斩杀线/高优势跳变/换牌抉择步强制保底 >= 1.0，杜绝 6.7x 衰减关键斩杀步
            if use_learnability_weight:
                w_learn = learnability_weights(b["old_v"].float().clamp(0.0, 1.0))
                own_hp = b["entity_feats"][:, 0, 3]
                foe_hp = b["entity_feats"][:, 0, 4]
                lethal_near = b["entity_feats"][:, 0, 38] >= 0.8
                critical_mask = (own_hp <= 0.4) | (foe_hp <= 0.4) | lethal_near | (adv_b.abs() > 1.0) | (b["phase_flag"] != 0)
                w_learn = torch.where(critical_mask, w_learn.clamp_min(1.0), w_learn)
            else:
                w_learn = torch.ones_like(online_f)
            base_step_w = online_f * w_learn
            step_w = base_step_w * pol_is_b
            step_denom = base_step_w.sum().clamp_min(1.0)
            # 232.md 维度4 P1 修复：R-NaD 磁体 KL 不受 learnability_weights 衰减，保持对全对局均匀锚定
            mag_denom = online_f.sum().clamp_min(1.0)

            ratio = torch.exp((new_logp - b["old_logp"]).clamp(-10.0, 10.0))
            surr1 = ratio * adv_b
            surr2 = ratio.clamp(1.0 - clip_eps, 1.0 + clip_eps) * adv_b
            ppo_loss = -(torch.minimum(surr1, surr2) * step_w).sum() / step_denom

            ent_loss = -(entropy * step_w).sum() / step_denom
            magnet_loss = (kl_per_step * online_f).sum() / mag_denom

            # 3. 公开 WDL 价值损失 + 不对称特权信息 Critic 损失（236.md 3.4：混合 TD(λ)-WDL 软目标降低前中期方差）
            valid_out = b["outcome_valid"].float()
            out_denom = valid_out.sum().clamp_min(1.0)
            wdl_lbl = b["wdl_label"].clamp(0, 2)
            alpha_term = float(max(0.0, min(1.0, td_wdl_alpha)))
            if alpha_term < 0.999 and ret_b is not None:
                term_oh = F.one_hot(wdl_lbl, num_classes=3).float()
                td_v = ret_b.clamp(0.0, 1.0)
                # 将标量 TD(λ) 回报映射为软 WDL（胜=td_v, 负=1-td_v，平局由终局项 anchor 保留）
                td_soft = torch.stack([1.0 - td_v, torch.zeros_like(td_v), td_v], dim=-1)
                use_td = (b["is_online"] & b["outcome_valid"]).float().unsqueeze(-1)
                wdl_soft_tgt = use_td * (alpha_term * term_oh + (1.0 - alpha_term) * td_soft) + (1.0 - use_td) * term_oh
                wdl_ce = -(wdl_soft_tgt * F.log_softmax(wdl_logits.float(), dim=-1)).sum(dim=-1)
            else:
                wdl_ce = F.cross_entropy(wdl_logits.float(), wdl_lbl, reduction="none")
            wdl_loss = (wdl_ce * valid_out).sum() / out_denom

            priv_wdl_logits = model.compute_privileged_wdl(b["true_opp_hid_bag"], b.get("true_slot_cards"))
            if alpha_term < 0.999 and ret_b is not None:
                priv_ce = -(wdl_soft_tgt * F.log_softmax(priv_wdl_logits.float(), dim=-1)).sum(dim=-1)
            else:
                priv_ce = F.cross_entropy(priv_wdl_logits.float(), wdl_lbl, reduction="none")
            priv_loss = (priv_ce * valid_out).sum() / out_denom

            # 4. KataGo 4 维 + HL-Gauss 分布辅助损失（229.md P1-3：按 aux_valid_mask 逐维屏蔽未知标签）
            aux_raw = F.smooth_l1_loss(aux_preds.float(), b["aux_targets"], reduction="none")
            if has_aux_valid:
                aux_v = b["aux_valid_mask"].float() * valid_out.unsqueeze(-1)
            else:
                aux_v = valid_out.unsqueeze(-1).expand_as(aux_raw)
            aux_denom = aux_v.sum().clamp_min(1.0)
            aux_loss = (aux_raw * aux_v).sum() / aux_denom

            margin_logits, rem_logits = model.compute_hl_gauss_logits()
            life_margin_tgt = hl_gauss_targets(b["aux_targets"][:, 1] + b["aux_targets"][:, 2], -1.5, 1.5, 15)
            rem_turns_tgt = hl_gauss_targets(b["aux_targets"][:, 3], 0.0, 1.5, 15)
            margin_ce = -(life_margin_tgt * F.log_softmax(margin_logits.float(), dim=-1)).sum(dim=-1)
            rem_ce = -(rem_turns_tgt * F.log_softmax(rem_logits.float(), dim=-1)).sum(dim=-1)
            if has_aux_valid:
                margin_w = (b["aux_valid_mask"][:, 1] & b["aux_valid_mask"][:, 2]).float() * valid_out
                rem_w = b["aux_valid_mask"][:, 3].float() * valid_out
            else:
                margin_w = valid_out
                rem_w = valid_out
            hl_margin_loss = (margin_ce * margin_w).sum() / margin_w.sum().clamp_min(1.0) if float(margin_w.sum()) > 0 else margin_ce.new_tensor(0.0)
            hl_rem_loss = (rem_ce * rem_w).sum() / rem_w.sum().clamp_min(1.0) if float(rem_w.sum()) > 0 else rem_ce.new_tensor(0.0)
            hl_loss = hl_margin_loss + hl_rem_loss

            # 5. 信念网络后验损失（236.md 2.2a 修复：与课程训练统一为 Masked BCE-with-logits + 稀疏正类加权 pos_weight=2.0）
            opp_c = b["opp_clan_idx"].clamp(0, 7).unsqueeze(1)
            card_c = model.card_clan_idx.to(device=deck_posterior.device).unsqueeze(0)
            clan_ok = (opp_c == 0) | (card_c == 0) | (card_c == opp_c)
            bel_valid_mask = (~model.card_is_token.to(device=deck_posterior.device).unsqueeze(0)) & clan_ok & (b["obs_opp_bag"] < 3.0)
            if zero_shot_mask is not None:
                bel_valid_mask = bel_valid_mask & (~zero_shot_mask.to(device=deck_posterior.device, dtype=torch.bool).unsqueeze(0))
            max_rem_b = (3.0 - b["obs_opp_bag"].float()).clamp(min=1e-4)
            target_frac_b = (b["true_opp_hid_bag"].float() / max_rem_b).clamp(0.0, 1.0)
            pos_w = torch.where(target_frac_b > 0.0, torch.full_like(target_frac_b, 2.0), torch.ones_like(target_frac_b))
            bel_elem = F.binary_cross_entropy_with_logits(
                deck_post_logits.float(),
                target_frac_b,
                reduction="none",
            ) * pos_w
            bel_m_f = bel_valid_mask.float()
            bel_loss = (bel_elem * bel_m_f).sum() / bel_m_f.sum().clamp_min(1.0)

            actual_count = (b["true_opp_hid_bag"] * bel_m_f).sum(dim=1)
            predicted_count = (deck_posterior.float() * bel_m_f).sum(dim=1)
            count_loss = F.smooth_l1_loss(predicted_count / 40., actual_count / 40.)
            slot_loss = deck_posterior.new_tensor(0., dtype=torch.float32)
            if slot_belief_coef > 0. and slot_logits is not None and "true_slot_cards" in b:
                slot_targets = b["true_slot_cards"]
                valid_slots = (slot_targets >= 0) & bel_valid_mask.gather(1, slot_targets.clamp_min(0))
                if valid_slots.any():
                    masked_slots = slot_logits.float().masked_fill(~bel_valid_mask.unsqueeze(1), -1e9)
                    slot_loss = F.cross_entropy(masked_slots[valid_slots], slot_targets[valid_slots])

            # 轻量 id_residual L2 正则（关闭 id_dropout 时抑制对已知卡 ID 的过拟合）
            id_reg_loss = (
                model.ast_enc.id_residual.float().pow(2).mean()
                if id_residual_l2_coef > 0.0
                else bel_loss.new_tensor(0.0)
            )

            loss = (
                ppo_loss
                + entropy_coef * ent_loss
                + magnet_kl_coef * magnet_loss
                + wdl_loss
                + priv_critic_coef * priv_loss
                + aux_coef * (aux_loss + 0.5 * hl_loss)
                + belief_coef * bel_loss
                + slot_belief_coef * slot_loss
                + belief_count_coef * count_loss
                + id_residual_l2_coef * id_reg_loss
            )

            with torch.no_grad():
                log_ratio = (new_logp - b["old_logp"]).clamp(-10.0, 10.0)
                approx_kl_b = (((ratio - 1.0) - log_ratio) * online_f).sum() / online_f.sum().clamp_min(1.0)
                clip_frac_b = (((ratio - 1.0).abs() > clip_eps).float() * online_f).sum() / online_f.sum().clamp_min(1.0)
                pred_v = wdl_probs.float()[:, 2] + 0.5 * wdl_probs.float()[:, 1]
                valid_b = b["outcome_valid"].bool()
                if int(valid_b.sum()) > 1:
                    y_true = b["terminal_reward"][valid_b].float()
                    y_pred = pred_v[valid_b]
                    var_y = y_true.var(unbiased=False)
                    ev_b = float((1.0 - (y_true - y_pred).var(unbiased=False) / var_y.clamp_min(1e-6)).clamp(-1.0, 1.0).cpu()) if float(var_y) > 1e-6 else 0.0
                else:
                    ev_b = 0.0

        optimizer.zero_grad()
        updated = True
        if use_scaler:
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer.adam)
            if optimizer.muon is not None:
                scaler.unscale_(optimizer.muon)
            if zero_shot_mask is not None and model.ast_enc.id_residual.grad is not None:
                zs_dev = zero_shot_mask.to(device=model.ast_enc.id_residual.device, dtype=torch.bool)
                model.ast_enc.id_residual.grad[zs_dev] = 0.0
            # 232.md 维度8 P0 修复：混合优化器原子有限性门控，防止 adam 与 muon 一个跳过、一个用脏梯度更新
            all_finite = all(
                bool(torch.isfinite(p.grad).all())
                for p in model.parameters()
                if p.grad is not None
            )
            if all_finite:
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
                scaler.step(optimizer.adam)
                if optimizer.muon is not None:
                    scaler.step(optimizer.muon)
            else:
                updated = False
            scaler.update()
        else:
            loss.backward()
            if zero_shot_mask is not None and model.ast_enc.id_residual.grad is not None:
                zs_dev = zero_shot_mask.to(device=model.ast_enc.id_residual.device, dtype=torch.bool)
                model.ast_enc.id_residual.grad[zs_dev] = 0.0
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
            optimizer.step()
        if zero_shot_mask is not None:
            zs_dev = zero_shot_mask.to(device=model.ast_enc.id_residual.device, dtype=torch.bool)
            with torch.no_grad():
                model.ast_enc.id_residual.data[zs_dev] = 0.0
        if updated:
            ema.update(model)
        else:
            totals["skipped_updates"] += 1

        totals["loss"] += float(loss.detach().cpu())
        totals["ppo"] += float(ppo_loss.detach().cpu())
        totals["entropy"] += float((-ent_loss).detach().cpu())
        totals["magnet_kl"] += float(magnet_loss.detach().cpu())
        totals["wdl"] += float(wdl_loss.detach().cpu())
        totals["priv_wdl"] += float(priv_loss.detach().cpu())
        totals["aux"] += float(aux_loss.detach().cpu())
        totals["hl_gauss"] += float(hl_loss.detach().cpu())
        totals["belief"] += float(bel_loss.detach().cpu())
        totals["belief_slots"] += float(slot_loss.detach().cpu())
        totals["belief_count"] += float(count_loss.detach().cpu())
        totals["approx_kl"] += float(approx_kl_b.detach().cpu())
        totals["clip_frac"] += float(clip_frac_b.detach().cpu())
        totals["explained_variance"] += ev_b
        batches += 1

        # 236.md 6.2 修复：双向自适应 KL-LR 调控（KL 过高压降 LR，KL 持续偏低则温和回升至基准 LR，防止锁死在极小值）
        cur_kl = float(approx_kl_b.detach().cpu())
        ema_kl_val = cur_kl if batches == 1 else (0.7 * ema_kl_val + 0.3 * cur_kl)
        if brake_cooldown > 0:
            brake_cooldown -= 1
        if kl_lr_target is not None and kl_lr_target > 0.0 and brake_cooldown == 0:
            if ema_kl_val > float(kl_lr_target):
                for opt_part in (optimizer.adam, optimizer.muon):
                    if opt_part is not None:
                        for pg in opt_part.param_groups:
                            pg["lr"] = max(1e-6, float(pg["lr"]) * 0.7)
                totals["lr_braked"] = totals.get("lr_braked", 0.0) + 1.0
                brake_cooldown = 8
            elif ema_kl_val < 0.35 * float(kl_lr_target):
                for pg, base_lr in zip(optimizer.adam.param_groups, base_lrs_adam):
                    pg["lr"] = min(base_lr, float(pg["lr"]) * 1.05)
                if optimizer.muon is not None:
                    for pg, base_lr in zip(optimizer.muon.param_groups, base_lrs_muon):
                        pg["lr"] = min(base_lr, float(pg["lr"]) * 1.05)
                brake_cooldown = 8

        mean_kl = totals["approx_kl"] / batches
        if target_kl is not None and target_kl > 0.0 and mean_kl > float(target_kl):
            totals["early_stopped"] = float(batches)
            break

    out_stats = {k: v / max(1, batches) for k, v in totals.items() if k not in ("early_stopped", "lr_braked")}
    out_stats["early_stopped"] = "early_stopped" in totals
    out_stats["lr_braked"] = int(totals.get("lr_braked", 0.0))
    out_stats["skipped_updates"] = int(totals.get("skipped_updates", 0.0))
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
    return ({key: value[~validation] for key, value in tensors.items()},
            {key: value[validation] for key, value in tensors.items()})


def summarize_advantage(tensors, baseline, advantages):
    result = {}
    for phase in torch.unique(tensors["phase_flag"]).tolist():
        mask = tensors["is_online"] & (tensors["phase_flag"] == phase)
        if not mask.any():
            continue
        reward = tensors["terminal_reward"][mask]
        residual = reward - baseline[mask]
        variance = float(reward.var(unbiased=False))
        advantage = advantages[mask]
        result[int(phase)] = {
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

    device = torch.device("cuda" if torch.cuda.is_available() and cfg.get("useCuda", True) else "cpu")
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
    )
    if dataset["online_steps"] == 0:
        raise RuntimeError("OTRAJ contains zero valid online steps for PPO training.")

    t = dataset["tensors"]

    # 零样本留出卡隔离与暴露审计（229.md P1-2）
    held_out_ids = cfg.get("heldOutCardIds", [])
    held_out_indices = resolve_held_out_card_indices(ast_bank, held_out_ids)
    held_out_cores = [resolve_held_out_card_indices(ast_bank, core) for core in cfg.get("heldOutCoreCombinations", [])]
    exposure_audit = audit_zero_shot_exposure(t, held_out_indices, held_out_cores)
    zero_shot_mask = None
    if held_out_indices:
        zero_shot_mask = torch.zeros(model.num_cards, dtype=torch.bool)
        zero_shot_mask[held_out_indices] = True
    if bool(cfg.get("enforceZeroShotIsolation", True)) and not exposure_audit["clean"]:
        raise ValueError(f"Zero-shot holdout isolation violated in PPO trajectories: {exposure_audit}")

    # 阻塞式冻结策略概率回放门禁（与 C# NativeSimdInferencer 共享同一 zero_shot_mask 候选集）
    pre_ratio_check = verify_ppo_ratio_unity(model, t, device, zero_shot_mask=zero_shot_mask)
    ratio_tol = float(cfg.get("ratioTol", 1e-2))
    if bool(cfg.get("enforceRatioGate", True)):
        if not (np.isfinite(pre_ratio_check["meanRatio"]) and np.isfinite(pre_ratio_check["maxAbsRatioErr"])):
            raise RuntimeError(f"Pre-training PPO ratio unity gate FAILED: non-finite stats {pre_ratio_check}")
        if pre_ratio_check["maxAbsRatioErr"] > ratio_tol:
            raise RuntimeError(
                f"Pre-training PPO ratio unity gate FAILED: maxAbsRatioErr={pre_ratio_check['maxAbsRatioErr']:.6f} "
                f"> tol={ratio_tol:.6f} (meanRatio={pre_ratio_check['meanRatio']:.6f}, count={pre_ratio_check['count']})"
            )

    # 231.md 维度4：优先使用特权 Critic 低方差基线 V_priv + 按回合折扣（Turn-based Discounting）计算 GAE
    t, validation = split_validation_rollouts(t, float(cfg.get("validationFraction", 0.)), seed + 1)
    baseline_mode = cfg.get("advantageBaseline", "privileged" if cfg.get("usePrivilegedGae", True) else "public")
    if baseline_mode not in ("privileged", "public", "monte-carlo"):
        raise ValueError("advantageBaseline must be privileged, public or monte-carlo")
    compare = bool(cfg.get("compareGaeBaselines", False))
    baselines = {"public": t["old_v"], "monte-carlo": torch.zeros_like(t["old_v"])}
    if baseline_mode == "privileged" or compare:
        baselines["privileged"] = compute_privileged_values(model, t, device, zero_shot_mask=zero_shot_mask)

    def advantages_for(mode):
        return compute_gae_advantages(
            t["episode_id"], t["player"], baselines[mode], t["terminal_reward"], t["outcome_valid"],
            is_online=t["is_online"], gamma=float(cfg.get("gamma", 1.0)),
            gae_lambda=1. if mode == "monte-carlo" else float(cfg.get("gaeLambda", 0.95)),
            file_indices=t["file_idx"], run_ids=t["run_id"],
            turns=t["turn"] if cfg.get("turnBasedDiscount", True) else None,
            step_indices=t["step_index"], lambda_per_turn=bool(cfg.get("lambdaPerTurn", True)),
            intra_turn_lambda=float(cfg.get("intraTurnLambda", 0.85)) if cfg.get("intraTurnLambda", 0.85) is not None else None,
            phase_flags=t["phase_flag"] if bool(cfg.get("perPhaseAdvantageNorm", True)) else None)

    adv, ret = advantages_for(baseline_mode)
    baseline_stats = {mode: summarize_advantage(t, baselines[mode], adv if mode == baseline_mode else advantages_for(mode)[0])
                      for mode in (baselines if compare else [baseline_mode])}

    opt = HybridMuonAdamW(
        model,
        lr_adam=float(cfg.get("lrAdam", 3e-4)),
        lr_muon=float(cfg.get("lrMuon", 4e-3)),
        weight_decay=float(cfg.get("weightDecay", 1e-2)),
    )
    # 236.md 3.1 修复：支持跨轮持久化 Optimizer + 慢速 R-NaD EMA 磁体状态，避免每轮重置丢失 Muon 动量与吞掉 60% 更新
    ema = ModelEma(
        model,
        decay=float(cfg.get("emaDecay", 0.997)),
        warmup_steps=int(cfg.get("emaWarmupSteps", 0)),
    )
    trainer_state_path = cfg.get("trainerStatePath")
    if trainer_state_path and os.path.isfile(trainer_state_path):
        saved_tr = torch.load(trainer_state_path, map_location=device, weights_only=False)
        if isinstance(saved_tr, dict):
            if "optimizer" in saved_tr:
                try:
                    opt.load_state_dict(saved_tr["optimizer"])
                except Exception as exc:
                    print(f"[ppo-v2] trainerState optimizer load skipped (shape/group changed): {exc}")
            if "ema" in saved_tr:
                try:
                    ema.shadow.load_state_dict(saved_tr["ema"], strict=False)
                    ema.num_updates = int(saved_tr.get("ema_updates", ema.num_updates))
                except Exception as exc:
                    print(f"[ppo-v2] trainerState ema load skipped: {exc}")

    epochs = int(cfg.get("epochs", 2))
    target_kl = cfg.get("targetKl", 0.05)
    history = []
    kl_lr_target = cfg.get("klLrTarget", 0.02)
    confident_prob_thresh = float(cfg.get("confidentProbThresh", 0.92))
    confident_keep_prob = float(cfg.get("confidentKeepProb", 1.0))
    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    shared_scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))
    for ep in range(epochs):
        stats = ppo_train_epoch(
            model, ema, opt, t, adv, ret, device,
            batch_size=int(cfg.get("batchSize", 64)),
            clip_eps=float(cfg.get("clipEps", 0.2)),
            entropy_coef=float(cfg.get("entropyCoef", 0.01)),
            magnet_kl_coef=float(cfg.get("magnetKlCoef", 0.05)),
            priv_critic_coef=float(cfg.get("privCriticCoef", 0.5)),
            aux_coef=float(cfg.get("auxCoef", 0.2)),
            belief_coef=float(cfg.get("beliefCoef", 0.25)),
            slot_belief_coef=float(cfg.get("slotBeliefCoef", 0.15)),
            belief_count_coef=float(cfg.get("beliefCountCoef", 0.05)),
            td_wdl_alpha=float(cfg.get("tdWdlAlpha", 0.6)),
            use_learnability_weight=bool(cfg.get("useLearnabilityWeight", True)),
            zero_shot_mask=zero_shot_mask,
            target_kl=float(target_kl) if target_kl is not None else None,
            kl_lr_target=float(kl_lr_target) if kl_lr_target is not None else None,
            confident_prob_thresh=confident_prob_thresh,
            confident_keep_prob=confident_keep_prob,
            id_residual_l2_coef=float(cfg.get("idResidualL2Coef", 1e-4)),
            scaler=shared_scaler,
        )
        history.append(stats)
        print(
            f"[ppo-v2] epoch={ep+1}/{epochs} loss={stats['loss']:.4f} ppo={stats['ppo']:.4f} "
            f"wdl={stats['wdl']:.4f} priv={stats['priv_wdl']:.4f} kl={stats['magnet_kl']:.4f} "
            f"approx_kl={stats['approx_kl']:.4f} clip={stats['clip_frac']:.3f} ev={stats['explained_variance']:.3f}"
        )
        if stats.get("early_stopped"):
            print(f"[ppo-v2] early stop triggered at epoch {ep+1} (approx_kl > target_kl={target_kl})")
            break

    validation_stats = None
    if validation is not None:
        validation_stats = {
            "learner": verify_ppo_ratio_unity(model, validation, device, zero_shot_mask=zero_shot_mask),
            "ema": verify_ppo_ratio_unity(ema.shadow, validation, device, zero_shot_mask=zero_shot_mask),
        }
    for name, p in list(model.named_parameters()) + list(ema.shadow.named_parameters()):
        if not bool(torch.isfinite(p).all()):
            raise RuntimeError(f"Non-finite parameter detected before saving checkpoint: {name}")

    out_dir = cfg["outDir"]
    os.makedirs(out_dir, exist_ok=True)
    raw_pt = os.path.join(out_dir, "policy_v2_raw.pt")
    raw_rnet = os.path.join(out_dir, "policy_v2_raw.rnet")
    ema_pt = os.path.join(out_dir, "policy_v2_ema.pt")
    ema_rnet = os.path.join(out_dir, "policy_v2_ema.rnet")
    torch.save(model.state_dict(), raw_pt)
    model.export_rnet(raw_rnet, zero_shot_mask=zero_shot_mask)
    torch.save(ema.shadow.state_dict(), ema_pt)
    ema.shadow.export_rnet(ema_rnet, zero_shot_mask=zero_shot_mask)
    if trainer_state_path:
        os.makedirs(os.path.dirname(os.path.abspath(trainer_state_path)), exist_ok=True)
        tmp_ts = trainer_state_path + ".tmp"
        torch.save({
            "optimizer": opt.state_dict(),
            "ema": ema.shadow.state_dict(),
            "ema_updates": ema.num_updates,
        }, tmp_ts)
        os.replace(tmp_ts, trainer_state_path)

    pf = t["phase_flag"][t["is_online"]]
    phase_counts = {
        "main": int((pf == 0).sum().item()),
        "mulligan": int((pf == 1).sum().item()),
        "pendingChoice": int((pf == 2).sum().item()),
    }

    report = {
        "schema": "omega-ppo-v2-report",
        "advantageBaseline": baseline_mode,
        "advantageDiagnostics": baseline_stats,
        "heldOutPolicyDrift": validation_stats,
        "criticContract": "terminal-wdl-cross-entropy-public-and-privileged",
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
        "rawPt": raw_pt,
        "rawRnet": raw_rnet,
        "emaPt": ema_pt,
        "emaRnet": ema_rnet,
        "emaRnetSha256": file_sha256(ema_rnet),
    }
    with open(os.path.join(out_dir, "ppo-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
