"""Frozen V9 paired acceptance, separate from training. Never call this to pick checkpoints.

python -m tools.reshadow_v9.acceptance --candidate C.pt --baseline B.pt --opponent frozen.pt \
  --seed 34101551 --training-seed 20261214 --out trial --decksearch-cmd "dotnet DeckSearch.dll"
Use a new seed/out directory per training seed. Retain the lock and all raw matched outcomes.
"""
from __future__ import annotations

import argparse
import hashlib
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import torch

from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint, split_decksearch_command
from .wave_client import SEED_SCHEDULE, run_v9_wave


def paired(rows, seed, n_boot=2000):
    """Row: (base score | None, new score | None, deck pair and starting seat).

    Bootstrap resolved *parents* within each stratum. Unknown outcomes get the
    sharp worst/best bound for that arm, not an automatic draw or two missing arms.
    """
    if not rows:
        return dict(parents=0, paired_change=None, ci95=None)
    by_cell=defaultdict(list)
    low=high=0.
    for b,n,cell in rows:
        low+=(0 if n is None else n)-(1 if b is None else b)
        high+=(1 if n is None else n)-(0 if b is None else b)
        if b is not None and n is not None:
            by_cell[cell].append(n-b)
    rng=np.random.default_rng(seed)
    draws=np.zeros(n_boot)
    resolved=up=down=0
    net=0.
    for v in by_cell.values():
        diffs=np.asarray(v,dtype=np.float64)
        net+=float(diffs.sum())
        resolved+=len(v)
        up+=int((diffs>0).sum())
        down+=int((diffs<0).sum())
        draws+=rng.choice(diffs,size=(n_boot,len(v)),replace=True).sum(axis=1)
    return dict(parents=len(rows),resolved=resolved,improved=up,worse=down,equal=resolved-up-down,
                unknown=len(rows)-resolved,net_points=net,paired_change=net/resolved if resolved else None,
                ci95=np.percentile(draws/resolved,[2.5,97.5]).tolist() if resolved else None,
                bounds=[low/len(rows),high/len(rows)],resolved_strata=len(by_cell))


def _matched_fusions(baseline, candidate):
    """Same deal and both-seat action history => identical available supply;
    consumed subsets can differ (their different costs often define the product).
    These are whole-policy outcomes, not a causal isolated-action estimate.
    """
    def choices(arm):
        out={}
        for point in arm["mechanism"]["multi_choices"]:
            key=point["prefix"]
            options=point["options"]
            if (key in out or len(key)!=64 or options!=sorted(set(options)) or len(options)<2
                    or not set(options)<=set(range(4)) or point["selected"] not in options):
                raise ValueError("invalid isolated fusion choice")
            out[key]=point
        return out
    left,right=choices(baseline),choices(candidate)
    matched=0
    for key,a in left.items():
        b=right.get(key)
        if b is None:
            continue
        if (a["turn"],a["options"])!=(b["turn"],b["options"]):
            raise ValueError("different artifact menu under identical deal and history")
        matched+=1
        if a["selected"]!=b["selected"]:
            return matched,(a["selected"],b["selected"])
    return matched,None


def _check_isolated_stats(wave,index):
    stats=json.loads((wave.out_dir/"isolated_eval_stats.json").read_text(encoding="utf-8-sig"))
    scores=[v["score"] for v in index.values() if v["score"] is not None]
    counts=dict(TotalGames=len(scores), UnknownGames=len(index)-len(scores),
                ScoreSum=sum(scores), Wins=scores.count(1), Draws=scores.count(.5))
    for d,label in ((4,"Hybrid"),(8,"Roach"),(12,"PureSpellboost"),(13,"Artifact")):
        items=[v["score"] for v in index.values() if v["deck"]==d]
        counts[label+"Games"]=len(items)
        counts[label+"Wins"]=items.count(1)
        counts[label+"Unknown"]=items.count(None)
    if any(stats.get(k)!=count for k,count in counts.items()):
        raise ValueError("isolated summary does not describe the same games")
    return stats


