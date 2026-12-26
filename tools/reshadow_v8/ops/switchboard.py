"""Frozen, portable R26 portfolio. G81 proposes, E123 closes.
Only state-visible forecasts can change an ordinary action. The paired
control retains exactly the same terminal executor and optional search.
An early end requires a separately trained matched causal admission.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse,json,shutil
import numpy as np
import torch
from wave import save,sha,ROSTER,V8RuleBank,semantics,game_stream
from rolling import Rolling
from closefit import Close
from open_league import ci

ASSETS={"init":"g81.pt","producer":"generation.pt","finish":"completion.pt",
        "horizon":"future.pt","close":"wait.pt","bank":"public-rules.json"}
CODE=("wave.py","producer.py","rolling.py","whole_turn.py","horizon.py","switchboard.py",
      "closefit.py","open_league.py")


def signatures(c):
    return {k:sha(getattr(c,k)) for k in ASSETS}


def package(c,folder):
    """Write a relocatable controller. Game data and opponent are separate."""
    folder.mkdir()
    for k,name in ASSETS.items():shutil.copyfile(getattr(c,k),folder/name)
    for filename in CODE:shutil.copyfile(Path(__file__).with_name(filename),folder/filename)
    files={f.name:sha(f) for f in folder.iterdir()}
    cfg=torch.load(c.close,map_location="cpu",weights_only=True)
    meta=dict(version="v8/r26-switchboard-1",engine=sha("bin/DeckSearch.dll"),roster=ROSTER,
              assets=files,margin=.03,policy=2,close_enabled=cfg["enable"],
              scope="normal neural moves + recurrent turn completion + cross-forecast replacement + priced closure",
              optimizer="included in original neural checkpoints; fitted stopping surface is a direct solve")
    save(folder/"controller.json",meta)


def load_bundle(folder):
    spec=json.loads((folder/"controller.json").read_text())
    if (spec["roster"]!=ROSTER or spec["engine"]!=sha("bin/DeckSearch.dll") or
            spec["version"]!="v8/r26-switchboard-1"):raise ValueError("changed runtime")
    for f in (*ASSETS.values(),*CODE):
        if spec["assets"][f]!=sha(folder/f):raise ValueError("mismatched release file "+f)
        if f in CODE and sha(Path(__file__).with_name(f))!=spec["assets"][f]:
            raise ValueError("wrong live controller implementation")
    return SimpleNamespace(**{k:folder/name for k,name in ASSETS.items()},agreement=True),spec


class Payments:
    def __init__(self,c,bank,active):
        self.gate=Close(c,bank)
        self.enabled=torch.tensor(active,device="cuda",dtype=torch.bool)
        self.funded=torch.zeros(len(active),device="cuda",dtype=torch.long)
        self.book=[]

    def __call__(self,u,turn,can,base,other,edit,held,masks,pad,act,logits,view,forecast,value,p,conditional,ctx):
        r=torch.arange(len(u),device=u.device)
        control=~self.enabled[u]
        if not self.gate.enabled:
            return torch.full_like(u,-1),other,edit&~control
        touched=masks[r,base]
        remain=((masks&touched[:,None])==0)&~pad
        fallback=logits.masked_fill(~remain,-torch.inf).argmax(1)
        ends=(act[:,:,7]>0)&~pad
        end=ends.long().argmax(1)
        # All alternative actions, including legal uses of other hand
        # resources, must lose to ending after masking only this resource.
        contested=can&~control&(touched>0)&(act[r,base,0]>0)&ends.any(1)&(fallback==end)
        preferred=contested&(value[r,end]>value[r,base])
        plan=self.funded[u]
        first=preferred&(plan==0)
        h=torch.nonzero(first,as_tuple=True)[0]
        new=torch.zeros_like(u)
        if len(h):
            def details(ix):
                return torch.cat((act[h,ix],p[h,ix],conditional[h,ix].sigmoid(),forecast[h,ix].softmax(1),
                                  logits[h,ix,None]),1)
            feature=torch.cat((view[h],details(base[h]),details(end[h]),ctx[h]),1)
            new[h]=self.gate(feature)
        renew=preferred&(plan==2)&((held&touched)>0)
        paid=(new>0)|renew
        ticket=torch.where(new==2,touched,-1)
        self.funded[u]=torch.where(new>0,new,plan)
        self.book.append(torch.stack((u,turn,preferred,new,renew,edit&~control),1).int().cpu().numpy())
        return ticket,torch.where(paid,end,other),(edit|paid)&~control


def actor(c,spec,bank,seat,active):
    policy=np.where(active,spec["policy"],0)
    student=Rolling(c,bank,seat,policy,np.full(len(active),spec["margin"]))
    student.board=Payments(c,bank,active)
    return student


def run(c):
    torch.set_num_threads(1)
    if c.count%784 or c.count<784 or not 0<=c.budget<=128:raise ValueError("full seat-balanced grid")
    root=c.out;root.mkdir()
    folder=c.bundle
    if folder is None:
        folder=root/"candidate"
        package(c,folder)
    assets,spec=load_bundle(folder)
    bank=V8RuleBank.from_json(assets.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat
    ctrl=play^1
    owner=np.repeat(seat,2)
    enabled=np.zeros(len(owner),bool);enabled[play]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.full(len(owner),c.budget),
               np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),weights=signatures(assets),manifest=sha(folder/"controller.json"),
        solver=c.budget,bank=bank.rules_hash,split="evaluation only",
        assignment=sha(root/"assignment.json"),guide=sha(guide),count=c.count,
        scope="same G81, same opponent and E123; switchboard crossed with baseline on independent true shuffles"))
    student=actor(assets,spec,bank,owner,enabled)
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1]
        known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("COUPLED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"eval",
              student,report,guide=guide,details=True,reserve=True,basket=True,compact=True,yoked=True,origin=True)
    tape,candidates,_=student.seal(root)
    if np.isin(candidates[:,0],ctrl).any() or (not c.budget and (tape[:,6]!=0).any()):raise ValueError("control contamination")
    hits=np.bincount(tape[:,0],weights=tape[:,8],minlength=c.count*2)
    if hits[ctrl].any():raise ValueError("baseline changed")
    if student.board.book:np.save(root/"contracts.npy",np.concatenate(student.board.book))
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
    valid=(both!=-1).all(1)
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
        edits=int(hits.sum()),touched=int((hits>0).sum()),eligible=int(student.board.gate.enabled),
        timing=t,receipt=sha(root/"arena/games.jsonl"),rolling=sha(root/"rolling.npz"))
    save(root/"summary.json",s)
    print("SEALED",{k:v for k,v in s.items() if k not in ("timing","receipt","tape")},flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    for k in (*ASSETS.keys(),"bundle"):p.add_argument("--"+k,type=Path)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--count",type=int,default=1568)
    p.add_argument("--budget",type=int,default=0)
    p.add_argument("--workers",type=int,default=14);p.add_argument("--lanes",type=int,default=256)
    run(p.parse_args())

