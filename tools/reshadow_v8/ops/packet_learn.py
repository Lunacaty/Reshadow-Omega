"""Learn a deterministic controller from physically sampled trajectory families.

One full continuation and its same-deal reference are a statistical unit.
At the first differing action, both returns are directly observed. On the
suffix they are trajectory-level preferences, *not* counterfactual values for
unplayed moves. Successful and failed deviations are learned together.
"""
from pathlib import Path
import json,argparse
import torch
import numpy as np
import torch.nn.functional as F
from wave import V8RuleBank,save,sha
from packet_field import Utility,head,source,VERSION

class Population:
    def __init__(self,d,c,signature):
        read=lambda n:json.loads((d/n).read_text())
        p=read("protocol.json");s=read("summary.json");q=read("arena/design.json")
        if not (p["schema"]==VERSION and p["split"]=="train" and p["source"]==signature and
                p["branches"]==6 and q["mode"]=="frontier" and p["seed"]==q["seed"]
                and s["deals"]==s["complete"]==p["roots"] and s["unknown"]==p["solver"]==0
                and s["data"]==sha(d/"field.npz") and s["trace"]==sha(d/"moves.npz")):
            raise ValueError("only complete online training groups")
        with np.load(d/"field.npz",allow_pickle=False) as f:
            ids=f["meta"].astype(int);n,turn,order,anchor,offer,actual,count,nominal=ids.T
            points=f["score"].reshape(-1);stable=f["fit"][n//6]
            spread=f["persist"].reshape(-1)
            z=lambda k:torch.as_tensor(f[k],device="cuda")
            self.context=z("scene");self.event=z("pair");self.reference=z("base")
        self.shape=self.context.shape[1],self.event.shape[2],c.width
        if len(points)%6 or (anchor==offer).any() or np.any((actual!=anchor)&(actual!=offer)):raise ValueError("misaligned")
        outcome=points[n]
        reference=points[(n//6)*6]
        edited=actual!=anchor
        first=edited&(count==1)
        played=edited.astype(int)
        held=np.random.default_rng(p["seed"]+984211).permutation(len(points)//6)%6==0
        self.train=stable&~held[n//6]
        self.valid=stable&held[n//6]
        distance=outcome-reference
        altered=edited&(distance!=0)
        self.signature=s["data"]
        self.parent=p["parent"]
        self.pool=dict(hash=s["data"],name=d.name,seed=p["seed"],deals=len(held),train=int((~held).sum()),
               validation=int(held.sum()),rows=int(self.train.sum()),first=int((self.train&first).sum()),
               stronger=len(np.unique(n[self.train&altered&(distance>0)])),
               weaker=len(np.unique(n[self.train&altered&(distance<0)])),
               extended=len(np.unique(n[self.train&altered&(distance>0)&spread[n]])))
        active=self.train&altered
        self.bags=[np.flatnonzero(self.train&mask) for mask in
            (first&(distance>0),first&(distance<0),altered&~first&(distance>0),altered&~first&(distance<0),
             edited&(distance==0),~edited)]
        if not self.bags[0].size or not self.bags[1].size:raise ValueError("no contrasting support")
        self.seq=[]
        for favorable in (True,False):
            use=active&spread[n]&((distance>0)==favorable)
            ordered=np.flatnonzero(use);ordered=ordered[np.argsort(n[ordered],kind="stable")]
            groups=np.split(ordered,np.flatnonzero(np.diff(n[ordered]))+1)
            self.seq.append([a[:24] for a in groups if len(a)>=2])
        self.label=torch.as_tensor(np.stack((played,first,order,outcome,reference,distance,spread[n],
                   count,nominal==offer),1),device="cuda",dtype=torch.float32)

    def step(self,model,rng):
        choose=[rng.choice(b,n) for b,n in zip(self.bags,[30,38,30,38,48,72]) if len(b)]
        packs=[]
        for sequences in self.seq:
            if not sequences:continue
            packs.extend(sequences[k] for k in rng.integers(len(sequences),size=6))
        idx=torch.as_tensor(np.concatenate(choose+packs),device="cuda")
        x,m,y=self.context[idx].float(),self.event[idx].float(),self.label[idx]
        prior=self.reference[idx]
        q,result,prior_value,chain=model(x,m)
        act,first,_,outcome,anchor,advantage,multi,count,repeat=y.T
        played=act.long()
        r=torch.arange(len(y),device=q.device)
        win=advantage.sign()
        relevant=(advantage!=0)&(act>0)
        # The direct policy must actually change the legal action. Train a
        # signed margin against the incumbent, not frequency of a tactic.
        logits=prior+1.8*torch.tanh(q)
        margin=logits[:,1]-logits[:,0]
        restoration=(margin-(prior[:,1]-prior[:,0])).square()
        hold=F.softplus(5*margin)/5
        strength=F.softplus(.18-win*margin)
        focal=torch.where(relevant,strength*(.6+.4*first+.2*multi),
                          .17*restoration+.6*hold)
        # Only the prefix price is counterfactual; later actions get a
        # factual target on the played entry and a weaker whole-path term.
        outcome_loss=F.binary_cross_entropy_with_logits(result[r,played],outcome)
        initial=(first>0)|(count==0)
        reference=F.binary_cross_entropy_with_logits(prior_value[initial],anchor[initial])
        cost=F.binary_cross_entropy_with_logits(result[initial,0],anchor[initial])
        uplift=F.smooth_l1_loss((result[:,1].sigmoid()-result[:,0].sigmoid())[first>0],
                                      advantage[first>0],beta=.3)
        branch=F.binary_cross_entropy_with_logits(chain[r,played],multi*outcome)
        weak=focal.new_zeros(())
        if packs:
            lengths=torch.as_tensor([len(row) for row in packs],device=q.device)
            route=torch.repeat_interleave(torch.arange(len(packs),device=q.device),lengths)
            offset=sum(map(len,choose))
            # A stable differentiable worst-link loss couples all choices
            # on a sampled path. One contribution per trajectory.
            size=torch.zeros(len(packs),device=q.device)
            worst=size.scatter_add(0,route,torch.exp(focal[offset:].clamp_max(10)))
            weak=(worst/lengths).log().mean()
        return (focal.mean()+.13*weak+.14*(outcome_loss+reference+cost)+.2*uplift+.07*branch+
                .008*q.square().mean())

    @torch.inference_mode()
    def compare(self,model):
        valid=np.flatnonzero(self.valid);parts=[]
        for group in np.array_split(valid,len(valid)//1536+1):
            batch=torch.as_tensor(group,device="cuda")
            q,*_=model(self.context[batch].float(),self.event[batch].float())
            parts.append(torch.tanh(q))
        q=torch.cat(parts);ref=self.reference[valid]
        act,first,_,outcome,anchor,advantage,multi,count,repeat=self.label[valid].T
        early=first>0
        static=(act==0)&(count==0)
        history=[]
        for gain in (.5,.85,1.2,1.6,2.):
            choose=(ref+gain*q).argmax(1)==1
            accepted=early&choose
            ok=accepted&(advantage>0);bad=accepted&(advantage<0)
            history.append(dict(gain=gain,first=int(early.sum()),issued=int(accepted.sum()),
                positive=int(ok.sum()),negative=int(bad.sum()),settled=int(static.sum()),drift=int((static&choose).sum()),
                nominal=float(advantage[accepted].sum()),risk=float(advantage[accepted].square().sum())))
        return history
def run(c):
    c.out.mkdir()
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    torch.backends.cuda.matmul.allow_tf32=True
    bank=V8RuleBank.from_json(c.bank)
    signature=source(c,bank);rng=np.random.default_rng(c.seed)
    pools=[Population(path,c,signature) for path in c.inputs]
    if len({p.signature for p in pools})!=len(pools):raise ValueError("duplicate episodes")
    size=pools[0].shape
    if any(p.shape!=size for p in pools):raise ValueError("different field")
    parent="anchor" if c.resume is None else sha(c.resume)
    if pools[-1].parent!=parent:raise ValueError("wrong rollout")
    state=None
    if c.resume:
        state=torch.load(c.resume,map_location="cuda",weights_only=True)
        if state["source"]!=signature or tuple(state["size"])!=size or state["trainer"]!=sha(__file__):
            raise ValueError("incompatible response")
        model=head(state)
    else:model=Utility(*size)
    model=model.cuda().train()
    optim=torch.optim.AdamW(model.parameters(),lr=c.rate,weight_decay=.06,fused=True)
    if state is not None:optim.load_state_dict(state["optimizer"])
    schedule=torch.optim.lr_scheduler.OneCycleLR(optim,c.rate,total_steps=c.steps,pct_start=.13)
    save(c.out/"protocol.json",dict(schema=VERSION,split="train",seed=c.seed,parent=parent,model=size,
             generation=c.generation,inputs=[p.pool for p in pools],source=signature,
             trainer=sha(__file__),rate=c.rate,steps=c.steps,
             criterion="terminal preference on actual continuations, held by whole physical fields"))
    for i in range(c.steps):
        # Sample complete groups, not independent per-action rewards.
        a=pools[-1] if i%2 else pools[(i//2)%len(pools)]
        optim.zero_grad(set_to_none=True)
        err=a.step(model,rng)
        err.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),.8,error_if_nonfinite=True)
        optim.step();schedule.step()
        if i%80==0 or i+1==c.steps:
            value=round(float(err),6)
            save(c.job/"public.json",dict(phase="train",generation=c.generation,batches=i+1,steps=i+1,
                                         loss=value,roots=i+1,requested=c.steps))
            print("FIELD-LEARN",i+1,c.steps,value,flush=True)
    model.eval()
    records=[p.compare(model) for p in pools]
    combined=[]
    for index in range(len(records[0])):
        row={k:sum(a[index][k] for a in records) for k in records[0][index] if k!="gain"}
        row["gain"]=records[0][index]["gain"]
        # A diagnostic to set action scale, never an on-policy strength
        # estimate: only the prefix action, not its entire suffix, is known.
        row["quality"]=row["nominal"]-.6*row["risk"]**.5-.08*row["drift"]
        combined.append(row)
    preferred=max(combined,key=lambda r:r["quality"])
    gain=preferred["gain"] if preferred["quality"]>0 else .85
    path=c.out/"field.pt"
    torch.save(dict(version=VERSION,source=signature,trainer=sha(__file__),size=size,generation=c.generation,
        state=model.state_dict(),optimizer=optim.state_dict(),gain=gain,
        parent=parent,recipe=sha(c.out/"protocol.json"),torch_rng=torch.get_rng_state(),
        generator=rng.bit_generator.state),path)
    save(c.out/"summary.json",dict(generation=c.generation,steps=c.steps,inputs=[p.pool for p in pools],
        held=combined,parameters=sum(p.numel() for p in model.parameters()),gain=gain,
        source=signature,sha=sha(path),optimizer=True))
    print("FIELD-SEALED",sha(path),preferred,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=c.generation,batches=c.steps,steps=c.steps,
                                  roots=c.steps,requested=c.steps,loss=value))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","direct","finish"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","generation","steps","width"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--inputs",type=Path,nargs="+",required=True)
    p.add_argument("--resume",type=Path)
    p.add_argument("--rate",type=float,default=.0006)
    run(p.parse_args())
