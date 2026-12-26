"""R65. Learn WHICH alternative to test, not which card should be saved.

R64 compared a first move, and the SAME first move with two different
release times, using common random numbers. Predict paired changes rather
than fitting the favorable branch as the next action. An anonymous actor
sees neither future cards, the test results, deck IDs, nor object indices.
The result may only nominate a move to the engine for fresh adjudication.
"""
from pathlib import Path
import argparse,json,copy
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import sha,save,inputs

REV="conditional-effect-proposal-65"

def read(p):
    return json.loads(p.read_bytes())

class Marginal(nn.Module):
    """One direct action comparison, two conditional time estimates.

    Three categorical predictions:
       P(terminal loss/tie/gain of alternative vs pilot),
       P(terminal loss/tie/gain if holding to +1 vs no hold),
       P(terminal loss/tie/gain if holding to +2 vs no hold).
    Magnitude is symmetric; a real game draw contributes half a point.
    """
    def __init__(self):
        super().__init__()
        self.ex=nn.Sequential(nn.Linear(51,24),nn.SiLU())
        self.actor=nn.Sequential(nn.Linear(166,48),nn.SiLU(),nn.Linear(48,32))
        self.scene=nn.Sequential(nn.Linear(15+48+64,64),nn.SiLU(),nn.Linear(64,32))
        self.treatment=nn.Sequential(nn.Linear(6*32,80),nn.SiLU(),nn.Dropout(.12),
                                     nn.Linear(80,48),nn.SiLU(),nn.Linear(48,9))
    def forward(self,g,x,y,ep,pad,base):
        # Strip orientation and all ordinal/hash channels. Entity membership
        # is inferred by C# only when legally trying the paired intervention.
        ent=self.ex(torch.cat((x[...,:17],x[...,18:]),-1))
        legal=torch.cat((y[...,:12],y[...,15:33],y[...,34:85],y[...,86:137],y[...,138:]),-1)
        z=self.actor(legal)
        def pool(x,mask):
            return torch.cat((x.masked_fill(mask[...,None],0.).sum(1)/
                                (~mask).sum(1,keepdim=True).clamp(min=1),
                                x.masked_fill(mask[...,None],-1000.).amax(1)),1)
        context=self.scene(torch.cat((g[:,:15],pool(ent,ep),pool(z,pad)),1))
        i=torch.arange(len(g),device=g.device)
        b=z[i,base,None].expand_as(z);s=context[:,None].expand_as(z)
        features=torch.cat((s,b,z,z-b,s*(z-b),b*z),-1)
        return self.treatment(features).reshape(*y.shape[:2],3,3)

def net_gain(out):
    p=out.softmax(-1)
    return p[...,2]-p[...,0]

def score(logits,y,base):
    v=net_gain(logits)
    # Allow the estimated time component to propose an alternative, never
    # to impose a deferral. The engine knows exact subject/material identity.
    row=torch.arange(len(base),device=y.device)
    can_defer=((y[row,base,16]>0)&(y[row,base,17]>0))
    later=v[...,1:].amax(-1).relu()
    return v[...,0]+can_defer[:,None]*later

@torch.inference_mode()
def recommend(net,header,slab,e,a,k,base,pad):
    head=header[k.cpu().numpy()]
    n=16+e*52+a*172
    g,x,y,ep,_,_=inputs(head,slab[k.cpu(),:n],e,a,base.device)
    v=score(net(g,x,y,ep,pad,base),y,base)
    return v.masked_fill(pad,-torch.inf).scatter(1,base[:,None],-torch.inf).argmax(1)

def model(path):
    pack=torch.load(path,map_location="cpu",weights_only=True)
    if pack["version"]!=REV:raise ValueError("unknown proposal learner")
    net=Marginal()
    net.load_state_dict(pack["state"])
    return net.cuda().eval()

