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
from .support_fit import outcomes,train
from .rank_trial import terminal
from .train_v9 import _save_json,_resume_generation,_commit_generation,_restore_replay,load_checkpoint
from .paired_evidence import weights_sha256
from .carry_line import evaluate


def readiness(report):
    x=report["untouched"]
    return (x["natural"]>1000 and x["drift"]*20<=x["natural"] and
            x["win42"]>=1 and report["trained"]["win42"]>=4)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"]!="terminal-support/1" or g!=4 or
        len(pl["inputs"])!=2 or pl["rounds"]!=7 or pl["support_lr"]!=.0013 or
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
    status("group_C_train",menus=len(train_rows))
    tr=train(model,opt,graph,dev,train_rows,test,demo,aux_held,pl)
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
