"""Train-only paired collection of terminal discrepancies, without ordinary teacher advice."""
from collections import defaultdict,Counter
import numpy as np
from .wave_client import save_three_part_records
from .train_v9 import _replay_hashes
from .bridge_fit import ANCHOR
from pathlib import Path
import argparse
import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave


def report(r,folder):
    c=r.cost;n=c["complete_prefix"];counters=Counter()
    if (not n or any(c[x]for x in ('fork_fallbacks','uniform_transitions','scheduled_transitions','deferred_tactics'))
            or len(c['terminal_calls'])!=n or len(c['terminal_offers'])!=n):
        raise ValueError("lost control")
    arms=defaultdict(dict)
    for entry in r.finished:
        roles=arms[entry["parent_id"]];role=entry["arm_role"]
        if role in roles:raise ValueError("duplicate arm")
        roles[role]=entry["score"]
    if len(arms)!=n:raise ValueError("incomplete denominators")
    samples=defaultdict(list)
    for s in r.samples:
        if not s.is_handoff or s.a==s.b or s.b!=int(s.old_logits.argmax()) or s.arm_role!=0:
            raise ValueError("not a real deviation")
        samples[s.parent_id].append(s)
    if set(s.visible_row for s in r.samples)!=set(range(len(r.samples))):
        raise ValueError("not the divergence tape")
    for i,(entry,asked,offered)in enumerate(zip(c["ladder_rows"],c["terminal_calls"],c["terminal_offers"],strict=True)):
        chain=samples[i]
        if len(chain)+entry["agree"]!=offered or [s.k for s in chain]!=entry["at"]:
            raise ValueError("unexplained proposal")
        counters["searched"]+=int(asked>0);counters["calls"]+=asked
        counters["proposed"]+=int(offered>0);counters["offers"]+=offered
        if not chain:continue
        counters["diverged"]+=1
        counters["same_turn"]+=int(len(set(entry["turns"]))==1)
        counters["multi"]+=int(len(chain)>1)
        z=[s.zb for s in chain]+[chain[-1].za]
        if not np.isfinite(z).all():
            counters["unknown"]+=1;continue
        counters["spine_win"]+=int(z[-1]==1)
        counters["direct"]+=int(z[1]>z[0])
        counters["rescued"]+=int(z[-1]>z[0])
        counters["harmed"]+=int(z[-1]<z[0])
        counters["needs_more"]+=int(z[-1]>z[0] and z[1]<=z[0])
        counters["already_won"]+=int(z[-1]==1 and z[0]==1)
    if read(folder/"wave/models.json")["visible_rows"]!=len(r.samples):
        raise ValueError("unbound sparse rows")
    return dict(counters)


def collect(dll,d,net,opp,dev,pl):
    return run_v9_wave(["dotnet",str(dll)],d/"wave",net,dev,opponent_model=opp,
        mode="handoff",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,terminal_only=True,k_schedule="1",
        version_tag=pl["generation"],ladder_window=64,ladder_cuts=12,record_natural_steps=False,
        max_action_budget=12288,amp_bf16=False,engine_cap=30000000,forward_cap=600000,
        engine_lock=d/"runtime_v9.json")[0]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="terminal-exits/1"
            or pl["starts"]%272 or (d/"wave").exists()):raise ValueError("unbound trial")
    g=pl["generation"]
    p=d.parent/pl["campaign"]/("group_C/gen_%03d/v9_C_g%03d.pt"%(g,g))
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong starting network")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong owner")
    write(d/"public.json",dict(phase="verified_suffixes",parents=pl["starts"],generation=g))
    print("terminal contrasts",pl["starts"],flush=True)
    r=collect(args.dll,d,net,opp,dev,pl)
    proto=read(d/"wave/protocol.json")
    if proto["roster_sha256"]!=ROSTER or not proto["terminal_only"] or proto["seed_domain"]!=0:
        raise ValueError("not the specified train wave")
    models=read(d/"wave/models.json")["weights"]
    if models["student"]!=pl["actor"] or models["opponent"]!=ANCHOR:
        raise ValueError("changed actor")
    counts=report(r,d)
    save_three_part_records(d/"records",r.samples,r.finished,resumable_replay=True)
    q=dict(counts=counts,parents=r.cost["complete_prefix"],samples=len(r.samples),generation=g,
           network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],
           summary=r.cost["ladder_summary"],seconds=r.elapsed_sec,actor=pl["actor"],
           replay_sha256=_replay_hashes(d),receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json",
                   "wave/protocol.json","wave/wave_accounting.json","wave/models.json","wave/links.jsonl.gz"]})
    print(counts,len(r.samples),q["seconds"],flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=q["parents"],generation=g))
if __name__=="__main__":main()
