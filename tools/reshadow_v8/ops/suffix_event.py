"""R126: transfer whole observed turn-ending suffixes, not search scores.
Realized role and payoff enter supervision only. No deck, entity address,
target index, sampler, trial clock, solver output or hidden state as input.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from episode_memory import encode_state,encode_act
from wave import sha,save
REV="suffix-event-126"
def read(p):return json.loads(p.read_bytes())

class Route(nn.Module):
    def __init__(self,d=128):
        super().__init__()
        def enc(n):
            return nn.Sequential(nn.Dropout(.07),nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU())
        self.room=enc(150)
        self.move=enc(166)
        self.join=nn.Sequential(enc(6*d),nn.Linear(d,d),nn.SiLU(),nn.Linear(d,4))
    def forward(self,p):
        s=self.room(p[...,:150])
        a=self.move(p[...,150:316])
        b=self.move(p[...,316:])
        return self.join(torch.cat((s,a,b,a-b,s*(b-a),a*b),-1))

def compress(x):
    # Same representation as E410 (no extended rule tokens).
    s=x[:,18:222].reshape(-1,3,68)[:,:,:44].reshape(-1,132)
    return np.concatenate((x[:,:18],s,x[:,222:388],x[:,412:578]),1).astype("f")

def pairs(g,x,y,ep,b):
    s=encode_state(g[:,:15],x,ep)
    a=encode_act(y)
    u=torch.arange(len(g),device=g.device)
    return torch.cat((s[:,None].expand(-1,a.shape[1],-1),
            a[u,b,None].expand(-1,a.shape[1],-1),a),2)

def tags(path):
    p=read(path/"protocol.json");s=read(path/"summary.json")
    if p["split"]!="train" or s["unknown"] or p["assignment"]!=sha(path/"assignment.json"):
        raise ValueError("training envelopes only")
    return {k:p[k]for k in ("bank","actor","finish","seed","version")}|dict(receipt=sha(path/"summary.json")),s

@torch.no_grad()
def menu(path):
    meta,r=tags(path)
    if (meta["version"]!="paired-neural-transfer-75" or r["lesson"]["hash"]!=sha(path/"lesson.npz")
        or r["unchanged_mismatch"] or r["mulligan_difference"] or r["complete"]!=2176):
        raise ValueError("uncertified lesson")
    with np.load(path/"lesson.npz",allow_pickle=False)as z:
        h=z["h"].astype("i8");net=z["net"]
        g,x,y=[torch.as_tensor(z[k],device="cuda")for k in ("ctx","x","y")]
    role=h[:,7];uid=h[:,0]//2
    if (not np.array_equal(h[:,0],np.asarray(read(path/"assignment.json")["active"])[uid])
        or h[:,3].sum()!=len(x) or h[:,4].sum()!=len(y)):raise ValueError("wrong role")
    # E412 tuning and diagnosis folds never feed the gradient.
    fold=(np.random.default_rng(682590017).permutation(len(net))%8)[uid]
    N=h[:,3:5]
    start=N.cumsum(0)-N
    pools=[]
    for j in range(0,len(h),256):
        sl=slice(j,j+256);n=N[sl]
        def grant(src,c):
            off=np.arange(n[:,c].max())[None,:]
            pad=off>=n[:,c,None]
            ids=np.where(pad,0,start[sl,c,None]+off)
            return src[ids].float(),torch.as_tensor(pad,device="cuda")
        xx,ep=grant(x,0);yy,pad=grant(y,1)
        b=torch.as_tensor(h[sl,5],device="cuda")
        pool=pairs(g[sl],xx,yy,ep,b)
        pools.append(pool[~pad].half())
    X=torch.cat(pools)
    tick=np.repeat(np.arange(len(h)),N[:,1])
    k=np.arange(len(tick))-start[tick,1]
    mark=(k!=h[tick,5])&(role[tick]!=3)
    useful=(k==h[tick,6])&mark
    label=np.stack((useful,useful&(net[uid[tick]]>0),np.zeros(len(k)),np.zeros(len(k))),1)
    keep=np.flatnonzero(mark)
    return X[keep].float(),label[keep],fold[tick[keep]],tick[keep],h,net,meta

def gather(path):
    m,r=tags(path)
    if m['version']not in ('logged-support-107','uniform-support-109','proof-square-118','cohort-response-121','cohort-when-123','single-claim-125'):
        raise ValueError('unsupported training version')
    if r["misaligned"] or r["tape"]!=sha(path/"factorial.npz"):raise ValueError("unpaired")
    with np.load(path/"factorial.npz",allow_pickle=False) as z:
        h,x,v,ok=[z[k]for k in ("tail","observations","all_payoffs","eligible")]
    lane,t,ts,b,p=h.T
    if np.any((lane%4<2)|~ok[lane//4]|(b==p)) or len(x)!=r["future_edits"]:raise ValueError("not a realized step")
    delta=v[lane//4,lane%4]-v[lane//4,lane%4-2]
    ids=np.lexsort((ts,t,lane));s=lane[ids]
    prev=np.zeros(len(s),bool);after=prev.copy()
    prev[ids[1:]]=(s[1:]==s[:-1])&(t[ids[1:]]==t[ids[:-1]])
    after[ids[:-1]]=(s[1:]==s[:-1])&(t[ids[1:]]==t[ids[:-1]])
    label=np.stack((np.ones(len(s)),delta>0,prev,after),1).astype("f")
    return compress(x),label,m

def combine(models,x):
    r=torch.stack([n(x)for n in models])
    gain=r[...,0]+.30*r[...,1]
    q=gain.mean(0)-.5*gain.std(0,unbiased=False)
    z=r.mean(0)
    return q+.35*F.logsigmoid(-z[...,2]),q+.35*F.logsigmoid(z[...,2]),z[...,3]

def main(c):
    torch.set_num_threads(1);torch.manual_seed(90106109);c.out.mkdir()
    X,y,fold,tick,h,ret,base=menu(c.menu)
    blocks=[gather(p)for p in c.panels]
    meta=[base]+[b[2]for b in blocks]
    if (len(set(q["seed"]for q in meta))!=len(meta)or
        any(len(set(q[k]for q in meta))!=1 for k in ('actor','bank','finish'))):raise ValueError("foreign actor")
    train=np.flatnonzero(fold<6)
    Z=torch.as_tensor(np.concatenate([b[0]for b in blocks]),device="cuda")
    T=torch.as_tensor(np.concatenate([b[1]for b in blocks]),device="cuda")
    Y=torch.as_tensor(y.astype("f"),device="cuda")
    pool=torch.cat((X[train],Z))
    center=pool.mean(0);std=pool.std(0).clamp_min(.04)
    norm=lambda x:((x-center)/std).clamp(-6,6)
    x=norm(X);z=norm(Z)
    swap=norm(torch.cat((Z[:,:150],Z[:,316:],Z[:,150:316]),1))
    if not torch.isfinite(x).all() or not torch.isfinite(z).all():raise ValueError("not finite")
    print("COUNTS",len(train),len(Z),int(T[:,1].sum()),int(T[:,2].sum()),flush=True)
    bkg=torch.as_tensor(train,device="cuda");n0=bkg[Y[bkg,0]==0];n1=bkg[Y[bkg,0]==1]
    def draw(i,k):return i[torch.randint(len(i),(k,),device="cuda")]
    models=[];opts=[];steps=1000
    for i in range(3):
        n=Route().cuda()
        opt=torch.optim.AdamW(n.parameters(),lr=.0016,weight_decay=.01)
        for it in range(steps):
            k=torch.randint(len(z),(96,),device="cuda");bk=torch.cat((draw(n0,384),draw(n1,32)))
            out=n(torch.cat((z[k],swap[k],x[bk])))
            a,b,d=out.split([len(k),len(k),len(bk)])
            loss=(F.binary_cross_entropy_with_logits(d[:,:2],Y[bk,:2])
                 + .5*F.binary_cross_entropy_with_logits(a,T[k])
                 + .22*F.softplus(b[:,0]-a[:,0]+1).mean())
            opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(n.parameters(),2.);opt.step()
            if (it+1)%200==0:
                save(c.job/"public.json",dict(generation=68,phase="learn",roots=i*steps+it+1,requested=3*steps,workers=1))
        models.append(n.eval());opts.append(opt.state_dict())
    @torch.no_grad()
    def score(t):
        return torch.cat([combine(models,p)[0] for p in t.split(1024)]).cpu().numpy()
    ids=np.flatnonzero(fold>=6)
    v=score(x[ids])
    def audit(f,cut):
        k=ids[fold[ids]==f];s=v[fold[ids]==f]
        ix=np.lexsort((-s,tick[k],h[tick[k],2],h[tick[k],0]))
        ix=ix[s[ix]>=cut]
        first=ix[np.unique(h[tick[k[ix]],0],return_index=True)[1]]
        j=k[first];correct=y[j,0]>0
        return dict(proposed=len(j),agree=int(correct.sum()),
            agree_in_gain=int((correct&(ret[h[tick[j],0]//2]>0)).sum()))
    cuts=np.unique(np.percentile(v[fold[ids]==6],np.linspace(98,99.997,120)))
    choice=[(audit(6,b),float(b))for b in cuts]
    tuned,cut=max(choice,key=lambda q:3*q[0]['agree']-q[0]['proposed']+q[0]['agree_in_gain'])
    inside=audit(7,cut)
    pack=dict(version=REV,driver=sha(__file__),data=meta,center=center.cpu(),std=std.cpu(),
              weights=[n.state_dict()for n in models],cut=cut)
    torch.save(pack,c.out/"policy.pt")
    torch.save(dict(**pack,optimizer=opts,steps=steps,rng=torch.cuda.get_rng_state()),c.out/"restart.pt")
    save(c.out/"summary.json",dict(version=REV,trial=tuned["agree_in_gain"]>0,sha=sha(c.out/"policy.pt"),
        restart=sha(c.out/"restart.pt"),data=meta,steps=steps*len(models),tuned=tuned,diagnostic=inside,cut=cut,
        terminals=len(Z),gains=int(T[:,1].sum()),later=int(T[:,2].sum()),menus=len(h),fit=len(train)))
    print("SUFFIX",cut,tuned,inside,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","menu"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--panels",nargs="+",required=True,type=Path)
    main(p.parse_args())
