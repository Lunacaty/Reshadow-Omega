"""Lossless workspace housekeeping for completed V8 outputs.

1. Immutable, byte-identical generated rule tables share a read-only file.
2. Erase a transient transfer archive ONLY if local SHA256, a pre-existing
   receipt, cloud SHA256, AND still-present original cloud member bytes all
   agree. Never operates on a weight, source dataset or log itself.
"""
from pathlib import Path, PurePosixPath
import argparse,os,hashlib,stat,re,json,shutil,tarfile,sys
from collections import defaultdict

b=Path("/workspace/reshadow_v8_20261212")
t=Path("/dev/shm")/b.name
if b.resolve()!=b or t.resolve()!=t:raise ValueError("unexpected redirection")

def safe(path,root):
    return path.resolve()==path and path.is_relative_to(root) and path.is_file()

def sha(stream):
    h=hashlib.sha256()
    for piece in iter(lambda:stream.read(2**20),b""):h.update(piece)
    return h.hexdigest()

def file_hash(p):
    with p.open("rb") as f:return sha(f)

def in_use():
    keys=set()
    for proc in Path("/proc").glob("[0-9]*/fd"):
        try:
            for p in proc.iterdir():
                try:
                    key=p.stat()
                    if stat.S_ISREG(key.st_mode):keys.add((key.st_dev,key.st_ino))
                except OSError:pass
        except OSError:pass
    return keys

def token(p):
    x=p.stat()
    return x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns

def tables(opened):
    groups=defaultdict(list)
    for p in t.glob("e*/gen_*/data/rule_index.json"):
        job=p.relative_to(t).parts[0]
        if not re.fullmatch(r"e[0-9]{2}[ab]?",job):continue
        if not (b/"jobs"/job/"result.code").exists() or not safe(p,t):continue
        if token(p)[:2] in opened:continue
        groups[file_hash(p)].append(p)
    n=total=0
    for key,paths in groups.items():
        if len(paths)<2:continue
        total+=max(0,len({token(p)[:2] for p in paths})-1)*paths[0].stat().st_size
        if not commit:continue
        base=paths[0]
        before=token(base)
        assert file_hash(base)==key
        base.chmod(0o400)
        # These are immutable receipts. Preserve the exact original paths.
        for p in paths[1:]:
            if token(p)[:2]==before[:2]:continue
            old=token(p)
            candidate=p.with_name("rule_index.dedup.tmp")
            if candidate.exists() or old[:2] in opened:continue
            if file_hash(p)!=key or token(p)!=old or token(base)!=before:raise ValueError("table changed")
            os.link(base,candidate,follow_symlinks=False)
            if not os.path.samefile(candidate,base):raise ValueError("table link")
            os.replace(candidate,p);n+=1
            record("immutable",str(p.relative_to(t)),str(base.relative_to(t)),key)
        if not os.path.samefile(base,paths[-1]) or file_hash(base)!=key:raise ValueError("table receipt")
    print("tables",len(groups),n,total//1048576,"MiB",flush=True)

def archives(receipts,opened):
    size=0
    for loc in ("receipted_stage_1849","receipted_stage_2019","models"):
        for p in sorted((b/loc).glob("e*.tar.gz")):
            if not safe(p,b) or token(p)[:2] in opened or p.name not in receipts:continue
            if not re.fullmatch(r"e[0-9a-z-]+\.tar\.gz",p.name):continue
            key=receipts[p.name]
            old=token(p)
            if not re.fullmatch(r"[0-9a-f]{64}",key) or key!=file_hash(p):continue
            job=p.name.split("-")[0]
            source=t/job if loc=="models" else t
            match=0;missing=0
            with tarfile.open(p,"r|gz") as tf:
                for r in tf:
                    if r.isdir():continue
                    if not r.isfile() or not r.size>=0:missing+=1;break
                    path=PurePosixPath(r.name)
                    if path.is_absolute() or ".." in path.parts or not path.parts:missing+=1;break
                    options=[source/path,b/path,t/path]
                    src=next((v for v in options if (safe(v,t) or safe(v,b)) and v!=p and v.stat().st_size==r.size),None)
                    if src is None:missing+=1;break
                    with tf.extractfile(r) as member:
                        if sha(member)!=file_hash(src):missing+=1;break
                    match+=1
            if not match or missing or old!=token(p):
                print("retained",p.name,match,missing);continue
            print("triple",p.name,match,old[2]//1048576,flush=True)
            if commit:
                if token(p)!=old or old[:2] in in_use() or file_hash(p)!=key:raise ValueError("archive changed")
                record("transfer-only",str(p.relative_to(b)),key,match,old[2])
                p.unlink()
            size+=old[2]
    print("archives",size//1048576,"MiB",flush=True)

def record(*args):
    with log.open("a",encoding="utf-8") as f:
        f.write(json.dumps(args,ensure_ascii=False)+"\n")
        f.flush();os.fsync(f.fileno())

if __name__=="__main__":
    commit=sys.argv[1]=="apply"
    log=Path(__file__).with_name("storage-receipt.jsonl")
    named=json.load(sys.stdin)
    if not isinstance(named,dict):raise ValueError("expected local archive hashes")
    opened=in_use()
    disk0=[shutil.disk_usage(dir).free for dir in (b,t)]
    tables(opened);archives(named,opened)
    disk1=[shutil.disk_usage(dir).free for dir in (b,t)]
    print("free MiB workspace/shm:",[x//1048576 for x in disk0],"->",[x//1048576 for x in disk1],flush=True)

