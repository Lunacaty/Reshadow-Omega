"""Uncertainty-aware sequential replacement from complete training quartets.
The only utility target is the terminal paired difference for each strategy.
We model, separately, whether changing upstream actually changes the outcome
and which way it changes. Entire matchup cells are hidden during selection.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from wave import sha,save
from torch.nn import functional as F


def blocks(x):
    s=x[:,:244];a=x[:,244:451];b=x[:,451:658]
    return (s[:,:16],s[:,16:92],s[:,92:244],x[:,658:],a[:,:16],b[:,:16],a[:,16:196],b[:,16:196],
            b[:,16:196]-a[:,16:196],a[:,196:206],b[:,196:206],a[:,206:]-b[:,206:])


def encode(x,scale=None):
    parts=blocks(x)
    if scale is None:scale=[(s.mean(0),s.std(0).clamp_min(.09)) for s in parts]
    vector=[]
    for (m,v),u in zip(scale,parts):
        z=((u-m)/v).clamp(-3,3)
        vector.append(F.normalize(torch.cat((z,torch.ones_like(z[:,:1])),1),dim=1))
    return torch.cat(vector,1)/len(vector)**.5,scale


def model(x,r):
    v,scale=encode(x)
    # Match each upstream producer with its own retention sibling.
    a,b,c,d=r.unbind(1)
    effect=torch.stack((b-a,c-a,d-b),1)
    relevance=(effect!=0).float()
    vector=torch.cat((effect,relevance),1)
    avg=vector.mean(0);z=vector-avg
    k=(v@v.T).clamp(-1,1)
    k=.5*k+.5*((k-1)*2.7).exp()
    k.diagonal().add_(1.5)
    L=torch.linalg.cholesky(k)
    coeff=torch.cholesky_solve(z,L)
    return dict(matrix=v,scale=scale,bias=avg,coeff=coeff,L=L,sd=z.square().mean(0).sqrt())


def estimate(f,x):
    v,_=encode(x,f["scale"])
    p=v@f["matrix"].T
    k=.5*p+.5*((p-1)*2.7).exp()
    pred=k@f["coeff"]+f["bias"]
    novelty=(1-torch.linalg.solve_triangular(f["L"],k.T,upper=False).square().sum(0)).clamp_min(0).sqrt()
    raw,odds=pred.chunk(2,1)
    # Enforce that a zero-probability event cannot have high impact.
    strength=odds.clamp(0,1)
    raw=raw.minimum(strength).maximum(-strength)
    a,b,c=raw.unbind(1)
    m,n,o=(f["sd"][:3][None]*novelty[:,None]).unbind(1)
    gain=torch.stack((a,b,a+c),1)
    risk=torch.stack((m,n,(m.square()+o.square()).sqrt()),1)
    return gain,risk


def score(g,r,penalty):
    merit=g-r*penalty
    return torch.cat((torch.zeros_like(g[:,:1]),merit),1).argmax(1)


class Controller:
    def __init__(self,c,bank):
        data=torch.load(c.model,map_location="cuda",weights_only=True)
        if (data["method"]!="upstream-panel-v1" or data["bank"]!=bank.rules_hash or data["reference"]!=sha(c.init)
                or data["prior"]!=sha(c.pairs) or data["producer"]!=sha(c.producer) or data["finish"]!=sha(c.finish)):
            raise ValueError("not the fitted controller")
        self.model=data["model"];self.coef=data["penalty"]

    def __call__(self,x):
        g,r=estimate(self.model,x)
        return score(g,r,self.coef)


def train(c):
    torch.set_num_threads(1)
    root=c.source
    p=json.loads((root/"protocol.json").read_text());s=json.loads((root/"summary.json").read_text())
    if (p["split"]!="train" or p["branches"]!=4 or p["budget"] or s["origins"]!=sha(root/"origins.npz")
       or s["payoff"]!=sha(root/"payoff.npz")):raise ValueError("training-only matched origin set")
    with np.load(root/"payoff.npz",allow_pickle=False) as v:
        keep=np.flatnonzero(v["valid"])
        ref=v["ref"][keep];reward=v["reward"][keep].astype("f")*.5
    with np.load(root/"origins.npz",allow_pickle=False) as v:
        q=v["candidates"][ref];x=v["state"][ref].astype("f")
    if not np.array_equal(q[:,0],keep*4):raise ValueError("unaligned receipts")
    c.out.mkdir()
    save(c.job/"public.json",dict(phase="train",roots=0,requested=len(x),steps=0,generation=81))
    assets={k:p[k] for k in ("reference","producer","prior","finish","bank")}
    val=torch.tensor(reward,device="cuda");x=torch.tensor(x,device="cuda")
    group=np.random.default_rng(c.seed).permutation(272)[keep%272]%8
    g=torch.zeros(len(x),3,device="cuda");r=torch.zeros_like(g)
    for k in range(8):
        hold=torch.as_tensor(group==k,device="cuda")
        if hold.any():g[hold],r[hold]=estimate(model(x[~hold],val[~hold]),x[hold])
    details=[];ids=torch.arange(len(val),device="cuda")
    for coef in (0,.08,.16,.28,.40,.55,.8):
        chosen=score(g,r,coef)
        gain=val[ids,chosen]-val[:,0]
        sums=torch.zeros(8,device="cuda")
        sums.scatter_add_(0,torch.tensor(group,dtype=torch.long,device="cuda"),gain)
        details.append(dict(penalty=coef,choice=torch.bincount(chosen,minlength=4).tolist(),plus=int((gain>0).sum()),
                            minus=int((gain<0).sum()),net=float(gain.sum()),folds=sums.tolist(),
                            lower=float(sums.mean()-sums.std()/8**.5)))
    policy=max(details,key=lambda z:(z["lower"],z["penalty"]))
    select=dict(method="upstream-panel-v1",cells=272,phases=details,penalty=policy["penalty"],
                count=len(x),code=sha(__file__),source=s["origins"],payoff=s["payoff"],seed=c.seed,
                deployable=policy["lower"]>0 and policy["plus"]>=10,**assets)
    torch.save(dict(select,model=model(x,val)),c.out/"gate.pt")
    save(c.out/"manifest.json",dict(select,digest=sha(c.out/"gate.pt")))
    print("BEST",policy,"deployable",select["deployable"],flush=True)
    print("WEIGHTS",sha(c.out/"gate.pt"),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=len(x),requested=len(x),steps=8))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","source","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    train(p.parse_args())
