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

import numpy as np
import torch
import torch.nn.functional as F

from omega_core import (
    cuda_amp_dtype,
    ReshadowOmegaModel,
    infer_model_config_from_checkpoint,
    load_compatible_state_dict,
    use_checkpoint_semantics,
)
from omega_optim import HybridMuonAdamW, ModelEma
from train_policy_ppo import (
    ACTION_COLUMNS, STATE_COLUMNS, _fetch_rows, decision_action_support, paged_actions, prefix_action_tensors, prefix_policy_logits,
)


def _outputs(model, batch, paged, prefix, zero_shot_mask, full_heads, tables=None):
    state = {name: batch[name][:1] if paged else batch[name] for name in STATE_COLUMNS}
    labels = {name: batch[name][:1] if paged else batch[name]
              for name in ("true_opp_hid_bag", "true_slot_cards") if name in batch}
    options = {"training_mode": full_heads, "zero_shot_mask": zero_shot_mask}
    actions = paged_actions(batch) if paged else tuple(batch[k] for k in ACTION_COLUMNS)
    if not full_heads:
        return model(*state.values(), *actions, **options)[:6] + (None,)
    x, wdl, _, deck_logits, deck, slots, _, critic = model.encode_state(
        *state.values(), **options, apply_id_dropout=bool(model.training), precomputed_tables=tables, return_context=True)
    policy = (prefix_policy_logits(model, batch, *prefix, encoded_state=x)
              if prefix is not None else model.score_actions(x, *actions)[0])
    priv = (model.compute_privileged_wdl(labels["true_opp_hid_bag"], labels.get("true_slot_cards"), detach_public=True, context=critic)
            if "true_opp_hid_bag" in labels else None)
    return policy, wdl, F.softmax(wdl.float(), dim=-1), deck_logits, deck, slots, priv


def _batched_special_outputs(model, decisions, zero_shot_mask, tables):
    states = tuple(torch.cat([batch[key][:1] for _, batch, _, _ in decisions]) for key in STATE_COLUMNS)
    x, wdl, _, deck_logits, deck, slots, _, critic = model.encode_state(
        *states, training_mode=True, zero_shot_mask=zero_shot_mask, precomputed_tables=tables,
        apply_id_dropout=model.training, return_context=True)
    labels = [torch.cat([batch[key][:1] for _, batch, _, _ in decisions])
              if key in decisions[0][1] else None for key in ("true_opp_hid_bag", "true_slot_cards")]
    private = model.compute_privileged_wdl(*labels, detach_public=True, context=critic) if labels[0] is not None else None
    wdl_probs = F.softmax(wdl.float(), dim=-1)
    actions = [prefix_action_tensors(batch, *prefix) if prefix is not None else paged_actions(batch)
               for _, batch, _, prefix in decisions]
    result = [None] * len(decisions)
    groups = {}
    for i, action in enumerate(actions):
        groups.setdefault((action[-1].shape[1] - 1).bit_length(), []).append(i)
    for group in groups.values():
        width = max(actions[i][-1].shape[1] for i in group)
        packed = tuple(torch.cat([
            F.pad(actions[i][col], (0, 0, 0, width - actions[i][col].shape[1]) if col == 3
                  else (0, width - actions[i][col].shape[1]))
            for i in group
        ]) for col in range(len(ACTION_COLUMNS)))
        owners = torch.tensor([i for i in group for _ in range(actions[i][-1].shape[0])], device=x.device)
        logits, _ = model.score_actions(x[owners], *packed)
        offset = 0
        for i in group:
            count, size = actions[i][-1].shape
            policy = logits[offset:offset + count, :size]
            offset += count
            other = (wdl, wdl_probs, deck_logits, deck, slots, private)
            sliced = []
            for value in other:
                if value is None:
                    sliced.append(None)
                elif isinstance(value, tuple):
                    sliced.append(tuple(part[i:i + 1] for part in value))
                else:
                    sliced.append(value[i:i + 1])
            result[i] = (policy, *sliced)
    return result


