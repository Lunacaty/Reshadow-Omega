"""R100. Joint distribution of counterfactual outcomes on one menu.

Two projected worlds are independent observations, but *within* one
world all competing actions share its chance events and opponent. A
mixture of conditional response models is fitted to each full outcome
vector with the nuisance world marginalized. At play there is no world
identifier or observation of future outcomes.
"""
from pathlib import Path
import argparse
import json
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from finish_sequence import anonymous
from wave import save,sha

VERSION="common-outcomes-100"
WHOLE={"paired-menu-64","paired-revision-65","public-opportunity-81",
       "linked-public-route-83","fresh-menu-91"}


def read(path):
    return json.loads(path.read_bytes())


def load_panel(path):
    d,s=read(path/"protocol.json"),read(path/"summary.json")
    if (d["split"]!="train" or s["unknown"] or s["mulligan_difference"] or s["unchanged_mismatch"]
        or d["count"]!=s["complete"] or d["assignment"]!=sha(path/"assignment.json")
        or s["receipt"]!=sha(path/"arena/games.jsonl")):
        raise ValueError("unexpected study partition")
    t=s["tape"]
    if d["version"] in WHOLE:
        condition=0
        p=path/"opportunities.npz"
        if t["sha"]!=sha(p):raise ValueError("incomplete trajectories")
        with np.load(p,allow_pickle=False) as f:
            block=f["menu"].astype("i4");count=f["size"].astype("i4")
        # Only actual terminal wins are positive. Exclude incomplete games
        # and draws from the binary likelihood.
        label=np.where(block[:,2:]==2,1,np.where(block[:,2:]==0,0,-1))
        source=sha(p)
    elif d["version"] in {"response-bridge-95","patient-bridge-97"}:
        condition=1 if d["version"]=="response-bridge-95" else 2
        p=path/"packets.npz";q=path/"evidence.npz"
        if t["packets"]!=sha(p) or t["outcomes"]!=sha(q):raise ValueError("incomplete panels")
        with np.load(q,allow_pickle=False) as f:
            count=f["notes"][:,6].astype("i4")
            z=f["panel"].astype("i4")
            if condition==1:z=np.insert(z,1,0,axis=1)
            # Neither confirmation world may influence training, including
            # through sample selection. Use only the complete initial slate.
            block=z[:,:4]
        label=np.where(block[:,2:]>=0,1,np.where(block[:,2:]==-1,0,-1))
        source=sha(q)
    else:raise ValueError("unknown objective")
    with np.load(p,allow_pickle=False) as f:
        h,g,x,y,xe,ye=(f[k] for k in ("h","g","x","y","xe","ye"))
    if len(count)!=len(h) or count.sum()!=len(block) or h[:,3].sum()!=len(x) or h[:,4].sum()!=len(y):
        raise ValueError("wrong action offsets")
    if (not np.array_equal(h[:,0],np.asarray(read(path/"assignment.json")["active"])[h[:,0]//2])
        or np.any(block[:,0]<0) or np.any(block[:,0]>=np.repeat(h[:,4],count))):
        raise ValueError("unknown leading action")
    live=np.flatnonzero(count>0)
    if len(live)==0 or not np.array_equal(block[(count.cumsum()-count)[live],0],h[live,5]):
        raise ValueError("menu without a reference action")
    menu=np.column_stack((block[:,:2],label)).astype("i4")
    tag=dict(mode=d["version"],source=source,public=sha(p),seed=d["seed"],actor=d["actor"],
             finish=d["finish"],bank=d["bank"],condition=condition,panels=len(live))
    return (h,g,np.concatenate((x,xe),1),np.concatenate((y,ye),1),menu,count,
            np.full(len(h),condition,dtype="i4")),tag,d["count"]


class Panels:
    def __init__(self,c,rng):
        chunks=[];self.tags=[]
        for path in c.inputs:
            chunk,tag,count=load_panel(path)
            h=chunk[0]
            # Different decisions from one opening cannot land in different
            # folds. The last two groups are for tuning and held monitoring.
            fold=(rng.permutation(count)%8)[h[:,0]//2]
            chunks.append(chunk+(fold,))
            self.tags.append(tag)
            print("LOAD",path.name,tag["panels"],tag["condition"],flush=True)
        if any(len({t[k] for t in self.tags})!=1 for k in ("actor","finish","bank")):
            raise ValueError("changing the reference policy")
        if len({t["seed"] for t in self.tags})!=len(chunks):raise ValueError("duplicate chance stream")
        h,g,x,y,menu,n,kind,fold=(np.concatenate(a) for a in zip(*chunks))
        self.sizes=np.column_stack((h[:,3:5],n)).astype("i8")
        self.h,self.kind,self.fold,self.count,self.menu=h,kind,fold,n,menu
        self.train=np.flatnonzero((n>=2)&(fold<6))
        self.future=np.flatnonzero((n>=2)&(fold<6)&(kind>0))
        self.tune=np.flatnonzero((n>=2)&(fold==6))
        self.held=np.flatnonzero((n>=2)&(fold==7))
        self.G,self.X,self.Y,self.M,self.kind_tensor,self.sizes_tensor,self.start=(
            torch.as_tensor(z,device="cuda") for z in
            (g,x,y,menu,kind,self.sizes,self.sizes.cumsum(0)-self.sizes))

    def get(self,index):
        widths=self.sizes[index].max(0)
        z=torch.as_tensor(index,device="cuda")
        def take(k):
            s=torch.arange(widths[k],device="cuda")[None,:]
            pad=s>=self.sizes_tensor[z,k,None]
            return (s+self.start[z,k,None]).masked_fill(pad,0),pad
        i,ep=take(0);j,pad=take(1);m,blank=take(2)
        trial=self.M[m].long().masked_fill(blank[:,:,None],0)
        return (self.G[z,:15].float(),self.X[i].float(),self.Y[j].float(),ep,pad,
                self.kind_tensor[z].long(),trial[:,:,0],trial[:,:,1]),trial[:,:,2:].masked_fill(blank[:,:,None],-1)


def block(inputs,width):
    return nn.Sequential(nn.Linear(inputs,width),nn.LayerNorm(width),nn.SiLU())


class CommonWorld(nn.Module):
    def __init__(self,width,modes):
        super().__init__()
        d=width
        self.entities=block(51+24,d)
        self.actions=block(166+24,d)
        self.context=block(15+4*d+3,d)
        self.edge=nn.Linear(d,d,bias=False)
        self.relate=nn.Sequential(block(4*d,d),nn.Dropout(.07),block(d,d))
        self.duration=nn.Embedding(3,d)
        self.feature=block(3*d,d)
        self.posterior=nn.Linear(d,modes)
        self.success=nn.Sequential(block(d,d),nn.Linear(d,modes))

    def encode(self,g,x,y,ep,pad,kind):
        # All slot/order fields are removed. Extra channels are public
        # operation effects, including observable transformation results.
        x=self.entities(torch.cat((x[:,:,:17],x[:,:,18:]),2))
        y=self.actions(torch.cat((anonymous(y[:,:,:172]),y[:,:,172:]),2))
        def aggregate(v,mask):
            return (v.masked_fill(mask[:,:,None],0).sum(1)/(~mask).sum(1,keepdim=True).clamp_min(1).sqrt(),
                    v.masked_fill(mask[:,:,None],-1.e4).amax(1))
        s=self.context(torch.cat((g[:,:15],*aggregate(x,ep),*aggregate(y,pad),F.one_hot(kind,3).float()),1))
        affinity=(self.edge(y)@x.transpose(1,2))*x.shape[-1]**-.5
        obs=affinity.masked_fill(ep[:,None,:],-1.e4).softmax(-1)@x
        moves=self.relate(torch.cat((y,obs,s[:,None,:].expand_as(y),y*s[:,None,:]),2))
        return s,moves

    def responses(self,s,moves,leads,span):
        i=torch.arange(len(s),device=s.device)[:,None]
        a=moves[i,leads]
        # The time intervention with the same leading action refers to
        # postponing an expenditure associated with the reference move.
        b=a[:,:1].expand_as(a)
        z=self.feature(torch.cat((a,b,self.duration(span)),2))
        return self.posterior(s).log_softmax(-1),self.success(z)

    def forward(self,g,x,y,ep,pad,kind,leads,span):
        return self.responses(*self.encode(g,x,y,ep,pad,kind),leads,span)


def likelihood(mix,logit,truth):
    # [root, candidate, observed world, possible latent component]
    valid=truth>=0
    z=logit[:,:,None,:]
    positive=(truth==1)[:,:,:,None]
    ll=torch.where(positive,F.logsigmoid(z),F.logsigmoid(-z))
    by_world=ll.masked_fill(~valid[:,:,:,None],0).sum(1)
    joint=(by_world+mix[:,None,:]).logsumexp(-1)
    shared=-joint.sum(1)/valid.sum((1,2)).clamp_min(1)
    # Conditional log probability of each alternate given the base
    # outcome in the SAME sampled world. Cross-world matches are invalid.
    initial=ll[:,0].masked_fill(~valid[:,0,:,None],0)
    conditional=(mix[:,None,:]+initial).log_softmax(2)
    subsequent=(conditional[:,None,:,:]+ll).logsumexp(-1)
    keep=(valid[:,1:]&valid[:,:1])
    conditional=-subsequent[:,1:].masked_fill(~keep,0).sum((1,2))/keep.sum((1,2)).clamp_min(1)
    return shared.mean()+.5*conditional.mean(),torch.stack((shared.mean(),conditional.mean())).detach()


def benefits(mix,logit):
    win=logit.sigmoid()
    wt=mix.exp()[:,None,:]
    base=win[:,:1]
    rescue=(wt*(1-base)*win).sum(2)
    harm=(wt*base*(1-win)).sum(2)
    return rescue,harm


def cover(mix,logit,pad,slots):
    # Select a set that covers distinct components in which the current
    # action would fail. This chooses whom to test, never the winner.
    p=logit.sigmoid()
    remaining=mix.exp()*(1-p[:,0])
    used=pad.clone()
    used[:,0]=True
    rows=torch.arange(len(p),device=p.device)
    result=[]
    for _ in range(slots):
        score=(p*remaining[:,None,:]).sum(2).masked_fill(used,-1.)
        pick=score.argmax(1)
        take=(~used).any(1)
        result.append(torch.where(take,pick,-1))
        used[rows,pick]=True
        remaining=remaining*(1-p[rows,pick])
    return torch.stack(result,1)


@torch.no_grad()
def validate(model,d,index):
    model.eval()
    reports={}
    by_kind={int(k):index[d.kind[index]==k] for k in np.unique(d.kind[index])}
    for k,ids in by_kind.items():
        totals=np.zeros(14,dtype=np.float64)
        for j in range(0,len(ids),192):
            batch=ids[j:j+192]
            args,y=d.get(batch)
            mix,logit=model(*args)
            leads,span=args[-2:]
            pad=torch.arange(leads.shape[1],device="cuda")[None,:]>=torch.as_tensor(d.count[batch],device="cuda")[:,None]
            # Compare two real alternative moves to the ordinary runner-up.
            # Delayed copies of one arm do not count as different starts.
            mask=pad|(span!=0)
            chosen=cover(mix,logit,mask,2)
            gain,harm=benefits(mix,logit)
            better=(gain-harm).masked_fill(mask,-2.)
            better[:,0]=-2.
            i=torch.arange(len(y),device="cuda")
            a=chosen[:,0];b=chosen[:,1].clamp_min(0)
            reference=y[:,0];other=y[:,1];first=y[i,a.clamp_min(0)];second=y[i,b]
            value=y[i,better.argmax(1)]
            baseline=(~mask).sum(1)>1
            ok=baseline[:,None]&(reference>=0)&(other>=0)&(first>=0)&(second>=0)&(value>=0)
            gap=(reference==0)&ok
            risk=(reference>0)&ok
            loss,_=likelihood(mix,logit,y)
            totals+=torch.stack((ok.sum(),gap.sum(),(gap&(other>0)).sum(),(gap&(first>0)).sum(),
                (gap&((first>0)|(second>0))).sum(),(risk&(first==0)).sum(),(risk&(other==0)).sum(),
                (gap&(value>0)).sum(),(risk&(value==0)).sum(),
                ((reference==0)&((y>0)&(~mask[:,:,None])).any(1)&ok).sum(),
                ((a!=1)&baseline).sum(),loss*len(batch),mix.exp().square().sum(1).reciprocal().sum(),
                (torch.sum(~mask,1)>=4).sum())).cpu().numpy()
        n,gap,old,new,two,bad,obad,vg,vb,possible,changed,loss,components,wide=totals
        reports[str(k)]=dict(roots=len(ids),paired=int(n),misses=int(gap),possible=int(possible),
            runner=int(old),first=int(new),two=int(two),changed=int(changed),wide=int(wide),
            runner_net=int(old-obad),first_net=int(new-bad),advantage_net=int(vg-vb),
            negative_loglikelihood=round(float(loss/len(ids)),5),modes=round(float(components/len(ids)),3))
    model.train()
    return reports


def fit(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    c.out.mkdir()
    rng=np.random.default_rng(c.seed)
    d=Panels(c,rng)
    model=CommonWorld(c.width,c.modes).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.0017,weight_decay=.025)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=c.steps,eta_min=.00007)
    rolling=torch.zeros(2,device="cuda")
    best=float("inf")
    weight=c.out/"worlds.pt";restart=c.out/"restart.pt"
    history=[]
    print("PARTITIONS",len(d.train),len(d.future),len(d.tune),len(d.held),flush=True)
    visits=0
    for step in range(1,c.steps+1):
        ids=np.concatenate((rng.choice(d.train,160),rng.choice(d.future,96)))
        args,y=d.get(ids)
        mix,logit=model(*args)
        loss,stats=likelihood(mix,logit,y)
        if not torch.isfinite(loss):raise FloatingPointError("non-finite response model")
        opt.zero_grad(set_to_none=True);loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.5);opt.step();schedule.step()
        rolling+=stats;visits+=1
        if step%200==0 or step==c.steps:
            print("FIT",step,(rolling/visits).cpu().tolist(),flush=True)
            save(c.job/"public.json",dict(phase="fit",roots=len(d.train),steps=step,requested=c.steps))
            rolling.zero_();visits=0
        if step%400==0 or step==c.steps:
            report=validate(model,d,d.tune)
            score=sum(row["negative_loglikelihood"] for row in report.values())
            history.append(dict(step=step,score=score,tune=report))
            if score<best:
                best=score
                torch.save(dict(state=model.state_dict(),version=VERSION,driver=sha(__file__),
                       origins=d.tags,width=c.width,modes=c.modes,step=step),weight)
                torch.save(dict(version=VERSION,optimizer=opt.state_dict(),scheduler=schedule.state_dict(),
                    seed=c.seed,step=step,rng=rng.bit_generator.state,device=torch.cuda.get_rng_state(),
                    sha=sha(weight)),restart)
    bundle=torch.load(weight,map_location="cpu",weights_only=True)
    model.load_state_dict(bundle["state"])
    held=validate(model,d,d.held)
    chosen=min(history,key=lambda r:r["score"])
    source=held["2"]
    trial=bool(sum(x["first"]-x["runner"] for x in held.values())>0 and
               source["first"]>=source["runner"] and source["two"]>source["first"])
    result=dict(version=VERSION,sha=sha(weight),restart=sha(restart),driver=sha(__file__),trial=trial,
        seed=c.seed,generation=c.generation,origins=d.tags,steps=c.steps,selected=chosen["step"],
        training=len(d.train),future=len(d.future),tune=len(d.tune),audit=len(d.held),history=history,held=held)
    save(c.out/"summary.json",result)
    print("WORLD",trial,chosen["step"],held,flush=True)
    save(c.job/"public.json",dict(phase="done",roots=len(d.train),steps=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inputs",type=Path,nargs="+",required=True)
    for k in ("width","modes","seed","generation","steps"):p.add_argument("--"+k,type=int,required=True)
    fit(p.parse_args())
