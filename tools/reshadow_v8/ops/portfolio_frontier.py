"""Train-grid option diversity over public rule outcomes; terminal conversion is shared.

The same conservation/deployment programs operate on every legal construction.
These are search proposals, not rules of the learned player.
"""
import numpy as np
import torch
from frontier import parser, collect
from public_options import PublicOptions


class Portfolio(PublicOptions):
    def guide(self, d):
        data=super().guide(d)
        rng=np.random.default_rng(self.args.seed+285103)
        # Sample an investment horizon before the first hand is seen.
        self.window=rng.integers(8,13,len(data))
        self.coeff=rng.standard_normal((len(data),24)).astype("f")
        self.rates=rng.uniform(.5,1.5,len(data)).astype("f")
        self.options=None
        return data

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        if self.options is None:
            self.options=[torch.as_tensor(z,device=q.device,dtype=g.dtype)
                          for z in (self.window,self.coeff,self.rates)]
        ids=q[:,0].long()
        arm=ids[:,None]%self.args.branches
        mode=(arm-1)%7
        deadline,weights,rates=[z[ids] for z in self.options]
        holding=q[:,4:5]<deadline[:,None]
        play=legal[:,:,0]>0
        attack=legal[:,:,6]>0
        trade=attack & (legal[:,:,13]>0)
        fuse=legal[:,:,2]>0
        pick=legal[:,:,0]<0
        own=(x[:,:,0]>0)&~ep
        hand=own & (x[:,:,1]>0)
        hostile=~own & ~ep & (x[:,:,2]>0)
        danger=((hostile*x[:,:,7]).sum(1,keepdim=True)>=g[:,1:2])
        wait=holding & (~danger | (mode==3))
        cheap=(10*legal[:,:,8]).clamp(min=0)
        discount=(effects[:,:,16]-legal[:,:,8]).clamp(min=0)
        portable=1/(1+cheap)+discount*.9 >= .62
        scales=effects[:,:,1]>0
        reach=effects[:,:,0]>0
        bounce=effects[:,:,2]>0
        ramp=effects[:,:,8]>0
        refill=effects[:,:,3]>0
        renew=effects[:,:,21]>0
        exchange=effects[:,:,4]>0
        scale_later=reach & scales
        timing=(effects[:,:,10]>0)
        pending=timing & (effects[:,:,10]>g[:,8:9]+.1001)
        periodic=effects[:,:,12]>0
        # A repeatable effect creates two feasible plans: spend it now, or
        # keep it available while exercising other actions. The choice is
        # settled by the two actual terminal results.
        repeatable=periodic & (effects[:,:,22]>0)
        convertible=(effects[:,:,19]>0)
        can_copy=(hand & (entities[:,:,13]>0)).any(1,keepdim=True)
        can_replace=(hand & (entities[:,:,4]>0)).any(1,keepdim=True)
        # Only compare public profiles. A future card outside the hand is
        # never queried. There is no construction-specific behavior.
        variable=portable | scale_later | renew | (ramp & refill)
        repeat=repeatable & (can_copy | (mode%2==0))
        lock=torch.where(mode==0,variable,
            torch.where(mode==1,variable|bounce|repeat,
            torch.where(mode==2,variable|ramp|repeat,
            torch.where(mode==3,variable|bounce|reach|repeatable,
            torch.where(mode==4,repeat|scale_later|renew,
            torch.where(mode==5,repeatable|variable|bounce,scale_later|repeat))))))
        # Only the resource reservation is shared through time. All legal
        # options are recomputed from the current field on each step.
        score=logits.clone()
        gate=play & pending & (mode!=0)
        reserved=play & lock & wait
        score=score + (play & timing & ~pending).float()*6.
        score=score - gate.float()*13.
        # For one sampled family conserve a possible attack until a joint
        # conversion. Actual wins must still come from unmodified games.
        reserve_face=wait & ((mode==3)|(mode==5))
        score=score.masked_fill(reserve_face & attack & ~trade,-1e4)
        score=score + (trade & wait & ((mode==2)|(mode==4))).float()*6.
        score=score + ((~wait) & play & exchange).float()*8.
        score=score - (play & renew & can_replace).float()*6.
        # Explore distinct successors, not an action index duplicated by
        # all the equivalent allocations of its materials.
        change=fuse & convertible
        merit=(effects*weights[:,None,:]).sum(2)/effects.square().sum(2).clamp_min(1).sqrt()
        old=score.masked_fill(~fuse,-1e4).amax(1,keepdim=True)
        market=9*merit - 2*legal[:,:,9] - 3*legal[:,:,141]
        best=market.masked_fill(~change,-1e4).amax(1,keepdim=True)
        alternatives=change & ((mode>=1)|(arm==0))
        score=torch.where(alternatives,old+market-best+rates[:,None],score)
        # Do not let material multiplicity bypass the opportunity to retain
        # a committed resource. Different arms can release it unconditionally.
        expensive=fuse & (legal[:,:,141]>.31)
        stock=wait & (mode==1) & expensive
        score=score.masked_fill(reserved|stock,-1e4)
        score=score+(pick & (mode==6)).float()*merit*3.
        return score.masked_fill(pad,-torch.inf).argmax(-1)


if __name__=="__main__":
    p=parser()
    p.add_argument("--start",type=int,default=5)
    p.add_argument("--budget",type=int,default=8)
    args=p.parse_args()
    if not 0<=args.budget<=128 or not 0<=args.start<=20:raise ValueError("forecast settings")
    collect(args,Portfolio(args))
