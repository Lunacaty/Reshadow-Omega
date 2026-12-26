"""R55: compare carried neural options with the same terminal search on both sides.

Both physical players already own R50 on their seats. A candidate can
intervene earlier only after simulating a full reply and a terminal on one or
two further turns. Neither an adjudication heuristic nor a card code enters the
proposal. Actual wins and losses against the paired direct+R50 baseline
determine promotion.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics
from open_league import ci
from navigator_match import Match as Direct

class Match(Direct):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,np.ones_like(active),rivals)
        self.active=active
        self.transit_prior=c.transit;self.terminal_scope=c.response
        self.time_policy=getattr(c,"time_policy",None)
        self.adaptive_terminal=getattr(c,"adaptive_terminal",False)
        self.outcome_options=getattr(c,"outcome_options",False)
        self.paired_menu=getattr(c,"paired_menu",False)
        self.revisable_exchange=bool(getattr(c,"revisable_exchange",False))
        self.future_exchange=bool(getattr(c,"future_exchange",False))
        self.contested_window=bool(getattr(c,"contested_window",False))
        self.proposer=None
        if getattr(c,"marginal",None) is not None:
            from delay_rank import model
            self.proposer=model(c.marginal)
        self.collect_trials=c.mode=="collect" and self.outcome_options
        self.tape=[]
        self.real_plan=[]

    def compare_proposal(self,h,slab,e,a,k,uid,raw,pad,base,play,use):
        # Only the active seat with no current terminal line can ask.
        # The live program state is updated once, with the actual answer.
        alternative=raw.masked_fill(pad,-torch.inf).scatter(1,base[:,None],-torch.inf).argmax(1)
        if self.proposer is not None:
            from delay_rank import recommend
            alternative=recommend(self.proposer,h,slab,e,a,k,base,pad)
        proposed_by_prior=None
        if hasattr(self,"prioritize"):
            alternative,proposed_by_prior=self.prioritize(h,slab,e,a,k,uid,pad,base,alternative)
        proposals=torch.stack((base,alternative),1).int().cpu().numpy()
        rows=k.cpu().numpy()
        want=self.active[h[rows,0]] & (h[rows,5]<0)
        if proposed_by_prior is not None:want &= proposed_by_prior
        request=np.full((len(h),2),-1,dtype="<i4")
        request[rows[want]]=proposals[want]
        response=self.compare(request)
        self.changed_options=response[:,0]>=0
        if proposed_by_prior is not None:self.considered(h,rows,request,response)
        if self.collect_trials:
            j=np.flatnonzero(response[:,1]>0)
            if len(j):
                # Keep actor-visible arrays only. The independent outcome
                # labels are joined once the whole paired run has sealed.
                gid=h[j,0];ne=h[j,2];na=h[j,3]
                key=np.stack((gid,response[j,1],h[j,4],ne,na,request[j,0],request[j,1],response[j,0]),1)
                data=slab.numpy()[j];start=16+52*e;end=start+172*a
                x=data[:,16:start].reshape(-1,e,52)[np.arange(e)[None,:]<ne[:,None]]
                y=data[:,start:end].reshape(-1,a,172)[np.arange(a)[None,:]<na[:,None]]
                extra=data[:,end:end+24*(e+a)].reshape(-1,e+a,24)
                xe=extra[:,:e][np.arange(e)[None,:]<ne[:,None]]
                ye=extra[:,e:][np.arange(a)[None,:]<na[:,None]]
                self.tape.append((key.astype("i4"),data[:,:16].astype("f2"),x.astype("f2"),
                                  y.astype("f2"),xe.astype("f2"),ye.astype("f2")))
        sent=torch.as_tensor(response[rows,0].copy(),device=play.device,dtype=torch.long)
        return torch.where(sent>=0,sent,play),use|(sent>=0)

    def save_tape(self,root,raw,expected):
        if not self.tape or not self.collect_trials:raise ValueError("missing training contrasts")
        h,g,x,y,xe,ye=[np.concatenate(r) for r in zip(*self.tape)]
        labels=np.asarray([raw[j]["experiments"][i-1] for j,i in h[:,:2]],dtype="i4")
        if (len(h)!=expected or len(np.unique(h[:,:2],axis=0))!=len(h)
            or np.any(h[:,5]!=labels[:,2]) or np.any(h[:,4]<=labels[:,3])
            or np.any(np.where(labels[:,-1]>0,labels[:,3],-1)!=h[:,7])
            or not self.active[h[:,0]].all() or len(x)!=h[:,3].sum() or len(y)!=h[:,4].sum()):
            raise ValueError("misaligned counterfactual receipt")
        path=root/"opportunities.npz"
        entries={}
        if self.paired_menu:
            alternatives=[raw[j]["trial_menu"][i-1] for j,i in h[:,:2]]
            count=np.asarray(list(map(len,alternatives)),dtype="i4")
            menu=np.concatenate([np.asarray(q,dtype="i4") for q in alternatives])
            start=count.cumsum()-count
            if (np.any(count<2) or np.any(labels[:,10]>=count) or np.any(menu[:,0]>=np.repeat(h[:,4],count))
                    or np.any(menu[start,0]!=h[:,5]) or np.any(menu[start,1]!=0)
                    or np.any(menu[start+labels[:,10],:2]!=labels[:,3:5])
                    or menu.shape[1]!=4 or menu[:,2:].min()<-1 or menu[:,2:].max()>2):
                raise ValueError("unmatched legal menu")
            entries=dict(menu=menu,size=count)
        np.savez_compressed(path,h=h,g=g,x=x,y=y,xe=xe,ye=ye,labels=labels,**entries)
        return dict(sha=sha(path),rows=len(h),source="paired worlds after actual nomination",
                    pairs=int(len(np.unique(h[:,0]//2))),different=int((labels[:,5]!=labels[:,6]).sum()))

    def __call__(self,step,header,slab,e,a):
        changed=len(self.choices)
        self.changed_options=None
        answer=super().__call__(step,header,slab,e,a)
        h=header
        choices=(h[:,7]==2)&(h[:,3]>1)
        if np.any(choices & ~self.active[h[:,0]]):
            raise ValueError("unauthorized strategic actor")
        # Match records a row only for a voluntary, validated navigation
        # step, not for a forced action or an opponent. Keep that order.
        if len(self.choices)>changed:
            rows=self.choices[-1]
            issued=h[:,7].copy()
            # In a paired adaptive match role 2 on the incoming header can
            # also denote R61. Only post-nomination interventions are
            # exclusive to the challenger. Keep a shared suffix out of
            # the exchange tally even if R61 changed the direct decision.
            if self.revisable_exchange:issued[issued==2]=1
            if self.changed_options is not None:issued[self.changed_options]=2
            role=issued[(issued>0)&(h[:,3]>1)]
            if not len(rows)==len(role):raise ValueError("misaligned transit offer")
            self.real_plan.append(rows[role==2])
        return answer

def run(c,runner=Match):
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
    fitted=dict(getattr(c,"policy_data",{}))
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
         actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),version=c.study_id if hasattr(c,"study_id") else "contested-window-69" if contested else "public-future-policy-67" if futures else "paired-revision-65" if revision else "paired-menu-64" if matrix else "paired-outcome-62" if treatment else "paired-adaptive-61" if adaptive else "paired-time-60" if temporal else "paired-command-55",preparation=sha(c.transit),parent=sha(c.learner/"summary.json"),**fitted,
         finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
         recipe=sha(c.cohort/"summary.json"),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
         scope=c.study_scope if hasattr(c,"study_scope") else "E389 both; after actual hand changes compare four roles with re-solving by both parties" if contested else
               "E389 both; only challenger may reserve a resource that will change after the current move" if futures else
               "E389 both; challenger can propose paired exchanges and withdraw plans after new information" if revision else
               "both E260 with R50; paired full-game comparison after reference" if treatment else
               "both E260 with R50; challenger can condition suffix on new observations" if adaptive else
               "both E260 with R50; only challenger can forecast full reply"))
    player=runner(c,bank,owner,mask,rivals.repeat(2))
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
    control=[raw[j].get("navigation") for j in ctrl]
    earlier=[raw[j].get("transit") for j in play]
    if not all(nav) or not all(control) or not all(earlier) or any(raw[j].get("transit") for j in ctrl):
        raise ValueError("navigation role")
    if any(x["checks"]<3*x["accepted"] for x in earlier):
        raise ValueError("preparation validation")
    result["preparation"]={k:int(sum(d[k] for d in earlier)) for k in earlier[0]}
    switching=bool(getattr(player,"paired_switchback",False))
    if switching:
        studies=[raw[j]["switchback"] for j in play]
        result.update(player.certify(root,raw,log,play,ctrl,valid,stats,train))
        stat={"reserved":0,"accepted":0}
    elif treatment:
        studies=[raw[j].get("intervention") for j in play]
        if not all(studies) or any(raw[j].get("intervention") for j in ctrl):
            raise ValueError("misrouted option policy")
        if any(d["checks"]!=4*d["proposals"] or d["evidence"]<2*d["accepted"] for d in studies):
            raise ValueError("incomplete comparisons")
        stat=result["intervention"]={k:int(sum(d[k] for d in studies)) for k in studies[0]}
        same_starts=0
        if contested:
            visits=[raw[j]["window"] for j in play]
            if not all(visits) or any(raw[j].get("window") for j in ctrl):raise ValueError("unassigned query")
            detail=result["window"]={k:int(sum(d[k] for d in visits)) for k in visits[0]}
            if (detail["calls"]!=stat["queries"] or detail["calls"]!=detail["appeared"]+detail["changed"]
                or detail["simulations"]!=stat["rollouts"] or
                detail["owner"]+detail["opponent"]>detail["attempted"]):raise ValueError("incomplete inner policies")
            for field in ("calls","appeared","changed","owner","opponent"):
                result["window_"+field]=stats(valid&np.array([d[field]>0 for d in visits]))
        if futures:
            legs=[raw[j]["futures"] for j in play]
            if not all(legs) or any(raw[j].get("futures") for j in ctrl):raise ValueError("future role")
            letter=result["futures"]={k:int(sum(d[k] for d in legs)) for k in legs[0]}
            same_starts=letter['unchanged_first']
            if (same_starts>letter["issued"] or letter["issued"]!=stat["reserved"] or
                letter["triggered"]!=letter["created"]+letter["repriced"] or
                letter["triggered"]>stat["continued"] or
                letter["triggered"]+letter["passed"]+letter["superseded"]>letter["issued"] or
                letter["productive"]*2+letter["elided"]!=letter["comparisons"]*2 or
                letter["comparisons"]!=4*stat["queries"]):raise ValueError("misaligned transaction")
            for field in ("issued","unchanged_first","triggered","repriced","created"):
                result["future_"+field]=stats(valid&np.array([q[field]>0 for q in legs]))
        if len(log)!=stat["accepted"]+stat["continued"]-same_starts:raise ValueError("uncommitted treatment")
        for key in ("accepted","reserved","continued"):
            result["outcome_"+key]=stats(valid&np.array([d[key]>0 for d in studies]))
        if matrix:
            menus=[raw[j]["alternatives"] for j in play]
            result["menu"]={k:int(sum(d[k] for d in menus)) for k in menus[0]}
            if (result["menu"]["sets"]!=stat["queries"] or
                result["menu"]["episodes"]!=2*result["menu"]["variants"] or
                any(raw[j].get("alternatives") for j in ctrl)):
                raise ValueError("incomplete option comparisons")
            for k in ("extended","beyond","timing_changed"):
                result["menu_"+k]=stats(valid&np.array([m[k]>0 for m in menus]))
        if train:result["tape"]=player.save_tape(root,raw,stat["queries" if matrix else "proposals"])
        elif any(r.get("experiments") is not None or r.get("trial_menu") is not None for r in raw.values()):
            raise ValueError("evaluation must not emit fitting targets")
    if adaptive:
        visits=[raw[j].get("adaptation") for j in play]
        base_visits=[raw[j].get("adaptation") for j in ctrl]
        if not all(visits) or (not all(base_visits) if revision else any(base_visits)):
            raise ValueError("contingent comparison isolation")
        if revision:
            if any(raw[j].get("revision") for j in ctrl):
                raise ValueError("unassigned early planning")
            stats_rev=[raw[j]["revision"] for j in play]
            result["control_adaptation"]={k:int(sum(d[k] for d in base_visits)) for k in base_visits[0]}
            info=result["revision"]={k:int(sum(d[k] for d in stats_rev)) for k in stats_rev[0]}
            if (info["review_worlds"]!=3*info["reviews"] or info["reviews"]!=info["renewed"]+info["withdrawn"]
                or info["confirmed"]!=stat["reserved"] or info["changes"]!=stat["accepted"]):
                raise ValueError("invalid exchange record")
            for field in ("accepted","observed","renewed","withdrawn","queries","confirmed"):
                result["revision_"+field]=stats(valid&np.array([q[field]>0 for q in stats_rev]))
        for d in visits+(base_visits if revision else []):
            if (d["checks"]!=3*d["proposed"] or d["accepted"]+d["none"]+d["one"]+d["two"]!=d["proposed"] or
                 3*d["accepted"]+d["one"]+2*d["two"]!=d["supported"] or d["accepted"]<d["conditional"]):
                raise ValueError("incomplete public continuation")
        result["adaptation"]={k:int(sum(d[k] for d in visits)) for k in visits[0]}
        for key in ("accepted","conditional","renewed","aborted","mixed"):
            result["adapt_"+key]=stats(valid&np.array([d[key]>0 for d in visits]))
    if temporal is not None:
        timed=[raw[j].get("temporal") for j in play]
        if not all(timed) or (not revision and any(raw[j].get("temporal") for j in ctrl)):
            raise ValueError("time policy isolation")
        result["temporal"]={k:int(sum(d[k] for d in timed)) for k in timed[0]}
        for key in ("postponed","changed","early","prevented"):
            result["time_"+key]=stats(valid&np.array([d[key]>0 for d in timed]))
    if c.response=="relay":
        rate=result["preparation"]
        if rate["gain_worlds"]<2*rate["accepted"]:raise ValueError("missing comparative outcomes")
        if rate["late"]+rate["early"]!=rate["applied"]:raise ValueError("option accounting")
        if rate["check_again"]!=rate["renew"]+rate["veto_new"]:raise ValueError("option revalidation")
        result["advanced"]=stats(valid&np.array([k["late"]>0 for k in earlier]))
        result["vetoed"]=stats(valid&np.array([k["veto_new"]>0 for k in earlier]))
    result["control_navigator"]={k:int(sum(d[k] for d in control)) for k in control[0]}
    result["navigated"]={k:int(sum(d[k] for d in nav)) for k in nav[0]}
    if any(x["held_checks"]<3*x["found"] for x in nav+control):raise ValueError("projection check")
    claimed=np.concatenate(player.choices) if player.choices else np.empty((0,6),dtype=int)
    np.savez_compressed(root/"navigation.npz",all=claimed,preparation=plan)
    touched=np.array([z["issued" if switching else "accepted"]>0 for z in (studies if treatment else visits if adaptive else earlier)])
    result["claimed"]=stats(valid&touched)
    result["changed_nonwins"]=int((valid&~same&(values[:,0]<1.)).sum())
    result["trial"]=bool(train and delta.sum()>1.65*np.linalg.norm(delta) and
              sum(v["net"]<0 for v in result["rivals"])<=1)
    turns=np.full(len(owner),20000,dtype=int)
    np.minimum.at(turns,log[:,0],log[:,1])
    first=turns[play];first[first==20000]=-1
    result["changed_after"]={"held":stats((~same)&(first>0)&(first<=4)),
                  "recent":stats((~same)&(first>=5))}
    result["decisions"]=len(plan)
    result["first"]={str(n):stats(valid&(first==n)) for n in np.unique(first)}
    keys=set((int(a),int(b)) for a,b in log[:,:2])
    spans=np.bincount([k[0] for k in keys],minlength=len(owner))[play]
    result["multiturn"]=stats(valid&(spans>=2))
    if result["unknown"] or result["mulligan_difference"] or result["unchanged_mismatch"]:
        raise ValueError("invalid matched decisions")
    if hasattr(player,"receipt"):result["priority"]=player.receipt(root)
    if getattr(c,"explore",False):result["trial"]=False
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)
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
    run(p.parse_args())
