"""Train a V8 C1 direct policy from closed-loop selfplay, not from
post-hoc success examples or evaluations. Each example belongs to a pair:
same opening, seat, public opponent, sampler and initial policy. One side
uses the plan executor. Only the first deviation has an actual matched
counterfactual. Later rows carry trajectory-level, not action-level, credit.
"""
import argparse,json,math,time
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from wave import sha,save,V8RuleBank,ROSTER
from program_student import (ProgramPolicy,load,pack,token,EVENT,SLOTS,VERSION,CAPSULE,BOOTSTRAP)

def read(p):return json.loads(p.read_text())
def causal(h,event):
    """Strict pre-action memory; future state is an auxiliary target only."""
    n=len(h)
    game=h[:,0].astype("int64")
    turn=h[:,1].astype("int64")
    width=int(turn.max())+4
    index=game*width+turn
    actions=np.column_stack((event,np.ones(n,dtype="f"))).astype("f")
    full=np.zeros(((game.max()+1)*width,EVENT+1),np.float32)
    np.add.at(full,index,actions)
    history=np.zeros((n,SLOTS,EVENT+1),np.float32)
    history[:,0]=full[np.maximum(0,index-2)]*(turn[:,None]>2)
    history[:,1]=full[np.maximum(0,index-1)]*(turn[:,None]>1)
    ordered=np.argsort(index,kind="stable")
    changing=np.r_[True,np.diff(index[ordered])!=0]
    starts=np.maximum.accumulate(np.where(changing,np.arange(n),0))
    # Same-turn reductions in float64 avoid cross-game accumulation.
    cumulative=np.concatenate([np.zeros((1,EVENT+1)),actions[ordered].cumsum(0,dtype="d")],0)
    history[ordered,2]=(cumulative[:n]-cumulative[starts]).astype("f")
    if history[ordered[~changing],-1,-1].min(initial=1)<1:raise ValueError("action ordering")
    prior=pack(torch.from_numpy(history[:,:,:EVENT]),torch.from_numpy(history[:,:,EVENT:])).numpy()
    # Predict the public activities in the NEXT turns if this plan is
    # followed. Zero = that own turn was not reached with a free choice.
    future=np.stack((full[index+1],full[index+2]),1)
    return prior,(future[:,:,:EVENT]/np.sqrt(future[:,:,EVENT:].clip(min=1))).reshape(n,-1)

def read_intake(path,bank,version,generation):
    p=read(path/"protocol.json")
    s=read(path/"summary.json")
    if (p["split"]!="train" or p["bank"]!=bank.rules_hash or p["solver"] or s["unknown"] or
        p["count"]!=s["complete"] or not p.get("learn_live") or s["incomplete"]):
        raise ValueError("non-training arena or missing trajectories")
    data=path/"playbook.npz";digest=sha(data)
    if s["teacher"]["file"]!=digest:raise ValueError("teacher provenance")
    fixed=digest==BOOTSTRAP
    if not fixed and (p["policy"]!=CAPSULE or p["generation"]>generation or p["version"]!=VERSION
                 or p["adapter"]!=version or sha(path/"reference.npz")!=s["reference"]):
        raise ValueError("invalid parent")
    with np.load(data,allow_pickle=False) as stream:
        z={k:stream[k] for k in stream.files}
    h=z["h"];game=h[:,0];n=len(h)
    if fixed:
        z["prior"]=z["p"];z["base"]=h[:,4].copy()
        z["closed"]=h[:,11].copy()
    else:
        with np.load(path/"reference.npz") as ref:
            for key in ref.files:z[key]=ref[key]
    off=h[:,3].cumsum()-h[:,3]
    idx=off+z["actual"]
    event=token(torch.from_numpy(z["y"][idx]).float(),torch.from_numpy(z["ye"][idx]).float())
    memory,future=causal(h,event.numpy())
    z["history"]=memory;z["future"]=future
    z["terminal"]=z["outcome"][game].astype("f")
    z["credit"]=(z["terminal"]-z["outcome"][game^1])*.5
    controls=np.zeros(len(z["outcome"]),bool);controls[z["control"]]=True
    if (controls[::2]==controls[1::2]).any():raise ValueError("counterfactual pair")
    teacher=~controls[game]
    change=(z["actual"]!=h[:,4])&teacher
    if np.any((~teacher)&(z["actual"]!=h[:,4])):raise ValueError("control change")
    # First divergence can originate in a commitment issued on the
    # previous turn even if the founding action was not changed.
    first=np.zeros(n,bool)
    where=np.flatnonzero(change)
    if len(where):
        first[where[np.unique(game[where],return_index=True)[1]]]=True
    z["change"]=change;z["first"]=first;z["teacher"]=teacher
    z["prior_taken"]=h[:,4].copy()
    z["open"]=(z["closed"]==0)&(h[:,11]==0)
    z["trust"]=(z["ballot"][:,2]-z["ballot"][:,3]).clip(0,.6).astype("f")
    z["edit_clock"]=h[:,8]>0
    return z,dict(hash=digest,seed=p["seed"],rows=n,roots=s["complete"],edits=len(where),
          gain=int((first&(z["credit"]>0)).sum()),harm=int((first&(z["credit"]<0)).sum()),
          prepared=int((change&z["edit_clock"]).sum()),first=int(first.sum()))

