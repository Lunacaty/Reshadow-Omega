"""R120. Take the first R116 episode as a whole or decline until terminal.
Reuse the same hand-off, horizon, proposals and baseline. There is no way to
abstain now and inspect an unmeasured alternative later in the same match.
"""
from pathlib import Path
from copy import copy
import argparse
import torch
import numpy as np
from neural_duel import run,read,sha
from adaptive_opportunity import Flexible
from episode_contract import REV,Judge,ensemble,key

class Signed(Flexible):
    def __init__(self,c,bank,owner,active,rivals):
        base=copy(c);base.candidate=c.proof
        super().__init__(base,bank,owner,active,rivals)
        p=torch.load(c.candidate,map_location="cpu",weights_only=True)
        m=p["metadata"];o=m["origin"]
        if (m["version"]!=REV or m["driver"]!=c.manifest["credit"]
            or o["policy"]!=sha(c.proof)or o["episode"]!=c.manifest["episode"]
            or o["actor"]!=sha(c.direct)or o["finish"]!=sha(c.finish)
            or o["bank"]!=bank.rules_hash or o["source_seed"]==c.seed
            or o["teacher"]!=[sha(c.clock),sha(c.teacher)]or o["rivals"]!=[sha(v)for v in c.rivals]):
            raise ValueError("episode policy mismatch")
        self.signers=[];self.keep=True;self.log=c.mode=="collect";self.rows=[]
        self.declined=0;self.executed=0;self.triggered=0
        for state in p["states"]:
            judge=Judge(m["features"]);judge.load_state_dict(state);self.signers.append(judge.cuda().eval())
        self.center=p["center"].cuda();self.scale=p["scale"].cuda();self.accept=m["cut"]
        if self.log:self.training_data=self.report
    def advance_pair(self,pack,uid,t,locked):
        n=len(self.rows)
        base,out,hist,role,conf=super().advance_pair(pack,uid,t,locked)
        changed=torch.where(out!=base)[0]
        if not len(changed):return base,out,hist,role,conf
        if len(self.rows)!=n+1:raise ValueError("missing proposal features")
        raw,x,projection=self.rows.pop()
        # Equivalent input precision to the sealed teacher exposure, including
        # its half-precision latent representation; no terminal information.
        if not np.array_equal(raw[:,0],uid[changed].cpu().numpy()):raise ValueError("episode index")
        first=torch.where(self.past[uid[changed],0]==0)[0]
        keep=torch.ones(len(changed),device="cuda",dtype=torch.bool)
        if len(first):
            f=changed[first];self.triggered+=len(f)
            query=key(torch.as_tensor(x,device="cuda").float()[first],
                torch.as_tensor(projection,device="cuda")[first],t[f],self.seen[uid[f]])
            sign=ensemble(self.signers,((query-self.center)/self.scale).clamp(-5,5))
            ok=sign>=self.accept;keep[first]=ok
            off=f[~ok];hist[off]=0;hist[off,0]=3
            out[off]=base[off];conf[off]=0
            self.declined+=len(off);self.executed+=int(ok.sum())
        if self.log:
            pick=keep.cpu().numpy()
            if pick.any():self.rows.append((raw[pick],x[pick],projection[pick]))
        return base,out,hist,role,conf
    def report(self,root,games,ctrl,play,seat):
        summary=super().report(root,games,ctrl,play,seat)
        if (summary.get("episodes",0)!=self.executed or self.executed+self.declined!=self.triggered
            or self.triggered>len(play)):raise ValueError("episode counters differ")
        return dict(**summary,offered=self.triggered,signed=self.executed,declined=self.declined)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","clock","teacher","proof"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True);p.add_argument("--qualifier",type=Path)
    c=p.parse_args();c.public_futures=True;c.variant="contract-rehearsal-120";c.expected=REV
    c.scope="Initial whole-episode contract, revisable second and third decisions on new public states. Zero search."
    src=Path(__file__).parent
    c.manifest=dict(executor=sha(__file__),training_driver=sha(src/"proof_market.py"),valuation=sha(src/"branch_exchange.py"),
       episode=sha(src/"adaptive_opportunity.py"),credit=sha(src/"episode_contract.py"),proof=sha(c.proof),
       teacher_code=sha(src/"common_outcomes.py"),clock_code=sha(src/"deliberation_clock.py"),auxiliaries=[sha(c.clock),sha(c.teacher)])
    if c.mode=="direct":
        old=read(c.qualifier/"protocol.json")
        if old["version"]!=c.variant or any(old[k]!=v for k,v in c.manifest.items()):raise ValueError("different validation policy")
    run(c,Signed)
