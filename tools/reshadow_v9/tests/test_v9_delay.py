"""Only the new conditional holding and matching contract, no human traces."""
import sys
from pathlib import Path
import numpy as np
import torch
from .test_v9_ladder import Probe, reject
from ..wave_client import _delay_nominate,run_v9_wave
from ..delay_trial import summarize


def run(dll,path):
    m=np.zeros((4,16),dtype="<i4")
    m[:,8]=3;m[:,9]=1;m[:,10]=1;m[:,11]=-4
    m[-1,10]=-1;m[-1,11]=-1
    picks=np.array([1,0,1,0],dtype="<i4")
    scores=np.array([[1,8,3,10],[4,2,0,0],[1,2,1,9],[1,0,0,0]],dtype=np.float32)
    data,alt=_delay_nominate(m,picks,scores)
    assert alt.tolist()==[2,-1,0,-1]
    assert data[:,10].tolist()==alt.tolist() and np.all(data[:,11]==-1)
    assert m[0,10]==1 and picks[0]==1 and scores[0,1]==8
    for index,v in ((8,1),(8,8),(9,0),(3,2),(4,1),(10,3)):
        z=m.copy();z[0,index]=v;reject(lambda:_delay_nominate(z,picks,scores))
    v=dict(chosen=2,issued=2,applied=2,changed=1,at=3,kind=2,hold_changes=2,
           hold_menus=2,bound_product=True,first_hold=3,mature=1,blocked_multiple=0,
           tried=9,productive=4)
    k=dict(complete_prefix=1,order_rows=[v],ladder_rows=[dict(at=[2,5,6],turns=[3,3,4])],
           fork_fallbacks=0,scheduled_transitions=0,uniform_transitions=0,cross_turn_attempts=0,deferred_tactics=0)
    rows=[dict(parent_id=0,arm_role=i,score=s) for i,s in [(0,1),(2,1),(3,0),(4,0.5)]]
    assert summarize(k,1,rows)["net"]==1
    reject(lambda:summarize(k,1,rows[:-1]))
    rows[2]["score"]=float("nan")
    assert summarize(k,1,rows)["unknown"]==1
    k["ladder_rows"][0]["turns"][-1]=5
    reject(lambda:summarize(k,1,rows))
    torch.set_num_threads(1)
    q=Probe()
    r,_=run_v9_wave(["dotnet",dll],Path(path),q,"cpu",opponent_model=q,mode="handoff",
        split="train",seed=227846503,count=34,lanes=16,workers=2,solver_budget=0,
        max_turn_span=0,order_probe=True,delay_order=True,k_schedule="1",version_tag=1,
        ladder_window=64,ladder_cuts=8,max_action_budget=12288,record_natural_steps=False,amp_bf16=False)
    stat=summarize(r.cost,34,r.finished)
    print("hold contract",stat)
    assert stat["tests"]>0 and stat["tried_roots"]>0

if __name__=="__main__":run(*sys.argv[1:])
