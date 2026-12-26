"""V10.7 Step 0.6. Source-grouped, cached-feature-only CE vs pairwise ranking.
No engines, new games, solver, backbone inference, old val/test feature reads, or deployment.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import time
from dataclasses import dataclass
import torch
import torch.nn.functional as F
from .v107_step0 import ROOT, DEVICE, sha_file, jsonout, append, loadlines, make_student, logits_head, kl, same_backbone, save_torch_atomic
from .v106_train_ppo import load_v106_checkpoint

S0=ROOT/"artifacts/v107_step0/cpu_seed1439010729"
D=ROOT/"artifacts/v107_step05"
CK=ROOT/"artifacts/v106_step1/s0/a/v106_a_seed20261223_final.pt"
CK_SHA="591e68ec6fe635d9791ce6feaa2279619323a633ea284bae12fd31e3fb2c26dc"
STAGES=("attack1","return","target","replay","attack2")
EXPECTED={"closed_no_cancel":79,"rescued":58,"same":181,"budget_unresolved":45,"chance_unresolved":17}
EXPECTED_FOLDS=[(16,16,4,6,17,39),(15,15,5,6,10,35),(15,15,3,6,9,34),(15,18,4,7,11,36),(15,15,3,7,11,37)]
DIGEST="1e5ea4df542f24faa383cabacd5b7641f670fffd957b89cb840f0b5083ada757"
class Blocked(Exception): pass
def need(ok,why):
    if not ok:raise Blocked(str(why))
def loadj(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def unique_map(xs,key):
    d={}
    for x in xs:
        k=key(x);need(k not in d,("duplicate",k));d[k]=x
    return d
def kind(e):
    v=e["result"]
    if v=="closed_no_cancel":return "task"
    if v=="rescued":return "alt"
    if v=="same":return "same"
    need(v in ("budget_unresolved","chance_unresolved"),("unknown result",v));return None
def strict(e):return e["result"]=="closed_no_cancel" and e["excluded_cancel"]==0
def correction(e,pick):
    need(e["result"]=="closed_no_cancel","not a task node")
    if pick==e["verified_options"][0]:return "corrected"
    if pick==e["no_win_without_cancel"][0]:return "old_wrong"
    return "unknown"
def alt_loss(z,W):
    return torch.logsumexp(z,0)-torch.logsumexp(z[list(W)],0)
def ranking_loss(z,p,n):
    return F.softplus(1.0+z[n]-z[p])
def mean_game(xs):
    groups=collections.defaultdict(list)
    for source,value in xs:groups[source].append(value)
    need(groups,"empty source set")
    return sum(sum(v)/len(v) for v in groups.values())/len(groups)
@dataclass
class Node:
    e:dict
    x:torch.Tensor
    a:torch.Tensor
    teacher:int
    base_pick:int
    step:str
    action:str
    context:dict
    @property
    def source(self):return self.e["source"]
    @property
    def width(self):return len(self.a)
    @property
    def W(self):return self.e["verified_options"]
    @property
    def n(self):return self.e["no_win_without_cancel"][0] if kind(self.e)=="task" else None

def eligible_map(c,payload):
    """Never index rows by absolute arIndex. Enforce unique full eligible path."""
    ar=c["ar"]
    eligible=[i for i in range(c["arT0"],len(ar)) if ar[i]["width"]>1]
    need(len(eligible)==len(payload["rows"])==len({ar[i]["hash"] for i in eligible}),("nonunique or incomplete eligible path",c["ordinal"]))
    result={}
    for i,(x,z,W,step,action) in zip(eligible,payload["rows"]):
        r=ar[i]
        need(step==r["step"] and action==r["action"]==c["moves"][r["nativeMove"]]["action"]
             and W=={r["pick"]} and z.shape==(r["width"],) and x.ndim==2 and len(x)==len(z)
             and x.dtype==torch.float32 and z.dtype==torch.float32 and not x.requires_grad
             and bool(torch.isfinite(x).all()) and bool(torch.isfinite(z).all()),("cache alignment",c["ordinal"],i))
        result[i]=(x,z,W,step,action)
    return result
def match_node(e,b,c,rowmap,csvrow):
    i=e["arIndex"];need(i in rowmap and b["arIndex"]==i and int(csvrow["arIndex"])==i,("absolute AR index",e))
    r=c["ar"][i];x,z,W,step,act=rowmap[i]
    p=b["teacher"];a=b["pick"]
    need(r["hash"]==e["frame"]==csvrow["frame"] and r["pick"]==p==int(csvrow["teacher"])
         and r["nativeMove"]==b["nativeIndex"]==int(csvrow["nativeIndex"])
         and a==int(z.argmax())==int(csvrow["pick"])
         and csvrow["teacher_action"]==act==r["action"] and 0<=p<len(z) and 0<=a<len(z),("branch/CSV/feature mismatch",e))
    rank=1+int((z>z[p]).sum());prob=float(z.softmax(0)[p])
    need(rank==b["rank"]==int(csvrow["rank"]) and abs(prob-b["prob"])<=1e-6 and abs(prob-float(csvrow["prob"]))<=1e-6,("teacher rank/probability mismatch",e))
    need(e["result"]==csvrow["result"] and e["excluded_cancel"]==int(csvrow["excluded_cancel"])
         and e["file"]==csvrow["file"] and e["line"]==int(csvrow["line"]),("receipt mismatch",e))
    v=e["verified_options"];n=e["no_win_without_cancel"]
    need(len(set(v))==len(v) and len(set(n))==len(n) and all(0<=k<len(z) for k in v+n)
         and p in v and not set(v)&set(n),("invalid legal supports",e))
    if kind(e)=="task":need(v==[p] and n==[a] and a!=p,("task pair",e))
    elif kind(e)=="alt":need(set(v)=={p,a} and a!=p and not n,("rescued pair",e))
    elif kind(e)=="same":need(v==[a]==[p] and not n,("same pair",e))
    else:need(v==[p] and not n and a!=p,("unresolved labelled negative",e))
    ctx={k:int(csvrow[k]) for k in ("turn","pp","board","hp","combo")}
    for k in ("teacher_cost","student_cost"):
        # A Target selection has no new card payment; original CSV deliberately
        # leaves both costs blank. This is audit metadata, never model input.
        need((csvrow[k]=="")== (e["stage"]=="target"),("unexpected missing/filled cost metadata",e,k))
        ctx[k]=None if csvrow[k]=="" else int(csvrow[k])
    ctx["a_first_options"]=csvrow["a_first_options"]
    return Node(e,x,z,p,a,step,act,ctx)
def check_anchor(pair):
    x,z=pair
    need(x.dtype==torch.float32 and z.dtype==torch.float32 and x.ndim==2 and z.ndim==1
         and len(x)==len(z)>1 and not x.requires_grad and torch.isfinite(x).all() and torch.isfinite(z).all(),"invalid anchor")

def ingest():
    # Only the three original structured evidence artifacts and train feature caches.
    dsum=loadj(D/"summary.json");need(dsum["n_sources"]==76 and dsum["n_decisions"]==380 and dsum["counts"]==EXPECTED,"source summary differs")
    inputs={"checkpoint":sha_file(CK),"step05_summary":sha_file(D/"summary.json"),"manifest":sha_file(S0/"manifest.json"),"cache":{}}
    need(inputs["checkpoint"]==CK_SHA,"wrong A checkpoint")
    for name in ("evidence.jsonl","branch_inputs.jsonl","nodes.csv","first.jsonl","rest.jsonl"):
        inputs[name]=sha_file(D/name)
        need(inputs[name]==dsum["checksums"][name],("checksum",name))
    m=loadj(S0/"manifest.json");train=unique_map((v for v in m["accepted"] if v["role"]=="train"),lambda v:v["ordinal"])
    need(len(train)==256 and len({r["key"] for r in train.values()})==256 and len({r["hash"] for r in train.values()})==256,"wrong train manifest")
    evidence=unique_map(loadlines(D/"evidence.jsonl"),lambda e:(e["ordinal"],e["stage"]))
    branches=unique_map(loadlines(D/"branch_inputs.jsonl"),lambda b:b["case"]["ordinal"])
    with (D/"nodes.csv").open(encoding="utf-8-sig",newline="") as f:
        tab=unique_map(csv.DictReader(f),lambda r:(int(r["ordinal"]),r["stage"]))
    need(len(branches)==76 and len(evidence)==len(tab)==380 and set(evidence)==set(tab),"missing/duplicate evidence")
    need(len({v["frame"] for v in evidence.values()})==380 and set(evidence)=={(i,s) for i in branches for s in STAGES},"node frame grid")
    logs={f:loadlines(D/f) for f in ("first.jsonl","rest.jsonl")}
    nodes=[];ordinary={};row_hash_owner={};cache_paths=[]
    for i,receipt in sorted(train.items()):
        p=S0/"cache"/f"{i:04d}.features.pt";need(p.is_file(),("missing cache",str(p)))
        inputs["cache"][p.name]=sha_file(p);cache_paths.append(str(p.relative_to(ROOT)))
        f=torch.load(p,map_location="cpu",weights_only=True)
        need(f["identity"]==m["identity"],("cache identity",i))
        payload=f["payload"];c=payload["case"]
        need(c["ordinal"]==i and c["sourceGameId"]==receipt["key"] and c["rootHash"]==receipt["hash"]
             and c["deterministicCertified"] and c["exactReplay"] and c["hiddenReplayWins"]==5,("source/root",i))
        if i not in branches:
            for a in payload["anchors"]:check_anchor(a)
            if payload["anchors"]:ordinary[receipt["key"]]=payload["anchors"]
            continue
        b=branches[i];bc=b["case"]
        need(bc["split"]=="train" and bc["v10client_walk_killed"] and
             c=={k:v for k,v in bc.items() if k not in ("split","v10client_walk_killed")},("branch source identity",i))
        rowmap=eligible_map(c,payload)
        for j in rowmap:
            h=c["ar"][j]["hash"]
            need(h not in row_hash_owner,("cross-source or repeated supervised frame",i,j,row_hash_owner.get(h)))
            row_hash_owner[h]=receipt["key"]
        bn=unique_map(b["nodes"],lambda r:r["stage"]);need(set(bn)==set(STAGES),("missing stages",i))
        for s in STAGES:
            e=evidence[i,s];cr=tab[i,s]
            need(e["source"]==cr["source"]==receipt["key"] and e["ordinal"]==i and e["stage"]==s,"source evidence")
            node=match_node(e,bn[s],c,rowmap,cr)
            e["rootHash"]=receipt["hash"]
            need(e["file"] in logs and 1<=e["line"]<=len(logs[e["file"]]),("bad evidence line",e))
            old=logs[e["file"]][e["line"]-1]
            status=old["status"]
            result=("chance_unresolved" if old["hidden"] else "closed_no_cancel") if status=="exhausted" else "budget_unresolved" if status=="budget" else status
            need(old["ordinal"]==i and old["sourceGameId"]==e["source"] and old["node"]==bn[s]
                 and result==e["result"] and old["cancels"]==e["excluded_cancel"] and not old["errors"] and not old["invalid"]
                 and (old["replays"]==5 if result=="rescued" else old["replays"]==0),("old witness mismatch",e))
            nodes.append(node)
    need(len(ordinary)<=180 and len(ordinary)>=128 and not ({x.source for x in nodes}&set(ordinary)),"ordinary source partition")
    need(len(nodes)==380 and len({x.source for x in nodes})==76 and collections.Counter(x.e["result"] for x in nodes)==EXPECTED,"node counts")
    need(sum(strict(x.e) for x in nodes)==19 and len({x.source for x in nodes if strict(x.e)})==13,"strict cohort")
    need({s:dict(collections.Counter(x.e["result"] for x in nodes if x.e["stage"]==s)) for s in STAGES}==dsum["per_stage"],"stage counts")
    af=S0/"cache"/m["anchor_file"];need(af.name=="old_anchors_formal.pt","incorrect formal anchor path")
    inputs["anchors"]=sha_file(af)
    old=torch.load(af,map_location="cpu",weights_only=True);need(old["identity"]==m["identity"],"old anchor identity")
    anchors=old["rows"];need(len(anchors)>=128,"anchor pool too short")
    for a in anchors:check_anchor(a)
    inputs["train_cache_read_count"]=len(cache_paths)
    inputs["allowed_cache_roles"]=["train","old_anchors_formal"]
    return nodes,ordinary,anchors,inputs,m["identity"]

def make_folds(nodes):
    groups=collections.defaultdict(list)
    for n in nodes:groups[n.source].append(n)
    def priority(source):
        ns=groups[source]
        return min(0 if strict(n.e) else 1 if kind(n.e)=="task" and n.e["stage"]=="return" else
                   2 if kind(n.e)=="task" else 3 if kind(n.e)=="alt" else 4 for n in ns)
    keys=sorted(groups,key=lambda s:(priority(s),hashlib.sha256(("10706|"+s).encode()).hexdigest(),s))
    fold={s:i%5 for i,s in enumerate(keys)}
    digest=hashlib.sha256(("\n".join(keys)+"\n").encode()).hexdigest()
    need(digest==DIGEST,("fold digest",digest))
    rows=[]
    for f in range(5):
        ns=[n for n in nodes if fold[n.source]==f]
        train=[n for n in nodes if fold[n.source]!=f]
        need(not ({n.source for n in ns}&{n.source for n in train}) and not ({n.e["frame"] for n in ns}&{n.e["frame"] for n in train}),"fold leakage")
        row=(len({n.source for n in ns}),sum(kind(n.e)=="task" for n in ns),sum(strict(n.e) for n in ns),
             sum(kind(n.e)=="task" and n.e["stage"]=="return" for n in ns),sum(kind(n.e)=="alt" for n in ns),sum(kind(n.e)=="same" for n in ns))
        need(row==EXPECTED_FOLDS[f],("fold counts",f,row))
        rows.append(dict(fold=f,games=row[0],task=row[1],strict=row[2],returned=row[3],rescued=row[4],same=row[5]))
    return dict(digest=digest,keys=keys,source_to_fold=fold,counts=rows)
def pack(nodes):
    ns=[n for n in nodes if kind(n.e) is not None]
    groups=collections.defaultdict(collections.Counter)
    for n in ns:groups[kind(n.e)][n.source]+=1
    ws=[1/(len(groups[kind(n.e)])*groups[kind(n.e)][n.source]) for n in ns]
    return ns,torch.cat([n.x for n in ns]),ws
def evaluate_head(model,pairs):
    if not pairs:return []
    z_all=[]
    # All x are existing FP32 legal-option features; no backbone call.
    with torch.no_grad():
        for i in range(0,len(pairs),128):
            group=pairs[i:i+128];z=logits_head(model,torch.cat([x for x,_ in group]))
            z_all.extend(z.split([len(a) for _,a in group]))
    need(len(z_all)==len(pairs) and all(torch.isfinite(z).all() for z in z_all),"nonfinite evaluation")
    return z_all
def prediction(z,n):
    p=n.teacher;pick=int(z.argmax());q=z.softmax(0)
    return dict(pick=pick,teacher_rank=1+int((z>z[p]).sum()),teacher_probability=float(q[p]),
                verified_probability=float(q[n.W].sum()),margin=None if n.n is None else float(z[p]-z[n.n]),
                teacher_logit=float(z[p]),negative_logit=None if n.n is None else float(z[n.n]),
                negative_rank=None if n.n is None else 1+int((z>z[n.n]).sum()),
                logits=z.tolist())
def predict(model,ns):
    zs=evaluate_head(model,[(n.x,n.a) for n in ns])
    return [dict(frame=n.e["frame"],source=n.source,**prediction(z,n)) for n,z in zip(ns,zs)]
def train_update(S,opt,arm,packed,anchors,anchor_indices):
    ns,x,weights=packed;ap=[anchors[i] for i in anchor_indices]
    z=logits_head(S,torch.cat([x]+[u for u,_ in ap]))
    need(torch.isfinite(z).all(),"nonfinite train logits")
    zz=z.split([n.width for n in ns]+[len(a) for _,a in ap])
    parts=collections.defaultdict(list)
    for n,s,w in zip(ns,zz,weights):
        k=kind(n.e)
        if k=="task":v=alt_loss(s,[n.teacher]) if arm=="CE" else ranking_loss(s,n.teacher,n.n)
        elif k=="alt":v=alt_loss(s,n.W)
        else:v=kl(n.a,s)
        parts[k].append(v*w)
    t=torch.stack(parts["task"]).sum()
    alt=torch.stack(parts["alt"]).sum() if parts["alt"] else t.new_zeros(())
    same=torch.stack(parts["same"]).sum() if parts["same"] else t.new_zeros(())
    early=torch.stack([kl(a,s) for (_,a),s in zip(ap,zz[len(ns):])]).mean()
    loss=t+.50*alt+.20*same+.20*early
    need(torch.isfinite(loss),"loss nonfinite")
    opt.zero_grad(set_to_none=True);loss.backward()
    norm=torch.nn.utils.clip_grad_norm_(S.policy_head.parameters(),1.0,error_if_nonfinite=True);opt.step()
    return dict(loss=float(loss.detach()),task=float(t.detach()),alt=float(alt.detach()),same=float(same.detach()),early=float(early.detach()),grad_norm=float(norm))
def optimizer(model):return torch.optim.AdamW(model.policy_head.parameters(),lr=1e-4,weight_decay=1e-4)

def metrics(rows,arm):
    closed=[r for r in rows if kind(r)=="task"];resc=[r for r in rows if kind(r)=="alt"];same=[r for r in rows if kind(r)=="same"];un=[r for r in rows if kind(r) is None]
    def corr(xs):
        c=collections.Counter(correction(r,r[arm]["pick"]) for r in xs)
        return dict(n=len(xs),corrected=c["corrected"],old_wrong=c["old_wrong"],unknown=c["unknown"],
                    pair_order_correct=sum(r[arm]["margin"]>0 for r in xs),
                    median_margin=float(torch.tensor([r[arm]["margin"] for r in xs]).quantile(.5)) if xs else None,
                    median_margin_change=float(torch.tensor([r[arm]["margin"]-r["A"]["margin"] for r in xs]).quantile(.5)) if xs else None,
                    median_teacher_rank=float(torch.tensor([float(r[arm]["teacher_rank"]) for r in xs]).quantile(.5)) if xs else None)
    hit=lambda r:r[arm]["pick"] in r["verified_options"]
    c=corr(closed); rh=sum(hit(r) for r in resc);sh=sum(hit(r) for r in same)
    scored=closed+resc+same;gs=mean_game([(r["source"],int(hit(r))) for r in scored])
    base=mean_game([(r["source"],int(r["A"]["pick"] in r["verified_options"])) for r in scored])
    repair={r["source"] for r in closed if hit(r)}
    damaged={r["source"] for r in resc+same if not hit(r)}
    return dict(task=c,strict=corr([r for r in closed if strict(r)]),conditional=corr([r for r in closed if not strict(r)]),
                stages={s:corr([r for r in closed if r["stage"]==s]) for s in STAGES},
                rescued=dict(n=len(resc),hit=rh,still_A=sum(r[arm]["pick"]==r["A"]["pick"] for r in resc),
                             teacher=sum(r[arm]["pick"]==r["teacher"] for r in resc),dropped=len(resc)-rh),
                same=dict(n=len(same),hit=sh,dropped=len(same)-sh),
                unresolved=dict(n=len(un),changed=sum(r[arm]["pick"]!=r["A"]["pick"] for r in un)),
                net=c["corrected"]-(len(resc)-rh)-(len(same)-sh),known_hits=c["corrected"]+rh+sh,
                source_equal_rate=gs,source_equal_delta=gs-base,source_count=len({r["source"] for r in scored}),
                repaired_without_known_loss=len(repair-damaged))
def meta_row(n,fold,predictions):
    r=dict(n.e,fold=fold,width=n.width,teacher=n.teacher,step=n.step,action=n.action,context=n.context,
           positive_slot=n.teacher,negative_slot=n.n,A=prediction(n.a,n))
    r.update(predictions)
    return r
def ordinary_metrics(S,ordinary):
    flat=[(source,pair) for source,ps in sorted(ordinary.items()) for pair in ps]
    z=evaluate_head(S,[pair for _,pair in flat])
    values=[];change=[]
    for (source,(_,a)),s in zip(flat,z):
        v=float(kl(a,s));need(torch.isfinite(torch.tensor(v)),"ordinary KL nonfinite")
        values.append((source,v));change.append((source,int(a.argmax()!=s.argmax())))
    return dict(games=len(ordinary),frames=len(flat),kl=mean_game(values),top1_change=mean_game(change),
                top1_change_micro=sum(x[1] for x in change)/len(change),sources=sorted(ordinary))
def check_reload(A,S,p):
    T=make_student(A);T.policy_head.load_state_dict(torch.load(p,map_location="cpu",weights_only=True)["head"],strict=True)
    for k,v in S.state_dict().items():need(torch.equal(v,T.state_dict()[k]),("checkpoint reload",k))
    same_backbone(A,T)

CONFIG_BASE=dict(format="reshadow-v107-step06/1",threads=4,device="cpu",dtype="float32",folds=5,updates=16,anchor_batch=128,
                 fold_seed_base=1070600,lr=1e-4,weight_decay=1e-4,clip=1.0,margin=1.0,keep_alt=.5,keep_same=.2,keep_early=.2,
                 smoke_steps=3,trainable=197377,gate=dict(corrected=12,strict=3,return_min=6,rescued=55,same=172,net=8,mean_kl=.05,max_kl=.10,
                 ordinary_games=128,relative_net=4),backbone_forward=0,new_games=0,solver_calls=0,resource_mode="off")
def certify_A(A,nodes,anchors):
    sample=[(n.x,n.a) for n in nodes[::23]]+anchors[::max(1,len(anchors)//8)][:8]
    with torch.no_grad():
        errors=[]
        for x,a in sample:
            z=logits_head(A,x);errors.append(float((z-a).abs().max()))
            need(z.argmax()==a.argmax() and errors[-1]<=1e-5,("cached A mismatch",errors[-1]))
    return dict(sample_frames=len(sample),max_abs=max(errors),argmax_equal=True)
def smoke(A,ns,anchors,table,run):
    p=run/"smoke.json"
    if p.exists():
        prior=loadj(p);need(prior["passed"] and sha_file(run/"smoke_head_check.pt")==prior["head_sha256"],"smoke receipt changed")
        return prior
    nodes=[n for n in ns if strict(n.e)]
    need(len(nodes)==15,"fold0 strict training count")
    torch.manual_seed(1070600);S=make_student(A);opt=optimizer(S);packed=pack(nodes)
    before=[r["margin"] for r in predict(S,nodes)];logs=[]
    for j in range(3):logs.append(train_update(S,opt,"R",packed,anchors,table[j]))
    after=[r["margin"] for r in predict(S,nodes)]
    before_mean=sum(before)/len(before);after_mean=sum(after)/len(after)
    need(after_mean>before_mean,"three smoke updates failed to improve known positive-negative gap")
    same_backbone(A,S)
    need(any(not torch.equal(p,A.state_dict()["policy_head."+k]) for k,p in S.policy_head.state_dict().items()),"no head change")
    hp=run/"smoke_head_check.pt";save_torch_atomic(hp,dict(head=S.policy_head.state_dict()))
    check_reload(A,S,hp)
    receipt=dict(passed=True,only_strict_training=True,fold_out=0,nodes=len(nodes),steps=3,before_gap=before_mean,after_gap=after_mean,
                 metrics=logs,head_sha256=sha_file(hp),backbone_equal=True,reload_equal=True,not_deployable=True)
    jsonout(p,receipt);return receipt

def run_fold(A,nodes,ordinary,anchors,folds,run,f,arm,table,identity):
    d=run/f"fold{f}_{arm}";d.mkdir(exist_ok=True)
    done=d/"receipt.json";weights=d/"head.pt";pred=d/"heldout.jsonl";log=d/"updates.jsonl"
    held=[n for n in nodes if folds["source_to_fold"][n.source]==f]
    train=[n for n in nodes if folds["source_to_fold"][n.source]!=f]
    tag=dict(fold=f,arm=arm,input_identity=identity,seed=1070600+f,updates=16)
    if done.exists():
        r=loadj(done)
        need(r["tag"]==tag and sha_file(weights)==r["head_sha256"] and sha_file(pred)==r["heldout_sha256"] and sha_file(log)==r["updates_sha256"],
             ("completed fold receipt mismatch",f,arm))
        print("reuse verified complete fold",f,arm,flush=True);return r
    # Resume only a fully committed unit. A partial log is quarantined; reinitialize
    # its unfinished unit exactly at A using the fixed original seed and table.
    for p in (weights,pred,log):
        if p.exists():
            q=p.with_name(p.name+f".incomplete-{time.time_ns()}")
            os.replace(p,q)
    torch.manual_seed(1070600+f);S=make_student(A);opt=optimizer(S);packed=pack(train)
    t0=time.monotonic()
    same_backbone(A,S)
    for step,indices in enumerate(table,1):
        result=train_update(S,opt,arm,packed,anchors,indices)
        append(log,dict(step=step,**result))
    need(len(table)==16,"wrong update count")
    same_backbone(A,S)
    need(any(not torch.equal(p,A.state_dict()["policy_head."+k]) for k,p in S.policy_head.state_dict().items()),("head unchanged",f,arm))
    save_torch_atomic(weights,dict(head=S.policy_head.state_dict(),optimizer=opt.state_dict(),meta=tag))
    check_reload(A,S,weights)
    heldpred=predict(S,held);need(len(heldpred)==len(held) and len({x["frame"] for x in heldpred})==len(held),"heldout duplicates")
    with pred.open("x",encoding="utf-8") as out:
        for rec in heldpred:out.write(json.dumps(rec,allow_nan=False)+"\n")
    # In-fold behavior is diagnostic only. It never selects the final step/fold.
    fitpred=predict(S,train)
    fit=metrics([meta_row(n,f,{arm:{k:v for k,v in x.items() if k not in ("frame","source")}}) for n,x in zip(train,fitpred)],arm)
    heldstats=metrics([meta_row(n,f,{arm:{k:v for k,v in x.items() if k not in ("frame","source")}}) for n,x in zip(held,heldpred)],arm)
    ordinary_stats=ordinary_metrics(S,ordinary)
    receipt=dict(tag=tag,head_sha256=sha_file(weights),heldout_sha256=sha_file(pred),updates_sha256=sha_file(log),heldout=len(held),fit=fit,heldout_stats=heldstats,
                 ordinary=ordinary_stats,backbone_equal=True,only_policy_head=True,reload_equal=True,seconds=time.monotonic()-t0)
    jsonout(done,receipt)
    print("complete",f,arm,"fit",fit["task"]["corrected"],"/",fit["task"]["n"],"heldout",heldstats["task"]["corrected"],"/",heldstats["task"]["n"],
          "held net",heldstats["net"],"KL",ordinary_stats["kl"],flush=True)
    return receipt
def passes(m,ordinary,engineering,cfg):
    g=cfg["gate"]
    return dict(corrected=m["task"]["corrected"]>=g["corrected"],strict=m["strict"]["corrected"]>=g["strict"],
                return_stage=m["stages"]["return"]["corrected"]>=g["return_min"],
                rescued=m["rescued"]["hit"]>=g["rescued"],same=m["same"]["hit"]>=g["same"],
                net=m["net"]>=g["net"],source_equal=m["source_equal_delta"]>0,
                ordinary_avg=ordinary["kl_mean"]<=g["mean_kl"],ordinary_fold=ordinary["kl_max"]<=g["max_kl"],
                ordinary_count=ordinary["unique_games"]>=g["ordinary_games"],engineering=engineering)
def decision(stats,cfg):
    ce=all(stats["CE"]["gates"].values());r=all(stats["R"]["gates"].values())
    if ce and not r:return "ADVANCE_CE"
    if r and not ce:return "ADVANCE_R"
    if not r and not ce:return "STOP"
    for u,v in (("R","CE"),("CE","R")):
        if stats[u]["net"]-stats[v]["net"]>=cfg["gate"]["relative_net"] and stats[u]["source_equal_rate"]>stats[v]["source_equal_rate"]:
            return "ADVANCE_"+u
    return "TIE"
def example(rows,predicate):
    cand=[r for r in rows if predicate(r)]
    if not cand:return None
    r=sorted(cand,key=lambda r:(r["stage"]!="return",not strict(r),r["ordinal"],r["stage"]))[0]
    return {k:r[k] for k in ("source","fold","ordinal","stage","result","excluded_cancel","width","teacher","positive_slot","negative_slot","context","A","CE","R")}
def summarize(run):
    cfg=loadj(run/"config.json");folds=loadj(run/"folds.json");rows=loadlines(run/"oof.jsonl")
    need(len(rows)==380 and len({r["frame"] for r in rows})==380 and len({r["source"] for r in rows})==76,"OOF coverage")
    need(all(r["fold"]==folds["source_to_fold"][r["source"]] and all(k in r for k in ("A","CE","R")) for r in rows),"OOF fold provenance")
    need(collections.Counter(r["result"] for r in rows)==EXPECTED,"OOF class distribution")
    stats={arm:metrics(rows,arm) for arm in ("A","CE","R")};ordinary_ref=None
    for arm in ("CE","R"):
        receipts=[loadj(run/f"fold{f}_{arm}"/"receipt.json") for f in range(5)]
        need(sum(r["heldout"] for r in receipts)==380 and all(r["backbone_equal"] and r["only_policy_head"] and r["reload_equal"] for r in receipts),"engineering fold proof")
        for f,r in enumerate(receipts):
            d=run/f"fold{f}_{arm}"
            need(sha_file(d/"head.pt")==r["head_sha256"] and sha_file(d/"heldout.jsonl")==r["heldout_sha256"] and sha_file(d/"updates.jsonl")==r["updates_sha256"],"fold receipt file mismatch")
            pp=unique_map(loadlines(d/"heldout.jsonl"),lambda e:e["frame"])
            rr=[v for v in rows if v["fold"]==f]
            need(set(pp)=={v["frame"] for v in rr} and all(pp[v["frame"]]["source"]==v["source"] and
                 {k:x for k,x in pp[v["frame"]].items() if k not in ("source","frame")}==v[arm] for v in rr),"OOF predictions not from fold receipt")
        os=[r["ordinary"] for r in receipts];sr=os[0]["sources"]
        need(all(o["sources"]==sr and o["frames"]==os[0]["frames"] for o in os) and not set(sr)&{r["source"] for r in rows},"ordinary leakage/count")
        if ordinary_ref is None:ordinary_ref=sr
        need(ordinary_ref==sr,"ordinary arm mismatch")
        o=dict(unique_games=len(sr),frames_per_model=os[0]["frames"],folds=[{k:v for k,v in x.items() if k!="sources"} for x in os],
               kl_mean=sum(x["kl"] for x in os)/5,kl_max=max(x["kl"] for x in os),
               top1_mean=sum(x["top1_change"] for x in os)/5)
        stats[arm].update(ordinary=o,fit_folds=[r["fit"] for r in receipts],seconds=sum(r["seconds"] for r in receipts),
                          fold_metrics=[metrics([v for v in rows if v["fold"]==f],arm) for f in range(5)])
        stats[arm]["gates"]=passes(stats[arm],o,True,cfg)
    stats["A"]["ordinary"]=dict(unique_games=len(ordinary_ref),frames_per_model=stats["CE"]["ordinary"]["frames_per_model"],kl_mean=0.,kl_max=0.,top1_mean=0.)
    stats["A"]["fold_metrics"]=[metrics([v for v in rows if v["fold"]==f],"A") for f in range(5)]
    need(stats["A"]["task"]["old_wrong"]==79 and stats["A"]["rescued"]["hit"]==58 and stats["A"]["same"]["hit"]==181,"A selection baseline")
    examples={arm:dict(corrected=example(rows,lambda r:kind(r)=="task" and correction(r,r[arm]["pick"])=="corrected"),
                       counterexample=example(rows,lambda r:(kind(r)=="task" and correction(r,r[arm]["pick"])=="unknown")
                                              or (kind(r) in ("alt","same") and r[arm]["pick"] not in r["verified_options"]))) for arm in ("CE","R")}
    summary=dict(status=decision(stats,cfg),nodes=380,sources=76,strict=19,conditional=60,unresolved=62,fold_digest=folds["digest"],
                 oof_sha256=sha_file(run/"oof.jsonl"),config_sha256=sha_file(run/"config.json"),arms=stats,examples=examples,
                 contrasts={"R_minus_CE_net":stats["R"]["net"]-stats["CE"]["net"],
                            "R_minus_CE_source_equal_pp":100*(stats["R"]["source_equal_rate"]-stats["CE"]["source_equal_rate"])},
                 formal_updates=160,smoke=loadj(run/"smoke.json"),input_check=loadj(run/"input_check.json"))
    jsonout(run/"summary.json",summary)
    report(run,summary)
    print("FINAL",summary["status"],{arm:dict(corrected=stats[arm]["task"]["corrected"],net=stats[arm]["net"],gates=stats[arm].get("gates")) for arm in stats},flush=True)
    return summary
def report(run,s):
    st=s["arms"]
    lines=[f"# ReShadow V10.7 Step 0.6：{s['status']}","",
      "仅为原 Step0 训练侧76局的五折折外局部排序筛选。未测自主接管、完整回手连段、OTK率或整局胜率；不部署任何折权重。","",
      "| 指标 | A | CE | R |","|---|---:|---:|---:|"]
    for label,get in [
        ("已知纠正 / 79",lambda m:f"{m['task']['corrected']}/79"),
        ("旧错保留 / 79",lambda m:f"{m['task']['old_wrong']}/79"),
        ("未知去向 / 79",lambda m:f"{m['task']['unknown']}/79"),
        ("仅 p 排过 n / 79",lambda m:f"{m['task']['pair_order_correct']}/79"),
        ("中位 p-n 差（logit）",lambda m:f"{m['task']['median_margin']:.3f}"),
        ("中位差值变化",lambda m:f"{m['task']['median_margin_change']:+.3f}"),
        ("教师中位排名",lambda m:f"{m['task']['median_teacher_rank']:.1f}"),
        ("严格纠正 / 19",lambda m:f"{m['strict']['corrected']}/19"),
        ("条件纠正 / 60",lambda m:f"{m['conditional']['corrected']}/60"),
        ("发动回手纠正 / 32",lambda m:f"{m['stages']['return']['corrected']}/32"),
        ("rescued 保持任一已知赢法 / 58",lambda m:f"{m['rescued']['hit']}/58"),
        ("rescued 仍选 A / 58",lambda m:f"{m['rescued']['still_A']}/58"),
        ("rescued 改选教师 / 58",lambda m:f"{m['rescued']['teacher']}/58"),
        ("same 保持 / 181",lambda m:f"{m['same']['hit']}/181"),
        ("未决首选改变 / 62",lambda m:f"{m['unresolved']['changed']}/62"),
        ("净新增已知命中",lambda m:str(m["net"])),
        ("已知集合命中 / 318",lambda m:f"{m['known_hits']}/318"),
        ("来源等权命中率",lambda m:f"{m['source_equal_rate']*100:.2f}%"),
        ("至少一处真纠正且无已知损伤的局",lambda m:str(m["repaired_without_known_loss"])),
        ("普通局面 KL 平均 / 最大 nat",lambda m:f"{m['ordinary']['kl_mean']:.5f} / {m['ordinary']['kl_max']:.5f}"),
        ("普通局面 Top1 改变率（来源均值）",lambda m:f"{m['ordinary']['top1_mean']*100:.2f}%")]:
        lines.append("| "+label+" | "+" | ".join(get(st[a]) for a in ("A","CE","R"))+" |")
    lines+=["","19严格点为全树没出现撤销选项；其它60点仅在承诺不撤销条件下为负例。未决62点不进入任何任务/保护项。掉出已知赢家集合只代表未知，不能叫作输局。",
            "","## 分阶段（各阶段在79点中的子集）","| 阶段 | n | CE纠正/旧错/未知 | R纠正/旧错/未知 |","|---|---:|---:|---:|"]
    for stage in STAGES:
        ce=st["CE"]["stages"][stage];r=st["R"]["stages"][stage]
        lines.append(f"| {stage} | {ce['n']} | {ce['corrected']}/{ce['old_wrong']}/{ce['unknown']} | {r['corrected']}/{r['old_wrong']}/{r['unknown']} |")
    lines+=["","## 五折与保护门","| 折 | CE净增 / 来源增量pp / KL | R净增 / 来源增量pp / KL |","|---|---:|---:|"]
    for f in range(5):
        def fields(a):
            m=st[a]["fold_metrics"][f]
            return f"{m['net']:+d} / {100*m['source_equal_delta']:+.2f} / {st[a]['ordinary']['folds'][f]['kl']:.5f}"
        lines.append(f"| {f} | {fields('CE')} | {fields('R')} |")
    lines.append(f"\n普通运营校验：同一批{st['CE']['ordinary']['unique_games']}独立来源、每模型{st['CE']['ordinary']['frames_per_model']}帧；五个头分别打分，不冒充5倍独立来源。")
    for a in ("CE","R"):
        fail=[g for g,ok in st[a]["gates"].items() if not ok]
        fit=st[a]["fit_folds"]
        n=sum(f["task"]["n"] for f in fit);c=sum(f["task"]["corrected"] for f in fit)
        lines.append(f"- {a} 未达门：{', '.join(fail) if fail else '无'}。折内纠正 {c}/{n}（重复拟合来源，不能当独立样本），折外 {st[a]['task']['corrected']}/79。")
        for label,e in s["examples"][a].items():
            if e is None:lines.append(f"- {a} {label}：没有符合类别的已记录实例。");continue
            neg="无" if e["negative_slot"] is None else str(e["negative_slot"])
            lines.append(f"- {a} {label}：来源 {e['source']}，折{e['fold']} / {e['stage']} / {e['result']} / excluded_cancel={e['excluded_cancel']}，"
                         f"合法{e['width']}项，教师slot={e['positive_slot']}、已证负slot={neg}；A→{a}首选{e['A']['pick']}→{e[a]['pick']}，教师排名{e['A']['teacher_rank']}→{e[a]['teacher_rank']}。")
    lines += ["","## 判决和下一步"]
    if s["status"]=="STOP":lines.append("两臂均未通过预先固定的联合门槛。停止本配方，保留原 Arm A；即使 p>n 的局部排序改善也不等于全菜单首选落在已知赢法。请以纠正/未知去向/保持损失与独立KL为依据，不把本轮筛选当作主干容量结论。")
    elif s["status"]=="TIE":lines.append("两臂均达到门槛但相对优势不足，不能声称排序损失更好。保留两臂，仅在另行批准后做严格独立自主验证。")
    else:lines.append(f"仅建议按预定判据优先选{s['status'].replace('ADVANCE_','')}进行后续独立验证；本轮停止，保留原 Arm A，不部署任一折权重或宣称自主斩杀改进。")
    lines += ["","## 审计与复现",
              f"- {s['sources']}个来源/380唯一节点；五折digest {s['fold_digest']}。",
              f"- 输入SHA已核验；缓存头输出对照误差{s['input_check']['cache_equivalence']['max_abs']:.3g}，argmax一致；严格点冒烟前后平均gap {s['smoke']['before_gap']:.4f}→{s['smoke']['after_gap']:.4f}。",
              "- 两臂共享折内数据/16步预算/全部锚点抽样；160正式更新，每折从原始A重新开始，仅197,377个策略头参数可训练；全部主干逐张量不变、权重严格重载。",
              "- CPU FP32，4 Torch线程。发动引擎、求解、全局对局、模型主干前向、GPU、云、PPO次数均为0。仅打开训练角色的256个features缓存及原训练锚点。旧验证/测试保持封存。",
              f"- 再生汇总（不拟合）：E:\\Tools\\Py\\python.exe -B -m tools.reshadow_v10.v107_step06 --run {run} --summarize-only",
              f"- 原始运行：E:\\Tools\\Py\\python.exe -B -m tools.reshadow_v10.v107_step06 --run {run}",
              "- 逐节点折外预测 oof.jsonl、逐折 head.pt/receipt.json/updates.jsonl、config.json/folds.json、input_check.json、summary.json。"]
    (run/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
def main_run(run):
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    need(not torch.cuda.is_available() and torch.__version__.startswith("2.7.0+cpu"),"not original CPU environment")
    nodes,ordinary,anchors,hashes,identity=ingest()
    folds=make_folds(nodes)
    A,ck=load_v106_checkpoint(CK,DEVICE);A.eval();A.requires_grad_(False)
    need(ck["meta"]["arm"]=="a" and ck["meta"]["seed"]==20261223 and not A.use_resource_adapter and
         not ck.get("v106_cfg",{}).get("use_resource_adapter",True),"wrong original A config")
    need(sum(p.numel() for p in A.policy_head.parameters())==197377 and all(torch.isfinite(p).all() for p in A.parameters()),"invalid checkpoint")
    cache_check=certify_A(A,nodes,anchors)
    tables={}
    for f in range(5):
        rng=random.Random(1070600+f)
        tables[str(f)]=[rng.sample(range(len(anchors)),128) for _ in range(16)]
    cfg=dict(CONFIG_BASE,torch=str(torch.__version__),checkpoint_hash=hashes["checkpoint"],source_identity=identity,
             code_sha=sha_file(Path(__file__)),anchor_pool=len(anchors),anchor_indices=tables)
    receipt=dict(input_hashes=hashes,source_identity=identity,cache_equivalence=cache_check,
                 train_cache_files=256,ordinary_available=len(ordinary),ordinary_frames=sum(len(x) for x in ordinary.values()),
                 cohort_sources=76,frames=380,fold_digest=folds["digest"])
    for name,v in (("config.json",cfg),("folds.json",folds),("input_check.json",receipt)):
        p=run/name
        if p.exists():need(loadj(p)==v,("fixed artifact changed",name))
        else:jsonout(p,v)
    print("INPUT PASS",receipt["ordinary_available"],"ordinary games",receipt["ordinary_frames"],"frames",
          "A cache delta",cache_check["max_abs"],"folds",folds["counts"],flush=True)
    print("SMOKE",smoke(A,[n for n in nodes if folds["source_to_fold"][n.source]!=0],anchors,tables["0"],run),flush=True)
    tag=sha_file(run/"input_check.json")
    for f in range(5):
        for arm in ("CE","R"):
            run_fold(A,nodes,ordinary,anchors,folds,run,f,arm,tables[str(f)],tag)
    arms={}
    for arm in ("CE","R"):
        allpred=[]
        for f in range(5):
            allpred+=loadlines(run/f"fold{f}_{arm}"/"heldout.jsonl")
        arms[arm]=unique_map(allpred,lambda e:e["frame"])
        need(set(arms[arm])=={n.e["frame"] for n in nodes},"fold prediction coverage")
    out=[]
    for n in nodes:
        preds={a:{k:v for k,v in arms[a][n.e["frame"]].items() if k not in ("frame","source")} for a in ("CE","R")}
        need(all(arms[a][n.e["frame"]]["source"]==n.source for a in preds),"OOF source mismatch")
        out.append(meta_row(n,folds["source_to_fold"][n.source],preds))
    p=run/"oof.jsonl"
    if p.exists():need(loadlines(p)==out,"prior OOF differs")
    else:
        tmp=p.with_suffix(".tmp")
        with tmp.open("w",encoding="utf-8") as f:
            for e in out:f.write(json.dumps(e,allow_nan=False)+"\n")
        os.replace(tmp,p)
    summarize(run)
def main():
    p=argparse.ArgumentParser();p.add_argument("--run",required=True,type=Path);p.add_argument("--summarize-only",action="store_true");a=p.parse_args()
    run=a.run.resolve();need(run.parent==ROOT/"artifacts/v107_step06","new Step06-only output location")
    run.mkdir(parents=True,exist_ok=True)
    try:
        if a.summarize_only:summarize(run)
        else:main_run(run)
    except Exception as e:
        j=dict(status="BLOCKED",exception=type(e).__name__,reason=str(e),time=time.time())
        jsonout(run/"blocked.json",j)
        (run/"report.md").write_text("# ReShadow V10.7 Step 0.6：BLOCKED\n\n"+str(e)+"\n保留既有审核与完成折，不改种子/删样本。\n",encoding="utf-8")
        raise
if __name__=="__main__":main()