def _belief_masks(model, batch, paged, zero_shot_mask):
    first = slice(0, 1) if paged else slice(None)
    clan = batch["opp_clan_idx"][first].clamp(0, 7)[:, None]
    card_clan = model.card_clan_idx[None, :]
    constructible = ~model.card_is_token[None, :] & ((clan == 0) | (card_clan == 0) | (card_clan == clan))
    if zero_shot_mask is not None:
        constructible = constructible & ~zero_shot_mask.to(constructible.device)
    candidate = constructible & (batch["obs_opp_bag"][first] < 3)
    hidden = ((batch["card_indices"][first] == -1) & ~batch["pad_mask"][first]
              & ((batch["entity_feats"][first, :, 0] - 5.0).abs() < 0.1))
    return candidate, candidate[:, None, :], hidden


@torch.no_grad()
def ensemble_teacher_targets(
    teachers, batch, temperature=1.0, zero_shot_mask=None, teacher_weights=None, *,
    paged=False, prefix=None, support=None, full_heads=False, slot_candidates=None, teacher_tables=None,
    predictions=None,
):
    if not teachers:
        raise ValueError("Snapshot distillation requires at least one teacher")
    temperature = max(1e-4, float(temperature))
    if teacher_weights is None:
        teacher_weights = [1.0] * len(teachers)
    if len(teacher_weights) != len(teachers) or any(not math.isfinite(w) or w < 0 for w in teacher_weights):
        raise ValueError("Teacher weights must be finite, nonnegative and correspond to each teacher")
    weight_sum = sum(teacher_weights)
    if weight_sum <= 0:
        raise ValueError("Teacher weights must sum to a positive value")
    if support is None:
        support = batch["legal_mask"]
    targets = [None] * (5 if full_heads else 3)
    for index, (teacher, weight) in enumerate(zip(teachers, teacher_weights)):
        tables = teacher_tables[index] if teacher_tables is not None else None
        outputs = (_outputs(teacher, batch, paged, prefix, zero_shot_mask, full_heads, tables)
                   if predictions is None else predictions[index])
        policy, _, wdl, _, deck, slots, priv = outputs
        p = F.softmax((policy.float() / temperature).masked_fill(~support, -1e9), dim=-1).masked_fill(~support, 0.0)
        target_heads = [p, wdl.float(), deck.float()]
        if full_heads:
            slot_probs = None
            if slots is not None:
                if isinstance(slots, tuple):
                    compact_logits, _, compact_active = slots
                    slot_probs = teacher.slot_log_probabilities(compact_logits, slot_candidates).exp()
                    slot_probs = slot_probs.masked_fill(~(slot_candidates & compact_active.unsqueeze(-1)), 0.0)
                else:
                    slot_probs = teacher.slot_log_probabilities(slots, slot_candidates).exp()
                    slot_probs = slot_probs.masked_fill(~slot_candidates, 0.0)
            target_heads.extend([slot_probs, F.softmax(priv.float(), dim=-1) if priv is not None else None])
        for index, value in enumerate(target_heads):
            if value is not None:
                weighted = value * (weight / weight_sum)
                targets[index] = weighted if targets[index] is None else targets[index] + weighted
    return tuple(targets)


