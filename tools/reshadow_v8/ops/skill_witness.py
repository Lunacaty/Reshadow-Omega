"""Offline, sealed SELF-PLAY diagnostics only. No learner imports this module.

The denominators below are observed precursor states, not certificates that
an optimal winning plan exists. A card or a later score cannot reach the actor.
"""
from collections import Counter,defaultdict
from itertools import groupby
from pathlib import Path
import gzip,json,argparse,hashlib

ROACH=10113140
FORMS={90073110:"A",90073120:"B",90073130:"G",90074110:"O"}
REPLACE,REFILL,VERDICT=10104120,10134310,90004310


def inspect(g,seat,rows):
    key=g["deck"+str(seat)]
    score=Counter(n=1,w=int(g["winner"]==seat),unknown=int(not g["known"]))
    witness=[]
    # An action that opens a prompt gets its stamp before that prompt
    # resolves. The last completed command can therefore be a target choice.
    # A same-turn win is certain from the engine receipt, but we never infer
    # missing post-choice damage or call this a certified full-health kill.
    end_index=next((i for i in range(len(rows)-1,-1,-1) if "stamp" in rows[i]),-1)
    trailing=rows[end_index+1:]
    byturn=defaultdict(list)
    for item in rows:
        x=item.get("stamp")
        if x and x["seat"]==seat:byturn[x["turn"]].append(item)
    free_seen={};legal_pass={};inhand={};sold=set();passed_bug={}
    ready=[];previous=None
    for t,moves in sorted(byturn.items()):
        start=moves[0]["stamp"]
        hp=start["start_enemy"]
        ten=start["pp"]==10
        terminal=moves[-1];stamp=terminal["stamp"]
        direct=(terminal["terminal"] and g["winner"]==seat and terminal["after"]<=0)
        via_choice=bool(g.get("known") and g.get("reason",0)==0 and g["winner"]==seat
            and end_index>=0 and terminal is rows[end_index] and trailing and not terminal["terminal"]
            and stamp["kind"]!="EndTurn" and int(stamp["step"])+1==g["step"]
            and all(z.get("prompt") and z["step"]==g["step"] and z.get("seat")==seat and z.get("turn")==t for z in trailing))
        finish=direct or via_choice
        if via_choice:score["winOnPrompt"]=1
        total=hp-max(0,terminal["after"])
        held=[];I=0;old=0;played=[];burst=[]
        # Consumption must precede the PlayCard which created this attack,
        # not merely share a turn. A reused physical actor is rebound on play.
        staged={};connected=[];setup_tokens=[];hit_sources=[]
        made=set();root=0
        for event in moves:
            x=event["stamp"]
            cid=x.get("card");act=x["kind"]
            z=set(x["zero"]);avail=set(x["playable"])
            ids={c for _,c,_ in x["hand"]}
            # A card which visibly left the hand or changed form cannot
            # earn continuous carry merely because its engine ID returned.
            visible={(i,c) for i,c,_ in x["hand"]}
            for seen in (free_seen,legal_pass,inhand,passed_bug):
                for token in set(seen).difference(visible):del seen[token]
            if x.get("projected_win",x.get("projectedWin"))==1:score["proposalWin"]=1
            if act=="PlayCard":played.append(cid)
            if key==8:
                available=z&avail
                if len(available)>=2:score["multipleFree"]=1
                if available and ROACH in ids:score["freeWithInsect"]=1
                if act=="EndTurn":
                    for tag in visible:
                        if tag[1]==ROACH and tag[0] in avail:
                            passed_bug.setdefault(tag,t)
                            score["deferInsect"]=1
                            if available:score["jointHold"]=1
                for id,c,cost in x["hand"]:
                    token=(id,c)
                    if id not in z:continue
                    free_seen.setdefault(token,t)
                    if id in avail:
                        score["canZero"]=1
                        if act=="EndTurn":
                            score["deferZero"]=1
                            legal_pass.setdefault(token,t)
                    if free_seen[token]<t:score["hasOld"]=1
                    if token in legal_pass and t-legal_pass[token]>=2:
                        score["keptTwo"]=1
                        if ROACH in ids:score["keptTwoWithCloser"]=1
                    if act=="PlayCard" and x["src"]==id and legal_pass.get(token,t)<t:
                        held.append(t-legal_pass[token])
                        setup_tokens.append((id,t-legal_pass[token]))
                        score["cashZero"]=1
                        if t-legal_pass[token]>=2:score["cashTwo"]=1
                if act=="PlayCard" and cid==ROACH:
                    if passed_bug.get((x["src"],cid),t)<t:
                        score["useSavedInsect"]=1
                        if setup_tokens:score["cashBeforeSavedInsect"]=1
                    staged[x["src"]]=tuple(setup_tokens)
                if act=="Attack" and x.get("target_zone")=="Leader":
                    net=max(0,x["hp"]-max(0,event["after"]))
                    if cid==ROACH:
                        I+=net;burst.append(net)
                        if net>0:
                            hit_sources.append(x["src"])
                            proof=staged.get(x["src"],())
                            if proof:connected.append((x["src"],net,proof))
                    else:old+=net
            elif key==13:
                alternatives=sorted(set(x.get("forecast") or ())&FORMS.keys())
                if len(alternatives)>=2:score["materialChoice"]=1
                if len(set(alternatives)&{90073110,90073120,90073130})>=3:score["allThree"]=1
                if act=="FuseCards" and event.get("product") in FORMS:
                    product=FORMS[event["product"]]
                    if (x["src"],event["product"]) not in {(k,c) for k,c,_ in x["hand"]}:
                        made.add(product);score["made"+product]=1
                        if len(alternatives)>=2:
                            score["choiceUsed"]=1
                            field=x.get("position",{}).get("field",[])
                            enemy=[w for w in field if w[2]==0]
                            pressure="crowded" if len(enemy)>=2 else ("empty" if not enemy else "single")
                            score["choice_"+pressure+"_"+product]+=1
                            witness.append(dict(turn=t,type="choice",product=product,
                              alternatives="".join(FORMS[c] for c in alternatives),enemy=len(enemy),
                              power=sum(w[3] for w in enemy)))
                for id,c,cost in x["hand"]:
                    if c not in FORMS:continue
                    token=(id,c);inhand.setdefault(token,t)
                    if id in avail:
                        score["formLegal"]=1
                        if act=="EndTurn":
                            score["delayForm"]=1;legal_pass.setdefault(token,t)
                    if act=="PlayCard" and x["src"]==id:
                        score["played"+FORMS[c]]=1;sold.add(FORMS[c])
                        if t==inhand[token]:score["sellNow"]=1
                        if legal_pass.get(token,t)<t:score["laterSale"]=1
                    if act=="FuseCards" and id in (x.get("mats") or []):
                        score["recycle"]=1
                        if legal_pass.get(token,t)<t:score["laterMaterial"]=1
            elif key in (4,12):
                if ten:score["tenPp"]=1
                if REPLACE in ids and REFILL in ids:
                    score["coPresent"]=1
                    if ten:
                        score["tenTogether"]=1
                        if any(c==REPLACE and k in avail for k,c,_ in x["hand"]):
                            score["readyToReplace"]=1
                            # Affordability on this observed step is a necessary
                            # precondition, not proof of an executable kill.
                            replace=min(cost for k,c,cost in x["hand"] if c==REPLACE and k in avail)
                            shift=min(cost for _,c,cost in x["hand"] if c==REFILL)
                            if shift<=0:score["freeTogether"]=1
                            if max(0,replace)+max(0,shift)<=x["pp"]:score["payableTogether"]=1
                if VERDICT in ids:score["verdictSeen"]=1
        if key==8:
            if I>=8:score["insect8"]=1
            if I>=16:score["insect16"]=1
            if I and held:score["useAndHit"]=1
            if I and max(held,default=0)>=2:score["twoAndHit"]=1
            bank={i:d for _,_,m in connected for i,d in m}
            linked=sum(x[1] for x in connected)
            if bank:
                score["cashBeforeHit"]=1
                if max(bank.values())>=2:score["earlyCashBeforeHit"]=1
                if len(bank)>=2:score["twoItemsBeforeHit"]=1
                if finish:score["cashBeforeWin"]=1
                if linked>=8:score["linkedEight"]=1
            if direct and I and hp>=20 and total>=20:
                score["mixedFull"]=1
                if max(bank.values(),default=0)>=2:
                    score["plannedFull"]=1
                    if linked>=20:score["pureFull"]=1
            if finish and I>=8 and previous and previous[0]+1==t and previous[1]>=4:score["twoTurn"]=1
            if I>=8 or (I and held) or (finish and I and hp>=16):
                witness.append(dict(type="burst",turn=t,hp=hp,hit=I,hits=burst,other=old,held=held,linked=linked,linked_ages=sorted(bank.values()),distinct_hitters=len(set(hit_sources)),net=total if not via_choice else None,before_choice_net=total if via_choice else None,end=finish,via_choice=via_choice))
            previous=t,I
        elif key in (4,12):
            if REPLACE in played:score["replaced"]=1
            if REFILL in played:score["refilled"]=1
            if REPLACE in played and REFILL in played[played.index(REPLACE)+1:]:
                score["chain"]=1
                if ten:score["chainTen"]=1
                if ten and finish:score["chainTenWin"]=1
                if ten and direct and hp>=20 and total>=20:score["full"]=1
                if VERDICT in played[played.index(REFILL,played.index(REPLACE)+1)+1:]:
                    score["verdictAfter"]=1
                witness.append(dict(type="chain",turn=t,pp=start["pp"],hp=hp,played=played,net=total if not via_choice else None,before_choice_net=total if via_choice else None,end=finish,via_choice=via_choice))
    if len(sold)>=2:score["multiSale"]=1
    return score,witness


