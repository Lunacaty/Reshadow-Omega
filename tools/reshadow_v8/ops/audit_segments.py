"""Summarize sealed matched training results without loading weights or replaying games."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import tarfile

import numpy as np


def summarize(paths):
    counts = defaultdict(Counter)
    outcomes = []
    generations = set()
    for path in paths:
        with tarfile.open(path) as archive:
            for member in archive.getnames():
                if not member.endswith("/v8_progress.jsonl"):
                    continue
                for line in archive.extractfile(member):
                    m = json.loads(line)
                    g, seed = m["generation"], m["source_seed"]
                    if g in generations or not m["protocol"].get("segments"):
                        raise ValueError("duplicate generation or unrelated experiment")
                    generations.add(g)
                    raw = archive.extractfile(member.split("/")[0] + f"/league_{g:03}/games.jsonl").read()
                    if hashlib.sha256(raw).hexdigest() != m["train_receipt"]:
                        raise ValueError("game receipt mismatch")
                    games = sorted(map(json.loads, raw.splitlines()), key=lambda game: game["id"])
                    roots = len(games)//2
                    if len(games) != m["accounting"]["games"] or roots % 272:
                        raise ValueError("incomplete training grid")
                    rng = np.random.default_rng(seed+872612)
                    seats = (np.arange(roots)//272 + seed + rng.permutation(272)[np.arange(roots)%272])%2
                    rng = np.random.default_rng(seed+293743)
                    starts = rng.integers(1,7,roots)
                    durations = rng.integers(2,5,roots)
                    persistent = rng.permutation(roots)%2 == 0
                    before = len(outcomes)
                    for i, seat in enumerate(seats):
                        a, b = games[2*i:2*i+2]
                        if (a["arm"], b["arm"]) != (0,1) or any(a[k]!=b[k] for k in
                                ("i","first","deck0","deck1","shuffle")):
                            raise ValueError("mismatched pair")
                        deck = a[f"deck{seat}"]
                        kind = "persistent" if persistent[i] else "redraw"
                        def score(w):
                            return 0 if w==-2 else (1 if w==seat else -1)
                        delta = score(b["winner"])-score(a["winner"])
                        label = "unknown" if not (a["known"] and b["known"]) else {
                            2:"rescued",1:"improved",0:"same",-1:"worse",-2:"lost"}[delta]
                        for key in ("all",kind,f"deck/{deck}"):
                            counts[key][label] += 1
                        if label not in ("unknown","same"):
                            outcomes.append(dict(generation=g, pair=i, seat=int(seat), deck=deck,
                                start=int(starts[i]), turns=int(durations[i]), mode=kind, result=label))
                    if len(outcomes)-before != m["metrics"]["pairs"]:
                        raise ValueError("outcome-changing pair count mismatch")
    return dict(generations=sorted(generations), counts=counts, changed=outcomes)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("archives",type=Path,nargs="+")
    args=p.parse_args()
    result=summarize(args.archives)
    args.out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    for key in ("all","persistent","redraw","deck/8","deck/12","deck/13"):
        print(key,dict(result["counts"][key]))
