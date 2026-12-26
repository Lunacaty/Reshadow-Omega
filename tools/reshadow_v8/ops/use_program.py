"""Validate R99's conditional use experiments after both arms finish."""
import numpy as np
from wave import sha


def seal(root,raw,windows,player,train,play,ctrl,values):
    if any(d["samples"]!=d["questions"]*2+d["discovery"]+d["viable"]+d["validation"]*2 or
           d["applied"]!=d["accepted"]+d["more"] or d["two"]>d["across"] or
           d["across"]>d["more"] or d["validation"]!=3*d["selected"]+2*d["contested"] or
           d["accepted"]>d["verified"] or d["selected"]>d["proven"] or d["primary"]>d["accepted"]
           for d in windows):
        raise ValueError("inconsistent compiled policy")
    if not train:
        if any(r.get("proof_table") for r in raw.values()):raise ValueError("held programs")
        return None
    if any(raw[i].get("proof_table") for i in ctrl):raise ValueError("unexpected baseline experiment")
    if player is None:return None
    h,g,x,y,xe,ye=[np.concatenate(col) for col in zip(*player.tape)]
    n=sum(s["questions"] for s in windows)
    if (len(h)!=n or not np.array_equal(play[h[:,0]//2],h[:,0]) or
        np.unique(h[:,:2],axis=0).shape[0]!=n or len(x)!=h[:,3].sum() or len(y)!=h[:,4].sum()):
        raise ValueError("unpaired public resource menus")
    table=np.array([raw[i]["proof_table"][j-1] for i,j in h[:,:2]],dtype="i4")
    chosen=table[:,16]>=0
    take=table[:,5]>=0
    if (table.shape!=(n,22) or not np.array_equal(table[:,[1,6,2,3,5]],h[:,[2,4,5,6,7]])
        or chosen.sum()!=sum(s["selected"] for s in windows) or take.sum()!=sum(s["accepted"] for s in windows)
        or not np.array_equal(take,chosen&(table[:,18]==0)&(table[:,19]>0))
        or np.any(table[take,5]!=table[take,4]) or np.any(table[:,4]==table[:,2])):
        raise ValueError("incorrect program decision")
    used=table[chosen]
    where=np.arange(len(used))
    offset=8+4*used[:,16]
    if (np.any(used[where,offset]!=-1) or np.any(used[where,offset+1]<=0)
        or np.any(used[where,offset+2]!=used[:,7]) or np.any(used[where,offset+3]<=0)
        or np.any((used[:,20]<1)|(used[:,21]>3)|(used[:,20]>used[:,21]))
        or np.any((used[:,17]+used[:,18]>3)|(used[:,19]>used[:,17]))):
        raise ValueError("unsupported causal slice")
    f=root/"uses.npz"
    np.savez_compressed(f,h=h,g=g,x=x,y=y,xe=xe,ye=ye,table=table,score=values)
    return dict(file=sha(f),questions=n,accepted_by_first_use={
        str(k):int((take&(table[:,20]==k)).sum()) for k in (1,2,3)})
