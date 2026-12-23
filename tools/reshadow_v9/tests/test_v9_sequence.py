"""The new live-trace mask and mixed complete/incomplete terminals only."""
from types import SimpleNamespace
import numpy as np
from ..sequence_trial import prepare

def check_error(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("bad chain accepted")


def run():
    rows=[SimpleNamespace(parent_id=p,version=3,training_eligible=True,is_handoff=True,arm_role=0,
        a=1,b=0,old_logits=np.array([2.,0.]),k=i,turn=i+2,baseline_role=2+i,proposal_role=3 if i==0 else 1,
        za=0. if i==0 else (1. if p==0 else np.nan),zb=0.)for p in (0,1) for i in (0,1)]
    schedule=[dict(at=[0,1],turns=[2,3],shared=[])for _ in range(2)]
    out,stats=prepare(rows,schedule,.75)
    assert stats["incomplete"]==1 and stats["later_plus"]==1 and stats["later_across_turns"]==1
    assert rows[0].za==0 and out[0].za==.75 and out[0].zb==0 and out[2].za==0 and np.isnan(out[3].za)
    check_error(lambda:prepare(rows[:-1],schedule,.75))
    rows[2].training_eligible=False
    check_error(lambda:prepare(rows,schedule,.75))
    print("live trace contract OK")
if __name__=="__main__":run()
