"""Convert a PUBLIC, training-domain search receipt into a soft policy target.

This intentionally has no dependency on held evaluations or gameplay actions.
Seat-observed subsequent wins train WDL separately from search estimates.
An action that was not evaluated does not become a negative example.
"""
import numpy as np

def _softmax(x):
    x=x-np.max(x)
    v=np.exp(x)
    return v/v.sum()

def target(logits,menu,worlds,*,split,seed_domain,score,temperature=.20):
    if split!="train"or seed_domain!=0:raise ValueError("every evaluation is quarantined")
    z=np.asarray(logits,dtype=np.float64)
    if (z.ndim!=1 or len(z)<len(menu) or not np.isfinite(z).all()or
       score not in (0.,.5,1.,None)or not .02<=temperature<=1.):
        raise ValueError("invalid legal menu or outcome")
    m=np.asarray(menu,dtype=np.int64)
    if not 2<=len(m)<=8 or len(np.unique(m))!=len(m)or np.min(m)<0 or np.max(m)>=len(z)or m[0]!=z.argmax():
        raise ValueError("unbound raw action")
    if len(worlds)<2 or any(len(row)!=len(m)for row in worlds):
        raise ValueError("lost common-world comparison")
    p=_softmax(z)
    out=p.copy();gain=np.zeros(len(m));confidence=np.zeros(len(m));support=np.zeros(len(m),dtype=bool)
    results=np.asarray([[np.nan if e["value"]is None else e["value"]for e in w]for w in worlds],dtype=float)
    settled=np.asarray([[e["terminal"]for e in w]for w in worlds],dtype=bool)
    finite=np.isfinite(results);valid=finite.all(0)
    if np.any((results[finite]<0)|(results[finite]>1)) or np.any(settled&~finite):
        raise ValueError("not an owner-visible outcome value")
    for j in range(1,len(m)):
        if not (valid[0]and valid[j]):continue
        paired=results[:,j]-results[:,0]
        avg=paired.mean();spread=paired.max()-paired.min()
        same=np.all(paired>=-.035)or np.all(paired<=.035)
        has_loss=np.any(settled[:,j]&(results[:,j]==0)&~(settled[:,0]&(results[:,0]==0)))
        if abs(avg)<.035 or not same:continue
        if avg>0 and has_loss:continue
        # Distillation preserves controls with unresolved worlds and downweights
        # uncertain leaf guesses even if both branches happen to like them.
        confidence[j]=(.35+.65*np.mean(settled[:,j]&settled[:,0]))*max(0.,1.-spread)
        gain[j]=avg*confidence[j]
        support[j]=True
    support[0]=True
    valid_ids=m[support]
    out[valid_ids]=p[valid_ids].sum()*_softmax(z[valid_ids]+np.clip(gain[support]/temperature,-2.,2.))
    if not np.allclose(out.sum(),1.)or np.any(~np.isfinite(out))or np.any(out<0):
        raise ValueError("invalid searched policy")
    wdl=-1 if score is None else int(round(float(score)*2))
    return dict(policy=out.astype(np.float32),wdl=wdl,weight=float(np.max(confidence)),
                compared=len(valid_ids),supported=valid_ids.tolist())

def selftest():
    v=lambda x,t=False:dict(value=x,terminal=t)
    z=[.8,-.1,.2,-.3]; m=[0,1,3]
    a=target(z,m,[[v(0,True),v(1,True),v(None)],[v(.25),v(.64),v(.8)]],
             split="train",seed_domain=0,score=1)
    base=_softmax(np.array(z))
    assert a["policy"][1]>base[1]and np.isclose(a["policy"][2],base[2])and np.isclose(a["policy"][3],base[3])
    b=target(z,m,[[v(.5),v(.7),v(.9)],[v(.5),v(.2),v(.1)]],
             split="train",seed_domain=0,score=None)
    assert b["wdl"]==-1 and np.allclose(b["policy"],base)
    try:
        target(z,m,[[v(.5),v(.7),v(.9)]]*2,split="val",seed_domain=2,score=1)
    except ValueError:pass
    else:raise AssertionError("evaluation fed a learner")
    print("soft search target preserves untested moves and quarantines held games",flush=True)
if __name__=="__main__":selftest()
