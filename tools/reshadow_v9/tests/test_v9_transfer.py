"""Targeted mathematical contracts; no model training or played games."""
import torch
from ..losses import V9LossConfig, compute_v9_loss, family_anchor

def main():
    torch.set_num_threads(1)
    def anchor(v,g,old=None,valid=None):
        if old is None:old=[.3,.22]+[.1]*(len(v)-2)
        raw=torch.tensor([v],requires_grad=True)
        prior=torch.tensor([old],requires_grad=True)
        kinds=torch.eye(9)[torch.tensor([g])]
        mask=torch.ones_like(raw).bool() if valid is None else torch.tensor([valid])
        x,y,z=family_anchor(raw,prior,mask,kinds,torch.tensor([0]),
                              torch.tensor([False]),torch.tensor([0]),torch.tensor([1]))
        x.backward()
        assert prior.grad is None and torch.isfinite(raw.grad).all()
        return float(x.detach()),int(y),int(z)
    # Same two contesting maxima regardless of 1 or 255 material menus.
    v,n,e=anchor([.14,.4],[0,2])
    assert v>0 and (n,e)==(1,0)
    wide=anchor([.14]+[.4]*255,[0]+[2]*255)[0]
    assert abs(v-wide)<1e-6
    assert anchor([.3,.1,.22],[0,2,2])[0]<1e-6
    assert anchor([.1,.4],[8,8])==(0.,0,0)
    assert abs(anchor([.14,.4,500.],[0,2,8],valid=[True,True,False])[0]-v)<1e-6
    # Shift every score, reorder options, pad and suppress unobserved families.
    assert abs(anchor([6.4,6.14],[2,0],old=[6.22,6.3])[0]-v)<2e-6
    prior=torch.tensor([[.30,.22]]*3)
    basis=torch.eye(9)[torch.tensor([[0,2],[0,2],[0,2]])]
    cur=torch.tensor([[.14,.40]]*3,requires_grad=True)
    kw=dict(logits=cur,old_logits=prior,legal_valid=torch.ones_like(cur).bool(),
        wdl=torch.zeros(3,3),a=torch.tensor([0,1,-1]),b=torch.tensor([1,0,0]),
        za=torch.tensor([0.,1.,float("nan")]),zb=torch.tensor([0.,0.,1.]),
        parent=torch.arange(3),pair_mask=torch.tensor([True,True,False]))
    base=compute_v9_loss(**kw)
    assisted=compute_v9_loss(**kw,legal=basis,cfg=V9LossConfig(family_anchor_weight=3.))
    grad=torch.autograd.grad(assisted["loss"]-base["loss"],cur)[0]
    assert (int(assisted["family_rows"]),int(assisted["family_free_pairs"]))==(2,1)
    assert torch.isfinite(grad).all() and grad[1].abs().max()<1.e-6
    assert grad[0,0]<0 and grad[2,1]>0
    assert abs(float(assisted["loss"]-base["loss"])-3*v)<1e-5
    assert "l_family" not in base
    try:
        compute_v9_loss(**kw,legal=0*basis,cfg=V9LossConfig(family_anchor_weight=1.))
    except ValueError:pass
    else:raise AssertionError("bad menu was admitted")
    print("family_transfer_ok",round(v,6),"width-256=width-2, card permutation, "
          "padded prompts, evidence opt-out, fallback off, malformed menu")
if __name__=="__main__":main()
