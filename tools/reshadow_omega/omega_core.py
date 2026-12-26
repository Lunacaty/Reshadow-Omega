import argparse
import copy
import json
import math
import mmap
import os
import queue
import socket
import struct
import threading
import time
from collections import OrderedDict
from typing import NamedTuple, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from gpu_timeslice import gpu_slice

MAX_TOKENS = 64
LEGACY_FEAT_DIM = 40
FEAT_DIM = 56
CEMETERY_FEATURE_START = 52
SV2_RULE_FEATURE_START = 53
SLOT_FEAT_START = 24
MAX_ACTIONS = 64
ACT_FEAT_DIM = 28
MATERIAL_MASK_START = 24


class CriticContext(NamedTuple):
    state_sum: torch.Tensor
    card_embeddings: torch.Tensor
    queries: torch.Tensor
    query_mask: torch.Tensor
    pub_wdl_logits: torch.Tensor
    slot_feats: Optional[torch.Tensor] = None

DEFAULT_D_MODEL = 256
DEFAULT_N_HEADS = 8
DEFAULT_N_LAYERS = 6
DEFAULT_ARCH_VERSION = 5
RNET_V5_MAGIC = b"RNETv220"
RNET_V5_KHEAD_MAGIC = b"RNETv221"
DEFAULT_POL_HEADS = 4
ACTION_REL_BITS = 5


def cuda_amp_dtype(device=None):
    # Older CUDA cards can emulate BF16 but cannot accelerate it with tensor cores.
    return torch.bfloat16 if torch.cuda.get_device_capability(device)[0] >= 8 else torch.float16


class OrderedRuleEncoder(nn.Module):
    """Encode the canonical executable rule sequence, including indentation and operand order."""

    def __init__(self, cards, width, field="orderedRules"):
        super().__init__()
        import hashlib
        import re

        rows = []
        for card in cards:
            if field not in card:
                raise ValueError(f"Semantic checkpoints need the {field} field in the AST bank")
            text = card[field] or ""
            words = list(text) if field == "ruleDescription" else re.findall(r"[^\S\n]+|\n|\w+|[^\w\s]", text)
            rows.append([1 + int.from_bytes(hashlib.blake2s(word.encode(), digest_size=4).digest(), "little") % 4095
                         for word in words])
        ids = torch.zeros((len(rows), max(1, max(map(len, rows)))), dtype=torch.long)
        for i, row in enumerate(rows):
            ids[i, :len(row)] = torch.tensor(row, dtype=torch.long)
        self.register_buffer("ids", ids, persistent=False)
        self.embedding = nn.Embedding(4096, 48, padding_idx=0)
        self.local = nn.Conv1d(48, 48, 5, padding=2)
        self.project = nn.Linear(96, width, bias=False)

    def forward(self):
        valid = self.ids.ne(0).unsqueeze(1)
        h = self.embedding(self.ids).transpose(1, 2)
        local = F.gelu(self.local(h)).masked_fill(~valid, 0.0)
        positions = torch.arange(1, self.ids.shape[1] + 1, device=h.device).view(1, 1, -1)
        lengths = valid.sum(dim=-1).clamp_min(1)
        mean = local.sum(dim=-1) / lengths
        ordered = (local * (positions / lengths.unsqueeze(-1))).sum(dim=-1) / lengths
        return self.project(torch.cat([mean, ordered], dim=-1))


class AstTransformerLayer(nn.Module):
    """V5 AST 编码器原生 SDPA 层：Pre-RMSNorm + QK-Norm + SDPA + GELU FFN，替代私有 _sa_block。"""
    def __init__(self, d_model: int, n_heads: int):
        super().__init__()
        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        self.norm1 = RMSNorm(d_model, eps=1e-5)
        self.qkv = nn.Linear(d_model, 3 * d_model)
        self.q_norm = RMSNorm(self.head_dim, eps=1e-5)
        self.k_norm = RMSNorm(self.head_dim, eps=1e-5)
        self.wo = nn.Linear(d_model, d_model)
        self.norm2 = RMSNorm(d_model, eps=1e-5)
        self.ff1 = nn.Linear(d_model, d_model * 2)
        self.ff2 = nn.Linear(d_model * 2, d_model)

    def forward(self, h: torch.Tensor, attn_mask: torch.Tensor) -> torch.Tensor:
        bsz, seq_len, d = h.shape
        q, k, v = self.qkv(self.norm1(h)).chunk(3, dim=-1)
        q = self.q_norm(q.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2))
        k = self.k_norm(k.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2))
        v = v.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2)
        out = F.scaled_dot_product_attention(q, k, v, attn_mask=attn_mask.to(q.dtype))
        out = out.transpose(1, 2).reshape(bsz, seq_len, d)
        h = h + self.wo(out)
        return h + self.ff2(F.gelu(self.ff1(self.norm2(h))))


class SymbolicAstEncoder(nn.Module):
    """
    支柱 I（V5）：长度分桶 + 原生 SDPA + QK-Norm 可执行符号 AST 树编码器 + Inverted Card-ID Dropout。
    """
    def __init__(self, ast_bank: dict, d_model: int = DEFAULT_D_MODEL, id_dropout: float = 0.25):
        super().__init__()
        self.d_model = d_model
        self.id_dropout = id_dropout
        vocab_size = max(ast_bank["tokenVocab"].values()) + 2
        cards = ast_bank["cards"]
        self.num_cards = len(cards)

        max_ast_len = max(max(len(c["tokens"]), 1) for c in cards)
        tok_dtype = torch.int16 if vocab_size <= 32767 else torch.int32
        tok_ids = torch.zeros((self.num_cards, max_ast_len), dtype=tok_dtype)
        depths = torch.zeros((self.num_cards, max_ast_len), dtype=torch.uint8)
        num_vals = torch.zeros((self.num_cards, max_ast_len, 2), dtype=torch.float32)
        ast_pad = torch.ones((self.num_cards, max_ast_len), dtype=torch.bool)
        card_meta = torch.zeros((self.num_cards, 17), dtype=torch.float32)
        self._ast_tokens = [card["tokens"] for card in cards]
        self._ast_lengths = [len(card["tokens"]) for card in cards]
        self.register_buffer("ast_parent_mode", torch.tensor(0, dtype=torch.uint8))
        for i, c in enumerate(cards):
            c_idx = max(0, min(7, int(c["clanIdx"])))
            k_idx = max(0, min(4, int(c["kindIdx"])))
            card_meta[i, c_idx] = 1.0
            card_meta[i, 8 + k_idx] = 1.0
            card_meta[i, 13] = c["baseCost"] / 10.0
            card_meta[i, 14] = c["baseAtk"] / 10.0
            card_meta[i, 15] = c["baseLife"] / 10.0
            card_meta[i, 16] = 1.0 if c["isToken"] else 0.0
            for t_idx, tk in enumerate(c["tokens"]):
                tok_ids[i, t_idx] = tk["typeId"]
                depths[i, t_idx] = min(max(tk["depth"], 0), 15)
                v_raw = float(tk["value"])
                num_vals[i, t_idx, 0] = math.copysign(math.log1p(abs(v_raw)), v_raw) / 3.5 if v_raw != 0.0 else 0.0
                num_vals[i, t_idx, 1] = 1.0 if v_raw != 0.0 else 0.0
                ast_pad[i, t_idx] = False

        self.register_buffer("tok_ids", tok_ids)
        self.register_buffer("depths", depths)
        self.register_buffer("num_vals", num_vals)
        self.register_buffer("ast_pad", ast_pad)
        self.register_buffer("card_meta", card_meta)
        self.register_buffer("tree_edge_type", None, persistent=False)
        self.register_buffer("tree_rel_depth", None, persistent=False)
        self.register_buffer("suppress_rules", None, persistent=False)
        self.configure_ast_parents(bool(ast_bank.get("explicitAstParents", True)))

        self.tok_emb = nn.Embedding(vocab_size, d_model, padding_idx=0)
        self.depth_emb = nn.Embedding(16, d_model)
        # 265.md §3.1.1：统一嵌入初始化尺度，避免默认 std=1.0 淹没 val_proj；保留 padding_idx=0 为零
        nn.init.normal_(self.tok_emb.weight, std=0.05)
        self.tok_emb.weight.data[0].zero_()
        nn.init.normal_(self.depth_emb.weight, std=0.05)
        self.val_proj = nn.Linear(2, d_model)
        self.meta_proj = nn.Linear(17, d_model)

        # V5 有向树结构注意力（6 类有向边：0=无关, 1=父->子, 2=子->父, 3=左兄弟, 4=右兄弟, 5=自环）
        self.ast_nhead = 4 if d_model % 4 == 0 else 2
        self.tree_rel_depth_bias = nn.Embedding(31, self.ast_nhead)
        self.tree_edge_bias = nn.Embedding(6, self.ast_nhead)
        self.tree_rel_position_bias = nn.Embedding(33, self.ast_nhead)
        nn.init.zeros_(self.tree_rel_depth_bias.weight)
        nn.init.zeros_(self.tree_edge_bias.weight)
        nn.init.zeros_(self.tree_rel_position_bias.weight)
        self.deep_tree_bias_scale = nn.Parameter(torch.ones(2, self.ast_nhead))
        self.meta_root_bias = nn.Parameter(torch.zeros(2, self.ast_nhead))
        self.ast_pool_norm = RMSNorm(d_model, eps=1e-5)
        self.ast_pool_queries = nn.Parameter(torch.randn(4, d_model) * 0.25)
        self.ast_pool_proj = nn.Linear(4 * d_model, d_model)

        self.ast_layers = nn.ModuleList([AstTransformerLayer(d_model, self.ast_nhead) for _ in range(2)])
        self.ast_norm = RMSNorm(d_model, eps=1e-5)
        self.id_residual = nn.Parameter(torch.zeros(self.num_cards, d_model))
        nn.init.normal_(self.id_residual, mean=0.0, std=0.02)
        self.full_norm = RMSNorm(d_model, eps=1e-5)
        mode = ast_bank.get("semanticMode", "legacy")
        self.only_identity = mode == "id"
        self.text = mode == "text"
        self.ordered = OrderedRuleEncoder(cards, d_model, "ruleDescription" if self.text else "orderedRules") \
            if mode in ("text", "ordered") else None
        pos = torch.arange(self.depths.shape[1], dtype=torch.long)
        self.register_buffer("rel_pos_dist", ((pos[:, None] - pos[None, :]).clamp(-16, 16) + 16).to(torch.uint8), persistent=False)
        self._refresh_pad_cache()

    def _refresh_pad_cache(self):
        # 静态按 AST 长度分桶：白板卡 (len=0) 完全跳过 Transformer，并预注册设备缓冲消除每步 CPU->GPU 拷贝
        buckets = []
        bounds = (16, 32, 64, 10**9)
        prev = 0
        dev = self.depths.device
        for hi in bounds:
            idxs = [i for i, ln in enumerate(self._ast_lengths) if prev < ln <= hi]
            if idxs:
                max_ln = max(self._ast_lengths[i] for i in idxs)
                buf_name = f"_bucket_idx_{len(buckets)}"
                self.register_buffer(buf_name, torch.tensor(idxs, dtype=torch.long, device=dev), persistent=False)
                buckets.append((buf_name, max_ln))
            prev = hi
        self._bucket_specs = buckets

    def configure_ast_parents(self, explicit):
        if self.tree_edge_type is not None and bool(self.ast_parent_mode.item()) == explicit:
            return
        self.ast_parent_mode.fill_(int(explicit))
        width = self.depths.shape[1]
        edges = torch.zeros((self.num_cards, width, width), dtype=torch.uint8)
        rel_depth = torch.full_like(edges, 15)
        for card, tokens in enumerate(self._ast_tokens):
            last_at_depth = {}
            parents = []
            depths = []
            for index, token in enumerate(tokens):
                depth = token["depth"] if explicit else min(max(token["depth"], 0), 15)
                parent = token.get("parentIdx", last_at_depth.get(depth - 1, -1)) if explicit else last_at_depth.get(depth - 1, -1)
                if parent == index and (depth == 0 or index == 0):
                    parent = -1
                if parent < -1 or parent >= index:
                    raise ValueError(f"Invalid AST parent index {parent} for node {index} on card {card}")
                parents.append(parent)
                depths.append(depth)
                last_at_depth[depth] = index
            if not parents:
                continue
            indices = torch.arange(len(parents))
            parent_ids = torch.tensor(parents)
            depth_ids = torch.tensor(depths)
            p_to_c = parent_ids[None, :] == indices[:, None]
            c_to_p = parent_ids[:, None] == indices[None, :]
            same_p = parent_ids[:, None] == parent_ids[None, :]
            left_sib = same_p & (indices[None, :] < indices[:, None])
            right_sib = same_p & (indices[None, :] > indices[:, None])
            self_loop = indices[:, None] == indices[None, :]
            size = len(parents)
            e_mat = torch.zeros((size, size), dtype=torch.uint8)
            e_mat = torch.where(right_sib, 4, e_mat)
            e_mat = torch.where(left_sib, 3, e_mat)
            e_mat = torch.where(c_to_p, 2, e_mat)
            e_mat = torch.where(p_to_c, 1, e_mat)
            e_mat = torch.where(self_loop, 5, e_mat)
            edges[card, :size, :size] = e_mat
            rel_depth[card, :size, :size] = (depth_ids[:, None] - depth_ids + 15).clamp(0, 30).to(torch.uint8)
        self.tree_edge_type = edges.to(self.depths.device)
        self.tree_rel_depth = rel_depth.to(self.depths.device)

    def _encode_ast_bucket(self, idx_t: torch.Tensor, t_len: int, sem_b: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        # 265.md §3.3.10：桶内改用 int32（nn.Embedding 原生支持），在保留 uint8 静态显存压缩的同时砍半临时索引带宽
        tok_b = self.tok_ids[idx_t, :t_len].int()
        dep_b = self.depths[idx_t, :t_len].int()
        val_b = self.num_vals[idx_t, :t_len]
        pad_b = self.ast_pad[idx_t, :t_len]
        edge_b = self.tree_edge_type[idx_t, :t_len, :t_len].int()
        rdep_b = self.tree_rel_depth[idx_t, :t_len, :t_len].int()

        h = self.tok_emb(tok_b) + self.depth_emb(dep_b) + self.val_proj(val_b)
        c_cnt, _, d_dim = h.shape
        tree_bias = (self.tree_rel_depth_bias(rdep_b) + self.tree_edge_bias(edge_b)).permute(0, 3, 1, 2)
        pos_bias = self.tree_rel_position_bias(self.rel_pos_dist[:t_len, :t_len].int()).permute(2, 0, 1)
        deep_bias = tree_bias + pos_bias
        full_pad = F.pad(pad_b, (1, 0), value=False)
        h = torch.cat((sem_b.unsqueeze(1), h), dim=1)
        for li, layer in enumerate(self.ast_layers):
            layer_bias = deep_bias * self.deep_tree_bias_scale[li][None, :, None, None]
            padded_bias = F.pad(layer_bias, (1, 0, 1, 0))
            padded_bias[:, :, 0, 1:] = padded_bias[:, :, 0, 1:] + self.meta_root_bias[0][None, :, None]
            padded_bias[:, :, 1:, 0] = padded_bias[:, :, 1:, 0] + self.meta_root_bias[1][None, :, None]
            padded_bias = padded_bias.masked_fill(full_pad[:, None, None, :], float("-inf"))
            h = layer(h, padded_bias)
        meta_out = h[:, 0]
        h = self.ast_pool_norm(h[:, 1:])

        with torch.amp.autocast(device_type=h.device.type, enabled=False):
            pool_scores = torch.matmul(self.ast_pool_queries.unsqueeze(0).float(), h.float().transpose(-2, -1)) * (d_dim ** -0.5)
            pool_scores = pool_scores.masked_fill(pad_b.unsqueeze(1), -1e9)
            pool_w = F.softmax(pool_scores, dim=-1).masked_fill(pad_b.unsqueeze(1), 0.0).to(h.dtype)
        pooled_q = torch.matmul(pool_w, h).reshape(c_cnt, 4 * d_dim)
        rules = self.ast_pool_proj(pooled_q)
        return meta_out, rules

    def compute_card_tables(
        self,
        training_mode: bool = False,
        zero_shot_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        semantic = self.meta_proj(self.card_meta)
        if not (self.only_identity or self.text):
            meta_updates = semantic.clone()
            rules_all = torch.zeros_like(semantic)
            for buf_name, t_len in self._bucket_specs:
                idx_t = getattr(self, buf_name)
                m_out, r_out = self._encode_ast_bucket(idx_t, t_len, semantic[idx_t])
                meta_updates[idx_t] = m_out.to(meta_updates.dtype)
                rules_all[idx_t] = r_out.to(rules_all.dtype)
            if self.suppress_rules is not None:
                sup = self.suppress_rules.unsqueeze(1)
                rules_all = rules_all.masked_fill(sup, 0.0)
                meta_updates = torch.where(sup, semantic, meta_updates)
            semantic = meta_updates + rules_all
        if self.ordered is not None:
            rules = self.ordered()
            if self.suppress_rules is not None:
                rules = rules.masked_fill(self.suppress_rules.unsqueeze(1), 0.0)
            semantic = semantic + rules
        ast_only = self.ast_norm(semantic)

        res = self.id_residual
        if zero_shot_mask is not None:
            zs = zero_shot_mask.to(device=res.device)
            res = res * (~zs).to(res.dtype).unsqueeze(-1)
        if training_mode and self.id_dropout > 0:
            keep_mask = (torch.rand((self.num_cards, 1), device=ast_only.device) >= self.id_dropout).to(res.dtype)
            res = res * (keep_mask / (1.0 - self.id_dropout))
        full_emb = self.full_norm(ast_only + res)
        return ast_only, full_emb


class RMSNorm(nn.Module):
    """V5 融合均方根归一化（优先走 PyTorch 原生融合 F.rms_norm，与 C# NativeSimdInferencer 逐算子对齐）。"""
    def __init__(self, d_model: int, eps: float = 1e-5):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(d_model))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if hasattr(F, "rms_norm"):
            w = self.weight if self.weight.dtype == x.dtype else self.weight.to(x.dtype)
            return F.rms_norm(x, (x.shape[-1],), w, self.eps)
        x_f = x.float()
        rms = torch.rsqrt(x_f.pow(2).mean(dim=-1, keepdim=True) + self.eps)
        return (x_f * rms * self.weight.float()).to(x.dtype)


class V2TransformerBlock(nn.Module):
    """V3 现代化主干块：Conditioned Pre-RMSNorm (AdaLN) + Attention QK-Norm + SwiGLU FFN。"""
    def __init__(self, d_model: int, n_heads: int, n_layers: int = DEFAULT_N_LAYERS):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        self.ffn_dim = ((d_model * 8 // 3 + 31) // 32) * 32
        self.ln1 = RMSNorm(d_model, eps=1e-5)
        self.qkv = nn.Linear(d_model, 3 * d_model)
        self.q_norm = RMSNorm(self.head_dim, eps=1e-5)
        self.k_norm = RMSNorm(self.head_dim, eps=1e-5)
        self.wo = nn.Linear(d_model, d_model)
        self.ln2 = RMSNorm(d_model, eps=1e-5)
        self.ffn_gate = nn.Linear(d_model, self.ffn_dim)
        self.ffn_up = nn.Linear(d_model, self.ffn_dim)
        self.ffn_down = nn.Linear(self.ffn_dim, d_model)
        res_scale = (2.0 * max(1, int(n_layers))) ** -0.5
        with torch.no_grad():
            self.wo.weight.mul_(res_scale)
            self.ffn_down.weight.mul_(res_scale)
        # 234.md P0-1：零初始化 Conditioned RMSNorm（按职业 + 阶段调制 ln1/ln2 仿射缩放，推理零逐 token 开销）
        self.ada_proj = nn.Linear(d_model, 2 * d_model)
        nn.init.zeros_(self.ada_proj.weight)
        nn.init.zeros_(self.ada_proj.bias)

    def forward(self, x: torch.Tensor, pad_mask: torch.Tensor, cond: Optional[torch.Tensor] = None,
                relation_bias: Optional[torch.Tensor] = None) -> torch.Tensor:
        bsz, seq_len, d = x.shape
        if cond is not None:
            dg1, dg2 = self.ada_proj(cond).chunk(2, dim=-1)
            n1 = self.ln1(x) * (1.0 + dg1.unsqueeze(1))
        else:
            dg2 = None
            n1 = self.ln1(x)
        qkv = self.qkv(n1)
        q, k, v = qkv.chunk(3, dim=-1)
        q = self.q_norm(q.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2))
        k = self.k_norm(k.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2))
        v = v.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2)

        valid = ~pad_mask[:, None, None, :]
        attn_mask = valid if relation_bias is None else (
            relation_bias if relation_bias.dtype == q.dtype else relation_bias.to(q.dtype)
        )
        out = F.scaled_dot_product_attention(q, k, v, attn_mask=attn_mask)
        out = out.masked_fill(pad_mask[:, None, :, None], 0.0).transpose(1, 2).reshape(bsz, seq_len, d)
        x = x + self.wo(out)

        n2 = self.ln2(x)
        if dg2 is not None:
            n2 = n2 * (1.0 + dg2.unsqueeze(1))
        ffn = self.ffn_down(F.silu(self.ffn_gate(n2)) * self.ffn_up(n2))
        return x + ffn


