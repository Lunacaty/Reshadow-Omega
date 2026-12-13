"""R106: decide when a three-turn plan is worth testing, not what card to hold.

At the decision all inputs are from the actor-visible menu. The target is
the event 'an alternative improves one discovery world without losing any',
plus the remaining time to the rescue. The two reserved confirmations and
the actual game result are excluded from the loss, tuning and cut selection.
A later audit estimates capture on entirely different search roots.
"""
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import json,argparse
from common_outcomes import read,CommonWorld,block
from wave import save,sha

VERSION="deliberation-clock-106"

class Clock(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.visible=CommonWorld(d,2)
        for key in ("duration","feature","posterior","success"):
            delattr(self.visible,key)
        self.probe=nn.Sequential(block(5*d+15,d),nn.Dropout(.15),block(d,d))
        self.value=nn.Linear(d,6)

    def forward(self,g,x,y,ep,pad,base,alt):
        # Count, composition, hand and action effects, but not row index,
        # deck, hidden opponent cards, branch outcomes or solver choice.
        k=torch.full_like(base,2)
        s,m=self.visible.encode(g,x,y,ep,pad,k)
        i=torch.arange(len(g),device=g.device)
        a,b=m[i,base],m[i,alt]
        pool=m.masked_fill(pad[:,:,None],-1.e4).amax(1)
        return self.value(self.probe(torch.cat((g[:,:15],s,a,b,b-a,pool),1)))


def unpack(path):
    p=read(path/"protocol.json");s=read(path/"summary.json")
    if (p["version"]not in ("patient-bridge-97","paired-coverage-100","fallback-bridge-105")
        or p["split"]!="train" or s["unknown"] or s["mulligan_difference"] or s["unchanged_mismatch"]
        or s["receipt"]!=sha(path/"arena/games.jsonl") or s["complete"]!=p["count"]
        or p["assignment"]!=sha(path/"assignment.json")):raise ValueError("nontraining or unresolved input")
    a=path/"packets.npz";b=path/"evidence.npz"
    if s["tape"]["packets"]!=sha(a)or s["tape"]["outcomes"]!=sha(b):raise ValueError("changed source")
    with np.load(a,allow_pickle=False) as f:
        h=f["h"].astype("i8");g=f["g"][:,:15]
        x=np.concatenate((f["x"],f["xe"]),1);y=np.concatenate((f["y"],f["ye"]),1)
    with np.load(b,allow_pickle=False)as f:
        notes=f["notes"].astype("i8");w=f["panel"][:,:4].astype("i8")
    n=notes[:,6];pos=n.cumsum()-n
    # Inquiry only. Continuing or revising a previous commitment is mandatory.
    rows=np.flatnonzero((notes[:,9]==0)&(n>=2))
    if (not np.array_equal(notes[:,[1,2,5,7,10]],h[:,[2,5,7,4,6]]) or
        h[:,3].sum()!=len(x) or h[:,4].sum()!=len(y) or n.sum()!=len(w)
        or h[:,0].max()>=2*p["count"] or h[:,0].min()<0
        or (w[:,2:]< -2).any()or (w[:,2:]>3).any()or not len(rows)):
        raise ValueError("menu changed")
    ix=np.repeat(np.arange(len(h)),n)
    win=w[:,2:]>0;before=w[pos[ix],2:];after=w[:,2:]
    rescue=(before==-1)&win
    targets=np.zeros((len(h),6),dtype="f")
    targets[:,0]=notes[:,3]>0
    np.maximum.at(targets[:,1],ix,rescue.any(1))
    np.maximum.at(targets[:,2],ix,(rescue&(after==1)).any(1))
    np.maximum.at(targets[:,3],ix,(rescue&(after==2)).any(1))
    np.maximum.at(targets[:,4],ix,(rescue&(after==3)).any(1))
    np.maximum.at(targets[:,5],ix,(rescue.any(1)&(w[:,1]>0)))
    if ((targets[:,0]>targets[:,1])|(h[:,5]<0)|(h[:,5]>=h[:,4])|(h[:,6]<0)|(h[:,6]>=h[:,4]))[rows].any():
        raise ValueError("bad proposal")
    keep=np.zeros(len(h),bool);keep[rows]=True
    parts=(h[rows],g[rows],x[np.repeat(keep,h[:,3])],y[np.repeat(keep,h[:,4])],targets[rows],n[rows])
    tag={k:p[k]for k in ("actor","bank","finish","seed","version","count")}
    tag.update(packets=sha(a),receipt=s["receipt"],panels=sha(b),rows=len(rows))
    return parts,tag,rows


class Menus:
    def __init__(self,paths,seed):
        rng=np.random.default_rng(seed)
        self.origins=[];chunks=[]
        for path in paths:
            items,info,rows=unpack(path)
            fold=(rng.permutation(info["count"])%8)[items[0][:,0]//2]
            chunks.append((*items,fold));self.origins.append(info)
        if any(len({i[k]for i in self.origins})!=1 for k in ("actor","bank","finish")):
            raise ValueError("inconsistent policy")
        if len(set(d["seed"]for d in self.origins))!=len(paths):raise ValueError("duplicate sample")
        self.h,g,x,y,self.truth,self.cost,self.fold=map(np.concatenate,zip(*chunks))
        size=self.h[:,3:5].copy()
        self.start=torch.as_tensor(size.cumsum(0)-size,device="cuda")
        self.H,self.G,self.X,self.Y,self.L=[torch.as_tensor(z,device="cuda")for z in (self.h,g,x,y,self.truth)]

    def get(self,ids):
        i=torch.as_tensor(ids,device="cuda")
        def grab(d,t):
            off=torch.arange(int(self.h[ids,3+d].max()),device="cuda")[None,:]
            pad=off>=self.H[i,3+d,None]
            return t[(self.start[i,d,None]+off).masked_fill(pad,0)].float(),pad
        x,ep=grab(0,self.X);y,m=grab(1,self.Y)
        return (self.G[i].float(),x,y,ep,m,self.H[i,5],self.H[i,6]),self.L[i]


@torch.no_grad()
def predict(net,d,ids):
    net.eval()
    rows=[]
    for a in range(0,len(ids),256):
        x,_=d.get(ids[a:a+256]);rows.append(net(*x).sigmoid().cpu().numpy())
    p=np.concatenate(rows)
    if not np.isfinite(p).all():raise ValueError("invalid clock")
    return p

def priority(p):
    return .62*p[:,0]+.18*p[:,1]+.12*p[:,4]+.08*p[:,5]

def report(d,ids,q,cut):
    keep=q>=cut; y=d.truth[ids]
    hit=(y*keep[:,None]).sum(0);alls=y.sum(0)
    return dict(n=len(ids),kept=int(keep.sum()),saved=round(1-float(d.cost[ids][keep].sum()/d.cost[ids].sum()),5),
                found=hit.astype(int).tolist(),targets=alls.astype(int).tolist(),
                recall=(hit/alls.clip(1)).round(4).tolist())

def fit(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    if len(c.inputs)!=2:raise ValueError("expect R97 and R100")
    c.out.mkdir()
    rng=np.random.default_rng(c.seed)
    d=Menus(c.inputs,c.seed)
    if [x["version"]for x in d.origins]!=["patient-bridge-97","paired-coverage-100"]:raise ValueError("unexpected train inputs")
    fit,tune,hold=map(np.flatnonzero,[d.fold<6,d.fold==6,d.fold==7])
    net=Clock(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.0018,weight_decay=.022)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=6.e-5)
    weight=c.out/"clock.pt";restart=c.out/"restart.pt"
    best=float("inf")
    print("PARTITIONS",len(fit),len(tune),len(hold),flush=True)
    if not fit.size or not tune.size or not hold.size:raise ValueError("empty partition")
    for step in range(1,c.steps+1):
        ids=rng.choice(fit,256)
        args,y=d.get(ids);net.train()
        logit=net(*args)
        terms=F.binary_cross_entropy_with_logits(logit,y,reduction="none").mean(0)
        loss=terms[0]+terms[1:].sum()*.4
        if not torch.isfinite(loss):raise FloatingPointError("clock")
        opt.zero_grad(set_to_none=True);loss.backward();nn.utils.clip_grad_norm_(net.parameters(),1.2)
        opt.step();sched.step()
        if step%200==0 or step==c.steps:
            p=predict(net,d,tune).clip(1.e-5,1-1.e-5);v=d.truth[tune]
            err=-np.mean(v*np.log(p)+(1-v)*np.log1p(-p),axis=0)
            val=float(err[0]+.4*err[1:].sum())
            print("STEP",step,round(val,5),flush=True)
            save(c.job/"public.json",dict(phase="fit",generation=c.generation,roots=len(fit),steps=step,requested=c.steps))
            if val>=best:continue
            best=val;pr=priority(p)
            # Tune the cut only on discovery labels; protect slow rescues.
            cuts=[np.quantile(pr,f)for f in np.arange(0,.76,.025)]
            def passes(r):
                a=r["recall"];return a[0]>=.95 and a[4]>=.92 and a[5]>=.90
            eligible=[f for f in cuts if passes(report(d,tune,pr,f))]
            cut=float(max(eligible,default=0))
            bundle=dict(version=VERSION,width=c.width,cut=cut,step=step,net=net.state_dict(),origins=d.origins,
                        driver=sha(__file__),core=sha(Path(__file__).with_name("common_outcomes.py")))
            torch.save(bundle,weight)
            torch.save(dict(optimizer=opt.state_dict(),schedule=sched.state_dict(),step=step,seed=c.seed,
                       rng=rng.bit_generator.state,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state(),
                       sha=sha(weight)),restart)
    q=torch.load(weight,map_location="cpu",weights_only=True)
    net.load_state_dict(q["net"])
    def result(ids):return report(d,ids,priority(predict(net,d,ids)),q["cut"])
    calibration=result(tune);audit=result(hold);r=audit["recall"]
    trial=bool(audit["saved"]>=.20 and r[0]>=.9 and r[4]>=.88 and r[5]>=.85)
    data=dict(version=VERSION,generation=c.generation,steps=c.steps,selected=q["step"],cut=q["cut"],
              sha=sha(weight),restart=sha(restart),trial=trial,training=len(fit),origins=d.origins,
              seed=c.seed,driver=sha(__file__),tune=calibration,diagnostic=audit,
              scope="discovery-label recall only; accepts no action, preserves running commitments")
    save(c.out/"summary.json",data)
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=len(fit),steps=c.steps))
    print("CLOCK",trial,audit,flush=True)

