"""Reshadow V9 — End-to-End Training Campaign Runner (Sections 5, 7.1, 7.2 & 8).

Supports:
  - Phase `s0`: Warm-start S_0 on fresh engine public transitions + mild temperature-softened
    self-play bootstrap (bounded logit gap so L_pair is never paralyzed by overconfident init).
  - Phase `diag71`: Section 7.1 1,088-parent Teacher Exit Curve J_g(k) + Four-Cell Diagnostic
    (A/B/C/D, D-C, B-A, interaction + paired bootstrap 95% CI).
  - Phase `compare72`: Section 7.2 head-to-head comparison from IDENTICAL S_0, backbone,
    and compute budget cap:
      * Group A: Search Distillation (soft target ~ pi_g * exp(eta * Q_T) on compared actions)
      * Group B: Uniform Handoff + Student Rollout
      * Group C: V9 Backward Handoff + Student Rollout (tail-half h_{uv} scheduler)
  - Phase `train_c`: Continuous V9 (Group C) multi-generation training with periodic frozen
    diagnostic exit curve, zero-search evaluation, and resumable full-state checkpoints.
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import gc
import hashlib
import json
import math
import os
import shlex
import time
from collections import deque
from contextlib import nullcontext
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn.functional as F

from .losses import (
    V9LossConfig,
    compute_group_a_distill_loss,
    compute_v9_loss,
)
from .model import ReshadowV9Model, V9ModelConfig
from .scheduler import bisect_active_k_grid, compute_backward_k_weights, paired_bootstrap_ci95, summarize_four_cell
from .schema import OBSERVATION_SCHEMA, V9FeatureSpec, V9RuleGraphData
from .paired_evidence import read_history, weights_sha256
from . import ladder, resource_guard
from . import r127_bootstrap
from .wave_client import (
    HandoffSample,
    collate_samples_to_batch,
    run_v9_wave,
    save_three_part_records,
)


def split_decksearch_command(command):
    # POSIX shlex eats backslashes in a Windows path before Popen sees it.
    lexer=shlex.shlex(command,posix=True)
    lexer.whitespace_split=True
    lexer.commenters=""
    if os.name=="nt":
        lexer.escape=""
    result=list(lexer)
    if not result:
        raise ValueError("empty --decksearch-cmd")
    return result


def _save_json(path: Path, obj: Dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _module_grad_norms(model: ReshadowV9Model) -> Dict[str, float]:
    groups = {
        "rule_encoder": model.rule_encoder,
        "event_memory": model.event_memory,
        "state_layers": model.state_layers,
        "action_scorer": model.action_scorer,
        "wdl_head": model.wdl_head,
        "event_aux_head": model.event_aux_head,
    }
    if model.interpreter is not None:
        groups["rule_program"] = model.interpreter
        groups["entity_history"] = model.entity_history
        groups["entity_merge"] = model.entity_merge
    # One host synchronization per report instead of one per parameter.
    norms=[]
    for mod in groups.values():
        live=[p.grad.detach() for p in mod.parameters() if p.grad is not None]
        norms.append(torch.linalg.vector_norm(torch.stack([x.float().norm() for x in live]))
                     if live else next(model.parameters()).new_zeros((),dtype=torch.float32))
    return dict(zip(groups,torch.stack(norms).tolist()))


def _validate_tensors(model, state):
    """Preflight the whole payload: load_state_dict can copy a prefix before it raises."""
    expected=model.state_dict()
    if not isinstance(state,dict) or expected.keys()!=state.keys():
        raise ValueError("checkpoint tensor set differs")
    finite=[]
    for key, ref in expected.items():
        value=state[key]
        if (not torch.is_tensor(value) or value.layout!=torch.strided or value.shape!=ref.shape
                or value.dtype!=ref.dtype or value.is_meta):
            raise ValueError("checkpoint tensor shape or dtype differs: "+key)
        if value.is_floating_point():
            finite.append(torch.isfinite(value).all())
    if finite and not bool(torch.stack(finite).all()):
        raise ValueError("non-finite checkpoint weights")


def _validate_adam(saved, model):
    # Do not let negative/non-finite variances or malformed counters poison the next step.
    source=[p for g in saved["param_groups"] for p in g["params"]]
    if source!=list(range(len(source))) or set(saved["state"])-set(source):
        raise ValueError("invalid optimizer parameter IDs")
    checks={}
    params=iter(model.parameters())
    for group in saved["param_groups"]:
        for name in ("lr","eps","weight_decay"):
            if name not in group or not math.isfinite(float(group[name])) or float(group[name])<0:
                raise ValueError("invalid optimizer scalar: "+name)
        if len(group.get("betas",()))!=2 or any(not 0<=v<1 for v in group["betas"]):
            raise ValueError("invalid optimizer betas")
        moments=["exp_avg","exp_avg_sq"]+(["max_exp_avg_sq"] if group.get("amsgrad") else [])
        for key in group["params"]:
            param=next(params)
            if key not in saved["state"]:
                continue  # parameters with no gradient need not have slots
            slot=saved["state"][key]
            step=slot.get("step") if isinstance(slot,dict) else None
            if not torch.is_tensor(step) or step.ndim!=0 or step.is_meta or not step.is_floating_point():
                raise ValueError("invalid Adam step")
            checks.setdefault(step.device,[]).append(torch.isfinite(step) & (step>=0) & (step==step.floor()))
            for name in moments:
                value=slot.get(name)
                if (not torch.is_tensor(value) or value.layout!=torch.strided or value.is_meta
                        or value.shape!=param.shape or value.dtype!=param.dtype):
                    raise ValueError("invalid Adam moments")
                good=torch.isfinite(value).all()
                if name!="exp_avg":
                    good=good & (value>=0).all()
                checks.setdefault(value.device,[]).append(good)
    if any(not bool(torch.stack(values).all()) for values in checks.values()):
        raise ValueError("invalid Adam moments or step")


def _save_checkpoint(
    path: Path,
    model: ReshadowV9Model,
    optimizer: Optional[torch.optim.Optimizer],
    meta: Dict,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "observation": OBSERVATION_SCHEMA,
        "version": "reshadow-v9-tree-2" if model.cfg.rule_format=="tree-v1" else "reshadow-v9-02",
        "cfg": model.cfg.__dict__,
        "spec": model.spec.__dict__,
        "state_dict": {k: v.cpu() for k, v in model.state_dict().items()},
        "optimizer": optimizer.state_dict() if optimizer is not None else None,
        # The same JSON-native values go to the checkpoint and its commit receipt.
        "meta": json.loads(json.dumps(meta, allow_nan=False)),
    }
    _validate_tensors(model,payload["state_dict"])
    if isinstance(optimizer,torch.optim.AdamW):
        _validate_adam(payload["optimizer"],model)
    tmp = path.with_suffix(path.suffix + ".tmp")
    torch.save(payload, tmp)
    tmp.replace(path)


def load_checkpoint(
    path: Path,
    device: torch.device | str,
    existing_model: Optional[ReshadowV9Model] = None,
    optimizer: Optional[torch.optim.Optimizer] = None,
    *,
    expected_meta: Optional[Dict] = None,
) -> Tuple[ReshadowV9Model, Dict]:
    # AdamW(host step, non-capturable/non-fused) keeps the step's loaded device.
    # Stage on CPU; load_state_dict moves weights and parameter-shaped moments.
    ck = torch.load(path, map_location="cpu", weights_only=True)
    if expected_meta is not None and ck.get("meta") != expected_meta:
        raise ValueError("checkpoint and generation summary disagree")
    cfg = V9ModelConfig(**ck["cfg"])
    expected = "reshadow-v9-tree-2" if cfg.rule_format=="tree-v1" else "reshadow-v9-02"
    if (ck.get("version") != expected or ck.get("observation") != OBSERVATION_SCHEMA
            or ck.get("spec") != V9FeatureSpec().__dict__):
        raise ValueError("V9 rule or public observation layout changed; start in a fresh directory")
    if existing_model is not None and cfg != existing_model.cfg:
        raise ValueError("resume model geometry differs from this campaign")
    if optimizer is not None:
        if existing_model is None:
            raise ValueError("optimizer resume needs its existing model")
        live = [id(p) for g in optimizer.param_groups for p in g["params"]]
        if live != [id(p) for p in existing_model.parameters()]:
            raise ValueError("optimizer is not bound to the resumed model in parameter order")
        saved = ck.get("optimizer")
        if not isinstance(saved, dict) or not saved.get("state") or not saved.get("param_groups"):
            raise ValueError("optimizer state missing; weights-only files cannot resume a generation")
        groups = [len(g["params"]) for g in optimizer.param_groups]
        if [len(g["params"]) for g in saved["param_groups"]] != groups:
            raise ValueError("incompatible optimizer parameter groups")
        if isinstance(optimizer, torch.optim.AdamW):
            _validate_adam(saved, existing_model)
    if existing_model is not None:
        model = existing_model
    else:
        spec = V9FeatureSpec(**ck["spec"])
        model = ReshadowV9Model(cfg=cfg, spec=spec).to(device)
    _validate_tensors(model,ck.get("state_dict"))
    model.load_state_dict(ck["state_dict"])
    model.invalidate_rule_cache()
    if optimizer is not None:
        optimizer.load_state_dict(ck["optimizer"])
    return model, ck.get("meta", {})


def _commit_generation(ckpt_path, model, opt, rec):
    """Publish the summary last, after the model and optimizer have been saved."""
    if not opt.state or rec.get("train", {}).get("steps", 0) < 1:
        raise ValueError("refusing to publish a generation without optimizer progress")
    _save_checkpoint(ckpt_path, model, opt, rec)
    rec["checkpoint_sha256"] = r127_bootstrap.file_digest(ckpt_path)
    _save_json(ckpt_path.parent / "summary.json", rec)


def _resume_generation(ckpt_path, device, model, opt, *, group, generation, parent, campaign):
    summary = ckpt_path.parent / "summary.json"
    if not ckpt_path.exists() or not summary.exists():
        raise ValueError("incomplete generation; preserve the files and restore the matching pair")
    rec = json.loads(summary.read_text(encoding="utf-8"))
    required = dict(group=group, generation=generation, parent_sha256=parent, campaign_sha256=campaign)
    if any(rec.get(k) != v for k, v in required.items()) or rec.get("train", {}).get("steps", 0) < 1:
        raise ValueError("checkpoint is not the next generation in this campaign")
    digest = rec.pop("checkpoint_sha256", None)
    if digest != r127_bootstrap.file_digest(ckpt_path):
        raise ValueError("checkpoint digest differs from its generation receipt")
    load_checkpoint(ckpt_path, device, existing_model=model, optimizer=opt, expected_meta=rec)
    return dict(rec, checkpoint_sha256=digest)


def _build_adaptive_batches(
    samples: List[HandoffSample],
    batch_size: int,
    max_action_budget: int,
    rng: np.random.Generator,
) -> List[List[HandoffSample]]:
    """Length-bucketed minibatches capping B * max(A) to prevent VRAM spikes on 2000+ action menus."""
    order = np.argsort([s.legal.shape[0] for s in samples])
    # Shuffle within local buckets of size 4 * batch_size for stochasticity without massive padding waste
    bucket_w = max(batch_size * 4, 16)
    indices: List[int] = []
    for s in range(0, len(order), bucket_w):
        blk = order[s : s + bucket_w].copy()
        rng.shuffle(blk)
        indices.extend(int(i) for i in blk)

    batches: List[List[HandoffSample]] = []
    cur: List[HandoffSample] = []
    cur_max_a = 1
    for idx in indices:
        samp = samples[idx]
        a_len = max(1, int(samp.legal.shape[0]))
        next_max_a = max(cur_max_a, a_len)
        event_width = max(len(getattr(s, "event", ())) for s in (*cur, samp))
        if cur and (len(cur) >= batch_size or (len(cur) + 1) * next_max_a > max_action_budget or
                    (len(cur)+1)*event_width > max(6144, 192*batch_size)):
            batches.append(cur)
            cur = [samp]
            cur_max_a = a_len
        else:
            cur.append(samp)
            cur_max_a = next_max_a
    if cur:
        batches.append(cur)
    rng.shuffle(batches)
    return batches


def _build_balanced_pair_value_batches(
    samples: List[HandoffSample],
    batch_size: int,
    max_action_budget: int,
    rng: np.random.Generator,
    group_mode: str,
) -> List[List[HandoffSample]]:
    """Parent sampling unit: a single cut or a linked ladder plus one free continuation.
    A root is neither replicated to fill a batch nor detached from its value row.
    Randomize *before* budget packing; no position is selected by its return.
    """
    if batch_size < 1 or max_action_budget < 1:
        raise ValueError("batch and action budgets must be positive")
    parents = {}
    for item in samples:
        root, free = parents.setdefault(item.parent_id, ([], []))
        (root if item.is_handoff else free).append(item)
    order = sorted(parents)
    rng.shuffle(order)
    batches, batch, width = [], [], 0
    for pid in order:
        root, free = parents[pid]
        if len(root)>1:
            if (group_mode!="C" or len(root)>batch_size or
                    [s.baseline_role for s in root]!=list(range(2,2+len(root))) or
                    [s.proposal_role for s in root[:-1]]!=[s.baseline_role for s in root[1:]] or
                    root[-1].proposal_role not in (0,1) or
                    any(u.k>=v.k for u,v in zip(root,root[1:]))):
                raise ValueError("unlinked handoffs in a parent")
        group = root[:]
        if free and (not group or (len(group)<batch_size and group_mode!="A")):
            group.append(free[int(rng.integers(len(free)))])
        new_width = max(len(s.legal) for s in group)
        if len(group)>1 and new_width*len(group)>max_action_budget and len(group)>len(root):
            group=root[:]
            new_width=max(len(s.legal) for s in group)
        if len(group)>1 and new_width*len(group)>max_action_budget:
            raise ValueError("increase max-action-budget to keep a ladder parent together")
        event_width = max(len(getattr(s, "event", ())) for s in (*batch,*group))
        if batch and (len(batch)+len(group)>batch_size or
                      max(width,new_width)*(len(batch)+len(group))>max_action_budget or
                      event_width*(len(batch)+len(group))>max(6144,192*batch_size)):
            batches.append(batch)
            batch,width = [],0
        # Dynamic menu chunks handle a single oversized parent. Do not crop its actions.
        batch.extend(group)
        width = max(width,new_width)
    if batch:
        batches.append(batch)
    return batches


def train_epoch_on_samples(
    model: ReshadowV9Model,
    optimizer: torch.optim.Optimizer,
    rule_graph: V9RuleGraphData,
    samples: List[HandoffSample],
    device: torch.device | str,
    loss_cfg: V9LossConfig,
    group_mode: str = "C",
    batch_size: int = 32,
    epochs: int = 2,
    grad_clip: float = 1.5,
    seed: int = 20261214,
    amp_bf16: bool = False,
    max_action_budget: int = 16384,
    max_updates: int = 256,
    paired_response=None,
) -> Dict:
    """Full-parameter update across ALL active V9 modules with balanced pair/value batches & NaN/Inf guard."""
    if not samples:
        return {"steps": 0, "skipped_nonfinite": 0, "loss": 0.0, "pair_samples": 0, "value_samples": 0}

    if not all(s.training_eligible for s in samples):
        raise ValueError("a diagnostic sample cannot enter an update")
    rng = np.random.default_rng(seed)
    model.train()
    model.invalidate_rule_cache()

    dev_obj = torch.device(device)
    use_amp = bool(amp_bf16 and dev_obj.type == "cuda")

    total_loss = 0.0
    total_pair = 0.0
    total_wdl = 0.0
    total_kl = 0.0
    total_event = 0.0
    total_family, family_rows, family_free = 0.0, 0, 0
    steps = 0
    skipped_nonfinite = 0
    total_pairs_seen = 0
    total_vals_seen = 0
    last_grads: Dict[str, float] = {}
    accumulated_grads = {}
    seen, value_parents, pair_parents = set(),set(),set()
    longest_event_prefix = 0

    for _ in range(epochs):
        batches = _build_balanced_pair_value_batches(samples, batch_size, max_action_budget, rng, group_mode)
        for sub in batches:
            if steps >= max_updates:
                break
            resource_guard.poll()
            batch = collate_samples_to_batch(sub, device=device, spec=model.spec)

            optimizer.zero_grad(set_to_none=True)
            ctx = torch.autocast(device_type="cuda", dtype=torch.bfloat16) if use_amp else nullcontext()
            with ctx:
                out = (model.forward(rule_graph, batch, use_rule_cache=False)
                       if paired_response is None else model.forward(
                           rule_graph, batch, use_rule_cache=False, expose_actions=True))

            if group_mode == "A":
                B, A = out["logits"].shape
                comp_mask = torch.zeros((B, A), dtype=torch.bool, device=device)
                q_t = torch.zeros((B, A), dtype=torch.float32, device=device)
                for bi, s in enumerate(sub):
                    if s.group_a_compared is not None and s.group_a_q is not None:
                        for ci, qv in zip(s.group_a_compared, s.group_a_q):
                            if 0 <= int(ci) < len(s.legal) and np.isfinite(qv):
                                comp_mask[bi, int(ci)] = True
                                q_t[bi, int(ci)] = float(qv)
                z_t = torch.where(torch.isfinite(batch.za), batch.za, batch.zb)
                losses = compute_group_a_distill_loss(
                    logits=out["logits"],
                    old_logits=batch.old_logits,
                    legal_valid=batch.legal_valid,
                    compared_mask=comp_mask,
                    q_teacher=q_t,
                    wdl=out["wdl"],
                    z_teacher=z_t,
                    parent=batch.parent,
                    event_pred=out["event_pred"],
                    event_target=batch.event_target,
                    event_mask=batch.event_target_mask,
                    cfg=loss_cfg,
                )
            else:
                losses = compute_v9_loss(
                    logits=out["logits"],
                    legal=batch.legal,
                    delta_override=(torch.as_tensor([
                        ((s.za-s.zb)+(s.redraw_a-s.redraw_b))*.5 for s in sub],
                        dtype=torch.float32,device=device) if loss_cfg.realized_margin else
                        torch.as_tensor([ladder.condition(s) for s in sub],
                        dtype=torch.float32,device=device)
                        if any(np.isfinite(getattr(s,'redraw_a',np.nan)) and np.isfinite(getattr(s,'redraw_b',np.nan)) for s in sub)
                        else None),
                    old_logits=batch.old_logits,
                    legal_valid=batch.legal_valid,
                    wdl=out["wdl"],
                    a=batch.a,
                    b=batch.b,
                    za=batch.za,
                    zb=batch.zb,
                    parent=batch.parent,
                    pair_mask=batch.pair_mask,
                    value_mask=batch.value_mask,
                    event_pred=out["event_pred"],
                    event_target=batch.event_target,
                    event_mask=batch.event_target_mask,
                    cfg=loss_cfg,
                )

            loss = losses["loss"]
            if paired_response is not None:
                if group_mode != "C":
                    raise ValueError("response auxiliary requires C paired rows")
                loss = loss + paired_response.loss(out, sub)
            if not (torch.isfinite(loss) and loss.requires_grad):
                skipped_nonfinite += 1
                optimizer.zero_grad(set_to_none=True)
                continue

            loss.backward()
            grad_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
            if (not torch.isfinite(grad_norm) or
                    (paired_response is not None and not paired_response.clip_ok())):
                skipped_nonfinite += 1
                optimizer.zero_grad(set_to_none=True)
                continue

            last_grads = _module_grad_norms(model)
            optimizer.step()
            if paired_response is not None:
                paired_response.step()
            for name,norm in last_grads.items():
                accumulated_grads[name] = accumulated_grads.get(name,0.)+norm
            for s in sub:
                longest_event_prefix = max(longest_event_prefix,len(s.event))
                seen.add(s.parent_id)
                if np.isfinite(s.za if group_mode=="A" else s.zb):
                    value_parents.add(s.parent_id)
                if group_mode!="A" and s.a!=s.b and np.isfinite(s.za) and np.isfinite(s.zb):
                    pair_parents.add(s.parent_id)

            total_loss += float(loss.detach().item())
            total_pair += float(losses["l_pair"].item())
            total_wdl += float(losses["l_wdl"].item())
            total_kl += float(losses["l_kl"].item())
            total_event += float(losses["l_event"].item())
            if "l_family" in losses:
                total_family += float(losses["l_family"].item())
                family_rows += int(losses["family_rows"].item())
                family_free += int(losses["family_free_pairs"].item())
            total_pairs_seen += int(losses["pair_count"].item())
            total_vals_seen += int(losses["value_count"].item())
            steps += 1

    model.invalidate_rule_cache()
    inv = 1.0 / max(1, steps)
    return {
        "steps": steps,
        "skipped_nonfinite": skipped_nonfinite,
        "loss": total_loss * inv,
        "l_pair": total_pair * inv,
        "l_wdl": total_wdl * inv,
        "l_kl": total_kl * inv,
        "l_event": total_event * inv,
        **({"l_family":total_family*inv,"family_rows":family_rows,"family_free_pairs":family_free}
           if loss_cfg.family_anchor_weight>0 else {}),
        "pair_samples": total_pairs_seen,
        "value_samples": total_vals_seen,
        "grad_norms": last_grads,
        "grad_norms_mean": {k:v*inv for k,v in accumulated_grads.items()},
        "unique_parents": len(seen), "unique_pair_parents":len(pair_parents),
        "unique_value_parents":len(value_parents), "max_context_events":longest_event_prefix,
        "update_cap":max_updates,
    }


def _split_probabilities(grid, mass, next_grid):
    values=[]
    lower=0
    for end,w in zip(grid,mass):
        children=[v for v in next_grid if lower<v<=end]
        if not children or children[-1]!=end:
            raise ValueError("refinement dropped an interval boundary")
        values.extend([w/len(children)]*len(children))
        lower=end
    if len(values)!=len(next_grid) or not np.isclose(sum(values),1.):
        raise ValueError("refinement must conserve mass")
    return values


def _dependency_curves(grid, parent_strata, paired_scores):
    """Pre-decision classes, separate matched denominators. No deck or outcome lookup."""
    out={}
    for key in sorted(set(parent_strata)):
        members={p for p,k in enumerate(parent_strata) if k==key}
        available={k:{p:v for p,v in scores.items() if p in members} for k,scores in paired_scores.items()}
        counts={k:len(rows) for k,rows in available.items()}
        ks,weight,cuts=compute_backward_k_weights(grid,{},counts,available)
        out[key]={"parents":len(members),"scheduled_weights":weight,
                  "intervals":[v.__dict__ for v in cuts]}
    return out


def _class_weights(curve, target_grid):
    return {key:",".join(f"{x:.9g}" for x in _split_probabilities(
                   curve["k_grid"], rec["scheduled_weights"],target_grid))
            for key,rec in curve.get("dependencies",{}).items()}


def evaluate_exit_curve(
    decksearch_cmd: List[str],
    out_dir: Path,
    student_model: ReshadowV9Model,
    opponent_model: ReshadowV9Model,
    device: torch.device | str,
    k_grid: List[int],
    parents_per_k: int,
    seed: int,
    lanes: int,
    workers: int,
    solver_budget: int,
    roster_dir: str = "",
    include_full_teacher: bool = True,
    engine_lock: Optional[Path] = None,
    max_action_budget: int = 16384,
    amp_bf16: bool = False,
    max_turn_span: int = 1,
    tactical_margin: float = 0.0,
    shared_exits: bool = False,
) -> Dict:
    """Section 2.1 exact PAIRED Teacher Exit Curve J_g(0), J_g(k_1), ..., J_g(k_m), J_g(inf).

    Uses the EXACT SAME parent seed across every k so all intervals J_g(v) - J_g(u) are strictly paired!
    """
    if parents_per_k <= 0:
        raise ValueError("teacher exits require at least one parent")
    j_means: Dict[int, Optional[float]] = {}
    j_bounds = {}
    j_counts: Dict[int, int] = {}
    j_unknown: Dict[int, int] = {}
    scores_by_k: Dict[int, Dict[int, float]] = {}
    k0_entropy: Dict[int, float] = {}
    parent_strata=None
    openings=None

    eval_ks = [0] + sorted(set(int(k) for k in k_grid if 1 <= int(k) < 9999))
    if include_full_teacher:
        eval_ks.append(9999)

    def run_grid(ks, shared=False):
        k=max(ks)
        label="shared" if shared else ("inf" if k>=9999 else str(k))
        resk, _ = run_v9_wave(
            decksearch_cmd=decksearch_cmd, out_dir=out_dir / f"k_{label}",
            student_model=student_model, opponent_model=opponent_model,
            device=device, mode="exit_curve", split="train", seed=seed,
            count=parents_per_k, lanes=lanes, workers=workers,
            solver_budget=solver_budget if k>0 else 0,
            max_turn_span=max_turn_span if k>0 else 1,
            tactical_margin=tactical_margin if k>0 else 0.0,
            k_schedule=",".join(map(str,ks)), shared_exits=shared,
            engine_lock=engine_lock, max_action_budget=max_action_budget, amp_bf16=amp_bf16,
            roster_dir=roster_dir, record_natural_steps=False)
        return resk

    shared_cost=None
    if shared_exits:
        run=run_grid(eval_ks,True)
        projected=ladder.project_exits(run,eval_ks)
        shared_cost=dict(cutoffs=eval_ks, unique_lanes=len(run.finished), nominal_lanes=len(eval_ks)*parents_per_k,
                         total_transitions=run.cost["total_engine_transitions"], network_rows=run.cost["network_rows"],
                         wall_sec=round(run.elapsed_sec,2))
    for k in eval_ks:
        resk = dataclasses.replace(run,finished=projected[k]) if shared_exits else run_grid([k])
        deal=resk.cost["openings_sha256"]
        if openings is not None and openings!=deal:
            raise ValueError("teacher exits used different pre-mulligan deals")
        openings=deal
        actual=resk.cost["dependency_by_parent"]
        if len(actual)!=parents_per_k or parent_strata is not None and actual!=parent_strata:
            raise ValueError("teacher exits must use identical opening dependency classes")
        parent_strata=actual
        pmap: Dict[int, float] = {}
        seen = set()
        for r in resk.finished:
            pid = int(r["parent_id"])
            if pid in seen or not 0 <= pid < parents_per_k:
                raise ValueError("invalid parent in single-arm teacher exit")
            seen.add(pid)
            sc = float(r["score"])
            if np.isfinite(sc):
                pmap[pid] = sc
        scores_by_k[k] = pmap
        if k == 0 and resk.parent_entropy:
            k0_entropy = dict(resk.parent_entropy)
        vals = list(pmap.values())
        j_means[k] = float(np.mean(vals)) if vals else None
        j_counts[k] = len(vals)
        j_unknown[k] = parents_per_k - len(vals)
        j_bounds[k] = [sum(vals) / parents_per_k, (sum(vals) + j_unknown[k]) / parents_per_k]

    finite_ks = [k for k in eval_ks if 0 < k < 9999]
    ks, weights, intervals = compute_backward_k_weights(finite_ks, j_means, j_counts, scores_by_k)
    dependencies = _dependency_curves(ks, parent_strata, scores_by_k)
    support=[max([w]+[x["scheduled_weights"][j] for x in dependencies.values()])
             for j,w in enumerate(weights)]
    next_k_grid = bisect_active_k_grid(ks, support, intervals, max_grid_size=11 if shared_exits else 12)

    # Paired bootstrap CIs for J(k) - J(0) on shared resolved parent IDs
    paired_vs_0: Dict[str, Dict] = {}
    base_map = scores_by_k.get(0, {})
    for k in eval_ks:
        if k == 0:
            continue
        k_map = scores_by_k.get(k, {})
        common = sorted(set(base_map.keys()) & set(k_map.keys()))
        diffs = np.array([k_map[p] - base_map[p] for p in common], dtype=np.float64)
        paired_vs_0["inf" if k >= 9999 else str(k)] = {
            "n_paired": len(common), "n_missing": parents_per_k - len(common),
            "mean_diff": float(diffs.mean()) if common else None,
            "ci95": paired_bootstrap_ci95(diffs) if common else None,
            # All scheduled parents: a known arm of a partial pair still constrains the gap.
            "bounds": [j_bounds[k][0] - j_bounds[0][1], j_bounds[k][1] - j_bounds[0][0]],
        }

    return {
        "k_grid": ks,
        "shared_exit_cost":shared_cost,
        "next_k_grid": next_k_grid,
        "openings_sha256": openings,
        "j_means": {("inf" if k >= 9999 else str(k)): v for k, v in j_means.items()},
        "j_counts": {("inf" if k >= 9999 else str(k)): v for k, v in j_counts.items()},
        "j_unknown": {("inf" if k >= 9999 else str(k)): v for k, v in j_unknown.items()},
        "j_bounds": {("inf" if k >= 9999 else str(k)): v for k, v in j_bounds.items()},
        "paired_vs_k0": paired_vs_0,
        "scheduled_weights": weights,
        "intervals": [iv.__dict__ for iv in intervals],
        "dependencies":dependencies,
        "cell_weights_272": _compute_dynamic_cell_weights(scores_by_k.get(0, {}), k0_entropy, n_cells=272),
    }


def _compute_dynamic_cell_weights(
    k0_scores: Dict[int, float],
    k0_entropy: Dict[int, float],
    n_cells: int = 272,
    prev_weights: Optional[List[float]] = None,
    ema_alpha: float = 0.6,
) -> List[float]:
    """Anonymous cell-level curriculum weights: effective decision entropy exp(H) x underperformance (1 - J_0)."""
    sc_sum = [0.0] * n_cells
    sc_cnt = [0] * n_cells
    en_sum = [0.0] * n_cells
    en_cnt = [0] * n_cells
    for pid, sc in k0_scores.items():
        c = int(pid) % n_cells
        sc_sum[c] += float(sc)
        sc_cnt[c] += 1
    for pid, neff in k0_entropy.items():
        c = int(pid) % n_cells
        en_sum[c] += float(neff)
        en_cnt[c] += 1
    all_neff = [en_sum[c] / en_cnt[c] for c in range(n_cells) if en_cnt[c] > 0]
    mean_neff = float(np.mean(all_neff)) if all_neff else 1.0
    raw = []
    for c in range(n_cells):
        j0 = (sc_sum[c] / sc_cnt[c]) if sc_cnt[c] > 0 else 0.5
        neff = (en_sum[c] / en_cnt[c]) if en_cnt[c] > 0 else mean_neff
        underperf = max(0.0, 1.0 - j0)
        raw.append((0.25 + underperf) * (0.5 + neff / max(1e-6, mean_neff)))
    mean_raw = float(np.mean(raw)) if raw else 1.0
    mult = [max(0.5, min(2.5, 0.35 + 0.65 * (r / max(1e-6, mean_raw)))) for r in raw]
    s = sum(mult) or 1.0
    w = [x / s for x in mult]
    if prev_weights and len(prev_weights) == n_cells:
        w = [ema_alpha * nw + (1.0 - ema_alpha) * ow for nw, ow in zip(w, prev_weights)]
        s2 = sum(w) or 1.0
        w = [x / s2 for x in w]
    return w


def _replay_hashes(directory):
    return {name: r127_bootstrap.file_digest(directory / name)
            for name in ("records/handoff_meta.npz", "wave/visible.v9.gz")}


def _restore_replay(directory, rec):
    """Rebuild a window from the two committed *training* files only, never file 3."""
    g = int(rec["generation"])
    if not rec.get("replay_sha256") or _replay_hashes(directory) != rec["replay_sha256"]:
        raise ValueError("missing or modified replay records for the committed generation")
    with np.load(directory / "records/handoff_meta.npz", allow_pickle=False) as raw:
        m = {k: raw[k] for k in raw.files}
    n = len(m["parent"])
    wanted = {int(row): i for i, row in enumerate(m["visible_row"])}
    if (not n or n != rec["samples"] or len(wanted) != n or not m["training_eligible"].all()
            or not (m["version"] == g).all() or (m["parent"] < 0).any()
            or (m["parent"] >= rec["wave_accounting"]["complete_prefix"]).any()
            or len(m["logit_ptr"]) != n + 1 or m["logit_ptr"][0] != 0
            or m["logit_ptr"][-1] != len(m["old_logits"])):
        raise ValueError("invalid or non-training replay index")
    rows = [None] * n
    for row, _, obs in read_history(directory / "wave/visible.v9.gz", V9FeatureSpec()):
        i = wanted.pop(row, None)
        if i is None:
            continue
        lo, hi = m["logit_ptr"][i:i + 2]
        if hi - lo != len(obs["legal"]) or hi <= lo:
            raise ValueError("replay logits do not match the recorded legal menu")
        rows[i] = HandoffSample(
            parent_id=g * 1_000_000 + int(m["parent"][i]), version=g,
            k=int(m["k"][i]), arm_role=int(m["role"][i]), seat=int(m["seat"][i]), turn=int(m["turn"][i]),
            old_logits=m["old_logits"][lo:hi], a=int(m["a"][i]), b=int(m["b"][i]),
            is_handoff=bool(m["is_handoff"][i]), is_natural_student=bool(m["natural"][i]),
            za=float(m["za"][i]), zb=float(m["zb"][i]),
            event_target=m["delta"][i] if m["event_mask"][i] else None,
            group_a_compared=m["group_a_compared"][i] if m["q_present"][i] else None,
            group_a_q=m["group_a_q"][i] if m["q_present"][i] else None,
            visible_row=row, nominated_ns=int(m["nominated_ns"][i]), training_eligible=True, **obs)
        if not wanted:
            break
    if wanted:
        raise ValueError("replay observations missing from the recorded history")
    return rows


def _teacher_recipe(phase, dynamic, budget, span, margin):
    """One source of truth for the initial, collection and final four-cell recipes."""
    if span < 0 or budget < 0 or not math.isfinite(margin) or margin < 0:
        raise ValueError("invalid teacher recipe")
    if dynamic and phase in ("all", "compare72"):
        # In a matched trial only C would redraw cells. Equal seeds alone are not equal openings.
        raise ValueError("dynamic sampling changes A/B/C openings; use --phase train_c or a fixed paired schedule")
    return dict(solver_budget=budget, max_turn_span=span, tactical_margin=margin)


def _next_cell_weights(previous, curve):
    """Same 60/40 update on uninterrupted runs and checkpoint recovery."""
    current = (curve or {}).get("cell_weights_272")
    for values in (current,) if previous is None else (current, previous):
        if not isinstance(values, list) or len(values) != 272 or not all(
                math.isfinite(v) and v > 0 for v in values) or not math.isclose(sum(values), 1., abs_tol=1e-8):
            raise ValueError("missing or invalid training cell distribution")
    if previous is None:
        return list(current)
    weights = [0.6 * nw + 0.4 * old for nw, old in zip(current, previous)]
    total = sum(weights)
    return [v / total for v in weights]


def _cell_command(weights):
    return "" if weights is None else ",".join(f"{w:.6f}" for w in weights)


def _resume_cell_weights(previous, record):
    curve = record.get("exit_curve")
    reconstructed = list(previous) if curve is None else _next_cell_weights(previous, curve)
    if reconstructed != record.get("next_cell_weights"):
        raise ValueError("the saved sampling distribution does not follow the committed exit curve")
    return reconstructed


def evaluate_zero_search_match(
    decksearch_cmd: List[str],
    out_dir: Path,
    candidate_model: ReshadowV9Model,
    baseline_model: ReshadowV9Model,
    device: torch.device | str,
    split: str,
    count: int,
    seed: int,
    lanes: int,
    workers: int,
    roster_dir: str = "",
    engine_lock: Optional[Path] = None,
    max_action_budget: int = 16384,
    amp_bf16: bool = False,
    max_turn_span: int = 1,
    tactical_margin: float = 0.0,
) -> Dict:
    """Zero-search head-to-head match from mulligan to terminal."""
    res, _ = run_v9_wave(
        decksearch_cmd=decksearch_cmd,
        out_dir=out_dir,
        student_model=candidate_model,
        opponent_model=baseline_model,
        device=device,
        mode="natural",
        split=split,
        seed=seed,
        count=count,
        lanes=lanes,
        workers=workers,
        solver_budget=0,
        engine_lock=engine_lock, max_action_budget=max_action_budget, amp_bf16=amp_bf16,
        roster_dir=roster_dir,
        record_natural_steps=False,
    )
    ids = [r["parent_id"] for r in res.finished]
    if count < 1 or len(set(ids)) != len(ids) or any(not 0 <= p < count for p in ids):
        raise ValueError("invalid parent in zero-search match")
    scores = np.array([r["score"] for r in res.finished if np.isfinite(r["score"])], dtype=np.float64)
    wins = int(np.sum(scores > 0.75))
    draws = int(np.sum((scores > 0.25) & (scores <= 0.75)))
    losses = int(np.sum(scores <= 0.25))
    unknown = count - len(scores)
    mean = float(scores.mean()) if scores.size else None
    ci = paired_bootstrap_ci95(scores - 0.5) if scores.size else None
    return {
        "scheduled": count, "games": int(scores.size),
        "score_bounds": [float(scores.sum())/count, (float(scores.sum())+unknown)/count],
        "unknown": unknown,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "mean_score": mean,
        "delta_vs_50_ci95": ci,
        "elapsed_sec": res.elapsed_sec,
    }


def _proposal_gate(wave):
    """No outcome selection. The denominator is all distinct *pre-fork* cross-turn
    nominations. A legal, non-forced rebind in D must still belong to that same plan."""
    nominees=set(wave.cost["cross_locked_nominated"])
    rebound=set(wave.cost["cross_locked_reached"])
    if not rebound <= nominees:
        raise ValueError("rebound without nominated plan")
    pairs=summarize_four_cell([r for r in wave.finished if r["parent_id"] in nominees]) if nominees else None
    complete=0 if not pairs else pairs["n_complete"]
    both={r["parent_id"] for r in wave.finished if r["parent_id"] in rebound and
          r["arm_role"] in (1,2,3,4) and np.isfinite(r["score"])}
    for role in (1,2,3,4):
        both.intersection_update(r["parent_id"] for r in wave.finished if
                                 r["arm_role"]==role and np.isfinite(r["score"]))
    # Engineering guard only, not a promotion or strength test. Fail closed on
    # zero actual bindings or >90% attrition; always publish the raw counts.
    return dict(nominated=len(nominees), rebound_in_D=len(rebound), matched=complete, matched_rebound=len(both),
                proceed=bool(both and 10*len(both)>=len(nominees)),
                four_cell=pairs)


def _digest(obj):
    # Normalize integer dictionary keys and tuples before comparing with JSON readback.
    native=json.loads(json.dumps(obj, allow_nan=False))
    return hashlib.sha256(json.dumps(native,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def _diagnostic(path, *, campaign, anchor, candidate, engine_lock, folders, save=None):
    """An old 'proceed: true' on its own must never open a different campaign.
    Keep only small de-identified receipts here; the trainer never reads isolated results.
    """
    data=dict(save) if save is not None else json.loads(path.read_text(encoding="utf-8"))
    prior=data.pop("diagnostic_receipt",None)
    if save is None and not prior:
        raise ValueError("unbound diagnostic summary")
    witnesses={}
    for folder in folders:
        for name in ("protocol.json","models.json","wave_accounting.json"):
            paper=folder/name
            witnesses[str(paper.relative_to(path.parent).as_posix())]=r127_bootstrap.file_digest(paper)
    link=dict(campaign=campaign,anchor=anchor,candidate=candidate,
              runtime=r127_bootstrap.file_digest(engine_lock),witnesses=witnesses,result=_digest(data))
    if save is not None:
        _save_json(path,dict(data,diagnostic_receipt=link))
    elif prior!=link:
        raise ValueError("diagnostic outcome, weights, campaign or wave receipts changed")
    return data


def _transfer_ladder_schedule(source, engine_proof, runtime_path, signature, anchor, grid):
    """Use a prior *sampling* schedule only. It is not a new diagnostic, test result,
    or a replay buffer. Enforce the original witness chain and the same actor/roster/
    rule program. The new instrumented binary is independently pinned at handshake.
    """
    from .wave_client import _pin_engine
    src=Path(source)
    config=src/"protocol_v9r2.json"
    runtime=src/"runtime_v9.json"
    diag=src/"diag71"
    before=json.loads(config.read_bytes())
    for key in ("observation","rule_format","s0_source","init_sha256","k_schedule",
                "solver_budget","max_turn_span","tactical_margin","amp_bf16"):
        if before.get(key)!=signature.get(key):
            raise ValueError(f"ladder prior mismatch: {key}")
    if before["seed"]==signature["seed"] or before["s0_source"]!="selfplay-only":
        raise ValueError("a sampling transfer needs new openings and a self-play anchor")
    sub=[diag/"exit_curve"/f"k_{k}" for k in (["shared"] if before.get("shared_exits") else [0,*grid,"inf"])]
    old=_diagnostic(diag/"summary.json", campaign=r127_bootstrap.file_digest(config),
                    anchor=anchor,candidate=anchor,engine_lock=runtime,folders=sub+[diag/"four_cell"])
    if signature["prior_diagnostic_sha256"]!=r127_bootstrap.file_digest(diag/"summary.json"):
        raise ValueError("sampling source changed")
    gate=old["cross_turn_gate"]
    work=json.loads((diag/"four_cell"/"wave_accounting.json").read_bytes())
    nom=set(work["cross_locked_nominated"])
    hit=set(work["cross_locked_reached"])
    if not (hit<=nom and len(nom)==gate["nominated"] and len(hit)==gate["rebound_in_D"]
            and 0<gate["matched_rebound"]<=min(len(hit),gate["matched"])
            and 10*gate["matched_rebound"]>=len(nom) and gate["proceed"] is True):
        raise ValueError("prior lacks witnessed cross-turn execution")
    probe=json.loads(Path(engine_proof).read_bytes())
    if (probe.get("ladder")!=ladder.PROTOCOL or probe.get("mode")!="handoff" or
            probe.get("split")!="train" or not probe.get("ladder_cuts")):
        raise ValueError("new engine requires a practice witness")
    old_engine=json.loads(runtime.read_bytes())
    if any(probe.get(key)!=value for key,value in old_engine.items() if key!="binary"):
        raise ValueError("sampling source used other rules or decks")
    _pin_engine(runtime_path,probe)
    ec=old["exit_curve"]
    if ec["k_grid"]!=grid:
        raise ValueError("sampling source used other decision intervals")
    # Deliberately exclude scores and isolated evaluations from this campaign.
    schedule={key:ec[key] for key in ("k_grid","scheduled_weights","cell_weights_272")}
    schedule["dependencies"]={k:{"scheduled_weights":v["scheduled_weights"]} for k,v in ec["dependencies"].items()}
    _next_cell_weights(None,schedule)
    _class_weights(schedule,grid)
    _split_probabilities(grid,schedule["scheduled_weights"],grid)
    return dict(source="prior-training-schedule-only",prior_sha256=signature["prior_diagnostic_sha256"],
                anchor=anchor,prior_engine=old_engine["binary"],new_engine=probe["binary"],
                historical_proposals={k:gate[k] for k in ("nominated","matched","rebound_in_D","matched_rebound")},
                exit_curve=schedule)


def _campaign_device(args):
    """A failed GPU attachment is not permission to train on the controller."""
    device = torch.device(args.device)
    if device.type not in ("cuda","cpu"):
        raise ValueError("V9 campaigns require an explicit CPU or CUDA device")
    if device.type == "cuda":
        if not torch.cuda.is_available():
            raise ValueError("requested CUDA is unavailable; implicit CPU fallback is disabled")
        if device.index is not None and device.index >= torch.cuda.device_count():
            raise ValueError("requested CUDA device index is unavailable")
    elif args.amp_bf16:
        raise ValueError("--amp-bf16 requires the CUDA training path")
    return device


def run_campaign(args: argparse.Namespace) -> None:
    device = _campaign_device(args)
    if device.type == "cuda":
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
        torch.set_float32_matmul_precision("high")
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    resource_guard.configure(out_root,device)
    decksearch_cmd = split_decksearch_command(args.decksearch_cmd)
    if not (1 <= args.parents_per_gen <= 2176) or min(
            args.engine_cap,args.forward_cap,args.max_updates,args.epochs,args.generations,args.max_action_budget)<1:
        raise ValueError("positive budgets and <=2176 parents/generation required")
    if args.tactical_diagnostic and args.generations!=1:
        raise ValueError("--tactical-diagnostic requires --generations 1")
    if args.diag_parents<1 or args.batch_size<1 or args.workers<1 or args.lanes<1:
        raise ValueError("positive diagnostics/batch/worker/lane counts required")
    grid=[int(x) for x in args.k_schedule.split(",") if x.strip()]
    if not grid or grid!=sorted(set(grid)) or min(grid)<=0 or max(grid)>=9999:
        raise ValueError("handoff grid must be strictly increasing and in [1,9998]")
    if args.rule_format!="tree-v1" and args.s0_source=="r127" and not args.init_checkpoint:
        raise ValueError("R127 replay requires the new observation format; legacy uses --s0-source selfplay-only")
    if not args.init_checkpoint and not (out_root/"s0"/"s0.pt").exists() and args.s0_source=="r127":
        # Only check availability here: do not read a trajectory before cold discovery.
        if any(not (Path(args.r127_dir)/fn).is_file() for fn in (r127_bootstrap.ARCHIVE,r127_bootstrap.ACTIONS)):
            raise FileNotFoundError("Pass --r127-dir pointing at the sealed E481 train files, "
                                    "or explicitly choose --s0-source selfplay-only in a new output directory")
    # Never silently join an old shortcut graph campaign or a different resource ceiling.
    signature = {k:getattr(args,k) for k in (
        "rule_format","seed","engine_cap","forward_cap","max_updates","max_action_budget","k_schedule","parents_per_gen",
        "s0_parents","diag_parents","diag_curve_parents","eval_games","tactical_diagnostic",
        "solver_budget","eta","wdl_weight","kl_weight","epochs","batch_size","lr","on_policy_weight",
        "rule_dim","rule_layers","state_dim","state_heads","state_layers","amp_bf16","lanes","workers",
        "s0_source","r127_parents","grad_checkpoint")}
    anchor_weight=float(getattr(args,"family_anchor_weight",0.0))
    if not math.isfinite(anchor_weight) or anchor_weight<0:
        raise ValueError("invalid family anchor")
    if anchor_weight:
        if args.phase!="train_c" or not args.init_checkpoint:
            raise ValueError("family transfer requires a selfplay parent and train_c")
        signature.update(family_anchor="greedy-max-soft/1",family_anchor_weight=anchor_weight)
    if args.init_checkpoint:
        signature["init_sha256"]=r127_bootstrap.file_digest(args.init_checkpoint)
    replay_window = int(getattr(args, "replay_window", 1))
    if replay_window < 1:
        raise ValueError("--replay-window must be positive")
    lr_min_ratio = float(getattr(args, "lr_min_ratio", 1.0))
    if not (0.0 < lr_min_ratio <= 1.0):
        raise ValueError("--lr-min-ratio must be in (0, 1]")
    if replay_window > 1:
        signature["replay_window"] = replay_window
    if lr_min_ratio != 1.0:
        # Changing the requested horizon changes every past cosine step.
        signature["lr_min_ratio"] = lr_min_ratio
        signature["lr_horizon"] = args.generations
    max_turn_span = int(getattr(args, "max_turn_span", 1))
    tactical_margin = float(getattr(args, "tactical_margin", 0.0))
    dynamic_cell_weights = bool(getattr(args, "dynamic_cell_weights", False))
    teacher = _teacher_recipe(args.phase, dynamic_cell_weights, args.solver_budget, max_turn_span, tactical_margin)
    ladder_window = int(getattr(args,"ladder_window",0))
    ladder_cuts = int(getattr(args,"ladder_cuts",0))
    shared_exits = bool(getattr(args,"shared_exits",False))
    ladder.validate(ladder_window,ladder_cuts,False,"handoff","train",grid)
    if shared_exits:
        ladder.validate(0,0,True,"exit_curve","train",[0,*grid,9999])
    if ladder_window or shared_exits:
        if args.phase!="train_c" or replay_window!=1 or ladder_cuts>args.batch_size:
            raise ValueError("ladder requires on-policy C with enough batch space")
        signature.update(ladder=ladder.PROTOCOL,ladder_window=ladder_window,
                         ladder_cuts=ladder_cuts,shared_exits=shared_exits)
    conditional=bool(getattr(args,"conditional_redraw",False))
    if conditional:
        if not ladder_window or replay_window!=1 or args.phase!="train_c" or not args.init_checkpoint:
            raise ValueError("conditional redraw requires train_c, an anchor and a fresh ladder")
        signature.update(conditional_redraw="paired-postmulligan-suffix/1")
    prior_schedule=getattr(args,"prior_schedule","")
    engine_proof=getattr(args,"ladder_engine_receipt","")
    if prior_schedule or engine_proof:
        if not (prior_schedule and engine_proof and ladder_window and args.init_checkpoint and args.s0_source=="selfplay-only"):
            raise ValueError("a prior schedule requires an explicit selfplay ladder and engine receipt")
        signature["prior_diagnostic_sha256"]=r127_bootstrap.file_digest(Path(prior_schedule)/"diag71/summary.json")
        signature["ladder_runtime_proof_sha256"]=r127_bootstrap.file_digest(engine_proof)
    if max_turn_span != 1:
        signature["max_turn_span"] = max_turn_span
    if tactical_margin > 0.0:
        signature["tactical_margin"] = tactical_margin
    if dynamic_cell_weights:
        signature["dynamic_cell_weights"] = True
    signature["observation"]=OBSERVATION_SCHEMA
    signature["device_type"]=device.type
    signature["engine_files"]=[r127_bootstrap.file_digest(x) for x in decksearch_cmd if Path(x).is_file()]
    signature["learner_sources"]={p.name:r127_bootstrap.file_digest(p)
        for p in sorted(Path(__file__).parent.glob("*.py")) if p.name!="monitor_server.py"}
    protocol = out_root / "protocol_v9r2.json"
    if protocol.exists():
        if signature != json.loads(protocol.read_text(encoding="utf-8")):
            raise ValueError("campaign contract changed; select a new --out")
    elif any(out_root.glob("group_*")) or (out_root/"diag71").exists() or (out_root/"s0").exists():
        raise ValueError("unversioned campaign; use a fresh --out and an explicit --init-checkpoint")
    else:
        _save_json(protocol, signature)
    contract_id=r127_bootstrap.file_digest(protocol)
    engine_lock=out_root/"runtime_v9.json"
    wave_limits=dict(engine_lock=engine_lock,max_action_budget=args.max_action_budget,amp_bf16=args.amp_bf16)

    cfg = V9ModelConfig(
        rule_dim=args.rule_dim,
        rule_format=args.rule_format,
        rule_layers=args.rule_layers,
        state_dim=args.state_dim,
        state_heads=args.state_heads,
        state_layers=args.state_layers,
        use_grad_checkpoint=args.grad_checkpoint,
    )
    spec = V9FeatureSpec()
    loss_cfg = V9LossConfig(
        eta=args.eta,
        wdl_weight=args.wdl_weight,
        kl_weight=args.kl_weight,
        event_weight=0.10,
        target_clamp=0.0,  # Unbiased Section 5.1/5.2 loss (no clamping!)
        on_policy_student_weight=args.on_policy_weight,
        family_anchor_weight=anchor_weight,
    )

    k_grid = sorted(set(int(x) for x in args.k_schedule.split(",") if x.strip()))
    t_campaign_start = time.time()

    def write_status(phase: str, gen: int, extra: Dict) -> None:
        _save_json(
            out_root / "public.json",
            {
                "phase": phase,
                "generation": gen,
                "device": str(device),
                "elapsed_sec": round(time.time() - t_campaign_start, 2),
                **extra,
            },
        )

    # 1. Initialize or resume S_0
    s0_ckpt = out_root / "s0" / "s0.pt"
    if args.init_checkpoint:
        s0_model, _ = load_checkpoint(Path(args.init_checkpoint), device)
        s0_model.cfg.use_grad_checkpoint = args.grad_checkpoint
    elif s0_ckpt.exists():
        s0_model, s0_meta = load_checkpoint(s0_ckpt, device)
        if (s0_meta.get("phase")!="s0" or s0_meta.get("campaign_sha256")!=contract_id
                or not engine_lock.is_file() or s0_meta.get("runtime_sha256")!=r127_bootstrap.file_digest(engine_lock)):
            raise ValueError("S0 is from a different runtime or campaign")
        s0_model.cfg.use_grad_checkpoint = args.grad_checkpoint
    else:
        torch.manual_seed(args.seed)
        s0_model = ReshadowV9Model(cfg=cfg, spec=spec).to(device)
        s0_opt = torch.optim.AdamW(s0_model.parameters(), lr=args.lr, weight_decay=1e-2)
        write_status("s0_warmstart", 0, {"params": s0_model.count_parameters()})

        # Pretrain S_0 on fresh public engine transitions + natural self-play value & event dynamics
        # (Zero V8 weights loaded; bounded logit softcap keeps initial preference gaps open for L_pair!)
        s0_res, rule_graph = run_v9_wave(
            decksearch_cmd=decksearch_cmd,
            out_dir=out_root / "s0" / "wave",
            student_model=s0_model,
            device=device,
            mode="handoff",
            split="train",
            seed=args.seed + 11,
            count=args.s0_parents,
            lanes=args.lanes,
            workers=args.workers,
            **teacher,
            k_schedule=args.k_schedule,
            roster_dir=args.roster_dir,
            version_tag=0,
            engine_cap=args.engine_cap, forward_cap=args.forward_cap, **wave_limits,
        )
        save_three_part_records(out_root / "s0" / "records", s0_res.samples, s0_res.finished)
        if not s0_res.samples:
            raise RuntimeError("cold self-play produced no complete parent; refuse to publish S0")
        _save_json(out_root / "s0" / "cold.json", {
            "weights_before_updates":weights_sha256(s0_model), "cost":s0_res.cost,
            "visible":r127_bootstrap.file_digest(s0_res.out_dir / "visible.v9.gz"),
            "nominations":r127_bootstrap.file_digest(s0_res.out_dir / "links.jsonl.gz")})
        s0_train = train_epoch_on_samples(
            s0_model, s0_opt, rule_graph, s0_res.samples, device, loss_cfg,
            group_mode="C", batch_size=args.batch_size, epochs=args.epochs, seed=args.seed,
            amp_bf16=args.amp_bf16,
            max_updates=args.max_updates, max_action_budget=args.max_action_budget,
        )
        if not s0_train["steps"]:
            raise ArithmeticError("no valid cold-start updates; refusing to freeze S0")
        if args.s0_source=="r127":
            target=out_root/"s0"/"r127"
            write_status("s0_r127",0,{"train_parents":args.r127_parents})
            prot=json.loads((s0_res.out_dir/"protocol.json").read_text(encoding="utf-8-sig"))
            stat=r127_bootstrap.replay(args.r127_dir,args.r127_parents,decksearch_cmd,target,args.roster_dir,prot)
            stat["imitation"]=r127_bootstrap.brief_imitation(s0_model,s0_opt,rule_graph,target,device,
                                                            args.seed+127,args.batch_size,
                amp_bf16=args.amp_bf16,lr=args.lr,max_action_budget=args.max_action_budget)
            s0_train["r127_train_replay"]=stat
        _save_checkpoint(s0_ckpt,s0_model,s0_opt,dict(phase="s0",train=s0_train,
            campaign_sha256=contract_id,runtime_sha256=r127_bootstrap.file_digest(engine_lock)))
        _save_json(out_root / "s0" / "summary.json", {"train": s0_train, "elapsed_sec": s0_res.elapsed_sec})
        print(f"[V9-S0] done: samples={len(s0_res.samples)} train={s0_train}", flush=True)
        s0_opt.zero_grad(set_to_none=True)
        del s0_res, s0_opt
        gc.collect()
        if device.type == "cuda":
            torch.cuda.empty_cache()

    if s0_model.cfg.rule_format != args.rule_format:
        raise ValueError("checkpoint vs --rule-format mismatch; graph-v1 is explicit legacy only")
    identity=weights_sha256(s0_model)
    lock=out_root/"s0_identity.json"
    if lock.exists() and json.loads(lock.read_text(encoding="utf-8"))["sha256"]!=identity:
        raise ValueError("the shared S0 has changed; cannot reuse old diagnostics")
    _save_json(lock,{"sha256":identity})
    s0_model.invalidate_rule_cache()
    s0_frozen = copy.deepcopy(s0_model).to(device).eval()

    # 2. Section 7.1 Diagnostic (paired Exit Curve J_0(0..k..inf) + Four-Cell Diagnostic)
    diag71_ec = None
    diag71_summary_path = out_root / "diag71" / "summary.json"
    if prior_schedule:
        diag71_summary_path=out_root/"prior_schedule.json"
        prior=_transfer_ladder_schedule(prior_schedule,engine_proof,engine_lock,signature,identity,k_grid)
        if diag71_summary_path.exists():
            if json.loads(diag71_summary_path.read_bytes())!=prior:
                raise ValueError("transferred schedule changed")
        else:
            _save_json(diag71_summary_path,prior)
        diag71_ec=prior["exit_curve"]
        gate=dict(source=prior["source"],historical=prior["historical_proposals"],
                  new_practice_required=True)
        print("[V9-Ladder] Using authenticated prior sampling schedule; no repeated diagnostic",flush=True)
    elif args.phase in ("all", "diag71", "compare72", "train_c"):
        diag_root=diag71_summary_path.parent
        curve_dirs=[diag_root/"exit_curve"/f"k_{k}" for k in (["shared"] if shared_exits else [0,*k_grid,"inf"])]
        context=dict(campaign=contract_id,anchor=identity,candidate=identity,engine_lock=engine_lock,
                     folders=[*curve_dirs,diag_root/"four_cell"])
        if diag71_summary_path.exists():
            prev_diag = _diagnostic(diag71_summary_path,**context)
            if prev_diag.get("teacher_recipe") != teacher:
                raise ValueError("starting four-cell teacher differs from the campaign")
            diag71_ec = prev_diag.get("exit_curve")
            gate=prev_diag.get("cross_turn_gate", {"proceed":False})
            print(f"[V9-Diag71] Resumed existing diag71 summary.", flush=True)
        else:
            write_status("diag71_exit_curve", 0, {"parents": args.diag_parents})
            ec = evaluate_exit_curve(
                decksearch_cmd=decksearch_cmd,
                out_dir=out_root / "diag71" / "exit_curve",
                student_model=s0_model,
                opponent_model=s0_frozen,
                device=device,
                k_grid=k_grid,
                parents_per_k=args.diag_parents,
                seed=args.seed + 7100,
                lanes=args.lanes,
                workers=args.workers,
                **teacher,
                roster_dir=args.roster_dir,
                include_full_teacher=True, shared_exits=shared_exits,
                **wave_limits,
            )
            diag71_ec = ec
            write_status("diag71_four_cell", 0, {"parents": args.diag_parents})
            fc_res, _ = run_v9_wave(
                decksearch_cmd=decksearch_cmd,
                out_dir=out_root / "diag71" / "four_cell",
                student_model=s0_model,
                opponent_model=s0_frozen,
                device=device,
                mode="four_cell",
                split="train",
                seed=args.seed + 7199,
                count=args.diag_parents,
                lanes=args.lanes,
                workers=args.workers,
                **teacher,
                k_schedule=args.k_schedule,
                roster_dir=args.roster_dir,
                record_natural_steps=False,
                **wave_limits,
            )
            fc_summary = summarize_four_cell(fc_res.finished)
            gate = _proposal_gate(fc_res)
            diag71 = {"exit_curve": ec, "four_cell": fc_summary, "elapsed_sec": fc_res.elapsed_sec,
                      "teacher_recipe": teacher,
                      "cross_turn_gate":gate}
            _diagnostic(diag71_summary_path,save=diag71,**context)
            print(f"[V9-Diag71] exit_curve={ec['j_means']} four_cell={fc_summary}", flush=True)
        if args.phase == "diag71":
            write_status("done", 0, {"diag71": diag71_ec, "cross_turn_gate": gate})
            return
        if not gate["proceed"] and not args.tactical_diagnostic:
            write_status("proposal_gate", 0, {"cross_turn_gate":gate})
            raise RuntimeError("No usable cross-turn support (§7.1); repair proposals before a long campaign. "
                               "For a one-generation diagnostic only use a fresh --out with --tactical-diagnostic.")

    # 3. Section 7.2 Head-to-Head (A / B / C) or Continuous C
    #    Strict fairness: IDENTICAL S_0, backbone, parent seeds, and fixed opponent pool across A, B, C!
    groups = ["A", "B", "C"] if args.phase in ("all", "compare72") else ["C"]
    campaign_summary: Dict[str, Dict] = {"protocol":{"tactical_diagnostic":args.tactical_diagnostic,
                                                  "cross_turn_gate":gate}}
    final_group_models: Dict[str, Path] = {}

    for grp in groups:
        grp_dir = out_root / f"group_{grp}"
        grp_dir.mkdir(parents=True, exist_ok=True)
        model = copy.deepcopy(s0_model).to(device)
        opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-2)

        # Group C Gen-1 initializes from diag71 exit curve (or rear-most k per Section 5.3 L222!)
        active_k_grid = list(k_grid)
        by_dependency = _class_weights(diag71_ec,k_grid) if grp=="C" and diag71_ec else {}
        if grp == "C":
            if diag71_ec is not None and diag71_ec.get("scheduled_weights"):
                k_weights_str = ",".join(f"{w:.6f}" for w in diag71_ec["scheduled_weights"])
            else:
                rear = [0.0] * max(0, len(active_k_grid) - 1) + [1.0]
                k_weights_str = ",".join(f"{w:.6f}" for w in rear)
        else:
            k_weights_str = ""
        history_gens = []
        replay_ring: deque = deque(maxlen=replay_window)
        active_cell_weights = (_next_cell_weights(None, diag71_ec)
                               if dynamic_cell_weights and grp == "C" else None)
        campaign_id = _digest([contract_id,r127_bootstrap.file_digest(engine_lock),
                               r127_bootstrap.file_digest(diag71_summary_path)])
        parent_id = identity  # first link is the frozen S0 weight hash

        for g in range(1, args.generations + 1):
            gen_dir = grp_dir / f"gen_{g:03d}"
            ckpt_path = gen_dir / f"v9_{grp}_g{g:03d}.pt"
            sum_path = gen_dir / "summary.json"
            if ckpt_path.exists() or sum_path.exists():
                gen_rec = _resume_generation(ckpt_path, device, model, opt,
                                             group=grp, generation=g, parent=parent_id, campaign=campaign_id)
                parent_id = gen_rec["checkpoint_sha256"]
                history_gens.append(gen_rec)
                if grp == "C" and gen_rec.get("next_k_weights"):
                    k_weights_str = gen_rec["next_k_weights"]
                if grp == "C" and gen_rec.get("next_k_grid"):
                    active_k_grid = list(gen_rec["next_k_grid"])
                    by_dependency=gen_rec.get("next_dependency_weights",{})
                if active_cell_weights is not None:
                    active_cell_weights = _resume_cell_weights(active_cell_weights, gen_rec)
                print(f"[V9-{grp} G{g:03d}] Resumed from checkpoint.", flush=True)
                continue

            # Restore only the W-1 previous slices once, at the first uncommitted generation.
            # A finished campaign or the default W=1 requires no replay I/O.
            if replay_window > 1 and not replay_ring and history_gens:
                for prev in history_gens[-(replay_window - 1):]:
                    folder = grp_dir / f"gen_{prev['generation']:03d}"
                    replay_ring.append(_restore_replay(folder, prev))
            resource_guard.poll(True)
            t_gen_start = time.time()
            k_sched_str = ",".join(str(x) for x in active_k_grid) if grp == "C" else args.k_schedule
            write_status(f"group_{grp}_collect", g, {"group": grp, "k_schedule": k_sched_str, "k_weights": k_weights_str})

            # Strict Section 7.2 fairness: identical fixed anchor opponent (s0_frozen) & identical parent seeds across A/B/C!
            opp_model = s0_frozen

            wave_mode = "search_distill" if grp == "A" else "handoff"
            kw_arg = k_weights_str if grp == "C" else ""
            res, rule_graph = run_v9_wave(
                decksearch_cmd=decksearch_cmd,
                out_dir=gen_dir / "wave",
                student_model=model,
                opponent_model=opp_model,
                device=device,
                mode=wave_mode,
                split="train",
                seed=args.seed + g * 1009,  # IDENTICAL parent seeds across Groups A, B, C!
                count=args.parents_per_gen,
                lanes=args.lanes,
                workers=args.workers,
                **teacher,
                cell_weights=_cell_command(active_cell_weights),
                ladder_window=ladder_window,ladder_cuts=ladder_cuts,conditional_redraw=conditional,
                k_schedule=k_sched_str,
                k_weights=kw_arg,
                coverage_grid=args.k_schedule, dependency_weights=by_dependency,
                engine_cap=args.engine_cap, forward_cap=args.forward_cap,
                roster_dir=args.roster_dir,
                version_tag=g,
                record_natural_steps=True, **wave_limits,
            )
            files_3 = save_three_part_records(gen_dir / "records", res.samples, res.finished,
                                              resumable_replay=replay_window > 1)
            replay_hashes = _replay_hashes(gen_dir) if replay_window > 1 else None
            if ladder_window:
                current=res.cost["ladder_summary"]
                if conditional and current["conditional"]["resolved"]<max(1,min(48,args.parents_per_gen//8)):
                    raise RuntimeError("too few paired draw outcomes to merit an update")
                if (not current["fully_resolved_nonempty"] or
                    (ladder_cuts>1 and sum(current["cuts_per_parent"][2:])<1) or
                    (prior_schedule and not current["cross_turn_parents"])):
                    raise RuntimeError("insufficient live ladder coverage; keep evidence but do not train")
                print(f"[V9-Ladder G{g:03}] {current}",flush=True)
            if not res.samples:
                raise RuntimeError(f"{grp}/{g}: no fully closed training samples under this budget: {res.cost}")

            chunk_samples = (
                [dataclasses.replace(s, parent_id=g * 1_000_000 + s.parent_id) for s in res.samples]
                if replay_window > 1 else res.samples
            )
            replay_ring.append(chunk_samples)
            train_samples = [s for chunk in replay_ring for s in chunk]
            if lr_min_ratio < 1.0 and args.generations > 1:
                frac = (g - 1) / float(args.generations - 1)
                gen_lr = args.lr * (lr_min_ratio + (1.0 - lr_min_ratio) * 0.5 * (1.0 + math.cos(math.pi * frac)))
            else:
                gen_lr = args.lr
            for pg in opt.param_groups:
                pg["lr"] = gen_lr

            write_status(f"group_{grp}_train", g, {"group": grp, "samples": len(res.samples), "replay_samples": len(train_samples), "lr": round(gen_lr, 8)})
            t_tr0 = time.time()
            torch.manual_seed(args.seed+g*131)   # same dropout RNG on restart and for every group
            tr = train_epoch_on_samples(
                model, opt, rule_graph, train_samples, device, loss_cfg,
                group_mode=grp, batch_size=args.batch_size, epochs=args.epochs,
                seed=args.seed + g * 131, amp_bf16=args.amp_bf16,
                max_updates=args.max_updates, max_action_budget=args.max_action_budget,
            )
            tr["gen_lr"] = gen_lr
            tr["replay_window_used"] = len(replay_ring)
            tr["replay_samples"] = len(train_samples)
            if tr["steps"]<1:
                raise ArithmeticError("all updates invalid; refusing an unchanged numbered checkpoint")
            train_sec = round(time.time() - t_tr0, 2)

            # Update backward handoff schedule + interval bisection for Group C on independent diagnostic roots
            ec_info = None
            next_k_grid = list(active_k_grid)
            if grp == "C" and args.diag_curve_parents > 0:
                write_status(f"group_{grp}_exit_curve", g, {"group": grp})
                ec_info = evaluate_exit_curve(
                    decksearch_cmd=decksearch_cmd,
                    out_dir=gen_dir / "exit_curve",
                    student_model=model,
                    opponent_model=s0_frozen,
                    device=device,
                    k_grid=active_k_grid,
                    parents_per_k=args.diag_curve_parents,
                    seed=args.seed + 50000 + g * 211,
                    lanes=args.lanes,
                    workers=args.workers,
                    **teacher,
                    roster_dir=args.roster_dir,
                    include_full_teacher=(g == args.generations), shared_exits=shared_exits,
                    **wave_limits,
                )
                next_k_grid = ec_info.get("next_k_grid", active_k_grid)
                weights=_split_probabilities(ec_info["k_grid"],ec_info["scheduled_weights"],next_k_grid)
                k_weights_str=",".join(f"{w:.9g}" for w in weights)
                by_dependency=_class_weights(ec_info,next_k_grid)
                active_k_grid=next_k_grid
                if active_cell_weights is not None:
                    active_cell_weights = _next_cell_weights(active_cell_weights, ec_info)

            # Choose models only on development cells. The blind set remains sealed for acceptance.
            eval_info = None
            if args.eval_games > 0:
                write_status(f"group_{grp}_eval", g, {"group": grp})
                eval_info = evaluate_zero_search_match(
                    decksearch_cmd=decksearch_cmd,
                    out_dir=gen_dir / "eval_vs_s0",
                    candidate_model=model,
                    baseline_model=s0_frozen,
                    device=device,
                    split="val",
                    count=args.eval_games,
                    seed=args.seed + 90000 + g * 503,
                    lanes=args.lanes,
                    workers=args.workers,
                    roster_dir=args.roster_dir,
                    **wave_limits,
                )

            wave_acc_path = gen_dir / "wave" / "wave_accounting.json"
            wave_acc = json.loads(wave_acc_path.read_text(encoding="utf-8")) if wave_acc_path.exists() else {}
            if ladder_window:
                wave_acc["ladder_summary"]=res.cost["ladder_summary"]

            gen_rec = {
                "generation": g,
                "group": grp, "parent_sha256": parent_id, "campaign_sha256": campaign_id,
                "k_schedule_used": k_sched_str,
                "collect_sec": round(res.elapsed_sec, 2),
                "train_sec": train_sec,
                "gen_wall_sec": round(time.time() - t_gen_start, 2),
                "total_decisions": res.total_decisions,
                "wave_accounting": wave_acc,
                "gpu_wall_hours_collection_train": (res.elapsed_sec+train_sec)/3600 if device.type=="cuda" else 0.,
                "caps":dict(engine=args.engine_cap,network_rows=args.forward_cap,updates=args.max_updates),
                "samples": len(res.samples),
                "records": files_3,
                "replay_sha256": replay_hashes,
                "train": tr,
                "exit_curve": ec_info,
                "eval_vs_s0": eval_info,
                "next_k_grid": active_k_grid,
                "next_k_weights": k_weights_str,
                "next_dependency_weights":by_dependency,
                "next_cell_weights":active_cell_weights,
                "anchor_weights_sha256":identity,
            }
            _commit_generation(ckpt_path, model, opt, gen_rec)
            parent_id = gen_rec["checkpoint_sha256"]
            history_gens.append(gen_rec)
            print(
                f"[V9-{grp} G{g:03d}] loss={tr['loss']:.4f} pair={tr['l_pair']:.4f} wdl={tr['l_wdl']:.4f} ev={tr['l_event']:.4f} "
                f"pairs={tr['pair_samples']} vals={tr['value_samples']} skip={tr['skipped_nonfinite']} "
                f"eval_vs_s0={eval_info['mean_score'] if eval_info else 'na'} wall={gen_rec['gen_wall_sec']}s",
                flush=True,
            )

            del res, train_samples, chunk_samples
            # Release rows that cannot appear in the next optimizer step before the next collection.
            if len(replay_ring) == replay_window:
                replay_ring.popleft()
            gc.collect()
            if device.type == "cuda":
                torch.cuda.empty_cache()

        final_group_models[grp] = grp_dir / f"gen_{args.generations:03d}" / f"v9_{grp}_g{args.generations:03d}.pt"

        # Fresh diagnostic roots. Same old proposals and opponent; only post-fork actors change.
        post_fc_summary = None
        if grp == "C" and args.diag_parents > 0:
            post_fc_path = grp_dir / f"post_four_cell_g{args.generations:03d}.json"
            post_context=dict(campaign=campaign_id,anchor=identity,candidate=parent_id,engine_lock=engine_lock,
                              folders=[grp_dir/f"post_four_cell_g{args.generations:03d}_wave"])
            if post_fc_path.exists():
                post_fc_summary = _diagnostic(post_fc_path,**post_context)
                if post_fc_summary.get("teacher_recipe") != teacher:
                    raise ValueError("post-training four-cell teacher differs from the starting diagnostic")
            else:
                write_status("group_C_post_four_cell", args.generations, {"group": "C", "parents": args.diag_parents})
                fc_post_res, _ = run_v9_wave(
                    decksearch_cmd=decksearch_cmd,
                    out_dir=grp_dir / f"post_four_cell_g{args.generations:03d}_wave",
                    student_model=model,
                    opponent_model=s0_frozen,
                    device=device,
                    mode="four_cell",
                    split="train",
                    seed=args.seed + 7201, early_model=s0_frozen, version_tag=args.generations,
                    count=args.diag_parents,
                    lanes=args.lanes,
                    workers=args.workers,
                    **teacher,
                    k_schedule=args.k_schedule,
                    roster_dir=args.roster_dir,
                    record_natural_steps=False,
                    **wave_limits,
                )
                post_fc_summary = summarize_four_cell(fc_post_res.finished)
                post_fc_summary["teacher_recipe"] = teacher
                post_fc_summary["locked_continuations"] = fc_post_res.locked
                _diagnostic(post_fc_path,save=post_fc_summary,**post_context)
                print(f"[V9-C PostFourCell G{args.generations:03d}] {post_fc_summary}", flush=True)

        campaign_summary[grp] = {"generations": history_gens, "post_four_cell": post_fc_summary}
        _save_json(grp_dir / "summary.json", campaign_summary[grp])

    # 4. Direct Head-to-Head Zero-Search Matches between final A / B / C models (Section 7.2)
    head_to_head: Dict[str, Dict] = {}
    if set(groups) >= {"A", "B", "C"} and args.eval_games > 0:
        h2h_pairs = [("C", "A"), ("C", "B"), ("B", "A")]
        for g_cand, g_base in h2h_pairs:
            p_cand = final_group_models.get(g_cand)
            p_base = final_group_models.get(g_base)
            if p_cand and p_base and p_cand.exists() and p_base.exists():
                write_status(f"h2h_{g_cand}_vs_{g_base}", args.generations, {"pair": f"{g_cand}_vs_{g_base}"})
                m_cand, _ = load_checkpoint(p_cand, device)
                m_base, _ = load_checkpoint(p_base, device)
                m_cand.eval()
                m_base.eval()
                res_h2h = evaluate_zero_search_match(
                    decksearch_cmd=decksearch_cmd,
                    out_dir=out_root / "head_to_head" / f"{g_cand}_vs_{g_base}",
                    candidate_model=m_cand,
                    baseline_model=m_base,
                    device=device,
                    split="val",
                    count=args.eval_games,
                    seed=args.seed + 77700 + ord(g_cand) * 13 + ord(g_base),
                    lanes=args.lanes,
                    workers=args.workers,
                    roster_dir=args.roster_dir,
                    **wave_limits,
                )
                head_to_head[f"{g_cand}_vs_{g_base}"] = res_h2h
                score_text = "unknown" if res_h2h["mean_score"] is None else f'{res_h2h["mean_score"]:.4f}'
                print(
                    f"[V9-H2H {g_cand} vs {g_base}] mean={score_text} unknown={res_h2h['unknown']} "
                    f"({res_h2h['wins']}W/{res_h2h['draws']}D/{res_h2h['losses']}L, ci95={res_h2h['delta_vs_50_ci95']})",
                    flush=True,
                )
                del m_cand, m_base
                if device.type == "cuda":
                    torch.cuda.empty_cache()

    campaign_summary["head_to_head"] = head_to_head
    _save_json(out_root / "campaign_summary.json", campaign_summary)
    write_status("done", args.generations, {"groups": groups, "head_to_head": head_to_head})
    print("[V9-Campaign] COMPLETE.", flush=True)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Reshadow V9 End-to-End Campaign Trainer")
    p.add_argument("--decksearch-cmd", type=str, required=True, help="e.g. 'dotnet bin/DeckSearch.dll'")
    p.add_argument("--out", type=str, required=True)
    p.add_argument("--phase", type=str, default="all", choices=["all", "diag71", "compare72", "train_c"])
    p.add_argument("--device", type=str, default="cuda")
    p.add_argument("--roster-dir", type=str, default="")
    p.add_argument("--init-checkpoint", type=str, default="")
    p.add_argument("--seed", type=int, default=20261214)
    p.add_argument("--generations", type=int, default=4)
    p.add_argument("--s0-parents", type=int, default=272)
    p.add_argument("--s0-source",choices=("r127","selfplay-only"),default="r127")
    p.add_argument("--r127-dir",default="runs/v8_persistent_20261212")
    p.add_argument("--r127-parents",type=int,default=272,choices=range(1,273),metavar="1..272")
    p.add_argument("--diag-parents", type=int, default=1088)
    p.add_argument("--tactical-diagnostic", action="store_true", help="one generation only; not evidence for cross-turn transfer")
    p.add_argument("--parents-per-gen", type=int, default=1088)
    p.add_argument("--diag-curve-parents", type=int, default=272)
    p.add_argument("--eval-games", type=int, default=392)
    p.add_argument("--lanes", type=int, default=64)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--solver-budget", type=int, default=160)
    p.add_argument("--engine-cap", type=int, default=50000000, help="all executed game transitions per collection wave")
    p.add_argument("--forward-cap", type=int, default=800000, help="all policy rows per collection wave")
    p.add_argument("--max-updates", type=int, default=256)
    p.add_argument("--rule-format", choices=("tree-v1","graph-v1"), default="tree-v1")
    p.add_argument("--k-schedule", type=str, default="1,4,8,16,24,32")
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--max-action-budget", type=int, default=16384,
        help="padded menu cells per inference/optimization batch; never truncates one menu")
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--lr", type=float, default=1.5e-4)
    p.add_argument("--eta", type=float, default=2.0)
    p.add_argument("--wdl-weight", type=float, default=1.0)
    p.add_argument("--kl-weight", type=float, default=0.02)
    p.add_argument("--family-anchor-weight",type=float,default=0.,
                   help="soft greedy-family KL on free or neutral rows (train_c transfer only)")
    p.add_argument("--on-policy-weight", type=float, default=0.0)
    p.add_argument("--rule-dim", type=int, default=128)
    p.add_argument("--rule-layers", type=int, default=4)
    p.add_argument("--state-dim", type=int, default=256)
    p.add_argument("--state-heads", type=int, default=8)
    p.add_argument("--state-layers", type=int, default=6)
    p.add_argument("--grad-checkpoint", action="store_true")
    p.add_argument("--amp-bf16", action="store_true")
    p.add_argument("--replay-window", type=int, default=1, help="sliding window of recent generations' on-policy samples kept in RAM")
    p.add_argument("--lr-min-ratio", type=float, default=1.0, help="cosine LR decay floor ratio across generations in (0, 1]")
    p.add_argument("--max-turn-span", type=int, default=1, help="cross-turn symbolic backward solver span")
    p.add_argument("--tactical-margin", type=float, default=0.0, help="min advantage margin for Stage-3 heuristic fallback (0=legacy always)")
    p.add_argument("--dynamic-cell-weights", action="store_true", help="enable anonymous entropy x underperformance dynamic train cell weighting")
    p.add_argument("--conditional-redraw",action="store_true",
                   help="resample an unseen opening suffix only after binding both moves")
    p.add_argument("--ladder-window",type=int,default=0,help="contiguous owner decisions starting at K")
    p.add_argument("--ladder-cuts",type=int,default=0,help="max distinct interventions per parent, complete autonomous continuations")
    p.add_argument("--shared-exits",action="store_true",help="one live teacher trajectory per diagnostic opening")
    p.add_argument("--prior-schedule",default="",help="previous pure-selfplay campaign, scheduling only")
    p.add_argument("--ladder-engine-receipt",default="",help="current instrumented handoff protocol for schedule transfer")
    return p.parse_args()


if __name__ == "__main__":
    run_campaign(parse_args())
