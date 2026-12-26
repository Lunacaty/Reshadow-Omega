"""Persist actionable, private-to-actor observations, not the hidden world.

The teacher actually plays the full plan. Its vote, decisions and terminal
outcome are joined afterwards. No opponent-private card, chance order, game
identifier or card-specific label is ever a policy input.
"""
from pathlib import Path
import numpy as np
import torch
from wave import sha

class Playbook:
    def __init__(self):
        self.rows=[];self.roles=[]

    def collect(self,game,turn,live,ask,bound,clock,deadline,base,chosen,proposal,
                g,ent,menu,epad,pad,actor,scores,advice,extra=None):
        idx=torch.where(live&(turn>0)&((~pad).sum(1)>1))[0]
        if not len(idx):return
        valid=~pad[idx];ex=~epad[idx]
        meta=torch.stack((game[idx],turn[idx],ex.sum(1),valid.sum(1),base[idx],
            chosen[idx],proposal[idx],ask[idx].long(),bound[idx].long(),clock[idx],
            deadline[idx],advice[idx].long()),1)
        def host(x):return x.half().cpu().numpy()
        if extra is not None:
            e=ent.size(1)
            self.roles.append((host(extra[idx,:e][ex]),host(extra[idx,e:][valid])))
        self.rows.append((meta.int().cpu().numpy(),host(g[idx]),host(ent[idx][ex]),
                    host(menu[idx][valid]),host(actor[idx]),host(scores[idx][valid])))

    def seal(self,root,games,owner,control):
        if not self.rows:raise ValueError("no live decisions")
        h,g,x,y,a,p=map(np.concatenate,zip(*self.rows))
        self.rows.clear()
        policy=h[:,5].copy()
        pair=np.zeros((len(h),5),dtype=np.float32)
        # Join only on the non-ambiguous original proposal. The present plan
        # is updated AFTER a vote; a fresh choice owns its own deadline.
        programs={}
        for i,row in games.items():
            for r in row["ballot"]["reviews"]:
                t=r["turn"]
                if (i,t) in programs or r["coverage"]!=3:raise ValueError("invalid ballot")
                programs[i,t]=r
        queries=np.flatnonzero(h[:,7])
        if len(queries)!=len(programs):raise ValueError("missing query")
        for n in queries:
            i,t=h[n,:2];r=programs[i,t]
            if (h[n,4]!=r["initial"] or h[n,6]!=r["alternative"] or h[n,5]!=h[n,4]):
                raise ValueError("launch key changed")
            if r["program"]%2:policy[n]=h[n,6]
        for n,(i,t,_,count,_,_,_,ask,active,origin,dt) in enumerate(h[:,:11]):
            if not 0<=policy[n]<count:raise ValueError("unavailable teacher choice")
            r=programs.get((i,t if ask else origin)) if (ask or active) else None
            if r:
                if active and (t<origin or t>origin+2):raise ValueError("expired continuation")
                pair[n]=[r["program"],r["agreement"],r["mean"],r["se"],t-r["turn"]]
        if h[:,2].sum()!=len(x) or h[:,3].sum()!=len(y) or len(p)!=len(y):raise ValueError("offsets")
        if not all(np.isfinite(b).all() for b in (p,g,x,y,a,pair)):raise ValueError("nonfinite public record")
        score=np.array([0 if games[i]["winner"]==-2 else 1 if games[i]["winner"]==owner[i] else -1 for i in range(len(owner))],dtype=np.int8)
        if any(not games[i]["known"] for i in range(len(owner))):raise ValueError("unsettled result")
        path=root/"playbook.npz"
        labels={}
        if self.roles:
            left,right=map(np.concatenate,zip(*self.roles))
            if len(left)!=len(x) or len(right)!=len(y):raise ValueError("role boundaries")
            labels=dict(xe=left,ye=right)
        np.savez_compressed(path,h=h,g=g,x=x,y=y,a=a,p=p,actual=policy,ballot=pair,control=control,outcome=score,**labels)
        edits=policy!=h[:,4]
        return dict(file=sha(path),source=sha(__file__),rows=len(h),options=len(y),edits=int(edits.sum()),
            initial=int((edits&(h[:,7]>0)).sum()),follow=int((edits&(h[:,8]>0)).sum()),
            tactical=int((edits&(h[:,11]>0)).sum()),
            positive=int((edits&(score[h[:,0]]==1)).sum()),active_deals=len(np.unique(h[edits,0]//2)))

