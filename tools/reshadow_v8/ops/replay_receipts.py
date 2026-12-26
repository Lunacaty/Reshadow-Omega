"""Offline receipts for already-backed-up self-play telemetry only.

No remote writes. Hash the whole immutable archive and each eligible member.
Use restore only with a single relative path from the signed local inventory.
"""
from pathlib import Path
import tarfile, re, sys, os, argparse, json, hashlib
M=1024**2
ALLOWED=re.compile(r"e(8[0-9]|9[0-9]|1[0-9][0-9]|2[0-9][0-9]|318|319|323|338)/(?:g[0-9]{3}_(?:teach|test)_[123]/)?(?:actions\.npy\.gz|arena/private_steps\.jsonl\.gz)")
def digest(stream):
    h=hashlib.sha256()
    for chunk in iter(lambda:stream.read(M),b""):h.update(chunk)
    return h.hexdigest()

def eligible(path):
    if not ALLOWED.fullmatch(path):return False
    group=path.split("/")[0]
    # Known training sources and rare reference trajectories stay hot.
    return group not in {"e86","e87","e99","e146","e154","e156","e157","e163","e166","e167","e168","e175","e194","e201","e208","e210","e213","e214","e217","e222","e225","e226","e229"}

def verified(arc):
    ok=arc.with_suffix(".gz.sha256")
    if not ok.is_file() or not arc.is_file() or ok.is_symlink() or arc.is_symlink():return None
    digest0,name=ok.read_text(encoding="utf-8-sig").strip().split()
    if name!=arc.name or not re.fullmatch("[a-fA-F0-9]{64}",digest0):return None
    with arc.open("rb") as f:
        if digest(f)!=digest0.lower():raise ValueError("transport changed")
    return digest0.lower()
def manifest(root,start,stop):
    inventory={}
    for arc in sorted(root.glob("e*.tar.gz")):
        m=re.fullmatch(r"e([0-9]{2,3})-[a-z0-9-]+\.tar\.gz",arc.name)
        if not m or not start<=int(m.group(1))<=stop or arc.stat().st_size<1*M or not eligible("e"+m[1]+"/actions.npy.gz"):continue
        receipt=verified(arc)
        if not receipt:continue
        with tarfile.open(arc,mode="r|gz") as f:
            for item in f:
                if not item.isfile() or not eligible(item.name) or item.size<1*M:continue
                if not start<=int(item.name.split("/")[0][1:])<=stop:continue
                with f.extractfile(item) as source:value=digest(source)
                record=dict(archive=arc.name,receipt=receipt,bytes=item.size,sha=value)
                if item.name in inventory and inventory[item.name]["sha"]!=value:raise ValueError("conflicting source")
                inventory[item.name]=record
    return inventory
def run(c):
    root=c.root.resolve()
    if root.name!="v8_persistent_20261212" or c.archive.name!=str(c.archive) or not re.fullmatch(r"replay-[a-z0-9-]+\.json",c.archive.name):raise ValueError("unexpected output")
    target=root/c.archive
    if not c.restore:
        data=manifest(root,c.start,c.stop)
        with target.open("x",encoding="utf-8") as f:json.dump(data,f,sort_keys=True,indent=1)
        print("VERIFIED COLD CANDIDATES",len(data),sum(v["bytes"] for v in data.values())//M,"MiB")
        return
    member=c.restore
    if not eligible(member) or c.destination is None:raise ValueError("one designated path required")
    proof=json.loads(target.read_text())[member]
    arc=root/proof["archive"]
    if not arc.resolve().is_relative_to(root) or proof["receipt"]!=verified(arc):raise ValueError("archive proof")
    dest=c.destination.resolve()
    if dest.parent!=root or dest.name!=Path(member).name+".return":raise ValueError("restore staging path")
    with tarfile.open(arc,mode="r|gz") as f:
        for item in f:
            if not item.isfile() or item.name!=member:continue
            if item.size!=proof["bytes"]:raise ValueError("different length")
            with f.extractfile(item) as src,dest.open("xb") as out:
                for piece in iter(lambda:src.read(M),b""):out.write(piece)
            with dest.open("rb") as q:
                if digest(q)!=proof["sha"]:raise ValueError("restore hash")
            print("RESTORED",proof["sha"])
            return
    raise FileNotFoundError("archive entry")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--start",type=int,default=80)
    p.add_argument("--stop",type=int,default=199)
    p.add_argument("--restore")
    p.add_argument("--destination",type=Path)
    run(p.parse_args())
