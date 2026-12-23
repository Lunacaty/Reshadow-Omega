"""Matched teacher-free trial for a single network with explicit, revisable goals.
Train from 72, intervention diagnostic on 71, validation on NEITHER.
"""
from pathlib import Path
from dataclasses import replace
from collections import Counter,defaultdict
import argparse,gc,time,json
import torch
import torch.nn.functional as F
import numpy as np
from . import resource_guard
from .model import ReshadowV9Model
from .episode_course import origin,ACTOR,WEIGHTS
from .option_segments import FIT,PROBE,assemble,fit_codes,assign,course
from .bridge_fit import sha,write,read,graph_for
from .bridge_trial import report
from .paired_evidence import weights_sha256
from .wave_client import run_v9_wave,collate_samples_to_batch
from .train_v9 import (_commit_generation,_resume_generation,load_checkpoint,
                        _save_json,_build_adaptive_batches)

def upgrade(anchor,dev,count):
    net=ReshadowV9Model(replace(anchor.cfg,option_count=count),spec=anchor.spec).to(dev)
    old=anchor.state_dict();mine=net.state_dict()
    if set(old)!={k for k in mine if not k.startswith("options.")}:raise ValueError("not additive")
    net.load_state_dict({**mine,**old},strict=True)
    return net

def optimizer(net,pl):
    body=[p for k,p in net.named_parameters()if not k.startswith("options.")]
    new=list(net.options.parameters())
    if list(map(id,body+new))!=list(map(id,net.parameters())):raise ValueError("optimizer order")
    return torch.optim.AdamW([dict(params=body,lr=pl["body"]),dict(params=new,lr=pl["new"])])

def loss(b,y,rows,scale):
    dev=y["logits"].device
    def v(field):return torch.tensor([getattr(s,field)for s in rows],device=dev)
    z=v("goal");alt=v("counter");acts=v("a");other=v("other")
    weights=v("mass")*scale
    idx=torch.arange(len(rows),device=dev)
    # Condition on the route that actually paid off during training. At
    # inference only the route predicted from the live prefix is used.
    worker=y["conditional"][idx,:,z]
    imitation=F.cross_entropy(worker,acts,reduction="none")
    select=(.6*F.cross_entropy(y["fresh"],z,reduction="none")+
            .4*F.cross_entropy(y["manager"],z,reduction="none"))*v("choose")
    # Does giving a different route change the relative preference at the
    # first fork? Do not train the losing branch as a winning decision.
    a=y["conditional"][idx,acts,:]-y["conditional"][idx,other,:]
    margin=F.softplus(.25-a[idx,z]+a[idx,alt])*(z!=alt)
    old=b.old_logits.float().masked_fill(~b.legal_valid,-1e4)
    kl=F.kl_div(F.log_softmax(y["logits"],-1),F.softmax(old,-1),reduction="none").sum(-1)
    stats=torch.stack([(q*weights).sum() for q in (imitation,select,margin,kl)])
    return stats[0]+.35*stats[1]+.5*stats[2]+.25*stats[3],stats.detach()

@torch.no_grad()
def assess(net,graph,bank,dev):
    """A different goal at exactly the same recorded menu, keeping network,
    visible prefix and legal set fixed. The model itself never sees old/new.
    The self score on existing paths is a diagnostic, not live play.
    """
    net.eval();net.invalidate_rule_cache()
    rows=bank["tape"]
    terms=[None]*len(rows);result=Counter();matched={}
    for g in bank["groups"]:
        if g["first"]<0 or not g["same_inputs"]:continue
        i,j=(g[name][g["first"]]for name in ("flat","guided"))
        a,t=rows[i],rows[j]
        if a.a==t.a:raise RuntimeError("not a divergence")
        result["identical"]+=1
        if a.goal!=t.goal:matched[i]=j
    for part in _build_adaptive_batches(rows,48,10000,np.random.default_rng(47083)):
        resource_guard.poll()
        b=collate_samples_to_batch(part,device=dev,spec=net.spec)
        o=net(graph,b,use_rule_cache=True,previous_option=torch.full((len(part),),-1,device=dev,dtype=torch.long))
        q=o["conditional"]
        if not torch.isfinite(q).all():raise ValueError("nonfinite")
        fx,iy,c=o["fresh"].cpu().numpy(),o["affinity"].cpu().numpy(),q.argmax(1).cpu().numpy()
        for m,s in enumerate(part):
            terms[s.step]=(fx[m],iy[m],c[m])
            if s.step not in matched:continue
            t=rows[matched[s.step]];d=q[m,s.a]-q[m,t.a];diff=float(d[s.goal]-d[t.goal])
            result["contrasts"]+=1;result["direction"]+=int(diff>0)
            result["flip"]+=int(c[m,s.goal]!=c[m,t.goal])
            result["both"]+=int(c[m,s.goal]==s.a and c[m,t.goal]==t.a)
            result["both_worse"]+=int(c[m,s.goal]==t.a and c[m,t.goal]==s.a)
    for g in bank["groups"]:
        for name in ("flat","guided"):
            prior=-1;seq=defaultdict(list)
            for i in g[name]:
                s=rows[i];rank,w,c=terms[i];m=rank.copy()
                if prior>=0:m[prior]+=w[prior]
                goal=int(m.argmax())
                result["menus"]+=1;result["same_goal"]+=int(goal==s.goal)
                result["original"]+=int(s.a==s.b)
                result["self"]+=int(c[goal]==s.a);result["given"]+=int(c[s.goal]==s.a)
                if s.a!=s.b:
                    result["edits"]+=1;result["self_edit"]+=int(c[goal]==s.a)
                    result["given_edit"]+=int(c[s.goal]==s.a)
                seq[s.part].append((s.turn,s.a==s.b,c[goal]==s.a,c[s.goal]==s.a))
                prior=goal
            for body in seq.values():
                if len(body)>=5 and body[0][0]!=body[-1][0] and any(not v[1] for v in body):
                    result["stretches"]+=1
                    result["all_self"]+=int(all(v[2]for v in body))
                    result["all_given"]+=int(all(v[3]for v in body))
    return dict(result)

