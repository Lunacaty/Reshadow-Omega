"""Play new unseen suffixes from a TRAIN reset with one bare network.

This is an initial curriculum feasibility probe, isolated from ordinary
training, deployment, and natural-held evaluation. No outcome becomes a label.
"""
import argparse,json
from pathlib import Path
import torch
from .bridge_fit import ROSTER,sha
from .episode_course import ACTOR,WEIGHTS,origin
from .paired_evidence import weights_sha256
from .wave_client import run_v9_wave

def run(out,dll,jobs,capsule):
    p=json.loads(capsule.read_bytes())
    if p["type"]!="train-engine-prefix/1" or p["seed_domain"]!=0 or p["roster"]!=ROSTER:
        raise ValueError("incorrect curriculum scope")
    n=4*len(p["cases"])
    if not 4<=n<=16:raise ValueError("tiny reset trial only")
    out.mkdir()
    torch.set_num_threads(1)
    actor=origin(jobs,"cpu").eval().requires_grad_(False)
    with torch.inference_mode():
        result,_=run_v9_wave(["dotnet",str(dll)],out/"wave",actor,"cpu",mode="natural",split="train",
                       seed=521102763,count=n,lanes=6,workers=2,solver_budget=0,max_turn_span=0,
                       k_schedule="1",opponent_model=actor,record_natural_steps=False,
                       backplay_observer_manifest=capsule,max_action_budget=4096)
    wave=out/"wave"
    q=json.loads((wave/"protocol.json").read_bytes())
    a=json.loads((wave/"isolated_arms.json").read_bytes())
    m=json.loads((wave/"models.json").read_bytes())["weights"]
    if (not q["backplay_observer_trial"]or q["solver_budget"]or q["max_turn_span"]or q["runtime_look"]
        or q["split"]!="train"or q["seed_domain"]!=0 or result.samples or result.cost["fork_fallbacks"]
        or set(m.values())!={ACTOR}or len(a["rows"])!=n or len(q["backplay_origins"])!=n):
        raise ValueError("not independently replayed bare synthetic suffixes")
    g={x["parent"]:x for x in a["rows"]}
    z=[];cases={}
    for s in q["backplay_origins"]:
        x=g[s["parent"]];y=x["score"]
        h=s["source_parent"],s["seat"],s["turn"]
        if x["opening_sha256"]!=s["opening"]or x["stopStep"]<=s["steps_before"]or y not in (0.,.5,1.,None):
            raise ValueError("stale origin or false terminal")
        v=cases.setdefault(h,dict(games=0,unknown=0,score=0.,wins=0))
        v["games"]+=1;v["unknown"]+=y is None
        v["score"]+=0. if y is None else y;v["wins"]+=y==1
        z.append(dict(**s,score=y,steps_played=x["stopStep"]-s["steps_before"],reason=x["reason"],
                      owner_mechanism=x["mechanism"]))
    if any(s["games"]!=4 for s in cases.values()):
        raise ValueError("future corruption would change the denominator")
    r=dict(experiment="bare-new-reset-suffix/1",only_training_origin=True,from_fixed_model=True,
           no_archived_tail_used=True,training_run=False,not_natural_eval=True,parent=WEIGHTS,actor=weights_sha256(actor),
           branches=[dict(source=list(a),**v)for a,v in cases.items()],details=z,capsule=sha(capsule))
    with (out/"receipt.json").open("x",encoding="utf-8")as fd:json.dump(r,fd,ensure_ascii=False,indent=2)
    print(r["branches"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("out","dll","jobs","capsule"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args();run(a.out,a.dll,a.jobs,a.capsule)
