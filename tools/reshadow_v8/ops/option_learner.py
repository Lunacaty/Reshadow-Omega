"""Counterfactual policy over projected public menus.

A strict change in terminal score determines the preferred branch. The first
different move has a matched state. Later edits on a winning trajectory provide
continuation examples, not individual causal comparisons. Keep controls from
unchanged victorious play. All rows are sealed before training.
"""
import gzip
import json
import argparse
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save


class Options(nn.Module):
    def __init__(self,width=80):
        super().__init__()
        self.width=width
        self.entity=nn.Sequential(nn.Linear(76,width),nn.SiLU(),nn.Linear(width,width))
        self.action=nn.Sequential(nn.Linear(196,width),nn.SiLU(),nn.Linear(width,width))
        self.context=nn.Sequential(nn.Linear(5*width+16,width),nn.LayerNorm(width),nn.SiLU())
        self.margin=nn.Sequential(nn.Linear(6*width,width),nn.LayerNorm(width),nn.SiLU(),
                                  nn.Dropout(.08),nn.Linear(width,1))

    def forward(self,g,x,y,ep,pad,base):
        e=self.entity(x).masked_fill(ep[:,:,None],0.)
        a=self.action(y)
        idx=torch.arange(len(g),device=g.device)
        chosen=a[idx,base]
        zone=torch.stack([(x[:,:,0]>0)&(x[:,:,1]>0),(x[:,:,0]>0)&(x[:,:,2]>0),
                          (x[:,:,0]<0)&(x[:,:,2]>0)],1).to(e.dtype)
        pool=a.masked_fill(pad[:,:,None],-1e4).amax(1)
        state=self.context(torch.cat((g,(zone@e).flatten(1),chosen,pool),1))
        query=(a@e.transpose(1,2))/self.width**.5
        read=query.masked_fill(ep[:,None,:],-1e4).softmax(-1)@e
        diff=a-chosen[:,None]
        z=self.margin(torch.cat((a,diff,read,diff*read,diff*state[:,None],
                                 state[:,None].expand_as(a)),2)).squeeze(2)
        return z.scatter(1,base[:,None],0.).masked_fill(pad,-1e4)


def load_policy(path,device):
    d=torch.load(path,map_location=device,weights_only=True)
    net=Options(d["width"]).to(device)
    net.load_state_dict(d["state"])
    return net.eval(),d


