"""A resource acquires its retrospective role from what actually happened
while it was visible in its owner's hand. No role is based on name, card ID,
deck, scripted resource cost or guessed payoff. The inference module has no
import of this file. Role 0 is unassigned, NOT a command to keep the object.
"""
import numpy as np
from collections import Counter
from .stock_plan import H,K,W
import hashlib,gzip,json
from .bridge_fit import sha,read,ROSTER
from .episode_bank import frames
from .episode_course import ACTOR,WEIGHTS
from .option_segments import FIT,segment
LATE="71605e11d1f7d85e923014547fe494c232d08b4b4b5f0d29f7b92915ff49af08"

def inventory(raw):
    hand={u:i for u,i,c in zip(*[iter(raw)]*3)}
    if len(hand)*3!=len(raw)or len(hand)>H:raise ValueError("hand layout")
    return hand

def annotate(rows):
    """Track consumption, payment, upgrade and a selected, copied original.
    NOW means anywhere this turn, not necessarily the next legal action.
    No assignment survives a hand departure or a replacement epoch boundary.
    """
    future={};result={}
    for i in range(len(rows)-1,-1,-1):
        r=rows[i];b=r["b"];t=b["turn"]
        hand=inventory(b["hand"]);after=inventory(r["next"])
        action=b["move"];source=b["src"]
        prev=set(b["field"][::4]);created={c for u,c,_,_ in zip(*[iter(r["field"])]*4) if u not in prev}
        linked={}
        for u,c in hand.items():
            key=(u,c,b["epoch"])
            if t==0:continue
            if u==source and action=="PlayCard" and u not in after:
                linked[key]=(t,1)
            elif action=="FuseCards" and u in (b["mats"]or ())and u not in after:
                linked[key]=(t,3)
            elif action=="FuseCards" and source==u and (u not in after or after[u]!=c):
                linked[key]=(t,5)
            elif (action=="SelectTarget"and u in (b["choice"]or ())and after.get(u)==c and c in created):
                linked[key]=(t,7)
            elif after.get(u)==c and key in future:linked[key]=future[key]
        future=linked
        if b["legal"]<=1:continue
        z=np.zeros(H,dtype=np.int64)
        for j,(u,c)in enumerate(hand.items()):
            if (u,c,b["epoch"])in linked:
                when,kind=linked[u,c,b["epoch"]]
                z[j]=kind+int(when>t)
        result[i]=(tuple(hand),z)
    return result

def partition(p):
    # Frozen split over whole roots; both histories stay together.
    return hashlib.sha256(f"stock/1::{p}".encode()).digest()
HELD=frozenset(sorted(range(544),key=partition)[:136])