class Blocks:
    def __init__(self,p):
        pt=read(p/"protocol.json");s=read(p/"summary.json")
        if (pt["version"]!="paired-menu-64" or pt["split"]!="train"
            or sha(p/"opportunities.npz")!=s["tape"]["sha"] or sha(p/"arena/games.jsonl")!=s["receipt"]
            or s["unknown"] or s["mulligan_difference"] or s["complete"]!=pt["count"]
            or sha(p/"assignment.json")!=pt["assignment"]):
            raise ValueError("requires a sealed R64 training block")
        with np.load(p/"opportunities.npz",allow_pickle=False) as f:
            h,g,x,y,menu,size=[f[k] for k in ("h","g","x","y","menu","size")]
        self.p=pt
        self.source=sha(p/"summary.json")
        self.hand=h[:,0]//2
        self.turn=h[:,2]
        self.rows=len(h)
        self.width=h[:,4]
        self.ne=h[:,3]
        self.origin=h[:,5]
        self.second=h[:,6]
        start=size.cumsum()-size
        if (self.rows!=s["tape"]["rows"] or len(menu)!=size.sum() or
            len(x)!=self.ne.sum() or len(y)!=self.width.sum() or len(g)!=self.rows
            or np.any(menu[start,0]!=self.origin) or np.any(menu[start,1]!=0)
            or np.any(menu[start+1,0]!=self.second) or np.any(menu[start+1,1]!=0)
            or not np.isin(menu[:,2:],[-1,0,1,2]).all() or not np.isin(menu[:,1],[0,1,2]).all()):
            raise ValueError("bad public alternatives")
        sx=self.ne.cumsum()-self.ne;sy=self.width.cumsum()-self.width
        # Each row first asks whether the action differs from the pilot.
        # The timing rows compare against exactly the same unbound action.
        group=np.repeat(np.arange(self.rows),size)
        key=menu[:,0]+sy[group]
        nohold=menu[:,1]==0
        if len(set(key[nohold]))!=nohold.sum():raise ValueError("duplicate unbound arm")
        index=np.full(len(y),-1,dtype='i4');index[key[nohold]]=np.flatnonzero(nohold)
        parent=np.where(nohold,start[group],index[key])
        if np.any(parent<0):raise ValueError("missing no-wait sibling")
        a=menu[:,2:];b=menu[parent,2:]
        valid=(a>=0)&(b>=0)
        valid&=(menu[:,0]!=self.origin[group])[:,None]
        diff=(a-b)*.5
        label=np.stack((np.maximum(-diff,0),1-np.abs(diff),np.maximum(diff,0)),-1)
        labels=np.zeros((len(y),3,3),dtype='f')
        labels[key,menu[:,1]]=np.sum(label*valid[...,None],axis=1)*.5
        self.diagnostic={}
        for k in range(3):
            m=(menu[:,1]==k)&valid.all(1)
            u=diff[m].sum(1)
            self.diagnostic[str(k)]={"pairs":int(m.sum()),"better":int((u>0).sum()),
                 "worse":int((u<0).sum()),"same":int((u==0).sum()),
                 "opposite_worlds":int((diff[m].prod(1)<0).sum()),
                 "early_better":int(((u>0)&(self.turn[group[m]]<=4)).sum())}
        def gpu(x):return torch.from_numpy(x).cuda()
        self.g,self.x,self.y,self.target=[gpu(k) for k in (g,x,y,labels)]
        self.e0,self.a0,self.ec,self.ac,self.base,self.next=[gpu(t).long() for t in
                                             (sx,sy,self.ne,self.width,self.origin,self.second)]
    def batch(self,index):
        r=torch.as_tensor(index,device="cuda")
        ei=torch.arange(int(self.ne[index].max()),device="cuda")[None]
        ai=torch.arange(int(self.width[index].max()),device="cuda")[None]
        ep=ei>=self.ec[r,None];ap=ai>=self.ac[r,None]
        e=(self.e0[r,None]+ei).masked_fill(ep,0)
        a=(self.a0[r,None]+ai).masked_fill(ap,0)
        return ((self.g[r].float(),self.x[e].float(),self.y[a].float(),ep,ap,self.base[r]),
                self.target[a].masked_fill(ap[:,:,None,None],0.),self.next[r])

def train_loss(logits,y):
    # Ignore unobserved contrasts. No scoring the pilot or a non-tested
    # action as a tie, and no treating exhausted simulations as losses.
    cost=-(y*logits.log_softmax(-1)).sum((0,1,3))
    m=y.sum((0,1,3))
    return (cost/m.clamp_min(1)).mean()

