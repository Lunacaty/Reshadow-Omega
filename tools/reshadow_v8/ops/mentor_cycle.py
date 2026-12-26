"""E214: train on public, paired, student-visited trajectories only.

All game data, scripts and scoring are local to the existing allocation.
Once it has its receipt, a stage is immutable. Restart runs only incomplete
stages; a previous attempt never becomes an implicit source. The evaluator
is a one-way consumer. It cannot choose training seeds, labels, or parents.
"""
import fcntl, os, sys, time, hashlib, json, subprocess, tempfile, shutil, re
from pathlib import Path

B=Path(os.environ["V8_B"])
T=Path(os.environ["V8_T"])
J=Path(__file__).resolve().parent
OUT=T/J.name
STORAGE=B/"astra_storage02"
INIT=T/"e64/gen_081/v8_gen081.pt"
BANK=T/"r10-rule-check.json"
AUDIT=B/"astra_tresponse_audit01/turn_scorecard.py"
M=1<<20
PY=sys.executable
VER="trajectory-cycle-v2"

def sha(f):
    h=hashlib.sha256()
    with Path(f).open("rb") as s:
        while z:=s.read(M):h.update(z)
    return h.hexdigest()

def write(p,obj):
    # A seal is globally visible only after the last byte has landed.
    with (q:=p.with_suffix(p.suffix+".pending")).open("w") as f:
        json.dump(obj,f,sort_keys=True,allow_nan=False,indent=1)
        f.flush();os.fsync(f.fileno())
    os.replace(q,p)

def log(event,**kw):
    row=dict(utc=int(time.time()),event=event,**kw)
    print(json.dumps(row,sort_keys=True),flush=True)

def read(p):
    return json.loads(p.read_text())

def check_stop():
    if (J/"STOP").exists() or (STORAGE/"STOP").exists():
        log("paused");raise SystemExit(0)

