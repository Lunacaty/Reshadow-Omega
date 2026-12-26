"""Improve an endpoint-conditioned policy from adjudicated simulated games.

One preference per *first disagreement* for each pair of completed sibling
paths with opposite outcomes. No path that ended at a critic cutoff can
vote or provide a target. Equal-action prefixes are checked on public tensors.
Only the training partition is decoded. The frozen teacher is a KL anchor.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from bridge_policy import Bridge
from wave import save,sha


def read(c):
    d=c.input
    p=json.loads((d/"protocol.json").read_text())
    design=json.loads((d/"arena/design.json").read_text())
    if (p["split"]!="train" or not p["evidence"] or not design["training_critic"]
        or not design["turn_evidence"] or not p["bridge_goal"] or p["route"]!=sha(c.init)
        or p["seed"]!=design["seed"]):raise ValueError("only declared training simulations")
    s=json.loads((d/"summary.json").read_text())
    if (s["unknown"] or s["incomplete"] or s["unchanged_mismatch"] or
        sha(d/"projected.npz")!=s["experience"]["sha"] or sha(d/"arena/games.jsonl")!=s["receipt"]):
        raise ValueError("incomplete training source")
    with np.load(d/"projected.npz",allow_pickle=False) as q:
        header,state,actions,query,returns=(q[k] for k in ("meta","states","menu","query","outcomes"))
    nq,worlds,arms=returns.shape
    if worlds!=3 or arms not in (4,6):raise ValueError("program contract")
    slot=header[:,2]
    root=np.flatnonzero(slot==0)
    root=root[np.argsort(query[root])]
    if not np.array_equal(query[root],np.arange(nq)):raise ValueError("missing launch")
    count=header[:,4]
    offsets=np.r_[0,count.cumsum()]
    if offsets[-1]!=len(actions):raise ValueError("menu size")
    key=query*(1+worlds*arms)+slot
    order=key.argsort(kind="stable")
    cuts=np.r_[0,np.bincount(key,minlength=nq*(1+worlds*arms)).cumsum()]
    def sequence(i,w,arm):
        n=i*(1+worlds*arms)+1+w*arms+arm
        rs=order[cuts[n]:cuts[n+1]]
        return [(root[i],header[root[i],6+(arm&1)])]+[(k,header[k,6]) for k in rs]
    def same(a,b):
        return a==b or (np.array_equal(state[a],state[b]) and
            np.array_equal(actions[offsets[a]:offsets[a+1]],actions[offsets[b]:offsets[b+1]]))
    pairs=[];finish=[];rejected=0;ties=0
    # Do not weigh a ballot by the number of identical winning siblings.
    for i in range(nq):
        found={}
        demonstrations=set()
        for w,outcome in enumerate(returns[i]):
            for winner in np.flatnonzero(outcome==1):
                path=sequence(i,w,winner)
                last=header[path[-1][0],3]
                # Actual completed rollout only. A public tactical suggestion
                # used in a won line is eligible for the execution curriculum.
                for row,move in path[1:]:
                    if header[row,8] and last==header[row,3] and move!=header[row,5]:
                        identity=(state[row].tobytes(),move,actions[offsets[row]:offsets[row+1]].tobytes())
                        if identity not in demonstrations:
                            demonstrations.add(identity)
                            finish.append((row,move,header[row,5],0))
                for loser in np.flatnonzero(outcome==-1):
                    other=sequence(i,w,loser)
                    for (a,x),(b,y) in zip(path,other):
                        if x==y:continue
                        if not same(a,b):
                            rejected+=1
                            break
                        label=(a,x,y,last-header[a,3])
                        if label[-1] not in (0,1,2):raise ValueError("unobserved deadline")
                        signature=(state[a].tobytes(),actions[offsets[a]:offsets[a+1]].tobytes(),*label[1:])
                        found.setdefault(signature,label)
                        break
                    else:ties+=1
        pairs.extend(sorted(found.values()))
    return (header,state,actions,offsets,np.asarray(pairs,dtype=int).reshape(-1,4),
        np.asarray(finish,dtype=int).reshape(-1,4),dict(queries=nq,arms=arms,rejected=rejected,
        ties=ties,programs=len(pairs),execution=len(finish),source=s["experience"]["sha"],
        actor=p["weights"],bank=p["bank"]))


def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    c.out.mkdir()
    h,states,actions,offset,pairs,finish,info=read(c)
    print("SOURCE",info,flush=True)
    rng=np.random.default_rng(c.seed)
    group=h[:,0]//2
    held=(rng.permutation(int(group.max())+1)%5==0)[group]
    pool=np.concatenate((pairs,finish))
    rows=pool[:,0]
    valid=held[rows]
    pair=np.arange(len(pool))<len(pairs)
    support=[np.flatnonzero(mask&~valid) for mask in (pair,~pair)]
    if not all(len(x)>0 for x in support) or not (valid&pair).any():raise ValueError("insufficient complete forks")
    def group_weight(ids):
        origins=group[rows[ids]]
        w=1./np.bincount(origins)[origins]
        return w/w.sum()
    weights=[group_weight(x) for x in support]
    last=torch.load(c.init,map_location="cuda",weights_only=True)
    if (last["source"]!=sha(Path(__file__).with_name("bridge_policy.py"))
        or last["actor"]!=info["actor"] or last["bank"]!=info["bank"]):raise ValueError("source mismatch")
    def model():
        m=Bridge(last["width"]).cuda()
        m.load_state_dict(last["state"])
        return m
    teacher=model().requires_grad_(False).eval()
    student=model()
    # Adapt the action scores, leaving the clock, resource encoding and
    # unconditional reference untouched.
    student.requires_grad_(False)
    linear=student.read[-1]
    linear.requires_grad_(True)
    opt=torch.optim.AdamW(linear.parameters(),lr=c.rate,weight_decay=0.)
    st=torch.as_tensor(states,device="cuda").float()/last["scale"]
    acts=torch.as_tensor(actions,device="cuda")
    index=torch.as_tensor(pool,device="cuda")
    begin=torch.as_tensor(offset,device="cuda")
    size=torch.as_tensor(h[:,4],device="cuda")
    def batch(ids):
        r,good,bad,dt=index[ids].T
        col=torch.arange(int(h[rows[ids],4].max()),device="cuda")
        pad=col[None]>=size[r,None]
        menu=acts[(begin[r,None]+col).masked_fill(pad,0)].float()/last["weight"]
        loc=torch.arange(len(ids),device="cuda")
        def view(net):
            logits=net(st[r],menu,pad)[1][loc,:,dt+4]
            return logits,logits[loc,good]-logits[loc,bad]
        before,m0=view(teacher)
        after,m1=view(student)
        return before,m0,after,m1,good
    for step in range(1,c.steps+1):
        ids=np.concatenate([rng.choice(x,96,p=w) for x,w in zip(support,weights)])
        before,m0,after,m1,good=batch(ids)
        # Log-ratio improvement for the matched win/loss choices, imitation
        # only for observed closing actions. No board or card reward.
        loss=(F.softplus(m0[:96]-m1[:96]).mean()+.5*F.cross_entropy(after[96:],good[96:])
              +.85*F.kl_div(after.log_softmax(1),before.softmax(1),reduction="batchmean"))
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(linear.parameters(),2.)
        opt.step()
    stats={}
    student.eval()
    with torch.inference_mode():
        for name,mask in (("pairs",pair),("execution",~pair)):
            ids=np.flatnonzero(mask&valid)
            data=[]
            for k in range(0,len(ids),128):
                before,m0,after,m1,good=batch(ids[k:k+128])
                data.append(torch.stack((m0>0,m1>0,before.argmax(1)==good,after.argmax(1)==good,
                                        m1-m0,F.softplus(-m0),F.softplus(-m1)),1))
            if data:
                m=torch.cat(data)
                stats[name]=dict(count=len(ids),deals=len(np.unique(group[rows[ids]])),
                    preferred=m[:,:2].sum(0).tolist(),matches=m[:,2:4].sum(0).tolist(),
                    margin_gain=float(m[:,4].mean()),pair_loss=m[:,5:].mean(0).tolist())
    model_path=c.out/"projected.pt"
    current={**last,"state":student.state_dict(),"optimizer":opt.state_dict(),"trainer":sha(__file__),
             "parent":sha(c.init),"experience":info["source"],"optimized":"read.1"}
    torch.save(current,model_path)
    summary=dict(split="train",seed=c.seed,steps=c.steps,rate=c.rate,model=sha(model_path),
        parent=sha(c.init),code=sha(__file__),batch_source=info,train_counts=[len(x) for x in support],
        paired_by_age=np.bincount(pairs[:,3],minlength=3).tolist(),holdout=stats)
    save(c.out/"summary.json",summary)
    print("SEALED",stats,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,steps=c.steps,roots=c.steps,requested=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("input","init","out","job"):p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--steps",type=int,default=160)
    p.add_argument("--rate",type=float,default=.001)
    train(p.parse_args())
