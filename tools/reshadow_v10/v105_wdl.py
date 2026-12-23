"""Reshadow V10.5: Upgraded V10 Transformer Architecture (12M sweet-spot + Token Type Emb
+ Attention-Pooled SwiGLU WDL Value Head + 3 Hindsight Auxiliary Heads).

Directly extends V10Model and V10Batch with ZERO wire-protocol breakage:
  1. Backbone sweet-spot config: d_model=384, n_layers=6, n_heads=8, ff_dim=1024,
     rule_dim=96, rule_layers=3 (~12.4M params; <4GB VRAM in BF16 on RTX 5060 Ti).
  2. Token Type Embedding (5 types: Global / Entity / Event / Prefix / Option).
  3. WDLAttentionValueHead: 4-query attention pooling over [Global, Entities, Events]
     -> 2-layer SwiGLU MLP -> 3-class WDL logits [loss, draw, win],
     strictly bounded scalar value v = P(win) - P(loss) in [-1, +1].
  4. 3 training-only dense hindsight auxiliary heads (zero inference leakage):
       - aux[0]: normalized remaining turns to terminal outcome (rem_turns / 12)
       - aux[1]: opponent's next-turn face damage taken (dmg / 20) ["Lethal Threat Radar"]
       - aux[2]: actor's max future single-turn face burst (burst / 20) ["Combo Potential Radar"]
"""
from __future__ import annotations

from typing import Dict, Optional

import torch
from torch import nn
import torch.nn.functional as F

from tools.reshadow_v9.model import RMSNorm
from tools.reshadow_v9.schema import V9FeatureSpec, V9RuleGraphData

from .client import V10Batch, collate_v10_frames
from .model import V10Model, V10ModelConfig

V105_CHECKPOINT_FORMAT = "reshadow-v10.5-exit/2"

# Exact 31-bit binary event recency lanes (self-contained so legacy cloud model.py stays untouched for u800 eval).
_EVENT_AGE_BITS = 31


def _event_recency(valid: torch.Tensor, dtype: torch.dtype):
    age = (valid.long().sum(-1, keepdim=True) - 1 - torch.arange(valid.shape[1], device=valid.device)).clamp_min(0)
    bits = torch.arange(_EVENT_AGE_BITS, device=valid.device)
    code = (((age[..., None] >> bits) & 1) * 2 - 1).to(dtype)
    return age, code


def make_v105_large_config() -> V10ModelConfig:
    """12M-parameter 6-layer sweet-spot V10.5 configuration."""
    return V10ModelConfig(
        d_model=384,
        n_heads=8,
        n_layers=6,
        ff_dim=1024,
        rule_dim=96,
        rule_heads=4,
        rule_layers=3,
        dropout=0.0,
        max_recent_events=32,
        logit_softcap=15.0,
    )


