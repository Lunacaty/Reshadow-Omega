"""Counterfactual continuation credit from the complete, sealed 26 train arms.

NO extra engine sampling for training, no validation/calibration data, no
terminal scores from other games. Only policy differences use this target;
the autonomous value and next-observation targets stay exactly as collected.
"""
from __future__ import annotations
import argparse,copy,time
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
import torch
from . import resource_guard
from .bridge_fit import sha,read,write,graph_for,ANCHOR,ROSTER,GRAPH,TREE
from .carry_line import first_input,evaluate
from .losses import V9LossConfig
from .paired_evidence import weights_sha256
from .schema import OBSERVATION_SCHEMA
from .train_v9 import _restore_replay,train_epoch_on_samples,_commit_generation,_save_json

SOURCE="v9_campaign_26_rate"
DIGEST="2d4aca2630b93558c8356314628bb45a3792fcfdcac398936362a799f8f9ae9d"
PROOF={"protocol":"ecc477d11c2565632b17908c1d980c4699fb1e58cc95055d95d714f8886721a6",
        "models":"a2804a76eca19ae3d628cb774f41ddfd6ce08bd7c3735715b018a15685761366",
        "wave_accounting":"12eb4dd5dff6ed9025956de3955c6d8c89cf80bc2705a8233af1d59deb5797cd"}


def sweep(chain,rho):
    """At each cut compute a convex mixture of playing 1, 2, ... more changes.

    As the nested arms share the same prefix, one-step outcome a[i]
    is exactly the next exit b[i+1]. Missing, shuffled or clipped chains
    must not silently become censored draws or cross-parent comparisons.
    """
    if not chain or not 0<=rho<=1:raise ValueError("empty or invalid horizon")
    tail=0.
    result=[]
    for i in reversed(range(len(chain))):
        a,b=chain[i]
        if a not in (0.,.5,1.) or b not in (0.,.5,1.) or i+1<len(chain) and a!=chain[i+1][1]:
            raise ValueError("unmatched terminal")
        target=a+rho*tail
        if not 0<=target<=1:raise ValueError("invalid nested mixture")
        result.append(target);tail=target-b
    return result[::-1]


def joint(rows,meta,excluded,schedule,rho):
    out=[]; forks=defaultdict(list);stats=Counter()
    if len(rows)!=len(meta["parent"]):raise ValueError("incomplete journal")
    for i,source in enumerate(rows):
        s=copy.copy(source);out.append(s)
        pid=s.parent_id-2_000_000
        if (not s.training_eligible or pid in excluded or not 0<=pid<len(schedule)
            or pid!=meta["parent"][i] or s.visible_row!=meta["visible_row"][i]
            or not np.isfinite(s.old_logits).all() or s.version!=2):
            raise ValueError("training exclusion or foreign row")
        s.parent_id=pid
        if s.is_handoff:
            if s.a==s.b or s.arm_role!=0 or s.b!=int(np.argmax(s.old_logits)) or not 0<=s.a<len(s.legal):
                raise ValueError("invalid divergence")
            s.baseline_role=int(meta["baseline_role"][i]);s.proposal_role=int(meta["proposal_role"][i])
            forks[pid].append(s)
    for pid,rec in enumerate(schedule):
        if pid in excluded:continue
        cuts=forks.get(pid,[])
        if rec["at"]!=[s.k for s in cuts] or rec["turns"]!=[s.turn for s in cuts] or rec["shared"]:
            raise ValueError("incomplete or shifted ladder")
        if not cuts:continue
        targets=sweep([(s.za,s.zb) for s in cuts],rho)
        for i,(s,target) in enumerate(zip(cuts,targets,strict=True)):
            if s.baseline_role!=2+i or (s.proposal_role!=3+i if i+1<len(cuts) else s.proposal_role not in (0,1)):
                raise ValueError("wrong intervention")
            stats["pairs"]+=1
            if s.za==s.zb and target!=s.zb:stats["later_plus" if target>s.zb else "later_minus"]+=1
            if target!=s.za:stats["weighted"]+=1
            # s is the private fitting copy; the source and raw receipt
            # retain the two true endpoint scores.
            s.za=target
    if not stats["weighted"]:raise ValueError("empty treatment")
    return out,dict(stats)


