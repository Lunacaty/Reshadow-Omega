"""R79. Calibrate the value of revising a student's plan from *real*
matched terminals. Each training pair contributes a single observed arm.
No reward is inferred for an untried nomination. The fourth proposal is
exploration only; deployment may use only the reproducible first three.
"""
from pathlib import Path
import argparse,copy,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import sha,save

REV="recurrent-change-price-79"
def read(p):return json.loads(p.read_bytes())
class Price(nn.Module):
    def __init__(self,width=48):
        super().__init__()
        # The random proposal is a training-only instrument. Discard the
        # fourth agreement bit for ALL alternatives even during training.
        self.scene=nn.Sequential(nn.Linear(201,96),nn.LayerNorm(96),nn.SiLU(),nn.Dropout(.10),nn.Linear(96,width))
        self.option=nn.Sequential(nn.Linear(73,80),nn.LayerNorm(80),nn.SiLU(),nn.Linear(80,width))
        self.head=nn.Sequential(nn.Linear(width*4,80),nn.LayerNorm(80),nn.SiLU(),
                                  nn.Dropout(.15),nn.Linear(80,32),nn.SiLU(),nn.Linear(32,3))
    def forward(self,state,x):
        h=self.scene(state)[:,None]
        x=torch.cat((x[:,:,:72],x[:,:,73:]),2)
        v=self.option(x)
        y=h.expand_as(v)
        return self.head(torch.cat((v,y,v*y,v-y),-1))

def load_source(p):
    d=read(p/"protocol.json");s=read(p/"summary.json")
    if (s["unknown"] or not s["neural_only"] or s["solver"] or s["unchanged_mismatch"]
        or d["split"]!="train" or d["version"]!="neural-preparation-probe-78"
        or s["receipt"]!=sha(p/"arena/games.jsonl") or s["record"]!=sha(p/"program.npz")
        or d["assignment"]!=sha(p/"assignment.json") or s["tape"]["sha"]!=sha(p/"prepared.npz")
        or len(read(p/"assignment.json")["active"])!=s["complete"] or not read(p/"arena/design.json")["training_critic"]):
        raise ValueError("not a randomized preparation batch")
    with np.load(p/"prepared.npz",allow_pickle=False) as f:
        h,m,z,x,val=[f[k] for k in ("h","candidates","context","features","score")]
    ids=h[:,0]//2;u=np.arange(len(ids))
    if (len(np.unique(ids))!=len(h) or z.shape!=(len(h),201) or x.shape!=(len(h),4,74) or
        not np.array_equal(h[:,0],np.asarray(read(p/"assignment.json")["active"])[ids]) or
        not np.array_equal(h[:,6],m[u,h[:,4]]) or np.any(h[:,2]<h[:,3]) or np.any(m==h[:,5:6])):
        raise ValueError("proposal alignment")
    rng=np.random.default_rng(d["seed"]+5627)
    schedule=rng.permutation(d["count"])%24
    source=rng.permutation(d["count"])%4
    if (not np.array_equal(h[:,3],schedule[ids]) or not np.array_equal(h[:,4],source[ids])):
        raise ValueError("post-hoc action assignment")
    gain=val[:,0]-val[:,1]
    if not np.isclose(gain.sum(),s["all_effect"]["net"]):raise ValueError("outcome mismatch")
    # A half-point change is a 50:50 mixture of a tie and a full change.
    labels=np.stack((np.maximum(-gain,0),1-abs(gain),np.maximum(gain,0)),1)
    source=dict(probe=d["probe"],data=s["tape"]["sha"],student=d["weights"],offer=d["proposer"],
                actor=d["actor"],finish=d["finish"],bank=d["bank"],bridge=d["revision_driver"],
                initializer=sha(p/"protocol.json"),n=len(ids),rows=d["count"])
    return h,m,z,x,labels,gain,source

@torch.inference_mode()
def score(models,context,actions):
    p=torch.stack([m(context,actions).softmax(-1) for m in models])
    advantage=p[:,:,:,2]-p[:,:,:,0]
    # Penalize disagreement, not exploration during new data collection.
    return advantage.mean(0)-.50*advantage.std(0,unbiased=False)

