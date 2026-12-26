"""Conservative episodic preference learning on already played, matched programs.

The planner may simply undo a mistake by a moving student. Identify this
explicitly before granting credit for a *new* action relative to the frozen
direct model. Fit two realized transcripts, rather than treating every step
in a successful game as an independent target. No evaluated split is read.
"""
import argparse,copy,json,time,math
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from wave import sha,save,V8RuleBank,ROSTER
from program_student import ProgramPolicy,CAPSULE,VERSION
from program_optim import read_intake

def read(p):return json.loads(p.read_bytes())
def effect(d):
    return dict(n=len(d),improved=int((d>0).sum()),worse=int((d<0).sum()),points=float(d.sum()),
             scale=float(np.sqrt((d*d).sum())))
def index(path,bank,generation):
    z,receipt=read_intake(path,bank,sha(Path(__file__).with_name("program_student.py")),generation)
    h=z["h"];game=h[:,0].astype(int);action=z["actual"].astype(int);base=z["base"].astype(int)
    payoff=z["outcome"].astype(float);delta=(payoff-payoff[np.arange(len(payoff))^1])*.5
    fixed=np.argsort(game,kind="stable");where=np.argsort(fixed)
    bounds=np.r_[0,np.bincount(game,minlength=len(payoff)).cumsum()]
    epoch=where-bounds[game]
    first=np.flatnonzero(z["first"])
    sibling=game[first]^1
    other=fixed[bounds[sibling]+epoch[first]]
    if not (np.array_equal(game[other],sibling) and
            np.array_equal(h[other,1:4],h[first,1:4]) and
            np.array_equal(h[first,4],action[other]) and
            np.array_equal(z["g"][other],z["g"][first])):
        raise ValueError("pair does not share a decision")
    shifted=base[first]!=action[other]
    undo=action[first]==base[first]
    if np.any(undo&~shifted):raise ValueError("no divergence")
    d=delta[game[first]]
    split=dict(overall=effect(d),new_direction=effect(d[~shifted]),
               recovery=effect(d[undo]),third_move=effect(d[shifted&~undo]))
    if abs(split["overall"]["points"]-read(path/"summary.json")["all_effect"]["net"])>.01:
        raise ValueError("unexplained matched score")
    # Strip indistinguishable public actions from the *training pairs*, not
    # from the accounting above. Never credit an undisplayed identity.
    offset=np.cumsum(h[:,3])-h[:,3]
    root_left=offset[first]+action[first];root_right=offset[other]+action[other]
    same=(z["y"][root_left]==z["y"][root_right]).all(1)&(z["ye"][root_left]==z["ye"][root_right]).all(1)
    usable=(~shifted)&~same&z["open"][first]&z["open"][other]
    entries=[]
    for left,right,margin in zip(first[usable],other[usable],d[usable]):
        def take(row):
            order=fixed[where[row]:bounds[game[row]+1]]
            # A forecast pays through two future own turns. No action on
            # the other branch is transferred to a board it did not see.
            return order[(h[order,1]<=h[row,1]+2)&z["open"][order]]
        a,b=take(left),take(right)
        if not len(a) or not len(b) or a[0]!=left or b[0]!=right:
            raise ValueError("wrong starting turn")
        entries.append((a,b,margin))
    split.update(eligible=effect(d[usable]),count=int(len(first)),same=int(same.sum()))
    return z,entries,dict(name=path.name,**receipt,contrast=split)

