"""R72. On natural E389 openings fix ONE alternative in all four arms.
Vary only (a) protection of the next two objects during this and the
following own turn and (b) extra verified terminal search on release.
A factual interaction plot, not a license to force either policy live.
"""
from transaction_panel import read,observe,delta
from pathlib import Path
import argparse,json,gzip,hashlib
from itertools import groupby
from collections import Counter,defaultdict
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics
from intent_match import Match
from skill_witness import inspect

REV="natural-settlement-72"
def seal(root,player,owner,seat,rivals,games,t):
    raw={q["id"]:q for q in map(json.loads,(root/"arena/games.jsonl").open())}
    if len(raw)!=len(games):raise ValueError("size")
    k=len(seat)
    ix=np.arange(4*k).reshape(k,4)
    def table(key):return np.array([raw[j]["panel"][key] for j in range(4*k)]).reshape(k,4)
    if (table("arm")!=np.arange(4)).any():raise ValueError("assignment")
    for i,ids in enumerate(ix):
        cells={(raw[j]["deck0"],raw[j]["deck1"],raw[j]["shuffle"],raw[j]["first"],raw[j]["lseat"]) for j in ids}
        if len(cells)!=1 or raw[ids[0]]["lseat"]!=seat[i]:raise ValueError("wrong origin")
    valid=(games[:,1].reshape(k,4)!=-1).all(1)
    opening=player.opening.cpu().numpy().reshape(k,4)
    aligned=(opening==opening[:,:1]).all(1)&(opening[:,0]>=0)
    for field in ('step','turn','first','alternative','entry_step','pre_hash','subject','window','created','changed'):
        a=table(field)
        aligned&=(a==a[:,:1]).all(1)
    aligned&=observe(root,raw,owner)
    triggered=table("step")[:,0]>=0
    if (table("extra")[:,:2]!=0).any():raise ValueError("wrong activation")
    winner=games[:,1]
    v=np.where(winner==-2,.5,(winner==owner).astype('f')).reshape(k,4)
    matched=valid & aligned & triggered
    if np.any((valid & aligned & ~triggered) & (v!=v[:,:1]).any(1)):
        raise ValueError("drift in untreated games")
    if not matched.any() or not valid.all() or not aligned.all():
        raise ValueError("unmatched portfolio")
    def payoff(key):return np.array([raw[j]["settlement"][key] for j in range(4*k)]).reshape(k,4)
    if (np.any(payoff("probed")[:,::2]!=0) or np.any(payoff("second")[:,:2]!=0) or
        np.any(payoff("proof")<3*payoff("accepted")) or np.any(payoff("issued")>payoff("accepted"))):
        raise ValueError("factor isolation")
    if (np.any(table("direct")!=0) or np.any(payoff("probed")[~triggered])):
        raise ValueError("wrong first move")
    if not player.tape:raise ValueError("no real nominations")
    h,g,x,y,xe,ye=[np.concatenate(a) for a in zip(*player.tape)]
    if (len(np.unique(h[:,0]))!=len(h) or np.any(h[:,1]!=1) or len(h)!=np.sum(table("step")>=0)):
        raise ValueError("unmatched observation")
    row=np.full(len(owner),-1,dtype=int);row[h[:,0]]=np.arange(len(h))
    refs=ix[matched];take=row[refs[:,0]]
    subjects=table("subject")[matched,0]
    other=table("alternative")[matched,0]
    if (np.any(row[refs]<0) or np.any(h[take,5]!=table("first")[matched,0]) or
        np.any(h[row[refs],7]!=other[:,None]) or
        np.any(subjects<0) or np.any(subjects>=h[take,3]) or
        np.any(other<0) or np.any(other>=h[take,4]) or np.any(other==h[take,5])):
        raise ValueError("nominations do not match actual action")
    ex=h[:,3].cumsum()-h[:,3]
    ax=h[:,4].cumsum()-h[:,4]
    subject=x[ex[take]+subjects]
    if np.any(subject[:,:2]<=0):raise ValueError("hidden subject")
    entities=np.concatenate([x[ex[q]:ex[q]+h[q,3]] for q in take])
    path=root/"transactions.npz"
    # A two-row index stores lengths, never a pointer to a physical object.
    # Joined real outcomes are target arrays, never decision-time features.
    np.savez_compressed(path,index=np.flatnonzero(matched),g=g[take],x=entities,count=h[take,3],
        primary=y[ax[take]+h[take,5]],secondary=y[ax[take]+other],asset=subject,
        scores=v[matched],turn=table("turn")[matched,0],spent=table("spent")[matched],
        extra=table("extra")[matched],adaptive=table("superseded")[matched],
        created=table("created")[matched,0],new_queries=payoff("probed")[matched],programs=payoff("issued")[matched],
        bound=payoff("bound")[matched],additional=payoff("second")[matched],consume=payoff("spent")[matched])
    effects={key:delta(v,a,b,matched) for key,a,b in (
        ("search_unbound",1,0),("search_protected",3,2),("protection_plain",2,0),("protection_plus",3,1),("joint",3,0))}
    interaction=(v[:,3]-v[:,1])-(v[:,2]-v[:,0])
    lock=payoff("bound")[:,2]>=0
    if not np.array_equal(lock,payoff("bound")[:,3]>=0):raise ValueError("future search influenced binding")
    arrival=payoff("issued")
    if (np.any((arrival[:,1]==0)&(v[:,1]!=v[:,0])) or np.any((arrival[:,3]==0)&(v[:,2]!=v[:,3]))):
        raise ValueError("pre-search drift")
    summary=dict(version=REV,starts=k,completed=int(valid.sum()),unknown=int((~valid).sum()),
        misaligned=int((~aligned).sum()),matched=int(matched.sum()),games=4*k,
        changed_item=int((matched & (table("changed")[:,0]>0)).sum()),
        new_item=int((matched & (table("created")[:,0]>0)).sum()),
        distinct=int((matched & (v!=v[:,:1]).any(1)).sum()),
        effects=effects,interaction_net=float(interaction[matched].sum()),interaction_up=int((interaction>0).sum()),
        interaction_down=int((interaction<0).sum()),rescued_joint_only=int(((v[:,:3].max(1)==0)&(v[:,3]==1)).sum()),
        double_commit=int(lock.sum()),with_current_spend=int(((payoff("spent")[:,2]>=2)&(table("spent")[:,2]>=2)).sum()),
        totals={name:payoff(name).sum(0).tolist() for name in ("second","both","probed","discovered","accepted","issued","nodes","paths")},
        accepted_games=(arrival>0).sum(0).tolist(),second_turn_blocked=int((table("later")[matched,3]>0).sum()),
        spent_later=[int((table("spent")[matched,i]>=1).sum()) for i in range(4)],
        spent_two=[int((table("spent")[matched,i]>=2).sum()) for i in range(4)],
        rivals=[delta(v,3,0,matched&(rivals==j)) for j in range(4)],
        timing=t,receipt=sha(root/"arena/games.jsonl"),tape=sha(path),audit=sha(root/"audit.json"))
    print('PANEL',k,summary["matched"],summary["distinct"],summary["misaligned"],summary["effects"],flush=True)
    save(root/"summary.json",summary)