def space():
    return [shutil.disk_usage(d).free//M for d in (B,T)]

def reserve():
    for root in [J,OUT]:
        path=root/"v8.emergency.reserve"
        if path.exists() or shutil.disk_usage(root).free<1150*M:continue
        try:
            with path.open("xb") as f:os.posix_fallocate(f.fileno(),0,64*M)
        except (NotImplementedError,OSError) as e:
            log("optional-reserve",errno=getattr(e,"errno",None))
            if path.exists() and not path.is_symlink() and path.is_file():path.unlink()

def release():
    # Never use a glob. Only these zero-filled reservations may be discarded.
    for p in (J/"v8.emergency.reserve",OUT/"v8.emergency.reserve"):
        if p.is_file() and not p.is_symlink() and p.stat().st_size==64*M:p.unlink()

def room(force=False):
    if force or min(space())<940:
        release()
        before=space()
        rc=subprocess.run([PY,"-B",str(STORAGE/"storage_care.py"),"closed"],timeout=360).returncode
        log("care",before=before,after=space(),status=rc)
        if min(space())<620:
            raise RuntimeError("safety floor, sealed stages retained")
    reserve()

def validate(folder,kind,count,seed):
    summary=read(folder/"summary.json")
    if kind=="train":
        ckpt=folder/summary["path"]
        if (ckpt.parent!=folder or ckpt.is_symlink() or sha(ckpt)!=summary["sha"] or
            summary["split"]!="train" or summary["steps"]!=count or summary["seed"]!=seed):
            raise ValueError("incomplete weight")
        # Persist weights + optimizer separately from working memory.
        dest=J/ckpt.name
        if not dest.exists():
            tmp=dest.with_suffix(".pt.pending")
            shutil.copyfile(ckpt,tmp)
            if sha(tmp)!=summary["sha"]:raise ValueError("partial backup")
            tmp.replace(dest)
        if sha(dest)!=summary["sha"]:raise ValueError("prior backup differs")
        return dict(sha=summary["sha"],file=ckpt.name)
    p=read(folder/"protocol.json")
    if (p["seed"]!=seed or summary["complete"]!=count or summary["unknown"]
            or summary["unchanged_mismatch"] or summary["trace"]!=sha(folder/"moves.npz")
            or summary["receipt"]!=sha(folder/"arena/games.jsonl")):
        raise ValueError("missing adjudication or broken paired controls")
    if kind=="teach":
        if p["split"]!="train" or summary["incomplete"] or summary["teacher"]["file"]!=sha(folder/"playbook.npz"):
            raise ValueError("incomplete trajectory")
    else:
        if p["split"]=="train" or summary["solver"] or summary["projections"] or summary["mulligan_difference"]:
            raise ValueError("assistance in bare match")
    return summary["all_effect"]

def run_stage(g,kind,seed,n,template):
    key=f"g{g:03}_{kind}"
    seal=J/(key+".seal.json")
    fingerprint=hashlib.sha256(json.dumps([VER,g,kind,n,seed,*map(str,template)]).encode()).hexdigest()
    if seal.exists():
        data=read(seal);d=OUT/data["location"]
        if data["protocol"]!=fingerprint or sha(d/"summary.json")!=data["hash"]:raise ValueError("receipt mismatch")
        return d
    for attempt in range(1,4):
        check_stop();room()
        name=f"{key}_{attempt}";d=OUT/name
        output=J/(name+".log")
        cmd=[PY,"-B",*map(str,template),"--out",str(d),"--job",str(J),"--seed",str(seed)]
        if kind!="train":
            cmd.extend(["--workers",str((12,9,6)[attempt-1]),"--lanes",str((320,224,144)[attempt-1])])
        code=-1;error=""
        try:
            if not (d/"summary.json").exists():
                if d.exists() or output.exists():continue
                log("start",key=key,seed=seed,requested=n,attempt=attempt,space=space())
                write(J/"public.json",dict(phase={"teach":"collect","test":"eval","train":"train"}[kind],
                     roots=0,requested=n if kind=="train" else n*2,generation=g))
                write(J/(name+".recipe.json"),dict(command=cmd,protocol=fingerprint))
                with output.open("xb") as f:
                    code=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT).returncode
                if code:raise RuntimeError("child failed")
            data=validate(d,kind,n,seed)
            write(seal,dict(utc=int(time.time()),stage=key,protocol=fingerprint,digest=data,
                   location=name,hash=sha(d/"summary.json"),space=space()))
            log("commit",key=key,score=data)
            return d
        except (OSError,RuntimeError,ValueError) as e:
            logtail=""
            if output.exists():
                with output.open("rb") as f:
                    f.seek(max(0,f.seek(0,2)-8192));logtail=f.read().decode("utf-8",errors="replace").lower()
            disk=isinstance(e,OSError) and e.errno==28 or min(space())<720 or any(k in logtail for k in
                      ("no space","errno 28","write failed","failed writing","unexpected pos","disk quota","not enough free space"))
            mem=code in (-9,137) or any(k in logtail for k in ("out of memory","bad_alloc","memoryerror","cannot allocate"))
            if not (disk or mem):raise
            if disk:release()
            log("recover",kind=kind,code=code,cause="storage" if disk else "memory",attempt=attempt)
            room(force=disk)
            if disk and (d/"summary.json").is_file():
                # If only the durable copy/seal failed, recover it without
                # rerunning the games or touching the sealed checkpoint.
                try:data=validate(d,kind,n,seed)
                except (OSError,ValueError):continue
                write(seal,dict(utc=int(time.time()),stage=key,protocol=fingerprint,digest=data,
                                   location=name,hash=sha(d/"summary.json"),space=space()))
                log("commit-recovered",key=key)
                return d
    raise RuntimeError("bounded retry exhausted: "+key)

def observe(d,g):
    # Intentionally not imported by any learner. Only the signed evidence
    # and human-facing ledger see the deck-by-deck postmortem.
    target=d.parent/"observer"
    if not (target/(d.name+".json")).exists():
        with (J/(d.name+".post.txt")).open("ab") as f:
            code=subprocess.run([PY,"-B",AUDIT,"--out",target,d],stdout=f,stderr=subprocess.STDOUT).returncode
        if code:log("audit-pending",generation=g,code=code)

