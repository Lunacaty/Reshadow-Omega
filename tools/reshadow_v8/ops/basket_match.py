"""Frozen paired comparison: exactly one policy component varies.
Both arms receive the same true opening, designated seat, rule projection,
frozen raw policy, turn encoder, opponent and optional solver budget.
Only the learned portfolio bids are switched off in the control.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,V8RuleBank,semantics,game_stream
from basket_arms import Baskets
from basket_value import Selector
from open_league import ci


def run(c):
    torch.set_num_threads(1)
    if c.count%784 or c.count<784 or c.minimum<0 or not 0<=c.budget<=128:raise ValueError("full seat-balanced grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat
    ctrl=play^1
    owner=np.repeat(seat,2)
    # Require a predicted future chance larger than the current one, then
    # allow a positive paired value to actually open the basket. The other
    # arm sees the same menus, but no bid can activate a reservation.
    bids=np.full(2*c.count,2.);bids[play]=.5
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.full(len(owner),c.budget),
               np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),actor=sha(c.init),price=sha(c.model),prior=sha(c.pairs),finish=sha(c.finish),
        threshold=c.minimum,solver=c.budget,bank=bank.rules_hash,split="evaluation only",
        assignment=sha(root/"assignment.json"),guide=sha(guide),count=c.count,
        scope="same G81 + recurrent finish on both; first positive portfolio bid with future majority vs no bid"))
    student=Baskets(c,bank,owner,bids,Selector(c,bank))
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1]
        known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("COUPLED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"eval",
              student,report,guide=guide,details=True,reserve=True,basket=True,compact=True,yoked=True)
    tape,candidates,_=student.seal(root)
    if np.isin(candidates[:,0],ctrl).any() or (not c.budget and (tape[:,6]!=0).any()):raise ValueError("control contamination")
    hits=np.bincount(tape[:,0],weights=tape[:,8],minlength=c.count*2)
    if hits.max()>1 or hits[ctrl].any():raise ValueError("reused pin")
    raw=[json.loads(line) for line in (root/"arena/games.jsonl").open()]
    runs={r["id"]:r for r in raw}
    cells=set()
    for i in ids:
        x=runs[play[i]];y=runs[ctrl[i]]
        if x["lseat"]!=seat[i] or y["lseat"]!=seat[i] or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first")):
            raise ValueError("nonmatching opening")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=784:raise ValueError("missing orientation")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    same=(hits[play]==0)
    price=(valid&same&(delta!=0))
    if price.any():print("UNCONTROLLED",int(price.sum()),flush=True)
    def stats(mask):
        use=mask&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
               control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
               control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
               losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    ci95=ci(delta[valid].tolist())
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(np.ones(len(seat),bool)),active_effect=stats(~same),
        unchanged_mismatch=int(price.sum()),score_gain=float(delta[valid].mean()),gain_ci95=ci95,
        placements=np.bincount(candidates[:,5].astype("i"),minlength=4).tolist(),
        pinned=int(hits.sum()),changes=int(tape[:,12].sum()),closes=int(tape[:,11].sum()),proposals=len(candidates),
        timing=t,receipt=sha(root/"arena/games.jsonl"),tape=sha(root/"pairs.npz"))
    save(root/"summary.json",s)
    print("SEALED",{k:v for k,v in s.items() if k not in ("timing","receipt","tape")},flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init","model","finish","pairs"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--count",type=int,default=1568)
    p.add_argument("--minimum",type=float,default=0.)
    p.add_argument("--budget",type=int,default=0)
    p.add_argument("--workers",type=int,default=14);p.add_argument("--lanes",type=int,default=256)
    run(p.parse_args())

