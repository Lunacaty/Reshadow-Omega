"""Fit a public admission rule from whole three-turn interventions.

Each offered state contributes two realized scores with their own common
control. A budgeted policy can reject both directions. Bootstrap weights
stay tied across siblings. All learning and calibration are on training
origins only; any independent league has its own untouched deal namespace.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha

def read(root):
    get=lambda k:json.loads((root/k).read_text())
    p,s,assigned=get("protocol.json"),get("summary.json"),get("programs.json")
    n=p["roots"]
    if (p["split"]!="train" or p["schema"]!="lagged-interventions-1" or p["branches"]!=6 or
        p["lines"] or s["complete"]!=n or s["unknown"] or s["mismatched"] or
        p["programs"]!=sha(root/"programs.json") or s["trace"]!=sha(root/"proposals.npz") or
        s["terminal"]!=sha(root/"terminal.npy") or s["receipt"]!=sha(root/"arena/games.jsonl")):
        raise ValueError("sealed teacher proposals required")
    with np.load(root/"proposals.npz",allow_pickle=False) as f:
        offers=f["offers"]
        rows=np.full(6*n,-1,int)
        if len(np.unique(offers[:,0]))!=len(offers):raise ValueError("not one offer")
        rows[offers[:,0]]=np.arange(len(offers))
        rows=rows.reshape(-1,6)
        good=(rows>=0).all(1);missing=(rows<0).all(1)
        ix=rows[good]
        if np.any(~(good|missing)) or not np.all(offers[ix,1:4]==offers[ix,:][...,:1,1:4]):
            raise ValueError("different initial pressure")
        # No assignment affects play before the observed offer.
        vectors=[]
        for k in ("state","positive","negative"):
            observed=f[k]
            first=observed[ix[:,0]]
            for j in range(1,6):
                if not np.allclose(observed[ix[:,j]],first,atol=.003,rtol=2.e-4):
                    raise ValueError("first menus differ")
            vectors.append(first)
        sign=offers[ix[:,3],4]
        if not (np.all(sign==-offers[ix[:,4],4]) and
                np.all(sign==np.asarray(assigned["schedule"])[good,2])):raise ValueError("assignment")
    scores=np.load(root/"terminal.npy",allow_pickle=False)
    if scores.shape!=(n,6) or not np.isin(scores,[0.,.5,1.]).all():raise ValueError("terminal outcomes")
    if np.any(scores[missing]!=scores[missing,:1]):raise ValueError("declined drift")
    reference=scores[good]
    j=np.arange(len(ix))
    outcome=np.stack([reference[j,np.where(sign==v,3,4)]-reference[:,0] for v in (1,-1)],axis=1)
    return p,n,np.flatnonzero(good),vectors,outcome

def basis(x,train):
    shift=x[train].mean(0)
    spread=x[train].std(0).clamp_min(.05)
    fitted=((x[train]-shift)/spread).clamp(-4.,4.)
    cov=fitted.T@fitted/len(fitted)
    vals,vecs=torch.linalg.eigh(cov)
    proj=vecs[:,-15:]/(vals[-15:]+.35).sqrt()
    return dict(offset=shift,scale=spread,proj=proj)

def design(state,pos,neg,v):
    scene=((state[:,:207]-v["offset"])/v["scale"]).clamp(-4.,4.)
    compressed=(scene@v["proj"]).clamp(-3.,3.)
    rank=state.shape[1]-207-2-166
    mode=state[:,207:207+rank]
    if rank<1:raise ValueError("empty mode")
    profiled=(mode[:,:,None]*compressed[:,None,:]).flatten(1)
    which=state[:,207+rank:209+rank]
    shared=torch.cat((scene*.4,mode*4.,profiled,which,state[:,-166:]),1)
    def signed(a,b,d):
        return torch.cat((shared,mode*(5*d),profiled*(1.4*d),a,a-b,
                a[:,-5:]*3,(compressed[:,:,None]*a[:,None,-5:]).flatten(1)),1)
    return torch.stack((signed(pos,neg,1.),signed(neg,pos,-1.)),1)
def scale(data,v):
    x=((data-v["center"])/v["width"]).clamp(-5.,5.)
    return torch.cat((x,torch.ones_like(x[:,:,:1])*4.),2)
def recommend(x,model,risk):
    votes=x@model["weights"].T
    q=votes.mean(-1)-risk*votes.std(-1,unbiased=False)
    index=q.argmax(1)
    return torch.where(q.amax(1)>0,1-2*index,torch.zeros_like(index))

def run(c):
    torch.set_num_threads(1)
    c.out.mkdir()
    p,n,origin,vectors,outcome=read(c.source)
    save(c.out/"protocol.json",dict(schema="motif-admission-1",seed=c.seed,source=sha(c.source/"summary.json"),
         branch=p["code"],blocks=c.members,scope="calibration on unused training deals only"))
    seed=np.random.default_rng(c.seed)
    partial=seed.permutation(n)%5==0
    training=~partial[origin]
    fit=torch.as_tensor(training,device="cuda")
    obs=[torch.as_tensor(x,device="cuda",dtype=torch.float64) for x in vectors]
    y=torch.as_tensor(outcome,device="cuda",dtype=torch.float64)
    if len(obs[0])<500:raise ValueError("too few factual offers")
    v=basis(obs[0][:,:207],fit)
    a=design(*obs,v)
    spread=a[fit].reshape(-1,a.shape[2])
    v["center"]=spread.mean(0);v["width"]=spread.std(0).clamp_min(.15)
    emb=scale(a,v)
    x=emb[fit].flatten(0,1);values=y[fit].flatten()
    weights=[]
    for j in range(c.members):
        freq=seed.poisson(1.,size=n)[origin[training]].repeat(2)
        w=torch.as_tensor(freq,device=x.device,dtype=x.dtype)
        cov=x.T@(w[:,None]*x)
        decay=(.8,2.2,6.,14.)[j%4]
        cov.diagonal().add_(decay*w.sum())
        rhs=x.T@(values*w)
        weights.append(torch.linalg.solve(cov,rhs))
        if (j+1)%4==0:
            save(c.job/"public.json",dict(phase="train",generation=6,roots=j+1,steps=j+1,requested=c.members))
    v["weights"]=torch.stack(weights)
    v={k:z.float() for k,z in v.items()}
    held=np.flatnonzero(~training)
    vnew=scale(design(*[u[~fit].float() for u in obs],v),v)
    rows=[]
    for risk in (0.,.4,.8,1.2):
        request=recommend(vnew,v,risk).cpu().numpy()
        mask=request!=0
        uplift=outcome[held,np.where(request>0,0,1)]*mask
        rows.append(dict(risk=risk,selected=int(mask.sum()),won=int((uplift>0).sum()),
              lost=int((uplift<0).sum()),net=float(uplift.sum()),score_pp=100.*float(uplift.sum())/int(partial.sum())))
    w=c.out/"admit.pt"
    torch.save(dict(kind="lagged-signed-admission-1",source=sha(__file__),seed=c.seed,risk=.4,
         dependencies={k:p[k] for k in ("actor","motif","code")},model=v),w)
    report=dict(all_starts=n,origins=len(origin),development=int(training.sum()),calibration=int(partial.sum()),
        natural_offers=len(held),paired=outcome[held].sum(0).tolist(),admission=rows,sha=sha(w))
    save(c.out/"summary.json",report)
    save(c.job/"public.json",dict(phase="done",generation=6,roots=c.members,steps=c.members,requested=c.members))
    print("ADMIT",report,flush=True)

class Admission:
    def __init__(self,c):
        z=torch.load(c.admit,map_location="cuda",weights_only=True)
        if (z["kind"]!="lagged-signed-admission-1" or z["source"]!=sha(__file__) or
            z["dependencies"]!={"actor":sha(c.direct),"motif":sha(c.motif),
                               "code":sha(Path(__file__).with_name("route_probe.py"))}):
            raise ValueError("mismatched route rollout")
        self.v=z["model"];self.risk=z["risk"]
    def __call__(self,state,positive,negative):
        x=scale(design(state,positive,negative,self.v),self.v)
        return recommend(x,self.v,self.risk)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("out","job","source"):p.add_argument("--"+name,type=Path,required=True)
    for name in ("seed","members"):p.add_argument("--"+name,type=int,required=True)
    run(p.parse_args())
