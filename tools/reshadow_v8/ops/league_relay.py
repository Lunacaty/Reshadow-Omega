"""Exogenous temporal crossover between trained, unaided public policies.

A controller's competence at following a decision can change the value of
making that decision. Draw two independent switch times before the deal;
play every assignment of two experts to the three periods. Identical natural
deck pairs, turn order, shuffle and opponent. No assistant, backtracking,
hand constraints, outcome threshold, card-specific feature or extra reward.
"""
import json,argparse
from pathlib import Path
import torch
import numpy as np
from wave import direct,inputs,game_stream,semantics,sha,save,verify_rule_compatibility,V8RuleBank,load_v8_checkpoint


class Relay:
    def __init__(self,c,bank,seats,alt,a,b):
        self.actor,meta=load_v8_checkpoint(c.init,"cuda")
        self.actor.eval();verify_rule_compatibility(bank,None,ckpt_meta=meta)
        self.experts=[]
        for file in c.experts:
            net,label=load_v8_checkpoint(file,"cuda")
            if label.get("mentor_base")!=sha(c.init) or any(not torch.equal(v,net.state_encoder.state_dict()[k])
                    for k,v in self.actor.state_encoder.state_dict().items()):raise ValueError("not a shared observation")
            verify_rule_compatibility(bank,None,ckpt_meta=label)
            self.experts.append(net.eval())
        self.total=n=len(seats)
        self.memory=torch.zeros((n*2,self.actor.cfg.d_model),device="cuda")
        self.seat,self.opposite,self.left,self.right=[torch.as_tensor(v,device="cuda") for v in (seats,alt,a,b)]
        self.parts=[]
        self.opening=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.last=len(c.experts)

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j,actor,t=q[:,0].long(),q[:,1].long(),q[:,4].long()
        own=actor==self.seat[j]
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("assistance leak")
        node=j*2+actor
        scores,h,ctx=direct(self.actor,g,x,y,ep,pad,self.memory[node])
        self.memory[node]=h
        choice=scores.masked_fill(pad,-torch.inf).argmax(1)
        enter=own&(t==0)&(self.opening[j]<0)
        self.opening[j[enter]]=choice[enter]
        idx=torch.where(own&(t>0)&(q[:,3]>1))[0]
        if len(idx):
            key=j[idx];turn=t[idx]
            part=(turn>self.left[key]).long()+(turn>self.right[key]).long()
            expert=torch.where(((key%8)>>part)&1==1,self.opposite[key],self.last)
            ac=ctx[idx];states=x[idx];moves=y[idx]
            card=ep[idx];invalid=pad[idx];gl=g[idx]
            # All four policies see the same public tokens, including those
            # whose moves won't be selected. Store scores only on disagreement.
            logits=[scores[idx]]
            for model in self.experts:
                v,_=model.public_actions(ac,moves,legal_pad_mask=invalid,with_pairs=False,
                               global_vec=gl,entity_feats=states,entity_pad_mask=card)
                logits.append(v)
            menu=torch.stack(logits,2)
            vote=menu.masked_fill(invalid[:,:,None],-torch.inf).argmax(1)
            sel=vote[torch.arange(len(idx),device=j.device),expert]
            choice[idx]=sel
            use=(vote!=vote[:,self.last:]).any(1)
            # A row for every mutable menu, even if both assigned voters
            # happen to agree. Policies with no alternatives need no label.
            if use.any():
                row=idx[use];unlock=~invalid[use];alive=~card[use]
                meta=torch.cat((torch.stack((key[use],turn[use],alive.sum(1),unlock.sum(1),
                      vote[use,-1],sel[use],part[use],expert[use]),1),vote[use]),1)
                extra=slab[:,end:].view(len(j),e+a,24).to("cuda")[row]
                host=lambda z:z.half().cpu().numpy()
                self.parts.append((meta.int().cpu().numpy(),host(gl[use]),host(ac[use]),
                  host(states[use][alive]),host(moves[use][unlock]),host(menu[use][unlock]),
                  host(extra[:,:e][alive]),host(extra[:,e:][unlock])))
        return choice.int().cpu().numpy()

    def close(self,root):
        if not self.parts:raise ValueError("no policy variation")
        h,g,ctx,x,y,p,ex,ey=map(np.concatenate,zip(*self.parts))
        self.parts.clear()
        if (not all(np.isfinite(z).all() for z in (g,ctx,x,y,p,ex,ey)) or
                h[:,2].sum()!=len(x) or h[:,3].sum()!=len(y) or np.any(h[:,5]>=h[:,3])
                or not np.array_equal(h[:,5],h[np.arange(len(h)),8+h[:,7]])):
            raise ValueError("choice storage")
        path=root/"decisions.npz"
        np.savez_compressed(path,h=h,g=g,x=x,y=y,a=ctx,p=p,xe=ex,ye=ey)
        return dict(file=sha(path),rows=len(h),menus=len(y),
           decisions=np.bincount(h[:,6],minlength=3).tolist(),
           changed=np.bincount(h[h[:,5]!=h[:,4],6],minlength=3).tolist())

