"""
跨代快照池集成蒸馏（AlphaDefect 222 §3.3）：
  将最近 K 个（推荐 8~16 个）历史快照组成集成教师，
  对策略分布与 WDL 价值取集成平均后离线蒸馏回单个学生网络（Muon + EMA），
  在不增加任何推理延迟的前提下稳定提升裸网棋力并消除单代波动。
"""

from __future__ import annotations

import argparse
import json
import math
import os
from typing import List, Optional

import numpy as np
import torch
import torch.nn.functional as F

from omega_core import (
    DEFAULT_ARCH_VERSION,
    DEFAULT_D_MODEL,
    DEFAULT_N_HEADS,
    DEFAULT_N_LAYERS,
    ReshadowOmegaModel,
    load_compatible_state_dict,
    use_checkpoint_semantics,
)
from omega_optim import HybridMuonAdamW, ModelEma
from train_policy_ppo import decision_action_support, forward_paged_decision, prefix_policy_logits


@torch.no_grad()
def ensemble_teacher_targets(
    teachers: List[ReshadowOmegaModel],
    batch: dict,
    temperature: float = 1.0,
    zero_shot_mask: Optional[torch.Tensor] = None,
    teacher_weights: Optional[List[float]] = None,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """计算快照池集成教师的加权平均策略概率分布、WDL 分布与暗牌后验。"""
    pol_probs_sum = None
    wdl_probs_sum = None
    deck_post_sum = None
    legal_mask = batch["legal_mask"]
    n_t = max(1, len(teachers))
    weights = teacher_weights if (teacher_weights and len(teacher_weights) == len(teachers)) else [1.0 / n_t] * len(teachers)
    w_sum = max(1e-8, float(sum(weights)))
    for t_model, w_raw in zip(teachers, weights):
        w = float(w_raw) / w_sum
        pol_logits, wdl_logits, wdl_probs, _, deck_post, _, _ = t_model(
            batch["card_indices"],
            batch["pad_mask"],
            batch["entity_feats"],
            batch["own_deck_bag"],
            batch["obs_opp_bag"],
            batch["opp_clan_idx"],
            batch["act_kinds"],
            batch["act_src"],
            batch["act_dst"],
            batch["act_feats"],
            legal_mask,
            training_mode=False,
            zero_shot_mask=zero_shot_mask,
        )
        scaled = (pol_logits.float() / max(1e-4, temperature)).masked_fill(~legal_mask, -1e9)
        p = F.softmax(scaled, dim=-1).masked_fill(~legal_mask, 0.0)
        pol_probs_sum = p * w if pol_probs_sum is None else (pol_probs_sum + p * w)
        wdl_probs_sum = wdl_probs * w if wdl_probs_sum is None else (wdl_probs_sum + wdl_probs * w)
        deck_post_sum = deck_post * w if deck_post_sum is None else (deck_post_sum + deck_post * w)
    return pol_probs_sum, wdl_probs_sum, deck_post_sum


def distill_step(
    student: ReshadowOmegaModel,
    teachers: List[ReshadowOmegaModel],
    batch: dict,
    optimizer: HybridMuonAdamW,
    ema: Optional[ModelEma] = None,
    temperature: float = 1.0,
    wdl_weight: float = 1.0,
    belief_weight: float = 0.25,
    zero_shot_mask: Optional[torch.Tensor] = None,
    scaler: Optional[torch.amp.GradScaler] = None,
    teacher_weights: Optional[List[float]] = None,
) -> dict:
    student.train()
    device = next(student.parameters()).device
    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    use_scaler = use_amp and amp_dtype == torch.float16
    if scaler is None:
        scaler = torch.amp.GradScaler("cuda", enabled=use_scaler)
    with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
        target_pol, target_wdl, target_deck = ensemble_teacher_targets(
            teachers, batch, temperature=temperature, zero_shot_mask=zero_shot_mask, teacher_weights=teacher_weights
        )
        legal_mask = batch["legal_mask"]

        pol_logits, wdl_logits, _, _, student_deck, _, _ = student(
            batch["card_indices"],
            batch["pad_mask"],
            batch["entity_feats"],
            batch["own_deck_bag"],
            batch["obs_opp_bag"],
            batch["opp_clan_idx"],
            batch["act_kinds"],
            batch["act_src"],
            batch["act_dst"],
            batch["act_feats"],
            legal_mask,
            training_mode=True,
            zero_shot_mask=zero_shot_mask,
        )
        log_p = F.log_softmax((pol_logits.float() / max(1e-4, temperature)).masked_fill(~legal_mask, -1e9), dim=-1)
        pol_loss = -(target_pol.float() * log_p.masked_fill(~legal_mask, 0.0)).sum(dim=-1).mean() * (temperature ** 2)
        wdl_log_p = F.log_softmax(wdl_logits.float(), dim=-1)
        wdl_loss = -(target_wdl.float() * wdl_log_p).sum(dim=-1).mean()
        bel_loss = F.smooth_l1_loss(student_deck.float(), target_deck.float().detach())
        loss = pol_loss + wdl_weight * wdl_loss + belief_weight * bel_loss
        if not bool(torch.isfinite(loss)):
            raise RuntimeError("distill_step: non-finite loss encountered")

    optimizer.zero_grad()
    if use_scaler:
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer.adam)
        if optimizer.muon is not None:
            scaler.unscale_(optimizer.muon)
        torch.nn.utils.clip_grad_norm_(student.parameters(), 1.0)
        scaler.step(optimizer.adam)
        if optimizer.muon is not None:
            scaler.step(optimizer.muon)
        scaler.update()
    else:
        loss.backward()
        torch.nn.utils.clip_grad_norm_(student.parameters(), 1.0)
        optimizer.step()
    if zero_shot_mask is not None:
        zs_dev = zero_shot_mask.to(device=student.ast_enc.id_residual.device, dtype=torch.bool)
        with torch.no_grad():
            student.ast_enc.id_residual.data[zs_dev] = 0.0
    if ema is not None:
        ema.update(student)

    return {
        "loss": float(loss.detach().cpu()),
        "pol_loss": float(pol_loss.detach().cpu()),
        "wdl_loss": float(wdl_loss.detach().cpu()),
        "bel_loss": float(bel_loss.detach().cpu()),
    }


