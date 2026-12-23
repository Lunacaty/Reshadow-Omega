"""A new optimization stage in the original student; no extra policy at play."""
from pathlib import Path
import gc,time,argparse
import torch
from . import resource_guard
from .bridge_fit import read,sha,write,graph_for
from .response_trial import replay
from .score_window import cache,fit,partition
from .train_v9 import load_checkpoint,_resume_generation,_commit_generation,_save_json
from .paired_evidence import weights_sha256
from .carry_line import evaluate


def readiness(v):
    # Refuse to pay for a 1,152-pair gate if the training rescue is rote
    # or if it is bought by destroying held-out ordinary choices.
    return (v["trained"]["chain"]>=3 and v["untouched"]["chain"]>=1
            and v["untouched"]["lost"]*10<=v["untouched"]["defence"]
            and v["untouched"]["drift"]*20<=v["untouched"]["natural"])


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"] not in ("readout/1","condition/1") or g!=4 or
        len(pl["inputs"])!=2 or pl["inputs"][0]["train_seed"]==pl["inputs"][1]["train_seed"] or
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
    rows=[];blocks=[];stats={};schedule=None
    if d.exists():raise ValueError("not a new stage")
    for record in pl["inputs"]:
        key=record["train_campaign"]
        staging=root.parent/key;origin=staging/"group_C/gen_004"
        if (origin.resolve()!=origin or origin.parents[2]!=root.parent or key in stats or
            sha(staging/"plan.json")!=record["train_plan"]):
            raise ValueError("foreign campaign")
        src=read(staging/"plan.json")
        if (src["seed"]!=record["train_seed"] or any(pl[k]!=src[k]for k in
             ("engine","starts","generation","actor","weights","lr","rho"))):
            raise ValueError("incompatible replay")
        status("cache_menus",source=key)
        c,p,samples,labels,summary=replay(origin,{**pl,**record,"phase":"path-margin/1"},g)
        schedule={n:c[n]for n in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
        graph=graph_for(origin/"wave",p,model,dev)
        group,features,peak=cache(model,graph,dev,key,samples,labels)
        rows.extend(group);blocks.append(features)
        stats[key]={"menus":len(group),"actions":len(features),"error":peak,"counts":summary}
        print("cached",key,stats[key],flush=True)
        del samples,graph,c,labels,features,group
        gc.collect();torch.cuda.empty_cache()
    a,b=partition(rows,torch.cat(blocks))
    del blocks
    if len(a.table)+len(b.table)!=len(rows):raise ValueError("split mismatch")
    status("readout_fit",menus=len(rows))
    torch.manual_seed(pl["seed"])
    if pl["phase"]=="condition/1":
        from .score_condition import fit as update
    else:update=fit
    tr=update(model,opt,a,b)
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
    del a,b,opt,rows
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
