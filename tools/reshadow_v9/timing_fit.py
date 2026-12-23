"""End-to-end causal treatment of timing. Nothing new is run at play time.

The pre-move decision is labelled only if a single change was enough in both
compatible futures. Later action menus belong to DIFFERENT states; compare
their paired suffixes in each state, never transplant a vote across them.
"""
from collections import defaultdict,Counter
import gzip
from types import SimpleNamespace as NS
from pathlib import Path
import argparse,time,gc
import numpy as np
import torch
from . import resource_guard,ladder
from .bridge_fit import read,sha,write,graph_for,ANCHOR,ROSTER
from .response_trial import replay
from .score_window import cache,reserve,scores
from .score_condition import basis,fold
from .timing_bank import join
from .wave_client import HandoffSample,collate_samples_to_batch
from .train_v9 import load_checkpoint,_resume_generation,_commit_generation,_save_json,train_epoch_on_samples
from .losses import V9LossConfig
from .paired_evidence import weights_sha256
from .carry_line import evaluate


def decisions(edges):
    terms=defaultdict(dict)
    for p,r,s in edges["arms"]:terms[p][r]=s
    rows=edges["rows"]
    links={}
    for plan in edges["plans"]:
        if not plan["right"]:continue
        a,b=plan["left"],plan["right"]
        p=plan["parent"];z=terms[p]
        if a[0]!=b[0] or rows[a[0]][0]!=p:raise ValueError("root changed")
        # Continuation after the first decision must belong to the actor.
        if all(sum(rows[i][-1]==1 for i in world)==1 for world in (a,b)):
            links[a[0]]=(z.get(8,z[5]),z[7],z.get(9,z[4]),z[6])
        # Only the actual last intervention enjoys autonomous continuation.
        for indices,actual,control in ((a,5,8),(b,4,9)):
            j=indices[-1]
            if rows[j][-1]==2:
                if rows[j][1]!=actual or j in links:raise ValueError("alias")
                links[j]=(z[actual],z[control],float("nan"),float("nan"))
    return links


def load_timing(stash,plan,protocol):
    if (stash.resolve()!=stash or sha(stash/"outcome.json")!=plan["timing_sha"]
        or sha(stash/"plan.json")!=plan["timing_plan"]):raise ValueError("unsealed study")
    q=read(stash/"outcome.json");info=read(stash/"plan.json")
    paths={"plan.json","runtime_v9.json","timing_links.json","timing_visible.gz",
            "wave/protocol.json","wave/models.json","wave/wave_accounting.json"}
    if (set(q["receipt"])!=paths or any(sha(stash/k)!=v for k,v in q["receipt"].items())
            or any(info[k]!=plan[k]for k in ("generation","actor","weights","campaign"))
            or info["intervention"]!="resource-futures/1" or q["parents"]!=info["starts"]):
        raise ValueError("study inputs changed")
    w=read(stash/"wave/protocol.json");m=read(stash/"wave/models.json")
    if (w["mode"]!="natural" or w["split"]!="train" or w["seed_domain"]!=0
            or w["roster_sha256"]!=ROSTER or w["seed"]!=info["seed"] or w["count"]!=q["parents"]
            or w["seed"]==protocol["seed"] or not w["resource_futures"] or not w["maturity"]
            or m["version"]!=info["generation"] or m["accepted_parent_prefix"]!=q["parents"]
            or m["weights"]["anchor"]!=m["weights"]["student"] or m["weights"]["student"]!=info["actor"]
            or m["weights"]["opponent"]!=ANCHOR
            or any(w[k]!=protocol[k]for k in ("graph_sha256","rule_tree_sha256"))):
        raise ValueError("not an independent train-only wave")
    cost=read(stash/"wave/wave_accounting.json")
    edges=read(stash/"timing_links.json")
    full,counts=join(cost,edges["rows"],edges["arms"])
    if (full!=edges or counts!=q["counts"] or q["rows"]!=len(edges["rows"])
            or cost["complete_prefix"]!=q["parents"]):
        raise ValueError("contrast mismatch")
    links=decisions(edges);result=[]
    keys="global_vec entity entity_rule event event_subject_rule event_target_rule legal subject target action_rule product_rule material_ptr material_idx old_logits".split()
    with gzip.open(stash/"timing_visible.gz","rb")as tape:
        for i,(p,r,s,t,a,b,l)in enumerate(edges["rows"]):
            v={k:np.load(tape,allow_pickle=False)for k in keys}
            z=v["old_logits"]
            if (len(z)!=len(v["legal"]) or not np.isfinite(z).all() or z.argmax()!=b
                    or not 0<=a<len(z) or a==b):raise ValueError("bad recorded action")
            if i not in links:continue
            u,y,ra,rb=links[i]
            result.append(HandoffSample(parent_id=p,version=info["generation"],k=l,arm_role=r,
                    seat=s,turn=t,a=a,b=b,is_handoff=True,is_natural_student=False,visible_row=i,
                    za=u,zb=y,redraw_a=ra,redraw_b=rb,**v))
        if tape.read(1)or len(result)!=len(links):raise ValueError("count mismatch")
    return result


