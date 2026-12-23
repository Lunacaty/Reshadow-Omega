"""New challenger contract only; no real checkpoints or scored dataset."""
from pathlib import Path
import sys,torch
from ..runtime_trial import certify
from ..wave_client import run_v9_wave
from .test_v9_ladder import Probe
from ..live_look import selftest

class ProbeWdl(Probe):
    def forward(self,graph,batch,use_rule_cache=True):
        x=super().forward(graph,batch,use_rule_cache)
        x["wdl"]=torch.zeros((len(batch.legal),3),device=batch.legal.device)
        return x

def main(dll,folder):
    selftest();d=Path(folder);d.mkdir();torch.set_num_threads(1);n=6
    net=ProbeWdl()
    r,_=run_v9_wave(["dotnet",dll],d/"wave",net,"cpu",mode="natural",split="val",
        seed=374012872,count=n,lanes=12,workers=4,solver_budget=42,max_turn_span=0,k_schedule="1",
        opponent_model=net,record_natural_steps=False,runtime_look=True,runtime_probe=True)
    stats,_=certify(r,d/"wave",n)
    assert stats["search_calls"]>0 and stats["search_virtual_steps"]>0 and stats["search_leaves"]>0
    print("three live-control siblings",stats,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
