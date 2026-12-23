"""Only the new loss is checked, on archived visible packets, no replay."""
from pathlib import Path
from types import SimpleNamespace
import sys
import numpy as np
import torch

from ..bridge_fit import graph_for
from ..episode_bank import frames
from ..model import ReshadowV9Model,V9ModelConfig
from ..plan_input import from_frozen_actor
from ..train_symmetric import Datum,Quote,terms,quote_terms,_read,_apply

def smoke(corpus):
    torch.set_num_threads(1);torch.manual_seed(187874)
    evidence=_read(corpus/"routes"/"matched.json")
    pair=evidence[0];u=pair["seat"]
    f=next(r for r in frames(corpus/f"seat-{u}"/"episodes.v9.gz") if r.step==pair["root_frame"])
    cues=np.asarray(pair["cues"],dtype=np.float32).reshape(2,4,16)
    l=Datum(f,cues[0],"archive",(0.,.5,.5),pair["original"],0.,1.,1.)
    # The following labels are intentionally injected into a loss-unit fixture.
    # They are not used by the learner or counted as true match outcomes.
    r=Datum(f,cues[1],"archive",(.5,0.,.5),pair["alternative"],.25,1.,0.)
    g=ReshadowV9Model(V9ModelConfig(rule_format="tree-v1",rule_dim=24,rule_layers=1,state_dim=24,
                                 state_heads=4,state_layers=1,dropout=0.))
    net=from_frozen_actor(g,factorized=True)
    wave=corpus/"wave";circuit=graph_for(wave,_read(wave/"protocol.json"),net,"cpu")
    with torch.no_grad():
        _,baseline=_apply(net,circuit,[l],"cpu")
        _,migration=_apply(net,circuit,[r],"cpu")
        for opt in ("wdl","logits","search_wdl"):torch.testing.assert_close(baseline[opt],migration[opt])
        f.old_logits=baseline["logits"][0,:len(f.legal)].float().numpy().copy()
        net.plan_advantage.read.weight.normal_(0,.09)
        _,alternate=_apply(net,circuit,[r],"cpu")
        _,ordinary=_apply(net,circuit,[l],"cpu")
        assert torch.equal(alternate["wdl"],ordinary["wdl"])
        assert torch.equal(ordinary["wdl"],ordinary["search_wdl"])
        assert not torch.equal(alternate["wdl"],alternate["search_wdl"])
    w,anchor,_,_,_,trust=terms(net,circuit,[l],"cpu",baseline=g.eval())
    assert abs(float(trust.detach()))<1e-6
    _,gap,policy,_=quote_terms(net,circuit,[Quote(l,r,.25)],"cpu")
    gap.backward(retain_graph=True)
    assert net.wdl_head[-1].weight.grad is None
    assert net.plan_advantage.read.weight.grad.abs().sum().item()>0.
    net.zero_grad(set_to_none=True)
    z=w+anchor+.6*gap+.4*policy
    assert torch.isfinite(z) and anchor.abs().item()<1e-6 and gap.item()>0.
    z.backward()
    assert net.wdl_head[-1].weight.grad.abs().sum().item()>0.
    assert net.plan_input.global_write.weight.grad.abs().sum().item()>0.
    print("actual archived legal/cue input, exact neutral migration, bounded route pricing, isolated WDL gradient, shared trunk",flush=True)

if __name__=="__main__":smoke(Path(sys.argv[1]))
