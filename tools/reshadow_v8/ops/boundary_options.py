"""R104: learn whether to stop or defer spending without the cost of a pass.

We observe all four terminal outcomes in one matched training root. A
conditional distribution on the entire four-cell vector keeps both kinds
of regret, including their dependence on the future pilot. No linked
resource name, actual order, opponent hand or post-decision data is read
by the feature encoder. Clock and condition are not inserted as rewards.
"""
from pathlib import Path
import argparse, json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from common_outcomes import CommonWorld,VERSION as ORIGIN,read,benefits
from wave import sha,save

VERSION="boundary-options-104"

@torch.no_grad()
def encode(net,g,x,y,ep,pad,base,stop):
    kind=torch.full_like(base,2)
    s,a=net.encode(g[:,:15],x,y,ep,pad,kind)
    leads=torch.stack((base,stop),1)
    m,z=net.responses(s,a,leads,torch.zeros_like(leads))
    plus,minus=benefits(m,z)
    row=torch.arange(len(s),device=g.device)
    first=a[row,base]
    second=a[row,stop]
    # Anonymous and conditioned on the legal menu. A trained predictor
    # supplies features; it never defines which treatment is correct.
    price=torch.cat((m.exp(),(z[:,1]-z[:,0]).tanh(),plus,minus),1)
    return torch.cat((g[:,:15],s,first,second,second-first,price),1)

def table(device):
    code=torch.arange(16,device=device)
    return ((code[:,None]>>torch.arange(4,device=device))%2).float()

def contrast(outcomes):
    return torch.stack((outcomes[...,1]-outcomes[...,0],outcomes[...,3]-outcomes[...,2]),-1)

def tensor_target(v,cells):
    # Soft ties, exactly .5 mean. Only final game score is used.
    return torch.where(cells[None,:,:]>0,v[:,None,:],1-v[:,None,:]).prod(2)

class Effect(nn.Module):
    def __init__(self,n,width):
        super().__init__()
        self.net=nn.Sequential(nn.Dropout(.10),nn.Linear(n,width),nn.LayerNorm(width),
                nn.SiLU(),nn.Dropout(.28),nn.Linear(width,16))
    def forward(self,x):return self.net(x)

def load_input(c,root,worlds):
    d=read(root/"protocol.json");s=read(root/"summary.json")
    keep_playing=d["version"]=="reversible-square-103"
    p=root/("reversible.npz" if keep_playing else "stopping.npz")
    if (d["version"] not in ("stopping-square-101","reversible-square-103") or d["split"]!="train" or
        d["mode"]!="collect" or d["budget"]!=4 or d["market"]!=sha(c.market) or
        d["encoder"]!=sha(Path(__file__).with_name("common_outcomes.py")) or
        s["version"]!=d["version"] or s["protocol"]!=sha(root/"protocol.json") or s["unknown"] or
        d["assignment"]!=sha(root/"assignment.json") or s["receipt"]!=sha(root/"arena/games.jsonl") or
        s["tape"]!=sha(root/"factorial.npz") or s["forks"]["file"]!=sha(p)):
        raise ValueError("unsealed stopping experiment")
    with np.load(p,allow_pickle=False) as z:
        h=z["h"].astype("i8");g,x,y=[torch.as_tensor(z[k],device="cuda")for k in ("g","x","y")]
        valid=z["matched"].astype(bool);scores=z["score"].astype("f")
    with np.load(root/"factorial.npz",allow_pickle=False) as f:
        if not np.array_equal(f["eligible"][h[:,0]],valid) or not np.array_equal(f["all_payoffs"][h[:,0]],scores):
            raise ValueError("outcome mismatch")
    ne,na=h[:,4],h[:,5]
    if (len(np.unique(h[:,0]))!=len(h) or s["matched"]!=int(valid.sum()) or ne.min()<1 or na.min()<2 or
            len(x)!=ne.sum() or len(y)!=na.sum() or np.any(h[:,2]<0) or np.any(h[:,2]>=na)
            or np.any(h[:,3]<0) or np.any(h[:,3]>=na) or np.any(h[:,2]==h[:,3])):
        raise ValueError("illegal stopping menu")
    ix=np.flatnonzero(valid);idx=ix[np.argsort(np.maximum(ne[ix],na[ix]))]
    order=[];arr=[]
    if len(idx)<92:raise ValueError("insufficient observable forks")
    def gather(size):
        k=torch.as_tensor(size,device="cuda");return k,k.cumsum(0)-k
    n,of=gather(ne);m,ay=gather(na)
    for start in range(0,len(idx),320):
        rows=idx[start:start+320];j=torch.as_tensor(rows,device="cuda")
        i=torch.arange(ne[rows].max(),device="cuda")
        a=torch.arange(na[rows].max(),device="cuda")
        ep=i[None,:]>=n[j,None];pad=a[None,:]>=m[j,None]
        u=x[(of[j,None]+i[None,:]).masked_fill(ep,0)].float()
        v=y[(ay[j,None]+a[None,:]).masked_fill(pad,0)].float()
        base,stop=torch.as_tensor(h[rows,2:4],device="cuda").T
        move=v[torch.arange(len(j),device="cuda"),stop]
        if keep_playing:
            if not torch.all((move[:,7]==0)&(move[:,17]==0)&(move[:,9]==0)&(move[:,0]>=0)):
                raise ValueError("unsafe discretionary move")
        elif not torch.all(move[:,7]>0):raise ValueError("not a stop")
        arr.append(encode(worlds,g[j].float(),u,v,ep,pad,base,stop))
        order.append(rows)
    rows=np.concatenate(order)
    key=dict(seed=d["seed"],bank=d["bank"],actor=d["actor"],finish=d["finish"],closing=d["closing"],
           version=d["version"],file=s["forks"]["file"],count=len(rows),starts=s["starts"],
           misaligned=s["misaligned"],driver=d["fork_driver"])
    return torch.cat(arr),torch.as_tensor(scores[rows],device="cuda"),h[rows,0],key

