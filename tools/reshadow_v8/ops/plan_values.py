"""Compress multi-turn counterfactual planning into a neural policy.

Each public disagreement has six prices: two legal launches crossed with
three reactive continuations. Scores come only from common-world engine
self-play. Per-world private information, object identities, actual future
observations and all post-hoc skill counts are absent from the input.
"""
from pathlib import Path
import argparse,json
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np
from wave import save,sha
from finish_sequence import anonymous,block

VERSION="public-program-values-v1"

def visible(g,z,moves,scores,mask,pair):
    r=torch.arange(len(g),device=g.device)
    q=anonymous(moves.half().float())
    logits=scores.half().float().masked_fill(mask,-1.e4)
    cnt=(~mask).sum(1,keepdim=True)
    summary=q.masked_fill(mask[:,:,None],0.).sum(1)/cnt.clamp_min(1)
    public=torch.cat((g[:,:15].half().float(),z.half().float(),summary,cnt.float().log()),1)
    chosen=q[r[:,None],pair]
    relative=logits.gather(1,pair)-logits.amax(1,keepdim=True)
    chance=logits.softmax(1).gather(1,pair)
    return public,torch.cat((chosen,relative[:,:,None].clamp(-8,0),chance[:,:,None]),2)

def source(root,c):
    read=lambda a:json.loads((root/a).read_text())
    p,s,d=read("protocol.json"),read("summary.json"),read("arena/design.json")
    if not (p["split"]=="train" and p["learn_live"] and p["renew"] and p["portfolio"] and p["merge"]
         and p["exchange"] and p["bridge_goal"] and d["training_critic"] and p["seed"]==d["seed"]
         and p["bank"]==c.rules and p["weights"]==sha(c.init) and not p["evidence"]
         and s["unknown"]==s["incomplete"]==0 and s["complete"]==s["deals"]
         and s["receipt"]==sha(root/"arena/games.jsonl") and s["teacher"]["file"]==sha(root/"playbook.npz")):
        raise ValueError("not a closed natural training stream: "+root.name)
    revised=bool(p.get("harvest"))
    if revised and p["harvest"]!=sha(c.harvest):raise ValueError("different continuation")
    ballots={}
    with (root/"arena/games.jsonl").open() as f:
        for line in f:
            v=json.loads(line);i=v["id"]
            reviews=v["ballot"]["reviews"]
            changed=sum(int(k["accept"]) for k in reviews)
            for offer in reviews:
                key=i,offer["turn"]
                if key in ballots or len(offer["advantages"])!=6 or offer["coverage"]!=3:
                    raise ValueError("incomplete common-world vote")
                ballots[key]=(offer,changed)
    with np.load(root/"playbook.npz",allow_pickle=False) as a:
        h=a["h"].astype(int);index=np.flatnonzero(h[:,7]>0)
        if len(index)!=len(ballots):raise ValueError("missing question")
        rows=h[index];points=a["outcome"]
        starts=np.r_[0,h[:,3].cumsum()[:-1]][index]
        moves=a["y"];scores=a["p"]
        g=a["g"];z=a["a"]
    all_decisions=[]
    # Ragged legal menus are packed only for the queried rows.
    for seq in np.array_split(np.argsort(rows[:,3]),1+len(rows)//512):
        if not len(seq):continue
        width=rows[seq,3]
        pad=np.arange(width.max())[None]>=width[:,None]
        r=starts[seq,None]+np.arange(width.max())[None]
        r[pad]=0
        imp=rows[seq][:,[4,6]]
        y,m=visible(*map(torch.as_tensor,(g[index[seq]],z[index[seq]],moves[r],scores[r],pad,imp)))
        all_decisions.append((seq,y.half().numpy(),m.half().numpy()))
    order=np.argsort(np.concatenate([u[0] for u in all_decisions]))
    feat,pair=[np.concatenate([q[j] for q in all_decisions])[order] for j in (1,2)]
    labels=[]
    for hrow in rows:
        i,t=hrow[:2]
        o,changes=ballots[(i,t)]
        if (o["initial"],o["alternative"])!=(hrow[4],hrow[6]):
            raise ValueError("proposal alignment")
        # Terminal difference is a calibration auxiliary only on physical
        # deals where a single complete program was accepted. It is never
        # a substitute score for other actions or for later unseen siblings.
        only=int(changes==1 and o["accept"])
        labels.append([*o["advantages"],*o["uncertainty"],o["program"],only,
                       .5*float(int(points[i])-int(points[i^1]))])
    labels=np.asarray(labels,np.float32)
    test=np.random.default_rng(p["seed"]+58061).permutation(s["deals"])%5==0
    hold=test[rows[:,0]//2]
    # Each opening gets at most one vote per optimization epoch in expectation.
    mass=1./np.bincount(rows[:,0]//2,minlength=len(test))[rows[:,0]//2]
    record=dict(name=root.name,prior=not revised,roots=len(test),offers=len(rows),held=int(hold.sum()),
          accepted=int((labels[:,12]>0).sum()),singles=int(labels[:,13].sum()),sha=s["teacher"]["file"])
    return dict(public=feat,pair=pair,labels=labels,hold=hold,weight=mass,
              dynamic=np.full(len(hold),int(revised),dtype=np.int64)),record

class PlanValues(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.state=block(374,d)
        self.item=block(168,d)
        self.context=block(d*4,d)
        self.law=nn.Embedding(2,d)
        self.term=nn.Embedding(3,d)
        self.joint=block(7*d,d)
        self.out=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.12),nn.Linear(d,4))
        self.register_buffer("duration",torch.tensor([0,0,1,1,2,2]))
        self.register_buffer("choice",torch.tensor([0,1,0,1,0,1]))
        self.register_buffer("mu",torch.zeros(374))
        self.register_buffer("scale",torch.ones(374))
        self.register_buffer("center",torch.zeros(168))
        self.register_buffer("width",torch.ones(168))
    def initialize(self,state,pair):
        self.mu.copy_(state.mean(0));self.scale.copy_(state.std(0).clamp_min(.05))
        self.center.copy_(pair.mean((0,1)));self.width.copy_(pair.std((0,1)).clamp_min(.05))
    def forward(self,state,pair,condition):
        s=self.state(((state-self.mu)/self.scale).clamp(-4,4))
        m=self.item(((pair-self.center)/self.width).clamp(-4,4))
        h=self.context(torch.cat((s,m[:,0],m[:,1]-m[:,0],self.law(condition)),1))
        move=m[:,self.choice];other=m[:,1-self.choice]
        q=self.term(self.duration)[None].expand_as(move)
        common=h[:,None].expand_as(move)
        z=self.joint(torch.cat((common,move,move-other,q,q*move,h[:,None]*q,h[:,None]*move),-1))
        estimates=self.out(z)
        payoff=estimates[:,:,0]-estimates[:,:1,0]
        return payoff,estimates[:,:,1],estimates[:,:,2],estimates[:,:,3]

def loss(net,s,x,regime,y):
    utility,uncertainty,accept,correction=net(s,x,regime)
    prior=y[:,:6];noise=y[:,6:12]
    action=y[:,12].long()
    reward=y[:,14]
    transform=torch.asinh(prior/.085)
    risk=torch.asinh(noise/.085)
    evidence=1./(1.+noise*5.)
    regression=F.smooth_l1_loss(utility,transform,beta=1.,reduction="none")
    sigma=F.smooth_l1_loss(uncertainty,risk,beta=.8)
    target=torch.softmax((transform-.55*risk)*1.4,1)
    q=((utility-.55*uncertainty).log_softmax(1)*(-target)).sum(1).mean()
    classify=F.cross_entropy(accept,action,reduction="none")
    weight=torch.where(action>0,1.,.5)
    played=correction.gather(1,action[:,None]).squeeze(1).tanh()
    extra=((played-reward).square()*y[:,13]).sum()/y[:,13].sum().clamp_min(1.)
    return (regression*evidence).mean()+.15*sigma+.25*q+.28*(weight*classify).mean()+.10*extra

def projected(nets,state,pair):
    flag=torch.ones(len(state),dtype=torch.long,device=state.device)
    pred=[]
    for model in nets:
        q,sigma,accept,w=model(state,pair,flag)
        risk=sigma.clamp_min(0.)
        score=q-.34*risk+.08*(accept-accept[:,:1])+.12*w.tanh()
        score[:,0]=0.
        pred.append(score)
    a=torch.stack(pred,2)
    return a.mean(2),a.std(2,correction=0)
def choose(avg,uncertainty,margin,risk):
    val=avg-uncertainty*risk
    high,choice=val.max(1)
    return torch.where(high>margin,choice,0)

class Controller:
    def __init__(self,c,bank):
        q=torch.load(c.values,map_location="cuda",weights_only=True)
        if (q["version"]!=VERSION or q["source"]!=sha(__file__) or
          q["anchor"]!=sha(c.init) or q["bridge"]!=sha(c.route) or q["program"]!=sha(c.harvest)
          or q["bank"]!=bank.rules_hash):
            raise ValueError("mismatched policy language")
        self.nets=[];self.margin=q["cut"];self.risk=q["risk"]
        for state in q["models"]:
            net=PlanValues(q["width"]).eval().cuda();net.load_state_dict(state);self.nets.append(net)
    def __call__(self,g,z,moves,scores,mask,pair):
        scene,items=visible(g,z,moves,scores,mask,pair)
        mean,spread=projected(self.nets,scene,items)
        return choose(mean,spread,self.margin,self.risk),mean,spread

@torch.inference_mode()
def inspect(nets,o,mask):
    ids=torch.where(mask)[0]
    mean,spread=map(torch.cat,zip(*(projected(nets,o["public"][i].float(),o["pair"][i].float()) for i in ids.split(512))))
    labels=o["labels"][ids]
    mu=labels[:,:6];std=labels[:,6:12]
    def value(choice):
        r=torch.arange(len(choice),device=choice.device)
        effect=mu[r,choice];error=std[r,choice]
        prior=labels[:,12].long()
        solo=((prior==choice)&(labels[:,13]>0))
        noisy=torch.sqrt(effect.square().sum())
        return dict(changed=int((choice!=0).sum()),accepted=int(((choice!=0)&(choice==prior)).sum()),
          programs=torch.bincount(choice,minlength=6).tolist(),joint=int((choice>=2).sum()),
          value=float(effect.sum()),robust=float(effect.sum()-.25*error.sum()-noisy),
          physical=int(solo.sum()),physical_score=float(labels[solo,14].sum()))
    cases=[]
    for cut,risk in ((.0,.0),(.03,.25),(.075,.5),(.125,.8),(.18,1.)):
        pred=choose(mean,spread,cut,risk)
        cases.append(dict(cut=cut,risk=risk,**value(pred)))
    reference=value(labels[:,12].long())
    winner=max(cases,key=lambda o:o["robust"])
    return dict(n=len(ids),evidence=reference,scored=cases,choice=winner)

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed+99231)
    c.out.mkdir();c.rules=json.loads((c.streams[0]/"protocol.json").read_text())["bank"]
    def report(phase,done,total,x=None):
        values=dict(generation=6,phase=phase,roots=done,requested=total,steps=done)
        if x is not None:values.update(loss=x,batches=done)
        save(c.job/"public.json",values)
    save(c.out/"protocol.json",dict(version=VERSION,seed=c.seed,split="train",optimizers=c.members,
            batch=c.batch,steps=c.steps,dimensions=c.width,origin=sha(c.init),bridge=sha(c.route),
            language=sha(c.harvest),fold="physical opening, held 1/5",source=sha(__file__)))
    rows=[];provenance=[];used=set()
    for i,root in enumerate(c.streams):
        z,stat=source(root,c)
        if stat["sha"] in used:raise ValueError("duplicate source")
        used.add(stat["sha"]);rows.append(z);provenance.append(stat)
        report("collect",i+1,len(c.streams))
        print("VALUE-SET",stat["name"],stat["offers"],stat["accepted"],flush=True)
    o={k:torch.tensor(np.concatenate([item.pop(k) for item in rows]),device="cuda") for k in tuple(rows[0])}
    train=~o["hold"];dynamic=o["dynamic"]>0
    old=torch.where(train&~dynamic)[0].cpu().numpy();fresh=torch.where(train&dynamic)[0].cpu().numpy()
    held=dynamic&~train
    if any(len(g)<100 for g in (old,fresh)) or int(held.sum())<100:raise ValueError("support too small")
    nets=[];optima=[]
    for i in range(c.members):
        net=PlanValues(c.width).cuda().train()
        net.initialize(o["public"][train].float(),o["pair"][train].float())
        opt=torch.optim.AdamW(net.parameters(),lr=c.rate,weight_decay=.04,fused=True)
        sched=torch.optim.lr_scheduler.OneCycleLR(opt,c.rate,total_steps=c.steps,pct_start=.09)
        def weights(group):
            p=o["weight"][group].cpu().numpy()
            return p/p.sum()
        ps=weights(old),weights(fresh)
        # Independent member bags. Old trajectories teach abstract plan
        # geometry, then increasingly use the current response executor.
        schedule=np.linspace(.76,.14,c.steps)
        for k in range(c.steps):
            n=int(c.batch*schedule[k])
            idx=np.r_[rng.choice(old,n,p=ps[0]),rng.choice(fresh,c.batch-n,p=ps[1])]
            opt.zero_grad(set_to_none=True)
            z=torch.as_tensor(idx,device="cuda")
            with torch.autocast("cuda",dtype=torch.bfloat16):
                err=loss(net,o["public"][z].float(),o["pair"][z].float(),o["dynamic"][z],o["labels"][z])
            err.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            opt.step();sched.step()
            if k%175==0 or k==c.steps-1:
                current=i*c.steps+k+1
                v=round(float(err),6)
                report("train",current,c.members*c.steps,v)
                print("LEARN",current,c.members*c.steps,v,flush=True)
        nets.append(net.eval());optima.append((opt.state_dict(),sched.state_dict()))
    metrics=inspect(nets,o,held)
    pick=metrics["choice"]
    path=c.out/"values.pt"
    torch.save(dict(version=VERSION,source=sha(__file__),seed=c.seed,width=c.width,models=[v.state_dict() for v in nets],
           bank=c.rules,anchor=sha(c.init),bridge=sha(c.route),program=sha(c.harvest),
           cut=pick["cut"],risk=pick["risk"]),path)
    state=c.out/"fit.pt"
    torch.save(dict(optimizer=optima,random=rng.bit_generator.state,torch_rng=torch.get_rng_state(),
               cuda_rng=torch.cuda.get_rng_state(),checkpoint=sha(path)),state)
    stat=dict(sources=provenance,rows=len(train),training=int(train.sum()),old=len(old),current=len(fresh),
              decisions=int(held.sum()),held=metrics,parameters=sum(p.numel() for p in net.parameters()),
              steps=c.members*c.steps,sha=sha(path),fit=sha(state))
    save(c.out/"summary.json",stat);print("FINAL",pick,flush=True)
    report("done",c.members*c.steps,c.members*c.steps,v)
if __name__=="__main__":
    a=argparse.ArgumentParser()
    for name in ("job","out","init","route","harvest"):a.add_argument("--"+name,type=Path,required=True)
    for key in ("steps","width","seed","batch","members"):a.add_argument("--"+key,type=int,required=True)
    a.add_argument("--streams",nargs="+",type=Path,required=True)
    a.add_argument("--rate",type=float,default=7e-4)
    train(a.parse_args())
