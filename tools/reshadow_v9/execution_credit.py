"""Train admission on outcomes of this network's OWN executable programs.
Each decision label has a physical sibling at the identical public menu.
No teacher rollout advantage or scored validation trajectory is imported.
"""
from dataclasses import replace
from collections import Counter
from pathlib import Path
import argparse,time, numpy as np,torch,gc
import torch.nn.functional as F
from .bound_program import G,H,R,WIDTH,conditional
from .episode_course import ACTOR,WEIGHTS,origin
from .episode_bank import frames
from .program_probe import BIND
from .bridge_fit import read,write,sha,graph_for,ROSTER
from .bridge_trial import report
from .model import ReshadowV9Model
from .train_v9 import load_checkpoint,_commit_generation,_resume_generation,_save_json,_build_adaptive_batches
from .wave_client import run_v9_wave
from .option_learning import optimizer
from .bound_fit import packet
from .paired_evidence import weights_sha256
from . import resource_guard

def prior(s,roles,kind):
    prev=np.zeros((H+1,WIDTH),np.float32)
    n=min(H,len(s.entity),round(s.global_vec[11]*9))
    if n:
        prev[:n,0]=s.entity[:n,15]
        prev[:n,1]=s.entity[:n,12]
        prev[:n,2]=s.entity_rule[:n]
        prev[:n,3]=s.global_vec[29]
        old=np.array(roles,dtype=np.int64)
        assert old.shape==(H,)and (old>=0).all()and (old<R).all()
        prev[np.arange(n),4+old[:n]]=1.
    prev[H,0]=s.global_vec[29];prev[H,4+R+kind]=1.
    return prev

def make(root,locked):
    if root.resolve()!=root or sha(root/"outcome.json")!=locked:raise ValueError("unsealed self-execution")
    u=read(root/"outcome.json");p=read(root/"wave/protocol.json")
    if (u["worker"]!=BIND or u["control"]!=ACTOR or p["roster_sha256"]!=ROSTER or
        p["split"]!="train"or p["seed_domain"]!=0 or not p.get("stock_probe")or
        not p["count"]==u["starts"]==544):raise ValueError("foreign source")
    for f,h in u["sha"].items():
        k=root/f
        if not k.resolve().is_relative_to(root)or sha(k)!=h:raise ValueError("mutated source")
    for f,k in (("rule_tree.json","rule_tree_sha256"),("rule_graph.json","graph_sha256")):
        assert sha(root/"wave"/f).upper()==p[k]
    tape={s.step:s for s in frames(root/"episodes.v9.gz")}
    assert len(tape)==u["frames"]
    train=[];held=[];stats=Counter();seen=set()
    data=read(root/"candidates.json")
    for row in data:
        pidx=row["parent"]
        if pidx in seen:raise ValueError("repeated start")
        seen.add(pidx)
        z=row["program"]
        if z is None or None in row["score"]:continue
        g=z["kind"]
        if not 1<=g<G:raise ValueError("bad plan")
        full,base,one=row["score"];first=one-base;late=full-one
        chosen=z.get("frames",[])
        if not chosen or len(chosen)>len(z["actions"]):raise ValueError("lost action receipt")
        first_frame=tape[chosen[0]["index"]]
        test=(int.from_bytes(bytes.fromhex(locked)[:4],"little")^ (pidx*2654435761))%6==0
        # At both stages, labels use direct sibling outcomes:
        #  - start: one action alone and the subsequent option from this
        #    SAME model. A future reward can justify a cost now.
        #  - renew: full vs same initial choice after its first divergence.
        # Beyond the second changed decision, keep as conditional execution
        # examples, not as per-menu counterfactual returns.
        start=first+.65*max(0,late)+.35*min(0,late)
        for j,v in enumerate(chosen):
            s=tape[v["index"]]
            if (s.parent_id!=pidx or [s.turn,s.b,s.a]!=z["actions"][j]or
                 [s.turn,s.b,s.a]!=[v["turn"],v["before"],v["after"]]):
                raise ValueError("stale plan state")
            s.route=g;s.bind=np.asarray(v["bindings"],np.int64)
            s.previous=np.zeros((H+1,WIDTH),np.float32) if not j else prior(first_frame,chosen[0]["bindings"],g)
            s.edge=start if not j else late if j==1 else 0.
            s.stage=j
            s.gate=j<=1
            s.fit=(1. if full>base else .3 if full==base else .0)*(1. if j<=1 else .65)
            s.weight=(1. if j<=1 else .4/max(1,len(chosen)-2))*(1.3 if s.edge!=0 else 1.)
            if test:
                if s.gate:held.append(s)
            else:train.append(s)
        stats["plans"]+=1;stats["term_positive"]+=full>base;stats["term_negative"]+=full<base
        stats["start_positive"]+=start>0;stats["renew_positive"]+=late>0;stats["renew_negative"]+=late<0
        stats["multi"]+=len(chosen)>1;stats["typed_"+str(g)]+=1
    assert seen==set(range(544))
    return train,held,p,dict(stats)

