"""Small live protocol check. No learning or strength claims."""
from pathlib import Path
import sys,torch,json
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..course_trial import join

def main(dll,folder):
    p=Path(folder);p.mkdir();net=Probe();torch.set_num_threads(1)
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=p/"wave",student_model=net,device="cpu",opponent_model=net,
        mode="natural",split="train",count=3,seed=265517120,lanes=12,workers=3,solver_budget=24,max_turn_span=0,
        record_natural_steps=False,cold_course=True,k_schedule="1",version_tag=0,max_action_budget=12288,amp_bf16=False)
    reject(lambda:run_v9_wave(**{**opts,"split":"val"}))
    reject(lambda:run_v9_wave(**{**opts,"max_turn_span":1}))
    reject(lambda:run_v9_wave(**{**opts,"record_natural_steps":True}))
    r,_=run_v9_wave(**opts)
    out=join(r.cost,r.finished,3)
    assert not r.samples and len(r.finished)==24 and out["arms"]["many"]["ranked"]>0
    assert out["arms"]["solver"]["proposals"]>0 and not out["first"].get("first_menu_drift")
    reject(lambda:join(r.cost,r.finished[:-1],3))
    reject(lambda:join(r.cost,r.finished+r.finished[:1],3))
    reject(lambda:join({**r.cost,"course_rows":r.cost["course_rows"][:-1]},r.finished,3))
    a=json.loads((p/"wave/isolated_arms.json").read_bytes())["rows"]
    assert all(len({x["opening_sha256"]for x in a if x["parent"]==i})==1 for i in range(3))
    print("course contract",out["first"],out["arms"]["many"],flush=True)
if __name__=="__main__":main(*sys.argv[1:])
