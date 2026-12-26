"""Natural C1 self-play, opposed by a frozen public league.

A training pair is the current player with and without the planning
controller. A direct evaluation pair is the current student against the
immutable direct baseline. A coupled evaluation gives both the planner
and compares only the learned update. All use the same opening decision
and normal shuffle. There is no deck- or card-conditioned steering.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,os
import numpy as np
import torch
from wave import V8RuleBank,save,semantics,sha,game_stream
from open_league import ci
from projection_bundle import unpack
from development import Survey
from program_student import VERSION,Student,load,CAPSULE

def run(c):
    stream=game_stream
    delayed=c.mode=="delayed"
    timing=c.mode=="timing"
    reconsider=c.mode=="reconsider"
    if reconsider:
        if c.student:raise ValueError("follow-up uses the original policy")
        c.student=c.policy
    elif not c.student:raise ValueError("missing student")
    train=c.mode=="collect" or delayed
    intervene=c.mode=="intervene"
    compiled=c.mode=="compiled" or intervene
    effect=getattr(c,"effect",None)
    if effect and c.mode!="compiled":raise ValueError("effect must be evaluated with compiled policy")
    if effect:effect=effect.resolve()
    if compiled or reconsider:
        # The E291 capsule must still load through its pinned R40 runtime.
        # Use the R42 direct-commit wire for BOTH physical evaluation arms.
        if not c.runtime or not c.runtime.is_absolute():raise ValueError("compiled runtime")
        for k in ("job","out","student","bank","policy"):
            setattr(c,k,getattr(c,k).resolve())
    grid=272 if train or intervene else 392
    if c.count<2*grid or c.count%(2*grid):raise ValueError("incomplete ladder")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    enabled=np.zeros(len(owner),bool);enabled[play]=True
    plan=enabled.copy() if train or compiled else np.full(len(owner),c.mode=="coupled",bool)
    if train:enabled[:]=True
    if intervene:enabled[:]=True;plan[:]=True
    if timing or reconsider:plan[:]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    if sha(c.policy)!=CAPSULE:raise ValueError("wrong planning weights")
    with TemporaryDirectory(dir=root) as folder:
        model=unpack(c.policy,Path(folder),bank)
        model.seed=c.seed;model.count=c.count;model.learn_live=train;model.test=not train
        player=Survey(model,bank,tab,owner,plan,np.ones(len(owner),int))
    if delayed:
        from offer_window import LaterOffer
        player.offer_window=LaterOffer(c.seed,play,len(owner))
    if compiled:
        from commit_policy import DirectProgram, VERSION as version
        if intervene:
            from commit_intervention import Intervention
            player.direct_program=Intervention(c.student,bank,play,c.seed)
        elif effect:
            from commit_effect import PairedProgram
            player.direct_program=PairedProgram(c.student,bank,effect)
        else:player.direct_program=DirectProgram(c.student,bank)
        meta=dict(code=sha(Path(__file__).with_name("commit_policy.py")))
    if compiled or reconsider:
        if reconsider:
            version="reconsider-once-v1"
            player.reconsider=True
            meta=dict(code=sha(c.runtime/"bin/DeckSearch.dll"))
        # The original transport rejects direct programs. Load the matching
        # runtime transport separately, after validating the R40 weights.
        import importlib.util
        bridge=importlib.util.spec_from_file_location("program_wire", c.runtime/"wave.py")
        wire=importlib.util.module_from_spec(bridge)
        bridge.loader.exec_module(wire)
        stream=wire.game_stream
        os.chdir(c.runtime)
        os.environ["PATH"]=str(c.runtime/"bin")+os.pathsep+os.environ["PATH"]
    elif timing:
        from consultation import TimingTrial
        version="paired-consultation-v1"
        player.timing_trial=TimingTrial(c.student,bank,play,len(owner))
        meta=dict(code=sha(Path(__file__).with_name("consultation.py")))
    else:
        version=VERSION
        adapter,meta=load(c.student,bank,"cuda")
        if meta["generation"]!=c.generation-int(train):raise ValueError("unclear learner")
        player.coach=Student(adapter,len(owner),player.stride,enabled,train)
    save(root/"protocol.json",dict(version=version,seed=c.seed,split="train" if train or intervene else "evaluation only",
              generation=c.generation,solver=0,bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
              guide=sha(guide),policy=CAPSULE,opening="direct",plan=c.mode,learn_live=train,
              adapter=meta["code"],parent=sha(c.student),weights=sha(c.student),driver=sha(__file__),
              planner=sha(Path(__file__).with_name("development.py")),
              capsule=sha(Path(__file__).with_name("projection_bundle.py")),
              engine=sha("bin/DeckSearch.dll"),count=c.count,bridge=sha("wave.py"),workers=c.workers,lanes=c.lanes,
              intervention=sha(Path(__file__).with_name("commit_intervention.py")) if intervene else None,
              effect=sha(effect) if effect else None,
              schedule=sha(Path(__file__).with_name("offer_window.py")) if delayed else None,
              scope=("Full E291 both sides, one additional chance after a rejection on active only." if reconsider else
                     "E291 first eligible vs next in the first contested turn, one vote per game." if timing else
                     "One later proposal in a turn, paired against the same direct player." if delayed else
                     "Single randomized program. Frozen C2 before and after on both sides." if intervene else
                     "C2 direct program vs frozen direct. No simulated worlds." if compiled else
                     "C1 played programs. No separate tactical solver. Same opening and same direct closing.")))
    def report(out,rows,done,n,t,phase="collect" if train else "eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers,snapshots=c.generation-int(train)))
        print(version,c.generation,c.mode,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=train or intervene,turn_options=True,turn_settle=True,turn_develop=True,
            turn_program=True,turn_demand=False,turn_exchange=True,turn_renew=True,
            turn_portfolio=True,turn_evidence=False,turn_credit=False,turn_common_prior=c.mode=="coupled" or timing or reconsider)
    panel=player.starts.cpu().numpy()
    if ((panel[:,:2]<0).any() or not np.array_equal(panel[play,0],panel[ctrl,0])
            or (panel[:,0]!=panel[:,1]).any()):raise ValueError("opening lock")
    tape=np.concatenate(player.trace)
    follow=np.concatenate(player.route_trace) if player.route_trace else np.empty((0,8),int)
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    if compiled:
        selected=np.zeros(6,int)
        moved=np.zeros(len(owner),int)
        for key,game in raw.items():
            for choice in game["ballot"].get("commits") or []:
                if not enabled[key]:raise ValueError("control used selector")
                selected[choice["program"]]+=1
                moved[key]+=choice["program"]%2
        if selected.sum()!=sum(len(x) for x in player.queries) or not selected.sum():
            raise ValueError("lost direct decisions")
        if len(follow):
            if follow[:,1].any():raise ValueError("unexpected simulation")
            np.add.at(moved,follow[:,0],follow[:,4]!=follow[:,5])
    elif timing or reconsider:moved=np.zeros(len(owner),int)
    else:moved=player.coach.changed.cpu().numpy()
    if moved[~enabled].any():raise ValueError("untreated action drift")
    np.savez_compressed(root/"moves.npz",openings=panel,tape=tape,continuation=follow,changed=moved)
    cells=set();accepted=np.zeros(len(owner),int);offered=np.zeros(len(owner),int)
    retried=np.zeros(len(owner),bool)
    adopted=np.zeros(len(owner),bool)
    incomplete=0
    for i,a,b in zip(ids,play,ctrl):
        x,y=raw[a],raw[b]
        if (x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
        for child in (a,b):
            reviews=raw[child]["ballot"]["reviews"]
            if reconsider:
                for prior,now in zip(reviews,reviews[1:]):
                    if now["turn"]==prior["turn"]:
                        if child!=a or retried[child] or prior["accept"] or now["step"]<=prior["step"]:
                            raise ValueError("extra consultation outside one rejected offer")
                        retried[child]=True
                        adopted[child]=bool(now["accept"])
            if compiled and reviews:raise ValueError("unexpected vote")
            if reviews and not plan[child]:raise ValueError("unassigned ballot")
            incomplete+=sum(r["coverage"]!=3 for r in reviews)
            accepted[child]=sum(r["accept"] for r in reviews)
            offered[child]=len(reviews)
    if len(cells)!=2*grid or incomplete:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    altered=((accepted[play]>0)|(accepted[ctrl]>0)) if train or timing else (moved[play]>0)
    if reconsider:altered=adopted[play]
    if intervene:
        if not valid.all():raise ValueError("unresolved interventions")
        altered,experiment=player.direct_program.seal(root,raw,tape,delta)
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
        offered=int(offered.sum()),incomplete=int(incomplete),solver=0,mode=c.mode,generation=c.generation,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    if train:
        s["teacher"]=player.student.seal(root,raw,owner,ctrl)
        s["reference"]=player.coach.seal(root)
    if len(follow):s["harvest"]=player.route.seal(root)
    s["terminal"]=player.terminal.seal()
    if compiled:
        s.update(programs=selected.tolist(),committed=int(selected[1:].sum()),queries=int(selected.sum()))
    if intervene:s["experiment"]=experiment
    if delayed:
        s["window"]=player.offer_window.seal(root,offered)
        if s["unchanged_mismatch"]:raise ValueError("drift without a later plan")
    if timing or reconsider:
        if timing:s["window"]=player.timing_trial.seal(root,offered,tape)
        if reconsider:
            s["window"]=dict(extra=int(retried.sum()),adopted=int(adopted.sum()),
                             active_calls=int(offered[play].sum()),control_calls=int(offered[ctrl].sum()))
        s["edits"]=int((tape[:,2]!=tape[:,3]).sum())+sum(
            r["program"]%2 for row in raw.values() for r in row["ballot"]["reviews"])
        if s["unchanged_mismatch"]:raise ValueError("unaltered timing drift")
    if (c.mode=="direct" or compiled) and s["unchanged_mismatch"]:raise ValueError("unchanged policy drift")
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"changed",s["edits"],"drift",s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"collect" if train else "eval")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","policy"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--student",type=Path)
    for k in ("generation","seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct","coupled","compiled","intervene","delayed","timing","reconsider"),required=True)
    p.add_argument("--runtime",type=Path)
    p.add_argument("--effect",type=Path)
    run(p.parse_args())
