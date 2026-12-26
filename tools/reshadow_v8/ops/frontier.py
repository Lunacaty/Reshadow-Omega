"""Same-opening policy tournaments. Only the ordinary training grid enters this file.

A program is a temporary constraint on which visible resources can be spent.
The frozen player still decides among the available moves. No intermediate score,
private zones, card numbers, deck features or sibling outcomes reach a player.
"""
from pathlib import Path
import inspect
import argparse
import gzip
import json
import time
import numpy as np
import torch

from wave import (sha, save, semantics, game_stream, inputs, direct, V8RuleBank,
                  load_v8_checkpoint, verify_rule_compatibility)
from tools.reshadow_v8.schema import CHANNEL_TO_IDX


def proposals(n, branches, seed):
    # Each group contains a pristine actor and a set of independent contracts.
    # Static basis directions are the same for every opening. The last family
    # is a random projection on the public operator channels.
    r = np.random.default_rng(seed+625111)
    seat = r.permutation(n) % 2
    slots = n*branches
    index = np.arange(slots) % branches
    family = (index-1) % 7
    deadline = r.integers(5, 11, slots)
    threshold = r.uniform(.35,.8,slots)
    pressure = r.standard_normal((slots, 21)).astype('f')
    return dict(seat=seat.tolist(), family=family.tolist(), deadline=deadline.tolist(),
                threshold=threshold.tolist(), pressure=pressure.tolist())


class PublicPrograms:
    def __init__(self, design, device):
        self.data = {key:torch.as_tensor(value, device=device) for key,value in design.items()}

    def apply(self, q, g, ent, legal, ep, pad, logits):
        gid = q[:,0].long()
        family = self.data["family"][gid,None]
        phase = q[:,4:5] < self.data["deadline"][gid,None]
        cutoff = self.data["threshold"][gid,None]
        op = legal[:,:,36:68]
        price = legal[:,:,8].clamp(min=0)*10
        friction = 1/(1+price)
        discount = (op[:,:,1]*10 - price).clamp(min=0,max=5)/5
        scale = op[:,:,6]
        def channel(name):
            return op[:,:,11+CHANNEL_TO_IDX[name]]
        immediate = channel("enemy_leader_damage")
        reusable = torch.maximum(channel("fuse_transform"), channel("return_to_hand"))
        deferred = torch.maximum(channel("cost_reduction"), channel("pp_ramp_or_recover"))
        # Discovery subspace: cost of inclusion, timing flexibility, repeatable
        # use, and unresolved dependencies. Each can appear in any construction.
        projection = torch.einsum("bai,bi->ba",op[:,:,11:],self.data["pressure"][gid])
        portfolio = torch.stack((friction, torch.maximum(scale*immediate,friction),
            torch.maximum(discount,deferred), reusable, immediate,
            torch.maximum(torch.maximum(deferred,reusable), friction),
            projection.sigmoid()),-1)
        value = portfolio.gather(2,family[:,None,:].expand(-1,op.shape[1],1)).squeeze(-1)
        play = legal[:,:,0] > 0
        fuse = legal[:,:,2] > 0
        end = legal[:,:,7] > 0
        # A full hand increases the price of storage. Forced choices, target
        # selection, and every legal action remain executable on all paths.
        can_wait = (g[:,10:11] < 1.) & (g[:,1:2] > 0)
        protected = (value >= cutoff) & phase & can_wait & play
        score = logits.masked_fill(protected, -1e4)
        # During liquidation, try alternative orderings of the same inventory.
        # No reward or training label is assigned for respecting the ordering.
        sequence = torch.where(scale>0,-friction,friction)
        scores = torch.where((~phase) & play & ((family==1)|(family==5)),
                             score + 2.4*sequence, score)
        # Vary how early transformations are committed, and explore their
        # distinct material subsets with random tie breaking per contract.
        material = self.data["pressure"][gid,:1].tanh()
        scores = scores + (fuse & ((family==3)|(family==6))).float() * (
            4 * material*legal[:,:,9] + self.data["pressure"][gid,1:2]*legal[:,:,14])
        return scores.masked_fill(pad,-torch.inf).argmax(-1)


