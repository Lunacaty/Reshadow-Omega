"""Gen4 single-stage CPU worker for the registered experimental queue only.

Default dry run: no writes, subprocesses, claim or learning. Use the existing
queue with the completed, independently accepted Gen3 receipt. Never reinitialize
that queue. Supply its registration pin and the reviewed --parent-pin. Run collect explicitly; independently validate/pin
and accept its worker receipt using the queue --accept-pin. Only then may a
separate --stage learn invocation, also supplied that accepted capture pin,
perform one optimizer batch. Worker never accepts its own receipt, retries,
promotes, uses cloud/GPU, or executes any later generation. A partial claim is left for inspection.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

CHECKER="2e40f1ab650076bae12ddbbed4b891b72299c4ef51a603853c6a4e95dfc2e160"


def modules():
    p=Path(__file__).resolve().with_name("pure_gen4_worker_preflight.py")
    if hashlib.sha256(p.read_bytes()).hexdigest()!=CHECKER:raise ValueError("checker code pin mismatch")
    import pure_gen4_worker_preflight as pre
    if Path(pre.__file__).resolve()!=p:raise ValueError("unexpected preflight import")
    return pre.local_modules()


def pin_parent(w,root,pin):
    modules()
    import pure_gen4_worker_preflight as pre
    return pre.current_parent(w,root,pin)


PARENT_RECEIPT="3a55e807445cc5173c0e5c5a361de86e6e11f14e340d11a7478c9fd13c5cec5f"


def remaining(start,limit):
    value=limit-(time.monotonic()-start)
    if value<1:raise TimeoutError("stage elapsed wall limit")
    return value


def real_pre(repo,w,st,kind,reg_pin,intent_pin,cap_pin,deadline):
    q,l,_,_=modules()
    argv=[sys.executable,"-B",str(repo/"tools/reshadow_omega/pure_gen4_worker_preflight.py"),
          "--name",w.name,"--stage",kind,"--registration-pin",reg_pin,"--intent-pin",intent_pin,"--parent-pin",PARENT_RECEIPT]
    if cap_pin:argv+=["--capture-pin",cap_pin]
    r=subprocess.run(argv,cwd=repo,env=l.child_env(),capture_output=True,text=True,timeout=deadline)
    if r.returncode:
        raise ValueError("independent preflight rejected: "+(r.stdout+r.stderr)[-450:])
    result=json.loads(r.stdout)
    if kind=="collect":
        q.need(result==dict(status="collection-preflight-passed",intentSha=intent_pin,seed=9216412,games=4),
               "invalid collector preflight response")
    return result


def real_compute(repo,w,st,spec,kind,dot,deadline):
    q,l,_,_=modules()
    if kind=="collect":
        argv=[str(dot),*spec["argv"][1:]]
    else:
        argv=[sys.executable,*spec["argv"][1:]]
    with (st/(kind+"er.log" if kind=="learn" else "collect.log")).open("xb") as f:
        subprocess.run(argv,cwd=repo,env=l.child_env(),check=True,stdout=f,stderr=subprocess.STDOUT,timeout=deadline)


def real_probe(repo,w,st,spec,dot,deadline):
    q,l,_,_=modules()
    p=subprocess.run([str(dot),spec["dll"] if "dll" in spec else str(repo/l.DLL),"--rnet-load-probe",
                      str(st/"learner/policy_v2_raw.rnet")],cwd=repo,env=l.child_env(),capture_output=True,
                     text=True,check=True,timeout=deadline)
    q.need("FORWARD_OK finite=True" in p.stdout,"candidate native forward did not pass")
    with (st/"learner.log").open("ab") as f:f.write(("\n"+p.stdout).encode("utf-8"))


def verify_now(q,w,reg_pin,st,intent_pin,root,kind,cap_pin):
    q.pin(w/"registration.json",reg_pin);q.pin(st/"intent.json",intent_pin)
    s=q.queue(w,root,"status")
    q.need(s["status"]=="reserved-no-reissue" and s["stage"]==st.name,"claim changed")
    pin_parent(w,root,PARENT_RECEIPT)
    if kind=="learn":
        q.pin(w/"g04-collect/worker-receipt.json",cap_pin)
        q.need(q.read(w/"g04-collect/accepted.json")["receiptPin"]==cap_pin,"capture no longer accepted")


def run_one(repo,w,root,kind,dot,reg_pin,cap_pin,parent_pin,*,pre=real_pre,compute=real_compute,probe=real_probe):
    """Core operation; dependency arguments are only for synthetic local tests."""
    q,_,_,_=modules()
    q.need(kind in ("collect","learn"),"unsupported stage")
    q.pin(w/"registration.json",reg_pin)
    q.need(parent_pin==PARENT_RECEIPT,"wrong or missing independently registered Gen3 receipt")
    pin_parent(w,root,parent_pin)
    before=q.queue(w,root,"status")
    q.need(before.get("status")=="ready-unclaimed" and before["stage"]=="g04-"+kind,
           "stage not ready, already claimed, or not Gen4; no execution")
    if kind=="learn":
        q.pin(w/"g04-collect/worker-receipt.json",cap_pin)
        q.need(q.read(w/"g04-collect/accepted.json")["receiptPin"]==cap_pin,"wrong independently accepted receipt")
    else:q.need(cap_pin is None,"collect must not import a prior capture")
    # Cross-process mkdir CAS in the queue: only a successful new claim grants
    # this invocation permission to call the engine or optimizer.
    claim=q.queue(w,root,"claim");st=w/claim["stage"]
    q.need(st.name=="g04-"+kind and claim["status"]=="reserved-once","claim belongs to a different stage")
    start=time.monotonic();wall=q.now(); spec=claim["spec"];intent=claim["intentSha256"]
    try:
        if kind=="learn":q.exclusive(st/"ppo-config.json",spec["config"])
        verify_now(q,w,reg_pin,st,intent,root,kind,cap_pin)
        approval=pre(repo,w,st,kind,reg_pin,intent,cap_pin,remaining(start,140))
        if kind=="learn":
            expected=dict(schema="omega-bounded-worker-preflight/v1",configSha=q.sha(st/"ppo-config.json"),
                intentSha=intent,inputPt=spec["policyPtSha"],inputRnet=spec["behaviorRnetSha"],
                inputTrajectory=spec["trajectory"]["sha256"],hardware="cpu",threads=1,maxOptimizerBatches=1,
                strictStateLoad=True,extraInputs=[])
            q.need(q.exact(approval,expected),"unexpected preflight response")
            q.exclusive(st/"preflight.json",approval)
        verify_now(q,w,reg_pin,st,intent,root,kind,cap_pin)
        if kind=="learn":
            q.pin(Path(spec["trajectory"]["path"]),approval["inputTrajectory"])
            q.pin(st/"ppo-config.json",approval["configSha"])
        compute(repo,w,st,spec,kind,dot,remaining(start,140))
        if kind=="learn":probe(repo,w,st,spec,dot,remaining(start,140))
        elapsed=time.monotonic()-start
        names=(["collect.log","fresh.otraj","fresh.otraj.matches.json"] if kind=="collect" else
            ["ppo-config.json","preflight.json","learner.log","learner/ppo-report.json","learner/policy_v2_raw.pt",
             "learner/policy_v2_raw.rnet","learner/smoke-trainer.pt"])
        receipt=dict(schema="omega-pilot-worker-result/v1",intentSha256=intent,startedUtc=wall,finishedUtc=q.now(),
                     elapsedSeconds=elapsed,files={name:q.sha(st/name) for name in names})
        rp=st/"worker-receipt.json";q.exclusive(rp,receipt)
        # This check does NOT advance the queue. Only the separate reviewer can accept the receipt.
        used=set(root["previousTrajectories"])|{q.sha(w/"g03-collect/fresh.otraj")}
        checked=q.stage_result(st,spec,root,used,receipt)
        return dict(status="worker-finished-awaiting-independent-acceptance",stage=st.name,
                    receiptSha256=q.sha(rp),receipt=str(rp),result=checked,queueAdvanced=False)
    except Exception as e:
        # A marker makes a failed stage unacceptably dirty even if output files exist.
        f=st/"failure.json"
        if not f.exists():q.exclusive(f,dict(status="blocked-do-not-rerun",intent=intent,
            startedUtc=wall,finishedUtc=q.now(),elapsedSeconds=time.monotonic()-start,reason=str(e)))
        raise


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name",default="pure-queue-review")
    p.add_argument("--stage",choices=("collect","learn"),default="collect")
    p.add_argument("--execute",action="store_true")
    p.add_argument("--registration-pin")
    p.add_argument("--capture-pin")
    p.add_argument("--parent-pin",help="independently accepted Gen3 learner receipt; required to execute")
    a=p.parse_args(argv);repo=Path(__file__).resolve().parents[2]
    try:
        q,l,_,_=modules()
        q.need(re.fullmatch(r"pure-queue-[a-z0-9][a-z0-9-]{0,63}",a.name) is not None,"invalid queue name")
        w=repo/"game/.omega-work"/a.name
        q.need(w.resolve()==w,"linked queue directory")
        root=q.checked_root(repo)
        if not a.execute:
            s=q.queue(w,root)
            result=dict(status="worker-dry-run",queueStatus=s["status"],nextStage=s.get("stage"),
                registeredRoot=root["parentReceipt"],requiredGen3Parent=PARENT_RECEIPT,trainingStarted=False,childProcesses=0,writes=0)
        else:
            q.valid_hash(a.registration_pin);dot=l.check_inputs(repo)
            result=run_one(repo,w,root,a.stage,dot,a.registration_pin,a.capture_pin,a.parent_pin)
    except (OSError,ValueError,RuntimeError,ImportError,TypeError,KeyError,IndexError,subprocess.SubprocessError) as err:
        print(json.dumps(dict(status="blocked-do-not-rerun",reason=str(err))));return 2
    print(json.dumps(result));return 0


if __name__=="__main__":raise SystemExit(main())