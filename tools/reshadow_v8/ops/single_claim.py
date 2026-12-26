"""R125. Intervene on ONE freshly issued option that the direct actor
is about to spend, never on its siblings. Randomize the observation clock:
right at creation, later expenditure, or a randomly delayed opportunity.
No card features determine admission or the assigned waiting time.
"""
from pathlib import Path
import argparse
import numpy as np
import torch
from future_square import run,profiles,encode_state,encode_act
from reversible_square import Stopping
from wave import sha

class SingleClaim(Stopping):
    public_cohorts=True
    version="single-claim-125"
    budget=4
    def __init__(self,c,bank,owner,mask,rivals):
        super().__init__(c,bank,owner,mask,rivals)
        rng=np.random.default_rng(c.seed+301411)
        self.days=rng.permutation(c.count)%3+1
        self.width=torch.as_tensor(self.days.repeat(4),device='cuda')
        perm=lambda n:torch.as_tensor((rng.permutation(c.count)%n).repeat(4),device="cuda")
        self.cohort_arm=perm(4)
        self.delay=perm(16)+1
        self.rank=perm(2520)
        self.feed=[];self.orig=[];self.newborn=[]
        self.manifest=dict(fork_driver=sha(__file__),navigator=sha(Path(__file__).with_name("navigator_match.py")),
            assignment_rule="Uniform 1, 2, 3 own turns, paired before each deal. No change in untriggered games.",
            intervention="Temporarily preserve one public option the unmodified policy is about to spend. Arms 0,1: at issue; 2: later; 3: any after an assigned delay. A verified finish preempts this delay.")
    def square_action(self,h,slab,e,a,k,uid,t,mask,base,play,locked,use,extra,g,x,y,ep):
        def features(j):
            s=encode_state(g[k[j]].half().float(),torch.cat((x[k[j]],extra[j,:e]),2).half().float(),ep[k[j]])
            ops=encode_act(torch.cat((y[k[j]],extra[j,e:]),2).half().float())
            return s,ops
        late=torch.where(use & (play!=base))[0]
        if len(late):
            s,ops=features(late);v=torch.arange(len(late),device="cuda")
            self.tail.append((torch.stack((uid[late],t[late],self.seen[uid[late]],base[late],play[late]),1).int().cpu().numpy(),
                torch.cat((s,ops[v,base[late]],ops[v,play[late]]),1).half().cpu().numpy()))
        offset=16+52*e+172*a+24*(e+a)
        wire=slab[:,offset:offset+2*a].view(len(h),a,2).to("cuda")[k].long()
        bits=wire[:,:,0];note=wire[:,0,1]
        fresh=note&1023;bound=(note>>10)&1023
        before=self.start[uid]
        eligible=(note>>20==1)&~locked&~use
        newborn=wire[:,1,1]&1023
        group=self.cohort_arm[uid]
        support=torch.where(group<2,newborn,torch.where(group==2,fresh&~newborn,fresh))
        eligible&=(before>=0)|(group!=3)|(self.seen[uid]>=self.delay[uid])
        l=torch.arange(len(uid),device="cuda")
        risk=support&bits[l,base]
        slots=1<<torch.arange(10,device="cuda")
        available=(risk[:,None]&slots[None,:])>0
        lottery=self.rank[uid]%available.long().sum(1).clamp_min(1)
        singled=(((available.long().cumsum(1)==lottery[:,None]+1)&available)*slots[None,:]).sum(1)
        held=torch.where(before<0,singled,bound)
        trigger=eligible&((held&bits[l,base])!=0)&((before<0)|(t-before<self.width[uid]))
        other=~mask&((bits&held[:,None])==0)
        take=torch.where(trigger&other.any(1))[0]
        if not len(take):return play
        alt=self.cohort_prior[take].masked_fill(~other[take],-torch.inf).argmax(1)
        if not torch.isfinite(self.cohort_prior[take,alt]).all():raise ValueError("bad alternative")
        begin=torch.where(before[take]<0)[0]
        if len(begin):
            j=take[begin];u=uid[j];turn=t[j];m=alt[begin];b=base[j]
            self.start[u]=turn;self.mark[k[j].cpu().numpy()]=held[j].cpu().numpy()
            state,ops=features(j);row=torch.arange(len(j),device="cuda")
            # Key by hand-position masks only. No future survival or
            # subsequent moves in the training representation.
            weight=(held[j,None]>>torch.arange(10,device="cuda")[None,:])&1
            spread=weight.sum(1)
            moved=self.cohort_prior[j,b]-self.cohort_prior[j,m]
            self.cases.append((torch.stack((u,turn,self.seen[u],b,m,group[j]<2,self.width[u]),1).int().cpu().numpy(),
                torch.cat((state,ops[row,b],ops[row,m],spread[:,None].float(),moved[:,None]),1).half().cpu().numpy()))
            only=torch.where(u%4==0)[0]
            if len(only):
                v=j[only]
                # Preserve only public escrow members and their current
                # mechanics. The ordering is the same self-visible hand.
                ex=torch.cat((x[k[v]],extra[v,:e]),2)
                hand=(ex[:,:,0]>0)&(ex[:,:,1]>0)&~ep[k[v]]
                pos=(hand.long().cumsum(1)-1).clamp(0,9)
                selected=hand&(((held[v,None]>>pos)&1)>0)
                if not torch.equal(selected.sum(1),spread[only]):raise ValueError("wrong public linkage")
                bank=(ex*selected[:,:,None].float()).sum(1)/spread[only,None]
                assert (spread[only]==1).all()
                self.newborn.append(torch.stack((uid[v]//4,group[v],held[v],bits[v,b[only]],newborn[v],
                                    fresh[v],self.delay[uid[v]]),1).int().cpu().numpy())
                self.orig.append((torch.stack((uid[v]//4,t[v],self.seen[uid[v]],spread[only],self.width[uid[v]]),1).int().cpu().numpy(),
                    torch.cat((state[only],ops[only,b[only]],ops[only,m[only]],bank,moved[only,None]),1).half().cpu().numpy()))
        change=take[uid[take]%2==1]
        event=uid[take]%2==1
        if len(change):
            play[change]=alt[event]
            self.feed.append(torch.stack((uid[change],t[change],self.seen[uid[change]],base[change],play[change],
                                       self.start[uid[change]],self.width[uid[change]]),1).int().cpu().numpy())
        return play
    def report_forks(self,root,rows,v,matched,h):
        header,inputs=map(np.concatenate,zip(*self.orig))
        events=np.concatenate(self.feed)
        i=header[:,0]
        issues=np.concatenate(self.newborn)
        if ((issues[:,0]!=i).any() or not (header[:,3]==1).all()
            or not (issues[:,2]&issues[:,3]).all()or not (issues[:,2]&issues[:,5]).all()
            or not (issues[issues[:,1]<2,2]&issues[issues[:,1]<2,4]).all()
            or (issues[issues[:,1]==2,2]&issues[issues[:,1]==2,4]).any()):
            raise ValueError("not a singular at-risk option")
        if (len(set(i))!=len(i)or not np.isin(np.flatnonzero(matched),i).all()or
            (events[:,0]%2!=1).any()or (events[:,1]-events[:,5]>=events[:,6]).any()
            or len(np.unique(events[:,[0,2]],axis=0))!=len(events)or (events[:,3]==events[:,4]).any()
            or not np.array_equal(header[:,4],self.days[i])):
            raise ValueError("not a real linked whole-window intervention")
        f=root/"cohort.npz"
        np.savez_compressed(f,h=header,x=inputs,events_at_issue=issues,score=v[i],matched=matched[i],events=events,assignment=self.days)
        def show(m):return profiles(v,m) if m.any() else dict(n=0)
        cross=np.zeros(len(v),bool);idx=events[events[:,1]>events[:,5],0]//4;cross[idx]=True
        q=self.cohort_arm[::4].cpu().numpy()
        return dict(file=sha(f),timing=[show(matched&m)for m in (q<2,q==2,q==3)],windows=[show(matched&(self.days==k))for k in (1,2,3)],
               across=show(matched&cross),edits=len(events),cross_count=len(idx))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort","learner","transit","time-policy","market"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args()
    c.encoder=Path(__file__).with_name("common_outcomes.py")
    run(c,SingleClaim)