def restore(jobs,pl,model,dev):
    d=jobs/SOURCE/"group_C/gen_002";w=d/"wave";f=d/"collected.json"
    if d.resolve()!=d or sha(f)!=DIGEST:raise ValueError("unbound source")
    c=read(f)
    for k,h in PROOF.items():
        if sha(w/(k+".json"))!=h:raise ValueError("source manifest")
    p,r,a=(read(w/(k+".json")) for k in PROOF)
    if (c["parent_actor"]!=pl["actor"] or c["parent_sha256"]!=pl["weights"] or
        c["campaign_sha256"]!=sha(jobs/SOURCE/"plan.json") or c["generation"]!=2 or c["group"]!="C"
        or p["observation"]!=OBSERVATION_SCHEMA or p["split"]!="train" or p["mode"]!="handoff"
        or p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or a["fork_fallbacks"]
        or p["count"]!=1088 or r["accepted_parent_prefix"]!=a["complete_prefix"] or a["complete_prefix"]!=1088
        or r["weights"]!={"student":pl["actor"],"anchor":pl["actor"],"opponent":ANCHOR}
        or r["version"]!=2 or r["visible_format"]!="V9VIS007" or not p["ladder_cuts"]==3
        or sha(w/"rule_graph.json").upper()!=GRAPH or sha(w/"rule_tree.json").upper()!=TREE
        or sha(d/"diagnostics.json")!=c["exclusions_sha256"]):
        raise ValueError("source not suitable for this actor")
    excluded=set(read(d/"diagnostics.json")["exclude"])
    if len(excluded)!=136:raise ValueError("missing reserved parents")
    incoming=_restore_replay(d,c)
    with np.load(d/"records/handoff_meta.npz",allow_pickle=False) as raw:
        m={k:raw[k] for k in ("parent","visible_row","baseline_role","proposal_role")}
    train,stats=joint(incoming,m,excluded,a["ladder_rows"],pl["rho"])
    return train,stats,graph_for(w,p,model,dev),c


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"]!="trace-v1"
        or pl["rho"]!=.75 or pl["lr"]!=[8e-6] or pl["validation"]%96 or pl["seed"]==226317767
        or (root/"group_C").exists()):raise ValueError("invalid trial or existing result")
    dev=torch.device("cuda:0");resource_guard.configure(root,dev)
    ref,model,opt,prior,vote=first_input(root.parent,pl,dev)
    d=root/"group_C/gen_002";d.mkdir(parents=True)
    t=time.monotonic()
    def status(phase):
        _save_json(root/"public.json",dict(phase=phase,generation=2,device=str(dev),
                     elapsed_sec=round(time.monotonic()-t,1),group="C"))
    status("train_replay")
    train,stats,graph,c=restore(root.parent,pl,model,dev)
    print("nested",len(train),stats,len(opt.state),flush=True)
    credit=dict(generation=2,group="C",campaign_sha256=sha(root/"plan.json"),parent_sha256=pl["weights"],
        parent_actor=pl["actor"],anchor_weights_sha256=ANCHOR,source=SOURCE,source_collected=DIGEST,
        trace=stats,rho=pl["rho"],source_replay_sha256=c["replay_sha256"],samples=len(train),
        **{k:c[k] for k in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")})
    write(d/"collected.json",credit)
    loss=V9LossConfig(eta=2.,wdl_weight=1.,kl_weight=.25,event_weight=.1,family_anchor_weight=3.)
    status("group_C_train")
    lr=pl["lr"][0]
    for pg in opt.param_groups:pg["lr"]=lr
    seed=226317767+262
    epochs=[];n=0
    for i in range(2):
        torch.manual_seed(seed+i)
        s=train_epoch_on_samples(model,opt,graph,train,dev,loss,group_mode="C",
              batch_size=40,epochs=1,seed=seed+i,amp_bf16=True,max_updates=224-n,max_action_budget=12288)
        if s["skipped_nonfinite"] or s["steps"]!=87:raise ValueError("invalid update")
        epochs.append(s);n+=s["steps"]
        model.eval();opt.zero_grad(set_to_none=True);model.invalidate_rule_cache()
        print("trace epoch",i,n,s["l_pair"],s["l_kl"],flush=True)
        resource_guard.poll(True)
    tr={**epochs[-1],"steps":n,"gen_lr":lr,"epochs":epochs}
    for k in ("l_kl","l_pair","l_family","loss","l_wdl","l_event"):
        tr[k]=sum(x[k]*x["steps"] for x in epochs)/n
    credit.update(train=tr,weights_sha256=weights_sha256(model),work_s=round(time.monotonic()-t,2))
    if credit["weights_sha256"]==pl["actor"]:raise ValueError("unchanged actor")
    _commit_generation(d/"v9_C_g002.pt",model,opt,credit)
    print("committed",credit["checkpoint_sha256"],flush=True)
    status("group_C_eval")
    score=evaluate(root,d,d/"val",model,ref,dev,dll,pl,2,credit)
    value={k:score[k] for k in ("improved","harmed","net","resolved","resolved_stratified_delta_ci95")}
    print("trace vs G1",value,flush=True)
    write(root/"outcome.json",dict(pair=value,source=DIGEST,trace=stats,engine=pl["engine"],
          weights=credit["checkpoint_sha256"],support={f:sha(d/f) for f in ("collected.json","summary.json","paired.json")}))
    status("done")

if __name__=="__main__":main()
