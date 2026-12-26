"""R57: on-policy disputes with the search-free E358 as live player.
Both use the same opening, rival, neural controller and terminal specialist.
Only the trial pilot may spend native engine search. No search labels are
available to the learner; observer records are inspected after both games.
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
from counterfactual_tape import Capture
class PolicyCapture(Capture):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        kp=torch.load(c.correction,map_location="cuda",weights_only=True)
        if (kp["version"]!=FORMAT or kp["actor"]!=sha(c.direct) or kp["finish"]!=sha(c.finish) or
            kp["bank"]!=bank.rules_hash or kp["source"]!=sha(Path(__file__).with_name("reprise_policy.py"))):
            raise ValueError("controller drift")
        self.fork=Reprise(kp["width"]).cuda()
        self.fork.load_state_dict(kp["state"]);self.fork.eval()
        self.cut=kp["cut"]
        self.archive=[]
        self.disputed=0
    def __call__(self,step,h,slab,e,a):
        self.pending=np.zeros((len(h),6),"i4")
        # Match's reserved second field is always -1. The frozen action
        # actually returned, not the mentor's label, enters memory.
        action=np.stack((self.pick(step,h,slab,e,a),np.full(len(h),-1,"i4")),1)
        game=h[:,0]
        real=self.authorized[game]&(self.side[game]==h[:,1])&(h[:,4]>0)&(h[:,3]>1)
        asserted=(h[:,7]==1)&real
        baseline=self.pending[:,2]
        contested=(self.pending[:,0]!=baseline)
        self.disputed+=int((contested&real).sum())
        selected=real&(asserted|contested|(self.noise.integers(0,10,len(h))==0))
        if not np.all(baseline[real&~asserted]==action[real&~asserted,0]):raise ValueError("policy mismatch")
        self.samples[game[real]]+=1
        idx=np.flatnonzero(selected)
        if not len(idx):return action
        gid=game[idx];entities=h[idx,2];legal=h[idx,3]
        obs=np.stack((gid,h[idx,4],self.samples[gid],entities,legal,baseline[idx],
                        action[idx,0],asserted[idx],self.fallback[gid]),1).astype("i4")
        self.fallback[gid]+=(baseline[idx]!=action[idx,0]).astype("i4")
        start=16+52*e;end=start+172*a
        s=slab.numpy()[idx,:end]
        x=s[:,16:start].reshape(-1,e,52)[np.arange(e)[None,:]<entities[:,None]]
        y=s[:,start:end].reshape(-1,a,172)[np.arange(a)[None,:]<legal[:,None]]
        self.archive.append(self.pending[idx].copy())
        self.rows.append((obs,s[:,:16].astype("f2"),x.astype("f2"),y.astype("f2")))
        return action

    @torch.inference_mode()
    def pick(self,step,header,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(header,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        lane=idx*2+seat;own=self.uid[idx]==seat;p=self.p
        offered=h[:,5].long()
        if ((offered>=0)&(~own|(turn==0)|(self.arm[idx]==0))).any() or ((h[:,7]>0)!=(offered>=0)).any():
            raise ValueError("unassigned navigator")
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
        original=torch.where(locked,win,raw.argmax(1))
        proposal=self.fork(g[k].float(),x[k].float(),y[k].float(),ep[k],mask,original)
        amended,confidence=decision(proposal,original)
        baseline=torch.where(confidence>=self.cut,amended,original)
        self.pending[k.cpu().numpy()]=torch.stack((original,amended,baseline,
              (certainty*1000000).round(),(confidence*1000000).round(),locked),1).int().cpu().numpy()
        self.terminal[uid]+=locked.long()
        use=offered[k]>=0
        play=torch.where(use,offered[k],baseline)
        v=torch.where(use)[0]
        if len(v):
            self.choices.append(torch.stack((uid[v],t[v],baseline[v],play[v],locked[v],self.seen[uid[v]]),1)
                                .int().cpu().numpy())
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

    def training_data(self,root,games,control,active,seat):
        h,g,x,y=[np.concatenate(z) for z in zip(*self.rows)]
        if not (h[:,7].sum()>0 and h[:,3].sum()==len(x) and h[:,4].sum()==len(y) and
            np.all(self.authorized[h[:,0]]) and np.isfinite(g).all() and np.isfinite(x).all() and np.isfinite(y).all()):
            raise ValueError("invalid public tape")
        winner=games[:,1]
        if (winner==-1).any():raise ValueError("unresolved or variable denominator")
        weight=np.where(winner==-2,.5,winner==self.side).astype("f")
        gain=weight[active]-weight[control]
        pairs=h[:,0]//2
        target=(weight[h[:,0]]==1)&(h[:,7]>0)
        changed=(h[:,5]!=h[:,6])
        first=changed&(h[:,8]==0)
        path=root/"public_interventions.npz"
        advice=np.concatenate(self.archive)
        if not (len(advice)==len(h) and np.array_equal(advice[:,2],h[:,5])):raise ValueError("missing call")
        novel=advice[:,0]!=advice[:,2]
        if int(novel.sum())!=self.disputed:raise ValueError("missing conflict")
        np.savez_compressed(path,h=h,g=g,x=x,y=y,score=weight,gain=gain,advice=advice,
                            eligible=self.samples[active],rival=self.rival.cpu().numpy()[active])
        return dict(sha=sha(path),source=sha(__file__),eligible=int(self.samples.sum()),rows=len(h),
                    guided=int(h[:,7].sum()),success=int(target.sum()),changed=int(changed.sum()),
                    games=int(first.sum()),rescues=int((first&(gain[pairs]>0)).sum()),rate=10,disagreements=int(novel.sum()),
                    first_repairs=int((first&novel&(gain[pairs]>0)).sum()),
                    old_supported=int((target&novel&(h[:,6]==advice[:,0])).sum()),
                    new_supported=int((target&novel&(h[:,6]==advice[:,2])).sum()),
                    schema="on-policy-arbitration-1")

def run(c,match=PolicyCapture):
    if c.mode!="collect":raise ValueError("new training cohort only")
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
    if not parent["trial"] or parent["binary"]!=sha(c.candidate):raise ValueError("unqualified navigator")
    if sha(tab)!=sha(c.cohort/"semantics.bin"):raise ValueError("wire mismatch")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    save(root/"protocol.json",dict(seed=c.seed,split="train" if train else "evaluation only",solver=c.budget,weights=sha(c.candidate),
         actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),version="arbitration-collection-v1",correction=sha(c.correction),
         finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
         recipe=sha(c.cohort/"summary.json"),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
         scope="frozen E358 vs E358 with learned query and three validation worlds, search enabled on active side only"))
    player=match(c,bank,owner,mask,rivals.repeat(2))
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
        touched=int((~same).sum()),generation=c.generation,projections=3,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]
    nav=[raw[j].get("navigation") for j in play]
    if not all(nav) or any(raw[j].get("navigation") for j in ctrl):raise ValueError("navigation role")
    result["navigated"]={k:int(sum(d[k] for d in nav)) for k in nav[0]}
    if any(x["held_checks"]<3*x["found"] for x in nav):raise ValueError("projection check")
    claimed=np.concatenate(player.choices) if player.choices else np.empty((0,6),dtype=int)
    np.savez_compressed(root/"navigation.npz",all=claimed)
    touched=np.array([z["found"]>0 for z in nav])
    result["claimed"]=stats(valid&touched)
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
    if hasattr(player,"training_data"):
        if not train:raise ValueError("cannot record a blind match")
        result["tape"]=player.training_data(root,games,ctrl,play,seat)
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","correction"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    run(p.parse_args())
