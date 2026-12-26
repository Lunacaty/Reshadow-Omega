"""Distill the accepted stages of three-world resource plans into one recurrent actor.

Only the policy's own public decisions advance the GRU. The planner's
accept/reject, elapsed phases and terminal outcomes are training targets.
At play time the only inputs are the live actor view, visible roles, legal
actions and previous actual choices. There is no tactical or planning search.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
import torch.nn.functional as F
from torch import nn
from wave import save,sha
from episode_memory import encode_state,encode_act

def block(n,d):
    return nn.Sequential(nn.Linear(n,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,d))

def tensor(x,typ=torch.float32):return torch.as_tensor(x,device="cuda",dtype=typ)

class PlanActor(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.width=d
        self.register_buffer("scale",torch.ones(222))
        self.register_buffer("weight",torch.ones(190))
        self.situation=block(222+192,d)
        self.operate=block(190,d)
        self.recall=nn.GRU(2*d,d,batch_first=True)
        self.fuse=block(2*d,d)
        self.phase=nn.Linear(d,5)
        self.distinct=nn.Linear(d,1)
        self.correction=nn.Sequential(block(d*4+7,d),nn.SiLU(),nn.Linear(d,1,bias=False))
        nn.init.zeros_(self.correction[-1].weight)
    def view(self,state,actor):
        return self.situation(torch.cat((state/self.scale,actor),-1))
    def move(self,x):return self.operate(x/self.weight)
    def context(self,scene,history):
        return self.fuse(torch.cat((scene,history),-1))
    def merits(self,state,moves,old,pad):
        p=self.phase(state)
        signal=self.distinct(state).squeeze(-1)
        raw=old.masked_fill(pad,-1.e4)
        rel=(raw-raw.max(1,keepdim=True).values).clamp(-7,0)/5
        cue=torch.cat((p.softmax(1),signal.sigmoid()[:,None]),1)
        a=state[:,None].expand_as(moves)
        joint=torch.cat((moves,a,a*moves,a-moves,cue[:,None].expand(-1,moves.shape[1],-1),rel[:,:,None]),2)
        delta=3.0*torch.tanh(self.correction(joint).squeeze(-1)/3)
        return delta,p,signal
    def sequence(self,state,actor,selected):
        scene=self.view(state,actor)
        op=self.move(selected)
        origin=torch.cat((scene,op),2)
        after,_=self.recall(origin)
        prior=torch.cat((torch.zeros_like(after[:,:1]),after[:,:-1]),1)
        return self.context(scene,prior)

class Lessons:
    def __init__(self,folder,c,bank):
        read=lambda k:json.loads((folder/k).read_text())
        cfg,s,d=map(read,("protocol.json","summary.json","arena/design.json"))
        if (cfg["split"]!="train" or not cfg["learn_live"] or cfg["evidence"] or cfg["solver"]
            or not cfg.get("harvest") or not d["training_critic"] or cfg["seed"]!=d["seed"]
            or cfg["bank"]!=bank["bank"] or cfg["weights"]!=bank["actor"]
            or cfg["apprentice"]!=sha(c.parent) or s["complete"]!=s["deals"] or s["unknown"] or
            s["incomplete"] or s["unchanged_mismatch"] or sha(folder/"playbook.npz")!=s["teacher"]["file"]
            or sha(folder/"arena/games.jsonl")!=s["receipt"]):raise ValueError("not an online training tape")
        self.cfg=cfg
        with np.load(folder/"playbook.npz",allow_pickle=False) as f:
            raw=f["h"].astype(int)
            order=np.argsort(raw[:,0],kind="stable");h=raw[order]
            choose=f["actual"][order].astype(int);bids=f["ballot"][order,0].astype(int)
            score=f["outcome"]
            if not np.all(np.isin(score,[-1,0,1])) or np.any(h[:,11]!=0):raise ValueError("unauthorized target")
            item=np.r_[0,raw[:,2].cumsum()[:-1]]
            menu=np.r_[0,raw[:,3].cumsum()[:-1]]
            x=tensor(np.concatenate((f["x"],f["xe"]),1))
            g=tensor(f["g"])
            y=tensor(np.concatenate((f["y"],f["ye"]),1))
            a=tensor(f["a"][order])
            old=tensor(f["p"])
            teacher=~np.isin(np.arange(len(score)),f["control"])
        state=[]
        for k in range(0,len(h),1024):
            ids=order[k:k+1024]
            col=np.arange(max(1,raw[ids,2].max()))[None]
            valid=col<raw[ids,2,None]
            tokens=(col+item[ids,None])*valid
            state.append(encode_state(g[ids],x[tokens],tensor(~valid,torch.bool)))
        self.state=torch.cat(state)
        self.agent=a
        self.op=encode_act(y)
        self.old=old
        self.width=h[:,3]
        self.start=tensor(menu[order],torch.long)
        self.act=tensor(choose,torch.long)
        self.taken=self.op[self.start+self.act]
        self.base=tensor(h[:,4],torch.long)
        self.slot=tensor(self.width,torch.long)
        if (np.any(choose>=self.width) or np.any(choose<0) or self.op.shape[1]!=190 or self.state.shape[1]!=222
             or np.any((choose!=h[:,4])&(bids==0)) or np.any((choose!=h[:,4])&~teacher[h[:,0]])):
            raise ValueError("not an approved intervention")
        wait=bids//2
        age=np.where(h[:,7]>0,0,h[:,1]-h[:,9])
        labels=np.where(bids<=1,bids,np.where(age<wait,2,np.where(age==wait,3,4)))
        self.phase=tensor(labels,torch.long)
        lanes=h[:,0]
        self.turn=h[:,1]
        self.cuts=np.r_[0,np.bincount(lanes,minlength=len(score)).cumsum()]
        self.length=np.diff(self.cuts)
        # Only the teacher lane supplies decision labels. The sibling supplies
        # an outcome comparison, never its hand, move, prediction or memory.
        valid=(np.random.default_rng(302441+cfg["seed"]).permutation(s["deals"])%6)==0
        self.train=np.flatnonzero(teacher&~valid.repeat(2)&(self.length>0))
        self.test=np.flatnonzero(teacher&valid.repeat(2)&(self.length>0))
        self.swing=tensor((score[lanes]-score[lanes^1])/2)
        self.result=tensor(score[lanes])
        self.proof=dict(source=folder.name,groups=s["deals"],train=len(self.train),heldout=len(self.test),
           edits=int((choose!=h[:,4]).sum()),rows=len(h),phases=np.bincount(labels,minlength=5).tolist(),
           sha=s["teacher"]["file"],seed=cfg["seed"])
        print("LESSONS",self.proof,flush=True)
    def batch(self,model,ids,inspect=False):
        lens=self.length[ids]
        col=np.arange(lens.max())[None]
        gate=col<lens[:,None]
        valid=tensor(gate,torch.bool)
        rows=(self.cuts[ids,None]+col)*gate
        where=tensor(rows,torch.long)
        enc=model.sequence(self.state[where],self.agent[where],self.taken[where])
        seen=enc[valid]
        active=where[valid]
        count=self.width[rows[gate]]
        batch=len(active)
        cols=torch.arange(int(count.max()),device="cuda")
        pad=cols[None]>=self.slot[active,None]
        loc=self.start[active,None]+cols[None].expand_as(pad).masked_fill(pad,0)
        old=self.old[loc].masked_fill(pad,-1.e4)
        items=model.move(self.op[loc])
        delta,phase,hit=model.merits(seen,items,old,pad)
        chosen=self.act[active];anchor=self.base[active]
        edited=chosen!=anchor
        improve=self.swing[active]
        finished=self.result[active]
        if inspect:
            out=[]
            for gain in (.6,1.,1.4):
                current=(old+gain*delta).masked_fill(pad,-1.e4).argmax(1)
                altered=current!=anchor
                right=altered&(current==chosen)
                wrong=altered&~right
                out.append(torch.stack([v.sum() for v in (torch.ones_like(edited),edited,right,wrong,
                      right&(improve>0),edited&(improve>0),right&(self.phase[active]>=3),
                      edited&(self.phase[active]>=3),phase.argmax(1)==self.phase[active])]))
            return torch.stack(out)
        fresh=(old+delta).masked_fill(pad,-1.e4)
        r=torch.arange(batch,device="cuda")
        rival=fresh.scatter(1,chosen[:,None],-1.e4).max(1).values
        gap=fresh[r,chosen]-rival
        target=F.softplus(.2-gap)+.14*F.cross_entropy(fresh,chosen,reduction="none")
        retained=F.softplus(-4*gap)/4
        p=(old/1.2).log_softmax(1);q=(fresh/1.2).log_softmax(1)
        kl=(p.exp()*(p-q)).sum(1)
        # No privileged stage, operation kind or card. A comparable win
        # receives higher weight and a whole rescued sequence shares a vote.
        weight=torch.where(improve>0,3.0,torch.where(finished>0,1.,.20))
        cost=torch.where(edited,weight*target,retained)+.9*kl
        competence=F.cross_entropy(phase,self.phase[active],reduction="none")
        flag=F.binary_cross_entropy_with_logits(hit,edited.float(),reduction="none",pos_weight=torch.tensor(4.,device="cuda"))
        full=torch.zeros_like(enc[:,:,0])
        full[valid]=target*edited.float()*(improve>0)
        hardest=full.amax(1)
        return cost.mean()+.065*competence.mean()+.053*flag.mean()+.075*hardest.mean()

@torch.no_grad()
def evaluate(net,doc):
    net.eval();metrics=[]
    for j in range(0,len(doc.test),12):
        metrics.append(doc.batch(net,doc.test[j:j+12],True))
    sums=torch.stack(metrics).sum(0).cpu().tolist()
    return {str(k):dict(zip(("rows","wanted","right","wrong","rescued_right","rescued_wanted","late_right","late_wanted","stage"),row))
               for k,row in zip((.6,1.,1.4),sums)}

def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    torch.backends.cuda.matmul.allow_tf32=True
    c.out.mkdir()
    rng=np.random.default_rng(c.seed+82)
    ref=torch.load(c.reference,map_location="cpu",weights_only=True)
    net=PlanActor(c.width).cuda()
    net.scale.copy_(ref["scale"]);net.weight.copy_(ref["weight"])
    streams=[Lessons(f,c,ref) for f in c.inputs]
    if len({t.cfg["seed"] for t in streams})!=len(streams):raise ValueError("duplicate stream")
    optimizer=torch.optim.AdamW(net.parameters(),lr=.001,weight_decay=.025)
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,c.updates,eta_min=.000085)
    start=0
    if c.resume:
        prior=torch.load(c.resume,map_location="cuda",weights_only=True)
        if (prior["kind"]!="harvest-student-1" or prior["parent"]!=sha(c.parent) or prior["source"]!=sha(__file__)
            or prior["bank"]!=ref["bank"] or prior["width"]!=c.width):raise ValueError("incompatible resumption")
        net.load_state_dict(prior["model"])
        optimizer.load_state_dict(prior["optimizer"])
        for g in optimizer.param_groups:g["lr"]=.0004;g["initial_lr"]=.0004
        sched=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,c.updates,eta_min=.00004)
        start=prior["total"]
    history=[]
    for step in range(1,c.updates+1):
        doc=streams[(step-1)%len(streams)]
        batch=rng.choice(doc.train,12,replace=True)
        loss=doc.batch(net,batch)
        optimizer.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),.85,error_if_nonfinite=True)
        optimizer.step();sched.step()
        if step==1 or step%50==0 or step==c.updates:
            save(c.job/"public.json",dict(phase="train",generation=6,roots=step,requested=c.updates,
                loss=float(loss.detach()),steps=step,batches=step))
        if step in (1,c.updates//2,c.updates):
            checks=[evaluate(net,t) for t in streams]
            history.append(dict(step=step,metrics=checks))
            net.train()
            print("HARVEST",step,round(float(loss.detach()),5),checks[-1]["1.0"],torch.cuda.max_memory_allocated()//2**20,flush=True)
    path=c.out/"student.pt"
    torch.save(dict(kind="harvest-student-1",source=sha(__file__),parent=sha(c.parent),seed=c.seed,
        width=c.width,bank=ref["bank"],actor=ref["actor"],inputs=[t.proof["sha"] for t in streams],
        model=net.state_dict(),optimizer=optimizer.state_dict(),scheduler=sched.state_dict(),
        resume=sha(c.resume) if c.resume else None,total=start+c.updates),path)
    save(c.out/"summary.json",dict(split="train",parent=sha(c.parent),sha=sha(path),seed=c.seed,
         steps=c.updates,total=start+c.updates,proofs=[u.proof for u in streams],
         curve=history,parameters=sum(p.numel() for p in net.parameters()),peak_mib=torch.cuda.max_memory_allocated()//2**20))
    save(c.job/"public.json",dict(phase="done",generation=6,roots=c.updates,requested=c.updates,steps=c.updates,snapshots=1))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","parent","reference"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--resume",type=Path)
    p.add_argument("--inputs",nargs="+",type=Path,required=True)
    for k in ("seed","width","updates"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
