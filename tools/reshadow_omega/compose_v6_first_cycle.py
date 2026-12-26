"""Compose the strict V6-A update with V6-B's eligible autonomous replays.

No fallback to a legacy checkpoint or fabricated target. With no eligible pair,
writes only a run result and makes no V6-C candidate.
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

from run_v6_research import CLEAN_GENESIS, CLEAN_PINS, CLEAN_RUN, ROOT, clean_plan_bytes, in_root, sha256_file

PLAN_HASH = "8c5ca87a665ebe7262a61f5c22b5566bf691dc7e81972b340849b01124beab6d"
PROJECTION = "1aaa99d216d4dc2be099d446fe11a6ac3fc347324216c7662300919b911b26f6"
TOOL = Path("tools/reshadow_omega")
A = CLEAN_RUN / "a"
B = CLEAN_RUN / "b/train-pairs.jsonl"
C = CLEAN_RUN / "c"
A_SEEDS = [2026120905, 2026120906]
B_SEEDS = set(range(2026120911, 2026120925))

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def path(relative):
    return in_root(ROOT, relative)

def read(relative):
    return json.loads(path(relative).read_text(encoding="utf-8-sig"))

def pin(relative, expected):
    actual = sha256_file(path(relative))
    need(actual == expected, f"digest mismatch: {relative.as_posix()}")
    return actual

def publish_once(relative, payload, *, reuse_exact=False):
    data = (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    out = path(relative)
    try:
        with out.open("xb") as f:
            f.write(data)
    except FileExistsError:
        if not reuse_exact or out.read_bytes() != data:
            raise
    return hashlib.sha256(data).hexdigest()

def accept_a():
    receipt = A / "update/receipt.json"
    r = read(receipt)
    i = r["inputs"]
    need(r["schema"] == "v6a-train-smoke.v1" and r["optimizerSteps"] == 1
         and type(r["optimizerSteps"]) is int and r["seeds"] == A_SEEDS and r["episodes"] == 2
         and r["deployed"] is False and r["skillClaim"] is False, "unexpected A run receipt")
    need(i["base"] == CLEAN_PINS["genesis.pt"] and i["nativeActor"] == CLEAN_PINS["genesis.rnet"]
         and i["bank"] == CLEAN_PINS["genesis_ast_bank.json"], "A is not descended from the new random root")
    need(i["projectionProducer"] == PROJECTION
         and i["projectionSchema"] == "reshadow.v6a.strict_public_action_capture.v1", "unapproved A observation projection")
    pin(TOOL / "v6a_capture_strict.ps1", PROJECTION)
    pin(TOOL / "v6a_train_once.py", i["trainer"])
    pin(A / "fresh-public.jsonl", i["capture"])
    source = [json.loads(line) for line in path(A / "fresh-public.jsonl").read_text(encoding="utf-8-sig").splitlines()]
    need([x["seed"] for x in source] == A_SEEDS and all(
        x["schema"] == i["projectionSchema"] and x["complete"] is True
        and x["actorSha"].lower() == CLEAN_PINS["genesis.rnet"]
        and x["actor"] == "native-v5-strict-public-softmax-temp1-both-seats"
        for x in source), "unexpected A capture lineage")
    resolved = sum(x["status"] in ("resolved", "terminal") for g in source for x in g["rows"])
    need(r["sampledRows"] == resolved > 0 and r["categorical"]["changed"]
         and 0 <= r["nativeParityMaxAbs"] < .003
         and set(r["gradientNorm"]) == {"trunk", "scalar", "categorical"}
         and all(math.isfinite(n) and n > 0 for n in r["gradientNorm"].values()), "A update was not verified")
    need(set(r["changedBaseKeys"]) == {"act_in_norm.weight"}, "unexpected A tensor update")
    model = A / "update/v6a_base.pt"
    model_pin = pin(model, r["baseOutput"])
    need(model_pin != CLEAN_PINS["genesis.pt"], "A model is unchanged")
    pin(A / "update/v6a_head.pt", r["auxOutput"])
    proof = {"schema": "reshadow-v6c-admitted-parent/v1",
             "genesisPtSha256": CLEAN_PINS["genesis.pt"], "basePtSha256": model_pin,
             "bankSha256": CLEAN_PINS["genesis_ast_bank.json"], "source": "autonomous-selfplay",
             "heldoutInputs": 0, "trainSeeds": A_SEEDS,
             "aReceiptSha256": sha256_file(path(receipt)), "aCaptureSha256": i["capture"]}
    return model, model_pin, proof

def b_evidence():
    src = path(B)
    need(0 < src.stat().st_size < 48_000_000, "missing or unbounded B transport")
    samples = [json.loads(line) for line in src.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    need(0 < len(samples) <= 28, "missing or unbounded B sample count")
    groups = collections.defaultdict(list)
    exclusions = set()
    for row in samples:
        seed = row["episodeSeed"]
        need(type(seed) is int and seed in B_SEEDS and row["split"] == "train", "foreign B seed")
        if row["schema"] == "reshadow-v6b-exclusion/v1":
            need(seed not in exclusions and row["error"] == "no eligible natural root", "invalid B exclusion")
            exclusions.add(seed)
            continue
        need(row["schema"] == "reshadow-v6b-pair/v1" and row["source"] == "autonomous-selfplay"
             and row["rnetSha256"].lower() == CLEAN_PINS["genesis.rnet"]
             and row["observationContract"] == row["behaviorProjection"] == "reshadow.v6a.strict_public_action_capture.v1"
             and row["hiddenPerturbationInvariant"] is True,
             "foreign B source/projection or no hidden-world perturbation check")
        obs = row["rootObservation"]
        need(not any(obs["own_bag"]) and not any(obs["opp_bag"]), "B deck bag should be masked")
        groups[seed].append(row)
    need(not exclusions.intersection(groups) and exclusions | groups.keys() == B_SEEDS,
         "B evidence must cover all 14 registered train seeds without cherry-picking")
    for rows in groups.values():
        need(len(rows) == 2 and len({x["rolloutRngSeed"] for x in rows}) == 2,
             "required two independent continuations for each B root")
        x, y = rows
        for k in ("worldSeed", "rootVisibleHash", "rootLegalHash", "rootLegalKeys", "rootObservation"):
            need(x[k] == y[k], f"mismatched B pair: {k}")
        for side in ("candidate", "control"):
            need(x[side]["rootActionIndex"] == y[side]["rootActionIndex"]
                 and x[side]["plan"] == y[side]["plan"], f"different route: {side}")
    return sha256_file(src), sorted(exclusions | groups.keys())

def main():
    need(path(CLEAN_RUN / "plan.json").read_bytes() == clean_plan_bytes(ROOT), "V6 plan differs")
    pin(CLEAN_RUN / "plan.json", PLAN_HASH)
    model_path, base_pin, proof = accept_a()
    bp, seeds = b_evidence()
    receipt = CLEAN_RUN / "a-admitted-for-c.json"
    need(not path(C).exists() and not path(CLEAN_RUN / "compose-receipt.json").exists(), "C run already exists; do not update again")
    rp = publish_once(receipt, proof, reuse_exact=True)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OMEGA_", "PYTHONPATH", "CUDA_"))}
    env.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               CUDA_VISIBLE_DEVICES="-1", PYTHONDONTWRITEBYTECODE="1")
    command = [sys.executable, "-B", str(path(TOOL / "v6_c_reanalysis.py")),
              "--evidence", str(path(B)), "--expected-evidence-sha256", bp,
              "--behavior-rnet", str(path(CLEAN_GENESIS / "genesis.rnet")),
              "--expected-behavior-sha256", CLEAN_PINS["genesis.rnet"],
              "--base-checkpoint", str(path(model_path)), "--expected-base-sha256", base_pin,
              "--base-lineage-receipt", str(path(receipt)), "--expected-lineage-sha256", rp,
              "--bank", str(path(CLEAN_GENESIS / "genesis_ast_bank.json")),
              "--expected-bank-sha256", CLEAN_PINS["genesis_ast_bank.json"],
              "--architecture-manifest", str(path(CLEAN_GENESIS / "manifest.json")),
              "--output", str(path(C))]
    p = subprocess.run(command, cwd=ROOT, env=env, encoding="utf-8", capture_output=True, timeout=150, check=False)
    need(p.returncode == 0, f"C process failed: {p.stderr[-3000:]}")
    c = json.loads(p.stdout.splitlines()[-1])
    need(c["schema"] == "reshadow-v6c-reanalysis/v1" and c["formalRoot"] is True
         and c["heldoutInputs"] == 0 and c["evidenceSha256"] == bp
         and c["behaviorSha256"] == CLEAN_PINS["genesis.rnet"]
         and c["trainSeeds"] == sorted(seeds), "inconsistent C receipt")
    if c["usableTargets"]:
        need(c["optimizerSteps"] == 1 and c["checkpointWritten"] is True, "C did not update")
        pt = sha256_file(path(C / "candidate.pt"))
        rn = sha256_file(path(C / "candidate.rnet"))
        need(pt not in (base_pin, CLEAN_PINS["genesis.pt"]) and rn != CLEAN_PINS["genesis.rnet"], "V6 candidate is unchanged")
        result = {"status": "trained-candidate-needs-independent-evaluation", "candidatePtSha256": pt,
                  "candidateRnetSha256": rn}
    else:
        need(c["optimizerSteps"] == 0 and c["checkpointWritten"] is False and not path(C).exists(),
             "C trained despite lack of a verified target")
        result = {"status": "no-eligible-counterfactual-target-no-candidate"}
    result.update(schema="reshadow-v6-compose/v1", planSha256=PLAN_HASH, aAdmittedSha256=rp, aBaseSha256=base_pin,
                  bEvidenceSha256=bp, bSeeds=sorted(seeds), c=c, validationPlayed=False)
    digest = publish_once(CLEAN_RUN / "compose-receipt.json", result)
    print(json.dumps({"sha256": digest, **result}, ensure_ascii=False, sort_keys=True))
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(f"V6 isolation gate refused: {exc}", file=sys.stderr)
        raise SystemExit(2)
