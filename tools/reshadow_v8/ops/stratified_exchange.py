"""R108: learn a bounded exchange policy from randomized, complete games.

The frozen world and clock models only encode public menu shape. The loss is
the joint distribution of actual paired changes in terminal game scores. A
doubly robust value estimator accounts for how the alternative was offered.
Never score a proposed action using the unobserved result of another arm.
"""
import argparse,math
from pathlib import Path
import torch
from torch import nn
import numpy as np
from common_outcomes import read,CommonWorld,benefits
from deliberation_clock import Clock,VERSION as CLOCK
from wave import save,sha

REV="stratified-exchange-110"

@torch.no_grad()
def embed(teacher,clock,g,x,y,ep,pad,b):
    # One public encoding per decision, not one simulation per action.
    i=torch.arange(len(b),device=b.device)
    k=torch.full_like(b,2)
    leads=torch.arange(y.shape[1],device=b.device)[None,:].expand(len(g),-1)
    ids=torch.cat((b[:,None],leads),1)
    state,a=teacher.encode(g,x,y,ep,pad,k)
    m,z=teacher.responses(state,a,ids,torch.zeros_like(ids))
    plus,minus=benefits(m,z)
    c,acts=clock.visible.encode(g,x,y,ep,pad,k)
    def expand(v):
        return v[:,None,:].expand(-1,y.shape[1],-1)
    prior=expand(acts[i,b]);m0=expand(a[i,b])
    pool=expand(acts.masked_fill(pad[:,:,None],-1.e4).amax(1))
    query=torch.cat((expand(g[:,:15]),expand(c),prior,acts,acts-prior,pool),2)
    aware=clock.value(clock.probe(query)).sigmoid()
    pair=torch.cat((plus[:,1:,None],minus[:,1:,None],aware,(z[:,1:]-z[:,:1]).tanh()),2)
    return torch.cat((expand(g[:,:15]),expand(state),m0,a,a-m0,pair),2)


class Exchange(nn.Module):
    def __init__(self,n,d):
        super().__init__()
        self.net=nn.Sequential(nn.Dropout(.12),nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),
            nn.Dropout(.16),nn.Linear(d,9))
    def forward(self,x):
        return self.net(x)

def truth(v):
    # Three signed changes per arm, with an exact fractional representation
    # of draws. The nine cells preserve paired dependence between finishers.
    delta=v[:,1::2]-v[:,::2]
    p=torch.stack(((-delta).relu(),1-delta.abs(),delta.relu()),-1)
    return (p[:,0,:,None]*p[:,1,None,:]).reshape(-1,9)

def mean(logit):
    cell=logit.softmax(-1).reshape(*logit.shape[:-1],3,3)
    a,b=cell.sum(-1),cell.sum(-2)
    return torch.stack((a[...,2]-a[...,0],b[...,2]-b[...,0]),-1)

