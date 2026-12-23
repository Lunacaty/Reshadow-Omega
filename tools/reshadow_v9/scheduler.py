"""Reshadow V9 — Teacher Exit Curve J_g(k) & Backward Handoff Scheduler (Sections 2.1, 5.3 & 7.1).

Implements:
  - Exit curve computation J_g(k) and adjacent step gains G_g(k) = J_g(k) - J_g(k-1).
  - Remaining positive help per interval h_{uv} = max(0, J_g(v) - J_g(u)).
  - Backward tail-half accumulation: finds shortest rear segment covering >= 50% of total
    positive remaining help, allocates the 40% teacher-assisted budget proportionally to h_{uv}
    inside that segment (falling back to uniform when sum(h) == 0).
  - Publishes raw signed differences & denominators (positive part ONLY chooses sampling counts,
    NEVER filters out losing samples).
  - Section 7.1 Four-Cell Diagnostic (A/B/C/D, D-C, B-A, interaction + paired bootstrap 95% CI).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np


@dataclass
class IntervalHelp:
    u: int
    v: int
    signed_diff: float | None
    positive_help: float
    n_u: int
    n_v: int
    n_paired: int = 0


def compute_backward_k_weights(
    k_grid: Sequence[int],
    j_means: Dict[int, float | None],
    j_counts: Dict[int, int],
    scores_by_k: Dict[int, Dict[int, float]] | None = None,
) -> Tuple[List[int], List[float], List[IntervalHelp]]:
    """Section 5.3 backward handoff scheduler.

    k_grid must be sorted ascending positive handoff indices (e.g., [1, 2, 4, 8, 16]).
    j_means maps k (including optional 0 for student-alone J_g(0)) -> mean score.
    Returns (k_values, normalized_weights, interval_report).
    """
    ks = sorted(set(int(k) for k in k_grid if int(k) >= 1))
    if not ks:
        return [1], [1.0], []

    anchors = [0] + ks
    intervals: List[IntervalHelp] = []
    for i in range(len(anchors) - 1):
        u, v = anchors[i], anchors[i + 1]
        if scores_by_k is None:
            a, b = j_means.get(u), j_means.get(v)
            diff = None if a is None or b is None else b - a
            n_pair = 0
        else:
            left,right = scores_by_k.get(u,{}),scores_by_k.get(v,{})
            shared = sorted(left.keys() & right.keys())
            n_pair = len(shared)
            diff = float(np.mean([right[i]-left[i] for i in shared])) if n_pair else None
        intervals.append(
            IntervalHelp(
                u=u,
                v=v,
                signed_diff=diff,
                positive_help=0.0 if diff is None else max(0.0, diff),
                n_u=int(j_counts.get(u, 0)),
                n_v=int(j_counts.get(v, 0)),
                n_paired=n_pair,
            )
        )

    total_pos = sum(iv.positive_help for iv in intervals)
    if total_pos <= 1e-9:
        uniform = [1.0 / len(ks)] * len(ks)
        return ks, uniform, intervals

    # Accumulate from the REAR backward until >= 50% of total positive help is covered
    acc = 0.0
    selected_indices: List[int] = []
    for idx in range(len(intervals) - 1, -1, -1):
        if intervals[idx].positive_help > 0:
            selected_indices.append(idx)
            acc += intervals[idx].positive_help
            if acc >= 0.5 * total_pos:
                break

    weights = [0.0] * len(ks)
    sel_sum = sum(intervals[idx].positive_help for idx in selected_indices)
    for idx in selected_indices:
        weights[idx] = intervals[idx].positive_help / sel_sum

    # Normalize strictly across the active rear segment (Section 5.3 L222-224)
    norm = sum(weights)
    if norm <= 0:
        weights = [1.0 / len(ks)] * len(ks)
    else:
        weights = [w / norm for w in weights]
    return ks, weights, intervals


def bisect_active_k_grid(
    k_grid: Sequence[int],
    weights: Sequence[float],
    intervals: Sequence[IntervalHelp],
    max_grid_size: int = 12,
) -> List[int]:
    """Section 5.3 L224: split wide active intervals (v - u > 1) at midpoint (u + v) // 2 for the next generation."""
    ks = sorted(set(int(k) for k in k_grid if int(k) >= 1))
    if len(ks) >= max_grid_size:
        return ks
    additions: List[int] = []
    for w, iv in zip(weights, intervals):
        if w > 0.05 and (iv.v - iv.u) > 1:
            mid = (iv.u + iv.v) // 2
            if mid not in ks and mid not in additions and mid >= 1:
                additions.append(mid)
                if len(ks) + len(additions) >= max_grid_size:
                    break
    return sorted(ks + additions)


