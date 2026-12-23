"""Object-bound, actor-visible route certificates from sealed self-play.
A link says an actual prepared object was later read/converted, not that we
know the counterfactual value of that card. Counterfactual credit stays at
the matched prefixes produced by the engine, separate from this proof.
"""
from collections import defaultdict,Counter,deque
from pathlib import Path
import hashlib
import gzip,json,argparse

def view(values,n):
    if len(values)%n:raise ValueError("invalid visible list")
    data={k:v for k,*v in zip(*[iter(values)]*n)}
    if len(data)*n!=len(values)or any(k<=0 or v[0]<=0 for k,v in data.items()):
        raise ValueError("bad actor-visible mention")
    return data

def paths(rows):
    parents=defaultdict(list)
    history={}
    stages= {}
    tips=[]
    last_epoch=None;last_turn=-1
    for j,r in enumerate(rows):
        b=r["b"];turn=int(b["turn"]);epoch=b["epoch"]
        if turn<last_turn or j==0 and turn!=0:raise ValueError("nonmonotone actor trace")
        if epoch!=last_epoch:
            # Hand identities can persist across named deck replacement.
            # The deck promise, not the unchanged card instance, expired.
            history={k:v for k,v in history.items()if v[2] in ("hand","field")}
        last_epoch,last_turn=epoch,turn
        if not turn:continue
        pre,post=view(b["hand"],3),view(r["next"],3)
        board,later=view(b["field"],4),view(r["field"],4)
        # Only witnessed consecutive visible object IDs are a match.
        # Names, guesses about deck draws or player's hidden seat cannot
        # bridge the same card used and obtained again later.
        touch={}
        src=b["src"];action=b["move"]
        if src in pre and src not in post and action in ("PlayCard","FuseCards"):
            touch[src]="host" if action=="FuseCards"else "cast"
        if src in pre and src in post and pre[src][0]!=post[src][0]and action=="FuseCards":
            touch[src]="host"
        if src in board and action in ("Attack","EngageAmulet","Evolve","SuperEvolve"):
            touch[src]="active"
        if action=="FuseCards":
            for u in b["mats"]or ():
                if u in pre and u not in post:touch[u]="material"
        # A public target by itself is not a proof of copying. The original
        # kept its identity and an exact matching face arrived in play.
        news={v[0] for u,v in later.items()if u not in board}
        if action=="SelectTarget":
            for u in b.get("choice")or ():
                if u in pre and u in post and pre[u][0]==post[u][0] and pre[u][0]in news:
                    touch[u]="retained-copy"
        # Preserve a causal edge through fused transformations and sources
        # that generated a watched resource. Pre-existing objects don't get
        # false provenance from being incidentally in the same frame.
        for u,k in touch.items():
            record=history.get(u)
            if record is None:continue
            i,t,zone,face=record
            de=(pre if zone=="hand"else board).get(u)
            if de and de[0]==face and i<j:parents[j].append((i,u,k,turn-t))
        stages[j]=dict(turn=turn,act=action,expert=b['raw']!=b['pick'],cost=b["pp"]-r["pp"],
            resolve=r["epoch"]!=epoch, face_damage=max(b["foe"]-r["foe"],0), slots=tuple(pre), refs=touch)
        new={**{u:("hand",v[0])for u,v in post.items()},**{u:("field",v[0])for u,v in later.items()}}
        for u in set(history)-set(new):history.pop(u)
        for u,(z,face)in new.items():
            going=post.get(u)if z=="hand"else later.get(u)
            was=(pre if z=="hand"else board).get(u)
            if was is None or was[0]!=face:
                # Record transfer but don't cross link to an absent entity
                # of the same face. A cloned object is a distinct vertex.
                if u not in touch and u in pre and z=="field":
                    continue
                history[u]=(j,turn,z,face)
            elif z=="hand" and going[1]<was[1]:
                history[u]=(j,turn,z,face)
            elif u not in history:
                # First owner-visible sighting: it existed at this menu
                # but no specific prior action is credited.
                history[u]=(j,turn,z,face)
        if r["epoch"]!=epoch:tips.append((j,"pool-transition"))
        if action=="FuseCards" and any(z=="material"for z in touch.values()):
            tips.append((j,"conversion"))
        if "retained-copy"in touch.values():tips.append((j,"copy-with-original"))
        if b["foe"]>0 and r["foe"]<=0:tips.append((j,"terminal-pressure"))

    for stop,tip in tips:
        seen={stop};queue=deque([stop]);edges=[]
        while queue:
            k=queue.popleft()
            for i,u,kind,dt in parents[k]:
                if i>=k:raise ValueError("forward resource edge")
                edges.append([i,k,u,kind,dt])
                if i not in seen:seen.add(i);queue.append(i)
        if tip=="terminal-pressure":
            before=[j for j,s in stages.items()if j<stop and s["turn"]==stages[stop]["turn"]and s["face_damage"]>0]
            queue.extend(j for j in before if j not in seen);seen.update(before)
            while queue:
                k=queue.popleft()
                for i,u,kind,dt in parents[k]:
                    edges.append([i,k,u,kind,dt])
                    if i not in seen:seen.add(i);queue.append(i)
        if not edges or not any(x[-1]>0 for x in edges):continue
        days={stages[j]["turn"]for j in seen}
        ops={j:stages[j]["act"]for j in sorted(seen)}
        yield dict(kind=tip,begin=min(seen),end=stop,steps=sorted(seen),edges=edges,ops=ops,
                   interval=[min(days),max(days)],span=max(days)-min(days),
                   nudges=sum(stages[j]["expert"]for j in seen),damage=sum(stages[j]["face_damage"]for j in seen))

