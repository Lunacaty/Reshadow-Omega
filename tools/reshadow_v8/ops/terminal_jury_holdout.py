"""R132. Holdout twin of R130: same live inference, no tape writing or features exported."""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics
from open_league import ci
from terminal_jury import Jury,read
class Frozen(Jury):
    blind_jury=True

def run(c):
    if c.count%784:raise ValueError("full grid")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    active=np.zeros(len(owner),bool);active[play]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    for p in (c.candidate,c.proof):
        if read(p.parent/"summary.json")["sha"]!=sha(p):raise ValueError("unfrozen")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    q=c.qualifier
    prev=read(q/"protocol.json");src=read(q/"summary.json")
    if not (prev["split"]=="train" and prev["seed"]!=c.seed and prev["bank"]==bank.rules_hash and
            prev["actor"]==sha(c.direct)and prev["finish"]==sha(c.finish)and
            prev["driver"]==sha(Path(__file__).with_name("terminal_jury.py")) and
            prev["suffix"]==sha(c.candidate)and prev["proof"]==sha(c.proof)and
            prev["rivals"]==[sha(p)for p in c.rivals]and src["gain_ci95"][0]>0 and src["unknown"]==0 and
            min(x["net"] for x in src["rivals"])>0 and src["receipt"]==sha(q/"arena/games.jsonl")):
        raise ValueError("queue blocked; not the same jury")
    player=Frozen(c,bank,owner,active,rivals.repeat(2))
    assert player.floor==prev["threshold"]
    save(root/"protocol.json",dict(version="terminal-jury-holdout-132",split="evaluation only",count=c.count,jury=prev["driver"],qualifier=sha(q/"summary.json"),assignment=sha(root/"assignment.json"),
        bank=bank.rules_hash,seed=c.seed,actor=sha(c.direct),finish=sha(c.finish),suffix=sha(c.candidate),proof=sha(c.proof),
        rivals=[sha(p)for p in c.rivals],threshold=player.floor,driver=sha(__file__),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),
        scope="both R127; only active can request one current legal alternative; three complete paired beliefs"))
    def report(out,rows,done,n,t):
        save(c.job/"public.json",dict(generation=c.generation,phase="eval",roots=done,requested=n,steps=rows,workers=c.workers))
        print("JURY",done,n,rows,round(t,1),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
        player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,turn_critic=True,critic_train=False)
    design=read(root/"arena/design.json")
    if design["training_critic"] or not design["blind_jury"]:raise ValueError("unexpected split")
    h=np.concatenate([w[0]for w in player.rows]);player.rows.clear();m=player.opening[::8].cpu().numpy()
    raw={v["id"]:v for v in map(json.loads,(root/"arena/games.jsonl").open())}
    if (len(raw)!=len(owner)or len(set(h[:,0]))!=len(h) or not active[h[:,0]].all()or
        (m<0).any()or (m[play]!=m[ctrl]).any()or any(raw[i]["ballot"]["requested"]for i in ctrl)):raise ValueError("protocol")
    cells=set()
    for a,b in zip(play,ctrl):
        aa,bb=raw[a],raw[b]
        if any(aa[k]!=bb[k]for k in ("shuffle","first","i","lseat","deck0","deck1")):raise ValueError("root")
        cells.add((aa["first"],aa["deck0"],aa["deck1"],aa["lseat"]))
    if len(cells)!=784:raise ValueError("incomplete")
    options=[]
    for n,turn,step,direct,second in h:
        q=raw[n]["ballot"]
        if any(f.get("terminals")is not None for f in q["reviews"]):raise ValueError("ledger exported evidence")
        if not q["requested"] or len(q["reviews"])!=1 or q["initial"]!=direct or q["alternative"]!=second:
            raise ValueError("not a single bid")
        ok=q["complete"]==3 and q["positive"]>0 and q["negative"]==0
        if ok!=q["accepted"]:raise ValueError("wrong outcome")
        options.append([q["complete"],q["positive"],q["negative"],q["tied"],int(ok)])
    options=np.asarray(options)
    if sum(int(raw[i]["ballot"]["requested"])for i in play)!=len(h):raise ValueError("hidden consultation")
    valid=games[np.stack((ctrl,play),1),1]
    if (valid==-1).any():raise ValueError("incomplete")
    v=np.where(valid==-2,.5,(valid==seat[:,None]).astype("f"));d=v[:,1]-v[:,0]
    adopted=np.zeros(c.count,bool);adopted[h[:,0]//2]=options[:,4]>0
    if np.any(d[~adopted]!=0):raise ValueError("zero-effect mismatch")
    def group(idx):
        return dict(pairs=int(idx.sum()),active_wins=int((v[idx,1]==1).sum()),control_wins=int((v[idx,0]==1).sum()),
            active_draws=int((v[idx,1]==.5).sum()),control_draws=int((v[idx,0]==.5).sum()),net=float(d[idx].sum()),
            gains=int((d[idx]>0).sum()),losses=int((d[idx]<0).sum()))
    assert not (root/"probe.npz").exists()
    result=dict(all_effect=group(ids>=0),active_effect=group(adopted),rivals=[group(rivals==i)for i in range(4)],
        early=group(np.isin(ids,h[h[:,1]<=4,0]//2)&adopted),gain_ci95=ci(d.tolist()),
        unknown=0,unchanged_mismatch=0,mulligan_difference=0,complete=c.count,games=2*c.count,trial=False,
        requests=len(h),truncated=int((options[:,0]!=3).sum()),yes=int(adopted.sum()),queries=player.rolls,
        receipt=sha(root/"arena/games.jsonl"),timing=t,training_export=False)
    save(root/"summary.json",result);print("JURY",result["all_effect"],result["early"],result["yes"],flush=True)
    save(c.job/"public.json",dict(generation=c.generation,phase="done",roots=c.count*2,requested=c.count*2,steps=t["rows"],workers=c.workers))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","clock","teacher","proof"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--qualifier",type=Path,required=True)
    c=p.parse_args();c.mode="direct";c.public_futures=True
    run(c)
