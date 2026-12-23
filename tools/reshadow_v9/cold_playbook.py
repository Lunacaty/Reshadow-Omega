"""Fresh no-update cold natural starts. Static role table + public solve only ever affect owner."""
from .playbook_bank import Book
import argparse, json, math
from collections import Counter
from pathlib import Path
import torch
from . import resource_guard
from .bridge_fit import sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import _save_json
from .wave_client import run_v9_wave
from .model import ReshadowV9Model,V9ModelConfig

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True);args=ap.parse_args()
    d=args.out.resolve();pl=read(d/"plan.json")
    gate=pl["intervention"]=="requirement/1"
    if (d!=args.out or sha(args.dll)!=pl["engine"] or not (gate or pl["intervention"]=="cold-program/1") or
        pl["budget"]<=0 or pl["starts"]<=0 or not gate and pl["starts"]%272 or (d/"wave").exists()):
        raise ValueError("unbound trial")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    torch.manual_seed(pl["init_seed"])
    net=ReshadowV9Model(V9ModelConfig(rule_format="tree-v1",decision_cross=True)).to(dev)
    net.eval().requires_grad_(False)
    actor=weights_sha256(net)
    write(d/"public.json",dict(phase="full_program",parents=pl["starts"],generation=0))
    print("condition x4" if gate else "paired full programs x6",pl["starts"],actor,flush=True)
    with Book(d,guard=gate)as book:
        r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=net,
            mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
            solver_budget=pl["budget"],max_turn_span=0,playbook_sink=book,k_schedule="1",
            version_tag=0,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
            engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if (r.samples or proto["roster_sha256"]!=ROSTER or not proto["full_program"] or
        proto["maturity"] or proto["seed_domain"]!=0 or proto["axis_program"] or proto["cold_course"] or
        set(read(d/"wave/models.json")["weights"].values())!={actor}):raise ValueError("mixed treatments")
    if r.cost["complete_prefix"]!=pl["starts"]:raise ValueError("short wave")
    edges,groups,counts=book.seal(r,read(d/"wave/isolated_arms.json")["rows"])
    write(d/"timing_links.json",edges)
    if gate and (proto["mechanism_cells"]<=0 or pl["starts"]%proto["mechanism_cells"]):raise ValueError("unbalanced schedule")
    q=dict(counts=groups,activity=counts,actor=actor,catalog=proto["profiles"],parents=pl["starts"],
           rows=len(book.links),network=r.cost["actual_policy_rows"],
           engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
           receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
               "timing_visible.gz","timing_links.json","wave/wave_accounting.json","wave/models.json",
               "wave/isolated_arms.json","wave/profiles.json","wave/public_lines.jsonl.gz"]})
    print("resolved",len(edges["traces"]),groups,flush=True)
    write(d/"outcome.json",q)
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=0))
if __name__=="__main__":main()
