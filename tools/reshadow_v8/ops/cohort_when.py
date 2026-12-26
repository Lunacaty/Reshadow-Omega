"""R123: listen to every exposed cohort, not just the first one.
Admit only when paired return models forecast net positive capture.
Models see their own lane; no consultation of control siblings.
"""
from cohort_margin import REV,Net,predict,read,rep
from pathlib import Path
import argparse
import numpy as np
import torch
from future_square import run,profiles,encode_state,encode_act
from reversible_square import Stopping
from wave import sha

class Cohorts(Stopping):
    public_cohorts=True
    version="cohort-when-123"
    budget=4
    def __init__(self,c,bank,owner,mask,rivals):
        super().__init__(c,bank,owner,mask,rivals)
        z=torch.load(c.span,weights_only=True,map_location="cpu")
        meta=z["meta"];src=meta["origin"]
        if (meta["version"]!=REV or meta["driver"]!=sha(Path(__file__).with_name("cohort_margin.py"))
           or read(c.span.parent/"summary.json")["sha"]!=sha(c.span)
           or src["engine"]!=sha("bin/DeckSearch.dll") or src["actor"]!=sha(c.direct)
           or src["finish"]!=sha(c.finish) or src["seed"]==c.seed or src["bank"]!=bank.rules_hash):raise ValueError("source mismatch")
        self.nets=[]
        for item in z["weights"]:
            q=Net(meta["features"]);q.load_state_dict(item);self.nets.append(q.cuda().eval())
        self.center=z["center"].cuda();self.scale=z["scale"].cuda()
        self.width=torch.zeros_like(self.uid)
        self.exposures=torch.zeros_like(self.uid)
        self.sign=[]
        self.feed=[];self.orig=[]
        self.manifest=dict(fork_driver=sha(__file__),navigator=sha(Path(__file__).with_name("navigator_match.py")),
            assignment_rule="first positive benefit net of ensemble disagreement; duration maximizing 50:50 paired future margin",span=sha(c.span),
            intervention="Temporarily preserve the public acquisitions present when their first expenditure is proposed. Existing terminal and follow-up proposals have precedence.")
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
        held=torch.where(before<0,fresh,bound)
        l=torch.arange(len(uid),device="cuda")
        trigger=eligible&((held&bits[l,base])!=0)&((before<0)|(t-before<self.width[uid]))
        other=~mask&((bits&held[:,None])==0)
        take=torch.where(trigger&other.any(1))[0]
        if not len(take):return play
        alt=self.cohort_prior[take].masked_fill(~other[take],-torch.inf).argmax(1)
        if not torch.isfinite(self.cohort_prior[take,alt]).all():raise ValueError("bad alternative")
        admit=before[take]>=0
        novel=torch.where(~admit)[0]
        if len(novel):
            j=take[novel];u=uid[j];b=base[j];m=alt[novel]
            state,ops=features(j);v=torch.arange(len(j),device=t.device)
            ex=torch.cat((x[k[j]],extra[j,:e]),2)
            hand=(ex[:,:,0]>0)&(ex[:,:,1]>0)&~ep[k[j]]
            pos=(hand.long().cumsum(1)-1).clamp(0,9)
            members=hand&(((held[j,None]>>pos)&1)>0)
            total=members.long().sum(1)
            bank=(ex*members[:,:,None].float()).sum(1)/total[:,None]
            gap=self.cohort_prior[j,b]-self.cohort_prior[j,m]
            scene=torch.cat((state,ops[v,b],ops[v,m],bank,gap[:,None]),1).half().float()
            event=torch.stack((u,t[j],self.seen[u],total),1)
            inp=((rep(event,scene)-self.center)/self.scale).clamp(-5,5)
            scores=predict(self.nets,inp).mean(-1)
            value,duration=scores.max(1)
            self.exposures[u]+=1
            allow=value>0
            self.width[u[allow]]=duration[allow]+1
            admit[novel]=allow
            self.sign.append((event.int().cpu().numpy(),scores.cpu().numpy()))
        take=take[admit];alt=alt[admit]
        if not len(take):return play
        begin=torch.where(before[take]<0)[0]
        if len(begin):
            j=take[begin];u=uid[j];turn=t[j];m=alt[begin];b=base[j]
            self.start[u]=turn;self.mark[k[j].cpu().numpy()]=0
            state,ops=features(j);row=torch.arange(len(j),device="cuda")
            # Key by hand-position masks only. No future survival or
            # subsequent moves in the training representation.
            weight=(held[j,None]>>torch.arange(10,device="cuda")[None,:])&1
            spread=weight.sum(1)
            moved=self.cohort_prior[j,b]-self.cohort_prior[j,m]
            self.cases.append((torch.stack((u,turn,self.seen[u],b,m,spread>1,self.width[u]),1).int().cpu().numpy(),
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
        i=header[:,0];self.days=self.width.cpu().numpy()[::4]
        props,utility=map(np.concatenate,zip(*self.sign))
        checks=props[utility.max(1)>0,0]
        if (len(np.unique(checks))!=len(checks) or len(checks)!=4*len(i) or not np.isfinite(utility).all()
            or not np.array_equal((utility.argmax(1)+1)[utility.max(1)>0],self.width.cpu().numpy()[checks])):
            raise ValueError("not causal")
        np.savez_compressed(root/"eligibility.npz",h=props,value=utility)
        if (len(set(i))!=len(i)or not np.isin(np.flatnonzero(matched),i).all()or
            (events[:,0]%2!=1).any()or (events[:,1]-events[:,5]>=events[:,6]).any()
            or len(np.unique(events[:,[0,2]],axis=0))!=len(events)or (events[:,3]==events[:,4]).any()
            or not np.array_equal(header[:,4],self.days[i])):
            raise ValueError("not a real linked whole-window intervention")
        f=root/"cohort.npz"
        np.savez_compressed(f,h=header,x=inputs,score=v[i],matched=matched[i],events=events,assignment=self.days)
        def show(m):return profiles(v,m) if m.any() else dict(n=0)
        cross=np.zeros(len(v),bool);idx=events[events[:,1]>events[:,5],0]//4;cross[idx]=True
        return dict(proposals=len(props)//4,opportunities=int((self.exposures[::4]>0).sum()),forecast=sha(root/"eligibility.npz"),file=sha(f),windows=[show(matched&(self.days==k))for k in (1,2,3)],
               across=show(matched&cross),edits=len(events),cross_count=len(idx))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort","learner","transit","time-policy","market","span"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args()
    c.encoder=Path(__file__).with_name("common_outcomes.py")
    run(c,Cohorts)
