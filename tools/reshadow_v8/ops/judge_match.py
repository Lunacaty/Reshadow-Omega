"""R57. Compare the fixed E358 correction and a learned neural referee.

The challenger sees the same public tensors. It has no physics queries,
navigation proposals, external program, or access to a paired sibling.
All recurrent memory is updated using only the action executed.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics,inputs,direct
from open_league import ci
from packet_field import Actor
from finish_sequence import decode
from reprise_policy import Reprise,decision,FORMAT
def classifier(free):
    if free:
        from opportunity_choice import Option,propose,FORMAT
        return Option,propose,FORMAT,"opportunity_choice.py"
    from dispute_judge import Judge,verdict_features,FORMAT
    return Judge,verdict_features,FORMAT,"dispute_judge.py"

class Match(Actor):
    def __init__(self,c,bank,owner,active,rivals):
        c.policy=None
        super().__init__(c,bank,owner,active.astype(int),rivals,np.zeros(len(owner)))
        kp=torch.load(c.candidate,map_location="cuda",weights_only=True)
        if (kp["version"]!=FORMAT or kp["actor"]!=sha(c.direct) or kp["finish"]!=sha(c.finish)
           or kp["bank"]!=bank.rules_hash or kp["source"]!=sha(Path(__file__).with_name("reprise_policy.py"))):
            raise ValueError("controller drift")
        self.fork=Reprise(kp["width"]).cuda()
        self.fork.load_state_dict(kp["state"]);self.fork.eval()
        self.cut=kp["cut"]
        chosen=torch.load(c.arbiter,map_location="cuda",weights_only=True)
        self.free=getattr(c,"free_option",False)
        Model,self.infer,ref,driver=classifier(self.free)
        if not (chosen["schema"]==ref and chosen["source"]==sha(Path(__file__).with_name(driver))
            and chosen["parent"]==sha(c.candidate) and chosen["bank"]==bank.rules_hash):
            raise ValueError("unsealed gate")
        self.judge=(Model(chosen["width"]) if self.free else Model()).cuda()
        self.judge.load_state_dict(chosen["state"]);self.judge.eval()
        self.threshold=chosen["threshold"]
        self.choices=[]
    def __call__(self,step,header,slab,e,a):
        decision=self.pick(step,header,slab,e,a)
        return np.stack((decision,np.full_like(decision,-1)),1)
    @torch.inference_mode()
    def pick(self,step,header,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(header,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        lane=idx*2+seat;own=self.uid[idx]==seat;p=self.p
        offered=h[:,5].long()
        if (offered>=0).any() or (h[:,7]!=0).any():raise ValueError("search in a direct assay")
        if (h[:,8]!=0).any():raise ValueError("external planner")
        q,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=q.masked_fill(pad,-torch.inf).argmax(1)
        begin=own&(turn==0)&(self.opening[idx]<0)
        self.opening[idx[begin]]=answer[begin]
        for j,model in enumerate(self.models,1):
            r=torch.where(~own&(turn>0)&(h[:,3]>1)&(self.rival[idx]==j))[0]
            if len(r):
                z,_=model.public_actions(ctx[r],y[r],legal_pad_mask=pad[r],with_pairs=False,
                               global_vec=g[r],entity_feats=x[r],entity_pad_mask=ep[r])
                answer[r]=z.masked_fill(pad[r],-torch.inf).argmax(1)
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if not len(k):return answer.int().cpu().numpy()
        key=lane[k];uid=idx[k];t=turn[k];arm=self.arm[uid];mask=pad[k]
        extra=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
        current,_=p.actor.public_actions(ctx[k],y[k],legal_pad_mask=mask,with_pairs=False,
                      global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
        raw,cache=p.program.propose(key,t,g[k],x[k],y[k],extra,mask,ep[k],current.to(q.dtype))
        win,_,_,certainty,_,_=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],mask,raw)
        locked=certainty>=.35
        first=torch.where(locked,win,raw.argmax(1))
        out=self.fork(g[k].float(),x[k].float(),y[k].float(),ep[k],mask,first)
        amended,conf=decision(out,first)
        baseline=torch.where(conf>=self.cut,amended,first)
        self.terminal[uid]+=locked.long()
        enable=torch.where(arm>0)[0]
        play=baseline.clone()
        if len(enable):
            if self.free:
                scores=self.judge(g[k].float(),x[k].float(),y[k].float(),ep[k],mask,baseline)
                alt,q=self.infer(*scores,baseline)
                proposal=torch.where(q>=self.threshold,alt,baseline)
            else:
                feat=self.infer(self.fork,out,y[k],g[k],x[k],ep[k],mask,first,amended,certainty,self.cut)
                q=self.judge.arbitrate(feat)
                proposal=torch.where(q>=self.threshold,amended,first)
            play[enable]=proposal[enable]
            v=enable
            rows=torch.stack((uid[v],t[v],baseline[v],proposal[v],proposal[v]!=baseline[v],q[v]*1000000),1)
            self.choices.append(rows.int().cpu().numpy())
        self.seen[uid]+=1
        changed=play!=baseline
        self.pref[uid]=torch.where((self.pref[uid]<0)&changed,t,self.pref[uid])
        self.edits[uid]+=changed.long()
        v=torch.where(changed)[0]
        if len(v):
            self.events.append(torch.stack((uid[v],t[v],baseline[v],play[v],locked[v],self.seen[uid[v]]),1).int().cpu().numpy())
        p.program.apply(key,play,cache)
        answer[k]=play
        return answer.int().cpu().numpy()

def run(c):
    free=getattr(c,"free_option",False)
    ref=classifier(free)[2]
    train=c.mode=="collect"
    grid=272 if train else 392
    if c.count%(2*grid) or c.count<2*grid:raise ValueError("complete pair grid required")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    mask=np.zeros(len(owner),bool);mask[play]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    parent=json.loads((c.cohort/"summary.json").read_text())
    if not parent["trial"] or parent["sha"]!=sha(c.candidate) or c.budget!=0:
        raise ValueError("unqualified student")
    old=json.loads((c.learned/"summary.json").read_text())
    if not old["trial"] or old["sha"]!=sha(c.arbiter):raise ValueError("unqualified referee")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    save(root/"protocol.json",dict(seed=c.seed,split="train" if train else "evaluation only",solver=c.budget,weights=sha(c.candidate),
         actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),version=ref,judge=sha(c.arbiter),
         finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
         recipe=sha(c.cohort/"summary.json"),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
         scope="E358 vs direct free suffix policy" if free else "E358 direct vs learned evidence arbitration; no tree or evaluator"))
    player=Match(c,bank,owner,mask,rivals.repeat(2))
    def report(out,rows,done,n,t,phase="collect" if train else "eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("DIRECT",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=train)
    open_hands=player.opening.cpu().numpy()
    effects,_=player.seal(root)
    log=effects[:,:4].astype(np.int32)
    if len(log) and not mask[log[:,0]].all():raise ValueError("control policy changed")
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    cells=set()
    for i,a,b in zip(ids,play,ctrl):
        x,y=raw[a],raw[b]
        if (x["ballot"]["reviews"] or y["ballot"]["reviews"] or x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=2*grid:raise ValueError("missing pairing")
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
        touched=int((~same).sum()),generation=c.generation,projections=0,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]
    if any(raw[j].get("navigation") or raw[j].get("transit") or raw[j]["ballot"]["reviews"] for j in raw):
        raise ValueError("not a direct policy match")
    choices=np.concatenate(player.choices) if player.choices else np.empty((0,6),int)
    np.savez_compressed(root/"decisions.npz",all=choices)
    if int(choices[:,4].sum())!=len(effects):raise ValueError("unattributed overrides")
    result["decision_count"]=len(choices);result["threshold"]=player.threshold
    result["changed_nonwins"]=int((valid&~same&(values[:,0]<1.)).sum())
    result["trial"]=bool(train and delta.sum()>1.65*np.linalg.norm(delta) and
              sum(v["net"]<0 for v in result["rivals"])<=1)
    first=player.pref.cpu().numpy()[play]
    result["first"]={str(n):stats(valid&(first==n)) for n in np.unique(first)}
    keys=set((int(a),int(b)) for a,b in effects[:,:2])
    spans=np.bincount([k[0] for k in keys],minlength=len(owner))[play]
    result["multiturn"]=stats(valid&(spans>=2))
    if result["unknown"] or result["mulligan_difference"] or result["unchanged_mismatch"]:
        raise ValueError("invalid matched decisions")
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","learned","arbiter"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--free-option",action="store_true")
    run(p.parse_args())
