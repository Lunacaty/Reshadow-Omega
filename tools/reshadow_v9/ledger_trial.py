"""Train one context-dependent action network with paired, visible option comparisons.

Signed owner handoffs, multi-step demonstrations and free menus are never
conflated. The new features describe all alternatives, not labels or rules
for what to keep. No committee, terminal oracle or search in evaluation.
"""
from collections import Counter,defaultdict
from dataclasses import replace
import argparse,gc,time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from . import resource_guard
from .bridge_fit import read,sha,write,graph_for
from .response_trial import replay
from .rank_trial import terminal
from .prefix_credit import targets
from .score_window import reserve
from .train_v9 import _save_json,_resume_generation,_commit_generation,load_checkpoint
from .paired_evidence import weights_sha256
from .carry_line import evaluate
from .menu_ledger import MenuLedger,COLUMNS
from .ledger_sources import ingest,stamp,LOCK
from .wave_client import collate_samples_to_batch

def expand(model,opt,pl):
    s=model.action_scorer
    if (model.cfg.opportunity_ledger or s.ledger is not None or model.cfg.conditional_support
        or len(opt.param_groups)!=1 or [id(k) for k in model.parameters()]!=
            [id(k)for k in opt.param_groups[0]["params"]]):
        raise ValueError("foreign optimizer")
    b=next(model.parameters())
    s.ledger=MenuLedger(model.cfg.state_dim).to(b.device,dtype=b.dtype)
    model.cfg=replace(model.cfg,opportunity_ledger=True)
    opt.param_groups[0]["lr"]=pl["lr"]
    opt.add_param_group(dict(params=list(s.ledger.parameters()),lr=pl["ledger_lr"]))
    model.invalidate_rule_cache()
    return dict(ledger_features=len(COLUMNS),added=sum(p.numel()for p in s.ledger.parameters()),
                retained_slots=len(opt.state))

def batches(rows,n=40):
    work=[];length=height=0
    for s in rows:
        length=max(len(s.event),length);height=max(len(s.legal),height)
        if work and (len(work)>=n or (1+len(work))*height>10000 or (1+len(work))*length>12288):
            yield work
            work=[];length=len(s.event);height=len(s.legal)
        work.append(s)
    if work:yield work

def target(rows,dev):
    return (torch.tensor([s.best for s in rows],device=dev),
            torch.tensor([s.power for s in rows],device=dev,dtype=torch.float32),
            torch.tensor([s.section=="trust"for s in rows],device=dev,dtype=torch.bool))

def fit_loss(v,b,rows):
    y=v["logits"].float();old=b.old_logits.float()
    y=y.masked_fill(~b.legal_valid,-1e4);old=old.masked_fill(~b.legal_valid,-1e4)
    q,w,keep=target(rows,y.device)
    alt=torch.arange(y.shape[1],device=y.device)[None,:]!=q[:,None]
    def gap(x):
        return x.gather(1,q[:,None]).squeeze(1)-x.masked_fill(~alt,-1e4).amax(1)
    after,before=gap(y),gap(old)
    # Top-1 crossings from very small gaps matter much more than CE alone.
    floor=torch.where(keep,before.clamp(.0,.02),.035)
    err=(floor-after).relu()
    rank=F.smooth_l1_loss(err,torch.zeros_like(err),beta=.04,reduction="none")
    # Penalize moving every menu; especially easy regressions just past a tie.
    change=(y-old)
    parts=change-(change*b.legal_valid).sum(1,keepdim=True)/b.legal_valid.sum(1,keepdim=True)
    stability=(parts.square()*b.legal_valid).sum(1)/b.legal_valid.sum(1)
    return (rank*w+stability*torch.where(keep,2.,.3)).mean()

@torch.no_grad()
def screen(model,graph,dev,rows,check=False):
    model.eval();model.invalidate_rule_cache()
    stats=Counter(natural=0,drift=0,changed_for=0,changed_against=0,unseen_move=0)
    tracks=defaultdict(list);err=0.
    for batch in batches(sorted(rows,key=lambda x:len(x.legal)),64):
        resource_guard.poll()
        b=collate_samples_to_batch(batch,device=dev,spec=model.spec)
        v=model(graph,b,use_rule_cache=True)["logits"].float()
        if not torch.isfinite(v[b.legal_valid]).all():raise ValueError("invalid action")
        if check:err=max(err,float((v-b.old_logits.float()).abs()[b.legal_valid].amax()))
        for s,t in zip(batch,v.argmax(1).tolist(),strict=True):
            old=int(s.old_logits.argmax())
            if s.section=="trust":
                stats["natural"]+=1;stats["drift"]+=int(t!=old);continue
            hits=t==s.best
            stats[s.section+"_menus"]+=1
            stats[s.section+"_needed"]+=int(s.best!=old)
            stats[s.section+"_fixed"]+=int(s.best!=old and hits)
            stats[s.section+"_lost"]+=int(s.best==old and not hits)
            stats["changed_for"]+=int(s.best!=old and hits)
            stats["changed_against"]+=int(s.best==old and not hits)
            stats["unseen_move"]+=int(t not in (s.a,s.b))
            tracks[s.parent_id,s.section].append((old==s.best,hits))
    for (p,k),v in tracks.items():
        baseline=all(a for a,b in v);full=all(b for a,b in v)
        stats["complete"]+=int(full and not baseline)
        stats["lost"]+=int(baseline and not full)
        stats["chains"]+=1
    if check and not err<=.002:raise ValueError(("incompatible old policy",err))
    model.invalidate_rule_cache()
    return dict(stats,max_old_error=err)

