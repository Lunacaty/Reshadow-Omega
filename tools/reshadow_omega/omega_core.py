import argparse
import json
import math
import os
import socket
import struct
import threading
import time
from typing import Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from gpu_timeslice import gpu_slice

MAX_TOKENS = 64
# 28 = 原契约（槽 0..27，其中 24..27 是暗牌槽位专用，feats[0,24] 兼作阶段标志）
# 30 = 第十轮新增：[28] 信仰/纹章面板当前值，[29] 信仰/纹章区分位（1=信仰，0=纹章）
#      必须追加在 28 之后 —— 24..27 的既有语义不能挪，否则暗牌槽位与阶段判定会静默错位。
FEAT_DIM = 40
# 4 维暗牌槽位特征在 FEAT_DIM 中的起始下标（bel_slot_feat 的输入切片）
SLOT_FEAT_START = 24
MAX_ACTIONS = 64
ACT_FEAT_DIM = 20

DEFAULT_D_MODEL = 192
DEFAULT_N_HEADS = 6
DEFAULT_N_LAYERS = 4
DEFAULT_ARCH_VERSION = 2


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


class SymbolicAstEncoder(nn.Module):
    """
    支柱 I：可执行符号 AST 序列树编码器 + Card-ID Dropout (p=0.30)
    支持对留出零样本测试卡完全冻结并清零 ID 残差，确保 100% 严格的未见新卡 AST 泛化。
    """
    def __init__(self, ast_bank: dict, d_model: int = DEFAULT_D_MODEL, id_dropout: float = 0.30):
        super().__init__()
        self.d_model = d_model
        self.id_dropout = id_dropout
        vocab_size = max(ast_bank["tokenVocab"].values()) + 2
        cards = ast_bank["cards"]
        self.num_cards = len(cards)

        max_ast_len = max(max(len(c["tokens"]), 1) for c in cards)
        tok_ids = torch.zeros((self.num_cards, max_ast_len), dtype=torch.long)
        depths = torch.zeros((self.num_cards, max_ast_len), dtype=torch.long)
        # 236.md 1.2 升级：num_vals 改为 [symlog(v), is_nonzero] 两维，card_meta 改为 17 维 one-hot（8 职业 + 5 类型 + 4 标量）
        num_vals = torch.zeros((self.num_cards, max_ast_len, 2), dtype=torch.float32)
        ast_pad = torch.ones((self.num_cards, max_ast_len), dtype=torch.bool)
        card_meta = torch.zeros((self.num_cards, 17), dtype=torch.float32)
        self._ast_tokens = [card["tokens"] for card in cards]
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

        self.tok_emb = nn.Embedding(vocab_size, d_model)
        self.depth_emb = nn.Embedding(16, d_model)
        self.val_proj = nn.Linear(2, d_model)
        self.meta_proj = nn.Linear(17, d_model)

        # V3.3 有向树结构注意力（5 类有向边：无关/父->子/子->父/左兄弟/右兄弟）+ 4-Query 注意力池化（离线烘焙进 RNET，推理零开销）
        self.ast_nhead = 4 if d_model % 4 == 0 else 2
        self.tree_rel_depth_bias = nn.Embedding(31, self.ast_nhead)
        self.tree_edge_bias = nn.Embedding(5, self.ast_nhead)
        self.tree_norm = nn.LayerNorm(d_model)
        self.tree_qkv = nn.Linear(d_model, 3 * d_model)
        self.tree_out = nn.Linear(d_model, d_model)
        self.tree_gate = nn.Parameter(torch.tensor(0.25))
        self.ast_pool_queries = nn.Parameter(torch.randn(4, d_model) * 0.02)
        self.ast_pool_proj = nn.Linear(4 * d_model, d_model)

        ast_layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=self.ast_nhead, dim_feedforward=d_model * 2,
            dropout=0.0, activation="gelu", batch_first=True, norm_first=True
        )
        self.ast_transformer = nn.TransformerEncoder(ast_layer, num_layers=2, enable_nested_tensor=False)
        self.ast_norm = nn.LayerNorm(d_model)
        self.id_residual = nn.Parameter(torch.zeros(self.num_cards, d_model))
        nn.init.normal_(self.id_residual, mean=0.0, std=0.02)
        self.full_norm = nn.LayerNorm(d_model)
        mode = ast_bank.get("semanticMode", "legacy")
        self.only_identity = mode == "id"
        self.text = mode == "text"
        self.ordered = OrderedRuleEncoder(cards, d_model, "ruleDescription" if self.text else "orderedRules") \
            if mode in ("text", "ordered") else None
        if self.only_identity or self.text:
            self.register_buffer("semantic_mode_id", torch.tensor(1 if self.only_identity else 2))

    def configure_ast_parents(self, explicit):
        if self.tree_edge_type is not None and bool(self.ast_parent_mode.item()) == explicit:
            return
        self.ast_parent_mode.fill_(int(explicit))
        width = self.depths.shape[1]
        edges = torch.zeros((self.num_cards, width, width), dtype=torch.long)
        rel_depth = torch.full_like(edges, 15)
        for card, tokens in enumerate(self._ast_tokens):
            last_at_depth = {}
            parents = []
            depths = []
            for index, token in enumerate(tokens):
                depth = token["depth"] if explicit else min(max(token["depth"], 0), 15)
                parent = token.get("parentIdx", last_at_depth.get(depth - 1, -1)) if explicit else last_at_depth.get(depth - 1, -1)
                if parent == index and (depth == 0 or index == 0):
                    parent = -1  # Legacy AST banks can point a root to itself.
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
            # 236.md 1.2：5 类有向树边 0=无关, 1=父->子 (j 是 i 的子节点), 2=子->父 (j 是 i 的父节点), 3=左兄弟 (j < i), 4=右兄弟 (j > i)
            p_to_c = parent_ids[None, :] == indices[:, None]
            c_to_p = parent_ids[:, None] == indices[None, :]
            same_p = (parent_ids[:, None] == parent_ids[None, :]) & (parent_ids[:, None] >= 0)
            left_sib = same_p & (indices[None, :] < indices[:, None])
            right_sib = same_p & (indices[None, :] > indices[:, None])
            size = len(parents)
            e_mat = torch.zeros((size, size), dtype=torch.long)
            e_mat = torch.where(right_sib, 4, e_mat)
            e_mat = torch.where(left_sib, 3, e_mat)
            e_mat = torch.where(c_to_p, 2, e_mat)
            e_mat = torch.where(p_to_c, 1, e_mat)
            edges[card, :size, :size] = e_mat
            rel_depth[card, :size, :size] = (depth_ids[:, None] - depth_ids + 15).clamp(0, 30)
        self.tree_edge_type = edges.to(self.depths.device)
        self.tree_rel_depth = rel_depth.to(self.depths.device)

    def compute_card_tables(
        self,
        training_mode: bool = False,
        zero_shot_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        semantic = self.meta_proj(self.card_meta)
        if not (self.only_identity or self.text):
            h = self.tok_emb(self.tok_ids) + self.depth_emb(self.depths) + self.val_proj(self.num_vals)
            # V3 Tree-Aware Structural Attention（注入父子/兄弟边偏置 + 相对深度偏置）
            c_cnt, t_len, d_dim = h.shape
            hd = d_dim // self.ast_nhead
            qkv = self.tree_qkv(self.tree_norm(h)).view(c_cnt, t_len, 3, self.ast_nhead, hd)
            q = qkv[:, :, 0].transpose(1, 2)
            k = qkv[:, :, 1].transpose(1, 2)
            v = qkv[:, :, 2].transpose(1, 2)
            scores = torch.matmul(q, k.transpose(-2, -1)) * (hd ** -0.5)
            tree_bias = (self.tree_rel_depth_bias(self.tree_rel_depth) + self.tree_edge_bias(self.tree_edge_type)).permute(0, 3, 1, 2)
            scores = scores + tree_bias
            neg_inf = -1e4 if scores.dtype in (torch.float16, torch.bfloat16) else -1e9
            scores = scores.masked_fill(self.ast_pad.unsqueeze(1).unsqueeze(2), neg_inf)
            attn = F.softmax(scores, dim=-1).masked_fill(self.ast_pad.unsqueeze(1).unsqueeze(-1), 0.0)
            tree_ctx = torch.matmul(attn, v).transpose(1, 2).contiguous().view(c_cnt, t_len, d_dim)
            h = h + self.tree_gate * self.tree_out(tree_ctx)
            h = self.ast_transformer(h, src_key_padding_mask=self.ast_pad)
            # 236.md 1.2：4-Query 注意力池化替代全节点均值，避免 3 节点关键关键词被 35 节点复杂效果稀释
            pool_scores = torch.matmul(self.ast_pool_queries.unsqueeze(0), h.transpose(-2, -1)) * (d_dim ** -0.5)  # [C, 4, T]
            pool_scores = pool_scores.masked_fill(self.ast_pad.unsqueeze(1), neg_inf)
            pool_w = F.softmax(pool_scores, dim=-1).masked_fill(self.ast_pad.unsqueeze(1), 0.0)
            pooled_q = torch.matmul(pool_w, h).reshape(c_cnt, 4 * d_dim)
            rules = self.ast_pool_proj(pooled_q)
            if self.suppress_rules is not None:
                rules = rules.masked_fill(self.suppress_rules.unsqueeze(1), 0.)
            semantic = semantic + rules
        if self.ordered is not None:
            rules = self.ordered()
            if self.suppress_rules is not None:
                rules = rules.masked_fill(self.suppress_rules.unsqueeze(1), 0.)
            semantic = semantic + rules
        ast_only = self.ast_norm(semantic)

        res = self.id_residual
        if zero_shot_mask is not None:
            # 掩码必须与参数同设备：调用方可能传 CPU tensor（如从 --zero-shot-indices 解析、
            # 或在 CPU 环境下构造后模型才 .to(cuda)），直接相乘会抛
            # "Expected all tensors to be on the same device"。
            # train_omega.py 自己建在 device 上，但 daemon/adapt/外部调用方不一定，
            # 这里统一对齐，避免把设备问题留到训练启动后才暴露。
            zs = zero_shot_mask.to(device=res.device)
            res = res * (~zs).float().unsqueeze(-1)
        if training_mode and self.id_dropout > 0:
            keep_mask = (torch.rand((self.num_cards, 1), device=ast_only.device) >= self.id_dropout).float()
            res = res * keep_mask
        full_emb = self.full_norm(ast_only + res)
        return ast_only, full_emb


class RMSNorm(nn.Module):
    """V2 均方根归一化，与 C# NativeSimdInferencer 逐算子对齐。"""
    def __init__(self, d_model: int, eps: float = 1e-5):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(d_model))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        rms = torch.rsqrt(x.pow(2).mean(dim=-1, keepdim=True) + self.eps)
        return x * rms * self.weight


