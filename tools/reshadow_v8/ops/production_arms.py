"""Two-stage intervention: do we win by creating an option, exercising it later, or both?
No object classes or deck identities are used. Four sleeves face the same
physical opening. Producer actions are selected before they reveal a card.
Retention, if assigned, is anchored to something actually seen next.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,V8RuleBank,semantics,game_stream,inputs,direct
from basket_arms import Baskets,public_hand
from producer import Producer,project_public
from whole_turn import confidence


class Production(Baskets):
    def __init__(self,c,bank,seat,bids,lag,selector=None):
        super().__init__(c,bank,seat,bids,selector,lag)
        self.awaiting=torch.zeros_like(self.last,dtype=torch.bool)
        self.design=torch.zeros_like(self.last)
        prior=torch.load(c.producer,map_location="cuda",weights_only=True)
        if prior["architecture"]!="producer-v1" or prior["reference"]!=sha(c.init) or prior["rules"]!=bank.rules_hash:
            raise ValueError("incompatible upstream generator")
        self.create=Producer(prior["width"]).cuda()
        self.create.load_state_dict(prior["state"]);self.create.eval()
        self.scale=prior["stats"]["future_joint"]["observed"]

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
            u=gid[z];turn=t[z];old=self.opened[u];r=torch.arange(len(u),device=u.device)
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
            # Proposal uses the current observed inventory, public board
            # and visible action semantics, without running the engine.
            view=project_public(gs,obj,ep[z])
            dist,conditional=self.create(view,act)
            p=dist.softmax(2);conditional=conditional.sigmoid()
            alternatives=~pad[z]&(act[:,:,7]<=0)
            alternatives[r,ordinary]=False
            benefit=p[:,:,4]
            score=benefit.masked_fill(~alternatives,-1)
            other=score.argmax(1)
            margin=score[r,other]-benefit[r,ordinary]
            offer=main&decisions&(old<0)&~release&(turn>=self.lag[u])&(margin>self.scale*self.bids[u])
            arm=u%4
            chosen=torch.nonzero(offer,as_tuple=True)[0]
            if len(chosen):
                h=chosen
                left=ordinary[h];right=other[h]
                def details(index):
                    return torch.cat((act[h,index],p[h,index],conditional[h,index],
                                      logits[z[h],index,None]),1)
                f=torch.cat((view[h],details(left),details(right),ctx[z[h]]),1)
                if self.selector is not None:
                    arm=arm.clone();arm[h]=self.selector(f)
                    use=arm[h]>0;offer=offer&(arm>0)
                    left=left[use];right=right[use];h=h[use];f=f[use]
                label=torch.stack((u[h],turn[h],left,right,q[z[h],3],arm[h]),1)
                self.examples.append((label.cpu().numpy(),f.half().cpu().numpy()))

            # The second decision can only see a real inventory delta
            # after the first. A prompt may intervene. A later turn's
            # ordinary draw is never treated as an effect of this action.
            consume=main&self.awaiting[u]
            arrival=consume&(turn==old)&(born>0)
            plan=torch.where(offer,arm,self.design[u])
            self.design[u]=plan
            self.awaiting[u]=(self.awaiting[u]&~consume)|offer
            hand,scene,_=public_hand(gs,obj,act,ep[z],pad[z],masks,self.bits)
            live=hand[:,:,0]>0
            marginal,joint,value=self.plan(hand,scene)
            marginal=marginal.softmax(2);joint=joint.softmax(2);value=value.sigmoid()
            i,j=self.plan.links
            matching=live[:,i]&live[:,j]&((born[:,None]&self.members[None])!=0)
            support=(joint[:,:,2:]*value[:,:,2:]).sum(2)
            best=support.masked_fill(~matching,-1).argmax(1)
            fresh=self.members[best]
            # Keep a singleton if a partner has not appeared yet.
            anchored=torch.where(matching.any(1),fresh,born&(-born))
            reserve=arrival&((plan&2)!=0)&~release
            hot=(held[:,None]&self.bits[None])>0
            together=self.members[None]==held[:,None]
            keep_pair=(together&(support>joint[:,:,1]*value[:,:,1])).any(1)
            keep_one=(hot&(marginal[:,:,2:].sum(2)>marginal[:,:,1])).any(1)
            still=torch.where(together.any(1),keep_pair,keep_one)
            close=(held>0)&main&(release|((turn>old)&~still))
            current=torch.where(reserve,anchored,torch.where(close,0,held))
            frozen=(masks&current[:,None])>0
            allowed=~frozen&~pad[z]
            change=main&~release&frozen[r,ordinary]&allowed.any(1)
            fallback=logits[z].masked_fill(~allowed,-torch.inf).argmax(1)
            switch=offer&((plan&1)!=0)
            out=torch.where(switch,other,torch.where(change,fallback,ordinary))
            answer[z]=out
            orders[z]=torch.where(reserve,anchored,torch.where(close,0,-1))
            self.opened[u]=torch.where(offer,turn,old)
            action=act[r,out];event=torch.cat((gs,action[:,:16],action[:,172:]),1)
            replay=torch.cat((past[:,1:],event[:,None]),1)
            self.recent[u]=torch.where(decisions[:,None,None],replay,past)
            self.last[u]=turn
            self.tape.append(torch.stack((u,turn,q[z,3],base[z],ordinary,out,forced,pay,offer,
                                          current,held,close,change,consume,arrival,reserve,born,switch,
                                          main,masks[r,out]),1).int().cpu().numpy())
        return torch.stack((answer,orders),1).int().cpu().numpy()

    def seal(self,path):
        rows=np.concatenate(self.tape)
        if self.examples:q,x=[np.concatenate(l) for l in zip(*self.examples)]
        else:q,x=np.zeros((0,6),dtype="i"),np.zeros((0,658+self.net.cfg.d_model),dtype="f2")
        idx=q[:,0].argsort(kind="stable")
        if len(np.unique(q[:,0]))!=len(q) or not np.isfinite(x).all():raise ValueError("ambiguous history")
        np.savez_compressed(path/"origins.npz",actions=rows,candidates=q[idx],state=x[idx])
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
    bids=rng.uniform(0,2,n)
    lag=rng.integers(1,7,n)
    guide=root/"guide.bin"
    np.stack((np.repeat(seat,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),bids=bids.tolist(),lag=lag.tolist()))
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,budget=c.budget,
        reference=sha(c.init),producer=sha(c.producer),prior=sha(c.pairs),finish=sha(c.finish),bank=bank.rules_hash,
        script=sha(__file__),bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),
        scope="factorial control/upstream option/observed arrival retention/both; dynamic release"))
    agent=Production(c,bank,np.repeat(seat,b),np.repeat(bids,b),np.repeat(lag,b))
    def report(out,rows,done,total,t,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=total,workers=c.workers,
                                      unknown=int((out[:,1]==-1).sum()),games=done,steps=rows))
        print("ORIGINS",phase,done,total,rows,round(t,2),flush=True)
    out,timing=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",
                agent,report,branches=b,guide=guide,details=True,reserve=True,basket=True,origin=True)
    tape,q,x=agent.seal(root);key=q[:,0]
    at=np.full(n*b,-1,dtype="i");at[key]=np.arange(len(key));at=at.reshape(n,b)
    complete=at.min(1)>=0;ref=at[complete]
    eligible=np.zeros(n,bool)
    same=(q[ref,1:5]==q[ref][:,:1,1:5]).all((1,2))
    same&=np.isclose(x[ref],x[ref][:,:1],atol=.001,rtol=.001).all((1,2))
    eligible[complete]=same
    wins=out[:,1].reshape(n,b)
    created=np.bincount(tape[:,0],weights=tape[:,14],minlength=n*b).reshape(n,b)
    consistent=(created[:,0]==created[:,2])&(created[:,1]==created[:,3])
    valid=(wins!=-1).all(1)&eligible&consistent
    reward=np.where(wins==-2,0,np.where(wins==seat[:,None],1,-1)).astype("i1")
    z=reward[valid];effect=(z[:,1:]-z[:,:1]).astype(float)/2
    unique=((z[:,3,None]>z[:,:3]).all(1))
    negative=((z[:,3,None]<z[:,:3]).all(1))
    np.savez_compressed(root/"payoff.npz",valid=valid,ref=at[:,0],reward=reward,seat=seat,eligible=eligible)
    s=dict(games=n*b,roots=n,usable=int(valid.sum()),complete=int(complete.sum()),unknown=int((wins==-1).sum()),
         offer=int((at.max(1)>=0).sum()),joint_only_up=int(unique.sum()),joint_only_down=int(negative.sum()),
         nonadditive=int(((effect[:,0]+effect[:,1])!=effect[:,2]).sum()),
         better=(effect>0).sum(0).tolist(),worse=(effect<0).sum(0).tolist(),
         wins=((wins!=-1)&(reward==1)).sum(0).tolist(),decisions=len(tape),switches=int(tape[:,12].sum()),
         closures=int(tape[:,11].sum()),finisher=int(tape[:,7].sum()),receipt=sha(root/"arena/games.jsonl"),
         origins=sha(root/"origins.npz"),payoff=sha(root/"payoff.npz"),seconds=timing["seconds"])
    for name,col in [("arrivals",14),("pins",15),("redirects",12),("producer_changes",17)]:
        seen=np.bincount(tape[:,0],weights=tape[:,col],minlength=n*b).reshape(n,b)
        s[name]=((seen>0)&valid[:,None]).sum(0).tolist()
    s["inconsistent_prior_arrivals"]=int((eligible&~consistent).sum())
    save(root/"summary.json",s)
    print("SEALED",s,flush=True);report(out,timing["rows"],n*b,n*b,timing["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank","pairs","finish","producer"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--roots",type=int,default=1632)
    p.add_argument("--budget",type=int,default=0);p.add_argument("--workers",type=int,default=14)
    p.add_argument("--lanes",type=int,default=256)
    run(p.parse_args())

