"""One deployable V9 actor, learning realized ordinal decisions from complete sibling pairs."""
from __future__ import annotations
from pathlib import Path
import argparse, dataclasses, time, random
import numpy as np
import torch
from .bridge_fit import read,sha,write
from .bridge_trial import report
from . import resource_guard
from .decision_replay import restore
from .losses import V9LossConfig
from .paired_evidence import weights_sha256
from .train_v9 import _commit_generation,train_epoch_on_samples,load_checkpoint
from .wave_client import run_v9_wave


def do_fit(out,pl,dev,control,control_digest):
    root=out/"group_C/gen_001"
    root.mkdir(parents=True,exist_ok=False)
    t=time.monotonic()
    model,_=load_checkpoint(control,dev)
    if weights_sha256(model)!=control_digest:raise ValueError("wrong input")
    graph,samples,stats=restore(out.parent,control_digest,model,dev,pl["sources"])
    defaults=pl["train"]
    cfg=V9LossConfig(realized_margin=defaults["margin"],kl_weight=defaults["trust"],
            family_anchor_weight=defaults["family"],wdl_weight=defaults["wdl"],
            event_weight=defaults["event"])
    opt=torch.optim.AdamW(model.parameters(),lr=defaults["lr"],weight_decay=.01)
    print("input", stats, "rows",len(samples),flush=True)
    steps=train_epoch_on_samples(model,opt,graph,samples,dev,cfg,group_mode="C",
                batch_size=defaults["batch"],epochs=defaults["epochs"],grad_clip=1.,
                seed=defaults["seed"],amp_bf16=True,max_action_budget=8192,max_updates=256)
    if steps["skipped_nonfinite"] or steps["steps"]>=256 or not steps["steps"]:
        raise ValueError("incomplete update")
    if steps["unique_parents"]!=len({s.parent_id for s in samples}):
        raise ValueError("source parent dropped")
    model.eval().requires_grad_(False)
    digest=weights_sha256(model)
    if digest==control_digest: raise ValueError("unchanged actor")
    receipt=dict(group="C",generation=1,parent_sha256=control_digest,campaign_sha256=sha(out/"plan.json"),
                 weights_sha256=digest,train=steps,loss_config=dataclasses.asdict(cfg),sources=pl["sources"],
                 input_stats=stats,elapsed_s=round(time.monotonic()-t,2),samples=len(samples))
    resource_guard.poll(True)
    _commit_generation(root/"v9_C_g001.pt",model,opt,receipt)
    print("sealed",receipt["checkpoint_sha256"],steps["steps"],steps["pair_samples"],
          steps["l_kl"],receipt["elapsed_s"],flush=True)
    return model,digest


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--dll",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args();out=args.out.resolve()
    pl=read(out/"plan.json")
    if (out!=args.out or (out/"group_C").exists() or (out/"val").exists()
            or sha(args.dll)!=pl["engine"] or not torch.cuda.is_available()):
        raise ValueError("wrong runtime or previously opened campaign")
    path=out.parent/pl["campaign"]/"group_C"/("gen_%03d"%pl["generation"])
    parent_path=path/("v9_C_g%03d.pt"%pl["generation"])
    if (parent_path.resolve()!=parent_path or path.parents[1].parent!=out.parent or
        pl["weights"]!=sha(parent_path) or pl["weights"]!=read(path/"summary.json")["checkpoint_sha256"]):
        raise ValueError("teacher-free reference changed")
    dev=torch.device("cuda:0")
    resource_guard.configure(out,dev)
    seed=pl["train"]["seed"]; random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    control,_=load_checkpoint(parent_path,dev)
    control.eval().requires_grad_(False)
    y=weights_sha256(control)
    if y!=pl["owner"]:raise ValueError("wrong policy trained the records")
    t=time.monotonic()
    candidate,x=do_fit(out,pl,dev,parent_path,y)
    torch.cuda.empty_cache()
    write(out/"locked.json",dict(method="realized-rank/1",candidate=x,control=y,
                                 starts=pl["starts"],seed=pl["seed"]))
    res,_=run_v9_wave(["dotnet",str(args.dll)],out/"val",candidate,dev,
                mode="natural",split="val",count=pl["starts"],seed=pl["seed"],
                lanes=pl["lanes"],workers=pl["workers"],solver_budget=0,max_turn_span=0,
                opponent_model=control,bare_pair=True,record_natural_steps=False,
                amp_bf16=False,max_action_budget=8192,engine_lock=out/"runtime_v9.json")
    if res.samples:raise ValueError("evaluation entered training")
    result=report(out/"val",pl["starts"],x,y)
    if len({r["opening_sha256"] for r in read(out/"val/isolated_arms.json")["rows"]})!=pl["starts"]:
        raise ValueError("duplicate natural opening")
    result["total_net_rows"]=int(res.cost["total_net_rows"])
    result["elapsed_s"]=round(time.monotonic()-t,2)
    write(out/"outcome.json",result)
    print({k:v for k,v in result.items() if k not in ("first_change","decks")},flush=True)


if __name__=="__main__":main()