def _distill_loss(student, teachers, batch, temperature, wdl_weight, belief_weight, zero_shot_mask,
                  teacher_weights, *, paged=False, prefix=None, support=None, student_tables=None, teacher_tables=None,
                  cached_targets=None, student_outputs=None, grouped_decisions=None):
    temperature = max(1e-4, float(temperature))
    if support is None:
        support = batch["legal_mask"]
    constructible, slot_candidates, hidden = _belief_masks(student, batch, paged, zero_shot_mask)
    targets = cached_targets
    if targets is None:
        targets = ensemble_teacher_targets(
            teachers, batch, temperature, zero_shot_mask, teacher_weights, paged=paged,
            prefix=prefix, support=support, full_heads=True, slot_candidates=slot_candidates, teacher_tables=teacher_tables)
    else:
        targets = tuple(value.to(hidden.device, dtype=torch.float32) if value is not None else None for value in targets)
    target_pol, target_wdl, target_deck, target_slots, target_priv = targets
    outputs = (_outputs(student, batch, paged, prefix, zero_shot_mask, True, student_tables)
               if student_outputs is None else student_outputs)
    policy, wdl, _, deck_logits, deck, slots, priv = outputs
    log_p = F.log_softmax((policy.float() / temperature).masked_fill(~support, -1e9), dim=-1)
    free = support.sum(dim=-1) > 1
    cross_entropy = -(target_pol * log_p.masked_fill(~support, 0.0)).sum(dim=-1)
    def masked_mean(values, mask):
        if values.numel() == 0:
            return values.new_zeros(())
        weighted = values * mask
        if grouped_decisions is None:
            return weighted.sum() / mask.sum().clamp_min(1)
        sums = weighted.reshape(grouped_decisions, -1).sum(dim=-1)
        counts = mask.reshape(grouped_decisions, -1).sum(dim=-1)
        return (sums / counts.clamp_min(1)).sum()

    pol_loss = masked_mean(cross_entropy, free) * temperature ** 2
    wdl_error = -(target_wdl * F.log_softmax(wdl.float(), dim=-1)).sum(dim=-1)
    wdl_loss = wdl_error.mean() if grouped_decisions is None else wdl_error.sum()
    first = slice(0, 1) if paged else slice(None)
    remaining = (3.0 - batch["obs_opp_bag"][first].float()).clamp_min(1.0)
    target_frac = (target_deck.float() / remaining).clamp(0.0, 1.0)
    bel_error = F.binary_cross_entropy_with_logits(
        deck_logits.float(), target_frac, reduction="none")
    bel_loss = masked_mean(bel_error, constructible)
    slot_loss = wdl_loss.new_zeros(())
    if slots is not None and target_slots is not None:
        target_slots = target_slots.float()
        if isinstance(slots, tuple):
            compact_logits, _, compact_active = slots
            valid = compact_active & slot_candidates.any(dim=-1)
            slot_logp = student.slot_log_probabilities(compact_logits, slot_candidates)
            if cached_targets is not None and target_slots.ndim == 2:
                slot_logp = slot_logp[compact_active]
                valid = valid[compact_active]
        else:
            valid = hidden & slot_candidates.any(dim=-1)
            slot_logp = student.slot_log_probabilities(slots, slot_candidates)
            if cached_targets is not None and target_slots.ndim == 2:
                slot_logp = slot_logp[hidden]
                valid = valid[hidden]
        # V5 修复：直接在 log_softmax 空间计算槽位蒸馏 KL，彻底消除概率空间 smoothing 导致的 10x~1000x 梯度消失
        target_slots = target_slots / target_slots.sum(dim=-1, keepdim=True).clamp_min(1e-20)
        divergence = F.kl_div(slot_logp, target_slots, reduction="none").sum(dim=-1)
        slot_loss = masked_mean(divergence, valid)
    priv_loss = wdl_loss.new_zeros(())
    if priv is not None and target_priv is not None:
        first = slice(0, 1) if paged else slice(None)
        valid = batch["outcome_valid"][first] if "outcome_valid" in batch else torch.ones_like(priv[:, 0])
        divergence = F.kl_div(F.log_softmax(priv.float(), dim=-1), target_priv, reduction="none").sum(dim=-1)
        priv_loss = masked_mean(divergence, valid)
    loss = pol_loss + wdl_weight * wdl_loss + belief_weight * (bel_loss + slot_loss) + 0.5 * priv_loss
    return {"loss": loss, "pol_loss": pol_loss, "wdl_loss": wdl_loss, "bel_loss": bel_loss,
            "slot_loss": slot_loss, "priv_loss": priv_loss}


