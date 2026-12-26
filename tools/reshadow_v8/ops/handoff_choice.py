"""Select a complete two-player handoff by estimated matched return.

The six outcomes are an exact, paid-for counterfactual panel, not six labels
for individual actions. Every trajectory has one vote. The selector jointly
models common game difficulty, the chance of a change, and its direction,
sharing evidence between early and late variants. All diagnostics are from
out-of-fold physical origins of the training partition.
"""
import argparse,json,math
from pathlib import Path
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np
from wave import sha,save
from relay_program import ARMS,SCHEMA

VERSION="closed-handoff-1"

def block(i,d):
    return nn.Sequential(nn.Linear(i,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.18))
class Chief(nn.Module):
    def __init__(self,ds,dm,d):
        super().__init__()
        self.register_buffer("mu",torch.zeros(ds));self.register_buffer("sd",torch.ones(ds))
        self.register_buffer("origin",torch.zeros(dm));self.register_buffer("width",torch.ones(dm))
        self.state=block(ds,d);self.action=block(dm,d)
        self.mix=block(d*6,d)
        # columns = baseline, launch, tail, interaction, early return, blending
        self.register_buffer("design",torch.tensor([[1,0,0,0,0,0],[1,1,0,0,0,0],
                 [1,0,1,0,0,0],[1,1,1,0,1,0],[1,1,1,1,0,0],[1,1,1,0,0,1]],dtype=torch.float32))
        self.factor=nn.Linear(d,6)
        self.changed=nn.Linear(d,5)
        self.direction=nn.Linear(d,5)
    @torch.no_grad()
    def standard(self,x,y):
        self.mu.copy_(x.mean(0));self.sd.copy_(x.std(0).clamp_min(.025))
        a=y.flatten(0,1)
        self.origin.copy_(a.mean(0));self.width.copy_(a.std(0).clamp_min(.025))
    def forward(self,x,y):
        h=self.state(((x-self.mu)/self.sd).clamp(-4.,4.))
        a,b=self.action(((y-self.origin)/self.width).clamp(-4.,4.)).unbind(1)
        z=self.mix(torch.cat((h,a,b,b-a,h*a,h*b),1))
        shared=self.factor(z)
        u=shared@self.design.T
        p=self.changed(z);sign=self.direction(z)
        expected=.35*(u[:,1:].sigmoid()-u[:,:1].sigmoid())+.65*p.sigmoid()*torch.tanh(.5*sign)
        return u,p,sign,expected
    def loss(self,x,y,score):
        logits,change,sign,expected=self(x,y)
        raw=score[:,1:]-score[:,:1]
        any_change=raw.abs()
        target=(1.+raw.sign())*.5
        def binary(a,b):return F.binary_cross_entropy_with_logits(a,b,reduction="none")
        absolute=binary(logits,score).mean(1)
        likelihood=binary(change,any_change).mean(1)
        direction=(binary(sign,target)*any_change).mean(1)
        pairwise=(expected-raw).square().mean(1)
        # The start and tail can have opposite effects. A direction must
        # rank the actual improvement relative to other reachable options.
        utility=F.pad(expected,(1,0))
        q=score[:,:,None]-score[:,None]
        diff=utility[:,:,None]-utility[:,None]
        rank=(F.softplus(-4.*q.sign()*diff)*q.abs()).mean((1,2))
        return .28*absolute+.34*likelihood+2.4*direction+1.2*pairwise+.68*rank

def choose(scores,scale=.75):
    mean=scores.mean(0);std=scores.std(0,unbiased=False)
    estimate=mean-scale*std
    admissible=(scores>0).sum(0)*3>=2*len(scores)
    gain,plan=estimate.masked_fill(~admissible,-10.).max(1)
    return torch.where(gain>.005,plan+1,0),mean,std

class Decision:
    def __init__(self,c,expected):
        data=torch.load(c.selector,map_location="cuda",weights_only=True)
        if (data["version"]!=VERSION or data["reference"]!=expected or not data["promote"]
            or data["source"]!=sha(__file__)):
            raise ValueError("unapproved branch controller")
        self.committee=[]
        for w in data["models"]:
            q=Chief(*data["size"]).cuda().eval();q.load_state_dict(w);self.committee.append(q)
    @torch.inference_mode()
    def __call__(self,x,m):
        a=x.half().float();b=m.half().float()
        return choose(torch.stack([s(a,b)[3] for s in self.committee]))[0]

