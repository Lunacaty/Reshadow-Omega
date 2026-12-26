"""Counterfactual actor transfer from matched whole self-play episodes.

Unlike the on-policy teacher, each preferred trajectory has an adjudicated
losing alternative with the same natural opening and public prefix. Credit
starts at the first changed action. The objective contains an exact common
choice and an entire-branch log-likelihood preference relative to its
behavior parent. The learner has no access to validation or private traces.
"""
from pathlib import Path
import argparse,json
from collections import Counter
import numpy as np
import torch
import torch.nn.functional as F
from wave import save,sha,load_v8_checkpoint
from tools.reshadow_v8.train_v8 import save_v8_checkpoint
from bundle_credit import Contrast
from mentor_actor import Live


class Pairs(Live):
    def __init__(self,root,c):
        t=Contrast(root)
        if t.cfg["init"]!=sha(c.init) or t.cfg["actor"]!=sha(c.actor):raise ValueError("context drift")
        self.pairs=t.exact
        self.h=t.header
        self.length=len(self.h)
        self.info=t.info
        self.positive=[]
        self.negative=[]
        for w,l in t.sequences:
            def segment(ids):
                # No pre-treatment rows and no unobserved future estimates.
                # The pivotal choice plus all real changed actions afterwards.
                rest=ids[1:];edits=rest[self.h[rest,4]!=self.h[rest,5]]
                return np.r_[ids[0],edits]
            self.positive.append(segment(w));self.negative.append(segment(l))
        self.source=root.name
        self.info["group"]=root.name
        self.valid=t.holdout[self.pairs[:,0]]
        train=~self.valid
        cat=self.pairs[:,1]
        self.train=[np.flatnonzero(train&(cat==k)) for k in (1,2,4)]
        # Preserve non-target behavior on natural resident menus. Treat
        # one matched deal, not repeated trajectories, as the sampling unit.
        self.resident=np.flatnonzero(((self.h[:,0]%8)==0)&~t.holdout[self.h[:,0]//8])
        self.src={k:torch.as_tensor(t.raw[k],device="cuda") for k in ("g","a","y","x","p")}
        self.meta=torch.as_tensor(self.h,device="cuda")
        self.start=[torch.as_tensor(z[:-1],device="cuda") for z in (t.x,t.y)]
        self.labels=self.meta[:,5]
        print("PAIR",json.dumps(self.info),flush=True)

    def sample(self,g):
        ids=np.concatenate([g.choice(a,k) for a,k in zip(self.train,(6,5,10)) if len(a)])
        n=len(ids)
        # A pair's first disagreement is always used, including the case
        # where declining the new plan was correct. Subsample long suffixes
        # uniformly rather than giving them larger votes by action count.
        def sample_pair(a):
            if len(a)<=5:return a
            return np.r_[a[0],g.choice(a[1:],4,replace=False)]
        seq=[sample_pair(side[i]) for side in (self.positive,self.negative) for i in ids]
        sizes=np.array([len(a) for a in seq],dtype=np.int64)
        extra=g.choice(self.resident,112)
        return np.concatenate([*seq,extra]),sizes,self.pairs[ids,3:5]

def logits(net,s,ids):
    b=s.menu(ids)
    pred=s.forward(net,b);orig=b[-3]
    new=pred.log_softmax(1);old=orig.log_softmax(1)
    pick=b[-1]
    j=torch.arange(len(ids),device="cuda")
    dr=(new[j,pick]-old[j,pick]).clamp(-9,9)
    kl=(old.exp()*(old-new)).sum(1)
    return pred,orig,dr,kl

def loss(net,s,rng):
    ids,sizes,pairs=s.sample(rng)
    n=len(pairs)
    pred,orig,gain,kl=logits(net,s,ids)
    ix=torch.as_tensor(np.repeat(np.arange(2*n),sizes),device="cuda")
    avg=gain.new_zeros(2*n)
    avg.scatter_add_(0,ix,gain[:len(ix)])
    avg=avg/torch.as_tensor(sizes,device="cuda")
    # Contrast the *change*, not the old confidence imbalance.
    relative=F.softplus(.15-(avg[:n]-avg[n:])).mean()
    beg=torch.as_tensor(np.r_[0,sizes.cumsum()[:-1]][:n],device="cuda")
    best,other=torch.as_tensor(pairs,device="cuda").T
    first=pred[beg,best]-pred[beg,other]
    direct=F.softplus(.1-first).mean()
    # One floor at the common split and behavior regularization everywhere.
    selected=F.cross_entropy(pred[beg],best)
    return .4*relative+.4*direct+.15*selected+.20*kl[:len(ix)].mean()+2.0*kl[len(ix):].mean()

@torch.no_grad()
def metrics(net,s):
    ix=np.flatnonzero(s.valid)
    if len(ix)==0:return {}
    out={};margin=[];tags=[]
    for start in range(0,len(ix),160):
        rows=s.pairs[ix[start:start+160]]
        pred,orig,_,_=logits(net,s,rows[:,2])
        tag=torch.tensor(rows[:,3:5],device="cuda");tags.extend(rows[:,1].tolist())
        jj=torch.arange(len(rows),device="cuda")
        margin.append(torch.stack([z[jj,tag[:,0]]-z[jj,tag[:,1]] for z in (orig,pred)],1).cpu().numpy())
    diff=np.concatenate(margin)
    for k,name in ((1,"bundle"),(2,"release"),(4,"finish")):
        d=diff[np.array(tags)==k]
        if len(d):out[name]=dict(n=len(d),preferred=(d>0).sum(0).tolist(),loss=np.logaddexp(0,-d).mean(0).tolist())
    return out

def train(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    torch.backends.cuda.matmul.allow_tf32=True
    net,meta=load_v8_checkpoint(c.actor,"cuda")
    if meta["mentor_base"]!=sha(c.init):raise ValueError("base")
    net.eval().requires_grad_(False)
    net.interaction.requires_grad_(True)
    net.opening_query[-1].requires_grad_(True)
    params=[q for q in net.parameters() if q.requires_grad]
    opt=torch.optim.AdamW(params,lr=c.rate,weight_decay=.02)
    streams=[Pairs(d,c) for d in c.inputs]
    if min(sum(len(g) for g in s.train) for s in streams)<24:raise ValueError("insufficient observed contrasts")
    gen=np.random.default_rng(c.seed)
    for i in range(1,c.steps+1):
        s=streams[(i-1)%len(streams)]
        opt.zero_grad(set_to_none=True)
        value=loss(net,s,gen)
        value.backward()
        torch.nn.utils.clip_grad_norm_(params,.6,error_if_nonfinite=True)
        opt.step()
        if i%40==0 or i==c.steps:
            save(c.job/"public.json",dict(phase="train",generation=3,roots=i,requested=c.steps,batches=i,loss=float(value.detach())))
    held=[metrics(net,s) for s in streams]
    record=dict(mentor_generation=3,mentor_parent=sha(c.actor),mentor_source=sha(__file__),
      mentor_steps=c.steps,mentor_role="realized whole-branch preference transfer",
      mentor_data=[s.info["source"] for s in streams])
    file=c.out/"counterfactual.pt"
    save_v8_checkpoint(file,net,opt,{**meta,**record})
    save(c.out/"summary.json",dict(**record,sha=sha(file),credit=sha(Path(__file__).with_name("bundle_credit.py")),
      split="train",rate=c.rate,seed=c.seed,streams=[s.info for s in streams],held=held))
    save(c.job/"public.json",dict(phase="done",generation=3,roots=i,requested=c.steps,batches=i,snapshots=1))
    print("TRANSFER",held,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("job","out","init","actor"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--inputs",nargs="+",type=Path,required=True)
    p.add_argument("--seed",required=True,type=int)
    p.add_argument("--steps",type=int,default=415)
    p.add_argument("--rate",type=float,default=8e-5)
    train(p.parse_args())

