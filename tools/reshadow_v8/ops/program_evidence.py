"""Training-only on-policy experience from the counterfactual game engine.

No rewards are stored on the policy path. At completion, join each projected
trajectory to the immutable terminal verdict for its exact simulated world.
A nonterminal cutoff and an unknown simulation are separately censored.
"""
from pathlib import Path
import numpy as np
import torch
from episode_memory import encode_state,encode_act
from wave import sha


class Recorder:
    def __init__(self):
        self.chunks=[]

    def capture(self,j,t,slot,origin,owner,ask,g,x,y,ep,pad,extra,base,play,alt,locked):
        ix=torch.where(owner&(ask|((slot>0)&(t<=origin+2)))&((~pad).sum(1)>1)&(t>0))[0]
        if not len(ix):return
        e=x.shape[1]
        valid=~pad[ix]
        # Keep anonymous public features only. The sample keys are solely
        # for linking receipts after the complete cohort is closed.
        obj=torch.cat((x[ix],extra[ix,:e]),2).half().float()
        moves=torch.cat((y[ix],extra[ix,e:]),2)[valid].half().float()
        states=encode_state(g[ix].half().float(),obj,ep[ix])
        actions=encode_act(moves)
        meta=torch.stack((j[ix],origin[ix],slot[ix],t[ix],valid.sum(1),base[ix],play[ix],alt[ix],locked[ix]),1)
        self.chunks.append((meta.int().cpu().numpy(),states.half().cpu().numpy(),actions.half().cpu().numpy()))

    def seal(self,root,protocol,logs,seats,arms):
        if protocol["split"]!="train":raise ValueError("no external trials")
        meta,states,menu=map(np.concatenate,zip(*self.chunks))
        self.chunks.clear()
        if protocol.get("credit"):
            # Persist anonymous observations before any verdict decoding. If a
            # later audit fails, restore the join without replaying a game.
            np.savez_compressed(root/"prejoin.npz",meta=meta,states=states,menu=menu)
        by_index={}
        tokens=[];complete=[];extended=[]
        for gid,group in enumerate(logs):
            for review in group:
                k=(gid,review["turn"])
                if k in by_index or len(review["terminals"])!=3*arms:raise ValueError("ambiguous comparison")
                by_index[k]=len(tokens)
                # +1 win, -1 loss, 0 draw, -2 cutoff, -3 unknown.
                scores=[-2 if w is None else -3 if w==-1 else 0 if w==-2 else 1 if w==seats[gid] else -1
                        for w in review["terminals"]]
                tokens.append(scores)
                if protocol.get("credit"):
                    world=review["credit_world"]
                    raw=review["finished"]
                    if not (0<=world<3 and len(raw)==len(scores)):raise ValueError("unplanned extension")
                    final=[-2 if w is None else -3 if w==-1 else 0 if w==-2 else 1 if w==seats[gid] else -1 for w in raw]
                    for k,(f,o) in enumerate(zip(final,scores)):
                        if (k//arms!=world or o!=-2) and f!=o:raise ValueError("credit crossed into voting")
                        if k//arms==world and f==-2:raise ValueError("unfinished selected world")
                    complete.append(final);extended.append(world)
        query=np.array([by_index[g,t] for g,t in meta[:,:2]],dtype=np.int32)
        starts=np.flatnonzero(meta[:,2]==0)
        if not np.array_equal(np.sort(query[starts]),np.arange(len(tokens))):raise ValueError("unmatched roots")
        if (meta[:,4].sum()!=len(menu) or (meta[:,6]<0).any() or (meta[:,6]>=meta[:,4]).any()
            or (meta[:,3]<meta[:,1]).any() or (meta[:,3]>meta[:,1]+2).any()
            or not np.isfinite(states).all() or not np.isfinite(menu).all()):raise ValueError("invalid menu")
        for ix in starts:
            g,t,_,_,n,ref,played,alt,_=meta[ix]
            vote=next(a for a in logs[g] if a["turn"]==t)
            if not 0<=alt<n or ref!=played or vote["initial"]!=ref or vote["alternative"]!=alt:
                raise ValueError("crossed root proposals")
        outcomes=np.array(tokens,dtype=np.int8).reshape(-1,3,arms)
        path=root/"projected.npz"
        extra={};counts={}
        if protocol.get("credit"):
            future=np.asarray(complete,dtype=np.int8).reshape(-1,3,arms)
            sample=np.asarray(extended,dtype=np.int8)
            before=outcomes[np.arange(len(tokens)),sample]
            after=future[np.arange(len(tokens)),sample]
            flips=lambda x:((x==1).any(1)&(x==-1).any(1))
            counts=dict(priced=int((before==-2).sum()),completed=int(((before==-2)&(after>=-1)).sum()),
                        unknown=int((after==-3).sum()),opposed_at_vote=int(flips(before).sum()),
                        opposed_after=int(flips(after).sum()),extra_disagreements=int((~flips(before)&flips(after)).sum()))
            extra=dict(settled_world=sample,finished=future)
        np.savez_compressed(path,meta=meta,states=states,menu=menu,query=query,outcomes=outcomes,**extra)
        decisive=(outcomes==1).any(2)&(outcomes==-1).any(2)
        return dict(sha=sha(path),source=sha(__file__),rows=len(meta),menu=len(menu),requests=len(tokens),completion=counts,
          wins=int((outcomes==1).sum()),losses=int((outcomes==-1).sum()),censored=int((outcomes==-2).sum()),
          draws=int((outcomes==0).sum()),unknown=int((outcomes==-3).sum()),decisive_worlds=int(decisive.sum()),
          decisive_queries=int(decisive.any(1).sum()))