class V2TransformerBlock(nn.Module):
    """V3 现代化主干块：Conditioned Pre-RMSNorm (AdaLN) + Attention QK-Norm + SwiGLU FFN。"""
    def __init__(self, d_model: int, n_heads: int):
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
        # 234.md P0-1：零初始化 Conditioned RMSNorm（按职业 + 阶段调制 ln1/ln2 仿射缩放，推理零逐 token 开销）
        self.ada_proj = nn.Linear(d_model, 2 * d_model)
        nn.init.zeros_(self.ada_proj.weight)
        nn.init.zeros_(self.ada_proj.bias)

    def forward(self, x: torch.Tensor, pad_mask: torch.Tensor, cond: Optional[torch.Tensor] = None) -> torch.Tensor:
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

        scores = torch.matmul(q, k.transpose(-2, -1)) / math.sqrt(self.head_dim)
        neg_inf = -1e4 if scores.dtype in (torch.float16, torch.bfloat16) else -1e9
        scores = scores.masked_fill(pad_mask.unsqueeze(1).unsqueeze(2), neg_inf)
        attn = F.softmax(scores, dim=-1)
        attn = attn.masked_fill(pad_mask.unsqueeze(1).unsqueeze(-1), 0.0)
        out = torch.matmul(attn, v).transpose(1, 2).contiguous().view(bsz, seq_len, d)
        x = x + self.wo(out)

        n2 = self.ln2(x)
        if dg2 is not None:
            n2 = n2 * (1.0 + dg2.unsqueeze(1))
        ffn = self.ffn_down(F.silu(self.ffn_gate(n2)) * self.ffn_up(n2))
        return x + ffn


class DeckAttentionPool(nn.Module):
    """多头查询注意力池化卡组编码器：突出终端/检索/核心组件，避免简单平均池化稀释关键牌。"""
    def __init__(self, d_model: int, n_queries: int = 4):
        super().__init__()
        self.n_queries = n_queries
        self.queries = nn.Parameter(torch.randn(n_queries, d_model) * 0.02)
        self.out_proj = nn.Linear(n_queries * d_model, d_model)

    def forward(self, own_deck_bag: torch.Tensor, card_emb: torch.Tensor) -> torch.Tensor:
        # own_deck_bag: [B, C] copies, card_emb: [C, D]
        present = own_deck_bag > 0.0
        has_any = present.any(dim=-1, keepdim=True)
        # [Q, C]
        logits = torch.matmul(self.queries, card_emb.t()) / math.sqrt(card_emb.shape[-1])
        # [B, Q, C]
        copy_bias = torch.log1p(own_deck_bag.clamp_min(0.0)).unsqueeze(1)
        scores = logits.unsqueeze(0) + copy_bias
        neg_inf = -1e4 if scores.dtype in (torch.float16, torch.bfloat16) else -1e9
        scores = scores.masked_fill(~present.unsqueeze(1), neg_inf)
        weights = F.softmax(scores, dim=-1)
        weights = weights.masked_fill(~present.unsqueeze(1), 0.0)
        pooled = torch.matmul(weights, card_emb)  # [B, Q, D]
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
        self.gate = nn.Parameter(torch.tensor(0.1))

    def forward(self, h: torch.Tensor, legal_mask: torch.Tensor) -> torch.Tensor:
        bsz, act_len, d = h.shape
        n = self.norm(h)
        q, k, v = self.qkv(n).chunk(3, dim=-1)
        q = self.q_norm(q.view(bsz, act_len, self.n_heads, self.head_dim).transpose(1, 2))
        k = self.k_norm(k.view(bsz, act_len, self.n_heads, self.head_dim).transpose(1, 2))
        v = v.view(bsz, act_len, self.n_heads, self.head_dim).transpose(1, 2)
        scores = torch.matmul(q, k.transpose(-2, -1)) / math.sqrt(self.head_dim)
        neg_inf = -1e4 if scores.dtype in (torch.float16, torch.bfloat16) else -1e9
        scores = scores.masked_fill((~legal_mask).unsqueeze(1).unsqueeze(2), neg_inf)
        attn = F.softmax(scores, dim=-1)
        attn = attn.masked_fill((~legal_mask).unsqueeze(1).unsqueeze(-1), 0.0)
        out = torch.matmul(attn, v).transpose(1, 2).contiguous().view(bsz, act_len, d)
        return h + self.gate * self.wo(out)


