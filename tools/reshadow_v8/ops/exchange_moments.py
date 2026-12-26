"""Expected value of keeping arbitrary PUBLIC sets at a natural mulligan.

A hand is represented by the first three elementary symmetric polynomials
of learned card features. Both replacements and the first normal draw can
therefore be integrated exactly, without looking at any actual draw. All
inputs to rank() exist before the first choice. A separately observed hand
is used as an auxiliary training target, never to choose the replacement.
"""
from pathlib import Path
import argparse, json, math
from itertools import product, combinations
import numpy as np
import torch
from torch import nn
from wave import sha,save

VER="exchange-moments-v1"
TERMS=tuple((a,b,c) for k in (1,2,3) for a,b,c in product(range(k+1),repeat=3) if a+b+c==k)

def falling(n,k):
    return 0 if k>n else math.prod(range(n-k+1,n+1))

def probability(n,r,d,a,b):
    # Fix a particular set of a unseen and b returned items. Of the a,
    # precisely j are selected in the exchange, and the remaining a-j
    # together with all b must enter in the subsequent normal draw.
    return sum(math.comb(a,j)*falling(r,j)*falling(n-r,a-j)/falling(n,a)
               *falling(d,a-j+b)/falling(n,a-j+b) for j in range(a+1))

def coefficients(n=36):
    w=np.zeros((5,4,len(TERMS),3),np.float64)
    for r,d in product(range(5),range(1,4)):
        mass=np.zeros(3)
        for i,(a,b,c) in enumerate(TERMS):
            k=a+b+c
            p=probability(n,r,d,a,b)
            mass[k-1]+=p*math.comb(n,a)*math.comb(r,b)*math.comb(4-r,c)
            w[r,d,i,k-1]=p/math.sqrt(math.comb(4+d,k))
        assert np.allclose(mass,[math.comb(4+d,k) for k in (1,2,3)])
    return torch.tensor(w,dtype=torch.float32)

def exact_check():
    # On a tiny deck include each legal way of drawing a replacement and
    # drawing again; test labelled subsets, not just total hand size.
    n=6
    errors=[]
    for r,d in product(range(5),range(1,4)):
        u=set(range(n));ret=set(range(n,n+r))
        hands=[set(ex)|set(z) for ex in combinations(range(n),r)
               for z in combinations(sorted((u-set(ex))|ret),d)]
        for a,b,c in TERMS:
            if b>r or c>4-r:continue
            wanted=set(range(a))|set(range(n,n+b))
            fraction=sum(wanted<=s for s in hands)/len(hands)
            errors.append(abs(fraction-probability(n,r,d,a,b)))
    if max(errors)>1e-12:raise ValueError("incorrect integration")
    return dict(checks=len(errors),error=max(errors))

def symmetric(p):
    s,t,u=p.chunk(3,-1)
    return torch.stack((torch.ones_like(s),s,.5*(s*s-t),(s**3-3*s*t+2*u)/6),-2)

def powers(h):
    s=h*h
    return torch.cat((h,s,s*h),-1)

