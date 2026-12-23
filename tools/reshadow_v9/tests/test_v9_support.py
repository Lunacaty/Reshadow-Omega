"""Check support-invariant migration, action symmetry, masking, CPU optimizer rejoin."""
import torch
from types import SimpleNamespace as NS
from ..model import V9ModelConfig,ReshadowV9Model
from ..support_fit import expand,merge
from ..train_v9 import _validate_adam
from .test_v9_ladder import reject

def main():
    torch.manual_seed(245);torch.set_num_threads(1)
    m=ReshadowV9Model(V9ModelConfig(state_dim=32,rule_dim=16,state_heads=4,rule_heads=2,
            state_layers=2,rule_layers=1,dropout=0.,action_chunk_size=32))
    o=torch.optim.AdamW(m.parameters())
    x=next(m.parameters()); x.grad=torch.ones_like(x);o.step();o.zero_grad()
    before=o.state[x]["step"].clone()
    plan=dict(lr=5.e-7,support_lr=.0013)
    expand(m,o,plan)
    reject(lambda:expand(m,o,plan))
    b,e,a=2,6,35
    p=NS(global_vec=torch.randn(b,m.spec.global_dim),entity=torch.randn(b,e,m.spec.entity_dim),
         legal=torch.randn(b,a,m.spec.legal_dim),subject=torch.randint(-1,e,(b,a)),target=torch.randint(-1,e,(b,a)),
         entity_valid=torch.ones(b,e,dtype=torch.bool),legal_valid=torch.ones(b,a,dtype=torch.bool))
    p.legal_valid[1,-11:]=False
    p.entity_valid[0,1:]=False
    t=torch.randn(b,a).masked_fill(~p.legal_valid,-1.e4)
    z=torch.randn(b,a,32);ctx=torch.randn(b,32);mem=torch.randn(b,32)
    y,aux=m.support(t,z,ctx,mem,p)
    assert torch.equal(t,y)
    torch.nn.functional.cross_entropy(aux,torch.tensor([1,0])).backward()
    o.step()
    assert o.state[x]["step"]==before
    with torch.no_grad():
        m.support.query[-1].weight.normal_(0,.55)
        y,aux=m.support(t,z,ctx,mem,p)
        j=torch.randperm(a)
        q=NS(**{k:v[:,j] if k in ["legal","subject","target","legal_valid"]else v for k,v in vars(p).items()})
        r,extra=m.support(t[:,j],z[:,j],ctx,mem,q)
        torch.testing.assert_close(r,y[:,j],atol=1.e-5,rtol=1.e-5)
        torch.testing.assert_close(extra[:,1:],aux[:,1:][:,j],atol=1.e-5,rtol=1.e-5)
        p.legal[~p.legal_valid]=99.
        p.entity[~p.entity_valid]=193.
        p.entity[:,:,15]=41.
        _,noisier=m.support(t,z,ctx,mem,p)
        torch.testing.assert_close(noisier,aux,atol=1.e-6,rtol=1.e-6)
        assert (y[~p.legal_valid]==-1.e4).all()
    merge(m,o)
    _validate_adam(o.state_dict(),m)
    m2=ReshadowV9Model(m.cfg)
    m2.load_state_dict(m.state_dict(),strict=True)
    opt=torch.optim.AdamW(m2.parameters());opt.load_state_dict(o.state_dict())
    _validate_adam(opt.state_dict(),m2)
    assert len(opt.state)==len(o.state)
    print("unchanged start, order, mask, anonymous references, auxiliary gradient, joined Adam, strict reload")

if __name__=="__main__":main()