class Corpus:
    def __init__(self,paths,bank,n):
        raw=[];edges=[];rows=[];offset=0;self.receipts=[];self.dev=[]
        neutral=[];initial=[];split=[]
        for num,path in enumerate(paths):
            z,pairs,receipt=index(path,bank,n)
            self.receipts.append(receipt)
            h=z["h"]
            if num<len(paths)-1:
                edges.extend((a+offset,b+offset,r) for a,b,r in pairs)
                neutral.append(offset+np.flatnonzero(z["open"]&~z["change"]&(z["actual"]==z["base"])))
                initial.append(offset+np.flatnonzero(z["open"]&~z["change"]&(z["actual"]!=z["base"])))
            else:
                self.dev=[(a+offset,b+offset,r) for a,b,r in pairs]
                ss=np.flatnonzero(z["open"]&~z["teacher"]&(z["actual"]==z["base"]))
                self.general=offset+ss
            offset+=len(h)
            raw.append(z);rows.append(h[:,2:4].astype("int64"))
        self.full=np.concatenate(rows);self.neutral=np.concatenate(neutral);self.far=np.concatenate(initial)
        self.edges=edges
        self.good=np.flatnonzero(np.array([r!=0 for _,_,r in edges]))
        self.draw=np.flatnonzero(np.array([r==0 for _,_,r in edges]))
        if len(self.good)<125 or not len(self.dev):raise ValueError("insufficient episodes")
        self.cols={}
        for name in ("g","x","xe","y","ye","a","actual","base","history","prior","terminal","future"):
            self.cols[name]=torch.from_numpy(np.concatenate([d[name] for d in raw])).cuda()
            for r in raw:del r[name]
        self.offset=torch.as_tensor(self.full.cumsum(0)-self.full,device="cuda")
        self.sizes=torch.as_tensor(self.full,device="cuda")
    def batch(self,sel):
        e,a=self.full[sel].max(0)
        ix=torch.as_tensor(sel,device="cuda")
        d=self.cols
        off=self.offset[ix];size=self.sizes[ix]
        def menu(i,n):
            ar=torch.arange(int(n),device="cuda")[None]
            return off[:,i,None]+ar.clamp_max(size[:,i,None]-1),ar>=size[:,i,None]
        ent,ep=menu(0,e);mv,pad=menu(1,a)
        def f(k,i):return d[k][i].float()
        return (f("g",ix),f("x",ent),f("xe",ent),f("y",mv),f("ye",mv),f("a",ix),ep,pad,
                f("history",ix),f("prior",mv)),d["actual"][ix].long(),d["base"][ix].long(),d["future"][ix],d["terminal"][ix]
    def sample(self,rng):
        # No sign balancing inside the stochastic profile: wins and losses
        # retain their actual relative frequency on the matched distribution.
        ids=np.r_[rng.choice(self.good,12),rng.choice(self.draw,5)]
        sel=[];arm=[];position=[];points=[]
        for j,key in enumerate(ids):
            a,b,r=self.edges[key];points.append(r)
            for k,v in enumerate((a,b)):
                sel.extend(v);arm.extend([j*2+k]*len(v));position.extend(range(len(v)))
        end=len(sel)
        sel.extend(rng.choice(self.neutral,100));sel.extend(rng.choice(self.far,20))
        return self,np.array(sel),torch.as_tensor(arm,device="cuda"),torch.as_tensor(position,device="cuda"),torch.as_tensor(
                   points,device="cuda",dtype=torch.float32),end

