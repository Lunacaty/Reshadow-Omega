# 第 1 册 · Python 训练与推理

> tools/reshadow_omega/ —— 模型定义、训练循环、CMA-MAE 代理与云端控制

> 摘自 `211-ReshadowOmega-全代码审查包.md` 第 1 册 / 共 7 册。

## `tools/reshadow_omega/omega_core.py`

````python
import argparse
import json
import math
import os
import socket
import struct
import threading
from typing import Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

MAX_TOKENS = 48
FEAT_DIM = 28
MAX_ACTIONS = 64
ACT_FEAT_DIM = 8

DEFAULT_D_MODEL = 192
DEFAULT_N_HEADS = 6
DEFAULT_N_LAYERS = 4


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
        num_vals = torch.zeros((self.num_cards, max_ast_len, 1), dtype=torch.float32)
        ast_pad = torch.ones((self.num_cards, max_ast_len), dtype=torch.bool)
        card_meta = torch.zeros((self.num_cards, 6), dtype=torch.float32)

        for i, c in enumerate(cards):
            card_meta[i, 0] = c["clanIdx"] / 7.0
            card_meta[i, 1] = c["kindIdx"] / 4.0
            card_meta[i, 2] = c["baseCost"] / 10.0
            card_meta[i, 3] = c["baseAtk"] / 10.0
            card_meta[i, 4] = c["baseLife"] / 10.0
            card_meta[i, 5] = 1.0 if c["isToken"] else 0.0
            for t_idx, tk in enumerate(c["tokens"]):
                tok_ids[i, t_idx] = tk["typeId"]
                depths[i, t_idx] = min(max(tk["depth"], 0), 15)
                num_vals[i, t_idx, 0] = math.tanh(tk["value"] / 10.0)
                ast_pad[i, t_idx] = False

        self.register_buffer("tok_ids", tok_ids)
        self.register_buffer("depths", depths)
        self.register_buffer("num_vals", num_vals)
        self.register_buffer("ast_pad", ast_pad)
        self.register_buffer("card_meta", card_meta)

        self.tok_emb = nn.Embedding(vocab_size, d_model)
        self.depth_emb = nn.Embedding(16, d_model)
        self.val_proj = nn.Linear(1, d_model)
        self.meta_proj = nn.Linear(6, d_model)

        ast_layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=4 if d_model % 4 == 0 else 2, dim_feedforward=d_model * 2,
            dropout=0.0, activation="gelu", batch_first=True, norm_first=True
        )
        self.ast_transformer = nn.TransformerEncoder(ast_layer, num_layers=2, enable_nested_tensor=False)
        self.ast_norm = nn.LayerNorm(d_model)
        self.id_residual = nn.Parameter(torch.zeros(self.num_cards, d_model))
        nn.init.normal_(self.id_residual, mean=0.0, std=0.02)
        self.full_norm = nn.LayerNorm(d_model)

    def compute_card_tables(
        self,
        training_mode: bool = False,
        zero_shot_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        h = self.tok_emb(self.tok_ids) + self.depth_emb(self.depths) + self.val_proj(self.num_vals)
        h = self.ast_transformer(h, src_key_padding_mask=self.ast_pad)
        valid = (~self.ast_pad).float().unsqueeze(-1)
        pooled = (h * valid).sum(dim=1) / valid.sum(dim=1).clamp(min=1.0)
        ast_only = self.ast_norm(pooled + self.meta_proj(self.card_meta))

        res = self.id_residual
        if zero_shot_mask is not None:
            res = res * (~zero_shot_mask).float().unsqueeze(-1)
        if training_mode and self.id_dropout > 0:
            keep_mask = (torch.rand((self.num_cards, 1), device=ast_only.device) >= self.id_dropout).float()
            res = res * keep_mask
        full_emb = self.full_norm(ast_only + res)
        return ast_only, full_emb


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
    ):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads
        self.n_layers = n_layers
        self.ast_enc = SymbolicAstEncoder(ast_bank, d_model=d_model)
        num_cards = self.ast_enc.num_cards
        self.num_cards = num_cards

        self.feat_proj = nn.Linear(FEAT_DIM, d_model)
        self.clan_emb = nn.Embedding(8, d_model)

        # OpponentBeliefNet B_phi
        self.bel_obs = nn.Linear(num_cards, d_model)
        self.bel_hid = nn.Linear(2 * d_model, d_model)
        self.bel_deck = nn.Linear(d_model, num_cards)
        self.bel_slot_feat = nn.Linear(4, d_model)

        # Entity Set-Transformer Backbone
        self.blocks = nn.ModuleList([PreLnBlock(d_model, n_heads) for _ in range(n_layers)])
        self.final_ln = nn.LayerNorm(d_model, eps=1e-5)

        # Pointer + Tactical Edge Policy Head
        self.src_proj = nn.Linear(d_model, d_model)
        self.dst_proj = nn.Linear(d_model, d_model)
        self.ctx_proj = nn.Linear(d_model, d_model)
        self.act_feat_proj = nn.Linear(ACT_FEAT_DIM, d_model)
        self.kind_emb = nn.Embedding(16, d_model)
        self.pol_hid = nn.Linear(d_model, d_model // 2)
        self.pol_out = nn.Linear(d_model // 2, 1)

        # WDL Value Head (100% 纯真实胜平负监督)
        self.wdl_hid = nn.Linear(2 * d_model, d_model)
        self.wdl_out = nn.Linear(d_model, 3)

        # KataGo 式辅助监督头（仅训练期启用，推理导出裁剪零开销）：
        # [当回合斩杀标志, 下回合己方血量变化, 下回合敌方血量变化, 距离终局剩余回合归一化]
        self.aux_head = nn.Sequential(
            nn.Linear(2 * d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 4),
        )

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
    ):
        bsz, seq_len, _ = entity_feats.shape
        if precomputed_tables is not None:
            ast_only_emb, full_emb = precomputed_tables
        else:
            ast_only_emb, full_emb = self.ast_enc.compute_card_tables(
                training_mode=training_mode, zero_shot_mask=zero_shot_mask
            )

        # 1. Opponent Belief Net
        obs_norm = obs_opp_bag / 3.0
        bel_obs_v = self.bel_obs(obs_norm)
        bel_in = torch.cat([self.clan_emb(opp_clan_idx.clamp(0, 7)), bel_obs_v], dim=-1)
        bel_h = F.silu(self.bel_hid(bel_in))
        deck_post_logits = self.bel_deck(bel_h)
        max_rem = (3.0 - obs_opp_bag).clamp(min=0.0)
        deck_posterior = torch.sigmoid(deck_post_logits) * max_rem  # [B, C]

        # 2. Initial Entity Embeddings
        x = self.feat_proj(entity_feats)  # [B, S, D]

        # Token 2: [MY_DECK_CTX] MeanPool over remaining deck cards
        deck_sum = torch.matmul(own_deck_bag, full_emb)
        deck_cnt = own_deck_bag.sum(dim=-1, keepdim=True).clamp(min=1.0)
        my_deck_vec = deck_sum / deck_cnt
        x = x.clone()
        x[:, 2, :] = x[:, 2, :] + my_deck_vec

        # Known normal cards (card_indices >= 0)
        norm_mask = (card_indices >= 0) & (~pad_mask)
        if norm_mask.any():
            safe_idx = card_indices.clamp(0, self.num_cards - 1)
            x = torch.where(norm_mask.unsqueeze(-1), x + full_emb[safe_idx], x)

        # Zero-shot AST-only cards (card_indices <= -2): 统一经由 full_norm 对齐至主干网络训练期的 res=0 表征空间
        zs_mask = (card_indices <= -2) & (~pad_mask)
        if zs_mask.any():
            zs_idx = (-2 - card_indices).clamp(0, self.num_cards - 1)
            zs_full_ast = self.ast_enc.full_norm(ast_only_emb[zs_idx])
            x = torch.where(zs_mask.unsqueeze(-1), x + zs_full_ast, x)

        # Hidden opponent hand slots (card_indices == -1 and token_type == 5.0)
        opp_hid_mask = (card_indices == -1) & (~pad_mask) & ((entity_feats[:, :, 0] - 5.0).abs() < 0.1)
        slot_logits_all = None
        if opp_hid_mask.any():
            slot_f4 = entity_feats[:, :, 24:28]
            slot_q = F.silu(self.bel_slot_feat(slot_f4)) + bel_h.unsqueeze(1)  # [B, S, D]
            raw_dots = torch.matmul(slot_q, ast_only_emb.t()) / math.sqrt(self.d_model)
            prior_log = torch.log(deck_posterior.unsqueeze(1) + 1e-4)
            unmasked_slot_logits = raw_dots + prior_log
            valid_c = (deck_posterior >= 0.02).unsqueeze(1)
            neg_inf_s = -1e4 if raw_dots.dtype in (torch.float16, torch.bfloat16) else -1e9
            masked_slot_logits = unmasked_slot_logits.masked_fill(~valid_c, neg_inf_s)
            slot_probs = F.softmax(masked_slot_logits, dim=-1)
            slot_probs = slot_probs.masked_fill(~valid_c, 0.0)
            # 训练期返回未截断对数似然，防止后验 <0.02 的真实暗牌槽位因 -1e4 硬掩码与 clamp 陷入零梯度死区
            slot_logits_all = unmasked_slot_logits if training_mode else masked_slot_logits
            exp_emb = torch.matmul(slot_probs, full_emb)
            x = torch.where(opp_hid_mask.unsqueeze(-1), x + exp_emb, x)

        # 3. Pre-LN Transformer Backbone (训练期若对主阶段样本触发 wdl_deck_dropout，同步在注意力掩码中隔离 Token 2 [MY_DECK_CTX] 以物理阻断 [CLS_GLOBAL] 偷记牌表签名)
        drop_deck_mask = None
        backbone_pad = pad_mask
        if training_mode and wdl_deck_dropout > 0.0:
            is_main_phase = entity_feats[:, 0, 24] < 0.1
            drop_deck_mask = (torch.rand((bsz,), device=x.device) < wdl_deck_dropout) & is_main_phase
            if drop_deck_mask.any():
                backbone_pad = pad_mask.clone()
                backbone_pad[drop_deck_mask, 2] = True

        for blk in self.blocks:
            x = blk(x, backbone_pad)
        x = self.final_ln(x)

        # 4. WDL Value Head & KataGo Aux Head (Inverted Dropout 无偏尺度对齐，推理期保持 1.0 期望零偏移)
        deck_ctx_h = x[:, 2, :]
        if drop_deck_mask is not None:
            inv_scale = 1.0 / max(1e-4, 1.0 - wdl_deck_dropout) if wdl_deck_dropout < 1.0 else 0.0
            keep_factor = torch.where(
                drop_deck_mask.unsqueeze(-1),
                torch.zeros((bsz, 1), dtype=deck_ctx_h.dtype, device=x.device),
                torch.full((bsz, 1), inv_scale, dtype=deck_ctx_h.dtype, device=x.device),
            )
            is_main_col = (entity_feats[:, 0, 24] < 0.1).unsqueeze(-1)
            eff_deck_ctx = torch.where(is_main_col, deck_ctx_h * keep_factor, deck_ctx_h)
            wdl_state_sum = torch.cat([x[:, 0, :], eff_deck_ctx], dim=-1)
        else:
            wdl_state_sum = torch.cat([x[:, 0, :], deck_ctx_h], dim=-1)
        wdl_logits = self.wdl_out(F.silu(self.wdl_hid(wdl_state_sum)))  # [B, 3]
        wdl_probs = F.softmax(wdl_logits, dim=-1)
        state_sum = wdl_state_sum
        aux_preds = self.aux_head(state_sum) if training_mode else None

        # 5. Pointer + Tactical Edge Policy Head
        src_all = self.src_proj(x)
        dst_all = self.dst_proj(x)
        ctx_vec = self.ctx_proj(x[:, 0, :]).unsqueeze(1)

        b_idx = torch.arange(bsz, device=x.device).unsqueeze(-1)
        s_h = src_all[b_idx, act_src.clamp(0, seq_len - 1)]
        d_h = dst_all[b_idx, act_dst.clamp(0, seq_len - 1)]
        k_h = self.kind_emb(act_kinds.clamp(0, 15))
        a_h = self.act_feat_proj(act_feats)
        joint = F.silu(s_h + d_h + k_h + a_h + ctx_vec)
        pol_logits = self.pol_out(F.silu(self.pol_hid(joint))).squeeze(-1)
        neg_inf_p = -1e4 if pol_logits.dtype in (torch.float16, torch.bfloat16) else -1e9
        pol_logits = pol_logits.masked_fill(~legal_mask, neg_inf_p)

        return pol_logits, wdl_logits, wdl_probs, deck_post_logits, deck_posterior, slot_logits_all, aux_preds

    @torch.no_grad()
    def export_rnet(self, out_path: str, zero_shot_mask: Optional[torch.Tensor] = None):
        self.eval()
        ast_only, full_emb = self.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

        def write_t(f, t: torch.Tensor):
            arr = t.detach().cpu().contiguous().numpy().astype(np.float32)
            f.write(arr.tobytes())

        with open(out_path, "wb") as f:
            f.write(b"RNETv210")
            f.write(struct.pack("<iiii", self.num_cards, self.d_model, self.n_heads, self.n_layers))
            write_t(f, ast_only)
            write_t(f, full_emb)
            write_t(f, self.feat_proj.weight)
            write_t(f, self.feat_proj.bias)
            write_t(f, self.clan_emb.weight)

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
            # 尾部追加经 full_norm 归一化的纯 AST 卡牌表征表（向后兼容旧版无尾部 RNETv210 文件）
            write_t(f, self.ast_enc.full_norm(ast_only))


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
    exact_same_pool = (
        len(target_card_ids) == old_n
        and state_dict["ast_enc.tok_emb.weight"].shape == model.ast_enc.tok_emb.weight.shape
        and state_dict["ast_enc.tok_ids"].shape == model.ast_enc.tok_ids.shape
        and (
            same_encoded_buffers
            or (
                (base_card_ids is None or target_card_ids == [int(x) for x in base_card_ids])
                and (base_token_vocab is None or target_vocab == base_token_vocab)
            )
        )
    )
    if exact_same_pool:
        model.load_state_dict(state_dict)
        return False

    old_id_to_idx = {}
    if base_card_ids and len(base_card_ids) == old_n:
        old_id_to_idx = {int(cid): idx for idx, cid in enumerate(base_card_ids)}
    elif len(target_card_ids) == old_n:
        old_id_to_idx = {int(cid): idx for idx, cid in enumerate(target_card_ids)}

    new_sd = model.state_dict()
    with torch.no_grad():
        for k, v_new in new_sd.items():
            if k in ("ast_enc.tok_ids", "ast_enc.depths", "ast_enc.num_vals", "ast_enc.ast_pad", "ast_enc.card_meta"):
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


def serve_cuda_daemon(ast_bank_path: str, ckpt_path: Optional[str], export_rnet_path: Optional[str], port: int, fp16: bool = False):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    with open(ast_bank_path, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    model = ReshadowOmegaModel(ast_bank).to(device)
    if ckpt_path and os.path.exists(ckpt_path):
        load_compatible_state_dict(model, ckpt_path, ast_bank, device)
    model.eval()
    if export_rnet_path:
        model.export_rnet(export_rnet_path)

    ast_only_table, full_table = model.ast_enc.compute_card_tables(training_mode=False)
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
    print(f"READY port={port} device={device} cards={num_cards}", flush=True)

    gpu_lock = threading.Lock()

    def handle_client(conn: socket.socket):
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
                if magic != 0x4F4D4732 or c_cnt != num_cards:
                    break
                payload = recv_exact(conn, bsz * item_bytes)
                if not payload or len(payload) < bsz * item_bytes:
                    break

                arr = np.frombuffer(bytearray(payload), dtype=dt_item, count=bsz)
                with gpu_lock, torch.no_grad():
                    c_idx = torch.from_numpy(arr["card_idx"]).to(device=device, dtype=torch.long, non_blocking=True)
                    p_msk = torch.from_numpy(arr["pad_mask"]).to(device=device, non_blocking=True).ne(0)
                    e_fts = torch.from_numpy(arr["feats"]).to(device=device, non_blocking=True)
                    own_b = torch.from_numpy(arr["own_bag"]).to(device=device, dtype=torch.float32, non_blocking=True)
                    opp_b = torch.from_numpy(arr["opp_bag"]).to(device=device, dtype=torch.float32, non_blocking=True)
                    clan = torch.from_numpy(arr["opp_clan"]).to(device=device, dtype=torch.long, non_blocking=True)
                    a_knd = torch.from_numpy(arr["act_kind"]).to(device=device, dtype=torch.long, non_blocking=True)
                    a_src = torch.from_numpy(arr["act_src"]).to(device=device, dtype=torch.long, non_blocking=True)
                    a_dst = torch.from_numpy(arr["act_dst"]).to(device=device, dtype=torch.long, non_blocking=True)
                    a_fts = torch.from_numpy(arr["act_feats"]).to(device=device, non_blocking=True)
                    l_msk = torch.from_numpy(arr["legal_mask"]).to(device=device, non_blocking=True).ne(0)

                    with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=(fp16 and device.type == "cuda")):
                        pol, _, wdl_p, _, deck_post, slot_logits_all, _ = model(
                            c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                            training_mode=False, precomputed_tables=(ast_only_table, full_table)
                        )
                    opp_hid_mask = (c_idx == -1) & (~p_msk) & ((e_fts[:, :, 0] - 5.0).abs() < 0.1)
                    if slot_logits_all is not None and opp_hid_mask.any():
                        valid_c = (deck_post.float() >= 0.02).unsqueeze(1)
                        s_logits = slot_logits_all.float().masked_fill(~valid_c, -1e9)
                        s_probs = F.softmax(s_logits, dim=-1).masked_fill(~valid_c, 0.0)
                        has_valid = valid_c.any(dim=-1) & opp_hid_mask
                        top_p, top_i = s_probs.max(dim=-1)
                        slot_scores = torch.where(has_valid, top_p, torch.zeros_like(top_p))
                        slot_indices = torch.where(has_valid, top_i.float(), torch.full_like(top_p, -1.0))
                    else:
                        slot_scores = torch.zeros((bsz, MAX_TOKENS), dtype=torch.float32, device=device)
                        slot_indices = torch.full((bsz, MAX_TOKENS), -1.0, dtype=torch.float32, device=device)

                    out_mat = torch.cat(
                        [wdl_p.float(), pol.float(), deck_post.float(), slot_scores, slot_indices],
                        dim=-1,
                    ).cpu().numpy().astype(np.float32)

                resp = struct.pack("<i", bsz) + out_mat.tobytes()
                conn.sendall(resp)
        finally:
            conn.close()

    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle_client, args=(c,), daemon=True).start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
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
        m = ReshadowOmegaModel(bank).to(dev)
        adapted = load_compatible_state_dict(m, args.ckpt, bank, dev)
        zs_mask = None
        if args.zero_shot_indices:
            zs_mask = torch.zeros(m.num_cards, dtype=torch.bool, device=dev)
            for idx in args.zero_shot_indices:
                if 0 <= int(idx) < m.num_cards:
                    zs_mask[int(idx)] = True
            with torch.no_grad():
                m.ast_enc.id_residual.data[zs_mask] = 0.0
        m.eval()
        if args.out_ckpt:
            os.makedirs(os.path.dirname(os.path.abspath(args.out_ckpt)), exist_ok=True)
            torch.save(m.state_dict(), args.out_ckpt)
        if args.rnet:
            m.export_rnet(args.rnet, zero_shot_mask=zs_mask)
        print(f"ADAPT_OK cards={m.num_cards} adapted={adapted}")
    elif args.mode == "daemon":
        serve_cuda_daemon(args.ast_bank, args.ckpt, args.rnet, args.port, fp16=args.fp16)
