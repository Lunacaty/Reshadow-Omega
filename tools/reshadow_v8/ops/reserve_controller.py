"""Frozen no-lookahead student, two credit horizons on matched openings.
A single physical reservation can be active. It is dropped on observed loss
or mutation of that hand object. The blind reference gets the same redraw.
"""
from pathlib import Path
import torch,numpy as np,argparse,json
from wave import game_stream,V8RuleBank,save,sha,semantics,verify_rule_compatibility,direct,load_v8_checkpoint,inputs
from chance_arms import Integrator
from duration_student import Estimate,predict
from appointment import projection

def situation(g,entity,ep,move):
    row=torch.arange(len(g),device=g.device)
    selfcard=entity[:,:,0]>0
    selfhand=selfcard&(entity[:,:,1]>0)&~ep
    scene=[g[:,1]*20,g[:,2]*20,g[:,3]*10,g[:,4]*10,g[:,8]*10,g[:,5]*2,
           move[:,8]*10,selfhand.float().sum(1)]
    for own in (True,False):
        mask=((entity[:,:,2]>0)&(selfcard==own)&~ep).float()
        scene.extend([mask.sum(1),*(10*(mask*entity[:,:,k]).sum(1) for k in (7,8)),
                      (mask*entity[:,:,13]).sum(1)])
    return move[:,36:68],entity[:,:,20:52],selfhand,torch.stack(scene,1)


class Reserve:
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
        self.expiry=torch.zeros(n,dtype=torch.long,device="cuda")
        self.spent=torch.zeros(n,dtype=torch.long,device="cuda")
        self.trace=[];self.val=[]
        w=torch.load(c.student,map_location="cuda",weights_only=True)
        if (w["kind"]!="learnt-reservation-1" or w["code"]!=sha(Path(__file__).with_name("duration_student.py"))
            or w["rules"]!=bank.rules_hash or w["life"]!=sha(c.life)):raise ValueError("wrong apprentice")
        self.mu,self.sig=w["center"],w["scale"];self.models=[]
        for state in w["models"]:
            net=Estimate(w["width"]).cuda().eval();net.load_state_dict(state);self.models.append(net)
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

        learn=self.arms[j]
        r=torch.arange(len(j),device="cuda");t=q[:,4].long()
        wire=slab[:,end+24*(e+a):-96].to("cuda").long().view(len(j),a,2)
        mask=wire[:,:,0];status=wire[:,0,1];main=own&((status>>20)>0)
        held=status&1023
        action=mask[r,base]
        # If a protected object is gone, clients may immediately reprice
        # another offer; a blocked option is never a legal-action filter.
        bound=(held>0)&main&(t<self.expiry[j])
        protect=(mask&held[:,None])!=0
        free=~protect&~pad
        continued=bound&free.any(1)&protect[r,base]
        picked=torch.where(continued,logits.masked_fill(~free,-torch.inf).argmax(1),picked)
        available=(mask&action[:,None])==0
        available&=~pad
        can=main&(learn>0)&~bound&(action>0)&(y[r,base,0]>0)&available.any(1)&(self.spent[j]<3)
        ticket=torch.full_like(j,-1);duration=torch.zeros_like(j)
        ix=torch.where(can)[0]
        if len(ix):
            alt=logits[ix].masked_fill(~available[ix],-torch.inf).argmax(1)
            feat=situation(g[ix],x[ix],ep[ix],y[ix,base[ix]])
            val=projection(self.engine.life,*feat,y[ix,alt,7]>0)
            obs=((val-self.mu)/self.sig).clamp(-4,4)
            est=torch.stack([predict(net(obs)) for net in self.models])
            votes=est.mean(0);lower=votes-est.std(0)
            day=(learn[ix]==1)&(lower[:,0]>0)
            # On the second arm, both expected price and marginal value
            # of paying the extra delay must survive ensemble disagreement.
            one=(learn[ix]==2)&(lower[:,2]>0)
            two=(learn[ix]==2)&(lower[:,3]>0)&(lower[:,6]>0)
            chosen=day|one|two
            duration[ix]=torch.where(two,2,chosen.long())
            kk=ix[chosen];sid=j[kk]
            picked[kk]=alt[chosen]
            ticket[kk]=action[kk]
            self.expiry[sid]=t[kk]+duration[kk];self.spent[sid]+=1
            self.val.append(torch.cat((torch.stack((j[ix],t[ix],base[ix],alt,duration[ix]),1),votes,lower),1).cpu().numpy())
        self.trace.append(torch.stack((j[own],t[own],base[own],picked[own],ticket[own],held[own],duration[own],continued[own]),1).int().cpu().numpy())
        return torch.stack((picked,ticket),1).int().cpu().numpy()

def run(c):
    torch.set_num_threads(1);n=c.roots;b=3
    if c.budget!=0 or n%544:raise ValueError("unbalanced grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+1371)
    ids=np.arange(n);seats=(rng.permutation(272)[ids%272]+ids//272)%2
    arms=np.arange(n*b)%b
    guide=root/"guide.bin"
    np.stack((np.repeat(seats,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seats.tolist()))
    agent=Reserve(c,bank,tab,np.repeat(seats,b),arms)
    verify_rule_compatibility(bank,None,ckpt_meta=agent.meta)
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,actor=sha(c.init),budget=c.budget,
          engine=sha("bin/DeckSearch.dll"),code=sha(__file__),bank=bank.rules_hash,bridge=sha("wave.py"),
          programs=sha(root/"programs.json"),guide=sha(guide),scope="same robust draw; 0 base; 1 short student; 2 duration student; no tactical rollout",student=sha(c.student),samples=c.samples,life=sha(c.life),hand=sha(c.hand)))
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
        seconds=stats["seconds"],wins=(score[valid]==1).sum(0).tolist(),short=arm(1),dynamic=arm(2),
        reserve=count(acts[:,6]>0).sum(0).tolist(),long=count(acts[:,6]==2).sum(0).tolist(),
        honor=count(acts[:,7]>0).sum(0).tolist(),receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"choices.npz"))
    save(root/"summary.json",summary);print("SEALED",summary,flush=True)
    report(result,stats["rows"],n*b,n*b,stats["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init","life","hand","student"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","roots","samples","budget","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