def hl_gauss_targets(values: torch.Tensor, vmin: float = -1.5, vmax: float = 1.5, num_bins: int = 15, sigma_ratio: float = 0.75) -> torch.Tensor:
    """将连续标量目标映射为 HL-Gauss 软分布目标（用于稳定中盘血差/残局回合辅助监督）。"""
    edges = torch.linspace(vmin, vmax, num_bins + 1, device=values.device, dtype=values.dtype)
    sigma = ((vmax - vmin) / num_bins) * sigma_ratio
    v = values.clamp(vmin, vmax).unsqueeze(-1)
    cdf = 0.5 * (1.0 + torch.erf((edges.unsqueeze(0) - v) / (sigma * math.sqrt(2.0))))
    probs = (cdf[..., 1:] - cdf[..., :-1]).clamp_min(1e-7)
    return probs / probs.sum(dim=-1, keepdim=True)


class PreLnBlock(nn.Module):
    """与 C# NativeSimdInferencer 逐算子严格对齐的 Pre-LN Transformer 块。"""
    def __init__(self, d_model: int, n_heads: int):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        self.ln1 = nn.LayerNorm(d_model, eps=1e-5)
        self.qkv = nn.Linear(d_model, 3 * d_model)
        self.wo = nn.Linear(d_model, d_model)
        self.ln2 = nn.LayerNorm(d_model, eps=1e-5)
        self.ffn1 = nn.Linear(d_model, 2 * d_model)
        self.ffn2 = nn.Linear(2 * d_model, d_model)

    def forward(self, x: torch.Tensor, pad_mask: torch.Tensor) -> torch.Tensor:
        bsz, seq_len, d = x.shape
        n1 = self.ln1(x)
        qkv = self.qkv(n1)
        q, k, v = qkv.chunk(3, dim=-1)
        q = q.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2)
        k = k.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2)
        v = v.view(bsz, seq_len, self.n_heads, self.head_dim).transpose(1, 2)

        scores = torch.matmul(q, k.transpose(-2, -1)) / math.sqrt(self.head_dim)
        neg_inf = -1e4 if scores.dtype in (torch.float16, torch.bfloat16) else -1e9
        scores = scores.masked_fill(pad_mask.unsqueeze(1).unsqueeze(2), neg_inf)
        attn = F.softmax(scores, dim=-1)
        attn = attn.masked_fill(pad_mask.unsqueeze(1).unsqueeze(-1), 0.0)
        out = torch.matmul(attn, v).transpose(1, 2).contiguous().view(bsz, seq_len, d)
        x = x + self.wo(out)

        n2 = self.ln2(x)
        ffn = self.ffn2(F.gelu(self.ffn1(n2), approximate="tanh"))
        x = x + ffn
        return x


