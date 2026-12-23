"""Only the new opportunity geometry. No replay or game execution."""
from types import SimpleNamespace as NS
import copy, torch
from ..menu_ledger import ledger,MenuLedger,COLUMNS,WIDTH

def example():
    B,A,E=1,9,7
    x=torch.zeros(B,E,128);l=torch.zeros(B,A,36)
    x[0,:,7]=1;x[0,:3,0]=1
    x[0,:3,13]=torch.tensor([.0,.0,.3])
    x[0,:3,14]=torch.tensor([.2,.2,.3])
    x[0,3:5,1]=1;x[0,4,7]=-1
    x[0,3,[20,46]]=1;x[0,3,[16,18,22]]=torch.tensor([.4,.3,.5])
    x[0,4,[16,18,26]]=torch.tensor([.2,.2,1.])
    x[0,5,[61,64]]=1;x[0,5,63]=.25
    x[0,6,1]=1
    g=torch.zeros(B,98);g[:,3:5]=.4;g[:,2]=.5
    l[0,torch.arange(9),[0,0,0,2,2,6,6,7,1]]=1
    l[0,2,10]=.3;l[0,5,16]=1;l[0,8,10]=.2
    return NS(entity=x,entity_rule=torch.tensor([[1,1,2,3,4,1,7]]),entity_valid=torch.ones(B,E,dtype=torch.bool),
        legal=l,legal_valid=torch.ones(B,A,dtype=torch.bool),subject=torch.tensor([[0,1,2,2,2,3,3,-1,6]]),
        target=torch.tensor([[-1,-1,-1,-1,-1,-1,4,-1,-1]]),product_rule=torch.tensor([[-1,-1,-1,6,6,-1,-1,-1,-1]]),
        material_ptr=torch.tensor([0,0,0,0,1,3,3,3,3,3]),material_idx=torch.tensor([0,0,1]),global_vec=g)

def move(b,order):
    q=copy.deepcopy(b);ids=torch.tensor(order)
    for k in ("legal","legal_valid","subject","target","product_rule"):
        setattr(q,k,getattr(b,k)[:,ids])
    rows=[b.material_idx[b.material_ptr[i]:b.material_ptr[i+1]] for i in order]
    q.material_ptr=torch.tensor([0]+[len(r)for r in rows]).cumsum(0)
    q.material_idx=torch.cat(rows)
    return q

def main():
    b=example();x=ledger(b,9);w=lambda a,k:float(x[0,a,COLUMNS.index(k)])
    assert x.shape==(1,9,WIDTH) and torch.isfinite(x).all()
    assert w(0,"live_substitute")==1 and w(3,"live_substitute")==1 and w(4,"live_substitute")==0
    assert w(3,"same_product")>0 and w(4,"deck_possible")==1
    assert .39<w(6,"trades_face")<.41 and w(5,"trades_face")==0 and w(6,"recipient_ward")==1
    assert .39<w(7,"passes_face")<.41 and w(8,"priced_out")>0
    changed=copy.deepcopy(b);changed.entity[0,1,13]=.2
    assert ledger(changed,9)[0,0,COLUMNS.index('live_substitute')]==0
    changed=copy.deepcopy(b);changed.entity[0,5,64]=-1
    assert ledger(changed,9)[0,0,COLUMNS.index('deck_possible')]==0
    prompt=copy.deepcopy(b);prompt.legal.zero_();prompt.legal[:,:,8:10]=1;prompt.legal[:,:,27]=.125
    y=ledger(prompt,9);assert y[0,4,COLUMNS.index('choice_overlap')]>0 and y[...,COLUMNS.index('spend_hand')].sum()==0
    prompt.legal[:,:,27]=.375
    assert ledger(prompt,9)[0,4,COLUMNS.index('spend_hand')]>.39
    q=move(b,[8,6,1,7,2,5,3,4,0]);v=ledger(q,9)
    torch.testing.assert_close(v,x[:,[8,6,1,7,2,5,3,4,0]])
    q=move(b,list(range(9))+[4,5]);q.legal_valid[0,9:]=False
    torch.testing.assert_close(ledger(q,9)[:,:9],x)
    q=move(b,[4,3]*1148)
    assert ledger(q,9).shape==(1,2296,WIDTH)
    m=MenuLedger(16)
    assert torch.count_nonzero(m(b,9,torch.ones(1,16)))==0
    print("ledger contract",WIDTH,"columns, schedule neutral, order, padding, 2296, payment, prompt, trade, duplicate, unknown")
if __name__=="__main__":main()
