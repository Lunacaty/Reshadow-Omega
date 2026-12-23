"""Reverse-window curriculum for the original single neural network.

Only a natural engine match with a linked, actually completed objective and
matched siblings may teach the end of a route. A wider earlier window is
earned by learning the suffix first. The deployment model and inference
contract do not acquire a teacher, a solver or an externally injected plan.
"""
from collections import Counter
from dataclasses import replace
from pathlib import Path
import argparse,gc,time
import numpy as np
import torch
import torch.nn.functional as F
from . import resource_guard
from .bound_fit import BANKS,fit_bank
from .bridge_fit import graph_for,read,sha,write,ROSTER
from .bridge_trial import report
from .causal_credit import collect
from .episode_bank import frames
from .episode_course import ACTOR,WEIGHTS,origin
from .paired_evidence import weights_sha256
from .train_v9 import _build_adaptive_batches,_commit_generation,_resume_generation,_save_json,load_checkpoint
from .wave_client import collate_samples_to_batch,run_v9_wave

def split_credit(src,seal):
    if not seal:return [],[],{}
    counts,edges=collect(src,seal)
    strict={x["step"]:x for x in edges if min(x["policy_diff"])>.035 or max(x["policy_diff"])<-.035}
    real={s.step:s for s in frames(src/"episodes.v9.gz")if s.step in strict}
    if set(real)!=set(strict):raise ValueError("lost paired action")
    pack=[];val=[]
    for i,z in strict.items():
        s=real[i]
        if s.parent_id!=z["parent"] or s.turn!=z["turn"]or s.b!=z["base"]or len(s.legal)!=z["legal"]:
            raise ValueError("inexact first-move evidence")
        pos=min(z["policy_diff"])>.035
        s.a=z["option"]if pos else z["base"];s.other=z["base"]if pos else z["option"]
        s.margin=.30;s.importance=.6;s.kind=2
        (val if s.parent_id%7==3 else pack).append(s)
    return pack,val,counts

def curriculum(packs,w):
    out={}
    for p in packs:
        seq=p["seq"]
        # Primary unit is a witnessed resource line with at least one known
        # change moving terminal result beyond same-first. No all-menu DAgger.
        if p["beats"]<=0 or p["beyond"]<=0 or len(seq)<2:continue
        useful=[s for s in seq if s.a!=s.b or s.proof]
        for r in useful[-w:] if w else useful:
            # Dataclass replace copies visible fields, never sidecar attributes.
            s=replace(r);s.other=s.b;s.margin=.55 if r.proof else .32
            s.importance=1./min(w or len(useful),len(useful));s.kind=1
            out.setdefault((p["source"],p["root"],r.position),s)
    return list(out.values())

def selftest():
    from dataclasses import dataclass
    @dataclass
    class Row:
        a:int
        b:int
    rows=[Row(1,0),Row(2,0),Row(3,0)]
    for i,r in enumerate(rows):r.proof=(i==2);r.position=i
    programs=[dict(source="internal",root=4,beats=1.,beyond=1.,seq=rows)]
    got=curriculum(programs+programs,2)
    assert [r.a for r in got]==[2,3] and got[1].margin>got[0].margin
    assert [r.a for r in curriculum(programs,0)]==[1,2,3]
    print("reverse curriculum window and exact duplicate collapse OK",flush=True)

def optim(net,p):
    return torch.optim.AdamW(net.parameters(),lr=p["lr"],betas=(.9,.98),weight_decay=.008)

