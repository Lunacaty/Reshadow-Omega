"""R53: distill solver interventions, not copies of entire winning games.

The frozen proposer contributes public features but performs no simulation.
Learn a legal action, evidence for stepping in, and a latent description of
the remaining sequence. Future actions are supervisory data only.
"""
from pathlib import Path
import argparse,json,math
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import save,sha,ROSTER
from finish_sequence import block,anonymous
from terminal_navigator import Prior

FORMAT="sibling-reprise-v1"
HEAD="7a57dfd5cb66"
def read(p):return json.loads(p.read_text())

def pool(x,pad):
    return (x.masked_fill(pad[:,:,None],0.).sum(1)/(~pad).sum(1,keepdim=True),
            x.masked_fill(pad[:,:,None],-1e4).amax(1))

class Reprise(nn.Module):
    def __init__(self,width=56):
        super().__init__();d=width
        self.seed=Prior().eval().requires_grad_(False)
        self.entity=block(51,d)
        self.context=block(16+2*d,d)
        self.menu=block(166+2*d+4,d)
        self.keys=nn.Linear(d,d,bias=False)
        self.queries=nn.Linear(d,d,bias=False)
        self.neighbors=nn.Linear(d,d)
        self.joint=block(d*5,d)
        self.purpose=block(d*4,d)
        self.proof=nn.Linear(d,2)
        self.window=nn.Linear(d,9)
        self.future=nn.Linear(d,166)
        self.intent=block(166+9,d)
        self.read=nn.Sequential(block(d*7,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.1),nn.Linear(d,1))
    def forward(self,g,x,y,ep,pad,base):
        # Entity pointers only gather public vectors. Neither absolute
        # ordinals nor observer-specific IDs are fed to the network.
        ent=torch.cat((x[:,:,:17],x[:,:,18:]),2).float()
        event=anonymous(y.float())
        row=torch.arange(len(g),device=g.device)
        with torch.no_grad():
            state=torch.cat((g[:,:15].float(),*pool(ent,ep),*pool(y[:,:,:12].float(),pad),
                 torch.log1p((~ep).sum(1,keepdim=True).float()),
                 torch.log1p((~pad).sum(1,keepdim=True).float()),g[:,:1]*0),1)
            gate,scores=self.seed(state,F.pad(event,(0,2)),pad)
            rel=(scores-scores.amax(1,keepdim=True)).clamp(-9.,0.)/6.
            reference=(torch.arange(pad.size(1),device=g.device)[None]==base[:,None]).float()
            hints=torch.stack((rel,scores.softmax(1),reference,rel-rel[row,base,None]),2)
        embed=self.entity(ent)
        scene=self.context(torch.cat((g[:,:15],gate[:,None].clamp(-7,7)/4,*pool(embed,ep)),1))
        lookup=F.pad(embed.masked_fill(ep[:,:,None],0.),(0,0,1,0))
        def target(n):
            v=(y[:,:,n]*32).round().long().clamp(0,x.size(1))
            return torch.gather(lookup,1,v[:,:,None].expand(-1,-1,embed.size(2)))
        menu=self.menu(torch.cat((event,target(12),target(13),hints),2))
        advice=menu[row,base][:,None].expand_as(menu)
        score=(self.queries(menu)@self.keys(menu).transpose(1,2))/math.sqrt(menu.size(2))
        adjacent=(score.masked_fill(pad[:,None,:],-1e4).softmax(2)@self.neighbors(menu))
        e=scene[:,None].expand_as(menu)
        joint=self.joint(torch.cat((menu,menu*e,menu-advice,adjacent,adjacent*menu),2))
        plan=self.purpose(torch.cat((scene,*pool(joint,pad),joint[row,base]),1))
        duration=self.window(plan)
        trace=self.future(plan)
        future=self.intent(torch.cat((trace,duration.softmax(1)),1))[:,None].expand_as(menu)
        move=self.read(torch.cat((menu,e,future,joint,joint*future,joint*e,joint-advice),2)).squeeze(2)
        return move.masked_fill(pad,-1e4),self.proof(plan),duration,trace

def decision(output,base):
    move,proof,_,_=output
    choice=move.argmax(1)
    prob=move.softmax(1)
    row=torch.arange(len(base),device=base.device)
    margin=prob[row,choice]-prob[row,base]
    score=proof[:,0].sigmoid()*proof[:,1].sigmoid()*margin
    return choice,score

