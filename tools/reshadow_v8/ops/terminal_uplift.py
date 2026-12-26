"""Context-conditioned marginal *terminal* lift for public transformations.

Given a common-prefix pair, learn f(s,a)-f(s,b), never the absolute outcome
of an advantaged state. The finite kernel has a role-only term and a local
interaction with available resources and the visible opposing board. Closed
form group-deletion gives one out-of-opening estimate without repeated games.
"""
from pathlib import Path
import argparse,itertools,json
import numpy as np
import torch
from wave import save,sha


def action(y):
    # The numeric slot address and hash of a material set are NOT semantics.
    # Use mechanics of the resulting product, spent materials and cost.
    role=y[:,172:196]
    material=y[:,120:172]
    op=torch.cat((y[:,:10],y[:,15:16],.45*y[:,36:68],
              .5*material[:,6:17],.35*material[:,20:],role),1)
    return op


def context(u):
    board=u[:,19:247].view(-1,3,76)
    counts=u[:,16:19]
    scale=counts.clamp_min(1)[:,:,None]
    pooled=board/scale
    risk=torch.cat((u[:,:9],counts/5,board[:,1:,6:16].flatten(1)/2),1)
    stock=torch.cat((u[:,9:15],pooled[:,:,52:].flatten(1),pooled[:,0,20:52]),1)
    # The public actor embedding and hand aggregate are shared by all
    # options at this exact instant; their interaction is learned from play.
    learned=torch.nn.functional.normalize(u[:,247:-392],dim=1)
    return (risk,stock,learned)


def component(y):
    return action(y[:,-392:-196])-action(y[:,-196:])


def normal(x,raw=None):
    if raw is None:
        center=x.mean(0)
        scale=x.std(0,unbiased=False).clamp_min(.18)
        mass=((x-center)/scale).square().sum(1).mean().clamp_min(1)
    else:center,scale,mass=raw
    return ((x-center)/scale)/mass.sqrt(),(center,scale,mass)


def embed(x,spec=None):
    ctx=context(x)
    z=[];stats=[]
    for i,v in enumerate(ctx):
        u,s=normal(v,None if spec is None else spec["scales"][i])
        z.append(u);stats.append(s)
    if spec is None:return z,stats
    return z


def kernel(a,b,x,y):
    role=(a@b.T)
    mix=.22
    for j,weight in enumerate((.52,.26,.22)):
        r=x[j];s=y[j]
        dist=(r.square().sum(1)[:,None]+s.square().sum(1)[None]-2*r@s.T).clamp_min(0)
        mix=mix+weight*torch.exp(-dist*.82)
    return role*mix


def calibrated_difference(action_delta):
    return action_delta/(.45+action_delta.norm(dim=1,keepdim=True))


def evaluate(data,f):
    if not len(data):return torch.empty(0,device=data.device)
    z=embed(data,f)
    diff=calibrated_difference(component(data))
    return kernel(diff,f["role"],z,f["contexts"])@f["dual"]


def fit(data,target,root,ridge):
    obs=torch.as_tensor(np.asarray(data,dtype="f"),device="cuda",dtype=torch.float64)
    y=torch.as_tensor(target,device="cuda",dtype=torch.float64)
    z,stats=embed(obs)
    d=calibrated_difference(component(obs))
    k=kernel(d,d,z,z)
    k.diagonal().add_(ridge)
    inv=torch.cholesky_inverse(torch.linalg.cholesky(k))
    dual=inv@y
    # Delete *all* contrasts from each opening in one block. This is a
    # diagnostic on training only, not evidence from independent games.
    order=np.asarray(root)
    groups=np.unique(order,return_counts=True)
    cross=torch.zeros_like(y)
    for size in set(groups[1].tolist()):
        ids=np.stack([np.flatnonzero(order==gid) for gid in groups[0][groups[1]==size]])
        ix=torch.as_tensor(ids,device=y.device)
        block=inv[ix[:,:,None],ix[:,None,:]]
        correction=torch.linalg.solve(block,dual[ix].unsqueeze(2)).squeeze(2)
        cross[ix]=y[ix]-correction
    record=dict(role=d.float(),contexts=[t.float() for t in z],scales=[tuple(t.float() for t in v) for v in stats],
                dual=dual.float(),ridge=ridge)
    u=cross.cpu().numpy();v=np.asarray(target)
    legal=np.abs(v)>0
    stats=dict(rows=len(v),roots=len(set(root)),decisive=int(legal.sum()),
        coded_success=int(((np.sign(u)==np.sign(v))&legal).sum()),
        mse=float(((u-v)**2).mean()),zero_mse=float(np.square(v).mean()))
    return record,u,stats


