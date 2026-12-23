"""Evidence binding test; fixture and new protocol endpoints, no policy learning."""
import sys
from pathlib import Path
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..timing_bank import join,Journal


def main(dll,folder):
    q=dict(start=5,changes=1,arrived=6,priority=True,offered=True,price=5,pp=2,voluntary=False)
    cost=dict(complete_prefix=1,maturity_rows=[q],extension_rows=[q],fork_fallbacks=0,proposal_transitions=0,
              deferred_tactics=0,scheduled_transitions=0,uniform_transitions=0)
    rows=[[0,5,0,5,0,1,1],[0,4,0,6,2,3,2],[0,5,0,6,4,2,2]]
    arm=[[0,r,int(r in (5,4,9))]for r in (5,7,8,4,6,9)]
    x,g=join(cost,rows,arm)
    assert g["material"]["joint_agree_up"]==1 and g["material"]["release_once"]==1
    assert x["plans"][0]["left"]==[0,2] and x["plans"][0]["right"]==[0,1]
    reject(lambda:join(cost,rows,arm[:-1]))
    reject(lambda:join(cost,rows[:-1],arm))
    reject(lambda:join({**cost,"extension_rows":[None]},rows,arm))
    path=Path(folder);path.mkdir()
    torch.set_num_threads(1);m=Probe()
    with Journal(path)as sink:
        r,_=run_v9_wave(["dotnet",dll],path/"wave",m,"cpu",opponent_model=m,
            mode="natural",split="train",seed=240019721,count=56,lanes=14,workers=2,solver_budget=0,
            max_turn_span=0,record_natural_steps=False,maturity=True,exchange_sink=sink,
            k_schedule="1",version_tag=1,max_action_budget=12288,amp_bf16=False)
    x,t=sink.seal(r)
    print("timing contract",len(sink.rows),{k:v["match"]for k,v in t.items()})
if __name__=="__main__":main(*sys.argv[1:])
