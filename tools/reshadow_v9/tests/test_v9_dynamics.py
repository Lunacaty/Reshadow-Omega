"""Measure admissions, masked terminal semantics and full legal menus."""
from pathlib import Path
import json,sys,torch
import numpy as np
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..menu_dynamics import validate,Book

def main(dll,folder):
    p=Path(folder);p.mkdir()
    z=np.zeros((3,2,30),np.float32)
    reject(lambda:validate(z,3))
    z[:,:,28]=1;validate(z,3)
    z[0,:,27]=2;reject(lambda:validate(z,3))
    z[0,:,28]=0;validate(z,3)
    z[0,:,16]=1;reject(lambda:validate(z,3))
    model=Probe();torch.set_num_threads(1)
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=p/"wave",student_model=model,device="cpu",opponent_model=model,
         mode="natural",split="train",count=5,seed=259619743,lanes=4,workers=2,solver_budget=0,max_turn_span=0,
         record_natural_steps=False,k_schedule="1",version_tag=1,max_action_budget=12288,amp_bf16=False)
    with Book(p)as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val","measure_choices":sink}))
        reject(lambda:run_v9_wave(**{**opts,"solver_budget":10,"measure_choices":sink}))
        r,_=run_v9_wave(**opts,measure_choices=sink)
    report=sink.seal(r)
    h=json.loads((p/"wave/protocol.json").read_bytes())
    print(report,flush=True)
    assert h["measure_choices"] and r.cost["complete_prefix"]==5 and report["stats"]["varied"]>0
    print("motion contract",len(sink.roots),flush=True)
if __name__=="__main__":main(*sys.argv[1:])
