"""V10.7 Step 0: new-engine-only, strict T0 policy-head distillation.

CLI: python -B -m tools.reshadow_v10.v107_step0 --run RUN --dll DLL
No cloud or policy search. State identities are audit metadata, not network inputs.
"""
from __future__ import annotations
import argparse
import collections
import contextlib
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import time

import numpy as np
import torch
from tools.reshadow_v10.client import V10Client, collate_v10_frames, load_model_export
from tools.reshadow_v10.v106_train_ppo import load_v106_checkpoint, save_v106_checkpoint

ROOT = Path(__file__).resolve().parents[2]
DEVICE = torch.device("cpu")
ONG, INVALID = -2, -3
I32 = "<i4"
F32 = "<f4"
SCALAR = struct.Struct("<i")
ARR = (
    ("global_vec",F32),("summary_snapshot",F32),("entity",F32),("entity_rule",I32),
    ("event",F32),("event_subject_rule",I32),("event_target_rule",I32),
    ("legal",F32),("subject",I32),("target",I32),("action_rule",I32),("product_rule",I32),
    ("material_ptr",I32),("material_idx",I32),("own_hand_rows",I32),("own_hand_held_turns",I32)
)
class Reject(ValueError):
    pass
def need(ok, reason):
    if not ok:
        raise Reject(reason)