def train(c):
    torch.set_num_threads(1)
    c.out.mkdir()
    meta=json.loads((c.input/"protocol.json").read_text())
    if meta["split"]!="train":raise ValueError("no evaluation source")
    manifest=json.loads((c.input/"summary.json").read_text())
    catalog={f:[] for f in ("acquire","accelerate","defer")}
    offset=0
    for token,session in manifest["cores"].items():
        k=int(token);n=session["n"];b=1+3*k
        p=c.input/token
        if (session["games"]!=session["checked"] or sha(p/"decisions.npz")!=session["data"]
            or sha(p/"payoff.npz")!=session["result"]):raise ValueError("unverified intervention")
        with np.load(p/"decisions.npz",allow_pickle=False) as f:
            offer=f["offer"].reshape(n,b,-1).astype("f")
            later=f["later"].reshape(n,b,-1).astype("f")
            flag=f["changed"].reshape(n,b)
        with np.load(p/"payoff.npz",allow_pickle=False) as f:
            valid=f["valid"];score=f["score"].astype("f")
        for i in range(n):
            root=offset+i
            # Free continuation only. A treatment with a later second
            # intervention cannot teach an isolated acquisition payoff.
            used=set();arms=[]
            for arm in [0]+[1+3*j for j in range(k)]:
                if not valid[i,arm]:continue
                a=offer[i,arm,-392:-196]
                identity=a.tobytes()
                if identity in used:continue
                used.add(identity);arms.append(arm)
            for x,y in itertools.combinations(arms,2):
                # Require EXACT engine features and raw policy action.
                # Neural summaries can round differently in batches with
                # different padding; use the one control embedding for ALL
                # arms, never the treatment-specific numerical residual.
                if (not np.array_equal(offer[i,x,:247],offer[i,y,:247]) or
                    not np.array_equal(offer[i,x,-196:],offer[i,y,-196:])):
                    raise ValueError("unequal physical state or reference")
                record=offer[i,0].copy()
                record[-392:-196]=offer[i,y,-392:-196]
                record[-196:]=offer[i,x,-392:-196]
                reward=float((score[i,y]-score[i,x])*.5)
                catalog["acquire"].append((record,reward,root,x,y))
            for j in range(k):
                ix=1+3*j
                for name,h in (("accelerate",ix+1),("defer",ix+2)):
                    if flag[i,h] and valid[i,h] and valid[i,ix]:
                        reward=float((score[i,h]-score[i,ix])*.5)
                        catalog[name].append((later[i,h].copy(),reward,root,ix,h))
        offset+=n
    models={};reports={}
    for name,samples in catalog.items():
        if len(samples)<10:
            reports[name]={"insufficient":len(samples)};continue
        data,reward,root,base,target=map(list,zip(*samples))
        model,cross,report=fit(data,reward,root,c.ridge)
        envelope={}
        # Group by the actual reference at a single public decision.
        # If the same opening contains three forms, only one may replace
        # its initial choice when reporting the predicted lift.
        rows={}
        for j,k in enumerate(root):
            if name=="acquire" and base[j]!=0:continue
            key=(k,base[j])
            if key not in rows or cross[j]>cross[rows[key]]:rows[key]=j
        for margin in (0.,.025,.06,.12):
            accepted=[j for j in rows.values() if cross[j]>margin]
            d=np.asarray([reward[i] for i in accepted])
            envelope[str(margin)]=dict(accepted=len(d),gain=int((d>0).sum()),loss=int((d<0).sum()),
                                       tie=int((d==0).sum()))
        report["out_of_opening"]=envelope
        reports[name]=report;models[name]=model
        print("PAIRED",name,report,flush=True)
        save(c.job/"public.json",dict(phase="train",generation=10,roots=len(reports),requested=3))
    if not models:raise ValueError("no informative contrasts")
    model_file=c.out/"uplift.pt"
    info=dict(architecture="public-difference-kernel-v1",origin=sha(c.input/"summary.json"),
              actor=meta["actor"],rules=meta["rules"],source=sha(__file__),report=reports,
              same_source=meta.get("same_source",False))
    torch.save(dict(info,models=models),model_file)
    save(c.out/"manifest.json",dict(info,model=sha(model_file)))
    print("SEALED",sha(model_file),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=10,roots=len(reports),requested=3))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","input"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--ridge",type=float,default=1.8)
    train(p.parse_args())

