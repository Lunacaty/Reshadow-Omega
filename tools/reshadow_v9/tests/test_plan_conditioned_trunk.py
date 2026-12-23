"""One network, neutral conversion, plan reaches both heads, and label guard."""
import torch
from ..schema import V9Batch,V9FeatureSpec,V9RuleGraphData
from ..model import ReshadowV9Model,V9ModelConfig
from ..plan_input import PublicPlan,from_frozen_actor
from ..plan_feedback import RouteOutcome,matched_routes,actor_sequence,impartial_value,option_margin,preserve_neutral_policy

def run():
    torch.set_num_threads(1);torch.manual_seed(94831)
    G,F,E,T,A=1,V9FeatureSpec(),2,1,3
    x=V9Batch(global_vec=torch.randn(G,F.global_dim),entity=torch.randn(G,E,F.entity_dim),
        entity_valid=torch.ones(G,E,dtype=torch.bool),entity_rule=torch.zeros(G,E,dtype=torch.long),
        event=torch.randn(G,T,F.event_dim),event_valid=torch.ones(G,T,dtype=torch.bool),
        legal=torch.randn(G,A,F.legal_dim),legal_valid=torch.ones(G,A,dtype=torch.bool),
        subject=torch.tensor([[1,0,-1]]),target=torch.tensor([[-1,1,-1]]),
        action_rule=torch.zeros(G,A,dtype=torch.long),product_rule=torch.full((G,A),-1,dtype=torch.long),
        material_ptr=torch.zeros(G*A+1,dtype=torch.long),material_idx=torch.zeros(0,dtype=torch.long))
    g=V9RuleGraphData.make_minimal_toy(num_rules=4,spec=F)
    a=ReshadowV9Model(V9ModelConfig(rule_dim=24,rule_layers=1,state_dim=24,state_heads=4,state_layers=2,dropout=0.)).eval()
    m=from_frozen_actor(a)
    before=a(g,x)
    data=torch.zeros(G,2,16);data[0,0,0]=1;data[0,1,1]=1;data[0,1,5]=.75
    good=PublicPlan(data,torch.ones(G,2,dtype=torch.bool),torch.tensor([[-1,0]]))
    assert all(torch.equal(m(g,x,public_plan=good)[k],before[k])for k in ("wdl","logits"))
    with torch.no_grad():
        m.plan_input.global_write.weight.normal_(0,.07);m.plan_input.entity_write.weight.normal_(0,.04)
    z=m(g,x,public_plan=good)
    assert any((z["wdl"]-before["wdl"]).abs().flatten()>.001)
    assert any((z["logits"]-before["logits"]).abs().flatten()>.001)
    b=PublicPlan(data.flip(1),good.valid,good.binding.flip(1))
    for k in ("wdl","logits"):torch.testing.assert_close(m(g,x,public_plan=b)[k],z[k])
    bad=PublicPlan(data,good.valid,torch.tensor([[-1,2]]))
    try:m(g,x,public_plan=bad)
    except ValueError:pass
    else:raise AssertionError("invisible plan entity")
    def endpoint(out,seat=("c","c"),root="r"):return RouteOutcome(root,"c",seat,"train",tuple(zip(("x","y","z"),out)))
    left=endpoint([0,.5,None]);right=endpoint([1,.5,1])
    q=matched_routes(left,right);assert q["common"]==2 and q["delta"]==.5 and q["unresolved"]==1
    alt=matched_routes(endpoint([0,1,0]),endpoint([1,0,1]));assert alt["direction"]==0
    try:matched_routes(left,endpoint([1,.5,1],seat=("c","other")))
    except ValueError:pass
    else:raise AssertionError("invalid asymmetric closed loop")
    labels=torch.tensor([1]);w=torch.ones(1);d=torch.tensor([q["right"]])
    l=actor_sequence(z["logits"],x.legal_valid,torch.tensor([0]),labels,w)
    v=impartial_value(z["wdl"],d,labels,w)
    j=option_margin(before["wdl"],z["wdl"],torch.tensor([q["delta"]]),w)
    r=preserve_neutral_policy(m(g,x)["logits"],before["logits"],x.legal_valid,w)
    assert abs(float(r.detach()))<1e-7
    (v+l+j+r).backward()
    assert m.plan_input.global_write.weight.grad.abs().sum().item()>0
    assert m.global_proj[0].weight.grad.abs().sum().item()>0
    assert m.wdl_head[-1].weight.grad.abs().sum().item()>0
    print("same actor initialization exact; common trunk policy/value condition, causal/outcome guards, full trunk gradient")
if __name__=="__main__":run()
