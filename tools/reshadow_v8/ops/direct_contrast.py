"""Direct neural comparisons on natural matched root interventions (R74).

Direct moves only. A plan's estimated advantage when its controller promises
to keep something is NOT assigned to an unassisted move. No card labels,
deck names, vote counts, outcome fields or privileged information at test time.
"""
from pathlib import Path
import argparse,copy,json
import numpy as np
import torch
from torch import nn
from wave import sha,save
from transaction_map import encode,read

REV="unbound-contrast-74"

class Price(nn.Module):
    """Swap the two choices: loss/gain swap exactly; tie mass stays put."""
    def __init__(self):
        super().__init__()
        self.scene=nn.Sequential(nn.Linear(423,128),nn.LayerNorm(128),nn.SiLU(),nn.Dropout(.10),nn.Linear(128,64))
        self.action=nn.Sequential(nn.Linear(166,96),nn.SiLU(),nn.Linear(96,64))
        self.pair=nn.Sequential(nn.Linear(320,112),nn.SiLU(),nn.Linear(112,48),nn.SiLU(),nn.Linear(48,1))
    def judge(self,c,left,right):
        return self.pair(torch.cat((c,left,right,right-left,c*(right-left)),dim=-1)).squeeze(-1)
    def logits(self,c,left,right):
        rise=self.judge(c,left,right);fall=self.judge(c,right,left)
        return torch.stack((fall,torch.zeros_like(rise),rise),-1)
    def forward(self,x):
        return self.logits(self.scene(x[:,:423]),self.action(x[:,423:589]),self.action(x[:,589:]))
    def all(self,g,x,y,ep,anchor):
        # Explicit fp16 round-trip matches the immutable training stream.
        g=g[:,:15].half().float()
        x=torch.cat((x[...,:17],x[...,18:]),-1).half().float()
        own=x[...,0]>0;hand=x[...,1]>0;board=x[...,2]>0
        groups=(own&hand,own&board,~own&board,~(board|(own&hand)))
        parts=[g]
        for m in groups:
            keep=(m&~ep)[...,None]
            vec=x*keep
            avg=vec.sum(1)/keep.sum(1).clamp_min(1)
            high=vec.masked_fill(ep[...,None],-torch.inf).amax(1)
            high=torch.where(ep.all(1,keepdim=True),torch.zeros_like(high),high)
            parts.extend([avg,high])
        ctx=self.scene(torch.cat(parts,-1))
        act=self.action(torch.cat((y[...,:12],y[...,15:33],y[...,34:85],y[...,86:137],y[...,138:]),-1).half().float())
        pivot=act[torch.arange(len(anchor),device=g.device),anchor]
        return self.logits(ctx[:,None].expand_as(act),pivot[:,None].expand_as(act),act)

def evidence(p):
    d=read(p/"protocol.json");s=read(p/"summary.json")
    if (d["split"]!="train" or d["version"] not in ("paired-menu-64","paired-revision-65") or
        s["unknown"] or s["mulligan_difference"] or s["unchanged_mismatch"] or s["complete"]!=d["count"]
        or s["tape"]["sha"]!=sha(p/"opportunities.npz") or s["receipt"]!=sha(p/"arena/games.jsonl")
        or d["assignment"]!=sha(p/"assignment.json")):raise ValueError("unsealed training sibling")
    with np.load(p/"opportunities.npz",allow_pickle=False) as f:
        h,g,x,y,menu,n,z=[f[k] for k in ("h","g","x","y","menu","size","labels")]
    start=n.cumsum()-n
    row=np.repeat(np.arange(len(n)),n)
    keep=(menu[:,1]==0)&(menu[:,0]!=h[row,5])&(menu[:,2:]>=0).all(1)&(menu[start[row],2:]>=0).all(1)
    u=np.flatnonzero(keep);j=row[u];action=menu[u,0]
    if not (np.all(menu[start,0]==h[:,5]) and np.all(z[:,2]==h[:,5]) and
        np.all(menu[start+z[:,10],0]==z[:,3]) and np.all(n>=2) and np.all(action<h[j,4])):
        raise ValueError("candidate identity")
    # Two exploratory worlds for every tested unbound alternative.
    # Four further worlds are available only for a frozen nomination.
    diff=(menu[u,2:]-menu[start[j],2:])*.5
    loss=np.maximum(-diff,0).sum(1);gain=np.maximum(diff,0).sum(1)
    score=np.stack((loss,2-loss-gain,gain),-1).astype("f")
    trial=(u==start[j]+z[j,10])&(z[j,9]==0)
    extra=z[j,5]-z[j,6]
    further=np.stack((z[j,8],4-z[j,7]-z[j,8],z[j,7]),1)
    score+=trial[:,None]*further
    score/=score.sum(1,keepdims=True)
    offset=h[:,4].cumsum()-h[:,4]
    base=y[offset+h[:,5]]
    context=encode(g,x,h[:,3],base,base)
    option=y[offset[j]+action]
    clean=np.concatenate((option[:,:12],option[:,15:33],option[:,34:85],option[:,86:137],option[:,138:]),1)
    obs=np.concatenate((context[j,:589],clean),1).astype("f")
    if not np.isfinite(obs).all() or np.min(score)<0:raise ValueError("invalid observation")
    return dict(obs=obs,labels=score,game=h[j,0]//2,q=j,a=action,turn=h[j,2],
        check=trial,confirmed=extra*.5,branch=diff.mean(1),roots=len(h),count=d["count"],
        source=sha(p/"summary.json"),bank=d["bank"],actor=d["actor"],finish=d["finish"],seed=d["seed"])

def predict(nets,feat):
    q=torch.stack([net(feat).softmax(-1) for net in nets])
    v=q[:,:,2]-q[:,:,0]
    return v.mean(0)-v.std(0,unbiased=False),v.amin(0),q.mean(0)

