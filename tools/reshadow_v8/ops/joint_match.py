"""Cross-play deployment of a single frozen Joint policy.
The default is the best clock-enabled training arm by terminal wins only.
No training on this panel; no conditional filtering of games or seats.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import (save,sha,V8RuleBank,semantics,game_stream,load_v8_checkpoint,
                  verify_rule_compatibility,inputs,direct)
from open_league import summary,ci
from joint_clock import Joint


class JointRunner:
    def __init__(self,c):
        self.args=c
        self.model,self.meta=load_v8_checkpoint(c.init,"cuda")
        self.model.eval()
        self.mem=torch.zeros(4*c.count,self.model.cfg.d_model,device="cuda")
        self.plan=Joint(c)
        self.plan.allocate(2*c.count,c.seed+1391)
        self.trace=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        key=2*q[:,0]+q[:,1]
        logits,m,_=direct(self.model,g,x,y,ep,pad,self.mem[key])
        self.mem[key]=m
        ref=logits.masked_fill(pad,-torch.inf).argmax(1)
        own=q[:,0]%2==q[:,1]
        forced=own&(q[:,5]>=0)&(q[:,7]==1)
        pick=ref.clone();executed=torch.where(forced,q[:,5].long(),pick)
        active=torch.nonzero(own&(q[:,3]>1),as_tuple=True)[0]
        if len(active):
            i=active;game=q[i,0].long()
            env=slab[:,end:].view(len(q),e+a,24).to("cuda")
            gs=g[i].half().float()
            obs=torch.cat((x[i],env[i,:e]),2).half().float()
            act=torch.cat((y[i],env[i,e:]),2).half().float()
            hist=self.plan.hist[game]
            args=(gs,obs,act,ep[i],pad[i],ref[i],hist)
            arm=torch.full_like(game,self.args.mode)
            solver=torch.where(forced[i],q[i,5].long(),-1)
            pick[i]=self.plan.dispatch(game,arm,q[i,4],args,solver)
            executed[i]=torch.where(forced[i],q[i,5].long(),pick[i])
        packed=torch.stack((q[:,0],q[:,4],q[:,3],ref,pick,executed,forced),1).int().cpu().numpy()
        self.trace.append(packed[head[:,0]%2==head[:,1]])
        return packed[:,5].copy()


def run(c):
    torch.set_num_threads(1)
    if c.count%392 or c.count<392 or not 0<=c.budget<=128 :
        raise ValueError("complete paired panel required")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    student=JointRunner(c);verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    guide=root/"guide.bin"
    np.tile(np.array([[0,5,c.budget,255],[1,5,c.budget,255]],dtype=np.uint8),(c.count,1)).tofile(guide)
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),actor=sha(c.init),options=sha(c.options) if c.options else None,
        clock=sha(c.clock),solver=c.budget,bank=bank.rules_hash,split="evaluation only",
        schedule="joint clock + same-turn recurrent release",mode=c.mode,finish=sha(c.finish),release_threshold=student.plan.threshold,
        scope="public menu projection; same initial deals, frozen opponent; never train on results"))
    def report(out,rows,done,n,t,phase="eval"):
        a=out[out[:,0]!=-999]
        w=int((a[:,0]%2==a[:,1]).sum());d=int((a[:,1]==-2).sum());u=int((a[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=done-w-d-u,unknown=u,workers=c.workers))
        print("EVAL",phase,done,n,w,d,done-w-d-u,u,"seconds",round(t,2),flush=True)
    result,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"eval",
              student,report,guide=guide,details=True,compact=True)
    games=sorted([json.loads(l) for l in (root/"arena/games.jsonl").open()],key=lambda r:r["id"])
    if [r["id"] for r in games]!=list(range(c.count*2)):raise ValueError("incomplete panel")
    paired=[];cells=set();group={}
    for x,y in zip(games[::2],games[1::2]):
        if (x["lseat"],y["lseat"])!=(0,1) or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first")):
            raise ValueError("unmatched crossover")
        cells.add((x["first"],x["deck0"],x["deck1"]))
        if x["known"] and y["known"]:paired.append((x["score"]+y["score"])/2)
        group.setdefault(x["deck0"],[]).append(x);group.setdefault(y["deck1"],[]).append(y)
    if len(cells)!=392:raise ValueError("grid")
    tape=np.concatenate(student.trace)
    audit=np.concatenate(student.plan.receipts)
    if len(audit)!=int((tape[:,2]>1).sum()):raise ValueError("trace mismatch")
    np.savez_compressed(root/"assigned.npz",rows=audit)
    np.savez_compressed(root/"decisions.npz",actions=tape,
        styles=student.plan.z.cpu().numpy(),deadline=student.plan.end.cpu().numpy(),
        first=student.plan.open.cpu().numpy())
    s=summary(games)
    s.update(deals=c.count,complete_deals=len(paired),cells=len(cells),paired_score=float(np.mean(paired)),
        paired_bootstrap_95=ci(paired),nonforced=int((tape[:,2]>1).sum()),
        edits=int((tape[:,3]!=tape[:,4]).sum()),overrides=int((tape[:,4]!=tape[:,5]).sum()),
        consulted=int(tape[:,6].sum()),neural_release=int(audit[:,8].sum()),
        deployed_mode=c.mode,clock_changes=student.plan.touched.tolist(),audit=sha(root/"assigned.npz"),by_deck={k:summary(v) for k,v in group.items()},timing=t,
        trace=sha(root/"decisions.npz"),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",s)
    print("SEALED",{k:v for k,v in s.items() if k not in ("by_deck","timing")},flush=True)
    report(result,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--options",type=Path,required=True)
    p.add_argument("--clock",type=Path,required=True)
    p.add_argument("--mode",type=int,choices=range(1,8),default=7)
    p.add_argument("--finish",type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--count",type=int,default=392)
    p.add_argument("--budget",type=int,default=0)
    p.add_argument("--lanes",type=int,default=192)
    p.add_argument("--workers",type=int,default=4)
    run(p.parse_args())
