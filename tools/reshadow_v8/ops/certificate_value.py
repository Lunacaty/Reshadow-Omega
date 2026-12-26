"""R93: survival model of the shortest certified public continuation.

No answer, card bonus, trajectory id, slot, or suffix is provided at play.
Each action is trained on whether a fixed-budget solver could close after it.
Unknown actions never become negative labels. One root can yield many wins.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import save,sha
from finish_sequence import anonymous
from time_policy import TimePolicy

VERSION="proof-horizon-93"
DUR=(1,2,3,5,8,32767)
def read(p):return json.loads(p.read_bytes())

def block(n,d):
    return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU())

class Certificate(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.clock=TimePolicy().requires_grad_(False)
        self.entity=block(51,d)
        self.op=block(166+12,d)
        self.scene=block(4*d+21,d)
        self.align=nn.Linear(d,d,bias=False)
        self.interaction=block(d*4,d)
        self.hazard=nn.Sequential(nn.Dropout(.09),nn.Linear(d,d),nn.SiLU(),nn.Linear(d,len(DUR)))
        nn.init.constant_(self.hazard[-1].bias,-3.)
    def forward(self,g,x,y,ep,pad):
        clean=torch.cat((x[:,:,:17],x[:,:,18:]),2)
        act=anonymous(y)
        with torch.no_grad():
            q,b,k,u=self.clock(g[:,:15],clean,act,ep,pad)
            origin=q.softmax(1)
            prior=b.softmax(1).unsqueeze(-1)
            policy=k.softmax(1)
            behavior=u.softmax(-1)
            u0=policy[:,:,:1]-prior
        a=self.op(torch.cat((act,prior,policy,behavior,u0),2))
        e=self.entity(clean)
        dot=(self.align(a)@e.transpose(1,2))*(e.shape[2]**-.5)
        focus=dot.masked_fill(ep[:,None,:],-1e4).softmax(2)@e
        def pool(t,p):
            avg=t.masked_fill(p[:,:,None],0.).sum(1)/(~p).sum(1,keepdim=True).clamp_min(1)
            return avg,t.masked_fill(p[:,:,None],-1e4).amax(1)
        shared=self.scene(torch.cat((g[:,:15],origin,*pool(e,ep),*pool(a,pad)),1))
        f=self.interaction(torch.cat((a,focus,shared[:,None,:].expand_as(a),a*shared[:,None,:]),2))
        hazard=F.softplus(self.hazard(f)).cumsum(2)
        prob=-torch.expm1(-hazard)
        return prob,origin[:,0]

def nominate(prob,now,pad,base):
    # Prefer a provable rescue to simply taking a short line that changes
    # an already good move. Base is only consulted after per-action scoring.
    fast=.25*prob[:,:,:3].mean(2)+.75*prob[:,:,-1]
    rating=fast.masked_fill(pad,-1.)
    j=rating.argmax(1)
    alt=rating.gather(1,j[:,None])[:,0]
    keep=rating.gather(1,base[:,None])[:,0]
    edge=((alt-keep)*alt).masked_fill((now<.020)|(j==base),-1.)
    return j,edge

class Data:
    def __init__(self,c,rng):
        p=c.source
        d=read(p/'protocol.json');s=read(p/'summary.json')
        r=read(c.clock.parent/'summary.json')
        if (d['version']!='action-certificate-92' or d['split']!='train' or
            s['unknown'] or s['unchanged_mismatch'] or s['mulligan_difference'] or s['complete']!=d['count']
            or d["assignment"]!=sha(p/"assignment.json") or s["receipt"]!=sha(p/"arena/games.jsonl")
            or d['clock']!=r['binary'] or r['binary']!=sha(c.clock.parent/"time.bin")
            or r['sha']!=sha(c.clock) or r['bank']!=d['bank'] or not r['trial']
            or s['tape']['packets']!=sha(p/'packets.npz') or s['tape']['outcomes']!=sha(p/'evidence.npz')):
            raise ValueError("unsealed train partition")
        self.meta=dict(bank=d["bank"],actor=d["actor"],finish=d["finish"],clock=r["sha"],
                       primary=s['tape']['packets'],proof=s['tape']['outcomes'],seed=d['seed'])
        with np.load(p/'packets.npz',allow_pickle=False) as z:
            h=z['h'].astype('i8');self.h=h
            self.g,self.x,self.y=(torch.from_numpy(z[k]).cuda() for k in ('g','x','y'))
        with np.load(p/'evidence.npz',allow_pickle=False) as z:
            self.score=z['score'].copy()
            a=z['proof'].astype("i8")
            self.proof=a
            self.labels=torch.as_tensor(a,device='cuda')
        ne=h[:,3];na=h[:,4];offset=na.cumsum()-na
        self.off=offset
        if (len(a)!=na.sum() or na.min()<2 or ne.min()<1 or len(self.x)!=ne.sum() or
            np.any(h[:,5]<0) or np.any(h[:,5]>=na) or np.any(a[offset+h[:,5]]<0) or
            not np.array_equal(h[:,0],np.asarray(read(p/'assignment.json')['active'])[h[:,0]//2])):
            raise ValueError("partial menu")
        self.H=torch.from_numpy(h).cuda()
        self.sx=torch.as_tensor(ne.cumsum()-ne,device='cuda')
        self.sy=torch.as_tensor(offset,device='cuda')
        self.width=np.maximum(na,ne)
        fold=(rng.permutation(d["count"])%8)[h[:,0]//2]
        self.train=np.flatnonzero(fold<6)
        self.tune=np.flatnonzero(fold==6)
        self.audit=np.flatnonzero(fold==7)
        self.tail=(h[:,7]>=0)
        self.mixed=(np.add.reduceat((a>0).astype(int),offset)>0)&(np.add.reduceat((a==0).astype(int),offset)>0)
        if self.tail[self.train].sum()<40:raise ValueError("too few live demonstrations")
    def get(self,index):
        ew,aw=self.h[index,3:5].max(0)
        j=torch.as_tensor(index,device='cuda')
        k=self.H[j]
        i=torch.arange(ew,device="cuda");a=torch.arange(aw,device="cuda")
        ep=i[None,:]>=k[:,3,None]
        pad=a[None,:]>=k[:,4,None]
        ix=(self.sx[j,None]+i[None,:]).masked_fill(ep,0)
        iy=(self.sy[j,None]+a[None,:]).masked_fill(pad,0)
        return (self.g[j].float(),self.x[ix].float(),self.y[iy].float(),ep,pad,k[:,5],self.labels[iy].masked_fill(pad,-1))

def objective(p,t,horizon):
    y=(t[:,:,None]>0)&(t[:,:,None]<=horizon)
    w=(t>=0).float()
    # Equally weighted roots. Penalize wrong estimated time as well as
    # feasibility. Pair terms disappear on menus without a disagreement.
    bce=F.binary_cross_entropy(p.clamp(1e-6,1-1e-6),y.float(),reduction="none").mean(2)
    dist=((bce*w).sum(1)/w.sum(1)).mean()
    near=p[:,:,-1].clamp(1e-5,1-1e-5).logit()
    plus=t>0;minus=t==0
    pos=(-near).masked_fill(~plus,-1e4).logsumexp(1)-plus.sum(1).clamp_min(1).log()
    neg=near.masked_fill(~minus,-1e4).logsumexp(1)-minus.sum(1).clamp_min(1).log()
    rank=F.softplus(pos+neg).mean()
    return dist+.12*rank,dist,rank

@torch.no_grad()
def forecast(net,d,keys):
    net.eval()
    res=[]
    order=keys[d.width[keys].argsort(kind="stable")]
    for start in range(0,len(order),320):
        k=order[start:start+320]
        g,x,y,ep,pad,b,t=d.get(k)
        prob,now=net(g,x,y,ep,pad)
        nomination,edge=nominate(prob,now,pad,b)
        res.append(torch.stack((nomination.float(),edge),1).cpu().numpy())
    act,score=np.concatenate(res).T
    return order,act.astype(int),score

def evaluate(d,pred,cut):
    order,j,edge=pred
    take=np.flatnonzero(edge>=cut)
    g,q=d.h[order[take],:2].T
    # Only the first proposal is executable per game.
    take=take[np.lexsort((q,g))]
    take=take[np.unique(d.h[order[take],0],return_index=True)[1]]
    row=order[take];best=j[take]
    h=d.h[row]
    old=d.proof[d.off[row]+h[:,5]];new=d.proof[d.off[row]+best]
    certified=(old==0)&(new>0)
    harmful=(old>0)&(new==0)
    matched=(best==h[:,7])
    diff=d.score[h[matched,0]//2,0]-d.score[h[matched,0]//2,1]
    yes=int(certified.sum());no=int(harmful.sum());n=len(row);na=int((new<0).sum())
    quality=yes-2*no-.10*(n-yes-no)-.15*na
    return dict(cut=float(cut),edits=n,gained=yes,lost=no,unknown=na,quality=round(quality,2),
                actual=int(matched.sum()),rescued=int((diff>0).sum()),blunders=int((diff<0).sum()),
                matched_delta=float(diff.sum()))

def run(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed);d=Data(c,rng)
    net=Certificate(c.width)
    frozen=torch.load(c.clock,weights_only=True,map_location="cpu")
    if frozen["version"]!="public-time-policy-60":raise ValueError("clock")
    net.clock.load_state_dict(frozen["model"]);net.cuda().train()
    params=[p for p in net.parameters() if p.requires_grad]
    optimizer=torch.optim.AdamW(params,lr=.002,weight_decay=.02)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,T_max=c.steps,eta_min=.0001)
    horizon=torch.tensor(DUR,device="cuda")
    pools=(d.train,d.train[d.mixed[d.train]],d.train[d.tail[d.train]])
    save(c.job/"public.json",dict(phase="fit",generation=c.generation,roots=0,requested=len(d.train),steps=0))
    print("ROOTS",list(map(len,pools)),len(d.tune),len(d.audit),flush=True)
    mean=torch.zeros(3,device="cuda");n=0
    for step in range(1,c.steps+1):
        batch=np.concatenate([rng.choice(k,size=n) for k,n in zip(pools,(176,80,32))])
        g,x,y,ep,pad,b,t=d.get(batch)
        p,_=net(g,x,y,ep,pad)
        loss,dist,rank=objective(p,t,horizon)
        optimizer.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(params,2.)
        optimizer.step();schedule.step()
        mean+=torch.stack((loss,dist,rank)).detach();n+=1
        if step%250==0 or step==c.steps:
            print("TRAIN",step,(mean/n).cpu().tolist(),flush=True)
            save(c.job/"public.json",dict(phase="fit",generation=c.generation,roots=len(d.train),requested=len(d.train),steps=step))
            mean.zero_();n=0
    tune=forecast(net,d,d.tune)
    cuts=[evaluate(d,tune,z) for z in (.03,.07,.12,.18,.25,.33,.41,.50,.61,.73,.82,.92)]
    chosen=max(cuts,key=lambda r:(r["quality"],r["cut"]))
    check=evaluate(d,forecast(net,d,d.audit),chosen["cut"])
    trial=all(s['quality']>0 and s['gained']>=5 and s['actual']>=3 for s in (chosen,check))
    w=c.out/'certificate.pt';r=c.out/'restart.pt'
    torch.save(dict(version=VERSION,driver=sha(__file__),clock=sha(Path(__file__).with_name("time_policy.py")),
           state=net.state_dict(),width=c.width,meta=d.meta,cut=chosen["cut"]),w)
    torch.save(dict(version=VERSION,weights=sha(w),optimizer=optimizer.state_dict(),schedule=schedule.state_dict(),
               seed=c.seed,steps=c.steps,rng=rng.bit_generator.state,cuda=torch.cuda.get_rng_state()),r)
    s=dict(version=VERSION,sha=sha(w),restart=sha(r),trial=trial,generation=c.generation,meta=d.meta,
           source=sha(__file__),steps=c.steps,training=len(d.train),positives=len(pools[1]),demonstrations=len(pools[2]),
           menus=len(d.h),horizon=list(DUR),parameters=sum(p.numel()for p in params),tune=chosen,grid=cuts,held=check)
    save(c.out/"summary.json",s)
    print("READY",trial,chosen,check,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=len(d.train),requested=len(d.train),steps=c.steps))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","source","clock"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","generation","width","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
