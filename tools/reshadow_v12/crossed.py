"""Use four natural copies of a deal to separate T3-4 and T5-6 policy gradients."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import torch
from torch.nn import functional as F

EARLY, LATE = 0, 1
CELLS = ((0, 0), (0, 1), (1, 0), (1, 1))


def phase(turn: int) -> int | None:
    """Personal turn number from the role observation, never the AR step count."""
    if 3 <= turn <= 4:
        return EARLY
    if 5 <= turn <= 6:
        return LATE
    return None


def weights(scores, method="cross"):
    """Return [deals, 4, 2] coefficients in row-major order, before fixed /4N."""
    y = torch.as_tensor(scores, dtype=torch.float64).detach()
    if y.ndim != 2 or y.shape[1] != 4 or not y.numel():
        raise ValueError("Need four complete outcomes for every deal")
    if not ((y == 0) | (y == 0.5) | (y == 1)).all():
        raise ValueError("Missing, illegal or truncated result")
    if method == "cross":
        return torch.stack((y-y[:, [2, 3, 0, 1]], y-y[:, [1, 0, 3, 2]]), dim=-1)
    if method == "diagonal":
        difference = y-y.flip(1)
        return torch.stack((difference, difference), dim=-1)
    raise ValueError("Unknown estimator")


@dataclass(frozen=True)
class Stream:
    # One immutable, action-independent policy perturbation per phase.
    direction: tuple[float, ...]
    coins: tuple[int, int]

    @classmethod
    def create(cls, rng, dim):
        return cls(tuple(rng.gauss(0, 1) for _ in range(dim)),
                   (rng.getrandbits(128), rng.getrandbits(128)))

    def coin(self, turn, ordinal):
        # A stateless key. No reads of any other cell's menu, outcome or hidden state.
        if phase(turn) is None or not 0 <= ordinal < 2**16:
            raise ValueError("Invalid decision coordinate")
        return random.Random((self.coins[(turn-3) % 2] << 16) + ordinal).random()


def streams(exploration_seed, dim):
    # This seed belongs to the trainer, independent of the engine's shuffle seed.
    r = random.Random(exploration_seed)
    u, v = [[Stream.create(r, dim) for _ in range(2)] for _ in range(2)]
    return [(u[i], v[j]) for i, j in CELLS]


def perturb(logits, features, valid, directions, sigma):
    """Conditional policy given the exogenous directions. Gradients include h/||h||."""
    if logits.shape != valid.shape or features.shape[:2] != logits.shape:
        raise ValueError("Inconsistent menus")
    if directions.shape != (logits.shape[0], features.shape[2]):
        raise ValueError("Inconsistent direction shape")
    h = F.normalize(features.float(), dim=-1, eps=1e-6)
    shifts = sigma * torch.einsum("bod,bd->bo", h, directions.float())
    z = (logits.float() + shifts).masked_fill(~valid, -torch.inf)
    return F.log_softmax(z, dim=-1), shifts.masked_fill(~valid, 0.0)


def sample(logprobs, coin):
    if not 0 <= coin < 1 or not logprobs or not all(map(math.isfinite, logprobs)):
        raise ValueError("Invalid legal distribution or coin")
    left = coin
    for i, lp in enumerate(logprobs):
        left -= math.exp(lp)
        if left <= 0:
            return i
    return len(logprobs)-1  # last ULP of the floating-point CDF


def capture(model, graph, batch, directions=None, sigma=0.0):
    """Local forward hook captures the input of the existing policy's final linear."""
    if model.training:
        raise RuntimeError("Use eval() for both rollout and differentiable replay")
    features = []
    def save_input(_module, args):
        features.append(args[0])
    handle = model.policy_head[-1].register_forward_pre_hook(save_input)
    try:
        result = model(graph, batch, use_rule_cache=not torch.is_grad_enabled())
    finally:
        handle.remove()
    if directions is None:
        return result["option_log_probs"], None
    if len(features) != 1:
        raise RuntimeError("Unexpected policy head layout")
    d = torch.as_tensor(directions, device=features[0].device, dtype=torch.float32)
    return perturb(result["logits"], features[0], result["option_valid"], d, sigma)


def actor_sum(logp, action, coefficient, root_count):
    """Policy loss for a slice of a rollout batch. No per-token normalization."""
    if root_count <= 0:
        raise ValueError("Root count must be positive")
    chosen = logp.gather(1, action[:, None]).squeeze(1)
    if chosen.shape != coefficient.shape or not torch.isfinite(chosen).all():
        raise ValueError("Bad action or mask")
    return -(chosen * coefficient.detach()).sum() / (4 * root_count)