def audit(c):
    torch.set_num_threads(1)
    if len(c.inputs)!=1 or c.model is None:raise ValueError("need fresh ledger")
    path=c.inputs[0];model=torch.load(c.model,map_location="cpu",weights_only=True)
    if (sha(c.model)!=read(c.model.parent/"summary.json")["sha"] or model["driver"]!=sha(__file__)
        or model["core"]!=sha(Path(__file__).with_name("common_outcomes.py"))):raise ValueError("changed clock")
    d=Menus([path],c.seed);t=d.origins[0]
    if (t["version"]!="fallback-bridge-105" or any(t["seed"]==x["seed"]or
        any(t[k]!=x[k]for k in ("bank","actor","finish"))for x in model["origins"])):raise ValueError("not independent")
    net=Clock(model["width"]).cuda();net.load_state_dict(model["net"])
    ids=np.arange(len(d.h));p=priority(predict(net,d,ids));cut=model["cut"];mask=p>=cut
    with np.load(path/"evidence.npz",allow_pickle=False)as z:
        notes=z["notes"];score=z["score"];span=z["span"];panel=z["panel"]
    rows=np.flatnonzero((notes[:,9]==0)&(notes[:,6]>=2))
    visits=np.bincount(np.repeat(np.arange(len(notes)),notes[:,6]),(panel[:,2:]>-3).sum(1),minlength=len(notes))[rows]
    good=notes[rows,5]>=0;wait=good&(notes[rows,8]>=0)&(notes[rows,3]==notes[rows,6]-1)
    delta=score[:,0]-score[:,1];gid=d.h[:,0]//2
    changed=np.unique(gid[good])
    risk=np.unique(gid[good&~mask])
    safe=np.setdiff1d(changed,risk)
    def wins(i):return dict(n=len(i),gains=int((delta[i]>0).sum()),losses=int((delta[i]<0).sum()),net=float(delta[i].sum()))
    def capture(z):return [int((z&mask).sum()),int(z.sum())]
    k=report(d,ids,p,cut)
    real=dict(saved=round(float(visits[~mask].sum()/visits.sum()),5),edits=capture(good),
         third=capture(good&(span[rows]==3)),delays=capture(wait),retained=wins(safe),at_risk=wins(risk))
    gate=bool(real["saved"]>=.2 and real["edits"][0]>=.90*real["edits"][1] and real["at_risk"]["net"]<=1)
    c.out.mkdir();save(c.out/"summary.json",dict(version=VERSION,generation=c.generation,split="training-transport",
        source=t,training=sha(c.model),cut=cut,trial=gate,diagnostic=k,retrospect=real,
        scope="captured menu branches, no treatment assigned or counterfactual wins inferred"))
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=len(p),requested=len(p)))
    print("TRANSFER",gate,real,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inputs",type=Path,nargs="+",required=True)
    p.add_argument("--model",type=Path)
    for k,v in (("width",64),("seed",101857027),("steps",1800),("generation",48)):
        p.add_argument("--"+k,type=int,default=v)
    c=p.parse_args()
    (fit if c.model is None else audit)(c)
