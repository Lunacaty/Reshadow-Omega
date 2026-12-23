"""New typed shortlist protocol smoke, no old game or training checkpoint."""
from pathlib import Path
import sys,torch
from .test_v9_runtime_look import ProbeWdl
from ..runtime_goal_trial import evidence
from ..search_feedback_eval import report
from ..wave_client import run_v9_wave

def main(dll,folder):
    p=Path(folder);p.mkdir();n=8;torch.set_num_threads(1);m=ProbeWdl()
    r,_=run_v9_wave(["dotnet",dll],p/"wave",m,"cpu",mode="natural",split="val",
        seed=422119909,count=n,lanes=12,workers=4,solver_budget=40,max_turn_span=0,k_schedule="1",
        opponent_model=m,record_natural_steps=False,runtime_look=True,runtime_parallel=True,runtime_compare=True,
        runtime_probe=True,runtime_goal_candidate=True)
    s,_=report(r,p/"wave",n)
    a=evidence(r,p/"wave",n)
    assert a["actual_nominations"]>0,"interface passes, but no typed candidate was actually exercised"
    print("typed slot, matched control and private timeline",s["resolved"],a,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
