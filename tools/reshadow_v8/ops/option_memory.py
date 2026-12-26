"""Causal option memory for engine-generated legal play.

The recurrent G81 observation context does not depend on which legal action
won the last menu. Add a second timeline of public actions actually taken.
Its state is computed without reading a projected rollout, assistant,
counterfactual program, actor/deck identifier, or any game outcome at play.
A hindsight target predicts what types of decisions follow and *when*;
it is never an input. The move head may also choose to keep the anchor.
"""
from pathlib import Path
import argparse, json
import torch
from torch import nn
from torch.nn import functional as F
import numpy as np
from mentor_actor import Live
from wave import save,sha
DEPTH=12
VERSION="public-option-history-v1"

def block(n,d,last=None):
    return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,last or d))

class OptionMemory(nn.Module):
    def __init__(self,ctx,d=96):
        super().__init__()
        self.scene=block(16+ctx,d)
        self.obj=block(52,d)
        self.menu=block(172+3,d)
        self.event=block(172+16+2,d)
        self.recall=nn.Linear(d,d)
        self.role=nn.Embedding(DEPTH+1,d)
        self.meet=block(d*4,d)
        self.candidate=block(d*6,d)
        self.selection=nn.Linear(d,1)
        self.confirm=block(4*d,d,1)
        self.continuation=block(2*d,d,4)
        self.hindsight=block(d*2,d,22)
        self.reach=block(d*2,d,1)
        self.scale=d**-.5

    def forward(self,ctx,acts,pad,g,x,empty,anchor,base,past,remember=True):
        n,a,_=acts.shape
        state=self.scene(torch.cat((ctx,g),1))
        history=past[:,:,:-1]
        present=past[:,:,-1]>0
        age=g[:,0,None]-history[:,:,0]
        z=self.event(torch.cat((history,age[:,:,None],(age.abs()<.03).float()[:,:,None]),-1))
        pos=torch.arange(DEPTH,device=g.device)
        z=(z+self.role(pos))*present[:,:,None]
        memory=((self.recall(state)[:,None]*z).sum(2)*self.scale).masked_fill(~present,-1.e4)
        previous=(torch.softmax(memory,1)[:,:,None]*z).sum(1)
        if not remember:previous=torch.zeros_like(previous)
        # All candidate scores interact with the set of currently visible
        # resources and actual previous acts, not just the first menu rank.
        slots=self.obj(x)
        pool=(slots*(~empty)[:,:,None]).sum(1)/(1+(~empty).sum(1))[:,None].sqrt()
        row=torch.arange(n,device=g.device)
        isbase=F.one_hot(base,a).bool()
        margin=(anchor-anchor[row,base,None]).clamp(-20,20)
        p=anchor.masked_fill(pad,-1.e4).softmax(1)
        u=self.menu(torch.cat((acts,torch.stack((margin/5,isbase.float(),p),2)),2))
        ref=u[row,base]
        core=self.meet(torch.cat((state,previous,pool,ref),1))
        query=(u@slots.transpose(1,2))*self.scale
        attended=query.masked_fill(empty[:,None,:],-1.e4).softmax(2)@slots.masked_fill(empty[:,:,None],0.)
        choose=self.candidate(torch.cat((u,u-ref[:,None],u*core[:,None],attended,
                                         previous[:,None].expand_as(u),core[:,None].expand_as(u)),2))
        score=self.selection(choose).squeeze(-1).masked_fill(pad|isbase,-1.e4)
        candidate=(score.softmax(1)[:,:,None]*choose).sum(1)
        carry=torch.cat((core,candidate),1)
        gate=self.confirm(torch.cat((carry,ref,candidate*previous),1)).squeeze(1)
        return score,gate,self.continuation(carry),self.hindsight(carry),self.reach(carry).squeeze(1)

