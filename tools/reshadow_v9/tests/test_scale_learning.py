"""Check the new scale optimizer interface from sealed visible packets; no games."""
from pathlib import Path
import sys
import torch
from ..bridge_fit import graph_for
from ..model import ReshadowV9Model,V9ModelConfig
from ..plan_input import from_frozen_actor
from ..train_symmetric import load_corpus,_read
from ..scale_learning import objective

def run(job):
    torch.set_num_threads(1);torch.manual_seed(187874)
    rows,_,_,wave,counts,_=load_corpus(job,distill=True)
    assert counts["teacher_improved_menus"]>100
    taught=next(r for r in rows if r.teach>0)
    regular=next(r for r in rows if r.anchor>0)
    start=ReshadowV9Model(V9ModelConfig(rule_format="tree-v1",rule_dim=24,rule_layers=1,state_dim=24,
                         state_heads=4,state_layers=1,dropout=0.)).eval().requires_grad_(False)
    m=from_frozen_actor(start,factorized=True).train()
    g=graph_for(wave,_read(wave/"protocol.json"),m,"cpu")
    v,ts,br,k,pi=objective(m,start,g,[taught,regular],"cpu")
    assert all(torch.isfinite(y)for y in (v,ts,br,k,pi))and abs(float(ts.detach()))<1e-6 and float(pi.detach())>0
    loss=.30*v+4.0*ts+.50*k+1.8*pi
    loss.backward()
    assert m.wdl_head[-1].weight.grad.abs().sum().item()>0
    assert any(x.grad is not None and x.grad.abs().sum().item()>0 for x in m.action_scorer.parameters())
    assert m.global_proj[0].weight.grad.abs().sum().item()>0
    assert all(x.grad is None for x in start.parameters())
    print("sealed real WDL, soft policy updates reach single scorer/trunk; frozen reference untouched")

if __name__=="__main__":run(Path(sys.argv[1]))
