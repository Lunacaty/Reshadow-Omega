"""Run trajectory self-play generations on the allocated host.

One immutable intake per optimizer pass. The model is updated on that
intake plus recent trajectory families. Neither this supervisor nor the
learner consumes diagnostic skill counters or any independent evaluation.
A completed generation can be copied safely while its successor runs.
"""
import argparse,sys,os,shutil,subprocess,hashlib,time,json,fcntl
from pathlib import Path

HERE=Path(__file__).resolve().parent
MI=1024*1024
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(MI),b""):h.update(b)
    return h.hexdigest()

def write(p,data):
    tmp=p.with_name(p.name+".pending")
    with tmp.open("w",encoding="utf8") as f:
        json.dump(data,f,sort_keys=True,allow_nan=False,indent=1)
        f.flush();os.fsync(f.fileno())
    tmp.replace(p)
def read(p):return json.loads(p.read_text())
def log(name,**v):print(json.dumps(dict(utc=int(time.time()),event=name,**v),sort_keys=True),flush=True)
def stop(c):
    if (c.job/"STOP").exists() or (c.job.parents[1]/"astra_storage02/STOP").exists():
        log("requested_stop");raise SystemExit(0)

def space(c):
    return [shutil.disk_usage(p).free//MI for p in (c.job,c.out)]
def available(c,g,stage):
    for i in range(16):
        stop(c)
        b,t=space(c)
        if b>650 and t>(710 if stage=="collect" else 420):return
        log("capacity",generation=g,phase=stage,free=[b,t])
        if i%4==0:
            guard=c.job.parents[1]/"astra_storage02/storage_care.py"
            if guard.is_file():
                subprocess.run([sys.executable,"-B","-c","from storage_care import care;care()"],
                        cwd=guard.parent,timeout=180)
        time.sleep(20)
    raise RuntimeError("storage guard requires additional verified archive receipts")

def phase(c,g,stage,script,make):
    key=f"g{g:03}_{stage}"
    record=c.job/(key+".seal.json")
    if record.is_file():
        r=read(record)
        p=c.out/r["directory"]
        if p.parent!=c.out or r["hash"]!=sha(p/"summary.json") or r["source"]!=sha(HERE/script):
            raise ValueError(key+" stage mismatch")
        return p
    for attempt in range(1,4):
        dest=c.out/f"{key}_{attempt}"
        trace=c.job/(dest.name+".log")
        if dest.exists() or trace.exists():continue
        available(c,g,stage)
        args=[sys.executable,"-B",str(HERE/script),"--job",str(c.job),"--out",str(dest),
              "--bank",str(c.bank),"--direct",str(c.direct),"--finish",str(c.finish),
              "--generation",str(g),*map(str,make(attempt))]
        write(c.job/(dest.name+".argv.json"),args)
        log("start",stage=key,attempt=attempt,space=space(c))
        with trace.open("x") as out:
            try:
                result=subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,timeout=2100)
                code=result.returncode
            except subprocess.TimeoutExpired:code=124
        stop(c)
        if code or not (dest/"summary.json").is_file():
            tail=trace.read_bytes()[-2000:].lower()
            transient=(code in (-9,137,124) or any(t in tail for t in (
                b"out of memory",b"no space left",b"timeout",b"broken pipe",b"outofmemory")))
            log("interrupted",phase=key,code=code,retry=bool(transient),attempt=attempt)
            if not transient:raise RuntimeError(str(trace.name))
            continue
        s=read(dest/"summary.json")
        if stage=="collect":
            if (s["data"]!=sha(dest/"field.npz") or s["receipt"]!=sha(dest/"arena/games.jsonl")
                    or s["unknown"] or s["complete"]!=c.count):
                raise ValueError("incomplete intake")
            receipt=dict(net=s["net"],changed=s["changed"],edits=s["edits"],joint=s["multi_gains"])
        else:
            if not s["optimizer"] or s["sha"]!=sha(dest/"field.pt"):raise ValueError("checkpoint")
            receipt=dict(file=s["sha"],gain=s["gain"])
        write(record,dict(directory=dest.name,hash=sha(dest/"summary.json"),source=sha(HERE/script),result=receipt))
        log("commit",stage=key,result=receipt)
        return dest
    raise RuntimeError("failed retry frontier "+key)
