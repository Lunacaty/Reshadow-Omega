"""Learn a legal policy conditioned on how a solved self-play suffix used
resources. At inference an endpoint is a hypothesis, never an observation.
Only the unit-free role features from the current menu are available.
"""
import argparse, gzip, json
from pathlib import Path
from itertools import groupby
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha
from episode_decoder import source_rows
from episode_memory import encode_act,encode_state


def endings(src,origins):
    """Link a voluntary pass at a playable menu to later consumption.
    Identities are equality keys only. A gap in continuous hand presence
    (or a change of form) severs the link. Keep one label per episode.
    """
    meta=json.loads((src/"protocol.json").read_text())
    seats=json.loads((src/"programs.json").read_text())["seat"]
    b=meta["branches"]
    def key(r):
        if "game" in r:return r["game"]
        return r["stamp"]["i"]*b+r["stamp"]["lseat"]
    ids={int(i*b+k):q for q,(_,i,k) in enumerate(origins)}
    labels=np.full(len(ids),-1,dtype=int)
    with gzip.open(src/"arena/private_steps.jsonl.gz","rb") as f:
        for gid,seq in groupby(map(json.loads,f),key):
            if gid not in ids:continue
            who=seats[gid//b]
            pending={}
            spent=set()
            last=-1
            for r in seq:
                x=r.get("stamp")
                if not x or x["seat"]!=who:continue
                if x["turn"]!=last:
                    last=x["turn"]
                    spent.clear()
                hand={a:c for a,c,_ in x["hand"]}
                pending={i:c for i,c in pending.items() if hand.get(i)==c}
                if x["kind"]=="EndTurn":
                    for i in x["playable"]:
                        if i in hand:pending[i]=hand[i]
                else:
                    for i in [x.get("src"),*(x.get("mats") or [])]:
                        if i in pending:
                            spent.add(i)
                            pending.pop(i)
            if last<0:raise ValueError("missing terminal turn")
            labels[ids[gid]]=int(bool(spent))
    if (labels<0).any():raise ValueError("missing hand chronology")
    return labels


class Bridge(nn.Module):
    def __init__(self,d):
        super().__init__()
        def net(n):return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.state=net(222)
        self.act=net(190)
        self.menu=net(3*d)
        self.prior=nn.Linear(d,8)
        self.read=nn.Sequential(nn.SiLU(),nn.Linear(d,9))
    def forward(self,state,actions,pad):
        s=self.state(state)
        a=self.act(actions)
        cross=self.menu(torch.cat((s[:,None].expand_as(a),a,a*s[:,None]),-1))
        p=self.read(cross).masked_fill(pad[:,:,None],-1e5)
        return p[:,:,0],p[:,:,1:],self.prior(s)


def train(c):
    torch.set_num_threads(1)
    torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    spec=json.loads((c.cases/"summary.json").read_text())
    if (spec["split"]!="train" or sha(c.cases/"cases.pt")!=spec["model"]
            or sha(c.cases/"origins.npz")!=spec["origins"]):raise ValueError("unsealed episodes")
    m=torch.load(c.cases/"cases.pt",weights_only=True,map_location="cuda")
    with np.load(c.cases/"origins.npz",allow_pickle=False) as f:link=f["source"]
    tables=[];labels=[];acts=[];offset=0;proofs=[]
    for j,s in enumerate(spec["inputs"]):
        d=c.root/s["source"]
        protocol=json.loads((d/"protocol.json").read_text())
        if (sha(d/"actions.npy.gz")!=s["data"] or protocol["split"]!="train"
            or sha(d/"arena/games.jsonl")!=s["game_hash"] or protocol["programs"]!=sha(d/"programs.json")
            or protocol["actor"]!=m["actor"] or protocol["bank"]!=m["rules"]):raise ValueError("unmatched archive")
        groups=np.flatnonzero(link[:,0]==j)
        target=endings(d,link[groups])
        proofs.append(sha(d/"arena/private_steps.jsonl.gz"))
        q,y=source_rows(d,m,link,groups)
        q[:,1]+=offset;offset+=len(y)
        tables.append(q);acts.append(y);labels.append(target)
        print("BRIDGE",s["source"],len(target),int(target.sum()),flush=True)
        save(c.job/"public.json",dict(phase="collect",generation=81,roots=j+1,requested=len(spec["inputs"]),steps=offset))
    menu=torch.cat(acts);del acts
    events=np.concatenate(labels);meta=np.concatenate(tables);idx=meta[:,0]
    key=m["owner"].cpu().numpy()[idx]
    age=m["age"].cpu().numpy()[idx].astype(int)
    roots,group=np.unique(link[:,:2],axis=0,return_inverse=True)
    held=(rng.permutation(len(roots))%11==0)[group]
    train=~held[key]
    code=age+4*events[key]
    hard=meta[:,3]!=meta[:,4]
    pieces=[np.flatnonzero(train&(code==i)&(hard if diff else True)) for i in range(8) for diff in (False,True)]
    if any(not len(p) for p in pieces):raise ValueError("empty bridge bucket")
    weight=m["action_scale"];scale=m["scale"]
    states=m["state"].float()/scale
    index=torch.as_tensor(meta,device="cuda").long()
    target=torch.as_tensor(code,device="cuda")
    model=Bridge(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.0008,weight_decay=.01)
    def forward(ids):
        row=index[ids]
        n=int(meta[ids,2].max())
        col=torch.arange(n,device="cuda")
        pad=col[None]>=row[:,2,None]
        actions=menu[(row[:,1,None]+col).masked_fill(pad,0)].float()/weight
        plain,allp,prior=model(states[row[:,0]],actions,pad)
        k=target[ids];a=torch.arange(len(ids),device="cuda")
        return plain,allp[a,:,k],allp[a,:,k^4],prior,k,row[:,3],row[:,4]
    allrows=np.flatnonzero(train)
    for step in range(1,c.updates+1):
        # Keep an unbiased stream for calibration, balance rare complete
        # paths on the conditional stream only.
        n=128
        ids=np.concatenate([rng.choice(allrows,n),*(rng.choice(p,8) for p in pieces)])
        plain,hyp,flip,prior,k,y,ref=forward(ids)
        loss=F.cross_entropy(hyp,y)+.55*F.cross_entropy(plain[:n],y[:n])+.25*F.cross_entropy(prior[:n],k[:n])
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),3.)
        opt.step()
        if step==1 or step%250==0 or step==c.updates:
            save(c.job/"public.json",dict(phase="train",generation=81,roots=step,requested=c.updates,steps=step))
            print("UPDATE",step,round(float(loss),4),flush=True)
    scores={}
    model.eval()
    with torch.inference_mode():
        for i in range(8):
            rows=np.flatnonzero(~train&(code==i));stats=[]
            for start in range(0,len(rows),256):
                plain,hyp,flip,prior,k,y,ref=forward(rows[start:start+256])
                stats.append(torch.stack((y==ref,plain.argmax(1)==y,hyp.argmax(1)==y,flip.argmax(1)==y),1))
            scores[i]=[len(rows),*torch.cat(stats).sum(0).tolist()]
    dst=c.out/"bridge.pt"
    torch.save(dict(kind="bridge-v1",state=model.state_dict(),scale=scale,weight=weight,width=c.width,
        bank=m["rules"],actor=m["actor"],source=sha(__file__),optimizer=opt.state_dict()),dst)
    summary=dict(split="train",code=sha(__file__),episodes=len(events),delayed=int(events.sum()),
        train=int(train.sum()),roots=len(roots),validation=scores,seed=c.seed,updates=c.updates,weights=sha(dst),
        proofs=proofs,cases=spec["model"],fields=["n","actor","plain","condition","alternate"])
    save(c.out/"summary.json",summary)
    print("SEALED",scores,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=c.updates,requested=c.updates,steps=c.updates))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","root","cases"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--width",type=int,default=128)
    p.add_argument("--updates",type=int,default=3400)
    train(p.parse_args())