@torch.no_grad()
def assess(net,data,ids):
    net.eval()
    sums=torch.zeros(3,device="cuda");mass=sums.clone()
    blocks=[]
    for pos in range(0,len(ids),160):
        q=ids[pos:pos+160];inputs,y,second=data.batch(q);base=inputs[-1]
        logits=net(*inputs)
        mass+=y.sum((0,1,3))
        sums-=(logits.log_softmax(-1)*y).sum((0,1,3))
        change=y[:,:,:,2]-y[:,:,:,0]
        approved=y[:,:,0].sum(-1)>.99
        approve_time=y[:,:,1:].sum(-1)>.99
        row=torch.arange(len(q),device="cuda")
        v=score(logits,inputs[2],base)
        pick=v.masked_fill(~approved,-torch.inf).argmax(1)
        normal=change[row,pick,0]
        reference=change[row,second,0]
        uniform=(change[:,:,0]*approved).sum(1)/approved.sum(1).clamp_min(1)
        original=approved[row,second]
        # Diagnostic time decisions only, with access restricted to choices
        # that were actually tested. Do not add the ex post best duration.
        wait=net_gain(logits)[:,:,1:].masked_fill(~approve_time,-torch.inf)
        best,j=wait.flatten(1).max(1)
        opportunity=approve_time.flatten(1).any(1)
        dt=change[:,:,1:].flatten(1)[row,j]
        blocks.append(torch.stack((original,normal,reference,uniform,pick!=second,
             approved.sum(1),best,opportunity,dt,torch.as_tensor(data.turn[q],device="cuda")),1).cpu().numpy())
    raw=np.concatenate(blocks)
    def report(mask):
        r=raw[(raw[:,0]>0)&mask&(raw[:,5]>1)]
        return dict(groups=len(r),chosen=float(r[:,1].sum()),second=float(r[:,2].sum()),
                    uniform=float(r[:,3].sum()),better_than_second=int((r[:,1]>r[:,2]).sum()),
                    worse_than_second=int((r[:,1]<r[:,2]).sum()),changes=int(r[:,4].sum()))
    d=raw[raw[:,7]>0];k=max(1,len(d)//5)
    t=d[d[:,6].argsort()[-k:]]
    return dict(rows=len(raw),nll=(sums/mass.clamp_min(1)).tolist(),
         alternate=report(raw[:,9]>=0),early=report(raw[:,9]<=4),
         delay={"groups":len(d),"average":float(d[:,8].mean()),"top_n":len(t),
                "top_mean":float(t[:,8].mean()),"top_better":int((t[:,8]>0).sum()),
                "top_worse":int((t[:,8]<0).sum())})

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed);net=Marginal().cuda()
    c.out.mkdir()
    data=Blocks(c.source)
    # A complete natural start, not one decision, defines the split.
    group=rng.permutation(data.p["count"])%8
    split=group[data.hand]
    order=np.argsort(data.width+data.ne,kind="stable")
    train=order[split[order]<6];tune=order[split[order]==6];test=order[split[order]==7]
    blocks=np.array_split(train,max(1,len(train)//192))
    print('Blocks',data.rows,data.diagnostic,'split',len(train),len(tune),len(test),flush=True)
    def progress(phase,step):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=step,
                requested=c.steps,steps=step,workers=1))
    optim=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.02)
    path=[];best=float("inf");chosen=None
    for step in range(1,c.steps+1):
        rows=rng.choice(blocks[int(rng.integers(len(blocks)))],160,replace=True)
        net.train()
        input_,y,_=data.batch(rows)
        loss=train_loss(net(*input_),y)
        optim.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),2.);optim.step()
        if step%100==0 or step==c.steps:
            met=assess(net,data,tune)
            loss=float(np.mean(met["nll"]))
            print("TUNE",step,round(loss,6),met["alternate"],met["delay"],flush=True)
            progress("learn",step)
            path.append((step,loss))
            if loss<best:
                best=loss;selected=step;chosen=met
                stamp=dict(version=REV,state=copy.deepcopy(net.state_dict()),step=selected,
                           source=data.source,bank=data.p["bank"])
                torch.save(stamp,c.out/"marginal.pt")
                torch.save(dict(**stamp,optimizer=optim.state_dict(),random_state=rng.bit_generator.state,
                                torch_state=torch.get_rng_state(),cuda_state=torch.cuda.get_rng_state()),c.out/"restart.pt")
    if not chosen:raise ValueError("no step selected")
    held=assess(model(c.out/"marginal.pt"),data,test)
    te=held["alternate"]
    trial=te["groups"]>=128 and te["chosen"]>te["uniform"] and te["better_than_second"]>te["worse_than_second"]
    save(c.out/"summary.json",dict(version=REV,sha=sha(c.out/"marginal.pt"),restart=sha(c.out/"restart.pt"),
             seed=c.seed,steps=c.steps,selected=selected,rows=data.rows,blocks=data.diagnostic,
             train=len(train),tune=chosen,held=held,source=data.source,bank=data.p["bank"],curve=path,
             trial=bool(trial),purpose="proposal only, never binding"))
    progress("done",c.steps)
    print("PROPOSAL",trial,held,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","source"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","generation","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
