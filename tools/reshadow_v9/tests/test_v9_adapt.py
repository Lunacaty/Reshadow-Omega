"""Objective and owner-only exit contract. No games or training."""
import torch
from ..motion_adapt import pair_risk
from ..resolve_sources import decide

def main():
    x=[0,0,0,1];y=[0,1,0,1]
    assert decide(x,y,"convert") is None  # only the helper won
    assert decide([1,0,0,1],[0,1,1,0],"survive") is None
    assert decide([1,0,0,1],[1,0,0,1],"convert")==("finish",False,1.)
    assert decide([0,1,1,0],[1,1,1,0],"convert")==("finish",True,.5)
    assert decide([1,0,1,0],[1,0,1,0],"convert")[0]=="demo"
    v=torch.tensor([[True,True,False],[True,False,False]])
    z=torch.tensor([[[1.],[3.],[999.]],[[4.],[3.],[999.]]],requires_grad=True)
    y=torch.zeros_like(z)
    e=pair_risk(z,y,v)
    assert e==2 and pair_risk(z+24,y,v)==2 and pair_risk(z,y,v&False)==0
    assert pair_risk(z.flip(1),y,v.flip(1))==2
    e.backward()
    assert z.grad.reshape(-1).tolist()==[-1.,1.,0.,0.,0.,0.]
    print("adapt owner contract: full arm excluded, ties/conflict, masks, gradients, permutation")
if __name__=="__main__":main()
