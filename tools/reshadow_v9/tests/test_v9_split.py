"""New factorial-only contracts: algebra, missing outcomes and live route aliasing."""
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import numpy as np
import torch
from .. import wave_client
from ..paired_evidence import weights_sha256
from ..split_trial import aggregate, report


class Probe(torch.nn.Module):
    cfg=NS(rule_format="tree-v1")
    spec=wave_client.V9FeatureSpec()
    def __init__(self,direction):
        super().__init__()
        self.register_buffer("direction",torch.tensor([direction],dtype=torch.float32))
        self.actual_rows=0
    def invalidate_rule_cache(self):pass
    def forward(self,graph,batch,use_rule_cache=True):
        self.actual_rows+=len(batch.legal)
        return {"logits":self.direction*torch.arange(batch.legal.shape[1])[None,:].expand(len(batch.legal),-1)}


def run(dll,root):
    def row(a,b,c,d,split=1):return {"cell":(1,2,1),"split":split,"outcomes":(a,b,c,d)}
    ans=aggregate([row(1,0,1,0),row(1,0,0,1),row(1,0,0,0),row(0,1,1,1),
                   row(None,None,None,None,0),row(None,1,0,0)])
    assert ans["net"]==2 and ans["first_share"]==1 and ans["suffix_share"]==1
    assert ans["nonadditive"]==2 and ans["pair_bounds"]==[1.,2.] and ans["usable_effects"]==5
    torch.set_num_threads(1)
    root.mkdir(exist_ok=False)
    notes=[]
    for variant,count in enumerate([3,5]):
        folder=root/str(variant)
        x=Probe(-1)
        y=Probe(1) if variant else x
        result,_=wave_client.run_v9_wave(["dotnet",str(dll)],folder,x,"cpu",
                mode="natural",split="val",count=count,seed=219010911+variant*179,lanes=4,workers=1,
                solver_budget=0,max_turn_span=0,opponent_model=y,first_suffix=True,record_natural_steps=False)
        assert not result.samples
        obs=report(folder,count,weights_sha256(x),weights_sha256(y),result.cost)
        assert obs["changed"]==count*variant and obs["actual_arms"]==count*(1+3*variant)
        assert obs["total_net_rows"]==x.actual_rows+(y.actual_rows if variant else 0)
        if variant:assert obs["reference_rows"]==count
        assert np.isclose(obs["first_share"]+obs["suffix_share"],obs["net"])
        notes.append({k:obs[k] for k in ("changed","actual_arms","total_net_rows","reference_rows")})
    print("factorial_contract",notes)
if __name__=="__main__":run(Path(sys.argv[1]),Path(sys.argv[2]))
