"""Paired natural engine outcomes for rule motives, plans and board pressure. No deployment intervention."""
from pathlib import Path
import argparse
import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave
from .axis_evidence import Book

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="axis-program/1" or pl["budget"]<=0
            or pl["starts"]%272 or (d/"wave").exists()):raise ValueError("unbound trial")
    g=pl["generation"]
    p=d.parent/pl["campaign"]/("group_C/gen_%03d/v9_C_g%03d.pt"%(g,g))
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong starting network")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong owner")
    write(d/"public.json",dict(phase="axis_study",parents=pl["starts"],generation=g))
    print("matched AST programs",pl["starts"],flush=True)
    with Book(d)as book:
        r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,axis_sink=book,k_schedule="1",
        version_tag=g,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
        engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if r.samples or proto["roster_sha256"]!=ROSTER or proto["maturity"] or not proto["axis_program"] or proto["route_handoff"] or proto["resource_futures"] or proto["renew_timing"] or proto["bundle_practice"] or proto["plan_cross"] or proto["preparation_cross"] or proto["seed_domain"]!=0:
        raise ValueError("not a pure program study")
    models=read(d/"wave/models.json")["weights"]
    if models["student"]!=models["anchor"] or models["student"]!=pl["actor"]:
        raise ValueError("not a pure option experiment")
    if r.cost["complete_prefix"]!=pl["starts"]:raise ValueError("short wave")
    edges,groups=book.seal(r,read(d/"wave/isolated_arms.json")["rows"])
    write(d/"timing_links.json",edges)
    q=dict(counts=groups,catalog=proto["axis_catalog"],parents=pl["starts"],rows=len(book.links),network=r.cost["actual_policy_rows"],
           engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
           receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
               "timing_visible.gz","timing_links.json","wave/wave_accounting.json","wave/models.json","wave/isolated_arms.json"]})
    print("resolved",len(edges["traces"]),groups["pressure"],groups["local"],groups["persist"],flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))
if __name__=="__main__":main()
