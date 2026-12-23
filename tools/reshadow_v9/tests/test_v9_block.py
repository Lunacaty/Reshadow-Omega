"""The new block and late solver arm only. Never fits a network."""
import sys
from pathlib import Path
import numpy as np
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import _delay_nominate,run_v9_wave
from ..block_trial import report


def run(dll,path):
    m=np.zeros((2,16),dtype="<i4");m[:,8]=3;m[:,10]=1;m[:,11]=-4;m[:,3]=[5,8]
    picks=np.array([1,0],dtype="<i4");a=np.array([[2,7,4],[7,4,2]],dtype=np.float32)
    _,q=_delay_nominate(m,picks,a,True);assert q.tolist()==[2,-1]
    for bad in (6,7,9):
        x=m.copy();x[0,3]=bad;reject(lambda:_delay_nominate(x,picks,a,True))
    def arm(held,hits):
        return dict(held=held,due=5,calls=2,attempts=hits,reached=True,present=held>0,offered=hits,changed=hits)
    box=dict(raw=True,order=dict(chosen=2,changed=1,tried=5,bound_product=True,
        at=3,first_hold=3,hold_changes=12,hold_menus=14),both=arm(12,1),cash=arm(0,0),hold=arm(12,0))
    c=dict(option_rows=[box],complete_prefix=1,fork_fallbacks=0,cross_turn_attempts=0,
        scheduled_transitions=0,uniform_transitions=0,deferred_tactics=0)
    rows=[dict(parent_id=0,arm_role=i,score=float(i==5))for i in (5,6,7,8,9)]
    assert report(c,rows,1)["differences"]["interaction"]==1
    reject(lambda:report(c,rows[:4],1));reject(lambda:report(c,rows+[rows[0]],1))
    rows[-1]["score"]=None;assert report(c,rows,1)["counts"]["unknown"]==1
    torch.set_num_threads(1);net=Probe()
    r,_=run_v9_wave(["dotnet",dll],Path(path),net,"cpu",opponent_model=net,mode="natural",
        split="train",seed=229298133,count=146,lanes=30,workers=3,solver_budget=96,
        max_turn_span=0,resource_block=True,k_schedule="1",version_tag=1,
        max_action_budget=12288,record_natural_steps=False,amp_bf16=False)
    stat=report(r.cost,r.finished,146);print("block contract",stat)
    assert not r.samples and not stat["counts"].get("pre_release_mismatch",0) and stat["counts"]["checks"]>0
if __name__=="__main__":run(*sys.argv[1:])
