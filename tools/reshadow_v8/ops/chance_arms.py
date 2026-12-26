"""Prior-integrated opening choice using a known constructed multiset.
No shuffled sequence, hidden opponent card or realized redraw is consulted.
Replacement is WITHOUT the returned set; those cards rejoin only for the
turn-start draw. A common independent random panel is used for all options.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from wave import save,sha,load_v8_checkpoint,game_stream,inputs,direct,V8RuleBank,semantics,verify_rule_compatibility
from inventory_value import load_life
from initial_value import Hand
from opening_fit import visible

class Integrator:
    def __init__(self,c,bank,table):
        self.life=load_life(c.life,bank)
        h=torch.load(c.hand,map_location="cuda",weights_only=True)
        if h["kind"]!="natural-hand-set-v1" or h["source"]!=sha(Path(__file__).with_name("initial_value.py")) or h["life"]!=sha(c.life):
            raise ValueError("wrong opening weights")
        self.models=[]
        for net in h["models"]:
            f=Hand(h["width"]).cuda().eval();f.load_state_dict(net);self.models.append(f)
        z=np.fromfile(table,dtype=[("unused","<i4"),("meaning","<f4",(96,))],offset=8)
        self.public=torch.tensor(np.vstack((np.zeros((1,32),"f"),z["meaning"][:,:32])),device="cuda")
        self.panels={};self.samples=c.samples
    def panel(self,n,draw):
        if (n,draw) not in self.panels:
            # Fresh public prior quadrature independent of deals and policy.
            # Circularly balance each marginal starting position exactly.
            rng=np.random.default_rng(413801+97*n+draw)
            order=[];tail=[]
            for _ in range((self.samples+n-1)//n):
                a=rng.permutation(n);b=rng.permutation(n);shift=rng.permutation(n)
                for p in range(n):
                    order.append(np.roll(a,p));tail.append(np.roll(b,shift[p])[:draw])
            self.panels[n,draw]=(torch.tensor(np.stack(order),device="cuda"),
                                torch.tensor(np.stack(tail),device="cuda"))
        return self.panels[n,draw]
    def plans(self,x,options,pool,base):
        estimates=torch.zeros((len(x),16),device="cuda")
        agree=estimates.clone();conservative=estimates.clone()
        valid=(pool[:,0]>4)&(pool[:,2]>0)&(pool[:,2]<=3)
        for n,d in torch.unique(pool[valid][:,[0,2]].long(),dim=0).tolist():
            focus=torch.where((pool[:,0]==n)&(pool[:,2]==d))[0]
            for ids in focus.split(28):
                scores=self.integrate(x[ids],options[ids],pool[ids],n,d)
                pivot=scores.gather(2,base[ids][None,:,None,None].expand(len(self.models),-1,-1,scores.shape[3]))
                diff=scores-pivot
                estimates[ids]=scores.mean((0,3))
                agree[ids]=diff.mean(3).amin(0)
                conservative[ids]=diff.mean((0,3))-diff.mean(0).std(2)/np.sqrt(scores.shape[3])
        return estimates,agree,conservative,valid
    def integrate(self,x,options,pool,n,draw):
        u=len(x);device=x.device
        live,remove=visible(x.repeat_interleave(16,0),options.flatten(0,1))
        live=live.view(u,16,4,-1)[:,0];remove=remove.view(u,16,4)
        count=remove.sum(2).long()
        if (count==0).sum()!=u or (count==4).sum()!=u:raise ValueError("incomplete menu")
        initial=live[:,:,20:52]
        others=self.public[pool[:,4:4+2*n:2].long()]
        roles=self.life.reagent(torch.cat((initial,others),1))
        cost=torch.cat((live[:,:,6],pool[:,5:4+2*n:2]/10),1)
        feats=torch.cat((roles,cost[:,:,None]),2)
        pref,extra=self.panel(n,draw)
        L=len(pref)
        # Pack the four final mulligan cards directly. For each kept slot
        # retain the original; for each exchanged slot select the next
        # unseen item from the public independent permutation.
        order=(remove.cumsum(2).long()-1).clamp_min(0)
        candidates=pref[:,order].permute(1,2,0,3)+4
        ids=torch.where(remove[:,:,None,:]>0,candidates,torch.arange(4,device=device)[None,None,None])
        # First normal draw follows the reshuffle with returned items. There
        # are always n entries. Reuse only incoming indices >= count.
        rank=extra[None,None].expand(u,16,-1,-1)
        returned=remove.argsort(dim=2,descending=True,stable=True)
        which=returned[:,:,None,:].expand(-1,-1,L,-1).gather(3,rank.clamp_max(3))
        after=pref[torch.arange(L,device=device)[None,None,:,None],rank]+4
        # rank < count designates returned cards, not replacement draws.
        following=torch.where(rank<count[:,:,None,None],which,after)
        selected=torch.cat((ids,following),3)
        if (selected.sort(3).values.diff(dim=3)==0).any():raise ValueError("sampled a physical item twice")
        batch=torch.arange(u,device=device)[:,None,None,None]
        extent=torch.full((u,16,L,1),(4+draw)/5,device=device)
        first=pool[:,1,None,None,None].expand(-1,16,L,-1)
        scores=[]
        for net in self.models:
            cards=net.item(feats)[batch,selected]
            pooled=cards.sum(3);pair=(pooled.square()-cards.square().sum(3))*.5
            val=net.set(torch.cat((pooled/5,pair/10,first,extent),3)).sigmoid().mean(3)
            scores.append(val)
        return torch.stack(scores)

class Initial:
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
            choice=torch.where(arm==1,best,torch.where((arm==2)&(top>0),index,base[ix]))
            picked[ix]=torch.where(ok,choice,base[ix])
            self.started[k]=True
            self.log[k]=torch.stack((k,base[ix],best,index,picked[ix],ok.long(),arm),1)
        return picked.int().cpu().numpy()

def run(c):
    torch.set_num_threads(1);n=c.roots;b=3
    if n%544:raise ValueError("unbalanced grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+1371)
    ids=np.arange(n);seats=(rng.permutation(272)[ids%272]+ids//272)%2
    arms=np.arange(n*b)%b
    guide=root/"guide.bin"
    np.stack((np.repeat(seats,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seats.tolist()))
    agent=Initial(c,bank,tab,np.repeat(seats,b),arms)
    verify_rule_compatibility(bank,None,ckpt_meta=agent.meta)
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,actor=sha(c.init),budget=c.budget,
          engine=sha("bin/DeckSearch.dll"),code=sha(__file__),bank=bank.rules_hash,bridge=sha("wave.py"),
          programs=sha(root/"programs.json"),guide=sha(guide),scope="a0 actor, a1 mean over prior, a2 consensus robust; common tactics after",samples=c.samples,life=sha(c.life),hand=sha(c.hand)))
    def report(out,rows,done,requested,seconds,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=requested,
             steps=rows,workers=c.workers,games=done))
        print("OPENING",done,requested,rows,round(seconds,1),flush=True)
    result,stats=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",agent,report,
                                      branches=b,guide=guide,details=True,opening_chance=True)
    tape=agent.log.cpu().numpy().reshape(n,b,7)
    panel=agent.panel.cpu().numpy().reshape(n,b,16,3)
    done=agent.started.cpu().numpy().reshape(n,b)
    winner=result[:,1].reshape(n,b)
    score=np.where(winner==-2,.5,(winner==seats[:,None]).astype("f"))
    data=root/"choices.npz"
    np.savez_compressed(data,choices=tape,estimates=panel,known=winner!=-1,score=score,started=done,seat=seats)
    base=tape[:,:,1];actual=tape[:,:,4]
    same=(np.ptp(base,axis=1)==0)&(np.abs(panel-panel[:,0:1]).max((1,2,3))<.001)
    valid=done.all(1)&(winner!=-1).all(1)&same&(actual[:,0]==base[:,0])
    def compare(k):
        d=(score[:,k]-score[:,0])[valid]
        change=(actual[:,k]!=actual[:,0])[valid]
        boost=(panel[np.arange(n),k,actual[:,k],0]-panel[np.arange(n),k,actual[:,0],0])[valid]
        return dict(swaps=int(change.sum()),won=int((d>0).sum()),lost=int((d<0).sum()),net=float(d.sum()),
                    unexpected=int(((d!=0)&~change).sum()),predicted=float(boost.sum()))
    s=dict(games=n*b,complete=int(valid.sum()),unknown=int((winner==-1).sum()),timing=stats,
         started=int(done.sum()),same=int(same.sum()),integrated=int(tape[:,:,5].sum()),control_error=int((actual[:,0]!=base[:,0]).sum()),
         wins=(score[valid]==1).sum(0).tolist(),ties=(score[valid]==.5).sum(0).tolist(),mean=compare(1),robust=compare(2),
         trace=sha(root/"arena/games.jsonl"),choice=sha(data))
    save(root/"summary.json",s);print("SEALED",s,flush=True)
    report(c.out,stats["rows"],n*b,n*b,stats["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init","life","hand"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","roots","samples","budget","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