class Replay:
    """Ragged policy observations of the designated seat, before the decision."""
    def __init__(self):
        self.batches = []

    def append(self, head, slab, width, choices, raw, keep, details=None, plain=None):
        rows = np.flatnonzero(keep & (head[:,3]>1))
        if not len(rows):
            return
        ent = head[rows,2].astype(np.int64)
        legal = head[rows,3].astype(np.int64)
        header = np.column_stack((head[rows],choices[rows],raw[rows])).astype("<i4")
        if plain is not None:
            header = np.column_stack((header,plain[rows])).astype("<i4")
        # Float16 storage only. Recompute reference logits on these same rows.
        h = slab.numpy()[rows]
        a = 16 + width*52
        feats = h[:,:16].astype("<f2")
        x = h[:,16:a].reshape(len(rows),width,52)
        y = h[:,a:].reshape(len(rows),-1,172)
        take_x=np.arange(width)<ent[:,None]
        take_y=np.arange(y.shape[1])<legal[:,None]
        batch=(header,feats,x[take_x].astype("<f2"),y[take_y].astype("<f2"))
        if details is not None:
            ext=details.numpy()[rows]
            batch+=(ext[:,:width][take_x].astype("<f2"),ext[:,width:][take_y].astype("<f2"))
        self.batches.append(batch)

    def seal(self, path, retain):
        header, g, x, a, *extra = (np.concatenate(items) for items in zip(*self.batches))
        self.batches.clear()
        if not np.isfinite(g).all() or not np.isfinite(a).all() or not np.isfinite(x).all():
            raise ValueError("invalid observation")
        accepted = retain[header[:,0]]
        # Every successful departure, its pristine sibling, and one sampled
        # non-improvement per root are retained, never padded menus.
        with gzip.open(path, "xb",compresslevel=2) as f:
            for arr in (header[accepted],g[accepted],x[np.repeat(accepted,header[:,2])],
                        a[np.repeat(accepted,header[:,3])]):
                np.save(f,arr,allow_pickle=False)
            for i,arr in enumerate(extra):
                np.save(f,arr[np.repeat(accepted,header[:,2+i])],allow_pickle=False)
        return int(accepted.sum())


