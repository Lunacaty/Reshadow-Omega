"""Predict a whole option's advantage before it is started.
The policy chooses once between two reactive controllers, not a prerecorded
continuation. Paired branches have the same deal, prefix, opponent, legal
menu and optional executor. No wins below the disagreement leak into inputs.
"""
import argparse,json
from pathlib import Path
import numpy as np,torch
from wave import sha,save

def read(source):
    get=lambda f:json.loads((source/f).read_text())
    p,s,t=get("protocol.json"),get("summary.json"),get("programs.json")
    if (p["schema"]!="physical-plan-interaction-1" or p["split"]!="train" or p["branches"]!=4 or
            p["lines"] or s["complete"]!=p["roots"] or s["unknown"] or s["mismatched"] or
            p["programs"]!=sha(source/"programs.json") or s["receipt"]!=sha(source/"arena/games.jsonl") or
            s["policy"]["file"]!=sha(source/"actions.npz") or not get("arena/design.json")["mode"]=="frontier"):
        raise ValueError("paired training source required")
    n=p["roots"]
    seat=np.asarray(t["seat"])
    games={r["id"]:r for r in map(json.loads,(source/"arena/games.jsonl").open())}
    if set(games)!=set(range(n*4)):raise ValueError("unresolved origins")
    wins=np.empty((n,4),np.float32)
    for i in range(n):
        b=games[4*i]
        for a in range(4):
            r=games[4*i+a]
            if (not r["known"] or r["i"]!=i or
                 any(r.get(k)!=b.get(k) for k in ("first","shuffle","deck0","deck1"))):
                raise ValueError("nonmatching physical game")
            wins[i,a]=.5 if r["winner"]==-2 else int(r["winner"]==seat[i])
    with np.load(source/"actions.npz",allow_pickle=False) as a:
        links=a["forks"];feat=a["context"]
    if len(set(links[:,0]))!=len(links) or not np.isfinite(feat).all():raise ValueError("ambiguous launch")
    at=np.full(n*4,-1,int);at[links[:,0]]=np.arange(len(links))
    xs=[];lo=[];side=[];labels=[];audit=[]
    for executor in (0,1):
        a=at[2*executor::4];b=at[(2*executor+1)::4]
        matched=(a>=0)&(b>=0)
        valid=matched&(links[a,1:]==links[b,1:]).all(1)
        equal=np.max(np.abs(feat[a]-feat[b]),1)<.003
        delta=wins[:,2*executor+1]-wins[:,2*executor]
        missing=(a<0)&(b<0)
        if np.any(missing&(delta!=0)):raise ValueError("outcome changed without a launch")
        keep=valid&equal
        roots=np.flatnonzero(keep)
        xs.append(feat[a[roots]])
        labels.append(delta[roots]);lo.append(roots);side.append(np.full(len(roots),executor))
        audit.append(dict(executor=executor,offered=len(roots),unavailable=int(missing.sum()),
             identity_conflict=int((~keep&~missing).sum()),rescues=int((delta[roots]>0).sum()),
             harms=int((delta[roots]<0).sum()),eligible_net=float(delta[roots].sum())))
    return (p,s,n,np.concatenate(xs),np.concatenate(lo),np.concatenate(side),np.concatenate(labels),audit)

