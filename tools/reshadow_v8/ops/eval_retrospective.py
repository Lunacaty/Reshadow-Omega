"""Offline-only diagnostic over sealed natural games. Not importable by the learner.
These card labels name evaluation events only; no trace is offered as a target.
"""
import json
from collections import Counter,defaultdict
from pathlib import Path
import argparse,hashlib
ROACH=10113140
ARTS={90073110:"alpha",90073120:"beta",90073130:"gamma",90074110:"omega"}
def read(p):
    with p.open() as f:
        for line in f:yield json.loads(line)


def audit(root):
    parts=sorted(root.glob("matches_*")) or [root/"arena"]
    summary=json.loads((root/"summary.json").read_text())
    counters=defaultdict(Counter); witnesses=[]
    for part in parts:
        games={(x["i"],x["lseat"]):x for x in read(part/"games.jsonl")}
        actions=defaultdict(list)
        for ev in read(part/"private_steps.jsonl"):
            s=ev["stamp"]
            actions[(s["i"],s["lseat"],s["seat"])].append(ev)
        for (i,ls),game in games.items():
            for seat in (0,1):
                deck=game["deck"+str(seat)]; foe=game["deck"+str(1-seat)]
                side="L" if ls==seat else "R"
                count=Counter(games=1,wins=int(game.get("score")==int(ls==seat)),unknown=int(not game["known"]))
                turns=defaultdict(list)
                last_zero=set()
                first_held={}
                retention=False;spent=False;cast=False;attacked=False
                shapes=set()
                for ev in actions[i,ls,seat]:
                    x=ev["stamp"];turns[x["turn"]].append(ev)
                    if x["legal"]>1:
                        count["choices"]+=1;count["passed"]+=int(x["kind"]=="EndTurn")
                    count["swings"]+=int(x["kind"]=="Attack")
                    if x["kind"]=="FuseCards":count["fuses"]+=1
                    for entity in x.get("zero",[]):
                        first_held.setdefault(entity,x["turn"])
                        if first_held[entity]<x["turn"]:retention=True
                    if x["kind"]=="PlayCard" and x.get("card") in ARTS:
                        shapes.add(ARTS[x["card"]]);count[ARTS[x["card"]]+"_cast"]+=1
                    if x.get("card")==ROACH and x["kind"]=="PlayCard":cast=True
                    if x.get("card")==ROACH and x["kind"]=="Attack" and x.get("target_zone")=="Leader":attacked=True
                count["fused_games"]=int(count["fuses"]>0)
                count["zero_seen"]=int(bool(first_held));count["zero_held"]=int(retention)
                count["roach_cast"]=int(cast);count["roach_face"]=int(attacked)
                count["distinct_artifact_ge2"]=int(len(shapes)>=2)
                for sh in shapes:count[sh+"_games"]+=1
                maxnet=0;last=None;best=0
                for turn,rows in sorted(turns.items()):
                    moves=[x for x in rows if x["stamp"]["kind"]!="EndTurn"]
                    if not moves:continue
                    lastmove=moves[-1]
                    base=moves[0]["stamp"]["start_enemy"];hp=max(0,lastmove["after"])
                    net=base-hp;maxnet=max(maxnet,net)
                    hit=[x for x in moves if x["stamp"].get("card")==ROACH and x["stamp"]["kind"]=="Attack" and
                         x["stamp"].get("target_zone")=="Leader" and x["after"]<x["stamp"]["hp"]]
                    z=[x["stamp"].get("src") for x in moves if x["stamp"]["kind"]=="PlayCard" and x["stamp"].get("cost")==0]
                    banked=[x for x in z if x is not None and first_held.get(x,turn)<turn]
                    if banked:spent=True
                    if hit:
                        count["roach_turns"]+=1
                        count["double_hit"]+=int(len(hit)>=2)
                        count["spent_held_with_hit"]+=int(bool(banked))
                        face=sum(x["stamp"]["hp"]-max(0,x["after"]) for x in hit)
                        best=max(best,face)
                    terminal=bool(lastmove["terminal"] and hp==0 and count["wins"])
                    staged=(terminal and bool(hit) and last is not None and last["turn"]+1==turn and last["net"]>0 and last["hit"])
                    if terminal and net>=16:count["turn_16plus_win"]+=1
                    if terminal and hit and net>=16:count["roach_16plus_win"]+=1
                    if terminal and hit and net>=16 and banked:count["roach_16plus_held"]+=1
                    if staged:count["adjacent_roach_lethal"]+=1
                    if terminal and hit and (net>=16 or staged):
                        witnesses.append(dict(i=i,lseat=ls,seat=seat,deck=deck,opponent=foe,turn=turn,side=side,
                            prior=last,net=net,initial=base,face_hits=len(hit),held_zero=len(banked),
                            step=lastmove["stamp"]["step"],staged=bool(staged)))
                    last=dict(turn=turn,net=net,hit=bool(hit),end=hp)
                count["zero_spent_after_hold"]=int(spent)
                count["peak_sum"]=maxnet; count["no_net_damage"]=int(maxnet==0)
                count["peak_ge16"]=int(maxnet>=16);count["peak_ge10"]=int(maxnet>=10)
                count["roach_peak_ge6"]=int(best>=6)
                for key in (side,f"{side}/{deck}",f"{side}/{deck}/{foe}"):
                    counters[key].update(count)
                    counters[key]["best"]=max(counters[key]["best"],maxnet)
                    counters[key]["best_roach"]=max(counters[key]["best_roach"],best)
    s=counters["L"]
    if s["games"]!=summary["n"] or s["unknown"]!=summary["unknown"] or s["wins"]!=summary["wins"]:
        raise ValueError("missing evaluation receipts")
    if any(x["games"]!=summary["n"]//14 for k,x in counters.items() if k.count("/")==1):
        raise ValueError("unbalanced deck schedule")
    return dict(job=root.name,protocol="observable terminal receipts, not forced opportunities; OTK requires a leader hit with positive net, non-end terminal, actual win and turn net >=16; staged requires consecutive credited turns, not absence of healing",
        counts=dict(counters),examples=witnesses)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True)
    p.add_argument("runs",type=Path,nargs="+");a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    for root in a.runs:
        result=audit(root)
        path=a.out/(root.name+".json")
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
        print(root.name,"sha",hashlib.sha256(path.read_bytes()).hexdigest()[:16])
        for side in ("L","R"):
            c=result["counts"];x=c[side];r=c[side+"/8"];f=c[side+"/13"]
            print(side,"passed",x["passed"],x["choices"],"attacks",x["swings"],"no-net",x["no_net_damage"],
                "| roach",*[r[k] for k in ("games","wins","zero_seen","zero_held","zero_spent_after_hold",
                "roach_cast","roach_face","double_hit","best_roach","best","roach_16plus_win","adjacent_roach_lethal")],
                "| artifact",*[f[k] for k in ("games","wins","fused_games","alpha_games","beta_games","gamma_games","omega_games","distinct_artifact_ge2")])