def _special_batch_loss(student, decisions, outputs, targets, temperature, zero_shot_mask, wdl_weight=1.0, belief_weight=0.25):
    groups = {}
    for index, (_, _, support, _) in enumerate(decisions):
        slots = targets[index][3]
        groups.setdefault((tuple(support.shape), -1 if slots is None else slots.shape[0]), []).append(index)

    losses = []
    for indices in groups.values():
        keys = ("opp_clan_idx", "obs_opp_bag", "card_indices", "pad_mask", "entity_feats", "outcome_valid")
        batch = {key: torch.cat([decisions[i][1][key][:1] for i in indices])
                 for key in keys if key in decisions[indices[0]][1]}
        support = torch.cat([decisions[i][2] for i in indices])
        # 267.md P0-3：当 prefix_conditioned=False 时 policy 为 [1, A] 而 support 为 [K, A]，拼接前按 support 展开防维度崩溃
        output_cols = list(zip(*(outputs[i] for i in indices)))
        pol_parts = [
            col.expand(decisions[idx][2].shape[0], -1) if (col.shape[0] == 1 and decisions[idx][2].shape[0] > 1) else col
            for idx, col in zip(indices, output_cols[0])
        ]
        output = (torch.cat(pol_parts),) + tuple(
            tuple(torch.cat(parts) for parts in zip(*columns))
            if isinstance(columns[0], tuple)
            else (torch.cat(columns) if columns[0] is not None else None)
            for columns in output_cols[1:]
        )
        target = tuple(torch.cat(columns) if columns[0] is not None else None
                       for columns in zip(*(targets[i] for i in indices)))
        losses.append(_distill_loss(student, None, batch, temperature, wdl_weight, belief_weight, zero_shot_mask, None,
                                    support=support, cached_targets=target, student_outputs=output,
                                    grouped_decisions=len(indices))["loss"])
    return torch.stack(losses).sum()


def _step(student, optimizer, ema, zero_shot_mask, scaler):
    optimizers = list(optimizer.parts)
    scaled = scaler is not None and scaler.is_enabled()
    if zero_shot_mask is not None:
        ids = student.ast_enc.id_residual
        holdout = zero_shot_mask.to(device=ids.device)
        if ids.grad is not None:
            ids.grad[holdout] = 0.0
    if scaled:
        for part in optimizers:
            scaler.unscale_(part)
    use_cuda = next(student.parameters()).is_cuda
    clip_groups = [
        ([p for g in part.param_groups for p in g["params"]], 10.0 if part is getattr(optimizer, "muon", None) else 2.0)
        for part in optimizers
    ]
    norms = [torch.nn.utils.clip_grad_norm_(params, limit, error_if_nonfinite=not use_cuda)
             for params, limit in clip_groups]
    # 249.md 2.1 修复：BF16 下 scaled=False 不得短路有限性检查，杜绝 NaN/Inf 毒化学生权重与 EMA
    updated = bool(torch.stack(norms).isfinite().all().item())
    if not updated and not use_cuda:
        raise RuntimeError("Non-finite distillation gradient norm")
    if updated:
        for part in optimizers:
            scaler.step(part) if scaled else part.step()
        if zero_shot_mask is not None:
            with torch.no_grad():
                ids[holdout] = 0.0
        if ema is not None:
            ema.update(student)
    if scaled:
        scaler.update()
    return updated


