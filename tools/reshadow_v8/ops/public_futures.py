"""R80. Learn visible future differences from paired *executed* games.

A single factual and alternative action are both known on the shared
prefix. Their successor *public* states can supervise a model without
seeing either realized hidden state at inference time. Later decisions
are part of the treatment, not independent evidence of a move's value.
"""
from pathlib import Path
import argparse,copy,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import sha,save
from episode_memory import encode_state,encode_act

REV="public-plan-delta-80"
CAPSULE="a3f89dedc764796e2591a31d8739f524d7a16e03f285757d34e195a4ea4d472e"
def read(p):return json.loads(p.read_bytes())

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
    order=np.argsort(lane,kind="stable")
    size=np.bincount(lane,minlength=n);start=size.cumsum()-size
    rank=np.argsort(order)-start[lane]
    eligibility=(~ref[lane])&keep[lane//2]
    edited=np.flatnonzero(eligibility&(anchor!=m))
    _,first=np.unique(lane[edited],return_index=True)
    i=edited[first];j=lane[i]^1
    if np.any(rank[i]>=size[j]):raise ValueError("missing counterpart")
    k=order[start[j]+rank[i]]
    ex=count.cumsum()-count;ay=width.cumsum()-width
    if not np.array_equal(h[i,1:5],h[k,1:5]) or not np.array_equal(g[i],g[k]):
        raise ValueError("prefix not shared")
    # Exact public action encoding only. A non-comparable prefix is
    # unknown, never a negative example. No hidden order is read here.
    aligned=np.ones(len(i),bool)
    for xdata,length,at in ((x,count,ex),(xe,count,ex),(y,width,ay),(ye,width,ay)):
        left=np.repeat(at[i],length[i]);right=np.repeat(at[k],length[k])
        local=np.arange(len(left)) - np.repeat(length[i].cumsum()-length[i],length[i])
        mismatch=(xdata[left+local]!=xdata[right+local]).any(1)
        aligned[np.repeat(np.arange(len(i)),length[i])[mismatch]]=False
    rejected=int((~aligned).sum())
    if rejected:
        eligibility[np.isin(lane,lane[i[~aligned]])]=False
        i=i[aligned];k=k[aligned];j=j[aligned]
    if len(i)<100:raise ValueError("too few identical menus")
    # A sampled prior, unmodified decision provides a negative for the
    # nomination clock, not a terminal loss for an action nobody tried.
    tick=np.full(n,len(h),dtype="i4");tick[lane[i]]=rank[i]
    untouched=np.flatnonzero(eligibility&(rank<tick[lane])&(width>1))
    shuffle=np.random.default_rng(d["seed"]+81223).permutation(untouched)
    _,one=np.unique(lane[shuffle],return_index=True)
    u=shuffle[one];all_rows=np.r_[i,u]
    future=np.zeros((len(i),2,2),dtype="i4")
    for a,rows in enumerate((i,k)):
        for slot,root in enumerate(rows):
            owner=lane[root]
            span=order[start[owner]:start[owner]+size[owner]]
            t=turn[span]
            use=np.searchsorted(t,[turn[root]+1,turn[root]+2])
            for horizon,z in enumerate(use):
                if z<len(span) and t[z]==turn[root]+1+horizon:future[slot,a,horizon]=span[z]+1
    def encode(index):
        columns=np.arange(count[index].max(initial=1))[None,:]
        valid=columns<count[index,None]
        ids=(ex[index,None]+columns)*valid
        obj=np.concatenate((x[ids],xe[ids]),-1)
        return encode_state(torch.tensor(g[index],dtype=torch.float),
                torch.tensor(obj,dtype=torch.float),torch.from_numpy(~valid)).numpy()
    scene=encode(all_rows)
    seq=np.zeros((len(i),2,2,223),dtype="f");observed=future>0
    seq[observed,:222]=encode(future[observed]-1)
    seq[observed,222]=1.
    lengths=width[all_rows].astype('i4')
    ax=np.repeat(ay[all_rows],lengths)+np.arange(lengths.sum())-np.repeat(lengths.cumsum()-lengths,lengths)
    op=encode_act(torch.tensor(np.concatenate((y[ax],ye[ax]),-1),dtype=torch.float)).numpy()
    paired=np.arange(len(all_rows))<len(i)
    result=np.zeros((len(all_rows),2),dtype='f')
    result[paired]=np.stack((outcome[j],outcome[lane[i]]),1)
    # First half of the successor stack always means control/the old choice.
    targets=np.zeros((len(all_rows),2,446),dtype="f")
    targets[paired]=seq[:,::-1].reshape(len(i),2,-1)
    source=dict(generation=gen,seed=d["seed"],bank=d["bank"],transport=d["adapter"],data=s["teacher"]["file"],
        roots=int(keep.sum()),excluded=rejected,changed=len(i),neutral=len(u),good=int((outcome[lane[i]]>outcome[j]).sum()),
        bad=int((outcome[lane[i]]<outcome[j]).sum()))
    return source,dict(scene=scene,menu=op,width=lengths,anchor=anchor[all_rows],played=m[all_rows],
                    pair=paired,turn=turn[all_rows],future=targets,score=result,gen=np.full(len(all_rows),gen))

class Futures:
    def __init__(self,root):
        pieces=[];self.sources=[]
        for g in range(2,21):
            entry,stream0=stream(root/f"g{g:03d}_collect_1",g)
            print("PAIR",entry,flush=True)
            self.sources.append(entry);pieces.append(stream0)
        if (len({item["bank"] for item in self.sources})!=1 or len({item["seed"] for item in self.sources})!=len(self.sources)
            or len({item["transport"] for item in self.sources})!=1):
            raise ValueError("repeated game seed or changed input format")
        sets={k:np.concatenate([a[k] for a in pieces]) for k in pieces[0]}
        self.width=sets["width"];self.gen=sets["gen"];self.out=sets["score"]
        self.diff=(self.out[:,1]-self.out[:,0])*.5
        self.mode=sets["pair"];self.act=sets["played"];self.turn=sets["turn"];self.first=sets["anchor"]
        if not np.array_equal(self.mode,self.act!=self.first):raise ValueError("labels misaligned")
        for key in ("scene","menu","score","future","pair","played","anchor","width"):
            if not np.isfinite(sets[key]).all():raise ValueError("nonfinite sample")
        self.t={k:torch.from_numpy(np.ascontiguousarray(v)).cuda() for k,v in sets.items()}
        self.offset=self.t["width"].cumsum(0)-self.t["width"]
    def batch(self,ix):
        rows=torch.as_tensor(ix,dtype=torch.long,device="cuda")
        values=self.t
        columns=torch.arange(int(self.width[ix].max()),device="cuda")[None,:]
        mask=columns>=values["width"][rows,None]
        data=values["menu"][(self.offset[rows,None]+columns).masked_fill(mask,0)]
        return rows,(values["scene"][rows],data,mask,values["anchor"][rows].long())

def block(src,width,out,drop=.075):
    return nn.Sequential(nn.Linear(src,width),nn.LayerNorm(width),nn.SiLU(),nn.Dropout(drop),nn.Linear(width,out))

class FuturePolicy(nn.Module):
    """Actor and counterfactual outcome layer share an imagined public successor.
    Prefer a costly preparation only if it beats the current action; ties
    cannot win by being generally fluent. Opponent identities never enter.
    """
    def __init__(self,width=64):
        super().__init__()
        d=self.width=width
        self.scene=block(222,128,d)
        self.operation=block(190,96,d)
        self.effect=block(3*d,112,d)
        self.consequence=block(2*d,144,446)
        self.forecast=block(2*d,80,1)
        self.preference=block(4*d,112,1)
        self.tie=block(3*d,96,1)
        self.nominate=block(5*d,112,1)
        self.clock=block(5*d,80,1)
    def forward(self,scene,action,mask,base):
        u=self.scene(scene);v=self.operation(action)
        s=u[:,None].expand_as(v)
        after=self.effect(torch.cat((s,v,s*v),2))
        h=after[torch.arange(len(base),device=scene.device),base]
        left=h[:,None].expand_as(v)
        def rel(a,b):
            return self.preference(torch.cat((s,a,b,a*b),2)).squeeze(-1)
        delta=rel(after,left)-rel(left,after)
        tie=self.tie(torch.cat((s,left+after,(left-after).abs()),2)).squeeze(-1)
        contrast=torch.stack((-delta,tie,delta),2)
        salience=torch.cat((s,v,after,left,after-left),2)
        nominate=self.nominate(salience).squeeze(-1)
        valid=~mask
        pooled=torch.cat((u,h,v.masked_fill(mask[...,None],-1e4).amax(1),
            after.masked_fill(mask[...,None],-1e4).amax(1),
            (after*valid[...,None]).sum(1)/valid.sum(1,keepdim=True).clamp_min(1)),1)
        gate=self.clock(pooled).squeeze(-1)
        ban=mask.scatter(1,base[:,None],True)
        return gate,nominate.masked_fill(ban,-1e4),contrast,s,after
    def extra(self,query):
        s,after=query
        joint=torch.cat((s,after),2)
        return self.consequence(joint),self.forecast(joint).squeeze(-1)
    def select(self,scene,action,mask,base):
        gate,prior,odds,_,_=self(scene,action,mask,base)
        outcome=odds.softmax(-1)
        expected=outcome[...,2]-outcome[...,0]
        support=prior.softmax(1)
        merit=expected*support.sqrt()*gate.sigmoid()[:,None]
        admit=mask.scatter(1,base[:,None],True)
        merit=merit.masked_fill(admit,-1e4)
        value,chosen=merit.max(1)
        row=torch.arange(len(base),device=scene.device)
        return chosen,value,support[row,chosen],expected[row,chosen]

def objective(net,d,indices):
    data=d.t
    rows,batch=d.batch(indices);base=batch[-1]
    gate,proposal,odds,s,after=net(*batch)
    actual=data["played"][rows].long()
    paired=data["pair"][rows]
    rr=torch.where(paired)[0]
    if len(rr)==0:return F.softplus(gate).mean()
    idx=rows[rr]
    branch=torch.stack((base[rr],actual[rr]),1)
    y=data["score"][idx]
    swing=(y[:,1]-y[:,0])*.5
    label=torch.stack(((-swing).relu(),1-swing.abs(),swing.relu()),1)
    endpoint=odds[rr,actual[rr]]
    a=F.cross_entropy(endpoint,label)
    signal=(swing>0).float()
    # Trigger and action have separate losses; sparse wins identify
    # the right moments. A tie supplies no preferred action.
    trigger=torch.zeros_like(gate);trigger[rr]=signal
    b=F.binary_cross_entropy_with_logits(gate,trigger,pos_weight=gate.new_tensor(5.))
    c=(F.cross_entropy(proposal[rr],actual[rr],reduction="none")*signal).sum()/signal.sum().clamp_min(1.)
    forecast,result=net.extra((s[rr[:,None],branch],after[rr[:,None],branch]))
    successor=data["future"][idx]
    generic=F.smooth_l1_loss(forecast,successor,beta=.15)
    difference=F.smooth_l1_loss(forecast[:,1]-forecast[:,0],successor[:,1]-successor[:,0],beta=.12)
    absolute=F.binary_cross_entropy_with_logits(result,.5*(1+y))
    return a+.62*b+.39*c+.31*absolute+.78*generic+1.22*difference

@torch.inference_mode()
def assess(net,d,indices,cuts):
    net.eval();order=indices[np.argsort(d.width[indices],kind="stable")]
    out=[]
    for start in range(0,len(order),64):
        _,args=d.batch(order[start:start+64])
        out.append(torch.stack(net.select(*args),1).cpu().numpy())
    action,v,support,expected=np.concatenate(out,0).T
    if not np.isfinite(v).all():raise ValueError("nonfinite")
    match=d.mode[order]&(action==d.act[order])
    effect=d.diff[order]
    metrics=[]
    for cut in cuts:
        pick=v>=cut
        paid=match&pick
        value=float(effect[paid].sum())
        noise=float(np.linalg.norm(effect[paid]));cost=int((pick&~match).sum())
        metrics.append(dict(threshold=float(cut),n=len(order),proposals=int(pick.sum()),paired=int(paid.sum()),
            positive=int((paid&(effect>0)).sum()),negative=int((paid&(effect<0)).sum()),net=value,
            earlier=int((paid&(effect>0)&(d.turn[order]<=4)).sum()),unverified=cost,
            merit=float(value-1.1*noise-.16*cost)))
    return metrics

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    def progress(step,phase="train"):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=step,requested=c.steps,steps=step,workers=1))
    progress(0)
    d=Futures(c.root)
    train=np.flatnonzero(d.gen<=16);dev=np.flatnonzero((d.gen==17)|(d.gen==18));held=np.flatnonzero(d.gen>=19)
    if min(len(train),len(dev),len(held))<512:raise ValueError("sparse prefix")
    net=FuturePolicy().cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.0012,weight_decay=.028)
    cuts=(.003,.006,.01,.015,.02,.035,.05,.075,.1,.15,.21,.28,.4,.55,.75)
    buckets=np.array_split(train[np.argsort(d.width[train],kind="stable")],max(1,len(train)//512))
    best=None;curve=[];check=None
    for step in range(1,c.steps+1):
        pool=buckets[int(rng.integers(len(buckets)))]
        n=128 if d.width[pool].max()<100 else 36
        batch=rng.choice(pool,n,replace=False)
        net.train()
        opt.zero_grad(set_to_none=True)
        loss=objective(net,d,batch)
        loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.5,error_if_nonfinite=True)
        opt.step()
        if step%50==0:progress(step)
        if step%100==0 or step==c.steps:
            choose=max(assess(net,d,dev,cuts),key=lambda m:(m["merit"],m["positive"],m["threshold"]))
            print("DEV",step,choose,flush=True)
            curve.append([step,choose])
            if best is None or best["merit"]<choose["merit"]:
                best=choose;check=copy.deepcopy(dict(state=net.state_dict(),optimizer=opt.state_dict(),
                      step=step,rng=rng.bit_generator.state,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state()))
    net.load_state_dict(check["state"])
    test=assess(net,d,held,[best["threshold"]])[0]
    trial=bool(test["merit"]>0 and best["merit"]>0 and test["positive"]>4)
    meta=dict(version=REV,source=d.sources,bank=d.sources[0]["bank"],driver=sha(__file__),
              width=net.width,threshold=best["threshold"],trial=trial,seed=c.seed)
    torch.save(dict(**meta,step=check["step"],state=net.state_dict()),c.out/"future.pt")
    torch.save(dict(**meta,**check),c.out/"restart.pt")
    summary=dict(**meta,train=len(train),tune=best,held=test,history=curve,selected=check["step"],updates=c.steps,
        sha=sha(c.out/"future.pt"),restart=sha(c.out/"restart.pt"),
        scope="early agreement on paired options, prior teacher outcomes. Not a live match.")
    save(c.out/"summary.json",summary)
    print("FUTURE",trial,test,flush=True)
    progress(c.steps,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","root"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
