"""Paired natural dealing. Data are evaluation-only. Never send an outcome back to a learner."""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor,wait
import hashlib
import json
from pathlib import Path
import os
import random
import re
import statistics
import subprocess
import threading
import time


def save(p,v):
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(p)


def sha(p):
    if str(p)=="neutral":return "neutral"
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def ci(points):
    rng=random.Random(819062)
    if len(points)<2:return [None,None]
    values=sorted(sum(rng.choices(points,k=len(points)))/len(points) for _ in range(5000))
    return [values[124],values[4874]]


def summary(rows):
    s=[x.get("score") for x in rows if x["known"]]
    return dict(n=len(rows),unknown=len(rows)-len(s),wins=s.count(1),draws=s.count(.5),losses=s.count(0),
                rate=sum(s)/len(s) if s else None,all_bounds=[sum(s)/len(rows),(sum(s)+len(rows)-len(s))/len(rows)])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--job",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--left",required=True)
    p.add_argument("--right",default="neutral")
    p.add_argument("--rule-bank",required=True)
    p.add_argument("--mode",choices=("raw","zero","planned-left","planned-right"),default="raw")
    p.add_argument("--count",type=int,default=392)
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--generation",type=int,default=1)
    p.add_argument("--width",type=int,default=98)
    p.add_argument("--max-steps",type=int,default=384)
    p.add_argument("--start",type=int,default=0)
    a=p.parse_args()
    if min(a.count,a.width,a.workers)<=0:raise ValueError("schedule")
    out=a.out.resolve()
    out.mkdir()
    root=Path.cwd()
    frozen=dict(seed=a.seed,count=a.count,first=a.start,mode=a.mode,workers=a.workers,width=a.width,max_steps=a.max_steps,
                roster={x.name:sha(x) for x in sorted((root/"roster").glob("*.deck.json"))},rules=sha(a.rule_bank),
                left=sha(a.left),right=sha(a.right),release=sha("files.sha256"),
                unit="shuffle; crossover scores paired before resampling; no winner attribution to individual actions",
                unknown="exclude from conditional estimate, include in bounds and denominator")
    save(out/"design.json",frozen)
    chunks=[(pos+a.start,min(a.width,a.count-pos)) for pos in range(0,a.count,a.width)]
    tick=re.compile(r'\[v8-game\] finished=(\d+) total=(\d+) won=(\d+) drawn=(\d+) lost=(\d+) unknown=(\d+)')
    start=time.monotonic()
    lock=threading.Lock()
    counts={}

    def emit(phase,workers):
        with lock:
            games,wins,draws,losses,unknown=[sum(x[i] for x in counts.values()) for i in (0,2,3,4,5)]
            save(a.job/"public.json",dict(phase=phase,generation=a.generation,workers=workers,roots=games,requested=2*a.count,
                                            games=games,wins=wins,draws=draws,losses=losses,unknown=unknown))
            print(f"[v8-eval] {phase} {games}/{2*a.count} W/D/L/U {wins}/{draws}/{losses}/{unknown} elapsed {time.monotonic()-start:.1f}",flush=True)

    def work(info):
        pos,n=info
        part=out/f"matches_{pos:06d}"
        cmd=["dotnet",str(root/"bin/DeckSearch.dll"),"--v8-open-matches",str(part),
             "--seed",str(a.seed),"--start",str(pos),"--count",str(n),"--left",a.left,"--right",a.right,
             "--mode",a.mode,"--max-steps",str(a.max_steps),"--rule-bank",a.rule_bank,"--roster-dir",str(root/"roster")]
        env=dict(os.environ,DOTNET_PROCESSOR_COUNT="1")
        with (out/f"batch_{pos:06d}.log").open("x") as lf:
            proc=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            for line in proc.stdout:
                lf.write(line);lf.flush()
                if (m:=tick.match(line)):
                    with lock:counts[pos]=list(map(int,m.groups()))
            if proc.wait()!=0: raise RuntimeError(f"match shard {pos} exited")
        cfg=json.loads((part/"frozen.json").read_text())
        if (cfg["left"]!=frozen["left"][:16] or cfg["right"]!=frozen["right"][:16] or
            cfg["count"]!=n or cfg["offset"]!=pos or cfg["seed"]!=a.seed or cfg["mode"]!=a.mode):
            raise RuntimeError("frozen policy or deal mismatch")
        return part

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        tasks=[pool.submit(work,c) for c in chunks]
        while True:
            done,pending=wait(tasks,timeout=5)
            emit("eval",sum(t.running() for t in tasks))
            if any(t.exception() is not None for t in done):
                for t in pending:t.cancel()
                for t in done:t.result()
            if not pending:break
        parts=[t.result() for t in tasks]

    rows=[json.loads(line) for part in parts for line in (part/"games.jsonl").open()]
    if len(rows)!=2*a.count: raise RuntimeError("missing game")
    points=[]
    cells=set()
    by_deck={}
    for p in range(a.count):
        x,y=rows[p*2:p*2+2]
        if (x["i"]!=p+a.start or x["lseat"]!=0 or y["lseat"]!=1 or
            any(x[t]!=y[t] for t in ("i","first","deck0","deck1","shuffle","policy_seed"))):
            raise RuntimeError("same deal was not replayed on both seats")
        cells.add((x["first"],x["deck0"],x["deck1"]))
        if x["known"] and y["known"]:points.append(.5*(x["score"]+y["score"]))
        for r in (x,y):by_deck.setdefault(r["deck"+str(r["lseat"])],[]).append(r)
    if a.count%392==0 and len(cells)!=392:raise RuntimeError("incomplete grid")
    result=dict(**summary(rows),deals=a.count,complete_deals=len(points),cells=len(cells),paired_score=statistics.mean(points) if points else None,
                paired_bootstrap_95=ci(points),by_deck={k:summary(v) for k,v in by_deck.items()},
                outputs={str(x.relative_to(out)):sha(x) for p in parts for x in p.iterdir() if x.is_file()},
                elapsed_sec=time.monotonic()-start)
    save(out/"summary.json",result)
    print("RESULT", {k:v for k,v in result.items() if k not in ("by_deck","outputs")})
    emit("done",0)


if __name__=="__main__":
    main()

