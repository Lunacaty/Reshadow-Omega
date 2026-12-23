"""Reject missing proof controls and pre-observation leakage."""
import sys
from pathlib import Path
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..prep_cross import Journal,join

def main(dll,folder):
    q=dict(start=5,changes=1,priority=False,price=5,pp=2,voluntary=False)
    cost=dict(complete_prefix=1,maturity_rows=[q],extension_rows=[q],fork_fallbacks=0,
              deferred_tactics=0,finish_queries=[0]*10,finish_changes=[0]*10)
    rows=[[0,5,0,5,0,1,1],[0,5,0,7,1,0,3],[0,4,0,6,1,2,3],[0,8,0,7,0,1,3]]
    arm=[[0,r,int(r in (8,2))]for r in (5,7,4,6,8,2)]
    cost["finish_changes"][2]=1;cost["finish_changes"][8]=2
    x,g=join(cost,rows,arm)
    assert g["material"]["interaction_both_up"]==1 and g["material"]["raw_net"]==0
    assert x["plans"][0]["first"]==x["plans"][0]["second"]==[0,0,0,1]
    reject(lambda:join(cost,rows,arm[:-1]))
    reject(lambda:join(cost,rows[:-1],arm))
    reject(lambda:join(cost,[rows[0],[0,5,0,5,1,0,3],*rows[2:]],arm))
    reject(lambda:join({**cost,"extension_rows":[None]},rows,arm))
    lead={**cost,"lead_attempts":[1],"lead_plans":[1],"lead_miss":[0]*10}
    a=rows[:1]+[[0,5,0,5,1,0,1],[0,4,0,5,2,1,1]]+rows[1:]
    b={**q,"changes":2}
    p={**lead,"maturity_rows":[b],"extension_rows":[b]}
    x,z=join(p,a,arm)
    assert x["plans"][0]["prefix"]==[0,1] and x["plans"][0]["alternative_prefix"]==[0,2]
    reject(lambda:join(p,a[1:],arm))
    reject(lambda:join({**p,"lead_plans":[0]},a,arm))
    path=Path(folder);path.mkdir()
    torch.set_num_threads(1);m=Probe()
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=path/"wave",student_model=m,device="cpu",opponent_model=m,
            mode="natural",split="train",seed=246110831,count=48,lanes=14,workers=3,solver_budget=160,
            max_turn_span=0,record_natural_steps=False,maturity=True,preparation_cross=True,plan_cross=True,
            k_schedule="1",version_tag=1,max_action_budget=12288,amp_bf16=False)
    reject(lambda:run_v9_wave(**opts))
    with Journal(path)as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val","exchange_sink":sink}))
        r,_=run_v9_wave(**opts,exchange_sink=sink)
    x,t=sink.seal(r)
    assert sum(r.cost["lead_attempts"])>0 and not r.cost["fork_fallbacks"]
    print("program contract",len(sink.rows),len(x["plans"]),sum(r.cost["lead_attempts"]),sum(r.cost["finish_changes"]))
if __name__=="__main__":main(*sys.argv[1:])
