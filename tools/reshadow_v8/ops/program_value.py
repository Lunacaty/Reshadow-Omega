"""Predict *whole* observable transaction programs, not independent moves.

One unit per opening, three paired continuation values per available product.
The continuation is determined at the actual acquisition, BEFORE observing
turn-end, draws, eligibility, enemy response or any other future event.
Identical programs count as ties.  The engine tracks the physical object.
"""
from pathlib import Path
from collections import Counter
import argparse, json, math
import numpy as np
import torch
from wave import save,sha
from terminal_uplift import action,embed

def sample(inputs,anchor,bank):
    rows=[];obs=[];pay=[];ages=[];group=[];seen=set();source=[];keys=[]
    for d in inputs:
        meta=json.loads((d/"protocol.json").read_text())
        m=json.loads((d/"summary.json").read_text())
        if (meta["split"]!="train" or not meta["same_source"] or meta["actor"]!=anchor
            or meta["rules"]!=bank):raise ValueError("ineligible contrasts")
        source.append(sha(d/"summary.json"))
        for token,s in sorted(m["cores"].items()):
            k=int(token);b=1+3*k;n=s["n"];p=d/token
            for name,key in (("decisions.npz","data"),("payoff.npz","result"),("index.bin","openings")):
                if sha(p/name)!=s[key]:raise ValueError("unsealed "+name)
            if s["checked"]!=n*b:raise ValueError("opening mismatch")
            plans=np.fromfile(p/"index.bin",dtype="<i4").reshape(n,4)
            with np.load(p/"decisions.npz",allow_pickle=False) as f:
                desc=f["offer"].reshape(n,b,-1).astype("f")
            with np.load(p/"payoff.npz",allow_pickle=False) as f:
                valid=f["valid"].all(1)
                score=f["score"].astype("f")*.5
            for i,(seed,num,seat,step) in enumerate(plans):
                key=(int(seed),int(num))
                if key in seen:raise ValueError("overlapping deal")
                seen.add(key)
                if not valid[i]:continue
                if not ((desc[i,0,:247]==desc[i,:,:247]).all() and
                        (desc[i,0,-196:]==desc[i,:,-196:]).all()):raise ValueError("distinct reference")
                offered=desc[i,1:,-392:-196].reshape(k,3,196)
                if not (offered[:,0:1]==offered).all():raise ValueError("initial action differs by continuation")
                for h in range(k):
                    q=desc[i,0].copy();q[-392:-196]=offered[h,0]
                    a=1+3*h
                    y=score[i,a:a+3]-score[i,0]
                    if np.array_equal(q[-392:-196],q[-196:]) and y[0]!=0:
                        raise ValueError("reference drift")
                    obs.append(q);pay.append(y);group.append(len(rows));ages.append(int(step))
                    keys.append(key)
                rows.append((len(obs)-k,k,d.name))
    return rows,torch.tensor(np.array(obs),device="cuda",dtype=torch.float64),np.array(pay),np.array(group),source,keys


def feature(v):
    after=action(v[:,-392:-196]);before=action(v[:,-196:])
    delta=after-before
    # Free continuation can change the result only by changing this action.
    # A timing commitment can matter even if the base acquisition is identical.
    return (delta/(delta.norm(dim=1,keepdim=True)+.4),
            after/(after.norm(dim=1,keepdim=True)+.4))

def similarity(x,y,style):
    if style=="product":return 1.
    weights={"situated":(.52,.25,.23),"visible":(.72,.28,0.)}[style]
    cov=.15
    for u,v,w in zip(x,y,weights):
        if w:
            dist=(u.square().sum(1,keepdim=True)+v.square().sum(1)[None]-2*u@v.T).clamp_min(0)
            cov=cov+w*torch.exp(-dist*.7)
    return cov

