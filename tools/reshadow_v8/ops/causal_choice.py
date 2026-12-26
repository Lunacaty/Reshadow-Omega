"""What is the effect of an actual action if its continuation also changes?

Supervise two orthogonal contrasts at one common PUBLIC intervention point:
mean action advantage across continuations, and paired follow-through gain for
each proposal. Score the eight programs jointly. Same-deal alternatives and
repeated actions never count as independent trials. Forecast features are
computed before the move by a frozen recurrent model of other training games.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import sha,save
from future_response import Response,cuda
from episode_memory import encode_act

def load_response(path):
    data=torch.load(path,map_location="cuda",weights_only=True)
    if (data["kind"]!="action-response-1" or data["source"]!=sha(Path(__file__).with_name("future_response.py"))):
        raise ValueError("changed encoder")
    model=Response(data["width"]).cuda().eval()
    model.load_state_dict(data["state"])
    return data,model

def public_features(model,context,event,base,descriptors,used,turn,support):
    # Inputs: four proposed actions from the very same public view. Teacher
    # logits are computed without search. No future trajectory is consulted.
    scene=context[:,None].expand(-1,event.shape[1],-1)
    actor=model.event(event)
    h,q=model.proposal(scene,actor)
    survival=model.length(h).sigmoid()
    next_state=model.changes(h).reshape(*q.shape,3,222)
    next_actions=model.portfolio(h).reshape(*q.shape,2,190)
    summary=torch.stack((next_state.abs().mean(3)[:,:,0],next_state.abs().mean(3)[:,:,1],
                 next_state.abs().mean(3)[:,:,2],next_actions.abs().mean(3)[:,:,0],
                 next_actions.abs().mean(3)[:,:,1]),2)
    gap=(base-base[:,:1]).clamp(-6,6)
    estimator=model.return_prior(context)[:,0].clamp(-5,5)
    info=torch.stack((gap,q.clamp(-5,5),q.sigmoid(),(used>0).float(),
                      ((used&used[:,:1])!=0).float()),2)
    score=(descriptors-descriptors[:,:1]).clamp(-6,6)
    compressed=torch.cat((info,score,survival,summary),2)
    common=torch.stack((turn.float()/10,support.float()/8,estimator,estimator.sigmoid()),1)
    duration=common[:,None].expand(-1,q.size(1),-1)
    tiny=torch.cat((compressed,duration,compressed*duration[:,:,0:1],compressed*duration[:,:,3:4]),2)
    # Shrunk wider features are optional; the compact head is prespecified.
    wide=torch.cat((tiny,scene,h,actor,h*actor,scene*actor),2)
    return tiny,wide

class Joined:
    def __init__(self,root,data,model):
        get=lambda k:json.loads((root/k).read_text())
        p,s,d,program=map(get,("protocol.json","summary.json","arena/design.json","programs.json"))
        if (p["schema"] not in ("public-junction-1","public-junction-2") or p["split"]!="train"
           or p["seed"]!=d["seed"] or d["train_cells"]!=272 or d["mode"]!="frontier" or d["siblings"]!=8
           or s["complete"]!=p["roots"] or s["unknown"] or s["mismatched"] or p["init"]!=data["actor"]
           or data["bank"]!=p["bank"] or sha(root/"arena/games.jsonl")!=s["receipt"]
           or sha(root/"programs.json")!=p["programs"] or sha(root/"junction.npz")!=s["trajectory"]["file"]
           or sha(root/"timeline.npz")!=s["trajectory"]["trace"]
           or s["trajectory"]["file"] in data["inputs"]):raise ValueError("unexpected causal source")
        self.cfg=p;self.receipt=s["trajectory"]["file"]
        rows=sorted(map(json.loads,(root/"arena/games.jsonl").open()),key=lambda u:u["id"])
        if len(rows)!=8*p["roots"] or any(r["id"]!=i or r["i"]!=i//8 or not r["known"] or
            any(r[k]!=rows[i-i%8][k] for k in ("deck0","deck1","first","shuffle")) for i,r in enumerate(rows)):
            raise ValueError("unpaired natural deals")
        actual=np.array([.5 if r["winner"]==-2 else float(r["winner"]==program["seat"][i//8])
                    for i,r in enumerate(rows)],dtype="f").reshape(-1,8)
        with np.load(root/"junction.npz",allow_pickle=False) as src:
            v={k:src[k] for k in src.files}
        z=v["h"].astype(int);A=v["aligned"]
        head=z[A[:,0]];deals=head[:,0]//8
        promised=head[:,8:]
        if (not np.array_equal(z[A,0],deals[:,None]*8+np.arange(8)) or
              not np.array_equal(z[A,5],np.tile(promised,(1,2)))):raise ValueError("unequal treatment")
        action_address=np.r_[0,z[:,3].cumsum()[:-1]][A[:,0],None]+promised
        b=cuda(v["p"][action_address])
        scores=cuda(v["prior"][action_address])
        operation=encode_act(cuda(np.concatenate((v["y"][action_address],v["ye"][action_address]),2)))
        seeds=np.array(program.get("support",np.zeros(p["roots"],int)))[deals]
        fields=cuda(v["uses"][action_address],torch.long)
        # Only fields before the focal choice can enter the recurrent context.
        with np.load(root/"timeline.npz",allow_pickle=False) as f:
            trace=f["step"].astype(int)
            state=f["state"];event=f["operation"]
        order=np.argsort(trace[:,0],kind="stable")
        first=np.r_[0,np.bincount(trace[:,0],minlength=len(rows)).cumsum()]
        pivot=np.flatnonzero(trace[order,5])
        at=np.full(len(rows),-1,int)
        at[trace[order[pivot],0]]=pivot
        roots=head[:,0]
        size=(at[roots]-first[roots])+1
        if np.any(size<1) or np.any(at[z[A,0]]-first[z[A,0]]!=size[:,None]-1):
            raise ValueError("unaligned prefix")
        prefix=order[at[z[A,0]]]
        if not np.array_equal(event[prefix[:,:4]],operation.half().cpu().numpy()):raise ValueError("wrong action labels")
        # Detect any divergent earlier choices. Leave true differences in
        # state observation out rather than manufacturing a common root.
        good=np.ones(len(A),bool)
        for offset in range(8):
            alt=roots+offset
            ids=np.repeat(first[roots]-np.r_[0,size.cumsum()[:-1]],size)+np.arange(size.sum())
            other=ids+np.repeat(first[alt]-first[roots],size)
            bad=((trace[order[ids],4]!=trace[order[other],4])&(trace[order[ids],5]==0))
            bad|=(state[order[ids]]!=state[order[other]]).any(1)
            good&=~np.logical_or.reduceat(bad,np.r_[0,size.cumsum()[:-1]])
        ctx=[]
        for start in range(0,len(roots),96):
            take=np.arange(start,min(start+96,len(roots)))
            pos=np.minimum(np.arange(size[take].max())[None],size[take,None]-1)
            use=order[first[roots[take],None]+pos]
            # Explicitly wipe the current action; it is not an input.
            x=cuda(state[use])/data["scale"]
            y=cuda(event[use])/data["weight"]
            mask=cuda(pos>=size[take,None]-1,torch.bool)
            current,_=model.encode(x,y.masked_fill(mask[:,:,None],0))
            ctx.append(current[torch.arange(len(take),device="cuda"),cuda(size[take]-1,torch.long)])
        small,full=public_features(model,torch.cat(ctx),operation/data["weight"],b,scores,
                            fields,cuda(head[:,1]),cuda(seeds))
        self.y=cuda(actual[deals[good]])
        self.names=deals[good];self.full=full[good];self.tiny=small[good]
        self.slot=cuda(promised[good],torch.long)
        self.support=seeds[good]
        self.val=(np.random.default_rng(p["seed"]+349).permutation(p["roots"])%4)==0
        self.all=actual
        self.proof=dict(source=root.name,seed=p["seed"],seen=len(roots),passed=int(good.sum()),
                        witness=self.receipt,labels=s["receipt"],actor=p["actor"],memory=p["network"])

def ridge(v,z,weights,shrink):
    f=v.flatten(0,1);w=weights.reshape(-1)
    scale=((w[:,None]*f.square()).sum(0)/w.sum()).sqrt().clamp_min(.10)
    x=(f/scale).clamp(-4,4)*w.sqrt()[:,None]
    yz=z.reshape(-1)*w.sqrt()
    a=x.T@x
    penalty=torch.eye(a.size(0),device="cuda")*shrink
    coef=torch.linalg.solve(a+penalty,x.T@yz)
    return dict(scale=scale,coef=coef)

def unique(picks):
    eq=picks[:,:,None]==picks[:,None]
    copies=eq.sum(2).float()
    w=copies.reciprocal()
    return w/w.sum(1,keepdim=True)

def train(x,y,picks,wide):
    wt=unique(picks)
    # The first-action estimate is invariant to an offset shared by all
    # branches, the continuation only compares exact same proposals.
    center=lambda z:z-(z*wt[:,:,None]).sum(1,keepdim=True)
    reward=(y[:,:4]+y[:,4:])*.5
    diff=y[:,4:]-y[:,:4]
    step=center(x);rel=center(reward[:,:,None])[:,:,0]
    cont=torch.cat((torch.ones_like(step[:,:,:1]),x),2)
    gain=mean=diff.mul(wt).sum()/wt.sum()
    alpha=6*x.size(2) if wide else 2*x.size(2)
    first=ridge(step,rel,wt,alpha)
    successor=ridge(cont,diff-mean,wt,alpha)
    return dict(first=first,follow=successor,gain=gain)

def predict(x,picks,w):
    weight=unique(picks)
    def score(v,m):return (v/m["scale"]).clamp(-4,4)@m["coef"]
    first=score(x-(x*weight[:,:,None]).sum(1,keepdim=True),w["first"])
    future=score(torch.cat((torch.ones_like(x[:,:,:1]),x),2),w["follow"])+w["gain"]
    return first,future,torch.cat((first-.5*future,first+.5*future),1)

@torch.inference_mode()
def run(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1);c.out.mkdir()
    cfg,m=load_response(c.response)
    streams=[];sources=[]
    for k,path in enumerate(c.input):
        z=Joined(path,cfg,m);streams.append(z);sources.append(z.proof)
        save(c.job/"public.json",dict(phase="collect",generation=3,roots=k+1,requested=len(c.input),steps=len(z.names)))
    if len({(q["actor"],q["memory"]) for q in sources})!=1 or len({q["seed"] for q in sources})!=len(sources):
        raise ValueError("incompatible proposals")
    join=lambda key:torch.cat([getattr(s,key) for s in streams])
    y=join("y");picks=join("slot")
    h=cuda(np.concatenate([s.val[s.names] for s in streams]),torch.bool)
    support=cuda(np.concatenate([s.support for s in streams]),torch.long)
    result={};nets={};ledger={}
    for key in ("tiny","full"):
        x=join(key)
        net=train(x[~h],y[~h],picks[~h],key=="full")
        nets[key]=net
        a,b,q=predict(x,picks,net)
        if not torch.isfinite(q).all():raise ValueError("nonfinite policy")
        ledger[key]=q.cpu().numpy()
        def report(mask):
            score=y[mask];pred=q[mask];z=torch.arange(len(score),device="cuda")
            if not len(z):return {}
            best=pred.argmax(1)
            independent=a[mask].argmax(1)+(b[mask,0]>0).long()*4
            lower=pred[:,:4].argmax(1)
            values=lambda idx:score[z,idx]
            raw=score[:,0]
            def effect(index,base=raw):
                d=values(index)-base
                return [int((d>0).sum()),int((d<0).sum()),float(d.sum())]
            return dict(n=len(z),anchor=float(raw.sum()),fixed=float(score[:,4].sum()),
               joint=effect(best),first_only=effect(lower),separate=effect(independent),
               relative_to_fixed=effect(best,score[:,4]),unique_net=float((values(best)-values(independent)).sum()),
               composition=torch.bincount(best,minlength=8).tolist())
        result[key]=dict(train=report(~h),validation=report(h),unaided=report(h&(support==0)))
    path=c.out/"choice.pt"
    torch.save(dict(kind="factual-selector-1",nets=nets,code=sha(__file__),response=sha(c.response),
                sources=sources,actor=sources[0]["actor"],motif=sources[0]["memory"]),path)
    np.savez_compressed(c.out/"estimates.npz",held=h.cpu().numpy(),actual=y.cpu().numpy(),**ledger)
    save(c.out/"summary.json",dict(split="train",inputs=sources,rows=len(y),fit=int((~h).sum()),
       holdout=int(h.sum()),reports=result,weight=sha(path),code=sha(__file__)))
    print("SEALED",result["tiny"]["validation"],result["full"]["validation"],flush=True)
    save(c.job/"public.json",dict(phase="done",generation=3,roots=len(y),requested=len(y),steps=len(y)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("job","out","response"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--input",nargs="+",type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    run(p.parse_args())
