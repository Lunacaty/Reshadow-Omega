"""A winning fifth intervention cannot rewrite the preceding four exits."""
from pathlib import Path
import sys,torch,json
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..route_bank import Book,join,EXITS

def main(dll,folder):
    p=Path(folder);p.mkdir();net=Probe();torch.set_num_threads(1)
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=p/"wave",student_model=net,device="cpu",opponent_model=net,
        mode="natural",split="train",count=4,seed=266511013,lanes=12,workers=3,solver_budget=36,max_turn_span=0,
        record_natural_steps=False,k_schedule="1",version_tag=3,max_action_budget=12288,amp_bf16=False)
    with Book(p) as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val"},route_sink=sink))
        reject(lambda:run_v9_wave(**opts,cold_course=True,route_sink=sink))
        r,_=run_v9_wave(**opts,route_sink=sink)
    tape,g=sink.seal(r)
    assert not r.samples and len(tape["traces"])==4 and g["change"]["seen"]>3
    a=json.loads((p/"wave/isolated_arms.json").read_bytes())["rows"]
    assert all(len({x["opening_sha256"]for x in a if x["parent"]==i})==1 for i in range(4))
    f=[[z["parent_id"],z["arm_role"],z["score"]]for z in r.finished]
    reject(lambda:join(r.cost,sink.links,f[:-1]))
    reject(lambda:join(r.cost,sink.links,f+f[:1]))
    reject(lambda:join(r.cost,sink.links[1:],f))
    q=dict(parent=0,role=5,policy=3,proof=True,edits=5,offers=5,overrides=1,suffix=1,
           asked=5,ranked=5,large=0,unknown=0,invalid=0,
           actions=[dict(turn=t,raw=1,index=2,proposed=2,legal=3,why="x",gain=1,
                         candidates=[dict(index=2,why="x",gain=1)])for t in range(2,7)])
    c={**r.cost,"complete_prefix":1,"course_rows":[q]}
    rows=[[0,k+2,1,role,2]for k,role in enumerate((*EXITS[:5],-3))]
    ends=[[0,role,0]for role in EXITS[:5]]+[[0,3,0],[0,5,1]]
    x,y=join(c,rows,ends)
    assert y["change"]["gain"]==0 and y["proof_only"]["gain"]==1
    ends[-2][2]=1
    x,y=join(c,rows,ends)
    assert y["first"]["gain"]==0 and y["cut5"]["gain"]==1 and y["proof_only"]["gain"]==0
    print("route contract",len(sink.links),g["change"],g.get("proof_only"),flush=True)
if __name__=="__main__":main(*sys.argv[1:])
