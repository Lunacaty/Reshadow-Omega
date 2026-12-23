"""Predict the *paired change* of a continuation instead of its common level.
New evidence is only from owner exits, never transferred from the longer policy.
"""
import numpy as np
import torch
import torch.nn.functional as F
from . import motion_trial as core
from .resolve_sources import examples

def pair_risk(pred,truth,valid):
    # All questions in the measured set have <=32 actions. Each menu has
    # equal mass. Exclude terminal-vs-live contrasts: there is no later board
    # attached to a settled game. Implicit order has no effect.
    z=(pred-truth).float()
    if z.size(1)>32:raise ValueError("not an all-action measurement")
    pair=valid[:,:,None]&valid[:,None,:]
    n=valid.sum(1)
    errors=(z[:,:,None,:]-z[:,None,:,:]).abs().mean(3)
    values=(errors*pair).sum((1,2))/(n*(n-1)).clamp_min(1)
    return values.sum()/(n>=2).sum().clamp_min(1)

def comparison(pred,items):
    measured=[(i,s.effects)for i,s in enumerate(items)if s.section=="response"]
    if not measured:return pred.sum()*0.
    a=max(len(y)for _,y in measured)
    obs=np.zeros((len(measured),a,30),np.float32)
    for j,(_,y)in enumerate(measured):obs[j,:len(y)]=y
    y=torch.as_tensor(obs,device=pred.device)
    mask=torch.arange(a,device=pred.device)[None,:]<torch.as_tensor([len(x)for _,x in measured],device=pred.device)[:,None]
    z=pred[[i for i,_ in measured],:a].float()
    same=pair_risk(z[:,:,:16],y[:,:,:16],mask)
    reply=pair_risk(z[:,:,16:26],y[:,:,16:26],mask&(y[:,:,29]==1))
    return same*.25+reply*1.25

def loss(result,batch,items):
    base=core.loss(result,batch,items)
    # Preserve well-formed decisions around the argmax, not just the
    # distribution of tail moves. Keep the old reference only at training.
    raw=result["logits"].float().masked_fill(~batch.legal_valid,-1e4)
    before=batch.old_logits.float().masked_fill(~batch.legal_valid,-1e4)
    valid=batch.legal_valid
    trust=torch.tensor([s.section=="trust" for s in items],device=raw.device)
    n=trust.sum().clamp_min(1)
    j=before.argmax(1,keepdim=True)
    top=torch.arange(raw.size(1),device=raw.device)[None,:]==j
    def margin(t):return t.gather(1,j).squeeze(1)-t.masked_fill(top,-1e4).amax(1)
    defect=(margin(before).clamp(.001,.060)-margin(raw)).relu()
    # A differentiable brake on gratuitous changes when old choices are
    # close. No extra model or threshold at inference.
    lead=(raw-before)
    delta=lead-lead.gather(1,j)
    shift=(delta.square().clamp_max(4.)*valid).sum(1)/valid.sum(1).clamp_min(1)
    safety=((defect*6.+shift*.75)*trust).sum()/n
    return base+safety+3.*comparison(result["option_delta"],items)

if __name__=="__main__":
    core.main(adapt=True)
