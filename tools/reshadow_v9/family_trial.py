"""Test level-vs-detail transfer with no teacher and no card identities.

The two stages are pure deterministic policies. The first chooses a public action
family, the second ranks that family's legal members. Never route by seat, deck,
counterfactual, hidden state, trial score, or hand-authored tactical rewards.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import time

import torch
from torch import nn

from . import resource_guard
from .bridge_fit import actor, read, sha, write
from .bridge_trial import report
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint
from .wave_client import run_v9_wave


def within_family(original, fine, legal, valid):
    """V9Observation.LegalDim[:9]: eight engine action kinds and choice prompts.

    Output is a greedy deploy score, not a probability distribution for training.
    Only rank where the grouping has at least two options. Keep exact original
    scores elsewhere, including on malformed or future grouping schemas.
    """
    if original.shape!=valid.shape or fine.shape!=valid.shape or legal.shape[:2]!=valid.shape or legal.shape[-1]<9:
        raise ValueError("incompatible action menu")
    rows=torch.arange(len(original),device=original.device)
    basis=legal[:,:,:9]
    clean=(((basis==0)|(basis==1)).all(-1) & (basis.sum(-1)==1))
    good=(clean | ~valid).all(-1)
    top=original.masked_fill(~valid,-torch.inf).argmax(-1)
    same=(basis==basis[rows,top,None,:]).all(-1) & valid
    chosen=fine.masked_fill(~same,-torch.inf).argmax(-1)
    gate=good & (same.sum(-1)>1) & (chosen!=top)
    chosen=torch.where(gate,chosen,top)
    score=original.float().clone()
    v=score[rows,top]
    score[rows,chosen]=torch.where(gate,torch.nextafter(v,torch.full_like(v,torch.inf)),v)
    # Reject non-finite logits for legal candidate options in the caller's normal
    # finite-score gate, even if a NaN would otherwise have been masked away.
    fail=(~torch.isfinite(fine) & valid).any(-1)
    return score.masked_fill(fail[:,None],float('nan'))


class FamilyPolicy(nn.Module):
    def __init__(self,anchor,fine):
        super().__init__()
        if anchor.cfg!=fine.cfg or anchor.spec!=fine.spec:
            raise ValueError("incompatible policies")
        self.anchor,self.fine=anchor,fine
        self.cfg,self.spec=anchor.cfg,anchor.spec
        self.register_buffer("family_protocol_v1",torch.tensor([1,9],dtype=torch.int32))

    def invalidate_rule_cache(self):
        self.anchor.invalidate_rule_cache()
        self.fine.invalidate_rule_cache()

    def forward(self,rule_graph,batch,use_rule_cache=False):
        left=self.anchor(rule_graph,batch,use_rule_cache=use_rule_cache)
        right=self.fine(rule_graph,batch,use_rule_cache=use_rule_cache)
        left["anchor_logits"]=left["logits"]
        left["logits"]=within_family(left["logits"],right["logits"],batch.legal,batch.legal_valid)
        return left


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args()
    out=args.out.resolve()
    trial=read(out/"plan.json")
    if out!=args.out or not torch.cuda.is_available() or sha(args.dll)!=trial["engine"]:
        raise ValueError("wrong runtime")
    path=out.parent/"v9_campaign_10b_ladder/group_C/gen_001/v9_C_g001.pt"
    if path.resolve()!=path or sha(path)!=trial["weights"]:raise ValueError("wrong fine actor")
    if (out/"val").exists():raise ValueError("never replay a partially opened match")
    dev=torch.device("cuda:0")
    resource_guard.configure(out,dev)
    anchor=actor(out.parent,dev)
    fine,_=load_checkpoint(path,dev)
    fine.eval().requires_grad_(False)
    policy=FamilyPolicy(anchor,fine).to(dev).eval()
    parent_hash=weights_sha256(anchor)
    policy_hash=weights_sha256(policy)
    cfg=dict(candidate=policy_hash,control=parent_hash,fine=weights_sha256(fine),
             starts=trial["starts"],seed=trial["seed"],method="public-family-then-fine/v1")
    write(out/"locked.json",cfg)
    print(cfg,flush=True)
    start=time.monotonic()
    res,_=run_v9_wave(["dotnet",str(args.dll)],out/"val",policy,dev,
                       mode="natural",split="val",seed=trial["seed"],count=trial["starts"],
                       lanes=trial["lanes"],workers=trial["workers"],solver_budget=0,
                       max_turn_span=0,opponent_model=anchor,paired_correction=True,
                       record_natural_steps=False,max_action_budget=8192,amp_bf16=False,
                       engine_lock=out/"runtime_v9.json")
    if res.samples:raise RuntimeError("evaluation produced training samples")
    summary=report(out/"val",trial["starts"],policy_hash,parent_hash)
    summary["elapsed_s"]=round(time.monotonic()-start,2)
    write(out/"outcome.json",summary)
    print({k:v for k,v in summary.items() if k not in ("decks","first_change")},flush=True)


if __name__=="__main__":
    main()
