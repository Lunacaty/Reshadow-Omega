"""Longitudinal plan admission, separate from executing the conditional
policy. The only promotion evidence is a new autonomous natural split.
"""
from collections import Counter
from pathlib import Path
from dataclasses import replace
import argparse,torch,numpy as np,time,gc
import torch.nn.functional as F
from . import resource_guard
from .episode_course import origin,ACTOR,WEIGHTS
from .bridge_fit import graph_for,read,write,sha
from .model import ReshadowV9Model
from .contract_plan import K
from .slate_evidence import build,targets
from .option_learning import optimizer
from .train_v9 import _save_json,_commit_generation,_resume_generation,load_checkpoint,_build_adaptive_batches
from .wave_client import run_v9_wave,collate_samples_to_batch
from .paired_evidence import weights_sha256
from .bridge_trial import report

def upgrade(anchor,device):
    if anchor.cfg.option_count:raise ValueError("must inherit plain 30/G3")
    net=ReshadowV9Model(replace(anchor.cfg,option_count=K,route_contract=True),spec=anchor.spec).to(device)
    init=net.state_dict();old=anchor.state_dict()
    if set(old)!={k for k in init if not k.startswith("options.")}:raise ValueError("incompatible parent")
    net.load_state_dict({**init,**old},strict=True)
    return net

def packet(net,graph,rows,device,rng=None):
    b=collate_samples_to_batch(rows,device=device,spec=net.spec)
    last=torch.as_tensor([s.last for s in rows],device=device,dtype=torch.long)
    if rng is not None:
        last=torch.where(torch.as_tensor(rng.random(len(rows))>.3,device=device),last,-1)
    return b,net(graph,b,use_rule_cache=not net.training,previous_option=last)

@torch.no_grad()
def walk(paths,net,graph,dev):
    net.eval();net.invalidate_rule_cache()
    for seq in paths:
        for s in seq:s.last=-1
    for j in range(max(map(len,paths),default=0)):
        alive=[g for g in paths if len(g)>j]
        for i in range(0,len(alive),32):
            item=alive[i:i+32];pack=[g[j]for g in item]
            _,y=packet(net,graph,pack,dev)
            for p,z in zip(item,y["option"].tolist(),strict=True):
                if len(p)>j+1:p[j+1].last=int(z)

def criterion(b,y,rows,scale):
    def obs(a,typ=torch.float32):return torch.tensor([getattr(s,a)for s in rows],dtype=typ,device=b.legal.device)
    z=obs('route',torch.long);a=obs('a',torch.long);other=obs('original',torch.long)
    ix=torch.arange(len(rows),device=z.device);weight=obs('weight')/scale
    logits=y["conditional"][ix,:,z]
    worker=F.cross_entropy(logits,a,reduction="none")*obs('exec')
    # This is not a label for the selected route's observations alone. Both
    # labels refer to matched terminal results: full-vs-flat at the common
    # start; full-vs-same-first at their first later exactly matched divergence.
    score=y["manager"][ix,z]
    target=obs('est')
    active=obs('gate')*(z>0)
    mse=F.smooth_l1_loss(score,target*.58,beta=.13,reduction="none")*active
    # Favor doing nothing until tied/unfavorable plans score BELOW zero.
    abstain=((target<=0).float()*F.softplus((score+.07)*5)
             +(target>0).float()*F.softplus((.085-score)*5))*(active/5)
    guess=(logits[ix,a]-logits[ix,other])-(y["anchor"][ix,a]-y["anchor"][ix,other])
    separation=(a!=other).float()*(z>0)*F.softplus(.25-guess)*obs('exec')
    orig=b.old_logits.float().masked_fill(~b.legal_valid,-1e4)
    keep=F.kl_div(F.log_softmax(y["anchor"],-1),F.softmax(orig,-1),reduction="none").sum(-1)*obs("kl")
    # All unknown competitors remain near the defer threshold rather than
    # being labelled losses. This limits optimistic unseen choices.
    rest=~F.one_hot(z,K)[:,1:].bool()
    trust=(F.relu(y["initial_net"]+.025).square()*rest).sum(1)*active
    terms=torch.stack([(weight*q).sum()for q in (worker,mse,abstain,separation,keep,trust)])
    return terms@terms.new_tensor([.45,1.3,.95,.35,.8,1.5]),terms.detach()

@torch.no_grad()
def held_run(groups,tape,net,graph,dev):
    rows,paths=targets(groups,tape)
    walk(paths,net,graph,dev)
    stats=Counter()
    for label,full,l,s,r in groups:
        parent,f,kind,net_gain,continued,strict,o,bid,marks,terminal=label
        p=[tape[i]for i in full["ids"][f:]]
        b,y=packet(net,graph,[p[0]],dev)
        q=y["conditional"][0,:,kind]
        true=p[0].a;old=p[0].b
        c=int(y["option"][0]);pick=int(y["logits"][0].argmax())
        stats["n"]+=1;stats["positive"]+=net_gain>0;stats["conditional_correct"]+=q.argmax().item()==true
        stats["accepted"]+=c==kind and pick==true;stats["change"]+=pick!=old
        stats["won_admissions"]+=c==kind and pick==true and net_gain>0
        stats["bad_admissions"]+=c==kind and pick==true and net_gain<=0
        if len(marks)>1 and p[-1].turn>p[0].turn:
            with torch.no_grad():
                ok=0;cond=0
                for j in marks:
                    row=p[j-f]
                    b,y=packet(net,graph,[row],dev)
                    ok+=int(y["logits"].argmax())==row.a
                    cond+=int(y["conditional"][0,:,kind].argmax())==row.a
                stats["multi"]+=1;stats["all_conditioned"]+=cond==len(marks);stats["all_live"]+=ok==len(marks)
    return dict(stats)

