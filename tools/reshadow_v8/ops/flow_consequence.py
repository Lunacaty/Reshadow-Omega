"""C2 public consequence model.

Compressing a vote or a winning trajectory often drops *why* it worked.
Learn the distribution of the next opportunity, one turn later, and two
turns later under the actual subsequent play, as well as terminal value.
Only an observed first divergence has a matched outcome comparison.
All other decisions supply predictive, not intervention, supervision.
"""
import argparse,json,time
from pathlib import Path
import torch
import numpy as np
from torch import nn
from torch.nn import functional as F
from wave import save,sha,V8RuleBank,ROSTER
from program_optim import read_intake,read
from program_student import CAPSULE
from finish_sequence import block,anonymous

VERSION="action-conditional-consequences-1"
SCENE=15+192+4*76
MOVE=166+24
EPOCHS=3

def world(g,x,extra,mask,actor):
    # Pool the public zones without absolute entity identifiers and
    # without taking any features from a subsequent action.
    entities=torch.cat((x[:,:,:17],x[:,:,18:],extra),2)
    own=x[:,:,0]>0
    hand=own&(x[:,:,1]>0)
    field=x[:,:,2]>0
    membership=torch.stack((hand,field&own,field&~own,~(field|hand)),1)
    eligible=(membership&~mask[:,None]).float()
    n=eligible.sum(2,keepdim=True)
    total=torch.bmm(eligible,entities.float())/n.clamp_min(1).sqrt()
    return torch.cat((g[:,:15],actor,torch.cat((total,torch.log1p(n)),2).flatten(1)),1)

def event(menu,extra):
    return torch.cat((anonymous(menu),extra),-1)

def panel(path,bank,last):
    q,source=read_intake(path,bank,sha(Path(__file__).with_name("program_student.py")),last)
    h=q["h"].astype("i")
    n=len(h)
    order=np.argsort(h[:,0],kind="stable");inv=np.argsort(order)
    a=h[order].astype("int64")
    length=len(q['outcome'])
    end=np.bincount(h[:,0],minlength=length).cumsum()
    start=np.r_[0,end[:-1]]
    first=np.flatnonzero(q["first"])
    # Prefix equality requires both policies to have made identical
    # visible choices until this observation, not merely the same turn.
    game=h[first,0];peer=game^1
    other=order[start[peer]+inv[first]-start[game]]
    if (not np.array_equal(h[other,0],peer) or not np.array_equal(h[first,1:4],h[other,1:4]) or
        not np.array_equal(q["actual"][other],h[first,4]) or not np.array_equal(q["g"][other],q["g"][first])):
        raise ValueError("unaligned public root")
    key=a[:,0]*(a[:,1].max()+4)+a[:,1]
    if (np.diff(key)<0).any():raise ValueError("action time reversal")
    ends=end[a[:,0]]
    j=np.stack((np.arange(n)+1,np.searchsorted(key,key+1),np.searchsorted(key,key+2)),1)
    j=np.where(j<ends[:,None],order[np.minimum(j,n-1)],-1)[inv]
    if np.any((j>=0)&(h[j,0]!=h[:,0:1])):raise ValueError("different episode")
    # Exact next decision, first later turn with agency, first decision
    # at least two turns away. Missing rows are terminal/censored.
    direction=(h[order[np.maximum(0,ends-1)],1]-a[:,1])[inv].clip(0,3)
    winner=q["terminal"]
    # Time until the actor's last *decision*, not observed time of death.
    obj=q["x"];roles=q["xe"]
    left=h[:,2].cumsum()-h[:,2]
    parts=[]
    for i in range(0,n,512):
        r=np.arange(i,min(i+512,n));m=h[r,2]
        s=np.arange(int(m.max()))[None]
        idx=left[r,None]+np.minimum(s,m[:,None]-1)
        v=world(torch.from_numpy(q["g"][r]).float(),torch.from_numpy(obj[idx]).float(),
                torch.from_numpy(roles[idx]).float(),torch.from_numpy(s>=m[:,None]),
                torch.from_numpy(q["a"][r]).float())
        parts.append(v.half().numpy())
    state=np.concatenate(parts)
    picked=h[:,3].cumsum()-h[:,3]+q["actual"]
    choice=event(torch.from_numpy(q["y"][picked]),torch.from_numpy(q["ye"][picked])).numpy()
    # Leave tied public choices out of the causal screen; the deployment
    # controller cannot use an internal engine identity to break a tie.
    if state.shape!=(n,SCENE) or choice.shape!=(n,MOVE):raise ValueError("features")
    if not np.isfinite(state).all() or not np.isfinite(choice).all():raise ValueError("overflow")
    same=(choice[first]==choice[other]).all(1)
    eligible=(~same)&q["open"][first]&q["open"][other]
    # Recurrent batch rounding can differ. Compare both counterfactuals
    # in the same primary observation at both training and inference.
    pairs=np.column_stack((first[eligible],other[eligible]))
    info=np.column_stack((winner,direction,h[:,1])).astype("f")
    normal=(q["actual"][other]==q["base"][other])[eligible]
    source.update(eligible=len(pairs),duplicate=int(same.sum()))
    return dict(state=state,action=choice,info=info,follow=j,pairs=pairs,normal=normal),source

