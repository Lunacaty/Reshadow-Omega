"""R119. One causal record for signing an entire revisable policy.

On the first proposed switch, accept the whole public R116 controller or
stay with the other pilot until terminal. The two observed results are then
exact policy payoffs. Later steps cannot leak into the contract features.
No proxy for a rejected move and no assumption about unchosen actions.
"""
from pathlib import Path
import argparse
import numpy as np
import torch
from torch import nn
from wave import sha,save
from common_outcomes import read

REV="episode-signature-119"

def key(x,forecast,turn,step):
    # Initial menu, earlier public history, and predictions at the first
    # proposal. No field can encode game ID, subsequent actions or outcomes.
    return torch.cat((turn.float()[:,None]/12,step.float()[:,None]/30,forecast,x[:,:15],x[:,15:]),1)

class Judge(nn.Module):
    def __init__(self,n,m=24):
        super().__init__()
        self.deep=nn.Sequential(nn.Dropout(.25),nn.Linear(n,m),nn.LayerNorm(m),
                                nn.SiLU(),nn.Dropout(.15),nn.Linear(m,3))
        self.wide=nn.Linear(37,3)
    def forward(self,x):
        return self.deep(x)+self.wide(x[:,:37])

def ensemble(models,x):
    p=torch.stack([m(x).softmax(-1) for m in models])
    z=p[...,2]-p[...,0]
    return z.mean(0)-.35*z.std(0,unbiased=False)

def metric(z):
    n=len(z);effect=float(z.sum());se=float(np.linalg.norm(z-z.mean()))if n else 0.
    return dict(n=n,net=effect,better=int((z>0).sum()),worse=int((z<0).sum()),
             lower=effect-1.96*se,upper=effect+1.96*se)

def observations(c):
    root=c.input
    p=read(root/"protocol.json");d=read(root/"summary.json")
    a=read(root/"assignment.json")
    f=root/"active.npz"
    if (p["split"]!="train"or p["version"]!="adaptive-opportunity-116"or p["solver"]!=0
        or p["assignment"]!=sha(root/"assignment.json")or p["executor"]!=sha(Path(__file__).with_name("adaptive_opportunity.py"))
        or p["weights"]!=sha(c.proof)or d["receipt"]!=sha(root/"arena/games.jsonl")
        or d["unknown"]or d["mulligan_difference"]or d["unchanged_mismatch"]or not d["neural_only"]
        or d["tape"]["file"]!=sha(f)or d["complete"]!=len(a["seat"])or d["complete"]!=p["count"]):
        raise ValueError("must use the original sealed policy pair")
    with np.load(f,allow_pickle=False)as z:
        h=z["h"];x=z["feature"];v=z["score"];pred=z["projection"]
    first=h[:,5]==0;ids=h[first,0]//2;t=h[first,1];tick=h[first,2]
    pay=v[first];gain=pay[:,1]-pay[:,0]
    if (len(set(ids))!=len(ids)or d["touched"]!=len(ids)or len(h)!=d["edits"]
        or not np.array_equal(h[first,0],np.asarray(a["active"])[ids])
        or float(gain.sum())!=d["all_effect"]["net"]or not np.isfinite(x).all()or not np.isfinite(pred).all()):
        raise ValueError("broken first exposure")
    idx=np.random.default_rng(c.seed).permutation(d["complete"])%6
    def gpu(z):return torch.as_tensor(z,device="cuda").float()
    y=gpu(gain)
    inputs=key(gpu(x[first]),gpu(pred[first]),gpu(t),gpu(tick))
    labels=torch.stack(((-y).relu(),1-y.abs(),y.relu()),-1)
    origin=dict(policy=p["weights"],actor=p["actor"],bank=p["bank"],finish=p["finish"],episode=p["executor"],
              forecast=p["training_driver"],teacher=p["auxiliaries"],rivals=p["rivals"],
              source_seed=p["seed"],receipt=d["receipt"],file=sha(f))
    return inputs,labels,ids,gain,idx,origin

