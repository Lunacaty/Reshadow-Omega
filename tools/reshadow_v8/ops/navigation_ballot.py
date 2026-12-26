"""R51: does a plan become more valuable if future execution improves?

live: only the trial actor can perform a terminal proof in the physical game.
foresee: both physical actors can finish. Only the trial's three-world,
    six-policy ballot can also do so in the simulated continuations.
together: change both execution and anticipation vs frozen planning.
All variants use identical opening, opponent, deck order and paired prior.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,save,semantics,sha,game_stream
from open_league import ci
from projection_bundle import unpack
from development import Survey
from program_student import CAPSULE

VERSION="anticipating-execution-v1"

def run(c):
    train=c.mode=="collect"
    extension=getattr(c,"extension",None)
    if extension and c.scope!="live":raise ValueError("live execution study only")
    grid=272 if train else 392
    if c.count<2*grid or c.count%(2*grid):raise ValueError("incomplete ladder")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    enabled=np.zeros(len(owner),bool);enabled[play]=True
    exchange=False
    plan=np.full(len(owner),not exchange,bool)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    if sha(c.policy)!=CAPSULE:raise ValueError("wrong planning weights")
    with TemporaryDirectory(dir=root) as folder:
        model=unpack(c.policy,Path(folder),bank,revision="r63" if extension else "r50b")
        model.seed=c.seed;model.count=c.count;model.learn_live=False;model.test=True
        player=Survey(model,bank,tab,owner,plan,np.ones(len(owner),int))
    if not (player.stride==19 and player.arms==6 and player.harvest and not player.order):
        raise ValueError("expected frozen six member council")
    facts=json.loads((c.route/"summary.json").read_text())
    if not facts["trial"] or sha(c.weights)!=facts["binary"] or sha(c.route/"semantics.bin")!=sha(tab):
        raise ValueError("unqualified path prior")
    player.terminal_prior=c.weights
    player.terminal_budget=c.budget
    player.terminal_scope=c.scope
    condition={}
    if extension:
        learned=json.loads((extension.parent/"summary.json").read_text())
        if (not learned["trial"] or learned["version"]!="public-time-policy-60" or
            sha(extension)!=learned["binary"] or learned["semantics"]!=sha(tab)):
            raise ValueError("wrong temporal expert")
        player.time_policy=extension
        player.adaptive_terminal=True
        condition=dict(time_policy=learned["binary"],time_training=sha(extension.parent/"summary.json"))
    save(root/"protocol.json",dict(version="contingent-planning-63" if extension else VERSION,**condition,
              seed=c.seed,split="train" if train else "evaluation only",
              generation=c.generation,solver=c.budget,bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
              guide=sha(guide),policy=CAPSULE,opening="same",terminal_scope=c.scope,plan=c.mode,learn_live=False,
              adapter=sha(__file__),parent=CAPSULE,weights=sha(c.weights),driver=sha(__file__),
              planner=sha(Path(__file__).with_name("development.py")),
              capsule=sha(Path(__file__).with_name("projection_bundle.py")),
              engine=sha("bin/DeckSearch.dll"),count=c.count,bridge=sha("wave.py"),workers=c.workers,lanes=c.lanes,
              scope="public terminal prior, real game and/or intra-ballot with normal planning, extra compute measured"))
    def report(out,rows,done,n,t,phase="collect" if train else "eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers,snapshots=0))
        print("COMPARE",c.generation,c.mode,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=train,turn_options=True,turn_settle=True,turn_develop=True,
            turn_program=True,turn_demand=False,turn_exchange=True,turn_renew=True,
            turn_portfolio=True,turn_evidence=False,turn_credit=False,turn_common_prior=True)
    panel=player.starts.cpu().numpy()
    if ((panel[:,:2]<0).any() or not np.array_equal(panel[play,0],panel[ctrl,0])
            or (panel[ctrl,0]!=panel[ctrl,1]).any() or (not exchange and (panel[:,0]!=panel[:,1]).any())):raise ValueError("opening lock")
    tape=np.concatenate(player.trace)
    follow=np.concatenate(player.route_trace) if player.route_trace else np.empty((0,8),int)
    visits=np.concatenate(player.visits) if player.visits else np.empty((0,6),int)
    # A changed first move may stop a vote altogether. Compare actual turns,
    # menu decisions and selected indexes, not merely an advisory override.
    keep=[[] for _ in range(len(owner))]
    for game,turn,before,choice,alt,decision,_ in tape:
        keep[game].append((turn,choice,alt,decision))
    moved=np.zeros(len(owner),dtype=int)
    for a,b in zip(play,ctrl):
        moved[a]=int(keep[a]!=keep[b])
    np.savez_compressed(root/"moves.npz",openings=panel,tape=tape,continuation=follow,changed=moved,advice=visits)
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    cells=set();accepted=np.zeros(len(owner),int);offered=np.zeros(len(owner),int)
    incomplete=0
    for i,a,b in zip(ids,play,ctrl):
        x,y=raw[a],raw[b]
        if (x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
        for child in (a,b):
            reviews=raw[child]["ballot"]["reviews"]
            if reviews and not plan[child]:raise ValueError("unassigned ballot")
            incomplete+=sum(r["coverage"]!=3 for r in reviews)
            accepted[child]=sum(r["accept"] for r in reviews)
            offered[child]=len(reviews)
    if len(cells)!=2*grid or incomplete:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    altered=moved[play]>0
    rival=player.opponent.cpu().numpy()
    if not np.array_equal(rival[play],rival[ctrl]):raise ValueError("opponent mismatch")
    def stats(ix):
        use=ix&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),active_effect=stats(altered),unchanged_mismatch=int((valid&~altered&(delta!=0)).sum()),
        rivals=[stats(rival[play]==k) for k in range(4)],score_gain=float(delta[valid].mean()),
        gain_ci95=ci(delta[valid].tolist()),edits=int(moved.sum()),touched=int(altered.sum()),
        accepted=int(accepted[play].sum()),control_adopted=int(accepted[ctrl].sum()),
        offered=int(offered.sum()),incomplete=int(incomplete),solver=c.budget,mode=c.mode,generation=c.generation,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    hypothetical=c.scope in ("together","foresee")
    nav=[raw[k].get("navigation") for k in play]
    control=[raw[k].get("navigation") for k in ctrl]
    shadows=np.asarray([raw[k].get("shadow_navigation") or [0]*7 for k in play],dtype=int)
    if (not all(nav) or any(bool(x)!=(c.scope=="foresee" or bool(extension)) for x in control) or
        any(bool(raw[k].get("shadow_navigation"))!=hypothetical for k in play) or
        any(raw[k].get("shadow_navigation") is not None for k in ctrl)):
        raise ValueError("navigator role")
    if (any(x["held_checks"]<3*x["found"] for x in nav+control if x) or
        np.any(shadows[:,1]<3*shadows[:,2])):raise ValueError("projection check")
    def tally(xs):
        if not xs[0]:return {}
        return {k:sum(x[k] for x in xs) for k in xs[0]}
    s["navigated"]=tally(nav);s["control_nav"]=tally(control)
    fields=["attempts","held_checks","found","paths","nodes","issued","aborted"]
    s["projected"]=dict(zip(fields,shadows.sum(0).tolist()))
    if extension:
        calls=[raw[k].get("adaptation") for k in play]
        if not all(calls) or any(raw[k].get("adaptation") for k in ctrl):
            raise ValueError("cross-arm continuation")
        if any(d["checks"]!=3*d["proposed"] or d["supported"]!=3*d["accepted"]+2*d["two"]+d["one"] or
               d["frozen_comparisons"]!=d["conditional"] or d["frozen_would_fail"]>d["conditional"] for d in calls):
            raise ValueError("incomplete suffix inspection")
        s["adaptation"]=tally(calls)
        for k in ("accepted","conditional","renewed","aborted","frozen_would_fail"):
            s["adapt_"+k]=stats(np.asarray([d[k]>0 for d in calls]))
    if len(visits)!=s["navigated"]["issued"]+s["control_nav"].get("issued",0)+s["projected"]["issued"]+s.get("adaptation",{}).get("issued",0):
        raise ValueError("uncommitted projected proposal")
    s["scope"]=c.scope
    # Compare the earliest ballots while both real games have an identical
    # prefix. Any changed vote before the first real consultation is an
    # upstream change, not merely the navigator overriding the last action.
    decisions={}
    for i,slot,turn,base,played,_ in visits:
        if slot==0:decisions[i]=min(decisions.get(i,1000),turn)
    altered_before=np.zeros(c.count,bool);differ=np.zeros_like(altered_before)
    receipts=[]
    for i,a,b in zip(ids,play,ctrl):
        left=raw[a]["ballot"]["reviews"];right=raw[b]["ballot"]["reviews"]
        boundary=min(decisions.get(a,1000),decisions.get(b,1000))
        for l,r in zip(left,right):
            keys=("step","turn","initial","alternative")
            if any(l[x]!=r[x] for x in keys):break
            if l["program"]==r["program"]:continue
            differ[i]=True;altered_before[i]=l["turn"]<boundary
            receipts.append([int(a),int(b),l["turn"],l["step"],l["program"],r["program"],int(boundary)])
            break
    s["same_offer_revision"]=stats(differ)
    s["evidence_before_close"]=stats(altered_before)
    save(root/"first-vote.json",receipts)
    if not valid.all() or s["unchanged_mismatch"]:raise ValueError("unresolved or alignment drift")
    s["programs"]={name:np.bincount([b["program"] for i in group for b in raw[i]["ballot"]["reviews"]],
                                  minlength=6).tolist() for name,group in [("standard",ctrl),("pilot",play)]}
    s["trial"]=bool(train and valid.all() and not s["unchanged_mismatch"]
                    and delta.sum()>1.65*np.linalg.norm(delta))
    s["terminal"]=player.terminal.seal()
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"changed",s["edits"],"drift",s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"collect" if train else "eval")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","policy","weights"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","coupled"),required=True)
    p.add_argument("--route",type=Path,required=True)
    p.add_argument("--budget",type=int,required=True)
    p.add_argument("--scope",choices=("live","foresee","together"),required=True)
    p.add_argument("--extension",type=Path)
    run(p.parse_args())
