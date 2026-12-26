"""Causal selection of a persistent learned objective, zero tactical search.
Four paired controls reveal preparation versus terminal execution. Crucially
only the *extra information* conveyed by the plan can perturb the G81 score:
subtract the network's otherwise identical plan-blind action logits.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from wave import save,sha,load_v8_checkpoint,game_stream,inputs,direct,V8RuleBank,semantics,verify_rule_compatibility
from episode_memory import encode_state,encode_act,standard
from episode_decoder import Decoder,outcomes

class Program:
    def __init__(self,c,bank):
        m=torch.load(c.cases,map_location="cuda",weights_only=True)
        net=torch.load(c.decoder,map_location="cuda",weights_only=True)
        if (m["actor"]!=sha(c.init) or m["rules"]!=bank.rules_hash or net["cases"]!=sha(c.cases)
            or net["code"]!=sha(Path(__file__).with_name("episode_decoder.py"))
            or m["source"]!=sha(Path(__file__).with_name("episode_memory.py"))
            or net["architecture"]!="episode-conditioner-v1"):
            raise ValueError("incompatible memory")
        self.net=Decoder(net["width"]).cuda().eval()
        self.net.load_state_dict(net["state"])
        self.xscale=m["scale"];self.yscale=m["action_scale"]
        self.lookup=net["fit"]
        self.goals=outcomes(m)/net["scale"]
        with torch.inference_mode():self.keys=self.net.addresses(self.goals[self.lookup])
        self.mass=m["freq"][m["code"]][self.lookup].float().clamp_min(1).log()
    @torch.inference_mode()
    def retrieve(self,state,lead,spread):
        q=self.net.address(state,lead)
        sim=q@self.keys.T
        best=(11*sim-spread[:,None]*self.mass[None]).argmax(1)
        return self.lookup[best],sim.gather(1,best[:,None]).squeeze(1)
    @torch.inference_mode()
    def adjust(self,x,acts,pad,left,goal,logits):
        prior=self.goals[goal]
        conditioned,plain,_,_=self.net(x,left,prior,standard(encode_act(acts),self.yscale),pad)
        # Centering keeps a common shift in all logits from looking useful.
        reference=logits.argmax(1);delta=conditioned-plain
        gain=delta-delta.gather(1,reference[:,None])
        combined=logits+.75*gain
        index=combined.argmax(1)
        return index,gain.gather(1,index[:,None])[:,0]
class CaseActor:
    def __init__(self,c,bank,seat,schedule,age,spread,arm):
        self.ref,self.meta=load_v8_checkpoint(c.init,"cuda");self.ref.eval()
        self.db=Program(c,bank)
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
                chosen,cost=self.db.retrieve(state[fresh],self.age[k],self.spread[k])
                # Canonicalize near-tied retrieval only when both the
                # visible key and the prior schedule are identical. No actual
                # action, other observation or result is shared by siblings.
                records=state[fresh].contiguous().cpu().numpy()
                item=chosen.cpu().tolist()
                for t,i in enumerate(k.cpu().tolist()):
                    key=(i//4,records[t].tobytes())
                    item[t]=self.decisions.setdefault(key,item[t])
                self.case[k]=torch.tensor(item,device="cuda");self.distance[k]=cost
            run=enable & (q[:,3]>1)
            if run.any():
                k=j[run]
                attempted,margin=self.db.adjust(state[run],acts[run],pad[run],left[run],self.case[k],
                                               logits[run].masked_fill(pad[run],-torch.inf))
                proposed[run]=attempted;accepted[run]=attempted!=base[run];confidence[run]=margin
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
    schedule=rng.integers(2,9,n);age=rng.integers(1,4,n);spread=rng.choice([0.,.27],size=n)
    save(root/"programs.json",dict(seat=seat.tolist(),start=schedule.tolist(),age=age.tolist(),spread=spread.tolist()))
    repeat=lambda t:np.repeat(t,b)
    guide=root/"guide.bin"
    np.stack((repeat(seat),np.full(n*b,5),np.zeros(n*b),np.full(n*b,255)),1).astype("u1").tofile(guide)
    student=CaseActor(c,bank,*map(repeat,(seat,schedule,age,spread)),np.arange(n*b)%b)
    verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    save(root/"protocol.json",dict(split="train",branches=b,seed=c.seed,roots=n,
         actor=sha(c.init),bank=bank.rules_hash,cases=sha(c.cases),decoder=sha(c.decoder),budget=0,code=sha(__file__),
         bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),programs=sha(root/"programs.json"),
         scope="episode conditioned residual; free / earlier turns / last turn / full suffix"))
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
    for k in ("job","out","bank","init","cases","decoder"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","roots","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

