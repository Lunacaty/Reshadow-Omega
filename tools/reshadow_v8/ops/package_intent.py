"""Build a private runnable policy from a closed paired evaluation and its training archives."""
from pathlib import Path
import ast,gzip,hashlib,io,json,os,sys,tarfile,time

BASE="b0d867d6fda6a1757511d556e353bd83a43c92734c3bb8c4b3807278e72ba652"
REPORT="369b38c4afd94c92beff31cd3febd092c8ed33c60533e0737ac1625935aa6625"
def digest(s):return hashlib.sha256(s).hexdigest()
def as_json(o):return (json.dumps(o,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
def build(root,number=363):
    if number not in (363,389,393,396):raise ValueError("unknown paired release")
    adaptive=number in (389,393,396)
    revision=number==396
    treatment=number in (393,396)
    tag="e"+str(number)
    dst=root/"candidates";name={363:"v8-intent-e363",389:"v8-continuation-e389",393:"v8-outcome-e393",396:"v8-revision-e396"}[number]
    parent=dst/"v8-closed-loop-e291.tar.gz"
    e=root/{363:"e363-temporal-held.tar.gz",389:"e389-public-suffix-held.tar.gz",
            393:"e393-outcome-trials-held.tar.gz",396:"e396-revisable-held.tar.gz"}[number]
    report=e.with_suffix(".gz.sha256").read_text().split()[0] if adaptive else REPORT
    engine=(root/{363:"r50e",389:"r61",393:"r62",396:"r65"}[number]/"bin/DeckSearch.dll").read_bytes()
    dst_bin=dst/(name+".bin");out=dst/(name+".tar.gz")
    if out.exists() or dst_bin.exists():raise FileExistsError("already packaged")
    for p,h in ((parent,BASE),(e,report)):
        with p.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=h:raise ValueError(p.name)
    def take(ar,obj):
        if not obj.isfile() or ".." in obj.name.split("/") or obj.name.startswith("/"):raise ValueError(obj.name)
        return ar.extractfile(obj).read()
    with tarfile.open(root/"e344-trained-navigator.tar.gz") as f:
        prior=f.extractfile("e344/prior.bin").read()
        semantics=f.extractfile("e344/semantics.bin").read()
        calibration=json.load(f.extractfile("e344/summary.json"))
    with tarfile.open(root/"e361-intent-prior.tar.gz") as f:
        command=f.extractfile("e361/intent.bin").read()
        paired=json.load(f.extractfile("e361/summary.json"))
        paired_bytes=f.extractfile("e361/summary.json").read()
        cmd_table=f.extractfile("e361/semantics.bin").read()
    with tarfile.open(e) as f:
        receipt=json.load(f.extractfile(tag+"/summary.json"))
        protocol=json.load(f.extractfile(tag+"/protocol.json"))
        if (protocol["split"]!="evaluation only" or
            receipt["receipt"]!=digest(f.extractfile(tag+"/arena/games.jsonl").read()) or
            protocol["assignment"]!=digest(f.extractfile(tag+"/assignment.json").read())):
            raise ValueError("unconfirmed outcome source")
        scripts={}
        for o in f:
            area,_,module=o.name.rpartition("/")
            if area not in ("job","jobs/"+tag) or not module.endswith(".py"):continue
            if module in scripts:raise ValueError("ambiguous job file")
            scripts[module]=take(f,o)
    if adaptive:
        with tarfile.open(root/"e385-time-policy.tar.gz") as f:
            temporal=f.extractfile("e385/time.bin").read()
            training=f.extractfile("e385/summary.json").read()
        model=json.loads(training)
        a=receipt.get("adaptation")
        if treatment:
            inter=receipt["intervention"]
            if (inter["checks"]!=4*inter["proposals"] or inter["evidence"]<2*inter["accepted"]
                or any(r["net"]<=0 for r in receipt["rivals"]) or receipt["mulligan_difference"]):
                raise ValueError("incomplete paired treatment")
        if (a is not None)!=(not treatment or revision):
            raise ValueError("incorrect closing mechanism")
        if (digest(training)!=protocol["time_training"] or not model["trial"] or
            digest(temporal)!=protocol["time_policy"] or model["binary"]!=digest(temporal) or
            model["semantics"]!=digest(semantics) or (a is not None and (a["checks"]!=3*a["proposed"] or
            a["supported"]!=a["accepted"]*3+a["two"]*2+a["one"])) or receipt["unchanged_mismatch"]):
            raise ValueError("unqualified temporal prior")
    with tarfile.open(root/"e291-planning-weight.tar.gz") as f:
        old=json.load(f.extractfile("e291/summary.json"))
    if not (calibration["trial"] and calibration["binary"]==digest(prior)==protocol["weights"]
            and protocol["solver"]==12 and protocol["engine"]==digest(engine)
            and protocol["actor"]==old["components"]["program"] and protocol["finish"]==old["components"]["sequence"]
            and protocol["rivals"]==old["opponents"] and digest(scripts["wave.py"])==protocol["bridge"]
            and digest(scripts["intent_match.py"])==protocol["driver"] and receipt["complete"]==(4704 if adaptive else 3136)
            and receipt["unknown"]==0 and receipt["gain_ci95"][0]>0
            and paired["trial"] and protocol["version"]=={363:"paired-command-55",389:"paired-adaptive-61",
                393:"paired-outcome-62",396:"paired-revision-65"}[number]
            and protocol["parent"]==digest(paired_bytes) and protocol["preparation"]==paired["binary"]==digest(command)
            and semantics==cmd_table and (adaptive or (receipt["preparation"]["renew"]==5
            and receipt["preparation"]["check_again"]==18))):
        raise ValueError("snapshot drift")
    # Include exactly the dependency closure of this model. No training receipts,
    # opponent traces, shell histories, credentials, caches or optimizer state.
    todo=["intent_match.py"];sources={}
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
    run=Path(__file__).with_name("run_intent.py").read_bytes();ast.parse(run)
    manifest=dict(kind="res-v8-verified-command-1",head=digest(prior),intent=digest(command),actor=protocol["actor"],
        finish=protocol["finish"],rivals=protocol["rivals"],bank=protocol["bank"],
        engine=protocol["engine"],solver=12,reserved=[protocol["seed"],477118289,612096631,564971131,576193207,562083139,585718147,620294599,649622083,658348219,489377653,498037733,533215411],
        files={},result=receipt["all_effect"],ci=receipt["gain_ci95"],receipt=report)
    if adaptive:
        manifest.update(kind={389:"res-v8-continuation-61",393:"res-v8-outcome-62",396:"res-v8-revision-65"}[number],
                        time_policy=digest(temporal),adaptive=not treatment or revision,
                        treatment=treatment,revision=revision)
        if treatment:
            manifest["reserved"]+=[830426147,839915983,226118351,372928557]
        if revision and protocol.get("marginal"):
            with tarfile.open(root/"e394-delay-rank.tar.gz") as f:
                offer=f.extractfile("e394/marginal.pt").read()
                facts=f.extractfile("e394/summary.json").read()
            if (digest(offer)!=protocol["marginal"] or digest(scripts["delay_rank.py"])!=protocol["nominator"]
                    or not json.loads(facts)["trial"] or json.loads(facts)["sha"]!=digest(offer)):
                raise ValueError("marginal provenance")
            manifest.update(proposal=digest(offer))
        manifest["reserved"]+=[r["seed"] for r in model["records"]]+[798115727,801932723,809537423,821653211,826179119]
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
                    put("carrier.pt" if k=="planner.pt" else k,take(f,o),0o700 if o.mode&0o111 else 0o600)
                if k=="release.json":
                    old_meta=json.loads(take(f,o))
                    manifest["reserved"]=sorted(set(manifest["reserved"]+old_meta["reserved"]))
        if files["carrier.pt"]!=old["sha"]:raise ValueError("wrong player")
        put("bin/DeckSearch.dll",engine)
        for k,v in sorted(sources.items()):put("ops/"+k,v)
        put("run.py",run)
        put("prior.bin",prior)
        put("intent.bin",command)
        if adaptive:
            put("temporal/time.bin",temporal)
            put("temporal/summary.json",training)
            if manifest.get("proposal"):
                put("effect/marginal.pt",offer)
                put("effect/summary.json",facts)
            story={389:"Both arms use E260 with R50. The challenger can replan a suffix as observations change.",
                   393:"Both arms use E260 with R50. The challenger compares its move and alternate continuations through projected terminal outcomes.",
                   396:"Both arms use E389. The challenger additionally nominates paired exchanges and reviews resource deferrals."}[number]
            put("README.md",(f"## Reshadow V8 E{number}\n\nLinux, NVIDIA CUDA, .NET runtime, Python 3.11+, PyTorch and NumPy.\n\n"
                "Run `python -B run.py --inspect` to check package contents. Use `python -B run.py --seed 978312719 --out ../fresh-978312719` for a new paired study. "
                f"{story} "
                "The included aggregate result measures that full system at a higher search budget.\n").encode())
        put("paired/summary.json",paired_bytes)
        put("paired/semantics.bin",cmd_table)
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
    artifacts=[out]
    # These are new controllers, not renamed copies of the E385 model.
    if not treatment:
        with dst_bin.open("xb") as b:b.write(temporal if adaptive else command)
        artifacts.append(dst_bin)
    tmp.rename(out)
    for file in artifacts:
        with file.open("rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
        with file.with_suffix(file.suffix+".sha256").open("x") as f:f.write(h+"  "+file.name+"\n")
        print(file.name,file.stat().st_size,h,flush=True)
    print("private release",len(files),len(sources),sorted(sources))
if __name__=="__main__":
    build(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else 363)