def fit(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    c.out.mkdir()
    x,y,ids,gain,fold,origin=observations(c)
    tr,dev,audit=[np.flatnonzero(fold[ids]<4),np.flatnonzero(fold[ids]==4),np.flatnonzero(fold[ids]==5)]
    if min(len(dev),len(audit))<96:raise ValueError("few policy forks")
    center=x[tr].mean(0);scale=x[tr].std(0).clamp_min(.005)
    q=((x-center)/scale).clamp(-5,5)
    take=torch.as_tensor(tr,device="cuda")
    nets=[];states=[];restarts=[];selected=[]
    for j in range(c.models):
        torch.manual_seed(c.seed+151*j)
        model=Judge(q.shape[1]).cuda();opt=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.08)
        sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00015)
        path=c.out/("member-%d.pt"%j);best=float('inf')
        def loss(idx):return -(y[idx]*model(q[idx]).log_softmax(-1)).sum(1).mean()
        for n in range(1,c.steps+1):
            model.train()
            i=take[torch.randint(len(take),(128,),device="cuda")]
            value=loss(i)
            if not torch.isfinite(value):raise ValueError("nonfinite episode gradient")
            opt.zero_grad(set_to_none=True);value.backward();nn.utils.clip_grad_norm_(model.parameters(),1)
            opt.step();sched.step()
            if n%40==0:
                model.eval()
                with torch.no_grad():check=loss(dev).item()
                if check<best:
                    best=check
                    torch.save(dict(state=model.state_dict(),optimizer=opt.state_dict(),schedule=sched.state_dict(),
                         step=n,seed=c.seed+151*j,cpu=torch.get_rng_state(),cuda=torch.cuda.get_rng_state()),path)
        p=torch.load(path,weights_only=True,map_location="cpu")
        state=p.pop("state");states.append(state);model.load_state_dict(state);nets.append(model.eval())
        selected.append(p["step"]);restarts.append(p)
        save(c.job/"public.json",dict(phase="fit",generation=60,roots=len(tr),steps=(j+1)*c.steps,requested=c.steps*c.models))
    with torch.no_grad():signed=ensemble(nets,q).cpu().numpy()
    def evaluate(ix,games,cut):
        yes=signed[ix]>=cut
        a,d=np.zeros(len(fold)),np.zeros(len(fold))
        a[ids[ix]]=gain[ix];d[ids[ix]]=np.where(yes,gain[ix],0)
        return dict(opportunities=len(ix),signed=int(yes.sum()),reject=int((~yes).sum()),
            all=metric(a[games]),gated=metric(d[games]),versus_full=metric((d-a)[games]))
    # Lock a signing rate before examining the untouched episodes.
    offers=[float(np.quantile(signed[dev],u))for u in (.1,.2,.35,.5,.65,.8)]
    def priority(z):
        r=evaluate(dev,fold==4,z)
        return r["gated"]["lower"]+.5*r["versus_full"]["lower"]
    cut=max(offers,key=priority)
    tune=evaluate(dev,fold==4,cut);held=evaluate(audit,fold==5,cut)
    screen=bool(held["gated"]["net"]>0 and held["versus_full"]["net"]>0
                and tune["gated"]["net"]>0 and tune["versus_full"]["net"]>0)
    meta=dict(version=REV,origin=origin,driver=sha(__file__),training=len(tr),selected=selected,cut=cut,seed=c.seed,
           steps=c.steps*c.models,generation=60,trial=screen,tune=tune,diagnostic=held,features=q.shape[1],
           scope="Exact optional contract on held-out full episodes; new paired starts required.")
    w=c.out/"policy.pt";r=c.out/"restart.pt"
    torch.save(dict(metadata=meta,states=states,center=center.cpu(),scale=scale.cpu()),w)
    torch.save(dict(sha=sha(w),members=restarts),r)
    save(c.out/"summary.json",dict(**meta,sha=sha(w),restart=sha(r)))
    save(c.job/"public.json",dict(phase="done",generation=60,roots=len(tr),steps=c.steps*c.models,requested=c.steps*c.models))
    print("EFFECT",tune,held,screen,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","input","proof"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,default=44333759);p.add_argument("--steps",type=int,default=360)
    p.add_argument("--models",type=int,default=5)
    fit(p.parse_args())
