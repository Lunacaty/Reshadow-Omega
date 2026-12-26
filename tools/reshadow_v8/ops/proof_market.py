"""R115: forecast, for every legal deviation, what was achievable under
the other side's reply. Paired public-world discovery and untouched
confirmation are separate labels, not future inputs. Evaluate only through
an actual policy in fresh full games, never with teacher-adjusted scores.
"""
from pathlib import Path
import argparse
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from branch_exchange import embed
from deliberation_clock import Clock,Menus,unpack,read,CommonWorld
from wave import save,sha

REV="pair-proof-115"
def context(clock,market):
    p=torch.load(clock,map_location="cpu",weights_only=True)
    q=torch.load(market,map_location="cpu",weights_only=True)
    if (p["driver"]!=sha(Path(__file__).with_name("deliberation_clock.py"))or
        q["driver"]!=sha(Path(__file__).with_name("common_outcomes.py"))):
        raise ValueError("unknown input encoder")
    w=CommonWorld(q["width"],q["modes"]);w.load_state_dict(q["state"])
    k=Clock(p["width"]);k.load_state_dict(p["net"])
    return w.cuda().eval(),k.cuda().eval()

class Proof(nn.Module):
    def __init__(self,n,d):
        super().__init__()
        self.net=nn.Sequential(nn.Dropout(.10),nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),
                             nn.Dropout(.12),nn.Linear(d,d),nn.SiLU(),nn.Linear(d,8))
    def forward(self,x):return self.net(x)

def score(pred):
    # Timing has independent targets but no preference for early victories.
    y=pred[...,0]-pred[...,1]+.4*pred[...,5]-.15*pred[...,6]
    return y.mean(0)-.7*y.std(0,unbiased=False)

def labels(fd):
    _,info,selected=unpack(fd)
    with np.load(fd/"evidence.npz",allow_pickle=False)as d:
        m=d["notes"].astype("i8");p=d["panel"].astype("i8")
    cnt=m[:,6];origin=cnt.cumsum()-cnt
    result=[]
    for t,j in enumerate(selected):
        n=cnt[j];a=p[origin[j]:origin[j]+n];base=a[0,2:4]
        for i in range(1,n):
            action,wait=a[i,:2]
            if wait:continue
            v=a[i,2:4]
            ok=(v>=-1)&(base>=-1)&(v!=0)&(base!=0)
            gain=(v>0)&(base==-1);harm=(base>0)&(v==-1)
            confirmed=m[j,3]==i and m[j,5]>=0
            wait_needed=m[j,8]==i and m[j,3]==n-1 and m[j,5]>=0
            # 0 = unsolved within horizon, not measured as a loss.
            y=[gain.sum()/max(1,ok.sum()),harm.sum()/max(1,ok.sum()),
               *[float(np.any(gain&(v==k)))for k in (1,2,3)],
               float(confirmed),float((~ok).mean()),float(wait_needed)]
            result.append((t,int(action),float(ok.any()),*y))
    return np.asarray(result),info

@torch.no_grad()
def build(c):
    # Preserve old train/tune/diagnostic game membership across all decisions.
    d=Menus(c.inputs,101857027)
    teacher_receipt=read(c.teacher.parent/"summary.json")
    timing_receipt=read(c.clock.parent/"summary.json")
    assert teacher_receipt["sha"]==sha(c.teacher) and timing_receipt["sha"]==sha(c.clock)
    assert [k["version"]for k in d.origins]==["patient-bridge-97","paired-coverage-100","fallback-bridge-105"]
    net,clock=context(c.clock,c.teacher);blocks=[];start=0
    for p,info in zip(c.inputs,d.origins):
        q,check=labels(p);assert info==check
        q[:,0]+=start;start+=info["rows"];blocks.append(q)
    rows=np.concatenate(blocks)
    tick=rows[:,0].astype("i8");actions=rows[:,1].astype("i8")
    if (start!=len(d.h) or np.any(actions<0)or np.any(actions>=d.h[tick,4])
        or np.any(actions==d.h[tick,5])):raise ValueError("not an alternative")
    first=np.searchsorted(tick,np.arange(len(d.h)+1));z=[]
    for i in range(0,len(d.h),192):
        j=np.arange(i,min(i+192,len(d.h)))
        (g,x,y,ep,pad,b,_),_=d.get(j)
        v=embed(net,clock,g,x,y,ep,pad,b)
        a=slice(first[i],first[i+len(j)])
        z.append(v[tick[a]-i,actions[a]].half())
    return torch.cat(z).float(),torch.tensor(rows[:,3:],device="cuda").float(),torch.tensor(rows[:,2],device="cuda").float(),d.fold[tick],tick,d.origins

