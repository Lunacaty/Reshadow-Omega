"""Learn when an executable terminal segment exists and order its actions.
All labels come from completed synthetic teacher streams. This student sees
no observer annotations, deck IDs, card IDs, future draws or search signals.
"""
import argparse,gzip,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import save,sha

def block(n,d):
    return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))

def anonymous(y):
    # Strip action index, subject/target slots and copied entity ordinals.
    return torch.cat((y[...,:12],y[...,15:33],y[...,34:85],y[...,86:137],y[...,138:]),-1)

class Finish(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.context=block(15+192,d)
        self.normalizer=nn.LayerNorm(192)
        self.embed=block(51,d)
        self.zone=block(d*3,d)
        self.act=block(166,d)
        self.menu=block(d*4,d)
        self.plan=block(d*3,d)
        self.success=nn.Linear(d,2)
        self.duration=nn.Linear(d,10)
        self.suffix=nn.Linear(d,166)
        self.again=block(166+10,d)
        self.action=block(d*6,d)
        self.final=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.095),nn.Linear(d,2))
    @staticmethod
    def summary(table,pad):
        return (table.masked_fill(pad[:,:,None],0.).sum(1)/
                (~pad).sum(1,keepdim=True).clamp_min(1),table.masked_fill(pad[:,:,None],-1e3).amax(1))
    def forward(self,g,x,y,actor,ep,pad):
        # The public menu is a set. No ties can be resolved by hidden keys.
        s=self.context(torch.cat((g[:,:15],self.normalizer(actor)),1))
        entities=self.embed(torch.cat((x[:,:,:17],x[:,:,18:]),2))
        ctx=self.zone(torch.cat((s,*self.summary(entities,ep)),1))
        a=self.act(anonymous(y))
        scene=ctx[:,None,:].expand_as(a)
        def by_slot(column):
            tag=(y[:,:,column]*32).round().long()
            return torch.gather(F.pad(entities,(0,0,1,0)),1,tag[:,:,None].expand_as(a))
        subject=by_slot(12);target=by_slot(13)
        menu=self.menu(torch.cat((a,subject,target,a*scene),2))
        plan=self.plan(torch.cat((ctx,*self.summary(menu,pad)),1))
        chance=self.success(plan)
        left=self.duration(plan)
        suffix=self.suffix(plan)
        intent=self.again(torch.cat((suffix,left.softmax(1)),1))
        direction=intent[:,None,:].expand_as(a)
        query=self.action(torch.cat((a,menu,scene,direction,menu*direction,menu*scene),2))
        move=self.final(query).masked_fill(pad[:,:,None],-1.e4)
        return move,chance,left,suffix

def endings(root,score,owner):
    # Recover a finishing owner's actual last action including terminals
    # resolved in a public choice, which have no final attack stamp.
    last=[None]*len(score)
    with gzip.open(root/"arena/private_steps.jsonl.gz") as f:
        for rec in map(json.loads,f):
            s=rec.get("stamp")
            if s:
                gid=s["i"]*2+s["lseat"]
                last[gid]=(s["seat"],s["turn"],s["kind"],int(rec["terminal"]),s["step"]+1)
            elif "prompt" in rec and rec["prompt"]!="Mulligan":
                i=rec["game"]
                if last[i] is not None and last[i][4]==rec["step"] and last[i][0]==rec["seat"]:
                    last[i]=(*last[i][:3],2,rec["step"])
    result=np.full(len(score),-10,dtype=np.int32)
    for i,row in enumerate(last):
        if row is not None and score[i]==1 and row[0]==owner[i] and row[2]!="EndTurn" and row[3]>0:
            result[i]=row[1]
    return result