class Moments(nn.Module):
    def __init__(self,width):
        super().__init__()
        self.embed=nn.Sequential(nn.Linear(33,width),nn.LayerNorm(width),nn.SiLU(),
                                 nn.Linear(width,width),nn.SiLU())
        self.context=nn.Sequential(nn.Linear(width+2,width),nn.SiLU(),nn.Linear(width,width))
        self.cell=nn.Sequential(nn.Linear(2*width,width),nn.SiLU(),nn.Linear(width,width),nn.Tanh())
        self.read=nn.Linear(3*width,1,bias=False)
        self.register_buffer("coeff",coefficients())
        self.register_buffer("selector",torch.tensor(TERMS,dtype=torch.long).T.contiguous())

    def token(self,full,seat,draw):
        x=self.embed(full)
        c=self.context(torch.cat((x.mean(1),seat[:,None].float(),draw[:,None]/3),1))
        z=self.cell(torch.cat((x,c[:,None].expand(-1,40,-1)),2))
        # The centering population is the full PUBLIC known multiset,
        # independent of the replacement chosen and of the actual draw.
        avg=z.mean(1,keepdim=True)
        return z-avg,(c,avg)

    def prior(self,z,remove,draw):
        p=powers(z)
        z0=symmetric(p[:,4:].sum(1,keepdim=True))
        r=torch.bmm(remove.float(),p[:,:4])
        k=p[:,:4].sum(1,keepdim=True)-r
        ur,rr,kr=self.selector.unbind()
        features=(z0.index_select(2,ur)*symmetric(r).index_select(2,rr)*
                  symmetric(k).index_select(2,kr))
        coeff=self.coeff[remove.long().sum(-1),draw[:,None]]
        # Linear functional of exact expected hand statistics.
        x=coeff.transpose(-2,-1)@features
        return self.read(x.flatten(-2)).squeeze(-1)

    def rank(self,full,seat,draw,remove):
        z,_=self.token(full,seat,draw)
        return self.prior(z,remove,draw)

    def forward(self,full,seat,draw,remove,actual,count):
        z,(c,avg)=self.token(full,seat,draw)
        q=self.prior(z,remove,draw)
        x=self.embed(actual)
        u=self.cell(torch.cat((x,c[:,None,None,:].expand_as(x)),-1))-avg[:,None]
        mask=torch.arange(actual.size(2),device=actual.device)[None,None]<count[:,:,None]
        actual_stats=symmetric(powers(u*mask[:,:,:,None]).sum(2))[:,:,1:]
        num=(4+draw).float()
        scale=torch.stack((num,.5*num*(num-1),num*(num-1)*(num-2)/6),1).rsqrt()
        posterior=self.read((actual_stats*scale[:,None,:,None]).flatten(-2)).squeeze(-1)
        return q,posterior

def centered(p):
    return p-p.mean(1,keepdim=True)

