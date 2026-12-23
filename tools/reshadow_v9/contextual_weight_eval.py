"""Independent natural validation: the same full planner around both weights."""
import argparse
from pathlib import Path
from types import SimpleNamespace
import torch
from . import resource_guard
from .bridge_fit import sha,read,write
from .episode_course import origin,WEIGHTS,ACTOR
from .paired_evidence import weights_sha256
from .search_feedback_eval import report
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave

def compare(out,dll,net,base,device,n,seed,budget,lanes,workers,probe=False):
    r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",net,device,mode="natural",split="val",
         seed=seed,count=n,lanes=lanes,workers=workers,solver_budget=budget,max_turn_span=0,
         k_schedule="1",opponent_model=base,record_natural_steps=False,runtime_look=True,
         runtime_parallel=True,runtime_compare=True,runtime_goal_candidate=True,runtime_plan_candidate=True,
         runtime_context_compare=True,runtime_probe=probe,engine_lock=out/"runtime_v9.json",max_action_budget=12288)
    q,pairs=report(r,out/"wave",n,(weights_sha256(net),weights_sha256(base)),full=True,same_context=True)
    write(out/"paired_games.json",pairs)
    return q

def main(out,dll,candidate,smoke):
    out.mkdir(exist_ok=True)
    if smoke:
        from .tests.test_v9_runtime_look import ProbeWdl
        class PlanProbe(ProbeWdl):
            cfg=SimpleNamespace(rule_format="tree-v1",plan_conditioned=True)
            seen=active=0
            def forward(self,g,b,use_rule_cache=True,public_plan=None):
                if public_plan is None or public_plan.rows.shape!=(len(b.global_vec),4,16):
                    raise ValueError("candidate did not receive public plan wire")
                self.seen+=len(b.global_vec);self.active+=int(public_plan.valid.any(-1).sum())
                return super().forward(g,b,use_rule_cache)
        torch.set_num_threads(1)
        m=PlanProbe();b=ProbeWdl()
        q=compare(out,dll,m,b,"cpu",4,540722867,38,8,4,True)
        assert m.seen>0 and m.active>0 and q["resolved"]==4 and q["net"]==0
        q.update(public_plan_rows=m.active,engineering_only=True);write(out/"receipt.json",q);print(q)
        return
    p=read(out/"plan.json");q=read(candidate/"receipt.json")
    ck=candidate/"checkpoint/v9_symmetric_g001.pt"
    if (out.resolve()!=out or candidate.resolve()!=candidate or not torch.cuda.is_available()or
        p["type"]!="same-public-plan-budget/1" or p["source"]!=WEIGHTS or p["engine"]!=sha(dll)or
        p["candidate"]!=sha(ck) or not q["eligible_for_natural_gate"]or
        q["finished_checkpoint"]!=p["candidate"]or p["starts"]not in (272,392,784)):
        raise ValueError("not a sealed candidate under the same public plan budget")
    device=torch.device("cuda:0");resource_guard.configure(out,device)
    m,_=load_checkpoint(ck,device);m.eval().requires_grad_(False)
    b=origin(out.parent,device).eval().requires_grad_(False)
    if not m.cfg.plan_conditioned or weights_sha256(b)!=ACTOR or weights_sha256(m)!=q["update"]["weights_sha256"]:
        raise ValueError("model changed")
    _save_json(out/"public.json",dict(phase="same full public search on new held starts",planned=p["starts"]))
    final=compare(out,dll,m,b,device,p["starts"],p["seed"],p["budget"],p["lanes"],p["workers"])
    final.update(promoted=False,candidate_weight_sha256=p["candidate"],independent=True,full_search_both=True)
    write(out/"receipt.json",final)
    _save_json(out/"public.json",dict(phase="held candidate closed",resolved=final["resolved"],net=final["net"],interval=final["paired_ci95"]))
    print(final,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    p.add_argument("--candidate",type=Path);p.add_argument("--smoke",action="store_true")
    q=p.parse_args();main(q.out,q.dll,q.candidate,q.smoke)
