"""Cross a naturally encountered public transaction with its later disposal.

One intervention point per historical TRAIN opening. No scoring during
selection. The physical result is the label; rollout programs are disposable
research controls, not hand-authored policy targets. Causal comparison masks
are stored separately from the decision features.
"""
from pathlib import Path
import numpy as np
import torch
import argparse,json,gzip,itertools
from wave import save,sha,V8RuleBank,semantics,verify_rule_compatibility,load_v8_checkpoint,game_stream,inputs,direct
from opportunity_index import visible_key


def describe(g,x,y,ep,emb,proposed,original):
    # Only public menu data and acting-player observations. Do not expose
    # order of samples, intervention group, deal, commitment or raw object ID.
    j=torch.arange(len(g),device=g.device)
    sides=torch.stack(((x[:,:,0]>0)&(x[:,:,1]>0),(x[:,:,0]>0)&(x[:,:,2]>0),
                       (x[:,:,0]<0)&(x[:,:,2]>0)),1)&~ep[:,None]
    h=sides.float()@x
    count=sides.float().sum(-1)
    return torch.cat((g,count,h.flatten(1),emb,y[j,proposed],y[j,original]),1)


class ReplayFork:
    def __init__(self,ref,records,k):
        self.model=ref.eval()
        self.k=k;self.b=1+3*k
        count=len(records)*self.b
        self.mem=torch.zeros(2*count,ref.cfg.d_model,device="cuda")
        self.cursor=np.zeros(count,dtype="i")
        self.sizes=np.array([len(x["prefix"]) for x in records],dtype="i")
        self.prefix=np.zeros((len(records),max(self.sizes)+1,4),"i")
        for j,r in enumerate(records):
            if r["prefix"]:self.prefix[j,:self.sizes[j]]=r["prefix"]
        self.focus=torch.tensor([x["seat"] for x in records],device="cuda")
        self.captured=torch.zeros(count,dtype=torch.bool,device="cuda")
        self.delay=torch.full((count,),-1,dtype=torch.long,device="cuda")
        self.changed=torch.zeros_like(self.captured)
        self.traded=torch.zeros_like(self.captured)
        self.presented=torch.zeros_like(self.captured)
        self.forced=torch.zeros_like(self.captured)
        self.buf={}
        self.seen=torch.zeros(count,dtype=torch.long,device="cuda")
        self.support=torch.ones(count,dtype=torch.bool,device="cuda")

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        ids=head[:,0];r=ids//self.b;at=self.cursor[ids].copy()
        self.cursor[ids]+=1
        old=at<self.sizes[r]
        point=at==self.sizes[r]
        tape=self.prefix[r,np.minimum(at,self.sizes[r])]
        if old.any() and (np.any(tape[old,0]!=head[old,1]) or np.any(tape[old,2]!=head[old,3])):
            raise ValueError("prefix has changed legal tree")
        j=q[:,0].long();player=q[:,1].long();arm=j%self.b;root=j//self.b
        ek=2*j+player
        logits,m,emb=direct(self.model,g,x,y,ep,pad,self.mem[ek])
        self.mem[ek]=m
        logits=logits.masked_fill(pad,-torch.inf)
        base=logits.argmax(1)
        focal=player==self.focus[root]
        aux=slab[:,end:].to("cuda")
        flow=aux[:,-2*a:].view(len(j),a,2).long()
        tokens=flow[:,:,0];continuity=flow[:,:,1]
        main=torch.from_numpy(point).to("cuda")
        if point.any() and not focal[main].all():raise ValueError("wrong replay player")
        # The archive can establish only a necessary condition. The
        # current engine determines whether the very same source really
        # has all the reported alternatives. Reject the whole opening if not.
        self.support[j]&=~main|(tokens.amax(1)>=self.k)
        alternative=((arm-1)//3)+1
        dynamic=(arm-1)%3
        take=main&(arm>0)&self.support[j]
        selected=logits.masked_fill(tokens!=alternative[:,None],-torch.inf).argmax(1)
        move=torch.where(take,selected,base)
        # Compare free continuation, first available exercise and deferral
        # of the first voluntary use through the current turn. When there is
        # no other choice, the move is never suppressed.
        family=focal & self.captured[j] & (arm>0)
        row=torch.arange(len(j),device="cuda")
        disposable=continuity>0
        legal=(continuity==1)&~pad
        option=legal.any(-1)
        self.presented[j]|=family & option
        exercise=family&(dynamic==1)&option&~self.traded[j]
        candidate=logits.masked_fill(~legal,-torch.inf).argmax(1)
        release=exercise&(candidate!=base)
        move=torch.where(exercise,candidate,move)
        usable=~disposable&~pad
        turn=q[:,4].long()
        would=disposable[row,base]
        defer=family&(dynamic==2)&would&usable.any(1)&((self.delay[j]<0)|(turn==self.delay[j]))
        self.delay[j]=torch.where(defer,turn,self.delay[j])
        self.forced[j]|=family&would&~usable.any(1)
        move=torch.where(defer,logits.masked_fill(~usable,-torch.inf).argmax(1),move)
        self.traded[j]|=family&disposable[row,move]
        initial=(release|defer)&~self.changed[j]
        self.changed[j]|=initial
        self.captured[j]|=main&self.support[j]
        self.seen[j]+=main.long()
        # Save just one observation per fork and any first later divergence.
        # Every record is made BEFORE the terminal result is known.
        if point.any() or initial.any():
            ext=aux[:,:-2*a].view(len(j),e+a,24)
            objects=torch.cat((x,ext[:,:e]),2);actions=torch.cat((y,ext[:,e:]),2)
            take=main|initial
            v=describe(g[take],objects[take],actions[take],ep[take],emb[take],move[take],base[take])
            if not self.buf:self.buf={k:torch.zeros(len(self.cursor),v.shape[1],device="cuda") for k in ("offer","later")}
            self.buf["offer"][j[main]]=v[main[take]]
            self.buf["later"][j[initial]]=v[initial[take]]
        chosen=move.int().cpu().numpy()
        chosen[old]=tape[old,3]
        return chosen

    def write(self,path):
        if (self.seen!=1).any():raise ValueError("incomplete transaction")
        def cpu(t):return t.detach().cpu().numpy()
        np.savez_compressed(path,**{k:cpu(v.half()) for k,v in self.buf.items()},changed=cpu(self.changed),
            presented=cpu(self.presented),deferred=cpu(self.delay),forced=cpu(self.forced),traded=cpu(self.traded))


def compare(s,t,use):
    return dict(n=int(use.sum()),gain=int(((s>t)&use).sum()),loss=int(((s<t)&use).sum()),
                equal=int(((s==t)&use).sum()))


def commitments(arena,records,b):
    def key(t):return t["game"] if "game" in t else t["stamp"]["i"]*b+t["stamp"]["lseat"]
    checked=set()
    with gzip.open(arena/"private_steps.jsonl.gz","rt") as f:
        for idx,game in itertools.groupby(map(json.loads,f),key):
            want=records[idx//b]
            for l,event in enumerate(game):
                if l<len(want["prefix"]):continue
                x=event["stamp"]
                if x["step"]!=want["step"] or visible_key(x)!=want["visible"]:
                    raise ValueError("revisit visible information set changed")
                checked.add(idx);break
    if len(checked)!=b*len(records):raise ValueError("missed opening")
    return len(checked)

def run(c):
    torch.set_num_threads(1)
    meta=json.loads((c.index/"manifest.json").read_text())
    archive=c.index/"prefixes.json.gz"
    if not meta["training_only"] or meta["schema"]!="public-transaction-prefix-v1" or \
       meta["sha"]!=sha(archive) or meta["actor"]!=sha(c.init):raise ValueError("training sources only")
    with gzip.open(archive,"rt") as f:records=json.load(f)
    if len(records)!=meta["count"] or len({(r["seed"],r["opening"]) for r in records})!=len(records):
        raise ValueError("one opening one decision")
    if c.classes:records=[r for r in records if r["kind"] in c.classes]
    if not records:raise ValueError("empty selection")
    c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    table=c.out/"semantics.bin";semantics(table,bank)
    model,info=load_v8_checkpoint(c.init,"cuda")
    verify_rule_compatibility(bank,None,ckpt_meta=info)
    if any(v["rules"]!=bank.rules_hash for v in meta["cohorts"]):raise ValueError("mixed rules")
    save(c.out/"protocol.json",dict(engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),code=sha(__file__),
         split="train",same_source=meta.get("same_source",False),classes=c.classes,cohort=meta["sha"],actor=sha(c.init),rules=bank.rules_hash,
         scope="acquisition crossed with free, first exercise and defer-first-use; no test eras"))
    counts=sum(1+3*r["kind"] for r in records)
    total=0;all_stats={}
    for k in (3,2):
        origins=[r for r in records if r["kind"]==k]
        if not origins:continue
        n=len(origins);b=1+3*k
        folder=c.out/str(k);folder.mkdir()
        index=folder/"index.bin"
        np.array([[r["seed"],r["opening"],r["seat"],r["step"]] for r in origins],"<i4").tofile(index)
        cfg=folder/"owner.bin"
        seats=np.array([r["seat"] for r in origins])
        np.stack((np.repeat(seats,b),np.zeros(n*b),np.zeros(n*b),np.full(n*b,255)),1).astype("u1").tofile(cfg)
        policy=ReplayFork(model,origins,k)
        def report(out,rows,done,requested,seconds):
            save(c.job/"public.json",dict(phase="collect",generation=9,roots=total+done,requested=counts,
                 games=total+done,workers=c.workers,steps=rows))
            print("REVISIT",k,done,requested,"seconds",round(seconds,2),flush=True)
        path=folder/"arena"
        result,timing=game_stream(path,bank,table,c.seed+k,n,c.lanes,c.workers,"frontier",policy,report,
                        branches=b,guide=cfg,details=True,revisit=index,same_source=meta.get("same_source",False))
        checked=commitments(path,origins,b)
        feats=folder/"decisions.npz";policy.write(feats)
        winner=result[:,1].reshape(n,b)
        supported=policy.support.cpu().numpy().reshape(n,b).all(1)
        valid=(winner!=-1)&supported[:,None]
        score=np.where(winner==-2,0,np.where(winner==seats[:,None],1,-1))
        np.savez_compressed(folder/"payoff.npz",valid=valid,score=score.astype("i1"))
        a=score[:,1:].reshape(n,k,3)
        usable=valid[:,1:].reshape(n,k,3)
        free=a[:,:,0];available=usable[:,:,0]
        differing=(np.ptp(free,axis=1)>0)&available.all(1)
        complete=usable.all((1,2))&valid[:,0]
        changed=policy.changed.cpu().numpy().reshape(n,b)[:,1:].reshape(n,k,3)
        compare_later={mode:compare(a[:,:,i],free,available&usable[:,:,i]&changed[:,:,i])
                         for i,mode in ((1,"exercise"),(2,"defer"))}
        stats=dict(n=n,unsupported=int((~supported).sum()),checked=checked,complete=int(complete.sum()),games=n*b,unknown=int((~valid).sum()),
                  products_matter=int(differing.sum()),different_any=int(((np.ptp(score,axis=1)>0)&complete).sum()),
                  natural_rescue=int(((score[:,0]==-1)&(score[:,1:].max(1)==1)&complete).sum()),
                  changed=compare_later,seconds=timing["seconds"],data=sha(feats),result=sha(folder/"payoff.npz"),
                  openings=sha(index),log=sha(path/"games.jsonl"))
        print("SEALED",k,stats,flush=True)
        save(folder/"summary.json",stats)
        all_stats[str(k)]=stats
        total+=n*b
    save(c.out/"summary.json",dict(cores=all_stats,physical=total,openings=len(records),mode="public paired contrasts"))
    save(c.job/"public.json",dict(phase="done",generation=9,roots=total,requested=counts,games=total))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","index","init","bank"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--workers",type=int,default=7);p.add_argument("--lanes",type=int,default=192)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--classes",type=int,choices=[2,3],nargs="+")
    run(p.parse_args())

