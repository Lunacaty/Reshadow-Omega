"""Isolate hypothetical observations, check exact contrast signs and forged records."""
from pathlib import Path
import gzip,json,sys
import numpy as np
import torch
from ..look_trial import aggregate,collect,summarize
from ..local_look import foil
from .test_v9_ladder import Probe

class Marks(Probe):
    def forward(self,graph,batch,use_rule_cache=True):
        raw=super().forward(graph,batch,use_rule_cache)
        # Every nonterminal leaf has a known actor perspective: 11/14.
        raw['wdl']=torch.tensor([[0.,0.,np.log(5.)]],dtype=torch.float32).expand(len(batch.legal),-1)
        return raw

def main(dll,out):
    # 5/7+0.5/7=11/14. Equal action scores are a tie, not a false positive.
    test=aggregate([[1,0,.7,.35,-.5],[0,1,.25,.6,.1],[1,1,.6,.6,.5]])
    assert test["neural"]["right"]==2 and test["greedy"]["wrong"]==2 and test["gain_over_greedy"]==2
    legal=np.eye(9,dtype=np.float32)[[0,0,2,5,7]]; x=np.arange(5,0,-1)
    choices=[foil(821523,p,x,legal,0) for p in range(60)]
    assert set(t for _,t in choices)=={"stop","rotation","pi","diverse"}
    assert all(i==1 for i,t in choices if t=="pi") and all(i==4 for i,t in choices if t=="stop")
    assert all(i==2 for i,t in choices if t=="diverse")
    torch.set_num_threads(1);out.mkdir(exist_ok=False)
    m=Marks()
    plan=dict(seed=221013129,starts=14,lanes=4,workers=1)
    res,_=collect(dll,out,m,m,"cpu",plan)
    report=summarize(res,plan["starts"],plan["seed"])
    assert report["nominated"]>3 and report["probe_forwards"]>0 and report["network_leaves"]>0
    assert report["actual_inference"]>0
    assert not any(s.arm_role>=16 for s in res.samples)
    with gzip.open(out/"wave/links.jsonl.gz","rt") as f:
        assert all(0<=json.loads(row)[2]<16 and json.loads(row)[3]>=0 for row in f)
    cost=res.cost
    for v,k in zip(cost["neural_values"],cost["neural_kinds"]):
        assert all((b!=2 or abs(a-11/14)<1e-6) and (b!=1 or a in (0.,.5,1.)) for a,b in zip(v,k))
    print(json.dumps({k:v for k,v in report.items() if k not in {"overall","slices","openings"}}))
    pid=next(iter(cost["foil_modes"]))
    cost["neural_kinds"][pid][0]=0
    try:summarize(res,plan["starts"],plan["seed"])
    except ValueError:pass
    else:raise AssertionError("missing marker silently accepted")

if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