def learn(model,opt,graph,dev,train,test,pl):
    torch.manual_seed(pl["seed"])
    migrated=expand(model,opt,pl)
    groups=defaultdict(list);comparisons=[]
    for s in train:
        if s.section=="trust":groups[s.parent_id].append(s)
        else:comparisons.append(s)
    check=screen(model,graph,dev,[s for s in train+test if s.section!="trust"],True)
    print("zero input",migrated,check["max_old_error"],len(groups),len(comparisons),flush=True)
    before=weights_sha256(model)
    curve=[];steps=0
    for epoch in range(pl["rounds"]):
        rng=np.random.default_rng(pl["seed"]+epoch)
        items=comparisons*2+[q[int(rng.integers(len(q)))]for q in groups.values()]
        rng.shuffle(items)
        model.train();model.invalidate_rule_cache()
        sums=0.;n=0
        for subset in batches(items):
            resource_guard.poll()
            b=collate_samples_to_batch(subset,device=dev,spec=model.spec)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda",dtype=torch.bfloat16):
                v=model(graph,b,use_rule_cache=False)
            loss=fit_loss(v,b,subset)
            if not torch.isfinite(loss):raise ValueError("nonfinite contrast")
            loss.backward()
            if not torch.isfinite(torch.nn.utils.clip_grad_norm_(model.parameters(),1.)):
                raise ValueError("nonfinite gradient")
            opt.step()
            steps+=1;n+=1;sums+=float(loss)
        touched={k:sum(t.grad is not None for t in net.parameters())for k,net in
             (("program",model.interpreter),("memory",model.event_memory),
              ("state",model.state_layers),("moves",model.action_scorer),("new",model.action_scorer.ledger))}
        if min(touched.values())==0:raise ValueError(("inactive network",touched))
        curve.append(dict(epoch=epoch+1,steps=n,loss=sums/n,rows=len(items),active=touched))
        print("epoch",epoch+1,"steps",n,"loss",sums/n,"active",touched,flush=True)
    # Put optimizer groups back into model order; the new layer is registered
    # inside the scorer rather than appended to the end of the module.
    g=opt.param_groups[0];extra=opt.param_groups.pop()
    if (set(g["params"]+extra["params"])!=set(model.parameters()) or
        any(k not in opt.state for k in extra["params"])):raise ValueError("wrong migrated state")
    g["params"]=list(model.parameters());g["lr"]=pl["lr"]
    opt.zero_grad(set_to_none=True)
    if weights_sha256(model)==before:raise ValueError("unchanged expanded model")
    learned=screen(model,graph,dev,comparisons)
    valid=screen(model,graph,dev,test)
    return dict(steps=steps,skipped_nonfinite=0,gen_lr=pl["lr"],epochs=curve,
                trained=learned,untouched=valid,migration={**migrated,"error":check["max_old_error"]})

