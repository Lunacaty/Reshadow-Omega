"""Offline only. Read sealed engine evidence after evaluation, NEVER import from training."""
from pathlib import Path
from collections import defaultdict,Counter
import json,argparse,hashlib
from eval_retrospective import read,audit,ARTS,ROACH

# Labels below classify completed games. They never enter candidate generation, sampling,
# optimizer objectives, replay selection, or source games for training.
SECRET=90011310
TRACK={**ARTS, SECRET:"secret", ROACH:"roach",10112210:"rock",10113130:"belle",
        10113210:"staff",10104120:"replace",10134310:"time",90004310:"verdict"}

def observe(root):
    cfg=json.loads((root/"arena"/"design.json").read_text())
    assert cfg["mode"] in ("research","eval")
    summary=json.loads((root/"summary.json").read_text())
    assert summary["n"]==2*cfg["count"]
    games={(x["i"],x["lseat"]):x for x in read(root/"arena"/"games.jsonl")}
    assert len(games)==summary["n"]
    rows=defaultdict(list);counts=defaultdict(Counter);examples=[]
    for event in read(root/"arena"/"private_steps.jsonl"):
        s=event["stamp"]
        rows[(s["i"],s["lseat"],s["seat"])].append(event)
    for (i,ls),game in games.items():
        for seat in (0,1):
            side="L" if ls==seat else "R"
            own=game["deck"+str(seat)];other=game["deck"+str(1-seat)]
            out=Counter(games=1);results=rows[i,ls,seat]
            if not game["known"]:out["unknown"]=1
            elif game["winner"]==seat:out["wins"]=1
            out["finished"]=int(game["known"])
            turn0={};turns=defaultdict(list);shapes=set();origin={}
            for ev in results:
                x=ev["stamp"];kind=x["kind"];cid=x.get("card");t=x["turn"]
                turns[t].append(ev)
                if kind=="FuseCards":out["fused"]=1
                if kind=="PlayCard" and cid in ARTS:shapes.add(cid)
                if kind=="PlayCard" and cid in TRACK:out[TRACK[cid]+"_play"]=1
                if kind in ("SuperEvolve","Evolve") and cid in TRACK:out[TRACK[cid]+"_evo"]=1
                playable=set(x.get("playable",[]))
                zero=set(x.get("zero",[]))
                for entity,card,cost in x["hand"]:
                    k=TRACK.get(card)
                    if k:
                        out[k+"_seen"]=1
                        if entity in playable:out[k+"_legal"]=1
                    if entity in zero:
                        zkey=(entity,card)
                        if zkey not in turn0:turn0[zkey]=t
                        if entity in playable:out["zero_legal"]=1
                        if turn0[zkey]<t:
                            out["held"]=1
                            if k:out[k+"_held"]=1
                            if kind=="PlayCard" and entity==x.get("src"):
                                out["held_spent"]=1
                        if kind=="EndTurn" and entity in playable:out["zero_carried_legal"]=1
                if zero:out["zero_seen"]=1
            if len(shapes)>1:out["multi_forms"]=1
            prev=None
            for t,sequence in sorted(turns.items()):
                moves=[x for x in sequence if x["stamp"]["kind"]!="EndTurn"]
                if not moves:continue
                hits=[x for x in moves if x["stamp"].get("card")==ROACH and
                      x["stamp"]["kind"]=="Attack" and x["stamp"].get("target_zone")=="Leader"
                      and x["after"]<x["stamp"]["hp"]]
                sourced=[x for x in moves if x["stamp"]["kind"]=="PlayCard" and
                         x["stamp"].get("cost")==0 and
                         turn0.get((x["stamp"].get("src"),x["stamp"].get("card")),t)<t]
                swings=[x for x in moves if x["stamp"]["kind"]=="Attack" and
                         x["stamp"].get("target_zone")=="Leader" and x["after"]<x["stamp"]["hp"]]
                hit=sum(x["stamp"]["hp"]-max(x["after"],0) for x in hits)
                net=moves[0]["stamp"]["start_enemy"]-max(0,moves[-1]["after"])
                won=bool(out["wins"] and moves[-1]["terminal"] and moves[-1]["after"]<=0)
                if hit>0:out["hit"]=1
                if hit>=8:out["insect8"]=1
                if hit>=12:out["insect12"]=1
                if hit>=16:out["insect16"]=1
                if len(hits)>1:out["multiple_hits"]=1
                if hit and sourced:out["bank_and_hit"]=1
                if won and net>=16 and hits:out["closing16"]=1
                if won and net>=16 and hits and sourced:out["bank_closing16"]=1
                if won and hit>=16:out["insect_close16"]=1
                if won and hits and prev and prev[0]+1==t and prev[1]>0:out["adjacent"]=1
                if won and hits and prev and prev[0]+1==t and prev[1]>=4 and hit>=8:out["two_turn_4_8"]=1
                if won and hits and (net>=16 or sourced or hit>=10 or
                                         (prev and prev[0]+1==t and prev[1]>=4)):
                    examples.append(dict(side=side,i=i,lseat=ls,seat=seat,turn=t,net=net,
                        hit=hit,held=len(sourced),hits=len(hits),face_swings=len(swings),prior=prev,
                        deck=own,foe=other))
                prev=(t,hit,net)
            for key in (side,f"{side}/{own}",f"{side}/{own}/{other}"):counts[key].update(out)
    for s in ("L","R"):
        assert counts[s]["games"]==summary["n"]
        if cfg["mode"]=="eval":
            assert all(counts[f"{s}/{k}"]["games"]*14==summary["n"] for k in range(14))
    assert counts["L"]["wins"]==summary["wins"]
    return dict(job=root.name,mode=cfg["mode"],source=hashlib.sha256((root/"summary.json").read_bytes()).hexdigest(),
         definitions="one game per seat; seen=before at least one main decision; legal=playable in one such menu; held=same entity and identity observed at zero cost in different own turns; hit=observed net face damage on insect attack event, not guaranteed causal allocation; adjacent does not establish intent nor absence of healing; unknown is not no-opportunity",
         counts=dict(counts),witnesses=examples)

def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("runs",type=Path,nargs="+")
    args=p.parse_args();args.out.mkdir(exist_ok=True,parents=True)
    for root in args.runs:
        result=observe(root)
        (args.out/(root.name+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
        for side in ("L","R"):
            r=result["counts"][side+"/8"];f=result["counts"][side+"/13"]
            print(root.name,side,"r",*[r[k] for k in ("games","wins","rock_seen","rock_play","belle_seen","belle_play","secret_seen","zero_seen","zero_legal","zero_carried_legal","held","held_spent","bank_and_hit","insect8","insect12","insect16","closing16","multiple_hits","adjacent")],
              "| f",*[f[k] for k in ("games","wins","alpha_seen","beta_seen","gamma_seen","omega_seen","alpha_play","beta_play","gamma_play","omega_play","multi_forms")])
if __name__=="__main__":main()
