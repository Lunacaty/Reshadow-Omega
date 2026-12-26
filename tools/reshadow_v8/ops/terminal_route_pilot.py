"""Run a bounded, reproducible terminal policy and interaction study.

Run after sourcing a frozen release environment. Every stage writes its
own receipt. An SSH disconnect does not affect the process. Resume only
completed stages under identical commands; never reuse evaluation deals.
"""
import hashlib,os,json,sys,subprocess,time,shutil,fcntl,math
from pathlib import Path

B=Path(os.environ["V8_B"]);T=Path(os.environ["V8_T"]);S=Path(__file__).resolve().parent
JOBS=B/"jobs";PROG=JOBS/"e214";BASE=B/"release/r40";GUARD=B/"astra_storage02"
FILES=("finish_sequence","closing_match","closing_duel","joint_initiation","option_uplift","option_duel")
OPTIONAL=("route_basis","route_probe","route_estimator","route_verify")
NAMES={258:"finish.pt",262:"option.pt",264:"motif.pt",266:"admit.pt"}
PYTHON=sys.executable

def digest(f):
    h=hashlib.sha256()
    with f.open("rb") as stream:
        for data in iter(lambda:stream.read(1024*1024),b""):h.update(data)
    return h.hexdigest()
def write(p,obj):
    tmp=p.with_suffix(p.suffix+".writing")
    with tmp.open('w',encoding="utf8") as f:
        json.dump(obj,f,ensure_ascii=False);f.write("\n");f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def read(p):return json.loads(p.read_text())
def ok():
    if any((d/"STOP").exists() for d in (S,GUARD)):raise SystemExit("user pause")
    if min(shutil.disk_usage(p).free for p in (B,T))<1100*1024**2:
        subprocess.run([PYTHON,"-B",str(GUARD/"storage_care.py"),"closed"],check=True,timeout=300)
        if min(shutil.disk_usage(p).free for p in (B,T))<850*1024**2:
            raise RuntimeError("no capacity for a new stage")
def seal(code,out,job):
    row=read(out/"summary.json")
    if code in NAMES:
        path=out/NAMES[code]
        if row["sha"]!=digest(path):raise ValueError("checkpoint digest")
        if not (job/path.name).exists():
            fresh=job/(path.name+".copy")
            shutil.copyfile(path,fresh)
            if digest(fresh)!=row["sha"]:raise ValueError("backup digest")
            os.replace(fresh,job/path.name)
        if digest(job/path.name)!=row["sha"]:raise ValueError("preserve prior backup")
    else:
        if (row["complete"]!=row["deals"] or row["unknown"]!=0 or row.get("mismatched",0) or
            row["receipt"]!=digest(out/"arena/games.jsonl")):raise ValueError("incomplete physical pairs")
        if code in (260,263,267):
            if row["solver"] or row["projections"] or row["unchanged_mismatch"] or row["mulligan_difference"]:
                raise ValueError("blind protocol drift")
    return row
