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
# 28 = 原契约（槽 0..27，其中 24..27 是暗牌槽位专用，feats[0,24] 兼作阶段标志）
# 30 = 第十轮新增：[28] 信仰/纹章面板当前值，[29] 信仰/纹章区分位（1=信仰，0=纹章）
#      必须追加在 28 之后 —— 24..27 的既有语义不能挪，否则暗牌槽位与阶段判定会静默错位。
FEAT_DIM = 30
# 4 维暗牌槽位特征在 FEAT_DIM 中的起始下标（bel_slot_feat 的输入切片）
SLOT_FEAT_START = 24
MAX_ACTIONS = 64
ACT_FEAT_DIM = 8

DEFAULT_D_MODEL = 192
DEFAULT_N_HEADS = 6
DEFAULT_N_LAYERS = 4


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
        mode = ast_bank.get("semanticMode", "legacy")
        self.only_identity = mode == "id"
        self.text = mode == "text"
        self.ordered = OrderedRuleEncoder(cards, d_model, "ruleDescription" if self.text else "orderedRules") \
            if mode in ("text", "ordered") else None
        if self.only_identity or self.text:
            self.register_buffer("semantic_mode_id", torch.tensor(1 if self.only_identity else 2))

    def compute_card_tables(
        self,
        training_mode: bool = False,
        zero_shot_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        semantic = self.meta_proj(self.card_meta)
        if not (self.only_identity or self.text):
            h = self.tok_emb(self.tok_ids) + self.depth_emb(self.depths) + self.val_proj(self.num_vals)
            h = self.ast_transformer(h, src_key_padding_mask=self.ast_pad)
            valid = (~self.ast_pad).float().unsqueeze(-1)
            semantic = semantic + (h * valid).sum(dim=1) / valid.sum(dim=1).clamp(min=1.0)
        if self.ordered is not None:
            semantic = semantic + self.ordered()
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

        # 每张卡的静态元数据（职业 + 是否衍生），用于 OpponentBeliefNet 的合法构筑卡掩码。
        # persistent=False：不作为 state_dict 键落盘（每次构造都由 ast_bank 重新推导），
        # 这样旧 checkpoint 的键名不受影响，无需迁移。
        card_is_token = torch.zeros(num_cards, dtype=torch.bool)
        card_clan_idx = torch.zeros(num_cards, dtype=torch.long)
        for _i, _c in enumerate(ast_bank.get("cards", [])):
            card_is_token[_i] = bool(_c.get("isToken", False))
            card_clan_idx[_i] = int(_c.get("clanIdx", 0))
        self.register_buffer("card_is_token", card_is_token, persistent=False)
        self.register_buffer("card_clan_idx", card_clan_idx, persistent=False)

        # OpponentBeliefNet B_phi
        self.bel_obs = nn.Linear(num_cards, d_model)
        self.bel_hid = nn.Linear(2 * d_model, d_model)
        self.bel_deck = nn.Linear(d_model, num_cards)
        # 输入维度按 SLOT_FEAT_START 之后实际存在的槽位特征数推导，
        # 不再写死 4：扩维后若仍是 [24:28] 会把新增的信仰/纹章特征喂进暗牌槽位头。
        self.slot_feat_dim = FEAT_DIM - SLOT_FEAT_START
        self.bel_slot_feat = nn.Linear(self.slot_feat_dim, d_model)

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
        self.transition_head = nn.Sequential(nn.Linear(d_model, d_model // 2), nn.SiLU(), nn.Linear(d_model // 2, 4))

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
        deck_posterior = (torch.sigmoid(deck_post_logits) * max_rem) * constructible_mask.to(deck_post_logits.dtype)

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
            slot_f4 = entity_feats[:, :, SLOT_FEAT_START:FEAT_DIM]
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
        if transition_action is not None:
            aux_preds = self.transition_head(joint[torch.arange(bsz, device=x.device), transition_action])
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
            # RNETv211：头部额外携带三个特征维度契约 + 每张卡的职业/衍生标记。
            # 旧 v210 只有 (num_cards, d_model, n_heads, n_layers)，一旦 FEAT_DIM 变更
            # 而磁盘残留同卡数的旧文件，C# 侧就会从 _featProjW 开始整体字节错位，
            # 以垃圾浮点数静默运行。写死维度契约后这类错配会在加载时立刻报错。
            f.write(b"RNETv211")
            f.write(struct.pack(
                "<iiiiiii",
                self.num_cards, self.d_model, self.n_heads, self.n_layers,
                FEAT_DIM, ACT_FEAT_DIM, self.slot_feat_dim,
            ))
            # 每卡 1 字节：bit0..3 = clanIdx(0..7)，bit7 = isToken
            # 直接从已注册的 buffer 推导，保证与 forward 里用于掩码的同一份事实，
            # 不会出现「训练掩码用一套职业、导出写另一套」的错位。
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


def serve_cuda_daemon(ast_bank_path: str, ckpt_path: Optional[str], export_rnet_path: Optional[str], port: int, fp16: bool = False):
    # 守护进程的全部意义是 GPU 批推理。若当前解释器没有 CUDA，静默退回 CPU
    # 会让调用方以为在跑 GPU，实际慢一个数量级且毫无告警 —— 直接拒绝启动更诚实。
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA 不可用：拒绝以 CPU 模式冒充 CUDA 推理守护进程。"
            "请检查 OMEGA_PYTHON 指向的解释器是否安装了 CUDA 版 torch，或设置 OMEGA_USE_CUDA=0 显式使用纯 C# SIMD。"
        )
    _start_parent_watchdog()
    device = torch.device("cuda")
    with open(ast_bank_path, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    use_checkpoint_semantics(ast_bank, ckpt_path)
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
        use_checkpoint_semantics(bank, args.ckpt)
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
