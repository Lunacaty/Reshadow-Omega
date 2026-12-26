"""A conservative stopping policy from physical matched outcomes.

The question here is narrow: once ending the turn is competitive after
hiding only the resource currently about to be spent, how much can we
afford to give up? Estimate pass-once and the incremental effect of making
that pass renewable for the same physical object. No name or deck features.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from torch.nn import functional as F
from wave import sha,save


def groups(x):
    g=x[:,:16]
    first=x[:,244:459]
    end=x[:,459:674]
    actual=first[:,206:214]
    when=end[:,206:214]
    cost=torch.cat((first[:,214:215]-end[:,214:215],g,first[:,8:10],
                    actual,when,when-actual),1)
    return cost,first[:,16:68],first[:,172:196],first[:,196:206],x[:,16:92],x[:,92:244],x[:,674:]


def transform(x,prior=None):
    parts=groups(x)
    if prior is None:prior=[(a.mean(0),a.std(0).clamp_min(.05)) for a in parts]
    out=[]
    for a,(mean,std) in zip(parts,prior):
        v=((a-mean)/std).clamp(-3,3)
        out.append(F.normalize(torch.cat((v,torch.ones_like(v[:,:1])),1),dim=1))
    return torch.cat(out,1)/len(parts)**.5,prior


def kernel(x,y):
    c=(x@y.T).clamp(-1,1)
    return .65*c+.35*torch.exp(2*(c-1))


def fit(x,y):
    ref,prior=transform(x)
    g=kernel(ref,ref)
    g.diagonal().add_(2)
    a,b,c=y[:,:3].unbind(1)
    targets=torch.stack((b-a,c-b,(b!=a).float(),(c!=b).float()),1)
    avg=targets.mean(0)
    weights=torch.linalg.solve(g,targets-avg)
    return dict(ref=ref,transform=prior,coeff=weights,mean=avg)


def predictions(m,x):
    z=transform(x,m["transform"])[0]
    q=kernel(z,m["ref"])@m["coeff"]+m["mean"]
    event=q[:,2:].clamp(0,1)
    impact=q[:,:2].maximum(-event).minimum(event)
    return impact,event


def decide(q,p,penalty):
    # Two sequential choices. Each must pay for itself. The controller
    # cannot buy all later unrelated interventions with one positive bid.
    value=q-penalty*p
    take=value[:,0]>0
    return take.long()*(1+(value[:,1]>0).long())


def train(c):
    torch.set_num_threads(1)
    root=c.source
    s=json.loads((root/"summary.json").read_text());cfg=json.loads((root/"protocol.json").read_text())
    if cfg["split"]!="train" or cfg["budget"] or cfg["branches"]!=4 or not cfg["scope"].startswith("priced stopping"):
        raise ValueError("causal stopping panel required")
    if sha(root/"rolling.npz")!=s["rolling"] or sha(root/"payoff.npz")!=s["payoff"]:
        raise ValueError("unsealed outcomes")
    with np.load(root/"payoff.npz",allow_pickle=False) as f:
        keep=np.where(f["paired"])[0];ref=f["ref"][keep];out=f["reward"][keep].astype("f")*.5
    with np.load(root/"rolling.npz",allow_pickle=False) as f:
        x=f["state"][ref].astype("f");key=f["candidates"][ref]
    if (key[:,0]!=4*keep).any() or len(x)<128:raise ValueError("insufficient common-prefix outcomes")
    next_source=None;before=None;valid_carry=True
    if c.follow is not None:
        newer=c.follow
        p2=json.loads((newer/"protocol.json").read_text());s2=json.loads((newer/"summary.json").read_text())
        if (p2["split"]!="train" or p2["budget"] or p2["branches"]!=3 or p2["query"]!=sha(c.predecessor)
                or p2["seed"]==cfg["seed"] or any(p2[k]!=cfg[k] for k in ("reference","horizon","finish","producer","bank"))):
            raise ValueError("incorrect recruitment policy")
        if s2["rolling"]!=sha(newer/"rolling.npz") or s2["payoff"]!=sha(newer/"payoff.npz"):
            raise ValueError("unsealed active outcomes")
        with np.load(newer/"payoff.npz",allow_pickle=False) as f:
            ii=np.flatnonzero(f["paired"]);rr=f["ref"][ii];newout=f["reward"][ii].astype("f")*.5
        with np.load(newer/"rolling.npz",allow_pickle=False) as f:
            newx=f["state"][rr].astype("f");ids=f["candidates"][rr]
        if not len(newx) or not np.array_equal(ids[:,0],ii*3):raise ValueError("missing active examples")
        frozen=torch.load(c.predecessor,map_location="cuda",weights_only=True)
        if frozen["training"]!=s["rolling"]:raise ValueError("wrong source")
        q,p=predictions(frozen["estimator"],torch.tensor(newx,device="cuda"))
        action=decide(q,p,frozen["risk"]).cpu().numpy()
        gain=newout[np.arange(len(action)),action]-newout[:,0]
        before=dict(games=len(ii),tested=int((action!=0).sum()),positive=int((gain>0).sum()),negative=int((gain<0).sum()),
                    score=float(gain.sum()))
        print("PRIOR",before,flush=True)
        valid_carry=before["score"]>0
        keep=np.concatenate((keep,ii));out=np.concatenate((out[:,:3],newout));x=np.concatenate((x,newx))
        next_source=dict(archive=s2["rolling"],returns=s2["payoff"],gate=p2["query"],new=len(ii),prior=before)
    c.out.mkdir()
    data=torch.tensor(x,device="cuda");labels=torch.tensor(out,device="cuda")
    fold=np.random.default_rng(c.seed).permutation(272)[keep%272]%8
    q=torch.zeros(len(x),2,device="cuda");p=torch.zeros_like(q)
    for k in range(8):
        test=torch.as_tensor(fold==k,device="cuda")
        m=fit(data[~test],labels[~test])
        q[test],p[test]=predictions(m,data[test])
        save(c.job/"public.json",dict(phase="train",roots=k+1,requested=9,generation=81,steps=len(x)))
    ids=torch.arange(len(q),device="cuda");report=[]
    for beta in (0,.10,.22,.35,.50):
        pick=decide(q,p,beta)
        lift=labels[ids,pick]-labels[:,0]
        bycell=torch.zeros(272,device="cuda")
        bycell.scatter_add_(0,torch.tensor(keep%272,device="cuda"),lift)
        total=float(lift.sum());unc=float(bycell.std()*272**.5)
        report.append(dict(risk=beta,cases=torch.bincount(pick,minlength=3).tolist(),
               plus=int((lift>0).sum()),minus=int((lift<0).sum()),total=total,se=unc,bound=total-unc))
    best=max(report,key=lambda w:(w["bound"],w["risk"]))
    meta=dict(version="stopping-correction-v1",training=s["rolling"],payoff=s["payoff"],
       n=len(x),risk=best["risk"],enable=bool(valid_carry and best["bound"]>0 and best["plus"]>=8),options=report,follow=next_source,
       seed=c.seed,script=sha(__file__),**{key:cfg[key] for key in ("reference","horizon","finish","producer","bank")})
    torch.save(dict(meta,estimator=fit(data,labels)),c.out/"close.pt")
    save(c.out/"manifest.json",dict(meta,digest=sha(c.out/"close.pt")))
    print("DECISION",len(x),best,meta["enable"],flush=True)
    print("MODEL",sha(c.out/"close.pt"),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=9,requested=9,steps=len(x)))


class Close:
    def __init__(self,c,bank,production=True):
        m=torch.load(c.close,map_location="cuda",weights_only=True)
        if (m["version"]!="stopping-correction-v1" or m["bank"]!=bank.rules_hash or
            m["reference"]!=sha(c.init) or m["producer"]!=sha(c.producer) or
            m["finish"]!=sha(c.finish) or m["horizon"]!=sha(c.horizon)):
            raise ValueError("wrong ancestors")
        self.model=m["estimator"];self.penalty=m["risk"]
        self.enabled=m["enable"] or not production
    def __call__(self,x):
        if not self.enabled:return torch.zeros(len(x),device=x.device,dtype=torch.long)
        q,p=predictions(self.model,x.half().float())
        return decide(q,p,self.penalty)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","source","out"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--follow",type=Path);p.add_argument("--predecessor",type=Path)
    train(p.parse_args())
