"""Only new trigger, rejection and policy-deferral wiring."""
from pathlib import Path
import sys,torch
from ..carry_line import choose
from ..fallback_vote import tally,VERSION
from ..wave_client import run_v9_wave
from .test_v9_ladder import Probe

def run(dll,out):
    torch.set_num_threads(1)
    win=tally([1.]*20,[1.]*20,272,2)
    witness=dict(version=VERSION,actor="x",opponent="y",round=2,engine="w",effective_only_for="s",
                 kinds={"disputed":20,"missed":252},pure=win,games=272,decision="student")
    assert choose(witness,"x","y","w",2,"s")
    for field,bad in [("actor","x2"),("engine","w2"),("opponent","y2"),("round",1),
                      ("pure",win|{"one_sided_p":.1}),("effective_only_for","s2")]:
        try:choose(witness | {field:bad},"x","y","w",2,"s")
        except ValueError:continue
        raise AssertionError("accepted stale ballot: "+field)
    m=Probe()
    r,_=run_v9_wave(["dotnet",str(dll)],out,m,"cpu",mode="handoff",split="train",seed=224170422,
        count=20,lanes=5,workers=1,k_schedule="1",ladder_window=8,ladder_cuts=2,
        solver_budget=96,max_turn_span=2,tactical_margin=.02,elected_student=True,
        record_natural_steps=False)
    c=r.cost
    assert c["complete_prefix"]==20 and c["deferred_tactics"] and c["cross_turn_attempts"]
    assert not c["fork_fallbacks"]
    print("elected_defer",c["deferred_tactics"],"cross checked",c["cross_turn_attempts"],
          "other live disagreements",len(r.samples))

if __name__=="__main__":run(Path(sys.argv[1]),Path(sys.argv[2]))
