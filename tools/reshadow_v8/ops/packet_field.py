"""Natural on-policy trajectory experiments with antithetic public preferences.

Randomness is a vector sampled before the deal and kept for an entire
hypothesis, not new noise at each action. Its content is independent of
deck, hidden world, seat, labels, and opponent. Movement occurs in the
language of public action embeddings and their predicted latent effects.
The deployment policy has no random vector. It never plays a child state.
"""
from pathlib import Path
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np
from wave import sha,inputs,direct,load_v8_checkpoint
from public_bundle import DirectPolicy,load,mount
from finish_sequence import Finish,decode,block

VERSION="persistent-field-v1"

class Utility(nn.Module):
    def __init__(self,context,event,d):
        super().__init__()
        self.context=block(context,d)
        self.event=block(event,d)
        self.compare=block(3*d,d)
        self.score=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,1))
        self.value=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,1))
        self.initial=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,1))
        self.response=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,1))
        nn.init.zeros_(self.score[-1].weight)
        nn.init.zeros_(self.score[-1].bias)
    def forward(self,context,events):
        h=self.context(context);m=self.event(events)
        belief=h[:,None].expand_as(m)
        p=self.compare(torch.cat((m,belief,belief*m),-1))
        q=self.score(p).squeeze(-1)
        return q,self.value(p).squeeze(-1),self.initial(h).squeeze(-1),self.response(p).squeeze(-1)

def source(c,bank):
    return dict(direct=sha(c.direct),finish=sha(c.finish),bank=bank.rules_hash,
                feature=sha(Path(__file__)),engine=sha("bin/DeckSearch.dll"))

def head(payload):
    model=Utility(*payload["size"])
    model.load_state_dict(payload["state"])
    return model

def rank(model,scene,events,raw,pad,gain):
    if model is None:return raw
    q,_,_,_=model(scene,events)
    bump=gain*torch.tanh(q)
    return (raw+bump).masked_fill(pad,-1.e4)

def observe(p,lane,g,context,cache,scores,pad):
    # A public parameterization shared by actor and training; the stored
    # pre-update state and the current-legal event embeddings are quantized
    # identically. An engine identity or hidden lineage is never required.
    root,moves,conditional,ok=cache
    response=p.program.response
    previous=response.context(root,p.program.h[lane])
    predicted=response.event(moves)
    enabled=ok.sum(1,keepdim=True).clamp_min(1)
    plans=(conditional.masked_fill(~ok[:,:,None,None],0.).sum(1)/enabled[:,:,None])
    relative=(scores-scores.amax(1,keepdim=True)).clamp(min=-6)
    fields=torch.cat((moves.clamp(-5,5),plans.clamp(-7,0),relative[:,:,None]),2)
    scene=torch.cat((context,g[:,:15],previous),1)
    # Re-use one random direction throughout all turns. Equal semantics
    # have equal exploration preference regardless of the action index.
    vectors=torch.cat((.6*F.normalize(moves,dim=2),.8*F.normalize(predicted,dim=2)),2)
    return scene.half().float(),fields.half().float(),vectors

