"""Ordered public plans: predict the fate of each visible object and
interactions between pairs, then attend to those predicted plans when
choosing an immediate action. Only public pre-move lanes are available
in forward(). Realized links occur exclusively in training losses.
"""
from pathlib import Path
import argparse,json,math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save

def block(n,d):
    return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))

def visible(g,x,pad):
    mask=(x[:,:,0]>0)&(x[:,:,1]>0)&~pad
    at=mask.long().cumsum(1)-1
    r,c=torch.where(mask)
    slots=torch.full((len(x),10),-1,dtype=torch.long,device=x.device)
    slots[r,at[r,c]]=c
    return slots

def public_menu(y):
    # No ordinal, card ID, hash or opaque index. Pointers are used only
    # once, to gather the corresponding visible subject's forecast.
    return torch.cat((y[...,:12],y[...,15:33],y[...,34:85],y[...,86:137],y[...,138:]),-1)

def hand_tokens(x,slot):
    row=torch.arange(len(x),device=x.device)
    tokens=x[row[:,None],slot.clamp_min(0)]
    return torch.cat((tokens[:,:,:17],tokens[:,:,18:]),2).masked_fill((slot<0)[:,:,None],0.)

class Agenda(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.width=d
        self.norm=nn.LayerNorm(192)
        self.scene=block(15+192,d)
        self.token=block(51,d)
        self.context=block(3*d,d)
        self.subject=block(166,d)
        self.link=block(3*d,d//2)
        self.order=nn.Linear(d//2,8)
        self.reply=block(d+d//2,d)
        self.fate=nn.Linear(d,6+4+5)
        self.object=block(d+15+8,d)
        self.null=nn.Parameter(torch.zeros(1,1,d))
        self.query=block(2*d,d)
        self.read=block(5*d,d)
        self.action=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.1),nn.Linear(d,4,bias=False))
        # Margin corrections begin at zero. Predict a distinct action prior
        # and learned continuations for the same underlying public state.
        nn.init.zeros_(self.action[-1].weight)
    def forward(self,g,actor,hand,slot,y):
        ctx=self.scene(torch.cat((g[:,:15],self.norm(actor)),1))
        v=self.token(hand)
        s=ctx[:,None].expand_as(v)
        token=self.context(torch.cat((s,v,v*s),2))
        exists=slot>=0
        pair=exists[:,None,:]&exists[:,:,None]
        pair=pair&~torch.eye(10,dtype=torch.bool,device=g.device)[None]
        # Pair scores are not a hand-crafted combo test: same turn in
        # either order, simultaneous, different turns or one unused.
        left=token[:,:,None,:].expand(-1,-1,10,-1)
        right=token[:,None,:,:].expand(-1,10,-1,-1)
        rel=self.link(torch.cat((left,right,left*right),3))
        order=self.order(rel)
        def pool(z):
            active=pair[:,:,:,None].float()
            return (active*z).sum(2)/active.sum(2).clamp_min(1.)
        fused=self.reply(torch.cat((token,pool(rel)),2))
        fate=self.fate(fused)
        usage,mode,together=fate.split((6,4,5),2)
        prospects=torch.cat((usage.softmax(2),mode.softmax(2),together.softmax(2),pool(order.softmax(3))),2)
        value=self.object(torch.cat((fused,prospects),2))
        table=torch.cat((value,self.null.expand(len(g),1,-1)),1)
        menu=self.subject(public_menu(y))
        scene=ctx[:,None,:].expand_as(menu)
        query=self.query(torch.cat((menu,scene),2))
        attn=(query@table.transpose(1,2))*(self.width**-.5)
        bad=F.pad(~exists,(0,1),value=False)
        msg=attn.masked_fill(bad[:,None],-1.e4).softmax(2)@table
        who=(y[:,:,12]*32).round().long()-1
        match=(who[:,:,None]==slot[:,None,:])&exists[:,None,:]
        src=match.float()@value
        joint=torch.cat((query,menu*scene,msg,src,src*msg),2)
        pred=self.action(self.read(joint))
        return pred,usage,mode,together,order
    def resolve(self,g,ctx,x,y,ep,pad):
        pos=visible(g,x,ep)
        h=hand_tokens(x,pos)
        z,*_=self.forward(g.float(),ctx.float(),h.float(),pos,y.float())
        return z.masked_fill(pad[:,:,None],0.)

class Courses:
    def __init__(self,c):
        root=c.labels
        s=json.loads((root/"summary.json").read_text())
        if s["label"]!="visible-lifetimes-1" or s["split"]!="train":raise ValueError("not a training course")
        parts=[]
        for item in s["streams"]:
            n=item["generation"]
            path=c.streams/item["path"]/"playbook.npz"
            agenda=root/("g%03d.npz"%n)
            if item["teacher"]!=sha(path) or item["sha"]!=sha(agenda):raise ValueError("mixed trajectories")
            with np.load(agenda,allow_pickle=False) as a,np.load(path,allow_pickle=False) as v:
                h=v["h"].astype(int);j=h[:,0];step=h[:,1]
                x=v["x"];decision=v["actual"].astype(int);result=v["outcome"][j].astype(int)
                future=a["age"];use=a["role"];stack=a["count"];slot=a["slot"].astype(int);order=a["order"]
                count=h[:,3]
                hold=a["valid"][j//2];pair=a["fork"];gain=a["take"]
                other=np.where(pair>=0,decision[pair.clip(min=0)],decision)
                if (hold[pair[pair>=0]]!=hold[pair>=0]).any():raise ValueError("deal split")
                full=x[np.r_[0,h[:,2].cumsum()[:-1]][:,None]+slot.clip(min=0)]
                hand=np.concatenate((full[:,:,:17],full[:,:,18:]),2)
                hand[slot<0]=0.
                # Paired labels are targets, never a feature. Force masks
                # for prompts without a full public-hand stamp.
                turn=(future-2).clip(min=0)
                before=order[:,:,None];after=order[:,None,:]
                later=turn[:,:,None]!=turn[:,None,:]
                kinds=np.where(before<0,np.where(after<0,0,1),np.where(after<0,2,
                           np.where(before==after,3,np.where(later,
                              np.where(before<after,4,5),np.where(before<after,6,7))))).astype(np.int8)
                kinds[(future[:,:,None]<0)|(future[:,None,:]<0)|np.eye(10,dtype=bool)[None]]=-1
                # Labels 5 fold very long intervals. Keep role and fate but
                # do not force an unsupported same-turn/different-turn label.
                kinds[(future[:,:,None]==5)&(future[:,None,:]==5)]=-1
                assisted=(h[:,11]==1)&(result==1)
                changed=decision!=h[:,4]
                prefer=(gain>0)&~hold
                parts.append(dict(g=v["g"],ctx=v["a"],hand=hand,slot=slot.astype(np.int16),y=v["y"],raw=v["p"],
                    fate=future,role=use,together=stack,order=kinds,decision=decision,count=count,original=h[:,4],
                    target=other,sign=result,take=gain,hold=hold,aid=assisted,changed=changed,
                    deferred=((future>=3)&(stack>=2)).any(1)))
        bound=np.concatenate([o["count"] for o in parts])
        self.width=bound
        kept=np.concatenate([o["hold"] for o in parts])
        self.report=dict(train=int((~kept).sum()),held=int(kept.sum()),generations=[i["generation"] for i in s["streams"]])
        self.validation=np.flatnonzero(kept)
        self.validation=self.validation[np.argsort(bound[kept])]
        self.base=s["base"]
        self.offset=torch.as_tensor(np.r_[0,bound.cumsum()[:-1]],device="cuda")
        self.labels={}
        for name in tuple(parts[0]):
            t=np.concatenate([p.pop(name) for p in parts])
            self.labels[name]=torch.as_tensor(t,device="cuda")
        def indexes(k):return self.labels[k].cpu().numpy()
        eligible=~kept
        # Only true disagreements have opposite sibling labels. Others
        # supply public state prediction and an estimate of ordinary play.
        masks=[eligible,eligible&indexes("changed")&~indexes("aid"),
            eligible&indexes("deferred"),eligible&indexes("aid"),eligible&(indexes("take")>0)]
        self.bags=[np.flatnonzero(m) for m in masks]
        if not all(map(len,self.bags)):raise ValueError("empty decision stratum")
        self.report.update(groups=[len(m) for m in self.bags])
        print("COURSES",self.report,flush=True)
    def sample(self,rng,n):
        counts=np.array([.51,.13,.16,.14,.06])*n
        numbers=counts.astype(int)
        numbers[0]+=n-numbers.sum()
        return np.concatenate([rng.choice(a,k) for a,k in zip(self.bags,numbers)])
    def batch(self,ids):
        mx=int(self.width[ids].max());ix=torch.as_tensor(ids,device="cuda")
        data=self.labels
        pack={k:v[ix] for k,v in data.items() if k not in ("y","raw")}
        col=torch.arange(mx,device="cuda")[None]
        valid=col<pack["count"][:,None]
        pick=self.offset[ix,None]+col*valid.long()
        return pack,data["y"][pick].float(),data["raw"][pick].float(),~valid

def ordered(raw,head,pad):
    # Four independent channels: behavior correction, outcome association,
    # first-fork contrast and a closing policy learned from actual successes.
    b,q,duel,finish=head.unbind(2)
    b=raw+2.5*torch.tanh(b/2.5)
    q=1.5*torch.tanh(q/1.5);duel=1.5*torch.tanh(duel/1.5)
    finish=4.*torch.tanh(finish/4.)
    return b.masked_fill(pad,-1.e4),q,duel,finish

def forward(model,data):
    z,y,raw,pad=data
    head,age,mode,stack,relation=model(z["g"].float(),z["ctx"].float(),z["hand"].float(),z["slot"].long(),y)
    return ordered(raw,head,pad),(age,mode,stack,relation)

def ce(pred,target):
    y=target.reshape(-1).long()
    return F.cross_entropy(pred.flatten(0,-2),y,ignore_index=-1,reduction="sum")/(y>=0).sum().clamp_min(1)

def objective(model,data):
    z,_,raw,pad=data
    (b,q,delta,finish),f=forward(model,data)
    def loss(logits):
        return F.cross_entropy(logits.masked_fill(pad,-1.e4),z["decision"],reduction="none")
    sign=z["sign"].float()
    plain=loss(b)
    cond=loss(b.detach()+sign[:,None]*q)
    neutral=(~z["aid"]).float()
    # Only the first fork with identical public menu can teach a direction
    # between two actions. A dynamic program selected by a vote can lose.
    row=torch.arange(len(b),device=b.device)
    opp=z["target"];played=z["decision"]
    contrast=(delta[row,played]-delta[row,opp])*z["take"].float()
    pairs=(z["take"]!=0).float()
    ranking=(F.softplus(-contrast)*pairs).sum()/pairs.sum().clamp_min(1.)
    # Closing skill is separate from ordinary play; avoid learning the
    # existence of an assistant as a feature. It sees the same menu only.
    ref=raw.masked_fill(pad,-1.e4).detach()
    lp=ref.log_softmax(1)
    prediction=(ref+finish).log_softmax(1)
    kl=(lp.exp()*(lp-prediction)).sum(1)
    imitated=torch.where(z["aid"],loss(ref+finish),.6*kl)
    # The first role predicts whether an item is ever used. Joint timing and
    # ordering are predicted for all visible objects without a named label.
    pred=ce(f[0],z["fate"])+ce(f[1],z["role"])+ce(f[2],z["together"])+ce(f[3],z["order"])
    common=(neutral*(plain+.65*cond)).mean()
    norm=(((q*q+delta*delta)*(~pad)).sum(1)/z["count"]).mean()
    risk=common+.19*ranking+.028*norm+.34*imitated.mean()+.21*pred
    return risk

@torch.no_grad()
def inspect(net,ds):
    net.eval()
    results=[]
    # Report independent held training deals, not in-game strength. The
    # actual choice used by the final policy is tested separately.
    for k in range(0,len(ds.validation),192):
        ids=ds.validation[k:k+192]
        data=ds.batch(ids)
        z,_,raw,pad=data
        (b,q,d,f),heads=forward(net,data)
        r=torch.arange(len(ids),device=b.device)
        targ=z["decision"]
        fork=z["take"]==1
        margin=d[r,targ]-d[r,z["target"]]
        valid=z["fate"]>=0
        fore=heads[0].softmax(2)
        delayed=z["fate"]>=3
        # Prediction tested on all visible tokens, including those never used.
        score=fore[:,:,3:].sum(2)
        sq=(valid*(score-delayed.float()).square()).sum()
        after=(raw+f).masked_fill(pad,-1.e4).argmax(1)
        prev=z["original"]
        ok=z["aid"]&(prev!=targ)
        ordinary=(~z["aid"])&(prev==targ)
        relation=z["order"]
        valid_order=(relation>=6)
        ordering=heads[3][...,6]>heads[3][...,7]
        results.append(torch.stack((valid.sum(),delayed.sum(),sq,valid_order.sum(),
                 ((ordering==(relation==6))&valid_order).sum(),fork.sum(),((margin>0)&fork).sum(),
                 ok.sum(),((after==targ)&ok).sum(),ordinary.sum(),((after!=targ)&ordinary).sum(),
                 ((z["sign"]>0)&(q[r,targ]>q[r,z["target"]])&fork).sum())))
    a=torch.stack(results).sum(0).cpu().tolist()
    n,d,sq,p,r,t,u,i,j,w,x,h=a
    rate=d/n
    return dict(tokens=int(n),late=int(d),probability_loss=sq/n,constant=rate*(1-rate),
                ordered_pairs=int(p),correct_order=int(r),winning_pivots=int(t),prefers_winner=int(u),
                association_prefers_winner=int(h),tactical_edits=int(i),predicted=int(j),
                stable=int(w),unwanted=int(x))

def train(c):
    c.out.mkdir()
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    torch.set_float32_matmul_precision("high")
    rng=np.random.default_rng(c.seed)
    ds=Courses(c)
    model=Agenda(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=c.rate,weight_decay=.01,fused=True)
    rolling=[];log=[]
    for i in range(1,c.steps+1):
        batch=ds.sample(rng,c.batch)
        # Skip no size class. Retain the rare large action menus with
        # proportionate microbatches when a many-material menu appears.
        ordered_id=batch[np.argsort(ds.width[batch])]
        groups=[g for g in (ordered_id[ds.width[ordered_id]<=48],ordered_id[ds.width[ordered_id]>48]) if len(g)]
        opt.zero_grad(set_to_none=True)
        eta=c.rate*min(1,i/80)*(.2+.8*.5*(1+math.cos(math.pi*i/c.steps)))
        opt.param_groups[0]["lr"]=eta
        total=torch.zeros((),device="cuda")
        for group in groups:
            loss=objective(model,ds.batch(group))*(len(group)/len(batch))
            loss.backward();total+=loss.detach()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step();rolling.append(total)
        if i==1 or i%100==0 or i==c.steps:
            value=float(torch.stack(rolling).mean());rolling.clear()
            log.append([i,value]);print("AGENDA",i,round(value,4),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=1,steps=i,batches=i,
                                            roots=i,requested=c.steps,loss=value))
    held=inspect(model,ds)
    weight=c.out/"order.pt"
    torch.save(dict(kind="ordered-agenda-1",width=c.width,base=ds.base,source=sha(__file__),steps=c.steps,
                    seed=c.seed,lr=c.rate,state=model.state_dict(),optimizer=opt.state_dict(),
                    data=sha(c.labels/"summary.json")),weight)
    stats=dict(train=ds.report,held=held,updates=c.steps,seed=c.seed,file=sha(weight),
               parameters=sum(p.numel() for p in model.parameters()),loss=log)
    save(c.out/"summary.json",stats)
    save(c.job/"public.json",dict(phase="done",generation=1,steps=c.steps,batches=c.steps,roots=c.steps,requested=c.steps))
    print("ORDERED",stats["parameters"],held,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","streams","labels"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","steps","width","batch"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--rate",type=float,required=True)
    train(p.parse_args())

