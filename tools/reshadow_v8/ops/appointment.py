"""Distill public after-reply decisions into an inexpensive live allocator.
The budget is assigned before any simulated reply, using only the current
actor's resource, hand and public state. Labels come from paired prior worlds
on training starts, never from a named tactic or an evaluation trajectory.
"""
from pathlib import Path
import argparse,gzip,json
from itertools import groupby
from collections import Counter
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from inventory_value import load_life,normalize
from wave import V8RuleBank,semantics,sha,save

def collect(src):
    cfg=json.loads((src/"protocol.json").read_text())
    arena=src/"arena";design=json.loads((arena/"design.json").read_text())
    if cfg["split"]!="train" or not design.get("training_critic") or not design["yoked"] or design["mode"]!="online":
        raise ValueError("training pairs only")
    proof=json.loads((src/"summary.json").read_text())
    if sha(arena/"games.jsonl")!=proof["receipt"] or sha(src/"moves.npz")!=proof["trace"]:raise ValueError("changed teacher")
    with np.load(src/"moves.npz",allow_pickle=False) as z:
        initial=z["draw"]
        prompts=z["inquiry"]
    offers={(int(j),int(t)):tuple(map(int,(a,b,last))) for j,t,a,b,last in prompts}
    if len(offers)!=len(prompts):raise ValueError("duplicate turn")
    schedules=json.loads((src/"assignment.json").read_text())
    games={r["id"]:r for r in map(json.loads,(arena/"games.jsonl").open())}
    def uid(row):
        if "game" in row:return row["game"]
        s=row["stamp"];return 2*s["i"]+s["lseat"]
    visited=set();bucket={};counts=Counter();records=[]
    with gzip.open(arena/"private_steps.jsonl.gz","rb") as f:
        for j,items in groupby(map(json.loads,f),uid):
            if j in visited:raise ValueError("trace split")
            visited.add(j)
            lane={x["stamp"]["step"]:x["stamp"] for x in items if "stamp" in x}
            if len(lane)!=games[j]["step"]:raise ValueError("truncated")
            if j^1 not in bucket:bucket[j]=lane;continue
            pair={j:lane,j^1:bucket.pop(j^1)}
            k=schedules["active"][j//2];seat=games[k]["lseat"]
            matched=np.array_equal(initial[k],initial[k^1])
            for u in games[k]["ballot"]["reviews"]:
                counts["issued"]+=1
                if u["coverage"]!=3:counts["unresolved"]+=1;continue
                a,b,last=offers[(k,u["turn"])]
                if a!=u["initial"] or b!=u["alternative"]:raise ValueError("menu drift")
                snap=pair[k][u["step"]]
                if snap["seat"]!=seat or snap["picked"]!=(b if u["accept"] else a):
                    raise ValueError("wrong response")
                x=snap
                if u["accept"]:
                    if not matched:counts["later_accept"]+=1;continue
                    x=pair[k^1].get(u["step"]);matched=False
                    if x is None or x["picked"]!=a or any(x[v]!=snap[v] for v in ("seat","hp","pp","bonus","combo","legal","hand","position","playable")):
                        counts["nonmatching"]+=1;continue
                if x["kind"]!="PlayCard" or x["src"] not in x["playable"]:raise ValueError("unexpected allocation")
                field=x["position"]["field"]
                def side(owner):
                    z=[i for i in field if i[2]==owner]
                    return [len(z),sum(o[3] for o in z),sum(o[4] for o in z),sum(o[5] for o in z)]
                cards=[c for _,c,_ in x["hand"]]
                if len(cards)>12:continue
                public=[x["position"]["life"],x["hp"],x["pp"],x["maxpp"],x["combo"],x["bonus"],x["cost"],len(cards),*side(1),*side(0)]
                label=[u["mean"],u["se"],u["agreement"]/3,int(u["accept"])]
                records.append(([k//2,u["turn"],u["step"]],public,[x["card"],*cards,*([0]*(12-len(cards)))],last,label))
    if visited!=set(games):raise ValueError("missing sibling")
    return records,counts,cfg

def projection(life,subject,hand,ok,public,end):
    code=life.code(subject,hand,ok,public)
    forecast=life.joint(code).softmax(-1)
    # All scalar context is derived from the current menu. Do not pass a
    # branch ID, final score, deck, or the future length of play.
    return torch.cat((F.normalize(code,dim=-1),forecast,normalize(public),end[:,None].float()),1)

class Apprentice(nn.Module):
    def __init__(self,width):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(width,72),nn.LayerNorm(72),nn.SiLU(),nn.Dropout(.22),
                              nn.Linear(72,24),nn.SiLU(),nn.Linear(24,4))
    def forward(self,x):return self.net(x)

def decode(logits):
    return torch.stack((.1*logits[:,0],.05*F.softplus(logits[:,1]),logits[:,2].sigmoid(),logits[:,3].sigmoid()),1)

def estimate(x,state,models):
    a=((x-state["mean"])/state["scale"]).clamp(-4,4)
    return torch.stack([decode(m(a)) for m in models]).mean(0)

def train(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    bank=V8RuleBank.from_json(c.bank);life=load_life(c.life,bank)
    raw,count,p=collect(c.mentor)
    if p["life"]!=sha(c.life) or p["bank"]!=bank.rules_hash:raise ValueError("source mismatch")
    meta,scene,items,stop,labels=map(np.asarray,zip(*raw))
    print("DECISIONS",count,len(meta),int(labels[:,3].sum()),flush=True)
    tab=c.out/"roles.bin";semantics(tab,bank)
    registry=np.fromfile(tab,dtype=[("id","<i4"),("role","<f4",(96,))],offset=8)
    known=np.searchsorted(registry["id"],items);valid=items>0
    if not (registry["id"][known[valid]]==items[valid]).all():raise ValueError("unregistered object")
    gpu=lambda v:torch.as_tensor(v,device="cuda")
    tokens=gpu(np.vstack((np.zeros((1,32),"f"),registry["role"][:,:32])))[gpu(np.where(valid,known+1,0))]
    with torch.no_grad():
        features=projection(life,tokens[:,0],tokens[:,1:],gpu(valid[:,1:]),gpu(scene.astype("f")),gpu(stop))
    center=features.mean(0);scale=features.std(0).clamp_min(.025)
    x=((features-center)/scale).clamp(-4,4)
    y=gpu(labels.astype("f"));roots,which=np.unique(meta[:,0],return_inverse=True)
    fold=np.random.default_rng(c.seed+7).permutation(len(roots))[which.ravel()]%5
    forecast=torch.zeros_like(y)
    states=[]
    for k in range(5):
        fit=gpu(np.flatnonzero(fold!=k));test=gpu(np.flatnonzero(fold==k))
        net=Apprentice(x.shape[1]).cuda();opt=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.035)
        for _ in range(180):
            j=fit[torch.randint(0,len(fit),(128,),device="cuda")]
            z=net(x[j]);g=decode(z)
            risk=F.smooth_l1_loss(g[:,:2]*10,y[j,:2]*10)
            vote=F.binary_cross_entropy_with_logits(z[:,2:],y[j,2:])
            opt.zero_grad(set_to_none=True);(risk+vote).backward();opt.step()
        net.eval();states.append(net.state_dict())
        with torch.no_grad():forecast[test]=decode(net(x[test]))
        save(c.job/"public.json",dict(phase="train",roots=k+1,requested=5,generation=81,steps=(k+1)*180))
    pred=forecast.cpu().numpy()
    diagnostics={}
    for mode,rank in (("vote",pred[:,3]),("risk",pred[:,0]-pred[:,1])):
        top=np.argsort(-rank)[:len(rank)//4]
        diagnostics[mode]=dict(n=len(top),hits=int(labels[top,3].sum()),mean=float(labels[top,0].mean()),split=float(rank[top[-1]]))
    out=c.out/"allocate.pt"
    spec=dict(kind="turn-credit-priority-v1",width=x.shape[1],origin=sha(c.mentor/"summary.json"),training=len(y),
         source=sha(__file__),life=sha(c.life),bank=bank.rules_hash,roots=len(roots),seed=c.seed)
    torch.save(dict(spec,mean=center,scale=scale,models=states,cut=diagnostics["vote"]["split"]),out)
    np.savez_compressed(c.out/"admissions.npz",origin=meta,signals=labels,estimate=pred,stop=stop,fold=fold)
    save(c.out/"summary.json",dict(spec,sha=sha(out),diagnostics=diagnostics,observed=int(labels[:,3].sum()),coverage=count))
    print("LEARNED",diagnostics,sha(out),flush=True)
    save(c.job/"public.json",dict(phase="done",roots=5,requested=5,generation=81,steps=900))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","life","mentor"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    train(p.parse_args())

