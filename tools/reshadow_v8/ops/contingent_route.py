"""R82: generate a short program on the very first fork, not another
unconditional action label. A launch encodes the visible opportunity that
was turned down and the one actually taken. It predicts the up-to-two-turn
sequence of FUTURE PUBLIC EDITS on that route. The executor attends to
this prediction and to the current legal menu, can refrain at every step,
and cannot observe a teacher signal, card address, or future event.
"""
from pathlib import Path
import argparse,copy,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from public_futures import block,encode_act,encode_state,sha,save,CAPSULE,read

REV="public-route-execution-82"
def stream(p,gen):
    d=read(p/"protocol.json");s=read(p/"summary.json");gate=read(p/"arena/design.json")
    if (d["version"]!="c1-action-program-01" or d["generation"]!=gen
        or d["split"]!="train" or not d["learn_live"] or d["solver"] or d.get("evidence")
        or d["seed"]!=gate["seed"] or not gate["training_critic"] or s["complete"]!=d["count"]
        or s["unknown"] or s["incomplete"] or s["unchanged_mismatch"] or d["policy"]!=CAPSULE
        or sha(p/"playbook.npz")!=s["teacher"]["file"] or sha(p/"reference.npz")!=s["reference"]
        or sha(p/"arena/games.jsonl")!=s["receipt"]):
        raise ValueError("non-training or incomplete public branch "+p.name)
    with np.load(p/"playbook.npz",allow_pickle=False) as f:
        h,x,xe,g,y,ye,m,outcome,control=[f[k] for k in ("h","x","xe","g","y","ye","actual","outcome","control")]
    lane=h[:,0];turn=h[:,1];count=h[:,2];width=h[:,3];anchor=h[:,4]
    n=len(outcome)
    ref=np.zeros(n,bool);ref[control]=True
    if (np.any(ref[::2]==ref[1::2]) or np.any((anchor!=m)&ref[lane]) or len(h)!=s["teacher"]["rows"]
        or np.any(anchor>=width) or np.any(m>=width) or np.any(h[:,11]!=0)
        or not np.all(np.isin(outcome,[-1,0,1]))):
        raise ValueError("inconsistent control")
    keep=(np.random.default_rng(302441+d["seed"]).permutation(n//2)%6)!=0
    with np.load(p/"reference.npz",allow_pickle=False) as t:
        prior,base,closed=t["prior"],t["base"],t["closed"]
    if (len(prior)!=len(y) or any(q.shape!=m.shape for q in (base,closed))
        or np.any(base>=width) or np.any(base<0) or np.any(width<2)):
        raise ValueError("wrong reference")
    order=np.argsort(lane,kind="stable");length=np.bincount(lane,minlength=n)
    start=length.cumsum()-length
    # Only the earliest observable break in an aligned pair starts a program.
    # A different unseen C1 choice must not be mistaken for an E260 decision.
    active=(~ref[lane])&keep[lane//2];changed=m!=anchor
    choices=np.flatnonzero(active&changed)
    _,first=np.unique(lane[choices],return_index=True)
    root=choices[first]
    rank=np.argsort(order)-start[lane]
    cousin=order[start[lane[root]^1]+rank[root]]
    if (not np.array_equal(lane[cousin],lane[root]^1) or not np.array_equal(g[cousin],g[root])
        or not np.array_equal(h[cousin,1:5],h[root,1:5])):
        raise ValueError("nonidentical prefix")
    ex=count.cumsum()-count;ay=width.cumsum()-width
    for a,nnn,offset in ((x,count,ex),(xe,count,ex),(y,width,ay),(ye,width,ay)):
        idx=np.repeat(root,nnn[root]);refidx=np.repeat(cousin,nnn[root])
        pos=np.arange(len(idx))-np.repeat(nnn[root].cumsum()-nnn[root],nnn[root])
        if not np.array_equal(a[offset[idx]+pos],a[offset[refidx]+pos]):
            raise ValueError("unaligned prefix")
    # The current direct controller must have had no correction of its own.
    root=root[(closed[root]==0)&(base[root]==anchor[root])]
    origin=np.full(n,-1,dtype="i4");origin[lane[root]]=root
    leader=origin[lane]
    lag=turn-turn[leader]
    usable=(leader>=0)&(rank>rank[leader])&(lag>=0)&(lag<=2)&(closed==0)
    rows=np.flatnonzero(usable)
    index=np.full(n,-1,dtype="i4");index[lane[root]]=np.arange(len(root))
    rid=index[lane[rows]]
    # No new data from a blind comparison. Input is packed using only the
    # public state and actions available at the current unforced decision.
    def scene(ix):
        grid=np.arange(count[ix].max())[None,:];ok=grid<count[ix,None]
        ix2=(ex[ix,None]+grid)*ok
        obj=np.concatenate((x[ix2],xe[ix2]),-1)
        return encode_state(torch.tensor(g[ix],dtype=torch.float),torch.tensor(obj,dtype=torch.float),
                            torch.from_numpy(~ok)).numpy()
    def action(ix):
        return encode_act(torch.tensor(np.concatenate((y[ix],ye[ix]),-1),dtype=torch.float)).numpy()
    event=np.column_stack((scene(root),action(ay[root]+base[root]),action(ay[root]+m[root])))
    lengths=width[rows]
    ax=np.repeat(ay[rows],lengths)+np.arange(lengths.sum())-np.repeat(lengths.cumsum()-lengths,lengths)
    progress=np.column_stack((lag[rows],rank[rows]-rank[leader[rows]]))
    # The early label is the operation residual that will ACTUALLY be
    # observed later, not a command to hit a certain goal or card.
    target=np.zeros((len(root),3,191),dtype="f")
    moves=rows[base[rows]!=m[rows]]
    which=index[lane[moves]];when=lag[moves]
    delta=action(ay[moves]+m[moves])-action(ay[moves]+base[moves])
    np.add.at(target,(which,when),np.column_stack((delta,np.ones(len(moves)))))
    target[:,:,:-1]/=np.sqrt(1+target[:,:,-1:])
    target[:,:,-1]=np.log1p(target[:,:,-1])
    gain=(outcome[lane[root]]-outcome[lane[root]^1])*.5
    info=dict(generation=gen,bank=d["bank"],seed=d["seed"],adapter=d["adapter"],
              roots=len(root),branches=len(rows),targets=len(moves),gain=int((gain>0).sum()),
              bank_training=s["teacher"]["file"],reference=s["reference"])
    return info,dict(launch=event,target=target,gain=gain,rid=rid,step=progress,market=scene(rows),
          action=action(ax),logp=prior[ax].astype("f"),base=base[rows],label=m[rows],teacher=changed[rows],
          width=lengths,gen=np.full(len(rows),gen))
class Episodes:
    def __init__(self,root):
        allsets=[];self.sources=[];offset=0
        for gen in range(2,21):
            rec,q=stream(root/f"g{gen:03d}_collect_1",gen)
            print("PROGRAM",gen,rec["roots"],rec["branches"],rec["targets"],flush=True)
            self.sources.append(rec);q["rid"]+=offset;offset+=rec["roots"]
            allsets.append(q)
        if (len({x["bank"] for x in self.sources})!=1 or len({x["seed"] for x in self.sources})!=len(allsets)
            or len({x["adapter"] for x in self.sources})!=1):raise ValueError("mixed source")
        self.z=z={k:np.concatenate([r[k] for r in allsets]) for k in allsets[0]}
        if not all(np.isfinite(v).all() for v in z.values()):raise ValueError("bad observations")
        self.t={k:torch.as_tensor(v,device="cuda") for k,v in z.items()}
        self.off=self.t["width"].cumsum(0)-self.t["width"]
    def batch(self,ix):
        x=self.t;rows=torch.as_tensor(ix,device="cuda",dtype=torch.long)
        n=x["rid"][rows].long()
        grid=torch.arange(int(self.z["width"][ix].max()),device="cuda")[None,:]
        pad=grid>=x["width"][rows,None]
        idx=(self.off[rows,None]+grid).masked_fill(pad,0)
        return rows,n,(x["launch"][n],x["market"][rows],x["action"][idx],x["logp"][idx],pad,
                       x["base"][rows].long(),x["step"][rows].long())

class Itinerary(nn.Module):
    def __init__(self,d=80):
        super().__init__();self.width=d
        self.scene=block(222,128,d)
        self.op=block(190,128,d)
        self.order=block(4*d,128,d)
        self.schedule=block(d,128,3*191)
        self.mission=block(3*d+4,144,d)
        self.evidence=block(4*d+6,144,d)
        self.edits=block(2*d,96,1)
        self.revoke=block(4*d,112,1)
    def forward(self,launch,market,action,prior,pad,base,step):
        root=self.scene(launch[:,:222]);s=self.scene(market)
        old=self.op(launch[:,222:412]);new=self.op(launch[:,412:])
        option=self.order(torch.cat((root,old,new,new-old),1))
        target=self.schedule(option).reshape(len(s),3,191)
        row=torch.arange(len(s),device=s.device);t=step[:,0].clamp(0,2)
        plan=target[row,t,:190]
        prog=torch.cat((F.one_hot(t,3).float(),torch.log1p(step[:,1:2].float())/3.),1)
        mission=self.mission(torch.cat((option,s,s-root,prog),1))
        a=self.op(action)
        b=a[row,base]
        d=a-b[:,None]
        raw=action-action[row,base,None]
        # No logits from the later teacher are available to the executor.
        prior=prior.masked_fill(pad,-1e4)
        aux=torch.stack(((prior-prior.amax(1,keepdim=True)).clamp(-9,0)/4,
            prior.softmax(1),F.one_hot(base,action.shape[1]).float(),
            F.cosine_similarity(plan[:,None],raw,dim=2,eps=1e-5),
            F.cosine_similarity(plan[:,None],action,dim=2,eps=1e-5),
            target[row,t,-1,None].expand_as(prior)),2)
        joint=mission[:,None].expand_as(a)
        context=self.evidence(torch.cat((a,d,joint,joint*d,aux),2))
        breakage=context.masked_fill(pad[:,:,None],-1e4).amax(1)
        score=self.edits(torch.cat((context,context*joint),2)).squeeze(-1)
        score=score.masked_fill(pad.scatter(1,base[:,None],True),-1e4)
        price=self.revoke(torch.cat((mission,b,option,breakage),1)).squeeze(-1)
        return price,score,target
    def select(self,*batch):
        gate,score,_=self(*batch)
        top,idx=score.softmax(1).max(1)
        return idx,top*gate.sigmoid()

def objective(net,d,idx):
    rows,n,inputs=d.batch(idx)
    y=d.t["label"][rows].long();change=y!=inputs[5];w=d.t["gain"][n].float()
    price,logits,future=net(*inputs)
    # A failed episode is not a source of successful corrections. Absence
    # of evidence down-weights the whole trajectory rather than fabricating
    # negative labels on each of its preceding preparations.
    mass=torch.where(w>0,1.8,torch.where(w<0,.12,.6))
    mask=d.t["teacher"][rows]
    z=F.binary_cross_entropy_with_logits(price,change.float(),reduction="none")
    a=(mass*torch.where(mask,1.35,1.)*z).mean()
    selected=torch.where(change)[0]
    b=(mass[selected]*F.cross_entropy(logits[selected],y[selected],reduction="none")).mean() if len(selected) else a*0
    truth=d.t["target"][n]
    c=F.smooth_l1_loss(future[...,-1],truth[...,-1])
    e=F.smooth_l1_loss(future[...,:-1],truth[...,:-1])
    return a+b*.76+c*.55+e*3.0

@torch.inference_mode()
def evaluate(net,d,rows,cuts):
    net.eval()
    order=rows[np.argsort(d.z["width"][rows],kind="stable")]
    results=[]
    for j in range(0,len(order),128):
        _,_,batch=d.batch(order[j:j+128]);action,confidence=net.select(*batch)
        results.append(torch.stack((action,confidence),1).cpu().numpy())
    act,confidence=np.concatenate(results).T
    if not np.isfinite(confidence).all():raise ValueError("nonfinite predictions")
    x=d.z
    n=x["rid"][order]
    stacks=[]
    for min_prob in cuts:
        # Count only the initial intervention of a triggered continuation.
        # Later rows after disagreement are not on this policy's path.
        event=x["base"][order]!=x["label"][order]
        proposal=confidence>=min_prob
        events=np.flatnonzero(event|proposal)
        rank=np.lexsort((x["step"][order[events],1],n[events]))
        seen=events[rank]
        keep=seen[np.unique(n[seen],return_index=True)[1]]
        launched=keep[proposal[keep]]
        matches=act[launched]==x["label"][order[launched]]
        gain=x["gain"][n[launched]]
        cross=x["step"][order[launched],0]>0
        pos=int((matches&(gain>0)).sum())
        good=int(matches.sum());harm=int((matches&(gain<0)).sum())
        unverified=len(matches)-good
        utility=float(good+.5*pos-1.35*unverified-1.6*harm)
        stacks.append(dict(cut=min_prob,activations=len(matches),correct=good,reached_gain=pos,
          control_wins=harm,unknown=unverified,across=int(cross.sum()),cross_hit=int((matches&cross).sum()),
          utility=utility))
    return stacks

def run(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    def show(step,phase="train"):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=step,requested=c.steps,steps=step,workers=1))
    show(0)
    d=Episodes(c.root);x=d.z
    train=np.flatnonzero(x["gen"]<=16)
    dev=np.flatnonzero((x["gen"]==17)|(x["gen"]==18))
    held=np.flatnonzero(x["gen"]>=19)
    if min(len(train),len(dev),len(held))<150:raise ValueError("sparse tapes")
    bins=np.array_split(train[np.argsort(x["width"][train],kind="stable")],max(1,len(train)//640))
    altered=x["label"]!=x["base"]
    net=Itinerary().cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.0011,weight_decay=.035)
    best=None;history=[];state=None
    cuts=(.2,.25,.3,.375,.425,.475,.55,.6,.65,.7,.75,.8,.85,.9,.95,.999)
    for step in range(1,c.steps+1):
        pool=bins[int(rng.integers(len(bins)))]
        batch=144 if x["width"][pool].max()<=48 else 32
        sample=rng.choice(pool,batch)
        edits=pool[altered[pool]]
        if len(edits):sample[:batch//4]=rng.choice(edits,batch//4)
        net.train();opt.zero_grad(set_to_none=True)
        loss=objective(net,d,sample)
        loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if step%50==0:show(step)
        if step%200==0 or step==c.steps:
            pick=max(evaluate(net,d,dev,cuts),key=lambda q:(q["utility"],q["cut"]))
            print("PLAN",step,pick,flush=True)
            history.append([step,pick])
            if best is None or best["utility"]<pick["utility"]:
                best=pick
                state=copy.deepcopy(dict(step=step,state=net.state_dict(),optimizer=opt.state_dict(),
                  cpu=torch.get_rng_state(),cuda=torch.cuda.get_rng_state(),rng=rng.bit_generator.state))
    net.load_state_dict(state["state"])
    audit=evaluate(net,d,held,[best["cut"]])[0]
    trial=bool(best["utility"]>0 and audit["utility"]>0 and audit["correct"]>=8)
    identity=dict(version=REV,bank=d.sources[0]["bank"],source=d.sources,threshold=best["cut"],
                   width=net.width,driver=sha(__file__),trial=trial,seed=c.seed)
    torch.save(dict(**identity,state=state["state"],step=state["step"]),c.out/"route.pt")
    torch.save(dict(**identity,**state),c.out/"restart.pt")
    save(c.out/"summary.json",dict(**identity,sha=sha(c.out/"route.pt"),restart=sha(c.out/"restart.pt"),
           train=len(train),tune=best,held=audit,history=history,selected=state["step"],steps=c.steps,
           scope="first further useful edit on paired public suffixes, offline capability only"))
    print("ROUTE",trial,audit,flush=True);show(c.steps,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","root"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","steps","generation"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