def source(c):
    root=c.input;p=read(root/"protocol.json");s=read(root/"summary.json")
    assignment=read(root/"assignment.json")
    starts=len(assignment["seat"])
    if (assignment["arms"]!=4 or len(assignment["rival"])!=starts or
        p.get("count",starts)!=starts or s["starts"]!=starts or starts%544):
        raise ValueError("invalid four-way assignment")
    p["count"]=starts
    f=root/"support.npz"
    if (p["version"]not in ("logged-support-107","uniform-support-109")or p["split"]!="train"or p["mode"]!="collect"or
        p["assignment"]!=sha(root/"assignment.json")or p["market"]!=sha(c.teacher)or
        s["unknown"]or s["receipt"]!=sha(root/"arena/games.jsonl")or
        s["protocol"]!=sha(root/"protocol.json")or s["tape"]!=sha(root/"factorial.npz")
        or s["forks"]["file"]!=sha(f) or s["starts"]!=p["count"]):
        raise ValueError("wrong source")
    frozen=read(c.clock.parent/"summary.json")
    base=torch.load(c.teacher,map_location="cpu",weights_only=True)
    origin=torch.load(c.clock,map_location="cpu",weights_only=True)
    if (frozen["sha"]!=sha(c.clock)or origin["version"]!=CLOCK or origin["driver"]!=sha(Path(__file__).with_name("deliberation_clock.py"))
        or base["driver"]!=sha(Path(__file__).with_name("common_outcomes.py"))
        or any(tag["seed"]==p["seed"]or any(tag[k]!=p[k]for k in ("actor","finish","bank"))
          for tag in base["origins"]+origin["origins"])):raise ValueError("teacher leakage")
    world=CommonWorld(base["width"],base["modes"]);world.load_state_dict(base["state"]);world.cuda().eval()
    clock=Clock(origin["width"]);clock.load_state_dict(origin["net"]);clock.cuda().eval()
    with np.load(f,allow_pickle=False)as a:
        h=a["h"].astype("i8")
        g,x,y=[torch.as_tensor(a[k],device="cuda")for k in ("g","x","y")]
        logged=a["planner"][:,0].copy();scores=a["score"].astype("f");valid=a["matched"].astype(bool)
    with np.load(root/"factorial.npz",allow_pickle=False)as f0:
        if not np.array_equal(f0["eligible"][h[:,0]],valid)or not np.array_equal(f0["all_payoffs"][h[:,0]],scores):
            raise ValueError("joined outcomes")
    uid,turn,b,a,ne,na=h.T
    if (len(set(uid))!=len(uid)or s["matched"]!=int(valid.sum())or ne.sum()!=len(x)or na.sum()!=len(y)
        or len(logged)!=len(y)or np.any((b<0)|(b>=na)|(a<0)|(a>=na)|(a==b))or valid.sum()<576):
        raise ValueError("legal-arm support")
    ix=np.flatnonzero(valid);ix=ix[np.argsort(np.maximum(ne[ix],na[ix]))]
    def gpu(z):return torch.as_tensor(z,device="cuda")
    oi=ne.cumsum()-ne;oj=na.cumsum()-na
    if (logged[oj+b].any()or not np.allclose(np.add.reduceat(logged,oj),1,atol=2.e-6)
        or (logged[oj+a]<=0).any()or not np.isfinite(logged).all()):raise ValueError("propensity mismatch")
    feats=[];probs=[]
    for start in range(0,len(ix),256):
        j=ix[start:start+256]
        def pull(t,off,n):
            col=torch.arange(n[j].max(),device="cuda")[None,:]
            pad=col>=gpu(n[j])[:,None]
            ind=(gpu(off[j])[:,None]+col).masked_fill(pad,0)
            return t[ind].float(),pad,ind
        X,E,_=pull(x,oi,ne);Y,M,index=pull(y,oj,na)
        z=embed(world,clock,g[gpu(j)].float(),X,Y,E,M,gpu(b[j]))
        feats.append(z[~M]);probs.append(gpu(logged)[index[~M]])
    packed=torch.cat(feats);prob=torch.cat(probs).double().cpu().numpy()
    offset=na[ix].cumsum()-na[ix];index=offset+a[ix]
    if not np.allclose(prob[index],logged[oj[ix]+a[ix]]):raise ValueError("incorrect chosen propensity")
    meta=dict(actor=p["actor"],finish=p["finish"],bank=p["bank"],start_seed=p["seed"],origin=s["receipt"],
         support=s["forks"]["file"],clock=sha(c.clock),teacher=sha(c.teacher),clock_code=origin["driver"],
         teacher_code=base["driver"],roots=len(ix),starts=p["count"],unaligned=s["misaligned"])
    return packed,prob,index,na[ix],gpu(scores[ix]),uid[ix],meta


def stats(w):
    n=len(w);val=w.sum()
    sd=float(np.linalg.norm(w-w.mean())*math.sqrt(n/max(1,n-1)))
    return dict(total=round(float(val),4),se=round(sd,4),lower=round(float(val-1.96*sd),4))

def evaluate(m,sigma,cost,head,ids,na,logged,taken,observed):
    # Gate mixes back into the incumbent. target/logging <= 3 at all times.
    starts=na.cumsum()-na
    win=m[:,head]
    clearance=win-.75*sigma[:,head]-cost
    ratio=np.minimum(3,np.maximum(0,clearance/.012))
    total=np.add.reduceat(logged*ratio,starts)
    ratio/=np.repeat(np.maximum(total,1),na)
    target=ratio*logged
    prob=np.add.reduceat(target,starts)
    d_hat=np.add.reduceat(target*win,starts)
    y=observed[:,head];w=ratio[taken]
    ipw=w*y
    residual=w*(y-win[taken])
    dr=d_hat+residual
    if (np.max(w)>3.00001 or prob.max()>1.00001 or not np.isfinite(dr).all()):
        raise ValueError("support exceeded")
    return dict(cut=cost,n=len(ids),interventions=round(float(prob[ids].sum()),2),
         observed=int((w[ids]>0).sum()),effective=round(float(w[ids].sum()**2/max((w[ids]**2).sum(),1.e-12)),2),
         direct=stats(d_hat[ids]),weighted=stats(ipw[ids]),adjusted=stats(dr[ids]))


