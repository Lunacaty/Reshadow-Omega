"""Joint-use prior on pairs of anonymous public hand objects.

Observe co-exercise, not card names, acceptance labels or shaped rewards.
The auxiliary objective predicts the actual later use time of two CURRENT
objects. Their separate marginal hazards are estimated at the same time.
The output is a proposal distribution; only matched real games are allowed
to teach whether the proposal is preferable to spending the item now.
"""
from pathlib import Path
import argparse,gzip,json
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save


SLOTS=9
PAIR=torch.triu_indices(SLOTS,SLOTS,1)


def examples(path,labels,receipt,rng):
    cfg=json.loads((path/"protocol.json").read_text())
    s=json.loads((path/"summary.json").read_text())
    if (cfg["split"]!="train" or not cfg["extended"] or cfg["seed"]!=receipt["seed"]
        or receipt["rules"]!=cfg["bank"] or receipt["source"]!=sha(path/"summary.json")
        or receipt["labels"]!=sha(labels) or s["archive"]!=receipt["archive"] or s["archive"]!=sha(path/"actions.npy.gz")
        or s["returns"]!=sha(path/"returns.npz")):raise ValueError("wrong training source")
    with np.load(path/"returns.npz",allow_pickle=False) as r:
        valid=r["retain"]&r["valid"];score=r["score"]
    with np.load(labels,allow_pickle=False) as z:
        phase,use,age,legal=(z[k] for k in ("phase","use","delay","legal"))
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x,moves,xe=(np.load(f,allow_pickle=False) for _ in range(5))
        del moves
    if len(use)!=len(x) or len(phase)!=len(g) or len(x)!=h[:,2].sum():raise ValueError("misaligned")
    offsets=h[:,2].cumsum()-h[:,2]
    hand=(x[:,0]>0)&(x[:,1]>0)
    selfboard=(x[:,0]>0)&(x[:,2]>0)
    foe=(x[:,0]<0)&(x[:,2]>0)
    count=np.add.reduceat(hand.astype("i"),offsets)
    eligible=np.flatnonzero(phase&(count>=2)&(count<=SLOTS)&valid.flat[h[:,0]])
    # One random public snapshot within each represented own turn. Never
    # choose the time using a future action, a win, or a named skill.
    offered=rng.permutation(eligible)
    _,u=np.unique(h[offered,0].astype("i8")*4096+h[offered,4],return_index=True)
    rows=offered[u]
    if len(rows)>22000:rows=np.sort(rng.choice(rows,22000,replace=False))
    shifts=np.arange(h[rows,2].max())
    present=shifts[None]<h[rows,2,None]
    at=(offsets[rows,None]+shifts[None])*present
    belongs=hand[at]&present
    slot=np.cumsum(belongs,1)-1
    a,b=np.where(belongs)
    order=slot[a,b];ref=at[a,b]
    c=np.zeros((len(rows),SLOTS,77),dtype="f2")
    c[a,order,:52]=x[ref];c[a,order,52:76]=xe[ref];c[a,order,76]=legal[ref]
    stat=np.full((len(rows),SLOTS),-1,dtype="i1")
    stat[a,order]=np.where(use[ref]>=2,1+np.minimum(age[ref],3),0)
    area=np.zeros((len(rows),168),"f2");area[:,:16]=g[rows]
    for i,guard in enumerate((selfboard,foe)):
        p,q=np.where(guard[at]&present)
        piece=np.concatenate((x[at[p,q]],xe[at[p,q]]),1)
        block=np.zeros((len(rows),76),"f")
        np.add.at(block,p,piece.astype("f"))
        area[:,16+76*i:92+76*i]=block
    n,b=valid.shape
    hold=(rng.permutation(n)%11==0)[h[rows,0]//b]
    outcome=score.flat[h[rows,0]]
    return (c,area,stat,hold,outcome),dict(cohort=path.name,raw=s["archive"],labels=receipt["labels"],
            rows=len(rows),seed=cfg["seed"],rules=cfg["bank"],anchor=cfg["actor"])


class JointUse(nn.Module):
    def __init__(self,d):
        super().__init__()
        def proj(k):return nn.Sequential(nn.Linear(k,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.item=proj(77)
        self.scene=proj(168+d)
        self.individual=nn.Sequential(proj(3*d),nn.SiLU(),nn.Linear(d,5))
        self.pair=nn.Sequential(proj(5*d),nn.SiLU(),nn.Dropout(.07),nn.Linear(d,10))
        self.register_buffer("links",PAIR.clone(),persistent=False)

    def forward(self,hand,scene):
        exists=hand[:,:,0]>0
        x=self.item(hand)*exists[:,:,None]
        setting=self.scene(torch.cat((scene,x.sum(1)),1))
        e=setting[:,None].expand_as(x)
        indiv=self.individual(torch.cat((x,e,x*e),2))
        left,right=self.links
        a=x[:,left];b=x[:,right];z=setting[:,None].expand_as(a)
        coupling=self.pair(torch.cat((a+b,(a-b).abs(),a*b,z,(a+b)*z),2))
        return indiv,coupling[:,:,:5],coupling[:,:,5:]


def loss(net,hand,context,status,outcome):
    marginal,joint,payoff=net(hand,context)
    i,j=net.links
    a=status[:,i];b=status[:,j]
    pairlabel=torch.where((a==b)&(a>0),a,0)
    # Bin 4 means both observed at least 3 turns later, not necessarily
    # on the same turn (the source is deliberately coarsened here).
    valid=(a>=0)&(b>=0)
    use=F.cross_entropy(marginal.transpose(1,2),status,ignore_index=-1)
    pairs=F.cross_entropy(joint.transpose(1,2),pairlabel,reduction="none")
    result=payoff.gather(2,pairlabel[:,:,None]).squeeze(2)
    value=F.binary_cross_entropy_with_logits(result,((outcome[:,None]+1)/2).expand_as(result),reduction="none")
    def average(z):return ((z*valid).sum(1)/valid.sum(1).clamp_min(1)).mean()
    return use+average(pairs)+.35*average(value)


def train(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    archives=[];roots=[];seeds=set()
    for folder in c.labels:
        manifest=json.loads((folder/"manifest.json").read_text())
        if manifest["version"]!="anonymous-lineage-v1":raise ValueError("unknown labels")
        for r in manifest["receipts"]:
            name=r["group"];data,m=examples(c.root/name,folder/(name+".npz"),r,rng)
            if m["seed"] in seeds or (roots and any(roots[0][k]!=m[k] for k in ("anchor","rules"))):
                raise ValueError("cohort mismatch")
            roots.append(m);archives.append(data);seeds.add(m["seed"])
            print("LOAD",name,m["rows"],flush=True)
            save(c.job/"public.json",dict(generation=81,phase="collect",roots=len(roots),steps=sum(x["rows"] for x in roots)))
    hand,scene,status,held,score=[torch.as_tensor(np.concatenate(group),device="cuda")
                                  for group in zip(*archives)]
    del archives
    status=status.long();score=score.float()
    eligible=torch.nonzero(~held,as_tuple=True)[0]
    net=JointUse(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.0015,weight_decay=.02)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00012)
    for s in range(c.steps):
        p=eligible[torch.randint(len(eligible),(c.batch,),device="cuda")]
        value=loss(net,hand[p].float(),scene[p].float(),status[p],score[p])
        opt.zero_grad(set_to_none=True);value.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True);opt.step();sched.step()
        if (s+1)%150==0 or s+1==c.steps:
            print("FIT",s+1,float(value.detach()),flush=True)
            save(c.job/"public.json",dict(generation=81,phase="train",roots=s+1,requested=c.steps,steps=s+1))
    net.eval()
    with torch.no_grad():
        # Compare one highest-ranked deferred pair with ranking by product
        # of member marginals. No holdout outcome is used as a treatment.
        diag=np.zeros(6,dtype="i8")
        for p in torch.nonzero(held,as_tuple=True)[0].split(384):
            ind,joint,_=net(hand[p].float(),scene[p].float())
            i,j=net.links
            a=status[p][:,i];b=status[p][:,j]
            valid=(a>=0)&(b>=0)
            later=(a==b)&(a>=2)&(a<=3)
            u=ind.softmax(2)
            reference=(u[:,i,2:4]*u[:,j,2:4]).sum(2)
            plan=joint.softmax(2)[:,:,2:4].sum(2)
            def top(q):return later.gather(1,q.masked_fill(~valid,-1).argmax(1,True)).sum()
            diag+=np.array([len(p),int(valid.sum()),int(later.sum()),int(later.any(1).sum()),
                            int(top(plan)),int(top(reference))])
    desc=dict(architecture="joint-use-v1",seed=c.seed,steps=c.steps,width=c.width,origins=roots,
              split=dict(training=len(eligible),rows=len(status),held=diag.tolist()),
              diagnostics="snapshots,pairs,sameLater1or2,eligible,topLearned,topMarginal",
              labels="observed consumption: not observed, now, in 1, in 2, in 3+; terminal outcome by observed class",
              reference=roots[0]["anchor"],rules=roots[0]["rules"],script=sha(__file__))
    torch.save(dict(desc,state=net.state_dict(),optimizer=opt.state_dict(),schedule=sched.state_dict()),c.out/"pairs.pt")
    save(c.out/"manifest.json",dict(desc,model=sha(c.out/"pairs.pt")))
    print("SEALED",desc["split"],sha(c.out/"pairs.pt"),flush=True)
    save(c.job/"public.json",dict(generation=81,phase="done",roots=c.steps,requested=c.steps,steps=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","root"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--labels",type=Path,nargs="+",required=True);p.add_argument("--seed",type=int,required=True)
    p.add_argument("--batch",type=int,default=192);p.add_argument("--steps",type=int,default=2400)
    p.add_argument("--width",type=int,default=96);train(p.parse_args())

