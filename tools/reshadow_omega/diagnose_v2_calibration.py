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
import torch.nn.functional as F

from omega_core import (
    MAX_ACTIONS,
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

    val_data, val_ep_cnt, _ = load_disjoint_val_partition(args.traj, build_traj_dtype(num_cards), partition=args.partition)
    if len(val_data) > args.max_samples:
        val_data = val_data[: args.max_samples]

    pred_scores = []
    true_scores = []
    deck_mae_sum = 0.0
    deck_cnt = 0
    slot_nll_sum = 0.0
    slot_top1 = slot_top5 = slot_top10 = slot_cnt = 0

    for st in range(0, len(val_data), 128):
        vb = val_data[st : st + 128]
        c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
        p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
        e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
        own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
        opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
        clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
        a_knd = torch.from_numpy(vb["act_kind"].astype(np.int64)).to(device)
        a_src = torch.from_numpy(vb["act_src"].astype(np.int64)).to(device)
        a_dst = torch.from_numpy(vb["act_dst"].astype(np.int64)).to(device)
        a_fts = torch.from_numpy(vb["act_feats"].copy()).to(device)
        l_msk = torch.from_numpy(vb["legal_mask"] != 0).to(device)
        t_wdl = vb["wdl"].astype(np.int64)
        valid_out = (vb["phase_flag"] & 8) == 0
        t_bag = torch.from_numpy(vb["true_opp_hid_bag"].astype(np.float32)).to(device)
        t_slots = torch.from_numpy(vb["true_slot_cards"].astype(np.int64)).to(device)

        _, _, wdl_p, _, deck_post, slot_l, _ = model(
            c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk, training_mode=False
        )
        ws = (wdl_p[:, 2] + 0.5 * wdl_p[:, 1]).cpu().numpy()
        ts = np.where(t_wdl == 2, 1.0, np.where(t_wdl == 1, 0.5, 0.0))
        pred_scores.append(ws[valid_out])
        true_scores.append(ts[valid_out])

        # Belief deck remaining MAE (on opponent constructible cards)
        deck_mae_sum += float((deck_post - t_bag).abs().mean(dim=-1).sum().cpu())
        deck_cnt += len(vb)

        if slot_l is not None:
            valid_s = (t_slots >= 0) & (t_slots < num_cards)
            if valid_s.any():
                sl = slot_l[valid_s].float()
                stgt = t_slots[valid_s]
                logp = F.log_softmax(sl, dim=-1)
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
        for page_start in (0, 64):
            sl = perm[page_start : page_start + 64]
            cnt = len(sl)
            ak = torch.zeros((1, MAX_ACTIONS), dtype=torch.long, device=device)
            asrc = torch.zeros((1, MAX_ACTIONS), dtype=torch.long, device=device)
            adst = torch.zeros((1, MAX_ACTIONS), dtype=torch.long, device=device)
            af = torch.zeros((1, MAX_ACTIONS, base_f.shape[-1]), dtype=torch.float32, device=device)
            lm = torch.zeros((1, MAX_ACTIONS), dtype=torch.bool, device=device)
            ak[0, :cnt] = torch.from_numpy(base_k[sl]).to(device)
            asrc[0, :cnt] = torch.from_numpy(base_s[sl]).to(device)
            adst[0, :cnt] = torch.from_numpy(base_d[sl]).to(device)
            af[0, :cnt] = torch.from_numpy(base_f[sl]).to(device)
            lm[0, :cnt] = True
            pl, _, _, _, _, _, _ = model(c_idx, p_msk, e_fts, own_b, opp_b, clan, ak, asrc, adst, af, lm, training_mode=False)
            logits_out[sl] = pl[0, :cnt].cpu().numpy()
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

    out = {
        "checkpoint": args.ckpt,
        "arch": f"v{av}(d={dm},L={nl})",
        "valPartition": args.partition,
        "valEpisodes": int(val_ep_cnt),
        "wdlSamples": int(len(p_all)),
        "wdlBrier": round(brier, 4),
        "wdlEce": round(ece, 4),
        "wdlReliability": reliability,
        "beliefDeckMae": round(deck_mae_sum / max(1, deck_cnt), 4),
        "beliefSlotCount": slot_cnt,
        "beliefSlotNll": round(slot_nll_sum / max(1, slot_cnt), 4),
        "beliefSlotTop1": round(slot_top1 / max(1, slot_cnt), 4),
        "beliefSlotTop5": round(slot_top5 / max(1, slot_cnt), 4),
        "beliefSlotTop10": round(slot_top10 / max(1, slot_cnt), 4),
        "page65ShuffleMaxLogitDiff": round(max_diff, 4),
        "page65ShuffleTop1Flips": f"{flips}/10",
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
