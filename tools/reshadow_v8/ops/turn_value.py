"""Public temporal critic. Follow the player from entrance to each own
turn until termination. Forecast the outcome, remaining own turns, and
next observed resource vector. No future feature appears in an input.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha,V8RuleBank
from inventory_value import load_life

class Temporal(nn.Module):
    def __init__(self,life,d):
        super().__init__()
        def project(n,w):
            return nn.Sequential(nn.Linear(n,w),nn.LayerNorm(w),nn.SiLU(),nn.Linear(w,w))
        self.token=life.reagent.requires_grad_(False)
        self.item=project(97,48);self.piece=project(99,48)
        self.reduce=project(48*3+10,d)
        self.history=nn.GRU(d,d,batch_first=True)
        self.finish=nn.Sequential(nn.Linear(2*d,d),nn.SiLU(),nn.Dropout(.06),nn.Linear(d,8))
        self.next=nn.Linear(2*d,10)
        self.local=nn.Linear(d,8)
    def forward(self,g,stock,cost,held,board,extra,present,prior=None):
        # stock and board are public mechanics for this frame. No persistent
        # hand addresses, game IDs, or turn-of-death cues.
        h=self.item(torch.cat((stock,cost.unsqueeze(-1)), -1))
        h=(h*held.unsqueeze(-1)).sum(-2)/4
        p=self.piece(torch.cat((board,extra[...,1:]),-1))
        own=extra[...,0]>0
        left=(p*(present&own).unsqueeze(-1)).sum(-2)/3
        right=(p*(present&~own).unsqueeze(-1)).sum(-2)/3
        v=self.reduce(torch.cat((g,h,left,right),-1))
        msg,last=self.history(v,prior)
        both=torch.cat((v,msg),-1)
        return self.finish(both),self.next(both),last,self.local(v)

def tables(c,bank):
    s=json.loads((c.input/"summary.json").read_text())
    if s["split"]!="train" or s["schema"]!="natural-inventory-sequences-v2" or bank.rules_hash!=s["rules"]:
        raise ValueError("unregistered training trajectories")
    role=None;raw=[];meta=[];off=0
    for p in s["groups"]:
        f=c.input/p["file"]
        if sha(f)!=p["dataset"]:raise ValueError("tampered segment")
        with np.load(f,allow_pickle=False) as z:
            if role is not None and not np.array_equal(role,z["roles"]):raise ValueError("mechanic drift")
            role=z["roles"];x=z["frames"];u=z["tags"]
        if len(x)!=int(u[:,-1].sum()) or p["unknown_roles"]!=0:raise ValueError("incomplete vocabulary")
        # Columns: root, branch, seat, assigned, winner, last_main_by_self, length, offset, cohort.
        offsets=off+u[:,-1].cumsum()-u[:,-1]
        meta.append(np.column_stack((u,offsets,np.full(len(u),int(p["src"][1:])))))
        off+=len(x);raw.append(x)
    frame=np.concatenate(raw);tags=np.concatenate(meta)
    return frame,tags,np.vstack((np.zeros((1,32),"f"),role.astype("f")))

def batches(frame,tags,token):
    def get(ids):
        tag=tags[ids];size=tag[:,6];start=tag[:,7]
        slot=np.arange(size.max())[None,:];valid=slot<size[:,None]
        rows=frame[start[:,None]+np.minimum(slot,size[:,None]-1)]
        r=torch.as_tensor(rows,device="cuda").long()
        ok=torch.as_tensor(valid,device="cuda")
        g=r[:,:,:10].float()/r.new_tensor((12,1,20,20,10,10,2,10,9,10))
        held=r[:,:,10:22];cost=r[:,:,22:34].float()/10
        field=r[:,:,34:].reshape(*r.shape[:2],12,5)
        board=field[...,0]
        extra=field[...,1:].float()/r.new_tensor((1,10,10,1))
        truth=torch.as_tensor(tag[:,2]==tag[:,4],device="cuda").long()
        time=(r[:,-1:,0]-r[:,:,0]).clamp(0,3)
        label=time+4*truth[:,None]
        return (g,token[held],cost,held>0,token[board],extra,board>0),ok,label
    return get

def train(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    bank=V8RuleBank.from_json(c.bank)
    life=load_life(c.inventory,bank)
    net=Temporal(life,c.width).cuda()
    frame,tags,role=tables(c,bank)
    with torch.no_grad():token=net.token(torch.as_tensor(role,device="cuda"))
    # First application of randomized opening panels is held outside fitting.
    # Missing/draw outcomes do not become losses.
    ok=tags[:,4]>=0;train=np.flatnonzero((tags[:,8]!=162)&ok)
    check=np.flatnonzero((tags[:,8]==162)&(tags[:,3]==1)&ok)
    get=batches(frame,tags,token)
    opt=torch.optim.AdamW(net.parameters(),lr=.0008,weight_decay=.015)
    for step in range(1,c.steps+1):
        ids=rng.choice(train,c.batch)
        args,valid,label=get(ids)
        out,next_,_,local=net(*args)
        diff=(next_[:,:-1]-args[0][:,1:]).square().mean(-1)
        loss=F.cross_entropy(out[valid],label[valid])+.21*F.cross_entropy(local[valid],label[valid])
        loss=loss+.25*(diff*valid[:,1:]).sum()/valid[:,1:].sum().clamp_min(1)
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),2.5);opt.step()
        if step==1 or step%200==0 or step==c.steps:
            print("TIMELINE",step,c.steps,round(float(loss),4),flush=True)
            save(c.job/"public.json",dict(phase="train",generation=81,roots=step,requested=c.steps,steps=step))

    net.eval()
    records=[]
    with torch.inference_mode():
        order=check[np.argsort(tags[check,6])]
        for k in range(0,len(order),80):
            ids=order[k:k+80];args,valid,label=get(ids)
            out,_,_,local=net(*args)
            values=[z.softmax(-1)[...,4:].sum(-1) for z in (out,local)]
            z=torch.stack((args[0][:,:,0]*12,args[0][:,:,1],(label>=4).float(),*values),2).cpu().numpy()
            who,at=np.where(valid.cpu().numpy())
            records.append(np.column_stack((tags[ids[who],:3],z[who,at])))
    rec=np.concatenate(records);reports={}
    for t in (1,3,5,7,9):
        block=rec[(np.rint(rec[:,3])==t)&(rec[:,4]==0)]
        if not len(block):continue
        odds=block[:,6];plain=block[:,7];truth=block[:,5]
        test=lambda value:dict(accuracy=float(((value>=.5)==truth).mean()),
             brier=float(np.square(value-truth).mean()),bias=float(value.mean()-truth.mean()))
        root=block[:,0].astype(int)
        # Contrast different trajectories of a common starting deal, not
        # just easy and difficult matchups pooled across the whole run.
        count=0;right=0;static=0
        for i in np.unique(root):
            w=np.flatnonzero((root==i)&(truth>0));l=np.flatnonzero((root==i)&(truth==0))
            if not len(w) or not len(l):continue
            count+=len(w)*len(l)
            def rank(v):
                comp=v[w,None]-v[l]
                return float((comp>0).sum()+.5*(comp==0).sum())
            right+=rank(odds);static+=rank(plain)
        summary=dict(n=len(block),context=test(odds),local=test(plain),crosses=count,correct=right,local_correct=static)
        reports[str(t)]=summary
        print("TURN",t,len(block),count,right,static,summary["context"]["brier"],flush=True)
    diag=c.out/"out_of_cohort.npz";np.savez_compressed(diag,frames=rec)
    cfg=dict(schema="turn-inventory-gru-v1",rules=bank.rules_hash,width=c.width,seed=c.seed,steps=c.steps,
       source=sha(__file__),life=sha(c.inventory),dataset=sha(c.input/"summary.json"),excluded_cohort=162)
    model=c.out/"timeline.pt"
    torch.save(dict(cfg,state=net.state_dict(),optimizer=opt.state_dict()),model)
    save(c.out/"summary.json",dict(cfg,model=sha(model),diagnostics=sha(diag),fitted=len(train),
         check=len(check),turns=len(frame),report=reports))
    print("SAVED",len(train),len(frame),sha(model),flush=True)
    save(c.job/"public.json",dict(phase="done",generation=81,roots=step,requested=step,steps=step))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for x in ("job","out","input","bank","inventory"):p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--width",type=int,default=96);p.add_argument("--batch",type=int,default=80)
    p.add_argument("--steps",type=int,default=3600);train(p.parse_args())