def stage(code,args):
    ok()
    step=(FILES+OPTIONAL)[code-258]+".py";job=JOBS/f"e{code}";out=T/job.name
    cmd=[PYTHON,"-B",str(job/step),"--out",str(out),"--job",str(job),*map(str,args)]
    source={p.name:digest(p) for p in S.glob("*.py")}
    recipe=dict(argv=cmd,engine=digest(BASE/"bin/DeckSearch.dll"),stage=code,source=source)
    if job.exists() or out.exists():
        if read(job/"recipe.json")!=recipe:raise ValueError("stage already owned")
        if ((job/"result.code").is_file() and read(job/"result.code")==0 and
            (out/"summary.json").exists()):
            return seal(code,out,job)
        raise RuntimeError("partial stage preserved; inspect before retry")
    job.mkdir(mode=0o700)
    write(job/"recipe.json",recipe)
    sources=list(PROG.glob("*.py"))
    if code not in (258,264):
        sources+=[JOBS/"e241"/(k+".py") for k in ("public_bundle","rolling_options",
              "latent_program","route_preference","future_response")]
        sources.append(JOBS/"e248"/"order_policy.py")
    deps=FILES if code<264 else ("finish_sequence",*OPTIONAL)
    for p in sources+[S/(k+".py") for k in deps]:
        if not p.is_file() or p.is_symlink():raise ValueError("missing source")
        shutil.copyfile(p,job/p.name)
    print("START",code,int(time.time()),flush=True)
    start=time.time();result=1
    write(job/"public.json",dict(phase="queued",generation=6))
    try:
        with (job/"run.log").open("xb") as log:
            proc=subprocess.Popen(["timeout","--kill-after=20s","70m",*cmd],
                    stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            write(job/"pid",proc.pid)
            rc=proc.wait()
            if rc:raise RuntimeError(f"stage {code} exited {rc}")
        row=seal(code,out,job)
        write(job/"receipt.json",dict(elapsed=round(time.time()-start,3),stage=code,
                 started=int(start),recipe=digest(job/"recipe.json"),result=digest(out/"summary.json")))
        result=0
        print("SEALED",code,round(time.time()-start),digest(out/"summary.json"),flush=True)
        return row
    finally:write(job/"result.code",result)

def run():
    if (S.parent!=B or Path.cwd()!=BASE or not (B/"ops/r07-deck.json").is_file() or
            not (PROG/"g012.final.json").is_file()):
        raise ValueError("outside isolated release or incomplete source")
    streams=[T/"e214"/read(PROG/f"g{i:03}_teach.seal.json")["location"] for i in range(3,13)]
    streams.append(T/"e243")
    stage(258,["--init",T/"e64/gen_081/v8_gen081.pt","--streams",*streams,
          "--generation",12,"--seed",69265473,"--steps",2900,"--batch",224,"--width",128,"--rate",.001])
    shared=["--bank",T/"r10-rule-check.json","--direct",T/"e241/public.pt",
            "--finish",T/"e258/finish.pt","--lanes",408,"--workers",8]
    dev=stage(259,shared+["--seed",57670357,"--count",1088])
    # The training grid is the only source of variant selection. Never
    # tune a variant against its separately seeded physical holdout.
    def value(i):
        result=dev["trajectory"]["effects"][f"{i}-0"]
        n=result["positive"]+result["negative"]
        return result["net"]-.65*math.sqrt(n)
    valid=[i for i in range(1,6) if dev["trajectory"]["touched"][i]>=22]
    if not valid:
        write(S/"choice.json",dict(reason="little intervention",variant=None))
        return
    pick=max(valid,key=value)
    write(S/"choice.json",dict(variant=pick,criterion=value(pick),origin=digest(T/"e259/summary.json")))
    if value(pick)>0:stage(260,shared+["--generation",6,"--seed",95730083,"--count",3136,"--variant",pick])
    # Estimate complementarity even if the isolated skill was weak.
    setup=shared+["--variant",pick,"--order",T/"e248/order.pt"]
    stage(261,setup+["--seed",66139001,"--count",3264])
    fit=stage(262,["--source",T/"e261","--seed",94162007,"--members",32])
    calibration=next(k for k in fit["comparisons"] if k["safety"]==.3)
    if calibration["net"]>0 and calibration["selected"]>=24:
        stage(263,setup+["--generation",6,"--option",T/"e262/option.pt","--seed",96909617,"--count",3136])
def motifs():
    # Independent from the terminal-skill gate; the phases are discovered
    # from the decisions themselves, not prescribed terminal-turn labels.
    if S.parent!=B or Path.cwd()!=BASE or not (B/"ops/r07-deck.json").is_file():
        raise ValueError("isolated release required")
    streams=[T/"e214"/read(PROG/f"g{i:03}_teach.seal.json")["location"] for i in range(3,16)]
    stage(264,["--init",T/"e64/gen_081/v8_gen081.pt","--streams",*streams,"--rank",6,"--seed",38865943])
    shared=["--bank",T/"r10-rule-check.json","--direct",T/"e241/public.pt",
            "--motif",T/"e264/motif.pt","--lanes",408,"--workers",10]
    stage(265,shared+["--seed",58175231,"--count",4352])
    fit=stage(266,["--source",T/"e265","--seed",58175753,"--members",32])
    row=next(k for k in fit["admission"] if k["risk"]==.4)
    if row["selected"]>=24 and row["net"]>.5*math.sqrt(row["won"]+row["lost"]):
        stage(267,shared+["--seed",97120171,"--count",3136,"--admit",T/"e266/admit.pt"])
if __name__=="__main__":
    os.umask(0o077)
    with (S/"pipeline.lock").open("a+") as exclusive:
        fcntl.flock(exclusive,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if "--motif-only" not in sys.argv:run()
        if "--motif" in sys.argv or "--motif-only" in sys.argv:motifs()
