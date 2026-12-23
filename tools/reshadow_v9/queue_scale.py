"""Predeclared balanced, one-GPU self-play succession; no rerent or retry loops."""
import argparse,json,os,shutil,subprocess,sys,time
from pathlib import Path
from .bridge_fit import sha
from .train_v9 import _save_json

PARENT="e05f30b7416ea10644fda94a37b17879a38e607d313e72d9bb4caa86ea682775"

def active(folder):
    try:
        p=int((folder/"pid").read_text())
        x=(Path("/proc")/str(p)/"cmdline").read_bytes().split(b"\0")
        return str(folder).encode()in x
    except FileNotFoundError:
        return False

def sealed(folder):
    f=folder/"receipt.json"
    if not f.is_file():return False
    z=json.loads(f.read_bytes())
    if z["physical_games"]!=272 or z["resolved"]<260 or z["parent"]!=PARENT or not z["both_seats_same_model"]:
        raise ValueError("a prior natural wave was not a complete usable capsule")
    return True

def run(q,first,dll):
    if (q.resolve()!=q or first.resolve()!=first or q.parent!=first.parent or
        not dll.is_relative_to(q.parent.parent/"branches") or not dll.is_file()):
        raise ValueError("scale requires a fixed current workspace")
    t=json.loads((q/"tickets.json").read_bytes())
    if t.get("engine")!=sha(dll) or t.get("schema")!="three-scale-waves/1"or len(t["waves"])!=2:
        raise ValueError("unexpected number of scheduled waves")
    first_plan=json.loads((first/"plan.json").read_bytes())
    seed_set={first_plan["seed"]}
    prev=first
    for w in t["waves"]:
        no,seed=w["suffix"],w["seed"]
        if no not in ("b","c") or seed in seed_set:raise ValueError("duplicated scale wave")
        seed_set.add(seed)
        out=q.parent/("v9_campaign_107_scale_"+no)
        if out.exists():raise FileExistsError(out)
        _save_json(q/"public.json",dict(phase="queued with same-instance fixed cap",waiting_for=prev.name))
        limit=time.monotonic()+48*60
        while time.monotonic()<limit:
            if (q/"STOP").exists():return
            go=sealed(prev)
            if not active(prev):
                if go:break
                raise RuntimeError("prior owner ended before a valid capsule; no automatic retry")
            time.sleep(25)
        else:raise TimeoutError("bounded wait ended; did not start a new wave")
        if (q/"STOP").exists():return
        if shutil.disk_usage(q).free<7_000_000_000:
            raise RuntimeError("cloud disk below protected reserve")
        gpu=subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader,nounits"],
                                    text=True).strip()
        if gpu:raise RuntimeError("another operation owns the existing GPU")
        out.mkdir()
        z=dict(first_plan,seed=seed)
        _save_json(out/"plan.json",z)
        _save_json(q/"public.json",dict(phase="balanced scale wave",batch=no,starts=272))
        cmd=[sys.executable,"-B","-m","tools.reshadow_v9.symmetric_corpus","--frozen-cycle",
             "--dll",str(dll),"--out",str(out)]
        print("launch",no,seed,flush=True)
        with (out/"runner.log").open("xb")as log:
            p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        (out/"pid").write_text(str(p.pid))
        if p.wait()!=0 or not sealed(out):raise RuntimeError("new scale wave did not seal; no automatic retry")
        prev=out
    _save_json(q/"public.json",dict(phase="three waves sealed",new_games=816))
    print("all predeclared waves sealed; no extra launch",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("queue","first","dll"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();run(a.queue,a.first,a.dll)
