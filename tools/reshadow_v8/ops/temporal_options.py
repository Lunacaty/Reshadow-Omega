"""Sequence-aware counterfactual distillation on sealed *training* menus.

The history is computed from previous actions of the acting seat only. The
anchor is the unassisted reference action, never a search result. Learn two
channels: verified between-trajectory improvements, and search edits in actual
victories. Equal outcomes do not imply a winning suffix has no execution
value. Never train on an evaluation transcript, card identity, or diagnostics.
"""
from pathlib import Path
import argparse,collections,json,gzip,hashlib
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha
from option_learner import Packed

# Raw reference and selected actions are represented by their *public*
# consequences, never their pointer indices, owners' private decks or seeds.
def advance_history(previous,g,taken,ref):
    def read(x):return torch.cat((x[:,:16],x[:,172:]),1)
    p=read(taken)
    event=torch.cat((g,p,p-read(ref)),1)
    return torch.cat((event,.84*previous[:,96:]+.16*event),1)


class Continuation(nn.Module):
    def __init__(self,width):
        super().__init__()
        d=width
        self.entity=nn.Sequential(nn.Linear(76,d),nn.SiLU(),nn.Linear(d,d))
        self.action=nn.Sequential(nn.Linear(196,d),nn.SiLU(),nn.Linear(d,d))
        self.recent=nn.Sequential(nn.Linear(192,d),nn.SiLU(),nn.Linear(d,d))
        self.context=nn.Sequential(nn.Linear(6*d+16,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.reader=nn.Linear(d,d,bias=False)
        self.adapter=nn.Sequential(nn.Linear(d*7,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.06),
                                   nn.Linear(d,d),nn.SiLU(),nn.Linear(d,2))

    def forward(self,g,x,a,ep,pad,base,hist):
        e=self.entity(x).masked_fill(ep[...,None],0.)
        act=self.action(a)
        anchor=act[torch.arange(len(g),device=g.device),base]
        area=torch.stack(((x[:,:,0]>0)&(x[:,:,1]>0),(x[:,:,0]>0)&(x[:,:,2]>0),
                          (x[:,:,0]<0)&(x[:,:,2]>0)),1).to(e.dtype)
        m=self.recent(hist)
        pool=act.masked_fill(pad[...,None],-1e4).amax(1)
        state=self.context(torch.cat((g,(area@e).flatten(1),anchor,pool,m),1))
        att=(self.reader(act+state[:,None])@e.transpose(1,2))/e.shape[-1]**.5
        match=att.masked_fill(ep[:,None,:],-1e4).softmax(-1)@e
        diff=act-anchor[:,None]
        feature=torch.cat((act,diff,match,diff*match,diff*state[:,None],diff*m[:,None],
                           state[:,None].expand_as(act)),-1)
        z=self.adapter(feature).transpose(1,2)
        return z.scatter(2,base[:,None,None].expand(-1,2,1),0.).masked_fill(pad[:,None],-1e4)


def load_continuation(path,device):
    state=torch.load(path,map_location=device,weights_only=True)
    if state.get("architecture")=="anonymous-flow-v1":
        from fate_model import Ledger
        mdl=Ledger(state["width"],state["expert_width"]).to(device)
    elif state.get("architecture")=="matched-release-v1":
        from intervention_value import Release
        mdl=Release(state["width"]).to(device)
    else:mdl=Continuation(state["width"]).to(device)
    mdl.load_state_dict(state["state"])
    return mdl.eval(),state


class TimeBatch(Packed):
    def __init__(self,rows,device):
        self.history=torch.as_tensor(np.stack([h for (_,h) in rows]),device=device)
        super().__init__([r for r,_ in rows],device)
    def batch(self,ids):
        args,y=super().batch(ids)
        return (*args,self.history[torch.as_tensor(ids,device=y.device)]),y


def trajectory_rows(path,rng,*,causal=False):
    cfg=json.loads((path/"protocol.json").read_text())
    s=json.loads((path/"summary.json").read_text())
    assert cfg["extended"] and cfg["shared_search"] and cfg["split"]=="train"
    assert s["archive"]==sha(path/"actions.npy.gz") and s["returns"]==sha(path/"returns.npz")
    with np.load(path/"returns.npz",allow_pickle=False) as z:
        valid,ret,scores=(z[k] for k in ("valid","retain","score"))
    if not np.array_equal(valid,ret):raise ValueError("full sibling set required")
    with gzip.open(path/"actions.npy.gz","rb") as f:
        h,g,x,y,xe,ye=(np.load(f,allow_pickle=False) for _ in range(6))
    roots,b=valid.shape
    if (h.shape!=(s["saved_rows"],8) or not valid.flat[h[:,0]].all()
            or (h[:,5:8]<0).any() or (h[:,5:8]>=h[:,3:4]).any()
            or not (len(x)==len(xe)==h[:,2].sum() and len(y)==len(ye)==h[:,3].sum())):
        raise ValueError("invalid projected archive")
    off=h[:,2:4].cumsum(0)-h[:,2:4]
    order=np.argsort(h[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(h[:,0],minlength=roots*b).cumsum()]
    def stream(t):return order[cuts[t]:cuts[t+1]]
    # Replay the same deterministic memory update used at deployment.
    # A game key is only an address. Supervision, winner and branch identity
    # never enter the history, even for later actions.
    pos=off[:,1]
    def projected(i):return np.concatenate((y[i,:16],ye[i]),1).astype("f")
    selected=projected(pos+h[:,5]);ref=projected(pos+h[:,7])
    events=np.concatenate((g.astype("f"),selected,selected-ref),1)
    history=np.zeros((len(h),192),"f")
    stride=np.diff(cuts)
    if len(h):
        for t in range(int(stride.max())-1):
            ids=cuts[:-1][stride>t+1]+t
            prev=order[ids];nxt=order[ids+1]
            assert np.all(h[prev,1]==h[nxt,1]) and np.all(h[prev,4]<=h[nxt,4])
            history[nxt,:96]=events[prev]
            history[nxt,96:]=.84*history[prev,96:]+.16*events[prev]
    def fetch(k,other=False):
        i,j=off[k];u,v=i+h[k,2],j+h[k,3]
        a=int(h[k,7]);pick=a if other else int(h[k,5])
        return (g[k].copy(),np.concatenate((x[i:u],xe[i:u]),1),
                      np.concatenate((y[j:v],ye[j:v]),1),a,pick)
    rows=[];stats=collections.Counter();cal=[]
    # Isolate independent train-grid families for a veto threshold. No
    # unassisted or assisted evaluation game is consulted. One split per root.
    calib=(rng.permutation(roots)%8)==0
    for r in range(roots):
        baseline=stream(r*b)
        if not valid[r,0] or not len(baseline):continue
        if np.any(h[baseline,5]!=h[baseline,6]):raise ValueError("reference edits")
        def add(i,k,w=1.):
            if not w>0:return
            rec=((fetch(i),k,w),history[i].copy())
            if calib[r]:
                if k==0 or (causal and k in (-1,-2,1,3,4)):cal.append(rec)
            else:rows.append(rec)
        if causal and calib[r]:
            # Estimate the admission rate on EVERY natural unmodified menu,
            # including lost games and solver-dependent late states. Do not
            # average a large menu or an opening with many siblings twice.
            for i in baseline:add(i,4)
        if scores[r,0]==1 and not causal:
            eligible=baseline[h[baseline,5]==h[baseline,7]]
            for i in rng.choice(eligible,min(len(eligible),14),replace=False):
                add(i,0)
        contenders={};conversions={}
        for arm in np.flatnonzero(valid[r]):
            seq=stream(r*b+arm)
            if not len(seq):continue
            # The search-edited actions below are not implicitly retained as
            # reference labels. The end of a winning sequence is trainable
            # even when another policy also won through a different finish.
            if scores[r,arm]==1:
                guided=seq[(h[seq,5]==h[seq,6]) & (h[seq,7]!=h[seq,6]) &
                           (h[seq,4]==h[seq[-1],4])]
                if len(guided):
                    for k in guided:
                        key=(h[k,4],h[k,5],h[k,7],g[k].tobytes(),history[k].tobytes())
                        conversions.setdefault(key,k)
            if arm==0:continue
            dif=np.flatnonzero(h[seq,5]!=h[seq,6])
            if not len(dif):
                if scores[r,arm]!=scores[r,0]:raise ValueError("identical decisions, altered score")
                continue
            t=int(dif[0]);k=seq[t]
            if (t>=len(baseline) or not np.array_equal(h[baseline[:t],5],h[seq[:t],5])
                    or not np.array_equal(h[baseline[t],1:5],h[k,1:5])
                    or not np.array_equal(history[baseline[t]],history[k])):
                raise ValueError("prefix mismatch")
            lhs,rhs=fetch(baseline[t]),fetch(k)
            if lhs[3]!=rhs[3] or not all(np.array_equal(a,b) for a,b in zip(lhs[:3],rhs[:3])):
                raise ValueError("not a matched decision")
            vote=float(np.sign(scores[r,arm]-scores[r,0]))
            event=contenders.setdefault((t,h[k,5]),[k,[],[]])
            # A one-step intervention has an isolated effect; the same first
            # action in a sustained option is weaker evidence about that step.
            event[1].append((vote,2. if len(dif)==1 else 1.) if causal else vote)
            if vote>0:event[2].append(seq[dif[1:]])
        if not calib[r]:stats["terminal_roots"]+=int(bool(conversions))
        for i in conversions.values():add(i,3,1/len(conversions))
        if causal:
            for k,v,seqs in contenders.values():
                vote,wt=zip(*v)
                v[:]=[float(np.average(vote,weights=wt))]
            if not calib[r]:
                used={t for (t,_),(_,vote,_) in contenders.items() if vote[0]>0}
                eligible=[i for t,i in enumerate(baseline) if t not in used and h[i,5]==h[i,7]]
                for i in rng.choice(eligible,min(len(eligible),18),replace=False):add(i,0)
                # Follow the policy into its own (non-reference) states. A
                # tactical edit can only be a positive when independently
                # present in a verified winning terminal suffix above.
                for arm in np.flatnonzero(valid[r])[1:]:
                    seq=stream(r*b+arm)
                    changed=seq[h[seq,5]!=h[seq,6]]
                    if len(changed)==0:continue
                    z=int(np.flatnonzero(seq==changed[0])[0])
                    tail=seq[z+1:]
                    remain=tail[h[tail,5]==h[tail,7]]
                    for i in rng.choice(remain,min(2,len(remain)),replace=False):add(i,0,.5)
        pos=sum(sum(v)>0 for _,v,_ in contenders.values())
        neg=sum(sum(v)<0 for _,v,_ in contenders.values())
        for k,v,seqs in contenders.values():
            d=sum(v)/len(v)
            if d>0:
                add(k,1,d/pos)
                for seq in seqs:
                    for i in seq:
                        if h[i,5]!=h[i,7]:add(i,2,d/(pos*len(seqs)*len(seq)))
            elif d<0:add(k,-1,-d/neg)
            else:add(k,-2)
    stats["calibration_controls"]=len(cal)
    for (obs,kind,weight),_ in rows:stats[str(kind)]+=1
    return rows,cal,dict(stats),cfg


def calibrate(net,controls,device,alpha):
    buf=TimeBatch(controls,device)
    order=np.argsort(buf.counts[:,1])
    vals=[]
    with torch.no_grad():
        net.eval()
        for p in range(0,len(order),64):
            args,_=buf.batch(order[p:p+64]);z=net(*args)
            z=z.scatter(2,args[-2][:,None,None].expand(-1,2,1),-1e4)
            vals.append(z.amax(-1).cpu().numpy())
    v=np.concatenate(vals)
    if len(v)<128:raise ValueError("calibration support")
    threshold=np.maximum(0,np.quantile(v,[1-alpha],axis=0,method="higher")[0]).astype('f')
    return dict(threshold=threshold.tolist(),acts=len(v),
                per_head=(v>threshold[None]).mean(0).tolist(),any_edit=float((v>threshold[None]).any(1).mean()))


def train(c):
    torch.set_num_threads(1)
    torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    out=c.out;out.mkdir()
    samples=[];controls=[];receipts=[];reference=None
    for path in c.sources:
        rows,cal,stats,cfg=trajectory_rows(path,rng)
        if reference and reference!=cfg["actor"]:raise ValueError("reference mixture")
        reference=cfg["actor"]
        receipts.append(dict(folder=path.name,sha=sha(path/"summary.json"),**stats))
        samples+=rows;controls+=cal;print("read",path.name,stats,flush=True)
        del rows,cal
    if len({v["sha"] for v in receipts})!=len(receipts):raise ValueError("duplicate archive")
    buf=TimeBatch(samples,"cuda");del samples
    net=Continuation(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=c.lr,weight_decay=.012)
    progress=[]
    for step in range(c.steps):
        # Stratify evidence types, not cards or hand-crafted actions.
        n=c.batch;ids=np.concatenate([buf.draw(rng,k,n*m) for k,m in [(1,1),(2,1),(3,2),(-1,1),(-2,1),(0,4)]])
        args,chosen=buf.batch(ids)
        base=args[-2]
        if len(ids)*args[2].shape[1]>50000:
            def block(p):
                sub,_=buf.batch(p)
                return F.pad(net(*sub),(0,args[2].shape[1]-sub[2].shape[1]),value=-1e4)
            scores=torch.cat([block(p) for p in np.split(ids,10)])
        else:scores=net(*args)
        strategy,execution=scores.unbind(1)
        one=strategy.gather(1,chosen[:,None]).squeeze(1)
        # Between-plan choices and tactical conversions have different rates.
        # A held-back train partition sets the false departure budget per head.
        plan=(F.softplus(-one[:n]).mean()+.7*F.cross_entropy(strategy[:n],chosen[:n])+
              .55*F.cross_entropy(strategy[n:2*n],chosen[n:2*n])+
              F.softplus(one[4*n:5*n]).mean()+1.3*F.cross_entropy(strategy[5*n:],base[5*n:]))
        conversion=(F.cross_entropy(execution[2*n:4*n],chosen[2*n:4*n])+
                    F.cross_entropy(execution[4*n:],base[4*n:]))
        loss=plan+1.25*conversion
        if not torch.isfinite(loss):raise ValueError("nonfinite")
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if step%100==0 or step+1==c.steps:
            r={"step":step+1,"comparison":float(plan.detach()),"execution":float(conversion.detach())}
            progress.append(r);print("FIT",r,flush=True)
            save(c.job/"public.json",dict(phase="train",generation=2,roots=step+1,requested=c.steps,steps=step+1))
    calibration=calibrate(net,controls,"cuda",c.alpha)
    meta=dict(architecture="causal-continuation-1",width=c.width,seed=c.seed,steps=c.steps,
              base_lr=c.lr,batch=c.batch,calibration=calibration,reference=reference,receipts=receipts,
              script=sha(__file__),objective="matched root vote + realized winning terminal suffix; outcome only",
              scope="training-game visible snapshots and actions only")
    path=out/"options.pt"
    torch.save(dict(meta,state=net.state_dict(),optimizer=opt.state_dict()),path)
    save(out/"manifest.json",dict(meta,model=sha(path),progress=progress))
    print("SAVED",sha(path),calibration,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=2,roots=c.steps,requested=c.steps,steps=c.steps))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--job",type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--width",type=int,default=96)
    p.add_argument("--steps",type=int,default=700)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--batch",type=int,default=16)
    p.add_argument("--lr",type=float,default=.0008)
    p.add_argument("--alpha",type=float,default=.02)
    train(p.parse_args())
