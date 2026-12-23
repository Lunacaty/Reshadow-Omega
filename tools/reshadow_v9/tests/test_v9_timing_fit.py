"""No games: exercise exact handoff boundaries, no timing aliases or split leaks."""
from types import SimpleNamespace as NS
import torch
import numpy as np
from ..timing_fit import decisions,round_rows,partitions,Tilt,fold,readiness
from ..ladder import condition


def main():
    torch.manual_seed(62179)
    rows=[[0,5,0,5,1,0,1],[0,4,0,6,3,0,2],[0,5,0,6,1,0,2],[0,5,0,5,1,0,1]]
    arms=[[0,k,v]for k,v in [(5,1),(7,0),(8,0),(4,0),(6,0),(9,1)]]
    def make(l,r):return decisions(dict(arms=arms,plans=[dict(parent=0,left=l,right=r)],rows=rows))
    w=make([0,2],[0,1])
    assert w[0]==(0,0,1,0) and w[2][:2]==(1,0) and w[1][:2]==(0,1)
    assert not make([0,2],[]) and set(make([0,3,2],[0,1]))=={1,2}
    assert make([0],[0])[0]==(0,0,1,0)
    pool=[NS(parent_id=k,k=j,arm_role=r,is_handoff=True)for k in range(25)
          for j,r in ((1,5),(2,4),(2,5))]
    a,b=partitions(pool,[])
    assert a and b and not {z.parent_id for z in a}&{z.parent_id for z in b}
    assert len({id(s)for j in range(3)for s in round_rows(a,j)})==len(a)
    def sample(vals):
        p,b,r,y=vals
        return NS(is_handoff=True,za=p,zb=b,redraw_a=r,redraw_b=y,
                old_logits=np.array([1.1,.8],np.float32),a=1,b=0)
    examples=list(map(sample,w.values()))
    assert list(map(condition,examples))==[.5,1.,-1.]
    head=torch.nn.Sequential(torch.nn.Linear(6,5),torch.nn.SiLU(),torch.nn.Linear(5,1))
    t=Tilt(head,torch.zeros(6),torch.eye(6),.002)
    x=torch.randn(3,2,6,requires_grad=True)
    hook=head[0].register_forward_hook(t.forward)
    z=head(x).squeeze(-1);loss=t.loss(dict(logits=z),examples)+z.square().mean()
    loss.backward()
    assert t.clip_ok() and t.d.grad.abs().max()>0 and x.grad.abs().max()>0
    t.step()
    with torch.no_grad():y=head(x)
    hook.remove()
    assert torch.allclose(y,fold(head,t.d.detach(),t.mean,t.rot)(x),atol=2e-6)
    assert not readiness(dict(trained=dict(net=20),untouched=dict(net=-1)))
    print("both futures, repeated intervention excluded, two releases, parent split, 3-round cadence, trunk gradients and fold")
if __name__=="__main__":main()
