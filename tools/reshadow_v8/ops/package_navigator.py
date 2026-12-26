"""Package the private navigator from EroPC's already frozen training archives."""
from pathlib import Path
import ast,gzip,hashlib,io,json,os,sys,tarfile,time

BASE="b0d867d6fda6a1757511d556e353bd83a43c92734c3bb8c4b3807278e72ba652"
REPORT="27ac706d2127d7ef20a5ebeba359b6343e73a68a359cb876f28a636d66a202f6"
def digest(s):return hashlib.sha256(s).hexdigest()
def as_json(o):return (json.dumps(o,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
def build(root):
    dst=root/"candidates";name="v8-navigator-e346"
    parent=dst/"v8-closed-loop-e291.tar.gz";e=root/"e346-neural-held.tar.gz"
    dst_bin=dst/(name+".bin");out=dst/(name+".tar.gz")
    if out.exists() or dst_bin.exists():raise FileExistsError("already packaged")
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
    with tarfile.open(e) as f:
        receipt=json.load(f.extractfile("e346/summary.json"))
        protocol=json.load(f.extractfile("e346/protocol.json"))
        scripts={o.name.split("/",1)[1]:take(f,o) for o in f if o.name.startswith("job/") and o.name.endswith(".py") and o.name.count("/")==1}
    with tarfile.open(root/"e291-planning-weight.tar.gz") as f:
        old=json.load(f.extractfile("e291/summary.json"))
    if not (calibration["trial"] and calibration["binary"]==digest(prior)==protocol["weights"]
            and protocol["solver"]==12 and protocol["engine"]==digest((root/"r50/bin/DeckSearch.dll").read_bytes())
            and protocol["actor"]==old["components"]["program"] and protocol["finish"]==old["components"]["sequence"]
            and protocol["rivals"]==old["opponents"] and digest(scripts["wave.py"])==protocol["bridge"]
            and digest(scripts["navigator_match.py"])==protocol["driver"] and receipt["complete"]==3136
            and receipt["unknown"]==0 and receipt["gain_ci95"][0]>0):
        raise ValueError("snapshot drift")
    # Include exactly the dependency closure of this model. No training receipts,
    # opponent traces, shell histories, credentials, caches or optimizer state.
    todo=["navigator_match.py"];sources={}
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
    run=Path(__file__).with_name("run_navigator.py").read_bytes();ast.parse(run)
    manifest=dict(kind="res-v8-verified-navigator-1",head=digest(prior),actor=protocol["actor"],
        finish=protocol["finish"],rivals=protocol["rivals"],bank=protocol["bank"],
        engine=protocol["engine"],solver=12,reserved=[protocol["seed"],477118289],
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
                    put("carrier.pt" if k=="planner.pt" else k,take(f,o),0o700 if o.mode&0o111 else 0o600)
                if k=="release.json":
                    old_meta=json.loads(take(f,o))
                    manifest["reserved"]=sorted(set(manifest["reserved"]+old_meta["reserved"]))
        if files["carrier.pt"]!=old["sha"]:raise ValueError("wrong player")
        put("bin/DeckSearch.dll",(root/"r50/bin/DeckSearch.dll").read_bytes())
        for k,v in sorted(sources.items()):put("ops/"+k,v)
        put("run.py",run)
        put("prior.bin",prior)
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
    with dst_bin.open("xb") as b:b.write(prior)
    tmp.rename(out)
    for file in (out,dst_bin):
        with file.open("rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
        with file.with_suffix(file.suffix+".sha256").open("x") as f:f.write(h+"  "+file.name+"\n")
        print(file.name,file.stat().st_size,h,flush=True)
    print("private release",len(files),len(sources),sorted(sources))
if __name__=="__main__":
    build(Path(sys.argv[1]))
