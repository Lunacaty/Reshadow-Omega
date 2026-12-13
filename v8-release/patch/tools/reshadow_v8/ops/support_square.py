"""R107. Randomize ONE intervention from the full legal menu.

A fixed propensity is recorded at each eligible decision. All alternatives
have support, not just 'stop' or 'wait'. Four games share the same opening,
randomization key and pre-intervention policy, but never share an observation
at runtime. The trial is for off-policy contrasts of *ordinary* decisions,
not a production actuator. No hardcoded role, card or outcome preference.
"""
from pathlib import Path
import argparse
import torch
import numpy as np
from common_outcomes import benefits
from future_square import run,profiles,encode_state,encode_act
from reversible_square import Stopping
from wave import sha

VERSION="logged-support-107"

def choose(gain,harm,legal,u):
    # One uniform component guarantees support. Rounding the public score
    # gives equal probability to aliases with indistinguishable projections.
    score=(gain-harm).clamp(-1,1)
    z=(score*1024).round()/1024
    w=torch.where(legal,torch.exp(11*z.clamp(-.55,.55)),0.)
    odds=.70*w/w.sum(1,keepdim=True)+.30*legal.float()/legal.sum(1,keepdim=True)
    # Independent pre-deal draw. Trailing illegal options cannot be chosen.
    cdf=odds.double().cumsum(1)
    hit=(cdf>u[:,None]*cdf[:,-1:])&legal
    selected=hit.long().argmax(1)
    return selected,odds

class Support(Stopping):
    version=VERSION
    budget=4
    def __init__(self,c,bank,owner,mask,rivals):
        super().__init__(c,bank,owner,mask,rivals)
        rng=np.random.default_rng(c.seed+49597)
        self.delivery=(rng.permutation(c.count)%5).astype("i8")
        self.when=torch.as_tensor(np.array([0,3,7,11,15])[self.delivery].repeat(4),device="cuda")
        self.u=torch.as_tensor(rng.random(c.count).repeat(4),device="cuda")
        self.menus=[]
        self.manifest=dict(fork_driver=sha(__file__),inherited=sha(Path(__file__).with_name("reversible_square.py")),
            intervention="one public alternative, independently crossed with terminal planning from next turn",
            propensity="30% uniform; 70% annealed public paired margin over the legal nonbaseline menu",
            stopping_rule="first ordinary decision at or after assigned offset; preserve immediate-finisher commitments",
            offsets=[0,3,7,11,15])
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
        eligible=(self.start[uid]<0)&~locked&~use&(self.seen[uid]>=self.when[uid])&(y[k,0,0]>=0)
        j=torch.where(eligible)[0]
        if not len(j):return play
        lane=uid[j];turn=t[j];b=base[j]
        scene=g[k[j],:15]
        X=torch.cat((x[k[j]],extra[j,:e]),2)
        Y=torch.cat((y[k[j]],extra[j,e:]),2)
        cols=torch.arange(a,device="cuda")[None,:].expand(len(j),-1)
        leads=torch.cat((b[:,None],cols),1)
        mix,z=self.forecast(scene,X,Y,ep[k[j]],mask[j],torch.full_like(b,2),leads,torch.zeros_like(leads))
        gain,harm=benefits(mix,z)
        row=torch.arange(len(j),device="cuda")
        legal=(~mask[j])&(cols!=b[:,None])
        m,odds=choose(gain[:,1:],harm[:,1:],legal,self.u[lane])
        if not legal[row,m].all():raise ValueError("unavailable action")
        ps=odds[row,m]
        self.start[lane]=turn
        self.mark[k[j].cpu().numpy()]=0
        play[j]=torch.where(lane%2==1,m,b)
        s,ops=features(j)
        plus=gain[row,1+m];minus=harm[row,1+m]
        self.cases.append((torch.stack((lane,turn,self.seen[lane],b,m,plus>minus,self.when[lane]),1).int().cpu().numpy(),
            torch.cat((s,ops[row,b],ops[row,m],plus[:,None],minus[:,None],ps[:,None]),1).half().cpu().numpy()))
        u=torch.where(lane%4==0)[0]
        if len(u):
            k0=k[j[u]];allowed=~mask[j[u]]
            key=torch.stack((lane[u]//4,turn[u],b[u],m[u],(~ep[k0]).sum(1),allowed.sum(1)),1)
            by_action=torch.stack((odds[u],gain[u,1:],harm[u,1:]),2)
            self.menus.append((key.int().cpu().numpy(),g[k0,:16].half().cpu().numpy(),
                X[u][~ep[k0]].half().cpu().numpy(),Y[u][allowed].half().cpu().numpy(),
                by_action[allowed].float().cpu().numpy()))
        return play

    def report_forks(self,root,rows,v,matched,h):
        header,g,x,y,planner=(np.concatenate(q)for q in zip(*self.menus))
        uid,t,b,a,nob,nac=header.astype("i8").T
        start=nac.cumsum()-nac;p=planner[:,0]
        actual=p[start+a]
        if (not np.isin(np.flatnonzero(matched),uid).all()or len(set(uid))!=len(header)
            or nob.sum()!=len(x)or nac.sum()!=len(y)or len(planner)!=len(y)
            or not np.isfinite(planner).all()or np.any(actual<=0)or (b==a).any()or p[start+b].any()
            or not np.allclose(np.add.reduceat(p,start),1,atol=2e-6)
            or (np.add.reduceat((p>0).astype("i4"),start)!=nac-1).any()):
            raise ValueError("incomplete or impossible intervention")
        f=root/"support.npz"
        np.savez_compressed(f,h=header,g=g,x=x,y=y,planner=planner,score=v[uid],matched=matched[uid],
            offset=self.delivery[uid])
        by_time={str(i):profiles(v,matched&(self.delivery==i)) for i in range(5)}
        return dict(file=sha(f),roots=len(header),support=int((p>0).sum()),
                    selected_min=float(actual.min()),complete=bool(len(header)==int(matched.sum())),offsets=by_time)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort","learner","transit","time-policy","market"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args()
    c.encoder=Path(__file__).with_name("common_outcomes.py")
    run(c,Support)