def cycle():
    check_stop()
    OUT.mkdir(exist_ok=True)
    if read(B/"jobs/e210/result.code")!=0:raise ValueError("no initial stream")
    receipt=B/"jobs/e213/result.code"
    due=time.time()+2000
    while not receipt.exists() and time.time()<due:
        check_stop()
        # The training script is queued, not yet training or evaluating.
        write(J/"public.json",dict(phase="queued",generation=2))
        time.sleep(8)
    if not receipt.exists() or read(receipt)!=0:raise ValueError("no E213 receipt")
    seedset=[]
    for g in range(2,41):
        seedset.append(dict(g=g,teacher=9910307+g*131071,train=20172353+g*130363,
                   test=80351173+g*134129,test_count=1568 if g<5 or g%4==0 else 784))
    contract=dict(version=VER,seeds=seedset,engine=sha("bin/DeckSearch.dll"),source=sha(__file__),
       base=sha(INIT),collector=sha(J/"development.py"),strategy=sha(J/"mentor_actor.py"),
       eval=sha(J/"native_duel.py"),schedule="precommitted seeds, no test replay")
    if (J/"contract.json").exists() and read(J/"contract.json")!=contract:raise ValueError("contract changed")
    write(J/"contract.json",contract)
    path=None;fresh=[]
    for index,o in enumerate(seedset):
        g=o["g"]
        check_stop()
        if index and (J/"HANDOFF_AFTER").is_file() and g>int((J/"HANDOFF_AFTER").read_text()):
            log("handoff",generation=g-1);break
        inputs=[T/"e210",T/"e213"]
        if path:
            # New on-policy trajectories for the exact deployed parent.
            # Alternate short and rich option sets, with the same bounded
            # tactical component on both siblings and no tactical test aid.
            lines=[6,8,0,10][(g-3)%4]
            spec=[J/"development.py","--init",INIT,"--bank",BANK,"--life",T/"e163/inventory.pt",
              "--hand",T/"e168/hand.pt","--critic",T/"e167/timeline.pt","--route",T/"e201/projected.pt",
              "--samples",72,"--count",544,"--bridge","--exercise","--renew","--learn-live",
              "--apprentice",path,"--generation",g-1,"--lines",lines]
            if lines:spec+=["--teach-finish"]
            if g%2==0:spec+=["--exchange","--portfolio","--merge"]
            teach=run_stage(g,"teach",o["teacher"],544,spec)
            fresh.append(teach)
            inputs+=fresh[-3:]
        steps=760 if g==2 else 480
        spec=[J/"mentor_actor.py","--init",INIT,"--inputs",*inputs,"--rate",.000145 if g==2 else .000075,
              "--generation",g,"--steps",steps]
        if path:spec+=["--resume",path]
        new=run_stage(g,"train",o["train"],steps,spec)
        path=new/read(new/"summary.json")["path"]
        evaluation=run_stage(g,"test",o["test"],o["test_count"],[J/"native_duel.py","--init",INIT,"--bank",BANK,
                "--student",path,"--generation",g,"--count",o["test_count"]])
        observe(evaluation,g)
        write(J/f"g{g:03}.final.json",dict(generation=g,checkpoint=sha(path),outcome=sha(evaluation/"summary.json"),
                inputs=[x.name for x in inputs],eval=evaluation.name))
        log("generation",generation=g,space=space())
    write(OUT/"summary.json",dict(last=path.name,sha=sha(path),version=VER))

if __name__=="__main__":
    os.umask(0o077)
    if J.parent!=B/"jobs" or not re.fullmatch(r"e[0-9]+",J.name) or Path.cwd()!=B/"release/r40":
        raise ValueError("unexpected working directory")
    with (J/"cycle.lock").open("a+") as exclusive:
        fcntl.flock(exclusive,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:cycle()
        finally:release()

