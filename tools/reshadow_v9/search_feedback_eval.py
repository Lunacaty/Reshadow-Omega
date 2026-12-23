"""Compare changed network weights under exactly the same live search.
Two physical natural held starts per pair, not an asymmetric bare control.
"""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import numpy as np,torch
from .bridge_fit import read,write,sha,ROSTER
from .episode_course import origin,ACTOR,WEIGHTS
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave
from . import resource_guard

def report(r,folder,n,locked=None,full=False,same_context=False):
    p=read(folder/"protocol.json");rr=read(folder/"isolated_arms.json");c=r.cost
    if (r.samples or c["fork_fallbacks"]or c["complete_prefix"]!=n or rr["accepted_parent_prefix"]!=n or
        p["split"]!="val"or p["seed_domain"]!=2 or p["roster_sha256"]!=ROSTER or not p["runtime_compare"]or
        not p["runtime_look_parallel"]or p["runtime_corpus"]or c["emitted_roles"]!=[160]*n or
        bool(p.get("runtime_plan_candidate"))!=full or bool(p.get("runtime_context_compare",False))!=same_context):
        raise ValueError("wrong paired live-weight comparison")
    if locked:
        m=read(folder/"models.json")["weights"]
        if (m["student"],m["opponent"])!=locked:raise ValueError("different model bytes")
    def table(rows):
        a={(z["parent"],z["role"]):z for z in rows}
        if len(a)!=len(rows)or set(a)!={(i,k)for i in range(n)for k in (5,7)}:
            raise ValueError("lost physical role")
        return a
    game=table(rr["rows"]);look=table(c["runtime_search"])
    stats=Counter();groups=defaultdict(list);decks=defaultdict(Counter);pairs=[];clock=defaultdict(list)
    for i in range(n):
        l,h=game[i,5],game[i,7]
        if tuple(l[k]for k in ("opening_sha256","deck","other","first","matchup"))!=tuple(
              h[k]for k in ("opening_sha256","deck","other","first","matchup"))or h["matchup"]!="val":
            raise ValueError("different natural validation origin")
        scores=[l["score"],h["score"]]
        if any(s not in (0,.5,1.,None)for s in scores):raise ValueError("bad real game result")
        for k in (5,7):
            q=look[i,k];calls=q["decisions"]
            multi=full and (k==7 or same_context)
            turns=Counter(z["turn"]for z in calls)
            if (len(calls)!=q["calls"]or q["virtual_steps"]>(296 if multi else 174)*len(calls)
                or max(turns.values(),default=0)>(2 if multi else 1)or (turns[0]!=1 if multi else turns[0]!=0)):
                raise ValueError("unbounded search or missing natural mulligan witness")
            for x in ("calls","virtual_steps","changed","proof_edits","proofs","deep","leaves"):
                stats[f"{k}/{x}"]+=q[x]
            for z in calls:clock[k].append(z["batch_ms"])
        d=decks[l["deck"]];d["pairs"]+=1
        if None in scores:stats["unknown"]+=1;d["unknown"]+=1
        else:
            delta=scores[1]-scores[0]
            group=l["deck"],l["other"],l["first"];groups[group].append(delta)
            stats["resolved"]+=1;stats["net"]+=delta;stats["better"]+=delta>0;stats["worse"]+=delta<0
            stats["control"]+=scores[0];stats["candidate"]+=scores[1]
            d["net"]+=delta;d["control"]+=scores[0];d["candidate"]+=scores[1]
        pairs.append(dict(parent=i,deck=l["deck"],other=l["other"],first=l["first"],scores=scores,
                     mechanisms=[l["mechanism"],h["mechanism"]]))
    if stats["resolved"]+stats["unknown"]!=n:raise ValueError("missing pair")
    if not stats["5/calls"]or not stats["7/calls"] or (stats["5/leaves"]+stats["7/leaves"])!=c["live_leaves"]:
        raise ValueError("one side did not actually search")
    ci=None
    if groups:
        rng=np.random.default_rng(1700);u=np.zeros(2048)
        for s in groups.values():
            a=np.asarray(s);u+=a[rng.integers(len(a),size=(2048,len(a)))].sum(-1)
        ci=np.quantile(u/stats["resolved"],[.025,.975]).tolist()
    for name,indices in ((4,("ten","replacement","from20")),(8,("held_zero_two","spent_zero_after_two","from20")),
                         (12,("replacement","from20")),(13,("used_original","copied_later","spent_original"))):
        pp=[x for x in pairs if x["deck"]==name]
        for j in (0,1):
            for k in indices:
                decks[name][f"{j}/{k}"]=sum((z["mechanisms"][j]or{}).get(k,False)for z in pp if z["scores"][j]is not None)
    return dict(**stats,paired_ci95=ci,targets_by_deck={str(k):dict(v)for k,v in decks.items()},
                batch_query_ms={k:np.quantile(v,[.5,.95]).tolist()for k,v in clock.items()}),pairs

def main(out,dll):
    p=read(out/"plan.json");source=out.parent/"v9_campaign_90_feedback"
    if (out.resolve()!=out or p["experiment"]!="same-live-budget/1"or p["engine"]!=sha(dll) or p["starts"]!=392
        or p["base"]!=WEIGHTS or (out/"wave").exists()or not torch.cuda.is_available()):
        raise ValueError("wrong challenger plan")
    q=read(source/"outcome.json")
    ck=source/"model/v9.pt"
    if not q["resumable"]or sha(ck)!=p["candidate"]or q["checkpoint"]!=p["candidate"]:
        raise ValueError("stale candidate")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    m,_=load_checkpoint(ck,d);m.eval().requires_grad_(False)
    old=origin(out.parent,d).eval().requires_grad_(False)
    digest=weights_sha256(m)
    if digest!=q["model"]or m.options is not None:raise ValueError("changed live architecture")
    def state(a,**k):_save_json(out/"public.json",dict(phase=a,**k));print(a,k,flush=True)
    state("same search on both",starts=392)
    r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",m,d,mode="natural",split="val",
        seed=p["seed"],count=392,lanes=p["lanes"],workers=p["workers"],solver_budget=p["budget"],
        max_turn_span=0,k_schedule="1",opponent_model=old,record_natural_steps=False,runtime_look=True,
        runtime_parallel=True,runtime_compare=True,engine_lock=out/"runtime_v9.json",max_action_budget=12288)
    result,games=report(r,out/"wave",392,(digest,ACTOR));write(out/"pairs.json",games)
    result.update(checkpoint=sha(ck),candidate_model=digest,incumbent_model=ACTOR,
         seconds=r.elapsed_sec,engine=r.cost["total_engine_transitions"],
         sha={k:sha(out/k)for k in ("plan.json","runtime_v9.json","pairs.json","wave/isolated_arms.json",
                                      "wave/wave_accounting.json","wave/protocol.json","wave/models.json")})
    write(out/"outcome.json",result);state("done",resolved=result["resolved"],net=result["net"],
                                           interval=result["paired_ci95"])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    q=p.parse_args();main(q.out,q.dll)
