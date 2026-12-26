"""Reshadow V8 — Three Core Training Losses with Independent-Root Normalization (Section 6).

Losses:
  1. L_build:
     Feasible provider set multi-label BCE + conflict flag BCE,
     masked strictly to `status == "verified"`.
  2. L_exec:
     -log sum_{a in equiv} pi(a | I, P, cursor)
     over verified equivalent engine actions (log-sum-exp in log-softmax space),
     masked strictly to `status == "verified"`.
  3. L_select:
     [(s(I, P) - s(I, Q)) - Delta]^2
     STRICTLY gated to `evidence_kind == "natural_paired"` AND `status == "verified"`
     AND `delta is not None`.
     Conditional-practice samples NEVER produce any gradient on `selector_head`!
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import torch
import torch.nn.functional as F


@dataclass
class V8LossWeights:
    w_build: float = 0.5
    w_exec: float = 1.0
    w_select: float = 1.0


def compute_build_loss(
    provider_logits: torch.Tensor,  # [B, N_ops]
    conflict_logit: torch.Tensor,  # [B]
    provider_targets: torch.Tensor,  # [B, N_ops] in {0, 1}
    conflict_targets: torch.Tensor,  # [B] in {0, 1}
    verified_mask: torch.Tensor,  # [B] bool
    root_weights: torch.Tensor,  # [B] float (1 / count_in_root)
) -> torch.Tensor:
    w = verified_mask.float() * root_weights
    denom = w.sum()
    if denom.item() <= 0.0:
        return provider_logits.sum() * 0.0

    known = provider_targets >= 0
    raw = F.binary_cross_entropy_with_logits(provider_logits, provider_targets.clamp_min(0), reduction="none")
    prov_bce = (raw * known).sum(-1) / known.sum(-1).clamp_min(1)
    conf_bce = F.binary_cross_entropy_with_logits(conflict_logit, conflict_targets, reduction="none")
    per_sample = prov_bce + 0.25 * conf_bce
    return (per_sample * w).sum() / denom.clamp(min=1e-6)


def compute_exec_loss(
    exec_logits: torch.Tensor,  # [B, N_act]
    equiv_mask: torch.Tensor,  # [B, N_act] bool (True for verified equivalent actions)
    legal_pad_mask: torch.Tensor,  # [B, N_act] bool (True for padded actions)
    verified_mask: torch.Tensor,  # [B] bool
    root_weights: torch.Tensor,  # [B] float
) -> torch.Tensor:
    """Computes -log sum_{a in equiv} pi(a | I, P, cursor) normalized per independent root."""
    valid_equiv = equiv_mask & (~legal_pad_mask)
    has_equiv = valid_equiv.any(dim=-1)
    w = (verified_mask & has_equiv).float() * root_weights
    denom = w.sum()
    if denom.item() <= 0.0:
        return exec_logits.sum() * 0.0

    masked_logits = exec_logits.masked_fill(legal_pad_mask, -1e4)
    log_probs = F.log_softmax(masked_logits, dim=-1)  # [B, N_act]
    equiv_log_probs = log_probs.masked_fill(~valid_equiv, -1e4)
    # log(sum_{a in equiv} pi(a)) = logsumexp(log_probs[equiv])
    log_sum_p = torch.logsumexp(equiv_log_probs, dim=-1)
    per_sample = -log_sum_p.clamp(max=0.0)
    return (per_sample * w).sum() / denom.clamp(min=1e-6)


def compute_select_loss(
    score_p: torch.Tensor,  # [B]
    score_q: torch.Tensor,  # [B]
    delta_target: torch.Tensor,  # [B] in [-1, 1]
    natural_paired_mask: torch.Tensor,  # [B] bool (ONLY natural_paired + verified + has_delta!)
    root_weights: torch.Tensor,  # [B] float
) -> torch.Tensor:
    """Computes [(s(I, P) - s(I, Q)) - Delta]^2.

    CRITICAL INVARIANT: when `natural_paired_mask` is all-False (e.g. a batch of
    `conditional_practice` or `unknown` samples), returns a detached zero scalar
    so `selector_head` receives EXACTLY zero gradient!
    """
    w = natural_paired_mask.float() * root_weights
    denom = w.sum()
    if denom.item() <= 0.0:
        return torch.zeros((), dtype=score_p.dtype, device=score_p.device)

    diff = (score_p - score_q) - delta_target
    # Zero out non-eligible samples BEFORE squaring so they never contribute gradient.
    per_sample = (diff * w) * diff
    return per_sample.sum() / denom.clamp(min=1e-6)


def compute_v8_losses(
    outputs: Dict[str, torch.Tensor],
    batch: Dict[str, torch.Tensor],
    weights: V8LossWeights | None = None,
) -> Dict[str, torch.Tensor]:
    lw = weights or V8LossWeights()
    root_w = batch["root_weights"]
    build_mask = batch.get("build_eligible_mask", batch["verified_mask"])
    exec_mask = batch.get("exec_eligible_mask", batch["verified_mask"])

    l_build = compute_build_loss(
        provider_logits=outputs["provider_logits"],
        conflict_logit=outputs["conflict_logit"],
        provider_targets=batch["provider_targets"],
        conflict_targets=batch["conflict_targets"],
        verified_mask=build_mask,
        root_weights=root_w,
    )
    l_exec = compute_exec_loss(
        exec_logits=outputs["exec_logits"],
        equiv_mask=batch["equiv_mask"],
        legal_pad_mask=batch["legal_pad_mask"],
        verified_mask=exec_mask,
        root_weights=root_w,
    )
    if "score_q" in outputs:
        l_select = compute_select_loss(
            score_p=outputs["score_p"],
            score_q=outputs["score_q"],
            delta_target=batch["delta_target"],
            natural_paired_mask=batch["select_eligible_mask"],
            root_weights=root_w,
        )
    else:
        l_select = torch.zeros((), dtype=l_exec.dtype, device=l_exec.device)

    # A direct action is a preference only for a verified first divergence.
    # A whole-plan advantage is not automatically a reward for every step.
    prior = l_exec.new_zeros(())
    path = l_exec.new_zeros(())
    if "opening_logits" in outputs and "direct_eligible_mask" in batch:
        prior = compute_exec_loss(outputs["opening_logits"], batch["equiv_mask"], batch["legal_pad_mask"],
                                  batch["direct_eligible_mask"], root_w)
        pairs = outputs.get("route_logits")
        if pairs is not None and "pair_indices" in batch:
            i, j = batch["pair_indices"].unbind(-1)
            rows = (i>=0) & (j>=0) & (i!=j) & exec_mask
            if rows.any():
                targets = i[rows] * pairs.shape[-1] + j[rows]
                nll = F.cross_entropy(pairs[rows].flatten(1), targets, reduction="none")
                path = (nll * root_w[rows]).sum() / root_w[rows].sum().clamp_min(1e-6)
    total = lw.w_build * l_build + lw.w_exec * l_exec + lw.w_select * l_select + 0.5 * prior + 0.3 * path
    return {
        "loss": total,
        "l_build": l_build,
        "l_exec": l_exec,
        "l_select": l_select,
        "l_opening": prior,
        "l_route": path,
    }
