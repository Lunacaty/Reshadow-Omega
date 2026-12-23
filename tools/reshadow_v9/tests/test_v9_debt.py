"""Smoke new intent protocol and rejection; not strength data."""
from pathlib import Path
import json,sys,torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..debt_bank import Book,join,ARMS,TWIN

def main(dll,folder):
    p=Path(folder);p.mkdir()
    root=dict(Pick=1,Alt=0,Seat=0,Turn=2,Kind="reserve",Keep=dict(Missing=False,Damage=6))
    later=dict(root,Turn=4)
    moves=[[0,5,2,1,1,2,0,0],[0,9,4,1,0,-1,-1,-1]]
    items=[];ends=[]
    for row in (ARMS,TWIN):
        for n,r in enumerate(row):
            steps=[] if n<2 else [root,later] if r==9 else [root]
            items.append(dict(parent=0,role=r,policy=n,root=root,steps=steps,edits=int(n>0)+int(r==9),
                ever=0,held=0,used=0,generated=0,played=0,connected=0,hits=0,power=0,damage=0))
            ends.append([0,r,int(n==3)])
    cost=dict(complete_prefix=1,bundle_rows=items,fork_fallbacks=0,deferred_tactics=0,
              scheduled_transitions=0,uniform_transitions=0,market_count=0,virtual_queries=0)
    _,g=join(cost,moves,ends)
    assert g["total"]["both_positive"]==g["total"]["across"]==1
    reject(lambda:join(cost,moves[:-1],ends))
    reject(lambda:join(cost,moves,ends[:-1]))
    reject(lambda:join(cost,moves,ends+ends[:1]))
    model=Probe();torch.set_num_threads(1)
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=p/"wave",student_model=model,device="cpu",opponent_model=model,
         mode="natural",split="train",count=26,seed=256819723,lanes=12,workers=2,solver_budget=0,max_turn_span=0,
         record_natural_steps=False,maturity=True,k_schedule="1",version_tag=1,max_action_budget=12288,amp_bf16=False,
         debt_practice=True)
    with Book(p)as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val","bundle_sink":sink}))
        reject(lambda:run_v9_wave(**{**opts,"solver_budget":10,"bundle_sink":sink}))
        r,_=run_v9_wave(**opts,bundle_sink=sink)
    _,s=sink.seal(r)
    h=json.loads((p/"wave/protocol.json").read_bytes())
    print("graph",h["debt_strikes"],h["debt_gates"],"roots",s.get("total",{}).get("eligible",0),flush=True)
    assert h["debt_practice"] and h["debt_strikes"]>0 and h["debt_gates"]>0 and r.cost["complete_prefix"]==26
    print("debt contract",len(sink.rows),flush=True)
if __name__=="__main__":main(*sys.argv[1:])
