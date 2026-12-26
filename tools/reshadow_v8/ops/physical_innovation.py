"""R133: learn a transition field from physically paired trajectories.
At inference only the current public action pair is available. The public
state residual across the next three turns and the outcome are training
targets. A separate head sees three sampled outcomes, never the actual
state or actual endpoint of that game. No reward for reaching a state.
"""
from pathlib import Path
import json,argparse,copy
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import save,sha
from proof_market import Proof
REV="physical-innovation-133"
def read(p):return json.loads(p.read_bytes())
def source(p,rev):
    a=read(p/'protocol.json');s=read(p/'summary.json')
    tape=s['tape']
    if a["split"]!="train" or a['version']!=rev or s["unknown"] or s["unchanged_mismatch"] or s["mulligan_difference"]:
        raise ValueError("only aligned train pairs")
    if (a["assignment"]!=sha(p/'assignment.json') or s["receipt"]!=sha(p/'arena/games.jsonl') or
        (tape if isinstance(tape,str)else tape["sha"])!=sha(p/'probe.npz')):
        raise ValueError("unverified records")
    return a,np.load(p/'probe.npz',allow_pickle=False)

class Bridge(nn.Module):
    def __init__(self,n=64):
        super().__init__()
        def block(i,o,dp):
            return nn.Sequential(nn.Dropout(dp),nn.Linear(i,o),nn.LayerNorm(o),nn.SiLU())
        # 351 invariant menu features and 8 predictions from the frozen
        # world policy. Model the conditional residual rather than state ID.
        self.scene=block(351,n,.15)
        self.options=nn.Sequential(block(n+8,n,.10),nn.Linear(n,3*24))
        self.clock=nn.Embedding(3,24)
        self.reveal=nn.Sequential(block(24,48,.06),nn.Linear(48,150))
        self.survive=nn.Linear(24,2)
        self.score=nn.Sequential(block(n+72+8,n,.18),nn.Linear(n,6))
    def forward(self,x,targets=False):
        s=self.scene(x[...,:351]);teacher=x[...,351:]
        paths=self.options(torch.cat((s,teacher),-1))
        out=self.score(torch.cat((s,teacher,paths),-1)).reshape(*x.shape[:-1],2,3)
        if not targets:return out
        projected=paths.reshape(-1,3,24)+self.clock.weight
        return out,self.reveal(projected),self.survive(projected)

def value(pool,z):
    w=torch.stack([m(z).softmax(-1)for m in pool],0)
    # Primary head predicts paired physical uplift; world forecasts support
    # it only as regularization, and need not prescribe the deployed action.
    x=w[...,0,2]-w[...,0,0]
    return x.mean(0)-.5*x.std(0,unbiased=False),w.mean(0)