def partitions(samples,free):
    """Split BEFORE whitening. Identical parent numbers across campaigns are unrelated."""
    fit=[];test=[]
    for s in samples:
        if not s.is_handoff or s.parent_id>=1000000:raise ValueError("not a contrast")
        (test if reserve("timing",s.parent_id) else fit).append(s)
    for s in free:
        if not s.is_natural_student or s.is_handoff or len(s.legal)<2:continue
        if not 0<=s.parent_id<1000000:raise ValueError("invalid trust parent")
        s.parent_id+=1000000
        (test if reserve("natural",s.parent_id) else fit).append(s)
    if set(s.parent_id for s in fit)&set(s.parent_id for s in test):raise ValueError("overlap")
    return fit,test


def round_rows(data,epoch):
    """One timing menu per affected parent per round, cyclic, independent of effect."""
    pool=defaultdict(list);batch=[]
    for s in data:
        if s.is_handoff:pool[s.parent_id].append(s)
        else:batch.append(s)
    for p,v in pool.items():
        v.sort(key=lambda s:(s.k,s.arm_role))
        batch.append(v[(p+epoch)%len(v)])
    return batch


def trust_basis(model,graph,dev,training):
    rows,v,err=cache(model,graph,dev,32,[s for s in training if not s.is_handoff],{})
    widths=torch.as_tensor([r[6]for r in rows],device=dev)
    key=torch.arange(len(rows),device=dev).repeat_interleave(widths,output_size=len(v))
    avg,rot,info=basis(NS(features=v,w=widths,row=key,table=rows))
    info.update(source_menus=len(rows),logit_error=err)
    return avg,rot,info,v[:256].clone()



class Tilt:
    """Change coordinates for one layer while all rule, memory and state layers also learn."""
    def __init__(self,head,mean,rot,lr):
        self.head=head;self.mean=mean;self.rot=rot
        self.d=torch.nn.Parameter(torch.zeros_like(head[0].weight))
        self.adapt=torch.optim.AdamW([self.d],lr=lr,weight_decay=.01)
        self.steps=0
    def forward(self,mod,args,v):
        with torch.autocast(device_type=args[0].device.type,enabled=False):
            return v+(((args[0].float()-self.mean)@self.rot)@self.d.T).to(v.dtype)
    def loss(self,out,sub):
        self.adapt.zero_grad(set_to_none=True)
        y=out["logits"].float();dev=y.device
        weights=[];win=[];floors=[]
        for s in sub:
            d=ladder.condition(s)if s.is_handoff else 0.
            best=int(s.old_logits.argmax())
            if s.is_handoff and best!=s.b:raise ValueError("bad old action")
            keep=d<=0
            pick=best if keep else s.a
            gap=float(s.old_logits[best]-np.partition(s.old_logits,-2)[-2])
            win.append(pick);floors.append(min(.025,gap)if d==0 else .05)
            weights.append(abs(d)if d else .16)
        tgt=torch.tensor(win,device=dev)
        diff=y.gather(1,tgt[:,None]).squeeze(1)-y.scatter(1,tgt[:,None],-torch.inf).amax(1)
        missed=(torch.tensor(floors,device=dev)-diff).relu()
        return 2.*(torch.tensor(weights,device=dev)*torch.nn.functional.smooth_l1_loss(
                   missed,torch.zeros_like(missed),beta=.05,reduction="none")).mean()
    def clip_ok(self):
        return self.d.grad is not None and bool(torch.isfinite(torch.nn.utils.clip_grad_norm_([self.d],1.)))
    def step(self):
        self.adapt.step();self.steps+=1


@torch.no_grad()
def screen(model,graph,dev,rows,check=False):
    """Count opportunities by treatment; no benefit assigned to a third choice."""
    model.eval();model.invalidate_rule_cache()
    votes=Counter(natural=0,drift=0,improve=0,harm=0,other=0,net=0.)
    records=defaultdict(list);chunks=[]
    def flush():
        pack=collate_samples_to_batch(chunks,device=dev,spec=model.spec)
        logits=model(graph,pack,use_rule_cache=True)["logits"].float()
        if not logits[pack.legal_valid].isfinite().all():raise ValueError("nonfinite")
        if check and not (logits-pack.old_logits.float())[pack.legal_valid].abs().max()<=.001:
            raise ValueError("timing old logits do not agree")
        for s,choice in zip(chunks,logits.argmax(1).tolist(),strict=True):
            old=int(s.old_logits.argmax())
            if not s.is_handoff:
                votes["natural"]+=1;votes["drift"]+=int(choice!=old)
                continue
            d=float(ladder.condition(s))
            key=("root_"if s.k==1 else "release_")
            votes[key+"rows"]+=1
            votes[key+"opportunity"]+=int(d>0)
            if choice==s.a:
                votes["improve"]+=int(d>0);votes["harm"]+=int(d<0)
                votes[key+"change"]+=1;votes[key+"net"]+=d
            elif choice!=old:votes["other"]+=1
            records[s.parent_id].append(d if choice==s.a else 0.)
        chunks.clear()
    for s in sorted(rows,key=lambda j:len(j.legal)):
        if chunks and (len(chunks)>=32 or (len(chunks)+1)*len(s.legal)>8192):flush()
        chunks.append(s)
    if chunks:flush()
    votes["net"]=sum(sum(v)/len(v)for v in records.values())
    votes["parents"]=len(records)
    model.invalidate_rule_cache()
    return dict(votes)


