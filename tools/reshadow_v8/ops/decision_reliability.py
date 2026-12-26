"""Fit the conditional value of following through from real interventions.

Each record is one fully observed random-deal fork. The two-action trial
identifies unassisted gain only. The four-action trial also identifies
gain with assistance. A censored likelihood never invents missing outcomes.
Models are selected on separate complete deals and evaluated only on new
frozen groups. This is not a claim of independent gameplay performance.
"""
from pathlib import Path
import argparse
import torch
from torch import nn
import numpy as np
from common_outcomes import read
from branch_exchange import Exchange,truth,mean
from wave import sha,save

REV="decision-reliability-113"

def actual(folder,candidate):
    m=read(folder/"protocol.json");q=read(folder/"summary.json")
    if (m["split"]!="train" or q["unknown"] or m["weights"]!=sha(candidate)
        or q["receipt"]!=sha(folder/"arena/games.jsonl") or m["assignment"]!=sha(folder/"assignment.json")):
        raise ValueError("unaligned source")
    if m["version"]=="assisted-acquisition-112":
        f=folder/"conditional.npz"
        if sha(f)!=q["forks"]["file"] or q["protocol"]!=sha(folder/"protocol.json"):raise ValueError("changed offer")
        with np.load(f,allow_pickle=False)as s:
            ok=s["matched"].astype(bool)
            h=s["h"][ok];idx=h[:,0]
            x=s["x"][ok];v=s["score"][ok]
            flags=s["explore"][ok].astype("i4")+1
        n=q["starts"]
    elif m["version"]=="neural-acquisition-111":
        if not q['neural_only']or q["mulligan_difference"]or q["unchanged_mismatch"]:raise ValueError("interference")
        f=folder/"active.npz"
        if not f.exists()and q["edits"]==0:return None
        if sha(f)!=q["tape"]["file"]:raise ValueError("changed exposure")
        with np.load(f,allow_pickle=False)as s:
            h=s["h"];idx=h[:,0]//2;x=s["feature"];v=s["score"]
        v=np.column_stack((v,np.zeros_like(v)));flags=np.zeros(len(h),dtype="i4")
        n=q["complete"]
    else:raise ValueError("unknown study")
    if (len(set(idx))!=len(idx) or np.any(idx<0) or np.any(idx>=n)or not np.isfinite(x).all()or
        np.any(v<0)or np.any(v>1)or not np.isfinite(v).all()):raise ValueError("invalid observation")
    tags=dict(version=m["version"],seed=m["seed"],n=n,count=len(idx),actor=m["actor"],finish=m["finish"],
       bank=m["bank"],ledger=q["receipt"],file=sha(f))
    return x,v,flags,idx,tags


@torch.no_grad()
def predictors(bundle,x):
    logits=[]
    for params in bundle["states"]:
        net=Exchange(bundle["features"],bundle["width"]);net.load_state_dict(params)
        logits.append(net.cuda().eval()(x))
    z=torch.stack(logits);pooled=z.softmax(-1).mean(0).clamp_min(1e-7)
    means=mean(z);mean0=means.mean(0);sd=means.std(0,unbiased=False)
    shape=pooled.view(-1,3,3);marginal=torch.cat((shape.sum(1),shape.sum(2)),1)
    return torch.cat((marginal,mean0,sd,mean0[:,1:]-mean0[:,:1]),1),pooled.log()


class Revision(nn.Module):
    def __init__(self):
        super().__init__()
        self.residual=nn.Linear(11,9)
        nn.init.zeros_(self.residual.weight);nn.init.zeros_(self.residual.bias)
    def forward(self,z,anchor):
        return anchor+self.residual((z*8).clamp(-3,3))

def loss(logits,y,f):
    joint=logits.log_softmax(-1)
    full=-(y*joint).sum(1)
    # If assistance was never switched on, the second contrast cannot
    # be observed. Marginalize it, instead of declaring its outcome zero.
    marginal=joint.reshape(-1,3,3).logsumexp(2)
    first=-(y.reshape(-1,3,3).sum(2)*marginal).sum(1)
    return torch.where(f==0,first,full).mean()


