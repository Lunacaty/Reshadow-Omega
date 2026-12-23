"""Direction and suffix are interventions on train-domain, natural cold self-play only."""
import argparse, json, math
from collections import Counter
from pathlib import Path
import torch
from . import resource_guard
from .bridge_fit import sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import _save_json
from .wave_client import run_v9_wave
from .model import ReshadowV9Model,V9ModelConfig

ARMS=(5,7,8,9,4,6,2,3)
NAMES=("raw","random","one","many","solver","solver_random","solver_one","solver_many")
COMPARE=((0,1),(0,2),(0,3),(1,3),(2,3),(0,4),(4,5),(4,6),(4,7),(5,7),(6,7),(3,7))

def join(cost,finished,n):
    if (cost["complete_prefix"]!=n or cost["fork_fallbacks"] or cost["scheduled_transitions"] or
        cost["uniform_transitions"] or cost["virtual_queries"]):raise ValueError("non-natural arms")
    keys={(k,r)for k in range(n)for r in ARMS}
    rr=cost["course_rows"]
    rows={(x["parent"],x["role"]):x for x in rr}
    ends={(x["parent_id"],x["arm_role"]):x for x in finished}
    if len(rr)!=len(keys) or len(ends)!=len(finished) or rows.keys()!=keys or ends.keys()!=keys:
        raise ValueError("missing or duplicate opening")
    arms={}
    for j,role in enumerate(ARMS):
        c=Counter();reasons=Counter()
        for parent in range(n):
            p=rows[parent,role];e=ends[parent,role]
            if (e["owner_seat"]!=0 or p["policy"]!=j%4 or p["proof"]!=(j>=4) or
               not 0<=p["overrides"]<=p["suffix"] or
               (j<4 and (p["proposals"]or p["suffix"])) or
               p["offers"]!=p["edits"] or len(p["actions"])!=p["edits"] or
               p["edits"]>(0,6,1,6)[j%4] or p["nominated"]<p["edits"] or
               p["asked"]!=sum(p[k]for k in ("ranked","invalid","large","unknown"))):
                raise ValueError("invalid route receipt")
            a=p["actions"]
            if p["first"]!=(a[0]["turn"]if a else -1):raise ValueError("first trigger")
            for b in a:
                if (not 2<=b["turn"]<=8 or b["alternatives"]<1 or b["gain"]<=0 or
                        (j%4!=1 and b["index"]!=b["proposed"]) or
                        b["raw"] in (b["index"],b["proposed"]) or not 0<b["same"]<=b["alternatives"] or
                        not all(0<=b[k]<b["legal"]for k in ("raw","index","proposed"))):
                    raise ValueError("no actionable change")
                reasons[b["why"]]+=1
            for k in ("asked","ranked","edits","nominated","repeats","switched","dropped","suffix","proposals","overrides"):
                c[k]+=p[k]
            c["changed"]+=bool(a);c["multiple"]+=len(a)>1
            c["early"]+=bool(a)and a[0]["turn"]<=4
            c["tactical"]+=p["overrides"]>0
            c["post"]+=bool(a) and p["overrides"]>0
            c["multi_turn"]+=len(set(x["turn"]for x in a))>1
            c["multi_alt"]+=any(x["alternatives"]>1 for x in a)
            c["same_route_multi_alt"]+=any(x["same"]>1 for x in a)
            c["same_route_multi_turn"]+=any(len(set(y["turn"]for y in a if y["why"]==x["why"]))>1 for x in a)
            c["ran"]+=1
            if math.isfinite(e["score"]):
                c["resolved"]+=1;c["points"]+=e["score"];c["draws"]+=e["score"]==.5
            else:c["unknown"]+=1
        arms[NAMES[j]]=dict(c,reasons=dict(reasons))
    paired={}
    for a,b in COMPARE:
        c=Counter()
        for p in range(n):
            x=ends[p,ARMS[a]]["score"];y=ends[p,ARMS[b]]["score"]
            if not math.isfinite(x+y):c["unknown"]+=1;continue
            c["n"]+=1;c["net"]+=y-x;c["up"]+=y>x;c["down"]+=y<x;c["equal"]+=y==x
        paired[NAMES[a]+":"+NAMES[b]]=dict(c)
    same=Counter()
    for k in range(n):
        for i in [0,4]:
            qs=[rows[k,ARMS[i+j]]["actions"]for j in (1,2,3)]
            key=lambda x:tuple(x[0][v]for v in ("turn","legal","raw","proposed","why")) if x else None
            if len(set(map(key,qs)))!=1:same["first_menu_drift"]+=1
            if qs[0] and qs[2] and key(qs[0])==key(qs[2]):
                same["matched"]+=1;same["random_equal"]+=qs[0][0]["index"]==qs[2][0]["index"]
    return dict(arms=arms,contrasts=paired,first=dict(same))

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True);args=ap.parse_args()
    d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="cold-course/1" or
        pl["budget"]<=0 or pl["starts"]%272 or (d/"wave").exists()):
        raise ValueError("unbound trial")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    torch.manual_seed(pl["init_seed"])
    net=ReshadowV9Model(V9ModelConfig(rule_format="tree-v1",decision_cross=True)).to(dev)
    net.eval().requires_grad_(False)
    actor=weights_sha256(net)
    write(d/"public.json",dict(phase="cold_course",parents=pl["starts"],generation=0))
    print("natural experiments x8",pl["starts"],actor,flush=True)
    r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=net,
        mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,cold_course=True,k_schedule="1",
        version_tag=0,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
        engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if (r.samples or proto["roster_sha256"]!=ROSTER or not proto["cold_course"] or
        proto["maturity"] or proto["seed_domain"]!=0 or
        set(read(d/"wave/models.json")["weights"].values())!={actor}):raise ValueError("mixed treatments")
    q=join(r.cost,r.finished,pl["starts"])
    q.update(actor=actor,parents=pl["starts"],network=r.cost["actual_policy_rows"],
             engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
             receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
                       "wave/wave_accounting.json","wave/isolated_arms.json","wave/models.json"]})
    print(q["contrasts"],q["first"],flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=0))
if __name__=="__main__":main()
