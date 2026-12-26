"""Causal initial-deal value, learned from randomized replacement panels.

A choice is represented as two public MULTISETS, not an integer mask.
Shared mechanics come from the anonymous full-game utilization encoder.
The target is centered inside one physical initial deal, so a lucky deal
cannot reward every choice. Whole-deal deletion is a training diagnostic.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import sha,save,V8RuleBank
from inventory_value import load_life

def visible(hand,move):
    # Reconstruct the membership of each engine-approved menu projection
    # by comparing its public material mean with the observed hand. No
    # assumptions about the enumeration order or an unobserved replacement.
    hand_mask=(hand[:,:,0]>0)&(hand[:,:,1]>0)
    if not (hand_mask.sum(1)==4).all():raise ValueError("not the current initial-hand contract")
    live=hand[hand_mask].reshape(len(hand),4,-1)
    powers=2**torch.arange(4,device=hand.device)
    masks=((torch.arange(16,device=hand.device)[:,None]&powers)>0).float()
    size=masks.sum(1)
    projection=(masks/size.clamp_min(1)[:,None])@live[:,:,:52]
    distance=(projection-move[:,None,120:172]).abs().amax(2)+(size[None]-move[:,9:10]*8).abs()
    err,idx=distance.min(1)
    if err.max()>.003:raise ValueError("material mean disagreement: "+str(float(err.max())))
    matches=distance<.003
    if (matches.sum(1)>1).any():
        # If different physical cards have identical public mechanics,
        # reject any ambiguity that changes the set encoder's semantics.
        for row in torch.where(matches.sum(1)>1)[0].tolist():
            obs=live[row][:,torch.arange(live.shape[2],device=live.device)!=17]
            subs=[sorted(map(tuple,obs[m.bool()].tolist())) for m in masks[matches[row]]]
            if any(s!=subs[0] for s in subs[1:]):raise ValueError("indistinguishable menus with different contents")
    return live,masks[idx]

def project(hand,move,g,net):
    obj,remove=visible(hand,move)
    kept=1-remove
    # Position and material hashes excluded. Both the raw mechanics and
    # the independently learned use representation are public card features.
    fields=torch.cat((obj[:,:,6:17],obj[:,:,18:]),2)
    history=net.reagent(obj[:,:,20:52])
    n=remove.sum(1)
    category=torch.nn.functional.one_hot(n.long(),5).float()
    simple=torch.cat((category,n[:,None]*g[:,15:16],n[:,None]*g[:,6:8]),1)
    def sums(a,m):return (a*m[:,:,None]).sum(1)
    def feat(a):
        left=sums(a,kept);gone=sums(a,remove)
        pair=(left.square()-sums(a.square(),kept))/2
        # In a centered contrast, the total hand is constant; right-left
        # and left alone are redundant. Keep a directional and an interaction.
        return left,pair,left*gone
    return (simple,*feat(fields),*feat(history))

def transform(blocks,recipe=None):
    X=[];spec=[]
    for i,x in enumerate(blocks):
        if recipe is None:
            mean=x.mean(0);std=x.std(0,unbiased=False).clamp_min(.07)
            norm=((x-mean)/std).square().sum(1).mean().sqrt().clamp_min(1.)
        else:mean,std,norm=recipe[i]
        X.append((x-mean)/std/norm)
        spec.append((mean,std,norm))
    return X,spec

def fit(x,y,ridge):
    n,b,k=x.shape
    X=(x-x.mean(1,keepdim=True)).reshape(n*b,k).double()
    response=(y-y.mean(1,keepdim=True)).reshape(n*b,1).double()
    cov=X.T@X;cov.diagonal().add_(ridge)
    inv=torch.cholesky_inverse(torch.linalg.cholesky(cov))
    beta=inv@(X.T@response)
    proj=(X@inv).reshape(n,b,k)@X.reshape(n,b,k).transpose(1,2)
    residual=(response-X@beta).reshape(n,b,1)
    adj=torch.linalg.solve(torch.eye(b,device=x.device)[None]-proj,residual)
    loo=response.reshape(n,b,1)-adj
    return beta[:,0].float(),loo[:,:,0].float()

def metrics(pred,truth):
    gap=pred-pred[:,:1]
    row=torch.arange(len(pred),device=pred.device)
    top=gap.argmax(1);delta=truth[row,top]-truth[:,0]
    best=gap[row,top];result={}
    for cutoff in (0.,.025,.05,.1,.2):
        take=best>cutoff
        y=delta*take
        result[str(cutoff)]=dict(changes=int(take.sum()),positive=int((y>0).sum()),negative=int((y<0).sum()),
            net=float(y.sum()),se=float(y.std()*np.sqrt(len(y))))
    return result

def load(path,life,bank,anchor):
    f=torch.load(path,map_location="cuda",weights_only=True)
    if (f["kind"]!="visible-opening-panel-v1" or f["rules"]!=bank.rules_hash or
        f["actor"]!=anchor or f["code"]!=sha(__file__) or f["life"]!=sha(life)):raise ValueError("wrong panel")
    return f

def predict(spec,lifetime,hand,move,g):
    raw=project(hand,move,g,lifetime)
    blocks,_=transform(raw,spec["scales"])
    return torch.cat(blocks,1)@spec["coefficient"]

@torch.inference_mode()
def run(c):
    torch.set_num_threads(1);c.out.mkdir()
    p=json.loads((c.input/"protocol.json").read_text());s=json.loads((c.input/"summary.json").read_text())
    bank=V8RuleBank.from_json(c.bank)
    if (p["split"]!="train" or p["bank"]!=bank.rules_hash or s["panel"]!=sha(c.input/"opening.npz")
        or s["outcomes"]!=sha(c.input/"terminal.npz") or s["receipt"]!=sha(c.input/"arena/games.jsonl")):
        raise ValueError("panel incomplete")
    life=load_life(c.inventory,bank)
    with np.load(c.input/"terminal.npz",allow_pickle=False) as f:
        ok=f["known"].all(1)
        score=torch.as_tensor(f["score"][ok],device="cuda",dtype=torch.float32)
    n,b=score.shape
    with np.load(c.input/"opening.npz",allow_pickle=False) as f:
        def take(k):return torch.as_tensor(f[k][np.repeat(ok,b)],device="cuda",dtype=torch.float32)
        raw=project(take("held"),take("action"),take("state"),life)
    features,scaling=transform(raw)
    reports={};rows={}
    for name,blocks in (("amount",features[:1]),("mechanics",features[:4]),("inventory",features)):
        x=torch.cat(blocks,1)
        beta,out=fit(x.view(n,b,-1),score,c.ridge)
        report=metrics(out,score);reports[name]=report;rows[name]=out.cpu().numpy()
        print("OPENING",name,report["0.0"],report["0.05"],flush=True)
        save(c.job/"public.json",dict(phase="train",generation=81,roots=len(reports),requested=3))
    y=c.out/"mulligan.pt"
    cfg=dict(kind="visible-opening-panel-v1",rules=bank.rules_hash,actor=p["actor"],code=sha(__file__),
             life=sha(c.inventory),panels=sha(c.input/"summary.json"),n=n,b=b,ridge=c.ridge,threshold=.05,budget=p["budget"])
    torch.save(dict(cfg,coefficient=beta.cpu(),scales=[tuple(k.cpu() for k in t) for t in scaling]),y)
    debug=c.out/"deletions.npz"
    np.savez_compressed(debug,**rows,rows=np.flatnonzero(ok),scores=score.cpu().numpy())
    save(c.out/"summary.json",dict(cfg,diagnostic=sha(debug),model=sha(y),loo=reports))
    print("MODEL",n,sha(y),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=3,requested=3))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("input","inventory","bank","job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--ridge",type=float,default=16.)
    run(p.parse_args())

