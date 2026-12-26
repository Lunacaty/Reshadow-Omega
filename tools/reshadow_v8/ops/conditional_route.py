"""Train a conditional continuation policy on complete engine-generated turns.

Each training slice starts with one actual choice; the network then receives
only observable states and already taken actions. The next move, elapsed
turn, and continued compatibility are jointly learned, never next draws,
future lethal clocks, the result of the current episode, or hidden cards.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha
from episode_decoder import source_rows

class Route(nn.Module):
    def __init__(self,d):
        super().__init__()
        def block(n):return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.scene=block(222);self.item=block(190);self.elapsed=nn.Embedding(4,d)
        self.launch=block(3*d)
        self.update=nn.GRU(3*d,d,batch_first=True)
        self.motion=block(2*d)
        self.generic=block(d);self.intent=block(5*d)
        self.compare=nn.Sequential(block(4*d),nn.SiLU(),nn.Linear(d,1))
        self.logit=nn.Linear(d,1)
        self.key=nn.Linear(d,d,bias=False)
    def start(self,x,a):
        s=self.scene(x);v=self.item(a)
        return self.launch(torch.cat((s,v,s*v),-1))
    def move(self,x,a,t,h):
        steps=torch.cat((self.scene(x),self.item(a),self.elapsed(t)),-1)
        if x.ndim==2:return self.update(steps[:,None],h[None])[1][0]
        return self.update(steps,h[None])[0]
    def compatible(self,scene,clock,anchor,h):
        return self.compare(torch.cat((scene,clock,anchor,h),-1)).squeeze(-1)
    def price(self,x,actions,t,anchor,h,pad):
        s=self.scene(x);clock=self.elapsed(t);acts=self.item(actions)
        context=self.motion(torch.cat((anchor,h),-1))
        route=self.intent(torch.cat((s,anchor,context,clock,s*context),-1))
        base=self.generic(s);key=self.key(acts)
        plain=(key*base[:,None]).sum(2)/7+self.logit(acts).squeeze(-1)
        policy=plain+(key*route[:,None]).sum(2)/7
        compat=self.compatible(s,clock,anchor,h)
        return policy.masked_fill(pad,-1e5),plain.masked_fill(pad,-1e5),compat

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    rng=np.random.default_rng(c.seed)
    cfg=json.loads((c.cases/"summary.json").read_text())
    if cfg["split"]!="train" or sha(c.cases/"cases.pt")!=cfg["model"] or sha(c.cases/"origins.npz")!=cfg["origins"]:
        raise ValueError("unsealed training episodes")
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
    ids=meta[:,0];key=m["owner"].cpu().numpy()[ids]
    # The model observes only elapsed player turns, never turns-to-win.
    turn=-m["age"].cpu().numpy().astype("i")[ids]
    units,group=np.unique(link[:,:2],axis=0,return_inverse=True)
    held=(rng.permutation(len(units))%11==0)[group[key]]
    end=np.r_[np.flatnonzero(np.diff(key))+1,len(ids)]
    begin=np.r_[0,end[:-1]]
    room=np.repeat(end,end-begin)-np.arange(len(ids))-1
    valid=(room>=2)&(turn<0)
    # Start programs on arbitrary decisions, with extra coverage of actor
    # disagreements. Zero item IDs and no hand-built tactical categories.
    train=np.flatnonzero(valid&~held)
    hard=train[meta[train,3]!=meta[train,4]]
    alltest=np.flatnonzero(valid&held)
    if not len(train) or not len(hard) or not len(alltest):raise ValueError("empty partition")
    index=torch.as_tensor(meta,device="cuda").long()
    model=Route(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.00072,weight_decay=.012)
    scale=m["scale"];weight=m["action_scale"]
    states=m["state"].float()/scale;events=m["event"].float()/weight
    def batch(start,offset):
        # Reconstruct the entire observable prefix up to the other decision.
        # A longer observed continuation can be truncated only at its end.
        target=start+offset
        if (key[start]!=key[target]).any():raise ValueError("crossed examples")
        lin=torch.as_tensor(start,device="cuda")
        at=torch.as_tensor(target,device="cuda")
        lens=torch.as_tensor(offset,device="cuda")
        origin=index[lin,0]
        anchor=model.start(states[origin],events[origin])
        k=torch.arange(1,int(offset.max())+1,device="cuda")
        seq=index[torch.minimum(lin[:,None]+k,at[:,None]-1),0]
        elapsed=(m["age"][origin,None]-m["age"][seq]).long()
        mem=model.move(states[seq],events[seq],elapsed,anchor)
        # Memory at decision t excludes action t; GRU is strictly forward.
        h=torch.cat((anchor[:,None],mem),1)[torch.arange(len(start),device="cuda"),lens-1]
        row=index[at];ix=row[:,0]
        age=(m["age"][origin]-m["age"][ix]).long()
        n=int(meta[target,2].max())
        col=torch.arange(n,device="cuda")
        pad=col[None]>=row[:,2,None]
        actions=data[(row[:,1,None]+col).masked_fill(pad,0)].float()/weight
        conditional,plain,match=model.price(states[ix],actions,age,anchor,h,pad)
        # A shuffled plan provides a contrast for learning to abandon it.
        wrong=model.compatible(model.scene(states[ix]),model.elapsed(age),anchor.roll(1,0),h.roll(1,0))
        return conditional,plain,match,wrong,row[:,3],row[:,4],age

    for step in range(1,c.updates+1):
        start=np.r_[rng.choice(train,size=c.batch*3//4),rng.choice(hard,size=c.batch//4)]
        offset=1+(rng.random(len(start))*np.minimum(room[start],c.span)).astype(int)
        cond,base,yes,no,picked,ref,age=batch(start,offset)
        error=F.cross_entropy(cond,picked,reduction="none")
        loss=(error*(1+.75*(picked!=ref).float())).mean()+.35*F.cross_entropy(base,picked)+.18*(F.softplus(-yes)+F.softplus(no)).mean()
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),3.)
        opt.step()
        if step in (1,c.updates) or step%160==0:
            print("POLICY",step,round(float(loss),5),round(float((yes>no).float().mean()),4),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=81,roots=step,requested=c.updates,steps=step))
    stats={}
    with torch.inference_mode():
        model.eval()
        rows=[]
        for k in range(0,len(alltest),c.batch):
            a=alltest[k:k+c.batch]
            shift=1+(rng.random(len(a))*np.minimum(room[a],c.span)).astype(int)
            cond,base,yes,no,y,ref,age=batch(a,shift)
            rows.append(torch.stack((age,y==ref,base.argmax(1)==y,cond.argmax(1)==y,yes>no,yes>0),1))
        rows=torch.cat(rows)
        for i in range(4):
            r=rows[rows[:,0]==i,1:]
            stats[str(i)]=[len(r)]+r.long().sum(0).tolist()
    dst=c.out/"route.pt"
    torch.save(dict(kind="conditional-route-v1",width=c.width,span=c.span,state=model.state_dict(),
                    optimizer=opt.state_dict(),actor=m["actor"],bank=m["rules"],scale=scale.cpu(),weight=weight.cpu(),
                    seed=c.seed,updates=c.updates,cases=cfg["model"],source=sha(__file__)),dst)
    save(c.out/"summary.json",dict(split="train",model=sha(dst),anchor=m["actor"],examples=len(train),departures=len(hard),
         seed=c.seed,updates=c.updates,validation=stats,fields=["n","base_actor","without_program","with_program","match_over_scrambled","compatible"]))
    print("LEARNED",len(train),len(hard),stats,sha(dst),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=c.updates,requested=c.updates,steps=c.updates))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","root","cases"):p.add_argument("--"+k,type=Path,required=True)
    for k,v in (("seed",5780131),("width",112),("batch",224),("updates",2800),("span",22)):p.add_argument("--"+k,type=int,default=v)
    train(p.parse_args())

