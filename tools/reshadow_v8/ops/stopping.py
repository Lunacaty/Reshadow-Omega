"""Priced stopping. Compare consuming a resource with ending a turn
only when the base policy itself would finish after removing the contested
resource from the menu. The counterfactual is a mask over public options;
it does not mutate the game or force a named strategy.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,V8RuleBank,semantics,game_stream,inputs,direct
from whole_turn import confidence
from rolling import Rolling
from producer import project_public
from horizon import expectation


class Stopping(Rolling):
    def __init__(self,c,bank,seat,arm,threshold,selector=None,lag=None,query=None):
        super().__init__(c,bank,seat,arm,threshold)
        self.selector=selector;self.query=query
        self.booked=torch.zeros_like(self.last)
        self.not_before=torch.zeros_like(self.last) if lag is None else torch.as_tensor(lag,device="cuda")

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        k=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:k],e,a,"cuda")
        gid=q[:,0].long();seat=q[:,1].long();t=q[:,4].long()
        key=2*gid+seat
        logits,m,ctx=direct(self.net,g,x,y,ep,pad,self.mem[key]);self.mem[key]=m
        logits=logits.masked_fill(pad,-torch.inf);base=logits.argmax(1)
        own=seat==self.seat[gid]
        helped=own&(q[:,5]>=0)&(q[:,7]==1)
        answer=torch.where(helped,q[:,5].long(),base)
        orders=torch.full_like(answer,-1)
        z=torch.nonzero(own,as_tuple=True)[0]
        if len(z):
            u=gid[z];turn=t[z];r=torch.arange(len(u),device=u.device)
            ext=slab[:,k:-2*a].view(len(g),e+a,24)[z.cpu()].to("cuda")
            obj=torch.cat((x[z],ext[:,:e]),2).half().float()
            act=torch.cat((y[z],ext[:,e:]),2).half().float()
            gs=g[z].half().float()
            links=slab[:,-2*a:].view(len(g),a,2)[z.cpu()].long().to("cuda")
            masks=links[:,:,0];signal=links[:,0,1]
            main=(signal>>20)>0;held=signal&1023;born=(signal>>10)&1023
            decisions=q[z,3]>1
            past=torch.where((self.last[u]==turn)[:,None,None],self.recent[u],0.)
            d,gate,rank=self.finish(gs,obj,act,ep[z],pad[z],base[z],past)
            pay=decisions&(confidence(d,gate)>self.threshold)
            normal=torch.where(pay,rank.argmax(1),base[z])
            forced=helped[z];ordinary=torch.where(forced,answer[z],normal)
            release=pay|forced
            view=project_public(gs,obj,ep[z])
            dist,conditional=self.create(view,act)
            p=dist.softmax(2)
            forecast,baseline,position=self.outcome(view,act)
            value=expectation(forecast)
            # End turn precludes a new object at a subsequent same-turn
            # main decision. Its formation probability is thus exactly 0.
            make=p[:,:,4].masked_fill(act[:,:,7]>0,0.)
            origin=(make>make[r,ordinary,None]+self.scale)
            retain=(masks[r,ordinary,None]>0)&((masks&masks[r,ordinary,None])==0)
            # Competing work: if this particular resource were unavailable,
            # would some other action still be preferred to ending the turn?
            touched=masks[r,ordinary]
            remain=((masks&touched[:,None])==0)&~pad[z]
            cutoff=logits[z].masked_fill(~remain,-torch.inf).argmax(1)
            ends=(act[:,:,7]>0)&~pad[z]
            other=ends.long().argmax(1)
            eligible=main&decisions&~release&(touched>0)&(act[r,ordinary,0]>0)&ends.any(1)
            # If holding A merely creates an opportunity to do other work,
            # it is NOT evidence for terminating the turn.
            takeover=eligible&(cutoff==other)
            gain=value[r,other]-value[r,ordinary]
            urge=takeover&(gain>self.floor[u])
            fresh=urge&self.first[u]&(turn>=self.not_before[u])
            h=torch.nonzero(fresh,as_tuple=True)[0]
            arm=self.arm[u].clone()
            if len(h):
                left=ordinary[h];right=other[h]
                def details(index):
                    return torch.cat((act[h,index],p[h,index],conditional[h,index].sigmoid(),
                                       forecast[h,index].softmax(1),logits[z[h],index,None]),1)
                f=torch.cat((view[h],details(left),details(right),ctx[z[h]]),1)
                if self.query is not None:
                    # A public estimate recruits a *shared* point of
                    # dispute, not the arm which is allowed to win.
                    allow=self.query(f)>0
                    fresh[h]=allow
                    h=h[allow];left=left[allow];right=right[allow];f=f[allow]
                if self.selector is not None:
                    arm[h]=self.selector(f)
                    accepted=arm[h]>0;fresh=fresh&(arm>0)
                    h=h[accepted];left=left[accepted];right=right[accepted];f=f[accepted]
                ids=torch.stack((u[h],turn[h],left,right,q[z[h],3],arm[h]),1)
                self.rows.append((ids.cpu().numpy(),f.half().cpu().numpy()))
            # 0 control; 1 exactly one pass; 2 ask again about that same
            # physical resource only; 3 allow all future supported passes.
            plan=torch.where(fresh,arm,self.booked[u])
            renew=(~self.first[u])&urge&((plan==3)|((plan==2)&((touched&held)>0)))
            edit=(fresh&(plan!=0))|renew
            orders[z]=torch.where(fresh&(plan==2),touched,-1)
            self.first[u]=self.first[u]&~fresh
            self.booked[u]=plan
            out=torch.where(edit,other,ordinary)
            answer[z]=out
            action=act[r,out];event=torch.cat((gs,action[:,:16],action[:,172:]),1)
            replay=torch.cat((past[:,1:],event[:,None]),1)
            self.recent[u]=torch.where(decisions[:,None,None],replay,past)
            self.last[u]=turn
            self.prices.append(torch.stack((value[r,ordinary],value[r,out],make[r,ordinary],make[r,out]),1
                                         ).half().cpu().numpy())
            self.tape.append(torch.stack((u,turn,q[z,3],base[z],ordinary,out,forced,pay,edit,main,
                   edit&origin[r,out],edit&retain[r,out],born,masks[r,ordinary],masks[r,out],
                   eligible,takeover,urge,fresh,renew,touched,held),1).int().cpu().numpy())
        return torch.stack((answer,orders),1).int().cpu().numpy()


def run(c):
    torch.set_num_threads(1)
    n=c.roots;b=3 if c.query else 4
    if n%544 or not 0<=c.budget<=128:raise ValueError("full grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    idx=np.arange(n);rng=np.random.default_rng(c.seed+70672)
    seat=(rng.permutation(272)[idx%272]+idx//272)%2
    # Fixed before the start, independently of card identities and outcomes.
    # Each opening gets one price, identical across the three interventions.
    limits=np.asarray([0.])
    bids=limits[rng.permutation(n)%len(limits)]
    # Split recruitment across different ordinary game ages without using
    # deck, outcome or challenge information.
    starts=np.zeros(n,dtype="i") if c.query else rng.integers(1,9,n)
    guide=root/"guide.bin"
    np.stack((np.repeat(seat,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),bids=bids.tolist(),prices=limits.tolist(),starts=starts.tolist()))
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,budget=c.budget,
        reference=sha(c.init),producer=sha(c.producer),horizon=sha(c.horizon),finish=sha(c.finish),bank=bank.rules_hash,
        script=sha(__file__),bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),guide=sha(guide),
        programs=sha(root/"programs.json"),query=sha(c.query) if c.query else None,
        scope="active priced challenge" if c.query else "priced stopping on value disagreement; one/same/all vs normal"))
    surface=None
    if c.query:
        from closefit import Close
        c.close=c.query
        surface=Close(c,bank,production=False)
        # Keep counterexamples around the fitted decision boundary.
        surface.penalty=0.
    agent=Stopping(c,bank,np.repeat(seat,b),np.arange(n*b)%b,np.repeat(bids,b),lag=np.repeat(starts,b),query=surface)
    def report(out,rows,done,total,t,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=total,workers=c.workers,
                                      unknown=int((out[:,1]==-1).sum()),games=done,steps=rows))
        print("STOPPING",phase,done,total,rows,round(t,2),flush=True)
    out,timing=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",
                agent,report,branches=b,guide=guide,details=True,reserve=True,basket=True,origin=True)
    tape,q,x=agent.seal(root)
    wins=out[:,1].reshape(n,b)
    valid=(wins!=-1).all(1)
    reward=np.where(wins==-2,0,np.where(wins==seat[:,None],1,-1)).astype("i1")
    edits=np.bincount(tape[:,0],weights=tape[:,8],minlength=n*b).reshape(n,b)
    if edits[:,0].any() or (not c.budget and tape[:,6].any()):raise ValueError("contaminated baseline")
    loc=np.full(n*b,-1,dtype="i");loc[q[:,0]]=np.arange(len(q))
    loc=loc.reshape(n,b);complete=loc.min(1)>=0
    ref=loc[complete]
    matches=(q[ref,1:5]==q[ref][:,:1,1:5]).all((1,2))
    matches&=np.isclose(x[ref],x[ref][:,:1],atol=.001,rtol=.001).all((1,2))
    paired=np.zeros(n,bool);paired[complete]=matches;paired&=valid
    np.savez_compressed(root/"payoff.npz",valid=valid,reward=reward,seat=seat,edits=edits,paired=paired,ref=loc[:,0])
    def report_for(which):
        sel=which&valid
        diff=reward[sel,1:]-reward[sel,:1]
        return dict(n=int(sel.sum()),active=(edits[sel]>0).sum(0).tolist(),edited=edits[sel].sum(0).tolist(),
                  wins=(reward[sel]==1).sum(0).tolist(),better=(diff>0).sum(0).tolist(),
                  worse=(diff<0).sum(0).tolist(),net=(diff.sum(0)*.5).tolist())
    s=dict(games=n*b,roots=n,usable=int(valid.sum()),unknown=int((wins==-1).sum()),
         results=report_for(np.ones(n,dtype=bool)),by_margin={str(k):report_for(bids==k) for k in limits},
         decisions=len(tape),finisher=int(tape[:,7].sum()),receipt=sha(root/"arena/games.jsonl"),
         rolling=sha(root/"rolling.npz"),payoff=sha(root/"payoff.npz"),seconds=timing["seconds"])
    s.update(matched=report_for(paired),intervals=[int(tape[:,k].sum()) for k in range(15,20)],
             first_observed=int(complete.sum()))
    save(root/"summary.json",s)
    print("SEALED",s["matched"],flush=True);report(out,timing["rows"],n*b,n*b,timing["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank","horizon","finish","producer"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--roots",type=int,default=1632)
    p.add_argument("--budget",type=int,default=0);p.add_argument("--workers",type=int,default=14)
    p.add_argument("--lanes",type=int,default=256)
    p.add_argument("--query",type=Path)
    run(p.parse_args())
