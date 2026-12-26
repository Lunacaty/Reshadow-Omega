"""Direct deployment test for a whole-policy outcome derivative.

Zero and negative controls plus four precommitted positive amplitudes.
The 1.5 arm is primary; verify its gain against both zero and the negative
direction and demand consistency at the two adjacent doses.
"""
from outcome_compass import SCHEMA
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import sha,save,V8RuleBank,game_stream,semantics
from packet_field import Actor,source,VERSION

def run(c):
    if c.count%544 or len(c.rivals)!=3:raise ValueError("full population")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+934681)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    opponent=rng.permutation(c.count)%4
    seat6=seat.repeat(6);pop=opponent.repeat(6)
    payload=torch.load(c.compass,map_location="cuda",weights_only=True)
    if not payload["run"] or payload["version"]!=SCHEMA or payload["actor"]!=source(c,bank):
        raise ValueError("unqualified compass")
    c.policy=None
    amplitude=np.array([0.,-1.5,.75,1.5,3.,6.])
    arms=np.arange(c.count*6)%6
    gp=root/"guide.bin"
    np.stack((seat6,np.full(len(pop),5),np.zeros(len(pop),int),np.full(len(pop),255)),1).astype("u1").tofile(gp)
    save(root/"programs.json",dict(seat=seat.tolist(),opponent=opponent.tolist()))
    save(root/"protocol.json",dict(split="train",schema=VERSION,generation=c.generation,seed=c.seed,
        branches=6,roots=c.count,solver=0,arms=amplitude.tolist(),source=source(c,bank),
        rivals=[sha(p) for p in c.rivals],parent=sha(c.compass),
        guide=sha(gp),programs=sha(root/"programs.json"),driver=sha(__file__),bridge=sha("wave.py"),
        method="fixed public direction throughout; 1.5 primary versus baseline and negative, positive adjacent sum"))
    actor=Actor(c,bank,seat6,arms,pop,amplitude[arms])
    actor.direction=payload["theta"][None].expand_as(actor.direction)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,requested=total,roots=done,
                                      steps=rows,workers=c.workers))
        print("DIRECTION",phase,done,total,rows,round(seconds,1),flush=True)
    result,clock=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,
            "frontier",actor,report,guide=gp,branches=6,details=True)
    edits,path=actor.seal(root)
    w=result[:,1].reshape(-1,6)
    hands=actor.opening.cpu().numpy().reshape(-1,6)
    if (w==-1).any() or (hands<0).any() or np.ptp(hands,1).any() or (edits[:,0]%6==0).any():
        raise ValueError("unmatched paired games")
    y=np.where(w==-2,.5,(w==seat[:,None]).astype(float))
    delta=y-y[:,:1]
    count=actor.edits.cpu().numpy().reshape(c.count,6)
    trouble=((count==0)&(delta!=0)).any(1)
    usable=~trouble
    if trouble.mean()>.01:raise ValueError("unstable unaltered policies")
    def metric(v):
        return dict(up=int((v>0).sum()),down=int((v<0).sum()),net=float(v.sum()),scale=float(np.linalg.norm(v)))
    effects=[metric(v) for v in delta[usable].T]
    anti=metric(y[usable,3]-y[usable,1])
    target=effects[3]
    robust=metric((delta[usable,2]+delta[usable,4])*.5)
    good=bool(target["net"]>1.65*target["scale"] and anti["net"]>0 and robust["net"]>0 and usable.all())
    by_opponent=[metric(delta[usable&(opponent==i),3])["net"] for i in range(4)]
    decision=np.asarray(count)
    np.savez_compressed(root/"ledger.npz",outcome=y,edited=decision,valid=usable,
                        dose=amplitude,rival=opponent)
    s=dict(groups=c.count,games=6*c.count,matched=int(usable.sum()),unknown=0,points=y.sum(0).tolist(),
        effects=effects,primary=target,negative_contrast=anti,neighbors=robust,trial=good,
        rivals=by_opponent,touched=(count>0).sum(0).tolist(),edits=count.sum(0).tolist(),
        timing=clock,trace=sha(path),ledger=sha(root/"ledger.npz"),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",s)
    print("DIRECTION",s["points"],target,anti,robust,good,flush=True)
    report(result,clock["rows"],c.count*6,c.count*6,clock["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","direct","finish","compass"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("count","lanes","workers","generation","seed"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
