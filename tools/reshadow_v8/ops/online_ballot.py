"""Frozen online policy. Simulated responses are sampled before the actual move.
Projected terminal vectors never enter the network; only the per-opening
binary gate controls whether to keep the selected latent continuation.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import (save,sha,V8RuleBank,semantics,game_stream,load_v8_checkpoint,
                  verify_rule_compatibility,inputs,direct)
from open_league import summary,ci
from temporal_options import load_continuation,advance_history
from strategy_vocabulary import Vocabulary


class Online:
    def __init__(self,c):
        self.args=c
        self.model,self.meta=load_v8_checkpoint(c.init,"cuda")
        self.model.eval()
        self.net,meta=load_continuation(c.options,"cuda")
        self.net.eval()
        v=torch.load(c.styles,map_location="cuda",weights_only=True)
        if meta["reference"]!=sha(c.init) or v["parent"]!=sha(c.options):
            raise ValueError("checkpoint parents do not match")
        self.decoder=Vocabulary(v["width"],v["codes"]).cuda()
        self.decoder.load_state_dict(v["state"]);self.decoder.eval()
        n=2*c.count
        self.mem=torch.zeros((n*7*2,self.model.cfg.d_model),device="cuda")
        self.h=torch.zeros(n*7,192,device="cuda")
        self.style=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.deferred=torch.zeros(n,device="cuda",dtype=torch.bool)
        self.next_h=torch.zeros(n,2,192,device="cuda")
        self.trace=[]
        self.slots=torch.arange(1,7,device="cuda")

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        game=q[:,0].long();actor=q[:,1].long()
        slot=q[:,8].long();resolution=q[:,9]
        real=slot==0;own=(game%2==actor)
        idx=game*7+slot;key=idx*2+actor
        # Real memory is frozen while the engine considers a ballot.
        update=real & self.deferred[game] & (resolution>0)
        j=game[update]
        self.h[7*j]=self.next_h[j,(resolution[update]==1).long()]
        self.deferred[j]=False
        logits,m,_=direct(self.model,g,x,y,ep,pad,self.mem[key])
        self.mem[key]=m
        base=logits.masked_fill(pad,-torch.inf).argmax(1)
        multiple=own & (q[:,3]>1)
        solver=own & (q[:,7]>0) & (q[:,5]>=0)
        offer=multiple & real & (q[:,6]==1) & ~solver
        follow=multiple & ((real & (resolution==1)) | (~real & (slot%2==0))) & ~solver
        d=slab[:,end:].view(len(q),e+a,24).to("cuda")
        obj=torch.cat((x,d[:,:e]),2).half().float()
        action=torch.cat((y,d[:,e:]),2).half().float()
        prior=self.h[idx]
        state=g.half().float()
        take=torch.nonzero(offer|follow,as_tuple=True)[0]
        decision=base.clone()
        alternative=torch.full_like(base,-1)
        if len(take):
            z=self.net.predict(state[take],obj[take],action[take],ep[take],pad[take],
                               base[take],prior[take],embedding=True)
            scores=self.decoder.tournament(z,state[take],base[take],pad[take])
            # Commit to one latent plan across subsequent decisions, even
            # when another latent would give a higher instantaneous score.
            which=torch.where(follow[take],self.style[game[take]],scores.amax(2).argmax(1))
            gap,pick=scores[torch.arange(len(take),device="cuda"),which].max(1)
            switch=offer[take]&(gap>0)
            start=take[switch]
            alternative[start]=pick[switch]
            self.style[game[start]]=which[switch]
            later=follow[take]&(gap>0)
            decision[take[later]]=pick[later]
        final=torch.where(solver,q[:,5].long(),decision)
        row=torch.arange(len(q),device="cuda")
        ordinary=advance_history(prior,state,action[row,final],action[row,base])
        self.h[idx]=torch.where(multiple[:,None],ordinary,prior)
        initial=torch.nonzero(alternative>=0,as_tuple=True)[0]
        if len(initial):
            j=game[initial]
            alternate=advance_history(prior[initial],state[initial],action[initial,alternative[initial]],
                                       action[initial,base[initial]])
            self.deferred[j]=True
            self.next_h[j,0]=ordinary[initial];self.next_h[j,1]=alternate
            children=j[:,None]*7+self.slots[None]
            self.h[children]=self.next_h[j[:,None],(self.slots%2==0).long()[None]]
            # Never copy the physical opponent memory. The owner can carry
            # their own observations into every hypothetical future.
            self.mem[2*children+actor[initial,None]]=m[initial,None]
            self.mem[2*children+1-actor[initial,None]]=0
        tape=torch.stack((game,q[:,4],q[:,3],base,decision,final,solver,alternative),dim=1)
        data=tape.int().cpu().numpy()
        self.trace.append(data[(head[:,0]%2==head[:,1]) & (head[:,8]==0)])
        return data[:,5::2].copy()


def run(c):
    torch.set_num_threads(1)
    if c.count%392 or c.count<392 or not 0<=c.budget<=128 :
        raise ValueError("complete paired panel required")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    student=Online(c);verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    guide=root/"guide.bin"
    np.tile(np.array([[0,5,c.budget,255],[1,5,c.budget,255]],dtype=np.uint8),(c.count,1)).tofile(guide)
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),actor=sha(c.init),options=sha(c.options) if c.options else None,
        solver=c.budget,bank=bank.rules_hash,split="evaluation only",styles=sha(c.styles),
        online_rule="one ballot on first positive style margin; 3 complete paired projections, positive and no disagreement",
        scope="public menu projection; same initial deals, frozen opponent; never train on results"))
    def report(out,rows,done,n,t,phase="eval"):
        a=out[out[:,0]!=-999]
        w=int((a[:,0]%2==a[:,1]).sum());d=int((a[:,1]==-2).sum());u=int((a[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=done-w-d-u,unknown=u,workers=c.workers))
        print("EVAL",phase,done,n,w,d,done-w-d-u,u,"seconds",round(t,2),flush=True)
    result,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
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
    seen=set()
    for r in tape[tape[:,7]>=0]:
        i=int(r[0]);u=games[i]["ballot"]
        if i in seen or not u["requested"] or (r[3],r[7],r[1])!=(u["initial"],u["alternative"],u["turn"]):
            raise ValueError("ballot receipt mismatch")
        if bool(u["accepted"])!=(u["complete"]==3 and u["positive"]>0 and u["negative"]==0):
            raise ValueError("wrong admission rule")
        seen.add(i)
    granted=np.array([r["ballot"]["accepted"] for r in games],dtype=bool)
    if len(seen)!=sum(r["ballot"]["requested"] for r in games):raise ValueError("missing request")
    actual=(tape[:,7]>=0)&granted[tape[:,0]]
    tape[actual,4]=tape[actual,7];tape[actual,5]=tape[actual,7]
    np.savez_compressed(root/"decisions.npz",actions=tape,styles=student.style.cpu().numpy())
    s=summary(games)
    s.update(deals=c.count,complete_deals=len(paired),cells=len(cells),paired_score=float(np.mean(paired)),
        paired_bootstrap_95=ci(paired),nonforced=int((tape[:,2]>1).sum()),
        edits=int((tape[:,3]!=tape[:,4]).sum()),overrides=int((tape[:,4]!=tape[:,5]).sum()),
        solver_edits=int(tape[:,6].sum()),ballots=len(seen),accepted=int(granted.sum()),
        unresolved_votes=sum(r["ballot"]["requested"] and r["ballot"]["complete"]!=3 for r in games),
        by_deck={k:summary(v) for k,v in group.items()},timing=t,
        trace=sha(root/"decisions.npz"),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",s)
    print("SEALED",{k:v for k,v in s.items() if k not in ("by_deck","timing")},flush=True)
    report(result,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--options",type=Path,required=True)
    p.add_argument("--styles",type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--count",type=int,default=392)
    p.add_argument("--budget",type=int,default=0)
    p.add_argument("--lanes",type=int,default=192)
    p.add_argument("--workers",type=int,default=4)
    run(p.parse_args())
