"""Isolated neural tactical scoring. Untrusted shadow traces never join a training batch."""
from __future__ import annotations
import hashlib
import numpy as np
import torch

def foil(seed, pid, logits, legal, chosen):
    # Apply the same allocation across all decks and action families. Repeated
    # menus with thousands of material subsets must not own the exploration.
    ids=np.arange(len(logits))
    if len(legal)!=len(ids) or len(ids)<2 or not np.isfinite(logits).all() or chosen!=int(logits.argmax()):
        raise ValueError("proposal must include the greedy policy choice")
    others=ids[ids!=chosen]
    kinds=legal[:,:9].argmax(-1)
    if (kinds==8).any():raise ValueError("not a public main menu")
    key=hashlib.sha256(f"v9-look-1:{seed}:{pid}".encode()).digest()
    style=key[0]%4
    if style==0: # best alternative, no exclusion by family
        candidates=others
    elif style==1: # best alternative outside the greedy move family
        candidates=others[kinds[others]!=kinds[chosen]]
    elif style==2: # stopping is a legitimate action, not a reward
        candidates=others[kinds[others]==7]
    else: # draw a distinct family, then a move uniformly within it
        families=np.unique(kinds[others])
        bucket=families[int.from_bytes(key[1:9],"little")%len(families)]
        candidates=others[kinds[others]==bucket]
        return int(candidates[int.from_bytes(key[9:17],"little")%len(candidates)]),"rotation"
    if not len(candidates): candidates=others
    return int(candidates[logits[candidates].argmax()]),("pi","diverse","stop")[style]

class Meter:
    def __init__(self,seed):
        self.seed=seed
        self.n=self.policy=self.leaves=0
        self.tags={}

    def start(self,meta,history):
        self.meta=meta
        self.probe=p=meta[:,3]>=16
        self.leaf=q=p & (meta[:,14]==6)
        if (np.any((meta[:,0]<0)!=p) or np.any(meta[p,3]>19) or
            np.any(meta[p,15]!=0) or np.any(meta[p,9]!=0) or
            np.any(meta[q,4]!=meta[q,13]) or np.any(meta[p,14]<5) or
            np.any(meta[p,14]>6)):
            raise ValueError("unisolated prediction lane")
        self.values=np.full(len(meta),np.nan,dtype="<f4")
        self.n+=int(p.sum())
        self.policy+=int((p&(q|(meta[:,8]>1))).sum())
        self.leaves+=int(q.sum())
        for lid in meta[p,0]:history.drop(int(lid))
        return np.flatnonzero(~p)

    def collect(self,ids,outputs):
        q=self.leaf[ids]
        if not q.any():return
        wdl=outputs["wdl"].float()
        if wdl.shape!=(len(ids),3):raise ValueError("wrong WDL shape")
        prob=torch.softmax(wdl,dim=-1)
        self.values[ids[q]]=(prob[:,2]+.5*prob[:,1]).cpu().numpy()[q]

    def nominate(self,logits,legal,picks):
        m=self.meta
        a=np.full(len(m),-1,dtype="<i4")
        # A fallback ballot asks the ACTUAL third layer, not a newly drawn
        # foil. Only a disagreement creates a split (no extra proposal packet).
        for i in np.flatnonzero(m[:,11]==-3):
            pid=int(m[i,2]); n=int(m[i,8]); alt=int(m[i,10])
            if (m[i,3]!=0 or not m[i,9] or m[i,4]!=m[i,13] or pid in self.tags
                    or not 0<=alt<n or int(picks[i])!=int(logits[i,:n].argmax())):
                raise ValueError("invalid tactical vote")
            if alt!=int(picks[i]):self.tags[pid]="real_fallback"
        for i in np.flatnonzero(m[:,11]==-2):
            pid=int(m[i,2]); n=int(m[i,8])
            if m[i,3]!=0 or not m[i,9] or m[i,4]!=m[i,13] or pid in self.tags:
                raise ValueError("invalid nomination")
            a[i],self.tags[pid]=foil(self.seed,pid,logits[i,:n],legal[i,:n],int(picks[i]))
            m[i,10]=a[i];m[i,11]=-1
        self.a=a

    def submit(self,out):
        leaves=self.values[self.leaf]
        if not np.isfinite(leaves).all():raise ValueError("a neural leaf was silently skipped")
        out.write(self.a.tobytes())
        out.write(leaves.tobytes())

    def finish(self,cost):
        if cost["neural_queries"]!=self.n or set(self.tags)!={i for i,k in enumerate(cost["stop_point"]) if k}:
            raise ValueError("unmatched metering receipt")
        cost.update(probe_rows=self.n,probe_forwards=self.policy,probe_leaves=self.leaves,foil_modes=self.tags)
