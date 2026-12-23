"""Focused repair of the existing, deployable V9 action head.

Action vectors are cached, never stored. The input is exactly the live
score_head's input, not a side model. No update touches an unseen split.
Each training parent contributes a bounded set of menus and one max-regret
term. Neutral, harmful and natural examples protect the greedy ordering.
"""
from collections import defaultdict,Counter
from dataclasses import dataclass
import hashlib
import math
import torch
from .wave_client import collate_samples_to_batch
from . import resource_guard


def reserve(family,parent):
    return int.from_bytes(hashlib.sha256(f"{family}/{parent}/cut".encode()).digest()[:4],"big")%5==0


def select(samples,labels):
    """All signed targets, one pre/post menu from each parent as trust controls."""
    ctl=defaultdict(list);pairs=[];covered=set()
    for s in samples:
        if not s.training_eligible:raise ValueError("reserved row")
        row=s.visible_row;p=s.parent_id
        if s.is_handoff and row in labels:
            i,owner,depth,n,sign=labels[row]
            if owner!=p or row in covered or not 0<=i<len(s.legal):raise ValueError("orphan label")
            pairs.append((s,i,depth,n,sign));covered.add(row)
        elif len(s.legal)>1 and s.is_natural_student:
            ctl[p].append(s)
    if set(labels)!=covered:raise ValueError("lost intervention")
    for pool in ctl.values():
        for i in dict.fromkeys([0,len(pool)-1]):
            s=pool[i]
            pairs.append((s,int(s.old_logits.argmax()),-1,0,0.))
    return sorted(pairs,key=lambda r:len(r[0].legal))


@torch.no_grad()
def cache(model,graph,dev,family,samples,labels):
    model.eval();model.invalidate_rule_cache()
    captured=[];rows=[];chunks=[];features=[];peak=0.
    def observe(_,args):
        captured.append(args[0].detach())
    def flush():
        nonlocal peak
        resource_guard.poll();captured.clear()
        current=[t[0]for t in chunks]
        pack=collate_samples_to_batch(current,device=dev,spec=model.spec)
        score=model(graph,pack,use_rule_cache=True)["logits"]
        vector=torch.cat(captured,1)
        if vector.shape[:2]!=pack.legal_valid.shape:raise ValueError("truncated menu")
        mask=pack.legal_valid
        err=(score[mask].float()-pack.old_logits[mask].float()).abs().max()
        peak=max(peak,float(err))
        if not math.isfinite(float(err)) or float(err)>.001:raise ValueError("wrong replay actor")
        features.append(vector[mask].float().contiguous())
        for s,i,depth,n,sign in chunks:
            rows.append(((family,int(s.parent_id)),int(s.visible_row),int(i),int(depth),int(n),
                    float(sign),len(s.legal),int(s.old_logits.argmax()),int(s.turn)))
        chunks.clear()
    hook=model.action_scorer.score_head.register_forward_pre_hook(observe)
    try:
        for t in select(samples,labels):
            if chunks and (len(chunks)>=48 or (len(chunks)+1)*len(t[0].legal)>8192):flush()
            chunks.append(t)
        if chunks:flush()
    finally:
        hook.remove();model.invalidate_rule_cache()
    packed=torch.cat(features)
    if sum(r[6]for r in rows)!=len(packed):raise ValueError("menu length")
    return rows,packed,peak


def scores(head,x,cap):
    y=head(x).flatten().float()
    return cap*torch.tanh(y/cap) if cap>0 else y


