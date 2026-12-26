"""R80 live experiment. No planner, no opponent peeking, no special
cards, no replay of the teacher's subsequent decisions. Change *one*
action at the first sufficiently valuable public state and measure the
real cost of giving the continuation back to the same unassisted net.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import sha
from neural_duel import Match,run
from public_futures import REV,FuturePolicy,encode_state,encode_act

class Deploy(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        w=torch.load(c.candidate,map_location="cpu",weights_only=True)
        if (w["version"]!=REV or w["bank"]!=bank.rules_hash or
            w["driver"]!=sha(Path(__file__).with_name("public_futures.py"))):
            raise ValueError("wrong public teacher or rules")
        self.core=FuturePolicy(w["width"])
        self.core.load_state_dict(w["state"]);self.core=self.core.cuda().eval()
        self.threshold=w["threshold"];self.public_extra=True
        self.cases=[]
        self.tail=torch.zeros(len(owner),3,223,device="cuda")
        self.start=torch.full((len(owner),),-1,dtype=torch.long,device="cuda")
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,base,lp=pack
        e=x.shape[1];extra=self.semantics.half().float()
        scene=encode_state(ctx[:,:16],torch.cat((x,extra[:,:e]),2),ep)
        act=encode_act(torch.cat((y,extra[:,e:]),2))
        option,worth,support,ev=self.core.select(scene,act,pad,base)
        change=(self.arm[uid]>0)&(~locked)&(self.start[uid]<0)&(worth>=self.threshold)
        vote=torch.where(change,option,base)
        r=torch.where(change)[0]
        if len(r):
            take=uid[r]
            self.start[take]=t[r]
            self.cases.append((torch.stack((take,t[r],self.seen[take],base[r],option[r]),1).int().cpu().numpy(),
                torch.cat((scene[r],act[r,base[r]],act[r,option[r]],worth[r,None],support[r,None],ev[r,None]),1).cpu().numpy()))
        lag=t-self.start[uid]
        hit=(self.start[uid]>=0)&(lag>=0)&(lag<=2)&(self.tail[uid,lag.clamp(0,2),222]==0)
        self.tail[uid[hit],lag[hit],:222]=scene[hit]
        self.tail[uid[hit],lag[hit],222]=1
        return base,vote,self.past[uid],torch.ones_like(uid),worth.clamp(0.,1.)
    def training_data(self,root,games,ctrl,play,seat):
        if not self.cases:return dict(proposals=0)
        h=np.concatenate([x[0] for x in self.cases]);f=np.concatenate([x[1] for x in self.cases])
        lane=h[:,0];pair=lane//2
        if len(set(lane))!=len(h) or not np.array_equal(lane,play[pair]) or np.any(h[:,3]==h[:,4]):
            raise ValueError("forks not exactly single")
        if f.shape[1]!=605 or not np.isfinite(f).all():raise ValueError("visible feature corruption")
        refs=games[np.stack((ctrl[pair],lane),1),1]
        score=np.where(refs==-2,.5,refs==seat[pair,None]).astype('f')
        tail=self.tail.cpu().numpy()[lane]
        if not np.array_equal(f[:,:222],tail[:,0,:222]):raise ValueError("stage drift")
        path=root/"events.npz"
        np.savez_compressed(path,h=h,features=f,successor=tail[:,1:],payoff=score)
        return dict(proposals=len(h),file=sha(path),next_turn=int(tail[:,1,-1].sum()),two_turns=int(tail[:,2,-1].sum()))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--qualifier",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    c=p.parse_args()
    if c.mode!="collect":raise ValueError("offline admission margin not met: training experiment only")
    c.public_futures=True;c.expected=REV;c.explore=True
    c.scope="Single public proposal vs original E260; no helper after action. Data collection only."
    c.variant="public-future-duel-80"
    c.manifest=dict(scene=sha(__file__),effect_model=sha(Path(__file__).with_name("public_futures.py")))
    run(c,Deploy)
