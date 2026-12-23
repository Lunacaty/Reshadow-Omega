"""Test only the new first-move four-cell contract and a small fresh engine path."""
from pathlib import Path
import sys,json,torch
from ..slate import Slate,certify
from ..wave_client import run_v9_wave
from .test_v9_ladder import Probe,reject

def main(dll,folder):
    d=Path(folder);d.mkdir();torch.set_num_threads(1);n=10
    with Slate(d)as bank:
        bank.probe_only=bank.quote=bank.horizon=bank.isolate=True
        net=Probe()
        r,_=run_v9_wave(["dotnet",dll],d/"wave",net,"cpu",
                        opponent_model=net,mode="natural",split="train",seed=365193916,
                        count=n,lanes=21,workers=4,solver_budget=38,max_turn_span=0,
                        k_schedule="1",record_natural_steps=False,playbook_sink=bank)
    data=json.loads((d/"wave/isolated_arms.json").read_bytes())["rows"]
    rows,stats,_=certify(d,bank,r,data)
    assert stats["resolved"]+stats["unresolved"]+stats["quarantined"]==n
    assert "versus_adaptive_net" in stats and "versus_short_net" in stats
    a=next(x for x in r.cost["axis_rows"]if x["role"]==6)
    a["quote"]["isolate"]=False
    reject(lambda:certify(d,bank,r,data))
    a["quote"]["isolate"]=True
    a["quote"]["isolated"]+=1
    reject(lambda:certify(d,bank,r,data))
    a["quote"]["isolated"]-=1
    assert stats["resolved"]>=n-1
    print("isolation contract",len(rows),stats,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
