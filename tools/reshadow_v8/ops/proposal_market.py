"""Learning to ask better questions, not to enforce an untested answer.

Train on complete six-way counterfactual comparison records, including
rejections and the alternatives the policy did NOT choose. Scores orient
each proposal for its expected value versus the original root action, under
three independently executed continuation styles. The network only proposes;
the normal planner remains the only authority to accept a proposal.
"""
from pathlib import Path
import math,json,argparse
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import save,sha,V8RuleBank
from program_student import CAPSULE,BOOTSTRAP,VERSION
from finish_sequence import anonymous,block

DOMAIN="alternative-pricing-v1"
def read(p):return json.loads(p.read_text())
def notes(path,bank):
    source=read(path/"protocol.json");s=read(path/"summary.json")
    digest=sha(path/"playbook.npz")
    if (source["split"]!="train" or source["solver"]!=0 or not source["learn_live"] or
        bank.rules_hash!=source["bank"] or digest!=s["teacher"]["file"] or s["unknown"] or
        s["incomplete"] or s["receipt"]!=sha(path/"arena/games.jsonl")):
        raise ValueError("not a complete training ballot")
    if digest!=BOOTSTRAP and (source["version"]!=VERSION or source["policy"]!=CAPSULE):
        raise ValueError("unknown proposal stream")
    log={(r["id"],a["turn"]):a for r in map(json.loads,(path/"arena/games.jsonl").open())
                                for a in r["ballot"]["reviews"]}
    with np.load(path/"playbook.npz",allow_pickle=False) as d:
        h=d["h"];idx=np.flatnonzero(h[:,7]==1)
        if len(idx)!=len(log):raise ValueError("missing proposals")
        terms=[]
        for l in h[idx]:
            v=log[l[0],l[1]]
            if (v["coverage"]!=3 or v["initial"]!=l[4] or v["alternative"]!=l[6] or v["initial"]==v["alternative"]):
                raise ValueError("broken assignment")
            rate=np.array(v["advantages"]);se=np.array(v["uncertainty"])
            if len(rate)!=6 or np.any(~np.isfinite(rate+se)):raise ValueError("invalid menu")
            # Signed improvement of the alternative after settling both
            # counterpart plans; and the lower-bound best rival margin.
            joint=rate[1::2]-rate[0::2]
            edge=rate-se
            extra=edge[1::2].max()-edge[0::2].max()
            terms.append((*joint,extra,v["program"]%2))
        n=h[idx,3]
        off=(np.cumsum(h[:,3])-h[:,3])[idx]
        rows=np.arange(n.sum())+np.repeat(off-n.cumsum()+n,n)
        count=h[idx,2]
        start=(np.cumsum(h[:,2])-h[:,2])[idx]
        slots=np.arange(count.sum())+np.repeat(start-count.cumsum()+count,count)
        out=dict(g=d["g"][idx,:15],a=d["a"][idx],x=d["x"][slots],xe=d["xe"][slots],
                 y=d["y"][rows],ye=d["ye"][rows],n=n,m=count,base=h[idx,4],alternate=h[idx,6],
                 target=np.asarray(terms,"f"),initial=h[idx,:2])
    return out,digest

def combine(exc):
    z={k:np.concatenate([d[k] for d in exc]) for k in exc[0]}
    z["y0"]=z["n"].cumsum()-z["n"]
    z["x0"]=z["m"].cumsum()-z["m"]
    return {k:torch.as_tensor(d,device="cuda") for k,d in z.items()}

def batch(z,i):
    def get(off,n):
        count=z[n][i]
        step=torch.arange(int(count.max()),device="cuda")[None]
        return z[off][i,None]+torch.minimum(step,count[:,None]-1),step>=count[:,None]
    o,e=get("x0","m");l,p=get("y0","n")
    return (z["g"][i].float(),z["a"][i].float(),z["x"][o].float(),z["xe"][o].float(),
            z["y"][l].float(),z["ye"][l].float(),e,p,z["base"][i].long())

