"""New full candidate protocol and real engine legal paths, not a strength test."""
from pathlib import Path
import sys,torch
from .test_v9_runtime_look import ProbeWdl
from ..runtime_plan_trial import inspect,run
from ..search_feedback_eval import report

def main(dll,out):
    d=Path(out);d.mkdir();torch.set_num_threads(1);s=ProbeWdl()
    q=run(d/"wave",dll,s,"cpu",488501147,8,12,4,42,True,True)
    diag,roster,clock,quotes=inspect(q,d/"wave",8,True)
    cx,_=report(q,d/"wave",8,full=True)
    assert diag["mulligan"]==8 and clock and quotes and len(roster)==14
    assert sum(v for k,v in diag.items()if k.startswith("offer/"))>8
    assert any(k.startswith("offer/ast-")for k in diag)
    print("complete planner new path: 14 deck profiles, paired openings, typed rivalry, bound suffix",cx["resolved"],diag,flush=True)

if __name__=="__main__":main(*sys.argv[1:])