class Data:
    def __init__(self,paths,bank,c):
        cohort=[];self.receipts=[];n=0;m=0
        for k,p in enumerate(paths):
            if k==len(paths)-2:self.cut=n;self.m=m
            x,receipt=panel(p,bank,c.last)
            x["pairs"]+=n
            x["follow"]=np.where(x["follow"]>=0,x["follow"]+n,-1)
            n+=len(x["info"]);m+=len(x["pairs"])
            cohort.append(x);self.receipts.append(receipt)
            save(c.job/"public.json",dict(generation=1,phase="replay",roots=k+1,requested=len(paths)))
        for field in cohort[0]:
            setattr(self,field,torch.as_tensor(np.concatenate([x[field] for x in cohort]),device="cuda"))
        sample=self.state[:self.cut:4].float()
        self.center=sample.mean(0)
        self.scale=sample.std(0).clamp_min(.04)
        self.dev=self.pairs[self.m:]
        dx=self.pairs[:self.m]
        success=self.info[dx[:,0],0]-self.info[dx[:,1],0]
        self.keys=[dx[success!=0],dx[success==0]]
        if self.dev.min()<self.cut or dx.max()>=self.cut:raise ValueError("overlap")

class Consequence(nn.Module):
    def __init__(self,w):
        super().__init__()
        self.state=block(SCENE,w)
        self.intent=block(MOVE,w)
        self.recur=nn.GRUCell(2*w,w)
        self.future=block(2*w,w)
        self.obs=nn.Linear(w,SCENE)
        self.remains=nn.Linear(w,1)
        self.clock=nn.Embedding(EPOCHS,w)
        self.resolve=nn.Sequential(block((EPOCHS+3)*w,w),nn.LayerNorm(w),nn.SiLU(),nn.Dropout(.12))
        self.finish=nn.Linear(w,8)
        self.base=nn.Linear(w,1)
    def forward(self,s,a,report=True):
        z=self.state(s);initial=self.intent(a)
        previous=self.future(torch.cat((z,initial),1))
        chain=[previous]
        for k in range(EPOCHS):
            phase=self.clock.weight[k][None].expand_as(previous)
            previous=self.recur(torch.cat((phase,initial),1),previous)
            chain.append(previous)
        judge=self.resolve(torch.cat((z,initial,*chain),1))
        score=self.finish(judge)
        logits=torch.logsumexp(score[:,4:],1)-torch.logsumexp(score[:,:4],1)
        if not report:return logits
        future=torch.stack(chain[1:],1)
        return (logits,score,self.obs(future),self.remains(future).squeeze(-1),self.base(z).squeeze(1))

