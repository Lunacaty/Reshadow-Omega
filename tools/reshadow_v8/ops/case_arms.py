"""One case, two decisions: anticipate the preparation, execute the ending.

There is no code for a particular deck, card, damage amount or tactic. The
archive contains the agent's earlier natural training wins. Only the actor's
current observation and legal menu can bind a historical event to this game.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from wave import save,sha,load_v8_checkpoint,game_stream,inputs,direct,V8RuleBank,semantics,verify_rule_compatibility
from episode_memory import encode_state,encode_act,standard

class CaseIndex:
    def __init__(self,c,bank):
        mem=torch.load(c.cases,map_location="cuda",weights_only=True)
        if (mem["architecture"]!="public-episode-memory-v1" or mem["actor"]!=sha(c.init)
            or mem["rules"]!=bank.rules_hash or mem["source"]!=sha(Path(__file__).with_name("episode_memory.py"))):
            raise ValueError("incompatible archive")
        self.q=standard(mem["state"],mem["scale"])
        self.a=standard(mem["event"],mem["action_scale"])
        self.xscale=mem["scale"];self.yscale=mem["action_scale"]
        self.verb=mem["event"][:,:8].float()
        self.live=mem["event"][:,10]>0
        self.role=mem["event"][:,32:64].float()
        self.owner=mem["owner"];self.age=mem["age"].long()
        self.starts=mem["starts"];self.raw=mem["state"]
        self.lookup=torch.full((len(mem["length"]),mem["span"]+1),-1,device="cuda",dtype=torch.long)
        self.lookup[self.owner[self.starts],self.age[self.starts]]=self.starts
        self.freq=mem["freq"][mem["code"]].float()
        self.search={}
        for h in range(1,mem["span"]+1):
            ix=self.starts[self.age[self.starts]==h]
            self.search[h]=ix,self.q[ix],self.freq[self.owner[ix]].log()
    def nearest(self,z,age,spread):
        order=torch.zeros(len(z),device=z.device,dtype=torch.long)
        value=torch.zeros(len(z),device=z.device)
        for h,(ix,q,abundance) in self.search.items():
            idx=torch.where(age==h)[0]
            if not len(idx):continue
            x=z[idx]
            d=torch.cdist(x,q).square()/x.shape[1]
            score=d+spread[idx,None]*abundance[None]
            selected=score.argmin(1)
            order[idx]=self.owner[ix[selected]]
            value[idx]=d.gather(1,selected[:,None])[:,0]
        return order,value
    def bind(self,z,y,pad,step,owner,left,base):
        # Soft, monotone realignment to a recent range of states, with
        # hard checks on legal operation kind and public source semantics.
        where=step[:,None]+torch.arange(4,device="cuda")[None]
        r=torch.arange(len(base),device="cuda")
        use=where.clamp_max(len(self.owner)-1)
        valid=(where<len(self.owner)) & (self.owner[use]==owner[:,None]) & (self.age[use]==left[:,None])
        ops=encode_act(y)
        legal=~pad
        matches=(ops[:,None,:,:8]==self.verb[use][:,:,None,:]).all(3)
        same_role=((ops[:,None,:,32:64]-self.role[use][:,:,None]).abs().amax(-1)<.003)
        same_role|=~self.live[use][:,:,None]
        ok=valid[:,:,None]&matches&same_role&legal[:,None]
        dx=(z[:,None,:]-self.q[use]).square().mean(-1)
        dy=torch.cdist(self.a[use],standard(ops,self.yscale)).square()/ops.shape[-1]
        distance=dy+.42*dx[:,:,None]+.16*torch.arange(4,device="cuda")[None,:,None]
        d,loc=distance.masked_fill(~ok,torch.inf).flatten(1).min(1)
        accepted=d<.85
        hit=loc//ops.shape[1]
        action=loc%ops.shape[1]
        new_step=torch.where(accepted,where[r,hit]+1,step)
        return torch.where(accepted,action,base),new_step,accepted,d.clamp_max(9)
    
class CaseActor:
    def __init__(self,c,bank,seat,schedule,age,spread,arm):
        self.ref,self.meta=load_v8_checkpoint(c.init,"cuda");self.ref.eval()
        self.db=CaseIndex(c,bank)
        n=len(seat);self.n=n
        self.mem=torch.zeros(2*n,self.ref.cfg.d_model,device="cuda")
        self.seat=torch.as_tensor(seat,device="cuda").long()
        self.arm=torch.as_tensor(arm,device="cuda").long()
        self.start=torch.as_tensor(schedule,device="cuda").long()
        self.age=torch.as_tensor(age,device="cuda").long()
        self.spread=torch.as_tensor(spread,device="cuda").float()
        self.case=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.focus=torch.full_like(self.case,-1);self.ptr=self.case.clone()
        self.distance=torch.zeros(n,device="cuda")
        self.decisions={}
        self.trace=[]
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();actor=q[:,1].long();turn=q[:,4].long()
        key=2*j+actor
        logits,h,_=direct(self.ref,g,x,y,ep,pad,self.mem[key]);self.mem[key]=h
        base=logits.masked_fill(pad,-torch.inf).argmax(1)
        own=self.seat[j]==actor
        bias=turn-self.start[j]
        left=self.age[j]-bias
        enable=own&(bias>=0)&(left>=0)
        actual=base.clone();proposed=base.clone()
        accepted=torch.zeros_like(enable);confidence=torch.full_like(j,10,dtype=torch.float32)
        if enable.any():
            info=slab[:,end:].to("cuda").view(len(j),e+a,24)
            obj=torch.cat((x,info[:,:e]),-1)
            acts=torch.cat((y,info[:,e:]),-1)
            state=standard(encode_state(g,obj,ep),self.db.xscale)
            fresh=enable&(self.case[j]<0)
            if fresh.any():
                k=j[fresh]
                chosen,cost=self.db.nearest(state[fresh],self.age[k],self.spread[k])
                # Canonicalize near-tied retrieval only when both the
                # visible key and the prior schedule are identical. No actual
                # action, other observation or result is shared by siblings.
                records=state[fresh].contiguous().cpu().numpy()
                item=chosen.cpu().tolist()
                for t,i in enumerate(k.cpu().tolist()):
                    key=(i//4,records[t].tobytes())
                    item[t]=self.decisions.setdefault(key,item[t])
                self.case[k]=torch.tensor(item,device="cuda");self.distance[k]=cost
            nextturn=enable&(self.focus[j]!=turn)
            if nextturn.any():
                k=j[nextturn]
                self.focus[k]=turn[nextturn]
                self.ptr[k]=self.db.lookup[self.case[k],left[nextturn]]
            run=enable&(self.ptr[j]>=0)
            if run.any():
                k=j[run]
                tried,nxt,ok,dist=self.db.bind(state[run],acts[run],pad[run],self.ptr[k],self.case[k],left[run],base[run])
                self.ptr[k]=nxt;proposed[run]=tried;accepted[run]=ok;confidence[run]=dist
            follow=enable&torch.where(left>0,(self.arm[j]&1)>0,(self.arm[j]&2)>0)
            actual=torch.where(follow,proposed,base)
        tape=torch.stack((j,actor,turn,q[:,3],base,actual,proposed,self.case[j],left,accepted,
                          self.ptr[j],confidence,self.distance[j]),1).cpu().numpy()
        self.trace.append(tape[own.cpu().numpy()])
        return tape[:,5].astype("i4")

def run(c):
    torch.set_num_threads(1);c.out.mkdir()
    if c.roots%544:raise ValueError("complete training roster")
    root=c.out
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+2377);n=c.roots;b=4;ids=np.arange(n)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    schedule=rng.integers(2,9,n);age=rng.integers(1,4,n);spread=rng.choice([0.,.12],size=n)
    save(root/"programs.json",dict(seat=seat.tolist(),start=schedule.tolist(),age=age.tolist(),spread=spread.tolist()))
    repeat=lambda t:np.repeat(t,b)
    guide=root/"guide.bin"
    np.stack((repeat(seat),np.full(n*b,5),np.zeros(n*b),np.full(n*b,255)),1).astype("u1").tofile(guide)
    student=CaseActor(c,bank,*map(repeat,(seat,schedule,age,spread)),np.arange(n*b)%b)
    verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    save(root/"protocol.json",dict(split="train",branches=b,seed=c.seed,roots=n,
         actor=sha(c.init),bank=bank.rules_hash,cases=sha(c.cases),budget=0,code=sha(__file__),
         bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),programs=sha(root/"programs.json"),
         scope="one agent-generated memory; free / earlier turns / last turn / full suffix"))
    def report(out,rows,done,requested,seconds,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=requested,
                steps=rows,workers=c.workers))
        print("CASES",done,requested,rows,round(seconds,2),flush=True)
    out,t=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",student,report,
                      branches=b,guide=guide,details=True)
    tape=np.concatenate(student.trace)
    j=tape[:,0].astype("i")
    first=student.case.cpu().numpy().reshape(n,b)
    aligned=(np.ptp(first,axis=1)==0)
    print("ALIGNMENT",int(aligned.sum()),n,flush=True)
    touched=np.bincount(j,weights=(tape[:,4]!=tape[:,5]),minlength=n*b).reshape(n,b)
    if touched[:,0].sum():raise ValueError("base leakage")
    outcome=out[:,1].reshape(n,b)
    valid=(outcome!=-1).all(1)&aligned
    reward=np.where(outcome==-2,.5,(outcome==seat[:,None]).astype("f"))
    def stats(mask):
        use=mask&valid
        y=reward[use];v=y[:,1:]-y[:,:1]
        return dict(n=int(use.sum()),touch=(touched[use]>0).sum(0).tolist(),
           wins=(y==1).sum(0).tolist(),pos=(v>0).sum(0).tolist(),neg=(v<0).sum(0).tolist(),
           total=v.sum(0).tolist(),combined_only=int(((y[:,3]==1)&(y[:,:3]==0).all(1)).sum()),
           reverse=int(((y[:,3]==0)&(y[:,:3]==1).all(1)).sum()))
    saved=root/"decisions.npz"
    np.savez_compressed(saved,tape=tape,coverage=first[:,0],anchors=first,aligned=aligned,valid=valid,score=reward,touched=touched)
    s=dict(games=n*b,n=n*b,discordant=int((~aligned).sum()),unknown=int((outcome==-1).sum()),complete=int(valid.sum()),covered=int((first[:,0]>=0).sum()),
           effect=stats(valid),by_age={str(k):stats(age==k) for k in range(1,4)},
           diverse=stats(spread>0),nearest=stats(spread==0),receipt=sha(root/"arena/games.jsonl"),trace=sha(saved),timing=t)
    save(root/"summary.json",s);print("SEALED",s["covered"],s["effect"],flush=True)
    report(out,t["rows"],n*b,n*b,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init","cases"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","roots","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