````

## `tools/reshadow_omega/train_omega.py`

````python
import argparse
import copy
import json
import os
import time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from omega_core import (
    ACT_FEAT_DIM,
    FEAT_DIM,
    MAX_ACTIONS,
    MAX_TOKENS,
    ReshadowOmegaModel,
    load_compatible_state_dict,
)


def build_traj_dtype(num_cards: int) -> np.dtype:
    return np.dtype([
        ("wdl", "u1"),
        ("opp_clan", "u1"),
        ("act_cnt", "u1"),
        ("phase_flag", "u1"),
        ("card_idx", "<i2", (MAX_TOKENS,)),
        ("pad_mask", "u1", (MAX_TOKENS,)),
        ("feats", "<f4", (MAX_TOKENS, FEAT_DIM)),
        ("own_bag", "u1", (num_cards,)),
        ("opp_bag", "u1", (num_cards,)),
        ("act_kind", "u1", (MAX_ACTIONS,)),
        ("act_src", "u1", (MAX_ACTIONS,)),
        ("act_dst", "u1", (MAX_ACTIONS,)),
        ("act_feats", "<f4", (MAX_ACTIONS, ACT_FEAT_DIM)),
        ("legal_mask", "u1", (MAX_ACTIONS,)),
        ("target_pol", "<f4", (MAX_ACTIONS,)),
        ("true_opp_hid_bag", "u1", (num_cards,)),
        ("true_slot_cards", "<i2", (MAX_TOKENS,)),
        ("aux_targets", "<f4", (4,)),
    ])


