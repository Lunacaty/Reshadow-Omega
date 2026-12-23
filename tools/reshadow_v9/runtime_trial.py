"""Frozen-network deployment challenger. All arms start before mulligan.
No learned parameter, default policy or previously tested start changes.
"""
from collections import Counter,defaultdict
from pathlib import Path
import argparse,torch,numpy as np
from .bridge_fit import read,sha,write,ROSTER
from .episode_course import ACTOR,WEIGHTS,origin
from .train_v9 import _save_json
from .wave_client import run_v9_wave
from . import resource_guard

ARMS=(5,6,7)
def certify(r,out,n,hash_lock=None):
    p=read(out/"protocol.json");z=read(out/"isolated_arms.json");c=r.cost
    if (r.samples or c["fork_fallbacks"]or c["complete_prefix"]!=n or z["accepted_parent_prefix"]!=n
       or p["split"]!="val"or p["seed_domain"]!=2 or p["roster_sha256"]!=ROSTER or not p["runtime_look"]
       or not p["solver_budget"]or p["paired_correction"]or c["emitted_roles"]!=[224]*n):
        raise ValueError("wrong live comparator")
    if hash_lock and set(read(out/"models.json")["weights"].values())!={hash_lock}:
        raise ValueError("different network in contender")
    def table(rows):
        rr={(x["parent"],x["role"]):x for x in rows}
        if len(rows)!=len(rr)or set(rr)!={(i,k)for i in range(n)for k in ARMS}:
            raise ValueError("missing physical sibling")
        return rr
    lanes=table(z["rows"]);telemetry=table(c["runtime_search"])
    if any(t["proofs"]or t["calls"]for (i,k),t in telemetry.items()if k==5) or any(
           t["calls"]for(i,k),t in telemetry.items()if k==6):raise ValueError("search leaked to a control")
    stats=Counter();clocks=[];games=[];groups=defaultdict(list)
    for i in range(n):
        q=[lanes[i,k]for k in ARMS];t=telemetry[i,7]
        if len({(x["opening_sha256"],x["deck"],x["other"],x["first"],x["matchup"])for x in q})!=1:
            raise ValueError("unpaired match origin")
        if q[0]["matchup"]!="val":raise ValueError("foreign game")
        scores=[x["score"]for x in q]
        g=q[0]["deck"]
        games.append(dict(parent=i,deck=g,other=q[0]["other"],first=q[0]["first"],scores=scores,
            mechanisms=[x["mechanism"]for x in q],budget={k:v for k,v in t.items()if k!="decisions"}))
        if any(v not in (0,.5,1.,None)for v in scores):raise ValueError("invalid outcome")
        if None in scores:stats["unknown"]+=1
        else:
            stats["resolved"]+=1
            for k,v in enumerate(scores):stats["score"+str(k)]+=v
            for name,u,v in (("hybrid_vs_solver",scores[2],scores[1]),("solver_vs_bare",scores[1],scores[0]),
                             ("hybrid_vs_bare",scores[2],scores[0])):
                stats[name]+=u-v;stats[name+"_better"]+=u>v;stats[name+"_worse"]+=u<v
            groups[g,q[0]["other"],q[0]["first"]].append(scores[2]-scores[1])
        calls=t["decisions"];turns=set()
        if len(calls)!=t["calls"]:raise ValueError("lost real decisions")
        for x in calls:
            w=x["worlds"];m=x["options"]
            if len(w)!=2 or not 2<=len(m)<=3 or len(set(m))!=len(m)or x["pick"]not in m or any(len(j)!=len(m)for j in w)or x["turn"]in turns:
                raise ValueError("not a common-world capped comparison")
            turns.add(x["turn"]);clocks.append(x["batch_ms"])
        if t["virtual_steps"]>174*len(calls):raise ValueError("escaped turn cap")
        for k in ("calls","changed","unknown","virtual_steps","deep","terminal","leaves"):
            stats["search_"+k]+=t[k]
    if stats["search_leaves"]!=c["live_leaves"] or stats["search_leaves"]>c["live_forecasts"]:
        raise ValueError("unaccounted live leaves")
    if stats["resolved"]+stats["unknown"]!=n:raise ValueError("lost outcome")
    for role in ARMS:
        stats[f"proofs_{role}"]=sum(t["proofs"]for (i,k),t in telemetry.items()if k==role)
        stats[f"proof_edits_{role}"]=sum(t["proof_edits"]for (i,k),t in telemetry.items()if k==role)
    ci=None
    if groups:
        rng=np.random.default_rng(912132)
        v=np.zeros(2048)
        for a in groups.values():
            x=np.asarray(a);v+=x[rng.integers(len(x),size=(2048,len(x)))].sum(1)
        ci=np.quantile(v/stats["resolved"],[.025,.975]).tolist()
    stats['candidate_ci95']=ci
    stats['batch_look_ms_p50_p95']=np.quantile(clocks,[.5,.95]).tolist()if clocks else None
    keys={4:("ten","replacement","from20"),8:("held_zero_two","spent_zero_after_two","from20","both_and_from20"),
          12:("ten","replacement","from20"),13:("held_to_terminal","used_original","spent_original","copied_later")}
    for k,fields in keys.items():
        gameset=[x for x in games if x["deck"]==k]
        stats[f"deck_{k}"]=dict(total=len(gameset),scores=[sum(x["scores"][a]or 0 for x in gameset)for a in range(3)],
            unknown=[sum(x["scores"][a]is None for x in gameset)for a in range(3)],
            mechanisms={f:[sum(bool(x["mechanisms"][a].get(f,False))for x in gameset if
                            x["mechanisms"][a] is not None and x["scores"][a]is not None)for a in range(3)]for f in fields})
    return dict(stats),games

def main(out,dll):
    q=read(out/"plan.json")
    if (out.resolve()!=out or q["engine"]!=sha(dll) or q["experiment"]!="live-look/1"or q["starts"]!=392
        or q["source"]!=WEIGHTS or (out/"wave").exists()or not torch.cuda.is_available()):
        raise ValueError("wrong runtime search plan")
    device=torch.device("cuda:0");resource_guard.configure(out,device)
    net=origin(out.parent,device).eval().requires_grad_(False)
    _save_json(out/"public.json",dict(phase="public-world challenge",starts=q["starts"],arms=3))
    print("frozen actor, paired natural held starts, same-turn solver held equal",flush=True)
    r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",net,device,mode="natural",split="val",
        seed=q["seed"],count=q["starts"],lanes=q["lanes"],workers=q["workers"],
        solver_budget=q["budget"],max_turn_span=0,k_schedule="1",opponent_model=net,
        amp_bf16=False,max_action_budget=12288,record_natural_steps=False,runtime_look=True,
        engine_lock=out/"runtime_v9.json")
    stats,games=certify(r,out/"wave",q["starts"],ACTOR)
    write(out/"pairs.json",games)
    data=dict(stats=stats,actor=ACTOR,seconds=r.elapsed_sec,engine=r.cost["total_engine_transitions"],
        neural_frames=r.cost["network_rows"],sha={s:sha(out/s)for s in ("plan.json","pairs.json",
             "wave/isolated_arms.json","wave/wave_accounting.json","wave/protocol.json","wave/models.json")})
    write(out/"outcome.json",data);_save_json(out/"public.json",dict(phase="done",stats=stats))
    print(stats,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    a=p.parse_args();main(a.out,a.dll)
