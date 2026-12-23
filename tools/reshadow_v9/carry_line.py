"""Continue a sealed V9 actor including Adam state. Independent, reversible train-only votes;
bare actor eval vs the same founding checkpoint. No borrowed human games, proxy rewards,
hidden hand tags, or inference-time advisers. Safe checkpoints precede development matches.
"""
from __future__ import annotations
import argparse,gc,time,random
from pathlib import Path
import torch
import numpy as np
from . import resource_guard
from .bridge_fit import read,sha,write,actor,ANCHOR
from .bridge_trial import report
from .paired_evidence import weights_sha256
from .train_v9 import (_save_json,_commit_generation,_resume_generation,_replay_hashes,
    _cell_command,load_checkpoint,train_epoch_on_samples)
from .wave_client import save_three_part_records,run_v9_wave
from .losses import V9LossConfig
from .vote_trial import ballot
from .fallback_vote import summarize,tally,VERSION


def choose(result,student,anchor,engine,round_id,parent_weight):
    # A decision is not a global switch. Changing even one of these requires
    # collecting a new vote. An imported first-round *rejection* can only
    # choose the existing system, never grant authority on a different build.
    if (result["version"]!=VERSION or result["actor"]!=student or result["opponent"]!=anchor
        or result["effective_only_for"]!=parent_weight or result["round"]!=round_id
        or result["games"]!=272 or sum(result["kinds"].values())!=272
        or result["kinds"].get("disputed",0)!=result["pure"]["disputes"]
        or result["pure"]["decision"]!=result["decision"] or
        result["decision"] not in ("student","legacy")):
        raise ValueError("stale or incomplete ballot")
    if result["decision"]=="legacy":return False
    a=result["pure"]
    n=a["won"]+a["lost"]+a["missing"]
    if not (result["engine"]==engine and a["alpha"]==.05/(round_id*(round_id+1))
            and a["won"]+a["lost"]>=12 and a["net"]>a["missing"]
            and a["redraw_n"]>=.80*a["disputes"] and a["redraw_net"]>0
            and n+a["unchanged"]==a["disputes"] and all(a["checks"].values())
            and a["one_sided_p"]<=a["alpha"]):
        raise ValueError("invalid grant")
    import math
    p=sum(math.comb(n,k) for k in range(a["won"],n+1))/(1<<n)
    if abs(p-a["one_sided_p"])>1.e-12:raise ValueError("unmatched probability")
    return True


def fresh_vote(folder,dll,model,other,dev,plan,g,weight):
    folder.mkdir(exist_ok=False)
    x=weights_sha256(model);y=weights_sha256(other)
    v=dict(seed=plan["seed"]+72000+g*193,starts=272,budget=plan["budget"],
           span=plan["span"],margin=plan["margin"],lanes=plan["lanes"],workers=plan["workers"])
    write(folder/"plan.json",v)
    r,_=ballot(dll,folder,model,other,dev,v)
    s=summarize(r,272,g)
    s.update(actor=x,opponent=y,engine=plan["engine"],effective_only_for=weight,
             source={f:sha(folder/f) for f in ("wave/protocol.json","wave/wave_accounting.json",
                    "wave/links.jsonl.gz","wave/models.json","plan.json","runtime_v9.json")})
    write(folder/"outcome.json",s)
    return s


def first_input(jobs,pl,dev):
    d=jobs/pl["campaign"]/"group_C/gen_001"
    p=d/"v9_C_g001.pt"
    if (p.resolve()!=p or d.parents[1].parent!=jobs or sha(p)!=pl["weights"] or
            sha(d/"summary.json")!=pl["file_summary"]):
        raise ValueError("unverified founder")
    ref,_=load_checkpoint(p,dev);ref.eval().requires_grad_(False)
    if weights_sha256(ref)!=pl["actor"]:raise ValueError("wrong founder")
    model,_=load_checkpoint(p,dev)
    model.eval()
    opt=torch.optim.AdamW(model.parameters(),lr=pl["lr"][0],weight_decay=.01)
    closed=read(d/"summary.json")
    r=_resume_generation(p,dev,model,opt,group="C",generation=1,parent=ANCHOR,
                         campaign=closed["campaign_sha256"])
    if r["checkpoint_sha256"]!=pl["weights"] or not opt.state:
        raise ValueError("missing paired optimizer")
    v=jobs/pl["vote"]/"outcome.json"
    if v.resolve()!=v or v.parent.parent!=jobs or sha(v)!=pl["vote_sha"]:
        raise ValueError("wrong first ballot")
    result=read(v)
    if choose(result,pl["actor"],ANCHOR,pl["engine"],1,pl["weights"]):
        raise ValueError("first vote must be the original rejection")
    return ref,model,opt,r,result


