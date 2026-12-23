"""Only the paired forecast and public consequence contract. No learned weights."""
import sys,json,gzip
from pathlib import Path
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..menu_receipt import elect,FIELDS
from ..menu_tender import report

def main(dll,folder):
    assert elect(2,[0,1,None,.5,.5,None])==1
    assert elect(2,[0,1,None,1,0,None])==0
    assert elect(3,[0,1,1,0,1,1])==0
    assert elect(3,[0,1,1,.5,.5,1])==2
    assert elect(3,[0,1,None,1,1,1])==-1
    assert elect(-2,6*[None])==-1
    reject(lambda:elect(2,[0,1]))
    root=Path(folder);root.mkdir()
    torch.set_num_threads(1);m=Probe()
    cfg=dict(decksearch_cmd=["dotnet",dll],student_model=m,opponent_model=m,out_dir=root/"wave",
        mode="handoff",split="train",seed=255860916,count=13,lanes=12,workers=2,solver_budget=0,
        max_turn_span=0,device="cpu",k_schedule="1",version_tag=3,asset_choice=True,menu_choice=True,quote_menu=True,
        ladder_window=64,ladder_cuts=1,conditional_redraw=True,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False)
    reject(lambda:run_v9_wave(**{**cfg,"menu_choice":False}))
    reject(lambda:run_v9_wave(**{**cfg,"forward_cap":50}))
    r,_=run_v9_wave(**cfg)
    q,rows=report(r,cfg["count"])
    w=json.load(gzip.open(root/"wave/menu_witness.jsonl.gz"))
    assert q["cost"]["issued"]>0 and q["cost"]["shadow_steps"]>0 and r.cost["menu_support"].count(3)>0
    assert len(w["vote"])==len(rows)and all(i["arm_role"]<16 for i in r.finished)
    observed=0
    for p,arms in w["witness"].items():
        assert len(arms["0"]["root"])==len(FIELDS)
        for k,rec in arms.items():
            if int(k)>15 and "next"in rec:observed+=1
    assert observed>0
    print("tender contract",len(rows),observed,q["cost"],flush=True)

if __name__=="__main__":main(*sys.argv[1:])
