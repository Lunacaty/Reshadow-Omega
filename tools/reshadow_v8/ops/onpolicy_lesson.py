"""R77: give the prior student, not the anchor, control of BOTH seats.
If the certified teacher corrects the student's decision, remember the
actual corrected history and visit the next state it creates. Repeating
teacher-only openings would never expose the student's own mistakes.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics,inputs,direct
from open_league import ci
from intent_match import Match
from finish_sequence import decode
from neural_program import REV,Program
class Tutor(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        self.neural_transfer=True
        self.lesson_mask=torch.as_tensor(active,dtype=torch.bool,device="cuda")
        self.lesson=[]
        self.controls=0
        saved=torch.load(c.student,weights_only=True,map_location="cpu")
        if (saved["version"]!=REV or saved["implementation"]!=sha(Path(__file__).with_name("neural_program.py"))
            or saved["observations"]["bank"]!=bank.rules_hash or saved["observations"]["finish"]!=sha(c.finish)
            or saved["observations"]["actor"]!=sha(c.direct)
            or json.loads((c.student.parent/"summary.json").read_bytes())["sha"]!=sha(c.student)):
            raise ValueError("wrong prior student")
        self.net76=Program(saved["width"])
        self.net76.load_state_dict(saved["state"])
        self.net76=self.net76.cuda().eval()
        self.cut=saved["cut"]
        self.memory=torch.zeros((len(owner),saved["width"]),device="cuda")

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
        win,_,_,certainty,reach,left=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],mask,raw)
        locked=certainty>=.35
        anchor_action=torch.where(locked,win,raw.argmax(1))
        state_input=torch.cat((g[k],ctx[k].float(),certainty[:,None],reach[:,None]),1)
        logp=raw.masked_fill(mask,-torch.inf).log_softmax(1).clamp(-80.,0.)
        inputs_pub=(state_input.half().float(),x[k].half().float(),y[k].half().float(),
                    ep[k],mask,anchor_action,logp.half().float())
        state,menu,origin=self.net76.encode(*inputs_pub)
        gate,z,_=self.net76.evaluate(state,menu,origin,self.memory[uid],mask)
        alt,prob,why=self.net76.select(gate,z,anchor_action)
        baseline=torch.where(prob>=self.cut,alt,anchor_action)
        self.terminal[uid]+=locked.long()
        use=offered[k]>=0
        play=torch.where(use,offered[k],baseline)
        if getattr(self,"outcome_options",False):
            play,use=self.compare_proposal(header,slab,e,a,k,uid,raw,mask,baseline,play,use)
        # The tape is pre-action information. Role and the accepted move
        # are targets only. Costs, generated cards and later actions are
        # observed through future *actual* inputs, not a hidden template.
        active=self.lesson_mask[uid]
        if (use&~active).any() or ((play!=baseline)&~active).any():
            raise ValueError("an intervention escaped into the reference")
        self.controls+=len(uid)
        v=torch.where(active)[0]
        if len(v):
            r=k[v]
            code=h[r,7].long()
            if self.changed_options is not None:
                amended=torch.as_tensor(self.changed_options,device=code.device)[r]
                code=torch.where(amended,3,code)
            ident=torch.stack((uid[v],t[v],self.seen[uid[v]],h[r,2].long(),h[r,3].long(),
                            baseline[v],play[v],code,locked[v].long(),win[v],left[v],
                            anchor_action[v],alt[v],why[v],(prob[v]*1000000).long()),1)
            row_context=torch.cat((g[r],ctx[r].float(),certainty[v,None],reach[v,None]),1)
            policies=raw[v].masked_fill(mask[v],-torch.inf).log_softmax(1).clamp(-80.,0.)
            self.lesson.append((ident.int().cpu().numpy(),row_context.half().cpu().numpy(),
                      x[r][~ep[r]].half().cpu().numpy(),y[r][~mask[v]].half().cpu().numpy(),
                      policies[~mask[v]].half().cpu().numpy()))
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
        # Both student and trunk advance with the move that actually
        # reached the engine, not a proposal that the teacher replaced.
        event=self.net76.trace(state,menu,origin,play)
        _,now=self.net76.memory(event[:,None],self.memory[uid][None].contiguous())
        self.memory[uid]=now[0]
        p.program.apply(key,play,cache)
        answer[k]=play
        return answer.int().cpu().numpy()

def run(c):
    train=c.mode=="collect"
    if not train or not c.revisable_exchange:raise ValueError("self-play training only")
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
    news=json.loads((c.learner/"summary.json").read_text())
    if not news["trial"] or sha(c.transit)!=news["binary"] or sha(tab)!=sha(c.learner/"semantics.bin"):
        raise ValueError("unqualified preparation")
    if c.response!="relay" or news.get("training",0)<1024 or b"V8CMD055" not in c.transit.read_bytes()[-14500:]:raise ValueError("missing intent")
    temporal=getattr(c,"time_policy",None)
    adaptive=getattr(c,"adaptive_terminal",False)
    treatment=getattr(c,"outcome_options",False)
    matrix=getattr(c,"paired_menu",False)
    revision=bool(getattr(c,"revisable_exchange",False))
    futures=bool(getattr(c,"future_exchange",False))
    if futures and not revision:raise ValueError("future policy without withdrawals")
    contested=getattr(c,"contested_window",False)
    if contested and (futures or not revision):raise ValueError("window mismatch")
    if revision!=(adaptive and treatment and matrix):
        raise ValueError("unbalanced closing protocol")
    frozen=json.loads((c.reference/"protocol.json").read_bytes())
    if (frozen["version"]!="paired-revision-65" or frozen["split"]!="train" or
        frozen["marginal"]!=sha(c.marginal) or frozen["time_policy"]!=sha(temporal) or
        frozen["actor"]!=sha(c.direct) or frozen["finish"]!=sha(c.finish) or
        frozen["weights"]!=sha(c.candidate) or frozen["preparation"]!=sha(c.transit)
        or frozen["solver"]!=c.budget or frozen["rivals"]!=[sha(r) for r in c.rivals]):
        raise ValueError("reference protocol changed")
    fitted=dict(reference=sha(c.reference/"protocol.json"))
    if getattr(c,"marginal",None) is not None:
        role=json.loads((c.marginal.parent/"summary.json").read_text())
        if (not revision or role["version"]!="conditional-effect-proposal-65" or
            not role["trial"] or role["sha"]!=sha(c.marginal) or role["bank"]!=bank.rules_hash):
            raise ValueError("unqualified alternative nominator")
        fitted.update(marginal=role["sha"],marginal_source=role["source"],
                      nominator=sha(Path(__file__).with_name("delay_rank.py")))
    if temporal is not None:
        policy=json.loads((temporal.parent/"summary.json").read_text())
        if (policy["version"]!="public-time-policy-60" or not policy["trial"] or
            policy["semantics"]!=sha(tab) or sha(temporal)!=policy["binary"]):
            raise ValueError("unqualified time policy")
        fitted.update(time_policy=policy["binary"],time_training=sha(temporal.parent/"summary.json"))
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    save(root/"protocol.json",dict(seed=c.seed,split="train" if train else "evaluation only",solver=c.budget,weights=sha(c.candidate),
         actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),version="paired-onpolicy-correction-77",student=sha(c.student),student_driver=sha(Path(__file__).with_name("neural_program.py")),preparation=sha(c.transit),parent=sha(c.learner/"summary.json"),**fitted,
         finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
         recipe=sha(c.cohort/"summary.json"),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
         scope="R65 revisable teacher on current student, matched with the identical unassisted prior student"))
    player=Tutor(c,bank,owner,mask,rivals.repeat(2))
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
    plan=np.concatenate(player.real_plan) if player.real_plan else np.empty((0,6),int)
    log=plan[plan[:,2]!=plan[:,3],:4].astype(np.int32)
    np.savez_compressed(root/"navigation.npz",both=plan)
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
    if not all(raw[i].get("intervention") for i in play) or any(
            raw[i].get("navigation") or raw[i].get("intervention") or raw[i].get("adaptation") for i in ctrl):
        raise ValueError("not isolated")
    head,ctx,entities,acts,logp=[np.concatenate(v) for v in zip(*player.lesson)]
    owner_id,turn,position,ec,ac,baseline,chosen,role=head[:,:8].T
    order=np.lexsort((position,owner_id))
    same_row=np.diff(owner_id[order])==0
    if (not mask[owner_id].all() or np.any(np.diff(position[order])[same_row]!=1) or
        np.any(np.diff(turn[order])[same_row]<0) or np.any((chosen<0)|(chosen>=ac)) or
        np.any((baseline<0)|(baseline>=ac)) or np.any((baseline!=chosen)&(role==0)) or
        np.any((role<0)|(role>3)) or sum(ac)!=len(acts) or sum(ec)!=len(entities)
        or not np.isfinite(ctx).all() or not np.isfinite(logp).all()):
        raise ValueError("broken pre-action sequence")
    changed=chosen!=baseline
    stages=np.full(c.count,-1,dtype="i4")
    first=order[changed[order]]
    if len(first):
        begin=first[np.r_[True, np.diff(owner_id[first])!=0]]
        stages[owner_id[begin]//2]=role[begin]
    path=root/"lesson.npz"
    np.savez_compressed(path,h=head,ctx=ctx,x=entities,y=acts,logp=logp,
              score=values.astype("f"),net=delta.astype("f"),first=stages)
    if (not np.array_equal(effects[:,:4],head[changed][:,[0,1,5,6]]) or
        int((role==3).sum())!=sum(raw[i]["intervention"]["accepted"]+
                 raw[i]["intervention"]["continued"] for i in play)):
        raise ValueError("transfer mismatch")
    same=~np.isin(play,owner_id[changed])
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    alignment=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    result=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),aligned_effect=stats(valid&alignment),active_effect=stats(valid&~same),
        unchanged_mismatch=int((valid&same&(delta!=0)).sum()),mulligan_difference=int((~alignment).sum()),
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=int(changed.sum()),
        touched=int((~same).sum()),generation=c.generation,projections=3,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]
    if (result["unknown"] or result["unchanged_mismatch"] or result["mulligan_difference"]):
        raise ValueError("unaligned pair")
    result["roles"]={str(k):dict(samples=int((role==k).sum()),edits=int((changed&(role==k)).sum()),
        starts=stats(valid&(stages==k))) for k in range(4)}
    altered=head[:,11]!=baseline
    overrule=altered&changed
    roll_back=overrule&(head[:,11]==chosen)
    if (head.shape[1]!=15 or np.any((head[:,11]<0)|(head[:,11]>=ac)) or
        np.any((head[:,12]<0)|(head[:,12]>=ac))):
        raise ValueError("student proposal capture failed")
    first_changes=first[np.r_[True,np.diff(owner_id[first])!=0]] if len(first) else first
    def group(indices):return stats(valid&np.isin(play,owner_id[indices]))
    result["corrections"]=dict(issued=int(altered.sum()),challenged=int(overrule.sum()),
          reverted=int(roll_back.sum()),redirected=int((overrule&~roll_back).sum()),
          first_student_changed=group(first_changes[altered[first_changes]]),
          first_restore=group(first_changes[roll_back[first_changes]]),
          first_anchor_changed=group(first_changes[~altered[first_changes]]))
    result["lesson"]=dict(rows=len(head),controls=player.controls-len(head),hash=sha(path),width=ctx.shape[1])
    result["trial"]=bool(result["all_effect"]["net"]>0)
    # Pilot labels are kept separate, not used as student features.
    save(root/"summary.json",result)
    print("LESSON",result["lesson"],result["all_effect"],result["roles"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","learner","transit"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--response",choices=("relay",),default="relay")
    p.add_argument("--time-policy",type=Path)
    p.add_argument("--adaptive-terminal",action="store_true")
    p.add_argument("--outcome-options",action="store_true")
    p.add_argument("--paired-menu",action="store_true")
    p.add_argument("--revisable-exchange",action="store_true")
    p.add_argument("--future-exchange",action="store_true")
    p.add_argument("--contested-window",action="store_true")
    p.add_argument("--marginal",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--student",type=Path,required=True)
    run(p.parse_args())
