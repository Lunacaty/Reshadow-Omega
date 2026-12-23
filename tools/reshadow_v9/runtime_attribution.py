"""Post-flight attribution for the three actual live-play controllers.
This reads sealed evaluation results only. No fit and no game is replayed.
"""
from pathlib import Path
from collections import Counter,defaultdict
from .bridge_fit import read,sha

def analyze(root,receipt):
    if root.resolve()!=root or sha(root/"outcome.json")!=receipt:raise ValueError("source drift")
    z=read(root/"outcome.json")
    for k,h in z["sha"].items():
        p=root/k
        if not p.resolve().is_relative_to(root)or sha(p)!=h:raise ValueError("changed run")
    table={(t["parent"],t["role"]):t for t in read(root/"wave/wave_accounting.json")["runtime_search"]}
    pairs=read(root/"pairs.json")
    gains=defaultdict(Counter);details=[];stats=Counter();artifact=[]
    for x in pairs:
        i=x["parent"];c=x["scores"]
        if len(c)!=3:raise ValueError("missing control")
        solver,look=table[i,6],table[i,7]
        if solver["proof_edits"]==0 and c[0]!=c[1]:stats["unexpected_solver_divergence"]+=1
        if look["changed"]==0 and c[1]!=c[2]:stats["unexpected_search_divergence"]+=1
        ch=[d for d in look["decisions"]if d["options"][0]!=d["pick"]]
        if len(ch)!=look["changed"]:raise ValueError("bad chosen actions")
        if ch:
            delta=None if None in c[1:]else c[2]-c[1]
            first=ch[0]["turn"]
            n=gains["T2-4"if first<=4 else"T5-7"if first<=7 else"T8+"]
            n["games"]+=1;n["unresolved"]+=delta is None
            if delta is not None:n["net"]+=delta;n["better"]+=delta>0;n["worse"]+=delta<0
            if x["deck"]in (4,8,12,13) and delta:
                details.append(dict(parent=i,deck=x["deck"],scores=c,first_search_change=ch[0],
                                    latest_search_change=ch[-1]["turn"],witness=x["mechanisms"]))
        if x["deck"]==13:
            old=(x["mechanisms"][1]or{}).get("multi_choices",[])
            now=(x["mechanisms"][2]or{}).get("multi_choices",[])
            prior={(q["turn"],q["prefix"]):q for q in old}
            for b in now:
                a=prior.get((b["turn"],b["prefix"]))
                if a and a["selected"]!=b["selected"]:
                    artifact.append(dict(parent=i,turn=b["turn"],before=a["selected"],after=b["selected"],
                                         before_options=a["options"],after_options=b["options"],scores=c))
    return dict(determinism=dict(stats),first_change_buckets={k:dict(v)for k,v in gains.items()},
                target_deck_cases=details,exact_shared_prefix_fusion_changes=artifact)

if __name__=="__main__":
    import argparse,json
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--seal",required=True)
    p.add_argument("--out",type=Path);a=p.parse_args();z=analyze(a.source.resolve(),a.seal)
    if a.out:
        with a.out.open("x",encoding="utf8")as f:json.dump(z,f)
    print(json.dumps(dict(determinism=z["determinism"],first_change=z["first_change_buckets"],
                 target_cases=len(z["target_deck_cases"]),matched_fusion_changes=len(z["exact_shared_prefix_fusion_changes"]))))
