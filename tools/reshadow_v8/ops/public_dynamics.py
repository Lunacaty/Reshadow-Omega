"""R85: a dense, anonymous public decision-dynamics model.

Infer the effects of an engine operation from *observed successors*, not
the opinion of a policy teacher. The target is the next meaningful public
observation available to this seat and the set of operations it can then
take. A repeated prefix is one example up to its fork. Two outcomes are
contrasted only if the visible scene and all legal choices were identical.
The same model has a scene-only readout so the added information supplied
by an action can actually be measured.
"""
from pathlib import Path
import argparse,copy,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from public_futures import block,encode_act,encode_state,sha,save,CAPSULE,read

REV="public-dynamics-85"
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
    # Index the physical continuation. Close censoring distinct from
    # same-turn / next-turn progression. Never read concealed game state.
    after=np.zeros(len(h),np.int32);after[order[:-1]]=order[1:]
    exists=rank+1<size[lane]
    if ((lane!=lane[after])&exists).any() or ((turn>turn[after])&exists).any():
        raise ValueError("misordered continuation")
    kind=np.where(exists,np.minimum(2,turn[after]-turn),4-outcome[lane])
    ex=count.cumsum()-count;ay=width.cumsum()-width
    elig=keep[lane//2]
    changed=np.flatnonzero(elig&~ref[lane]&(m!=anchor))
    _,first=np.unique(lane[changed],return_index=True)
    i=changed[first];k=order[start[lane[i]^1]+rank[i]]
    if not (np.array_equal(lane[k],lane[i]^1) and np.array_equal(g[i],g[k]) and
            np.array_equal(h[i,1:5],h[k,1:5]) and np.array_equal(m[k],anchor[i])):
        raise ValueError("causal fork mismatch")
    for a,length,offset in ((x,count,ex),(xe,count,ex),(y,width,ay),(ye,width,ay)):
        left=np.repeat(i,length[i]);right=np.repeat(k,length[k])
        pos=np.arange(len(left))-np.repeat(length[i].cumsum()-length[i],length[i])
        if not np.array_equal(a[offset[left]+pos],a[offset[right]+pos]):
            raise ValueError("unmatched legal observation")
    first_step=np.full(n,len(h),int);first_step[lane[i]]=rank[i]
    rows=np.flatnonzero(elig&(ref[lane]|(rank>=first_step[lane])))
    # At a shared prefix keep the reference copy only. This next
    # observation still precedes the first divergent action.
    mapping=np.full(len(h),-1,dtype=np.int32);mapping[rows]=np.arange(len(rows))
    nxt=mapping[after[rows]]
    if (exists[rows]&(nxt<0)).any():raise ValueError("broken tape")
    nxt=np.where(exists[rows],nxt,-1)
    fork=mapping[np.stack((k,i),1)]
    if np.any(fork<0):raise ValueError("fork lost")
    # Encoding the next menu is a training target, NOT a current input.
    scenes=[];menus=[]
    for j in range(0,len(rows),2048):
        r=rows[j:j+2048]
        col=np.arange(count[r].max())[None,:]
        valid=col<count[r,None];num=(ex[r,None]+col)*valid
        obj=np.concatenate((x[num],xe[num]),-1)
        scenes.append(encode_state(torch.from_numpy(g[r]).float(),torch.from_numpy(obj).float(),
                                  torch.from_numpy(~valid)).half().numpy())
        ids=np.repeat(ay[r],width[r])+np.arange(width[r].sum())-np.repeat(width[r].cumsum()-width[r],width[r])
        choices=encode_act(torch.from_numpy(np.concatenate((y[ids],ye[ids]),1))).float().numpy()
        # The average and envelope form a permutation-invariant signature
        # of the anonymous legal set; no answer is specified by this target.
        offsets=width[r].cumsum()-width[r]
        mean=np.add.reduceat(choices,offsets,axis=0)/width[r,None]
        top=np.maximum.reduceat(choices,offsets,axis=0)
        menus.append(np.column_stack((mean,top,np.log1p(width[r]))).astype('f2'))
    xx=ay[rows]+m[rows]
    op=encode_act(torch.from_numpy(np.concatenate((y[xx],ye[xx]),1))).numpy()
    info=dict(generation=gen,seed=d["seed"],bank=d["bank"],adapter=d["adapter"],trajectory=s["teacher"]["file"],
        roots=int(keep.sum()),observations=len(rows),immediate=int((kind[rows]==0).sum()),
        future_turn=int(np.isin(kind[rows],[1,2]).sum()),forks=len(i),paired=int((outcome[lane[i]]!=outcome[lane[k]]).sum()))
    return info,dict(scene=np.concatenate(scenes),menu=np.concatenate(menus),action=op,next=nxt,
        kind=kind[rows].astype("i4"),result=outcome[lane[rows]],fork=fork,phase=np.full(len(rows),gen,dtype="i4"))

class Corpus:
    def __init__(self,src):
        offset=0;data=[];self.info=[]
        for g in range(2,21):
            a,z=stream(src/f"g{g:03d}_collect_1",g)
            print("OBSERVATIONS",g,a["observations"],a["forks"],flush=True)
            self.info.append(a)
            z["fork"]+=offset
            z["next"][z["next"]>=0]+=offset
            offset+=a["observations"];data.append(z)
        if (len(set(r["bank"] for r in self.info))!=1 or len(set(r["adapter"] for r in self.info))!=1
            or len(set(r["seed"] for r in self.info))!=len(data)):
            raise ValueError("mixed teacher episodes")
        arrays={k:np.concatenate([s[k] for s in data]) for k in data[0]}
        if not all(np.isfinite(v).all() for v in arrays.values()):raise ValueError("nonfinite")
        self.phase=arrays["phase"];self.fork=arrays["fork"]
        self.x={k:torch.from_numpy(v).cuda() for k,v in arrays.items()}
    def batch(self,ids):
        z=self.x
        i=torch.as_tensor(ids,device="cuda",dtype=torch.long)
        j=z["next"][i].long()
        s=z["scene"][i].float();a=z["action"][i].float()
        live=j>=0
        delta=(z["scene"][j.clamp_min(0)].float()-s)
        options=(z["menu"][j.clamp_min(0)].float()-z["menu"][i].float())
        return s,a,torch.cat((delta,options),1)*live[:,None],z["kind"][i].long(),z["result"][i].float(),live

class Consequences(nn.Module):
    def __init__(self,d=160):
        super().__init__();self.width=d
        self.scene=block(222,256,d,.04);self.op=block(190,160,d,.04)
        self.blend=block(3*d,256,d,.05)
        self.shift=block(2*d,256,d,.04)
        self.balance=nn.Linear(d,603);self.move=nn.Linear(d,603)
        self.event=nn.Linear(d,6);self.after=nn.Linear(d,6)
        self.value=block(2*d,96,3)
        self.compare=block(4*d,144,1,.05)
        self.dead=block(3*d,112,1,.05)
        self.register_buffer("scale",torch.ones(603))
    def encode(self,s,a):
        state=self.scene(s);operation=self.op(a)
        joint=self.blend(torch.cat((state,operation,state*operation),-1))
        h=self.shift(torch.cat((joint,state),-1))
        return state,h
    def forward(self,s,a):
        u,v=self.encode(s,a)
        no=self.balance(u);prior=self.event(u)
        # Blocking gradient through the scene-only readout here means it
        # must make an honest action-blind prediction of its own.
        full=no.detach()+self.move(v);stage=prior.detach()+self.after(v)
        val=self.value(torch.cat((u,v),-1))
        return no,prior,full,stage,val,u,v
    def relative(self,left,right,state):
        def rank(x,y):return self.compare(torch.cat((state,x,y,x*y),-1)).squeeze(-1)
        gain=rank(right,left)-rank(left,right)
        tie=self.dead(torch.cat((state,left+right,(left-right).abs()),-1)).squeeze(-1)
        return torch.stack((-gain,tie,gain),-1)

def joint_loss(net,stream,index,npair):
    s,a,m,e,r,live=stream.batch(index)
    mean,phase,future,stage,out,u,v=net(s,a)
    y=(m/net.scale).clamp(-10,10)
    portion=len(index)-2*npair
    x=F.smooth_l1_loss(mean,y,beta=.5)+F.smooth_l1_loss(future,y,beta=.5)
    # The comparison of two physically executed actions is a paired
    # target. An untried alternative is not scored as a loss.
    b=v[portion::2];c=v[portion+1::2];ctx=u[portion::2]
    odds=net.relative(b,c,ctx)
    swing=(r[portion+1::2]-r[portion::2])*.5
    label=torch.stack(((-swing).relu(),1-swing.abs(),swing.relu()),1)
    judge=F.cross_entropy(odds,label)
    physical=F.smooth_l1_loss(future[portion+1::2]-future[portion::2],
              y[portion+1::2]-y[portion::2],beta=.5)
    value=F.cross_entropy(out,(r+1).long())
    return 2.4*x+1.35*physical+.35*F.cross_entropy(phase,e)+.5*F.cross_entropy(stage,e)+.25*value+.48*judge

@torch.inference_mode()
def audit(net,stream,pairs):
    net.eval()
    report=[]
    for j in range(0,len(pairs),256):
        ids=pairs[j:j+256].ravel()
        s,a,m,e,r,live=stream.batch(ids)
        mean,phase,future,stage,val,u,v=net(s,a)
        if not torch.equal(s[::2],s[1::2]):raise ValueError("unpaired decision")
        y=(m/net.scale).clamp(-10,10)
        lin=lambda q: (q-y).abs().mean(1)
        ce=lambda q:F.cross_entropy(q,e,reduction="none")
        no,yes=lin(mean),lin(future)
        diff=y[1::2]-y[::2];pred=future[1::2]-future[::2]
        predmatch=(diff*pred).sum(1)
        raw=net.relative(v[::2],v[1::2],u[::2]).softmax(1)
        gain=r[1::2]-r[::2]
        report.append(torch.stack((no[::2]+no[1::2],yes[::2]+yes[1::2],ce(phase)[::2]+ce(phase)[1::2],
            ce(stage)[::2]+ce(stage)[1::2],diff.abs().sum(1),predmatch,gain,(raw[:,2]-raw[:,0])*gain,
            ((~live)[::2]|(~live)[1::2]).float()),1).cpu().numpy())
    z=np.concatenate(report)
    if not np.isfinite(z).all():raise ValueError("divergent model")
    did=z[:,4]>1e-4;terminal=z[:,6]!=0;ongoing=did&(z[:,8]==0)
    def hits(on,k):
        return dict(n=int(on.sum()),right=int((on&(z[:,k]>0)).sum()),
            tied=int((on&(z[:,k]==0)).sum()),wrong=int((on&(z[:,k]<0)).sum()))
    return dict(pairs=len(z),baseline_mae=float(z[:,0].mean()*.5),effect_mae=float(z[:,1].mean()*.5),
      stage_null=float(z[:,2].mean()*.5),stage_loss=float(z[:,3].mean()*.5),
      changes=hits(did,5),visible_continuation=hits(ongoing,5),terminal=hits(terminal,7))

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    def beat(step,phase="train"):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=step,requested=c.steps,
                                       steps=step,workers=1))
    beat(0)
    d=Corpus(c.root)
    base=np.flatnonzero(d.phase<=16)
    gen=d.phase[d.fork[:,0]]
    train=d.fork[gen<=16];dev=d.fork[(gen==17)|(gen==18)];held=d.fork[gen>=19]
    if len(base)<100000 or min(len(dev),len(held))<150:raise ValueError("missing broad training support")
    net=Consequences().cuda()
    index=rng.choice(base,20000,replace=False)
    with torch.no_grad():
        delta=d.batch(index)[2]
        # Fit scales before test generations, not on their summaries.
        net.scale.copy_(delta.square().mean(0).sqrt().clamp_min(.065))
    optimizer=torch.optim.AdamW(net.parameters(),lr=.0014,weight_decay=.025)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,c.steps,eta_min=.00013)
    history=[];best=None;state=None
    for step in range(1,c.steps+1):
        net.train()
        ordinary=rng.choice(base,384)
        pairs=train[rng.integers(len(train),size=64)]
        loss=joint_loss(net,d,np.r_[ordinary,pairs.ravel()],len(pairs))
        optimizer.zero_grad(set_to_none=True)
        loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.5,error_if_nonfinite=True)
        optimizer.step();sched.step()
        if step%100==0:beat(step)
        if step%400==0 or step==c.steps:
            q=audit(net,d,dev)
            criterion=q["effect_mae"]+.12*q["stage_loss"]
            history.append([step,q])
            print("TUNE",step,q,flush=True)
            if best is None or criterion<best:
                state=copy.deepcopy(dict(step=step,state=net.state_dict(),optimizer=optimizer.state_dict(),
                      scheduler=sched.state_dict(),cpu=torch.get_rng_state(),cuda=torch.cuda.get_rng_state(),
                      rng=rng.bit_generator.state))
                best=criterion
    net.load_state_dict(state["state"])
    test=audit(net,d,held)
    q=test["visible_continuation"];v=test["terminal"]
    dynamics=bool(q["right"]>.7*q["n"] and test["effect_mae"]<.94*test["baseline_mae"] and
             test["stage_loss"]<test["stage_null"])
    rank=bool(dynamics and v["right"]-v["wrong"]>1.96*np.sqrt(v["n"]))
    meta=dict(version=REV,observations=d.info,seed=c.seed,driver=sha(__file__),bank=d.info[0]["bank"],
        width=net.width,representation=dynamics,outcome_order=rank,trial=False)
    dst=c.out/"transitions.pt"
    torch.save(dict(**meta,step=state["step"],state=state["state"]),dst)
    torch.save(dict(**meta,**state),c.out/"restart.pt")
    save(c.out/"summary.json",dict(**meta,train=len(base),paired_training=len(train),sha=sha(dst),
         restart=sha(c.out/"restart.pt"),steps=c.steps,selected=state["step"],history=history,held=test,
         scope="next public decision; compare branch execution, not current game strength"))
    print("SEALED",state["step"],dynamics,rank,test,flush=True);beat(c.steps,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","root"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","steps","generation"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
