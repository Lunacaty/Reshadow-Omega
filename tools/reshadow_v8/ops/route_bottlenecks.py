"""Postgame attribution of missed opportunities in a sealed paired trial.

No actor imports this file. Only count physical choices seen in a recorded
game. An opportunity does not imply a winning solution exists. Correlated
effects of a different prior action are not single-decision causal effects.
"""
import argparse,gzip,io,json,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import numpy as np
from paired_route_report import load_trial
from skill_witness import FORMS,ROACH,REPLACE,REFILL,VERDICT


def track(deck,seq,seat,reviews,won):
    """For each case track entry, fork coverage, expiry and actual finish."""
    points={p["turn"]:p for p in reviews}
    seen={};rows=[];stock={};timeline=defaultdict(list)
    for event in seq:
        x=event.get("stamp")
        if x and x["seat"]==seat:timeline[x["turn"]].append((x,event))

    def enter(kind,turn):
        v=points.get(turn,{})
        r=dict(kind=kind,turn=turn,queried=turn in points,vote=v.get("program",-1),
            prior_votes=sum(p["turn"]<turn for p in reviews),
            same_turn_query_step=v.get("step"),prior_change=any(p["turn"]<turn and p["accept"] for p in reviews))
        rows.append(r)
        return r
    for t,turn in sorted(timeline.items()):
        start=turn[0][0]
        hp=start["start_enemy"]
        end=turn[-1][1]
        lethal=won and end["terminal"] and end["after"]<=0
        damage=sum(max(0,x["hp"]-max(0,v["after"])) for x,v in turn if x.get("card")==ROACH
                   and x["kind"]=="Attack" and x.get("target_zone")=="Leader")
        order=[]
        for x,v in turn:
            cards={i:c for i,c,cost in x["hand"]}
            playable=set(x["playable"])
            for i in list(stock):
                if cards.get(i)!=stock[i][0]:del stock[i]
            src=x.get("src")
            if x["kind"]=="PlayCard":order.append(x.get("card"))
            if deck==8:
                for i in set(x["zero"])&playable:
                    if i not in stock:
                        r=enter("zero",t)
                        r.update(entity=i,step=x["step"],partner=ROACH in cards.values())
                        stock[i]=(cards[i],r)
                for i,(_,r) in stock.items():
                    if ROACH in cards.values():r["partner"]=True
            if deck in (8,13):
                for i,(_,r) in list(stock.items()):
                    if i in playable:
                        r.setdefault("affordable",t)
                        if x["kind"]=="EndTurn":
                            r.setdefault("deferred",t)
                            if deck==8 and ROACH in cards.values():r["partner_at_delay"]=True
                    played=x["kind"]=="PlayCard" and src==i
                    recycled=i in (x.get("mats") or [])
                    if played or recycled:
                        r.update(spent=t,use="play" if played else "material",
                            waited=t-r.get("deferred",t),start_life=hp,lethal=lethal,partner_hit=damage if deck==8 else 0)
                        del stock[i]
            if deck==13 and x["kind"]=="FuseCards":
                product=v.get("product")
                if product in FORMS and product!=cards.get(src):
                    r=enter("product",t)
                    r.update(product=FORMS[product],entity=src,step=x["step"],
                        options=sorted(FORMS[c] for c in (x.get("forecast") or []) if c in FORMS),
                        enemy_board=sum(f[2]==0 for f in x["position"]["field"]))
                    stock[src]=(product,r)
            if deck==12 and start["pp"]==10 and REPLACE in cards.values() and REFILL in cards.values():
                if t not in seen:
                    r=enter("sequence",t)
                    r.update(step=x["step"],start_life=hp,lethal=lethal,ready=False)
                    seen[t]=r
                seen[t]["ready"]|=any(cards[i]==REPLACE for i in playable if i in cards)
        if t in seen:
            r=seen[t]
            replaced=REPLACE in order
            after=order[order.index(REPLACE)+1:] if replaced else []
            r.update(replace=replaced,chain=REFILL in after,
                     verdict=REFILL in after and VERDICT in after[after.index(REFILL)+1:])
    return rows