def evaluate_belief_recall(model: ReshadowOmegaModel, data: np.ndarray, device: torch.device, non_token_mask: torch.Tensor) -> dict:
    model.eval()
    turns = data["feats"][:, 0, 1] * 10.0
    mid_idx = np.where((turns >= 4.5) & (data["true_opp_hid_bag"].sum(axis=1) >= 5))[0]
    if len(mid_idx) == 0:
        mid_idx = np.arange(min(len(data), 512))
    else:
        mid_idx = mid_idx[:1024]

    sub = data[mid_idx]
    with torch.no_grad():
        c_idx = torch.from_numpy(sub["card_idx"].astype(np.int64)).to(device)
        p_msk = torch.from_numpy(sub["pad_mask"] != 0).to(device)
        e_fts = torch.from_numpy(sub["feats"].copy()).to(device)
        own_b = torch.from_numpy(sub["own_bag"].astype(np.float32)).to(device)
        opp_b = torch.from_numpy(sub["opp_bag"].astype(np.float32)).to(device)
        clan = torch.from_numpy(sub["opp_clan"].astype(np.int64)).to(device)
        a_knd = torch.from_numpy(sub["act_kind"].astype(np.int64)).to(device)
        a_src = torch.from_numpy(sub["act_src"].astype(np.int64)).to(device)
        a_dst = torch.from_numpy(sub["act_dst"].astype(np.int64)).to(device)
        a_fts = torch.from_numpy(sub["act_feats"].copy()).to(device)
        l_msk = torch.from_numpy(sub["legal_mask"] != 0).to(device)
        true_bag = torch.from_numpy(sub["true_opp_hid_bag"].astype(np.float32)).to(device)

        _, _, _, _, deck_post, _, _ = model(
            c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk, training_mode=False
        )

        masked_post = deck_post * non_token_mask.unsqueeze(0)
        topk_pred = masked_post.topk(k=10, dim=-1).indices
        true_present = (true_bag > 0.5).float()

        hits_model = torch.gather(true_present, 1, topk_pred).sum(dim=-1)
        total_distinct = true_present.sum(dim=-1).clamp(min=1.0)
        model_recall = (hits_model / total_distinct).mean().item()

        num_constructible = non_token_mask.sum().item()
        uniform_recall = 10.0 / max(1.0, num_constructible)
        ratio = model_recall / max(1e-6, uniform_recall)
        return {
            "samples": int(len(mid_idx)),
            "modelTop10Recall": round(model_recall, 4),
            "uniformTop10Recall": round(uniform_recall, 4),
            "liftOverUniform": round(ratio, 2),
        }