class ReshadowOmegaModel(nn.Module):
    """
    统一封装支柱 I (SymbolicAstEncoder) + 支柱 II (OpponentBeliefNet) + 支柱 III (ReshadowNet)：
    原生同时覆盖主阶段动作、起手换牌 (Mulligan) 与结算期抉择 (PendingChoice + [CHOICE_CANDS])，
    并配备训练期 KataGo 4维辅助预测头 (aux_head)。
    """
    def __init__(
        self,
        ast_bank: dict,
        d_model: int = DEFAULT_D_MODEL,
        n_heads: int = DEFAULT_N_HEADS,
        n_layers: int = DEFAULT_N_LAYERS,
        arch_version: int = DEFAULT_ARCH_VERSION,
    ):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads
        self.n_layers = n_layers
        self.arch_version = arch_version
        self.ast_enc = SymbolicAstEncoder(ast_bank, d_model=d_model)
        num_cards = self.ast_enc.num_cards
        self.num_cards = num_cards

        self.feat_proj = nn.Linear(FEAT_DIM, d_model)
        # 236.md 1.1：16 类实体区位独立 Embedding，彻底消除 zoneCode 1..15 线性幅值畸变（RNETv215）
        self.zone_emb = nn.Embedding(16, d_model) if arch_version >= 2 else None
        self.clan_emb = nn.Embedding(8, d_model)

        card_is_token = torch.zeros(num_cards, dtype=torch.bool)
        card_clan_idx = torch.zeros(num_cards, dtype=torch.long)
        for _i, _c in enumerate(ast_bank.get("cards", [])):
            card_is_token[_i] = bool(_c.get("isToken", False))
            card_clan_idx[_i] = int(_c.get("clanIdx", 0))
        self.register_buffer("card_is_token", card_is_token, persistent=False)
        self.register_buffer("card_clan_idx", card_clan_idx, persistent=False)

        # OpponentBeliefNet B_phi (+ V2 AST semantic pooling & global context)
        self.bel_obs = nn.Linear(num_cards, d_model)
        self.bel_hid = nn.Linear(2 * d_model, d_model)
        self.bel_deck = nn.Linear(d_model, num_cards)
        self.slot_feat_dim = FEAT_DIM - SLOT_FEAT_START
        self.bel_slot_feat = nn.Linear(self.slot_feat_dim, d_model)
        if arch_version >= 2:
            self.bel_sem_proj = nn.Linear(d_model, d_model)
            self.bel_ctx_proj = nn.Linear(FEAT_DIM, d_model)
            self.cond_proj = nn.Linear(FEAT_DIM, d_model)
            self.deck_pool = DeckAttentionPool(d_model, n_queries=4)
            self.blocks = nn.ModuleList([V2TransformerBlock(d_model, n_heads) for _ in range(n_layers)])
            self.final_ln = RMSNorm(d_model, eps=1e-5)
            self.action_attn = ActionSetAttention(d_model, n_heads=4)
        else:
            self.bel_sem_proj = None
            self.bel_ctx_proj = None
            self.cond_proj = None
            self.deck_pool = None
            self.blocks = nn.ModuleList([PreLnBlock(d_model, n_heads) for _ in range(n_layers)])
            self.final_ln = nn.LayerNorm(d_model, eps=1e-5)
            self.action_attn = None

        # Pointer + Tactical Edge Policy Head
        self.src_proj = nn.Linear(d_model, d_model)
        self.dst_proj = nn.Linear(d_model, d_model)
        self.ctx_proj = nn.Linear(d_model, d_model)
        self.act_feat_proj = nn.Linear(ACT_FEAT_DIM, d_model)
        self.kind_emb = nn.Embedding(16, d_model)
        self.pol_hid = nn.Linear(d_model, d_model // 2)
        self.pol_out = nn.Linear(d_model // 2, 1)
        # 232.md 维度1：零初始化二阶双线性战术交互缩放（src * dst），强化随从交换/关键词克制表达
        self.bi_scale = nn.Parameter(torch.zeros(d_model)) if arch_version >= 2 else None

        # WDL Value Head (100% 纯真实胜平负监督)
        self.wdl_hid = nn.Linear(2 * d_model, d_model)
        self.wdl_out = nn.Linear(d_model, 3)

        # KataGo 式辅助监督头（仅训练期启用，推理导出裁剪零开销）
        self.aux_head = nn.Sequential(
            nn.Linear(2 * d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 4),
        )
        self.transition_head = nn.Sequential(nn.Linear(d_model, d_model // 2), nn.SiLU(), nn.Linear(d_model // 2, 4))
        # V2/V3 训练期专属头：暗手/牌库分离式 Cross-Attention 特权 Critic + HL-Gauss 分布辅助头（推理期零开销）
        self.priv_cross_attn = nn.MultiheadAttention(d_model, num_heads=max(1, min(4, n_heads)), batch_first=True)
        self.priv_wdl_head = nn.Sequential(
            nn.Linear(4 * d_model + 2, d_model),
            nn.SiLU(),
            nn.Linear(d_model, 3),
        )
        self.hl_gauss_head = nn.Sequential(
            nn.Linear(2 * d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 30),  # 15 bins life-margin + 15 bins rem-turns
        )
        self._last_state_sum: Optional[torch.Tensor] = None
        self._last_full_emb: Optional[torch.Tensor] = None
        self._last_x_cls: Optional[torch.Tensor] = None

    def compute_privileged_wdl(
        self,
        true_opp_hid_bag: torch.Tensor,
        true_slot_cards: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """训练期分离式特权价值头：将对手真实暗手 Token 与剩余暗牌库分离后做 Cross-Attention，大幅降低 Critic 方差。"""
        assert self._last_state_sum is not None and self._last_full_emb is not None and self._last_x_cls is not None
        full_emb = self._last_full_emb.detach()
        bag = true_opp_hid_bag.to(dtype=full_emb.dtype, device=full_emb.device)
        bsz = bag.shape[0]
        if true_slot_cards is not None:
            slots = true_slot_cards.to(device=full_emb.device, dtype=torch.long)
            valid_h = (slots >= 0) & (slots < self.num_cards)
            safe_slots = slots.clamp(0, self.num_cards - 1)
            # 从 true_opp_hid_bag 中扣除真实暗手，得到纯剩余暗牌库
            hand_bag = torch.zeros_like(bag)
            hand_bag.scatter_add_(1, safe_slots, valid_h.to(bag.dtype))
            deck_only_bag = (bag - hand_bag).clamp_min(0.0)
            hand_cnt = valid_h.float().sum(dim=-1, keepdim=True)
            deck_cnt = deck_only_bag.sum(dim=-1, keepdim=True)
            deck_sem = torch.matmul(deck_only_bag, full_emb) / deck_cnt.clamp_min(1.0)
            # 最多取前 12 个有效暗手槽 + 1 个剩余牌库摘要 Token 做 Cross-Attention
            max_h = min(12, slots.shape[1])
            # 将有效槽排在前面以最小化计算量
            order_h = valid_h.to(torch.int64).argsort(dim=-1, descending=True)[:, :max_h]
            h_ids = safe_slots.gather(1, order_h)
            h_valid = valid_h.gather(1, order_h)
            h_toks = full_emb[h_ids]  # [B, max_h, D]
            kv = torch.cat([deck_sem.unsqueeze(1), h_toks], dim=1)  # [B, 1+max_h, D]
            kv_pad = torch.cat([torch.zeros((bsz, 1), dtype=torch.bool, device=full_emb.device), ~h_valid], dim=1)
        else:
            hand_cnt = torch.zeros((bsz, 1), dtype=full_emb.dtype, device=full_emb.device)
            deck_cnt = bag.sum(dim=-1, keepdim=True)
            deck_sem = torch.matmul(bag, full_emb) / deck_cnt.clamp_min(1.0)
            kv = deck_sem.unsqueeze(1)
            kv_pad = torch.zeros((bsz, 1), dtype=torch.bool, device=full_emb.device)

        q = self._last_x_cls.detach().to(dtype=full_emb.dtype).unsqueeze(1)  # [B, 1, D]
        attn_ctx, _ = self.priv_cross_attn(q, kv, kv, key_padding_mask=kv_pad, need_weights=False)
        attn_ctx = attn_ctx.squeeze(1)
        # 主干梯度隔离（0.1x）：既允许极轻微共享表征塑形，又不让特权信号扭曲公开策略主干
        pub_sum = self._last_state_sum.detach() + 0.1 * (self._last_state_sum - self._last_state_sum.detach())
        priv_in = torch.cat([
            pub_sum,
            attn_ctx,
            deck_sem,
            (hand_cnt / 9.0).clamp(0.0, 1.5),
            (deck_cnt / 40.0).clamp(0.0, 1.5),
        ], dim=-1)
        return self.priv_wdl_head(priv_in)

    def compute_hl_gauss_logits(self) -> Tuple[torch.Tensor, torch.Tensor]:
        """训练期 HL-Gauss 分布辅助头，返回 (life_margin_logits[B,15], rem_turns_logits[B,15])。"""
        assert self._last_state_sum is not None
        out = self.hl_gauss_head(self._last_state_sum)
        return out[:, :15], out[:, 15:]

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
    ):
        """运行信念网 + 实体 Transformer 主干 + 价值头，返回可供多前缀/宽动作复用的隐表示 x。"""
        if output_mode not in (0, 1, 2) or (training_mode and (output_mode or hidden_positions is not None)):
            raise ValueError("Conditional inference outputs cannot change the training contract")
        bsz, seq_len, _ = entity_feats.shape
        use_id_drop = training_mode if apply_id_dropout is None else bool(apply_id_dropout)
        if precomputed_tables is not None:
            ast_only_emb, full_emb = precomputed_tables
        else:
            ast_only_emb, full_emb = self.ast_enc.compute_card_tables(
                training_mode=use_id_drop, zero_shot_mask=zero_shot_mask
            )

        # 1. Opponent Belief Net (+ V2 AST semantic pooling & global context)
        obs_norm = obs_opp_bag / 3.0
        bel_obs_v = self.bel_obs(obs_norm)
        if self.bel_sem_proj is not None and self.bel_ctx_proj is not None:
            obs_cnt = obs_opp_bag.sum(dim=-1, keepdim=True).clamp_min(1.0)
            obs_sem = torch.matmul(obs_opp_bag, ast_only_emb) / obs_cnt
            bel_obs_v = bel_obs_v + self.bel_sem_proj(obs_sem) + self.bel_ctx_proj(entity_feats[:, 0, :])
        bel_in = torch.cat([self.clan_emb(opp_clan_idx.clamp(0, 7)), bel_obs_v], dim=-1)
        bel_h = F.silu(self.bel_hid(bel_in))
        deck_post_logits = self.bel_deck(bel_h)
        max_rem = (3.0 - obs_opp_bag).clamp(min=0.0)
        # 合法构筑卡掩码：训练损失只在「非衍生卡且属于敌方职业或中立」的列上回传梯度，
        # 若前向不同步施加同一掩码，那 ~45 张衍生卡与 6 个外职业卡的 bel_deck 行就是
        # 零梯度噪声权重（bias≈0 → sigmoid(0)*3 = 1.5，远高于 0.02 阈值），
        # 会把它们全部混进暗牌槽位的 slot_probs / exp_emb，污染整条主干表征。
        # 加上掩码后这些列的 deck_posterior 恒为 0 < 0.02，在 valid_c 中自动判 False，
        # 从而 100% 物理剔除；同时 prior_log 用 +1e-4 保底，不会产生 NaN/Inf。
        opp_c = opp_clan_idx.clamp(0, 7).unsqueeze(1)                       # [B, 1]
        card_c = self.card_clan_idx.unsqueeze(0)                            # [1, C]
        clan_ok = (opp_c == 0) | (card_c == 0) | (card_c == opp_c)          # [B, C]
        constructible_mask = (~self.card_is_token.unsqueeze(0)) & clan_ok   # [B, C]
        candidate_holdout = None
        if zero_shot_mask is not None:
            candidate_holdout = zero_shot_mask.to(device=deck_post_logits.device, dtype=torch.bool)
            constructible_mask = constructible_mask & (~candidate_holdout.unsqueeze(0))
        deck_posterior = (torch.sigmoid(deck_post_logits) * max_rem) * constructible_mask.to(deck_post_logits.dtype)

        # 2. Initial Entity Embeddings（V3.3：zone_emb 替代连续标量 zoneCode，进入 feat_proj 前将第 0 维置 0）
        if self.zone_emb is not None:
            zone_ids = entity_feats[:, :, 0].round().long().clamp(0, 15)
            ef_no_zone = entity_feats.clone()
            ef_no_zone[:, :, 0] = 0.0
            x = self.feat_proj(ef_no_zone) + self.zone_emb(zone_ids)  # [B, S, D]
        else:
            x = self.feat_proj(entity_feats)  # [B, S, D]

        # Token 2: [MY_DECK_CTX] V2 Multi-Query Attention Pool (or v1 MeanPool)
        if self.deck_pool is not None:
            my_deck_vec = self.deck_pool(own_deck_bag, full_emb)
        else:
            deck_sum = torch.matmul(own_deck_bag, full_emb)
            deck_cnt = own_deck_bag.sum(dim=-1, keepdim=True).clamp(min=1.0)
            my_deck_vec = deck_sum / deck_cnt
        x = x.clone()
        x[:, 2, :] = x[:, 2, :] + my_deck_vec

        # Known normal cards (card_indices >= 0)
        norm_mask = (card_indices >= 0) & (~pad_mask)
        graph_safe = not training_mode and getattr(self, "graph_safe_inference", False)
        if graph_safe or norm_mask.any():
            safe_idx = card_indices.clamp(0, self.num_cards - 1)
            x = torch.where(norm_mask.unsqueeze(-1), x + full_emb[safe_idx], x)

        # Zero-shot AST-only cards (card_indices <= -2): 统一经由 full_norm 对齐至主干网络训练期的 res=0 表征空间
        zs_mask = (card_indices <= -2) & (~pad_mask)
        if graph_safe or zs_mask.any():
            zs_idx = (-2 - card_indices).clamp(0, self.num_cards - 1)
            zs_full_ast = self.ast_enc.full_norm(ast_only_emb[zs_idx])
            x = torch.where(zs_mask.unsqueeze(-1), x + zs_full_ast, x)

        # Hidden opponent hand slots (card_indices == -1 and token_type == 5.0)
        opp_hid_mask = (card_indices == -1) & (~pad_mask) & ((entity_feats[:, :, 0] - 5.0).abs() < 0.1)
        slot_logits_all = None
        if graph_safe or opp_hid_mask.any():
            if hidden_positions is None:
                slot_f4 = entity_feats[:, :, SLOT_FEAT_START:FEAT_DIM]
            else:
                slot_f4 = entity_feats.gather(1, hidden_positions.clamp_min(0).unsqueeze(-1).expand(-1, -1, FEAT_DIM))[:, :, SLOT_FEAT_START:FEAT_DIM]
            slot_q = F.silu(self.bel_slot_feat(slot_f4)) + bel_h.unsqueeze(1)  # [B, S, D]
            raw_dots = torch.matmul(slot_q, ast_only_emb.t()) / math.sqrt(self.d_model)
            prior_log = torch.log(deck_posterior.unsqueeze(1) + 1e-4)
            unmasked_slot_logits = raw_dots + prior_log
            valid_c = (deck_posterior >= 0.02).unsqueeze(1)
            neg_inf_s = -1e4 if raw_dots.dtype in (torch.float16, torch.bfloat16) else -1e9
            if candidate_holdout is not None:
                # Held-out semantics must not enter a negative slot class or
                # the expected hidden-card embedding, even with no positive
                # occurrences in any trajectory. Keep inference unmasked when
                # no training holdout is supplied.
                unmasked_slot_logits = unmasked_slot_logits.masked_fill(candidate_holdout.view(1, 1, -1), neg_inf_s)
            masked_slot_logits = unmasked_slot_logits.masked_fill(~valid_c, neg_inf_s)
            slot_probs = F.softmax(masked_slot_logits, dim=-1)
            slot_probs = slot_probs.masked_fill(~valid_c, 0.0)
            # 训练期返回未截断对数似然，防止后验 <0.02 的真实暗牌槽位因 -1e4 硬掩码与 clamp 陷入零梯度死区
            if output_mode == 0:
                if hidden_positions is None:
                    slot_logits_all = unmasked_slot_logits if training_mode else masked_slot_logits
                else:
                    slot_logits_all = torch.zeros((bsz, seq_len, self.num_cards), device=x.device, dtype=masked_slot_logits.dtype)
                    slot_logits_all.scatter_add_(1, hidden_positions.clamp_min(0).unsqueeze(-1).expand(-1, -1, self.num_cards),
                        masked_slot_logits.masked_fill((hidden_positions < 0).unsqueeze(-1), 0))
            exp_emb = torch.matmul(slot_probs, full_emb)
            if hidden_positions is None:
                x = torch.where(opp_hid_mask.unsqueeze(-1), x + exp_emb, x)
            else:
                x.scatter_add_(1, hidden_positions.clamp_min(0).unsqueeze(-1).expand(-1, -1, self.d_model),
                    exp_emb.masked_fill((hidden_positions < 0).unsqueeze(-1), 0).to(x.dtype))

        # 3. Pre-LN Transformer Backbone (训练期若对主阶段样本触发 wdl_deck_dropout，同步在注意力掩码中隔离 Token 2 [MY_DECK_CTX] 以物理阻断 [CLS_GLOBAL] 偷记牌表签名)
        drop_deck_mask = None
        backbone_pad = pad_mask
        if training_mode and wdl_deck_dropout > 0.0:
            is_main_phase = entity_feats[:, 0, 24] < 0.1
            drop_deck_mask = (torch.rand((bsz,), device=x.device) < wdl_deck_dropout) & is_main_phase
            if drop_deck_mask.any():
                backbone_pad = pad_mask.clone()
                backbone_pad[drop_deck_mask, 2] = True

        cond_vec = (
            F.silu(self.cond_proj(entity_feats[:, 0, :]) + self.clan_emb(opp_clan_idx.clamp(0, 7)))
            if self.arch_version >= 2 and self.cond_proj is not None
            else None
        )
        for blk in self.blocks:
            x = blk(x, backbone_pad, cond_vec) if cond_vec is not None else blk(x, backbone_pad)
        x = self.final_ln(x)

        # 4. WDL Value Head & KataGo Aux Head
        #
        # 这里是**整颗 Token 的模态丢弃**（drop_deck_mask 形状 [B]），不是 nn.Dropout 的逐神经元丢弃。
        # 因此绝不能乘 1/(1-p)：那套 Inverted Dropout 缩放的前提是「同一向量的每个分量被独立置零，
        # 保留下来的分量需要放大以恢复条件期望」。而这里未命中的样本 deck_ctx_h 是 100% 完整激活的，
        # 尺度本来就与推理期完全一致，再乘 1.5385 会让 wdl_hid+SiLU 在整个训练期只见过
        # 「0」和「1.5385x」，从未见过推理/验证期实际喂入的 1.0x —— 价值头校准直接偏移。
        # 正确做法：命中的样本置零，未命中的保持 1.0x 原尺度。
        deck_ctx_h = x[:, 2, :]
        if drop_deck_mask is not None:
            eff_deck_ctx = deck_ctx_h.masked_fill(drop_deck_mask.unsqueeze(-1), 0.0)
            wdl_state_sum = torch.cat([x[:, 0, :], eff_deck_ctx], dim=-1)
        else:
            wdl_state_sum = torch.cat([x[:, 0, :], deck_ctx_h], dim=-1)
        wdl_logits = self.wdl_out(F.silu(self.wdl_hid(wdl_state_sum)))  # [B, 3]
        wdl_probs = F.softmax(wdl_logits, dim=-1)
        state_sum = wdl_state_sum
        if training_mode:
            self._last_state_sum = state_sum
            self._last_full_emb = full_emb
            self._last_x_cls = x[:, 0, :]
        else:
            self._last_state_sum = None
            self._last_full_emb = None
            self._last_x_cls = None
        aux_preds = self.aux_head(state_sum) if training_mode else None
        return x, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits_all, aux_preds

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
    ):
        x, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits_all, aux_preds = self.encode_state(
            card_indices, pad_mask, entity_feats, own_deck_bag, obs_opp_bag, opp_clan_idx,
            training_mode=training_mode, zero_shot_mask=zero_shot_mask,
            precomputed_tables=precomputed_tables, wdl_deck_dropout=wdl_deck_dropout,
            output_mode=output_mode, hidden_positions=hidden_positions, apply_id_dropout=apply_id_dropout,
        )
        if output_mode == 1:
            return None, wdl_logits, wdl_probs, None, None, None, None

        # 5. V3 解耦动态 K 动作策略头（支持任意 K 个合法动作一次性全量 ActionSetAttention，消除 >64 动作分页割裂）
        pol_logits, aux_preds = self.score_actions(
            x, act_kinds, act_src, act_dst, act_feats, legal_mask,
            transition_action=transition_action, existing_aux_preds=aux_preds,
        )
        return pol_logits, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits_all, aux_preds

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
    ) -> Tuple[torch.Tensor, Optional[torch.Tensor]]:
        """在已编码的实体隐表示 x[B, S, D] 上对任意长度 K 的合法动作集合做全量 ActionSetAttention 与指针打分。"""
        bsz, seq_len, _ = x.shape
        src_all = self.src_proj(x)
        dst_all = self.dst_proj(x)
        ctx_vec = self.ctx_proj(x[:, 0, :]).unsqueeze(1)

        b_idx = torch.arange(bsz, device=x.device).unsqueeze(-1)
        s_h = src_all[b_idx, act_src.clamp(0, seq_len - 1)]
        d_h = dst_all[b_idx, act_dst.clamp(0, seq_len - 1)]
        k_h = self.kind_emb(act_kinds.clamp(0, 15))
        a_h = self.act_feat_proj(act_feats)
        if self.bi_scale is not None:
            joint = F.silu(s_h + d_h + (s_h * d_h) * self.bi_scale + k_h + a_h + ctx_vec)
        else:
            joint = F.silu(s_h + d_h + k_h + a_h + ctx_vec)
        if self.action_attn is not None:
            joint = self.action_attn(joint, legal_mask)
        aux_preds = existing_aux_preds
        if transition_action is not None:
            aux_preds = self.transition_head(joint[torch.arange(bsz, device=x.device), transition_action])
        pol_logits = self.pol_out(F.silu(self.pol_hid(joint))).squeeze(-1)
        neg_inf_p = -1e4 if pol_logits.dtype in (torch.float16, torch.bfloat16) else -1e9
        pol_logits = pol_logits.masked_fill(~legal_mask, neg_inf_p)
        return pol_logits, aux_preds

    @torch.no_grad()
    def export_rnet(self, out_path: str, zero_shot_mask: Optional[torch.Tensor] = None):
        self.eval()
        ast_only, full_emb = self.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

        def write_t(f, t: torch.Tensor):
            arr = t.detach().cpu().contiguous().numpy().astype(np.float32)
            f.write(arr.tobytes())

        with open(out_path, "wb") as f:
            if self.arch_version >= 2:
                # RNETv215：V3.3 权重头（zone_emb(16,D) + AdaLN + Bilinear src*dst + QK-Norm + SwiGLU + DeckAttentionPool + SemanticBeliefV2 + ActionSetAttention）
                f.write(b"RNETv215")
                ffn_dim = self.blocks[0].ffn_dim if len(self.blocks) > 0 else ((self.d_model * 8 // 3 + 31) // 32) * 32
                act_heads = self.action_attn.n_heads if self.action_attn is not None else 4
                deck_q = self.deck_pool.n_queries if self.deck_pool is not None else 4
                f.write(struct.pack(
                    "<iiiiiiiiii",
                    self.num_cards, self.d_model, self.n_heads, self.n_layers,
                    FEAT_DIM, ACT_FEAT_DIM, self.slot_feat_dim,
                    ffn_dim, act_heads, deck_q,
                ))
            else:
                f.write(b"RNETv211")
                f.write(struct.pack(
                    "<iiiiiii",
                    self.num_cards, self.d_model, self.n_heads, self.n_layers,
                    FEAT_DIM, ACT_FEAT_DIM, self.slot_feat_dim,
                ))
            meta = bytearray(self.num_cards)
            clan_np = self.card_clan_idx.detach().cpu().numpy()
            tok_np = self.card_is_token.detach().cpu().numpy()
            for c_i in range(self.num_cards):
                b = int(clan_np[c_i]) & 0x0F
                if bool(tok_np[c_i]):
                    b |= 0x80
                meta[c_i] = b
            f.write(bytes(meta))
            write_t(f, ast_only)
            write_t(f, full_emb)
            write_t(f, self.feat_proj.weight)
            write_t(f, self.feat_proj.bias)
            write_t(f, self.clan_emb.weight)

            if self.arch_version >= 2:
                for blk in self.blocks:
                    write_t(f, blk.ln1.weight)
                    write_t(f, blk.qkv.weight); write_t(f, blk.qkv.bias)
                    write_t(f, blk.q_norm.weight); write_t(f, blk.k_norm.weight)
                    write_t(f, blk.wo.weight); write_t(f, blk.wo.bias)
                    write_t(f, blk.ln2.weight)
                    write_t(f, blk.ffn_gate.weight); write_t(f, blk.ffn_gate.bias)
                    write_t(f, blk.ffn_up.weight); write_t(f, blk.ffn_up.bias)
                    write_t(f, blk.ffn_down.weight); write_t(f, blk.ffn_down.bias)
                write_t(f, self.final_ln.weight)
            else:
                for blk in self.blocks:
                    write_t(f, blk.ln1.weight); write_t(f, blk.ln1.bias)
                    write_t(f, blk.qkv.weight); write_t(f, blk.qkv.bias)
                    write_t(f, blk.wo.weight); write_t(f, blk.wo.bias)
                    write_t(f, blk.ln2.weight); write_t(f, blk.ln2.bias)
                    write_t(f, blk.ffn1.weight); write_t(f, blk.ffn1.bias)
                    write_t(f, blk.ffn2.weight); write_t(f, blk.ffn2.bias)
                write_t(f, self.final_ln.weight); write_t(f, self.final_ln.bias)

            write_t(f, self.src_proj.weight); write_t(f, self.src_proj.bias)
            write_t(f, self.dst_proj.weight); write_t(f, self.dst_proj.bias)
            write_t(f, self.ctx_proj.weight); write_t(f, self.ctx_proj.bias)
            write_t(f, self.act_feat_proj.weight); write_t(f, self.act_feat_proj.bias)
            write_t(f, self.kind_emb.weight)
            write_t(f, self.pol_hid.weight); write_t(f, self.pol_hid.bias)
            write_t(f, self.pol_out.weight.view(-1))
            write_t(f, self.pol_out.bias.view(1))

            write_t(f, self.wdl_hid.weight); write_t(f, self.wdl_hid.bias)
            write_t(f, self.wdl_out.weight); write_t(f, self.wdl_out.bias)

            write_t(f, self.bel_obs.weight); write_t(f, self.bel_obs.bias)
            write_t(f, self.bel_hid.weight); write_t(f, self.bel_hid.bias)
            write_t(f, self.bel_deck.weight); write_t(f, self.bel_deck.bias)
            write_t(f, self.bel_slot_feat.weight); write_t(f, self.bel_slot_feat.bias)
            write_t(f, self.ast_enc.full_norm(ast_only))

            if self.arch_version >= 2:
                # V2 扩展块：SemanticBeliefV2 + DeckAttentionPool + ActionSetAttention
                write_t(f, self.bel_sem_proj.weight); write_t(f, self.bel_sem_proj.bias)
                write_t(f, self.bel_ctx_proj.weight); write_t(f, self.bel_ctx_proj.bias)
                write_t(f, self.deck_pool.queries)
                write_t(f, self.deck_pool.out_proj.weight); write_t(f, self.deck_pool.out_proj.bias)
                write_t(f, self.action_attn.norm.weight)
                write_t(f, self.action_attn.qkv.weight); write_t(f, self.action_attn.qkv.bias)
                write_t(f, self.action_attn.q_norm.weight); write_t(f, self.action_attn.k_norm.weight)
                write_t(f, self.action_attn.wo.weight); write_t(f, self.action_attn.wo.bias)
                write_t(f, self.action_attn.gate.view(1))
                # V3 AdaLN Conditioned RMSNorm + V3.2 Bilinear src*dst + V3.3 zone_emb 扩展块
                write_t(f, self.cond_proj.weight); write_t(f, self.cond_proj.bias)
                for blk in self.blocks:
                    write_t(f, blk.ada_proj.weight); write_t(f, blk.ada_proj.bias)
                write_t(f, self.bi_scale)
                write_t(f, self.zone_emb.weight)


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
    explicit = bool(state_dict[marker].item()) if marker in state_dict else False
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
        and _shape_ok("bel_slot_feat.weight", FEAT_DIM - SLOT_FEAT_START)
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
    weight_keys = set(model.state_dict())
    unavailable = weight_keys - state_dict.keys()
    if exact_same_pool and state_dict.keys() <= weight_keys and all(k.startswith("transition_head.") for k in unavailable):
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
            elif k == "bel_slot_feat.weight":
                # 同理：暗牌槽位头的输入维度随 FEAT_DIM - SLOT_FEAT_START 变化，
                # 旧的 4 维原样保留在新矩阵的前几列，多出来的列置 0。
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
            elif k == "bel_deck.weight":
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
    arch_version = 2 if "blocks.0.q_norm.weight" in sd else 1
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
    for field in ("tok_ids", "depths", "num_vals", "ast_pad", "tree_edge_type", "tree_rel_depth"):
        setattr(encoder, field, getattr(replacement, field))
    if encoder.ordered is not None:
        encoder.ordered.ids = replacement.ordered.ids


def use_checkpoint_semantics(bank, checkpoint):
    if checkpoint and os.path.isfile(checkpoint):
        weights = torch.load(checkpoint, map_location="cpu", weights_only=True)
        modes = {1: "id", 2: "text"}
        marker = weights.get("ast_enc.semantic_mode_id")
        bank["semanticMode"] = modes[int(marker)] if marker is not None else (
            "ordered" if "ast_enc.ordered.embedding.weight" in weights else "legacy")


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
    if not 1 <= size <= 128 or not inputs or not inputs[0].shape[0]:
        raise ValueError("Fixed policy batch must be in [1,128] with nonempty inputs")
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
    def __init__(self, forward, limit=16):
        self.forward = forward
        self.limit = limit
        self.entries = {}
        self.hits = self.captures = self.eager_fallbacks = 0

    def __call__(self, inputs):
        key = tuple((tuple(t.shape), t.dtype) for t in inputs)
        if key not in self.entries:
            if len(self.entries) >= self.limit:
                self.eager_fallbacks += 1
                return self.forward(*inputs)
            static_inputs = tuple(t.clone() for t in inputs)
            warmup = torch.cuda.Stream()
            warmup.wait_stream(torch.cuda.current_stream())
            with torch.cuda.stream(warmup):
                for _ in range(3):
                    self.forward(*static_inputs)
            torch.cuda.current_stream().wait_stream(warmup)
            graph = torch.cuda.CUDAGraph()
            with torch.cuda.graph(graph):
                output = self.forward(*static_inputs)
            self.entries[key] = (graph, static_inputs, output)
            self.captures += 1
        else:
            self.hits += 1
        graph, static_inputs, output = self.entries[key]
        for target, source in zip(static_inputs, inputs):
            target.copy_(source)
        graph.replay()
        return output


def serve_cuda_daemon(ast_bank_path: str, ckpt_path: Optional[str], export_rnet_path: Optional[str], port: int, fp16: bool = False):
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA 不可用：拒绝以 CPU 模式冒充 CUDA 推理守护进程。"
            "请检查 OMEGA_PYTHON 指向的解释器是否安装了 CUDA 版 torch，或设置 OMEGA_USE_CUDA=0 显式使用纯 C# SIMD。"
        )
    _start_parent_watchdog()
    with open(ast_bank_path, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    use_checkpoint_semantics(ast_bank, ckpt_path)
    d_model, n_heads, n_layers, arch_version = infer_model_config_from_checkpoint(ckpt_path)
    use_graphs = os.environ.get("OMEGA_CUDA_GRAPHS", "1") != "0"
    multi_gpu = os.environ.get("OMEGA_MULTI_GPU", "1") != "0"
    gpu_count = torch.cuda.device_count() if multi_gpu else 1
    devices = [torch.device(f"cuda:{i}") for i in range(max(1, gpu_count))]

    workers = []
    for idx, dev in enumerate(devices):
        torch.manual_seed(20260417)
        m = ReshadowOmegaModel(ast_bank, d_model=d_model, n_heads=n_heads, n_layers=n_layers, arch_version=arch_version).to(dev)
        if ckpt_path and os.path.exists(ckpt_path):
            load_compatible_state_dict(m, ckpt_path, ast_bank, dev)
        m.eval()
        m.graph_safe_inference = use_graphs
        if idx == 0 and export_rnet_path:
            m.export_rnet(export_rnet_path)
        ast_only_t, full_t = m.ast_enc.compute_card_tables(training_mode=False)

        def make_forward(model_ref, ast_t, full_table_ref):
            def _fwd(c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk, hidden_positions=None, output_mode=0):
                pol, _, wdl_p, _, deck_post, slot_logits_all, _ = model_ref(
                    c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                    training_mode=False, precomputed_tables=(ast_t, full_table_ref),
                    output_mode=output_mode, hidden_positions=hidden_positions)
                if output_mode == 1:
                    return wdl_p.float()
                if output_mode == 2:
                    return pol.float()
                opp_hid_mask = (c_idx == -1) & (~p_msk) & ((e_fts[:, :, 0] - 5.0).abs() < 0.1)
                if slot_logits_all is not None:
                    valid_c = (deck_post.float() >= 0.02).unsqueeze(1)
                    s_logits = slot_logits_all.float().masked_fill(~valid_c, -1e9)
                    s_probs = F.softmax(s_logits, dim=-1).masked_fill(~valid_c, 0.0)
                    has_valid = valid_c.any(dim=-1) & opp_hid_mask
                    top_p, top_i = s_probs.max(dim=-1)
                    slot_scores = torch.where(has_valid, top_p, torch.zeros_like(top_p))
                    slot_indices = torch.where(has_valid, top_i.float(), torch.full_like(top_p, -1.0))
                else:
                    slot_scores = torch.zeros_like(c_idx, dtype=torch.float32)
                    slot_indices = torch.full_like(c_idx, -1, dtype=torch.float32)
                return torch.cat([wdl_p.float(), pol.float(), deck_post.float(), slot_scores, slot_indices], dim=-1)
            return _fwd

        fwd_fn = make_forward(m, ast_only_t, full_t)
        fwds = {mode: (lambda *inputs, f=fwd_fn, mode=mode: f(*inputs, output_mode=mode)) for mode in (0, 1, 2)}
        grps = {mode: CudaInferenceGraphs(forward, limit=8) for mode, forward in fwds.items()} if use_graphs else {}
        workers.append({"device": dev, "model": m, "forwards": fwds, "graphs": grps, "lock": threading.Lock()})

    device = devices[0]
    model = workers[0]["model"]
    graphs = workers[0]["graphs"]
    compact_slots = os.environ.get("OMEGA_COMPACT_HIDDEN_SLOTS", "0") == "1"
    fixed_policy_batch = int(os.environ.get("OMEGA_POLICY_FIXED_BATCH", "0"))
    fixed_inference_batch = int(os.environ.get("OMEGA_INFERENCE_FIXED_BATCH", "0"))
    if not 0 <= fixed_policy_batch <= 128:
        raise ValueError("OMEGA_POLICY_FIXED_BATCH must be in [0,128]")
    if not 0 <= fixed_inference_batch <= 128:
        raise ValueError("OMEGA_INFERENCE_FIXED_BATCH must be in [0,128]")

    num_cards = model.num_cards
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

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(32)
    print(f"READY port={port} device={device} gpus={len(workers)} arch=v{arch_version} d={d_model} L={n_layers} cards={num_cards} cuda_graphs={use_graphs} fixed_batch={fixed_inference_batch} fixed_policy_batch={fixed_policy_batch}", flush=True)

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

    def record_stats(n_items, physical_items, wait_s, h2d_s, gpu_s):
        with stats_lock:
            stats["batches"] += 1
            stats["items"] += n_items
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
                f"graph_hits={sum(g.hits for g in graphs.values())} "
                f"graph_captures={sum(g.captures for g in graphs.values())} "
                f"eager_fallbacks={sum(g.eager_fallbacks for g in graphs.values())} "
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

    def handle_client(conn: socket.socket, worker_slot: int):
        nonlocal captured_items
        w = workers[worker_slot % len(workers)]
        w_dev = w["device"]
        w_lock = w["lock"]
        w_forwards = w["forwards"]
        w_graphs = w["graphs"]
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            while True:
                hdr = recv_exact(conn, 12)
                if not hdr:
                    break
                magic, bsz, c_cnt = struct.unpack("<iii", hdr)
                if magic == 0x51554954:  # 'QUIT'
                    conn.close()
                    os._exit(0)
                if magic not in (0x4F4D4732, 0x4F4D4733, 0x4F4D4734) or c_cnt != num_cards or not 1 <= bsz <= 4096:
                    break
                output_mode = {0x4F4D4732: 0, 0x4F4D4733: 1, 0x4F4D4734: 2}[magic]
                payload = recv_exact(conn, bsz * item_bytes)
                if not payload or len(payload) < bsz * item_bytes:
                    break

                # 在获取 GPU 锁之前先完成 CPU 侧解包与显式 .copy()，避免阻塞 GPU 计算管线
                arr = np.frombuffer(bytearray(payload), dtype=dt_item, count=bsz)
                e_fts_np = arr["feats"].copy()
                a_fts_np = arr["act_feats"].copy()
                t_wait0 = time.perf_counter()
                with w_lock, torch.cuda.device(w_dev), torch.no_grad(), gpu_slice("inference", lambda: torch.cuda.synchronize(w_dev)):
                    if capture_directory and captured_items < 256:
                        destination = os.path.join(capture_directory, f"{captured_items:06d}.bin")
                        with open(destination + ".tmp", "wb") as capture:
                            capture.write(hdr + payload)
                            capture.flush()
                            os.fsync(capture.fileno())
                        os.replace(destination + ".tmp", destination)
                        captured_items += bsz
                    t_wait1 = time.perf_counter()
                    c_idx = torch.from_numpy(arr["card_idx"]).to(device=w_dev, dtype=torch.long, non_blocking=True)
                    p_msk = torch.from_numpy(arr["pad_mask"]).to(device=w_dev, non_blocking=True).ne(0)
                    e_fts = torch.from_numpy(e_fts_np).to(device=w_dev, non_blocking=True)
                    own_b = torch.from_numpy(arr["own_bag"]).to(device=w_dev, dtype=torch.float32, non_blocking=True)
                    opp_b = torch.from_numpy(arr["opp_bag"]).to(device=w_dev, dtype=torch.float32, non_blocking=True)
                    clan = torch.from_numpy(arr["opp_clan"]).to(device=w_dev, dtype=torch.long, non_blocking=True)
                    a_knd = torch.from_numpy(arr["act_kind"]).to(device=w_dev, dtype=torch.long, non_blocking=True)
                    a_src = torch.from_numpy(arr["act_src"]).to(device=w_dev, dtype=torch.long, non_blocking=True)
                    a_dst = torch.from_numpy(arr["act_dst"]).to(device=w_dev, dtype=torch.long, non_blocking=True)
                    a_fts = torch.from_numpy(a_fts_np).to(device=w_dev, non_blocking=True)
                    l_msk = torch.from_numpy(arr["legal_mask"]).to(device=w_dev, non_blocking=True).ne(0)
                    t_h2d = time.perf_counter()

                    inputs = (c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk)
                    physical_batch = fixed_policy_batch if output_mode == 2 and fixed_policy_batch else fixed_inference_batch
                    if compact_slots and not physical_batch:
                        hidden = (arr["card_idx"] == -1) & (arr["pad_mask"] == 0) & (np.abs(e_fts_np[:, :, 0] - 5) < .1)
                        count = int(hidden.sum(axis=1).max())
                        width = next(size for size in (1, 4, 8, 16, 32, MAX_TOKENS) if size >= count)
                        positions = np.full((bsz, width), -1, dtype=np.int64)
                        for row in range(bsz):
                            indices = np.flatnonzero(hidden[row])
                            positions[row, :len(indices)] = indices
                        inputs += (torch.from_numpy(positions).to(w_dev),)
                    with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=fp16, cache_enabled=not use_graphs):
                        forward = w_graphs[output_mode] if use_graphs else lambda values: w_forwards[output_mode](*values)
                        prediction = fixed_batch_forward(inputs, physical_batch, forward)
                    out_mat = prediction.cpu().numpy().astype(np.float32)
                    if stats_on:
                        t_done = time.perf_counter()
                        physical_items = ((bsz + physical_batch - 1) // physical_batch * physical_batch) if physical_batch else bsz
                        record_stats(bsz, physical_items, t_wait1 - t_wait0, t_h2d - t_wait1, t_done - t_h2d)

                resp = struct.pack("<i", bsz) + out_mat.tobytes()
                conn.sendall(resp)
        finally:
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
    args = parser.parse_args()

    if args.mode == "init":
        torch.manual_seed(20260417)
        with open(args.ast_bank, "r", encoding="utf-8") as f:
            bank = json.load(f)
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
        serve_cuda_daemon(args.ast_bank, args.ckpt, args.rnet, args.port, fp16=args.fp16)
