"""V8 storage reserve. Inspects only explicitly closed, generated artifacts.

A worker has to be active for reclamation. A raw historical JSONL can leave
its original location only after a byte-for-byte verified gzip is committed.
A transfer tar additionally needs an existing local receipt and every
source member verified. No checkpoint or open file is a reclaim target.
"""
from pathlib import Path
from contextlib import contextmanager
from archive_space import b,t,safe,file_hash,token,in_use,sha
import hashlib,json,os,re,time,shutil,tarfile,gzip,fcntl,sys

HERE=Path(__file__).resolve().parent
LOG=HERE/"events.jsonl"
M=1024**2

def event(k,**details):
    with LOG.open("a") as f:
        row=dict(utc=int(time.time()),kind=k,**details)
        f.write(json.dumps(row,separators=(",",":"))+"\n")
        f.flush();os.fsync(f.fileno())

def available():
    return tuple(shutil.disk_usage(p).free//M for p in (b,t))

def is_own(name):
    return re.fullmatch("e[0-9]{2,3}[ab]?",name) and (b/"jobs"/name/"result.code").is_file()

def running():
    # Never mutate or signal any process. This only affects service lifetime.
    jobs=[]
    for j in (b/"jobs").glob("e[0-9]*"):
        if not re.fullmatch("e[0-9]+",j.name) or int(j.name[1:])<209:continue
        try:
            pid=int((j/"pid").read_text())
            if not (j/"result.code").exists() and str(j).encode() in (Path("/proc")/str(pid)/"cmdline").read_bytes():
                jobs.append(j.name)
        except (OSError,ValueError):pass
    return jobs

def transfer(paths,receipts,limit,root):
    for p in paths:
        if shutil.disk_usage(root).free//M>=limit:return
        name=p.name;group=name.split("-")[0]
        if name not in receipts or not re.fullmatch(r"e[0-9a-z-]+\.tar\.gz",name) or not is_own(group):continue
        if not safe(p,root) or token(p)[:2] in in_use():continue
        old=token(p);digest=receipts[name]
        if not re.fullmatch("[0-9a-f]{64}",digest) or digest!=file_hash(p):continue
        n=0;ok=True
        with tarfile.open(p,"r|gz") as f:
            for item in f:
                if item.isdir():continue
                part=Path(item.name)
                if not item.isfile() or part.is_absolute() or ".." in part.parts:ok=False;break
                choices=[t/part,t/group/part,b/part,b/"jobs"/group/part]
                src=next((s for s in choices if s!=p and (safe(s,t) or safe(s,b)) and
                           s.stat().st_size==item.size),None)
                if src is None:ok=False;break
                with f.extractfile(item) as member:
                    if sha(member)!=file_hash(src):ok=False;break
                n+=1
        if n and ok and token(p)==old and old[:2] not in in_use():
            event("transport-redundant",file=name,sha=digest,size=old[2],members=n)
            p.unlink()

def cold():
    # V8 training and evaluation runs superseded by the newer policy.
    # Retain metadata and all weights at their original paths.
    candidates=[]
    for folder in t.glob("e[0-9][0-9]"):
        if not is_own(folder.name) or int(folder.name[1:])>79:continue
        for name in ("samples.jsonl","private_steps.jsonl","hidden_meta.jsonl"):
            for f in folder.rglob(name):
                if safe(f,t) and f.stat().st_size>2*M and f.stat().st_nlink==1:
                    candidates.append(f)
    return sorted(candidates,key=lambda p:-p.stat().st_size)

def compact(limit):
    for p in cold():
        if available()[1]>=limit:return
        dest=p.with_name(p.name+".v8cold.gz")
        part=dest.with_name(dest.name+".part")
        old=token(p)
        if old[:2] in in_use() or dest.exists() or part.exists():continue
        if available()[1]<max(40,old[2]//M+8):continue
        checksum=hashlib.sha256()
        with p.open("rb") as source,gzip.open(part,"xb",compresslevel=2) as out:
            for chunk in iter(lambda:source.read(M),b""):
                checksum.update(chunk);out.write(chunk)
        with gzip.open(part,"rb") as f:
            if sha(f)!=checksum.hexdigest():raise ValueError("cold archive verification")
        if token(p)!=old or old[:2] in in_use() or file_hash(p)!=checksum.hexdigest():continue
        with part.open("rb") as f:os.fsync(f.fileno())
        part.replace(dest)
        event("cold",file=str(p.relative_to(t)),size=old[2],sha=checksum.hexdigest(),
              compressed=dest.stat().st_size)
        p.unlink()

def restore(relative):
    # Optional manual rehydration, never an automatic broad extraction.
    p=t/relative;z=p.with_name(p.name+".v8cold.gz")
    if p.exists() or p.resolve()!=p or not safe(z,t):raise ValueError("restore path")
    seq=[row for row in map(json.loads,LOG.open()) if row["kind"]=="cold" and row["file"]==relative]
    if not seq or available()[1]<seq[-1]["size"]//M+750:raise ValueError("restore margin")
    with gzip.open(z,"rb") as f, p.open("xb") as out:shutil.copyfileobj(f,out,M)
    if file_hash(p)!=seq[-1]["sha"]:raise ValueError("restore verification")
    event("restored",file=relative)

def pack_index():
    # A sealed projection already contains the exact three prejoin tensors.
    import numpy as np
    for d in sorted(t.glob("e[0-9][0-9][0-9]")):
        if not is_own(d.name) or int(d.name[1:])<206:continue
        p=d/"prejoin.npz";q=d/"projected.npz";s=d/"summary.json"
        if not all(safe(z,t) for z in (p,q,s)):continue
        tok=token(p)
        if tok[:2] in in_use() or file_hash(q)!=json.loads(s.read_text()).get("experience",{}).get("sha"):continue
        with np.load(p,allow_pickle=False) as a,np.load(q,allow_pickle=False) as r:
            if set(a.files)!={"meta","states","menu"}:continue
            if not all(np.array_equal(a[k],r[k]) for k in a.files):continue
        if token(p)==tok and tok[:2] not in in_use():
            event("joined",file=str(p.relative_to(t)),source=file_hash(p),parent=file_hash(q),size=tok[2])
            p.unlink()

def care(force=False):
    with (HERE/"guard.lock").open("a+") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        before=available()
        receipts=json.loads((HERE/"local-verified.json").read_text())
        if force or before[0]<1250:
            transfer(sorted((b/"models").glob("e*.tar.gz")),receipts,2450,b)
        if force or before[1]<1650:
            transfer(sorted((p for p in t.glob("e*.tar.gz") if safe(p,t)),key=lambda p:-p.stat().st_size),receipts,3300,t)
            if available()[1]<2300:pack_index()
            if available()[1]<2300:compact(2600)
        after=available()
        event("check",before=before,after=after)
        return after

def guard():
    lease=time.monotonic()+12*3600
    last=time.monotonic()
    while time.monotonic()<lease and not (HERE/"STOP").exists():
        jobs=running()
        if jobs:last=time.monotonic()
        if not jobs and time.monotonic()-last>1200:break
        w,a=available()
        (HERE/"live.tmp").write_text(json.dumps(dict(workspace=w,training=a,last=int(time.time()),jobs=jobs)))
        (HERE/"live.tmp").replace(HERE/"live.json")
        if jobs and (w<1250 or a<1650):
            try:care()
            except Exception as ex:event("care-error",error=type(ex).__name__)
        time.sleep(30)
    event("expired")

if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="storage":print(available())
    if sys.argv[1]=="closed":print(care(True))
    if sys.argv[1]=="guard":guard()
    if sys.argv[1]=="startup":
        event("started")
        try:print(care(True),flush=True)
        except Exception as ex:event("startup-failed",error=type(ex).__name__)
        guard()
    if sys.argv[1]=="restore":restore(sys.argv[2])

