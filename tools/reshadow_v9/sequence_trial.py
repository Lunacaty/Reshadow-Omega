"""One more generation of a single actor, bootstrapped from a trace checkpoint.
Stage-3 handoff permission is re-elected per actor, not carried across builds.
The incumbent and its challenger face the same incumbent on new development roots.
"""
from __future__ import annotations
from collections import Counter,defaultdict
from pathlib import Path
import argparse,copy,gc,math,time
import torch
from . import resource_guard
from .bridge_fit import read,sha,write,actor,ANCHOR
from .carry_line import fresh_vote,choose,evaluate
from .trace_trial import sweep
from .paired_evidence import weights_sha256
from .train_v9 import (_save_json,_commit_generation,_resume_generation,_replay_hashes,
    _cell_command,load_checkpoint,train_epoch_on_samples)
from .wave_client import save_three_part_records,run_v9_wave
from .losses import V9LossConfig


def prepare(samples,schedule,rho):
    """Don't mutate the original observations or terminal scores.
    An unresolved prefix retains only its actually known adjacent differences.
    """
    chains=defaultdict(list);out=[];stats=Counter()
    for row in samples:
        if not row.training_eligible or not 0<=row.parent_id<len(schedule):
            raise ValueError("invalid or reserved row")
        if not row.is_handoff:
            out.append(row);continue
        if row.a==row.b or row.b!=int(row.old_logits.argmax()) or row.arm_role!=0:
            raise ValueError("not the sampled autonomous baseline")
        item=copy.copy(row)
        out.append(item);chains[item.parent_id].append(item)
    for pid,m in enumerate(schedule):
        cuts=chains.get(pid,[])
        if m["at"]!=[s.k for s in cuts] or m["turns"]!=[s.turn for s in cuts] or m["shared"]:
            raise ValueError("wrong chain binding")
        if not cuts:continue
        stats["chains"]+=1;stats["pairs"]+=len(cuts)
        if any(s.baseline_role!=i+2 or (s.proposal_role!=i+3 if i+1<len(cuts)
                else s.proposal_role not in (0,1)) for i,s in enumerate(cuts)):
            raise ValueError("unmatched actions")
        if any(not math.isfinite(s.za+s.zb) for s in cuts):
            stats["incomplete"]+=1;continue
        scores=sweep([(s.za,s.zb)for s in cuts],rho)
        last=cuts[-1]
        for s,value in zip(cuts,scores,strict=True):
            if s.za!=value:stats["weighted"]+=1
            if s.za==s.zb and value!=s.zb:
                stats["later_plus" if value>s.zb else "later_minus"]+=1
                stats["later_across_turns"]+=int(last.turn>s.turn and last.za!=s.zb)
            s.za=value
    if not stats["weighted"]:raise ValueError("no actionable future")
    return out,dict(stats)