def fit(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    root=c.out;root.mkdir()
    rng=np.random.default_rng(c.seed)
    p=json.loads((c.panel/"protocol.json").read_text())
    s=json.loads((c.panel/"summary.json").read_text())
    if (p["schema"]!=SCHEMA or p["split"]!="train" or p["arms"]!=list(ARMS)
        or p["source"]["driver"]!=sha(Path(__file__).with_name("relay_program.py"))
        or sha(c.panel/"relay.npz")!=s["data"] or s["unknown"] or p["solver"]):
        raise ValueError("mismatched training panel")
    with np.load(c.panel/"relay.npz",allow_pickle=False) as f:
        info=f["info"];x=f["features"].astype("f");a=f["actions"].astype("f")
        index=info[:,0]//6;score=f["outcomes"][index];valid=f["valid"][index]
        roots=f["outcomes"].shape[0]
    if (len(np.unique(index))!=len(index) or valid.sum()!=s["exposed"] or (info[:,0]%6).any()
        or not all(np.isfinite(z).all() for z in (x,a,score))):
        raise ValueError("nonphysical decision panel")
    def tensor(z):return torch.as_tensor(z[valid],dtype=torch.float32,device="cuda")
    x,a,y=map(tensor,(x,a,score))
    size=x.size(1),a.size(2),c.width
    partition=rng.permutation(roots)[index[valid]]%5
    save(root/"protocol.json",dict(schema=VERSION,seed=c.seed,split="train",source=s["data"],
         member=sha(__file__),roles=list(ARMS),folds=5,threshold=.005,penalty=.75,
         decided="deploy only positive utility with net exceeding sampling fluctuation",
         steps=c.steps,network=size,ensemble=c.members))
    out=torch.full((c.members,len(y),5),torch.nan,device="cuda")
    models=[];optimizers=[]
    total=6*c.members*c.steps;completed=0
    for fold in [0,1,2,3,4,5]:
        ids=np.flatnonzero(partition!=fold)
        held=np.flatnonzero(partition==fold)
        for j in range(c.members):
            selected=rng.choice(ids,len(ids),replace=True)
            model=Chief(*size).cuda()
            model.standard(x[ids],a[ids])
            optim=torch.optim.AdamW(model.parameters(),lr=.0013,weight_decay=.12,fused=True)
            schedule=torch.optim.lr_scheduler.OneCycleLR(optim,.0013,total_steps=c.steps,pct_start=.14)
            for _ in range(c.steps):
                i=rng.choice(selected,128);optim.zero_grad(set_to_none=True)
                cost=model.loss(x[i],a[i],y[i]).mean()
                cost.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
                optim.step();schedule.step();completed+=1
            model.eval()
            with torch.inference_mode():
                if fold<5:
                    out[j,held]=model(x[held],a[held])[3]
                else:
                    models.append(model.state_dict())
                    optimizers.append(dict(optimizer=optim.state_dict(),schedule=schedule.state_dict()))
            save(c.job/"public.json",dict(phase="train",generation=40,roots=completed,requested=total,
                                         steps=completed,loss=float(cost.detach())))
        print("HANDOFF-LEARN",fold,completed,len(held),flush=True)
    if not torch.isfinite(out).all():raise ValueError("missing cross-fitted score")
    proposal,mean,std=choose(out)
    gains=y[torch.arange(len(y),device=y.device),proposal]-y[:,0]
    net=float(gains.sum());risk=float(gains.square().sum().sqrt())
    promote=bool(net>max(2.,risk) and int((gains!=0).sum())>=8)
    def test(mask):
        value=gains[mask];selected=proposal[mask]
        return dict(eligible=len(value),changed=int((selected>0).sum()),net=float(value.sum()),
             positive=int((value>0).sum()),negative=int((value<0).sum()),
             programs=torch.bincount(selected,minlength=6).tolist())
    cues=info[valid][:,9].astype(bool)
    route=dict(version=VERSION,reference=p["source"],source=sha(__file__),parent=s["data"],
               promote=promote,models=models,size=size,steps=c.steps)
    torch.save(route,root/"chief.pt")
    torch.save(dict(train=optimizers,rng=torch.get_rng_state(),gpu=torch.cuda.get_rng_state(),
               numpy_state=rng.bit_generator.state,meta=sha(root/"protocol.json"),weight=sha(root/"chief.pt")),
               root/"restart.pt")
    np.savez_compressed(root/"predictions.npz",deals=index[valid],partition=partition,
            nominal=mean.cpu().numpy(),sigma=std.cpu().numpy(),chosen=proposal.cpu().numpy())
    score=dict(roots=roots,train=len(y),parameters=sum(v.numel() for v in model.parameters()),
               steps=completed,members=c.members,sha=sha(root/"chief.pt"),optimizer=sha(root/"restart.pt"),
               cross_fit=test(slice(None)),priority=test(cues),other=test(~cues),risk=risk,
               folds=[test(partition==k) for k in range(5)],promote=promote)
    save(root/"summary.json",score)
    print("SEALED",score["cross_fit"],promote,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=40,roots=completed,requested=total,steps=completed))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","panel"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","members","steps","width"):p.add_argument("--"+k,type=int,required=True)
    fit(p.parse_args())
