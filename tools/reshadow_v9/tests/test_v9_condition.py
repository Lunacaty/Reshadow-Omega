import torch
from torch import nn
from ..score_window import Menus,scores
from ..score_condition import basis,fold


def main():
    torch.manual_seed(889)
    rows=[((0,0),0,1,1,1,1.,2,0,1),((0,1),1,0,0,1,1.,4,0,3)]
    x=torch.randn(6,8);x[:,6:]=3.
    g=Menus(rows,x)
    avg,rotation,r=basis(g)
    assert torch.allclose(avg,(x[:2].mean(0)+x[2:].mean(0))*.5,atol=1e-6)
    assert 0<r["rank"]<=5 and rotation.isfinite().all()
    head=nn.Sequential(nn.Linear(8,5),nn.SiLU(),nn.Linear(5,1))
    original=scores(head,x,12).detach().clone()
    offset=torch.randn_like(head[0].weight)*.03
    candidate=fold(head,offset,avg,rotation)
    y=torch.randn(113,8)*3.
    expected=scores(head[1:],head[0](y)+(y-avg)@rotation@offset.T,12)
    assert torch.allclose(scores(candidate,y,12),expected,atol=2e-6)
    assert torch.equal(scores(head,x,12),original)
    print("folded first layer: equal menu mass, rank deficiency, original model preserved, 113 unseen vectors agree")


if __name__=="__main__":main()
