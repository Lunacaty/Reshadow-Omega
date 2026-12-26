"""Parallel natural-root collection with a fixed global schedule and fail-closed merge.
All paths below are private to one authorised V8 run. No model selection by holdout.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time


def dump(p, obj):
    q = p.with_suffix(p.suffix + ".tmp")
    q.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2)+"\n")
    q.replace(p)


def load(p):
    return json.loads(p.read_text())


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


PULSE = re.compile(r"\[v8-root\] completed=(\d+) total=(\d+) compared=(\d+) truncated=(\d+) pairs=(\d+)")
KEYS = "StartedRoots ComparedRoots ValidPairsTotal TruncatedRoots TrainableExecSamples TrainableSelectSamples FirstDivergenceSamples ConditionalAttempted ConditionalSucceeded StudentCalls OpponentCalls".split()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--job", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--count", type=int, default=1568)
    p.add_argument("--width", type=int, default=98)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--screen", type=int, default=4)
    p.add_argument("--final", type=int, default=16)
    p.add_argument("--prefix-limit", type=int, default=72)
    p.add_argument("--disable-backward-synth", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--student", type=Path)
    p.add_argument("--opponent", type=Path)
    p.add_argument("--prior-batch", type=Path)
    p.add_argument("--generation", type=int, default=1)
    p.add_argument("--start", type=int, default=0)
    a=p.parse_args()
    if min(a.count,a.width,a.workers,a.screen,a.final,a.generation)<=0 or a.start<0: p.error("invalid budgets")
    root=Path.cwd()
    out=a.out.resolve()
    out.mkdir(exist_ok=a.resume)
    j=a.job.resolve()
    parts=out/"parts"
    parts.mkdir(exist_ok=a.resume)
    roster=root/"roster"
    branches=[(i,min(a.width,a.count-i)) for i in range(0,a.count,a.width)]
    priors=sorted(a.prior_batch.glob("[0-9][0-9][0-9][0-9][0-9][0-9]/frontier")) if a.prior_batch else []
    if a.prior_batch and not priors:raise ValueError("missing prior archives")
    fixed=dict(priors=[sha(p/"archive.json") for p in priors],dll=sha(root/"bin/DeckSearch.dll"),bundle=sha(root/"files.sha256"),
               count=a.count,shard=a.width,seed=a.seed,screen=a.screen,final=a.final,prefix=a.prefix_limit,
               generation=a.generation,offset=a.start,disable=a.disable_backward_synth,
               student=sha(a.student) if a.student else None,opponent=sha(a.opponent) if a.opponent else None)
    if a.resume:
        if fixed!=load(out/"frozen.json"): raise ValueError("resumption contract changed")
    else:
        dump(out/"frozen.json",fixed)
    print("Frozen",fixed,flush=True)
    lock=threading.Lock()
    now={}
    stats={}
    start=time.monotonic()

    def public(phase,workers=0):
        with lock:
            roots, compared, trunc, pairs=[sum(r[k] for r in now.values()) for k in range(4)]
            summary={k:sum(s[k] for s in stats.values()) for k in KEYS if stats}
            summary.update(dict(generation=a.generation,phase=phase,requested=a.count,roots=roots,workers=workers,
                                ComparedRoots=compared, TruncatedRoots=trunc, ValidPairsTotal=pairs))
            # 'unknown' is not-in-comparison OR truncated; never a loss.
            summary["unknown"]=max(0,roots-compared)+trunc
            dump(j/"public.json",summary)
            print(f"[v8-batch] {phase} {roots}/{a.count} compared={compared} truncated={trunc} valid_pairs={pairs} active={workers} elapsed={time.monotonic()-start:.1f}",flush=True)

    def launch(branch):
        pos,n=branch
        d=parts/f"{pos:06d}"
        if d.exists():
            if not a.resume: raise FileExistsError(d)
            if not (d/"success.json").exists():
                d.rename(parts/f"failed_{pos:06d}_{time.time_ns()}")
            else:
                check=load(d/"success.json")
                for k,v in check.items():
                    if sha(d/k)!=v: raise ValueError(f"resume mismatch for {d.name}")
        if not d.exists():
            if shutil.disk_usage(out).free<2_500_000_000: raise OSError("scratch floor")
            d.mkdir()
            cmd=["dotnet",str(root/"bin/DeckSearch.dll"),"--v8-collect-paired",str(d),
                 "--roots",str(n),"--seed",str(a.seed),"--screen-w",str(a.screen),
                 "--final-w",str(a.final),"--prefix-limit",str(a.prefix_limit)]
            if a.disable_backward_synth: cmd+=["--disable-backward-synth"]
            if priors:cmd+=["--prior-archive",str(priors[(pos//a.width)%len(priors)])]
            if a.student: cmd+=["--student-ckpt",str(a.student)]
            if a.opponent: cmd+=["--opponent-ckpt",str(a.opponent)]
            env=dict(os.environ,V8_ROOT_START=str(pos+a.start),V8_REPORT_ROOTS="1",
                     DOTNET_PROCESSOR_COUNT="1",V8_ROSTER_DIR=str(roster))
            with (d/"process.log").open("x") as log:
                proc=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                for line in proc.stdout:
                    log.write(line)
                    if (m:=PULSE.match(line)):
                        c,t,b,u,pairs=map(int,m.groups())
                        if t!=n: raise ValueError("root schedule mismatch")
                        with lock: now[pos]=(c,b,u,pairs)
                        log.flush()
                if proc.wait()!=0: raise RuntimeError(f"shard {pos} failed")
            dump(d/"success.json",{k:sha(d/k) for k in ("experiment.json","collection_accounting.json","controller_accounting.json","rule_index.json","samples.jsonl","hidden_meta.jsonl","split_manifest.json")})
        s=load(d/"collection_accounting.json")
        if s["RequestedRoots"]!=n or s["StartedRoots"]!=n: raise ValueError("root coverage incomplete")
        m=load(d/"experiment.json")
        if m["start"]!=a.start+pos or m["count"]!=n or m["deck_count"]!=14 or m["source"]!="constructed":
            raise ValueError("roster or root offset changed")
        with lock:
            now[pos]=(n,s["ComparedRoots"],s["TruncatedRoots"],s["ValidPairsTotal"])
            stats[pos]=s
        return d

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        tasks=[pool.submit(launch,b) for b in branches]
        while True:
            done,pending=wait(tasks,timeout=6)
            public("collect",sum(t.running() for t in tasks))
            if any(t.exception() is not None for t in done):
                for t in pending: t.cancel()
                for t in done: t.result()
            if not pending: break
        ordered=[t.result() for t in tasks]
    public("freeze")
    g=out/f"gen_{a.generation:03d}"
    data=g/"data"
    if data.exists() and a.resume:
        g.rename(out/f"previous_merge_{time.time_ns()}")
    data.mkdir(parents=True)
    digest=sha(ordered[0]/"rule_index.json")
    roster_hash=load(ordered[0]/"experiment.json")["roster_hash"]
    parents=set(); cells={}; by_parent={}; by_pair={}; counters={}
    totals={k:0 for k in ("attempted_parents","screened_parents","final_parents","scheduled_worlds","both_terminal","unresolved","both_complete")}
    with (data/"samples.jsonl").open("xb") as output:
        for d in ordered:
            if sha(d/"rule_index.json")!=digest or load(d/"experiment.json")["roster_hash"]!=roster_hash:
                raise ValueError("rules or roster changed")
            for k,v in load(d/"controller_accounting.json").items():
                if k in totals: totals[k]+=v
            with (d/"hidden_meta.jsonl").open("rb") as meta:
                # Only parent and grid coverage are consumed here, never written to training tensors.
                for row in meta:
                    r=json.loads(row)
                    if r.get("stage")!="prefix":continue
                    if r["root_id"] in parents:raise ValueError("root repeated")
                    parents.add(r["root_id"])
                    notes=dict(v.split("=",1) for v in r["verification_notes"] if "=" in v)
                    cell=int(notes["cell"]); cells[cell]=cells.get(cell,0)+1
            with (d/"samples.jsonl").open("rb") as inp:
                for line in inp:
                    s=json.loads(line)
                    part=s["split"]
                    if s["contract_version"]!="v8.1-before-action":raise ValueError("wrong timing")
                    if part not in ("train","val","blind_test"):raise ValueError("split")
                    if by_parent.setdefault(s["parent_game"],part)!=part or by_pair.setdefault(s["deck_pair_hash"],part)!=part:
                        raise ValueError("heldout leakage")
                    if s["evidence_kind"]=="conditional_practice" and part!="train":raise ValueError("practice crosses split")
                    b=counters.setdefault(part,dict(rows=0,natural_routes=0,practice=0))
                    b["rows"]+=1
                    if s["evidence_kind"]=="conditional_practice":b["practice"]+=1
                    elif s["comparison_kind"]=="whole_plan" and s.get("full_plan_completed") and not s.get("used_fallback") and s["status"]=="verified":b["natural_routes"]+=1
                    output.write(line)
    if a.student and sum(v["StudentCalls"] for v in stats.values())<1:raise ValueError("no student inference")
    if a.opponent and sum(v["OpponentCalls"] for v in stats.values())<1:raise ValueError("no opponent inference")
    if len(parents)!=a.count: raise ValueError(f"missing parents: {len(parents)} of {a.count}")
    if a.count%392==0 and (len(cells)!=392 or set(cells.values())!={a.count//392}):raise ValueError("grid coverage")
    if any(not counters.get(k,{}).get("natural_routes") for k in ("train","val","blind_test")):
        raise ValueError("missing independent natural routes in split")
    shutil.copyfile(ordered[0]/"rule_index.json",data/"rule_index.json")
    dump(data/"controller_accounting.json",totals)
    dump(data/"split_manifest.json",dict(breakdown_by_split=counters))
    dump(data/"collection_accounting.json",dict(RequestedRoots=a.count,GridCellsCovered=len(cells),GridCellsTotal=392,
         **{k:sum(s[k] for s in stats.values()) for k in KEYS}))
    dump(g/"collected.json",dict(protocol=fixed,parts=[sha(p/"success.json") for p in ordered],samples=sha(data/"samples.jsonl"),
        rules=digest,roster=roster_hash,parent_count=len(parents),cells=cells,controller=totals,split=counters))
    print("MERGED",totals,counters,flush=True)
    public("done")


if __name__=="__main__":
    main()