def _backward(student, teachers, batch, optimizer, ema, temperature, wdl_weight, belief_weight,
              zero_shot_mask, scaler, teacher_weights, step_optimizer=True, loss_scale=1.0,
              sync_metrics=True, **options):
    student.train()
    device = next(student.parameters()).device
    use_amp = device.type == "cuda"
    dtype = cuda_amp_dtype(device) if use_amp else torch.float16
    if scaler is None:
        if use_amp and dtype == torch.float16 and not step_optimizer:
            raise ValueError("Accumulated FP16 distillation requires a shared GradScaler")
        scaler = torch.amp.GradScaler("cuda", enabled=use_amp and dtype == torch.float16)
    if step_optimizer:
        optimizer.zero_grad()
    with torch.amp.autocast(device_type=device.type, dtype=dtype, enabled=use_amp):
        metrics = _distill_loss(student, teachers, batch, temperature, wdl_weight, belief_weight,
                                zero_shot_mask, teacher_weights, **options)
    scaler.scale(metrics["loss"] * loss_scale).backward()
    updated = False
    if step_optimizer:
        updated = _step(student, optimizer, ema, zero_shot_mask, scaler)
    if sync_metrics:
        return {name: float(value.detach()) for name, value in metrics.items()}
    return {name: value.detach() for name, value in metrics.items()}, updated


def distill_step(student, teachers, batch, optimizer, ema=None, temperature=1.0, wdl_weight=1.0,
                 belief_weight=0.25, zero_shot_mask=None, scaler=None, teacher_weights=None, teacher_tables=None):
    return _backward(student, teachers, batch, optimizer, ema, temperature, wdl_weight, belief_weight,
                     zero_shot_mask, scaler, teacher_weights, teacher_tables=teacher_tables)


def distill_multipage_decision(
    student, teachers, decision_pages_batch, optimizer, ema=None, temperature=1.0, wdl_weight=1.0,
    belief_weight=0.25, zero_shot_mask=None, step_optimizer=True, loss_scale=1.0, teacher_weights=None,
    scaler=None, student_tables=None, teacher_tables=None, sync_metrics=True,
):
    batch = decision_pages_batch
    support, prefix = _decision_support(batch)
    return _backward(student, teachers, batch, optimizer, ema, temperature, wdl_weight, belief_weight,
                     zero_shot_mask, scaler, teacher_weights, step_optimizer, loss_scale,
                     sync_metrics=sync_metrics, paged=True, prefix=prefix, support=support,
                     student_tables=student_tables, teacher_tables=teacher_tables)


def _decision_support(batch):
    legal = batch["legal_mask"].flatten()
    support = legal.unsqueeze(0)
    prefix = None
    order = batch.get("selection_order")
    if order is not None and order.any():
        phase = int(batch["phase_flag"][0])
        support, selected = decision_action_support(
            legal, batch["act_kinds"].flatten(), order.flatten(), phase, int(batch["min_selections"][0]), None)
        if "prefix_conditioned" in batch and bool(batch["prefix_conditioned"][0]):
            prefix = (order.flatten(), selected, phase, int(batch["max_selections"][0]))
    return support, prefix


