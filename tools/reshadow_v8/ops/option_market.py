"""Explore shadow prices of future options on natural public trajectories.

Every branch uses the same frozen actor and identical short terminal solver.
Only relative prices differ. No option is a reward, a deck-specific rule,
or a learned response. No alternative/hidden outcome is consulted.
"""
import numpy as np
import torch
from frontier import parser,collect
from wave import save
from public_options import PublicOptions


class Market(PublicOptions):
    def guide(self,d):
        c=self.args;n=c.roots*c.branches
        rng=np.random.default_rng(c.seed+681)
        ids=np.arange(c.roots)
        d["seat"]=((rng.permutation(272)[ids%272]+ids//272)%2).tolist()
        self.focal=torch.tensor(d["seat"],device="cuda")
        # Draw coherent random utility directions on effect space. Each
        # neighboring pair of interventions sees opposite directions.
        w=rng.normal(size=(n//2,24)).astype("f")
        self.direction=torch.tensor(np.stack((w,-w),1).reshape(n,24),device="cuda")
        self.epoch=torch.tensor(rng.integers(6,13,n),device="cuda")
        self.rate=torch.tensor(rng.uniform(.65,1.4,n),dtype=torch.float,device="cuda")
        self.last=torch.zeros(n,dtype=torch.long,device="cuda")
        self.opportunity=torch.zeros(n,24,device="cuda")
        self.dormant=torch.zeros(n,24,device="cuda")
        self.calls=torch.zeros(c.branches,dtype=torch.long,device="cuda")
        return np.stack((np.repeat(d["seat"],c.branches),np.full(n,c.start),
                          np.full(n,c.budget),np.full(n,255)),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        b=self.args.branches
        i=q[:,0].long(); arm=(i%b)[:,None]
        my=(q[:,1]==self.focal[i//b])[:,None]
        turn=q[:,4:5].long()
        own=(x[:,:,0]>0)&~ep
        hand=own & (x[:,:,1]>0)
        their=(x[:,:,0]<0) & ~ep & (x[:,:,2]>0)
        field=own & (x[:,:,2]>0)
        incoming=(x[:,:,7]*their).sum(1,True)
        life=g[:,1:2]
        # Learn each public resource's arrival rate online, without a deck
        # template. Approximate replacement and retention prices are *only*
        # temporary interventions to generate counterfactuals.
        inventory=(entities*hand[:,:,None]).sum(1)
        tick=my&(turn>self.last[i,None])
        supply=torch.where(tick,.72*self.opportunity[i]+.28*inventory,self.opportunity[i])
        repeated=torch.where(tick,.60*self.dormant[i]+.40*(inventory>0),self.dormant[i])
        self.opportunity[i]=supply
        self.dormant[i]=repeated
        self.last[i]=torch.where(tick[:,0],turn[:,0],self.last[i])
        f=effects
        # Positive complementarity is inferred from generic count-scaling,
        # gate, reuse and transformation operators in the *observed* hand.
        flexibility=1/(1+10*legal[:,:,8].clamp_min(0))
        future=(inventory[:,[1,10,12,13,15]].sum(1,True)/2).clamp(0,1)
        support=torch.nn.functional.normalize(f,dim=-1)
        scarce=(support / (1.+supply[:,None,:])).sum(-1)*.35
        demand=(support*repeated[:,None,:]).sum(-1)*.45
        direction=(support*self.direction[i,None,:]).sum(-1).tanh()
        elastic=(f[:,:,1]+f[:,:,2]+f[:,:,12]+f[:,:,13]+f[:,:,21]).clamp_max(1)
        score=logits.clone()
        play=legal[:,:,0]>0
        fuse=legal[:,:,2]>0
        attack=legal[:,:,6]>0
        combat=attack & (legal[:,:,13]>0)
        convert=fuse & (f[:,:,19]>0)
        full=(hand.sum(1,True)>=9)
        # A declining resource lifetime or immediate opponent threat
        # automatically raises the opportunity cost of retaining cards.
        price=self.rate[i,None]
        stressed=life<=incoming+price*.16
        ahead=turn<self.epoch[i,None]
        wait=ahead & (~stressed|(arm==3)|(arm==6))
        # Interleaved controls differ on valuation, expiry and response to
        # pressure. No identity/target outcome affects the treatment.
        flexible=(flexibility*(1+future*.5)+elastic)
        variable=flexible+.20*(demand-scarce)
        relative=scarce*direction+future*flexibility
        counter=(f[:,:,10]>0)&(f[:,:,10]>g[:,8:9]+.101)
        retain=torch.where(arm==1,relative,torch.where(arm==2,variable+.40*direction,
               torch.where(arm==3,flexible,torch.where(arm==4,.65*variable+.65*relative,
               torch.where(arm==5,elastic+.45*demand+.4*direction,
               torch.where(arm==6,flexible+.15*direction,.55*variable+.65*scarce*direction))))))
        protected=(retain>.84)&wait&play
        # Overflow is permitted only as a deliberate counterfactual in two
        # directions. Most arms may sell any low-value item under pressure.
        overflow=full&((arm==2)|(arm==4)|(arm==5)|(arm==7))
        tax=(3.+8.*price)*torch.where(overflow,.35,1.)
        score=score-protected.float()*tax-5.*(counter&play).float()
        # Counteract short-time bias on an observed enabling event. This is
        # an intervention on action *order*, not a credit assignment.
        available=(f[:,:,10]>0)&~counter&play
        score=score+available.float()*price*6.
        # Vary the conversion point for all public board-to-leader actions
        # vs conserving material or trading into visible pressure.
        concert=wait&((arm==3)|(arm==6)|((arm==4)&(future>.5)))
        score=score-15.*(concert&attack&~combat).float()
        score=score+(combat&(stressed|concert)).float()*4.
        # Price projected successors under the current board state. A
        # preference may invert between crowded and empty boards.
        differential=(their.sum(1,True)-field.sum(1,True)).float()
        risk=(incoming-life*.3).tanh()+differential.tanh()
        role=direction*(1.+risk)+demand-scarce
        spread=(role*7.-legal[:,:,9]*2.-legal[:,:,141]*2.)
        best=spread.masked_fill(~convert,-1e4).amax(1,True)
        old=score.masked_fill(~fuse,-1e4).amax(1,True)
        score=torch.where(convert,old+spread-best+price,score)
        # An intervention that delays a candidate must not bypass the
        # capital restriction simply by consuming its materials.
        score=score-6.*(fuse&wait&(arm==5)&(legal[:,:,141]>.16)).float()
        score=score+((arm==7)&(legal[:,:,0]<0)).float()*direction*4.
        pick=score.masked_fill(pad,-torch.inf).argmax(1)
        changed=(my[:,0]&(q[:,3]>1)&(q[:,5]<0)&(pick!=base)&(i%b!=0))
        self.calls.scatter_add_(0,i%b,changed.long())
        return pick


if __name__=="__main__":
    p=parser()
    p.add_argument("--start",type=int,default=5)
    p.add_argument("--budget",type=int,default=14)
    c=p.parse_args()
    if c.branches!=8 or c.roots%544 or not 0<c.budget<=128:raise ValueError("role-price grid")
    actor=Market(c)
    collect(c,actor)
    save(c.out/"market.json",dict(split="train",edits=actor.calls.tolist(),seed=c.seed,
        meaning="dynamic public inventory prices as proposals; only real terminal results scored"))

