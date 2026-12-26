"""R131. Controlled opportunity exposure. The E260 + R127 non-search
policy closes both games. After one publicly chosen alternate at a preset
clock, the physical game proceeds freely; compare later information sets
as well as final score. No hypothetical, hidden or deck-specific features.
"""
import argparse,json
from pathlib import Path
import torch
import numpy as np
from neural_duel import run,sha,read,Match
from suffix_free import Pilot
from suffix_event import REV
from episode_memory import encode_state,encode_act
from branch_exchange import embed
from proof_market import context,Proof,score

class Exposure(Pilot):
    public_extra=True
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,np.ones_like(active),rivals)
        self.training=False
        z=torch.load(c.proof,map_location="cpu",weights_only=True)
        meta=z["info"]
        if (meta["driver"]!=sha(Path(__file__).with_name("proof_market.py")) or
            meta["teacher"]!=sha(c.teacher) or meta["clock"]!=sha(c.clock) or
            any(o["bank"]!=bank.rules_hash or o["actor"]!=sha(c.direct) or o["finish"]!=sha(c.finish)
                or o["seed"]==c.seed for o in meta["origins"])):raise ValueError("different proposer")
        self.crit,self.clock=context(c.clock,c.teacher);self.proofs=[]
        for st in z["states"]:
            m=Proof(meta["features"],meta["width"]);m.load_state_dict(st);self.proofs.append(m.cuda().eval())
        self.fired=torch.as_tensor(~active,device="cuda")
        gen=np.random.default_rng(c.seed^31819731)
        # Independent of the playable hand and deal. Jitter start time and
        # request index so proposals include late selections within a turn.
        self.start=torch.as_tensor(gen.integers(1,8,size=len(active)),device="cuda")
        self.skip=torch.as_tensor(gen.integers(0,3,size=len(active)),device="cuda")
        self.rand=torch.as_tensor(gen.random(len(active)),device="cuda")
        self.last=torch.zeros(len(active),device="cuda",dtype=torch.long)
        self.visits=[];self.exposures=[]
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,b,prior=pack
        _,ref,_,role,conf=super().advance_pair(pack,uid,t,locked)
        play=ref.clone()
        v=torch.where(self.last[uid]!=t)[0]
        if len(v):
            h=torch.stack((uid[v],t[v],self.seen[uid[v]]),1)
            world=encode_state(ctx[v,:15],x[v],ep[v])
            self.visits.append((h.int().cpu().numpy(),world.half().cpu().numpy()))
            self.last[uid[v]]=t[v]
        # Both arms use the same causal pilot. Do not override a suffix
        # already being executed or future actions after the intervention.
        can=~self.fired[uid] & ~locked & (t>=self.start[uid]) & (self.live[uid]<0)
        j=torch.where(can & (self.skip[uid]<=0))[0]
        self.skip[uid[can]]-=1
        if len(j):
            a=y.shape[1];e=x.shape[1]
            ex=self.semantics[j].half().float()
            ent=torch.cat((x[j],ex[:,:e]),2)
            act=torch.cat((y[j],ex[:,e:]),2)
            pub=embed(self.crit,self.clock,ctx[j,:15],ent,act,ep[j],pad[j],ref[j])
            q=torch.stack([m(pub).sigmoid()for m in self.proofs])
            pr=prior[j].masked_fill(pad[j],-torch.inf)
            pr.scatter_(1,ref[j,None],-torch.inf)
            sub=torch.zeros_like(pad[j]).scatter_(1,pr.topk(min(3,a),dim=1).indices,True)&torch.isfinite(pr)
            utility=score(q).masked_fill(~sub,-torch.inf)
            r=torch.arange(len(j),device=j.device)
            best=utility.argmax(1)
            p=.55*torch.nn.functional.one_hot(best,a).float()+.30*pr.masked_fill(~sub,-torch.inf).softmax(1)+.15*sub.float()/sub.sum(1,keepdim=True)
            chosen=(p.double().cumsum(1)<self.rand[uid[j],None]).sum(1).clamp_max(a-1)
            chosen=torch.where(sub[r,chosen],chosen,best)
            assert (chosen!=ref[j]).all() and (p[r,chosen]>0).all()
            play[j]=chosen;self.fired[uid[j]]=True
            conf[j]=p[r,chosen];role[j]=1
            h=torch.stack((uid[j],t[j],self.seen[uid[j]],ref[j],chosen,
                self.start[uid[j]],best,(~pad[j]).sum(1)),1)
            s=torch.stack((p[r,chosen],prior[j,ref[j]],prior[j,chosen],utility[r,chosen]),1)
            self.exposures.append((h.int().cpu().numpy(),pub[r,chosen].half().cpu().numpy(),
                torch.cat((s,q[:,r,chosen].mean(0)),1).cpu().numpy()))
        return ref,play,self.past[uid],role,conf
    def training_data(self,root,games,ctrl,play,seat):
        h,x,s=map(np.concatenate,zip(*self.exposures))
        k,world=map(np.concatenate,zip(*self.visits))
        v=games[np.stack((ctrl,play),1),1];assert not (v==-1).any()
        payoff=np.where(v==-2,.5,(v==seat[:,None]).astype("f"))
        ix=h[:,0]//2;assert np.array_equal(play[ix],h[:,0])and len(set(ix))==len(h)
        assert np.isfinite(x).all() and np.isfinite(s).all() and (s[:,0]>0).all()
        future=np.zeros((len(h),2,3,world.shape[1]),dtype=np.float16)
        ok=np.zeros(future.shape[:-1],bool)
        slot={tuple(x[:2]):i for i,x in enumerate(k)}
        assert len(slot)==len(k)
        for i,row in enumerate(h):
            for arm,idx in enumerate((ctrl[ix[i]],play[ix[i]])):
                for t in range(3):
                    nxt=slot.get((idx,row[1]+1+t))
                    if nxt is not None:
                        future[i,arm,t]=world[nxt];ok[i,arm,t]=True
        f=root/"probe.npz"
        np.savez_compressed(f,h=h,x=x,pred=s,future=future,available=ok,payoffs=payoff)
        return dict(sha=sha(f),exposures=len(h),early=int((h[:,1]<=4).sum()),
            matched=ok.all(1).sum(0).tolist(),novel=int((h[:,6]!=h[:,4]).sum()))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","teacher","clock","proof"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    c=p.parse_args()
    c.expected=REV;c.public_futures=True;c.variant="exposure-131";c.mode="collect";c.explore=True
    c.manifest=dict(proposer=sha(__file__),proof=sha(c.proof),teacher=sha(c.teacher),clock=sha(c.clock),
                    suffix=sha(Path(__file__).with_name("suffix_free.py")))
    c.scope="randomized single physical exposure, E260+R127 on both arms; training source only"
    run(c,Exposure)