class Experience:
    def __init__(self,roots,bank,version,generation):
        sets=[];self.receipts=[];offset=0;families=[]
        for i,path in enumerate(roots):
            data,receipt=read_intake(path,bank,version,generation)
            sets.append(data);self.receipts.append(receipt)
            families.append(data["h"][:,0]+offset)
            offset+=len(data["outcome"])
        if len(set(q["hash"] for q in self.receipts))!=len(sets):raise ValueError("duplicate intake")
        fields=("g","x","y","xe","ye","a","history","prior","future","terminal","credit",
           "first","teacher","trust","edit_clock","change","actual","prior_taken","base","open")
        self.cols={}
        for field in fields:
            self.cols[field]=torch.from_numpy(np.concatenate([v[field] for v in sets])).cuda()
        h=np.concatenate([v["h"] for v in sets]);self.n=len(h)
        self.shapes=h[:,2:4].astype("int64")
        self.offsets=self.shapes.cumsum(0)-self.shapes
        self.cols["offsets"]=torch.from_numpy(self.offsets).cuda()
        self.cols["sizes"]=torch.from_numpy(self.shapes).cuda()
        good=np.concatenate([v["open"] for v in sets])
        changed=np.concatenate([v["change"] for v in sets])
        first=np.concatenate([v["first"] for v in sets])
        credit=np.concatenate([v["credit"] for v in sets])
        continuation=(h[:,8]>0)&changed&good
        self.all=np.flatnonzero(good)
        self.changed=np.flatnonzero(good&changed)
        self.benefit=np.flatnonzero(good&changed&(credit>0))
        self.failure=np.flatnonzero(good&first&(credit<0))
        self.follow=np.flatnonzero(continuation)
        self.live=np.arange(self.n-len(sets[-1]["h"]),self.n)
        self.live=self.live[good[self.live]]
        # Joint rehearsal: sample the entire set of changed actions in
        # one policy episode, not merely the first decision at its root.
        family=np.concatenate(families)
        groups={}
        for q in np.flatnonzero(changed&good&(credit>0)):
            groups.setdefault(int(family[q]),[]).append(int(q))
        self.groups=[np.array(g,int) for g in groups.values() if len(g)>1]
        if not len(self.benefit):raise ValueError("no positive contrast")
        self.trace_count=len(self.groups)
        self.trace_depth=max(map(len,self.groups),default=1)
        self.dev="cuda"

    def sample(self,rng):
        def draw(v,n):return rng.choice(v if len(v) else self.all,n,replace=True)
        # Holdout roots, seat, actor, and card identity are never sampler keys.
        raw=[draw(self.all,96),draw(self.live,48),draw(self.changed,30),draw(self.benefit,20),
             draw(self.failure,8),draw(self.follow,12)]
        start=sum(map(len,raw));chain=[];limit=72
        if self.groups:
            for i in rng.integers(len(self.groups),size=14):
                path=self.groups[i]
                if len(path)>limit:break
                raw.append(path);limit-=len(path)
                chain.extend([len(raw)-7]*len(path))
        sel=np.concatenate(raw)
        e,a=self.shapes[sel].max(0)
        ix=torch.from_numpy(sel).to(self.dev)
        d=self.cols
        off=d["offsets"][ix];size=d["sizes"][ix]
        def menu(i,n):
            ar=torch.arange(int(n),device=self.dev)[None]
            return off[:,i,None]+ar.clamp_max(size[:,i,None]-1),ar>=size[:,i,None]
        ex,ep=menu(0,e);mv,pad=menu(1,a)
        def cast(k,index):return d[k][index].float()
        inputs=(cast("g",ix),cast("x",ex),cast("xe",ex),cast("y",mv),cast("ye",mv),cast("a",ix),ep,pad,
            cast("history",ix),cast("prior",mv))
        aux={k:d[k][ix] for k in ("actual","prior_taken","base","credit","terminal","future","first","change",
                                       "teacher","trust","edit_clock","open")}
        return inputs,aux,start,torch.tensor(chain,device=self.dev,dtype=torch.long)

