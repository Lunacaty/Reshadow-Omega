"""Absorb immediate public certificates while forecasting real consequences.

Only candidate-specific forecasts, never actual future features, enter policy.
The auxiliary decoder is train-time only and updates the same public actor.
"""
from collections import Counter,defaultdict
from dataclasses import replace
from pathlib import Path
import argparse,time,gc
import torch
import torch.nn.functional as F
import numpy as np
from . import resource_guard
from .bridge_fit import read,sha,write,graph_for
from .response_trial import replay
from .rank_trial import terminal
from .score_window import reserve
from .ledger_trial import batches,screen
from .ledger_sources import ingest,stamp
from .effect_source import future
from .option_effect import OptionEffect
from .support_fit import outcomes
from .wave_client import collate_samples_to_batch
from .train_v9 import _save_json,_resume_generation,_commit_generation,load_checkpoint
from .paired_evidence import weights_sha256
from .carry_line import evaluate

SHORT=(5,5,3,10,9,9,5,5,20,20,5,4,4,4,4,1)

def grow(model,opt,pl):
    if (model.effect is not None or model.cfg.option_effect or model.cfg.conditional_support or
        model.cfg.opportunity_ledger or len(opt.param_groups)!=1 or
        [id(p)for p in model.parameters()]!=[id(p)for p in opt.param_groups[0]["params"]]):
        raise ValueError("invalid source")
    model.cfg=replace(model.cfg,option_effect=True)
    old=next(model.parameters())
    model.effect=OptionEffect(model.cfg,model.spec).to(old.device,dtype=old.dtype)
    opt.param_groups[0]["lr"]=pl["lr"]
    opt.add_param_group(dict(params=list(model.effect.parameters()),lr=pl["effect_lr"]))
    model.invalidate_rule_cache()
    return dict(cols=26,retained=len(opt.state),added=sum(x.numel()for x in model.effect.parameters()))

def loss(result,batch,items):
    scores=result["logits"].float().masked_fill(~batch.legal_valid,-1.e4)
    choice=result["option_pick"];gate=result["option_open"]
    pred=result["option_delta"]
    before=batch.old_logits.float().masked_fill(~batch.legal_valid,-1.e4)
    # Only predictions at the actually measured actions, with missing
    # continuations masked. A response summary is not a reward.
    def tensor(x):return torch.as_tensor(x,device=scores.device)
    base=before.argmax(1)
    ii=torch.arange(len(items),device=scores.device)
    nxt=(batch.event_target*pred.new_tensor(SHORT)).clamp(-4,4)
    raw=F.smooth_l1_loss(pred[ii,base,:16],nxt.float(),beta=.25,reduction="none").mean(1)
    mask=batch.event_target_mask.reshape(-1)
    now=(mask*raw).sum()/mask.sum().clamp_min(1)
    late=[(k,j,y)for k,s in enumerate(items)for j,y in getattr(s,"later",())]
    nxt_turn=0.
    if late:
        x,j,y=zip(*late,strict=True)
        nxt_turn=F.smooth_l1_loss(pred[tensor(x),tensor(j),16:],tensor(np.stack(y)).float(),beta=.25)
    # Learn distinct tasks: can this state warrant a change, and which
    # alternative would execute it? Tied wins supervise the latter ONLY.
    best=tensor([s.best for s in items])
    y=tensor([s.section=="finish" for s in items])
    aux=tensor([s.section=="demo" for s in items])
    ordinary=tensor([s.section=="trust" for s in items])
    scale=tensor([s.power for s in items]).float()
    change=y&(best!=base)
    cost=torch.where(change,1.75*scale.sqrt(),(ordinary|y).float())
    classification=F.binary_cross_entropy_with_logits(gate,change.float(),reduction="none")
    evidence=(classification*cost).sum()/cost.sum().clamp_min(1)
    weight=change.float()*scale.sqrt()+aux.float()*.23
    identify=(weight*F.cross_entropy(choice,best,reduction="none")).sum()/weight.sum().clamp_min(1.)
    def gap(z,idx):
        return z[ii,idx]-z.masked_fill(torch.arange(z.shape[1],device=z.device)[None]==idx[:,None],-1.e4).amax(1)
    repair=(.05-gap(scores,best)).relu()*change
    controls=(ordinary | (y&~change))
    risk=(gap(before,base).clamp(0,.03)*.9-gap(scores,base)).relu()*controls
    effect_risk=risk.sum()/controls.sum().clamp_min(1)
    effect_gain=repair.sum()/change.sum().clamp_min(1)
    return evidence+.52*identify+.35*now+.5*nxt_turn+.65*effect_gain+3.*effect_risk

