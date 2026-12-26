"""R95. Does a speculative action open the possibility of winning after
one or two replies? Both physical arms have the same adaptive finisher.
The projected plans are never given to the pilot or replayed in the game.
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

    if not revision or futures or contested or not train or c.budget!=4:
        raise ValueError("unexpected menu solver")
    if sha(temporal)!=json.loads((temporal.parent/"summary.json").read_bytes())["binary"]:
        raise ValueError("clock")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    protocol=dict(seed=c.seed,split="train",solver=c.budget,weights=sha(c.candidate),
        actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),version="response-bridge-95",
        finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
        session=sha(Path(__file__).with_name("intent_match.py")),clock=sha(temporal),engine=sha("bin/DeckSearch.dll"),
        bridge=sha("wave.py"),count=c.count,scope="shared turn solver; alter at most one earlier move with independent future witnesses")
    factory=Match
    if getattr(c,"coverage",None):
        from coverage_match import Coverage
        factory=Coverage
    player=factory(c,bank,owner,mask,rivals.repeat(2))
    player.choice_proof=True;player.forward_bridge=True
    if getattr(c,"patient_bridge",False):
        player.patient_bridge=True
        protocol.update(version="patient-bridge-97",analysis=sha(Path(__file__).with_name("patient_bridge.py")),
            scope="rolling interventions to three future turns with explicit same-move control for delayed expenditure")
    if getattr(c,"coverage",None):
        if not getattr(c,"patient_bridge",False):raise ValueError("incompatible coverage controller")
        protocol.update(version="paired-coverage-100",proposal=sha(c.coverage),
             nomination=sha(Path(__file__).with_name("coverage_match.py")),
             scope="same R97 budgets on both arms; only the challenger changes which actions to test")
    save(root/"protocol.json",protocol)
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

    if not json.loads((root/"arena/design.json").read_bytes())["forward_bridge"]:
        raise ValueError("missing controller")
    h,g,x,y,xe,ye=[np.concatenate(z) for z in zip(*player.tape)]
    path=root/"packets.npz"
    np.savez_compressed(path,h=h,g=g,x=x,y=y,xe=xe,ye=ye)
    save(root/"timing.json",t)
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

    coverage=getattr(c,"coverage",None) is not None
    if not coverage and any(raw[i].get("proof_table") for i in ctrl):raise ValueError("proof in reference")
    with np.load(root/"packets.npz",allow_pickle=False) as z:
        h=z['h']
        if len(z['x'])!=h[:,3].sum() or len(z['y'])!=h[:,4].sum():raise ValueError("packet width")
    if ((not coverage and not np.array_equal(play[h[:,0]//2],h[:,0])) or np.unique(h[:,:2],axis=0).shape!=h[:,:2].shape
        or len(h)!=sum(len(raw[j].get("proof_table") or []) for j in (raw if coverage else play))):
        raise ValueError("packet order")
    rows=[raw[i]["proof_table"][j-1] for i,j in h[:,:2]]
    if getattr(c,"patient_bridge",False):
        from patient_bridge import finish
        return finish(c,root,open_hands,log,t,seat,play,ctrl,rivals,valid,values,h,rows)
    notes=np.array([row[:8] for row in rows],dtype=np.int32)
    count=notes[:,6];changed=notes[:,5]>=0
    if (not np.array_equal(notes[:,[1,2,5,7]],h[:,[2,5,7,4]]) or count.min()<2 or count.max()>4
         or np.any(h[:,1]>2) or np.any(notes[:,3]>=count)):
        raise ValueError("forward panel shape")
    panel=np.concatenate([np.asarray(z[8:],"i4").reshape(-1,5) for z in rows])
    offset=count.cumsum()-count
    if (len(panel)!=count.sum() or not np.array_equal(panel[offset,0],notes[:,2])
        or not np.array_equal(panel[offset+1,0],h[:,6]) or np.any(panel[:,0]<0)
        or np.any(panel[:,0]>=np.repeat(h[:,4],count))):
        raise ValueError("wrong leading action")
    span=np.zeros(len(h),dtype="i2");eligible=notes[:,3]>0
    for i,(start,n) in enumerate(zip(offset,count)):
        q=panel[start:start+n]
        if len(set(q[:,0]))!=n or np.min(q[:,1:3])< -2 or np.max(q[:,1:])>2:
            raise ValueError("repeated action or horizon")
        def support(z,m):
            a=q[0,m:m+2];b=q[z,m:m+2]
            if np.any((a< -1)|(b< -1)|(a==0)|((a>0)&(b<=0))):return -1
            return int(((a<0)&(b>0)).sum())
        votes=[0]+[support(z,1) for z in range(1,n)]
        candidate=int(np.argmax(votes));pred=int(notes[i,3])
        if pred!=(candidate or -1):raise ValueError("proposal changed on confirmation")
        used=[0,pred] if candidate else []
        if any(np.any(q[k,3:]!=-3) for k in set(range(n))-set(used)):raise ValueError("unlocked holdouts")
        fresh=support(candidate,3) if candidate else -1
        if fresh!=notes[i,4] or notes[i,5]!=(q[candidate,0] if fresh>0 else -1):
            raise ValueError("unconfirmed choice")
        if fresh>0:
            witness=q[candidate,1:][(q[0,1:]<0)&(q[candidate,1:]>0)]
            span[i]=int(witness.max())
    pairs=h[changed,0]//2
    if len(log)!=len(pairs) or len(set(pairs))!=len(pairs) or not np.array_equal(log,h[changed][:,[0,2,5,7]]):
        raise ValueError("too many preparation moves")
    same=~np.isin(ids,pairs)
    np.savez_compressed(root/"evidence.npz",notes=notes,panel=panel,score=values,span=span)
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    alignment=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    result=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),aligned_effect=stats(valid&alignment),active_effect=stats(valid&~same),
        unchanged_mismatch=int((valid&same&(delta!=0)).sum()),mulligan_difference=int((~alignment).sum()),
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=len(pairs),edit_unit="one turn-ahead proposal; shared terminal controller",
        touched=int((~same).sum()),generation=c.generation,projections=3,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]

    result["tape"]=dict(packets=sha(root/"packets.npz"),outcomes=sha(root/"evidence.npz"),
           roots=len(h),openings=int(len(np.unique(h[:,0]))),branches=len(panel),prospects=int(eligible.sum()),
           confirmed=int(changed.sum()),worlds=int((panel[:,1:]>-3).sum()),invalid=int((panel[:,1:]==-2).sum()),
           same_turn=int((panel[:,1:]==0).sum()),next_turn=int((panel[:,1:]==1).sum()),later=int((panel[:,1:]==2).sum()))
    proof_length=np.zeros(c.count,int)
    proof_length[pairs]=span[changed]
    result["by_remaining"]={str(j):stats(valid&(proof_length==j)) for j in np.unique(proof_length)}
    result["needs_more"]=stats(valid&(proof_length==2))
    if result["unknown"] or result["mulligan_difference"] or result["unchanged_mismatch"] or not np.array_equal(same,proof_length==0):
        raise ValueError("bad paired attribution")
    result["trial"]=False
    result["use"]="future opportunity labels, not policy evaluation"
    save(root/"summary.json",result)
    print("BRIDGE",result["all_effect"],result["needs_more"],result["tape"],flush=True)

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
    p.add_argument("--patient-bridge",action="store_true")
    p.add_argument("--coverage",type=Path)
    p.add_argument("--future-exchange",action="store_true")
    p.add_argument("--contested-window",action="store_true")
    p.add_argument("--marginal",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--qualifier",type=Path)
    run(p.parse_args())
