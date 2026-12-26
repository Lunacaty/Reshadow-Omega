"""Freeze the validated R51 planner as a reproducible private Linux release.
The receipt is derived from already closed paired games; packaging requires
nothing from the test games except their checksum-linked protocol and outcome summary.
"""
from pathlib import Path
import ast,gzip,hashlib,io,json,os,sys,tarfile,time

BASE="b0d867d6fda6a1757511d556e353bd83a43c92734c3bb8c4b3807278e72ba652"
def digest(s):return hashlib.sha256(s).hexdigest()
def as_json(o):return (json.dumps(o,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
def build(root,number):
    if number not in (349,365,"391b"):raise ValueError("unknown frozen study")
    tag="e"+str(number)
    adapt=number=="391b"
    scope="live" if number==365 or adapt else "together"
    rev="r63" if adapt else "r50b"
    version="contingent-planning-63" if adapt else "anticipating-execution-v1"
    cohort=1568 if adapt else 784
    dst=root/"candidates";name="v8-closed-execution-"+tag
    parent=dst/"v8-closed-loop-e291.tar.gz";e,=root.glob(tag+"-*.tar.gz")
    REPORT=e.with_suffix(".gz.sha256").read_text().split()[0]
    out=dst/(name+".tar.gz")
    if out.exists():raise FileExistsError("already packaged")
    for p,h in ((parent,BASE),(e,REPORT)):
        with p.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=h:raise ValueError(p.name)
    def take(ar,obj):
        if not obj.isfile() or ".." in obj.name.split("/") or obj.name.startswith("/"):raise ValueError(obj.name)
        return ar.extractfile(obj).read()
    with tarfile.open(root/"e344-trained-navigator.tar.gz") as f:
        prior=f.extractfile("e344/prior.bin").read()
        semantics=f.extractfile("e344/semantics.bin").read()
        calibration=json.load(f.extractfile("e344/summary.json"))
    if adapt:
        with tarfile.open(root/"e385-time-policy.tar.gz") as t:
            timed=t.extractfile("e385/time.bin").read()
            proof=t.extractfile("e385/summary.json").read()
            summary=json.loads(proof)
    with tarfile.open(e) as f:
        receipt=json.load(f.extractfile(tag+"/summary.json"))
        protocol=json.load(f.extractfile(tag+"/protocol.json"))
        scripts={}
        for o in f:
            area,_,module=o.name.rpartition("/")
            if area not in ("job","jobs/"+tag) or not module.endswith(".py"):continue
            if module in scripts:raise ValueError("ambiguous job source")
            scripts[module]=take(f,o)
    if adapt and not (
        summary["trial"] and summary["version"]=="public-time-policy-60" and
        digest(proof)==protocol["time_training"] and digest(timed)==summary["binary"]==protocol["time_policy"] and
        digest(semantics)==summary["semantics"] and protocol["count"]==cohort and
        protocol["plan"]=="coupled" and not protocol["learn_live"] and
        protocol["opening"]=="same" and min(q["net"] for q in receipt["rivals"])>0 and
        receipt["adaptation"]["accepted"]>0):raise ValueError("temporal release gate")
    if not (calibration["trial"] and calibration["binary"]==digest(prior)==protocol["weights"] and
         protocol["split"]=="evaluation only" and protocol["version"]==version and
         protocol["terminal_scope"]==receipt["scope"]==scope and protocol["solver"]==12 and
         protocol["engine"]==digest((root/rev/"bin/DeckSearch.dll").read_bytes()) and
         protocol["policy"]=="a3f89dedc764796e2591a31d8739f524d7a16e03f285757d34e195a4ea4d472e" and
         digest(scripts["wave.py"])==protocol["bridge"] and digest(scripts["navigation_ballot.py"])==protocol["driver"] and
         digest(scripts["development.py"])==protocol["planner"] and digest(scripts["projection_bundle.py"])==protocol["capsule"] and
         receipt["complete"]==cohort and receipt["unknown"]==receipt["unchanged_mismatch"]==0 and
         receipt["gain_ci95"][0]>0 and len(receipt["rivals"])==4):raise ValueError("planner or performance gate")
    # Keep every module whose identity the frozen policy checks, plus all
    # local static dependencies. Do not export private game trajectories.
    def symbols(tree,key):
        for n in tree.body:
            if isinstance(n,ast.Assign) and any(isinstance(q,ast.Name) and q.id==key for q in n.targets):
                return ast.literal_eval(n.value)
        raise ValueError(key)
    fixed=symbols(ast.parse(scripts["projection_bundle.py"]),"MODULES")
    todo=["navigation_ballot.py"]+[x+".py" for x in fixed];sources={}
    while todo:
        k=todo.pop()
        if k in sources:continue
        code=scripts[k]
        sources[k]=code
        for node in ast.walk(ast.parse(code)):
            if isinstance(node,ast.ImportFrom) and node.module and node.module+".py" in scripts:
                todo.append(node.module+".py")
            if isinstance(node,ast.Import):
                todo.extend(x.name+".py" for x in node.names if x.name+".py" in scripts)
    run=Path(__file__).with_name("run_closed_execution.py").read_bytes();ast.parse(run)
    manifest=dict(kind="res-v8-closed-execution-63" if adapt else "res-v8-closed-execution-51",head=digest(prior),planner=protocol["policy"],
        engine=protocol["engine"],bank=protocol["bank"],scope=scope,solver=12,
        reserved=[protocol["seed"],477118289,612096631,564971131,576193207,562083139,585718147,
            620294599,649622083,658348219,489377653,498037733,533215411,632597311,727615193,
            718912493,758413429,779630617,679681271,696193921],
        files={},result=receipt["all_effect"],ci=receipt["gain_ci95"],receipt=REPORT)
    files=manifest["files"]
    tmp=out.with_suffix(".partial-"+str(time.time_ns()))
    with tmp.open("xb") as handle,gzip.GzipFile(filename="",fileobj=handle,mode="wb",compresslevel=1,mtime=0) as raw,tarfile.open(mode="w|",fileobj=raw,format=tarfile.PAX_FORMAT) as archive:
        def put(k,data,mode=0o600,log=True):
            if k in files:raise ValueError(k)
            leaf=tarfile.TarInfo(name+"/"+k);leaf.size=len(data);leaf.mode=mode
            archive.addfile(leaf,io.BytesIO(data))
            if log:files[k]=digest(data)
        with tarfile.open(parent) as f:
            for o in f:
                k=o.name.split("/",1)[1]
                if k in ("bin/DeckSearch.dll",):continue
                if k.startswith(("tools/","roster/","bin/","game/")) or k in ("rules.json","planner.pt"):
                    put(k,take(f,o),0o700 if o.mode&0o111 else 0o600)
                if k=="release.json":
                    old_meta=json.loads(take(f,o))
                    manifest["reserved"]=sorted(set(manifest["reserved"]+old_meta["reserved"]))
        if files["planner.pt"]!=protocol["policy"]:raise ValueError("wrong player")
        put("bin/DeckSearch.dll",(root/rev/"bin/DeckSearch.dll").read_bytes())
        if adapt:
            put("clock/time.bin",timed)
            put("clock/summary.json",proof)
            manifest.update(clock=digest(timed),cases=cohort,generation=protocol["generation"],
                            deferred=receipt["adaptation"],paired_scope="same planner and terminal policy; contingent continuation only")
        for k,v in sorted(sources.items()):put("ops/"+k,v)
        put("run.py",run)
        put("prior.bin",prior)
        put("README.md",("## Reshadow V8 "+tag+"\\n\\nLinux NVIDIA CUDA, .NET runtime on PATH, Python 3.11+, PyTorch and NumPy.\\n"
            "Check: python -B run.py --inspect\\n"
            "New paired evaluation only: python -B run.py --out /private/fresh-output --seed FRESH_INTEGER\\n"
            "A full run uses "+str(cohort)+" fresh pairs and 18 projected continuations per proposal. Use a new seed that was never part of training or evaluation.\\n"
            "The challenger applies the verified finishing policy with scope "+scope+"; both pilots use the same planner. The baseline and player use the same seat, balanced across the test.\\n"
            "Keep this artifact and its game records private.\\n").replace("\\n","\n").encode())
        put("calibration/summary.json",as_json(calibration))
        put("calibration/semantics.bin",semantics)
        put("release.json",as_json(manifest),log=False)
    with tarfile.open(tmp,"r|gz") as f:
        remaining=set(files)
        for o in f:
            key=o.name.split("/",1)[1]
            if key=="release.json":assert json.loads(take(f,o))==manifest;continue
            if digest(take(f,o))!=files[key]:raise ValueError(key)
            remaining.remove(key)
        if remaining:raise ValueError(remaining)
    tmp.rename(out)
    with out.open("rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
    with out.with_suffix(out.suffix+".sha256").open("x") as f:f.write(h+"  "+out.name+"\n")
    print(out.name,out.stat().st_size,h,flush=True)
    print("private release",len(files),len(sources),sorted(sources))
if __name__=="__main__":
    build(Path(sys.argv[1]),"391b" if sys.argv[2]=="391b" else int(sys.argv[2]))