def distill_multipage_decision(
    student: ReshadowOmegaModel,
    teachers: List[ReshadowOmegaModel],
    decision_pages_batch: dict,
    optimizer: HybridMuonAdamW,
    ema: Optional[ModelEma] = None,
    temperature: float = 1.0,
    wdl_weight: float = 1.0,
    belief_weight: float = 0.25,
    zero_shot_mask: Optional[torch.Tensor] = None,
    step_optimizer: bool = True,
    loss_scale: float = 1.0,
    teacher_weights: Optional[List[float]] = None,
) -> dict:
    """对超过 64 动作的多页决策按完整跨页动作集合执行教师集成蒸馏（全局 softmax / log_softmax + 信念蒸馏 + 可选梯度累积）。"""
    student.train()
    t_scale = max(1e-4, float(temperature))
    flat_mask = decision_pages_batch["legal_mask"].reshape(-1)
    support = flat_mask.unsqueeze(0)
    selected = None
    order = decision_pages_batch.get("selection_order")
    if order is not None and order.any():
        support, selected = decision_action_support(
            flat_mask, decision_pages_batch["act_kinds"].flatten(), order.flatten(),
            int(decision_pages_batch["phase_flag"][0]), int(decision_pages_batch["min_selections"][0]),
            None,
        )
    conditioned = selected is not None and bool(decision_pages_batch.get("prefix_conditioned", torch.tensor([False]))[0])

    def conditioned_logits(model, training):
        return prefix_policy_logits(
            model, decision_pages_batch, order.flatten(), selected,
            int(decision_pages_batch["phase_flag"][0]), int(decision_pages_batch["max_selections"][0]),
            training_mode=training, apply_id_dropout=False, zero_shot_mask=zero_shot_mask)

    with torch.no_grad():
        t_pol_sum = None
        t_wdl_sum = None
        t_deck_sum = None
        n_t = max(1, len(teachers))
        weights = teacher_weights if (teacher_weights and len(teacher_weights) == len(teachers)) else [1.0 / n_t] * len(teachers)
        w_sum = max(1e-8, float(sum(weights)))
        for tm, w_raw in zip(teachers, weights):
            w = float(w_raw) / w_sum
            tl, _, tw, _, td, _, _ = forward_paged_decision(
                tm, decision_pages_batch,
                training_mode=False,
                zero_shot_mask=zero_shot_mask,
            )
            if conditioned:
                tl = conditioned_logits(tm, False)
            flat_tl = (tl.float() / t_scale).masked_fill(~support, -1e9)
            tp = F.softmax(flat_tl, dim=-1).masked_fill(~support, 0.0)
            t_pol_sum = tp * w if t_pol_sum is None else (t_pol_sum + tp * w)
            t_wdl_sum = tw[0].float() * w if t_wdl_sum is None else (t_wdl_sum + tw[0].float() * w)
            t_deck_sum = td[0].float() * w if t_deck_sum is None else (t_deck_sum + td[0].float() * w)
        target_pol = t_pol_sum
        target_wdl = t_wdl_sum
        target_deck = t_deck_sum

    sl, sw_logits, _, _, s_deck, _, _ = forward_paged_decision(
        student, decision_pages_batch,
        training_mode=True,
        zero_shot_mask=zero_shot_mask,
    )
    if conditioned:
        sl = conditioned_logits(student, True)
    flat_sl = (sl.float() / t_scale).masked_fill(~support, -1e9)
    flat_log_p = F.log_softmax(flat_sl, dim=-1)
    pol_loss = -(target_pol * flat_log_p.masked_fill(~support, 0.0)).sum(dim=-1).mean() * (t_scale ** 2)
    wdl_loss = -(target_wdl * F.log_softmax(sw_logits[0].float(), dim=-1)).sum()
    bel_loss = F.smooth_l1_loss(s_deck[0].float(), target_deck.detach())
    loss = pol_loss + wdl_weight * wdl_loss + belief_weight * bel_loss
    if not bool(torch.isfinite(loss)):
        raise RuntimeError("distill_multipage_decision: non-finite loss encountered")

    if step_optimizer:
        optimizer.zero_grad()
    (loss * float(loss_scale)).backward()
    if step_optimizer:
        torch.nn.utils.clip_grad_norm_(student.parameters(), 1.0)
        optimizer.step()
        if zero_shot_mask is not None:
            zs_dev = zero_shot_mask.to(device=student.ast_enc.id_residual.device, dtype=torch.bool)
            with torch.no_grad():
                student.ast_enc.id_residual.data[zs_dev] = 0.0
        if ema is not None:
            ema.update(student)

    return {
        "loss": float(loss.detach().cpu()),
        "pol_loss": float(pol_loss.detach().cpu()),
        "wdl_loss": float(wdl_loss.detach().cpu()),
        "bel_loss": float(bel_loss.detach().cpu()),
    }


