"""R77 / gather the prior student's actual mistakes, then train a new
causal program. Old training turns are replayed; old validation, blind
or optimizer labels are never recycled into the new training set.
"""
from pathlib import Path
import argparse,copy,json
import numpy as np
import torch
import torch.nn.functional as F
from wave import sha,save
from neural_program import Program,REV
from fit_neural_program import Episodes,read,sequential_equivalence,objective,readout

class Corrections(Episodes):
    def __init__(self,p,student):
        s=read(p/"summary.json");d=read(p/"protocol.json")
        cfg=read(p/"arena/design.json")
        if (not s["trial"] or s["unknown"] or s["unchanged_mismatch"] or s["mulligan_difference"]
            or s["complete"]!=d["count"] or d["split"]!="train" or "recovered" in s
            or d["version"]!="paired-onpolicy-correction-77" or d["student"]!=sha(student)
            or d["student_driver"]!=sha(Path(__file__).with_name("neural_program.py")) or not cfg["neural_transfer"]
            or not cfg["training_critic"] or s["lesson"]["hash"]!=sha(p/"lesson.npz")
            or d["assignment"]!=sha(p/"assignment.json") or s["receipt"]!=sha(p/"arena/games.jsonl")):
            raise ValueError("unapproved training set")
        self.meta=dict(source=sha(p/"summary.json"),data=s["lesson"]["hash"],bank=d["bank"],
                       actor=d["actor"],finish=d["finish"],games=s["complete"],teacher=d["driver"])
        owner=np.array(read(p/"assignment.json")["active"])
        with np.load(p/"lesson.npz",allow_pickle=False) as f:
            h,ctx,x,y,lp,val,gain=[f[k] for k in ("h","ctx","x","y","logp","score","net")]
        if h.shape[1]!=15:raise ValueError("wrong action capture")
        number,turn,position,ec,ac,pilot,choice,role=h[:,:8].T
        anchor,vote,source,mass=h[:,11:15].T
        if np.any((anchor<0)|(anchor>=ac)|(vote<0)|(vote>=ac)|((pilot!=anchor)&(vote!=pilot))):
            raise ValueError("student not the deployed policy")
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
        self.owner=owner;self.gain=gain;self.h=h;self.anchor=anchor;self.prior=pilot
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
        # A course correction may explicitly restore the original actor.
        # When the teacher loses to the student, the only same-prefix
        # counterexample is the first disagreement, never the unseen suffix.
        revert=(anchor==choice)&useful
        desired=(choice!=anchor)&useful
        switch=np.where(desired,stage,0)
        undo=start&(gain[idx]<0)
        switch=np.where(undo&(pilot!=anchor),source,np.where(undo,0,switch))
        label=np.where(undo,pilot,choice)
        fresh=start&decisive
        # An unchallenged student vote is not its own teacher. A soft
        # no-op penalty applies only where both nets already agree.
        gate_weight=np.where(pilot==anchor,.55,0.)
        gate_weight=np.where(useful,np.where(decisive,11.,4.)*np.where(desired|changed,1.,.3),gate_weight)
        gate_weight=np.where(fresh,18.,gate_weight)
        gate_weight=np.where(undo,10.,gate_weight)
        gate_weight=np.where(moved&(gain[idx]<0),0.,gate_weight)
        policy_weight=np.where(desired,np.where(decisive,2.,1.),0.)
        policy_weight=np.where(undo,np.where(pilot!=anchor,2.,0.),policy_weight)
        future=np.where(~beyond,0,1+stage[nxt])
        self.label=label
        self.meta["challenged"]=int(((pilot!=anchor)&changed).sum())
        self.meta["restores"]=int((revert&changed).sum())
        self.meta["early_positive"]=int((fresh&(turn<=4)).sum())
        self.meta["student_first"]=int((fresh&(pilot!=anchor)).sum())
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
           gpu(z).long() for z in (ec.cumsum()-ec,ac.cumsum()-ac,ec,ac,anchor,choice,switch,future,nxt,switch)]
        self.policy_target=gpu(label).long()
        self.gate=gpu(gate_weight.astype('f'))
        self.act=gpu(policy_weight.astype('f'))


