"""One bounded, non-renting follow-on for the approved Reshadow workspace."""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, sys, time

from .bridge_fit import ROSTER,sha
from .train_v9 import _save_json

def validate(base,prev,current,dll):
    if (not base.is_absolute() or base.resolve()!=base or prev.resolve()!=prev or current.resolve()!=current or
        prev.parent!=base/"jobs" or current.parent!=prev.parent or not dll.is_relative_to(base/"branches") or
        not dll.is_file() or current==prev):
        raise ValueError("need two isolated campaign folders on the existing instance")

def go(base,prev,current,dll):
    validate(base,prev,current,dll)
    plan=json.loads((current/"plan.json").read_bytes())
    if plan["engine"]!=sha(dll) or plan["type"]!="symmetric-corpus/1" or plan["starts"]!=112 or plan["full_routes"]!=72:
        raise ValueError("wrong fixed route acquisition")
    deadline=time.monotonic()+45*60
    _save_json(current/"public.json",dict(phase="waiting for complete prior symmetric collection",planned_games=112))
    before=int((prev/"pid").read_text())
    def active():
        p=Path("/proc")/str(before)/"cmdline"
        try:return str(prev).encode()in p.read_bytes().split(b"\0")
        except FileNotFoundError:return False
    while time.monotonic()<deadline:
        if (current/"STOP").exists():return
        r=prev/"receipt.json"
        if r.is_file():
            q=json.loads(r.read_bytes())
            if (q["physical_games"]!=272 or not q["both_seats_same_model"]or not q["only_offline_collection"]
                or not q["real_terminal_wdl"] or q["parent"]!=plan["source"]):
                raise ValueError("prior natural corpus was not sealed")
            if not active():break
        elif not active():
            raise RuntimeError("prior acquisition left no sealed receipt")
        time.sleep(20)
    else:raise TimeoutError("waiting budget was reached; did not launch anything")
    if (current/"STOP").exists():return
    if shutil.disk_usage(base).free<7_000_000_000:
        raise RuntimeError("disk reserve below the new experiment floor")
    gpu=subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader,nounits"],text=True).strip()
    if gpu:raise RuntimeError("another GPU process owns the next slot")
    cmd=[sys.executable,"-B","-m","tools.reshadow_v9.symmetric_corpus","--frozen-cycle","--route-tails","72",
         "--dll",str(dll),"--out",str(current)]
    print("prior corpus sealed, same-instance route data collection starting",flush=True)
    with (current/"runner.log").open("xb")as log:
        p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
    (current/"pid").write_text(str(p.pid))
    if p.wait()!=0:raise RuntimeError("route collection exited; no fallback, restart or new rental occurred")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("base","prev","current","dll"):p.add_argument("--"+n,type=Path,required=True)
    z=p.parse_args();go(z.base,z.prev,z.current,z.dll)
