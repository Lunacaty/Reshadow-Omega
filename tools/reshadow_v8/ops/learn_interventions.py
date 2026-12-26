"""Learn a menu-level intervention policy from exact, common-opening counterfactuals.

The network sees the public global, entity and complete menu tensors plus the
frozen actor's chosen action. All references, outcomes and branch identifiers
are removed from its inputs. Evaluation never imports training records.
"""
import argparse
import gzip
import json
import math
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import sha,save


class Intervention(nn.Module):
    def __init__(self, width=96):
        super().__init__()
        self.width=width
        self.entity=nn.Sequential(nn.Linear(52,width),nn.SiLU(),nn.Linear(width,width))
        self.action=nn.Sequential(nn.Linear(172,width),nn.SiLU(),nn.Linear(width,width))
        self.scene=nn.Sequential(nn.Linear(width*5+16,width),nn.LayerNorm(width),nn.SiLU())
        self.marginal=nn.Sequential(nn.Linear(width*5,width),nn.SiLU(),nn.Linear(width,width//2),
                                    nn.SiLU(),nn.Linear(width//2,1))
        nn.init.zeros_(self.marginal[-1].bias)

    def forward(self,g,x,legal,ep,pad,base):
        # Content addressing of the hand and both public boards.
        e=self.entity(x).masked_fill(ep[:,:,None],0)
        a=self.action(legal)
        h=a[torch.arange(len(g),device=g.device),base]
        pooled=a.masked_fill(pad[:,:,None],-1e5).amax(1)
        zones=torch.stack(((x[:,:,1]>0)&(x[:,:,0]>0),
                          (x[:,:,2]>0)&(x[:,:,0]>0),
                          (x[:,:,2]>0)&(x[:,:,0]<0)),1).to(e.dtype)
        by_zone=(zones @ e).flatten(1)
        scene=self.scene(torch.cat((g,by_zone,h,pooled),1))[:,None,:].expand_as(a)
        h=h[:,None,:].expand_as(a)
        match=(a @ e.transpose(1,2))/math.sqrt(self.width)
        read=match.masked_fill(ep[:,None,:],-1e4).softmax(-1) @ e
        s=self.marginal(torch.cat([a-h,a*h,scene,scene*(a-h),read],2)).squeeze(-1)
        # Zero is the utility of leaving the frozen policy unchanged.
        return s.scatter(1,base[:,None],0.).masked_fill(pad,-1e4)


def load(path,device):
    ck=torch.load(path,map_location=device,weights_only=True)
    model=Intervention(ck["width"]).to(device)
    model.load_state_dict(ck["state"])
    return model.eval(),ck


def records(root):
    protocol=json.loads((root/"protocol.json").read_text())
    m=json.loads((root/"summary.json").read_text())
    if (protocol["split"]!="train" or m["archive"]!=sha(root/"actions.npy.gz")
        or m["returns"]!=sha(root/"returns.npz")):
        raise ValueError("requires sealed training records")
    with np.load(root/"returns.npz") as d:
        valid,score,ret=[d[k] for k in ("valid","score","retain")]
    with gzip.open(root/"actions.npy.gz") as f:
        head,g,x,a=[np.load(f,allow_pickle=False) for _ in range(4)]
    n,b=score.shape
    if n!=protocol["roots"] or b!=protocol["branches"] or len(head)!=m["saved_rows"]:
        raise ValueError("training receipt mismatch")
    if not (ret.flat[head[:,0]] & valid.flat[head[:,0]]).all():
        raise ValueError("unresolved action")
    starts=(np.cumsum(head[:,2:4],axis=0)-head[:,2:4]).astype(np.int64)
    if not np.array_equal(head[:,2:4].sum(0),[len(x),len(a)]):
        raise ValueError("broken ragged buffer")
    ix=np.argsort(head[:,0],kind="stable")
    cuts=np.r_[0,np.cumsum(np.bincount(head[:,0],minlength=n*b))]
    def rows(game):
        return ix[cuts[game]:cuts[game+1]]
    def aligned(i,j):
        if not np.array_equal(head[i,[1,2,3,4,6]],head[j,[1,2,3,4,6]]) or not np.array_equal(g[i],g[j]):
            return False
        for k,arr in enumerate((x,a)):
            size=head[i,2+k]
            u,v=starts[i,k],starts[j,k]
            if not np.array_equal(arr[u:u+size],arr[v:v+size]):return False
        return True
    def row(i):
        t,u=starts[i]
        return (g[i],x[t:t+head[i,2]],a[u:u+head[i,3]],int(head[i,5]),int(head[i,6]))
    labels=[]
    same=[]
    for k in range(n):
        base=rows(k*b)
        if not len(base):continue
        if not np.array_equal(head[base,5],head[base,6]):raise ValueError("reference changed")
        if score[k,0]>0:
            same.extend(row(i) for i in base)
        good=np.flatnonzero(ret[k] & valid[k] & (score[k]>score[k,0]))
        bad=np.flatnonzero(ret[k] & valid[k] & (score[k]<score[k,0]))
        for arm in np.r_[good,bad]:
            branch=rows(k*b+arm)
            edits=np.flatnonzero(head[branch,5]!=head[branch,6])
            if not len(edits):raise ValueError("terminal change without intervention")
            # A common opening can have multiple winning routes. Each opening
            # gets the same total positive weight, regardless of menu size.
            if len(base)<=edits[0] or not all(aligned(base[j],branch[j]) for j in range(edits[0]+1)):
                raise ValueError(f"nonidentical pre-intervention prefix {k}/{arm}")
            positive=score[k,arm]>score[k,0]
            if positive:
                for t in edits:
                    labels.append((row(branch[t]),1,1./len(good)/len(edits)))
                same.extend(row(i) for i in branch if head[i,5]==head[i,6])
            else:
                # Only the first divergence has an observed unchanged counterpart.
                labels.append((row(branch[edits[0]]),-1,1./len(bad)))
    return labels,same,protocol


def pack(rows,device):
    n=len(rows)
    e=max(len(r[1]) for r in rows)
    a=max(len(r[2]) for r in rows)
    x=np.zeros((n,e,52),dtype="f")
    y=np.zeros((n,a,172),dtype="f")
    for j,r in enumerate(rows):
        x[j,:len(r[1])]=r[1]
        y[j,:len(r[2])]=r[2]
    args=(np.stack([r[0] for r in rows]).astype("f"),x,y,
          np.arange(e)[None,:]>=np.array([len(r[1]) for r in rows])[:,None],
          np.arange(a)[None,:]>=np.array([len(r[2]) for r in rows])[:,None],
          np.array([r[4] for r in rows],dtype=np.int64),np.array([r[3] for r in rows],dtype=np.int64))
    return [torch.as_tensor(z,device=device) for z in args]


def train(a):
    torch.set_num_threads(1)
    rng=np.random.default_rng(a.seed)
    torch.manual_seed(a.seed)
    a.out.mkdir()
    labels=[];same=[];source=[];base=None
    for root in a.sources:
        ls,ss,protocol=records(root)
        if base and base!=protocol["actor"]:raise ValueError("mixed reference actors")
        base=protocol["actor"]
        source.append(sha(root/"summary.json"))
        labels+=ls;same+=ss
        print(root.name,"changes",len(ls),"controls",len(ss),flush=True)
    if len(set(source))!=len(source):raise ValueError("repeated panel")
    net=Intervention(a.width).to("cuda")
    opt=torch.optim.AdamW(net.parameters(),lr=a.lr,weight_decay=.01)
    positive=[(r,w) for r,k,w in labels if k>0]
    negative=[(r,w) for r,k,w in labels if k<0]
    if not positive or not negative or not same:raise ValueError("missing outcomes")
    # Sample per root, rather than per offered menu item.
    def draw(pool,n):
        p=np.array([w for _,w in pool],float)
        return [pool[i][0] for i in rng.choice(len(pool),size=n,p=p/p.sum())]
    stats=[]
    for t in range(a.steps):
        p=draw(positive,a.batch)
        m=draw(negative,a.batch)
        c=[same[i] for i in rng.integers(len(same),size=2*a.batch)]
        g,x,y,ep,pad,b,act=pack(p+m+c,"cuda")
        s=net(g,x,y,ep,pad,b)
        edited=s.gather(1,act[:,None]).squeeze(1)
        pos,neg=edited[:a.batch],edited[a.batch:2*a.batch]
        # The first comparison is observed at a common state. Additional
        # positive edits are imitation of the victorious continuation.
        preference=.5*(F.softplus(-pos).mean()+F.softplus(neg).mean())
        imitate=F.cross_entropy(s[:a.batch],act[:a.batch])
        keep=F.cross_entropy(s[2*a.batch:],b[2*a.batch:])
        loss=preference+.45*imitate+.25*keep
        if not torch.isfinite(loss):raise ValueError("nonfinite intervention")
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if t%50==0 or t==a.steps-1:
            stats.append(dict(step=t+1,loss=float(loss.detach()),positive=float((pos>0).float().mean()),
                              negative=float((neg<0).float().mean()),
                              unchanged=float((s[2*a.batch:].argmax(1)==b[2*a.batch:]).float().mean())))
            print(stats[-1],flush=True)
    contract=dict(seed=a.seed,width=a.width,reference=base,source=source,positive=len(positive),
        negative=len(negative),unchanged=len(same),steps=a.steps,batch=a.batch,lr=a.lr,script=sha(__file__))
    path=a.out/"intervention.pt"
    torch.save(dict(contract,state=net.state_dict(),optimizer=opt.state_dict()),path)
    chk,_=load(path,"cpu")
    if not all(torch.equal(p.cpu(),chk.state_dict()[k]) for k,p in net.state_dict().items()):
        raise ValueError("invalid save")
    save(a.out/"manifest.json",dict(contract,model=sha(path),training=stats))
    print("SEALED",sha(path),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--width",type=int,default=96)
    p.add_argument("--batch",type=int,default=32)
    p.add_argument("--lr",type=float,default=.0009)
    p.add_argument("--steps",type=int,default=550)
    train(p.parse_args())