def fit(data,c,forward):
    torch.manual_seed(c.seed);rng=np.random.default_rng(c.seed)
    net=Consequence(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.00055,weight_decay=.03)
    batch=224
    def get(x,n):return x[torch.randint(len(x),(n,),device="cuda")]
    def normalize(x):return ((x.float()-data.center)/data.scale).clamp(-6.,6.)
    def conditions():
        pair=torch.cat((get(data.keys[0],40),get(data.keys[1],32)))
        ids=torch.cat((torch.randint(data.cut,(batch,),device="cuda"),pair.flatten()))
        src=ids.clone()
        src[batch+1::2]=src[batch::2]
        return ids,src
    costs=[]
    for k in range(c.steps):
        j,s=conditions()
        future=data.follow[j];visible=future>=0
        present=normalize(data.state[s])
        # A delta from the pre-decision state is harder to satisfy by
        # just copying the displayed snapshot.
        actual=normalize(data.state[future.clamp_min(0)])-present[:,None]
        w=(data.info[j,0]+1)/2.;clock=data.info[j,1].long()
        logits,finish,pred,remain,baseline=net(present,data.action[j].float())
        abs_loss=F.binary_cross_entropy_with_logits(logits[:batch],w[:batch])
        alive=(w!=.5)
        category=clock+4*(w==1).long()
        phase=F.cross_entropy(finish[:batch][alive[:batch]],category[:batch][alive[:batch]])
        plain=F.binary_cross_entropy_with_logits(baseline[:batch],w[:batch])
        a=logits[batch:].view(-1,2);change=a[:,0]-a[:,1]
        target=w[batch:].view(-1,2);d=target[:,0]-target[:,1]
        rank=F.softplus(-change[:40]*d[:40]).mean()+.2*change[40:].square().mean()
        dynamics=F.smooth_l1_loss(pred[visible],actual[visible])
        stop=F.binary_cross_entropy_with_logits(remain,visible.float())
        # Same initial parameters, sample order and number of updates in
        # both fits. Only the three predictive losses are ablated.
        loss=abs_loss+.16*plain+.2*rank
        if forward:loss=loss+.45*phase+1.8*dynamics+.32*stop
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.7,error_if_nonfinite=True);opt.step()
        if (k+1)%200==0 or k==c.steps-1:
            z=[round(float(v.detach()),5) for v in (abs_loss,phase,rank,dynamics,stop)]
            print("FLOW",int(forward),k+1,z,flush=True)
            costs.append(z)
            save(c.job/"public.json",dict(phase="train",generation=1,steps=k+1+int(forward)*c.steps,
                roots=k+1+int(forward)*c.steps,requested=c.steps*2))
    net.eval()
    with torch.no_grad():
        j=data.dev.reshape(-1)
        orig=data.dev[:,0].repeat_interleave(2)
        q=net(normalize(data.state[orig]),data.action[j].float(),False).reshape(-1,2)
        p=q.sigmoid()
        labels=(data.info[j,0].view(-1,2)+1)/2
        internal=[]
        for start in range(data.cut,len(data.state),512):
            k=slice(start,start+512)
            internal.append(net(normalize(data.state[k]),data.action[k].float(),False).sigmoid())
        brier=float((torch.cat(internal)-(data.info[data.cut:,0]+1)/2).square().mean())
    return net,opt,p.cpu().numpy(),labels.cpu().numpy(),brier,costs

def summary(q,truth,subset):
    actual=truth[subset]
    choose=q[subset,0]>q[subset,1]
    delta=actual[:,0]-actual[:,1]
    diff=delta!=0
    pick=delta*choose
    return dict(n=int(subset.sum()),offer=int(choose.sum()),up=int((pick>0).sum()),down=int((pick<0).sum()),
          selected=float(pick.sum()),planner=float(delta.sum()),reversed=float((pick-delta).sum()),
          correct=int(((delta>0)==choose)[diff].sum()),different=int(diff.sum()),
          wrong_sign=int(((delta>0)!=choose)[diff].sum()),
          brier=float(np.mean((actual-q[subset])**2)))

