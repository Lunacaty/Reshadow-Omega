"""Deploy learned schedules on normal starts.

A commitment is selected from the *public* prior at the first non-prompt
decision. Style and time never come from an actual later observation.
Fixed mode is deterministic. The other policies are equal-budget research
counterfactuals; no selection based on any opponent's private information.
"""
from pathlib import Path
import numpy as np
import torch
from wave import save,sha
from latent_clock import load_horizon
from temporal_options import load_continuation,advance_history
from frontier import parser,collect
from public_options import PublicOptions


class ClockActor(PublicOptions):
    def __init__(self,c):
        super().__init__(c)
        self.model,meta=load_continuation(c.options,"cuda");self.model.eval()
        self.clock,self.spec=load_horizon(c.clock,c.options)
        if meta["reference"]!=sha(c.init) or self.spec["reference"]!=meta["reference"]:
            raise ValueError("wrong policy anchor")

    def guide(self,d):
        c=self.args;n=c.roots*c.branches
        rng=np.random.default_rng(c.seed+61907)
        i=np.arange(c.roots)
        d["seat"]=((rng.permutation(272)[i%272]+i//272)%2).tolist()
        self.focal=torch.tensor(d["seat"],device="cuda")
        self.allocate(n,c.seed+682171)
        return np.stack((np.repeat(d["seat"],c.branches),np.full(n,c.start),np.full(n,c.budget),np.full(n,255)),1)

    def allocate(self,n,seed):
        self.hist=torch.zeros(n,192,device="cuda")
        self.z=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.end=torch.full_like(self.z,-1)
        self.open=torch.full_like(self.z,-1)
        r=np.random.default_rng(seed)
        self.noise=torch.tensor(r.gumbel(size=(n,self.spec["codes"])),device="cuda",dtype=torch.float)
        self.edits=torch.zeros(8,dtype=torch.long,device="cuda")
        self.calls=torch.zeros_like(self.edits)
        # Arms vary only in conditional strength, diversity and duration
        # quantile. Every row exposed is a grid independent of the cards.
        self.quantile=torch.tensor([.50,.50,.50,.50,.85,.15,.85,.65],device="cuda")
        self.momentum=torch.tensor([1.,1.,2.,3.,2.5,2.5,3.,1.6],device="cuda")
        self.diversity=torch.tensor([0.,0.,0.,0.,0.,0.,.9,1.6],device="cuda")
        self.bias=torch.tensor([0.,0.,.5,.85,.85,.85,1.,1.1],device="cuda")

    def decide(self,j,mode,t,arguments,solver):
        gs,x,y,ep,pad,base,history=arguments
        feat=self.model.predict(*arguments,embedding=True)
        state,prior=self.clock.project(feat,*arguments)
        u=torch.arange(len(j),device=j.device)
        t=t.long().clamp(0,20)
        main=(y[:,:,0].amax(1)>=0)&((y[:,:,:8]>0).any(2)&~pad).any(1)&(t>=1)
        main=main & ~(y[:,:,0]<0).any(1)
        commit=(self.z[j]<0)&main
        time=torch.arange(21,device=j.device)
        admissible=prior.masked_fill(time[None,None,:]<t[:,None,None],-1e4)
        mass=admissible.logsumexp(2)+self.diversity[mode,None]*self.noise[j]
        choice=mass.argmax(1)
        cdf=admissible[u,choice].softmax(1).cumsum(1)
        final=(cdf<self.quantile[mode,None]).sum(1).clamp(max=20)
        self.z[j]=torch.where(commit,choice,self.z[j])
        self.end[j]=torch.where(commit,final,self.end[j])
        self.open[j]=torch.where(commit,t,self.open[j])
        active=self.z[j]>=0
        horizon=(self.end[j]-t).clamp(0,20)
        switch,rank=self.clock.decode(state,self.z[j].clamp_min(0),horizon)
        ordinary,flat=self.clock.decode(state,torch.full_like(j,self.spec["codes"]),torch.full_like(j,21))
        amount=self.momentum[mode]
        gate=ordinary+amount*(switch-ordinary)+self.spec["rate_shift"]+self.bias[mode]
        if getattr(self,"expose_clock",False):
            # Interventions can require the selected schedule to contribute
            # positively versus the learned condition-dropped control.
            self.influence=switch-ordinary
            self.initiation=gate
        rank=flat+amount[:,None]*(rank-flat)
        selected=rank.scatter(1,base[:,None],-1e4).masked_fill(pad,-torch.inf).argmax(1)
        pick=torch.where((mode>0)&active&(gate>0),selected,base)
        live=solver<0
        actual=torch.where(live,pick,solver)
        self.hist[j]=advance_history(history,gs,y[u,actual],y[u,base])
        self.edits.scatter_add_(0,mode,(live&(pick!=base)).long())
        self.calls.scatter_add_(0,mode,torch.ones_like(mode))
        return pick

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        game=q[:,0].long();arm=game%self.args.branches
        own=(q[:,1]==self.focal[game//self.args.branches])&(q[:,3]>1)
        idx=torch.nonzero(own,as_tuple=True)[0]
        out=base.clone()
        if not len(idx):return out
        j=game[idx]
        act=torch.cat((legal[idx],effects[idx]),2).half().float()
        obj=torch.cat((x[idx],entities[idx]),2).half().float()
        gs=g[idx].half().float()
        args=(gs,obj,act,ep[idx],pad[idx],base[idx],self.hist[j])
        out[idx]=self.decide(j,arm[idx],q[idx,4],args,q[idx,5].long())
        return out

    def seal(self,c):
        np.savez_compressed(c.out/"schedule.npz",code=self.z.cpu().numpy(),deadline=self.end.cpu().numpy(),
                            first=self.open.cpu().numpy())
        save(c.out/"clock.json",dict(seed=c.seed,split="train",model=sha(c.clock),anchor=sha(c.options),
             schedule=sha(c.out/"schedule.npz"),edits=self.edits.tolist(),calls=self.calls.tolist(),
             semantics="Predicted public latent and deadline at first decision; not actual end."))


if __name__=="__main__":
    p=parser()
    p.add_argument("--options",type=Path,required=True);p.add_argument("--clock",type=Path,required=True)
    p.add_argument("--start",type=int,default=5);p.add_argument("--budget",type=int,default=0)
    c=p.parse_args()
    if c.branches!=8 or c.roots%544 or not 0<=c.budget<=128:raise ValueError("paired policy grid")
    actor=ClockActor(c)
    collect(c,actor)
    actor.seal(c)

