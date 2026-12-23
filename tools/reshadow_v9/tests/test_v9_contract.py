"""New contract branch only; no old match re-run."""
from types import SimpleNamespace
import torch
from ..contract_plan import ContractLayer,K

def test_contract():
    torch.manual_seed(20261216)
    m=ContractLayer(32,K).eval()
    q=torch.tensor([[.47,-.4,.1],[.1,.2,100.]],dtype=torch.float32)
    f=torch.randn(2,3,32);x=torch.randn(2,32);y=torch.randn(2,32)
    b=SimpleNamespace(legal_valid=torch.tensor([[True,True,True],[True,True,False]]),
                      legal=torch.randn(2,3,36))
    past=torch.tensor([-1,4])
    z=m(q,f,x,y,b,past)
    assert torch.equal(z["logits"],q.masked_fill(~b.legal_valid,-1e4))
    assert z["option"].tolist()==[0,0]
    with torch.no_grad():
        m.value.bias[3]=.31
        m.worker[-1].weight[3].fill_(.35)
    w=m(q,f,x,y,b,past)
    assert w["option"].tolist()==[4,4] and torch.equal(w["logits"],w["conditional"][:,:,4])
    assert (w["logits"][~b.legal_valid]==-1e4).all()
    with torch.no_grad():
        m.value.bias[3]=-.07
        m.renew.weight[3]=3*m.estimate[0].weight.new_ones(16)
        # Swapping the assignment changes the gate only for the branch that
        # is explicitly available to renew, with all observations unchanged.
    p0=m(q,f,x,y,b,torch.full((2,),-1))
    pp=m(q,f,x,y,b,torch.full((2,),4))
    assert torch.equal(p0["manager"][:,:4],pp["manager"][:,:4])
    assert not torch.equal(p0["manager"][:,4],pp["manager"][:,4])
    # A large negative continuation value cancels an assigned branch;
    # absent a positive alternative, actions revert exactly to incumbent.
    with torch.no_grad():
        m.value.bias[3]=-2
    released=m(q,f,x,y,b,torch.full((2,),4))
    assert released["option"].tolist()==[0,0]
    assert torch.equal(released["logits"],released["anchor"])
    print("contracts: neutral, chosen, renewal, cancel, invalid mask")
if __name__=="__main__":test_contract()
