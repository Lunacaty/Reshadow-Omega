"""One challenger. Only complete training exits, no use of isolated evaluation files."""
from collections import defaultdict
import argparse,gc,time
from pathlib import Path
import numpy as np
import torch
from . import resource_guard
from .bridge_fit import read,sha,write,graph_for,ROSTER,ANCHOR
from .score_window import reserve
from .response_trial import replay
from .support_fit import outcomes
from .rank_trial import terminal
from .train_v9 import _save_json,_resume_generation,_commit_generation,_restore_replay,load_checkpoint
from .paired_evidence import weights_sha256
from .carry_line import evaluate


def grid(base,aux,pick,offset):
    # Lower every non-null bias by the same amount while leaving the null
    # fixed. Use logits, not a subtraction on already saturated probabilities.
    choices=torch.cat([aux[None,:,:1].expand(len(offset),-1,-1),
            aux[None,:,1:]-offset[:,None,None]],dim=-1)
    probs=torch.softmax(choices,2)[:,:,1:]
    votes=(base[None,:,:]+2.*torch.relu(probs-.22)).argmax(-1)
    return (votes!=pick[None,:]).long().sum(1)


def select(changes,count,limit):
    if not count or not 0<limit<.05:raise ValueError("invalid control")
    for k,n in enumerate(changes):
        if k and n<=limit*count:return k
    return None


@torch.inference_mode()
def calibrate(model,opt,graph,dev,rows,test,pl,train_meta):
    from .counterrank import check
    from .wave_client import collate_samples_to_batch
    controls=[s for s in rows if not s.is_handoff]
    if any(not s.is_natural_student or not s.training_eligible for s in controls):
        raise ValueError("all controls must be genuine training data")
    offset=torch.arange(0,65,dtype=torch.float,device=dev)/4
    raw=torch.zeros((),device=dev,dtype=torch.long)
    changes=torch.zeros_like(offset,dtype=torch.long);count=0
    model.eval();model.invalidate_rule_cache()
    info={}
    def inputs(module,args,output):
        info["base"]=args[0];info["support"]=output[1]
    handle=model.support.register_forward_hook(inputs)
    def measure(part):
        nonlocal raw,changes,count
        resource_guard.poll()
        q=collate_samples_to_batch(part,device=dev,spec=model.spec)
        info.clear();model(graph,q,use_rule_cache=True)
        b=info["base"];a=info["support"]
        pick=q.old_logits.masked_fill(~q.legal_valid,-1.e4).argmax(1)
        raw+=(pick!=b.argmax(1)).long().sum()
        changes+=grid(b,a,pick,offset)
        count+=len(part)
    try:
        pack=[]
        for s in sorted(controls,key=lambda s:len(s.legal)):
            if pack and (len(pack)>=40 or len(s.legal)*(len(pack)+1)>4000):
                measure(pack);pack=[]
            pack.append(s)
        if pack:measure(pack)
    finally:
        handle.remove();info.clear()
    changes=changes.tolist()
    if count!=train_meta["trained"]["natural"]:raise ValueError("wrong controls")
    k=select(changes,count,pl["limit"])
    trace=dict(controls=count,base_only=int(raw),with_residual=changes[0],quarter_grid=changes,
              chosen_step=k,new_gradient_steps=0,prior_optimization_steps=train_meta["steps"])
    print("controls",count,int(raw),changes[0],k,flush=True)
    if k is None:
        return dict(calibration=trace,skip="backbone_drift")
    bias=model.support.query[-1].bias
    if bias.numel()!=1 or bias not in opt.state:raise ValueError("missing support intercept")
    trace["old_bias"]=float(bias)
    bias.sub_(offset[k])
    trace["new_bias"]=float(bias)
    # This parameter has a newly fitted intercept. Keep all the other
    # optimizer slots exactly as trained, not stale moments on this bias.
    del opt.state[bias]
    fitted=check(model,graph,dev,[s for s in rows if s.is_handoff])[0]
    fitted.update(natural=count,drift=changes[k])
    return dict(calibration=trace,steps=train_meta["steps"],skipped_nonfinite=0,trained=fitted,
                untouched=check(model,graph,dev,test)[0],joined_slots=len(opt.state))


def readiness(report):
    if 'skip' in report:return False
    x=report["untouched"]
    return (x["natural"]>1000 and x["drift"]*20<=x["natural"] and
            x["win42"]>=1 and report["trained"]["win42"]>=4)


