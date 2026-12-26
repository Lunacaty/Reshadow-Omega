"""Read-only Gen2 learner preflight for one registered local CPU smoke batch only."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import struct

T_PINS={
    "verify_pure_pilot_transition.py":"ce28422d1f0ac6d9ce01a12a61625a6ef5205a6757a62cb1faa10a9248331dd8",
    "launch_pure_ppo_smoke.py":"99ebcb0ebb9ccb00ab16b9b3730fc53509c026038e65306abeeea5e6be695f81",
    "verify_pure_ppo_smoke.py":"b7322d512ba6f2378c5ecd66b75ab88971a05a9590d7dc0bf477ccf75725a7df"}
P=("f3f956c6763f439e0e5479e8de53ee8a7e511b633670bd5f556ea2b898826706",
   "3ee592d2096485df0ecd1d35875f4f6b3fce25e78914d166addc00a779d618f5",
   "33ed786399173d9640b1edfd7519b2e3a4964afc713c39c26838a42a654d3bdb",
   "0e484ab69d8a940bdf823037edc11453395bec00c0bd9d2eac5e175da8d63533",
   "84eb5f71223bf95473f29fb8fbfebdf375ed1ddcdaaf8f589f6c8e9fab22d3b7")
N=("60f7f9cc9b5d6640dddf1ab3e535dd705b749515515aa6de5b504b672315577a",
   "30e78c3d5c36416f607b10e1ddb151ef4b70cf321a6f5cb7b10c9ba73400483d",
   "ca77d1704a918189332e2ca794fe7f86ad59671dab9b9ff511d763b46b184724")
RECEIPT="bf407a6e0b15be1f6e308d3436bc77b5c9d92348ba0e67013f3cfb08261afbd0"


def need(ok,why):
    if not ok:raise ValueError(why)


def engine_env(env):
    need(os.name=="nt","only pinned Windows CPU environment allowed")
    expected=dict(OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
                  CUDA_VISIBLE_DEVICES="-1",PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1")
    need(all(env.get(k)==v for k,v in expected.items()),"unsafe device/thread/site environment")
    need(not any(k.upper().startswith("OMEGA_") or k.upper() in ("PYTHONPATH","PYTHONHOME") for k in env),
         "inherited OMEGA/Python override not allowed")


def validate_cfg(cfg,parent,bundle,run):
    """Check all keys, primitive types, values and path identities; unknowns fail."""
    expected=dict(astBank=str(parent/"genesis/genesis_ast_bank.json"),
        initCheckpoint=str(parent/"learner/policy_v2_raw.pt"),
        behaviorRnet=str(parent/"learner/policy_v2_raw.rnet"),trajectories=[str(bundle/"fresh.otraj")],
        outDir=str(run/"learner"),trainerStateOut=str(run/"learner/smoke-trainer.pt"),
        useCuda=False,requireCuda=False,seed=9216405,dModel=32,nHeads=4,nLayers=1,archVersion=5,
        epochs=1,batchSize=512,strictValidation=True,enforceRatioGate=True,ratioTol=0.01,
        advantageBaseline="monte-carlo",valueTargetMode="terminal",usePrivilegedGae=False,
        privCriticCoef=0,auxCoef=0,beliefCoef=0,slotBeliefCoef=0,beliefCountCoef=0,
        astConsistencyCoef=0,idResidualL2Coef=0,magnetKlCoef=0,reanalyzePolicyCoef=0,reanalyzeValueCoef=0,
        useLearnabilityWeight=False,validationFraction=0,exportEmaRnet=False)
    need(json.dumps(cfg,sort_keys=True,allow_nan=False)==json.dumps(expected,sort_keys=True),
         "config differs from exact Gen2 path/loss/device/budget registration")


def preflight(run):
    engine_env(os.environ)
    src=Path(__file__).resolve().parent;repo=src.parents[1]
    for f,pin in T_PINS.items():
        need(hashlib.sha256((src/f).read_bytes()).hexdigest()==pin,"unregistered verifier/launcher")
    import launch_pure_ppo_smoke as l
    import verify_pure_pilot_transition as t
    import verify_pure_ppo_smoke as v
    l.check_inputs(repo)
    base=repo/"game/.omega-work"
    w=base/"pure-launch-dot-20261209-01";d=base/"pure-transition-dot-20261209-02"
    intake=base/"pure-intake-dot-20261209-02/gate-result.json"
    run=Path(run).absolute()
    need(run.resolve(strict=True)==run and run.parent==base and run.name.startswith("pure-learn-"),
         "unregistered or linked run directory")
    cfgpath=run/"ppo-config.json"
    need({p.name for p in run.iterdir()}=={"ppo-config.json"} and not cfgpath.is_symlink() and
         cfgpath.resolve(strict=True)==cfgpath,"pre-existing outputs/config side inputs")
    cfg=v.read(cfgpath);validate_cfg(cfg,w,d,run)
    v.pin(intake,RECEIPT)
    parent=t.parent(repo,w,*P)
    verified=t.next_capture(repo,w,d,parent,*N)
    need(verified["nextDataVerified"] is True and verified["optimizerAuthorized"] is False and
         verified["onlineRows"]==443 and verified["completeGames"]==4 and
         verified==v.read(intake)["result"],"unverified collection or receipt")
    pt=Path(cfg["initCheckpoint"])
    for name in ("policy_v2_raw_base_vocab.json","sv2_01_base_vocab.json"):
        need(not (pt.parent/name).exists(),"unregistered implicit vocabulary sidecar")
    bank=v.read(Path(cfg["astBank"]))
    vocab=v.read(w/"genesis/genesis_base_vocab.json")
    need([c["cardId"] for c in bank["cards"]]==vocab["baseCardIds"] and
         bank["tokenVocab"]==vocab["tokenVocab"],"inherited card ordering/token mismatch")
    data=(d/"fresh.otraj").read_bytes(); n,_,_,cnt=struct.unpack_from("<4i",data,8)
    phases=[0,0,0]
    for i in range(cnt): phases[data[100+i*(22469+3*n)+11]]+=1
    need(n==293 and phases==[405,8,30] and cnt<=cfg["batchSize"],"phase or single-batch coverage")
    import torch
    import omega_core as core
    from export_random_genesis import state_digest
    need(torch.__version__=="2.7.0+cpu" and not torch.cuda.is_available() and torch.get_num_threads()==1,
         "unrecognized PyTorch/core count")
    sd=torch.load(pt,map_location="cpu",weights_only=True)
    md=core.ReshadowOmegaModel(bank,32,4,1,5).eval()
    # Exact encoded game facts must still match even with no new vocabulary sidecar.
    for key in ("ast_enc.tok_ids","ast_enc.depths","ast_enc.num_vals","ast_enc.ast_pad","ast_enc.card_meta"):
        need(torch.equal(md.state_dict()[key],sd[key]),"checkpoint/rules mismatch: "+key)
    md.load_state_dict(sd,strict=True)
    canonical=state_digest(sd)
    md2=core.ReshadowOmegaModel(bank,32,4,1,5).eval()
    with contextlib.redirect_stdout(io.StringIO()):
        core.load_compatible_state_dict(md2,str(pt),bank,"cpu")
    need(state_digest(md2.state_dict())==canonical,"actual learner would partially reinitialize model")
    return dict(status="one-batch-preflight-passed",scope="Only this immediate isolated PPO invocation; not production promotion.",
        parentPt=P[2],parentRnet=P[3],parentStateSha256=canonical,planPin=N[0],matchesPin=N[1],
        trajectoryPin=N[2],transitionGateReceiptSha256=RECEIPT,ruleBankSha256=parent["ruleBankSha256"],
        vocabularySha256=parent["vocabSha256"],configPin=v.sha(cfgpath),learnerPin=t.LEARNER,
        phaseCounts={"main":405,"mulligan":8,"pendingChoice":30},completeGames=4,onlineRows=443,
        maxOptimizerBatches=1,epochs=1,batchSize=512,expectedBackend="cpu",threads=1,
        environmentScope="pinned local programs and observed CPU settings; no OS-level IO/network attestation")


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--run",required=True)
    args=p.parse_args(argv)
    try:r=preflight(args.run)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,IndexError,ImportError) as err:
        print(json.dumps(dict(status="rejected",reason=str(err))));return 2
    print(json.dumps(r));return 0


if __name__=="__main__":raise SystemExit(main())