def acquire(root,d,model,opp,dev,dll,pl,g,prior,elected):
    # Use the inherited sampler but play in deployment precision. The optimizer
    # can still use bf16 without changing the collected decision labels.
    return run_v9_wave(["dotnet",str(dll)],d/"wave",model,dev,opponent_model=opp,
            mode="handoff",split="train",seed=pl["seed"]+1009*g,count=pl["starts"],
            lanes=pl["lanes"],workers=pl["workers"],solver_budget=pl["budget"],
            max_turn_span=pl["span"],tactical_margin=pl["margin"],k_schedule=",".join(
                str(v) for v in prior["next_k_grid"]),k_weights=prior["next_k_weights"],
            dependency_weights=prior["next_dependency_weights"],coverage_grid="1,4,8,16,24,32",
            cell_weights=_cell_command(prior["next_cell_weights"]),ladder_window=pl.get("window",12),
            ladder_cuts=pl.get("cuts",3),
            version_tag=g,elected_student=elected,record_natural_steps=True,
            max_action_budget=12288,amp_bf16=False,engine_cap=50000000,forward_cap=800000,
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
    fitting,stats=prepare(res.samples,c["ladder_rows"],pl["rho"])
    recs=save_three_part_records(d/"records",res.samples,res.finished,resumable_replay=True)
    inputs=_replay_hashes(d)
    schedule={k:prior[k] for k in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
    # Pin the collection before updating, independently of any later check.
    credit=dict(generation=g,group="C",campaign_sha256=sha(root/"plan.json"),parent_sha256=parent,
        window=pl.get("window",12),cuts=pl.get("cuts",3),
        parent_actor=before,anchor_weights_sha256=ANCHOR,controller=ballot_info["decision"],
        ballot_round=ballot_info["round"],wave_accounting=read(d/"wave/wave_accounting.json")|{"ladder_summary":lad},
        samples=len(res.samples),trace=stats,rho=pl["rho"],records=recs,replay_sha256=inputs,**schedule)
    write(d/"collected.json",credit)
    print("collected",g,stats,round(res.elapsed_sec,1),lad,"deferred",c["deferred_tactics"],flush=True)
    status("group_C_train",g,{"samples":len(res.samples)})
    lr=pl["lr"]
    for pg in opt.param_groups:pg["lr"]=lr
    seed=pl["seed"]+g*131;torch.manual_seed(seed)
    loss=V9LossConfig(eta=2.,wdl_weight=1.,kl_weight=.25,event_weight=.1,family_anchor_weight=3.)
    tr=train_epoch_on_samples(model,opt,graph,fitting,dev,loss,group_mode="C",
            batch_size=40,epochs=2,seed=seed,amp_bf16=True,max_updates=320,max_action_budget=12288)
    if tr["skipped_nonfinite"] or not tr["steps"]:raise ValueError("invalid update")
    model.eval();opt.zero_grad(set_to_none=True);model.invalidate_rule_cache()
    tr["gen_lr"]=lr
    credit.update(train=tr,weights_sha256=weights_sha256(model),work_s=round(time.monotonic()-t,2))
    if credit["weights_sha256"]==before:raise ValueError("unchanged generation")
    resource_guard.poll(True)
    _commit_generation(d/("v9_C_g%03d.pt"%g),model,opt,credit)
    print("committed",g,credit["checkpoint_sha256"],tr["steps"],tr["l_kl"],flush=True)
    return credit


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"]!="live-trace-v1"
          or pl["rho"]!=.75 or pl["lr"]!=8e-6 or pl["starts"]%272 or pl["validation"]%96
          or not 3<=g<65):raise ValueError("not a frozen trace schedule")
    if (pl.get("window",12),pl.get("cuts",3)) not in ((12,3),(20,5)):
        raise ValueError("unknown sequence budget")
    old=root.parent/pl["campaign"]
    origin=old/f"group_C/gen_{g-1:03d}"
    path=origin/f"v9_C_g{g-1:03d}.pt"
    if (path.resolve()!=path or path.parents[3]!=root.parent or sha(path)!=pl["weights"] or
        sha(origin/"summary.json")!=pl["file_summary"] or sha(old/"plan.json")!=pl["source_plan"]):
        raise ValueError("missing parent")
    dev=torch.device("cuda:0");resource_guard.configure(root,dev)
    ref,_=load_checkpoint(path,dev);ref.eval().requires_grad_(False)
    if weights_sha256(ref)!=pl["actor"]:raise ValueError("wrong parent")
    model,_=load_checkpoint(path,dev)
    opt=torch.optim.AdamW(model.parameters(),lr=pl["lr"],weight_decay=.01)
    prior=_resume_generation(path,dev,model,opt,group="C",generation=g-1,parent=pl["previous"],
                             campaign=pl["source_plan"])
    if not opt.state or weights_sha256(model)!=pl["actor"]:raise ValueError("wrong optimizer or actor")
    model.eval();fixed=actor(root.parent,dev)
    t=time.monotonic()
    def status(phase,g,extra=None):
        _save_json(root/"public.json",dict(phase=phase,generation=g,device=str(dev),
            elapsed_sec=round(time.monotonic()-t,1),group="C",**(extra or {})))
    print("connected",g,len(opt.state),pl["actor"],flush=True)
    status("group_C_vote",g-1)
    vote_dir=root/"vote"
    # The fallback ballot concerns the current actor, not the subsequent
    # learner. Reuse only a sealed ballot over this exact public protocol.
    if "reuse_ballot" in pl:
        previous=root.parent/pl["reuse_ballot"]
        vote_dir=previous/"vote"
        if (vote_dir.resolve()!=vote_dir or previous.parent!=root.parent or
                sha(vote_dir/"outcome.json")!=pl["ballot_sha"]):
            raise ValueError("wrong ballot origin")
        oldpl=read(previous/"plan.json")
        if any(oldpl[k]!=pl[k]for k in ("generation","actor","weights","budget","margin","span","engine")):
            raise ValueError("changed fallback task")
    if (vote_dir/"outcome.json").is_file():
        vote=read(vote_dir/"outcome.json")
        if any(sha(vote_dir/f)!=h for f,h in vote["source"].items()):raise ValueError("vote changed")
    else:
        vote=fresh_vote(vote_dir,dll,ref,fixed,dev,{**pl,"workers":pl["vote_workers"],"lanes":pl["vote_lanes"]},g-1,pl["weights"])
    choose(vote,pl["actor"],ANCHOR,pl["engine"],g-1,pl["weights"])
    print("vote",vote["decision"],vote["kinds"],vote["pure"]["net"],flush=True)
    status("preparing_train",g)
    if (root/"PAUSE_AFTER_COMMIT").exists():return
    # During the small ballot, allow the existing option study the larger
    # share. After that, do not compete with it for the main GPU batch.
    if pl.get("concurrent"):
        other=root.parent/pl["concurrent"]
        if other.resolve()!=other or other.parent!=root.parent or other.name!="v9_campaign_29_option":
            raise ValueError("wrong sibling")
        pid=int((other/"pid").read_text())
        deadline=time.monotonic()+230
        while not (other/"outcome.json").exists():
            if not (Path("/proc")/str(pid)).exists() or time.monotonic()>=deadline:
                raise RuntimeError("unsettled peer, preserve vote and recheck")
            time.sleep(4)
        torch.cuda.set_per_process_memory_fraction(.60,0)
    resource_guard.poll(True)
    d=root/"group_C"/f"gen_{g:03d}"
    if (d/"summary.json").exists():
        credit=_resume_generation(d/f"v9_C_g{g:03d}.pt",dev,model,opt,group="C",generation=g,
                         parent=pl["weights"],campaign=sha(root/"plan.json"))
        if weights_sha256(model)!=credit["weights_sha256"]:raise ValueError("stale student")
        model.eval()
    else:
        d.mkdir(parents=True,exist_ok=False)
        credit=train_one(root,d,model,opt,fixed,dll,pl,g,prior,pl["weights"],vote,dev,status)
    if (root/"PAUSE_AFTER_COMMIT").exists():return
    gc.collect();torch.cuda.empty_cache()
    status("group_C_eval",g)
    r=evaluate(root,d,d/"val",model,ref,dev,dll,pl,g,credit)
    pair={k:r[k] for k in ("improved","harmed","net","resolved","resolved_stratified_delta_ci95")}
    print("new vs previous",pair,flush=True)
    write(root/"outcome.json",dict(pair=pair,actor=pl["actor"],engine=pl["engine"],
        weights=credit["checkpoint_sha256"],vote=sha(vote_dir/"outcome.json"),
        support={f:sha(d/f) for f in ("collected.json","summary.json","paired.json")}))
    status("done",g,{"net":r["net"],"resolved":r["resolved"]})

if __name__=="__main__":main()