def learn(model,opt,graph,dev,train,test,pl):
    # Screen all records once for actor mismatch; thresholds never see held results.
    screen(model,graph,dev,[s for s in train+test if s.is_handoff],True)
    avg,rot,stats,probe=trust_basis(model,graph,dev,train)
    head=model.action_scorer.score_head;cap=model.action_scorer.softcap
    aux=Tilt(head,avg,rot,pl["tilt_lr"])
    for pg in opt.param_groups:pg["lr"]=pl["lr"]
    curve=[];seed=pl["seed"]
    hook=head[0].register_forward_hook(aux.forward)
    torch.manual_seed(seed)
    try:
        for epoch in range(pl["rounds"]):
            rows=round_rows(train,epoch)
            cfg=V9LossConfig(eta=.45,wdl_weight=.2,kl_weight=.35,event_weight=.07,family_anchor_weight=.6)
            step=train_epoch_on_samples(model,opt,graph,rows,dev,cfg,batch_size=32,
                    epochs=1,amp_bf16=True,max_updates=320,max_action_budget=12288,
                    seed=seed+epoch,paired_response=aux)
            if (step["skipped_nonfinite"] or step["steps"]>=320 or step["pair_samples"]!=sum(s.is_handoff for s in rows)
                or any(step["grad_norms_mean"].get(k,0)<=0 for k in ("rule_program","event_memory","state_layers","action_scorer"))):
                raise ValueError(("incomplete training",step))
            curve.append(step)
            print("epoch",epoch+1,step["steps"],step["pair_samples"],step["l_kl"],flush=True)
        with torch.no_grad():expected=scores(head,probe,cap)
    finally:hook.remove()
    selected=fold(head,aux.d.detach(),avg,rot)
    with torch.no_grad():
        head.load_state_dict(selected.state_dict())
        err=float((scores(head,probe,cap)-expected).abs().amax())
        if not err<=1.e-4 or aux.steps!=sum(q["steps"]for q in curve):
            raise ValueError("score changed at fold")
    slots=sum(int(opt.state.pop(p,None)is not None)for p in head[0].parameters())
    opt.zero_grad(set_to_none=True)
    trained=screen(model,graph,dev,train)
    untouched=screen(model,graph,dev,test)
    return dict(steps=aux.steps,skipped_nonfinite=0,gen_lr=pl["lr"],epochs=curve,
            conditioning=stats,cleared_slots=slots,fold_error=err,trained=trained,untouched=untouched)


def readiness(tr):
    v=tr["untouched"]
    return (tr["trained"]["net"]>0 and v["net"]>0 and v["improve"]>=2 and
            v["natural"]>100 and v["drift"]*20<=v["natural"])


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();root=args.out.resolve();pl=read(root/"plan.json");dll=args.dll
    g=pl["generation"]+1
    if (root!=args.out or sha(dll)!=pl["engine"] or pl["phase"]!="timed/1" or g!=4 or
        len(pl["inputs"])!=1 or pl["rounds"]!=3 or pl["tilt_lr"]!=.00007 or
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
    record=pl["inputs"][0];key=record["train_campaign"]
    staging=root.parent/key;origin=staging/"group_C/gen_004"
    if (origin.resolve()!=origin or origin.parents[2]!=root.parent or
        sha(staging/"plan.json")!=record["train_plan"]):
        raise ValueError("foreign campaign")
    src=read(staging/"plan.json")
    if (src["seed"]!=record["train_seed"] or any(pl[k]!=src[k]for k in
            ("engine","starts","generation","actor","weights","lr","rho"))):
        raise ValueError("incompatible replay")
    status("read_training_menus")
    c,p,samples,_,_=replay(origin,{**pl,**record,"phase":"path-margin/1"},g)
    schedule={n:c[n]for n in ("next_k_grid","next_k_weights","next_dependency_weights","next_cell_weights")}
    graph=graph_for(origin/"wave",p,model,dev)
    pairs=load_timing(root.parent/"v9_campaign_40_timing",pl,p)
    free=[s for s in samples if s.is_natural_student and not s.is_handoff and len(s.legal)>1]
    train,test=partitions(pairs,free)
    stats=dict(timing=len(pairs),natural=len(free),timing_sha=pl["timing_sha"],
        train_menus=len(train),test_menus=len(test),replay_sha=c["replay_sha256"])
    print("support",len(opt.state),stats["timing"],stats["natural"],len(train),len(test),flush=True)
    if not train or not test or not pairs:raise ValueError("empty trial")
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
