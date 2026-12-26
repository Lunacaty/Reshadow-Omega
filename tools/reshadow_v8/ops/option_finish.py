"""Matched tactical continuation and option settlement following the first full usable turn with an amortized continuation value.
Only the live seat's memory enters its projections, never the opposing hidden
prefix. In each of three public worlds, price immediate use, a one-turn reserve,
and a longer reserve after observing both hypothetical opposing responses.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import game_stream,inputs,direct,save,sha,V8RuleBank,semantics,verify_rule_compatibility,load_v8_checkpoint
from chance_arms import Integrator
from turn_value import Temporal
from open_league import ci
from appointment import Apprentice,projection,estimate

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



class Survey:
    def __init__(self,c,bank,tab,seats,active,start):
        self.actor,self.meta=load_v8_checkpoint(c.init,"cuda");self.actor.eval()
        self.initial=Integrator(c,bank,tab)
        w=torch.load(c.critic,map_location="cuda",weights_only=True)
        if w["life"]!=sha(c.life) or w["rules"]!=bank.rules_hash:raise ValueError("timing model mismatch")
        self.value=Temporal(self.initial.life,w["width"]).cuda().eval();self.value.load_state_dict(w["state"])
        n=len(seats)
        self.seats=torch.as_tensor(seats,device="cuda")
        self.active=torch.as_tensor(active,device="cuda")
        self.start=torch.as_tensor(start,device="cuda")
        self.mem=torch.zeros(20*n,self.actor.cfg.d_model,device="cuda")
        self.hist=torch.zeros(10*n,w["width"],device="cuda")
        self.pending=torch.zeros(n,2,w["width"],device="cuda")
        self.trigger=torch.zeros(n,dtype=torch.bool,device="cuda")
        self.turn=torch.zeros(n*10,dtype=torch.long,device="cuda")
        self.at=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.starts=torch.full((n,3),-1,dtype=torch.long,device="cuda")
        self.slots=torch.arange(1,10,device="cuda")
        self.queries=[];self.trace=[];self.appointments=[];self.visits=[]
        self.state=w=torch.load(c.alloc,map_location="cuda",weights_only=True)
        if (w["kind"]!="turn-credit-priority-v1" or w["source"]!=sha(Path(__file__).with_name("appointment.py"))
            or w["life"]!=sha(c.life) or w["bank"]!=bank.rules_hash):raise ValueError("incompatible allocator")
        self.voters=[]
        for h in w["models"]:
            model=Apprentice(w["width"]).cuda().eval();model.load_state_dict(h);self.voters.append(model)

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();actor=q[:,1].long();t=q[:,4].long()
        slot=q[:,8].long();resolution=q[:,9].long()
        u=10*j+slot;k=2*u+actor
        real=slot==0;own=actor==self.seats[j]
        live=own&real
        active=self.active[j]
        opening=live&(self.starts[j,0]<0)
        rows=torch.arange(len(j),device="cuda")
        update=real&self.trigger[j]&(resolution>0)
        r=j[update];self.hist[10*r]=self.pending[r,((resolution[update]==1)|(resolution[update]==3)).long()];self.trigger[r]=False
        scores,m,_=direct(self.actor,g,x,y,ep,pad,self.mem[k]);self.mem[k]=m
        logits=scores.masked_fill(pad,-torch.inf);base=logits.argmax(1)
        picked=base.clone();other=torch.full_like(j,-1)
        if opening.any():
            ix=torch.where(opening)[0];z=j[ix]
            if not (q[ix,3]==16).all() or (t[ix]!=0).any():raise ValueError("unexpected first choice")
            ex=slab[:,end:end+24*(e+a)].to("cuda").view(len(j),e+a,24)
            hand=torch.cat((x[ix],ex[ix,:e]),2);actions=torch.cat((y[ix,:16],ex[ix,e:e+16]),2)
            mean,agree,adjust,ok=self.initial.plans(hand,actions,slab[:,-96:].to("cuda")[ix],base[ix])
            robust=agree.clamp_max(.5).minimum(adjust)
            best,choice=robust.max(1)
            # Identical visible copies can yield equivalent menus. Use
            # the lowest menu index under score differences below 1e-6.
            tie=(robust>=best[:,None]-1e-6)&(robust>0)
            choice=tie.long().argmax(1)
            picked[ix]=torch.where(ok&(best>0),choice,base[ix])
            self.starts[z]=torch.stack((base[ix],picked[ix],ok.long()),1)

        def observe(ix,finish):
            h=x[ix];gl=g[ix];isboard=(h[:,:,2]>0)&~ep[ix];selfside=h[:,:,0]>0
            hand=(h[:,:,1]>0)&selfside&~ep[ix]
            # Same physical observable ordering and axis scaling as E166.
            gv=torch.stack((t[ix].float()/12,torch.full_like(gl[:,0],float(finish)),gl[:,1],gl[:,2],gl[:,3],
                  gl[:,4],gl[:,5],gl[:,8],hand.sum(1)/9,isboard.sum(1)/10),1)
            props=torch.stack((selfside.float(),h[:,:,7],h[:,:,8],h[:,:,13]),2)
            z=self.value.token(h[:,:,20:52])
            args=(gv,z,h[:,:,6],hand,z,props,isboard)
            val,_,nxt,_=self.value(*[r.unsqueeze(1) for r in args],prior=self.hist[u[ix]][None])
            return val[:,0].softmax(-1)[:,4:].sum(1),nxt[0]

        main=own&(t>0)&(y[:,0,0]>=0)
        # Menus for choices are separately represented by a negative kind.
        first=main&(self.turn[u]!=t)
        leaf=(slot>0)&(q[:,6]==2)
        ix=torch.where(first|leaf)[0]
        if len(ix):
            val,nxt=observe(ix,False);self.hist[u[ix]]=nxt;self.turn[u[ix]]=t[ix]
            priced=leaf[ix]
            other[ix[priced]]=-2-(val[priced]*1000000).round().long()
        info=slab[:,end+24*(e+a):-96].to("cuda").reshape(len(j),a,2).long()
        uses=info[:,:,0];held=info[:,:,1]
        original=uses[rows,base]
        age=t-self.at[j]
        duration=torch.where(real,(resolution==1).long()+2*(resolution==3).long(),(slot-1)%3)
        protected=main&~leaf&(self.at[j]>=0)&(age>=0)&(age<duration)
        locked=(held>0)&protected[:,None]
        if locked.any():
            free=(~locked)&~pad
            picked=torch.where(protected&free.any(1),logits.masked_fill(~free,-torch.inf).argmax(1),picked)
        # A hypothetical public finishing line is usable by both real
        # policies and by all coupled continuations on equal terms. A projected
        # win takes precedence over any reservation; log any broken plan.
        advice=own&(q[:,7]==1)&(q[:,5]>=0)
        chosen=q[:,5].long().clamp_min(0)
        if advice.any():
            closed=advice&locked[rows,chosen]
            self.visits.append(torch.stack((j[advice],slot[advice],t[advice],picked[advice],
                  chosen[advice],closed[advice]),1).int().cpu().numpy())
            picked=torch.where(advice,chosen,picked)
        possible=live&active&~advice&main&(q[:,6]==1)&(t>=self.start[j])&(original>0)&(y[rows,base,0]>0)
        avoid=(uses&original[:,None])==0
        legal=avoid&~pad
        ask=possible&legal.any(1)
        ix=torch.where(ask)[0]
        if len(ix):
            best=logits[ix].masked_fill(~legal[ix],-torch.inf).argmax(1)
            f=situation(g[ix],x[ix],ep[ix],y[ix,base[ix]])
            ender=y[ix,best,7]>0
            view=projection(self.initial.life,*f,ender)
            labels=estimate(view,self.state,self.voters)
            keep=labels[:,3]>=self.state["cut"]
            self.appointments.append(torch.cat((torch.stack((j[ix],t[ix],base[ix],best,ender,keep),1).float(),
                      labels,view,self.hist[u[ix]],y[ix,best,:16],y[ix,best,36:68]),1).cpu().numpy())
            ask[ix]=keep
            ix=ix[keep]
        if len(ix):
            alt=logits[ix].masked_fill(~legal[ix],-torch.inf).argmax(1)
            other[ix]=alt;z=j[ix];self.at[z]=t[ix]
            # The same prefix is inherited in both proposals. If a proposed
            # EndTurn is the disputed action, append the ending view to that
            # particular arm now. Carry its hidden state forward on approval.
            h=self.hist[u[ix]]
            self.pending[z]=h[:,None].expand(-1,2,-1);self.trigger[z]=True
            instant=y[ix,alt,7]>0
            if instant.any():
                _,last=observe(ix[instant],True)
                self.pending[z[instant],1]=last
            child=u[ix,None]+self.slots[None]
            self.hist[child]=self.pending[z[:,None],(((self.slots-1)%3)!=0).long()[None]]
            self.turn[child]=t[ix,None]
            self.mem[child*2+actor[ix,None]]=m[ix,None]
            self.mem[child*2+1-actor[ix,None]]=0
            self.queries.append(torch.stack((z,t[ix],base[ix],alt,instant.long()),1).int().cpu().numpy())
        close=main&~leaf&~ask&(y[rows,picked,7]>0)
        ix=torch.where(close)[0]
        if len(ix):
            settled,nxt=observe(ix,True);self.hist[u[ix]]=nxt
            quote=(q[ix,6]==3)&(slot[ix]>0)
            other[ix[quote]]=-2-(settled[quote]*1000000).round().long()
        self.trace.append(torch.stack((j[live],t[live],base[live],picked[live],other[live],resolution[live],protected[live]),1).int().cpu().numpy())
        return torch.stack((picked,other),1).int().cpu().numpy()
def run(c):
    torch.set_num_threads(1)
    grid=392 if c.test else 272
    if c.count%(2*grid) or c.count<2*grid:raise ValueError("full conditioned grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat
    ctrl=play^1
    owner=np.repeat(seat,2)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.full(len(owner),c.lines),
               np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),weights=sha(c.init),life=sha(c.life),hand=sha(c.hand),samples=c.samples,proposal=sha(Path(__file__).with_name("chance_arms.py")),
        solver=c.lines,begin=5,bank=bank.rules_hash,split="evaluation only" if c.test else "train",critic=sha(c.critic),allocator=sha(c.alloc),assignment=sha(root/"assignment.json"),
        guide=sha(guide),count=c.count,scope="G81 + R28 + same winner-only public tactical search in both arms/shadows; prior-coupled two-response acquisition; jointly priced duration 0/1/2 through release turn's actual end; normal shuffles"))
    mask=np.zeros(len(owner),bool);mask[play]=True
    starts=np.ones(len(owner),dtype=int)
    student=Survey(c,bank,tab,owner,mask,starts)
    verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1]
        known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        if phase=="eval" and not c.test:phase="collect"
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("COUPLED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
              student,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,turn_critic=True,critic_train=not c.test,turn_options=True,turn_settle=True)
    tape=np.concatenate(student.trace)
    panel=student.starts.cpu().numpy()
    asks=np.concatenate(student.queries) if student.queries else np.empty((0,5))
    started=panel[:,0]>=0
    changed=np.concatenate(student.visits) if student.visits else np.zeros((0,6),dtype=int)
    np.savez_compressed(root/"moves.npz",advice=changed,tape=tape,draw=panel,inquiry=asks,start=starts,events=np.concatenate(student.appointments))
    identical=(panel[play]==panel[ctrl]).all(1)
    raw=[json.loads(line) for line in (root/"arena/games.jsonl").open()]
    runs={r["id"]:r for r in raw}
    summaries=[runs[i]["ballot"]["reviews"] for i in range(len(owner))]
    hits=np.array([sum(a["accept"] for a in row) for row in summaries])
    listed=[a for row in summaries for a in row]
    missing=sum(a["coverage"]!=3 for a in listed)
    if hits[ctrl].any() or any(summaries[k] for k in ctrl):raise ValueError("control drift")
    if len(asks)!=len(listed):raise ValueError("missing review")
    cells=set()
    for i in ids:
        x=runs[play[i]];y=runs[ctrl[i]]
        if x["lseat"]!=seat[i] or y["lseat"]!=seat[i] or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first")):
            raise ValueError("nonmatching opening")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=2*grid:raise ValueError("missing orientation")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)&identical&started[play]&started[ctrl]
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    same=(hits[play]==0)
    price=(valid&same&(delta!=0))
    if price.any():print("UNCONTROLLED",int(price.sum()),flush=True)
    def stats(mask):
        use=mask&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
               control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
               control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
               losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    ci95=ci(delta[valid].tolist())
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(np.ones(len(seat),bool)),active_effect=stats(~same),
        unchanged_mismatch=int(price.sum()),score_gain=float(delta[valid].mean()),gain_ci95=ci95,
        edits=int(hits.sum()),touched=int((hits>0).sum()),offered=len(asks),extended=sum(v["duration"]==2 for v in listed),incomplete=int(missing),terminal=sum(a["terminal"] for a in listed),adopted=int(hits[play].sum()),aligned=int(identical.sum()),
        tactical=dict(active=int(((changed[:,1]==0)&mask[changed[:,0]]).sum()),control=int(((changed[:,1]==0)&~mask[changed[:,0]]).sum()),shadow=int((changed[:,1]>0).sum()),override=int(((changed[:,1]==0)&(changed[:,5]>0)).sum())),timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"timing",t["seconds"],s["offered"],s["adopted"],s["edits"],s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","life","hand","bank","critic","alloc"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","samples","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--lines",type=int,choices=range(1,33),required=True)
    p.add_argument("--test",action="store_true")
    run(p.parse_args())