def acquire(root,d,model,opp,dev,dll,pl,g,prior,elected):
    # G1 already committed the next sampler. Keep it fixed in this three-generation
    # trace rather than spending each generation on another full exit curve.
    return run_v9_wave(["dotnet",str(dll)],d/"wave",model,dev,opponent_model=opp,
            mode="handoff",split="train",seed=pl["seed"]+1009*g,count=pl["starts"],
            lanes=pl["lanes"],workers=pl["workers"],solver_budget=pl["budget"],
            max_turn_span=pl["span"],tactical_margin=pl["margin"],k_schedule=",".join(
                str(v) for v in prior["next_k_grid"]),k_weights=prior["next_k_weights"],
            dependency_weights=prior["next_dependency_weights"],coverage_grid="1,4,8,16,24,32",
            cell_weights=_cell_command(prior["next_cell_weights"]),ladder_window=12,ladder_cuts=3,
            version_tag=g,elected_student=elected,record_natural_steps=True,
            max_action_budget=12288,amp_bf16=True,engine_cap=50000000,forward_cap=800000,
            engine_lock=root/"runtime_v9.json")


def train_one(root,d,model,opt,opp,dll,pl,g,prior,parent,ballot_info,dev,status):
    before=weights_sha256(model)
    elected=choose(ballot_info,before,ANCHOR,pl["engine"],g-1,parent)
    t=time.monotonic()
    status("group_C_collect",g,{"teacher":"student" if elected else "legacy"})
    res,graph=acquire(root,d,model,opp,dev,dll,pl,g,prior,elected)
    c=res.cost;lad=c["ladder_summary"]
    if (c["complete_prefix"]!=pl["starts"] or c["fork_fallbacks"] or not lad["cross_turn_parents"]
        or not lad["fully_resolved_nonempty"] or not c["cross_turn_attempts"]
        or not elected and c["deferred_tactics"] or any(s.version!=g for s in res.samples)):
        raise ValueError("incomplete interventions")
    recs=save_three_part_records(d/"records",res.samples,res.finished,resumable_replay=True)
    inputs=_replay_hashes(d)
    schedule={k:prior[k] for k in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
    # Pin the collection before updating, independently of any later check.
    credit=dict(generation=g,group="C",campaign_sha256=sha(root/"plan.json"),parent_sha256=parent,
        parent_actor=before,anchor_weights_sha256=ANCHOR,controller=ballot_info["decision"],
        ballot_round=ballot_info["round"],wave_accounting=read(d/"wave/wave_accounting.json")|{"ladder_summary":lad},
        samples=len(res.samples),records=recs,replay_sha256=inputs,**schedule)
    write(d/"collected.json",credit)
    print("collected",g,round(res.elapsed_sec,1),lad,"deferred",c["deferred_tactics"],flush=True)
    status("group_C_train",g,{"samples":len(res.samples)})
    lr=pl["lr"][g-2]
    for pg in opt.param_groups:pg["lr"]=lr
    seed=pl["seed"]+g*131;torch.manual_seed(seed)
    loss=V9LossConfig(eta=2.,wdl_weight=1.,kl_weight=.25,event_weight=.1,family_anchor_weight=3.)
    tr=train_epoch_on_samples(model,opt,graph,res.samples,dev,loss,group_mode="C",
            batch_size=40,epochs=2,seed=seed,amp_bf16=True,max_updates=224,max_action_budget=12288)
    if tr["skipped_nonfinite"] or not tr["steps"]:raise ValueError("invalid update")
    model.eval();opt.zero_grad(set_to_none=True);model.invalidate_rule_cache()
    tr["gen_lr"]=lr
    credit.update(train=tr,weights_sha256=weights_sha256(model),work_s=round(time.monotonic()-t,2))
    if credit["weights_sha256"]==before:raise ValueError("unchanged generation")
    resource_guard.poll(True)
    _commit_generation(d/("v9_C_g%03d.pt"%g),model,opt,credit)
    print("committed",g,credit["checkpoint_sha256"],tr["steps"],tr["l_kl"],flush=True)
    return credit


def evaluate(root,folder,d,model,ref,dev,dll,pl,g,meta):
    receipt=folder/"paired.json"
    if receipt.is_file():
        result=read(receipt)
        if (result["candidate_hash"]!=meta["weights_sha256"] or result["control_hash"]!=pl["actor"]
            or result["n"]!=pl["validation"] or result["seed"]!=pl["seed"]+90000+g*503):
            raise ValueError("foreign validation result")
        return result
    seed=pl["seed"]+90000+g*503
    if d.exists():raise ValueError("unsealed development span: preserve, no re-run")
    res,_=run_v9_wave(["dotnet",str(dll)],d,model,dev,opponent_model=ref,
        mode="natural",split="val",count=pl["validation"],seed=seed,
        lanes=pl["lanes"],workers=pl["workers"],solver_budget=0,max_turn_span=0,
        bare_pair=True,amp_bf16=False,max_action_budget=12288,engine_lock=root/"runtime_v9.json",
        record_natural_steps=False)
    if res.samples:raise ValueError("mixed-in evaluation")
    r=report(d,pl["validation"],meta["weights_sha256"],pl["actor"])
    keys={a["opening_sha256"] for a in read(d/"isolated_arms.json")["rows"]}
    if len(keys)!=pl["validation"]:raise ValueError("overlapping evaluation openings")
    r.update(seed=seed,network_rows=res.cost["total_net_rows"],elapsed_s=round(res.elapsed_sec,2),
             support={name:sha(d/name) for name in ("wave_accounting.json","protocol.json","models.json","isolated_arms.json")})
    write(receipt,r)
    return r


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    if (root!=args.out or not torch.cuda.is_available() or sha(dll)!=pl["engine"] or
        len(pl["lr"])!=3 or pl["validation"]%96 or pl["starts"]%272 or pl["phase"]!="connected-v1"):
        raise ValueError("not the planned study")
    dev=torch.device("cuda:0")
    resource_guard.configure(root,dev)
    t=time.monotonic()
    def status(phase,g,extra=None):
        _save_json(root/"public.json",dict(phase=phase,generation=g,device=str(dev),
            elapsed_sec=round(time.monotonic()-t,1),group="C",**(extra or {})))
    status("restoring",1)
    ref,model,opt,prior,vote=first_input(root.parent,pl,dev)
    parent=pl["weights"]
    fixed=actor(root.parent,dev)
    log={}
    print("connected",parent,"adam",len(opt.state),flush=True)
    final="completed"
    for g in (2,3,4):
        folder=root/"group_C"/("gen_%03d"%g)
        path=folder/("v9_C_g%03d.pt"%g)
        resource_guard.poll(True)
        if path.exists() or (folder/"summary.json").exists():
            r=_resume_generation(path,dev,model,opt,group="C",generation=g,
                             parent=parent,campaign=sha(root/"plan.json"))
            if weights_sha256(model)!=r["weights_sha256"]:raise ValueError("bad checkpoint")
            model.eval()
        else:
            if folder.exists():raise ValueError("uncommitted generation: preserve its original collection")
            folder.mkdir(parents=True)
            r=train_one(root,folder,model,opt,fixed,dll,pl,g,prior,parent,vote,dev,status)
        parent=r["checkpoint_sha256"]
        gc.collect();torch.cuda.empty_cache()
        status("group_C_eval",g)
        result=evaluate(root,folder,folder/"val",model,ref,dev,dll,pl,g,r)
        log[str(g)]={k:result[k] for k in ("improved","harmed","net","resolved","resolved_stratified_delta_ci95")}
        print("paired",g,log[str(g)],flush=True)
        # Guard against compounding a clear regression. Never delete its weights.
        if (result["resolved"]!=pl["validation"] or
            (result["resolved_stratified_delta_ci95"][1]<0 and result["net"]<=-.02*pl["validation"])):
            final="hold";break
        status("group_C_vote",g)
        vdir=folder/"vote"
        if (vdir/"outcome.json").is_file():
            vote=read(vdir/"outcome.json")
            if any(sha(vdir/f)!=h for f,h in vote["source"].items()):raise ValueError("ballot drift")
        else:
            vote=fresh_vote(vdir,dll,model,fixed,dev,pl,g,parent)
        choose(vote,r["weights_sha256"],ANCHOR,pl["engine"],g,parent)
        print("ballot",g,vote["decision"],vote["pure"],flush=True)
        log[str(g)]["vote"]=vote["decision"]
        if (root/"PAUSE_AFTER_COMMIT").exists():
            final="paused";break
    _save_json(root/"outcome.json",dict(finish=final,last_generation=g,founder=pl["weights"],chain=log))
    status("done",g,{"finish":final})


if __name__=="__main__":main()
