"""Linux capsule launcher; never signals other jobs, never deletes artifacts, never talks to a provider."""
import argparse, hashlib, json, os, signal, shutil, subprocess, sys, time
from pathlib import Path
P=Path(__file__).resolve().parents[2]
R=P/"tools/reshadow_omega"
def ck(x,m):
    if not x:raise ValueError(m)
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def rd(p):return json.loads(Path(p).read_bytes())
def atomic(p,v):
    p=Path(p);t=p.with_name(p.name+".tmp-"+str(os.getpid()));t.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n",encoding="utf8");os.replace(t,p)
def manifest():
    m=rd(P/"MANIFEST.json")
    for rel,x in m["files"].items():
        f=P/rel;ck(f.resolve().is_relative_to(P) and f.is_file() and not f.is_symlink() and f.stat().st_size==x["bytes"] and sha(f)==x["sha256"],"package integrity: "+rel)
    return sha(P/"MANIFEST.json")
def configure():
    ck(sys.platform=="linux","requires Linux affinity/RSS cgroups")
    allowed=sorted(os.sched_getaffinity(0));ck(allowed,"empty affinity")
    def times():
        data={}
        for l in Path("/proc/stat").read_text().splitlines():
            s=l.split()
            if s and s[0].startswith("cpu") and s[0][3:].isdigit():
                vals=list(map(int,s[1:9]));data[int(s[0][3:])]=(sum(vals),vals[3]+vals[4])
        return data
    x=times();time.sleep(.25);y=times();cpu=max(allowed,key=lambda c:(y[c][1]-x[c][1])/max(1,y[c][0]-x[c][0]))
    os.sched_setaffinity(0,{cpu})
    current=os.getpriority(os.PRIO_PROCESS,0)
    if current<15:os.nice(15-current)
    if shutil.which("ionice"):subprocess.run(["ionice","-c","3","-p",str(os.getpid())],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return cpu
def rss(group):
    # Count resident process pages, conservatively double-count shared pages in our new process group.
    pages=0
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():continue
        try:
            cols=(p/"stat").read_text().rsplit(")",1)[1].split()
            if int(cols[2])==group:pages+=int((p/"statm").read_text().split()[1])
        except (OSError,ValueError,IndexError):continue
    return pages*os.sysconf("SC_PAGE_SIZE")
def available():
    base=Path("/sys/fs/cgroup")
    try:
        mx=(base/"memory.max").read_text().strip()
        if mx!="max":return int(mx)-int((base/"memory.current").read_text())
    except (OSError,ValueError):pass
    return int(next(l.split()[1] for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:")))*1024
def treebytes(p):return sum(x.stat().st_size for x in p.rglob("*") if x.is_file())
def env():
    e={k:v for k,v in os.environ.items() if not k.startswith(("OMEGA_","CUDA_","PYTHONPATH","OMP_","MKL_","OPENBLAS_"))}
    e.update(CUDA_VISIBLE_DEVICES="-1",DOTNET_PROCESSOR_COUNT="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
    return e
def main():
    arg=argparse.ArgumentParser();arg.add_argument("verb",choices=["preflight","pilot","finish","verify"]);arg.add_argument("--work",type=Path,required=True);a=arg.parse_args()
    m=manifest();cfg=rd(P/"release.json");w=a.work.resolve()
    ck(w.is_absolute() and w.name=="run" and w.parent==P.parent and not w.is_symlink() and P.name=="capsule","run must be sibling run/ of isolated capsule/")
    q=w.parent/"preflight";q.mkdir(exist_ok=True);h=P/"native/OvernightFighter";dll=P/"native/OvernightFighter.dll";bank=P/"rules/input.json";n=cfg["plan"]
    if a.verb=="verify":
        final=rd(w/"DONE.json");ck(final["schema"]=="fighter-done/v1" and final["steps"]==n["generations"] and final["episodes"]==n["gamesPerGeneration"]*n["generations"] and final["run"]==sha(w/"RUN.json"),"not registered natural completion")
        result=w/f"g{n['generations']:03d}"/"COMMITTED.json";ck(sha(result)==final["finalCommit"],"final generation changed")
        dest=(w/final["finalDir"]).resolve(strict=True);ck(dest.parent==result.parent.resolve() and dest.name==rd(result)["attempt"],"invalid final path")
        for name,digest in final["files"].items():ck(name in ["network.pt","network.rnet","trainer.pt","archive.json","metrics.json"] and sha(dest/name)==digest,"final artifact drift")
        ck(len(final["files"])==5 and sha(result.parent/"native.log")==final["nativeProbeLog"],"incomplete final metrics")
        print(json.dumps({"status":"natural-completion-verified","doneSha":sha(w/"DONE.json"),"files":final["files"]}));return 0
    cp=configure()
    f=shutil.disk_usage(w.parent).free;ck(f>=12*1024**3 and available()>=4*1024**3,"initial disk/memory reserve")
    if a.verb=="preflight":
        host=json.loads(subprocess.check_output([str(h),"host-only"],cwd=P,env=env(),timeout=20).decode().splitlines()[-1])
        ck(host["entrySha"]==sha(dll),"unexpected private host")
        assets=json.loads(subprocess.check_output([str(h),"assets-probe",str(bank)],cwd=P,env=env(),timeout=60).decode().splitlines()[-1])
        ck(assets["orderedRuleMismatches"]==0 and assets["deckSizes"]==[40,40],"local engine rules mismatch")
        # Prove actual Torch -> native ABI with fresh random parameters, zero games/optimizer steps.
        attempt=q/("no-training-"+str(time.time_ns()))
        subprocess.run([sys.executable,"-B",str(R/"overnight_fighter_train.py"),"init","--out",str(attempt),"--bank",str(bank),"--bank-sha",sha(bank),"--dim","64","--layers","2","--seed","9134709"],cwd=P,env=env(),timeout=120,check=True)
        rnet=attempt/"network.rnet";pr=json.loads(subprocess.check_output([str(h),"probe-network",str(rnet),sha(rnet)],cwd=P,env=env(),timeout=45).decode().splitlines()[-1]);ck(rd(attempt/"metrics.json")["optimizerSteps"]==0,"preflight did training")
        import torch
        out={"schema":"fighter-preflight/v1","status":"preflight-only","manifestSHA":m,"host":host,"assets":assets,"pureProbe":pr,"optimizerSteps":0,"games":0,"cpuAffinity":[cp],"cudaVisibleToChildren":False,"python":sys.version.split()[0],"torch":torch.__version__}
        atomic(q/"OK.json",out);print(json.dumps(out));return 0
    ck(rd(q/"OK.json")["manifestSHA"]==m,"preflight missing or stale")
    cmd=[sys.executable,"-B",str(R/"overnight_fighter_run.py"),"--work",str(w),"--repo",str(P),"--collector-dll",str(dll),"--private-host",str(h),"--rule-bank",str(bank),"--gens",str(n["generations"]),"--games",str(n["gamesPerGeneration"]),"--init-seed",str(n["initSeed"]),"--base-seed",str(n["baseSeed"]),"--dim","64","--layers","2","--wall-secs","21600","--disk-mib","6144"]
    if a.verb=="pilot":cmd+=["--through","1"]
    elif a.verb=="finish":ck((w/"g001/COMMITTED.json").is_file(),"pilot is not sealed")
    peak=0;started=time.monotonic();proc=subprocess.Popen(cmd,cwd=P,env=env(),start_new_session=True)
    def stop():
        if proc.poll() is None:
            try:os.killpg(proc.pid,signal.SIGTERM);proc.wait(timeout=5)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            except ProcessLookupError:pass
    def interrupted(*_):stop();raise SystemExit(75)
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
    try:
        while proc.poll() is None:
            r=rss(proc.pid);peak=max(peak,r);reason=None
            if r>2*1024**3:reason="2GiB process-tree RSS"
            elif available()<4*1024**3:reason="4GiB machine/cgroup memory reserve"
            elif shutil.disk_usage(w.parent).free<12*1024**3:reason="12GiB disk reserve"
            elif w.exists() and treebytes(w)>=6144*1024**2:reason="6GiB new output ceiling"
            elif (w/"RUN.json").exists() and time.time()>=rd(w/"RUN.json")["deadlineUnix"] and not (w/"DONE.json").exists():reason="6h safety timeout, not natural completion"
            if reason:
                stop();atomic(w.parent/"SUPERVISOR.json",dict(status="guard-stopped-incomplete",reason=reason,peakTreeRss=peak,manifest=m));return 75
            time.sleep(2)
    finally:stop()
    code=proc.returncode;status="checkpoint-only" if code==0 and a.verb=="pilot" else "final-verification-required" if code==0 else "recoverable-or-inspect"
    atomic(w.parent/"SUPERVISOR.json",dict(status=status,childExit=code,peakTreeRss=peak,elapsedSeconds=time.monotonic()-started,manifest=m,affinity=[cp]))
    if code:return 70
    if a.verb=="finish" and not (w/"DONE.json").is_file():return 70
    return 0
if __name__=="__main__":
    try:sys.exit(main())
    except (ValueError,FileNotFoundError,subprocess.SubprocessError) as e:
        print("fighter refused:",str(e),file=sys.stderr);sys.exit(65)
