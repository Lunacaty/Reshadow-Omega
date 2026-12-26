"""Independent 14x14 test after freezing both neural policy and route admissions."""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import game_stream,V8RuleBank,semantics,save,sha
from public_bundle import load
from open_league import ci
from route_probe import Motif,schedule
from route_estimator import Admission

class Pair(Motif):
    def __call__(self,step,head,slab,e,a):
        mv=super().__call__(step,head,slab,e,a)
        return np.stack((mv,np.full_like(mv,-1)),1)

def run(c):
    if c.count%784:raise ValueError("crossover incomplete")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+79319)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    arm=np.zeros(len(owner),int);arm[play]=3
    rank=torch.load(c.motif,map_location="cpu",weights_only=True)["basis"].size(2)
    plan=schedule(c.seed,c.count,rank)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist(),schedule=plan.tolist()))
    actor=Pair(c,bank,owner,arm,plan.repeat(2,axis=0),Admission(c))
    save(root/"protocol.json",dict(seed=c.seed,split="evaluation only",solver=0,
          weights=load(c.direct,"cpu")["provenance"]["init"],actor=sha(c.direct),bank=bank.rules_hash,
          assignment=sha(root/"assignment.json"),candidate=sha(c.admit),basis=sha(c.motif),driver=sha(__file__),
          implementation=sha(Path(__file__).with_name("route_probe.py")),
          engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
          scope="three phase learned controller vs same direct network with offer declined; G81 opening and opponent"))
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=6,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("LAGGED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            actor,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=False)
    log,file=actor.save_trace(root)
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
    first=np.isin(play,changed[edits[:,4]==0]);later=np.isin(play,changed[edits[:,4]>0])
    if not np.isin(changed,play).all() or np.any((~first&~later)&(delta!=0)):
        raise ValueError("unknown divergence")
    offered=actor.launch.cpu().numpy();decision=actor.direction.cpu().numpy()
    if (offered[play]!=offered[ctrl]).any() or (decision[play]!=decision[ctrl]).any():
        raise ValueError("controller saw a different initial request")
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    effect=stats(np.ones(c.count,bool))
    np.savez_compressed(root/"moves.npz",openings=log["opening"],deltas=edits[:,:4].astype(int),effects=edits)
    result=dict(deals=c.count,games=2*c.count,complete=c.count,unknown=0,mulligan_difference=0,
        unchanged_mismatch=0,all_effect=effect,aligned_effect=effect,active_effect=stats(first|later),
        multi_turn=stats(first&later),admitted=int((decision[play]!=0).sum()),offered=int((offered[play]>=0).sum()),
        score_gain=float(delta.mean()),gain_ci95=ci(delta.tolist()),edits=len(edits),
        touched=int((first|later).sum()),generation=6,projections=0,solver=0,
        timing=t,receipt=sha(root/"arena/games.jsonl"),proposal=file,trace=sha(root/"moves.npz"))
    save(root/"summary.json",result)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")
    print("MOTIF",effect,result["multi_turn"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","motif","admit"):p.add_argument("--"+key,type=Path,required=True)
    for key in ("seed","count","lanes","workers"):p.add_argument("--"+key,type=int,required=True)
    run(p.parse_args())