def certify(root,signature):
    p=root/'outcome.json';b=p.read_bytes()
    if hashlib.sha256(b).hexdigest()!=signature:raise ValueError("not sealed")
    outcome=json.loads(b);f=root/'wave/protocol.json'
    proto=json.loads(f.read_bytes())
    if proto["split"]!="train"or proto["seed_domain"]!=0 or not proto.get("route_slate"):raise ValueError("not in training domain")
    tracks={"episodes.json","wave/public_lines.jsonl.gz","wave/protocol.json","wave/isolated_arms.json"}
    for k in tracks:
        q=(root/k).resolve()
        if not q.is_relative_to(root.resolve())or hashlib.sha256(q.read_bytes()).hexdigest()!=outcome["sha"][k]:
            raise ValueError("source drift")
    groups={x["parent"]:x for x in json.loads((root/'episodes.json').read_bytes())}
    result={};stats=Counter()
    with gzip.open(root/'wave/public_lines.jsonl.gz','rt',encoding='utf8')as f:
        for line in f:
            row=json.loads(line);i=row["parent"];a=row["role"]
            if i not in groups:continue
            g=groups[i]
            if a not in (5,6,7,8)or (i,a)in result:raise ValueError("foreign branch")
            q=list(paths(row["rows"]))
            result[i,a]=q
            for w in q:
                stats[f"{a}/{w['kind']}"]+=1
                if len(w["steps"])>=5:stats[f"{a}/five"]+=1
    if set(result)!={(i,a)for i in groups for a in (5,6,7,8)}:raise ValueError("trace incomplete")
    training=[]
    for i,g in groups.items():
        vals=g["scores"];roots=[result[i,a]for a in (5,6,7,8)]
        full,base,one,alternative=roots[1],roots[0],roots[2],roots[3]
        good=vals[1]>vals[0] and vals[1]>vals[2]
        bad=vals[1]<vals[0] and vals[1]<vals[2]
        if not(good or bad)or not full:continue
        longest=max(full,key=lambda q:(len(q["steps"]),q["span"],q["damage"]))
        training.append(dict(parent=i,deck=g["deck"],score=vals,evidence=longest,suffix=1 if good else -1))
    return stats,training

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,required=True);ap.add_argument("--seal",required=True)
    ap.add_argument("--output",type=Path)
    a=ap.parse_args();r,x=certify(a.source,a.seal)
    print(json.dumps(dict(definite_links=r,linked_contrasts=len(x),
         positive=sum(q["suffix"]==1 for q in x),negative=sum(q["suffix"]<0 for q in x))))
    if a.output:
        with a.output.open("x",encoding="utf8")as f:json.dump(dict(source=a.seal,rows=x),f,indent=2)
