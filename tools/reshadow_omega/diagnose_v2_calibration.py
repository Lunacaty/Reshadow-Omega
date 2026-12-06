"""
227.md §5 诊断工具：
  1. WDL 价值头校准度（Brier Score + 5 桶可靠性表：预测胜率 vs 真实胜率）
  2. OpponentBeliefNet 剩余张数 MAE + 暗牌槽位 NLL / Top-1 / Top-5 / Top-10 召回
  3. 65 动作打乱分页一致性检查（量化页内 ActionSetAttention 对跨页动作打分与 Top-1 的扰动）
"""

from __future__ import annotations

import argparse
import json
import os

import numpy as np
import torch

from omega_core import (
    ReshadowOmegaModel,
    infer_model_config_from_checkpoint,
    load_compatible_state_dict,
    use_checkpoint_semantics,
)
from calibrate_wdl_temperature import load_disjoint_val_partition
from train_omega import build_traj_dtype


@torch.no_grad()
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--ckpt", required=True)
    p.add_argument("--traj", nargs="+", required=True)
    p.add_argument("--max-samples", type=int, default=4000)
    p.add_argument("--partition", choices=["fit", "test", "all"], default="test")
    p.add_argument("--held-out-card-ids", nargs="*", type=int, default=[])
    args = p.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    dm, nh, nl, av = infer_model_config_from_checkpoint(args.ckpt)
    use_checkpoint_semantics(ast_bank, args.ckpt)
    model = ReshadowOmegaModel(ast_bank, d_model=dm, n_heads=nh, n_layers=nl, arch_version=av).to(device)
    load_compatible_state_dict(model, args.ckpt, ast_bank, device)
    model.eval()
    num_cards = model.num_cards
    from train_policy_ppo import resolve_held_out_card_indices
    held_out = resolve_held_out_card_indices(ast_bank, args.held_out_card_ids)
    zero_shot_mask = None
    if held_out:
        zero_shot_mask = torch.zeros(num_cards, dtype=torch.bool, device=device)
        zero_shot_mask[held_out] = True
    tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)

    val_data, val_ep_cnt, _ = load_disjoint_val_partition(args.traj, build_traj_dtype(num_cards), partition=args.partition)
    if len(val_data) > args.max_samples:
        val_data = val_data[np.linspace(0, len(val_data) - 1, args.max_samples, dtype=np.int64)]
    val_data = val_data[(val_data["phase_flag"] & 128) == 0]
    if not len(val_data) or not ((val_data["phase_flag"] & 8) == 0).any():
        raise ValueError("Calibration diagnostics need completed decision outcomes")

    pred_scores = []
    true_scores = []
    wdl_probs_list = []
    wdl_labels_list = []
    turns_list = []
    deck_mae_sum = 0.0
    deck_cnt = 0
    slot_nll_sum = 0.0
    slot_top1 = slot_top5 = slot_top10 = slot_cnt = 0
    slot_cap_violation_sum = 0.0
    slot_cap_rows = 0
    gen_card_cnt = 0
    gen_unknown_mass_sum = 0.0

    for st in range(0, len(val_data), 128):
        vb = val_data[st : st + 128]
        c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
        p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
        e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
        own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
        opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
        clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
        t_wdl = vb["wdl"].astype(np.int64)
        valid_out = (vb["phase_flag"] & 8) == 0
        t_bag = torch.from_numpy(vb["true_opp_hid_bag"].astype(np.float32)).to(device)
        t_slots = torch.from_numpy(vb["true_slot_cards"].astype(np.int64)).to(device)

        _, _, wdl_p, _, deck_post, slot_l, _ = model.encode_state(
            c_idx, p_msk, e_fts, own_b, opp_b, clan, training_mode=False,
            precomputed_tables=tables, zero_shot_mask=zero_shot_mask,
        )
        ws = (wdl_p[:, 2] + 0.5 * wdl_p[:, 1]).cpu().numpy()
        ts = np.where(t_wdl == 2, 1.0, np.where(t_wdl == 1, 0.5, 0.0))
        pred_scores.append(ws[valid_out])
        true_scores.append(ts[valid_out])
        wdl_probs_list.append(wdl_p[valid_out].float().cpu())
        wdl_labels_list.append(torch.from_numpy(t_wdl[valid_out]).long())
        est_turn = np.rint(vb["feats"][valid_out, 0, 2] * 10.0).astype(np.int64)
        turns_list.append(torch.from_numpy(est_turn))

        # Belief deck remaining MAE (on opponent constructible cards)
        opp = clan[:, None]
        card_clan = model.card_clan_idx[None, :]
        candidates = (~model.card_is_token[None, :]) & ((opp == 0) | (card_clan == 0) | (card_clan == opp))
        if zero_shot_mask is not None:
            candidates = candidates & ~zero_shot_mask
        deck_mae_sum += float(((deck_post - t_bag).abs() * candidates).sum())
        deck_cnt += int(candidates.sum())

        if slot_l is not None:
            # Capacity violation: excess probability mass across hidden slots over deck_post
            active_slots = (t_slots >= 0) & (t_slots < num_cards)
            if model.slot_capacity:
                slot_probs = slot_l.float().exp().masked_fill(~active_slots[:, :, None], 0.0)
            else:
                slot_probs = torch.softmax(slot_l.float().masked_fill(~candidates[:, None, :], -1e9), dim=-1)
                slot_probs = slot_probs.masked_fill(~active_slots[:, :, None], 0.0)
            excess = (slot_probs.sum(dim=1) - deck_post.float()).clamp_min(0.0) * candidates.float()
            slot_cap_violation_sum += float(excess.sum(dim=-1).sum().cpu())
            slot_cap_rows += int(slot_probs.shape[0])

            # Generated / token card slice in true hidden slots
            safe_ts = t_slots.clamp(0, num_cards - 1)
            is_gen = active_slots & model.card_is_token[safe_ts]
            if bool(is_gen.any()):
                unk_mass = (1.0 - slot_probs.sum(dim=-1)).clamp(0.0, 1.0)
                gen_unknown_mass_sum += float(unk_mass[is_gen].sum().cpu())
                gen_card_cnt += int(is_gen.sum().cpu())

            valid_s = active_slots & (~model.card_is_token[safe_ts])
            if valid_s.any():
                sl = slot_l[valid_s].float()
                stgt = t_slots[valid_s]
                logp = model.slot_log_probabilities(sl)
                slot_nll_sum += float(-logp.gather(1, stgt.unsqueeze(-1)).sum().cpu())
                top10 = sl.topk(min(10, num_cards), dim=-1).indices
                slot_top1 += int((top10[:, :1] == stgt.unsqueeze(-1)).any(dim=-1).sum().cpu())
                slot_top5 += int((top10[:, :5] == stgt.unsqueeze(-1)).any(dim=-1).sum().cpu())
                slot_top10 += int((top10 == stgt.unsqueeze(-1)).any(dim=-1).sum().cpu())
                slot_cnt += int(stgt.numel())

    p_all = np.concatenate(pred_scores)
    y_all = np.concatenate(true_scores)
    brier = float(np.mean((p_all - y_all) ** 2))
    bins = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
    reliability = []
    ece = 0.0
    for lo, hi in bins:
        m = (p_all >= lo) & (p_all < hi)
        if m.sum() == 0:
            continue
        mp, my = float(p_all[m].mean()), float(y_all[m].mean())
        ece += abs(mp - my) * (m.sum() / len(p_all))
        reliability.append({"bin": f"[{lo:.1f},{min(1.0,hi):.1f})", "n": int(m.sum()), "pred": round(mp, 4), "actual": round(my, 4), "gap": round(mp - my, 4)})

    # 3. 65-Action Shuffled Pagination Consistency Test (227 §5 item 3)
    vb0 = val_data[:1]
    c_idx = torch.from_numpy(vb0["card_idx"].astype(np.int64)).to(device)
    p_msk = torch.from_numpy(vb0["pad_mask"] != 0).to(device)
    e_fts = torch.from_numpy(vb0["feats"].copy()).to(device)
    own_b = torch.from_numpy(vb0["own_bag"].astype(np.float32)).to(device)
    opp_b = torch.from_numpy(vb0["opp_bag"].astype(np.float32)).to(device)
    clan = torch.from_numpy(vb0["opp_clan"].astype(np.int64)).to(device)

    rng = np.random.default_rng(20261202)
    base_k = rng.integers(0, 6, size=65)
    base_s = rng.integers(0, 10, size=65)
    base_d = rng.integers(0, 10, size=65)
    base_f = rng.normal(0.0, 0.5, size=(65, vb0["act_feats"].shape[-1])).astype(np.float32)

    def score_65(perm):
        logits_out = np.zeros(65, dtype=np.float32)
        ak, asrc, adst, af = [torch.from_numpy(values[perm]).unsqueeze(0).to(device)
                              for values in (base_k, base_s, base_d, base_f)]
        lm = torch.ones((1, len(perm)), dtype=torch.bool, device=device)
        pl, _, _, _, _, _, _ = model(
            c_idx, p_msk, e_fts, own_b, opp_b, clan, ak, asrc, adst, af, lm,
            training_mode=False, precomputed_tables=tables, zero_shot_mask=zero_shot_mask)
        logits_out[perm] = pl[0].cpu().numpy()
        return logits_out

    ref_logits = score_65(np.arange(65))
    ref_top1 = int(np.argmax(ref_logits))
    max_diff = 0.0
    flips = 0
    for trial in range(10):
        perm = rng.permutation(65)
        cur = score_65(perm)
        max_diff = max(max_diff, float(np.max(np.abs(cur - ref_logits))))
        if int(np.argmax(cur)) != ref_top1:
            flips += 1

    from train_policy_ppo import summarize_wdl_by_turn_buckets
    wdl_turn_buckets = summarize_wdl_by_turn_buckets(
        torch.cat(turns_list, dim=0),
        torch.ones(len(p_all), dtype=torch.bool),
        torch.cat(wdl_labels_list, dim=0),
        torch.cat(wdl_probs_list, dim=0),
    )

    out = {
        "checkpoint": args.ckpt,
        "arch": f"v{av}(d={dm},L={nl})",
        "valPartition": args.partition,
        "valEpisodes": int(val_ep_cnt),
        "wdlSamples": int(len(p_all)),
        "wdlBrier": round(brier, 4),
        "wdlEce": round(ece, 4),
        "wdlReliability": reliability,
        "wdlTurnBuckets": wdl_turn_buckets,
        "beliefDeckMae": round(deck_mae_sum / max(1, deck_cnt), 4),
        "beliefSlotCount": slot_cnt,
        "beliefSlotNll": round(slot_nll_sum / max(1, slot_cnt), 4),
        "beliefSlotTop1": round(slot_top1 / max(1, slot_cnt), 4),
        "beliefSlotTop5": round(slot_top5 / max(1, slot_cnt), 4),
        "beliefSlotTop10": round(slot_top10 / max(1, slot_cnt), 4),
        "beliefSlotCapacityViolation": round(slot_cap_violation_sum / max(1, slot_cap_rows), 6),
        "beliefGeneratedCardSlice": {
            "count": gen_card_cnt,
            "meanUnknownMass": round(gen_unknown_mass_sum / gen_card_cnt, 4) if gen_card_cnt > 0 else None,
        },
        "page65ShuffleMaxLogitDiff": round(max_diff, 4),
        "page65ShuffleTop1Flips": f"{flips}/10",
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
