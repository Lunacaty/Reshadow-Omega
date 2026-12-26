"""Learn a public sequential completion model from real terminal events.

Only observed engine wins on the same own turn are positives. Other states
are exposure to a non-finish under the actual policy, NOT proof that no win
was possible. A recurrent turn transcript and an incidence-aware action graph
model the sequence, instead of individual teacher corrections. No reward for
any named effect, card, deck or intermediate damage.
"""
from pathlib import Path
import argparse,gzip,json,hashlib
from collections import Counter
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha

SPAN=10
EVENT=56


def read_trajectory(path,rng):
    cfg=json.loads((path/"protocol.json").read_text())
    design=json.loads((path/"arena/design.json").read_text())
    s=json.loads((path/"summary.json").read_text())
    if cfg["split"]!="train" or not cfg["extended"] or design["mode"]!="frontier" or design.get("revisit"):
        raise ValueError("only train-grid live play")
    if sha(path/"actions.npy.gz")!=s["archive"] or sha(path/"returns.npz")!=s["returns"]:
        raise ValueError("incomplete collection")
    with np.load(path/"returns.npz",allow_pickle=False) as v:
        valid=v["valid"]&v["retain"]
        won=v["score"]==1
    n,b=valid.shape
    final={}
    with gzip.open(path/"arena/private_steps.jsonl.gz","rb") as f:
        for raw in f:
            if not (b'"terminal":true' in raw or b'"terminal": true' in raw):continue
            record=json.loads(raw)
            if not record["terminal"]:continue
            info=record["stamp"]
            gid=info["i"]*b+info["lseat"]
            if gid in final:raise ValueError("several terminal moves")
            final[gid]=(info["seat"],info["turn"])
    if not final:raise ValueError("empty terminal evidence")
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x,y,extra,more=[np.load(f,allow_pickle=False) for _ in range(6)]
    if len(h)!=s["saved_rows"] or h.shape[1]!=8:raise ValueError("missing public reference")
    order=np.argsort(h[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    off=h[:,2:4].cumsum(0)-h[:,2:4]
    flag=(rng.permutation(n)%9)==0
    rows=[];stats=Counter()
    events=np.concatenate((g,y[off[:,1]+h[:,5],:16],more[off[:,1]+h[:,5]]),1).astype("f2")
    for i in range(n):
        seen=set();candidate=[];negative=[]
        for arm in np.flatnonzero(valid[i]):
            gid=i*b+arm
            ids=order[cuts[gid]:cuts[gid+1]]
            if not len(ids) or gid not in final:continue
            seat,t=final[gid]
            actor=int(h[ids[0],1])
            turns=h[ids,4]
            won_here=won[i,arm] and seat==actor
            for z in (t,t-1,t-2):
                take=ids[turns==z]
                if not len(take):continue
                success=bool(won_here and z==t)
                # Do not insert duplicate branches with the same public
                # action path and exact same origin into the sampling bag.
                fingerprint=(success,events[take].tobytes(),h[take,5].tobytes())
                if fingerprint in seen:continue
                seen.add(fingerprint)
                (candidate if success else negative).append(take)
        # Keep complete sequences, including all non-forced prompts. Include
        # both successful and missed exchanges at a similar game stage.
        if len(negative)>len(candidate)+2:
            negative=[negative[k] for k in rng.choice(len(negative),len(candidate)+2,replace=False)]
        for positive,sequences in ((True,candidate),(False,negative)):
            for sequence in sequences:
                stats["positiveTurns" if positive else "controlTurns"]+=1
                for step,k in enumerate(sequence):
                    lo,at=off[k]
                    end=lo+h[k,2];last=at+h[k,3]
                    prior=np.zeros((SPAN,EVENT),dtype="f2")
                    journal=events[sequence[max(0,step-SPAN):step]]
                    if len(journal):prior[-len(journal):]=journal
                    obj=np.concatenate((x[lo:end],extra[lo:end]),1)
                    action=np.concatenate((y[at:last],more[at:last]),1)
                    target=min(10,len(sequence)-step) if positive else 0
                    rows.append((g[k].copy(),obj,action,int(h[k,7]),int(h[k,5]),prior,target,bool(flag[i])))
                    stats["observed"]+=1
                    if positive and h[k,7]!=h[k,5]:stats["newWinChoices"]+=1
                    if positive and step==0:stats["naturalStarts"]+=1
    stats.update(openings=n,terminals=len(final))
    print("TURN",path.name,dict(stats),flush=True)
    return rows,dict(group=path.name,seed=cfg["seed"],actor=cfg["actor"],rules=cfg["bank"],
                     archive=s["archive"],returns=s["returns"],stats=dict(stats))


class Corpus:
    def __init__(self,rows):
        gpu=lambda a:torch.as_tensor(a,device="cuda")
        self.counts=np.asarray([(len(x[1]),len(x[2])) for x in rows])
        self.sizes=gpu(self.counts);self.offset=gpu(self.counts.cumsum(0)-self.counts)
        self.g=gpu(np.stack([x[0] for x in rows]))
        self.items=gpu(np.concatenate([x[1] for x in rows]))
        self.moves=gpu(np.concatenate([x[2] for x in rows]))
        self.base=gpu([x[3] for x in rows])
        self.chosen=gpu([x[4] for x in rows])
        self.history=gpu(np.stack([x[5] for x in rows]))
        self.target=gpu([x[6] for x in rows])
        hold=np.asarray([x[7] for x in rows])
        distance=self.target.cpu().numpy()
        edit=(self.chosen!=self.base).cpu().numpy()
        self.bags=[np.flatnonzero(v&~hold) for v in ((distance>0)&edit,(distance>0)&~edit,distance==0)]
        self.held=np.flatnonzero(hold)
    def get(self,ids):
        dev=self.g.device
        z=torch.as_tensor(ids,device=dev)
        def read(data,k):
            size=int(self.counts[ids,k].max())
            j=torch.arange(size,device=dev)[None,:]
            mask=j>=self.sizes[z,k,None]
            return data[self.offset[z,k,None]+j.masked_fill(mask,0)].float(),mask
        x,ep=read(self.items,0);a,pad=read(self.moves,1)
        return (self.g[z].float(),x,a,ep,pad,self.base[z],self.history[z].float()),self.target[z],self.chosen[z]

class Finisher(nn.Module):
    """An own-turn GRU, an action-object graph and a distance distribution."""
    def __init__(self,width):
        super().__init__()
        d=width
        self.history=nn.GRU(EVENT,d,batch_first=True)
        def project(x):return nn.Sequential(nn.Linear(x,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.item=project(76);self.action=project(196)
        self.global_state=project(6*d+16)
        self.condition=nn.Linear(d,d)
        self.attend=nn.Linear(d,d)
        self.contact=project(6*d)
        self.update=project(4*d)
        self.distance=nn.Linear(d,11)
        self.edit=nn.Linear(d,1)
        self.readout=nn.Sequential(nn.Linear(4*d,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.06),nn.Linear(d,1))
    def forward(self,g,x,y,ep,pad,base,history):
        _,hidden=self.history(history)
        h=hidden[0]
        item=self.item(x).masked_fill(ep[:,:,None],0.)
        verb=self.action(y)
        r=torch.arange(len(g),device=g.device)
        anchor=verb[r,base]
        sides=torch.stack(((x[:,:,0]>0)&(x[:,:,1]>0),(x[:,:,0]>0)&(x[:,:,2]>0),
                         (x[:,:,0]<0)&(x[:,:,2]>0)),1)&~ep[:,None]
        zone=sides.float()@item
        best=verb.masked_fill(pad[:,:,None],-1e4).amax(1)
        state=self.global_state(torch.cat((g,zone.flatten(1),best,anchor,h),1))
        q=self.condition(state)
        key=item.transpose(1,2)
        weights=(self.attend(verb+q[:,None])@key)*item.size(2)**-.5
        link=weights.masked_fill(ep[:,None],-1e4).softmax(2)@item
        def incidence(u):
            edge=(u[:,:,None]==x[:,None,:,17])&(u[:,:,None]>0)&~ep[:,None]
            return edge.float()@item
        s=incidence(y[:,:,12]);t=incidence(y[:,:,13])
        diff=verb-anchor[:,None]
        active=self.contact(torch.cat((verb,diff,diff*link,link*q[:,None],s,t),2))
        evidence=active.masked_fill(pad[:,:,None],-1e4).amax(1)
        lat=self.update(torch.cat((state,evidence,state*evidence,h),1))
        scores=self.readout(torch.cat((active,active*lat[:,None],diff*lat[:,None],verb),2)).squeeze(2)
        options=pad.scatter(1,base[:,None],True)
        return self.distance(lat),self.edit(lat).squeeze(1),scores.masked_fill(options,-1e4)


def confidence(dist,gate):
    # Positive evidence for a same-turn terminal AND for a deviation.
    a=dist[:,1:].logsumexp(1)-dist[:,0]
    return F.logsigmoid(a)+F.logsigmoid(gate)


def load_finish(path,reference,bank):
    x=torch.load(path,map_location="cuda",weights_only=True)
    if x["architecture"]!="whole-turn-gru-v1" or x["actor"]!=reference or x["rules"]!=bank:
        raise ValueError("incompatible decision graph")
    net=Finisher(x["width"]).cuda()
    net.load_state_dict(x["state"]);net.eval()
    return net,x


@torch.inference_mode()
def calibrate(net,data):
    net.eval()
    metrics=[]
    order=data.held[np.argsort(data.counts[data.held,1])]
    for start in range(0,len(order),48):
        pos=order[start:start+48]
        args,d,chosen=data.get(pos)
        dist,gate,rank=net(*args)
        metrics.append(torch.stack((confidence(dist,gate),d,(args[-2]!=chosen),rank.argmax(1)==chosen),1).cpu().numpy())
    score,observed,edit,aligned=np.concatenate(metrics).T
    options=[]
    for p in (.10,.18,.25,.32,.4,.5,.6,.7,.8,.9):
        use=score>np.log(p)
        win=observed>0
        good=int((use&win&(edit>0)&(aligned>0)).sum())
        wrong=int((use&win&(aligned<1)).sum())
        missed=int((use&~win).sum())
        options.append(dict(p=p,eligible=int(use.sum()),needed=int((win&(edit>0)).sum()),
                            observed_match=good,conflicting=wrong,other=missed))
    choice=max(options,key=lambda x:(x["observed_match"]-x["conflicting"]-.2*x["other"],x["p"]))
    print("ADMISSION",choice,flush=True)
    return dict(count=len(score),threshold=choice["p"],control=options)


def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);r=np.random.default_rng(c.seed)
    c.out.mkdir()
    evidence=[];rows=[]
    for k,p in enumerate(c.sources):
        samples,receipt=read_trajectory(p,r);rows.extend(samples);evidence.append(receipt)
        save(c.job/"public.json",dict(phase="collect",generation=11,roots=k+1,requested=len(c.sources),steps=len(rows)))
        del samples
    if (len({x["actor"] for x in evidence})!=1 or len({x["rules"] for x in evidence})!=1
        or len({x["seed"] for x in evidence})!=len(evidence)):
        raise ValueError("source family")
    train=Corpus(rows);del rows
    n=list(map(len,train.bags))
    print("EXPOSURE",n,"hold",len(train.held),flush=True)
    if not min(n):raise ValueError("missing terminal observations")
    # Equal expected count of event edits, ordinary event choices and
    # twice as many non-finish observations. Use matched case weights so
    # logits preserve their observed odds among these complete turns.
    factors=torch.tensor(n,device="cuda")/sum(n)
    net=Finisher(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=c.lr,weight_decay=.015)
    log=[]
    for step in range(1,c.steps+1):
        idx=np.concatenate([r.choice(pool,c.batch*mul) for pool,mul in zip(train.bags,(1,1,2))])
        parts=4 if len(idx)*np.prod(train.counts[idx].max(0))>95000 else 1
        sorter=np.argsort(train.counts[idx,1])
        opt.zero_grad(set_to_none=True)
        stats=torch.zeros(3,device="cuda")
        for chunk in np.split(sorter,parts):
            args,d,choice=train.get(idx[chunk])
            dist,gate,rank=net(*args)
            cls=torch.as_tensor(chunk//c.batch,device="cuda").clamp(max=2)
            weight=factors[cls]/torch.where(cls==2,2*c.batch,c.batch)
            hazard=(F.cross_entropy(dist,d,reduction="none")*weight).sum()
            change=(F.binary_cross_entropy_with_logits(gate,(choice!=args[-2]).float(),reduction="none")
                    *weight*(d>0)).sum()/(factors[0]+factors[1])
            policy=(F.cross_entropy(rank,choice,reduction="none")*(cls==0)).sum()/c.batch
            loss=hazard+change+policy
            if not torch.isfinite(loss):raise ValueError("invalid gradient")
            loss.backward()
            stats+=torch.stack((hazard,change,policy)).detach()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if step==1 or step%120==0 or step==c.steps:
            log.append(dict(step=step,distance=float(stats[0]),departure=float(stats[1]),policy=float(stats[2])))
            print("LEARN",log[-1],flush=True)
            save(c.job/"public.json",dict(phase="train",generation=11,steps=step,roots=step,requested=c.steps))
    metric=calibrate(net,train)
    info=dict(architecture="whole-turn-gru-v1",actor=evidence[0]["actor"],rules=evidence[0]["rules"],
        origins=evidence,source=sha(__file__),observed=n,calibration=metric,width=c.width,
        seed=c.seed,steps=c.steps,batch=c.batch,lr=c.lr)
    target=c.out/"finisher.pt"
    torch.save(dict(info,state=net.state_dict(),optimizer=opt.state_dict()),target)
    save(c.out/"manifest.json",dict(info,log=log,model=sha(target)))
    print("SEALED",sha(target),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=11,roots=step,requested=c.steps,steps=step))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--sources",nargs="+",type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--steps",type=int,default=3000)
    p.add_argument("--lr",type=float,default=.0007);p.add_argument("--width",type=int,default=112)
    p.add_argument("--batch",type=int,default=24)
    train(p.parse_args())

