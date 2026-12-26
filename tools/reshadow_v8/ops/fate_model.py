"""End-to-end public object trajectory model for self-play.

For every admissible action, estimate the near/future fate of every visible
hand slot. The net integrates its OWN predictions as a representation when
ranking candidates. Actual object destinations only enter an auxiliary
classification loss for the action physically taken. Preference training
uses equal-prefix terminal contrasts; there is no rule giving utility to any
intermediate event. A separate learned terminal expert can close the turn.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save
from fate_data import gather,FlowBatch
from intervention_value import Release


class Ledger(nn.Module):
    def __init__(self,width,expert):
        super().__init__()
        d=width
        self.expert=Release(expert).requires_grad_(False)
        def enc(k):return nn.Sequential(nn.Linear(k,d),nn.SiLU(),nn.Linear(d,d))
        self.object=enc(76);self.action=enc(196);self.recent=enc(192)
        self.env=nn.Sequential(nn.Linear(16+6*d,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.key=nn.Linear(d,16)
        self.flow=nn.Sequential(nn.Linear(3*d,d),nn.SiLU(),nn.Linear(d,7*16))
        self.flow_base=nn.Linear(d,7)
        self.same_source=nn.Parameter(torch.zeros(7))
        self.token=nn.Linear(d,16)
        self.intent=nn.Sequential(nn.Linear(7*16,d),nn.SiLU(),nn.Linear(d,d))
        self.policy=nn.Sequential(nn.Linear(7*d,2*d),nn.LayerNorm(2*d),nn.SiLU(),nn.Dropout(.12),
                    nn.Linear(2*d,d),nn.SiLU(),nn.Linear(d,2))

    def predict(self,g,x,a,ep,pad,base,hist,*,embedding=False):
        b=len(g);m=a.shape[1]
        idx=torch.arange(b,device=g.device)
        o=self.object(x).masked_fill(ep[:,:,None],0.)
        u=self.action(a);h=self.recent(hist)
        anchor=u[idx,base]
        regions=torch.stack(((x[:,:,0]>0)&(x[:,:,1]>0),(x[:,:,0]>0)&(x[:,:,2]>0),
                          (x[:,:,0]<0)&(x[:,:,2]>0)),1)&~ep[:,None]
        pool=u.masked_fill(pad[:,:,None],-1e4).amax(1)
        state=self.env(torch.cat((g,(regions.float()@o).flatten(1),pool,h,anchor),1))
        key=self.key(o)
        diff=u-anchor[:,None]
        f=self.flow(torch.cat((u,diff,state[:,None].expand_as(u)),2)).view(b,m*7,16)
        logits=(f@key.transpose(1,2)*.25).view(b,m,7,-1).transpose(2,3)
        source=(a[:,:,12,None]>0)&(a[:,:,12,None]==x[:,None,:,17])
        logits=logits+self.flow_base(o)[:,None]+source[...,None].float()*self.same_source
        hand=regions[:,0]
        posterior=logits.softmax(-1)*hand[:,None,:,None]
        # Pool object embeddings by their predicted disposition under every
        # possible action. No realized outcome/occupancy is passed back in.
        tokens=self.token(o)
        pools=posterior.transpose(2,3)@tokens[:,None]
        intent=self.intent(pools.flatten(2))
        change=intent-intent[idx,base][:,None]
        feature=torch.cat((u,diff,intent,change,diff*state[:,None],
                change*state[:,None],h[:,None].expand_as(u)),2)
        if embedding:return feature
        out=self.policy(feature)
        return out[:,:,0].masked_fill(pad,-1e4),out[:,:,1],logits

    def forward(self,g,x,a,ep,pad,base,hist):
        args=(g,x,a,ep,pad,base,hist)
        rank,_,_=self.predict(*args)
        rel=rank-rank.gather(1,base[:,None])
        execution=self.expert(*args)[:,1]
        return torch.stack((rel,execution),1).masked_fill(pad[:,None],-1e4)


@torch.no_grad()
def choose_threshold(net,held,cap):
    data=FlowBatch(held,"cuda")
    order=np.argsort(data.counts[:,1])
    delta=[];aligned=[];challenger=[]
    net.eval()
    for start in range(0,len(order),48):
        idx=order[start:start+48]
        args,chosen,comp,outcome,_,_=data.feed(idx)
        score,_,_=net.predict(*args)
        base=args[-2]
        margin=score-score.gather(1,base[:,None])
        val,action=margin.scatter(1,base[:,None],-1e4).max(1)
        delta.append(val.cpu().numpy())
        aligned.append((chosen==action).cpu().numpy());challenger.append((comp==action).cpu().numpy())
    margin=np.concatenate(delta)
    correct=np.concatenate(aligned);loss=np.concatenate(challenger)
    groups=data.kind[order]
    ref=groups==4
    pos=groups==1;neg=groups==-1
    if ref.sum()<100 or not np.isfinite(margin).all():raise ValueError("unusable admission set")
    candidates=[]
    for limit in np.geomspace(.0025,cap,11):
        level=max(0.0,float(np.quantile(margin[ref],1-limit,method="higher")))
        live=margin>level
        wins=int((pos&correct&live).sum())
        losses=int((neg&loss&live).sum())
        candidates.append(dict(threshold=level,rate=float(live[ref].mean()),wins=wins,losses=losses,
                 misses=int(((pos|neg)&live&~correct&~loss).sum()),supported=wins+losses))
    # These are matched *training* forks, never a claimed match win rate.
    chosen=max(candidates,key=lambda z:(z["wins"]-z["losses"],-z["misses"],-z["rate"]))
    return dict(controls=int(ref.sum()),positive=int(pos.sum()),negative=int(neg.sum()),winner=chosen,
                candidates=candidates,scope="in-training admission only; omitted actions are not counterfactual wins")


def train(c):
    torch.set_num_threads(1)
    torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    anchor=torch.load(c.expert,map_location="cpu",weights_only=True)
    if anchor["architecture"]!="matched-release-v1":raise ValueError("need frozen release checkpoint")
    receipts=[];rows=[];hold=[];seen=set()
    for labels in c.labels:
        book=json.loads((labels/"manifest.json").read_text())
        if book["version"]!="anonymous-lineage-v1":raise ValueError("lineage mismatch")
        for v in book["receipts"]:
            if v["seed"] in seen:raise ValueError("duplicate training set")
            seen.add(v["seed"])
            name=v["group"]
            r,h,stats,proto=gather(c.root/name,labels/(name+".npz"),v,rng)
            if proto["actor"]!=anchor["reference"] or proto["bank"]!=anchor["rules"]:
                raise ValueError("reference mixture")
            rows+=r;hold+=h;del r,h
            print("TRIE",name,stats,flush=True)
            receipts.append(dict(name=name,seal=v["source"],label=v["labels"],counts=stats))
    print("ROWS",len(rows),len(hold),flush=True)
    data=FlowBatch(rows,"cuda");del rows
    net=Ledger(c.width,anchor["width"]).cuda()
    net.expert.load_state_dict(anchor["state"]);net.expert.eval()
    params=[p for p in net.parameters() if p.requires_grad]
    opt=torch.optim.AdamW(params,lr=c.lr,weight_decay=.02)
    # Frequency weighting for sparse observation classes, never for
    # outcomes or specific actions.
    hist=torch.bincount(data.life[data.life>=0],minlength=7).float().clamp_min(1)
    scale=(hist.mean()/hist).pow(.25).clamp(.35,3.)
    logs=[]
    plan=[(1,1),(-1,1),(2,1),(3,3),(0,2)]
    if 2 not in data.bags:plan[2]=(1,1)
    for step in range(c.steps):
        n=c.batch
        ids=np.concatenate([data.sample(rng,m,n*z) for m,z in plan])
        opt.zero_grad(set_to_none=True)
        volume=len(ids)*np.prod(data.counts[ids].max(0))
        parts=1 if volume<220000 else 8
        summary=[]
        for part in np.split(ids,parts):
            args,chosen,comp,ret,target,_=data.feed(part)
            k=torch.as_tensor(data.kind[part],device="cuda")
            score,value,pred=net.predict(*args)
            rows=torch.arange(len(part),device="cuda")
            picked=score[rows,chosen]
            peer=score[rows,comp.clamp_min(0)]
            actual=pred[rows,chosen]
            pairmask=(comp>=0)
            pair=(F.softplus(peer-picked)*pairmask).sum()/max(1,3*n)
            anchor_loss=F.cross_entropy(score,args[-2],reduction="none")
            stable=(anchor_loss*(k==0)).sum()/max(1,2*n)
            # Terminal utility and matched preference losses are separate
            # from the anonymous object-classification task.
            utility=F.binary_cross_entropy_with_logits(value[rows,chosen],(ret+1)/2,reduction="none")
            v=(utility*(k==3)).sum()/max(1,3*n)
            cls=F.cross_entropy(actual.flatten(0,1),target.flatten(),ignore_index=-1,
                                 weight=scale,reduction="none").view_as(target)
            flow=(cls.sum(1)/(target>=0).sum(1).clamp_min(1)).sum()/len(ids)
            # Never assign a higher reward for a specific object lifetime.
            loss=pair+.12*stable+.55*v+.72*flow
            if not torch.isfinite(loss):raise ValueError("nonfinite")
            loss.backward()
            if step%100==0 or step+1==c.steps:
                summary.append(torch.stack((pair.detach(),stable.detach(),v.detach(),flow.detach())))
        torch.nn.utils.clip_grad_norm_(params,.8,error_if_nonfinite=True);opt.step()
        if summary:
            s=torch.stack(summary).sum(0).tolist()
            logs.append(dict(step=step+1,preference=s[0],stability=s[1],outcome=s[2],fate=s[3]))
            print("UPDATE",logs[-1],flush=True)
            save(c.job/"public.json",dict(phase="train",generation=5,roots=step+1,requested=c.steps,steps=step+1))
    del data
    meter=choose_threshold(net,hold,c.cap)
    thresholds=[meter["winner"]["threshold"],anchor["calibration"]["threshold"][1]]
    dst=c.out/"options.pt"
    info=dict(architecture="anonymous-flow-v1",width=c.width,expert_width=anchor["width"],
        seed=c.seed,steps=c.steps,batch=c.batch,lr=c.lr,reference=anchor["reference"],rules=anchor["rules"],
        parent=sha(c.expert),calibration=dict(threshold=thresholds,**meter),cohorts=receipts,
        code=sha(__file__),data=sha(Path(__file__).with_name("fate_data.py")),
        mechanism="lifetimes as actor-only auxiliary prediction; matched outcome prefixes; frozen terminal expert")
    torch.save(dict(info,state=net.state_dict(),optimizer=opt.state_dict()),dst)
    save(c.out/"manifest.json",dict(info,updates=logs,model=sha(dst)))
    print("SAVED",sha(dst),meter["winner"],flush=True)
    save(c.job/"public.json",dict(phase="done",generation=5,roots=c.steps,requested=c.steps,steps=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("root","job","out","expert"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--labels",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--steps",type=int,default=1200)
    p.add_argument("--width",type=int,default=96)
    p.add_argument("--batch",type=int,default=16)
    p.add_argument("--lr",type=float,default=.00065)
    p.add_argument("--cap",type=float,default=.04)
    train(p.parse_args())

