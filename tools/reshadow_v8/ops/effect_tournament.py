"""R86. Value the *difference* between playable futures, not the identity of
the original policy or a teacher's selected label. A complete paired menu
of m alternatives contains m*(m-1)/2 relationships per world but is still
one root of evidence. Learn all relationships; weight the whole root once.
The anonymous R85 transition net is frozen and never sees a menu outcome.
"""
import argparse,copy,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from public_dynamics import Consequences,REV as CODEC,encode_state,encode_act,block,save,read,sha

VERSION="action-future-tournament-86"
# Same assignment as the original E407 comparisons, NOT a new independent test.
PARTITION=682133187
def source(p,version,rnd):
    d=read(p/"protocol.json");s=read(p/"summary.json")
    if (d["version"]!=version or d["split"]!="train" or s["complete"]!=d["count"]
        or s["unknown"] or s["unchanged_mismatch"] or s["mulligan_difference"]
        or s["receipt"]!=sha(p/"arena/games.jsonl") or d["assignment"]!=sha(p/"assignment.json")
        or s["tape"]["sha"]!=sha(p/"opportunities.npz")):raise ValueError("unsealed sibling")
    with np.load(p/"opportunities.npz",allow_pickle=False) as z:
        h,g,x,y,xe,ye,m,L,key=[z[k] for k in ("h","g","x","y","xe","ye","menu","size","labels")]
    n=len(h);b=L.cumsum()-L;worst=int(L.max())
    if (np.any(L<2) or worst>7 or np.any(key[:,10]>=L) or len(m)!=L.sum() or
        np.any(m[b,0]!=h[:,5]) or np.any(m[b,1]!=0) or np.any(m[b+key[:,10],:2]!=key[:,3:5]) or
        not np.all(np.isin(m[:,1],[0,1,2])) or not np.all(np.isin(m[:,2:],[-1,0,1,2]))):
        raise ValueError("menu correspondence")
    row=np.repeat(np.arange(n),L)
    ix=np.arange(len(m))-b[row];which=m[:,0]
    if np.any((which<0)|(which>=h[row,4])):raise ValueError("illegal position")
    # No per-example actions/outcomes are fed into the forecast, only a
    # public menu and the operation under consideration. Memory stays external.
    ne,na=h[:,3:5].T;xe0=ne.cumsum()-ne
    scene=[]
    for j in range(0,n,768):
        r=np.arange(j,min(j+768,n));col=np.arange(ne[r].max())[None,:]
        valid=col<ne[r,None];at=(xe0[r,None]+col)*valid
        scene.append(encode_state(torch.from_numpy(g[r]).float(),
            torch.from_numpy(np.concatenate((x[at],xe[at]),-1)).float(),torch.from_numpy(~valid)))
    scene=torch.cat(scene).numpy()
    act=na.cumsum()[row]-na[row]+which
    op=encode_act(torch.from_numpy(np.concatenate((y[act],ye[act]),1))).float().numpy()
    valid=np.zeros((n,7),bool);valid[row,ix]=(m[:,2:]>=0).all(1)
    duration=np.zeros((n,7),np.int64);duration[row,ix]=m[:,1]
    result=np.full((n,7,2),-1,np.int32);result[row,ix]=m[:,2:]
    action=np.full((n,7),-1,np.int32);action[row,ix]=which
    features=np.zeros((n,7,op.shape[1]),np.float32);features[row,ix]=op
    split=(rnd.permutation(d["count"])%8)[h[:,0]//2]
    if version=="public-opportunity-81":split[:]=8
    info=dict(protocol=version,seed=d["seed"],bank=d["bank"],actor=d["actor"],finish=d["finish"],
        receipt=sha(p/"summary.json"),roots=n,alternatives=len(m),relations=int((L*(L-1)//2).sum()))
    return info,dict(s=scene,a=features,turn=h[:,2],timestamp=h[:,1],game=h[:,0]//2+100000*({"paired-menu-64":0,"paired-revision-65":1,"public-opportunity-81":2}[version]),
        split=split,delay=duration,answer=result,mask=valid,act=action,check=key)

def codec(p):
    q=read(p.parent/"summary.json")
    if not q["representation"] or q["sha"]!=sha(p) or q["driver"]!=sha(Path(__file__).with_name("public_dynamics.py")):
        raise ValueError("unsupported physical encoder")
    ck=torch.load(p,weights_only=True,map_location="cpu")
    if ck["version"]!=CODEC:raise ValueError("unknown physical encoder")
    net=Consequences(ck["width"]);net.load_state_dict(ck["state"])
    return net.eval().cuda().requires_grad_(False),q["bank"]

@torch.no_grad()
def bridge(encoder,scene,op):
    n,k,d=op.shape
    s=scene[:,None,:].expand(-1,k,-1).reshape(n*k,-1)
    a=op.reshape(n*k,d)
    no,prior,full,stage,_,u,h=encoder(s,a)
    # No terminal-ranking head from R85. Only the current action's
    # predicted effect on physical availability and when the next move is.
    signatures=torch.cat((a,h,(full-no).clamp(-4,4),stage.softmax(1)),1).reshape(n,k,959)
    return torch.cat((scene,u.reshape(n,k,-1)[:,0]),1),signatures

class Branch(nn.Module):
    """One score per candidate and a shared estimate of pair sensitivity.

    The score is not conditioned on the other proposals. A newly exposed
    alternative cannot alter the relative rank of two existing programs.
    """
    def __init__(self,width=96,forecast=True):
        super().__init__();self.width=width;self.forecast=forecast
        self.scene=block(382 if forecast else 222,144,width,.06)
        self.act=block(959 if forecast else 190,160,width,.08)
        self.horizon=nn.Embedding(3,width)
        self.program=block(6*width,144,64,.06)
        self.score=nn.Linear(64,1)
        self.sensitivity=block(128,72,1,.06)
        self.value=nn.Linear(64,3)
    def forward(self,ctx,f,delay):
        z=self.scene(ctx if self.forecast else ctx[:,:222])[:,None,:]
        a=self.act(f if self.forecast else f[...,:190])
        center=a[:,:1]
        b=a-center
        h=self.program(torch.cat((z.expand_as(a),a,center.expand_as(a),b,b*z,
                                  self.horizon(delay)+self.horizon(delay)*center),2))
        return self.score(h).squeeze(-1),h
    def compare(self,x,y,h,k):
        equal=self.sensitivity(torch.cat((h+k,(h-k).abs()),-1)).squeeze(-1)
        return torch.stack((x-y,equal,y-x),-1)

def fitloss(net,x,a,delay,v,keep):
    score,h=net(x,a,delay)
    p,q=torch.triu_indices(7,7,1,device=score.device)
    mask=keep[:,p]&keep[:,q]
    z=net.compare(score[:,p],score[:,q],h[:,p],h[:,q])
    delta=(v[:,q]-v[:,p])*.5
    label=torch.stack(((-delta).relu(),1-delta.abs(),delta.relu()),-1).mean(2)
    risk=-(label*z.log_softmax(-1)).sum(-1)
    # In addition to the reference pairs, train the comparisons between
    # siblings. Every decision roots one unit of risk, not every sibling.
    paired=((risk*mask).sum(1)/mask.sum(1).clamp_min(1)).mean()
    value=F.one_hot(v.clamp_min(0),3).float().mean(2)
    single=-(value*net.value(h).log_softmax(-1)).sum(-1)
    factual=((single*keep).sum(1)/keep.sum(1).clamp_min(1)).mean()
    return paired+.28*factual

def bids(net,x,a,d):
    score,h=net(x,a,d);p=net.compare(score[:,:1],score,h[:,:1].expand_as(h),h).softmax(-1)
    return p[...,2]-p[...,0]

def panel(z,ids,price,cut=None,carry=False):
    ks=z["check"][ids];act=z["act"][ids];v=z["answer"][ids];timing=z["delay"][ids]
    valid=z["mask"][ids].copy()
    valid&=valid[:,:1].copy()
    valid&=(act!=act[:,:1])
    if not carry:valid&=timing==0
    valid[:,0]=False
    raw=np.where(valid,price,-np.inf)
    top=raw.argmax(1);rows=np.arange(len(ids));rate=raw[rows,top]
    support=np.isfinite(rate)
    if not support.any():raise ValueError("empty paired menu")
    if cut is None:cuts=[max(0.,float(np.quantile(rate[support],r))) for r in (.7,.85,.92,.96,.98)]
    else:cuts=[cut]
    scores=[]
    for u in cuts:
        # Select at most one choice per real game, earliest threshold
        # crossing, not whichever trial eventually won that game.
        chosen=np.flatnonzero((rate>=u)&(rate>0))
        t=np.lexsort((z["timestamp"][ids[chosen]],z["game"][ids[chosen]]))
        game=z["game"][ids[chosen[t]]]
        first=chosen[t][np.flatnonzero(np.r_[True,game[1:]!=game[:-1]])] if len(t) else chosen
        k=top[first];y=(v[first,k]-v[first,0]).sum(1)*.25
        confirm=(ks[first,10]==k)&(ks[first,9]==0)
        further=(ks[first,5]-ks[first,6])[confirm]*.125
        stat=dict(cut=u,roots=len(ids),tested=int(support.sum()),n=len(first),net=float(y.sum()),
                  mass=float(np.linalg.norm(y)),better=int((y>0).sum()),worse=int((y<0).sum()),
                  early=int((z["turn"][ids[first]]<=4).sum()),delayed=int((timing[first,k]>0).sum()),
                  veto_tests=len(further),veto_net=float(further.sum()),
                  veto_better=int((further>0).sum()),veto_worse=int((further<0).sum()))
        scores.append(stat)
    return scores

def run(c):
    torch.set_num_threads(1);c.out.mkdir()
    def beat(step,phase="train"):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=step,steps=step,
                                      workers=1,requested=3*c.steps))
    beat(0);rnd=np.random.default_rng(PARTITION)
    parent,bank=codec(c.encoder)
    meta=[];batches=[]
    versions=("paired-menu-64","paired-revision-65","public-opportunity-81")
    if len(c.source)!=len(versions) or c.steps%100:raise ValueError("protocol")
    for p,kind in zip(c.source,versions):
        info,b=source(p,kind,rnd);print("SOURCE",info,flush=True)
        if info["bank"]!=bank:raise ValueError("cross-rules")
        meta.append(info);batches.append(b)
    for k in ("actor","finish"):
        if len(set(m[k] for m in meta))!=1:raise ValueError("mixed pilot")
    if len(set(m["seed"] for m in meta))!=len(meta):raise ValueError("overlapping roots")
    z={k:np.concatenate([b[k] for b in batches]) for k in batches[0]};del batches
    s=torch.from_numpy(z["s"]).cuda();a=torch.from_numpy(z["a"]).cuda()
    parts=[bridge(parent,s[i:i+256],a[i:i+256]) for i in range(0,len(s),256)]
    ctx=torch.cat([p[0] for p in parts]);ops=torch.cat([p[1] for p in parts]);del parts,s,a,parent
    if not torch.isfinite(ctx).all() or not torch.isfinite(ops).all():raise ValueError("nonfinite signature")
    fields=[ctx,ops,torch.from_numpy(z["delay"]).long().cuda(),
            torch.from_numpy(z["answer"]).long().cuda(),torch.from_numpy(z["mask"]).cuda()]
    train=np.flatnonzero(z["split"]<6)
    dev,test,new=[np.flatnonzero(z["split"]==u) for u in (6,7,8)]
    if min(len(dev),len(new),len(test))<300:raise ValueError("insufficient menus")
    predictions=[];states=[]
    for j in range(3):
        seed=c.seed+j*73;torch.manual_seed(seed)
        net=Branch(forecast=j!=0).cuda();rng=np.random.default_rng(seed)
        opt=torch.optim.AdamW(net.parameters(),lr=.0011,weight_decay=.04)
        sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=c.steps,eta_min=.00013)
        best=float("inf");snap=None
        for step in range(1,c.steps+1):
            net.train();ids=rng.choice(train,192)
            loss=fitloss(net,*[f[ids] for f in fields])
            opt.zero_grad(set_to_none=True);loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.5,error_if_nonfinite=True)
            opt.step();sched.step()
            if step%100==0:
                net.eval()
                with torch.no_grad():
                    value=sum(float(fitloss(net,*[f[h] for f in fields]))*len(h) for h in np.array_split(dev,9))/len(dev)
                if value<best:
                    best=value
                    snap=copy.deepcopy(dict(state=net.state_dict(),forecast=j!=0,step=step,
                         optimizer=opt.state_dict(),scheduler=sched.state_dict(),risk=best,seed=seed,
                         cpu=torch.get_rng_state(),cuda=torch.cuda.get_rng_state(),rng=rng.bit_generator.state))
                beat(c.steps*j+step)
        net.load_state_dict(snap["state"]);net.eval();states.append(snap)
        print("SELECT",j,snap["step"],snap["risk"],flush=True)
        with torch.no_grad():
            predictions.append({u:np.concatenate([bids(net,*[f[i] for f in fields[:3]]).cpu().numpy()
                    for i in np.array_split(idx,9)]) for u,idx in enumerate((dev,test,new))})
    def profile(indices,carry):
        def viewed(i):
            votes=np.stack([predictions[m][i] for m in indices])
            return votes.mean(0)-.5*votes.std(0)
        grid=panel(z,dev,viewed(0),carry=carry)
        best=max(grid,key=lambda v:v["net"]-1.4*v["mass"] if v["n"]>=30 else -1000)
        fixed=lambda p,i:panel(z,p,viewed(i),cut=best["cut"],carry=carry)[0]
        return dict(grid=grid,selected=best,held=fixed(test,1),transfer=fixed(new,2))
    base=profile([0],False);fair=profile([1],False);direct=profile([1,2],False);option=profile([1,2],True)
    def promote(z):
        dev=z["selected"];p=z["held"];r=z["transfer"]
        return bool(dev["n"]>=30 and dev["net"]>dev["mass"] and p["n"]>=20 and r["n"]>=16
            and p["net"]>p["mass"] and r["net"]>0 and p["veto_net"]+r["veto_net"]>=0)
    info=dict(version=VERSION,encoder=sha(c.encoder),driver=sha(__file__),bank=bank,meta=meta,
        direct=promote(direct),option=promote(option),width=96,cut=direct["selected"]["cut"],
        extended=option["selected"]["cut"],seed=c.seed)
    torch.save(dict(**info,states=[x["state"] for x in states[1:]]),c.out/"tournament.pt")
    torch.save(dict(**info,restart=states),c.out/"restart.pt")
    save(c.out/"summary.json",dict(**info,train=len(train),trial=info["direct"],sha=sha(c.out/"tournament.pt"),
       restart=sha(c.out/"restart.pt"),updates=c.steps*3,chosen=[[x["step"],x["risk"]] for x in states],
       raw=base,single=fair,neural=direct,program=option,
       scope="one paired virtual offer per game; held and temporal transfer internal only, not a real-game judgment"))
    print("TRIAL",info["direct"],info["option"],direct["held"],direct["transfer"],flush=True)
    beat(3*c.steps,"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","encoder"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--source",nargs=3,type=Path,required=True)
    for k in ("seed","steps","generation"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
