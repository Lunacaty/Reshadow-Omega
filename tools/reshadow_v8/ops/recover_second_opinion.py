"""Recover only the pre-existing 4352 R73 game results after the optional-null ledger issue."""
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
from wave import sha,save
from transaction_overlay import finalize
def read(p):return json.loads(p.read_bytes())
def seal():
    home=Path.cwd()
    job=home/"jobs/e406"
    root=Path("/dev/shm")/home.name/"e406"
    p=read(root/"protocol.json")
    if not (home.name=="reshadow_v8_20261212" and read(job/"result.code")==1 and
            (job/"run.log").read_text().strip().endswith("KeyError: 'margin_check'") and
            p["driver"]==sha(job/"transaction_overlay.py")=="9a08da12cadb12939b256af2f9b168bbf74c9fc586dd36009fb0085cbb6fca1f" and
            p["engine"]==sha(home/"release/r73/bin/DeckSearch.dll")=="f7a56e8f61d98fbb87251306bd99836bbe207f6d6a40458403d5ea68c59602ab" and
            p["version"]=="adaptive-margin-73" and p["split"]=="train" and p["seed"]==209455231 and
            p["assignment"]==sha(root/"assignment.json")=="6cde66fe4bdb4074041d6cc63d25fed4a3cb0eedd737d125e9c4df006b8e4cf7" and
            not any((root/q).exists() for q in ("summary.json","second_opinion.npy","opportunities.npz")) and
            not (job/"receipt-recovered.json").exists()):
        raise ValueError("wrong interrupted run")
    n=p["count"]
    score=read(job/"public.json")
    timing=read(root/"arena/timing.json")
    if not n==2176 or score["roots"]!=score["requested"] or score["roots"]!=2*n or timing["games"]!=2*n or timing["unknown"]:
        raise ValueError("incomplete cohort")
    rows=list(map(json.loads,(root/"arena/games.jsonl").open()))
    if sorted(r["id"] for r in rows)!=list(range(2*n)):
        raise ValueError("missing result")
    games=np.asarray([[r["id"],r["winner"]] for r in sorted(rows,key=lambda x:x["id"])])
    open_hands=np.load(root/"moves.npz",allow_pickle=False)["openings"]
    plan=np.load(root/"navigation.npz",allow_pickle=False)["both"]
    log=plan[plan[:,2]!=plan[:,3],:4].astype(np.int32)
    c=SimpleNamespace(mode="collect",seed=p["seed"],count=n,budget=p["solver"],generation=p["generation"],extended_confirmation=True)
    result=finalize(c,root,open_hands,log,games,timing)
    proof=dict(code=0,previous_code=1,reason="null margin omitted when zero calls",replayed=0,
        sha=sha(root/"summary.json"),receipt=result["receipt"],next=sha(__file__),
        log=sha(job/"run.log"),protocol=sha(root/"protocol.json"),selection=sha(root/"navigation.npz"))
    save(job/"receipt-recovered.json",proof)
    print(proof)
if __name__=="__main__":seal()
