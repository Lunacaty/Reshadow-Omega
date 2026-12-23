"""Terminal and ordering tripwires for the new whole-menu sequence criterion."""
from types import SimpleNamespace as NS
import numpy as np
import torch
from ..prefix_credit import targets,Prefix


def make(p,ys):
    def row(i):
        return NS(is_handoff=True,training_eligible=True,visible_row=10*p+i,k=i,turn=1+i,
                za=ys[i+1],zb=ys[i],parent_id=p,a=2,b=0,old_logits=np.array([.5,-1.,-.2]),
                legal=np.eye(3),subject=np.arange(3),target=np.zeros(3),
                product_rule=np.zeros(3),action_rule=np.zeros(3),
                material_ptr=np.zeros(4,dtype=int),material_idx=np.array([]))
    return [row(i)for i in range(len(ys)-1)]


def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("invalid sample survived")


def main():
    rows=make(0,[0,0,1,0,1])+make(1,[1,1,0])+make(2,[0,1,0])+make(3,[0,np.nan])
    labels,stats=targets(rows)
    assert {k:v[0]for k,v in labels.items()}=={0:2,1:2,2:0,10:0}
    assert stats["cross"]==stats["exit"]==stats["missing"]==stats["flat"]==1
    model=Prefix(labels)
    log=torch.tensor([[1.,.8,.7,12.],[.4,2.,.6,10.],[2.,.2,.3,4.],[.4,.3,.1,5.],
                      [.8,.1,.3,8.],[.2,.1,0.,4.],[.2,1.,.9,3.],[.2,.1,.3,7.]],requires_grad=True)
    loss=model.loss({"logits":log},rows);loss.backward()
    assert log.grad[1,2]<log.grad[0,2]<0 and log.grad[1,1]>0 and log.grad[1,0]==0
    assert log.grad[:,3].count_nonzero()==0 and log.grad[2:].count_nonzero()==0
    reject(lambda:model.loss({"logits":log[:1]},rows[:1]))
    rows[3].training_eligible=False
    reject(lambda:targets(rows))
    rows[3].training_eligible=True
    rows[1].zb=1.
    reject(lambda:targets(rows))
    print("passed first adequate exit, whole menu, weak link, padded rivals, eligibility, missing & disconnected rows")


if __name__=="__main__":main()
