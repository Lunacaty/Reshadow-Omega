"""Partition every visible hand into stochastic exchangeable families.

Every public entity has a counterfactual where it is carried, even if
no existing actor would normally consider holding it. The time window and
the random partition are sampled before seeing cards. Only real engine
outcomes, including all failures, are admissible policy feedback.
"""
from pathlib import Path
import json,argparse
import numpy as np
import torch
from wave import sha,save,game_stream,direct,inputs,V8RuleBank,load_v8_checkpoint,verify_rule_compatibility,semantics


class Coverage:
    def __init__(self,c,bank,seats,begin,end,axis):
        self.agent,meta=load_v8_checkpoint(c.init,"cuda")
        self.actor,source=load_v8_checkpoint(c.actor,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=meta)
        verify_rule_compatibility(bank,None,ckpt_meta=source)
        if source["mentor_base"]!=sha(c.init):raise ValueError("parent")
        if any(not torch.equal(v,self.actor.state_encoder.state_dict()[k])
                for k,v in self.agent.state_encoder.state_dict().items()):raise ValueError("recurrent encoder")
        self.actor.eval();self.agent.eval()
        self.seat=torch.as_tensor(seats,device="cuda").long()
        n=len(seats);d=self.agent.cfg.d_model
        self.memory=torch.zeros((n*2,d),device="cuda")
        self.due=torch.as_tensor(end,device="cuda")
        self.mark=torch.as_tensor(begin,device="cuda")
        self.axis=torch.as_tensor(axis,device="cuda").long()
        self.opening=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.chunks=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j,seat,turn=q[:,0].long(),q[:,1].long(),q[:,4].long()
        key=2*j+seat
        before,h,ctx=direct(self.agent,g,x,y,ep,pad,self.memory[key])
        self.memory[key]=h
        own=self.seat[j]==seat
        base=before.masked_fill(pad,-torch.inf).argmax(1)
        start=own&(turn==0)&(self.opening[j]<0)
        self.opening[j[start]]=base[start]
        many=own&(turn>0)&(q[:,3]>1)
        ix=torch.where(many)[0]
        scores=before.clone()
        if len(ix):
            alt,_=self.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                              global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            scores[ix]=alt.to(scores.dtype)
            base[ix]=alt.masked_fill(pad[ix],-torch.inf).argmax(1)
        choice=base.clone()
        # Every group has four unaided and four equally assisted policies.
        # arm bits are an exogenous treatment assignment, not model input.
        arm=j%8
        tactical=own&(q[:,7]==1)&(q[:,5]>=0)
        if (tactical&(arm<4)).any():raise ValueError("unexpected assistance")
        choice[tactical]=q[tactical,5].long()
        command=torch.full_like(base,-1)
        tags=slab[:,end+24*(e+a):].to("cuda").view(len(j),a,2).long()
        uses=tags[:,:,0]
        hand=tags[:,0,1]
        saved=hand&1023
        recent=(hand>>10)&1023
        extra=slab[:,end:end+24*(e+a)].to("cuda").view(len(j),e+a,24)
        real=many&(y[:,0,0]>=0)&~tactical
        idx=torch.where(real)[0]
        initiated=torch.zeros_like(base)
        store=torch.zeros_like(base)
        hold=torch.zeros_like(base)
        exercise=torch.zeros_like(base)
        gap=torch.zeros_like(g[:,0])
        if len(idx):
            iid=j[idx];t=turn[idx]
            active=(t>=self.mark[iid])&(t<self.due[iid])
            occupied=(x[idx,:,0]>0)&(x[idx,:,1]>0)&~ep[idx]
            # An exchangeable assignment across all visible functional
            # signatures, including ones not consumed by the current policy.
            # The base has no family. Every other arm leases one of three.
            slot=(occupied.long().cumsum(1)-1).clamp(0,9)
            public=torch.cat((x[idx,:,6:17],extra[idx,:e]),2)
            quant=(public*100).round().long()
            bucket=((quant*self.axis[iid//8,None,:-1]).sum(2)
                      + self.axis[iid//8,-1,None])%1009%3
            assignment=(arm[idx]%4-1)
            wanted=(bucket==assignment[:,None])&occupied
            candidate=(torch.bitwise_left_shift(torch.ones_like(slot),slot)*wanted).sum(1)
            package=(candidate|saved[idx])*active.long()
            command[idx]=package
            store[idx]=package
            row=torch.arange(len(idx),device=j.device)
            action=base[idx]
            compatible=((uses[idx]&package[:,None])==0)&~pad[idx]
            blocked=((uses[idx,action]&package)>0)&compatible.any(1)
            substitute=scores[idx].masked_fill(~compatible,-torch.inf).argmax(1)
            choice[idx]=torch.where(blocked,substitute,action)
            hold[idx]=blocked.long()
            # Keep observing the same public lease through the whole expiry turn.
            release=(t==self.due[iid])
            command[idx]=torch.where(release,saved[idx],package)
            exercise[idx]=(release&((uses[idx,action]&saved[idx])!=0)).long()
            initiated[idx]=((package>0)&(saved[idx]==0)).long()
            gap[idx]=wanted.sum(1).float()
        if len(ix):
            slots=j[ix]
            keep=~pad[ix];visible=~ep[ix]
            header=torch.stack((slots,turn[ix],visible.sum(1),keep.sum(1),base[ix],choice[ix],
                    (q[ix,7]==1).long(),initiated[ix],self.mark[slots],self.due[slots],
                    hold[ix],exercise[ix],saved[ix],store[ix],recent[ix]),1)
            host=lambda z:z.half().cpu().numpy()
            self.chunks.append((header.int().cpu().numpy(),host(g[ix]),host(ctx[ix]),
               host(x[ix][visible]),host(y[ix][keep]),host(scores[ix][keep]),host(extra[ix,e:][keep]),
               host(extra[ix,:e][visible]),uses[ix][keep].int().cpu().numpy(),host(gap[ix])))
        return torch.stack((choice,command),1).int().cpu().numpy()

    def seal(self,root):
        h,g,ctx,x,y,p,ye,xe,u,gap=map(np.concatenate,zip(*self.chunks));self.chunks.clear()
        if not all(np.isfinite(z).all() for z in (g,ctx,x,y,p,xe,ye,gap)):raise ValueError("nonfinite")
        if h[:,2].sum()!=len(x) or h[:,3].sum()!=len(y) or np.any(h[:,5]>=h[:,3]):raise ValueError("bad offsets")
        keys=h[:,0]
        if ((h[:,6]>0)&(keys%8<4)).any() or ((h[:,10]>0)&(keys%4==0)).any():
            raise ValueError("controller switched arm")
        mark=h[:,4]!=h[:,5]
        if not np.all(mark<=((h[:,6:8].sum(1)+h[:,10]+h[:,11])>0)):raise ValueError("unattributed edit")
        path=root/"public.npz"
        np.savez_compressed(path,h=h,g=g,a=ctx,x=x,y=y,p=p,ye=ye,xe=xe,uses=u,size=gap)
        return dict(file=sha(path),rows=len(h),menus=len(y),starts=int(h[:,7].sum()),held=int(h[:,10].sum()),
                 expiry=int(h[:,11].sum()),settled=int(h[:,6].sum()),
                 held_episodes=len(np.unique(keys[h[:,10]>0])),expiry_episodes=len(np.unique(keys[h[:,11]>0])),
                 actual_both=len(set(keys[h[:,10]>0])&set(keys[h[:,11]>0])))

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    if c.count%544 or c.count<544:raise ValueError("incomplete roster grid")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+18911)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*8
    seats=np.repeat(seat,8);arm=np.arange(n)%8
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.where(arm>=4,c.lines,0),np.full(n,255)),1).astype("u1").tofile(guide)
    begin=rng.integers(2,8,len(ids))
    end=begin+rng.integers(1,4,len(ids))
    axis=rng.integers(0,1009,(len(ids),36))
    save(c.out/"programs.json",dict(seat=seat.tolist(),begin=begin.tolist(),end=end.tolist(),axis=axis.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=8,roots=c.count,actor=sha(c.actor),
        init=sha(c.init),hands="G81",lines=c.lines,schema="inventory-coverage-1",bank=bank.rules_hash,
        bridge=sha("wave.py"),code=sha(__file__),engine=sha("bin/DeckSearch.dll"),guide=sha(guide),
        programs=sha(c.out/"programs.json"),factors=["family0","family1","family2","tactical"]))
    learner=Coverage(c,bank,seats,np.repeat(begin,8),np.repeat(end,8),axis)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=3,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("COVERAGE",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=8,details=True,reserve=True,basket=True,origin=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,8)
    winner=result[:,1].reshape(c.count,8)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    values=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))
    rows=values[ok]
    def compare(left,right):
        diff=rows[:,left]-rows[:,right]
        return dict(positive=int((diff>0).sum()),negative=int((diff<0).sum()),net=float(diff.sum()))
    def arms(i):
        mat=rows[:,i:i+4]
        return dict(arms=[compare(i+k,i) for k in range(1,4)],
                  recoverable=int(((mat[:,0]==0)&(mat.max(1)==1)).sum()),
                  vulnerable=int(((mat[:,0]==1)&(mat.min(1)==0)).sum()))
    stats=learner.seal(c.out)
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=rows.sum(0).tolist(),timing=t,trajectory=stats,
        direct=arms(0),supported=arms(4),tactical=compare(4,0),
        interaction=[float((rows[:,4+k]-rows[:,4]-rows[:,k]+rows[:,0]).sum()) for k in range(1,4)]))
    print("SEALED",int(ok.sum()),rows.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","actor","bank"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes","lines"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
