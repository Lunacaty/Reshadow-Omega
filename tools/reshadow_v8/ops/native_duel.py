"""Paired actor-only evaluation with normal shuffles. No reference plans,
tactical helper, branch requests or estimated replacement draws at runtime.
The frozen policy selects the opening hand for both. From turn one on,
the candidate's public policy independently plays all its own actions.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import inputs,direct,game_stream,save,sha,semantics,V8RuleBank,verify_rule_compatibility,load_v8_checkpoint
from open_league import ci

class Match:
    def __init__(self,c,bank,seats,active):
        anchor,meta=load_v8_checkpoint(c.init,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=meta)
        self.anchor=anchor.eval()
        self.against=None
        if c.against:
            ref,chain=load_v8_checkpoint(c.against,"cuda")
            verify_rule_compatibility(bank,None,ckpt_meta=chain)
            if chain.get("mentor_base")!=sha(c.init) or c.option:
                raise ValueError("separate head needs a common frozen encoder")
            if any(not torch.equal(t,ref.state_encoder.state_dict()[k]) for k,t in anchor.state_encoder.state_dict().items()):
                raise ValueError("changed comparison encoder")
            self.against=ref.eval()
        self.chooser=None
        self.rolling=None
        self.rolling_mode=getattr(c,"history",3)
        self.compare_roll=[]
        if getattr(c,"motif",None):
            if self.against is None or not 0.<c.blend<1.:raise ValueError("a paired fixed actor and shared blend are required")
            from rolling_options import Rolling
            self.rolling=Rolling(c,bank,len(active))
        elif c.option:
            from option_policy import PublicChooser
            self.chooser=PublicChooser(c,len(active))
        else:
            candidate,detail=load_v8_checkpoint(c.student,"cuda")
            verify_rule_compatibility(bank,None,ckpt_meta=detail)
            if detail["mentor_base"]!=sha(c.init) or detail["mentor_generation"]!=c.generation:
                raise ValueError("candidate not derived from frozen anchor")
            if any(not torch.equal(t,candidate.state_encoder.state_dict()[k]) for k,t in anchor.state_encoder.state_dict().items()):
                raise ValueError("not a head-only update")
            self.candidate=candidate.eval()
        self.seats=torch.as_tensor(seats,device="cuda")
        self.active=torch.as_tensor(active,device="cuda")
        self.memory=torch.zeros(len(active)*2,anchor.cfg.d_model,device="cuda")
        self.opening=torch.full((len(active),),-1,dtype=torch.long,device="cuda")
        self.logs=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        g,x,y,ep,pad,q=inputs(head,slab[:,:16+52*e+172*a],e,a,"cuda")
        gid=q[:,0].long();side=q[:,1].long();turn=q[:,4].long()
        if (q[:,8]!=0).any() or (q[:,7]!=0).any():
            raise ValueError("raw actor received tactical action or projected branch")
        k=gid*2+side
        scores,m,ctx=direct(self.anchor,g,x,y,ep,pad,self.memory[k])
        self.memory[k]=m
        base=scores.masked_fill(pad,-torch.inf).argmax(1)
        own=side==self.seats[gid]
        first=own&(turn==0)&(self.opening[gid]<0)
        self.opening[gid[first]]=base[first]
        if self.against is not None:
            ref=torch.where(own&(turn>0)&(q[:,3]>1))[0]
            if len(ref):
                normal,_=self.against.public_actions(ctx[ref],y[ref],legal_pad_mask=pad[ref],with_pairs=False,
                         global_vec=g[ref],entity_feats=x[ref],entity_pad_mask=ep[ref])
                base[ref]=normal.masked_fill(pad[ref],-torch.inf).argmax(1)
                if self.rolling is not None:scores[ref]=normal.to(scores.dtype)
        pick=base.clone()
        row=torch.where(own&self.active[gid]&(turn>0)&(q[:,3]>1))[0]
        if len(row) and self.rolling is not None:
            last=16+52*e+172*a
            extra=slab[:,last:last+24*(e+a)].view(len(gid),e+a,24).to("cuda")[row]
            keys=gid[row]
            choices,_,belief,ok=self.rolling.options(keys,turn[row],g[row],x[row],y[row],extra,pad[row],ep[row],scores[row])
            if not torch.equal(choices[:,0],base[row]):raise ValueError("not paired with the actor")
            selected=choices[:,self.rolling_mode]
            pick[row]=selected
            self.rolling.commit(keys,selected,belief,ok)
            diff=(choices[:,2]!=choices[:,3])|(choices[:,1]!=choices[:,2])
            if diff.any():
                self.compare_roll.append(torch.cat((torch.stack((keys,turn[row],ok.sum(1)),1),choices),1)[diff].int().cpu().numpy())
        elif len(row) and self.chooser is not None:
            pick[row]=self.chooser.decide(gid[row],ctx[row],y[row],pad[row],g[row],x[row],ep[row],scores[row],base[row])
        elif len(row):
            score,_=self.candidate.public_actions(ctx[row],y[row],legal_pad_mask=pad[row],with_pairs=False,
                       global_vec=g[row],entity_feats=x[row],entity_pad_mask=ep[row])
            pick[row]=score.masked_fill(pad[row],-torch.inf).argmax(1)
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
         bank=bank.rules_hash,assignment=sha(root/"assignment.json"),student=sha(c.student or c.option or c.motif),generation=c.generation,
         history=c.history if c.motif else None,blend=c.blend if c.motif else None,
         rolling=sha(Path(__file__).with_name("rolling_options.py")) if c.motif else None,
         against=sha(c.against or c.init),chooser=sha(Path(__file__).with_name("option_policy.py")) if c.option else None,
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
    if c.motif:
        use=history[:,5]!=history[:,6]
        result["sensitivity"]=dict(steps=int(use.sum()),games=len(np.unique(history[use,0])),
                 only_if_old=int((use&(history[:,3]==history[:,5])).sum()))
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank"):p.add_argument("--"+k,type=Path,required=True)
    pick=p.add_mutually_exclusive_group(required=True)
    pick.add_argument("--student",type=Path)
    pick.add_argument("--option",type=Path)
    pick.add_argument("--motif",type=Path)
    p.add_argument("--blend",type=float)
    p.add_argument("--history",type=int,choices=(1,2,3),default=3)
    p.add_argument("--against",type=Path)
    for k in ("seed","count","generation","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

