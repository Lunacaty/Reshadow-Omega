"""Binary scoring bridge for isolated, public-world live lookahead.
Speculative rows are separate from natural terminal games and all learning.
"""
import numpy as np
import torch

class LiveScorer:
    def __init__(self,compare=False,full=False):
        self.compare=compare
        self.last_arm=23 if full else 21
        self.virtual=self.leaves=self.requests=self.focus_requests=0
    def start(self,meta,history):
        self.meta=meta
        self.probe=meta[:,3]>=16
        self.leaf=self.probe&(meta[:,14]==6)
        p=self.probe
        if (np.any((meta[:,0]<0)!=p)or np.any(meta[p,3]>self.last_arm) or
           np.any(meta[p,15]!=0)or np.any(meta[p,1]!=0)or np.any(meta[p,9]!=0)or
           self.compare and np.any(meta[p,12]<0)or np.any(~np.isin(meta[p,14],[5,6]))):
            raise ValueError("nonpublic virtual role")
        if np.any(~np.isin(meta[~p,3],[5,7]if self.compare else [5,6,7])):
            raise ValueError("unannounced live look arm")
        self.virtual+=int(p.sum());self.leaves+=int(self.leaf.sum())
        self.values=np.full(len(meta),np.nan,dtype="<f4")
        for lid in meta[p,0]:history.drop(int(lid))
        return np.flatnonzero(~p)
    def collect(self,ids,outputs):
        q=self.leaf[ids]
        if not q.any():return
        v=outputs.get("search_wdl",outputs["wdl"]).float()
        if v.shape!=(len(ids),3):raise ValueError("expected win/draw/loss")
        p=torch.softmax(v,-1).detach().cpu().numpy()
        m=self.meta[ids]
        # A leaf may be reached on the rival's active turn at the ply cap.
        # Its network output is from THAT seat; flip before combining worlds.
        w=np.where(m[:,4]==m[:,13],p[:,2],p[:,0])+.5*p[:,1]
        self.values[ids[q]]=w[q]
    def nominate(self,logits,legal,picks):
        z=self.meta;out=np.full((len(z),2),-1,dtype="<i4")
        for i in np.flatnonzero(np.isin(z[:,11],(-12,-13))):
            if self.probe[i] or z[i,3] not in ((5,7)if self.compare else (7,))or z[i,4]!=z[i,13]or z[i,9]:
                raise ValueError("unauthorized planning request")
            n=int(z[i,8]);q=logits[i,:n]
            a=int(picks[i]);others=[int(j)for j in np.argsort(-q,kind="stable")if j!=a]
            if not others or a!=int(q.argmax()) or not np.isfinite(q).all():
                raise ValueError("invalid public policy ranking")
            out[i,0]=others[0]
            if len(others)>1:
                kind=legal[i,:n,:9].argmax(-1)
                different=[k for k in others[1:]if kind[k]!=kind[a]and kind[k]!=kind[others[0]]]
                # Prefer a different action category to avoid filling the
                # short budget with equivalent subsets, but retain pi's best.
                out[i,1]=different[0]if different else others[1]
            if z[i,11]==-12:self.requests+=1
            else:self.focus_requests+=1
        self.out=out
    def submit(self,pipe):
        vals=self.values[self.leaf]
        if not np.isfinite(vals).all():raise ValueError("unscored live leaf")
        pipe.write(self.out.tobytes());pipe.write(vals.tobytes())
    def finish(self,cost):
        if (self.virtual!=cost["live_forecasts"]or self.leaves!=cost["live_leaves"]or
           self.requests!=sum(r["calls"]for r in cost["runtime_search"])):
            raise ValueError("broken live scoring ledger")
        cost.update(runtime_requests=self.requests,runtime_virtual=self.virtual,runtime_leaves=self.leaves,
                    runtime_focus_requests=self.focus_requests)

def selftest():
    from types import SimpleNamespace
    m=np.zeros((3,16),dtype=np.int32)
    m[:,0]=[3,-5,-7];m[:,3]=[7,16,17];m[:,14]=[0,6,6]
    m[:,8]=[4,2,2];m[0,11]=-12;m[2,4]=1
    l=LiveScorer();assert l.start(m,SimpleNamespace(drop=lambda i:None)).tolist()==[0]
    l.collect(np.array([1,2]),dict(wdl=torch.tensor([[1.,0.,3.],[1.,0.,3.]])))
    assert np.isclose(l.values[1]+l.values[2],1.)
    q=np.array([[.9,.4,.1,.2]]*3)
    fe=np.zeros((3,4,36));fe[:,0,1]=1;fe[:,1,1]=1;fe[:,2,7]=1;fe[:,3,1]=1
    l.nominate(q,fe,[0,0,0]);assert l.out[0].tolist()==[1,2]
    print("live neural shortlist, actor flip and virtual isolation OK",flush=True)
if __name__=="__main__":selftest()
