"""Single-network, per-resource plan learning. Contrasts include both legal
continuations of the identical middle-game menu, never a blind game. Held
teacher trajectories are diagnostics; only fresh no-teacher play can qualify.
"""
from dataclasses import replace
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
import argparse,torch,gc,time
import torch.nn.functional as F
from . import resource_guard
from .model import ReshadowV9Model
from .stock_plan import H,K,W,conditioned
from .stock_days import readbank,targets,FIT,LATE
from .episode_course import ACTOR,WEIGHTS,origin
from .option_learning import optimizer
from .bridge_fit import sha,read,write,graph_for
from .bridge_trial import report
from .wave_client import collate_samples_to_batch,run_v9_wave
from .paired_evidence import weights_sha256
from .train_v9 import (_save_json,_commit_generation,_resume_generation,
                        _build_adaptive_batches,load_checkpoint)

def upgrade(anchor,dev):
    net=ReshadowV9Model(replace(anchor.cfg,option_count=K,stock_plan=True),spec=anchor.spec).to(dev)
    old=anchor.state_dict();own=net.state_dict()
    if set(old)!={k for k in own if not k.startswith("options.")}:raise ValueError("different parent")
    net.load_state_dict({**own,**old})
    return net

def packet(net,graph,rows,dev,roll=False,drop=None):
    b=collate_samples_to_batch(rows,device=dev,spec=net.spec)
    past=torch.as_tensor(np.stack([r.past for r in rows]),device=dev)
    if drop is not None:
        past*=torch.as_tensor(drop.random(len(rows))>.4,device=dev)[:,None,None]
    y=net(graph,b,use_rule_cache=roll,previous_option=past)
    z=torch.as_tensor(np.stack([r.label for r in rows]),device=dev)
    by_goal=conditioned(y["anchor"],y["impact"],F.one_hot(z,K),b.legal_valid)
    return b,y,z,by_goal

def loss(b,y,z,hint,rows,batchsize):
    dev=z.device
    def val(attr):return torch.tensor([getattr(s,attr)for s in rows],device=dev)
    c=val("control");focus=val("focus")
    label=val("a");vs=val("other")
    worker=F.cross_entropy(hint,label,reduction="none")*val("demo")
    own=F.cross_entropy(y["logits"],label,reduction="none")*c
    # Both completions have different realized resource needs. Giving the
    # OTHER intent should reduce preference for this action on the same menu.
    alt=torch.as_tensor(np.stack([s.counter for s in rows]),device=dev)
    altq=conditioned(y["anchor"],y["impact"],F.one_hot(alt,K),b.legal_valid)
    ix=torch.arange(len(rows),device=dev)
    gap=hint[ix,label]-hint[ix,vs]
    delta=gap-altq[ix,label]+altq[ix,vs]
    margin=(F.softplus(.75-gap)+F.softplus(1.-delta))*val("contrast")
    weight=y["stock_mask"].float()*torch.where(z==0,.22,1.)
    def supervise(scores):
        ce=F.cross_entropy(scores.transpose(1,2),z,reduction="none")
        return (ce*weight).sum(-1)/weight.sum(-1).clamp_min(.2)
    intent=(.25*supervise(y["fresh"])+.75*supervise(y["manager"]))*c
    keep=F.kl_div(F.log_softmax(y["logits"],-1),
        F.softmax(b.old_logits.float().masked_fill(~b.legal_valid,-1e4),-1),reduction="none").sum(-1)
    stats=torch.stack([(focus*x).sum()/batchsize for x in (worker,own,intent,margin,val("anchor")*keep)])
    return stats@stats.new_tensor([.75,.5,.45,.75,.85]),stats.detach()

