"""One isolated challenger on an existing generation's exact *training* records.

The original generation and all validation/eval files remain untouched. Only
the standalone student's actor and Adam are published; the auxiliary decoder
is a training scaffold and is never consumed in play.
"""
from pathlib import Path
import argparse
import gc
import time
import torch
import numpy as np
from . import resource_guard
from .bridge_fit import read,write,sha,ANCHOR,ROSTER,graph_for
from .train_v9 import (_restore_replay,load_checkpoint,_resume_generation,
    _commit_generation,_save_json,train_epoch_on_samples)
from .sequence_trial import prepare
from .carry_line import evaluate
from .response_pair import responses,Response
from .prefix_credit import targets,Prefix,diagnose
from .paired_evidence import weights_sha256
from .losses import V9LossConfig


def replay(origin,pl,g):
    for name,h in pl["training_receipts"].items():
        if name not in ("collected.json","wave/models.json","wave/protocol.json",
                        "wave/links.jsonl.gz") or sha(origin/name)!=h:
            raise ValueError("wrong replay file")
    if len(pl["training_receipts"])!=4:raise ValueError("incomplete training references")
    c=read(origin/"collected.json")
    p=read(origin/"wave/protocol.json")
    proof=read(origin/"wave/models.json")
    if (c["generation"]!=g or c["group"]!="C" or c["campaign_sha256"]!=pl["train_plan"]
        or c["parent_sha256"]!=pl["weights"] or c["parent_actor"]!=pl["actor"]
        or c["anchor_weights_sha256"]!=ANCHOR or proof["weights"]["student"]!=pl["actor"]
        or proof["weights"]["opponent"]!=ANCHOR or proof["version"]!=g
        or proof["accepted_parent_prefix"]!=pl["starts"] or c["rho"]!=pl["rho"]
        or p["split"]!="train" or p["mode"]!="handoff" or p["conditional_redraw"]
        or p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or not p["ladder"]
        or p["seed"]!=pl["train_seed"]+1009*g or p["count"]!=pl["starts"]
        or p["step_limit"]<=0):
        raise ValueError("not the locked training distribution")
    for file,key in [("rule_tree","rule_tree_sha256"),("rule_graph","graph_sha256")]:
        if sha(origin/("wave/"+file+".json"))!=p[key].lower():raise ValueError("wrong public rules")
    samples=_restore_replay(origin,c)
    with np.load(origin/"records/handoff_meta.npz",allow_pickle=False) as meta:
        for i,s in enumerate(samples):
            s.parent_id-=g*1000000
            if s.is_handoff:
                s.baseline_role=int(meta["baseline_role"][i])
                s.proposal_role=int(meta["proposal_role"][i])
    labels,counts=(targets(samples) if pl["phase"]=="path-margin/1" else
                   responses(origin/"wave",samples))
    fitted,stats=prepare(samples,c["wave_accounting"]["ladder_rows"],c["rho"])
    if stats!=c["trace"] or counts["asked"]!=stats["pairs"]:raise ValueError("mismatched replay")
    return c,p,fitted,labels,counts


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    whole=pl["phase"]=="path-margin/1"
    if (root!=args.out or sha(dll)!=pl["engine"] or not (whole or pl["phase"]=="response-pair/1")
        or pl["rho"]!=.75 or pl["lr"]!=8e-6 or pl["starts"]%272 or pl["validation"]%96
        or pl["response_weight"]!=(.35 if whole else .12) or not 3<=g<65):
        raise ValueError("wrong schedule")
    old=root.parent/pl["campaign"];before=old/("group_C/gen_%03d"%(g-1))
    path=before/("v9_C_g%03d.pt"%(g-1))
    supplied=root.parent/pl["train_campaign"];origin=supplied/("group_C/gen_%03d"%g)
    if (path.resolve()!=path or path.parents[3]!=root.parent or sha(path)!=pl["weights"] or
        sha(before/"summary.json")!=pl["file_summary"] or sha(old/"plan.json")!=pl["source_plan"] or
        origin.resolve()!=origin or origin.parents[2]!=root.parent or sha(supplied/"plan.json")!=pl["train_plan"]):
        raise ValueError("missing upstream")
    train=read(supplied/"plan.json")
    if any(train[n]!=pl[n] for n in ("actor","generation","weights","engine","starts","lr","rho")) or train["seed"]!=pl["train_seed"]:
        raise ValueError("different control")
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
    if (d/"summary.json").is_file():
        credit=_resume_generation(newpath,dev,model,opt,group="C",generation=g,
            parent=pl["weights"],campaign=sha(root/"plan.json"))
        if weights_sha256(model)!=credit["weights_sha256"]:raise ValueError("stale challenger")
    else:
        status("path_bind" if whole else "response_construct")
        c,p,samples,labels,counts=replay(origin,pl,g)
        print("binding",len(opt.state),len(samples),counts,flush=True)
        graph=graph_for(origin/"wave",p,model,dev)
        aux=(Prefix(labels,pl["response_weight"]) if whole else
             Response(labels,model.cfg.state_dim,dev,pl["response_weight"]))
        for group in opt.param_groups:group["lr"]=pl["lr"]
        seed=pl["train_seed"]+131*g
        torch.manual_seed(seed)
        loss=V9LossConfig(eta=2.,wdl_weight=1.,kl_weight=.25,event_weight=.1,family_anchor_weight=3.)
        status("group_C_train",samples=len(samples),response_pairs=len(labels))
        tr=train_epoch_on_samples(model,opt,graph,samples,dev,loss,group_mode="C",
            batch_size=40,epochs=2,seed=seed,amp_bf16=True,max_updates=320,
            max_action_budget=12288,paired_response=aux)
        if tr["skipped_nonfinite"] or tr["steps"]!=pl["schedule_steps"] or not aux.steps or aux.n!=2*len(labels):
            raise ValueError("changed update exposure")
        tr["gen_lr"]=pl["lr"]
        counts.update(steps=aux.steps,exposure=aux.n,mean_huber=aux.total/aux.steps)
        model.eval();opt.zero_grad(set_to_none=True);model.invalidate_rule_cache()
        if whole:
            counts["on_training_menus"]=diagnose(model,graph,dev,samples,labels)
            counts["mean_regret"]=counts.pop("mean_huber")
            model.invalidate_rule_cache()
        if weights_sha256(model) in (pl["actor"],pl["twin"]):raise ValueError("no actual intervention")
        credit={n:c[n] for n in ("generation","group","parent_sha256","parent_actor","anchor_weights_sha256",
            "trace","rho","samples","next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
        credit.update(train=tr,weights_sha256=weights_sha256(model),response=counts,
            auxiliary=pl["phase"],work_s=round(time.monotonic()-t,2),
            source_receipt=pl["training_receipts"],used_replay=pl["train_campaign"],source_replay_sha256=c["replay_sha256"],
            campaign_sha256=sha(root/"plan.json"))
        resource_guard.poll(True)
        d.mkdir(exist_ok=False,parents=True)
        _commit_generation(newpath,model,opt,credit)
        print("committed",credit["checkpoint_sha256"],counts,tr["steps"],flush=True)
        del samples,labels,graph,aux
    if (root/"PAUSE_AFTER_COMMIT").exists():return
    model.eval().requires_grad_(False)
    del opt
    gc.collect();torch.cuda.empty_cache()
    status("group_C_eval")
    refpath=origin/("v9_C_g%03d.pt"%g) if pl["ref"]==pl["twin"] else path
    if refpath.resolve()!=refpath or sha(refpath)!=pl["control_file"]:raise ValueError("wrong reference file")
    ref,_=load_checkpoint(refpath,dev);ref.eval().requires_grad_(False)
    if weights_sha256(ref)!=pl["ref"]:raise ValueError("wrong frozen actor")
    result=evaluate(root,d,d/"val",model,ref,dev,dll,{**pl,"actor":pl["ref"]},g,credit)
    pair={k:result[k] for k in ("improved","harmed","net","resolved","resolved_stratified_delta_ci95")}
    write(root/"outcome.json",dict(pair=pair,ref=pl["ref"],engine=pl["engine"],
        weights=credit["checkpoint_sha256"],response=credit["response"],
        support={f:sha(d/f) for f in ("summary.json","paired.json")}))
    print("unassisted",pair,flush=True)
    status("done",net=pair["net"],resolved=pair["resolved"])


if __name__=="__main__":main()
