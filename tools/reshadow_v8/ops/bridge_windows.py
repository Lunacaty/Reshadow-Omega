"""Hindsight relabeling of all completed allocation intervals in train wins.

An option starts when a hand object is affordable and is passed over. It
ends on the turn it is used. The same episode can support several options.
The original actor never receives a realized endpoint or object identity.
"""
import argparse,gzip,json
from pathlib import Path
from itertools import groupby
import numpy as np
import torch
from torch.nn import functional as F
from wave import sha,save
from bridge_policy import Bridge,source_rows


def intervals(d,groups,link,mem,q):
    cfg=json.loads((d/"protocol.json").read_text())
    seats=json.loads((d/"programs.json").read_text())["seat"]
    b=cfg["branches"]
    def key(r):
        if "game" in r:return r["game"]
        return r["stamp"]["i"]*b+r["stamp"]["lseat"]
    ids={int(link[k,1]*b+link[k,2]):k for k in groups}
    owner=mem["owner"].cpu().numpy()[q[:,0]]
    age=mem["age"].cpu().numpy()[q[:,0]].astype(int)
    offsets=np.searchsorted(owner,np.r_[groups,groups[-1]+1])
    if (np.diff(owner)<0).any():raise ValueError("unsorted histories")
    codes=np.zeros((len(q),4),bool)
    seen=set()
    active=0
    with gzip.open(d/"arena/private_steps.jsonl.gz","rb") as f:
        for gid,seq in groupby(map(json.loads,f),key):
            if gid not in ids:continue
            if gid in seen:raise ValueError("duplicate game")
            seen.add(gid)
            who=seats[gid//b];pending={};paths=[];turn=-1;sig=[]
            for row in seq:
                s=row.get("stamp",row)
                if s["seat"]!=who:continue
                if s["legal"]>1:sig.append((s["turn"],s["legal"],s["picked"]))
                if "stamp" not in row:continue
                turn=s["turn"]
                hand={i:c for i,c,_ in s["hand"]}
                pending={i:v for i,v in pending.items() if hand.get(i)==v[0]}
                for i in s["playable"]:
                    if i in hand:pending.setdefault(i,(hand[i],turn))
                for i in [s.get("src"),*(s.get("mats") or [])]:
                    if i in pending:
                        _,t=pending.pop(i)
                        if t<turn:paths.append((t,turn))
            index=ids[gid]-groups[0]
            a,z=offsets[index:index+2]
            if a==z:continue
            turns=turn-age[a:z]
            if not np.array_equal(np.array(sig[-(z-a):]),np.column_stack((turns,q[a:z,2:4]))):
                raise ValueError("menu not aligned with temporal effect")
            active+=int(any(end>=turns.min() for _,end in paths))
            # Earlier steps in the same turn may produce the object.
            # Overlapping options are separate, equally legal hypotheses.
            for begin,end in paths:
                use=np.flatnonzero((turns>=begin)&(turns<=end))
                codes[a+use,end-turns[use]]=True
    if len(seen)!=len(ids):raise ValueError("partial exposure archive")
    return codes,active


def train(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed)
    src=c.root/"e157"
    spec=json.loads((src/"summary.json").read_text())
    if (spec["split"]!="train" or sha(src/"cases.pt")!=spec["model"] or
        sha(src/"origins.npz")!=spec["origins"]):raise ValueError("require sealed training file")
    m=torch.load(src/"cases.pt",map_location="cuda",weights_only=True)
    with np.load(src/"origins.npz",allow_pickle=False) as f:link=f["source"]
    matrix=[];menus=[];events=[];offset=0;active=0;proofs=[]
    for k,s in enumerate(spec["inputs"]):
        d=c.root/s["source"]
        cfg=json.loads((d/"protocol.json").read_text())
        if (cfg["split"]!="train" or cfg["actor"]!=m["actor"] or cfg["bank"]!=m["rules"] or
            sha(d/"actions.npy.gz")!=s["data"] or sha(d/"arena/games.jsonl")!=s["game_hash"]
            or sha(d/"programs.json")!=cfg["programs"]):raise ValueError("unmatched training source")
        groups=np.flatnonzero(link[:,0]==k)
        q,y=source_rows(d,m,link,groups)
        mask,count=intervals(d,groups,link,m,q)
        proofs.append(sha(d/"arena/private_steps.jsonl.gz"))
        q[:,1]+=offset;offset+=len(y)
        events.append(mask);matrix.append(q);menus.append(y);active+=count
        print("WINDOWS",d.name,count,mask.sum(0),flush=True)
        save(c.job/"public.json",dict(phase="collect",generation=81,roots=k+1,requested=len(spec["inputs"]),steps=offset))
    acts=torch.cat(menus);del menus
    meta=np.concatenate(matrix)
    index=torch.tensor(meta,device="cuda").long()
    cases=m["owner"].cpu().numpy()[meta[:,0]]
    units,group=np.unique(link[:,:2],axis=0,return_inverse=True)
    test=(rng.permutation(len(units))%11==0)[group[cases]]
    mask=np.concatenate(events)
    age=m["age"].cpu().numpy()[meta[:,0]].astype(int)
    # Goal-independent training retains every row, including resource uses.
    # The density model only predicts terminal distance; no artificial
    # frequencies from hindsight sampling reach the prior.
    rows=np.r_[np.arange(len(meta)),np.nonzero(mask)[0]]
    labels=np.r_[age,4+np.nonzero(mask)[1]]
    pools=[np.flatnonzero((labels==i)&~test[rows]) for i in range(8)]
    uniform=np.flatnonzero(~test)
    target=torch.as_tensor(labels,device="cuda")
    states=m["state"].float()/m["scale"]
    weight=m["action_scale"]
    model=Bridge(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.00065,weight_decay=.012)
    def forward(batch):
        ids=rows[batch];q=index[ids]
        r=torch.arange(len(ids),device="cuda")
        col=torch.arange(int(meta[ids,2].max()),device="cuda")
        pad=col[None]>=q[:,2,None]
        menu=acts[(q[:,1,None]+col).masked_fill(pad,0)].float()/weight
        base,cond,p=model(states[q[:,0]],menu,pad)
        goal=target[batch]
        return base,cond[r,:,goal],cond[r,:,goal%4],p,goal,q[:,3],q[:,4]
    for step in range(1,c.updates+1):
        batch=np.concatenate([rng.choice(uniform,128),*(rng.choice(p,16) for p in pools)])
        base,cond,plain,p,goal,y,ref=forward(batch)
        loss=F.cross_entropy(cond,y)+.5*F.cross_entropy(base[:128],y[:128])+.3*F.cross_entropy(p[:128],goal[:128])
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),3.);opt.step()
        if step%200==0 or step in (1,c.updates):
            print("STEP",step,float(loss.detach()),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=81,roots=step,requested=c.updates,steps=step))
    scores={}
    model.eval()
    with torch.inference_mode():
        for i in range(8):
            ix=np.flatnonzero(test[rows]&(labels==i));obs=[]
            for j in range(0,len(ix),256):
                base,cond,plain,p,goal,y,ref=forward(ix[j:j+256])
                obs.append(torch.stack((y==ref,y==base.argmax(1),y==plain.argmax(1),y==cond.argmax(1)),1))
            scores[i]=[len(ix),*torch.cat(obs).sum(0).tolist()]
    dst=c.out/"windows.pt"
    torch.save(dict(kind="bridge-v1",state=model.state_dict(),scale=m["scale"],weight=weight,width=c.width,
        bank=m["rules"],actor=m["actor"],source=sha(Path(__file__).with_name("bridge_policy.py")),
        trainer=sha(__file__),optimizer=opt.state_dict()),dst)
    summary=dict(split="train",seed=c.seed,code=sha(__file__),updates=c.updates,episodes=len(link),
        episodes_with_window=active,observations=mask.sum(0).tolist(),train=[len(p) for p in pools],
        fields=["n","actor","unconditional","ordinary","interval"],validation=scores,
        inputs=proofs,cases=spec["model"],weights=sha(dst))
    save(c.out/"summary.json",summary)
    print("SEALED",active,scores,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=step,requested=step,steps=step))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("root","out","job"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--width",type=int,default=128)
    p.add_argument("--updates",type=int,default=3400)
    p.add_argument("--seed",type=int,required=True)
    train(p.parse_args())
