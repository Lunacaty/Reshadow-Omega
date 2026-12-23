"""Confirm the same-turn and next-turn exits are distinct and independently resolved."""
import sys
from pathlib import Path
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..renewal_bank import Journal,join

def main(dll,folder):
    q=dict(start=4,changes=3,voluntary=True,price=0,pp=3,priority=False)
    a=dict(renewed_turns=[5],early=1,later=1,later_offers=1,reason="cost")
    b=dict(renewed_turns=[],early=0,later=0,later_offers=1,reason="pressure")
    pay=[None]*10
    arm=[[0,r,int(r in (5,6))]for r in (5,7,8,9,4,6)]
    for _,r,_ in arm:pay[r]=dict(turn=4,kind="material")
    pay[5]=dict(turn=6,kind="played")
    cost=dict(complete_prefix=1,maturity_rows=[q],extension_rows=[{**q,"changes":1}],
          reservation_rows=[a],reservation_twins=[b],fork_fallbacks=0,deferred_tactics=0,
          scheduled_transitions=0,uniform_transitions=0,payments=pay)
    rows=[[0,5,0,4,0,1,1],[0,5,0,4,1,0,2],[0,5,0,5,0,1,4]]
    d,g=join(cost,rows,arm)
    assert d["plans"][0]["first"]==[0,0,0,1] and d["plans"][0]["second"]==[1,0,0,0]
    assert g["play"]["extend_net"]==1 and g["play"]["rolling_paid_win"]==1
    assert g["play"]["total_conflict"]==1 and not g["play"]["extend_both_up"]
    reject(lambda:join(cost,rows,arm[:-1]))
    reject(lambda:join(cost,[*rows[:2],[0,5,0,4,0,1,4]],arm))
    reject(lambda:join(cost,[*rows[:2],[0,5,0,7,0,1,4]],arm))
    reject(lambda:join(cost,rows,arm+[[0,2,0]]))
    reject(lambda:join({**cost,"reservation_twins":[None]},rows,arm))
    x,g=join(cost,rows,[[0,5,None],*arm[1:]])
    assert not x["plans"] and g["play"]["unresolved"]==1
    path=Path(folder);path.mkdir()
    torch.set_num_threads(1);m=Probe()
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=path/"wave",student_model=m,device="cpu",opponent_model=m,
            mode="natural",split="train",seed=249317987,count=52,lanes=14,workers=3,solver_budget=96,
            max_turn_span=0,record_natural_steps=False,maturity=True,renew_timing=True,
            k_schedule="1",version_tag=1,max_action_budget=12288,amp_bf16=False)
    reject(lambda:run_v9_wave(**opts))
    with Journal(path)as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val","exchange_sink":sink}))
        r,_=run_v9_wave(**opts,exchange_sink=sink)
    x,t=sink.seal(r)
    assert len(t)>0 and not r.cost["fork_fallbacks"] and len(x["plans"])>0
    print("renewal contract",len(sink.rows),len(x["plans"]),sum(z["renew"]for z in t.values()),sum(z["same"]for z in t.values()))
if __name__=="__main__":main(*sys.argv[1:])
