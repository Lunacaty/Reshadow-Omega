"""A full-population roll-in. Five behavior variants and a frozen reference."""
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
    amplitude=np.array((0.,0. if c.policy else .55,.43,.43,.94,.94))*c.spread
    arms=np.arange(c.count*6)%6
    gp=root/"guide.bin"
    np.stack((seat6,np.full(len(pop),5),np.zeros(len(pop),int),np.full(len(pop),255)),1).astype("u1").tofile(gp)
    save(root/"programs.json",dict(seat=seat.tolist(),opponent=opponent.tolist()))
    save(root/"protocol.json",dict(split="train",schema=VERSION,generation=c.generation,seed=c.seed,
        branches=6,roots=c.count,solver=0,arms=amplitude.tolist(),source=source(c,bank),
        rivals=[sha(p) for p in c.rivals],parent=sha(c.policy) if c.policy else "anchor",
        guide=sha(gp),programs=sha(root/"programs.json"),driver=sha(__file__),bridge=sha("wave.py"),
        method="pre-deal public latent directions; two +/- pairs; real final result"))
    actor=Actor(c,bank,seat6,arms,pop,amplitude[arms])
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,requested=total,roots=done,
                                      steps=rows,workers=c.workers))
        print("FIELD",phase,done,total,rows,round(seconds,1),flush=True)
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
    meta,scene,pair,base=map(np.concatenate,zip(*actor.frames))
    if (not all(np.isfinite(z).all() for z in (scene,pair,base)) or 
            np.any((meta[:,5]!=meta[:,3])&(meta[:,5]!=meta[:,4]))):
        raise ValueError("invalid public comparison")
    picked=meta[:,5]!=meta[:,3]
    if int(picked.sum())!=len(edits):raise ValueError("unequal trace")
    first=actor.pref.cpu().numpy()[meta[:,0]]
    later=picked&(meta[:,1]>first)
    multi=np.zeros(c.count*6,bool);multi[meta[later,0]]=True
    multi=multi.reshape(-1,6)
    causal=usable[:,None]&multi
    gain=delta>0;harm=delta<0
    p=root/"field.npz"
    np.savez_compressed(p,meta=meta,scene=scene,pair=pair,base=base,score=y,fit=usable,count=count,
                       opponent=opponent,persist=multi)
    stats=dict(deals=c.count,complete=c.count,unknown=0,eligible=int(usable.sum()),unstable=int(trouble.sum()),
            points=y.sum(0).tolist(),net=delta[usable].sum(0).tolist(),
            highs=gain[usable].sum(0).tolist(),lows=harm[usable].sum(0).tolist(),
            changed=(count[usable]>0).sum(0).tolist(),edits=count[usable].sum(0).tolist(),
            first=np.bincount(meta[picked&(meta[:,6]==1),1]).tolist(),
            later=multi[usable].sum(0).tolist(),multi_gains=int((gain&causal).sum()),multi_losses=int((harm&causal).sum()),
            alternate=int((gain[usable].any(1)).sum()),sensitive=int((np.ptp(y[usable],1)>0).sum()),
            records=len(meta),timing=clock,trace=sha(path),data=sha(p),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",stats)
    print("FIELD-SEALED",stats["net"],stats["edits"],stats["multi_gains"],stats["alternate"],flush=True)
    report(result,clock["rows"],c.count*6,c.count*6,clock["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","direct","finish"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--policy",type=Path);p.add_argument("--spread",type=float,default=1.)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("count","lanes","workers","generation","seed"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