@torch.no_grad()
def trust_step(fast,anchor,fraction):
    """One lookahead-style average on shared parameters. Keep fast Adam
    moments. The new internal feature block has no old counterpart."""
    if not 0.<fraction<1. or fast.support is None or anchor.support is not None:
        raise ValueError("wrong models for trust step")
    old=dict(anchor.named_parameters())
    shared={k:p for k,p in fast.named_parameters() if not k.startswith("support.")}
    if set(shared)!=set(old) or any(p.shape!=old[k].shape or p.dtype!=old[k].dtype
            or p.device!=old[k].device or p.data_ptr()==old[k].data_ptr() for k,p in shared.items()):
        raise ValueError("shared parameter mismatch")
    if not shared or not bool(torch.stack([torch.isfinite(t).all() for t in old.values()]).all()):
        raise ValueError("empty/invalid parent")
    for k,p in shared.items():
        p.lerp_(old[k],1.-fraction)
    fast.invalidate_rule_cache()
    return dict(step_fraction=fraction,shared=len(shared),
                moment_policy="keep_fast_except_refitted_intercept")


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"] not in ("anchored-intercept/1","trusted-step/1") or g!=4 or
        len(pl["inputs"])!=2 or (pl["limit"],pl.get("fraction"))!=((.034,.25) if pl["phase"]=="trusted-step/1" else (.024,None)) or
        pl["validation"]!=1152 or pl["starts"]!=1088 or pl["rho"]!=.75):
        raise ValueError("wrong stage")
    old=root.parent/pl["campaign"];before=old/("group_C/gen_%03d"%(g-1))
    path=before/("v9_C_g%03d.pt"%(g-1))
    if (path.resolve()!=path or path.parents[3]!=root.parent or sha(path)!=pl["weights"] or
        sha(before/"summary.json")!=pl["file_summary"] or sha(old/"plan.json")!=pl["source_plan"]):
        raise ValueError("missing upstream")
    dev=torch.device("cuda:0");resource_guard.configure(root,dev)
    donor=root.parent/"v9_campaign_45_support"
    directory=donor/"group_C/gen_004"
    original=directory/"v9_C_g004.pt"
    if (sha(original)!=pl["uncalibrated"] or sha(directory/"summary.json")!=pl["fit_summary"] or
        sha(donor/"plan.json")!=pl["fit_plan"] or donor.resolve()!=donor):
        raise ValueError("missing trained actor")
    fit_plan=read(donor/"plan.json")
    if any(fit_plan[k]!=pl[k]for k in ("inputs","actor","weights","finish_sha","engine","lr")):
        raise ValueError("wrong data")
    model,_=load_checkpoint(original,dev)
    opt=torch.optim.AdamW(model.parameters(),lr=pl["lr"],weight_decay=.01)
    former=_resume_generation(original,dev,model,opt,group="C",generation=4,parent=pl["weights"],campaign=pl["fit_plan"])
    if not opt.state or weights_sha256(model)!=former["weights_sha256"] or former["diagnostic_ok"]:
        raise ValueError("wrong optimizer")
    trust=None
    if pl["phase"]=="trusted-step/1":
        slow,_=load_checkpoint(path,dev)
        if weights_sha256(slow)!=pl["actor"]:raise ValueError("wrong slow anchor")
        trust=trust_step(model,slow,pl["fraction"])
        del slow
    t=time.monotonic()
    def status(phase,**extra):
        _save_json(root/"public.json",dict(phase=phase,generation=g,device=str(dev),
                    elapsed_sec=round(time.monotonic()-t,1),group="C",**extra))
    d=root/("group_C/gen_%03d"%g);newpath=d/("v9_C_g%03d.pt"%g)
    if d.exists():raise ValueError("not a new stage")
    train_rows=[];test=[];stats={}
    for tag,record in zip((32,35),pl["inputs"],strict=True):
        key=record["train_campaign"];staging=root.parent/key;origin=staging/"group_C/gen_004"
        if (origin.resolve()!=origin or origin.parents[2]!=root.parent or
            sha(staging/"plan.json")!=record["train_plan"]):
            raise ValueError("foreign campaign")
        src=read(staging/"plan.json")
        if src["seed"]!=record["train_seed"] or any(pl[k]!=src[k]for k in
            ("engine","starts","generation","actor","weights","rho")):
            raise ValueError("incompatible replay")
        status("read_training_menus",data=tag)
        c,p,samples,_,_=replay(origin,{**pl,**record,"phase":"path-margin/1"},g)
        if tag==32:
            schedule={n:c[n]for n in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
            graph=graph_for(origin/"wave",p,model,dev)
        support=0
        for s in samples:
            if not s.is_handoff and s.is_natural_student and len(s.legal)>1:
                held=reserve("rescues-"+str(tag),s.parent_id)
                s.parent_id+=tag*1_000_000
                (test if held else train_rows).append(s)
                support+=1
        stats[str(tag)]={"ordinary":support}
    suffix=terminal(root.parent/"v9_campaign_42_finish",pl,p)
    fit,held,demo,aux_held,report=outcomes(suffix)
    train_rows+=fit;test+=held;stats["42"]=report
    print("support",len(opt.state),stats,len(train_rows),len(test),flush=True)
    if {s.parent_id for s in train_rows}&{s.parent_id for s in test}:raise ValueError("parent leakage")
    status("fit_single_intercept",menus=len(train_rows))
    tr=calibrate(model,opt,graph,dev,train_rows,test,pl,former["train"])
    if trust:tr["lookahead"]=trust
    ok=readiness(tr)
    print("held",tr.get("untouched"),"fit",tr.get("trained"),"proceed",ok,flush=True)
    write(root/"calibration.json",tr)
    if not ok:
        write(root/"outcome.json",dict(diagnostic_ok=False,calibration=sha(root/"calibration.json")))
        status("no_evaluation");return
    for pg in opt.param_groups:pg["lr"]=pl["lr"]
    model.eval().requires_grad_(False);model.invalidate_rule_cache()
    credit=dict(generation=g,group="C",parent_sha256=pl["weights"],parent_actor=pl["actor"],
        campaign_sha256=sha(root/"plan.json"),train=tr,weights_sha256=weights_sha256(model),
        support=stats,prior_fit_sha256=pl["uncalibrated"],stage=pl["phase"],diagnostic_ok=ok,work_s=round(time.monotonic()-t,2),**schedule)
    if credit["weights_sha256"]==pl["actor"]:raise ValueError("unchanged weights")
    resource_guard.poll(True);d.mkdir(exist_ok=False,parents=True)
    _commit_generation(newpath,model,opt,credit)
    print("committed",credit["checkpoint_sha256"],flush=True)
    del train_rows,test,opt,samples,graph,demo,aux_held,suffix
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
