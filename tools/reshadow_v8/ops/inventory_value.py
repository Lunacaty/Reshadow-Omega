"""For every type in the observed hand: model the joint distribution of
eventual use delay, execution on the last own turn, and game outcome.
A predictive feature bank, NOT a value estimate for the intervention
'force it to wait'. The randomized control learner makes that decision.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import sha,save

def normalize(scene):
    return scene/scene.new_tensor((20,20,10,10,10,2,10,9,5,20,20,5,5,20,20,5))

class Life(nn.Module):
    def __init__(self,d):
        super().__init__()
        def mlp(k):
            return nn.Sequential(nn.Linear(k,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))
        self.reagent=mlp(32);self.public=mlp(16)
        self.state=mlp(5*d);self.joint=nn.Sequential(nn.SiLU(),nn.Linear(d,16))
    def code(self,subject,hand,valid,public):
        q=self.reagent(subject)
        s=self.public(normalize(public))
        h=(self.reagent(hand)*valid[:,:,None]).sum(1)/4
        return self.state(torch.cat((q,s,h,q*h,q*s),1))
    def forward(self,subject,hand,valid,public):
        return self.joint(self.code(subject,hand,valid,public))

def load_life(path,bank):
    state=torch.load(path,map_location="cuda",weights_only=True)
    if (state["source"]!=sha(__file__) or state["rules"]!=bank.rules_hash
         or state["schema"]!="public-use-joint-v1"):raise ValueError("incompatible role embedding")
    net=Life(state["width"]).cuda().eval();net.load_state_dict(state["state"])
    return net

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed);c.out.mkdir()
    rng=np.random.default_rng(c.seed)
    s=json.loads((c.input/"summary.json").read_text())
    if s["split"]!="train" or s["artifact"]!=sha(c.input/"objects.npz"):raise ValueError("unsealed inventory source")
    with np.load(c.input/"objects.npz",allow_pickle=False) as f:
        roles=f["roles"].astype("f");tokens=f["hand"];scene=f["scene"];label=f["labels"];group=f["origin"][:,:2]
    if tokens.min()<0 or tokens.max()>len(roles) or (tokens[:,0]==0).any():raise ValueError("roles")
    # Spend now / never subsequently played / spend after 1, 2, 3+ own
    # turns with the latter three split into final versus nonfinal use.
    d,last,w,draw=label.T
    mode=np.where(d<=0,-d,2+2*(np.minimum(3,d)-1)+last)
    if mode.max()!=7 or mode.min()!=0:raise ValueError("timing classes")
    gid=group[:,0]*int(group[:,1].max()+1)+group[:,1]
    units,index=np.unique(gid,return_inverse=True)
    hold=(rng.permutation(len(units))%11==0)[index];keep=(draw==0)
    td=lambda x:torch.as_tensor(x,device="cuda")
    active=td(np.flatnonzero(~hold&keep))
    diagnostic=td(np.flatnonzero(hold&keep))
    feats=td(np.vstack((np.zeros((1,32),"f"),roles)))
    token=td(tokens).long();public=td(scene)
    y=td((mode*2+w).astype("i8"))
    network=Life(c.width).cuda()
    opt=torch.optim.AdamW(network.parameters(),lr=.0009,weight_decay=.018)
    def forecast(ix):
        a=token[ix];return network(feats[a[:,0]],feats[a[:,1:]],a[:,1:]>0,public[ix])
    for step in range(1,c.steps+1):
        use=active[torch.randint(0,len(active),(c.batch,),device="cuda")]
        logit=forecast(use)
        loss=F.cross_entropy(logit,y[use])
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        if step==1 or step%320==0 or step==c.steps:
            print("INVENTORY",step,float(loss),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=81,roots=step,requested=c.steps,steps=step))
    network.eval();stats={}
    with torch.inference_mode():
        z=torch.cat([forecast(p).softmax(1) for p in diagnostic.split(4096)])
        target=y[diagnostic]
        # Among cards that COULD already be played: which ones will still
        # be involved in later outcomes? Do not use this as a training reward.
        for name,mask in (("deferred",torch.arange(16,device="cuda")>=4),
                ("terminal",torch.isin(torch.arange(16,device="cuda"),td([7,11,15]))),
                ("long",torch.isin(torch.arange(16,device="cuda"),td([11,15])))):
            truth=mask[target];decision=z[:,mask].sum(1)
            top=decision.topk(max(1,len(decision)//10)).indices
            stats[name]=dict(total=len(truth),observed=int(truth.sum()),top=len(top),found=int(truth[top].sum()),
             brier=float((decision-truth.float()).square().mean()))
        print("DIAGNOSTIC",stats,flush=True)
    target=c.out/"inventory.pt"
    cfg=dict(schema="public-use-joint-v1",rules=s["rules"],source=sha(__file__),width=c.width,
             origin=s["artifact"],seed=c.seed,steps=c.steps)
    torch.save(dict(cfg,state=network.state_dict(),optimizer=opt.state_dict()),target)
    save(c.out/"manifest.json",dict(cfg,model=sha(target),fit=len(active),diagnostic=stats))
    print("SAVED",len(active),sha(target),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=step,requested=step,steps=step))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("input","out","job"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--steps",type=int,default=3600)
    p.add_argument("--batch",type=int,default=512);p.add_argument("--width",type=int,default=96)
    train(p.parse_args())

