"""Independent preflight for the two possible Gen3 CPU queue worker steps.
Read-only. A successful preflight alone neither launches nor reserves work."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct

QUEUE_SHA="c41fcfa0268bf3d97177ae2549fa44cb1d7227b253ec7702eb460f7c278d5bc2"
LAUNCH_SHA="99ebcb0ebb9ccb00ab16b9b3730fc53509c026038e65306abeeea5e6be695f81"
INPUT_SHA="b7322d512ba6f2378c5ecd66b75ab88971a05a9590d7dc0bf477ccf75725a7df"
GUARD_SHA="b0239e10cca8bd9830fe4e8a6306152419d7778f578014bf582b0d16cab4f728"
PARENT_PT="930fcf690897be66ee3ac603164d7eb06ade11c7cb075fcc64b829f9d302ec3a"
PARENT_RNET="67abf543019831ab3c785df010ea1cf1ee66fe25846aa50af7cc53ec256a58ed"
PARENT_STATE="4dedd0f6091b2212e2db42148dcacf97fc194a662de01ef8b66a0b860953b079"


def need(ok,why):
    if not ok:raise ValueError(why)


def local_modules():
    src=Path(__file__).resolve().parent
    for n,h in {"pure_cpu_pilot_queue.py":QUEUE_SHA,"launch_pure_ppo_smoke.py":LAUNCH_SHA,
            "verify_pure_ppo_smoke.py":INPUT_SHA,"verify_gen2_ppo_once.py":GUARD_SHA}.items():
        need(hashlib.sha256((src/n).read_bytes()).hexdigest()==h,"unrecognized local checker: "+n)
    import pure_cpu_pilot_queue as q
    import launch_pure_ppo_smoke as l
    import verify_pure_ppo_smoke as v
    import verify_gen2_ppo_once as envguard
    need(all(Path(m.__file__).resolve().parent==src for m in (q,l,v,envguard)),"unexpected checker import")
    return q,l,v,envguard


def check_config(cfg,repo,w,st,root,collection,spec):
    _,_,v,_=local_modules()
    # Prove that the only changes from the exact smoke contract are these
    # validated paths, one registered seed and fresh data. No open-ended cfg merge.
    base=repo/"game/.omega-work"
    prev=base/"pure-learn-dot-20261209-02"
    first=base/"pure-launch-dot-20261209-01"
    approved=dict(astBank=str(first/"genesis/genesis_ast_bank.json"),
        initCheckpoint=str(prev/"learner/policy_v2_raw.pt"),behaviorRnet=str(prev/"learner/policy_v2_raw.rnet"),
        trajectories=[str(w/"g03-collect/fresh.otraj")],outDir=str(st/"learner"),
        trainerStateOut=str(st/"learner/smoke-trainer.pt"),seed=9216411)
    need(all(k in cfg and v.exact(cfg[k],val) for k,val in approved.items()),"unregistered path or Gen3 seed")
    need(v.exact(cfg,spec["config"]) and collection["path"]==cfg["trajectories"][0] and
         root["ptSha"]==PARENT_PT and root["rnetSha"]==PARENT_RNET,"config/parent/trajectory mismatch")
    synthetic=dict(cfg)
    synthetic.update(astBank=str(w/"genesis/genesis_ast_bank.json"),initCheckpoint=str(w/"genesis/genesis.pt"),
        behaviorRnet=str(w/"genesis/genesis.rnet"),trajectories=[str(w/"fresh.otraj")],
        outDir=str(w/"learner"),trainerStateOut=str(w/"learner/smoke-trainer.pt"),seed=9216403)
    v.verify_config(synthetic,w) # closed list including ratioTol, losses, CPU, 1 epoch, batch 640


def validate_full_parent(root):
    # The fresh actor and PPO branch load the same frozen trainable tensors;
    # no policy_v2_raw_base_vocab.json / sv2_01_base_vocab.json side input is allowed.
    _,_,v,_=local_modules()
    import torch
    import omega_core as core
    from export_random_genesis import state_digest
    need(torch.__version__=="2.7.0+cpu" and not torch.cuda.is_available() and torch.get_num_threads()==1,
         "requires pinned single-thread CPU Torch")
    pt=Path(root["pt"]);v.pin(pt,PARENT_PT);v.pin(Path(root["rnet"]),PARENT_RNET)
    need(not any((pt.parent/name).exists() for name in ("policy_v2_raw_base_vocab.json","sv2_01_base_vocab.json")),
         "unexpected implicit vocabulary")
    bank=v.read(Path(root["bank"]));vocab=v.read(Path(root["vocab"]))
    need(bank["semanticMode"]=="ordered" and bank["explicitAstParents"] is True and
         bank["tokenVocab"]==vocab["tokenVocab"] and
         [c["cardId"] for c in bank["cards"]]==vocab["baseCardIds"],"rules/vocabulary mismatch")
    sd=torch.load(pt,weights_only=True,map_location="cpu");need(state_digest(sd)==PARENT_STATE,"wrong model state")
    md=core.ReshadowOmegaModel(bank,32,4,1,5).eval()
    for key in ("ast_enc.tok_ids","ast_enc.depths","ast_enc.num_vals","ast_enc.ast_pad","ast_enc.card_meta"):
        need(torch.equal(sd[key],md.state_dict()[key]),"changed rule buffer: "+key)
    md.load_state_dict(sd,strict=True)
    repeat=core.ReshadowOmegaModel(bank,32,4,1,5).eval()
    with contextlib.redirect_stdout(io.StringIO()):
        core.load_compatible_state_dict(repeat,str(pt),bank,"cpu")
    need(state_digest(repeat.state_dict())==PARENT_STATE,"partial/incompatible live learner load")
    return PARENT_STATE


def preflight(name,kind,reg_pin,intent_pin,capture_pin):
    q,l,v,eg=local_modules();eg.engine_env(os.environ)
    repo=Path(__file__).resolve().parents[2]
    need(re.fullmatch(r"pure-queue-[a-z0-9][a-z0-9-]{0,63}",name) is not None,"invalid queue name")
    w=repo/"game/.omega-work"/name
    need(w.resolve(strict=True)==w,"linked queue")
    root=q.checked_root(repo);v.pin(w/"registration.json",reg_pin)
    status=q.queue(w,root)
    st=w/("g03-"+kind)
    need(kind in {"collect","learn"} and status["status"]=="reserved-no-reissue" and
         status["stage"]==st.name,"current claim not the registered Gen3 stage")
    v.pin(st/"intent.json",intent_pin);spec=v.read(st/"intent.json")["spec"]
    need(spec["generation"]==3 and spec["seed"]==(9216410 if kind=="collect" else 9216411) and
         spec["policyPtSha"]==PARENT_PT and spec["behaviorRnetSha"]==PARENT_RNET and
         spec["parentReceipt"]==q.ROOT_PIN and v.exact(spec["budgets"],q.BUDGET),"unsafe parent/seed/budget")
    need(set(p.name for p in st.iterdir())==({"intent.json"} if kind=="collect" else {"intent.json","ppo-config.json"}),
         "work already started or stray data in stage")
    validate_full_parent(root)
    if kind=="collect":
        need(capture_pin is None and spec["argv"]==["dotnet",root["dll"],"--omega-collect-onpolicy",root["rnet"],
            str(st/"fresh.otraj"),"4","9216410","1.0","0","1","self","0",root["roster"]],"non-fresh collector")
        return dict(status="collection-preflight-passed",intentSha=intent_pin,seed=9216410,games=4)
    c=w/"g03-collect"
    v.pin(c/"worker-receipt.json",capture_pin)
    need(v.read(c/"accepted.json")["receiptPin"]==capture_pin,"previous capture not independently accepted at this pin")
    # queue.status already rechecked every byte, both seats, four unique registered
    # terminal episodes and coverage of all phases. Independently enforce geometry here.
    config=v.read(st/"ppo-config.json"); coll=spec["trajectory"]
    check_config(config,repo,w,st,root,coll,spec)
    traj=c/"fresh.otraj";v.pin(traj,coll["sha256"])
    with traj.open("rb") as f: head=f.read(100)
    cards,feat,act,rows=struct.unpack_from("<4i",head,8)
    need(head[:8]==b"OTRAJ009" and (cards,feat,act)==(293,56,28) and
        0<rows==coll["rows"]<=640 and coll["sha256"] not in root["previousTrajectories"] and
        head[24:88].decode("ascii").lower()==PARENT_RNET,"trajectory dimensions/fingerprint/budget")
    return dict(schema="omega-bounded-worker-preflight/v1",configSha=v.sha(st/"ppo-config.json"),
        intentSha=intent_pin,inputPt=PARENT_PT,inputRnet=PARENT_RNET,inputTrajectory=coll["sha256"],
        hardware="cpu",threads=1,maxOptimizerBatches=1,strictStateLoad=True,extraInputs=[])


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--name",required=True)
    p.add_argument("--stage",choices=("collect","learn"),required=True);p.add_argument("--registration-pin",required=True)
    p.add_argument("--intent-pin",required=True);p.add_argument("--capture-pin")
    a=p.parse_args(argv)
    try:r=preflight(a.name,a.stage,a.registration_pin,a.intent_pin,a.capture_pin)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,ImportError,IndexError,struct.error) as ex:
        print(json.dumps(dict(status="rejected",reason=str(ex))));return 2
    print(json.dumps(r));return 0


if __name__=="__main__":raise SystemExit(main())