class Actor:
    def __init__(self,c,bank,seats,arms,opponents=None,spread=None):
        self.p=DirectPolicy(c.direct,bank,len(seats)*2)
        src=load(c.direct,"cpu")
        a=load(c.finish,"cuda")
        if a["source"]!=sha(Path(__file__).with_name("finish_sequence.py")) or a["base"]!=src["provenance"]["init"]:
            raise ValueError("terminal policy incompatibility")
        self.net=mount(Finish(a["width"]).cuda(),a["state"])
        self.uid=torch.as_tensor(seats,device="cuda").long()
        self.arm=torch.as_tensor(arms,device="cuda").long()
        self.opening=torch.full_like(self.arm,-1)
        self.models=[]
        self.collect=spread is not None
        if self.collect:
            self.rival=torch.as_tensor(opponents,device="cuda")
            self.magnitude=torch.as_tensor(spread,device="cuda").float()
            for checkpoint in c.rivals:
                q,info=load_v8_checkpoint(checkpoint,"cuda")
                if info["mentor_base"]!=a["base"] or any(
                 not torch.equal(v,q.state_encoder.state_dict()[k]) for k,v in self.p.anchor.state_encoder.state_dict().items()):
                    raise ValueError("different rival representation")
                self.models.append(q.eval())
            d=190+self.p.program.response.width
            gen=torch.Generator(device="cuda").manual_seed(c.seed+219402)
            # sibling 1 is either the current mean policy or an initial
            # exploration arm. Pairs 2/3 and 4/5 are antithetic.
            v=torch.randn(len(seats)//6,3,d,device="cuda",generator=gen)
            self.direction=torch.stack((v[:,0]*0,v[:,0],v[:,1],-v[:,1],v[:,2],-v[:,2]),1).reshape(-1,d)
        self.student=None
        if c.policy:
            w=load(c.policy,"cuda")
            if w["version"]!=VERSION or w["source"]!=source(c,bank):raise ValueError("changed core")
            self.student=head(w).cuda().eval();self.gain=w["gain"]
        else:self.gain=0.
        self.events=[];self.frames=[];self.seen=torch.zeros_like(self.uid)
        self.rng=torch.Generator(device="cuda").manual_seed(c.seed+839177)
        self.pref=torch.full_like(self.uid,-1)
        self.edits=torch.zeros_like(self.uid)
        self.terminal=torch.zeros_like(self.uid)

    @torch.inference_mode()
    def __call__(self,step,header,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(header,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        lane=idx*2+seat;own=self.uid[idx]==seat;p=self.p
        if (h[:,5]>=0).any() or (h[:,7]!=0).any():raise ValueError("external advice")
        q,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=q.masked_fill(pad,-torch.inf).argmax(1)
        begin=own&(turn==0)&(self.opening[idx]<0)
        self.opening[idx[begin]]=answer[begin]
        for j,model in enumerate(self.models,1):
            r=torch.where(~own&(turn>0)&(h[:,3]>1)&(self.rival[idx]==j))[0]
            if len(r):
                z,_=model.public_actions(ctx[r],y[r],legal_pad_mask=pad[r],with_pairs=False,
                               global_vec=g[r],entity_feats=x[r],entity_pad_mask=ep[r])
                answer[r]=z.masked_fill(pad[r],-torch.inf).argmax(1)
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if not len(k):return answer.int().cpu().numpy()
        key=lane[k];uid=idx[k];t=turn[k];arm=self.arm[uid];mask=pad[k]
        rows=torch.arange(len(k),device=q.device)
        extra=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
        current,_=p.actor.public_actions(ctx[k],y[k],legal_pad_mask=mask,with_pairs=False,
                      global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
        raw,cache=p.program.propose(key,t,g[k],x[k],y[k],extra,mask,ep[k],current.to(q.dtype))
        win,_,_,certainty,_,_=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],mask,raw)
        locked=certainty>=.35
        baseline=torch.where(locked,win,raw.argmax(1))
        self.terminal[uid]+=locked.long()
        scene,items,direction=observe(p,key,g[k],ctx[k],cache,raw,mask)
        learner=rank(self.student,scene,items,raw,mask,self.gain)
        mean=torch.where(locked,win,learner.argmax(1))
        scores=learner
        if self.collect:
            drift=(direction*self.direction[uid,None]).sum(2)
            scores=(learner+drift*self.magnitude[uid,None]).masked_fill(mask,-1.e4)
        play=torch.where(locked,win,torch.where(arm==0,baseline,scores.argmax(1)))
        self.seen[uid]+=1
        changed=play!=baseline
        self.pref[uid]=torch.where((self.pref[uid]<0)&changed,t,self.pref[uid])
        self.edits[uid]+=changed.long()
        changed_rows=torch.where(changed)[0]
        if len(changed_rows):
            v=changed_rows
            self.events.append(torch.stack((uid[v],t[v],baseline[v],play[v],mean[v],self.seen[uid[v]]),1).int().cpu().numpy())
        if self.collect:
            # Counterfactual separation is based only on a *real* edited
            # decision. The subsample of unedited menus regularizes drift.
            checkpoint=torch.rand(len(uid),generator=self.rng,device=q.device)<.055
            take=(arm>0)&~locked&(changed|(play!=mean)|checkpoint)
            v=torch.where(take)[0]
            if len(v):
                ctrl=baseline[v]
                best=scores[v].scatter(1,ctrl[:,None],-1.e4).argmax(1)
                offer=torch.where(play[v]!=ctrl,play[v],torch.where(mean[v]!=ctrl,mean[v],best))
                pair=torch.stack((ctrl,offer),1)
                positions=items[v[:,None],pair]
                meta=torch.stack((uid[v],t[v],self.seen[uid[v]],ctrl,offer,play[v],
                                  self.edits[uid[v]],mean[v]),1)
                self.frames.append((meta.int().cpu().numpy(),scene[v].half().cpu().numpy(),
                           positions.half().cpu().numpy(),raw[v[:,None],pair].float().cpu().numpy()))
        p.program.apply(key,play,cache)
        answer[k]=play
        return answer.int().cpu().numpy()

    def seal(self,root):
        edits=np.concatenate(self.events) if self.events else np.empty((0,6),int)
        p=root/"moves.npz"
        np.savez_compressed(p,openings=self.opening.cpu().numpy(),deltas=edits[:,:4],effects=edits,
               first=self.pref.cpu().numpy(),edit_count=self.edits.cpu().numpy(),seen=self.seen.cpu().numpy(),
               close=self.terminal.cpu().numpy())
        return edits,p
