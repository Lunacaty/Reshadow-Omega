"""Transfer complete self-play option motifs, not human or deck-specific templates.

For each actually won training branch, retain the public *differences* from
the reference. Index the resulting sequences by their first decision.
A new donor is sampled once at an observed similar menu. Follow subsequent
departures relative to the actual clock, never imitating absolute slots.
A motif is only a proposal; it never supplies a target payoff.
"""
import argparse,gzip,json
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from wave import sha,save
from frontier import collect,parser
from temporal_options import load_continuation,advance_history


def describe(v):
    # Discard pointer slots/hashes. Query by effects, action role, treatment
    # of source, target and materials. Nothing identifies a construction.
    return F.normalize(torch.cat((2*v[...,:8],v[...,8:12],v[...,15:33],
               v[...,36:68],v[...,68:84],v[...,120:136],v[...,172:]),-1),dim=-1)


def library(path,actor,device):
    cfg=json.loads((path/"protocol.json").read_text())
    s=json.loads((path/"summary.json").read_text())
    if cfg["split"]!="train" or not cfg["extended"] or not cfg["shared_search"] or cfg["actor"]!=actor:
        raise ValueError("incompatible motif archive")
    if sha(path/"actions.npy.gz")!=s["archive"] or sha(path/"returns.npz")!=s["returns"]:
        raise ValueError("corrupt archive")
    with np.load(path/"returns.npz",allow_pickle=False) as f:
        eligible=f["valid"] & f["retain"] & (f["score"]==1)
        rescued=f["score"][:,0]<0
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x,a,xe,ae=(np.load(f,allow_pickle=False) for _ in range(6))
    if not (len(h)==s["saved_rows"] and h.shape[1]==8 and len(a)==len(ae)==h[:,3].sum()):
        raise ValueError("motif menu")
    del x,xe
    n,b=eligible.shape
    seqs={}
    order=np.argsort(h[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    for gid in np.flatnonzero(eligible.ravel()):
        if gid%b==0:continue
        ids=order[cuts[gid]:cuts[gid+1]]
        take=ids[(h[ids,5]!=h[ids,6]) & (h[ids,5]!=h[ids,7])]
        if not len(take):continue
        # Siblings sharing the same sequence do not cast repeated votes.
        seqs.setdefault((gid//b,h[take,4:6].tobytes()),(take[:48],bool(rescued[gid//b])))
    if not seqs:raise ValueError("empty library")
    tid=np.concatenate([u for u,r in seqs.values()])
    pos=(h[:,3].cumsum()-h[:,3])[tid]
    def convert(v):return torch.as_tensor(v,dtype=torch.float32,device=device)
    def block(idx):
        return describe(convert(np.concatenate((a[idx],ae[idx]),1)))
    old=block(pos+h[tid,7]);new=block(pos+h[tid,5])
    state=convert(g[tid,:15])
    turns=convert(h[tid,4])
    buf=torch.zeros((len(seqs),48,2*old.shape[1]+16),device=device)
    lengths=torch.tensor([len(v[0]) for v in seqs.values()],device=device)
    idx=torch.arange(48,device=device)[None]<lengths[:,None]
    buf[idx]=torch.cat((turns[:,None],state,old,new),-1)
    return buf,lengths,torch.tensor([v[1] for v in seqs.values()],device=device)


class MotifActor:
    extended=True
    shared_search=True
    def __init__(self,args):
        self.args=args
        self.net,self.spec=load_continuation(args.options,"cuda")
        if sha(args.init)!=self.spec["reference"]:raise ValueError("wrong reference")
        bank=[library(p,self.spec["reference"],"cuda") for p in args.sources]
        self.book,self.lengths,self.rescues=[torch.cat(v) for v in zip(*bank)]
        self.margin=torch.tensor(self.spec["calibration"]["threshold"],device="cuda")
        print("LIBRARY",len(self.lengths),int(self.rescues.sum()),int(self.lengths.sum()),flush=True)

    def guide(self,d):
        a=self.args;n=a.roots*a.branches
        # Cover both seats of every eligible grid cell over two blocks.
        rng=np.random.default_rng(a.seed+71513)
        coin=rng.permutation(272)%2
        d["seat"]=((coin[np.arange(a.roots)%272]+np.arange(a.roots)//272)%2).tolist()
        self.g=torch.Generator(device="cuda").manual_seed(a.seed+8113129)
        self.focal=torch.as_tensor(d["seat"],device="cuda")
        self.history=torch.zeros(n,192,device="cuda")
        self.donor=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.time=torch.zeros(n,device="cuda")
        self.offset=torch.zeros(n,device="cuda",dtype=torch.long)
        self.start=torch.as_tensor(rng.integers(1,7,n),device="cuda")
        self.width=torch.arange(48,device="cuda")
        self.steps=0
        return np.stack((np.repeat(d["seat"],a.branches),np.full(n,a.start),
                          np.full(n,a.budget),np.full(n,255)),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        b=self.args.branches
        i=q[:,0].long(); arm=i%b
        own=q[:,1]==self.focal[i//b]
        eligible=own & (q[:,3]>1)
        h=self.history[i]
        act=torch.cat((legal,effects),2).half().float()
        hand=torch.cat((x,entities),2).half().float()
        state=g.half().float()
        z=self.net(state,hand,act,ep,pad,base,h)
        raw=(z-self.margin[None,:,None]).amax(1).scatter(1,base[:,None],0.)
        live=raw.masked_fill(pad,-1e4).argmax(1)
        rows=torch.arange(len(g),device=g.device)
        y=describe(act)
        prior=y[rows,base]
        card=prior.shape[1]
        clock=q[:,4].float()
        def nearby(parts):
            return parts[...,16:16+card],parts[...,1:16],parts[...,16+card:]
        old,gs,new=nearby(self.book[:,0])
        # Avoid allowing any cue from an unseen real deck or rollout score.
        # Only stored training motifs and the *current* public state are read.
        similarity=prior@old.T
        dist=torch.cdist(g[:,:15],gs)
        near=similarity-.12*dist
        use_rescue=(arm==3)|(arm==5)|(arm==7)
        near=near.masked_fill(use_rescue[:,None]&~self.rescues[None],-1e4)
        best,idset=near.topk(min(10,len(self.lengths)),1)
        selected=(best+torch.randn(best.shape,generator=self.g,device=g.device)*.10).argmax(1)
        trial=idset[rows,selected]
        wait=self.donor[i]<0
        anchor=torch.where(wait,trial,self.donor[i])
        segment=self.book[anchor]
        old,gs,target=nearby(segment)
        age=torch.where(wait,torch.zeros_like(clock),clock-self.time[i])[:,None]
        progress=segment[:,:,0]-segment[:,0:1,0]
        ok=(self.width[None]>=self.offset[i,None])&(self.width[None]<self.lengths[anchor,None])
        start_ok=(self.width[None]==0)
        ok&=~wait[:,None]|start_ok
        # Match reference semantics and local horizon, not row numbers. A
        # gap in the present menu postpones the attempt instead of forcing it.
        sim=(old*prior[:,None]).sum(2)
        matched=sim-(age-progress).abs()*.09-.055*(gs-g[:,None,:15]).norm(dim=2)
        which=matched.masked_fill(~ok,-1e4).argmax(1)
        target=target[rows,which]
        action_score=(y*target[:,None]).sum(2).masked_fill(pad,-1e4)
        action_score.scatter_(1,base[:,None],-1e4)
        affinity,pick=action_score.max(1)
        strong=(arm==2)|(arm==3)
        free=(arm==6)|(arm==7)
        enough=torch.where(strong,.94,torch.where(free,.80,.875))
        ready=(clock>=self.start[i]) | ~wait
        accept=(eligible & (arm>=2) & ready & ok[rows,which] &
                (affinity>=enough) & (sim[rows,which]>=enough-.035) &
                ((age[:,0]-progress[rows,which]).abs()<=2) & (q[:,5]<0))
        fallback=torch.where((arm==1)|(arm==4)|(arm==5),live,base)
        choice=torch.where(accept,pick,fallback)
        self.donor[i]=torch.where(accept,anchor,self.donor[i])
        self.time[i]=torch.where(accept&wait,clock,self.time[i])
        self.offset[i]=torch.where(accept,which+1,self.offset[i])
        actual=torch.where(q[:,5]>=0,q[:,5].long(),choice)
        record=advance_history(h,state,act[rows,actual],act[rows,base])
        self.history[i]=torch.where(eligible[:,None],record,h)
        self.steps+=accept.sum()
        return choice


if __name__=="__main__":
    p=parser()
    p.add_argument("--options",type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--start",type=int,default=5)
    p.add_argument("--budget",type=int,default=12)
    c=p.parse_args()
    if c.branches!=8 or c.roots%544 or not 0<=c.budget<=128:raise ValueError("motif grid")
    policy=MotifActor(c)
    collect(c,policy)
    save(c.out/"motifs.json",dict(parent=sha(c.options),
        sources=[sha(p/"summary.json") for p in c.sources],
        library=len(policy.lengths),rescued=int(policy.rescues.sum()),edits=int(policy.steps),
        donors=int((policy.donor>=0).sum()),split="train",
        meaning="nearby successful intervention sequences; not the result of this game"))

