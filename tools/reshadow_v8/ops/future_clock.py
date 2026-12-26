"""R81. Scheduling expensive plan interventions with learned visible
successors. Both sides get the same conditional endgame policy. Until
a public future is predicted to differ, the new actor spends no menu
budget. After the first trigger the execution/withdrawal controller
can run in full. The trigger never directly determines a played action.
"""
from pathlib import Path
import json,argparse
import torch
import numpy as np
from wave import inputs,sha,save
from intent_match import Match,run
from public_futures import REV,encode_state,encode_act,FuturePolicy

class Timed(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        w=torch.load(c.clock,map_location="cpu",weights_only=True)
        if (w["version"]!=REV or w["bank"]!=bank.rules_hash or w["driver"]!=c.policy_data["forecast"]):
            raise ValueError("unmatched source")
        self.core=FuturePolicy(w["width"])
        self.core.load_state_dict(w["state"]);self.core=self.core.cuda().eval()
        self.threshold=w["threshold"]
        self.starts=np.full(len(owner),-1,np.int32)
        self.triggered=np.zeros(len(owner),bool);self.candidates=[]
    def prioritize(self,h,slab,e,a,k,uid,pad,base,alternative):
        n=16+52*e+172*a;rows=k.cpu().numpy()
        g,x,y,ep,_,_=inputs(h[rows],slab[k.cpu(),:n],e,a,base.device)
        extra=slab[k.cpu(),n:n+24*(e+a)].reshape(-1,e+a,24).to(base.device)
        scene=encode_state(g.half().float(),torch.cat((x,extra[:,:e]),2).half().float(),ep)
        act=encode_act(torch.cat((y,extra[:,e:]),2).half().float())
        vote,worth,_,_=self.core.select(scene,act,pad,base)
        now=worth>=self.threshold
        self.quote=torch.stack((now,worth,vote,alternative),1).cpu().numpy()
        ids=h[rows,0]
        first=(self.starts[ids]<0)&self.active[ids]&(h[rows,5]<0)&self.quote[:,0].astype(bool)
        self.starts[ids[first]]=h[rows[first],4]
        return torch.where(now,vote,alternative),self.starts[ids]>=0
    def considered(self,h,rows,request,response):
        valid=(request[rows,0]>=0)
        if not valid.any():return
        j=rows[valid];r=self.quote[valid];gid=h[j,0]
        if np.any(self.starts[gid]<0) or not self.active[gid].all():raise ValueError("untriggered plan")
        query=response[j,1]>0
        self.triggered[gid[query]]=True
        self.candidates.append(np.column_stack((gid,h[j,4],request[j],response[j],r)).astype("f"))
    def receipt(self,root):
        if not self.candidates:raise ValueError("no public opportunity")
        d=np.concatenate(self.candidates)
        if not np.isfinite(d).all():raise ValueError("nonfinite nomination")
        q=d[:,5]>0;s=d[:,6]>0;e=d[:,4]>=0
        np.savez_compressed(root/"clock.npz",began=self.starts,record=d)
        return dict(activated=int((self.starts>=0).sum()),before_five=int(((self.starts>=0)&(self.starts<=4)).sum()),
            consulted=int(self.triggered.sum()),asked=int(q.sum()),priority=int((q&s).sum()),alternate=int((q&s&(d[:,8]!=d[:,9])).sum()),
            selected=int((e&q&s&(d[:,8]==d[:,4])).sum()),total=len(d),file=sha(root/"clock.npz"))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","learner","transit"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--response",choices=("relay",),default="relay")
    p.add_argument("--time-policy",type=Path)
    p.add_argument("--adaptive-terminal",action="store_true")
    p.add_argument("--outcome-options",action="store_true")
    p.add_argument("--paired-menu",action="store_true")
    p.add_argument("--revisable-exchange",action="store_true")
    p.add_argument("--future-exchange",action="store_true")
    p.add_argument("--contested-window",action="store_true")
    p.add_argument("--marginal",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--clock",type=Path,required=True)
    c=p.parse_args()
    parent=json.loads((c.clock.parent/"summary.json").read_bytes())
    if (not c.revisable_exchange or not c.marginal or parent["sha"]!=sha(c.clock) or c.mode!="collect"):
        raise ValueError("scheduled training only")
    c.study_id="public-opportunity-81"
    c.study_scope="E389 both; learned onset, full revisable continuation after first opportunity, original veto."
    c.policy_data=dict(timing_driver=sha(__file__),clock=sha(c.clock),forecast=sha(Path(__file__).with_name("public_futures.py")))
    c.explore=True
    run(c,Timed)
