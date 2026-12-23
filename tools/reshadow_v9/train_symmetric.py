"""V9 symmetric outcome feedback. Uses sealed TRAIN corpora only.

Actual trajectories calibrate WDL. A paired terminal route comparison may
teach a whole conditional continuation; short search values are never labels.
An explicit neutral actor KL is independent from new WDL. No auto promotion.
"""
import argparse
from collections import Counter,defaultdict
from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path
import random

import numpy as np
import torch
import torch.nn.functional as F

from . import resource_guard
from .bridge_fit import ROSTER,graph_for,sha
from .episode_bank import frames
from .episode_course import WEIGHTS,origin
from .paired_evidence import weights_sha256
from .plan_feedback import RouteOutcome,matched_routes,masked_logp
from .plan_input import PublicPlan,from_frozen_actor
from .train_v9 import _commit_generation,_save_json,_build_adaptive_batches,load_checkpoint
from .wave_client import collate_samples_to_batch

SCHEMA="symmetric-plan-update/1"
@dataclass
class Datum:
    frame:object
    cue:np.ndarray
    game:str
    target:tuple[float,float,float]
    selected:int
    priority:float
    weight:float
    anchor:float
    soft:np.ndarray|None=None
    teach:float=0.

@dataclass
class Quote:
    left:Datum
    right:Datum
    delta:float

def _read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def fold(opening):
    return hashlib.sha256((SCHEMA+":"+opening).encode()).digest()[0]%7==0

def _wdl(s):
    if s not in (0.,.5,1.):raise ValueError("not a terminal label")
    return tuple(float(s==x)for x in (0.,.5,1.))

def _cue(f):
    b=f.read(256)
    if len(b)!=256:raise ValueError("truncated public condition")
    x=np.frombuffer(b,dtype="<f4").reshape(4,16).copy()
    k=x[:,:5]
    if (not np.isfinite(x).all() or (np.abs(x)>1).any() or (k.sum(-1)>1).any() or
        ((k!=0)&(k!=1)).any() or (x[~k.any(-1)]!=0).any()):
        raise ValueError("bad observable option condition")
    return x

def _paired_data(directory,check,phys,receipt):
    path=directory/"routes"
    if not path.exists():return {},{},Counter()
    arr=_read(path/"matched.json")
    routes={};roots={};stats=Counter()
    by_id=lambda p,u:phys[p,u]
    identity=receipt["weights"]+"/precaptured-route-rollout/1"
    for x in arr:
        p,u=x["parent"],x["seat"]
        opening=by_id(p,u)["opening"]
        k=(u,int(x["root_frame"]))
        c=x["trials"]
        if len(c)!=2 or x.get("portfolio"):raise ValueError("third-deal audit must not enter the current learner")
        specs=[RouteOutcome(x["public_root"],identity,(identity,identity),"train",
                            tuple((str(j),z[a]["score"])for j,z in enumerate(c)))for a in range(2)]
        label=matched_routes(*specs)
        if label!=x["matched"] and (label is None or x["matched"]!=json.loads(json.dumps(label))):
            raise ValueError("matched distribution changed")
        stats["all"]+=1
        if label is None:continue
        h=fold(opening)
        stats["fold" if h else "train"]+=1
        stats["held_direction" if h else "train_direction"]+=bool(label["direction"])
        if k in roots:raise ValueError("same physical fork repeated")
        roots[k]=(x,opening,label)
        # Two worlds genuinely played. The losing path still teaches value,
        # but current behavior is never punished by a cutoff or a leaf score.
        for v,z in enumerate(c):
            for side,a in enumerate(z):
                if a["score"] is None:continue
                steps=a["execution"]
                for fi,q in steps:
                    if fi in routes:raise ValueError("route action duplicated")
                    routes[fi]=(x["index"],opening,_wdl(a["score"]),q,
                        abs(label["delta"]) if label["direction"]==(1 if side else -1) and a["score"]>=.5 else 0.,
                        1./max(1,len(steps)))
    return roots,routes,stats