def count(entries,observed,mask,trust):
    keep=mask&trust
    y=observed[keep]
    n=int(mask.sum());err=float(np.linalg.norm(y))
    return dict(n=n,accepted=int(keep.sum()),changes=int((y!=0).sum()),net=float(y.sum()),rescued=int((y>0).sum()),
        harmed=int((y<0).sum()),lower=round(float(y.sum()-1.96*err),3),eligible=float(observed[mask].sum()))

def fit(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    c.out.mkdir();rng=np.random.default_rng(c.seed)
    chunks=[];origins=[]
    for fd in c.inputs:
        msg=actual(fd,c.candidate)
        if msg is None:continue
        x,v,flags,roots,tags=msg
        idx=rng.permutation(tags["n"])[roots]%8
        chunks.append((x,v,flags,idx))
        origins.append(tags)
    if (not chunks or len(set(k["seed"]for k in origins))!=len(chunks)or
        any(len({k[field]for k in origins})!=1 for field in ("bank","actor","finish"))):
        raise ValueError("unusable cohorts")
    x,v,flag,idx=map(np.concatenate,zip(*chunks))
    if len(x)<200:raise ValueError("no support")
    parent=torch.load(c.candidate,map_location="cpu",weights_only=True)
    data=torch.as_tensor(x,device="cuda").float()
    z,prior=predictors(parent,data);flag_tensor=torch.as_tensor(flag,device="cuda")
    y=truth(torch.as_tensor(v,device="cuda").float())
    train,tune,held=map(np.flatnonzero,[idx<5,idx==5,idx>=6])
    if not len(tune)or not len(held):raise ValueError("empty test")
    net=Revision().cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.009,weight_decay=.20)
    w=c.out/"revision.pt";restart=c.out/"restart.pt"
    best=float("inf")
    def evaluate(rows):
        logit=net(z[rows],prior[rows])
        return loss(logit,y[rows],flag_tensor[rows])
    for step in range(1,321):
        net.train();err=evaluate(train)+.024*sum(p.square().sum()for p in net.parameters())
        if not torch.isfinite(err):raise FloatingPointError("bad prediction")
        opt.zero_grad(set_to_none=True);err.backward();opt.step()
        if step%20==0:
            net.eval()
            with torch.no_grad():cost=evaluate(tune).item()
            if cost<best:
                best=cost
                torch.save(dict(version=REV,model=net.state_dict(),teacher=sha(c.candidate),origins=origins,
                    driver=sha(__file__),step=step),w)
                torch.save(dict(seed=c.seed,step=step,optimizer=opt.state_dict(),sha=sha(w)),restart)
    obj=torch.load(w,map_location="cpu",weights_only=True);net.load_state_dict(obj["model"])
    with torch.no_grad():
        after=net(z,prior)
        drift=mean(after).cpu().numpy()
        delta=v[:,1::2]-v[:,::2]
        checks={}
        for role,group in (("plain",0),("prepared",1),("exploration",2)):
            h=0 if group==0 else 1
            checks[role]=count(len(x),delta[:,h],(idx>=6)&(flag==group),drift[:,h]>0)
        before=float(loss(prior[held],y[held],flag_tensor[held]))
        new=float(loss(after[held],y[held],flag_tensor[held]))
    ok=bool(new<before and checks["plain"]["lower"]>0 and checks["plain"]["changes"]>=6)
    save(c.out/"summary.json",dict(version=REV,source=origins,sha=sha(w),restart=sha(restart),generation=53,
         driver=sha(__file__),steps=320,selected=obj["step"],training=len(train),tune=len(tune),held=len(held),
         trial=ok,old_loss=before,new_loss=new,diagnostic=checks,
         scope="post-selection validation, no independent win claim"))
    save(c.job/"public.json",dict(phase="done",generation=53,roots=len(train),steps=320,requested=320))
    print("RELIABILITY",before,new,checks,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","candidate"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inputs",type=Path,nargs=2,required=True)
    p.add_argument("--seed",type=int,default=210674443)
    fit(p.parse_args())
