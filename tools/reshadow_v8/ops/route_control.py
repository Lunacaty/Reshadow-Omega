"""Real games in a crossed initiation x continuation experiment.
A candidate is nominated by an inventory forecast. The third arm acts
on the same intent but keeps the original first move. Only traces of
actual preceding decisions are supplied to the plan's recurrent policy.
"""
from pathlib import Path
import torch,numpy as np,argparse,json
from wave import game_stream,V8RuleBank,save,sha,semantics,verify_rule_compatibility,direct,load_v8_checkpoint,inputs
from chance_arms import Integrator
from conditional_route import Route
from episode_memory import encode_act,encode_state
from producer import Producer,project_public

class Executor:
    def __init__(self,c,bank,n):
        p=torch.load(c.producer,map_location="cuda",weights_only=True)
        q=torch.load(c.route,map_location="cuda",weights_only=True)
        if (p["rules"]!=bank.rules_hash or p["reference"]!=sha(c.init) or q["bank"]!=bank.rules_hash
            or q["actor"]!=sha(c.init) or q["source"]!=sha(Path(__file__).with_name("conditional_route.py"))
            or q["kind"]!="conditional-route-v1"):raise ValueError("incompatible contract")
        self.creator=Producer(p["width"]).cuda().eval();self.creator.load_state_dict(p["state"])
        self.minimum=float(p["stats"]["future_joint"]["observed"])
        self.policy=Route(q["width"]).cuda().eval();self.policy.load_state_dict(q["state"])
        self.scale,self.weight=q["scale"],q["weight"];self.span=q["span"]
        self.clock=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.used=torch.zeros_like(self.clock)
        self.anchor=torch.zeros(n,q["width"],device="cuda");self.memory=torch.zeros_like(self.anchor)
        self.stopped=torch.zeros(n,dtype=torch.bool,device="cuda")

    def view(self,g,obj,ep,act):
        return encode_state(g,obj,ep)/self.scale,encode_act(act)/self.weight

    def propose(self,g,obj,ep,act,pad,base,prior):
        scene=project_public(g,obj,ep)
        pred,_=self.creator(scene,act)
        prob=pred.softmax(2)[:,:,4].masked_fill(pad|(act[:,:,7]>0),0.)
        r=torch.arange(len(base),device=base.device)
        diff=prob-prob[r,base,None]
        live=(diff>self.minimum)&~pad&(act[:,:,7]<=0)
        high=diff.masked_fill(~live,-1.).max(1).values
        eligible=live&(diff>=(high-.1*self.minimum)[:,None])
        select=prior.masked_fill(~eligible,-torch.inf).argmax(1)
        return torch.where(eligible.any(1),select,-1),diff[r,select]

    def begin(self,j,t,x,program):
        intention=self.policy.start(x,program)
        self.clock[j]=t;self.memory[j]=intention;self.anchor[j]=intention
        self.used[j]=0;self.stopped[j]=False

    def follow(self,j,t,x,actions,pad,reference,locked):
        dt=t-self.clock[j]
        safe=dt.clamp(0,3)
        out,plain,compat=self.policy.price(x,actions,safe,self.anchor[j],self.memory[j],pad)
        r=torch.arange(len(j),device=j.device)
        selected=out.argmax(1)
        gap=out[r,selected]-out[r,reference]
        change=gap-plain[r,selected]+plain[r,reference]
        # Stop if the observed state has broken the plan's premise.
        # Retain the base action when confidence is low, or when the
        # recurrent code supplies no additional preference of its own.
        quit=(dt<0)|(dt>3)|(self.used[j]>=self.span)|(compat < -1.38)
        self.stopped[j]|=quit
        take=~locked&~self.stopped[j]&(compat>=0)&(change>0)&(gap>.15)
        played=torch.where(take,selected,reference)
        self.memory[j]=self.policy.move(x,actions[r,played],safe,self.memory[j])
        self.used[j]+=1
        return played,torch.stack((dt.float(),compat,change,gap,quit.float(),selected.float()),1)
