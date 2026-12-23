"""Check new same-search model binding without a real weight or a prior evaluation."""
from pathlib import Path
import sys,torch
from ..search_feedback_eval import report
from ..paired_evidence import weights_sha256
from ..wave_client import run_v9_wave
from .test_v9_runtime_look import ProbeWdl

class Distinct(ProbeWdl):
    def __init__(self,phase):
        super().__init__();self.register_buffer("phase",torch.tensor(float(phase)))
    def forward(self,graph,batch,use_rule_cache=True):
        base=super().forward(graph,batch,use_rule_cache)
        base["logits"]=torch.sin(torch.arange(batch.legal.shape[1],device=batch.legal.device)*3.53+self.phase
                                 )[None,:].expand(len(batch.legal),-1)
        return base

def main(dll,path):
    p=Path(path);p.mkdir();new=Distinct(.4);old=Distinct(.1);torch.set_num_threads(1);n=4
    r,_=run_v9_wave(["dotnet",dll],p/"wave",new,"cpu",mode="natural",split="val",
        seed=408119211,count=n,lanes=10,workers=4,solver_budget=40,max_turn_span=0,k_schedule="1",
        opponent_model=old,record_natural_steps=False,runtime_look=True,runtime_probe=True,runtime_parallel=True,
        runtime_compare=True)
    t,_=report(r,p/"wave",n,(weights_sha256(new),weights_sha256(old)))
    print("both network policies share same search budget",t,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
