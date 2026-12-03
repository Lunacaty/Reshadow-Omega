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


@torch.no_grad()
def zeropower_via_newtonschulz5(g: torch.Tensor, steps: int = 5) -> torch.Tensor:
    """5 步 Newton-Schulz 迭代近似矩阵正交化（Muon 核心算子）。"""
    assert g.ndim == 2
    a, b, c = 3.4445, -4.7750, 2.0315
    x = g.to(dtype=torch.bfloat16 if g.is_cuda and torch.cuda.is_bf16_supported() else torch.float32)
    # 232.md 维度4 P0 修复：极小梯度（如零初始化层的第一步）禁止除以近零范数放大至单位谱范数
    gnorm = x.norm()
    if float(gnorm) < 1e-6 or not bool(torch.isfinite(gnorm)):
        return torch.zeros_like(g)
    transposed = x.shape[0] > x.shape[1]
    if transposed:
        x = x.T
    x = x / (gnorm + 1e-7)
    for _ in range(steps):
        a_mat = x @ x.T
        b_mat = b * a_mat + c * (a_mat @ a_mat)
        x = a * x + b_mat @ x
    if transposed:
        x = x.T
    return x.to(dtype=g.dtype)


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
            for p in group["params"]:
                if p.grad is None:
                    continue
                g = p.grad
                if g.ndim != 2:
                    continue
                state = self.state[p]
                if "momentum_buffer" not in state:
                    state["momentum_buffer"] = torch.zeros_like(g)
                buf = state["momentum_buffer"]
                buf.mul_(mu).add_(g)
                update = g.add(buf, alpha=mu) if nesterov else buf
                orth = zeropower_via_newtonschulz5(update, steps=ns_steps)
                scale = max(1.0, orth.shape[0] / max(1.0, float(orth.shape[1]))) ** 0.5
                if wd > 0.0:
                    p.mul_(1.0 - lr * wd)
                p.add_(orth, alpha=-lr * scale)
        return loss


class HybridMuonAdamW:
    """
    自动将 ReshadowOmegaModel 参数分为两组：
      - 2D 隐藏层线性矩阵（blocks / action_attn / deck_pool / wdl_hid / pol_hid / bel_hid / priv_wdl_head / hl_gauss_head）→ Muon
      - 嵌入层、Norm、偏置、输出头、1D 参数 → AdamW
    """

    def __init__(
        self,
        model: nn.Module,
        lr_adam: float = 3e-4,
        lr_muon: float = 5e-3,
        weight_decay: float = 1e-2,
        momentum: float = 0.95,
    ):
        muon_params: List[nn.Parameter] = []
        adam_decay: List[nn.Parameter] = []
        adam_nodecay: List[nn.Parameter] = []

        for name, p in model.named_parameters():
            if not p.requires_grad:
                continue
            # 232.md 维度4 P0 修复：显式排除零初始化 AdaLN (ada_proj)、输入投影与全部最终输出头，避免 Muon 摧毁初始化稳定性
            is_emb_or_head = (
                "emb" in name
                or "id_residual" in name
                or "queries" in name
                or "ada_proj" in name
                or "cond_proj" in name
                or "bi_scale" in name
                or name.startswith(("feat_proj.", "act_feat_proj.", "bel_obs.", "bel_slot_feat.", "bel_ctx_proj.", "bel_sem_proj."))
                or name.endswith((
                    "pol_out.weight", "wdl_out.weight", "bel_deck.weight",
                    "hl_gauss_head.2.weight", "priv_wdl_head.2.weight",
                    "aux_head.2.weight", "transition_head.2.weight",
                ))
            )
            if p.ndim == 2 and min(p.shape) >= 8 and not is_emb_or_head:
                muon_params.append(p)
            elif p.ndim >= 2:
                adam_decay.append(p)
            else:
                adam_nodecay.append(p)

        self.muon = Muon(muon_params, lr=lr_muon, momentum=momentum, weight_decay=weight_decay) if muon_params else None
        adam_groups = []
        if adam_decay:
            adam_groups.append({"params": adam_decay, "weight_decay": weight_decay})
        if adam_nodecay:
            adam_groups.append({"params": adam_nodecay, "weight_decay": 0.0})
        self.adam = torch.optim.AdamW(adam_groups, lr=lr_adam) if adam_groups else None
        self.muon_param_count = sum(p.numel() for p in muon_params)
        self.adam_param_count = sum(p.numel() for p in adam_decay) + sum(p.numel() for p in adam_nodecay)

    @property
    def param_groups(self):
        groups = []
        if self.muon is not None:
            groups.extend(self.muon.param_groups)
        if self.adam is not None:
            groups.extend(self.adam.param_groups)
        return groups

    def zero_grad(self, set_to_none: bool = True):
        if self.muon is not None:
            self.muon.zero_grad(set_to_none=set_to_none)
        if self.adam is not None:
            self.adam.zero_grad(set_to_none=set_to_none)

    def step(self):
        if self.muon is not None:
            self.muon.step()
        if self.adam is not None:
            self.adam.step()

    def set_lr_scale(self, scale: float, base_adam: float, base_muon: float):
        if self.adam is not None:
            for g in self.adam.param_groups:
                g["lr"] = base_adam * scale
        if self.muon is not None:
            for g in self.muon.param_groups:
                g["lr"] = base_muon * scale

    def state_dict(self) -> dict:
        return {
            "muon": self.muon.state_dict() if self.muon is not None else None,
            "adam": self.adam.state_dict() if self.adam is not None else None,
        }

    def load_state_dict(self, state: dict):
        if self.muon is not None and state.get("muon") is not None:
            self.muon.load_state_dict(state["muon"])
        if self.adam is not None and state.get("adam") is not None:
            self.adam.load_state_dict(state["adam"])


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

    @torch.no_grad()
    def update(self, model: nn.Module):
        self.num_updates += 1
        if self.warmup_steps > 0 and self.num_updates < self.warmup_steps:
            ramp = self.decay * (self.num_updates / float(self.warmup_steps))
            d = min(self.decay, max(self.min_decay, ramp))
        else:
            d = self.decay
        msd = model.state_dict()
        for k, v in self.shadow.state_dict().items():
            src = msd[k].detach()
            if v.dtype.is_floating_point:
                v.mul_(d).add_(src.to(device=v.device, dtype=v.dtype), alpha=1.0 - d)
            else:
                v.copy_(src.to(device=v.device))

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
