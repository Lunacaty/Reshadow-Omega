"""Matched public decision trie and anonymous object-use supervision.

Split entire openings before sampling. Match alternative actions not only
against the pristine arm but also after a shared deviation. Unresolved
outcomes and ambiguous observations do not teach a preference. Auxiliary
slot destinations are consequences, never reward or serving inputs.
"""
from pathlib import Path
import gzip,json
from collections import Counter
import numpy as np
import torch
from wave import sha
from temporal_options import TimeBatch


def gather(path,labels,source,rng):
    cfg=json.loads((path/"protocol.json").read_text())
    if cfg["split"]!="train" or not cfg["extended"] or not cfg["shared_search"]:
        raise ValueError("training-only actor menus required")
    if (source["source"]!=sha(path/"summary.json") or source["archive"]!=sha(path/"actions.npy.gz")
          or source["labels"]!=sha(labels) or source["rules"]!=cfg["bank"]
          or json.loads((path/"summary.json").read_text())["returns"]!=sha(path/"returns.npz")):
        raise ValueError("wrong causal annotation")
    with np.load(path/"returns.npz",allow_pickle=False) as f:
        valid=f["retain"]&f["valid"];score=f["score"]
    with np.load(labels,allow_pickle=False) as f:
        use=f["use"];delay=f["delay"];phase=f["phase"];legal=f["legal"]
    destiny=np.where(use==0,-1,np.where(use==1,0,(use.astype('i')-1)+3*(delay>0))).astype("i1")
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x,y,xe,ye=[np.load(f,allow_pickle=False) for _ in range(6)]
    n,b=score.shape
    if not(len(phase)==len(h) and len(destiny)==len(x)==h[:,2].sum()
          and h[:,3].sum()==len(y) and valid.flat[h[:,0]].all()):raise ValueError("annotation lengths")
    off=h[:,2:4].cumsum(0)-h[:,2:4]
    order=np.argsort(h[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    def stream(j):return order[cuts[j]:cuts[j+1]]
    def role(i):return np.concatenate([y[i,:16],ye[i]],1).astype("f")
    pos=off[:,1];p=role(pos+h[:,5])
    event=np.concatenate((g.astype("f"),p,p-role(pos+h[:,7])),1)
    history=np.zeros((len(h),192),"f")
    stride=np.diff(cuts)
    for t in range(max(0,int(stride.max())-1)):
        ids=cuts[:-1][stride>t+1]+t
        prev=order[ids];nxt=order[ids+1]
        history[nxt,:96]=event[prev]
        history[nxt,96:]=.84*history[prev,96:]+.16*event[prev]
    del event,p
    stats=Counter();rows=[];hold=[]
    reserved=rng.permutation(n)%7==0
    for opening in range(n):
        if not valid[opening,0]:continue
        arms=[stream(opening*b+k) if valid[opening,k] else [] for k in range(b)]
        if not len(arms[0]):continue
        sample=hold if reserved[opening] else rows
        def add(k,mode,comp=-1,w=1.0):
            ix,iy=off[k];u=ix+h[k,2];v=iy+h[k,3]
            chosen=int(h[k,5]);anchor=int(h[k,7])
            obs=(g[k].copy(),np.concatenate((x[ix:u],xe[ix:u]),1),
                 np.concatenate((y[iy:v],ye[iy:v]),1),anchor,chosen)
            payoff=float(score.flat[h[k,0]])
            supervision=(destiny[ix:u].copy(),legal[ix:u].copy(),int(comp),payoff)
            sample.append((((obs,mode,w),history[k].copy()),supervision))
            stats[("held" if reserved[opening] else "fit")+str(mode)]+=1
        # Keep whole natural baseline menus when estimating the edit rate,
        # not just successful turns or menus with an observed disagreement.
        if reserved[opening]:
            for k in arms[0]:add(k,4)
        else:
            # On-policy support comes from all siblings including losing
            # arms, reducing survivor bias in the lifetime predictions.
            for arr in arms:
                if not len(arr):continue
                eligible=arr[phase[arr]]
                take=rng.choice(eligible,min(4,len(eligible)),replace=False)
                for k in take:add(k,3)
            ctrl=arms[0][h[arms[0],5]==h[arms[0],7]]
            for k in rng.choice(ctrl,min(len(ctrl),8),replace=False):add(k,0)
        stack=[([z for z in range(b) if len(arms[z])],0)]
        while stack:
            team,t=stack.pop()
            while len(team)>1 and all(t<len(arms[z]) for z in team):
                choices={}
                for z in team:choices.setdefault(int(h[arms[z][t],5]),[]).append(z)
                if len(choices)>1:break
                t+=1
            else:continue
            for objects in choices.values():
                if len(objects)>1:stack.append((objects,t+1))
            where=[arms[z][t] for z in team]
            k0=where[0]
            # Counterfactuals are valid only from an identical visible
            # menu and identical earlier decisions, including prompt rows.
            def same(k):
                if (h[k,7]!=h[k0,7] or not np.array_equal(h[k,1:5],h[k0,1:5])
                   or not np.array_equal(g[k],g[k0]) or not np.array_equal(history[k],history[k0])):
                    return False
                for arr,col in ((x,0),(xe,0),(y,1),(ye,1)):
                    i=off[k,col];j=off[k0,col];u=h[k,2+col]
                    if not np.array_equal(arr[i:i+u],arr[j:j+u]):return False
                return True
            if not all(same(k) for k in where):
                stats["unmatched"]+=1;continue
            stats["forks"]+=1
            if 0 not in team:stats["secondary"]+=1
            utility={a:float(np.mean(score[opening,team2])) for a,team2 in choices.items()}
            delta=max(utility.values())-min(utility.values())
            if delta<.001:continue
            stats["effective"]+=1
            pairs=[]
            for winner,U in utility.items():
                for loser,V in utility.items():
                    if U>V:
                        # Pick one physical continuation. Its teacher labels
                        # describe the object use of that arm, not a synthetic
                        # mixture of different game states.
                        z=int(rng.choice(choices[winner]))
                        k=arms[z][t]
                        anchor=h[k,7]
                        group=1 if loser==anchor else -1 if winner==anchor else 2
                        pairs.append((k,group,loser,(U-V)/2))
            for k,group,loser,strength in pairs:
                add(k,group,loser,max(.02,strength/len(pairs)))
    return rows,hold,dict(stats),cfg


class FlowBatch(TimeBatch):
    def __init__(self,rows,device):
        super().__init__([item[0] for item in rows],device)
        aux=[item[1] for item in rows]
        self.comp=torch.tensor([s[2] for s in aux],device=device)
        self.outcome=torch.tensor([s[3] for s in aux],device=device)
        self.life=torch.tensor(np.concatenate([s[0] for s in aux]),dtype=torch.long,device=device)
        self.avail=torch.tensor(np.concatenate([s[1] for s in aux]),device=device)
        self.bags={}
        for mode in np.unique(self.kind):
            sel=np.flatnonzero(self.kind==mode)
            self.bags[int(mode)]=(sel,self.weights[sel]/self.weights[sel].sum())

    def sample(self,rng,mode,n):
        idx,w=self.bags[mode]
        return rng.choice(idx,n,p=w)

    def feed(self,ids):
        args,alt=self.batch(ids)
        dev=alt.device
        ix=torch.as_tensor(ids,device=dev)
        j=torch.arange(args[1].shape[1],device=dev)[None]
        pad=args[3]
        tokens=self.off[ix,0,None]+j.masked_fill(pad,0)
        return (args,alt,self.comp[ix],self.outcome[ix],
                self.life[tokens].masked_fill(pad,-1),self.avail[tokens]&~pad)

