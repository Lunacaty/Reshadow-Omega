"""
Reshadow-Omega V2 优化与训练工艺模块：
  1. Muon（Newton-Schulz 正交化动量优化器，专用于 2D Transformer/MLP 权重矩阵）
  2. HybridMuonAdamW（自动将 2D 隐藏层权重分配给 Muon，其余嵌入/Norm/偏置/输出头分配给 AdamW）
  3. ModelEma（0.995~0.999 指数滑动平均权重维护与导出）
  4. learnability_weights（AlphaDefect [p(1-p)]^3 焦灼局可学习度加权）
"""

from __future__ import annotations

import copy
from typing import Iterable, List, Optional, Tuple

import torch
import torch.nn as nn


from omega_core import cuda_amp_dtype


_AMP_DTYPE_CACHE = {}


def _cached_amp_dtype(device: torch.device) -> torch.dtype:
    idx = device.index if device.index is not None else 0
    dt = _AMP_DTYPE_CACHE.get(idx)
    if dt is None:
        dt = cuda_amp_dtype(device)
        _AMP_DTYPE_CACHE[idx] = dt
    return dt


@torch.no_grad()
def zeropower_via_newtonschulz5(g: torch.Tensor, steps: int = 5, return_gnorm: bool = False):
    """5 步 Newton-Schulz 迭代近似矩阵正交化（Muon 核心算子）。"""
    assert g.ndim in (2, 3)
    a, b, c = 3.4445, -4.7750, 2.0315
    # 232.md 维度4 P0 修复：极小梯度（如零初始化层的第一步）禁止除以近零范数放大至单位谱范数
    # 249.md 3.2 修复：先在 FP32 下完成归一化；对 <=512 小矩阵保持 FP32 避免 7-bit BF16 正交误差
    g_f32 = g.float()
    gnorm = torch.linalg.vector_norm(g_f32, dim=(-2, -1), keepdim=True)
    valid = (gnorm >= 1e-6) & torch.isfinite(gnorm)
    safe_norm = torch.where(valid, gnorm, 1.0)
    x = torch.where(valid, g_f32, 0.0) / (safe_norm + 1e-7)
    if g.is_cuda and max(g.shape[-2:]) > 512 and _cached_amp_dtype(g.device) == torch.bfloat16:
        x = x.to(dtype=torch.bfloat16)
    transposed = x.shape[-2] > x.shape[-1]
    if transposed:
        x = x.transpose(-2, -1)
    for _ in range(steps):
        a_mat = x @ x.transpose(-2, -1)
        b_mat = b * a_mat + c * (a_mat @ a_mat)
        x = a * x + b_mat @ x
    if transposed:
        x = x.transpose(-2, -1)
    out = x.to(dtype=g.dtype)
    return (out, gnorm) if return_gnorm else out


class Muon(torch.optim.Optimizer):
    """Muon 优化器：对 2D 隐藏矩阵执行 Nesterov 动量 + Newton-Schulz 正交化更新。"""

    def __init__(
        self,
        params: Iterable[torch.nn.Parameter],
        lr: float = 1e-2,
        momentum: float = 0.95,
        nesterov: bool = True,
        weight_decay: float = 0.01,
        ns_steps: int = 5,
    ):
        defaults = dict(lr=lr, momentum=momentum, nesterov=nesterov, weight_decay=weight_decay, ns_steps=ns_steps)
        super().__init__(params, defaults)

    @torch.no_grad()
    def step(self, closure=None):
        loss = None
        if closure is not None:
            with torch.enable_grad():
                loss = closure()
        for group in self.param_groups:
            lr = group["lr"]
            mu = group["momentum"]
            nesterov = group["nesterov"]
            wd = group["weight_decay"]
            ns_steps = group["ns_steps"]
            split_qkv = group.get("split_qkv", False)
            # 265.md §3.3.9：按形状分桶堆叠后再做 GPU 侧 NaN 安全动量/Nesterov/Newton-Schulz，将 ~400 kernel 压至 ~15
            grouped = {}
            for p in group["params"]:
                if p.grad is None or p.grad.ndim != 2:
                    continue
                state = self.state[p]
                if "momentum_buffer" not in state:
                    state["momentum_buffer"] = torch.zeros_like(p.grad)
                grouped.setdefault((p.device, p.dtype, tuple(p.shape)), []).append((p, p.grad, state["momentum_buffer"]))
            for (_, _, (rows, cols)), items in grouped.items():
                params, grads, bufs = zip(*items)
                g_stk = torch.stack(grads)
                b_stk = torch.stack(bufs)
                # Per-matrix finite check [K, 1, 1]; NaN-safe masked_fill_ + torch.where (never mul_(0.0)).
                finite = torch.isfinite(g_stk).all(dim=(1, 2), keepdim=True)
                g_clean = g_stk.masked_fill(~finite, 0.0)
                next_b = b_stk.mul(mu).add(g_clean)
                new_b = torch.where(finite, next_b, b_stk)
                torch._foreach_copy_(bufs, tuple(new_b.unbind(0)))
                upd = g_clean.add(new_b, alpha=mu) if nesterov else new_b
                upd = torch.where(finite, upd, upd.new_zeros(()))
                height = rows // 3 if split_qkv else rows
                blocks = upd.reshape(-1, height, cols)
                orth, gnorm = zeropower_via_newtonschulz5(blocks, steps=ns_steps, return_gnorm=True)
                orth = orth.reshape(-1, rows, cols)
                # Spectral muP / standard Muon scaling: RMS(Q x) = sqrt(min(m, n) / m),
                # so multiplying by sqrt(max(1, m / n)) yields unit activation RMS for both tall and wide matrices.
                scale = max(1.0, height / float(cols)) ** 0.5
                if wd > 0.0:
                    active = gnorm.reshape(len(params), -1)
                    decay = ((active >= 1e-6) & torch.isfinite(active)).any(dim=1).to(orth.dtype) * (wd / scale)
                    orth.add_(torch.stack(params) * decay[:, None, None])
                torch._foreach_add_(params, tuple(orth.unbind(0)), alpha=-lr * scale)
        return loss


