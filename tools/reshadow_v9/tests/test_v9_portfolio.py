"""Only the added paired public portfolio arms; no old benchmark."""
from pathlib import Path
import sys,torch,json
from ..wave_client import run_v9_wave
from .test_v9_ladder import Probe,reject
from ..portfolio_trial import Portfolio,analyze
def main(dll,folder):
    d=Path(folder);d.mkdir();rec=Portfolio(True)
    net=Probe();torch.set_num_threads(1)
    kw=dict(decksearch_cmd=["dotnet",dll],student_model=net,device="cpu",opponent_model=net,mode="natural",
            seed=274598017,count=6,lanes=14,workers=3,solver_budget=36,max_turn_span=0,
            k_schedule="1",record_natural_steps=False,playbook_sink=rec)
    reject(lambda:run_v9_wave(**kw,out_dir=d/"rejected",split="val"))
    r,_=run_v9_wave(**kw,out_dir=d/"wave",split="train")
    data,edits=analyze(d,rec,r,probe=True)
    print("cohort",data["cells"],data["active"],data["overrides"],flush=True)
    assert data["active"][9]["proposed"]>0
    r.cost["axis_rows"].pop()
    reject(lambda:analyze(d,rec,r,probe=True))
    print("portfolio contract",data["cells"],len(edits),flush=True)
if __name__=="__main__":main(*sys.argv[1:])
