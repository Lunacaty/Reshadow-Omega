"""Budget-matched optimizer over a separately frozen collection. No blind rows in the dataset."""
import argparse
from collections import Counter
from pathlib import Path
import hashlib
import json
import shutil
import time
import torch
from torch.utils.data import DataLoader,RandomSampler
from tools.reshadow_v8.train_v8 import (V8SampleDataset, collate_v8_batch, train_v8_epoch,
    eval_v8_split, save_v8_checkpoint, load_v8_checkpoint)
from tools.reshadow_v8.model import ReshadowV8Model,V8ModelConfig
from tools.reshadow_v8.schema import (V8RuleBank, V8Sample, expand_verified_paths,
    split_and_verify_no_leakage, verify_rule_compatibility)


def digest(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def write(p,obj):
    temp=p.with_suffix(".part")
    temp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n")
    temp.replace(p)


def run():
    p=argparse.ArgumentParser()
    p.add_argument("--job",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--seed",type=int,default=819202)
    p.add_argument("--generation",type=int,default=1)
    p.add_argument("--init",type=Path)
    p.add_argument("--epochs",type=int,default=4)
    p.add_argument("--steps",type=int,default=96)
    p.add_argument("--practice",choices=("all","natural"),default="all")
    p.add_argument("--batch",type=int,default=48)
    p.add_argument("--dim",type=int,default=192)
    p.add_argument("--heads",type=int,default=6)
    p.add_argument("--lr",type=float,default=0.0003)
    a=p.parse_args()
    torch.set_num_threads(1)
    if not torch.cuda.is_available():raise RuntimeError("missing requested CUDA device")
    if min(a.batch,a.steps,a.epochs,a.generation)<=0: raise ValueError("invalid experiment budget")
    if shutil.disk_usage(a.out.parent).free < 2_000_000_000:raise OSError("low scratch")
    device=torch.device("cuda")
    torch.cuda.set_per_process_memory_fraction(0.44)
    torch.manual_seed(a.seed)
    torch.set_float32_matmul_precision("high")
    gen=a.out/f"gen_{a.generation:03d}"
    gen.mkdir(parents=True)
    j=a.job
    indata=a.source/"data"
    meta=json.loads((a.source/"collected.json").read_text())
    if (digest(indata/"samples.jsonl")!=meta["samples"] or
            digest(indata/"rule_index.json")!=meta["rules"] or
            meta["roster"]!="F3A7B2DA242E05ECB2BD06F3D64E5F1E75C4BA0AEE9CCBD094D7642EB4CA9A22"):
        raise ValueError("incomplete or untrusted collection")
    tag=dict(practice=a.practice,seed=a.seed,generation=a.generation,epochs=a.epochs,steps=a.steps,batch=a.batch,
             dim=a.dim,heads=a.heads,lr=a.lr,collection=digest(a.source/"collected.json"),
             source=a.source.parent.name,release=digest("files.sha256"),init=digest(a.init) if a.init else None,
             algorithm="V8.3-exact-public-pairs",device=str(device),torch=str(torch.__version__),
             arch="zero initialized history + random parameters" if a.init is None else "frozen student continuation")
    write(gen/"budget.json",tag)
    print("FROZEN",tag,flush=True)
    counter=json.loads((indata/"collection_accounting.json").read_text())
    start=time.monotonic()
    def progress(phase,step,loss=None):
        q=dict(generation=a.generation,phase=phase,roots=step,requested=a.epochs*a.steps,
               snapshots=int(phase=="done"),batches=step,**{k:counter.get(k,0) for k in
                  ("TrainableExecSamples","TrainableSelectSamples","ValidPairsTotal","TruncatedRoots","ConditionalSucceeded")})
        if loss is not None:q["loss"]=loss
        write(j/"public.json",q)
    progress("freeze",0)
    bank=V8RuleBank.from_json(indata/"rule_index.json")
    records=[]; by_pair={}; by_parent={}; observed=Counter()
    with (indata/"samples.jsonl").open() as f:
        for line in f:
            raw=json.loads(line)
            sp=raw["split"]
            if sp not in ("train","val","blind_test"):raise ValueError("invalid split")
            if (by_pair.setdefault(raw["deck_pair_hash"],sp)!=sp or by_parent.setdefault(raw["parent_game"],sp)!=sp):
                raise ValueError("split leakage")
            observed[sp]+=1
            if sp=="blind_test":continue
            records.append(V8Sample.from_dict(raw))
    if min(observed[k] for k in ("train","val","blind_test"))<1:raise ValueError("empty split")
    if any(x.contract_version!="v8.1-before-action" for x in records):raise ValueError("missing timing contract")
    tr,va,blind=split_and_verify_no_leakage(records)
    if blind or not any(x.status=="verified" and x.evidence_kind=="natural_paired"
                       and x.comparison_kind=="whole_plan" and x.exec_label_valid and not x.used_fallback
                       and x.full_plan_completed and abs(x.delta or 0.0)>0 for x in tr):
        raise RuntimeError("no complete nonzero train routes or accidental blind labels")
    if a.practice=="natural":
        tr=[x for x in tr if x.evidence_kind!="conditional_practice"]
    ts=V8SampleDataset(expand_verified_paths(tr),bank,allowed_splits=("train",))
    vs=V8SampleDataset(expand_verified_paths(va),bank,allowed_splits=("val",))
    valid=DataLoader(vs,batch_size=a.batch,shuffle=False,collate_fn=collate_v8_batch)
    if a.init:
        model,old=load_v8_checkpoint(a.init,device)
        verify_rule_compatibility(bank,records,ckpt_meta=old)
    else:
        verify_rule_compatibility(bank,records)
        model=ReshadowV8Model(V8ModelConfig(d_model=a.dim,n_heads=a.heads)).to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=a.lr,weight_decay=1e-2)
    if a.init:
        opt.load_state_dict(torch.load(a.init,map_location=device,weights_only=True)["optimizer_state"])
        for group in opt.param_groups:group["lr"]=a.lr
    initial={k:p.detach().cpu().clone() for k,p in model.named_parameters()}
    print("CUDA",torch.cuda.get_device_name(), "splits",dict(observed),"expanded",len(ts),len(vs),flush=True)
    history=[]
    progress("train",0)
    for epoch in range(a.epochs):
        sam=RandomSampler(ts,replacement=False,num_samples=a.steps*a.batch,
                          generator=torch.Generator().manual_seed(a.seed+epoch*101))
        loader=DataLoader(ts,batch_size=a.batch,sampler=sam,collate_fn=collate_v8_batch)
        def run_batches():
            for b,inputs in enumerate(loader):
                if b%8==0:
                    progress("train",epoch*a.steps+b,history[-1]["loss"] if history else None)
                    print("STEP",epoch*a.steps+b,"elapsed",round(time.monotonic()-start,1),flush=True)
                yield inputs
        metrics=train_v8_epoch(model,bank,run_batches(),opt,device,use_amp=False)
        if metrics["updates"]!=a.steps:raise ValueError("optimizer count mismatch")
        model.invalidate_rule_cache()
        metrics["epoch"]=epoch+1
        metrics["val"]=eval_v8_split(model,bank,valid,device)
        history.append(metrics)
        write(gen/"history.json",history)
        progress("train",(epoch+1)*a.steps,metrics["loss"])
        print("[V8-step]",json.dumps(metrics),flush=True)
        print(f"[V8-Train] epoch={epoch+1}/{a.epochs} train_n={len(ts)} val_n={len(vs)} blind_n={observed['blind_test']} "
              f"loss={metrics['loss']:.4f} build={metrics['l_build']:.4f} exec={metrics['l_exec']:.4f} select={metrics['l_select']:.4f}",flush=True)
    if not any(x["pair_witnesses"] for x in history) or not any(x["first_preferences"] for x in history):
        raise ValueError("missing public pair or first divergence targets")
    if any(not torch.isfinite(p).all() for p in model.parameters()):raise FloatingPointError("non-finite parameters")
    moved={name:float((p.detach().cpu()-initial[name]).norm()) for name,p in model.named_parameters()}
    if min(moved[k] for k in ("opening_query.0.weight","pair_left.weight","selector_head.0.weight","exec_query.0.weight"))<=0:
        raise RuntimeError("no update in an active head")
    progress("freeze",a.steps*a.epochs,history[-1]["loss"])
    checkpoint=gen/f"v8_gen{a.generation:03d}.pt"
    save_v8_checkpoint(checkpoint,model,opt,dict(input_contract="observable-slots-v8.3",rules_hash=bank.rules_hash,
        parent_rules_hash=bank.rules_hash,rule_namespace="kernel_v3",history=history,protocol=tag,split_counts=dict(observed)))
    check,checkmeta=load_v8_checkpoint(checkpoint,"cpu")
    verify_rule_compatibility(bank,None,ckpt_meta=checkmeta)
    if any(not torch.equal(p.detach().cpu(),check.state_dict()[k]) for k,p in model.state_dict().items()):
        raise ValueError("checkpoint replay mismatch")
    write(gen/"manifest.json",dict(model=digest(checkpoint),rules=meta["rules"],protocol=tag,
        updates=a.epochs*a.steps,parameters=sum(p.numel() for p in model.parameters()),
        param_movement=moved,elapsed=time.monotonic()-start,peak_vram=torch.cuda.max_memory_allocated(),
        expanded_train_rows=len(ts),expanded_val_rows=len(vs),blind_used=0))
    (a.out/"v8_progress.jsonl").write_text(json.dumps(dict(model=digest(checkpoint),generation=a.generation,updates=a.steps*a.epochs))+"\n")
    print("COMMITTED",digest(checkpoint),flush=True)
    progress("done",a.steps*a.epochs,history[-1]["loss"])


if __name__=="__main__":
    run()

