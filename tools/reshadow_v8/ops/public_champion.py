"""Independent ordinary-shuffle judge for the direct public policy.
Both sides receive identical visible opening control and no search. The
challenger may use a recurrent projection of its own actual plays, never
an imagined state, ballot or terminal assistant. The opponent is frozen.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import inputs,direct,game_stream,save,sha,semantics,V8RuleBank,verify_rule_compatibility,load_v8_checkpoint
from open_league import ci
from rolling_options import Rolling
from preference_match import Forecast
from episode_memory import encode_state,encode_act

class Match:
    def __init__(self,c,bank,seats,active):
        anchor,meta=load_v8_checkpoint(c.init,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=meta)
        self.anchor=anchor.eval()
        challenger,detail=load_v8_checkpoint(c.actor,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=detail)
        if detail["mentor_base"]!=sha(c.init) or detail["mentor_generation"]!=c.generation:
            raise ValueError("mixed actor")
        if any(not torch.equal(t,challenger.state_encoder.state_dict()[k]) for k,t in anchor.state_encoder.state_dict().items()):
            raise ValueError("different recurrent encoder")
        self.actor=challenger.eval()
        self.reference=c.reference
        self.rolling=Rolling(c,bank,len(active))
        self.forecast=Forecast(c,bank,len(active))
        self.mix=c.blend;self.multiplier=c.adjust
        self.variant=("single","plan").index(c.variant)
        self.seats=torch.as_tensor(seats,device="cuda")
        self.active=torch.as_tensor(active,device="cuda")
        self.memory=torch.zeros(len(active)*2,anchor.cfg.d_model,device="cuda")
        self.opening=torch.full((len(active),),-1,dtype=torch.long,device="cuda")
        self.logs=[];self.compare_roll=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:n],e,a,"cuda")
        gid=q[:,0].long();side=q[:,1].long();turn=q[:,4].long()
        if (q[:,8]!=0).any() or (q[:,7]!=0).any() or (q[:,5]>=0).any():
            raise ValueError("actor-only analysis received helper input")
        k=gid*2+side
        scores,h,ctx=direct(self.anchor,g,x,y,ep,pad,self.memory[k])
        self.memory[k]=h
        base=scores.masked_fill(pad,-torch.inf).argmax(1)
        own=side==self.seats[gid]
        start=own&(turn==0)&(self.opening[gid]<0)
        self.opening[gid[start]]=base[start]
        valid=own&(turn>0)&(q[:,3]>1)
        ix=torch.where(valid&(self.active[gid]|(self.reference=="student")))[0]
        if len(ix):
            focal,_=self.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                          global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            scores[ix]=focal.to(scores.dtype)
            if self.reference=="student":base[ix]=focal.masked_fill(pad[ix],-torch.inf).argmax(1)
        pick=base.clone()
        row=torch.where(valid&self.active[gid])[0]
        if len(row):
            extra=slab[:,n:n+24*(e+a)].view(len(gid),e+a,24).to("cuda")[row]
            key=gid[row]
            choices,prior,belief,ok=self.rolling.options(key,turn[row],g[row],x[row],y[row],extra,pad[row],ep[row],scores[row])
            scene=encode_state(g[row],torch.cat((x[row],extra[:,:e]),2),ep[row])
            menu=encode_act(torch.cat((y[row],extra[:,e:]),2))
            shift,visible,moves=self.forecast.menu(key,scene,menu,pad[row])
            raw=scores[row].float().masked_fill(pad[row],-1.e4)
            policy=(1-self.mix)*raw+self.mix*prior[:,:,2]+self.multiplier*shift[:,:,self.variant]
            selected=policy.masked_fill(pad[row],-1.e4).argmax(1)
            self.forecast.observe(key,visible,moves,selected)
            self.rolling.commit(key,selected,belief,ok)
            pick[row]=selected
            switched=choices[:,3]!=selected
            if switched.any():
                self.compare_roll.append(torch.stack((key,turn[row],choices[:,0],choices[:,1],choices[:,2],choices[:,3],selected),1)[switched].int().cpu().numpy())
        switched=pick!=base
        if switched.any():
            self.logs.append(torch.stack((gid[switched],turn[switched],base[switched],pick[switched]),1).int().cpu().numpy())
        return torch.stack((pick,-torch.ones_like(pick)),1).int().cpu().numpy()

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
    save(root/"protocol.json",dict(seed=c.seed,split="evaluation only",solver=0,weights=sha(c.init),
         bank=bank.rules_hash,assignment=sha(root/"assignment.json"),student=sha(c.actor),generation=c.generation,
         history=3,blend=c.blend,adjust=c.adjust,mode=c.variant,motif=sha(c.motif),
         rolling=sha(Path(__file__).with_name("rolling_options.py")) if c.motif else None,
         against=sha(c.actor if c.reference=="student" else c.init),response=sha(c.response),preference=sha(c.preference),
         engine=sha("bin/DeckSearch.dll"),driver=sha(__file__),bridge=sha("wave.py"),count=c.count,
         scope="G81 network opening; independent public heads thereafter; no tactical calls or hypothetical worlds"))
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
    history=np.concatenate(player.compare_roll) if player.compare_roll else np.empty((0,7),dtype=np.int32)
    np.savez_compressed(root/"moves.npz",openings=open_hands,deltas=log,history=history)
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
    result["relative_to_rolling"]=dict(actions=len(history),games=len(np.unique(history[:,0])))
    if result["unknown"] or result["mulligan_difference"] or result["unchanged_mismatch"]:
        raise ValueError("invalid matched decisions")
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank","actor","motif","preference","response"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("blend","adjust"):p.add_argument("--"+k,type=float,required=True)
    p.add_argument("--variant",choices=("single","plan"),required=True)
    p.add_argument("--reference",choices=("student","anchor"),required=True)
    for k in ("seed","count","generation","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
