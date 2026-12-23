"""Learning corpus for object-bound programs. Pre-choice tensors are kept
separate from hindsight resource links, terminal outcomes and deck group.
No synthetic positions, opponent hand identity, or player records.
"""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,gzip,json,argparse
from .plan_witness import paths
GOALS=("conversion","copy-with-original","terminal-pressure","pool-transition")

def digest(p):
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()

def record(g,rows):
    chosen=g["arms"][1]
    entries={i:j for j,i in enumerate(k for k,r in enumerate(rows)if r["b"]["legal"]>1)}
    if len(entries)!=len(chosen["ids"]):raise ValueError("observation/tape mismatch")
    start=g["first"]
    if start<0:return []
    score=g["scores"]
    benefit=score[1]-score[0];keep=score[1]-score[2]
    corpus=[]
    for witness in paths(rows):
        # One plan starts where an object preparation/use really differs.
        # A legal direct hit at the end isn't evidence that every intervening
        # decision was part of a useful plan.
        concrete=[i for i in witness["steps"]if i in entries]
        linked=set(witness["steps"])
        if len(concrete)<3 or not any(entries[i]>=start and rows[i]["b"]["pick"]!=rows[i]["b"]["raw"]and
                                    rows[i]["b"]["why"]!="verified-solver" and i<witness["end"] for i in concrete):
            continue
        # Parent actions may make an object to keep and consume later;
        # a currently missing object MUST NOT be injected as an input
        # entity. Represent it by the witnessed source, if available.
        deltas=[]
        for hidden_start in sorted(linked):
            if hidden_start not in entries:continue
            obs=rows[hidden_start]["b"]
            turn=obs["turn"]
            pos=entries[hidden_start]
            if pos<start:continue
            effects=obs["hand"];owned={e:i for i,e in enumerate(effects[::3])}
            targets={};required=set()
            for src,end,uid,role,lag in witness["edges"]:
                if src<=hidden_start<=end and uid in owned:
                    required.add(owned[uid])
                    targets[owned[uid]]=1+["cast","host","material","retained-copy","active"].index(role)
            # 'material/reuse' consume or keep depend on current exact
            # holder, incarnation and valid menu, never card face alone.
            step=chosen["ids"][pos]
            assert all(0<=v<len(owned)for v in required)
            deltas.append(dict(step=step,local=pos,start=pos==start,action=obs["pick"],who=obs["src"],
                proof=obs["why"]=="verified-solver",assets=targets,hold=sorted(required),turn=turn))
        if len(deltas)<2 or not any(u["assets"]for u in deltas) or not any(u["turn"]>deltas[0]["turn"] for u in deltas):
            continue
        corpus.append(dict(goal=GOALS.index(witness["kind"])+1,first=start,track=deltas,span=witness["span"],
           rail=benefit,continuation=keep,arm=6,origin=g["parent"],quality="symbolic_teacher",
           linked_actions=len(witness["steps"])))
    # Cap overlapping equally documented programs in one real parent. Better
    # rewards don't determine which ties to retain; training can use negative.
    return sorted(corpus,key=lambda p:(-p["linked_actions"],-p["span"],p["goal"]))[:2]

def build(root,seal):
    if root.resolve()!=root or digest(root/"outcome.json")!=seal:raise ValueError("unsealed evidence")
    out=json.loads((root/"outcome.json").read_bytes())
    for rel in ("wave/protocol.json","wave/public_lines.jsonl.gz","episodes.json","episodes.v9.gz"):
        if digest(root/rel)!=out["sha"][rel]:raise ValueError("changed evidence")
    p=json.loads((root/"wave/protocol.json").read_bytes())
    if p["split"]!="train"or p["seed_domain"]!=0 or not p["episode_course"]or not p["route_slate"]or p.get("quote_horizon"):raise ValueError("wrong corpus or no first-only arm")
    groups={g["parent"]:g for g in json.loads((root/"episodes.json").read_bytes())}
    src=root/"wave/public_lines.jsonl.gz"
    output=[];seen=set();counts=Counter()
    with gzip.open(src,"rt",encoding="utf8")as r:
        for line in r:
            q=json.loads(line);i=q["parent"]
            if q["role"]!=6 or i not in groups:continue
            if i in seen:raise ValueError("double parent")
            seen.add(i);z=record(groups[i],q["rows"]);output.extend(z)
            for u in z:
                counts["programs"]+=1
                counts["persistent"]+=u["span"]>=2
                counts["goal_"+str(u["goal"])]+=1
                counts["pos"]+=u["rail"]>0
                counts["neg"]+=u["rail"]<0
                counts["renewal_only"]+=u["rail"]>0 and u["continuation"]>0
                counts["cont_wrong"]+=u["continuation"]<0
                counts["assets_seen"]+=sum(len(w["assets"])for w in u["track"])
    if seen!=set(groups):raise ValueError("incomplete trajectories")
    return dict(counts),output

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,required=True);ap.add_argument("--seal",required=True)
    ap.add_argument("--output",type=Path)
    a=ap.parse_args();st,rows=build(a.source.resolve(),a.seal)
    print(json.dumps(dict(counts=st,source=a.seal),indent=2))
    if a.output:
        with a.output.open("x",encoding="utf8")as t:json.dump(dict(stats=st,rows=rows),t,ensure_ascii=False)
