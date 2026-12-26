"""R58: compare paired, object-preserving resource trials to a frozen R55.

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
        self.real_plan=[]
        self.test_reserve=True

    def __call__(self,step,header,slab,e,a):
        changed=len(self.choices)
        answer=super().__call__(step,header,slab,e,a)
        h=header
        choices=(h[:,7]==3)&(h[:,3]>1)
        if np.any(choices & ~self.active[h[:,0]]):
            raise ValueError("unauthorized strategic actor")
        # Match records a row only for a voluntary, validated navigation
        # step, not for a forced action or an opponent. Keep that order.
        if len(self.choices)>changed:
            rows=self.choices[-1]
            role=h[(h[:,7]>0)&(h[:,3]>1),7]
            if not len(rows)==len(role):raise ValueError("misaligned transit offer")
            self.real_plan.append(rows[role==3])
        return answer

def run(c):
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
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    save(root/"protocol.json",dict(seed=c.seed,split="train" if train else "evaluation only",solver=c.budget,weights=sha(c.candidate),
         actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),version="paired-resource-reclaim-58",preparation=sha(c.transit),parent=sha(c.learner/"summary.json"),
         finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
         recipe=sha(c.cohort/"summary.json"),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
         scope="both E363, only learner evaluates additional resource claims"))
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
    earlier=[raw[j].get("demand") for j in play]
    if not all(nav) or not all(control) or not all(earlier) or any(raw[j].get("demand") for j in ctrl):
        raise ValueError("resource role")
    transit=[raw[j].get("transit") for j in range(len(owner))]
    if not all(transit) or any(v["checks"]<3*v["accepted"] for v in transit):
        raise ValueError("common R55")
    subtotal={k:int(sum(d[k] for d in earlier)) for k in earlier[0]}
    if (subtotal["checks"]<3*subtotal["issued"] or subtotal["saved"]<2*subtotal["issued"]
        or subtotal["confirmed"]<2*subtotal["issued"]):
        raise ValueError("unproved resource intervention")
    result["demand"]=subtotal
    for key in ("blocked","released","continued","pairs","far","superseded"):
        result["actual_"+key]=stats(valid&np.array([k[key]>0 for k in earlier]))
    result["control_navigator"]={k:int(sum(d[k] for d in control)) for k in control[0]}
    result["navigated"]={k:int(sum(d[k] for d in nav)) for k in nav[0]}
    if any(x["held_checks"]<3*x["found"] for x in nav+control):raise ValueError("projection check")
    claimed=np.concatenate(player.choices) if player.choices else np.empty((0,6),dtype=int)
    np.savez_compressed(root/"navigation.npz",all=claimed,preparation=plan)
    touched=np.array([z["issued"]>0 for z in earlier])
    result["claimed"]=stats(valid&touched)
    result["changed_nonwins"]=int((valid&~same&(values[:,0]<1.)).sum())
    result["trial"]=bool(train and subtotal["released"]>=2 and delta.sum()>1.65*np.linalg.norm(delta) and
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
    save(root/"summary.json",result);print("SEALED",result["all_effect"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","learner","transit"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--response",choices=("relay",),default="relay")
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    run(p.parse_args())