def readbank(src,signature,side):
    if (signature not in (FIT,LATE)or sha(src/"outcome.json")!=signature or src.resolve()!=src or
            side not in ("fit","probe") or signature==FIT and side!="fit"):raise ValueError("unauthorized input")
    q=read(src/"outcome.json");proto=read(src/"wave/protocol.json")
    if not(proto["full_program"]and proto["episode_course"]and proto["mode"]=="natural" and
       proto["split"]=="train"and proto["seed_domain"]==0 and proto["roster_sha256"]==ROSTER and
       not proto["guarded_sources"]and bool(proto.get("shared_prefix_options",False))==(signature==LATE)
       and q["actor"]==ACTOR and q["source"]==WEIGHTS and q["parents"]==proto["count"]==544):
        raise ValueError("not a training bank")
    for file in ("episodes.v9.gz","episodes.json","wave/public_lines.jsonl.gz","wave/protocol.json","wave/models.json"):
        if sha(src/file)!=q["sha"][file]:raise ValueError("bad frame digest")
    for file,key in (("rule_tree.json","rule_tree_sha256"),("rule_graph.json","graph_sha256")):
        if sha(src/"wave"/file).upper()!=proto[key]:raise ValueError("different rules")
    def allowed(p):return signature==FIT or (p in HELD)==(side=="probe")
    groups=read(src/"episodes.json")
    chosen={g["parent"]:g for g in groups if allowed(g["parent"])}
    if len(chosen)!=(544 if signature==FIT else 136 if side=="probe"else 408):
        raise ValueError("split mismatch")
    tape={s.step:s for s in frames(src/"episodes.v9.gz")if allowed(s.parent_id)}
    seen=set()
    with gzip.open(src/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as stream:
        for line in stream:
            z=json.loads(line);p=z["parent"];a=z["role"]
            if p not in chosen:continue
            rows=z["rows"];trace=annotate(rows);j=0
            slots=chosen[p]["flat"if a==5 else"guided"]
            mapped=dict(zip(sorted(trace),slots,strict=True))
            for positions,_,links,_ in segment(rows):
                j+=1
                for i in positions:
                    step=mapped[i];s=tape[step];b=rows[i]["b"];uid,y=trace[i]
                    if (step in seen or(s.parent_id,s.arm_role,s.turn,s.a)!=(p,a,b["turn"],b["pick"])
                        or round(9*s.global_vec[11])!=len(uid)or
                        not np.all(s.entity[:len(uid),0]==1) or not np.all(s.entity[:len(uid),7]==1)):
                        raise ValueError(f"asset-to-frame binding failed {p}:{a}:{i}: {s.turn}/{b['turn']} {s.a}/{b['pick']} {round(9*s.global_vec[11])}/{len(uid)}")
                    if b["move"]in ("PlayCard","FuseCards")and b["src"]in uid and s.subject[s.a]!=uid.index(b["src"]):
                        raise ValueError("misaddressed subject")
                    if b["move"]=="FuseCards":
                        ms=s.material_idx[s.material_ptr[s.a]:s.material_ptr[s.a+1]]
                        if set(ms)!=set(uid.index(u)for u in b["mats"]):raise ValueError("misaddressed material")
                    s.label=y;s.part=j;s.linked=bool(links);s.past=np.zeros((H,W),np.float32)
                    seen.add(step)
    if len(seen)!=len(tape):raise ValueError("missing frames")
    paths=[]
    for p,g in chosen.items():
        q={name:[tape[i]for i in g[name]]for name in ("flat","guided")}
        paths.append(dict(**q,first=g["first"],same=g["same_inputs"],p=p,
                     bank=signature,side=side,old=g["old"],new=g["new"]))
    return paths,proto

def targets(paths):
    # Worker: both actually visited completions at a common fork, including
    # the losing one *conditioned on its different intention*. Manager:
    # only the strictly winning plan gets positive paired supervision.
    items=[];tally=Counter();label=Counter()
    for g in paths:
        if g["side"]!="fit"or(g["bank"]==LATE and g["p"]in HELD):raise ValueError("held parent")
        k=g["first"]
        if k<0 or not g["same"]or None in (g["old"],g["new"]):continue
        tally["pairs"]+=1
        l=g["flat"][k];r=g["guided"][k]
        diff=not np.array_equal(l.label,r.label)and l.turn>0
        tally["addressable"]+=int(diff)
        tally["decisive"]+=int(diff and g["old"]!=g["new"])
        for path,alt,score,ref in ((g["flat"],r,g["old"],g["new"]),(g["guided"],l,g["new"],g["old"])):
            for j,s in enumerate(path):
                if not s.turn or j<k:continue
                contrast=j==k and diff
                # Exact raw continuations are numerous. Take later unchanged
                # anchors only if linked or as a deterministic stratified sample.
                if not contrast and s.a==s.b and not (s.linked and score>ref) and (j-k)%5:continue
                if not contrast and score<=ref and s.a==s.b and (j-k)%10:continue
                s.contrast=contrast;s.other=alt.a if contrast else s.a
                s.counter=alt.label if contrast else s.label
                s.control=float(score>ref)
                s.anchor=1. if score<=ref else .5
                s.focus=3. if contrast else 1. if s.a!=s.b else .45
                # Unresolved outcomes never provide reward labels. A worker
                # demonstration is about how, not which path wins.
                s.demo=1. if contrast or score>ref else .55 if score==ref and score==1 else .18
                items.append(s);label.update(s.label[:round(9*s.global_vec[11])].tolist())
    if not tally["addressable"] or not tally["decisive"]:raise ValueError("no informative crossovers")
    return items,dict(**tally,menus=len(items),roles=[label[i] for i in range(K)])
