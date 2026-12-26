"""Launch the sealed R55 inference capsule on fresh natural openings."""
from pathlib import Path
from types import SimpleNamespace
import argparse,hashlib,json,os,sys,tempfile

def digest(p):
    with open(p,"rb") as h:return hashlib.file_digest(h,"sha256").hexdigest()

def verified(home):
    descriptor=json.loads((home/"release.json").read_text())
    if descriptor["kind"] not in ("res-v8-verified-command-1","res-v8-continuation-61","res-v8-outcome-62","res-v8-revision-65"):
        raise ValueError("bad manifest")
    if descriptor["kind"]=="res-v8-continuation-61":
        if descriptor["files"].get("temporal/time.bin")!=descriptor["time_policy"] or not descriptor["adaptive"]:
            raise ValueError("missing continuation")
    if descriptor["kind"] in ("res-v8-outcome-62","res-v8-revision-65"):
        revision=descriptor["kind"]=="res-v8-revision-65"
        if (descriptor["files"].get("temporal/time.bin")!=descriptor["time_policy"]
                or descriptor["revision"]!=revision or descriptor["adaptive"]!=revision
                or not descriptor["treatment"] or descriptor["files"].get("effect/marginal.pt")!=descriptor.get("proposal")):
            raise ValueError("unexpected paired response")
    for item,expected in descriptor["files"].items():
        p=home/item
        if p.is_symlink() or not p.resolve(strict=True).is_relative_to(home) or digest(p)!=expected:
            raise ValueError("invalid file "+item)
    print("VERIFIED",descriptor["kind"],len(descriptor["files"]),descriptor["head"],flush=True)
    return descriptor

def materialize(capsule,record,tmp):
    from public_bundle import load
    import torch
    if digest(capsule)!="a3f89dedc764796e2591a31d8739f524d7a16e03f285757d34e195a4ea4d472e":
        raise ValueError("unrecognized source")
    data=load(capsule,"cpu")
    refs=data["components"]
    if (refs["program"]!=record["actor"] or refs["sequence"]!=record["finish"] or
            data["external"]!=record["rivals"] or data["rules"]!=record["bank"]):
        raise ValueError("different action policy")
    v=data["states"];q=v["program"];seq=v["sequence"]
    def emit(name,state):
        p=tmp/(name+".pt")
        with p.open("xb") as f:torch.save(state,f)
        return p
    actor=emit("public",q)
    terminal=emit("finish",dict(**seq,base=refs["init"]))
    rivals=[emit("rival%d"%g,dict(config=q["config"],model_state={**q["anchor"],**d},
            meta=dict(**v["actor_meta"],mentor_base=refs["init"],mentor_generation=g)))
        for d,g in zip(v["rivals"],(12,23,34),strict=True)]
    return actor,terminal,rivals

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--inspect",action="store_true")
    p.add_argument("--out",type=Path)
    p.add_argument("--seed",type=int)
    p.add_argument("--count",type=int,default=784)
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--lanes",type=int,default=312)
    c=p.parse_args()
    home=Path(__file__).resolve().parent
    meta=verified(home)
    if c.inspect:return
    if not sys.platform.startswith("linux"):p.error("Linux with CUDA required")
    if (not c.seed or not 0<c.seed<2**31-1 or c.seed in meta["reserved"] or not c.out or
        c.count<784 or c.count>4704 or c.count%784 or not 1<=c.workers<=16 or not 16<=c.lanes<=512):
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
    from intent_match import run
    dst.mkdir(parents=True);(dst/"progress").mkdir()
    with tempfile.TemporaryDirectory(dir=dst) as name:
        tmp=Path(name)
        a,b,r=materialize(home/"carrier.pt",meta,tmp)
        c=SimpleNamespace(**vars(c))
        c.direct=a;c.finish=b;c.rivals=r;c.out=dst/"games";c.job=dst/"progress"
        c.generation=17;c.mode="direct";c.budget=12;c.bank=home/"rules.json"
        c.cohort=home/"calibration";c.candidate=home/"prior.bin"
        c.response="relay";c.learner=home/"paired";c.transit=home/"intent.bin"
        if meta.get("adaptive") or meta.get("treatment"):
            c.time_policy=home/"temporal/time.bin"
            c.adaptive_terminal=meta.get("adaptive",False)
            c.outcome_options=meta.get("treatment",False)
            c.paired_menu=c.revisable_exchange=meta.get("revision",False)
            if meta.get("proposal"):c.marginal=home/"effect/marginal.pt"
            c.generation=20
        run(c)

if __name__=="__main__":main()
