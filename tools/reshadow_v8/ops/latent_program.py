"""Learn a library of conditional programs rather than a library of labels.

An option is a policy over whole public trajectories. It has no imposed
interpretation (e.g., store, spend, pressure). All trajectories are sealed
engine self-play wins from the training schedule; an observed board, legal
menu, elapsed age and previous actual decisions suffice online. No terminal
time, latent assignment, membership of any deck or hidden state is supplied.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save
from episode_decoder import source_rows

class Motifs(nn.Module):
    def __init__(self,width,modes):
        super().__init__()
        d=width;self.k=modes
        def block(n):return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.scene=block(222)
        self.item=block(190)
        self.age=nn.Embedding(4,d)
        self.shared=block(3*d)
        self.policy=nn.Sequential(nn.SiLU(),nn.Linear(d,1))
        self.intent=nn.Sequential(block(3*d),nn.SiLU(),nn.Linear(d,modes))
        self.prior=nn.Sequential(block(d),nn.SiLU(),nn.Linear(d,modes))
    def point(self,s,a,t):
        shared=self.shared(torch.cat((s,a,s*a),-1))
        base=self.policy(shared)
        e=self.age(t.clamp(0,3))
        z=self.intent(torch.cat((shared,a*e,s*e),-1))
        # No option can change all logits by a common constant.
        return base,base+(z-z.mean(-1,keepdim=True))
    def forward(self,state,actions,pad,age):
        s=self.scene(state);a=self.item(actions)
        normal,opts=self.point(s[:,None].expand_as(a),a,age[:,None].expand_as(pad))
        return normal.squeeze(2).masked_fill(pad,-1.e4),opts.masked_fill(pad[:,:,None],-1.e4),self.prior(s)

def train(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1);c.out.mkdir()
    rng=np.random.default_rng(c.seed)
    cfg=json.loads((c.cases/"summary.json").read_text())
    if cfg["split"]!="train" or cfg["model"]!=sha(c.cases/"cases.pt") or cfg["origins"]!=sha(c.cases/"origins.npz"):
        raise ValueError("not sealed")
    m=torch.load(c.cases/"cases.pt",weights_only=True,map_location="cuda")
    with np.load(c.cases/"origins.npz",allow_pickle=False) as f:link=f["source"]
    offsets=[];acts=[];start=0
    for i,item in enumerate(cfg["inputs"]):
        d=c.root/item["source"];p=json.loads((d/"protocol.json").read_text())
        if (sha(d/"actions.npy.gz")!=item["data"] or p["split"]!="train" or p["bank"]!=m["rules"]
          or p["actor"]!=m["actor"] or sha(d/"arena/games.jsonl")!=item["game_hash"]):
            raise ValueError("not a training event stream")
        q,y=source_rows(d,m,link,np.flatnonzero(link[:,0]==i))
        q[:,1]+=start;start+=len(y);offsets.append(q);acts.append(y)
        save(c.job/"public.json",dict(phase="collect",generation=3,roots=i+1,requested=len(cfg["inputs"]),steps=start))
    menu=torch.cat(acts);del acts
    meta=np.concatenate(offsets).astype(int)
    owner=m["owner"].cpu().numpy()[meta[:,0]]
    age=m["age"].cpu().numpy().astype(int)[meta[:,0]]
    boundary=np.r_[0,np.flatnonzero(owner[1:]!=owner[:-1])+1]
    end=np.r_[boundary[1:],len(owner)]
    if not np.array_equal(owner[boundary],np.unique(owner)):raise ValueError("segment order")
    hold,ids=np.unique(link[:,:2],axis=0,return_inverse=True)
    held=(rng.permutation(len(hold))%7==0)[ids.reshape(-1)[owner[boundary]]]
    # Every start has two or more decisions and can span multiple turns.
    # Neither span nor length is an observation of the online model.
    first=age[boundary];valid=(end-boundary>=2)&(first>0)
    train_ids=np.flatnonzero(valid&~held);test_ids=np.flatnonzero(valid&held)
    edit=np.add.reduceat((meta[:,3]!=meta[:,4]).astype(int),boundary)
    critical=np.flatnonzero(valid&~held&(edit>0))
    print("CORPUS",len(train_ids),len(critical),len(test_ids),len(menu),flush=True)
    scal=m["scale"];weight=m["action_scale"];state=m["state"].float()/scal
    index=torch.as_tensor(meta,device="cuda")
    net=Motifs(c.width,c.modes).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.00085,weight_decay=.012)
    def tensor(a):return torch.as_tensor(a,device="cuda",dtype=torch.long)
    def run(units,shuffle):
        # Vary the first real decision without changing the observed suffix.
        start=boundary[units].copy()
        if shuffle:
            span=end[units]-start
            start+=(rng.uniform(0,1,len(units))*(span-1)*rng.integers(0,2,len(units))).astype(int)
        n=end[units]-start;B=len(units)
        i=np.repeat(np.arange(B),n)
        base=np.repeat(start-np.r_[0,n.cumsum()[:-1]],n)+np.arange(len(i))
        # No padding across menus: segmented normalizers include every legal
        # choice, not just the action logged by the behavior policy.
        count=meta[base,2];col=np.repeat(np.arange(len(i)),count)
        q=np.r_[0,count.cumsum()[:-1]]
        flat=np.repeat(meta[base,1]-q,count)+np.arange(len(col))
        rel=age[start[i]]-age[base]
        sid=tensor(i);gid=tensor(col);ids=tensor(base);elapsed=tensor(rel)
        x=net.scene(state[index[ids,0]])
        a=net.item(menu[tensor(flat)].float()/weight)
        neutral,options=net.point(x[gid],a,elapsed[gid])
        logits=torch.cat((neutral,options),1)
        # Each option is held fixed across the sequence when computing the
        # evidence. A different latent per move would evade the hard problem.
        maxima=logits.detach().new_full((len(i),c.modes+1),-1.e8)
        maxima.scatter_reduce_(0,gid[:,None].expand_as(logits),logits.detach(),"amax")
        centered=logits-maxima[gid]
        denom=torch.zeros_like(maxima).index_add_(0,gid,centered.exp())
        actual=tensor(q+meta[base,3])
        observed=centered[actual]-denom.log()
        logprior=net.prior(x[tensor(np.r_[0,n.cumsum()[:-1]])]).log_softmax(1)
        options=observed[:,1:]
        ll=options.new_zeros((B,c.modes)).index_add_(0,sid,options)
        evidence=logprior+ll
        post=evidence.softmax(1)
        marginal=evidence.logsumexp(1)
        balance=(post.mean(0)*((post.mean(0)*c.modes).clamp_min(1.e-8).log())).sum()
        loss=(-marginal.sum()/len(i))-.4*observed[:,0].mean()+.035*balance
        if shuffle:return loss
        # Teacher-forced *prefix* posterior: only already observed choices.
        # The next prediction is evaluated before seeing its target.
        cross=options.cumsum(0)-options
        resets=cross[tensor(np.r_[0,n.cumsum()[:-1]])]
        memory=logprior[sid]+cross-resets[sid]
        prior=logprior[sid]
        log_cond=(memory.log_softmax(1)+options).logsumexp(1)
        fresh=(prior+options).logsumexp(1)
        later=elapsed>0
        change=tensor(meta[base,3]!=meta[base,4]).bool()
        def agg(mask):
            return torch.stack((mask.float().sum(),observed[mask,0].sum(),fresh[mask].sum(),log_cond[mask].sum()))
        # Exact latent posterior usage is diagnostic, never an online input.
        return torch.stack([agg(torch.ones_like(later)),agg(later),agg(later&change)]),post.sum(0)
    for step in range(1,c.steps+1):
        batch=np.r_[rng.choice(train_ids,36),rng.choice(critical,12)]
        loss=run(batch,True)
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),3.,error_if_nonfinite=True);opt.step()
        if step%250==0 or step in (1,c.steps):
            print("MOTIF",step,round(float(loss),4),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=3,roots=step,requested=c.steps,
                                         steps=step,loss=float(loss)))
    net.eval()
    with torch.inference_mode():
        result=[];mass=[]
        for k in range(0,len(test_ids),64):
            r,mix=run(test_ids[k:k+64],False)
            result.append(r);mass.append(mix)
        agg=torch.stack(result).sum(0).cpu().numpy()
        use=torch.stack(mass).sum(0).cpu().numpy()
        report={k:dict(n=int(a[0]),plain=float(-a[1]/a[0]),fresh=float(-a[2]/a[0]),causal=float(-a[3]/a[0]))
                for k,a in zip(("all","later","later_edits"),agg)}
    path=c.out/"motifs.pt"
    torch.save(dict(kind="latent-program-v1",state=net.state_dict(),optimizer=opt.state_dict(),source=sha(__file__),
       cases=cfg["model"],width=c.width,modes=c.modes,bank=m["rules"],actor=m["actor"],scale=scal,weight=weight),path)
    summary=dict(schema="latent-program-v1",episodes=len(boundary),fit=len(train_ids),changes=len(critical),
            eligible=int(valid.sum()),test=len(test_ids),deals=len(hold),actions=len(meta),seed=c.seed,updates=c.steps,
            archive=cfg["model"],posterior=use.tolist(),holdout=report,sha=sha(path),code=sha(__file__))
    save(c.out/"summary.json",summary)
    print("SEALED",report,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=3,roots=c.steps,requested=c.steps,steps=c.steps))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","root","cases"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","steps","modes","width"):p.add_argument("--"+k,type=int,required=True)
    train(p.parse_args())
