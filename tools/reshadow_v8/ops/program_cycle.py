"""Fixed V8C1 training contract.

G1 uses one immutable intake of self-play. G2+ each collect new pairs using
the immediately previous learner both inside and outside the same planner.
No benchmark, selected trace, witness counter, or evaluation label can be
opened by program_optim. A blind result cannot change the training stream.
Every completed stage is resumable without rerunning an earlier generation.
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
        if b>650 and t>(640 if stage in ("collect","coupled") else 380):return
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
    for attempt in range(1,5):
        dest=c.out/f"{key}_{attempt}"
        trace=c.job/(dest.name+".log")
        if dest.exists() or trace.exists():continue
        available(c,g,stage)
        args=[sys.executable,"-B",str(HERE/script),"--job",str(c.job),"--out",str(dest),
              "--bank",str(c.bank),"--policy",str(c.policy),
              "--generation",str(g),*map(str,make(attempt))]
        write(c.job/(dest.name+".argv.json"),args)
        log("start",stage=key,attempt=attempt,space=space(c))
        with trace.open("x") as out:
            try:
                result=subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,timeout=4200)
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
        q=read(dest/"protocol.json")
        if stage in ("collect","direct","coupled"):
            expected=c.count if stage=="collect" else (c.final if g==c.stop else c.probe)
            if (s["receipt"]!=sha(dest/"arena/games.jsonl") or s["unknown"] or s["incomplete"]
                or s["complete"]!=expected or q["plan"]!=stage or q["policy"]!=sha(c.policy)
                or q["split"]!=("train" if stage=="collect" else "evaluation only")):
                raise ValueError("misaligned arena")
            if stage=="collect":
                if s["teacher"]["file"]!=sha(dest/"playbook.npz") or s["reference"]!=sha(dest/"reference.npz"):
                    raise ValueError("training intake not committed")
            elif (dest/"playbook.npz").exists():
                raise ValueError("benchmark isolation")
            receipt=dict(effect=s["all_effect"],edits=s["edits"],intake=stage=="collect")
        else:
            if not s["optimizer"] or s["restart"]!=sha(dest/"restart.pt") or s["sha"]!=sha(dest/"policy.pt"):
                raise ValueError("checkpoint")
            receipt=dict(model=s["sha"],optimizer=s["restart"],steps=s["steps_recorded"])
        write(record,dict(directory=dest.name,hash=sha(dest/"summary.json"),source=sha(HERE/script),result=receipt))
        log("commit",stage=key,result=receipt)
        return dest
    raise RuntimeError("failed retry frontier "+key)

def safeguard(source,dest,digest):
    if not dest.is_file():
        temp=dest.with_suffix(".pending")
        with source.open("rb") as inp,temp.open("wb") as out:
            shutil.copyfileobj(inp,out)
            out.flush();os.fsync(out.fileno())
        if sha(temp)!=digest:raise ValueError("backup drift")
        temp.replace(dest)
    if sha(dest)!=digest:raise ValueError("backup mismatch")

def run(c):
    c.out.mkdir(exist_ok=True)
    if HERE!=c.job.resolve() or c.out.name!=c.job.name:raise ValueError("job directory")
    lock=(c.job/"generation.lock").open("a+")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    intake=read(c.initial/"summary.json")
    original=read(c.initial/"protocol.json")
    if (original["split"]!="train" or original["count"]!=1088 or intake["unknown"]!=0 or
           sha(c.initial/"playbook.npz")!=intake["teacher"]["file"]):
        raise ValueError("bad training parent")
    contract=dict(version="V8C1-official-01",start=1,stop=c.stop,roots=c.count,seed=c.seed,
            training=c.steps,warmup=c.warm,width=c.width,rate=c.rate,workers=c.workers,lanes=c.lanes,
            start_model=sha(c.policy),source=intake["teacher"]["file"],bank=sha(c.bank),
            decision="Do not replace either direct player or planner unless final paired 95% lower bound > 0, no unknown, and none of the three independently scored target families regresses. Track exact mechanisms separately.",
            members={k:sha(HERE/k) for k in ("development.py","program_cycle.py","program_optim.py",
                     "program_arena.py","program_student.py","projection_bundle.py","wave.py")},
            probe=c.probe,final=c.final,check=c.check,opening="G81",terminal="immutable",rivals=[0,12,23,34],
            promotion="Final paired score lower 95 percent limit positive, no unknown, no individually negative "
                      "target-family delta. Test direct and coupled separately. Never mark mechanism success "
                      "from aggregate score. Manual activation only after independent evidence.",
            selection="all parents fixed; no validation input. Direct surveys at first, interval and final. "
                   "Final balanced full-planner test uses same budget in both arms. Never overwrite teacher.")
    recipe=c.job/"contract.json"
    if recipe.exists() and read(recipe)!=contract:raise ValueError("resume must preserve contract")
    if not recipe.exists():write(recipe,contract)
    history=[];previous=None;ledger=[]
    for gen in range(1,c.stop+1):
        stop(c)
        base=c.seed+gen*33037
        def play(mode,attempt):
            train=mode=="collect"
            size=c.count if train else (c.final if gen==c.stop else c.probe)
            roll=base+dict(collect=0,direct=8750,coupled=17000)[mode]
            return ["--seed",roll,"--mode",mode,"--count",size,
                    "--lanes",max(104,c.lanes//attempt),"--workers",max(4,c.workers-attempt+1),
                    "--student",previous if train else deployed]
        if gen>1:
            incoming=phase(c,gen,"collect","program_arena.py",lambda a:play("collect",a))
            row=read(incoming/"summary.json");config=read(incoming/"protocol.json")
            if config["parent"]!=sha(previous) or config["seed"]!=base or config["generation"]!=gen:
                raise ValueError("roll-in ancestry")
            history.append(incoming)
        else:
            incoming=c.initial;row=intake
        memory=[c.initial,*history[-3:]]
        def learn(attempt):
            return ["--seed",base+5000,"--steps",c.warm if gen==1 else c.steps,"--width",c.width,
                    "--inputs",*memory,"--rate",c.rate,*(
                       ["--resume",c.job/f"restart_{gen-1:03}.pt"] if gen>1 else [])]
        trained=phase(c,gen,"learn","program_optim.py",learn)
        report=read(trained/"summary.json")
        if (report["inputs"][-1]["hash"]!=row["teacher"]["file"] or
            report["generation"]!=gen or report["policy"]!=contract["start_model"]):
            raise ValueError("learning ancestry")
        deployed=c.job/f"student_{gen:03}.pt"
        resume=c.job/f"restart_{gen:03}.pt"
        safeguard(trained/"policy.pt",deployed,report["sha"])
        safeguard(trained/"restart.pt",resume,report["restart"])
        stamp=dict(generation=gen,checkpoint=report["sha"],restart=report["restart"],
             parent=sha(previous) if previous else sha(c.policy),intake=incoming.name,model=trained.name,
             rollout=row["teacher"]["file"],programs=report["programs"],steps=report["steps_recorded"],
             rows=row["teacher"]["rows"],edited=row["teacher"]["edits"],teacher=row["all_effect"])
        save_model=c.job/f"g{gen:03}.model.json"
        if save_model.exists():
            if read(save_model)!=stamp:raise ValueError("changed model")
        else:write(save_model,stamp)
        log("weight",**stamp)
        write(c.job/"public.json",dict(generation=gen,phase="freeze",snapshots=gen,steps=stamp["steps"]))
        surveys={}
        if gen==1 or gen%c.check==0 or gen==c.stop:
            for mode in (("direct","coupled") if gen==c.stop else ("direct",)):
                trial=phase(c,gen,mode,"program_arena.py",lambda a:play(mode,a))
                s=read(trial/"summary.json")
                if read(trial/"protocol.json")["parent"]!=stamp["checkpoint"]:
                    raise ValueError("blind subject changed")
                surveys[mode]=dict(result=s["all_effect"],interval=s["gain_ci95"],
                        altered=s["touched"],unknown=s["unknown"],path=trial.name)
                log("survey",generation=gen,study=mode,**surveys[mode])
        stamp["surveys"]=surveys
        receipt=c.job/f"g{gen:03}.final.json"
        if receipt.exists():
            if read(receipt)!=stamp:raise ValueError("changed receipt")
        else:write(receipt,stamp)
        ledger.append(stamp);previous=deployed
        log("generation",generation=gen,model=stamp["checkpoint"],space=space(c))
    write(c.out/"summary.json",dict(contract=sha(recipe),steps=sum(r["steps"] for r in ledger),
            generations=ledger,checkpoint=sha(previous),selected=None,
            training_pairs=original["count"]+c.count*(c.stop-1)))
    write(c.job/"public.json",dict(generation=c.stop,phase="done",roots=c.count*2,requested=c.count*2,
          steps=sum(r["steps"] for r in ledger),snapshots=len(ledger)))
    log("complete",stop=c.stop)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","initial","bank","policy"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("stop","count","seed","steps","workers","lanes","probe","final","check","width","warm"):
        p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--rate",type=float,required=True)
    run(p.parse_args())
