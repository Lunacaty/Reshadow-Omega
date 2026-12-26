"""Reusable, multi-turn *self-play only* case memory. No player or deck key.

Retain individual natural successful suffixes instead of quantizing successes
into a handful of style codes. Each support item has a causal PUBLIC query
(pre-action view), a realized PUBLIC operation, and an observed ending age.
Retrieval can commit to only one past episode. A known support observation
from that episode is not a preview of the new game's future or draw order.
"""
import argparse, gzip, json
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from wave import sha,save

def encode_state(g,obj,pad):
    # Stable visible token sets, not physical card addresses.
    own=obj[:,:,0]>0
    groups=torch.stack((own & (obj[:,:,1]>0),own & (obj[:,:,2]>0),
                        (~own) & (obj[:,:,2]>0)),1) & ~pad[:,None]
    p=torch.cat((obj[:,:,6:17],obj[:,:,18:19],obj[:,:,20:]),2)
    area=groups.float()@p
    size=groups.sum(2).float()
    return torch.cat((g[:,:15],size/5,area.flatten(1)),1)

def encode_act(y):
    # Pointer, index, hash and hand order deliberately omitted.
    return torch.cat((y[...,:12],y[...,15:33],y[...,34:85],
                      y[...,86:137],y[...,138:]),-1)

def collect(src,age,rng):
    sc=json.loads((src/"summary.json").read_text())
    cfg=json.loads((src/"protocol.json").read_text())
    d=json.loads((src/"arena/design.json").read_text())
    if (cfg["split"]!="train" or not cfg["extended"] or d["mode"]!="frontier" or d.get("revisit")
       or d["train_cells"]!=272 or sc["archive"]!=sha(src/"actions.npy.gz")
       or sc["returns"]!=sha(src/"returns.npz")):raise ValueError("not a training source")
    with np.load(src/"returns.npz",allow_pickle=False) as z:
        win=z["valid"]&z["retain"]&(z["score"]==1)
    n,b=win.shape
    final={}
    with gzip.open(src/"arena/private_steps.jsonl.gz","rb") as f:
        for raw in f:
            if not(b'"terminal":true' in raw or b'"terminal": true' in raw):continue
            e=json.loads(raw)
            if not e["terminal"]:continue
            a=e["stamp"];gid=a["i"]*b+a["lseat"]
            final[gid]=(a["seat"],a["turn"])
    with gzip.open(src/"actions.npy.gz","rb") as f:
        h,g,x,y,xe,ye=[np.load(f,allow_pickle=False) for _ in range(6)]
    if len(h)!=sc["saved_rows"] or h.shape[1]!=8:raise ValueError("bad archive")
    off=h[:,2:4].cumsum(0)-h[:,2:4]
    order=h[:,0].argsort(kind="stable")
    ends=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    chosen=off[:,1]+h[:,5]
    y=np.concatenate((y[chosen],ye[chosen]),1);del ye
    keep=[];groups=[];support=[]
    for i in range(n):
        distinct=set()
        for arm in np.flatnonzero(win[i]):
            gid=i*b+arm;k=order[ends[gid]:ends[gid+1]]
            if not len(k) or gid not in final:continue
            player,t=final[gid]
            if player!=h[k[0],1]:continue
            k=k[(h[k,4]>=t-age)&(h[k,4]>0)]
            if not len(k) or h[k[-1],4]!=t:continue
            if np.any(h[k[1:],4]<h[k[:-1],4]):raise ValueError("causal order")
            # Keep at most one copy of an identical continuation.
            signature=(g[k].tobytes(),y[k].tobytes())
            if signature in distinct:continue
            distinct.add(signature);groups.append((len(k),int(t)))
            keep.extend(k);support.append((i,arm))
    ix=np.asarray(keep,dtype=int)
    if not len(ix):raise ValueError("empty memory")
    def cuda(v):return torch.as_tensor(v,device="cuda",dtype=torch.float32)
    bags=[]
    for first in range(0,len(ix),4096):
        who=ix[first:first+4096]
        loc=np.arange(int(h[who,2].max()))[None];visible=loc<h[who,2,None]
        ids=(off[who,0,None]+loc)*visible
        obj=cuda(np.concatenate((x[ids],xe[ids]),2))
        bags.append(encode_state(cuda(g[who]),obj,torch.as_tensor(~visible,device="cuda")).half())
    actions=encode_act(cuda(y[ix])).half()
    meta=dict(source=src.name,seed=cfg["seed"],actor=cfg["actor"],rules=cfg["bank"],data=sc["archive"],
        outcomes=sc["returns"],episodes=len(groups),actions=int(len(ix)),game_hash=sha(src/"arena/games.jsonl"))
    print("SUFFIX",src.name,len(groups),len(ix),flush=True)
    return torch.cat(bags),actions,np.array(groups),np.array(support),h[ix,4].astype("i"),meta