def data(root,rng):
    proto=json.loads((root/"protocol.json").read_text())
    summary=json.loads((root/"summary.json").read_text())
    if not (proto["split"]=="train" and proto["extended"] and proto["shared_search"]):
        raise ValueError("expected matched search and rule profiles")
    for name,key in [("actions.npy.gz","archive"),("returns.npz","returns")]:
        if sha(root/name)!=summary[key]:raise ValueError("broken training archive")
    with np.load(root/"returns.npz") as d:
        valid,score,ret=(d[k] for k in ("valid","score","retain"))
    with gzip.open(root/"actions.npy.gz","rb") as f:
        h,g,x,a,xe,ae=(np.load(f,allow_pickle=False) for _ in range(6))
    n,b=score.shape
    if not (valid & ret).flat[h[:,0]].all() or len(h)!=summary["saved_rows"]:
        raise ValueError("unknown in supervision")
    if not (len(x)==len(xe)==h[:,2].sum() and len(a)==len(ae)==h[:,3].sum()):
        raise ValueError("ragged rows")
    offset=h[:,2:4].cumsum(0)-h[:,2:4]
    order=np.argsort(h[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    def indices(j):return order[cuts[j]:cuts[j+1]]
    def extract(k):
        i,j=offset[k]
        u,v=i+h[k,2],j+h[k,3]
        # Copy the selected observations so old archives can be released.
        return (g[k].copy(),np.concatenate([x[i:u],xe[i:u]],1),
                np.concatenate([a[j:v],ae[j:v]],1),int(h[k,6]),int(h[k,5]))
    samples=[]
    metrics=dict(changed=0,improved=0,worse=0,ties=0,controls=0,continuations=0,mismatch=0)
    for r in range(n):
        ref=indices(r*b)
        if not len(ref):continue
        if not (h[ref,5]==h[ref,6]).all():raise ValueError("contaminated reference")
        if score[r,0]==1:
            keep=rng.choice(ref,min(10,len(ref)),replace=False)
            samples.extend((extract(i),0,1.) for i in keep)
            metrics["controls"]+=len(keep)
        # Collapse identical interventions, keeping their empirical votes.
        groups={}
        for j in np.flatnonzero(ret[r] & valid[r]):
            if j==0:continue
            other=indices(r*b+j)
            diffs=np.flatnonzero(h[other,5]!=h[other,6])
            if not len(diffs):
                if score[r,j]!=score[r,0]:metrics["mismatch"]+=1
                continue
            t=diffs[0]
            if (t>=len(ref) or not np.array_equal(h[ref[:t],5],h[other[:t],5])
                or not np.array_equal(h[ref[t],1:5],h[other[t],1:5])):
                metrics["mismatch"]+=1
                continue
            i=other[t]
            case=extract(i)
            anchor=extract(ref[t])
            if case[3]!=anchor[3] or not all(np.array_equal(u,v) for u,v in zip(case[:3],anchor[:3])):
                metrics["mismatch"]+=1
                continue
            result=score[r,j]-score[r,0]
            sign=int(np.sign(result))
            key=(int(t),int(h[i,5]))
            groups.setdefault(key,[case,[],[]])[1].append(sign)
            if sign>0:
                groups[key][2].append(other[diffs[1:]])
        count=sum(1 for _,votes,_ in groups.values() if sum(votes)>0)
        for case,votes,continuations in groups.values():
            metrics["changed"]+=1
            vote=sum(votes)/len(votes)
            if vote>0:
                weight=vote/count
                samples.append((case,1,weight))
                metrics["improved"]+=1
                for seq in continuations:
                    for i in seq:
                        samples.append((extract(i),2,weight/len(continuations)/len(seq)))
                        metrics["continuations"]+=1
            elif vote<0:
                samples.append((case,-1,-vote))
                metrics["worse"]+=1
            else:
                samples.append((case,-2,1.))
                metrics["ties"]+=1
    return samples,metrics,proto


class Packed:
    def __init__(self,samples,device):
        rows,k,w=zip(*samples)
        self.kind=np.asarray(k)
        self.weights=np.asarray(w,dtype=float)
        self.counts=np.array([[len(x),len(y)] for _,x,y,_,_ in rows])
        def gpu(x):return torch.as_tensor(x,device=device)
        self.g=gpu(np.stack([r[0] for r in rows]).astype("f"))
        self.x=gpu(np.concatenate([r[1] for r in rows]).astype("f"))
        self.y=gpu(np.concatenate([r[2] for r in rows]).astype("f"))
        self.base=gpu([r[3] for r in rows])
        self.alt=gpu([r[4] for r in rows])
        self.off=gpu(self.counts.cumsum(0)-self.counts)
        self.length=gpu(self.counts)

    def batch(self,ids):
        dev=self.g.device
        e,a=self.counts[ids].max(0)
        ix=torch.as_tensor(ids,device=dev)
        def gather(table,col,width):
            j=torch.arange(int(width),device=dev)[None,:]
            pad=j>=self.length[ix,col,None]
            return table[self.off[ix,col,None]+j.masked_fill(pad,0)],pad
        x,ep=gather(self.x,0,e)
        y,pad=gather(self.y,1,a)
        return (self.g[ix],x,y,ep,pad,self.base[ix]),self.alt[ix]

    def draw(self,rng,kind,n):
        ix=np.flatnonzero(self.kind==kind)
        if not len(ix):raise ValueError(f"missing evidence class {kind}")
        weights=self.weights[ix]
        return rng.choice(ix,n,p=weights/weights.sum())


def train(cfg):
    torch.manual_seed(cfg.seed)
    torch.set_num_threads(1)
    rng=np.random.default_rng(cfg.seed)
    cfg.out.mkdir()
    reference=None
    receipts=[];samples=[]
    for folder in cfg.sources:
        part,report,proto=data(folder,rng)
        if reference and reference!=proto["actor"]:raise ValueError("mixed reference actor")
        if report["mismatch"]>0:raise ValueError(f"unmatched prefixes {report}")
        reference=proto["actor"]
        print(folder.name,report,flush=True)
        receipts.append(dict(receipt=sha(folder/"summary.json"),**report))
        samples+=part
    if len(set(s["receipt"] for s in receipts))!=len(receipts):raise ValueError("duplicate source")
    buf=Packed(samples,"cuda")
    del samples,part
    net=Options(cfg.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=cfg.lr,weight_decay=.015)
    stats=[]
    for step in range(cfg.steps):
        n=cfg.batch
        ids=np.concatenate([buf.draw(rng,k,m*n) for k,m in [(1,1),(2,1),(-1,2),(-2,1),(0,3)]])
        args,marked=buf.batch(ids)
        base=args[-1]
        if len(ids)*args[2].shape[1]>72000:
            # Keep all legal alternatives. Split rows by width to bound memory.
            def chunk(ix):
                arg,_=buf.batch(ix)
                out=net(*arg)
                return F.pad(out,(0,args[2].shape[1]-out.shape[1]),value=-1e4)
            z=torch.cat([chunk(ix) for ix in np.array_split(ids,8)])
        else:
            z=net(*args)
        vote=z.gather(1,marked[:,None]).squeeze(1)
        first=F.softplus(-vote[:n]).mean()
        follow=F.cross_entropy(z[n:2*n],marked[n:2*n])
        avoid=F.softplus(vote[2*n:4*n]).mean()
        keep=F.cross_entropy(z[4*n:],base[4*n:])
        prefer=F.cross_entropy(z[:n],marked[:n])
        # Controls regularize how often to depart. Only a matched terminal
        # improvement may create a positive departure or a continuation.
        loss=first+.35*prefer+.35*follow+avoid+.8*keep
        if not torch.isfinite(loss):raise ValueError("nonfinite objective")
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if step%100==0 or step==cfg.steps-1:
            s=dict(step=step+1,loss=float(loss.detach()),first=float((vote[:n]>0).float().mean()),
                   unchanged=float((z[4*n:].argmax(-1)==base[4*n:]).float().mean()))
            stats.append(s)
            print("train",s,flush=True)
            save(cfg.job/"public.json",dict(phase="train",generation=1,roots=step+1,requested=cfg.steps,steps=step+1))
    contract=dict(width=cfg.width,seed=cfg.seed,lr=cfg.lr,steps=cfg.steps,batch=cfg.batch,reference=reference,
                  script=sha(__file__),receipts=receipts)
    path=cfg.out/"options.pt"
    torch.save(dict(contract,state=net.state_dict(),optimizer=opt.state_dict()),path)
    reloaded,_=load_policy(path,"cpu")
    if not all(torch.equal(p.cpu(),reloaded.state_dict()[k]) for k,p in net.state_dict().items()):
        raise ValueError("cannot reload")
    save(cfg.out/"manifest.json",dict(contract,model=sha(path),stats=stats))
    save(cfg.job/"public.json",dict(phase="done",generation=1,roots=cfg.steps,requested=cfg.steps,steps=cfg.steps))
    print("MODEL",sha(path),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--job",type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--width",type=int,default=80)
    p.add_argument("--steps",type=int,default=600)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--batch",type=int,default=24)
    p.add_argument("--lr",type=float,default=.00075)
    train(p.parse_args())
