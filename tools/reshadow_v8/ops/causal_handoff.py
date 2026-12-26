"""Learn how to hand off between public actors, with all downstream forks.

The engine has already settled all eight possible program tapes. The actor
observes only its own present node, not sibling features or outcomes. Use
out-of-fold suffix estimates as Bellman continuations in the training split.
Replay a learned chooser through *unseen* complete trees by following its
chosen prefixes; no new simulations or oracle branches are needed.
"""
from pathlib import Path
from itertools import product
import json,argparse
import torch
import numpy as np
from wave import save,sha
from route_preference import restore,describe
from future_response import cuda

def present(net,state,ctx,operation,opinion,turn):
    n=len(state)
    z=net.event(operation)
    h,q=net.proposal(ctx[:,None].expand(-1,2,-1),z)
    phase=net.length(h).sigmoid()
    forecast=net.changes(h).reshape(n,2,3,222)
    endings=net.portfolio(h).reshape(n,2,2,190)
    delta=lambda x:x[:,1]-x[:,0]
    edge=delta(opinion)
    difference=delta(operation)
    votes=delta(phase)
    shape=torch.cat((delta(forecast.abs().mean(3)),delta(endings.abs().mean(3))),1)
    scene=state[:,:18]
    support=torch.cat((edge,votes,shape,delta(q)[:,None].clamp(-4,4),turn[:,None]/10,
                        net.return_prior(ctx).clamp(-4,4),phase.mean(1)),1)
    change=torch.cat((difference[:,:12],difference[:,-24:]),1)
    compact=torch.cat((scene,support,change),1)
    extended=torch.cat((compact,delta(z)*ctx,delta(h),delta(z)),1)
    return compact,extended