class WDLAttentionValueHead(nn.Module):
    """Multi-query attention pooling over full game state + SwiGLU MLP -> WDL + 3 Aux."""

    def __init__(self, dim: int, hidden_dim: int = 768, n_queries: int = 4, aux_dim: int = 3):
        super().__init__()
        self.dim = dim
        self.n_queries = n_queries
        self.aux_dim = aux_dim
        self.queries = nn.Parameter(torch.randn(1, n_queries, dim) * 0.02)
        self.k_proj = nn.Linear(dim, dim, bias=False)
        self.v_proj = nn.Linear(dim, dim, bias=False)
        self.q_norm = RMSNorm(dim)
        self.k_norm = RMSNorm(dim)
        self.pool_proj = nn.Linear(dim * (n_queries + 1), dim)
        self.norm1 = RMSNorm(dim)
        self.w_gate = nn.Linear(dim, hidden_dim, bias=False)
        self.w_up = nn.Linear(dim, hidden_dim, bias=False)
        self.w_down = nn.Linear(hidden_dim, dim, bias=False)
        self.norm2 = RMSNorm(dim)
        self.wdl_out = nn.Linear(dim, 3)       # [loss, draw, win]
        self.aux_out = nn.Linear(dim, aux_dim) # [rem_turns, opp_next_dmg, own_future_burst]

    def forward(self, seq: torch.Tensor, seq_valid: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        B, N, D = seq.shape
        q = self.q_norm(self.queries.expand(B, -1, -1))
        k = self.k_norm(self.k_proj(seq))
        v = self.v_proj(seq)

        scores = torch.matmul(q, k.transpose(-2, -1)) * (D ** -0.5)
        scores = scores.masked_fill(~seq_valid[:, None, :], -1e9)
        attn = F.softmax(scores.float(), dim=-1).to(v.dtype)
        pooled = torch.matmul(attn, v).reshape(B, self.n_queries * D)

        global_h = seq[:, 0, :]
        h = self.pool_proj(torch.cat([global_h, pooled], dim=-1))
        h_n = self.norm1(h)
        h = h + self.w_down(F.silu(self.w_gate(h_n)) * self.w_up(h_n))
        h = self.norm2(h)

        wdl_logits = self.wdl_out(h).float()
        wdl_probs = F.softmax(wdl_logits, dim=-1)
        value = wdl_probs[:, 2] - wdl_probs[:, 0]  # strictly bounded in [-1, +1]
        aux = self.aux_out(h).float()
        return value, wdl_logits, aux


class V105Model(V10Model):
    """Upgraded V10Model with Token Type Embeddings + Attention-Pooled WDL + 3 Aux Heads."""

    def __init__(
        self,
        cfg: Optional[V10ModelConfig] = None,
        spec: Optional[V9FeatureSpec] = None,
        *,
        value_hidden_dim: int = 768,
        value_queries: int = 4,
        aux_dim: int = 3,
        use_token_type_emb: bool = True,
    ):
        super().__init__(cfg=cfg or make_v105_large_config(), spec=spec)
        self.value_hidden_dim = int(value_hidden_dim)
        self.value_queries = int(value_queries)
        self.aux_dim = int(aux_dim)
        self.use_token_type_emb = bool(use_token_type_emb)
        if self.use_token_type_emb:
            self.token_type_emb = nn.Embedding(5, self.cfg.d_model)
            nn.init.normal_(self.token_type_emb.weight, std=0.02)
        else:
            self.token_type_emb = None
        self.wdl_value_head = WDLAttentionValueHead(
            self.cfg.d_model,
            hidden_dim=self.value_hidden_dim,
            n_queries=self.value_queries,
            aux_dim=self.aux_dim,
        )

    def forward(
        self,
        rule_graph: V9RuleGraphData,
        batch: V10Batch | list[dict],
        frames: Optional[list[dict]] = None,
        *,
        use_rule_cache: bool = False,
    ) -> Dict[str, torch.Tensor]:
        if not isinstance(batch, V10Batch):
            device = rule_graph.node_features.device
            batch = collate_v10_frames(
                batch,
                device=device,
                rule_count=int(rule_graph.rule_to_node.numel()),
                max_recent_events=self.cfg.max_recent_events,
            )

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
                # Preserve exact tail recency lanes in the last _EVENT_AGE_BITS dimensions!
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

        global_h = seq[:, 0, :]
        opt_offset = 1 + E + T_ev + P
        opt_h = seq[:, opt_offset : opt_offset + O, :]

        if O > 0:
            g_exp = global_h.unsqueeze(1).expand_as(opt_h)
            pair_in = torch.cat([opt_h, g_exp, opt_h * g_exp], dim=-1)
            raw_logits = self.policy_head(pair_in).squeeze(-1).float()
            if self.cfg.logit_softcap > 0:
                raw_logits = self.cfg.logit_softcap * torch.tanh(raw_logits / self.cfg.logit_softcap)
            logits = raw_logits.masked_fill(~batch.option_valid, -torch.inf)
            log_probs = F.log_softmax(logits, dim=-1)
            log_probs = torch.where(batch.option_valid, log_probs, torch.full_like(log_probs, -torch.inf))
        else:
            logits = torch.empty((B, 0), device=device, dtype=torch.float32)
            log_probs = logits

        state_len = 1 + E + T_ev
        value, wdl_logits, aux_pred = self.wdl_value_head(seq[:, :state_len, :], seq_valid[:, :state_len])

        return {
            "logits": logits,
            "option_log_probs": log_probs,
            "option_valid": batch.option_valid,
            "value": value,
            "wdl_logits": wdl_logits,
            "wdl_probs": F.softmax(wdl_logits, dim=-1),
            "aux_pred": aux_pred,
        }

    @classmethod
    def from_v10_checkpoint(
        cls,
        ckpt_path: str,
        device: torch.device | str = "cpu",
        *,
        value_hidden_dim: int = 512,
        value_queries: int = 4,
        aux_dim: int = 3,
    ) -> tuple["V105Model", dict]:
        ck = torch.load(ckpt_path, map_location=device, weights_only=False)
        cfg = V10ModelConfig(**ck["cfg"])
        model = cls(
            cfg,
            value_hidden_dim=value_hidden_dim,
            value_queries=value_queries,
            aux_dim=aux_dim,
            use_token_type_emb=False,
        ).to(device)
        missing, unexpected = model.load_state_dict(ck["model"], strict=False)
        bad_missing = [k for k in missing if not k.startswith("wdl_value_head.")]
        if bad_missing or unexpected:
            raise RuntimeError(f"Unexpected key mismatch loading V10->V10.5: missing={bad_missing}, unexpected={unexpected}")
        return model, ck


def load_v10_or_v105(ckpt_path: str, device: torch.device | str = "cpu") -> tuple[V10Model, dict]:
    """Auto-detects V10 vs V10.5 checkpoint cleanly for play_server.py, eval, and resume."""
    ck = torch.load(ckpt_path, map_location=device, weights_only=False)
    fmt = ck.get("format", "")
    is_v105 = fmt.startswith("reshadow-v10.5") or any(k.startswith("wdl_value_head.") for k in ck["model"].keys())
    if is_v105:
        v_cfg = ck.get("v105_cfg", {})
        model = V105Model(
            V10ModelConfig(**ck["cfg"]),
            value_hidden_dim=int(v_cfg.get("value_hidden_dim", 768)),
            value_queries=int(v_cfg.get("value_queries", 4)),
            aux_dim=int(v_cfg.get("aux_dim", 3)),
            use_token_type_emb=bool(v_cfg.get("use_token_type_emb", any(k.startswith("token_type_emb.") for k in ck["model"].keys()))),
        ).to(device)
        model.load_state_dict(ck["model"])
        return model, ck
    model = V10Model(V10ModelConfig(**ck["cfg"])).to(device)
    model.load_state_dict(ck["model"])
    return model, ck