def run(c):
    n=c.count;root=c.out;root.mkdir()
    if n%544 or n<544 or len(c.experts)!=3:raise ValueError("schedule")
    torch.set_num_threads(1)
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(n)
    rng=np.random.default_rng(c.seed+2001)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    alt=rng.permutation(n)%3
    left=rng.integers(2,7,n);right=left+rng.integers(1,4,n)
    guide=root/"guide.bin"
    np.stack((np.repeat(seat,8),np.full(n*8,5),np.zeros(n*8,int),np.full(n*8,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),alternate=alt.tolist(),left=left.tolist(),right=right.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,branches=8,roots=n,split="train",budget=0,actor=sha(c.init),
          voters=[sha(c.init),*[sha(d) for d in c.experts]],schema="relay-factual-1",bank=bank.rules_hash,
          code=sha(__file__),bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),
          programs=sha(root/"programs.json"),guide=sha(guide)))
    policy=Relay(c,bank,*[np.repeat(v,8) for v in (seat,alt,left,right)])
    def report(out,rows,done,total,t,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=3,requested=total,roots=done,steps=rows,
             workers=c.workers,games=done))
        print("RELAY",phase,done,total,rows,round(t,1),flush=True)
    res,t=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",policy,report,
                        guide=guide,details=True,branches=8)
    opening=policy.opening.cpu().numpy().reshape(n,8)
    result=res[:,1].reshape(n,8)
    valid=(result!=-1).all(1)&(opening>=0).all(1)&(np.ptp(opening,1)==0)
    values=np.where(result==-2,.5,(result==seat[:,None]).astype("f"))
    stat=policy.close(root)
    def summarize(z):
        fixed=z[:,[0,7]];mixed=z[:,1:7]
        return dict(n=len(z),score=z.sum(0).tolist(),
             opportunity=int((np.ptp(z,1)>0).sum()),
             recovered=int(((fixed.max(1)==0)&(mixed.max(1)==1)).sum()),
             lost=int(((fixed.min(1)==1)&(mixed.min(1)==0)).sum()),
             solely=int(((z==1).sum(1)==1).sum()))
    summary=dict(deals=n,unknown=int((result==-1).sum()),mismatched=int((np.ptp(opening,1)!=0).sum()),
      complete=int(valid.sum()),timing=t,receipt=sha(root/"arena/games.jsonl"),corpus=stat,
      all=summarize(values[valid]),expert=[summarize(values[valid&(alt==k)]) for k in range(3)])
    save(root/"summary.json",summary)
    print("SEALED",summary["all"],flush=True)
    report(res,t["rows"],8*n,8*n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("init","bank","job","out"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("count","lanes","workers","seed"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--experts",nargs=3,type=Path,required=True)
    run(p.parse_args())