def fit(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    a,full=source(c.live,"exposure-131")
    b,shadow=source(c.world,"terminal-jury-130")
    if (not all(a[k]==b[k]for k in ("proof","actor","finish","bank","rivals","clock","teacher") if k in b)
        or a["weights"]!=b["suffix"] or a["seed"]==b["seed"] or a["proof"]!=sha(c.proof)
        or a["proposer"]!=sha(Path(__file__).with_name("opportunity_exposure.py"))):
        raise ValueError("unrelated sources")
    meta=dict(version=REV,driver=sha(__file__),seed=c.seed,proof=sha(c.proof),live=a,world=b,
        receipts=[sha(p/"summary.json")for p in (c.live,c.world)])
    h=full["h"];r=full["payoffs"];n=len(h);m=len(shadow["h"])
    assert len(np.unique(h[:,0]//2))==n and (h[:,0]//2<len(r)).all()and n>=2000
    x=torch.as_tensor(np.r_[full["x"],shadow["x"]],device="cuda").float()
    if x.shape!=(n+m,351)or not torch.isfinite(x).all():raise ValueError("schema")
    pre=torch.load(c.proof,map_location="cpu",weights_only=True)
    assert a["clock"]==pre["info"]["clock"] and a["teacher"]==pre["info"]["teacher"]
    with torch.no_grad():
        q=[]
        for st in pre["states"]:
            model=Proof(351,pre["info"]["width"]);model.load_state_dict(st)
            q.append(model.cuda().eval()(x).sigmoid())
        prior=torch.stack(q).mean(0)
        assert torch.allclose(prior[:n],torch.as_tensor(full["pred"][:,4:],device="cuda"),atol=.035,rtol=.1)
        x=torch.cat((x,prior),-1)
    # One physical intervention per opening. Future token supervision is
    # available only at matching own-turn boundaries, never imputed as zero.
    delta=(r[:,1]-r[:,0])[h[:,0]//2]
    votes=shadow["votes"]
    assert(votes[:,0]==3).all()and(votes[:,1:4].sum(1)==3).all()
    outcome=np.stack([np.maximum(-delta,0),1-np.abs(delta),np.maximum(delta,0)],1)
    target=torch.as_tensor(np.r_[outcome,votes[:,[2,3,1]]/3],device="cuda").float()
    arm=torch.arange(n+m,device="cuda")
    gate=(arm>=n).long()
    g=np.random.default_rng(c.seed^757331)
    part=np.r_[g.permutation(n)%8,g.permutation(m)%8]
    group=lambda mask:torch.as_tensor(np.flatnonzero(mask),device="cuda")
    a0=group(part[:n]<6);a1=group(part[n:]<6)+n
    val=group(part[:n]==6)
    held=group(part[:n]==7)
    tr=torch.cat((a0,a1))
    center=x[tr].mean(0);scale=x[tr].std(0).clamp_min(.002)
    x=((x-center)/scale).clamp(-5,5)
    raw=torch.as_tensor(full["future"],device="cuda").float()
    avail=torch.as_tensor(full["available"],device="cuda").transpose(1,2).float()
    mask=avail.prod(-1)
    change=(raw[:,1]-raw[:,0])*mask[...,None]
    unit=(change[a0].square().sum((0,1))/mask[a0].sum().clamp_min(1)).sqrt().clamp_min(.008)
    change=(change/unit).clamp(-4,4)
    chosen=[];models=[];states=[]
    print("TRANSITIONS",n,m,len(a0),mask.sum(0).tolist(),float(delta.sum()),flush=True)
    for member in range(4):
        seed=c.seed+512*member;torch.manual_seed(seed)
        net=Bridge().cuda()
        opt=torch.optim.AdamW(net.parameters(),lr=.0015,weight_decay=.035)
        sch=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=6e-5)
        best=1e8;pick=None
        for step in range(1,c.steps+1):
            net.train()
            live=a0[torch.randint(len(a0),(224,),device="cuda")]
            hypoth=a1[torch.randint(len(a1),(112,),device="cuda")]
            k=torch.cat((live,hypoth))
            y,world,length=net(x[k],True)
            logp=y[torch.arange(len(k),device="cuda"),gate[k]].log_softmax(-1)
            loss=-(target[k]*logp).sum(-1)
            state=(F.smooth_l1_loss(world[:len(live)],change[live],reduction="none").mean(-1)*mask[live]).sum()/mask[live].sum().clamp_min(1)
            limit=F.binary_cross_entropy_with_logits(length[:len(live)],avail[live])
            total=loss[:len(live)].mean()+.32*loss[len(live):].mean()+.52*state+.17*limit
            if not torch.isfinite(total):raise ValueError("nonfinite")
            opt.zero_grad(set_to_none=True);total.backward();nn.utils.clip_grad_norm_(net.parameters(),1.5)
            opt.step();sch.step()
            if step%50==0:
                net.eval()
                with torch.no_grad():
                    lp=net(x[val])[:,0].log_softmax(-1)
                    err=-(lp*target[val]).sum(-1).mean().item()
                if err<best:
                    best=err
                    pick=copy.deepcopy(dict(state=net.state_dict(),optimizer=opt.state_dict(),scheduler=sch.state_dict(),
                         nll=err,step=step,seed=seed,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state()))
                save(c.job/"public.json",dict(generation=75,phase="learn",roots=member*c.steps+step,requested=c.steps*4,workers=1))
        net.load_state_dict(pick['state']);models.append(net.eval())
        states.append(pick);chosen.append(pick['step'])
    with torch.no_grad():v,_=value(models,x[:n]);v=v.cpu().numpy()
    def metric(k,cut):
        take=k[v[k]>=cut]
        d=delta[take]
        return dict(acts=len(take),net=float(d.sum()),better=int((d>0).sum()),worse=int((d<0).sum()),
            lower=float(d.sum()-1.64*np.linalg.norm(d)),early=int((h[take,1]<=4).sum()))
    m1,m2=val.cpu().numpy(),held.cpu().numpy()
    choices=[float(t)for t in np.quantile(v[m1],[.7,.8,.88,.92,.96,.98])]
    cut=max(choices,key=lambda z:metric(m1,z)["lower"])
    diag=metric(m2,cut);fit=metric(m1,cut)
    # One bounded exploratory physical pilot may be justified even when
    # an internal split is noisy. No release decision uses these estimates.
    effect=bool(diag["net"]>=0 and fit["net"]>0 and fit['acts']>=12)
    w=c.out/"policy.pt";j=c.out/"restart.pt"
    torch.save(dict(metadata=meta,weights=[e["state"]for e in states],cut=cut,center=center,scale=scale),w)
    torch.save(dict(metadata=meta,members=states,cut=cut,center=center,scale=scale,unit=unit),j)
    summary=dict(version=REV,trial=effect,sha=sha(w),restart=sha(j),validation=fit,diagnostic=diag,
        selected=chosen,threshold=cut,physical=n,worlds=m*3,steps=c.steps*4,qualified=False,
        matched=mask.sum(0).tolist(),live_net=float(delta.sum()),train=[int(len(a0)),int(len(a1))])
    save(c.out/"summary.json",summary)
    print("BRIDGE",summary,flush=True)
    save(c.job/"public.json",dict(generation=75,phase="done",roots=4*c.steps,requested=4*c.steps,workers=1))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","live","world","proof"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,default=449301301);p.add_argument("--steps",type=int,default=700)
    fit(p.parse_args())
