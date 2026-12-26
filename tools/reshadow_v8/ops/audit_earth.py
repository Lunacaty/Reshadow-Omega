"""Read-only mixed-rune observer for sealed V8 receipts. Do not import in an actor."""
import json,gzip,re,io,hashlib,tarfile,argparse
from collections import Counter,defaultdict
from pathlib import Path
R,S,A,K=10104120,10134310,10134120,10134110
REG=re.compile(rb'^(?:\{"game":(\d+)|\{"stamp":\{"i":(\d+),"lseat":(\d+))')

def summarize(get):
    assignment=json.loads(get("assignment.json"))
    summary=json.loads(get("summary.json"))
    ticket=get("arena/games.jsonl")
    if hashlib.sha256(ticket).hexdigest()!=summary["receipt"]:raise ValueError("receipt mismatch")
    side={v:k for k in ("base","active") for v in assignment[k]}
    games={g["id"]:g for g in map(json.loads,ticket.splitlines()) if g["deck"+str(g["lseat"])]==4}
    seats=assignment["seat"]
    if not all(g["lseat"]==seats[i//2] for i,g in games.items()):raise ValueError("orientation mismatch")
    store=defaultdict(list);count=defaultdict(Counter);found=[]
    with gzip.open(io.BytesIO(get("arena/private_steps.jsonl.gz"))) as f:
        for line in f:
            m=REG.match(line)
            if not m:raise ValueError("bad stamp")
            idx=int(m[1]) if m[1] else int(m[2])*2+int(m[3])
            if idx in games:store[idx].append(json.loads(line))
    for i,g in games.items():
        events=store[i]
        if sum("stamp" in ev for ev in events)!=g["step"]:raise ValueError("incomplete route")
        j=g["lseat"]
        z=Counter(n=1,w=int(g["winner"]==j),d=int(g["winner"]==-2))
        turns=defaultdict(list)
        for e in events:
            if e.get('stamp',{}).get('seat')==j:turns[e['stamp']['turn']].append(e)
        for t,entries in turns.items():
            b=entries[0]["stamp"]
            if t==5 and "life" in b.get("position",{}):
                z["hp5"]=b["position"]["life"];z["n5"]=1
            ten=b["pp"]==10
            if ten:z["ten"]=1
            play=[]
            for ev in entries:
                x=ev["stamp"]
                held={v for _,v,_ in x["hand"]}
                if ten and {R,S}<=held:z["dual"]=1
                if x["kind"]=="PlayCard":play.append(x["card"])
            for cid,key in ((A,"anne"),(K,"kuon"),(S,"over"),(R,"lord")):
                if cid in play:z[key]=1
            if R in play and S in play[play.index(R)+1:]:
                z["chain"]=1
                if ten:z["chain10"]=1
                v=entries[-1]
                won=g["winner"]==j and v["terminal"] and v["after"]<=0
                if won and ten:z["closed10"]=1
                found.append([i,side[i],t,b["pp"],b["start_enemy"],v["after"],bool(won),bool(g["winner"]==j)])
        count[side[i]].update(z)
    return dict(counts=count,chains=found)

def local(archive,prefix):
    with tarfile.open(archive,'r:gz') as t:
        return summarize(lambda name:t.extractfile(prefix+"/"+name).read())
def cloud(path):
    return summarize(lambda name:(path/name).read_bytes())

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("roots",type=Path,nargs="+");c=p.parse_args()
    for d in c.roots:print(d.name,json.dumps(cloud(d)))
