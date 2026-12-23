"""New mixed solver/program protocol: no through-path into validation or training labels."""
from pathlib import Path
import sys,torch,json
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..playbook_bank import Book,join

def main(dll,folder,mode="regular"):
    gate=mode=="gate"
    p=Path(folder);p.mkdir();net=Probe();torch.set_num_threads(1)
    opts=dict(decksearch_cmd=["dotnet",dll],out_dir=p/"wave",student_model=net,device="cpu",opponent_model=net,
        mode="natural",split="train",count=10 if gate else 6,seed=269512111 if gate else 268511013,lanes=16,workers=3,solver_budget=36,max_turn_span=0,
        record_natural_steps=False,k_schedule="1",version_tag=3,max_action_budget=12288,amp_bf16=False)
    with Book(p,guard=gate) as sink:
        sink.probe_only=gate
        reject(lambda:run_v9_wave(**{**opts,"split":"val"},playbook_sink=sink))
        reject(lambda:run_v9_wave(**opts,route_sink=sink,playbook_sink=sink))
        r,_=run_v9_wave(**opts,playbook_sink=sink)
    origins=json.loads((p/"wave/isolated_arms.json").read_bytes())["rows"]
    cat=json.loads((p/"wave/protocol.json").read_bytes())["axis_catalog"]
    print(cat,flush=True)
    assert all(cat[x]>0 for x in ("scaled","generators","refresh","replace","products","copiers","compatible")),cat
    tape,g,coverage=sink.seal(r,origins)
    assert coverage[9]["eligible"]>0 and coverage[9]["early"] and coverage[9]["considered"]>0
    assert not r.samples and len(tape["traces"])==opts["count"] and len(sink.links)>1
    f=[[z["parent_id"],z["arm_role"],z["score"]]for z in r.finished]
    path=p/"wave/public_lines.jsonl.gz"
    reject(lambda:join(r.cost,sink.links,f[:-1],origins,path,gate))
    reject(lambda:join(r.cost,sink.links,f+f[:1],origins,path,gate))
    reject(lambda:join(r.cost,sink.links[1:],f,origins,path,gate))
    if gate:
        assert set(g)=={"plan","pressure"} and len(f)==40
        assert all(coverage[i]["contract_steps"]==0 for i in (5,8))
        assert all(coverage[i]["eligible"]>0 for i in (5,7,8,9))
        assert coverage[7]["contract_steps"]+coverage[9]["contract_steps"]>0
        reject(lambda:join(r.cost,sink.links,f,origins,path,False))
        print("guard cells",json.loads((p/"wave/protocol.json").read_bytes())["mechanism_cells"])
    bad=[{**origins[0],"opening_sha256":"wrong"}]+origins[1:]
    reject(lambda:join(r.cost,sink.links,f,bad,path,gate))
    print("book contract",len(sink.links),coverage[9],flush=True)
if __name__=="__main__":main(*sys.argv[1:])
