"""When to commit to a program, without best-of-six hindsight.

Learn the continuation of each observed policy split from terminal outcomes
on six physical siblings. A node can only transition to policies that still
agree with the player on every preceding decision. Future choices must be
made by a rule trained without the current root. Test games are a second,
later experiment, never opened here.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from wave import sha,save
from viable_programs import CODE,N,FAMILY

VERSION="public-backed-programs-1"
ROOT=(1<<N)-1
FOLDS=5
TRIALS=((.0,.0),(.012,.5),(.030,1.),(.05,1.5))
REG=((.014,.085,.11),(.006,.036,.05),(.025,.20,.38))
def scale(z):
    m=z.mean(0)
    d=z.std(0,correction=0).clamp_min(.055)
    return m,d
def decorrelate(z,n):
    g=(z.T@z)/len(z)
    e,v=torch.linalg.eigh(g)
    return (v[:,-n:]/e[-n:].clamp_min(.7).sqrt()[None])
def fit_space(s,x,ok):
    u,d=scale(s)
    a,b=scale(x[ok])
    ctx=decorrelate(((s-u)/d).clamp(-4,4),12)
    intent=decorrelate(((x[ok][:,:166]-a[:166])/b[:166]).clamp(-4,4),10)
    return dict(state=u,sigma=d,act=a,scale=b,context=ctx,intent=intent)
def views(p,s,x):
    state=((s-p["state"])/p["sigma"]).clamp(-4,4)
    m=((x-p["act"])/p["scale"]).clamp(-4,4)
    latent=(state@p["context"]).clamp(-3,3)
    move=(m[:,:,:166]@p["intent"]).clamp(-3,3)
    # Nonlinear terms: public phase/forecast and recurrent state modulate
    # the effect of individual choices and confidence of the surviving plans.
    ctx=torch.cat((state[:,-5:],latent),1)
    vote=m[:,:,166:]
    joint=(ctx[:,None,:,None]*torch.cat((move,vote),2)[:,:,None,:]).flatten(2)
    return torch.cat((vote,m[:,:,:166],joint),2)

def center(v,p):
    return v-(p[:,:,None]*v).sum(1,keepdim=True)
def fit(x,target,weights,prob):
    # A split with five supporters of one move and one of another gets
    # the same total weight per distinct action as a balanced split.
    x=center(x,prob).flatten(0,1)
    y=center(target[:,:,None],prob).flatten()
    w=(weights[:,None]*prob).flatten()
    wx=x*w[:,None]
    cov=(wx.T@x).double()
    rhs=(wx.T@y).double()
    mass=float(w.sum())
    fits=[]
    for a,b,c in REG:
        reg=torch.full_like(rhs,c*mass);reg[:19]=a*mass;reg[19:185]=b*mass
        fits.append(torch.linalg.solve(cov+reg.diag(),rhs).float())
    return torch.stack(fits,1)
def choose(x,alive,weights,margin,risk):
    v=x@weights
    default=alive.long().argmax(1)
    origin=v.gather(1,default[:,None,None].expand(-1,1,v.shape[2]))
    delta=v-origin
    robust=delta.mean(2)-risk*delta.std(2,correction=0)
    gain,role=robust.masked_fill(~alive,-1.e4).max(1)
    return torch.where(gain>margin,role,default)

class Admission:
    def __init__(self,c):
        m=torch.load(c.admit,map_location="cuda",weights_only=True)
        if (m["version"]!=VERSION or m["family"]!=sha(c.family) or
            m["source"]!=sha(__file__) or not m["passed"]):
            raise ValueError("unsupported cross-fit")
        self.p,self.w,self.cut,self.risk=m["space"],m["w"],m["cut"],m["risk"]
    def __call__(self,s,x,eligible,votes):
        f=views(self.p,s,x)
        role=choose(f,eligible,self.w,self.cut,self.risk)
        return votes.gather(1,role[:,None]).squeeze(1)

class Forest:
    def __init__(self,path,seed):
        cfg=json.loads((path/"protocol.json").read_text())
        s=json.loads((path/"summary.json").read_text())
        if not (cfg["schema"]==CODE and cfg["split"]=="train" and cfg["branches"]==N
                and cfg["arms"]==list(FAMILY) and cfg["lines"]==0 and s["complete"]==cfg["roots"]
                and cfg["family"]==s["family"]==sha(path/"family.pt") and s["trace"]==sha(path/"support.npz")
                and s["terminal"]==sha(path/"value.npz") and s["unknown"]==0):
            raise ValueError("inconsistent training grid")
        self.origin=cfg
        with np.load(path/"value.npz",allow_pickle=False) as f:
            valid=f["valid"];self.points=f["terminal"].astype(np.float32)
        if not np.isin(self.points,[0.,.5,1.]).all() or valid.sum()<.90*len(valid):
            raise ValueError("insufficient supported roots")
        with np.load(path/"support.npz",allow_pickle=False) as f:
            tree=f["tree"];ok=valid[tree[:,0]//N];self.nodes=t=tree[ok]
            self.s=torch.tensor(f["state"][ok]).float()
            self.x=torch.tensor(f["options"][ok]).float()
        if not torch.isfinite(self.s).all() or not torch.isfinite(self.x).all():
            raise ValueError("out-of-range inputs")
        n=len(valid);self.valid=valid
        root=t[:,0]//N;tag=t[:,2]
        self.roots=root
        cap=1<<np.arange(N)
        self.alive=alive=(tag[:,None]&cap)>0
        votes=t[:,5:]
        group=(votes[:,:,None]==votes[:,None,:])&alive[:,None,:]
        tags=(group@cap).astype(int)
        # Resolve each child directly on its realized support graph.
        # No node for a child means all its policies physically ended
        # with the same score; this was checked when the tree was built.
        self.index=matrix=np.full((n,1<<N),-1,int)
        matrix[root,tag]=np.arange(len(t))
        child=matrix[root[:,None],tags]
        self.child=np.where(alive,child,-1)
        nmember=np.maximum(group.sum(2),1)
        p=alive/nmember
        self.prob=torch.tensor(p/p.sum(1,keepdims=True)).float()
        hit=np.bincount(root,minlength=n)
        self.mass=torch.tensor(1./hit[root]).float()
        self.terminal=self.points[root]
        self.average=(group*self.terminal[:,None,:]).sum(2)/nmember
        self.ok=torch.tensor(alive)
        self.fraction=float(s["valid_support"]/n)
        # Each complete 272-deal grid is balanced over folds. The unit
        # is the opening and all its divergent futures, never a single node.
        generator=np.random.default_rng(seed+921)
        fold=np.concatenate([generator.permutation(272)%(FOLDS+1) for _ in range(n//272)])
        self.dev=valid&(fold==0);self.train=valid&~self.dev
        self.fold=fold[root];self.train_node=self.train[root];self.dev_node=self.dev[root]
    def backup(self,policy):
        # Strictly descending population makes cycles impossible.
        vals=self.terminal.copy()
        realized=np.full(len(vals),-1.,dtype=np.float32)
        row=np.arange(len(vals))
        for d in range(N-2,-1,-1):
            idx=row[self.nodes[:,3]==d]
            child=self.child[idx]
            r,a=np.nonzero(child>=0);successor=child[r,a]
            if np.any(realized[successor]<0):raise ValueError("bad temporal order")
            vals[idx[r],a]=realized[successor]
            realized[idx]=vals[idx,policy[idx]]
        if np.any(realized<0):raise ValueError("no terminal utility")
        folded=self.points[:,0].copy()
        root=self.index[:,ROOT];has=root>=0
        folded[has]=realized[root[has]]
        return vals,folded
    def measure(self,policy):
        _,played=self.backup(policy)
        original=self.points[:,0]
        dev=self.dev;delta=played[dev]-original[dev]
        # Count only route switches encountered by the live chosen path.
        depth=np.zeros(len(played),int);switch=np.zeros_like(depth);span=np.zeros_like(depth)
        first=np.full(len(played),-1,int);pure=original.copy()
        cursors=self.index[:,ROOT].copy()
        for _ in range(N-1):
            idx=np.flatnonzero((cursors>=0)&dev);k=cursors[idx]
            roles=policy[k];preferred=self.alive[k].argmax(1)
            change=self.nodes[k,5+roles]!=self.nodes[k,5+preferred]
            virgin=(first[idx]<0)&change
            pure[idx[virgin]]=self.points[idx[virgin],roles[virgin]]
            first[idx[virgin]]=self.nodes[k[virgin],1]
            after=(first[idx]>=0)&(self.nodes[k,1]>first[idx])
            depth[idx]+=1;switch[idx]+=change;span[idx]+=after
            cursors[idx]=self.child[k,roles]
        if np.any((cursors>=0)&dev):raise ValueError("too many decisions")
        gain=float(delta.sum());var=float((delta**2).sum());n=int(dev.sum())
        return dict(n=n,control=float(original[dev].sum()),active=float(played[dev].sum()),
            net=gain,better=int((delta>0).sum()),worse=int((delta<0).sum()),changed=int((switch>0).sum()),
            revisions=int((switch>1).sum()),later_forks=int((span>0).sum()),max_depth=int(depth.max()),
            immediate_net=float((pure[dev]-original[dev]).sum()),adjusted=gain-float(var**.5))

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    save(c.out/"protocol.json",dict(seed=c.seed,roots="unchanged origins by grid, 1/6 development",
         trials=TRIALS,split="train",rule="development gain > paired rms, at least ten switched deals",
         source=sha(__file__),origin=sha(c.tree/"summary.json"),version=VERSION,
         folds=FOLDS,ridge=REG,outcome="terminal on actual compatible physical continuation"))
    a=Forest(c.tree,c.seed)
    def status(t,phase="train"):
        save(c.job/"public.json",dict(phase=phase,generation=6,roots=t,requested=FOLDS+1,batches=t))
    status(0)
    roles=a.alive.argmax(1)
    expected=torch.tensor(a.average).float()
    for k in range(1,FOLDS+1):
        source=a.train_node&(a.fold!=k);held=a.train_node&(a.fold==k)
        p=fit_space(a.s[source],a.x[source],a.ok[source])
        x=views(p,a.s[source],a.x[source])
        weights=fit(x,expected[source],a.mass[source],a.prob[source])
        del x
        roles[held]=choose(views(p,a.s[held],a.x[held]),a.ok[held],weights,.012,.5).numpy()
        status(k)
        print("CROSS-FIT",k,int(source.sum()),int(held.sum()),flush=True)
    target,simulation=a.backup(roles)
    use=a.train_node
    p=fit_space(a.s[use],a.x[use],a.ok[use])
    x=views(p,a.s[use],a.x[use])
    available=torch.tensor(target[use]).float()
    weight=fit(x,available,a.mass[use],a.prob[use])
    if not torch.isfinite(weight).all():raise ValueError("improper weights")
    del x
    query=views(p,a.s[a.dev_node],a.x[a.dev_node])
    reports=[]
    for cut,risk in TRIALS:
        action=a.alive.argmax(1)
        action[a.dev_node]=choose(query,a.ok[a.dev_node],weight,cut,risk).numpy()
        result=a.measure(action)
        reports.append(dict(cut=cut,risk=risk,**result))
        print("CONTROL",reports[-1],flush=True)
    winner=max(reports,key=lambda r:r["adjusted"])
    passed=(winner["adjusted"]>0 and winner["changed"]>=10)
    dest=c.out/"admit.pt"
    torch.save(dict(version=VERSION,space=p,w=weight,cut=winner["cut"],risk=winner["risk"],
          passed=passed,family=a.origin["family"],source=sha(__file__),seed=c.seed),dest)
    # Publish only cross-fitted, non-development labels as optional
    # inputs to a future student. Negative outcomes are kept.
    physical=a.roots[use]
    np.savez_compressed(c.out/"backup.npz",tree=a.nodes[use],physical=physical,public=a.s[use].half().numpy(),
          option=a.x[use].half().numpy(),vote=roles[use],fold=a.fold[use],
          target=np.where(a.alive[use],target[use],np.nan),estimates=simulation[physical])
    d=np.flatnonzero(a.valid);excess=a.points[d].max(1)-a.points[d,0]
    moved=a.alive[use]&(np.abs(target[use]-a.average[use])>1e-6)
    info=dict(training=int(a.train.sum()),development=int(a.dev.sum()),charts=len(physical),support=a.fraction,
          covered=int((excess>0).sum()),labels_revalued=int(moved.any(1).sum()),
          changed_roots=int(len(np.unique(physical[moved.any(1)]))),choice=winner,options=reports,
          passed=passed,sha=sha(dest),backup=sha(c.out/"backup.npz"))
    save(c.out/"summary.json",info);print("PROMOTE",passed,winner,flush=True)
    status(FOLDS+1,"done")
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for key in ("job","out","tree"):ap.add_argument("--"+key,type=Path,required=True)
    ap.add_argument("--seed",type=int,required=True)
    train(ap.parse_args())
