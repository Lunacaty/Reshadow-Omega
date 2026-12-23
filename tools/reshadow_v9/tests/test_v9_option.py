"""Adversarial checks of menu balancing, aliases and arm integrity only."""
from pathlib import Path
import sys
from copy import deepcopy
from types import SimpleNamespace as NS
import torch
import numpy as np
from .test_v9_ledger import example,move
from .test_v9_ladder import Probe,reject
from ..menu_ledger import ledger
from ..option_menu import compare,MenuChoice
from ..option_trial import report
from ..wave_client import run_v9_wave

def main(dll,folder):
    torch.set_num_threads(1)
    q=example()
    def challenge(x,z):
        return compare(ledger(x,9)[0].numpy(),x.legal[0].numpy(),x.entity[0].numpy(),x.subject[0].numpy(),
                       x.target[0].numpy(),np.array(z))
    logits=np.array([2,1.95,1.8,1.7,1.6,2.2,2.3,1.9,1.55])
    row=challenge(q,logits)
    assert row["proposal"]["gains"]and row["proposal"]["costs"]and row["control"]["move"]==6
    rev=list(reversed(range(9)))
    b=challenge(move(q,rev),logits[rev])
    assert rev[b["proposal"]["move"]]==row["proposal"]["move"]
    assert challenge(move(q,[0,0,0]),[1.,.6,.3]) is None
    m=MenuChoice(1);m.events={0:dict(alias=False)}
    fin=[dict(parent_id=0,arm_role=k,score=1.)for k in [1,2,12,13,14,15]]
    cost=dict(redraw_source=[2])
    assert [r["arm_role"]for r in m.project(cost,fin)]==[1,2,14,15]
    reject(lambda:m.project(cost,fin[:3]+fin[4:]))
    reject(lambda:m.project(cost,fin+[fin[2]]))
    m.events[0]["alias"]=True
    reject(lambda:m.project(cost,fin))
    out=Path(folder);out.mkdir()
    model=Probe()
    cfg=dict(decksearch_cmd=["dotnet",dll],student_model=model,opponent_model=model,out_dir=out/"wave",
        mode="handoff",split="train",seed=254823915,count=22,lanes=12,workers=2,solver_budget=0,
        max_turn_span=0,device="cpu",k_schedule="1",version_tag=3,asset_choice=True,menu_choice=True,
        ladder_window=64,ladder_cuts=1,conditional_redraw=True,max_action_budget=12288,
        record_natural_steps=False,amp_bf16=False)
    reject(lambda:run_v9_wave(**{**cfg,"split":"val"}))
    reject(lambda:run_v9_wave(**{**cfg,"asset_choice":False}))
    r,_=run_v9_wave(**cfg)
    u,rows=report(r,cfg["count"])
    assert u["groups"]["distinct"]["both"]>0 and len(rows)==len(set(x[1]for x in rows))
    print("option contract",len(rows),u["groups"]["distinct"]["both"],u["coverage"],flush=True)
if __name__=="__main__":main(*sys.argv[1:])