def main():
    parser = argparse.ArgumentParser(description="Reshadow-Omega V2 Snapshot Pool Distillation")
    parser.add_argument("--ast-bank", required=True)
    parser.add_argument("--teachers", nargs="+", required=True, help="List of teacher .pt checkpoints")
    parser.add_argument("--student-init", default=None, help="Optional initial student .pt (defaults to last teacher)")
    parser.add_argument("--otraj", nargs="+", required=True, help="OTRAJ004 trajectory files")
    parser.add_argument("--out-pt", required=True)
    parser.add_argument("--out-rnet", required=True)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--temperature", type=float, default=1.2)
    parser.add_argument("--d-model", type=int, default=DEFAULT_D_MODEL)
    parser.add_argument("--n-heads", type=int, default=DEFAULT_N_HEADS)
    parser.add_argument("--n-layers", type=int, default=DEFAULT_N_LAYERS)
    parser.add_argument("--arch-version", type=int, default=DEFAULT_ARCH_VERSION)
    parser.add_argument("--held-out-card-ids", type=int, nargs="*", default=[])
    parser.add_argument("--held-out-core", type=int, nargs="+", action="append", default=[])
    parser.add_argument("--enforce-zero-shot", action="store_true")
    parser.add_argument("--seed", type=int, default=20260417)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    from train_policy_ppo import (
        audit_zero_shot_exposure,
        file_sha256,
        load_otraj004_dataset,
        resolve_held_out_card_indices,
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    teachers = []
    for t_path in args.teachers:
        teacher_bank = dict(ast_bank)
        use_checkpoint_semantics(teacher_bank, t_path)
        tm = ReshadowOmegaModel(teacher_bank, args.d_model, args.n_heads, args.n_layers, arch_version=args.arch_version).to(device)
        load_compatible_state_dict(tm, t_path, teacher_bank, device)
        tm.eval()
        for p in tm.parameters():
            p.requires_grad_(False)
        teachers.append(tm)

    init_path = args.student_init or args.teachers[-1]
    use_checkpoint_semantics(ast_bank, init_path)
    student = ReshadowOmegaModel(ast_bank, args.d_model, args.n_heads, args.n_layers, arch_version=args.arch_version).to(device)
    load_compatible_state_dict(student, init_path, ast_bank, device)

    # 232.md 维度8 P1 修复：蒸馏允许合并多代不同行为指纹（strict_fingerprint=False），但严格保留 NaN/Inf/合法掩码逐行完整性校验（strict=True）
    dataset = load_otraj004_dataset(args.otraj, student.num_cards, strict=True, strict_fingerprint=False)
    n = dataset["num_steps"]
    if n == 0:
        raise RuntimeError("No valid steps loaded for snapshot pool distillation.")

    held_out_indices = resolve_held_out_card_indices(ast_bank, args.held_out_card_ids)
    held_out_cores = [resolve_held_out_card_indices(ast_bank, core) for core in args.held_out_core]
    exposure_audit = audit_zero_shot_exposure(dataset["tensors"], held_out_indices, held_out_cores)
    zero_shot_mask = None
    if held_out_indices:
        zero_shot_mask = torch.zeros(student.num_cards, dtype=torch.bool)
        zero_shot_mask[held_out_indices] = True
    if args.enforce_zero_shot and not exposure_audit["clean"]:
        raise ValueError(f"Zero-shot holdout isolation violated in distillation data: {exposure_audit}")

    opt = HybridMuonAdamW(student, lr_adam=3e-4, lr_muon=4e-3, weight_decay=1e-2)
    ema = ModelEma(student, decay=0.995, warmup_steps=0)
    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    shared_scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))

    from train_policy_ppo import _build_multipage_groups
    tensors = dataset["tensors"]
    multi_groups = _build_multipage_groups(tensors)
    single_structured = (tensors["page_count"] == 1) & (tensors["selection_order"] != 0).any(dim=-1)
    single_idx = torch.nonzero((tensors["page_count"] == 1) & ~single_structured, as_tuple=True)[0]
    structured_decisions = [[r] for r in torch.nonzero(single_structured, as_tuple=True)[0].tolist()]
    special_decisions = list(multi_groups.values()) + structured_decisions

    # 236.md 5.1 修复：近期高代快照加权集成（避免弱起点 iter0 等权拖累终模）+ 单页与特殊决策按批交错混洗
    n_teachers = len(teachers)
    raw_tw = [math.exp(0.8 * i / max(1, n_teachers - 1)) for i in range(n_teachers)] if n_teachers > 1 else [1.0]
    tw_sum = sum(raw_tw)
    teacher_weights = [w / tw_sum for w in raw_tw]

    for epoch in range(args.epochs):
        metrics = []
        schedule = []
        if single_idx.numel() > 0:
            perm = single_idx[torch.randperm(int(single_idx.numel()))]
            for start in range(0, int(single_idx.numel()), args.batch_size):
                schedule.append(("single", perm[start : start + args.batch_size]))
        if special_decisions:
            order = torch.randperm(len(special_decisions)).tolist()
            for chunk_start in range(0, len(order), args.batch_size):
                schedule.append(("special", order[chunk_start : chunk_start + args.batch_size]))
        sched_perm = torch.randperm(len(schedule)).tolist()
        for si in sched_perm:
            kind, payload = schedule[si]
            if kind == "single":
                batch = {k: v[payload].to(device) for k, v in tensors.items()}
                metrics.append(distill_step(student, teachers, batch, opt, ema=ema, temperature=args.temperature, zero_shot_mask=zero_shot_mask, scaler=shared_scaler, teacher_weights=teacher_weights))
            else:
                opt.zero_grad()
                inv_chunk = 1.0 / max(1, len(payload))
                for decision in payload:
                    g_rows = special_decisions[decision]
                    sub_g = torch.tensor(g_rows, dtype=torch.long)
                    bg = {k: v[sub_g].to(device) for k, v in tensors.items()}
                    metrics.append(distill_multipage_decision(
                        student, teachers, bg, opt, ema=None, temperature=args.temperature,
                        zero_shot_mask=zero_shot_mask, step_optimizer=False, loss_scale=inv_chunk,
                        teacher_weights=teacher_weights,
                    ))
                torch.nn.utils.clip_grad_norm_(student.parameters(), 1.0)
                opt.step()
                if zero_shot_mask is not None:
                    zs_dev = zero_shot_mask.to(device=student.ast_enc.id_residual.device, dtype=torch.bool)
                    with torch.no_grad():
                        student.ast_enc.id_residual.data[zs_dev] = 0.0
                ema.update(student)
        avg_loss = sum(m["loss"] for m in metrics) / max(1, len(metrics))
        print(f"[distill] epoch={epoch+1}/{args.epochs} avg_loss={avg_loss:.4f} steps={len(metrics)} multipage={len(multi_groups)} teacher_w={[round(w, 3) for w in teacher_weights]}")

    os.makedirs(os.path.dirname(os.path.abspath(args.out_pt)), exist_ok=True)
    if zero_shot_mask is not None:
        zs_dev = zero_shot_mask.to(device=ema.shadow.ast_enc.id_residual.device, dtype=torch.bool)
        with torch.no_grad():
            ema.shadow.ast_enc.id_residual.data[zs_dev] = 0.0
    torch.save(ema.shadow.state_dict(), args.out_pt)
    ema.shadow.export_rnet(args.out_rnet, zero_shot_mask=zero_shot_mask)
    lineage_path = os.path.splitext(args.out_rnet)[0] + ".lineage.json"
    with open(lineage_path, "w", encoding="utf-8") as lf:
        json.dump(
            {
                "schema": "omega-distill-lineage-v1",
                "teachers": [{"path": tp, "sha256": file_sha256(tp)} for tp in args.teachers],
                "trajectories": [{"path": op, "sha256": file_sha256(op)} for op in args.otraj],
                "exposureAudit": exposure_audit,
                "outPtSha256": file_sha256(args.out_pt),
                "outRnetSha256": file_sha256(args.out_rnet),
            },
            lf,
            ensure_ascii=False,
            indent=2,
        )
    print(f"[distill] saved EMA student to {args.out_pt} and {args.out_rnet}")


if __name__ == "__main__":
    main()
