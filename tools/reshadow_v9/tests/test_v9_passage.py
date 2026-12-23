"""Check the new interval clocks and three-actor wiring. No training."""
import torch,sys
from pathlib import Path
from .test_v9_ladder import Probe,reject
from ..passage import Passage
from ..passage_data import bars,BASE
from ..bridge_trial import report
from ..bridge_fit import sha
from ..wave_client import run_v9_wave
from ..paired_evidence import weights_sha256
from ..playbook_bank import Book

class Seen(Probe):
    def __init__(self,k):
        super().__init__();self.register_buffer("k",torch.tensor(k))
        self.n=0
    def forward(self,graph,batch,use_rule_cache=True):
        self.n+=len(batch.legal)
        s=torch.arange(batch.legal.shape[1])[None,:].float().expand(len(batch.legal),-1)
        return dict(logits=s*self.k)

def main(dll,folder):
    torch.set_num_threads(1)
    code=Path(folder);code.mkdir()
    assert sha(code.parents[1].parent/"jobs/v9_campaign_68_book/outcome.json")==BASE
    torch.manual_seed(417)
    x=Passage(16);t=torch.randn(2,4);a=torch.randn(2,4,16);state=torch.randn(2,16);mem=torch.randn(2,16)
    mask=torch.ones(2,4,dtype=torch.bool);mask[1,3]=False
    out,z,q=x(t,a,state,mem,mask)
    assert torch.equal(out[mask],t[mask]) and out[1,3]<-999
    with torch.no_grad():x.bind[-1].weight.normal_()
    out,z,q=x(t,a,state,mem,mask)
    order=[2,1,3,0]
    p,zz,h=x(t[:,order],a[:,order],state,mem,mask[:,order])
    for left,right in [(p,out[:,order]),(z,zz),(h,q[:,order])]:torch.testing.assert_close(left,right)
    def entry(turn,move):
        return dict(b=dict(turn=turn,move=move,hand=[],field=[],foe=20,epoch=0,pp=0,hp=20,face=False),
                    next=[],field=[],foe=20,epoch=0,pp=0,hp=20)
    y,f=bars([entry(t,c)for t,c in enumerate(["Mulligan","PlayCard","Attack","FuseCards"])])
    assert y[0,16]==1 and y[0,17]==0 and y[1,17]==1 and y[3,1]==1 and f.tolist()==[True,True,True,False]
    u,v,w=Seen(1),Seen(-1),Seen(2)
    opts=dict(decksearch_cmd=["dotnet",dll],student_model=u,device="cpu",opponent_model=w,
        mode="natural",count=3,seed=270519041,lanes=4,workers=2,max_turn_span=0,
        record_natural_steps=False,k_schedule="1")
    reject(lambda:run_v9_wave(**opts,out_dir=code/"bad",bare_comparator=v,split="val",solver_budget=0))
    with Book(code,guard=True) as g:
        try:run_v9_wave(**opts,out_dir=code/"off-grid",split="train",solver_budget=12,playbook_sink=g)
        except (RuntimeError,EOFError,ValueError):pass
        else:raise AssertionError("off-grid run accepted")
        assert "whole rotations"in (code/"off-grid/wave.stderr.log").read_text() and not(u.n or v.n or w.n)
    r,_=run_v9_wave(**opts,out_dir=code/"wave",split="val",bare_comparator=v,solver_budget=0,bare_pair=True)
    a,b,c=map(weights_sha256,(u,v,w))
    z=report(code/"wave",3,a,b,opponent_hash=c)
    reject(lambda:report(code/"wave",3,a,b,opponent_hash=b))
    assert all(m.n>0 for m in (u,v,w))and not r.samples and z["changed"]==3
    print("passage contract",u.n,v.n,w.n,z["changed"],flush=True)
if __name__=="__main__":main(*sys.argv[1:])