class DeckAttentionPool(nn.Module):
    """多头查询注意力池化卡组编码器：突出终端/检索/核心组件，避免简单平均池化稀释关键牌。"""
    def __init__(self, d_model: int, n_queries: int = 4, state_conditioned: bool = False):
        super().__init__()
        self.n_queries = n_queries
        self.queries = nn.Parameter(torch.randn(n_queries, d_model) * 0.02)
        self.q_cond = nn.Linear(FEAT_DIM, n_queries * d_model, bias=False) if state_conditioned else None
        if self.q_cond is not None:
            nn.init.normal_(self.q_cond.weight, std=0.02)
        self.out_proj = nn.Linear(n_queries * d_model, d_model)

    def forward(self, own_deck_bag: torch.Tensor, card_emb: torch.Tensor, cls_feat=None) -> torch.Tensor:
        # own_deck_bag: [B, C] copies, card_emb: [C, D]
        present = own_deck_bag > 0.0
        has_any = present.any(dim=-1, keepdim=True)
        # [Q, C]
        if self.q_cond is None:
            logits = (self.queries @ card_emb.t()).unsqueeze(0)
        else:
            queries = self.queries + self.q_cond(cls_feat).reshape(-1, self.n_queries, card_emb.shape[-1])
            logits = queries @ card_emb.t()
        logits = logits / math.sqrt(card_emb.shape[-1])
        # [B, Q, C]
        copy_bias = torch.log1p(own_deck_bag.clamp_min(0.0)).unsqueeze(1)
        with torch.amp.autocast(device_type=own_deck_bag.device.type, enabled=False):
            scores = logits.float() + copy_bias.float()
            scores = scores.masked_fill(~present.unsqueeze(1), -1e9)
            weights = F.softmax(scores, dim=-1).masked_fill(~present.unsqueeze(1), 0.0)
        pooled = torch.matmul(weights.to(card_emb.dtype), card_emb)  # [B, Q, D]
        out = self.out_proj(pooled.reshape(own_deck_bag.shape[0], -1))
        return torch.where(has_any, out, torch.zeros_like(out))


