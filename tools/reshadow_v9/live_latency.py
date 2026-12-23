"""Single active real game latency pilot for the current search controller.
Reports quote latency (not wall time for a whole turn or client transport).
No training tuples are stored, and no fixed old evaluation seed is replayed.
"""
from pathlib import Path
import argparse
import numpy as np
import torch
from .episode_course import origin
from .bridge_fit import write,sha
from .wave_client import run_v9_wave
from . import resource_guard

class NoTrainingRows:
    def observe(self,*args):pass

def run(out,dll):
    if (out.resolve()!=out or any(out.glob('solo*'))or not torch.cuda.is_available()):
        raise ValueError("invalid latency study")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    m=origin(out.parent,d).eval().requires_grad_(False)
    report=[];latency=[]
    for i,seed in enumerate((421071117,421092981,421105907,421120683,421142993,421161113)):
        f=out/f"solo{i+1}"
        r,_=run_v9_wave(["dotnet",str(dll)],f,m,d,mode="natural",split="train",seed=seed,
            count=1,lanes=6,workers=8,solver_budget=84,max_turn_span=0,k_schedule="1",
            opponent_model=m,runtime_look=True,runtime_parallel=True,runtime_book=NoTrainingRows(),
            runtime_probe=True,max_action_budget=12288,record_natural_steps=False)
        x=r.cost["runtime_search"]
        if r.samples or r.cost["emitted_roles"]!=[128]or len(x)!=1:raise ValueError("not a single real game")
        z=x[0];ms=[q["batch_ms"]for q in z["decisions"]]
        latency.extend(ms)
        report.append(dict(calls=z["calls"],virtual=z["virtual_steps"],unknown=z["unknown"],seconds=r.elapsed_sec,
                    p50p95=np.quantile(ms,[.5,.95]).tolist()if ms else None))
    if not latency:raise ValueError("no real search timing")
    r=dict(engine=sha(dll),games=report,n=len(latency),quote_ms_p50_p95=np.quantile(latency,[.5,.95]).tolist(),
           protocol="one actual game, 6 concurrent virtual slots; excludes connection, real solver and client response")
    write(out/"outcome.json",r);print(r,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    a=p.parse_args();run(a.out,a.dll)
