"""R128: sealed observer only. Distinguish having to wait, spending
elsewhere after a valid alternative existed, and a literal legal pass.
Do not export hidden state and do not give any counts to a learner.
"""
import json,gzip,argparse,hashlib
from pathlib import Path
from itertools import groupby
from collections import Counter,defaultdict
from skill_witness import FORMS
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def examine(rows,seat):
    options={};seen=Counter();stats=set();trace=[]
    for ev in rows:
        x=ev.get("stamp")
        if not x or x["seat"]!=seat:continue
        t=x["turn"];a=x["kind"];s=x.get("src")
        hand={(i,c) for i,c,z in x["hand"]}
        for k in list(options):
            if k not in hand:
                del options[k];continue
            key=options[k];i,c=k
            if i in x["playable"]:key.setdefault("offer",t)
            sold=(a=="PlayCard" and s==i)
            recycled=(a=="FuseCards" and i in (x.get("mats")or []))
            if sold or recycled:
                u="play"if sold else"recycle"
                stats.add(u)
                if t==key["made"]:stats.add("same_"+u)
                if t>key["made"]:
                    stats.add("older_"+u)
                    if "passed" in key and key["passed"]<t:
                        style="literal" if "literal"in key and key["literal"]<t else "alternative"
                    else:style="unestablished"
                    stats.add(style+"_"+u)
                    trace.append(dict(form=FORMS[c],made=key["made"],use=t,choice=u,style=style))
                del options[k];continue
            if a=="EndTurn" and "offer"in key:
                key.setdefault("passed",t);stats.add("offered_then_retained")
                if i in x["playable"]:
                    key.setdefault("literal",t);stats.add("legal_pass")
        product=ev.get("product")
        if a=="FuseCards" and s is not None and product in FORMS and (s,product)not in hand:
            options[s,product]={"made":t}
            seen[FORMS[product]]+=1;stats.add("made")
            if len(set(x.get("forecast")or ()) & FORMS.keys())>=2:
                enemies=sum(item[2]==0 for item in x.get("position",{}).get("field",[]))
                stats.add("made_"+str(min(2,enemies))+"_"+FORMS[product])
    return stats,trace

def inspect(root,out):
    a=read(root/"assignment.json");s=read(root/"summary.json");p=read(root/"protocol.json")
    g=root/"arena/games.jsonl"
    if p["assignment"]!=sha(root/"assignment.json")or s["receipt"]!=sha(g)or s["unknown"]:
        raise ValueError("not fully paired")
    width=a.get("arms",2)
    assert width in (2,4)
    games={v["id"]:v for v in map(json.loads,g.open("rb"))}
    if width==2:
        active=set(a["active"])
        arm=lambda n:int(n in active)
    else:arm=lambda n:n%4
    stat=[Counter()for _ in range(width)];examples=[];seen=set()
    stream=root/"arena/private_steps.jsonl.gz"
    def uid(r):return r["game"]if"game"in r else 2*r["stamp"]["i"]+r["stamp"]["lseat"]
    with gzip.open(stream,"rb")as f:
        for n,rows in groupby(map(json.loads,f),uid):
            g=games[n];seat=a["seat"][n//width]
            if g["deck"+str(seat)]!=13:continue
            if n in seen:raise ValueError("tape discontinuity")
            seen.add(n);q=list(rows)
            if sum("stamp"in x for x in q)!=g["step"]or g["lseat"]!=seat:raise ValueError("decision missing")
            k=arm(n);w=g["winner"]==seat
            features,details=examine(q,seat)
            stat[k].update(features);stat[k].update(n=1,wins=int(w))
            if w:stat[k].update("won_"+z for z in features)
            if details and any(v["style"]!="unestablished"for v in details):
                examples.append(dict(id=n,arm=k,won=w,options=details))
    assert len(seen)==sum(g["deck"+str(g["lseat"])]==13 for g in games.values())
    m=dict(source=s["receipt"],audit=sha(Path(__file__)),arms=stat,examples=examples)
    with out.open("x")as f:json.dump(m,f,sort_keys=True)
    print(root.name,sha(out),[(z["n"],z["wins"],z["offered_then_retained"],z["legal_pass"],z["alternative_play"],z["alternative_recycle"],z["unestablished_play"],z["unestablished_recycle"])for z in stat])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();inspect(a.root,a.out)
