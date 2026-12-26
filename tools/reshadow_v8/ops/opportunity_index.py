"""Build a pure training replay index of real decision opportunities.

Only the engine's already offered public alternatives create a revisit.
A prior score, the terminal result, actual later choice, target card, deck,
fresh draw or counterfactual outcome is never a sampling key. Each opening
contributes at most once, preferring the original branch before variants.
"""
from pathlib import Path
from itertools import groupby
import argparse,gzip,hashlib,json
import numpy as np
from wave import save,sha


def visible_key(x):
    # Keep the commitment separate from policy inputs. Exclude the selected
    # action and any tactical forecasts of a win in the source trajectory.
    data={k:x.get(k) for k in ("seat","turn","legal","pp","combo","hp","bonus","position",
                               "offered","playable","hand","forecast","zero","maxpp")}
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def public_relation(sources,anchor):
    # The graph identifies repeated public *objects* with more than one
    # successor somewhere in training, not specific desired outcomes.
    # It is used to avoid replaying obviously inapplicable material menus.
    # Engine-side grouping of the ACTUAL legal alternatives is authoritative.
    edges={}
    for path in sources:
        meta=json.loads((path/"protocol.json").read_text())
        if meta["split"]!="train" or meta["actor"]!=anchor or not meta["extended"]:
            raise ValueError("non-training source")
        with gzip.open(path/"arena/private_steps.jsonl.gz","rb") as f:
            for line in f:
                if b'"product":' not in line or b'"product":null' in line:continue
                event=json.loads(line);result=event.get("product")
                if result is None:continue
                origin=event["stamp"].get("card")
                if origin is not None and origin!=result:edges.setdefault(origin,set()).add(result)
    return {k:v for k,v in edges.items() if len(v)>1}


def gather(path,anchor,graph=None):
    meta=json.loads((path/"protocol.json").read_text())
    if not(meta["split"]=="train" and meta["actor"]==anchor and meta["extended"]):
        raise ValueError("non-training source")
    arena=path/"arena"
    design=json.loads((arena/"design.json").read_text())
    b=meta.get("world_branches",meta["branches"])
    if (design["mode"] not in ("frontier","prospective") or design.get("revisit")
        or design["offset"] or design["siblings"]!=b or design["count"]!=meta["roots"]
        or meta["seed"]!=design["seed"] or design["train_cells"]!=272
        or meta["bank"]!=design["rules"]):raise ValueError("invalid design")
    data=path/"programs.json"
    if sha(data)!=meta["programs"]:raise ValueError("uncommitted seats")
    seat=json.loads(data.read_text())["seat"]
    def group(t):return t["game"] if "game" in t else t["stamp"]["i"]*b+t["stamp"]["lseat"]
    found={}
    with gzip.open(arena/"private_steps.jsonl.gz","rt") as f:
        for gid,game in groupby(map(json.loads,f),group):
            i,arm=divmod(gid,b)
            if arm>=meta["branches"]:raise ValueError("synthetic world in physical log")
            if i in found and arm>=found[i]["arm"]:continue
            owner=seat[i]
            history=[]
            for row in game:
                x=row.get("stamp",row)
                different=len(set(x.get("forecast") or []))
                if graph is not None and different>=2 and x["seat"]==owner:
                    possible=set(x.get("forecast") or [])
                    different=max((len(graph.get(k,set())&possible) for _,k,_ in x.get("hand",[])),default=0)
                if "stamp" in row and x["seat"]==owner and different>=2:
                    found[i]=dict(seed=meta["seed"],opening=i,seat=owner,step=x["step"],kind=min(3,different),
                      src=path.name,arm=arm,prefix=history,visible=visible_key(x),alternatives=different)
                    break
                history.append([x["seat"],x["turn"],x["legal"],x["picked"]])
    records=[found[i] for i in sorted(found)]
    receipt=dict(src=path.name,seed=meta["seed"],count=meta["roots"],eligible=len(records),
               two=sum(x["kind"]==2 for x in records),three=sum(x["kind"]==3 for x in records),
               rules=design["rules"],roster=design["roster"],steps=sha(arena/"private_steps.jsonl.gz"))
    return records,receipt


def index(c):
    c.out.mkdir()
    origins=[];receipt=[];anchor=sha(c.init)
    graph=public_relation(c.sources,anchor) if c.grouped else None
    if c.grouped:
        print("PUBLIC LINKS",len(graph),sorted(map(len,graph.values())),flush=True)
        if not graph:raise ValueError("no observed multi-successor subjects")
    for i,src in enumerate(c.sources):
        ss,r=gather(src,anchor,graph)
        origins+=ss;receipt.append(r)
        print("ELIGIBLE",r["src"],r["count"],r["two"],r["three"],flush=True)
        save(c.job/"public.json",dict(phase="collect",roots=i+1,requested=len(c.sources),steps=len(origins)))
    if len({x["seed"] for x in receipt})!=len(receipt) or len({x["rules"] for x in receipt})!=1 or \
       len({x["roster"] for x in receipt})!=1:raise ValueError("mixed rules or repeated opening")
    p=c.out/"prefixes.json.gz"
    with gzip.open(p,"wt") as f:json.dump(origins,f,separators=(",",":"))
    save(c.out/"manifest.json",dict(schema="public-transaction-prefix-v1",actor=anchor,training_only=True,
         source=sha(__file__),same_source=c.grouped,cohorts=receipt,count=len(origins),sha=sha(p)))
    save(c.job/"public.json",dict(phase="done",roots=i+1,requested=len(c.sources),steps=len(origins)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--sources",nargs="+",type=Path,required=True)
    p.add_argument("--grouped",action="store_true")
    index(p.parse_args())