def upgraded(ck,old,dev):
    if sha(ck)!=BIND:raise ValueError("stale program executor")
    seed,_=load_checkpoint(ck,dev)
    w=seed.state_dict();o=old.state_dict()
    if set(o)!={k for k in w if not k.startswith("options.")}:raise ValueError("unexpected layer")
    cfg=replace(seed.cfg,bound_signed_renewal=True)
    net=ReshadowV9Model(cfg,spec=seed.spec).to(dev)
    net.load_state_dict({**w,**o})
    with torch.no_grad():
        net.options.benefit[-1].weight.zero_()
        net.options.benefit[-1].bias.fill_(-.13)
        net.options.rescore.weight.zero_()
    return net

def loss(b,y,rs,batch):
    def arr(attr,typ=torch.float32):return torch.tensor([getattr(s,attr)for s in rs],device=b.legal.device,dtype=typ)
    goal=arr("route",torch.long);j=arr("stage",torch.long);r=torch.arange(len(rs),device=j.device)
    edge=arr("edge");gate_on=arr("gate")
    actual=torch.where(j==0,y["launch_value"][r,goal-1],y["renew_value"][r,goal-1])
    target=((edge*.6)-.045).clamp(-.64,.64)
    # Calibrate around neutral separately at start and renew.
    calibration=(F.smooth_l1_loss(actual,target,beta=.13,reduction="none")+
       .35*F.softplus((actual+.035)*torch.where(edge>0,-5.,5.))/5)*gate_on
    ords=torch.as_tensor(np.stack([s.bind for s in rs]),device=j.device)
    alt=conditional(y,goal,F.one_hot(ords,R),b.legal_valid)
    act=arr("a",torch.long)
    conditional_loss=F.cross_entropy(alt,act,reduction="none")*arr("fit")
    q=b.old_logits.float().masked_fill(~b.legal_valid,-1e4)
    kl=F.kl_div(F.log_softmax(y["anchor"],-1),q.softmax(-1),reduction="none").sum(-1)
    weight=arr("weight")/batch
    s=torch.stack([(weight*u).sum()for u in (calibration,conditional_loss,kl)])
    return s@torch.tensor([1.45,.24,1.05],device=j.device),s.detach()

@torch.no_grad()
def assess(net,g,rows,dev):
    net.eval();net.invalidate_rule_cache()
    n=Counter()
    for j in range(0,len(rows),32):
        p=rows[j:j+32];b,y=packet(net,g,p,dev)
        q=y["logits"].argmax(1).tolist();z=y["selected"].tolist()
        for s,a,goal in zip(p,q,z,strict=True):
            k="start"if s.stage==0 else "renew"
            chosen=a==s.a and goal==s.route
            n[k+"_seen"]+=1;n[k+"_positive"]+=s.edge>0
            n[k+"_admitted"]+=chosen
            if chosen:
                n[k+"_signed"]+=s.edge
                n[k+"_good"]+=s.edge>0;n[k+"_bad"]+=s.edge<0
    return dict(n)

