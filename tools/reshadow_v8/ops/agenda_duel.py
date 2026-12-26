"""Matched, no-search downstream test of the complete ordered controller
versus precisely the same program without predicted relationship heads.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from wave import game_stream,V8RuleBank,save,sha,semantics,inputs,direct
from open_league import ci
from order_policy import Agenda,ordered
from public_bundle import DirectPolicy,load
from agenda_match import MIX,ARMS

class Match:
    def __init__(self,c,bank,seats,active):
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
        self.arm=torch.as_tensor(active,device="cuda",dtype=torch.long)*c.variant
        self.logs=[]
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
            key=z[ix];t=turn[ix];ar=self.arm[gid[ix]]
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
                self.logs.append(trace[:,:4].int().cpu().numpy())
        return torch.stack((pick,torch.full_like(pick,-1)),1).int().cpu().numpy()

def run(c):
    if c.count%784 or c.count<784:raise ValueError("full 14x14 crossover")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    mask=np.zeros(len(owner),bool);mask[play]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    policy=load(c.direct,"cpu")
    if c.variant<=0 or c.variant>=len(MIX):raise ValueError("unavailable arm")
    save(root/"protocol.json",dict(seed=c.seed,split="evaluation only",solver=0,weights=policy["provenance"]["init"],
          actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
          candidate=sha(c.order),variant=c.variant,recipe=MIX[c.variant],factor=ARMS[c.variant],
          driver=sha(__file__),implementation=sha(Path(__file__).with_name("agenda_match.py")),
          engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
          scope="matched public controller, identical G81 opening, no search, no finish oracle"))
    player=Match(c,bank,owner,mask)
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("DIRECT",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=False)
    open_hands=player.opening.cpu().numpy()
    log=np.concatenate(player.logs) if player.logs else np.empty((0,4),dtype=np.int32)
    np.savez_compressed(root/"moves.npz",openings=open_hands,deltas=log,effects=np.concatenate(player.data))
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    cells=set()
    for i,a,b in zip(ids,play,ctrl):
        x,y=raw[a],raw[b]
        if (x["ballot"]["reviews"] or y["ballot"]["reviews"] or x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=784:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    same=~np.isin(play,log[:,0])
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    alignment=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    result=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),aligned_effect=stats(valid&alignment),active_effect=stats(valid&~same),
        unchanged_mismatch=int((valid&same&(delta!=0)).sum()),mulligan_difference=int((~alignment).sum()),
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=len(log),
        touched=int((~same).sum()),generation=c.generation,projections=0,solver=0,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["variant"]=ARMS[c.variant]
    if result["unknown"] or result["mulligan_difference"] or result["unchanged_mismatch"]:
        raise ValueError("invalid matched decisions")
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","order"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","generation","workers","lanes","variant"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