def stats(rows,renew):
    counts=Counter()
    for game,opps in groupby(rows,lambda r:r["game"]):
        seq=list(opps);r=seq[0]
        counts.update(["observed"])
        states=dict(consulted=lambda x:x["queried"],prior_change=lambda x:x["prior_change"],
                    past_three=lambda x:x["prior_votes"]>=3,
                    exhausted=lambda x:not renew and x["prior_votes"]>=3)
        if r["kind"] in ("product","zero"):
            states.update(affordable=lambda x:"affordable" in x,delayed=lambda x:"deferred" in x,
                 later_play=lambda x:x.get("waited",0)>0 and x["use"]=="play",
                 later_material=lambda x:x.get("waited",0)>0 and x["use"]=="material",
                 wait_two=lambda x:x.get("waited",0)>=2)
        if r["kind"]=="zero":
            states.update(together=lambda x:x["partner"],
                 together_at_delay=lambda x:x.get("partner_at_delay",False),
                 joint_release=lambda x:x.get("waited",0)>0 and x["partner_hit"]>0 and x["use"]=="play",
                 full=lambda x:x.get("waited",0)>=2 and x["use"]=="play" and x["partner_hit"]>0
                    and x["start_life"]>=20 and x["lethal"])
        if r["kind"]=="sequence":
            states.update(ready=lambda x:x["ready"],replace=lambda x:x["replace"],
                          chain=lambda x:x["chain"],chain_win=lambda x:x["chain"] and x["lethal"],
                          full=lambda x:x["chain"] and x["lethal"] and x["start_life"]>=20)
        for name,match in states.items():
            if any(map(match,seq)):
                counts[name]+=1
                if r["score"]!=r["other"]:counts[name+("_better" if r["score"]>r["other"] else "_worse")]+=1
    return counts


def audit(src):
    name,get=load_trial(src)
    summary=json.loads(get("summary.json"));protocol=json.loads(get("protocol.json"))
    if protocol["split"] not in ("train","evaluation only") or not protocol.get("route"):
        raise ValueError("only completed program comparisons")
    def verified(path,checksum):
        data=get(path)
        if hashlib.sha256(data).hexdigest()!=checksum:raise ValueError(path)
        return data
    a=json.loads(verified("assignment.json",protocol["assignment"]))
    g={v["id"]:v for v in map(json.loads,verified("arena/games.jsonl",summary["receipt"]).splitlines())}
    with np.load(io.BytesIO(verified("moves.npz",summary["trace"])),allow_pickle=False) as f:
        d=f["draw"].reshape(-1,2,3)
        same=(d[:,0]==d[:,1]).all(1)&(d[:,:,0]>=0).all(1)
    complete={i for i,ok in enumerate(same) if ok and g[i*2]["known"] and g[i*2+1]["known"]}
    if len(complete)!=summary["complete"]:raise ValueError("alignment")
    def key(v):
        if "game" in v:return v["game"]
        x=v["stamp"]
        return 2*x["i"]+x["lseat"]
    output=defaultdict(list);den=Counter();seen=set()
    with gzip.open(io.BytesIO(get("arena/private_steps.jsonl.gz"))) as f:
        for j,seq in groupby(map(json.loads,f),key):
            if j in seen:raise ValueError("duplicate trail")
            seen.add(j)
            i=j//2
            if i not in complete:continue
            seat=a["seat"][i];deck=g[j]["deck"+str(seat)]
            if deck not in (8,12,13):continue
            branch="active" if j==a["active"][i] else "base"
            group=branch+"/"+str(deck);den[group]+=1
            def result(k):
                w=g[k]["winner"]
                return .5 if w==-2 else int(w==seat)
            seq=list(seq)
            if sum("stamp" in x for x in seq)!=g[j]["step"]:raise ValueError("incomplete trail")
            for item in track(deck,seq,seat,g[j]["ballot"]["reviews"],result(j)==1):
                output[group].append(dict(game=j,score=result(j),other=result(j^1),**item))
    if len(seen)!=summary["games"]:raise ValueError("trail count")
    return dict(trial=name,split=protocol["split"],source=summary["receipt"],
       counts={k:dict(n=n,**stats(output[k],protocol.get("renew",False))) for k,n in den.items()},opportunities=output,
       scope="Diagnostics only. Each count is games, rows are objects or turns. Query means a proposal on the same turn. A prior vote can change later opportunities. Product menus cover all forecast sources.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("trials",nargs="+",type=Path)
    c=p.parse_args();c.out.mkdir(parents=True,exist_ok=True)
    for src in c.trials:
        result=audit(src)
        with (c.out/(result["trial"]+"-windows.json")).open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=1,ensure_ascii=False);f.write("\n")
        print(result["trial"],{k:v for k,v in result["counts"].items() if k.startswith("active")})
