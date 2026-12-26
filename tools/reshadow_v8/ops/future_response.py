"""A predictive state for whole plans, trained from public engine events.

At decision i the state is a recurrent summary of public observations and
actual own choices with index <i. Train it jointly on the actual next public
state, next two turn boundaries, roles of later actions and terminal return.
No one of those future events is a policy input or an extra reward. The
independent jury and hidden game logs are never opened.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha
from episode_memory import encode_state,encode_act

def block(n,d):
    return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))

class Response(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.width=d
        self.scene=block(222,d);self.event=block(190,d)
        self.recall=nn.GRU(d*2,d,batch_first=True)
        self.before=block(2*d,d)
        self.after=block(4*d,d)
        self.return_prior=nn.Linear(d,1)
        self.return_action=nn.Linear(d,1)
        self.length=nn.Linear(d,3)
        self.changes=nn.Linear(d,3*222)
        self.portfolio=nn.Linear(d,2*190)
    def context(self,scene,previous):
        return self.before(torch.cat((scene,previous),-1))
    def proposal(self,current,move):
        h=self.after(torch.cat((current,move,current*move,move-current),-1))
        return h,self.return_action(h).squeeze(-1)
    def encode(self,states,events,hidden=None):
        s=self.scene(states);a=self.event(events)
        trace,_=self.recall(torch.cat((s,a),-1),hidden)
        # i is available only for predicting i+1 and later.
        h0=torch.zeros_like(trace[:,:1]) if hidden is None else hidden.transpose(0,1)
        h=torch.cat((h0,trace[:,:-1]),1)
        return self.context(s,h),a

def cuda(v,dtype=torch.float32):
    return torch.as_tensor(v,device="cuda",dtype=dtype)

class Archive:
    def __init__(self,c,source):
        read=lambda k:json.loads((source/k).read_text())
        p,s,d,a=map(read,("protocol.json","summary.json","arena/design.json","programs.json"))
        if (p["schema"] not in ("whole-basket-v1","inventory-coverage-1","rolling-plan-1")
            or p["split"]!="train" or p["seed"]!=d["seed"] or d["mode"]!="frontier"
            or p["branches"]!=d["siblings"] or d["train_cells"]!=272
            or s["complete"]!=p["roots"] or s["unknown"] or s["mismatched"]
            or s["receipt"]!=sha(source/"arena/games.jsonl") or p["programs"]!=sha(source/"programs.json")
            or s["trajectory"]["file"]!=sha(source/"public.npz")):raise ValueError("not sealed training data")
        n=p["roots"];b=p["branches"]
        self.seed=p["seed"];self.actor=p["init"];self.rules=p["bank"]
        z=sorted(map(json.loads,(source/"arena/games.jsonl").open()),key=lambda u:u["id"])
        if len(z)!=n*b or any(r["id"]!=i or r["i"]!=i//b or not r["known"] or
            any(r[k]!=z[i-i%b][k] for k in ("deck0","deck1","first","shuffle")) for i,r in enumerate(z)):
            raise ValueError("pairing changed")
        self.outcome=np.array([.5 if r["winner"]==-2 else float(r["winner"]==a["seat"][i//b])
                                 for i,r in enumerate(z)],dtype="f")
        with np.load(source/"public.npz",allow_pickle=False) as f:
            h=f["h"].astype(int)
            opt=np.r_[0,h[:,3].cumsum()[:-1]]+h[:,5]
            if np.any(h[:,5]<0) or np.any(h[:,5]>=h[:,3]):raise ValueError("illegal observation")
            y=np.concatenate((f["y"][opt],f["ye"][opt]),1)
            x=np.concatenate((f["x"],f["xe"]),1);g=f["g"]
        order=h[:,0].argsort(kind="stable")
        counts=h[:,2]
        starts=np.r_[0,counts.cumsum()[:-1]]
        tokens=[];moves=[]
        for offset in range(0,len(h),3072):
            ids=order[offset:offset+3072]
            col=np.arange(int(max(1,counts[ids].max())))[None]
            present=col<counts[ids,None];slot=(starts[ids,None]+col)*present
            tokens.append(encode_state(cuda(g[ids]),cuda(x[slot]),cuda(~present,torch.bool)).half())
            moves.append(encode_act(cuda(y[ids])).half())
        self.state=torch.cat(tokens);self.action=torch.cat(moves)
        self.time=h[order,1];self.identity=h[order,0];self.slots=b
        self.receipt=dict(source=source.name,seed=self.seed,sha=s["trajectory"]["file"],
                  games=len(z),steps=len(order),branches=b,origins=n)
        print("LOADED",self.receipt,flush=True)

class Streams:
    def __init__(self,c,data):
        m=torch.load(c.reference,map_location="cpu",weights_only=True)
        if any(u.actor!=m["actor"] or u.rules!=m["bank"] for u in data) or len({u.seed for u in data})!=len(data):
            raise ValueError("different rules or duplicate grid")
        self.actor=m["actor"];self.rules=m["bank"]
        self.scale=m["scale"].cuda();self.weight=m["weight"].cuda()
        count=[len(u.outcome) for u in data]
        ids=np.concatenate([u.identity+j for u,j in zip(data,np.r_[0,np.cumsum(count)[:-1]])])
        turn=np.concatenate([u.time for u in data])
        self.result=cuda(np.concatenate([u.outcome for u in data]))
        self.s=(torch.cat([u.state for u in data]).float()/self.scale).half()
        self.a=(torch.cat([u.action for u in data]).float()/self.weight).half()
        self.size=len(ids)
        if np.any((ids[1:]==ids[:-1])&(turn[1:]<turn[:-1])) or not np.all(turn<100):
            raise ValueError("temporal order")
        self.bounds=np.r_[0,np.bincount(ids,minlength=len(self.result)).cumsum()]
        self.length=np.diff(self.bounds)
        rng=np.random.default_rng(c.seed+164279)
        reserve=np.concatenate([np.repeat(rng.permutation(len(u.outcome)//u.slots)%8==0,u.slots)
                                for u in data])
        self.test=np.flatnonzero((self.length>0)&reserve)
        self.train=np.flatnonzero((self.length>0)&~reserve)
        labels=ids*128+turn
        end=self.bounds[ids+1]
        # Last game may end at the terminal index. Build exclusive ranges
        # explicitly and mark missing next observations as censored.
        next1=np.searchsorted(labels,labels+1)
        next2=np.searchsorted(labels,labels+2)
        next3=np.searchsorted(labels,labels+3)
        nxt=np.stack((np.arange(len(ids))+1,next1,next2),1)
        self.exists=cuda(nxt<end[:,None],torch.bool)
        self.nxt=cuda(nxt.clip(max=len(ids)-1),torch.long)
        # Accumulate independently per lane in fp64 to avoid the cancellation
        # of differences between long global prefixes.
        total=len(self.result);payoff=[]
        for first in range(0,total,512):
            l,r=self.bounds[first],self.bounds[min(first+512,total)]
            block=self.a[l:r].double()
            prefix=torch.cat((torch.zeros((1,190),device="cuda",dtype=block.dtype),block.cumsum(0)))
            ix=slice(l,r)
            here=prefix[next1[ix]-l]-prefix[torch.arange(1,r-l+1,device="cuda")]
            next_turn=prefix[next3[ix]-l]-prefix[next1[ix]-l]
            payoff.append(torch.asinh(torch.stack((here,next_turn),1)).half())
        self.held=torch.cat(payoff);del payoff
        if not torch.isfinite(self.held).all():raise ValueError("future stats")

    def batch(self,model,ids,summary=False):
        # Homogeneous padded batches; the GRU sees only strict prefixes.
        lengths=self.length[ids];M=int(lengths.max());col=np.arange(M)[None]
        ok=col<lengths[:,None]
        raw=(self.bounds[ids,None]+col)*ok
        idx=cuda(raw,torch.long);visible=cuda(ok,torch.bool)
        current,act=model.encode(self.s[idx].float(),self.a[idx].float())
        q=idx[visible]
        before=current[visible];a=act[visible]
        after,value=model.proposal(before,a)
        now=model.return_prior(before).squeeze(1)
        truth=self.result[cuda(ids,torch.long)][:,None].expand_as(idx)[visible]
        reached=self.exists[q]
        observed=self.s[self.nxt[q]].float()-self.s[q,None].float()
        move=model.changes(after).reshape(-1,3,222)
        next_features=model.portfolio(after).reshape(-1,2,190)
        steps=F.smooth_l1_loss(move,observed,reduction="none").mean(2)
        baseline=F.smooth_l1_loss(torch.zeros_like(move),observed,reduction="none").mean(2)
        event=F.smooth_l1_loss(next_features,self.held[q].float(),reduction="none").mean(2)
        delta=(steps*reached).sum()/reached.sum().clamp_min(1)
        risk=F.binary_cross_entropy_with_logits(value,truth)
        direct=F.binary_cross_entropy_with_logits(now,truth)
        duration=F.binary_cross_entropy_with_logits(model.length(after),reached.float())
        objective=risk+.4*direct+1.3*delta+.6*event.mean()+.32*duration
        if not summary:return objective
        return torch.cat([torch.stack([risk*len(q),direct*len(q),duration*len(q),event.sum()/2,
                      torch.tensor(float(len(q)),device="cuda")]),(steps*reached).sum(0),
                      (baseline*reached).sum(0),reached.sum(0).float()])

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    rng=np.random.default_rng(c.seed);sources=[];proof=[]
    for path in c.input:
        doc=Archive(c,path);proof.append(doc.receipt);sources.append(doc)
        save(c.job/"public.json",dict(phase="collect",generation=3,roots=len(sources),requested=len(c.input),
                                    steps=sum(u["steps"] for u in proof)))
    tapes=Streams(c,sources);del sources,doc
    model=Response(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.0011,weight_decay=.01)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.updates,eta_min=.00013)
    ordered=tapes.train[np.argsort(tapes.length[tapes.train])]
    # Draw a local quantile window to cut padding. Draws remain random
    # over natural lengths rather than selecting terminal examples by skill.
    for step in range(1,c.updates+1):
        start=int(rng.integers(len(ordered)))
        ids=ordered[(start+rng.integers(0,384,40))%len(ordered)]
        loss=tapes.batch(model,ids)
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),2.,error_if_nonfinite=True)
        opt.step();sched.step()
        if step==1 or step%200==0 or step==c.updates:
            print("RESPONSE",step,float(loss),torch.cuda.max_memory_allocated()//(1024**2),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=3,roots=step,requested=c.updates,
                      steps=step,loss=float(loss)))
    model.eval()
    with torch.inference_mode():
        test=tapes.test[np.argsort(tapes.length[tapes.test])]
        w=torch.stack([tapes.batch(model,test[j:j+64],True) for j in range(0,len(test),64)]).sum(0).cpu().numpy().astype(float)
    stats=dict(steps=int(w[4]),action_logloss=w[0]/w[4],state_logloss=w[1]/w[4],
            horizon_loss=w[2]/w[4],event_loss=w[3]/w[4],observed=w[11:14].astype(int).tolist(),
            errors=(w[5:8]/w[11:14]).tolist(),persistence=(w[8:11]/w[11:14]).tolist())
    path=c.out/"response.pt"
    torch.save(dict(kind="action-response-1",source=sha(__file__),inputs=[u["sha"] for u in proof],state=model.state_dict(),
           scale=tapes.scale.cpu(),weight=tapes.weight.cpu(),width=c.width,bank=tapes.rules,actor=tapes.actor,
           optimizer=opt.state_dict(),scheduler=sched.state_dict(),steps=c.updates,seed=c.seed),path)
    save(c.out/"summary.json",dict(split="train",sources=proof,train=len(tapes.train),held=len(tapes.test),
       steps=tapes.size,holdout=stats,sha=sha(path),code=sha(__file__),peak=int(torch.cuda.max_memory_allocated())))
    print("SEALED",stats,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=3,roots=c.updates,requested=c.updates,steps=c.updates))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","reference"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--input",nargs="+",type=Path,required=True)
    for k in ("seed","width","updates"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
