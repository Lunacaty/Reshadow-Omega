"""Predict the effect OF CHANGING THE MOVE. Proposal-only rollout labels.
Only existing real rescue decisions or supported demonstrations affect preference.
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
from .motion_source import open_menus
from .option_motion import OptionMotion
from .support_fit import outcomes
from .wave_client import collate_samples_to_batch
from .train_v9 import _save_json,_resume_generation,_commit_generation,load_checkpoint
from .paired_evidence import weights_sha256
from .carry_line import evaluate



def grow(model,opt,pl):
    if (model.effect is not None or model.cfg.option_effect or model.cfg.conditional_support or
        model.cfg.opportunity_ledger or len(opt.param_groups)!=1 or
        [id(p)for p in model.parameters()]!=[id(p)for p in opt.param_groups[0]["params"]]):
        raise ValueError("invalid source")
    model.cfg=replace(model.cfg,option_effect=True,motion_effect=True)
    old=next(model.parameters())
    model.effect=OptionMotion(model.cfg,model.spec).to(old.device,dtype=old.dtype)
    opt.param_groups[0]["lr"]=pl["lr"]
    opt.add_param_group(dict(params=list(model.effect.parameters()),lr=pl["effect_lr"]))
    model.invalidate_rule_cache()
    return dict(cols=29,retained=len(opt.state),added=sum(x.numel()for x in model.effect.parameters()))

def supervised(pred,items):
    # Batch only the measured moves. A settled game has no next-turn poststate.
    steps=[(i,row.effects) for i,row in enumerate(items) if row.section=="response"]
    if not steps:return pred.sum()*0.
    width=max(len(z) for _,z in steps)
    tags=np.zeros((len(steps),width,30),np.float32)
    for k,(_,z)in enumerate(steps):tags[k,:len(z)]=z
    data=torch.as_tensor(tags,device=pred.device)
    out=pred[[k for k,_ in steps],:width].float()
    valid=torch.arange(width,device=pred.device)[None,:]<torch.tensor([len(z)for _,z in steps],device=pred.device)[:,None]
    def group(start,end,mask):
        # Contrasts are across matched choices in the SAME menu. Centering
        # cancels all common state effects at linear rather than quadratic cost.
        m=mask[...,None].float()
        den=m.sum(1,keepdim=True).clamp_min(1.)
        e=(out[...,start:end]-data[...,start:end])*m
        av=e.sum(1,keepdim=True)/den
        centered=(e-av)*m
        per=F.smooth_l1_loss(centered,torch.zeros_like(centered),beta=.08,reduction="none").mean(2).sum(1)
        denom=den[:,0,0]
        absolute=(F.smooth_l1_loss(av,torch.zeros_like(av),beta=.25,reduction="none")).mean()
        return (per/denom).mean()+.32*absolute
    now=group(0,16,valid);reply=group(16,26,valid&(data[:,:,29]==1))
    win=F.binary_cross_entropy_with_logits(out[:,:,26:],data[:,:,26:29],
             pos_weight=out.new_tensor([4.,2.,2.]),reduction="none").mean(-1)
    return 1.4*now+reply+.4*((win*valid).sum(1)/valid.sum(1)).mean()
def loss(result,batch,items):
    scores=result["logits"].float().masked_fill(~batch.legal_valid,-1.e4)
    choice=result["option_pick"];gate=result["option_open"]
    pred=result["option_delta"]
    before=batch.old_logits.float().masked_fill(~batch.legal_valid,-1.e4)
    def tensor(x):return torch.as_tensor(x,device=scores.device)
    base=before.argmax(1)
    ii=torch.arange(len(items),device=scores.device)
    cost_delta=supervised(pred,items)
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
    return evidence+.60*identify+1.7*cost_delta+.6*effect_gain+4.*effect_risk

@torch.no_grad()
def forecasts(model,graph,dev,rows):
    model.eval();model.invalidate_rule_cache()
    stack=[]
    hook=model.effect.register_forward_hook(lambda _,a,out:stack.append(out[1].detach().float().cpu().numpy()))
    acc={k:[]for k in ("now","later")}
    try:
        for group in batches(rows):
            resource_guard.poll()
            b=collate_samples_to_batch(group,device=dev,spec=model.spec)
            model(graph,b,use_rule_cache=True)
            for s,y in zip(group,stack.pop(),strict=True):
                for title,lo,hi in (("now",0,16),("later",16,26)):
                    m=s.effects[:,29]==1 if lo else np.ones(len(s.effects),bool)
                    if m.sum()<2:continue
                    i,j=np.triu_indices(int(m.sum()),1)
                    actual=s.effects[m,lo:hi]; z=y[:len(m)][m,lo:hi]
                    a=actual[i]-actual[j]
                    dif=z[i]-z[j]
                    acc[title].append((len(i),float(np.abs(a).mean()),float(np.abs(a-dif).mean())))
    finally:hook.remove()
    summary={}
    for k,part in acc.items():
        if not part:raise ValueError("no held contrast")
        n,e,d=zip(*part,strict=True)
        summary[k]=dict(menus=len(n),pairs=sum(n),equal_action=float(np.mean(e)),difference=float(np.mean(d)))
    return summary

def learn(model,opt,graph,dev,train,test,pl,adapt=False):
    criterion=loss
    if adapt:
        from .motion_adapt import loss as criterion
    torch.manual_seed(pl["seed"])
    grow_info=grow(model,opt,pl)
    bank=defaultdict(list)
    for s in train:bank[s.section].append(s)
    needs=bank["finish"]
    held=[s for s in test if s.section in ("trust","finish") and not getattr(s,"fresh_decision",False)]
    fresh=[s for s in test if s.section=="finish" and getattr(s,"fresh_decision",False)]
    later=[s for s in test if s.section=="response"]
    first=screen(model,graph,dev,needs+bank["response"]+later,True)
    print("bound",grow_info,{k:len(v)for k,v in bank.items()},"identity",first["max_old_error"],flush=True)
    curve=[];steps=0
    for epoch in range(pl["rounds"]):
        rng=np.random.default_rng(pl["seed"]+epoch)
        model.train();model.invalidate_rule_cache()
        def subset(g,n):
            xs=bank[g];return [xs[k] for k in rng.choice(len(xs),size=min(n,len(xs)),replace=False)]
        items=needs*5+bank["demo"]+bank["response"]+subset("trust",2200)
        rng.shuffle(items)
        sumloss=0.;seen=0
        for group in batches(items,48):
            resource_guard.poll()
            b=collate_samples_to_batch(group,device=dev,spec=model.spec)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda",dtype=torch.bfloat16):
                v=model(graph,b,use_rule_cache=False)
            l=criterion(v,b,group)
            if not torch.isfinite(l):raise ValueError("invalid effect")
            l.backward()
            if not torch.isfinite(torch.nn.utils.clip_grad_norm_(model.parameters(),1.)):raise ValueError("invalid update")
            sumloss+=float(l.detach());seen+=1;steps+=1;opt.step()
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
        trained=fit,untouched=unseen,fresh=screen(model,graph,dev,fresh)if fresh else None,forecast=report,identity_error=first["max_old_error"])

def readiness(report):
    x=report["untouched"];y=report["forecast"]
    return (x["natural"]>1000 and x["drift"]*20<=x["natural"] and x["complete"]>=2
            and x["changed_for"]>x["changed_against"] and report["trained"]["complete"]>=4 and
            y["now"]["menus"]>=100 and y["now"]["difference"]<.9*y["now"]["equal_action"] and
            y["later"]["menus"]>=100 and y["later"]["difference"]<=y["later"]["equal_action"])

def main(adapt=False):
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"]!=("adaptive-change/1" if adapt else "motion-change/1") or g!=4 or
        len(pl["inputs"])!=2 or pl["rounds"]!=5 or pl["effect_lr"]!=.00045 or pl["lr"]!=3e-7 or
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
    status("read_common_world_differences")
    responses=list(open_menus(root.parent/"v9_campaign_59_motion",pl,p))
    for s in responses:enter(s)
    stats["59"]=dict(roots=len(responses),actions=sum(len(s.legal)for s in responses))
    if adapt:
        from .resolve_sources import examples
        more,stats["61"]=examples(root.parent,pl,p)
        print("current exits",stats["61"],flush=True)
        for s in more:enter(s)
    if {q.parent_id for q in train}&{q.parent_id for q in test}:raise ValueError("parent leakage")
    if any(s.held for s in train) or not all(s.held for s in test):raise ValueError("holdout")
    stats.update(rows=len(train),held=len(test))
    status("group_C_train",menus=len(train))
    tr=learn(model,opt,graph,dev,train,test,pl,adapt=adapt)
    ok=readiness(tr)
    if adapt:
        z=tr["fresh"]
        print("held exits",z,flush=True)
        ok=bool(ok and z and z["changed_for"]>=z["changed_against"])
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
    if weights_sha256(restored)!=credit["weights_sha256"] or not restored.cfg.option_effect or not restored.cfg.motion_effect:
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
