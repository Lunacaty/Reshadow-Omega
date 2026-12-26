"""Online matched one-decision interventions from natural openings.

Each pair shares the same grid cell and initial engine seed. Before any game,
sample a focal seat and an ordinal among its non-forced decisions. Both seats
follow the same frozen greedy public actor everywhere except at the sampled
decision in arm B, where a different legal action is tried. No agent sees a
sibling, an opponent memory, a shuffle, or any downstream return.

Only after both games finish do we check matched observable prefixes and regress
a bounded displacement of the alternative-vs-reference logit gap. Ties anchor
the existing margin. Unknowns never become labels. No trajectory is replayed
from a test split. A single intervention does not imply a universal answer.
"""
from pathlib import Path
import argparse,hashlib,json,math,shutil,time
import numpy as np
import torch
from torch.nn import functional as F
from wave import (save,sha,semantics,V8RuleBank,load_v8_checkpoint,verify_rule_compatibility,
                  game_stream,inputs,direct)
from tools.reshadow_v8.train_v8 import save_v8_checkpoint

class Fork:
    def __init__(self,net,roots,seed,prefix,device):
        self.net=net.eval()
        self.device=device
        self.mem=torch.zeros((4*roots,net.cfg.d_model),device=device)
        self.n=roots
        self.seen=np.zeros(roots*2,dtype=int)
        rng=np.random.default_rng(seed+727181)
        self.focal=(rng.permutation(roots)%2)
        self.ordinal=rng.integers(0,prefix,size=roots)
        self.roll=rng.random(roots)
        self.record={}
        self.prefix=[hashlib.blake2s() for _ in range(2*roots)]
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        g,en,ac,ep,ap,q=inputs(head,slab,e,a,self.device)
        key=2*q[:,0]+q[:,1]
        logits,m,ctx=direct(self.net,g,en,ac,ep,ap,self.mem[key])
        self.mem[key]=m
        answer=logits.argmax(-1).int().cpu().numpy()
        gid=head[:,0];pair=gid//2
        active=(head[:,1]==self.focal[pair]) & (head[:,3]>1)
        fork=active & (self.seen[gid]==self.ordinal[pair])
        for r in np.flatnonzero((self.seen[gid]<=self.ordinal[pair]) & ~fork):
            self.prefix[gid[r]].update(np.array([head[r,1],head[r,3],head[r,4],answer[r]],dtype="<i4").tobytes())
        self.seen[gid]+=active
        choose=np.flatnonzero(fork)
        if len(choose):
            # Weighted proposal is over visible menu indices only. Equalize
            # action-family multiplicity and reserve mass for all alternatives.
            take=torch.as_tensor(choose,device=self.device)
            x=ac[take];pad=ap[take].clone()
            old=logits[take]
            best=old.argmax(-1)
            group=torch.where(x[:,:,0]<0,8,x[:,:,:8].argmax(-1))
            pad.scatter_(1,best[:,None],True)
            counts=old.new_zeros((len(choose),9))
            counts.scatter_add_(1,group,(~pad).to(old.dtype))
            scale=counts.gather(1,group).clamp(min=1).log()
            prior=F.softmax((old/1.8-scale).masked_fill(pad,-1e4),-1)
            cov=F.softmax((-scale).masked_fill(pad,-1e4),-1)
            u=torch.as_tensor(self.roll[pair[choose]],device=self.device)
            alt=((.5*prior+.5*cov).double().cumsum(-1)<=u[:,None]).sum(-1)
            # Protect floating-point endpoints without ever falling back to best.
            alt=torch.where(alt>=x.shape[1],cov.argmax(-1),alt)
            alt=torch.where(pad.gather(1,alt[:,None]).squeeze(-1),cov.argmax(-1),alt)
            if torch.any(alt==best):raise RuntimeError("non-intervention")
            proposed=alt.cpu().numpy()
            for z,r in enumerate(choose):
                j=int(gid[r]);width=int(head[r,3]);visible=int(head[r,2])
                if j in self.record:raise RuntimeError("multiple interventions")
                self.record[j]=dict(s=int(head[r,1]),turn=int(head[r,4]),best=int(answer[r]),other=int(proposed[z]),
                      g=g[r].clone(),ent=en[r,:visible].clone(),legal=ac[r,:width].clone(),c=ctx[r].clone(),
                      prior=old[z,:width].clone())
                if j%2:answer[r]=proposed[z]
        return answer

    def seal(self,outcomes,directory):
        receipts=[]; samples=[]; flops=0
        for root in range(self.n):
            j=2*root;seat=int(self.focal[root])
            out=outcomes[j:j+2,1]
            rec=dict(root=root,seat=seat,ordinal=int(self.ordinal[root]),known=bool((out!=-1).all()))
            receipts.append(rec)
            if not rec["known"]:continue
            if self.prefix[j].digest()!=self.prefix[j+1].digest():raise RuntimeError("different action prefixes")
            u=self.record.get(j);v=self.record.get(j+1)
            if u is None and v is None:
                if out[0]!=out[1]:raise RuntimeError("divergent greedy replay")
                continue
            if u is None or v is None or any(u[k]!=v[k] for k in ("s","turn","best","other")):
                raise RuntimeError("unequal intervention")
            if any(not torch.equal(u[k],v[k]) for k in ("g","ent","legal")):
                raise RuntimeError("different intervention observation")
            if float((u["prior"]-v["prior"]).abs().max())>.002:raise RuntimeError("prefix logit drift")
            if u["s"]!=seat:raise RuntimeError("seat")
            score=np.where(out==-2,0,np.where(out==seat,1.,-1.))
            diff=float((score[1]-score[0])*.5)
            rec.update(delta=diff,turn=u["turn"],reference=u["best"],alternative=u["other"],
                       choices=len(u["legal"]),prefix=self.prefix[j].hexdigest()[:16])
            if torch.equal(u["legal"][u["best"]],u["legal"][u["other"]]):
                rec["same_features"]=True;flops+=1;continue
            samples.append((u,diff))
        with (directory/"interventions.jsonl").open("x") as f:
            for r in receipts:f.write(json.dumps(r,allow_nan=False)+"\n")
        stats=dict(roots=self.n,known=sum(r["known"] for r in receipts),
                   compared=sum("delta" in r for r in receipts),not_expressible=flops,
                   won=sum(d>0 for _,d in samples),lost=sum(d<0 for _,d in samples),
                   tied=sum(d==0 for _,d in samples),usable=len(samples))
        if len(samples)<self.n//2:raise ValueError("low intervention coverage")
        return samples,stats

