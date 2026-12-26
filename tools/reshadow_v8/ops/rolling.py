"""Rolling proposals. Decide again after each real observation.
There is no first-opportunity lock or predetermined holding period.
The outcome of a procedure is the terminal result of each full game,
not the teacher's utility estimate or number of edited decisions.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,V8RuleBank,semantics,game_stream,inputs,direct,load_v8_checkpoint,verify_rule_compatibility
from producer import Producer,project_public
from whole_turn import confidence,load_finish,EVENT,SPAN
from horizon import Horizon,expectation


class Rolling:
    def __init__(self,c,bank,seat,arm,threshold):
        self.net,self.meta=load_v8_checkpoint(c.init,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=self.meta);self.net.eval()
        self.finish,branch=load_finish(c.finish,sha(c.init),bank.rules_hash)
        self.threshold=float(np.log(branch["calibration"]["threshold"]))
        origin=torch.load(c.producer,map_location="cuda",weights_only=True)
        future=torch.load(c.horizon,map_location="cuda",weights_only=True)
        if (origin["architecture"]!="producer-v1" or origin["reference"]!=sha(c.init)
           or origin["rules"]!=bank.rules_hash or future["method"]!="future-turn-hazard-v1" or
           future["reference"]!=sha(c.init) or future["bank"]!=bank.rules_hash):
            raise ValueError("controller mismatch")
        self.outcome=Horizon(future["width"]).cuda()
        self.outcome.load_state_dict(future["state"]);self.outcome.eval()
        self.create=Producer(origin["width"]).cuda()
        self.create.load_state_dict(origin["state"]);self.create.eval()
        self.scale=origin["stats"]["future_joint"]["observed"]
        self.floor=torch.tensor(threshold,device="cuda",dtype=torch.float)
        self.arm=torch.tensor(arm,device="cuda").long()
        n=len(seat);self.seat=torch.tensor(seat,device="cuda")
        self.mem=torch.zeros(2*n,self.net.cfg.d_model,device="cuda")
        self.recent=torch.zeros(n,SPAN,EVENT,device="cuda")
        self.last=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.tape=[];self.prices=[];self.rows=[]
        self.agreement=getattr(c,"agreement",False)
        self.board=None
        self.disputed=torch.ones(n,device="cuda",dtype=torch.bool)
        self.shared=[]
        self.first=torch.ones(n,device="cuda",dtype=torch.bool)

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
            reserve=self.arm[u,None]
            possible=(((reserve&1)>0)&origin)|(((reserve&2)>0)&retain)
            distinct=~pad[z]&possible
            distinct[r,ordinary]=False
            edge=value-value[r,ordinary,None]
            if self.agreement:
                # Forecast 1: public action to terminal hazard. Forecast 2:
                # sum the action's conditional terminal utility over predicted
                # inventory consequences. A disagreement buys abstention.
                # EndTurn was not in the second model's training support.
                total=(p*conditional.sigmoid()).sum(2)
                wide=(origin|retain)&~pad[z]&(act[:,:,7]<=0)&(act[r,ordinary,7,None]<=0)
                forecast_win=forecast.softmax(2)[:,:,4:]
                later=forecast_win[:,:,1:].sum(2)
                better_now=edge>self.floor[u,None]
                future=later>later[r,ordinary,None]
                confirms=total>total[r,ordinary,None]
                joint=better_now&wide
                valid_mode=((reserve==1)&future)|((reserve==2)&confirms)|((reserve==3)&future&confirms)
                # Different gates compare the same proposal, before observing
                # draw, opponent response or any subsequent state.
                top0=edge.masked_fill(~joint,-2).argmax(1)
                best=joint[r,top0]
                first=main&decisions&~release&best&self.disputed[u]
                loc=torch.nonzero(first,as_tuple=True)[0]
                if len(loc):
                    f=loc;self.disputed[u[f]]=False
                    one=ordinary[f];two=top0[f]
                    ids=torch.stack((u[f],turn[f],one,two,origin[f,two],retain[f,two],
                                     future[f,two],confirms[f,two]),1)
                    def view_at(action):
                        return torch.cat((act[f,action],forecast[f,action].softmax(-1),p[f,action],
                                          conditional[f,action].sigmoid(),logits[z[f],action,None]),1)
                    views=torch.cat((view[f],view_at(one),view_at(two),ctx[z[f]]),1)
                    self.shared.append((ids.cpu().numpy(),views.half().cpu().numpy()))
                distinct=torch.zeros_like(joint)
                distinct[r,top0]=best&valid_mode[r,top0]
            score=edge.masked_fill(~distinct,-2)
            other=score.argmax(1);top=score[r,other]
            can=main&decisions&~release
            edit=can&(top>self.floor[u])
            if self.board is not None:
                # Simultaneous payment and release decisions go through
                # a shared public menu, before committing the selected action.
                ticket,replace,changed=self.board(u,turn,can,ordinary,other,edit,held,masks,pad[z],act,
                                                 logits[z],view,forecast,value,p,conditional,ctx[z])
                orders[z]=ticket;other=replace;edit=changed
            out=torch.where(edit,other,ordinary)
            chosen=torch.nonzero(edit&self.first[u],as_tuple=True)[0]
            if len(chosen):
                h=chosen
                left=ordinary[h];right=other[h]
                def details(index):
                    return torch.cat((act[h,index],p[h,index],conditional[h,index].sigmoid(),
                                       forecast[h,index].softmax(1),logits[z[h],index,None]),1)
                feature=torch.cat((view[h],details(left),details(right),ctx[z[h]]),1)
                label=torch.stack((u[h],turn[h],left,right,q[z[h],3],self.arm[u[h]]),1)
                self.rows.append((label.cpu().numpy(),feature.half().cpu().numpy()))
                self.first[u[h]]=False
            answer[z]=out
            action=act[r,out];event=torch.cat((gs,action[:,:16],action[:,172:]),1)
            replay=torch.cat((past[:,1:],event[:,None]),1)
            self.recent[u]=torch.where(decisions[:,None,None],replay,past)
            self.last[u]=turn
            self.prices.append(torch.stack((value[r,ordinary],value[r,out],make[r,ordinary],make[r,out]),1
                                         ).half().cpu().numpy())
            self.tape.append(torch.stack((u,turn,q[z,3],base[z],ordinary,out,forced,pay,edit,main,
                   edit&origin[r,out],edit&retain[r,out],born,masks[r,ordinary],masks[r,out]),1).int().cpu().numpy())
        return torch.stack((answer,orders),1).int().cpu().numpy()

    def seal(self,path):
        rows=np.concatenate(self.tape)
        prices=np.concatenate(self.prices)
        if self.rows:q,x=[np.concatenate(l) for l in zip(*self.rows)]
        else:q,x=np.zeros((0,6),dtype="i"),np.zeros((0,674+self.net.cfg.d_model),dtype="f2")
        idx=q[:,0].argsort(kind="stable")
        if len(np.unique(q[:,0]))!=len(q) or not np.isfinite(x).all() or not np.isfinite(prices).all():
            raise ValueError("ambiguous history")
        if self.shared:
            d,h=[np.concatenate(l) for l in zip(*self.shared)]
            if len(np.unique(d[:,0]))!=len(d) or not np.isfinite(h).all():raise ValueError("bad shared proposal")
            order=d[:,0].argsort()
            np.savez_compressed(path/"shared.npz",metadata=d[order],features=h[order])
        np.savez_compressed(path/"rolling.npz",actions=rows,candidates=q[idx],state=x[idx],price=prices)
        return rows,q[idx],x[idx]


def run(c):
    torch.set_num_threads(1)
    n=c.roots;b=4
    if n%544 or not 0<=c.budget<=128:raise ValueError("full grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    idx=np.arange(n);rng=np.random.default_rng(c.seed+70672)
    seat=(rng.permutation(272)[idx%272]+idx//272)%2
    # Fixed before the start, independently of card identities and outcomes.
    # Each opening gets one price, identical across the three interventions.
    limits=np.asarray([.012,.035,.075,.14])
    if c.agreement:limits=np.asarray([.03])
    bids=limits[rng.permutation(n)%len(limits)]
    guide=root/"guide.bin"
    np.stack((np.repeat(seat,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),bids=bids.tolist(),prices=limits.tolist()))
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,budget=c.budget,
        reference=sha(c.init),producer=sha(c.producer),horizon=sha(c.horizon),finish=sha(c.finish),bank=bank.rules_hash,
        script=sha(__file__),bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),guide=sha(guide),
        programs=sha(root/"programs.json"),scope=("rolling alternative: normal/later/admission/both" if c.agreement else "rolling proposals: normal/create/retain/union; terminal score")))
    agent=Rolling(c,bank,np.repeat(seat,b),np.arange(n*b)%4,np.repeat(bids,b))
    def report(out,rows,done,total,t,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=total,workers=c.workers,
                                      unknown=int((out[:,1]==-1).sum()),games=done,steps=rows))
        print("ROLLING",phase,done,total,rows,round(t,2),flush=True)
    out,timing=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",
                agent,report,branches=b,guide=guide,details=True,reserve=True,basket=True,origin=True)
    tape,q,x=agent.seal(root)
    wins=out[:,1].reshape(n,b)
    valid=(wins!=-1).all(1)
    reward=np.where(wins==-2,0,np.where(wins==seat[:,None],1,-1)).astype("i1")
    edits=np.bincount(tape[:,0],weights=tape[:,8],minlength=n*b).reshape(n,b)
    if edits[:,0].any() or (not c.budget and tape[:,6].any()):raise ValueError("contaminated baseline")
    np.savez_compressed(root/"payoff.npz",valid=valid,reward=reward,seat=seat,edits=edits)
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
    if c.agreement:s["shared"]=sha(root/"shared.npz")
    save(root/"summary.json",s)
    print("SEALED",s["results"],flush=True);report(out,timing["rows"],n*b,n*b,timing["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank","horizon","finish","producer"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--roots",type=int,default=1632)
    p.add_argument("--budget",type=int,default=0);p.add_argument("--workers",type=int,default=14)
    p.add_argument("--lanes",type=int,default=256)
    p.add_argument("--agreement",action="store_true")
    run(p.parse_args())
