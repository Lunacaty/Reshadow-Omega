"""Create a causal tape from R50 *training games only*.

Record all voluntary decisions backed by new, held-out determinizations
and a uniform 1/7 sample of unguided decisions. Store both the raw actor's
choice and the choice actually executed.  No other seat's menu, realized
draws, checked world, game identifier or terminal outcome enters a policy
tensor. Use the pair assignment only in the learning loss.
"""
import argparse,json
from pathlib import Path
import numpy as np
from wave import sha
from navigator_match import Match,run

class Capture(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        self.side=owner;self.authorized=active
        self.rows=[];self.samples=np.zeros(len(owner),np.int32)
        self.fallback=np.zeros(len(owner),np.int32)
        self.noise=np.random.default_rng(c.seed+87314)
        if c.mode!="collect":raise ValueError("no blind learning")
    def __call__(self,step,h,slab,e,a):
        before=len(self.choices)
        action=super().__call__(step,h,slab,e,a)
        game=h[:,0]
        real=self.authorized[game]&(self.side[game]==h[:,1])&(h[:,4]>0)&(h[:,3]>1)
        asserted=(h[:,7]==1)&real
        baseline=action[:,0].copy()
        if asserted.any():
            if len(self.choices)!=before+1:raise ValueError("missing actor choice")
            rows=self.choices[-1]
            if not (np.array_equal(rows[:,0],game[asserted]) and np.array_equal(rows[:,3],action[asserted,0])):
                raise ValueError("advice order")
            baseline[asserted]=rows[:,2]
        selected=real&(asserted|(self.noise.integers(0,7,len(h))==0))
        self.samples[game[real]]+=1
        idx=np.flatnonzero(selected)
        if not len(idx):return action
        gid=game[idx];entities=h[idx,2];legal=h[idx,3]
        obs=np.stack((gid,h[idx,4],self.samples[gid],entities,legal,baseline[idx],
                        action[idx,0],asserted[idx],self.fallback[gid]),1).astype("i4")
        self.fallback[gid]+=(baseline[idx]!=action[idx,0]).astype("i4")
        start=16+52*e;end=start+172*a
        s=slab.numpy()[idx,:end]
        x=s[:,16:start].reshape(-1,e,52)[np.arange(e)[None,:]<entities[:,None]]
        y=s[:,start:end].reshape(-1,a,172)[np.arange(a)[None,:]<legal[:,None]]
        self.rows.append((obs,s[:,:16].astype("f2"),x.astype("f2"),y.astype("f2")))
        return action

    def training_data(self,root,games,control,active,seat):
        h,g,x,y=[np.concatenate(z) for z in zip(*self.rows)]
        if not (h[:,7].sum()>0 and h[:,3].sum()==len(x) and h[:,4].sum()==len(y) and
            np.all(self.authorized[h[:,0]]) and np.isfinite(g).all() and np.isfinite(x).all() and np.isfinite(y).all()):
            raise ValueError("invalid public tape")
        winner=games[:,1]
        if (winner==-1).any():raise ValueError("unresolved or variable denominator")
        weight=np.where(winner==-2,.5,winner==self.side).astype("f")
        gain=weight[active]-weight[control]
        pairs=h[:,0]//2
        target=(weight[h[:,0]]==1)&(h[:,7]>0)
        changed=(h[:,5]!=h[:,6])
        first=changed&(h[:,8]==0)
        path=root/"public_interventions.npz"
        np.savez_compressed(path,h=h,g=g,x=x,y=y,score=weight,gain=gain,
                            eligible=self.samples[active],rival=self.rival.cpu().numpy()[active])
        return dict(sha=sha(path),source=sha(__file__),eligible=int(self.samples.sum()),rows=len(h),
                    guided=int(h[:,7].sum()),success=int(target.sum()),changed=int(changed.sum()),
                    games=int(first.sum()),rescues=int((first&(gain[pairs]>0)).sum()),rate=7,
                    schema="anonymous-pre-action-1")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for key in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+key,type=int,required=True)
    p.add_argument("--mode",choices=["collect"],required=True)
    run(p.parse_args(),match=Capture)
