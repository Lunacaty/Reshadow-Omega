"""Matched deployment: first-move reward vs joint trajectory preference.

At inference the score never sees a branch comparison. The same pre-action
forecast and rolling plan posterior are updated from the actual physical
trajectory after the actor takes a legal action. No deployment search.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from episode_memory import encode_state,encode_act
from wave import game_stream,V8RuleBank,save,sha,semantics,inputs,direct
from rolling_options import Playing
from route_preference import Preference,restore,describe

class Forecast:
    def __init__(self,c,bank,n):
        self.data,self.model=restore(c.response)
        if self.data["actor"]!=sha(c.init) or self.data["bank"]!=bank.rules_hash:raise ValueError("forecast")
        f=torch.load(c.preference,map_location="cuda",weights_only=True)
        if (f["kind"]!="trajectory-preference-1" or f["source"]!=sha(Path(__file__).with_name("route_preference.py"))
             or f["actor"]!=sha(c.init) or f["bank"]!=bank.rules_hash or f["response"]!=sha(c.response)):
            raise ValueError("preference provenance")
        self.policy=[]
        for name in ("single","plan"):
            model=Preference(f["features"],f["width"]).cuda().eval()
            model.load_state_dict(f["body"][name]["model"])
            self.policy.append(model)
        self.h=torch.zeros(n,self.model.width,device="cuda")

    def menu(self,ids,state,menu,pad):
        r,col=torch.where(~pad)
        scene=self.model.scene(state.half().float()/self.data["scale"])
        context=self.model.context(scene,self.h[ids])
        acts=menu.half().float()/self.data["weight"]
        z=describe(self.model,context[r],acts[r,col])
        scores=torch.zeros((*pad.shape,2),device=pad.device)
        scores[r,col]=torch.stack([net(z) for net in self.policy],1)
        return scores,scene,acts

    def observe(self,ids,scene,acts,play):
        row=torch.arange(len(ids),device=ids.device)
        selected=self.model.event(acts[row,play])
        _,memory=self.model.recall(torch.cat((scene,selected),1)[:,None],self.h[ids][None])
        self.h[ids]=memory[0]

class PreferenceMatch(Playing):
    def __init__(self,c,bank,seats):
        super().__init__(c,bank,seats)
        self.forecast=Forecast(c,bank,len(seats))
        self.mix=c.blend;self.adjust=c.adjust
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
            b=bonus*self.adjust
            stance=torch.stack((core,roll,core+b[:,:,0],core+b[:,:,1],roll+b[:,:,0],roll+b[:,:,1]),2)
            choices=stance.masked_fill(pad[ix,:,None],-1.e4).argmax(1)
            play=choices[r,i%6];choice[ix]=play
            self.forecast.observe(i,s,acts,play)
            self.plans.commit(i,play,options,ok)
            valid=~pad[ix]
            h=torch.cat((torch.stack((i,turn[ix],valid.sum(1),base[ix],picks[:,3],play),1),choices),1)
            host=lambda s:s.half().cpu().numpy()
            self.chunks.append((h.int().cpu().numpy(),host(scene),host(menu[valid]),
                                          host(core[valid]),host(roll[valid]),host(bonus[valid])))

        return choice.int().cpu().numpy()

    def seal(self,root):
        h,state,act,anchor,steady,bids=map(np.concatenate,zip(*self.chunks));self.chunks.clear()
        arm=h[:,0]%6
        if (not all(np.isfinite(v).all() for v in (state,act,anchor,steady,bids))
             or h[:,2].sum()!=len(act) or np.any(h[:,5]>=h[:,2]) or np.any(h[:,3]!=h[:,6]) or np.any(h[:,4]!=h[:,7])
             or np.any(h[:,5]!=h[np.arange(len(h)),6+arm])):raise ValueError("deployment mismatch")
        path=root/"book.npz"
        np.savez_compressed(path,h=h,state=state,act=act,anchor=anchor,steady=steady,bids=bids)
        changed=h[:,5]!=h[np.arange(len(h)),6+((arm==1)|(arm>=4)).astype(int)]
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
        init=sha(c.init),hands="G81",lines=0,schema="live-preference-1",bank=bank.rules_hash,
        blend=c.blend,adjust=c.adjust,network=sha(c.motif),bridge=sha("wave.py"),code=sha(__file__),
        forecast=sha(c.response),preference=sha(c.preference),memory=sha(Path(__file__).with_name("rolling_options.py")),
        engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json"),
        factors=["raw","rolling","raw+single","raw+plan","rolling+single","rolling+plan"]))
    learner=PreferenceMatch(c,bank,seats)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("PREFERENCE",phase,done,total,int(rows),round(seconds,1),flush=True)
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
    stats["effects"]={f"{i}-{j}":versus(i,j) for i,j in ((1,0),(2,0),(3,0),(4,1),(5,1),(3,2),(5,4))}
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=rows.sum(0).tolist(),timing=t,trajectory=stats))
    print("SEALED",int(ok.sum()),rows.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","actor","bank","motif","response","preference"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    for k in ("blend","adjust"):p.add_argument("--"+k,type=float,required=True)
    run(p.parse_args())
