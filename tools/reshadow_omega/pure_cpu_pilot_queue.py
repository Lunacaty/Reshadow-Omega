"""Local two-generation pilot queue: state/receipt verifier, not a process launcher.

Default status/dry run does not write or spawn. init registers the fixed plan;
claim atomically reserves exactly one stage and emits its frozen worker spec.
An interrupted claim is never re-issued. A trusted operator may accept a full
worker receipt (--accept-pin). If partial or unverifiable, stop for review,
never retry a possibly applied update or reuse its data.

Workers are deliberately external. An independently reviewed worker must attest
what ran, pin its outputs independently, and make them available here. No claim
that untrusted binaries obey a spec, no cloud execution, and no model promotion.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import uuid

ROOT_PIN="4f743ecf0c56dcfd456dc20079b54ea3b40e5a389a60801cea89e51bf66863fb"
LAUNCHER_PIN="99ebcb0ebb9ccb00ab16b9b3730fc53509c026038e65306abeeea5e6be695f81"
VERIFIER_PIN="b7322d512ba6f2378c5ecd66b75ab88971a05a9590d7dc0bf477ccf75725a7df"
SCHEDULE=((3,9216410,9216411),(4,9216412,9216413))
BUDGET=dict(games=4,maxOnlineRows=640,epochs=1,batchSize=640,optimizerBatches=1,simulationBudget=0,
            workers=1,torchThreads=1,maxWallSecondsPerStage=140)
PRIOR_SEEDS={20261209,9216402,9216403,9216404,9216405}


def need(ok,why):
    if not ok:raise ValueError(why)


def now():return datetime.now(timezone.utc).isoformat()


def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def valid_hash(s):
    need(isinstance(s,str) and re.fullmatch(r"[0-9a-f]{64}",s),"need an independent lowercase SHA-256")
    return s


def pin(p,h):need(sha(p)==valid_hash(h),"hash mismatch: "+str(p))


def read(p):
    def unique(items):
        d=dict(items);need(len(d)==len(items),"duplicate JSON key");return d
    return json.loads(p.read_bytes(),object_pairs_hook=unique)


def exact(a,b):
    return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)


def exclusive(p,obj):
    # Never replace/truncate a claim, commit, or registration. A torn record
    # remains a blocker rather than being silently overwritten after a crash.
    with p.open("x",encoding="utf-8") as f:
        json.dump(obj,f,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)
        f.flush();os.fsync(f.fileno())


def checked_root(repo):
    src=repo/"tools/reshadow_omega";pin(src/"launch_pure_ppo_smoke.py",LAUNCHER_PIN)
    pin(src/"verify_pure_ppo_smoke.py",VERIFIER_PIN)
    import launch_pure_ppo_smoke as l
    l.check_inputs(repo)
    base=repo/"game/.omega-work"; w=base/"pure-learn-dot-20261209-02"
    p=w/"completed.json";pin(p,ROOT_PIN);r=read(p)
    need(r["schema"]=="omega-second-single-batch-result/v1" and exact(r["optimizerBatches"],1)
         and r["rolledBack"] is False and r["onlineRows"]==443,"unknown trusted root")
    pt=w/"learner/policy_v2_raw.pt";rn=w/"learner/policy_v2_raw.rnet"
    pin(pt,r["modelPtSha256"]);pin(rn,r["modelRnetSha256"]);pin(w/"learner/ppo-report.json",r["learnerReportSha256"])
    pin(w/"ppo-config.json",r["configSha256"])
    pin(base/"pure-preflight-dot-20261209-02/preflight-receipt.json",r["preflightReceiptSha256"])
    pin(base/"pure-transition-dot-20261209-02/fresh.otraj", r["inputTrajectorySha256"])
    prior_match=base/"pure-transition-dot-20261209-02/fresh.otraj.matches.json"
    pin(prior_match,r["inputMatchesSha256"])
    pairs={a["deckPair"] for a in read(prior_match)["matches"]}
    need(len(pairs)==1,"ambiguous prior registered roster pairing")
    prior=base/"pure-launch-dot-20261209-01"
    pin(prior/"completed.json",r["previousCompletionSha256"])
    bank=prior/"genesis/genesis_ast_bank.json";vocab=prior/"genesis/genesis_base_vocab.json"
    pin(bank,r["ruleBankSha256"]);pin(vocab,r["vocabularySha256"])
    roster=prior/"rosters.json"
    ds=[]
    for k in l.DECKS:
        d=read(repo/("game/decks/ladder-sv2-01/"+k+".deck.json"))
        ds.append({"deck":dict(deckId=d["deck_id"],name=d["name"],leaderClan=d["leader_clan"],cards=d["cards"])})
    need(exact(read(roster),dict(train=ds,heldOutCardIds=[],heldOutCoreCombinations=[])),"roster mismatch")
    return dict(pt=str(pt),rnet=str(rn),ptSha=r["modelPtSha256"],rnetSha=r["modelRnetSha256"],
         parentReceipt=ROOT_PIN,bank=str(bank),vocab=str(vocab),roster=str(roster),
         bankSha=r["ruleBankSha256"],vocabSha=r["vocabularySha256"],rosterSha=sha(roster),deckPair=next(iter(pairs)),
         previousTrajectories=[r["inputTrajectorySha256"],"84eb5f71223bf95473f29fb8fbfebdf375ed1ddcdaaf8f589f6c8e9fab22d3b7"],
         priorCfg=read(w/"ppo-config.json"),dll=str(repo/l.DLL),learner=str(src/"train_policy_ppo.py"))


def registration(root,schedule=SCHEDULE):
    seeds=[n for _,c,l in schedule for n in (c,l)]
    need(len(schedule)==2 and [g for g,_,_ in schedule]==[3,4] and len(set(seeds))==4
         and not (set(seeds)&PRIOR_SEEDS),"duplicate/unsupported generation or seed")
    return dict(schema="omega-bounded-pilot-queue/v1",rootReceipt=root["parentReceipt"],
       rootPt=root["ptSha"],rootRnet=root["rnetSha"],rules=root["bankSha"],vocab=root["vocabSha"],
       roster=root["rosterSha"],decks=["9d9b8e6c","ffc56767"],budgets=BUDGET,stages=[
           dict(generation=g,collectSeed=c,learnSeed=l) for g,c,l in schedule],
       failurePolicy="never rerun a claim; inspect/accept complete externally pinned receipt or stop")


def envelope(q,root,gen,kind,parent,collection):
    st=q/f"g{gen:02d}-{kind}"; seed=next((c if kind=="collect" else l) for g,c,l in SCHEDULE if g==gen)
    spec=dict(schema="omega-bounded-worker/v1",kind=kind,generation=gen,seed=seed,budgets=BUDGET,
        parentReceipt=parent["parentReceipt"],policyPt=parent["pt"],behaviorRnet=parent["rnet"],
        policyPtSha=parent["ptSha"],behaviorRnetSha=parent["rnetSha"],bankSha=root["bankSha"],
        vocabSha=root["vocabSha"],rosterSha=root["rosterSha"])
    if kind=="collect":
        spec["argv"]=["dotnet",root["dll"],"--omega-collect-onpolicy",parent["rnet"],
            str(st/"fresh.otraj"),"4",str(seed),"1.0","0","1","self","0",root["roster"]]
    else:
        need(collection is not None,"learner requires a committed capture")
        cfg=dict(root["priorCfg"])
        cfg.update(seed=seed,batchSize=640,astBank=root["bank"],initCheckpoint=parent["pt"],
            behaviorRnet=parent["rnet"],trajectories=[collection["path"]],outDir=str(st/"learner"),
            trainerStateOut=str(st/"learner/smoke-trainer.pt"))
        spec.update(trajectory=collection,config=cfg,argv=["python","-B",root["learner"],"--manifest",str(st/"ppo-config.json")])
    return st,spec


def stage_result(st,spec,root,used,receipt):
    import verify_pure_ppo_smoke as v
    need(receipt.get("schema")=="omega-pilot-worker-result/v1" and
         receipt.get("intentSha256")==sha(st/"intent.json"),"receipt is not bound to claim")
    need(set(receipt)=={"schema","intentSha256","startedUtc","finishedUtc","elapsedSeconds","files"},
         "unknown worker receipt fields")
    seconds=receipt["elapsedSeconds"]
    begin=datetime.fromisoformat(receipt["startedUtc"]);end=datetime.fromisoformat(receipt["finishedUtc"])
    need(begin.tzinfo is not None and end.tzinfo is not None and type(seconds) in (float,int) and
         math.isfinite(seconds) and 0<seconds<=BUDGET["maxWallSecondsPerStage"] and
         0<=(end-begin).total_seconds()<=BUDGET["maxWallSecondsPerStage"]+2 and
         abs(seconds-(end-begin).total_seconds())<=2,"invalid or out-of-budget elapsed time")
    fs=receipt["files"]
    collect=spec["kind"]=="collect"
    names=({"collect.log","fresh.otraj","fresh.otraj.matches.json"} if collect else
        {"ppo-config.json","learner.log","learner/ppo-report.json","learner/policy_v2_raw.pt",
         "learner/policy_v2_raw.rnet","learner/smoke-trainer.pt","preflight.json"})
    need(set(fs)==names,"unknown/missing worker artifact")
    for k,h in fs.items():pin(st/k,h)
    actual={p.relative_to(st).as_posix() for p in st.rglob("*") if p.is_file()}
    need(actual<=names|{"intent.json","worker-receipt.json","accepted.json"},"unexpected stage input/output")
    if collect:
        traj=st/"fresh.otraj";matches=read(st/"fresh.otraj.matches.json"); fp=spec["behaviorRnetSha"]
        digest=fs["fresh.otraj"]; need(digest not in used,"duplicate collected data")
        need(matches["trajectorySha256"].lower()==digest,"unbound new trajectory")
        winners=v.matches_check(matches,fp,spec["seed"])
        need(all(a["deckPair"]==root["deckPair"] for a in matches["matches"]),"unregistered deck pair")
        rows=v.rows_check(traj,fp,len(read(Path(root["vocab"]))["baseCardIds"]),winners)
        return dict(path=str(traj),sha256=digest,matchesPin=fs["fresh.otraj.matches.json"],rows=rows)
    cfg=read(st/"ppo-config.json"); pf=read(st/"preflight.json"); report=read(st/"learner/ppo-report.json")
    need(exact(cfg,spec["config"]),"learner config not the exact allowlist")
    expected=dict(schema="omega-bounded-worker-preflight/v1",configSha=fs["ppo-config.json"],
        intentSha=sha(st/"intent.json"),inputPt=spec["policyPtSha"],inputRnet=spec["behaviorRnetSha"],
        inputTrajectory=spec["trajectory"]["sha256"],hardware="cpu",threads=1,maxOptimizerBatches=1,
        strictStateLoad=True,extraInputs=[])
    need(exact(pf,expected),"missing/changed worker preflight; cannot infer no partial load")
    rows=spec["trajectory"]["rows"]
    need(report["schema"]=="omega-ppo-v2-report" and report["rawPt"]==str(st/"learner/policy_v2_raw.pt") and
         report["rawRnet"]==str(st/"learner/policy_v2_raw.rnet") and report["numSteps"]==report["onlineSteps"]==rows
         and [x.lower() for x in report["fingerprints"]]==[spec["behaviorRnetSha"]] and
         len(report["history"])==1 and exact(report["history"][0]["optimizer_batches"],1) and
         exact(report["history"][0]["skipped_updates"],0) and report["atomicRollback"]["triggered"] is False and
         0<=report["preRatioCheck"]["maxAbsRatioErr"]<=0.01,"unverified/excess learner update")
    need(fs["learner/policy_v2_raw.pt"]!=spec["policyPtSha"] and
         fs["learner/policy_v2_raw.rnet"]!=spec["behaviorRnetSha"],"unchanged or substituted weights")
    return dict(pt=str(st/"learner/policy_v2_raw.pt"),rnet=str(st/"learner/policy_v2_raw.rnet"),
        ptSha=fs["learner/policy_v2_raw.pt"],rnetSha=fs["learner/policy_v2_raw.rnet"],
        parentReceipt=sha(st/"worker-receipt.json"))


def queue(q,root,act="status",receipt_pin=None):
    reg=registration(root);rp=q/"registration.json"
    if act=="init":
        q.mkdir(exist_ok=False)
        exclusive(rp,reg)
        return dict(status="registered",queue=str(q),trainingStarted=False)
    if not q.exists():
        need(act=="status","register new queue before use")
        return dict(status="dry-run-unregistered",queue=str(q),registration=reg,trainingStarted=False)
    for p in q.rglob("*"):
        need(not p.is_symlink() and not (hasattr(p,"is_junction") and p.is_junction()) and
             p.resolve().is_relative_to(q),"linked queue path")
    need(rp.is_file() and exact(read(rp),reg),"unregistered, damaged, or changed queue")
    allowed={rp.name}|{f"g{g:02d}-{k}" for g,_,_ in SCHEDULE for k in ("collect","learn")}
    need({p.name for p in q.iterdir()}<=allowed,"unregistered queue entries")
    parent={k:root[k] for k in ("pt","rnet","ptSha","rnetSha","parentReceipt")}
    used=set(root["previousTrajectories"]); collection=None;completed=[]
    seq=[(g,k) for g,_,_ in SCHEDULE for k in ("collect","learn")]
    for idx,(gen,kind) in enumerate(seq):
        st,spec=envelope(q,root,gen,kind,parent,collection); intent=st/"intent.json"; ack=st/"accepted.json"
        if not ack.exists():
            need(not any((q/f"g{g:02d}-{k}").exists() for g,k in seq[idx+1:]),"out-of-order partial/stray work")
            if not st.exists():
                if act=="claim":
                    # mkdir is the atomic reservation; only its winner receives permission to act.
                    st.mkdir(exist_ok=False)
                    exclusive(intent,dict(token=uuid.uuid4().hex,claimedUtc=now(),spec=spec))
                    return dict(status="reserved-once",stage=st.name,spec=spec,intentSha256=sha(intent),trainingStarted=False)
                need(act=="status","cannot acknowledge an unclaimed stage")
                return dict(status="ready-unclaimed",stage=st.name,completed=completed,spec=spec,trainingStarted=False)
            need(intent.is_file() and exact(read(intent).get("spec"),spec),"torn/foreign stage intent; stop, do not retry")
            if act!="accept":
                need(act=="status","stage already reserved; do not rerun")
                return dict(status="reserved-no-reissue",stage=st.name,completed=completed,
                    receiptAvailable=(st/"worker-receipt.json").is_file(),trainingStarted=False)
            valid_hash(receipt_pin)
            file=st/"worker-receipt.json";pin(file,receipt_pin)
            stage_result(st,spec,root,used,read(file))
            exclusive(ack,dict(schema="omega-pilot-accept/v1",acceptedUtc=now(),receiptPin=receipt_pin,intentPin=sha(intent)))
            return dict(status="receipt-committed",stage=st.name,trainingStarted=False)
        need(intent.is_file() and exact(read(intent).get("spec"),spec),"committed intent changed")
        a=read(ack);need(a["schema"]=="omega-pilot-accept/v1" and a["intentPin"]==sha(intent),"broken commit/intent link")
        f=st/"worker-receipt.json";pin(f,a["receiptPin"])
        result=stage_result(st,spec,root,used,read(f))
        if kind=="collect":
            used.add(result["sha256"]);collection=result
        else:
            parent=result;collection=None
        completed.append(st.name)
    need(act=="status","all stages committed; no further action allowed")
    return dict(status="queue-complete-no-replay",completed=completed,candidate=parent,trainingStarted=False)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name",default="pure-queue-review",help="new basename within the local experiment scratch directory")
    g=p.add_mutually_exclusive_group()
    g.add_argument("--init",action="store_true")
    g.add_argument("--claim",action="store_true")
    g.add_argument("--accept-pin",metavar="INDEPENDENT_RECEIPT_SHA256")
    a=p.parse_args(argv);repo=Path(__file__).resolve().parents[2]
    try:
        need(re.fullmatch("pure-queue-[a-z0-9][a-z0-9-]{0,63}",a.name) is not None,"invalid queue name")
        q=repo/"game/.omega-work"/a.name
        need(q.resolve()==q,"linked queue root")
        result=queue(q,checked_root(repo),"init" if a.init else "claim" if a.claim else
                     "accept" if a.accept_pin is not None else "status",a.accept_pin)
    except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,struct.error) as e:
        print(json.dumps(dict(status="blocked-do-not-retry",reason=str(e),trainingStarted=False)));return 2
    print(json.dumps(result));return 0


if __name__=="__main__":raise SystemExit(main())