def audit(root):
    arena=root/"arena"
    schema=json.loads((arena/"design.json").read_text())
    summary=json.loads((root/"summary.json").read_text())
    train=schema["mode"] in ("frontier","prospective")
    if not train and schema["mode"] not in ("eval","online"):raise ValueError("scope")
    games={r["id"]:r for r in map(json.loads,(arena/"games.jsonl").open())}
    if schema["mode"]=="prospective":
        games={i:r for i,r in games.items() if r["model_only"] is False}
        if len(games)!=summary["games"]:raise ValueError("projection leakage")
    if not train and sum(g["known"] for g in games.values())!=summary["n"]-summary["unknown"]:raise ValueError("unsealed")
    programs=json.loads((root/"programs.json").read_text()) if train else None
    b=schema["siblings"];counts=defaultdict(Counter);examples=[];seen=set()
    def code(ev):
        if "game" in ev:return ev["game"]
        r=ev["stamp"];return r["i"]*b+r["lseat"]
    file=(gzip.open(arena/"private_steps.jsonl.gz","rt") if train or not (arena/"private_steps.jsonl").exists() else (arena/"private_steps.jsonl").open())
    with file:
        for idx,group in groupby(map(json.loads,file),code):
            if idx in seen:raise ValueError("noncontiguous")
            seen.add(idx);game=games[idx]
            rows=list(group)
            if sum("stamp" in u for u in rows)!=game["step"]:raise ValueError("missing actions")
            seat=programs["seat"][idx//b] if train else game["lseat"]
            k=game["deck"+str(seat)]
            if k not in (8,12,13):continue
            metrics,witness=inspect(game,seat,rows)
            arm=game.get("arm",0) if train else 0
            counts[f"{arm}/{k}"].update(metrics)
            counts[f"all/{k}"].update(metrics)
            for record in witness:
                examples.append(dict(game=idx,opening=idx//b,seat=seat,arm=arm,deck=k,
                           foe=game["deck"+str(1-seat)],known=game["known"],winner=game["winner"],**record))
    if set(games)!=seen:raise ValueError("missing traces")
    if not train and any(counts[f"0/{k}"]["n"]*14!=len(games) for k in (8,12,13)):
        raise ValueError("bad grid")
    return dict(mode=schema["mode"],scope="observed precursors only, not certified full opportunities; voluntary=still playable when ending turn; posthoc only",
          source=hashlib.sha256((root/"summary.json").read_bytes()).hexdigest(),n=len(games),counts=dict(counts),witnesses=examples)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("roots",type=Path,nargs="+")
    cfg=p.parse_args()
    cfg.out.mkdir(parents=True,exist_ok=True)
    for r in cfg.roots:
        d=audit(r)
        (cfg.out/(r.name+".json")).write_text(json.dumps(d,ensure_ascii=False,indent=1)+"\n")
        print(r.name)
        for k in (8,12,13):
            print(k,d["counts"][f"all/{k}"])