def observed(indices,v,bound,h,menu,gain):
    # Only include deterministic nomination sources. For a chosen action,
    # inverse propensity uses the number of deterministic methods naming it.
    n=len(indices)
    choice=np.argmax(v[:,:3],1)
    selected=menu[indices,choice];asked=v[np.arange(n),choice]>=bound
    match=(h[indices,4]!=3)&asked&(selected==h[indices,6])
    weight=4./(menu[indices,:3]==selected[:,None]).sum(1)
    reward=weight*gain[indices]*match
    error=float(np.linalg.norm(reward))
    return dict(n=n,requests=int(asked.sum()),real=int(match.sum()),positive=int((reward>0).sum()),
            negative=int((reward<0).sum()),early=int((match&(h[indices,1]<=4)).sum()),
            estimate=round(float(reward.sum()),4),noise=round(error,4),cut=float(bound),
            metric=float(reward.sum()-1.25*error))

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    h,menu,x,y,target,gain,source=load_source(c.source)
    if h.shape[0]<2500:raise ValueError("too few independent interventions")
    rng=np.random.default_rng(c.seed)
    mask=(rng.permutation(source["rows"])%8)[h[:,0]//2]
    train,tune,test=[np.flatnonzero(a) for a in (mask<6,mask==6,mask==7)]
    def tensor(x):return torch.as_tensor(x,dtype=torch.float,device="cuda")
    state=tensor(x);arms=tensor(y);label=tensor(target)
    action=torch.tensor(h[:,4].copy(),device="cuda",dtype=torch.long)
    models=[Price().cuda() for _ in range(c.members)]
    optim=[torch.optim.AdamW(m.parameters(),lr=.0015,weight_decay=.035) for m in models]
    bag=[rng.choice(train,len(train)) for m in models]
    c.out.mkdir()
    def update(step,phase="train"):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=step*c.members,
                         requested=c.steps*c.members,steps=step*c.members,workers=1))
    update(0)
    print("PROBE",source,len(train),len(tune),len(test),flush=True)
    best=None;history=[];savepoint=None
    for step in range(1,c.steps+1):
        for m,opt,ids in zip(models,optim,bag):
            m.train()
            r=torch.as_tensor(rng.choice(ids,160),device="cuda")
            v=m(state[r],arms[r])[torch.arange(len(r),device="cuda"),action[r]]
            loss=F.cross_entropy(v,label[r])
            opt.zero_grad(set_to_none=True);loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
            opt.step()
        if step%50==0 or step==c.steps:
            update(step)
            for m in models:m.eval()
            u=score(models,state[tune],arms[tune]).cpu().numpy()
            if not np.isfinite(u).all():raise ValueError("nonfinite")
            cuts=[0.,.015,.03,.05,.075,.10,.15,.20,.30,.40,.55]
            assessment=[observed(tune,u,b,h,menu,gain) for b in cuts]
            choose=max(assessment,key=lambda d:(d["metric"],d["real"],d["cut"]))
            history.append([step,choose])
            if best is None or choose["metric"]>best["metric"]:
                best=choose
                savepoint=copy.deepcopy(dict(step=step,states=[m.state_dict() for m in models],
                     optimizer=[o.state_dict() for o in optim],cpu=torch.get_rng_state(),
                     cuda=torch.cuda.get_rng_state(),rng=rng.bit_generator.state))
    for m,p in zip(models,savepoint["states"]):m.load_state_dict(p);m.eval()
    v=score(models,state[test],arms[test]).cpu().numpy()
    test_report=observed(test,v,best["cut"],h,menu,gain)
    trial=bool(best["metric"]>0 and test_report["metric"]>0 and
               test_report["positive"]>=3 and test_report["real"]>=12)
    deploy=dict(version=REV,step=savepoint["step"],states=savepoint["states"],source=source,
                code=sha(__file__),cut=best["cut"],trial=trial)
    torch.save(deploy,c.out/"price.pt")
    torch.save(dict(**savepoint,seed=c.seed,source=source),c.out/"restart.pt")
    s=dict(version=REV,train=len(train),tune=best,held=test_report,source=source,trial=trial,
           sha=sha(c.out/"price.pt"),restart=sha(c.out/"restart.pt"),history=history,
           purpose="randomized intervention screening; not an independent game score")
    save(c.out/"summary.json",s);print("SCREEN",trial,best,test_report,flush=True)
    update(c.steps,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","source","out"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","generation","members","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
