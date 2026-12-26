"""Factorial, interruptible reservations on actual self-play.

Given one preferred action A and a currently usable partner B selected by
the joint-use model, independently test no reservation, only A, only B and
both. Re-evaluate the household at every new decision from visible objects.
A whole-turn payoff executor or terminal witness can dissolve a commitment.
The wins are computed by the physical game, not by the proposal network.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import (save,sha,V8RuleBank,semantics,game_stream,inputs,direct,
                  load_v8_checkpoint,verify_rule_compatibility)
from joint_use import JointUse,SLOTS
from whole_turn import load_finish,confidence,SPAN,EVENT


def public_hand(g,x,y,ep,pad,masks,bits):
    hand=(x[:,:,0]>0)&(x[:,:,1]>0)&~ep
    own=(x[:,:,0]>0)&(x[:,:,2]>0)&~ep;enemy=(x[:,:,0]<0)&(x[:,:,2]>0)&~ep
    # Compact current own-hand positions are refreshed at every step.
    index=(hand.long().cumsum(1)-1).clamp(0,SLOTS-1)
    compact=torch.zeros(len(x),SLOTS,76,device=x.device)
    compact.scatter_add_(1,index[:,:,None].expand(-1,-1,76),x*hand[:,:,None])
    available=(((masks[:,:,None]&bits[None,None])>0)&(y[:,:,0:1]>0)&~pad[:,:,None]).any(1)
    present=compact[:,:,0]>0
    context=torch.cat((g,torch.bmm(torch.stack((own,enemy),1).float(),x).flatten(1)),1)
    return torch.cat((compact,available[:,:,None].float()),2),context,present&available


class Baskets:
    def __init__(self,c,bank,seat,bids,selector=None,lag=None):
        self.args=c;self.selector=selector
        self.net,self.meta=load_v8_checkpoint(c.init,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=self.meta);self.net.eval()
        self.finish,branch=load_finish(c.finish,sha(c.init),bank.rules_hash)
        self.threshold=float(np.log(branch["calibration"]["threshold"]))
        prior=torch.load(c.pairs,map_location="cuda",weights_only=True)
        if (prior["architecture"]!="joint-use-v1" or prior["reference"]!=sha(c.init)
                or prior["rules"]!=bank.rules_hash):raise ValueError("wrong joint-use pretraining")
        self.plan=JointUse(prior["width"]).cuda()
        self.plan.load_state_dict(prior["state"]);self.plan.eval()
        self.lag=None if lag is None else torch.tensor(lag,device="cuda")
        self.bits=2**torch.arange(SLOTS,device="cuda")
        self.members=self.bits[self.plan.links].sum(0)
        n=len(seat);self.seat=torch.tensor(seat,device="cuda")
        self.bids=torch.tensor(bids,device="cuda",dtype=torch.float)
        self.mem=torch.zeros(2*n,self.net.cfg.d_model,device="cuda")
        self.recent=torch.zeros(n,SPAN,EVENT,device="cuda")
        self.last=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.opened=torch.full_like(self.last,-1)
        self.tape=[];self.examples=[]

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
        z=torch.nonzero(own&(q[:,3]>1),as_tuple=True)[0]
        if len(z):
            u=gid[z];turn=t[z];old=self.opened[u];r=torch.arange(len(u),device=u.device)
            ext=slab[:,k:-2*a].view(len(g),e+a,24)[z.cpu()].to("cuda")
            obj=torch.cat((x[z],ext[:,:e]),2).half().float()
            act=torch.cat((y[z],ext[:,e:]),2).half().float()
            gs=g[z].half().float()
            links=slab[:,-2*a:].view(len(g),a,2)[z.cpu()].long().to("cuda")
            masks=links[:,:,0];held=links[:,0,1]
            past=torch.where((self.last[u]==turn)[:,None,None],self.recent[u],0.)
            d,gate,rank=self.finish(gs,obj,act,ep[z],pad[z],base[z],past)
            pay=confidence(d,gate)>self.threshold
            normal=torch.where(pay,rank.argmax(1),base[z])
            forced=helped[z];ordinary=torch.where(forced,answer[z],normal)
            main=~(act[:,:,0]<0).any(1)
            hand,scene,live=public_hand(gs,obj,act,ep[z],pad[z],masks,self.bits)
            marginal,joint,value=self.plan(hand,scene)
            marginal=marginal.softmax(2);joint=joint.softmax(2);value=value.sigmoid()
            i,j=self.plan.links
            later=joint[:,:,2:].sum(2)
            # A positive interaction is defined relative to the separately
            # forecast member usage. Observed prevalence alone is not enough.
            independent=(marginal[:,i,2:]*marginal[:,j,2:]).sum(2)
            support=(joint[:,:,2:]*value[:,:,2:]).sum(2)
            rank=support/(.002+independent).sqrt()
            first=masks[r,base[z]]
            involving=(first[:,None]&self.members[None])>0
            pair=live[:,i]&live[:,j]&involving
            choice=rank.masked_fill(~pair,-1).argmax(1)
            second=self.members[choice]^first
            exposure=first|second
            open_menu=pair.any(1)&main&(act[r,base[z],0]>0)&(first>0)&((first&(first-1))==0)
            release=pay|forced
            eligible=(old<0)&open_menu&~release
            ratio=later[r,choice]/(later[r,choice]+joint[r,choice,1]+.0001)
            # Fixed training bids drawn before any physical observation.
            # At inference the matched terminal utility selector decides.
            arm=u%4
            offer=eligible&(ratio>self.bids[u])
            if self.lag is not None:offer&=turn>=self.lag[u]
            chosen=torch.nonzero(offer,as_tuple=True)[0]
            if len(chosen):
                h=chosen
                member_a=(self.bits[None]==first[h,None]).long().argmax(1)
                member_b=(self.bits[None]==second[h,None]).long().argmax(1)
                p=choice[h]
                f=torch.cat((scene[h],hand[h,member_a],hand[h,member_b],
                    marginal[h,member_a],marginal[h,member_b],joint[h,p],value[h,p],ctx[z[h]]),1)
                if self.selector is not None:
                    arm=arm.clone();arm[h]=self.selector(f)
                    # Price another proposal later after a rejected bid;
                    # only a live intervention uses up the portfolio.
                    accepted=arm[h]>0
                    offer=offer&(arm>0)
                    h=h[accepted];f=f[accepted]
                label=torch.stack((u[h],turn[h],first[h],second[h],base[z[h]],arm[h]),1)
                self.examples.append((label.cpu().numpy(),f.half().cpu().numpy()))
            begin=torch.where(arm==1,first,torch.where(arm==2,second,torch.where(arm==3,exposure,0)))
            # A joint plan can be closed as soon as current predicted use
            # dominates future use. If only one member remains, reconsider
            # that member separately. The execution model also has veto.
            hot=(held[:,None]&self.bits[None])>0
            together=self.members[None]==held[:,None]
            keep_pair=(together&(support>joint[:,:,1]*value[:,:,1])).any(1)
            keep_one=(hot&(marginal[:,:,2:].sum(2)>marginal[:,:,1])).any(1)
            still=torch.where(together.any(1),keep_pair,keep_one)
            close=(held>0)&main&(release|((turn>old)&~still))
            current=torch.where(offer,begin,torch.where(close,0,held))
            frozen=(masks&current[:,None])>0
            allowed=~frozen&~pad[z]
            change=main&~release&frozen[r,ordinary]&allowed.any(1)
            fallback=logits[z].masked_fill(~allowed,-torch.inf).argmax(1)
            out=torch.where(change,fallback,ordinary)
            answer[z]=out
            orders[z]=torch.where(offer,begin,torch.where(close,0,-1))
            self.opened[u]=torch.where(offer,turn,old)
            action=act[r,out];event=torch.cat((gs,action[:,:16],action[:,172:]),1)
            self.recent[u]=torch.cat((past[:,1:],event[:,None]),1);self.last[u]=turn
            self.tape.append(torch.stack((u,turn,q[z,3],base[z],ordinary,out,forced,pay,offer,
                                          current,held,close,change),1).int().cpu().numpy())
        return torch.stack((answer,orders),1).int().cpu().numpy()

    def seal(self,path):
        rows=np.concatenate(self.tape)
        if self.examples:q,x=[np.concatenate(l) for l in zip(*self.examples)]
        else:q,x=np.zeros((0,6),dtype="i"),np.zeros((0,342+self.net.cfg.d_model),dtype="f2")
        idx=q[:,0].argsort(kind="stable")
        if len(np.unique(q[:,0]))!=len(q) or not np.isfinite(x).all():raise ValueError("ambiguous history")
        np.savez_compressed(path/"pairs.npz",actions=rows,candidates=q[idx],state=x[idx])
        return rows,q[idx],x[idx]


def curriculum(root,n,rng):
    # Estimate the coverage of the first-bid process. No battle result or
    # object identity is read. Target underexposed decision ages that were
    # actually reachable on the previous natural reference trajectories.
    m=json.loads((root/"protocol.json").read_text())
    s=json.loads((root/"summary.json").read_text())
    if m["split"]!="train" or m["branches"]!=4 or sha(root/"pairs.npz")!=s["pairs"]:
        raise ValueError("a training-only source of exposure counts is required")
    with np.load(root/"pairs.npz",allow_pickle=False) as z:
        h=z["actions"][:,:2];q=z["candidates"][:,:2]
    end=np.zeros(m["roots"],dtype="i")
    h=h[h[:,0]%4==0]
    np.maximum.at(end,h[:,0]//4,h[:,1])
    q=q[q[:,0]%4==0,1]
    ages=np.arange(1,end.max()+1)
    live=(end[:,None]>=ages[None]).sum(0)
    seen=(q[:,None]==ages[None]).sum(0)
    keep=live>=m["roots"]*.18
    # Availability-adjusted inverse frequency, smoothed to avoid selecting
    # empty tail cells. All 14 constructions share one distribution.
    weight=(live/(seen+5))**.5*keep
    prob=weight/weight.sum()
    schedule=rng.choice(ages,n,p=prob)
    return schedule,dict(ages=ages.tolist(),available=live.tolist(),exposures=seen.tolist(),
                         probability=prob.tolist(),archive=s["pairs"])


def run(c):
    torch.set_num_threads(1)
    n=c.roots;b=4
    if n%544 or not 0<=c.budget<=128:raise ValueError("full grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    idx=np.arange(n);rng=np.random.default_rng(c.seed+70672)
    seat=(rng.permutation(272)[idx%272]+idx//272)%2
    bids=rng.uniform(0,1,n)**2
    lag=None;distribution=None
    if c.coverage:
        lag,distribution=curriculum(c.coverage,n,rng)
        # This is an exploratory intervention, not a deployment threshold.
        # Compare the available pair regardless of predicted duration.
        bids.fill(-1.)
    guide=root/"guide.bin"
    np.stack((np.repeat(seat,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),bids=bids.tolist(),lag=None if lag is None else lag.tolist(),timing=distribution))
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,budget=c.budget,
        reference=sha(c.init),prior=sha(c.pairs),finish=sha(c.finish),bank=bank.rules_hash,
        script=sha(__file__),bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),
        scope="joint-use proposal + factorial actual control/no A/no B/neither; dynamic release; no other rewards"))
    agent=Baskets(c,bank,np.repeat(seat,b),np.repeat(bids,b),lag=None if lag is None else np.repeat(lag,b))
    def report(out,rows,done,total,t,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=total,workers=c.workers,
                                      unknown=int((out[:,1]==-1).sum()),games=done,steps=rows))
        print("BASKETS",phase,done,total,rows,round(t,2),flush=True)
    out,timing=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",
                agent,report,branches=b,guide=guide,details=True,reserve=True,basket=True)
    tape,q,x=agent.seal(root);key=q[:,0]
    at=np.full(n*b,-1,dtype="i");at[key]=np.arange(len(key));at=at.reshape(n,b)
    complete=at.min(1)>=0;ref=at[complete]
    eligible=np.zeros(n,bool)
    same=(q[ref,1:5]==q[ref][:,:1,1:5]).all((1,2))
    same&=np.isclose(x[ref],x[ref][:,:1],atol=.001,rtol=.001).all((1,2))
    eligible[complete]=same
    wins=out[:,1].reshape(n,b)
    valid=(wins!=-1).all(1)&eligible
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
         pairs=sha(root/"pairs.npz"),payoff=sha(root/"payoff.npz"),seconds=timing["seconds"])
    save(root/"summary.json",s)
    print("SEALED",s,flush=True);report(out,timing["rows"],n*b,n*b,timing["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank","pairs","finish"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--roots",type=int,default=1632)
    p.add_argument("--coverage",type=Path)
    p.add_argument("--budget",type=int,default=0);p.add_argument("--workers",type=int,default=14)
    p.add_argument("--lanes",type=int,default=256)
    run(p.parse_args())