def readiness(tr):
    v=tr["untouched"]
    return (v["natural"]>1000 and v["drift"]*20<=v["natural"] and
            v["complete"]>=2 and v["changed_for"]>v["changed_against"] and tr["trained"]["complete"]>=4)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"]!="menu-ledger/1" or g!=4 or
        len(pl["inputs"])!=2 or pl["rounds"]!=3 or pl["ledger_lr"]!=.00015 or
        pl["validation"]!=1152 or pl["starts"]!=1088 or pl["rho"]!=.75):
        raise ValueError("wrong stage")
    old=root.parent/pl["campaign"];before=old/("group_C/gen_%03d"%(g-1))
    path=before/("v9_C_g%03d.pt"%(g-1))
    if (path.resolve()!=path or path.parents[3]!=root.parent or sha(path)!=pl["weights"] or
        sha(before/"summary.json")!=pl["file_summary"] or sha(old/"plan.json")!=pl["source_plan"]):
        raise ValueError("missing upstream")
    dev=torch.device("cuda:0");resource_guard.configure(root,dev)
    model,_=load_checkpoint(path,dev)
    opt=torch.optim.AdamW(model.parameters(),lr=pl["lr"],weight_decay=.01)
    _resume_generation(path,dev,model,opt,group="C",generation=g-1,parent=pl["previous"],campaign=pl["source_plan"])
    if not opt.state or weights_sha256(model)!=pl["actor"]:raise ValueError("wrong optimizer")
    t=time.monotonic()
    def status(phase,**extra):
        _save_json(root/"public.json",dict(phase=phase,generation=g,device=str(dev),
                    elapsed_sec=round(time.monotonic()-t,1),group="C",**extra))
    d=root/("group_C/gen_%03d"%g);newpath=d/("v9_C_g%03d.pt"%g)
    if d.exists():raise ValueError("not a new stage")
    train=[];test=[];stats={}
    def enter(row):
        (test if row.held else train).append(row)
    for tag,record in zip((32,35),pl["inputs"],strict=True):
        staging=root.parent/record["train_campaign"];origin=staging/"group_C/gen_004"
        if (origin.resolve()!=origin or origin.parents[2]!=root.parent or
            sha(staging/"plan.json")!=record["train_plan"]):
            raise ValueError("foreign campaign")
        src=read(staging/"plan.json")
        if src["seed"]!=record["train_seed"] or any(pl[k]!=src[k]for k in
            ("engine","starts","generation","actor","weights","rho")):raise ValueError("incompatible replay")
        status("read_training_menus",data=tag)
        c,p,samples,labels,report=replay(origin,{**pl,**record,"phase":"path-margin/1"},g)
        if tag==32:
            schedule={n:c[n]for n in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
            graph=graph_for(origin/"wave",p,model,dev)
        support=0
        for s in samples:
            if not s.is_handoff and s.is_natural_student and len(s.legal)>1:
                enter(stamp(s,tag,"trust",int(s.old_logits.argmax()),2.0));support+=1
            elif s.is_handoff and s.visible_row in labels:
                # Preference for the whole observed response and its exit.
                # Never a claim about autonomous single-action effects.
                k,owner,depth,n,value=labels[s.visible_row]
                if s.parent_id!=owner:raise ValueError("wrong continuation")
                enter(stamp(s,tag,"chain",k,value/n))
        stats[str(tag)]=dict(ordinary=support,labels=len(labels),evidence=report)
    suffix=terminal(root.parent/"v9_campaign_42_finish",pl,p)
    # Reuse actual improvement over the baseline only; ties aren't rescues.
    from .counterrank import bind
    fit,held,report=bind(suffix,42)
    for s in fit+held:
        s.section="finish";s.best=s.intent;s.power=float(s.scale/s.required)
        s.held=reserve("rescues-42",s.parent_id-42_000_000)
        enter(s)
    stats["42"]=report
    for tag in LOCK:
        extra,stats[str(tag)]=ingest(root.parent,tag,pl,p)
        for s in extra:enter(s)
        print("evidence",tag,stats[str(tag)],flush=True)
    if {q.parent_id for q in train}&{q.parent_id for q in test}:raise ValueError("parent leakage")
    if not any(s.section=="spend" for s in train):raise ValueError("missing release data")
    stats.update(rows=len(train),held=len(test))
    status("group_C_train",menus=len(train))
    tr=learn(model,opt,graph,dev,train,test,pl)
    ok=readiness(tr)
    print("held",tr["untouched"],"fit",tr["trained"],"proceed",ok,flush=True)
    for pg in opt.param_groups:pg["lr"]=pl["lr"]
    model.eval().requires_grad_(False);model.invalidate_rule_cache()
    credit=dict(generation=g,group="C",parent_sha256=pl["weights"],parent_actor=pl["actor"],
        campaign_sha256=sha(root/"plan.json"),train=tr,weights_sha256=weights_sha256(model),
        support=stats,stage=pl["phase"],diagnostic_ok=ok,work_s=round(time.monotonic()-t,2),**schedule)
    if credit["weights_sha256"]==pl["actor"]:raise ValueError("unchanged weights")
    resource_guard.poll(True);d.mkdir(exist_ok=False,parents=True)
    _commit_generation(newpath,model,opt,credit)
    print("committed",credit["checkpoint_sha256"],flush=True)
    del train,test,opt,samples,graph
    restored,_=load_checkpoint(newpath,dev)
    resumed=torch.optim.AdamW(restored.parameters(),lr=pl["lr"],weight_decay=.01)
    _resume_generation(newpath,dev,restored,resumed,group="C",generation=g,
                       parent=pl["weights"],campaign=sha(root/"plan.json"))
    if weights_sha256(restored)!=credit["weights_sha256"] or not restored.cfg.opportunity_ledger:
        raise ValueError("new actor restore failed")
    print("restored",len(resumed.state),flush=True)
    del restored,resumed
    gc.collect();torch.cuda.empty_cache()
    if (root/"PAUSE_AFTER_COMMIT").exists():return
    report=dict(weights=credit["checkpoint_sha256"],diagnostic_ok=ok,support=sha(d/"summary.json"))
    if not ok:
        write(root/"outcome.json",report);status("rejected_training_screen");return
    status("group_C_eval")
    ref,_=load_checkpoint(path,dev);ref.eval().requires_grad_(False)
    if weights_sha256(ref)!=pl["actor"]:raise ValueError("wrong control")
    r=evaluate(root,d,d/"val",model,ref,dev,dll,pl,g,credit)
    pair={k:r[k] for k in ("improved","harmed","net","resolved","resolved_stratified_delta_ci95")}
    write(root/"outcome.json",dict(**report,pair=pair,paired=sha(d/"paired.json")))
    status("done",net=pair["net"],resolved=pair["resolved"])


if __name__=="__main__":main()
