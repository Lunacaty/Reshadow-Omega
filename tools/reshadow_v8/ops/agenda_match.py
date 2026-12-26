"""Conditional agendas: deploy only predicted future links, not future labels.

Same deal, opening and seats for six policies on the training grid. No
counterfactual search, tactical forecasts or opportunity labels at runtime.
"""
import argparse, json
from pathlib import Path
import numpy as np
import torch
from public_bundle import DirectPolicy,load
from order_policy import Agenda,ordered
from wave import game_stream,V8RuleBank,save,sha,semantics,inputs,direct

ARMS=["direct","close","behavior","association","fork","combined"]
MIX=[[0,0,0,0],[0,0,0,1.],[.65,0,0,0],[0,1.,0,0],[0,0,.55,0],[.25,.65,.23,1.]]

class AgendaMatch:
    def __init__(self,c,bank,seats):
        self.player=DirectPolicy(c.direct,bank,len(seats)*2)
        self.seat=torch.as_tensor(seats,device="cuda")
        self.opening=torch.full_like(self.seat,-1)
        self.coef=torch.as_tensor(MIX,dtype=torch.float32,device="cuda")
        a=load(c.order,"cuda")
        if (a["kind"]!="ordered-agenda-1" or a["source"]!=sha(Path(__file__).with_name("order_policy.py")) or
                a["base"]!=load(c.direct,"cpu")["provenance"]["init"]):raise ValueError("mixed agenda")
        self.net=Agenda(a["width"]).eval().cuda()
        self.net.load_state_dict(a["state"])
        self.data=[];self.decisions=0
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
            key=z[ix];t=turn[ix];ar=gid[ix]%len(MIX)
            student,_=p.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                            global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            mask=pad[ix]
            scores,cache=p.program.propose(key,t,g[ix],x[ix],y[ix],extra,mask,ep[ix],student.to(raw.dtype))
            forecasts=self.net.resolve(g[ix],ctx[ix],x[ix],y[ix],ep[ix],mask)
            coeff=self.coef[ar]
            diff=torch.tensor([2.5,1.5,1.5,4.],device=gid.device)
            vector=diff*torch.tanh(forecasts/diff)
            combined=scores+(coeff[:,None]*vector).sum(2)
            play=combined.masked_fill(mask,-1.e4).argmax(1)
            p.program.apply(key,play,cache);pick[ix]=play
            ref=scores.argmax(1)
            changed=torch.where(play!=ref)[0]
            if len(changed):
                r=changed;move=play[r];prior=ref[r]
                trace=torch.cat((torch.stack((gid[ix][r],t[r],prior,move,
                  scores[r,move]-scores[r,prior]),1),vector[r,move]-vector[r,prior]),1)
                self.data.append(trace.float().cpu().numpy())
        return pick.int().cpu().numpy()
    def seal(self,root):
        d=np.concatenate(self.data) if self.data else np.empty((0,9),np.float32)
        actor=d[:,0].astype(int)
        if (actor%len(MIX)==0).any():raise ValueError("reference altered")
        path=root/"edits.npz";np.savez_compressed(path,d=d)
        return dict(file=sha(path),decisions=self.decisions,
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
          init=load(c.direct,"cpu")["provenance"]["init"],schema="visible-agenda-comparison-1",
          hands="G81",lines=0,bank=bank.rules_hash,order=sha(c.order),bridge=sha("wave.py"),
          runtime=sha(Path(__file__).with_name("public_bundle.py")),code=sha(__file__),factors=ARMS,mix=MIX,
          engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json")))
    learner=AgendaMatch(c,bank,seats)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("AGENDA",phase,done,total,int(rows),round(seconds,1),flush=True)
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
    for k in ("job","out","direct","bank","order"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
