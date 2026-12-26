"""R112. Evaluate the neural estimate of conditional preparation.

The same candidate is executed both unassisted and with a navigator on later
turns. A pre-allocated exploratory quarter tests the most promising remaining
alternative even when the network abstains. No tactical action is predicted
or rewarded by a named example; every payoff comes from a completed game.
"""
from pathlib import Path
import argparse
import torch
import numpy as np
from common_outcomes import read
from future_square import run,profiles,encode_state,encode_act
from reversible_square import Stopping
from wave import sha
from branch_exchange import Exchange,embed,mean
from deliberation_clock import Clock

class Conditional(Stopping):
    version="assisted-acquisition-112"
    budget=4
    def __init__(self,c,bank,owner,mask,rivals):
        super().__init__(c,bank,owner,mask,rivals)
        rng=np.random.default_rng(c.seed+49597)
        self.reserve=rng.permutation(c.count)%4==0
        self.probe=torch.as_tensor(self.reserve.repeat(4),device="cuda")
        self.delay=torch.as_tensor(np.array([0,3,7,11,15])[rng.permutation(c.count)%5].repeat(4),device="cuda")
        self.samples=[]
        data=torch.load(c.joint,map_location="cpu",weights_only=True)
        q=read(c.joint.parent/"summary.json")
        files={"overlap-exchange-108":"branch_exchange.py","stratified-exchange-110":"stratified_exchange.py"}
        training=Path(__file__).with_name(files[q["version"]]);d=data["description"]
        if (sha(c.joint)!=q["sha"] or d["teacher"]!=sha(c.market) or d["clock"]!=sha(c.clock)
            or d["actor"]!=sha(c.direct)or d["finish"]!=sha(c.finish)or d["bank"]!=bank.rules_hash
            or data["driver"]!=sha(training)or c.seed in (d["start_seed"],d.get("second",{}).get("start_seed"))):
            raise ValueError("candidate provenance")
        self.pool=[]
        for params in data["states"]:
            net=Exchange(data["features"],data["width"]);net.load_state_dict(params)
            self.pool.append(net.cuda().eval())
        f=torch.load(c.clock,map_location="cpu",weights_only=True)
        self.encoder=Clock(f["width"]);self.encoder.load_state_dict(f["net"]);self.encoder.cuda().eval()
        self.cut=max(.012,float(data["cuts"]["supported"]))
        self.manifest=dict(fork_driver=sha(__file__),inherited=sha(Path(__file__).with_name("reversible_square.py")),
            intervention="candidate ranked for later execution crossed with disabled vs next-turn enabled support",
            training_driver=sha(training),weights=sha(c.joint),clock=sha(c.clock),
            cut=self.cut,exploratory=int(self.reserve.sum()),offsets=[0,3,7,11,15])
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
        ready=(self.start[uid]<0)&~locked&~use&(self.seen[uid]>=self.delay[uid])&(y[k,0,0]>=0)
        j=torch.where(ready)[0]
        if not len(j):return play
        b=base[j];lane=uid[j];M=mask[j]
        X=torch.cat((x[k[j]],extra[j,:e]),2).half().float()
        Y=torch.cat((y[k[j]],extra[j,e:]),2).half().float()
        features0=embed(self.forecast,self.encoder,g[k[j],:15].half().float(),X,Y,ep[k[j]],M,b)
        logits=torch.stack([mean(net(features0))for net in self.pool])
        expected=logits.mean(0);std=logits.std(0,unbiased=False)
        conservative=(expected-.75*std)
        v=(conservative[:,:,1]*8192).round()/8192
        v=v.masked_fill(M,-torch.inf).scatter(1,b[:,None],-torch.inf)
        high,chosen=v.max(1)
        take=torch.where((high>=self.cut)|self.probe[lane])[0]
        if not len(take):return play
        jj=j[take];actor=uid[jj];turn=t[jj];base0=b[take];move=chosen[take]
        self.start[actor]=turn
        self.mark[k[jj].cpu().numpy()]=0
        play[jj]=torch.where(actor%2==1,move,base0)
        s,ops=features(jj);row=torch.arange(len(jj),device="cuda")
        estim=expected[take,move];sd=std[take,move]
        self.cases.append((torch.stack((actor,turn,self.seen[actor],base0,move,
                     ~self.probe[actor],self.delay[actor]),1).int().cpu().numpy(),
                     torch.cat((s,ops[row,base0],ops[row,move],estim,sd),1).half().cpu().numpy()))
        u=torch.where(actor%4==0)[0]
        if len(u):
            key=torch.stack((actor[u]//4,turn[u],base0[u],move[u],self.seen[actor[u]]),1)
            self.samples.append((key.int().cpu().numpy(),
                features0[take[u],move[u]].half().cpu().numpy(),
                torch.cat((estim[u],sd[u]),1).cpu().numpy()))
        return play
    def report_forks(self,root,rows,v,matched,h):
        info,z,pred=map(np.concatenate,zip(*self.samples))
        i=info[:,0]
        if len(i)!=len(np.unique(i))or not np.isin(np.flatnonzero(matched),i).all():
            raise ValueError("incomplete offer")
        f=root/"conditional.npz"
        np.savez_compressed(f,h=info,x=z,prediction=pred,score=v[i],matched=matched[i],explore=self.reserve[i])
        negative=np.zeros(len(v),bool);negative[i]=pred[:,0]<=0
        def measure(use):
            if not use.any():return {"n":0}
            return profiles(v,use)
        return dict(file=sha(f),selected=measure(matched&~self.reserve),probe=measure(matched&self.reserve),
             deliberate=measure(matched&~self.reserve&negative),ordinary_selected=int((~self.reserve).sum()))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort","learner","transit","time-policy","market","clock","joint"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args()
    c.encoder=Path(__file__).with_name("common_outcomes.py")
    run(c,Conditional)

