"""Read-only transition gate: the bounded genesis smoke's output -> one next CPU collection.

The five parent pins MUST come from an independently trusted experiment record,
not from arbitrary hashes printed alongside a model. Parent-ready emits a plan,
not authorization to optimize. Checking a new capture requires three more pins.
No model loading, subprocesses, creation of artifacts, training or promotion.
"""
import argparse
import hashlib
import json
from pathlib import Path

VERIFIER = "b7322d512ba6f2378c5ecd66b75ab88971a05a9590d7dc0bf477ccf75725a7df"
LEARNER = "314008537477f1d1391cc3567af6d738c7c5af0f272f1c912f177ae10280a9de"
NEXT_SEED = 9216404


def need(condition, why):
    if not condition: raise ValueError(why)


def checked_verifier():
    path=Path(__file__).resolve().with_name("verify_pure_ppo_smoke.py")
    need(hashlib.sha256(path.read_bytes()).hexdigest()==VERIFIER,"unrecognized parent verifier")
    import verify_pure_ppo_smoke as v
    need(Path(v.__file__).resolve()==path,"unexpected validator import")
    return v


def proof_gates(w,completed,report,checked,ptpin,rnetpin,tpin):
    v=checked_verifier()
    pt=w/"learner/policy_v2_raw.pt"; rn=w/"learner/policy_v2_raw.rnet"
    need(completed["status"]=="one-cpu-batch-complete" and completed["run"]==str(w),
         "not the completed registered parent run")
    need(v.exact([completed[k] for k in ("games","rows","optimizerBatches")],[4,606,1]),
         "unexpected parent budget")
    need(completed["gates"]==["gate-before.json","gate-archived.json"],"missing before/after contract")
    for mode,name in [("before","gate-before.json"),("archived","gate-archived.json")]:
        need(v.exact(v.read(w/name),dict(checked,mode=mode)),"recorded parent input check differs")
    for field,p,pin in [("rawPtSha256",pt,ptpin),("rawRnetSha256",rn,rnetpin),
                        ("trajectory",w/"fresh.otraj",tpin)]:
        need(v.digest(completed[field])==v.digest(pin),"external pin differs from completion: "+field)
        v.pin(p,pin)
    fp=checked["genesisRnetSha256"]
    need(v.digest(rnetpin)!=fp and v.digest(ptpin)!=v.read(w/"genesis/manifest.json")["files"]["genesis.pt"],
         "candidate unchanged or substituted with genesis")
    need(report["schema"]=="omega-ppo-v2-report" and report["rawPt"]==str(pt) and report["rawRnet"]==str(rn)
         and report["atomicRollback"]["triggered"] is False and v.exact(report["numSteps"],606)
         and v.exact(report["onlineSteps"],606) and [v.digest(x) for x in report["fingerprints"]]==[fp],
         "parent PPO report does not bind this behavior and candidate")
    need(len(report["history"])==1 and v.exact(report["history"][0]["optimizer_batches"],1)
         and v.exact(report["history"][0]["skipped_updates"],0)
         and 0<=report["preRatioCheck"]["maxAbsRatioErr"]<=0.01,"parent learner did not meet single-batch gate")


def parent(repo,run,completion_pin,report_pin,pt_pin,rnet_pin,traj_pin):
    v=checked_verifier()
    repo, w=Path(repo).resolve(strict=True),Path(run).resolve(strict=True)
    # Require out-of-band pins rather than deriving missing trust roots from disk.
    for p in [completion_pin,report_pin,pt_pin,rnet_pin,traj_pin]: v.digest(p)
    cp=w/"completed.json"; rp=w/"learner/ppo-report.json"
    v.pin(cp,completion_pin);v.pin(rp,report_pin)
    c=v.read(cp)
    need(v.digest(c["learnerPin"])==LEARNER,"learner code is not registered")
    result=v.verify(repo,w,c["genesisPin"],c["matchesPin"],c["commandsPin"],LEARNER,mode="archived")
    proof_gates(w,c,v.read(rp),result,pt_pin,rnet_pin,traj_pin)
    g=v.read(w/"genesis/manifest.json")
    return dict(status="parent-candidate-verified",generation=1,
                parentCompletionSha256=completion_pin.lower(),parentReportSha256=report_pin.lower(),
                currentPtSha256=pt_pin.lower(),currentRnetSha256=rnet_pin.lower(),
                parentTrajectorySha256=traj_pin.lower(),previousBehaviorSha256=result["genesisRnetSha256"],
                approvedNextActors=[rnet_pin.lower(),rnet_pin.lower()],requiredNextSeed=NEXT_SEED,
                ruleBankSha256=g["files"]["genesis_ast_bank.json"],vocabSha256=g["files"]["genesis_base_vocab.json"],
                nextDataVerified=False,optimizerAuthorized=False,
                scope="Input handoff only. Not semantic parity, attestation, performance or training success.")