class Data(Live):
    def __init__(self,path,init,seed):
        super().__init__(path,init,seed)
        if self.cfg.get("apprentice") or self.cfg.get("solver"):
            raise ValueError("the first policy transfer uses an unaided common anchor")
        # Use the old, supported controller for both comparison and non-
        # comparison datasets. Do not duplicate matched observations.
        if self.cfg["compare"]:
            with np.load(path/"playbook.npz",allow_pickle=False) as a:
                self.teacher=np.isin(self.h[:,0],a["control"])
        games=self.h[:,0];before=self.start[1]+self.labels
        act=self.src["y"][before]
        self.events=torch.cat((self.src["g"],act,torch.ones_like(act[:,:1])),1)
        self.events=torch.cat((self.events.new_zeros(1,self.events.shape[1]),self.events),0)
        order=np.argsort(games,kind="stable")
        index=np.empty_like(order);index[order]=np.arange(len(order))
        hist=index[:,None]-np.arange(DEPTH,0,-1)[None]
        prev=order[hist.clip(0)]
        self.recall=torch.as_tensor(np.where((hist>=0)&(games[prev]==games[:,None]),prev+1,0),device="cuda")
        # Describe all own choices up to two turns later, split by time.
        # This is self-supervision of future policy, not a game reward.
        kinds=act[:,:8].cpu().numpy()
        markers=self.h[:,1]
        q=np.zeros((len(games),22),dtype=np.float32)
        runs=np.split(order,np.flatnonzero(np.diff(games[order]))+1)
        for ids in runs:
            turns=markers[ids]
            if (np.diff(turns)<0).any():raise ValueError("reordered history")
            # One row per genuine legal decision; no post-game log is read.
            v=np.concatenate((kinds[ids],np.ones((len(ids),1)),self.edited[ids,None],
                              (self.h[ids,7]>0)[:,None]),1)
            prefix=np.vstack((np.zeros(v.shape[1]),v.cumsum(0)))
            now=np.searchsorted(turns,turns,side="right")
            later=np.searchsorted(turns,turns+2,side="right")
            q[ids,:11]=prefix[now]-prefix[1:]
            q[ids,11:]=prefix[later]-prefix[now]
        self.future=torch.as_tensor(np.arcsinh(q),device="cuda")
        self.success=self.edited&(self.result==1)
        self.phase=np.where(self.h[:,7]!=0,np.where(self.edited,2,1),np.where(self.h[:,8]!=0,3,0))
        self.flags=torch.as_tensor(self.phase,device="cuda")
        self.good=torch.as_tensor(self.success,device="cuda")
        self.win=torch.as_tensor((self.result+1)/2,dtype=torch.float,device="cuda")
        self.train=self.teacher&~self.valid
        self.reasons=[np.flatnonzero(x&self.train) for x in (self.success,self.success&(self.delta>0),
                self.came&~self.success,~self.came)]
        self.train_rows=[i for i in runs if self.train[i[0]] and (self.success[i]&(self.delta[i]>0)).any()]

    def batch(self,rng):
        ss=[rng.choice(g,k,replace=True) for g,k in zip(self.reasons,(20,10,29,64)) if len(g)]
        if self.train_rows:
            # Ensure a successful plan's actual predecessor states are seen.
            seq=self.train_rows[int(rng.integers(len(self.train_rows)))]
            ss.append(seq[:72])
        ids=np.concatenate(ss)
        return ids, self.menu(ids)

    def past(self,ids):return self.events[self.recall[ids]].float()


def objective(net,s,ids,batch):
    target=batch[-1]
    scores,gate,phase,after,value=net(*batch[:-1],s.past(ids))
    pos=s.good[ids]
    # Separate the choice *to* intervene and the choice of an alternative.
    # The previous implementation paid the loss on logits of both actions
    # even when the planner intended to leave the policy alone.
    opt=(F.cross_entropy(scores,target,reduction="none")*pos.float()).sum()/pos.sum().clamp_min(1)
    decision=F.binary_cross_entropy_with_logits(gate,pos.float())
    future=F.smooth_l1_loss(after,s.future[ids])
    outcome=F.binary_cross_entropy_with_logits(value,s.win[ids])
    return decision+.65*opt+.12*F.cross_entropy(phase,s.flags[ids])+.25*future+.10*outcome


