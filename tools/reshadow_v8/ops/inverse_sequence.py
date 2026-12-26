"""Fit a reverse, ordered endpoint decoder across real self-play turns.

Four reverse slots denote parts of the actor's eventual winning turn. At
training time their targets are anonymous public legal moves. There is no
teacher-forcing: predicted slots, not labels, are fed to the actor. Earlier
turns learn how to prepare the *same* terminal suffix; ordinary lost positions
teach the model to abstain. The deployment API consumes public tensors only.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from finish_sequence import block,anonymous,endings
from wave import save,sha

STEPS=4
VERSION="ordered-goal-decoder-v1"

class Inverse(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.norm=nn.LayerNorm(192)
        self.actor=block(207,d)
        self.objects=block(51,d)
        self.scene=block(3*d,d)
        self.mobile=block(166,d)
        self.items=block(4*d,d)
        self.position=block(3*d,d)
        self.distance=nn.Linear(d,4)
        self.eligible=nn.Linear(d,3)
        self.actions_left=nn.Linear(d,12)
        self.contract=block(d+16,d)
        self.step=nn.Embedding(STEPS,d)
        self.decompose=block(d*3,d)
        self.recognize=nn.Linear(d,166)
        self.amend=block(166,d)
        self.return_gate=nn.Linear(2*d,d)
        self.fuse=block(2*d,d)
        self.role=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,1))
        self.choose=block(d*7,d)
        self.start=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.095),nn.Linear(d,6))
        self.register_buffer("number",torch.arange(STEPS))
    @staticmethod
    def pool(y,pad):
        return (y.masked_fill(pad[:,:,None],0.).sum(1)/(~pad).sum(1,keepdim=True).clamp_min(1),
                y.masked_fill(pad[:,:,None],-1.e3).amax(1))
    def forward(self,g,x,y,z,ep,bad):
        actor=self.actor(torch.cat((g[:,:15],self.norm(z)),1))
        entities=self.objects(torch.cat((x[:,:,:17],x[:,:,18:]),2))
        summary=self.scene(torch.cat((actor,*self.pool(entities,ep)),1))
        item=self.mobile(anonymous(y))
        def source(slot):
            col=(y[:,:,slot]*32).round().long()
            return F.pad(entities,(0,0,1,0)).gather(1,col[:,:,None].expand_as(item))
        role=self.items(torch.cat((item,source(12),source(13),item*summary[:,None]),2))
        now=self.position(torch.cat((summary,*self.pool(role,bad)),1))
        turns=self.distance(now)
        remaining=self.actions_left(now)
        gate=self.eligible(now)
        target=self.contract(torch.cat((now,turns.softmax(1),remaining.softmax(1)),1))
        time=self.step(self.number)
        memory=target;predicted=[];intent=[]
        for k in range(STEPS):
            state=self.decompose(torch.cat((memory,now,time[k][None].expand_as(memory)),1))
            token=self.recognize(state)
            predicted.append(token)
            vector=self.amend(token)
            w=self.return_gate(torch.cat((state,vector),1)).sigmoid()
            memory=w*state+(1.-w)*vector
            intent.append(memory)
        future=torch.stack(intent,1)
        # Reverse slots beyond the remaining sequence can be ignored.
        # The slot score and the estimated distance are both predicted.
        use=self.role(future).squeeze(2)
        p=remaining.softmax(1)
        continuation=1.-p[:,:STEPS].cumsum(1)+p[:,:STEPS]
        link=(use+continuation.clamp_min(.0001).log()).softmax(1)
        current=(future*link[:,:,None]).sum(1)
        goal=self.fuse(torch.cat((current,target),1))
        focus=goal[:,None].expand_as(role)
        plan=now[:,None].expand_as(role)
        at_end=future[:,0,None].expand_as(role)
        q=self.choose(torch.cat((item,role,plan,focus,role*focus,role*at_end,item*plan),2))
        logits=self.start(q).masked_fill(bad[:,:,None],-1.e4)
        return logits,turns,gate,remaining,torch.stack(predicted,1)

def rank(model,g,x,y,ctx,ep,pad,prior):
    m,tt,change,count,_=model(g.float(),x.float(),y.float(),ctx.float(),ep,pad)
    probability=tt.softmax(1)
    phase=probability[:,:3].argmax(1)
    lookup=phase[:,None,None].expand(-1,m.shape[1],1)
    independent=m[:,:,:3].gather(2,lookup).squeeze(2).masked_fill(pad,-1.e4)
    score=(prior.float()+2.*m[:,:,3:].gather(2,lookup).squeeze(2)).masked_fill(pad,-1.e4)
    same=independent.argmax(1)==score.argmax(1)
    policy=independent.softmax(1)*score.softmax(1)
    best,action=policy.max(1)
    likely=change.sigmoid().gather(1,phase[:,None]).squeeze(1)
    success=probability.gather(1,phase[:,None]).squeeze(1)
    quality=success*best.sqrt().sqrt()*(.4+.6*likely.sqrt())*(.55+.45*same.float())
    return action,phase,quality,success,count.argmax(1)

class Part:
    def __init__(self,path,c):
        read=lambda name:json.loads((path/name).read_text())
        cfg=read("protocol.json");s=read("summary.json");design=read("arena/design.json")
        if not (cfg["split"]=="train" and cfg["learn_live"] and not cfg["evidence"]
                  and design["training_critic"] and cfg["seed"]==design["seed"] and
                  cfg["weights"]==sha(c.init) and s["unknown"]==s["incomplete"]==0
                  and s["complete"]==s["deals"] and s["teacher"]["file"]==sha(path/"playbook.npz")):
            raise ValueError("inconsistent trajectory")
        with np.load(path/"playbook.npz",allow_pickle=False) as data:
            raw={k:data[k] for k in ("x","y","g","a","p")}
            actual=data["actual"].astype(np.int32)
            h=data["h"].astype(np.int32);r=data["outcome"].astype(np.int16)
        owner=np.repeat(read("assignment.json")["seat"],2)
        terminal=endings(path,r,owner)
        gid=h[:,0]
        phase=terminal[gid]-h[:,1]
        ok=(phase>=0)&(phase<=2)
        done=phase==0
        goal=np.where(ok,phase,3)
        # Store at most four observed suffix slots for each physical game,
        # not a copy for every prefix. Only the target side reads them.
        actions=h[:,3];ix=actual+np.r_[0,actions.cumsum()[:-1]]
        last=np.zeros((len(r),STEPS,172),np.float16)
        lengths=np.zeros(len(r),np.int32)
        for i in np.flatnonzero(done)[::-1]:
            game=gid[i]
            if lengths[game]<STEPS:last[game,lengths[game]]=raw["y"][ix[i]]
            lengths[game]+=1
        # Count unforced future choices, including the present choice.
        # A winning turn made exclusively of forced actions gives no
        # policy target for the earlier preparations.
        ok&=lengths[gid]>0
        goal[~ok]=3
        ids=np.flatnonzero(ok)
        order=ids[::-1][np.argsort(gid[ids[::-1]],kind="stable")]
        runs=np.r_[0,np.flatnonzero(np.diff(gid[order]))+1]
        left=np.zeros(len(gid),int)
        left[order]=np.arange(len(order))-np.maximum.accumulate(np.where(np.isin(np.arange(len(order)),runs),np.arange(len(order)),0))
        slots=np.minimum(left+1,lengths[gid])
        same=actual==h[:,4]
        better=r[gid]>r[gid^1]
        raw.update(last=last,game=gid,slots=slots,phase=goal,left=left.clip(0,11),
                   action=actual,prior=h[:,4],gain=better,amend=(~same)&ok)
        dev=np.random.default_rng(302441+cfg["seed"]).permutation(s["deals"])%6==0
        valid=dev[gid//2]
        used=~valid
        self.names=path.name;self.rules=cfg["bank"]
        self.shape=(h[:,2],h[:,3])
        self.host=raw
        self.hold=np.flatnonzero(valid)
        self.hold=self.hold[np.argsort(h[self.hold,3])]
        self.groups=[np.flatnonzero(used&m) for m in
            (np.ones_like(used),done,ok&~same&done,ok&(phase>0),ok&~same&(phase>0),ok&~same&better)]
        if not len(self.groups[0]):raise ValueError("no examples")
        self.report=dict(name=path.name,source=s["teacher"]["file"],positions=len(h),train=int(used.sum()),
             held=int(valid.sum()),games=len(r),endpoints=int((lengths>0).sum()),
             horizons=np.bincount(goal[used],minlength=4).tolist(),classes=list(map(len,self.groups)))
    def mount(self):
        self.bank={k:torch.from_numpy(v).cuda() for k,v in self.host.items()}
        self.start=[torch.as_tensor(np.r_[0,w.cumsum()[:-1]],device="cuda") for w in self.shape]
        self.n=[torch.tensor(w,device="cuda") for w in self.shape]
    def release(self):
        self.bank=None;self.start=None;self.n=None
    def batch(self,ids):
        j=torch.as_tensor(ids,device="cuda")
        def span(k):
            v=torch.arange(max(1,int(self.shape[k][ids].max())),device="cuda")
            mask=v[None]>=self.n[k][j,None]
            index=(self.start[k][j,None]+v[None]).masked_fill(mask,0)
            return index,mask
        x,ep=span(0);y,pad=span(1)
        b=self.bank
        inputs=b["g"][j].float(),b["x"][x].float(),b["y"][y].float().masked_fill(pad[:,:,None],0.),b["a"][j].float(),ep,pad
        score=b["p"][y].float().masked_fill(pad,-1.e4)
        tags={k:b[k][j] for k in ("slots","phase","left","action","prior","gain","amend")}
        tags["end"]=anonymous(b["last"][b["game"][j].long()].float())
        return inputs,score,tags
    def sample(self,rng,size):
        take=(int(.39*size),int(.14*size),int(.16*size),int(.125*size),int(.105*size))
        return np.concatenate([rng.choice(bag if len(bag) else self.groups[0],n)
            for bag,n in zip(self.groups,(*take,size-sum(take)))])
def loss(model,batch):
    inputs,prior,tags=batch
    decision,turns,admit,left,suffix=model(*inputs)
    n=len(turns);row=torch.arange(n,device="cuda")
    goal=tags["phase"].long();time=goal.clamp_max(2)
    action=tags["action"].long()
    pos=goal<3
    # Natural probability estimates use only the non-enriched prefix.
    regular=max(1,int(.39*n))
    occurrence=F.cross_entropy(turns[:regular],goal[:regular])
    stamp=(torch.arange(3,device="cuda")[None]==goal[:,None])&tags["amend"][:,None]
    acceptance=F.binary_cross_entropy_with_logits(admit[:regular],stamp[:regular].float(),
                     pos_weight=admit.new_full((3,),12.))
    def avg(cost,mass):
        return (cost*mass).sum()/mass.sum().clamp_min(1.)
    far=F.cross_entropy(left,tags["left"].long(),reduction="none")
    allowed=(torch.arange(STEPS,device="cuda")[None]<tags["slots"][:,None])&pos[:,None]
    reconstruction=F.smooth_l1_loss(suffix,tags["end"],beta=.07,reduction="none").mean(2)
    j=time[:,None,None].expand(-1,decision.shape[1],1)
    logits=decision[:,:,:3].gather(2,j).squeeze(2)
    assisted=prior+2.*decision[:,:,3:].gather(2,j).squeeze(2)
    out=F.cross_entropy(logits,action,reduction="none")
    fix=F.cross_entropy(assisted,action,reduction="none")
    # Positive examples from a changed decision that rescued a sibling
    # receive higher influence. No extra reward for any shape or damage.
    change=tags["amend"].float()
    trust=pos.float()*(1.+.5*tags["gain"].float()*change)
    prior_log=prior.log_softmax(1)
    drift=avg((prior_log.exp()*(prior_log-assisted.log_softmax(1))).sum(1),(~pos).float())
    return (avg(out+.66*fix,trust)+.36*drift+.8*occurrence+.23*acceptance+
        .20*avg(far,pos.float())+4.*avg(reconstruction,allowed.float()))

@torch.inference_mode()
def examine(model,ds):
    model.eval()
    collected=[]
    for d in ds:
        d.mount()
        for start in range(0,len(d.hold),256):
            inputs,prior,t=d.batch(d.hold[start:start+256])
            action,phase,quality,reach,remain=rank(model,*inputs,prior)
            collected.append(torch.stack((action,phase,quality,reach,remain,t["phase"],t["prior"],t["action"]),1).cpu().numpy())
        d.release()
    action,phase,quality,reach,remain,true,base,play=np.concatenate(collected).T
    # Pick trade-offs from training-internal decision accuracy only.
    # Actual win comparisons use a fresh physical grid in another task.
    def stats(end):
        relevant=true==0 if end else ((true>0)&(true<3))
        idx=phase==0 if end else phase>0
        rows=[]
        for cutoff in (.025,.05,.08,.12,.16,.2,.26,.32,.38,.44,.5,.6,.7):
            change=idx&(action!=base)&(quality>=cutoff)
            rescued=change&relevant&(action==play)
            moved=change&relevant&(base==play)
            risk=change&~relevant
            value=rescued.sum()-moved.sum()-.15*risk.sum()
            rows.append(dict(cut=cutoff,changed=int(change.sum()),imitation_gain=int(rescued.sum()),
                   cost=int(moved.sum()),off_window=int(risk.sum()),score=float(value)))
        winner=max(rows,key=lambda q:q["score"])
        return dict(current=int((relevant&(base==play)).sum()),windows=int(relevant.sum()),
          fallback=(.6 if end else .32),winner=winner,curve=rows)
    return dict(rows=len(true),end=stats(True),setup=stats(False))

def train(c):
    c.out.mkdir()
    torch.set_num_threads(1);torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed+1903)
    save(c.out/"protocol.json",dict(version=VERSION,steps=c.steps,seed=c.seed,width=c.width,batch=c.batch,
             anchor=sha(c.init),code=sha(__file__),split="train",source="actual public controlled turns"))
    parts=[];stamps=set()
    for k,path in enumerate(c.streams):
        d=Part(path,c)
        if d.report["source"] in stamps:raise ValueError("duplicate trajectory source")
        stamps.add(d.report["source"])
        print("REVERSE",d.names,d.report["horizons"],d.report["classes"][-1],flush=True)
        parts.append(d)
        save(c.job/"public.json",dict(generation=36,phase="collect",roots=k+1,requested=len(c.streams)))
    model=Inverse(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=c.rate,fused=True,weight_decay=.035)
    sched=torch.optim.lr_scheduler.OneCycleLR(opt,c.rate,total_steps=c.steps,pct_start=.095)
    start=0;cycles=0
    while start<c.steps:
        for ix in rng.permutation(len(parts)):
            d=parts[ix];d.mount()
            todo=min(c.steps-start,c.window)
            for j in range(todo):
                start+=1
                ids=d.sample(rng,c.batch)
                opt.zero_grad(set_to_none=True)
                with torch.autocast("cuda",dtype=torch.bfloat16):err=loss(model,d.batch(ids))
                err.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.2,error_if_nonfinite=True)
                opt.step();sched.step()
                if start%100==0 or start in (1,c.steps):
                    v=round(float(err),6)
                    save(c.job/"public.json",dict(generation=36,phase="train",steps=start,roots=start,
                                  requested=c.steps,loss=v,batches=start))
                    print("INVERSE",start,c.steps,v,flush=True)
            d.release()
            if start==c.steps:break
        cycles+=1
        state=dict(model=model.state_dict(),cycle=cycles,step=start,opt=opt.state_dict(),
             rng=rng.bit_generator.state,cuda_rng=torch.cuda.get_rng_state(),torch_rng=torch.get_rng_state(),
             sched=sched.state_dict(),recipe=sha(c.out/"protocol.json"))
        tmp=c.out/"restart.next"
        torch.save(state,tmp);tmp.replace(c.out/"restart.pt")
    metrics=examine(model,parts)
    path=c.out/"inverse.pt"
    pick=lambda k:metrics[k]["winner"]["cut"] if metrics[k]["winner"]["score"]>0 else metrics[k]["fallback"]
    torch.save(dict(version=VERSION,source=sha(__file__),anchor=sha(c.init),steps=c.steps,width=c.width,
        state=model.state_dict(),end=pick("end"),setup=pick("setup"),bank=parts[0].rules),path)
    summary=dict(steps=c.steps,cycles=cycles,parameters=sum(p.numel() for p in model.parameters()),
        lessons=sum(p.report["train"] for p in parts),streams=[p.report for p in parts],
        peak=torch.cuda.max_memory_allocated(),sha=sha(path),training=sha(c.out/"restart.pt"),held=metrics)
    save(c.out/"summary.json",summary)
    print("SEALED",summary["lessons"],metrics["end"]["winner"],metrics["setup"]["winner"],flush=True)
    save(c.job/"public.json",dict(phase="done",generation=36,steps=c.steps,roots=c.steps,
                        requested=c.steps,batches=c.steps,loss=v))
if __name__=="__main__":
    a=argparse.ArgumentParser()
    for key in ("job","out","init"):a.add_argument("--"+key,type=Path,required=True)
    for key in ("steps","seed","batch","window","width"):a.add_argument("--"+key,type=int,required=True)
    a.add_argument("--rate",type=float,default=.0009)
    a.add_argument("--streams",type=Path,nargs="+",required=True)
    train(a.parse_args())
