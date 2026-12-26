"""R127: free-play, revisable neural suffix. No engine at decision time.
One self-initiated episode; it can end early, and an existing endgame
solution is never overruled. Save all public triggers for on-policy use.
"""
import argparse
from pathlib import Path
import numpy as np
import torch
from neural_duel import Match,run
from suffix_event import REV,Route,pairs,combine,sha,read

class Pilot(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        z=torch.load(c.candidate,map_location="cpu",weights_only=True)
        if (z["version"]!=REV or z["driver"]!=sha(Path(__file__).with_name("suffix_event.py"))
            or any(s["bank"]!=bank.rules_hash or s["actor"]!=sha(c.direct) or s["finish"]!=sha(c.finish)
                   or s["seed"]==c.seed for s in z["data"])):
            raise ValueError("not the prescribed student")
        self.closed=torch.zeros_like(self.uid,dtype=torch.bool)
        self.live=torch.full_like(self.uid,-1,dtype=torch.long)
        self.components=[]
        for v in z["weights"]:
            model=Route()
            model.load_state_dict(v)
            self.components.append(model.cuda().eval())
        self.cut=float(z["cut"])
        self.center=z["center"].cuda();self.scale=z["std"].cuda()
        self.trace=[]
        self.training=c.mode=="collect"

    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,b,prior=pack
        active=self.arm[uid]!=0
        j=torch.where(active&(~self.closed[uid])&((self.live[uid]<0)|(t==self.live[uid])))[0]
        vote=b.clone();role=torch.full_like(b,2)
        conf=torch.zeros_like(t,dtype=torch.float)
        if len(j):
            u=uid[j]
            item=pairs(ctx[j],x[j],y[j],ep[j],b[j])
            ix=torch.arange(len(j),device=b.device)
            legal=~pad[j]
            legal[ix,b[j]]=False
            r,s,l=combine(self.components,((item-self.center)/self.scale).clamp(-6,6))
            follow=self.live[u]>=0
            val=torch.where(follow[:,None],s,r).masked_fill(~legal,-torch.inf)
            top,alt=val.topk(2)
            chosen=alt[:,0];best=top[:,0]
            gate=torch.where(follow,self.cut-1.,self.cut)
            accept=(best>gate)&(best>top[:,1])&~locked[j]
            conf[j]=best.sigmoid()
            vote[j]=torch.where(accept,chosen,b[j])
            self.live[u[accept]]=t[j[accept]]
            stop=(follow&~accept)|(accept&(l[ix,chosen]<0))
            self.closed[u[stop]]=True
            if self.training:
                h=torch.stack((u,t[j],self.seen[u],b[j],chosen,vote[j],locked[j],follow,
                               accept,(~pad[j]).sum(1)),1)
                self.trace.append((h.int().cpu().numpy(),item[ix,chosen].half().cpu().numpy(),
                   torch.stack((best,top[:,1].clamp_min(-40.),l[ix,chosen],prior[j,chosen]),1).half().cpu().numpy()))
        return b,vote,self.past[uid],role,conf
    def training_data(self,root,games,ctrl,play,seat):
        h,x,logit=[np.concatenate(p)for p in zip(*self.trace)]
        assert np.array_equal(h[:,0],play[h[:,0]//2]) and not np.any(h[:,6]&h[:,8])
        assert np.array_equal(h[:,8],(h[:,3]!=h[:,5]))
        assert len(np.unique(h[:,[0,2]],axis=0))==len(h)
        final=games[np.stack((ctrl,play),1),1]
        if (final==-1).any():raise ValueError("incomplete pilot")
        value=np.where(final==-2,.5,(final==seat[:,None]).astype('f'))
        fired=h[h[:,8]>0]
        groups=np.unique(fired[:,0]//2)
        extended=np.unique(fired[fired[:,7]>0,0]//2)
        net=value[:,1]-value[:,0]
        if not np.array_equal(groups,np.sort(fired[fired[:,7]==0,0]//2)):raise ValueError("consent duplicate")
        f=root/"probe.npz"
        np.savez_compressed(f,h=h,x=x,logit=logit,returns=value)
        return dict(sha=sha(f),offers=len(h),episodes=len(groups),edits=len(fired),
               extended=len(extended),extended_net=float(net[extended].sum()),cut=self.cut)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--qualifier",type=Path)
    c=p.parse_args()
    c.expected=REV;c.public_futures=True;c.variant="suffix-free-127"
    c.manifest=dict(proposer=sha(__file__),policy_kernel=sha(Path(__file__).with_name("suffix_event.py")))
    c.scope="unassisted physical comparison, one continuous suffix versus E260"
    if c.mode=="direct" and read(c.qualifier/"protocol.json")["proposer"]!=sha(__file__):raise ValueError("drift")
    run(c,Pilot)