def fit_one(x,v,idx,c,seed):
    torch.manual_seed(seed)
    net=Effect(x.shape[1],c.width).cuda()
    optim=torch.optim.AdamW(net.parameters(),lr=.0022,weight_decay=.07)
    decay=torch.optim.lr_scheduler.CosineAnnealingLR(optim,c.steps,eta_min=.0001)
    cells=table(x.device);target=tensor_target(v,cells)
    effect=contrast(cells)
    # The network is paid for predicting all four outcomes, not for
    # recommending an intervention or for spending fewer resources.
    y=contrast(v)
    z=idx[torch.randint(len(idx),(c.steps,192),device=x.device)]
    for step in range(c.steps):
        i=z[step]
        pred=net(x[i])
        mean=pred.softmax(1)@effect
        entropy=-(target[i]*pred.log_softmax(1)).sum(1).mean()
        loss=entropy+1.2*(mean-y[i]).square().mean()
        optim.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),2.)
        optim.step();decay.step()
    snap=dict(optimizer=optim.state_dict(),decay=decay.state_dict(),seed=seed,
              rng=torch.cuda.get_rng_state(),steps=c.steps)
    return net.eval(),snap

@torch.no_grad()
def predict(models,x):
    profiles=torch.stack([m(x).softmax(1) for m in models],0)
    value=profiles@contrast(table(x.device))
    return value.mean(0)-.75*value.std(0,unbiased=False)

def profile(margin,score,cut):
    use=(score>cut)
    effect=margin[use]
    plus=int((effect>0).sum());bad=int((effect<0).sum())
    z=float(effect.sum());sigma=float(np.linalg.norm(effect))
    return dict(cut=float(cut),accepted=len(effect),benefit=plus,lost=bad,points=z,
                 noise=sigma,conservative=z-1.65*sigma,roots=len(margin))

