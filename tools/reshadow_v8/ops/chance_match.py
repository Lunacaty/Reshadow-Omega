"""Independent 14-deck normal-shuffle paired evaluation, no tactic search.
Replacement integrates over a known construction, post-replacement decisions
identical to the reference model for both sides in both branches.
"""
import numpy as np, torch, argparse,json
from pathlib import Path
from chance_arms import Initial
from wave import game_stream,V8RuleBank,save,sha,semantics,verify_rule_compatibility
from open_league import ci

def run(c):
    torch.set_num_threads(1)
    if c.count%784 or c.count<784:raise ValueError("full conditioned grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat
    ctrl=play^1
    owner=np.repeat(seat,2)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),
               np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),weights=sha(c.init),life=sha(c.life),hand=sha(c.hand),samples=c.samples,proposal=sha(Path(__file__).with_name("chance_arms.py")),
        solver=0,bank=bank.rules_hash,split="evaluation only",assignment=sha(root/"assignment.json"),
        guide=sha(guide),count=c.count,scope="same G81; initial redraw criterion only; no tactical search; normal shuffles"))
    arm=np.zeros(len(owner),dtype=int);arm[play]=2
    student=Initial(c,bank,tab,owner,arm)
    verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1]
        known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("COUPLED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"eval",
              student,report,guide=guide,details=True,transactions=True,same_source=True,compact=True,yoked=True,opening_chance=True)
    tape=student.log.cpu().numpy()
    panel=student.panel.cpu().numpy()
    started=student.started.cpu().numpy()
    np.savez_compressed(root/"moves.npz",tape=tape,pred=panel,started=started)
    hits=tape[:,1]!=tape[:,4]
    if hits[ctrl].any():raise ValueError("control changed")
    identical=(tape[play,1]==tape[ctrl,1])&(np.abs(panel[play]-panel[ctrl]).max((1,2))<.001)
    raw=[json.loads(line) for line in (root/"arena/games.jsonl").open()]
    runs={r["id"]:r for r in raw}
    cells=set()
    for i in ids:
        x=runs[play[i]];y=runs[ctrl[i]]
        if x["lseat"]!=seat[i] or y["lseat"]!=seat[i] or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first")):
            raise ValueError("nonmatching opening")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=784:raise ValueError("missing orientation")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)&identical&started[play]&started[ctrl]
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    same=(hits[play]==0)
    price=(valid&same&(delta!=0))
    if price.any():print("UNCONTROLLED",int(price.sum()),flush=True)
    def stats(mask):
        use=mask&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
               control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
               control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
               losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    ci95=ci(delta[valid].tolist())
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(np.ones(len(seat),bool)),active_effect=stats(~same),
        unchanged_mismatch=int(price.sum()),score_gain=float(delta[valid].mean()),gain_ci95=ci95,
        edits=int(hits.sum()),touched=int((hits>0).sum()),offered=int(tape[play,5].sum()),adopted=int(hits[play].sum()),aligned=int(identical.sum()),
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"timing",t["seconds"],s["offered"],s["adopted"],s["edits"],s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","life","hand","bank"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","samples","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

