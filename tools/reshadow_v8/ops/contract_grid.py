"""Measure how the real policy behaves when a full learned plan is admitted.

Six physical games include two ablations, a conservative gate and a
revocable gate. Only this training-grid comparison nominates a candidate.
"""
from pathlib import Path
import argparse
import numpy as np
import torch
from wave import save,sha,V8RuleBank,semantics,game_stream
from program_player import ProgramPlayer,ARMS

def arguments(p):
    for name in ("job","out","bank","init","route","harvest","direct","finish","values"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("seed","count","lanes","workers"):p.add_argument("--"+name,type=int,required=True)
    p.set_defaults(exercise=True,blend=.35)
    return p

def run(c):
    if c.count%544:raise ValueError("all orientations required")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    r=np.random.default_rng(c.seed+31415);idx=np.arange(c.count)
    seats=(r.permutation(272)[idx%272]+idx//272)%2
    arms=len(ARMS);n=c.count*arms;control=seats.repeat(arms)
    guide=root/"guide.bin"
    np.stack((control,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seats.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,split="train",schema="learned-commitment-pilot-1",
         rules=bank.rules_hash,arms=ARMS,branches=arms,count=c.count,solver=0,opening="G81",
         score="max net minus .7 paired rms; only complete integrated/strict/revisable candidates",
         actor=sha(c.direct),close=sha(c.finish),network=sha(c.values),proposal=sha(c.route),
         executor=sha(c.harvest),guide=sha(guide),programs=sha(root/"programs.json"),
         online=sha(Path(__file__).with_name("program_player.py")),source=sha(__file__)))
    agent=ProgramPlayer(c,bank,control,np.arange(n)%arms)
    def report(out,rows,done,n,seconds,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=6,roots=done,requested=n,steps=rows,workers=c.workers))
        print("COMMIT",phase,done,n,rows,round(seconds,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",agent,
                   report,guide=guide,branches=arms,details=True,reserve=True)
    x,receipt=agent.archive(root)
    opening=x["opening"].reshape(-1,arms)
    y=games[:,1].reshape(-1,arms)
    if (y==-1).any() or (opening<0).any() or np.ptp(opening,1).any():
        raise ValueError("incomplete or different hands")
    score=np.where(y==-2,.5,(y==seats[:,None]).astype(float))
    def count(v):
        return np.bincount(v[:,0].astype(int)%arms,minlength=arms).tolist()
    queries=x["contracts"];edits=x["edits"];review=x["review"]
    changed=np.zeros(n,dtype=bool);changed[edits[:,0]]=True
    affected=changed.reshape(-1,arms)
    if affected[:,0].any() or np.any(~affected&(score!=score[:,:1])):
        raise ValueError("unstable reference")
    def compare(i,j=0):
        d=score[:,i]-score[:,j]
        return dict(arm=i,other=j,changed=int(affected[:,i].sum()),positive=int((d>0).sum()),
            negative=int((d<0).sum()),net=float(d.sum()),lower=float(d.sum()-.7*np.linalg.norm(d)))
    effects=[compare(i) for i in range(1,arms)]
    candidate=max(effects[2:],key=lambda q:q["lower"])
    origins=edits[edits[:,4]==0]
    future=edits[(edits[:,4]>0)&(edits[:,1]>edits[:,5])]
    def joined(i):
        first=set(origins[origins[:,0]%arms==i,0]);last=set(future[future[:,0]%arms==i,0])
        return len(first&last)
    stat=dict(deals=c.count,complete=c.count,unknown=0,solver=0,edits=count(edits),offered=count(queries),
          accepted=count(queries[queries[:,5]>0]),long=count(queries[queries[:,5]>=4]),
          later=count(future),multi=[joined(i) for i in range(arms)],review=len(review),
          revocations=int(review[:,-1].sum()),points=score.sum(0).tolist(),
          effects=effects,contrasts=[compare(a,b) for a,b in ((3,1),(3,2),(5,3),(4,3))],
          nominated=candidate["arm"] if candidate["lower"]>0 else 0,choice=candidate,
          trace=receipt,timing=t,receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",stat);print("SEALED",stat["points"],candidate,flush=True)
    report(games,t["rows"],n,n,t["seconds"],"done")
if __name__=="__main__":run(arguments(argparse.ArgumentParser()).parse_args())
