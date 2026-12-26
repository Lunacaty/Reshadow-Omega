"""A true no-search, matched-control duration test on independent deals.

Each shuffle is used twice. The same physical seat is monitored both times:
one receives the learned duration schedule, the other receives the original
frozen reference, and the opposing side is always that reference. Neither
side is shown the outcome of any other game. Distinct seat/order cells are
balanced in advance across the public grid.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,V8RuleBank,semantics,game_stream
from term_loans import Loans
from duration_effect import Duration
from open_league import ci


def run(c):
    torch.set_num_threads(1)
    if c.count%784 or c.count<784 or c.min_value<0:raise ValueError("full seat-balanced grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat
    ctrl=play^1
    owner=np.arange(2*c.count)%2
    lag=np.full(2*c.count,1000);lag[play]=2
    guide=root/"guide.bin"
    np.tile(np.array([[0,5,0,255],[1,5,0,255]],dtype=np.uint8),(c.count,1)).tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),actor=sha(c.init),duration=sha(c.model),
        threshold=c.min_value,solver=0,ballot=c.ballot,bank=bank.rules_hash,split="evaluation only",
        assignment=sha(root/"assignment.json"),guide=sha(guide),count=c.count,
        scope="first positive duration bid from own turn 2; one own object; exact raw policy reference"))
    engine="eval"
    controller=Loans
    if c.ballot:
        from term_ballot import LoanBallot
        controller=LoanBallot
        engine="online"
    student=controller(c,bank,owner,lag,Duration(c,bank))
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1]
        known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("COUPLED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,engine,
              student,report,guide=guide,details=True,reserve=True,compact=True)
    tape,candidates,_=student.seal(root)
    if np.isin(candidates[:,0],ctrl).any() or (tape[:,6]!=0).any():raise ValueError("control contamination")
    hits=np.bincount(tape[:,0],weights=tape[:,8],minlength=c.count*2)
    if hits.max()>1 or hits[ctrl].any():raise ValueError("reused pin")
    raw=[json.loads(line) for line in (root/"arena/games.jsonl").open()]
    runs={r["id"]:r for r in raw}
    cells=set()
    for i in ids:
        x=runs[play[i]];y=runs[ctrl[i]]
        if any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first")):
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
        accepted_by_duration=np.bincount(candidates[:,4],minlength=4).tolist(),
        pinned=int(hits.sum()),retries=int(tape[:,9].sum()),proposals=len(candidates),
        timing=t,receipt=sha(root/"arena/games.jsonl"),tape=sha(root/"pins.npz"))
    save(root/"summary.json",s)
    print("SEALED",{k:v for k,v in s.items() if k not in ("timing","receipt","tape")},flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init","model"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--count",type=int,default=1568)
    p.add_argument("--ballot",action="store_true")
    p.add_argument("--min-value",type=float,default=0.)
    p.add_argument("--workers",type=int,default=14);p.add_argument("--lanes",type=int,default=256)
    run(p.parse_args())

