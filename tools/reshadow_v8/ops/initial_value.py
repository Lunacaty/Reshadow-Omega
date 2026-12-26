"""Expected score of a natural first hand before seeing the later board.
Input: unordered own hand and known play order only. Supervision: actual
self-play outcome, and auxiliary later public value of the first few turns.
A trajectory split by initial deal holds the randomized opening cohort out.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save,V8RuleBank
from inventory_value import load_life
from turn_value import Temporal,batches

class Hand(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.item=nn.Sequential(nn.Linear(97,d),nn.SiLU(),nn.Linear(d,d))
        self.set=nn.Sequential(nn.Linear(2*d+2,d),nn.SiLU(),nn.Dropout(.12),nn.Linear(d,3))
    def forward(self,card,cost,valid,first):
        v=self.item(torch.cat((card,cost.unsqueeze(-1)),-1))*valid.unsqueeze(-1)
        pooled=v.sum(-2)
        pair=(pooled.square()-v.square().sum(-2))*.5
        return self.set(torch.cat((pooled/5,pair/10,first[:,None],valid.sum(-1,keepdim=True)/5),-1))

def collect(c,s,teacher):
    values=[];origins=[];roles=None
    for j,co in enumerate(s["groups"]):
        src=c.turns/co["file"]
        if sha(src)!=co["dataset"]:raise ValueError("changed timeline")
        with np.load(src,allow_pickle=False) as f:
            frame=f["frames"];t=f["tags"]
            if roles is None:
                roles=f["roles"]
                with torch.no_grad():
                    tokens=teacher.token(torch.as_tensor(np.vstack((np.zeros((1,32),"f"),roles)),device="cuda"))
            elif not np.array_equal(f["roles"],roles):raise ValueError("role map mismatch")
        tag=np.column_stack((t,t[:,6].cumsum()-t[:,6]))
        start=frame[tag[:,7]]
        if not ((start[:,0]==1)&(start[:,1]==0)).all():raise ValueError("no opening frame")
        directory=c.root/co["src"]
        if json.loads((directory/"protocol.json").read_text())["split"]!="train":raise ValueError("no test sources")
        first={(q["i"],q["arm"]):q["first"] for q in map(json.loads,(directory/"arena/games.jsonl").open())}
        order=np.array([int(first[(r,a)]==who) for r,a,who in tag[:,:3]],dtype="i")
        # Compute trajectory-teacher targets once. Only the already played
        # states are annotated, with no future peeking by either predictor.
        get=batches(frame,tag,tokens);goal=np.zeros((len(tag),2),"f")
        for i in range(0,len(tag),144):
            ids=np.arange(i,min(len(tag),i+144))
            args,valid,_=get(ids)
            with torch.no_grad():
                pred=teacher(*args)[0].softmax(-1)[...,4:].sum(-1)
                turns=(args[0][:,:,0]*12).round()
                own=tag[ids,2]==tag[ids,4]
                for k,age in enumerate((3,5)):
                    pick=valid&(turns==age)&(args[0][:,:,1]==0)
                    value=(pred*pick).sum(1).cpu().numpy()
                    goal[ids,k]=np.where(pick.any(1).cpu().numpy(),value,own)
        y=np.column_stack((tag[:,2]==tag[:,4],goal))
        cohort=np.column_stack((np.full(len(tag),int(co["src"][1:])),tag[:,:5],order))
        keep=tag[:,4]>=0
        values.append((start[keep,10:22],start[keep,22:34]/10.,y[keep]))
        origins.append(cohort[keep])
        print("DEALS",co["src"],int(keep.sum()),flush=True)
        save(c.job/"public.json",dict(phase="collect",generation=81,roots=j+1,requested=len(s["groups"])))
    return np.concatenate(origins),tokens,tuple(torch.as_tensor(np.concatenate(x),device="cuda") for x in zip(*values))

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    s=json.loads((c.turns/"summary.json").read_text())
    old=torch.load(c.critic,map_location="cuda",weights_only=True)
    bank=V8RuleBank.from_json(c.bank)
    if (s["split"]!="train" or old["dataset"]!=sha(c.turns/"summary.json") or
       old["life"]!=sha(c.life) or old["excluded_cohort"]!=162 or old["rules"]!=bank.rules_hash):
        raise ValueError("not the frozen trajectory teacher")
    net=Temporal(load_life(c.life,bank),old["width"]).cuda().eval()
    net.load_state_dict(old["state"])
    info,tokens,(cards,cost,y)=collect(c,s,net)
    cards=cards.long();cost=cost.float();y=y.float()
    first=torch.tensor(info[:,6],device="cuda").float()
    mask=(info[:,0]!=162)
    train=torch.tensor(np.flatnonzero(mask),device="cuda");dev=torch.tensor(np.flatnonzero((~mask)&(info[:,4]==1)),device="cuda")
    # Cap duplicate hands from identical siblings, keeping distinct outcomes.
    stamp=np.column_stack((info[:,:2],info[:,3],cards.cpu().numpy(),y[:,0].cpu().numpy()))
    unique=np.unique(stamp[mask],axis=0,return_index=True)[1]
    train=train[torch.as_tensor(unique,device="cuda")]
    models=[];probs=[]
    for rep in range(3):
        model=Hand(c.width).cuda()
        opt=torch.optim.AdamW(model.parameters(),lr=.0017,weight_decay=.02)
        def run(ix):
            return model(tokens[cards[ix]],cost[ix],(cards[ix]>0).float(),first[ix])
        for t in range(1,c.steps+1):
            ix=train[torch.randint(0,len(train),(256,),device="cuda")]
            z=run(ix)
            loss=F.binary_cross_entropy_with_logits(z,y[ix])
            opt.zero_grad(set_to_none=True);loss.backward();opt.step()
            if t%400==0:
                save(c.job/"public.json",dict(phase="train",generation=81,roots=rep*c.steps+t,requested=3*c.steps,steps=rep*c.steps+t))
        model.eval();models.append(model.state_dict())
        with torch.no_grad():probs.append(torch.cat([run(x).sigmoid() for x in dev.split(1024)]))
        print("REPLICA",rep,t,float(loss.detach()),flush=True)
    truth=y[dev,0].cpu().numpy()
    p=torch.stack(probs).mean(0).cpu().numpy()
    origin=info[dev.cpu().numpy(),1]
    def compare(a):
        right=0;total=0
        for r in np.unique(origin):
            use=origin==r
            gap=a[use&(truth==1),None]-a[use&(truth==0)]
            total+=gap.size;right+=float((gap>0).sum()+.5*(gap==0).sum())
        return dict(total=total,correct=right,brier=float(np.square(a-truth).mean()))
    metrics={str(i):compare(p[:,i]) for i in range(3)};metrics["joint"]=compare(p.mean(1))
    print("CROSSES",metrics,flush=True)
    out=c.out/"hand.pt"
    spec=dict(kind="natural-hand-set-v1",source=sha(__file__),architecture=sha(Path(__file__).with_name("turn_value.py")),teacher=sha(c.critic),
          life=sha(c.life),rules=bank.rules_hash,width=c.width,training=len(train),dev=len(dev),seed=c.seed,steps=c.steps)
    torch.save(dict(spec,models=models),out)
    save(c.out/"summary.json",dict(spec,diagnostic=metrics,model=sha(out)))
    print("MODEL",len(train),sha(out),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=3*c.steps,requested=3*c.steps))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("turns","root","bank","life","critic","job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--width",type=int,default=72);p.add_argument("--steps",type=int,default=1600)
    train(p.parse_args())

