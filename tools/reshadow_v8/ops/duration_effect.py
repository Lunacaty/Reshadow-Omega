"""Terminal contrast for reserving one selectable item for 1..3 turns.

This estimator sees the exact *matched* 4-outcome vectors from the training
grid. A shared hidden state or learning against a different shuffled game
would invalidate them. At inference, only the actor's public context reaches
the regressor. No clock, estimated product identity or certificate is a reward.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch.nn.functional import normalize
from branch_comparator import Compare
from wave import sha,save


def read(path):
    spec=json.loads((path/"protocol.json").read_text())
    s=json.loads((path/"summary.json").read_text())
    engine=json.loads((path/"arena/design.json").read_text())
    if spec["split"]!="train" or spec["branches"]!=4 or engine["mode"]!="frontier" or not engine["reserve"]:
        raise ValueError("live randomized training grid only")
    if s["pins"]!=sha(path/"pins.npz") or s["returns"]!=sha(path/"terminals.npz"):
        raise ValueError("sealed observations required")
    with np.load(path/"terminals.npz",allow_pickle=False) as z:
        idx=np.flatnonzero(z["valid"])
        ref=z["ref"][idx]; payoff=z["utility"][idx]
    with np.load(path/"pins.npz",allow_pickle=False) as z:
        actions=z["candidates"][ref];x=z["state"][ref].astype("f")
    if not np.array_equal(actions[:,0],idx*4) or actions[:,4].any() or not np.isfinite(x).all():
        raise ValueError("pre-action control features only")
    if len(idx)<300:raise ValueError("insufficient usable cohorts")
    return x,(payoff[:,1:]-payoff[:,:1])*.5,idx,spec,s


def comparator(d):
    net=Compare(d["width"]).cuda()
    net.load_state_dict(d["state"])
    return net.eval()


def representation(net,v):
    # Shape-preserving feature blocks. All positions correspond to actor-
    # visible operators, board statistics, score/logit context or a frozen
    # embedding. There is no card vocabulary, foe identity or shuffle ID.
    info,z,y=net.features(v[:,:636])
    return [v[:,:16],v[:,16:212],v[:,212:408],v[:,408:636],v[:,636:643],v[:,643:],
            info,z[:,1]-z[:,0],torch.cat((y,y[:,1:]-y[:,:1]),1)]


def transform(blocks,stats=None):
    if stats is None:
        stats=[(b.mean(0),b.std(0,unbiased=False).clamp(min=.08)) for b in blocks]
    encoded=[]
    for b,(mean,std) in zip(blocks,stats):
        t=((b-mean)/std).clamp(-4.,4.)
        encoded.append(normalize(torch.cat((t,torch.ones_like(t[:,:1])),1),dim=1))
    # Keep some resolution in the absolute magnitude of the treatment gap.
    return torch.cat(encoded,1)/len(encoded)**.5,stats


def similarity(a,b):
    cosine=(a@b.T).clamp(-1,1)
    return .52*cosine+.48*torch.exp((cosine-1)*2.8)


def fit(blocks,y,lam):
    x,stats=transform(blocks)
    k=similarity(x,x)
    k.diagonal().add_(lam)
    mean=y.mean(0)
    alpha=torch.cholesky_solve(y-mean,torch.linalg.cholesky(k))
    return dict(landmarks=x,stats=stats,alpha=alpha,mean=mean)


def score(blocks,state):
    x,_=transform(blocks,state["stats"])
    pred=similarity(x,state["landmarks"])@state["alpha"]+state["mean"]
    # Shrink adjacent durations toward their shared option value. The
    # learner may still prefer zero duration (the actual reference play).
    return (pred*.65+pred.mean(1,True)*.35).clamp(-1,1)


def test(y,p):
    best=p.argmax(1);r=np.arange(len(y))
    top=p[r,best];rel=y[r,best];nonzero=y!=0
    result=dict(controls=int(len(y)),swing=int(nonzero.any(1).sum()),changed_observations=int(nonzero.sum()),
        sign_correct=int((p*y>0).sum()),mean_control_delta=y.mean(0).tolist(),
        zero_mse=float((y*y).mean()),mse=float(((p-y)**2).mean()),predicted=p.mean(0).tolist(),menus={})
    for cutoff in (-.05,0.,.025,.05,.1):
        accept=top>cutoff
        result["menus"][str(cutoff)]=dict(selected=int(accept.sum()),positive=int((accept&(rel>0)).sum()),
            negative=int((accept&(rel<0)).sum()),net=float(rel[accept].sum()),
            duration=np.bincount(best[accept],minlength=3).tolist())
    return result


@torch.no_grad()
def train(c):
    torch.set_num_threads(1);c.out.mkdir()
    prior=torch.load(c.compare,map_location="cuda",weights_only=True)
    if prior["architecture"]!="actor-comparator-v1":raise ValueError("unknown comparator")
    net=comparator(prior)
    seeds={s["seed"] for s in prior["sources"]}
    data=[];receipts=[]
    for root in c.sources:
        x,y,ids,a,s=read(root)
        if a["teacher"]!=prior["reference"] or prior["rules"]!=a["bank"] or a["seed"] in seeds:
            raise ValueError("mixed actor, rule, repeated opening or comparator overlap")
        if data and (receipts[0]["budget"]!=a["budget"] or receipts[0]["engine"]!=a["engine"]):
            raise ValueError("inconsistent search exposure")
        seeds.add(a["seed"])
        data.append((x,y,ids))
        receipts.append(dict(seed=a["seed"],budget=a["budget"],engine=a["engine"],cohort=root.name,
                              archive=sha(root/"summary.json"),pins=s["pins"],returns=s["returns"]))
    x,y,ids=(np.concatenate(g) for g in zip(*data))
    x=torch.as_tensor(x,dtype=torch.float,device="cuda");y=torch.as_tensor(y,dtype=torch.float,device="cuda")
    blocks=representation(net,x)
    # Every copy of a training matchup+physical side-order cell stays
    # together. The fixed regularizer and admission level are not tuned
    # after looking at these out-of-cell predictions.
    fold=np.random.default_rng(c.seed).permutation(272)[ids%272]%8
    forecast=torch.zeros_like(y)
    for k in range(8):
        hold=torch.tensor(fold==k,device="cuda")
        state=fit([u[~hold] for u in blocks],y[~hold],c.ridge)
        forecast[hold]=score([u[hold] for u in blocks],state)
        save(c.job/"public.json",dict(generation=81,phase="train",roots=k+1,requested=9,steps=len(y)))
    report=test(y.cpu().numpy(),forecast.cpu().numpy())
    print("GROUPS",report,flush=True)
    allfit=fit(blocks,y,c.ridge)
    np.savez_compressed(c.out/"out_of_cell.npz",fold=fold,root=ids,payoff=y.cpu().numpy(),forecast=forecast.cpu().numpy())
    desc=dict(architecture="duration-contrast-v1",seed=c.seed,ridge=c.ridge,actor=prior["reference"],rules=prior["rules"],
              compare=sha(c.compare),width=prior["width"],sources=receipts,script=sha(__file__),
              scope="observed terminal score difference relative to the raw immediate action; not a goal bonus",
              oof=sha(c.out/"out_of_cell.npz"),crossfit=report)
    torch.save(dict(desc,regressor=allfit,state=net.state_dict()),c.out/"duration.pt")
    save(c.out/"manifest.json",dict(desc,model=sha(c.out/"duration.pt")))
    save(c.job/"public.json",dict(generation=81,phase="done",roots=9,requested=9,steps=len(y)))
    print("SEALED",sha(c.out/"duration.pt"),flush=True)


class Duration:
    def __init__(self,c,bank):
        d=torch.load(c.model,map_location="cuda",weights_only=True)
        if d["architecture"]!="duration-contrast-v1" or d["actor"]!=sha(c.init) or d["rules"]!=bank.rules_hash:
            raise ValueError("duration lineage")
        self.net=comparator(d)
        self.state=d["regressor"]
        self.min_value=c.min_value

    @torch.no_grad()
    def __call__(self,v):
        q=score(representation(self.net,v.half().float()),self.state)
        val,which=q.max(1)
        return torch.where(val>self.min_value,which+1,0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","compare"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--ridge",type=float,default=5.)
    train(p.parse_args())

