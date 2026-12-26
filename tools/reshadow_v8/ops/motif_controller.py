"""Execution of a distribution of programs, with causal belief updates.

Retain the E201 proposal and the exact simulated world voter. Only the
continuation controller is changed on the challenger. No simulated child
state can update an actual game. The actual prefix, including the chosen
first action, is the only evidence for the online option posterior.
"""
from types import SimpleNamespace
from pathlib import Path
import torch
from bridge_controller import Controller
from latent_program import Motifs
from wave import sha

class Ensemble(Controller):
    def __init__(self,c,bank,n):
        tree=SimpleNamespace(**vars(c));tree.revision=None
        super().__init__(tree,bank,n)
        w=torch.load(c.revision,weights_only=True,map_location="cuda")
        if (w["kind"]!="latent-program-v1" or w["source"]!=sha(Path(__file__).with_name("latent_program.py"))
           or w["actor"]!=sha(c.init) or w["bank"]!=bank.rules_hash or not torch.equal(w["weight"],self.weight)
           or not torch.equal(w["scale"],self.scale)):raise ValueError("wrong motif scale")
        self.k=w["modes"]
        self.revision=Motifs(w["width"],self.k).cuda().eval();self.revision.load_state_dict(w["state"])
        self.memory=torch.zeros((n,self.k),device="cuda")
        self.enabled=torch.zeros(n,dtype=torch.bool,device="cuda")
        self.candidate=torch.zeros(n//13,2,self.k,device="cuda")
        self.deltas=[];self.changes=[]
    def bind_menu(self,root,child,pick,state,menu,pad,pair,active):
        dt=torch.zeros_like(root)
        _,raw,prior=self.revision(state,menu,pad,dt)
        i=torch.arange(len(root),device=root.device)
        posterior=(prior[:,None]+raw.log_softmax(1)[i[:,None],pair]).log_softmax(2)
        self.candidate[root//13]=posterior
        self.memory[child]=posterior[:,pick[0]]
        self.enabled[root]=active
        self.enabled[child]=active[:,None]
    def confirm(self,root,first):
        self.memory[root]=self.candidate[root//13,first.long()]
    def follow(self,j,t,state,menu,pad,ref,locked):
        elapsed=t-self.clock[j]
        k=self.goal[j]-elapsed
        plain,logits,prior=self.net(state,menu,pad)
        row=torch.arange(len(j),device=j.device)
        stage=k%4
        self.stopped[j]|=(k<4)|(prior.softmax(1).view(-1,2,4).sum(1)[row,stage]<.01)
        current=logits[row,:,k.clamp(4,6)]
        top=current.argmax(1)
        margin=current[row,top]-current[row,ref]
        proof=margin-(plain[row,top]-plain[row,ref])
        old=torch.where((~self.stopped[j])&~locked&(margin>.25)&(proof>0),top,ref)
        chosen=old.clone()
        selected=torch.where(self.enabled[j])[0]
        if len(selected):
            a=selected;slot=j[a];r=row[:len(slot)]
            normal,raw,fresh=self.revision(state[a],menu[a],pad[a],elapsed[a])
            logp=raw.log_softmax(1)
            p=self.memory[slot]
            proposal=torch.logsumexp(p[:,None]+logp,2)
            def policy(v):
                best=v.argmax(1)
                gap=v[r,best]-v[r,ref[a]]
                credit=gap-normal[r,best]+normal[r,ref[a]]
                return torch.where((gap>.25)&(credit>0)&~self.stopped[slot]&~locked[a],best,ref[a])
            chosen[a]=policy(proposal)
            reset=policy(torch.logsumexp(fresh.log_softmax(1)[:,None]+logp,2))
            # Bayesian update is after the action; this choice is not
            # conditioned on itself. Never merge other games or branches.
            self.memory[slot]=(p+logp[r,chosen[a]]).log_softmax(1)
            edit=torch.where(reset!=chosen[a])[0]
            if len(edit):
                self.changes.append(torch.stack((slot[edit]//13,slot[edit]%13,t[a[edit]],elapsed[a[edit]],
                   reset[edit],chosen[a[edit]]),1).int().cpu().numpy())
            ix=torch.where(chosen!=old)[0]
            if len(ix):
                if not self.enabled[j[ix]].all():raise ValueError("control drift")
                self.deltas.append(torch.stack((j[ix]//13,j[ix]%13,t[ix],stage[ix],old[ix],chosen[ix]),1).int().cpu().numpy())
        self.used[j]+=1
        return chosen,None
