"""Observe all 2 x 2 x 2 combinations of a policy hand-off.

Select a controller only when an action disagreement actually occurs.
Before the first disagreement every trajectory is identical. A slot covers
the rest of one actor turn; the third remains active. A physical decision
can enter the next slot only on a new public turn where the two experts
would act differently. No other terminal, age, or progress features gate
these interventions. Thus each inner node owns *both* continuations.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from episode_memory import encode_state,encode_act
from wave import game_stream,V8RuleBank,save,sha,semantics,inputs,direct
from rolling_options import Playing

class Handoff(Playing):
    def __init__(self,c,bank,seats):
        super().__init__(c,bank,seats)
        n=len(seats)
        self.clock=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.point=torch.full_like(self.clock,-1)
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
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("assistant leaked")
        if len(ix):
            extra=slab[:,end:].view(len(j),e+a,24).to("cuda")[ix]
            i=j[ix];r=torch.arange(len(i),device=j.device)
            picks,prior,options,ok=self.plans.options(i,turn[ix],g[ix],x[ix],y[ix],extra,pad[ix],ep[ix],scores[ix])
            # No oracle is consulted when the two experts agree. Each
            # intervention is selected before seeing its outcome. Values
            # below are assignment only; indices never enter either model.
            ref,counter=picks[:,0],picks[:,3]
            t=turn[ix]
            current=(ref!=counter)&(self.clock[i]!=t)&(self.point[i]<2)
            self.point[i]+=current.long()
            slot=self.point[i]
            self.clock[i[current]]=t[current]
            which=((i%8)>>(2-slot.clamp(min=0)))&1
            play=torch.where((slot>=0)&(which==1),counter,ref)
            choice[ix]=play
            self.plans.commit(i,play,options,ok)
            valid=~pad[ix]
            state=encode_state(g[ix],torch.cat((x[ix],extra[:,:e]),2),ep[ix])
            menu=encode_act(torch.cat((y[ix],extra[:,e:]),2))
            h=torch.stack((i,t,valid.sum(1),ref,counter,play,slot,current.long()),1)
            host=lambda z:z.half().cpu().numpy()
            # Retain the complete executed prefix and the two factual
            # alternatives. No sibling input or hidden world is included.
            actor=scores[ix].float().masked_fill(pad[ix],-1.e4)
            opinion=torch.stack((actor,prior[:,:,0],prior[:,:,1],prior[:,:,2]),2)
            pair=torch.stack((ref,counter),1)
            actions=menu[r[:,None],pair]
            forecast=opinion[r[:,None],pair]
            actual=menu[r,play]
            self.chunks.append((h.int().cpu().numpy(),host(state),host(actual),host(actions),host(forecast)))
        return choice.int().cpu().numpy()

    def seal(self,root,result):
        h,state,act,options,opinion=map(np.concatenate,zip(*self.chunks));self.chunks.clear()
        if (not all(np.isfinite(v).all() for v in (state,act,options,opinion))
           or np.any(h[:,5]>=h[:,2]) or np.any((h[:,3]!=h[:,5])&(h[:,4]!=h[:,5])) or
              np.any((h[:,7]>0)&(h[:,3]==h[:,4]))):raise ValueError("bad handoff")
        idx=np.flatnonzero(h[:,7])
        # One node for each shared pre-action public prefix. A branch cannot
        # count if even one nominally matched member diverged before it.
        by=np.full((len(result)*8,3),-1,int);by[h[idx,0],h[idx,6]]=idx
        if np.sum(by>=0)!=len(idx):raise ValueError("duplicate node")
        by=by.reshape(len(result),8,3)
        nodes=[];stats={}
        for slot in range(3):
            width=8>>slot
            lane=by[:,:,slot].reshape(-1,width)
            valid=np.all(lane>=0,1)
            partial=(lane>=0).any(1)&~valid
            ids=lane[valid]
            good=np.ones(len(ids),dtype=bool)
            for values in (h[:,1:5],state,options):
                block=values[ids].reshape(len(ids),width,int(np.prod(values.shape[1:])))
                good&=(block==block[:,:1]).all((1,2))
            aligned=ids[good]
            if len(aligned):
                selected=h[aligned,5].reshape(len(aligned),2,-1)
                if not np.array_equal(selected[:,0],h[aligned[:,:width//2],3]) or not np.array_equal(selected[:,1],h[aligned[:,width//2:],4]):
                    raise ValueError("wrong arm")
            allrows=result.reshape(-1,width)[valid][good]
            delta=allrows[:,width//2:]-allrows[:,:width//2]
            effect=delta.mean(1)
            nodes.append(aligned)
            stats[str(slot)]=dict(nodes=len(aligned),partial=int(partial.sum()),different=int((~good).sum()),
                     changed=int(np.any(delta!=0,1).sum()),net=float(effect.sum()),
                     depends=int((np.ptp(delta,axis=1)!=0).sum()),
                     reverses=int(((delta.min(1)<0)&(delta.max(1)>0)).sum()))
        path=root/"exchanges.npz"
        np.savez_compressed(path,h=h,state=state,act=act,options=options,opinion=opinion,
                 first=nodes[0],second=nodes[1],third=nodes[2])
        # All continuations were played, never estimated from sibling terminal
        # hints. These values are diagnostic ceilings, not attainable wins.
        return dict(file=sha(path),rows=len(h),operations=int(h[:,2].sum()),nodes=stats,
           first_and_last_lose=int(((result[:,0]==0)&(result[:,7]==0)&(result.max(1)==1)).sum()),
           richer=int((result.max(1)>np.maximum(result[:,0],result[:,7])).sum()))

def run(c):
    c.out.mkdir();torch.set_num_threads(1)
    if c.count%544 or c.count<544:raise ValueError("incomplete roster grid")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+56119)
    ids=np.arange(c.count);seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*8
    seats=np.repeat(seat,8)
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=8,roots=c.count,actor=sha(c.actor),
        init=sha(c.init),hands="G81",lines=0,schema="turn-handoff-1",bank=bank.rules_hash,
        blend=c.blend,network=sha(c.motif),bridge=sha("wave.py"),code=sha(__file__),
        memory=sha(Path(__file__).with_name("rolling_options.py")),engine=sha("bin/DeckSearch.dll"),
        guide=sha(guide),programs=sha(c.out/"programs.json"),levels=["first","next","rest"]))
    learner=Handoff(c,bank,seats)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("HANDOFF",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=8,details=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,8)
    winner=result[:,1].reshape(c.count,8)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    values=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))
    if not ok.all():raise ValueError("unsettled program")
    stats=learner.seal(c.out,values)
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=values.sum(0).tolist(),timing=t,trajectory=stats))
    print("SEALED",int(ok.sum()),values.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","actor","bank","motif"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--blend",type=float,required=True)
    run(p.parse_args())
