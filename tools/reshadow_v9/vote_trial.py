"""One concise stage-3 election for a pinned single actor and rival. No training in this process."""
from __future__ import annotations
import argparse
from pathlib import Path
import time
import torch
from . import resource_guard
from .bridge_fit import actor,read,sha,write
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint
from .wave_client import run_v9_wave
from .fallback_vote import summarize,VERSION


def ballot(dll,out,net,other,dev,plan):
    return run_v9_wave(["dotnet",str(dll)],out/"wave",net,dev,opponent_model=other,
        mode="handoff",split="train",seed=plan["seed"],count=plan["starts"],lanes=plan["lanes"],
        workers=plan["workers"],solver_budget=plan["budget"],max_turn_span=plan["span"],
        tactical_margin=plan["margin"],stop_contrast=True,neural_meter=True,vote_fallback=True,
        conditional_redraw=True,ladder_window=64,ladder_cuts=1,k_schedule="1",max_action_budget=8192,
        record_natural_steps=False,amp_bf16=False,engine_lock=out/"runtime_v9.json")


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--dll",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True);args=ap.parse_args()
    out=args.out.resolve()
    plan=read(out/"plan.json")
    if (out!=args.out or (out/"wave").exists() or sha(args.dll)!=plan["engine"]
        or not torch.cuda.is_available() or plan["starts"]%272 or plan["round"]<1):
        raise ValueError("need new training cells and a pinned runtime")
    d=out.parent/plan["campaign"]/"group_C"/("gen_%03d"%plan["generation"])
    f=d/("v9_C_g%03d.pt"%plan["generation"])
    if (f.resolve()!=f or d.parents[1].parent!=out.parent or
        sha(f)!=plan["weights"] or read(d/"summary.json")["checkpoint_sha256"]!=plan["weights"]):
        raise ValueError("stale candidate")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    rival=actor(out.parent,dev)
    student,_=load_checkpoint(f,dev)
    student.eval().requires_grad_(False)
    x,y=weights_sha256(student),weights_sha256(rival)
    if x==y or x!=plan["actor"]:raise ValueError("incorrect electors")
    write(out/"locked.json",dict(candidate=x,opponent=y,plan=sha(out/"plan.json"),
          seed=plan["seed"],method=VERSION))
    t=time.monotonic()
    res,_=ballot(args.dll,out,student,rival,dev,plan)
    result=summarize(res,plan["starts"],plan["round"])
    result.update(actor=x,opponent=y,engine=plan["engine"],elapsed_s=round(time.monotonic()-t,2),
                  effective_only_for=plan["weights"],source={name:sha(out/name) for name in
                  ("wave/links.jsonl.gz","wave/visible.v9.gz","wave/wave_accounting.json",
                   "wave/models.json","wave/protocol.json","runtime_v9.json","plan.json","locked.json")})
    write(out/"outcome.json",result)
    print({k:v for k,v in result.items() if k not in ("source","actor","opponent")},flush=True)


if __name__=="__main__":main()