def terms(model,inputs,q,start,chain):
    real=q["actual"].long();old=q["prior_taken"].long()
    predicted,value,event,response=model(*inputs,targets=real)
    value=value.float();event=event.float()
    row=torch.arange(len(predicted),device=predicted.device)
    changed=q["change"];first=q["first"]
    d=q["credit"];score=q["terminal"]
    positive=d>0
    avoid=first&(d<0)
    # Only the same-prefix decision may be trained towards an action
    # observed on the other branch. An unseen response is never labelled as
    # a loss, nor are actions on two divergent boards treated as substitutes.
    goal=torch.where(avoid,old,real)
    majority=(score>0).float()
    intensity=torch.where(changed, .17+.47*majority+.25*positive.float()+q["trust"]*.42,
                       .118+.085*majority)
    intensity=torch.where(first&positive,1.+q["trust"]*.9,
               torch.where(avoid,.9,torch.where(changed&(d<0),.025,intensity)))
    ce=F.cross_entropy(predicted,goal,reduction="none")
    path_loss=(ce*intensity).mean()
    # Credit the weakest action of a successful whole program as well as
    # the average. A two-turn line that often stalls needs a joint target.
    hardest=path_loss.new_zeros(())
    if len(chain):
        mx=ce.new_zeros(14).scatter_reduce(0,chain,ce[start:],reduce="amax",include_self=True)
        hardest=mx.sum()/(chain.max()+1)
    matched=(first&(d!=0)).float()
    action_ranking=F.softplus(-d*(response[row,real]-response[row,old]))
    paired=(matched*action_ranking).sum()/matched.sum().clamp_min(1)
    cf=first&(d!=0)
    signed=torch.where(cf,d,torch.zeros_like(d))
    preference=F.softplus(-signed*(predicted[row,real]-predicted[row,old]))
    contrast=(matched*preference).sum()/matched.sum().clamp_min(1)
    payoff=F.binary_cross_entropy_with_logits(value,(score+1)/2)
    events=F.smooth_l1_loss(event,q["future"],beta=.23)
    prior=inputs[-1].masked_fill(inputs[-3],-1e4)
    reference=F.kl_div(predicted.log_softmax(1),prior.softmax(1),reduction="none").sum(1)
    drift=(reference*(1-.86*changed.float())).mean()
    loss=path_loss+.045*hardest+.105*contrast+.08*paired+.085*payoff+.38*events+.14*drift
    stats=torch.stack((loss.detach(),path_loss.detach(),hardest.detach(),contrast.detach(),
              paired.detach(),payoff.detach(),events.detach(),drift.detach(),
              ((predicted[:144].argmax(1)!=q["base"][:144]).float().mean()).detach()))
    return loss,stats

