"""Two equal cold-start single actors. The only treatment is supervision of
the within-turn and cross-turn intent/effect readouts. New paired natural
validation uses a third, fixed opposing seat. No tactical module at inference.
"""
from pathlib import Path
from collections import defaultdict
import argparse,time,hashlib,gc
import torch
import torch.nn.functional as F
import numpy as np
from . import resource_guard
from .model import ReshadowV9Model,V9ModelConfig
from .bridge_fit import sha,write,read,actor,ANCHOR,graph_for
from .bridge_trial import report
from .passage_data import BASE,START,prepare
from .paired_evidence import weights_sha256
from .train_v9 import _save_json,_commit_generation,_resume_generation,load_checkpoint
from .wave_client import run_v9_wave,collate_samples_to_batch
from .train_v9 import _build_adaptive_batches

def fresh(dev,seed):
    torch.manual_seed(seed)
    m=ReshadowV9Model(V9ModelConfig(rule_format="tree-v1",decision_cross=True,passage=True)).to(dev)
    class Shared:
        def state_dict(self):
            return {k:v for k,v in m.state_dict().items() if not k.startswith("passage.")}
    if weights_sha256(Shared())!=START:raise ValueError("initial network differs from source")
    return m

def objectives(batch,output,rows):
    scores=output["logits"].float().masked_fill(~batch.legal_valid,-1e4)
    dev=scores.device
    actions=torch.tensor([s.a for s in rows],device=dev)
    focus=torch.arange(len(rows),device=dev)
    p=F.cross_entropy(scores,actions,reduction='none')
    segments=torch.as_tensor(np.stack([s.effect for s in rows]),device=dev)
    future=torch.tensor([s.later for s in rows],device=dev,dtype=torch.float32)
    mask=torch.stack((torch.ones_like(future),future),-1)
    key=output["intent"]
    actual=output["future"][focus,actions]
    def cost(x):
        losses=F.binary_cross_entropy_with_logits(x,segments,reduction="none").view(len(rows),2,-1).mean(-1)
        return (losses*mask).sum(-1)/mask.sum(-1)
    return p,(cost(key)+cost(actual))*.5

@torch.no_grad()
def follow(net,graph,held,dev,initial=False):
    net.eval();net.invalidate_rule_cache()
    tracks=defaultdict(list);err=0.
    for rows in _build_adaptive_batches(held,64,10000,np.random.default_rng(194)):
        resource_guard.poll()
        b=collate_samples_to_batch(rows,device=dev,spec=net.spec)
        scores=net(graph,b,use_rule_cache=True)["logits"].float()
        if not torch.isfinite(scores[b.legal_valid]).all():raise ValueError("invalid logits")
        if initial:
            err=max(err,float((scores-b.old_logits)[b.legal_valid].abs().max()))
        for s,pick in zip(rows,scores.masked_fill(~b.legal_valid,-1e4).argmax(1).tolist(),strict=True):
            tracks[s.parent_id,s.arm_role].append((s.step,s.turn,pick==s.a))
    if initial and err>.002:raise ValueError(f"drift at neutral initialization: {err}")
    # Offline agreement on untrained parents, not self-driven completion.
    chains=multi=prefixes=hit=0
    for ordered in tracks.values():
        seq=sorted(ordered);hit+=sum(g for _,_,g in seq)
        if len(seq)>=5 and len({t for _,t,_ in seq})>=2:
            multi+=1;prefixes+=all(g for _,_,g in seq[:5])
            chains+=all(g for _,_,g in seq)
    return dict(total=len(held),imitation=hit,series=multi,prefix5=prefixes,all=chains,drift=err if initial else None)

