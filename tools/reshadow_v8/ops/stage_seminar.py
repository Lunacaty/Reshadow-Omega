"""Deploy the stage student on real histories, no previews or assistance."""
from pathlib import Path
import json,argparse
import torch
import numpy as np
from wave import save,sha,V8RuleBank,semantics,inputs,direct,game_stream
from episode_memory import encode_state,encode_act
from preference_match import PreferenceMatch
from harvest_student import PlanActor

class Pupil:
    def __init__(self,c,bank,n):
        ck=torch.load(c.student,map_location="cuda",weights_only=True)
        if (ck["kind"]!="harvest-student-1" or ck["source"]!=sha(Path(__file__).with_name("harvest_student.py"))
            or ck["actor"]!=sha(c.init) or ck["parent"]!=sha(c.actor) or ck["bank"]!=bank.rules_hash):
            raise ValueError("student provenance")
        self.net=PlanActor(ck["width"]).cuda().eval();self.net.load_state_dict(ck["model"])
        self.hist=torch.zeros(n,ck["width"],device="cuda")
    def propose(self,i,g,ctx,x,y,extra,ep,pad,anchor):
        e=x.size(1)
        state=encode_state(g.half().float(),torch.cat((x,extra[:,:e]),2).half().float(),ep)
        menu=encode_act(torch.cat((y,extra[:,e:]),2).half().float())
        scenes=self.net.view(state,ctx.half().float())
        op=self.net.move(menu)
        code=self.net.context(scenes,self.hist[i])
        delta,mode,active=self.net.merits(code,op,anchor,pad)
        return delta,mode.softmax(1),active.sigmoid(),scenes,op
    def commit(self,i,scenes,op,play):
        row=torch.arange(len(i),device=i.device)
        seen=torch.cat((scenes,op[row,play]),1)
        _,h=self.net.recall(seen[:,None],self.hist[i][None])
        self.hist[i]=h[0]

class Seminar(PreferenceMatch):
    def __init__(self,c,bank,seats):
        super().__init__(c,bank,seats)
        self.pupil=Pupil(c,bank,len(seats))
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
            scene=encode_state(g[ix],torch.cat((x[ix],extra[:,:e]),2),ep[ix])
            menu=encode_act(torch.cat((y[ix],extra[:,e:]),2))
            bonus,s,acts=self.forecast.menu(i,scene,menu,pad[ix])
            core=scores[ix].float().masked_fill(pad[ix],-1.e4)
            roll=(1-self.mix)*core+self.mix*prior[:,:,2]
            delta,phase,intent,view,op=self.pupil.propose(i,g[ix],ctx[ix],x[ix],y[ix],extra,ep[ix],pad[ix],core)
            # The intermediate head estimated the stage from its *own*
            # observed trajectory, not from previous recommendations.
            release=phase[:,3:].sum(1)
            original=roll+self.adjust*bonus[:,:,0]
            choose_later=(.5+release-phase[:,2]).clamp(0,1)
            blended=core+delta
            combined=blended+(original-core)*choose_later[:,None]
            exclusive=torch.where((release>phase[:,2])[:,None],original,blended)
            fused=original+intent[:,None]*delta
            stack=torch.stack((core,blended,original,combined,exclusive,fused),2)
            choices=stack.masked_fill(pad[ix,:,None],-1.e4).argmax(1)
            play=choices[r,i%6];choice[ix]=play
            self.pupil.commit(i,view,op,play)
            self.forecast.observe(i,s,acts,play)
            self.plans.commit(i,play,options,ok)
            valid=~pad[ix]
            h=torch.cat((torch.stack((i,turn[ix],valid.sum(1),base[ix],choices[:,2],play),1),choices),1)
            host=lambda s:s.half().cpu().numpy()
            signals=torch.cat((phase,intent[:,None]),1)
            self.chunks.append((h.int().cpu().numpy(),host(scene),host(menu[valid]),
                                          host(core[valid]),host(original[valid]),host(signals)))
        return choice.int().cpu().numpy()

    def seal(self,root):
        h,state,act,anchor,steady,bids=map(np.concatenate,zip(*self.chunks));self.chunks.clear()
        arm=h[:,0]%6
        if (not all(np.isfinite(v).all() for v in (state,act,anchor,steady,bids))
             or h[:,2].sum()!=len(act) or np.any(h[:,5]>=h[:,2]) or np.any(h[:,3]!=h[:,6]) or np.any(h[:,4]!=h[:,8])
             or np.any(h[:,5]!=h[np.arange(len(h)),6+arm])):raise ValueError("deployment mismatch")
        path=root/"book.npz"
        np.savez_compressed(path,h=h,state=state,act=act,anchor=anchor,steady=steady,bids=bids)
        changed=h[:,5]!=h[np.arange(len(h)),6+2*(arm>=3)]
        return dict(file=sha(path),decisions=len(h),options=len(act),
            changed=np.bincount(arm[changed],minlength=6).tolist(),
            hit=np.bincount(np.unique(h[changed,0])%6,minlength=6).tolist())

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    if c.count%544 or c.count<544:raise ValueError("unpaired")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+78167)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*6
    seats=np.repeat(seat,6)
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=6,roots=c.count,actor=sha(c.actor),
        init=sha(c.init),hands="G81",lines=0,schema="live-stage-1",student=sha(c.student),bank=bank.rules_hash,
        blend=c.blend,adjust=c.adjust,network=sha(c.motif),bridge=sha("wave.py"),code=sha(__file__),
        forecast=sha(c.response),preference=sha(c.preference),memory=sha(Path(__file__).with_name("rolling_options.py")),
        engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json"),
        factors=["G6","pupil","rolling-single","mixed-phase","voted-phase","composed"]))
    learner=Seminar(c,bank,seats)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("SEMINAR",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=6,details=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,6)
    winner=result[:,1].reshape(c.count,6)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    rows=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))[ok]
    stats=learner.seal(c.out)
    def versus(i,j):
        delta=rows[:,i]-rows[:,j]
        return dict(positive=int((delta>0).sum()),negative=int((delta<0).sum()),net=float(delta.sum()))
    stats["effects"]={f"{i}-{j}":versus(i,j) for i,j in ((1,0),(2,0),(3,0),(4,0),(5,0),(3,2),(4,2),(5,2))}
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=rows.sum(0).tolist(),timing=t,trajectory=stats))
    print("SEALED",int(ok.sum()),rows.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","actor","bank","motif","response","preference","student"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    for k in ("blend","adjust"):p.add_argument("--"+k,type=float,required=True)
    run(p.parse_args())
