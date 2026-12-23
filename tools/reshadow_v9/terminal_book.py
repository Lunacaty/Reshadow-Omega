"""Exact end-of-turn legal solution corpus from existing, sealed self-play.

Whole starts, never same-root siblings, determine the split. Counterpart
actions known to win this turn are jointly positive, instead of demanding
one arbitrary ordering. No game is replayed or evaluated here.
"""
from collections import defaultdict,Counter
from pathlib import Path
import gzip,hashlib,json
from .bridge_fit import ROSTER
from .episode_bank import frames,COLUMNS
from .episode_course import ACTOR

BANKS={
 "79_slate":"551dd7959a66660110c225d0d1830af754244141f69c1364b5b5eac7afa0e5c2",
 "81_quote":"31fcdde03b05a6b490115212353fd71f40d6fa5af0ea1a13bc532eb1dccc40c9",
 "85_horizon":"6482c12e59dbe89051dba7265a35462390a1c587f669df4ffccb74a65e7ec44e",
 "86_isolate":"4e2626abefe1689eaad0ddd1c694d734e9dae16fbd613d86feb293ff3caa7c06",
}
def sha(p):
    with p.open("rb")as f:return hashlib.file_digest(f,"sha256").hexdigest()

def digest_menu(s):
    h=hashlib.sha256()
    for k in COLUMNS[:-1]:
        a=getattr(s,k)
        h.update(repr(a.shape).encode());h.update(a.tobytes(order="C"))
    return h.digest()

def _seat_windows(rows,score):
    if score!=1 or not rows or rows[-1]["foe"]>0:return []
    turn=rows[-1]["b"]["turn"]
    if turn<=0:return []
    chosen=[r for r in rows if r["b"]["legal"]>1]
    # Score 1 and opponent observed dead are not used alone: an exact
    # solver must witness the branch on the same turn.
    if not any(r["b"]["why"]=="verified-solver"and r["b"]["turn"]==turn for r in chosen):return []
    return [(i,r["b"])for i,r in enumerate(chosen)if r["b"]["turn"]==turn]

def build(root,key,*,anchors_per_seat=3):
    d=json.loads((root/"outcome.json").read_bytes())
    if sha(root/"outcome.json")!=key or d["actor"]!=ACTOR:raise ValueError("unsealed old endings")
    for k in ("episodes.json","episodes.v9.gz","wave/public_lines.jsonl.gz","wave/protocol.json","wave/isolated_arms.json"):
        p=root/k
        if p.resolve()!=p or sha(p)!=d["sha"][k]:raise ValueError("source drift")
    p=json.loads((root/"wave/protocol.json").read_bytes())
    if p["split"]!="train"or p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or not p["route_slate"]:
        raise ValueError("not natural training only")
    outcome={z["parent"]:z for z in json.loads((root/"episodes.json").read_bytes())}
    cover={}
    for q in json.loads((root/"wave/isolated_arms.json").read_bytes())["rows"]:
        i=q["parent"];v=(q["opening_sha256"],q["deck"])
        if i in cover and cover[i]!=v:raise ValueError("unmatched start")
        cover[i]=v
    needed={};base={};seen=set()
    with gzip.open(root/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as f:
        for l in f:
            r=json.loads(l);i=r["parent"];k=r["role"]
            if i not in outcome:continue
            if k not in (5,6,7,8)or (i,k)in seen:raise ValueError("foreign actor trace")
            seen.add((i,k));g=outcome[i];idx=g["arms"][k-5]["ids"]
            if len(idx)!=sum(v["b"]["legal"]>1 for v in r["rows"]):raise ValueError("misaligned ending")
            frozen=_seat_windows(r["rows"],g["scores"][k-5])
            proof=[(j,b)for j,b in frozen if b["why"]=="verified-solver"]
            if proof:
                at=proof[0][0];ending=[(j,b)for j,b in frozen if j>=at]
                place={j:t for t,(j,b) in enumerate(ending)}
                for j,b in ending:
                    needed[idx[j]]=(i,k,j,b,b["why"]=="verified-solver",len(ending)-place[j])
            if k==5:
                safe=[idx[l]for l in range(max(0,len(idx)-2))if idx[l]not in needed]
                if safe:
                    pick=list(range(i%3,len(safe),max(1,len(safe)//anchors_per_seat)))[:anchors_per_seat]
                    for j in pick:base[safe[j]]=i
    if seen!={(i,k)for i in outcome for k in (5,6,7,8)}:raise ValueError("missing sibling")
    menus={};normal={};actual=set()
    for s in frames(root/"episodes.v9.gz"):
        if s.step in base:
            if s.parent_id!=base[s.step]or s.arm_role!=5 or s.proof or s.a!=s.b:continue
            # Ordinary held menus aren't taken from proof-suffix alternatives.
            normal[s.step]=s
        if s.step not in needed:continue
        i,k,j,b,q,depth=needed[s.step];actual.add(s.step)
        if [s.parent_id,s.arm_role,s.turn,s.a,s.b,len(s.legal)]!=[i,k,b["turn"],b["pick"],b["raw"],b["legal"]]:
            raise ValueError("different public action")
        mk=i,digest_menu(s)
        m=menus.setdefault(mk,dict(sample=s,positives=set(),certified=False,rank=depth))
        m["positives"].add(s.a);m["certified"]|=q;m["rank"]=min(m["rank"],depth)
    if actual!=set(needed):raise ValueError("corrupted frame index")
    train=[];val=[];anchors=[];guard=[];counter=Counter()
    def held(i):
        return int(cover[i][0][:12],16)%7==0
    for (i,_),m in menus.items():
        if not m["certified"]:continue
        s=m["sample"];s.wins=tuple(sorted(m["positives"]));s.rank=m["rank"]
        if s.b in s.wins:
            counter["base_already_solves"]+=1
            continue
        counter["strict"]+=1;counter["multi_positive"]+=len(s.wins)>1;counter["late_two"]+=s.rank<=2
        (val if held(i)else train).append(s)
    for s in normal.values():
        s.wins=();s.rank=0
        (guard if held(s.parent_id)else anchors).append(s)
    return train,val,anchors,guard,p,dict(counter)

def selftest():
    q=lambda turn,n,why,foe:dict(b=dict(turn=turn,legal=n,why=why),foe=foe)
    rows=[q(2,2,"actor",20),q(3,4,"verified-solver",5),q(3,2,"actor",0)]
    assert [j for j,_ in _seat_windows(rows,1)]==[1,2]
    assert not _seat_windows(rows,0) and not _seat_windows(rows[:-1],1)
    rows[1]=q(3,4,"actor",5)
    assert not _seat_windows(rows,1)
    print("exact natural terminal witness contract OK",flush=True)

if __name__=="__main__":selftest()