@torch.no_grad()
def roll(paths,net,graph,dev,diagnose=False):
    """Carry only predictions made along the already visible prefix. Never
    bootstrap carry from a future label or the matched sibling. In a replay
    actions after an error are still recorded, so this is not a win test.
    """
    net.eval();net.invalidate_rule_cache()
    lanes=[side for g in paths for side in (g["flat"],g["guided"])]
    result=Counter();groups=Counter()
    for j in range(max(map(len,lanes))):
        visits=[(path[j],path[j+1] if j+1<len(path)else None)for path in lanes if j<len(path)]
        start=0
        while start<len(visits):
            size=min(100,len(visits)-start)
            while size>1 and max(len(x.legal)for x,_ in visits[start:start+size])*size>10000:size=(size+1)//2
            resource_guard.poll()
            batch=visits[start:start+size];start+=size
            rows=[s for s,_ in batch]
            b,y,z,hint=packet(net,graph,rows,dev,roll=True)
            pred=y["option"].cpu().numpy()
            if not np.isfinite(pred).all():raise ValueError("invalid manager")
            if diagnose:
                picks=torch.stack((y["logits"].argmax(1),hint.argmax(1),y["anchor"].argmax(1)),-1).cpu().tolist()
                assign=y["roles"].argmax(-1).cpu().numpy()
            for n,(s,child)in enumerate(batch):
                if child is not None:child.past=pred[n].copy()
                if not diagnose:continue
                s.live,s.given,s.empty=map(int,picks[n])
                if not s.turn:continue
                result["menus"]+=1
                if s.a!=s.b:
                    result["edits"]+=1
                    result["given"]+=s.given==s.a
                    result["live"]+=s.live==s.a
                    result["empty"]+=s.empty==s.a
                real=s.label!=0
                result["active"]+=int(real.sum())
                result["assigned"]+=int(((assign[n]==s.label)&real).sum())
    if not diagnose:return
    for g in paths:
        if g["side"]!="probe":raise ValueError("not held")
        k=g["first"]
        if k>=0 and g["same"]:
            l,r=(g[name][k]for name in ("flat","guided"))
            if l.live!=r.live or l.empty!=r.empty or not np.allclose(l.past,r.past,atol=3e-5):
                raise ValueError("unaligned fork")
            if not np.array_equal(l.label,r.label):
                result["contrasts"]+=1
                result["flip"]+=l.given!=r.given
                result["both"]+=l.given==l.a and r.given==r.a
                result["reverse"]+=l.given==r.a and r.given==l.a
                if g["old"]!=g["new"]:
                    result["distinct_terminal"]+=1
                    desired=l.a if g["old"]>g["new"]else r.a
                    result["right_live"]+=l.live==desired
                    result["right_empty"]+=l.empty==desired
                    result["right_base"]+=l.b==desired
        for name in ("flat","guided"):
            spans=defaultdict(list)
            for s in g[name]:
                if s.turn:spans[s.part].append(s)
            for ss in spans.values():
                if len(ss)>=5 and ss[0].turn<ss[-1].turn and any(s.a!=s.b for s in ss):
                    result["stretches"]+=1
                    for label in ("live","empty","given"):
                        result["all_"+label]+=all(getattr(s,label)==s.a for s in ss)
    return dict(result)

