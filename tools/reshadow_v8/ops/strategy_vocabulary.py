"""Learn a vocabulary of complete, self-discovered ways of playing.

Unsupervised assignment uses temporal public object-flow contrasts and
differences between the acting neural policy and its successful alternative.
Actual winning trajectories teach styles; they NEVER certify superiority.
At deployment a style is committed before a natural opening. No posterior
label, hand identifier, deck or future observation is accessible in play.
"""
import argparse,gzip,json
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from temporal_options import TimeBatch,load_continuation
from wave import sha,save


def sequences(root,records,anchor):
    rows=[];descriptions=[];stream=[];receipts=[]
    for labels,target in records:
        folder=root/target["group"]
        cfg=json.loads((folder/"protocol.json").read_text())
        if cfg["split"]!="train" or cfg["actor"]!=anchor or not cfg["extended"]:
            raise ValueError("training data only")
        if (sha(folder/"summary.json")!=target["source"] or sha(labels)!=target["labels"]
          or sha(folder/"actions.npy.gz")!=target["archive"]
          or sha(folder/"returns.npz")!=json.loads((folder/"summary.json").read_text())["returns"]):
            raise ValueError("invalid archive")
        with np.load(folder/"returns.npz",allow_pickle=False) as v:
            eligible=v["valid"]&v["retain"]&(v["score"]==1)
        with np.load(labels,allow_pickle=False) as f:
            use=f["use"].astype("i");delay=f["delay"]
        with gzip.open(folder/"actions.npy.gz","rb") as f:
            h,g,x,y,xe,ye=[np.load(f,allow_pickle=False) for _ in range(6)]
        n,b=eligible.shape
        count=eligible.size
        off=h[:,2:4].cumsum(0)-h[:,2:4]
        order=np.argsort(h[:,0],kind="stable")
        cuts=np.r_[0,np.bincount(h[:,0],minlength=count).cumsum()]
        def sequence(j):return order[cuts[j]:cuts[j+1]]
        def role(i):return np.concatenate([y[i,:16],ye[i]],1).astype("f")
        choice=role(off[:,1]+h[:,5]);base=role(off[:,1]+h[:,7])
        notes=np.concatenate((g.astype("f"),choice,choice-base),1)
        history=np.zeros((len(h),192),"f")
        stride=np.diff(cuts)
        for t in range(max(0,int(stride.max())-1)):
            ids=cuts[:-1][stride>t+1]+t
            prev=order[ids];nxt=order[ids+1]
            history[nxt,:96]=notes[prev]
            history[nxt,96:]=.84*history[prev,96:]+.16*notes[prev]
        del notes
        # Neglect pointer IDs and use the public role projection only.
        d=(choice-base)[:,np.r_[0:10,16:40]]
        phase=np.minimum(2,np.maximum(0,h[:,4]-1)//4)
        group=h[:,0]*3+phase
        ctr=np.zeros((3*count,d.shape[1]),"f")
        np.add.at(ctr,group,d)
        edits=h[:,5]!=h[:,7]
        denom=np.bincount(group[edits],minlength=3*count)
        delta=ctr/np.maximum(1,denom[:,None])
        z=np.where(use==1,0,use-1+3*(delay>0))
        index=np.repeat(group,h[:,2])
        ok=use>0
        counts=np.bincount(7*index[ok]+z[ok],minlength=21*count).reshape(count,3,7)
        frequency=counts/np.maximum(1,counts.sum(-1,keepdims=True))
        relative=frequency-np.repeat(frequency[::b],b,0)
        descriptor=np.concatenate((delta.reshape(count,-1),relative.reshape(count,-1)),1)
        start=len(rows);before=len(descriptions);duplicates=0
        for i in range(n):
            visited=set()
            for arm in np.flatnonzero(eligible[i]):
                gid=i*b+arm
                seq=sequence(gid)
                if not len(seq) or not edits[seq].any():continue
                key=h[seq,4:6].tobytes()
                if key in visited:
                    duplicates+=1;continue
                visited.add(key)
                index=len(descriptions)
                descriptions.append(descriptor[gid])
                for k in seq:
                    lo,at=off[k];u=lo+h[k,2];v=at+h[k,3]
                    obs=(g[k].copy(),np.concatenate((x[lo:u],xe[lo:u]),1),
                         np.concatenate((y[at:v],ye[at:v]),1),int(h[k,7]),int(h[k,5]))
                    rows.append(((obs,1,1.),history[k].copy()));stream.append(index)
        receipt=dict(cohort=folder.name,archive=target["archive"],origin=target["source"],labels=target["labels"],
            unique=len(descriptions)-before,duplicates=duplicates,decisions=len(rows)-start)
        receipts.append(receipt)
        print("PATHS",receipt["cohort"],receipt["unique"],receipt["decisions"],flush=True)
        del h,g,x,y,xe,ye,history
    return rows,np.asarray(descriptions),np.asarray(stream),receipts


def partition(features,n,seed):
    # Equalize sparse channels by empirical dispersion, then cluster angular
    # differences. No target card, payoff threshold or style is named.
    norm=features/(features.std(0,keepdims=True)+.035)
    norm=norm/np.maximum(1e-6,np.linalg.norm(norm,axis=1,keepdims=True))
    rng=np.random.default_rng(seed)
    centers=norm[rng.choice(len(norm),n,replace=False)].copy()
    for j in range(32):
        code=(norm@centers.T).argmax(1)
        updated=np.stack([norm[code==k].mean(0) if (code==k).any() else norm[rng.integers(len(norm))] for k in range(n)])
        centers=updated/np.maximum(1e-6,np.linalg.norm(updated,axis=1,keepdims=True))
    code=(norm@centers.T).argmax(1)
    if not np.bincount(code,minlength=n).min():raise ValueError("degenerate vocabulary")
    return code,centers


class Vocabulary(nn.Module):
    def __init__(self,width,codes):
        super().__init__()
        d=width
        self.name=nn.Embedding(codes,d)
        self.read=nn.Sequential(nn.Linear(7*d+16,d*2),nn.LayerNorm(d*2),nn.SiLU(),nn.Linear(d*2,d))
        self.plan=nn.Sequential(nn.Linear(d*3,d),nn.SiLU(),nn.Dropout(.12),nn.Linear(d,d),nn.SiLU(),nn.Linear(d,1))
        self.relative=nn.Linear(d,d,bias=False)

    def tournament(self,features,g,base,pad):
        # Shared representation, one independent proposal score per latent
        # episode. No counterfactual outcomes can enter this calculation.
        y=self.read(torch.cat((features,g[:,None].expand(-1,features.shape[1],-1)),2))
        ref=y[torch.arange(len(g),device=g.device),base]
        d=y-ref[:,None];shift=self.relative(d)
        variants=[]
        for z in self.name.weight:
            pred=self.plan(torch.cat((y,d,d*z),2)).squeeze(2)+(shift*z).sum(2)*.1
            variants.append(pred.scatter(1,base[:,None],-1e4).masked_fill(pad,-1e4))
        return torch.stack(variants,1)

    def forward(self,features,g,code,base,pad):
        z=self.name(code)
        y=self.read(torch.cat((features,g[:,None].expand(-1,features.shape[1],-1)),2))
        ref=y[torch.arange(len(g),device=g.device),base]
        delta=y-ref[:,None]
        logits=self.plan(torch.cat((y,delta,delta*z[:,None]),2)).squeeze(2)
        logits=logits+(self.relative(delta)*z[:,None]).sum(2)*.1
        return logits.scatter(1,base[:,None],0.).masked_fill(pad,-1e4)


def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    model,state=load_continuation(c.options,"cuda")
    if state["architecture"]!="anonymous-flow-v1":raise ValueError("flow model required")
    records=[]
    for path in c.labels:
        archive=json.loads((path/"manifest.json").read_text())
        records.extend((path/(v["group"]+".npz"),v) for v in archive["receipts"])
    if len({v["seed"] for p,v in records})!=len(records):raise ValueError("overlapping branches")
    rows,desc,source,receipts=sequences(c.root,records,state["reference"])
    code,centers=partition(desc,c.codes,c.seed+932)
    sizes=np.bincount(code,minlength=c.codes)
    print("CLUSTERS",sizes.tolist(),"decisions",len(rows),flush=True)
    buf=TimeBatch(rows,"cuda");del rows
    model.requires_grad_(False)
    style=Vocabulary(state["width"],c.codes).cuda()
    opt=torch.optim.AdamW(style.parameters(),lr=c.lr,weight_decay=.018)
    # Balance directions and complete episodes, not selected steps/cards.
    bag=[np.flatnonzero(code[source]==k) for k in range(c.codes)]
    if any(not len(a) for a in bag):raise ValueError("empty style")
    w=1./np.bincount(source)[source]
    weights=[w[sel]/w[sel].sum() for sel in bag]
    logs=[]
    for step in range(c.steps):
        order=np.concatenate([rng.choice(sel,c.batch,p=p) for sel,p in zip(bag,weights)])
        parts=1 if len(order)*np.prod(buf.counts[order].max(0))<115000 else c.codes
        opt.zero_grad(set_to_none=True);cost=[]
        for ids in np.split(order,parts):
            args,chosen=buf.batch(ids)
            with torch.no_grad():rep=model.predict(*args,embedding=True)
            label=torch.as_tensor(code[source[ids]],device="cuda")
            pred=style(rep,args[0],label,args[-2],args[4])
            loss=F.cross_entropy(pred,chosen)/parts
            if not torch.isfinite(loss):raise ValueError("nonfinite")
            loss.backward();cost.append(loss.detach())
        torch.nn.utils.clip_grad_norm_(style.parameters(),1.,error_if_nonfinite=True);opt.step()
        if step%150==0 or step+1==c.steps:
            item=dict(step=step+1,likelihood=float(sum(cost)));logs.append(item)
            save(c.job/"public.json",dict(phase="train",generation=7,steps=step+1,roots=step+1,requested=c.steps))
            print("STYLE",item,flush=True)
    info=dict(mechanism="flow-conditioned-episodes-v1",codes=c.codes,width=state["width"],parent=sha(c.options),
        reference=state["reference"],origins=receipts,source=sha(__file__),cluster_count=sizes.tolist(),
        observations=int(len(source)),seed=c.seed,batch=c.batch,steps=c.steps,lr=c.lr)
    dst=c.out/"vocabulary.pt"
    torch.save(dict(info,state=style.state_dict(),optimizer=opt.state_dict(),centers=torch.tensor(centers)),dst)
    save(c.out/"manifest.json",dict(info,progress=logs,model=sha(dst)))
    print("SAVED",sha(dst),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=7,steps=c.steps,roots=c.steps,requested=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","root","options"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--labels",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--codes",type=int,default=6)
    p.add_argument("--lr",type=float,default=.0009);p.add_argument("--batch",type=int,default=16)
    p.add_argument("--steps",type=int,default=1700)
    train(p.parse_args())

