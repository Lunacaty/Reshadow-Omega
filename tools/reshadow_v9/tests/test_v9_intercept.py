"""The intercept scan changes only probability mass vs null."""
import torch
from ..intercept_trial import grid,select,trust_step
from .test_v9_ladder import reject

def main():
    torch.manual_seed(47);torch.set_num_threads(1)
    q=torch.randn(13,10)
    q[3,3:]=-1.e4
    prior=torch.randn(13,9);prior[3,2:]=-1.e4
    b=prior.argmax(-1);shift=torch.arange(21)/4
    v=grid(prior,q,b,shift)
    for i,x in enumerate(shift):
        scoring=q.clone();scoring[:,1:]-=x
        y=prior+2*torch.relu(torch.softmax(scoring,1)[:,1:]-.22)
        assert (y.argmax(1)!=b).sum()==v[i]
    assert select([30,4,2,0],100,.024)==2
    assert select([5,4,3],100,.024)is None
    reject(lambda:select([4,0],100,0))
    from ..model import V9ModelConfig,ReshadowV9Model
    from ..support_fit import expand, merge
    import copy
    slow=ReshadowV9Model(V9ModelConfig(state_dim=32,rule_dim=16,state_heads=4,rule_heads=2,
            state_layers=2,rule_layers=1,dropout=0.,action_chunk_size=32))
    fast=copy.deepcopy(slow);opt=torch.optim.AdamW(fast.parameters())
    expand(fast,opt,dict(lr=5.e-7,support_lr=.001))
    first=next(fast.parameters())
    with torch.no_grad():first.add_(1.)
    aux=copy.deepcopy(fast.support.state_dict())
    reject(lambda:trust_step(fast,slow,0.))
    reject(lambda:trust_step(fast,fast,.25))
    receipt=trust_step(fast,slow,.25)
    torch.testing.assert_close(first,next(slow.parameters())+.25)
    assert all(torch.equal(v,aux[k])for k,v in fast.support.state_dict().items())
    assert receipt["shared"]==len(list(slow.parameters()))
    print("quarter shared step, all learner layers kept, auxiliary untouched")
if __name__=="__main__":main()
