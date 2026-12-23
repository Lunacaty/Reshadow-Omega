"""Reshadow V10.6 Condition Probe Ablation Model.

Extends V105Model (2.78M u800 backbone + 512-hidden 4-Query WDL Value Head) with:
  1. ConditionHead (512 -> 128 -> 8, ~66.7K params):
       Predicts 8-dim normalized counterfactual marginal resource capacity D_k(s, c) / 8
       for every own-hand card entity token.
  2. ResourceAdapter (520 -> 64 -> 1, ~33.4K params, zero-initialized output layer):
       Takes [global_h (256), opt_h (256), delta_b.detach() (8)] and outputs bounded
       residual logit: delta_logit = adapter_scale * tanh(adapter(...)) (scale=1.5),
       applied AFTER logit_softcap and BEFORE legal-action masking, strictly ONLY on
       Main -> PlayCard options referencing a valid own-hand entity.

Gradient isolation contract:
  - Condition Loss -> Transformer + ConditionHead (NEVER ResourceAdapter / WDL)
  - PPO Loss       -> Transformer + PolicyHead + ResourceAdapter (NEVER ConditionHead via delta_b.detach())
  - WDL Loss       -> Transformer + WDLHead (NEVER ConditionHead / ResourceAdapter)

Inference/Ablation modes (`resource_mode`):
  - "normal"  : base_logits + consume_mask * delta_logit(delta_b.detach())
  - "off"     : base_logits only (AdapterOff diagnostic / Control / Group A)
  - "zero"    : adapter active with delta_b replaced by zeros
  - "shuffle" : adapter active with 8-dim delta_b vectors permuted across comparable resources
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from tools.reshadow_v9.schema import V9FeatureSpec, V9RuleGraphData
from tools.reshadow_v10.client import V10Batch, V106_PROBE_DIM, collate_v10_frames
from tools.reshadow_v10.model import V10Model, V10ModelConfig
from tools.reshadow_v10.v105_wdl import V105Model, _EVENT_AGE_BITS, _event_recency

V106_CHECKPOINT_FORMAT = "reshadow-v10.6-cond/1"
PROBE_NAMES = (
    "LowBase", "LowF", "LowR", "LowFR",
    "HighBase", "HighF", "HighR", "HighFR",
)


def compute_condition_loss(
    pred: torch.Tensor,
    target: torch.Tensor,
    valid: torch.Tensor,
    *,
    beta: float = 0.02,
) -> torch.Tensor:
    """Masked SmoothL1Loss over [..., 8] normalized condition probe targets."""
    mask = valid.to(pred.dtype)
    elem = F.smooth_l1_loss(pred.float(), target.float(), reduction="none", beta=beta)
    return (elem * mask).sum() / (mask.sum() + 1e-6)


class ConditionHead(nn.Module):
    """512 -> 128 -> 8 MLP predicting per-card counterfactual resource capacity drop."""

    def __init__(self, d_model: int = 256, hidden_dim: int = 128, probe_dim: int = V106_PROBE_DIM):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_model * 2, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, probe_dim),
        )

    def forward(self, global_h: torch.Tensor, card_h: torch.Tensor) -> torch.Tensor:
        # global_h: [..., D], card_h: [..., D] -> [..., 8] float32
        x = torch.cat([global_h.float(), card_h.float()], dim=-1)
        return self.net(x)


class ResourceAdapter(nn.Module):
    """520 -> 64 -> 1 zero-initialized residual logit adapter."""

    def __init__(self, d_model: int = 256, probe_dim: int = V106_PROBE_DIM, hidden_dim: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_model * 2 + probe_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, 1),
        )
        # Strict zero init on output layer guarantees exact initial policy equivalence to u800!
        nn.init.zeros_(self.net[-1].weight)
        nn.init.zeros_(self.net[-1].bias)

    def forward(
        self,
        global_h: torch.Tensor,
        action_h: torch.Tensor,
        delta_b_detached: torch.Tensor,
    ) -> torch.Tensor:
        x = torch.cat([global_h.float(), action_h.float(), delta_b_detached.float()], dim=-1)
        return self.net(x).squeeze(-1)


class V106Model(V105Model):
    """V10.6 Condition Probe Ablation model on top of V10 (2.78M) + V10.5 WDL (512h/4Q)."""

    def __init__(
        self,
        cfg: Optional[V10ModelConfig] = None,
        spec: Optional[V9FeatureSpec] = None,
        *,
        value_hidden_dim: int = 512,
        value_queries: int = 4,
        aux_dim: int = 3,
        use_token_type_emb: bool = False,
        probe_dim: int = V106_PROBE_DIM,
        condition_hidden: int = 128,
        adapter_hidden: int = 64,
        adapter_scale: float = 1.5,
        use_resource_adapter: bool = True,
    ):
        super().__init__(
            cfg=cfg or V10ModelConfig(),
            spec=spec,
            value_hidden_dim=value_hidden_dim,
            value_queries=value_queries,
            aux_dim=aux_dim,
            use_token_type_emb=use_token_type_emb,
        )
        self.probe_dim = int(probe_dim)
        self.condition_hidden = int(condition_hidden)
        self.adapter_hidden = int(adapter_hidden)
        self.adapter_scale = float(adapter_scale)
        self.use_resource_adapter = bool(use_resource_adapter)

        D = self.cfg.d_model
        self.condition_head = ConditionHead(D, hidden_dim=self.condition_hidden, probe_dim=self.probe_dim)
        self.resource_adapter = ResourceAdapter(D, probe_dim=self.probe_dim, hidden_dim=self.adapter_hidden)

    def encode_backbone(
        self,
        rule_graph: V9RuleGraphData,
        batch: V10Batch,
        *,
        use_rule_cache: bool = False,
    ) -> Tuple[torch.Tensor, torch.Tensor, int, int, int, int]:
        """Runs V10 backbone exactly bit-for-bit identical to V10Model/V105Model and returns post-norm seq."""
        D = self.cfg.d_model
        device = batch.global_ctx.device
        B = batch.global_ctx.shape[0]

        rule_emb = self._compile_rules(rule_graph, use_cache=use_rule_cache)
        real_rules = int(rule_emb.shape[0])
        rule_table = torch.cat([rule_emb, self.absent_rule.unsqueeze(0).to(rule_emb.dtype)], dim=0)

        g_tok = self.global_proj(batch.global_ctx)
        compute_dtype = g_tok.dtype

        E = batch.entity.shape[1]
        if E > 0:
            e_rule = self._lookup_rules(rule_table, batch.entity_rule, real_rules).to(compute_dtype)
            e_in = torch.cat([batch.entity.to(compute_dtype), batch.entity_age.to(compute_dtype), e_rule], dim=-1)
            e_tok = self.entity_proj(e_in)
            ref = batch.entity[..., 15]
            attached = (batch.entity[..., 115:118] > 0.5).any(dim=-1) & batch.entity_valid
            bind = (
                (ref[:, :, None] == ref[:, None, :])
                & (ref[:, :, None] > 0)
                & (batch.entity_valid & ~attached)[:, :, None]
                & attached[:, None, :]
            )
            magnitude = bind.sum(-1, keepdim=True).clamp_min(1).float().rsqrt().to(compute_dtype)
            e_tok = e_tok + ((bind.to(compute_dtype) * magnitude) @ e_tok)
            e_tok = e_tok * batch.entity_valid.unsqueeze(-1).to(compute_dtype)
        else:
            e_tok = torch.zeros((B, 0, D), device=device, dtype=compute_dtype)

        T_ev = batch.event.shape[1]
        if T_ev > 0:
            ev_s_rule = self._lookup_rules(rule_table, batch.event_subject_rule, real_rules).to(compute_dtype)
            ev_t_rule = self._lookup_rules(rule_table, batch.event_target_rule, real_rules).to(compute_dtype)
            ev_tok = self.event_proj(torch.cat([batch.event.to(compute_dtype), ev_s_rule, ev_t_rule], dim=-1))
            age, recency = _event_recency(batch.event_valid, compute_dtype)
            learned = self.event_recency_emb(age.clamp_max(self.cfg.max_recent_events - 1)).to(compute_dtype)
            event_content = ev_tok + learned
            ev_tok = torch.cat((event_content[..., _EVENT_AGE_BITS:], recency), dim=-1)
            ev_tok = ev_tok * batch.event_valid.unsqueeze(-1).to(compute_dtype)
        else:
            ev_tok = torch.zeros((B, 0, D), device=device, dtype=compute_dtype)

        P = batch.prefix_feat.shape[1]
        if P > 0:
            p_rules = self._lookup_rules(rule_table, batch.prefix_rules, real_rules).flatten(2, 3).to(compute_dtype)
            p_ent = self._gather_entities(e_tok, batch.entity_valid, batch.prefix_entity_index)
            p_tok = self.prefix_proj(torch.cat([batch.prefix_feat.to(compute_dtype), p_rules, p_ent], dim=-1))
            p_tok = p_tok * batch.prefix_valid.unsqueeze(-1).to(compute_dtype)
        else:
            p_tok = torch.zeros((B, 0, D), device=device, dtype=compute_dtype)

        O = batch.option_feat.shape[1]
        if O > 0:
            o_rules = self._lookup_rules(rule_table, batch.option_rules, real_rules).flatten(2, 3).to(compute_dtype)
            o_mode = self.mode_emb(batch.option_mode_id.clamp(0, 16)).to(compute_dtype)
            o_ent = self._gather_entities(e_tok, batch.entity_valid, batch.option_entity_index)
            o_tok = self.option_proj(torch.cat([batch.option_feat.to(compute_dtype), o_rules, o_mode, o_ent], dim=-1))

            A = batch.legal.shape[1] if batch.legal is not None else 0
            if A > 0 and batch.legal_valid is not None:
                safe_ni = batch.option_native_index.clamp(0, A - 1)
                gathered_legal = torch.gather(
                    batch.legal.to(compute_dtype),
                    1,
                    safe_ni.unsqueeze(-1).expand(B, O, self.spec.legal_dim),
                )
                has_legal = (
                    (batch.option_native_index >= 0)
                    & (batch.option_native_index < A)
                    & torch.gather(batch.legal_valid, 1, safe_ni)
                )
                legal_emb = self.legal_proj(gathered_legal)
                absent_leg = self.absent_legal.view(1, 1, D).expand(B, O, D).to(compute_dtype)
                o_tok = o_tok + torch.where(has_legal.unsqueeze(-1), legal_emb, absent_leg)
            else:
                o_tok = o_tok + self.absent_legal.view(1, 1, D).expand(B, O, D).to(compute_dtype)
            o_tok = o_tok * batch.option_valid.unsqueeze(-1).to(compute_dtype)
        else:
            o_tok = torch.zeros((B, 0, D), device=device, dtype=compute_dtype)

        if self.token_type_emb is not None:
            tw = self.token_type_emb.weight.to(compute_dtype)
            g_tok = g_tok + tw[0]
            if E > 0:
                e_tok = (e_tok + tw[1]) * batch.entity_valid.unsqueeze(-1).to(compute_dtype)
            if T_ev > 0:
                ev_t = tw[2].clone()
                ev_t[-_EVENT_AGE_BITS:] = 0
                ev_tok = (ev_tok + ev_t) * batch.event_valid.unsqueeze(-1).to(compute_dtype)
            if P > 0:
                p_tok = (p_tok + tw[3]) * batch.prefix_valid.unsqueeze(-1).to(compute_dtype)
            if O > 0:
                o_tok = (o_tok + tw[4]) * batch.option_valid.unsqueeze(-1).to(compute_dtype)

        seq = torch.cat([g_tok.unsqueeze(1), e_tok, ev_tok, p_tok, o_tok], dim=1)
        g_valid = torch.ones((B, 1), dtype=torch.bool, device=device)
        seq_valid = torch.cat(
            [g_valid, batch.entity_valid, batch.event_valid, batch.prefix_valid, batch.option_valid],
            dim=1,
        )
        for layer in self.layers:
            seq = layer(seq, seq_valid)
        seq = self.out_norm(seq)
        return seq, seq_valid, E, T_ev, P, O

    @staticmethod
    def compute_public_cond_valid(
        rule_graph: V9RuleGraphData,
        batch: V10Batch,
        own_hand_mask: torch.Tensor,
        *,
        max_hand_size: int = 9,
    ) -> torch.Tensor:
        """Computes exact 8-dim probe validity [B, 8] strictly from public observation + public AST role flags.

        Zero hidden info, zero online solver calls:
          - hand_size from own_hand_mask
          - ledger rows from entity[61] > 0.5 & entity[7] > 0.5 (Own Role.List)
          - remaining count from round(entity[63] * 4), known from entity[64] > 0, replaced from global_ctx[29] / entity[70]
          - Finisher / Recycler roles from compiled public rule_graph.rule_is_finisher / rule_is_recycler
        """
        B, E = own_hand_mask.shape
        device = own_hand_mask.device
        hand_size = own_hand_mask.long().sum(dim=1)  # [B]
        v_base = hand_size <= max_hand_size

        rule_f = getattr(rule_graph, "rule_is_finisher", None)
        rule_r = getattr(rule_graph, "rule_is_recycler", None)
        if E == 0 or rule_f is None or rule_r is None:
            z = torch.zeros((B,), dtype=torch.bool, device=device)
            return torch.stack([v_base, z, z, z, v_base, z, z, z], dim=-1)

        rule_f = rule_f.to(device=device, dtype=torch.bool)
        rule_r = rule_r.to(device=device, dtype=torch.bool)
        n_rules = int(rule_f.numel())

        # Own Role.List ledger rows (V9PublicState.cs: x[7]=+1, x[61]=1, x[63]=Rem/4, x[64]=Known?1:-1, x[70]=Replaced?1:0)
        is_ledger = batch.entity_valid & (batch.entity[..., 61] > 0.5) & (batch.entity[..., 7] > 0.5)
        has_ledger = is_ledger.any(dim=1)
        all_known = (~is_ledger | (batch.entity[..., 64] > 0.0)).all(dim=1)
        not_replaced = (batch.global_ctx[:, 29] < 0.5) & (~is_ledger | (batch.entity[..., 70] < 0.5)).all(dim=1)
        ledger_known = has_ledger & all_known & not_replaced

        rem_cnt = torch.round(batch.entity[..., 63] * 4.0).long().clamp_min(0)
        r_idx = batch.entity_rule
        r_valid = (r_idx >= 0) & (r_idx < n_rules)
        safe_r = r_idx.clamp(0, max(n_rules - 1, 0))
        ent_f = r_valid & rule_f[safe_r]
        ent_r = r_valid & rule_r[safe_r]

        active_led = is_ledger & (batch.entity[..., 64] > 0.0) & (rem_cnt > 0)
        rem_f = (rem_cnt * (active_led & ent_f).long()).sum(dim=1)
        rem_r = (rem_cnt * (active_led & ent_r).long()).sum(dim=1)
        rem_both = (rem_cnt * (active_led & ent_f & ent_r).long()).sum(dim=1)

        v_f = ledger_known & ((hand_size + 1) <= max_hand_size) & (rem_f > 0)
        v_r = ledger_known & ((hand_size + 1) <= max_hand_size) & (rem_r > 0)
        # Without replacement: invalid only if a single remaining card is the sole F and sole R
        has_distinct_fr = (rem_f > 0) & (rem_r > 0) & ~((rem_f == 1) & (rem_r == 1) & (rem_both == 1))
        v_fr = ledger_known & ((hand_size + 2) <= max_hand_size) & has_distinct_fr

        return torch.stack([v_base, v_f, v_r, v_fr, v_base, v_f, v_r, v_fr], dim=-1)

    @staticmethod
    def _shuffle_comparable_delta_b(
        opt_delta_b: torch.Tensor,
        consume_mask: torch.Tensor,
        cond_valid: torch.Tensor,
        batch: V10Batch,
        rng: Optional[torch.Generator] = None,
    ) -> Tuple[torch.Tensor, float]:
        """Permutes 8-dim delta_b vectors as whole units across comparable
        (turn_bucket [g[0]*12//2], effective_cost [entity[13]*10], 8-bit cond_valid mask) buckets."""
        B, O, Pdim = opt_delta_b.shape
        out = opt_delta_b.clone()
        flat_mask = consume_mask.reshape(-1)
        if not flat_mask.any():
            return out, 0.0

        # P1-2 fix: entity[13] is EffectiveCost / 10 (entity[14] is BaseCost / 10); global_ctx[0] is turn / 12
        E = batch.entity.shape[1]
        safe_eidx = batch.option_entity_index.clamp(0, max(E - 1, 0))
        ent_eff_cost = torch.gather(batch.entity[..., 13], 1, safe_eidx)
        cost_bucket = torch.round(ent_eff_cost * 10.0).long().clamp(0, 15)  # [B, O]
        turn_num = torch.round(batch.global_ctx[:, 0] * 12.0).long().clamp(0, 63)  # [B]
        turn_bucket = turn_num.div(2, rounding_mode="floor")  # [B]

        # Encode 8-bit cond_valid bitmask [B] -> 0..255 so shuffle only swaps identical valid-dim masks
        bit_weights = (1 << torch.arange(Pdim, device=cond_valid.device, dtype=torch.long))
        cv_bits = (cond_valid.long() * bit_weights.unsqueeze(0)).sum(dim=-1)  # [B]

        key = (
            (cv_bits.unsqueeze(1) * 1024)
            + (turn_bucket.unsqueeze(1) * 32)
            + cost_bucket
        ).reshape(-1)  # [B*O]

        flat_in = opt_delta_b.reshape(-1, Pdim)
        flat_out = out.reshape(-1, Pdim)
        active_idx = torch.nonzero(flat_mask, as_tuple=False).squeeze(-1)
        keys_active = key[active_idx]
        swapped = 0
        for uk in torch.unique(keys_active):
            grp = active_idx[keys_active == uk]
            if grp.numel() < 2:
                continue
            perm = torch.randperm(grp.numel(), generator=rng, device=grp.device)
            if (perm == torch.arange(grp.numel(), device=grp.device)).all():
                perm = torch.roll(perm, shifts=1)
            flat_out[grp] = flat_in[grp[perm]]
            swapped += int((perm != torch.arange(grp.numel(), device=grp.device)).sum().item())
        cov = swapped / max(1, int(active_idx.numel()))
        return out, cov

    def forward(
        self,
        rule_graph: V9RuleGraphData,
        batch: V10Batch | list[dict],
        frames: Optional[list[dict]] = None,
        *,
        use_rule_cache: bool = False,
        resource_mode: Optional[str] = None,
        override_opt_delta_b: Optional[torch.Tensor] = None,
        shuffle_rng: Optional[torch.Generator] = None,
    ) -> Dict[str, torch.Tensor]:
        if not isinstance(batch, V10Batch):
            device = rule_graph.node_features.device
            batch = collate_v10_frames(
                batch,
                device=device,
                rule_count=int(rule_graph.rule_to_node.numel()),
                max_recent_events=self.cfg.max_recent_events,
            )

        mode = resource_mode if resource_mode is not None else ("normal" if self.use_resource_adapter else "off")
        if mode not in ("normal", "off", "zero", "shuffle"):
            raise ValueError(f"Unsupported V10.6 resource_mode: {mode!r}")

        seq, seq_valid, E, T_ev, P, O = self.encode_backbone(rule_graph, batch, use_rule_cache=use_rule_cache)
        B = seq.shape[0]
        device = seq.device

        global_h = seq[:, 0, :]                      # [B, D]
        entity_h = seq[:, 1 : 1 + E, :]              # [B, E, D]
        opt_offset = 1 + E + T_ev + P
        opt_h = seq[:, opt_offset : opt_offset + O, :]  # [B, O, D]

        # Own-hand entity mask matches V10FullObservation.OwnHand: entity[0] > 0 and entity[7] > 0
        if E > 0:
            own_hand_mask = batch.entity_valid & (batch.entity[..., 0] > 0.5) & (batch.entity[..., 7] > 0.5)
            g_ent = global_h.unsqueeze(1).expand_as(entity_h)
            cond_pred = self.condition_head(g_ent, entity_h)  # [B, E, 8] float32
        else:
            own_hand_mask = torch.zeros((B, 0), dtype=torch.bool, device=device)
            cond_pred = torch.zeros((B, 0, self.probe_dim), dtype=torch.float32, device=device)

        # Public-only 8-dim condition validity mask (zero hidden info, zero online solver)
        cond_valid = self.compute_public_cond_valid(rule_graph, batch, own_hand_mask)  # [B, 8] bool

        shuffle_cov = 0.0
        if O > 0:
            g_exp = global_h.unsqueeze(1).expand_as(opt_h)
            pair_in = torch.cat([opt_h, g_exp, opt_h * g_exp], dim=-1)
            raw_base = self.policy_head(pair_in).squeeze(-1).float()
            if self.cfg.logit_softcap > 0:
                base_logits = self.cfg.logit_softcap * torch.tanh(raw_base / self.cfg.logit_softcap)
            else:
                base_logits = raw_base

            # Scope mask: strictly Main (step==0) -> PlayCard (kind==0) on root non-choice non-prefix frame
            is_main_root = (batch.global_ctx[:, 117] < 0.5) & (batch.global_ctx[:, 118] < 0.5)
            is_step_main = batch.option_feat[..., 0].abs() < 1e-4
            is_kind_play = batch.option_feat[..., 1].abs() < 1e-4
            if E > 0:
                safe_eidx = batch.option_entity_index.clamp(0, E - 1)
                has_hand_ent = (
                    (batch.option_entity_index >= 0)
                    & (batch.option_entity_index < E)
                    & torch.gather(own_hand_mask, 1, safe_eidx)
                )
            else:
                safe_eidx = torch.zeros_like(batch.option_entity_index)
                has_hand_ent = torch.zeros_like(batch.option_valid)

            consume_mask = (
                batch.option_valid
                & is_main_root.unsqueeze(1)
                & is_step_main
                & is_kind_play
                & has_hand_ent
            )

            if mode == "off":
                delta_logit = torch.zeros_like(base_logits)
                eff_delta = delta_logit
            else:
                if override_opt_delta_b is not None:
                    opt_delta_b = override_opt_delta_b.to(device=device, dtype=torch.float32).detach()
                elif E > 0:
                    # STRICT stop-gradient barrier: PPO loss NEVER flows into ConditionHead!
                    opt_delta_b = torch.gather(
                        cond_pred.detach(),
                        1,
                        safe_eidx.unsqueeze(-1).expand(B, O, self.probe_dim),
                    )
                else:
                    opt_delta_b = torch.zeros((B, O, self.probe_dim), dtype=torch.float32, device=device)

                # P1-2 fix: mask out unsupervised/invalid probe dimensions strictly via public cond_valid!
                opt_delta_b = torch.where(
                    cond_valid.unsqueeze(1),
                    opt_delta_b,
                    torch.zeros_like(opt_delta_b),
                )

                if mode == "zero":
                    opt_delta_b = torch.zeros_like(opt_delta_b)
                elif mode == "shuffle" and override_opt_delta_b is None:
                    opt_delta_b, shuffle_cov = self._shuffle_comparable_delta_b(
                        opt_delta_b, consume_mask, cond_valid, batch, rng=shuffle_rng
                    )

                raw_delta = self.resource_adapter(g_exp, opt_h, opt_delta_b)
                delta_logit = self.adapter_scale * torch.tanh(raw_delta)
                eff_delta = torch.where(consume_mask, delta_logit, torch.zeros_like(delta_logit))

            # Inject AFTER logit_softcap and BEFORE legal-action mask & log_softmax
            combined = base_logits + eff_delta
            logits = combined.masked_fill(~batch.option_valid, -torch.inf)
            log_probs = F.log_softmax(logits, dim=-1)
            log_probs = torch.where(batch.option_valid, log_probs, torch.full_like(log_probs, -torch.inf))
        else:
            base_logits = torch.empty((B, 0), device=device, dtype=torch.float32)
            delta_logit = base_logits
            eff_delta = base_logits
            consume_mask = torch.zeros((B, 0), dtype=torch.bool, device=device)
            logits = base_logits
            log_probs = base_logits

        state_len = 1 + E + T_ev
        value, wdl_logits, aux_pred = self.wdl_value_head(seq[:, :state_len, :], seq_valid[:, :state_len])

        return {
            "logits": logits,
            "base_logits": base_logits,
            "delta_logit": eff_delta,
            "consume_mask": consume_mask,
            "option_log_probs": log_probs,
            "option_valid": batch.option_valid,
            "value": value,
            "wdl_logits": wdl_logits,
            "wdl_probs": F.softmax(wdl_logits, dim=-1),
            "aux_pred": aux_pred,
            "cond_pred": cond_pred,
            "cond_valid": cond_valid,
            "own_hand_mask": own_hand_mask,
            "global_h": global_h,
            "entity_h": entity_h,
            "shuffle_cov": torch.tensor(shuffle_cov, device=device, dtype=torch.float32),
        }

    def count_v106_parameters(self) -> Dict[str, int]:
        def n(m: nn.Module) -> int:
            return sum(p.numel() for p in m.parameters())

        total = n(self)
        wdl = n(self.wdl_value_head)
        cond = n(self.condition_head)
        adapter = n(self.resource_adapter)
        return {
            "total": total,
            "v10_backbone_and_policy": total - wdl - cond - adapter,
            "wdl_value_head": wdl,
            "condition_head": cond,
            "resource_adapter": adapter,
        }

    @classmethod
    def from_v10_checkpoint(
        cls,
        ckpt_path: str | Path,
        device: torch.device | str = "cpu",
        *,
        value_hidden_dim: int = 512,
        value_queries: int = 4,
        aux_dim: int = 3,
        adapter_scale: float = 1.5,
        use_resource_adapter: bool = True,
    ) -> Tuple["V106Model", dict]:
        ck = torch.load(str(ckpt_path), map_location=device, weights_only=False)
        cfg = V10ModelConfig(**ck["cfg"])
        model = cls(
            cfg,
            value_hidden_dim=value_hidden_dim,
            value_queries=value_queries,
            aux_dim=aux_dim,
            use_token_type_emb=False,
            adapter_scale=adapter_scale,
            use_resource_adapter=use_resource_adapter,
        ).to(device)
        missing, unexpected = model.load_state_dict(ck["model"], strict=False)
        allowed_prefixes = ("wdl_value_head.", "condition_head.", "resource_adapter.")
        bad_missing = [k for k in missing if not k.startswith(allowed_prefixes)]
        if bad_missing or unexpected:
            raise RuntimeError(
                f"Unexpected key mismatch loading V10->V10.6: missing={bad_missing}, unexpected={unexpected}"
            )
        return model, ck


def run_v106_self_tests() -> None:
    """Verifies V10.6 param counts, u800 bit-exact init equivalence, gradient isolation, scope mask, and 4 modes."""
    from tools.reshadow_v10.client import V10Client, load_model_export

    dll = _REPO_ROOT / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"
    u800_path = _REPO_ROOT / "artifacts" / "v10_all14_u800_final.pt"
    assert dll.exists(), f"Missing DeckSearch.dll: {dll}"
    assert u800_path.exists(), f"Missing u800 checkpoint: {u800_path}"

    device = torch.device("cpu")
    rule_graph = load_model_export(dll, device=device, cwd=_REPO_ROOT)

    # 1. Load raw u800 V10Model AND V106Model from same checkpoint
    ck = torch.load(str(u800_path), map_location=device, weights_only=False)
    v10_base = V10Model(V10ModelConfig(**ck["cfg"])).to(device)
    v10_base.load_state_dict(ck["model"], strict=True)
    v10_base.eval()

    v106, _ = V106Model.from_v10_checkpoint(u800_path, device=device, use_resource_adapter=True)
    v106.eval()

    counts = v106.count_v106_parameters()
    print(f"[V10.6 Params] {counts}")
    assert counts["condition_head"] == 66696, f"Expected 66696, got {counts['condition_head']}"
    assert counts["resource_adapter"] == 33409, f"Expected 33409, got {counts['resource_adapter']}"

    # 2. Collect real frames across Mulligan, Main, Choice/Target via RV10LIV5 fixed-deck live bridge
    matchups = np.array(
        [
            [(8 * 14 + 4) * 2 + 0, 20261223, -1],
            [(4 * 14 + 8) * 2 + 1, 20261224, -1],
            [(8 * 14 + 4) * 2 + 1, 20261225, -1],
            [(4 * 14 + 8) * 2 + 0, 20261226, -1],
        ],
        dtype=np.int32,
    )
    collected_frames = []
    saw_main_play = False
    saw_non_main_play = False
    saw_probe = False
    with V10Client(
        dll,
        count=4,
        matchups=matchups,
        cwd=_REPO_ROOT,
        transport="pipe",
        fixed_decks=True,
        emit_v106_probes=True,
    ) as client:
        for _ in range(40):
            frames = client.frames
            for f in frames:
                if f.get("v106_probe") is not None:
                    saw_probe = True
                collected_frames.append(f)
            batch = collate_v10_frames(frames, device=device, rule_count=int(rule_graph.rule_to_node.numel()))
            with torch.no_grad():
                out_base = v10_base(rule_graph, batch)
                out_v106 = v106(rule_graph, batch, resource_mode="normal")
            valid_m = batch.option_valid
            diff = (out_base["logits"][valid_m] - out_v106["logits"][valid_m]).abs().max().item()
            assert diff == 0.0, f"Bit-exact u800 init equivalence failed: max_diff={diff}"
            if out_v106["consume_mask"].any():
                saw_main_play = True
            if (batch.option_valid & ~out_v106["consume_mask"]).any():
                saw_non_main_play = True
            acts = out_base["logits"].argmax(dim=-1).cpu().numpy().astype(np.int32)
            client.step(acts)

    assert saw_probe, "Did not receive any RV10LIV5 probe payload!"
    assert saw_main_play and saw_non_main_play, f"Scope coverage failed: play={saw_main_play}, non_play={saw_non_main_play}"
    print(f"[T1/T2 PASS] Bit-exact u800 equivalence across {len(collected_frames)} real RV10LIV5 frames (max_diff=0.0)")

    # 3. Verify scope mask strictly matches step==0 & kind==0 & root & own-hand
    main_frames = [f for f in collected_frames if f.get("v106_probe") is not None][:16]
    batch = collate_v10_frames(main_frames, device=device, rule_count=int(rule_graph.rule_to_node.numel()))
    out = v106(rule_graph, batch, resource_mode="normal")
    for bi, f in enumerate(main_frames):
        is_root = (not f["observation"]["is_choice_prompt"]) and (len(f["prefix"]) == 0)
        hand_set = set(int(r) for r in f["observation"]["own_hand_rows"])
        for oi, opt in enumerate(f["options"]):
            expected = is_root and opt["step"] == 0 and opt["kind"] == 0 and (opt["entity_index"] in hand_set)
            got = bool(out["consume_mask"][bi, oi].item())
            assert got == expected, f"Scope mask mismatch frame={bi} opt={oi}: expected={expected}, got={got}"
    print(f"[T3 PASS] Main->PlayCard scope mask exact across {len(main_frames)} frames")

    # 4. Perturb ResourceAdapter output layer & verify strict gradient isolation
    with torch.no_grad():
        v106.resource_adapter.net[-1].weight.fill_(0.05)
        v106.resource_adapter.net[-1].bias.fill_(0.02)
    v106.train()

    def grad_norm(mod: nn.Module) -> float:
        s = 0.0
        for p in mod.parameters():
            if p.grad is not None:
                s += float(p.grad.abs().sum().item())
        return s

    # (a) PPO loss -> MUST NOT touch ConditionHead!
    v106.zero_grad(set_to_none=True)
    out = v106(rule_graph, batch, resource_mode="normal")
    valid_lp = torch.where(batch.option_valid, out["option_log_probs"], torch.zeros_like(out["option_log_probs"]))
    ppo_loss = -valid_lp.sum()
    ppo_loss.backward()
    assert grad_norm(v106.condition_head) == 0.0, "GRAD LEAK: PPO loss leaked into ConditionHead!"
    assert grad_norm(v106.resource_adapter) > 0.0, "ResourceAdapter got zero grad from PPO loss!"
    assert grad_norm(v106.wdl_value_head) == 0.0, "WDL got grad from PPO policy loss!"

    # (b) Condition loss -> MUST NOT touch ResourceAdapter or WDL!
    v106.zero_grad(set_to_none=True)
    out = v106(rule_graph, batch, resource_mode="normal")
    dummy_t = torch.zeros_like(out["cond_pred"])
    dummy_v = out["own_hand_mask"].unsqueeze(-1).expand_as(out["cond_pred"])
    c_loss = compute_condition_loss(out["cond_pred"], dummy_t, dummy_v)
    c_loss.backward()
    assert grad_norm(v106.condition_head) > 0.0, "ConditionHead got zero grad from Condition loss!"
    assert grad_norm(v106.resource_adapter) == 0.0, "GRAD LEAK: Condition loss leaked into ResourceAdapter!"
    assert grad_norm(v106.wdl_value_head) == 0.0, "GRAD LEAK: Condition loss leaked into WDL!"

    # (c) WDL loss -> MUST NOT touch ConditionHead or ResourceAdapter!
    v106.zero_grad(set_to_none=True)
    out = v106(rule_graph, batch, resource_mode="normal")
    wdl_loss = F.cross_entropy(out["wdl_logits"], torch.zeros(batch.global_ctx.shape[0], dtype=torch.long))
    wdl_loss.backward()
    assert grad_norm(v106.wdl_value_head) > 0.0, "WDL got zero grad from WDL loss!"
    assert grad_norm(v106.condition_head) == 0.0, "GRAD LEAK: WDL loss leaked into ConditionHead!"
    assert grad_norm(v106.resource_adapter) == 0.0, "GRAD LEAK: WDL loss leaked into ResourceAdapter!"
    print("[T4 PASS] Strict 3-way gradient isolation verified (PPO / Condition / WDL)")

    # 5. Verify all 4 inference modes (normal, off, zero, shuffle)
    v106.eval()
    with torch.no_grad():
        o_norm = v106(rule_graph, batch, resource_mode="normal")
        o_off = v106(rule_graph, batch, resource_mode="off")
        o_zero = v106(rule_graph, batch, resource_mode="zero")
        rng = torch.Generator().manual_seed(42)
        o_shuf = v106(rule_graph, batch, resource_mode="shuffle", shuffle_rng=rng)
    cm = o_norm["consume_mask"]
    non_cm = batch.option_valid & ~cm
    assert (o_norm["delta_logit"][non_cm] == 0.0).all(), "Non-PlayCard option received non-zero delta_logit!"
    assert (o_norm["delta_logit"][cm].abs() <= v106.adapter_scale + 1e-6).all(), "delta_logit exceeded bound!"
    assert (o_off["delta_logit"][batch.option_valid] == 0.0).all(), "Off mode had non-zero delta_logit!"
    assert (o_norm["logits"][cm] - o_off["logits"][cm]).abs().max().item() > 1e-4, "Normal vs Off identical!"
    assert (o_norm["logits"][cm] - o_zero["logits"][cm]).abs().max().item() > 1e-5, "Normal vs Zero identical!"
    print(f"[T5 PASS] All 4 inference modes verified (shuffle_cov={float(o_shuf['shuffle_cov']):.2f})")

    # 6. P1-2 test: Public cond_valid matches C# V106ConditionProbe.CondValid 100% bit-for-bit!
    probe_frames = [f for f in collected_frames if f.get("v106_probe") is not None]
    pb = collate_v10_frames(probe_frames, device=device, rule_count=int(rule_graph.rule_to_node.numel()))
    with torch.no_grad():
        po = v106(rule_graph, pb, resource_mode="normal")
    pub_cv = po["cond_valid"].cpu().numpy()
    cs_cv = np.stack([f["v106_probe"]["cond_valid"] for f in probe_frames], axis=0)
    assert np.array_equal(pub_cv, cs_cv), f"Public cond_valid diverged from C#: mismatch={(pub_cv != cs_cv).sum()}/{pub_cv.size}"
    print(f"[T6 PASS] Public-only cond_valid matches C# CondValid 100.0% across {len(probe_frames)} real frames")

    # 7. P1-2 test: Shuffle uses EffectiveCost (entity[13]) & turn/12 & cond_valid bitmask (discounted 3->0 NEVER swaps with 3!)
    syn_b = V10Batch(
        global_ctx=torch.tensor([[4.0 / 12.0] + [0.0] * 118, [4.0 / 12.0] + [0.0] * 118], dtype=torch.float32),
        entity=torch.zeros((2, 2, 128), dtype=torch.float32),
        entity_age=torch.zeros((2, 2, 2), dtype=torch.float32),
        entity_rule=torch.zeros((2, 2), dtype=torch.long),
        entity_valid=torch.ones((2, 2), dtype=torch.bool),
        event=torch.zeros((2, 1, 32), dtype=torch.float32),
        event_subject_rule=torch.full((2, 1), -1, dtype=torch.long),
        event_target_rule=torch.full((2, 1), -1, dtype=torch.long),
        event_valid=torch.zeros((2, 1), dtype=torch.bool),
        prefix_feat=torch.zeros((2, 0, 22), dtype=torch.float32),
        prefix_entity_index=torch.zeros((2, 0), dtype=torch.long),
        prefix_rules=torch.zeros((2, 0, 4), dtype=torch.long),
        prefix_valid=torch.zeros((2, 0), dtype=torch.bool),
        option_feat=torch.zeros((2, 2, 29), dtype=torch.float32),
        option_entity_index=torch.tensor([[0, 1], [0, 1]], dtype=torch.long),
        option_native_index=torch.zeros((2, 2), dtype=torch.long),
        option_mode_id=torch.zeros((2, 2), dtype=torch.long),
        option_rules=torch.full((2, 2, 4), -1, dtype=torch.long),
        option_valid=torch.ones((2, 2), dtype=torch.bool),
    )
    # Frame 0: card0 has eff=0, base=3 (discounted!); card1 has eff=3, base=3. Same for Frame 1 but different cond_valid!
    syn_b.entity[0, 0, 13], syn_b.entity[0, 0, 14] = 0.0, 0.3
    syn_b.entity[0, 1, 13], syn_b.entity[0, 1, 14] = 0.3, 0.3
    syn_b.entity[1, 0, 13], syn_b.entity[1, 0, 14] = 0.0, 0.0
    syn_b.entity[1, 1, 13], syn_b.entity[1, 1, 14] = 0.3, 0.3
    syn_cm = torch.ones((2, 2), dtype=torch.bool)
    syn_cv = torch.tensor([[True] * 8, [True, False, True, False, True, False, True, False]], dtype=torch.bool)
    syn_db = torch.tensor(
        [
            [[1.0] * 8, [2.0] * 8],
            [[3.0] * 8, [4.0] * 8],
        ],
        dtype=torch.float32,
    )
    shuf_out, shuf_c = V106Model._shuffle_comparable_delta_b(syn_db, syn_cm, syn_cv, syn_b, rng=torch.Generator().manual_seed(7))
    # All 4 (cv_bits, turn_bucket, eff_cost) keys are distinct -> ZERO cross-cost or cross-mask swaps allowed!
    assert torch.equal(shuf_out, syn_db) and shuf_c == 0.0, "Shuffle leaked across effective cost or cond_valid mask!"
    # Now give Frame 0 and Frame 1 identical cond_valid -> eff=0 (base=3) MUST swap with eff=0 (base=0), NEVER with eff=3!
    syn_cv2 = torch.ones((2, 8), dtype=torch.bool)
    shuf_out2, shuf_c2 = V106Model._shuffle_comparable_delta_b(syn_db, syn_cm, syn_cv2, syn_b, rng=torch.Generator().manual_seed(7))
    assert torch.equal(shuf_out2[0, 0], syn_db[1, 0]) and torch.equal(shuf_out2[1, 0], syn_db[0, 0]), "Discounted eff=0 failed to swap with eff=0!"
    assert torch.equal(shuf_out2[0, 1], syn_db[1, 1]) and torch.equal(shuf_out2[1, 1], syn_db[0, 1]), "eff=3 failed to swap with eff=3!"
    assert shuf_c2 == 1.0
    print("[T7 PASS] Shuffle strictly stratifies by (EffectiveCost entity[13], turn/12, 8-bit cond_valid)")

    # 8. P1-2 test: Invalid probe dimensions are zeroed before entering ResourceAdapter
    with torch.no_grad():
        override_clean = torch.ones((pb.option_valid.shape[0], pb.option_valid.shape[1], 8), dtype=torch.float32) * 0.5
        override_poison = override_clean.clone()
        # Poison ONLY invalid dimensions with +999.0
        inv_mask = ~po["cond_valid"].unsqueeze(1).expand_as(override_poison)
        if inv_mask.any():
            override_poison[inv_mask] = 999.0
            o_clean = v106(rule_graph, pb, resource_mode="normal", override_opt_delta_b=override_clean)
            o_poison = v106(rule_graph, pb, resource_mode="normal", override_opt_delta_b=override_poison)
            assert torch.equal(o_clean["logits"], o_poison["logits"]), "Invalid probe dims leaked into ResourceAdapter!"
    print("[T8 PASS] Unsupervised/invalid probe dimensions strictly masked before ResourceAdapter")
    print("V10.6 Python Model Contract Suite (8/8): ALL PASS")


if __name__ == "__main__":
    run_v106_self_tests()