def run(c):
    if c.count<544 or c.count%544 or c.mode!="collect" or not c.revisable_exchange:
        raise ValueError("only full training panels")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    for p,q in ((c.candidate,c.cohort),(c.transit,c.learner),(c.time_policy,c.time_policy.parent)):
        r=read(q/"summary.json")
        if not r["trial"] or r["binary"]!=sha(p):raise ValueError("changed frozen policy")
    grid=272
    rng=np.random.default_rng(c.seed+43117);ids=np.arange(c.count)
    seat=(rng.permutation(grid)[ids%grid]+ids//grid)%2
    owner=seat.repeat(4)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    save(root/"assignment.json",dict(seat=seat.tolist(),rival=rivals.tolist(),arms=4))
    save(root/"protocol.json",dict(version=REV,split="train",mode="collect",seed=c.seed,bank=bank.rules_hash,
        assignment=sha(root/"assignment.json"),actor=sha(c.direct),finish=sha(c.finish),generation=c.generation,
        closing=sha(c.candidate),time_policy=sha(c.time_policy),budget=c.budget,engine=sha("bin/DeckSearch.dll"),
        driver=sha(__file__),bridge=sha("wave.py"),rivals=[sha(q) for q in c.rivals],
        intervention="alternative all; extra closing; joint hold; joint hold plus extra closing"))
    player=Match(c,bank,owner,np.ones(len(owner),dtype=bool),rivals.repeat(4))
    player.transaction_panel=True;player.settlement_panel=True
    def report(out,rows,done,n,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,workers=c.workers))
        print("PANEL",done,n,rows,round(seconds,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count*2,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=True)
    seal(root,player,owner,seat,rivals,games,t)
    report(games,t["rows"],len(games),len(games),t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort","learner","transit","time-policy"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for key in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+key,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    p.set_defaults(response="relay",adaptive_terminal=True,outcome_options=True,paired_menu=True,revisable_exchange=True)
    run(p.parse_args())
