"""Only new hand-plan invariants. The short probe does not make a model claim."""
import sys
from pathlib import Path
import torch
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..bundle_bank import ARMS,TWIN
from ..supply_bank import Book,score

def main(dll,folder):
    receipts=[];terms=[]
    for arms in (ARMS,TWIN):
        for i,r in enumerate(arms):
            terms.append([0,r,int(r==3)])
            # Saving either copy alone has no effect. Saving both wins.
            receipts.append(dict(parent=0,role=r,mask=i,started=4,tag=0,prices=[0,1],same=True,path=dict(Kind=1,Capacity=3,AbsentA=2,AbsentB=2,InHand=True,Available=5),queries=int(r in TWIN),helped=int(r==3),
                material=False,attempts=int(i in (1,3)),blocked=int(i in (1,3)),changed=int(i in (1,3)),
                forced=0,gap=0,cross=i,received=i,a=dict(kind="played",turn=5 if i&1 else 4),
                b=dict(kind="played",turn=5 if i&2 else 4)))
    cost=dict(complete_prefix=1,bundle_rows=receipts,fork_fallbacks=0,deferred_tactics=0,
              scheduled_transitions=0,uniform_transitions=0,market_count=0,virtual_queries=0)
    rows=[[0,5,4,0,0,1,0,2]]
    helpers=[[0,3,5,2,0]]
    a,g=score(cost,rows,helpers,terms)
    assert g["total"]["unlock"]==1 and g["total"]["aided_only"]==1 and g["total"]["joint_only"]==0
    reject(lambda:score(cost,rows,helpers,terms[:-1]))
    reject(lambda:score(cost,rows,[[0,3,4,2,0]],terms))
    reject(lambda:score(cost,rows,[],terms))
    reject(lambda:score({**cost,"bundle_rows":[*receipts[:-1],dict(receipts[-1],path=None)]},rows,helpers,terms))
    assert score(cost,rows,helpers,[[0,5,1],*terms[1:]])[1]["total"]["divergent"]==1
    path=Path(folder);path.mkdir()
    torch.set_num_threads(1);m=Probe()
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=path/"wave",student_model=m,device="cpu",opponent_model=m,
            mode="natural",split="train",seed=252910882,count=18,lanes=12,workers=2,solver_budget=80,supply_pair=True,
            max_turn_span=0,record_natural_steps=False,maturity=True,
            k_schedule="1",version_tag=1,max_action_budget=12288,amp_bf16=False)
    with Book(path)as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val","bundle_sink":sink}))
        reject(lambda:run_v9_wave(**opts,bundle_sink=sink,reprice=True))
        r,_=run_v9_wave(**opts,bundle_sink=sink)
    x,t=sink.seal(r)
    assert t["total"]["queries"]>0 and not r.cost["fork_fallbacks"] and len(x["plans"])>0
    print("supply contract",len(sink.rows),len(x["plans"]),len(sink.helps),t["total"]["queries"],t["total"]["divergent"],flush=True)
if __name__=="__main__":main(*sys.argv[1:])
