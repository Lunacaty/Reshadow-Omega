"""Deterministic public-only bridge contracts. No games and no parameter updates."""
import torch
from ..public_bridge import features, intervene


def main():
    # Hand-authored tensors have no deck/card semantics or outside labels.
    legal=torch.tensor([[[0.,0.],[1.,.2],[0.,.8],[2.,3.]]])
    valid=torch.tensor([[True,True,True,False]])
    out=dict(logits=torch.tensor([[2.,0.,1.,100.]]),choices=legal*2.,
             value=torch.tensor([.6]),context=torch.tensor([[-1.,1.]]))
    x,b,alt=features(out,legal,valid)
    assert b.item()==0 and alt.tolist()==[[False,True,True,False]]
    assert torch.isfinite(x).all() and not x[~alt].any()
    p=torch.zeros(3,x.shape[-1]);p[:,0]=1.
    l=p.clone()
    g=torch.tensor(.04)
    assert intervene(x,b,alt,p,l,g)[0].item()==1
    assert intervene(x,b,alt,p,-l,g)[0].item()==0
    assert intervene(x,b,alt,p*0,l,g)[0].item()==0
    l2=l.clone();l2[0]*=-1
    assert intervene(x,b,alt,p,l2,g)[0].item()==0
    assert intervene(x,b,alt,p*0,l,g)[0].item()==b.item()
    order=torch.tensor([3,2,0,1])
    y=dict(out,logits=out["logits"][:,order],choices=out["choices"][:,order])
    xx,bb,mask=features(y,legal[:,order],valid[:,order])
    torch.testing.assert_close(xx,x[:,order])
    assert order[intervene(xx,bb,mask,p,l,g)[0]].item()==1
    one=valid.clone();one[:,1:]=False
    z,c,m=features(out,legal,one)
    assert intervene(z,c,m,p,l,g)[0].item()==0
    print("bridge: exclusions, abstention, conflicting votes, action permutation and singleton OK")


if __name__=="__main__":
    main()
