"""R57: teach a small referee only on public disagreements.

Inputs: two neural opinions about the current legal menu and their
uncertainties. Labels: an independent engine proof from *new on-policy*
self-play, or an abstention. Any perspective with no proof cannot supply a
winning-action label. The fit and threshold see disjoint starting deals;
deployment uses no simulation, hidden deal, card code or matchup identity.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import save,sha
from reprise_policy import Reprise,decision,pool,FORMAT as PREV
FORMAT="public-dispute-arbitrator-v1"

def verdict_features(net,out,menu,g,x,ep,pad,original,amended,merit,cut):
    # Inputs already evaluated by the two frozen players. Use only
    # confidence and uncertainty; raw health, card and deck IDs are absent.
    move,proof,duration,tail=out
    old=original[:,None];new=amended[:,None]
    b=move.gather(1,old).squeeze(1);a=move.gather(1,new).squeeze(1)
    p=move.softmax(1);pa=p.gather(1,new).squeeze(1);pb=p.gather(1,old).squeeze(1)
    prob=proof.sigmoid();u=prob[:,0];v=prob[:,1]
    score=u*v*(pa-pb)
    expiry=duration.softmax(1)
    near=expiry[:,0];next2=expiry[:,:3].sum(1)
    span=(expiry*torch.arange(9,device=expiry.device)[None]).sum(1)/8
    # Generic terminal prior contributes its independent ranking and
    # window score. The same tensors are available before making a move.
    ent=torch.cat((x[:,:,:17],x[:,:,18:]),2).float()
    state=torch.cat((g[:,:15].float(),*pool(ent,ep),*pool(menu[:,:,:12].float(),pad),
         torch.log1p((~ep).sum(1,keepdim=True).float()),
         torch.log1p((~pad).sum(1,keepdim=True).float()),g[:,:1]*0),1)
    from finish_sequence import anonymous
    gate,prior=net.seed(state,F.pad(anonymous(menu.float()),(0,2)),pad)
    norm=prior.softmax(1)
    first=norm.gather(1,old).squeeze(1);second=norm.gather(1,new).squeeze(1)
    historical=merit.float()
    agree=(a-b).clamp(0,10)/10
    level=gate.sigmoid()
    return torch.stack((historical,(historical>=.35).float(),u,v,score,
           (score>=cut).float(),agree,pa,pb,pa-pb,near,next2,span,
           level,first,second,second-first,second*historical,score*level,
           historical*score,span*level,pa*level,first*historical,
           -(p*p.clamp_min(1.e-10).log()).sum(1),torch.log1p((~pad).sum(1).float())),1)

class Judge(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("mu",torch.zeros(25))
        self.register_buffer("sigma",torch.ones(25))
        self.read=nn.Linear(25,3)
    def forward(self,state):
        return self.read(((state-self.mu)/self.sigma).clamp(-4,4))
    def arbitrate(self,state):
        # Explicit abstention, ordinary controller or proposed correction.
        p=self(state).softmax(1)
        return p[:,2]-p[:,1]

def read(p):return json.loads(p.read_text())

def collect(c):
    protocol=read(c.data/"protocol.json");result=read(c.data/"summary.json")
    t=result["tape"]
    if not (t["schema"]=="on-policy-arbitration-1" and protocol["split"]=="train"
           and result["unknown"]==result["mulligan_difference"]==result["unchanged_mismatch"]==0
           and result["deals"]==result["complete"]==4352 and t["sha"]==sha(c.data/"public_interventions.npz")
           and protocol["correction"]==sha(c.correction) and protocol["assignment"]==sha(c.data/"assignment.json")
           and protocol["solver"]==12 and protocol["version"]=="arbitration-collection-v1"
           and result["receipt"]==sha(c.data/"arena/games.jsonl")):
        raise ValueError("on-policy self-play required")
    with np.load(c.data/"public_interventions.npz",allow_pickle=False) as z:
        g=z["g"];ent=z["x"];legal=z["y"];h=z["h"].astype(int);act=z["advice"].astype(int)
        score=z["score"];delta=z["gain"]
    if not (np.array_equal(act[:,2],h[:,5]) and np.array_equal(
            np.asarray(read(c.data/"assignment.json")["active"])[h[:,0]//2],h[:,0])):
        raise ValueError("unpaired")
    original=act[:,0];new=act[:,1];deployed=act[:,2]
    # Only the uniform rows that did not fire the previous arbiter
    # carry an inverse-probability factor.
    ext=np.flatnonzero((new!=original)&(h[:,1]>0))
    evidence=(h[:,7]>0)&(score[h[:,0]]==1.)
    guided_old=evidence&(h[:,6]==original)
    guided_new=evidence&(h[:,6]==new)
    value=np.where(guided_old,1,np.where(guided_new,2,0))
    effort=np.where((h[:,7]==0)&(original==deployed),float(t["rate"]),1.)
    useful=(h[:,8]==0)&(delta[h[:,0]//2]>.0)&evidence&(h[:,6]!=deployed)
    kp=torch.load(c.correction,map_location="cpu",weights_only=True)
    if kp["version"]!=PREV or kp["source"]!=sha(Path(__file__).with_name("reprise_policy.py")):
        raise ValueError("unknown correction")
    net=Reprise(kp["width"]).cuda();net.load_state_dict(kp["state"],strict=True);net.eval()
    sizes=h[:,3:5];offset=sizes.cumsum(0)-sizes
    def tensor(y,dtype):return torch.as_tensor(y,device="cuda",dtype=dtype)
    def gather(j,q,table):
        width=sizes[j,q].max();n=sizes[j,q,None]
        slot=np.arange(width)[None,:];r=offset[j,q,None]+np.minimum(n-1,slot)
        return tensor(table[r],torch.float32),tensor(slot>=n,torch.bool)
    feat=np.empty((len(ext),25),"f")
    order=np.argsort(sizes[ext,1],kind="stable");total=0
    with torch.inference_mode():
        for chunk in np.array_split(order,(len(order)+127)//128):
            j=ext[chunk];x,ep=gather(j,0,ent);y,pad=gather(j,1,legal)
            scene=tensor(g[j],torch.float32)
            a=tensor(original[j],torch.long);b=tensor(new[j],torch.long)
            hist=tensor(act[j,3]/1.e6,torch.float32)
            out=net(scene,x,y,ep,pad,a)
            feat[chunk]=verdict_features(net,out,y,scene,x,ep,pad,a,b,hist,kp["cut"]).cpu().numpy()
            total+=int((out[0].argmax(1)==b).sum())
    if total<.975*len(ext) or not np.isfinite(feat).all():raise ValueError("input parity")
    return dict(x=feat,y=value[ext],weight=effort[ext].astype("f"),gain=useful[ext],
            id=h[ext,0]//2,prev=(deployed!=original)[ext],parity=total,unknown=result["unknown"],
            digest=t["sha"],cut=kp["cut"],bank=protocol["bank"])

def run(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    out=c.out;out.mkdir()
    def phase(x,n):
        save(c.job/"public.json",dict(generation=17,phase=x,roots=n,requested=c.steps,steps=n))
    phase("collect",0)
    save(out/"protocol.json",dict(split="train",fit=[0,3264],tune=[3264,3808],eval=[3808,4352],
         evidence="held terminal proof: actor A, actor B or abstain",recipe=sha(c.data/"summary.json"),
         seed=c.seed,schema=FORMAT,base=sha(c.correction),src=sha(__file__)))
    data=collect(c)
    gid=data["id"];train=gid<3264;tune=(gid>=3264)&(gid<3808);diag=(gid>=3808)
    features=torch.from_numpy(data["x"]).cpu()
    labels=torch.from_numpy(data["y"]).long()
    mass=torch.from_numpy(data["weight"])
    samples=mass*(1.+torch.as_tensor(data["gain"],dtype=torch.float32)*4)
    model=Judge().eval();x=features[train]
    model.mu.copy_(x.mean(0));model.sigma.copy_(x.std(0).clamp_min(.055))
    optim=torch.optim.AdamW(model.parameters(),lr=.024,weight_decay=.1)
    model.train()
    for i in range(c.steps):
        raw=model(x)
        objective=(F.cross_entropy(raw,labels[train],reduction="none")*samples[train]).sum()/samples[train].sum()
        objective=objective+.003*model.read.weight.square().mean()
        optim.zero_grad(set_to_none=True);objective.backward();optim.step()
        if (i+1)%100==0:phase("learn",i+1)
    model.eval()
    with torch.inference_mode():q=model.arbitrate(features).numpy()
    def stats(which,t):
        weight=data["weight"][which]
        goal=data["y"][which]
        gain=data["gain"][which]
        def cost(a):
            return dict(supported=int(weight[a&(goal==2)].sum()),overruled=int(weight[a&(goal==1)].sum()),
                 unknown=float(weight[a&(goal==0)].sum()),old_saved=int((~a&(goal==1)&gain).sum()),
                 new_saved=int((a&(goal==2)&gain).sum()),count=int(weight[a].sum()),
                 objective=float((weight*a*((goal==2).astype(float)-(goal==1)-.05*(goal==0))).sum()))
        prev=data["prev"][which];active=q[which]>=t
        return dict(t=float(t),old=cost(prev),new=cost(active),changed=int(weight[active!=prev].sum()),
                    decisive=int((goal>0).sum()),disputes=len(active))
    curve=[stats(tune,v) for v in np.linspace(.0,.8,33)]
    eligible=[a for a in curve if .40*a["old"]["count"]<=a["new"]["count"]<=2.5*a["old"]["count"]]
    best=max(eligible or curve,key=lambda r:r["new"]["objective"])
    probe=stats(diag,best["t"])
    # Only a new, useful arbiter earns an independent on-engine experiment.
    ok=bool(eligible and probe["changed"]>=10 and probe["new"]["objective"]>probe["old"]["objective"]
           and probe["new"]["supported"]>=.65*max(1,probe["old"]["supported"]))
    torch.save(dict(schema=FORMAT,state=model.state_dict(),threshold=best["t"],
          source=sha(__file__),parent=sha(c.correction),bank=data["bank"],optimizer=optim.state_dict(),
          steps=c.steps,seed=c.seed),out/"judge.pt")
    summary=dict(trial=ok,records=len(features),train=int(train.sum()),parity=data["parity"],
          decisive=int((labels[train]>0).sum()),saved=int(data["gain"][train].sum()),
          tune=best,independent=probe,sha=sha(out/"judge.pt"),steps=c.steps,
          data=data["digest"],arch="public-25x3")
    print("JUDGE",summary,flush=True)
    save(out/"summary.json",summary);phase("done",c.steps)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","data","correction"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("steps","seed"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