class Trial:
    def __init__(self,c,bank,table,seats,arms):
        self.model,self.meta=load_v8_checkpoint(c.init,"cuda");self.model.eval()
        self.engine=Integrator(c,bank,table)
        self.seats=torch.as_tensor(seats,device="cuda")
        self.arms=torch.as_tensor(arms,device="cuda")
        n=len(seats)
        self.mem=torch.zeros(2*n,self.model.cfg.d_model,device="cuda")
        self.started=torch.zeros(n,dtype=torch.bool,device="cuda")
        self.panel=torch.zeros((n,16,3),device="cuda")
        self.log=torch.zeros((n,7),dtype=torch.long,device="cuda")
        self.trace=[];self.val=[]
        self.exec=Executor(c,bank,n)
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();actor=q[:,1].long();key=2*j+actor
        logits,h,_=direct(self.model,g,x,y,ep,pad,self.mem[key])
        self.mem[key]=h
        own=actor==self.seats[j]
        base=logits.masked_fill(pad,-torch.inf).argmax(1)
        picked=torch.where(own&(q[:,7]==1)&(q[:,5]>=0),q[:,5].long(),base)
        enter=own&~self.started[j]
        if enter.any():
            ix=torch.where(enter)[0];k=j[ix];arm=self.arms[k]
            if not (q[ix,3]==16).all() or (q[ix,4]!=0).any():raise ValueError("opening expected")
            extra=slab[:,end:end+24*(e+a)].to("cuda").view(len(j),e+a,24)
            hand=torch.cat((x[ix],extra[ix,:e]),2);moves=torch.cat((y[ix,:16],extra[ix,e:e+16]),2)
            pool=slab[:,-96:].to("cuda")[ix]
            mean,agree,discount,ok=self.engine.plans(hand,moves,pool,base[ix])
            self.panel[k]=torch.stack((mean,agree,discount),2)
            best=mean.argmax(1)
            robust=agree.clamp_max(.5).minimum(discount)
            top,index=robust.max(1)
            index=((robust>=top[:,None]-1e-6)&(robust>0)).long().argmax(1)
            choice=torch.where(top>0,index,base[ix])
            picked[ix]=torch.where(ok,choice,base[ix])
            self.started[k]=True
            self.log[k]=torch.stack((k,base[ix],best,index,picked[ix],ok.long(),arm),1)


        ordinary=picked.clone()
        turn=q[:,4].long()
        main=own&(turn>0)&(q[:,3]>1)
        live=main&(self.exec.clock[j]>=0)&~self.exec.stopped[j]&((self.arms[j]&2)>0)
        eligible=main&(self.exec.clock[j]<0)&(q[:,7]!=1)&(y[:,0,0]>=0)
        nomination=torch.full_like(j,-1);diagnostic=torch.zeros(len(j),6,device=j.device)
        strength=torch.zeros_like(turn,dtype=torch.float)
        changes=torch.where(live|eligible)[0]
        if len(changes):
            ext=slab[:,end:end+24*(e+a)].to("cuda").view(len(j),e+a,24)
            obj=torch.cat((x,ext[:,:e]),2).half().float()
            act=torch.cat((y,ext[:,e:]),2).half().float()
            state=g.half().float()
            enroll=torch.where(eligible)[0]
            if len(enroll):
                u=enroll
                offer,delta=self.exec.propose(state[u],obj[u],ep[u],act[u],pad[u],base[u],logits[u])
                nomination[u]=offer;strength[u]=delta
                u=enroll[offer>=0]
                if len(u):
                    r=torch.arange(len(u),device=j.device);which=nomination[u]
                    z,a0=self.exec.view(state[u],obj[u],ep[u],act[u])
                    self.exec.begin(j[u],turn[u],z,a0[r,which])
                    picked[u]=torch.where((self.arms[j[u]]&1)>0,which,ordinary[u])
            use=torch.where(live)[0]
            if len(use):
                u=use
                z,a0=self.exec.view(state[u],obj[u],ep[u],act[u])
                chosen,features=self.exec.follow(j[u],turn[u],z,a0,pad[u],ordinary[u],q[u,7]==1)
                picked[u]=chosen;diagnostic[u]=features
        z=torch.where(main)[0]
        if len(z):
            self.trace.append(torch.stack((j[z],turn[z],ordinary[z],picked[z],nomination[z],
                live[z],self.exec.stopped[j[z]],q[z,7]==1),1).int().cpu().numpy())
            self.val.append(torch.cat((strength[z,None],diagnostic[z]),1).half().cpu().numpy())
        return torch.stack((picked,torch.full_like(j,-1)),1).int().cpu().numpy()

