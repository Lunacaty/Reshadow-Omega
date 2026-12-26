"""Reshadow V8 — Shared Relational Transformer Neural Architecture (Section 6).

Budget-friendly design for 8 GB VRAM GPUs (d_model=192, n_heads=6):
  1. RuleEncoder (2-layer Relational Transformer):
     Encodes compiled rule operators & read/write adjacency into cached
     parameterized rule embeddings (cached per model version).
  2. StateEncoder (4-layer Relational Transformer + Cross-Decision History Memory):
     Encodes actor-visible entities, global counters, and history memory into
     contextual actor state representations.
  3. PlanDecoder (2-layer Pointer Decoder cross-attending to State & RuleBank):
     Decodes Conditional Policy Graph P + unmet gaps into:
       - feasible provider logits & conflict logits (for L_build)
       - pooled plan representation h(I, P)
  4. SelectorHead & ExecutorHead (shared decoder, separate output projections):
       - SelectorHead: s(I, P) scalar relative plan score (for L_select)
       - ExecutorHead: pi(a | I, P, cursor) pointer over engine legal actions
         (for L_exec, supports zero-search persistent-cursor execution!).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

from .schema import (
    ENTITY_FEAT_DIM,
    GLOBAL_STATE_DIM,
    LEGAL_ACTION_FEAT_DIM,
    PLAN_EDGE_FEAT_DIM,
    PLAN_NODE_FEAT_DIM,
    RULE_OP_FEAT_DIM,
    V8RuleBank,
)


@dataclass
class V8ModelConfig:
    d_model: int = 192
    n_heads: int = 6
    rule_layers: int = 2
    state_layers: int = 4
    plan_layers: int = 2
    ff_mult: int = 3
    dropout: float = 0.05
    interaction_width: int = 0


class RelationalAttentionBlock(nn.Module):
    """Pre-LN Multi-Head Self-Attention with optional pairwise relational edge bias."""

    def __init__(self, d_model: int, n_heads: int, ff_mult: int = 3, dropout: float = 0.05):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        assert d_model % n_heads == 0

        self.norm1 = nn.LayerNorm(d_model)
        self.qkv = nn.Linear(d_model, d_model * 3)
        self.out_proj = nn.Linear(d_model, d_model)
        self.edge_scale = nn.Parameter(torch.tensor(0.25))
        self.drop = nn.Dropout(dropout)

        self.norm2 = nn.LayerNorm(d_model)
        self.ff = nn.Sequential(
            nn.Linear(d_model, d_model * ff_mult),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_model * ff_mult, d_model),
            nn.Dropout(dropout),
        )

    def forward(
        self,
        x: torch.Tensor,
        edge_bias: Optional[torch.Tensor] = None,
        key_padding_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        # x: [B, N, D]
        B, N, D = x.shape
        h = self.norm1(x)
        qkv = self.qkv(h).view(B, N, 3, self.n_heads, self.head_dim).permute(2, 0, 3, 1, 4)
        q, k, v = qkv[0], qkv[1], qkv[2]  # [B, H, N, Hd]

        attn = torch.matmul(q, k.transpose(-2, -1)) / (self.head_dim ** 0.5)
        if edge_bias is not None:
            # edge_bias: [N, N] or [B, N, N]
            if edge_bias.dim() == 2:
                attn = attn + self.edge_scale * edge_bias.unsqueeze(0).unsqueeze(0)
            else:
                attn = attn + self.edge_scale * edge_bias.unsqueeze(1)
        if key_padding_mask is not None:
            # True indicates padded positions
            attn = attn.masked_fill(key_padding_mask.unsqueeze(1).unsqueeze(2), -1e4)

        w = F.softmax(attn, dim=-1)
        w = self.drop(w)
        out = torch.matmul(w, v).transpose(1, 2).contiguous().view(B, N, D)
        x = x + self.drop(self.out_proj(out))
        x = x + self.ff(self.norm2(x))
        return x


class CrossAttentionDecoderBlock(nn.Module):
    """Pre-LN Pointer Decoder block: Self-Attn -> Cross-Attn(State/Memory) -> FFN."""

    def __init__(self, d_model: int, n_heads: int, ff_mult: int = 3, dropout: float = 0.05):
        super().__init__()
        self.self_attn = RelationalAttentionBlock(d_model, n_heads, ff_mult=1, dropout=dropout)
        self.norm_q = nn.LayerNorm(d_model)
        self.norm_kv = nn.LayerNorm(d_model)
        self.cross_attn = nn.MultiheadAttention(d_model, n_heads, dropout=dropout, batch_first=True)
        self.norm_ff = nn.LayerNorm(d_model)
        self.ff = nn.Sequential(
            nn.Linear(d_model, d_model * ff_mult),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_model * ff_mult, d_model),
            nn.Dropout(dropout),
        )

    def forward(
        self,
        q: torch.Tensor,
        mem: torch.Tensor,
        q_edge_bias: Optional[torch.Tensor] = None,
        q_pad_mask: Optional[torch.Tensor] = None,
        mem_pad_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        q = self.self_attn(q, edge_bias=q_edge_bias, key_padding_mask=q_pad_mask)
        ca_out, _ = self.cross_attn(
            self.norm_q(q),
            self.norm_kv(mem),
            self.norm_kv(mem),
            key_padding_mask=mem_pad_mask,
            need_weights=False,
        )
        q = q + ca_out
        q = q + self.ff(self.norm_ff(q))
        return q


class RuleEncoder(nn.Module):
    """2-layer Relational Attention encoder over compiled V8RuleBank operators."""

    def __init__(self, cfg: V8ModelConfig):
        super().__init__()
        self.in_proj = nn.Linear(RULE_OP_FEAT_DIM, cfg.d_model)
        self.layers = nn.ModuleList(
            [RelationalAttentionBlock(cfg.d_model, cfg.n_heads, cfg.ff_mult, cfg.dropout) for _ in range(cfg.rule_layers)]
        )
        self.out_norm = nn.LayerNorm(cfg.d_model)

    def forward(self, op_features: torch.Tensor, edge_bias: torch.Tensor) -> torch.Tensor:
        # op_features: [N_ops, RULE_OP_FEAT_DIM] -> [N_ops, D]
        x = self.in_proj(op_features).unsqueeze(0)
        for layer in self.layers:
            x = layer(x, edge_bias=edge_bias)
        return self.out_norm(x).squeeze(0)


class StateEncoder(nn.Module):
    """4-layer Relational Attention encoder with cross-decision history memory."""

    def __init__(self, cfg: V8ModelConfig):
        super().__init__()
        self.global_proj = nn.Linear(GLOBAL_STATE_DIM, cfg.d_model)
        self.entity_proj = nn.Linear(ENTITY_FEAT_DIM, cfg.d_model)
        self.history_gru = nn.GRUCell(cfg.d_model, cfg.d_model)
        self.layers = nn.ModuleList(
            [RelationalAttentionBlock(cfg.d_model, cfg.n_heads, cfg.ff_mult, cfg.dropout) for _ in range(cfg.state_layers)]
        )
        self.out_norm = nn.LayerNorm(cfg.d_model)

    def forward(
        self,
        global_vec: torch.Tensor,
        entity_feats: torch.Tensor,
        entity_pad_mask: Optional[torch.Tensor] = None,
        prev_memory: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        # global_vec: [B, GLOBAL_STATE_DIM], entity_feats: [B, N_ent, ENTITY_FEAT_DIM]
        B = global_vec.shape[0]
        g_tok = self.global_proj(global_vec)  # [B, D]
        if prev_memory is not None:
            mem_tok = self.history_gru(g_tok, prev_memory)
        else:
            mem_tok = self.history_gru(g_tok, torch.zeros_like(g_tok))

        e_tok = self.entity_proj(entity_feats)  # [B, N_ent, D]
        seq = torch.cat([g_tok.unsqueeze(1), mem_tok.unsqueeze(1), e_tok], dim=1)  # [B, 2 + N_ent, D]

        pad_mask = None
        if entity_pad_mask is not None:
            prefix = torch.zeros(B, 2, dtype=torch.bool, device=entity_pad_mask.device)
            pad_mask = torch.cat([prefix, entity_pad_mask], dim=1)

        for layer in self.layers:
            seq = layer(seq, key_padding_mask=pad_mask)
        seq = self.out_norm(seq)
        next_memory = seq[:, 1, :]  # updated cross-decision history memory
        return seq, next_memory


class PlanDecoder(nn.Module):
    """2-layer Pointer Decoder cross-attending to StateEncoder + Cached RuleEmbeddings."""

    def __init__(self, cfg: V8ModelConfig):
        super().__init__()
        self.node_proj = nn.Linear(PLAN_NODE_FEAT_DIM, cfg.d_model)
        self.edge_proj = nn.Linear(PLAN_EDGE_FEAT_DIM, 1)
        self.rule_fuse = nn.Linear(cfg.d_model * 2, cfg.d_model)
        self.layers = nn.ModuleList(
            [CrossAttentionDecoderBlock(cfg.d_model, cfg.n_heads, cfg.ff_mult, cfg.dropout) for _ in range(cfg.plan_layers)]
        )
        self.out_norm = nn.LayerNorm(cfg.d_model)
        # Build targets heads (L_build: feasible provider pointer + conflict flag)
        self.provider_query = nn.Linear(cfg.d_model, cfg.d_model)
        self.conflict_head = nn.Linear(cfg.d_model, 1)

    def forward(
        self,
        plan_node_feats: torch.Tensor,
        plan_op_indices: torch.Tensor,
        rule_embeds: torch.Tensor,
        state_seq: torch.Tensor,
        plan_edge_feats: Optional[torch.Tensor] = None,
        plan_pad_mask: Optional[torch.Tensor] = None,
        state_pad_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        # plan_node_feats: [B, N_p, PLAN_NODE_FEAT_DIM], plan_op_indices: [B, N_p]
        node_h = self.node_proj(plan_node_feats)
        safe_idx = plan_op_indices.clamp(0, rule_embeds.shape[0] - 1)
        # Unknown/control nodes must not inherit operator 0's semantics.
        rule_h = rule_embeds[safe_idx].masked_fill((plan_op_indices < 0).unsqueeze(-1), 0)
        q = self.rule_fuse(torch.cat([node_h, rule_h], dim=-1))

        q_edge_bias = None
        if plan_edge_feats is not None:
            # plan_edge_feats: [B, N_p, N_p, PLAN_EDGE_FEAT_DIM] -> [B, N_p, N_p]
            q_edge_bias = self.edge_proj(plan_edge_feats).squeeze(-1)

        for layer in self.layers:
            q = layer(q, state_seq, q_edge_bias=q_edge_bias, q_pad_mask=plan_pad_mask, mem_pad_mask=state_pad_mask)
        q = self.out_norm(q)

        # Masked mean pooling -> plan_ctx [B, D]
        if plan_pad_mask is not None:
            valid = (~plan_pad_mask).float().unsqueeze(-1)
            plan_ctx = (q * valid).sum(dim=1) / valid.sum(dim=1).clamp(min=1.0)
        else:
            plan_ctx = q.mean(dim=1)

        # Pointer logits over compiled rule providers: [B, N_ops]
        pq = self.provider_query(plan_ctx)
        provider_logits = torch.matmul(pq, rule_embeds.transpose(0, 1)) / (rule_embeds.shape[-1] ** 0.5)
        conflict_logit = self.conflict_head(plan_ctx).squeeze(-1)
        return q, plan_ctx, provider_logits, conflict_logit


class PublicInteraction(nn.Module):
    """Menu-dependent residual. No card id or deck identity; initialized as an exact no-op.

    The old bilinear query scored a target and material set independently of
    the source, so its preference between two legal targets was source-blind.
    Here each whole action queries the currently visible set and other legal
    alternatives and can condition on global resources, e.g. whether a later
    action is still legal. No predicted or unobserved action is inserted.
    """

    def __init__(self,d_model: int,width: int):
        super().__init__()
        self.action=nn.Sequential(nn.Linear(LEGAL_ACTION_FEAT_DIM,width),nn.LayerNorm(width),nn.SiLU())
        self.recurrent=nn.Linear(d_model,width)
        self.visible=nn.Linear(ENTITY_FEAT_DIM,width)
        self.resources=nn.Linear(GLOBAL_STATE_DIM,width)
        self.query=nn.Linear(width,width,bias=False)
        self.keys=nn.Linear(width,width,bias=False)
        self.values=nn.Linear(width,width,bias=False)
        self.residual=nn.Sequential(nn.LayerNorm(width*4),nn.Linear(width*4,width),nn.SiLU(),nn.Linear(width,1))
        nn.init.zeros_(self.residual[-1].weight)
        nn.init.zeros_(self.residual[-1].bias)

    def forward(self,state,legal,pad,global_vec,entities,entity_pad):
        if global_vec is None or entities is None:
            raise ValueError("interaction pointer requires original public observation")
        x=self.action(legal)
        prior=(self.recurrent(state)+self.resources(global_vec)).unsqueeze(1)
        valid=(torch.ones_like(x[:,:,0]) if pad is None else (~pad).to(x.dtype)).unsqueeze(-1)
        # Mean is permutation invariant; padding must not become a phantom action.
        pool=(x*valid).sum(1,keepdim=True)/valid.sum(1,keepdim=True).clamp(min=1)
        h=self.visible(entities)
        world=torch.cat([prior,h],dim=1)
        q=self.query(x+prior)
        d=torch.matmul(q,self.keys(world).transpose(1,2))/(q.shape[-1]**.5)
        if entity_pad is not None:
            mp=torch.cat([torch.zeros_like(entity_pad[:,:1]),entity_pad],1)
            d=d.masked_fill(mp[:,None,:],-1e4)
        attn=torch.matmul(torch.softmax(d,-1),self.values(world))
        return self.residual(torch.cat((x,x*attn,x*pool,prior.expand_as(x)),dim=-1)).squeeze(-1)


class ReshadowV8Model(nn.Module):
    """Complete Reshadow V8 model with RuleEncoder, StateEncoder, PlanDecoder, Selector & Executor."""

    def __init__(self, cfg: Optional[V8ModelConfig] = None):
        super().__init__()
        self.cfg = cfg or V8ModelConfig()
        d = self.cfg.d_model

        self.rule_encoder = RuleEncoder(self.cfg)
        self.state_encoder = StateEncoder(self.cfg)
        self.plan_decoder = PlanDecoder(self.cfg)

        # Separate Selector head: s(I, P) (strictly trained ONLY on natural paired outcomes!)
        self.selector_head = nn.Sequential(
            nn.Linear(d * 2, d),
            nn.GELU(),
            nn.Linear(d, 1),
        )

        # Separate Executor pointer head: pi(a | I, P, cursor)
        self.action_proj = nn.Linear(LEGAL_ACTION_FEAT_DIM, d)
        self.cursor_proj = nn.Linear(4, d)
        self.exec_query = nn.Sequential(
            nn.Linear(d * 3, d),
            nn.GELU(),
            nn.Linear(d, d),
        )

        # After equality masking, the network orders two public legal pointers
        # itself. It cannot inspect the teacher's graph, cursor, or future menus.
        self.pair_left = nn.Linear(d, d)
        self.pair_right = nn.Linear(d, d)
        self.pair_context = nn.Linear(d, d)
        self.opening_query = nn.Sequential(nn.Linear(d,d), nn.GELU(), nn.Linear(d,d))

        self.interaction = PublicInteraction(d,self.cfg.interaction_width) if self.cfg.interaction_width else None

        # Per-model-version cached rule embeddings
        self._cached_rules_hash: Optional[str] = None
        self._cached_rule_embeds: Optional[torch.Tensor] = None

    def encode_rules(self, rule_bank: V8RuleBank, use_cache: bool = False) -> torch.Tensor:
        device = next(self.parameters()).device
        if use_cache and self._cached_rules_hash == rule_bank.rules_hash and self._cached_rule_embeds is not None:
            return self._cached_rule_embeds.to(device)
        embeds = self.rule_encoder(rule_bank.op_features.to(device), rule_bank.edge_bias.to(device))
        if use_cache:
            self._cached_rules_hash = rule_bank.rules_hash
            self._cached_rule_embeds = embeds.detach()
        return embeds

    def invalidate_rule_cache(self) -> None:
        self._cached_rules_hash = None
        self._cached_rule_embeds = None

    def score_plan(self, state_ctx: torch.Tensor, plan_ctx: torch.Tensor) -> torch.Tensor:
        """Computes scalar relative plan score s(I, P) in [-1, 1] scale."""
        return torch.tanh(self.selector_head(torch.cat([state_ctx, plan_ctx], dim=-1)).squeeze(-1))

    def public_actions(self, state_ctx: torch.Tensor, legal_action_feats: torch.Tensor,
                       legal_pad_mask: Optional[torch.Tensor] = None, with_pairs: bool = True,
                       global_vec=None,entity_feats=None,entity_pad_mask=None):
        a = self.action_proj(legal_action_feats)
        prior = torch.einsum("bd,bad->ba", self.opening_query(state_ctx), a) / (self.cfg.d_model ** 0.5)
        if self.interaction is not None:
            prior=prior+self.interaction(state_ctx,legal_action_feats,legal_pad_mask,global_vec,entity_feats,entity_pad_mask)
        if legal_pad_mask is not None:
            prior = prior.masked_fill(legal_pad_mask, -1e4)
        if not with_pairs:
            return prior, None
        # Avoid quadratic allocations on large pending choice sets. These never
        # supply a proposed main-action path. The legal action pointer is uncut.
        if a.shape[1] > 256:
            return prior, None
        first = torch.tanh(self.pair_left(a) + self.pair_context(state_ctx).unsqueeze(1))
        second = self.pair_right(a)
        score = torch.bmm(first, second.transpose(1, 2)) / (self.cfg.d_model ** 0.5)
        bad = torch.eye(a.shape[1], dtype=torch.bool, device=a.device).unsqueeze(0)
        if legal_pad_mask is not None:
            bad = bad | legal_pad_mask[:,None,:] | legal_pad_mask[:,:,None]
        return prior, score.masked_fill(bad,-1e4)

    def execute_policy_logits(
        self,
        state_ctx: torch.Tensor,
        plan_ctx: torch.Tensor,
        cursor_vec: torch.Tensor,
        legal_action_feats: torch.Tensor,
        legal_pad_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """Computes pointer logits pi(a | I, P, cursor) over engine legal actions."""
        c_emb = self.cursor_proj(cursor_vec)
        q = self.exec_query(torch.cat([state_ctx, plan_ctx, c_emb], dim=-1))  # [B, D]
        a_emb = self.action_proj(legal_action_feats)  # [B, N_act, D]
        logits = torch.einsum("bd,bad->ba", q, a_emb) / (self.cfg.d_model ** 0.5)
        if legal_pad_mask is not None:
            logits = logits.masked_fill(legal_pad_mask, -1e4)
        return logits

    def forward(
        self,
        rule_bank: V8RuleBank,
        global_vec: torch.Tensor,
        entity_feats: torch.Tensor,
        plan_node_feats: torch.Tensor,
        plan_op_indices: torch.Tensor,
        cursor_vec: torch.Tensor,
        legal_action_feats: torch.Tensor,
        plan_edge_feats: Optional[torch.Tensor] = None,
        competing_plan_node_feats: Optional[torch.Tensor] = None,
        competing_plan_op_indices: Optional[torch.Tensor] = None,
        competing_plan_edge_feats: Optional[torch.Tensor] = None,
        entity_pad_mask: Optional[torch.Tensor] = None,
        plan_pad_mask: Optional[torch.Tensor] = None,
        competing_plan_pad_mask: Optional[torch.Tensor] = None,
        legal_pad_mask: Optional[torch.Tensor] = None,
        prev_memory: Optional[torch.Tensor] = None,
        use_rule_cache: bool = False,
    ) -> Dict[str, torch.Tensor]:
        rule_embeds = self.encode_rules(rule_bank, use_cache=use_rule_cache)

        state_seq, next_memory = self.state_encoder(
            global_vec, entity_feats, entity_pad_mask=entity_pad_mask, prev_memory=prev_memory
        )
        state_ctx = state_seq[:, 0, :]

        state_pad_mask = None
        if entity_pad_mask is not None:
            prefix = torch.zeros(global_vec.shape[0], 2, dtype=torch.bool, device=global_vec.device)
            state_pad_mask = torch.cat([prefix, entity_pad_mask], dim=1)

        _, plan_ctx, provider_logits, conflict_logit = self.plan_decoder(
            plan_node_feats,
            plan_op_indices,
            rule_embeds,
            state_seq,
            plan_edge_feats=plan_edge_feats,
            plan_pad_mask=plan_pad_mask,
            state_pad_mask=state_pad_mask,
        )

        score_p = self.score_plan(state_ctx, plan_ctx)
        exec_logits = self.execute_policy_logits(
            state_ctx, plan_ctx, cursor_vec, legal_action_feats, legal_pad_mask=legal_pad_mask
        )

        opening, routes = self.public_actions(state_ctx, legal_action_feats, legal_pad_mask,
                                              with_pairs=self.training or competing_plan_node_feats is not None,
                                               global_vec=global_vec,entity_feats=entity_feats,entity_pad_mask=entity_pad_mask)
        out: Dict[str, torch.Tensor] = {
            "opening_logits": opening,
            "route_logits": routes,
            "score_p": score_p,
            "exec_logits": exec_logits,
            "provider_logits": provider_logits,
            "conflict_logit": conflict_logit,
            "next_memory": next_memory,
        }

        if competing_plan_node_feats is not None and competing_plan_op_indices is not None:
            _, comp_ctx, _, _ = self.plan_decoder(
                competing_plan_node_feats,
                competing_plan_op_indices,
                rule_embeds,
                state_seq,
                plan_edge_feats=competing_plan_edge_feats,
                plan_pad_mask=competing_plan_pad_mask,
                state_pad_mask=state_pad_mask,
            )
            out["score_q"] = self.score_plan(state_ctx, comp_ctx)

        return out

    @torch.no_grad()
    def zero_search_act(
        self,
        rule_bank: V8RuleBank,
        global_vec: torch.Tensor,
        entity_feats: torch.Tensor,
        plan_node_feats: torch.Tensor,
        plan_op_indices: torch.Tensor,
        cursor_vec: torch.Tensor,
        legal_action_feats: torch.Tensor,
        plan_edge_feats: Optional[torch.Tensor] = None,
        prev_memory: Optional[torch.Tensor] = None,
    ) -> Tuple[int, torch.Tensor, torch.Tensor]:
        """Zero-search student execution with persistent plan cursor & cached rule embeddings."""
        self.eval()
        out = self.forward(
            rule_bank=rule_bank,
            global_vec=global_vec.unsqueeze(0),
            entity_feats=entity_feats.unsqueeze(0),
            plan_node_feats=plan_node_feats.unsqueeze(0),
            plan_op_indices=plan_op_indices.unsqueeze(0),
            plan_edge_feats=None if plan_edge_feats is None else plan_edge_feats.unsqueeze(0),
            cursor_vec=cursor_vec.unsqueeze(0),
            legal_action_feats=legal_action_feats.unsqueeze(0),
            prev_memory=prev_memory,
            use_rule_cache=True,
        )
        probs = F.softmax(out["exec_logits"].squeeze(0), dim=-1)
        action_idx = int(torch.argmax(probs).item())
        return action_idx, probs, out["next_memory"]