def run(c):
    torch.set_num_threads(1);torch.set_float32_matmul_precision("high")
    bank=V8RuleBank.from_json(c.bank)
    if c.last<6 or sha(c.policy)!=CAPSULE:raise ValueError("missing parent")
    c.out.mkdir()
    files=[c.initial]
    for k in range(2,c.last+1):
        seal=read(c.queue/f"g{k:03}_collect.seal.json")
        f=c.training/seal["directory"]
        if f.parent!=c.training or sha(f/"summary.json")!=seal["hash"] or read(f/"protocol.json")["generation"]!=k:
            raise ValueError("unsealed input")
        files.append(f)
    data=Data(files,bank,c)
    if len({x['seed'] for x in data.receipts})!=len(files):raise ValueError("overlap")
    protocol=dict(version=VERSION,source=sha(__file__),bank=bank.rules_hash,policy=CAPSULE,roster=ROSTER,
           width=c.width,seed=c.seed,steps=c.steps,fitted=data.receipts[:-2],development=data.receipts[-2:],
           unit="pre-disagreement public state; terminal of executed policies; not first-step causal effect")
    save(c.out/"protocol.json",protocol)
    print("DATA",data.cut,data.m,len(data.state)-data.cut,len(data.dev),flush=True)
    scans=[];predictions=[];outcome=None
    for on in (False,True):
        model,optimizer,q,y,brier,trace=fit(data,c,on)
        subset=data.normal[data.m:].cpu().numpy()
        scans.append(dict(dynamics=on,all=summary(q,y,np.ones(len(subset),bool)),novel=summary(q,y,subset),
                          public_brier=brier))
        predictions.append(q)
        outcome=y
        print("MEASURE",scans[-1],flush=True)
    left,right=[np.where(p[:,0]>p[:,1],outcome[:,0],outcome[:,1]) for p in predictions]
    delta=right-left
    teacher=right-outcome[:,0]
    win=float(delta.sum());err=float(np.sqrt((delta**2).sum()))
    net=float(teacher.sum());spread=float(np.sqrt((teacher**2).sum()))
    ok=win>err and net>spread and scans[-1]["public_brier"]<scans[0]["public_brier"]
    pack=dict(version=VERSION,code=sha(__file__),rules=bank.rules_hash,policy=CAPSULE,roster=ROSTER,width=c.width,
             mean=data.center,scale=data.scale,receipt=sha(c.out/"protocol.json"),state=model.state_dict())
    torch.save(pack,c.out/"consequence.pt")
    torch.save(dict(**pack,optimizer=optimizer.state_dict(),cost=trace,steps=c.steps,torch_rng=torch.get_rng_state(),
             gpu_rng=torch.cuda.get_rng_state()),c.out/"restart.pt")
    np.savez_compressed(c.out/"screen.npz",outcome=outcome,predictions=predictions,disputes=data.dev.cpu().numpy())
    result=dict(sha=sha(c.out/"consequence.pt"),restart=sha(c.out/"restart.pt"),protocol=sha(c.out/"protocol.json"),
           train_rows=data.cut,matched=data.m,internal=len(data.dev),measure=scans,vs_score=[win,err],vs_planner=[net,spread],
           use_to_intervene=bool(ok),peak=torch.cuda.max_memory_allocated(),steps=2*c.steps,
           parameters=sum(x.numel() for x in model.parameters()))
    save(c.out/"summary.json",result)
    print("FINISH",result["sha"],result["vs_score"],result["vs_planner"],ok,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","policy","queue","training","initial"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("last","seed","width","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