def load_corpus(job,*,distill=False):
    d=job/"corpus"
    cert=_read(d/"corpus.json");rec=_read(job/"receipt.json")
    p=_read(d/"wave"/"protocol.json")
    if (cert["training_run"] or rec["parent"]!=WEIGHTS or not cert["both_seats_same_model"]or
        not cert["real_terminal_wdl"]or p["split"]!="train"or p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or
        not p["runtime_symmetric"]or p.get("backplay_observer_trial",False)or cert["sha"]!=rec["sha"]):
        raise ValueError("refuse non-training/one-sided/incomplete corpus")
    for k,h in cert["sha"].items():
        f=d/k
        if f.resolve()!=f or not f.is_relative_to(d) or sha(f)!=h:
            raise ValueError("causal source changed")
    games=_read(d/"episodes.json");phys={(x["parent"],x["seat"]):x for x in games}
    if len(phys)!=len(games) or len(phys)!=2*cert["physical_games"]:
        raise ValueError("physical parent missing")
    teachers={}
    if distill:
        from .scale_policy_targets import parse,proof
        wave=_read(d/"wave/wave_accounting.json")
        seen=set()
        for watch in wave["runtime_search"]:
            pp,seat=watch["parent"],watch["seat"]
            if (pp,seat)in seen or (pp,seat)not in phys or watch["calls"]!=len(watch["decisions"]):
                raise ValueError("teacher/real side association broken")
            seen.add((pp,seat))
            game=phys[pp,seat]
            if game["score"]is None:continue
            for q in watch["decisions"]:
                k=q["menu"]
                if not 0<=k<len(game["steps"]):raise ValueError("unbound measured comparison")
                index,acted=game["steps"][k]
                if (seat,index)in teachers or q["pick"]!=acted:raise ValueError("search did not execute this choice")
                teachers[seat,index]=q
        if seen!=set(phys):raise ValueError("teacher omitted an actor")
    counts=defaultdict(int);maps=({},{});taken=defaultdict(set)
    for (j,u),x in phys.items():
        twin=phys[j,1-u]
        vals=(x["score"],twin["score"])
        if (x["opening"]!=twin["opening"] or (vals!=(None,None) and (
             None in vals or any(y not in (0,.5,1)for y in vals)or sum(vals)!=1.))):
            raise ValueError("not two perspectives of one actual outcome")
        if x["score"] is None:continue
        win=_wdl(x["score"])
        for f,pick in x["steps"]:
            if f in maps[u]:raise ValueError("frame reused across real games")
            maps[u][f]=(x,win,pick)
    roots,routes,stats=_paired_data(d,cert,phys,rec)
    natural=[];quotes=[];suffix=[]
    for u in (0,1):
        dr=d/f"seat-{u}"
        with gzip.open(dr/"public-plan.gz","rb")as h:
            if h.read(13)!=b"V9PUBLICPLAN1":raise ValueError("bad archive")
            for f in frames(dr/"episodes.v9.gz"):
                cue=_cue(h)
                row=maps[u].pop(f.step,None)
                if row is not None:
                    gg,w,pick=row;opening=gg["opening"]
                    if f.parent_id!=gg["parent"] or not 0<=pick<len(f.legal):
                        raise ValueError("real target outside menu")
                    q=teachers.pop((u,f.step),None)
                    s=None
                    if distill:
                        if q is not None:
                            stats["short_measured"]+=1;s=parse(f.old_logits,q,pick)
                            stats["short_support"]+=s is not None
                        if f.proof:
                            if q is not None:raise ValueError("same decision has two inconsistent sources")
                            s=proof(f.old_logits,f.b,pick)
                            stats["verified_support"]+=s is not None
                        if s is not None:stats["teacher_improved_menus"]+=1
                    # Keep all actual improvements, observed plans, and a
                    # deterministic skeleton of regular public no-plan frames.
                    if s is not None or cue.any() or f.turn==0 or (f.step+f.parent_id+u)%3==0:
                        counts[u,opening]+=1
                        obj=Datum(f,cue,opening,w,pick,0.,1.,not bool(cue.any())and s is None)
                        if s is not None:obj.soft,obj.teach=s
                        natural.append((u,obj))
                if (u,f.step) in roots:
                    z,o,lab=roots.pop((u,f.step))
                    cue_z=np.asarray(z["cues"],dtype=np.float32).reshape(2,4,16)
                    direction=lab["direction"];mag=abs(lab["delta"])
                    left=Datum(f,cue_z[0],o,lab["left"],z["original"],mag if direction==-1 else 0.,1.,0.)
                    right=Datum(f,cue_z[1],o,lab["right"],z["alternative"],mag if direction==1 else 0.,1.,0.)
                    quotes.append(Quote(left,right,lab["delta"]))
            if h.read(1) or maps[u]:raise ValueError("episode and plan records do not align")
    if roots or teachers:raise ValueError("plan-conditioned or search root tensor missing")
    if routes:
        dr=d/"routes"
        with gzip.open(dr/"public-plan.gz","rb")as h:
            if h.read(13)!=b"V9PUBLICPLAN1":raise ValueError("bad hypothetical case archive")
            for f in frames(dr/"episodes.v9.gz"):
                cue=_cue(h)
                r=routes.pop(f.step,None)
                if r is None:continue
                j,o,w,pick,pr,c=r
                if f.parent_id!=j or not 0<=pick<len(f.legal):
                    raise ValueError("unexecutable conditional action")
                suffix.append(Datum(f,cue,o,w,pick,pr,c,0.))
            if h.read(1):raise ValueError("extra conditions")
        if routes:raise ValueError("actual suffix tensor missing")
    for u,a in natural:a.weight=.5/counts[u,a.game]
    return [a for _,a in natural],quotes,suffix,d/"wave",stats,set(x["opening"]for x in games)

