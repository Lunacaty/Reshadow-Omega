"""The forecast never consumes the measured poststate. Only the loss may do so."""
from types import SimpleNamespace as NS
from .test_v9_ledger import example,move
from ..option_effect import OptionEffect
from ..effect_source import subsequent
from ..effect_trial import loss
import numpy as np
import torch

def main():
    torch.manual_seed(123456);torch.set_num_threads(1)
    s=example()
    m=OptionEffect(NS(state_dim=8),NS(legal_dim=s.legal.shape[-1],global_dim=s.global_vec.shape[-1]),32)
    x=torch.randn(1,9,8);v=torch.randn(1,8);w=torch.randn(1,8);base=torch.randn(1,9)
    first,delta,pref,gate=m(base,x,v,w,s,9)
    assert torch.equal(first,base)and delta.shape==(1,9,26)
    s.event_target=torch.ones(1,16);s.event_target_mask=torch.ones(1,dtype=torch.bool)
    s.old_logits=base
    s.event_target.mul_(123.)
    assert torch.equal(delta,m(base,x,v,w,s,9)[1])
    z=[0]*19
    rows={"0":{"root":z},"1":{"next":[5]+z[1:]},"14":{"next":[10]+z[1:]},"13":{"next":[5]+z[1:]}}
    later=subsequent(rows,[2,1,1])
    assert len(later)==1 and later[0][0]==1 and float(later[0][1][0])==1.5
    rows={"0":{"root":z},"1":{}}
    assert subsequent(rows,[2,1,4])==[]
    out=dict(logits=first,option_delta=delta,option_pick=pref,option_open=gate)
    value=loss(out,s,[NS(later=later,best=1,section="finish",power=1.)])
    value.backward()
    assert all(a.grad is not None and torch.isfinite(a.grad).all()for a in m.parameters())
    ids=[8,3,0,2,6,4,1,7,5]
    m.open[-1].bias.data.fill_(2.)
    a,b,c,d=m(base,x,v,w,s,9)
    assert not torch.equal(a,base)
    r=move(example(),ids)
    y=m(base[:,ids],x[:,ids],v,w,r,9)
    for left,right in zip((a[:,ids],b[:,ids],c[:,ids],d),y):torch.testing.assert_close(left,right,rtol=2e-5,atol=1e-6)
    q=move(example(),list(range(9))+[0,5]);q.legal_valid[:,9:]=False
    y=m(torch.cat([base,base[:,:2]],1),torch.cat([x,x[:,:2]],1),v,w,q,9)
    torch.testing.assert_close(a,y[0][:,:9],rtol=2e-5,atol=1e-6)
    print("effect contract: init, missing, alias, measured-future isolation, gradients, order, padding")
if __name__=="__main__":main()
