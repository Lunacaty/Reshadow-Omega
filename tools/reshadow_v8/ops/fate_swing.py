"""Explore correlated switches in learned object fate and public response.

The target here is *coverage*, not a hand-authored payoff. A latent direction
is sampled at the opening and acts through the net's own object predictions,
including transform and material usage. An independent second direction
couples the action to the visible opposing board. The only recorded payoff
is the engine result and all constructions share the same controller.
"""
import torch
from pathlib import Path
import torch.nn.functional as F
import numpy as np
from frontier import parser,collect
from wave import save,sha
from temporal_options import advance_history,load_continuation
from public_options import PublicOptions


class Tendencies(PublicOptions):
    def __init__(self,c):
        super().__init__(c)
        self.net,self.description=load_continuation(c.options,"cuda")
        self.net.eval()
        if self.description["reference"]!=sha(c.init):raise ValueError("frozen actor mismatch")

    def guide(self,d):
        c=self.args;b=c.branches;n=c.roots*b
        r=np.random.default_rng(c.seed+203183)
        i=np.arange(c.roots)
        seats=(r.permutation(272)[i%272]+i//272)%2
        d["seat"]=seats.tolist()
        self.seat=torch.tensor(seats,device="cuda")
        self.h=torch.zeros(n,192,device="cuda")
        # Correlated random propensities over attributes, never IDs. Pair
        # independent response vectors and flip their sign within a group.
        def pair(shape):
            a=r.normal(size=(n//2,*shape)).astype("f")
            return torch.tensor(np.stack((a,-a),1).reshape((n,*shape)),device="cuda")
        self.pref=pair((24,))
        self.reaction=pair((5,24))
        self.fates=pair((7,))
        self.time=torch.tensor(r.integers(7,13,n),device="cuda")
        self.amplitude=torch.tensor(r.uniform(.65,1.30,n),device="cuda",dtype=torch.float)
        self.edits=torch.zeros(b,dtype=torch.long,device="cuda")
        return np.stack((np.repeat(seats,b),np.full(n,c.start),np.full(n,c.budget),np.full(n,255)),1)

    def __call__(self,q,g,x,y,ep,pad,logits,ctx,base,entities,effects):
        i=q[:,0].long();b=self.args.branches
        arm=i%b;row=torch.arange(len(i),device=i.device)
        who=q[:,1]==self.seat[i//b]
        can_change=who & (q[:,3]>1)
        live=(q[:,5]<0)
        h=self.h[i]
        obs=torch.cat((x,entities),2).half().float()
        menu=torch.cat((y,effects),2).half().float()
        global_state=g.half().float()
        score,_,fate=self.net.predict(global_state,obs,menu,ep,pad,base,h)
        posterior=fate.softmax(-1)
        hand=(x[:,:,0]>0)&(x[:,:,1]>0)&~ep
        foe=(x[:,:,0]<0)&(x[:,:,2]>0)&~ep
        own=(x[:,:,0]>0)&(x[:,:,2]>0)&~ep
        incoming=.5*(foe*x[:,:,7]).sum(1)
        risk=incoming-g[:,1]
        pressure=torch.stack((risk,incoming,foe.sum(1)/5,own.sum(1)/5,
                              (x[:,:,8]*foe).sum(1)),1)
        z=torch.einsum("bi,bij->bj",pressure,self.reaction[i])
        latent=self.pref[i]+z
        value=(F.normalize(entities,dim=2)*latent[:,None]).sum(2).tanh()
        agility=(1+10*x[:,:,6].abs()).reciprocal()
        # Relative time-preferences are directions for *all* potential
        # transfers, not bonus labels or a computed gameplay return.
        hold=(q[:,4]<self.time[i]) & (risk<0)
        phase=torch.where(hold,1.,-1.)
        future=posterior[:,:,:,4:].sum(-1)
        now=posterior[:,:,:,1:4].sum(-1)
        remain=future-now
        potential=(remain*hand[:,None]*(value[:,None]+1.)).sum(2)
        arbitrary=torch.einsum("bahl,bl,bh->ba",posterior,self.fates[i],hand.float())
        signed=((remain*hand[:,None])*value[:,None]).sum(2)
        selective=(remain*hand[:,None]*(.5+agility[:,None])).sum(2)
        weight=phase[:,None]
        radius=(self.amplitude[i]*4.8)[:,None]
        motion=torch.where((arm==1)[:,None],signed,
                 torch.where((arm==2)[:,None],arbitrary,
                 torch.where(((arm==3)|(arm==4))[:,None],potential*weight,
                    selective*weight+signed*.4)))
        movement=motion-motion[row,base,None]
        # One summary per publicly forecast outcome, not per possible
        # material subset. An opponent-dependent direction keeps the
        # branch coherent while still responding to external changes.
        alt=(y[:,:,2]>0)&(effects[:,:,19]>0)
        multiplier=F.normalize(effects,dim=2)
        new=8.*(multiplier*latent[:,None]).sum(2)-.8*y[:,:,9]+self.amplitude[i,None]*y[:,:,141]
        highest=logits.masked_fill(~alt,-1e4).amax(1,True)
        choose=new.masked_fill(~alt,-1e4).amax(1,True)
        mixture=logits+radius*movement.clamp(-2.,2.)+(score-score[row,base,None]).clamp(-2.,2.)*.4
        mixture=torch.where(alt,highest+new-choose+radius*.5+movement*2.,mixture)
        # Vary the synchronization time for all public external transfers.
        # Always keep every legal continuation (including ending) feasible.
        outgoing=(y[:,:,6]>0)&(y[:,:,13]<=0)
        paired=hold & ((arm==4)|(arm==6))
        mixture=mixture-18.*(outgoing & paired[:,None])
        selected=mixture.masked_fill(pad,-torch.inf).argmax(1)
        selected=torch.where((arm==0)|~can_change,base,selected)
        actual=torch.where(live,selected,q[:,5].long())
        self.h[i]=torch.where(can_change[:,None],
            advance_history(h,global_state,menu[row,actual],menu[row,base]),h)
        self.edits.scatter_add_(0,arm,(can_change&live&(base!=selected)).long())
        return selected


if __name__=="__main__":
    p=parser();p.add_argument("--options",type=Path,required=True)
    p.add_argument("--start",type=int,default=6);p.add_argument("--budget",type=int,default=16)
    c=p.parse_args()
    if c.roots%544 or c.branches!=8 or not 0<=c.budget<=128:raise ValueError("balance")
    model=Tendencies(c);collect(c,model)
    save(c.out/"tendencies.json",dict(teacher=sha(c.options),edits=model.edits.tolist(),split="train"))

