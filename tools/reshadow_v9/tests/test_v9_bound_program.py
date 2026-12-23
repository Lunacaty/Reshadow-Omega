from types import SimpleNamespace
import torch
from torch.nn import functional as F
from ..bound_program import BoundProgram,H,G,R,WIDTH,conditional

def main():
    torch.manual_seed(4217);n=2;A=4;D=32
    model=BoundProgram(D,G).eval()
    b=SimpleNamespace(global_vec=torch.zeros(n,98),entity=torch.zeros(n,H,128),
        entity_rule=torch.arange(H)[None].expand(n,-1).clone(),legal=torch.zeros(n,A,36),
        legal_valid=torch.tensor([[True,True,True,False],[True,True,False,False]]),
        subject=torch.tensor([[0,1,2,-1],[0,1,2,-1]]),target=torch.full((n,A),-1),
        material_ptr=torch.zeros(n*A+1,dtype=torch.long),material_idx=torch.tensor([],dtype=torch.long))
    b.entity[:,:3,0]=1;b.entity[:,:3,7]=1;b.entity[:,:3,15]=torch.tensor([.1,.2,.3])
    b.global_vec[:,0]=.33;b.global_vec[:,11]=3./9.
    q=torch.tensor([[.4,.2,.3,0.],[.6,.1,.9,1.]])
    v=torch.randn(n,D);o=torch.randn(n,H,D);a=torch.randn(n,A,D)
    prev=torch.zeros(n,H+1,WIDTH)
    base=model(q,a,v,v,b,prev,o)
    assert torch.equal(base["logits"],base["anchor"]) and base["selected"].tolist()==[0,0]
    y=dict(base);y["touch"]=torch.zeros(n,A,3,R-1);y["touch"][:,:,0,1]=3.
    z=torch.tensor([2,2]);r=F.one_hot(torch.tensor([[0,2,0]+[0]*(H-3),[2,0,0]+[0]*(H-3)]),R)
    ans=conditional(y,z,r,b.legal_valid)
    assert ans.argmax(1).tolist()==[1,0]
    assert torch.equal(conditional(y,torch.zeros_like(z),r,b.legal_valid),base["anchor"])
    with torch.no_grad():
        model.maintain.bias.fill_(1.)
    prev=base["option"].clone();prev[:,:H,4:4+R]=r;prev[:,H,4+R+2]=1
    carried=model(q,a,v,v,b,prev,o)
    assert not torch.equal(carried["role_scores"][:,:,2],base["role_scores"][:,:,2])
    b.global_vec[:,29]=.5
    relocated=model(q,a,v,v,b,prev,o)
    empty=model(q,a,v,v,b,torch.zeros_like(prev),o)
    assert torch.equal(relocated["role_scores"],empty["role_scores"])
    print("bound program: exact null, addressable resource, carry, named epoch reset, legal mask")
if __name__=="__main__":main()
