"""New depth contrast, no repeated prior opening or benchmark."""
from pathlib import Path
import sys,json,torch
from ..slate import Slate,certify
from ..wave_client import run_v9_wave
from .test_v9_ladder import Probe,reject

def main(dll,folder):
    d=Path(folder);d.mkdir();torch.set_num_threads(1);n=6
    with Slate(d)as bank:
        bank.probe_only=True;bank.quote=True;bank.horizon=True
        net=Probe()
        r,_=run_v9_wave(["dotnet",dll],d/"wave",net,"cpu",
                        opponent_model=net,mode="natural",split="train",seed=356583703,
                        count=n,lanes=15,workers=3,solver_budget=32,max_turn_span=0,
                        k_schedule="1",record_natural_steps=False,playbook_sink=bank)
    data=json.loads((d/"wave/isolated_arms.json").read_bytes())["rows"]
    rows,stats,motives=certify(d,bank,r,data)
    assert stats["resolved"]+stats["unresolved"]+stats["quarantined"]==n
    assert stats["resolved"]>=n-1 and "versus_short_net"in stats and "initial_net"not in stats
    a=next(x for x in r.cost["axis_rows"]if x["role"]==6)
    a["quote"]["adaptive"]=False
    reject(lambda:certify(d,bank,r,data))
    print("horizon contract",len(rows),stats,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
