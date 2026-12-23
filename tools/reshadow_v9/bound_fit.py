"""Plan learner: program-level execution, plus causal admission/renewal at
the two exact matched boundaries. Never train across private worlds/siblings.
"""
from collections import Counter,defaultdict
from dataclasses import replace
from pathlib import Path
import argparse, time, gc, numpy as np, torch
import torch.nn.functional as F
from . import resource_guard
from .model import ReshadowV9Model
from .episode_course import ACTOR,WEIGHTS,origin
from .bound_program import H,G,R,WIDTH,conditional
from .bridge_fit import read,write,sha,graph_for,ROSTER
from .bridge_trial import report
from .program_targets import build
from .episode_bank import frames,COLUMNS
from .wave_client import run_v9_wave,collate_samples_to_batch
from .paired_evidence import weights_sha256
from .train_v9 import _commit_generation,_resume_generation,load_checkpoint,_save_json,_build_adaptive_batches
from .option_learning import optimizer
BANKS={"79_slate":"551dd7959a66660110c225d0d1830af754244141f69c1364b5b5eac7afa0e5c2",
       "81_quote":"31fcdde03b05a6b490115212353fd71f40d6fa5af0ea1a13bc532eb1dccc40c9"}

def fit_bank(src,seal):
    stats,programs=build(src,seal)
    salt=int.from_bytes(bytes.fromhex(seal)[-4:],"little")
    index={g["parent"]:g for g in read(src/"episodes.json")}
    selected={g["origin"]for g in programs}
    needed={i for p in selected for side in index[p]["arms"][:3]for i in side["ids"][index[p]["first"]:]}
    tape={r.step:r for r in frames(src/"episodes.v9.gz")if r.step in needed}
    assert set(tape)==needed
    def same(x,y):
        return x.turn==y.turn and all(np.array_equal(getattr(x,k),getattr(y,k))for k in COLUMNS[:-1])
    packs=[];anchors=[]
    for w in programs:
        p=w["origin"];g=index[p];f=g["first"]
        l,t,u=g["arms"][:3];a,b,c=[tape[z["ids"][f]]for z in (l,t,u)]
        if not same(a,b)or not same(b,c)or b.a!=c.a or a.a==b.a:raise ValueError("ineligible ordered interval")
        renew=-1
        for j in range(f+1,min(len(t["ids"]),len(u["ids"]))):
            x,y=tape[t["ids"][j]],tape[u["ids"][j]]
            if not same(x,y):raise ValueError("open renewal pair")
            if x.a!=y.a:
                if j in t["edits"] and not x.proof and not y.proof:renew=j
                break
        pg,seq,anchor=[],[],[]
        held=(p*2654435761^salt)%9<2
        for e in w["track"]:
            j=e["local"];s=replace(tape[e["step"]]);assert s.parent_id==p and s.a==e["action"]and s.turn==e["turn"]
            # Draw memories are carried only from this trajectory at runtime.
            s.previous=np.zeros((H+1,WIDTH),np.float32)
            s.route=w["goal"];s.bind=np.zeros(H,np.int64)
            for k,v in e["assets"].items():s.bind[int(k)]=int(v)
            if any(s.bind[i]for i in range(round(s.global_vec[11]*9),H)) or s.bind.max()>=R:
                raise ValueError("foreign visible resource")
            s.edge=(w["rail"]if j==f else w["continuation"]if j==renew else 0.)
            s.gate=(1. if j==f else .8 if j==renew else 0.)
            s.evidence=(1. if w["rail"]>0 else .73 if w["rail"]==0 else .4)*(.35 if e["proof"]else 1.)
            s.counter=(a.a if j==f else tape[u["ids"][j]].a if j==renew else s.b)
            s.weight=min(1.5,7./len(w["track"]))*(2.1 if s.gate else 1.)
            s.position=j;s.anchor=1.;s.proof=e["proof"]
            seq.append(s)
        if not seq:continue
        packs.append(dict(root=p,held=held,goal=w["goal"],seq=seq,beats=float(w["rail"]),
                          beyond=float(w["continuation"]),span=w["span"]))
        # Genuinely untouched action distribution, with matched sampling
        # density, not synthetic examples labelled as losing every program.
        if w["rail"]!=0 or p%3==0:
            for j in range(f,len(l["ids"]),6):
                z=replace(tape[l["ids"][j]])
                z.previous=np.zeros((H+1,WIDTH),np.float32);z.route=0;z.bind=np.zeros(H,np.int64)
                z.edge=z.gate=0.;z.evidence=.15;z.anchor=1.4;z.weight=.5;z.counter=z.b;z.position=j;z.a=z.b
                if not held:anchors.append(z)
    return packs,anchors,stats