def fit(c):
    torch.set_num_threads(1)
    proof=exact_check()
    src=c.input
    s=json.loads((src/"summary.json").read_text())
    p=json.loads((src/"protocol.json").read_text())
    if (p["split"]!="train" or p["branches"]!=16 or p["solver"] or
        s["data"]!=sha(src/"natural_openings.npz") or s["receipt"]!=sha(src/"arena/games.jsonl")):
        raise ValueError("requires a sealed matrix of training openings")
    c.out.mkdir()
    n=s["complete"];rng=np.random.default_rng(c.seed)
    if n<1024:raise ValueError("too few complete groups")
    with np.load(src/"natural_openings.npz",allow_pickle=False) as data:
        ok=data["complete"]
        full,first,draw,remove,actual,size=[
            torch.as_tensor(data[k][ok],device="cuda",dtype=dtype)
            for k,dtype in zip(("full","first","draw","remove","observed","size"),
                               (torch.float,torch.long,torch.long,torch.bool,torch.float,torch.long))]
        score=data["score"][ok];panel=data["panel"][ok];base=data["opening"][ok].astype(int)
        arm=data["peer"][ok]
    outcome=torch.tensor(score,device="cuda",dtype=torch.float32)
    # None of the games for a deal may be in a different partition. Use
    # independent split randomness; no features based on a deck or rival.
    split=rng.permutation(n)%4
    save(c.out/"protocol.json",dict(version=VER,origin=s["data"],rules=p["bank"],parent=p["direct"],
            source=sha(__file__),seed=c.seed,folds=4,width=c.width,steps=c.steps,groups=n,check=proof,
            decision="trial only if paired net >1.65*root scale vs frozen and >0 vs previous prior",
            labels="actual terminal only; observation of first turn used on train folds only"))
    states=[];resume=[];q=np.zeros((n,16),"f");post=q.copy()
    samples=[]
    for fold in range(4):
        torch.manual_seed(c.seed+fold)
        train=torch.as_tensor(np.flatnonzero(split!=fold),device="cuda")
        ids=torch.as_tensor(np.flatnonzero(split==fold),device="cuda")
        model=Moments(c.width).cuda()
        opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.025)
        decay=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=c.steps,eta_min=.00018)
        for i in range(c.steps):
            b=train[torch.randint(len(train),(96,),device="cuda")]
            pred,real=model(full[b],first[b],draw[b],remove[b],actual[b],size[b])
            target=centered(outcome[b])
            keep=(size[b]==(4+draw[b,None])).all(1)
            err=(centered(pred)-target).square().mean(1)
            aux=(centered(real)-target).square().mean(1)
            loss=(err+1.25*aux*keep.float()).mean()
            opt.zero_grad(set_to_none=True);loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),1)
            opt.step();decay.step()
            if i%120==0 or i+1==c.steps:
                samples.append((fold,i+1,float(err.mean().detach()),float(aux.mean().detach())))
                save(c.job/"public.json",dict(generation=fold+1,phase="train",roots=fold*c.steps+i+1,
                    requested=4*c.steps,steps=fold*c.steps+i+1))
        model.eval()
        with torch.no_grad():
            a=model.rank(full[ids],first[ids],draw[ids],remove[ids])
            # Estimate diagnostic value of the unobserved first draw ONLY
            # after saving the actual public forecast, never for ranking.
            q[split==fold]=a.cpu().numpy()
            _,d=model(full[ids],first[ids],draw[ids],remove[ids],actual[ids],size[ids])
            post[split==fold]=d.cpu().numpy()
        states.append({k:v.detach().cpu() for k,v in model.state_dict().items()})
        resume.append(dict(optimizer=opt.state_dict(),scheduler=decay.state_dict(),rng=torch.cuda.get_rng_state()))
        print("FOLD",fold,round(samples[-1][2],5),round(samples[-1][3],5),flush=True)
    if not np.isfinite(q).all() or not np.isfinite(post).all():raise ValueError("invalid outputs")
    rows=np.arange(n)
    risk=np.minimum(panel[:,:,1].clip(max=.5),panel[:,:,2])
    old=np.where(risk.max(1)>0,risk.argmax(1),base)
    new=q.argmax(1)
    def paired(w,ref):
        d=score[rows,w]-score[rows,ref]
        return dict(up=int((d>0).sum()),down=int((d<0).sum()),change=int((w!=ref).sum()),
            net=float(d.sum()),scale=float(np.sqrt(d@d)),rivals=[float(d[arm==v].sum()) for v in range(4)],
            folds=[float(d[split==v].sum()) for v in range(4)])
    def diagnostics(s):
        p=s-s.mean(1,keepdims=True)
        g=score-score.mean(1,keepdims=True)
        a,b=np.triu_indices(16,1)
        e=np.sign(p[:,a]-p[:,b])*np.sign(g[:,a]-g[:,b])
        return dict(err=float(np.mean((p-g)**2)),right=int((e>0).sum()),wrong=int((e<0).sum()),
               tied=int(((e==0)&(g[:,a]!=g[:,b])).sum()),scatter=float(np.mean(p**2)))
    test=paired(new,base);other=paired(new,old)
    go=bool(test["net"]>1.65*test["scale"] and other["net"]>0)
    bundle=dict(version=VER,width=c.width,states=states,source=sha(__file__),data=s["data"],rules=p["bank"],
        direct=p["direct"],sequence=p["sequence"],prior=p["prior"],trial=go)
    torch.save(bundle,c.out/"exchange.pt")
    torch.save(dict(resume=resume,steps=c.steps),c.out/"restart.pt")
    np.savez_compressed(c.out/"decisions.npz",split=split,public=q,posterior=post,base=base,old=old,new=new)
    report=dict(groups=n,prior=paired(old,base),proposed=test,versus_prior=other,
                posterior_diagnostic=diagnostics(post),prediction=diagnostics(q),reference=diagnostics(panel[:,:,0]),
                exact=proof,trial=go,parameters=sum(x.numel() for x in model.parameters()),
                sha=sha(c.out/"exchange.pt"),restart=sha(c.out/"restart.pt"),samples=samples)
    save(c.out/"summary.json",report);print("EXCHANGE",test,other,go,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("input","out","job"):p.add_argument("--"+x,type=Path,required=True)
    for x in ("seed","steps","width"):p.add_argument("--"+x,type=int,required=True)
    fit(p.parse_args())