def update(net,g,rows,device,denom):
    b=collate_samples_to_batch(rows,device=device,spec=net.spec)
    y=net(g,b,use_rule_cache=False)["logits"]
    v=b.legal_valid
    old=b.old_logits.detach().float().masked_fill(~v,-1e4)
    y=y.float().masked_fill(~v,-1e4)
    ar=lambda s,dt:torch.as_tensor([getattr(x,s)for x in rows],dtype=dt,device=device)
    a=ar("a",torch.long);z=ar("other",torch.long);m=ar("margin",torch.float32)
    k=ar("kind",torch.long);w=ar("importance",torch.float32);i=torch.arange(len(rows),device=device)
    kl=F.kl_div(y.log_softmax(-1),old.softmax(-1),reduction="none").sum(-1)
    chosen=(y[i,a]-y[i,z])-(old[i,a]-old[i,z])
    # For an exact alternative, learn a paired shift, not an all-actions CE.
    # A near-payoff target also learns the executed legal continuation.
    margin=F.softplus(m-chosen)*(a!=z)*(k>0)
    imitation=F.cross_entropy(y,a,reduction="none")*(k==1)
    terms=torch.stack([(w*t).sum()/denom for t in (kl,margin,imitation)])
    return (terms*terms.new_tensor([1.6,1.15,.28])).sum(),terms.detach()

@torch.no_grad()
def measure(net,g,targets,anchors,d):
    net.eval();net.invalidate_rule_cache();s=Counter()
    for typ,rows in (("goal",targets),("anchor",anchors)):
        for j in range(0,len(rows),24):
            q=rows[j:j+24];b=collate_samples_to_batch(q,device=d,spec=net.spec)
            pred=net(g,b,use_rule_cache=True)["logits"].masked_fill(~b.legal_valid,-1e4).argmax(-1).cpu().tolist()
            original=b.old_logits.masked_fill(~b.legal_valid,-1e4).argmax(-1).cpu().tolist()
            for t,a,o in zip(q,pred,original,strict=True):
                s[typ]+=1;s[typ+"_new"]+=a==t.a;s[typ+"_old"]+=o==t.a
                s[typ+"_changed"]+=a!=o
    return dict(s)