def learn(net,optimizer,rows,seed,args):
    rng=np.random.default_rng(seed)
    sizes=np.array([len(x["legal"]) for x,d in rows])
    buckets=np.maximum(4,np.ceil(np.log2(sizes)).astype(int))
    device="cuda"
    # Copy inference tensors so they can enter a fresh differentiable graph.
    def block(ids):
        part=[rows[i] for i in ids]
        n=len(part)
        fields=lambda k:torch.stack([x[k] for x,d in part])
        def pack(k):
            vals=[x[k] for x,d in part]
            width=max(map(len,vals))
            pad=torch.arange(width,device=device)[None]>=torch.as_tensor(list(map(len,vals)),device=device)[:,None]
            return torch.nn.utils.rnn.pad_sequence(vals,batch_first=True),pad
        ent,ep=pack("ent");legal,ap=pack("legal")
        ix=torch.arange(n,device=device)
        picks=lambda k:torch.tensor([x[k] for x,d in part],device=device)
        old,_=pack("prior")
        old=old.masked_fill(ap,-1e4)
        pred=net.public_actions(fields("c"),legal,legal_pad_mask=ap,with_pairs=False,
              global_vec=fields("g"),entity_feats=ent,entity_pad_mask=ep)[0]
        offset=pred-old
        margin=offset[ix,picks("other")]-offset[ix,picks("best")]
        target=torch.tensor([d for x,d in part],device=device)
        kl=(old.softmax(-1)*(old.log_softmax(-1)-pred.log_softmax(-1))).sum(-1)
        err=F.smooth_l1_loss(margin,args.step*target,reduction="none")
        return margin,err,kl,target
    def make_batches(shuffle):
        batches=[]
        for b in sorted(set(buckets)):
            ids=np.flatnonzero(buckets==b)
            if shuffle:ids=rng.permutation(ids)
            size=min(64,max(1,8192//(2**int(b))))
            batches.extend(ids[i:i+size] for i in range(0,len(ids),size))
        if shuffle:rng.shuffle(batches)
        return batches
    audits=make_batches(False);updates=0;stats=[]
    with torch.no_grad():
        mismatch=max(float(block(ids)[0].abs().max()) for ids in audits)
    if mismatch>.002:raise RuntimeError("initial action gap mismatch")
    params=[p for p in net.parameters() if p.requires_grad]
    for epoch in range(args.passes):
        for ids in make_batches(True):
            margin,err,kl,t=block(ids)
            cost=(err+.2*kl).sum()/64
            if not torch.isfinite(cost):raise FloatingPointError("loss")
            optimizer.zero_grad(set_to_none=True);cost.backward()
            torch.nn.utils.clip_grad_norm_(params,.75,error_if_nonfinite=True)
            optimizer.step();updates+=1
        with torch.no_grad():
            m,e,k,t=[torch.cat(p) for p in zip(*(block(ids) for ids in audits))]
            stats.append(dict(loss=float(e.mean()),kl=float(k.mean()),
                  displacement=float(m.abs().mean()),directional=float((m*t).sum()/t.abs().sum().clamp(min=1))))
            if stats[-1]["kl"]>.008:break
    return dict(updates=updates,passes=len(stats),max_logprob_error=mismatch,**stats[-1])

def main(args):
    torch.manual_seed(args.seed);torch.set_num_threads(1)
    torch.cuda.set_per_process_memory_fraction(.3)
    if args.roots%272 or args.prefix<1 or args.rounds<1 or args.passes<1:raise ValueError("bounds")
    bank=V8RuleBank.from_json(args.bank)
    net,meta=load_v8_checkpoint(args.init,"cuda");net.eval()
    verify_rule_compatibility(bank,None,ckpt_meta=meta)
    if not net.interaction:raise ValueError("requires public interaction")
    for p in net.parameters():p.requires_grad_(False)
    for layer in (net.interaction,net.opening_query):
        for p in layer.parameters():p.requires_grad_(True)
    opt=torch.optim.AdamW([dict(params=net.opening_query.parameters(),lr=.000018),
                dict(params=net.interaction.parameters(),lr=.00016)],weight_decay=.001)
    if args.resume:
        parent=json.loads((args.init.parent/"manifest.json").read_text())
        if not meta.get("single_intervention") or parent["model"]!=sha(args.init) or parent["generation"]!=args.first-1:
            raise ValueError("single resume")
        opt.load_state_dict(torch.load(args.init,map_location="cuda",weights_only=True)["optimizer_state"])
    args.out.mkdir()
    table=args.out/"semantics.bin";semantics(table,bank)
    protocol=dict(source=sha(args.init),release=sha("files.sha256"),rules=bank.rules_hash,script=sha(__file__),
      bridge=sha(Path(__file__).with_name("wave.py")),sample="natural train grid, one distinct action in B, dynamic greedy after",
      objective="terminal score difference only; ties zero displacement; discard both if unresolved",
      **{k:v for k,v in vars(args).items() if not isinstance(v,Path)})
    save(args.out/"protocol.json",protocol)
    last=args.init;total=steps=updates=0
    for it in range(args.rounds):
        if shutil.disk_usage(args.out).free<2_800_000_000 or shutil.disk_usage(args.job).free<1_250_000_000:
            raise OSError("workspace floor")
        t=time.monotonic();g=args.first+it;seed=args.seed+g*509
        root=args.out/f"league_{g:03d}"
        row={}
        def progress(results,rows,done,n,elapsed,phase="collect"):
            row.update(generation=g,phase=phase,roots=done,requested=n,workers=args.workers,
                games=total+done,steps=steps+rows,unknown=int((results[:,1]==-1).sum()),snapshots=it,updates=updates)
            save(args.job/"public.json",row)
            print("ONE",g,phase,done,n,rows,round(elapsed,2),flush=True)
        actor=Fork(net,args.roots,seed,args.prefix,"cuda")
        outcomes,timing=game_stream(root,bank,table,seed,args.roots,args.lanes,args.workers,"paired",actor,progress)
        if timing["unknown"]>.02*args.roots:raise RuntimeError("unresolved floor")
        progress(outcomes,timing["rows"],2*args.roots,2*args.roots,timing["seconds"],"train")
        samples,checks=actor.seal(outcomes,root);del actor
        metrics=learn(net,opt,samples,seed,args);del samples
        metrics["paired"]=checks
        updates+=metrics["updates"];total+=2*args.roots;steps+=timing["rows"]
        gen=args.out/f"gen_{g:03d}";gen.mkdir()
        cp=gen/f"v8_gen{g:03d}.pt"
        save_v8_checkpoint(cp,net,opt,dict(rules_hash=bank.rules_hash,parent_rules_hash=bank.rules_hash,rule_namespace="kernel_v3",
            input_contract="observable-slots-v8.4",protocol=protocol,source=sha(last),generation=g,updates=updates,
            stage="single-action deviation",metrics=metrics,accounting=timing,train_only=True,single_intervention=True))
        tested,cm=load_v8_checkpoint(cp,"cpu");verify_rule_compatibility(bank,None,ckpt_meta=cm)
        if any(not torch.equal(p.detach().cpu(),tested.state_dict()[k]) for k,p in net.state_dict().items()):
            raise RuntimeError("roundtrip mismatch")
        del tested
        receipt=dict(model=sha(cp),previous=sha(last),generation=g,source_seed=seed,metrics=metrics,
            elapsed=time.monotonic()-t,peak_vram=torch.cuda.max_memory_allocated(),protocol=protocol,
            train_receipt=sha(root/"games.jsonl"),deviations=sha(root/"interventions.jsonl"),accounting=timing)
        save(gen/"manifest.json",receipt)
        with (args.out/"v8_progress.jsonl").open("a") as f:f.write(json.dumps(receipt,allow_nan=False)+"\n")
        row.update(snapshots=it+1,phase="done" if it+1==args.rounds else "freeze",kl=metrics["kl"],
            loss=metrics["loss"],updates=updates,ComparedRoots=checks["compared"],ValidPairsTotal=checks["known"],
            paired_roots=checks["roots"],paired_changed=checks["won"]+checks["lost"])
        save(args.job/"public.json",row)
        print("COMMITTED",g,receipt["model"],checks,metrics["kl"],flush=True)
        last=cp;torch.cuda.empty_cache()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rounds",type=int,default=8);p.add_argument("--first",type=int,required=True)
    p.add_argument("--roots",type=int,default=272);p.add_argument("--prefix",type=int,default=25)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--passes",type=int,default=6);p.add_argument("--step",type=float,default=.8)
    p.add_argument("--lanes",type=int,default=192);p.add_argument("--workers",type=int,default=4)
    p.add_argument("--resume",action="store_true")
    main(p.parse_args())

