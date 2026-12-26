"""Collect terminal comparisons over public rule outcomes and inventory constraints.

The same optional conversion search is shared by ALL siblings, including the
reference. Random preferences are over effect channels, never card identities.
They generate proposals only and cannot award intermediate utility.
"""
from frontier import collect,parser
import numpy as np
import torch


class PublicOptions:
    extended=True
    shared_search=True

    def __init__(self,args):
        self.args=args
        self.options=None

    def guide(self,d):
        n,b=self.args.roots,self.args.branches
        r=np.random.default_rng(self.args.seed+1537)
        self.profiles=r.normal(size=(n*b,24)).astype('f')
        # Paired directions explore different transforms of the same items.
        self.profiles[1::2]=-self.profiles[0:2*(n*b//2):2]
        self.window=r.integers(6,12,size=n*b)
        self.tolerance=r.uniform(.51,.96,size=n*b)
        self.scale=r.uniform(1.,6.,size=n*b)
        return np.stack((np.repeat(d["seat"],b),np.full(n*b,self.args.start),
                         np.full(n*b,self.args.budget),np.full(n*b,255)),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        if self.options is None:
            self.options=[torch.as_tensor(z,device=q.device,dtype=g.dtype)
                          for z in (self.window,self.tolerance,self.scale,self.profiles)]
        ids=q[:,0].long()
        arms=ids[:,None]%self.args.branches
        typ=(arms-1)%7
        deadline,limit,strength,projection=[z[ids] for z in self.options]
        early=q[:,4:5]<deadline[:,None]
        plays=legal[:,:,0]>0
        attack=legal[:,:,6]>0
        fuse=legal[:,:,2]>0
        pick=legal[:,:,0]<0
        transform=effects[:,:,19]>0
        focus=legal[:,:,13]>0
        own=(x[:,:,0]>0)&~ep
        hand=own & (x[:,:,1]>0)
        hostile=~own & ~ep & (x[:,:,2]>0)
        threat=((hostile*x[:,:,7]).sum(1,keepdim=True)>=g[:,1:2])
        room=(g[:,10:11]<1)
        cheap=1/(1+10*legal[:,:,8].clamp(min=0))
        discount=(effects[:,:,16]-legal[:,:,8]).clamp(min=0)
        speed=(effects[:,:,20]>0) | (effects[:,:,0]>0)
        scales=effects[:,:,1]>0
        supply=(effects[:,:,7]>0)|(effects[:,:,3]>0)
        reuse=effects[:,:,2]>0
        flow=(effects[:,:,8]>0)|(effects[:,:,21]>0)
        converts=effects[:,:,4]>0
        periodic=effects[:,:,12]>0
        replicate=(hand & (entities[:,:,13]>0)).any(1,keepdim=True)
        # A visible repeated effect is an option under both expenditure and
        # reproduction. Try conserving the option or committing it immediately.
        engine=periodic & (replicate | (typ%2==0))
        portable=(cheap+discount>=limit[:,None])
        potent=(speed & scales) | (flow & supply)
        awaiting=effects[:,:,10] > g[:,8:9]+.10001
        productive=(effects[:,:,10]>0) & ~awaiting
        flexible=portable | potent
        # Probe independent and combined resource constraints. No outcomes
        # from a sibling are consulted until the whole cohort has finished.
        reserve=torch.where(typ==0,flexible,
                torch.where(typ==1,potent | reuse | engine,
                torch.where(typ==2,flexible | reuse | engine,
                torch.where(typ==3,periodic,
                torch.where(typ==4,flexible | speed | reuse,
                torch.where(typ==5,flexible | flow | engine,portable | reuse | speed))))))
        score=logits.clone()
        # Alternative transform outcomes share a single random direction for
        # the game. Condition the draw only on the rule content of each option.
        merit=(effects*projection[:,None,:]).sum(2)/effects.square().sum(2).clamp_min(1).sqrt()
        change=fuse & transform & (typ!=0)
        score=score + (change | (pick & (typ==3))).float()*merit*strength[:,None]
        # Match an operator with prerequisites in its public rule, or wait
        # for enough resources to execute the complete effect.
        sequencing=(typ!=0) & (typ!=3)
        score+=sequencing.float()*((productive & plays).float()*6-(awaiting & plays).float()*10)
        # Keep sale, reuse and optional releases in separate trajectories.
        stock=early & reserve & plays
        stock &= ((typ%2==0)|room) & (~threat | (typ==4))
        score=score.masked_fill(stock,-1e4)
        faster=(typ==2)|(typ==4)|(typ==5)|(typ==6)
        score+=faster.float() * (attack & focus & early).float()*5
        # Race from a defended position versus taking every early attack.
        score=score.masked_fill((typ==4) & early & attack & ~focus,-1e4)
        score+=faster.float() * (plays & ~early & converts).float()*7
        score+=faster.float() * (plays & ~early & flow).float()*(1.-2.*g[:,3:4])*5
        return score.masked_fill(pad,-torch.inf).argmax(-1)


if __name__=="__main__":
    p=parser()
    p.add_argument("--start",type=int,default=5)
    p.add_argument("--budget",type=int,default=8)
    args=p.parse_args()
    if not 0<=args.budget<=128 or not 0<=args.start<=20:raise ValueError("forecast settings")
    collect(args,PublicOptions(args))
