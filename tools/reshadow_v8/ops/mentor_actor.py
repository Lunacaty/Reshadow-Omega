"""Transfer successful *online* resource policies to an executable V8 actor.

Full public recurrent states are cached while playing. Training freezes that
encoder (and therefore its memory transition) and changes the public decision
layers, not a table of situations. Each physical deal has a single fold and a
bounded vote. A staged intervention is a group: both its launch and its
subsequent actual public choices are eligible. The evaluator is a separate
process with a disjoint schedule and cannot produce this training archive.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from wave import sha,save,load_v8_checkpoint
from tools.reshadow_v8.train_v8 import save_v8_checkpoint


class Live:
    def __init__(self,path,init,seed):
        load=lambda rel:json.loads((path/rel).read_text())
        p,r,d=load("protocol.json"),load("summary.json"),load("arena/design.json")
        if (p["split"]!="train" or not p["learn_live"] or p["evidence"] or not d["training_critic"] or
            not p["bridge_goal"] or not p["renew"] or bool(p["solver"])!=bool(p.get("teach_finish")) or
            p["seed"]!=d["seed"] or r["unknown"] or r["incomplete"] or r["unchanged_mismatch"] or
            p["weights"]!=sha(init) or r["trace"]!=sha(path/"moves.npz") or
            r["receipt"]!=sha(path/"arena/games.jsonl") or
            r["teacher"]["file"]!=sha(path/"playbook.npz") or r["complete"]!=r["deals"]):
            raise ValueError("only sealed complete training streams")
        self.cfg=p
        with np.load(path/"playbook.npz",allow_pickle=False) as a:
            h=a["h"].astype(np.int64);actual=a["actual"].astype(int)
            ballot=a["ballot"];outcome=a["outcome"].astype(int)
            self.src={k:torch.as_tensor(a[k],device="cuda") for k in ("g","x","y","a","p")}
            control=a["control"]
        game=h[:,0];gid=game//2
        entered=(h[:,7]!=0)|(h[:,8]!=0)
        edited=(actual!=h[:,4])
        learner=~np.isin(game,control)
        teacher=learner|p["compare"]
        assisted=h[:,11].astype(bool) if h.shape[1]>11 else np.zeros(len(h),dtype=bool)
        if assisted.any() and not p["solver"]:raise ValueError("unregistered assistance")
        # Distinguish a played finish from an accepted strategic edit.
        # Freeze the card-agnostic terminal filter before reading outcomes.
        # This records the last turn in which the actor made a decision,
        # not a guarantee of checkmate. The outcome is always the real one.
        last=np.zeros(len(outcome),int)
        np.maximum.at(last,game,h[:,1])
        self.finish=assisted&(h[:,1]==last[game])&(outcome[game]==1)
        self.assisted=assisted
        strategy=edited&~assisted
        if ((strategy&~teacher).any() or (strategy&~entered).any() or (strategy&(ballot[:,0]==0)).any()
                or (actual<0).any() or (actual>=h[:,3]).any() or np.any(h[:,1]<1)):
            raise ValueError("a teacher edit is not on a confirmed route")
        if np.any((game^1)>=len(outcome)):raise ValueError("invalid sibling")
        self.h=h
        self.edited=edited
        self.target=actual
        self.gid=gid
        self.came=entered
        self.teacher=teacher
        self.result=outcome[game]
        self.delta=outcome[game]-outcome[game^1]
        self.family=np.where(h[:,7]>0,1,np.where(h[:,8]>0,2,0))
        self.conditional=(h[:,8]>0)&(ballot[:,4]>0)
        self.frozen=np.random.default_rng(302441+p["seed"]).permutation(r["deals"])%6==0
        self.valid=self.frozen[gid]
        self.start=[torch.as_tensor(np.r_[0,h[:,k].cumsum()[:-1]],device="cuda") for k in (2,3)]
        self.meta=torch.as_tensor(h,device="cuda")
        self.labels=torch.as_tensor(actual,device="cuda")
        self.name=path.name
        self.receipt=r["teacher"]["file"]
        self.applicable=self.teacher&edited&~self.assisted
        self.clean=self.applicable&(self.result==1)
        # Split the vote across each choice from the same physical contract.
        source=np.where(h[:,7]>0,h[:,1],h[:,9])
        _,ix,num=np.unique(np.stack((game,source),1),axis=0,return_inverse=True,return_counts=True)
        # Avoid undoing independently strong actions when two plans disagree.
        self.causal=1.+1.5*(self.delta>0)
        self.sampling=1./np.sqrt(num[ix.reshape(-1)])*self.causal
        self.available=(self.teacher|self.finish)&~self.valid
        self.info=dict(source=self.name,groups=len(outcome)//2,rows=len(h),holdout=int(self.frozen.sum()),
           offers=int((h[:,7]>0).sum()),edits=int(edited.sum()),use_later=int((edited&self.conditional).sum()),
           winners=int(self.clean.sum()),rescued=int((self.clean&(self.delta>0)).sum()),data=self.receipt,
           parent=p.get("apprentice"),solver=p["solver"],closing=int((self.finish&edited).sum()))
        print("STREAM",self.info,flush=True)

    def menu(self,ids):
        ids=np.asarray(ids)
        z=self.meta[ids];data=self.src
        e,a=self.h[ids,2:4].max(0)
        e=max(e,1)
        u=torch.arange(int(e),device="cuda")
        w=torch.arange(int(a),device="cuda")
        ep=u[None,:]>=z[:,2,None];pad=w[None,:]>=z[:,3,None]
        i=(self.start[0][ids,None]+u[None].expand_as(ep).masked_fill(ep,0)).clamp(max=len(data["x"])-1)
        j=self.start[1][ids,None]+w[None].expand_as(pad).masked_fill(pad,0)
        old=data["p"][j].float().masked_fill(pad,-1e4)
        return (data["a"][ids].float(),data["y"][j].float(),pad,data["g"][ids].float(),data["x"][i].float(),ep,
               old,z[:,4],self.labels[ids])

    @staticmethod
    def forward(model,batch):
        a,y,pad,g,x,ep,old,base,target=batch
        q,_=model.public_actions(a,y,legal_pad_mask=pad,with_pairs=False,global_vec=g,
                                entity_feats=x,entity_pad_mask=ep)
        return q

    def groups(self):
        # Sample accepted launch and later edits separately. The random
        # phase includes declined offers, ordinary early plays and prompts.
        use=self.available
        # A won launch can share a minibatch with all of its later
        # interventions including the legal finish. Never train failed
        # search overrides or arbitrary edits from a lost sibling as answers.
        gain=self.clean&(self.delta>0)
        self.routes=[]
        keep=use&(self.clean|(self.finish&self.edited))
        for game in np.unique(self.h[use&gain,0]):
            indices=np.flatnonzero(keep&(self.h[:,0]==game))
            if len(indices)>1 and np.ptp(self.h[indices,1])>0:self.routes.append(indices)
        return [np.flatnonzero(use&r) for r in
            (self.clean&(self.family==1),self.clean&(self.family==2),self.clean&self.conditional,
             self.finish&self.edited,self.came&~self.edited,~self.came&~self.edited)]

    def sample(self,rng,groups):
        sampled=[]
        if self.routes:
            # The vote is distributed over the trajectory. The max term
            # in objective below targets the weakest indispensable link.
            sampled.append(self.routes[int(rng.integers(len(self.routes)))])
        self.prefix=len(sampled[0]) if sampled else 0
        for i,(g,n) in enumerate(zip(groups,(6,4,5,9,32,76))):
            if not len(g):continue
            p=self.sampling[g] if i<4 else np.ones(len(g))
            sampled.append(rng.choice(g,n,replace=True,p=p/p.sum()))
        return np.concatenate(sampled)


def objective(model,stream,ids):
    b=stream.menu(ids)
    old,base,goal=b[-3:]
    now=stream.forward(model,b)
    row=torch.arange(len(ids),device="cuda")
    edited=base!=goal
    p=(old/1.25).log_softmax(1);s=(now/1.25).log_softmax(1)
    kl=(p.exp()*(p-s)).sum(1)
    # A lower preference loss is not enough: the public action must
    # actually overtake the strongest competing legal action in this menu.
    other=now.scatter(1,goal[:,None],-1.e4).max(1).values
    gap=now[row,goal]-other
    teacher=F.softplus(.15-gap)+.12*F.cross_entropy(now,goal,reduction="none")
    # Retain natural margins on unchanged actions. No deck or action kind
    # is rewarded; score matching binds edits to the current observation.
    dist=F.softplus(-4*gap)/4+1.5*kl
    risk=torch.where(edited,teacher+.23*kl,dist)
    k=stream.prefix
    # A soft worst-link term couples temporally separated decisions.
    # No held-out hand, card label, reward or planned horizon enters it.
    if k:
        return risk[k:].mean()+.032*(torch.logsumexp(risk[:k],dim=0)-np.log(k))
    return risk.mean()


@torch.no_grad()
def inspect(model,stream):
    # Validation never chooses a training action. Report all edits incl.
    # unwanted replacements; agreement on untouched actions alone is cheap.
    ids=np.flatnonzero(stream.valid&stream.teacher)
    ids=ids[np.argsort(stream.h[ids,3])]
    actual=[];divergence=[]
    for start in range(0,len(ids),192):
        batch=stream.menu(ids[start:start+192])
        q=stream.forward(model,batch);old=batch[-3]
        actual.append(q.argmax(1).cpu().numpy())
        p=old.log_softmax(1);s=q.log_softmax(1)
        divergence.append((p.exp()*(p-s)).sum(1).cpu().numpy())
    take=np.concatenate(actual);old=stream.h[ids,4];want=stream.target[ids]
    touched=take!=old;right=(take==want)&touched;wrong=(take!=want)&touched
    result=dict(rows=len(ids),desired=int((want!=old).sum()),changed=int(touched.sum()),
            correct=int(right.sum()),unwanted=int(wrong.sum()),preserved=int((~touched&(want==old)).sum()),
            kl=float(np.concatenate(divergence).mean()))
    for key,mask in (("launch",stream.family==1),("later",stream.conditional),
                     ("won",stream.clean),("swing",(stream.delta>0)&stream.clean)):
        chosen=mask[ids]&(old!=want)
        result[key]=[int((chosen&right).sum()),int(chosen.sum())]
    return result


def train(c):
    c.out.mkdir()
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    torch.backends.cuda.matmul.allow_tf32=True
    rng=np.random.default_rng(c.seed)
    net,meta=load_v8_checkpoint(c.init,"cuda")

    net.requires_grad_(False).eval()
    # G81's state encoder, episode memory and opening path stay fixed.
    # Only public move scoring is updated.
    if net.interaction is not None:net.interaction.requires_grad_(True)
    else:net.action_proj.requires_grad_(True)
    net.opening_query[-1].requires_grad_(True)
    optimize=[v for v in net.parameters() if v.requires_grad]
    opt=torch.optim.AdamW(optimize,lr=c.rate,weight_decay=.01)
    if c.resume:
        restored,contract=load_v8_checkpoint(c.resume,"cuda")
        if (contract.get("mentor_base")!=sha(c.init) or contract.get("mentor_source")!=sha(__file__)):
            raise ValueError("cannot resume across frozen encoders")
        net.load_state_dict(restored.state_dict());del restored
        opt.load_state_dict(torch.load(c.resume,weights_only=True,map_location="cuda")["optimizer_state"])
        for group in opt.param_groups:group["lr"]=c.rate
    streams=[Live(d,c.init,c.seed) for d in c.inputs]
    if len({s.cfg["seed"] for s in streams})!=len(streams):raise ValueError("reused schedule")
    if c.resume and streams[-1].cfg.get("apprentice")!=sha(c.resume):
        raise ValueError("wrong on-policy teacher")
    use=[s.groups() for s in streams];trail=[]
    for s in streams:s.info["multi_turn_rescues"]=len(s.routes)
    for i in range(1,c.steps+1):
        # Rehearse diverse predecessors, with half the updates on the most
        # recent on-policy stream when there is more than one predecessor.
        k=len(streams)-1 if i%2 else (i//2-1)%max(1,len(streams)-1)
        source=streams[k]
        ids=source.sample(rng,use[k])
        loss=objective(net,source,ids)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(optimize,.7,error_if_nonfinite=True)
        opt.step()
        if i%25==0 or i==c.steps:
            save(c.job/"public.json",dict(phase="train",roots=i,requested=c.steps,generation=c.generation,
                steps=i,loss=float(loss.detach()),batches=i))
        if i in (c.steps//4,c.steps//2,c.steps):
            data=[inspect(net,s) for s in streams]
            trail.append(dict(step=i,held=data))
            print("BEHAVIOR",trail[-1],flush=True)
    filename=c.out/f"actor_{c.generation:03}.pt"
    extra=dict(mentor_base=sha(c.init),mentor_source=sha(__file__),mentor_data=[x.receipt for x in streams],
        mentor_generation=c.generation,mentor_steps=c.steps,mentor_parent=sha(c.resume or c.init),
        mentor_role="actual whole trajectories, capped weak-link loss v2")
    save_v8_checkpoint(filename,net,opt,{**meta,**extra})
    save(c.out/"summary.json",dict(split="train",seed=c.seed,source=sha(__file__),generation=c.generation,
         path=filename.name,sha=sha(filename),parent=extra["mentor_parent"],architecture="G81 recurrent public interaction",
         precursor=extra["mentor_base"],steps=c.steps,rate=c.rate,inputs=[x.info for x in streams],curve=trail,
         changed=sum(p.numel() for p in optimize)))
    save(c.job/"public.json",dict(phase="done",roots=c.steps,requested=c.steps,generation=c.generation,
               steps=i,batches=i,snapshots=1))
    print("SEALED",filename.name,sha(filename),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for n in ("init","out","job"):ap.add_argument("--"+n,required=True,type=Path)
    ap.add_argument("--inputs",required=True,nargs="+",type=Path)
    ap.add_argument("--resume",type=Path)
    ap.add_argument("--seed",required=True,type=int)
    ap.add_argument("--steps",type=int,default=550)
    ap.add_argument("--rate",type=float,default=.00023)
    ap.add_argument("--generation",type=int,required=True)
    train(ap.parse_args())

