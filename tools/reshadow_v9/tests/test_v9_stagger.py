"""First paired-episode configuration that enters after a shared player prefix."""
from pathlib import Path
from collections import Counter
import sys,json,torch
from .test_v9_ladder import Probe,reject
from ..episode_bank import Episodes,close
from ..wave_client import run_v9_wave
def main(dll,folder):
    f=Path(folder);f.mkdir();net=Probe();torch.set_num_threads(1)
    with Episodes(f)as sink:
        sink.probe_only=True;sink.stagger=True
        r,_=run_v9_wave(["dotnet",dll],f/"wave",net,"cpu",opponent_model=net,mode="natural",split="train",
            seed=275510116,count=6,lanes=12,workers=3,solver_budget=36,k_schedule="1",max_turn_span=0,
            playbook_sink=sink,record_natural_steps=False)
    closed=json.loads((f/"wave/isolated_arms.json").read_bytes())["rows"]
    pairs,stats=close(f,sink,r,closed)
    starts={x["parent"]:x["onset"]for x in r.cost["axis_rows"]}
    times=Counter()
    for g in pairs:
        if g["first"]<0:continue
        t=sink.index[g["guided"][g["first"]]][2]
        assert t>=starts[g["parent"]]>=1
        times[t]+=1
    assert times and stats["identity_failure"]==0
    r.cost["axis_rows"][0]["onset"]=0
    reject(lambda:close(f,sink,r,closed))
    print("stagger contract",len(pairs),times,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