def merge(paths,seed):
    rnd=np.random.default_rng(seed);blocks=[]
    meta={};used=set();offset=0
    for p in paths:
        d=evidence(p)
        if d["seed"] in used:raise ValueError("repeated league")
        used.add(d["seed"])
        for k in ("bank","actor","finish"):
            if k in meta and d[k]!=meta[k]:raise ValueError("heterogeneous reference")
            meta[k]=d[k]
        meta.setdefault("sources",[]).append(d["source"])
        meta.setdefault("counts",[]).append([d["count"],d["roots"],len(d["q"]),int(d["check"].sum())])
        d["split"]=(rnd.permutation(d["count"])%8)[d["game"]]
        d["q"]=d["q"]+offset;offset+=d["roots"];blocks.append(d)
    data={k:np.concatenate([d[k] for d in blocks]) for k in blocks[0] if isinstance(blocks[0][k],np.ndarray)}
    return meta,data

@torch.inference_mode()
def evaluate(nets,data,x,ix,cuts=None):
    def scores(ids):return torch.stack(predict(nets,x[ids])[:2],-1).cpu().numpy()
    v=np.concatenate([scores(ids) for ids in np.array_split(ix,max(1,len(ix)//512))])
    order=np.lexsort((-v[:,0],data["q"][ix]))
    qid=data["q"][ix[order]]
    top=order[np.r_[True,qid[1:]!=qid[:-1]]]
    z=ix[top];raw=v[top,0];consensus=v[top,1]>0
    if cuts is None:cuts=[max(.001,float(np.quantile(raw,q))) for q in (.88,.93,.96,.98,.99)]
    out=[]
    for cut in cuts:
        chosen=(raw>=cut)&consensus
        h=z[chosen];pair=data["branch"][h]
        independent=h[data["check"][h]]
        re=data["confirmed"][independent]
        out.append(dict(cut=cut,n=len(h),roots=len(z),plus=int((pair>0).sum()),minus=int((pair<0).sum()),
          net=float(pair.sum()),mass=float(np.linalg.norm(pair)),early=int((data["turn"][h]<=4).sum()),
          verified=len(independent),approved_net=float(re.sum()),verified_good=int((re>0).sum()),verified_bad=int((re<0).sum())))
    return out

def run(c):
    if c.steps<100 or len(c.source)<2:raise ValueError("missing blocks")
    torch.set_num_threads(1);c.out.mkdir()
    meta,d=merge(c.source,c.seed);print("DIRECT TRAIN",meta["counts"],flush=True)
    x=torch.tensor(d["obs"],device="cuda")
    y=torch.tensor(d["labels"],device="cuda")
    split=d["split"]
    train=np.flatnonzero(split<6);tune=np.flatnonzero(split==6);held=np.flatnonzero(split==7)
    nets=[];restart=[];picked=[]
    def progress(step,phase):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=step,
              steps=step,requested=3*c.steps,workers=1))
    w=1/np.bincount(d["q"])[d["q"][train]]
    for j in range(3):
        key=c.seed+19*j
        torch.manual_seed(key);rnd=np.random.default_rng(key)
        net=Price().cuda();opt=torch.optim.AdamW(net.parameters(),lr=.0016,weight_decay=.02)
        best=np.inf;done=0;snap=None
        # Sample roots uniformly, not in proportion to legal fan-out.
        alias=rnd.choice(train,size=(c.steps,320),p=w/w.sum())
        progress(j*c.steps,"train")
        for step,ids in enumerate(alias,1):
            net.train()
            logits=net(x[ids]);loss=-(logits.log_softmax(-1)*y[ids]).sum(-1).mean()
            opt.zero_grad(set_to_none=True);loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.75);opt.step()
            if step%100==0 or step==c.steps:
                net.eval()
                with torch.no_grad():
                    value=float(-(net(x[tune]).log_softmax(-1)*y[tune]).sum(-1).mean())
                if value<best:
                    best=value;done=step
                    snap=copy.deepcopy(dict(state=net.state_dict(),step=step,optimizer=opt.state_dict(),
                        cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state(),key=key))
                progress(j*c.steps+step,"train")
        net.load_state_dict(snap["state"]);net.eval()
        restart.append(snap);nets.append(net);picked.append((done,best))
        print("BEST",j,done,best,flush=True)
    tune_score=evaluate(nets,d,x,tune)
    # The operating point is chosen on dev only. One proposal per window;
    # require model agreement, capped coverage and positive paired support.
    keep=[r for r in tune_score if r["n"]>=25 and r["approved_net"]>=0 and r["net"]>0]
    choice=max(keep or tune_score,key=lambda r:r["net"]-1.65*r["mass"])
    test=evaluate(nets,d,x,held,[choice["cut"]])[0]
    approved=bool(keep and test["n"]>=18 and test["net"]>test["mass"] and test["approved_net"]>=0)
    entry=dict(version=REV,cut=choice["cut"],states=[m.state_dict() for m in nets],**meta)
    torch.save(entry,c.out/"contrast.pt");torch.save(dict(**entry,seed=c.seed,steps=c.steps,restart=restart),c.out/"restart.pt")
    save(c.out/"summary.json",dict(version=REV,sha=sha(c.out/"contrast.pt"),restart=sha(c.out/"restart.pt"),
        **meta,updates=3*c.steps,selected=picked,train=len(train),tune=tune_score,chosen=choice,held=test,
        seed=c.seed,trial=approved,scope="internal unused roots; common counterfactual worlds, no deployment claims"))
    print("DIRECT PROPOSAL",approved,choice,test,flush=True);progress(c.steps*3,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--source",nargs="+",type=Path,required=True)
    for k in ("seed","steps","generation"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
