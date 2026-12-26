"""Direct causal estimation for one counterfactual two-by-three intervention.

An orthonormal factorial decomposition estimates separate launch, carry,
duration and interaction effects. All targets are differences of actual
terminal scores with the same origin. The observation is the current public
action menu, not a projected world or the ticket used to sample the fork.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from wave import save,sha,V8RuleBank
from plan_values import Controller,projected

VERSION="physical-program-readout-1"

def basis(device):
    launch=torch.tensor([-1.,1.,-1.,1.,-1.,1.],device=device)
    carry=torch.tensor([-2.,-2.,1.,1.,1.,1.],device=device)
    duration=torch.tensor([0.,0.,-1.,-1.,1.,1.],device=device)
    a=torch.stack([launch,carry,duration,launch*carry,launch*duration])
    return a/a.square().sum(1,keepdim=True).sqrt()

def features(nets,scene,pair):
    x,m=scene.half().float(),pair.half().float()
    mean,risk=projected(nets,x,m)
    core=torch.cat((mean[:,1:],risk[:,1:],m[:,:,-2:].flatten(1),x[:,:15],x[:,-1:]),1)
    state=[];interaction=[]
    for model in nets:
        h=model.state(((x-model.mu)/model.scale).clamp(-4,4))
        p=model.item(((m-model.center)/model.width).clamp(-4,4))
        partial=model.context(torch.cat((h,p[:,0],p[:,1]-p[:,0],model.law(torch.ones(len(h),
                                                         device=h.device,dtype=torch.long))),1))
        state.append(torch.cat((h,p[:,0]+p[:,1],p[:,1]-p[:,0]),1))
        interaction.append(partial)
    return core,torch.cat(state,1),torch.cat(interaction,1)

def project(blocks,normal):
    parts=[torch.ones((len(blocks[0]),1),device=blocks[0].device)]
    for v,(mean,scale,penalty) in zip(blocks,normal):
        parts.append(((v-mean)/scale).clamp(-3,3)*penalty)
    return torch.cat(parts,1)

def fit(blocks,deltas,count,seed):
    # Large blocks are deliberately shrunk. A short physical data set
    # should correct a planning prior rather than relearn the language.
    normal=[(v.mean(0),v.std(0).clamp_min(.04),strength/v.shape[1]**.5)
            for v,strength in zip(blocks,(1.5,.8,1.1))]
    x=project(blocks,normal).double()
    b=basis(x.device).double()
    y=deltas.double()@b.T
    random=torch.Generator(device=x.device).manual_seed(seed+31415)
    learned=[]
    for member in range(count):
        bag=torch.empty((len(x),1),device=x.device,dtype=x.dtype).exponential_(generator=random)
        mass=bag*(len(x)/bag.sum())
        X=x.T*mass.T
        cov=X@x
        yr=X@y
        cov.diagonal().add_(len(x)*.09)
        cov[0,0]-=len(x)*.089
        w=torch.linalg.solve(cov,yr)
        learned.append(w.float())
    return dict(norm=normal,weights=torch.stack(learned,0))

def score(blocks,coef):
    x=project(blocks,coef["norm"])
    raw=x@coef["weights"]
    # A joint effect is identifiable but has least support. Shrink it
    # separately, without replacing actual payoffs by a target heuristic.
    raw[:,:,3:]*=.45
    values=raw@basis(x.device)
    v=values-values[:,:,:1]
    return v.mean(0),v.std(0,correction=0)

def choose(values,risk,factor,floor):
    m,p=(values-factor*risk).max(1)
    return torch.where(m>floor,p,0)

def adjudicate(values,risk,y,rootcount):
    idx=torch.arange(len(y),device=y.device)
    policies=[]
    for factor in (0.,.8,1.6):
        for floor in (.0,.0125,.03):
            picked=choose(values,risk,factor,floor)
            diff=y[idx,picked]-y[:,0]
            lower=float(diff.sum()-1.2*diff.norm())
            counted=torch.bincount(picked,minlength=6)
            policies.append(dict(factor=factor,floor=floor,picks=counted.tolist(),offer=len(idx),
               roots=rootcount,issued=int((picked>0).sum()),net=round(float(diff.sum()),4),
               favorable=int((diff>0).sum()),adverse=int((diff<0).sum()),lower=lower))
    winner=max(policies,key=lambda p:p["lower"])
    return dict(champion=winner,admit=winner["lower"]>0 and winner["favorable"]>=5,
                attempts=policies,ceiling=float((y.max(1).values-y[:,0]).sum()))
def dependencies(c,bank):
    return dict(bank=bank.rules_hash,**{name:sha(getattr(c,name)) for name in
        ("init","route","harvest","direct","finish","values")})

@torch.no_grad()
def run(c):
    c.out.mkdir();torch.set_num_threads(1)
    bank=V8RuleBank.from_json(c.bank)
    deps=dependencies(c,bank)
    p=json.loads((c.grid/"protocol.json").read_text())
    s=json.loads((c.grid/"summary.json").read_text())
    source=c.grid/"program_truth.npz"
    if not (p["split"]=="train" and p["schema"]=="physical-program-grid-1"
            and p["branches"]==6 and p["solver"]==s["unknown"]==0
            and all(p[k]==v for k,v in deps.items()) and p["roots"]==s["deals"]==s["complete"]
            and p["code"]==sha(Path(__file__).with_name("physical_programs.py"))
            and p["actor"]==sha(Path(__file__).with_name("program_player.py"))
            and s["data"]==sha(source)):raise ValueError("not physical support")
    save(c.out/"protocol.json",dict(version=VERSION,split="train",seed=c.seed,grid=s["data"],
       input=deps,readout="orthogonal paired ridge with Bayesian bootstrap",
       selection="first independent 1/5 of physical deals once, lower utility >0, >=5 favorable",source=sha(__file__)))
    save(c.job/"public.json",dict(phase="train",generation=37,roots=0,requested=c.members,steps=0))
    with np.load(source,allow_pickle=False) as a:
        index=a["index"]
        if not (np.array_equal(index,np.flatnonzero(a["available"]&a["match"]))
                and np.array_equal(a["all_score"][index],a["final"])):raise ValueError("not aligned")
        obs,pair,y=[torch.as_tensor(a[n],device="cuda").float() for n in ("scene","pair","final")]
    held=np.random.default_rng(c.seed+3497).permutation(p["roots"])%5==0
    train=torch.as_tensor(~held[index],device=y.device)
    if min(int(train.sum()),int((~train).sum()))<300:raise ValueError("sparse support")
    ctrl=Controller(c,bank)
    x=features(ctrl.nets,obs,pair)
    coef=fit([v[train] for v in x],y[train]-y[train,:1],c.members,c.seed)
    estimates,spread=score([v[~train] for v in x],coef)
    approved=adjudicate(estimates,spread,y[~train],int(held.sum()))
    winner=approved["champion"]
    path=c.out/"contract.pt"
    torch.save(dict(version=VERSION,source=sha(__file__),coef=coef,dependencies=deps,
                    grid=s["data"],admit=approved["admit"],factor=winner["factor"],floor=winner["floor"]),path)
    result=dict(sha=sha(path),admit=approved["admit"],deals=p["roots"],used=int(train.sum()),
            test=int((~train).sum()),unavailable=p["roots"]-len(index),evidence=approved,
            coverage=s["eligible"],regressors=coef["weights"].shape[1])
    save(c.out/"summary.json",result)
    print("PAIRED",winner,"admit",approved["admit"],flush=True)
    save(c.job/"public.json",dict(phase="done",generation=37,roots=c.members,requested=c.members,steps=c.members))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("job","out","bank","init","route","harvest","direct","finish","values","grid"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("seed","members"):p.add_argument("--"+name,type=int,required=True)
    run(p.parse_args())