@torch.no_grad()
def forecasts(model,graph,dev,rows):
    # Measure the held poststates, not just rank changes.
    model.eval();model.invalidate_rule_cache()
    forecast=[];zero=[];contrasts=[];same=[]
    def predict(_,args,out):
        forecast.append(out[1][...,16:].float().cpu().numpy())
    hook=model.effect.register_forward_hook(predict)
    try:
        for pack in batches(rows):
            resource_guard.poll()
            b=collate_samples_to_batch(pack,device=dev,spec=model.spec)
            model(graph,b,use_rule_cache=True)
            for q,y in zip(pack,forecast.pop(),strict=True):
                for _,v in q.later:zero.append(np.abs(v))
                for i,v in q.later:
                    same.append(np.abs(y[i]-v))
                for a,(i,v)in enumerate(q.later):
                    for j,w in q.later[:a]:
                        contrasts.append(np.stack([np.abs(y[i]-y[j]-v+w),np.abs(v-w)]))
    finally:hook.remove()
    if not contrasts or not zero:raise ValueError("no next-turn targets")
    e,d=np.mean(np.stack(contrasts),axis=(0,2))
    return dict(choices=len(same),mae=float(np.mean(same)),repeat=float(np.mean(zero)),
                pairs=len(contrasts),difference=float(e),equal_action=float(d))

def learn(model,opt,graph,dev,train,test,pl):
    torch.manual_seed(pl["seed"])
    grow_info=grow(model,opt,pl)
    bank=defaultdict(list)
    for s in train:bank[s.section].append(s)
    needs=bank["finish"]
    held=[s for s in test if s.section in ("trust","finish")]
    later=[s for s in test if s.section=="response"]
    first=screen(model,graph,dev,needs+bank["response"]+later,True)
    print("bound",grow_info,{k:len(v)for k,v in bank.items()},"identity",first["max_old_error"],flush=True)
    curve=[];steps=0
    for epoch in range(pl["rounds"]):
        rng=np.random.default_rng(pl["seed"]+epoch)
        model.train();model.invalidate_rule_cache()
        def subset(g,n):
            xs=bank[g];return [xs[k] for k in rng.choice(len(xs),size=min(n,len(xs)),replace=False)]
        items=needs*4+bank["demo"]+bank["response"]+subset("trust",1800)+subset("measure",768)
        rng.shuffle(items)
        sumloss=0.;seen=0
        for group in batches(items,48):
            resource_guard.poll()
            b=collate_samples_to_batch(group,device=dev,spec=model.spec)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda",dtype=torch.bfloat16):
                v=model(graph,b,use_rule_cache=False)
            l=loss(v,b,group)
            if not torch.isfinite(l):raise ValueError("invalid effect")
            l.backward()
            if not torch.isfinite(torch.nn.utils.clip_grad_norm_(model.parameters(),1.)):raise ValueError("invalid update")
            sumloss+=float(l);seen+=1;steps+=1;opt.step()
        touched={k:sum(t.grad is not None for t in part.parameters())for k,part in
                 (("program",model.interpreter),("memory",model.event_memory),("shared",model.state_layers),
                  ("policy",model.action_scorer),("effect",model.effect))}
        if min(touched.values())<=0:raise ValueError("frozen subnetwork")
        curve.append(dict(epoch=epoch+1,steps=seen,loss=sumloss/seen,rows=len(items),active=touched))
        print("epoch",curve[-1],flush=True)
    body=opt.param_groups[0];other=opt.param_groups.pop()
    body["params"].extend(other["params"])
    if [id(t)for t in body["params"]]!=[id(t)for t in model.parameters()] or any(t not in opt.state for t in other["params"]):
        raise ValueError("missing moments")
    opt.zero_grad(set_to_none=True)
    fit=screen(model,graph,dev,needs)
    unseen=screen(model,graph,dev,held)
    report=forecasts(model,graph,dev,later)
    print("future",report,flush=True)
    return dict(steps=steps,skipped_nonfinite=0,gen_lr=pl["lr"],epochs=curve,migration=grow_info,
        trained=fit,untouched=unseen,forecast=report,identity_error=first["max_old_error"])