def learn(x,reward,group,style):
    r=torch.as_tensor(reward,device="cuda",dtype=torch.float64)
    y=torch.cat((r[:,:1],r[:,1:]-r[:,:1]),1)
    z,scale=embed(x)
    pair=feature(x);sim=similarity(z,z,style)
    groups,counts=np.unique(group,return_counts=True)
    blocks=[torch.tensor(np.stack([np.flatnonzero(group==k) for k in groups[counts==m]]),device="cuda")
              for m in sorted(set(counts.tolist()))]
    out=torch.zeros_like(y);beta=[]
    for f,ran,ridge in zip(pair,(slice(0,1),slice(1,3)),(3.5,3.5)):
        K=(f@f.T)*sim
        K.diagonal().add_(ridge)
        inv=torch.cholesky_inverse(torch.linalg.cholesky(K))
        dual=inv@y[:,ran]
        for ix in blocks:
            # Delete the entire physical deal: all actions, all timing arms.
            block=inv[ix[:,:,None],ix[:,None,:]]
            out[ix,ran]=y[ix,ran]-torch.linalg.solve(block,dual[ix])
        beta.append(dual.float())
    record=dict(style=style,roles=[v.float() for v in pair],contexts=[v.float() for v in z],
                scales=[tuple(v.float() for v in s) for s in scale],beta=beta)
    out[:,1:]+=out[:,:1].clone()
    return record,out.cpu().numpy()

def infer(x,head):
    z=embed(x,head);pair=feature(x);sim=similarity(z,head["contexts"],head["style"])
    pred=torch.cat([((v@w.T)*sim)@beta for v,w,beta in zip(pair,head["roles"],head["beta"])],1)
    pred[:,1:]+=pred[:,:1].clone()
    return pred

def report(rows,q,r,cut,only=None,mask=False):
    losses=[];modes=Counter();variance=[];future=[];pivot=[]
    for j,(start,k,src) in enumerate(rows):
        if only and only!=src:continue
        a=q[start:start+k].copy()
        if mask:a[:,1:]=-100
        y=r[start:start+k]
        loc=np.unravel_index(a.argmax(),a.shape)
        events=float(a[loc])>cut
        result=float(y[loc]) if events else 0.
        losses.append(result);modes["plain" if not events else ("free","first","retain")[loc[1]]]+=1
        variance.append(float(y.max())>0)
        if events and loc[1]>0:
            future.append(float(y[loc]-y[loc[0],0]))
        if np.ptp(y[:,0])>0:
            pivot.append(float(y[int(a[:,0].argmax()),0]-y[:,0].mean()))
    vals=np.array(losses)
    return dict(n=len(vals),cut=cut,adoption=dict(modes),improvable=int(sum(variance)),
       win=int((vals>0).sum()),loss=int((vals<0).sum()),net=float(vals.sum()),
       se=float(vals.std()*math.sqrt(len(vals))),timing_gain=float(sum(future)),
       products_decisive=len(pivot),product_gain=float(sum(pivot)))

def train(c):
    torch.set_num_threads(1)
    c.out.mkdir()
    a=sha(c.init)
    meta=json.loads((c.inputs[0]/"protocol.json").read_text())
    rows,x,pay,g,sources,keys=sample(c.inputs,a,meta["rules"])
    checks={};models={};preds={}
    specs=("product","visible","situated")
    for i,spec in enumerate(specs):
        model,q=learn(x,pay,g,spec)
        models[spec]=model;preds[spec]=q
        for tag in ("full","free_only"):
            name=spec+"/"+tag
            metrics=report(rows,q,pay,.025,mask=tag!="full")
            details={d.name:report(rows,q,pay,.025,d.name,mask=tag!="full") for d in c.inputs}
            checks[name]=dict(discovery=metrics,domains=details)
            print(name,metrics,flush=True)
        save(c.job/"public.json",dict(phase="train",roots=i+1,requested=len(specs),generation=81))
    # Only evaluate the predeclared contextual head. No thresholds or styles
    # tuned to the subsequent independent opening test.
    cfg=dict(actor=a,rules=meta["rules"],style="situated",threshold=.025,
         architecture="public-program-v1",split="train",sources=sources,
         code=sha(__file__),openings=len(rows),choices=len(pay),decision="whole program at acquisition")
    bundle=c.out/"plans.pt"
    torch.save(dict(cfg,models=models),bundle)
    receipt=c.out/"loo.npz"
    np.savez_compressed(receipt,keys=np.array(keys),group=g,pay=pay,**preds)
    save(c.out/"manifest.json",dict(cfg,models=checks,archive=sha(bundle),diagnostic=sha(receipt)))
    print("MODEL",len(rows),len(x),sha(bundle),flush=True)
    save(c.job/"public.json",dict(phase="done",roots=3,requested=3,generation=81))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inputs",nargs="+",type=Path,required=True)
    train(p.parse_args())

