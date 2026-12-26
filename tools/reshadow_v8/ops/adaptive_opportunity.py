"""R116: translate the learned reply forecast into a revisable open loop.
All features are available to the actor. The control never receives a
modification, and an existing verified terminal response always takes priority.
No search at inference. Calibrate full-game credit at the first divergence.
"""
from pathlib import Path
import argparse
import numpy as np
import torch
from neural_duel import Match,run,read,sha
from branch_exchange import embed
from proof_market import REV,Proof,context,score

class Flexible(Match):
    public_extra=True
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        p=torch.load(c.candidate,map_location="cpu",weights_only=True)
        d=p["info"]
        if not (d["version"]==REV and d["clock"]==sha(c.clock)and d["teacher"]==sha(c.teacher)
                and d["driver"]==c.manifest["training_driver"]and d["embed"]==c.manifest["valuation"]
                and all(o["bank"]==bank.rules_hash and o["actor"]==sha(c.direct)
                and o["finish"]==sha(c.finish)and o["seed"]!=c.seed for o in d["origins"])):
            raise ValueError("unmatched public forecaster")
        self.world,self.trigger=context(c.clock,c.teacher)
        self.pool=[]
        for s in p["states"]:
            n=Proof(d["features"],d["width"]);n.load_state_dict(s);self.pool.append(n.cuda().eval())
        self.cut=max(.01,float(d["cut"]))
        self.past=torch.zeros((len(owner),4),device="cuda",dtype=torch.long)
        self.keep=c.mode=="collect"
        if self.keep:self.rows=[];self.training_data=self.report
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,mask,base,prior=pack
        prev=self.past[uid].clone()
        out=base.clone();role=torch.ones_like(t);conf=torch.zeros_like(t,dtype=torch.float32)
        # One revision per reply, up to three changes. A new action must
        # independently earn its place; yesterday's plan cannot force a move.
        can=(self.arm[uid]>0)&~locked&(prev[:,1]<t)&(prev[:,0]<3)
        can&=(prev[:,0]==0)|(t<=prev[:,2])
        j=torch.where(can)[0]
        if len(j):
            e=x.shape[1];extra=self.semantics[j].half().float()
            ent=torch.cat((x[j],extra[:,:e]),2);act=torch.cat((y[j],extra[:,e:]),2)
            z=embed(self.world,self.trigger,ctx[j,:15],ent,act,ep[j],mask[j],base[j])
            pred=torch.stack([n(z).sigmoid()for n in self.pool])
            avg=pred.mean(0)
            # Train-time comparison is between a small set of runner-ups;
            # don't exploit a maximum over many unobserved action types.
            pr=prior[j].masked_fill(mask[j],-torch.inf)
            pr.scatter_(1,base[j,None],-torch.inf)
            allowed=torch.zeros_like(mask[j]).scatter_(1,pr.topk(min(3,pr.shape[1]),dim=1).indices,True)
            val=score(pred).masked_fill(~allowed|~torch.isfinite(pr),-torch.inf)
            high,pick=val.max(1)
            yes=torch.where(high>=self.cut)[0]
            if len(yes):
                a=j[yes];m=pick[yes]
                v=avg[yes,m];old=prev[a].clone()
                later=v[:,3:5].sum(1)>v[:,2]
                out[a]=m;role[a]=torch.where(later,1,2);conf[a]=high[yes]
                prev[a,0]+=1;prev[a,1]=t[a]
                # Keep the initial horizon fixed; stop if the current public
                # state predicts a shorter harvest or the response is terminal.
                horizon=t[a]+torch.where(later,2,0)
                prev[a,2]=torch.where(old[:,0]==0,horizon,torch.minimum(old[:,2],horizon))
                prev[a,3]=torch.where(old[:,0]==0,t[a],old[:,3])
                if self.keep:
                    h=torch.stack((uid[a],t[a],self.seen[uid[a]],base[a],m,old[:,0],role[a],prev[a,2],prev[a,3]),1)
                    prob=torch.stack((high[yes],prior[a,base[a]],prior[a,m],(~mask[a]).sum(1).float()),1)
                    aux=torch.cat((prob,v,pred[:,yes,m].std(0,unbiased=False)),1)
                    self.rows.append((h.int().cpu().numpy(),z[yes,m].half().cpu().numpy(),aux.cpu().numpy()))
        return base,out,prev,role,conf
    def report(self,root,games,ctrl,play,seat):
        if not self.rows:return dict(rows=0)
        h,x,z=map(np.concatenate,zip(*self.rows))
        i=h[:,0]//2;first=h[:,5]==0
        if (not np.array_equal(h[:,0],play[i])or first.sum()!=len(np.unique(i))or
            len(np.unique(h[:,:2],axis=0))!=len(i)or np.any(h[:,1]-h[:,8]>2)):
            raise ValueError("bad episode mask")
        who=games[np.stack((ctrl[i],play[i]),1),1]
        values=np.where(who==-2,.5,(who==seat[i,None]).astype("f"))
        f=root/"active.npz";np.savez_compressed(f,h=h,feature=x,projection=z,score=values)
        a=values[first];b=z[first]
        return dict(rows=len(i),episodes=len(a),file=sha(f),expected=float(b[:,0].sum()),
            actual=float((a[:,1]-a[:,0]).sum()),revised=int((h[:,5]==1).sum()),again=int((h[:,5]==2).sum()))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","clock","teacher"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True);p.add_argument("--qualifier",type=Path)
    c=p.parse_args()
    c.public_futures=True;c.variant="adaptive-opportunity-116"
    c.expected=REV
    c.scope="The outcome forecaster may adapt on at most two subsequent unlocked turns. Zero simulation on either arm."
    src=Path(__file__).parent
    c.manifest=dict(executor=sha(__file__),training_driver=sha(src/"proof_market.py"),valuation=sha(src/"branch_exchange.py"),
        teacher_code=sha(src/"common_outcomes.py"),clock_code=sha(src/"deliberation_clock.py"),auxiliaries=[sha(c.clock),sha(c.teacher)])
    if c.mode=="direct":
        old=read(c.qualifier/"protocol.json")
        if old["version"]!=c.variant or any(old[k]!=v for k,v in c.manifest.items()):raise ValueError("changed blind actor")
    run(c,Flexible)
