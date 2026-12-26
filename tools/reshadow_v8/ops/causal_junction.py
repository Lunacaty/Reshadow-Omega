"""A causal menu: 4 diverse legal proposals x 2 contingent continuations.

One public junction per natural match, exogenous engagement time. Every
branch plays its own real cards to conclusion. No outcome or later
observation can alter the original choice. Full public traces are retained
to learn the contrast between acting and following through.
"""
from rolling_options import Playing
from latent_program import Motifs
from episode_memory import encode_state,encode_act
from pathlib import Path
import json,argparse
import numpy as np
import torch
from wave import sha,save,game_stream,direct,inputs,V8RuleBank,load_v8_checkpoint,verify_rule_compatibility,semantics


def slate(logits,motif,pad,role,actions,used):
    # A sampler, not a live preference. Open two contrast directions even
    # if the current network assigns both extremely low probability.
    device=pad.device;rows=torch.arange(len(logits),device=device)
    center=logits.masked_fill(pad,-1e4).argmax(1)
    proposal=[center]
    occupied=pad.clone()
    occupied[rows,center]=True
    def add(score):
        visible=(~occupied).any(1)
        pick=score.masked_fill(occupied,-1e5).argmax(1)
        pick=torch.where(visible,pick,center)
        occupied[rows,pick]=True;proposal.append(pick)
    # Direct contrast is one complete latent-plan recommendation.
    add(motif)
    current=used[rows,center]
    same=(current[:,None]&used)!=0
    vec=role[rows,center]
    outcome=(vec[:,None]!=role).any(2)
    substance=actions[rows,center,12]
    local=(substance[:,None]!=0)&(actions[:,:,12]==substance[:,None])
    # Near contrast: exchange a possible public result on the same source,
    # or exchange how overlapping resources are used.
    ratio=logits.clamp(-25,25)/50
    add(4.*(local&outcome).float()+2.*same.float()+.5*outcome.float()+ratio)
    # Far contrast: use disjoint objects, avoid repeatedly sampling aliases.
    add(3.*(~same).float()+outcome.float()+ratio)
    candidates=torch.stack(proposal,1)
    return candidates