def report(waves, count, seed, *, allow_partial_grid=False):
    """Only the evaluator reads per-arm identities. Partial grids are for smoke tests only."""
    if len(waves)!=2 or count<1 or (count!=14*14*2*24 and not allow_partial_grid):
        raise ValueError("formal acceptance requires two complete 9,408-parent schedules")
    arms=[]
    original=None
    for wave in waves:
        proto=json.loads((wave.out_dir/"protocol.json").read_text(encoding="utf-8-sig"))
        if (proto.get("schedule")!=SEED_SCHEDULE or proto.get("seed_domain")!=3
                or proto["split"]!="eval" or proto["count"]!=count or proto["seed"]!=seed
                or wave.mode!=proto["mode"] or wave.mode not in ("natural","exit_curve")
                or proto["paired_students"] or wave.samples):
            raise ValueError("not a frozen evaluation schedule")
        if original is not None and proto != original:
            raise ValueError("mismatched evaluation conditions")
        original=proto
        f=json.loads((wave.out_dir/"isolated_arms.json").read_text(encoding="utf-8-sig"))
        if f["accepted_parent_prefix"]!=count or len(f["rows"])!=count or wave.cost["complete_prefix"]!=count:
            raise ValueError("incomplete frozen schedule")
        index={r["parent"]:r for r in f["rows"]}
        terminal={r["parent_id"]:r for r in wave.finished}
        if sorted(index)!=list(range(count)) or terminal.keys()!=index.keys() or len(wave.finished)!=count:
            raise ValueError("missing or duplicate natural parent")
        expected_role=5 if wave.mode=="natural" else 1
        ordered=[]
        for p in range(count):
            row,finish=index[p],terminal[p]
            grid=(row["deck"]*14+row["other"])*2+row["first"]
            if (not 0<=row["deck"]<14 or not 0<=row["other"]<14 or row["first"] not in (0,1)
                    or grid!=p%392 or row["matchup"] not in ("train","val","blind_test")):
                raise ValueError("wrong grid or starting player")
            score=finish["score"]
            if (row["role"]!=expected_role or finish["arm_role"]!=expected_role or finish["owner_seat"]!=0
                    or finish["steps"]!=row["stopStep"] or row["score"] not in (None,0.,.5,1.)
                    or row["score"]!=(None if np.isnan(score) else score)):
                raise ValueError("isolated outcome differs from the live wave")
            digest=row["opening_sha256"]
            if len(digest)!=64 or len(bytes.fromhex(digest))!=32:
                raise ValueError("bad opening commitment")
            ordered.append(digest)
        commitment=hashlib.sha256("".join(ordered).encode("ascii")).hexdigest().upper()
        if len(set(ordered))!=count or commitment!=wave.cost["openings_sha256"]:
            raise ValueError("duplicate or mismatched opening commitment")
        arms.append(index)
    all_rows=[]; held=[]; decks=defaultdict(list)
    decision_pairs=matched_parents=0
    changed=[]; switches=defaultdict(int)
    for p in range(count):
        b,n=arms[0][p],arms[1][p]
        if any(b[k]!=n[k] for k in ("deck","other","first","matchup","parent","opening_sha256")):
            raise ValueError("unmatched opening")
        row=(b["score"],n["score"],(b["deck"],b["other"],b["first"]))
        all_rows.append(row)
        if b["matchup"]=="blind_test": held.append(row)
        decks[b["deck"]].append(row)
        if b["deck"]==13:
            matches,switch=_matched_fusions(b,n)
            decision_pairs+=matches
            matched_parents+=int(matches>0)
            if switch:
                switches[f"{switch[0]}->{switch[1]}"]+=1
                changed.append(row)
    return dict(openings_sha256=commitment, all_grid=paired(all_rows,seed), held_out_pairs=paired(held,seed),
                by_deck={f"{d:02d}":paired(rs,seed) for d,rs in decks.items()},
                cost=[w.cost for w in waves],
                artifact_choices=dict(artifact_parents=len(decks.get(13,[])), matched_parents=matched_parents,
                    same_prefix_decisions=decision_pairs, first_product_switch=dict(switches),
                    switch_parent_policy_outcomes=paired(changed,seed), same_continuation=False),
                isolated_statistics=[_check_isolated_stats(w,rows) for w,rows in zip(waves,arms)])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ["candidate","baseline","opponent","decksearch-cmd","out"]:
        p.add_argument("--"+k,required=True)
    p.add_argument("--training-seed",type=int,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--lanes",type=int,default=64)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--solver-budget",type=int,default=160)
    p.add_argument("--teacher-prefix",type=int,default=4)
    p.add_argument("--device",default="cuda")
    p.add_argument("--roster-dir",default="")
    args=p.parse_args()
    if (not 0<=args.seed<2**31 or abs(args.seed-args.training_seed)<1000000
            or not 1<=args.teacher_prefix<9999 or args.solver_budget<1):
        raise ValueError("reserve an independent seed range, positive search/prefix budgets")
    dev=torch.device(args.device)
    nets={k:load_checkpoint(Path(getattr(args,k)),dev)[0].eval() for k in ["baseline","candidate","opponent"]}
    out=Path(args.out)
    out.mkdir(exist_ok=False,parents=True)
    count=14*14*2*24
    lock = dict(parents=count,seed=args.seed,training_seed=args.training_seed, schedule=SEED_SCHEDULE,
                weights={k:weights_sha256(n) for k,n in nets.items()},
                budget=args.solver_budget,prefix=args.teacher_prefix,
                repetitions_per_cell=24,rule_formats={k:v.cfg.rule_format for k,v in nets.items()})
    (out/"freeze.json").write_text(json.dumps(lock,indent=2),encoding="utf-8")
    conditions={
        "bare":dict(mode="natural",solver_budget=0),
        "same_mulligan_control":dict(mode="natural",solver_budget=0,common_mulligan=True),
        "fixed_search":dict(mode="natural",solver_budget=args.solver_budget,budget_search=True),
        "teacher_prefix":dict(mode="exit_curve",solver_budget=args.solver_budget,k_schedule=str(args.teacher_prefix)),
    }
    suites={}
    contract=None
    for label,settings in conditions.items():
        waves=[]
        for side in ("baseline","candidate"):
            wave,_=run_v9_wave(split_decksearch_command(args.decksearch_cmd),out/label/side,nets[side],dev,
                               opponent_model=nets["opponent"],split="eval",seed=args.seed,count=count,
                               lanes=args.lanes,workers=args.workers,roster_dir=args.roster_dir,
                               record_natural_steps=False,**settings)
            protocol=json.loads((wave.out_dir/"protocol.json").read_text(encoding="utf-8-sig"))
            identity=tuple(protocol[k] for k in ("binary","graph_sha256","rule_tree_sha256","roster_sha256","seed"))
            if contract is not None and contract!=identity:
                raise ValueError("engine / rule / roster or seed changed during acceptance")
            contract=identity
            waves.append(wave)
        suites[label]=report(waves,count,args.seed)
        if suites["bare"]["openings_sha256"]!=suites[label]["openings_sha256"]:
            raise ValueError("evaluation controls changed the original deals")
        (out/(label+".json")).write_text(json.dumps(suites[label],indent=2,allow_nan=False),encoding="utf-8")
    (out/"summary.json").write_text(json.dumps(suites,indent=2,allow_nan=False),encoding="utf-8")


if __name__=="__main__":
    main()