def revised_objective(model,data,groups):
    keys,r,args=data.batch(groups)
    gate,choice,link,next_public,next_move=model.learn_sequence(*args)
    batch=torch.arange(len(r),device=r.device)
    b=choice[batch,:,(data.stage_gpu[r]-1).clamp_min(0)]
    def average(loss,w):return (loss*w).sum()/w.sum().clamp_min(1.)
    g=average(F.cross_entropy(gate,data.switch_gpu[r],reduction="none"),data.gate[r])
    a=average(F.cross_entropy(b,data.policy_target[r],reduction="none"),data.act[r])
    # Separate the score of an accepted change from the runner-up. A
    # proposal should beat a plausible legal alternative rather than
    # memorise a template or a particular card identifier.
    label=data.policy_target[r]
    alt=b.scatter(1,label[:,None],-1e4).amax(1)
    ranking=average(F.softplus((alt-b[batch,label])+.25),data.act[r])
    future=data.next_row[r]
    ok=(future!=r).float()
    predictive=average(F.smooth_l1_loss(next_public,data.st[future,:15].float(),beta=.12,reduction="none").mean(1),ok)
    subsequent=data.a[data.a0[future]+data.play[future]].float()
    order=average(F.smooth_l1_loss(next_move,model.clean(subsequent),beta=.10,reduction="none").mean(1),ok)
    return g+a+.45*ranking+.3*F.cross_entropy(link,data.turn_label[r])+.28*predictive+.4*order

