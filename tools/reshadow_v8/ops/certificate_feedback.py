"""R94. Training-only counterfactuals from the student's own disagreements.
An episode belongs to one randomized query threshold decided at the outset.
No advisor sees the result of the paired game; the relation is joined only
once both trajectories are sealed. A missed feasibility gate cannot qualify
this policy for an independent test.
"""
from pathlib import Path
import argparse
import numpy as np
import torch
from certificate_duel import DirectCertificate,nominate,run,VERSION,sha

class Feedback(DirectCertificate):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        cells=np.random.default_rng(c.seed+837421).permutation(c.count)%2
        self.strata=cells
        self.level=torch.as_tensor(np.where(cells,self.cut,.065).astype("f").repeat(2),device="cuda")
        self.lessons=[]
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,base,lp=pack
        past=self.past[uid].clone()
        act=base.clone();conf=torch.zeros(len(uid),device=uid.device)
        # Both sides individually nominate before any edit. The control
        # records the same exact public menu even though it stays direct.
        k=torch.where((past[:,0]==0)&(y[:,0,0]>=0))[0]
        if len(k):
            p,now=self.student(ctx[k,:15],x[k],y[k],ep[k],pad[k])
            alt,score=nominate(p,now,pad[k],base[k])
            z=torch.where(score>=self.level[uid[k]])[0];v=k[z];lane=uid[v]
            passed=self.arm[lane]>0
            act[v[passed]]=alt[z[passed]];past[v,0]=1.;conf[v]=score[z]
            if len(z):
                h=torch.stack((lane,t[v],self.seen[lane],base[v],alt[z],locked[v],
                               (~ep[v]).sum(1),(~pad[v]).sum(1)),1)
                pred=torch.cat((p[z,base[v]],p[z,alt[z]],now[z,None],score[z,None],
                                lp[v,base[v]][:,None],lp[v,alt[z]][:,None]),1)
                # Keep records from both players for pre-decision parity;
                # logits are not training inputs to the new sibling actor.
                self.lessons.append((h.int().cpu().numpy(),pred.half().cpu().numpy(),ctx[v,:16].half().cpu().numpy(),
                    x[v][~ep[v]].half().cpu().numpy(),y[v][~pad[v]].half().cpu().numpy()))
        return base,act,past,torch.full_like(t,2),conf

    def training_data(self,root,games,ctrl,play,seat):
        h,q,g,x,y=[np.concatenate(col) for col in zip(*self.lessons)]
        np.savez_compressed(root/"raw_feedback.npz",h=h,g=g,x=x,y=y,proposal=q,assignment=self.strata)
        if len(np.unique(h[:,0]))!=len(h):raise ValueError("more than one student action")
        order=np.argsort(h[:,0]//2*2+(h[:,0]%2==seat[h[:,0]//2]))
        pair=order.reshape(-1,2)
        a,b=pair.T
        if (np.any((h[a,0]^1)!=h[b,0]) or np.any(h[b,0]%2!=seat[h[b,0]//2]) or
            not np.array_equal(h[a,1:],h[b,1:]) or not np.array_equal(g[a],g[b])):
            raise ValueError("unmatched public positions")
        def pick(z,k):
            n=h[:,k];off=n.cumsum()-n
            def ids(r):
                length=n[r]
                return np.repeat(off[r]-(length.cumsum()-length),length)+np.arange(length.sum())
            i=ids(a);j=ids(b)
            if not np.array_equal(z[i],z[j]):raise ValueError("different student menu")
            return z[j]
        eid=h[b,0]//2
        win=games[np.stack((ctrl[eid],play[eid]),1),1]
        value=np.where(win==-2,.5,(win==seat[eid,None]).astype('f'))
        margin=value[:,1]-value[:,0]
        def tally(mask):
            z=margin[mask]
            return dict(n=len(z),gain=int((z>0).sum()),loss=int((z<0).sum()),net=float(z.sum()))
        path=root/"feedback.npz"
        np.savez_compressed(path,h=h[b],proposal=q[b],g=g[b],x=pick(x,6),y=pick(y,7),
                            score=value,group=self.strata[eid],assignment=self.strata)
        return dict(file=sha(path),rows=len(a),wide=tally(self.strata[eid]==0),default=tally(self.strata[eid]==1),
                    corroboration=float(np.max(np.abs(q[b]-q[a]))),thresholds=[.065,self.cut])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args()
    c.public_futures=True;c.expected=VERSION;c.variant="student-feedback-94";c.explore=True
    c.scope="On-policy training feedback only. Randomized confidence strata, no branching or teacher."
    c.manifest=dict(active_feedback=sha(__file__),clock=sha(Path(__file__).with_name("time_policy.py")),
            decision=sha(Path(__file__).with_name("certificate_duel.py")),forecast=sha(Path(__file__).with_name("certificate_value.py")))
    run(c,Feedback)
