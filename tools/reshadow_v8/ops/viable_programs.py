"""Plan choice with exact prefix support under a family of neural policies.

Each member is a *complete reactive policy*, not an action index. While
they agree, no commitment is needed. When they disagree we choose an action
and keep exactly the compatible policies. Thus a later revision has factual
support from the same unobserved deal in the training sibling group. Only
public recurrent states and legal actions enter the selector. There is no
runtime branch simulation or privileged teacher.
"""
import torch
import numpy as np
from pathlib import Path
from tools.reshadow_v8.model import V8ModelConfig,ReshadowV8Model
from wave import inputs,direct,sha,save,verify_rule_compatibility
from public_bundle import load,DirectPolicy,mount
from finish_sequence import anonymous,Finish,decode

FAMILY=("deployed","original","student","prior-program","recent-program","recent")
CODE="coherent-public-tree-1"
N=len(FAMILY)

def submodel(source,base,bank,group):
    # Complete optimization cycles. Membership is fixed by generation
    # numbers; neither evaluation scores nor any witness is consulted.
    keys=tuple(base["student_delta"])
    vals={k:torch.zeros_like(base["anchor"][k],device="cpu") for k in keys}
    receipts=[]
    for i in group:
        f=source/f"actor_{i:03}.pt"
        q=load(f,"cpu");m=q["meta"]
        if (q["config"]!=base["config"] or m["mentor_base"]!=base["provenance"]["init"]
           or m["mentor_generation"]!=i):raise ValueError("lineage mismatch")
        verify_rule_compatibility(bank,None,ckpt_meta=m)
        for k,v in q["model_state"].items():
            if k in vals:vals[k].add_(v,alpha=1./len(group))
            elif not torch.equal(v,base["anchor"][k]):raise ValueError("nonstationary public encoder")
        receipts.append(sha(f))
    return vals,receipts

def seal_family(c,bank):
    base=load(c.direct,"cpu")
    start,first=submodel(c.previous,base,bank,range(13,21))
    end,second=submodel(c.previous,base,bank,range(21,33))
    obj=dict(kind=CODE,actor=sha(c.direct),anchor=base["provenance"]["init"],
          sequence=sha(c.finish),closure_source=sha(Path(__file__).with_name("finish_sequence.py")),
          source=sha(__file__),roster=base["roster"],members=list(FAMILY),birth=first+second,
          prior=start,recent=end,cut=.35)
    path=c.out/"family.pt";torch.save(obj,path)
    return path

def proposals(g,ctx,legal,pad,scores,votes,eligible,forecast):
    # Action utility is shared when several options recommend one action.
    # Distinct *sets of surviving continuations* remain distinguishable.
    b=torch.arange(len(g),device=g.device)
    a=anonymous(legal.float())[b[:,None],votes]
    uniform=(anonymous(legal.float())*(~pad)[:,:,None]).sum(1)/(~pad).sum(1,keepdim=True)
    margin=(scores.gather(2,votes[:,None,:].expand(-1,N,-1))-scores.amax(2,keepdim=True))
    gap=margin.clamp(-6.,0.).transpose(1,2)
    resp=scores.softmax(2).gather(2,votes[:,None,:].expand(-1,N,-1)).transpose(1,2)
    child=(votes[:,:,None]==votes[:,None,:])&eligible[:,None,:]
    card=child.float().sum(2,keepdim=True)
    actor=torch.cat((g[:,:15].float(),ctx.float(),eligible.float(),*(f.float()[:,None] for f in forecast)),1)
    intent=torch.cat((a-uniform[:,None],gap,resp,child.float(),card/N),2)
    return actor,intent

