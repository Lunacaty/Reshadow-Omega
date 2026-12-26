"""Independent 14x14 test after freezing both neural policy and route admissions."""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import game_stream,V8RuleBank,semantics,save,sha
from public_bundle import load
from open_league import ci
from program_player import ProgramPlayer,ARMS
from contract_grid import arguments

def run(c):
    saved=json.loads((c.grid/"protocol.json").read_text())
    result=json.loads((c.grid/"summary.json").read_text())
    candidate=result["nominated"]
    if not (saved["split"]=="train" and saved["actor"]==sha(c.direct) and
            saved["network"]==sha(c.values) and saved["close"]==sha(c.finish) and
            saved["online"]==sha(Path(__file__).with_name("program_player.py")) and
            candidate in (3,4,5) and result["unknown"]==0 and result["choice"]["lower"]>0):
        raise ValueError("no sealed student")
    if c.count%784:raise ValueError("crossover incomplete")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+79319)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    arm=np.zeros(len(owner),int);arm[play]=candidate
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    actor=ProgramPlayer(c,bank,owner,arm)
    save(root/"protocol.json",dict(seed=c.seed,split="evaluation only",solver=0,
          weights=load(c.direct,"cpu")["provenance"]["init"],actor=sha(c.direct),bank=bank.rules_hash,
          assignment=sha(root/"assignment.json"),candidate=sha(c.values),grid=sha(c.grid/'summary.json'),choice=candidate,finish=sha(c.finish),driver=sha(__file__),
          implementation=sha(Path(__file__).with_name("program_player.py")),
          engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
          scope="neural action and complete suffix vs E260; no solver, shared G81 opening and opponent"))
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=6,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("PLAN-DUEL",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            actor,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=False)
    log,file=actor.archive(root)
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    cells=set()
    for a,b,i in zip(play,ctrl,ids):
        x,y=raw[a],raw[b]
        if (x["ballot"]["reviews"] or y["ballot"]["reviews"] or x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=784:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    if ((both==-1).any() or (log["opening"][play]<0).any() or
           (log["opening"][play]!=log["opening"][ctrl]).any()):raise ValueError("unresolved origin")
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    edits=log["edits"]
    changed=edits[:,0].astype(int)
    first=np.isin(play,changed[edits[:,4]==0]);later=np.isin(play,changed[(edits[:,4]>0)&(edits[:,1]>edits[:,5])])
    touched=np.isin(play,changed)
    if not np.isin(changed,play).all() or np.any(~touched&(delta!=0)):
        raise ValueError("unknown divergence")
    events=log["contracts"];rev=log["review"]
    active=int((events[:,5]>0).sum());ever=events[events[:,5]>=2,0].astype(int)
    if not np.isin(events[:,0].astype(int),play).all():raise ValueError("control changed")
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    effect=stats(np.ones(c.count,bool))
    np.savez_compressed(root/"moves.npz",openings=log["opening"],deltas=edits[:,:4].astype(int),effects=edits)
    result=dict(deals=c.count,games=2*c.count,complete=c.count,unknown=0,mulligan_difference=0,
        unchanged_mismatch=0,all_effect=effect,aligned_effect=effect,active_effect=stats(touched),
        multi_turn=stats(first&later),admitted=active,offered=len(events),later=stats(later),
        bound=int(len(ever)),games_bound=int(len(np.unique(ever))),review=len(rev),revoked=int(rev[:,-1].sum()),arm=ARMS[candidate],
        score_gain=float(delta.mean()),gain_ci95=ci(delta.tolist()),edits=len(edits),
        touched=int(touched.sum()),generation=6,projections=0,solver=0,
        timing=t,receipt=sha(root/"arena/games.jsonl"),proposal=file,trace=sha(root/"moves.npz"))
    save(root/"summary.json",result)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")
    print("PLAN-DUEL",effect,result["multi_turn"],flush=True)

if __name__=="__main__":
    p=arguments(argparse.ArgumentParser())
    p.add_argument("--grid",type=Path,required=True)
    run(p.parse_args())
