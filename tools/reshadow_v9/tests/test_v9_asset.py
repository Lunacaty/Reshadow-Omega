"""Tripwires only for the new public-asset handshake."""
import sys
from pathlib import Path
import numpy as np
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..asset_choice import AssetChoices
from ..asset_trial import report


def run(dll,path):
    book=AssetChoices()
    hands=np.zeros((3,48),np.float32);hands[:,0]=1;hands[:,7]=1
    hands[:,15]=np.array([2,3,4])/32;hands[:,13]=.4
    menu=np.eye(9)[[2,0,7]]
    sub=np.array([1,0,-1]);tar=np.array([-1,-1,-1]);ptr=np.array([0,1,1,1]);m=np.array([0])
    def f(p,t,r,action,score):
        return book.candidate(p,t,r,menu,sub,tar,ptr,m,np.array(score,dtype=np.float32),action,2)
    assert f(0,3,hands,0,[4,1,3])==-1
    q=hands.copy();q[0,13]=.3
    # Alternate use outranks an unrelated reply; legal policy itself is unchanged.
    assert f(0,3,q,0,[4,1,3])==1
    assert book.events[0]["source"]=="cheaper" and book.events[0]["dual"]
    reject(lambda:f(0,3,q,0,[4,1,3]))
    assert f(1,3,hands,2,[2,1,3])==-1
    q[0,15]=9/32
    assert f(1,4,q,2,[2,1,3])==-1 # a normal turn draw is not an intervention
    q[0,15]=10/32
    assert f(1,4,q,2,[2,1,3])==0
    assert f(2,2,hands,1,[2,4,3])==-1
    assert f(2,2,hands[[2,1,0]],1,[2,4,3])==-1 # no reward for reordering physical slots
    x=hands.copy();x[1,7]=-1;x[1,13]=.1
    assert f(2,2,x,1,[2,4,3])==-1
    reject(lambda:book.close(dict(ladder_rows=[])))
    torch.set_num_threads(1);net=Probe()
    r,_=run_v9_wave(["dotnet",dll],Path(path),net,"cpu",opponent_model=net,mode="handoff",
        split="train",seed=233212227,count=42,lanes=14,workers=2,solver_budget=0,max_turn_span=0,
        asset_choice=True,k_schedule="1",version_tag=1,ladder_window=64,ladder_cuts=1,
        conditional_redraw=True,max_action_budget=12288,record_natural_steps=False,amp_bf16=False)
    q=report(r,42)
    assert q["groups"]["all"]["both"]>0 and not any(s.training_eligible for s in r.samples)
    print("asset contract",q["groups"]["all"])


if __name__=="__main__":run(*sys.argv[1:])