def loss(model,data,selected,arm,position,y,end):
    # The largest legal sets exceed 1000 choices. Keep complete sets and
    # trajectory ordering, but pad only inside similar cardinality bands.
    n=data.full[selected,1]
    groups=np.digitize(n,[17,65,257])
    pieces=[];positions=[]
    for k in np.unique(groups):
        idx=np.flatnonzero(groups==k)
        for off in range(0,len(idx),max(1,18000//int(n[idx].max()))):
            take=idx[off:off+max(1,18000//int(n[idx].max()))]
            x,actual,base,future,payoff=data.batch(selected[take])
            row=torch.arange(len(actual),device="cuda")
            logits,value,event,response=model(*x,targets=actual)
            p=logits.log_softmax(1);p0=x[-1].masked_fill(x[-3],-1e4).log_softmax(1)
            likelihood=(p[row,actual]-p0[row,actual])
            deviation=(p0.exp()*(p0-p)).sum(1)
            adjusted=response[row,actual]-response[row,base]
            val=F.binary_cross_entropy_with_logits(value.float(),payoff*.5+.5,reduction="none")
            fut=F.smooth_l1_loss(event.float(),future,beta=.24,reduction="none").mean(1)
            pieces.append(torch.stack((likelihood,deviation,adjusted,val,fut),1));positions.extend(take)
    order=torch.as_tensor(np.argsort(positions),device="cuda")
    likelihood,kl,adjusted,values,consequence=torch.cat(pieces,0)[order].unbind(1)
    diff=likelihood[:end]
    # Equal weight for the root, decreasing marginal weight along the real
    # transcript. Identical public choices on either side cancel exactly.
    mass=(1.+position.float()).rsqrt()
    score=torch.zeros(2*len(y),device="cuda").scatter_add(0,arm,mass*diff)
    margin=score[::2]-score[1::2]
    first=(position==0)
    raw=diff[first]
    opening=raw[::2]-raw[1::2]
    def compare(d):
        return (F.softplus(-y[:12]*d[:12]).mean()
                +.18*F.smooth_l1_loss(d[12:],torch.zeros_like(d[12:]),beta=.45))
    preference=compare(margin);begin=compare(opening)
    # Preserve the entire distribution in the absence of a convincing
    # alternative. The baseline is not assigned a win or a training label.
    trust=kl[end:].mean()+.23*kl[:end].mean()
    # By construction the matched reference action is the initial anchor.
    delta=adjusted[:end][first][::2]
    values=values[:end].mean();consequence=consequence[:end].mean()
    l=preference+.38*begin+.17*compare(delta)+1.95*trust+.04*values+.14*consequence
    return l,torch.stack([l.detach(),preference.detach(),begin.detach(),trust.detach(),consequence.detach()])

@torch.no_grad()
def profile(model,data):
    # Last *training* batch is reserved to cap the breadth of intervention.
    # The scalar depends only on action agreement in ordinary public states.
    # Trial outcomes never tune this calibration. Report paired odds only
    # after the scalar and model have been frozen.
    model.eval()
    def blocks(q):
        for start in range(0,len(q),48):
            sel=q[start:start+48]
            x,y,base,_,_=data.batch(sel)
            ref=x[-1].masked_fill(x[-3],-1e4)
            p=model(*x)
            a=torch.atanh(((p-ref)/2.6).clamp(-.99999,.99999))*2.6
            yield y,base,ref,a
    scales=[.12,.21,.35,.55,.8,1.,1.4,1.9,2.55]
    disagreements=torch.zeros(len(scales),device="cuda")
    for y,base,ref,q in blocks(data.general):
        for k,m in enumerate(scales):
            disagreements[k]+=((ref+2.6*torch.tanh(q*m/2.6)).argmax(1)!=base).sum()
    table=(disagreements/len(data.general)).tolist()
    pick=max([i for i,r in enumerate(table) if r<=.025] or [0])
    alpha=scales[pick]
    model.preference.weight.mul_(alpha);model.preference.bias.mul_(alpha)
    common=np.array([a[0] for a,b,r in data.dev]);result=np.array([r for a,b,r in data.dev])
    actual=[];score=[];a0=[]
    for y,base,ref,q in blocks(common):
        p=ref+2.6*torch.tanh(q/2.6)
        row=torch.arange(len(p),device="cuda")
        actual.append((p.argmax(1)==y).cpu().numpy())
        a0.append((p.argmax(1)==base).cpu().numpy())
        score.append((q[row,y]-q[row,base]).cpu().numpy())
    hit=np.concatenate(actual);base=np.concatenate(a0);q=np.concatenate(score)
    seq=[];sizes=[]
    for i,(a,b,r) in enumerate(data.dev):
        seq.extend(a);seq.extend(b);sizes.extend((len(a),len(b)))
    gaps=[]
    for y,b,ref,v in blocks(np.array(seq)):
        idx=torch.arange(len(y),device=y.device)
        p=ref+2.6*torch.tanh(v/2.6)
        gaps.append((p.log_softmax(1)[idx,y]-ref.log_softmax(1)[idx,y]).cpu().numpy())
    raw=np.concatenate(gaps);sizes=np.array(sizes);loc=np.cumsum(sizes)-sizes
    i=np.arange(len(raw))-np.repeat(loc,sizes)
    survey=np.add.reduceat(raw/np.sqrt(i+1),loc)
    margin=survey[::2]-survey[1::2]
    def association(x):
        v=result!=0
        n=int(v.sum())
        return dict(n=n,ordered=int((x[v]*result[v]>0).sum()),credit=float((x[v]*result[v]).sum()),
                    teacher=effect(result[(x>0)&v]))
    return dict(grid=list(zip(scales,table)),selected=alpha,actions=len(data.general),
              support=effect(result[hit]),unchanged=int(base.sum()),unsupported=int((~hit&~base).sum()),
              comparisons=effect(result),root=association(q),sequence=association(margin))

def run(c):
    torch.set_num_threads(1);torch.set_float32_matmul_precision("high")
    torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed+71)
    root=c.out;root.mkdir()
    t0=time.monotonic()
    bank=V8RuleBank.from_json(c.bank)
    source=sha(Path(__file__).with_name("program_student.py"))
    if sha(c.policy)!=CAPSULE:raise ValueError("not the frozen base")
    inputs=[c.initial]
    for g in range(2,c.last+1):
        seal=read(c.queue/f"g{g:03}_collect.seal.json")
        folder=c.training/seal["directory"]
        if (folder.parent!=c.training or sha(folder/"summary.json")!=seal["hash"] or
             read(folder/"protocol.json")["generation"]!=g):
            raise ValueError("unsealed cohort")
        inputs.append(folder)
    save(c.job/"public.json",dict(generation=c.serial,phase="replay",roots=0,requested=len(inputs)))
    data=Corpus(inputs,bank,c.last)
    print("PAIRS",len(data.edges),len(data.good),len(data.dev),"seconds",round(time.monotonic()-t0,2),flush=True)
    protocol=dict(version="V8C2-paired-transcripts-1",source=sha(__file__),bank=bank.rules_hash,policy=CAPSULE,
              actor=source,seed=c.seed,initial=data.receipts[:-1],development=data.receipts[-1],
              labels="real terminal difference only; same-origin first divergence plus complete played suffix",
              build=c.serial,steps=c.steps,width=c.width,rate=c.rate,roster=ROSTER)
    save(root/"protocol.json",protocol)
    model=ProgramPolicy(c.width).cuda().train()
    optimizer=torch.optim.AdamW(model.parameters(),lr=c.rate,weight_decay=.01,fused=True)
    history=[]
    for i in range(c.steps):
        if not i%60:
            save(c.job/"public.json",dict(generation=c.serial,phase="train",roots=i,requested=c.steps,steps=i))
        for g in optimizer.param_groups:g["lr"]=c.rate*min(1,(i+6)/40)*(.7+.3*math.cos(math.pi*i/c.steps))
        optimizer.zero_grad(set_to_none=True)
        batch=data.sample(rng)
        with torch.autocast("cuda",dtype=torch.bfloat16):obj,stats=loss(model,*batch)
        obj.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.45,error_if_nonfinite=True)
        optimizer.step()
        history.append(stats)
        if (i+1)%120==0:
            print("PREFERENCE",i+1,torch.stack(history[-120:]).mean(0).tolist(),round(time.monotonic()-t0,2),flush=True)
    common=dict(version=VERSION,generation=c.serial,code=source,policy=CAPSULE,
                state=model.state_dict(),rules=bank.rules_hash,roster=ROSTER,width=c.width)
    torch.save(dict(**common,optimizer=optimizer.state_dict(),history=torch.stack(history),
                 cpu_rng=torch.get_rng_state(),gpu_rng=torch.cuda.get_rng_state(),
                 numpy_rng=rng.bit_generator.state,receipt=sha(root/"protocol.json")),root/"restart.pt")
    study=profile(model,data)
    torch.save(dict(**common,temperature=study["selected"]),root/"student.pt")
    summary=dict(sha=sha(root/"student.pt"),restart=sha(root/"restart.pt"),time=time.monotonic()-t0,
                 protocol=sha(root/"protocol.json"),pairs=len(data.edges),different=len(data.good),analysis=study,
                 profile=[v["contrast"] for v in data.receipts],dev=len(data.dev),
                 peak=torch.cuda.max_memory_allocated(),params=sum(v.numel() for v in model.parameters()))
    save(root/"summary.json",summary)
    print("SEALED",summary["sha"],study["selected"],study["sequence"],flush=True)
    save(c.job/"public.json",dict(generation=c.serial,phase="done",roots=c.steps,requested=c.steps,steps=c.steps))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","policy","queue","training","initial"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","last","width","steps","serial"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--rate",type=float,required=True)
    run(p.parse_args())