class Family:
    def __init__(self,c,bank,seats,roles,family,selector=None):
        self.player=DirectPolicy(c.direct,bank,len(seats)*2)
        self.owner=torch.as_tensor(seats,device="cuda").long()
        self.arms=torch.as_tensor(roles,device="cuda").long()
        self.opening=torch.full_like(self.owner,-1)
        self.selector=selector
        self.eligible=torch.ones(len(seats),N,dtype=torch.bool,device="cuda")
        self.actions=torch.arange(N,device="cuda")
        self.masks=2**self.actions
        self.records=[];self.changes=[];self.tree=[];self.nodes=0;self.rows=0
        self.states=[];self.branch=[]
        q=load(family,"cpu");base=load(c.direct,"cpu");f=load(c.finish,"cuda")
        if (q["actor"]!=sha(c.direct) or q["source"]!=sha(__file__) or q["kind"]!=CODE or
            q["members"]!=list(FAMILY) or f["base"]!=q["anchor"] or f["kind"]!="terminal-suffix-1" or
            q["sequence"]!=sha(c.finish) or f["source"]!=q["closure_source"] or
            f["source"]!=sha(Path(__file__).with_name("finish_sequence.py"))):raise ValueError("mixed family")
        self.cut=q["cut"]
        self.close=mount(Finish(f["width"]).to("cuda"),f["state"])
        def actor(name):
            model=ReshadowV8Model(V8ModelConfig(**base["config"])).cuda()
            return mount(model,{**base["anchor"],**q[name]})
        self.prior=actor("prior");self.recent=actor("recent")
        self.depth=self.owner.new_zeros(len(seats))
        self.first=self.opening.clone();self.last=self.opening.clone()

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:n],e,a,"cuda")
        gid=q[:,0].long();who=q[:,1].long();turn=q[:,4].long()
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("oracle or search not allowed")
        own=self.owner[gid]==who;z=gid*2+who;p=self.player
        raw,h,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[z]);p.h[z]=h
        pick=raw.masked_fill(pad,-torch.inf).argmax(1)
        opening=own&(turn==0)&(self.opening[gid]<0)
        self.opening[gid[opening]]=pick[opening]
        ix=torch.where(own&(turn>0)&(q[:,3]>1))[0]
        if len(ix):
            self.rows+=len(ix)
            extra=slab[:,n:n+24*(e+a)].view(len(gid),e+a,24).to("cuda")[ix]
            key=z[ix];i=gid[ix];t=turn[ix];role=self.arms[i]
            bad=pad[ix];legal=y[ix];latent=ctx[ix]
            def score(net):
                v,_=net.public_actions(latent,legal,legal_pad_mask=bad,with_pairs=False,
                        global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
                return v.to(raw.dtype)
            h6=score(p.actor)
            program,cache=p.program.propose(key,t,g[ix],x[ix],legal,extra,bad,ep[ix],h6)
            combined,data=program.float(),self.eligible[i]
            # All candidates use the same calibrated close head, admission
            # and history. The comparison can only change the route into it.
            win,_,_,merit,reach,left=decode(self.close,g[ix],x[ix],legal,latent,ep[ix],bad,combined)
            on=merit>=self.cut
            prior=score(self.prior).float();recent=score(self.recent).float()
            neutral=combined-(1-p.program.blend)*h6.float()
            menu=torch.stack((combined,raw[ix].float(),h6.float(),neutral+(1-p.program.blend)*prior,
                               neutral+(1-p.program.blend)*recent,recent),1).masked_fill(bad[:,None],-1.e4)
            opinion=menu.argmax(2)
            opinion=torch.where(on[:,None],win[:,None],opinion)
            r=torch.arange(len(i),device=i.device)
            first=data.long().argmax(1)
            fallback=opinion[r,first]
            fork=((opinion!=fallback[:,None])&data).any(1)
            branch=torch.where(fork)[0]
            action=fallback.clone()
            if len(branch):
                b=branch;j=i[b];ch=opinion[b];bits=data[b];tag=(bits.long()*self.masks).sum(1)
                self.nodes+=len(j)
                track=torch.stack((j,t[b],tag,self.depth[j],q[ix][b,3]),1)
                if self.selector is None:
                    if not bits[torch.arange(len(j),device=i.device),role[b]].all():raise ValueError("missing behavior")
                    action[b]=ch[torch.arange(len(j),device=i.device),role[b]]
                    # Emit exactly one observation at a fork; all sibling
                    # paths separately sign its public action partition.
                    emit=torch.where(first[b]==role[b])[0];v=b[emit]
                    self.records.append(torch.cat((track,ch),1).int().cpu().numpy())
                    if len(v):
                        obs,dest=proposals(g[ix[v]],latent[v],legal[v],bad[v],menu[v],opinion[v],data[v],
                               (reach[v],merit[v],left[v]/10.,t[v]/12.,self.depth[i[v]]/N))
                        self.tree.append(torch.cat((track[emit],opinion[v]),1).int().cpu().numpy())
                        self.states.append(obs.half().cpu().numpy());self.branch.append(dest.half().cpu().numpy())
                else:
                    obs,dest=proposals(g[ix[b]],latent[b],legal[b],bad[b],menu[b],ch,bits,
                               (reach[b],merit[b],left[b]/10.,t[b]/12.,self.depth[i[b]]/N))
                    selected=self.selector(obs.half().float(),dest.half().float(),bits,ch)
                    # A control branch never leaves the original option.
                    active=role[b]>0
                    action[b]=torch.where(active,selected,ch[:,0])
                    self.records.append(torch.cat((track,ch,action[b,None]),1).int().cpu().numpy())
                self.first[j]=torch.where(self.depth[j]==0,t[b],self.first[j])
                self.last[j]=t[b];self.depth[j]+=1
                self.eligible[j]=bits&(ch==action[b,None])
            changed=torch.where(action!=opinion[:,0])[0]
            if len(changed):
                v=changed
                self.changes.append(torch.stack((i[v],t[v],opinion[v,0],action[v],fork[v],
                           self.depth[i[v]],self.eligible[i[v]].sum(1)),1).int().cpu().numpy())
            p.program.apply(key,action,cache)
            pick[ix]=action
        return pick.int().cpu().numpy()

    def archive(self,root):
        if not self.eligible.any(1).all():raise ValueError("unsupported path")
        edits=np.concatenate(self.changes) if self.changes else np.empty((0,7),np.int32)
        commitments=np.concatenate(self.records)
        tags=(self.eligible.long()*self.masks).sum(1).cpu().numpy()
        payload=dict(record=commitments,edits=edits,leaf=tags,opening=self.opening.cpu().numpy(),
                    depth=self.depth.cpu().numpy(),first=self.first.cpu().numpy(),last=self.last.cpu().numpy())
        if self.selector is None:
            payload.update(tree=np.concatenate(self.tree),state=np.concatenate(self.states),options=np.concatenate(self.branch))
        f=root/"support.npz";np.savez_compressed(f,**payload)
        return payload,sha(f)
