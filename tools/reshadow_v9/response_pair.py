"""Training-only consequence contrast for two actions at the identical visible root.

The actor is never given the future. This decoder asks what changes at the first
recorded own main decision of the next own turn. It stops at the NEXT intervention,
not the end of an assisted trajectory. No outcome or card-specific rule is used.
"""
from collections import Counter, defaultdict
import gzip
import json
import numpy as np
import torch
from torch import nn
from .paired_evidence import read_history
from .schema import V9FeatureSpec

# Units: 4 life, 1 EP, 2 cards or occupants, changes in available action families.
HUD = [1,2,3,4,6,7,11,12,13,14,15,16,35,36]
SCALE = np.asarray([5,5,5,5,3,3,4.5,4.5,2.5,2.5,20,20,3,3],dtype=np.float32)
WIDTH = len(HUD)+6+7


def describe(obs):
    g = obs["global_vec"]
    if g[80] != 1 or g[31] != 0:
        return None
    e = obs["entity"]
    own = e[:,7]>0
    hand = e[(e[:,0]==1)&own]
    bord = e[:,1]==1
    ally, foe = e[bord&own], e[bord&~own]
    def totals(x):
        return [x[:,16].sum()*2.5,x[:,18].sum()*2.5]
    families = (obs["legal"][:,:7]>0).any(0).astype(np.float32)
    out = np.concatenate((g[HUD]*SCALE,
        np.asarray([hand[:,13].sum()*2.,(hand[:,14]-hand[:,13]).sum()*5.,
            *totals(ally),*totals(foe)],dtype=np.float32),families))
    if out.shape!=(WIDTH,) or not np.isfinite(out).all():
        raise ValueError("bad future summary")
    return out


def contrast(s,following,frames):
    # Each role encodes a contiguous unassisted suffix. A's spine changes role
    # either at the next fork (take its b) or after the final teacher action.
    # The row AT that next fork is pre-decision and is still legal to read.
    def find(role,stop=None):
        for row,turn,summary in frames.get(role,()):
            if row<=s.visible_row or (stop is not None and row>stop):continue
            if turn==s.turn+1 and summary is not None:return summary
        return None
    b = find(s.baseline_role)
    a = find(0,following.visible_row if following is not None else None)
    if a is None and s.proposal_role!=0:
        a = find(s.proposal_role)
    if a is None or b is None:return None
    return (a-b).clip(-1.,1.)


def responses(directory,samples):
    # Rows are already restricted to the owning seat by WaveEvidence.observe.
    # Don't use isolated_arms, wins, unseen cards, or fabricated end states.
    cuts = defaultdict(list)
    for s in samples:
        if not s.training_eligible:raise ValueError("reserved example")
        if s.is_handoff:cuts[s.parent_id].append(s)
    pinned={s.visible_row:s for chain in cuts.values() for s in chain}
    if len(pinned)!=sum(map(len,cuts.values())):raise ValueError("duplicate row")
    need = {pid:{s.turn+1 for s in chain} for pid,chain in cuts.items()}
    frames=defaultdict(lambda:defaultdict(list))
    n=0
    with gzip.open(directory/"links.jsonl.gz","rt",encoding="utf8") as f:
        for link,(rid,act,obs) in zip(f,read_history(directory/"visible.v9.gz",V9FeatureSpec()),strict=True):
            row,pid,role,lane,prev,turn,k,fork,a,b=json.loads(link)
            if n!=row or rid!=row or bool(fork)!=(row in pinned):raise ValueError("wrong link")
            n+=1
            if fork:
                s=pinned.pop(row)
                if (role!=0 or act!=-1 or (pid,turn,k,a,b)!=(s.parent_id,s.turn,s.k,s.a,s.b)
                        or not np.array_equal(obs["global_vec"],s.global_vec)):
                    raise ValueError("unknown observation/action binding")
            if pid in need and turn in need[pid]:
                state=describe(obs)
                if state is not None:frames[pid][role].append((row,turn,state))
    if pinned:raise ValueError("lost handoff")
    byrow={}; stats=Counter()
    for pid,chain in cuts.items():
        for i,s in enumerate(chain):
            nxt=chain[i+1] if i+1<len(chain) else None
            if (s.baseline_role!=i+2 or (s.proposal_role not in (0,1) if nxt is None else
                    s.proposal_role!=nxt.baseline_role or s.visible_row>=nxt.visible_row)):
                raise ValueError("unmatched continuation")
            delta=contrast(s,nxt,frames[pid])
            stats["asked"]+=1
            if delta is None:
                stats["not_observed"]+=1
                continue
            byrow[s.visible_row]=delta
            stats["both"]+=1
            stats["different"]+=int(np.any(delta))
            stats["menu_changed"]+=int(np.any(delta[-7:]))
            stats["at_least_one_more_teacher_cut"]+=int(nxt is not None)
    if not stats["different"]:raise ValueError("empty supervision")
    return byrow,dict(stats)


class Response:
    """A discarded zero-initialized linear decoder. Swapping a and b negates prediction.
    No extra actor/Adam slots and no change to the policy forward or its RNG stream.
    """
    def __init__(self,labels,dim,device,strength=.12):
        self.labels=labels
        self.strength=strength
        self.w=nn.Parameter(torch.zeros(2*dim,WIDTH,device=device))
        self.opt=torch.optim.AdamW([self.w],lr=1.5e-3,weight_decay=.01)
        self.n=self.steps=0
        self.total=0.
        self.active=False

    def loss(self,out,sub):
        self.opt.zero_grad(set_to_none=True)
        rows=[i for i,s in enumerate(sub) if s.is_handoff and s.visible_row in self.labels]
        self.active=bool(rows)
        if not rows:return out["logits"].new_zeros(())
        prior=Counter(sub[i].parent_id for i in rows)
        wt=torch.as_tensor([1./(len(prior)*prior[sub[i].parent_id]) for i in rows],device=self.w.device)
        idx,a,b=torch.as_tensor([[i,sub[i].a,sub[i].b]for i in rows],device=self.w.device).T
        act=out["choices"]
        diff=act[idx,a].float()-act[idx,b].float()
        ctx=out["context"][idx].float()
        x=torch.cat((diff,diff*ctx),dim=-1)
        # The scale is not trained; stabilize contrasts between near-tied actions.
        x=x*x.detach().square().mean(-1,keepdim=True).clamp_min(.05).rsqrt()
        target=torch.as_tensor(np.stack([self.labels[sub[i].visible_row]for i in rows]),
                               device=self.w.device,dtype=torch.float32)
        err=nn.functional.smooth_l1_loss(x@self.w,target,reduction="none",beta=.25)
        loss=(wt*err.mean(-1)).sum()
        self.n+=len(rows)
        self.total+=float(loss.detach())
        return self.strength*loss

    def clip_ok(self):
        return not self.active or (self.w.grad is not None and
            bool(torch.isfinite(nn.utils.clip_grad_norm_([self.w],1.))))

    def step(self):
        if self.active:
            self.opt.step()
            self.steps+=1
