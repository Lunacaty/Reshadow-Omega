"""Cross-generation fixed anchor panel (5-6 anchors) and Bradley-Terry Elo rating fitter.

Fits pairwise match outcomes (wins, draws, losses) using the Minorization-Maximization (MM)
algorithm with light symmetric regularization, anchors the rating scale to fixed historical
anchor checkpoints, and optionally computes paired bootstrap 95% confidence intervals.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Dict, List, Mapping, Sequence, Tuple

import numpy as np


ELO_SCALE = 400.0 / math.log(10.0)


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_anchor_panel(anchors: Sequence[Mapping[str, object]], verify_files: bool = False) -> dict:
    """Validate a fixed cross-generation anchor panel (recommended 5-6 anchors)."""
    if not (5 <= len(anchors) <= 6):
        raise ValueError(f"Fixed anchor panel requires 5 to 6 cross-generation anchors, got {len(anchors)}")
    seen_ids = set()
    digests = {}
    for entry in anchors:
        aid = str(entry.get("id", "")).strip()
        if not aid or aid in seen_ids:
            raise ValueError(f"Invalid or duplicate anchor id: {aid!r}")
        seen_ids.add(aid)
        expected = str(entry.get("sha256", "")).lower()
        rnet_path = entry.get("rnetPath")
        if verify_files:
            if not rnet_path or not Path(str(rnet_path)).is_file():
                raise FileNotFoundError(f"Anchor {aid} checkpoint missing: {rnet_path}")
            actual = sha256_file(str(rnet_path))
            if expected and actual != expected:
                raise ValueError(f"Anchor {aid} SHA-256 mismatch: expected {expected}, got {actual}")
            digests[aid] = actual
        else:
            digests[aid] = expected
    return {"anchorCount": len(anchors), "anchors": sorted(seen_ids), "digests": digests}


def fit_bradley_terry(
    pair_results: Sequence[Tuple[str, str, float, float]],
    *,
    anchor_ids: Sequence[str] = (),
    anchor_mean_elo: float = 1500.0,
    prior_draws: float = 0.05,
    max_iter: int = 2000,
    tol: float = 1e-9,
) -> Dict[str, dict]:
    """Fit Bradley-Terry ratings from pairwise (player_a, player_b, score_a, games) records.

    score_a is total points for player_a (win=1.0, draw=0.5, loss=0.0); games >= score_a >= 0.
    """
    players = sorted({a for a, _, _, _ in pair_results} | {b for _, b, _, _ in pair_results})
    if len(players) < 2:
        raise ValueError("Bradley-Terry fitting requires at least two players")
    idx = {p: i for i, p in enumerate(players)}
    n = len(players)
    wins = np.zeros((n, n), dtype=np.float64)
    total = np.zeros((n, n), dtype=np.float64)

    for a, b, score_a, games in pair_results:
        if a == b or games <= 0:
            continue
        ia, ib = idx[a], idx[b]
        sa = float(score_a)
        g = float(games)
        if sa < -1e-9 or sa > g + 1e-9:
            raise ValueError(f"Invalid score {sa} for {g} games between {a} and {b}")
        wins[ia, ib] += sa
        wins[ib, ia] += g - sa
        total[ia, ib] += g
        total[ib, ia] += g

    # Weak symmetric regularization ensures a unique finite MLE even for disconnected or undefeated players.
    if prior_draws > 0.0:
        off_diag = ~np.eye(n, dtype=bool)
        wins[off_diag] += 0.5 * prior_draws
        total[off_diag] += prior_draws

    strength = np.ones(n, dtype=np.float64)
    w_i = wins.sum(axis=1)
    for _ in range(max_iter):
        denom_mat = strength[:, None] + strength[None, :]
        denom = (total / np.maximum(denom_mat, 1e-30)).sum(axis=1)
        new_strength = np.maximum(w_i / np.maximum(denom, 1e-30), 1e-12)
        new_strength /= np.exp(np.mean(np.log(new_strength)))
        if float(np.max(np.abs(np.log(new_strength) - np.log(strength)))) < tol:
            strength = new_strength
            break
        strength = new_strength

    log_s = np.log(strength)
    if anchor_ids:
        present = [idx[a] for a in anchor_ids if a in idx]
        offset = float(np.mean(log_s[present])) if present else float(np.mean(log_s))
    else:
        offset = float(np.mean(log_s))

    elos = anchor_mean_elo + ELO_SCALE * (log_s - offset)
    out = {}
    for p, i in idx.items():
        raw_games = float(sum(g for a, b, _, g in pair_results if a == p or b == p))
        raw_score = float(
            sum(sa for a, _, sa, _ in pair_results if a == p)
            + sum(g - sa for _, b, sa, g in pair_results if b == p)
        )
        out[p] = {
            "elo": round(float(elos[i]), 2),
            "logStrength": round(float(log_s[i] - offset), 6),
            "games": raw_games,
            "winRate": round(raw_score / raw_games, 4) if raw_games > 0 else None,
            "isAnchor": p in set(anchor_ids),
        }
    return out


def bootstrap_bradley_terry(
    pair_results: Sequence[Tuple[str, str, float, float]],
    *,
    anchor_ids: Sequence[str] = (),
    anchor_mean_elo: float = 1500.0,
    resamples: int = 200,
    seed: int = 20261203,
) -> Dict[str, dict]:
    """Compute point estimates and 95% bootstrap Elo intervals across pairwise match records."""
    base = fit_bradley_terry(pair_results, anchor_ids=anchor_ids, anchor_mean_elo=anchor_mean_elo)
    rng = np.random.default_rng(seed)
    samples: Dict[str, List[float]] = {p: [] for p in base}
    records = list(pair_results)
    for _ in range(max(1, int(resamples))):
        boot = []
        for a, b, sa, g in records:
            n_g = max(1, int(round(g)))
            # Jeffreys-smoothed probability prevents degenerate zero-width CIs on 100%/0% cells
            p_win = float(np.clip((sa + 0.5) / (g + 1.0), 1e-4, 1.0 - 1e-4))
            sim_sa = float(rng.binomial(n_g, p_win))
            boot.append((a, b, sim_sa, float(n_g)))
        fit = fit_bradley_terry(boot, anchor_ids=anchor_ids, anchor_mean_elo=anchor_mean_elo)
        for p, val in fit.items():
            samples[p].append(val["elo"])
    for p, vals in samples.items():
        lo, hi = np.percentile(vals, [2.5, 97.5])
        base[p]["ciLow95"] = round(float(lo), 2)
        base[p]["ciHigh95"] = round(float(hi), 2)
    return base


def main():
    p = argparse.ArgumentParser(description="Fit Bradley-Terry Elo ratings against a fixed 5-6 anchor panel")
    p.add_argument("--input", required=True, help="JSON file with {anchors: [...], matches: [{playerA, playerB, scoreA, games}, ...]}")
    p.add_argument("--output", required=True)
    p.add_argument("--verify-files", action="store_true")
    p.add_argument("--bootstrap", type=int, default=200)
    p.add_argument("--seed", type=int, default=20261203)
    args = p.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    anchors = payload.get("anchors", [])
    panel_meta = validate_anchor_panel(anchors, verify_files=args.verify_files)
    pair_results = [
        (str(m["playerA"]), str(m["playerB"]), float(m["scoreA"]), float(m["games"]))
        for m in payload["matches"]
    ]
    ratings = bootstrap_bradley_terry(
        pair_results,
        anchor_ids=panel_meta["anchors"],
        resamples=args.bootstrap,
        seed=args.seed,
    )
    report = {
        "schema": "omega-bradley-terry-v1",
        "panel": panel_meta,
        "ratings": ratings,
    }
    Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
