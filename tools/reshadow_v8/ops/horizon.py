"""Learn the opportunity cost of a move, not a fixed timetable.
Each public decision receives three *observed* training targets: terminal
score, remaining number of own active turns, and the player's next-turn
position (censored unless reached). Siblings are linked only on identical
public action prefixes before either alternative is chosen. No named route.
"""
from pathlib import Path
import argparse,json,gzip
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha


def cohort(path,rng):
    s=json.loads((path/"summary.json").read_text())
    c=json.loads((path/"protocol.json").read_text())
    d=json.loads((path/"arena/design.json").read_text())
    if c["split"]!="train" or d["mode"]!="frontier" or d.get("revisit") or not c.get("extended"):
        raise ValueError("natural train only")
    if sha(path/"actions.npy.gz")!=s["archive"] or sha(path/"returns.npz")!=s["returns"]:
        raise ValueError("broken trajectory")
    with np.load(path/"returns.npz",allow_pickle=False) as z:
        valid=z["valid"]&z["retain"];score=z["score"]
    n,b=valid.shape
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x,y,xe,ye=[np.load(f,allow_pickle=False) for _ in range(6)]
    order=h[:,0].argsort(kind="stable")
    cut=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    off=h[:,2:4].cumsum(0)-h[:,2:4]
    xrow=off[:,1]+h[:,5]
    v=np.zeros((len(h),440),dtype="f2");v[:,:16]=g
    v[:,244:416]=y[xrow];v[:,416:]=ye[xrow]
    for i in range(0,len(h),8192):
        take=np.arange(i,min(i+8192,len(h)))
        idx=np.arange(h[take,2].max())[None];vis=idx<h[take,2,None]
        r=(off[take,0,None]+idx)*vis
        obs=x[r,:3];own=obs[:,:,0]>0
        for l,fg in enumerate((own&(obs[:,:,1]>0),own&(obs[:,:,2]>0),~own&(obs[:,:,2]>0))):
            u,j=np.where(vis&fg);pos=r[u,j]
            item=np.concatenate((x[pos],xe[pos]),1)
            pool=np.zeros((len(take),76),"f")
            np.add.at(pool,u,item.astype("f"))
            v[take,16+76*l:92+76*l]=pool
    del x,y,xe,ye
    hold=rng.permutation(n)%11==0
    previous=np.full(len(h),-1,dtype="i");ends=np.zeros(n*b,dtype="i")
    np.maximum.at(ends,h[:,0],h[:,4])
    twins=[]
    for i in range(n):
        tree={}
        for branch in np.flatnonzero(valid[i]):
            gid=i*b+branch
            idx=order[cut[gid]:cut[gid+1]]
            if not len(idx):continue
            turn=h[idx,4]
            q=np.searchsorted(turn,turn+1)
            has=(q<len(turn))
            previous[idx[has]]=idx[q[has]]
            node=tree
            for k in idx:
                action=int(h[k,5])
                for a,(old,_) in node.items():
                    if (action!=a and h[old,1]==h[k,1] and h[old,3]==h[k,3] and
                        np.array_equal(v[old,:244],v[k,:244])):
                        twins.append((old,k))
                if action not in node:node[action]=(k,{})
                node=node[action][1]
    gid=h[:,0];seg=gid//b
    label=np.stack((score.flat[gid],np.minimum(3,ends[gid]-h[:,4]),previous,
               hold[seg].astype("i"),valid.flat[gid].astype("i")),1).astype("i")
    pairs=np.asarray(twins,dtype="i").reshape(-1,2)
    meta=dict(name=path.name,actor=c["actor"],bank=c["bank"],seed=c["seed"],
              archive=s["archive"],returns=s["returns"],pairs=len(pairs),rows=int(label[:,4].sum()))
    print("HORIZON",path.name,len(h),len(pairs),flush=True)
    return v,label,pairs,meta


class Horizon(nn.Module):
    def __init__(self,d):
        super().__init__()
        def fc(n):return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.area=fc(76);self.verb=fc(196)
        self.situation=fc(16+3*d)
        self.baseline=nn.Sequential(nn.SiLU(),nn.Linear(d,8))
        self.contact=fc(3*d)
        self.transition=nn.Sequential(nn.SiLU(),nn.Linear(d,244))
        self.delta=nn.Sequential(nn.SiLU(),nn.Dropout(.08),nn.Linear(d,8))
    def forward(self,state,act):
        areas=self.area(state[:,16:].reshape(-1,3,76))
        context=self.situation(torch.cat((areas.flatten(1),state[:,:16]),1))
        action=self.verb(act)
        base=self.baseline(context)
        if act.ndim==3:
            context=context[:,None].expand_as(action);base=base[:,None]
        joint=self.contact(torch.cat((context,action,context*action),-1))
        return base+self.delta(joint),base,self.transition(joint)