def run(c):
    c.out.mkdir(exist_ok=True)
    if HERE!=c.job.resolve() or c.out.name!=c.job.name:raise ValueError("job directory")
    lock=(c.job/"generation.lock").open("a+")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    seed_policy=c.first/"field.pt"
    intake=read(c.initial/"summary.json")
    initial=read(c.first/"summary.json")
    if initial["generation"]!=1 or initial["sha"]!=sha(seed_policy) or initial["inputs"][-1]["hash"]!=intake["data"]:
        raise ValueError("unexpected parent")
    contract=dict(version="paired-trajectory-cycle-1",start=2,stop=c.stop,roots=c.count,seed=c.seed,
         training=c.steps,spread=c.spread,workers=c.workers,lanes=c.lanes,
         start_model=initial["sha"],source=intake["data"],
         members={name:sha(HERE/name) for name in ("packet_learn.py","packet_field.py","packet_rollout.py","packet_cycle.py")},
         public=sha(c.direct),finish=sha(c.finish),bank=sha(c.bank),rivals=[sha(p) for p in c.rivals],
         selection="fixed horizon, use every complete parent, no held-out tasks consulted")
    recipe=c.job/"contract.json"
    if recipe.exists() and read(recipe)!=contract:raise ValueError("resume must preserve contract")
    if not recipe.exists():write(recipe,contract)
    memory=[c.initial];previous=seed_policy
    ledger=[];scale=c.spread
    for gen in range(2,c.stop+1):
        stop(c)
        base=c.seed+gen*3137
        def collect(attempt):
            return ["--seed",base,"--count",c.count,
                    "--lanes",max(154,c.lanes//attempt),"--workers",max(3,c.workers-attempt+1),
                    "--rivals",*c.rivals,"--spread",round(scale,4),"--policy",previous]
        incoming=phase(c,gen,"collect","packet_rollout.py",collect)
        row=read(incoming/"summary.json")
        cfg=read(incoming/"protocol.json")
        if (cfg["parent"]!=sha(previous) or cfg["seed"]!=base or cfg["split"]!="train"
             or cfg["generation"]!=gen):raise ValueError("roll-in ancestry")
        memory.append(incoming)
        def learn(attempt):
            return ["--seed",base+1000,"--steps",c.steps,"--width",128,
                    "--inputs",*memory[-3:],"--rate",.00028,"--resume",previous]
        trained=phase(c,gen,"learn","packet_learn.py",learn)
        report=read(trained/"summary.json")
        weight=trained/"field.pt"
        digest=sha(weight)
        if report["sha"]!=digest or report["inputs"][-1]["hash"]!=row["data"]:
            raise ValueError("learning ancestry")
        archive=c.job/f"field_{gen:03}.pt"
        if not archive.exists():
            temp=archive.with_suffix(".pending")
            shutil.copyfile(weight,temp)
            if sha(temp)!=digest:raise ValueError("copy drift")
            temp.replace(archive)
        if sha(archive)!=digest:raise ValueError("weight drift")
        # Feedback changes exploration variance only. Target a nontrivial
        # number of turns reached with a common action preference; it cannot
        # provide a reward for particular actions or an outcome.
        moved=sum(row["edits"][2:])/(4*max(1,row["eligible"]))
        scale=max(.35,min(2.4,scale*min(1.32,max(.74,(3.15/max(.25,moved))**.45))))
        stamp=dict(generation=gen,checkpoint=digest,parent=sha(previous),intake=incoming.name,
             model=trained.name,rollout=row["data"],spread=cfg["arms"],next_scale=scale,
             controls=row["net"][1],gains=row["highs"][1],losses=row["lows"][1],
             stable=row["eligible"],mean_changes=moved,persistent=row["multi_gains"],
             covered=row["alternate"],gain=report["gain"])
        receipt=c.job/f"g{gen:03}.final.json"
        if receipt.exists():
            if read(receipt)!=stamp:raise ValueError("changed receipt")
        else:write(receipt,stamp)
        ledger.append(stamp);previous=weight
        log("generation",generation=gen,mean_changes=round(moved,3),next=round(scale,4),
            behavior=stamp["controls"],rescued=stamp["covered"],file=digest,space=space(c))
    write(c.out/"summary.json",dict(contract=sha(recipe),steps=c.steps*len(ledger),
                  generations=ledger,checkpoint=sha(previous),selected=c.stop))
    write(c.job/"public.json",dict(generation=c.stop,phase="done",roots=c.count*6,requested=c.count*6,
          steps=c.steps*len(ledger),snapshots=len(ledger)))
    log("complete",stop=c.stop)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("job","out","initial","first","bank","direct","finish"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("stop","count","seed","steps","workers","lanes"):
        p.add_argument("--"+name,type=int,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    p.add_argument("--spread",type=float,default=1.)
    run(p.parse_args())
