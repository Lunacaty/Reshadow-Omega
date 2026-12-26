"""Truncated training of a causal per-seat public history. No opponent memory is gathered."""
from __future__ import annotations
import numpy as np
import torch
from torch.utils.checkpoint import checkpoint

def predecessor(keys,length):
    if length<1 or length>8:raise ValueError("invalid horizon")
    path=np.full((len(keys),length),-1,dtype=np.int64)
    prev={}
    for i,sid in enumerate(keys):
        if sid in prev and length>1:path[i,:-1]=path[prev[sid],1:]
        path[i,-1]=i;prev[sid]=i
    here=np.arange(len(keys),dtype=np.int64)
    if not np.array_equal(path[:,-1],here):raise ValueError("missing current record")
    valid=path>=0
    if np.any(valid & ((path>here[:,None])|(keys[path.clip(min=0)]!=keys[:,None]))):
        raise ValueError("cross-seat history")
    return path

def replay(encoder,ix,data):
    path=data["prefix"][ix]
    first=torch.where(path>=0,path,ix[:,None]).amin(1)
    mem=data["before"][first]
    seq=None
    for j in range(path.shape[1]):
        row=path[:,j]
        use=torch.where(row>=0,row,ix)
        args=(data["obs"][use],data["ent"][use],data["epad"][use],mem)
        if torch.is_grad_enabled():seq,next_m=checkpoint(encoder,*args,use_reentrant=False,preserve_rng_state=False)
        else:seq,next_m=encoder(*args)
        mem=torch.where((row>=0)[:,None],next_m,mem)
    return seq[:,0,:]

if __name__=="__main__":
    keys=np.array([0,2,1,0,0,1,3,2,1,2,0])
    p=predecessor(keys,3)
    assert p[0].tolist()==[-1,-1,0] and p[6].tolist()==[-1,-1,6]
    assert p[5].tolist()==[-1,2,5] and p[8].tolist()==[2,5,8] and p[10].tolist()==[3,4,10]
    assert p[9].tolist()==[1,7,9]
    assert np.array_equal(predecessor(keys,1)[:,0],np.arange(len(keys)))
    assert set(p[10])=={3,4,10}
    print("causal seat memory: prefix, forced, interleaving, boundary, truncation checks passed")

