"""Frozen paired policy launcher. Only its separate report phase reads outcomes."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--inspect",action="store_true")
    p.add_argument("--seed",type=int)
    p.add_argument("--out",type=Path)
    p.add_argument("--count",type=int,default=784)
    p.add_argument("--workers",type=int,default=14)
    c=p.parse_args()
    here=Path(__file__).resolve().parent
    meta=json.loads((here/"release.json").read_text())
    for key,expected in meta["sha256"].items():
        path=(here/key).resolve(strict=True)
        if not path.is_relative_to(here):raise ValueError(key)
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=expected:raise ValueError(key)
    print(meta["name"],len(meta["sha256"]),"verified",flush=True)
    if c.inspect:return
    if not sys.platform.startswith("linux"):p.error("Linux CUDA runtime required")
    if not c.seed or not 0<c.seed<2**31-1 or c.seed in meta["sealed"] or not c.out:p.error("choose a new seed and output")
    if c.count<=0 or c.count%784 or c.count>100000 or not 1<=c.workers<=16:p.error("complete cells and valid worker count required")
    import torch
    if not torch.cuda.is_available():p.error("CUDA required")
    dst=c.out.resolve();dst.mkdir(parents=True)
    progress=dst/"progress";progress.mkdir()
    env=dict(os.environ,PYTHONPATH=str(here),PATH=str(here/"bin")+os.pathsep+os.environ["PATH"],
             OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",DOTNET_gcServer="0")
    cmd=[sys.executable,"-B","ops/development.py","--test","--job",str(progress),"--out",str(dst/"trial"),
         "--bank","rules.json","--seed",str(c.seed),"--count",str(c.count),"--workers",str(c.workers),
         "--samples",str(meta["samples"]),"--lanes",str(meta["lanes"]),"--lines",str(meta["solver"]),*meta["flags"]]
    for flag,file in meta["models"].items():cmd.extend(["--"+flag,"weights/"+file])
    subprocess.run(cmd,check=True,cwd=here,env=env)
    for report in ("paired_route_report.py","route_bottlenecks.py"):
        subprocess.run([sys.executable,"-B","ops/"+report,"--out",str(dst/"analysis"),str(dst/"trial")],
                       check=True,cwd=here,env=env)

if __name__=="__main__":main()
