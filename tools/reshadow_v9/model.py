"""Reshadow V9 — Unified End-to-End Neural Architecture (Section 4.2).

Single network from mulligan to terminal win (ZERO frozen base, ZERO single-turn patches):
  1. RuleEncoder (local graph plus schema-gated complete rule programs):
     Deduplicated per batch during training (full gradient flow); cached at inference.
  2. StateEncoder + Event-Driven Recurrent Memory (width=256, 8 heads, 6 layers):
     Processes visible entities (with rule embeddings), public event history from both seats,
     global resources, and recurrent memory updated on every visible event (supports cross-turn
     BPTT with optional activation checkpointing for 16 GB VRAM).
  3. Dynamic Full-Menu LegalActionScorer:
     Reads subject, target, ALL materials via CSR (`material_ptr`, `material_idx`),
     deterministic `product_rule` & `action_rule` embeddings; uses shared set query over the
     ENTIRE legal menu via chunked pass + single global normalization (verified for 2,296+ items).
  4. Shared-backbone outputs:
     - Policy logits `logits[B, A]` with smooth soft-cap (`logit_softcap * tanh(x / cap)`)
     - WDL value logits `wdl[B, 3]` ([loss, draw, win], expected value = P(win) + 0.5*P(draw))
     - Training-only next visible consequence prediction `event_pred[B, event_target_dim]`
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.checkpoint import checkpoint

from .schema import V9Batch, V9FeatureSpec, V9RuleGraphData
from .rule_tree import RuleInterpreter


@dataclass
class V9ModelConfig:
    rule_dim: int = 128
    rule_heads: int = 4
    rule_layers: int = 4  # graph context only. Expression depth is not bounded by this setting.
    state_dim: int = 256
    state_heads: int = 8
    state_layers: int = 6
    ff_mult: int = 3
    dropout: float = 0.05
    action_chunk_size: int = 256
    logit_softcap: float = 12.0
    use_grad_checkpoint: bool = False
    # Absent in 01 checkpoints. New campaigns opt into the composition + query reader.
    rule_format: str = "graph-v1"
    # Optional wider first score projection; absent in the legacy checkpoints.
    # The complete scorer remains a single set function, never a controller.
    decision_cross: bool = False
    conditional_support: bool = False
    opportunity_ledger: bool = False
    option_effect: bool = False
    motion_effect: bool = False
    passage: bool = False
    option_count: int = 0
    stock_plan: bool = False
    route_contract: bool = False
    bound_plan: bool = False
    bound_signed_renewal: bool = False
    # Public plan context enters the existing state trunk. It is not a plan
    # classifier, learned decision gate or a second inference controller.
    plan_conditioned: bool = False
    plan_factorized: bool = False


class RMSNorm(nn.Module):
    def __init__(self, dim: int, eps: float = 1e-6):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        xf = x.float()
        rms = torch.rsqrt(xf.pow(2).mean(dim=-1, keepdim=True) + self.eps)
        return (xf * rms).to(x.dtype) * self.weight.to(x.dtype)


class DirectedGraphAttentionLayer(nn.Module):
    """Sparse directed relational message-passing attention over compiled rule expression graphs."""

    def __init__(self, dim: int, n_heads: int, edge_dim: int, dropout: float = 0.05):
        super().__init__()
        assert dim % n_heads == 0
        self.dim = dim
        self.n_heads = n_heads
        self.head_dim = dim // n_heads

        self.norm1 = RMSNorm(dim)
        self.q_proj = nn.Linear(dim, dim)
        self.k_proj = nn.Linear(dim, dim)
        self.v_proj = nn.Linear(dim, dim)
        self.e_proj = nn.Linear(edge_dim, dim)
        self.e_bias = nn.Linear(edge_dim, n_heads)
        self.out_proj = nn.Linear(dim, dim)
        self.drop = nn.Dropout(dropout)

        self.norm2 = RMSNorm(dim)
        self.ff = nn.Sequential(
            nn.Linear(dim, dim * 2),
            nn.SiLU(),
            nn.Dropout(dropout),
            nn.Linear(dim * 2, dim),
            nn.Dropout(dropout),
        )

    def forward(
        self,
        x: torch.Tensor,            # [N, D]
        edge_index: torch.Tensor,   # [2, E] (src -> dst)
        edge_feat: torch.Tensor,    # [E, De]
    ) -> torch.Tensor:
        N, D = x.shape
        h = self.norm1(x)
        if edge_index.numel() == 0:
            x = x + self.drop(self.out_proj(self.v_proj(h)))
            return x + self.ff(self.norm2(x))

        src, dst = edge_index[0], edge_index[1]
        H, Hd = self.n_heads, self.head_dim

        q = self.q_proj(h)[dst].view(-1, H, Hd)          # [E, H, Hd]
        k = self.k_proj(h)[src].view(-1, H, Hd)          # [E, H, Hd]
        v = self.v_proj(h)[src].view(-1, H, Hd)          # [E, H, Hd]
        ev = self.e_proj(edge_feat).view(-1, H, Hd)      # [E, H, Hd]
        eb = self.e_bias(edge_feat)                      # [E, H]

        # Score each directed edge (src -> dst), numerically stable float32 segment softmax (bf16/fp16 autocast safe!)
        logits_f = (((q * (k + ev)).sum(dim=-1) / (Hd ** 0.5)) + eb).float()  # [E, H]

        # Segment max per dst node
        neg_inf = torch.full((N, H), -1e9, device=x.device, dtype=torch.float32)
        max_per_dst = neg_inf.scatter_reduce(0, dst.unsqueeze(-1).expand(-1, H), logits_f, reduce="amax", include_self=True)
        exp_w = torch.exp((logits_f - max_per_dst[dst]).clamp(-20.0, 0.0))
        sum_per_dst = torch.zeros((N, H), device=x.device, dtype=torch.float32)
        sum_per_dst.scatter_add_(0, dst.unsqueeze(-1).expand(-1, H), exp_w)
        alpha = exp_w / sum_per_dst[dst].clamp_min(1e-8)
        alpha = self.drop(alpha)

        msg = alpha.unsqueeze(-1).to(v.dtype) * (v + ev)  # [E, H, Hd]
        agg = torch.zeros((N, H, Hd), device=x.device, dtype=msg.dtype)
        agg.scatter_add_(0, dst.view(-1, 1, 1).expand(-1, H, Hd), msg)

        # Nodes with zero incoming edges keep self-value residual cleanly
        v_self = self.v_proj(h)
        has_in = (sum_per_dst.sum(dim=-1, keepdim=True) > 0).to(v_self.dtype)
        out = agg.reshape(N, D).to(v_self.dtype) * has_in + v_self * (1.0 - has_in)
        x = x + self.drop(self.out_proj(out)).to(x.dtype)
        x = x + self.ff(self.norm2(x)).to(x.dtype)
        return x


class RuleEncoder(nn.Module):
    """Multi-layer directed relational attention encoder over compiled EffectNode/NumExpr graph
    (with direct subtree-to-operator virtual readout edges for arbitrarily deep ASTs)."""

    def __init__(self, cfg: V9ModelConfig, spec: V9FeatureSpec):
        super().__init__()
        self.in_proj = nn.Linear(spec.rule_node_dim, cfg.rule_dim)
        self.layers = nn.ModuleList(
            [
                DirectedGraphAttentionLayer(cfg.rule_dim, cfg.rule_heads, spec.rule_edge_dim, cfg.dropout)
                for _ in range(cfg.rule_layers)
            ]
        )
        self.out_norm = RMSNorm(cfg.rule_dim)

    def forward(self, rule_graph: V9RuleGraphData) -> torch.Tensor:
        """Returns compact per-rule embeddings `[N_rules, rule_dim]`."""
        x = self.in_proj(rule_graph.node_features)
        for layer in self.layers:
            x = layer(x, rule_graph.edge_index, rule_graph.edge_features)
        x = self.out_norm(x)
        return x[rule_graph.rule_to_node]


class TransformerBlock(nn.Module):
    """Pre-RMSNorm Multi-Head Self-Attention with QK-Norm and SwiGLU FFN."""

    def __init__(self, dim: int, n_heads: int, ff_mult: int = 3, dropout: float = 0.05):
        super().__init__()
        assert dim % n_heads == 0
        self.dim = dim
        self.n_heads = n_heads
        self.head_dim = dim // n_heads

        self.norm1 = RMSNorm(dim)
        self.qkv = nn.Linear(dim, dim * 3, bias=False)
        self.q_norm = RMSNorm(self.head_dim)
        self.k_norm = RMSNorm(self.head_dim)
        self.out_proj = nn.Linear(dim, dim, bias=False)
        self.drop = nn.Dropout(dropout)

        hidden = dim * ff_mult
        self.norm2 = RMSNorm(dim)
        self.w_gate = nn.Linear(dim, hidden, bias=False)
        self.w_up = nn.Linear(dim, hidden, bias=False)
        self.w_down = nn.Linear(hidden, dim, bias=False)

    def forward(self, x: torch.Tensor, key_valid_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        B, N, D = x.shape
        h = self.norm1(x)
        qkv = self.qkv(h).view(B, N, 3, self.n_heads, self.head_dim)
        q = self.q_norm(qkv[:, :, 0]).transpose(1, 2)  # [B, H, N, Hd]
        k = self.k_norm(qkv[:, :, 1]).transpose(1, 2)
        v = qkv[:, :, 2].transpose(1, 2)

        attn_mask = None
        if key_valid_mask is not None:
            # SDPA boolean mask: True = allowed to attend
            attn_mask = key_valid_mask[:, None, None, :]  # [B, 1, 1, N]

        out = F.scaled_dot_product_attention(
            q, k, v,
            attn_mask=attn_mask,
            dropout_p=self.drop.p if self.training else 0.0,
        )
        out = out.transpose(1, 2).contiguous().view(B, N, D)
        x = x + self.drop(self.out_proj(out))

        h2 = self.norm2(x)
        ff_out = self.w_down(F.silu(self.w_gate(h2)) * self.w_up(h2))
        x = x + self.drop(ff_out)
        return x


class EventMemoryUpdater(nn.Module):
    """Event-driven recurrent memory over visible public battle-log events (both own & opponent turns).

    Fuses per-event compiled card rule embeddings (subject & target rules when publicly visible)
    with true tail-anchored temporal recency embeddings and a learned summary of the complete actor-visible history.
    """

    def __init__(self, state_dim: int, event_dim: int, rule_dim: int = 128, max_events: int = 192):
        super().__init__()
        self.event_proj = nn.Sequential(
            nn.Linear(event_dim, state_dim),
            RMSNorm(state_dim),
            nn.SiLU(),
        )
        self.ev_subj_rule_proj = nn.Linear(rule_dim, state_dim, bias=False)
        self.ev_targ_rule_proj = nn.Linear(rule_dim, state_dim, bias=False)
        self.recency_emb = nn.Embedding(max_events, state_dim)
        self.gru = nn.GRU(state_dim, state_dim, batch_first=True)
        self.norm = RMSNorm(state_dim)

    def forward(
        self,
        events: torch.Tensor,          # [B, T, Dt]
        event_valid: torch.Tensor,     # [B, T] bool
        prev_memory: Optional[torch.Tensor] = None,  # [B, D] optional explicit recurrent carry
        rule_emb: Optional[torch.Tensor] = None,     # [N_rules, Rd]
        event_subject_rule: Optional[torch.Tensor] = None,  # [B, T] int64
        event_target_rule: Optional[torch.Tensor] = None,   # [B, T] int64
    ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        B, T, _ = events.shape
        D = self.gru.hidden_size
        ev_emb = self.event_proj(events)  # [B, T, D]
        h_init = (
            torch.zeros(B, D, device=events.device, dtype=ev_emb.dtype)
            if prev_memory is None
            else prev_memory.to(ev_emb.dtype)
        )
        if T > 0:
            if rule_emb is not None and rule_emb.shape[0] > 0:
                Nr = rule_emb.shape[0]
                if event_subject_rule is not None:
                    vs = (event_subject_rule >= 0) & (event_subject_rule < Nr)
                    sr = self.ev_subj_rule_proj(rule_emb[event_subject_rule.clamp(0, Nr - 1)])
                    ev_emb = ev_emb + (sr * vs.unsqueeze(-1).to(sr.dtype)).to(ev_emb.dtype)
                if event_target_rule is not None:
                    vt = (event_target_rule >= 0) & (event_target_rule < Nr)
                    tr = self.ev_targ_rule_proj(rule_emb[event_target_rule.clamp(0, Nr - 1)])
                    ev_emb = ev_emb + (tr * vt.unsqueeze(-1).to(tr.dtype)).to(ev_emb.dtype)
            # True per-sample recency relative to each sample's own last valid event (batch-invariant!)
            lengths = event_valid.long().sum(dim=-1, keepdim=True)  # [B, 1]
            age = (lengths - 1 - torch.arange(T, device=events.device).unsqueeze(0)).clamp_min(0)
            cap = self.recency_emb.num_embeddings
            position = self.recency_emb(age.clamp_max(cap - 1))
            if T > cap:
                # Old receipts retain an age coordinate too; never tie them all
                # to one oldest bucket. Only depends on the individual length.
                overflow = (age - cap + 1).clamp_min(0).float()
                freq = torch.exp(-torch.arange(D, device=events.device, dtype=torch.float32) * (8.0 / D))
                position = position + (overflow[..., None] * freq).sin().to(position.dtype)
            ev_emb = (ev_emb + position.to(ev_emb.dtype)) * event_valid.unsqueeze(-1).to(ev_emb.dtype)
            # Fused cuDNN GRU over contiguous left-aligned [0 .. L_b - 1]; gather exact h at L_b - 1!
            gru_out, _ = self.gru(ev_emb, h_init.unsqueeze(0))
            last_idx = (lengths.squeeze(-1) - 1).clamp_min(0)
            h_last = gru_out[torch.arange(B, device=events.device), last_idx]
            h = torch.where(lengths > 0, h_last.to(h_init.dtype), h_init)
            # A direct path for early, possibly unbound observations. Do not
            # feed it into the recurrent state or back through the next prefix.
            if T > cap:
                old = (age >= cap) & event_valid
                pooled = (ev_emb * old.unsqueeze(-1)).sum(dim=1, dtype=torch.float32)
                pooled = pooled / old.sum(dim=1, keepdim=True).clamp_min(1)
                return self.norm(h + pooled.to(h.dtype)), ev_emb, h
        else:
            h = h_init
        return self.norm(h), ev_emb, h


class DynamicFullMenuScorer(nn.Module):
    """Chunked, permutation-equivariant pointer over arbitrary-length legal menus (2,296+ items).

    Reads subject entity, target entity, ALL fused materials (full CSR coverage),
    action operator rule embedding, deterministic product rule embedding, and full-menu
    context via shared set query before a single global normalization.
    """

    def __init__(self, cfg: V9ModelConfig, spec: V9FeatureSpec):
        super().__init__()
        D = cfg.state_dim
        Rd = cfg.rule_dim
        self.chunk_size = max(32, cfg.action_chunk_size)
        self.softcap = cfg.logit_softcap

        self.legal_proj = nn.Linear(spec.legal_dim, D)
        self.add_module("ledger",None)
        if type(cfg.opportunity_ledger) is not bool:
            raise ValueError("invalid opportunity configuration")
        if cfg.opportunity_ledger:
            from .menu_ledger import MenuLedger
            self.ledger=MenuLedger(D)
        self.rule_to_state = nn.Linear(Rd, D)
        self.prod_to_state = nn.Linear(Rd, D)
        self.absent_entity = nn.Parameter(torch.zeros(D))
        self.absent_rule = nn.Parameter(torch.zeros(D))
        self.absent_material = nn.Parameter(torch.zeros(D))

        # Material set attention pooling over CSR rows
        self.mat_key = nn.Linear(D, D)
        self.mat_score = nn.Linear(D, 1)

        # Combine action features + bound entities + rules
        self.act_fuse = nn.Sequential(
            nn.Linear(D * 6, D),
            RMSNorm(D),
            nn.SiLU(),
            nn.Linear(D, D),
            RMSNorm(D),
        )

        # Shared set query summarizing full legal menu (permutation-invariant across all chunks)
        self.set_query = nn.Linear(D * 2, D)
        self.set_key = nn.Linear(D, D)
        self.set_val = nn.Linear(D, D)

        # The published width is part of the checkpoint. Old weights
        # always use the original projection even after this upgrade.
        if type(cfg.decision_cross) is not bool:
            raise ValueError("invalid decision geometry")
        self.decision_cross=cfg.decision_cross
        self.score_head = nn.Sequential(
            nn.Linear(D * (6 if self.decision_cross else 4), D),
            RMSNorm(D),
            nn.SiLU(),
            nn.Linear(D, 1),
        )

    def _pool_csr_materials(
        self,
        entity_h: torch.Tensor,       # [B, E, D]
        material_ptr: torch.Tensor,   # [B*A + 1] int64
        material_idx: torch.Tensor,   # [M] int64
        B: int,
        A: int,
        ordered: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """Pool every material. This preserves coverage, not an injectivity guarantee."""
        D = entity_h.shape[-1]
        total_acts = B * A
        out = self.absent_material.view(1, D).expand(total_acts, D).clone()
        if material_idx.numel() == 0 or total_acts == 0:
            return out.view(B, A, D)

        counts = (material_ptr[1:] - material_ptr[:-1]).clamp_min(0)  # [B*A]
        act_ids = torch.repeat_interleave(torch.arange(total_acts, device=entity_h.device), counts,
                                          output_size=material_idx.numel())
        batch_ids = act_ids // A
        E = entity_h.shape[1]
        safe_eidx = material_idx.clamp(0, max(0, E - 1))
        mat_vecs = entity_h[batch_ids, safe_eidx]  # [M, D]
        if ordered is not None:
            # Position WITHIN this answer, not within the legal menu. Preserve set
            # symmetry for ordinary materials, mulligans and sorted mode choices.
            position = torch.arange(material_idx.numel(), device=entity_h.device) - material_ptr[act_ids]
            order = ordered.reshape(-1)[act_ids].float()
            scale = 1 + order * (position.float() + 1) / counts[act_ids].clamp_min(1)
            mat_vecs = mat_vecs * scale.to(mat_vecs.dtype)[:, None]

        # Attention-weighted pooling over materials per action row (float32 softmax for fp16/bf16 safety)
        w_logits = self.mat_score(torch.tanh(self.mat_key(mat_vecs))).squeeze(-1).float()  # [M]
        neg_inf = torch.full((total_acts,), -1e9, device=entity_h.device, dtype=torch.float32)
        row_max = neg_inf.scatter_reduce(0, act_ids, w_logits, reduce="amax", include_self=True)
        exp_w = torch.exp((w_logits - row_max[act_ids]).clamp(-20.0, 0.0))
        row_sum = torch.zeros((total_acts,), device=entity_h.device, dtype=torch.float32)
        row_sum.scatter_add_(0, act_ids, exp_w)
        alpha = (exp_w / row_sum[act_ids].clamp_min(1e-8)).to(entity_h.dtype).unsqueeze(-1)  # [M, 1]

        weighted_mats = mat_vecs * alpha.to(mat_vecs.dtype)
        pooled = torch.zeros((total_acts, D), device=entity_h.device, dtype=weighted_mats.dtype)
        pooled.scatter_add_(0, act_ids.unsqueeze(-1).expand(-1, D), weighted_mats)
        has_mat = (counts > 0).unsqueeze(-1)
        out = torch.where(has_mat, pooled.to(out.dtype), out)
        return out.view(B, A, D)

    def _gather_entities(self, entity_h: torch.Tensor, idx: torch.Tensor) -> torch.Tensor:
        # entity_h: [B, E, D], idx: [B, A] (-1 = absent)
        B, A = idx.shape
        E, D = entity_h.shape[1], entity_h.shape[2]
        absent = self.absent_entity.view(1, 1, D).expand(B, A, D)
        if E == 0:
            return absent
        valid = (idx >= 0) & (idx < E)
        safe = idx.clamp(0, E - 1)
        gathered = torch.gather(entity_h, 1, safe.unsqueeze(-1).expand(B, A, D))
        return torch.where(valid.unsqueeze(-1), gathered, absent)

    def _gather_rules(self, rule_emb: torch.Tensor, proj: nn.Linear, idx: torch.Tensor) -> torch.Tensor:
        # rule_emb: [N_rules, Rd], idx: [B, A] (-1 = absent)
        B, A = idx.shape
        Nr = rule_emb.shape[0]
        D = self.absent_rule.shape[0]
        absent = self.absent_rule.view(1, 1, D).expand(B, A, D)
        if Nr == 0:
            return absent
        valid = (idx >= 0) & (idx < Nr)
        safe = idx.clamp(0, Nr - 1)
        gathered = proj(rule_emb[safe])
        return torch.where(valid.unsqueeze(-1), gathered, absent)

    def forward(
        self,
        state_ctx: torch.Tensor,      # [B, D]
        mem_ctx: torch.Tensor,        # [B, D]
        entity_h: torch.Tensor,       # [B, E, D]
        rule_emb: torch.Tensor,       # [N_rules, Rd]
        batch: V9Batch,
        interpreter: Optional[RuleInterpreter] = None,
        program_memory=None,
        *, expose_actions: bool = False,
    ) -> torch.Tensor | tuple[torch.Tensor, torch.Tensor]:
        B, A, _ = batch.legal.shape
        D = state_ctx.shape[-1]
        if A == 0:
            empty = state_ctx.new_zeros(B, 0)
            return (empty, state_ctx.new_zeros(B, 0, D)) if expose_actions else empty

        ordered = (batch.legal[..., 9] > 0.5) & (batch.legal[..., 28] > 0.5)
        mat_all = self._pool_csr_materials(entity_h, batch.material_ptr, batch.material_idx, B, A, ordered)
        q_set = self.set_query(torch.cat([state_ctx, mem_ctx], dim=-1))  # [B, D]
        added=(self.ledger(batch,rule_emb.shape[0],state_ctx) if self.ledger is not None else None)

        # Pass 1 (online streaming FlashAttention-style accumulation across chunks — zero chunk_vals VRAM spike!)
        act_embs = []
        running_max = torch.full((B, 1), -1e9, device=state_ctx.device, dtype=torch.float32)
        running_denom = torch.zeros((B, 1), device=state_ctx.device, dtype=torch.float32)
        running_numer = torch.zeros((B, D), device=state_ctx.device, dtype=torch.float32)
        q_set_f = q_set.float()

        for s in range(0, A, self.chunk_size):
            e = min(A, s + self.chunk_size)
            valid_c = batch.legal_valid[:, s:e]  # [B, C]
            lf = self.legal_proj(batch.legal[:, s:e])
            subj = self._gather_entities(entity_h, batch.subject[:, s:e])
            targ = self._gather_entities(entity_h, batch.target[:, s:e])
            mats = mat_all[:, s:e]
            arule = self._gather_rules(rule_emb, self.rule_to_state, batch.action_rule[:, s:e])
            prule = self._gather_rules(rule_emb, self.prod_to_state, batch.product_rule[:, s:e])

            ae = self.act_fuse(torch.cat([lf, subj, targ, mats, arule, prule], dim=-1))  # [B, C, D]
            if interpreter is not None:
                ae = interpreter.read(ae, state_ctx, batch.action_rule[:, s:e],
                                      batch.product_rule[:, s:e], program_memory)
            if added is not None:
                ae = ae + added[:,s:e].to(ae.dtype)
            act_embs.append(ae)

            k_c = self.set_key(ae).float()
            v_c = self.set_val(ae).float()
            w_c = torch.einsum("bd,bcd->bc", q_set_f, k_c) / (D ** 0.5)
            w_c = w_c.masked_fill(~valid_c, -1e9)
            c_max = w_c.max(dim=-1, keepdim=True).values  # [B, 1]
            new_max = torch.maximum(running_max, c_max)
            old_scale = torch.exp((running_max - new_max).clamp(-30.0, 0.0))
            c_exp = torch.exp((w_c - new_max).clamp(-30.0, 0.0)) * valid_c.float()
            running_denom = running_denom * old_scale + c_exp.sum(dim=-1, keepdim=True)
            running_numer = running_numer * old_scale + torch.einsum("bc,bcd->bd", c_exp, v_c)
            running_max = new_max

        menu_ctx = (running_numer / running_denom.clamp_min(1e-8)).to(state_ctx.dtype)  # [B, D]

        # Pass 2 (chunked): score every legal action conditioned on full-menu context
        logit_chunks = []
        for idx_c, ae in enumerate(act_embs):
            s = idx_c * self.chunk_size
            e = min(A, s + self.chunk_size)
            C = e - s
            st_exp = state_ctx.unsqueeze(1).expand(B, C, D)
            mc_exp = menu_ctx.unsqueeze(1).expand(B, C, D)
            parts=[ae, st_exp, mc_exp, ae * mc_exp]
            if self.decision_cross:
                # A common state bias is a weak route for changing the order
                # of two legal actions. Give every action a direct bilinear
                # interaction with the state and with the event memory.
                parts.extend((ae * st_exp, ae * mem_ctx[:, None, :]))
            raw = self.score_head(torch.cat(parts, dim=-1)).squeeze(-1).float()
            if self.softcap > 0:
                raw = self.softcap * torch.tanh(raw / self.softcap)
            raw = raw.masked_fill(~batch.legal_valid[:, s:e], -1e4)
            logit_chunks.append(raw)

        logits = torch.cat(logit_chunks, dim=1)
        return (logits, torch.cat(act_embs, dim=1)) if expose_actions else logits


class ReshadowV9Model(nn.Module):
    """Complete unified Reshadow V9 network."""

    def __init__(
        self,
        cfg: Optional[V9ModelConfig] = None,
        spec: Optional[V9FeatureSpec] = None,
    ):
        super().__init__()
        self.cfg = cfg or V9ModelConfig()
        self.spec = spec or V9FeatureSpec()
        D = self.cfg.state_dim
        Rd = self.cfg.rule_dim

        self.rule_encoder = RuleEncoder(self.cfg, self.spec)
        if self.cfg.rule_format not in ("graph-v1", "tree-v1"):
            raise ValueError(f"unsupported V9 rule format {self.cfg.rule_format}")
        self.interpreter = RuleInterpreter(Rd, D) if self.cfg.rule_format == "tree-v1" else None
        if self.interpreter is not None:
            self.entity_history = nn.Linear(D,D,bias=False)
            self.entity_merge = nn.Linear(D*2,D,bias=False)
        self._cached_memory = None
        self._cached_tree = None
        self.global_proj = nn.Sequential(nn.Linear(self.spec.global_dim, D), RMSNorm(D), nn.SiLU())
        self.plan_input=None;self.plan_advantage=None
        if self.cfg.plan_factorized and not self.cfg.plan_conditioned:
            raise ValueError("factorized plan output needs typed public input")
        if self.cfg.plan_conditioned:
            if self.cfg.option_count or self.cfg.option_effect or self.cfg.conditional_support or self.cfg.passage:
                raise ValueError("plan-conditioned trunk cannot stack the old output-side option heads")
            from .plan_input import PlanInput,PlanAdvantage
            self.plan_input=PlanInput(D)
            if self.cfg.plan_factorized:self.plan_advantage=PlanAdvantage(D)
        self.entity_proj = nn.Linear(self.spec.entity_dim, D)
        self.entity_rule_proj = nn.Linear(Rd, D)
        self.entity_fuse = nn.Sequential(nn.Linear(D * 2, D), RMSNorm(D), nn.SiLU())
        self.absent_entity_rule = nn.Parameter(torch.zeros(D))

        self.event_memory = EventMemoryUpdater(D, self.spec.event_dim, rule_dim=Rd)
        self.state_layers = nn.ModuleList(
            [
                TransformerBlock(D, self.cfg.state_heads, self.cfg.ff_mult, self.cfg.dropout)
                for _ in range(self.cfg.state_layers)
            ]
        )
        self.state_norm = RMSNorm(D)

        self.action_scorer = DynamicFullMenuScorer(self.cfg, self.spec)

        # Shared-backbone WDL value head ([loss, draw, win])
        self.wdl_head = nn.Sequential(
            nn.Linear(D * 2, D),
            RMSNorm(D),
            nn.SiLU(),
            nn.Linear(D, 3),
        )

        # Training-only visible consequence auxiliary head (L_event)
        self.event_aux_head = nn.Sequential(
            nn.Linear(D * 2, D),
            RMSNorm(D),
            nn.SiLU(),
            nn.Linear(D, self.spec.event_target_dim),
        )

        # Inference cache for compiled rule embeddings
        self._cached_digest: Optional[str] = None
        self._cached_rule_emb: Optional[torch.Tensor] = None
        if type(self.cfg.conditional_support) is not bool:
            raise ValueError("invalid support switch")
        self.support=None
        if self.cfg.conditional_support:
            from .policy_effect import ConditionalSupport
            self.support=ConditionalSupport(self.cfg,self.spec)
        if type(self.cfg.option_effect)is not bool or self.cfg.option_effect and (
                self.cfg.opportunity_ledger or self.cfg.conditional_support):
            raise ValueError("one option effect only")
        self.effect=None
        if type(self.cfg.motion_effect)is not bool or (self.cfg.motion_effect and not self.cfg.option_effect):
            raise ValueError("motion is an option effect")
        if self.cfg.motion_effect:
            from .option_motion import OptionMotion
            self.effect=OptionMotion(self.cfg,self.spec)
        elif self.cfg.option_effect:
            from .option_effect import OptionEffect
            self.effect=OptionEffect(self.cfg,self.spec)

        self.passage=None
        if type(self.cfg.passage) is not bool or self.cfg.passage and (
            self.effect is not None or self.support is not None or self.cfg.opportunity_ledger):
            raise ValueError("invalid interval head")
        if self.cfg.passage:
            from .passage import Passage
            self.passage=Passage(D)

        self.options=None
        if type(self.cfg.option_count)is not int or not 0<=self.cfg.option_count<=32 or self.cfg.option_count and (
            self.cfg.option_count<2 or self.passage is not None or self.effect is not None or
            self.support is not None or self.cfg.opportunity_ledger):
            raise ValueError("invalid persistent option geometry")
        if type(self.cfg.stock_plan)is not bool or self.cfg.stock_plan and not self.cfg.option_count:
            raise ValueError("stock manager needs addressable plans")
        if type(self.cfg.route_contract)is not bool or self.cfg.route_contract and (
                self.cfg.stock_plan or not self.cfg.option_count):
            raise ValueError("route contract needs one compatible option carrier")
        if type(self.cfg.bound_plan)is not bool or self.cfg.bound_plan and (
                self.cfg.stock_plan or self.cfg.route_contract or not self.cfg.option_count):
            raise ValueError("bound program needs exactly its own carrier")
        if type(self.cfg.bound_signed_renewal)is not bool or self.cfg.bound_signed_renewal and not self.cfg.bound_plan:
            raise ValueError("renewal credit requires an addressed program")
        if self.cfg.bound_plan:
            from .bound_program import BoundProgram
            self.options=BoundProgram(D,self.cfg.option_count,self.cfg.bound_signed_renewal)
        elif self.cfg.route_contract:
            from .contract_plan import ContractLayer
            self.options=ContractLayer(D,self.cfg.option_count)
        elif self.cfg.stock_plan:
            from .stock_plan import StockLayer
            self.options=StockLayer(D,self.cfg.option_count)
        elif self.cfg.option_count:
            from .options import OptionLayer
            self.options=OptionLayer(D,self.cfg.option_count)

    def invalidate_rule_cache(self) -> None:
        self._cached_digest = None
        self._cached_rule_emb = None
        self._cached_memory = None
        self._cached_tree = None

    def load_state_dict(self, *args, **kwargs):
        self.invalidate_rule_cache()
        return super().load_state_dict(*args, **kwargs)

    def train(self, mode: bool = True) -> "ReshadowV9Model":
        if mode:
            self.invalidate_rule_cache()
        return super().train(mode)

    def _rules_and_memory(self, rule_graph, use_cache):
        reusable = use_cache and not self.training and not torch.is_grad_enabled()
        if (reusable and self._cached_digest == rule_graph.rules_digest and self._cached_rule_emb is not None
                and self._cached_tree is rule_graph.program):
            return self._cached_rule_emb, self._cached_memory
        emb = self.rule_encoder(rule_graph)
        memory = None
        if self.interpreter is not None:
            emb, memory = self.interpreter.compile(rule_graph.program, emb)
        if reusable:
            self._cached_digest = rule_graph.rules_digest
            self._cached_rule_emb, self._cached_memory = emb, memory
            self._cached_tree = rule_graph.program
        return emb, memory

    @staticmethod
    def entity_history_links(batch: V9Batch) -> torch.Tensor:
        """Only action rows bind a target; field 19 in other rows is metadata."""
        refs = batch.entity[..., 15, None]
        subject = batch.event[:, None, :, 18]
        target = batch.event[:, None, :, 19]
        has_target = batch.event[:, None, :, :10].sum(dim=-1) > 0.5
        return ((refs > 0) & ((refs == subject) | (has_target & (refs == target)))
                & batch.event_valid[:, None, :] & batch.entity_valid[..., None])

    def encode_rules(self, rule_graph: V9RuleGraphData, use_cache: bool = False) -> torch.Tensor:
        return self._rules_and_memory(rule_graph, use_cache)[0]

    def forward(
        self,
        rule_graph: V9RuleGraphData,
        batch: V9Batch,
        use_rule_cache: bool = False,
        *, expose_actions: bool = False, previous_option=None, public_plan=None,
    ) -> Dict[str, torch.Tensor]:
        B, E, _ = batch.entity.shape
        D = self.cfg.state_dim
        device = batch.global_vec.device

        # 1. Rule graph encoding (deduplicated once per batch; full gradient flow in train mode)
        rule_emb, program_memory = self._rules_and_memory(rule_graph, use_rule_cache)  # [N_rules, Rd]

        # 2. Event-driven recurrent memory over FULL visible battle log (with per-event card rules!)
        mem_tok, ev_embs, raw_gru_h = self.event_memory(
            batch.event, batch.event_valid, batch.prev_memory,
            rule_emb=rule_emb,
            event_subject_rule=batch.event_subject_rule,
            event_target_rule=batch.event_target_rule,
        )  # [B, D]

        # 3. Entity tokens fused with compiled rule embeddings (no CardId!)
        g_tok = self.global_proj(batch.global_vec)  # [B, D]
        if E > 0:
            e_base = self.entity_proj(batch.entity)
            Nr = rule_emb.shape[0]
            valid_er = (batch.entity_rule >= 0) & (batch.entity_rule < Nr)
            safe_er = batch.entity_rule.clamp(0, max(0, Nr - 1))
            e_rule = self.entity_rule_proj(rule_emb[safe_er]) if Nr > 0 else self.absent_entity_rule.view(1, 1, D).expand(B, E, D)
            e_rule = torch.where(valid_er.unsqueeze(-1), e_rule, self.absent_entity_rule.view(1, 1, D).expand(B, E, D))
            e_tok = self.entity_fuse(torch.cat([e_base, e_rule], dim=-1))
            # Real visible hosts and their dynamic programs share an actor-local
            # key. Content goes directly to its host, not just into a bag of
            # global tokens that must rediscover an equality join by attention.
            ref = batch.entity[..., 15]
            attached = (batch.entity[..., 115:118] > 0.5).any(dim=-1) & batch.entity_valid
            bind = ((ref[:, :, None] == ref[:, None, :]) & (ref[:, :, None] > 0)
                    & (batch.entity_valid & ~attached)[:, :, None] & attached[:, None, :])
            magnitude = bind.sum(-1, keepdim=True).clamp_min(1).float().rsqrt()
            e_tok = e_tok + ((bind.float() * magnitude).to(e_tok.dtype) @ e_tok)
            if self.interpreter is not None and ev_embs.shape[1]>0:
                # Per-visible-instance trace over full battle log (ev[18]=subj_ref; ev[19]=targ_ref ONLY for opcodes 0..9!)
                links = self.entity_history_links(batch)
                scores=(self.entity_history(e_tok)@ev_embs.transpose(1,2)).float()/(D**.5)
                part=F.softmax(scores.masked_fill(~links,-1e9),dim=-1)*links
                history=part.to(ev_embs.dtype)@ev_embs
                e_tok=e_tok+self.entity_merge(torch.cat((history,e_tok),dim=-1))*links.any(-1,keepdim=True)
        else:
            e_tok = torch.zeros(B, 0, D, device=device, dtype=g_tok.dtype)

        if public_plan is not None:
            if self.plan_input is None:raise ValueError("unconfigured public plan input")
            if self.plan_advantage is None:
                g_tok,e_tok=self.plan_input(g_tok,e_tok,batch.entity_valid,public_plan)

        # Per-sample tail gather of most recent <= 64 valid events (strictly batch-invariant on left-aligned padding!)
        T_ev = ev_embs.shape[1]
        if T_ev > 64:
            ev_lengths = batch.event_valid.long().sum(dim=-1, keepdim=True)  # [B, 1]
            ev_start = (ev_lengths - 64).clamp_min(0)
            win_idx = ev_start + torch.arange(64, device=device).unsqueeze(0)  # [B, 64]
            safe_idx = win_idx.clamp(0, T_ev - 1)
            ev_win = ev_embs.gather(1, safe_idx.unsqueeze(-1).expand(B, 64, D))
            ev_win_valid = (win_idx < ev_lengths) & batch.event_valid.gather(1, safe_idx)
        else:
            ev_win, ev_win_valid = ev_embs, batch.event_valid
        seq = torch.cat([g_tok.unsqueeze(1), mem_tok.unsqueeze(1), e_tok, ev_win], dim=1)
        prefix_valid = torch.ones(B, 2, dtype=torch.bool, device=device)
        seq_valid = torch.cat([prefix_valid, batch.entity_valid, ev_win_valid], dim=1)

        # 4. 6-layer shared StateEncoder; run RuleInterpreter.read_entities mid-stack so BOTH
        #    cross-entity attention + WDL value head + action_scorer receive node-level rule queries!
        mid_layer = max(1, len(self.state_layers) // 2)
        ent_rule_masked = batch.entity_rule.masked_fill(~batch.entity_valid, -1) if E else None
        for li, layer in enumerate(self.state_layers):
            if self.cfg.use_grad_checkpoint and self.training:
                seq = checkpoint(layer, seq, seq_valid, use_reentrant=False)
            else:
                seq = layer(seq, seq_valid)
            if li + 1 == mid_layer and self.interpreter is not None and E:
                mid_ctx = seq[:, 0, :]
                mid_ent = self.interpreter.read_entities(seq[:, 2 : 2 + E, :], mid_ctx, ent_rule_masked, program_memory)
                seq = torch.cat([seq[:, :2, :], mid_ent, seq[:, 2 + E :, :]], dim=1)
        seq = self.state_norm(seq)

        state_ctx = seq[:, 0, :]
        mem_ctx = seq[:, 1, :]
        entity_h = seq[:, 2 : 2 + E, :]
        neutral_state=state_ctx
        plan_value={}
        if self.plan_advantage is not None and public_plan is not None:
            state_ctx,entity_h,program=self.plan_input(state_ctx,entity_h,batch.entity_valid,
                                                     public_plan,representation=True)

        # 5. Dynamic full-menu action scoring
        need_choices=expose_actions or self.support is not None or self.effect is not None or self.passage is not None or self.options is not None
        scored = self.action_scorer(state_ctx, mem_ctx, entity_h, rule_emb, batch,
                                    self.interpreter, program_memory, expose_actions=need_choices)
        if need_choices:
            logits, action_embeddings = scored
        else:
            logits = scored
        if self.support is not None:
            logits, evidence=self.support(logits,action_embeddings,state_ctx,mem_ctx,batch)
        if self.effect is not None:
            logits, prediction, preference, available=self.effect(
                logits,action_embeddings,state_ctx,mem_ctx,batch,rule_emb.shape[0])

        if self.passage is not None:
            logits,intent,future=self.passage(logits,action_embeddings,state_ctx,mem_ctx,batch.legal_valid)

        decisions={}
        if self.cfg.bound_plan:
            decisions=self.options(logits,action_embeddings,state_ctx,mem_ctx,batch,previous_option,entity_h)
        elif self.cfg.stock_plan:
            decisions=self.options(logits,action_embeddings,state_ctx,mem_ctx,batch,previous_option,entity_h)
        elif self.cfg.route_contract:
            decisions=self.options(logits,action_embeddings,state_ctx,mem_ctx,batch,previous_option)
        elif self.options is not None:
            decisions=self.options(logits,action_embeddings,state_ctx,mem_ctx,batch.legal_valid,previous_option)
        elif previous_option is not None:
            raise ValueError("unbound option")

        # 6. Shared-backbone WDL value & training-only event consequence prediction
        joint_ctx = torch.cat([neutral_state, mem_ctx], dim=-1)
        wdl = self.wdl_head(joint_ctx).float()
        if self.plan_advantage is not None and public_plan is not None:
            priced,delta=self.plan_advantage(wdl,neutral_state,mem_ctx,program,public_plan.valid.any(-1))
            plan_value=dict(search_wdl=priced,route_logit_delta=delta)
        wdl_probs = F.softmax(wdl, dim=-1)
        expected_value = wdl_probs[:, 2] + 0.5 * wdl_probs[:, 1]
        event_pred = self.event_aux_head(joint_ctx).float()

        return {
            "logits": logits,
            "wdl": wdl,
            "value": expected_value,
            "next_memory": raw_gru_h,
            "event_pred": event_pred,
            **({"intent":intent,"future":future} if self.passage is not None and self.training else {}),
            **({"support_logits": evidence} if self.support is not None and self.training else {}),
            **({"option_delta": prediction, "option_pick": preference, "option_open": available}
               if self.effect is not None and self.training else {}),
            **({"choices": action_embeddings, "context": state_ctx} if expose_actions else {}),
            **plan_value,
            **decisions,
        }

    @torch.no_grad()
    def act_with_option(self,rule_graph,batch,previous_option):
        """Fresh: scalar -1 for coarse options or zero [H,W] for resource plans. Carry only this owner's output."""
        if self.options is None:raise ValueError("model does not have persistent options")
        was_training=self.training
        self.eval()
        try:
            out=self.forward(rule_graph,batch,use_rule_cache=True,previous_option=previous_option)
            return out["logits"].argmax(-1),out["option"]
        finally:self.train(was_training)

    @torch.no_grad()
    def act_greedy(
        self,
        rule_graph: V9RuleGraphData,
        batch: V9Batch,
    ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        """Deterministic zero-search deployment policy (preserves caller's training mode)."""
        was_training = self.training
        self.eval()
        try:
            out = self.forward(rule_graph, batch, use_rule_cache=True)
            logits = out["logits"]
            chosen = torch.argmax(logits, dim=-1)
            return chosen, logits, out["value"], out["next_memory"]
        finally:
            if was_training:
                self.train(True)

    def count_parameters(self) -> Dict[str, int]:
        def n(m: nn.Module) -> int:
            return sum(p.numel() for p in m.parameters())

        return {
            "total": n(self),
            "rule_encoder": n(self.rule_encoder),
            "event_memory": n(self.event_memory),
            "state_layers": n(self.state_layers),
            "action_scorer": n(self.action_scorer),
            "wdl_head": n(self.wdl_head),
            "event_aux_head": n(self.event_aux_head),
        }
