"""Actor-only training targets; not imported by inference, exploration or evaluation.

For each action, predict how the *same actor's* observable resources, visible
entities and legal menu will change at the next decision, and at the first
decision of a later turn. No hidden state, terminal scores, action labels,
card identifiers, deck names or task-specific weights. Missing future states
are masked, never imputed from the opposing seat. This is NOT a reward.
"""
from __future__ import annotations
import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

def future_indices(actor_keys, turns, known):
    if not len(actor_keys) or not len(actor_keys)==len(turns)==len(known):
        raise ValueError("invalid timeline")
    idx=np.full((len(actor_keys),2),-1,dtype=np.int64)
    following={};later={}
    for i in range(len(actor_keys)-1,-1,-1):
        k=actor_keys[i]
        if not known[i]:
            following.pop(k,None);later.pop(k,None)
            continue
        if k in following:
            j=following[k]
            if turns[j]<turns[i]:
                raise ValueError("actor clock reversed")
            idx[i,0]=j
            if turns[j]>turns[i]:later[k]=j
            if k in later:idx[i,1]=later[k]
        following[k]=i
    safe=idx.clip(min=0)
    if ((idx>=0)&((safe<=np.arange(len(idx))[:,None])|(actor_keys[safe]!=actor_keys[:,None]))).any():
        raise ValueError("cross-seat target")
    return idx

@torch.no_grad()
def targets(keys,turns,known,data):
    # 16 current global channels + 2 x 52 public entity channels + 8 menu frequencies.
    g=data["obs"]; x=data["ent"];pad=data["epad"]; device=g.device
    pooled=[g]
    for side in (1,-1):
        visible=((x[:,:,0]==side)&~pad).unsqueeze(-1)
        pooled.append((x*visible).sum(1)*.1)
    valid=data["legal"][:,:8]
    ids=torch.repeat_interleave(torch.arange(len(g),device=device),data["n"].long(),
                                output_size=len(valid))
    menu=g.new_zeros((len(g),8)).index_add_(0,ids,valid)
    pooled.append(menu/data["n"][:,None].float().clamp(min=1))
    desc=torch.cat(pooled,-1)
    indices=future_indices(keys,turns,known)
    nxt=torch.as_tensor(indices,device=device)
    mask=nxt>=0
    diff=desc[nxt.clamp(min=0)]-desc[:,None,:]
    train_mask=mask[data["idx"]]
    # Estimate scale only over training choices, not forced actions or test games.
    sample=diff[data["idx"]]
    weight=train_mask[:,:,None].to(sample.dtype)
    scale=((sample.square()*weight).sum(0)/weight.sum(0).clamp(min=1)).sqrt().clamp(min=.07)
    ans=(diff/scale).clamp(-3,3).masked_fill(~mask[:,:,None],0)
    if not torch.isfinite(ans).all():raise ValueError("non-finite public transition")
    return ans,mask,train_mask.sum(0).cpu().tolist()

class PublicFuture(nn.Module):
    def __init__(self,width,device):
        super().__init__()
        self.head=nn.Sequential(nn.LayerNorm(width),nn.Linear(width,160),nn.SiLU(),nn.Linear(160,256)).to(device)
        self.opt=torch.optim.AdamW(self.parameters(),lr=.0006,weight_decay=.001)
        self.feature=None
    def tap(self,mod,inputs):
        if torch.is_grad_enabled():self.feature=inputs[0]
    def penalty(self,ix,data):
        features=self.feature
        self.feature=None
        if features is None or len(ix)!=len(features):raise RuntimeError("missing action features")
        chosen=features[torch.arange(len(ix),device=ix.device),data["act"][ix]]
        estimates=self.head(chosen).reshape(len(ix),2,128)
        delta=data["public_delta"][ix];mask=data["future_mask"][ix]
        diff=F.smooth_l1_loss(estimates,delta,reduction="none").mean(-1)
        return (diff*mask).sum()/mask.sum().clamp(min=1)
    def save(self,path):
        torch.save(dict(model=self.state_dict(),opt=self.opt.state_dict()),path)
    def restore(self,path,device):
        body=torch.load(path,map_location=device,weights_only=True)
        self.load_state_dict(body["model"])
        self.opt.load_state_dict(body["opt"])

if __name__=="__main__":
    keys=np.array([0,1,2,0,3,1,0,2,0,0])
    turns=np.array([1,3,1,1,1,4,2,5,2,3])
    known=np.array([x!=2 for x in keys])
    assert future_indices(keys,turns,known).tolist()==[
        [3,6],[5,5],[-1,-1],[6,6],[-1,-1],[-1,-1],[8,9],[-1,-1],[9,9],[-1,-1]]
    ok=False
    try:future_indices(np.array([7,7]),np.array([3,1]),np.array([True,True]))
    except ValueError:ok=True
    assert ok
    print("public future: cross-seat, ends, unknowns, later personal turns, rollback checks passed")