class Actor:
    def __init__(self, model, design, branches, device, *, student=None):
        self.device=device
        self.model=model.eval()
        self.programs=PublicPrograms(design,device)
        self.branches=branches
        self.seat = np.array(design["seat"])
        self.memory=torch.zeros(2*len(self.seat)*branches,model.cfg.d_model,device=device)
        self.replay=Replay()
        self.student=student

    @torch.inference_mode()
    def __call__(self, step, head, slab, e, a):
        details=None
        if getattr(self.student,"extended",False):
            split=16+52*e+172*a
            details=slab[:,split:].view(len(head),e+a,24)
            slab=slab[:,:split]
        g,x,legal,ep,pad,q=inputs(head,slab,e,a,self.device)
        key=2*q[:,0]+q[:,1]
        logits,m,c=direct(self.model,g,x,legal,ep,pad,self.memory[key])
        self.memory[key]=m
        base = logits.masked_fill(pad,-torch.inf).argmax(-1)
        plain=base
        gid=q[:,0].long()
        focal = self.programs.data["seat"][gid//self.branches]==q[:,1]
        if self.student is None:
            proposed=self.programs.apply(q,g,x,legal,ep,pad,logits)
        elif details is not None:
            extra=details.to(self.device)
            proposed=self.student(q,g,x,legal,ep,pad,logits,c,base,extra[:,:e],extra[:,e:])
        else:
            proposed=self.student(q,g,x,legal,ep,pad,logits,c,base)
        if head.shape[1]==8:
            proposed=torch.where(q[:,5]>=0,q[:,5].long(),proposed)
            if getattr(self.student,"shared_search",False):
                base=torch.where(q[:,7]>0,q[:,5].long(),base)
        answer = torch.where(focal & (gid % self.branches != 0),proposed,base)
        both = torch.stack((answer,base,plain),1).int().cpu().numpy()
        self.replay.append(head[:,:5],slab,e,both[:,0],both[:,1],self.seat[head[:,0]//self.branches]==head[:,1],details,both[:,2])
        return both[:,0]


def collect(args,student=None):
    torch.set_num_threads(1)
    torch.manual_seed(args.seed)
    root = args.out
    root.mkdir()
    bank=V8RuleBank.from_json(args.bank)
    model,meta=load_v8_checkpoint(args.init,"cuda")
    verify_rule_compatibility(bank,None,ckpt_meta=meta)
    table=root/"semantics.bin"
    semantics(table,bank)
    d=proposals(args.roots,args.branches,args.seed)
    guide=None
    if hasattr(student,"guide"):
        guide=root/"guide.bin"
        student.guide(d).astype("uint8").tofile(guide)
    save(root/"programs.json",d)
    save(root/"protocol.json",dict(seed=args.seed, roots=args.roots, branches=args.branches,
        actor=sha(args.init), bank=bank.rules_hash, table=sha(table), engine=sha("bin/DeckSearch.dll"),
        bridge=sha("wave.py"), learner=sha(__file__), programs=sha(root/"programs.json"),
        scheduler=sha(inspect.getfile(type(student))) if student is not None else None,
        guide=sha(guide) if guide else None,extended=getattr(student,"extended",False),
        shared_search=getattr(student,"shared_search",False),
        split="train",scope="same shuffle and one player varies, action proposals only, terminal utility"))
    actor=Actor(model,d,args.branches,"cuda",student=student)
    def report(out,rows,done,total,elapsed,phase="collect"):
        save(args.job/"public.json",dict(phase=phase,generation=1,roots=done,requested=total,workers=args.workers,
             unknown=int((out[:,1]==-1).sum()),games=done,steps=rows))
        print(phase,done,total,rows,round(elapsed,1),flush=True)
    out,timing=game_stream(root/"arena",bank,table,args.seed,args.roots,args.lanes,args.workers,
        "frontier",actor,report,branches=args.branches,guide=guide,details=getattr(student,"extended",False))
    n,b = args.roots,args.branches
    w=out[:,1].reshape(n,b)
    valid=(w!=-1)&(w[:,:1]!=-1)
    score=np.where(w==-2,0,np.where(w==actor.seat[:,None],1,-1))
    delta=np.where(valid,score-score[:,:1],0)
    better=delta>0
    # Compact, terminal-only supervision. Nothing from the diagnostic stream
    # (including card definitions, deck indices or shuffle) enters the archive.
    retain=better.copy()
    retain[:,0]=valid[:,0]
    r=np.random.default_rng(args.seed+74251)
    lower=r.random((n,b)); lower[:,0]=-1
    lower[~valid | better]=-1
    j=lower.argmax(-1)
    retain[np.arange(n),j] |= lower.max(-1)>=0
    if getattr(student,"extended",False):
        retain=valid.copy()
    rows=actor.replay.seal(root/"actions.npy.gz",retain.flatten())
    np.savez(root/"returns.npz",valid=valid,score=score,retain=retain)
    summary=dict(roots=n,games=n*b,unknown=int((w==-1).sum()),rescued=int(((delta==2).any(-1)).sum()),
        reversed=int((delta==2).sum()),improved=int(better.any(-1).sum()),eligible=int((score[:,0]==-1).sum()),
        by_arm=[dict(n=int(valid[:,k].sum()),better=int((delta[:,k]>0).sum()),worse=int((delta[:,k]<0).sum()),
            wins=int(((score[:,k]==1)&valid[:,k]).sum())) for k in range(b)],
        seconds=timing["seconds"],saved_rows=rows,rows=timing["rows"],archive=sha(root/"actions.npy.gz"),
        returns=sha(root/"returns.npz"),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",summary)
    print("SEALED",summary,flush=True)
    report(out,timing["rows"],n*b,n*b,timing["seconds"],"done")


def parser():
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--roots",type=int,default=272)
    p.add_argument("--branches",type=int,default=8)
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--lanes",type=int,default=192)
    return p


if __name__=="__main__":
    collect(parser().parse_args())