def adam_decay_exempt(name, param):
    return (
        param.ndim < 2
        or name == "ast_enc.id_residual"
        or any(part in name for part in ("emb", "queries", "bi_scale", "entity_relation",
                                          "action_rel_bias", "deep_tree_bias_scale", "meta_root_bias",
                                          "tree_rel_", "tree_edge_", "priv_query_pool"))
    )


class HybridMuonAdamW:
    """
    自动将 ReshadowOmegaModel V5 参数分为两组：
      - 2D 隐藏层线性矩阵（blocks / action_blocks / deck_pool / wdl_hid / pol_hid / bel_hid / hl_gauss_head）→ Muon
      - 嵌入层、Norm、偏置、输出头、特权 Critic 全部组件、1D 参数 → AdamW
    """

    def __init__(
        self,
        model: nn.Module,
        lr_adam: float = 3e-4,
        lr_muon: float = 1.2e-3,
        weight_decay: float = 1e-3,
        momentum: float = 0.95,
        separate_privileged_critic: bool = False,
    ):
        muon_params: List[nn.Parameter] = []
        muon_qkv: List[nn.Parameter] = []
        adam_decay: List[nn.Parameter] = []
        adam_nodecay: List[nn.Parameter] = []
        priv_decay: List[nn.Parameter] = []
        priv_nodecay: List[nn.Parameter] = []

        priv_prefixes = ("priv_cross_attn.", "priv_wdl_head.", "priv_query_pool.", "priv_deck_pool.", "priv_kv_norm.", "priv_slot_proj.")
        for name, p in model.named_parameters():
            if not p.requires_grad:
                continue
            if separate_privileged_critic and name.startswith(priv_prefixes):
                if p.ndim >= 2 and not adam_decay_exempt(name, p):
                    priv_decay.append(p)
                else:
                    priv_nodecay.append(p)
                continue
            # V5: 显式排除零初始化 AdaLN、输入投影、全部最终输出头以及特权 Critic 全部组件，避免 Muon LR 错配与初始化失稳
            is_emb_or_head = (
                "emb" in name
                or "id_residual" in name
                or "queries" in name
                or "ada_proj" in name
                or "q_cond" in name
                or "cond_proj" in name
                or "bi_scale" in name
                or name.startswith(priv_prefixes)
                or name.startswith(("feat_proj.", "act_feat_proj.", "bel_obs.", "bel_slot_feat.", "bel_slot_query.", "bel_ctx_proj.", "bel_sem_proj.", "bel_history_proj.", "bel_ctx_out.", "bel_card_query.", "bel_prototypes.", "bel_prototype_gate.", "bel_slot_risk.", "entity_relation."))
                or name.startswith(("ast_enc.meta_proj.", "ast_enc.val_proj.", "ast_enc.ast_pool_proj."))
                or name.startswith(("aux_head.", "hl_gauss_head.", "transition_head."))
                or name.endswith(("pol_out.weight", "wdl_out.weight", "bel_deck.weight"))
            )
            if p.ndim == 2 and min(p.shape) >= 8 and not is_emb_or_head:
                if name.endswith((".qkv.weight", ".tree_qkv.weight", ".in_proj_weight")) and p.shape[0] == 3 * p.shape[1]:
                    muon_qkv.append(p)
                else:
                    muon_params.append(p)
            elif adam_decay_exempt(name, p):
                adam_nodecay.append(p)
            else:
                adam_decay.append(p)

        muon_groups = []
        if muon_params:
            muon_groups.append({"params": muon_params})
        if muon_qkv:
            muon_groups.append({"params": muon_qkv, "split_qkv": True})
        self.base_weight_decay = float(weight_decay)
        self.muon = Muon(muon_groups, lr=lr_muon, momentum=momentum,
                         weight_decay=weight_decay * lr_adam / max(lr_muon, 1e-12)) if muon_groups else None
        self.muon_weight_decay = weight_decay * lr_adam / max(lr_muon, 1e-12)
        adam_groups = []
        if adam_decay:
            adam_groups.append({"params": adam_decay, "weight_decay": weight_decay})
        if adam_nodecay:
            adam_groups.append({"params": adam_nodecay, "weight_decay": 0.0})
        use_fused = bool(adam_groups) and all(p.is_cuda for g in adam_groups for p in g["params"])
        self.adam = torch.optim.AdamW(adam_groups, lr=lr_adam, fused=use_fused) if adam_groups else None
        priv_groups = []
        if priv_decay:
            priv_groups.append({"params": priv_decay, "weight_decay": weight_decay})
        if priv_nodecay:
            priv_groups.append({"params": priv_nodecay, "weight_decay": 0.0})
        priv_fused = bool(priv_groups) and all(p.is_cuda for g in priv_groups for p in g["params"])
        self.privileged = torch.optim.AdamW(priv_groups, lr=lr_adam, fused=priv_fused) if priv_groups else None
        self.muon_param_count = sum(p.numel() for group in muon_groups for p in group["params"])
        self.adam_param_count = (
            sum(p.numel() for group in adam_groups for p in group["params"])
            + sum(p.numel() for group in priv_groups for p in group["params"])
        )

    @property
    def parts(self):
        return [part for part in (self.muon, self.adam, self.privileged) if part is not None]

    @property
    def param_groups(self):
        return [group for part in self.parts for group in part.param_groups]

    def zero_grad(self, set_to_none: bool = True):
        for part in self.parts:
            part.zero_grad(set_to_none=set_to_none)

    def step(self):
        for part in self.parts:
            part.step()

    def set_lr_scale(self, scale: float, base_adam: float, base_muon: float):
        if self.adam is not None:
            for g in self.adam.param_groups:
                g["lr"] = base_adam * scale
        if self.muon is not None:
            self.muon_weight_decay = self.base_weight_decay * base_adam / max(base_muon, 1e-12)
            for g in self.muon.param_groups:
                g["lr"] = base_muon * scale
                g["weight_decay"] = self.muon_weight_decay
        if self.privileged is not None:
            for g in self.privileged.param_groups:
                g["lr"] = base_adam * scale

    def state_dict(self) -> dict:
        return {
            "muon": self.muon.state_dict() if self.muon is not None else None,
            "adam": self.adam.state_dict() if self.adam is not None else None,
            "privileged": self.privileged.state_dict() if self.privileged is not None else None,
        }

    def load_state_dict(self, state: dict):
        if self.muon is not None and state.get("muon") is not None:
            self.muon.load_state_dict(state["muon"])
            for group in self.muon.param_groups:
                group["weight_decay"] = self.muon_weight_decay
        if self.adam is not None and state.get("adam") is not None:
            self.adam.load_state_dict(state["adam"])
        if self.privileged is not None and state.get("privileged") is not None:
            self.privileged.load_state_dict(state["privileged"])


