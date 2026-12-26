"""Cross a learned delayed two-object program with six public plan hypotheses.

The only persistent intent is a pair of anonymous public feature snapshots
plus a proposed deadline. The active branch inherits that intent from the
observed prefix, never from a post-vote or simulated future. At every later
decision the actor can decline the learned recommendation and retain the
original public controller's action.
"""
from pathlib import Path
import numpy as np
import torch
from public_bundle import load,mount
from wave import sha
from harvest_policy import Harvest
from project_network import Project,VERSION,piece,decode

def hand(table,pad):
    valid=(table[:,:,0]>0)&(table[:,:,1]>0)&~pad
    slots=(valid.long().cumsum(1)-1).clamp(0,9)
    b=len(table)
    z=torch.zeros((b,10,51),device=table.device)
    r,s=torch.where(valid)
    z[r,slots[r,s]]=piece(table[r,s])
    return z,torch.arange(10,device=table.device)[None]<valid.sum(1,keepdim=True)

class Joint(Harvest):
    def __init__(self,c,bank,n,active):
        super().__init__(c,bank,n)
        q=load(c.ordered,"cuda")
        if (q["version"]!=VERSION or q["source"]!=sha(Path(__file__).with_name("project_network.py"))
           or q["bank"]!=bank.rules_hash or q["anchor"]!=sha(c.init)):
            raise ValueError("different anonymous resource language")
        self.project=mount(Project(q["width"]).cuda(),q["state"])
        self.accept=torch.tensor(q["issue"],device=active.device)
        # E289's endpoint head alone lost its offline contrast. Only let
        # recommendations sensitive to actual order edit expensive moves.
        self.gates=torch.tensor([max(.64,q["settle"]),max(.64,q["launch"])],device=active.device)
        self.enrolled=active.bool()
        self.temporary=torch.zeros((n//19,2,2,2,51),device=active.device)
        self.index=torch.zeros((n//19,2,2,2),device=active.device,dtype=torch.long)
        self.enable=torch.zeros((n//19,2,2),device=active.device,dtype=torch.bool)
        self.chosen=torch.zeros((n,2,51),device=active.device)
        self.bound=torch.zeros(n,device=active.device,dtype=torch.bool)
        self.nominated=[];self.voted=[];self.executed=[]
        self.measured=torch.zeros(5,device=active.device,dtype=torch.long)

    def suggest(self,gid,t,g,x,y,z,ep,pad,uses,baseline,scores,old,present):
        # Before any engine copy: if a credible ordered pair is at risk,
        # offer a legal way to preserve both. This is merely a proposal.
        r=torch.arange(len(gid),device=gid.device)
        due=uses[r,baseline]
        mask=self.enrolled[gid]&(due!=0)
        selected=torch.where(mask)[0]
        if not len(selected):return old,present
        u=selected
        tokens,valid=hand(x[u],ep[u])
        relevant=(due[u,None]&self.bit)!=0
        allowed=valid[:,:,None]&valid[:,None]&~torch.eye(10,dtype=torch.bool,device=g.device)[None]
        where=allowed&(relevant[:,:,None]|relevant[:,None])
        p=self.project.propose(g[u],z[u],tokens).sigmoid()
        prior=(p-self.accept).masked_fill(~where[:,:,:,None],-2.)
        best,which=prior.flatten(1).max(1)
        d=1+which%2;a=(which//2)//10;b=(which//2)%10
        escort=self.bit[a]|self.bit[b]
        permit=~pad[u]&((uses[u]&escort[:,None])==0)
        ok=(best>0)&permit.any(1)
        w=torch.where(ok)[0]
        self.measured[0]+=len(u)
        if not len(w):return old,present
        ix=u[w];pair=torch.stack((a[w],b[w]),1)
        target=tokens[w[:,None],pair]
        base=scores[ix].float()
        inp=(g[ix],x[ix],y[ix],z[ix],ep[ix],pad[ix],target,d[w],torch.zeros_like(d[w]))
        q=self.project.actions(*inp)
        candidate=(base+.8*q[:,:,1]).masked_fill(~permit[w],-1.e4).argmax(1)
        if (candidate==baseline[ix]).any():raise ValueError("no resource disagreement")
        self.nominated.append(torch.stack((gid[ix],t[ix],old[ix],present[ix],candidate,
                baseline[ix],d[w],best[w],which[w]//2),1).float().cpu().numpy())
        old[ix]=candidate;present[ix]=True
        return old,present

    def bind_order(self,root,child,arms,g,z,table,pad,uses,pair):
        # For every launch and every delay use the same eligibility and
        # confidence at both the real root and all resampled world slots.
        game=root//19
        self.enable[game]=False
        self.bound[root]=False;self.bound[child]=False
        keep=torch.where(self.enrolled[game])[0]
        if not len(keep):return
        i=keep;id_=game[i]
        tokens,slots=hand(table[i],pad[i])
        used=uses[i[:,None],pair[i]]
        changed=used[:,0]^used[:,1]
        relevant=(changed[:,None]&self.bit)!=0
        allowed=((used[:,:,None]&self.bit)==0)&slots[:,None]
        valid=allowed[:,:,:,None]&allowed[:,:,None,:]
        valid&=~torch.eye(10,dtype=torch.bool,device=g.device)[None,None]
        valid&=(relevant[:,:,None]|relevant[:,None,:])[:,None]
        prob=self.project.propose(g[i],z[i],tokens).sigmoid()
        bound=prob[:,None].masked_fill(~valid[:,:,:,:,None],-1.)
        value,ij=bound.flatten(2,3).max(2)
        chosen=torch.stack((ij//10,ij%10),3)
        r=torch.arange(len(i),device=g.device)
        self.temporary[id_]=tokens[r[:,None,None,None],chosen]
        self.index[id_]=chosen
        self.enable[id_]=value>=self.accept
        dest=child[i]
        launch=arms%2;horizon=(arms//2-1).clamp(0,1)
        self.chosen[dest]=self.temporary[id_[:,None],launch[None],horizon[None]]
        self.bound[dest]=self.enable[id_[:,None],launch[None],horizon[None]]&(arms[None]>=2)
        self.measured[1]+=len(i)
        self.measured[2:4]+=self.enable[id_].sum((0,1))
    def activate(self,root,decision,first):
        super().activate(root,decision,first)
        game=root//19
        d=(self.duration[root]-1).clamp(0,1)
        self.bound[root]=(decision>=3)&self.enable[game,first.long(),d]
        self.chosen[root]=self.temporary[game,first.long(),d]
        selected=self.index[game,first.long(),d]
        valid=self.bound[root]
        if valid.any():
            k=torch.where(valid)[0]
            self.voted.append(torch.stack((game[k],self.clock[root[k]],decision[k],
                              first[k],self.duration[root[k]],selected[k,0],selected[k,1]),1).int().cpu().numpy())
    def follow_intent(self,j,t,state,menu,pad,ent,ep,uses,tracked,reference,anchor,locked,obs):
        g,x,y,z,leaf=obs
        awake=self.bound[j]&~locked&~leaf&(t>=self.clock[j])&(t<=self.clock[j]+self.duration[j])
        b=torch.where(awake)[0]
        previous=self.memory[j[b]]
        standard=super().realise(j,t,state,menu,pad,ent,ep,uses,tracked,reference,anchor,locked)
        if not len(b):return standard
        key=j[b];age=t[b]-self.clock[key];remaining=self.duration[key]-age
        args=g[b],x[b],y[b],z[b],ep[b],pad[b],self.chosen[key],remaining,age
        proposed,confidence,agree=decode(self.project,args,anchor[b])
        adopt=(confidence>=self.gates[(remaining>0).long()])&agree
        # Offer buying time for the complete asset pair rather than
        # preserving a single resource and spending its partner en route.
        # Current modifications must match public attributes; an unseen
        # or transformed object makes the agreement defeasible.
        item,valid=hand(x[b],ep[b])
        profile=self.chosen[key]
        same=(item[:,:,None,6:]==profile[:,None,:,6:]).all(3)&valid[:,:,None]
        ready=same.any(1).all(1)&(same.any(2).sum(1)>=2)
        touched=(self.bit*same.any(2)).sum(1)
        safe=(uses[b]&touched[:,None])==0
        r=torch.arange(len(key),device=g.device)
        avoid=ready&(remaining>0)&(~safe[r,standard[b]])&(safe&~pad[b]).any(1)
        original=anchor[b].masked_fill(~safe,-torch.inf).argmax(1)
        independent,_,_=decode(self.project,(*args[:6],profile.flip(1),*args[7:]),anchor[b])
        adopt&=(independent!=proposed)&((remaining==0)|safe[r,proposed])
        selected=torch.where(adopt,proposed,torch.where(avoid,original,standard[b]))
        switch=selected!=standard[b]
        self.measured[4]+=switch.sum()
        live=(key%19)==0
        if live.any():
            k=torch.where(live)[0]
            self.executed.append(torch.stack((key[k]//19,self.clock[key[k]],t[b[k]],remaining[k],
                   reference[b[k]],standard[b[k]],proposed[k],confidence[k],adopt[k],selected[k],avoid[k],ready[k]),1).float().cpu().numpy())
        if switch.any():
            # If the new policy changed a move, repair the inherited
            # posterior using the move actually taken, not its fallback.
            ids=torch.where(switch)[0];k=b[ids]
            _,raw,_=self.ending(state[k],menu[k],pad[k],age[ids])
            rows=torch.arange(len(k),device=g.device)
            self.memory[j[k]]=(previous[ids]+raw.log_softmax(1)[rows,selected[ids]]).log_softmax(1)
            standard[k]=selected[ids]
            # Harvest.data describes the fallback. It is left immutable
            # for ablation; joint-events stores the actual public actions.
        return standard
    def seal_order(self,root):
        cat=lambda a,n:np.concatenate(a) if a else np.empty((0,n))
        offers=cat(self.nominated,9);votes=cat(self.voted,7);acts=cat(self.executed,12)
        if any(((v[:,0]<0)|(v[:,0]>=len(self.enrolled))).any() for v in (offers,votes,acts)):raise ValueError("invalid index")
        who=self.enrolled.cpu().numpy()
        if any(not who[v[:,0].astype(int)].all() for v in (offers,votes,acts)):raise ValueError("control contamination")
        p=root/"joint-events.npz"
        np.savez_compressed(p,offers=offers,votes=votes,actions=acts)
        changed=acts[:,5]!=acts[:,9]
        legs=lambda m:set(map(tuple,acts[m,:2].astype(int).tolist()))
        setup=legs(changed&(acts[:,3]>0));close=legs(changed&(acts[:,3]==0))
        return dict(file=sha(p),eligibility=self.measured.cpu().tolist(),offers=len(offers),
             original_changed=int(((offers[:,3]==0)|(offers[:,4]!=offers[:,2])).sum()),voted=len(votes),
             steps=len(acts),order_sensitive=int(acts[:,8].sum()),bundle_protection=int(acts[:,10].sum()),edits=int(changed.sum()),preparation=len(setup),settlement=len(close),
             both=len(setup&close),games=len(np.unique(acts[changed,0])),harvest_log="before joint correction")