class Junction(Playing):
    def __init__(self,c,bank,seats,starts,defer,policy,support):
        super().__init__(c,bank,seats)
        self.min_turn=torch.as_tensor(starts,device="cuda")
        self.skip=torch.as_tensor(defer,device="cuda")
        self.policy=torch.as_tensor(policy,device="cuda")
        self.support=torch.as_tensor(support,device="cuda")
        self.priority=c.priority
        n=len(seats)
        self.enter=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.seen=torch.zeros(n,dtype=torch.long,device="cuda")
        self.post=[]
        self.timeline=[]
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
        assisted=own&(q[:,7]==1)&(q[:,5]>=0)
        if (assisted&(self.support[j]==0)).any():raise ValueError("unassigned assistant")
        if len(ix):
            off=end+24*(e+a)
            extra=slab[:,end:off].view(len(j),e+a,24).to("cuda")[ix]
            consumption=slab[:,off:].view(len(j),a,2).to("cuda")[ix,:,0].long()
            i=j[ix];t=turn[ix];r=torch.arange(len(i),device=j.device)
            picks,prior,opts,ok=self.plans.options(i,t,g[ix],x[ix],y[ix],extra,pad[ix],ep[ix],scores[ix])
            ref=base[ix];s=extra[:,e:]
            entry=(self.enter[i]<0)&(t>=self.min_turn[i])&(y[ix,0,0]>=0)
            # Count exposures along THIS lane, never from any sibling. Even
            # a legal menu of two can matter; prioritize the earliest actual
            # resource choice following the precommitted rank.
            spend=(consumption!=0).any(1)
            if not self.priority:eligible=entry&spend
            else:
                # Locate informative disputes from causal signals only. A
                # fallback time keeps less controversial choices represented.
                source=consumption[r,ref]
                overlap=(consumption&source[:,None])!=0
                differing=(s!=s[r,ref][:,None]).any(2)
                same_source=(y[ix,:,12]==y[ix,ref,12][:,None])&(y[ix,:,12]>0)
                outcome=(differing&overlap&same_source&~pad[ix]).any(1)
                disagreement=((picks[:,1:]!=ref[:,None]).any(1)
                      |(prior[:,:,2].masked_fill(pad[ix],-1e4).argmax(1)!=ref))
                # Expose a range of intervention sources, not an itinerary
                # chosen after observing any result.
                ticket=self.policy[i]
                focus=((ticket==0)&outcome)|((ticket==1)&disagreement)|((ticket==2)&(source!=0))
                eligible=entry&spend&(focus|(t>=self.min_turn[i]+2))
            self.seen[i[eligible]]+=1
            pivot=eligible&((self.seen[i]>self.skip[i])|(t>=self.min_turn[i]+2))
            self.enter[i[pivot]]=t[pivot]
            dt=t-self.enter[i]
            branch=(i%8)//4
            follow=(self.enter[i]>=0)&(dt<=3)&(branch==1)&~pivot
            play=torch.where(follow,picks[:,3],ref)
            host=lambda z:z.half().cpu().numpy()
            v=torch.where(pivot)[0]
            if len(v):
                k=ix[v];keep=~pad[k];ent=~ep[k]
                slate_ids=slate(scores[k],prior[v,:,2],pad[k],s[v],y[k],consumption[v])
                play[v]=slate_ids[torch.arange(len(v),device=i.device),i[v]%4]
                hrow=torch.cat((torch.stack((i[v],t[v],ent.sum(1),keep.sum(1),ref[v],play[v],
                        self.seen[i[v]],ok[v].sum(1)),1),slate_ids),1)
                self.chunks.append((hrow.int().cpu().numpy(),host(g[k]),host(ctx[k]),host(x[k][ent]),
                   host(y[k][keep]),host(scores[k][keep]),host(s[v][keep]),host(extra[v,:e][ent]),
                   host(prior[v][keep]),consumption[v][keep].int().cpu().numpy()))
            # All siblings have the same pre-drawn support budget. A terminal
            # hint may affect execution only *after* the varied first move.
            help_now=assisted[ix]&(self.enter[i]>=0)&~pivot
            play=torch.where(help_now,q[ix,5].long(),play)
            choice[ix]=play
            self.plans.commit(i,play,opts,ok)
            # An action trace, not a policy input. Summaries use only our own
            # observed states after the true choice, never an unexposed draw.
            now=encode_state(g[ix],torch.cat((x[ix],extra[:,:e]),2),ep[ix])
            picked=encode_act(torch.cat((y[ix,play],s[r,play]),1))
            trace=torch.stack((i,t,self.enter[i],ref,play,pivot.long(),follow.long(),help_now.long()),1)
            self.timeline.append((trace.int().cpu().numpy(),host(now),host(picked)))
        return torch.stack((choice,-torch.ones_like(choice)),1).int().cpu().numpy()
    def seal(self,root):
        h,g,ctx,x,y,p,ye,xe,prior,uses=map(np.concatenate,zip(*self.chunks));self.chunks.clear()
        step,scene,operation=map(np.concatenate,zip(*self.timeline));self.timeline.clear()
        if (not all(np.isfinite(v).all() for v in (g,ctx,x,y,p,ye,xe,prior,scene,operation))
          or h[:,2].sum()!=len(x) or h[:,3].sum()!=len(y) or np.any(h[:,5]>=h[:,3])
          or not np.array_equal(h[:,5],h[np.arange(len(h)),8+h[:,0]%4])
          or not np.array_equal(h[:,4],h[:,8])
          or np.any((step[:,3]!=step[:,4])&(step[:,5]==0)&(step[:,6]==0)&(step[:,7]==0))):
            raise ValueError("unassigned rollout")
        # Keep exact aligned junctions only. A floating-point mismatch must
        # not send an entire finished trajectory back through the engine.
        order=np.argsort(h[:,0])
        if len(np.unique(h[:,0]))!=len(h):raise ValueError("duplicate query")
        start=np.r_[0,h[:,2].cumsum()];a=np.r_[0,h[:,3].cumsum()]
        by=np.r_[0,np.bincount(h[:,0]//8,minlength=self.opening.numel()//8).cumsum()]
        complete=np.where(np.diff(by)==8)[0]
        valid=[];width=[]
        for deal in complete:
            ids=order[by[deal]:by[deal+1]]
            def identity(k):return (h[k,1:5].tobytes(),h[k,6:].tobytes(),g[k].tobytes(),
                *(buf[off[k]:off[k+1]].tobytes() for buf,off in ((x,start),(xe,start),(y,a),(ye,a),(uses,a))))
            check=identity(ids[0])
            if any(identity(k)!=check for k in ids[1:]):continue
            valid.append(ids);width.append(len(set(h[ids[0],8:])))
        valid=np.array(valid,dtype=int).reshape(-1,8)
        path=root/"junction.npz";np.savez_compressed(path,h=h,g=g,a=ctx,x=x,y=y,p=p,ye=ye,xe=xe,prior=prior,uses=uses,aligned=valid)
        trace=root/"timeline.npz";np.savez_compressed(trace,step=step,state=scene,operation=operation)
        follow=(step[:,6]==1)&(step[:,3]!=step[:,4])&(step[:,7]==0)
        return dict(file=sha(path),trace=sha(trace),moves=len(step),nodes=len(h),matched=len(valid),unmatched=int((np.diff(by)>0).sum()-len(valid)),
                    menu_width=np.bincount(width,minlength=5).tolist(),
                    forecast=int(step[:,7].sum()),follow=int(follow.sum()),later=int((follow&(step[:,1]>step[:,2])).sum())),h[valid[:,0],0]//8

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    if c.count%544 or c.count<544:raise ValueError("incomplete roster grid")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+18911)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*8
    seats=np.repeat(seat,8)
    guide=c.out/"guide.bin"
    support=rng.permutation(c.count)%2*c.lines
    np.stack((seats,np.full(n,5),np.repeat(support,8),np.full(n,255)),1).astype("u1").tofile(guide)
    starts=rng.integers(1,9,c.count);wait=rng.integers(0,4,c.count)
    policy=rng.permutation(c.count)%3
    if c.priority:wait=rng.integers(0,2,c.count)
    save(c.out/"programs.json",dict(seat=seat.tolist(),starts=starts.tolist(),skip=wait.tolist(),priority=policy.tolist(),support=support.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=8,roots=c.count,actor=sha(c.actor),
        init=sha(c.init),hands="G81",lines=c.lines,priority=c.priority,schema="public-junction-2",bank=bank.rules_hash,
        blend=c.blend,network=sha(c.motif),bridge=sha("wave.py"),code=sha(__file__),
        memory=sha(Path(__file__).with_name("rolling_options.py")),engine=sha("bin/DeckSearch.dll"),
        guide=sha(guide),programs=sha(c.out/"programs.json"),
        factors=["actor","conditional","near","far","later-revision"]))
    learner=Junction(c,bank,seats,np.repeat(starts,8),np.repeat(wait,8),np.repeat(policy,8),np.repeat(support,8))
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=3,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("JUNCTION",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=8,details=True,reserve=True,basket=True,origin=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,8)
    winner=result[:,1].reshape(c.count,8)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    values=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))
    stat,ids=learner.seal(c.out)
    group=values[ids[ok[ids]]]
    hit=group[:,0]==0;improved=group[:,:4].max(1)==1;follow=group[:,4]==1
    rescue=group[:,5:].max(1)==1
    alt=(group[:,0,None]!=group[:,1:4])
    followup=(group[:,4,None]!=group[:,5:])
    joint=((group[:,1:4]==0)&(group[:,4,None]==0)&(group[:,5:]==1)&hit[:,None])
    diag=dict(score=group.sum(0).tolist(),real=int((np.ptp(group,axis=1)>0).sum()),
        altered=int((alt|followup).any(1).sum()),conditional=int((alt!=followup).any(1).sum()),
        new_first=int((hit&improved).sum()),new_later=int((hit&follow).sum()),
        coupled_only=int((hit&~improved&~follow&rescue).sum()),local_joint=int(joint.any(1).sum()))
    for budget in np.unique(support):
        part=group[support[ids[ok[ids]]]==budget]
        diag["assistance_"+str(budget)]=dict(matched=len(part),score=part.sum(0).tolist(),
           affected=int((np.ptp(part,axis=1)>0).sum()))
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=values[ok].sum(0).tolist(),timing=t,trajectory=stat,
        exact=diag))
    print("SEALED",int(ok.sum()),stat,diag,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","actor","bank","motif"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--blend",type=float,required=True)
    p.add_argument("--lines",type=int,default=0,choices=range(0,33))
    p.add_argument("--priority",action="store_true")
    run(p.parse_args())
