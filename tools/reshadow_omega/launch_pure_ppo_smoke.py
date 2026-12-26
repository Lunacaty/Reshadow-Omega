"""Pinned Windows CPU smoke, not a training service. Default: read-only dry run.

From the repository root: python -B tools/reshadow_omega/launch_pure_ppo_smoke.py
Add --execute only to generate 4 new games and at most 1 PPO batch. There is no
resume, delete, network/SSH, GPU, configuration injection or promotion option.
A failed new directory is kept for diagnosis and is never re-used.

Gates: fixed rule pack inventory, decks, Python/.NET executables, DLL/runtime
config and first-party code byte hashes; fixed random state and native weights;
four fresh games with identical mirrored actors, seed, seat order, no search or
prefixes; bit-identical OTRAJ009 and pre-learner row/config validation; one
606-row CPU PPO batch, 0.01 ratio gate, no hidden/teacher losses. GPU, system
runtime, vendor-library integrity and process isolation are not attested by a
digest. Run while no other process writes the experiment or source tree.

This intentionally cannot run multiple generations. A distinct pilot needs a
separately registered source+budget and protected run records, a recursively
verified per-generation parent/opponent graph, independent training/evaluation
seeds, a registration for remaining engineered priors, and sealed deck-specific
holdouts. Do not relax pins or reuse this one paired four-game block as evidence
of skill. This launcher's live replay is not established by dry-run tests.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

PY = {
 "calibrate_wdl_temperature.py":"e9691505a327bd7eaf5554f659d640464e27ffda6db578e036fb06f5ca055d46",
 "export_random_genesis.py":"b890be7fb779b8b3c467309e1ac91a5816efc60c397f75449ee0ad161a5251d0",
 "gpu_timeslice.py":"cd654f68e7ac2c1f196ab3ea0bc5606c49f1aaa5b8c41472e98f9393dac5ef03",
 "omega_core.py":"700d046c856513d22978e069e63aa215d1422ded69d92ce67098e24065487fe8",
 "omega_optim.py":"4b01390460f95d38b85ed7311037bb09a3b32b44cc26325467bf03ad44d40301",
 "search_reanalysis.py":"f1ee9285e9105a4894d9d06457fcb9e688b45d88fc5927e40f0bc8247615b795",
 "train_omega.py":"34036339cf59a1b95e9fb00a15d0bacdf9ce3e22e7371ed3e444719a06fae8f5",
 "train_policy_ppo.py":"314008537477f1d1391cc3567af6d738c7c5af0f272f1c912f177ae10280a9de",
 "training_columns.py":"a65e4066c824ee316c7d05862762550252bcc39eaa16af112d91dc598359cdaa",
 "training_state.py":"ff88b464e0c0eedd67bb6b8bdbe2971b93b11c5bd5c4f0ff274c37af8e054ac5",
 "verify_pure_ppo_smoke.py":"b7322d512ba6f2378c5ecd66b75ab88971a05a9590d7dc0bf477ccf75725a7df",
}
DLL = "tools/decksearch/bin/Release/net10.0/DeckSearch.dll"
BANK = "tools/decksearch/models/v6_cloud_20k/sv2_01_ast_bank.json"
CS = "tools/decksearch/Omega/"
SCRIPTS = "tools/reshadow_omega/"
DECKS = {"9d9b8e6c":"0e7c8efe2df5ce64765b95b52fddcd4bf1c3ad9986f89302d69ef26ae9b428d5",
         "ffc56767":"0d9637c45643c0418075e3678ef9a1d5a4727f2e66049bdceea355892d75c4e8"}
PINS = {
 DLL:"637872c1e4f2d6cb676b9efe5f73a087cbc3e083ddab239720d615ab51cb14bb",
 BANK:"644d3f27692eba8e7f191e69c6caac7d4cb1b88a50e1b57e8999c15aaa2b2bec",
 DLL[:-4]+".deps.json":"5683e3737c4215ec34e4e26e94d6d702284ed4bfd9c4af40cebec3dc0de8776b",
 DLL[:-4]+".runtimeconfig.json":"41442586a8262bc96a1c80f82f4d9384c03bfd465d221cbf01fb3563170f9e65",
 CS+"OmegaHistoryPilot.cs":"164dee1e122576f6800a7a58222433e6c26b4a449c46dde3c06e86f1d7a45cab",
 CS+"OmegaOnPolicyTrajectory.cs":"eb460176d6ee2d0814340b523644d6fbb9be6faec0091c1e9ae7ed694ad7963f",
 **{SCRIPTS+k:v for k,v in PY.items()},
 **{"game/decks/ladder-sv2-01/"+k+".deck.json":v for k,v in DECKS.items()},
}
STATE = "04fa70472a4ece76d1cef00be36b1a55d2ab8c8c8c21bb1bbb8b6a20c60e1bc0"
RNET = "cc94084bee899e783e64235bc3714cd22d157ceb05fd58c892d33097d60d9b4c"
TRAJ = "84eb5f71223bf95473f29fb8fbfebdf375ed1ddcdaaf8f589f6c8e9fab22d3b7"
RULES = "4d90bf2d79c0ddd41c5bc2e50016f954fc8ebd6344cf4f3b50fda6c6b661785a"
PYEXE = "5341746f92483a93e44c313de830f2fba2956f0759094404a16b2fed06c9a2ed"
DOTNET = "f857598d4fd830f36d251fbb6011873904154a46ca8885df84963cf380a7ca66"


def must(ok, why):
    if not ok:
        raise ValueError(why)


def sha(p):
    with Path(p).open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()


def check_pin(p,pin):
    must(sha(p)==pin,"pin mismatch: "+str(p))


def json_write(path, value):
    with path.open("x",encoding="utf-8") as f: json.dump(value,f,ensure_ascii=False,indent=2)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_inputs(repo):
    must(os.name=="nt","pinned backend applies only to the registered Windows CPU environment")
    dot=shutil.which("dotnet")
    must(dot is not None,"dotnet not found")
    check_pin(sys.executable,PYEXE); check_pin(dot,DOTNET)
    for name,pin in PINS.items(): check_pin(repo/name,pin)
    data=repo/"game/data"
    files=sorted((x for x in data.rglob("*.json") if x.name=="pack.json" or x.name.endswith(".pool.json")),
                 key=lambda x:x.relative_to(data).as_posix())
    records=[[p.relative_to(data).as_posix(),sha(p)] for p in files]
    d=hashlib.sha256(json.dumps(records,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    must(len(files)==46 and d==RULES,"rules/expansion packs changed; register separately")
    return Path(dot)


def target(repo,name):
    must(re.fullmatch(r"pure-launch-[a-z0-9][a-z0-9-]{0,63}",name) is not None,"invalid run name")
    base=repo/"game/.omega-work"
    must(base.resolve(strict=True)==base and base.is_dir(),"scratch parent missing or linked")
    w=base/name
    must(not w.exists() and not w.is_symlink(),"run directory already exists")
    return w


def plan(repo,w):
    g=w/"genesis"; out=w/"learner"; traj=w/"fresh.otraj"; py=repo/SCRIPTS
    cfg=dict(astBank=str(g/"genesis_ast_bank.json"),initCheckpoint=str(g/"genesis.pt"),
        behaviorRnet=str(g/"genesis.rnet"),trajectories=[str(traj)],outDir=str(out),useCuda=False,
        requireCuda=False,seed=9216403,dModel=32,nHeads=4,nLayers=1,archVersion=5,epochs=1,
        batchSize=640,strictValidation=True,enforceRatioGate=True,ratioTol=0.01,
        advantageBaseline="monte-carlo",valueTargetMode="terminal",usePrivilegedGae=False,
        privCriticCoef=0,auxCoef=0,beliefCoef=0,slotBeliefCoef=0,beliefCountCoef=0,astConsistencyCoef=0,
        idResidualL2Coef=0,magnetKlCoef=0,reanalyzePolicyCoef=0,reanalyzeValueCoef=0,
        useLearnabilityWeight=False,validationFraction=0,trainerStateOut=str(out/"smoke-trainer.pt"),
        exportEmaRnet=False)
    sw=[DLL,SCRIPTS+"export_random_genesis.py",CS+"OmegaOnPolicyTrajectory.cs",CS+"OmegaHistoryPilot.cs"]
    ds=["game/decks/ladder-sv2-01/"+k+".deck.json" for k in DECKS]
    cmds=dict(genesis=[sys.executable,"-B",str(py/"export_random_genesis.py"),"--ast-bank",str(repo/BANK),
              "--ast-sha256",PINS[BANK],"--seed","20261209","--out",str(g),"--profile","smoke","--semantics","ordered"],
        collect=["dotnet",str(repo/DLL),"--omega-collect-onpolicy",str(g/"genesis.rnet"),str(traj),
                 "4","9216402","1.0","0","1","self","0",str(w/"rosters.json")],
        software={str(Path(s)):PINS[s] for s in sw},deckSources={str(Path(s)):PINS[s] for s in ds},
        environment="pinned local CPU; one worker and one thread; no external checkpoints/replays")
    decks=[]
    for s in ds:
        d=read(repo/s)
        decks.append({"deck":dict(deckId=d["deck_id"],name=d["name"],leaderClan=d["leader_clan"],cards=d["cards"])})
    return cfg,cmds,dict(train=decks,heldOutCardIds=[],heldOutCoreCombinations=[])


def child_env():
    # The pinned executables are spawned directly, never through shell=True.
    allowed=("SystemRoot","WINDIR","TEMP","TMP","USERPROFILE","LOCALAPPDATA","APPDATA",
             "PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMDATA","PATH","COMSPEC")
    e={k:os.environ[k] for k in allowed if k in os.environ}
    e.update(OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="-1",
             PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",DOTNET_PROCESSOR_COUNT="2",
             DOTNET_CLI_TELEMETRY_OPTOUT="1")
    return e


def launch_stage(command,root,w,log,timeout):
    with (w/log).open("xb") as f:
        subprocess.run(command,cwd=root,env=child_env(),timeout=timeout,check=True,stdout=f,stderr=subprocess.STDOUT)


def pipeline(repo,w,dot,cfg,cmds,roster):
    w.mkdir(exist_ok=False)
    json_write(w/"rosters.json",roster); json_write(w/"commands.json",cmds); json_write(w/"ppo-config.json",cfg)
    cmd_pin=sha(w/"commands.json"); cfg_pin=sha(w/"ppo-config.json")
    steps=["genesis","collect","verify-before","one-ppo-batch","verify-archived"]
    json_write(w/"registration.json",dict(scope="CPU artifact smoke, not a strength experiment",stages=steps,
        rulesPin=RULES,software=PINS,expectedGenesisRnet=RNET,expectedTensorDigest=STATE,
        expectedTrajectory=TRAJ,genesisSeed=20261209,collectorSeed=9216402,learnerSeed=9216403,
        budgets=dict(games=4,workers=1,search=0,epochs=1,optimizerBatches=1),commandsSha256=cmd_pin,ppoConfigSha256=cfg_pin))
    launch_stage(cmds["genesis"],repo,w,"genesis.log",45)
    g=w/"genesis"; manifest=read(g/"manifest.json")
    must(manifest["stateSha256"]==STATE,"random genesis changed")
    check_pin(g/"genesis.rnet",RNET)
    gp=sha(g/"manifest.json")
    launch_stage([str(dot),*cmds["collect"][1:]],repo,w,"collect.log",140)
    # Reruns are restricted to bit-identical trajectories. A legitimate drift
    # still fails closed: investigate and explicitly register a new baseline.
    check_pin(w/"fresh.otraj",TRAJ); mp=sha(w/"fresh.otraj.matches.json")
    check_inputs(repo)
    gate=[sys.executable,"-B",str(repo/SCRIPTS/"verify_pure_ppo_smoke.py"),"--repo",str(repo),"--run",str(w),
          "--genesis-pin",gp,"--matches-pin",mp,"--commands-pin",cmd_pin,"--learner-pin",PY["train_policy_ppo.py"]]
    launch_stage([*gate,"--mode","before"],repo,w,"gate-before.json",30)
    check_pin(w/"fresh.otraj",TRAJ); check_pin(w/"ppo-config.json",cfg_pin)
    learn=[sys.executable,"-B",str(repo/SCRIPTS/"train_policy_ppo.py"),"--manifest",str(w/"ppo-config.json")]
    launch_stage(learn,repo,w,"learner.log",140)
    launch_stage([*gate,"--mode","archived"],repo,w,"gate-archived.json",30)
    report=read(w/"learner/ppo-report.json")
    must(report["onlineSteps"]==606 and report["numSteps"]==606 and len(report["history"])==1,
         "unexpected record or epoch count")
    hist=report["history"][0]
    must(hist["optimizer_batches"]==1 and hist["skipped_updates"]==0 and not report["atomicRollback"]["triggered"]
         and report["preRatioCheck"]["maxAbsRatioErr"]<=0.01,"optimizer/ratio gate failed")
    new=w/"learner/policy_v2_raw.rnet"
    must(sha(new)!=RNET,"native weights unchanged after optimizer")
    result=dict(status="one-cpu-batch-complete",run=str(w),genesisPin=gp,matchesPin=mp,
                commandsPin=cmd_pin,learnerPin=PY["train_policy_ppo.py"],trajectory=TRAJ,
                rawRnetSha256=sha(new),rawPtSha256=sha(w/"learner/policy_v2_raw.pt"),
                gates=["gate-before.json","gate-archived.json"],rows=606,games=4,optimizerBatches=1)
    json_write(w/"completed.json",result)
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute",action="store_true",help="default is a read-only preflight and plan")
    p.add_argument("--run-name",help="fresh basename starting pure-launch- (default: random unique name)")
    a=p.parse_args(argv)
    repo=Path(__file__).resolve().parents[2]
    try:
        w=target(repo,a.run_name or "pure-launch-"+uuid.uuid4().hex[:16])
        dot=check_inputs(repo); cfg,cmds,roster=plan(repo,w)
        if not a.execute:
            result=dict(status="dry-run-passed",writes=0,childProcesses=0,plannedRun=str(w),
                plannedGames=4,plannedBatches=1,permittedOpponents=["new genesis vs itself"],
                requiredStages=["pinned genesis","new collection","strict preflight","PPO","archive recheck"])
        else:
            result=pipeline(repo,w,dot,cfg,cmds,roster)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as ex:
        print(json.dumps({"status":"stopped","reason":str(ex)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__=="__main__":
    raise SystemExit(main())