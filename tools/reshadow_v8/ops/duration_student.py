"""Amortize paired world valuation into a no-lookahead duration head.
Training labels use counterfactual prices at all queried nodes, not only the
few whose alternative passed. Separate targets for one and two-response
horizons. Unqueried actions and unsupported durations have no labels.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import V8RuleBank,sha,save,semantics
from inventory_value import load_life
from appointment import collect,projection

def inputs(c,bank):
    life=load_life(c.life,bank)
    raw,count,p=collect(c.input/"e173")
    meta,scene,items,stop,labels=map(np.asarray,zip(*raw))
    tab=c.out/"roles.bin";semantics(tab,bank)
    registry=np.fromfile(tab,dtype=[("id","<i4"),("role","<f4",(96,))],offset=8)
    known=np.searchsorted(registry["id"],items);valid=items>0
    if not (registry["id"][known[valid]]==items[valid]).all():raise ValueError("unregistered object")
    gpu=lambda v:torch.as_tensor(v,device="cuda")
    tokens=gpu(np.vstack((np.zeros((1,32),"f"),registry["role"][:,:32])))[gpu(np.where(valid,known+1,0))]
    with torch.no_grad():
        features=projection(life,tokens[:,0],tokens[:,1:],gpu(valid[:,1:]),gpu(scene.astype("f")),gpu(stop)).cpu().numpy()
    x=[features];root=[np.column_stack((np.full(len(meta),173),meta[:,:2]))]
    y=[np.column_stack((labels,np.zeros((len(labels),3))))]
    refs={"173":sha(c.input/"e173/summary.json")}
    for i in (177,178):
        src=c.input/("e"+str(i));arena=src/"arena"
        cfg=json.loads((src/"protocol.json").read_text());design=json.loads((arena/"design.json").read_text())
        if not (cfg["split"]=="train" and design["training_critic"] and design.get("turn_options",False)==(i==178) and ((i!=177) or cfg["engine"]==p["engine"])):
            raise ValueError("training decision registry")
        if any(cfg[k]!=p[k] for k in ("weights","critic","life","hand","bank")):raise ValueError("teacher changed")
        refs[str(i)]=sha(src/"summary.json")
        stats=json.loads((src/"summary.json").read_text())
        if stats["trace"]!=sha(src/"moves.npz") or stats["receipt"]!=sha(arena/"games.jsonl"):raise ValueError("unsealed data")
        with np.load(src/"moves.npz",allow_pickle=False) as a:
            events=a["events"];offered=events[events[:,5]>0]
        maps={(int(e[0]),int(e[1])):e for e in offered}
        if len(maps)!=len(offered):raise ValueError("duplicate per-turn inquiry")
        views=[];group=[];labels=[]
        for game in map(json.loads,(arena/"games.jsonl").open()):
            for z in game["ballot"]["reviews"]:
                r=maps.pop((game["id"],z["turn"]))
                if tuple(r[2:4])!=(z["initial"],z["alternative"]):raise ValueError("mismatched options")
                if z["coverage"]!=3:continue
                views.append(r[10:10+features.shape[1]]);group.append([i,game["i"],z["turn"]])
                labels.append([z["mean"],z["se"],z["agreement"]/3,int(z["accept"]),
                               z.get("solo",0.),z.get("longer",0.),int(z.get("duration",0)==2)])
        if maps:raise ValueError("unmatched requests")
        print("TEACHER",i,len(labels),flush=True)
        x.append(np.stack(views));root.append(np.array(group));y.append(np.array(labels))
    return gpu(np.concatenate(x)),gpu(np.concatenate(y).astype("f")),np.concatenate(root),refs

class Estimate(nn.Module):
    def __init__(self,n):
        super().__init__()
        self.encode=nn.Sequential(nn.Linear(n,96),nn.LayerNorm(96),nn.SiLU(),nn.Dropout(.25),
                   nn.Linear(96,48),nn.LayerNorm(48),nn.SiLU())
        self.value=nn.Linear(48,10)
    def forward(self,x):return self.value(self.encode(x))

def loss(z,target,deep):
    # Conditional likelihood, with robust regressions preserving the sign
    # and magnitude of both successful and rejected proposals.
    small=z[:,:4];big=z[:,4:8]
    loss=F.smooth_l1_loss(small[:,0],target[:,0]*8,reduction="none")
    loss+=F.smooth_l1_loss(F.softplus(small[:,1]),target[:,1]*10,reduction="none")
    loss+=F.binary_cross_entropy_with_logits(small[:,2:],target[:,2:4],reduction="none").sum(1)
    short=loss[~deep].mean()
    delta=target[:,5]-target[:,4]
    aux=F.smooth_l1_loss(big[:,:2],target[:,4:6]*8,reduction="none").sum(1)
    aux+=F.smooth_l1_loss(z[:,8],delta*8,reduction="none")
    aux+=F.binary_cross_entropy_with_logits(big[:,2],target[:,3],reduction="none")
    aux+=F.binary_cross_entropy_with_logits(big[:,3],target[:,6],reduction="none")
    aux+=F.binary_cross_entropy_with_logits(z[:,9],(delta>0).float(),reduction="none")
    return short+aux[deep].mean()

def predict(z):
    return torch.stack((z[:,0]/8,z[:,3].sigmoid(),z[:,4]/8,z[:,5]/8,z[:,6].sigmoid(),
                        z[:,7].sigmoid(),z[:,8]/8,z[:,9].sigmoid()),dim=1)

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    data,y,meta,refs=inputs(c,bank)
    center=data.mean(0);scale=data.std(0).clamp_min(.025)
    features=((data-center)/scale).clamp(-4,4)
    key,idx=np.unique(meta[:,:2],axis=0,return_inverse=True)
    folds=np.random.default_rng(c.seed+393).permutation(len(key))[idx.ravel()]%6
    forecast=torch.zeros(len(features),8,device="cuda");states=[]
    deep=torch.as_tensor(meta[:,0]==178,device="cuda")
    for f in range(6):
        hold=torch.as_tensor(folds==f,device="cuda")
        shallow=torch.where(~hold&~deep)[0];long=torch.where(~hold&deep)[0]
        model=Estimate(features.shape[1]).cuda()
        opt=torch.optim.AdamW(model.parameters(),lr=.00175,weight_decay=.026)
        for k in range(225):
            ids=torch.cat([g[torch.randint(len(g),(q,),device="cuda")] for g,q in ((shallow,144),(long,72))])
            z=model(features[ids]);err=loss(z,y[ids],deep[ids])
            opt.zero_grad(set_to_none=True);err.backward();opt.step()
        model.eval();states.append(model.state_dict())
        with torch.no_grad():forecast[hold]=predict(model(features[hold]))
        save(c.job/"public.json",dict(phase="train",generation=81,roots=f+1,requested=6,steps=(f+1)*225))
    truth=y.cpu().numpy();pred=forecast.cpu().numpy()
    np.savez_compressed(c.out/"credit.npz",origin=meta,truth=truth,pred=pred,fold=folds)
    metrics={}
    for name,idx,score,value in (("now",meta[:,0]!=178,pred[:,0],truth[:,0]),
           ("one",meta[:,0]==178,pred[:,2],truth[:,4]),("two",meta[:,0]==178,pred[:,3],truth[:,5]),
           ("extra",meta[:,0]==178,pred[:,6],truth[:,5]-truth[:,4])):
        idx=np.flatnonzero(idx)
        stats={}
        for mode,use in (("all",idx),("top",idx[np.argsort(-score[idx])[:len(idx)//10]]),("positive",idx[score[idx]>0])):
            v=value[use];stats[mode]=[len(v),round(float(v.sum()),4),int((v>.006).sum()),int((v<-.006).sum())]
        metrics[name]=stats;print("STUDENT",name,stats,flush=True)
    spec=dict(kind="learnt-reservation-1",code=sha(__file__),life=sha(c.life),width=data.shape[1],rules=bank.rules_hash,
              samples=len(data),sequences=len(key),campaigns=refs,seed=c.seed)
    out=c.out/"reserve.pt"
    torch.save(dict(spec,models=states,center=center,scale=scale),out)
    save(c.out/"summary.json",dict(spec,weights=sha(out),forecast=metrics,receipt=sha(c.out/"credit.npz")))
    print("SAVED",sha(out),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=6,requested=6,steps=1350))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","life","input"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    train(p.parse_args())

