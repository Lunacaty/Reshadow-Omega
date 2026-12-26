"""Learn a policy over a self-play latent plan and its own projected clock.

A winner's last *observed* choice and whole-episode cluster are posterior
labels at training time only. At play time the actor sees neither, predicting
both from a public prefix. It may sample a different duration for another
independent proposal. Unconditional conditioning dropout supplies a control.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from strategy_vocabulary import sequences,partition
from temporal_options import load_continuation
from wave import save,sha


class HalfBatch:
    """Store only ragged training rows on GPU; gather current batch to fp32."""
    def __init__(self,rows):
        def observed(row):return row[0][0]
        self.counts=np.array([[len(observed(r)[1]),len(observed(r)[2])] for r in rows])
        put=lambda t:torch.as_tensor(t,device="cuda")
        self.off=put(self.counts.cumsum(0)-self.counts)
        self.sizes=put(self.counts)
        self.g=put(np.stack([observed(r)[0] for r in rows])).float()
        self.recent=put(np.stack([r[1] for r in rows])).float()
        self.ref=put([observed(r)[3] for r in rows])
        self.target=put([observed(r)[4] for r in rows])
        self.items=put(np.concatenate([observed(r)[1] for r in rows]).astype("f2",copy=False))
        self.moves=put(np.concatenate([observed(r)[2] for r in rows]).astype("f2",copy=False))
    def batch(self,k):
        sel=torch.as_tensor(k,device="cuda")
        ne,na=self.counts[k].max(0)
        def read(data,j,n):
            ix=torch.arange(int(n),device="cuda")[None]
            pad=ix>=self.sizes[sel,j,None]
            return data[self.off[sel,j,None]+ix.masked_fill(pad,0)].float(),pad
        x,ep=read(self.items,0,ne);y,pad=read(self.moves,1,na)
        return (self.g[sel],x,y,ep,pad,self.ref[sel],self.recent[sel]),self.target[sel]


class Horizon(nn.Module):
    """Mixture prior, time-conditioned intervention gate and alternative head."""
    def __init__(self,latent,codes,width=96):
        super().__init__()
        d=width
        self.codes=codes
        self.affordance=nn.Sequential(nn.Linear(7*latent+196,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.items=nn.Sequential(nn.Linear(76,d),nn.SiLU(),nn.Linear(d,d))
        self.envelope=nn.Sequential(nn.Linear(16+5*d+192,d*2),nn.LayerNorm(2*d),nn.SiLU(),nn.Linear(2*d,d))
        self.predict=nn.Sequential(nn.SiLU(),nn.Linear(d,codes*21))
        self.style=nn.Embedding(codes+1,d)
        self.duration=nn.Embedding(22,d)
        self.query=nn.Sequential(nn.Linear(3*d,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.verb=nn.Sequential(nn.Linear(5*d,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.which=nn.Linear(d,1)
        self.how=nn.Sequential(nn.Linear(4*d,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,1))
    def project(self,features,g,x,y,ep,pad,base,h):
        p=self.affordance(torch.cat((features,y),2))
        j=torch.arange(len(g),device=p.device)
        ref=p[j,base]
        zones=torch.stack(((x[:,:,0]>0)&(x[:,:,1]>0),(x[:,:,0]>0)&(x[:,:,2]>0),
                           (x[:,:,0]<0)&(x[:,:,2]>0)),1)&~ep[:,None]
        summary=zones.float()@self.items(x)
        pool=p.masked_fill(pad[:,:,None],-1e4).amax(1)
        env=self.envelope(torch.cat((g,summary.flatten(1),ref,pool,h),1))
        # A causal prior predicts a distribution over a latent plan AND
        # its last decision turn. No identity, solver action or seed input.
        prior=self.predict(env).view(len(g),self.codes,21)
        return (p,ref,env,pad,base),prior
    def decode(self,params,code,left):
        p,ref,env,pad,base=params
        mask=pad.scatter(1,base[:,None],True)
        style=self.style(code)
        clock=self.duration(left)
        q=self.query(torch.cat((env,style,clock),1))
        d=p-ref[:,None]
        v=self.verb(torch.cat((p,d,d*q[:,None],d*clock[:,None],p*style[:,None]),2))
        rank=self.which(v).squeeze(-1).masked_fill(mask,-1e4)
        # Pool once per choice set, independent of material multiplicity.
        best=v.masked_fill(mask[:,:,None],-1e4).amax(1)
        change=self.how(torch.cat((q,best,q*best,env),1)).squeeze(1)
        return change,rank


def load_horizon(path,parent):
    raw=torch.load(path,map_location="cuda",weights_only=True)
    if raw["architecture"]!="latent-clock-v1" or raw["parent"]!=sha(parent):
        raise ValueError("wrong public feature parent")
    model=Horizon(raw["latent"],raw["codes"],raw["width"]).cuda()
    model.load_state_dict(raw["state"])
    return model.eval(),raw


def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    parent,meta=load_continuation(c.options,"cuda")
    parent.requires_grad_(False);parent.eval()
    records=[]
    for path in c.labels:
        book=json.loads((path/"manifest.json").read_text())
        if book["version"]!="anonymous-lineage-v1":raise ValueError("unexpected source")
        records.extend((path/(v["group"]+".npz"),v) for v in book["receipts"])
    if len({v["seed"] for p,v in records})!=len(records):raise ValueError("repeated trajectories")
    rows,desc,episode,evidence=sequences(c.root,records,meta["reference"])
    assignment,centers=partition(desc,c.codes,c.seed+479)
    data=HalfBatch(rows)
    del rows
    n=len(episode);dev=data.g.device
    # A clock captures *duration*, never the opponent's remaining HP or
    # any named result. The posterior is unobservable during inference.
    turns=(data.g[:,0]*10).round().long().cpu().numpy().clip(0,20)
    horizon=np.zeros(len(desc),np.int64)
    np.maximum.at(horizon,episode,turns)
    left=horizon[episode]-turns
    condition=torch.tensor(assignment[episode],device=dev,dtype=torch.long)
    countdown=torch.tensor(left,device=dev)
    empirical=torch.tensor(horizon[episode],device=dev)
    edit=(data.ref!=data.target).cpu().numpy()
    pools=[np.flatnonzero(edit),np.flatnonzero(~edit)]
    # Uniform rows fit the causal prior; 1:1 sampling fits the rare event
    # gate with a registered case-control correction at deployment.
    correction=float(np.log(edit.mean()/(1-edit.mean())))
    print("CLOCK",len(desc),n,int(edit.sum()),correction,"turns",np.bincount(horizon).tolist(),flush=True)
    decoder=Horizon(meta["width"],c.codes,c.width).cuda()
    opt=torch.optim.AdamW(decoder.parameters(),lr=c.lr,weight_decay=.01)
    logs=[]
    for step in range(1,c.steps+1):
        indices=np.concatenate([rng.choice(pool,c.batch) for pool in pools]+[rng.integers(n,size=c.batch)])
        # Avoid a wide menu blowing up all attention padding in a batch.
        sorter=np.argsort(data.counts[indices,1])
        parts=3 if 3*c.batch*np.prod(data.counts[indices].max(0))>115000 else 1
        opt.zero_grad(set_to_none=True)
        stats=torch.zeros(5,device=dev)
        for part in np.split(sorter,parts):
            subset=indices[part]
            args,chosen=data.batch(subset)
            idx=torch.as_tensor(subset,device=dev)
            with torch.no_grad():features=parent.predict(*args,embedding=True)
            env,prior=decoder.project(features,*args)
            target=condition[idx]
            blank=torch.rand(len(part),device=dev)<.18
            code=torch.where(blank,c.codes,target)
            time=torch.where(blank,21,countdown[idx])
            change,rank=decoder.decode(env,code,time)
            offset=torch.as_tensor(part,device=dev)
            active=offset<c.batch*2;positive=offset<c.batch
            p=F.cross_entropy(prior.flatten(1),target*21+empirical[idx],reduction="none")
            gate=F.binary_cross_entropy_with_logits(change,(chosen!=args[-2]).float(),reduction="none")
            act=F.cross_entropy(rank,chosen,reduction="none")
            loss_gate=(gate*active).sum()/(2*c.batch)
            loss_act=(act*positive).sum()/c.batch
            loss_prior=(p*~active).sum()/c.batch
            loss=loss_gate+loss_act+.32*loss_prior
            if not torch.isfinite(loss):raise ValueError("nonfinite plan update")
            loss.backward()
            stats+=torch.stack((loss_gate,loss_act,loss_prior,((change>0)&positive).sum()/c.batch,
                ((rank.argmax(1)==chosen)&positive).sum()/c.batch)).detach()
        torch.nn.utils.clip_grad_norm_(decoder.parameters(),1, error_if_nonfinite=True)
        opt.step()
        if step%120==0 or step==1 or step==c.steps:
            values=stats.tolist()
            logs.append(dict(step=step,gate=values[0],action=values[1],prior=values[2],
                 positive_rate=values[3],rank_recall=values[4]))
            print("FIT",logs[-1],flush=True)
            save(c.job/"public.json",dict(phase="train",generation=8,steps=step,roots=step,requested=c.steps))
    info=dict(architecture="latent-clock-v1",codes=c.codes,latent=meta["width"],width=c.width,
        parent=sha(c.options),reference=meta["reference"],source=sha(__file__),rate_shift=correction,
        observations=n,unique=len(desc),edits=int(edit.sum()),turns=np.bincount(horizon).tolist(),
        origins=evidence,seed=c.seed,steps=c.steps,batch=c.batch,lr=c.lr)
    dst=c.out/"clock.pt"
    torch.save(dict(info,state=decoder.state_dict(),optimizer=opt.state_dict(),centers=torch.tensor(centers)),dst)
    save(c.out/"manifest.json",dict(info,progress=logs,model=sha(dst)))
    print("SEALED",sha(dst),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=8,steps=step,roots=step,requested=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","root","options"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--labels",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--codes",type=int,default=18)
    p.add_argument("--steps",type=int,default=3100);p.add_argument("--batch",type=int,default=40)
    p.add_argument("--lr",type=float,default=.0008);p.add_argument("--width",type=int,default=96)
    train(p.parse_args())