def standard(x,scale):
    return x.float()/scale

def build(c):
    torch.set_num_threads(1);rng=np.random.default_rng(c.seed);c.out.mkdir()
    obs=[];steps=[];rows=[];links=[];ages=[];info=[]
    for j,d in enumerate(c.sources):
        x,y,g,u,t,meta=collect(d,c.span,rng)
        obs.append(x);steps.append(y);rows.append(g);links.append(np.column_stack((np.full(len(u),j),u)));ages.append(t);info.append(meta)
        save(c.job/"public.json",dict(phase="collect",generation=81,roots=j+1,requested=len(c.sources),steps=sum(len(z) for z in steps)))
    if len({v["seed"] for v in info})!=len(info) or len({v["actor"] for v in info})!=1 or len({v["rules"] for v in info})!=1:
        raise ValueError("cohort mismatch")
    q=torch.cat(obs);y=torch.cat(steps);sizes=np.concatenate(rows);t=np.concatenate(ages)
    qscale=q.float().std(0,unbiased=False).clamp_min(.16)
    yscale=y.float().std(0,unbiased=False).clamp_min(.2)
    # Temporal index: one query per turn boundary, including the first.
    lo=np.r_[0,sizes[:,0].cumsum()[:-1]]
    boundary=np.r_[True,t[1:]!=t[:-1]]
    boundary[lo]=True
    ix=np.flatnonzero(boundary);origin=np.repeat(np.arange(len(sizes)),sizes[:,0])
    remaining=sizes[origin,1]-t
    if (remaining<0).any() or remaining.max()>c.span:raise ValueError("invalid age")
    # Use all *public* operations in that past final turn to form an
    # anonymous terminal signature, not a human category or damage threshold.
    final=(remaining==0);a=y[torch.as_tensor(final,device="cuda")].float()
    shape=torch.cat((a[:,:10],a[:,32:64],a[:,-24:]),1)
    pooling=torch.zeros((len(sizes),shape.shape[1]),device="cuda")
    pooling.index_add_(0,torch.as_tensor(origin[final],device="cuda"),shape)
    # Build diversity codes with unlabeled vector quantization; importantly,
    # the stored programs remain uncompressed, never decoded from a cluster.
    z=pooling/pooling.std(0,unbiased=False).clamp_min(.2)
    count=min(c.bins,len(sizes))
    piv=z[torch.as_tensor(rng.choice(len(sizes),count,replace=False),device="cuda")].clone()
    for _ in range(14):
        membership=torch.cdist(z,piv).argmin(1)
        num=torch.bincount(membership,minlength=count).float()
        new=torch.zeros_like(piv).index_add_(0,membership,z)
        piv=torch.where(num[:,None]>0,new/num[:,None].clamp_min(1),piv)
    code=membership.cpu().numpy();links=np.concatenate(links)
    np.savez_compressed(c.out/"origins.npz",source=links,cohort=np.array([z["seed"] for z in info]))
    # Never give the actor an origin seed, winner, branch number, future
    # draw order or test record. Entries are learned self-play knowledge.
    tensors=dict(state=q.cpu(),event=y.cpu(),scale=qscale.cpu(),action_scale=yscale.cpu(),
        starts=torch.tensor(ix),owner=torch.tensor(origin),age=torch.tensor(remaining),length=torch.tensor(sizes[:,0]),
        code=torch.tensor(code),freq=num.cpu().long(),first=torch.tensor(lo))
    out=c.out/"cases.pt"
    torch.save(dict(tensors,architecture="public-episode-memory-v1",actor=info[0]["actor"],
                    rules=info[0]["rules"],span=c.span,source=sha(__file__)),out)
    hist=np.bincount(remaining[ix],minlength=c.span+1).tolist()
    save(c.out/"summary.json",dict(split="train",origins=sha(c.out/"origins.npz"),inputs=info,
         actions=len(y),episodes=len(sizes),turn_entries=hist,bins=int((num>0).sum()),seed=c.seed,model=sha(out)))
    print("CASES",len(sizes),len(y),hist,sha(out),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=len(sizes),requested=len(sizes),steps=len(y)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--span",type=int,default=3)
    p.add_argument("--bins",type=int,default=128);p.add_argument("--sources",nargs="+",type=Path,required=True)
    build(p.parse_args())

