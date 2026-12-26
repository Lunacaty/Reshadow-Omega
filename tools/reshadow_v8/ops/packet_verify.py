"""Paired deployment of the deterministic trajectory field against E260.

One selected generation is frozen before dealing. The controller observes,
records, and advances public history in the same way regardless of whether
the residual acts. Sampling and optimization are unavailable at evaluation.
"""
from pathlib import Path
import argparse
import json
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics
from open_league import ci
from public_bundle import load
from packet_field import Actor,VERSION,source

class Match(Actor):
    def __init__(self,c,bank,seats,active):
        super().__init__(c,bank,seats,active.astype(int))
        if self.collect or self.models:
            raise AssertionError("test cannot collect an exploration episode")
    def __call__(self,step,head,slab,e,a):
        pick=super().__call__(step,head,slab,e,a)
        return np.stack((pick,np.full_like(pick,-1)),1)

def run(c):
    if c.count%784 or c.count<784:raise ValueError("full 14x14 crossover")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    mask=np.zeros(len(owner),bool);mask[play]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    policy=load(c.direct,"cpu")
    contract=json.loads((c.source/"contract.json").read_text())
    final=contract["stop"]
    stamp=c.source/f"g{final:03}.final.json"
    recipe=json.loads(stamp.read_text())
    field=load(c.policy,"cpu")
    if (contract["version"]!="paired-trajectory-cycle-1" or final!=c.generation
         or recipe["checkpoint"]!=sha(c.policy) or field["version"]!=VERSION
         or field["generation"]!=final or field["source"]!=source(c,bank)
         or contract["members"]["packet_field.py"]!=sha(Path(__file__).with_name("packet_field.py"))
         or contract["public"]!=sha(c.direct) or contract["finish"]!=sha(c.finish)):
        raise ValueError("unsealed candidate")
    save(root/"protocol.json",dict(seed=c.seed,split="evaluation only",solver=0,weights=policy["provenance"]["init"],
          actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
          candidate=sha(c.policy),finish=sha(c.finish),generation=final,recipe=sha(stamp),
          driver=sha(__file__),implementation=sha(Path(__file__).with_name("packet_field.py")),
          engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
          scope="matched public controller, identical G81 opening, no search, no finish oracle"))
    player=Match(c,bank,owner,mask)
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("DIRECT",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=False)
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
    if len(cells)!=784:raise ValueError("missing pairing")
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
        touched=int((~same).sum()),generation=c.generation,projections=0,solver=0,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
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
    for k in ("job","out","direct","bank","finish","policy","source"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","generation","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
