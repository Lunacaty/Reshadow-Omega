"""Smoke new intent protocol and rejection; not strength data."""
from pathlib import Path
import json,sys,torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..resolve_bank import Book,join,ARMS,TWIN

def main(dll,folder):
    p=Path(folder);p.mkdir()
    root=dict(Pick=1,Alt=0,Seat=0,Turn=4,Kind="prepare",NearHit=0,
              Kept=dict(Count=2,Costs=3,Role="read-link",PublicRemainder=1),Runner=2,Legal=3,PlainWin=0,NewWin=4,FirstHit=0)
    later=dict(Turn=5,Pick=1,Alt=0,Reason="renew")
    moves=[[0,5,4,1,1,2,0,0],[0,9,5,1,0,-1,-1,-1]]
    items=[];ends=[]
    for row in (ARMS,TWIN):
        for n,r in enumerate(row):
            steps=[later] if r==9 else []
            items.append(dict(parent=0,role=r,policy=n,root=root,steps=steps,edits=int(n>0)+int(r==9),
                queries=int(r==9),agree=0,miss=0,prompt=0,renew=int(r==9)))
            ends.append([0,r,int(n==3)])
    cost=dict(complete_prefix=1,bundle_rows=items,fork_fallbacks=0,deferred_tactics=0,
              scheduled_transitions=0,uniform_transitions=0,market_count=0,virtual_queries=0)
    _,g=join(cost,moves,ends)
    assert g["total"]["full_both_win"]==g["total"]["modified"]==1
    reject(lambda:join(cost,moves[:-1],ends))
    reject(lambda:join(cost,moves,ends[:-1]))
    reject(lambda:join(cost,moves,ends+ends[:1]))
    assert g["hold2"]["eligible"]==1
    for n in (0,3):
        root["Kept"]["Count"]=n;reject(lambda:join(cost,moves,ends))
    root["Kept"]["Count"]=2
    root["Kept"]["Tracked"]=[1];reject(lambda:join(cost,moves,ends))
    del root["Kept"]["Tracked"]
    for k in ("NearHit","FirstHit","PlainWin"):
        root[k]=1;reject(lambda:join(cost,moves,ends));root[k]=0
    later["Turn"]=moves[1][2]=6
    reject(lambda:join(cost,moves,ends))
    model=Probe();torch.set_num_threads(1)
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=p/"wave",student_model=model,device="cpu",opponent_model=model,
         mode="natural",split="train",count=10,seed=264531907,lanes=12,workers=2,solver_budget=0,max_turn_span=0,
         record_natural_steps=False,maturity=True,k_schedule="1",version_tag=1,max_action_budget=12288,amp_bf16=False,
         resolve_choices=True,resolve_advance=True,trace_opportunity=True)
    with Book(p)as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val","bundle_sink":sink}))
        reject(lambda:run_v9_wave(**{**opts,"resolve_choices":False,"bundle_sink":sink}))
        r,_=run_v9_wave(**opts,bundle_sink=sink)
    _,s=sink.seal(r)
    h=json.loads((p/"wave/protocol.json").read_bytes())
    print("graph",h["debt_strikes"],h["debt_gates"],"roots",s.get("total",{}).get("eligible",0),flush=True)
    assert h["trace_opportunity"] and h["resolve_choices"] and h["resolve_advance"] and r.cost["measured"]["offered"]>0 and r.cost["complete_prefix"]==10
    assert r.cost["measured"]["tested"]>0
    print("opportunity contract",r.cost["measured"],len(sink.rows),flush=True)
if __name__=="__main__":main(*sys.argv[1:])
