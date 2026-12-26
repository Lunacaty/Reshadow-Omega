"""R103. The forgone work of a hard stop can dominate any future value.
On a qualified hand expenditure, preserve that option for ONE decision
while taking a legal public action that spends neither hand nor material.
Next choice goes back to the player, free to spend, stop or do something
else. This is a training intervention, not a rule for the deployed pilot."""
from pathlib import Path
import argparse
import torch
import numpy as np
from common_outcomes import CommonWorld,VERSION,benefits,read
from future_square import Match,Square,run,profiles,encode_state,encode_act
from wave import sha


class Stopping(Square):
    version="reversible-square-103"
    budget=4

    def __init__(self,c,bank,owner,mask,rivals):
        Match.__init__(self,c,bank,owner,mask,rivals)
        self.terminal_scope="relay";self.transit_prior=c.transit
        self.time_policy=c.time_policy;self.adaptive_terminal=True
        self.start=torch.full_like(self.uid,-1)
        self.cases=[];self.tail=[];self.visible=[]
        self.assignment=np.random.default_rng(c.seed+18913).permutation(c.count)%2
        self.strict=torch.as_tensor(self.assignment.repeat(4),device="cuda").bool()
        self.exposures=torch.zeros_like(self.uid)
        data=torch.load(c.market,map_location="cpu",weights_only=True)
        runinfo=read(c.market.parent/"summary.json")
        if (data["version"]!=VERSION or sha(c.encoder)!=data["driver"] or
                runinfo["sha"]!=sha(c.market) or not runinfo["trial"] or
                any(t["seed"]==c.seed or t["bank"]!=bank.rules_hash or t["actor"]!=sha(c.direct)
                    or t["finish"]!=sha(c.finish) for t in data["origins"])):
            raise ValueError("wrong response model")
        self.forecast=CommonWorld(data["width"],data["modes"])
        self.forecast.load_state_dict(data["state"])
        self.forecast.cuda().eval()
        self.manifest=dict(fork_driver=sha(__file__),intervention=
            "direct / do not spend this move, crossed with direct / adaptive terminal planning from next own turn",
            stopping_rule="first spend with another non-pass operation; one reversible change, two widths",
            exposure_levels=[[.02,.35],[.03,.8]])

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
        # Never pass, nominate a prompt, or require retaining any named card.
        available=(y[k,:,7]==0)&(y[k,:,17]==0)&(y[k,:,9]==0)&(y[k,:,0]>=0)&~mask
        spend=(y[k,base,17]>0)|(y[k,base,9]>0)
        j=torch.where((self.start[uid]<0)&~locked&~use&(y[k,0,0]>=0)&available.any(1)&spend)[0]
        if not len(j):return play
        self.exposures[uid[j]]+=1
        initial=base[j]
        scene=g[k[j],:15]
        X=torch.cat((x[k[j]],extra[j,:e]),2)
        Y=torch.cat((y[k[j]],extra[j,e:]),2)
        cols=torch.arange(a,device="cuda")[None,:].expand(len(j),-1)
        leads=torch.cat((initial[:,None],cols),1)
        mix,z=self.forecast(scene,X,Y,ep[k[j]],mask[j],torch.full_like(initial,2),leads,torch.zeros_like(leads))
        gain,harm=benefits(mix,z)
        price=(gain[:,1:]-harm[:,1:]).masked_fill(~available[j],-torch.inf)
        stop=price.argmax(1)
        row=torch.arange(len(j),device="cuda")
        plus=gain[row,1+stop];minus=harm[row,1+stop]
        hard=(plus>=.03)&(plus>=.8*minus)
        broad=(plus>=.02)&(plus>=.35*minus)
        q=torch.where(torch.where(self.strict[uid[j]],hard,broad))[0]
        if not len(q):return play
        jj=j[q];lane=uid[jj];turn=t[jj];b=initial[q];m=stop[q]
        self.start[lane]=turn
        self.mark[k[jj].cpu().numpy()]=0
        play[jj]=torch.where(lane%2==1,m,b)
        s,ops=features(jj);r=torch.arange(len(jj),device="cuda")
        self.cases.append((torch.stack((lane,turn,self.seen[lane],b,m,hard[q],self.exposures[lane]),1).int().cpu().numpy(),
            torch.cat((s,ops[r,b],ops[r,m],plus[q,None],minus[q,None]),1).half().cpu().numpy()))
        # Keep exactly one pre-fork menu per origin for future training.
        u=torch.where(lane%4==0)[0]
        if len(u):
            idx=q[u];k0=k[jj[u]]
            obj=X[idx][~ep[k0]]
            actions=Y[idx][~mask[jj[u]]]
            key=torch.stack((lane[u]//4,turn[u],b[u],m[u],(~ep[k0]).sum(1),(~mask[jj[u]]).sum(1)),1)
            self.visible.append((key.int().cpu().numpy(),g[k0,:16].half().cpu().numpy(),
                obj.half().cpu().numpy(),actions.half().cpu().numpy()))
        return play

    def report_forks(self,root,rows,v,matched,h):
        header,g,x,y=(np.concatenate(q) for q in zip(*self.visible))
        if (len(set(header[:,0]))!=len(header) or header[:,4].sum()!=len(x) or header[:,5].sum()!=len(y)
             or not np.isin(np.flatnonzero(matched),header[:,0]).all()):
            raise ValueError("incomplete pre-fork menus")
        f=root/"reversible.npz"
        np.savez_compressed(f,h=header,g=g,x=x,y=y,score=v[header[:,0]],matched=matched[header[:,0]],
            assignment=self.assignment,considered=self.exposures.cpu().numpy()[::4])
        groups={}
        for i,k in enumerate(("broad","strict")):
            groups[k]=profiles(v,matched&(self.assignment==i))
        return dict(file=sha(f),considered=int(self.exposures[::4].sum()),**groups)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort","learner","transit","time-policy","market"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args()
    c.encoder=Path(__file__).with_name("common_outcomes.py")
    run(c,Stopping)
