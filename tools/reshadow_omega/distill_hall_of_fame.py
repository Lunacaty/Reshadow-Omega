#!/usr/bin/env python3
"""
多教师统一蒸馏合一（Multi-Teacher Hall-of-Fame Distillation）

把分散在不同 Peak / Gen 中的 14 套卡组各自最强冠军，无损融合进单个 ReshadowOmegaModel (.pt + .rnet)：
- 读取 hall_of_fame.json（14 套卡组 -> 各自冠军 .pt 路径），自动去重加载教师模型。
- 每个训练样本通过 own_bag 与 14 套标准构筑的 Argmax 最近邻归类，精准路由给该卡组的冠军教师。
- 在输出概率空间做 Policy KL + WDL KL 蒸馏，同时保留信念头/辅助头/终局结果监督，避免参数硬平均掉进低谷。

用法示例（在云端 GPU 上跑，约 10~20 分钟）：
  python distill_hall_of_fame.py \
    --hof-json /workspace/hall_of_fame.json \
    --ast-bank /workspace/train-v7-peak3/sv2_01_ast_bank.json \
    --init-ckpt /workspace/peak_archive/peak1.pt \
    --traj-files /workspace/train-v7-peak4/stage5_gumbel_gen*.otraj \
    --out-ckpt /workspace/peak_archive/merged_hof.pt \
    --out-rnet /workspace/peak_archive/merged_hof.rnet \
    --epochs 4 --batch-size 256 --lr 3e-4
"""

import argparse
import copy
import json
import os
import time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

from omega_core import (
    ReshadowOmegaModel,
    cuda_amp_dtype,
    infer_model_config_from_checkpoint,
    load_compatible_state_dict,
    smoothed_wdl_cross_entropy,
)
from omega_optim import HybridMuonAdamW, ModelEma
from train_omega import build_traj_dtype, load_trajectory_splits
from training_columns import DecisionPages


def load_deck_vectors(decks_dir: str, ast_bank: dict, num_cards: int, device: torch.device):
    cid_to_idx = {}
    for idx_c, cobj in enumerate(ast_bank.get("cards", [])):
        cid = cobj.get("cardId") if isinstance(cobj, dict) else None
        if cid is not None:
            cid_to_idx[int(cid)] = idx_c
    names, vecs = [], []
    for fn in sorted(os.listdir(decks_dir)):
        if not fn.endswith(".deck.json"):
            continue
        dj = json.load(open(os.path.join(decks_dir, fn), encoding="utf-8"))
        dname = str(dj.get("name", "")).strip()
        v = np.zeros(num_cards, dtype=np.float32)
        for item in dj.get("cards", []):
            cid = int(item.get("card_id", item.get("cardId", -1)))
            cnt = float(item.get("count", 1))
            if cid in cid_to_idx:
                v[cid_to_idx[cid]] += cnt
        norm = float(np.linalg.norm(v))
        if norm > 1e-6 and dname:
            names.append(dname)
            vecs.append(v / norm)
    if not vecs:
        raise ValueError(f"未在 {decks_dir} 中加载到任何标准卡组向量")
    return names, torch.from_numpy(np.stack(vecs, axis=0)).to(device)


def build_model_from_ckpt(ckpt_path: str, ast_bank: dict, device: torch.device) -> ReshadowOmegaModel:
    cfg = infer_model_config_from_checkpoint(ckpt_path)
    model = ReshadowOmegaModel(ast_bank, **cfg).to(device)
    load_compatible_state_dict(model, ckpt_path, ast_bank, device)
    return model


