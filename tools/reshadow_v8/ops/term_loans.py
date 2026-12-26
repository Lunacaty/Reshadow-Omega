"""Randomised term loans on the actor's own playable objects.

Wait zero/one/two/three turns on the very same public dilemma.
There is no grant for storing objects. The only response is the actual engine
match outcome. A terminal certificate may interrupt the loan at any time.
Sibling identities, results, and the engine receipt are not policy inputs.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import (save,sha,V8RuleBank,semantics,game_stream,inputs,direct,
                  load_v8_checkpoint,verify_rule_compatibility)


def describe(g,x,y,ep,pad,memo,ref,alt,logits):
    # No pointer mask, object number, deck number, latent outcome or rng
    # survives in the learning table. The fallback also comes from the
    # current actor's visible menu. Common state is retained once per deal.
    hand=(x[:,:,0]>0)&(x[:,:,1]>0)&~ep
    own=(x[:,:,0]>0)&(x[:,:,2]>0)&~ep
    enemy=(x[:,:,0]<0)&(x[:,:,2]>0)&~ep
    rows=torch.arange(len(g),device=g.device)
    def pool(where):
        return torch.bmm(where[:,None].float(),x).squeeze(1)
    subjects=y[rows,ref]
    other=y[rows,alt]
    # Observe how many other options use the same effects and which public
    # effects are already available elsewhere at the decision time.
    margin=(logits[rows,ref]-logits[rows,alt]).clamp(-30,30)
    play=(y[:,:,0]>0)&~pad
    hints=torch.stack((hand.sum(1),own.sum(1),enemy.sum(1),margin,
        play.sum(1),(~pad).sum(1),torch.logsumexp(logits.masked_fill(pad,-torch.inf),1)-logits[rows,ref]),1)
    return torch.cat((g,subjects,other,pool(hand),pool(own),pool(enemy),hints,memo),1)


class Loans:
    def __init__(self,c,bank,seat,lag,policy=None):
        self.c=c
        self.net,self.meta=load_v8_checkpoint(c.init,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=self.meta)
        self.net.eval()
        n=len(seat)
        self.mem=torch.zeros(n*2,self.net.cfg.d_model,device="cuda")
        self.seat=torch.tensor(seat,device="cuda")
        self.lag=torch.tensor(lag,device="cuda")
        self.pin=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.duration=torch.zeros_like(self.pin)
        self.decide=policy
        self.tape=[];self.pivots=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        k=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:k],e,a,"cuda")
        gid=q[:,0].long();seat=q[:,1].long();t=q[:,4].long()
        ix=2*gid+seat
        logits,m,ctx=direct(self.net,g,x,y,ep,pad,self.mem[ix])
        self.mem[ix]=m
        logits=logits.masked_fill(pad,-torch.inf)
        base=logits.argmax(1)
        own=self.seat[gid]==seat
        forced=own&(q[:,5]>=0)&(q[:,7]==1)
        rows=torch.arange(len(g),device=g.device)
        menus=slab[:,k:-2*a].view(len(g),e+a,24).to("cuda")
        links=slab[:,-2*a:].view(len(g),a,2).long().to("cuda")
        # The first channel refers to present hand positions only. Assign
        # a physical pin only when the player is actually asked to defer.
        masks=links[:,:,0]
        bit=masks[rows,base]
        playable=(y[rows,base,0]>0)&(bit>0)&((bit&(bit-1))==0)
        alternatives=((masks&bit[:,None])==0)&~pad
        alt=logits.masked_fill(~alternatives,-torch.inf).argmax(1)
        old=self.pin[gid]
        proposal=own&(old<0)&playable&alternatives.any(1)&(t>=self.lag[gid])&~forced
        if self.decide is None:
            term=gid%self.c.branches
        else:
            term=torch.zeros_like(gid)
        sel=torch.nonzero(proposal,as_tuple=True)[0]
        if len(sel):
            xx=torch.cat((x[sel],menus[sel,:e]),2)
            yy=torch.cat((y[sel],menus[sel,e:]),2)
            row=describe(g[sel],xx,yy,ep[sel],pad[sel],ctx[sel],base[sel],alt[sel],logits[sel])
            if self.decide is not None:term[sel]=self.decide(row)
            self.pivots.append((torch.stack((gid[sel],t[sel],base[sel],alt[sel],term[sel]),1).int().cpu().numpy(),
                                row.half().cpu().numpy()))
        # Training samples one randomized onset. In the prospective policy
        # an observed nonpositive bid leaves later opportunities available.
        close=proposal if self.decide is None else proposal&(term>0)
        self.pin[gid]=torch.where(close,t,old)
        self.duration[gid]=torch.where(proposal,term,self.duration[gid])
        active=own&(old>=0)&(t<old+self.duration[gid])&~forced
        live=links[:,:,1]>0
        allowed=(~live)&~pad
        retry=active&live[rows,base]&allowed.any(1)
        pick=torch.where(retry,logits.masked_fill(~allowed,-torch.inf).argmax(1),base)
        start=proposal&(term>0)
        pick=torch.where(start,alt,pick)
        action=torch.where(forced,q[:,5].long(),pick)
        request=torch.where(start,base,-1)
        tape=torch.stack((gid,t,q[:,3],base,pick,action,forced,proposal,start,retry,
                         live[rows,action],self.duration[gid],old),1).int().cpu().numpy()
        self.tape.append(tape[self.seat[gid].cpu().numpy()==head[:,1]])
        return torch.stack((action,request),1).int().cpu().numpy()

    def seal(self,path):
        data=np.concatenate(self.tape)
        q,x=[np.concatenate(w) for w in zip(*self.pivots)]
        order=q[:,0].argsort(kind="stable")
        if not np.isfinite(x).all() or (self.decide is None and len(np.unique(q[:,0]))!=len(q)):raise ValueError("ambiguous pin")
        np.savez_compressed(path/"pins.npz",actions=data,candidates=q[order],state=x[order])
        return data,q[order],x[order]


def grid(c):
    torch.set_num_threads(1)
    n=c.roots;b=c.branches
    if b!=4 or n%544 or not 0<=c.budget<=128:raise ValueError("tenure grid")
    path=c.out;path.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    table=path/"semantics.bin";semantics(table,bank)
    rng=np.random.default_rng(c.seed+41113)
    idx=np.arange(n)
    seat=(rng.permutation(272)[idx%272]+idx//272)%2
    lag=rng.integers(2,9,n)
    guide=path/"guide.bin"
    np.stack((np.repeat(seat,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(path/"programs.json",dict(seat=seat.tolist(),threshold=lag.tolist()))
    save(path/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,budget=c.budget,
           teacher=sha(c.init),bank=bank.rules_hash,script=sha(__file__),bridge=sha("wave.py"),
           engine=sha("bin/DeckSearch.dll"),design=sha(path/"programs.json"),guide=sha(guide),
           scope="same natural start, first proposed play at random public lag; baseline or wait up to 1/2/3; win interrupt"))
    learner=Loans(c,bank,np.repeat(seat,b),np.repeat(lag,b))
    def report(out,rows,done,total,elapsed,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=total,workers=c.workers,
                                      unknown=int((out[:,1]==-1).sum()),games=done,steps=rows))
        print(phase,done,total,rows,round(elapsed,2),flush=True)
    games,timing=game_stream(path/"arena",bank,table,c.seed,n,c.lanes,c.workers,"frontier",
            learner,report,branches=b,guide=guide,details=True,reserve=True)
    tape,q,x=learner.seal(path)
    key=q[:,0]
    sides=np.full((n*b,),-1,dtype="i");sides[key]=np.arange(len(key))
    sides=sides.reshape(n,b)
    complete=sides.min(1)>=0
    za=sides[complete];match=np.zeros(n,bool)
    # Filter any prefix discrepancy. We compare the actual observable tensors
    # before assignment, not only the eventual card label or game seed.
    eq=(q[za,1:4]==q[za,:][:,:1,1:4]).all((1,2))
    stable=np.isclose(x[za],x[za][:,:1],rtol=.001,atol=.001).all((1,2))
    match[complete]=eq&stable
    w=games[:,1].reshape(n,b)
    ok=match&(w!=-1).all(1)
    value=np.where(w==-2,0,np.where(w==seat[:,None],1,-1)).astype("i1")
    diff=value[ok,1:]-value[ok,:1]
    np.savez_compressed(path/"terminals.npz",observed=complete,matched=match,valid=ok,utility=value,
                        ref=sides[:,0],seat=seat,lag=lag)
    s=dict(roots=n,games=n*b,unknown=int((w==-1).sum()),any_offer=int((sides.max(1)>=0).sum()),
           offered=int(complete.sum()),matched=int(match.sum()),usable=int(ok.sum()),
           counterfactual_changes=int((diff!=0).any(1).sum()),changes_by_term=(diff!=0).sum(0).tolist(),
           rescues=(diff>0).sum(0).tolist(),harm=(diff<0).sum(0).tolist(),
           longer_matters=int((diff[:,1:]!=diff[:,:1]).any(1).sum()),wins=((value==1)&(w!=-1)).sum(0).tolist(),
           retries=int(tape[:,9].sum()),interrupted=int(((tape[:,6]>0)&(tape[:,10]>0)).sum()),
           receipt=sha(path/"arena/games.jsonl"),pins=sha(path/"pins.npz"),returns=sha(path/"terminals.npz"),
           seconds=timing["seconds"])
    save(path/"summary.json",s)
    print("SEALED",s,flush=True);report(games,timing["rows"],n*b,n*b,timing["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","init","bank"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--roots",type=int,default=1632);p.add_argument("--branches",type=int,default=4)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--budget",type=int,default=16)
    p.add_argument("--lanes",type=int,default=256);p.add_argument("--workers",type=int,default=14)
    grid(p.parse_args())

