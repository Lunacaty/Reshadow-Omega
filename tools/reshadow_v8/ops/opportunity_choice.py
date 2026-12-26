"""Recoverable endings from paired, post-decision public projections.

We supervise legal first moves together with their attainable suffix,
not a set of immutable expert labels. The candidate action comes from a
free menu, not a choice between two frozen actors. For sibling witnesses,
either first action may lead to a completion. With no evidence, abstain.
"""
from pathlib import Path
import argparse,json,math
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from finish_sequence import anonymous,block
from reprise_policy import pool
from wave import save,sha

FORMAT="v8-prefix-option-59"
DIM=166
def read(k):return json.loads(k.read_text())

class Option(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.items=block(51,d)
        self.basis=block(15+2*d,d)
        self.op=block(DIM+2*d+1,d)
        self.context=block(5*d,d)
        self.move=block(4*d,d)
        self.step=nn.GRUCell(d,d)
        self.project=nn.Linear(d,DIM)
        self.survive=nn.Linear(d,1)
        self.option=nn.Sequential(block(d*5+4,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.07),nn.Linear(d,2))
        self.should=nn.Sequential(block(4*d,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.07),nn.Linear(d,2))

    def forward(self,g,x,y,ep,pad,original,teach=None):
        # Actor's current observation only. No teacher probability or
        # simulator outcome is read here. Pointers only index visible items.
        ent=self.items(torch.cat((x[:,:,:17],x[:,:,18:]),2))
        s=self.basis(torch.cat((g[:,:15],*pool(ent,ep)),1))
        rows=torch.arange(len(g),device=g.device)
        table=F.pad(ent.masked_fill(ep[:,:,None],0.),(0,0,1,0))
        def lookup(col):
            p=(y[:,:,col]*32).round().long().clamp(0,x.size(1))
            return table.gather(1,p[:,:,None].expand(-1,-1,table.size(2)))
        ref=(torch.arange(y.size(1),device=g.device)[None]==original[:,None]).float()
        act=self.op(torch.cat((anonymous(y),lookup(12),lookup(13),ref[:,:,None]),2))
        current=act[rows,original]
        scene=self.context(torch.cat((s,current,s*current,*pool(act,pad)),1))
        env=scene[:,None].expand_as(act)
        start=self.move(torch.cat((act,env,act*env,act-current[:,None]),2))
        latent=start
        # One private recurrent suffix per legal action. All candidates
        # see the same public world. At inference, no future action or real
        # hidden hand enters the recurrence. Three latent steps + tail.
        hints=[];future=[]
        for i in range(4):
            hints.append(self.survive(latent))
            if i<3:
                latent=self.step(scene[:,None].expand_as(latent).reshape(-1,scene.shape[1]),
                                 latent.flatten(0,1)).view_as(start)
                if teach is not None:future.append(self.project(latent[rows,teach]))
        life=torch.cat(hints,-1)
        ray=torch.cat((act,env,start,latent,start*latent,life.sigmoid()),2)
        output=self.option(ray).masked_fill(pad[:,:,None],-1.e4)
        proof=self.should(torch.cat((scene,start[rows,original],*pool(latent,pad)),1))
        if teach is None:return output,proof
        return output,proof,life[rows,teach],torch.stack(future,1)

def propose(output,proof,original):
    # Merit is the value of another executable line above the current
    # one, rather than a prediction that the incumbent is rarely played.
    ranking=output[:,:,0]+.5*output[:,:,1]
    choice=ranking.argmax(1)
    rows=torch.arange(len(output),device=output.device)
    margin=ranking[rows,choice]-ranking[rows,original]
    prob=proof.sigmoid().prod(1)
    lead=(output[rows,choice,1].sigmoid()-output[rows,original,1].sigmoid()).relu()
    return choice,prob*lead*(1.-torch.exp(-.5*margin.relu()))

class Tape:
    def __init__(self,c):
        records=[]
        self.links=[]
        for index,folder in enumerate((c.previous,c.paired)):
            p=read(folder/"protocol.json");s=read(folder/"summary.json")
            t=s["tape"]
            if (p["split"]!="train" or p["solver"]!=12 or p["generation"]>c.generation
                  or p["correction"]!=sha(c.parent) or s["unknown"] or s["mulligan_difference"]
                  or s["unchanged_mismatch"] or s["complete"]!=4352 or
                  sha(folder/"assignment.json")!=p["assignment"] or
                  sha(folder/"arena/games.jsonl")!=s["receipt"] or
                  sha(folder/"public_interventions.npz")!=t["sha"] or t["rate"]!=10
                  or t["schema"]!=("counterpart-after-commit-v1" if index else "on-policy-arbitration-1")):
                raise ValueError("not a closed paired training cohort")
            with np.load(folder/"public_interventions.npz",allow_pickle=False) as stream:
                z={k:stream[k] for k in ("h","x","y","g","advice","gain","score")}
            h=z["h"].astype("i8")
            assign=np.asarray(read(folder/"assignment.json")["active"])
            if (len(assign)!=4352 or (assign[h[:,0]//2]!=h[:,0]).any() or
                 not np.array_equal(z["advice"][:,2],h[:,5])):raise ValueError("actor mismatch")
            label=np.full((len(h),8),-1,np.int32)
            if index:
                if sha(folder/"alternative.npz")!=t["paired"]:raise ValueError("counterpart receipt")
                with np.load(folder/"alternative.npz",allow_pickle=False) as stream:
                    label=stream["rows"]
                ok=h[:,5]!=h[:,6]
                if (not np.array_equal(label[:,0]>0,ok) or (label[ok,1]!=h[ok,6]).any()
                        or (label[ok,2]!=h[ok,5]).any() or (label[ok,5]>24).any()):
                    raise ValueError("proof binding")
            z["row"]=label
            self.links.append(dict(source=t["sha"],paired=t.get("paired"),seed=p["seed"]))
            if index and (p["seed"]==self.p["seed"] or any(p[k]!=self.p[k] for k in
                        ("bank","actor","finish","weights","correction"))):
                raise ValueError("roster change or duplicate data")
            self.p=p
            h[:,0]+=8704*index;z["h"]=h;records.append(z)
        d={k:np.concatenate([v[k] for v in records]) for k in records[0]}
        h=d["h"];n=len(h);gid=h[:,0]//2
        self.gid=gid
        self.train=np.flatnonzero((gid<3264)|((gid>=4352)&(gid<7616)))
        self.tune=np.flatnonzero((gid>=7616)&(gid<8160))
        self.check=np.flatnonzero(gid>=8160)
        self.group=np.maximum(np.ceil(np.log2(np.maximum(h[:,3],h[:,4]))).astype(int),1)
        self.count=h[:,3:5]
        def put(a,kind=torch.float32):return torch.as_tensor(a,dtype=kind,device="cuda")
        self.h=put(h,torch.long)
        self.g=put(d["g"]);self.x=put(d["x"],torch.float16);self.y=put(d["y"],torch.float16)
        self.offset=put(self.count.cumsum(0)-self.count,torch.long)
        paired=d["row"];new=paired[:,3];incumbent=paired[:,4]
        changed=h[:,5]!=h[:,6];advised=h[:,7]>0
        solved=advised&(d["score"][h[:,0]]==1)
        agreed=~changed&advised
        rescue=changed&solved&(d["gain"][gid]>0)
        both=(new>0)&(incumbent>0)
        dominated=(new==0)&(incumbent>0)
        self.sole=(new>0)&(incumbent==0)
        self.real=solved
        self.override=changed&solved&~both&~dominated
        self.rescue=rescue&(h[:,8]==0)
        self.repaired=self.override&self.rescue
        self.propensity=np.where(advised|(d["advice"][:,0]!=h[:,5]),1.,10.).astype("f")
        self.both=both
        # Every recorded suffix belongs to a single physical game and turn.
        # A gap terminates the chain. Keep different first moves if both
        # reach a publicly certified end. Paired first-outcome reversals
        # have higher weight; no late action inherits a false causal tag.
        positions=h[:,4].cumsum()-h[:,4]+h[:,6]
        events=anonymous(torch.from_numpy(d["y"][positions]).float()).numpy()
        future=np.zeros((n,3,DIM),"f")
        life=np.zeros((n,4),"f")
        chain={}
        for i in np.flatnonzero(solved)[::-1]:
            key=tuple(h[i,[0,1]])
            block_=chain.get(key,[])
            if block_ and h[block_[0],2]!=h[i,2]+1:block_=[]
            for j,nn_ in enumerate(block_[:3]):future[i,j]=events[nn_]
            life[i,:min(len(block_)+1,4)]=1.
            chain[key]=[i]+block_[:3]
        self.future=put(future);self.life=put(life)
        self.weight=put(self.propensity)
        self.support=put(solved);self.prefer=put(self.override)
        self.same=put(agreed|both|dominated);self.win=put(self.sole);self.save=put(self.repaired)
        self.dual=put(both);self.old=put(dominated)
        self.m=put(changed)
    def batch(self,index):
        j=torch.as_tensor(index,device="cuda",dtype=torch.long)
        h=self.h[j]
        def gather(q,table):
            r=torch.arange(int(self.count[index,q].max()),device="cuda")[None,:]
            count=h[:,3+q,None]
            return table[self.offset[j,q,None]+torch.minimum(r,count-1)].float(),r>=count
        x,ep=gather(0,self.x);y,pad=gather(1,self.y)
        return j,(self.g[j],x,y,ep,pad,h[:,5])
    def sample(self,rng):
        def choose(mask,k):
            avail=self.train[mask[self.train]]
            if not len(avail):raise ValueError("empty support")
            return rng.choice(avail,k)
        return np.concatenate((rng.choice(self.train,128),choose(self.real,48),
              choose(self.override,48),choose(self.repaired,24),choose(self.sole,24)))

def loss(model,d,sample):
    w=int(d.count[sample,1].max());groups=np.maximum(5,d.group[sample])
    packed=[];order=[]
    for width in np.unique(groups):
        loc=np.flatnonzero(groups==width)
        for start in range(0,len(loc),max(1,9216//2**int(width))):
            ix=loc[start:start+max(1,9216//2**int(width))]
            j,args=d.batch(sample[ix])
            action,gate,life,pred=model(*args,teach=d.h[j,6])
            packed.append((F.pad(action,(0,0,0,w-action.size(1)),value=-1.e4),gate,life,pred))
            order.extend(ix)
    perm=torch.as_tensor(np.argsort(order),device="cuda")
    j=torch.as_tensor(sample,dtype=torch.long,device="cuda")
    action,gate,life,pred=[torch.cat(x)[perm] for x in zip(*packed)]
    h=d.h[j];r=torch.arange(len(j),device="cuda")
    prefer=d.prefer[j];solved=d.support[j];changed=d.m[j]
    keep=d.same[j];both=d.dual[j]
    take=h[:,6];old=h[:,5]
    def mean(x,w):return (x*w).sum()/w.sum().clamp_min(1.)
    # If both paths are certified, maximize mass of their UNION.
    # The alternate whose verification failed is censored: learning its
    # lower support is not equivalent to scoring the move as a game loss.
    z=action[:,:,0].log_softmax(1)
    y=z[r,take];b=z[r,old]
    choice=torch.where(both>0,torch.logaddexp(y,b),torch.where(prefer>0,y,b))
    weight=.18+solved*.2+prefer*.85+d.save[j]*.47
    mimic=-mean(choice,weight)
    # A separate binary predictor compares counterfactual suffix survival
    # to completion by the original policy, on natural and marginal data.
    c=action[:,:,1];flag=c[r,take];inc=c[r,old]
    pair=mean(F.softplus(1.1+inc-flag),prefer*(1.+d.win[j]+d.save[j]))
    keep_loss=mean(F.softplus(-inc),keep)
    authentic=mean(F.softplus(-flag),solved)
    unproved=mean(F.softplus(inc),changed*prefer*(.5+d.win[j]))
    # Real suffix is after the first decision. Neither an actual future
    # feature nor an opponent choice is an input to any inference.
    truth=d.life[j]
    horizon=mean(F.binary_cross_entropy_with_logits(life,truth,reduction="none").mean(1),solved)
    events=mean(F.smooth_l1_loss(pred,d.future[j],reduction="none",beta=.12).mean(2),
                solved[:,None]*truth[:,1:])
    # Restore the base rate of sampled physical decisions before fitting
    # proof availability and need for intervention.
    def bce(i,target,k):
        label=target[:128]
        return mean(F.binary_cross_entropy_with_logits(gate[:128,i],label,reduction="none"),
                    d.weight[j[:128]]*(1.+k*label))
    gates=bce(0,solved,3.)+bce(1,prefer,12.)
    value=mimic+.32*pair+.14*(keep_loss+authentic+unproved)+.37*gates+.12*horizon+1.85*events
    return value

@torch.no_grad()
def assess(model,d,idx,threshold=None):
    model.eval()
    outputs=[]
    for k in np.unique(d.group[idx]):
        cases=idx[d.group[idx]==k];stride=min(256,max(1,8192//2**int(k)))
        for a in range(0,len(cases),stride):
            subset=cases[a:a+stride];j,q=d.batch(subset)
            act,lead=propose(*model(*q),q[-1])
            outputs.append((subset,act.cpu().numpy(),lead.cpu().numpy()))
    i,act,lead=map(np.concatenate,zip(*outputs))
    h=d.h[i].cpu().numpy();w=d.propensity[i]
    if threshold is None:
        # Calibration chooses an intervention FREQUENCY, never the
        # most flattering outcome. The diagnostic cannot tune the model.
        order=np.argsort(-lead);cut=np.searchsorted(np.cumsum(w[order]),.10*len(np.unique(d.gid[i])))
        threshold=max(.012,float(lead[order[min(len(i)-1,cut)]]))
    ray=(act!=h[:,5])&(lead>=threshold)
    success=ray&d.override[i]&(act==h[:,6])
    neutral=ray&d.both[i]&(act==h[:,6])
    return dict(terms=len(i),fixed=float(threshold),choices=int(ray.sum()),mass=int(w[ray].sum()),
             new=int(success.sum()),unnecessary=int(neutral.sum()),
             enough=int((success&d.sole[i]).sum()),first_saved=int((success&d.rescue[i]).sum()),
             supplied=int(d.rescue[i].sum()),unverified=int(w[ray&~(success|neutral)].sum()),
             precision=float(success.sum()/max(1,w[ray].sum())))
def run(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    rng=np.random.default_rng(c.seed);c.out.mkdir()
    d=Tape(c)
    source=sha(__file__)
    job=dict(schema=FORMAT,actor=d.p["actor"],parent=d.p["correction"],bank=d.p["bank"],
        finish=d.p["finish"],width=c.width,source=source)
    save(c.out/"protocol.json",dict(**job,split="train",data=d.links,seed=c.seed,steps=c.steps,
        counts="Each 4352 origin set: fit [0,3264). Calibrate/diagnose only last 544+544 new roots. Exclude old holdouts.",
        rule="new > unresolved and at least two first rescues on diagnostic; evaluate fresh games separately"))
    def progress(phase,n):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,steps=n,roots=n,requested=c.steps))
    progress("train",0)
    model=Option(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.00093,weight_decay=.027)
    scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00009)
    print("SUPPORT",len(d.train),int(d.real[d.train].sum()),int(d.repaired[d.train].sum()),int(d.sole[d.train].sum()),flush=True)
    model.train()
    for i in range(1,c.steps+1):
        opt.zero_grad(set_to_none=True)
        v=loss(model,d,d.sample(rng))
        if not torch.isfinite(v):raise ValueError("divergence")
        v.backward();nn.utils.clip_grad_norm_(model.parameters(),2.)
        opt.step();scheduler.step()
        if i%160==0 or i==c.steps:
            print("TRAIN",i,float(v.detach()),flush=True);progress("train",i)
    cal=assess(model,d,d.tune);audit=assess(model,d,d.check,cal["fixed"])
    trial=bool(audit["new"]>audit["unverified"] and audit["first_saved"]>=2)
    file=c.out/"option.pt"
    torch.save(dict(**job,state=model.state_dict(),threshold=cal["fixed"]),file)
    reopen=c.out/"restart.pt"
    torch.save(dict(weight=sha(file),optimizer=opt.state_dict(),steps=c.steps,schedule=scheduler.state_dict(),
               rng=rng.bit_generator.state,torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state()),reopen)
    result=dict(sha=sha(file),restart=sha(reopen),trial=trial,calibration=cal,diagnostic=audit,rows=len(d.train),
              stepped=c.steps,actions=int(d.override[d.train].sum()),paired=int(d.repaired[d.train].sum()),
              different=int(d.sole[d.train].sum()),equivalent=int(d.both[d.train].sum()),parameters=sum(p.numel() for p in model.parameters()))
    save(c.out/"summary.json",result);print("SEALED",result,flush=True);progress("done",c.steps)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","previous","paired","parent"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("width","seed","generation","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
