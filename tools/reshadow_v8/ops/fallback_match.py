"""R105: compare established R65 against the same player plus a bounded
continuation test after the core declines. Both pilots run on identical
natural openings and the same current-turn budget. Count future rollout
costs separately; do not present the candidate as a pure neural policy.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics
from open_league import ci
from intent_match import Match
def run(c):
    train=c.mode=="collect"
    race=bool(getattr(c,"reply_race",False))
    if c.budget!=12:raise ValueError("R65 budget")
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
    if not revision or futures or contested or c.marginal is None:
        raise ValueError("the current actor must be R65")
    frozen=json.loads((c.reference/"protocol.json").read_bytes())
    if (frozen["version"]!="paired-revision-65" or frozen["split"]!="train" or
        frozen["marginal"]!=sha(c.marginal) or frozen["time_policy"]!=sha(temporal) or
        frozen["actor"]!=sha(c.direct) or frozen["finish"]!=sha(c.finish) or
        frozen["weights"]!=sha(c.candidate) or frozen["preparation"]!=sha(c.transit)
        or frozen["solver"]!=c.budget or frozen["rivals"]!=[sha(r) for r in c.rivals]):
        raise ValueError("reference protocol changed")
    fitted=dict(session=sha(Path(__file__).with_name("intent_match.py")),reference=sha(c.reference/"protocol.json"))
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
         actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
         version="reply-race-117" if race else "fallback-bridge-105",preparation=sha(c.transit),parent=sha(c.learner/"summary.json"),**fitted,
         finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
         recipe=sha(c.cohort/"summary.json"),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
         scope="Both run R65. Only the challenger may propose a rescue after abstention.",
         horizon=3,additional_budget=4,opponent_closure_budget=4 if race else 0,proof_reader=sha(Path(__file__).with_name("patient_bridge.py"))))
    if not train:
        source=json.loads((c.qualifier/"summary.json").read_bytes());ref=json.loads((c.qualifier/"protocol.json").read_bytes())
        old=json.loads((root/"protocol.json").read_bytes())
        if (not source["trial"] or source["unknown"] or source["unchanged_mismatch"] or source["mulligan_difference"]
            or ref["split"]!="train" or ref["seed"]==c.seed or source["receipt"]!=sha(c.qualifier/"arena/games.jsonl")
            or any(ref[k]!=old[k] for k in ("actor","bank","version","weights","finish","marginal",
                 "time_policy","session","driver","engine","bridge","solver","rivals","nominator","preparation"))):
            raise ValueError("unqualified program")
    player=Match(c,bank,owner,np.ones_like(mask,dtype=bool),rivals.repeat(2))
    player.fallback_bridge=True;player.reply_race=race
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
    finalize(c,root,open_hands,log,games,t,player=player)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

def finalize(c,root,open_hands,log,games,t,player=None):
    """The outcome ledger is durable even if the learning-only feature buffer was lost."""
    train=c.mode=="collect"
    grid=272 if train else 392
    assignment=json.loads((root/"assignment.json").read_bytes())
    ids=np.arange(c.count)
    seat=(np.random.default_rng(c.seed+43117).permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat;ctrl=play^1
    if assignment!=dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()):
        raise ValueError("changed pair allocation")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    if sorted(raw)!=list(range(2*c.count)) or any(raw[i]["winner"]!=games[i,1] for i in raw):
        raise ValueError("unresolved ledger")
    if player is None and not train:
        raise ValueError("recovery supports extended training only")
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
    if not all(raw[i].get("rescue") for i in play) or any(raw[i].get("rescue") for i in ctrl):
        raise ValueError("wrong rescue arm")
    windows=[raw[i]["rescue"] for i in play]
    extra=[z["changed"] for z in windows]
    same=np.array(extra)==0
    if any(z["changed"]>z["queries"]+z["continued"] or z["changed"]<z["continued"] or
           z["held"]>z["changed"] or z["reviewed"]>z["queries"] for z in windows):
        raise ValueError("bad rescue receipt")
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    alignment=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    result=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),aligned_effect=stats(valid&alignment),active_effect=stats(valid&~same),
        unchanged_mismatch=int((valid&same&(delta!=0)).sum()),mulligan_difference=int((~alignment).sum()),
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=sum(extra),
        touched=int((~same).sum()),generation=c.generation,horizon=3,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]
    def totals(items):
        return {key:int(sum(q[key] for q in items)) for key in items[0] if key not in ("first","onset")}
    result["route"]=totals(windows)
    if getattr(c,"reply_race",False):
        if not all(0<=z["reply_witnesses"]<=z["reply_probes"]<=z["reply_windows"] and z["reply_paths"]<=4*z["reply_probes"] for z in windows):
            raise ValueError("unaccounted opponent reply")
    for k in ("held","continued","reviewed","dropped"):
        result[k]=stats(valid&np.array([z[k]>0 for z in windows]))
    for label,indices in (("controller",ctrl),("challenger",play)):
        data=[raw[i]["intervention"] for i in indices]
        if any(d["checks"]!=d["proposals"]*4 or d["accepted"]*2>d["evidence"] for d in data):
            raise ValueError("unverified proposed move")
        q=totals(data)
        if np.isin(log[:,0],indices).sum()!=q["accepted"]+q["continued"]+(sum(extra) if label=="challenger" else 0):
            raise ValueError("expenditure ledger disagrees with public actions")
        result[label]=q
        result[label+"_menus"]=totals([raw[i]["alternatives"] for i in indices])
        result[label+"_revision"]=totals([raw[i]["revision"] for i in indices])
    if not json.loads((root/"arena/design.json").read_bytes()).get("fallback_bridge"):
        raise ValueError("wrong controller")
    if train and player is not None:
        from patient_bridge import inspect_row
        h,g,x,y,xe,ye=[np.concatenate(u) for u in zip(*player.tape)]
        count=len(h)
        if (len(set(map(tuple,h[:,:2])))!=count or not np.isin(h[:,0],play).all() or
            h[:,3].sum()!=len(x) or h[:,4].sum()!=len(y) or
            count!=sum(len(raw[i].get("proof_table") or [])for i in play)):
            raise ValueError("invalid evidence index")
        rows=[raw[i]["proof_table"][j-1]for i,j in h[:,:2]]
        notes=np.array([row[:12] for row in rows],dtype="i4")
        if not np.array_equal(notes[:,[1,2,5,7,10]],h[:,[2,5,7,4,6]]):
            raise ValueError("challenge mismatched")
        blocks=[np.asarray(z[12:],"i4").reshape(-1,6) for z in rows]
        depth=np.array([inspect_row(q,b)for q,b in zip(notes,blocks,strict=True)],dtype="i2")
        edits=notes[:,5]>=0
        if (edits.sum()!=sum(extra) or count!=result["route"]["queries"]+result["route"]["continued"]
             or not np.array_equal(np.bincount(h[edits,0]//2,minlength=c.count),extra)):
            raise ValueError("actual exposure mismatch")
        for k in (1,2,3):
            groups=np.unique(h[depth==k,0]//2)
            result["turn"+str(k)]=stats(valid&np.isin(ids,groups))
        np.savez_compressed(root/"evidence.npz",notes=notes,panel=np.concatenate(blocks),score=values,span=depth)
        np.savez_compressed(root/"packets.npz",h=h,g=g,x=x,y=y,xe=xe,ye=ye)
        result["tape"]=dict(packets=sha(root/"packets.npz"),outcomes=sha(root/"evidence.npz"))
    if not train and any(d.get("proof_table") for d in raw.values()):
        raise ValueError("training evidence leaked into held split")
    if not train and any(d.get("trial_menu") for d in raw.values()):
        raise ValueError("evaluation material leak")
    if (result["unknown"] or result["unchanged_mismatch"] or result["mulligan_difference"]):
        raise ValueError("unaligned second question")
    result["trial"]=bool(train and delta.sum()>1.65*np.linalg.norm(delta) and
              sum(v["net"]<0 for v in result["rivals"])<=1)
    if player is None:
        result["recovered"]=dict(fresh_games=0,raw_results=True,auxiliary_tape=False,harness=sha(__file__))
    save(root/"summary.json",result)
    print("FALLBACK",result["route"],result["all_effect"],flush=True)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","learner","transit"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--response",choices=("relay",),default="relay")
    p.add_argument("--time-policy",type=Path)
    p.add_argument("--adaptive-terminal",action="store_true")
    p.add_argument("--reply-race",action="store_true")
    p.add_argument("--outcome-options",action="store_true")
    p.add_argument("--paired-menu",action="store_true")
    p.add_argument("--revisable-exchange",action="store_true")
    p.add_argument("--future-exchange",action="store_true")
    p.add_argument("--contested-window",action="store_true")
    p.add_argument("--marginal",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--qualifier",type=Path)
    p.add_argument("--reference",type=Path,required=True)
    run(p.parse_args())