def train_pipeline(args):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    model = ReshadowOmegaModel(ast_bank).to(device)
    if args.init_ckpt and os.path.exists(args.init_ckpt):
        load_compatible_state_dict(model, args.init_ckpt, ast_bank, device)

    num_cards = model.num_cards
    zero_shot_mask = torch.zeros(num_cards, dtype=torch.bool, device=device)
    if args.zero_shot_indices:
        for idx in args.zero_shot_indices:
            if 0 <= idx < num_cards:
                zero_shot_mask[idx] = True
        with torch.no_grad():
            model.ast_enc.id_residual.data[zero_shot_mask] = 0.0

    anchor_model = None
    if args.rnad_anchor and os.path.exists(args.rnad_anchor):
        anchor_model = copy.deepcopy(model).to(device)
        load_compatible_state_dict(anchor_model, args.rnad_anchor, ast_bank, device)
        anchor_model.eval()
        for p in anchor_model.parameters():
            p.requires_grad_(False)

    non_token_mask = torch.tensor(
        [0.0 if c["isToken"] else 1.0 for c in ast_bank["cards"]],
        dtype=torch.float32, device=device
    )
    card_clan_idx = torch.tensor(
        [int(c["clanIdx"]) for c in ast_bank["cards"]],
        dtype=torch.long, device=device
    )
    bel_card_mask = non_token_mask.clone()
    if zero_shot_mask.any():
        bel_card_mask[zero_shot_mask] = 0.0

    def build_sample_belief_mask(opp_clan_col: torch.Tensor) -> torch.Tensor:
        # 仅对「非衍生构筑卡、非物理隔离零样本卡、且属于敌方主职业或中立」的合法候选卡计算牌库后验 BCE，
        # 既杜绝将零样本留出卡误训成 0% 携带负样本，又将模型容量聚焦于敌方职业真实构筑空间。
        c_row = card_clan_idx.unsqueeze(0)
        o_col = opp_clan_col.unsqueeze(1)
        legal_clan = (c_row == 0) | (c_row == o_col) | (o_col <= 0)
        return legal_clan.float() * bel_card_mask.unsqueeze(0)

    dt = build_traj_dtype(num_cards)
    train_chunks, val_chunks = [], []
    total_samples = 0
    for p in args.traj_files:
        if os.path.exists(p) and os.path.getsize(p) >= dt.itemsize:
            raw = np.fromfile(p, dtype=dt)
            if len(raw) == 0:
                continue
            total_samples += len(raw)
            # 按每个轨迹分片内部前 90% 训练 / 后 10% 留出切分，并将切分点严格对齐至独立对局起点（兼容战术演练单步分片与无换牌/连号对局）
            is_drill_file = "drill" in os.path.basename(p).lower()
            def is_match_start(arr: np.ndarray, idx: int) -> bool:
                if idx <= 0 or is_drill_file:
                    return True
                if arr["phase_flag"][idx] == 1 and arr["phase_flag"][idx - 1] != 1:
                    return True
                if idx >= 2 and arr["phase_flag"][idx] == 1 and arr["phase_flag"][idx - 1] == 1 and arr["phase_flag"][idx - 2] == 1:
                    return True
                cur_turn = float(arr["feats"][idx, 0, 1])
                prev_turn = float(arr["feats"][idx - 1, 0, 1])
                if cur_turn + 0.04 < prev_turn:
                    return True
                if cur_turn <= 0.08 and prev_turn >= 0.14:
                    return True
                return False

            sp = max(1, int(len(raw) * 0.90))
            search_lo = max(1, sp - 96)
            search_hi = min(len(raw), sp + 96)
            for cand_sp in range(sp, search_hi):
                if is_match_start(raw, cand_sp):
                    sp = cand_sp
                    break
            else:
                for cand_sp in range(sp - 1, search_lo - 1, -1):
                    if is_match_start(raw, cand_sp):
                        sp = cand_sp
                        break
            train_chunks.append(raw[:sp])
            if sp < len(raw):
                val_chunks.append(raw[sp:])
    if not train_chunks:
        raise RuntimeError("未找到有效轨迹样本文件。")
    train_data = np.concatenate(train_chunks, axis=0)
    val_data = np.concatenate(val_chunks, axis=0) if val_chunks else train_data[:min(512, len(train_data))]

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    total_steps = max(1, args.epochs * ((len(train_data) + args.batch_size - 1) // args.batch_size))
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=total_steps, eta_min=args.lr * 0.08)

    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))

    def eval_validation_losses(eval_model: ReshadowOmegaModel, v_data: np.ndarray) -> dict:
        eval_model.eval()
        vp_sum, vw_sum, va_sum, vb_sum, v_cnt = 0.0, 0.0, 0.0, 0.0, 0
        with torch.no_grad():
            for st in range(0, len(v_data), args.batch_size):
                vb = v_data[st:st + args.batch_size]
                if len(vb) == 0:
                    continue
                c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
                p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
                e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
                own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
                opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
                clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
                a_knd = torch.from_numpy(vb["act_kind"].astype(np.int64)).to(device)
                a_src = torch.from_numpy(vb["act_src"].astype(np.int64)).to(device)
                a_dst = torch.from_numpy(vb["act_dst"].astype(np.int64)).to(device)
                a_fts = torch.from_numpy(vb["act_feats"].copy()).to(device)
                l_msk = torch.from_numpy(vb["legal_mask"] != 0).to(device)
                t_pol = torch.from_numpy(vb["target_pol"].copy()).to(device)
                t_wdl = torch.from_numpy(vb["wdl"].astype(np.int64)).to(device)
                t_bag = torch.from_numpy(vb["true_opp_hid_bag"].astype(np.float32)).to(device)
                t_slots = torch.from_numpy(vb["true_slot_cards"].astype(np.int64)).to(device)
                t_aux = torch.from_numpy(vb["aux_targets"].copy()).to(device)

                # training_mode=True 仅在 id_dropout=0 下用于获取 aux_preds 与未截断 slot_logits（先暂时关闭 id_dropout）
                saved_id_drop = eval_model.ast_enc.id_dropout
                eval_model.ast_enc.id_dropout = 0.0
                try:
                    pol_l, wdl_l, _, d_post_l, _, v_slot_l, v_aux_p = eval_model(
                        c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                        training_mode=True, zero_shot_mask=zero_shot_mask, wdl_deck_dropout=0.0
                    )
                finally:
                    eval_model.ast_enc.id_dropout = saved_id_drop

                l_pi = torch.where(l_msk, F.log_softmax(pol_l.float(), dim=-1), torch.zeros_like(pol_l, dtype=torch.float32))
                vp = -(t_pol * l_pi).sum(dim=-1).mean().item()
                v_one_hot = F.one_hot(t_wdl.clamp(0, 2), num_classes=3).float()
                v_smooth_wdl = 0.97 * v_one_hot + 0.01
                vw = -(v_smooth_wdl * F.log_softmax(wdl_l.float(), dim=-1)).sum(dim=-1).mean().item()
                va = F.smooth_l1_loss(v_aux_p.float(), t_aux).item() if v_aux_p is not None else 0.0

                m_rem = (3.0 - opp_b).clamp(min=1e-4)
                v_bel_mask = build_sample_belief_mask(clan)
                vb_raw = F.binary_cross_entropy_with_logits(d_post_l.float(), (t_bag / m_rem).clamp(0.0, 1.0), reduction="none")
                vb_deck = ((vb_raw * v_bel_mask).sum() / v_bel_mask.sum().clamp(min=1.0)).item()
                vb_slot = 0.0
                if v_slot_l is not None:
                    v_valid_slot = (t_slots >= 0) & (t_slots < num_cards)
                    if v_valid_slot.any():
                        vb_slot = F.cross_entropy(v_slot_l.float()[v_valid_slot].clamp(min=-20.0), t_slots[v_valid_slot]).item()
                vb_loss = vb_deck + 0.35 * vb_slot

                w_n = len(vb)
                vp_sum += vp * w_n
                vw_sum += vw * w_n
                va_sum += va * w_n
                vb_sum += vb_loss * w_n
                v_cnt += w_n
        d_n = max(1, v_cnt)
        vp_m, vw_m, va_m, vb_m = vp_sum / d_n, vw_sum / d_n, va_sum / d_n, vb_sum / d_n
        return {
            "valPolicyLoss": round(vp_m, 4),
            "valWdlLoss": round(vw_m, 4),
            "valAuxLoss": round(va_m, 4),
            "valBeliefLoss": round(vb_m, 4),
            "valComposite": round(vp_m + 0.85 * vw_m + 0.30 * va_m + 0.80 * vb_m, 4),
        }

    t0 = time.time()
    history = []
    best_val_comp = float("inf")
    best_state = None
    best_epoch_metrics = None

    for epoch in range(1, args.epochs + 1):
        model.train()
        ep_perm = np.random.permutation(len(train_data))
        pol_loss_sum, wdl_loss_sum, bel_loss_sum, aux_loss_sum, rnad_loss_sum, n_batches = 0.0, 0.0, 0.0, 0.0, 0.0, 0

        for start in range(0, len(train_data), args.batch_size):
            batch = train_data[ep_perm[start:start + args.batch_size]]
            if len(batch) < 4:
                continue

            c_idx = torch.from_numpy(batch["card_idx"].astype(np.int64)).to(device, non_blocking=True)
            p_msk = torch.from_numpy(batch["pad_mask"] != 0).to(device, non_blocking=True)
            e_fts = torch.from_numpy(batch["feats"].copy()).to(device, non_blocking=True)
            own_b = torch.from_numpy(batch["own_bag"].astype(np.float32)).to(device, non_blocking=True)
            opp_b = torch.from_numpy(batch["opp_bag"].astype(np.float32)).to(device, non_blocking=True)
            clan = torch.from_numpy(batch["opp_clan"].astype(np.int64)).to(device, non_blocking=True)
            a_knd = torch.from_numpy(batch["act_kind"].astype(np.int64)).to(device, non_blocking=True)
            a_src = torch.from_numpy(batch["act_src"].astype(np.int64)).to(device, non_blocking=True)
            a_dst = torch.from_numpy(batch["act_dst"].astype(np.int64)).to(device, non_blocking=True)
            a_fts = torch.from_numpy(batch["act_feats"].copy()).to(device, non_blocking=True)
            l_msk = torch.from_numpy(batch["legal_mask"] != 0).to(device, non_blocking=True)

            target_pol = torch.from_numpy(batch["target_pol"].copy()).to(device, non_blocking=True)
            wdl_target = torch.from_numpy(batch["wdl"].astype(np.int64)).to(device, non_blocking=True)
            true_hid_bag = torch.from_numpy(batch["true_opp_hid_bag"].astype(np.float32)).to(device, non_blocking=True)
            true_slots = torch.from_numpy(batch["true_slot_cards"].astype(np.int64)).to(device, non_blocking=True)
            aux_targets = torch.from_numpy(batch["aux_targets"].copy()).to(device, non_blocking=True)

            # 对己方牌库袋施加轻量单卡伯努利扰动 (默认 12%) 防止死记特定 40 张牌表签名，同时完整保留构筑条件化能力
            if args.deck_dropout > 0.0:
                deck_noise = (torch.rand_like(own_b) >= args.deck_dropout).float()
                own_b_reg = own_b * deck_noise
            else:
                own_b_reg = own_b

            with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                pol_logits, wdl_logits, _, deck_post_logits, _, slot_logits_all, aux_preds = model(
                    c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                    training_mode=True, zero_shot_mask=zero_shot_mask, wdl_deck_dropout=args.wdl_deck_dropout
                )

                # 1. Policy KL / Cross-Entropy vs Teacher or Gumbel Improved Policy
                log_pi = F.log_softmax(pol_logits.float(), dim=-1)
                log_pi = torch.where(l_msk, log_pi, torch.zeros_like(log_pi))
                loss_pol = -(target_pol * log_pi).sum(dim=-1).mean()

                # 2. 100% 真实对局胜平负 WDL 交叉熵（彻底移除人工血差/场攻公式掺杂！）
                hard_one_hot = F.one_hot(wdl_target.clamp(0, 2), num_classes=3).float()
                smooth_wdl = 0.97 * hard_one_hot + 0.01
                loss_wdl = -(smooth_wdl * F.log_softmax(wdl_logits.float(), dim=-1)).sum(dim=-1).mean()

                # 3. KataGo 真实轨迹未来量辅助监督头 (加速表征收敛，推理期零开销)
                loss_aux = F.smooth_l1_loss(aux_preds.float(), aux_targets)

                # 4. Opponent Belief Loss (Deck Remaining Fraction BCE on legal non-heldout cards + Hidden Hand Slot CE)
                max_rem = (3.0 - opp_b).clamp(min=1e-4)
                target_frac = (true_hid_bag / max_rem).clamp(0.0, 1.0)
                b_bel_mask = build_sample_belief_mask(clan)
                bce_deck_raw = F.binary_cross_entropy_with_logits(deck_post_logits.float(), target_frac, reduction="none")
                loss_bel_deck = (bce_deck_raw * b_bel_mask).sum() / b_bel_mask.sum().clamp(min=1.0)

                loss_bel_slot = torch.tensor(0.0, device=device)
                if slot_logits_all is not None:
                    valid_slot = (true_slots >= 0) & (true_slots < num_cards)
                    if valid_slot.any():
                        s_logits = slot_logits_all.float()[valid_slot].clamp(min=-20.0)
                        s_targets = true_slots[valid_slot]
                        loss_bel_slot = F.cross_entropy(s_logits, s_targets)

                loss_bel = loss_bel_deck + 0.35 * loss_bel_slot

                # 5. R-NaD 正则化锚点策略变换 (Perolat et al., Science 2022)：
                #    一方面在改进策略目标中按 eta 几何混合锚点策略 pi_reg（等价于单步熵正则奖励修正 -eta * log(pi/pi_reg)），
                #    另一方面保留前向 KL 阻尼，从变分不等式层面抑制非传递克制循环震荡。
                loss_rnad = torch.tensor(0.0, device=device)
                if anchor_model is not None and args.rnad_kl > 0:
                    with torch.no_grad():
                        anc_pol, _, _, _, _, _, _ = anchor_model(
                            c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                            training_mode=False, zero_shot_mask=zero_shot_mask
                        )
                        log_anc = F.log_softmax(anc_pol.float(), dim=-1)
                        log_anc = torch.where(l_msk, log_anc, torch.zeros_like(log_anc))
                        eta_mix = min(0.25, float(args.rnad_kl) * 2.0)
                        reg_log_target = (1.0 - eta_mix) * torch.log(target_pol.clamp(min=1e-4)) + eta_mix * log_anc
                        reg_log_target = reg_log_target.masked_fill(~l_msk, -1e9)
                        reg_target_pol = F.softmax(reg_log_target, dim=-1) * l_msk.float()
                    loss_pol = -(reg_target_pol * log_pi).sum(dim=-1).mean()
                    pi = F.softmax(pol_logits.float(), dim=-1) * l_msk.float()
                    loss_rnad = (pi * (log_pi - log_anc)).sum(dim=-1).mean()

                total_loss = loss_pol + 0.85 * loss_wdl + 0.30 * loss_aux + 0.80 * loss_bel + args.rnad_kl * loss_rnad

            optimizer.zero_grad(set_to_none=True)
            if scaler.is_enabled():
                scaler.scale(total_loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                scaler.step(optimizer)
                scaler.update()
            else:
                total_loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                optimizer.step()

            if zero_shot_mask.any():
                with torch.no_grad():
                    model.ast_enc.id_residual.data[zero_shot_mask] = 0.0

            scheduler.step()

            pol_loss_sum += loss_pol.item()
            wdl_loss_sum += loss_wdl.item()
            bel_loss_sum += loss_bel.item()
            aux_loss_sum += loss_aux.item()
            rnad_loss_sum += loss_rnad.item()
            n_batches += 1

        denom = max(1, n_batches)
        val_m = eval_validation_losses(model, val_data)
        ep_entry = {
            "epoch": epoch,
            "policyLoss": round(pol_loss_sum / denom, 4),
            "wdlLoss": round(wdl_loss_sum / denom, 4),
            "auxLoss": round(aux_loss_sum / denom, 4),
            "beliefLoss": round(bel_loss_sum / denom, 4),
            "rnadKl": round(rnad_loss_sum / denom, 4),
            **val_m,
        }
        if val_m["valComposite"] <= best_val_comp:
            best_val_comp = val_m["valComposite"]
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            best_epoch_metrics = ep_entry

        history.append(ep_entry)

    if best_state is not None:
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

    if zero_shot_mask.any():
        with torch.no_grad():
            model.ast_enc.id_residual.data[zero_shot_mask] = 0.0
            model.bel_obs.weight.data[:, zero_shot_mask] = 0.0
            model.bel_deck.weight.data[zero_shot_mask] = 0.0
            c_emb = model.clan_emb.weight[1:8]
            b_obs0 = model.bel_obs.bias.unsqueeze(0).expand(7, -1)
            b_h0 = F.silu(model.bel_hid(torch.cat([c_emb, b_obs0], dim=-1)))
            seen_non_tok = (bel_card_mask > 0.5)
            if seen_non_tok.any():
                logits0 = model.bel_deck(b_h0)[:, seen_non_tok]
                calib_bias = float(logits0.median().clamp(-3.2, -1.6).item())
            else:
                calib_bias = -2.30
            model.bel_deck.bias.data[zero_shot_mask] = calib_bias
            model.bel_deck.bias.data[non_token_mask < 0.5] = -8.0

    belief_metrics = evaluate_belief_recall(model, val_data, device, non_token_mask)
    out_dir = os.path.dirname(os.path.abspath(args.out_ckpt))
    os.makedirs(out_dir, exist_ok=True)
    torch.save(model.state_dict(), args.out_ckpt)
    base_vocab_meta = {
        "poolId": ast_bank.get("poolId", "standard-subset"),
        "tokenVocab": ast_bank.get("tokenVocab", {}),
        "baseCardIds": [int(c["cardId"]) for c in ast_bank.get("cards", [])],
    }
    stem = os.path.splitext(os.path.basename(args.out_ckpt))[0]
    with open(os.path.join(out_dir, f"{stem}_base_vocab.json"), "w", encoding="utf-8") as vf:
        json.dump(base_vocab_meta, vf, ensure_ascii=False, indent=2)
    if args.out_rnet:
        model.export_rnet(args.out_rnet, zero_shot_mask=zero_shot_mask if zero_shot_mask.any() else None)

    summary = {
        "device": str(device),
        "gpuName": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "modelParams": int(sum(p.numel() for p in model.parameters())),
        "totalSamples": int(total_samples),
        "trainSamples": int(len(train_data)),
        "valSamples": int(len(val_data)),
        "epochs": args.epochs,
        "elapsedSec": round(time.time() - t0, 2),
        "finalMetrics": best_epoch_metrics if best_epoch_metrics is not None else (history[-1] if history else {}),
        "beliefRecall": belief_metrics,
    }
    if args.out_metrics:
        with open(args.out_metrics, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
    print("TRAIN_DONE " + json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--traj-files", nargs="+", required=True)
    p.add_argument("--init-ckpt", default=None)
    p.add_argument("--rnad-anchor", default=None)
    p.add_argument("--rnad-kl", type=float, default=0.05)
    p.add_argument("--zero-shot-indices", nargs="*", type=int, default=None)
    p.add_argument("--out-ckpt", required=True)
    p.add_argument("--out-rnet", required=True)
    p.add_argument("--out-metrics", default=None)
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=1.5e-3)
    p.add_argument("--deck-dropout", type=float, default=0.12)
    p.add_argument("--wdl-deck-dropout", type=float, default=0.35)
    p.add_argument("--seed", type=int, default=20260417)
    train_pipeline(p.parse_args())
````

## `tools/reshadow_omega/surrogate_cmamae.py`

````python
import argparse
import json
import math
import time
from typing import Dict, List, Tuple

import numpy as np
import scipy.stats as stats
import torch
import torch.nn as nn
import torch.nn.functional as F


class DeckSetEncoder(nn.Module):
    """
    Set-Transformer 构筑编码器 (Lee et al., ICML 2019)：
    将任意 40 张合法构筑的多重集 {(card_feat, count/3)} 映射为置换不变的构筑表征（支持最多 40 种单卡无截断）。
    """
    def __init__(self, card_feat_dim: int, d_model: int = 128):
        super().__init__()
        self.in_proj = nn.Linear(card_feat_dim + 2, d_model)
        enc_layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=4, dim_feedforward=d_model * 2,
            dropout=0.05, activation="gelu", batch_first=True, norm_first=True
        )
        self.sab = nn.TransformerEncoder(enc_layer, num_layers=2, enable_nested_tensor=False)
        self.pma_seed = nn.Parameter(torch.randn(1, 2, d_model) * 0.02)
        self.pma_attn = nn.MultiheadAttention(d_model, num_heads=4, batch_first=True)
        self.summary_proj = nn.Linear(10, d_model)
        self.out_proj = nn.Linear(d_model * 2, d_model)
        self.out_norm = nn.LayerNorm(d_model)

    def forward(self, card_feats: torch.Tensor, deck_counts: torch.Tensor) -> torch.Tensor:
        bsz, num_c = deck_counts.shape
        k = min(40, num_c)
        top_cnt, top_idx = torch.topk(deck_counts, k=k, dim=-1)  # [B, K]
        pad_mask = top_cnt <= 1e-5
        pad_mask[:, 0] = False

        picked_feats = card_feats[top_idx]  # [B, K, F]
        cnt_norm = (top_cnt / 3.0).unsqueeze(-1)
        is_full_playset = (top_cnt >= 2.9).float().unsqueeze(-1)
        tok_in = torch.cat([picked_feats, cnt_norm, is_full_playset], dim=-1)

        h = self.sab(self.in_proj(tok_in), src_key_padding_mask=pad_mask)
        seed = self.pma_seed.expand(bsz, -1, -1)
        pooled, _ = self.pma_attn(seed, h, h, key_padding_mask=pad_mask)
        pooled_flat = pooled.reshape(bsz, -1)

        # 注入整副构筑曲线统计矩（职业、随从/法术/护符比、费用/攻血均值、节奏/爆发均值及AST复杂度）提升泛化排序精度
        weights = deck_counts / deck_counts.sum(dim=-1, keepdim=True).clamp(min=1.0)
        mean_feat = torch.matmul(weights, card_feats[:, :10])
        return self.out_norm(self.out_proj(pooled_flat) + self.summary_proj(mean_feat))


class AntisymmetricMatchupSurrogate(nn.Module):
    """
    严格反对称构筑胜率与二维行为代理网络 (Zhang et al. GECCO 2022)：
      w_hat(A, B) = sigmoid(g(z_A, z_B) - g(z_B, z_A))
    恒满足 w_hat(A, A) == 0.5 且 w_hat(A, B) + w_hat(B, A) == 1.0！
    """
    def __init__(self, card_feat_dim: int, d_model: int = 128):
        super().__init__()
        self.encoder = DeckSetEncoder(card_feat_dim, d_model=d_model)
        self.adv_mlp = nn.Sequential(
            nn.Linear(d_model * 4, d_model),
            nn.SiLU(),
            nn.Linear(d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 1),
        )
        self.beh_head = nn.Sequential(
            nn.Linear(d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 2),
            nn.Sigmoid(),
        )

    def encode_decks(self, card_feats: torch.Tensor, deck_counts: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        z = self.encoder(card_feats, deck_counts)
        beh = self.beh_head(z)
        return z, beh

    def score_latent_pairs(self, z_a: torch.Tensor, z_b: torch.Tensor) -> torch.Tensor:
        in_ab = torch.cat([z_a, z_b, z_a * z_b, z_a - z_b], dim=-1)
        in_ba = torch.cat([z_b, z_a, z_b * z_a, z_b - z_a], dim=-1)
        logit = self.adv_mlp(in_ab) - self.adv_mlp(in_ba)
        return torch.sigmoid(logit).squeeze(-1)

    def forward(self, card_feats: torch.Tensor, deck_a: torch.Tensor, deck_b: torch.Tensor):
        z_a, beh_a = self.encode_decks(card_feats, deck_a)
        z_b, _ = self.encode_decks(card_feats, deck_b)
        win_ab = self.score_latent_pairs(z_a, z_b)
        return win_ab, beh_a


def build_static_card_features(ast_bank: dict, device: torch.device) -> torch.Tensor:
    cards = ast_bank["cards"]
    vocab_size = max(ast_bank["tokenVocab"].values()) + 2
    feat_dim = 10 + min(vocab_size, 64)
    mat = np.zeros((len(cards), feat_dim), dtype=np.float32)

    for i, c in enumerate(cards):
        mat[i, 0] = c["clanIdx"] / 7.0
        mat[i, 1] = 1.0 if c["kindIdx"] == 0 else 0.0
        mat[i, 2] = 1.0 if c["kindIdx"] == 1 else 0.0
        mat[i, 3] = 1.0 if c["kindIdx"] == 2 else 0.0
        mat[i, 4] = c["baseCost"] / 10.0
        mat[i, 5] = c["baseAtk"] / 10.0
        mat[i, 6] = c["baseLife"] / 10.0
        mat[i, 7] = c.get("paceRole", 0.5)
        mat[i, 8] = c.get("burstRole", 0.0)
        mat[i, 9] = min(len(c["tokens"]), 40) / 40.0
        for tk in c["tokens"]:
            bucket = 10 + (tk["typeId"] % (feat_dim - 10))
            mat[i, bucket] += 0.25
    return torch.from_numpy(np.clip(mat, -3.0, 5.0)).to(device)


def project_batch_vectors_to_legal_decks(
    u_pop: np.ndarray,
    copy_limits: np.ndarray,
    min_copies: np.ndarray = None,
    deck_size: int = 40,
) -> np.ndarray:
    pop_size, e_len = u_pop.shape
    order = np.argsort(-u_pop, axis=1)
    local_counts = np.zeros((pop_size, e_len), dtype=np.float32)
    if min_copies is not None:
        base_min = np.clip(min_copies, 0, copy_limits).astype(np.float32)
        local_counts[:] = base_min[None, :]

    for p in range(pop_size):
        rem = deck_size - int(local_counts[p].sum())
        for pos in range(e_len):
            if rem <= 0:
                break
            c_local = order[p, pos]
            avail = int(copy_limits[c_local] - local_counts[p, c_local])
            if avail <= 0:
                continue
            # 正向偏好卡允许完整满编 (支持标准 13x3 + 1 构筑)；低权重补位卡适度探索 2 张双编分摊
            desired = avail if u_pop[p, c_local] >= -0.05 or pos < 13 else min(avail, 2)
            take = min(desired, rem)
            local_counts[p, c_local] += take
            rem -= take
        if rem > 0:
            for pos in range(e_len):
                if rem <= 0:
                    break
                c_local = order[p, pos]
                avail = int(copy_limits[c_local] - local_counts[p, c_local])
                if avail > 0:
                    take = min(avail, rem)
                    local_counts[p, c_local] += take
                    rem -= take
    return local_counts


def run_surrogate_cmamae(args):
    t0 = time.time()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)
    with open(args.request_json, "r", encoding="utf-8") as f:
        req = json.load(f)

    cards = ast_bank["cards"]
    num_cards = len(cards)
    card_feats = build_static_card_features(ast_bank, device)
    feat_dim = card_feats.shape[1]

    records = req["matchupRecords"]
    # 仅按无序对分组做训练/留出划分（严禁让 (A,B) 在训练集而镜像 (B,A) 在验证集造成反对称泄漏！）
    pair_groups: Dict[Tuple, List[int]] = {}
    for i, r in enumerate(records):
        ka = tuple((int(x[0]), int(x[1])) for x in r["deckA"])
        kb = tuple((int(x[0]), int(x[1])) for x in r["deckB"])
        canon = (ka, kb) if ka <= kb else (kb, ka)
        pair_groups.setdefault(canon, []).append(i)

    n_rec = len(records)
    deck_a_np = np.zeros((n_rec, num_cards), dtype=np.float32)
    deck_b_np = np.zeros((n_rec, num_cards), dtype=np.float32)
    scores_np = np.zeros(n_rec, dtype=np.float32)
    pairs_np = np.zeros(n_rec, dtype=np.int32)
    weights_np = np.zeros(n_rec, dtype=np.float32)
    beh_a_np = np.zeros((n_rec, 2), dtype=np.float32)

    for i, r in enumerate(records):
        for cid_idx, cnt in r["deckA"]:
            deck_a_np[i, cid_idx] = cnt
        for cid_idx, cnt in r["deckB"]:
            deck_b_np[i, cid_idx] = cnt
        scores_np[i] = r["scoreAB"]
        pairs_np[i] = int(r["pairs"])
        weights_np[i] = float(max(1, r["pairs"]))
        beh_a_np[i, 0] = r["paceA"]
        beh_a_np[i, 1] = r["burstA"]

    # 分层无偏训练/验证划分：不再人为剔除 0.5 势均力敌对局，且按采样对数分层留出 ~15%，防止高样本对局被验证集抽空
    all_keys = list(pair_groups.keys())
    high_pair_keys = [k for k in all_keys if pairs_np[pair_groups[k][0]] >= 3]
    low_pair_keys = [k for k in all_keys if pairs_np[pair_groups[k][0]] < 3]
    np.random.shuffle(high_pair_keys)
    np.random.shuffle(low_pair_keys)
    val_high_cnt = max(min(20, len(high_pair_keys) // 6), 2) if len(high_pair_keys) >= 10 else 0
    val_low_cnt = max(min(12, len(low_pair_keys) // 7), 2) if (len(all_keys) >= 12 and val_high_cnt < 8) else 0
    val_key_set = set(high_pair_keys[:val_high_cnt] + low_pair_keys[:val_low_cnt])

    val_idx = np.array([idx for k in val_key_set for idx in pair_groups[k]], dtype=np.int64)
    trn_idx = np.array([idx for k in all_keys if k not in val_key_set for idx in pair_groups[k]], dtype=np.int64)
    if len(trn_idx) == 0:
        trn_idx = np.arange(n_rec, dtype=np.int64)

    ensemble_size = 5
    ensemble: List[AntisymmetricMatchupSurrogate] = []

    deck_a_t = torch.from_numpy(deck_a_np).to(device)
    deck_b_t = torch.from_numpy(deck_b_np).to(device)
    # 经验贝叶斯 Beta(0.5, 0.5) 平滑收缩：消除小对局数 (如 2 对全胜/全负) 导致的 BCE 对数无穷大过拟合，大样本时自动收敛回原胜率
    smoothed_scores_np = ((scores_np * pairs_np + 0.5) / (pairs_np + 1.0)).astype(np.float32)
    scores_t = torch.from_numpy(smoothed_scores_np).to(device)
    weights_t = (torch.from_numpy(weights_np).to(device) / max(1.0, float(weights_np.mean())))
    beh_a_t = torch.from_numpy(beh_a_np).to(device)

    for m_idx in range(ensemble_size):
        torch.manual_seed(args.seed + m_idx * 101)
        net = AntisymmetricMatchupSurrogate(feat_dim, d_model=128).to(device)
        opt = torch.optim.AdamW(net.parameters(), lr=2.2e-3, weight_decay=3e-4)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, args.epochs), eta_min=2e-4)

        boot_choices = np.random.choice(trn_idx, size=len(trn_idx), replace=True)
        for _ in range(args.epochs):
            net.train()
            shuf = np.random.permutation(boot_choices)
            for st in range(0, len(shuf), 64):
                b_ids = shuf[st:st + 64]
                da, db = deck_a_t[b_ids], deck_b_t[b_ids]
                sc, wt, ba = scores_t[b_ids], weights_t[b_ids], beh_a_t[b_ids]

                pred_w, pred_beh = net(card_feats, da, db)
                eps_p = pred_w.clamp(1e-5, 1.0 - 1e-5)
                bce = -(sc * torch.log(eps_p) + (1.0 - sc) * torch.log(1.0 - eps_p))
                loss_w = (bce * wt).mean()
                loss_b = F.mse_loss(pred_beh, ba)
                loss = loss_w + 0.20 * loss_b

                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 2.0)
                opt.step()
            sched.step()

        net.eval()
        ensemble.append(net)

    kendall_tau, spearman_rho, antisym_err = 0.0, 0.0, 0.0
    if len(val_idx) >= 4:
        with torch.no_grad():
            va, vb = deck_a_t[val_idx], deck_b_t[val_idx]
            preds_ab = torch.stack([m(card_feats, va, vb)[0] for m in ensemble], dim=0).mean(dim=0)
            preds_ba = torch.stack([m(card_feats, vb, va)[0] for m in ensemble], dim=0).mean(dim=0)
            antisym_err = float((preds_ab + preds_ba - 1.0).abs().max().item())
            p_np = preds_ab.cpu().numpy()
            t_np = scores_np[val_idx]
            if np.std(t_np) > 1e-5 and np.std(p_np) > 1e-5:
                kt = float(stats.kendalltau(p_np, t_np).statistic)
                sr = float(stats.spearmanr(p_np, t_np).statistic)
                kendall_tau = kt if math.isfinite(kt) else 0.0
                spearman_rho = sr if math.isfinite(sr) else 0.0

    elites = req["metaElites"]
    m_elites = len(elites)
    elite_decks_np = np.zeros((m_elites, num_cards), dtype=np.float32)
    pi_weights = np.zeros(m_elites, dtype=np.float32)
    for j, el in enumerate(elites):
        pi_weights[j] = el["metaShare"]
        for cid_idx, cnt in el["deck"]:
            elite_decks_np[j, cid_idx] = cnt
    pi_weights = pi_weights / max(1e-8, pi_weights.sum())
    elite_decks_t = torch.from_numpy(elite_decks_np).to(device)
    pi_t = torch.from_numpy(pi_weights).to(device)

    with torch.no_grad():
        elite_latents = [m.encode_decks(card_feats, elite_decks_t)[0] for m in ensemble]

    # CMA-MAE 连续潜空间 4x4 质量多样性演化
    proposed_by_clan = {}
    total_virtual_evals = 0

    for clan_cfg in req["clanConfigs"]:
        clan_name = clan_cfg["clan"]
        elig_idx = np.array(clan_cfg["eligibleCardIndices"], dtype=np.int64)
        copy_lim = np.array(clan_cfg["copyLimits"], dtype=np.float32)
        min_cop = (
            np.array(clan_cfg["minCopies"], dtype=np.float32)
            if clan_cfg.get("minCopies") is not None
            else np.zeros(len(elig_idx), dtype=np.float32)
        )
        deck_sz = int(clan_cfg.get("deckSize") or 40)
        e_dim = len(elig_idx)

        grid_t = np.full((4, 4), 0.35, dtype=np.float32)
        grid_best_score = np.full((4, 4), -1.0, dtype=np.float32)
        grid_best_deck: Dict[Tuple[int, int], Tuple[float, float, float, List[List[int]]]] = {}
        alpha_mae = 0.25

        mean_u = np.zeros(e_dim, dtype=np.float32)
        if clan_cfg.get("seedLocalCounts"):
            seed_arr = np.array(clan_cfg["seedLocalCounts"], dtype=np.float32)
            mean_u = (seed_arr / 3.0) * 1.2
        niche_means = []
        if clan_cfg.get("nicheSeedLocalCounts"):
            for ns in clan_cfg["nicheSeedLocalCounts"]:
                if ns and len(ns) == e_dim:
                    niche_means.append((np.array(ns, dtype=np.float32) / 3.0) * 1.2)
        # Separable CMA-MAE (Fontaine & Nikolaidis, GECCO 2023; Ros & Hansen, PPSN 2008)：
        # 完整维护各向同性步长演化路径 p_sigma (CSA) 与各向异性演化路径 p_c + Rank-1 / Rank-mu 对角协方差更新，
        # 并将多中心生态位锚点探索样本与主 CMA 分布采样解耦，杜绝跨生态位中心差污染协方差估计。
        cov_diag = np.ones(e_dim, dtype=np.float32)
        p_sigma = np.zeros(e_dim, dtype=np.float32)
        p_c = np.zeros(e_dim, dtype=np.float32)
        sigma = 0.85

        pop_size = args.cma_pop
        iters = args.cma_iters
        anchor_quota = max(4, pop_size // 4) if niche_means else 0
        cma_pop_n = max(8, pop_size - anchor_quota)
        mu = max(4, cma_pop_n // 2)

        raw_w = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1, dtype=np.float64))
        w_cma = (raw_w / raw_w.sum()).astype(np.float32)
        mu_eff = float(1.0 / np.sum(w_cma.astype(np.float64) ** 2))
        d_flt = float(max(2, e_dim))
        c_sigma = (mu_eff + 2.0) / (d_flt + mu_eff + 3.0)
        d_sigma = 1.0 + 2.0 * max(0.0, math.sqrt((mu_eff - 1.0) / (d_flt + 1.0)) - 1.0) + c_sigma
        chi_d = math.sqrt(d_flt) * (1.0 - 1.0 / (4.0 * d_flt) + 1.0 / (21.0 * d_flt * d_flt))
        c_c = 4.0 / (d_flt + 4.0)
        sep_factor = (d_flt + 2.0) / 3.0
        c_1 = min(0.5, sep_factor * 2.0 / ((d_flt + 1.3) ** 2 + mu_eff))
        c_mu = min(1.0 - c_1, sep_factor * 2.0 * (mu_eff - 2.0 + 1.0 / mu_eff) / ((d_flt + 2.0) ** 2 + mu_eff))

        for gen_step in range(1, iters + 1):
            sqrt_c = np.sqrt(cov_diag)
            z_cma = np.random.randn(cma_pop_n, e_dim).astype(np.float32)
            u_cma = mean_u[None, :] + sigma * (z_cma * sqrt_c[None, :])

            if anchor_quota > 0:
                u_anc = np.zeros((anchor_quota, e_dim), dtype=np.float32)
                for k_idx in range(anchor_quota):
                    nm = niche_means[k_idx % len(niche_means)]
                    u_anc[k_idx] = nm + np.random.randn(e_dim).astype(np.float32) * 0.90
                u_pop = np.concatenate([u_cma, u_anc], axis=0)
            else:
                u_pop = u_cma

            eval_n = u_pop.shape[0]
            local_cnts = project_batch_vectors_to_legal_decks(
                u_pop, copy_lim, min_copies=min_cop, deck_size=deck_sz
            )
            full_decks_np = np.zeros((eval_n, num_cards), dtype=np.float32)
            full_decks_np[:, elig_idx] = local_cnts
            total_virtual_evals += eval_n

            with torch.no_grad():
                cand_t = torch.from_numpy(full_decks_np).to(device)
                ens_meta_scores = []
                ens_behs = []
                for m_idx, net in enumerate(ensemble):
                    z_c, beh_c = net.encode_decks(card_feats, cand_t)
                    z_e = elite_latents[m_idx]
                    z_c_exp = z_c.unsqueeze(1).expand(-1, m_elites, -1).reshape(-1, z_c.shape[-1])
                    z_e_exp = z_e.unsqueeze(0).expand(eval_n, -1, -1).reshape(-1, z_e.shape[-1])
                    w_pm = net.score_latent_pairs(z_c_exp, z_e_exp).view(eval_n, m_elites)
                    meta_w = torch.matmul(w_pm, pi_t)
                    ens_meta_scores.append(meta_w)
                    ens_behs.append(beh_c)

                stacked_w = torch.stack(ens_meta_scores, dim=0)
                mu_w = stacked_w.mean(dim=0).cpu().numpy()
                std_w = stacked_w.std(dim=0).cpu().numpy()
                beh_mean = torch.stack(ens_behs, dim=0).mean(dim=0).cpu().numpy()

            ucb_w = mu_w + args.ucb_beta * std_w
            pre_grid_t = grid_t.copy()
            raw_diffs = np.zeros(eval_n, dtype=np.float32)
            improvements = np.zeros(eval_n, dtype=np.float32)

            # 严格对齐 Fontaine & Nikolaidis (GECCO 2023, Algorithm 1)：同批次候选统一相对批前阈值 pre_grid_t 计算改进量以消除下标顺序偏置，
            # 未突破阈值的个体保留有符号差值 f_val - t_e 排序，杜绝 imp==0 时退化回单峰全局 UCB 排序！
            for p in range(eval_n):
                bx = min(3, max(0, int(beh_mean[p, 0] * 4.0)))
                by = min(3, max(0, int(beh_mean[p, 1] * 4.0)))
                f_val = float(ucb_w[p])
                diff = f_val - float(pre_grid_t[bx, by])
                raw_diffs[p] = diff
                improvements[p] = max(0.0, diff)
                if f_val > grid_t[bx, by]:
                    grid_t[bx, by] = (1.0 - alpha_mae) * grid_t[bx, by] + alpha_mae * f_val
                if f_val > grid_best_score[bx, by]:
                    grid_best_score[bx, by] = f_val
                    nz = np.where(local_cnts[p] > 0)[0]
                    deck_pairs = [[int(elig_idx[k]), int(local_cnts[p, k])] for k in nz]
                    grid_best_deck[(bx, by)] = (f_val, float(mu_w[p]), float(std_w[p]), deck_pairs)

            cma_imp = improvements[:cma_pop_n]
            cma_diff = raw_diffs[:cma_pop_n]
            cma_rank_score = np.where(cma_imp > 0.0, 10.0 + cma_imp, cma_diff)
            rank_idx = np.argsort(-cma_rank_score)[:mu]

            old_mean = mean_u.copy()
            mean_u = (u_cma[rank_idx] * w_cma[:, None]).sum(axis=0)
            z_mean = (z_cma[rank_idx] * w_cma[:, None]).sum(axis=0)
            y_w = (mean_u - old_mean) / max(1e-5, sigma)

            p_sigma = (1.0 - c_sigma) * p_sigma + math.sqrt(c_sigma * (2.0 - c_sigma) * mu_eff) * z_mean
            norm_ps = float(np.linalg.norm(p_sigma))
            h_sigma = 1.0 if (norm_ps / math.sqrt(max(1e-8, 1.0 - (1.0 - c_sigma) ** (2 * gen_step)))) < (1.4 + 2.0 / (d_flt + 1.0)) * chi_d else 0.0
            p_c = (1.0 - c_c) * p_c + h_sigma * math.sqrt(c_c * (2.0 - c_c) * mu_eff) * y_w

            rank_one = p_c ** 2
            step_sq = ((u_cma[rank_idx] - old_mean[None, :]) / max(1e-5, sigma)) ** 2
            rank_mu = (step_sq * w_cma[:, None]).sum(axis=0)
            delta_h = (1.0 - h_sigma) * c_c * (2.0 - c_c)
            cov_diag = np.clip((1.0 - c_1 - c_mu + c_1 * delta_h) * cov_diag + c_1 * rank_one + c_mu * rank_mu, 0.12, 3.8)
            sigma = float(np.clip(sigma * math.exp((c_sigma / d_sigma) * (norm_ps / chi_d - 1.0)), 0.25, 1.80))

        all_cells = sorted(grid_best_deck.items(), key=lambda kv: -kv[1][0])
        selected = []
        selected_vecs = []
        niche_targets = [(0.56, 0.72), (1.60, 1.40), (2.72, 1.68), (3.04, 3.60)]

        def try_add_cell(bx: int, by: int, entry, min_l1: float = 6.0) -> bool:
            ucb_v, mu_v, std_v, dpairs = entry
            vec = np.zeros(num_cards, dtype=np.float32)
            for c_i, c_n in dpairs:
                vec[c_i] = c_n
            if any(np.abs(vec - sv).sum() < min_l1 for sv in selected_vecs):
                return False
            selected_vecs.append(vec)
            selected.append({
                "cell": [int(bx), int(by)],
                "ucbScore": round(ucb_v, 4),
                "predWinRate": round(mu_v, 4),
                "predStd": round(std_v, 4),
                "deck": dpairs,
            })
            return True

        # 先为四个典型生态位象限各挑出局部最优代表，再按全局 UCB 补齐剩余名额
        used_coords = set()
        for tx, ty in niche_targets:
            if len(selected) >= args.challengers_per_clan:
                break
            best_near = None
            best_obj = -1e9
            for (bx, by), entry in all_cells:
                if (bx, by) in used_coords:
                    continue
                dist = abs(bx + 0.5 - tx) + abs(by + 0.5 - ty)
                if dist <= 2.2:
                    obj = entry[0] - 0.04 * dist
                    if obj > best_obj:
                        best_obj = obj
                        best_near = ((bx, by), entry)
            if best_near is not None and try_add_cell(best_near[0][0], best_near[0][1], best_near[1]):
                used_coords.add(best_near[0])

        for (bx, by), entry in all_cells:
            if len(selected) >= args.challengers_per_clan:
                break
            if (bx, by) in used_coords:
                continue
            if try_add_cell(bx, by, entry):
                used_coords.add((bx, by))
        proposed_by_clan[clan_name] = selected

    out_payload = {
        "device": str(device),
        "gpuName": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "recordsUsed": n_rec,
        "valPairsCount": int(len(val_idx)),
        "virtualDecksEvaluated": total_virtual_evals,
        "kendallTau": round(kendall_tau, 4),
        "spearmanRho": round(spearman_rho, 4),
        "antisymmetryMaxError": round(antisym_err, 8),
        "elapsedSec": round(time.time() - t0, 2),
        "proposedByClan": proposed_by_clan,
    }
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, ensure_ascii=False, allow_nan=False, indent=2)
    print("SURROGATE_CMAMAE_DONE " + json.dumps({
        "virtualEvals": total_virtual_evals,
        "valPairs": out_payload["valPairsCount"],
        "kendallTau": out_payload["kendallTau"],
        "spearmanRho": out_payload["spearmanRho"],
        "antisymErr": out_payload["antisymmetryMaxError"],
        "elapsedSec": out_payload["elapsedSec"],
    }, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ast-bank", required=True)
    ap.add_argument("--request-json", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--epochs", type=int, default=36)
    ap.add_argument("--cma-pop", type=int, default=224)
    ap.add_argument("--cma-iters", type=int, default=28)
    ap.add_argument("--ucb-beta", type=float, default=0.85)
    ap.add_argument("--challengers-per-clan", type=int, default=4)
    ap.add_argument("--seed", type=int, default=20260501)
    run_surrogate_cmamae(ap.parse_args())
````

## `tools/reshadow_omega/colab_ctl.py`

````python
import json, os, sys, time, urllib.request
sys.stdout.reconfigure(encoding='utf-8')
PROXY = os.environ.get('HTTPS_PROXY') or os.environ.get('HTTP_PROXY') or 'http://127.0.0.1:7897'
URL = os.environ.get('BRIDGE_URL', '').strip().rstrip('/')
TOKEN = os.environ.get('BRIDGE_TOKEN', '').strip()
DOC_PATH = 'E:/text/reshadow/docs/209-AI对弈与生态演化系统重构方案.md'
CLOUD_MARKER = '\n\n### 8.4 Google Colab 云端 GPU 重训与生态演化实时日志\n'
FENCE = chr(96) * 3

opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': PROXY, 'https': PROXY})) if PROXY else urllib.request.build_opener()
HEADERS = {'Authorization': f'Bearer {TOKEN}', 'User-Agent': 'ReshadowOmegaCtl/2.0'}

def _require_bridge_env():
    if not URL or not TOKEN:
        raise RuntimeError('未配置云端桥接环境变量：请先设置 BRIDGE_URL 与 BRIDGE_TOKEN，严禁在源码中硬编码凭据。')

def req_json(path, method='GET', body=None, content_type='application/json'):
    _require_bridge_env()
    data = json.dumps(body).encode('utf-8') if isinstance(body, (dict, list)) else body
    hdrs = dict(HEADERS)
    if data is not None: hdrs['Content-Type'] = content_type
    last_err = None
    for attempt in range(4):
        try:
            r = urllib.request.Request(URL + path, data=data, headers=hdrs, method=method)
            with opener.open(r, timeout=20) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except Exception as ex:
            last_err = ex
            time.sleep(2.0 * (attempt + 1))
    raise last_err

def upload_file(local_path, remote_path):
    _require_bridge_env()
    from urllib.parse import quote
    raw = open(local_path, 'rb').read()
    hdrs = dict(HEADERS); hdrs['Content-Type'] = 'application/octet-stream'
    r = urllib.request.Request(f'{URL}/upload?path={quote(remote_path)}', data=raw, headers=hdrs, method='POST')
    with opener.open(r, timeout=120) as resp:
        return json.loads(resp.read().decode('utf-8'))

def download_file(remote_path, local_path):
    _require_bridge_env()
    from urllib.parse import quote
    data = None
    for attempt in range(8):
        try:
            r = urllib.request.Request(f'{URL}/download?path={quote(remote_path)}', headers=HEADERS, method='GET')
            with opener.open(r, timeout=120) as resp:
                data = resp.read()
                break
        except Exception:
            if attempt == 7: raise
            time.sleep(3)
    os.makedirs(os.path.dirname(os.path.abspath(local_path)), exist_ok=True)
    open(local_path, 'wb').write(data)
    return len(data)

def sync_doc(tail_text):
    if not os.path.exists(DOC_PATH): return
    try:
        raw = open(DOC_PATH, 'r', encoding='utf-8').read()
        base = raw.split(CLOUD_MARKER)[0].rstrip()
        lines = [ln for ln in tail_text.splitlines() if ln.strip() and 'warning CS' not in ln][-30:]
        block = CLOUD_MARKER + '\n' + FENCE + 'text\n' + '\n'.join(lines) + '\n' + FENCE + '\n'
        open(DOC_PATH, 'w', encoding='utf-8').write(base + block)
    except Exception: pass

def wait_job(jid, timeout_sec=480):
    t0 = time.time(); last_tail = ''
    while time.time() - t0 < timeout_sec:
        res = req_json(f'/poll/{jid}')
        tail = res.get('tail', '')
        if tail != last_tail:
            last_tail = tail; sync_doc(tail)
        if res.get('done'):
            sync_doc(tail)
            print(json.dumps({'done': True, 'code': res.get('code'), 'tail': tail[-4000:]}, ensure_ascii=False))
            return
        time.sleep(4)
    print(json.dumps({'done': False, 'code': None, 'tail': last_tail[-4000:]}, ensure_ascii=False))

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'info': print(json.dumps(req_json('/info'), ensure_ascii=False))
    elif cmd == 'upload': print(json.dumps(upload_file(sys.argv[2], sys.argv[3]), ensure_ascii=False))
    elif cmd == 'exec':
        cwd = sys.argv[4] if len(sys.argv) > 4 else '/content'
        print(json.dumps(req_json('/exec', method='POST', body={'id': sys.argv[2], 'cmd': sys.argv[3], 'cwd': cwd}), ensure_ascii=False))
    elif cmd == 'poll': print(json.dumps(req_json(f'/poll/{sys.argv[2]}'), ensure_ascii=False))
    elif cmd == 'wait': wait_job(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 480)
    elif cmd == 'download':
        n = download_file(sys.argv[2], sys.argv[3])
        print(json.dumps({'ok': True, 'bytes': n, 'local': sys.argv[3]}, ensure_ascii=False))
````

## `tools/reshadow_omega/colab_pro_scale.sh`

````bash
#!/usr/bin/env bash
# Reshadow-Omega Colab GPU (L4 / A100 + High-vCPU) 一键真实训练、全门禁核验与 28 流派生态演化脚本
set -euo pipefail

unset LD_PRELOAD || true
export DOTNET_gcServer=0
export DOTNET_GCHeapHardLimit=0x300000000
export DOTNET_EnableWriteXorExecute=0
export DOTNET_CLI_TELEMETRY_OPTOUT=1

echo '[1/5] 检查并安装 .NET 10 SDK (Linux x64)...'
if [ -x /root/.dotnet10/dotnet ]; then
  export DOTNET_ROOT="/root/.dotnet10"
  export PATH="/root/.dotnet10:$PATH"
elif ! command -v dotnet >/dev/null 2>&1 || ! dotnet --list-sdks | grep -q '^10\.'; then
  wget -q https://dot.net/v1/dotnet-install.sh -O /tmp/dotnet-install.sh
  chmod +x /tmp/dotnet-install.sh
  /tmp/dotnet-install.sh --channel 10.0 --install-dir /root/.dotnet10
  export DOTNET_ROOT="/root/.dotnet10"
  export PATH="/root/.dotnet10:$PATH"
fi

dotnet --version
python3 -c 'import torch; print("PyTorch:", torch.__version__, "CUDA:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")'

echo '[2/5] 编译 Reshadow-Omega C# 仿真与推理内核 (Release)...'
dotnet build game/tools/decksearch/DeckSearch.csproj -c Release -o game/.omega-colab --nologo

echo '[3/5] 运行 Stage 1~3 自检（含 50 局克隆零串扰、12 题残局、PyTorch<->C# SIMD <1e-4 对齐与 GPU 批吞吐）...'
./game/.omega-colab/DeckSearch --self-test
./game/.omega-colab/DeckSearch --stage3-test

echo '[4/5] 运行 Stage 4~5 全阶段神经符号课程学习与零作弊硬门禁考核...'
./game/.omega-colab/DeckSearch --train-omega

echo '[5/5] 运行《传说揭幕》(sv2-basic + sv2-01) 7 职业 × 4 生态位 (M=28) 6 代 72/28 元博弈演化...'
./game/.omega-colab/DeckSearch --run-sv2-01-meta 6
echo '全部完成！产物位于 game/tools/decksearch/models/ 与 game/tools/decksearch/sv2-01-ecology.result.json'
````

