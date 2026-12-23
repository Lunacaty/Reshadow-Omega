"""Tests only the new outcome-margin objective, joining and two-policy game split."""
from types import SimpleNamespace as NS
from pathlib import Path
import sys
import numpy as np
import torch
from .. import wave_client
from ..losses import V9LossConfig,compute_v9_loss
from ..decision_replay import join
from ..paired_evidence import weights_sha256
from ..bridge_trial import report
from .test_v9_split import Probe


def check_margin():
    x=torch.tensor([[-6.,1.],[-6.,1.],[1.,1.],[0.,1.],[1.,1.],[0.,1.]],requires_grad=True)
    n=len(x); on=torch.ones(n,dtype=torch.long)
    cfg=V9LossConfig(realized_margin=.35,kl_weight=0.,wdl_weight=0.,event_weight=0.)
    result=compute_v9_loss(x,x.detach(),torch.ones_like(x,dtype=torch.bool),
            torch.zeros(n,3),on-1,on,on.float(),on.float(),torch.arange(n),
            delta_override=torch.tensor([1.,.5,-1.,-1.,0.,float("nan")]),cfg=cfg)
    result["loss"].backward()
    v=x.grad[:,0]
    assert v[0]<0 and torch.isclose(v[0],v[1]*2) and v[2]>0
    assert torch.equal(v[3:],torch.zeros(3)) and torch.isfinite(x.grad).all()


def check_join():
    s=NS(training_eligible=True,parent_id=0,version=0,arm_role=0,visible_row=27,
        is_handoff=True,old_logits=np.array([1.,-4.]),a=1,b=0,legal=[1,2],za=1.,zb=0.)
    m=dict(parent=[0],visible_row=[27],is_handoff=[True],baseline_role=[2],proposal_role=[1],
           redraw_a=[0.],redraw_b=[1.],effective_difference=[0.])
    assert join([s],m,1000000,1)["opposite"]==1 and s.parent_id==1000000
    s.parent_id=0
    for patch in ({"redraw_b":[.5]},{"parent":[1]},{"proposal_role":[16]}):
        try:join([s],m|patch,0,1)
        except ValueError:continue
        raise AssertionError("forged training record accepted")


def main(dll,root):
    torch.set_num_threads(1);check_margin();check_join()
    root.mkdir(exist_ok=False)
    proof=[]
    for j in (0,1):
        x=Probe(-1);y=Probe(1) if j else x
        d=root/str(j)
        res,_=wave_client.run_v9_wave(["dotnet",str(dll)],d,x,"cpu",mode="natural",split="val",
                    count=3,seed=222675412+114*j,lanes=2,workers=1,solver_budget=0,max_turn_span=0,
                    opponent_model=y,bare_pair=True,record_natural_steps=False)
        out=report(d,3,weights_sha256(x),weights_sha256(y))
        assert not res.samples and out["changed"]==j*3 and len(res.finished)==3+3*j
        assert res.cost["total_net_rows"]==x.actual_rows+(y.actual_rows if j else 0)
        if j:assert res.cost["comparison_rows"]==3
        proof.append((out["changed"],len(res.finished),res.cost["total_net_rows"]))
    print("new_margin_joins_and_forks",proof,flush=True)


if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
