"""Audit local Stage 5 learner summaries. This tool never loads checkpoint code.

Rows are counted at training-page heads, not all trajectory frames. Nothing in
these metrics authenticates the producer, the opponents, or the starting model.
"""
import argparse
import json
import math
import re
from pathlib import Path

SOURCE_KEYS = {"unspecified", "teacher", "dagger", "tacticalDrill", "policyPrior",
               "search", "sampledLethal", "publicTransition"}
EXPERT = {"teacher", "dagger", "tacticalDrill"}
METRIC = re.compile(r"stage5_gen([1-9][0-9]*)_metrics\.json\Z")


def audit(data):
    issues, evidence = [], []
    if not isinstance(data, dict):
        raise ValueError("metrics root is not an object")
    counts = data.get("labelSources")
    if not isinstance(counts, dict) or set(counts) != SOURCE_KEYS:
        raise ValueError("missing or unrecognized labelSources schema")
    for k, v in counts.items():
        if type(v) is not int or v < 0:
            raise ValueError(f"invalid count: labelSources.{k}")
    if sum(counts.values()) == 0:
        raise ValueError("empty label histogram")
    for k in ("replayBcTrainRows", "replayedBcRows", "counterfactualTrainRows"):
        if type(data.get(k)) is not int or data[k] < 0:
            raise ValueError(f"missing or invalid {k}")
    frac = data.get("replayBcFraction")
    if type(frac) not in (float, int) or not math.isfinite(frac) or not 0 <= frac < 1:
        raise ValueError("missing or invalid replayBcFraction")
    if any(counts[k] for k in EXPERT):
        evidence.append("teacher/dagger/drill labels present in training pages")
    if data["replayedBcRows"]:
        evidence.append("behavior-cloning rows replayed")
    if counts["unspecified"]:
        issues.append("unattributed training pages")
    if frac or data["replayBcTrainRows"]:
        issues.append("behavior-cloning replay configured or rows available")
    if data["counterfactualTrainRows"]:
        issues.append("counterfactual input requires a separate provenance audit")
    return dict(pageHeadLabels=counts, replayedBcRows=data["replayedBcRows"],
                replayBcFraction=frac, replayBcTrainRows=data["replayBcTrainRows"],
                counterfactualTrainRows=data["counterfactualTrainRows"],
                rowEvidence=("expert-or-bc-observed" if evidence else
                             "incomplete" if issues else "no-explicit-expert-or-bc-observed"),
                findings=evidence + issues)


def run(path):
    path = Path(path)
    if path.is_file():
        paths = [path]
    elif path.is_dir():
        paths = sorted((p for p in path.iterdir() if p.is_file() and METRIC.fullmatch(p.name)),
                       key=lambda p: int(METRIC.fullmatch(p.name)[1]))
    else:
        raise ValueError("no such metrics file or run directory")
    if not paths:
        raise ValueError("no Stage 5 metrics files in run directory")
    records = []
    for p in paths:
        try:
            record = audit(json.loads(p.read_text(encoding="utf-8-sig")))
        except (ValueError, OSError) as ex:
            record = dict(rowEvidence="unreadable-or-unsupported", findings=[str(ex)])
        records.append(dict(file=p.name, **record))
    observed = any(r["rowEvidence"] == "expert-or-bc-observed" for r in records)
    return dict(scope="supplied metrics only; not the full run or its ancestry",
                strictSelfPlay="conflicting-evidence" if observed else "not-certified",
                ancestry="not-authenticated-by-learner-metrics",
                opponents="not-recorded-in-learner-metrics",
                humanGameRecords="not-determined-by-learner-metrics", records=records)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", help="learner metrics JSON or directory of stage5_genN_metrics.json files")
    p.add_argument("--require-pure", action="store_true",
                   help="exit nonzero unless strict self-play is verified; metrics alone never suffice")
    args = p.parse_args(argv)
    try:
        result = run(args.path)
    except (OSError, ValueError) as ex:
        print(json.dumps(dict(strictSelfPlay="not-certified", error=str(ex))))
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    if any(r["rowEvidence"] == "unreadable-or-unsupported" for r in result["records"]):
        return 2
    return 1 if args.require_pure else 0


if __name__ == "__main__":
    raise SystemExit(main())