"""Learn complete histories, not a shuffled bag of winning actions."""
from pathlib import Path
import argparse,copy,json,math
import numpy as np
import torch
import torch.nn.functional as F
from wave import sha,save
from neural_program import Program,REV

def read(p):return json.loads(p.read_bytes())

class Episodes:
    def __init__(self,p):
        s=read(p/"summary.json");d=read(p/"protocol.json")
        cfg=read(p/"arena/design.json")
        if (not s["trial"] or s["unknown"] or s["unchanged_mismatch"] or s["mulligan_difference"]
            or s["complete"]!=d["count"] or d["split"]!="train" or "recovered" in s
            or d["version"]!="paired-neural-transfer-75" or not cfg["neural_transfer"]
            or not cfg["training_critic"] or s["lesson"]["hash"]!=sha(p/"lesson.npz")
            or d["assignment"]!=sha(p/"assignment.json") or s["receipt"]!=sha(p/"arena/games.jsonl")):
            raise ValueError("unapproved training set")
        self.meta=dict(source=sha(p/"summary.json"),data=s["lesson"]["hash"],bank=d["bank"],
                       actor=d["actor"],finish=d["finish"],games=s["complete"],teacher=d["driver"])
        owner=np.array(read(p/"assignment.json")["active"])
        with np.load(p/"lesson.npz",allow_pickle=False) as f:
            h,ctx,x,y,lp,val,gain=[f[k] for k in ("h","ctx","x","y","logp","score","net")]
        number,turn,position,ec,ac,pilot,choice,role=h[:,:8].T
        if (ctx.shape!=(len(h),210) or len(x)!=ec.sum() or lp.shape!=(len(y),) or len(y)!=ac.sum() or
            not np.array_equal(number,owner[number//2]) or not np.array_equal(val[:,0]-val[:,1],gain)
            or np.any((ec<1)|(ac<2)|(pilot>=ac)|(choice>=ac)) or s["lesson"]["controls"]<=0):
            raise ValueError("wrong observation role")
        order=np.lexsort((position,number));where=number[order]//2
        sizes=np.bincount(where,minlength=len(owner))
        starts=sizes.cumsum()-sizes
        if not np.array_equal(position[order],np.arange(len(h))-np.repeat(starts,sizes)):
            raise ValueError("decisions are not consecutive")
        self.groups=[order[a:a+n] for a,n in zip(starts,sizes)]
        self.sizes=sizes;self.live=np.flatnonzero(sizes)
        self.max_action=np.array([max(ac[z],default=0) for z in self.groups])
        self.owner=owner;self.gain=gain;self.h=h
        idx=number//2
        order_next=np.arange(len(h))
        order_next[order[:-1]]=order[1:]
        beyond=(number[order_next]==number)&(position[order_next]>position)
        nxt=np.where(beyond,order_next,np.arange(len(h)))
        changed=pilot!=choice
        first=np.full(len(owner),-1,dtype='i4')
        changed_order=order[changed[order]]
        changed_groups=idx[changed_order]
        none=first.copy();none.fill(np.iinfo(np.int32).max)
        np.minimum.at(none,changed_groups,position[changed_order])
        first[none<np.iinfo(np.int32).max]=none[none<np.iinfo(np.int32).max]
        # No claim of independent causal credit for later actions. A
        # first miss is a policy contrast; the remaining successful suffix
        # is one coherent demonstration, including the steps matching base.
        start=position==first[idx]
        moved=position>first[idx]
        actual_win=val[idx,0]==1
        decisive=(gain[idx]>0)&actual_win
        finish=((role==1)|(role==2))&actual_win
        prepare=(role==3)&decisive
        useful=(finish|prepare)&(gain[idx]>=0)
        stage=np.where(prepare,1,np.where(finish,2,0))
        switch=np.where(changed&useful,stage,0)
        gate_weight=np.where(changed&useful,np.where(decisive,12.,5.),1.)
        gate_weight=np.where(start&(gain[idx]<0),4.,gate_weight)
        # Soft anchors at every action. No penalty for following a lower
        # trajectory past a previously rejected branch: that suffix was
        # never reached by the comparator.
        gate_weight=np.where(moved&(gain[idx]<0),0.,gate_weight)
        policy_weight=np.where(useful,np.where(decisive,2.,1.)*np.where(changed,1.,.35),0.)
        future=np.where(~beyond,0,1+stage[nxt])
        self.starts=first;self.stage=stage;self.switch=switch;self.early=turn<=4
        self.meta["rows"]=len(h)
        self.meta["first_changed"]=int(start.sum())
        self.meta["target_counts"]=np.bincount(switch,minlength=3).tolist()
        self.meta["first_positive"]=int((start&decisive).sum())
        self.ac=ac;self.ec=ec
        def gpu(a):return torch.from_numpy(np.ascontiguousarray(a)).cuda()
        self.e=gpu(x);self.a=gpu(y);self.lp=gpu(lp)
        self.st=gpu(ctx)
        self.e0,self.a0,self.ne,self.na,self.base,self.play,self.stage_gpu,self.turn_label,self.next_row,self.switch_gpu=[
           gpu(z).long() for z in (ec.cumsum()-ec,ac.cumsum()-ac,ec,ac,pilot,choice,stage,future,nxt,switch)]
        self.gate=gpu(gate_weight.astype('f'))
        self.act=gpu(policy_weight.astype('f'))

    def batch(self,groups):
        q=np.concatenate([self.groups[j] for j in groups])
        lengths=self.sizes[groups]
        horizon=int(lengths.max())
        r=torch.as_tensor(q.copy(),device="cuda",dtype=torch.long)
        row=torch.as_tensor(np.repeat(np.arange(len(groups)),lengths),device="cuda")
        tick=torch.as_tensor(self.h[q,2],device="cuda",dtype=torch.long)
        e=torch.arange(int(self.ec[q].max()),device="cuda")[None]
        a=torch.arange(int(self.ac[q].max()),device="cuda")[None]
        ep=e>=self.ne[r,None];pad=a>=self.na[r,None]
        ei=(self.e0[r,None]+e).masked_fill(ep,0)
        ai=(self.a0[r,None]+a).masked_fill(pad,0)
        inputs=(self.st[r].float(),self.e[ei].float().masked_fill(ep[...,None],0.),
                self.a[ai].float().masked_fill(pad[...,None],0.),ep,pad,self.base[r],
                self.lp[ai].float().masked_fill(pad,-80.))
        args=(inputs,self.play[r],row,tick,len(groups),horizon)
        return q,r,args

def objective(model,data,groups):
    keys,r,args=data.batch(groups)
    gate,choice,link,next_public,next_action=model.learn_sequence(*args)
    def average(loss,w):return (loss*w).sum()/w.sum().clamp_min(1.)
    next_id=data.next_row[r]
    rows=torch.arange(len(r),device=r.device)
    g=average(F.cross_entropy(gate,data.switch_gpu[r],reduction='none'),data.gate[r])
    b=choice[rows,:,(data.stage_gpu[r]-1).clamp_min(0)]
    imitation=average(F.cross_entropy(b,data.play[r],reduction='none'),data.act[r])
    remain=F.cross_entropy(link,data.turn_label[r])
    w=(next_id!=r).float()
    obs=average(F.smooth_l1_loss(next_public,data.st[next_id,:15].float(),beta=.12,reduction='none').mean(1),w)
    subsequent=data.a[data.a0[next_id]+data.play[next_id]].float()
    sequence=average(F.smooth_l1_loss(next_action,model.clean(subsequent),beta=.10,reduction='none').mean(1),w)
    return g+imitation+.3*remain+.28*obs+.4*sequence

@torch.inference_mode()
def sequential_equivalence(model,ds,group):
    """The online path must read only the executed past, even after a wrong turn."""
    model.eval()
    q,r,args=ds.batch(np.asarray([group]))
    signals,play,rows,times,n,width=args
    a,b,*_=model.learn_sequence(*args)
    hidden=torch.zeros((1,model.width),device=r.device)
    gap=0.
    for t in range(len(q)):
        here=tuple(x[t:t+1] for x in signals)
        state,menu,base=model.encode(*here)
        g,l,_=model.evaluate(state,menu,base,hidden,here[4])
        gap=max(gap,float((a[t]-g[0]).abs().max()),float((b[t]-l[0]).abs().max()))
        token=model.trace(state,menu,base,play[t:t+1])
        _,next_state=model.memory(token[:,None],hidden[None])
        hidden=next_state[0]
    if not np.isfinite(gap) or gap>.003:raise ValueError("history contamination or online disagreement")
    return gap

@torch.inference_mode()
def readout(model,d,ids,cuts=None):
    model.eval()
    raw=[]
    for off in range(0,len(ids),12):
        q,r,args=d.batch(ids[off:off+12])
        g,p,*_=model.learn_sequence(*args)
        action,score,cause=model.select(g,p,d.base[r])
        raw.append(np.column_stack((q,action.cpu().numpy(),score.cpu().numpy(),cause.cpu().numpy())))
    table=np.concatenate(raw,0)
    q=table[:,0].astype('i4');j=d.h[q,0]//2;tick=d.h[q,2]
    desirable=d.switch[q]>0;correct=table[:,1]==d.h[q,6]
    prefix=(d.starts[j]<0)|(tick<=d.starts[j])
    results=[]
    for cut in (cuts or [.04,.07,.10,.15,.2,.25,.3,.4,.5,.6,.7]):
        take=(table[:,2]>=cut)&prefix
        v=np.flatnonzero(take)
        v=v[np.r_[True,j[v[1:]]!=j[v[:-1]]]] if len(v) else v
        right=desirable[v]&correct[v]
        good=right&(d.gain[j[v]]>0)
        false=~right
        # Prefix-only utility for dev selection. Not counted as game strength.
        merged=float(good.sum()+.08*right.sum()-.22*false.sum())
        results.append(dict(cut=float(cut),proposed=len(v),first_correct=int(right.sum()),
                 recovered=int(good.sum()),unverified=int(false.sum()),merit=merged,
                 earlier=int(((d.h[q[v],1]<=4)&good).sum()),prep=int(((d.switch[q[v]]==1)&good).sum()),
                 wins_available=int((d.gain[ids]>0).sum()),groups=len(ids),
                 coached_steps=int((desirable&correct&(table[:,2]>=cut)).sum())))
    return results

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    rnd=np.random.default_rng(c.seed)
    c.out.mkdir()
    ds=Episodes(c.source)
    print("INPUT",ds.meta,flush=True)
    cm=Program(c.width).cuda()
    if c.warm:
        prior=read(c.warm/"summary.json")
        packed=torch.load(c.warm/"warm.pt",map_location="cpu",weights_only=True)
        if (prior["sha"]!=sha(c.warm/"warm.pt") or prior["version"]!=REV or
            prior["stage"]!="public-fragments" or prior["width"]!=c.width or
            packed["implementation"]!=sha(Path(__file__).with_name("neural_program.py")) or
            any(z[k]!=ds.meta[k] for z in packed["source"] for k in ("bank","actor","finish"))):
            raise ValueError("incompatible warm start")
        cm.load_state_dict(packed["state"])
        ds.meta["initial"]=prior["sha"]
    s=rnd.permutation(len(ds.sizes))%8
    train=ds.live[s[ds.live]<6];tune=ds.live[s[ds.live]==6];held=ds.live[s[ds.live]==7]
    if not len(tune) or not len(held):raise ValueError("empty split")
    # Determine the deployable parity from training data, before selection.
    parity=sequential_equivalence(cm,ds,train[np.argmax(ds.sizes[train])])
    with torch.no_grad():
        print("PARITY",parity,flush=True)
    groups=train[np.argsort(ds.max_action[train],kind='stable')]
    buckets=np.array_split(groups,max(1,len(groups)//96))
    opt=torch.optim.AdamW(cm.parameters(),lr=.00125,weight_decay=.015)
    best=-1e9;choice=None;curve=[];savepoint=None
    def pulse(step,phase):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=step,
                requested=c.steps,steps=step,workers=1))
    pulse(0,"train")
    for step in range(1,c.steps+1):
        k=int(rnd.integers(len(buckets)));batch=buckets[k]
        # Preserve complete games. Time and activation order are not re-sampled.
        n=max(3,min(22,7200//max(1,int(ds.max_action[batch].max()))))
        if ds.max_action[batch].max()>90:n=6
        w=1+1.6*(ds.gain[batch]>0)
        roots=rnd.choice(batch,n,replace=False,p=w/w.sum())
        cm.train()
        value=objective(cm,ds,roots)
        opt.zero_grad(set_to_none=True)
        value.backward();torch.nn.utils.clip_grad_norm_(cm.parameters(),1.5,error_if_nonfinite=True);opt.step()
        if step%50==0:pulse(step,"train")
        if step%100==0 or step==c.steps:
            metrics=readout(cm,ds,tune)
            pick=max(metrics,key=lambda m:(m["merit"],m["first_correct"],m["cut"]))
            print("DEV",step,round(float(value),5),pick,flush=True)
            curve.append((step,pick))
            if pick["merit"]>best:
                best=pick["merit"];choice=pick
                savepoint=copy.deepcopy(dict(step=step,state=cm.state_dict(),optimizer=opt.state_dict(),
                    random=rnd.bit_generator.state,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state()))
    cm.load_state_dict(savepoint["state"])
    parity=max(parity,sequential_equivalence(cm,ds,train[np.argmax(ds.sizes[train])]))
    held_score=readout(cm,ds,held,[choice["cut"]])[0]
    trial=bool(held_score["recovered"]>0 and held_score["first_correct"]>0 and
               held_score["merit"]>0)
    check=dict(version=REV,width=c.width,state=cm.state_dict(),cut=choice["cut"],
        observations=ds.meta,selected=savepoint["step"],implementation=sha(Path(__file__).with_name("neural_program.py")))
    torch.save(check,c.out/"program.pt")
    torch.save(dict(**check,seed=c.seed,**{k:v for k,v in savepoint.items() if k!="state"}),c.out/"restart.pt")
    result=dict(version=REV,sha=sha(c.out/"program.pt"),restart=sha(c.out/"restart.pt"),
        source=ds.meta,parity=parity,chosen=choice,selected=savepoint["step"],updates=c.steps,
        train=len(train),tune=len(tune),held=held_score,trial=trial,history=curve,
        peak_memory=torch.cuda.max_memory_allocated(),purpose="matched-prefix imitation only")
    save(c.out/"summary.json",result)
    print("STUDENT",trial,choice,held_score,flush=True)
    pulse(c.steps,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--warm",type=Path)
    for k in ("source","job","out"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","generation","steps","width"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
