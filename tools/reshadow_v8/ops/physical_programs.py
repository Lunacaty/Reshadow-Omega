"""A complete randomized intervention on one natural public prefix per deal.

Every launch is followed through to the end of six actual games. The policy
under comparison cannot see which other branches win. Holdout games are not
read. An unchanged choice never receives a fabricated positive label.
"""
import json,argparse
from pathlib import Path
import torch
import numpy as np
from wave import save,sha,game_stream,inputs,direct,semantics,V8RuleBank
from program_player import ProgramPlayer
from contract_grid import arguments
from finish_sequence import decode
from plan_values import visible

VERSION="physical-program-grid-1"

class Counterfactual(ProgramPlayer):
    def __init__(self,c,bank,seats,modes):
        super().__init__(c,bank,seats,np.arange(len(seats))%6)
        self.reservation=torch.as_tensor(modes,device="cuda").long()
        self.waited=torch.zeros_like(self.owner)
        self.frames=[]
    def alternatives(self,b,menu,table,legal,g,latent,mask,logits,uses,usual,randomness):
        # One independent ticket shared by all six siblings. Uniform access
        # remains possible even to moves with negligible policy likelihood.
        r=torch.arange(len(b),device=b.device)
        legal_other=~mask
        legal_other[r,usual]=False
        next_choice=logits.masked_fill(~legal_other,-1.e4).argmax(1)
        rank=randomness[:,3]%legal_other.sum(1)
        uniform=((legal_other.long().cumsum(1)==rank[:,None]+1)&legal_other).long().argmax(1)
        alt,found,_,_,_=self.rule.propose(table,menu,mask,usual,uses)
        alt,found=self.rule.offer(uses,usual,mask,logits,alt,found)
        alt=torch.where(found&(alt!=usual),alt,next_choice)
        style=randomness[:,2]
        candidate=torch.where(style==0,alt,torch.where(style==1,next_choice,uniform))
        # The learned proposal mode compares up to three different plausible
        # continuations and one uniformly chosen move; it never sees their
        # outcomes. The same model is kept fixed for this entire grid.
        index=torch.where(style==3)[0]
        if len(index):
            top=logits[index].masked_fill(~legal_other[index],-1.e4)
            letters=top.topk(min(2,top.size(1)),1).indices
            letters=torch.where(legal_other[index].gather(1,letters),letters,uniform[index,None])
            choices=torch.cat((letters,alt[index,None],uniform[index,None]),1)
            tested=index.repeat_interleave(choices.size(1))
            pair=torch.stack((usual[tested],choices.flatten()),1)
            _,value,risk=self.decider(g[tested],latent[tested],legal[tested],logits[tested],mask[tested],pair)
            best=(value[:,1::2]-.25*risk[:,1::2]).amax(1).reshape_as(choices).argmax(1)
            candidate[index]=choices.gather(1,best[:,None]).squeeze(1)
        return candidate

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(head,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        if (h[:,5]>=0).any() or (h[:,7]!=0).any():raise ValueError("no tactical solver")
        lane=2*idx+seat;own=self.owner[idx]==seat;p=self.actor
        base,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=base.masked_fill(pad,-torch.inf).argmax(1)
        start=own&(turn==0)&(self.opening[idx]<0)
        self.opening[idx[start]]=answer[start]
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if len(k):
            self.rowcount+=len(k)
            z=lane[k];j=idx[k];t=turn[k];keys=19*j
            extra=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
            counts=slab[:,n+24*(e+a):n+24*(e+a)+2*a].view(len(h),a,2).to("cuda")[k]
            uses=counts[:,:,0].long()
            arm=self.arm[j]
            scene=g[k];actor=ctx[k];legal=y[k];bad=pad[k];entities=x[k];hide=ep[k]
            q,_=p.actor.public_actions(actor,legal,legal_pad_mask=bad,with_pairs=False,
                                     global_vec=scene,entity_feats=entities,entity_pad_mask=hide)
            scores,cache=p.program.propose(z,t,scene,entities,legal,extra,bad,hide,q.to(base.dtype))
            win,_,_,merit,_,_=decode(self.net,scene,entities,legal,actor,hide,bad,scores)
            locked=merit>=.35
            usual=torch.where(locked,win,scores.argmax(1))
            play=usual.clone()
            route=self.rule
            age=t-route.clock[keys]
            committed=(~route.stopped[keys])&(age>=0)&(age<=route.duration[keys])&(arm>0)
            table=torch.cat((entities,extra[:,:e]),2).half().float()
            moves=torch.cat((legal,extra[:,e:]),2).half().float()
            gl=scene.half().float()
            b=torch.where(committed)[0]
            if len(b):
                uid=j[b];key=keys[b]
                state,menu=route.view(gl[b],table[b],hide[b],moves[b])
                changed=route.realise(key,t[b],state,menu,bad[b],table[b],hide[b],uses[b],
                      torch.zeros_like(uses[b]),usual[b],scores[b],locked[b])
                play[b]=changed
            spec=self.reservation[j]
            ready=(self.offer[j]<0)&(t>=spec[:,0])&~locked
            self.waited[j]+=ready.long()
            admit=ready&((t>spec[:,0])|(self.waited[j]>spec[:,1]))
            b=torch.where(admit)[0]
            if len(b):
                gid=j[b]
                state,menu=route.view(gl[b],table[b],hide[b],moves[b])
                other=self.alternatives(b,menu,state,legal[b],scene[b],actor[b],bad[b],scores[b],
                            uses[b],usual[b],spec[b])
                if (other==usual[b]).any():raise ValueError("same offer")
                choice=arm[b]
                actual=torch.where(choice%2==1,other,usual[b])
                self.offer[gid]=t[b]
                seq=torch.stack((gid,t[b],usual[b],other,choice,spec[b,2],self.waited[gid],
                                 h[k[b],3]),1)
                self.proposals.append(seq.int().cpu().numpy())
                store=torch.where(choice==0)[0]
                if len(store):
                    v=b[store]
                    pair=torch.stack((usual[v],other[store]),1)
                    obs,options=visible(scene[v],actor[v],legal[v],scores[v],bad[v],pair)
                    self.frames.append((gid[store].cpu().numpy(),obs.half().cpu().numpy(),options.half().cpu().numpy()))
                play[b]=actual
                carry=torch.where(choice>=2)[0]
                if len(carry):
                    u=b[carry]
                    self.bind(j[u],t[u],state[carry],menu[carry],bad[u],table[u],hide[u],uses[u],
                              usual[u],other[carry],actual[carry],choice[carry])
            if (locked&(play!=usual)).any():raise ValueError("lost terminal policy")
            different=torch.where(play!=usual)[0]
            if len(different):
                i=different
                self.changes.append(torch.stack((j[i],t[i],usual[i],play[i],committed[i],
                      route.clock[keys[i]],route.duration[keys[i]]),1).int().cpu().numpy())
            p.program.apply(z,play,cache)
            answer[k]=play
        return torch.stack((answer,torch.full_like(answer,-1)),1).int().cpu().numpy()

def run(c):
    torch.set_num_threads(1);c.out.mkdir()
    if c.count%544!=0:raise ValueError("incomplete grid")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+12813)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    seats=seat.repeat(6);n=len(seats)
    spec=np.stack((rng.integers(1,10,c.count),rng.integers(0,4,c.count),
                   rng.permutation(c.count)%4,rng.integers(0,1<<30,c.count)),1)
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist(),spec=spec.tolist()))
    save(c.out/"protocol.json",dict(schema=VERSION,seed=c.seed,branches=6,roots=c.count,
       split="train",solver=0,trial="one unforced public choice per deal; both moves crossed with all three continuations",
       init=sha(c.init),direct=sha(c.direct),finish=sha(c.finish),route=sha(c.route),
       harvest=sha(c.harvest),values=sha(c.values),engine=sha("bin/DeckSearch.dll"),bank=bank.rules_hash,
       guide=sha(guide),schedule=sha(c.out/"programs.json"),actor=sha(Path(__file__).with_name("program_player.py")),
       code=sha(__file__)))
    actor=Counterfactual(c,bank,seats,spec.repeat(6,axis=0))
    def report(out,rows,done,total,t,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=6,roots=done,requested=total,
                        steps=rows,workers=c.workers))
        print("PROGRAM-GRID",phase,done,total,rows,round(t,1),flush=True)
    games,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",actor,
                report,guide=guide,details=True,reserve=True,branches=6)
    log,trace=actor.archive(c.out)
    winner=games[:,1].reshape(-1,6)
    hand=log["opening"].reshape(-1,6)
    if (winner==-1).any() or (hand<0).any() or np.ptp(hand,1).any():raise ValueError("invalid hand or unfinished")
    score=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))
    ids=log["contracts"].astype(int)
    if len(np.unique(ids[:,0]))!=len(ids):raise ValueError("multiple treatments")
    emitted=np.full((n,8),-1,int)
    emitted[ids[:,0]]=ids
    signatures=emitted.reshape(c.count,6,8)[:,:,[1,2,3,5,6,7]]
    match=(np.ptp(signatures,axis=1)==0).all(1)
    offer=signatures[:,0,0]>=0;eligible=offer&match
    changes=log["edits"]
    if (changes[:,0]%6==0).any() or np.any((~offer&match)&(np.ptp(score,1)!=0)):
        raise ValueError("reference changed")
    origin,scene,options=map(np.concatenate,zip(*actor.frames))
    origin=origin//6
    order=np.argsort(origin)
    if not np.array_equal(origin[order],np.flatnonzero(offer)):raise ValueError("unaligned observations")
    keep=order[match[origin[order]]]
    if not np.array_equal(origin[keep],np.flatnonzero(eligible)):raise ValueError("unmatched support")
    y=score[eligible]
    where=c.out/"program_truth.npz"
    np.savez_compressed(where,scene=scene[keep],pair=options[keep],turn=signatures[eligible,0,0],
             spec=spec[eligible],index=origin[keep],final=y,all_score=score,match=match,available=offer)
    net=score[match]-score[match,:1]
    rev=changes[(changes[:,4]!=0)&(changes[:,1]>changes[:,5])]
    changed=int((np.ptp(y,1)>0).sum())
    def decomposition(b):
        win=(y[:,b+1]>y[:,0])&(y[:,1]<=y[:,0])&(y[:,b]<=y[:,0])
        fail=(y[:,b+1]<y[:,0])&(y[:,1]>=y[:,0])&(y[:,b]>=y[:,0])
        inter=y[:,b+1]-y[:,1]-y[:,b]+y[:,0]
        return dict(new=int(win.sum()),lost=int(fail.sum()),interaction=float(inter.sum()),mixed=int((inter!=0).sum()))
    stats=dict(deals=c.count,complete=c.count,unknown=0,valid=int(match.sum()),unstable=int((~match).sum()),
        available=len(y),eligible=int(eligible.sum()),none=int((~offer&match).sum()),changed=changed,
        seen_turn=np.bincount(signatures[eligible,0,0]).tolist(),rescued=int((y.max(1)>y[:,0]).sum()),
        vulnerable=int((y.min(1)<y[:,0]).sum()),points=score[match].sum(0).tolist(),effects=net.sum(0).tolist(),
        short=decomposition(2),long=decomposition(4),later=len(rev),games_later=len(np.unique(rev[:,0])),
        trace=trace,data=sha(where),receipt=sha(c.out/"arena/games.jsonl"),timing=t)
    save(c.out/"summary.json",stats)
    print("TRUTH",len(y),changed,stats["effects"],stats["short"],stats["long"],flush=True)
    report(games,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":run(arguments(argparse.ArgumentParser()).parse_args())
