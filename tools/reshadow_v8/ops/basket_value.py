"""Paired factorial treatment model on the joint-reservation grid.

The two main effects share the same estimator after swapping their public
object roles. A more strongly regularised interaction learns when a pair is
different from the sum of its members. Only completed, matched physical
quartets are fitted. Cells, branch IDs and opponent identities are excluded.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
import torch.nn.functional as F
from wave import sha,save


def views(x):
    public=x[:,:16];board=x[:,16:168]
    a=x[:,168:245];b=x[:,245:322]
    aa=x[:,322:327];bb=x[:,327:332];joint=x[:,332:342]
    memory=x[:,342:];role=torch.ones_like(x[:,:1])
    # Explicit role bit: the first member is the current reference action.
    context=[public,board,memory,joint]
    main=[torch.cat((u,u)) for u in context]
    main+=[torch.cat((a,b)),torch.cat((b,a)),torch.cat((aa,bb)),torch.cat((bb,aa)),torch.cat((role,-role))]
    special=context+[a+b,torch.abs(a-b),a*b,aa+bb,aa*bb]
    return main,special


def vector(blocks,stats=None):
    if stats is None:stats=[(v.mean(0),v.std(0).clamp_min(.07)) for v in blocks]
    parts=[]
    for (mean,scale),v in zip(stats,blocks):
        u=((v-mean)/scale).clamp(-4,4)
        parts.append(F.normalize(torch.cat((u,torch.ones_like(u[:,:1])),1),dim=1))
    return torch.cat(parts,1)/len(parts)**.5,stats


def kernel(a,b):
    k=(a@b.T).clamp(-1,1)
    return .4*k+.6*((k-1)*2.2).exp()


def fit_component(parts,y,ridge):
    x,stats=vector(parts)
    mat=kernel(x,x);mat.diagonal().add_(ridge)
    avg=y.mean()
    beta=torch.cholesky_solve((y-avg)[:,None],torch.linalg.cholesky(mat))
    return dict(x=x,stats=stats,average=avg,beta=beta)


def estimate(parts,head):
    x,_=vector(parts,head["stats"])
    return (kernel(x,head["x"])@head["beta"]).squeeze(1)+head["average"]


def fit(v,reward,ridge):
    z,a,b,both=reward.unbind(1)
    # Marginalised over whether the other member was held or released.
    main=torch.cat((.5*(a-z+both-b),.5*(b-z+both-a)))
    unique=both-a-b+z
    material,pair=views(v)
    return dict(main=fit_component(material,main,ridge),pair=fit_component(pair,unique,2*ridge))


def predict(v,model):
    main,pair=views(v)
    a,b=estimate(main,model["main"]).chunk(2)
    extra=estimate(pair,model["pair"])
    return torch.stack((torch.zeros_like(a),a-extra*.5,b-extra*.5,a+b),1),extra


def diagnostics(q,outcome):
    best=q.argmax(1)
    row=np.arange(len(q));gain=outcome[row,best]-outcome[:,0]
    change=q[row,best]
    report={}
    for th in (0,.025,.05,.1):
        x=change>th
        report[str(th)]=dict(n=int(x.sum()),selected=np.bincount(best[x],minlength=4).tolist(),
                   up=int((gain[x]>0).sum()),down=int((gain[x]<0).sum()),net=float(gain[x].sum()))
    return report


@torch.no_grad()
def train(c):
    torch.set_num_threads(1)
    c.out.mkdir()
    inputs=[];samples=[];seeds=set()
    for root in c.sources:
        cfg=json.loads((root/"protocol.json").read_text())
        design=json.loads((root/"arena/design.json").read_text())
        s=json.loads((root/"summary.json").read_text())
        if (cfg["split"]!="train" or not design["basket"] or design["mode"]!="frontier" or cfg["branches"]!=4 or
            cfg["seed"] in seeds or s["pairs"]!=sha(root/"pairs.npz") or s["payoff"]!=sha(root/"payoff.npz")):
            raise ValueError("matched, unreplayed training cells only")
        seeds.add(cfg["seed"])
        keys=("reference","prior","finish","bank","budget","engine","script")
        if samples and any(cfg[k]!=samples[0][k] for k in keys):raise ValueError("mixed controls")
        with np.load(root/"payoff.npz",allow_pickle=False) as d:
            idx=np.flatnonzero(d["valid"]);ref=d["ref"][idx];y=d["reward"][idx].astype("f")*.5
        with np.load(root/"pairs.npz",allow_pickle=False) as d:
            x=d["state"][ref].astype("f");h=d["candidates"][ref]
        if not np.array_equal(h[:,0],idx*4) or h[:,5].any() or not np.isfinite(x).all():raise ValueError("not pre-action")
        inputs.append((x,y,idx));samples.append(dict(cfg,source=root.name,seal=sha(root/"summary.json"),n=len(y)))
    x,y,idx=[np.concatenate(group) for group in zip(*inputs)]
    if len(y)<200:raise ValueError("insufficient exposure")
    device=lambda w:torch.tensor(w,dtype=torch.float,device="cuda")
    v=device(x);reward=device(y)
    fold=np.random.default_rng(c.seed).permutation(272)[idx%272]%8
    q=torch.zeros_like(reward);synergy=torch.zeros(len(q),device="cuda")
    for i in range(8):
        test=torch.as_tensor(fold==i,device="cuda")
        state=fit(v[~test],reward[~test],c.ridge)
        q[test],synergy[test]=predict(v[test],state)
        save(c.job/"public.json",dict(generation=81,phase="train",roots=i+1,requested=9,steps=len(x)))
        del state
    q=q.cpu().numpy();synergy=synergy.cpu().numpy()
    model=fit(v,reward,c.ridge)
    inter=y[:,3]-y[:,1]-y[:,2]+y[:,0]
    report=dict(rows=len(x),nonadditive=int((inter!=0).sum()),sign_accurate=int((synergy*inter>0).sum()),
             zero_mse=float(np.mean((y[:,1:]-y[:,:1])**2)),mse=float(np.mean((y[:,1:]-y[:,:1]-q[:,1:])**2)),
             menus=diagnostics(q,y))
    print("EFFECT",report,flush=True)
    np.savez_compressed(c.out/"oof.npz",cellfold=fold,opening=idx,score=y,predicted=q,interaction=synergy)
    meta=dict(architecture="actor-joint-effect-v1",sources=samples,seed=c.seed,ridge=c.ridge,
         script=sha(__file__),report=report,held=sha(c.out/"oof.npz"),reference=samples[0]["reference"],
         prior=samples[0]["prior"],finish=samples[0]["finish"],bank=samples[0]["bank"])
    torch.save(dict(meta,weights=model),c.out/"basket.pt")
    save(c.out/"manifest.json",dict(meta,model=sha(c.out/"basket.pt")))
    print("SEALED",sha(c.out/"basket.pt"),flush=True)
    save(c.job/"public.json",dict(generation=81,phase="done",roots=9,requested=9,steps=len(x)))


class Selector:
    def __init__(self,c,bank):
        m=torch.load(c.model,map_location="cuda",weights_only=True)
        if (m["architecture"]!="actor-joint-effect-v1" or m["reference"]!=sha(c.init) or
           m["prior"]!=sha(c.pairs) or m["finish"]!=sha(c.finish) or m["bank"]!=bank.rules_hash):
            raise ValueError("lineage")
        self.weights=m["weights"];self.minimum=c.minimum

    def scores(self,x):
        return predict(x.half().float(),self.weights)[0]

    def __call__(self,x):
        score=self.scores(x)
        val,action=score.max(1)
        return torch.where(val>self.minimum,action,0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--ridge",type=float,default=4.)
    train(p.parse_args())

