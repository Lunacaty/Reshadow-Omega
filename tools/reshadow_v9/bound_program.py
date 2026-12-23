"""An addressed program, not nine independent opinions about later play.
One plan can bind several resources, with distinct duties in each route.
In live play every binding is to the owner's current visible instance.
"""
from collections import Counter
import torch
from torch import nn
import torch.nn.functional as F
from .stock_plan import H,relations
from .options import OptionState

G=5
R=6
WIDTH=4+R+G

def conditional(y,z,assign,legal):
    """Expert hint only used by training/paired diagnostics; deployment
    supplies the very same query from own plan manager and bindings."""
    if z.shape!=(legal.shape[0],)or assign.shape!=(len(z),H,R):
        raise ValueError("impossible conditional program")
    key=y["object"]
    goal=y["goal_emb"][z].float()
    roles=assign[...,1:].float()
    amount=roles.sum((1,2)).clamp_min(1.)
    stock=torch.einsum("bhr,bhrd->bd",roles,key)/amount[:,None]
    direct=torch.einsum("bahf,bhr,bafr->ba",y["rel"],roles,y["touch"])
    delta=(stock[:,None,:]+goal[:,None,:])*y["query"]
    logits=y["anchor"]+torch.where(z[:,None]>0,(direct+delta.sum(-1)/8),0.)
    return logits.masked_fill(~legal,-1e4)