def run(c):
    torch.set_num_threads(1);torch.set_float32_matmul_precision("high")
    torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed+13)
    root=c.out;root.mkdir()
    t0=time.monotonic()
    bank=V8RuleBank.from_json(c.bank)
    source=sha(Path(__file__).with_name("program_student.py"))
    if sha(c.policy)!=CAPSULE:raise ValueError("wrong base")
    if c.resume:
        model,state=load(c.resume,bank,"cuda")
        if state["generation"]+1!=c.generation or c.width!=state["width"]:raise ValueError("wrong generation")
    else:
        if c.generation!=1:raise ValueError("missing resume")
        model=ProgramPolicy(c.width).cuda()
    model.train()
    optimizer=torch.optim.AdamW(model.parameters(),lr=c.rate,weight_decay=.007,fused=True)
    if c.resume:
        optimizer.load_state_dict(state["optimizer"])
        if state["train_source"]!=sha(__file__):raise ValueError("different recipe")
        del state
    data=Experience(c.inputs,bank,source,c.generation)
    provenance=dict(inputs=data.receipts,policy=CAPSULE,adapter=source,train=sha(__file__),
        generation=c.generation,resume=sha(c.resume) if c.resume else None,steps=c.steps,width=c.width,
        seed=c.seed,rate=c.rate,rules=bank.rules_hash,roster=ROSTER,version=VERSION)
    save(root/"protocol.json",provenance)
    print("INTAKE",data.receipts,"joined",data.trace_count,"depth",data.trace_depth,flush=True)
    track=[];power=[]
    for i in range(c.steps):
        if i%40==0:
            if (c.job/"STOP").is_file():raise SystemExit(11)
            save(c.job/"public.json",dict(generation=c.generation,phase="train",
                   roots=i,requested=c.steps,steps=i,examples=data.n))
        for group in optimizer.param_groups:group["lr"]=c.rate*min(1.,(i+8)/40)*(.70+.30*math.cos(math.pi*i/c.steps))
        optimizer.zero_grad(set_to_none=True)
        batch=data.sample(rng)
        with torch.autocast("cuda",dtype=torch.bfloat16):
            loss,stat=terms(model,*batch)
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.45,error_if_nonfinite=True)
        power.append(norm.detach())
        optimizer.step()
        track.append(stat)
        if (i+1)%80==0 or i+1==c.steps:
            print("LEARN",c.generation,i+1,torch.stack(track[-80:]).mean(0).tolist(),
                "seconds",round(time.monotonic()-t0,2),flush=True)
    vector=torch.stack(track).cpu().numpy()
    norms=torch.stack(power).cpu().numpy()
    if not np.isfinite(vector).all() or any(not torch.isfinite(p).all() for p in model.parameters()):
        raise ValueError("nonfinite weights")
    np.savez_compressed(root/"update.npz",history=vector,norm=norms)
    common=dict(version=VERSION,generation=c.generation,code=source,policy=CAPSULE,
                state=model.state_dict(),rules=bank.rules_hash,roster=ROSTER,width=c.width)
    torch.save(common,root/"policy.pt")
    torch.save(dict(**common,optimizer=optimizer.state_dict(),train_source=sha(__file__),
                receipt=sha(root/"protocol.json"),cpu_rng=torch.get_rng_state(),gpu_rng=torch.cuda.get_rng_state(),
                numpy_rng=rng.bit_generator.state),root/"restart.pt")
    result=dict(**provenance,sha=sha(root/"policy.pt"),restart=sha(root/"restart.pt"),optimizer=True,
              parameters=sum(w.numel() for w in model.parameters()),steps_recorded=len(norms),
              programs=data.trace_count,depth=data.trace_depth,rows=data.n,terminal=vector[-80:].mean(0).tolist(),
              metrics=["loss","weighted_nll","worst_link","action_contrast","advantage","wdl",
                       "future_actions","relative_entropy","batch_edits"],
              seconds=time.monotonic()-t0,bytes=torch.cuda.max_memory_allocated())
    save(root/"summary.json",result)
    print("SEALED",c.generation,result["sha"],result["restart"],result["seconds"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","policy"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","steps","seed","width"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--resume",type=Path)
    p.add_argument("--inputs",type=Path,nargs="+",required=True)
    p.add_argument("--rate",type=float,required=True)
    run(p.parse_args())