def distill(args):
    device = torch.device("cuda" if torch.cuda.is_available() and not args.cpu else "cpu")
    use_amp = device.type == "cuda"
    amp_dtype = cuda_amp_dtype(device) if use_amp else torch.bfloat16
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    ast_bank = json.load(open(args.ast_bank, encoding="utf-8"))
    num_cards = len(ast_bank["cards"])
    decks_dir = args.decks_dir or str(Path(__file__).resolve().parents[2] / "game" / "decks" / "ladder-sv2-01")
    deck_names, deck_vecs = load_deck_vectors(decks_dir, ast_bank, num_cards, device)

    hof = json.load(open(args.hof_json, encoding="utf-8"))
    champions = hof.get("champions", hof)
    # 建立 deck_idx -> unique_teacher_idx 映射
    unique_teacher_paths = []
    path_to_tidx = {}
    deck_to_tidx = []
    for dname in deck_names:
        entry = champions.get(dname)
        tpath = entry["pt"] if isinstance(entry, dict) else entry
        if not tpath or not os.path.isfile(tpath):
            tpath = args.init_ckpt
        tpath = os.path.abspath(tpath)
        if tpath not in path_to_tidx:
            path_to_tidx[tpath] = len(unique_teacher_paths)
            unique_teacher_paths.append(tpath)
        deck_to_tidx.append(path_to_tidx[tpath])
    deck_to_tidx_t = torch.tensor(deck_to_tidx, dtype=torch.long, device=device)

    print(f"[Distill] 学生起点：{args.init_ckpt}", flush=True)
    print(f"[Distill] 14 套卡组去重后共加载 {len(unique_teacher_paths)} 个冠军教师：", flush=True)
    for ti, tp in enumerate(unique_teacher_paths):
        covered = [deck_names[i] for i, x in enumerate(deck_to_tidx) if x == ti]
        print(f"  T{ti}: {os.path.basename(tp)} -> {', '.join(covered)}", flush=True)

    student = build_model_from_ckpt(args.init_ckpt, ast_bank, device)
    teachers = []
    for tp in unique_teacher_paths:
        tm = build_model_from_ckpt(tp, ast_bank, device)
        tm.eval()
        for p in tm.parameters():
            p.requires_grad_(False)
        teachers.append(tm)

    active_trajs = [p for p in args.traj_files if os.path.isfile(p) and os.path.getsize(p) > 0]
    if not active_trajs:
        raise ValueError("没有可用的非空 .otraj 轨迹文件")
    dtype = build_traj_dtype(num_cards)
    train_data, val_data, tr_ep, va_ep = load_trajectory_splits(active_trajs, dtype, cache_directory=args.columnar_cache)
    train_pages = DecisionPages(train_data)
    val_pages = DecisionPages(val_data)
    print(f"[Distill] 轨迹载入完成：train={len(train_pages.heads)} 步 ({tr_ep} 局), val={len(val_pages.heads)} 步 ({va_ep} 局)", flush=True)

    zero_shot_mask = torch.zeros(num_cards, dtype=torch.bool, device=device)
    optimizer = HybridMuonAdamW(student, lr=args.lr, weight_decay=1e-2) if args.use_muon else torch.optim.AdamW(student.parameters(), lr=args.lr, weight_decay=1e-2)
    ema = ModelEma(student, decay=args.ema_decay) if args.ema_decay > 0 else None
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp and amp_dtype == torch.float16)

    with torch.no_grad():
        teacher_tables = [tm.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask) for tm in teachers]

    def run_batch(vb, actions, train_step: bool):
        c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
        p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
        e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
        own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
        opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
        clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
        a_knd = torch.from_numpy(actions["act_kind"].astype(np.int64)).to(device)
        a_src = torch.from_numpy(actions["act_src"].astype(np.int64)).to(device)
        a_dst = torch.from_numpy(actions["act_dst"].astype(np.int64)).to(device)
        a_fts = torch.from_numpy(actions["act_feats"].copy()).to(device)
        l_msk = torch.from_numpy(actions["legal_mask"] != 0).to(device)
        t_wdl = torch.from_numpy(vb["wdl"].astype(np.int64)).to(device)
        t_bag = torch.from_numpy(vb["true_opp_hid_bag"].astype(np.float32)).to(device)
        t_slots = torch.from_numpy(vb["true_slot_cards"].astype(np.int64)).to(device)
        t_aux = torch.from_numpy(vb["aux_targets"].copy()).to(device)
        term_valid = torch.from_numpy((vb["phase_flag"] & 8) == 0).to(device)
        pol_valid = (l_msk.sum(dim=-1) > 1).float()

        own_norm = F.normalize(own_b, dim=-1)
        b_deck = (own_norm @ deck_vecs.t()).argmax(dim=-1)
        b_tidx = deck_to_tidx_t[b_deck]

        # 只对本 batch 中实际出现的教师运行前向（子切片推理，极快）
        bsz, n_act = l_msk.shape
        t_pol_probs = torch.zeros((bsz, n_act), dtype=torch.float32, device=device)
        t_wdl_probs = torch.zeros((bsz, 3), dtype=torch.float32, device=device)
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            for ti, (tm, ttab) in enumerate(zip(teachers, teacher_tables)):
                sel = (b_tidx == ti).nonzero(as_tuple=False).squeeze(-1)
                if sel.numel() == 0:
                    continue
                tp, tw, _, _, _, _, _ = tm(
                    c_idx[sel], p_msk[sel], e_fts[sel], own_b[sel], opp_b[sel], clan[sel],
                    a_knd[sel], a_src[sel], a_dst[sel], a_fts[sel], l_msk[sel],
                    training_mode=False, zero_shot_mask=zero_shot_mask, precomputed_tables=ttab, output_mode=2,
                )
                sm = l_msk[sel]
                t_pol_probs[sel] = F.softmax(tp.float().masked_fill(~sm, -1e9), dim=-1) * sm.float()
                t_wdl_probs[sel] = F.softmax(tw.float(), dim=-1)

        cur_model = student if train_step else (ema.shadow if ema is not None else student)
        with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            s_pol, s_wdl, _, s_dpost, _, s_slot, s_aux = cur_model(
                c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                training_mode=train_step, apply_id_dropout=False, zero_shot_mask=zero_shot_mask,
                wdl_deck_dropout=0.15 if train_step else 0.0,
            )
            log_s_pol = torch.where(l_msk, F.log_softmax(s_pol.float(), dim=-1), torch.zeros_like(s_pol, dtype=torch.float32))
            log_t_pol = torch.where(l_msk, torch.log(t_pol_probs.clamp_min(1e-8)), torch.zeros_like(t_pol_probs))
            pol_kl_vec = (t_pol_probs * (log_t_pol - log_s_pol)).sum(dim=-1)
            loss_pol_kl = (pol_kl_vec * pol_valid).sum() / pol_valid.sum().clamp_min(1.0)

            log_s_wdl = F.log_softmax(s_wdl.float(), dim=-1)
            loss_wdl_kl = (t_wdl_probs * (torch.log(t_wdl_probs.clamp_min(1e-8)) - log_s_wdl)).sum(dim=-1).mean()
            loss_wdl_ce = smoothed_wdl_cross_entropy(s_wdl[term_valid], t_wdl[term_valid]) if term_valid.any() else torch.tensor(0.0, device=device)

            bel_mask = cur_model.belief_candidates(clan, opp_b, zero_shot_mask)
            loss_bel = cur_model.belief_deck_loss(s_dpost, t_bag, opp_b, bel_mask) + 0.25 * cur_model.belief_slot_loss(s_slot, t_slots, bel_mask)
            loss_aux = F.smooth_l1_loss(s_aux[term_valid], t_aux[term_valid]) if term_valid.any() else torch.tensor(0.0, device=device)

            total_loss = loss_pol_kl + 0.50 * loss_wdl_kl + 0.25 * loss_wdl_ce + 0.25 * loss_bel + 0.10 * loss_aux

        return total_loss, float(loss_pol_kl.detach().item()), float(loss_wdl_kl.detach().item())

    best_val_kl = float("inf")
    best_state = None
    rng = np.random.default_rng(args.seed)
    t0 = time.time()

    for ep in range(1, args.epochs + 1):
        student.train()
        order = rng.permutation(len(train_pages.heads))
        tr_pk, tr_wk, nb = 0.0, 0.0, 0
        for st in range(0, len(order), args.batch_size):
            heads = train_pages.heads[order[st:st + args.batch_size]]
            vb = train_data[heads]
            width = train_pages.width(heads) if train_pages.wide else 1
            actions = train_pages.actions(vb, heads, width) if width > 1 else vb
            if len(vb) == 0:
                continue
            optimizer.zero_grad(set_to_none=True)
            loss, pk, wk = run_batch(vb, actions, train_step=True)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(student.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            if ema is not None:
                ema.update(student)
            tr_pk += pk
            tr_wk += wk
            nb += 1

        # 验证
        eval_m = ema.shadow if ema is not None else student
        eval_m.eval()
        va_pk, va_wk, vnb = 0.0, 0.0, 0
        with torch.no_grad():
            for st in range(0, len(val_pages.heads), args.batch_size):
                heads = val_pages.heads[st:st + args.batch_size]
                vb = val_data[heads]
                width = val_pages.width(heads) if val_pages.wide else 1
                actions = val_pages.actions(vb, heads, width) if width > 1 else vb
                if len(vb) == 0:
                    continue
                _, pk, wk = run_batch(vb, actions, train_step=False)
                va_pk += pk
                va_wk += wk
                vnb += 1
        va_pk /= max(1, vnb)
        va_wk /= max(1, vnb)
        print(f"[Distill Ep {ep}/{args.epochs}] trainPolKL={tr_pk/max(1,nb):.4f} trainWdlKL={tr_wk/max(1,nb):.4f} | valPolKL={va_pk:.4f} valWdlKL={va_wk:.4f} ({time.time()-t0:.1f}s)", flush=True)
        if va_pk < best_val_kl:
            best_val_kl = va_pk
            best_state = copy.deepcopy(eval_m.state_dict())

    if best_state is not None:
        student.load_state_dict(best_state)
    out_dir = os.path.dirname(os.path.abspath(args.out_ckpt))
    os.makedirs(out_dir, exist_ok=True)
    torch.save(student.state_dict(), args.out_ckpt)
    stem = os.path.splitext(os.path.basename(args.out_ckpt))[0]
    base_vocab_meta = {
        "poolId": ast_bank.get("poolId", "standard-subset"),
        "tokenVocab": ast_bank.get("tokenVocab", {}),
        "baseCardIds": [int(c["cardId"]) for c in ast_bank.get("cards", [])],
    }
    with open(os.path.join(out_dir, f"{stem}_base_vocab.json"), "w", encoding="utf-8") as vf:
        json.dump(base_vocab_meta, vf, ensure_ascii=False, indent=2)
    if args.out_rnet:
        student.export_rnet(args.out_rnet)
    print(f"[Distill DONE] bestValPolKL={best_val_kl:.4f} -> {args.out_ckpt} & {args.out_rnet}", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="多教师名人堂统一蒸馏合一")
    p.add_argument("--hof-json", required=True, help="hall_of_fame_eval.py 生成的冠军表 JSON")
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--init-ckpt", required=True, help="学生初始化权重（如 peak1.pt）")
    p.add_argument("--traj-files", nargs="+", required=True, help="用于蒸馏的 .otraj 轨迹文件")
    p.add_argument("--out-ckpt", required=True)
    p.add_argument("--out-rnet", default=None)
    p.add_argument("--decks-dir", default=None)
    p.add_argument("--columnar-cache", default=None)
    p.add_argument("--epochs", type=int, default=4)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--ema-decay", type=float, default=0.995)
    p.add_argument("--use-muon", action="store_true")
    p.add_argument("--cpu", action="store_true")
    p.add_argument("--seed", type=int, default=20261209)
    distill(p.parse_args())
