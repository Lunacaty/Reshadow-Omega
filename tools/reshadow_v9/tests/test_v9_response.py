"""New branch-grafting, temporal mask, and train-only gradient checks. No games."""
from types import SimpleNamespace as NS
import numpy as np
import torch
from ..response_pair import describe,contrast,Response,WIDTH


def main():
    t=lambda row,turn,v:(row,turn,np.full(WIDTH,v,dtype='f4'))
    s=NS(visible_row=10,baseline_role=2,proposal_role=3,turn=4,a=0,b=1,
         parent_id=98,is_handoff=True)
    nxt=NS(visible_row=15)
    frames={0:[t(9,5,.6),t(16,5,.9)],2:[t(20,5,.1)],3:[t(17,4,.7),t(40,5,.4)]}
    assert np.allclose(contrast(s,nxt,frames),.3)
    frames[0].insert(1,t(15,5,.7))
    assert np.allclose(contrast(s,nxt,frames),.6)
    frames[2]=[t(20,4,.3),t(21,6,.9)]
    assert contrast(s,nxt,frames) is None
    s.proposal_role=1
    assert np.allclose(contrast(s,None,{1:[t(20,5,.2)],2:[t(25,5,.4)]}),-.2)
    g=np.zeros(98,"f4")
    ob=dict(global_vec=g,entity=np.zeros((0,95),"f4"),legal=np.eye(9,dtype="f4"))
    assert describe(ob) is None
    g[80]=g[31]=1.
    assert describe(ob) is None
    g[31]=0.
    assert describe(ob).shape==(WIDTH,)
    gen=torch.Generator().manual_seed(812)
    x=torch.randn(2,3,8,generator=gen,requires_grad=True)
    out={"choices":x,"context":torch.randn(2,8,generator=gen),"logits":torch.zeros(2,3)}
    u=NS(visible_row=12,is_handoff=False)
    y=np.ones(WIDTH,"f4")
    h=Response({10:y},8,"cpu")
    assert h.loss(out,[u])==0.
    h.loss(out,[s,u]).backward()
    assert h.clip_ok()
    h.step()
    x.grad=None
    v=h.loss(out,[s,u])
    v.backward()
    assert x.grad[0,0].norm()>0 and torch.equal(x.grad[0,0],-x.grad[0,1])
    assert x.grad[0,2].norm()==0 and x.grad[1].norm()==0
    s.a,s.b=1,0
    h.labels[10]=-y
    assert torch.allclose(h.loss(out,[s,u]),v)
    print("passed pre-fork endpoint, later-assistance exclusion, exact turn, missing peer, prompts, masked & antisymmetric gradients",flush=True)


if __name__=="__main__":main()
