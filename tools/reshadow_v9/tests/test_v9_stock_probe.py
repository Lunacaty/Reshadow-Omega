"""New intervention only. No previous benchmark replay."""
import sys,torch,json
from pathlib import Path
from types import SimpleNamespace
from ..stock_probe import Probe,attach,origin,finish
from ..paired_evidence import weights_sha256
from ..wave_client import run_v9_wave
from .test_v9_ladder import reject
def decision(t,h,early=False):
    b=SimpleNamespace(global_vec=torch.zeros(1,34),legal=torch.zeros(1,2,36),legal_valid=torch.ones(1,2,dtype=torch.bool),
        entity=torch.zeros(1,9,30),subject=torch.tensor([[h,-1]]),target=torch.tensor([[-1,-1]]),material_idx=torch.zeros(0))
    b.global_vec[0,0]=t/12
    y=dict(anchor=torch.tensor([[2.,1.]]),roles=torch.zeros(1,9,9),option=torch.zeros(1,9,13),
        impact=torch.zeros(1,2,9,8),stock_mask=torch.ones(1,9,dtype=torch.bool))
    y["impact"][0,1,h,1]=3.
    y["roles"][0,h,1 if early else 2]=.8
    y["option"][0,h,0]=.2
    return b,y
def main(dll,folder):
    s=Probe()
    for t,h,exit_,expected in [(1,1,False,1),(2,0,False,1),(4,2,True,0),(5,0,False,0)]:
        b,y=decision(t,h,exit_)
        s.act([1],b,y);assert int(y["logits"].argmax())==expected
    assert len(s.events[1]["actions"])==2 and s.events[1]["end"]=="release"
    d=Path(folder);d.mkdir();jobs=d.parents[2]/"jobs"
    torch.set_num_threads(1)
    parent=origin(jobs,"cpu").eval();worker=attach(parent,jobs/"v9_campaign_76_bind/model/v9.pt","cpu")
    kw=dict(decksearch_cmd=["dotnet",dll],student_model=worker,device="cpu",opponent_model=parent,
        mode="natural",seed=284050303,count=4,lanes=7,workers=2,solver_budget=0,max_turn_span=0,
        k_schedule="1",record_natural_steps=False,bare_pair=True)
    reject(lambda:run_v9_wave(**kw,out_dir=d/"rejected",split="val",stock_probe=Probe()))
    reject(lambda:run_v9_wave(**kw,out_dir=d/"other",split="train"))
    p=Probe()
    r,_=run_v9_wave(**kw,stock_probe=p,out_dir=d/"wave",split="train")
    info=finish(d,p,dict(starts=4),weights_sha256(worker))
    print("smoke",info["counters"])
    assert info["counters"].get("active",0)>0 and not r.samples
    print("intent contract",4,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
