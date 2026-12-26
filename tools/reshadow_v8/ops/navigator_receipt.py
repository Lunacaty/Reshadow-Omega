"""Resume a *finished* navigator arena at the receipt boundary, without replay.
Only used if the first Python report read a camelCase field from snake_case JSON.
The immutable game stream, worker code/result and complete changed plays stay in place.
"""
import argparse,json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from open_league import ci
from wave import save,sha

def seal(root,job):
    if (root/"summary.json").exists() or (job/"result.code").read_text().strip()!="1":
        raise ValueError("only an unsealed output from the specific former worker")
    if not (job/"run.log").read_text().rstrip().endswith("KeyError: 'heldChecks'"):
        raise ValueError("not the key alias issue")
    if (sha(root/"moves.npz")!="70ea04afaca0312bf6e0166e078245b3634821aa64f1afea7d79d4e0cfdc2fca" or
            sha(root/"arena/games.jsonl")!="f0cc6b6a4b8563a509cd0c0682fb6690dfdf839fdf66d0691a8ac7c995b4ce03"):
        raise ValueError("changed physical results")
    info=json.loads((root/"protocol.json").read_text())
    assert sha(root/"assignment.json")==info["assignment"] and info["split"]=="train"
    assert sha(job/"navigator_match.py")==info["driver"]
    assignment=json.loads((root/"assignment.json").read_text())
    play,ctrl,seat=[np.array(assignment[k]) for k in ("active","base","seat")]
    c=SimpleNamespace(seed=info["seed"],count=info["count"],generation=info["generation"],budget=info["solver"])
    ids=np.arange(c.count);grid=272;owner=np.repeat(seat,2);train=True
    assert np.array_equal(play,ids*2+seat) and np.array_equal(ctrl,play^1)
    mask=np.zeros(len(owner),bool);mask[play]=True
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    t=json.loads((root/"arena/timing.json").read_text())
    with np.load(root/"moves.npz",allow_pickle=False) as z:
        effects=z["effects"];open_hands=z["openings"];earliest=z["first"]
    log=effects[:,:4].astype(np.int32)
    if len(log) and not mask[log[:,0]].all():raise ValueError("control policy changed")
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    assert sorted(raw)==list(range(len(owner)))
    games=np.array([[i,raw[i]["winner"]] for i in range(len(owner))])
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
    same=~np.isin(play,log[:,0])
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    alignment=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    result=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),aligned_effect=stats(valid&alignment),active_effect=stats(valid&~same),
        unchanged_mismatch=int((valid&same&(delta!=0)).sum()),mulligan_difference=int((~alignment).sum()),
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=len(log),
        touched=int((~same).sum()),generation=c.generation,projections=3,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]
    nav=[raw[j].get("navigation") for j in play]
    if not all(nav) or any(raw[j].get("navigation") for j in ctrl):raise ValueError("navigation role")
    result["navigated"]={k:int(sum(d[k] for d in nav)) for k in nav[0]}
    if any(x["held_checks"]<3*x["found"] for x in nav):raise ValueError("projection check")
    result["receipt_recovery"]=dict(reason="held_checks serialization alias",source=sha(__file__),
             worker_exit=1,whole_games_replayed=0,optional_all_choices=False,changed_choices=True)
    touched=np.array([z["found"]>0 for z in nav])
    result["claimed"]=stats(valid&touched)
    result["changed_nonwins"]=int((valid&~same&(values[:,0]<1.)).sum())
    result["trial"]=bool(train and delta.sum()>1.65*np.linalg.norm(delta) and
              sum(v["net"]<0 for v in result["rivals"])<=1)
    first=earliest[play]
    result["first"]={str(n):stats(valid&(first==n)) for n in np.unique(first)}
    keys=set((int(a),int(b)) for a,b in effects[:,:2])
    spans=np.bincount([k[0] for k in keys],minlength=len(owner))[play]
    result["multiturn"]=stats(valid&(spans>=2))
    if result["unknown"] or result["mulligan_difference"] or result["unchanged_mismatch"]:
        raise ValueError("invalid matched decisions")
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)

    save(job/"receipt-recovered.json",dict(code=0,original_exit=1,sha=sha(root/"summary.json"),
          games=len(games),missing=result["unknown"],replayed=0))
    print(result["trial"],result["navigated"],result["changed_nonwins"],[q["net"] for q in result["rivals"]])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    c=p.parse_args();seal(c.out,c.job)