def paired_bootstrap_ci95(diffs: np.ndarray, n_boot: int = 2000, seed: int = 20261214) -> Tuple[float, float]:
    """Paired bootstrap 95% confidence interval for parent-level score differences."""
    arr = np.asarray(diffs, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return (0.0, 0.0)
    if arr.size == 1:
        v = float(arr[0])
        return (v, v)
    rng = np.random.default_rng(seed)
    # Identical draws with bounded peak memory on the full test grid.
    means = np.empty(n_boot)
    for start in range(0, n_boot, 64):
        rows = min(64, n_boot-start)
        idx = rng.integers(0, arr.size, size=(rows,arr.size))
        means[start:start+rows] = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (float(lo), float(hi))


def linear_score_bounds(scores, coefficients, aliases=None):
    """Exact worst/best bounds: one independent [0,1] variable per unplayed arm.
    Identical choices share their result (a missing arm minus itself is still 0).
    """
    weights = {}
    for role, coeff in coefficients.items():
        key = (aliases or {}).get(role, role)
        weights[key] = weights.get(key, 0.) + coeff
    lo = hi = 0.
    for key, coeff in weights.items():
        value = scores.get(key)
        if value is None or not np.isfinite(value):
            lo += min(0., coeff)
            hi += max(0., coeff)
        else:
            lo += coeff * float(value)
            hi += coeff * float(value)
    return lo, hi


def summarize_four_cell(finished: List[Dict]) -> Dict:
    """Summarizes Section 7.1 Four-Cell Diagnostic:
      arm_role 2 = A (student early + student late)
      arm_role 1 = B (guide early + student late)
      arm_role 3 = C (student early + guide late)
      arm_role 4 = D (guide early + guide late)
      arm_role 0 = early-terminated before k (retains identical score across A=B=C=D per Section 7.1 L278!)
    """
    by_parent, aliases = {}, {}
    for rec in finished:
        pid, role = int(rec["parent_id"]), int(rec["arm_role"])
        m = by_parent.setdefault(pid, {})
        if role not in (0, 1, 2, 3, 4):
            continue  # auxiliary controls cannot repair an unresolved primary arm
        if role in m:
            raise ValueError("duplicate primary arm")
        s = rec["score"]
        m[role] = float(s) if s is not None and np.isfinite(s) else None
        if "alias_of" in rec:
            aliases.setdefault(pid, {})[role] = int(rec["alias_of"])

    triggered, resolved = [], []
    n_early = 0
    coefs = {"A": {2:1}, "B_minus_A": {1:1, 2:-1},
             "D_minus_C": {4:1, 3:-1}, "interaction": {4:1, 3:-1, 1:-1, 2:1}}
    bounds = {name: np.zeros(2) for name in coefs}
    for pid, m in sorted(by_parent.items()):
        if 0 in m:
            if len(m) != 1:
                raise ValueError("a parent cannot finish before k and also branch")
            # A step/VM limit before k is not a natural early terminal. The
            # unobserved fork could still have gone either way.
            shared = {role:0 for role in (1,2,3,4)} if m[0] is not None else {}
            if m[0] is not None:
                resolved.append([m[0]] * 4)
                n_early += 1
        else:
            shared = aliases.get(pid, {})
            if any(dst not in m or m[src] != m[dst] for src,dst in shared.items()):
                raise ValueError("inconsistent alias")
            if all(m.get(r) is not None for r in (2,1,3,4)):
                row = [m[r] for r in (2,1,3,4)]
                triggered.append(row)
                resolved.append(row)
        for key, coeff in coefs.items():
            bounds[key] += linear_score_bounds(m, coeff, shared)

    # The conditional (actually reached k) and population estimands stay separate,
    # even when all games ended early. An empty conditional cohort is not a draw.
    n, m = len(by_parent), len(triggered)
    A,B,C,D = np.asarray(triggered, dtype=float).reshape(-1,4).T
    Aa,Ba,Ca,Da = np.asarray(resolved, dtype=float).reshape(-1,4).T
    ba, dc = B - A, D - C
    inter = dc - ba

    def mean(x):
        return float(x.mean()) if len(x) else None

    return {
        "n_total": n, "n_complete": m, "n_population_resolved": len(resolved),
        "n_early_terminated": n_early, "n_unresolved": n - len(resolved),
        "A_mean": mean(A), "B_mean": mean(B), "C_mean": mean(C), "D_mean": mean(D),
        "B_minus_A": mean(ba), "B_minus_A_ci95": paired_bootstrap_ci95(ba) if m else None,
        "D_minus_C": mean(dc), "D_minus_C_ci95": paired_bootstrap_ci95(dc) if m else None,
        "interaction_DC_minus_BA": mean(inter),
        "interaction_ci95": paired_bootstrap_ci95(inter) if m else None,
        "full_pop_A_mean": mean(Aa), "full_pop_B_minus_A": mean(Ba - Aa),
        "full_pop_D_minus_C": mean(Da - Ca),
        "full_pop_bounds": {k: (v/n).tolist() if n else None for k,v in bounds.items()},
        "both_only_wins": int(np.sum((D > .75) & (A < .25) & (B < .25) & (C < .25))),
        "downstream_gap_detected": bool(dc.mean() > 0.0 and ba.mean() <= 0.0) if m else None,
    }
