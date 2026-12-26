"""Run a sealed two-policy matchup from the private inference snapshot."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--inspect",action="store_true")
    p.add_argument("--seed",type=int)
    p.add_argument("--out",type=Path)
    p.add_argument("--count",type=int,default=784)
    p.add_argument("--workers",type=int,default=8)
    p.add_argument("--lanes",type=int,default=352)
    p.add_argument("--opening",choices=["direct","both","challenger"],default="direct")
    p.add_argument("--plan",choices=["direct","both","challenger"],default="challenger")
    c=p.parse_args()
    here=Path(__file__).resolve().parent
    meta=json.loads((here/"release.json").read_text())
    for key,expected in meta["files"].items():
        f=here/key
        if f.is_symlink() or not f.resolve(strict=True).is_relative_to(here):raise ValueError(key)
        with f.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=expected:raise ValueError(key)
    print("VERIFIED",meta["name"],len(meta["files"]),meta["weights"],flush=True)
    if c.inspect:return
    if not sys.platform.startswith("linux"):p.error("Linux CUDA runtime required")
    if not c.seed or not 0<c.seed<2**31-1 or c.seed in meta["reserved"] or not c.out:p.error("fresh seed and output required")
    if c.count<=0 or c.count%784 or c.count>4704 or not 1<=c.workers<=32 or not 16<=c.lanes<=768:
        p.error("complete cells and valid execution limits required")
    if c.plan!="challenger" and c.opening!="challenger":p.error("select an actual treatment")
    import torch
    if not torch.cuda.is_available():p.error("CUDA required")
    dst=c.out.resolve()
    if dst==here or here in dst.parents:p.error("put fresh trials outside this immutable release")
    os.umask(0o077)
    dst.mkdir(parents=True);(dst/"progress").mkdir()
    env=dict(os.environ,PYTHONPATH=str(here),PATH=str(here/"bin")+os.pathsep+os.environ["PATH"],
             OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",DOTNET_gcServer="0")
    cmd=[sys.executable,"-B","ops/closed_loop.py","--job",str(dst/"progress"),"--out",str(dst/"trial"),
         "--bank","rules.json","--policy","planner.pt","--seed",str(c.seed),"--count",str(c.count),
         "--workers",str(c.workers),"--lanes",str(c.lanes),"--plan",c.plan,"--opening",c.opening]
    subprocess.run(cmd,check=True,cwd=here,env=env)

if __name__=="__main__":main()