def readiness(report):
    x=report["untouched"]
    return (x["natural"]>1000 and x["drift"]*20<=x["natural"] and x["complete"]>=2
            and x["changed_for"]>x["changed_against"] and report["trained"]["complete"]>=4)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"]!="option-effect/1" or g!=4 or
        len(pl["inputs"])!=2 or pl["rounds"]!=6 or pl["effect_lr"]!=.00045 or pl["lr"]!=3e-7 or
        pl["validation"]!=1152 or pl["starts"]!=1088 or pl["rho"]!=.75):
        raise ValueError("wrong stage")
    old=root.parent/pl["campaign"];before=old/("group_C/gen_%03d"%(g-1))
    path=before/("v9_C_g%03d.pt"%(g-1))
    if (path.resolve()!=path or path.parents[3]!=root.parent or sha(path)!=pl["weights"] or
        sha(before/"summary.json")!=pl["file_summary"] or sha(old/"plan.json")!=pl["source_plan"]):
        raise ValueError("missing upstream")
    dev=torch.device("cuda:0");resource_guard.configure(root,dev)
    model,_=load_checkpoint(path,dev)
    opt=torch.optim.AdamW(model.parameters(),lr=pl["lr"],weight_decay=.01)
    _resume_generation(path,dev,model,opt,group="C",generation=g-1,parent=pl["previous"],campaign=pl["source_plan"])
    if not opt.state or weights_sha256(model)!=pl["actor"]:raise ValueError("wrong optimizer")
    t=time.monotonic()
    def status(phase,**extra):
        _save_json(root/"public.json",dict(phase=phase,generation=g,device=str(dev),
                    elapsed_sec=round(time.monotonic()-t,1),group="C",**extra))
    d=root/("group_C/gen_%03d"%g);newpath=d/("v9_C_g%03d.pt"%g)
    if d.exists():raise ValueError("not a new stage")
    train=[];test=[];stats={}
    def enter(row):
        (test if row.held else train).append(row)
    for tag,record in zip((32,35),pl["inputs"],strict=True):
        staging=root.parent/record["train_campaign"];origin=staging/"group_C/gen_004"
        if (origin.resolve()!=origin or origin.parents[2]!=root.parent or
            sha(staging/"plan.json")!=record["train_plan"]):
            raise ValueError("foreign campaign")
        src=read(staging/"plan.json")
        if src["seed"]!=record["train_seed"] or any(pl[k]!=src[k]for k in
            ("engine","starts","generation","actor","weights","rho")):raise ValueError("incompatible replay")
        status("read_training_menus",data=tag)
        c,p,samples,labels,report=replay(origin,{**pl,**record,"phase":"path-margin/1"},g)
        if tag==32:
            schedule={n:c[n]for n in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
            graph=graph_for(origin/"wave",p,model,dev)
        support=0
        for s in samples:
            if not s.is_handoff and s.is_natural_student and len(s.legal)>1:
                enter(stamp(s,tag,"trust",int(s.old_logits.argmax()),2.0));support+=1
            elif s.is_handoff and s.event_target is not None:
                # In the ladder this is the measured NEXT public decision
                # of the unassisted arm b, never the teacher's unrelated exit.
                enter(stamp(s,tag,"measure",s.b,1.))
        stats[str(tag)]=dict(ordinary=support,labels=len(labels),evidence=report)
    suffix=terminal(root.parent/"v9_campaign_42_finish",pl,p)
    fit,held,demonstrations,unseen,report=outcomes(suffix)
    for s in fit+held:
        s.section="finish";s.best=s.intent;s.power=float(s.scale/s.required)
        s.held=reserve("rescues-42",s.parent_id-42_000_000)
        enter(s)
    for s in demonstrations:
        s.section="demo";s.best=s.a;s.power=1.;s.held=False;enter(s)
    stats["42"]=report
    extra,stats["52"]=ingest(root.parent,52,pl,p)
    for s in extra:
        if s.section=="finish":enter(s)
    status("bind_new_observed_futures")
    responses=future(root.parent/"v9_campaign_55_tender",pl,p,model,graph,dev)
    for s in responses:enter(s)
    stats["55"]=dict(roots=len(responses),actual_next=sum(len(s.later)for s in responses))
    if {q.parent_id for q in train}&{q.parent_id for q in test}:raise ValueError("parent leakage")
    if any(s.held for s in train) or not all(s.held for s in test):raise ValueError("holdout")
    stats.update(rows=len(train),held=len(test))
    status("group_C_train",menus=len(train))
    tr=learn(model,opt,graph,dev,train,test,pl)
    ok=readiness(tr)
    print("held",tr["untouched"],"fit",tr["trained"],"proceed",ok,flush=True)
    for pg in opt.param_groups:pg["lr"]=pl["lr"]
    model.eval().requires_grad_(False);model.invalidate_rule_cache()
    credit=dict(generation=g,group="C",parent_sha256=pl["weights"],parent_actor=pl["actor"],
        campaign_sha256=sha(root/"plan.json"),train=tr,weights_sha256=weights_sha256(model),
        support=stats,stage=pl["phase"],diagnostic_ok=ok,work_s=round(time.monotonic()-t,2),**schedule)
    if credit["weights_sha256"]==pl["actor"]:raise ValueError("unchanged weights")
    resource_guard.poll(True);d.mkdir(exist_ok=False,parents=True)
    _commit_generation(newpath,model,opt,credit)
    print("committed",credit["checkpoint_sha256"],flush=True)
    del train,test,opt,samples,graph
    restored,_=load_checkpoint(newpath,dev)
    resumed=torch.optim.AdamW(restored.parameters(),lr=pl["lr"],weight_decay=.01)
    _resume_generation(newpath,dev,restored,resumed,group="C",generation=g,
                       parent=pl["weights"],campaign=sha(root/"plan.json"))
    if weights_sha256(restored)!=credit["weights_sha256"] or not restored.cfg.option_effect:
        raise ValueError("new actor restore failed")
    print("restored",len(resumed.state),flush=True)
    del restored,resumed
    gc.collect();torch.cuda.empty_cache()
    if (root/"PAUSE_AFTER_COMMIT").exists():return
    report=dict(weights=credit["checkpoint_sha256"],diagnostic_ok=ok,support=sha(d/"summary.json"))
    if not ok:
        write(root/"outcome.json",report);status("rejected_training_screen");return
    status("group_C_eval")
    ref,_=load_checkpoint(path,dev);ref.eval().requires_grad_(False)
    if weights_sha256(ref)!=pl["actor"]:raise ValueError("wrong control")
    r=evaluate(root,d,d/"val",model,ref,dev,dll,pl,g,credit)
    pair={k:r[k] for k in ("improved","harmed","net","resolved","resolved_stratified_delta_ci95")}
    write(root/"outcome.json",dict(**report,pair=pair,paired=sha(d/"paired.json")))
    status("done",net=pair["net"],resolved=pair["resolved"])


if __name__=="__main__":main()