class ModelEma:
    """指数滑动平均模型（EMA），支持冷启动 warmup、短程微调 min_decay 与 R-NaD 磁体锚点复用。"""

    def __init__(self, model: nn.Module, decay: float = 0.997, warmup_steps: int = 100, min_decay: float = 0.0):
        self.decay = float(decay)
        self.warmup_steps = int(warmup_steps)
        self.min_decay = float(min_decay)
        self.num_updates = 0
        self.shadow = copy.deepcopy(model).eval()
        for p in self.shadow.parameters():
            p.requires_grad_(False)
        # 264.md §3.1.1 + 265.md §3.3.9：共享全部不可变静态缓冲（AST 与模型级常量），消除重复显存与每步无效拷贝
        immutable_root_buffers = {
            "omega_v5_mode", "card_is_token", "card_clan_idx",
            "_proj_feat_mask", "_feat_input_mask", "_mat_word_idx", "_mat_bit_idx",
            "entity_eye", "card_threat",
        }
        for bname in immutable_root_buffers:
            sbuf = model._buffers.get(bname)
            if sbuf is not None and bname in self.shadow._buffers and self.shadow._buffers[bname] is not None:
                if self.shadow._buffers[bname].device == sbuf.device:
                    self.shadow._buffers[bname] = sbuf
        for src_ab, shd_ab in zip(getattr(model, "action_blocks", ()), getattr(self.shadow, "action_blocks", ())):
            sbuf = src_ab._buffers.get("_action_rel_bits")
            if sbuf is not None and "_action_rel_bits" in shd_ab._buffers and shd_ab._buffers["_action_rel_bits"] is not None:
                if shd_ab._buffers["_action_rel_bits"].device == sbuf.device:
                    shd_ab._buffers["_action_rel_bits"] = sbuf
        src_ast = getattr(model, "ast_enc", None)
        shd_ast = getattr(self.shadow, "ast_enc", None)
        if src_ast is not None and shd_ast is not None:
            for bname, sbuf in list(src_ast.named_buffers(recurse=False)):
                if sbuf is not None and bname in shd_ast._buffers and shd_ast._buffers[bname] is not None:
                    if shd_ast._buffers[bname].device == sbuf.device:
                        shd_ast._buffers[bname] = sbuf

    @torch.no_grad()
    def update(self, model: nn.Module, valid: Optional[torch.Tensor] = None):
        if valid is not None:
            # If valid is a Python bool/int False, skip immediately without advancing num_updates.
            if isinstance(valid, (bool, int)):
                if not valid:
                    return
                valid = None
        if valid is None or isinstance(valid, torch.Tensor):
            # 262.md P2-1 修复：GPU valid 张量路径下也需正常推进 warmup 计数，避免 num_updates 永远卡死在 0
            self.num_updates += 1
        if self.warmup_steps > 0 and self.num_updates < self.warmup_steps:
            ramp = self.decay * (max(1, self.num_updates) / float(self.warmup_steps))
            d = min(self.decay, max(self.min_decay, ramp))
        else:
            d = self.decay
        floating, sources = [], []
        for (_, p_shadow), (_, p_src) in zip(self.shadow.named_parameters(), model.named_parameters()):
            if p_shadow.dtype.is_floating_point:
                floating.append(p_shadow.data)
                sources.append(p_src.detach().to(device=p_shadow.device, dtype=p_shadow.dtype))
            elif valid is None:
                p_shadow.data.copy_(p_src.detach().to(device=p_shadow.device))
        if floating:
            if valid is None:
                torch._foreach_lerp_(floating, sources, 1.0 - d)
            else:
                # IEEE-754 NaN-safe conditional update: torch.where avoids 0.0 * NaN = NaN shadow corruption.
                valid_bool = valid.to(device=floating[0].device, dtype=torch.bool)
                alpha = 1.0 - d
                for p_s, src in zip(floating, sources):
                    p_s.copy_(torch.where(valid_bool, p_s.lerp(src, alpha), p_s))
        if valid is None:
            for (_, b_shadow), (_, b_src) in zip(self.shadow.named_buffers(), model.named_buffers()):
                if b_shadow is b_src:
                    continue
                b_shadow.data.copy_(b_src.detach().to(device=b_shadow.device))
        else:
            for (_, b_shadow), (_, b_src) in zip(self.shadow.named_buffers(), model.named_buffers()):
                if b_shadow is b_src:
                    continue
                src_b = b_src.detach().to(device=b_shadow.device)
                b_shadow.data.copy_(torch.where(valid_bool.to(device=b_shadow.device), src_b, b_shadow.data))

    def state_dict(self) -> dict:
        return {"decay": self.decay, "num_updates": self.num_updates, "shadow": self.shadow.state_dict()}

    def load_state_dict(self, state: dict):
        self.decay = float(state.get("decay", self.decay))
        self.num_updates = int(state.get("num_updates", 0))
        self.shadow.load_state_dict(state["shadow"])


def learnability_weights(win_probs: torch.Tensor, power: float = 1.0, min_weight: float = 0.15) -> torch.Tensor:
    """
    AlphaDefect 可学习度加权：w = clamp([4·p·(1-p)]^power, min=min_weight)，归一化至均值 1.0。
    在 p=0.5 处峰值=1.0，在垃圾时间（p≈0.05/0.95）自动衰减至下限 min_weight，聚焦焦灼关键回合。
    """
    p = win_probs.detach().clamp(0.01, 0.99)
    raw = (4.0 * p * (1.0 - p)).pow(power).clamp_min(min_weight)
    return raw / raw.mean().clamp_min(1e-6)
