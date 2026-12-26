"""Accept the local V6 first-cycle receipts only after the independent zero-search smoke."""
import argparse
import itertools
import json
import math
from pathlib import Path

from compose_v6_first_cycle import accept_a, b_evidence, need, path, pin, publish_once, read
from run_v6_research import CLEAN_GENESIS, CLEAN_PINS, CLEAN_RUN, sha256_file

EXPECTED_HOLDOUT = tuple(itertools.product((2026120951, 2026120952), range(2), range(2), range(2)))

def verify_cycle():
    apt, apin, a = accept_a()
    bp, seeds = b_evidence()
    cp = CLEAN_RUN / "compose-receipt.json"
    c = read(cp)
    need(c["schema"] == "reshadow-v6-compose/v1" and c["aBaseSha256"] == apin
         and c["bEvidenceSha256"] == bp and c["bSeeds"] == seeds, "composition receipts differ")
    trace = c["c"]
    need(c["status"] == "trained-candidate-needs-independent-evaluation"
         and trace["formalRoot"] is True and trace["heldoutInputs"] == 0 and trace["checkpointWritten"] is True
         and trace["optimizerSteps"] == 1 and trace["usableTargets"] > 0, "no admitted, trained C result")
    candidate = CLEAN_RUN / "c"
    step = read(candidate / "step.json")
    need(step == trace["step"] and step["baseSha256"] == apin
         and step["auxiliarySteps"] == 1 and step["checkpointRoundtrip"] is True, "invalid C training step")
    need(step["gradientNorm"] > 0 and math.isfinite(step["gradientNorm"])
         and step["lossAfter"] < step["lossBefore"]
         and all(after > before for before, after in zip(step["logOddsBefore"], step["logOddsAfter"], strict=True)),
         "C update did not move verified preference")
    candidate_pt = pin(candidate/"candidate.pt", c["candidatePtSha256"])
    candidate_rn = pin(candidate/"candidate.rnet", c["candidateRnetSha256"])
    need(candidate_pt == step["candidatePtSha256"] and candidate_rn == step["candidateRnetSha256"], "inconsistent model export")
    import torch
    load = lambda p: torch.load(path(p), weights_only=True, map_location="cpu")
    reference = load(CLEAN_GENESIS/"genesis.pt")
    intermediate = load(apt)
    final = load(candidate/"candidate.pt")
    need(reference.keys() == intermediate.keys() == final.keys(), "model key drift in first cycle")
    delta = lambda left, right: {k for k in left if not torch.equal(left[k], right[k])}
    adelta = {"act_in_norm.weight"}
    cdelta = {"pol_hid.bias", "pol_hid.weight", "pol_out.bias", "pol_out.weight"}
    need(delta(reference, intermediate) == adelta and delta(intermediate, final) == cdelta
         and delta(reference, final) == adelta | cdelta, "A or C update was not preserved in final weights")
    hf = CLEAN_RUN / "holdout-zero-16.jsonl"
    holdout = [json.loads(s) for s in path(hf).read_text(encoding="utf-8").splitlines()]
    keys = [tuple(r[k] for k in ("seed", "deckOrder", "first", "seatSwap")) for r in holdout]
    need(tuple(sorted(keys)) == EXPECTED_HOLDOUT, "holdout is incomplete, duplicated or foreign")
    for row in holdout:
        need(row["schema"] == "reshadow-v6-independent-zero/v1" and row["nonTraining"] is True
             and row["modelSimulations"] == 0 and row["candidateSha"] == candidate_rn
             and row["opponentSha"] == CLEAN_PINS["genesis.rnet"] and row["winner"] in (0,1,-2),
             "holdout mode/model/outcome differs")
    wins = sum(r["winner"] == r["seatSwap"] for r in holdout)
    draws = sum(r["winner"] == -2 for r in holdout)
    by_deck = {}
    for r in holdout:
        s = r["seatSwap"]
        d = r["decks"][s]
        stats = by_deck.setdefault(d, {"games":0,"wins":0,"draws":0,"betaPlayed":0,"omegaPlayed":0,"firstRoachCombo":[]})
        stats["games"] += 1
        stats["wins"] += r["winner"] == s
        stats["draws"] += r["winner"] == -2
        for k in ("betaPlayed", "omegaPlayed"):
            stats[k] += r["stats"][s][k]
        fact = r["stats"][s]["firstRoachCombo"]
        if fact is not None:
            stats["firstRoachCombo"].append(fact)
    return dict(schema="reshadow-v6-cycle-validation/v1", stage="first-local-cycle",
        composedCandidateVerified=True, newRandomRoot=True, trainingLineage=a,
        composeReceiptSha256=sha256_file(path(cp)), holdoutSha256=sha256_file(path(hf)),
        changedKeysSinceGenesis=sorted(adelta | cdelta), candidatePtSha256=candidate_pt,
        candidateRnetSha256=candidate_rn, replayTargets=trace["usableTargets"],
        holdout={"games":len(holdout),"wins":wins,"draws":draws,"losses":len(holdout)-wins-draws,
                 "independentSeedCount":2,"searchBudget":0,"forTraining":False,"candidateByDeck":by_deck},
        assertion="The first training cycle works. No skill or release claim.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seal", action="store_true")
    args=parser.parse_args()
    value=verify_cycle()
    if args.seal:
        digest=publish_once(CLEAN_RUN/"cycle-completed.json",value,reuse_exact=True)
        print(json.dumps({"receiptSha256":digest,**value}, ensure_ascii=False,sort_keys=True))
    else:
        print(json.dumps(value,ensure_ascii=False,sort_keys=True))

if __name__ == "__main__":
    main()
