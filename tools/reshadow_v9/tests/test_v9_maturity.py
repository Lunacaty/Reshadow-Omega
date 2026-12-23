"""Exercise the new IPC and the free-vs-use arms. No learning or evaluation data."""
import sys
from pathlib import Path
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..maturity_trial import report


def run(dll,path):
    m=dict(changes=2,arrived=6,price=5,pp=3,start=5,present=True,offered=True,priority=True,usual=False)
    cost=dict(maturity_rows=[m],complete_prefix=1,fork_fallbacks=0,cross_turn_attempts=0,
              scheduled_transitions=0,uniform_transitions=0,deferred_tactics=0,proposal_transitions=0)
    a=[dict(parent_id=0,arm_role=r,score=v)for r,v in ((5,1),(7,0),(8,0))]
    t=report(cost,a,1)
    assert t["differences"]["defer"]==0 and t["differences"]["release"]==1
    reject(lambda:report(cost,a[:-1],1))
    reject(lambda:report({**cost,"maturity_rows":[{**m,"arrived":7}]},a,1))
    assert report(cost,[{**a[0],"score":None},*a[1:]],1)["counts"]["unknown"]==1
    torch.set_num_threads(1);net=Probe()
    r,_=run_v9_wave(["dotnet",dll],Path(path),net,"cpu",opponent_model=net,mode="natural",
        split="train",seed=236020457,count=56,lanes=14,workers=2,solver_budget=0,max_turn_span=0,
        maturity=True,k_schedule="1",version_tag=1,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False)
    assert not r.samples
    print("maturity contract",report(r.cost,r.finished,56))


if __name__=="__main__":run(*sys.argv[1:])
