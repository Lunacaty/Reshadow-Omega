"""New mixed solver/program protocol: no through-path into validation or training labels."""
from pathlib import Path
import sys,torch,json
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..axis_evidence import Book,join

def main(dll,folder):
    p=Path(folder);p.mkdir();net=Probe();torch.set_num_threads(1)
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=p/"wave",student_model=net,device="cpu",opponent_model=net,
        mode="natural",split="train",count=8,seed=267511013,lanes=16,workers=3,solver_budget=36,max_turn_span=0,
        record_natural_steps=False,k_schedule="1",version_tag=3,max_action_budget=12288,amp_bf16=False)
    with Book(p) as sink:
        reject(lambda:run_v9_wave(**{**opts,"split":"val"},axis_sink=sink))
        reject(lambda:run_v9_wave(**opts,route_sink=sink,axis_sink=sink))
        r,_=run_v9_wave(**opts,axis_sink=sink)
    origins=json.loads((p/"wave/isolated_arms.json").read_bytes())["rows"]
    cat=json.loads((p/"wave/protocol.json").read_bytes())["axis_catalog"]
    print(cat,flush=True)
    assert all(cat[x]>0 for x in ("scaled","generators","refresh","replace","products","copiers","compatible")),cat
    tape,g=sink.seal(r,origins)
    assert not r.samples and len(tape["traces"])==8 and len(sink.links)>1
    f=[[z["parent_id"],z["arm_role"],z["score"]]for z in r.finished]
    reject(lambda:join(r.cost,sink.links,f[:-1],origins))
    reject(lambda:join(r.cost,sink.links,f+f[:1],origins))
    reject(lambda:join(r.cost,sink.links[1:],f,origins))
    bad=[{**origins[0],"opening_sha256":"wrong"}]+origins[1:]
    reject(lambda:join(r.cost,sink.links,f,bad))
    print("axis contract",len(sink.links),g["pressure"],g["persist"],flush=True)
if __name__=="__main__":main(*sys.argv[1:])
