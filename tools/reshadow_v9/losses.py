"""Reshadow V9 — Loss Functions & Unbiased Control-Variate Estimators (Sections 5.1, 5.2, 7.2 & Appendix).

Implements:
  - Exact `mean_by_parent` parent-level aggregation (every natural parent weighted equally).
  - Pairwise logit-difference improvement loss `L_pair` with optional safe target clamping
    to prevent runaway logit explosion on bad actions while preserving exact updates.
  - WDL cross-entropy `L_WDL` strictly masked to student's own realized outcomes (arm `b` at handoff
    and natural student games; never teacher-controlled prefixes).
  - Full-menu KL anchor `L_KL = D_KL(pi_g || pi_theta)` refreshed each generation.
  - Visible consequence auxiliary loss `L_event` (SmoothL1 on realized visible deltas).
  - Unbiased truncated control-variate estimator `D_hat = m + (B / p) * (d - m)` (Section 5.2).
  - Group A Search-Distillation soft-target loss (Section 7.2) over compared actions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import torch
import torch.nn.functional as F


@dataclass
class V9LossConfig:
    eta: float = 2.0
    wdl_weight: float = 1.0
    kl_weight: float = 0.02
    event_weight: float = 0.10
    target_clamp: float = 0.0  # Disabled by default (preserves Section 5.2 unbiasedness & Section 5.1 preference)
    on_policy_student_weight: float = 0.0  # Optional auxiliary on-policy weight (0.0 for strict V9 spec)
    family_anchor_weight: float = 0.0  # transfer only, never an inference-time controller
    # Opt-in only: a new objective for pairs with both realized continuations.
    realized_margin: float = 0.0


def mean_by_parent(x: torch.Tensor, mask: torch.Tensor, parent: torch.Tensor) -> torch.Tensor:
    """Exact Appendix `mean_by_parent`: averages within each parent group, then across parents."""
    x_valid = x[mask]
    if not x_valid.numel():
        # Empty sum retains the gradient connection without reading discarded NaN/Inf.
        return x_valid.sum()
    _, group, counts = parent[mask].unique(return_inverse=True, return_counts=True)
    return (x_valid / counts[group].to(x_valid.dtype)).sum() / float(counts.numel())


def unbiased_truncated_diff(
    m: torch.Tensor,          # [B] frozen value expectation difference V_g(after a) - V_g(after b)
    d: torch.Tensor,          # [B] true realized terminal difference z_a - z_b (only needed where coin == 1)
    coin: torch.Tensor,       # [B] float/bool Bernoulli(p) independent of future outcomes
    p: float,                 # strictly positive truncation-rollout probability in (0, 1]
) -> torch.Tensor:
    """Section 5.2 unbiased estimator: D_hat = m + (B / p) * (d - m). Never clips the correction."""
    if not (0.0 < p <= 1.0):
        raise ValueError(f"p must be in (0, 1], got {p}")
    if not torch.all((coin == 0) | (coin == 1)):
        raise ValueError("truncation requires a Bernoulli coin")
    # Completed branches carry a terminal difference; every other branch may store NaN.
    # Select before arithmetic: 0 * NaN would discard precisely the unobserved controls.
    observed = torch.where(coin.bool(), d, m)
    return m + (coin.to(m.dtype) / float(p)) * (observed - m)


def appendix_core_loss(
    logits: torch.Tensor,   # [B, A]
    old: torch.Tensor,      # [B, A]
    wdl: torch.Tensor,      # [B, 3] (loss, draw, win)
    a: torch.Tensor,        # [B] int64
    b: torch.Tensor,        # [B] int64
    za: torch.Tensor,       # [B] float32 in {0, 0.5, 1}
    zb: torch.Tensor,       # [B] float32 in {0, 0.5, 1}
    parent: torch.Tensor,   # [B] int64
    eta: float = 2.0,
) -> torch.Tensor:
    """Verbatim Appendix reference core loss for contract testing against Handoff.cs."""
    i = torch.arange(a.numel(), device=a.device)
    target = (old[i, a] - old[i, b] + eta * (za - zb)).detach()
    pair = mean_by_parent((logits[i, a] - logits[i, b] - target).square(), a != b, parent)
    value = F.cross_entropy(wdl, (2 * zb).round().long().clamp(0, 2), reduction="none")
    return pair + mean_by_parent(value, torch.ones_like(b, dtype=torch.bool), parent)


def family_anchor(logits, old_logits, legal_valid, legal, parent, decisive, a, b):
    """Trust-region on the best legal candidate PER KIND, not menu mass.

    In greedy deployment one 1-vs-255 menu is a contest between two maxima,
    not a vote weighted by the number of equivalent material subsets. Anchor
    this contest softly on neutral and free rows. A directly observed result
    distinguishing alternatives of different kinds is allowed to override it.
    No access to identities, future branches or an old network at inference.
    """
    if legal is None or legal.shape[:2]!=logits.shape or legal.shape[-1]<9:
        raise ValueError("family anchor requires the nine explicit legal families")
    kinds=legal[:,:,:9]
    valid=legal_valid.bool()
    basis=((kinds==0)|(kinds==1)).all(-1) & (kinds.sum(-1)==1)
    if not bool((basis|~valid).all()):
        raise ValueError("bad action family in a legal student menu")
    member=valid.unsqueeze(-1)&(kinds==1)
    eligible=member.any(1).sum(-1)>1
    ix=torch.arange(len(parent),device=logits.device)
    # a,b are safe (clamped) indices. Non-pair rows always keep the anchor.
    exempt=decisive & (kinds[ix,a]!=kinds[ix,b]).any(-1)
    protect=eligible & ~exempt
    def family_logits(raw):
        scores=raw.float().unsqueeze(-1).masked_fill(~member,-1e6).amax(1)
        return F.log_softmax(scores/0.35,dim=-1)
    lp=family_logits(old_logits.detach())
    new=family_logits(logits)
    cost=(lp.exp()*(lp-new)).sum(-1).clamp_min(0.)
    return mean_by_parent(cost,protect,parent),protect.sum(),(exempt & eligible).sum()


def compute_v9_loss(
    logits: torch.Tensor,                       # [B, A]
    old_logits: torch.Tensor,                   # [B, A]
    legal_valid: torch.Tensor,                  # [B, A] bool
    wdl: torch.Tensor,                          # [B, 3]
    a: torch.Tensor,                            # [B] int64
    b: torch.Tensor,                            # [B] int64
    za: torch.Tensor,                           # [B] float32
    zb: torch.Tensor,                           # [B] float32
    parent: torch.Tensor,                       # [B] int64
    pair_mask: Optional[torch.Tensor] = None,   # [B] bool
    value_mask: Optional[torch.Tensor] = None,  # [B] bool
    delta_override: Optional[torch.Tensor] = None,  # [B] optional unbiased truncated D_hat
    event_pred: Optional[torch.Tensor] = None,  # [B, De_t]
    event_target: Optional[torch.Tensor] = None,  # [B, De_t]
    event_mask: Optional[torch.Tensor] = None,  # [B] bool
    cfg: V9LossConfig = V9LossConfig(),
    legal: Optional[torch.Tensor] = None,
) -> Dict[str, torch.Tensor]:
    """Full V9 loss: L = L_pair + w_wdl * L_WDL + w_kl * L_KL + w_event * L_event."""
    B, A = logits.shape
    idx = torch.arange(B, device=logits.device)

    valid_a = (a >= 0) & (a < A)
    valid_b = (b >= 0) & (b < A)
    safe_a = a.clamp(0, max(0, A - 1))
    safe_b = b.clamp(0, max(0, A - 1))
    valid_a = valid_a & legal_valid[idx, safe_a]
    valid_b = valid_b & legal_valid[idx, safe_b]

    # Compute losses in float32 for strict numerical stability under bf16/fp16 autocast
    logits_f = logits.float()
    old_f = old_logits.float().detach()
    wdl_f = wdl.float()

    # 1. Pairwise logit-difference improvement loss (L_pair)
    delta_raw = (za.float() - zb.float()) if delta_override is None else delta_override.float()
    p_mask = valid_a & valid_b & (a != b) & torch.isfinite(delta_raw)
    if pair_mask is not None:
        p_mask = p_mask & pair_mask.bool()

    # CRITICAL: sanitize NaN BEFORE squaring so masked-out rows NEVER generate 0.0 * NaN = NaN in autograd!
    safe_delta = torch.where(p_mask, torch.nan_to_num(delta_raw, nan=0.0, posinf=0.0, neginf=0.0), torch.zeros_like(delta_raw))
    prior = torch.where(p_mask, old_f[idx, safe_a] - old_f[idx, safe_b], 0.0)
    raw_target = prior + cfg.eta * safe_delta
    if cfg.target_clamp > 0 and delta_override is None:
        raw_target = raw_target.clamp(-cfg.target_clamp, cfg.target_clamp)
    target = raw_target.detach()
    current = torch.where(p_mask, logits_f[idx, safe_a] - logits_f[idx, safe_b], 0.0)
    if cfg.realized_margin:
        if delta_override is None or not 0 < cfg.realized_margin <= 1:
            raise ValueError("a realized margin requires paired suffix outcomes")
        # Change rank when there is measured regret, not by an additive step
        # off an arbitrarily wrong prior. The hinge stops once the winning
        # option is ahead. One changed continuation gets half the weight of
        # two; conflicting or identical outcomes supply no directional vote.
        regret=(cfg.realized_margin - safe_delta.sign()*current).clamp_min(0.)
        diff_err = safe_delta.abs() * F.smooth_l1_loss(
            regret, torch.zeros_like(regret), reduction='none', beta=cfg.realized_margin)
    else:
        diff_err = (current - target).square()
    l_pair = mean_by_parent(diff_err, p_mask, parent)

    # 2. Student WDL cross-entropy (strictly on finite valid student outcomes zb)
    zb_f = zb.float()
    v_mask = torch.isfinite(zb_f) & (zb_f >= 0.0) & (zb_f <= 1.0)
    if value_mask is not None:
        v_mask = v_mask & value_mask.bool()
    safe_zb = torch.where(v_mask, torch.nan_to_num(zb_f, nan=0.5), torch.full_like(zb_f, 0.5))
    wdl_cls = (2.0 * safe_zb.clamp(0.0, 1.0)).round().long().clamp(0, 2)
    wdl_ce = F.cross_entropy(wdl_f, wdl_cls, reduction="none")
    l_wdl = mean_by_parent(wdl_ce, v_mask, parent)

    # 3. Full-menu KL regularizer D_KL(pi_g || pi_theta) on valid legal actions (float32 safe)
    masked_old = old_f.masked_fill(~legal_valid, -1e9)
    masked_new = logits_f.masked_fill(~legal_valid, -1e9)
    log_p_old = F.log_softmax(masked_old, dim=-1)
    p_old = torch.exp(log_p_old) * legal_valid.float()
    log_p_new = F.log_softmax(masked_new, dim=-1)
    # Zero out invalid slots BEFORE multiplying p_old * (log_p_old - log_p_new) to prevent 0 * inf = NaN
    kl_terms = torch.where(legal_valid, p_old * (log_p_old - log_p_new), torch.zeros_like(log_p_new))
    kl_per_row = kl_terms.sum(dim=-1).clamp_min(0.0)
    has_menu = legal_valid.sum(dim=-1) > 1
    l_kl = mean_by_parent(kl_per_row, has_menu, parent)

    # 4. Next-step visible consequence auxiliary loss (L_event)
    if event_pred is not None and event_target is not None and cfg.event_weight > 0:
        ev_t = event_target.float()
        finite_ev = torch.isfinite(ev_t).all(dim=-1)
        e_mask = finite_ev if event_mask is None else (event_mask.bool() & finite_ev)
        safe_ev_t = torch.where(e_mask.unsqueeze(-1), torch.nan_to_num(ev_t, nan=0.0), torch.zeros_like(ev_t))
        e_err = F.smooth_l1_loss(event_pred.float(), safe_ev_t, reduction="none").mean(dim=-1)
        l_event = mean_by_parent(e_err, e_mask, parent)
    else:
        l_event = logits_f[:0].sum()

    # 5. Optional mild on-policy student advantage loss on natural student decisions (0.0 by default)
    if cfg.on_policy_student_weight > 0 and value_mask is not None:
        with torch.no_grad():
            wdl_p = F.softmax(wdl_f.detach(), dim=-1)
            v_est = wdl_p[:, 2] + 0.5 * wdl_p[:, 1]
            adv = (safe_zb - v_est).clamp(-1.0, 1.0)
        act_mask = valid_b & v_mask & has_menu
        log_pb = log_p_new[idx, safe_b]
        old_log_pb = log_p_old[idx, safe_b].detach()
        ratio = torch.exp((log_pb - old_log_pb).clamp(-2.0, 2.0))
        surr = -torch.minimum(ratio * adv, ratio.clamp(0.85, 1.15) * adv)
        l_onpol = mean_by_parent(surr, act_mask, parent)
    else:
        l_onpol = logits_f[:0].sum()

    extra={}
    l_family=logits_f[:0].sum()
    if cfg.family_anchor_weight>0:
        l_family, protected, exempt=family_anchor(
            logits_f,old_f,legal_valid,legal,parent,p_mask & (safe_delta!=0),safe_a,safe_b)
        extra={"l_family":l_family.detach(),"family_rows":protected.detach(),
               "family_free_pairs":exempt.detach()}
    total = (
        l_pair
        + cfg.family_anchor_weight * l_family
        + cfg.wdl_weight * l_wdl
        + cfg.kl_weight * l_kl
        + cfg.event_weight * l_event
        + cfg.on_policy_student_weight * l_onpol
    )
    return {
        **extra,
        "loss": total,
        "l_pair": l_pair.detach(),
        "l_wdl": l_wdl.detach(),
        "l_kl": l_kl.detach(),
        "l_event": l_event.detach(),
        "l_onpol": l_onpol.detach(),
        "pair_count": p_mask.sum().detach(),
        "value_count": v_mask.sum().detach(),
    }


def compute_group_a_distill_loss(
    logits: torch.Tensor,          # [B, A]
    old_logits: torch.Tensor,      # [B, A]
    legal_valid: torch.Tensor,     # [B, A] bool
    compared_mask: torch.Tensor,   # [B, A] bool (True ONLY for actions actually evaluated by teacher)
    q_teacher: torch.Tensor,       # [B, A] float32 Q_T estimated from independent pre-execution planning
    wdl: torch.Tensor,             # [B, 3]
    z_teacher: torch.Tensor,       # [B] float32 realized teacher continuation outcome in {0, 0.5, 1}
    parent: torch.Tensor,          # [B] int64
    event_pred: Optional[torch.Tensor] = None,
    event_target: Optional[torch.Tensor] = None,
    event_mask: Optional[torch.Tensor] = None,
    cfg: V9LossConfig = V9LossConfig(),
) -> Dict[str, torch.Tensor]:
    """Section 7.2 Group A Search-Distillation loss: soft target ~ pi_g * exp(eta * Q_T) on compared subset."""
    B, _ = logits.shape
    logits_f = logits.float()
    old_f = old_logits.float().detach()
    wdl_f = wdl.float()
    q_safe = torch.nan_to_num(q_teacher.float().detach(), nan=0.0, posinf=0.0, neginf=0.0)

    comp = compared_mask & legal_valid & torch.isfinite(q_teacher)
    has_comp = comp.sum(dim=-1) >= 2

    # Soft target strictly over compared actions (uncompared actions masked out cleanly in float32)
    target_logits = (old_f + cfg.eta * q_safe).masked_fill(~comp, -1e9)
    target_probs = F.softmax(target_logits, dim=-1) * comp.float()
    student_sub_logp = F.log_softmax(logits_f.masked_fill(~comp, -1e9), dim=-1)
    ce_terms = torch.where(comp, -(target_probs * student_sub_logp), torch.zeros_like(student_sub_logp))
    ce_sub = ce_terms.sum(dim=-1)
    l_distill = mean_by_parent(ce_sub, has_comp, parent)

    zt_f = z_teacher.float()
    v_mask = torch.isfinite(zt_f) & (zt_f >= 0.0) & (zt_f <= 1.0)
    safe_zt = torch.where(v_mask, torch.nan_to_num(zt_f, nan=0.5), torch.full_like(zt_f, 0.5))
    wdl_cls = (2.0 * safe_zt.clamp(0.0, 1.0)).round().long().clamp(0, 2)
    l_wdl = mean_by_parent(F.cross_entropy(wdl_f, wdl_cls, reduction="none"), v_mask, parent)

    masked_old = old_f.masked_fill(~legal_valid, -1e9)
    masked_new = logits_f.masked_fill(~legal_valid, -1e9)
    log_p_old = F.log_softmax(masked_old, dim=-1)
    p_old = torch.exp(log_p_old) * legal_valid.float()
    log_p_new = F.log_softmax(masked_new, dim=-1)
    kl_terms = torch.where(legal_valid, p_old * (log_p_old - log_p_new), torch.zeros_like(log_p_new))
    kl_per_row = kl_terms.sum(dim=-1).clamp_min(0.0)
    l_kl = mean_by_parent(kl_per_row, legal_valid.sum(dim=-1) > 1, parent)

    if event_pred is not None and event_target is not None and cfg.event_weight > 0:
        ev_t = event_target.float()
        finite_ev = torch.isfinite(ev_t).all(dim=-1)
        e_mask = finite_ev if event_mask is None else (event_mask.bool() & finite_ev)
        safe_ev_t = torch.where(e_mask.unsqueeze(-1), torch.nan_to_num(ev_t, nan=0.0), torch.zeros_like(ev_t))
        l_event = mean_by_parent(F.smooth_l1_loss(event_pred.float(), safe_ev_t, reduction="none").mean(dim=-1), e_mask, parent)
    else:
        l_event = logits_f[:0].sum()

    total = l_distill + cfg.wdl_weight * l_wdl + cfg.kl_weight * l_kl + cfg.event_weight * l_event
    return {
        "loss": total,
        "l_pair": l_distill.detach(),
        "l_wdl": l_wdl.detach(),
        "l_kl": l_kl.detach(),
        "l_event": l_event.detach(),
        "pair_count": has_comp.sum().detach(),
        "value_count": v_mask.sum().detach(),
    }
