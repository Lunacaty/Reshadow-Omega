"""POSTHOC ONLY. No learner, proposal or checkpoint selector imports this module."""
import argparse
import json
import gzip
from collections import defaultdict,Counter
from itertools import groupby
from pathlib import Path

ROACH = 10113140
FORMS = {90073110:"alpha",90073120:"beta",90073130:"gamma"}
SPAWN, REFILL, FINISH = 10104120,10134310,90004310


def measure(g, seat, events):
    deck = g["deck"+str(seat)]
    won = g["winner"] == seat
    summary=Counter(n=1,w=int(won),unknown=int(not g["known"]))
    detail=[]
    first_free={}
    first_form={}
    carried=set()
    turns=defaultdict(list)
    prior_hit=0
    for event in events:
        x=event.get("stamp")
        if x and x["seat"]==seat:
            turns[x["turn"]].append(event)
    for t,moves in sorted(turns.items()):
        hp=moves[0]["stamp"]["hp"]
        hit=hits=other=held=0
        played=[]
        ended=False
        for event in moves:
            x=event["stamp"]
            kind=x["kind"]
            played_now=kind=="PlayCard"
            end=kind=="EndTurn"
            ended=ended or end
            playable=set(x.get("playable",[]))
            free=set(x.get("zero",[]))
            src=x.get("src")
            c=x.get("card")
            if played_now:
                played.append(c)
            if deck==8:
                for eid,cid,cost in x["hand"]:
                    if eid in free and cost==0:
                        token=(eid,cid)
                        first_free.setdefault(token,t)
                        if eid in playable:
                            summary["available"]=1
                            if end:
                                summary["passFree"]=1
                                carried.add(token)
                        if first_free[token]<t:
                            summary["held"]=1
                            if played_now and src==eid:
                                held+=1
                                summary["usedHeld"]=1
                                if token in carried:summary["usedVoluntary"]=1
                if kind=="Attack" and x.get("target_zone")=="Leader":
                    net=max(0,x["hp"]-max(0,event["after"]))
                    if c==ROACH and net:
                        hits+=1
                        hit+=net
                    else:other+=net
            if deck==13:
                if event.get("product") in FORMS:
                    product=FORMS[event["product"]]
                    summary["made"+product]=1
                    field=x.get("position",{}).get("field",[])
                    enemy=[z for z in field if not z[2]]
                    detail.append(dict(type="fusion",turn=t,form=product,step=x["step"],
                        hp=hp,life=x.get("position",{}).get("life"),enemy=len(enemy),
                        power=sum(z[3] for z in enemy),fragile=sum(z[4]<=3 for z in enemy)))
                for eid,cid,cost in x["hand"]:
                    if cid not in FORMS:continue
                    k=FORMS[cid]; token=(eid,cid)
                    summary["seen"+k]=1
                    first_form.setdefault(token,t)
                    if eid in playable:
                        summary["legal"+k]=1
                        if end:
                            summary["passForm"]=1
                            carried.add(token)
                    if first_form[token]<t:
                        summary["heldForm"]=1
                    if played_now and eid==src:
                        summary["play"+k]=1
                        if token in carried:summary["sellHeld"]=1
                        if first_form[token]==t:summary["sellImmediately"]=1
                if kind=="FuseCards" and x.get("mats"):
                    if any(cid in FORMS and eid in x["mats"] for eid,cid,_ in x["hand"]):
                        summary["useMaterial"]=1
        finished=won and not ended and moves[-1]["terminal"]
        net=hp-max(0,moves[-1]["after"])
        if deck==8:
            summary["maxHit"]=max(summary["maxHit"],hit)
            summary["maxBurst"]=max(summary["maxBurst"],net)
            if hits>=2:summary["multiHit"]=1
            if hit and held:summary["heldHit"]=1
            if hit and net>=12 and held:summary["heldBurst12"]=1
            if finished and hit and prior_hit:summary["adjacent"]=1
            if hit>=8 or held and hit or (hit and net>=16):
                detail.append(dict(type="strike",turn=t,hp=hp,hit=hit,hits=hits,other=other,
                                   net=net,held=held,won=finished))
            for k in (8,12,16,20):
                if hit>=k:summary["hit"+str(k)]=1
            if finished and hp>=20 and net>=20 and hit:
                summary["full"]=1
                if held:summary["fullHeld"]=1
                if held and not other:summary["cleanFullHeld"]=1
            prior_hit=hit
        if deck==12:
            if SPAWN in played:summary["replace"]=1
            if REFILL in played:summary["refill"]=1
            if FINISH in played:summary["verdict"]=1
            if SPAWN in played and REFILL in played[played.index(SPAWN)+1:]:
                summary["chain"]=1
                if finished:summary["chainWin"]=1
                if finished and hp>=20 and net>=20:summary["chainFull"]=1
                if finished and moves[0]["stamp"]["pp"]==10:summary["tenWin"]=1
                detail.append(dict(type="chain",turn=t,hp=hp,net=net,pp=moves[0]["stamp"]["pp"],
                                   cards=played,won=finished))
    return summary, detail


def audit(root):
    base=root/"arena"
    protocol=json.loads((base/"design.json").read_text())
    b=protocol["siblings"]
    panel=protocol["mode"]=="frontier"
    seats=json.loads((root/"programs.json").read_text())["seat"] if panel else []
    games={x["id"]:x for x in map(json.loads,(base/"games.jsonl").open())}
    counts=defaultdict(Counter)
    examples=[]
    seen=set()
    def identify(ev):
        if "game" in ev:return ev["game"]
        x=ev["stamp"]
        return x["i"]*b+x["lseat"]
    f=gzip.open(base/"private_steps.jsonl.gz","rt") if panel else (base/"private_steps.jsonl").open()
    with f:
        for gid,it in groupby(map(json.loads,f),identify):
            if gid in seen:raise ValueError("non-contiguous game")
            seen.add(gid)
            g=games[gid]; items=list(it)
            if sum("stamp" in x for x in items)!=g["step"]:raise ValueError("incomplete trace")
            if panel and sum("game" in x for x in items)!=g["prompts"]:raise ValueError("incomplete prompts")
            for seat in ([seats[gid//b]] if panel else [0,1]):
                d=g["deck"+str(seat)]
                tag=str(gid%b) if panel else ("L" if seat==g["lseat"] else "R")
                if d not in (8,12,13):continue
                stats,detail=measure(g,seat,items)
                for key in [f"{tag}/{d}",f"all/{d}"]:
                    counts[key].update(stats)
                for row in detail:
                    examples.append(dict(game=gid,seat=seat,arm=tag,deck=d,foe=g["deck"+str(1-seat)],
                                         winner=g["winner"],**row))
    if seen!=games.keys():raise ValueError("missing games")
    return dict(games=len(games),counts=dict(counts),events=examples)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    result=audit(args.root)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=1)+"\n")
    for deck in (8,12,13):
        print(deck,dict(result["counts"].get(f"all/{deck}",{})))
