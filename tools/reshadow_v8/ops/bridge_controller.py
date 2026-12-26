"""Propose competing routes backwards from a hypothesized terminal turn.

A time and a resource-use mode are the only persistent plan parameters.
Every action is regenerated from the actual current public observation.
"""
from pathlib import Path
import torch
from bridge_policy import Bridge
from episode_memory import encode_act,encode_state
from wave import sha


class Controller:
    def __init__(self,c,bank,n):
        meta=torch.load(c.route,map_location="cuda",weights_only=True)
        if (meta["kind"]!="bridge-v1" or meta["bank"]!=bank.rules_hash or meta["actor"]!=sha(c.init)
            or meta["source"]!=sha(Path(__file__).with_name("bridge_policy.py"))):
            raise ValueError("different bridge training contract")
        self.net=Bridge(meta["width"]).cuda().eval()
        self.net.load_state_dict(meta["state"])
        self.scale=meta["scale"]
        self.weight=meta["weight"]
        self.clock=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.stopped=torch.ones(n,device="cuda",dtype=torch.bool)
        self.used=torch.zeros_like(self.clock)
        self.span=64
        self.goal=torch.zeros_like(self.clock)
        self.exercise=getattr(c,"exercise",False)
        self.revision=None
        if getattr(c,"revision",None):
            from trajectory_credit import Revision
            update=torch.load(c.revision,map_location="cuda",weights_only=True)
            if (update["kind"]!="intent-credit-2" or update["source"]!=sha(Path(__file__).with_name("trajectory_credit.py"))
                or update["parent"]!=sha(c.route) or meta["width"]!=update["width"]):
                raise ValueError("revision provenance")
            self.revision=Revision(meta["width"]).cuda().eval()
            self.revision.load_state_dict(update["model"])
            self.multiplier=update["intent_multiplier"]
            self.width=meta["width"]
            self.binding=torch.zeros(n,3*self.width,device="cuda")
            self.enabled=torch.zeros(n,dtype=torch.bool,device="cuda")
            self.candidate=torch.zeros(n//13,2,3*self.width,device="cuda")
            self.deltas=[]

    def bind(self,root,child,pick,state,options,active):
        from trajectory_credit import intent
        memory=torch.stack((intent(self.net,state,options),intent(self.net,state,options.flip(1))),1)
        self.candidate[root//13]=memory
        self.binding[child]=memory[:,pick[0]]
        self.enabled[root]=active
        self.enabled[child]=active[:,None]

    def confirm(self,roots,first):
        self.binding[roots]=self.candidate[roots//13,first.long()]
    def view(self,g,obj,ep,act):
        return encode_state(g,obj,ep)/self.scale,encode_act(act)/self.weight

    def propose(self,state,menu,pad,base,uses):
        """Proposal eligibility requires a genuine change of resource use.
        Selector scores never reach the C# ballot or supervise winning.
        """
        plain,actions,prior=self.net(state,menu,pad)
        idx=torch.arange(len(base),device=base.device)
        weight=prior.softmax(1).view(-1,2,4).sum(1)
        # The release arm asks whether to carry out a learned ending now.
        # The same three-world response test applies to every endpoint.
        first=0 if self.exercise else 1
        plans=actions[:,:,4+first:7]
        best=plans.argmax(1)
        goal=torch.arange(3-first,device=base.device)[None]
        confidence=plans[idx[:,None],best,goal]-plans[idx,base]
        gain=confidence-(plain[idx[:,None],best]-plain[idx,base,None])
        distinct=uses[idx[:,None],best]!=uses[idx,base,None]
        viable=distinct&(gain>.25)&(confidence>.25)&(weight[:,first:3]>.10)
        priority=(gain.minimum(confidence)+weight[:,first:3].log()).masked_fill(~viable,-torch.inf)
        horizon=priority.argmax(1)
        selected=best[idx,horizon]
        return selected,viable.any(1),4+first+horizon,weight[idx,horizon+first],gain[idx,horizon]

    def open(self,root,children,t,goal):
        self.clock[root]=t
        self.goal[root]=goal
        self.used[root]=0
        self.stopped[root]=True
        self.goal[children]=goal[:,None]

    def follow(self,j,t,state,menu,pad,ref,locked):
        plain,logits,prior=self.net(state,menu,pad)
        k=self.goal[j]-(t-self.clock[j])
        row=torch.arange(len(j),device=j.device)
        stage=k%4
        self.stopped[j]|=(k<4)|(prior.softmax(1).view(-1,2,4).sum(1)[row,stage]<.01)
        current=logits[row,:,k.clamp(4,6)]
        if self.revision is not None:
            from trajectory_credit import features
            _,z=features(self.net,self.binding[j],state,menu,stage)
            z[:,:,self.width:5*self.width]*=self.multiplier
            correction=self.revision(z)
            original=current.argmax(1)
            gap=current[row,original]-current[row,ref]
            keep=(~self.stopped[j])&~locked&(gap>.25)&((gap-plain[row,original]+plain[row,ref])>0)
            old=torch.where(keep,original,ref)
            current=current+torch.where(self.enabled[j,None],correction,0.)
        top=current.argmax(1)
        margin=current[row,top]-current[row,ref]
        evidence=margin-(plain[row,top]-plain[row,ref])
        play=(~self.stopped[j])&~locked&(margin>.25)&(evidence>0)
        self.used[j]+=1
        result=torch.where(play,top,ref)
        if self.revision is not None:
            ix=torch.where(result!=old)[0]
            if len(ix):
                if not self.enabled[j[ix]].all():raise ValueError("correction on control")
                self.deltas.append(torch.stack((j[ix]//13,j[ix]%13,t[ix],stage[ix],old[ix],result[ix]),1).int().cpu().numpy())
        return result,None
