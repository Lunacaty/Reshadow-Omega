"""Antithetic exploration of several connected decisions, no reward shaping.

A zero-mean bid sampled before the deal is reused across the trajectory,
then reversed. A given bid can raise or lower the relative appeal of any
public resource or transaction; there is no preferred use, cost, category,
hand shape or target. All arms are scored only by the real terminal outcome.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from episode_memory import encode_state,encode_act
from wave import game_stream,V8RuleBank,save,sha,semantics,inputs,direct
from rolling_options import Playing

def portfolios(x,ex,ep,uses,role):
    own=(x[:,:,0]>0)&(x[:,:,1]>0)&~ep
    idx=(own.long().cumsum(1)-1).clamp(0,9)
    r,c=torch.where(own)
    # Sum only the visible attributes of the objects each legal action
    # consumes. Spending a *set* can differ from spending one member.
    attr=torch.cat((x[:,:,6:17],ex),2)
    book=torch.zeros(len(x),10,36,device=x.device,dtype=torch.float32)
    book[r,idx[r,c],:35]=attr[r,c]
    book[r,idx[r,c],35]=1.
    flags=((uses[:,:,None]&(2**torch.arange(10,device=x.device))[None,None])!=0).float()
    loss=flags@book
    return torch.cat((loss,role),2)

def ordering(features,pad):
    # The scale of any one attribute isn't a hand-tuned preference. Within
    # each legal menu, normalize the displacement along each visible axis.
    valid=(~pad[:,:,None]).float()
    denominator=valid.sum(1,keepdim=True).clamp_min(1)
    delta=(features-(features*valid).sum(1,keepdim=True)/denominator)*valid
    unit=delta.abs().amax(1,keepdim=True).clamp_min(1e-5)
    norm=delta/unit
    span=((delta.abs().amax(1)>1.e-5).float().sum(1)).clamp_min(1.).sqrt()
    return norm/span[:,None,None]

class Scenario(Playing):
    def __init__(self,c,bank,seats,probe,span):
        super().__init__(c,bank,seats)
        self.probe=torch.as_tensor(probe,device="cuda")
        self.span=torch.as_tensor(span,device="cuda")
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j,seat,turn=q[:,0].long(),q[:,1].long(),q[:,4].long()
        key=2*j+seat
        before,h,ctx=direct(self.agent,g,x,y,ep,pad,self.memory[key])
        self.memory[key]=h
        own=self.seat[j]==seat
        base=before.masked_fill(pad,-torch.inf).argmax(1)
        start=own&(turn==0)&(self.opening[j]<0)
        self.opening[j[start]]=base[start]
        many=own&(turn>0)&(q[:,3]>1)
        ix=torch.where(many)[0]
        scores=before.clone()
        if len(ix):
            alt,_=self.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                              global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            scores[ix]=alt.to(scores.dtype)
            base[ix]=alt.masked_fill(pad[ix],-torch.inf).argmax(1)
        choice=base.clone()
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("assistant leaked")
        if len(ix):
            extra=slab[:,end:end+24*(e+a)].view(len(j),e+a,24).to("cuda")[ix]
            mask=slab[:,end+24*(e+a):].view(len(j),a,2).to("cuda")[ix,:,0].long()
            i=j[ix];r=torch.arange(len(i),device=j.device)
            picks,prior,options,ok=self.plans.options(i,turn[ix],g[ix],x[ix],y[ix],extra,pad[ix],ep[ix],scores[ix])
            actor=scores[ix].float().masked_fill(pad[ix],-1.e4)
            steady=(1-self.plans.blend)*actor+self.plans.blend*prior[:,:,2]
            view=portfolios(x[ix],extra[:,:e],ep[ix],mask,extra[:,e:])
            f=ordering(view,pad[ix])
            score=(f*self.probe[i,None]).sum(2)
            start,reverse,finish=self.span[i].T
            t=turn[ix]
            phase=((t>=start)&(t<=finish)).float()*torch.where(t<reverse,1.,-1.)
            bid=phase[:,None]*score
            # No special case for ending a turn or any particular effect.
            actual=(steady+bid).masked_fill(pad[ix],-1.e4).argmax(1)
            arm=i%8
            play=torch.where(arm==0,base[ix],actual)
            choice[ix]=play
            self.plans.commit(i,play,options,ok)
            valid=~pad[ix]
            h=torch.stack((i,t,valid.sum(1),base[ix],picks[:,3],play,phase.long()),1)
            host=lambda value:value.half().cpu().numpy()
            state=encode_state(g[ix],torch.cat((x[ix],extra[:,:e]),2),ep[ix])
            poses=encode_act(torch.cat((y[ix][valid],extra[:,e:][valid]),1))
            self.chunks.append((h.int().cpu().numpy(),host(state),host(poses),host(f[valid]),
                                host(actor[valid]),host(steady[valid]),host(bid[valid])))
        return torch.stack((choice,-torch.ones_like(choice)),1).int().cpu().numpy()

    def seal(self,root):
        h,state,act,f,anchor,steady,bid=map(np.concatenate,zip(*self.chunks));self.chunks.clear()
        arm=h[:,0]%8
        shifted=h[:,4]!=h[:,5]
        if (not all(np.isfinite(v).all() for v in (state,act,f,anchor,steady,bid))
             or h[:,2].sum()!=len(act) or np.any(h[:,5]>=h[:,2])
             or np.any((arm==0)&(h[:,5]!=h[:,3]))
             or np.any((arm==1)&shifted) or np.any((arm>1)&(h[:,6]==0)&shifted)):
            raise ValueError("disagreement outside intervention")
        path=root/"book.npz"
        np.savez_compressed(path,h=h,state=state,act=act,features=f,anchor=anchor,steady=steady,bid=bid)
        def changed(phase):
            count=np.bincount(h[shifted&(h[:,6]==phase)&(arm>=2),0],minlength=self.seat.numel())
            return count
        early=changed(1);late=changed(-1)
        return dict(file=sha(path),rows=len(h),options=len(act),early=int(early.sum()),
                    late=int(late.sum()),both=int(((early>0)&(late>0)).sum()),
                    episodes=int(((early+late)>0).sum()))

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    if c.count%544 or c.count<544:raise ValueError("roster schedule")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+78167)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*8
    seats=np.repeat(seat,8)
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    probe=np.zeros((c.count,8,60),dtype="f")
    shape=rng.normal(size=(c.count,3,60)).astype("f")
    shape*=np.array([.75,1.5,2.5],dtype="f")[None,:,None]
    probe[:,2::2]=shape;probe[:,3::2]=-shape
    starts=rng.integers(1,7,c.count)
    ends=starts+rng.integers(1,5,c.count)
    spans=np.stack((starts,ends,ends+1),1)
    history=c.out/"intent.npz"
    np.savez_compressed(history,probe=probe,span=spans)
    save(c.out/"programs.json",dict(seat=seat.tolist(),start=starts.tolist(),reverse=ends.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=8,roots=c.count,actor=sha(c.actor),
        init=sha(c.init),hands="G81",lines=0,schema="antithetic-bids-1",bank=bank.rules_hash,
        blend=c.blend,network=sha(c.motif),bridge=sha("wave.py"),code=sha(__file__),
        intent=sha(history),memory=sha(Path(__file__).with_name("rolling_options.py")),
        engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json"),
        factors=["actor","rolling","antithetic-.75","antithetic-1.5","antithetic-2.5"]))
    learner=Scenario(c,bank,seats,probe.reshape(n,60),np.repeat(spans,8,0))
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("PORTFOLIO",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=8,details=True,reserve=True,basket=True,origin=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,8)
    winner=result[:,1].reshape(c.count,8)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    values=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))
    rows=values[ok]
    stats=learner.seal(c.out)
    delta=rows[:,2::2]-rows[:,3::2]
    stats.update(disagreements=(delta!=0).sum(0).tolist(),rescued=int(((rows[:,:2].max(1)==0)&(rows[:,2:].max(1)==1)).sum()),
                 cut=int(((rows[:,:2].min(1)==1)&(rows[:,2:].min(1)==0)).sum()))
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=rows.sum(0).tolist(),timing=t,trajectory=stats))
    print("SEALED",int(ok.sum()),rows.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","actor","bank","motif"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--blend",type=float,required=True)
    run(p.parse_args())
