"""Check new whole-episode protocol with a tiny deterministic actor."""
from pathlib import Path
import sys,torch,json
from .test_v9_ladder import Probe,reject
from ..wave_client import run_v9_wave
from ..episode_bank import Episodes,close,frames
from ..episode_course import origin
def main(dll,folder):
    p=Path(folder);p.mkdir();net=Probe();torch.set_num_threads(1)
    origin(p.parents[1].parent/"jobs","cpu")
    opts=dict(decksearch_cmd=["dotnet",dll],student_model=net,device="cpu",opponent_model=net,
        mode="natural",count=4,seed=271519054,lanes=8,workers=3,max_turn_span=0,
        record_natural_steps=False,k_schedule="1",solver_budget=24)
    with Episodes(p)as bank:
        bank.probe_only=True
        reject(lambda:run_v9_wave(**opts,out_dir=p/"bad",split="val",playbook_sink=bank))
        r,_=run_v9_wave(**opts,out_dir=p/"wave",split="train",playbook_sink=bank)
    raw=json.loads((p/"wave/isolated_arms.json").read_bytes())["rows"]
    links,stat=close(p,bank,r,raw)
    reject(lambda:close(p,bank,r,raw[:-1]))
    n=0
    for s,idx in zip(frames(p/"episodes.v9.gz"),bank.index,strict=True):
        assert (s.parent_id,-s.arm_role if s.proof else s.arm_role,s.turn,s.b,s.a,len(s.legal))==idx[:6]
        if s.arm_role==5:assert s.a==s.b
        n+=1
    assert n==sum(len(k["flat"])+len(k["guided"])for k in links)
    assert n>stat["edits"]>0 and stat["identity_failure"]==0 and stat["resolved"]+stat.get("unknown",0)==4
    print("episode contract",n,stat,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
