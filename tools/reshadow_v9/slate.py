"""Four naturally shuffled, train-only program starts per owner:
 5 unchanged, 6 AST preparation, 7 first AST change only, 8 ready uses.
Verified suffix search is held fixed, not selectively given to an arm.
The public, pre-choice menu packet and the retrospective trace are distinct.
"""
from collections import Counter,defaultdict
from pathlib import Path
import argparse,time,torch,json,gzip
from .episode_bank import Episodes
from .episode_course import ACTOR,WEIGHTS,origin
from .bridge_fit import write,read,sha,ROSTER
from .wave_client import run_v9_wave
from .train_v9 import _save_json
from . import resource_guard
ARMS=(5,6,7,8)

class Slate(Episodes):
    slate=True

def certify(out,bank,r,roster):
    n=r.cost["complete_prefix"];p=read(out/"wave/protocol.json")
    quote=bool(getattr(bank,"quote",False));wide=bool(getattr(bank,"horizon",False))
    isolated=bool(getattr(bank,"isolate",False))
    if bool(p.get("quote_isolate",False))!=isolated or isolated and not wide:raise ValueError("unpaired first-move ablation")
    if bool(p.get("quote_horizon",False))!=wide:raise ValueError("wrong depth study")
    if bool(p.get("route_quote",False))!=quote:raise ValueError("wrong outcome study")
    if (not bank.f.closed or r.samples or r.cost["fork_fallbacks"] or r.cost["scheduled_transitions"] or
          r.cost["uniform_transitions"] or p["count"]!=n or not p["route_slate"]or
          p["mode"]!="natural"or p["split"]!="train"or p["seed_domain"]!=0 or
          not p["episode_course"]or not p["full_program"]or p["shared_prefix_options"]or
          p["roster_sha256"]!=ROSTER or not p["solver_budget"]):raise ValueError("wrong contract")
    def table(ls):
        ret={(a["parent"],a["role"]):a for a in ls}
        if set(ret)!={(i,k)for i in range(n)for k in ARMS}or len(ret)!=len(ls):
            raise ValueError("missing sibling")
        return ret
    facts=table(r.cost["axis_rows"]);end=table(roster)
    ipc=table([dict(parent=a["parent_id"],role=a["arm_role"],score=a["score"]if a["score"] in (0,.5,1)else None)for a in r.finished])
    summary=Counter()
    for (_,a),x in facts.items():
        q=x.get("quote")
        if bool(q is not None)!=(quote and (a in (6,7) or isolated and a==8)):raise ValueError("unmatched quote arm")
        if q is None:continue
        split=isolated and a==6
        if bool(q.get('adaptive',False))!=(wide and (a==6 or isolated and a==7)):
            raise ValueError("crossed quote depth")
        if bool(q.get("isolate",False))!=split:raise ValueError("crossed credit terms")
        four=[y for y in q["instances"]if y.get("split")]
        if len(four)!=q.get("isolated",0) or four and not split:raise ValueError("unsupported quote isolation")
        matches=Counter(y["split"]for y in four)
        counts={"no-first-effect":"redundant","recoverable-without-plan":"recoverable",
                "requires-completion":"coupled","unrealized-joint":"coupled_rejected"}
        if sum(matches[m] for m in counts)!=q.get("isolated_complete",0):
            raise ValueError("bad ablation denominator")
        if any(matches[m]!=q.get(name,0)for m,name in counts.items()):raise ValueError("bad causal counts")
        for y in four:
            cells=[y.get(k)for k in ("old","choice_world","with_same_plan","without_next_plan")]
            if any(z is None or len(z)!=2 for z in cells):raise ValueError("missing fourth speculative arm")
            complete=all(x["done"]for z in cells for x in z)
            if complete!=(y["split"]!="unknown") or y["promote"]!=(y["split"] in
                     ("recoverable-without-plan","requires-completion")):
                raise ValueError("invalid credit receipt")
        if isolated:
            for k in ("isolated","isolated_complete",*counts.values()):summary[k]+=q.get(k,0)
        if not(0<=q["quotes"]==len(q["instances"])<=14 and
               q["accepted"]+q["rejected"]==q["quotes"] and
               sum(y["promote"]for y in q["instances"])==q["accepted"] and
               sum(y["paired"]for y in q["instances"])==q["covered"]):
            raise ValueError("bad quote meter")
        if (q.get('extended',0)!=q.get('extended_complete',0)+q.get('extension_unknown',0) or
            q.get('extended_complete',0)!=sum(x.get('extended',False)for x in q['instances'])):
            raise ValueError('bad depth accounting')
        summary['extended']+=q.get('extended',0)
        summary['extended_complete']+=q.get('extended_complete',0)
        summary['extension_unknown']+=q.get('extension_unknown',0)
        for ins in q["instances"]:
            if ins["original"]==ins["choice"] or ins["promote"] and (
               ins["hazard"] or not ins["paired"]):raise ValueError("unsupported vote")
        for k,m in (("queries","quotes"),("covered","covered"),("accepted","accepted"),("rejected","rejected"),
                    ("witnessed","progress"),("deferred","budget_declined")):summary["quote_"+k]+=q[m]
    idx=defaultdict(list);found=set();trace={}
    for i,(pid,k,*_)in enumerate(bank.index):idx[pid,abs(k)].append(i)
    with gzip.open(out/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as f:
        for line in f:
            z=json.loads(line);pid=z["parent"];a=z["role"];key=pid,a
            x=facts[key];rows=z["rows"];frames=idx[key]
            if key in found or not(x["solver"]and not x["pressure"]and x["axis"]==(a!=5)and
                     x["mull"]==1 and x["subsets"]==x["eligible"]==0 and rows[0]["b"]["move"]=="Mulligan" and
                     x["asked"]==len(frames)and x["forced"]+len(frames)==len(rows) and
                     ipc[key]["score"]==end[key]["score"] and end[key]["matchup"]=="train"):
                raise ValueError("uncertified actor")
            tags=[];edits=[];seen=[]
            for j,(k,b)in enumerate(zip(frames,(x["b"]for x in rows if x["b"]["legal"]>1),strict=True)):
                proof=b["why"]=="verified-solver"
                if bank.index[k][:6]!=(pid,(-a if proof else a),b["turn"],b["raw"],b["pick"],b["legal"]):
                    raise ValueError("misaligned tape")
                if b["raw"]!=b["pick"]:
                    seen.append(j)
                    if not proof:edits.append(j)
                tags.append(b["why"])
            if ((a==5 and edits)or(a==7 and not wide and len(edits)>1) or len(seen)!=x["edits"]or
                (edits[0]if edits else -1)!=x["initial_change"]):
                raise ValueError("foreign correction")
            trace[key]=dict(ids=frames,basis=tags,edits=edits)
            found.add(key)
    if set(idx)!=set(facts)or found!=set(idx):raise ValueError("incomplete trace")
    stat=Counter(quarantined=0,unresolved=0,edited=0,repeated=0);tags=Counter();rows=[]
    for i in range(n):
        if len({(a["opening_sha256"],a["deck"],a["other"],a["first"])for a in (end[i,j]for j in ARMS)})!=1:
            raise ValueError("not paired")
        def compare(a,b):
            l,r=idx[i,a],idx[i,b]
            for j,(ia,ib)in enumerate(zip(l,r)):
                x,y=bank.index[ia],bank.index[ib]
                if x[-1]!=y[-1] or x[2:4]!=y[2:4]or x[5]!=y[5]:
                    return -2 # quarantine: differing menu or base score argmax
                if x[4]!=y[4]:return j
            return -1 if len(l)==len(r) and end[i,a]["score"]==end[i,b]["score"]else -2
        changes={(a,b):compare(a,b)for a in ARMS for b in ARMS if a<b}
        first=changes[5,6];f=trace[i,6];one=trace[i,7];ready=trace[i,8]
        invalid_common=first!=changes[5,7]or f["edits"][:1]!=one["edits"] or (
                 first>=0 and (changes[6,7]!=-1 and changes[6,7]<=first))
        if (-2 in changes.values() or (f["edits"][0] if f["edits"]else -1)!=first or
            (not wide and invalid_common)):

            stat["quarantined"]+=1;continue
        scores=[end[i,a]["score"]for a in ARMS]
        if None in scores:stat["unresolved"]+=1;continue
        base,full,single,immediate=scores
        t=[bank.index[f["ids"][j]][2]for j in f["edits"]]
        changed=bool(t);continued=len(t)>=2;cross=changed and t[0]<t[-1]
        for label,x,y in (("program",full,base),("initial",single,base),("continuation",full,single),
                          ("immediate",immediate,base),("over_ready",full,immediate)):
            label=("ungated" if label=="immediate" else "versus_ungated" if label=="over_ready" else label)if quote else label
            if isolated:label={"initial":"adaptive","continuation":"versus_adaptive","ungated":"short","versus_ungated":"versus_short"}.get(label,label)
            elif wide:label={"initial":"short","continuation":"versus_short"}.get(label,label)
            stat[label+"_better"]+=x>y;stat[label+"_worse"]+=x<y
            stat[label+"_net"]+=x-y
        stat["resolved"]+=1;stat["edited"]+=changed;stat["repeated"]+=continued
        stat["cross"]+=cross;stat["late"]+=cross and t[-1]-t[0]>=2
        stat["five"]+=cross and len(t)>=5
        stat[("long_only_save"if wide else"delayed_save")]+=cross and full>base>=single
        stat[("long_only_loss"if wide else"delayed_loss")]+=cross and full<base<=single
        stat["distinct_choices"]+=len({bank.index[trace[i,k]["ids"][first]][4]for k in (5,6,8)})>=3 if first>=0 and (changes[5,8]==-1 or changes[5,8]>=first) else 0
        if changed:tags[f["basis"][first]]+=1
        rows.append(dict(parent=i,deck=end[i,5]["deck"],opponent=end[i,5]["other"],
                         scores=scores,first=first,arms=[trace[i,k]for k in ARMS]))
    if stat["resolved"]+stat["quarantined"]+stat["unresolved"]!=n:raise ValueError("lost parent")
    return rows,{**stat,**summary},dict(tags)

def main(out,dll):
    pl=read(out/"plan.json")
    if (out.resolve()!=out or sha(dll)!=pl["engine"]or pl["intervention"] not in ("slate/1","quote/1","horizon/1","isolate/1")or
        pl["starts"]%272 or pl["starts"]<=0 or (out/"wave").exists()or pl["budget"]<=0 or pl["source"]!=WEIGHTS):
        raise ValueError("bad slate")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    net=origin(out.parent,dev).eval().requires_grad_(False)
    write(out/"public.json",dict(phase="route-slate",parents=pl["starts"],arms=4))
    print("common suffix; actual matched arms; " + pl["intervention"],pl,flush=True)
    with Slate(out)as bank:
        bank.horizon=pl["intervention"] in ("horizon/1","isolate/1")
        bank.isolate=pl["intervention"]=="isolate/1"
        bank.quote=pl["intervention"]!="slate/1"
        r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",net,dev,mode="natural",split="train",
                 opponent_model=net,record_natural_steps=False,playbook_sink=bank,
                 lanes=pl["lanes"],workers=pl["workers"],count=pl["starts"],seed=pl["seed"],
                 solver_budget=pl["budget"],max_turn_span=0,k_schedule="1",version_tag=3,
                 amp_bf16=False,max_action_budget=12288,engine_lock=out/"runtime_v9.json")
    if set(read(out/"wave/models.json")["weights"].values())!={ACTOR}:raise ValueError("model changed")
    groups,stats,tags=certify(out,bank,r,read(out/"wave/isolated_arms.json")["rows"])
    write(out/"episodes.json",groups)
    result=dict(version=1,parents=pl["starts"],rows=len(bank.index),actor=ACTOR,stats=stats,motives=tags,
        source=WEIGHTS,network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
        sha={s:sha(out/s)for s in ("plan.json","episodes.json","episodes.v9.gz","wave/protocol.json","wave/models.json",
                         "wave/public_lines.jsonl.gz","wave/profiles.json","wave/wave_accounting.json","wave/isolated_arms.json")})
    write(out/"outcome.json",result)
    _save_json(out/"public.json",dict(phase="done",stats=stats));print(stats,tags,flush=True)
if __name__=="__main__":
    z=argparse.ArgumentParser();z.add_argument("--out",type=Path,required=True)
    z.add_argument("--dll",type=Path,required=True);o=z.parse_args();main(o.out,o.dll)