def fit(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    x,y,ok,part,tick,inputs=build(c)
    train,val,held=map(np.flatnonzero,[part<6,part==6,part==7])
    assert len(train)>5000 and len(held)>1000 and len(val)>1000 and torch.isfinite(x).all()
    mask=torch.ones_like(y);mask[:,:5]=ok[:,None]
    weights=torch.tensor([1.,1.,.2,.2,.2,1.,.3,.35],device="cuda")
    tr=torch.tensor(train,device="cuda")
    states=[];pred=[];optims=[];chosen=[]
    print("DUELS",len(train),len(val),len(held),flush=True)
    for no in range(3):
        torch.manual_seed(c.seed+17*no)
        model=Proof(x.shape[1],64).cuda()
        opt=torch.optim.AdamW(model.parameters(),lr=.0015,weight_decay=.025)
        sch=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=9e-5)
        buf=c.out/f"member-{no}.pt";best=float("inf")
        def loss(ids):
            w=F.binary_cross_entropy_with_logits(model(x[ids]),y[ids],reduction="none")
            return ((w*mask[ids]).mean(0)*weights).sum()
        for step in range(1,c.steps+1):
            model.train()
            idx=tr[torch.randint(len(tr),(384,),device="cuda")]
            l=loss(idx)
            if not torch.isfinite(l):raise ValueError("unsafe gradient")
            opt.zero_grad(set_to_none=True);l.backward();nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step();sch.step()
            if step%100==0:
                model.eval()
                with torch.no_grad():v=loss(val).item()
                if v<best:
                    best=v
                    torch.save(dict(network=model.state_dict(),optimizer=opt.state_dict(),schedule=sch.state_dict(),
                        seed=c.seed+17*no,step=step,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state()),buf)
                save(c.job/"public.json",dict(phase="fit",generation=56,roots=len(train),steps=no*c.steps+step,requested=3*c.steps))
        q=torch.load(buf,map_location="cpu",weights_only=True);states.append(q.pop("network"));optims.append(q);chosen.append(q["step"])
        model.load_state_dict(states[-1]);model.eval()
        with torch.no_grad():pred.append(model(x).sigmoid())
    value=score(torch.stack(pred)).cpu().numpy();obs=y.cpu().numpy()
    def winners(ids):
        order=np.lexsort((-value[ids],tick[ids]))
        r=ids[order]
        return r[np.r_[True,np.diff(tick[r])>0]]
    def outcome(ids,cut):
        p=ids[value[ids]>=cut];v=obs[p];z=v[:,0]-v[:,1]
        return dict(n=len(ids),eligible=len(p),benefit=float(v[:,0].sum()),harm=float(v[:,1].sum()),
              lower=float(z.sum()-1.96*np.linalg.norm(z)),confirmed=int(v[:,5].sum()),
              postponed=int(v[:,7].sum()),later=int((v[:,3:5].sum(1)>0).sum()))
    j=winners(val);k=winners(held)
    offers=[float(np.quantile(value[j],q))for q in (.87,.92,.95,.97,.98,.99,.995)]
    cut=max(offers,key=lambda u:outcome(j,u)["lower"])
    diag=outcome(k,cut);tuned=outcome(j,cut)
    trial=bool(diag["lower"]>0 and diag["confirmed"]>=8 and diag["later"]>=8)
    data=dict(version=REV,seed=c.seed,generation=56,driver=sha(__file__),origins=inputs,clock=sha(c.clock),teacher=sha(c.teacher),
           embed=sha(Path(__file__).with_name("branch_exchange.py")),steps=3*c.steps,selected=chosen,features=x.shape[1],width=64,
           cut=cut,diagnostic=diag,tuned=tuned,training=len(train),trial=trial,scope="projected comparisons only, no match credit")
    w=c.out/"proof.pt";r=c.out/"restart.pt"
    torch.save(dict(info=data,states=states),w);torch.save(dict(states=optims,sha=sha(w)),r)
    save(c.out/"summary.json",dict(**data,sha=sha(w),restart=sha(r)))
    save(c.job/"public.json",dict(phase="done",generation=56,roots=len(train),steps=3*c.steps,requested=3*c.steps))
    print("CANDIDATE",chosen,diag,tuned,cut,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","teacher","clock"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inputs",type=Path,nargs=3,required=True)
    p.add_argument("--seed",type=int,default=9299827);p.add_argument("--steps",type=int,default=900)
    fit(p.parse_args())
