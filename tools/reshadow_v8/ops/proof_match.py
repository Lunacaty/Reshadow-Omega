"""R92: measure the value of ONE solver-certified decision at the end
of an ordinary E260 trajectory. An equal budget for every probed action,
observe the actual completion by the unassisted actor, no replays.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics
from open_league import ci
from intent_match import Match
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

    if not revision or futures or contested or not train or c.budget!=4:
        raise ValueError("unexpected menu solver")
    if sha(temporal)!=json.loads((temporal.parent/"summary.json").read_bytes())["binary"]:
        raise ValueError("clock")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    protocol=dict(seed=c.seed,split="train",solver=c.budget,weights=sha(c.candidate),
        actor=sha(c.direct),bank=bank.rules_hash,assignment=sha(root/"assignment.json"),version="action-certificate-92",
        finish=sha(c.finish),generation=c.generation,rivals=[sha(p) for p in c.rivals],driver=sha(__file__),
        session=sha(Path(__file__).with_name("intent_match.py")),clock=sha(temporal),engine=sha("bin/DeckSearch.dll"),
        bridge=sha("wave.py"),count=c.count,scope="unassisted reference; borrow <=1 action; no forced suffix")
    player=runner(c,bank,owner,mask,rivals.repeat(2))
    if hasattr(player,"manifest"):protocol.update(player.manifest)
    save(root/"protocol.json",protocol)
    player.choice_proof=True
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

    if not json.loads((root/"arena/design.json").read_bytes())["choice_proof"]:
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

    if any(raw[i].get("proof_table") for i in ctrl):raise ValueError("proof in reference")
    with np.load(root/"packets.npz",allow_pickle=False) as z:
        h=z['h']
        if len(z['x'])!=h[:,3].sum() or len(z['y'])!=h[:,4].sum():raise ValueError("packet width")
    if (not np.array_equal(play[h[:,0]//2],h[:,0]) or np.unique(h[:,:2],axis=0).shape!=h[:,:2].shape
        or len(h)!=sum(len(raw[j].get("proof_table") or []) for j in play)):
        raise ValueError("packet order")
    rows=[raw[i]["proof_table"][j-1] for i,j in h[:,:2]]
    notes=np.array([row[:8] for row in rows],dtype=np.int32)
    length=np.concatenate([np.asarray(z[8:],"i2") for z in rows])
    n=h[:,4];index=n.cumsum()-n;prior=length[index+h[:,5]]
    mask=(length>=0);good=(length>0);changed=notes[:,5]>=0
    audit=getattr(player,"audit_nomination",False)
    if (not np.array_equal(notes[:,[1,2,5,7]],h[:,[2,5,7,4]]) or
       not np.array_equal(notes[:,6],np.add.reduceat(mask.astype('i4'),index)) or
       not np.array_equal(np.minimum(n,12),notes[:,6]) or np.any(prior<0)
       or (not audit and (np.any(notes[changed,4]!=3) or np.any(length[index[changed]+notes[changed,5]]<1)
                         or np.any(prior[changed]>0))) or np.any(notes[changed,5]!=notes[changed,3])):
        raise ValueError("proof ledger")
    pairs=h[changed,0]//2
    if len(log)!=len(pairs) or len(set(pairs))!=len(pairs) or not np.array_equal(log,h[changed][:,[0,2,5,7]]):
        raise ValueError("expected a single action, not a plan")
    same=~np.isin(ids,pairs)
    np.savez_compressed(root/"evidence.npz",notes=notes,proof=length,score=values)
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    alignment=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    result=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),aligned_effect=stats(valid&alignment),active_effect=stats(valid&~same),
        unchanged_mismatch=int((valid&same&(delta!=0)).sum()),mulligan_difference=int((~alignment).sum()),
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=len(pairs),edit_unit="one executed public correction",
        touched=int((~same).sum()),generation=c.generation,projections=3,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    result["rivals"]=[stats(valid&(rivals==i)) for i in range(4)]

    choices=np.add.reduceat(good.astype('i4'),index)
    result["tape"]=dict(packets=sha(root/"packets.npz"),outcomes=sha(root/"evidence.npz"),
           roots=len(h),legal=len(length),tried=int(mask.sum()),yes=int(good.sum()),
           proven_menu=int((choices>0).sum()),proven_parent=int((prior>0).sum()),
           unique=int((choices==1).sum()),many=int((choices>1).sum()),
           fresh_veto=int(((choices>0)&(prior==0)&~changed).sum()))
    proof_length=np.zeros(c.count,int)
    proof_length[pairs]=length[index[changed]+notes[changed,5]]
    result["by_remaining"]={str(j):stats(valid&(proof_length==j)) for j in np.unique(proof_length)}
    result["needs_more"]=stats(valid&(proof_length>1))
    if audit:
        if (not changed.all() or not np.array_equal(h[:,6],notes[:,5]) or
            not np.array_equal(notes[:,4],choices) or np.any(length[index+h[:,6]]<0) or
            not json.loads((root/"arena/design.json").read_bytes()).get("audit_nomination")):
            raise ValueError("student nomination was not binding")
        alternate=length[index+h[:,6]]
        result["by_remaining"]={str(j):stats(valid&~same&(proof_length==j)) for j in np.unique(alternate)}
        result["edit_unit"]="one committed neural nomination; same-menu proofs never influence play"
        result["tape"].pop("fresh_veto")
        result["cross"]={}
        for name,cond in (("rescue",(prior==0)&(alternate>0)),("both",(prior>0)&(alternate>0)),
                          ("reversal",(prior>0)&(alternate==0)),("elsewhere",(prior==0)&(alternate==0)&(choices>0)),
                          ("none",choices==0)):
            result["cross"][name]=stats(valid&np.isin(ids,pairs[cond]))
        result["strata"]=player.write_audit(root,h,prior,alternate,values)
    if result["unknown"] or result["mulligan_difference"] or result["unchanged_mismatch"] or (not audit and not np.array_equal(same,proof_length==0)):
        raise ValueError("bad paired attribution")
    result["trial"]=False
    result["use"]="training labels only"
    save(root/"summary.json",result)
    print("CERTIFICATE",result["all_effect"],result["needs_more"],result["tape"],flush=True)

def parser():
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
    p.add_argument("--qualifier",type=Path)
    return p

if __name__=="__main__":
    run(parser().parse_args())