def fit(c):
    torch.set_num_threads(1);c.out.mkdir()
    left=source(c)
    c.input=c.second
    right=source(c)
    one,two=left[-1],right[-1]
    if one['start_seed']==two['start_seed'] or any(one[k]!=two[k]for k in ('bank','actor','finish','teacher','clock')):
        raise ValueError('duplicate or incompatible cohort')
    x=torch.cat((left[0],right[0]))
    logged=np.concatenate((left[1],right[1]))
    taken=np.concatenate((left[2],right[2]+len(left[1])))
    na=np.concatenate((left[3],right[3]))
    v=torch.cat((left[4],right[4]))
    info={**one,'mode':'two logged distributions','second':two,'size':len(na)}
    # Never repurpose the first cohort's tune or audit examples. Final
    # transport is measured only on held-out new uniform openings.
    part1=np.random.default_rng(c.seed).permutation(one['starts'])[left[5]]%8
    part2=np.random.default_rng(c.seed+719).permutation(two['starts'])[right[5]]%8
    idx=np.concatenate((np.where(part1<6,part1,9),part2))
    # The single randomized action is paired with the actual control in
    # both contexts. Never pool ordinary and assisted score differences.
    train,tune,audit=map(np.flatnonzero,[idx<6,idx==6,idx==7])
    if min(len(tune),len(audit))<72:raise ValueError("small folds")
    feat=x[torch.as_tensor(taken,device="cuda")];labels=truth(v)
    obs=(v[:,1::2]-v[:,::2]).cpu().numpy()
    tr=torch.as_tensor(train,device="cuda");dev=torch.as_tensor(tune,device="cuda")
    models=[];optims=[];checkpoints=[];selected=[]
    print("COUNTS",len(train),len(tune),len(audit),int(len(x)),flush=True)
    for j in range(c.models):
        torch.manual_seed(c.seed+113*j)
        m=Exchange(x.shape[1],c.width).cuda()
        opt=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=.06)
        sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00011)
        best=float("inf");at=0;state=None
        buffer=c.out/("member-%d.pt"%j)
        for t in range(1,c.steps+1):
            m.train()
            i=tr[torch.randint(len(tr),(192,),device="cuda")]
            z=m(feat[i])
            loss=-(labels[i]*z.log_softmax(1)).sum(1).mean()
            if not torch.isfinite(loss):raise ValueError("bad joint contrast")
            opt.zero_grad(set_to_none=True);loss.backward();nn.utils.clip_grad_norm_(m.parameters(),1.0)
            opt.step();sched.step()
            if t%80==0 or t==c.steps:
                m.eval()
                with torch.no_grad():
                    score=-(labels[dev]*m(feat[dev]).log_softmax(1)).sum(1).mean().item()
                if score<best:
                    best=score;at=t
                    torch.save(dict(model=m.state_dict(),optimizer=opt.state_dict(),schedule=sched.state_dict(),
                        seed=c.seed+113*j,step=t,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state()),buffer)
        state=torch.load(buffer,map_location="cpu",weights_only=True)
        m.load_state_dict(state["model"]);m.eval()
        models.append(state["model"]);optims.append({k:v for k,v in state.items()if k!="model"});selected.append(at)
        with torch.no_grad():
            checkpoints.append(mean(m(x)).double().cpu().numpy())
        print("MEMBER",j,at,best,flush=True)
        save(c.job/"public.json",dict(phase="fit",generation=c.generation,roots=len(train),steps=(j+1)*c.steps,requested=c.steps*c.models))
    m=np.mean(checkpoints,axis=0);sd=np.std(checkpoints,axis=0)
    results={};qualified={}
    for j,k in enumerate(("ordinary","supported")):
        def score(cost,ids):
            return evaluate(m,sd,cost,j,ids,na,logged,taken,obs)
        options=[score(z,tune)for z in (0.,.01,.02,.04,.06,.08)]
        feasible=[z for z in options if z["effective"]>=20 and z["interventions"]>=24]
        chosen=max(feasible or options,key=lambda z:z["adjusted"]["lower"])
        test=score(chosen["cut"],audit)
        qualified[k]=bool(chosen["effective"]>=20 and chosen["adjusted"]["total"]>0 and
            chosen["weighted"]["total"]>0 and test["effective"]>=20 and test["weighted"]["total"]>0
            and test["adjusted"]["lower"]>0)
        results[k]=dict(tune=chosen,audit=test,screen=qualified[k])
        print("DIAG",k,results[k],flush=True)
    w=c.out/"exchange.pt";rest=c.out/"restart.pt"
    torch.save(dict(version=REV,description=info,states=models,selected=selected,
        width=c.width,features=x.shape[1],cuts={k:r["tune"]["cut"]for k,r in results.items()},
        driver=sha(__file__)),w)
    torch.save(dict(states=optims,sha=sha(w),seed=c.seed,steps=c.steps,version=REV),rest)
    save(c.out/"summary.json",dict(version=REV,generation=c.generation,sha=sha(w),restart=sha(rest),training=len(train),
        tune=len(tune),diagnostic=len(audit),results=results,trial=qualified["ordinary"],supported=qualified["supported"],
        driver=sha(__file__),source=info,seed=c.seed,selected=selected,steps=c.steps*c.models,
        scope="bounded, paired off-policy estimate; no guarantee of full-game gain"))
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=len(train),steps=c.steps*c.models))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","input","second","teacher","clock"):p.add_argument("--"+k,type=Path,required=True)
    for k,v in (("width",48),("models",5),("steps",560),("seed",158261575),("generation",50)):
        p.add_argument("--"+k,type=int,default=v)
    fit(p.parse_args())
