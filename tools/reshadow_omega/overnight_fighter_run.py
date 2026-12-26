"""Bounded, resumable, isolated CPU training. Explicit launch only; nothing deploys or stops machines."""
import argparse,contextlib,datetime,gzip,hashlib,json,os,pathlib,subprocess,sys,time,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BANK_SHA="644d3f27692eba8e7f191e69c6caac7d4cb1b88a50e1b57e8999c15aaa2b2bec"
MAX_MIB=6144
def ck(x,msg):
    if not x:raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def write(p,obj):
    p=Path(p);tmp=p.with_name(p.name+".tmp-"+uuid.uuid4().hex)
    with tmp.open("xb") as f:f.write((json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode());f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def size(dir):return sum(x.stat().st_size for x in Path(dir).rglob("*") if x.is_file())
@contextlib.contextmanager
def exclusive(work):
    f=(work/"LOCK").open("a+b")
    try:
        if os.name=="nt":
            import msvcrt
            if f.seek(0,2)==0:f.write(b"1");f.flush()
            f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:f.close()
def contained(p,base):
    p=Path(p).resolve(strict=True);ck(p.is_relative_to(base.resolve(strict=True)),"path escapes run");return p
def pinset(dir,names):return {n:sha(Path(dir)/n) for n in names}
def verify(dir,pins):
    for name,digest in pins.items():ck("/" not in name and "\\" not in name and sha(contained(Path(dir)/name,dir))==digest,"artifact pin: "+name)
NETFILES=("network.pt","network.rnet","trainer.pt","archive.json","metrics.json")
def exec_logged(cmd,cwd,out,deadline):
    remaining=deadline-time.monotonic();ck(remaining>0,"time cap; resume or inspect")
    env={k:v for k,v in os.environ.items() if not k.startswith(("OMP_","OMEGA_","MKL_","OPENBLAS_","CUDA_","PYTHONPATH"))}
    env.update(OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",DOTNET_PROCESSOR_COUNT="1",CUDA_VISIBLE_DEVICES="-1",PYTHONDONTWRITEBYTECODE="1")
    with open(out,"ab",buffering=0) as f:
        proc=subprocess.run([str(x) for x in cmd],cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=min(900,max(1,remaining)),check=False)
    ck(proc.returncode==0,"step failed; see "+str(out))
def validate_receipt(p,work,g,parentSHA=None):
    q=read(p);ck(q["schema"]=="fighter-gen-commit/v1" and q["generation"]==g and q["parentCommit"]==parentSHA,"broken generation chain")
    ck(q["contract"]==sha(work/"RUN.json"),"run contract changed")
    dest=contained(p.parent/q["attempt"],work);verify(dest,q["files"])
    ck(sha(p.parent/"native.log")==q["nativeProbeLog"],"native smoke receipt changed")
    if g:
        ck(sha(p.parent/"COLLECTED.json")==q["collectReceipt"],"collection receipt changed")
        b=read(p.parent/"COLLECTED.json");ck(b["parentCommit"]==parentSHA and sha(contained(p.parent/b["file"],work))==b["dataSha"],"historical trajectory pin")
    return dest,q
def run(a):
    work=Path(a.work).resolve();repo=Path(a.repo).resolve(strict=True);raw=Path(a.rule_bank).resolve(strict=True);dll=Path(a.collector_dll).resolve(strict=True)
    ck(sha(raw)==BANK_SHA,"unrecognized game rule-bank SHA")
    ck(1<=a.gens<=320 and 2<=a.games<=16 and a.games%2==0 and 120<=a.wall_secs<=6*3600 and 0<a.base_seed<2**31-8192 and 256<=a.disk_mib<=MAX_MIB and 0<a.init_seed<2**31,"run bounds")
    ck(work!=repo and (not work.exists() or work.is_dir()),"invalid run directory");work.mkdir(parents=True,exist_ok=True)
    maxbytes=a.disk_mib*1024*1024
    upto=a.gens if a.through is None else a.through;ck(1<=upto<=a.gens,"invalid stage")
    host=[a.private_host] if a.private_host else ["dotnet",str(dll)]
    # A private self-contained host must report the hash of *its entry assembly* before we trust it.
    probe=json.loads(subprocess.check_output([*host,"host-only"],cwd=repo,timeout=20).decode("utf-8-sig").strip().splitlines()[-1])
    ck(probe["schema"]=="fighter-host-only/v1" and probe["entrySha"]==sha(dll),"wrong managed assembly")
    asset=json.loads(subprocess.check_output([*host,"assets-probe",str(raw)],cwd=repo,timeout=45).decode("utf-8-sig").strip().splitlines()[-1])
    ck(asset["orderedRuleMismatches"]==0 and asset["deckSizes"]==[40,40] and asset["ruleBank"]==BANK_SHA,"wrong game assets")
    cfg={"schema":"fighter-run/v1","gens":a.gens,"episodesPerGen":a.games,"baseSeed":a.base_seed,"initSeed":a.init_seed,"dim":a.dim,"layers":a.layers,"wallSecs":a.wall_secs,"diskCapBytes":maxbytes,"cpuThreads":1,"cuda":False,"weightParent":None,"teacher":False,"source":{"ruleBank":BANK_SHA,"collectorAssembly":sha(dll),**{n:sha(HERE/n) for n in ("overnight_fighter_run.py","overnight_fighter_train.py","v6a_train_once.py","omega_core.py","export_random_genesis.py","gpu_timeslice.py")}}}
    with exclusive(work):
        contract=work/"RUN.json"
        if contract.exists():
            prior=read(contract);cfg["deadlineUnix"]=prior["deadlineUnix"];ck(prior==cfg,"resume configuration/source drift")
        else:
            ck(not any(p.name!="LOCK" for p in work.iterdir()),"run directory not empty");cfg["deadlineUnix"]=int(time.time())+a.wall_secs;write(contract,cfg)
        deadline=time.monotonic()+max(0,cfg["deadlineUnix"]-time.time()); parent=None;prevgen=None;bank=None;total_games=0;total_rows=0
        for g in range(upto+1):
            ck(size(work)<maxbytes,"disk cap before generation");folder=work/f"g{g:03d}";folder.mkdir(exist_ok=True)
            receipt=folder/"COMMITTED.json";parent_sha=sha(prevgen) if prevgen else None
            if receipt.exists():
                parent,rc=validate_receipt(receipt,work,g,parent_sha);prevgen=receipt
            else:
                ck(time.monotonic()<deadline,"time ceiling reached without natural completion")
                write(work/"STATUS.json",{"generation":g,"state":"collecting" if g else "initializing","lastCommit":parent_sha,"done":False})
                if g:
                    seeds=[a.base_seed+(g-1)*a.games+i for i in range(a.games)]
                    cr=folder/"COLLECTED.json"
                    if cr.exists():
                        cap=read(cr);gz=contained(folder/cap["file"],work)
                        ck(cap["dataSha"]==sha(gz) and cap["seeds"]==seeds and cap["actorSha"]==sha(parent/"network.rnet") and cap["archiveSha"]==sha(parent/"archive.json"),"stale collection")
                    else:
                        name="fresh-"+uuid.uuid4().hex+".jsonl.gz";gz=folder/name
                        exec_logged([*host,"collect",parent/"network.rnet",sha(parent/"network.rnet"),bank,parent/"archive.json",sha(parent/"archive.json"),",".join(map(str,seeds)),gz],repo,folder/"collect.log",deadline)
                        ck(0<gz.stat().st_size<=128*1024*1024 and size(work)<maxbytes,"trajectory size cap")
                        # Read terminal metadata from complete gzip frames before accepting.
                        checked=[]
                        with gzip.open(gz,"rb") as inp:
                            while True:
                                line=inp.readline(50_000_001)
                                if not line:break
                                ck(len(line)<=50_000_000,"episode limit");game=json.loads(line);ck(game["complete"] and game["winner"] in (-2,0,1) and game["actorSha"]==sha(parent/"network.rnet"),"bad terminal metadata");checked.append(game["seed"])
                        ck(checked==seeds,"missing or extra episode")
                        write(cr,{"schema":"fighter-fresh-batch/v1","file":name,"seeds":seeds,"dataSha":sha(gz),"actorSha":sha(parent/"network.rnet"),"archiveSha":sha(parent/"archive.json"),"parentCommit":parent_sha})
                attempt="attempt-"+uuid.uuid4().hex;dest=folder/attempt
                cmd=[sys.executable,"-B",HERE/"overnight_fighter_train.py","init" if not g else "train","--out",dest,"--bank",raw if not g else bank,"--dim",a.dim,"--layers",a.layers,"--seed",a.init_seed+g]
                if g:cmd+=["--parent",parent,"--data",gz,"--collect",cr,"--generation",g]
                else:cmd+=["--bank-sha",BANK_SHA]
                write(work/"STATUS.json",{"generation":g,"state":"optimizing" if g else "initializing","lastCommit":parent_sha,"done":False})
                exec_logged(cmd,repo,folder/"learn.log",deadline)
                files=pinset(dest,NETFILES+(("rules.json",) if not g else ()))
                met=read(dest/"metrics.json")
                ck(met["cardThreatSum"]==0 and met["optimizerSteps"]==int(g>0),"unexpected update/external heuristic")
                if g:
                    ck(met["totalSteps"]==g and met["rows"]>0 and met["episodes"]==a.games and met["seeds"]==seeds and met["dataSha"]==sha(gz) and met["parentPt"]==sha(parent/"network.pt"),"bad generation receipt")
                    ck(files["network.pt"]!=sha(parent/"network.pt") and files["network.rnet"]!=sha(parent/"network.rnet"),"no model change")
                # Load candidate with the native runtime; after final generation this is mandatory, too.
                exec_logged([*host,"probe-network",dest/"network.rnet",files["network.rnet"]],repo,folder/"native.log",deadline)
                ck(size(work)<maxbytes,"disk cap before commit")
                write(receipt,{"schema":"fighter-gen-commit/v1","generation":g,"attempt":attempt,"contract":sha(contract),"parentCommit":parent_sha,"collectReceipt":sha(cr) if g else None,"files":files,"nativeProbeLog":sha(folder/"native.log")})
                parent,rc=validate_receipt(receipt,work,g,parent_sha);prevgen=receipt
            if not g:bank=parent/"rules.json"
            else:
                met=read(parent/"metrics.json");total_games+=met["episodes"];total_rows+=met["rows"]
        if upto<a.gens:
            status={"schema":"fighter-checkpoint-only/v1","generation":upto,"target":a.gens,"next":upto+1,"commit":sha(prevgen),"rows":total_rows,"episodes":total_games,"done":False}
            if not (work/"DONE.json").exists():write(work/"STATUS.json",status)
            print(json.dumps(status));return
        final={"schema":"fighter-done/v1","generations":a.gens,"episodes":total_games,"steps":a.gens,"rows":total_rows,"run":sha(contract),"finalCommit":sha(prevgen),"finalDir":str(parent.relative_to(work).as_posix()),"files":pinset(parent,NETFILES),"nativeProbeLog":sha(prevgen.parent/"native.log"),"bytes":size(work) if not (work/"DONE.json").exists() else read(work/"DONE.json")["bytes"],"deploy":False,"skillClaim":False}
        ck(total_games==a.gens*a.games,"not all episodes finished")
        if (work/"DONE.json").exists():ck(read(work/"DONE.json")==final,"completion drift")
        else:
            write(work/"STATUS.json",{"state":"publishing-done","finalCommit":sha(prevgen),"done":False})
            write(work/"DONE.json",final)
        print(json.dumps(final))
def main():
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--repo",default=str(ROOT));p.add_argument("--rule-bank",default=str(ROOT/"tools/decksearch/models/v6_cloud_20k/sv2_01_ast_bank.json"))
    p.add_argument("--collector-dll",default=str(HERE/"overnight_fighter_collector/bin/Release/net10.0/OvernightFighter.dll"));p.add_argument("--private-host");p.add_argument("--disk-mib",type=int,default=1024);p.add_argument("--through",type=int);p.add_argument("--gens",type=int,default=2);p.add_argument("--games",type=int,default=4);p.add_argument("--base-seed",type=int,required=True);p.add_argument("--init-seed",type=int,required=True);p.add_argument("--dim",type=int,default=32,choices=[32,64]);p.add_argument("--layers",type=int,default=1,choices=[1,2]);p.add_argument("--wall-secs",type=int,default=1800)
    run(p.parse_args())
if __name__=="__main__":main()
