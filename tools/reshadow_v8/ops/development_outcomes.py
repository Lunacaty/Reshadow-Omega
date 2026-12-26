"""Outcome-only longitudinal accounting on accepted proposals.

Each row follows the *first* actual adoption, for which the baseline sees
the identical prefix. A free acquisition is a new hand object at the next
observable same-turn main choice. A deferred object is defined by the
identical action and hand of the control. Never train on these diagnostics.
"""
from pathlib import Path
from itertools import groupby
from collections import Counter,defaultdict
import json, gzip, hashlib,sys

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def gid(row):
    if 'game' in row:return row['game']
    d=row['stamp']
    return d["i"]*2+d["lseat"]
def score(x,seat):
    if not x["known"]:raise ValueError("unresolved")
    return .5 if x["winner"]==-2 else int(x["winner"]==seat)
def area(folder):
    read=lambda k:json.loads((folder/k).read_text())
    p=read("protocol.json");a=read("assignment.json");m=read("summary.json")
    if p["split"]!="train" or m["receipt"]!=sha(folder/"arena/games.jsonl") or p["assignment"]!=sha(folder/"assignment.json"):
        raise ValueError("not a sealed training observation")
    games={g["id"]:g for g in map(json.loads,(folder/"arena/games.jsonl").open())}
    steps={}
    with gzip.open(folder/"arena/private_steps.jsonl.gz","rb") as fd:
        for k,rows in groupby(map(json.loads,fd),gid):
            if k in steps:raise ValueError("split trajectory")
            steps[k]=[r["stamp"] for r in rows if "stamp" in r]
            if len(steps[k])!=games[k]["step"]:raise ValueError("bad length")
    counts=defaultdict(Counter);details=[];pairs=[]
    for i,(j,l,seat) in enumerate(zip(a["active"],a["base"],a["seat"])):
        g,h=games[j],games[l]
        v,w=score(g,seat),score(h,seat)
        pairs.append([[g[key] for key in ("shuffle","deck0","deck1","first","lseat")],v,w])
        edits=[row for row in g["ballot"]["reviews"] if row["accept"]]
        if not edits:continue
        first=edits[0];x=first["step"];on=steps[j];off=steps[l]
        def action(z):return z['seat'],z['turn'],z["picked"],z.get("src"),z.get("kind")
        if [action(z) for z in on[:x]]!=[action(z) for z in off[:x]] or on[x]["hand"]!=off[x]["hand"] or (on[x]["picked"],off[x]["picked"])!=(first["alternative"],first["initial"]):
            counts["unmatched"].update(n=1,net=v-w);continue
        tag="source" if first.get("unbound") else "delay_"+str(first["duration"])
        obs=Counter(n=1,base=w,win=v,net=v-w,good=int(v>w),bad=int(v<w))
        if len(edits)>1:obs["later_interventions"]=1
        t=first["turn"]
        hand=lambda z:{(o,k) for o,k,_ in z["hand"]}
        later=[z for z in on[x+1:] if z["seat"]==seat]
        if tag=="source":
            traced=(hand(later[0])-hand(on[x])) if later and later[0]["turn"]==t else set()
            if traced:obs["created"]=1
            if later and later[0]["turn"]==t and any(o==u and c!=v2 for o,c in traced for u,v2 in hand(on[x])):obs["transformed"]=1
        else:
            traced={(o,k) for o,k in hand(on[x]) if o==off[x].get("src")}
            if len(traced)!=1 or off[x]["kind"]!="PlayCard":raise ValueError("reservation source")
        uses=[]
        for z in later:
            traced&=hand(z)
            age=z["turn"]-t
            if not traced:break
            if age>0:obs["held"]=1
            if age>=2:obs["held_two"]=1
            for o,k in sorted(traced):
                if o==z.get("src") or o in (z.get("mats") or ()):
                    obs["used"]=1;uses.append((age,z["kind"]))
                    if age>0:obs["cashed"]=1
                    if age>=2:obs["cashed_two"]=1
                    if age>0 and sum(r["turn"]==z["turn"] and r["kind"] in ("PlayCard","FuseCards") for r in later)>1:obs["joint"]=1
                    traced.remove((o,k))
                elif z["kind"]=="EndTurn" and o in z["playable"]:obs["kept_legal"]=1
        for name in (tag,tag+"/T"+str(t),tag+"/"+str(g["deck"+str(seat)]).zfill(2),tag+"/outcome_"+str(int((v-w)*2))):
            counts[name].update(obs)
        details.append(dict(game=j,seat=seat,role=g["deck"+str(seat)],class_=tag,turn=t,step=x,policy=v,ref=w,uses=uses,metrics=obs))
    return p,pairs,dict(counts=counts,examples=details,source=m["receipt"])

def run(target,roots):
    state={};scores={};results={}
    target.mkdir(exist_ok=True)
    for root in roots:
        p,b,w=area(root)
        state[root.name]=p;scores[root.name]=b;results[root.name]=w
        for key,counts in w["counts"].items():
            if "/" not in key:print(root.name,key,dict(counts),flush=True)
    if len(scores)==2:
        a,b=state
        x,y=state[a],state[b]
        if any(x[k]!=y[k] for k in ("seed","samples","assignment","bank","weights","hand","life","critic","engine","count")):
            raise ValueError("crossed trial mismatch")
        effects=defaultdict(Counter)
        for i,((panel,s,r),(other,t,v)) in enumerate(zip(scores[a],scores[b])):
            if panel!=other:raise ValueError("not the same deal")
            k=str(panel[1+int(panel[4])])
            for name in ("all",k):
                effects[name].update(n=1,original=r,planning=s,finishing=v,both=t,planning_delta=s-r,
                                     planning_given_finishing=t-v,finishing_given_planning=t-s,
                                     interaction=(t-v)-(s-r),unique_win=int(t==1 and max(s,r,v)==0),
                                     unique_loss=int(t==0 and min(s,r,v)==1))
        results["factorial"]=effects
        for key in ("all","8","12","13"):print("DID",key,dict(effects[key]),flush=True)
    out=target/("-".join(p.name for p in roots)+"-effects.json")
    if out.exists():raise FileExistsError(out)
    out.write_text(json.dumps(results,indent=1,ensure_ascii=False)+"\n")
    print(out.name,sha(out))
if __name__=="__main__":run(Path(sys.argv[1]),[Path(x) for x in sys.argv[2:]])