def main(out,dll):
    zz=read(out/"plan.json");ticket=sha(out/"plan.json")
    if (out.resolve()!=out or sha(dll)!=zz["engine"]or zz["type"]!="execution-credit/1" or
            not torch.cuda.is_available()or (out/"val").exists()or zz["starts"]!=392):
        raise ValueError("unexpected execution credit job")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    def state(phase,**x):_save_json(out/"public.json",dict(phase=phase,**x));print(phase,x,flush=True)
    src=out.parent/"v9_campaign_83_program";t=time.monotonic()
    train,held,p,stats=make(src,zz["evidence"])
    state("collect",train=len(train),held=len(held),stats=stats)
    if stats["term_positive"]<9 or stats["multi"]<12 or len(held)<35:
        z=dict(reason="too few productive autonomous programs",data=stats,held=len(held))
        write(out/"outcome.json",z);state("done",**z);return
    torch.manual_seed(zz["seed"]);rng=np.random.default_rng(zz["seed"])
    originator=origin(out.parent,dev).eval().requires_grad_(False)
    old=out.parent/"v9_campaign_82_bound/model/v9.pt"
    net=upgraded(old,originator,dev);adam=optimizer(net,zz)
    graph=graph_for(src/"wave",p,net,dev)
    steps=0
    for i in range(zz["epochs"]):
        net.train();net.invalidate_rule_cache();tot=torch.zeros(3,device=dev)
        for s in _build_adaptive_batches(train,zz["batch"],9000,rng):
            resource_guard.poll();adam.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                b,y=packet(net,graph,s,dev)
                o,terms=loss(b,y,s,zz["batch"])
            o.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),.75,error_if_nonfinite=True);adam.step()
            tot+=terms;steps+=1
        state("train",epoch=i+1,steps=steps,terms=(tot*zz["batch"]/len(train)).tolist())
    net.eval();w=weights_sha256(net)
    ck=out/"model/v9.pt";ck.parent.mkdir()
    meta=dict(group="execution-credit",generation=4,parent_sha256=WEIGHTS,campaign_sha256=ticket,
         actor=ACTOR,evidence=zz["evidence"],weights_sha256=w,train=dict(steps=steps),support=stats)
    _commit_generation(ck,net,adam,meta)
    check=assess(net,graph,held,dev);write(out/"held.json",check)
    scoring=check.get("start_signed",0)+check.get("renew_signed",0)
    if scoring<=0 or check.get("start_admitted",0)+check.get("renew_admitted",0)<8:
        a=dict(reason="admission not supported by held execution",metrics=check,steps=steps,checkpoint=sha(ck))
        write(out/"outcome.json",a);state("done",**a);return
    del net,adam,train,held,graph,b,y,s
    gc.collect()
    m,_=load_checkpoint(ck,dev);resume=optimizer(m,zz)
    if _resume_generation(ck,dev,m,resume,group="execution-credit",generation=4,parent=WEIGHTS,campaign=ticket)!=meta:
        raise ValueError("resume drift")
    del resume
    state("fresh-val",starts=392)
    r,_=run_v9_wave(["dotnet",str(dll)],out/"val",m,dev,mode="natural",split="val",seed=zz["seed"],count=392,
       lanes=zz["lanes"],workers=zz["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,
       opponent_model=originator,amp_bf16=False,max_action_budget=12288,record_natural_steps=False,
       engine_lock=out/"runtime_v9.json")
    if r.samples or r.cost["option_policy"]["parents"]!=392:raise ValueError("validation feature mismatch")
    a=report(out/"val",392,w,ACTOR)
    a.update(held=check,data=stats,steps=steps,checkpoint=sha(ck),seconds=time.monotonic()-t)
    write(out/"outcome.json",a);state("done",net=a["net"],resolved=a["resolved"])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    b=p.parse_args();main(b.out,b.dll)
