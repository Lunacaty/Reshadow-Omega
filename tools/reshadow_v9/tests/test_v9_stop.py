"""New stop-channel alignment: synthetic signs, real fork identity; no learning."""
from pathlib import Path
import sys
import json
import torch
import numpy as np
from ..stop_study import aggregate,collect,summarize,save_three_part_records
from .test_v9_ladder import Probe

def main(dll,out):
    r=aggregate([dict(main=a,alt=b,prior=c,gap=g)
          for a,b,c,g in [(1,1,-1.,4.),(0,1,.3,.6),(-1,0,0.,.2),
                           (-1,1,0.,.05),(0,None,1.,2.5)]])
    assert (r["better"],r["worse"],r["mixed"])==(2,1,1)
    assert r["still_behind_at_eta2"]==r["consistent_win"]==r["greedy_missed_profit"]==1
    assert r["two_worlds"]==4 and r["mean_net"]==1
    out.mkdir(exist_ok=False)
    torch.set_num_threads(1)
    m=Probe()
    plan=dict(seed=220013257,starts=13,lanes=5,workers=2)
    res,_=collect(dll,out,m,m,"cpu",plan)
    summary=summarize(res,plan["starts"])
    assert summary["overall"]["two_worlds"]>0 and summary["overall"]["n"]>1
    assert any(x is not None for x in res.cost["stop_prior"])
    save_three_part_records(out/"records",res.samples,res.finished,resumable_replay=True)
    with np.load(out/"records/handoff_meta.npz",allow_pickle=False) as f:
        assert "old_logits" in f and "effective_difference" in f
        assert int(f["is_handoff"].sum())==summary["overall"]["n"]
    print(json.dumps({k:v for k,v in summary.items() if k in ["games","nominated","already_stop","not_reached","overall"]}))
    changed=next(s for s in res.samples if s.is_handoff)
    changed.k+=1
    try:summarize(res,plan["starts"])
    except ValueError:pass
    else:raise AssertionError("mismatched decision was not rejected")

if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