def registration(repo,w,d,root):
    return dict(schema="omega-one-hop-collection/v1",generation=1,
                parentCompletionSha256=root["parentCompletionSha256"],
                parentReportSha256=root["parentReportSha256"],parentTrajectorySha256=root["parentTrajectorySha256"],
                currentPt=str(w/"learner/policy_v2_raw.pt"),currentPtSha256=root["currentPtSha256"],
                currentRnetSha256=root["currentRnetSha256"],opponentRnetSha256=root["currentRnetSha256"],
                inheritedRuleBankSha256=root["ruleBankSha256"],inheritedVocabSha256=root["vocabSha256"],
                argv=["dotnet",str(repo/"tools/decksearch/bin/Release/net10.0/DeckSearch.dll"),
                      "--omega-collect-onpolicy",str(w/"learner/policy_v2_raw.rnet"),str(d/"fresh.otraj"),
                      "4",str(NEXT_SEED),"1.0","0","1","self","0",str(w/"rosters.json")])


def next_capture(repo,w,d,root,plan_pin,matches_pin,traj_pin):
    v=checked_verifier()
    repo,w,d=(Path(p).resolve(strict=True) for p in (repo,w,d))
    need(d!=w and d.parent==w.parent and d.name.startswith("pure-transition-"),
         "next generation must use a fresh separate registered sibling")
    for pin in (plan_pin,matches_pin,traj_pin): v.digest(pin)
    need(traj_pin.lower()!=root["parentTrajectorySha256"],"replayed parent trajectory")
    expected={"collection.json","fresh.otraj","fresh.otraj.matches.json"}
    allowed=expected|{"collect.log"}
    entries=list(d.iterdir())
    need(expected <= {p.name for p in entries} <= allowed and all(p.is_file() and not p.is_symlink()
         and not (hasattr(p,"is_junction") and p.is_junction()) for p in entries),
         "unexpected or missing next-stage artifact")
    mp=d/"fresh.otraj.matches.json"; t=d/"fresh.otraj"
    v.pin(d/"collection.json",plan_pin);v.pin(mp,matches_pin);v.pin(t,traj_pin)
    need(v.exact(v.read(d/"collection.json"),registration(repo,w,d,root)),
         "unregistered actor, opponent, seed, prefix, argv or lineage")
    m=v.read(mp)
    need(v.digest(m["trajectorySha256"])==traj_pin.lower(),"next match record does not pin the trajectory")
    winners=v.matches_check(m,root["currentRnetSha256"],NEXT_SEED)
    original=v.read(w/"fresh.otraj.matches.json")
    need(not set(winners).intersection(a["episode"] for a in original["matches"]),"reused parent episode")
    allowed_pairs={a["deckPair"] for a in original["matches"]}
    need(len(allowed_pairs)==1 and {a["deckPair"] for a in m["matches"]}==allowed_pairs,
         "unknown deck matchup")
    cards=len(v.read(w/"genesis/genesis_base_vocab.json")["baseCardIds"])
    n=v.rows_check(t,root["currentRnetSha256"],cards,winners)
    return dict(root,status="next-collection-input-contract-verified",nextDataVerified=True,
                nextTrajectorySha256=traj_pin.lower(),nextMatchesSha256=matches_pin.lower(),
                nextPlanSha256=plan_pin.lower(),completeGames=len(winners),onlineRows=n)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("repo","parent"):
        p.add_argument("--"+arg,required=True)
    for arg in ("completion-pin","report-pin","pt-pin","rnet-pin","parent-traj-pin",
                "next-dir","next-plan-pin","next-matches-pin","next-traj-pin","show-next-registration-for"):
        p.add_argument("--"+arg)
    a=p.parse_args(argv)
    try:
        r=parent(a.repo,a.parent,a.completion_pin,a.report_pin,a.pt_pin,a.rnet_pin,a.parent_traj_pin)
        extra=(a.next_dir,a.next_plan_pin,a.next_matches_pin,a.next_traj_pin)
        if any(extra):
            need(all(extra) and not a.show_next_registration_for,"need every new collection pin and new directory")
            r=next_capture(a.repo,a.parent,a.next_dir,r,*extra[1:])
        if a.show_next_registration_for:
            w=Path(a.parent).resolve(strict=True); d=Path(a.show_next_registration_for).resolve()
            need(d!=w and d.parent==w.parent and d.name.startswith("pure-transition-") and not d.exists(),
                 "proposed directory must be new and isolated")
            r["proposedRegistration"]=registration(Path(a.repo).resolve(strict=True),w,d,r)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as ex:
        print(json.dumps({"status":"rejected","optimizerAuthorized":False,"reason":str(ex)}))
        return 2
    print(json.dumps(r))
    return 0


if __name__=="__main__":
    raise SystemExit(main())