def main(out,dll):
    time0=time.monotonic()
    pl=read(out/"plan.json");campaign=sha(out/"plan.json")
    if (out!=out.resolve() or not torch.cuda.is_available() or sha(dll)!=pl["engine"] or
        pl["intervention"]!="passage/1" or pl["source"]!=BASE or pl["starts"]%96 or
        pl["coefficient"]<=0 or (out/"val").exists() or (out/"locked.json").exists()):
        raise ValueError("wrong runtime")
    dev=torch.device("cuda:0")
    resource_guard.configure(out,dev)
    src=out.parent/"v9_campaign_68_book"
    def status(phase,**data):
        rec=dict(phase=phase,elapsed=round(time.monotonic()-time0,1),**data)
        _save_json(out/"public.json",rec)
        print(rec,flush=True)
        if (out/"PAUSE_AFTER_COMMIT").exists():raise SystemExit("owner pause")
    status("read")
    train,held,proto=prepare(src)
    roots=len({s.parent_id for s in train})
    if not (train and held and abs(sum(s.mass for s in train)-roots)<1e-5):raise ValueError("unequal exposure")
    status("prepare",train=len(train),held=len(held),roots=roots)
    schedule=[]
    rng=np.random.default_rng(pl["shuffle"])
    for epoch in range(pl["epochs"]):
        schedule.append(_build_adaptive_batches(train,pl["batch"],10000,rng))
    order=hashlib.sha256(repr([[[s.step for s in chunk]for chunk in epoch] for epoch in schedule]).encode()).hexdigest()
    initial=None;models={};receipts={}
    # Every original start contributes the same mass across winning options.
    # Fixed normalization, not normalization separately by trajectory length twice.
    scale=len(train)/(roots*pl["batch"])
    anchor=actor(out.parent,dev)
    for name,aux in (("flat",0.),("plan",pl["coefficient"])):
        net=fresh(dev,pl["init_seed"])
        graph=graph_for(src/"wave",proto,net,dev)
        before=weights_sha256(net)
        if initial is None:
            initial=before
            first=follow(net,graph,train[:min(64,len(train))],dev,initial=True)
            status("common",zero_error=first["drift"],sha=initial,steps=sum(map(len,schedule)))
        if before!=initial:raise ValueError("unequal initialization")
        opt=torch.optim.AdamW(net.parameters(),lr=pl["lr"],weight_decay=.01)
        net.train();net.invalidate_rule_cache()
        torch.manual_seed(pl["shuffle"])
        steps=0
        logs=[]
        for i,epoch in enumerate(schedule):
            stat=torch.zeros(2,device=dev)
            for rows in epoch:
                resource_guard.poll()
                b=collate_samples_to_batch(rows,device=dev,spec=net.spec)
                opt.zero_grad(set_to_none=True)
                with torch.autocast("cuda",dtype=torch.bfloat16):
                    v=net(graph,b,use_rule_cache=False)
                a,z=objectives(b,v,rows)
                w=torch.tensor([scale*s.mass for s in rows],device=dev)
                losses=torch.stack(((a*w).sum(),(z*w).sum()))
                loss=losses[0]+aux*losses[1]
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
                opt.step();steps+=1
                stat+=losses.detach()
                del b,v,a,z,loss
            logs.append((stat*pl["batch"]/len(train)).tolist())
            status("epoch",arm=name,epoch=i+1,steps=steps,stats=logs[-1])
        check=follow(net,graph,held,dev)
        record=dict(group=name,generation=1,parent_sha256=START,campaign_sha256=campaign,
            source=BASE,initial=initial,order=order,coefficient=aux,held=check,
            train=dict(steps=steps,roots=roots,menus=len(train),log=logs),
            weights_sha256=weights_sha256(net))
        path=out/name/"v9.pt"
        path.parent.mkdir()
        _commit_generation(path,net,opt,record)
        del opt,graph,net
        gc.collect()
        restored,_=load_checkpoint(path,dev)
        optimizer=torch.optim.AdamW(restored.parameters(),lr=pl["lr"])
        saved=_resume_generation(path,dev,restored,optimizer,group=name,generation=1,parent=START,campaign=campaign)
        if not optimizer.state or saved!=record or weights_sha256(restored)!=record["weights_sha256"]:
            raise ValueError("reload failed")
        del optimizer
        models[name]=restored.eval().requires_grad_(False)
        receipts[name]=record
        status("commit",arm=name,held=check,sha=record["weights_sha256"],steps=steps)
    flat,plan=[receipts[k]["weights_sha256"]for k in ("flat","plan")]
    if flat==plan or weights_sha256(anchor)!=ANCHOR:raise ValueError("bad arms")
    write(out/"locked.json",dict(arms=receipts,reference=ANCHOR,trial=pl))
    status("bare",parents=pl["starts"])
    res,_=run_v9_wave(["dotnet",str(dll)],out/"val",models["plan"],dev,opponent_model=anchor,
        bare_comparator=models["flat"],mode="natural",split="val",seed=pl["seed"],count=pl["starts"],
        lanes=pl["lanes"],workers=pl["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,
        amp_bf16=False,max_action_budget=12288,engine_lock=out/"runtime_v9.json",record_natural_steps=False)
    if res.samples:raise RuntimeError("validation rows escaped")
    summary=report(out/"val",pl["starts"],plan,flat,opponent_hash=ANCHOR)
    summary["seconds"]=round(time.monotonic()-time0,1)
    summary["lock"]=sha(out/"locked.json")
    write(out/"outcome.json",summary)
    status("complete",delta=summary["net"],completed=summary["resolved"])
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--dll",required=True,type=Path)
    cmd=ap.parse_args()
    main(cmd.out,cmd.dll)
