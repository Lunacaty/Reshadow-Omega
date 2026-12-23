"""Standalone lightweight V10 transformer policy/value network for incremental AR."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import torch
from torch import nn
import torch.nn.functional as F

from tools.reshadow_v9.model import RMSNorm, RuleEncoder, V9ModelConfig
from tools.reshadow_v9.rule_tree import RuleInterpreter
from tools.reshadow_v9.schema import V9FeatureSpec, V9RuleGraphData

from .client import V10Batch, collate_v10_frames

V10_CHECKPOINT_FORMAT = "reshadow-v10-ppo/3"


# Wire event counts are signed 32-bit. The fixed lanes retain all 31 age
# bits exactly even in BF16, without a table limit or periodic wraparound.
_EVENT_AGE_BITS = 31


def _event_recency(valid, dtype):
    age = (valid.long().sum(-1, keepdim=True) - 1
           - torch.arange(valid.shape[1], device=valid.device)).clamp_min(0)
    bits = torch.arange(_EVENT_AGE_BITS, device=valid.device)
    code = (((age[..., None] >> bits) & 1) * 2 - 1).to(dtype)
    return age, code


@dataclass
class V10ModelConfig:
    d_model: int = 256
    n_heads: int = 8
    n_layers: int = 3
    ff_dim: int = 512
    rule_dim: int = 64
    rule_heads: int = 4
    rule_layers: int = 2
    dropout: float = 0.0
    max_recent_events: int = 32
    logit_softcap: float = 15.0


class V10TransformerBlock(nn.Module):
    """Pre-RMSNorm Multi-Head Self-Attention with QK-Norm and SwiGLU FFN."""

    def __init__(self, dim: int, n_heads: int, ff_dim: int, dropout: float = 0.0):
        super().__init__()
        if dim % n_heads != 0:
            raise ValueError(f"d_model ({dim}) must be divisible by n_heads ({n_heads})")
        self.dim = dim
        self.n_heads = n_heads
        self.head_dim = dim // n_heads

        self.norm1 = RMSNorm(dim)
        self.qkv = nn.Linear(dim, dim * 3, bias=False)
        self.q_norm = RMSNorm(self.head_dim)
        self.k_norm = RMSNorm(self.head_dim)
        self.out_proj = nn.Linear(dim, dim, bias=False)
        self.drop = nn.Dropout(dropout)

        self.norm2 = RMSNorm(dim)
        self.w_gate = nn.Linear(dim, ff_dim, bias=False)
        self.w_up = nn.Linear(dim, ff_dim, bias=False)
        self.w_down = nn.Linear(ff_dim, dim, bias=False)

    def forward(self, x: torch.Tensor, key_valid_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        B, N, D = x.shape
        h = self.norm1(x)
        qkv = self.qkv(h).view(B, N, 3, self.n_heads, self.head_dim)
        q = self.q_norm(qkv[:, :, 0]).transpose(1, 2)
        k = self.k_norm(qkv[:, :, 1]).transpose(1, 2)
        v = qkv[:, :, 2].transpose(1, 2)

        attn_mask = key_valid_mask[:, None, None, :] if key_valid_mask is not None else None
        out = F.scaled_dot_product_attention(
            q,
            k,
            v,
            attn_mask=attn_mask,
            dropout_p=self.drop.p if self.training else 0.0,
        )
        out = out.transpose(1, 2).contiguous().view(B, N, D)
        x = x + self.drop(self.out_proj(out))

        h2 = self.norm2(x)
        ff_out = self.w_down(F.silu(self.w_gate(h2)) * self.w_up(h2))
        return x + self.drop(ff_out)


class V10Model(nn.Module):
    """Independent V10 transformer operating directly on incremental AR options and prefixes."""

    def __init__(self, cfg: Optional[V10ModelConfig] = None, spec: Optional[V9FeatureSpec] = None):
        super().__init__()
        self.cfg = cfg or V10ModelConfig()
        self.spec = spec or V9FeatureSpec()
        D = self.cfg.d_model
        Rd = self.cfg.rule_dim

        rule_cfg = V9ModelConfig(
            rule_dim=Rd,
            rule_heads=self.cfg.rule_heads,
            rule_layers=self.cfg.rule_layers,
            state_dim=D,
            dropout=self.cfg.dropout,
            rule_format="tree-v1",
        )
        self.rule_encoder = RuleEncoder(rule_cfg, self.spec)
        self.interpreter = RuleInterpreter(Rd, D)
        self.absent_rule = nn.Parameter(torch.zeros(Rd))
        self.absent_entity = nn.Parameter(torch.zeros(D))

        # Global token: global_vec[98] + opponent_prior[15] + AR prompt context[6] = 119
        global_in_dim = self.spec.global_dim + 15 + 6
        self.global_proj = nn.Sequential(
            nn.Linear(global_in_dim, D),
            RMSNorm(D),
            nn.SiLU(),
        )

        # Entity tokens: entity[128] + own_hand_age[2] + entity_rule[Rd]
        entity_in_dim = self.spec.entity_dim + 2 + Rd
        self.entity_proj = nn.Sequential(
            nn.Linear(entity_in_dim, D),
            RMSNorm(D),
            nn.SiLU(),
        )

        # Full chronological event tokens: event[32] + subj_rule[Rd] + targ_rule[Rd] + tail recency emb
        event_in_dim = self.spec.event_dim + 2 * Rd
        self.event_proj = nn.Sequential(
            nn.Linear(event_in_dim, D),
            RMSNorm(D),
            nn.SiLU(),
        )
        self.event_recency_emb = nn.Embedding(self.cfg.max_recent_events, D)

        # AR Prefix tokens: prefix_scalars[22] + 4 * rule_emb[Rd] + gathered_entity[D]
        prefix_in_dim = 22 + 4 * Rd + D
        self.prefix_proj = nn.Sequential(
            nn.Linear(prefix_in_dim, D),
            RMSNorm(D),
            nn.SiLU(),
        )

        # AR Option tokens: option_scalars[29] + 4 * rule_emb[Rd] + mode_emb[Rd] + gathered_entity[D] + optional legal_feat[D]
        self.mode_emb = nn.Embedding(17, Rd, padding_idx=0)
        option_in_dim = 29 + 5 * Rd + D
        self.option_proj = nn.Sequential(
            nn.Linear(option_in_dim, D),
            RMSNorm(D),
            nn.SiLU(),
        )
        self.legal_proj = nn.Linear(self.spec.legal_dim, D, bias=False)
        self.absent_legal = nn.Parameter(torch.zeros(D))

        self.layers = nn.ModuleList(
            [
                V10TransformerBlock(D, self.cfg.n_heads, self.cfg.ff_dim, self.cfg.dropout)
                for _ in range(self.cfg.n_layers)
            ]
        )
        self.out_norm = RMSNorm(D)

        # Direct pointer policy head over AR options + unbounded linear scalar value head
        self.policy_head = nn.Sequential(
            nn.Linear(D * 3, D),
            RMSNorm(D),
            nn.SiLU(),
            nn.Linear(D, 1),
        )
        self.value_head = nn.Linear(D, 1)

        self._cached_digest: Optional[str] = None
        self._cached_rule_emb: Optional[torch.Tensor] = None
        self._cached_tree = None

    def invalidate_rule_cache(self) -> None:
        self._cached_digest = None
        self._cached_rule_emb = None
        self._cached_tree = None

    def load_state_dict(self, *args, **kwargs):
        self.invalidate_rule_cache()
        return super().load_state_dict(*args, **kwargs)

    def train(self, mode: bool = True) -> "V10Model":
        if mode:
            self.invalidate_rule_cache()
        return super().train(mode)

    def _compile_rules(self, rule_graph: V9RuleGraphData, use_cache: bool = False) -> torch.Tensor:
        reusable = use_cache and not self.training and not torch.is_grad_enabled()
        if (
            reusable
            and self._cached_digest == rule_graph.rules_digest
            and self._cached_rule_emb is not None
            and self._cached_tree is rule_graph.program
        ):
            return self._cached_rule_emb

        with torch.amp.autocast("cuda", enabled=False):
            emb = self.rule_encoder(rule_graph).float()
            if rule_graph.program is not None:
                emb, _ = self.interpreter.compile(rule_graph.program, emb)
                emb = emb.float()

        if reusable:
            self._cached_digest = rule_graph.rules_digest
            self._cached_rule_emb = emb
            self._cached_tree = rule_graph.program
        return emb

    @staticmethod
    def _lookup_rules(rule_table: torch.Tensor, idx: torch.Tensor, real_count: int) -> torch.Tensor:
        if real_count <= 0:
            return rule_table[0].expand(*idx.shape, -1)
        safe = torch.where((idx >= 0) & (idx < real_count), idx, real_count)
        return rule_table[safe]

    def _gather_entities(self, entity_tok: torch.Tensor, entity_valid: torch.Tensor, idx: torch.Tensor) -> torch.Tensor:
        B, K = idx.shape
        E, D = entity_tok.shape[1], entity_tok.shape[2]
        absent = self.absent_entity.view(1, 1, D).expand(B, K, D).to(entity_tok.dtype)
        if E == 0 or K == 0:
            return absent
        safe = idx.clamp(0, E - 1)
        gathered = torch.gather(entity_tok, 1, safe.unsqueeze(-1).expand(B, K, D))
        valid = (idx >= 0) & (idx < E) & torch.gather(entity_valid, 1, safe)
        return torch.where(valid.unsqueeze(-1), gathered, absent)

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

        # 1. Compile rule embeddings once per batch and build O(1) lookup table with absent sentinel
        rule_emb = self._compile_rules(rule_graph, use_cache=use_rule_cache)
        real_rules = int(rule_emb.shape[0])
        rule_table = torch.cat([rule_emb, self.absent_rule.unsqueeze(0).to(rule_emb.dtype)], dim=0)

        # 2. Global token
        g_tok = self.global_proj(batch.global_ctx)
        compute_dtype = g_tok.dtype

        # 3. Entity tokens (including slot 95 leader redirect, live evidence, hand age, compiled rule)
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

        # 4. Full chronological event tokens with exact tail-relative age
        T_ev = batch.event.shape[1]
        if T_ev > 0:
            ev_s_rule = self._lookup_rules(rule_table, batch.event_subject_rule, real_rules).to(compute_dtype)
            ev_t_rule = self._lookup_rules(rule_table, batch.event_target_rule, real_rules).to(compute_dtype)
            ev_tok = self.event_proj(torch.cat([batch.event.to(compute_dtype), ev_s_rule, ev_t_rule], dim=-1))
            age, recency = _event_recency(batch.event_valid, compute_dtype)
            learned = self.event_recency_emb(age.clamp_max(self.cfg.max_recent_events - 1)).to(compute_dtype)
            # Reserve exactly represented lanes; learned content cannot erase them
            # before self-attention, including when distinct old events are swapped.
            event_content = ev_tok + learned
            ev_tok = torch.cat((event_content[..., _EVENT_AGE_BITS:], recency), dim=-1)
            ev_tok = ev_tok * batch.event_valid.unsqueeze(-1).to(compute_dtype)
        else:
            ev_tok = torch.zeros((B, 0, D), device=device, dtype=compute_dtype)

        # 5. AR Prefix tokens
        P = batch.prefix_feat.shape[1]
        if P > 0:
            p_rules = self._lookup_rules(rule_table, batch.prefix_rules, real_rules).flatten(2, 3).to(compute_dtype)
            p_ent = self._gather_entities(e_tok, batch.entity_valid, batch.prefix_entity_index)
            p_tok = self.prefix_proj(torch.cat([batch.prefix_feat.to(compute_dtype), p_rules, p_ent], dim=-1))
            p_tok = p_tok * batch.prefix_valid.unsqueeze(-1).to(compute_dtype)
        else:
            p_tok = torch.zeros((B, 0, D), device=device, dtype=compute_dtype)

        # 6. AR Option tokens (29 option features + 4 rule lookups + mode_emb + gathered entity + safe legal fusion)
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

        # 7. Joint Pre-LN + QK-Norm + SDPA Transformer over [Global, Entities, RecentEvents, Prefix, Options]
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

        # 8. Direct Option Pointer Policy Head + Unbounded Linear Scalar Value Head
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

        value = self.value_head(global_h).squeeze(-1).float()

        return {
            "logits": logits,
            "option_log_probs": log_probs,
            "option_valid": batch.option_valid,
            "value": value,
        }

    def count_parameters(self) -> Dict[str, int]:
        def n(m: nn.Module) -> int:
            return sum(p.numel() for p in m.parameters())

        return {
            "total": n(self),
            "rule_encoder": n(self.rule_encoder),
            "rule_interpreter": n(self.interpreter),
            "layers": n(self.layers),
            "policy_head": n(self.policy_head),
            "value_head": n(self.value_head),
        }

