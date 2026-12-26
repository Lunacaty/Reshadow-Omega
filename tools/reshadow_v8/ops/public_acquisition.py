"""R111: an online, one-move acquisition test for the causal opportunity model.

No solver, projected state or counterfactual action at decision time. A fresh
pair is asked for one publicly observable divergence at a time. Rejected
programs can collect training evidence, never advance as certified weights.
"""
from pathlib import Path
import argparse
import torch
import numpy as np
from neural_duel import Match,run,read,sha
from common_outcomes import CommonWorld
from deliberation_clock import Clock
from branch_exchange import Exchange,embed,mean

class Prospect(Match):
    public_extra=True
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        p=torch.load(c.candidate,map_location="cpu",weights_only=True);d=p["description"]
        if (p["version"]!=c.expected or d['bank']!=bank.rules_hash or d['actor']!=sha(c.direct)
            or d['finish']!=sha(c.finish) or c.seed in (d['start_seed'],d.get('second',{}).get('start_seed'))
            or d['teacher']!=sha(c.teacher) or d['clock']!=sha(c.clock) or p["driver"]!=c.manifest['training_driver']
            or d['teacher_code']!=c.manifest['teacher_code'] or d['clock_code']!=c.manifest['clock_code']):
            raise ValueError("unexpected opportunity learner")
        t=torch.load(c.teacher,map_location="cpu",weights_only=True)
        self.world=CommonWorld(t["width"],t["modes"])
        self.world.load_state_dict(t["state"]);self.world.cuda().eval()
        k=torch.load(c.clock,map_location="cpu",weights_only=True)
        self.trigger=Clock(k["width"])
        self.trigger.load_state_dict(k["net"]);self.trigger.cuda().eval()
        self.pool=[]
        for s in p["states"]:
            n=Exchange(p["features"],p["width"])
            n.load_state_dict(s);self.pool.append(n.cuda().eval())
        # This is a NEW online selection policy: it may abstain now and
        # reconsider later. Its authorizations come from new paired games.
        self.cut=max(.012,float(p['cuts']['ordinary']))
        self.keep=c.mode=="collect"
        if self.keep:
            self.samples=[]
            self.training_data=self.report
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,mask,base,_=pack
        prev=self.past[uid].clone();out=base.clone()
        conf=torch.zeros_like(t,dtype=torch.float32)
        use=(self.arm[uid]>0)&(prev[:,0]==0)&~locked&(y[:,0,0]>=0)
        j=torch.where(use)[0]
        if len(j):
            e=x.shape[1];extra=self.semantics[j].half().float()
            entities=torch.cat((x[j],extra[:,:e]),2)
            actions=torch.cat((y[j],extra[:,e:]),2)
            z=embed(self.world,self.trigger,ctx[j,:15],entities,actions,ep[j],mask[j],base[j])
            v=torch.stack([mean(n(z))[...,0]for n in self.pool])
            est=v.mean(0);unc=v.std(0,unbiased=False)
            val=(est-.75*unc).masked_fill(mask[j],-torch.inf)
            val.scatter_(1,base[j,None],-torch.inf)
            high,pick=val.max(1)
            yes=torch.where(high>=self.cut)[0]
            if len(yes):
                sel=j[yes];m=pick[yes]
                out[sel]=m;prev[sel,0]=1;conf[sel]=high[yes]
                if self.keep:
                    head=torch.stack((uid[sel],t[sel],self.seen[uid[sel]],base[sel],m),1)
                    self.samples.append((head.int().cpu().numpy(),z[yes,m].half().cpu().numpy(),
                        torch.stack((high[yes],est[yes,m],unc[yes,m]),1).cpu().numpy()))
        return base,out,prev,torch.ones_like(t),conf
    def report(self,root,games,ctrl,play,seat):
        if not self.samples:return dict(rows=0)
        h,x,z=map(np.concatenate,zip(*self.samples))
        i=h[:,0]//2
        if not np.array_equal(h[:,0],play[i])or len(i)!=len(set(i)):raise ValueError("not an isolated exposure")
        who=games[np.stack((ctrl[i],play[i]),1),1]
        score=np.where(who==-2,.5,(who==seat[i,None]).astype("f"))
        f=root/"active.npz"
        np.savez_compressed(f,h=h,feature=x,projection=z,score=score)
        return dict(rows=len(i),file=sha(f),expected=float(z[:,0].sum()),actual=float((score[:,1]-score[:,0]).sum()))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","clock","teacher"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True);p.add_argument("--qualifier",type=Path)
    c=p.parse_args()
    c.public_futures=True;c.variant="neural-acquisition-111"
    c.expected=read(c.candidate.parent/"summary.json")['version']
    names={"overlap-exchange-108":"branch_exchange.py","stratified-exchange-110":"stratified_exchange.py"}
    c.scope="At most one change on a new real public state outside locked closures. Zero simulation on either arm."
    src=Path(__file__).parent
    c.manifest=dict(executor=sha(__file__),training_driver=sha(src/names[c.expected]),valuation=sha(src/"branch_exchange.py"),
        teacher_code=sha(src/"common_outcomes.py"),clock_code=sha(src/"deliberation_clock.py"),auxiliaries=[sha(c.clock),sha(c.teacher)])
    if c.mode=="direct":
        old=read(c.qualifier/"protocol.json")
        if old["version"]!=c.variant or any(old[k]!=v for k,v in c.manifest.items()):raise ValueError("changed blind actor")
    run(c,Prospect)