def main():
    parser = argparse.ArgumentParser(description="Reshadow-Omega V2 Snapshot Pool Distillation")
    parser.add_argument("--ast-bank", required=True)
    parser.add_argument("--teachers", nargs="+", required=True, help="List of teacher .pt checkpoints")
    parser.add_argument("--student-init", default=None, help="Optional initial student .pt (defaults to last teacher)")
    parser.add_argument("--otraj", nargs="+", required=True, help="OTRAJ004 trajectory files")
    parser.add_argument("--out-pt", required=True)
    parser.add_argument("--out-rnet", required=True)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--temperature", type=float, default=1.2)
    parser.add_argument("--wdl-weight", type=float, default=1.0)
    parser.add_argument("--belief-weight", type=float, default=0.25)
    parser.add_argument("--d-model", type=int)
    parser.add_argument("--n-heads", type=int)
    parser.add_argument("--n-layers", type=int)
    parser.add_argument("--arch-version", type=int)
    parser.add_argument("--held-out-card-ids", type=int, nargs="*", default=[])
    parser.add_argument("--held-out-core", type=int, nargs="+", action="append", default=[])
    parser.add_argument("--enforce-zero-shot", action="store_true")
    parser.add_argument("--mask-mulligan-heuristics", action="store_true")
    parser.add_argument("--lr-adam", type=float, default=1e-4)
    parser.add_argument("--lr-muon", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-2)
    parser.add_argument("--seed", type=int, default=20260417)
    args = parser.parse_args()
    if args.epochs < 1 or args.batch_size < 1 or not math.isfinite(args.temperature) or args.temperature <= 0:
        parser.error("Distillation requires positive epochs, batch size and finite temperature")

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

    def load_model(checkpoint):
        bank = dict(ast_bank)
        use_checkpoint_semantics(bank, checkpoint)
        inferred = infer_model_config_from_checkpoint(checkpoint)
        d_model, n_heads, n_layers, version = (
            default if override is None else override for default, override in
            zip(inferred, (args.d_model, args.n_heads, args.n_layers, args.arch_version)))
        model = ReshadowOmegaModel(bank, d_model, n_heads, n_layers, arch_version=version).to(device)
        load_compatible_state_dict(model, checkpoint, bank, device)
        return model

    init_path = args.student_init or args.teachers[-1]
    student = load_model(init_path)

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
        zero_shot_mask = torch.zeros(student.num_cards, dtype=torch.bool, device=device)
        zero_shot_mask[held_out_indices] = True
    if args.enforce_zero_shot and not exposure_audit["clean"]:
        raise ValueError(f"Zero-shot holdout isolation violated in distillation data: {exposure_audit}")

    opt = HybridMuonAdamW(
        student,
        lr_adam=float(getattr(args, "lr_adam", 1e-4)),
        lr_muon=float(getattr(args, "lr_muon", 1e-3)),
        weight_decay=float(getattr(args, "weight_decay", 1e-2)),
        separate_privileged_critic=True,
    )
    use_amp = device.type == "cuda"
    amp_dtype = cuda_amp_dtype(device) if use_amp else torch.float16
    shared_scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))

    from train_policy_ppo import _build_multipage_groups
    tensors = dataset["tensors"]
    multi_groups = _build_multipage_groups(tensors)
    valid_rows = tensors["outcome_valid"].bool() if "outcome_valid" in tensors else torch.ones(n, dtype=torch.bool)
    online = valid_rows & tensors["is_online"].bool()
    has_order = (tensors["selection_order"] != 0).any(dim=-1)
    structured_phase = (tensors["phase_flag"] == 1) | (tensors["phase_flag"] == 2)
    single_online = online & (tensors["page_count"] == 1)
    single_structured = single_online & has_order
    # 264.md §3.1.5：保留无 selection_order 的单页换牌/抉择行（如全保留换牌），避免静默丢弃
    single_idx = torch.nonzero(single_online & ~has_order, as_tuple=True)[0]
    structured_decisions = [[r] for r in torch.nonzero(single_structured, as_tuple=True)[0].tolist()]
    valid_multi = [rows for rows in multi_groups.values()
                   if online[rows].any() and (not structured_phase[rows[0]] or has_order[rows].any())]
    special_decisions = valid_multi + structured_decisions
    if len(single_idx) > 1:
        single_idx = single_idx[torch.randperm(len(single_idx))]
    if len(special_decisions) > 1:
        special_decisions = [special_decisions[i] for i in torch.randperm(len(special_decisions)).tolist()]
    state_columns = (*STATE_COLUMNS, *ACTION_COLUMNS, "true_opp_hid_bag", "true_slot_cards", "outcome_valid")
    decision_columns = ("legal_mask", "act_kinds", "selection_order", "phase_flag", "min_selections",
                        "max_selections", "prefix_conditioned")

    schedule = [("single", single_idx[i:i + args.batch_size]) for i in range(0, len(single_idx), args.batch_size)]
    schedule += [("special", range(i, min(i + args.batch_size, len(special_decisions))))
                 for i in range(0, len(special_decisions), args.batch_size)]
    if not schedule:
        raise ValueError("No valid decisions for snapshot distillation")

    # Precompute special decision support/prefix once on CPU instead of repeating per teacher & epoch.
    special_meta_cache = {}
    for dec_idx in range(len(special_decisions)):
        rows = torch.tensor(special_decisions[dec_idx], dtype=torch.long)
        meta = {k: _fetch_rows(tensors, k, rows) for k in decision_columns if k in tensors}
        support, prefix = _decision_support(meta)
        special_meta_cache[dec_idx] = (rows, int(meta["phase_flag"][0]), support, prefix)

    def prepare(kind, payload):
        if kind == "single":
            batch = {k: _fetch_rows(tensors, k, payload) for k in state_columns if k in tensors}
            if args.mask_mulligan_heuristics and "phase_flag" in tensors:
                mull = _fetch_rows(tensors, "phase_flag", payload) == 1
                if bool(mull.any()):
                    batch["act_feats"] = batch["act_feats"].clone()
                    batch["act_feats"][mull, :, 5:7] = 0
            return {k: v.to(device, non_blocking=True) for k, v in batch.items()}, None, None
        rows, phase0, support, prefix = special_meta_cache[payload]
        if prefix is not None:
            order, selected, phase, maximum = prefix
            prefix = (order.to(device), selected.to(device), phase, maximum)
        batch = {k: _fetch_rows(tensors, k, rows) for k in state_columns if k in tensors}
        if args.mask_mulligan_heuristics and phase0 == 1:
            batch["act_feats"] = batch["act_feats"].clone()
            batch["act_feats"][:, :, 5:7] = 0
        return {k: v.to(device) for k, v in batch.items()}, support.to(device), prefix

    def prepare_special_batch(payload):
        items = [special_meta_cache[dec] for dec in payload]
        all_rows = torch.cat([it[0] for it in items], dim=0)
        lengths = [len(it[0]) for it in items]
        gpu_cols = {k: _fetch_rows(tensors, k, all_rows).to(device, non_blocking=True)
                    for k in state_columns if k in tensors}
        decisions = []
        offset = 0
        for dec, (_, phase0, support, prefix), length in zip(payload, items, lengths):
            batch = {k: v[offset:offset + length] for k, v in gpu_cols.items()}
            if args.mask_mulligan_heuristics and phase0 == 1:
                af = batch["act_feats"].clone()
                af[:, :, 5:7] = 0
                batch["act_feats"] = af
            if prefix is not None:
                order, selected, phase, maximum = prefix
                prefix_dev = (order.to(device, non_blocking=True), selected.to(device, non_blocking=True), phase, maximum)
            else:
                prefix_dev = None
            decisions.append((dec, batch, support.to(device, non_blocking=True), prefix_dev))
            offset += length
        return decisions

    n_teachers = len(args.teachers)
    raw_tw = [math.exp(0.8 * i / max(1, n_teachers - 1)) for i in range(n_teachers)]
    teacher_weights = [w / sum(raw_tw) for w in raw_tw]
    # 264.md §3.1.5：流式逐个加载教师模型累加目标（教师显存直降 K×）；严守 259/261/262 禁用 float16，仅用 BF16/FP32
    cache = {}
    with torch.no_grad():
        for t_idx, (path, tw) in enumerate(zip(args.teachers, teacher_weights)):
            teacher = load_model(path).eval()
            with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                tbl = teacher.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
                for si, (kind, payload) in enumerate(schedule):
                    paged = kind == "special"
                    decisions = prepare_special_batch(payload) if paged else [(None, *prepare(kind, payload))]
                    t_preds = _batched_special_outputs(teacher, decisions, zero_shot_mask, tbl) if paged else [None]
                    for dec_idx, (decision, batch, support, prefix) in enumerate(decisions):
                        _, candidates, hidden = _belief_masks(teacher, batch, paged, zero_shot_mask)
                        preds = [t_preds[dec_idx]] if paged else None
                        target = ensemble_teacher_targets(
                            [teacher], batch, args.temperature, zero_shot_mask, [1.0],
                            paged=paged, prefix=prefix, support=support, full_heads=True,
                            slot_candidates=candidates, teacher_tables=[tbl],
                            predictions=preds)
                        key = (si, decision)
                        def _compact_slot_target(val):
                            # 267.md P1-5：修复紧凑 9 槽 (9 != 64) 导致槽位压缩死代码的问题，立省 50%-80% 蒸馏缓存内存
                            if val.ndim != 3:
                                return val
                            if val.shape[1] == hidden.shape[1]:
                                return val[hidden]
                            c_ord = torch.topk(hidden.to(torch.int8), k=val.shape[1], dim=1, largest=True, sorted=False).indices
                            return val[hidden.gather(1, c_ord)]

                        if t_idx == 0:
                            stored = []
                            for i, value in enumerate(target):
                                if value is None:
                                    stored.append(None)
                                else:
                                    v = _compact_slot_target(value) if i == 3 else value
                                    stored.append((v.float() * tw).cpu() if v.is_floating_point() else v.cpu())
                            cache[key] = stored
                        else:
                            stored = cache[key]
                            for i, value in enumerate(target):
                                if value is not None and stored[i] is not None and value.is_floating_point():
                                    v = _compact_slot_target(value) if i == 3 else value
                                    stored[i].add_(v.float().cpu(), alpha=tw)
            del teacher, tbl
            if device.type == "cuda":
                torch.cuda.empty_cache()

    scheduled_updates = len(schedule) * args.epochs
    ema_decay = min(0.995, 1.0 - 4.0 / max(20, scheduled_updates))
    ema = ModelEma(student, decay=ema_decay, warmup_steps=scheduled_updates // 4)
    warmup = max(1, math.ceil(scheduled_updates * .1))

    def lr_scale(step):
        if step < warmup:
            return (step + 1) / warmup
        return .5 * (1 + math.cos(math.pi * (step - warmup) / max(1, scheduled_updates - warmup)))

    scheduler = [torch.optim.lr_scheduler.LambdaLR(part, lr_scale) for part in opt.parts]
    for epoch in range(args.epochs):
        sched_perm = torch.randperm(len(schedule)).tolist()
        epoch_loss_sum = torch.zeros((), device=device)
        epoch_weight_sum = 0
        for si in sched_perm:
            kind, payload = schedule[si]
            if kind == "single":
                batch, _, _ = prepare(kind, payload)
                n_dec = len(payload)
                m_dict, stepped = _backward(
                    student, None, batch, opt, ema=ema, temperature=args.temperature, wdl_weight=args.wdl_weight,
                    belief_weight=args.belief_weight, zero_shot_mask=zero_shot_mask, scaler=shared_scaler,
                    teacher_weights=None, cached_targets=cache[si, None], sync_metrics=False,
                    loss_scale=n_dec / args.batch_size)
                batch_loss_sum = m_dict["loss"] * n_dec
            else:
                opt.zero_grad()
                student.train()
                n_dec = len(payload)
                decisions = prepare_special_batch(payload)
                with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                    outputs = _batched_special_outputs(student, decisions, zero_shot_mask, None)
                    targets = [cache[si, decision] for decision in payload]
                    loss = _special_batch_loss(
                        student, decisions, outputs, targets, args.temperature, zero_shot_mask,
                        wdl_weight=args.wdl_weight, belief_weight=args.belief_weight,
                    )
                shared_scaler.scale(loss / args.batch_size).backward()
                batch_loss_sum = loss.detach()
                stepped = _step(student, opt, ema, zero_shot_mask, shared_scaler)
            if stepped:
                epoch_loss_sum += batch_loss_sum
                epoch_weight_sum += n_dec
                for schedule_lr in scheduler:
                    schedule_lr.step()
        avg_loss = float(epoch_loss_sum.item()) / max(1, epoch_weight_sum)
        print(f"[distill] epoch={epoch+1}/{args.epochs} avg_loss={avg_loss:.4f} decisions={epoch_weight_sum} multipage={len(multi_groups)} teacher_w={[round(w, 3) for w in teacher_weights]}")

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
