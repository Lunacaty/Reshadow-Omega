"""Controlled optimizer contrast. Collect exactly one fresh wave. Both rates
get the same training parents, starting state, step limit, and row order.
Predictive probes are training-domain parents disjoint from both fits.
Only the preregistered half-rate actor encounters an independent val schedule.
"""
from __future__ import annotations
import argparse,gc,time
from pathlib import Path
import torch
import numpy as np
from . import resource_guard
from .bridge_fit import read,sha,write,actor,ANCHOR
from .paired_evidence import weights_sha256
from .train_v9 import (_save_json,_commit_generation,_replay_hashes,
    _build_balanced_pair_value_batches,train_epoch_on_samples)
from .wave_client import save_three_part_records,collate_samples_to_batch
from .losses import V9LossConfig,compute_v9_loss
from .carry_line import first_input,acquire,evaluate,choose

def partition(data,pids):
    training=[s for s in data if s.parent_id not in pids]
    reserve=[s for s in data if s.parent_id in pids]
    if not training or not reserve or any(not s.training_eligible for s in training):
        raise ValueError("empty fit partition or nontraining row")
    if {s.parent_id for s in training} & {s.parent_id for s in reserve}:
        raise ValueError("a held parent entered training")
    return training,reserve

@torch.no_grad()
def inspect(held,model,graph,dev,loss):
    model.eval();model.invalidate_rule_cache()
    totals={};by_kind=np.zeros((9,9),dtype=np.int64)
    n=decisive=unpaired=right=pairs=groups=0
    for rows in held:
        b=collate_samples_to_batch(rows,device=dev,spec=model.spec)
        out=model.forward(graph,b,use_rule_cache=True)
        losses=compute_v9_loss(logits=out["logits"],legal=b.legal,old_logits=b.old_logits,
            legal_valid=b.legal_valid,wdl=out["wdl"],a=b.a,b=b.b,za=b.za,zb=b.zb,
            parent=b.parent,pair_mask=b.pair_mask,value_mask=b.value_mask,
            event_pred=out["event_pred"], event_target=b.event_target,event_mask=b.event_target_mask,cfg=loss)
        for k in ("loss","l_pair","l_wdl","l_kl","l_family"):
            v=float(losses[k])
            if not np.isfinite(v):raise ValueError("non-finite diagnostic")
            totals[k]=totals.get(k,0.)+v
        groups+=1
        pred=out["logits"].float().detach().cpu().numpy()
        for i,s in enumerate(rows):
            scores=pred[i,:len(s.legal)]
            if not np.isfinite(scores).all():raise ValueError("illegal prediction")
            a=int(s.old_logits[:len(scores)].argmax());p=int(scores.argmax())
            ca,cp=[int(s.legal[j,:9].argmax()) for j in (a,p)]
            by_kind[ca,cp]+=1;n+=1
            if not s.is_handoff:continue
            if not np.isfinite(s.za-s.zb):unpaired+=1;continue
            pairs+=1
            if s.za!=s.zb:
                decisive+=1
                right+=int((scores[s.a]-scores[s.b])*(s.za-s.zb)>0)
    if not n or not groups:raise ValueError("empty probe")
    return dict(n=n,parents=len({s.parent_id for g in held for s in g}),pairs=pairs,
                decisive=decisive,aligned=right,unresolved=unpaired,
                class_changes=int(n-np.trace(by_kind)),family_transitions=by_kind.tolist(),
                fixed_batch_means={k:v/groups for k,v in totals.items()})

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    if (root!=args.out or not torch.cuda.is_available() or sha(dll)!=pl["engine"] or
        pl["lr"]!=[1.6e-5,8e-6] or pl["phase"]!="rate-v1" or pl["starts"]%272 or
        pl["validation"]%96 or pl["develop"]!="half" or (root/"group_C").exists()):
        raise ValueError("unrecognized experiment or existing run")
    dev=torch.device("cuda:0");resource_guard.configure(root,dev)
    t=time.monotonic()
    def status(phase,**extra):
        _save_json(root/"public.json",dict(phase=phase,generation=2,device=str(dev),
                     elapsed_sec=round(time.monotonic()-t,1),group="C",**extra))
    status("restoring")
    ref,model,opt,prior,vote=first_input(root.parent,pl,dev)
    fixed=actor(root.parent,dev)
    if choose(vote,pl["actor"],ANCHOR,pl["engine"],1,pl["weights"]):
        raise ValueError("not authorized by this engine")
    d=root/"group_C/gen_002";d.mkdir(parents=True)
    # Parent IDs chosen without seeing any responses, labels or card identities.
    seed=pl["seed"]+262
    pids=set(np.random.default_rng(seed).permutation(pl["starts"])[:pl["starts"]//8].tolist())
    write(d/"diagnostics.json",dict(exclude=sorted(pids),training_only=True,source="new-engine"))
    print("start new engine",pl["starts"],len(opt.state),"excluded",len(pids),flush=True)
    status("group_C_collect",teacher="legacy")
    res,graph=acquire(root,d,model,fixed,dev,dll,pl,2,prior,False)
    c=res.cost;lad=c["ladder_summary"]
    if (c["complete_prefix"]!=pl["starts"] or c["fork_fallbacks"] or not lad["cross_turn_parents"]
        or not lad["fully_resolved_nonempty"] or not c["cross_turn_attempts"]
        or c["deferred_tactics"] or any(s.version!=2 for s in res.samples)):
        raise ValueError("incomplete interventions")
    train,reserve=partition(res.samples,pids)
    held=_build_balanced_pair_value_batches(reserve,32,12288,np.random.default_rng(seed+1),"C")
    train_finished=[x for x in res.finished if x["parent_id"] not in pids]
    recs=save_three_part_records(d/"records",train,train_finished,resumable_replay=True)
    schedule={k:prior[k] for k in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
    credit=dict(generation=2,group="C",campaign_sha256=sha(root/"plan.json"),parent_sha256=pl["weights"],
        parent_actor=pl["actor"],anchor_weights_sha256=ANCHOR,controller=vote["decision"],
        ballot_round=1,wave_accounting=read(d/"wave/wave_accounting.json")|{"ladder_summary":lad},
        samples=len(train),records=recs,replay_sha256=_replay_hashes(d),
        exclusions_sha256=sha(d/"diagnostics.json"),**schedule)
    write(d/"collected.json",credit)
    print("fresh",round(res.elapsed_sec,1),lad,"fit",len(train),"held",len(reserve),flush=True)
    loss=V9LossConfig(eta=2.,wdl_weight=1.,kl_weight=.25,event_weight=.1,family_anchor_weight=3.)
    start=inspect(held,ref,graph,dev,loss)
    write(d/"drift_start.json",start)
    for index,label in enumerate(("full","half")):
        if index:
            del model,opt;gc.collect();torch.cuda.empty_cache()
            _,model,opt,_,_=first_input(root.parent,pl,dev)
        if weights_sha256(model)!=pl["actor"]:raise ValueError("foreign actor")
        rate=pl["lr"][index]
        for pg in opt.param_groups:pg["lr"]=rate
        status("group_C_train",schedule=label)
        trace=[];epochs=[];n=0
        for epoch in range(2):
            torch.manual_seed(seed+epoch)
            stats=train_epoch_on_samples(model,opt,graph,train,dev,loss,group_mode="C",
                  batch_size=40,epochs=1,seed=seed+epoch,amp_bf16=True,
                  max_updates=224-n,max_action_budget=12288)
            if stats["skipped_nonfinite"] or not stats["steps"]:raise ValueError("invalid update")
            epochs.append(stats);n+=stats["steps"]
            model.eval();opt.zero_grad(set_to_none=True);model.invalidate_rule_cache()
            trace.append(inspect(held,model,graph,dev,loss))
            print("drift",label,epoch+1,n,trace[-1]["class_changes"],trace[-1]["fixed_batch_means"],flush=True)
            resource_guard.poll(True)
        report=dict(lr=rate,start=pl["actor"],actor=weights_sha256(model),epochs=epochs,held=trace)
        write(d/("drift_"+label+".json"),report)
        if not index:
            full_steps=[x["steps"] for x in epochs]
            # Only publish optimizer + actor for the pre-registered branch.
            continue
        if full_steps!=[x["steps"] for x in epochs]:raise ValueError("step mismatch")
        tr={**epochs[-1],"steps":n,"gen_lr":rate,"epochs":epochs}
        for k in ("l_kl","l_pair","l_family","loss","l_wdl","l_event"):
            tr[k]=sum(x[k]*x["steps"] for x in epochs)/n
        credit.update(train=tr,weights_sha256=report["actor"],work_s=round(time.monotonic()-t,2))
        if credit["weights_sha256"]==pl["actor"]:raise ValueError("unchanged actor")
        _commit_generation(d/"v9_C_g002.pt",model,opt,credit)
        print("committed",credit["checkpoint_sha256"],flush=True)
    gc.collect();torch.cuda.empty_cache()
    status("group_C_eval")
    score=evaluate(root,d,d/"val",model,ref,dev,dll,pl,2,credit)
    value={k:score[k] for k in ("improved","harmed","net","resolved","resolved_stratified_delta_ci95")}
    print("half vs G1",value,flush=True)
    write(root/"outcome.json",dict(pair=value,fixed="half",engine=pl["engine"],
          weights=credit["checkpoint_sha256"],support={f:sha(d/f) for f in ("collected.json","summary.json",
                "paired.json","drift_full.json","drift_half.json","drift_start.json","diagnostics.json")}))
    status("done",resolved=score["resolved"])

if __name__=="__main__":main()