def run(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    seed=torch.load(c.market,weights_only=True,map_location="cpu")
    if (seed["version"]!=ORIGIN or seed["driver"]!=sha(Path(__file__).with_name("common_outcomes.py"))
        or sha(c.market)!=read(c.market.parent/"summary.json")["sha"]):raise ValueError("encoder mismatch")
    frozen=CommonWorld(seed["width"],seed["modes"])
    frozen.load_state_dict(seed["state"]);frozen.cuda().eval()
    parts=[load_input(c,p,frozen)for p in c.source]
    origins=[r[3] for r in parts]
    if (len(set(k["seed"] for k in origins))!=len(origins) or
        any(len(set(k[key]for k in origins))!=1 for key in ("actor","finish","bank","closing"))):
        raise ValueError("duplicate training cell or different actor")
    if set(k["version"] for k in origins)!={"stopping-square-101","reversible-square-103"}:
        raise ValueError("both treatment types required")
    feat=torch.cat([p[0]for p in parts]);v=torch.cat([p[1]for p in parts])
    if not torch.isfinite(feat).all() or not torch.isfinite(v).all():raise ValueError("corrupt public input")
    rng=np.random.default_rng(c.seed)
    fold=np.concatenate([rng.permutation(len(p[2]))%7 for p in parts])
    role=torch.as_tensor(fold,device="cuda")
    teach=torch.where(role<5)[0]
    mu=feat[teach].mean(0);scale=feat[teach].std(0).clamp_min(.10)
    x=((feat-mu)/scale).clamp(-5,5)
    models=[];opts=[]
    save(c.job/"public.json",dict(phase="fit",roots=0,requested=len(teach),generation=c.generation,steps=0))
    for r in range(5):
        # The five heads leave disjoint subsets out of the training pool.
        idx=torch.where((role<5)&(role!=r))[0]
        model,state=fit_one(x,v,idx,c,c.seed+r*13+17)
        models.append(model);opts.append(state)
        print("STAGE",r,len(idx),len(teach),flush=True)
        save(c.job/"public.json",dict(phase="fit",roots=len(teach),requested=len(teach),
                   generation=c.generation,steps=(r+1)*c.steps))
    score=predict(models,x).cpu().numpy();margin=contrast(v).cpu().numpy()
    task=np.concatenate([np.full(len(p[2]),i)for i,p in enumerate(parts)])
    results={};decision=[]
    for axis,name in enumerate(("bare","supported")):
        tune=(fold==5);audit=(fold==6)
        stats=[profile(margin[tune,axis],score[tune,axis],c0)for c0 in (0,.015,.03,.06,.10,.16,.24,.32,.45)]
        chosen=max(stats,key=lambda r:(r['conservative'],r['points'],r['cut']))
        held=profile(margin[audit,axis],score[audit,axis],chosen['cut'])
        accept=all(q["accepted"]>=8 and q["benefit"]>=3 and q["conservative"]>0 for q in (chosen,held))
        strata={}
        for j,k in enumerate(origins):
            local=audit&(task==j)
            strata[k["version"]]=profile(margin[local,axis],score[local,axis],chosen["cut"])
        accept=accept and all(q["points"]>=0 for q in strata.values())
        results[name]=dict(training_candidate=accept,cal=chosen,diagnostic=held,by_task=strata,screen=stats)
        decision.append(bool(accept))
    path=c.out/"boundary.pt";roll=c.out/"restart.pt"
    torch.save(dict(version=VERSION,source=sha(__file__),origins=origins,
                  encoder=sha(c.market),input=x.shape[1],width=c.width,states=[m.state_dict() for m in models],
                  mu=mu,scale=scale,cuts=[results[n]["cal"]["cut"]for n in ("bare","supported")],
                  permitted=decision),path)
    torch.save(dict(version=VERSION,states=opts,model=sha(path),seed=c.seed,steps=c.steps,
                  rng=rng.bit_generator.state),roll)
    file=c.out/"out_of_fit.npz"
    keep=fold>=5
    key=np.concatenate([p[2] for p in parts])
    np.savez_compressed(file,task=task[keep],root=key[keep],fold=fold[keep],
                        net=score[keep],actual=margin[keep])
    save(c.out/"summary.json",dict(version=VERSION,trial=decision[0],allow_future=decision[1],
          split="training diagnostic only",sources=origins,training=len(teach),roots=len(x),
          steps=5*c.steps,report=results,sha=sha(path),restart=sha(roll),evidence=sha(file),
          driver=sha(__file__),generation=c.generation))
    save(c.job/"public.json",dict(phase="done",roots=len(teach),requested=len(teach),
                   generation=c.generation,steps=5*c.steps))
    print("OUTCOME",decision,[(r["diagnostic"]["accepted"],r["diagnostic"]["points"])for r in results.values()],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","market"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--source",type=Path,nargs="+",required=True)
    for k in ("seed","steps","width","generation"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
