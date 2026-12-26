"""Seal the already played R75 matched score only. Do not reconstruct features.
Failure to retain a private feature buffer is never an excuse to double-count
a game's terminal outcome, or to let a baseline row enter a training epoch.
"""
from pathlib import Path
from types import SimpleNamespace
import json,numpy as np
from wave import sha,save
from open_league import ci
def read(p):return json.loads(p.read_bytes())
def run():
    home=Path.cwd();job=home/"jobs/e409";root=Path("/dev/shm")/home.name/"e409"
    d=read(root/"protocol.json")
    if (home.name!="reshadow_v8_20261212" or read(job/"result.code")!=1
        or not (job/"run.log").read_text().strip().endswith("ValueError: broken pre-action sequence")
        or d["driver"]!=sha(job/"direct_lesson.py")
        or d["driver"]!="e137286a48841d2186293b4a1d80dab8a7afb48e7dced1be062e1b1a25c92b2d"
        or d["engine"]!=sha(home/"release/r75/bin/DeckSearch.dll")
        or d["assignment"]!=sha(root/"assignment.json")
        or d["seed"]!=706581113 or d["count"]!=2176 or d["version"]!="paired-neural-transfer-75"
        or d["split"]!="train" or any((root/w).exists() for w in ("summary.json","lesson.npz"))
        or (job/"receipt-recovered.json").exists()):
        raise ValueError("not the isolated paired run")
    c=SimpleNamespace(seed=d["seed"],count=d["count"],generation=d["generation"],budget=d["solver"])
    t=read(root/"arena/timing.json");q=read(job/"public.json");design=read(root/"arena/design.json")
    if not (t["games"]==2*c.count==q["roots"]==q["requested"] and not t["unknown"] and
            design["training_critic"] and design["neural_transfer"]):
        raise ValueError("incomplete training reference")
    grid=272;ids=np.arange(c.count)
    seat=(np.random.default_rng(c.seed+43117).permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat;ctrl=play^1
    if read(root/"assignment.json")!=dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()):
        raise ValueError("changed seat")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    with np.load(root/"moves.npz",allow_pickle=False) as tape:
        open_hands=tape["openings"]
        effects=tape["effects"]
    owner_id=effects[:,0];changed=effects[:,2]!=effects[:,3]
    if not changed.all() or not np.isin(owner_id,play).all():raise ValueError("unexpected edit")
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    if sorted(raw)!=list(range(c.count*2)):raise ValueError("incomplete games")
    games=np.array([[v,raw[v]["winner"]] for v in range(2*c.count)])
    cells=set()
    for i,a,b in zip(ids,play,ctrl):
        x,y=raw[a],raw[b]
        if (x["ballot"]["reviews"] or y["ballot"]["reviews"] or x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=2*grid:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    if not all(raw[i].get("intervention") for i in play) or any(
            raw[i].get("navigation") or raw[i].get("intervention") or raw[i].get("adaptation") for i in ctrl):
        raise ValueError("not isolated")
    same=~np.isin(play,owner_id[changed])
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    alignment=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    result=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),aligned_effect=stats(valid&alignment),active_effect=stats(valid&~same),
        unchanged_mismatch=int((valid&same&(delta!=0)).sum()),mulligan_difference=int((~alignment).sum()),
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=int(changed.sum()),
        touched=int((~same).sum()),generation=c.generation,projections=3,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]
    if (result["unknown"] or result["unchanged_mismatch"] or result["mulligan_difference"]):
        raise ValueError("unaligned pair")
    result["trial"]=False
    result["recovered"]=dict(accepted="paired scores only",replayed=0,features=False,
        raw=sha(root/"arena/games.jsonl"),harness=sha(__file__))
    if result["active_effect"]["net"]!=result["all_effect"]["net"]:
        raise ValueError("inconsistent paired totals")
    save(root/"summary.json",result)
    stamp=dict(code=0,previous_code=1,reason="auxiliary capture arm mismatch",replayed=0,
               sha=sha(root/"summary.json"),harness=sha(__file__),trace=sha(root/"moves.npz"),
               receipt=result["receipt"],protocol=sha(root/"protocol.json"),log=sha(job/"run.log"))
    save(job/"receipt-recovered.json",stamp)
    print(result["all_effect"],stamp)
if __name__=="__main__":run()