class Stream:
    def __init__(self,c):
        rows=[];self.report=[]
        for path in c.streams:
            raw=lambda p:json.loads((path/p).read_text())
            cfg,stat=raw('protocol.json'),raw('summary.json')
            if (cfg['split']!='train' or not cfg['learn_live'] or not raw('arena/design.json')['training_critic']
                or cfg['weights']!=sha(c.init) or stat['unknown'] or stat['incomplete'] or
                stat['teacher']['file']!=sha(path/'playbook.npz') or stat['complete']!=stat['deals']):
                raise ValueError('only sealed self-play streams')
            held=np.random.default_rng(302441+cfg["seed"]).permutation(stat["deals"])%6==0
            owner=np.repeat(raw("assignment.json")["seat"],2)
            with np.load(path/"playbook.npz",allow_pickle=False) as data:
                h=data["h"].astype(np.int32);chosen=data["actual"].astype(np.int32)
                result=data["outcome"];gid=h[:,0]
                terminal=endings(path,result,owner)
                done=terminal[gid]==h[:,1]
                change=chosen!=h[:,4]
                correct=done&change
                # A suffix is a permutation-sensitive average of public
                # action features from now until this actor leaves the turn.
                # It is a supervised output only, never teacher-forced.
                na=h[:,3]
                choices=data["y"]
                start=np.r_[0,na.cumsum()[:-1]]
                mat=choices[start+chosen].astype(np.float32)
                future=np.zeros_like(mat)
                left=np.zeros(len(h),dtype=np.int16)
                queue=np.zeros((len(owner),mat.shape[1]),np.float32)
                norm=np.zeros(len(owner),np.float32);counter=np.zeros(len(owner),np.int16)
                for ix in np.flatnonzero(done)[::-1]:
                    j=gid[ix]
                    queue[j]=.78*queue[j]+mat[ix]
                    norm[j]=.78*norm[j]+1
                    future[ix]=queue[j]/norm[j]
                    left[ix]=counter[j];counter[j]+=1
                hold=held[gid//2]
                rows.append(dict(g=data['g'],x=data['x'],y=choices,a=data['a'],p=data['p'],
                    ne=h[:,2],na=na,policy=chosen,old=h[:,4],direct=h[:,11]>0,success=done,
                    correction=correct,hold=hold,later=future.astype(np.float16),left=np.minimum(left,9)))
                self.report.append(dict(source=path.name,receipt=stat["teacher"]["file"],seed=int(cfg["seed"]),
                    openings=len(held),rows=len(gid),finishes=int((terminal>0).sum()),choices=int(done.sum()),
                    relevant=int(correct.sum()),assist=int((correct&(h[:,11]>0)).sum())))
            print("FINISH-SET",path.name,len(gid),int(correct.sum()),flush=True)
            save(c.job/"public.json",dict(phase='collect',generation=c.generation,roots=len(rows),requested=len(c.streams)))
        self.data={k:torch.from_numpy(np.concatenate([s.pop(k) for s in rows])).cuda() for k in tuple(rows[0])}
        self.lens=[self.data[k].cpu().numpy() for k in ('ne','na')]
        self.ptr=[torch.as_tensor(np.r_[0,y.cumsum()[:-1]],device="cuda") for y in self.lens]
        obs=self.data
        ok=~obs['hold'];win=obs['success'];fix=obs['correction']
        self.bags=[torch.where(v)[0].cpu().numpy() for v in
            (ok,ok&win,ok&fix,ok&fix&obs['direct'],ok&win&(obs['left']>=3))]
        self.held=torch.where(~ok)[0].cpu().numpy()
        self.held=self.held[np.argsort(self.lens[1][self.held])]
        if not all(map(len,self.bags)):raise ValueError("no successful trajectory")
    def batch(self,idx):
        i=torch.as_tensor(idx,device="cuda")
        def pointer(side):
            count=self.lens[side]
            step=torch.arange(int(count[idx].max()),device=i.device)
            mask=step[None,:]>=self.data[("ne","na")[side]][i,None]
            return (self.ptr[side][i,None]+step).masked_fill(mask,0),mask
        px,ep=pointer(0);py,pad=pointer(1)
        obs=self.data
        inputs=obs["g"][i].float(),obs["x"][px].float(),obs["y"][py].float().masked_fill(pad[:,:,None],0.),obs["a"][i].float(),ep,pad
        labels={k:obs[k][i] for k in ("success","correction","policy","old","direct","later","left")}
        return inputs,labels,obs["p"][py].float().masked_fill(pad,-1.e4)
    def sample(self,c,rng):
        sizes=(np.array([.44,.15,.16,.14,.11])*c.batch).astype(int);sizes[0]+=c.batch-sizes.sum()
        return np.concatenate([rng.choice(b,n) for n,b in zip(sizes,self.bags)])

def loss(model,batch):
    inputs,labels,raw=batch
    m,h,d,u=model(*inputs)
    win=labels["success"].float()
    correct=labels["correction"].float()
    def part(loss,w):return (loss*w).sum()/w.sum().clamp_min(1.)
    guess=m[:,:,0]
    # Learning a direction and learning when to intervene are separate.
    # Channel 0 has its own softmax; channel 1 explicitly repairs the
    # current policy without changing all of its early-game preferences.
    repair=raw+2.*m[:,:,1]
    target=labels["policy"].long()
    own=F.cross_entropy(guess,target,reduction="none")
    base=F.cross_entropy(repair,target,reduction="none")
    prior=raw.log_softmax(1)
    drift=(prior.exp()*(prior-repair.log_softmax(1))).sum(1)
    norm=F.cross_entropy(d,labels["left"].long(),reduction="none")
    suffix=F.smooth_l1_loss(u,anonymous(labels["later"].float()),reduction="none",beta=.08).mean(1)
    # Forecast heads receive natural-frequency samples only, not oversampled
    # wins. Calibrate later on unopened deals of these training streams.
    natural=len(win)-sum(int(p*len(win)) for p in (.15,.16,.14,.11))
    probability=F.binary_cross_entropy_with_logits(h[:natural,0],win[:natural])
    det=F.binary_cross_entropy_with_logits(h[:natural,1],correct[:natural],
                 pos_weight=torch.tensor([16.],device=win.device))
    return (part(own,win)+.65*part(base,win)+.38*part(drift,1.-win)+
            .7*probability+.3*det+.17*part(norm,win)+2.2*part(suffix,win))

def decode(model,g,x,y,ctx,ep,pad,raw):
    m,h,d,_=model(g.float(),x.float(),y.float(),ctx.float(),ep,pad)
    judge=h.sigmoid()
    route=m[:,:,0].masked_fill(pad,-1.e4)
    repair=(raw+2.*m[:,:,1]).masked_fill(pad,-1.e4)
    residual=repair.argmax(1)
    pair=route.softmax(1)*repair.softmax(1)
    action=pair.argmax(1)
    same=route.argmax(1)==residual
    idx=torch.arange(len(g),device=g.device)
    support=pair[idx,action].sqrt()
    correct=judge[:,1]
    reach=judge[:,0]
    # An action may start or continue the learned sequence. No resource,
    # immediately lethal rule, named play, or card-specific threshold.
    merit=reach*support.sqrt()*(.35+.65*correct.sqrt())*(.6+.4*same.float())
    return action,residual,route.argmax(1),merit,reach,d.argmax(1)

@torch.no_grad()
def observe(net,ds):
    net.eval()
    result=[]
    for i in range(0,len(ds.held),320):
        inputs,z,p=ds.batch(ds.held[i:i+320])
        a,b,c,merit,reach,left=decode(net,*inputs,p)
        result.append(torch.stack((a,b,c,merit,reach,left,z["policy"],z["old"],
             z["success"],z["correction"],z["direct"],z["left"]),1).cpu().numpy())
    a,b,c,merit,reach,left,target,old,win,change,hint,distance=np.concatenate(result).T
    eligible=(change>0)&(hint>0);done=win>0
    curves=[]
    for bound in (0.,.1,.2,.3,.4,.5,.6,.7,.8,.9):
        use=(a!=old)&(merit>=bound)
        curves.append(dict(gate=bound,changes=int(use.sum()),inside=int((use&done).sum()),
            correct=int((use&done&(a==target)).sum()),hits=int((use&eligible&(a==target)).sum()),
            setup=int((use&eligible&(distance>=2)&(a==target)).sum()),
            stable_cost=int((use&done&(old==target)).sum()),earlier=int((use&~done).sum())))
    result=dict(rows=len(a),wins=int(done.sum()),corrections=int(change.sum()),
       assisted=int(eligible.sum()),setup=int((eligible&(distance>=2)).sum()),
       execution=[int((v[done]==target[done]).sum()) for v in (old,a,b,c)],
       score=float(np.mean((reach-win)**2)),prior=float(np.mean((win-np.mean(win))**2)),curve=curves)
    net.train()
    return result

def train(c):
    torch.set_num_threads(1)
    np.random.seed(c.seed);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed+43)
    c.out.mkdir()
    save(c.out/"protocol.json",dict(seed=c.seed,base=sha(c.init),steps=c.steps,width=c.width,batch=c.batch,
         purpose="actual natural terminal-turn completion; no observer or rule labels",source=sha(__file__)))
    ds=Stream(c)
    model=Finish(c.width).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=c.rate,weight_decay=.03,fused=True)
    schedule=torch.optim.lr_scheduler.OneCycleLR(opt,c.rate,total_steps=c.steps,pct_start=.09)
    n=sum(p.numel() for p in model.parameters())
    print("CLOSER",n,len(ds.held),[len(q) for q in ds.bags])
    for i in range(1,c.steps+1):
        data=ds.batch(ds.sample(c,rng))
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cuda",dtype=torch.bfloat16):
            objective=loss(model,data)
        objective.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),2.,error_if_nonfinite=True)
        opt.step();schedule.step()
        if i%80==0 or i in (1,c.steps):
            v=round(float(objective.detach()),6)
            print("CLOSER",i,c.steps,v,flush=True)
            save(c.job/"public.json",dict(phase="train",generation=c.generation,roots=i,
                 requested=c.steps,steps=i,batches=i,loss=v))
    stats=observe(model,ds)
    weight=c.out/"finish.pt"
    torch.save(dict(kind="terminal-suffix-1",base=sha(c.init),source=sha(__file__),seed=c.seed,
        width=c.width,steps=c.steps,state=model.state_dict(),optimizer=opt.state_dict(),
        scheduler=schedule.state_dict(),torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state(),
        numpy_rng=rng.bit_generator.state),weight)
    save(c.out/"summary.json",dict(streams=ds.report,steps=c.steps,parameters=n,training_rows=len(ds.bags[0]),
            sources=[len(q) for q in ds.bags],held=stats,sha=sha(weight),gpu_alloc=int(torch.cuda.max_memory_allocated())))
    print("SEALED",stats["execution"],stats["curve"][5])
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=c.steps,requested=c.steps,
          steps=c.steps,batches=c.steps,loss=v))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","init"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","generation","steps","batch","width"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--streams",nargs="+",type=Path,required=True)
    p.add_argument("--rate",type=float,required=True)
    train(p.parse_args())