@torch.no_grad()
def behavior(net,streams):
    all_data=[]
    for source in streams:
        ids=np.flatnonzero(source.valid&source.teacher)
        ids=ids[np.argsort(source.h[ids,3])]
        rows=[]
        for j in range(0,len(ids),256):
            r=ids[j:j+256]
            batch=source.menu(r)
            full=net(*batch[:-1],source.past(r),True)
            erased=net(*batch[:-1],source.past(r),False)
            a=full[0].argmax(1);b=erased[0].argmax(1)
            rows.append(np.stack((full[1].cpu().numpy(),a.cpu().numpy(),erased[1].cpu().numpy(),
                  b.cpu().numpy(),source.success[r].astype(np.float32),source.target[r],
                  (source.gid[r]+source.cfg["seed"])%2,source.conditional[r],source.delta[r]),1))
        all_data.append(np.concatenate(rows))
    data=np.concatenate(all_data)
    def choose(z,offset):
        z=z[np.argsort(-z[:,offset])]
        right=(z[:,4]==1)&(z[:,offset+1]==z[:,5])
        f1=2*right.cumsum()/(np.arange(len(z))+1+z[:,4].sum())
        return float(z[np.argmax(f1),offset])
    def grade(z,offset,threshold):
        touched=z[:,offset]>=threshold
        pos=z[:,4]==1
        right=pos&(z[:,offset+1]==z[:,5])&touched
        out=dict(rows=len(z),changed=int(touched.sum()),successes=int(pos.sum()),matched=int(right.sum()),
         precision=float(right.sum()/max(1,touched.sum())),recall=float(right.sum()/max(1,pos.sum())),
         f1=float(2*right.sum()/max(1,touched.sum()+pos.sum())))
        for key,on in (("later",z[:,7]==1),("gain",z[:,8]>0)):
            out[key]=[int((right&on).sum()),int((on&pos).sum())]
        return out
    select=data[data[:,6]==0];judge=data[data[:,6]==1]
    limit=choose(select,0);no=choose(select,2)
    return dict(threshold=limit,no_memory_threshold=no,fitting=grade(select,0,limit),
                selected=grade(judge,0,limit),no_memory=grade(judge,2,no))

def train(c):
    c.out.mkdir()
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32=True
    rng=np.random.default_rng(c.seed)
    data=[Data(r,c.init,c.seed) for r in c.inputs]
    if len(set(x.cfg["seed"] for x in data))<len(data):raise ValueError("duplicate streams")
    context=data[0].src["a"].shape[1]
    net=OptionMemory(context,c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=c.rate,weight_decay=.025)
    for i in range(1,c.steps+1):
        s=data[(i-1)%len(data)]
        ids,x=s.batch(rng)
        loss=objective(net,s,ids,x)
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if i%40==0 or i==c.steps:
            save(c.job/"public.json",dict(phase="train",generation=1,steps=i,batches=i,requested=c.steps,roots=i,
                   loss=float(loss.detach())))
        if i%250==0:print("OPT",i,float(loss),flush=True)
    net.eval()
    stats=behavior(net,data)
    meta=dict(kind=VERSION,source=sha(__file__),loader=sha(Path(__file__).with_name("mentor_actor.py")),
      init=sha(c.init),width=c.width,context=context,seed=c.seed,updates=c.steps,stats=stats,
      corpus=[dict(seed=x.cfg["seed"],file=x.receipt,train=int(x.train.sum()),rescues=len(x.train_rows),
                   winning_changes=int((x.success&x.train).sum())) for x in data])
    temp=c.out/"options.working"
    torch.save(dict(**meta,state=net.state_dict(),optimizer=opt.state_dict()),temp)
    temp.replace(c.out/"options.pt")
    save(c.out/"summary.json",dict(**meta,weight=sha(c.out/"options.pt")))
    save(c.job/"public.json",dict(phase="done",generation=1,snapshots=1,steps=i,requested=c.steps,roots=i))
    print("TRANSFER",json.dumps(stats),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("init","job","out"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--inputs",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--rate",type=float,default=.00035)
    p.add_argument("--width",type=int,default=96)
    p.add_argument("--steps",type=int,default=1900)
    train(p.parse_args())