class Proposal(nn.Module):
    def __init__(self,w):
        super().__init__()
        self.ctx=nn.Sequential(nn.LayerNorm(192),nn.Linear(192,w),nn.SiLU())
        self.obj=block(75,w)
        self.card=block(190,w)
        self.action=block(w*3,w)
        self.table=block(w*4+15,w)
        self.relation=block(w*5,w)
        self.finish=nn.Sequential(nn.LayerNorm(w),nn.SiLU(),nn.Dropout(.08),nn.Linear(w,6))

    def forward(self,g,a,x,xe,y,ye,ep,pad,base):
        def mean(q,m):
            return q.masked_fill(m[:,:,None],0).sum(1)/(~m).sum(1,keepdim=True).clamp_min(1)
        v=self.obj(torch.cat((x[:,:,:17],x[:,:,18:],xe),-1))
        roster=F.pad(v.masked_fill(ep[:,:,None],0.),(0,0,1,0))
        r=torch.arange(len(x),device=x.device)
        def ptr(c):
            return roster[r[:,None],(y[:,:,c]*32).round().long().clamp(0,x.size(1))]
        cards=self.card(torch.cat((anonymous(y),ye),-1))
        act=self.action(torch.cat((cards,ptr(12),ptr(13)),2))
        ref=act[r,base]
        center=self.table(torch.cat((g[:,:15],self.ctx(a),ref,mean(v,ep),mean(act,pad)),1))
        h=center[:,None].expand_as(act);bias=ref[:,None].expand_as(act)
        return self.finish(self.relation(torch.cat((act,h,act*h,bias,act-bias),2)))

def receive(c,bank):
    origins=[c.initial]
    for g in range(2,c.last+1):
        mark=read(c.queue/f"g{g:03}.final.json")
        if mark["generation"]!=g:raise ValueError("wrong intake")
        d=c.training/mark["intake"]
        if d.name.split("_")[1]!="collect":raise ValueError("not a collection batch")
        origins.append(d)
    sheets,proof=[],[]
    for d in origins:
        x,s=notes(d,bank)
        sheets.append(x);proof.append([d.name,s,len(x["n"])])
    return combine(sheets[:-2]),combine(sheets[-2:]),proof

def score(q):
    # All three differences are trained in terminal-score units scaled by
    # ten. Avoid relying solely on learned adoption frequency.
    return (.5*q[:,:3].mean(1)+.5*q[:,3]+.15*q[:,4].sigmoid())

def proposal_score(z,taboo):
    # Ensemble over differently initialized causal models. "Support" is
    # the probability that such a question occurred under the old proposer.
    n,b,m,f=z.shape
    crossed=z.reshape(n*b*m,f)
    s=score(crossed).reshape(n,b,m)
    support=z[:,:,:,5].masked_fill(taboo[None],-1e4).softmax(-1).mean(0)
    return s.mean(0),s.std(0),support

def propose(q,pad,base,old):
    r=torch.arange(len(q[0]),device=old.device)
    taboo=pad.clone()
    taboo[r,base]=True
    mu,sig,support=proposal_score(q,taboo)
    fresh=(~taboo)&(support>=.045)
    fresh[r,old]=False
    invited=(mu-sig).masked_fill(~fresh,-1.e4)
    peak,alt=invited.max(1)
    margin=peak-(mu+sig)[r,old]
    choose=(margin>.045)&(peak>0)
    return torch.where(choose,alt,old),torch.stack((mu[r,old],peak,margin,choose.float()),1)

