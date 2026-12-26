"""Hindsight program induction. Learn to execute a self-generated contract.

The contract is an anonymous subset of one's CURRENT visible inventory and
a coarse target turn. Training programs are mined from what the actor itself
actually did. A program has no action, no target, no exact step, no future
draw and no success indicator. At deployment it must be invented from the
current public state. The actor remains free to revise, spend and abandon it.
"""
import argparse,math
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save
from order_policy import Courses,block,public_menu,visible,hand_tokens

class Interpreter(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.scene=nn.Sequential(nn.LayerNorm(192),nn.Linear(192,d))
        self.public=nn.Linear(15,d)
        self.card=block(51,d)
        self.phase=nn.Embedding(3,d)
        self.intent=block(4*d+1,d)
        self.menu=block(166,d)
        self.origin=block(4*d,d)
        self.context=block(5*d+1,d)
        self.common=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,1,bias=False))
        self.conditional=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.10),nn.Linear(d,1,bias=False))
        nn.init.zeros_(self.conditional[-1].weight)
    def forward(self,g,ctx,hand,slot,y,request,remaining):
        s=self.scene(ctx)+self.public(g[:,:15])
        w=self.card(hand)
        active=(slot>=0)&request
        bag=active.float()[:,:,None]
        size=bag.sum(1).clamp_min(1.)
        summary=(bag*w).sum(1)/size
        clock=self.phase(remaining)
        intent=self.intent(torch.cat((s,summary,s*summary,clock,size*.1),1))
        src=(y[:,:,12]*32.).round().long()-1
        match=(src[:,:,None]==slot[:,None,:])&(slot[:,None,:]>=0)
        selected=(match&active[:,None,:]).any(2).float()[:,:,None]
        token=match.float()@w
        move=self.menu(public_menu(y))
        scene=s[:,None,:].expand_as(move)
        free=self.origin(torch.cat((scene,move,move*scene,token),2))
        prior=self.common(free).squeeze(-1)
        want=intent[:,None,:].expand_as(move)
        linked=self.context(torch.cat((free,move,want,move*want,token*clock[:,None],selected),2))
        steer=6.*torch.tanh(self.conditional(linked).squeeze(-1)/6.)
        return prior,steer.masked_fill(~active.any(1)[:,None],0.)
    def steer(self,g,ctx,x,ep,y,request,remaining):
        slots=visible(g,x,ep)
        hand=hand_tokens(x,slots)
        return self.forward(g,ctx,hand,slots,y,request,remaining)[1]

def decisions(stream):
    p=stream.labels
    age=p["fate"]
    # Contract can be issued on any turn where the future exercise time
    # was observed exactly. Ignore the last open-ended timing bucket.
    gameplan=torch.stack(((age==1)|(age==2),age==3,age==4),1)
    n=gameplan.sum(2)
    groups=[torch.where((~p["hold"])&(n[:,d]>0))[0].cpu().numpy() for d in range(3)]
    return gameplan,groups

def step(net,stream,ids,phase,contract):
    z,y,raw,pad=stream.batch(ids)
    prior,shift=net(z["g"].float(),z["ctx"].float(),z["hand"].float(),z["slot"].long(),
                    y,contract,phase)
    anchor=raw.float()
    ordinary=(.55*anchor+prior).masked_fill(pad,-1.e4)
    conditional=(ordinary.detach()+shift).masked_fill(pad,-1.e4)
    use=z["decision"]
    return z,pad,ordinary,conditional,shift,anchor,use

@torch.no_grad()
def held(net,data,plan):
    net.eval()
    result=[]
    total=[]
    for p in range(3):
        keep=data.validation
        live=plan[:,p].any(1).cpu().numpy()
        keep=keep[live[keep]]
        stats=[]
        for i in range(0,len(keep),192):
            ids=keep[i:i+192]
            phase=torch.full((len(ids),),p,dtype=torch.long,device="cuda")
            z,pad,b,a,shift,raw,target=step(net,data,ids,phase,plan[ids,p])
            base=b.argmax(1);play=a.argmax(1)
            l=F.cross_entropy(b,target,reduction="sum")
            alt=F.cross_entropy(a,target,reduction="sum")
            changed=(shift+raw).masked_fill(pad,-1.e4).argmax(1)!=z["original"]
            stats.append(torch.stack((l,alt,(base==target).sum(),(play==target).sum(),changed.sum(),
                     (plan[ids,p].sum(1)>1).sum())))
        n,m,k,r,t,c=torch.stack(stats).sum(0).cpu().tolist()
        result.append(dict(phase=p,examples=len(keep),multi=int(c),prior_correct=int(k),conditional_correct=int(r),
                   changed=int(t),prior_nll=n/len(keep),conditional_nll=m/len(keep)))
    return result

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    torch.set_float32_matmul_precision("high")
    rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    stream=Courses(c)
    plan,bags=decisions(stream)
    net=Interpreter(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=c.rate,weight_decay=.02,fused=True)
    log=[];cache=[]
    # Each of the three turns is represented equally. The group contains
    # only cards that were in hand then. No next state is an input.
    for i in range(1,c.steps+1):
        ix=np.stack([rng.choice(x,c.batch//3) for x in bags])
        ids=ix.flatten()
        phase=np.repeat(np.arange(3),ix.shape[1])
        order=np.argsort(stream.width[ids])
        ids=ids[order];phase=phase[order]
        opt.zero_grad(set_to_none=True)
        opt.param_groups[0]["lr"]=c.rate*min(1,i/60)*(.2+.8*.5*(1+math.cos(math.pi*i/c.steps)))
        value=torch.zeros((),device="cuda")
        for m in (stream.width[ids]<=48,stream.width[ids]>48):
            row=ids[m]
            if not len(row):continue
            turn=torch.as_tensor(phase[m],device="cuda")
            request=plan[row,turn]
            z,pad,b,a,shift,ref,t=step(net,stream,row,turn,request)
            regular=(shift.square()*(~pad)).sum(1)/z["count"]
            loss=F.cross_entropy(b,t)+F.cross_entropy(a,t)+.012*regular.mean()
            term=loss*(len(row)/len(ids))
            term.backward();value+=term.detach()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step();cache.append(value)
        if i==1 or i%100==0 or i==c.steps:
            risk=float(torch.stack(cache).mean());cache.clear()
            print("CONTRACT",i,risk,flush=True);log.append((i,risk))
            save(c.job/"public.json",dict(phase="train",generation=1,steps=i,batches=i,roots=i,requested=c.steps,loss=risk))
    heldout=held(net,stream,plan)
    path=c.out/"interpret.pt"
    torch.save(dict(kind="public-contract-interpreter-1",width=c.width,seed=c.seed,steps=c.steps,lr=c.rate,
            base=stream.base,schema=sha(Path(__file__).with_name("order_policy.py")),source=sha(__file__),
            support=sha(c.labels/"summary.json"),state=net.state_dict(),optimizer=opt.state_dict()),path)
    save(c.out/"summary.json",dict(split="train",updates=c.steps,seed=c.seed,file=sha(path),
              train_cues=list(map(len,bags)),held_given_contract=heldout,parameters=sum(p.numel() for p in net.parameters()),log=log))
    print("SEALED",heldout,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=1,steps=c.steps,batches=c.steps,roots=c.steps,requested=c.steps))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","streams","labels"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","steps","width","batch"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--rate",type=float,required=True)
    train(p.parse_args())