class BoundProgram(nn.Module):
    def __init__(self,d,k,signed_renewal=False):
        super().__init__()
        if k!=G:raise ValueError("bad plan vocabulary")
        self.signed_renewal=bool(signed_renewal)
        self.ctx=nn.Sequential(nn.Linear(3*d,d),nn.LayerNorm(d),nn.SiLU())
        self.object_ctx=nn.Sequential(nn.Linear(2*d,d),nn.LayerNorm(d),nn.SiLU())
        self.intents=nn.Linear(d,G*R)
        self.maintain=nn.Linear(d,G*R)
        self.benefit=nn.Sequential(nn.Linear(2*d,d//2),nn.LayerNorm(d//2),nn.SiLU(),nn.Linear(d//2,G-1))
        self.rescore=nn.Linear(d,G-1,bias=False)
        self.goal=nn.Parameter(torch.randn(G,16)*.03)
        self.actors=nn.Linear(d,16*(R-1))
        self.project=nn.Sequential(nn.Linear(2*d+36,d//2),nn.LayerNorm(d//2),nn.SiLU())
        self.touch=nn.Linear(d//2,3*(R-1),bias=False)
        self.query=nn.Linear(d//2,16,bias=False)
        for layer in (self.touch,self.query,self.rescore,self.maintain):
            nn.init.zeros_(layer.weight)
            if layer.bias is not None:nn.init.zeros_(layer.bias)
        nn.init.zeros_(self.benefit[-1].weight)
        nn.init.constant_(self.benefit[-1].bias,-.18)
    def forward(self,base,acts,state,memory,batch,last,entities):
        b,a=base.shape
        if last is None or last.shape!=(b,H+1,WIDTH):raise ValueError("unbound program")
        def hand(x):return F.pad(x[:,:H],(0,0,0,max(0,H-x.shape[1])))
        vec=hand(batch.entity)
        slots=torch.arange(H,device=base.device)[None,:]
        exists=(slots<torch.round(batch.global_vec[:,11:12]*9))&(vec[:,:,0]>.5)&(vec[:,:,7]>.5)&(vec[:,:,15]>0)&(batch.global_vec[:,:1]>0)
        keys=torch.stack((vec[:,:,15],vec[:,:,12],hand(batch.entity_rule[...,None])[...,0],
              batch.global_vec[:,29:30].expand(-1,H)),dim=-1).float()*exists[...,None]
        valid=batch.legal_valid
        pooled=(acts*valid[...,None]).sum(1)/valid.sum(1).clamp_min(1).unsqueeze(-1).to(acts.dtype)
        ctx=self.ctx(torch.cat([state,memory,pooled],dim=-1))
        token=self.object_ctx(torch.cat([hand(entities),ctx[:,None].expand(-1,H,-1)],-1))
        old=last[:,H,4+R:]
        old_alive=old[...,1:]*((last[:,H,0:1]==batch.global_vec[:,29:30]).float())
        same=(keys[:,:,None,:]==last[:,None,:H,:4]).all(-1)&(keys[:,:,None,0]>0)
        prior=same.float()@last[:,:H,4:4+R].float()
        active=F.pad(old_alive,(1,0))
        role_scores=self.intents(token).reshape(b,H,G,R).float()+(1.5*torch.tanh(
            self.maintain(token).reshape(b,H,G,R).float())*prior[:,:,None]*active[:,None,:,None])
        roles=role_scores.softmax(-1)*exists[:,:,None,None]
        # Sum is over actual alive resources, not arbitrary duplicate IDs.
        declared=(roles[:,:,:,1:].amax(-1)-roles[:,:,:,0])*exists[:,:,None]
        goal_strength=declared.amax(1)[:,1:]
        launch=.7*torch.tanh(self.benefit(torch.cat([ctx,pooled],-1)).float())
        redo=.7*torch.tanh(self.rescore(ctx).float())
        merits=torch.where(old_alive>.5,redo,launch) if self.signed_renewal else launch+(redo/2.8)*old_alive
        scores=torch.cat([torch.zeros_like(merits[:,:1]),merits],-1)
        # Requiring a recognized binding prevents "save every card" and
        # makes the null route genuinely executable at its original logits.
        choice=torch.cat([scores[:,:1],scores[:,1:].masked_fill(goal_strength<.055,-2.)],-1).argmax(-1)
        ix=torch.arange(b,device=base.device)
        desired=roles[ix,:,choice,:]*((choice!=0)[:,None,None])
        q=self.project(torch.cat([acts,acts*ctx[:,None],batch.legal.to(acts.dtype)],-1))
        # Sample/score the complete tuple (goal, jointly bound assets).
        y=dict(anchor=base.float().masked_fill(~valid,-1e4),rel=relations(batch,exists),
            touch=self.touch(q).reshape(b,a,3,R-1).float(),query=self.query(q).float(),
            object=self.actors(token).view(b,H,R-1,16).float(),goal_emb=self.goal,
            manager=scores,launch_value=launch,renew_value=redo,role_scores=role_scores,roles=roles,assign=desired,selected=choice,exists=exists)
        logits=conditional(y,choice,desired,valid)
        carry=torch.cat([keys,desired,last.new_zeros((b,H,G))],-1)
        plan=torch.cat([batch.global_vec[:,29:30].float(),last.new_zeros((b,3+R)),F.one_hot(choice,G).float()],1)
        return dict(**y,logits=logits,option=torch.cat([carry,plan[:,None]],dim=1))

class BoundState(OptionState):
    def __init__(self,device):
        super().__init__(device)
        self.empty=torch.zeros(H+1,WIDTH,device=device)
    def update(self,meta,next_goal):
        if next_goal.shape!=(len(meta),H+1,WIDTH):raise ValueError("missing plan tuple")
        for row,n in zip(meta,next_goal.detach().unbind(),strict=True):
            self.pending[int(row[0]),int(row[4])]=n
            self.trace.append((int(row[2]),int(row[5]),n))
    def summary(self):
        if self.pending:raise ValueError("orphan plan tuple")
        prev={};h=Counter();span=multi=changes=0
        body=torch.stack([n for _,_,n in self.trace]).tolist()if self.trace else []
        for (p,t,_),n in zip(self.trace,body,strict=True):
            g=max(range(G),key=n[H][4+R:].__getitem__)
            m=sum(u[0]>0 and max(range(R),key=u[4:4+R].__getitem__)!=0 for u in n[:H])
            h[g]+=1;multi+=g>0 and m>=2
            if p in prev:
                o,day=prev[p];span+=g>0 and g==o and t>day;changes+=g!=o
            prev[p]=g,t
        return dict(parents=len(prev),menus=len(body),choices=dict(h),cross_turn=span,switch=changes,multi_binding=multi)
