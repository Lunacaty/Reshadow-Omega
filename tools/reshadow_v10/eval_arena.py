"""Fixed-start arena: paired V10 candidate and strict 30/G3-compatible V9 control with symmetric opponent beliefs."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

import numpy as np
import torch

from tools.reshadow_v9.schema import V9FeatureSpec

from .client import V10Client, load_model_export, resolve_transport
from .model import V10_CHECKPOINT_FORMAT, V10Model, V10ModelConfig
from .ppo_train import distribution_for, load_baseline


def load_candidate(path, device):
    ck = torch.load(path, map_location="cpu", weights_only=True)
    if ck.get("format") != V10_CHECKPOINT_FORMAT or ck.get("spec") != asdict(V9FeatureSpec()):
        raise ValueError("candidate checkpoint format or V10 observation layout mismatch")
    model = V10Model(cfg=V10ModelConfig(**ck["cfg"]), spec=V9FeatureSpec(**ck["spec"])).to(device)
    model.load_state_dict(ck["model"], strict=True)
    model.invalidate_rule_cache()
    return model.eval()


@torch.no_grad()
def arena(client, models, graph, starts, device, *, ticks, policy_seed=0, deterministic=True):
    # Two lanes for each predeclared (cell, seed), with candidate seat inverted.
    initial = client.frames
    first = [int(f["episode"]) for f in initial]
    results = [None] * len(initial)
    gens = (
        None
        if deterministic
        else [
            torch.Generator(device=device).manual_seed(policy_seed + i // 2 * 2 + i % 2)
            for i in range(len(initial))
        ]
    )
    for _ in range(ticks):
        fs = client.frames
        choices = np.full(len(fs), -1, dtype=np.int32)
        for side, model in enumerate(models):
            ids = [i for i, f in enumerate(fs) if f["options"] and ((f["seat"] == i % 2) == (side == 0))]
            if ids:
                lp, _, _ = distribution_for(model, graph, [fs[i] for i in ids], device, cache=True)
                for i, dist in zip(ids, lp):
                    if not torch.isfinite(dist).all():
                        raise FloatingPointError("non-finite arena policy")
                    if deterministic:
                        choices[i] = int(torch.argmax(dist).item())
                    else:
                        choices[i] = int(torch.multinomial(dist.exp(), 1, generator=gens[i]).item())
        ns = client.step(choices)
        for i, f in enumerate(ns):
            if results[i] is None and int(f["episode"]) != first[i]:
                w = int(f["outcome"])
                results[i] = (0.5 if w == -1 else float(w == i % 2)) if w in (-1, 0, 1) else "invalid"
        if all(x is not None for x in results):
            break
    return only_first(starts, results, deterministic=deterministic)


def only_first(starts, results, *, deterministic=True):
    pairs = [
        {
            "cell": int(cell),
            "seed": int(seed),
            "candidate_seat0": results[2 * i],
            "candidate_seat1": results[2 * i + 1],
        }
        for i, (cell, seed) in enumerate(starts)
    ]
    valid = [v for v in results if isinstance(v, float)]
    paired = [r for r in pairs if all(isinstance(r[k], float) for k in ("candidate_seat0", "candidate_seat1"))]
    return {
        "decoding": "argmax" if deterministic else "stochastic",
        "candidate_score": sum(valid),
        "valid_games": len(valid),
        "planned_games": len(results),
        "invalid_games": sum(x == "invalid" for x in results),
        "unknown_games": sum(x is None for x in results),
        "complete_pairs": len(paired),
        "pairs": pairs,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dll", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--baseline", required=True, help="Exact authorized 30/G3 checkpoint")
    p.add_argument("--starts", required=True, help="Frozen JSON list of distinct [cell, seed] pairs")
    p.add_argument("--policy-seed", type=int, default=0)
    p.add_argument("--stochastic", action="store_true", help="Sample from policy instead of zero-search deterministic argmax")
    p.add_argument("--out", required=True)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--transport", choices=("auto", "shm", "pipe"), default="auto")
    p.add_argument("--ticks", type=int, default=512)
    p.add_argument("--pairs-per-wave", type=int, default=4)
    a = p.parse_args()
    deterministic = not a.stochastic
    starts = [tuple(map(int, x)) for x in json.loads(Path(a.starts).read_text(encoding="utf-8"))]
    if not starts or len(starts) != len(set(starts)) or a.pairs_per_wave < 1:
        raise ValueError("need distinct frozen natural roots and positive wave size")
    transport = resolve_transport(a.transport)
    graph = load_model_export(a.dll, a.device)
    models = load_candidate(a.candidate, a.device), load_baseline(a.baseline, a.device)
    results = []
    for j in range(0, len(starts), a.pairs_per_wave):
        subset = starts[j : j + a.pairs_per_wave]
        # legacySeat = 1 - seat gives V9 baseline full native menu while V10 candidate gets incremental AR;
        # both seats symmetrically receive opponent_prior[15] and AppendOppMetaPosterior.
        paired = [(cell, seed, 1 - seat) for cell, seed in subset for seat in range(2)]
        with V10Client(a.dll, len(paired), matchups=paired, transport=transport) as client:
            wave = arena(
                client,
                models,
                graph,
                subset,
                a.device,
                ticks=a.ticks,
                policy_seed=a.policy_seed + 2 * j,
                deterministic=deterministic,
            )
        for row in wave["pairs"]:
            results.extend((row["candidate_seat0"], row["candidate_seat1"]))
    Path(a.out).write_text(json.dumps(only_first(starts, results, deterministic=deterministic), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

