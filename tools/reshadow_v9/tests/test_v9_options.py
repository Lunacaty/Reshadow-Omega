"""A new option switch, a held resource, scope isolation and tiny live paired menus."""
import sys,torch,numpy as np,json
from pathlib import Path
from types import SimpleNamespace
from .test_v9_ladder import Probe,reject
from ..episode_course import origin
from ..option_learning import upgrade,optimizer
from ..options import OptionState,OptionLayer
from ..option_segments import segment
from ..wave_client import run_v9_wave

def row(t,before,after,src,epoch=0):
    def hand(ids):return [v for x in ids for v in (x,123,0)]
    return dict(b=dict(turn=t,move="PlayCard",hand=hand(before),epoch=epoch,
            src=src,legal=2,pp=1,field=[],foe=20,hp=20,face=False),
            next=hand(after),pp=0,epoch=epoch,field=[],foe=20,hp=20)

def check():
    x=[row(0,[],[],0),row(1,[],[2],0),row(2,[2],[2],0),
       row(3,[2],[3],2),row(4,[3],[],3),row(5,[],[],0)]
    chunks=list(segment(x))
    assert chunks[0][0]==[0,1,2,3,4]and chunks[0][2]==2 and len(chunks)==2
    x[3]["b"]["epoch"]=x[3]["epoch"]=1
    assert list(segment(x))[0][0]==[0,1]
    state=OptionState("cpu")
    meta=np.zeros((2,16),int);meta[:,0]=[1,2];meta[:,3]=5;meta[:,8]=3;meta[:,2]=[1,2]
    assert list(state.take(meta))==[-1,-1]
    state.update(meta,torch.tensor([0,3]));assert list(state.take(meta[::-1]))==[3,0]
    state.drop(2);assert list(state.take(meta))==[0,-1]
    state.drop(1)
    meta[:,3]=6;reject(lambda:state.take(meta))
    m=OptionLayer(16,4)
    z=torch.randn(3,5);a=torch.randn(3,5,16);s=torch.randn(3,16);v=torch.randn(3,16)
    mask=torch.ones(3,5,dtype=torch.bool);mask[:,-1]=False
    with torch.no_grad():
        m.rank.weight.zero_();m.rank.bias.zero_();m.affinity.bias.fill_(1)
        prev=torch.tensor([-1,2,1])
        r=m(z,a,s,v,mask,prev)
        assert r["option"].tolist()==[0,2,1]and torch.equal(r["logits"][mask],z[mask])
        m.affinity.bias.fill_(-1);m.worker[-1].weight.normal_()
        r=m(z,a,s,v,mask,prev)
        assert r["option"].tolist()==[0,0,0]
        j=[2,4,3,0,1]
        q=m(z[:,j],a[:,j],s,v,mask[:,j],prev)
        torch.testing.assert_close(q["conditional"],r["conditional"][:,j])
        reject(lambda:m(z,a,s,v,mask,None))
class Walker(Probe):
    cfg=SimpleNamespace(rule_format="tree-v1",option_count=4)
    def forward(self,graph,batch,use_rule_cache=True,previous_option=None):
        z=super().forward(graph,batch)["logits"]
        return dict(logits=-z,option=(previous_option+1)%4)
def main(dll,folder):
    torch.set_num_threads(1)
    f=Path(folder);f.mkdir()
    check()
    a=origin(f.parents[1].parent/"jobs","cpu");m=upgrade(a,"cpu",8)
    optimizer(m,dict(body=.000001,new=.0005))
    policy=Walker();policy.register_buffer("new",torch.tensor([17.]))
    r,_=run_v9_wave(["dotnet",dll],f/"wave",policy,"cpu",opponent_model=Probe(),
        mode="natural",split="val",count=4,lanes=8,workers=2,seed=273857911,bare_pair=True,
        record_natural_steps=False,solver_budget=0,max_turn_span=0)
    u=r.cost["option_policy"]
    assert u["parents"]==4 and u["menus"]>10 and u["carry"]==0 and u["switch"]==u["menus"]-4
    assert not r.samples and not r.cost["proposal_transitions"]
    print("option contract",u,flush=True)
if __name__=="__main__":main(*sys.argv[1:])
