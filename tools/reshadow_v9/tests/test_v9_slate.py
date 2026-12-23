from pathlib import Path
import sys,json,torch
from ..slate import Slate,certify
from ..wave_client import run_v9_wave
from .test_v9_ladder import Probe,reject
def main(dll,folder):
    d=Path(folder);d.mkdir();torch.set_num_threads(1);n=5
    net=Probe()
    with Slate(d)as bank:
        bank.probe_only=True
        kw=dict(decksearch_cmd=["dotnet",dll],student_model=net,device="cpu",opponent_model=net,mode="natural",
            seed=298738729,count=n,lanes=12,workers=3,solver_budget=32,max_turn_span=0,
            k_schedule="1",record_natural_steps=False,playbook_sink=bank)
        reject(lambda:run_v9_wave(**kw,out_dir=d/"invalid",split="val"))
        r,_=run_v9_wave(**kw,out_dir=d/"wave",split="train")
    data=json.loads((d/"wave/isolated_arms.json").read_text())["rows"]
    groups,stats,tags=certify(d,bank,r,data)
    print(stats,tags,flush=True)
    if not stats["edited"]or stats["quarantined"]or not stats["repeated"]:raise AssertionError("insufficient exercise")
    reject(lambda:certify(d,bank,r,data[1:]))
    r.cost["axis_rows"][0]["solver"]=False
    reject(lambda:certify(d,bank,r,data))
    print("slate contract",n,len(bank.index),flush=True)
if __name__=="__main__":main(*sys.argv[1:])
