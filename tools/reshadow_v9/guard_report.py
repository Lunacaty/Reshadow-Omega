"""Diagnostic only: matched terminal records after a partial number of
schedule rotations. Does not reconstruct labels or certify a training input."""
from pathlib import Path
from collections import Counter
import argparse,json,gzip,hashlib
def visible_prefix(rows):
    # Tape-local IDs are allocated when recording, not the engine timeline.
    # Preserve distinctness and continuity *across* menus. A bijective
    # rename is allowed; merging IDs or sorting duplicate cards is not.
    known={}
    def zone(a,w):
        if len(a)%w:raise ValueError("truncated public entity")
        return [(known.setdefault(a[i],len(known)),*a[i+1:i+w])for i in range(0,len(a),w)]
    return [(r["turn"],r["pp"],r["hp"],r["foe"],r["legal"],r["raw"],
             zone(r["hand"],3),zone(r["field"],4),zone(r["opposing"],4)) for r in rows]

def inspect(d):
    def read(name):return json.loads((d/name).read_bytes())
    plan=read("plan.json");proto=read("wave/protocol.json")
    cost=read("wave/wave_accounting.json");roster=read("wave/isolated_arms.json")
    k=proto["mechanism_cells"];n=plan["starts"];m=n//k*k
    if not (n==proto["count"]==cost["complete_prefix"]==roster["accepted_parent_prefix"] and
            proto["guarded_sources"] and proto["full_program"] and proto["mode"]=="natural" and
            proto["split"]=="train" and proto["seed_domain"]==0 and
            n>m>0 and plan["intervention"]=="requirement/1"):
        raise ValueError("not a partial rotation")
    roles=(5,7,8,9)
    def idx(rows):
        keys={(i["parent"],i["role"]):i for i in rows}
        if len(keys)!=len(rows)or set(keys)!={(p,r)for p in range(n)for r in roles}:
            raise ValueError("bad treatment count")
        return keys
    obs=idx(roster["rows"]);meta=idx(cost["axis_rows"])
    def key(p,r):
        x=obs[p,r];return (x["deck"],x["other"],x["first"])
    cell_order=[key(i,5)for i in range(k)]
    if len(set(cell_order))!=k:raise ValueError("rotations are not unique")
    if len(set(obs[p,5]["opening_sha256"]for p in range(n)))!=n:raise ValueError("reused opening")
    games={}
    with gzip.open(d/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as f:
        for line in f:
            rec=json.loads(line);p,r=rec["parent"],rec["role"];a=meta[p,r];g=a["gate"]
            rows=rec["rows"];moves=[x["b"]for x in rows]
            if not (key(p,r)==cell_order[p%k] and obs[p,r]["opening_sha256"]==obs[p,5]["opening_sha256"]
                     and (p,r)not in games and a["subsets"]==a["eligible"]>0 and a["solver"] and a["axis"]
                     and a["pressure"]==(r in (8,9)) and g["enabled"]==(r in (7,9))
                     and 0<=g["matched"]<=g["created"]<=g["played"] and 0<=g["below"]<=g["played"]-g["matched"]
                     and moves[0]["move"]=="Mulligan" and len(rows)==a["asked"]+a["forced"]
                     and a["edits"]==sum(x["pick"]!=x["raw"]for x in moves)
                     and [(z["turn"],z["pick"],"guard-"+z["reason"])for z in g["changes"]]==[
                         (x["turn"],x["pick"],x["why"])for x in moves if x["why"].startswith("guard-")]):
                raise ValueError("improper audit row")
            games[p,r]=moves
    if games.keys()!=obs.keys():raise ValueError("incomplete tape")
    def summary(roots):
        audit={}
        for l,r in ((5,7),(8,9)):
            t=Counter();before=Counter();after=Counter()
            for p in roots:
                left=games[p,l];right=games[p,r];a=obs[p,l];b=obs[p,r]
                x,y=a["score"],b["score"]
                j=next((i for i,(m0,m1)in enumerate(zip(left,right))if m0["pick"]!=m1["pick"]),None)
                if j is None:
                    t["same"]+=1
                    t["mismatch"]+=x!=y or len(left)!=len(right)
                else:
                    t["changed"]+=1
                    t["unbound"]+=not (right[j]["why"].startswith("guard-") and
                        visible_prefix(left[:j+1])==visible_prefix(right[:j+1]))
                if a["unknown"] or b["unknown"] or x not in (0,.5,1) or y not in (0,.5,1):
                    t["unknown"]+=1;continue
                t["before"]+=x;t["after"]+=y;t["gain"]+=y-x;t["up"]+=y>x;t["down"]+=x>y
                for q,u,c in ((l,a,before),(r,b,after)):
                    g=meta[p,q]["gate"]
                    for f in ("played","below","matched","created"):c[f]+=g[f]
                    c["produced"]+=g["matched"]>0;c["edited"]+=bool(g["changes"])
                    z=u.get("mechanism")or{}
                    for f in ("held_zero_two","spent_zero_after_two","zero_cashed_two","same_insect_replayed","both_and_from20"):
                        c[f]+=bool(z.get(f))
            audit[f"{l}:{r}"]=dict(paired=dict(t),old=dict(before),new=dict(after))
        return audit
    def by_deck(roots):
        deck=sorted({key(p,5)[0]for p in roots})
        return {q:dict(n=len(z),groups=summary(z))for q in deck if(z:=[p for p in roots if key(p,5)[0]==q])}
    return dict(schema=1,diagnostic_only=True,release_training=False,full_rotations=m//k,cells=k,
       main=summary(range(m)),extra=summary(range(m,n)),all=summary(range(n)),deck=by_deck(range(m)),
       sha={x:hashlib.sha256((d/x).read_bytes()).hexdigest()for x in
            ["wave/isolated_arms.json","wave/wave_accounting.json","wave/public_lines.jsonl.gz","plan.json","wave/protocol.json"]})
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("job",type=Path)
    print(json.dumps(inspect(p.parse_args().job),indent=2))
