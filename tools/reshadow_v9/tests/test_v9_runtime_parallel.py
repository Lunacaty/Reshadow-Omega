"""Compare only the NEW parallelized virtual transition with the saved smoke.
No original candidate training or prior held competition is replayed.
"""
from pathlib import Path
import sys,torch
from .test_v9_runtime_look import ProbeWdl
from ..bridge_fit import read
from ..runtime_trial import certify
from ..wave_client import run_v9_wave

def main(dll,folder,prior):
    dest=Path(folder);old=Path(prior);dest.mkdir();torch.set_num_threads(1)
    n=6
    a=read(old/"protocol.json")
    base=read(old/"wave_accounting.json")
    net=ProbeWdl()
    if not a["runtime_look"] or a.get("runtime_look_parallel") or a["count"]!=n or base["complete_prefix"]!=n:
        raise ValueError("not the original small contract")
    v,_=run_v9_wave(["dotnet",dll],dest/"wave",net,"cpu",mode="natural",split="val",
        seed=374012872,count=n,lanes=12,workers=4,solver_budget=42,max_turn_span=0,k_schedule="1",
        opponent_model=net,record_natural_steps=False,runtime_look=True,runtime_probe=True,runtime_parallel=True)
    stat,_=certify(v,dest/"wave",n)
    w=read(dest/"wave/isolated_arms.json")
    if not read(dest/"wave/protocol.json")["runtime_look_parallel"]:
        raise ValueError("not actually parallel")
    if w["rows"]!=read(old/"isolated_arms.json")["rows"]:
        raise ValueError("physical outcomes changed")
    def shape(x):
        table={}
        for z in x["runtime_search"]:
            decisions=[{k:v for k,v in d.items()if k!="batch_ms"}for d in z["decisions"]]
            table[z["parent"],z["role"]]={**z,"decisions":decisions}
        return table
    if shape(v.cost)!=shape(base):
        raise ValueError("virtual order, values, effects or choices changed")
    print("parallel live transitions preserve exact serial receipts",
          stat["search_calls"],stat["search_virtual_steps"],stat["search_leaves"],
          "batch only",stat["batch_look_ms_p50_p95"],flush=True)
if __name__=="__main__":main(*sys.argv[1:])
