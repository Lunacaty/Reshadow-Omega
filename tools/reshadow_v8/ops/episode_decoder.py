"""Goal-conditioned, exact legal-menu decoder learned from engine play.

A route is a continuous description of the last own turn of a successful
self-play episode. The decoder sees the same descriptor across the earlier
turns, not the earlier moves it should imitate. A second inverse head sees no
descriptor. At play time a prior trained on pre-action snapshots retrieves an
objective from other self-play games. Realized test outcomes cannot enter.
"""
from pathlib import Path
import gzip,json,argparse
import torch
from torch import nn
import numpy as np
from torch.nn import functional as F
from wave import save,sha
from episode_memory import encode_act,standard

def outcomes(mem):
    # Histogram of operations, public roles and resources used, including
    # multiplicity. No board target, card ID, deck ID or named operation.
    terminal=mem["age"]==0
    events=mem["event"][terminal].float()
    who=mem["owner"][terminal]
    hist=torch.zeros((len(mem["length"]),events.shape[1]),device=events.device)
    hist.index_add_(0,who,events)
    return hist.sign()*torch.log1p(hist.abs())

def source_rows(d,mem,link,groups):
    cfg=json.loads((d/"protocol.json").read_text());b=cfg["branches"]
    with gzip.open(d/"actions.npy.gz","rb") as f:
        h,g,x,y,xe,ye=[np.load(f,allow_pickle=False) for _ in range(6)]
    del g,x,xe
    order=h[:,0].argsort(kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0]).cumsum()]
    case_len=mem["length"].cpu().numpy()
    ptr=mem["first"].cpu().numpy()
    steps=np.concatenate([order[cuts[u+1]-case_len[i]:cuts[u+1]] for i,u in
                zip(groups,link[groups,1]*b+link[groups,2])])
    ix=np.arange(ptr[groups[0]],ptr[groups[-1]]+case_len[groups[-1]])
    if len(ix)!=len(steps) or (np.diff(groups)!=1).any():raise ValueError("memory mismatch")
    take=h[steps,3]>1;ix=ix[take];steps=steps[take]
    size=h[steps,3]
    base=(h[:,3].cumsum()-h[:,3])[steps]
    slices=np.r_[0,size.cumsum()]
    index=np.repeat(base-slices[:-1],size)+np.arange(slices[-1])
    acts=[]
    for j in range(0,len(index),65536):
        kk=index[j:j+65536]
        v=torch.as_tensor(np.concatenate((y[kk],ye[kk]),1),device="cuda")
        acts.append(encode_act(v).half())
    full=torch.cat(acts)
    picked=h[steps,5]
    entry=torch.as_tensor(slices[:-1]+picked,device="cuda")
    if not torch.equal(full[entry],mem["event"][torch.tensor(ix,device="cuda")]):raise ValueError("different episode")
    print("MENUS",d.name,len(ix),len(index),flush=True)
    return np.stack((ix,slices[:-1],size,picked,h[steps,7]),1),full

class Decoder(nn.Module):
    def __init__(self,d=112):
        super().__init__()
        def net(n):return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.scene=net(222);self.plan=net(190);self.op=net(190)
        self.time=nn.Embedding(4,d)
        self.seek=net(2*d);self.keys=net(d)
        self.plain=net(2*d);self.cross=net(4*d)
        self.match=nn.Linear(d,d,bias=False)
        self.priority=nn.Linear(d,1)
    def project(self,x,age):
        state=self.scene(x);clock=self.time(age)
        return torch.cat((state,clock),1)
    def address(self,x,age):
        return F.normalize(self.seek(self.project(x,age)),dim=1)
    def addresses(self,bank):
        return F.normalize(self.keys(self.plan(bank)),dim=1)
    def forward(self,x,age,plan,acts,mask):
        scene=self.project(x,age);future=self.plan(plan)
        prior=F.normalize(self.seek(scene),dim=1)
        key=F.normalize(self.keys(future),dim=1)
        s=scene[:,:future.shape[1]]
        joint=self.cross(torch.cat((scene,future,future*s),1))
        generic=self.plain(scene)
        encoded=self.op(acts)
        action=self.match(encoded);bias=self.priority(encoded).squeeze(2)
        plain=(action*generic[:,None]).sum(2)/6+bias
        conditioned=plain+(action*joint[:,None]).sum(2)/6
        return conditioned.masked_fill(mask,-1e5),plain.masked_fill(mask,-1e5),prior,key

