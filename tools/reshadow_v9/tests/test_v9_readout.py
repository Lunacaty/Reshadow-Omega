from ..score_window import Menus,partition,reserve,select
from .test_v9_prefix import reject,make
from ..prefix_credit import targets
import torch


def main():
    s=make(0,[0,0,1])+make(1,[1,0])
    labels,_=targets(s)
    assert len(select(s,labels))==3
    reject(lambda:select(s[:-1],labels))
    s[1].training_eligible=False
    reject(lambda:select(s,labels))
    # Two parent-level splits; no handoff or natural row may cross the split.
    rows=[]
    for flag in (False,True):
        pos,neg=[i for i in range(100) if reserve("test",i)==flag][:2]
        rows.extend([(("test",pos),0,1,2,2,1.,2,0,2),
                     (("test",pos),1,2,2,2,1.,3,0,3),
                     (("test",neg),2,1,0,1,1.,3,1,1),
                     (("test",pos),3,0,-1,0,0.,2,0,1)])
    inp=torch.tensor([.4,.0,.5,.4,.3,.0,.3,.2,.3,.299]*2)[:,None]
    train,check=partition(rows,inp)
    assert not set(train.groups).intersection(check.groups)
    reject(lambda:Menus(rows[1:4],inp[2:10]))
    head=torch.nn.Identity()
    train.init_from(head,0.)
    q=train.init.clone().requires_grad_()
    loss=train.cost(q);loss.backward()
    assert q.grad[1]<q.grad[4]<0 and q.grad[2]>0 and q.grad[3]==0
    assert train.report(head,0.)["chain"]==0
    m=q.detach().clone()
    m[9]+=.2
    assert train.cost(m)>loss
    old=train.features.clone()
    train.features[1,0]+=.6;train.features[4,0]+=.7
    a=train.report(head,0.)
    assert a["chain"]==a["all_cross"]==1 and a["adopted"]==2 and not a["drift"]
    train.features=old
    print("readout contract: frozen masks, uneven legal menus, menu-only proxy, whole-parent reserve, no orphan labels")


if __name__=="__main__":main()
