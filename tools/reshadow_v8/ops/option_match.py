"""Deploy a learned option ranker on fresh natural openings, no scripted policy.

Only the unmasked public observation and reference decision are visible to the
student. The optional solver is an explicit separate treatment, never a latent
teacher input. Diagnostics are written after action selection, not read back.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import (save,sha,V8RuleBank,semantics,game_stream,load_v8_checkpoint,
                  verify_rule_compatibility,inputs,direct)
from open_league import summary,ci
from option_cohort import evaluate_options
from option_learner import load_policy


class Student:
    def __init__(self,c):
        self.args=c
        self.model,self.meta=load_v8_checkpoint(c.init,"cuda")
        self.model.eval()
        self.state=torch.zeros((4*c.count,self.model.cfg.d_model),device="cuda")
        self.net=None
        self.memory=None
        if c.options:
            if c.temporal:
                from temporal_options import load_continuation
                self.net,meta=load_continuation(c.options,"cuda")
                self.margin=torch.tensor(meta["calibration"]["threshold"],device="cuda")
                self.memory=torch.zeros((4*c.count,192),device="cuda")
            else:
                self.net,meta=load_policy(c.options,"cuda")
            if meta["reference"]!=sha(c.init):raise ValueError("reference actor mismatch")
        self.trace=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        basic=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head[:,:5].copy(),slab[:,:basic],e,a,"cuda")
        key=2*q[:,0]+q[:,1]
        logits,m,ctx=direct(self.model,g,x,y,ep,pad,self.state[key])
        self.state[key]=m
        ref=logits.argmax(1)
        focal=q[:,0]%2==q[:,1]
        out=ref
        if self.net is not None:
            d=slab[:,basic:].view(len(head),e+a,24).to("cuda")
            if self.memory is None:
                rank=evaluate_options(self.net,g,x,y,ep,pad,ref,d[:,:e],d[:,e:])
            else:
                items=torch.cat((x,d[:,:e]),2).half().float()
                moves=torch.cat((y,d[:,e:]),2).half().float()
                raw=self.net(g.half().float(),items,moves,ep,pad,ref,self.memory[key])
                # Determine the risk budget solely from training controls. No
                # thresholds depend on the opposing deck or the deal.
                rank=(raw-self.margin[None,:,None]).amax(1)
                rank=rank.scatter(1,ref[:,None],0.).masked_fill(pad,-1e4)
            gap,chosen=rank.max(1)
            out=torch.where(focal & (gap>self.args.threshold),chosen,ref)
        base=ref.int().cpu().numpy()
        proposed=out.int().cpu().numpy()
        seat=(head[:,0]%2)==head[:,1]
        solver=seat & (head[:,7]==1) & (head[:,5]>=0)
        if self.args.budget==0 and solver.any():raise RuntimeError("unrequested solver")
        final=np.where(solver,head[:,5],proposed)
        if self.memory is not None:
            from temporal_options import advance_history
            chosen=torch.as_tensor(final,device="cuda",dtype=torch.long)
            rows=torch.arange(len(g),device="cuda")
            old=self.memory[key]
            update=advance_history(old,g.half().float(),moves[rows,chosen],moves[rows,ref])
            self.memory[key]=torch.where((focal&(q[:,3]>1))[:,None],update,old)
        self.trace.append(np.column_stack((head[seat,0],head[seat,4],head[seat,3],base[seat],
              proposed[seat],final[seat],solver[seat])).astype("<i4"))
        return final


def run(c):
    torch.set_num_threads(1)
    if c.count%392 or c.count<392 or not 0<=c.budget<=128 or c.threshold<0:
        raise ValueError("complete paired panel required")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    student=Student(c);verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    guide=root/"guide.bin"
    np.tile(np.array([[0,5,c.budget,255],[1,5,c.budget,255]],dtype=np.uint8),(c.count,1)).tofile(guide)
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),actor=sha(c.init),options=sha(c.options) if c.options else None,
        threshold=c.threshold,solver=c.budget,bank=bank.rules_hash,split="evaluation only",
        temporal=c.temporal,control_threshold=student.margin.tolist() if student.memory is not None else None,
        scope="public menu projection; same initial deals, frozen opponent; never train on results"))
    def report(out,rows,done,n,t,phase="eval"):
        a=out[out[:,0]!=-999]
        w=int((a[:,0]%2==a[:,1]).sum());d=int((a[:,1]==-2).sum());u=int((a[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=done-w-d-u,unknown=u,workers=c.workers))
        print("EVAL",phase,done,n,w,d,done-w-d-u,u,"seconds",round(t,2),flush=True)
    result,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"eval",
              student,report,guide=guide,details=True)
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
    np.savez_compressed(root/"decisions.npz",actions=tape)
    s=summary(games)
    s.update(deals=c.count,complete_deals=len(paired),cells=len(cells),paired_score=float(np.mean(paired)),
        paired_bootstrap_95=ci(paired),nonforced=int((tape[:,2]>1).sum()),
        edits=int((tape[:,3]!=tape[:,4]).sum()),overrides=int((tape[:,4]!=tape[:,5]).sum()),
        consulted=int(tape[:,6].sum()),by_deck={k:summary(v) for k,v in group.items()},timing=t,
        trace=sha(root/"decisions.npz"),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",s)
    print("SEALED",{k:v for k,v in s.items() if k not in ("by_deck","timing")},flush=True)
    report(result,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--options",type=Path)
    p.add_argument("--temporal",action="store_true")
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--count",type=int,default=392)
    p.add_argument("--budget",type=int,default=0)
    p.add_argument("--threshold",type=float,default=0.)
    p.add_argument("--lanes",type=int,default=192)
    p.add_argument("--workers",type=int,default=4)
    run(p.parse_args())
