"""Train-only backward curriculum inventory from actual natural histories.

Numbers are only eligibility metadata, never simulated outcome labels or
policy features. A reset must still be reconstructed by the engine and
verified on unseen tails and rival replies; this file cannot initiate one.
"""
from collections import Counter,defaultdict
from pathlib import Path
import argparse,gzip,hashlib,json
from .bridge_fit import ROSTER,sha

SCHEMA="backward-natural-root-inventory/1"

def _json(p):return json.loads(p.read_text(encoding="utf-8-sig"))

def hand(v):return {a:(b,c)for a,b,c in zip(v[::3],v[1::3],v[2::3],strict=True)}

def phases(tape):
    changes=defaultdict(Counter)
    first={};pre={};hits=defaultdict(int)
    for i,e in enumerate(tape):
        x=e["b"];turn=x["turn"]
        if turn<=0:continue
        first.setdefault(turn,(i,x["legal"],x["move"]))
        now,after=hand(x["hand"]),hand(e["next"])
        pre.setdefault(turn,x["foe"])
        hits[turn]+=max(0,x["foe"]-e["foe"])
        if e["epoch"]!=x["epoch"]:changes[turn]["replace"]+=1
        for a,(face,fee)in after.items():
            if a not in now:
                if fee==0:changes[turn]["new_zero_resource"]+=1
                continue
            f,c=now[a]
            if f!=face:changes[turn]["transform"]+=1
            elif c>fee:changes[turn]["discount"]+=1
        if x["move"]=="FuseCards":changes[turn]["fuse"]+=1
    return first,hits,pre,changes

def eligible_origins(job):
    d=job/"corpus"
    p=_json(d/"wave/protocol.json");m=_json(job/"receipt.json")
    if (p["split"]!="train"or p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or
        not p["runtime_symmetric"]or not m["real_terminal_wdl"] or not m["both_seats_same_model"]):
        raise ValueError("never reset from any evaluation or one-sided ancestry")
    for n in ("wave/isolated_arms.json","wave/public_lines.jsonl.gz"):
        if m["sha"][n]!=sha(d/n):raise ValueError("editable proof is not a source")
    g={int(x["parent"]):x for x in _json(d/"wave/isolated_arms.json")["rows"]}
    seen=set()
    yield m,g,None
    with gzip.open(d/"wave/public_lines.jsonl.gz","rt",encoding="utf-8")as f:
        for s in f:
            x=json.loads(s);k=x["parent"],x["seat"]
            if k in seen or k[1]not in (0,1)or x["role"]!=7 or k[0]not in g:
                raise ValueError("forged source path")
            seen.add(k)
            yield m,g,x
    if len(seen)!=2*len(g):raise ValueError("incomplete two-seat archive")

def inventory(jobs):
    exits=[];near=[];seen_games=set()
    for j in jobs:
        for rec,idx,tape in eligible_origins(j):
            if tape is None:
                opens={x["opening_sha256"] for x in idx.values()}
                if opens&seen_games or len(opens)!=len(idx):raise ValueError("reused synthetic opening")
                seen_games.update(opens)
                continue
            parent,seat=tape["parent"],tape["seat"]
            g=idx[parent];v=g["score"]
            if v is None or not tape["rows"]:continue
            won=(v==1 if seat==0 else v==0)
            deck=g["deck"if not seat else"other"]
            a,h,pre,changes=phases(tape["rows"])
            if not a:continue
            # We rank observed late payoff windows, not card IDs, and don't
            # conflate source wins with future wins from a restored root.
            high=max(h,key=lambda t:(h[t],t))
            late=h[high]>=7 and high>=4
            if not late or max(a)-high>2:continue
            k=Counter()
            for t in range(max(1,high-3),high+1):k.update(changes[t])
            family=tuple(sorted(h for h,v in k.items()if v))
            if not family:continue
            steps=[]
            for before in range(4):
                t=high-before
                # If there is no naturally recorded stage in this game, do not
                # invent a hand, back-date an action or warp an earlier turn.
                if t not in a:break
                ix,n,move=a[t]
                steps.append(dict(own_turn=t,owner_tape_ordinal=ix,legal_count=n,kind=move))
            if len(steps)<2:continue
            name=j.parent.name if j.name.startswith("resumed-instance-")else j.name
            out=dict(source=name,parent=parent,seat=seat,opening=g["opening_sha256"],deck=deck,
                     source_receipt=sha(j/"receipt.json"),won=won,observed_payoff_turn=high,
                     visible_hp_prior_to_payoff=pre[high],observed_damage_sum=h[high],family=family,anchors=steps)
            (exits if won else near).append(out)
    # Cap synthetic seeds per deck and condition class to limit memorization.
    def balanced(q):
        groups=defaultdict(list)
        for x in q:groups[x["deck"],x["family"]].append(x)
        for v in groups.values():
            v.sort(key=lambda x:hashlib.sha256((SCHEMA+x["opening"]+str(x["seat"])).encode()).hexdigest())
        return [x for k in sorted(groups)for x in groups[k][:4]]
    wins,neg=balanced(exits),balanced(near)
    return dict(version=SCHEMA,natural_origins=len(seen_games),train_only=True,not_learner_input=True,
                unverified_resets=True,stats=dict(raw_win=len(exits),kept_win=len(wins),raw_near_loss=len(near),kept_near_loss=len(neg),
                win_by_deck=dict(Counter(x["deck"]for x in wins)),loss_by_deck=dict(Counter(x["deck"]for x in neg))),
                candidate_anchors=wins,near_miss_anchors=neg)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--datasets",type=Path,nargs="+",required=True)
    p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    r=inventory(a.datasets)
    with a.out.open("x",encoding="utf-8")as f:json.dump(r,f,ensure_ascii=False,separators=(",",":"))
    print(json.dumps(r["stats"],ensure_ascii=False))
