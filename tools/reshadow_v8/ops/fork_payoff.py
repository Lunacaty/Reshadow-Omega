"""Decision fork model. Condition the payoff of an actual policy change on
the hand, board, action pair and both resource profiles. No future data enters
the encoder. Hidden opening identities only assign folds and sample weights.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from inventory_value import load_life
from wave import save,sha,V8RuleBank

def encode(life,turn,scene,hand,cost,valid,board,flags,exists,akc,action,costs,face,mat):
    def glyph(x):return F.normalize(life.reagent(x),dim=-1)
    acts=glyph(action)*(action.abs().sum(-1)>0).unsqueeze(-1)
    a,b=acts.unbind(1)
    cards=glyph(hand)*valid.unsqueeze(-1)
    inventory=cards.sum(1)/3
    current=glyph(board)
    home=(flags[:,:,0]>0)&exists;away=(flags[:,:,0]<=0)&exists
    def line(mask):
        f=mask.float()
        return torch.cat(((current*f.unsqueeze(-1)).sum(1)/2,f.sum(1,keepdim=True)/5,
                 (f.unsqueeze(-1)*flags[:,:,1:]).sum(1)/2),1)
    structural=torch.stack((costs/10,face,mat/8),2)
    signal=torch.cat((F.one_hot(akc,8).float(),structural),2).flatten(1)
    bank=torch.stack(((cost*valid).sum(1)/50,(cost.square()*valid).sum(1)/500),1)
    tempo=torch.cat((turn[:,None]/12,scene/scene.new_tensor((20,20,10,10,2,10,9,10)),bank),1)
    return torch.cat((signal,a,b,tempo,inventory,(a-b)*inventory,line(home),line(away)),1)

def data(c,life,bank):
    summary=json.loads((c.forks/"summary.json").read_text())
    p=c.forks/"contrasts.npz"
    if summary["data"]!=sha(p) or summary["split"]!="train" or summary["rules"]!=bank.rules_hash:raise ValueError("bad contrasts")
    with np.load(p,allow_pickle=False) as f:
        t=f["meta"];obs=f["state"];y=f["score"];role=np.vstack((np.zeros((1,32),"f"),f["roles"]))
    td=lambda x:torch.as_tensor(x,device="cuda")
    with torch.inference_mode():
        lookup=td(role);parts=[]
        for i in range(0,len(t),512):
            q=td(t[i:i+512]).long();s=td(obs[i:i+512]).long()
            h=s[:,8:20];board=s[:,32:].reshape(-1,12,5);o=board[:,:,0]
            f=board[:,:,1:].float()/s.new_tensor((1,10,10,1))
            pair=q[:,5:].reshape(-1,2,6)
            parts.append(encode(life,q[:,4],s[:,:8].float(),lookup[h],s[:,20:32].float(),h>0,
                    lookup[o],f,o>0,pair[:,:,1],lookup[pair[:,:,2]],pair[:,:,3].float(),pair[:,:,4].float(),pair[:,:,5].float()))
    return torch.cat(parts).clone(),td(y),t

class Payoff(nn.Module):
    def __init__(self,width):
        super().__init__()
        self.project=nn.Sequential(nn.Linear(width,128),nn.LayerNorm(128),nn.SiLU(),nn.Dropout(.22),nn.Linear(128,48),nn.SiLU())
        self.dist=nn.Linear(48,5)
    def forward(self,x):return self.dist(self.project(x))

def delta(logits):
    prob=logits[:,:3].softmax(1)
    unary=logits[:,3:].sigmoid()
    # A paired estimate is the primary target. The marginal estimates are
    # learned separately from the same episodes, and score future tradeoffs.
    return prob[:,2]-prob[:,0],unary[:,1]-unary[:,0]

def train(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    bank=V8RuleBank.from_json(c.bank);life=load_life(c.life,bank)
    x,y,t=data(c,life,bank);d=y[:,1]-y[:,0];u=y.cpu().numpy()
    med=x.mean(0);spread=x.std(0).clamp_min(.07);x=((x-med)/spread).clamp(-4,4)
    units,ids,n=np.unique(t[:,:2],axis=0,return_inverse=True,return_counts=True)
    ids=ids.ravel();rng=np.random.default_rng(c.seed+1)
    block=(rng.permutation(len(units))%6)[ids]
    # One root with many alternatives has unit total weight.
    w=torch.as_tensor(1/np.sqrt(n[ids]),device="cuda").float()
    label=torch.stack(((-d).clamp_min(0),1-d.abs(),d.clamp_min(0)),1)
    models=[];forecast=torch.zeros_like(y)
    for i in range(6):
        train=torch.as_tensor(np.flatnonzero(block!=i),device="cuda")
        held=torch.as_tensor(np.flatnonzero(block==i),device="cuda")
        model=Payoff(x.shape[1]).cuda()
        optimizer=torch.optim.AdamW(model.parameters(),lr=.0013,weight_decay=.03)
        for q in range(c.steps):
            ix=train[torch.randint(len(train),(192,),device="cuda")]
            logit=model(x[ix]);per=-(label[ix]*logit[:,:3].log_softmax(1)).sum(1)
            side=F.binary_cross_entropy_with_logits(logit[:,3:],y[ix],reduction="none").mean(1)
            loss=((per+.5*side)*w[ix]).mean()
            optimizer.zero_grad(set_to_none=True);loss.backward();optimizer.step()
        model.eval();models.append(model.state_dict())
        with torch.no_grad():forecast[held]=torch.stack(delta(model(x[held])),1)
        print("REPLICA",i,len(train),len(held),float(loss.detach()),flush=True)
        save(c.job/"public.json",dict(phase="train",generation=81,steps=(i+1)*c.steps,roots=i+1,requested=6))
    trace=c.out/"validation.npz"
    a,b=forecast.cpu().numpy().T
    np.savez_compressed(trace,root=t[:,:2],fold=block,forecast=forecast.cpu().numpy(),realized=u)
    effects={}
    for signal,z in {"paired":a,"consensus":np.minimum(a,b),"paired_twice":(2*a+b)/3}.items():
        effects[signal]={}
        for cut in (0.,.025,.05,.10):
            # One highest-supported contrast per start, held out by root.
            order=np.argsort(-z);_,pos=np.unique(ids[order],return_index=True)
            best=order[pos];ix=best[z[best]>cut]
            g=u[ix,1]-u[ix,0]
            effects[signal][str(cut)]=dict(n=len(ix),up=int((g>0).sum()),loss=int((g<0).sum()),net=float(g.sum()))
        print("FORECAST",signal,effects[signal],flush=True)
    spec=dict(source=sha(__file__),schema="matched-action-v1",rules=bank.rules_hash,life=sha(c.life),forks=sha(c.forks/"contrasts.npz"),
              seed=c.seed,steps=c.steps,width=x.shape[1],train=len(x),origins=len(units))
    dest=c.out/"fork.pt"
    torch.save(dict(spec,models=models,mean=med,scale=spread),dest)
    save(c.out/"summary.json",dict(spec,diagnostic=effects,sha=sha(dest),cross=sha(trace)))
    print("SAVED",sha(dest),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,steps=c.steps*6,roots=6,requested=6))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","life","forks"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--steps",type=int,default=320)
    train(p.parse_args())

