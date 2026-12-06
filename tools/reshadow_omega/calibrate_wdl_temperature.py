"""
Reshadow-Omega V2 WDL 价值头温度校准模块（直击诊断发现的 ECE=0.1317 过自信病根）：
  - 在验证集上寻找最优标量温度 T* ∈ [0.5, 4.0]，最小化 WDL 负对数似然（NLL）；
  - 直接将 T* 折入 wdl_out.weight 与 wdl_out.bias（除以 T*），
    零架构变更、零推理开销、完全兼容 RNETv212 导出与 C# NativeSimdInferencer。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from typing import List, Optional, Tuple

import numpy as np
import torch
import torch.nn.functional as F

from omega_core import (
    ReshadowOmegaModel,
    infer_model_config_from_checkpoint,
    load_compatible_state_dict,
    use_checkpoint_semantics,
)
from train_omega import build_traj_dtype
from training_columns import CONTINUATION_PAGE, materialize_episode_frames, partition_frames, split_episode_frames


def load_disjoint_val_partition(
    paths: List[str],
    dtype: np.dtype,
    partition: str = "fit",
) -> Tuple[np.ndarray, int, List[str]]:
    """
    从 OTRAJ002/OTRAJ003 中按 episode 内容哈希切出验证集，再将验证集按 episode 严格二分：
      - partition == "fit":  用于温度拟合（cal_fit）
      - partition == "test": 用于独立校准评估（cal_test）
      - partition == "all":  全部验证集（仅向后兼容）
    保证 train / cal_fit / cal_test 三者在 episode 级别两两严格无交集。
    """
    if partition not in ("fit", "test", "all"):
        raise ValueError(f"Unsupported partition: {partition}")
    versions = set()
    for path in paths:
        with open(path, "rb") as source:
            versions.add(source.read(8))
    if versions & {b"OTRAJ006", b"OTRAJ007", b"OTRAJ009"}:
        if versions - {b"OTRAJ006", b"OTRAJ007", b"OTRAJ009"}:
            raise ValueError("Use separate online and course calibration panels")
        return load_online_calibration_partition(paths, dtype, partition)
    _, val_eps = split_episode_frames(paths, dtype)

    if partition == "all":
        chosen = val_eps
    else:
        fit_eps, test_eps = partition_frames(val_eps, lambda key: key[4] & 1)
        if not (fit_eps and test_eps):
            raise ValueError(
                f"Independent '{partition}' calibration split requires at least 2 validation episodes from different groups, got {len(val_eps)}"
            )
        chosen = fit_eps if partition == "fit" else test_eps

    if not chosen:
        return np.empty(0, dtype=dtype), 0, []
    return (
        materialize_episode_frames(chosen, dtype),
        len(chosen),
        [e[0].hex() for e in chosen],
    )


def load_online_calibration_partition(paths, dtype, partition):
    """Split a dedicated, unused-by-training online calibration panel by match lineage."""
    from train_policy_ppo import load_otraj004_dataset

    num_cards = dtype["own_bag"].shape[0]
    data = load_otraj004_dataset(paths, num_cards, strict=True)["tensors"]
    if not data:
        raise ValueError("Online calibration panel is empty")
    valid = data["is_online"].numpy() & data["outcome_valid"].numpy()
    lineages = data["lineage_id"].numpy()
    groups = np.unique(lineages[valid])
    if len(groups) < 2:
        raise ValueError("Online calibration requires two completed match lineages")
    ordered = sorted(groups.tolist(), key=lambda value: hashlib.sha256(value.to_bytes(8, "little", signed=True)).digest())
    chosen = ordered if partition == "all" else ordered[0 if partition == "fit" else 1::2]
    rows = np.flatnonzero(valid & np.isin(lineages, chosen))
    panel = np.zeros(len(rows), dtype=dtype)
    for target, source in {
        "wdl": "wdl_label", "card_idx": "card_indices", "pad_mask": "pad_mask", "feats": "entity_feats",
        "own_bag": "own_deck_bag", "opp_bag": "obs_opp_bag", "opp_clan": "opp_clan_idx",
        "act_kind": "act_kinds", "act_src": "act_src", "act_dst": "act_dst", "act_feats": "act_feats",
        "legal_mask": "legal_mask", "true_opp_hid_bag": "true_opp_hid_bag", "true_slot_cards": "true_slot_cards",
    }.items():
        panel[target] = data[source].numpy()[rows]
    panel["phase_flag"] = (data["phase_flag"].numpy()[rows] << 4) | 4
    return panel, len(np.unique(data["episode_id"].numpy()[rows])), [str(value) for value in chosen]


@torch.no_grad()
def fit_and_apply_wdl_temperature(
    model: ReshadowOmegaModel,
    val_wdl_logits: torch.Tensor,
    val_wdl_targets: torch.Tensor,
    min_temp: float = 0.5,
    max_temp: float = 4.0,
) -> dict:
    """在冻结的验证集 WDL logits 上网格 + 精搜最优温度 T*，并将其无损折入 model.wdl_out。"""
    logits = val_wdl_logits.detach().float()
    targets = val_wdl_targets.detach().long().clamp(0, 2)
    if logits.shape[0] < 16:
        return {"applied": False, "temperature": 1.0, "nllBefore": 0.0, "nllAfter": 0.0, "samples": int(logits.shape[0])}

    def eval_nll(t_val: float) -> float:
        return float(F.cross_entropy(logits / t_val, targets).item())

    nll_before = eval_nll(1.0)
    # 粗搜 + 细搜
    best_t = 1.0
    best_nll = nll_before
    for t_cand in np.linspace(min_temp, max_temp, 71):
        v = eval_nll(float(t_cand))
        if v < best_nll:
            best_nll = v
            best_t = float(t_cand)
    for t_cand in np.linspace(max(min_temp, best_t - 0.1), min(max_temp, best_t + 0.1), 41):
        v = eval_nll(float(t_cand))
        if v < best_nll:
            best_nll = v
            best_t = float(t_cand)

    # 将 T* 无损折入 wdl_out（softmax(logits / T*) == softmax((W/T*) h + (b/T*))）
    if abs(best_t - 1.0) > 1e-3 and best_nll < nll_before - 1e-4:
        model.wdl_out.weight.div_(best_t)
        model.wdl_out.bias.div_(best_t)
        applied = True
    else:
        best_t = 1.0
        best_nll = nll_before
        applied = False

    def compute_ece_brier(l_mat: torch.Tensor) -> Tuple[float, float]:
        p = F.softmax(l_mat, dim=-1)
        ws = (p[:, 2] + 0.5 * p[:, 1]).cpu().numpy()
        ys = np.where(targets.cpu().numpy() == 2, 1.0, np.where(targets.cpu().numpy() == 1, 0.5, 0.0))
        brier = float(np.mean((ws - ys) ** 2))
        ece = 0.0
        for lo, hi in [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]:
            m = (ws >= lo) & (ws < hi)
            if m.sum() > 0:
                ece += abs(float(ws[m].mean()) - float(ys[m].mean())) * (m.sum() / len(ws))
        return round(ece, 4), round(brier, 4)

    ece_before, brier_before = compute_ece_brier(logits)
    ece_after, brier_after = compute_ece_brier(logits / best_t)

    return {
        "applied": applied,
        "samples": int(logits.shape[0]),
        "temperature": round(best_t, 4),
        "nllBefore": round(nll_before, 4),
        "nllAfter": round(best_nll, 4),
        "eceBefore": ece_before,
        "eceAfter": ece_after,
        "brierBefore": brier_before,
        "brierAfter": brier_after,
    }


@torch.no_grad()
def calibrate_checkpoint_file(
    ast_bank_path: str,
    ckpt_path: str,
    traj_path: str | List[str],
    out_pt: str,
    out_rnet: str,
    max_samples: int = 4000,
    partition: str = "fit",
    held_out_card_ids: Optional[List[int]] = None,
) -> dict:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    with open(ast_bank_path, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)
    dm, nh, nl, av = infer_model_config_from_checkpoint(ckpt_path)
    use_checkpoint_semantics(ast_bank, ckpt_path)
    model = ReshadowOmegaModel(ast_bank, d_model=dm, n_heads=nh, n_layers=nl, arch_version=av).to(device)
    load_compatible_state_dict(model, ckpt_path, ast_bank, device)
    model.eval()

    # 232.md 维度8 P0 修复：透传 zero_shot_mask 并在导出 RNET 时严格保持零样本隔离掩码
    zero_shot_mask = None
    if held_out_card_ids:
        id_to_idx = {int(c["cardId"]): i for i, c in enumerate(ast_bank.get("cards", []))}
        zs = torch.zeros(model.num_cards, dtype=torch.bool, device=device)
        for cid in held_out_card_ids:
            if int(cid) not in id_to_idx:
                raise KeyError(f"Unknown held-out cardId {cid} in calibrate_checkpoint_file")
            zs[id_to_idx[int(cid)]] = True
        zero_shot_mask = zs

    traj_paths = [traj_path] if isinstance(traj_path, str) else list(traj_path)
    val_data, val_ep_cnt, _ = load_disjoint_val_partition(traj_paths, build_traj_dtype(model.num_cards), partition=partition)
    card_tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
    if len(val_data) > max_samples:
        # 235.md 维度4 修复：等距分层抽样替代前截断 [:max_samples]，均匀覆盖多代轨迹与各局前中后期
        stride_idx = np.linspace(0, len(val_data) - 1, max_samples, dtype=np.int64)
        val_data = val_data[stride_idx]

    all_logits = []
    all_targets = []
    for st in range(0, len(val_data), 128):
        vb = val_data[st : st + 128]
        valid_out = (vb["phase_flag"] & (8 | CONTINUATION_PAGE)) == 0
        if not valid_out.any():
            continue
        vb = vb[valid_out]
        c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
        p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
        e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
        own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
        opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
        clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
        _, wdl_l, _, _, _, _, _ = model.encode_state(
            c_idx, p_msk, e_fts, own_b, opp_b, clan,
            training_mode=False, zero_shot_mask=zero_shot_mask, output_mode=1, precomputed_tables=card_tables,
        )
        all_logits.append(wdl_l.float().cpu())
        all_targets.append(torch.from_numpy(vb["wdl"].astype(np.int64)))

    if not all_logits:
        raise ValueError(f"No valid terminal-outcome samples available for WDL calibration (partition={partition}, rows={len(val_data)})")
    stats = fit_and_apply_wdl_temperature(model, torch.cat(all_logits, dim=0), torch.cat(all_targets, dim=0))
    os.makedirs(os.path.dirname(os.path.abspath(out_pt)), exist_ok=True)
    torch.save(model.state_dict(), out_pt)
    if out_rnet:
        model.export_rnet(out_rnet, zero_shot_mask=zero_shot_mask)
    return stats


def main():
    p = argparse.ArgumentParser(description="Calibrate WDL temperature and export RNET")
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--ckpt", required=True)
    p.add_argument("--traj", nargs="+", required=True)
    p.add_argument("--out-pt", required=True)
    p.add_argument("--out-rnet", required=True)
    p.add_argument("--max-samples", type=int, default=4000)
    p.add_argument("--partition", choices=["fit", "test", "all"], default="fit")
    p.add_argument("--held-out-card-ids", type=int, nargs="*", default=None)
    args = p.parse_args()
    stats = calibrate_checkpoint_file(
        args.ast_bank, args.ckpt, args.traj, args.out_pt, args.out_rnet,
        max_samples=args.max_samples, partition=args.partition, held_out_card_ids=args.held_out_card_ids,
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