class ActionSetAttention(nn.Module):
    """动作间轻量自注意力层：让同回合合法动作在打分前彼此可见（出牌顺序、费用规划、先过牌再操作）。"""
    def __init__(self, d_model: int, n_heads: int = 4):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads if d_model % n_heads == 0 else 2
        self.head_dim = d_model // self.n_heads
        self.norm = RMSNorm(d_model, eps=1e-5)
        self.qkv = nn.Linear(d_model, 3 * d_model)
        self.q_norm = RMSNorm(self.head_dim, eps=1e-5)
        self.k_norm = RMSNorm(self.head_dim, eps=1e-5)
        self.wo = nn.Linear(d_model, d_model)
        with torch.no_grad():
            self.wo.weight.mul_(0.5)
        self.gate = nn.Parameter(torch.tensor(1.0))

    def forward(
        self,
        h: torch.Tensor,
        legal_mask: torch.Tensor,
        attn_bias: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        bsz, act_len, d = h.shape
        n = self.norm(h)
        q, k, v = self.qkv(n).chunk(3, dim=-1)
        q = self.q_norm(q.view(bsz, act_len, self.n_heads, self.head_dim).transpose(1, 2))
        k = self.k_norm(k.view(bsz, act_len, self.n_heads, self.head_dim).transpose(1, 2))
        v = v.view(bsz, act_len, self.n_heads, self.head_dim).transpose(1, 2)
        has_legal = legal_mask.any(dim=-1, keepdim=True)
        safe_mask = torch.where(has_legal, legal_mask, torch.ones_like(legal_mask))
        if attn_bias is not None:
            attn_mask = attn_bias.to(q.dtype).masked_fill(~safe_mask[:, None, None, :], float("-inf"))
        else:
            attn_mask = safe_mask[:, None, None, :]
        out = F.scaled_dot_product_attention(q, k, v, attn_mask=attn_mask)
        out = out.masked_fill(~legal_mask[:, None, :, None], 0.0).transpose(1, 2).reshape(bsz, act_len, d)
        return h + self.gate * self.wo(out)


class ActionSetBlock(ActionSetAttention):
    """V5 动作集合注意力块：宽 FFN (D) + 5-bit (32项 LUT) 双向动作关系偏置 + 硬空指针。"""
    def __init__(self, d_model: int, with_null_pointers: bool = True):
        super().__init__(d_model)
        width = d_model
        self.null_src = nn.Parameter(torch.zeros(d_model)) if with_null_pointers else None
        self.null_dst = nn.Parameter(torch.zeros(d_model)) if with_null_pointers else None
        self.action_rel_bias = nn.Parameter(torch.zeros(ACTION_REL_BITS, self.n_heads))
        bits = torch.tensor([[(i >> b) & 1 for b in range(ACTION_REL_BITS)] for i in range(1 << ACTION_REL_BITS)], dtype=torch.float32)
        self.register_buffer("_action_rel_bits", bits, persistent=False)
        self.ffn_norm = RMSNorm(d_model, eps=1e-5)
        self.ffn_gate = nn.Linear(d_model, width)
        self.ffn_up = nn.Linear(d_model, width)
        self.ffn_down = nn.Linear(width, d_model)
        with torch.no_grad():
            self.ffn_down.weight.mul_(0.5)
        self.ffn_scale = nn.Parameter(torch.tensor(1.0))

    def pointers(self, source, destination, source_index, destination_index, hard_null=True, explicit_destination=None):
        missing_src = (source_index == 0).unsqueeze(-1)
        missing_dst = destination_index == 0
        if explicit_destination is not None:
            missing_dst = missing_dst & ~explicit_destination
        missing_dst = missing_dst.unsqueeze(-1)
        source = torch.where(missing_src, self.null_src.to(source.dtype), source)
        destination = torch.where(missing_dst, self.null_dst.to(destination.dtype), destination)
        pair_weight = torch.where(missing_src | missing_dst, source.new_zeros(()), source.new_ones(()))
        return source, destination, pair_weight

    @staticmethod
    def compute_relation_key(
        act_kinds: torch.Tensor,
        act_src: torch.Tensor,
        act_dst: torch.Tensor,
        explicit_dst: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        src_pos = act_src > 0
        dst_pos = (act_dst > 0) if explicit_dst is None else ((act_dst > 0) | explicit_dst)
        return (
            (src_pos[:, :, None] & src_pos[:, None, :] & (act_src[:, :, None] == act_src[:, None, :])).to(torch.uint8)
            | ((dst_pos[:, :, None] & dst_pos[:, None, :] & (act_dst[:, :, None] == act_dst[:, None, :])).to(torch.uint8) << 1)
            | ((act_kinds[:, :, None] == act_kinds[:, None, :]).to(torch.uint8) << 2)
            | ((src_pos[:, :, None] & dst_pos[:, None, :] & (act_src[:, :, None] == act_dst[:, None, :])).to(torch.uint8) << 3)
            | ((dst_pos[:, :, None] & src_pos[:, None, :] & (act_dst[:, :, None] == act_src[:, None, :])).to(torch.uint8) << 4)
        )

    def _action_relation_bias(
        self,
        rel_key: torch.Tensor,
        dtype: torch.dtype,
    ) -> torch.Tensor:
        lut = self._action_rel_bits.to(dtype) @ self.action_rel_bias.to(dtype)  # [32, H]
        key_idx = rel_key if rel_key.dtype in (torch.int32, torch.int64) else rel_key.int()
        return F.embedding(key_idx, lut).permute(0, 3, 1, 2).contiguous()

    def forward(
        self,
        h: torch.Tensor,
        legal_mask: torch.Tensor,
        act_kinds: Optional[torch.Tensor] = None,
        act_src: Optional[torch.Tensor] = None,
        act_dst: Optional[torch.Tensor] = None,
        rel_key: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        attn_bias = None
        if rel_key is not None or (act_kinds is not None and act_src is not None and act_dst is not None):
            attn_dtype = torch.get_autocast_dtype(h.device.type) if torch.is_autocast_enabled(h.device.type) else h.dtype
            key = rel_key if rel_key is not None else self.compute_relation_key(act_kinds, act_src, act_dst)
            attn_bias = self._action_relation_bias(key, attn_dtype)
        h = super().forward(h, legal_mask, attn_bias=attn_bias)
        norm = self.ffn_norm(h)
        return h + self.ffn_scale * self.ffn_down(F.silu(self.ffn_gate(norm)) * self.ffn_up(norm))


def smoothed_wdl_cross_entropy(logits, labels):
    labels = labels.clamp(0, 2).long()
    logp = F.log_softmax(logits.float(), dim=-1)
    chosen = logp.gather(-1, labels.unsqueeze(-1)).squeeze(-1)
    opposite = logp.gather(-1, (2 - labels).unsqueeze(-1)).squeeze(-1)
    # 265.md §3.1.4：平局标签（label==1）采用对称平滑 0.98*logp[1] + 0.01*logp[0] + 0.01*logp[2]，保持期望胜率为 0
    draw_sym = 0.5 * (logp[..., 0] + logp[..., 2])
    smooth_other = torch.where(labels == 1, draw_sym, opposite)
    return -(.98 * chosen + .02 * smooth_other)


def hl_gauss_targets(values: torch.Tensor, vmin: float = -1.5, vmax: float = 1.5, num_bins: int = 15, sigma_ratio: float = 0.75) -> torch.Tensor:
    """将连续标量目标映射为 HL-Gauss 软分布目标（强制 FP32 避免 FP16 下 1e-7 下溢成 0/0 NaN）。"""
    v_f = values.float()
    edges = torch.linspace(vmin, vmax, num_bins + 1, device=v_f.device, dtype=torch.float32)
    sigma = ((vmax - vmin) / num_bins) * sigma_ratio
    v = v_f.clamp(vmin, vmax).unsqueeze(-1)
    cdf = 0.5 * (1.0 + torch.erf((edges.unsqueeze(0) - v) / (sigma * math.sqrt(2.0))))
    probs = (cdf[..., 1:] - cdf[..., :-1]).clamp_min(1e-7)
    return probs / probs.sum(dim=-1, keepdim=True)


class ReshadowOmegaModel(nn.Module):
    """
    Omega V5 (RNETv220) 统一模型：
    - 支柱 I: 长度分桶 + 原生 SDPA + QK-Norm Deep Tree-Aware SymbolicAstEncoder
    - 支柱 II: OpponentBeliefNet V5 (低秩原型 + 严格有界梯度 STE 槽位容量投影 + 独立风险特征)
    - 支柱 III: 6 层 256d AdaLN / 每层独立实体关系偏置 Transformer 主干 + 3-Token 状态读出 (CLS+BEL+DECK)
    - 支柱 IV: 2 层宽 FFN 双向关系 ActionSetBlock + act_in_norm + 30*tanh 软截断 + 残差化特权 Critic
    """
    def __init__(
        self,
        ast_bank: dict,
        d_model: int = DEFAULT_D_MODEL,
        n_heads: int = DEFAULT_N_HEADS,
        n_layers: int = DEFAULT_N_LAYERS,
        arch_version: int = DEFAULT_ARCH_VERSION,
        pol_heads: int = DEFAULT_POL_HEADS,
    ):
        super().__init__()
        if arch_version < 2:
            raise ValueError("Legacy V1 architecture has been removed; ReshadowOmegaModel is V5-only (RNETv220).")
        self.d_model = d_model
        self.n_heads = n_heads
        self.n_layers = n_layers
        self.pol_heads = max(1, int(pol_heads))
        self.arch_version = 5
        self.omega_v4 = True
        self.omega_v5 = True
        self.sv2_rule_features = True
        self.clan_deck_context = True
        self.slot_capacity = True
        self.register_buffer("omega_v5_mode", torch.tensor(True))
        self.ast_enc = SymbolicAstEncoder(ast_bank, d_model=d_model)
        num_cards = self.ast_enc.num_cards
        self.num_cards = num_cards

        self.feat_proj = nn.Linear(FEAT_DIM, d_model)
        self.zone_emb = nn.Embedding(16, d_model)
        self.clan_emb = nn.Embedding(8, d_model)
        nn.init.normal_(self.zone_emb.weight, std=0.05)
        nn.init.normal_(self.clan_emb.weight, std=0.05)

        card_is_token = torch.zeros(num_cards, dtype=torch.bool)
        card_clan_idx = torch.zeros(num_cards, dtype=torch.long)
        for _i, _c in enumerate(ast_bank.get("cards", [])):
            card_is_token[_i] = bool(_c.get("isToken", False))
            card_clan_idx[_i] = int(_c.get("clanIdx", 0))
        self.register_buffer("card_is_token", card_is_token, persistent=False)
        self.register_buffer("card_clan_idx", card_clan_idx, persistent=False)

        # OpponentBeliefNet V5
        self.bel_obs = nn.Linear(num_cards, d_model)
        self.bel_hid = nn.Linear(2 * d_model, d_model)
        self.bel_deck = nn.Linear(d_model, num_cards)
        nn.init.constant_(self.bel_deck.bias, -2.30)
        proj_mask = torch.ones((1, MAX_TOKENS, FEAT_DIM), dtype=torch.float32)
        proj_mask[:, 0, CEMETERY_FEATURE_START:] = 0.0
        self.register_buffer("_proj_feat_mask", proj_mask, persistent=False)
        feat_zero_mask = proj_mask.clone()
        feat_zero_mask[:, :, 0] = 0.0
        self.register_buffer("_feat_input_mask", feat_zero_mask, persistent=False)
        tok_seq = torch.arange(MAX_TOKENS, dtype=torch.long)
        self.register_buffer("_mat_word_idx", tok_seq // 22, persistent=False)
        self.register_buffer("_mat_bit_idx", tok_seq % 22, persistent=False)
        prototypes = 8 * 4
        self.bel_prototype_gate = nn.Linear(d_model, prototypes)
        self.bel_prototypes = nn.Linear(prototypes, num_cards, bias=False)
        self.bel_slot_risk = nn.Linear(3, d_model)
        self.bel_ctx_out = nn.Linear(d_model, d_model, bias=False)
        nn.init.normal_(self.bel_ctx_out.weight, std=0.02)
        # 263.md 3.2：仅在前 2 层注入连续布局 [rel_layers, B, H, S, S] 实体关系偏置，后 4 层走纯布尔 FlashAttention2
        self.rel_layers = min(2, n_layers)
        self.entity_relation = nn.Embedding(16, self.rel_layers * n_heads)
        nn.init.zeros_(self.entity_relation.weight)
        self.register_buffer("entity_eye", torch.eye(MAX_TOKENS, dtype=torch.bool), persistent=False)
        # Phase 0 去先验：清零硬编码启发式 card_threat，保持 RNETv220 二进制布局兼容
        self.register_buffer("card_threat", torch.zeros(len(ast_bank["cards"]), dtype=torch.float32), persistent=False)
        self.bel_history_proj = nn.Linear(d_model, d_model, bias=False)
        nn.init.normal_(self.bel_history_proj.weight, std=0.02)
        self.bel_card_query = nn.Linear(d_model, d_model, bias=False)
        nn.init.normal_(self.bel_card_query.weight, std=0.02)
        self.slot_feat_dim = LEGACY_FEAT_DIM - SLOT_FEAT_START
        self.bel_slot_feat = nn.Linear(self.slot_feat_dim, d_model)
        self.bel_slot_query = nn.Linear(d_model, d_model)
        self.bel_sem_proj = nn.Linear(d_model, d_model)
        self.bel_ctx_proj = nn.Linear(FEAT_DIM, d_model)
        self.cond_proj = nn.Linear(FEAT_DIM, d_model)
        self.deck_pool = DeckAttentionPool(d_model, n_queries=4, state_conditioned=True)
        self.blocks = nn.ModuleList([V2TransformerBlock(d_model, n_heads, n_layers=n_layers) for _ in range(n_layers)])
        self.final_ln = RMSNorm(d_model, eps=1e-5)
        self.action_blocks = nn.ModuleList([
            ActionSetBlock(d_model, with_null_pointers=True),
            ActionSetBlock(d_model, with_null_pointers=False),
        ])

        # Pointer + Tactical Edge Policy Head (V5: 3-token ctx + act_in_norm + 2-layer ActionSetBlock)
        self.src_proj = nn.Linear(d_model, d_model)
        self.dst_proj = nn.Linear(d_model, d_model)
        self.ctx_proj = nn.Linear(3 * d_model, d_model)
        self.act_feat_proj = nn.Linear(ACT_FEAT_DIM, d_model)
        self.kind_emb = nn.Embedding(16, d_model)
        nn.init.normal_(self.kind_emb.weight, std=0.05)
        self.act_in_norm = RMSNorm(d_model, eps=1e-5)
        self.pol_hid = nn.Linear(d_model, d_model // 2)
        self.pol_out = nn.Linear(d_model // 2, self.pol_heads)
        nn.init.normal_(self.pol_out.weight, std=0.05)
        nn.init.zeros_(self.pol_out.bias)
        self.register_buffer("pol_prior_weight", torch.zeros(self.pol_heads, d_model // 2, dtype=torch.float32))
        self.pol_member_rank = 32
        self.wdl_member_dim = 64
        if self.pol_heads > 1:
            self.pol_member_w1 = nn.Parameter(torch.empty(self.pol_heads, d_model // 2, self.pol_member_rank))
            nn.init.normal_(self.pol_member_w1, std=0.05)
            self.pol_member_w2 = nn.Parameter(torch.zeros(self.pol_heads, self.pol_member_rank, d_model // 2))
        else:
            self.pol_member_w1 = None
            self.pol_member_w2 = None
        self.wdl_dropout = 0.0
        self.bi_scale = nn.Parameter(torch.zeros(d_model))

        # WDL Value Head (V5: 读出 CLS + OPP_BELIEF_CTX + MY_DECK_CTX = 3*D)
        self.wdl_hid = nn.Linear(3 * d_model, d_model)
        self.wdl_out = nn.Linear(d_model, 3)
        if self.pol_heads > 1:
            self.wdl_member_w1 = nn.Parameter(torch.empty(self.pol_heads, 3 * d_model, self.wdl_member_dim))
            nn.init.normal_(self.wdl_member_w1, std=0.05)
            self.wdl_member_b1 = nn.Parameter(torch.zeros(self.pol_heads, self.wdl_member_dim))
            self.wdl_member_w2 = nn.Parameter(torch.zeros(self.pol_heads, self.wdl_member_dim, 3))
            self.wdl_member_b2 = nn.Parameter(torch.zeros(self.pol_heads, 3))
            self.register_buffer("wdl_prior_w1", torch.zeros(self.pol_heads, 3 * d_model, 32, dtype=torch.float32))
            self.register_buffer("wdl_prior_w2", torch.zeros(self.pol_heads, 32, 3, dtype=torch.float32))
        else:
            self.wdl_member_w1 = None
            self.wdl_member_b1 = None
            self.wdl_member_w2 = None
            self.wdl_member_b2 = None
            self.register_buffer("wdl_prior_w1", torch.zeros(1, 3 * d_model, 32, dtype=torch.float32))
            self.register_buffer("wdl_prior_w2", torch.zeros(1, 32, 3, dtype=torch.float32))

        # 训练期辅助头（导出 RNETv220 时完全裁剪，推理零开销）
        self.aux_head = nn.Sequential(
            nn.Linear(3 * d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 4),
        )
        self.transition_head = nn.Sequential(nn.Linear(d_model, d_model // 2), nn.SiLU(), nn.Linear(d_model // 2, 4))
        # V5 残差化特权 Critic：独立 DeckAttentionPool + 动态暗手槽特征投影 + kv_norm + 零初始化残差输出
        self.priv_deck_pool = DeckAttentionPool(d_model, n_queries=4, state_conditioned=False)
        self.priv_slot_proj = nn.Linear(self.slot_feat_dim, d_model, bias=False)
        nn.init.normal_(self.priv_slot_proj.weight, std=0.02)
        self.priv_kv_norm = RMSNorm(d_model, eps=1e-5)
        self.priv_cross_attn = nn.MultiheadAttention(d_model, num_heads=max(1, min(4, n_heads)), batch_first=True)
        self.priv_query_pool = nn.Linear(d_model, 1, bias=False)
        nn.init.zeros_(self.priv_query_pool.weight)
        self.priv_wdl_head = nn.Sequential(
            nn.Linear(5 * d_model + 2, d_model),
            nn.SiLU(),
            nn.Linear(d_model, 3),
        )
        nn.init.zeros_(self.priv_wdl_head[2].weight)
        nn.init.zeros_(self.priv_wdl_head[2].bias)
        self.hl_gauss_head = nn.Sequential(
            nn.Linear(3 * d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 30),
        )
        # 双时钟辅助头（预测防御生存时钟与进攻斩杀时钟，仅训练期挂载，导出 .rnet 时完全裁剪）
        self.dual_clock_head = nn.Sequential(
            nn.Linear(3 * d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 4),
        )
        # Phase 1.3 方案 A：动作后果辅助头（DynamicsAuxHead，仅训练期挂载，导出 .rnet 时完全裁剪）
        self.dyn_scalar_head = nn.Sequential(
            nn.Linear(d_model, d_model),
            nn.SiLU(),
            nn.Linear(d_model, 8),
        )
        self.dyn_hand_head = nn.Sequential(
            nn.Linear(2 * d_model, d_model),
            nn.SiLU(),
            nn.Linear(d_model, num_cards + 1),
        )
        # V7-HER: 训练期通用后见目标条件化模块（Goal-Conditioned Policy + Reachability + Goal-to-Win Utility）
        # 100% 通用状态差值 + AST 语义目标卡嵌入，零卡名硬编码；导出 .rnet 时自动裁剪，推理零开销。
        self.v7_goal_scalar_proj = nn.Sequential(
            nn.Linear(8, d_model),
            nn.SiLU(),
            nn.Linear(d_model, d_model),
        )
        self.v7_goal_card_proj = nn.Linear(d_model, d_model, bias=False)
        self.v7_goal_norm = RMSNorm(d_model, eps=1e-5)
        self.v7_gc_film = nn.Linear(d_model, 2 * d_model)
        nn.init.zeros_(self.v7_gc_film.weight)
        nn.init.zeros_(self.v7_gc_film.bias)
        self.v7_gc_pol_head = nn.Sequential(
            nn.Linear(d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 1),
        )
        self.v7_reach_head = nn.Sequential(
            nn.Linear(3 * d_model, d_model),
            nn.SiLU(),
            nn.Linear(d_model, 1),
        )
        self.v7_g2w_head = nn.Sequential(
            nn.Linear(4 * d_model, d_model),
            nn.SiLU(),
            nn.Linear(d_model, 3),
        )

    def compute_v7_her_losses(
        self,
        state_sum: torch.Tensor,         # [B, 3*D]
        joint: torch.Tensor,             # [B, A, D]
        legal_mask: torch.Tensor,        # [B, A] bool
        chosen_action: torch.Tensor,     # [B] int64
        wdl_target: torch.Tensor,        # [B] int64
        terminal_valid: torch.Tensor,    # [B] bool
        card_embeddings: torch.Tensor,   # [num_cards, D]
        goal_scalars: torch.Tensor,      # [B, 8] float32
        goal_card_idx: torch.Tensor,     # [B] int64 (-1 if none)
        goal_valid: torch.Tensor,        # [B] bool
    ):
        """V7-HER 联合训练损失：从胜局与败局统一学习目标条件化策略、可达率与目标胜率价值。"""
        zero = state_sum.new_zeros((), dtype=torch.float32)
        bsz, act_n, _ = joint.shape
        if bsz < 2 or not goal_valid.any():
            return zero, zero, zero

        valid = (
            goal_valid
            & (legal_mask.sum(dim=-1) > 1)
            & (chosen_action >= 0)
            & (chosen_action < act_n)
        )
        safe_act = chosen_action.clamp(0, max(0, act_n - 1))
        act_is_legal = legal_mask.gather(1, safe_act.unsqueeze(-1)).squeeze(-1)
        valid = valid & act_is_legal
        if not valid.any():
            return zero, zero, zero

        # 1. Encode 100% generic hindsight goal (8-dim state delta + AST card embedding if any)
        g_vec = self.v7_goal_scalar_proj(goal_scalars.to(joint.dtype))
        has_card = (goal_card_idx >= 0) & (goal_card_idx < self.num_cards)
        safe_cid = goal_card_idx.clamp(0, max(0, self.num_cards - 1))
        card_emb = card_embeddings.to(joint.dtype)[safe_cid]
        card_emb = torch.where(has_card.unsqueeze(-1), self.v7_goal_card_proj(card_emb), torch.zeros_like(g_vec))
        z_g = self.v7_goal_norm(g_vec + card_emb)  # [B, D]

        # 2. Goal-Conditioned Policy Loss pi(a | s, g) — learns from BOTH wins and losses!
        film = self.v7_gc_film(z_g)
        gamma, beta = film.chunk(2, dim=-1)
        act_cond = joint * (1.0 + gamma.unsqueeze(1)) + beta.unsqueeze(1)  # [B, A, D]
        gc_logits = self.v7_gc_pol_head(act_cond).squeeze(-1).float()      # [B, A]
        gc_logits = 30.0 * torch.tanh(gc_logits / 30.0)
        gc_logits = gc_logits.masked_fill(~legal_mask, -1e9)
        gc_logp = F.log_softmax(gc_logits, dim=-1).gather(1, safe_act.unsqueeze(-1)).squeeze(-1)
        v_f = valid.float()
        loss_gc_pol = -(gc_logp * v_f).sum() / v_f.sum().clamp_min(1.0)

        # 3. Goal Reachability Contrastive Loss P(reach g | s, a_chosen)
        h_chosen = joint[torch.arange(bsz, device=joint.device), safe_act]  # [B, D]
        pos_in = torch.cat([h_chosen, z_g, h_chosen * z_g], dim=-1)
        z_g_neg = torch.roll(z_g, shifts=1, dims=0).detach()
        neg_in = torch.cat([h_chosen, z_g_neg, h_chosen * z_g_neg], dim=-1)
        pos_logit = self.v7_reach_head(pos_in).squeeze(-1).float()
        neg_logit = self.v7_reach_head(neg_in).squeeze(-1).float()
        pos_bce = F.binary_cross_entropy_with_logits(pos_logit, torch.ones_like(pos_logit), reduction="none")
        neg_bce = F.binary_cross_entropy_with_logits(neg_logit, torch.zeros_like(neg_logit), reduction="none")
        loss_reach = (0.5 * (pos_bce + neg_bce) * v_f).sum() / v_f.sum().clamp_min(1.0)

        # 4. Backward Goal-to-Win Utility Loss V(s, g) -> WDL
        g2w_valid = valid & terminal_valid
        if g2w_valid.any():
            g2w_logits = self.v7_g2w_head(torch.cat([state_sum.to(z_g.dtype), z_g], dim=-1))
            g2w_ce = smoothed_wdl_cross_entropy(g2w_logits, wdl_target)
            g2w_f = g2w_valid.float()
            loss_g2w = (g2w_ce * g2w_f).sum() / g2w_f.sum().clamp_min(1.0)
        else:
            loss_g2w = zero

        return loss_gc_pol, loss_reach, loss_g2w

    def compute_dynamics_aux(self, x: torch.Tensor, joint: torch.Tensor, chosen_action: torch.Tensor):
        """方案 A：基于所选动作表征 joint[b, a] 与手牌槽表征 x[:, 3:12, :] 预测 8 维标量差值与 9 槽手牌变形类别。"""
        bsz, act_n, _ = joint.shape
        safe_act = chosen_action.clamp(0, max(0, act_n - 1))
        chosen_joint = joint[torch.arange(bsz, device=joint.device), safe_act]  # [B, D]
        pred_scalars = self.dyn_scalar_head(chosen_joint)  # [B, 8]
        hand_slots = x[:, 3:12, :]  # [B, 9, D] (OmegaEncoder cursor=3..11)
        act_expand = chosen_joint.unsqueeze(1).expand(-1, hand_slots.shape[1], -1)
        pred_hand = self.dyn_hand_head(torch.cat([hand_slots, act_expand], dim=-1))  # [B, 9, C+1]
        return pred_scalars, pred_hand

    @property
    def action_attn(self) -> ActionSetBlock:
        return self.action_blocks[0]

    def belief_candidates(self, opponent_clan, observed_bag, zero_shot_mask=None):
        opp = opponent_clan.clamp(0, 7)[:, None]
        clan = self.card_clan_idx[None, :]
        allowed = ~self.card_is_token[None, :] & ((opp == 0) | (clan == 0) | (clan == opp))
        if zero_shot_mask is not None:
            allowed = allowed & ~zero_shot_mask.to(device=allowed.device, dtype=torch.bool)
        return allowed & (observed_bag < 3)

    def belief_slot_loss(self, logits, targets, candidates):
        """V5 根治梯度爆炸：直接在原始 slot logits 上执行 log_softmax 交叉熵，支持紧凑 9 槽元组（省 86% 显存/算力）。"""
        if logits is None or targets is None:
            return self.bel_deck.weight.new_zeros((), dtype=torch.float32)
        if isinstance(logits, tuple):
            compact_logits, compact_order, compact_active = logits
            logits_f = compact_logits.float()
            targets_sel = targets.gather(1, compact_order)
            safe = targets_sel.clamp(0, self.num_cards - 1)
            valid = compact_active & (targets_sel >= 0) & (targets_sel < self.num_cards) & candidates.gather(1, safe)
        else:
            logits_f = logits[:, :targets.shape[1]].float()
            safe = targets.clamp(0, self.num_cards - 1)
            valid = (targets >= 0) & (targets < self.num_cards) & candidates.gather(1, safe)
        denom = valid.sum().clamp_min(1).float()
        cand_mask = candidates[:, None, :]
        has_cand = cand_mask.any(dim=-1, keepdim=True)
        safe_cand = torch.where(has_cand, cand_mask, torch.ones_like(cand_mask))
        masked = logits_f.masked_fill(~safe_cand, -1e9)
        log_p = F.log_softmax(masked, dim=-1)
        chosen = log_p.gather(-1, safe.unsqueeze(-1)).squeeze(-1)
        cand_f = cand_mask.float()
        mean_cand = log_p.masked_fill(~cand_mask, 0.0).sum(dim=-1) / cand_f.sum(dim=-1).clamp_min(1.0)
        per_slot = -((1.0 - 1e-3) * chosen + 1e-3 * mean_cand)
        return (per_slot * valid.float()).sum() / denom

    def slot_log_probabilities(self, logits, candidates=None):
        logits = logits.float()
        if candidates is not None:
            has_cand = candidates.any(dim=-1, keepdim=True)
            safe_cand = torch.where(has_cand, candidates, torch.ones_like(candidates))
            logits = logits.masked_fill(~safe_cand, -1e9)
        return F.log_softmax(logits, dim=-1)

    @staticmethod
    def project_deck_posterior(posterior, max_rem, candidates, total_hidden_cap=None):
        """Project opponent deck posterior onto the feasible box [0, max_rem] and total remaining deck capacity."""
        proj = posterior.float().clamp_min(0.0).minimum(max_rem.float()) * candidates.float()
        if total_hidden_cap is not None:
            cap = total_hidden_cap.float().clamp_min(0.0).unsqueeze(-1)
            total = proj.sum(dim=-1, keepdim=True)
            scale = (cap / total.clamp_min(1e-20)).clamp(max=1.0)
            proj = proj * scale
        return proj

    @staticmethod
    def project_slot_capacity(logits, active_slots, capacities, candidates, total_hidden_cap=None, rounds=3):
        """3 轮容量水填充分配（前向与 C# SIMD 逐位一致；反向复用单次 FP32 softmax STE，避免重复计算）。"""
        need_grad = torch.is_grad_enabled() and logits.requires_grad
        active_cand = active_slots[:, :, None] & candidates[:, None, :]
        if need_grad:
            has_c = candidates[:, None, :].any(dim=-1, keepdim=True)
            safe_c = torch.where(has_c, candidates[:, None, :], torch.ones_like(candidates[:, None, :]))
            base_probs = F.softmax(logits.float().masked_fill(~safe_c, -1e9), dim=-1).masked_fill(~active_cand, 0.0)
        with torch.no_grad():
            eff_caps = capacities.float().clamp_min(0.0) * candidates.float()
            if total_hidden_cap is not None:
                cap = total_hidden_cap.float().clamp_min(0.0).unsqueeze(-1)
                eff_caps = eff_caps * (cap / eff_caps.sum(dim=-1, keepdim=True).clamp_min(1e-20)).clamp(max=1.0)
            if need_grad:
                probabilities = base_probs.detach()
            else:
                masked_no_grad = logits.float().masked_fill(~candidates[:, None, :], -1e9)
                probabilities = masked_no_grad.softmax(dim=-1).masked_fill(~active_cand, 0.0)
            projected = torch.zeros_like(probabilities)
            for step in range(rounds):
                if step == 0:
                    caps = eff_caps
                else:
                    rem = (eff_caps - projected.sum(dim=1)).clamp_min(0.0)
                    caps = torch.where(rem > 1e-6, rem, torch.zeros_like(rem))
                proposed = probabilities
                if step > 0:
                    weights = probabilities * (caps[:, None, :] > 1e-6)
                    denom = weights.sum(dim=-1, keepdim=True).clamp_min(1e-6)
                    proposed = (weights / denom) * (1.0 - projected.sum(dim=-1, keepdim=True)).clamp_min(0.0)
                mass = proposed.sum(dim=1)
                over_capacity = (mass > caps) & (mass > 1e-12)
                safe_mass = torch.where(over_capacity, mass.clamp_min(1e-12), 1.0)
                scale = torch.where(over_capacity, torch.where(caps > 0.0, caps / safe_mass, 0.0), 1.0)
                projected = projected + proposed * scale[:, None, :]
        if need_grad:
            return projected + (base_probs - base_probs.detach())
        return projected

    @staticmethod
    def belief_deck_loss(logits, target_bag, observed_bag, candidates):
        remaining = (3.0 - observed_bag.float()).clamp_min(1.0)
        fractions = (target_bag.float() / remaining).clamp(0.0, 1.0)
        loss = F.binary_cross_entropy_with_logits(
            logits.float(), fractions, reduction="none")
        return (loss * candidates).sum() / candidates.sum().clamp_min(1)

    def compute_privileged_wdl(
        self,
        true_opp_hid_bag: torch.Tensor,
        true_slot_cards: Optional[torch.Tensor] = None,
        detach_public: bool = False,
        *,
        context: CriticContext,
    ) -> torch.Tensor:
        """V5 残差化特权价值头：独立 DeckAttentionPool + kv_norm + Cross-Attention + 残差输出。"""
        full_emb = context.card_embeddings.detach()
        bag = true_opp_hid_bag.to(dtype=full_emb.dtype, device=full_emb.device)
        bsz = bag.shape[0]
        if true_slot_cards is not None:
            slots = true_slot_cards.to(device=full_emb.device, dtype=torch.long)
            valid_h = (slots >= 0) & (slots < self.num_cards)
            safe_slots = slots.clamp(0, self.num_cards - 1)
            hand_bag = torch.zeros_like(bag)
            hand_bag.scatter_add_(1, safe_slots, valid_h.to(bag.dtype))
            deck_only_bag = (bag - hand_bag).clamp_min(0.0)
            hand_cnt = valid_h.to(full_emb.dtype).sum(dim=-1, keepdim=True)
            deck_cnt = deck_only_bag.sum(dim=-1, keepdim=True)
            deck_sem = self.priv_deck_pool(deck_only_bag, full_emb)
            max_h = min(12, slots.shape[1])
            order_h = torch.topk(valid_h.to(torch.int8), k=max_h, dim=-1, largest=True, sorted=False).indices
            h_ids = safe_slots.gather(1, order_h)
            h_valid = valid_h.gather(1, order_h)
            h_toks = full_emb[h_ids]
            if context.slot_feats is not None:
                h_sf = context.slot_feats.gather(
                    1, order_h.unsqueeze(-1).expand(-1, -1, self.slot_feat_dim)
                ).to(h_toks.dtype)
                h_toks = h_toks + self.priv_slot_proj(h_sf)
            kv = self.priv_kv_norm(torch.cat([deck_sem.unsqueeze(1), h_toks], dim=1))
            kv_pad = torch.cat([torch.zeros((bsz, 1), dtype=torch.bool, device=full_emb.device), ~h_valid], dim=1)
        else:
            hand_cnt = torch.zeros((bsz, 1), dtype=full_emb.dtype, device=full_emb.device)
            deck_cnt = bag.sum(dim=-1, keepdim=True)
            deck_sem = self.priv_deck_pool(bag, full_emb)
            kv = self.priv_kv_norm(deck_sem.unsqueeze(1))
            kv_pad = torch.zeros((bsz, 1), dtype=torch.bool, device=full_emb.device)

        q = context.queries.detach().to(dtype=full_emb.dtype)
        attn_ctx, _ = self.priv_cross_attn(q, kv, kv, key_padding_mask=kv_pad, need_weights=False)
        scores = self.priv_query_pool(q + attn_ctx).squeeze(-1).float().masked_fill(~context.query_mask, -1e9)
        weights = scores.softmax(dim=-1).masked_fill(~context.query_mask, 0.0)
        attn_ctx = (attn_ctx * weights[:, :, None].to(attn_ctx.dtype)).sum(dim=1)
        pub_sum = context.state_sum.detach()
        if not detach_public:
            pub_sum = pub_sum + 0.1 * (context.state_sum - pub_sum)
        priv_in = torch.cat([
            pub_sum,
            attn_ctx,
            deck_sem,
            (hand_cnt / 9.0).clamp(0.0, 1.5),
            (deck_cnt / 40.0).clamp(0.0, 1.5),
        ], dim=-1)
        return context.pub_wdl_logits.detach().to(priv_in.dtype) + self.priv_wdl_head(priv_in)

    def compute_hl_gauss_logits(self, context: CriticContext) -> Tuple[torch.Tensor, torch.Tensor]:
        """训练期 HL-Gauss 分布辅助头，返回 (life_margin_logits[B,15], rem_turns_logits[B,15])。"""
        out = self.hl_gauss_head(context.state_sum)
        return out[:, :15], out[:, 15:]

    def compute_dual_clock_preds(self, context: CriticContext) -> torch.Tensor:
        """训练期双时钟辅助头，返回 [B, 4]: (hindsight_loss_turns, hindsight_win_turns, static_def_clock, static_off_clock)。"""
        return self.dual_clock_head(context.state_sum)

    def _critic_context(self, state_sum, full_emb, x, pad_mask, entity_feats, pub_wdl_logits):
        valid = ~pad_mask
        zones = entity_feats[:, :, 0]
        crests = (zones == 8) | (zones == 9)
        ex_area = (zones == 10) | (zones == 13)
        visible = valid & ((zones <= 4) | (zones == 6) | (zones == 7) | crests | ex_area)
        size = min(x.shape[1], 44)
        priority = torch.where(visible, torch.where(crests | (zones <= 3), 2, 1), 0).to(torch.int8)
        indices = torch.topk(priority, k=size, dim=1, largest=True, sorted=False).indices
        queries = x.gather(1, indices.unsqueeze(-1).expand(-1, -1, x.shape[-1]))
        slot_feats = entity_feats[:, :, SLOT_FEAT_START:LEGACY_FEAT_DIM].detach()
        return CriticContext(state_sum, full_emb, queries, visible.gather(1, indices), pub_wdl_logits, slot_feats)

    def _entity_attention_bias(self, feats):
        owner = feats[:, :, 1]
        atk = feats[:, :, 4]
        hp = feats[:, :, 5]
        is_follower = feats[:, :, 7] > .5
        super_evo = feats[:, :, 11] > .5
        ward = (feats[:, :, 12] > .5) & (feats[:, :, 18] <= .5)
        bane = feats[:, :, 15] > .5
        barrier = feats[:, :, 16] > .5
        immune = feats[:, :, 31] > .5
        cannot_destroy = feats[:, :, 46] > .5
        board = ((feats[:, :, 0] == 6) | (feats[:, :, 0] == 7)) & is_follower
        same = owner[:, :, None] == owner[:, None, :]
        damage = torch.where(feats[:, :, 32] > .5, hp, atk)
        # 反解 DamageCapFeature (feats[:, :, 54] = ln(cap + 2) / 3.5)，精确截断交战伤害与必杀判定
        cap_feat = feats[:, :, 54]
        has_cap = cap_feat > 1e-6
        cap_val = ((torch.exp(cap_feat.float() * 3.5) - 2.0).clamp_min(0.0) / 10.0).to(damage.dtype)
        eff_src_dmg = torch.where(has_cap[:, None, :], torch.minimum(damage[:, :, None], cap_val[:, None, :]), damage[:, :, None])
        eff_tgt_dmg = torch.where(has_cap[:, :, None], torch.minimum(damage[:, None, :], cap_val[:, :, None]), damage[:, None, :])
        target_protected = barrier | immune
        # V5 修复：cannot_destroy 只防必杀 (Bane) 与能力破坏，不防战斗伤害减血致死；超进化免伤仅在行动方回合生效
        viewer_active = (feats[:, 1, 31] > .5).unsqueeze(1)
        is_active_owner = torch.where(viewer_active, owner > 0, owner < 0)
        source_protected = barrier | immune | (super_evo & is_active_owner)
        source_bane_lethal = bane[:, :, None] & (eff_src_dmg > 1e-6) & ~cannot_destroy[:, None, :]
        can_kill = (((eff_src_dmg + 1e-6 >= hp[:, None, :]) | source_bane_lethal)
                    & (hp[:, None, :] > 0) & (~target_protected[:, None, :]))
        target_bane_lethal = bane[:, None, :] & (eff_tgt_dmg > 1e-6) & ~cannot_destroy[:, :, None]
        survives = ((hp[:, :, None] > eff_tgt_dmg + 1e-6) & (~target_bane_lethal)) | source_protected[:, :, None]
        board_pair = board[:, :, None] & board[:, None, :]
        combat = 2 * can_kill.long() + 4 * survives.long() + 8 * ward[:, None, :].long()
        diagonal = self.entity_eye[:board.shape[1], :board.shape[1]]
        friendly = torch.where(diagonal, 1, torch.where(ward[:, None, :], 5, 3))
        keys = torch.where(same, friendly, combat) * board_pair
        bsz, seq_len = keys.shape[:2]
        # [B, S, S, rel_layers * H] -> [rel_layers, B, H, S, S] (每层 relation[li] 严格连续，减少 3× 显存)
        bias = self.entity_relation(keys) * board_pair.unsqueeze(-1).to(self.entity_relation.weight.dtype)
        return bias.view(bsz, seq_len, seq_len, self.rel_layers, self.n_heads).permute(3, 0, 4, 1, 2).contiguous()

    def encode_state(
        self,
        card_indices: torch.Tensor,      # [B, S] int64 (-1=none, >=0=normal, <=-2=zero-shot AST-only)
        pad_mask: torch.Tensor,          # [B, S] bool
        entity_feats: torch.Tensor,      # [B, S, FEAT_DIM] float32
        own_deck_bag: torch.Tensor,      # [B, C] float32
        obs_opp_bag: torch.Tensor,       # [B, C] float32
        opp_clan_idx: torch.Tensor,      # [B] int64
        training_mode: bool = False,
        zero_shot_mask: Optional[torch.Tensor] = None,
        precomputed_tables: Optional[Tuple[torch.Tensor, torch.Tensor]] = None,
        wdl_deck_dropout: float = 0.0,
        output_mode: int = 0,
        hidden_positions: Optional[torch.Tensor] = None,
        apply_id_dropout: Optional[bool] = None,
        return_context: bool = False,
        compute_aux: bool = True,
        override_deck_posterior: Optional[torch.Tensor] = None,
        detach_heads: bool = False,
        compact_slot_output: bool = False,
        deck_drop_mask: Optional[torch.Tensor] = None,
        head_idx: Optional[int] = None,
    ):
        """V5 前向：信念网 + 每层关系偏置 Transformer 主干 + 3-Token WDL/Aux 价值头。"""
        if output_mode not in (0, 1, 2, 3) or (training_mode and (output_mode or hidden_positions is not None)):
            raise ValueError("Conditional inference outputs cannot change the training contract")
        bsz, seq_len, _ = entity_feats.shape
        projection_feats = entity_feats * self._proj_feat_mask[:, :seq_len]
        use_id_drop = training_mode if apply_id_dropout is None else bool(apply_id_dropout)
        if precomputed_tables is not None:
            ast_only_emb, full_emb = precomputed_tables
        else:
            ast_only_emb, full_emb = self.ast_enc.compute_card_tables(
                training_mode=use_id_drop, zero_shot_mask=zero_shot_mask
            )

        # 1. Opponent Belief Net V5
        keep_bel = None
        if use_id_drop and self.ast_enc.id_dropout > 0:
            keep_bel = torch.rand(self.num_cards, device=obs_opp_bag.device) >= self.ast_enc.id_dropout
        obs_norm = obs_opp_bag / 3.0
        if keep_bel is not None:
            obs_norm = obs_norm * (keep_bel.unsqueeze(0).to(obs_norm.dtype) / (1.0 - self.ast_enc.id_dropout))
        bel_obs_v = self.bel_obs(obs_norm)
        obs_cnt = obs_opp_bag.sum(dim=-1, keepdim=True).clamp_min(1.0).to(ast_only_emb.dtype)
        obs_sem = torch.matmul(obs_opp_bag.to(ast_only_emb.dtype), ast_only_emb) / obs_cnt
        bel_obs_v = bel_obs_v + self.bel_sem_proj(obs_sem) + self.bel_ctx_proj(projection_feats[:, 0, :])

        zone = entity_feats[:, :, 0]
        on_board = zone == 7
        in_history = zone == 12
        public_card = (on_board | in_history) & ~pad_mask & (card_indices != -1)
        raw_card = torch.where(card_indices >= 0, card_indices, -2 - card_indices)
        public_ast = ast_only_emb[raw_card.clamp(0, self.num_cards - 1)]
        recency = (1.25 - entity_feats[:, :, 9] + 0.25 * entity_feats[:, :, 10]).clamp_min(0.0)
        weights = torch.where(in_history, recency, 1.0) * public_card
        history = (public_ast * weights[:, :, None]).sum(dim=1) / weights.sum(dim=1, keepdim=True).clamp_min(1.0)
        bel_obs_v = bel_obs_v + self.bel_history_proj(history)

        clan_vec = self.clan_emb(opp_clan_idx.clamp(0, 7))
        bel_in = torch.cat([clan_vec, bel_obs_v], dim=-1)
        bel_h = F.silu(self.bel_hid(bel_in))
        if keep_bel is not None:
            inv_keep = 1.0 / max(1e-6, 1.0 - self.ast_enc.id_dropout)
            semantic_weight = (ast_only_emb @ self.bel_card_query.weight) / math.sqrt(self.d_model)
            weights_b = semantic_weight + self.bel_deck.weight * (keep_bel[:, None].to(self.bel_deck.weight.dtype) * inv_keep)
            bias_b = torch.where(keep_bel, self.bel_deck.bias, -2.30)
            deck_post_logits = F.linear(bel_h, weights_b, bias_b)
        else:
            deck_post_logits = F.linear(bel_h, self.deck_belief_weight(ast_only_emb), self.bel_deck.bias)

        clan = opp_clan_idx.clamp(0, 7)
        gate_logits = self.bel_prototype_gate(bel_h).reshape(bsz, 8, 4)[
            torch.arange(bsz, device=bel_h.device), clan
        ]
        mixture = gate_logits.float().softmax(-1).to(bel_h.dtype)
        # 265.md §3.3.10：按职业切片 bmm，消除 8x 零列稠密矩阵乘
        proto_w = self.bel_prototypes.weight.to(bel_h.dtype).reshape(self.num_cards, 8, 4).permute(1, 2, 0)[clan]
        proto_logits = torch.bmm(mixture.unsqueeze(1), proto_w).squeeze(1)
        if keep_bel is not None:
            proto_logits = proto_logits * (keep_bel.unsqueeze(0).to(proto_logits.dtype) / max(1e-6, 1.0 - self.ast_enc.id_dropout))
        deck_post_logits = deck_post_logits + proto_logits

        max_rem = (3.0 - obs_opp_bag).clamp(min=0.0)
        opp_c = clan.unsqueeze(1)
        card_c = self.card_clan_idx.unsqueeze(0)
        clan_ok = (opp_c == 0) | (card_c == 0) | (card_c == opp_c)
        constructible_mask = (~self.card_is_token.unsqueeze(0)) & clan_ok
        if zero_shot_mask is not None:
            candidate_holdout = zero_shot_mask.to(device=deck_post_logits.device, dtype=torch.bool)
            constructible_mask = constructible_mask & (~candidate_holdout.unsqueeze(0))
        deck_posterior = (torch.sigmoid(deck_post_logits.float()) * max_rem.float()) * constructible_mask.float()
        if override_deck_posterior is not None:
            ov = override_deck_posterior.to(device=deck_posterior.device, dtype=torch.float32).clamp_min(0.0)
            deck_posterior = torch.minimum(ov, max_rem.float()) * constructible_mask.float()

        # 2. Initial Entity Embeddings
        zone_ids = entity_feats[:, :, 0].round().long().clamp(0, 15)
        x = self.feat_proj(entity_feats * self._feat_input_mask[:, :seq_len]) + self.zone_emb(zone_ids)

        my_deck_vec = self.deck_pool(own_deck_bag, full_emb, projection_feats[:, 0])
        if deck_drop_mask is not None:
            eligible = entity_feats[:, 0, 24] < 0.1
            drop_deck = deck_drop_mask.to(device=x.device, dtype=torch.bool) & eligible
            scale_val = 1.0 / max(1e-6, 1.0 - float(wdl_deck_dropout)) if wdl_deck_dropout > 0.0 else 1.0
            scale = torch.where(eligible, my_deck_vec.new_tensor(scale_val), my_deck_vec.new_tensor(1.0))
            my_deck_vec = my_deck_vec.masked_fill(drop_deck[:, None], 0.0) * scale[:, None]
        elif training_mode and wdl_deck_dropout > 0.0:
            eligible = entity_feats[:, 0, 24] < 0.1
            drop_deck = (torch.rand((bsz,), device=x.device) < wdl_deck_dropout) & eligible
            scale = torch.where(eligible, my_deck_vec.new_tensor(1.0 / max(1e-6, 1.0 - wdl_deck_dropout)), my_deck_vec.new_tensor(1.0))
            my_deck_vec = my_deck_vec.masked_fill(drop_deck[:, None], 0.0) * scale[:, None]
        x[:, 2, :] = x[:, 2, :] + my_deck_vec
        ids = entity_feats[:, 0, CEMETERY_FEATURE_START:].long() - 1
        valid_cem = (ids >= 0) & (ids < self.num_cards)
        safe_cem = ids.clamp(0, self.num_cards - 1)
        cemetery_emb = ast_only_emb[safe_cem] * valid_cem[:, :, None]
        x[:, 2] = x[:, 2] + 0.5 * cemetery_emb[:, :2].sum(dim=1)
        x[:, 1] = x[:, 1] + 0.5 * cemetery_emb[:, 2:].sum(dim=1) + self.bel_ctx_out(bel_h)

        norm_mask = (card_indices >= 0) & (~pad_mask)
        safe_idx = card_indices.clamp(0, self.num_cards - 1)
        x = torch.where(norm_mask.unsqueeze(-1), x + full_emb[safe_idx], x)

        zs_mask = (card_indices <= -2) & (~pad_mask)
        zs_idx = (-2 - card_indices).clamp(0, self.num_cards - 1)
        zs_table = getattr(self, "inference_zs_table", None)
        if zs_table is None:
            zs_table = self.ast_enc.full_norm(ast_only_emb)
        x = torch.where(zs_mask.unsqueeze(-1), x + zs_table[zs_idx], x)

        # Hidden opponent hand slots (V5: 根治梯度爆炸 — 有界 prior_log + STE 投影 + detach 风险统计 + raw logits 监督)
        opp_hid_mask = (card_indices == -1) & (~pad_mask) & ((entity_feats[:, :, 0] - 5.0).abs() < 0.1)
        slot_logits_all = None
        compact_order = None
        compact_active = None
        if hidden_positions is None:
            k_hid = min(9, seq_len)
            compact_order = torch.topk(opp_hid_mask.to(torch.int8), k=k_hid, dim=1, largest=True, sorted=False).indices
            compact_active = opp_hid_mask.gather(1, compact_order)
        if seq_len > 0:
            if hidden_positions is not None:
                slot_f4 = entity_feats[:, :, SLOT_FEAT_START:LEGACY_FEAT_DIM].gather(
                    1, hidden_positions.clamp_min(0).unsqueeze(-1).expand(-1, -1, self.slot_feat_dim))
            else:
                slot_f4 = entity_feats[:, :, SLOT_FEAT_START:LEGACY_FEAT_DIM].gather(
                    1, compact_order.unsqueeze(-1).expand(-1, -1, self.slot_feat_dim))
            slot_q = self.bel_slot_query(F.silu(self.bel_slot_feat(slot_f4)) + bel_h.unsqueeze(1))
            raw_dots = torch.matmul(slot_q, ast_only_emb.t()) / math.sqrt(self.d_model)
            # 265.md §3.1.3：平滑加性 1e-3 替代硬 clamp_min(1e-3)，消除 <1e-3 梯度死区并保持 1e3 梯度上界（与 C# SIMD 同步）
            prior_log = torch.log(deck_posterior + 1e-3).unsqueeze(1)
            unmasked_slot_logits = (raw_dots.float() + prior_log).clamp(-30.0, 30.0)
            active = (hidden_positions >= 0) if hidden_positions is not None else compact_active
            base_candidates = constructible_mask & (max_rem > 0)
            candidates = base_candidates & (deck_posterior > 0.0)
            slot_probs = self.project_slot_capacity(unmasked_slot_logits, active, deck_posterior, candidates, rounds=3)
            if output_mode == 0 and hidden_positions is None and not compact_slot_output:
                # 264.md P0-7a：推理/覆写期保留 260 deck_posterior > 0.0 对齐，训练期放宽至 base_candidates 杜绝 1e9 零梯度尖峰
                report_candidates = candidates if (not training_mode or override_deck_posterior is not None) else base_candidates
                reported_slot_logits = unmasked_slot_logits.masked_fill(~report_candidates[:, None, :], -1e9)
                if training_mode:
                    slot_logits_all = (reported_slot_logits, compact_order, compact_active)
                else:
                    slot_logits_all = reported_slot_logits.new_full((bsz, seq_len, self.num_cards), -1e9)
                    slot_logits_all = slot_logits_all.scatter(
                        1, compact_order.unsqueeze(-1).expand(-1, -1, self.num_cards),
                        reported_slot_logits.masked_fill(~compact_active.unsqueeze(-1), -1e9),
                    )
            slot_probs_d = slot_probs.to(full_emb.dtype)
            exp_emb = torch.matmul(slot_probs_d, full_emb)
            # 风险统计量使用 detach 后的概率，彻底消除 xlogy(0, 1e-7) 与 max 次梯度尖峰
            sp_det = slot_probs.detach()
            unknown = (1.0 - sp_det.sum(dim=-1)).clamp_min(0.0)
            entropy = -(torch.special.xlogy(sp_det, sp_det.clamp_min(1e-7)).sum(dim=-1)
                        + torch.special.xlogy(unknown, unknown.clamp_min(1e-7))) / math.log(self.num_cards + 1)
            top_prob, top_id = sp_det.max(dim=-1)
            threat_mass = sp_det.to(full_emb.dtype) @ self.card_threat.to(full_emb.dtype)
            risk = self.bel_slot_risk(torch.stack((entropy.to(full_emb.dtype), top_prob.to(full_emb.dtype), threat_mass), dim=-1))
            mix = (0.5 * top_prob).to(full_emb.dtype).unsqueeze(-1)
            hard = full_emb[top_id]
            if torch.is_grad_enabled():
                hard = hard.detach() + exp_emb - exp_emb.detach()
            exp_emb = exp_emb * (1.0 - mix) + hard * mix + risk
            if output_mode == 0 and hidden_positions is not None:
                slot_logits_all = (top_prob, top_id)
            elif output_mode == 0 and compact_slot_output:
                slot_logits_all = (top_prob, top_id, compact_order, compact_active)
            if hidden_positions is not None:
                x.scatter_add_(1, hidden_positions.clamp_min(0).unsqueeze(-1).expand(-1, -1, self.d_model),
                    exp_emb.masked_fill((hidden_positions < 0).unsqueeze(-1), 0).to(x.dtype))
            else:
                x = x.scatter_add(1, compact_order.unsqueeze(-1).expand(-1, -1, self.d_model),
                    exp_emb.masked_fill(~compact_active.unsqueeze(-1), 0).to(x.dtype))

        # 3. Pre-LN Transformer Backbone (263.md 3.2: 前 2 层连续关系偏置，后 4 层纯布尔 FlashAttention2；循环外单次全 pad 保护)
        cond_vec = F.silu(self.cond_proj(projection_feats[:, 0, :]) + clan_vec)
        all_pad_row = pad_mask.all(dim=-1, keepdim=True)
        safe_pad_mask = pad_mask & (~all_pad_row)
        relation_dtype = torch.get_autocast_dtype(x.device.type) if torch.is_autocast_enabled(x.device.type) else x.dtype
        relation = self._entity_attention_bias(entity_feats).masked_fill(safe_pad_mask[None, :, None, None, :], float("-inf")).to(relation_dtype)
        for li, blk in enumerate(self.blocks):
            x = blk(x, safe_pad_mask, cond_vec, relation[li] if li < self.rel_layers else None)
        x = self.final_ln(x)

        # 4. WDL Value Head & KataGo Aux Head (V5: 完整读出 x[:,0], x[:,1], x[:,2])
        hx = x.detach() if detach_heads else x
        state_sum = torch.cat([hx[:, 0], hx[:, 1], hx[:, 2]], dim=-1)
        wdl_h = F.silu(self.wdl_hid(state_sum))
        if training_mode and self.wdl_dropout > 0.0:
            wdl_h = F.dropout(wdl_h, p=self.wdl_dropout, training=True)
        base_wdl = self.wdl_out(wdl_h)
        wdl_all = None
        if self.pol_heads > 1 and self.wdl_member_w1 is not None:
            if head_idx is not None and 0 <= head_idx < self.pol_heads:
                mh = F.silu(state_sum @ self.wdl_member_w1[head_idx] + self.wdl_member_b1[head_idx])
                m_delta = mh @ self.wdl_member_w2[head_idx] + self.wdl_member_b2[head_idx]
                ph = torch.tanh(state_sum.float() @ self.wdl_prior_w1[head_idx].float())
                p_delta = ph @ self.wdl_prior_w2[head_idx].float()
                wdl_logits = base_wdl.float() + m_delta.float() + p_delta
            else:
                mh_all = F.silu(torch.einsum("bd,kdm->bkm", state_sum, self.wdl_member_w1) + self.wdl_member_b1)
                m_delta_all = torch.einsum("bkm,kmc->bkc", mh_all, self.wdl_member_w2) + self.wdl_member_b2
                ph_all = torch.tanh(torch.einsum("bd,kdm->bkm", state_sum.float(), self.wdl_prior_w1.float()))
                p_delta_all = torch.einsum("bkm,kmc->bkc", ph_all, self.wdl_prior_w2.float())
                wdl_all = base_wdl.float().unsqueeze(1) + m_delta_all.float() + p_delta_all
                wdl_logits = wdl_all.mean(dim=1)
        else:
            wdl_logits = base_wdl
        # 265.md §3.1.2：输出头保持 FP32，消除无意义 BF16/FP16 回降量化误差
        wdl_probs = F.softmax(wdl_logits.float(), dim=-1)
        aux_preds = self.aux_head(state_sum) if (training_mode and compute_aux) else None
        result = (x, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits_all, aux_preds)
        if return_context:
            return (*result, {"critic": self._critic_context(state_sum, full_emb, hx, pad_mask, entity_feats, wdl_logits), "wdl_all": wdl_all})
        return result

    def forward(
        self,
        card_indices: torch.Tensor,      # [B, S] int64 (-1=none, >=0=normal, <=-2=zero-shot AST-only)
        pad_mask: torch.Tensor,          # [B, S] bool
        entity_feats: torch.Tensor,      # [B, S, FEAT_DIM] float32
        own_deck_bag: torch.Tensor,      # [B, C] float32
        obs_opp_bag: torch.Tensor,       # [B, C] float32
        opp_clan_idx: torch.Tensor,      # [B] int64
        act_kinds: torch.Tensor,         # [B, A] int64
        act_src: torch.Tensor,           # [B, A] int64
        act_dst: torch.Tensor,           # [B, A] int64
        act_feats: torch.Tensor,         # [B, A, ACT_FEAT_DIM] float32
        legal_mask: torch.Tensor,        # [B, A] bool
        training_mode: bool = False,
        zero_shot_mask: Optional[torch.Tensor] = None,
        precomputed_tables: Optional[Tuple[torch.Tensor, torch.Tensor]] = None,
        wdl_deck_dropout: float = 0.0,
        transition_action: Optional[torch.Tensor] = None,
        output_mode: int = 0,
        hidden_positions: Optional[torch.Tensor] = None,
        apply_id_dropout: Optional[bool] = None,
        return_context: bool = False,
        compute_aux: bool = True,
        override_deck_posterior: Optional[torch.Tensor] = None,
        detach_heads: bool = False,
        compact_slot_output: bool = False,
        deck_drop_mask: Optional[torch.Tensor] = None,
        head_idx: Optional[int] = None,
    ):
        encoded = self.encode_state(
            card_indices, pad_mask, entity_feats, own_deck_bag, obs_opp_bag, opp_clan_idx,
            training_mode=training_mode, zero_shot_mask=zero_shot_mask,
            precomputed_tables=precomputed_tables, wdl_deck_dropout=wdl_deck_dropout,
            output_mode=output_mode, hidden_positions=hidden_positions, apply_id_dropout=apply_id_dropout,
            return_context=return_context, compute_aux=compute_aux and transition_action is None,
            override_deck_posterior=override_deck_posterior,
            detach_heads=detach_heads, compact_slot_output=compact_slot_output,
            deck_drop_mask=deck_drop_mask, head_idx=head_idx,
        )
        x, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits_all, aux_preds = encoded[:7]
        if output_mode == 1:
            return None, wdl_logits, wdl_probs, None, None, None, None

        # 5. V3 解耦动态 K 动作策略头（支持任意 K 个合法动作一次性全量 ActionSetAttention，消除 >64 动作分页割裂）
        pol_logits, aux_preds, pol_all, joint = self.score_actions(
            x, act_kinds, act_src, act_dst, act_feats, legal_mask,
            transition_action=transition_action, existing_aux_preds=aux_preds,
            head_idx=head_idx, return_extras=True,
        )
        result = (pol_logits, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits_all, aux_preds)
        if return_context:
            ctx = dict(encoded[7]) if isinstance(encoded[7], dict) else {"critic": encoded[7]}
            ctx["pol_all"] = pol_all
            ctx["joint"] = joint
            ctx["x"] = x
            return (*result, ctx)
        return result

    def score_actions(
        self,
        x: torch.Tensor,
        act_kinds: torch.Tensor,
        act_src: torch.Tensor,
        act_dst: torch.Tensor,
        act_feats: torch.Tensor,
        legal_mask: torch.Tensor,
        transition_action: Optional[torch.Tensor] = None,
        existing_aux_preds: Optional[torch.Tensor] = None,
        head_idx: Optional[int] = None,
        return_extras: bool = False,
    ):
        """V5 解耦动态 K 策略头：3-Token ctx + act_in_norm + 2 层双向关系 ActionSetBlock + 30*tanh 软截断。"""
        bsz, seq_len, _ = x.shape
        src_all = self.src_proj(x)
        dst_all = self.dst_proj(x)
        ctx_vec = self.ctx_proj(torch.cat([x[:, 0, :], x[:, 1, :], x[:, 2, :]], dim=-1)).unsqueeze(1)

        b_idx = torch.arange(bsz, device=x.device).unsqueeze(-1)
        s_h = src_all[b_idx, act_src.clamp(0, seq_len - 1)]
        d_h = dst_all[b_idx, act_dst.clamp(0, seq_len - 1)]
        explicit_leader_dst = act_feats[:, :, 19] > 0.5
        # 无条件执行融合素材池化，消除 has_materials.any().item() GPU-CPU 同步停顿
        fragments = act_feats[:, :, MATERIAL_MASK_START:MATERIAL_MASK_START + 3].long()
        mask = ((fragments[:, :, self._mat_word_idx[:seq_len]] >> self._mat_bit_idx[:seq_len]) & 1).bool()
        has_materials = mask.any(dim=-1)
        materials = mask.to(dst_all.dtype)
        average = (materials @ dst_all) / materials.sum(dim=-1, keepdim=True).clamp_min(1)
        d_h = torch.where(has_materials.unsqueeze(-1), average, d_h)
        explicit_destination = explicit_leader_dst | has_materials

        mode = (act_kinds == 9) & (act_feats[:, :, 27] > .5)
        play = act_kinds == 0
        main = act_kinds < 8
        expanded_role = (act_kinds == 8) | (act_kinds == 9)
        clean = act_feats.clone()
        clean[:, :, 5] = clean[:, :, 5].masked_fill(main, 0.)
        clean[:, :, 6] = torch.where(play, clean[:, :, 21], clean[:, :, 6].masked_fill(main, 0.))
        clean[:, :, 7] = torch.where(expanded_role, 0., clean[:, :, 7])
        clean[:, :, :2] = clean[:, :, :2].masked_fill(mode[:, :, None], 0.)
        clean[:, :, MATERIAL_MASK_START:MATERIAL_MASK_START + 3] = 0.
        k_h = self.kind_emb(act_kinds.clamp(0, 15))
        a_h = self.act_feat_proj(clean)
        s_h, d_h, pair_weight = self.action_blocks[0].pointers(
            s_h, d_h, act_src, act_dst, explicit_destination=explicit_destination)
        bilinear = (s_h * d_h) * self.bi_scale * pair_weight
        joint = self.act_in_norm(s_h + d_h + bilinear + k_h + a_h + ctx_vec)
        rel_key = ActionSetBlock.compute_relation_key(act_kinds, act_src, act_dst, explicit_dst=explicit_leader_dst).int()
        for ablk in self.action_blocks:
            joint = ablk(joint, legal_mask, rel_key=rel_key)
        aux_preds = existing_aux_preds
        if transition_action is not None:
            aux_preds = self.transition_head(joint[torch.arange(bsz, device=x.device), transition_action])
        pol_h = F.silu(self.pol_hid(joint))  # [B, A, H]
        pol_w = self.pol_out.weight + self.pol_prior_weight.to(self.pol_out.weight.dtype)
        if self.pol_heads > 1 and self.pol_member_w1 is not None and head_idx is not None and 0 <= head_idx < self.pol_heads and not return_extras:
            h_adapt = pol_h + F.silu(pol_h @ self.pol_member_w1[head_idx]) @ self.pol_member_w2[head_idx]
            pol_raw_h = F.linear(h_adapt, pol_w[head_idx:head_idx + 1], self.pol_out.bias[head_idx:head_idx + 1]).squeeze(-1)
            pol_logits = (30.0 * torch.tanh(pol_raw_h.float() / 30.0)).masked_fill(~legal_mask, -1e9)
            return pol_logits, aux_preds
        if self.pol_heads > 1 and self.pol_member_w1 is not None:
            mid = F.silu(torch.einsum("bah,khr->bakr", pol_h, self.pol_member_w1))
            delta = torch.einsum("bakr,krh->bakh", mid, self.pol_member_w2)
            h_all = pol_h.unsqueeze(2) + delta
            pol_raw = torch.einsum("bakh,kh->bak", h_all, pol_w) + self.pol_out.bias
        else:
            pol_raw = F.linear(pol_h, pol_w, self.pol_out.bias)  # [B, A, K]
        # 265.md §3.1.2：策略 logits 保持 FP32 + -1e9 掩码
        pol_all = 30.0 * torch.tanh(pol_raw.float() / 30.0)
        pol_all = pol_all.masked_fill(~legal_mask.unsqueeze(-1), -1e9)
        if head_idx is not None and 0 <= head_idx < self.pol_heads:
            pol_logits = pol_all[..., head_idx]
        elif self.pol_heads == 1:
            pol_logits = pol_all[..., 0]
        else:
            pol_logits = pol_all.mean(dim=-1)
        if return_extras:
            return pol_logits, aux_preds, pol_all, joint
        return pol_logits, aux_preds

    def deck_belief_weight(self, ast_only):
        if self.bel_card_query is None:
            return self.bel_deck.weight
        query = self.bel_card_query.weight.to(device=ast_only.device)
        residual = self.bel_deck.weight.to(device=ast_only.device)
        return residual + (ast_only @ query) / math.sqrt(self.d_model)

    @torch.no_grad()
    def init_pol_prior(self, scale: float, seed: int = 20261210):
        """Initialize zero-mean orthogonal frozen randomized prior for K>1 policy heads (idempotent)."""
        if scale <= 0.0 or self.pol_heads <= 1:
            return False
        if self.pol_prior_weight.abs().max().item() > 0.0:
            return False
        k_heads, hid_dim = self.pol_prior_weight.shape
        gen = torch.Generator(device="cpu").manual_seed(int(seed))
        raw = torch.randn((k_heads, hid_dim), generator=gen, dtype=torch.float32)
        if hid_dim >= k_heads:
            q, _ = torch.linalg.qr(raw.t(), mode="reduced")
            prior = q.t() * math.sqrt(hid_dim)
        else:
            prior = raw
        prior = prior - prior.mean(dim=0, keepdim=True)
        row_std = prior.std(dim=-1, keepdim=True).clamp_min(1e-6)
        prior = prior / row_std * float(scale)
        self.pol_prior_weight.copy_(prior.to(device=self.pol_prior_weight.device, dtype=self.pol_prior_weight.dtype))
        return True

    @torch.no_grad()
    def init_wdl_prior(self, scale: float, seed: int = 20261211):
        """Initialize zero-mean frozen randomized value prior on player-visible state_sum (idempotent)."""
        if scale <= 0.0 or self.pol_heads <= 1:
            return False
        if self.wdl_prior_w2.abs().max().item() > 0.0:
            return False
        k_heads, in_dim, hid_dim = self.wdl_prior_w1.shape
        gen = torch.Generator(device="cpu").manual_seed(int(seed))
        w1 = torch.randn((k_heads, in_dim, hid_dim), generator=gen, dtype=torch.float32) / math.sqrt(in_dim)
        w2 = torch.randn((k_heads, hid_dim, 3), generator=gen, dtype=torch.float32) / math.sqrt(hid_dim)
        # Zero-mean across K members and across 3 WDL classes so ensemble average is unbiased at init
        w2 = w2 - w2.mean(dim=0, keepdim=True)
        w2 = w2 - w2.mean(dim=-1, keepdim=True)
        w2_std = w2.std(dim=(1, 2), keepdim=True).clamp_min(1e-6)
        w2 = w2 / w2_std * float(scale) / math.sqrt(hid_dim)
        self.wdl_prior_w1.copy_(w1.to(device=self.wdl_prior_w1.device, dtype=self.wdl_prior_w1.dtype))
        self.wdl_prior_w2.copy_(w2.to(device=self.wdl_prior_w2.device, dtype=self.wdl_prior_w2.dtype))
        return True

    @torch.no_grad()
    def export_rnet(self, out_path: str, zero_shot_mask: Optional[torch.Tensor] = None):
        was_training = [(module, module.training) for module in self.modules()]
        try:
            self.eval()
            self._export_rnet(out_path, zero_shot_mask)
        finally:
            for module, training in was_training:
                module.training = training

    def _export_rnet(self, out_path, zero_shot_mask):
        # RNET is consumed by the CPU actor, including the wide fallback of
        # the CUDA collector. Bake tables using its reference device.
        encoder = self.ast_enc if self.ast_enc.id_residual.device.type == "cpu" else copy.deepcopy(self.ast_enc).cpu()
        ast_only, full_emb = encoder.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

        def write_t(f, t: torch.Tensor):
            arr = t.detach().cpu().contiguous().numpy().astype(np.float32)
            f.write(arr.tobytes())

        with open(out_path, "wb") as f:
            use_khead = self.pol_heads > 1
            f.write(RNET_V5_KHEAD_MAGIC if use_khead else RNET_V5_MAGIC)
            ffn_dim = self.blocks[0].ffn_dim if len(self.blocks) > 0 else ((self.d_model * 8 // 3 + 31) // 32) * 32
            act_heads = self.action_blocks[0].n_heads
            deck_q = self.deck_pool.n_queries
            num_act_blocks = len(self.action_blocks)
            if use_khead:
                f.write(struct.pack(
                    "<iiiiiiiiiiii",
                    self.num_cards, self.d_model, self.n_heads, self.n_layers,
                    FEAT_DIM, ACT_FEAT_DIM, self.slot_feat_dim,
                    ffn_dim, act_heads, deck_q, num_act_blocks, self.pol_heads,
                ))
            else:
                f.write(struct.pack(
                    "<iiiiiiiiiii",
                    self.num_cards, self.d_model, self.n_heads, self.n_layers,
                    FEAT_DIM, ACT_FEAT_DIM, self.slot_feat_dim,
                    ffn_dim, act_heads, deck_q, num_act_blocks,
                ))
            meta = bytearray(self.num_cards)
            clan_np = self.card_clan_idx.detach().cpu().numpy()
            tok_np = self.card_is_token.detach().cpu().numpy()
            zs_np = zero_shot_mask.detach().cpu().numpy() if zero_shot_mask is not None else None
            for c_i in range(self.num_cards):
                b = int(clan_np[c_i]) & 0x0F
                if bool(tok_np[c_i]) or (zs_np is not None and bool(zs_np[c_i])):
                    b |= 0x80
                meta[c_i] = b
            f.write(bytes(meta))
            write_t(f, ast_only)
            write_t(f, full_emb)
            write_t(f, self.feat_proj.weight)
            write_t(f, self.feat_proj.bias)
            write_t(f, self.clan_emb.weight)
            write_t(f, self.zone_emb.weight)

            for blk in self.blocks:
                write_t(f, blk.ln1.weight)
                write_t(f, blk.qkv.weight); write_t(f, blk.qkv.bias)
                write_t(f, blk.q_norm.weight); write_t(f, blk.k_norm.weight)
                write_t(f, blk.wo.weight); write_t(f, blk.wo.bias)
                write_t(f, blk.ln2.weight)
                write_t(f, blk.ffn_gate.weight); write_t(f, blk.ffn_gate.bias)
                write_t(f, blk.ffn_up.weight); write_t(f, blk.ffn_up.bias)
                write_t(f, blk.ffn_down.weight); write_t(f, blk.ffn_down.bias)
                write_t(f, blk.ada_proj.weight); write_t(f, blk.ada_proj.bias)
            write_t(f, self.final_ln.weight)
            write_t(f, self.cond_proj.weight); write_t(f, self.cond_proj.bias)
            write_t(f, self.entity_relation.weight)  # [16, n_layers * n_heads]

            write_t(f, self.src_proj.weight); write_t(f, self.src_proj.bias)
            write_t(f, self.dst_proj.weight); write_t(f, self.dst_proj.bias)
            write_t(f, self.ctx_proj.weight); write_t(f, self.ctx_proj.bias)  # [D, 3*D]
            write_t(f, self.act_feat_proj.weight); write_t(f, self.act_feat_proj.bias)
            write_t(f, self.kind_emb.weight)
            write_t(f, self.bi_scale)
            write_t(f, self.act_in_norm.weight)
            write_t(f, self.action_blocks[0].null_src); write_t(f, self.action_blocks[0].null_dst)
            for ablk in self.action_blocks:
                write_t(f, ablk.norm.weight)
                write_t(f, ablk.qkv.weight); write_t(f, ablk.qkv.bias)
                write_t(f, ablk.q_norm.weight); write_t(f, ablk.k_norm.weight)
                write_t(f, ablk.wo.weight); write_t(f, ablk.wo.bias)
                write_t(f, ablk.gate.view(1))
                write_t(f, ablk.ffn_norm.weight)
                write_t(f, ablk.ffn_gate.weight); write_t(f, ablk.ffn_gate.bias)
                write_t(f, ablk.ffn_up.weight); write_t(f, ablk.ffn_up.bias)
                write_t(f, ablk.ffn_down.weight); write_t(f, ablk.ffn_down.bias)
                write_t(f, ablk.ffn_scale.view(1))
                write_t(f, ablk.action_rel_bias)  # [5, act_heads]
            write_t(f, self.pol_hid.weight); write_t(f, self.pol_hid.bias)
            write_t(f, (self.pol_out.weight + self.pol_prior_weight.to(self.pol_out.weight.dtype)).view(-1))
            write_t(f, self.pol_out.bias.view(-1))

            write_t(f, self.wdl_hid.weight); write_t(f, self.wdl_hid.bias)  # [D, 3*D]
            write_t(f, self.wdl_out.weight); write_t(f, self.wdl_out.bias)

            write_t(f, self.bel_obs.weight); write_t(f, self.bel_obs.bias)
            write_t(f, self.bel_hid.weight); write_t(f, self.bel_hid.bias)
            write_t(f, self.deck_belief_weight(ast_only)); write_t(f, self.bel_deck.bias)
            write_t(f, self.bel_slot_feat.weight); write_t(f, self.bel_slot_feat.bias)
            write_t(f, self.bel_slot_query.weight); write_t(f, self.bel_slot_query.bias)
            write_t(f, encoder.full_norm(ast_only))
            write_t(f, self.bel_sem_proj.weight); write_t(f, self.bel_sem_proj.bias)
            write_t(f, self.bel_ctx_proj.weight); write_t(f, self.bel_ctx_proj.bias)
            write_t(f, self.bel_history_proj.weight)
            write_t(f, self.bel_ctx_out.weight)
            write_t(f, self.bel_prototype_gate.weight); write_t(f, self.bel_prototype_gate.bias)
            write_t(f, self.bel_prototypes.weight)
            write_t(f, self.bel_slot_risk.weight); write_t(f, self.bel_slot_risk.bias)
            write_t(f, self.card_threat)
            write_t(f, self.deck_pool.queries)
            write_t(f, self.deck_pool.q_cond.weight)
            write_t(f, self.deck_pool.out_proj.weight); write_t(f, self.deck_pool.out_proj.bias)


def recv_exact(conn: socket.socket, n: int) -> Optional[bytes]:
    buf = bytearray(n)
    view = memoryview(buf)
    pos = 0
    while pos < n:
        r = conn.recv_into(view[pos:], n - pos)
        if r == 0:
            return None if pos == 0 else bytes(buf[:pos])
        pos += r
    return bytes(buf)


def load_compatible_state_dict(
    model: ReshadowOmegaModel,
    ckpt_path: str,
    ast_bank: dict,
    device: torch.device,
    base_vocab_path: Optional[str] = None,
) -> bool:
    """
    加载训练权重并支持跨卡包零样本自动适配（无需重训）：
      - 若卡池与原训练卡池完全一致，100% 严格原样加载；
      - 若启用了新卡包（如 sv2-02 ~ sv2-10）或自定义卡池子集：
        1. 复用已训练的 SymbolicAstEncoder 对所有新卡实时计算真实 AST 语义嵌入；
        2. 新卡 id_residual 严格置 0（纯 AST 零样本模式），已知老卡按 CardId 精确映射保留原 id_residual 与信念头参数；
        3. 若新卡引入未见 AST 节点类型，自动回退映射至 UNK (index=1) 嵌入。
    """
    state_dict = torch.load(ckpt_path, map_location=device, weights_only=True)
    marker = "ast_enc.ast_parent_mode"
    explicit = bool(state_dict[marker].item()) if marker in state_dict else True
    model.ast_enc.configure_ast_parents(explicit)
    state_dict.setdefault(marker, model.ast_enc.ast_parent_mode.detach().clone())
    if base_vocab_path is None:
        abs_ckpt = os.path.abspath(ckpt_path)
        ckpt_dir = os.path.dirname(abs_ckpt)
        ckpt_stem = os.path.splitext(os.path.basename(abs_ckpt))[0]
        stem_vocab = os.path.join(ckpt_dir, f"{ckpt_stem}_base_vocab.json")
        cand = os.path.join(ckpt_dir, "sv2_01_base_vocab.json")
        if os.path.exists(stem_vocab):
            base_vocab_path = stem_vocab
        elif os.path.exists(cand):
            base_vocab_path = cand

    base_card_ids = None
    base_token_vocab = None
    if base_vocab_path and os.path.exists(base_vocab_path):
        with open(base_vocab_path, "r", encoding="utf-8") as f:
            base_meta = json.load(f)
            base_card_ids = base_meta.get("baseCardIds")
            base_token_vocab = base_meta.get("tokenVocab")

    target_cards = ast_bank["cards"]
    target_vocab = ast_bank.get("tokenVocab") or {}
    target_card_ids = [int(c["cardId"]) for c in target_cards]
    old_n = state_dict["ast_enc.id_residual"].shape[0]
    same_encoded_buffers = (
        "ast_enc.tok_ids" in state_dict
        and "ast_enc.card_meta" in state_dict
        and state_dict["ast_enc.tok_ids"].shape == model.ast_enc.tok_ids.shape
        and state_dict["ast_enc.card_meta"].shape == model.ast_enc.card_meta.shape
        and torch.equal(state_dict["ast_enc.tok_ids"].cpu(), model.ast_enc.tok_ids.cpu())
        and torch.allclose(state_dict["ast_enc.card_meta"].cpu(), model.ast_enc.card_meta.cpu(), atol=1e-6)
    )
    # 形状相关层的**维度**也必须参与「同池」判定。
    #
    # FEAT_DIM 扩维后，旧 checkpoint 的卡数/词表与原训练池完全一致，
    # 但 feat_proj / bel_slot_feat 的输入维度不同。只比卡数与词表会把这种情况
    # 判成「同池」，随后 load_state_dict 直接因 size mismatch 抛错；
    # 更糟的是若上游把异常吞掉，就会留下一个**混着旧权重与随机新投影**的模型。
    # 把维度纳入判定后，这类 checkpoint 会正确落入下面的列补齐路径。
    def _shape_ok(key, expect_dim):
        t = state_dict.get(key)
        return t is not None and t.shape == model.state_dict()[key].shape

    feature_dims_match = (
        _shape_ok("feat_proj.weight", FEAT_DIM)
        and _shape_ok("act_feat_proj.weight", ACT_FEAT_DIM)
        and _shape_ok("bel_slot_feat.weight", model.slot_feat_dim)
        and ("bel_ctx_proj.weight" not in model.state_dict() or _shape_ok("bel_ctx_proj.weight", FEAT_DIM))
        and ("cond_proj.weight" not in model.state_dict() or _shape_ok("cond_proj.weight", FEAT_DIM))
        and ("deck_pool.q_cond.weight" not in model.state_dict() or _shape_ok("deck_pool.q_cond.weight", FEAT_DIM))
    )
    exact_same_pool = (
        len(target_card_ids) == old_n
        and state_dict["ast_enc.tok_emb.weight"].shape == model.ast_enc.tok_emb.weight.shape
        and state_dict["ast_enc.tok_ids"].shape == model.ast_enc.tok_ids.shape
        and feature_dims_match
        and (
            same_encoded_buffers
            or (
                (base_card_ids is None or target_card_ids == [int(x) for x in base_card_ids])
                and (base_token_vocab is None or target_vocab == base_token_vocab)
            )
        )
    )
    # A/B 对照兼容：K>1 多头 checkpoint 折叠为 K=1 精确集成均值单头
    if ("pol_out.weight" in state_dict and "pol_out.weight" in model.state_dict()
            and state_dict["pol_out.weight"].shape[0] > 1 and model.pol_out.weight.shape[0] == 1):
        eff_w = state_dict["pol_out.weight"].float()
        if "pol_prior_weight" in state_dict and state_dict["pol_prior_weight"].shape == eff_w.shape:
            eff_w = eff_w + state_dict["pol_prior_weight"].float()
        state_dict["pol_out.weight"] = eff_w.mean(dim=0, keepdim=True).to(state_dict["pol_out.weight"].dtype)
        state_dict["pol_out.bias"] = state_dict["pol_out.bias"].float().mean(dim=0, keepdim=True).to(state_dict["pol_out.bias"].dtype)
        if "pol_prior_weight" in state_dict:
            state_dict["pol_prior_weight"] = torch.zeros_like(model.state_dict()["pol_prior_weight"])
        for drop_k in list(state_dict.keys()):
            if drop_k.startswith(("pol_member_", "wdl_member_", "wdl_prior_")):
                del state_dict[drop_k]
    # Phase 1.4 兼容：单头 pol_out checkpoint 自动平滑扩展至 K=4 多头
    if ("pol_out.weight" in state_dict and "pol_out.weight" in model.state_dict()
            and state_dict["pol_out.weight"].shape[0] == 1 and model.pol_out.weight.shape[0] > 1):
        k_heads = model.pol_out.weight.shape[0]
        w0 = state_dict["pol_out.weight"].repeat(k_heads, 1)
        b0 = state_dict["pol_out.bias"].repeat(k_heads)
        gen = torch.Generator(device=w0.device).manual_seed(42)
        jitter = torch.randn(w0.shape, generator=gen, device=w0.device, dtype=w0.dtype) * 1e-3
        jitter[0].zero_()
        state_dict["pol_out.weight"] = w0 + jitter
        state_dict["pol_out.bias"] = b0
    weight_keys = set(model.state_dict())
    unavailable = weight_keys - state_dict.keys()
    if exact_same_pool and state_dict.keys() <= weight_keys and all(
        k.startswith(("transition_head.", "dyn_scalar_head.", "dyn_hand_head.", "dual_clock_head.", "v7_", "pol_member_", "wdl_member_", "wdl_prior_")) or k in ("bel_ctx_out.weight", "pol_prior_weight") for k in unavailable
    ) and all(
        model.state_dict()[key].shape == value.shape for key, value in state_dict.items()
    ):
        model.load_state_dict(state_dict, strict=not unavailable)
        return False

    old_id_to_idx = {}
    if base_card_ids and len(base_card_ids) == old_n:
        old_id_to_idx = {int(cid): idx for idx, cid in enumerate(base_card_ids)}
    elif len(target_card_ids) == old_n:
        old_id_to_idx = {int(cid): idx for idx, cid in enumerate(target_card_ids)}

    new_sd = model.state_dict()
    with torch.no_grad():
        for k, v_new in new_sd.items():
            if k in (
                "ast_enc.tok_ids", "ast_enc.depths", "ast_enc.num_vals",
                "ast_enc.ast_pad", "ast_enc.card_meta",
                "ast_enc.tree_edge_type", "ast_enc.tree_rel_depth",
            ):
                continue
            if k not in state_dict:
                continue
            v_old = state_dict[k]
            if v_old.shape == v_new.shape and k not in (
                "ast_enc.tok_emb.weight",
                "ast_enc.id_residual",
                "bel_obs.weight",
                "bel_deck.weight",
                "bel_deck.bias",
                "bel_prototypes.weight",
            ):
                new_sd[k] = v_old
            elif k == "feat_proj.weight":
                # FEAT_DIM 扩维后的**列补齐**（旧 [d, 28] -> 新 [d, 30]）。
                #
                # 不能交给下面的「形状不匹配就跳过」分支：那会保留 nn.Linear 的随机初始化，
                # 相当于把整层已经学好的实体特征投影白送掉，而加载过程不会报任何错。
                # 旧的 28 列按原下标原样搬运，新增列（信仰/纹章面板）置 0 ——
                # 等于「旧模型对新特征先保持无知」，再由重训去学。
                w = torch.zeros_like(v_new)
                copy_cols = min(v_old.shape[1], v_new.shape[1])
                w[:, :copy_cols] = v_old[:, :copy_cols]
                new_sd[k] = w
            elif k == "act_feat_proj.weight":
                w = torch.zeros_like(v_new)
                copy_cols = min(v_old.shape[1], v_new.shape[1])
                w[:, :copy_cols] = v_old[:, :copy_cols]
                new_sd[k] = w
            elif k in ("bel_slot_feat.weight", "bel_ctx_proj.weight", "cond_proj.weight", "deck_pool.q_cond.weight"):
                # 实体特征扩维时原样保留前 copy_cols 列，新增特征列置 0
                w = torch.zeros_like(v_new)
                copy_cols = min(v_old.shape[1], v_new.shape[1])
                w[:, :copy_cols] = v_old[:, :copy_cols]
                new_sd[k] = w
            elif k == "ast_enc.tok_emb.weight":
                unk_row = v_old[1:2] if v_old.shape[0] > 1 else torch.zeros_like(v_new[:1])
                mapped = unk_row.expand_as(v_new).clone()
                if v_old.shape[0] > 0 and v_new.shape[0] > 0:
                    mapped[0] = v_old[0]
                if base_token_vocab and target_vocab:
                    for tok_name, new_tid in target_vocab.items():
                        n_tid = int(new_tid)
                        old_tid = base_token_vocab.get(tok_name, -1)
                        if 0 <= n_tid < v_new.shape[0] and 0 <= int(old_tid) < v_old.shape[0]:
                            mapped[n_tid] = v_old[int(old_tid)]
                else:
                    copy_rows = min(v_old.shape[0], v_new.shape[0])
                    mapped[:copy_rows] = v_old[:copy_rows]
                new_sd[k] = mapped
            elif k == "ast_enc.id_residual":
                res = torch.zeros_like(v_new)
                for new_i, cid in enumerate(target_card_ids):
                    old_i = old_id_to_idx.get(cid, -1)
                    if 0 <= old_i < old_n:
                        res[new_i] = v_old[old_i]
                new_sd[k] = res
            elif k == "bel_obs.weight":
                w = torch.zeros_like(v_new)
                for new_i, cid in enumerate(target_card_ids):
                    old_i = old_id_to_idx.get(cid, -1)
                    if 0 <= old_i < old_n:
                        w[:, new_i] = v_old[:, old_i]
                new_sd[k] = w
            elif k.startswith("bel_prototype_gate.") and model.clan_deck_context and v_old.shape[0] == 8:
                paired = v_old.reshape(4, 2, *v_old.shape[1:]).mean(dim=1)
                new_sd[k] = paired.repeat(8, *([1] * (v_old.ndim - 1)))
            elif k in ("bel_deck.weight", "bel_prototypes.weight"):
                if k == "bel_prototypes.weight" and model.clan_deck_context and v_old.shape[1] == 8:
                    v_old = v_old.reshape(-1, 4, 2).mean(dim=2).repeat(1, 8)
                w = torch.zeros_like(v_new)
                for new_i, cid in enumerate(target_card_ids):
                    old_i = old_id_to_idx.get(cid, -1)
                    if 0 <= old_i < old_n:
                        w[new_i] = v_old[old_i]
                new_sd[k] = w
            elif k == "bel_deck.bias":
                default_bias = -2.30
                if (
                    "clan_emb.weight" in state_dict
                    and "bel_obs.bias" in state_dict
                    and "bel_hid.weight" in state_dict
                    and "bel_hid.bias" in state_dict
                    and "bel_deck.weight" in state_dict
                    and v_old.numel() == state_dict["bel_deck.weight"].shape[0]
                    and state_dict["clan_emb.weight"].shape[0] >= 8
                ):
                    c_emb = state_dict["clan_emb.weight"][1:8]
                    b_obs0 = state_dict["bel_obs.bias"].unsqueeze(0).expand(7, -1)
                    b_in0 = torch.cat([c_emb, b_obs0], dim=-1)
                    b_h0 = F.silu(F.linear(b_in0, state_dict["bel_hid.weight"], state_dict["bel_hid.bias"]))
                    logits0 = F.linear(b_h0, state_dict["bel_deck.weight"], v_old)
                    if base_card_ids and len(base_card_ids) == old_n:
                        old_non_tok = torch.tensor(
                            [cid < 90000000 for cid in base_card_ids],
                            dtype=torch.bool,
                            device=logits0.device,
                        )
                        if old_non_tok.any():
                            logits0 = logits0[:, old_non_tok]
                    default_bias = float(logits0.median().clamp(-3.2, -1.6).item())
                b = torch.full_like(v_new, default_bias)
                for new_i, c_entry in enumerate(target_cards):
                    cid = int(c_entry["cardId"])
                    old_i = old_id_to_idx.get(cid, -1)
                    if 0 <= old_i < old_n:
                        b[new_i] = v_old[old_i]
                    elif c_entry.get("isToken", False):
                        b[new_i] = -8.0
                new_sd[k] = b

    model.load_state_dict(new_sd)
    return True


def infer_model_config_from_checkpoint(ckpt_path: Optional[str]) -> Tuple[int, int, int, int]:
    """从任意 .pt 检查点自动推断 (d_model, n_heads, n_layers, arch_version)，兼容 V1/V2 及任意扩容规格。"""
    if not ckpt_path or not os.path.isfile(ckpt_path):
        return DEFAULT_D_MODEL, DEFAULT_N_HEADS, DEFAULT_N_LAYERS, DEFAULT_ARCH_VERSION
    sd = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    d_model = int(sd["feat_proj.weight"].shape[0]) if "feat_proj.weight" in sd else DEFAULT_D_MODEL
    block_ids = [int(k.split(".")[1]) for k in sd.keys() if k.startswith("blocks.") and k.split(".")[1].isdigit()]
    n_layers = (max(block_ids) + 1) if block_ids else DEFAULT_N_LAYERS
    arch_version = 5 if "omega_v5_mode" in sd else (2 if "blocks.0.q_norm.weight" in sd else 1)
    if arch_version >= 2 and "blocks.0.q_norm.weight" in sd:
        head_dim = int(sd["blocks.0.q_norm.weight"].shape[0])
        n_heads = max(1, d_model // max(1, head_dim))
    else:
        n_heads = DEFAULT_N_HEADS if d_model % DEFAULT_N_HEADS == 0 else 4
    return d_model, n_heads, n_layers, arch_version


def configure_rule_ablation(model, bank, indices, mode):
    if not indices or mode not in ("attributes", "shuffled"):
        raise ValueError("A rule ablation requires held-out card indices and a supported mode")
    indices = sorted(set(indices))
    if indices[0] < 0 or indices[-1] >= model.num_cards:
        raise ValueError("Rule ablation card index is outside the AST bank")
    encoder = model.ast_enc
    if mode == "attributes":
        encoder.suppress_rules = torch.zeros(model.num_cards, dtype=torch.bool, device=encoder.depths.device)
        encoder.suppress_rules[indices] = True
        return
    if len(indices) < 2:
        raise ValueError("Shuffled rules require at least two distinct held-out cards")
    cards = bank["cards"]
    shuffled = [dict(card) for card in cards]
    for dest, source in zip(indices, indices[1:] + indices[:1]):
        for field in ("tokens", "orderedRules", "ruleDescription"):
            if field in cards[source]:
                shuffled[dest][field] = cards[source][field]
    # Only copy the encoding inputs. Learned parameters and metadata stay frozen.
    replacement = SymbolicAstEncoder(dict(bank, cards=shuffled, explicitAstParents=bool(encoder.ast_parent_mode.item())),
                                     d_model=model.d_model).to(encoder.depths.device)
    for field in ("tok_ids", "depths", "num_vals", "ast_pad", "tree_edge_type", "tree_rel_depth", "_ast_lengths"):
        setattr(encoder, field, getattr(replacement, field))
    encoder._refresh_pad_cache()
    if encoder.ordered is not None:
        encoder.ordered.ids = replacement.ordered.ids


def use_checkpoint_semantics(bank, checkpoint):
    if checkpoint and os.path.isfile(checkpoint):
        weights = torch.load(checkpoint, map_location="cpu", weights_only=True)
        modes = {1: "id", 2: "text"}
        marker = weights.get("ast_enc.semantic_mode_id")
        bank["semanticMode"] = modes[int(marker)] if marker is not None else (
            "ordered" if "ast_enc.ordered.embedding.weight" in weights else "legacy")
        bank["deepAstAttention"] = "ast_enc.tree_rel_position_bias.weight" in weights
        bank["astMetaRootOutput"] = bool(weights.get("ast_enc.meta_root_output_mode", False))
        ast_flags = weights.get("ast_enc.ast_flags_buf")
        if ast_flags is not None and len(ast_flags) == 3:
            bank["astTreeBias"] = bool(int(ast_flags[0]))
            bank["astMetaRoot"] = bool(int(ast_flags[1]))
            bank["astRelPos"] = bool(int(ast_flags[2]))
        bank["semanticDeckBelief"] = "bel_card_query.weight" in weights
        bank["actionSetBlock"] = "action_attn.ffn_gate.weight" in weights
        bank["slotCapacity"] = "slot_capacity_mode" in weights
        bank["historyBelief"] = "bel_history_proj.weight" in weights
        bank["omegaV4"] = ("omega_v5_mode" in weights) or ("omega_v4_mode" in weights)
        bank["sv2RuleFeatures"] = "sv2_rule_feature_mode" in weights
        bank["clanDeckContext"] = "deck_pool.q_cond.weight" in weights


def _start_parent_watchdog():
    """父进程（C# 宿主）一死就自杀，杜绝孤儿 python.exe 长期占住显存。

    C# 侧以 RedirectStandardInput=True 启动本进程，因此 stdin 是一条只有父进程持有的管道：
    父进程正常退出或被强杀时管道关闭 → 这里读到 EOF → 立即清理退出。
    若 stdin 不可用（例如手工从终端启动调试），则保持静默不干预。
    """
    import sys

    def _watch():
        try:
            while True:
                chunk = sys.stdin.buffer.read(1)
                if chunk == b"":
                    break
        except Exception:
            pass
        os._exit(0)

    try:
        t = threading.Thread(target=_watch, daemon=True, name="omega-parent-watchdog")
        t.start()
    except Exception:
        pass


def fixed_batch_forward(inputs, size, forward):
    """Run independent rows with one declared physical shape, preserving order."""
    if size == 0:
        return forward(inputs)
    if not 1 <= size <= 256 or not inputs or not inputs[0].shape[0]:
        raise ValueError("Fixed policy batch must be in [1,256] with nonempty inputs")
    count = inputs[0].shape[0]
    if any(value.shape[0] != count for value in inputs):
        raise ValueError("Policy input batch dimensions differ")
    outputs = []
    for start in range(0, count, size):
        part = tuple(value[start:start + size] for value in inputs)
        rows = part[0].shape[0]
        if rows < size:
            # Repeat a valid row: dummy all-masked rows can create NaNs.
            part = tuple(torch.cat((value, value[:1].expand(size - rows, *value.shape[1:])), dim=0) for value in part)
        # CUDA Graph output storage is reused by the next replay.
        outputs.append(forward(part)[:rows].clone())
    return torch.cat(outputs, dim=0)


class CudaInferenceGraphs:
    """Fixed-shape inference graphs owned by one frozen model and serialized consumer."""
    def __init__(self, forward, limit=32, pool=None, *, autocast_dtype=None):
        self.forward = forward
        self.limit = limit
        self.pool = pool
        self.autocast_dtype = autocast_dtype
        self.entries = OrderedDict()
        self.hits = self.captures = self.eager_fallbacks = 0

    def __call__(self, inputs, physical_batch=0):
        count = inputs[0].shape[0]
        size = physical_batch or count
        key = tuple(((size, *t.shape[1:]), t.dtype) for t in inputs)
        device = torch.cuda.current_device()

        def stage(destinations, pad_tail: bool):
            for target, source in zip(destinations, inputs):
                target[:count].copy_(source, non_blocking=True)
                if pad_tail and count < size:
                    target[count:].copy_(target[:1].expand(size - count, *target.shape[1:]))
        if key not in self.entries:
            if len(self.entries) >= self.limit:
                torch.cuda.synchronize(device)
                self.entries.popitem(last=False)
            static_inputs = tuple(torch.empty(shape, dtype=dtype, device=device) for shape, dtype in key)
            stage(static_inputs, pad_tail=True)
            warmup = torch.cuda.Stream()
            warmup.wait_stream(torch.cuda.current_stream())
            amp = self.autocast_dtype is not None
            with torch.cuda.stream(warmup), torch.autocast("cuda", dtype=self.autocast_dtype, enabled=amp, cache_enabled=False):
                for _ in range(3):
                    self.forward(*static_inputs)
            torch.cuda.current_stream().wait_stream(warmup)
            graph = torch.cuda.CUDAGraph()
            # cuBLAS can initialize its workspace per stream. Capture on the stream
            # that performed warmup and leave independent workers on other GPUs free.
            with torch.cuda.graph(graph, pool=self.pool, stream=warmup, capture_error_mode="thread_local"):
                with torch.autocast("cuda", dtype=self.autocast_dtype, enabled=amp, cache_enabled=False):
                    output = self.forward(*static_inputs)
            self.entries[key] = (graph, static_inputs, output)
            self.captures += 1
            graph.replay()
            return output[:count]
        else:
            self.entries.move_to_end(key)
            self.hits += 1
            graph, static_inputs, output = self.entries[key]
            # 261.md 5.1 修复：缓存命中时 static_inputs[count:] 已含上次合法非 NaN 行，跳过 11–12 次冗余 D2D 填充拷贝
            stage(static_inputs, pad_tail=False)
            graph.replay()
            return output[:count]


def serve_cuda_daemon(ast_bank_path: str, ckpt_path: Optional[str], export_rnet_path: Optional[str], port: int,
                      fp16: bool = False, zero_shot_indices=(), opponent_checkpoints=(), shared_directory=None):
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA 不可用：拒绝以 CPU 模式冒充 CUDA 推理守护进程。"
            "请检查 OMEGA_PYTHON 指向的解释器是否安装了 CUDA 版 torch，或设置 OMEGA_USE_CUDA=0 显式使用纯 C# SIMD。"
        )
    _start_parent_watchdog()
    # Default TF32 enabled on CUDA for Tensor Core throughput while staying well within PPO ratio_tol (1e-2).
    allow_tf32 = fp16 or os.environ.get("OMEGA_DAEMON_TF32", "1") != "0"
    torch.set_float32_matmul_precision("high" if allow_tf32 else "highest")
    torch.backends.cudnn.allow_tf32 = allow_tf32
    use_bf16_daemon = os.environ.get("OMEGA_DAEMON_BF16", "1") != "0"
    use_graph_buckets = os.environ.get("OMEGA_GRAPH_BUCKETS", "1") != "0"
    graph_buckets = (1, 2, 4, 8, 16, 24, 32, 48, 64, 96, 128, 192, 256)
    with open(ast_bank_path, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    d_model, n_heads, n_layers, arch_version = infer_model_config_from_checkpoint(ckpt_path)
    models = []
    for checkpoint in (ckpt_path, *opponent_checkpoints):
        bank = dict(ast_bank)
        use_checkpoint_semantics(bank, checkpoint)
        models.append((checkpoint, bank, infer_model_config_from_checkpoint(checkpoint)))
    use_graphs = os.environ.get("OMEGA_CUDA_GRAPHS", "1") != "0"
    multi_gpu = os.environ.get("OMEGA_MULTI_GPU", "1") != "0"
    gpu_count = torch.cuda.device_count() if multi_gpu else 1
    devices = [torch.device(f"cuda:{i}") for i in range(max(1, gpu_count))]

    def load_worker_model(dev, checkpoint, bank, config, export, graph_pool=None):
        torch.manual_seed(20260417)
        width, heads, layers, version = config
        pol_heads = DEFAULT_POL_HEADS
        if checkpoint and os.path.isfile(checkpoint):
            _ckpt_sd = torch.load(checkpoint, map_location="cpu", weights_only=True)
            if "pol_out.weight" in _ckpt_sd:
                pol_heads = int(_ckpt_sd["pol_out.weight"].shape[0])
            del _ckpt_sd
        m = ReshadowOmegaModel(bank, d_model=width, n_heads=heads, n_layers=layers, arch_version=version, pol_heads=pol_heads).to(dev)
        if checkpoint and os.path.exists(checkpoint):
            load_compatible_state_dict(m, checkpoint, bank, dev)
        m.eval()
        holdout = None
        if zero_shot_indices:
            if any(i < 0 or i >= m.num_cards for i in zero_shot_indices):
                raise ValueError("CUDA holdout card index is outside the AST bank")
            holdout = torch.zeros(m.num_cards, dtype=torch.bool, device=dev)
            holdout[list(zero_shot_indices)] = True
        if export and export_rnet_path:
            m.export_rnet(export_rnet_path, zero_shot_mask=holdout)
        with torch.no_grad():
            ast_only_t, full_t = m.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=holdout)
            m.inference_zs_table = m.ast_enc.full_norm(ast_only_t)
        # 263.md 6.2：预计算卡表后剥离推理期无用的 AST 编码器与训练专属头，释放守护进程 VRAM
        for _unused in ("ast_enc", "priv_deck_pool", "priv_slot_proj", "priv_kv_norm",
                        "priv_cross_attn", "priv_query_pool", "priv_wdl_head",
                        "aux_head", "transition_head", "hl_gauss_head",
                        "dyn_scalar_head", "dyn_hand_head", "dual_clock_head"):
            if hasattr(m, _unused):
                delattr(m, _unused)
        dev_amp_dtype = cuda_amp_dtype(dev) if fp16 and use_bf16_daemon else torch.float16
        if fp16:
            # 261.md 5.1 修复：F.rms_norm 内部已在 FP32 累加方差，推理期保持 RMSNorm 在 dev_amp_dtype 消除 34 次/步冗余 cast
            m.to(dtype=dev_amp_dtype)
            ast_only_t = ast_only_t.to(dev_amp_dtype)
            full_t = full_t.to(dev_amp_dtype)
            m.inference_zs_table = m.inference_zs_table.to(dev_amp_dtype)

        def make_forward(model_ref, ast_t, full_table_ref, holdout_mask):
            def _fwd(*inputs, output_mode=0, override_deck_posterior=None, head_idx=None, all_heads=False):
                c_idx = inputs[0].long()
                p_msk = inputs[1]
                e_fts = inputs[2]
                own_b = inputs[3].float()
                opp_b = inputs[4].float()
                clan = inputs[5].long()
                state = (c_idx, p_msk, e_fts, own_b, opp_b, clan)
                if output_mode == 1:
                    return model_ref.encode_state(
                        *state, precomputed_tables=(ast_t, full_table_ref), zero_shot_mask=holdout_mask,
                        output_mode=1, override_deck_posterior=override_deck_posterior,
                        head_idx=head_idx)[2].float()
                act_inputs = (inputs[6].long(), inputs[7].long(), inputs[8].long(), inputs[9], inputs[10])
                x_enc, _, wdl_p, _, deck_post, slots, _ = model_ref.encode_state(
                    *state, training_mode=False, precomputed_tables=(ast_t, full_table_ref),
                    zero_shot_mask=holdout_mask, output_mode=output_mode,
                    override_deck_posterior=override_deck_posterior,
                    compact_slot_output=(output_mode == 0), head_idx=head_idx)
                if all_heads:
                    _, _, pol_all, _ = model_ref.score_actions(x_enc, *act_inputs, head_idx=None, return_extras=True)
                    pol = pol_all.permute(0, 2, 1).reshape(pol_all.shape[0], -1)
                else:
                    pol, _ = model_ref.score_actions(x_enc, *act_inputs, head_idx=head_idx)
                if output_mode == 2:
                    return pol.float()
                if output_mode == 3:
                    return torch.cat([wdl_p.float(), pol.float()], dim=-1)
                if slots is not None:
                    top_p, top_i, compact_order, compact_active = slots
                    active = compact_active & (top_p > 0)
                    slot_scores = torch.zeros_like(c_idx, dtype=torch.float32).scatter_add(1, compact_order, top_p.float() * active)
                    slot_indices = torch.zeros_like(c_idx, dtype=torch.float32).scatter_add(1, compact_order, (top_i + 1).float() * active) - 1
                else:
                    slot_scores = torch.zeros_like(c_idx, dtype=torch.float32)
                    slot_indices = torch.full_like(c_idx, -1, dtype=torch.float32)
                return torch.cat([wdl_p.float(), pol.float(), deck_post.float(), slot_scores, slot_indices], dim=-1)
            return _fwd

        fwd_fn = make_forward(m, ast_only_t, full_t, holdout)
        fwds = {}
        for mode in (0, 1, 2, 3):
            fwds[(mode, False)] = (lambda *inputs, f=fwd_fn, mode=mode: f(*inputs, output_mode=mode, override_deck_posterior=None, head_idx=None))
            # 263.md 6.2：OMG8 (override_deck_posterior) 接入独立 CUDA Graph 路由，不再退回 Eager
            fwds[(mode, True)] = (lambda *inputs, f=fwd_fn, mode=mode: f(*inputs[:-1], output_mode=mode, override_deck_posterior=inputs[-1], head_idx=None))
        if m.pol_heads > 1:
            for mode in (0, 1, 2, 3):
                if mode != 1:
                    wire_all = mode | 0x100
                    fwds[(wire_all, False)] = (lambda *inputs, f=fwd_fn, mode=mode: f(*inputs, output_mode=mode, override_deck_posterior=None, all_heads=True))
                    fwds[(wire_all, True)] = (lambda *inputs, f=fwd_fn, mode=mode: f(*inputs[:-1], output_mode=mode, override_deck_posterior=inputs[-1], all_heads=True))
                for h in range(m.pol_heads):
                    wire_mode = mode | ((h + 1) << 4)
                    fwds[(wire_mode, False)] = (lambda *inputs, f=fwd_fn, mode=mode, h=h: f(*inputs, output_mode=mode, override_deck_posterior=None, head_idx=h))
                    fwds[(wire_mode, True)] = (lambda *inputs, f=fwd_fn, mode=mode, h=h: f(*inputs[:-1], output_mode=mode, override_deck_posterior=inputs[-1], head_idx=h))
        grps = {key: CudaInferenceGraphs(forward, limit=32, pool=graph_pool, autocast_dtype=dev_amp_dtype if fp16 else None)
                for key, forward in fwds.items()} if use_graphs else {}
        return m.num_cards, fwds, grps, dev_amp_dtype

    workers = []
    for idx, dev in enumerate(devices):
        forwards, graphs = {}, {}
        with torch.cuda.device(dev):
            graph_pool = torch.cuda.graph_pool_handle() if use_graphs else None
        dev_amp = torch.float16
        for model_id, (checkpoint, bank, config) in enumerate(models):
            card_count, model_forwards, model_graphs, dev_amp = load_worker_model(
                dev, checkpoint, bank, config, idx == model_id == 0, graph_pool=graph_pool)
            if card_count != len(ast_bank["cards"]):
                raise ValueError("CUDA opponents must share the actor vocabulary")
            forwards.update({(model_id, mode, has_ov): forward for (mode, has_ov), forward in model_forwards.items()})
            graphs.update({(model_id, mode, has_ov): graph for (mode, has_ov), graph in model_graphs.items()})
        workers.append({"device": dev, "amp_dtype": dev_amp, "forwards": forwards, "graphs": graphs, "lock": threading.Lock()})
    device = devices[0]
    fixed_policy_batch = int(os.environ.get("OMEGA_POLICY_FIXED_BATCH", "0"))
    fixed_inference_batch = int(os.environ.get("OMEGA_INFERENCE_FIXED_BATCH", "0"))
    if not 0 <= fixed_policy_batch <= 128:
        raise ValueError("OMEGA_POLICY_FIXED_BATCH must be in [0,128]")
    if not 0 <= fixed_inference_batch <= 128:
        raise ValueError("OMEGA_INFERENCE_FIXED_BATCH must be in [0,128]")

    num_cards = len(ast_bank["cards"])
    item_bytes = (
        MAX_TOKENS * 2
        + MAX_TOKENS * 1
        + MAX_TOKENS * FEAT_DIM * 4
        + num_cards
        + num_cards
        + 2
        + MAX_ACTIONS * 3
        + MAX_ACTIONS * ACT_FEAT_DIM * 4
        + MAX_ACTIONS * 1
    )

    dt_item = np.dtype([
        ("card_idx", "<i2", (MAX_TOKENS,)),
        ("pad_mask", "u1", (MAX_TOKENS,)),
        ("feats", "<f4", (MAX_TOKENS, FEAT_DIM)),
        ("own_bag", "u1", (num_cards,)),
        ("opp_bag", "u1", (num_cards,)),
        ("opp_clan", "u1"),
        ("act_count", "u1"),
        ("act_kind", "u1", (MAX_ACTIONS,)),
        ("act_src", "u1", (MAX_ACTIONS,)),
        ("act_dst", "u1", (MAX_ACTIONS,)),
        ("act_feats", "<f4", (MAX_ACTIONS, ACT_FEAT_DIM)),
        ("legal_mask", "u1", (MAX_ACTIONS,)),
    ])
    assert dt_item.itemsize == item_bytes, f"{dt_item.itemsize} != {item_bytes}"
    dt_state = np.dtype(dt_item.descr[:6])
    wide_dtypes = {
        width: np.dtype(dt_state.descr + [
            ("act_kind", "u1", (width,)), ("act_src", "u1", (width,)), ("act_dst", "u1", (width,)),
            ("act_feats", "<f4", (width, ACT_FEAT_DIM)), ("legal_mask", "u1", (width,)),
        ]) for width in (128, 256, 512, 1024, 2048, 4096)
    }
    request_modes = {
        0x4F4D4732: 0, 0x4F4D4733: 1, 0x4F4D4734: 2,
        0x4F4D4735: 0, 0x4F4D4736: 1, 0x4F4D4737: 0, 0x4F4D4738: 0,
        0x4F4D4739: 3,  # OMG9: 64-action PolicyValue (3 + 64 floats)
    }
    staging_capacity = graph_buckets[-1]
    host_columns = (
        ("card_idx", torch.int16), ("pad_mask", torch.bool), ("feats", torch.float32),
        ("own_bag", torch.uint8), ("opp_bag", torch.uint8), ("opp_clan", torch.int16),
        ("act_kind", torch.uint8), ("act_src", torch.uint8), ("act_dst", torch.uint8),
        ("act_feats", torch.float32), ("legal_mask", torch.bool),
    )
    for worker in workers:
        staging_slots = queue.LifoQueue(maxsize=4)
        for _ in range(staging_slots.maxsize):
            # 265.md §3.3.11：dt_item 动作容量 staging_capacity*64=16384 已覆盖全部 action_width<=512 的 batch_cap，单卡立省 ~51MB 锁页内存
            staging = [
                (name, torch.empty((staging_capacity, *dt_item.fields[name][0].shape),
                                   dtype=dtype, pin_memory=True))
                for name, dtype in host_columns
            ]
            wide_staging = [
                (name, torch.empty((2, *wide_dtypes[4096].fields[name][0].shape), dtype=dtype, pin_memory=True))
                for name, dtype in host_columns[6:]
            ]
            override_staging = torch.empty((staging_capacity, num_cards), dtype=torch.float32, pin_memory=True)
            output = torch.empty((staging_capacity, 3 + 4096 + num_cards + 2 * MAX_TOKENS),
                                 dtype=torch.float32, pin_memory=True)
            with torch.cuda.device(worker["device"]):
                done_event = torch.cuda.Event()
            staging_slots.put((staging, wide_staging, override_staging, output, done_event))
        worker["staging_slots"] = staging_slots

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(32)
    print(f"READY port={port} device={device} gpus={len(workers)} models={len(models)} arch=v{arch_version} d={d_model} L={n_layers} cards={num_cards} cuda_graphs={use_graphs} fixed_batch={fixed_inference_batch} fixed_policy_batch={fixed_policy_batch}", flush=True)

    gpu_lock = threading.Lock()
    capture_root = os.environ.get("OMEGA_DAEMON_CAPTURE_DIR")
    capture_directory = os.path.join(capture_root, str(os.getpid())) if capture_root else None
    captured_items = 0
    if capture_directory:
        os.makedirs(capture_directory, exist_ok=False)
        import hashlib
        def capture_digest(path):
            with open(path, "rb") as source:
                return hashlib.sha256(source.read()).hexdigest()
        metadata = {"protocol": "OMG2-capture-v1", "cards": num_cards,
                    "astSha256": capture_digest(ast_bank_path),
                    "checkpointSha256": capture_digest(ckpt_path)}
        with open(os.path.join(capture_directory, "manifest.json"), "w", encoding="utf-8") as capture_manifest:
            json.dump(metadata, capture_manifest)

    # 吞吐归因用：只累计、不记录明细，按批数周期性打一行汇总。
    # 默认关闭，设置 OMEGA_DAEMON_STATS=1 才输出 —— 生产路径零影响。
    stats_on = os.environ.get("OMEGA_DAEMON_STATS") == "1"
    stats_lock = threading.Lock()
    stats = {"batches": 0, "items": 0, "physical_items": 0, "gpu_s": 0.0, "h2d_s": 0.0, "wait_s": 0.0}

    device_items = [0] * len(workers)

    def record_stats(device_index, n_items, physical_items, wait_s, h2d_s, gpu_s):
        with stats_lock:
            stats["batches"] += 1
            stats["items"] += n_items
            device_items[device_index] += n_items
            stats["physical_items"] += physical_items
            stats["wait_s"] += wait_s
            stats["h2d_s"] += h2d_s
            stats["gpu_s"] += gpu_s
            if stats["batches"] % 20 != 0:
                return
            b = stats["batches"]
            i = stats["items"]
            line = (
                f"batches={b} items={i} physical_items={stats['physical_items']} avg_batch={i / b:.1f} "
                f"items_by_device={','.join(map(str, device_items))} "
                f"graph_hits={sum(g.hits for wk in workers for g in wk['graphs'].values())} "
                f"graph_captures={sum(g.captures for wk in workers for g in wk['graphs'].values())} "
                f"eager_fallbacks={sum(g.eager_fallbacks for wk in workers for g in wk['graphs'].values())} "
                f"gpu_ms_per_batch={stats['gpu_s'] / b * 1e3:.2f} "
                f"h2d_ms_per_batch={stats['h2d_s'] / b * 1e3:.2f} "
                f"lockwait_ms_per_batch={stats['wait_s'] / b * 1e3:.2f} "
                f"items_per_s={i / max(1e-9, stats['gpu_s'] + stats['h2d_s'] + stats['wait_s']):.1f}"
            )
        # C# 侧只读 stdout 找 READY，其余行会被吞掉，所以统计必须落文件。
        path = os.environ.get("OMEGA_DAEMON_STATS_FILE")
        if path:
            try:
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except OSError:
                pass

    worker_rr = 0

    def pick_worker(preferred_slot: int):
        nonlocal worker_rr
        if len(workers) == 1:
            return workers[0]
        for idx in range(len(workers)):
            cand = workers[(preferred_slot + idx) % len(workers)]
            if not cand["lock"].locked():
                return cand
        with stats_lock:
            chosen = workers[worker_rr % len(workers)]
            worker_rr += 1
        return chosen

    def handle_client(conn: socket.socket, worker_slot: int):
        nonlocal captured_items
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        shared = None
        shared_path = None
        payload = None
        try:
            while True:
                hdr = recv_exact(conn, 12)
                if not hdr or len(hdr) != 12:
                    break
                magic, bsz, c_cnt = struct.unpack("<iii", hdr)
                if magic == 0x4F4D5348:
                    if shared is not None or not shared_directory or not 0 < bsz <= 128 * 1024 * 1024:
                        break
                    identifier = recv_exact(conn, 32)
                    if not identifier or len(identifier) != 32 or any(ch not in b"0123456789abcdef" for ch in identifier):
                        break
                    path = os.path.join(shared_directory, identifier.decode("ascii") + ".ipc")
                    with open(path, "r+b") as mapping_file:
                        if os.fstat(mapping_file.fileno()).st_size != bsz:
                            break
                        shared = mmap.mmap(mapping_file.fileno(), bsz, access=mmap.ACCESS_WRITE)
                        shared_path = path
                    conn.sendall(struct.pack("<i", magic))
                    continue
                if magic == 0x51554954:  # 'QUIT'
                    conn.close()
                    os._exit(0)
                if magic not in request_modes or c_cnt != num_cards or not 1 <= bsz <= 4096:
                    break
                output_mode = request_modes[magic]
                raw_output_mode = output_mode
                action_width = MAX_ACTIONS
                model_id = 0
                has_override_post = magic == 0x4F4D4738
                if magic in (0x4F4D4735, 0x4F4D4737, 0x4F4D4738):
                    extension_size = 8 if magic == 0x4F4D4735 else 9
                    extra = recv_exact(conn, extension_size)
                    if not extra or len(extra) != extension_size:
                        break
                    action_width, raw_output_mode = struct.unpack_from("<ii", extra)
                    output_mode = raw_output_mode & 0xF
                    if magic in (0x4F4D4737, 0x4F4D4738):
                        model_id = extra[8]
                        if (magic == 0x4F4D4737 and not 0 <= model_id < len(models)) or (
                            magic == 0x4F4D4738 and not 0 <= model_id < len(models)
                        ):
                            break
                        if output_mode == 1 and action_width == MAX_ACTIONS and raw_output_mode == 1:
                            wire_dtype = dt_state
                        elif output_mode in (0, 2, 3) and action_width == MAX_ACTIONS:
                            wire_dtype = dt_item
                        elif output_mode in (0, 2, 3) and action_width in wide_dtypes:
                            wire_dtype = wide_dtypes[action_width]
                        else:
                            break
                    else:
                        if action_width not in wide_dtypes or raw_output_mode not in (0, 2, 3):
                            break
                        wire_dtype = wide_dtypes[action_width]
                else:
                    wire_dtype = dt_state if magic == 0x4F4D4736 else dt_item
                items_bytes = bsz * wire_dtype.itemsize
                override_bytes = bsz * num_cards * 4 if has_override_post else 0
                payload_size = items_bytes + override_bytes
                payload = memoryview(shared)[:payload_size] if shared is not None else recv_exact(conn, payload_size)
                if not payload or len(payload) < payload_size:
                    break

                arr = np.frombuffer(payload, dtype=wire_dtype, count=bsz)
                override_arr = (
                    np.frombuffer(payload, dtype="<f4", count=bsz * num_cards, offset=items_bytes).reshape(bsz, num_cards)
                    if has_override_post else None
                )
                batch_cap = (staging_capacity if action_width == MAX_ACTIONS
                             else max(1, min(32, (8 * 512 ** 2) // action_width ** 2)))
                base_fixed_batch = fixed_policy_batch if output_mode == 2 and fixed_policy_batch else fixed_inference_batch
                physical_batch = base_fixed_batch
                if use_graphs and not physical_batch and use_graph_buckets:
                    physical_batch = next(b for b in graph_buckets if b >= min(bsz, batch_cap))
                physical_batch = min(physical_batch, batch_cap)

                if capture_directory and model_id == 0 and wire_dtype == dt_item:
                    with gpu_lock:
                        if captured_items < 256:
                            destination = os.path.join(capture_directory, f"{captured_items:06d}.bin")
                            with open(destination + ".tmp", "wb") as capture:
                                capture.write(hdr)
                                capture.write(payload)
                                capture.flush()
                                os.fsync(capture.fileno())
                            os.replace(destination + ".tmp", destination)
                            captured_items += bsz
                w = pick_worker(worker_slot)
                w_dev = w["device"]
                w_lock = w["lock"]
                w_forwards = w["forwards"]
                w_graphs = w["graphs"]
                route = (model_id, raw_output_mode, has_override_post)
                if route not in w_forwards:
                    break
                forward = w_graphs[route] if use_graphs else w_forwards[route]
                w_amp_dtype = w["amp_dtype"]
                chunk_size = physical_batch or batch_cap
                responses = None if shared is not None else [struct.pack("<i", bsz)]
                out_chunks = [] if shared is not None else None
                wait_s = h2d_s = gpu_s = physical_items = 0
                for start in range(0, bsz, chunk_size):
                    rows = arr[start:start + chunk_size]
                    count = len(rows)
                    chunk_physical = (
                        min(base_fixed_batch, batch_cap)
                        if base_fixed_batch
                        else (min(next(b for b in graph_buckets if b >= count), batch_cap)
                              if use_graphs and use_graph_buckets else 0)
                    )
                    slots = w["staging_slots"]
                    buffers = slots.get()
                    try:
                        t_stage0 = time.perf_counter()
                        staging, wide_staging, override_staging, output_buffer, done = buffers
                        if output_mode == 1:
                            staging = staging[:6]
                        elif action_width > 512:
                            staging = staging[:6] + wide_staging
                        host_tensors = tuple(
                            tensor.view(-1)[:count * action_width * math.prod(tensor.shape[2:])].view(
                                count, action_width, *tensor.shape[2:]
                            ) if column >= 6 else tensor[:count]
                            for column, (_, tensor) in enumerate(staging)
                        )
                        for (name, _), target in zip(staging, host_tensors):
                            np.copyto(target.numpy(), rows[name], casting="unsafe")
                        if has_override_post:
                            host_ov = override_staging[:count]
                            np.copyto(host_ov.numpy(), override_arr[start:start + count], casting="unsafe")
                            host_tensors += (host_ov,)
                        t_wait0 = time.perf_counter()
                        h2d_s += t_wait0 - t_stage0
                        with w_lock, torch.cuda.device(w_dev), torch.no_grad():
                            with gpu_slice("inference", lambda: torch.cuda.synchronize(w_dev)):
                                t_wait1 = time.perf_counter()
                                if use_graphs:
                                    prediction = forward(host_tensors, chunk_physical)
                                else:
                                    with torch.autocast(device_type="cuda", dtype=w_amp_dtype, enabled=fp16):
                                        inputs = tuple(t.to(w_dev, non_blocking=True) for t in host_tensors)
                                        prediction = fixed_batch_forward(inputs, chunk_physical, lambda batch: forward(*batch))
                                out_cols = prediction.shape[1]
                                host_output = output_buffer.view(-1)[:count * out_cols].view(count, out_cols)
                                host_output.copy_(prediction, non_blocking=True)
                                done.record()
                        done.synchronize()
                        if shared is None:
                            responses.append(host_output.numpy().tobytes())
                        elif bsz <= chunk_size:
                            raw_view = host_output.numpy().view(np.uint8).ravel()
                            total_bytes = 4 + raw_view.size
                            if total_bytes > len(shared):
                                out_chunks = None
                                break
                            rows = arr = override_arr = None
                            payload.release()
                            payload = None
                            shared[:4] = struct.pack("<i", bsz)
                            shared[4:total_bytes] = raw_view
                            out_chunks = total_bytes
                        else:
                            out_chunks.append(host_output.numpy().copy(order="C"))
                        if stats_on:
                            wait_s += t_wait1 - t_wait0
                            gpu_s += time.perf_counter() - t_wait1
                            physical_items += chunk_physical or count
                    except Exception:
                        # A failed submission can still own a DMA read of the host buffers.
                        with w_lock:
                            torch.cuda.synchronize(w_dev)
                        raise
                    finally:
                        slots.put(buffers)
                if stats_on:
                    record_stats(w_dev.index, bsz, physical_items, wait_s, h2d_s, gpu_s)
                if shared is None:
                    conn.sendall(b"".join(responses))
                elif isinstance(out_chunks, int):
                    conn.sendall(struct.pack("<i", out_chunks))
                elif out_chunks is None:
                    break
                else:
                    total_bytes = 4 + sum(chunk.nbytes for chunk in out_chunks)
                    if total_bytes > len(shared):
                        break
                    rows = arr = override_arr = None
                    payload.release()
                    payload = None
                    shared[:4] = struct.pack("<i", bsz)
                    cursor = 4
                    for chunk in out_chunks:
                        raw_view = chunk.view(np.uint8).ravel()
                        end = cursor + raw_view.size
                        shared[cursor:end] = raw_view
                        cursor = end
                    conn.sendall(struct.pack("<i", total_bytes))
        finally:
            if shared is not None:
                rows = arr = override_arr = None
                if isinstance(payload, memoryview):
                    payload.release()
                shared.close()
                try:
                    os.unlink(shared_path)
                except (FileNotFoundError, PermissionError):
                    pass
            conn.close()

    client_seq = 0
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle_client, args=(c, client_seq), daemon=True).start()
        client_seq += 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rule-ablation", choices=["attributes", "shuffled"])
    parser.add_argument("--unseen-id-only", action="store_true",
                        help="Suppress held-out ID residuals while retaining their belief support")
    parser.add_argument("--mode", choices=["init", "adapt", "daemon"], required=True)
    parser.add_argument("--ast-bank", required=True)
    parser.add_argument("--ckpt", default=None)
    parser.add_argument("--out-ckpt", default=None)
    parser.add_argument("--rnet", default=None)
    parser.add_argument("--port", type=int, default=13879)
    parser.add_argument("--fp16", action="store_true")
    parser.add_argument("--zero-shot-indices", nargs="*", type=int, default=None)
    parser.add_argument("--opponent-checkpoint", action="append", default=[])
    parser.add_argument("--shared-memory")
    parser.add_argument("--omega-v4", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--sv2-rule-features", action=argparse.BooleanOptionalAction, default=None,
                        help="Override the public Extra PP and follower feature contract in init/adapt")
    args = parser.parse_args()

    if args.mode == "init":
        torch.manual_seed(20260417)
        with open(args.ast_bank, "r", encoding="utf-8") as f:
            bank = json.load(f)
        bank["omegaV4"] = True
        if args.sv2_rule_features is not None:
            bank["sv2RuleFeatures"] = args.sv2_rule_features
        m = ReshadowOmegaModel(bank)
        if args.ckpt:
            os.makedirs(os.path.dirname(os.path.abspath(args.ckpt)), exist_ok=True)
            torch.save(m.state_dict(), args.ckpt)
        if args.rnet:
            m.export_rnet(args.rnet)
        print(f"INIT_OK cards={m.num_cards} params={sum(p.numel() for p in m.parameters())}")
    elif args.mode == "adapt":
        if not args.ckpt or not os.path.exists(args.ckpt):
            raise FileNotFoundError(f"Base checkpoint not found: {args.ckpt}")
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        with open(args.ast_bank, "r", encoding="utf-8") as f:
            bank = json.load(f)
        torch.manual_seed(20260417)
        use_checkpoint_semantics(bank, args.ckpt)
        if args.sv2_rule_features is not None:
            bank["sv2RuleFeatures"] = args.sv2_rule_features
        dm, nh, nl, av = infer_model_config_from_checkpoint(args.ckpt)
        m = ReshadowOmegaModel(bank, d_model=dm, n_heads=nh, n_layers=nl, arch_version=av).to(dev)
        adapted = load_compatible_state_dict(m, args.ckpt, bank, dev)
        zs_mask = None
        if args.zero_shot_indices:
            zs_mask = torch.zeros(m.num_cards, dtype=torch.bool, device=dev)
            for idx in args.zero_shot_indices:
                if 0 <= int(idx) < m.num_cards:
                    zs_mask[int(idx)] = True
            with torch.no_grad():
                m.ast_enc.id_residual.data[zs_mask] = 0.0
        if args.rule_ablation:
            if args.out_ckpt or not args.rnet:
                parser.error("--rule-ablation requires an inference-only --rnet output")
            configure_rule_ablation(m, bank, args.zero_shot_indices, args.rule_ablation)
        m.eval()
        if args.out_ckpt:
            os.makedirs(os.path.dirname(os.path.abspath(args.out_ckpt)), exist_ok=True)
            torch.save(m.state_dict(), args.out_ckpt)
        if args.rnet:
            m.export_rnet(args.rnet, zero_shot_mask=None if args.unseen_id_only else zs_mask)
        print(f"ADAPT_OK cards={m.num_cards} adapted={adapted}")
    elif args.mode == "daemon":
        forced_ckpt = os.environ.get("OMEGA_FORCE_DAEMON_CKPT", "").strip()
        if forced_ckpt:
            if not os.path.exists(forced_ckpt):
                raise FileNotFoundError(f"OMEGA_FORCE_DAEMON_CKPT not found: {forced_ckpt}")
            if os.path.abspath(forced_ckpt) != os.path.abspath(args.ckpt or ""):
                import sys
                print(f"[Omega] OMEGA_FORCE_DAEMON_CKPT override: {args.ckpt} -> {forced_ckpt}", file=sys.stderr, flush=True)
            args.ckpt = forced_ckpt
        serve_cuda_daemon(args.ast_bank, args.ckpt, args.rnet, args.port, fp16=args.fp16,
                          opponent_checkpoints=args.opponent_checkpoint,
                          shared_directory=args.shared_memory,
                          zero_shot_indices=args.zero_shot_indices)
