"""Independent chance branch contract. No learner, no human input or previous deals."""
from types import SimpleNamespace as NS
from pathlib import Path
import sys
import json
import torch
import numpy as np
from .. import wave_client, ladder
from .test_v9_ladder import Probe


def artificial():
    def fixture(alt=1,missing=False):
        book=ladder.PracticeBook(717,1)
        s=NS(parent_id=0,k=5,turn=3,is_handoff=True,a=1,b=0)
        book.add(s,np.zeros(16))
        cost={"complete_prefix":1,"redraw_source":[2],
              "ladder_rows":[{"at":[5],"turns":[3],"shared":[],"agree":0,"defer":0}]}
        ends=[{"parent_id":0,"arm_role":r,"score":x} for r,x in [(1,1.),(2,0.),(14,alt),(15,1.)]]
        samples=book.close(cost,ends[:-1] if missing else ends,redraw=True)
        assert len(samples)==1 and s.za==1 and s.zb==0 and s.proposal_role==1 and s.baseline_role==2
        return ladder.condition(s),cost["ladder_summary"]["conditional"]
    assert fixture(1.)[0]==.5
    d,summary=fixture(0.)
    assert d==0 and summary["opposite"]==1
    assert fixture(float("nan"))[0]==1.
    try:fixture(1.,True)
    except ValueError:pass
    else:raise AssertionError("implicitly filled a missing arm")


def live(dll,root):
    torch.set_num_threads(1)
    root.mkdir(exist_ok=False)
    teacher=Probe()
    res,_=wave_client.run_v9_wave(["dotnet",str(dll)],root/"wave",teacher,"cpu",
              opponent_model=teacher,lanes=5,workers=2,solver_budget=48,max_turn_span=2,tactical_margin=.14,
              mode="handoff",split="train",seed=219027219,count=18,k_schedule="2,4,8,16",
              ladder_window=12,ladder_cuts=3,conditional_redraw=True)
    info=res.cost["ladder_summary"]["conditional"]
    assert info["resolved"]>0 and not res.cost["fork_fallbacks"]
    assert not any(s.arm_role in (14,15) for s in res.samples)
    units=[s for s in res.samples if np.isfinite([s.redraw_a,s.redraw_b,s.za,s.zb]).all()]
    assert len(units)==info["resolved"] and len({s.parent_id for s in units})==len(units)
    for s in units:
        assert s.is_handoff and res.cost["redraw_source"][s.parent_id]==s.baseline_role
        assert 2*ladder.condition(s)==(s.za-s.zb)+(s.redraw_a-s.redraw_b)
    wave_client.save_three_part_records(root/"records",res.samples,res.finished)
    with np.load(root/"records"/"handoff_meta.npz",allow_pickle=False) as data:
        finite=np.isfinite(data["effective_difference"])
        assert data["effective_difference"].shape==(len(res.samples),)
        assert not np.isin(data["role"],[14,15]).any() and finite.any()
    print(json.dumps({"redraw":info,"pairs":len(units),"rows":len(res.samples)}))

if __name__=="__main__":
    artificial()
    live(Path(sys.argv[1]),Path(sys.argv[2]))
