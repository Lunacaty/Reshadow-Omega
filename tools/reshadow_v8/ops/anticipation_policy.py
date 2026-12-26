"""R134. Test the future-change representation in natural games. All seats
use the same R127 relay. One challenger may revise a pre-relay action,
never a fixed card/turn or a step during an accepted closing sequence.
"""
import argparse
from pathlib import Path
from copy import copy
import numpy as np
import torch
from neural_duel import run,Match,read,sha
from suffix_free import Pilot
from branch_exchange import embed
from proof_market import Proof,context
from physical_innovation import Bridge,REV,value

class Preview(Match):
    public_extra=True
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        p=copy(c);p.candidate=c.suffix
        self.relay=Pilot(p,bank,owner,np.ones_like(active),rivals);self.relay.training=False
        self.relay.seen=self.seen
        q=torch.load(c.candidate,map_location="cpu",weights_only=True)
        origin=q["metadata"];live=origin["live"]
        if (origin['version']!=REV or origin["driver"]!=sha(Path(__file__).with_name("physical_innovation.py"))
           or live["bank"]!=bank.rules_hash or live["actor"]!=sha(c.direct) or live["finish"]!=sha(c.finish)
           or live["weights"]!=sha(c.suffix) or live["proof"]!=sha(c.proof)
           or live["rivals"]!=[sha(z)for z in c.rivals] or live["clock"]!=sha(c.clock)
           or live["teacher"]!=sha(c.teacher) or c.seed in (live["seed"],origin["world"]["seed"])
           or live["suffix"]!=sha(Path(__file__).with_name("suffix_free.py"))
           or any(origin[k]["split"]!="train"for k in ("live","world"))):
            raise ValueError("unrelated policy or registry")
        self.crit,self.clock=context(c.clock,c.teacher)
        self.proofs=[];raw=torch.load(c.proof,map_location="cpu",weights_only=True)
        for st in raw["states"]:
            n=Proof(351,raw["info"]["width"]);n.load_state_dict(st);self.proofs.append(n.cuda().eval())
        self.models133=[]
        for st in q["weights"]:
            m=Bridge();m.load_state_dict(st);self.models133.append(m.cuda().eval())
        self.scale=q["scale"].cuda();self.offset=q["center"].cuda()
        self.bound=max(.015,float(q["cut"]))  # positive advantage or abstain
        self.closed=torch.as_tensor(~active,device="cuda")
        self.requests=[]
        if c.mode=="collect":self.training_data=self.audit
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,b,prior=pack
        _,ref,_,_,_=self.relay.advance_pair(pack,uid,t,locked)
        play=ref.clone()
        role=torch.ones_like(t);p=torch.zeros_like(t,dtype=torch.float)
        j=torch.where(~self.closed[uid] & ~locked & (self.relay.live[uid]<0))[0]
        if len(j):
            e=x.shape[1];a=y.shape[1]
            v=self.semantics[j].half().float()
            xx=torch.cat((x[j],v[:,:e]),2);yy=torch.cat((y[j],v[:,e:]),2)
            z=embed(self.crit,self.clock,ctx[j,:15],xx,yy,ep[j],pad[j],ref[j]).half().float()
            rating=torch.stack([p(z).sigmoid()for p in self.proofs]).mean(0)
            q=((torch.cat((z,rating),-1)-self.offset)/self.scale).clamp(-5,5)
            sign,details=value(self.models133,q)
            log=prior[j].masked_fill(pad[j],-torch.inf)
            log.scatter_(1,ref[j,None],-torch.inf)
            allow=torch.zeros_like(pad[j]).scatter_(1,log.topk(min(3,a),dim=1).indices,True)&torch.isfinite(log)
            r,idx=sign.masked_fill(~allow,-torch.inf).max(1)
            gate=r>=self.bound
            k=j[gate];play[k]=idx[gate];self.closed[uid[k]]=True;p[k]=r[gate]
            if hasattr(self,"training_data")and len(k):
                h=torch.stack((uid[k],t[k],self.seen[uid[k]],ref[k],play[k]),1)
                self.requests.append((h.int().cpu().numpy(),z[gate,idx[gate]].half().cpu().numpy(),
                      details[gate,idx[gate]].half().cpu().numpy(),r[gate].cpu().numpy()))
        return ref,play,self.past[uid],role,p
    def audit(self,root,games,ctrl,play,seat):
        if not self.requests:return dict(acts=0)
        h,x,q,est=map(np.concatenate,zip(*self.requests))
        assert (play[h[:,0]//2]==h[:,0]).all() and len(np.unique(h[:,0]))==len(h)
        v=games[np.stack((ctrl,play),1),1]
        payoff=np.where(v==-2,.5,(v==seat[:,None]).astype("f"))
        p=root/"probe.npz";np.savez_compressed(p,h=h,x=x,pred=q,estimate=est,payoffs=payoff)
        return dict(acts=len(h),cut=self.bound,mean=float(est.mean()),sha=sha(p))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","suffix","teacher","clock","proof"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True);p.add_argument("--qualifier",type=Path)
    c=p.parse_args();c.expected=REV;c.public_futures=True;c.variant="preview-134"
    c.scope="First physical decision from forecast trajectories; both sides use R127, no forward search"
    c.manifest=dict(proposer=sha(__file__),proof=sha(c.proof),teacher=sha(c.teacher),clock=sha(c.clock),
                    suffix=sha(c.suffix),credit=sha(Path(__file__).with_name("physical_innovation.py")))
    if c.mode=="direct":
        pre=read(c.qualifier/"protocol.json")
        if pre["version"]!=c.variant or any(pre[k]!=v for k,v in c.manifest.items()):raise ValueError("driver changed")
    run(c,Preview)
