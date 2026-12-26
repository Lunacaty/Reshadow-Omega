"""One public opportunity, committed, learned treatment decisions only.

No retrospective schedule is accepted here. The engine creates normal,
independent starts. The kernel may choose a public transformation and then
exercise or retain an object only when learned matched payoff prefers it.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,load_v8_checkpoint,game_stream,inputs,direct,V8RuleBank,semantics,verify_rule_compatibility
from terminal_uplift import evaluate
from exchange_grid import describe
from open_league import summary,ci


class Payoff:
    def __init__(self,c):
        self.args=c
        self.actor,self.meta=load_v8_checkpoint(c.init,"cuda")
        self.actor.eval()
        model=torch.load(c.kernel,map_location="cuda",weights_only=True)
        if model["actor"]!=sha(c.init) or model["architecture"]!="public-difference-kernel-v1":
            raise ValueError("incorrect lineage")
        self.rules=model["rules"]
        self.grouped=model.get("same_source",False)
        self.head=model["models"]
        n=2*c.count
        self.mem=torch.zeros(2*n,self.actor.cfg.d_model,device="cuda")
        self.delayed=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.sent=torch.zeros(n,device="cuda",dtype=torch.bool)
        self.considered=torch.zeros(n,device="cuda",dtype=torch.bool)
        self.locked=torch.zeros(n,device="cuda",dtype=torch.bool)
        self.trace=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();actor=q[:,1].long()
        key=2*j+actor
        score,m,context=direct(self.actor,g,x,y,ep,pad,self.mem[key]);self.mem[key]=m
        logits=score.masked_fill(pad,-torch.inf)
        base=logits.argmax(1)
        row=torch.arange(len(q),device="cuda")
        own=j%2==actor
        ext=slab[:,end:].to("cuda")
        u=ext[:,:-2*a].view(len(j),e+a,24)
        info=ext[:,-2*a:].view(len(j),a,2).long()
        labels=info[:,:,0];flow=info[:,:,1]
        choice=base.clone()
        recorded=torch.zeros(len(j),3,device="cuda")
        strength=torch.zeros(len(j),3,device="cuda")
        offered=own & (labels.amax(1)>=2)
        if offered.any() or (flow>0).any():
            obj=torch.cat((x,u[:,:e]),2);act=torch.cat((y,u[:,e:]),2)
            def lift(selection,moves,name):
                ii=torch.nonzero(selection,as_tuple=True)[0]
                vec=describe(g[ii],obj[ii],act[ii],ep[ii],context[ii],moves[ii],base[ii])
                v=torch.zeros(len(j),device="cuda")
                if name in self.head:v[ii]=evaluate(vec,self.head[name])
                return v
            best=torch.full((len(j),),self.args.threshold,device="cuda")
            # Product indices are fresh menu-local equivalence labels.
            # For each observable successor use its strongest legal raw
            # realization, rather than favoring products with more recipes.
            for product in range(1,int(labels.max())+1):
                same=labels==product
                branch=logits.masked_fill(~same,-torch.inf).argmax(1)
                active=offered & same.any(1) & (branch!=base)
                estimate=lift(active,branch,"acquire")
                adopt=active & (estimate>best)
                choice=torch.where(adopt,branch,choice)
                best=torch.where(adopt,estimate,best)
            recorded[:,0]=(choice!=base).float()
            strength[:,0]=torch.where(choice!=base,best,0.)
            # First available consumption versus ordinary play, then first
            # actual use versus temporary retention. Respect commitments.
            eligible=own & ~self.locked[j] & (flow>0).any(1)
            play=(flow==1)&~pad
            now=eligible & ~self.sent[j] & play.any(1)
            self.sent[j]|=now
            release=logits.masked_fill(~play,-torch.inf).argmax(1)
            score_now=lift(now&(release!=base),release,"accelerate")
            choose_now=now&(release!=base)&(score_now>self.args.threshold)
            touch=(flow[row,base]>0)
            can_hold=(flow==0)&~pad
            wait=eligible & ~self.considered[j] & touch & can_hold.any(1)
            self.considered[j]|=wait
            postpone=logits.masked_fill(~can_hold,-torch.inf).argmax(1)
            score_wait=lift(wait,postpone,"defer")
            choose_wait=wait&(score_wait>self.args.threshold)&(~choose_now|(score_wait>score_now))
            choose_now&=~choose_wait
            self.delayed[j]=torch.where(choose_wait,q[:,4].long(),self.delayed[j])
            self.locked[j]|=choose_now|choose_wait
            extended=own & (self.delayed[j]==q[:,4]) & touch & can_hold.any(1)
            choice=torch.where(choose_now,release,torch.where(extended,postpone,choice))
            recorded[:,1]=choose_now.float();recorded[:,2]=extended.float()
            strength[:,1]=score_now;strength[:,2]=score_wait
        tape=torch.cat((torch.stack((j,q[:,4],q[:,3],base,choice,offered,labels[row,base],
                     labels[row,choice]),1).float(),recorded,strength),1).cpu().numpy()
        self.trace.append(tape[head[:,0]%2==head[:,1]])
        return tape[:,4].astype("i4")

def run(c):
    torch.set_num_threads(1)
    if c.count%392 or c.count<392  or c.threshold<0:
        raise ValueError("complete paired panel required")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    student=Payoff(c)
    if bank.rules_hash!=student.rules:raise ValueError("rule drift")
    verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    guide=root/"guide.bin"
    np.tile(np.array([[0,5,0,255],[1,5,0,255]],dtype=np.uint8),(c.count,1)).tofile(guide)
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),actor=sha(c.init),kernel=sha(c.kernel),same_source=student.grouped,
        threshold=c.threshold,solver=0,bank=bank.rules_hash,split="evaluation only",
        policy="terminal-lift on the first visible multi-successor transaction",
        scope="public menu projection; same initial deals, frozen opponent; never train on results"))
    def report(out,rows,done,n,t,phase="eval"):
        a=out[out[:,0]!=-999]
        w=int((a[:,0]%2==a[:,1]).sum());d=int((a[:,1]==-2).sum());u=int((a[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=done-w-d-u,unknown=u,workers=c.workers))
        print("EVAL",phase,done,n,w,d,done-w-d-u,u,"seconds",round(t,2),flush=True)
    result,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"eval",
              student,report,guide=guide,details=True,transactions=True,same_source=student.grouped,compact=True)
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
    np.savez_compressed(root/"decisions.npz",fields=tape)
    changed=np.bincount(tape[:,0].astype("i"),weights=tape[:,3]!=tape[:,4],minlength=2*c.count)
    single=[];both=0
    for j in range(c.count):
        x,y=changed[2*j:2*j+2]
        if (x>0)==(y>0):
            both+=int(x>0);continue
        a=games[2*j+int(y>0)];b=games[2*j+int(x>0)]
        if a["known"] and b["known"]:single.append(a["score"]+b["score"]-1)
    if int(sum(changed))!=int(tape[:,8:11].sum()):raise ValueError("missing treatment")
    s=summary(games)
    s.update(deals=c.count,complete_deals=len(paired),cells=len(cells),paired_score=float(np.mean(paired)),
        paired_bootstrap_95=ci(paired),nonforced=int((tape[:,2]>1).sum()),
        edits=int((tape[:,3]!=tape[:,4]).sum()),opportunities=int(tape[:,5].sum()),
        types=tape[:,8:11].sum(0).tolist(),uncontrolled_both=both,
        exact_other_no_change=dict(n=len(single),rescued=sum(x>0 for x in single),harmed=sum(x<0 for x in single)),by_deck={k:summary(v) for k,v in group.items()},timing=t,
        trace=sha(root/"decisions.npz"),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",s)
    print("SEALED",{k:v for k,v in s.items() if k not in ("by_deck","timing")},flush=True)
    report(result,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--kernel",type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--count",type=int,default=392)
    p.add_argument("--threshold",type=float,default=0.)
    p.add_argument("--lanes",type=int,default=192)
    p.add_argument("--workers",type=int,default=4)
    run(p.parse_args())