class Records:
    def __init__(self,c):
        protocol=read(c.data/"protocol.json")
        summary=read(c.data/"summary.json")
        tape=summary["tape"]
        if (protocol["split"]!="train" or protocol["solver"]!=12 or summary["unknown"] or
             summary["mulligan_difference"] or summary["unchanged_mismatch"] or
             sha(c.data/"public_interventions.npz")!=tape["sha"] or tape["schema"]!="anonymous-pre-action-1" or
             sha(c.data/"assignment.json")!=protocol["assignment"] or
             sha(c.data/"arena/games.jsonl")!=summary["receipt"] or
             sha(c.prior/"prior.bin")!=protocol["weights"] or sha(c.prior/"summary.json")!=protocol["recipe"]):
            raise ValueError("requires sealed natural training data")
        seed=torch.load(c.prior/"prior.pt",map_location="cpu",weights_only=True)
        if not (sha(c.prior/"prior.pt").startswith(HEAD) and seed["wire"]==protocol["weights"]):raise ValueError("unbound starting prior")
        self.seed=seed["model"];self.info=protocol;self.receipt=tape
        with np.load(c.data/"public_interventions.npz",allow_pickle=False) as z:
            h=z["h"].astype(int);g=z["g"];x=z["x"];y=z["y"]
            gain=z["gain"];outcome=z["score"];eligible=z["eligible"]
        deals=summary["deals"]
        if deals!=4352 or len(eligible)!=deals or not np.all(np.array(read(c.data/"assignment.json")["active"])[h[:,0]//2]==h[:,0]):
            raise ValueError("training orientation")
        self.gid=h[:,0]//2
        self.n=deals
        self.train=np.flatnonzero(self.gid<3264)
        self.tune=np.flatnonzero((self.gid>=3264) & (self.gid<3808))
        self.check=np.flatnonzero(self.gid>=3808)
        self.group=np.maximum(np.ceil(np.log2(np.maximum(h[:,3],h[:,4]))).astype(int),1)
        def store(a,dtype):
            return torch.as_tensor(a,dtype=dtype,device="cuda")
        self.g=store(g,torch.float32)
        self.x=store(x,torch.float16)
        self.y=store(y,torch.float16)
        self.h=store(h,torch.long)
        self.count=h[:,3:5]
        self.offset=store(self.count.cumsum(0)-self.count,torch.long)
        self.score=store(outcome[h[:,0]],torch.float32)
        self.delta=store(gain[self.gid],torch.float32)
        yes=(h[:,7]>0)&(outcome[h[:,0]]==1.)
        changed=(h[:,5]!=h[:,6])
        self.positive=yes
        self.correct=yes&changed
        self.rescue=self.correct&(gain[self.gid]>0.)
        self.importance=store(np.where(h[:,7]>0,1,tape["rate"]),torch.float32)
        position=h[:,4].cumsum()-h[:,4]+h[:,6]
        target=anonymous(torch.from_numpy(y[position]).float()).numpy()
        remain=np.zeros(len(h),int);suffix=np.zeros((len(h),166),"f")
        memory={}
        for i in np.flatnonzero(yes)[::-1]:
            key=(h[i,0],h[i,1])
            n,arr=memory.get(key,(0,np.zeros(166,"f")))
            remain[i]=min(8,n)
            if n:suffix[i]=arr/n
            memory[key]=n+1,arr+target[i]
        self.future=store(suffix,torch.float32)
        self.duration=store(remain,torch.long)
        self.targets=store(yes,torch.float32)
        self.adjustments=store(self.correct,torch.float32)
        if min(len(self.train),len(self.tune),len(self.check))<100:raise ValueError("unsupported split")
    def batch(self,index):
        j=torch.as_tensor(index,device="cuda",dtype=torch.long)
        h=self.h[j]
        def gather(q,table):
            r=torch.arange(int(self.count[index,q].max()),device="cuda")[None,:]
            count=h[:,3+q,None]
            return table[self.offset[j,q,None]+torch.minimum(r,count-1)].float(),r>=count
        x,ep=gather(0,self.x);y,pad=gather(1,self.y)
        return j,(self.g[j],x,y,ep,pad,h[:,5])
    def draw(self,rng):
        # Natural sample estimates the gate. Oversampling the rare recovered
        # trajectories influences only ordering and sequence supervision.
        base=rng.choice(self.train,160)
        positive=rng.choice(self.train[self.positive[self.train]],64)
        conflict=rng.choice(self.train[self.correct[self.train]],48)
        causal=rng.choice(self.train[self.rescue[self.train]],32)
        return np.concatenate((base,positive,conflict,causal))

def optimize(model,records,sample):
    # Bucket wide menus without losing any legal action. Restore the
    # natural/oversampled split before computing propensity weights.
    width=int(records.count[sample,1].max())
    if width<=40:
        j,inputs=records.batch(sample)
        move,proof,length,future=model(*inputs)
    else:
        result=[];mapped=[]
        bucket=np.maximum(5,records.group[sample])
        for bi in np.unique(bucket):
            keep=np.flatnonzero(bucket==bi)
            chunk=max(1,(1024*1024)//(4**int(bi)))
            for k in range(0,len(keep),chunk):
                pos=keep[k:k+chunk]
                jj,args=records.batch(sample[pos])
                m,p,l,f=model(*args)
                result.append((F.pad(m,(0,width-m.size(1)),value=-1.e4),p,l,f))
                mapped.extend(pos)
        j=torch.as_tensor(sample,device="cuda",dtype=torch.long)
        order=torch.as_tensor(np.argsort(mapped),device="cuda")
        move,proof,length,future=[torch.cat(row)[order] for row in zip(*result)]
    h=records.h[j]
    act=F.cross_entropy(move,h[:,6],reduction="none")
    deadline=F.cross_entropy(length,records.duration[j],reduction="none")
    effect=F.smooth_l1_loss(future,records.future[j],beta=.075,reduction="none").mean(1)
    # Only the natural tranche defines the base rate; restore the sampled
    # unguided actions' original mass before computing either confidence.
    def mean(x,w):return (x*w).sum()/w.sum().clamp_min(1.)
    real=records.targets[j];edit=records.adjustments[j]
    def cal(k,y,weight):
        err=F.binary_cross_entropy_with_logits(proof[:160,k],y[:160],reduction="none")
        return mean(err,records.importance[j[:160]]*(1.+weight*y[:160]))
    factual=cal(0,real,3.);amend=cal(1,edit,7.)
    return (mean(act,real)+.65*factual+.52*amend+.15*mean(deadline,real)
            +1.04*mean(effect,real)+.09*mean(act[:160],1.-real[:160]))

@torch.no_grad()
def assess(net,d,idx,cut=None):
    net.eval()
    decisions=[];prob=[];order=[]
    for bucket in np.unique(d.group[idx]):
        cases=idx[d.group[idx]==bucket]
        group_size=min(256,max(1,(1024*1024)//(4**int(bucket))))
        for i in range(0,len(cases),group_size):
            part=cases[i:i+group_size];j,x=d.batch(part)
            q,p=decision(net(*x),x[-1])
            decisions.append(q.cpu().numpy());prob.append(p.cpu().numpy());order.append(part)
    order=np.concatenate(order);q=np.concatenate(decisions);p=np.concatenate(prob)
    h=d.h[order].cpu().numpy();w=d.importance[order].cpu().numpy()
    corrected=d.correct[order];new=(q!=h[:,5])
    # Fixed intervening frequency first, outcome check second. This does not
    # select by optical performance on the held-out natural origins.
    if cut is None:
        positions=np.argsort(-p)
        budget=.26*len(np.unique(d.gid[order]))
        k=np.searchsorted(np.cumsum(w[positions]),budget)
        cut=max(.015,float(p[positions[min(k,len(positions)-1)]]))
    on=(p>=cut)&new
    agree=on&corrected&(q==h[:,6])
    counter=on & ~agree
    report=dict(rows=len(order),games=len(np.unique(d.gid[order])),threshold=cut,
            confirmed=int(agree.sum()),misses=float(w[counter].sum()),triggered=float(w[on].sum()),
            teacher_changes=int(corrected.sum()),recoveries=int(d.rescue[order].sum()),
            recovered=int((agree&d.rescue[order]).sum()),
            precision=float(agree.sum()/max(1,w[on].sum())))
    return report

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    data=Records(c)
    info=data.info
    save(c.out/"protocol.json",dict(schema=FORMAT,source=sha(__file__),split="train",data=data.receipt["sha"],
                openings="0:3264 fit, 3264:3808 calibrate, 3808:4352 diagnose",seed=c.seed,
                bank=info["bank"],actor=info["actor"],finish=info["finish"],proposer=info["weights"],
                width=c.width,steps=c.steps))
    def beat(phase,i):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=i,requested=c.steps,steps=i))
    beat("learn",0)
    net=Reprise(c.width).cuda();net.seed.load_state_dict(data.seed)
    trainable=[p for p in net.parameters() if p.requires_grad]
    opt=torch.optim.AdamW(trainable,lr=.0012,weight_decay=.03)
    scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,c.steps,eta_min=.00016)
    net.train()
    print("START",len(data.train),int(data.positive[data.train].sum()),int(data.rescue[data.train].sum()),flush=True)
    for i in range(1,c.steps+1):
        sample=data.draw(rng)
        opt.zero_grad(set_to_none=True)
        loss=optimize(net,data,sample)
        if not torch.isfinite(loss):raise ValueError("training divergence")
        loss.backward()
        nn.utils.clip_grad_norm_(trainable,2.)
        opt.step();scheduler.step()
        if i%200==0 or i==c.steps:beat("learn",i);print(i,float(loss),flush=True)
    cal=assess(net,data,data.tune);diag=assess(net,data,data.check,cal["threshold"])
    ok=bool(diag["confirmed"]>=25 and diag["precision"]>.40 and diag["triggered"]<=240)
    dst=c.out/"reprise.pt"
    torch.save(dict(version=FORMAT,bank=info["bank"],actor=info["actor"],finish=info["finish"],
          width=c.width,state=net.state_dict(),cut=cal["threshold"],source=sha(__file__)),dst)
    torch.save(dict(weight=sha(dst),optimizer=opt.state_dict(),schedule=scheduler.state_dict(),
          step=c.steps,rng=rng.bit_generator.state,torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state()),
          c.out/"restart.pt")
    result=dict(rows=len(data.h),fit=len(data.train),parameters=sum(p.numel() for p in trainable),
             paired=int(data.rescue[data.train].sum()),calibration=cal,diagnostic=diag,trial=ok,
             sha=sha(dst),restart=sha(c.out/"restart.pt"),steps=c.steps)
    save(c.out/"summary.json",result);print("SEALED",result,flush=True);beat("done",c.steps)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("data","out","job","prior"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","steps","generation","width"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
