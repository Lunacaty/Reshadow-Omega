"""Launch the sealed R51 policy capsule on fresh natural openings."""
from pathlib import Path
from types import SimpleNamespace
import argparse,hashlib,json,os,sys

def digest(p):
    with open(p,"rb") as h:return hashlib.file_digest(h,"sha256").hexdigest()

def verified(home):
    descriptor=json.loads((home/"release.json").read_text())
    if descriptor["kind"] not in ("res-v8-closed-execution-51","res-v8-closed-execution-63"):raise ValueError("bad manifest")
    for item,expected in descriptor["files"].items():
        p=home/item
        if p.is_symlink() or not p.resolve(strict=True).is_relative_to(home) or digest(p)!=expected:
            raise ValueError("invalid file "+item)
    print("VERIFIED",descriptor["kind"],len(descriptor["files"]),descriptor["head"],flush=True)
    return descriptor

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--inspect",action="store_true")
    p.add_argument("--out",type=Path)
    p.add_argument("--seed",type=int)
    p.add_argument("--count",type=int)
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--lanes",type=int,default=312)
    c=p.parse_args()
    home=Path(__file__).resolve().parent
    meta=verified(home)
    if c.inspect:return
    if c.count is None:c.count=meta.get("cases",784)
    if not sys.platform.startswith("linux"):p.error("Linux with CUDA required")
    if (not c.seed or not 0<c.seed<2**31-1 or c.seed in meta["reserved"] or not c.out or
        c.count<784 or c.count>4704 or c.count%784 or not 1<=c.workers<=24 or not 16<=c.lanes<=768):
        p.error("fresh seed, output and legal arena bounds required")
    dst=c.out.resolve()
    if dst==home or home in dst.parents or dst.exists():p.error("fresh directory outside release required")
    os.umask(0o077);os.chdir(home)
    sys.path[:0]=[str(home/"ops"),str(home)]
    for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):os.environ[k]="1"
    os.environ["PATH"]=str(home/"bin")+os.pathsep+os.environ["PATH"]
    os.environ["DOTNET_gcServer"]="0"
    import torch
    if not torch.cuda.is_available():raise RuntimeError("CUDA not available")
    torch.set_num_threads(1)
    from navigation_ballot import run
    dst.mkdir(parents=True);(dst/"progress").mkdir()
    c=SimpleNamespace(**vars(c))
    c.policy=home/"planner.pt";c.out=dst/"games";c.job=dst/"progress"
    c.generation=13;c.mode="coupled";c.budget=12;c.bank=home/"rules.json"
    c.route=home/"calibration";c.weights=home/"prior.bin";c.scope=meta["scope"]
    if meta["kind"]=="res-v8-closed-execution-63":
        c.extension=home/"clock/time.bin";c.generation=meta["generation"]
        if meta["clock"]!=digest(c.extension):raise ValueError("inconsistent time policy")
    run(c)

if __name__=="__main__":main()