def run(c):
    torch.set_num_threads(1);n=c.roots;b=4
    if c.budget<0 or n%544:raise ValueError("unbalanced grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+1371)
    ids=np.arange(n);seats=(rng.permutation(272)[ids%272]+ids//272)%2
    arms=np.arange(n*b)%b
    guide=root/"guide.bin"
    np.stack((np.repeat(seats,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seats.tolist()))
    agent=Trial(c,bank,tab,np.repeat(seats,b),arms)
    verify_rule_compatibility(bank,None,ckpt_meta=agent.meta)
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,actor=sha(c.init),budget=c.budget,
          engine=sha("bin/DeckSearch.dll"),code=sha(__file__),bank=bank.rules_hash,bridge=sha("wave.py"),
          programs=sha(root/"programs.json"),guide=sha(guide),scope="same robust draw; 0 base; 1 first; 2 continuation; 3 joint",route=sha(c.route),producer=sha(c.producer),samples=c.samples,life=sha(c.life),hand=sha(c.hand)))
    def report(out,rows,done,requested,seconds,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=requested,
             steps=rows,workers=c.workers,games=done))
        print("OPENING",done,requested,rows,round(seconds,1),flush=True)
    result,stats=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",agent,report,
                                      branches=b,guide=guide,details=True,opening_chance=True,reserve=True,basket=True,origin=True)
    acts=np.concatenate(agent.trace)
    decisions=np.concatenate(agent.val)
    starts=agent.log.cpu().numpy().reshape(n,b,7)
    aligned=np.ptp(starts[:,:,4],axis=1)==0
    winner=result[:,1].reshape(n,b)
    offer=np.full((n*b,4),-1,dtype="i4")
    marks=acts[acts[:,4]>=0]
    if len(set(marks[:,0].tolist()))!=len(marks):raise ValueError("repeated launch")
    offer[marks[:,0],:3]=marks[:,[1,2,4]]
    span=np.zeros(n*b,dtype=int)
    for row in acts:
        k=row[0]
        if row[4]>=0:offer[k,3]=span[k]
        span[k]+=1
    synchronized=(np.ptp(offer.reshape(n,b,4),axis=1)==0).all(1)
    aligned&=synchronized
    valid=(winner!=-1).all(1)&aligned
    score=np.where(winner==-2,.5,(winner==seats[:,None]).astype("f"))
    np.savez_compressed(root/"choices.npz",actions=acts,quotes=decisions,opening=starts,aligned=aligned,score=score)
    def count(mask):
        return np.bincount(acts[:,0],weights=mask,minlength=n*b).reshape(n,b)
    changed=count((acts[:,2]!=acts[:,3])&(acts[:,1]>0))
    if changed[:,0].any():raise ValueError("control received a recommendation")
    d=score-score[:,0:1]
    def arm(i):
        z=d[valid,i];hits=changed[valid,i]>0
        return dict(n=int(hits.sum()),good=int((z>0).sum()),bad=int((z<0).sum()),net=float(z.sum()),
          unexplained=int(((z!=0)&~hits).sum()))
    summary=dict(games=n*b,known=int((winner!=-1).sum()),aligned=int(aligned.sum()),complete=int(valid.sum()),
        seconds=stats["seconds"],wins=(score[valid]==1).sum(0).tolist(),first_only=arm(1),follow_only=arm(2),joint=arm(3),
        unique_wins=int(((score[:,3]==1)&(score[:,:3].max(1)==0)&valid).sum()),
        unique_losses=int(((score[:,3]==0)&(score[:,:3].min(1)==1)&valid).sum()),
        interaction=float((score[:,3]-score[:,1]-score[:,2]+score[:,0])[valid].sum()),
        nominations=count(acts[:,4]>=0).sum(0).tolist(),follow_edits=count((acts[:,5]>0)&(acts[:,2]!=acts[:,3])).sum(0).tolist(),
        abandoned=count(acts[:,6]>0).astype(bool).sum(0).tolist(),receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"choices.npz"))
    save(root/"summary.json",summary);print("SEALED",summary,flush=True)
    report(result,stats["rows"],n*b,n*b,stats["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init","life","hand","route","producer"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","roots","samples","budget","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