def test(models,d):
    acc=[];params=[]
    with torch.inference_mode():
        allrows=torch.arange(len(d["n"]),device="cuda")
        stride=allrows[torch.argsort(d["n"])]
        for i in stride.split(160):
            args=batch(d,i)
            out=torch.stack([net(*args) for net in models])
            old=d["alternate"][i].long()
            alt,meta=propose(out,args[-2],args[-1],old)
            r=torch.arange(len(i),device=i.device)
            opp=out[:,r,old,:].mean(0)
            acc.append(torch.cat((meta,d["target"][i],opp,i.float()[:,None]),1).cpu().numpy())
    x=np.concatenate(acc);x=x[x[:,-1].argsort()]
    eta=x[:,0];truth=x[:,4:7].mean(1);decision=x[:,8];edge=x[:,7]
    def report(idx):
        return dict(n=len(idx),mean=float(truth[idx].mean()),edge=float(edge[idx].mean()),
             accepted=int(decision[idx].sum()),positive=int((edge[idx]>.006).sum()))
    low,_,_,high=np.array_split(np.argsort(eta),4)
    trial=x[:,3]>0
    metrics=dict(total=report(np.arange(len(x))),bottom=report(low),top=report(high),switch=int(trial.sum()),
            old_removed=report(np.flatnonzero(trial)) if trial.any() else None)
    # Excludes cost of a fresh cohort unless the signed estimate discriminates
    # the old legal challenger. No claim here about any unobserved move.
    metrics["run"]=bool(metrics["top"]["mean"]>metrics["bottom"]["mean"]+.02 and
                        metrics["top"]["edge"]>metrics["bottom"]["edge"] and trial.sum()>=100)
    return metrics,x

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    bank=V8RuleBank.from_json(c.bank)
    c.out.mkdir()
    train,dev,proof=receive(c,bank)
    save(c.out/"protocol.json",dict(version=DOMAIN,source=sha(__file__),data=proof,units="three independent paired worlds",
         seed=c.seed,steps=c.steps,width=c.width,dev=proof[-2:],last=c.last,
         rules=bank.rules_hash,only="rank proposed questions, never apply without ordinary full-plan ballot"))
    models=[];states=[];losses=[]
    size=len(train["n"])
    buckets=[torch.where((train["n"]>lo)&(train["n"]<=hi))[0] for lo,hi in [(1,8),(8,24),(24,64),(64,8192)]]
    counts=np.array([len(b) for b in buckets]);rng=np.random.default_rng(c.seed)
    for member in range(3):
        net=Proposal(c.width).cuda();opt=torch.optim.AdamW(net.parameters(),lr=.0012,weight_decay=.04)
        rate=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00012)
        for step in range(c.steps):
            group=buckets[rng.choice(len(buckets),p=counts/counts.sum())]
            i=group[torch.randint(len(group),(min(len(group),128),),device="cuda")]
            args=batch(train,i)
            r=torch.arange(len(i),device="cuda")
            q=net(*args)
            alt=train["alternate"][i].long()
            y=train["target"][i]
            pred=q[r,alt]
            joint=F.smooth_l1_loss(pred[:,:4],y[:,:4]*10,beta=.65)
            changes=F.binary_cross_entropy_with_logits(pred[:,4],y[:,4])
            legal=args[-2].clone();legal[r,args[-1]]=True
            support=F.cross_entropy(q[:,:,5].masked_fill(legal,-1e4),alt)
            loss=joint+.12*changes+.035*support
            opt.zero_grad(set_to_none=True);loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),1);opt.step();rate.step()
            if step%140==0 or step==c.steps-1:
                losses.append([member,step+1,float(joint.detach()),float(changes.detach()),float(support.detach())])
                n=c.steps*member+step+1
                save(c.job/"public.json",dict(generation=member+1,phase="train",steps=n,roots=n,requested=c.steps*3))
        models.append(net.eval());states.append(dict(optimizer=opt.state_dict(),rng=torch.cuda.get_rng_state(),schedule=rate.state_dict()))
    metrics,x=test(models,dev)
    if not np.isfinite(x).all():raise ValueError("invalid projection")
    np.savez_compressed(c.out/"held.npz",rows=x)
    torch.save(dict(kind=DOMAIN,bank=bank.rules_hash,anchor=CAPSULE,width=c.width,source=sha(__file__),
                    models=[q.state_dict() for q in models],run=metrics["run"]),c.out/"proposer.pt")
    torch.save(dict(states=states,steps=c.steps,rng=rng.bit_generator.state),c.out/"restart.pt")
    save(c.out/"summary.json",dict(calibration=metrics,sha=sha(c.out/"proposer.pt"),
        restart=sha(c.out/"restart.pt"),groups=size,parameters=sum(p.numel() for p in models[0].parameters()),history=losses))
    print("PROPOSER",size,metrics,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","queue","training","initial"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("width","steps","seed","last"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