def main(out,dll):
    p=read(out/"plan.json");ticket=sha(out/"plan.json")
    if (out.resolve()!=out or not torch.cuda.is_available() or p["engine"]!=sha(dll) or
            p["type"]!="reverse-suffix/1" or p["starts"]!=392 or (out/"val").exists()):
        raise ValueError("unverified suffix campaign")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    def state(m,**x):_save_json(out/"public.json",dict(phase=m,**x));print(m,x,flush=True)
    net=origin(out.parent,d);opt=optim(net,p);net.eval()
    if getattr(net,"options",None) is not None:raise ValueError("training altered deployed architecture")
    rng=np.random.default_rng(p["seed"]);torch.manual_seed(p["seed"])
    work=[];held=[];anchors=[];guard=[];proto=None;now=time.monotonic()
    for name,key in BANKS.items():
        src=out.parent/("v9_campaign_"+name)
        f=read(src/"wave/protocol.json")
        if (f["roster_sha256"]!=ROSTER or proto and any(f[k]!=proto[k]for k in
             ("graph_sha256","rule_tree_sha256","observation"))):raise ValueError("differently encoded games")
        proto=f
        groups,x,_=fit_bank(src,key)
        for q in groups:q["source"]=name
        work.extend(q for q in groups if not q["held"]);held.extend(q for q in groups if q["held"])
        for s in x:
            s.other=s.a;s.margin=0.;s.kind=0;s.importance=.7
        salt=int(key[:8],16)
        anchors.extend(s for s in x if (s.parent_id*2654435761^salt)%7!=0)
        guard.extend(s for s in x if (s.parent_id*2654435761^salt)%7==0)
    causal,unseen,b=split_credit(out.parent/"v9_campaign_86_isolate",p.get("evidence"))
    g=graph_for(src/"wave",proto,net,d)
    guard=[guard[int(i)]for i in rng.permutation(len(guard))[:120]]
    train=anchors
    state("cohort",programs=len(work),held=len(held),late=len(curriculum(work,2)),credit=b)
    if len(curriculum(held,2))<6 or len(curriculum(work,2))<14 or len(train)<30 or len(guard)<20:
        v=dict(reason="not enough independent linked follow-through examples")
        write(out/"outcome.json",v);state("done",**v);return
    steps=0;accepted=0;prev=None;locked=None;diag=[]
    for depth in (2,4,0):
        data=curriculum(work,depth)
        # Do not use near-term stand-ins for unsupported first actions.
        train_now=data+train+(causal if accepted else [])
        for i in range(p["epochs"]):
            net.train();net.invalidate_rule_cache()
            tot=torch.zeros(3,device=d)
            for batch in _build_adaptive_batches(train_now,p["batch"],9000,rng):
                resource_guard.poll();opt.zero_grad(set_to_none=True)
                with torch.autocast("cuda",dtype=torch.bfloat16):
                    loss,t=update(net,g,batch,d,p["batch"])
                loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),.7,error_if_nonfinite=True)
                opt.step();tot+=t;steps+=1
            state("train",depth=depth,epoch=i+1,steps=steps,loss=tot.tolist())
        near=measure(net,g,curriculum(held,2),guard,d)
        wider=measure(net,g,curriculum(held,depth)+unseen,[],d)
        gain=near["goal_new"]-near["goal_old"]
        accept=(gain>0 and near["anchor_changed"]<=max(5,near["anchor"]//9)
                and (prev is None or gain>=prev and wider["goal_new"]>=wider["goal_old"]))
        row=dict(depth=depth,near=near,wider=wider,accepted=accept,steps=steps)
        diag.append(row);write(out/("depth_"+str(depth)+".json"),row)
        if not accept:break
        accepted+=1;prev=gain
        ck=out/("depth_"+str(depth))/ "v9.pt";ck.parent.mkdir()
        meta=dict(group="reverse-suffix",generation=accepted,parent_sha256=WEIGHTS,campaign_sha256=ticket,
             actor=ACTOR,phase=depth,weights_sha256=weights_sha256(net),train=dict(steps=steps),evidence=p.get("evidence"))
        _commit_generation(ck,net,opt,meta);locked=(ck,meta)
    if locked is None:
        a=dict(reason="short suffix did not improve without harmful drift",stages=diag,steps=steps,credit=b)
        write(out/"outcome.json",a);state("done",reason=a["reason"]);return
    del net,opt,batch,loss,t,g,data,train,train_now
    gc.collect()
    ck,meta=locked;m,_=load_checkpoint(ck,d);resume=optim(m,p)
    if _resume_generation(ck,d,m,resume,group="reverse-suffix",generation=meta["generation"],
          parent=WEIGHTS,campaign=ticket)!=meta:raise ValueError("checkpoint not reproducible")
    del resume
    original=origin(out.parent,d).eval().requires_grad_(False)
    state("fresh-val",starts=392,depth=meta["phase"],steps=steps)
    r,_=run_v9_wave(["dotnet",str(dll)],out/"val",m,d,mode="natural",split="val",
           seed=p["seed"],count=392,lanes=p["lanes"],workers=p["workers"],
           solver_budget=0,max_turn_span=0,bare_pair=True,opponent_model=original,
           amp_bf16=False,max_action_budget=12288,record_natural_steps=False,
           engine_lock=out/"runtime_v9.json")
    if (r.samples or r.cost["complete_prefix"]!=392 or "option_policy"in r.cost or
            r.cost["fork_fallbacks"]):raise ValueError("unpaired or non-bare held games")
    a=report(out/"val",392,meta["weights_sha256"],ACTOR)
    a.update(stages=diag,credit=b,checkpoint=str(ck.relative_to(out)),checkpoint_sha256=sha(ck),
             seconds=time.monotonic()-now,steps=steps)
    write(out/"outcome.json",a);state("done",net=a["net"],resolved=a["resolved"])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path);p.add_argument("--dll",type=Path)
    p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:selftest()
    else:main(a.out,a.dll)
