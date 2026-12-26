"""Optional offline interface check. Two fabricated options, no game, no optimizer."""
import argparse
import copy
from pathlib import Path

import numpy as np
import torch

from .train import ROOT, fixed_models
from .crossed import capture, actor_sum


def main():
    from tools.reshadow_v10.client import SPEC_DIMS, load_model_export
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dll", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(2)
    base, opponent = fixed_models(ROOT,"cpu")
    graph = load_model_export(args.dll.resolve(strict=True),device="cpu",cwd=ROOT)
    g,e,t,a = SPEC_DIMS
    obs = dict(global_vec=np.zeros(g,"f"),entity=np.zeros((1,e),"f"),event=np.zeros((1,t),"f"),
               legal=np.zeros((2,a),"f"),own_hand_rows=[],own_hand_held_turns=[])
    for k in ("entity_rule","event_subject_rule","event_target_rule","action_rule","product_rule"):
        obs[k]=np.array([-1],dtype="i")
    options = [dict(native_index=k,kind=k,entity_index=0,mode_id=-1,source_rule=-1,
                    operator_rule=-1,product_rule=-1,target_rule=-1) for k in range(2)]
    fake = dict(observation=obs,options=options,opponent_prior=np.full(15,1/15),
                min_select=0,max_select=0,turn_actions=0)
    with torch.no_grad():
        for model in (base,opponent):
            p,_ = capture(model,graph,[fake])
            if p.shape!=(1,2) or not torch.isfinite(p).all():
                raise RuntimeError("Bad option scores")
    study = copy.deepcopy(base).requires_grad_(True)
    study.invalidate_rule_cache()
    d = torch.ones((1,study.policy_head[-1].in_features))
    with torch.no_grad():
        old,_ = capture(study,graph,[fake],d,.8)
    new,_ = capture(study,graph,[fake],d,.8)
    torch.testing.assert_close(old,new)
    actor_sum(new,torch.tensor([1]),torch.tensor([1.]),1).backward()
    gradients = [p.grad for p in study.parameters() if p.grad is not None]
    if not all(torch.isfinite(grad).all() for grad in gradients):
        raise RuntimeError("Non-finite gradient")
    if not any(p.grad is not None and p.grad.abs().sum()>0 for p in study.layers[0].parameters()):
        raise RuntimeError("No signal reached the first Transformer block")
    print(f"Two fabricated options. Replay matched. {len(gradients)} gradient tensors. No optimizer step.")


if __name__=="__main__":
    main()