def _apply(model,graph,rows,device,condition=True):
    b=collate_samples_to_batch([x.frame for x in rows],device,model.spec)
    cues=torch.from_numpy(np.stack([x.cue for x in rows])).to(device)
    if not condition:cues=torch.zeros_like(cues)
    pp=PublicPlan(cues,cues[...,:5].any(-1),torch.full(cues.shape[:2],-1,dtype=torch.long,device=device))
    o=model(graph,b,public_plan=pp,use_rule_cache=not model.training)
    return b,o

def _wmean(x,w):return (x*w).sum()/w.sum().clamp_min(1e-8)

def terms(model,g,rows,device,condition=True,baseline=None):
    b,z=_apply(model,g,rows,device,condition)
    a=masked_logp(z["logits"],b.legal_valid)
    w=torch.tensor([r.weight for r in rows],dtype=torch.float32,device=device)
    raw=torch.full_like(a,-1e4)
    for j,r in enumerate(rows):
        v=torch.as_tensor(r.frame.old_logits,device=device);raw[j,:v.numel()]=v
    anchor=torch.tensor([r.anchor for r in rows],dtype=torch.float32,device=device)
    old=masked_logp(raw,b.legal_valid)
    kl=_wmean(((old-a)*old.exp()).masked_fill(~b.legal_valid,0.).sum(-1),w*anchor)
    Y=torch.tensor([r.target for r in rows],dtype=torch.float32,device=device)
    pick=torch.tensor([r.selected for r in rows],dtype=torch.long,device=device)
    st=torch.tensor([r.priority for r in rows],dtype=torch.float32,device=device)
    v=z["wdl"].float().log_softmax(-1)
    nll=_wmean(-(Y*v).sum(-1),w)
    brier=_wmean((Y-v.exp()).square().sum(-1),w)
    act=_wmean(-a.gather(1,pick[:,None]).squeeze(1),st*w)*st.mean()
    trust=v.new_zeros(())
    if baseline is not None:
        # Reference values are used only as a KL trust region on natural
        # observations, never as a target for guessed alternate outcomes.
        with torch.no_grad():
            old_v=baseline(g,b,use_rule_cache=True)["wdl"].float().log_softmax(-1)
        trust=_wmean(((old_v-v)*old_v.exp()).sum(-1),w)
    search=z.get("search_wdl",z["wdl"]).float().softmax(-1)
    return nll,kl,act,brier,search,trust

def quote_terms(model,g,quotes,device,condition=True):
    rows=[r for q in quotes for r in (q.left,q.right)]
    v,_,a,b,z,_=terms(model,g,rows,device,condition)
    win=z[:,2]+z[:,1]*.5
    delta=win[1::2]-win[::2]
    ref=torch.tensor([q.delta for q in quotes],dtype=delta.dtype,device=device)
    pay=F.smooth_l1_loss(delta,ref,beta=.15)
    return v,pay,a,b

@torch.no_grad()
def receipt(model,g,natural,quotes,device,condition=True):
    model.eval();model.invalidate_rule_cache()
    # Bounded, stratified on both perspectives, not an independent win test.
    w=sum(r.weight for r in natural);aw=sum(r.weight*r.anchor for r in natural)
    nll=kl=brier=0.
    for p in range(0,len(natural),12):
        a=natural[p:p+12];s=sum(y.weight for y in a)
        v,k,_,b,_,_=terms(model,g,a,device,condition)
        nll+=float(v)*s;kl+=float(k)*sum(y.weight*y.anchor for y in a);brier+=float(b)*s
    qr=[]
    for p in range(0,len(quotes),5):
        z=quotes[p:p+5];_,vg,_,_=quote_terms(model,g,z,device,condition)
        qr.extend([float(vg)]*len(z))
    return dict(rows=len(natural),paired_quotes=len(quotes),wdl_nll=nll/w,wdl_brier=brier/w,
                neutral_kl=kl/max(aw,1e-12),route_error=sum(qr)/len(qr)if qr else None)