@torch.inference_mode()
def proxy(model,d,ids,cuts):
    """First departure on a common prefix. Later on-policy actions cannot
    compensate for making the opening move under a different prefix."""
    model.eval();raw=[]
    for off in range(0,len(ids),12):
        q,r,args=d.batch(ids[off:off+12])
        g,p,*_=model.learn_sequence(*args)
        action,score,cause=model.select(g,p,d.base[r])
        raw.append(np.column_stack((q,action.cpu().numpy(),score.cpu().numpy(),cause.cpu().numpy())))
    table=np.concatenate(raw,0)
    q=table[:,0].astype("i4");j=d.h[q,0]//2
    tick=d.h[q,2];prefix=(d.starts[j]<0)|(tick<=d.starts[j])
    results=[]
    prior=d.prior[q]
    for cut in cuts:
        chosen=np.where(table[:,2]>=cut,table[:,1],d.anchor[q])
        v=np.flatnonzero((chosen!=prior)&prefix)
        v=v[np.r_[True,j[v[1:]]!=j[v[:-1]]]] if len(v) else v
        right=(chosen[v]==d.h[q[v],6])&(d.gain[j[v]]>=0)
        recover=right&(d.gain[j[v]]>0)
        cost=int((~right).sum())
        results.append(dict(cut=cut,proposed=len(v),verified=int(right.sum()),positive=int(recover.sum()),
             retract=int((recover&(chosen[v]==d.anchor[q[v]])).sum()),unknown=cost,
             preparation=int((recover&(d.h[q[v],7]==3)).sum()),groups=len(ids),
             merit=float(recover.sum()+.04*right.sum()-.22*cost)))
    return results

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    rnd=np.random.default_rng(c.seed)
    old=read(c.prior/"summary.json")
    teacher=Episodes(c.replay)
    dataset=Corrections(c.source,c.prior/"program.pt")
    snapshot=torch.load(c.prior/"program.pt",map_location="cpu",weights_only=True)
    if (old["version"]!=REV or old["sha"]!=sha(c.prior/"program.pt") or
        old["source"]["data"]!=teacher.meta["data"] or snapshot["implementation"]!=sha(Path(__file__).with_name("neural_program.py")) or
        any(dataset.meta[f]!=teacher.meta[f] for f in ("actor","finish","bank")) or
        read(c.replay/"protocol.json")["seed"]==read(c.source/"protocol.json")["seed"]):
        raise ValueError("different prior or overlap")
    # Recover the exact earlier train mask from its recorded seed.
    if old["restart"]!=sha(c.prior/"restart.pt"):raise ValueError("wrong restart file")
    replay_key=torch.load(c.prior/"restart.pt",map_location="cpu",weights_only=True)["seed"]
    mask=np.random.default_rng(replay_key).permutation(len(teacher.sizes))%8
    repeat=teacher.live[mask[teacher.live]<6]
    if len(repeat)!=old["train"]:raise ValueError("replay boundary")
    split=rnd.permutation(len(dataset.sizes))%8
    train=dataset.live[split[dataset.live]<6]
    tune=dataset.live[split[dataset.live]==6];hold=dataset.live[split[dataset.live]==7]
    if not len(tune) or not len(hold):raise ValueError("empty split")
    cm=Program(snapshot["width"]).cuda()
    cm.load_state_dict(snapshot["state"])
    model_meta=dataset.meta
    model_meta.update(prior=old["sha"],prior_input=teacher.meta["data"],replay=len(repeat))
    c.out.mkdir()
    print("SOURCE",model_meta,flush=True)
    def bins(data,ids):
        x=ids[np.argsort(data.max_action[ids],kind="stable")]
        return np.array_split(x,max(1,len(x)//96))
    pools=[bins(teacher,repeat),bins(dataset,train)]
    opt=torch.optim.AdamW(cm.parameters(),lr=.00052,weight_decay=.015)
    parity=sequential_equivalence(cm,dataset,train[np.argmax(dataset.sizes[train])])
    cuts=sorted(set([.04,.07,.10,.15,.20,.27,.36,.48,.55,.65,.72,.80,.89,.95,snapshot["cut"]]))
    def pulse(step,phase="train"):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=step,
                    requested=c.steps,steps=step,workers=1))
    best=-1e9;pick=None;history=[];checkpoint=None
    pulse(0)
    for step in range(1,c.steps+1):
        role=int(step%3!=0)
        groups=pools[role]
        dataset0=dataset if role else teacher
        batch=groups[int(rnd.integers(len(groups)))]
        n=min(20,max(4,5400//int(dataset0.max_action[batch].max())))
        if dataset0.max_action[batch].max()>90:n=5
        weights=1.+2.*(dataset0.gain[batch]>0)
        roots=rnd.choice(batch,n,replace=False,p=weights/weights.sum())
        opt.zero_grad(set_to_none=True)
        cm.train()
        loss=(revised_objective if role else objective)(cm,dataset0,roots)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(cm.parameters(),1.5,error_if_nonfinite=True);opt.step()
        if step%50==0:pulse(step)
        if step%100==0 or step==c.steps:
            metrics=proxy(cm,dataset,tune,cuts)
            m=max(metrics,key=lambda a:(a["merit"],a["positive"],a["cut"]))
            history.append((step,m));print("TUNE",step,m,flush=True)
            if m["merit"]>best:
                best=m["merit"];pick=m
                checkpoint=copy.deepcopy(dict(step=step,state=cm.state_dict(),optimizer=opt.state_dict(),
                       rng=rnd.bit_generator.state,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state()))
    cm.load_state_dict(checkpoint["state"])
    parity=max(parity,sequential_equivalence(cm,dataset,train[np.argmax(dataset.sizes[train])]))
    held=proxy(cm,dataset,hold,[pick["cut"]])[0]
    trial=bool(held["merit"]>0 and held["positive"]>0 and pick["merit"]>0)
    package=dict(version=REV,width=snapshot["width"],state=cm.state_dict(),cut=pick["cut"],
            observations=model_meta,selected=checkpoint["step"],implementation=sha(Path(__file__).with_name("neural_program.py")))
    torch.save(package,c.out/"program.pt")
    torch.save(dict(**package,seed=c.seed,**{k:v for k,v in checkpoint.items() if k!="state"}),c.out/"restart.pt")
    save(c.out/"summary.json",dict(version=REV,sha=sha(c.out/"program.pt"),restart=sha(c.out/"restart.pt"),
          source=model_meta,parity=parity,selected=checkpoint["step"],chosen=pick,updates=c.steps,train=len(train),
          tune=len(tune),held=held,trial=trial,history=history,scope="on-policy correction of the prior student, not game strength"))
    print("DECISION",trial,pick,held,flush=True)
    pulse(c.steps,"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","prior","replay","source"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("steps","generation","seed"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
