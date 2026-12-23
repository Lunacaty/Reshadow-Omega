"""New ladder only: finite synthetic outcomes and optional tiny, no-learning engine exercise."""
from __future__ import annotations
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
import torch

from tools.reshadow_v9 import ladder, wave_client
from tools.reshadow_v9.train_v9 import _build_balanced_pair_value_batches, evaluate_exit_curve


def reject(f):
    try: f()
    except ValueError: return
    raise AssertionError("broken linkage accepted")


def synthetic():
    def row(parent,k,turn):
        return NS(parent_id=parent, turn=turn,k=k, is_handoff=True, a=1,b=0,legal=[1,2],event=[])
    b=ladder.PracticeBook(100,2)
    t=np.array([.2,.3,.5],dtype=np.float32)
    for i,u in enumerate([3,3,4]):
        b.add(row(0,6+i*2,u),t)
    b.next_observation(0,3,t+1.)
    b.free.put(0,0,NS(parent_id=0,arm_role=0,is_handoff=False,event=[],legal=[1,2]))
    b.free.put(0,1,NS(parent_id=0,arm_role=4,is_handoff=False,event=[],legal=[1,2]))
    cost={"complete_prefix":1,"ladder_rows":[dict(at=[6,8,10],turns=[3,3,4],shared=[],agree=4,defer=1)]}
    result=lambda data:[dict(parent_id=0,arm_role=i,score=s) for i,s in data]
    fin=result([(1,.5),(4,0.),(3,1.),(2,0.)])
    samples=b.close(cost,fin)
    assert [s.za-s.zb for s in samples[:3]]==[1.,-1.,.5]
    assert [s.zb for s in samples[3:]]==[0.,0.]
    assert cost["ladder_summary"]["net_points_on_resolved_chains"]==.5
    np.testing.assert_allclose(samples[1].event_target,np.ones(3))
    batches=_build_balanced_pair_value_batches(samples,6,100,np.random.default_rng(1),"C")
    assert len(batches)==1 and len(batches[0])==4
    fin[1]["score"]=float("nan")
    samples=b.close(cost,fin)
    assert cost["ladder_summary"]["fully_resolved_nonempty"]==0
    assert samples[0].za==1. and np.isnan(samples[1].za) and np.isnan(samples[2].zb)
    reject(lambda:b.close(cost,fin[:-1]))
    d=dict(at=[3,8],turns=[2,3],shared=[2,2,3,0])
    run=NS(cost=dict(complete_prefix=1,ladder_rows=[d]),finished=result([(0,.5),(3,1.),(2,0.)]))
    cuts=[0,1,4,9999]
    exits=ladder.project_exits(run,cuts)
    assert [exits[k][0]["score"] for k in cuts]==[0.,0.,1.,.5]
    d["shared"][1]=3
    reject(lambda:ladder.project_exits(run,cuts))
    reject(lambda:ladder.validate(3,2,False,"handoff","val",[1]))
    reject(lambda:ladder.validate(0,0,True,"exit_curve","train",[0,4,2]))
    reservoir=ladder.FreeReservoir(8,5)
    for i in range(100):
        slot=reservoir.reserve(5)
        if slot is not None:reservoir.put(5,slot,i)
    assert len(reservoir.samples[5])==5 and max(reservoir.samples[5])>50


class Probe(torch.nn.Module):
    # Deterministic test policy. It is never trained, evaluated or saved.
    cfg=NS(rule_format="tree-v1")
    spec=wave_client.V9FeatureSpec()
    def invalidate_rule_cache(self): pass
    def forward(self,graph,batch,use_rule_cache=True):
        score=torch.sin(torch.arange(batch.legal.shape[1])*3.53)[None,:].expand(len(batch.legal),-1)
        return {"logits":score}


def live(dll,root):
    torch.set_num_threads(1)
    model=Probe()
    root.mkdir(exist_ok=False)
    opts=dict(decksearch_cmd=["dotnet",str(dll)],student_model=model,opponent_model=model,
              device="cpu",lanes=3,workers=1,solver_budget=24,max_turn_span=1,tactical_margin=.14)
    result,_=wave_client.run_v9_wave(**opts,out_dir=root/"new",mode="handoff",split="train",
                seed=207043901,count=8,k_schedule="1,4,8",ladder_window=12,ladder_cuts=3)
    cuts=result.cost["ladder_summary"]
    roots=[s for s in result.samples if s.is_handoff]
    assert cuts["paired_steps"]==len(roots)>0 and cuts["cuts_per_parent"][3]>0
    assert all(s.a!=s.b and s.proposal_role!=s.baseline_role for s in roots)
    assert any(s.event_target is not None for s in roots)
    assert sum(cuts["cuts_per_parent"])==8 and result.cost["fork_fallbacks"]==0
    batches=_build_balanced_pair_value_batches(result.samples,16,32768,np.random.default_rng(4),"C")
    assert sum(s.is_handoff for batch in batches for s in batch)==len(roots)
    wave_client.save_three_part_records(root/"records",result.samples,result.finished,wave_dir=root/"new")
    curve=evaluate_exit_curve(**opts,out_dir=root/"new_diag",seed=207043902,parents_per_k=5,
                  k_grid=[1,3,9],include_full_teacher=True,shared_exits=True)
    assert all(curve["j_counts"][k]+curve["j_unknown"][k]==5 for k in ("0","1","3","9","inf"))
    assert not (root/"new_diag"/"k_shared"/"visible.v9.gz").exists()
    assert len(curve["cell_weights_272"])==272
    assert curve["shared_exit_cost"]["unique_lanes"]<=25
    print(json.dumps(dict(new_cuts=cuts,shared=curve["shared_exit_cost"],event_targets=sum(
            s.event_target is not None for s in roots)),ensure_ascii=False))


if __name__=="__main__":
    synthetic()
    if len(sys.argv)>1:
        live(Path(sys.argv[1]),Path(sys.argv[2]))
    print("PASS ladder-only; no training, no checkpoint evaluation")