def train(out,job0,job1,device):
    p=_read(out/"plan.json")
    if (out.resolve()!=out or p["type"]!=SCHEMA or p["source"]!=WEIGHTS or not torch.cuda.is_available()or
        p["control_corpus"]!=sha(job0/"receipt.json") or p["route_corpus"]!=sha(job1/"receipt.json") or
        not 1e-5<=p["lr"]<=5e-5 or p["goal"]not in ("full","neutral","factorized")or not 1<=p["epochs"]<=2):
        raise ValueError("invalid fixed training plan or unsupported device")
    resource_guard.configure(out,device)
    n0,q0,s0,w0,st0,o0=load_corpus(job0)
    n1,q1,s1,w1,st1,o1=load_corpus(job1)
    if o0&o1 or q0 or s0 or not q1:
        raise ValueError("natural origin reused or no complete route")
    pr0=_read(w0/"protocol.json");pr1=_read(w1/"protocol.json")
    if pr0["rules_digest"]!=pr1["rules_digest"]:
        raise ValueError("different engine rules in one generation")
    torch.manual_seed(187874)
    factorized=p["goal"]=="factorized"
    existing=origin(out.parent,device).eval().requires_grad_(False)
    model=from_frozen_actor(existing,factorized=factorized);graph=graph_for(w0,pr0,model,device)
    reference=existing if factorized else None
    c=p["goal"]!="neutral"
    bases=n0+n1
    fit=[r for r in bases if not fold(r.game)]
    valid=[r for r in bases if fold(r.game)]
    qt=[q for q in q1 if not fold(q.left.game)]
    qv=[q for q in q1 if fold(q.left.game)]
    sf=[r for r in s1 if not fold(r.game)]
    # Whole-game holdout. No frame from that physical origin or any of
    # its hypothetical siblings can update either head.
    if not fit or not valid or len(qt)<12 or len(qv)<4:
        _save_json(out/"receipt.json",dict(advanced=False,phase="not-enough-terminal-evidence",counts=dict(st1)))
        return
    _save_json(out/"public.json",dict(phase="symmetric plan head and shared trunk train",corpus=len(bases),routes=len(q1)))
    torch.manual_seed(p["seed"]);np_rng=np.random.default_rng(p["seed"]);rand=random.Random(p["seed"])
    # Cut pure neutral background on the internal holdout; always retain
    # real cue-bearing cases. Validation uses the same fixed rows throughout.
    valid=[r for j,r in enumerate(valid)if r.cue.any() or j%3==0]
    base=receipt(model,graph,valid,qv,device,c)
    opt=torch.optim.AdamW(model.parameters(),lr=p["lr"],betas=(.9,.98),weight_decay=.009)
    steps=0
    for epoch in range(p["epochs"]):
        batches=_build_adaptive_batches([x.frame for x in fit],20,12288,np_rng)
        by={id(x.frame):x for x in fit}
        for k,batch in enumerate(batches):
            resource_guard.poll()
            model.train();model.invalidate_rule_cache();opt.zero_grad(set_to_none=True)
            rows=[by[id(f)]for f in batch]
            v,kl,_,_,_,trust=terms(model,graph,rows,device,c,reference)
            loss=(.30*v+5.0*trust if factorized else .78*v)+.8*kl
            if k%3==0:
                rated=rand.sample(qt,min(3,len(qt)))
                rv,delta,ac,_=quote_terms(model,graph,rated,device,c)
                # Hypothetical continuation differs from the live receding search.
                # Learn the comparative counterfactual, not its absolute WDL.
                loss=loss+(1.05 if factorized else .7)*delta+.27*ac
                if sf:
                    sf_b=rand.sample(sf,min(6,len(sf)));wv,_,wa,_,_,_=terms(model,graph,sf_b,device,c)
                    loss=loss+.38*wa
            if not torch.isfinite(loss):raise ValueError("nonfinite conditioned update")
            loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);opt.step();steps+=1
            if steps%80==0:
                _save_json(out/"public.json",dict(phase="symmetric plan head and shared trunk train",step=steps,epoch=epoch))
    after=receipt(model,graph,valid,qv,device,c)
    ok=after["wdl_nll"]<=base["wdl_nll"]+.015 and after["neutral_kl"]<.075
    if factorized:ok=ok and after["route_error"]<base["route_error"]-.001
    meta=dict(group="symmetric-plan",generation=1,parent_sha256=WEIGHTS,campaign_sha256=sha(out/"plan.json"),
              weights_sha256=weights_sha256(model),train=dict(steps=steps,goal=p["goal"]),
              dataset0=sha(job0/"receipt.json"),dataset1=sha(job1/"receipt.json"))
    ck=out/"checkpoint"/"v9_symmetric_g001.pt"
    _commit_generation(ck,model,opt,meta)
    z=dict(before=base,after=after,eligible_for_natural_gate=ok,never_auto_promote=True,
           update=meta,route_evidence=dict(st1),finished_checkpoint=sha(ck))
    _save_json(out/"receipt.json",z);_save_json(out/"public.json",dict(phase="symmetric candidate sealed",eligible=ok))
    print(z,flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--physical",type=Path,required=True)
    parser.add_argument("--paired",type=Path,required=True)
    x=parser.parse_args()
    train(x.out,x.physical,x.paired,torch.device("cuda:0"))
