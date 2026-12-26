"""R2 V6 public terminal cohort gate; no optimizer, data mining or model calls."""
from pathlib import Path
import hashlib
from v6_c_reanalysis import (parse, need, pin, digest, integer, sha, legal_hash, observation,
                             strict_projection, PROJECTION, provenance_scan, catkey)
ROOT=Path(__file__).resolve().parents[2]
R=ROOT/"game/.omega-work/v6-research-dot-20261209-02"
P=R/"round2/plan.json"
M=Path(__file__).with_name("v6_value_prereg_20261209.json")
TRAIN=list(range(2026120967,2026120975))
HOLD=list(range(2026121201,2026121209))
PLAN="f0932649a3df834b494a18925dec0594e4db134c9aa85336a0b20bc096e1e4d3"
REG="cc20cdd1067df675671697faee725c7fadb268ed7ac553f31a8495b6ff8b50f2"
KEYS={"wdl_hid.bias","wdl_hid.weight","wdl_out.bias","wdl_out.weight"}
SOURCE=Path(__file__).parent/"v6_value_capture/ValueTerminal.cs"
ALLOWED=set("schema source split episodeSeed firstPlayer viewer rootStep rootSelection rootVisibleHash rootLegalHash rootLegalKeys obs terminal winner replayWinner replayVerified traceSha256 replayTraceSha256 behaviorRnetSha256 observationContract behaviorProjection steps error seatDecks forwardPolicy netRowsReplayed".split())
def plans():
    pin(M,REG);pin(P,PLAN)
    m=parse(M.read_text("utf8"));p=parse(P.read_text("utf-8-sig"))
    need(p["schema"]=="reshadow-v6-round2-plan/v1" and p["seeds"]["value"]==TRAIN and p["seeds"]["valueHoldout"]==HOLD and set(p["allowedTensorChanges"]["value"])==KEYS,"registration changed")
    need(p["parentPtSha256"]==m["basePtSha256"] and p["parentRnetSha256"]==m["behaviorRnetSha256"] and p["bankSha256"]==m["bankSha256"],"unbound parent")
    pin(R/"cycle-completed.json",p["parentCompletionSha256"]);pin(R/"c/candidate.pt",p["parentPtSha256"]);pin(R/"c/candidate.rnet",p["parentRnetSha256"])
    pin(R/"c/step.json",m["baseReceiptSha256"]);pin(R/"genesis/genesis_ast_bank.json",p["bankSha256"])
    pin(ROOT/"_re/astra_turn_search_v6b_20261209/V6B.cs",m["strictNetSourceSha256"])
    return p,m
def capture(path,ep_seeds,fp):
    need(list(ep_seeds) in (TRAIN,HOLD),"undeclared seed cohort")
    split="value-train" if list(ep_seeds)==TRAIN else "value-holdout"
    rows={}; proofs=[]; traces=set()
    with Path(path).open(encoding="utf-8-sig") as f:
        for ln,line in enumerate(f,1):
            if not line.strip():continue
            x=parse(line);need(isinstance(x,dict) and set(x)==ALLOWED,"unregistered episode fields")
            seed=x["episodeSeed"];need(x["schema"]=="reshadow.v6.value_terminal_capture.v1" and x["source"]=="autonomous-selfplay" and x["split"]==split and integer(seed) and seed in ep_seeds and seed not in rows,"unregistered/duplicate/cross-split episode")
            need(x["behaviorRnetSha256"].lower()==fp and x["behaviorProjection"]==x["observationContract"]==PROJECTION and x["forwardPolicy"]=="native-pure-zero-search-T1","behavior or projection mismatch")
            first=(seed//2)&1;viewer=(seed&1)^first
            need(x["firstPlayer"]==first and x["viewer"]==viewer and x["rootSelection"]=="first main decision for preregistered viewer with 2+ legal moves","root not prerandomized")
            need(integer(x["steps"]) and integer(x["rootStep"]) and 0<=x["rootStep"]<x["steps"]<=900 and integer(x["netRowsReplayed"]) and x["netRowsReplayed"]>0,"non-autonomous or incomplete game")
            trace=x["traceSha256"];need(x["terminal"] is True and x["replayVerified"] is True and sha(trace) and trace==x["replayTraceSha256"] and trace not in traces and not x["error"],"terminal/replay not proven")
            w=x["winner"];need(integer(w) and w in (-2,0,1) and type(x["replayWinner"]) is int and x["replayWinner"]==w,"wrong/rejected terminal outcome")
            keys=x["rootLegalKeys"];need(sha(x["rootVisibleHash"]) and isinstance(keys,list) and 2<=len(keys)<=4096 and all(isinstance(k,str) for k in keys) and len({catkey(parse(k)) for k in keys})==len(keys) and x["rootLegalHash"].lower()==legal_hash(keys),"bad or ambiguous ordered legal context")
            o=observation(x["obs"],len(keys));strict_projection(o)
            label=1 if w==-2 else 2 if w==viewer else 0
            rows[seed]=dict(obs=o,label=label,episodeSeed=seed)
            proofs.append(dict(episodeSeed=seed,viewer=viewer,firstPlayer=first,winner=w,label=label,steps=x["steps"],rootStep=x["rootStep"],traceSha256=trace,rootVisibleHash=x["rootVisibleHash"]))
            traces.add(trace)
    need(set(rows)==set(ep_seeds),"complete fixed cohort required, no dropping losses or invalid games")
    return [rows[s] for s in ep_seeds],sorted(proofs,key=lambda r:r["episodeSeed"])
def architecture(p):
    g=parse((R/"genesis/manifest.json").read_text("utf-8-sig"))
    need(g["producer"]=="cpu-random-initialization" and g["parentModels"]==[] and g["trajectories"]==[] and g["optimizerSteps"]==0,"genesis lineage")
    return dict(g["architecture"],bankSha256=p["bankSha256"],baseSha256=p["parentPtSha256"])
