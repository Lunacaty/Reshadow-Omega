from types import SimpleNamespace
from ..program_probe import Practice
from ..bound_program import H,G,R,WIDTH
import torch

def fixture(t,merit=.13):
    b=SimpleNamespace(global_vec=torch.zeros(1,98),legal_valid=torch.tensor([[True,True]]))
    b.global_vec[:,0]=t/12
    goal=torch.zeros(1,H,G,R);goal[0,1,1,1]=1
    relates=torch.zeros(1,2,H,3);relates[0,1,1,0]=1
    touch=torch.zeros(1,2,3,R-1);touch[0,1,0,0]=2
    y=dict(roles=goal,exists=torch.ones(1,H,dtype=torch.bool),anchor=torch.tensor([[1.,.2]]),
        rel=relates,touch=touch,query=torch.zeros(1,2,16),object=torch.zeros(1,H,R-1,16),
        goal_emb=torch.zeros(G,16),manager=torch.tensor([[0.,merit,0.,0.,0.]]),
        option=torch.zeros(1,H+1,WIDTH))
    y["option"][0,1,0]=.17
    return b,y

def main():
    p=Practice()
    for t,v,want in ((1,.13,1),(2,.12,1),(4,-.25,0),(5,.8,0)):
        b,y=fixture(t,v);p.act([15],b,y)
        assert y["logits"].argmax(1).tolist()==[want]
    assert p.events[15]["kind"]==1 and p.events[15]["assets"]==1
    assert p.events[15]["end"]=="invalid" and len(p.events[15]["actions"])==2
    b,y=fixture(3);y["rel"].zero_()
    p.act([17],b,y);assert 17 not in p.events
    print("self-execution plan: linked alternate, continuation, abandon and no unbound edit")
if __name__=="__main__":main()