def main(out,dll):
    started=time.monotonic()
    pl=read(out/"plan.json");campaign=sha(out/"plan.json")
    if (out!=out.resolve()or not torch.cuda.is_available()or sha(dll)!=pl["engine"]or
            pl["intervention"]!="options/1"or pl["source"]!=FIT or pl["starts"]<1 or
            (out/"locked.json").exists()or(out/"val").exists()):
        raise ValueError("wrong option run")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    def status(phase,**kwargs):
        data=dict(phase=phase,elapsed=round(time.monotonic()-started,1),**kwargs)
        print(data,flush=True);_save_json(out/"public.json",data)
        if (out/"PAUSE_AFTER_COMMIT").exists():raise SystemExit("paused")
    anchor=origin(out.parent,dev).eval().requires_grad_(False)
    torch.manual_seed(pl["seed"]);rng=np.random.default_rng(pl["seed"])
    net=upgrade(anchor,dev,pl["count"]);opt=optimizer(net,pl)
    status("prepare")
    src=out.parent/"v9_campaign_72_bank"
    train=assemble(src,FIT);code=fit_codes(train,pl["count"],pl["seed"])
    write(out/"vocabulary.json",code)
    fit=assign(train,code)
    rows,mass=course(train)
    graph=graph_for(src/"wave",train["proto"],net,dev)
    status("train",segments=fit,selected=len(rows),weighted=round(mass,2))
    with torch.no_grad():
        net.eval();first=rows[:24];b=collate_samples_to_batch(first,device=dev,spec=net.spec)
        neutral=net(graph,b,use_rule_cache=False,previous_option=torch.tensor([s.previous for s in first],device=dev))["logits"]
        drift=float((neutral-b.old_logits)[b.legal_valid].abs().max())
        if not drift<.002:raise ValueError(f"not a neutral expansion: {drift}")
    net.train();net.invalidate_rule_cache()
    scale=len(rows)/(mass*pl["batch"])
    logs=[];steps=0
    for epoch in range(pl["epochs"]):
        chunks=_build_adaptive_batches(rows,pl["batch"],10000,rng)
        total=torch.zeros(4,device=dev)
        for chunk in chunks:
            resource_guard.poll()
            b=collate_samples_to_batch(chunk,device=dev,spec=net.spec)
            past=torch.tensor([s.previous if rng.random()>.35 else -1 for s in chunk],device=dev)
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                y=net(graph,b,use_rule_cache=False,previous_option=past)
            objective,stats=loss(b,y,chunk,scale)
            objective.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            opt.step();steps+=1
            total+=stats
            del b,y,objective
        logs.append((total*(pl["batch"]/len(rows))).tolist())
        status("epoch",epoch=epoch+1,steps=steps,metrics=logs[-1])
    stamp=weights_sha256(net)
    rec=dict(group="options",generation=4,parent_sha256=WEIGHTS,campaign_sha256=campaign,
        base=ACTOR,source=FIT,initial_error=drift,fit=fit,vocabulary=sha(out/"vocabulary.json"),
        train=dict(steps=steps,menus=len(rows),log=logs),weights_sha256=stamp)
    ck=out/"model/v9.pt";ck.parent.mkdir()
    _commit_generation(ck,net,opt,rec)
    del net,opt,rows,train
    gc.collect()
    model,_=load_checkpoint(ck,dev)
    recovered=optimizer(model,pl)
    verify=_resume_generation(ck,dev,model,recovered,group="options",generation=4,parent=WEIGHTS,campaign=campaign)
    if verify!=rec or not recovered.state or weights_sha256(model)!=stamp or stamp==ACTOR:
        raise ValueError("incomplete reload")
    del recovered
    write(out/"locked.json",dict(record=rec,trial=pl))
    status("diagnostic",sha=stamp,steps=steps)
    held=assemble(out.parent/"v9_campaign_71_seq",PROBE)
    held_counts=assign(held,code)
    check=assess(model.eval().requires_grad_(False),graph,held,dev)
    write(out/"counterfactual.json",dict(bank=PROBE,labels=held_counts,results=check))
    del held,graph
    gc.collect()
    status("natural",held=check)
    res,_=run_v9_wave(["dotnet",str(dll)],out/"val",model,dev,opponent_model=anchor,
        mode="natural",split="val",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],
        workers=pl["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,amp_bf16=False,
        max_action_budget=12288,engine_lock=out/"runtime_v9.json",record_natural_steps=False)
    if res.samples or res.cost["option_policy"]["parents"]!=pl["starts"]:raise ValueError("misrouted")
    summary=report(out/"val",pl["starts"],stamp,ACTOR)
    summary.update(seconds=round(time.monotonic()-started,1),locked=sha(out/"locked.json"),
                   diagnostic=sha(out/"counterfactual.json"),policy=res.cost["option_policy"])
    write(out/"outcome.json",summary)
    status("done",net=summary["net"],resolved=summary["resolved"])
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",required=True,type=Path);ap.add_argument("--dll",required=True,type=Path)
    args=ap.parse_args();main(args.out,args.dll)
