"""Recover actor inputs from immutable E397 prefixes; no policy or terminal replays."""
from pathlib import Path
import json,gzip,argparse,subprocess
from itertools import groupby
import numpy as np
from wave import ROSTER,save,sha
from transaction_panel import blind_prefix,profiles
def read(p):return json.loads(p.read_bytes())
def run(c):
    c.out.mkdir()
    p=c.source
    m=read(p/"protocol.json");a=read(p/"assignment.json");s=read(p/"summary.json")
    if (m["version"]!="natural-transaction-panel-66" or m["split"]!="train" or
        m["assignment"]!=sha(p/"assignment.json") or s["receipt"]!=sha(p/"arena/games.jsonl") or
        s["tape"]!=sha(p/"transactions.npz") or s["completed"]!=s["starts"] or s["unknown"]):
        raise ValueError("requires sealed training-only panels")
    def progress(phase,i):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=i,requested=s["starts"],workers=1))
    progress("collect",0)
    games={r["id"]:r for r in map(json.loads,(p/"arena/games.jsonl").open())}
    def group(x):
        if "game" in x:return x["game"]
        b=x["stamp"];return 2*b["i"]+b["lseat"]
    keys=("step","turn","first","alternative","pre_hash","subject","window","created","changed")
    reached={};prefixes={};checked={}
    with gzip.open(p/"arena/private_steps.jsonl.gz","rb") as fp:
        for j,it in groupby(map(json.loads,fp),group):
            g=games[j];b=g["panel"];at=b["step"];rows=list(it)
            if j in checked or sum("stamp" in r for r in rows)!=g["step"]:raise ValueError("split action file")
            checked[j]=blind_prefix(j,rows,at)
            if j%4 or at<0:continue
            line=[];real_entry=None
            for row in rows:
                x=row.get("stamp",row)
                if "stamp" in row and x["turn"]==b["turn"] and x["seat"]==g["lseat"] and real_entry is None:
                    real_entry=x["step"]
                if "stamp" in row and x["step"]==at:
                    if x["picked"]!=b["first"] or x["seat"]!=g["lseat"] or x["turn"]!=b["turn"]:
                        raise ValueError("bad intervention")
                    break
                line.append([x["step"],x["seat"],x["legal"],x["picked"],"stamp" not in row])
            if real_entry is None or real_entry>=at:raise ValueError("not a changed resource window")
            prefixes[j//4]=dict(index=j//4,step=at,turn=b["turn"],seat=g["lseat"],hash=b["pre_hash"],
                  entry=real_entry,d0=g["deck0"],d1=g["deck1"],shuffle=g["shuffle"],first=g["first"],prefix=line)
    if set(checked)!=set(games):raise ValueError("missing outcomes")
    scores=[];cursor=0
    for i,seat in enumerate(a["seat"]):
        group=[games[4*i+j] for j in range(4)]
        origin={(g["shuffle"],g["deck0"],g["deck1"],g["first"],g["lseat"]) for g in group}
        views={tuple(g["panel"][k] for k in keys) for g in group}
        if (len(origin)!=1 or len(views)!=1 or len({checked[4*i+j] for j in range(4)})!=1 or
           any(g["lseat"]!=seat or g["panel"]["arm"]!=j or not g["known"] for j,g in enumerate(group))):
            raise ValueError("actual prefix drift")
        v=[.5 if g["winner"]==-2 else float(g["winner"]==seat) for g in group]
        if i not in prefixes:
            if len(set(v))!=1:raise ValueError("untreated drift")
            continue
        cursor+=int(len({g["panel"]["entry_step"] for g in group})>1)
        scores.append(v);reached[i]=[g["panel"] for g in group]
    ids=np.array(sorted(reached));v=np.asarray(scores)
    if len(ids)!=s["matched"]+s["misaligned"] or cursor!=s["misaligned"]:
        raise ValueError("only a shifting final-turn cursor can be corrected")
    progress("collect",len(a["seat"])-len(ids))
    ledger=c.out/"reconstruction.jsonl";wire=c.out/"observations.bin"
    with ledger.open("x") as fp:
        for i in ids:fp.write(json.dumps(prefixes[i])+"\n")
    subprocess.run(["dotnet","bin/DeckSearch.dll","--v8-wave","--panel-prefix",str(ledger),
                    "--table",str(p/"semantics.bin"),"--roster",ROSTER,"--rules",m["bank"],
                    "--seed",str(m["seed"]),"--roster-dir","roster","--out",str(wire)],check=True)
    g=[];x=[];n=[];pa=[];pb=[];obj=[]
    with wire.open("rb") as fp:
        for i in ids:
            index,e,moves=np.frombuffer(fp.read(12),"<i4")
            if index!=i or min(e,moves)<1 or max(e,moves)>4096:raise ValueError("bad row")
            length=16+52*e+172*moves
            z=np.frombuffer(fp.read(length*4),"<f4").astype("f2")
            entities=z[16:16+52*e].reshape(e,52)
            actions=z[16+52*e:].reshape(moves,172)
            b=reached[i][0];r=b["subject"]
            if not 0<=r<e or (entities[r,:2]<=0).any():raise ValueError("subject not in hand")
            g.append(z[:16]);x.append(entities);n.append(e);obj.append(entities[r])
            pa.append(actions[b["first"]]);pb.append(actions[b["alternative"]])
        if fp.read():raise ValueError("extra prefix")
    def panel(k):return np.array([[q[k] for q in reached[i]] for i in ids])
    allrows=dict(index=ids,g=np.stack(g),x=np.concatenate(x),count=np.array(n),primary=np.stack(pa),
          secondary=np.stack(pb),asset=np.stack(obj),scores=v,turn=panel("turn")[:,0],spent=panel("spent"),
          extra=panel("extra"),adaptive=panel("superseded"),created=panel("created")[:,0])
    with np.load(p/"transactions.npz",allow_pickle=False) as old:
        same=np.isin(ids,old["index"])
        if same.sum()!=s["matched"]:raise ValueError("lost rows")
        for k in old.files:
            selector=same if k!="x" else np.repeat(same,n)
            if not np.array_equal(old[k],allrows[k][selector]):raise ValueError("wire differs from sealed subset "+k)
    out=c.out/"transactions.npz"
    np.savez_compressed(out,**allrows)
    net=dict(version="immutable-panel-inputs-70",seed=m["seed"],split="train",source=sha(p/"summary.json"),
          source_receipt=s["receipt"],rows_kept=s["matched"],recovered=cursor,matched=len(ids),
          starts=s["starts"],games=s["games"],hashes_verified=len(ids),entry_derived_from="first owner action in this turn",
          distinct=int((v.max(1)>v.min(1)).sum()),changed_item=int(panel("changed")[:,0].sum()),
          new_item=int(panel("created")[:,0].sum()),positive_only_with_wait=int(((v[:,:2].max(1)==0)&(v[:,2:].max(1)>0)).sum()),
          positive_only_two=int(((v[:,:3].max(1)==0)&(v[:,3]==1)).sum()),
          effects=profiles(v,np.ones(len(ids),bool)),blocked=(panel("extra")>0).sum(0).tolist(),
          second_turn_blocked=int((panel("later")[:,3]>0).sum()),spent_later=(panel("spent")>0).sum(0).tolist(),
          spent_two=(panel("spent")>1).sum(0).tolist(),tape=sha(out),ledger=sha(ledger),wire=sha(wire),
          original_game_log=sha(p/"arena/private_steps.jsonl.gz"),engine=sha("bin/DeckSearch.dll"))
    save(c.out/"summary.json",net);progress("done",s["starts"])
    print("MATCHED",len(ids),net["distinct"],net["effects"])
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","source"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--generation",type=int,required=True)
    run(p.parse_args())