def expectation(logit):
    return logit.softmax(-1)[...,4:].sum(-1)


def train(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed);sets=[];v=[];tags=[];pairs=[];offset=0
    for j,src in enumerate(c.sources):
        x,y,p,meta=cohort(src,rng)
        y[y[:,2]>=0,2]+=offset
        pairs.append(p+offset);offset+=len(x)
        v.append(x);tags.append(y);sets.append(meta)
        save(c.job/"public.json",dict(phase="collect",generation=81,roots=j+1,requested=len(c.sources),steps=offset))
    if len({m["actor"] for m in sets})!=1 or len({m["bank"] for m in sets})!=1:
        raise ValueError("different policy origins")
    def gpu(a):return torch.as_tensor(np.concatenate(a),device="cuda")
    x=gpu(v);y=gpu(tags).long();p=gpu(pairs).long();del v,tags,pairs
    fit=torch.where((y[:,4]>0)&(y[:,3]==0))[0]
    dev=torch.where((y[:,4]>0)&(y[:,3]==1))[0]
    train=p[y[p[:,0],3]==0];hold=p[y[p[:,0],3]==1]
    net=Horizon(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.0016,weight_decay=.012)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00010)
    def pick(z,n):return z[torch.randint(len(z),(n,),device="cuda")]
    for step in range(c.steps):
        h=pick(train,c.batch//2)
        a,b=h.unbind(1);n=len(a)
        idx=torch.cat((a,b,pick(fit,c.batch)))
        f=x[idx].float();r=y[idx]
        dist,prior,next_=net(f[:,:244],f[:,244:])
        now=expectation(dist)
        target=(r[:,0]+1)*.5
        ll=-(dist.log_softmax(1)+.45*prior.log_softmax(1))
        row=torch.arange(len(idx),device="cuda")
        # Time does not alter utility; it is an auxiliary prediction.
        loss=(ll[row,r[:,1]]*(1-target)+ll[row,r[:,1]+4]*target).mean()
        gap=now[:n]-now[n:n*2]
        paired=(gap-(target[:n]-target[n:n*2])).square().mean()
        next_state=x[r[:,2].clamp_min(0),:244].float()
        proj=F.smooth_l1_loss(next_,next_state,reduction="none").mean(1)
        objective=loss+3*paired+.65*(proj*(r[:,2]>=0)).mean()
        opt.zero_grad(set_to_none=True);objective.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True);opt.step();sched.step()
        if (step+1)%250==0:
            print("MODEL",step+1,float(objective.detach()),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=81,roots=step+1,requested=c.steps,steps=step+1))
    net.eval()
    with torch.no_grad():
        def predict(z):
            r=[]
            for ids in z.split(2048):
                v=x[ids].float();r.append(expectation(net(v[:,:244],v[:,244:])[0]))
            return torch.cat(r)
        a,b=hold.unbind(1);eq=y[a,0]==y[b,0]
        margin=predict(a)-predict(b)
        mark=margin*(y[a,0]-y[b,0])>0
        err=(predict(dev)-(y[dev,0]+1)*.5).square().mean()
        record=dict(rows=len(fit),validation=len(dev),fitted_pairs=len(train),validation_pairs=len(hold),
                    changed=int((~eq).sum()),correct=int(mark.sum()),brier=float(err))
    config=dict(method="future-turn-hazard-v1",width=c.width,origins=sets,reference=sets[0]["actor"],
                bank=sets[0]["bank"],seed=c.seed,steps=c.steps,receipt=record,script=sha(__file__))
    torch.save(dict(config,state=net.state_dict(),optimizer=opt.state_dict(),schedule=sched.state_dict()),
               c.out/"horizon.pt")
    save(c.out/"manifest.json",dict(config,digest=sha(c.out/"horizon.pt")))
    print("SEALED",record,sha(c.out/"horizon.pt"),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=c.steps,requested=c.steps,steps=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--width",type=int,default=144)
    p.add_argument("--steps",type=int,default=4400);p.add_argument("--batch",type=int,default=512)
    train(p.parse_args())
