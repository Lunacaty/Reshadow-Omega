"""Only the added projection, optimizer migration and conditional labels."""
from types import SimpleNamespace as NS
import torch
import numpy as np
from ..model import V9ModelConfig,ReshadowV9Model
from ..counterrank import expand,loss,high_watermark
from .test_v9_ladder import reject


def main():
    torch.manual_seed(2431);torch.set_num_threads(1)
    model=ReshadowV9Model(V9ModelConfig(state_dim=32,rule_dim=16,state_heads=4,rule_heads=2,
                   state_layers=2,rule_layers=1,dropout=0.,action_chunk_size=32))
    opt=torch.optim.AdamW(model.parameters())
    s=model.action_scorer;layer=s.score_head[0]
    p=layer.weight;moment=torch.randn_like(p)
    opt.state[p]=dict(step=torch.tensor(19.),exp_avg=moment,exp_avg_sq=moment.square())
    x=torch.randn(79,128);original=s.score_head(x).detach()
    report=expand(model,opt)
    if report["new_scalars"]!=2048 or p in opt.state:raise ValueError()
    v=opt.state[layer.weight]
    assert v["step"]==19 and torch.equal(v["exp_avg"][:,:128],moment) and not v["exp_avg_sq"][:,128:].any()
    values=s.score_head(torch.cat([x,torch.randn(79,64)],1))
    torch.testing.assert_close(original,values,atol=1.e-6,rtol=1.e-5)
    reject(lambda:expand(model,opt))
    other=ReshadowV9Model(model.cfg)
    other.load_state_dict(model.state_dict(),strict=True)
    assert other.action_scorer.decision_cross
    def point(i,a,b):
        return NS(a=1,b=0,za=a,zb=b,old_logits=np.array([1.,.2]),training_eligible=True,
            k=i,parent_id=1,is_handoff=True,legal=[1,2],scale=1.,intent=1,required=2)
    f=point(1,0,0);n=point(2,1,0)
    assert high_watermark([f,n])==(2,1.) and high_watermark([f]) is None
    reject(lambda:high_watermark([n,f]))
    fake=NS(old_logits=torch.tensor([[1.,.2],[1.,.2],[.05,.049]]),
            legal_valid=torch.ones((3,2),dtype=torch.bool),value_mask=torch.zeros(3,dtype=torch.bool))
    free=NS(is_handoff=False,old_logits=np.array([.05,.049]))
    old=fake.old_logits.clone();old[2,1]=.052
    scores=old.requires_grad_();cost=loss(scores,fake,[f,n,free]);cost.backward()
    assert scores.grad[:2,1].max()<0 and scores.grad[2,1]>0
    reject(lambda:loss(scores,fake,[f,free,free]))
    print("original projection, Adam columns, strict reload, rescue/return and rank guards")
if __name__=="__main__":main()