def main(out,dll):
    tic=time.monotonic();pl=read(out/"plan.json");campaign=sha(out/"plan.json")
    if not(out.resolve()==out and torch.cuda.is_available()and sha(dll)==pl["engine"] and
        pl["intervention"]=="stock/1"and pl["source"]==LATE and pl["early"]==FIT and
        pl["count"]==K and pl["starts"]>0 and not(out/"locked.json").exists()and not(out/"val").exists()):
        raise ValueError("bad ticket")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    def status(phase,**info):
        event=dict(phase=phase,elapsed=round(time.monotonic()-tic,1),**info)
        print(event,flush=True);_save_json(out/"public.json",event)
        if (out/"PAUSE_AFTER_COMMIT").exists():raise SystemExit("paused")
    torch.manual_seed(pl["seed"]);rng=np.random.default_rng(pl["seed"])
    anchor=origin(out.parent,dev).eval().requires_grad_(False)
    net=upgrade(anchor,dev);opt=optimizer(net,pl)
    src=out.parent/"v9_campaign_75_span"
    status("prepare")
    paths,protocol=readbank(src,LATE,"fit")
    early,a=readbank(out.parent/"v9_campaign_72_bank",FIT,"fit")
    if any(a[k]!=protocol[k]for k in ("rule_tree_sha256","graph_sha256")):raise ValueError("not the same rule encoding")
    paths.extend(early);del early
    rows,summary=targets(paths)
    graph=graph_for(src/"wave",protocol,net,dev)
    with torch.no_grad():
        net.eval()
        b,y,_,_=packet(net,graph,rows[:28],dev)
        drift=float((y["logits"]-b.old_logits)[b.legal_valid].abs().max())
        if drift>.002 or not np.isfinite(drift):raise ValueError("parent not recovered")
    status("train",sample=summary)
    training=[];steps=0
    for epoch in range(pl["epochs"]):
        if epoch:
            # A causal memory refresh, not labels from the actual future.
            roll(paths,net,graph,dev)
        net.train();net.invalidate_rule_cache();tot=torch.zeros(5,device=dev)
        for chunk in _build_adaptive_batches(rows,pl["batch"],10000,rng):
            resource_guard.poll();opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                b,y,z,hint=packet(net,graph,chunk,dev,drop=rng)
            objective,cost=loss(b,y,z,hint,chunk,pl["batch"])
            objective.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),.75,error_if_nonfinite=True)
            opt.step();tot+=cost;steps+=1
            del b,y,z,hint,objective
        training.append((tot*pl["batch"]/len(rows)).tolist())
        status("epoch",epoch=epoch+1,steps=steps,metrics=training[-1])
    stamp=weights_sha256(net)
    rec=dict(group="stock",generation=4,parent_sha256=WEIGHTS,campaign_sha256=campaign,
       base=ACTOR,source=LATE,early=FIT,initial_error=drift,fit=summary,
       train=dict(steps=steps,menus=len(rows),log=training),weights_sha256=stamp)
    ck=out/"model/v9.pt";ck.parent.mkdir()
    _commit_generation(ck,net,opt,rec)
    del net,opt,rows,paths,chunk
    gc.collect()
    model,_=load_checkpoint(ck,dev)
    recovered=optimizer(model,pl)
    verify=_resume_generation(ck,dev,model,recovered,group="stock",generation=4,parent=WEIGHTS,campaign=campaign)
    if verify!=rec or not recovered.state or weights_sha256(model)!=stamp or stamp==ACTOR:raise ValueError("bad restore")
    del recovered
    write(out/"locked.json",dict(record=rec,trial=pl))
    status("diagnostic",sha=stamp)
    held,_=readbank(src,LATE,"probe")
    check=roll(held,model.eval().requires_grad_(False),graph,dev,True)
    write(out/"counterfactual.json",dict(bank=LATE,held=len(held),results=check))
    del held,graph;gc.collect()
    status("natural",held=check)
    res,_=run_v9_wave(["dotnet",str(dll)],out/"val",model,dev,opponent_model=anchor,
       mode="natural",split="val",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],
       workers=pl["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,amp_bf16=False,
       max_action_budget=12288,engine_lock=out/"runtime_v9.json",record_natural_steps=False)
    if res.samples or res.cost["option_policy"]["parents"]!=pl["starts"]:raise ValueError("misrouted")
    summary=report(out/"val",pl["starts"],stamp,ACTOR)
    summary.update(seconds=round(time.monotonic()-tic,1),locked=sha(out/"locked.json"),
                 diagnostic=sha(out/"counterfactual.json"),policy=res.cost["option_policy"])
    write(out/"outcome.json",summary)
    status("done",net=summary["net"],resolved=summary["resolved"])
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",required=True,type=Path);ap.add_argument("--dll",required=True,type=Path)
    cmd=ap.parse_args();main(cmd.out,cmd.dll)
