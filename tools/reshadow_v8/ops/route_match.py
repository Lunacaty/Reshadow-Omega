"""R82: identical public intent on both seats, vary only what happens
after launch. Both actors have no projections or solver. A single live
program can make recommendations through the second subsequent own turn.
Its clock and conditional executor observe only what was actually played.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import sha
from neural_duel import Match,run
from public_futures import REV as CLOCK,FuturePolicy,encode_state,encode_act
from contingent_route import REV,Itinerary

class Route(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        start=torch.load(c.clock,map_location="cpu",weights_only=True)
        weights=torch.load(c.candidate,map_location="cpu",weights_only=True)
        if (start["version"]!=CLOCK or start["bank"]!=bank.rules_hash or weights["bank"]!=bank.rules_hash
            or start["driver"]!=c.manifest["forecaster"] or weights["driver"]!=c.manifest["execution"]
            or weights["version"]!=REV or not weights["trial"]):
            raise ValueError("uncertified public executor")
        self.core=FuturePolicy(start["width"])
        self.core.load_state_dict(start["state"]);self.core=self.core.cuda().eval()
        self.follow=Itinerary(weights["width"])
        self.follow.load_state_dict(weights["state"]);self.follow=self.follow.cuda().eval()
        self.threshold=start["threshold"];self.cut=weights["threshold"]
        self.public_extra=True
        self.trigger=[]
        self.root=torch.zeros(len(owner),602,device="cuda")
        self.time=torch.full((len(owner),),-1,dtype=torch.long,device="cuda")
        self.index=torch.full_like(self.time,-1);self.override=[];self.consulted=0
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,base,lp=pack
        e=x.shape[1];extra=self.semantics.half().float()
        scene=encode_state(ctx[:,:16],torch.cat((x,extra[:,:e]),2),ep)
        act=encode_act(torch.cat((y,extra[:,e:]),2))
        original=base.clone()
        prior=self.time[uid]
        fresh=torch.where((~locked)&(prior<0))[0]
        if len(fresh):
            first,score,_,_=self.core.select(scene[fresh],act[fresh],pad[fresh],base[fresh])
            z=torch.where(score>=self.threshold)[0]
            if len(z):
                j=fresh[z];lane=uid[j];choice=first[z]
                self.time[lane]=t[j];self.index[lane]=self.seen[lane]
                self.root[lane]=torch.cat((scene[j],act[j,base[j]],act[j,choice]),1)
                original[j]=choice
                self.trigger.append(torch.stack((lane,t[j],self.seen[lane],base[j],choice),1).int().cpu().numpy())
        release=original.clone()
        elapsed=t-prior
        rev=torch.where((self.arm[uid]>0)&(prior>=0)&(elapsed>=0)&(elapsed<=2)&(~locked))[0]
        confidence=torch.zeros_like(t,dtype=torch.float32)
        if len(rev):
            lane=uid[rev]
            step=torch.stack((elapsed[rev],self.seen[lane]-self.index[lane]),1)
            vote,score=self.follow.select(self.root[lane],scene[rev],act[rev],lp[rev],pad[rev],base[rev],step)
            confidence[rev]=score
            choose=score>=self.cut
            release[rev]=torch.where(choose,vote,base[rev])
            self.consulted+=len(rev)
            rows=torch.where(choose)[0]
            if len(rows):
                z=rev[rows]
                self.override.append(torch.stack((uid[z],t[z],base[z],release[z],step[rows,0],step[rows,1],
                                                  (score[rows]*1000000).long()),1).int().cpu().numpy())
        return original,release,self.past[uid],torch.ones_like(uid),confidence
    def training_data(self,root,games,ctrl,play,seat):
        heads=np.concatenate(self.trigger) if self.trigger else np.empty((0,5),int)
        steps=np.concatenate(self.override) if self.override else np.empty((0,7),int)
        launch=np.full((len(games),4),-1,dtype=int);launch[heads[:,0]]=heads[:,1:]
        if (len(set(heads[:,0]))!=len(heads) or not np.array_equal(launch[play],launch[ctrl])
            or not np.isin(steps[:,0],play).all() or (len(steps) and
            (np.any(launch[steps[:,0],0]<0) or not np.array_equal(steps[:,1]-launch[steps[:,0],0],steps[:,4])
             or np.any(steps[:,5]<1) or np.any(steps[:,4]>2) or np.any(steps[:,2]==steps[:,3])))):
            raise ValueError("unpaired launch")
        np.savez_compressed(root/"routes.npz",start=heads,edits=steps)
        refs=games[np.stack((ctrl,play),1),1]
        score=np.where(refs==-2,.5,refs==seat[:,None]).astype("f")
        def partition(group):
            u=np.isin(play,group)
            d=score[u,1]-score[u,0]
            return dict(n=int(u.sum()),gains=int((d>0).sum()),losses=int((d<0).sum()),net=float(d.sum()))
        return dict(file=sha(root/"routes.npz"),launched=len(heads)//2,consulted=self.consulted,issued=len(steps),
                  old=partition(steps[steps[:,4]>0,0]),next_two=partition(steps[steps[:,4]==2,0]),
                  open_early=partition(steps[launch[steps[:,0],0]<=4,0]))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--qualifier",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--clock",type=Path,required=True)
    c=p.parse_args()
    if c.mode!="collect" or sha(c.clock)!=json.loads((c.clock.parent/"summary.json").read_bytes())["sha"]:
        raise ValueError("paired training only")
    c.public_futures=True;c.expected=REV;c.explore=True
    c.scope="Same early fork on both seats; no projections; conditional execution on challenger only."
    c.variant="public-route-82"
    c.manifest=dict(live_driver=sha(__file__),forecaster=sha(Path(__file__).with_name("public_futures.py")),
        clock_sha=sha(c.clock),execution=sha(Path(__file__).with_name("contingent_route.py")))
    run(c,Route)