def upgrade(old,dev):
    net=ReshadowV9Model(replace(old.cfg,option_count=G,bound_plan=True),spec=old.spec).to(dev)
    u=net.state_dict();v=old.state_dict()
    if set(v)!={k for k in u if not k.startswith("options.")}:raise ValueError("parent topology changed")
    net.load_state_dict({**u,**v})
    return net

def packet(net,graph,rows,dev,rng=None):
    b=collate_samples_to_batch(rows,device=dev,spec=net.spec)
    prev=torch.as_tensor(np.stack([s.previous for s in rows]),device=dev,dtype=torch.float32)
    if rng is not None:prev*=torch.as_tensor(rng.random(len(rows))>.3,device=dev)[:,None,None]
    y=net(graph,b,use_rule_cache=not net.training,previous_option=prev)
    return b,y

def loss(b,y,rows,batch):
    d=b.global_vec.device
    def v(k,t=torch.float32):return torch.tensor([getattr(s,k)for s in rows],dtype=t,device=d)
    z=v("route",torch.long);a=v("a",torch.long);v0=v("counter",torch.long)
    r=torch.as_tensor(np.stack([s.bind for s in rows]),device=d)
    ix=torch.arange(len(z),device=d)
    leg=b.legal_valid
    chosen=conditional(y,z,F.one_hot(r,R),leg)
    evidence=v("evidence")
    demo=F.cross_entropy(chosen,a,reduction="none")*evidence
    score=y["manager"][ix,z];truth=v("edge")
    approve=v("gate")*(z>0)
    sign=torch.where(truth>0,1.,-1.)
    margin=F.softplus(-5.*(score*sign-.07))*.2
    judge=(F.smooth_l1_loss(score,truth*.51,beta=.15,reduction="none")+.45*margin)*approve
    role_logits=y["role_scores"][ix,:,z,:]
    balance=torch.where(r>0,1.,.2)*y["exists"]
    roles=(F.cross_entropy(role_logits.transpose(1,2),r,reduction="none")*balance).sum(1)/balance.sum(1).clamp_min(.2)
    roles*=evidence*(z>0)
    base=y["anchor"]
    gap=(chosen[ix,a]-chosen[ix,v0])-(base[ix,a]-base[ix,v0])
    choice=F.softplus(.4-gap)*(a!=v0)*evidence*(z>0)
    prior=torch.softmax(b.old_logits.float().masked_fill(~leg,-1e4),-1)
    keep=F.kl_div(F.log_softmax(base,-1),prior,reduction="none").sum(-1)*v("anchor")
    lease=v("weight")/batch
    stats=torch.stack([(lease*t).sum()for t in (demo,judge,roles,choice,keep)])
    return stats@stats.new_tensor([.65,1.65,.7,.3,.8]),stats.detach()

@torch.no_grad()
def walk(packs,net,graph,dev,report=False):
    net.eval();net.invalidate_rule_cache()
    out=Counter();seq=[p["seq"]for p in packs];res=defaultdict(list)
    for line in seq:
        for s in line:s.previous.fill(0.)
    for j in range(max(map(len,seq),default=0)):
        valid=[(i,g)for i,g in enumerate(seq)if j<len(g)]
        for o in range(0,len(valid),24):
            inside=valid[o:o+24];z=[g[j]for i,g in inside]
            b,y=packet(net,graph,z,dev)
            if report:
                true=torch.tensor([s.route for s in z],device=dev)
                binds=torch.as_tensor(np.stack([s.bind for s in z]),device=dev)
                cond=conditional(y,true,F.one_hot(binds,R),b.legal_valid).argmax(1).tolist()
                raw=y["anchor"].argmax(1).tolist();actual=y["logits"].argmax(1).tolist()
                opt=y["selected"].tolist()
            for k,((i,g),v)in enumerate(zip(inside,y["option"].cpu().numpy(),strict=True)):
                if j+1<len(g):g[j+1].previous=v
                if report and not g[j].proof:
                    s=g[j]
                    res[i].append((s.a==cond[k],s.a==actual[k],s.a==raw[k],opt[k]==s.route,s.gate>0,s.edge))
    if report:
        for i,lines in res.items():
            if not lines:continue
            out["plans"]+=1;out["menus"]+=len(lines)
            out["complete_conditioned"]+=len(lines)>=3 and all(a[0]for a in lines)
            out["complete_live"]+=len(lines)>=3 and all(a[1]for a in lines)
            out["complete_base"]+=len(lines)>=3 and all(a[2]for a in lines)
            out["decisive_edges"]+=sum(a[4] and a[5]!=0 for a in lines)
            out["good_live"]+=sum(a[4]and a[5]>0 and a[1]and a[3] for a in lines)
            out["bad_live"]+=sum(a[4]and a[5]<0 and a[1]and a[3] for a in lines)
    return dict(out)

