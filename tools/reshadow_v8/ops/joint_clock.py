"""A plan-dependent causal veto and a same-turn recurrent executor.

An offer loses authorization when the same network, with its latent plan
dropped, wants the change at least as much. No conditions on a card, deck,
action kind, hand cost, target, reward bonus or audit answer.
"""
from pathlib import Path
import numpy as np
import torch
from wave import save,sha
from frontier import parser,collect
from temporal_options import advance_history
from clock_actor import ClockActor
from whole_turn import load_finish,confidence,SPAN,EVENT


class Joint(ClockActor):
    def __init__(self,c):
        super().__init__(c)
        self.expose_clock=True
        from wave import V8RuleBank
        rules=V8RuleBank.from_json(c.bank).rules_hash
        self.finish,self.audit=load_finish(c.finish,sha(c.init),rules)
        self.threshold=float(np.log(self.audit["calibration"]["threshold"]))

    def allocate(self,n,seed):
        super().allocate(n,seed)
        self.recent=torch.zeros(n,SPAN,EVENT,device="cuda")
        self.last=torch.full_like(self.z,-1)
        self.modified=torch.full_like(self.z,-1)
        self.closed=torch.zeros(8,dtype=torch.long,device="cuda")
        self.touched=torch.zeros_like(self.closed)
        self.mode_map=torch.tensor([0,0,1,1,1,4,5,1],device="cuda")
        self.receipts=[]

    def dispatch(self,j,arm,turn,args,solver):
        gs,x,y,ep,pad,base,history=args
        # Each plan is predicted once and retained. Arm 1 has no clock.
        mode=self.mode_map[arm]
        turn=turn.long()
        recent=torch.where((turn==self.last[j])[:,None,None],self.recent[j],0.)
        intent=self.decide(j,mode,turn,args,solver)
        enough=torch.where(arm==4,self.influence>.75,self.influence>0.)
        enough=torch.where(arm==2,True,enough)
        enough&=(arm!=7)|(self.modified[j]!=turn)
        planned=torch.where(enough,intent,base)
        d,gate,rank=self.finish(gs,x,y,ep,pad,base,recent)
        utility=confidence(d,gate)
        act=rank.argmax(1)
        execute=(utility>self.threshold)&(arm!=0)
        selected=torch.where(execute,act,planned)
        actual=torch.where(solver>=0,solver,selected)
        event=(planned!=base)&~execute&(solver<0)
        self.modified[j]=torch.where(event,turn,self.modified[j])
        self.last[j]=turn
        rows=torch.arange(len(j),device=j.device)
        move=y[rows,actual]
        note=torch.cat((gs,move[:,:16],move[:,172:]),1)
        self.recent[j]=torch.cat((recent[:,1:],note[:,None]),1)
        self.hist[j]=advance_history(history,gs,move,y[rows,base])
        self.closed.scatter_add_(0,arm,(execute&(solver<0)).long())
        self.touched.scatter_add_(0,arm,event.long())
        # Record the selected clocks and vetoes privately, before the
        # engine reveals the outcome. They are not features of future turns.
        self.receipts.append(torch.stack((j,turn,base,intent,planned,act,selected,actual,
            execute,self.influence,self.initiation,utility,self.z[j],self.end[j]),1).float().cpu().numpy())
        return selected

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        game=q[:,0].long();arm=game%self.args.branches
        own=(q[:,1]==self.focal[game//self.args.branches])&(q[:,3]>1)
        idx=torch.nonzero(own,as_tuple=True)[0]
        out=base.clone()
        if not len(idx):return out
        j=game[idx]
        act=torch.cat((legal[idx],effects[idx]),2).half().float()
        obj=torch.cat((x[idx],entities[idx]),2).half().float()
        args=(g[idx].half().float(),obj,act,ep[idx],pad[idx],base[idx],self.hist[j])
        out[idx]=self.dispatch(j,arm[idx],q[idx,4],args,q[idx,5].long())
        return out

    def close(self,c):
        self.seal(c)
        tape=np.concatenate(self.receipts)
        np.savez_compressed(c.out/"assigned.npz",rows=tape)
        save(c.out/"sequence.json",dict(seed=c.seed,asset=sha(c.finish),teacher=sha(c.clock),
            rollouts=sha(c.out/"assigned.npz"),planned=self.touched.tolist(),terminal=self.closed.tolist(),
            steps=len(tape),scope="raw, finish, combined, conditional, stronger veto, duration high, duration low, one per turn"))


if __name__=="__main__":
    p=parser()
    for k in ("options","clock","finish"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--start",type=int,default=5);p.add_argument("--budget",type=int,default=0)
    c=p.parse_args()
    if c.branches!=8 or c.roots%544 or c.budget!=0:raise ValueError("unassisted matched grid")
    actor=Joint(c);collect(c,actor);actor.close(c)

