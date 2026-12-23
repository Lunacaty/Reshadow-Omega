"""Single queue for the sealed scale update, then at most one independent gate."""
import argparse,json,shutil,subprocess,sys,time
from pathlib import Path
from .bridge_fit import sha
from .episode_course import WEIGHTS
from .train_v9 import _save_json

def pid(cmd,folder,name):
    with (folder/name).open("xb")as f:
        p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
    (folder/"pid").write_text(str(p.pid))
    return p

def gpu_idle():
    return not subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader,nounits"],text=True).strip()

def run(root,collect_queue,dll):
    work=root.parent
    if (root.resolve()!=root or collect_queue.resolve()!=collect_queue or work!=collect_queue.parent or
        not dll.is_file()or not dll.is_relative_to(work.parent/"branches")):
        raise ValueError("single-instance scale lifecycle mismatch")
    q=json.loads((root/"plan.json").read_text())
    expected=["v9_campaign_100_symmetric_corpus","v9_campaign_101_terminal_routes"]+["v9_campaign_107_scale_"+k for k in "abc"]
    if q["sources"]!=expected or q["seed_hold"]==q["seed_train"]or q["engine"]!=sha(dll):
        raise ValueError("unlocked evaluation plan")
    path=[work/x for x in expected]
    stop=lambda:(root/"STOP").exists()or(collect_queue/"STOP").exists()
    _save_json(root/"public.json",dict(phase="waiting for complete 1200-game sealed data",single_instance=True))
    timeout=time.monotonic()+125*60
    while time.monotonic()<timeout:
        if stop():return
        f=collect_queue/"public.json"
        phase=json.loads(f.read_text()).get("phase") if f.is_file()else None
        if phase=="three waves sealed":break
        try:
            owner=int((collect_queue/"queue.pid").read_text())
            marker=(Path("/proc")/str(owner)/"cmdline").read_bytes()
            if str(collect_queue).encode()not in marker:raise FileNotFoundError
        except FileNotFoundError:raise RuntimeError("collection owner ended without complete waves")
        time.sleep(40)
    else:raise TimeoutError("waiting budget expired; did not launch")
    if stop():return
    if not gpu_idle()or shutil.disk_usage(root).free<7_000_000_000:
        raise RuntimeError("no safe existing GPU slot or disk")
    dev=work/"v9_campaign_108_scale_fit";dev.mkdir()
    _save_json(dev/"plan.json",dict(type="sealed-symmetric-scale/1",source=WEIGHTS,
               sources=[sha(x/"receipt.json")for x in path],lr=q["lr"],seed=q["seed_train"]))
    _save_json(root/"public.json",dict(phase="single scale update"))
    p=pid([sys.executable,"-B","-m","tools.reshadow_v9.scale_learning",
           "--out",str(dev),"--sources",*(str(x)for x in path)],dev,"runner.log")
    if p.wait()!=0:raise RuntimeError("no usable fit; did not run validation")
    r=json.loads((dev/"receipt.json").read_bytes())
    if not r.get("eligible_for_natural_gate"):
        _save_json(root/"public.json",dict(phase="scale fit did not qualify",fit_sha=sha(dev/"receipt.json")));return
    if stop():return
    if not gpu_idle()or shutil.disk_usage(root).free<7_000_000_000:
        raise RuntimeError("holdout compare waiting; did not compete for device")
    val=work/"v9_campaign_109_scale_same_context_gate";val.mkdir()
    ck=dev/"checkpoint/v9_symmetric_g001.pt";check=sha(ck)
    if check!=r["finished_checkpoint"]:raise ValueError("candidate changed after sealing")
    _save_json(val/"plan.json",dict(type="same-public-plan-budget/1",engine=q["engine"],source=WEIGHTS,
               candidate=check,starts=272,seed=q["seed_hold"],workers=8,lanes=26,budget=96))
    _save_json(root/"public.json",dict(phase="natural same-budget comparison",planned=272))
    p=pid([sys.executable,"-B","-m","tools.reshadow_v9.contextual_weight_eval",
           "--out",str(val),"--dll",str(dll),"--candidate",str(dev)],val,"runner.log")
    if p.wait()!=0:raise RuntimeError("independent comparison did not seal")
    _save_json(root/"public.json",dict(phase="complete; never automatically promote",receipt_sha=sha(val/"receipt.json")))
    print("complete, no deployment",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("root","collect-queue","dll"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();run(a.root,a.collect_queue,a.dll)
