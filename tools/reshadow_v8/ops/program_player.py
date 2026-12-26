"""Execute whole learned policies without simulating alternative states.

Each neural quote covers one public action and how to respond subsequently.
The runtime updates its own four-turn controller on the *actual* path. It
tracks only matching public resource families and can revoke a proposal
under new observations. No engine-state copies, opponent draws, future
positions, card identifiers or special-case goals enter this agent.
"""
from pathlib import Path
import torch
import numpy as np
from wave import save,sha,direct,inputs
from public_bundle import DirectPolicy,load,mount
from finish_sequence import Finish,decode
from plan_values import Controller,choose
from harvest_policy import Harvest,fingerprint

ARMS=("plain","launch-only","follow-only","integrated","selective","revisable")

class ProgramPlayer:
    def __init__(self,c,bank,owner,regime):
        n=len(owner)
        self.owner=torch.as_tensor(owner,device="cuda").long()
        self.arm=torch.as_tensor(regime,device="cuda").long()
        self.actor=DirectPolicy(c.direct,bank,n*2)
        d=load(c.direct,"cpu");f=load(c.finish,"cpu")
        if (d["provenance"]["init"]!=sha(c.init) or d["provenance"]["motif"]!=sha(c.harvest)
             or f["base"]!=sha(c.init) or f["kind"]!="terminal-suffix-1" or
             f["source"]!=sha(Path(__file__).with_name("finish_sequence.py"))):
            raise ValueError("different public authority")
        self.net=mount(Finish(f["width"]).to("cuda"),f["state"])
        self.decider=Controller(c,bank)
        # The old six-plan executor uses logical indices modulo 19. In
        # this player rows 1..18 are never read and no child is created.
        self.rule=Harvest(c,bank,n*19)
        self.opening=torch.full_like(self.owner,-1)
        self.offer=self.opening.clone()
        self.last_check=self.opening.clone()
        self.proposals=[];self.changes=[];self.reviews=[]
        self.rowcount=0

    def bind(self,j,t,state,menu,pad,entities,ep,used,base,alt,play,program):
        r=self.rule
        root=19*j
        _,vote,pri=r.ending(state,menu,pad,torch.zeros_like(j))
        row=torch.arange(len(j),device=j.device)
        r.memory[root]=(pri+vote.log_softmax(1)[row,play]).log_softmax(1)
        r.clock[root]=t
        r.stopped[root]=False
        r.used[root]=0
        r.duration[root]=program//2
        r.goal[root]=4+program//2
        pending=used[row,base]
        family=torch.where(pending!=0,pending,used[row,alt])
        r.prototype[j]=fingerprint(entities,ep)*((family[:,None]&r.bit)!=0)[:,:,None]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(head,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        if (h[:,5]>=0).any() or (h[:,7]!=0).any():raise ValueError("no tactical solver")
        lane=2*idx+seat;own=self.owner[idx]==seat;p=self.actor
        base,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=base.masked_fill(pad,-torch.inf).argmax(1)
        start=own&(turn==0)&(self.opening[idx]<0)
        self.opening[idx[start]]=answer[start]
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if len(k):
            self.rowcount+=len(k)
            z=lane[k];j=idx[k];t=turn[k];keys=19*j
            extra=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
            counts=slab[:,n+24*(e+a):n+24*(e+a)+2*a].view(len(h),a,2).to("cuda")[k]
            uses=counts[:,:,0].long()
            arm=self.arm[j]
            scene=g[k];actor=ctx[k];legal=y[k];bad=pad[k];entities=x[k];hide=ep[k]
            q,_=p.actor.public_actions(actor,legal,legal_pad_mask=bad,with_pairs=False,
                                     global_vec=scene,entity_feats=entities,entity_pad_mask=hide)
            scores,cache=p.program.propose(z,t,scene,entities,legal,extra,bad,hide,q.to(base.dtype))
            win,_,_,merit,_,_=decode(self.net,scene,entities,legal,actor,hide,bad,scores)
            locked=merit>=.35
            usual=torch.where(locked,win,scores.argmax(1))
            play=usual.clone()
            route=self.rule
            age=t-route.clock[keys]
            committed=(~route.stopped[keys])&(age>=0)&(age<=route.duration[keys])&(arm>0)
            table=torch.cat((entities,extra[:,:e]),2).half().float()
            moves=torch.cat((legal,extra[:,e:]),2).half().float()
            gl=scene.half().float()
            b=torch.where(committed)[0]
            if len(b):
                uid=j[b];key=keys[b]
                state,menu=route.view(gl[b],table[b],hide[b],moves[b])
                changed=route.realise(key,t[b],state,menu,bad[b],table[b],hide[b],uses[b],
                      torch.zeros_like(uses[b]),usual[b],scores[b],locked[b])
                # On the first nontrivial discrepancy after an opponent's
                # response, request a *new* estimate for continuing. This
                # is a neural value comparison on current public actions.
                watch=(arm[b]==5)&(age[b]>0)&~locked[b]&(changed!=usual[b])&(self.last_check[uid]!=t[b])
                w=torch.where(watch)[0]
                if len(w):
                    u=b[w];game=j[u];pair=torch.stack((usual[u],changed[w]),1)
                    _,mean,err=self.decider(scene[u],actor[u],legal[u],scores[u],bad[u],pair)
                    remaining=(route.duration[keys[u]]-age[u]).clamp(0,2)
                    role=2*remaining+1
                    m=torch.arange(len(w),device=w.device)
                    # A clearly unfavorable continuation can be dropped even
                    # before the originally predicted resource release.
                    credible=mean[m,role]+err[m,role]
                    abandon=credible<0.
                    route.stopped[keys[u[abandon]]]=True
                    self.last_check[game]=t[u]
                    self.reviews.append(torch.stack((game,t[u],usual[u],changed[w],remaining,
                                      credible,abandon),1).float().cpu().numpy())
                    changed[w]=torch.where(abandon,usual[u],changed[w])
                play[b]=changed
            offer=(arm>0)&~locked&~committed&(legal[:,0,0]>=0)&(self.offer[j]!=t)
            b=torch.where(offer)[0]
            if len(b):
                state,menu=route.view(gl[b],table[b],hide[b],moves[b])
                alt,has,_,_,_=route.propose(state,menu,bad[b],usual[b],uses[b])
                alt,has=route.offer(uses[b],usual[b],bad[b],scores[b],alt,has)
                r=torch.arange(len(b),device=b.device)
                role=moves[b,:,172:];src=moves[b,:,12];first=src[r,usual[b]]
                now=role[r,usual[b]]
                rival=(first[:,None]>0)&(first[:,None]==src)&(now[:,19,None]>0)&(role[:,:,19]>0)
                rival&=(role!=now[:,None]).any(2)&~bad[b]
                switch=rival.any(1)
                alt=torch.where(switch,scores[b].masked_fill(~rival,-1.e4).argmax(1),alt)
                v=torch.where((has|switch)&(alt!=usual[b]))[0]
                if len(v):
                    aidx=b[v];gid=j[aidx];modes=arm[aidx];other=alt[v]
                    initial=usual[aidx]
                    pair=torch.stack((initial,other),1)
                    opt,mean,risk=self.decider(scene[aidx],actor[aidx],legal[aidx],scores[aidx],bad[aidx],pair)
                    high=choose(mean,risk,max(.08,self.decider.margin+.045),self.decider.risk+.5)
                    selected=torch.where(modes==4,high,opt)
                    plan=torch.where(modes==1,selected%2,torch.where(modes==2,selected-selected%2,selected))
                    actual=torch.where(plan%2==1,other,initial)
                    play[aidx]=actual
                    self.offer[gid]=t[aidx]
                    row=torch.arange(len(v),device=v.device)
                    self.proposals.append(torch.stack((gid,t[aidx],initial,other,selected,plan,
                                             mean[row,plan],risk[row,plan]),1).float().cpu().numpy())
                    accepted=torch.where(plan>=2)[0]
                    if len(accepted):
                        u=aidx[accepted];s=v[accepted]
                        self.bind(j[u],t[u],state[s],menu[s],bad[u],table[u],hide[u],uses[u],
                                  initial[accepted],other[accepted],actual[accepted],plan[accepted])
            if (locked&(play!=usual)).any():raise ValueError("lost terminal policy")
            different=torch.where(play!=usual)[0]
            if len(different):
                i=different
                self.changes.append(torch.stack((j[i],t[i],usual[i],play[i],committed[i],
                      route.clock[keys[i]],route.duration[keys[i]]),1).int().cpu().numpy())
            p.program.apply(z,play,cache)
            answer[k]=play
        return torch.stack((answer,torch.full_like(answer,-1)),1).int().cpu().numpy()

    def archive(self,root):
        cat=lambda xs,d:np.concatenate(xs) if xs else np.empty((0,d),np.float32)
        event=cat(self.changes,7).astype(int)
        contracts=cat(self.proposals,8)
        review=cat(self.reviews,7)
        payload=dict(opening=self.opening.cpu().numpy(),edits=event,contracts=contracts,review=review)
        p=root/"events.npz";np.savez_compressed(p,**payload)
        return payload,sha(p)
