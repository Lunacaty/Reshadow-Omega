import sys
import torch
from pathlib import Path
from .test_v9_ladder import Probe,reject
from ..finish_trial import collect,report,read
from ..wave_client import run_v9_wave

def main(dll,root):
    torch.set_num_threads(1);p=Probe()
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=root,student_model=p,opponent_model=p,
              device="cpu",terminal_only=True,solver_budget=100,max_turn_span=0,k_schedule="1",
              ladder_window=64,ladder_cuts=12,record_natural_steps=False)
    reject(lambda:run_v9_wave(**{**opts,"split":"val"}))
    reject(lambda:run_v9_wave(**{**opts,"max_turn_span":1}))
    reject(lambda:run_v9_wave(**{**opts,"budget_search":True}))
    reject(lambda:run_v9_wave(**{**opts,"record_natural_steps":True}))
    root=Path(root);root.mkdir()
    pl=dict(starts=28,seed=242003741,budget=128,generation=1,workers=3,lanes=14)
    r=collect(dll,root,p,p,"cpu",pl)
    z=report(r,root)
    assert z["searched"] and r.cost["complete_prefix"]==28 and read(root/"wave/protocol.json")["terminal_only"]
    print("terminal contract",z,len(r.samples))
if __name__=="__main__":main(*sys.argv[1:])