def fit(c):
    torch.set_num_threads(1);c.out.mkdir()
    p,s,n,obs,deal,side,adv,audit=read(c.source)
    train_seed=c.seed
    fold=np.random.default_rng(train_seed).permutation(n)%5
    held=fold[deal]==0
    fitted=(~held)&(side==1)
    if fitted.sum()<200:raise ValueError("insufficient paired execution")
    x=torch.as_tensor(obs,device="cuda",dtype=torch.float64)
    y=torch.as_tensor(adv,device="cuda",dtype=x.dtype)
    learn=torch.as_tensor(fitted,device=x.device)
    mean=x[learn].mean(0);std=x[learn].std(0).clamp_min(.035)
    vec=((x-mean)/std).clamp(-4.,4.)
    # Only one correction per physical root. Include ties: a useful policy
    # must know when a difference is unlikely to change the result.
    # Shared features learn a general benefit, while the paired executor
    # enables a separately estimated interaction at the *actual* start.
    base=torch.cat((vec,torch.ones_like(vec[:,:1])*3),1)
    arm=torch.tensor(side,device=x.device,dtype=x.dtype)*2-1
    design=torch.cat((base,.6*arm[:,None]*base),1)
    dim=base.shape[1]
    gen=np.random.default_rng(train_seed+311)
    weights=[];origin=[]
    for k in range(c.members):
        sample=torch.tensor(gen.poisson(1.,size=n)[deal]*(~held),device=x.device,dtype=x.dtype)
        # Origins, not rows, are bootstrapped. Both suffix assignments stay
        # together. Half the members emphasize just the relevant regime.
        sample*=torch.where(arm<0,.25 if k%2 else .70,1.)
        cov=design.T@(sample[:,None]*design)
        lam=sample.sum()*(.45,1.2,3.5,8.)[(k//2)%4]
        cov.diagonal().add_(lam)
        beta=torch.linalg.solve(cov,design.T@(sample*y))
        weights.append(beta[:dim]+.6*beta[dim:])
        origin.append(beta[:dim]-.6*beta[dim:])
        if k%4==3:
            save(c.job/"public.json",dict(phase="train",generation=6,steps=k+1,requested=c.members,roots=k+1))
    weight=torch.stack(weights);ordinary=torch.stack(origin)
    vote=(base@weight.T).cpu().numpy()
    blind=(base@ordinary.T).cpu().numpy()
    always=held&(side==1)
    report=[]
    for k in (0.,.3,.7,1.25):
        commit=vote.mean(1)>k*vote.std(1)
        same=blind.mean(1)>k*blind.std(1)
        use=always&commit
        report.append(dict(safety=k,selected=int(use.sum()),gained=int((use&(adv>0)).sum()),
              lost=int((use&(adv<0)).sum()),net=float(adv[use].sum()),
              ignoring_executor=float(adv[always&same].sum()),changed=int((always&(same!=commit)).sum())))
    path=c.out/"option.pt"
    torch.save(dict(kind="prepare-when-useful-v1",parent={k:p[k] for k in ("actor","finish","order","variant","code")},
          source=sha(__file__),mean=mean.float(),scale=std.float(),weights=weight.float(),ordinary=ordinary.float(),
          safety=.3,split=train_seed,receipt=s["policy"]["file"]),path)
    stats=dict(inputs=audit,all_deals=n,train_deals=int((fold!=0).sum()),internal_deals=int((fold==0).sum()),
         internal_offers=int(always.sum()),unconditional=float(adv[always].sum()),comparisons=report,sha=sha(path))
    save(c.out/"summary.json",stats)
    print("OPTION",stats,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=6,steps=c.members,requested=c.members,roots=c.members))

class Initiate:
    def __init__(self,c,without=False):
        t=torch.load(c.option,map_location="cuda",weights_only=True)
        if (t["kind"]!="prepare-when-useful-v1" or t["source"]!=sha(__file__) or
            t["parent"]!={"actor":sha(c.direct),"order":sha(c.order),"finish":sha(c.finish),
             "variant":c.variant,"code":sha(Path(__file__).with_name("joint_initiation.py"))}):
            raise ValueError("option family mismatch")
        self.mean,self.scale=t["mean"],t["scale"]
        self.weights=t["ordinary" if without else "weights"]
        self.k=t["safety"]
    def __call__(self,x):
        v=((x-self.mean)/self.scale).clamp(-4.,4.)
        u=torch.cat((v,torch.ones_like(v[:,:1])*3),1)@self.weights.T
        return u.mean(1)>self.k*u.std(1,unbiased=False)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","out","job"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("members","seed"):p.add_argument("--"+k,type=int,required=True)
    fit(p.parse_args())