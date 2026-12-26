"""Which complete continuation should win, given the same initial move?

Cross-policy preferences use siblings in the same independently sampled
world, with the same public launch, opposite final outcomes, and an equal
observable prefix. We anchor every menu to the same frozen Bridge; a small
controller conditions later edits on the actual launch and its alternative.
The proposed deadline is stored BEFORE the rollout, never inferred from it.
"""
import argparse,json
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from bridge_policy import Bridge
from wave import save,sha


def read(d,checkpoint):
    load=lambda rel:json.loads((d/rel).read_text())
    p,s,c=load("protocol.json"),load("summary.json"),load("arena/design.json")
    if (p["split"]!="train" or not c["training_critic"] or not p["evidence"] or
        not c["turn_evidence"] or p["solver"] or not p["bridge_goal"] or
        not p["exercise"] or not p["renew"] or p["portfolio"] or
        p["route"]!=sha(checkpoint) or p["seed"]!=c["seed"] or
        s["unknown"] or s["incomplete"] or s["unchanged_mismatch"] or
        s["experience"]["sha"]!=sha(d/"projected.npz") or
        s["trace"]!=sha(d/"moves.npz") or s["receipt"]!=sha(d/"arena/games.jsonl")):
        raise ValueError("require sealed training-only, equal zero tactical budget")
    with np.load(d/"projected.npz",allow_pickle=False) as z:
        h,query,st,m,y=[z[k] for k in ("meta","query","states","menu","outcomes")]
        y=y.astype(int)
        if p.get("credit"):
            future=z["finished"].astype(int)
            w=z["settled_world"].astype(int)
            permissible=(np.arange(3)[None,:]==w[:,None])[:,:,None]&(y==-2)
            if np.any((~permissible)&(future!=y)):raise ValueError("overwritten earlier label")
            y=future
    with np.load(d/"moves.npz",allow_pickle=False) as z:entries=z["inquiry"]
    roots=np.flatnonzero(h[:,2]==0)
    roots=roots[query[roots].argsort()]
    index={(i,t):row for row in entries for i,t in [row[:2]]}
    logged=np.asarray([index[i,t] for i,t in h[roots,:2]])
    if (y.shape!=(len(roots),3,4) or not np.array_equal(query[roots],np.arange(len(roots))) or
        not np.array_equal(logged[:,2:4],h[roots,6:8]) or (h[:,8]!=0).any() or
        not np.isin(logged[:,4],[4,5,6]).all()):raise ValueError("unexpected route schema")
    end=logged[:,4]-4
    key=query*13+h[:,2];order=key.argsort(kind="stable")
    cut=np.r_[0,np.bincount(key,minlength=len(roots)*13).cumsum()]
    offsets=np.r_[0,h[:,4].cumsum()]
    def path(i,w,arm):
        j=13*i+4*w+arm+1
        rows=order[cut[j]:cut[j+1]]
        return rows[h[rows,3]-h[rows,1]<=end[i]]
    def match(a,b):
        return (np.array_equal(st[a],st[b]) and
                np.array_equal(m[offsets[a]:offsets[a+1]],m[offsets[b]:offsets[b+1]]))
    pairs=[];drop=Counter();tags=[]
    for first in (0,1):
        for i,w in zip(*np.where(y[:,:,first]*y[:,:,first+2]==-1)):
            if y[i,w,first] not in (-1,1):raise AssertionError()
            x,z=path(i,w,first),path(i,w,first+2)
            for k,(a,b) in enumerate(zip(x,z)):
                if not match(a,b):
                    drop["different_prefix"]+=1;break
                if h[a,6]==h[b,6]:continue
                plus,minus=(x,z) if y[i,w,first]>0 else (z,x)
                pairs.append((plus[k:],minus[k:]))
                tags.append((i,w,first,h[roots[i],0]//2,h[a,3]-h[a,1],int(y[i,w,first+2]>0)))
                break
            else:drop["no_distinct_suffix"]+=1
    if not pairs:raise ValueError("no usable fork")
    tags=np.asarray(tags)
    rows=np.concatenate([r for pair in pairs for r in pair])
    lengths=np.asarray([len(r) for pair in pairs for r in pair])
    per=np.repeat(np.arange(len(lengths)),lengths)
    q=query[rows]
    r=roots[q]
    first=tags[per//2,2]
    initial=m[offsets[r,None]+h[r[:,None],6+np.stack([first,1-first],1)]]
    a=h[rows,4]
    # Packed menus prevent one branch with hundreds of legal subsets
    # from multiplying every other branch's cost.
    origin=np.repeat(np.arange(len(rows)),a)
    starts=np.r_[0,a.cumsum()[:-1]]
    mi=offsets[rows][origin]+np.arange(len(origin))-starts[origin]
    rem=end[q]-(h[rows,3]-h[rows,1])
    assert len(per)==len(rows) and (rem>=0).all() and (per[1:]>=per[:-1]).all()
    info=dict(archive=d.name,source=s["experience"]["sha"],actor=p["weights"],bank=p["bank"],
              pairs=len(pairs),deals=len(np.unique(tags[:,3])),rows=len(rows),drop=dict(drop),
              age=np.bincount(tags[:,4],minlength=3).tolist(),learned_winner=int(tags[:,5].sum()),
              eventual=bool(p.get("credit")),requests=len(roots))
    print("SUFFIX",info,flush=True)
    return (st[r],initial,st[rows],m[mi],origin,rem,starts+h[rows,6],per),tags,info


def intent(net,root,initial):
    a,b=net.act(initial).unbind(1)
    return torch.cat((F.layer_norm(net.state(root),(a.shape[-1],)),
        F.layer_norm(a,(a.shape[-1],)),F.layer_norm(a-b,(a.shape[-1],))),1)


def features(net,condition,state,menu,rem):
    s=net.state(state)[:,None];a=net.act(menu)
    h=net.menu(torch.cat((s.expand_as(a),a,s*a),-1))
    out=net.read(h)
    head=out[torch.arange(len(s),device=s.device),:,5+rem]
    d=a.shape[-1];g=F.layer_norm(h,(d,));b=F.layer_norm(a,(d,))
    root,chosen,delta=condition[:,None].chunk(3,dim=2)
    phase=F.one_hot(rem,3).to(a.dtype)[:,None]
    return head,torch.cat((g,g*root,b*chosen,b*delta,g*delta,
          (g[:,:,:,None]*phase[:,:,None,:]).flatten(2)),2)


class Revision(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.weight=nn.Parameter(torch.zeros(8*d))

    def forward(self,x):
        # Shared across all current legal options, clips edits in logit units.
        return 1.25*torch.tanh((x@self.weight)/1.25)


def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    rng=np.random.default_rng(c.seed)
    last=torch.load(c.init,weights_only=True,map_location="cuda")
    raw,tags,info=read(c.input,c.init)
    if (last["source"]!=sha(Path(__file__).with_name("bridge_policy.py")) or
        last["bank"]!=info["bank"] or last["actor"]!=info["actor"]):raise ValueError("engine mismatch")
    teacher=Bridge(last["width"]).cuda().eval().requires_grad_(False)
    teacher.load_state_dict(last["state"])
    groups,g=np.unique(tags[:,3],return_inverse=True)
    validation=(rng.permutation(len(groups))%4==0)[g]
    if min(validation.sum(),(~validation).sum())<5:raise ValueError("low support")
    tensors=[torch.as_tensor(v,device="cuda") for v in raw]
    root,pair,s,m,origin,rem,play,arm=tensors
    with torch.no_grad():
        anchor=intent(teacher,root.float()/last["scale"],pair.float()/last["weight"])
        pred,x=features(teacher,anchor[origin],(s.float()/last["scale"])[origin],m.float()[:,None]/last["weight"],rem[origin].long())
        pred=pred[:,0];x=x[:,0]
        def pool(v):
            return torch.zeros(len(s),device=v.device).index_add_(0,origin,v)
        def logp(v):
            mx=torch.full((len(s),),-torch.inf,device=v.device).scatter_reduce_(0,origin,v.detach(),"amax")
            centered=v-mx[origin]
            return centered-pool(centered.exp()).log()[origin]
        reference=logp(pred)
        probability=reference.exp()
        # A separate contrast quantifies the information carried by the
        # proposed contract, without giving it a different amount of data.
        erased=x.clone()
        gate=slice(last["width"],5*last["width"])
        erased[:,gate]=0
        # Against the observed context overfit, impose a fivefold smaller
        # initial effect on intent. Do not alter the reference logits.
        x[:,gate]*=.2
    size=2*len(tags)
    def reduce(v):
        return torch.zeros(size,device=v.device).index_add_(0,arm,v)/torch.bincount(arm,minlength=size)
    held=torch.as_tensor(validation,device="cuda")
    w=torch.as_tensor(1/np.bincount(g)[g],device="cuda").float()
    weights=w*~held
    weights=weights/weights.sum()
    def terms(z):
        edit=logp(pred+z)-reference
        logratio=reduce(edit[play]).reshape(-1,2)
        gain=logratio[:,0]-logratio[:,1]
        kl=reduce(-pool(probability*edit)).reshape(-1,2).mean(1)
        return gain,kl
    def measure(z):
        gain,kl=terms(z)
        result={}
        for name,part in (("held",held),("fit",~held)):
            a=gain[part];b=kl[part];wt=w[part]/w[part].sum()
            result[name]=dict(n=len(a),agree=int((a>0).sum()),margin=float((wt*a).sum()),
                kl=float((wt*b).sum()),loss=float((wt*F.softplus(-2*a)).sum()))
        return result
    outputs={};versions={}
    for k,(name,data) in enumerate((("erased",erased),("contract",x))):
        model=Revision(last["width"]).cuda()
        opt=torch.optim.AdamW(model.parameters(),lr=c.rate,weight_decay=.01)
        for step in range(c.steps):
            opt.zero_grad(set_to_none=True)
            margin,kl=terms(model(data))
            loss=((F.softplus(-2*margin)+1.5*kl)*weights).sum()+.15*model.weight.square().sum()
            loss.backward();opt.step()
            if step%40==0:
                save(c.job/"public.json",dict(phase="train",generation=81,roots=k*c.steps+step,
                      requested=c.steps*2,loss=float(loss.detach())))
        with torch.no_grad():
            outputs[name]=measure(model(data))
            versions[name]=dict(weight=model.weight.detach().clone(),optimizer=opt.state_dict())
    with torch.no_grad():outputs["removed_at_runtime"]=measure(model(erased))
    file=c.out/"revision.pt"
    torch.save(dict(kind="intent-credit-2",versions=versions,intent_multiplier=.2,parent=sha(c.init),source=sha(__file__),
        evidence=info,model=model.state_dict(),optimizer=opt.state_dict(),width=last["width"]),file)
    summary=dict(split="train",seed=c.seed,steps=c.steps,lr=c.rate,archive=info,
        model=sha(file),parent=sha(c.init),holdout=int(len(np.unique(g[validation]))),
        control_loss=float(np.log(2)),scores=outputs)
    save(c.out/"summary.json",summary)
    print("SEALED",outputs,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=c.steps*2,
                                 requested=c.steps*2,snapshots=1))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("input","init","out","job"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--steps",type=int,default=140)
    p.add_argument("--rate",type=float,default=.002)
    train(p.parse_args())

