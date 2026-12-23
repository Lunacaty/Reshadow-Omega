"""New addressed-plan contract only: versioning, distinct equal cards, action
permutation + CSR, delayed labels and a small owner-only live smoke."""
import torch,sys
from types import SimpleNamespace
from pathlib import Path
from .test_v9_ladder import Probe,reject
from ..stock_plan import H,W,K,StockLayer,StockState,relations,align,conditioned
from ..stock_days import annotate,targets
from ..stock_learning import upgrade,optimizer
from ..episode_course import origin
from ..wave_client import run_v9_wave

def row(t,pairs,after,src=0,action="EndTurn",mats=None):
    raw=lambda q:[v for u,c in q for v in (u,c,0)]
    return dict(b=dict(turn=t,legal=2,hand=raw(pairs),epoch=0,src=src,move=action,mats=mats,field=[],choice=[]),
                next=raw(after),field=[])
def check():
    cards=[(1,100),(2,100),(3,200)]
    q=[row(2,cards,cards),row(3,cards,cards[:2],3,"PlayCard"),
       row(5,cards[:2],[(1,300)],1,"FuseCards",[2])]
    v=annotate(q)
    assert v[0][1][:3].tolist()==[6,4,2]and v[2][1][:2].tolist()==[5,3]
    q[1]["b"]["epoch"]=1
    assert v[0][1].sum()>0 and annotate(q)[0][1].sum()==0
    reject(lambda:targets([dict(side="probe")]))
    prev=torch.zeros(1,H,W)
    prev[0,0,:4]=torch.tensor([10,1,1,0])
    prev[0,1,:4]=torch.tensor([20,1,1,0])
    prev[0,0,4+2]=1;prev[0,1,4+4]=1
    keys=prev[:,:,:4].clone()
    keys[0,[0,1]]=keys[0,[1,0]].clone()
    keys[0,1,1]+=1
    carry=align(keys,prev)
    assert float(carry.sum())==1. and carry[0,0,4]==1
    z=torch.empty(1,3,dtype=torch.long).fill_(-1)
    ent=torch.zeros(1,2,128)
    ent[:,:,0]=1;ent[:,:,7]=1;ent[:,:,15]=torch.tensor([.25,.5])
    g=torch.ones(1,98);g[:,11]=2/9
    m=StockLayer(16,K)
    b=SimpleNamespace(subject=torch.tensor([[0,1,-1]]),target=z,entity=ent,entity_rule=z[:,:2],global_vec=g,
        legal=torch.zeros(1,3,36),legal_valid=torch.ones(1,3,dtype=torch.bool),
        material_ptr=torch.tensor([0,0,0,2]),material_idx=torch.tensor([0,1]))
    acts=torch.randn(1,3,16);h=torch.randn(1,16)
    e=torch.randn(1,2,16);bias=torch.randn(1,3)
    with torch.no_grad():
        q=m(bias,acts,h,h,b,prev,e)
        assert torch.equal(q["logits"],bias)
        assert torch.equal(relations(b,q["stock_mask"])[0,2,:2,2],torch.ones(2))
        m.touch.bias[0]=1;m.key.bias.fill_(.01)
        q=m(bias,acts,h,h,b,prev,e)
        goals=torch.zeros(1,H,K);goals[0,1,1]=1
        y=conditioned(bias,q["impact"],goals,b.legal_valid)
        assert y[0,1]-bias[0,1]>.9 and y[0,0]-bias[0,0]<.1
        p=[2,0,1];b.subject=b.subject[:,p];b.material_ptr=torch.tensor([0,2,2,2])
        q2=m(bias[:,p],acts[:,p],h,h,b,prev,e)
        torch.testing.assert_close(q2["logits"],q["logits"][:,p])

def main(dll,folder):
    torch.set_num_threads(1);torch.manual_seed(7701364)
    f=Path(folder);f.mkdir()
    check()
    a=origin(f.parents[1].parent/"jobs","cpu")
    m=upgrade(a,"cpu")
    optimizer(m,dict(body=1e-6,new=.0005))
    with torch.no_grad():m.options.touch.weight.normal_(0,.05)
    r,_=run_v9_wave(["dotnet",dll],f/"wave",m,"cpu",opponent_model=Probe(),mode="natural",
        split="val",seed=276521129,count=2,lanes=4,workers=2,bare_pair=True,record_natural_steps=False,
        solver_budget=0,max_turn_span=0)
    u=r.cost["option_policy"]
    assert u["parents"]==2 and u["menus"]>3 and u["assignments"]>0 and not r.samples
    assert not r.cost["proposal_transitions"]
    print("stock contract",u,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
