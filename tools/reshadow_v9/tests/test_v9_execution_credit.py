from types import SimpleNamespace
import torch
from ..bound_program import H,G,R,WIDTH,BoundProgram

def main():
    m=BoundProgram(32,G,True).eval()
    with torch.no_grad():
        m.intents.weight.zero_();m.intents.bias.fill_(-.3)
        m.intents.bias[2*R+2]=2.3
        m.benefit[-1].bias[1]=.6
    b=SimpleNamespace(global_vec=torch.zeros(1,98),entity=torch.zeros(1,H,128),entity_rule=torch.zeros(1,H,dtype=torch.long),
        legal=torch.zeros(1,2,36),legal_valid=torch.tensor([[True,True]]),subject=torch.tensor([[0,-1]]),
        target=torch.tensor([[-1,-1]]),material_idx=torch.tensor([],dtype=torch.long),material_ptr=torch.zeros(3,dtype=torch.long))
    b.global_vec[0,0]=.2;b.global_vec[0,11]=1./9.
    b.entity[0,0,0]=1.;b.entity[0,0,7]=1.;b.entity[0,0,15]=.1
    q=torch.tensor([[.4,.3]]);a=torch.zeros(1,2,32);v=torch.zeros(1,32);e=torch.zeros(1,H,32)
    empty=torch.zeros(1,H+1,WIDTH)
    w=m(q,a,v,v,b,empty,e)
    assert w["selected"].tolist()==[2]
    def inhibit(mod,args,out):
        x=out.clone()
        x[:,1]=-1.;return x
    handle=m.rescore.register_forward_hook(inhibit)
    stop=m(q,a,v,v,b,w["option"],e)
    handle.remove()
    assert stop["selected"].tolist()==[0] and torch.equal(stop["anchor"],stop["logits"])
    assert stop["launch_value"][0,1]>0 and stop["renew_value"][0,1]<0
    print("execution credit: positive start and negative renewal can coexist")
if __name__=="__main__":main()
