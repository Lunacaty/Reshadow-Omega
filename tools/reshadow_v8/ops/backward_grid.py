"""Forward execution of a model trained to anticipate a reachable endpoint."""
import argparse, json
from pathlib import Path
import numpy as np
import torch
from public_bundle import DirectPolicy,load
from finish_sequence import Finish,decode
from inverse_sequence import rank,Inverse,VERSION
from wave import game_stream,V8RuleBank,save,sha,semantics,inputs,direct

ARMS=["E260","backward-now","late-rescue","preparation","complete","revisable"]
MIX=[0.,1.,2.,3.,4.,5.]

class GoalMatch:
    def __init__(self,c,bank,seats):
        self.player=DirectPolicy(c.direct,bank,len(seats)*2)
        self.seat=torch.as_tensor(seats,device="cuda")
        self.opening=torch.full_like(self.seat,-1)
        self.target=torch.full_like(self.seat,-19)
        self.origin=torch.full_like(self.seat,-19)
        self.launched=torch.full_like(self.seat,-19)
        self.chains=[]
        a=load(c.finish,"cuda")
        if (a["kind"]!="terminal-suffix-1" or a["source"]!=sha(Path(__file__).with_name("finish_sequence.py")) or
                a["base"]!=load(c.direct,"cpu")["provenance"]["init"]):raise ValueError("mismatched terminal policy")
        self.net=Finish(a["width"]).eval().cuda()
        self.recent=torch.full_like(self.seat,-20)
        self.net.load_state_dict(a["state"])
        weights=load(c.inverse,"cuda")
        if (weights["version"]!=VERSION or weights["bank"]!=bank.rules_hash or
                weights["anchor"]!=a["base"] or
                weights["source"]!=sha(Path(__file__).with_name("inverse_sequence.py"))):
            raise ValueError("unmatched goal source")
        self.goals=Inverse(weights["width"]).cuda().eval()
        self.goals.load_state_dict(weights["state"])
        self.limit=max(.16,float(weights["end"]))
        self.early=max(.05,float(weights["setup"]))
        self.data=[];self.decisions=0
        self.arms=torch.arange(len(seats),device=self.seat.device)%len(MIX)
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:n],e,a,"cuda")
        gid=q[:,0].long();who=q[:,1].long();turn=q[:,4].long()
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("unavailable helper")
        own=self.seat[gid]==who
        z=gid*2+who
        p=self.player
        raw,h,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[z]);p.h[z]=h
        pick=raw.masked_fill(pad,-torch.inf).argmax(1)
        opening=own&(turn==0)&(self.opening[gid]<0)
        self.opening[gid[opening]]=pick[opening]
        ix=torch.where(own&(turn>0)&(q[:,3]>1))[0]
        if len(ix):
            self.decisions+=len(ix)
            extra=slab[:,n:n+24*(e+a)].view(len(gid),e+a,24).to("cuda")[ix]
            key=z[ix];t=turn[ix];ar=self.arms[gid[ix]]
            student,_=p.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                            global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            mask=pad[ix]
            scores,cache=p.program.propose(key,t,g[ix],x[ix],y[ix],extra,mask,ep[ix],student.to(raw.dtype))
            baseline=scores.masked_fill(mask,-1.e4).argmax(1)
            act,_,_,merit,_,_=decode(self.net,g[ix],x[ix],y[ix],ctx[ix],ep[ix],mask,scores)
            prior=torch.where(merit>=.35,act,baseline)
            new,distance,quality,reach,remain=rank(self.goals,g[ix],x[ix],y[ix],ctx[ix],ep[ix],mask,scores)
            tag=gid[ix]
            old_goal=self.target[tag]
            old_origin=self.origin[tag]
            tracking=(ar==5)&(old_goal>=t)&(old_origin<t)
            matches=tracking&(old_goal==t+distance)
            # A plan is an expiring hypothesis, not an order. It can lower
            # the threshold only on later decisions which independently
            # predict the same deadline. Strong new evidence can replace it.
            payoff=(distance==0)&(quality>=self.limit*torch.where(matches,.77,1.))
            pre=(distance>0)&(quality>=self.early*torch.where(matches,.77,1.))
            release=payoff&((ar==1)|(ar==4)|(ar==5)|((ar==2)&(merit<.35)))
            release&=((merit<.35)|(quality>merit+.045))
            start=pre&(ar>=3)&(self.launched[tag]!=t)&(merit<.35)
            selected=release|start
            play=torch.where(selected,new,prior)
            begin=start&(play!=prior)
            self.target[tag[begin]]=t[begin]+distance[begin]
            self.origin[tag[begin]]=t[begin]
            self.launched[tag[begin]]=t[begin]
            if (tracking&release).any():
                z=torch.where(tracking&release)[0]
                self.chains.append(torch.stack((tag[z],old_origin[z],old_goal[z],t[z],
                                      matches[z],play[z]!=prior[z]),1).int().cpu().numpy())
            p.program.apply(key,play,cache);pick[ix]=play
            changed=torch.where(play!=prior)[0]
            if len(changed):
                r=changed;move=play[r];base=prior[r]
                trace=torch.stack((gid[ix][r],t[r],base,move,scores[r,move]-scores[r,base],
                    quality[r],reach[r],remain[r],distance[r],matches[r]),1)
                self.data.append(trace.float().cpu().numpy())
        return pick.int().cpu().numpy()
    def seal(self,root):
        d=np.concatenate(self.data) if self.data else np.empty((0,10),np.float32)
        actor=d[:,0].astype(int)
        if (actor%len(MIX)==0).any():raise ValueError("reference altered")
        path=root/"edits.npz";np.savez_compressed(path,d=d,chains=np.concatenate(self.chains) if self.chains else np.empty((0,6),int))
        return dict(file=sha(path),decisions=self.decisions,limit=self.limit,early=self.early,
               complete=sum(len(x) for x in self.chains),
               prepared=np.bincount(actor[d[:,8]>0]%len(MIX),minlength=len(MIX)).tolist(),
               changed=np.bincount(actor%len(MIX),minlength=len(MIX)).tolist(),
               touched=np.bincount(np.unique(actor)%len(MIX),minlength=len(MIX)).tolist())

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
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=6,roots=c.count,actor=sha(c.direct),
          init=load(c.direct,"cpu")["provenance"]["init"],schema="inverse-commitment-1",inverse=sha(c.inverse),
          hands="G81",lines=0,bank=bank.rules_hash,finish=sha(c.finish),bridge=sha("wave.py"),
          runtime=sha(Path(__file__).with_name("public_bundle.py")),code=sha(__file__),factors=ARMS,mix=MIX,
          engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json")))
    learner=GoalMatch(c,bank,seats)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("CLOSING",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=6,details=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,6)
    winner=result[:,1].reshape(c.count,6)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    rows=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))[ok]
    stats=learner.seal(c.out)
    if not ok.all():raise ValueError("unmatched hands")
    def versus(i,j):
        delta=rows[:,i]-rows[:,j]
        return dict(positive=int((delta>0).sum()),negative=int((delta<0).sum()),net=float(delta.sum()))
    stats["effects"]={f"{i}-{j}":versus(i,j) for i,j in ((1,0),(2,0),(3,0),(4,0),(5,0),(3,2),(4,2),(5,2))}
    stats["quality"]=[float(x.sum()-.95*np.linalg.norm(x)) for x in (rows[:,1:]-rows[:,:1]).T]
    stats["nominee"]=1+int(np.argmax(stats["quality"])) if max(stats["quality"])>0 else 0
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=rows.sum(0).tolist(),timing=t,trajectory=stats))
    print("SEALED",int(ok.sum()),rows.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","inverse"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