def train(c):
    c.out.mkdir()
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    rng=np.random.default_rng(c.seed)
    cfg=json.loads((c.cases/"summary.json").read_text())
    if cfg["split"]!="train" or sha(c.cases/"cases.pt")!=cfg["model"] or sha(c.cases/"origins.npz")!=cfg["origins"]:
        raise ValueError("unsealed memory")
    m=torch.load(c.cases/"cases.pt",weights_only=True,map_location="cuda")
    with np.load(c.cases/"origins.npz",allow_pickle=False) as f:link=f["source"]
    offsets=[];acts=[];offset=0
    for j,s in enumerate(cfg["inputs"]):
        d=c.root/s["source"]
        if sha(d/"actions.npy.gz")!=s["data"] or json.loads((d/"protocol.json").read_text())["split"]!="train":
            raise ValueError("training-only menus")
        q,y=source_rows(d,m,link,np.flatnonzero(link[:,0]==j))
        q[:,1]+=offset;offset+=len(y);offsets.append(q);acts.append(y)
        save(c.job/"public.json",dict(phase="collect",generation=81,roots=j+1,requested=len(cfg["inputs"]),steps=offset))
    data=torch.cat(acts);del acts
    meta=np.concatenate(offsets)
    key=m["owner"][torch.as_tensor(meta[:,0],device="cuda")].cpu().numpy()
    # Train and diagnostics split entire deals, never individual steps.
    units,group=np.unique(link[:,:2],axis=0,return_inverse=True)
    mask=rng.permutation(len(units))%11==0
    dev=mask[group[key]]
    index=torch.as_tensor(meta,device="cuda").long()
    goals=outcomes(m)
    scale=goals[torch.as_tensor(~mask[group],device="cuda")].std(0,unbiased=False).clamp_min(.2)
    goals/=scale
    model=Decoder(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.0006,weight_decay=.015)
    ages=m["age"][index[:,0]].cpu().numpy()
    freq=m["freq"][m["code"]].cpu().numpy()[key]
    prob=np.maximum(1.,freq)**-.37
    train=np.flatnonzero(~dev);hard=train[meta[train,3]!=meta[train,4]]
    prob=prob[train]/prob[train].sum()
    def batch(ii):
        p=index[torch.tensor(ii,device="cuda")]
        ix=p[:,0]
        width=int(meta[ii,2].max())
        col=torch.arange(width,device="cuda")
        omit=col[None]>=p[:,2,None]
        action=data[(col[None]+p[:,1,None]).masked_fill(omit,0)]
        args=(standard(m["state"][ix],m["scale"]),m["age"][ix].long(),goals[m["owner"][ix]],
              standard(action,m["action_scale"]),omit)
        return args,p[:,3],p[:,4]
    for step in range(1,c.updates+1):
        ix=np.r_[rng.choice(train,size=c.batch*3//4,p=prob),rng.choice(hard,size=c.batch//4)]
        args,picked,_=batch(ix)
        out,base,q,v=model(*args)
        nce=F.cross_entropy(q@v.T*11.,torch.arange(len(ix),device="cuda"))
        loss=F.cross_entropy(out,picked)+.35*F.cross_entropy(base,picked)+.35*nce
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),3.)
        opt.step()
        if step%160==0 or step in (1,c.updates):
            print("DECODER",step,round(float(loss),4),round(float(nce),4),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=81,roots=step,requested=c.updates,steps=step))

    stats={}
    model.eval()
    with torch.inference_mode():
        # Only retrieved policies are deployable. The oracle column measures
        # the information in the historical outcome *if* the plan were known.
        # Never compare the oracle to a deployed policy as if it were playable.
        pool=torch.where(torch.as_tensor(~mask[group],device="cuda"))[0]
        keys=model.addresses(goals[pool])
        for t in range(4):
            chosen=np.flatnonzero(dev&(ages==t))
            chosen=chosen[np.argsort(meta[chosen,2])]
            if not len(chosen):continue
            tab=[]
            for j in range(0,len(chosen),96):
                args,y,base=batch(chosen[j:j+96])
                oracle,plain,q,_=model(*args)
                retrieve=pool[(q@keys.T).argmax(1)]
                live=model(args[0],args[1],goals[retrieve],args[3],args[4])[0]
                tab.append(torch.stack((oracle.argmax(1)==y,plain.argmax(1)==y,live.argmax(1)==y,base==y,
                                       (live.argmax(1)==y)&(base!=y),(live.argmax(1)!=y)&(base==y)),1))
            row=torch.cat(tab);a=row.long().sum(0).cpu().tolist()
            stats[str(t)]=dict(n=len(row),oracle=a[0],plain=a[1],retrieved=a[2],reference=a[3],added=a[4],lost=a[5])
            print("DIAGNOSTIC",t,stats[str(t)],flush=True)
    cfgout=dict(actor=m["actor"],rules=m["rules"],architecture="episode-conditioner-v1",
                cases=cfg["model"],width=c.width,code=sha(__file__),seed=c.seed,steps=c.updates)
    path=c.out/"conditioner.pt"
    torch.save(dict(cfgout,scale=scale.cpu(),state=model.state_dict(),optimizer=opt.state_dict(),
                    fit=pool.cpu()),path)
    save(c.out/"manifest.json",dict(cfgout,diagnostics=stats,weight=sha(path),training=int(len(train)),
         novel=len(hard),development=int(dev.sum())))
    print("MODEL",len(train),len(hard),sha(path),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=step,requested=step,steps=step))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("root","cases","out","job"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--batch",type=int,default=80)
    p.add_argument("--updates",type=int,default=3100);p.add_argument("--width",type=int,default=112)
    train(p.parse_args())

