"""Learn a revisable three-period policy from the actual 8-way experiment.

Every continuation label comes from an engine finish, not a game model.
Work backwards. Fit the last hand-off; use its out-of-fold choices to
form the labels of the middle segment, then those of the first interval.
Outer deals are excluded from every model and every counterfactual label.
No policy can use the sibling outcome when deciding at a given root.
"""
from pathlib import Path
from collections import Counter
import torch
import numpy as np
import json,argparse
from wave import sha,save

def features(g,ctx,m0,m1,v0,v1,time,remaining,source):
    # Same transform for online selection and training; all inputs exist
    # before the choice. No receipt, match id, label, future draw or deck.
    labels=torch.nn.functional.one_hot(source.long(),3).float()
    d=(v1-v0).clamp(-8,8)
    votes=(d>0).float()
    c=torch.stack((time.float()/10,remaining.float()/4),1)
    return torch.cat((g,ctx,m0,m1,m1-m0,d,d.tanh(),votes,c,labels,
        (labels[:,:,None]*d[:,None,:]).flatten(1)),1).float()

class Source:
    def __init__(self,root):
        rd=lambda f:json.loads((root/f).read_text())
        p,s,d,a=map(rd,("protocol.json","summary.json","arena/design.json","programs.json"))
        if (p["schema"]!="relay-factual-1" or p["split"]!="train" or p["seed"]!=d["seed"]
            or d["mode"]!="frontier" or d["siblings"]!=8 or d["train_cells"]!=272
            or s["complete"]!=p["roots"] or s["mismatched"] or s["unknown"] or p["budget"]!=0
            or s["receipt"]!=sha(root/"arena/games.jsonl") or p["programs"]!=sha(root/"programs.json")
            or s["corpus"]["file"]!=sha(root/"decisions.npz")):raise ValueError("incomplete training intervention")
        self.voters=p["voters"];self.source=s["corpus"]["file"];self.seed=p["seed"]
        self.n=n=p["roots"];self.alt=np.array(a["alternate"])
        z=sorted(map(json.loads,(root/"arena/games.jsonl").open()),key=lambda r:r["id"])
        if len(z)!=n*8 or any(r["id"]!=i or r["arm"]!=i%8 or r["i"]!=i//8 or not r["known"] or
          any(r[k]!=z[i-i%8][k] for k in ("deck0","deck1","first","shuffle")) for i,r in enumerate(z)):
            raise ValueError("source match")
        self.score=np.array([.5 if r["winner"]==-2 else float(r["winner"]==a["seat"][i//8])
                               for i,r in enumerate(z)]).reshape(n,8)
        with np.load(root/"decisions.npz",allow_pickle=False) as f:buf={k:f[k] for k in f.files}
        h=buf["h"].astype(int);order=np.argsort(h[:,0],kind="stable")
        ptr=np.r_[0,np.bincount(h[:,0],minlength=n*8).cumsum()]
        x=np.r_[0,h[:,2].cumsum()];y=np.r_[0,h[:,3].cumsum()]
        self.root=[];self.info=[]
        def trace(j):return order[ptr[j]:ptr[j+1]]
        def identity(v):return (buf["g"][v].tobytes(),buf["x"][x[v]:x[v+1]].tobytes(),
           buf["y"][y[v]:y[v+1]].tobytes(),h[v,1],h[v,4])
        for q in range(3):
            probes=[];nxt=1<<q;meta=Counter();seen={}
            for i in range(n):
                source=self.alt[i]
                for prefix in range(nxt):
                    first=i*8+prefix;u=trace(first)
                    where=np.flatnonzero((h[u,6]==q)&(h[u,8+source]!=h[u,4]))
                    futures=list(range(first,i*8+8,nxt))
                    if not len(where):
                        # A silent period must yield identical returns for
                        # each pair with identical subsequent treatment.
                        if np.any(self.score[i,prefix::2*nxt]!=self.score[i,prefix+nxt::2*nxt]):
                            meta["unexplained"]+=1
                        continue
                    j=where[0];r=u[j];a0=identity(r)
                    key=(i,tuple(h[u[:j],5]),a0)
                    for slot,k in enumerate(futures):
                        other=trace(k)
                        if len(other)<=j or not np.array_equal(h[other[:j],5],h[u[:j],5]) or identity(other[j])!=a0:
                            meta["mismatch"]+=1;break
                        if h[other[j],5]!=h[r,8+source if slot&1 else 4]:
                            meta["wrong_choice"]+=1;break
                    else:
                        end=a["left"][i] if q==0 else a["right"][i] if q==1 else h[r,1]
                        probes.append((i,prefix,r,h[r,4],h[r,8+source],source,int(end-h[r,1]),key not in seen))
                        seen[key]=1
                        meta["aligned"]+=1
                        continue
            if meta["mismatch"] or meta["wrong_choice"] or meta["unexplained"]:raise ValueError(("diverged",q,meta))
            data=np.array(probes,dtype=int);i,b,r,l,v,e,dur,unique=data.T;L=y[r]+l;V=y[r]+v
            tens=lambda x:torch.as_tensor(x,device="cuda",dtype=torch.float32)
            feat=features(*map(tens,(buf["g"][r],buf["a"][r],buf["y"][L],buf["y"][V],buf["p"][L],buf["p"][V],
                                     h[r,1],dur,e)))
            meta["unique"]=int(unique.sum());self.info.append(dict(meta))
            self.root.append((i,b,unique.astype(bool),feat))

def fit(f,r,take):
    # shrink very rare feature directions and average two regularizers.
    X=f[take];T=torch.as_tensor(r[take],device=f.device,dtype=f.dtype)
    mu=X.mean(0);std=X.std(0).clamp_min(.08)
    v=((X-mu)/std).clamp(-3,3)
    v=torch.cat((v,torch.ones_like(v[:,:1])*4),1)
    a=v.T@v;b=v.T@T
    eye=torch.eye(a.size(0),device=f.device)
    w=torch.stack([torch.linalg.solve(a+eye*penalty,b) for penalty in (280.,1500.)]).mean(0)
    if not torch.isfinite(w).all():raise ValueError("singular")
    return mu,std,w

def uplift(f,weights):
    m,s,w=weights
    return ((f-m)/s).clamp(-3,3)@w[:-1]+w[-1]*4

def run(c):
    c.out.mkdir();torch.set_num_threads(1)
    sources=[Source(f) for f in c.input]
    if len({tuple(s.voters) for s in sources})>1 or len({s.seed for s in sources})!=len(sources):
        raise ValueError("incompatible relays")
    n=sum(s.n for s in sources);start=np.r_[0,np.cumsum([s.n for s in sources])]
    scores=np.concatenate([s.score for s in sources],0)
    gid=np.arange(n);rng=np.random.default_rng(c.seed)
    fold=rng.permutation(n)%7;val=fold>=5
    roots=[];out=[];nets=[None]*3
    for q in range(3):
        rows=[s.root[q] for s in sources]
        idx=np.concatenate([r[0]+t for t,r in zip(start,rows)])
        roots.append((idx,np.concatenate([r[1] for r in rows]),np.concatenate([r[2] for r in rows]),
                     torch.cat([r[3] for r in rows],0)))
    policy=np.tile(np.arange(8),(n,1))
    pure=np.tile(np.arange(8),(n,1))
    for q in (2,1,0):
        bit=1<<q
        i,b,uniq,f=roots[q]
        label=scores[i,policy[i,b+bit]]-scores[i,policy[i,b]]
        short=scores[i,b+bit]-scores[i,b]
        evalmask=val[i]&uniq;train=(~val[i])&uniq
        pr=np.zeros(len(i))
        for split in range(5):
            use=fold[i]==split
            model=fit(f,label,train&~use)
            pr[use]=uplift(f[use],model).cpu().numpy()
        model=fit(f,label,train)
        pr[val[i]]=uplift(f[val[i]],model).cpu().numpy()
        nets[q]=[x.cpu() for x in model]
        immediate=fit(f,short,train)
        simp=uplift(f,immediate).cpu().numpy()
        # Standard update using only a held-out prediction for this deal.
        # Later-slice selections per prefix were already made at their own
        # first visible divergence.
        switch=pr>0
        policy[i,b]=policy[i,b+switch*bit]
        pure[i,b]=pure[i,b+(simp>0)*bit]
        score_one=lambda sel:float(label[evalmask&sel].sum())
        out.append(dict(phase=q,train=int(train.sum()),train_informative=int((train&(label!=0)).sum()),
           held=int(evalmask.sum()),effects=int((evalmask&(label!=0)).sum()),
           altered_by_followthrough=int((evalmask&(short!=label)).sum()),
           positives=int((evalmask&(label>0)).sum()),negatives=int((evalmask&(label<0)).sum()),
           gain=score_one(switch),gain_if_ignore_later=score_one(simp>0)))
        save(c.job/"public.json",dict(phase="train",generation=3,requested=3,roots=3-q,steps=6*(3-q)))
    report={}
    for label,arm in (("prefix",pure[:,0]),("backward",policy[:,0]),("opposite",np.full(n,7))):
        change=(scores[gid,arm]-scores[:,0])[val]
        report[label]=dict(n=int(val.sum()),gain=int((change>0).sum()),loss=int((change<0).sum()),
                            net=float(change.sum()),active=int((arm[val]!=0).sum()))
    path=c.out/"relay.pt"
    torch.save(dict(kind="relay-backward-v1",voters=sources[0].voters,models=nets,fold_seed=c.seed,
            sources=[s.source for s in sources]),path)
    np.savez_compressed(c.out/"assignments.npz",fold=fold,backward=policy[:,0],prefix=pure[:,0],score=scores)
    summary=dict(source=[s.info for s in sources],counts=out,evaluation=report,code=sha(__file__),
                policy=sha(path),data=[s.source for s in sources])
    save(c.out/"summary.json",summary)
    print("RELAY",report,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=3,requested=3,roots=3,steps=18))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("job","out"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--input",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True)
    run(p.parse_args())
