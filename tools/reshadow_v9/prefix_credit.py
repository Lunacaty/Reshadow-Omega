"""End-to-end exit margin, computed only on locked training data.

We do not pick the most flattering exit. The terminal contrast signs a
chain only if the unmodified and full branches differed. For a positive
chain we choose the shortest *observed* successful prefix and the actual
exit from that prefix. For a harmful chain we defend the original first
decision. The loss is led by the weakest required choice in each chain.
No execution-time model, memory, rule or controller is added.
"""
from collections import defaultdict,Counter
import math
import numpy as np
import torch
from .wave_client import collate_samples_to_batch


def _signature(s,i):
    lo,hi=s.material_ptr[i:i+2]
    return (s.legal[i].tobytes(),int(s.subject[i]),int(s.target[i]),int(s.action_rule[i]),
            int(s.product_rule[i]),s.material_idx[lo:hi].tobytes())


def targets(samples):
    roots=defaultdict(list)
    counts=Counter()
    labels={}
    for row in samples:
        if not row.training_eligible:raise ValueError("reserved example")
        if row.is_handoff:roots[row.parent_id].append(row)
    for p,seq in roots.items():
        counts["asked"]+=len(seq)
        if any(not math.isfinite(s.za+s.zb)for s in seq):
            counts["missing"]+=1;continue
        if any(a.za!=b.zb or b.k<=a.k for a,b in zip(seq,seq[1:])):
            raise ValueError("not a contiguous exit chain")
        dx=seq[-1].za-seq[0].zb
        if dx==0:
            counts["flat"]+=1;continue
        depth=next(i+1 for i,s in enumerate(seq)if s.za>=seq[-1].za) if dx>0 else 0
        ends=seq[:depth+1]
        picks=[s.a if i<depth else s.b for i,s in enumerate(ends)]
        if any(s.a==s.b or s.b!=int(s.old_logits.argmax()) or len(s.legal)<2 for s in ends):
            raise ValueError("not a genuine disagreement")
        # A legal menu can contain aliased rows. No invented ordering among
        # equivalent buttons: reject ambiguous chains instead of rewarding a slot.
        if any(sum(_signature(s,j)==_signature(s,i)for j in range(len(s.legal)))!=1
               for s,i in zip(ends,picks)):
            counts["aliased"]+=1;continue
        counts["defend" if dx<0 else "improve"]+=1
        counts["multiple"]+=int(depth>1)
        counts["cross"]+=int(depth>1 and ends[depth-1].turn>ends[0].turn)
        counts["exit"]+=int(0<depth<len(seq))
        for s,i in zip(ends,picks):
            if s.visible_row in labels:raise ValueError("duplicate row")
            labels[s.visible_row]=(i,p,depth,len(ends),abs(dx))
    if not counts["improve"] or not counts["defend"]:raise ValueError("one-sided support")
    return labels,dict(counts)


class Prefix:
    """No new weights: scores must beat the *entire* legal menu, not just b."""
    def __init__(self,labels,strength=.35):
        self.labels=labels;self.strength=strength;self.n=self.steps=0
        self.active=False;self.total=0.

    def loss(self,out,sub):
        logits=out["logits"].float()
        use=[i for i,s in enumerate(sub)if s.is_handoff and s.visible_row in self.labels]
        self.active=bool(use)
        if not use:return logits.new_zeros(())
        by=defaultdict(list);wanted=[];scales={}
        for j,i in enumerate(use):
            s=sub[i]
            a,p,depth,n,sign=self.labels[s.visible_row]
            if p!=s.parent_id or not 0<=a<len(s.legal):raise ValueError("foreign action")
            by[p].append(j);wanted.append(a);scales[p]=(n,sign)
        if any(len(rows)!=scales[p][0] for p,rows in by.items()):
            raise ValueError("partial chain in batch")
        z=logits[use];dev=z.device
        a=torch.tensor(wanted,device=dev,dtype=torch.long)
        cols=torch.arange(z.shape[1],device=dev)
        bound=torch.tensor([len(sub[i].legal)for i in use],device=dev)[:,None]
        top=z.masked_fill((cols==a[:,None])|(cols>=bound),-torch.inf).amax(1)
        margins=z.gather(1,a[:,None]).squeeze(1)-top
        deficit=(.075-margins).clamp_min(0.)
        penalty=torch.nn.functional.smooth_l1_loss(deficit,torch.zeros_like(deficit),beta=.075,reduction="none")
        # Only the parent is a sampling unit. A five-step rescue does not
        # count five times as much as an equally good one-step rescue.
        ix=torch.tensor([j for rows in by.values()for j in rows],device=dev)
        group=torch.tensor([x for x,rows in enumerate(by.values()) for _ in rows],device=dev)
        size,scale=torch.tensor(list(scales.values()),device=dev,dtype=torch.float32).unbind(1)
        v=penalty[ix]
        zero=v.new_zeros(len(by))
        means=zero.scatter_add(0,group,v)/size
        peaks=zero.scatter_reduce(0,group,v,"amax",include_self=False)
        loss=((.7*peaks+.3*means)*scale).mean()
        self.total+=float(loss.detach());self.n+=len(use)
        return loss*self.strength

    def clip_ok(self):return True

    def step(self):self.steps+=int(self.active)


@torch.inference_mode()
def diagnose(model,graph,dev,samples,labels):
    """On-menu recall at labelled rows, never presented as free-play wins."""
    selected=[s for s in samples if s.is_handoff and s.visible_row in labels]
    selected.sort(key=lambda s:len(s.legal))
    counters=Counter()
    totals=defaultdict(list)
    track=[];width=0
    def probe(rows):
        x=collate_samples_to_batch(rows,device=dev,spec=model.spec)
        logits=model(graph,x,use_rule_cache=True)["logits"].float().cpu().numpy()
        for v,s in zip(logits,rows,strict=True):
            i,p,depth,n,_=labels[s.visible_row]
            v=v[:len(s.legal)]
            if not np.isfinite(v).all():raise ValueError("nonfinite logits")
            old=s.old_logits
            gap=lambda z:float(z[i]-np.max(np.delete(z,i)))
            totals[(p,depth,n)].append((int(v.argmax())==i,gap(v)-gap(old),s.turn,s.k,i==s.a))
    for s in selected:
        width=max(width,len(s.legal))
        if track and (len(track)>=32 or (1+len(track))*width>8192):
            probe(track);track=[];width=len(s.legal)
        track.append(s)
    if track:probe(track)
    move=[]
    for (_,depth,n),x in totals.items():
        if len(x)!=n:raise ValueError("missing recall")
        enough=all(t[0]for t in x)
        counters["rescue" if depth else "defence"]+=1
        counters["all_rescue" if depth else "kept_defence"]+=int(enough)
        if not depth:continue
        edits=[v for v in x if v[4]]
        if len(edits)!=depth:raise ValueError("unmatched positive choices")
        counters["edits"]+=len(edits)
        counters["adopted"]+=sum(t[0]for t in edits)
        counters["all_multi"]+=int(enough and depth>1)
        counters["all_cross"]+=int(enough and len(set(t[2]for t in edits))>1)
        move.extend(t[1]for t in edits)
    return {**counters,"median_shift":float(np.median(move))}
