"""Train-domain graph opportunities with matched autonomous/assisted tails. No deployment intervention."""
from pathlib import Path
import argparse
import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave
from .supply_bank import Book

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="supply/1" or pl["budget"]<=0
            or pl["starts"]%272 or (d/"wave").exists()):raise ValueError("unbound trial")
    g=pl["generation"]
    p=d.parent/pl["campaign"]/("group_C/gen_%03d/v9_C_g%03d.pt"%(g,g))
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong starting network")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong owner")
    write(d/"public.json",dict(phase="route_options",parents=pl["starts"],generation=g))
    print("public route options: none/A/B/AB x unassisted/assisted",pl["starts"],flush=True)
    with Book(d)as book:
        r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,maturity=True,bundle_sink=book,supply_pair=True,k_schedule="1",
        version_tag=g,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
        engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if r.samples or proto["roster_sha256"]!=ROSTER or not proto["maturity"] or proto["resource_futures"] or proto["renew_timing"] or not proto["bundle_practice"] or not proto["supply_pair"] or proto["plan_cross"] or proto["preparation_cross"] or proto["seed_domain"]!=0:
        raise ValueError("not a pure timing study")
    models=read(d/"wave/models.json")["weights"]
    if models["student"]!=models["anchor"] or models["student"]!=pl["actor"]:
        raise ValueError("not a pure option experiment")
    if r.cost["complete_prefix"]!=pl["starts"]:raise ValueError("short wave")
    edges,groups=book.seal(r)
    if "total" not in groups:raise ValueError("no clean comparisons")
    write(d/"timing_links.json",edges)
    q=dict(counts=groups,parents=pl["starts"],rows=len(book.rows),rescued_steps=len(book.helps),network=r.cost["actual_policy_rows"],
           engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
           receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
               "timing_visible.gz","finish_visible.gz","timing_links.json","wave/wave_accounting.json","wave/models.json"]})
    print("resolved",len(edges["plans"]),groups["total"],flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))
if __name__=="__main__":main()
