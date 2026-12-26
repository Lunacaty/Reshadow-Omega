"""Ask an earlier question: which legal action will make a new option?

Auxiliary targets are measured in the acting seat's own observed hand.
A formation is the first appearance of a physical object at the NEXT
main decision of the same turn. An exercise is an actual play, transform
or consumption as material. IDs are only equality keys, never features.
Unobserved outcomes are not negatives for the game winner. The auxiliary
distribution only proposes actions; utility is the real engine outcome.
"""
from pathlib import Path
from itertools import groupby
import json,gzip,argparse
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save


def trajectories(path,rng):
    s=json.loads((path/"summary.json").read_text());p=json.loads((path/"protocol.json").read_text())
    d=json.loads((path/"arena/design.json").read_text())
    if p["split"]!="train" or d["mode"]!="frontier" or d.get("revisit") or not p["extended"]:
        raise ValueError("only spontaneous training siblings")
    if (sha(path/"actions.npy.gz")!=s["archive"] or sha(path/"returns.npz")!=s["returns"] or
         sha(path/"programs.json")!=p["programs"]):raise ValueError("incorrect train receipt")
    with np.load(path/"returns.npz",allow_pickle=False) as z:
        eligible=z["valid"]&z["retain"];results=z["score"]
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x,y,xe,ye=(np.load(f,allow_pickle=False) for _ in range(6))
    if len(h)!=s["saved_rows"] or h[:,2].sum()!=len(x) or h[:,3].sum()!=len(y):
        raise ValueError("misaligned actor tensors")
    n,b=eligible.shape;seat=json.loads((path/"programs.json").read_text())["seat"]
    order=h[:,0].argsort(kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=n*b).cumsum()]
    offset=h[:,2:4].cumsum(0)-h[:,2:4]
    obs=[];seen=set()
    def key(e):return e["game"] if "game" in e else e["stamp"]["i"]*b+e["stamp"]["lseat"]
    with gzip.open(path/"arena/private_steps.jsonl.gz","rb") as f:
        for gid,seq in groupby(map(json.loads,f),key):
            if gid in seen or gid>=n*b:raise ValueError("invalid physical history")
            seen.add(gid)
            if not eligible.flat[gid]:continue
            who=seat[gid//b]
            idx=order[cuts[gid]:cuts[gid+1]]
            j=0;trace=[]
            for e in seq:
                a=e.get("stamp",e)
                if a["seat"]!=who:continue
                k=-1
                if a["legal"]>1:
                    k=idx[j];j+=1
                    if (a["turn"],a["seat"],a["legal"],a["picked"])!=(h[k,4],h[k,1],h[k,3],h[k,5]):
                        raise ValueError("pre-action trace mismatch")
                if "stamp" not in e:continue
                # No card definitions, deck labels, opponent hands, future
                # random stream or intervention labels enter the samples.
                hand={v[0] for v in a["hand"]};spent=set()
                if a["kind"] in ("PlayCard","FuseCards") and a.get("src") in hand:spent.add(a["src"])
                for obj in a.get("mats") or []:
                    if obj in hand:spent.add(obj)
                trace.append((k,a["turn"],hand,spent))
            if j!=len(idx):raise ValueError("missing actor decisions")
            # Exclude turn changes: the next deal is not credited to the
            # last decision of the previous turn.
            future={};activated={}
            for z in range(len(trace)-1,-1,-1):
                k,t,current,used=trace[z]
                future={k2:v for k2,v in future.items() if k2 in current}
                for obj in used:future[obj]=t
                activated.setdefault(t,set()).update(used)
                if not z:continue
                before,clock,old,_=trace[z-1]
                if before<0 or clock!=t:continue
                born=current-old
                label=int(bool(born))
                for obj in born:
                    when=future.get(obj)
                    if when is None:continue
                    label=max(label,2 if when==t else 4 if len(activated[when])>1 else 3)
                obs.append((before,label))
    if len(seen)!=n*b:raise ValueError("physical observations")
    # Uniform sampling inside an entire training cohort. Never upsample a
    # named action, an example, a victory, or challenge-like states.
    obs=np.asarray(obs)
    if len(obs)>135000:obs=obs[rng.choice(len(obs),135000,replace=False)]
    take=obs[:,0];phase=obs[:,1]
    row=offset[take,1]+h[take,5]
    table=np.zeros((len(take),440),dtype="f2")
    table[:,:16]=g[take];table[:,244:416]=y[row];table[:,416:]=ye[row]
    for start in range(0,len(take),8192):
        ids=take[start:start+8192]
        cols=np.arange(h[ids,2].max())
        mask=cols[None]<h[ids,2,None]
        rows=(offset[ids,0,None]+cols[None])*mask
        ent=x[rows,:3]
        self_=ent[:,:,0]>0
        for z,view in enumerate((self_&(ent[:,:,1]>0),self_&(ent[:,:,2]>0),~self_&(ent[:,:,2]>0))):
            u,v=np.where(mask&view);loc=rows[u,v]
            full=np.concatenate((x[loc],xe[loc]),1)
            area=np.zeros((len(ids),76),"f")
            np.add.at(area,u,full.astype("f"))
            table[start:start+len(ids),16+z*76:92+z*76]=area
    valid=(rng.permutation(n)%11==0)[h[take,0]//b]
    targets=np.stack((phase,results.flat[h[take,0]],valid),1).astype("i1")
    meta=dict(name=path.name,archive=s["archive"],returns=s["returns"],actor=p["actor"],rules=p["bank"],
              seed=p["seed"],rows=len(take),phases=np.bincount(phase,minlength=5).tolist())
    print("PRODUCERS",meta["name"],meta["phases"],flush=True)
    return table,targets,meta


def project_public(g,x,ep):
    own=(x[:,:,0]>0)&~ep
    hand=own&(x[:,:,1]>0)
    allies=own&(x[:,:,2]>0)
    enemy=(x[:,:,0]<0)&(x[:,:,2]>0)&~ep
    scene=torch.stack((hand,allies,enemy),1).float()@x
    return torch.cat((g,scene.flatten(1)),1)


class Producer(nn.Module):
    def __init__(self,d):
        super().__init__()
        def layers(n):return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.item=layers(76)
        self.state=layers(3*d+16)
        self.action=layers(196)
        self.consequence=nn.Sequential(layers(3*d),nn.SiLU(),nn.Dropout(.06),nn.Linear(d,10))

    def forward(self,scene,action):
        area=self.item(scene[:,16:].view(-1,3,76))
        context=self.state(torch.cat((scene[:,:16],area.flatten(1)),1))
        acts=self.action(action)
        if acts.ndim==3:context=context[:,None].expand_as(acts)
        z=self.consequence(torch.cat((acts,context,context*acts),-1))
        return z[...,:5],z[...,5:]


def train(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed);seen=set();samples=[];features=[];targets=[]
    for i,p in enumerate(c.sources):
        x,y,d=trajectories(p,rng)
        if d["seed"] in seen or (i and any(d[k]!=samples[0][k] for k in ("actor","rules"))):
            raise ValueError("inconsistent actor or repeated source")
        samples.append(d);seen.add(d["seed"]);features.append(x);targets.append(y)
        save(c.job/"public.json",dict(generation=81,phase="collect",roots=i+1,requested=len(c.sources),
                                       steps=sum(q["rows"] for q in samples)))
    v=torch.as_tensor(np.concatenate(features),device="cuda")
    h=torch.as_tensor(np.concatenate(targets),device="cuda").long()
    del features,targets
    fit=torch.where(h[:,2]==0)[0];held=torch.where(h[:,2]==1)[0]
    net=Producer(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.0016,weight_decay=.018)
    lr=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00012)
    for s in range(c.steps):
        k=fit[torch.randint(len(fit),(c.batch,),device="cuda")]
        p=v[k].float();cls=h[k,0]
        outcome,q=net(p[:,:244],p[:,244:])
        utility=q.gather(1,cls[:,None]).squeeze(1)
        loss=F.cross_entropy(outcome,cls)+.4*F.binary_cross_entropy_with_logits(utility,(h[k,1]+1)*.5)
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True);opt.step();lr.step()
        if (s+1)%200==0:
            print("TRAIN",s+1,float(loss.detach()),flush=True)
            save(c.job/"public.json",dict(generation=81,phase="train",roots=s+1,requested=c.steps,steps=s+1))
    net.eval()
    with torch.no_grad():
        pred=[]
        for k in held.split(2048):
            p=v[k].float();z,q=net(p[:,:244],p[:,244:])
            pred.append(z.softmax(1))
        forecast=torch.cat(pred)
        labels=h[held,0]
        stats=dict(train_count=len(fit),held_count=len(held),
                   later_joint=int((labels==4).sum()),appears=int((labels>0).sum()))
        for name,target,prob in (("formation",labels>0,1-forecast[:,0]),("future_joint",labels==4,forecast[:,4])):
            n=max(1,len(held)//10)
            stats[name]=dict(top=n,hits=int(target[prob.topk(n).indices].sum()),
                expected=float(prob.mean()),observed=float(target.float().mean()))
    meta=dict(architecture="producer-v1",seed=c.seed,width=c.width,steps=c.steps,stats=stats,origins=samples,
        reference=samples[0]["actor"],rules=samples[0]["rules"],script=sha(__file__),
        labels="no new hand object at next same-turn main / new but unused / same turn / delayed / delayed with other")
    torch.save(dict(meta,state=net.state_dict(),optimizer=opt.state_dict(),schedule=lr.state_dict()),c.out/"producer.pt")
    save(c.out/"manifest.json",dict(meta,digest=sha(c.out/"producer.pt")))
    print("SEALED",stats,sha(c.out/"producer.pt"),flush=True)
    save(c.job/"public.json",dict(generation=81,phase="done",roots=c.steps,requested=c.steps,steps=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--batch",type=int,default=512)
    p.add_argument("--steps",type=int,default=3200);p.add_argument("--width",type=int,default=112)
    train(p.parse_args())

