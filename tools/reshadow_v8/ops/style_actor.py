"""Prospective whole-episode release of learned styles on fresh training deals.

Each candidate commits to one unsupervised code before its first observation.
No visible cards are prerequisites. Use only model scores at each real step.
The actors can neither see siblings nor consult an engine turn solver.
"""
from pathlib import Path
import numpy as np
import torch
from wave import save,sha
from temporal_options import load_continuation,advance_history
from strategy_vocabulary import Vocabulary
from frontier import collect,parser


class StyleActor:
    extended=True
    shared_search=True
    def __init__(self,c):
        self.args=c
        self.model,self.meta=load_continuation(c.options,"cuda")
        v=torch.load(c.styles,map_location="cuda",weights_only=True)
        if (v["parent"]!=sha(c.options) or v["reference"]!=sha(c.init) or v["codes"]!=c.branches-2):
            raise ValueError("vocabulary mismatch")
        self.decoder=Vocabulary(v["width"],v["codes"]).cuda()
        self.decoder.load_state_dict(v["state"]);self.decoder.eval()
        self.margin=torch.tensor(self.meta["calibration"]["threshold"],device="cuda")

    def guide(self,d):
        c=self.args;n=c.roots*c.branches
        rng=np.random.default_rng(c.seed+171)
        i=np.arange(c.roots)
        d["seat"]=((rng.permutation(272)[i%272]+i//272)%2).tolist()
        self.focal=torch.tensor(d["seat"],device="cuda")
        self.hist=torch.zeros(n,192,device="cuda")
        self.edits=torch.zeros(c.branches,dtype=torch.long,device="cuda")
        self.forwards=torch.zeros_like(self.edits)
        return np.stack((np.repeat(d["seat"],c.branches),np.zeros(n),np.zeros(n),np.full(n,255)),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        n=self.args.branches
        gid=q[:,0].long();arm=gid%n
        focal=(q[:,1]==self.focal[gid//n])&(q[:,3]>1)
        idx=torch.nonzero(focal,as_tuple=True)[0]
        choice=base.clone()
        if not len(idx):return choice
        a=torch.cat((legal[idx],effects[idx]),2).half().float()
        e=torch.cat((x[idx],entities[idx]),2).half().float()
        h=self.hist[gid[idx]]
        gs=g[idx].half().float()
        args=(gs,e,a,ep[idx],pad[idx],base[idx],h)
        # Codes are arbitrary cluster IDs, not card or construction labels.
        z=(arm[idx]-2).clamp_min(0)
        feat=self.model.predict(*args,embedding=True)
        result=self.decoder(feat,gs,z,base[idx],pad[idx])
        candidate=result.argmax(1)
        control=arm[idx]==1
        if control.any():
            subset=tuple(v[control] for v in args)
            raw=self.model(*subset)-self.margin[None,:,None]
            comparison=raw.amax(1).scatter(1,subset[-2][:,None],0.).masked_fill(subset[4],-1e4)
            candidate[control]=comparison.argmax(1)
        candidate=torch.where(arm[idx]==0,base[idx],candidate)
        choice[idx]=candidate
        j=torch.arange(len(idx),device=q.device)
        self.hist[gid[idx]]=advance_history(h,gs,a[j,candidate],a[j,base[idx]])
        self.edits.scatter_add_(0,arm[idx],(candidate!=base[idx]).long())
        self.forwards.scatter_add_(0,arm[idx],torch.ones_like(candidate))
        return choice


if __name__=="__main__":
    p=parser()
    p.add_argument("--options",type=Path,required=True);p.add_argument("--styles",type=Path,required=True)
    c=p.parse_args()
    if c.roots%544 or c.branches!=8:raise ValueError("balanced grid")
    mdl=StyleActor(c);collect(c,mdl)
    save(c.out/"styles.json",dict(model=sha(c.options),styles=sha(c.styles),edits=mdl.edits.tolist(),
        decisions=mdl.forwards.tolist(),seed=c.seed,split="train",solver=0,
        arms=["reference","ledger"]+["unsupervised-%d"%j for j in range(6)]))

