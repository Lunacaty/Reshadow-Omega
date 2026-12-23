"""Distill only search actions that really changed a public legal choice.

The values used to choose a move are not WDL targets. Confidence is bounded,
roots with unavailable comparisons are discarded, and unsupported legal
moves keep exactly their previous probability mass.
"""
import numpy as np

def _softmax(x):
    a=np.exp(x-np.max(x));return a/a.sum()

def parse(logits,query,executed):
    z=np.asarray(logits,dtype=np.float64)
    if (z.ndim!=1 or not np.isfinite(z).all()or len(z)<2 or not 0<=executed<len(z)):
        raise ValueError("invalid recorded policy menu")
    if query is None:return None
    c=int(query["branch"]);opts=query["options"];worlds=query["worlds"]
    if (not 0<=c<len(opts)or len(worlds)!=2 or any(len(w)!=len(opts)for w in worlds)or
        int(z.argmax())!=opts[0]or max(opts)>=len(z)or min(opts)<0 or query["pick"]!=executed or
        opts[c]!=executed or query["practice"]):
        raise ValueError("bound live policy comparison no longer matches the executed menu")
    raw=opts[0]
    if c==0 or executed==raw:return None
    values=[[w[j]["value"]for j in (0,c)]for w in worlds]
    if any(q is None for a in values for q in a):return None
    v=np.asarray(values,dtype=np.float64)
    if not np.isfinite(v).all()or (v<0).any()or (v>1).any():raise ValueError("invalid public forecast")
    seen=np.asarray([[bool(w[j]["terminal"])for j in (0,c)]for w in worlds])
    if np.any(seen[:,1]&(v[:,1]==0)&~(seen[:,0]&(v[:,0]==0))):return None
    diff=v[:,1]-v[:,0]
    paired_terminal=float(seen.all(-1).mean())
    if diff.min()<-.02 or diff.mean()<.06 or paired_terminal==0 and diff.min()<.055:return None
    estimate=.22+.78*paired_terminal
    boost=np.clip(4.5*diff.mean()*estimate,0.,1.5)
    prior=_softmax(z);res=prior.copy()
    ids=[raw,executed]
    res[ids]=prior[ids].sum()*_softmax(z[ids]+np.asarray([0.,boost]))
    if not np.allclose(res.sum(),1.)or res[executed]<prior[executed]:
        raise ValueError("bad public-search update")
    return res.astype(np.float32),float(estimate*(.55+.45*(1.-np.ptp(diff))))

def proof(logits,raw,played):
    z=np.asarray(logits,dtype=np.float64)
    if not np.isfinite(z).all()or not 0<=min(raw,played)<=max(raw,played)<len(z) or int(z.argmax())!=raw:
        raise ValueError("invalid verified-move menu")
    if raw==played:return None
    p=_softmax(z);a=(p[raw]+p[played])*.68
    if a<=p[played]:return None
    p[raw]+=p[played]-a;p[played]=a
    return p.astype(np.float32),.85

if __name__=="__main__":
    v=lambda score,terminal=False:dict(value=score,terminal=terminal)
    z=np.array([.20,.15,-.25,.1])
    # Branch index 3 is the actual selected route. An alternate axis may
    # preserve the same first action as raw without becoming a same-action target.
    q=dict(branch=3,options=[0,3,0,1],pick=1,practice=False,
           worlds=[[v(.3),v(.32),v(.5),v(.6)],[v(.35),v(.3),v(.52),v(.57)]])
    x,w=parse(z,q,1);old=_softmax(z)
    assert x[1]>old[1]and np.allclose(x[2:],old[2:]) and 0<w<.25
    a=dict(q,branch=2,pick=0);assert parse(z,a,0)is None
    q['worlds'][0][3]=v(0,True);assert parse(z,q,1)is None
    print("executed policy-only soft target, same-first isolation, terminal-loss guard, untested mass retained")