@dataclass
class Menus:
    table:list
    features:torch.Tensor
    def __post_init__(self):
        f=self.features;dev=f.device
        if not self.table or len(f)!=sum(r[6]for r in self.table):raise ValueError("feature sizes")
        self.groups={};seen=Counter()
        index=[];counts={};keep=[];gain=[];signed=[]
        for p,row,i,depth,n,score,width,old,t in self.table:
            if not 0<=i<width or width<2 or not 0<=old<width:raise ValueError("illegal action")
            if depth>=0:
                g=self.groups.setdefault(p,len(self.groups));seen[p]+=1
                if counts.setdefault(p,n)!=n or not 0<score<=1 or depth>n:raise ValueError("broken path")
                if seen[p]==1:gain.append(score)
                index.append(g);signed.append(True)
            else:signed.append(False)
            keep.append(i==old)
        if not self.groups or dict(seen)!=counts:raise ValueError("missing members")
        def vec(v):return torch.tensor(v,device=dev)
        self.w=vec([r[6]for r in self.table])
        off=self.w.cumsum(0)-self.w
        self.a=vec([r[2]for r in self.table])+off
        self.b=vec([r[7]for r in self.table])+off
        self.row=torch.arange(len(self.table),device=dev).repeat_interleave(self.w,output_size=len(f))
        self.signed=vec(signed);self.keep=vec(keep)
        self.other=torch.arange(len(f),device=dev)!=self.a[self.row]
        self.ix=vec(index);self.gain=vec(gain)
        self.count=vec(list(counts.values()))
        if not (self.keep.any() and (~self.keep).any()):raise ValueError("one-sided menus")

    def gap(self,z):
        rivals=z.new_full((len(self.table),),-torch.inf)
        rivals.scatter_reduce_(0,self.row,z.masked_fill(~self.other,-torch.inf),"amax",include_self=True)
        return z[self.a]-rivals

    def cost(self,z):
        diff=self.gap(z)
        change=(z-self.init)
        spread=change-change[self.b][self.row]
        # Preserve real top-one, not a probability diluted by 255 near-duplicates.
        harm=(self.floor-diff).relu()[self.keep]
        trust=harm.mean()+.1*spread.square().mean()
        # A five-step rescue and a one-step rescue each get one vote.
        pen=(.05-diff[self.signed]).relu()
        smooth=torch.nn.functional.smooth_l1_loss(pen,torch.zeros_like(pen),beta=.05,reduction="none")
        peaks=self.gain.new_zeros(self.gain.shape).scatter_reduce(0,self.ix,smooth,"amax",include_self=False)
        means=self.gain.new_zeros(self.gain.shape).scatter_add(0,self.ix,smooth)/self.count
        return ((.70*peaks+.30*means)*self.gain).mean()+4.*trust

    @torch.no_grad()
    def init_from(self,head,cap):
        self.init=scores(head,self.features,cap)
        self.floor=self.gap(self.init).clamp(0.,.025)
        if not self.init.isfinite().all() or (self.gap(self.init)[~self.keep]>1e-4).any():
            raise ValueError("cached score mismatch")

    @torch.no_grad()
    def report(self,head,cap):
        q=scores(head,self.features,cap)
        if not q.isfinite().all():raise ValueError("nonfinite policy")
        offset=0;res=Counter();by=defaultdict(list)
        v=q.cpu();prior=self.init.cpu()
        for p,row,i,depth,n,score,width,b,t in self.table:
            sl=slice(offset,offset+width);offset+=width
            choice=int(v[sl].argmax())
            drift=int(prior[sl].argmax())!=choice
            if depth<0:
                res["natural"]+=1;res["drift"]+=drift
            else:
                by[p].append((depth,n,i==choice,i!=b,t,choice==b))
        for seq in by.values():
            k=seq[0][0];ok=all(z[2]for z in seq)
            if not k:
                res["defence"]+=1;res["lost"]+=int(not ok)
                continue
            res["rescue"]+=1;res["chain"]+=ok
            edits=[x for x in seq if x[3]]
            if len(edits)!=k:raise ValueError("incomplete path")
            res["edits"]+=k;res["adopted"]+=sum(x[2]for x in edits)
            res["multi"]+=int(k>1);res["all_multi"]+=int(ok and k>1)
            res["cross"]+=int(len(set(x[4]for x in edits))>1)
            res["all_cross"]+=int(ok and len(set(x[4]for x in edits))>1)
        return dict(res)


def partition(rows,features):
    ix=defaultdict(list);parts=defaultdict(list);s=0
    for r in rows:
        check=reserve(*r[0]);n=r[6]
        ix[check].append(r);parts[check].append(features[s:s+n]);s+=n
    if s!=len(features):raise ValueError("row mismatch")
    return tuple(Menus(ix[k],torch.cat(parts[k]))for k in (False,True))


def fit(original,optimizer,training,holdout,steps=96,lr=.00018):
    head=original.action_scorer.score_head;cap=original.action_scorer.softcap
    training.init_from(head,cap);holdout.init_from(head,cap)
    original.eval().requires_grad_(False);head.requires_grad_(True)
    # Existing parameter ids and optimizer groups are kept; only the five
    # ordinary head tensors get gradients or advance their counters.
    for group in optimizer.param_groups:group["lr"]=lr
    curve=[];active=list(head.parameters())
    for t in range(steps):
        if t%10==0:resource_guard.poll()
        optimizer.zero_grad(set_to_none=True)
        z=scores(head,training.features,cap)
        obj=training.cost(z);obj.backward()
        norm=torch.nn.utils.clip_grad_norm_(active,1.)
        if not bool(torch.isfinite(obj)&torch.isfinite(norm)):raise ValueError("invalid gradient")
        optimizer.step()
        if t==0 or (t+1)%24==0:curve.append([t+1,float(obj.detach()),training.report(head,cap)])
    optimizer.zero_grad(set_to_none=True)
    return dict(steps=steps,gen_lr=lr,skipped_nonfinite=0,tensors=len(active),curve=curve,
                trained=training.report(head,cap),untouched=holdout.report(head,cap))
