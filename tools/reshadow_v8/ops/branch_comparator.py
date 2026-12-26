"""Pretrain a low-variance public decision comparator from sibling forks.

Only the *first* different decision of each two independently completed
training siblings is compared. Outcomes describe entire continuations so
they are a noisy representation pretext, not causal single-action labels.
The separate term-loan grid is excluded; its randomised duration sweep will
identify the distinct effect of keeping the actual object.
"""
from pathlib import Path
import argparse,gzip,json
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha


def public_rows(root,seed):
    cfg=json.loads((root/"protocol.json").read_text())
    spec=json.loads((root/"arena/design.json").read_text())
    s=json.loads((root/"summary.json").read_text())
    if cfg.get("split")!="train" or spec["mode"]!="frontier" or not cfg.get("extended") or spec.get("revisit"):
        raise ValueError("live training trajectories only")
    if s["archive"]!=sha(root/"actions.npy.gz") or s["returns"]!=sha(root/"returns.npz"):
        raise ValueError("unsealed source")
    with np.load(root/"returns.npz",allow_pickle=False) as d:
        ok=d["valid"]&d["retain"];ret=d["score"]
    with gzip.open(root/"actions.npy.gz","rb") as f:
        h,g,x,y,xe,ye=(np.load(f,allow_pickle=False) for _ in range(6))
    if len(h)!=s["saved_rows"] or h.shape[1]!=8:raise ValueError("missing physical choices")
    # Split by ordered natural opening, never by branch or action.
    n,b=ok.shape
    rng=np.random.default_rng(seed)
    reserve=(rng.permutation(n)%11)==0
    by_game=np.argsort(h[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    left=h[:,2:4].astype("i8").cumsum(0)-h[:,2:4]
    pairs=[];rejected=0
    for i in range(n):
        # Partition siblings by public chronological action prefix. Distinct
        # continuation policies choosing the same move are not extra actions.
        sequence=[by_game[cuts[j]:cuts[j+1]] for j in range(i*b,(i+1)*b) if ok.flat[j]]
        todo=[(0,sequence)]
        while todo:
            p,group=todo.pop()
            if len(group)<2:continue
            children={}
            for a in group:
                if p<len(a):children.setdefault(int(h[a[p],5]),[]).append(a)
            todo.extend((p+1,u) for u in children.values() if len(u)>1)
            if len(children)<2:continue
            keys=list(children)
            primary=[children[k][0][p] for k in keys]
            ref=primary[0]
            e1,a1=left[ref];e2=e1+h[ref,2];a2=a1+h[ref,3]
            # Agree on the complete pre-action public observation, not
            # just the action number. No future card or sibling metadata.
            consistent=True
            for j in primary[1:]:
                ei,ai=left[j];ej=ei+h[j,2];aj=ai+h[j,3]
                if (not np.array_equal(h[ref,1:5],h[j,1:5]) or not np.array_equal(g[ref],g[j])
                  or not np.array_equal(x[e1:e2],x[ei:ej]) or not np.array_equal(y[a1:a2],y[ai:aj])
                  or not np.array_equal(xe[e1:e2],xe[ei:ej]) or not np.array_equal(ye[a1:a2],ye[ai:aj])):
                    consistent=False;break
            if not consistent:
                rejected+=1;continue
            payoff={k:float(np.mean([ret.flat[h[row[p],0]] for row in v])) for k,v in children.items()}
            # One public record per different unordered action pair. Large
            # menus do not drown single differences in duplicate evidence.
            for ix,a in enumerate(keys):
                for z in keys[ix+1:]:
                    pairs.append((ref,a,z,payoff[a],payoff[z],int(reserve[i]),1./(len(keys)-1)))
    t=np.asarray(pairs)
    idx=t[:,0].astype(int)
    def move(k):
        u=left[idx,1]+t[:,k].astype(int)
        return np.concatenate((y[u],ye[u]),1)
    batch=np.zeros((len(idx),228),"f2")
    for k,j in enumerate(idx):
        a=left[j,0];b=a+h[j,2]
        material=np.concatenate((x[a:b],xe[a:b]),1).astype("f")
        own=material[:,0]>0;hand=material[:,1]>0;play=material[:,2]>0
        batch[k]=np.stack((own&hand,own&play,~own&play)).astype("f").dot(material).ravel()
    data=np.concatenate((g[idx],move(1),move(2),batch),1)
    if not np.isfinite(data).all() or data.shape[1]!=636:raise ValueError("unsupported choice")
    meta=dict(cohort=root.name,actor=cfg["actor"],bank=cfg["bank"],seed=cfg["seed"],
        archive=s["archive"],returns=s["returns"],size=len(data),roots=n,rejected=rejected,
        different=int((t[:,3]!=t[:,4]).sum()),held=int(t[:,5].sum()))
    print("SOURCE",root.name,len(data),meta["different"],rejected,flush=True)
    return data,t[:,3:].astype("f"),meta


class Compare(nn.Module):
    def __init__(self,d):
        super().__init__()
        def proj(k):return nn.Sequential(nn.Linear(k,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.area=proj(76)
        self.move=proj(196)
        self.state=proj(16+3*d)
        self.joint=nn.Sequential(nn.Linear(d*4,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.12),nn.Linear(d,d),nn.SiLU())
        self.payoff=nn.Linear(d,1)

    def features(self,v):
        public=v[:,:16]
        acts=self.move(v[:,16:408].reshape(-1,2,196))
        zones=self.area(v[:,408:636].reshape(-1,3,76))
        info=self.state(torch.cat((public,zones.flatten(1)),1))
        q=info[:,None].expand(-1,2,-1)
        shared=acts.flip(1)
        z=self.joint(torch.cat((q,acts,acts-shared,q*acts),2))
        return info,z,self.payoff(z).squeeze(-1)

    def forward(self,v):return self.features(v)[2]


def train(c):
    c.out.mkdir()
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    xs=[];ys=[];runs=[];seen=set()
    for i,source in enumerate(c.sources):
        x,y,meta=public_rows(source,c.seed+107*i)
        if meta["seed"] in seen or (i and any(meta[k]!=runs[0][k] for k in ("bank","actor"))):
            raise ValueError("duplicate or mixed source")
        seen.add(meta["seed"]);xs.append(x);ys.append(y);runs.append(meta)
        n=sum(len(x) for x in xs)
        save(c.job/"public.json",dict(generation=81,phase="collect",roots=i+1,requested=len(c.sources),steps=n))
    x=torch.tensor(np.concatenate(xs),device="cuda",dtype=torch.float)
    y=torch.tensor(np.concatenate(ys),device="cuda")
    keep=(y[:,2]>0)
    rows=torch.where(~keep)[0]
    net=Compare(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.001,weight_decay=.05)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00008)
    for t in range(c.steps):
        ids=rows[torch.randint(len(rows),(c.batch,),device="cuda")]
        observed=y[ids,:2]
        scores=net(x[ids]);left,right=scores.unbind(1)
        dp=(observed[:,1]-observed[:,0])*.5
        utility=F.binary_cross_entropy_with_logits(scores,(observed+1)*.5,reduction="none").mean(1)
        contrast=F.binary_cross_entropy_with_logits(right-left,(dp+1)*.5,reduction="none")
        loss=(y[ids,3]*(utility+.9*contrast)).mean()
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True)
        opt.step();schedule.step()
        if t%150==0 or t+1==c.steps:
            print("FIT",t+1,float(loss.detach()),flush=True)
            save(c.job/"public.json",dict(generation=81,phase="train",roots=t+1,requested=c.steps,steps=t+1))
    net.eval()
    with torch.no_grad():
        v=net(x[keep]);d=y[keep,1]-y[keep,0]
        q=v[:,1]-v[:,0];nz=d!=0
        stats=dict(rows=len(y),held=int(len(d)),directional=int(nz.sum()),
                correct=int(((q*d>0)&nz).sum()),draws=int((q==0).sum()))
    model=dict(architecture="actor-comparator-v1",sources=runs,seed=c.seed,width=c.width,
           script=sha(__file__),pretext=stats,steps=c.steps,reference=runs[0]["actor"],rules=runs[0]["bank"])
    torch.save(dict(model,state=net.state_dict(),optimizer=opt.state_dict(),schedule=schedule.state_dict()),c.out/"compare.pt")
    save(c.out/"manifest.json",dict(model,sha=sha(c.out/"compare.pt")))
    save(c.job/"public.json",dict(generation=81,phase="done",roots=c.steps,requested=c.steps,steps=c.steps))
    print("SEALED",stats,sha(c.out/"compare.pt"),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--job",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--steps",type=int,default=1800);p.add_argument("--batch",type=int,default=384)
    p.add_argument("--width",type=int,default=96);train(p.parse_args())