def main(out,dll):
    pl=read(out/"plan.json");campaign=sha(out/"plan.json")
    if (out.resolve()!=out or sha(dll)!=pl["engine"]or pl["type"]!="bound/1" or pl["source"]!=WEIGHTS or
           pl["banks"]!=BANKS or not torch.cuda.is_available()or (out/"val").exists()):
        raise ValueError("unexpected program campaign")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    def status(s,**info):
        _save_json(out/"public.json",dict(phase=s,**info));print(s,info,flush=True)
    samples=[];helds=[];work=[];sizes={};proto=None
    for label,key in BANKS.items():
        folder=out.parent/("v9_campaign_"+label)
        p=read(folder/"wave/protocol.json")
        if (p["roster_sha256"]!=ROSTER or p["seed_domain"]!=0 or p["split"]!="train" or
             bool(p.get("route_quote"))!=(label=="81_quote") or (proto and any(proto[k]!=p[k]for k in
             ("graph_sha256","rule_tree_sha256","observation")))):
            raise ValueError("differently encoded programs")
        proto=p
        groups,m,s=fit_bank(folder,key);samples.extend(m)
        for w in groups:
            if w["held"]:helds.append(w)
            else:work.append(w);samples.extend(w["seq"])
        sizes[label]=s
    gates=sum(x.gate>0 and x.edge!=0 for x in samples)
    positive=sum(w["beats"]>0 and w["beyond"]>0 for w in work)
    status("cohort",menus=len(samples),plans=len(work),held=len(helds),gates=gates,favorable=positive,bank=sizes)
    if positive<12 or gates<13 or len(helds)<12:
        a=dict(reason="insufficient paired program evidence",plans=len(work),held=len(helds),gates=gates,favorable=positive)
        write(out/"outcome.json",a);status("done",**a);return
    tic=time.monotonic();torch.manual_seed(pl["seed"]);rng=np.random.default_rng(pl["seed"])
    old=origin(out.parent,dev).eval().requires_grad_(False)
    net=upgrade(old,dev);opt=optimizer(net,pl)
    graph=graph_for(folder/"wave",proto,net,dev)
    with torch.no_grad():
        b,y=packet(net.eval(),graph,samples[:24],dev)
        err=(y["logits"]-b.old_logits).abs()[b.legal_valid].max().item()
        assert err<.005
    steps=0;metrics=[]
    for k in range(pl["epochs"]):
        if k:walk(work,net,graph,dev)
        net.train();net.invalidate_rule_cache();total=torch.zeros(5,device=dev)
        for rows in _build_adaptive_batches(samples,pl["batch"],8500,rng):
            resource_guard.poll();opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                b,y=packet(net,graph,rows,dev,rng)
                obj,m=loss(b,y,rows,pl["batch"])
            obj.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),.75,error_if_nonfinite=True)
            opt.step();steps+=1;total+=m
        metrics.append((total*pl["batch"]/len(samples)).tolist())
        status("train",epoch=k+1,steps=steps,metrics=metrics[-1])
    net.eval()
    h=weights_sha256(net)
    rec=dict(group="bound-program",generation=4,parent_sha256=WEIGHTS,campaign_sha256=campaign,
        banks=BANKS,source=WEIGHTS,weights_sha256=h,train=dict(steps=steps,metrics=metrics),gates=gates)
    ck=out/"model/v9.pt";ck.parent.mkdir()
    _commit_generation(ck,net,opt,rec)
    diag=walk(helds,net,graph,dev,True);write(out/"held.json",diag)
    del net,opt,helds,samples,work,b,y,rows,graph
    gc.collect()
    model,_=load_checkpoint(ck,dev);resume=optimizer(model,pl)
    restored=_resume_generation(ck,dev,model,resume,group="bound-program",generation=4,parent=WEIGHTS,campaign=campaign)
    if restored!=rec or not resume.state or weights_sha256(model)!=h:raise ValueError("failed exact resume")
    del resume
    status("fresh-val",starts=pl["starts"],held=diag,committed=sha(ck))
    r,_=run_v9_wave(["dotnet",str(dll)],out/"val",model,dev,opponent_model=old,
        mode="natural",split="val",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],
        workers=pl["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,amp_bf16=False,
        max_action_budget=12288,engine_lock=out/"runtime_v9.json",record_natural_steps=False)
    assert not r.samples and r.cost["option_policy"]["parents"]==pl["starts"]
    result=report(out/"val",pl["starts"],h,ACTOR)
    result.update(trial="bound-program",banks=sizes,held=diag,steps=steps,duration=time.monotonic()-tic,
       checkpoint=sha(ck),active=r.cost["option_policy"])
    write(out/"outcome.json",result);status("done",net=result["net"],resolved=result["resolved"])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    a=p.parse_args();main(a.out,a.dll)
