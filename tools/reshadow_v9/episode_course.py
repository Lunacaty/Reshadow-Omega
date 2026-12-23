"""Paired, training-only capture of both WHOLE trajectories (not only edits).
A blind/val game, an incomplete pair or an unverified opening may never
supply an option target. No turn cap censoring is converted into a tie.
"""
from pathlib import Path
import argparse,time
import torch
from . import resource_guard
from .train_v9 import _save_json,load_checkpoint
from .episode_bank import Episodes,close
from .paired_evidence import weights_sha256
from .wave_client import run_v9_wave
from .bridge_fit import write,read,sha,ROSTER
WEIGHTS="e05f30b7416ea10644fda94a37b17879a38e607d313e72d9bb4caa86ea682775"
ACTOR="30aae02d2e5abaa03f58ac6a00a1c6f861b63866c523369a6009272dc09a7077"

def origin(jobs,dev):
    ck=jobs/"v9_campaign_30_series/group_C/gen_003/v9_C_g003.pt"
    if ck.resolve()!=ck or sha(ck)!=WEIGHTS:raise ValueError("source changed")
    model,_=load_checkpoint(ck,dev)
    if weights_sha256(model)!=ACTOR:raise ValueError("different weights")
    return model

def main(out,dll):
    pl=read(out/"plan.json")
    stagger=pl.get("intervention")=="stagger/1"
    if (out!=out.resolve() or sha(dll)!=pl["engine"]or (not stagger and pl["intervention"]!="episode/1")or pl["source"]!=WEIGHTS
        or pl["starts"]%272 or pl["budget"]<=0 or pl["starts"]<=0 or (out/"wave").exists()):
        raise ValueError("unexpected episode job")
    dev=torch.device("cuda:0")
    resource_guard.configure(out,dev)
    net=origin(out.parent,dev).eval().requires_grad_(False)
    write(out/"public.json",dict(phase="trajectories",parents=pl["starts"],generation=3))
    print("shared-prefix late entry" if stagger else "full teacher | bare, both from frozen 30/G3",pl["starts"],ACTOR,flush=True)
    with Episodes(out)as bank:
        bank.stagger=stagger
        r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",net,dev,mode="natural",split="train",
                opponent_model=net,record_natural_steps=False,playbook_sink=bank,
                lanes=pl["lanes"],workers=pl["workers"],count=pl["starts"],seed=pl["seed"],
                solver_budget=pl["budget"],max_turn_span=0,k_schedule="1",version_tag=3,
                amp_bf16=False,max_action_budget=12288,engine_lock=out/"runtime_v9.json")
    p=read(out/"wave/protocol.json")
    if (not p["episode_course"]or not p["full_program"] or p["guarded_sources"]or
            p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or p["count"]!=r.cost["complete_prefix"]
            or set(read(out/"wave/models.json")["weights"].values())!={ACTOR}):
        raise ValueError("foreign rollout")
    pairs,stat=close(out,bank,r,read(out/"wave/isolated_arms.json")["rows"])
    if stagger:
        from collections import Counter
        stat["first_turn"]=dict(Counter(bank.index[g['guided'][g['first']]][2] for g in pairs if g['first']>=0))
        if 0 in stat['first_turn']:raise RuntimeError("diverged at mulligan")
    write(out/"episodes.json",pairs)
    receipt=dict(version=1,parents=len(pairs),rows=len(bank.index),actor=ACTOR,stats=stat,
        source=WEIGHTS,network=r.cost["actual_policy_rows"],engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
        sha={f:sha(out/f) for f in ("plan.json","episodes.json","episodes.v9.gz","wave/protocol.json","wave/models.json",
                        "wave/public_lines.jsonl.gz","wave/profiles.json","wave/wave_accounting.json","wave/isolated_arms.json")})
    print(stat,flush=True)
    write(out/"outcome.json",receipt)
    _save_json(out/"public.json",dict(phase="done",parents=len(pairs),generation=3))
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",required=True,type=Path);ap.add_argument("--dll",required=True,type=Path)
    cmd=ap.parse_args();main(cmd.out,cmd.dll)