def sha_file(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for x in iter(lambda:f.read(1<<20),b""): h.update(x)
    return h.hexdigest()
def jsonout(path,error_safe):
    tmp=Path(str(path)+".tmp")
    tmp.write_text(json.dumps(error_safe,ensure_ascii=False,allow_nan=False,indent=2),encoding="utf-8")
    os.replace(tmp,path)
def append(path,value):
    with open(path,"a",encoding="utf-8") as f:
        f.write(json.dumps(value,ensure_ascii=False,allow_nan=False)+"\n")
        f.flush();os.fsync(f.fileno())
def loadlines(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []
def save_torch_atomic(p,obj):
    q=Path(str(p)+".tmp")
    torch.save(obj,q);os.replace(q,p)
def frame_hash(f):
    """Exactly C# V10FullObservation bytes plus options' support and AR prefix."""
    o=f["observation"]
    h=hashlib.sha256()
    h.update(np.asarray(f["opponent_prior"],dtype=F32).tobytes())
    h.update(struct.pack("<Iiii?iii",0x4F303156,1,o["seat"],o["turn"],
                         o["is_choice_prompt"],len(o["entity"]),len(o["event"]),len(o["legal"])))
    for k,d in ARR:
        ar=np.asarray(o[k],dtype=d).reshape(-1)
        h.update(SCALAR.pack(len(ar)));h.update(ar.tobytes())
    n=len(f["options"]);h.update(SCALAR.pack(n))
    for j,x in enumerate(f["options"]):
        h.update(np.asarray(f["_opt_mat"][j,:11],dtype=I32).tobytes())
        h.update(np.asarray(f["_opt_ext"][j],dtype=F32).tobytes())
        ns=np.asarray(x["native_indices"],dtype=I32)
        h.update(SCALAR.pack(len(ns)));h.update(ns.tobytes())
    n=len(f["prefix"]);h.update(SCALAR.pack(n))
    for j in range(n):
        h.update(np.asarray(f["_pfx_mat"][j],dtype=I32).tobytes())
        h.update(np.asarray(f["_pfx_ext"][j],dtype=F32).tobytes())
    return h.hexdigest()
def validate_source(c):
    need(c["status"]=="candidate" and c["deterministicCertified"] and c["exactReplay"] and c["hiddenReplayWins"]==5,"bad-certification")
    need(c["sourceGameId"]==f'{c["seed"]}:{c["roach"]}:{c["first"]}',"bad-key")
    ar=c["ar"];m=c["moves"];t=c["arT0"];n=c["nativeT0"]
    need(0<=n<len(m) and 0<=t<len(ar)<=280 and ar[t]["nativeMove"]==n,"root-boundary")
    need(ar[t]["hash"]==c["rootHash"],"root-hash")
    previous=-1
    for i,x in enumerate(ar):
        k=x["nativeMove"]
        need(0<=k<len(m) and (k==previous or k==previous+1),"native-gap")
        need(k==0 or k==previous or ar[i-1]["commit"],"missing-commit")
        need((k==previous and i>0 and not ar[i-1]["commit"]) or k!=previous,"duplicate-after-commit")
        need(0<=x["pick"]<x["width"] and len(x["hash"])==64,"invalid-option-or-hash")
        need(x["actor"]==m[k]["actor"] and x["turn"]==m[k]["turn"] and x["action"]==m[k]["action"],"semantic-drift")
        previous=k
    need(ar[-1]["commit"] and previous==len(m)-1,"truncated")
    need(all(x["actor"]==c["roach"] and x["turn"]==c["turn"] for x in ar[t:]),"cross-turn")
    need(all(not x["draw"] and not x["random"] for x in m[n:]),"unknown-dependency")
    need(any(x["width"]>1 for x in ar[t:]),"all-forced")
def validate_frame(f,x,ep):
    need(f["outcome"]==ONG and f["episode"]==ep,"premature-terminal-reset")
    need(f["seat"]==x["actor"] and f["deck"]==x["deck"] and f["observation"]["turn"]==x["turn"],"client-actor-seat-turn")
    need(len(f["options"])==x["width"] and 0<=x["pick"]<x["width"],"client-option-range")
    need(frame_hash(f)==x["hash"],"client-wire-hash")
def key_from(x):
    if not isinstance(x,dict):return None
    k=x.get("key") or x.get("source_game_id") or x.get("sourceGameId")
    if isinstance(k,str) and re.fullmatch(r"\d+:[01]:[01]",k):return k
    s=x.get("seed",x.get("OrigSeed"));r=x.get("roach_seat",x.get("RoachSeat"));f=x.get("first",x.get("FirstPlayer"))
    if isinstance(s,int) and r in (0,1) and f in (0,1):return f"{s}:{r}:{f}"
def old_exclusions():
    rt=ROOT/"artifacts/v106_step1"
    paths=list(rt.glob("s*/eval_*.json"))+list((rt/"step15_forensic").glob("*.json*"))+list((rt/"otk_audit_s0").glob("*.json*"))+[rt/"takeover_bank.json"]
    keys=set();receipt=[]
    def walk(x):
        if isinstance(x,dict):
            k=key_from(x)
            if k:keys.add(k)
            for v in x.values():
                if isinstance(v,(list,dict)):walk(v)
        elif isinstance(x,list):
            for v in x:
                if isinstance(v,(list,dict)):walk(v)
    for p in sorted(set(paths)):
        before=len(keys)
        if p.suffix==".jsonl":
            for l in p.read_text(encoding="utf-8-sig").splitlines():
                if l.strip():walk(json.loads(l))
        else:walk(json.loads(p.read_text(encoding="utf-8-sig")))
        receipt.append(dict(path=str(p.relative_to(ROOT)),sha256=sha_file(p),new_keys=len(keys)-before))
    return keys,receipt
def client_for(dll,cases):
    return V10Client(dll,len(cases),np.array([[x["cell"],x["seed"],-1] for x in cases],np.int32),
                     cwd=ROOT,transport="pipe",fixed_decks=True,emit_v106_probes=False)
def walkthrough(dll,cases):
    """Replay all AR bytes through real client, save only policy-visible frames."""
    c=client_for(dll,cases)
    ep=[f["episode"] for f in c.frames]; done=[False]*len(cases)
    teacher=[[] for _ in cases];anchors=[[] for _ in cases];errors=[None]*len(cases)
    try:
        for j in range(max(len(x["ar"]) for x in cases)):
            picks=[]
            for i,(s,f) in enumerate(zip(cases,c.frames)):
                if done[i]:picks.append(0);continue
                try:
                    a=s["ar"][j];validate_frame(f,a,ep[i])
                    if j>=s["arT0"]:
                        teacher[i].append((copy.deepcopy(f),a["pick"],a["step"],a["action"],a["hash"]))
                    elif (f["seat"]==s["roach"] and 1<=f["observation"]["turn"]<=4 and
                          a["step"]=="Main" and not f["prefix"] and not f["observation"]["is_choice_prompt"] and
                          len(f["options"])>1 and len(anchors[i])<4 and
                          sum(x["observation"]["turn"]==f["observation"]["turn"] for x in anchors[i])==0):
                        anchors[i].append(copy.deepcopy(f))
                    picks.append(a["pick"])
                except Exception as e:
                    errors[i]=f"walk-j{j}:{e}";done[i]=True;picks.append(0)
            c.step(picks)
            for i,s in enumerate(cases):
                if done[i]:continue
                f=c.frames[i]
                if j+1==len(s["ar"]):
                    if f["outcome"]!=s["roach"] or f["episode"]!=ep[i]+1:errors[i]="walk-terminal-mismatch"
                    done[i]=True
                elif f["outcome"]!=ONG or f["episode"]!=ep[i]:
                    errors[i]="walk-premature-reset";done[i]=True
            if all(done):break
    finally:c.close()
    return [(None,e) if e else (dict(case=s,teacher=t,anchors=a),None) for s,t,a,e in zip(cases,teacher,anchors,errors)]
def logits_head(model,x):
    raw=model.policy_head(x).squeeze(-1).float();cap=model.cfg.logit_softcap
    return cap*torch.tanh(raw/cap) if cap>0 else raw
def batch_input(model,graph,fs):
    return collate_v10_frames(fs,device=DEVICE,rule_count=int(graph.rule_to_node.numel()),
                              max_recent_events=model.cfg.max_recent_events)
@torch.no_grad()
def features(model,graph,frames,verify=False):
    out=[];worst=0.
    for offset in range(0,len(frames),8):
        fs=frames[offset:offset+8];b=batch_input(model,graph,fs)
        seq,valid,E,T,P,O=model.encode_backbone(graph,b,use_rule_cache=True)
        g=seq[:,0,:].unsqueeze(1).expand(-1,O,-1);h=seq[:,1+E+T+P:1+E+T+P+O,:]
        x=torch.cat([h,g,h*g],dim=-1).float().clone();z=logits_head(model,x)
        if verify and offset==0:
            f=model(graph,b,use_rule_cache=True,resource_mode="off")["logits"]
            err=(f[b.option_valid]-z[b.option_valid]).abs().max().item()
            worst=max(worst,err)
            need(err<=1e-5 and torch.equal(f.argmax(-1),z.masked_fill(~b.option_valid,-torch.inf).argmax(-1)),"cache-forward-mismatch")
        for j,ff in enumerate(fs):
            n=len(ff["_opt_mat"]);need(bool(b.option_valid[j,:n].all()) and not bool(b.option_valid[j,n:].any()),"invalid-contiguous-legal-mask")
            out.append((x[j,:n].clone(),z[j,:n].clone()))
    return out,worst
def led(z,wins):
    need(z.ndim==1 and len(z)>0 and torch.isfinite(z).all(),"invalid-logits")
    ws=sorted(set(wins));need(len(ws)>0 and min(ws)>=0 and max(ws)<len(z),"invalid-W")
    return torch.logsumexp(z,0)-torch.logsumexp(z[ws],0)
def kl(a,s):
    need(a.shape==s.shape and a.ndim==1 and torch.isfinite(a).all() and torch.isfinite(s).all(),"invalid-KL-logits")
    l=a.log_softmax(0)
    return (l.exp()*(l-s.log_softmax(0))).sum()
def cache_case(A,graph,payload,verify=False):
    # Merge only same canonical wire state+prefix; legal width and semantics have been checked.
    seq=payload["teacher"];xs,err=features(A,graph,[x[0] for x in seq],verify)
    merged={}
    for (frame,pick,step,action,hash_), (x,z) in zip(seq,xs):
        if len(z)<=1:continue
        if hash_ in merged:
            need(torch.equal(merged[hash_][0],x) and torch.equal(merged[hash_][1],z),"cache-state-inconsistent")
            merged[hash_][2].add(pick)
        else:merged[hash_]=[x,z,{pick},step,action]
    need(merged,"empty-supervision")
    anc,_=features(A,graph,payload["anchors"],verify) if payload["anchors"] else ([],0)
    return dict(case=payload["case"],rows=list(merged.values()),anchors=anc,cache_error=err)
def same_backbone(A,S):
    for k,v in A.state_dict().items():
        if not k.startswith("policy_head."):need(torch.equal(v,S.state_dict()[k]),f"frozen-weight-modified:{k}")
def head_update(S,optim,roots,anchors):
    losses=[]
    for root in roots:
        losses.append(torch.stack([led(logits_head(S,x),W) for x,_a,W,_step,_act in root["rows"]]).mean())
    l=torch.stack(losses).mean();k=torch.stack([kl(a,logits_head(S,x)) for x,a in anchors]).mean()
    total=l+0.20*k
    optim.zero_grad(set_to_none=True); total.backward()
    norm=torch.nn.utils.clip_grad_norm_(S.policy_head.parameters(),1.0,error_if_nonfinite=True);optim.step()
    return dict(led=float(l.detach()),keep=float(k.detach()),grad_norm=float(norm),loss=float(total.detach()))
@torch.no_grad()
def independent_kl(S,roots):
    grouped=[];arr=[];ch=[]
    for root in roots:
        ks=[]
        for x,a in root["anchors"]:
            z=logits_head(S,x);v=float(kl(a,z))
            ks.append(v);arr.append(v);ch.append(int(a.argmax()!=z.argmax()))
        if ks:grouped.append(float(np.mean(ks)))
    return dict(kl=float(np.mean(grouped)) if grouped else None,games=len(grouped),frames=len(arr),
        top1_change=float(np.mean(ch)) if ch else None,quantiles={str(q):float(np.quantile(arr,q)) for q in (0.5,0.9,0.95,1.0)} if arr else {})
@torch.no_grad()
def teacher_stats(S,roots):
    groups=collections.defaultdict(list)
    for root in roots:
        for x,a,W,step,action in root["rows"]:
            z=logits_head(S,x); ps=z.softmax(0);w=list(W)
            groups[step].append((int(int(z.argmax()) in W),float(ps[w].sum())))
            groups[action.split("|")[0]].append((int(int(z.argmax()) in W),float(ps[w].sum())))
    return {k:dict(steps=len(v),top1=sum(x[0] for x in v),prob=float(np.mean([x[1] for x in v]))) for k,v in groups.items()}
def rollout(dll,model,graph,cases,trace=False):
    """Always feed only raw policy argmax after real certified prefix; no fixed suffix."""
    cli=client_for(dll,cases);N=len(cases);ep=[x["episode"] for x in cli.frames]
    js=[0]*N;res=[None]*N;tr=[[] for _ in cases];dev=[None]*N;last_kind=[None]*N
    start=time.monotonic()
    try:
        for _ in range(281):
            actions=[0]*N;free=[]
            for i,(c,f) in enumerate(zip(cases,cli.frames)):
                if res[i] is not None:continue
                if js[i]<c["arT0"]:
                    try:
                        s=c["ar"][js[i]];validate_frame(f,s,ep[i]);actions[i]=s["pick"];js[i]+=1
                    except Exception as e:res[i]=dict(valid=False,success=False,reason="prefix:"+str(e))
                else:
                    if len(tr[i])==0 and frame_hash(f)!=c["rootHash"]:
                        res[i]=dict(valid=False,success=False,reason="root_hash");continue
                    if f["episode"]!=ep[i] or f["outcome"]!=ONG:
                        res[i]=dict(valid=False,success=False,reason="unexpected-reset");continue
                    if f["seat"]!=c["roach"] or f["observation"]["turn"]!=c["turn"]:
                        res[i]=dict(valid=True,success=False,reason="turn-ended");continue
                    free.append(i)
            with torch.no_grad():
                if free:
                    fs=[cli.frames[i] for i in free]
                    b=batch_input(model,graph,fs)
                    z=model(graph,b,use_rule_cache=True,resource_mode="off")["logits"]
                    for j,i in enumerate(free):
                        n=len(fs[j]["options"]);need(torch.isfinite(z[j,:n]).all() and not bool(b.option_valid[j,n:].any()),"free-invalid-logits")
                        a=int(z[j,:n].argmax());actions[i]=a
                        fh=frame_hash(fs[j]);c=cases[i];k=c["arT0"]+len(tr[i])
                        if dev[i] is None and (k>=len(c["ar"]) or fh!=c["ar"][k]["hash"] or a!=c["ar"][k]["pick"]):dev[i]=len(tr[i])
                        last_kind[i]=int(fs[j]["options"][a]["kind"]);tr[i].append((fh,a))
            if all(r is not None for r in res):break
            cli.step(actions)
            for i,(c,f) in enumerate(zip(cases,cli.frames)):
                if res[i] is not None:continue
                if f["outcome"]==INVALID:res[i]=dict(valid=False,success=False,reason="engine-invalid")
                elif f["outcome"]!=ONG:
                    ok=bool(tr[i]) and f["episode"]==ep[i]+1
                    tel=f.get("ep_telemetry")
                    if tel is None or len(tel)!=24:
                        res[i]=dict(valid=False,success=False,reason="missing-terminal-telemetry");continue
                    enemy_hp=float(tel[12+1-c["roach"]])
                    own_hp=float(tel[12+c["roach"]])
                    # An EndTurn can resolve effects then advance the other player's turn before terminal reset.
                    # Existing wire only reports max player turn, not the terminal active seat, so successful
                    # EndTurn terminals are ambiguous; never count them as certified own-turn kills.
                    cross=last_kind[i]==7 and f["outcome"]==c["roach"]
                    ok=ok and not cross and int(tel[0])==c["turn"]
                    res[i]=dict(valid=ok,success=ok and f["outcome"]==c["roach"],
                        reason="ambiguous-endturn-terminal" if cross else "terminal" if ok else "terminal-turn-boundary",
                        outcome=f["outcome"],terminal_hp=enemy_hp,terminal_own_hp=own_hp,
                        terminal_max_turn=int(tel[0]),terminal_type="hp-kill" if f["outcome"]==c["roach"] and enemy_hp<=0 else "other-win" if f["outcome"]==c["roach"] else "loss-or-draw")
        for i in range(N):
            if res[i] is None:res[i]=dict(valid=False,success=False,reason="step-cap")
    finally:cli.close()
    for i,r in enumerate(res):
        r.update(key=cases[i]["sourceGameId"],turn=cases[i]["turn"],roach=cases[i]["roach"],first=cases[i]["first"],hp=cases[i]["hp"],
                 free_steps=len(tr[i]),first_deviation=dev[i],seconds=(time.monotonic()-start)/N)
        if trace:r["trace"]=tr[i]
    return res
def eval_cases(dll,model,graph,cs,trace=False):
    return sum([rollout(dll,model,graph,cs[i:i+8],trace) for i in range(0,len(cs),8)],[])
@contextlib.contextmanager
def audit_env(path=None):
    names=("RESHADOW_V106_OTK_AUDIT_JSONL","RESHADOW_V106_OTK_FORENSIC_DETAIL","RESHADOW_V106_PROBES","RESHADOW_V10_CRUCIBLE_BOT")
    old={k:os.environ.pop(k,None) for k in names}
    if path:os.environ["RESHADOW_V106_OTK_AUDIT_JSONL"]=str(path)
    try:yield
    finally:
        for k,v in old.items():
            os.environ.pop(k,None)
            if v is not None:os.environ[k]=v
def paired_summary(a,s,seed):
    need(len(a)==len(s),"pair-length")
    x=[(u,v) for u,v in zip(a,s) if u["valid"] and v["valid"]]
    need(all((u["key"],u["turn"],u["roach"],u["first"])==(v["key"],v["turn"],v["roach"],v["first"]) for u,v in zip(a,s)),"pair-key")
    need(len({u["key"] for u,v in x})==len(x),"pair-dup")
    n=len(x)
    if not n:return dict(n=0,coverage=0.,a=0,s=0,gain_pp=None,ci=None,flips_up=0,flips_down=0)
    aa=np.array([int(u["success"]) for u,v in x]);ss=np.array([int(v["success"]) for u,v in x]);d=ss-aa
    rng=np.random.default_rng(seed);boots=np.zeros(10000)
    for f in (0,1):
        idx=np.array([i for i,(u,v) in enumerate(x) if u["first"]==f],dtype=int)
        if len(idx):boots+=d[rng.choice(idx,(10000,len(idx)),replace=True)].sum(axis=1)/n
    return dict(n=n,coverage=n/len(a),a=int(aa.sum()),s=int(ss.sum()),gain_pp=float(d.mean()*100),
      ci=[float(v) for v in np.quantile(boots*100,[.025,.975])],flips_up=int((d>0).sum()),flips_down=int((d<0).sum()))
def old_anchor_frames(cfg):
    obj=torch.load(ROOT/"artifacts/v106_step0/phase0_offline_pool.pt",map_location="cpu",weights_only=False)
    fs=[]
    for f in obj["frames"]:
        o=f["observation"];o.setdefault("action_rule",np.empty(0,dtype=np.int32));o.setdefault("product_rule",np.empty(0,dtype=np.int32))
        if f.get("deck")==8 and 1<=o["turn"]<=4 and not o["is_choice_prompt"] and not f.get("prefix") and len(f["_opt_mat"])>1:
            fs.append(f)
    random.Random(cfg["train_shuffle_seed"]).shuffle(fs)
    return fs[:1024]
def make_student(A):
    S=copy.deepcopy(A).eval();S.requires_grad_(False);S.policy_head.requires_grad_(True)
    need(sum(p.numel() for p in S.parameters() if p.requires_grad)==197377,"trainable-count")
    return S
def smoke(A,graph,dll,run,entries,anchors,cfg):
    S=make_student(A);opt=torch.optim.AdamW(S.policy_head.parameters(),lr=cfg["lr"],weight_decay=cfg["weight_decay"])
    cs=[cache_case(A,graph,e,True) for e in entries]
    before=teacher_stats(S,cs);before_w={k:v.clone() for k,v in S.policy_head.state_dict().items()}
    metrics=[head_update(S,opt,cs,anchors[:128]) for _ in range(3)]
    need(any(not torch.equal(v,S.policy_head.state_dict()[k]) for k,v in before_w.items()),"head-did-not-update")
    same_backbone(A,S)
    p=run/"smoke.pt";save_v106_checkpoint(p,S,dict(arm="v107-smoke",seed=cfg["train_shuffle_seed"],use_resource_adapter=False))
    S2,_=load_v106_checkpoint(p,DEVICE);S2.eval()
    for k,v in S.state_dict().items():need(torch.equal(v,S2.state_dict()[k]),"smoke-reload-drift")
    roots=[x["case"] for x in entries]
    a=eval_cases(dll,A,graph,roots);s=eval_cases(dll,S2,graph,roots)
    one=roots[:1]
    with audit_env():off=rollout(dll,A,graph,one,True)
    with audit_env(run/"smoke_audit.jsonl"):on=rollout(dll,A,graph,one,True)
    need(off[0]["trace"]==on[0]["trace"] and off[0]["reason"]==on[0]["reason"] and off[0]["success"]==on[0]["success"],"audit-changed-policy-or-state")
    receipt=dict(roots=len(entries),metrics=metrics,cache_error=max(x["cache_error"] for x in cs),before=before,after=teacher_stats(S2,cs),
                 paired=paired_summary(a,s,cfg["seed"]),a=a,s=s,audit_equal=True,backbone_equal=True,strict_reload=True)
    jsonout(run/"smoke.json",receipt);return receipt
def role_for(c,start,counts,cfg):
    n=(c["ordinal"]-start)%28//4 # preserve 4 source seat/first allocations in each successive block
    if n<4:role="train"
    elif n==4:role="validation"
    else:role="test"
    if counts[role]<cfg[role+"_target"]:return role
    if role=="test" and counts["high_hp"]<cfg["high_hp_target"] and c["hp"]>=10:return "supplement"
    return None
def run_main(run,dll,limit=None):
    cfg=json.loads((run/"config.json").read_text(encoding="utf-8-sig"))
    torch.set_num_threads(cfg["torch_threads"]);torch.set_num_interop_threads(1)
    torch.manual_seed(cfg["train_shuffle_seed"]);random.seed(cfg["train_shuffle_seed"])
    need(torch.__version__.startswith("2.7.0+cpu") and not torch.cuda.is_available(),"expected-cpu-python")
    ck=ROOT/cfg["checkpoint"];need(sha_file(ck).lower()==cfg["checkpoint_sha256"].lower(),"checkpoint-hash")
    A,metadata=load_v106_checkpoint(ck,DEVICE);A.eval();A.requires_grad_(False)
    meta=metadata["meta"];need(meta["arm"]=="a" and meta["seed"]==20261223 and not A.use_resource_adapter,"checkpoint-meta")
    need(all(torch.isfinite(p).all() for p in A.parameters()),"base-nonfinite")
    graph=load_model_export(dll,DEVICE,cwd=ROOT)
    rules=graph.rules_digest
    identity=dict(checkpoint=sha_file(ck),dll=sha_file(dll),rules=str(rules),script=sha_file(Path(__file__)),
                  model=sha_file(ROOT/"tools/reshadow_v10/v106_condition.py"),
                  client=sha_file(ROOT/"tools/reshadow_v10/client.py"))
    mp=run/"manifest.json";oldkeys,oldreceipt=old_exclusions()
    need(len(oldkeys)>0,"missing-old-key-exclusion")
    manifest=json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else dict(identity=identity,old_keys=len(oldkeys),old_sources=oldreceipt,
        old_training_seed_range="not fully reconstructable from old rollouts",reserved=[],accepted=[],smoke_done=False,formal_start=None,
        status="scanning",replay_attempts=0,created=time.time())
    cp=run/"cache";cp.mkdir(exist_ok=True);chunks=run/"chunks";chunks.mkdir(exist_ok=True)
    anch=cp/"old_anchors.pt"
    if manifest["identity"]!=identity:
        # One explicitly recorded pre-formal revision: only terminal reporting changed after
        # successful smoke. The same frozen feature cache is reused under a new immutable receipt.
        prev=manifest["identity"]
        need(manifest.get("smoke_done") and all(x["role"]=="smoke" for x in manifest["accepted"])
             and not (run/"resume.pt").exists() and all(prev[k]==identity[k] for k in identity if k!="script"),
             "resume-identity-drift")
        need((run/"smoke.json").exists() and not (run/"manifest.pilot.json").exists(),"pilot-revision-guard")
        jsonout(run/"manifest.pilot.json",manifest)
        ac=torch.load(anch,map_location="cpu",weights_only=False);need(ac["identity"]==prev,"old-anchor-identity")
        new_anchor=cp/"old_anchors_formal.pt"
        save_torch_atomic(new_anchor,dict(identity=identity,rows=ac["rows"],error=ac["error"],
                                         prior_anchor_sha256=sha_file(anch)))
        manifest.update(identity=identity,pilot_identity=prev,anchor_file=new_anchor.name,
                        revision="terminal telemetry and conservative EndTurn boundary; no feature/training change",
                        pilot_manifest_sha256=sha_file(run/"manifest.pilot.json"))
    if "anchor_file" in manifest:anch=cp/manifest["anchor_file"]
    jsonout(mp,manifest)
    if not anch.exists():
        f=old_anchor_frames(cfg);need(len(f)>=128,"insufficient-old-anchors")
        xs,e=features(A,graph,f,True);save_torch_atomic(anch,dict(identity=identity,rows=xs,error=e))
    ax=torch.load(anch,map_location="cpu",weights_only=False);need(ax["identity"]==identity,"anchor-cache-key")
    anchors=ax["rows"];need(len(anchors)>=128,"anchors")
    def read_payload(item):return torch.load(cp/f'{item["ordinal"]:04d}.pt',map_location="cpu",weights_only=False)
    seen_keys={x["key"] for x in manifest["accepted"]};seen_roots={x["hash"] for x in manifest["accepted"]}
    cnt=collections.Counter(x["role"] for x in manifest["accepted"])
    cnt["high_hp"]=sum(x["hp"]>=10 and x["role"] in ("test","supplement") for x in manifest["accepted"])
    budget=cfg["budget"] if limit is None else min(cfg["budget"],limit)
    while manifest["status"]=="scanning":
        # Reserve the whole batch before launching; on interrupted scan its unused ordinals
        # remain spent, never duplicate old source games to get a better yield.
        st=max([r["end"] for r in manifest["reserved"]]+[0])
        quotas=all(cnt[k]>=cfg[k+"_target"] for k in ("train","validation","test","high_hp"))
        if quotas or st>=budget:break
        en=min(st+cfg["scan_chunk"],budget);tag=f"{st:04d}-{en:04d}"
        p=chunks/(tag+".jsonl")
        manifest["reserved"].append(dict(start=st,end=en,path=str(p.relative_to(run)),processed=False));jsonout(mp,manifest)
        t=time.monotonic()
        subprocess.run(["dotnet",str(dll),"--v10-v107-scan",str(p),str(st),str(en-st),str(cfg["seed"]),str(cfg["workers"])],cwd=ROOT,check=True)
        rows=sorted(loadlines(p),key=lambda r:r["ordinal"])
        need([x["ordinal"] for x in rows]==list(range(st,en)),"scan-missing-duplicate-ordinals")
        for slice0 in range(0,len(rows),8):
            batch=[];roles=[]
            for item in rows[slice0:slice0+8]:
                if item["status"]!="candidate":append(run/"rejects.jsonl",item);continue
                try:
                    validate_source(item)
                    need(item["sourceGameId"] not in oldkeys and item["sourceGameId"] not in seen_keys and item["rootHash"] not in seen_roots,"duplicate-or-old-root")
                except Exception as e:append(run/"rejects.jsonl",dict(ordinal=item["ordinal"],reason=str(e)));continue
                role="smoke" if not manifest["smoke_done"] else role_for(item,manifest["formal_start"],cnt,cfg)
                if role is None or (role=="smoke" and cnt["smoke"]+roles.count("smoke")>=cfg["smoke_target"]):
                    append(run/"rejects.jsonl",dict(ordinal=item["ordinal"],reason="predeclared-quota-filled"));continue
                if role!="smoke" and role!="supplement" and cnt[role]+roles.count(role)>=cfg[role+"_target"]:
                    append(run/"rejects.jsonl",dict(ordinal=item["ordinal"],reason="predeclared-quota-filled"));continue
                seen_keys.add(item["sourceGameId"]);seen_roots.add(item["rootHash"])
                batch.append(item);roles.append(role)
            if not batch:continue
            manifest["replay_attempts"]+=len(batch);jsonout(mp,manifest)
            for item,role,(payload,error) in zip(batch,roles,walkthrough(dll,batch)):
                if error:append(run/"rejects.jsonl",dict(ordinal=item["ordinal"],reason=error));continue
                entry=dict(ordinal=item["ordinal"],key=item["sourceGameId"],hash=item["rootHash"],role=role,hp=item["hp"],turn=item["turn"],first=item["first"])
                save_torch_atomic(cp/f'{item["ordinal"]:04d}.pt',payload);append(run/"candidates.jsonl",dict(**item,split=role,v10client_walk_killed=True))
                manifest["accepted"].append(entry);cnt[role]+=1;cnt["high_hp"]+=int(role in ("test","supplement") and item["hp"]>=10)
                jsonout(mp,manifest)
        manifest["reserved"][-1].update(processed=True,seconds=time.monotonic()-t);jsonout(mp,manifest)
        print("source scanned",en,"accepted",dict(cnt),flush=True)
        if not manifest["smoke_done"] and cnt["smoke"]>=cfg["smoke_target"]:
            smoke(A,graph,dll,run,[read_payload(x) for x in manifest["accepted"] if x["role"]=="smoke"],anchors,cfg)
            manifest.update(smoke_done=True,formal_start=en);jsonout(mp,manifest)
    # --scan-limit is a temporary pause, not a changed official budget.
    if limit is not None and max([r["end"] for r in manifest["reserved"]]+[0])<cfg["budget"] and not all(cnt[k]>=cfg[k+"_target"] for k in ("train","validation","test","high_hp")):
        print("paused at source reservation limit",dict(cnt),flush=True);return
    report=dict(status="INSUFFICIENT",counts=dict(cnt),scanned=sum(r["end"]-r["start"] for r in manifest["reserved"]),
                replay_attempts=manifest["replay_attempts"],smoke_done=manifest["smoke_done"],identity=identity)
    def finish():
        manifest["status"]="finished";jsonout(mp,manifest);jsonout(run/"report.json",report)
        (run/"report.md").write_text("# V10.7 Step 0 离线验收\n\n"+report["status"]+"\n\n"+json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+
         "\n\n复现：E:\\Tools\\Py\\python.exe -B -m tools.reshadow_v10.v107_step0 --run "+str(run)+" --dll "+str(dll)+"\n",encoding="utf-8")
    if not manifest["smoke_done"] or cnt["train"]==0 or cnt["validation"]==0:
        report["reason"]="insufficient new strict certified independent roots; no formal fit/eval";finish();return
    # Frozen features cached by exact source+checkpoint+rules+encoder+preprocessing identity.
    def cached(role):
        result=[]
        for a in manifest["accepted"]:
            if a["role"]!=role:continue
            p=cp/f'{a["ordinal"]:04d}.features.pt'
            if not p.exists():save_torch_atomic(p,dict(identity=identity,data=sha_file(cp/f'{a["ordinal"]:04d}.pt'),payload=cache_case(A,graph,read_payload(a),False)))
            b=torch.load(p,map_location="cpu",weights_only=False);need(b["identity"]==identity and b["data"]==sha_file(cp/f'{a["ordinal"]:04d}.pt'),"cache-mismatch")
            result.append(b["payload"])
        return result
    train=cached("train");val=cached("validation");vcase=[x["case"] for x in val]
    S=make_student(A);opt=torch.optim.AdamW(S.policy_head.parameters(),lr=cfg["lr"],weight_decay=cfg["weight_decay"])
    rng=random.Random(cfg["train_shuffle_seed"]);best=None;best_epoch=None;last=0;rpath=run/"resume.pt"
    va=eval_cases(dll,A,graph,vcase)
    if rpath.exists():
        r=torch.load(rpath,map_location="cpu",weights_only=False);need(r["identity"]==identity,"resume-fit-identity")
        S.policy_head.load_state_dict(r["head"]);opt.load_state_dict(r["optim"]);rng.setstate(r["rng"]);best=r["best"];best_epoch=r["best_epoch"];last=r["epoch"]
    for epoch in range(last+1,cfg["max_epochs"]+1):
        t=time.monotonic();rows=list(train);rng.shuffle(rows);ms=[]
        for i in range(0,len(rows),cfg["root_batch"]):ms.append(head_update(S,opt,rows[i:i+cfg["root_batch"]],rng.sample(anchors,cfg["anchor_batch"])))
        same_backbone(A,S)
        e=dict(epoch=epoch,seconds=time.monotonic()-t,metrics={k:float(np.mean([m[k] for m in ms])) for k in ms[0]},teacher=teacher_stats(S,train))
        if epoch in cfg["select_epochs"]:
            v=eval_cases(dll,S,graph,vcase);ks=independent_kl(S,val);stats=paired_summary(va,v,cfg["seed"])
            e.update(validation=stats,keep=ks)
            if ks["kl"] is not None and ks["kl"]<=cfg["kl_limit"] and stats["coverage"]>=cfg["min_coverage"]:
                score=stats["s"]/stats["n"]
                if best is None or score>best:
                    best=score;best_epoch=epoch
                    save_v106_checkpoint(run/"best.pt",S,dict(arm="v107",seed=cfg["train_shuffle_seed"],use_resource_adapter=False,epoch=epoch))
        append(run/"train_metrics.jsonl",e);save_torch_atomic(rpath,dict(identity=identity,head=S.policy_head.state_dict(),optim=opt.state_dict(),rng=rng.getstate(),best=best,best_epoch=best_epoch,epoch=epoch))
        print("epoch",epoch,e,flush=True)
    report["best_epoch"]=best_epoch
    if best_epoch is None:
        report["reason"]="no validation checkpoint within independent KL/coverage limits; test sealed";report["status"]="FAIL" if cnt["validation"]>=cfg["validation_target"] else "INSUFFICIENT";finish();return
    need(not (run/"test_opened.json").exists(),"test-already-opened; do not rerun primary")
    jsonout(run/"test_opened.json",dict(best_epoch=best_epoch,best_sha=sha_file(run/"best.pt")))
    S,_=load_v106_checkpoint(run/"best.pt",DEVICE);S.eval();same_backbone(A,S)
    natural=cached("test");supp=cached("supplement");cs=[x["case"] for x in natural+supp]
    if not cs:
        report["reason"]="no test roots";finish();return
    aa=eval_cases(dll,A,graph,cs);ss=eval_cases(dll,S,graph,cs)
    for c,a,s in zip(cs,aa,ss):append(run/"paired_eval.jsonl",dict(key=c["sourceGameId"],a=a,s=s,supplement=c in [x["case"] for x in supp]))
    nn=len(natural);primary=paired_summary(aa[:nn],ss[:nn],cfg["seed"])
    def group(hp):
        i=[i for i,c in enumerate(cs) if c["hp"]>=hp];return paired_summary([aa[j] for j in i],[ss[j] for j in i],cfg["seed"])
    high=group(10);very=group(16);keep=independent_kl(S,natural)
    report.update(primary=primary,high_hp=high,hp16=very,high_hp_supplement=len(supp),ordinary=keep,backbone_equal=True,teacher=teacher_stats(S,natural))
    sufficient=(primary["n"]>=128 and high["n"]>=32 and primary["coverage"]>=.95 and high["coverage"]>=.95 and keep["games"]>=64)
    passed=sufficient and primary["gain_pp"]>=15 and primary["ci"][0]>0 and high["gain_pp"]>=15 and keep["kl"]<=.05
    report["status"]="PASS" if passed else "FAIL" if sufficient else "INSUFFICIENT"
    finish()
def main():
    p=argparse.ArgumentParser();p.add_argument("--run",type=Path,required=True);p.add_argument("--dll",type=Path,required=True);p.add_argument("--scan-limit",type=int)
    a=p.parse_args()
    with audit_env():run_main(a.run.resolve(),a.dll.resolve(),a.scan_limit)
if __name__=="__main__":main()