@torch.no_grad()
def forest(c,d,net):
    root=c.input
    read=lambda k:json.loads((root/k).read_text())
    cfg,r,env,p=map(read,("protocol.json","summary.json","arena/design.json","programs.json"))
    n=cfg["roots"]
    if (cfg["schema"]!="turn-handoff-1" or cfg["split"]!="train" or cfg["bank"]!=d["bank"] or
        cfg["seed"]!=env["seed"] or env["mode"]!="frontier" or env["siblings"]!=8 or
        env["train_cells"]!=272 or cfg["init"]!=d["actor"] or cfg["lines"] or r["unknown"] or
        r["mismatched"] or r["complete"]!=n or r["receipt"]!=sha(root/"arena/games.jsonl")
        or cfg["programs"]!=sha(root/"programs.json") or r["trajectory"]["file"]!=sha(root/"exchanges.npz")):
        raise ValueError("ineligible forest")
    games=sorted(map(json.loads,(root/"arena/games.jsonl").open()),key=lambda q:q["id"])
    if (len(games)!=n*8 or any(a["id"]!=i or a["i"]!=i//8 or not a["known"] or
        any(a[k]!=games[i-i%8][k] for k in ("first","shuffle","deck0","deck1"))
        for i,a in enumerate(games))):raise ValueError("wrong deal")
    score=np.array([.5 if a["winner"]==-2 else float(a["winner"]==p["seat"][i//8])
                  for i,a in enumerate(games)]).reshape(n,8)
    with np.load(root/"exchanges.npz") as z:
        h=z["h"];state=z["state"];moves=z["act"];options=z["options"];opinion=z["opinion"]
        links=[z[k] for k in ("first","second","third")]
    selected=np.concatenate([node[:,0] for node in links])
    order=h[:,0].argsort(kind="stable")
    bounds=np.r_[0,np.bincount(h[:,0],minlength=n*8).cumsum()]
    blank=np.full(len(h),-1,int)
    blank[selected]=np.arange(len(selected))
    contexts=torch.zeros(len(selected),net.width,device="cuda")
    for k in range(0,n*8,384):
        lane=np.arange(k,min(k+384,n*8))
        length=bounds[lane+1]-bounds[lane]
        col=np.arange(length.max())[None]
        ok=col<length[:,None]
        index=order[(bounds[lane,None]+col)*ok]
        pre,_=net.encode(cuda(state[index])/d["scale"],cuda(moves[index])/d["weight"])
        addr=blank[index]
        mask=ok&(addr>=0)
        contexts[cuda(addr[mask],torch.long)]=pre[cuda(mask,torch.bool)]
    small,big=present(net,cuda(state[selected])/d["scale"],contexts,
              cuda(options[selected])/d["weight"],cuda(opinion[selected]),cuda(h[selected,1]))
    if not torch.isfinite(big).all():raise ValueError("nonfinite")
    all_nodes=[]
    for level,nodes in enumerate(links):
        grid=np.full((n,2**level),-1,dtype=int)
        stride=8>>level
        raw=h[nodes[:,0],0]
        if np.any(raw%stride) or np.any(h[nodes[:,0],6]!=level):raise ValueError("bad slot")
        grid[raw//8,(raw%8)//stride]=blank[nodes[:,0]]
        mask=grid<0
        pure=score.reshape(n,2**level,stride)
        if np.any(np.ptp(pure[mask],axis=1)!=0):raise ValueError("missing action branch")
        all_nodes.append(grid)
    return cfg,r,all_nodes,score,small.cpu().numpy().astype(float),big.cpu().numpy().astype(float)

def ridge(x,y,penalty):
    center=x.mean(0)
    scale=x.std(0).clip(min=.04)
    z=((x-center)/scale).clip(-3,3)
    m=y.mean()
    lhs=z.T@z+np.eye(z.shape[1])*penalty
    weight=np.linalg.solve(lhs,z.T@(y-m))
    return dict(center=center,scale=scale,coef=weight,offset=float(m))

def infer(x,w):
    return ((x-w["center"])/w["scale"]).clip(-3,3)@w["coef"]+w["offset"]

def learn(features,levels,score,fold,penalty,adaptive):
    # fold=-1: held-out origin. Neither its descendants nor outcomes can
    # enter the fitted policy, the scaling, or cross-fitted training targets.
    n=len(score);train=fold>=0;allocate=np.zeros((n,8),int);ref={}
    propagated=score.copy();report={}
    for depth in (2,1,0):
        count=2**depth
        address=levels[depth];valid=address>=0
        x=features[address.clip(min=0)]
        pair=propagated.reshape(n,count,2) if adaptive else score.reshape(n,count,2,-1).mean(3)
        y=pair[:,:,1]-pair[:,:,0]
        fit=valid&train[:,None]
        v=ridge(x[fit],y[fit],penalty)
        ref[str(depth)]=v
        pred=infer(x,v)
        pred[~valid]=0
        for i in range(5):
            keep=fit&(fold[:,None]!=i)
            use=fit&(fold[:,None]==i)
            pred[use]=infer(x[use],ridge(x[keep],y[keep],penalty))
        decisions=(pred>0).astype(int)
        allocate[:,count:2*count]=decisions
        propagated=np.take_along_axis(pair,decisions[:,:,None],axis=2)[:,:,0]
        test=valid&(~train)[:,None]
        report[str(depth)]=dict(real=int(test.sum()),use=int(decisions[test].sum()),
                    changed=int((y[test]!=0).sum()),effect=float((y[test]*decisions[test]).sum()))
    path=np.ones(n,int)
    rows=np.arange(n)
    for _ in range(3):path=path*2+allocate[rows,path]
    arm=path-8
    return score[rows,arm],arm,ref,report

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    d,m=restore(c.response)
    p,t,levels,y,small,big=forest(c,d,m)
    n=len(y)
    rng=np.random.default_rng(c.seed)
    roll=rng.permutation(n)
    # A newly reserved *internal* panel. Never instead of a full unseen duel.
    folds=np.where(roll%5==0,-1,(roll//5)%5)
    observed={};recs={}
    def compare(value,arm,hold):
        selected=arm[hold];chosen=value[hold];base=y[hold]
        def line(g):
            diff=chosen-base[:,g]
            return dict(win=int((diff>0).sum()),loss=int((diff<0).sum()),net=float(diff.sum()))
        return dict(n=len(selected),points=float(chosen.sum()),actor=line(0),rolling=line(7),
               schedule=line(1),mixed=int(((selected>0)&(selected<7)).sum()),
               rescue=int(((base[:,0]==0)&(base[:,7]==0)&(chosen==1)).sum()),
               allocation=np.bincount(selected,minlength=8).tolist())
    for j,(adapt,wide) in enumerate(product((False,True),(False,True))):
        x=big if wide else small
        value,arm,w,report=learn(x,levels,y,folds,16000 if wide else 2500,adapt)
        key=("bellman" if adapt else "parallel")+("_full" if wide else "_compact")
        recs[key]=dict(valid=compare(value,arm,folds<0),oof=compare(value,arm,folds>=0),nodes=report)
        observed[key]={q:{k:torch.as_tensor(v,dtype=torch.float32) for k,v in row.items()} for q,row in w.items()}
        print("ROUTER",key,recs[key]["valid"],flush=True)
        save(c.job/"public.json",dict(phase="train",roots=j+1,requested=4,generation=6,steps=j+1))
    path=c.out/"handoff.pt"
    torch.save(dict(kind="causal-handoff-1",source=sha(__file__),seed=c.seed,actor=p["actor"],anchor=p["init"],
         bank=p["bank"],blend=p["blend"],motif=p["network"],models=observed,response=sha(c.response),
         data=t["trajectory"]["file"],folds=torch.from_numpy(folds)),path)
    save(c.out/"summary.json",dict(split="train",fit=int((folds>=0).sum()),held=int((folds<0).sum()),
             score=y[folds<0].sum(0).tolist(),sha=sha(path),routes=recs,origin=t["trajectory"]["file"]))
    save(c.job/"public.json",dict(phase="done",roots=4,requested=4,generation=6,steps=4))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","input","response"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    run(p.parse_args())