def main(out,dll):
    pl=read(out/"plan.json");campaign=sha(out/"plan.json")
    if not(out.resolve()==out and sha(dll)==pl["engine"]and torch.cuda.is_available()and
            pl["type"]=="contract/1"and pl["source"]==WEIGHTS and not(out/"val").exists() and
            1<=pl["epochs"]<=3 and pl["starts"]>=272):raise ValueError("unexpected contract campaign")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    def status(phase,**fields):
        _save_json(out/"public.json",dict(phase=phase,**fields))
        print(phase,fields,flush=True)
    src=out.parent/"v9_campaign_79_slate"
    train,held,tape,p,stats=build(src,pl["slate"])
    status("collect-evidence",**stats)
    # Hypothesis: at least a few independently paired early routes really
    # reached a payoff not found by the exact same opening action alone.
    # Otherwise there is no longitudinal target to train and no GPU spend.
    if (stats["ast_specific"]<20 or stats["positive_continuation"]<6 or stats["positive"]<10 or len(held)<15):
        rec=dict(state="no_support",source=pl["slate"],sample=stats)
        write(out/"outcome.json",rec);status("done",**rec);return
    batch,episodes=targets(train,tape);status("target",records=len(batch))
    torch.manual_seed(pl["seed"]);rng=np.random.default_rng(pl["seed"]);tic=time.monotonic()
    old=origin(out.parent,dev).eval().requires_grad_(False)
    net=upgrade(old,dev);opt=optimizer(net,pl)
    graph=graph_for(src/"wave",p,net,dev)
    with torch.no_grad():
        b,y=packet(net.eval(),graph,batch[:24],dev)
        drift=(y["logits"]-b.old_logits)[b.legal_valid].float().abs().max().item()
        if not np.isfinite(drift)or drift>.005:raise ValueError("nonneutral base")
    steps=0
    summarize=[]
    for epoch in range(pl["epochs"]):
        if epoch:walk(episodes,net,graph,dev)
        net.train();net.invalidate_rule_cache()
        sums=torch.zeros(6,device=dev);part=0
        for rows in _build_adaptive_batches(batch,pl["batch"],8500,rng):
            resource_guard.poll();opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                b,y=packet(net,graph,rows,dev,rng)
                loss,terms=criterion(b,y,rows,pl["batch"])
            loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),.75,error_if_nonfinite=True)
            opt.step();sums+=terms;steps+=1;part+=1
        summarize.append((sums/max(part,1)).tolist());status("train",steps=steps,epoch=epoch+1,loss=summarize[-1])
    net.eval().requires_grad_(False)
    h=weights_sha256(net)
    ck=out/"model/v9.pt";ck.parent.mkdir()
    rec=dict(group="contract",generation=4,parent_sha256=WEIGHTS,campaign_sha256=campaign,weights_sha256=h,
             source=pl["slate"],sample=stats,train=dict(steps=steps,metrics=summarize),initial_error=drift)
    _commit_generation(ck,net,opt,rec)
    diag=held_run(held,tape,net,graph,dev);write(out/"held.json",diag)
    del net,opt,batch,episodes,train,held,tape,graph,rows,b,y
    gc.collect()
    model,_=load_checkpoint(ck,dev);recovered=optimizer(model,pl)
    if _resume_generation(ck,dev,model,recovered,group="contract",generation=4,parent=WEIGHTS,campaign=campaign)!=rec or not recovered.state:
        raise ValueError("not resumable")
    del recovered
    write(out/"locked.json",dict(source=pl["slate"],diagnostic=diag,weights=h,resume_sha256=sha(ck)))
    status("natural-validation",starts=pl["starts"],diag=diag)
    wave,_=run_v9_wave(["dotnet",str(dll)],out/"val",model,dev,opponent_model=old,
        mode="natural",split="val",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],
        workers=pl["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,amp_bf16=False,
        max_action_budget=12288,engine_lock=out/"runtime_v9.json",record_natural_steps=False)
    assert not wave.samples and wave.cost["option_policy"]["parents"]==pl["starts"]
    result=report(out/"val",pl["starts"],h,ACTOR)
    result.update(trial="contract",sample=stats,held=diag,steps=steps,seconds=round(time.monotonic()-tic,1),
                  checkpoint=sha(ck),selector=wave.cost["option_policy"])
    write(out/"outcome.json",result);status("done",net=result["net"],resolved=result["resolved"])
if __name__=="__main__":
    g=argparse.ArgumentParser();g.add_argument("--out",type=Path,required=True);g.add_argument("--dll",type=Path,required=True)
    a=g.parse_args();main(a.out,a.dll)
