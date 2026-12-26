"""R89. Direct causal test of *interaction* between preparation and a
better future player. Each of four natural games runs its own public
policy. No action, outcome or timeline crosses a game boundary. The
observer joins four terminal outcomes only after recording all games.
"""
from pathlib import Path
import argparse,json,gzip,hashlib
from itertools import groupby
from collections import Counter,defaultdict
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics

from types import SimpleNamespace
from navigator_match import Match
from tournament_match import Selector,encode_state,encode_act
from skill_witness import inspect
REV="future-square-89"
def read(p):return json.loads(p.read_bytes())

class Square(Match):
    future_square=True
    def __init__(self,c,bank,owner,mask,rivals):
        super().__init__(c,bank,owner,mask,rivals)
        self.terminal_scope="relay";self.transit_prior=c.transit
        self.time_policy=c.time_policy;self.adaptive_terminal=True
        self.bid=Selector(SimpleNamespace(candidate=c.market,encoder=c.encoder,direct=c.direct,finish=c.finish),bank)
        wait=np.random.default_rng(c.seed+56536).permutation(c.count)%16
        self.when=torch.as_tensor(wait.repeat(4),device='cuda')
        self.start=torch.full_like(self.uid,-1)
        self.cases=[];self.tail=[]
    def __call__(self,step,header,slab,e,a):
        self.mark=np.full(len(header),-1,dtype=np.int32)
        return np.stack((self.pick(step,header,slab,e,a),self.mark),1)
    def square_action(self,h,slab,e,a,k,uid,t,mask,base,play,locked,use,extra,g,x,y,ep):
        # Adopt the same proposal policy in every game, with a pre-deal
        # random delay so that the trial does not always test the first turn.
        def features(j):
            state=encode_state(g[k[j]].half().float(),torch.cat((x[k[j]],extra[j,:e]),2).half().float(),ep[k[j]])
            ops=encode_act(torch.cat((y[k[j]],extra[j,e:]),2).half().float())
            return state,ops
        later=torch.where(use & (play!=base))[0]
        if len(later):
            jj=later;lane=uid[jj];rr=torch.arange(len(jj),device=t.device)
            state,ops=features(jj)
            self.tail.append((torch.stack((lane,t[jj],self.seen[lane],base[jj],play[jj]),1).int().cpu().numpy(),
                      torch.cat((state,ops[rr,base[jj]],ops[rr,play[jj]]),1).half().cpu().numpy()))
        j=torch.where((self.start[uid]<0)&~locked&~use&(y[k,0,0]>=0)&(self.seen[uid]>=self.when[uid]))[0]
        if not len(j):return play
        scene,ops=features(j)
        action,bid,other,agree=self.bid.choose(scene,ops,mask[j],base[j])
        # Broad support rather than just rare confident agreements. Measure
        # consensus and disagreement separately, not a gate on the outcome.
        r=torch.where(bid>0)[0]
        if len(r):
            jj=j[r];lane=uid[jj];turn=t[jj];b=base[jj];m=action[r]
            self.start[lane]=turn
            self.mark[k[jj].cpu().numpy()]=0
            play[jj]=torch.where(lane%2==1,m,b)
            self.cases.append((torch.stack((lane,turn,self.seen[lane],b,m,agree[r],self.when[lane]),1).int().cpu().numpy(),
              torch.cat((scene[r],ops[r,b],ops[r,m],bid[r,None],other[r,None]),1).half().cpu().numpy()))
        return play

def delta(v,a,b,where):
    x=(v[:,a]-v[:,b])[where]
    return dict(starts=len(x),rescued=int((x>0).sum()),cost=int((x<0).sum()),net=float(x.sum()))


def profiles(v,keep):
    x=v[keep]
    d=x[:,3]-x[:,2]-x[:,1]+x[:,0]
    err=1.96*np.linalg.norm(d-d.mean()) if len(d) else 0.
    z={nm:delta(v,a,b,keep) for nm,a,b in
        (('prepare',1,0),('future',2,0),('prepare_with_future',3,2),('future_with_prepare',3,1),('total',3,0))}
    return dict(n=len(d),score=x.sum(0).tolist(),interaction=float(d.sum()),ci95_points=[float(d.sum()-err),float(d.sum()+err)],
          both_only_win=int(((x[:,3]==1)&(x[:,:3]==0).all(1)).sum()),both_only_loss=int(((x[:,3]==0)&(x[:,:3]==1).all(1)).sum()),**z)

def observe(root,raw,owner,trigger):
    game=lambda r:r["game"] if "game" in r else 2*r["stamp"]["i"]+r["stamp"]["lseat"]
    counts=defaultdict(Counter);seen=set();pre={};witness=[];actual={}
    with gzip.open(root/"arena/private_steps.jsonl.gz","rb") as f:
        for j,rows in groupby(map(json.loads,f),game):
            if j in seen:raise ValueError("split receipt")
            seen.add(j);seq=list(rows);s=int(owner[j])
            r=raw[j];deck=r["deck"+str(s)]
            if r["step"]!=sum("stamp" in x for x in seq):raise ValueError("missing actual actions")
            idx=trigger.get(j,-1)
            past=[];ordinal=0;actual[j]=-1
            for event in seq:
                x=event.get("stamp",event)
                if x["seat"]==s and x["turn"]>0 and x["legal"]>1:
                    if ordinal==idx:
                        if "stamp" in event and x["turn"]==r["future_marker"]:actual[j]=x["picked"]
                        break
                    ordinal+=1
                past.append([x.get(a) for a in ("seat","turn","step","kind","prompt","picked","legal","src","target","mats")])
            pre[j]=hashlib.sha256(json.dumps(past).encode()).digest()
            m,w=inspect(r,s,seq);counts[f"{j%4}/{deck}"].update(m)
            for sample in w:
                if sample["type"] in ('burst','chain'):
                    witness.append(dict(game=j,deck=deck,arm=j%4,seat=s,enemy=r["deck"+str(1-s)],
                       winner=r["winner"],base=raw[j//4*4]["winner"],**sample))
    if seen!=set(raw):raise ValueError("missing actual games")
    save(root/"audit.json",dict(counts=counts,witnesses=witness))
    return np.array([len({pre[4*i+j] for j in range(4)})==1 for i in range(len(raw)//4)]),np.array([actual[i] for i in range(len(raw))])

def seal(root,player,owner,seat,rivals,games,t):
    raw={q["id"]:q for q in map(json.loads,(root/"arena/games.jsonl").open())}
    k=len(seat);ix=np.arange(4*k).reshape(k,4)
    if len(raw)!=len(games) or len(games)!=4*k:raise ValueError("size")
    for i,ids in enumerate(ix):
        cells={(raw[j]["deck0"],raw[j]["deck1"],raw[j]["shuffle"],raw[j]["first"],raw[j]["lseat"]) for j in ids}
        if len(cells)!=1 or raw[ids[0]]["lseat"]!=seat[i]:raise ValueError("wrong origin")
    valid=(games[:,1].reshape(k,4)!=-1).all(1)
    opening=player.opening.cpu().numpy().reshape(k,4)
    h,state=[np.concatenate(z) for z in zip(*player.cases)]
    fh,fx=[np.concatenate(z) for z in zip(*player.tail)]
    if (len(set(h[:,0]))!=len(h) or np.any(h[:,3]==h[:,4]) or not np.isfinite(state).all() or
        np.any(fh[:,0]%4<2) or np.any(fh[:,3]==fh[:,4])):raise ValueError("invalid change")
    seen=player.start.cpu().numpy()
    if (seen[fh[:,0]]<0).any() or (seen[fh[:,0]]>=fh[:,1]).any():raise ValueError("future clock not causal")
    a=np.full(4*k,-1,dtype=int);a[h[:,0]]=np.arange(len(h))
    act=np.zeros(4*k,dtype=bool);act[fh[:,0]]=True
    marker=np.array([raw[j]["future_marker"] for j in range(k*4)])
    if not np.array_equal(a>=0,marker>=0):raise ValueError("engine marker missing")
    aligned,picked=observe(root,raw,owner,dict(zip(h[:,0],h[:,2])))
    aligned&=(opening==opening[:,:1]).all(1)&(opening[:,0]>=0)
    present=(a[ix]>=0)
    triggered=present.all(1)
    aligned&=(present==present[:,:1]).all(1)
    allowed=np.full(k*4,-1,dtype=int);allowed[h[:,0]]=np.where(h[:,0]%2==1,h[:,4],h[:,3])
    aligned&=(allowed==picked).reshape(k,4).all(1)
    ids=ix[triggered]
    aligned[triggered]&=(h[a[ids],1:5]==h[a[ids[:,:1]],1:5]).all((1,2))
    aligned[triggered]&=(state[a[ids],:602]==state[a[ids[:,:1]],:602]).all((1,2))
    winner=games[:,1]
    v=np.where(winner==-2,.5,(winner==owner).astype('f')).reshape(k,4)
    aligned&=triggered|(v==v[:,:1]).all(1)
    # If a later pilot never altered a decision it cannot have produced
    # a different score. Keep any mismatches in the denominator ledger.
    aligned&=(act[ix[:,2:]]|(v[:,2:]==v[:,:2])).all(1)
    matched=valid&aligned&triggered
    paths=ix[matched,0];rows=a[paths]
    tape=root/"factorial.npz"
    np.savez_compressed(tape,lanes=paths,h=h[rows,1:],state=state[rows],payoffs=v[matched],
        changed=act[ix[matched,2:]],tail=fh,observations=fx,eligible=matched,aligned=aligned,valid=valid,all_payoffs=v)
    deck=np.array([raw[j]["deck"+str(owner[j])] for j in ix[:,0]])
    frozen=triggered&(h[a[ix[:,0]],5]>0)
    summary=dict(protocol=sha(root/"protocol.json"),version=getattr(player,"version",REV),trial=False,starts=k,matched=int(matched.sum()),
        triggered=int(triggered.sum()),unknown=int((~valid).sum()),misaligned=int((~aligned).sum()),future_edits=len(fh),
        changed_later=act[ix[matched,2:]].sum(0).tolist(),effects=profiles(v,matched),all_valid=profiles(v,valid&aligned),
        raw=profiles(v,valid),consensus=profiles(v,matched&frozen),early=profiles(v,matched&(marker[::4]<=4)),
        decks={str(i):profiles(v,matched&(deck==i)) for i in np.unique(deck)},
        rivals=[profiles(v,matched&(rivals==j)) for j in range(4)],timing=t,
        receipt=sha(root/"arena/games.jsonl"),tape=sha(tape),audit=sha(root/"audit.json"))
    if hasattr(player,"report_forks"):
        summary["forks"]=player.report_forks(root,rows,v,matched,h)
    print("SQUARE",k,summary["matched"],summary["misaligned"],summary["effects"],flush=True)
    save(root/"summary.json",summary)

def run(c,runner=Square):
    if c.count<544 or c.count%544 or c.mode!="collect" or c.budget!=getattr(runner,"budget",12):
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
    protocol=dict(version=getattr(runner,"version",REV),split="train",mode="collect",seed=c.seed,bank=bank.rules_hash,
        assignment=sha(root/"assignment.json"),actor=sha(c.direct),finish=sha(c.finish),generation=c.generation,
        closing=sha(c.candidate),time_policy=sha(c.time_policy),budget=c.budget,engine=sha("bin/DeckSearch.dll"),
        driver=sha(__file__),bridge=sha("wave.py"),rivals=[sha(q) for q in c.rivals],
        market=sha(c.market),encoder=sha(c.encoder),initiation=sha(c.transit),
        intervention="E260; alternative; E389 next turn; alternative + E389 next turn")
    player=runner(c,bank,owner,np.arange(len(owner))%4>=2,rivals.repeat(4))
    protocol.update(getattr(player,"manifest",{}))
    save(root/"protocol.json",protocol)
    def report(out,rows,done,n,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,workers=c.workers))
        print("SQUARE",done,n,rows,round(seconds,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count*2,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=True)
    # Save the causal packets before the independent offline audit.
    np.savez_compressed(root/"public_inputs.npz",opening=player.opening.cpu().numpy(),
          start=player.start.cpu().numpy(),games=games,**dict(zip(("h","state","fh","fx"),
          [np.concatenate(z) for packets in (player.cases,player.tail) for z in zip(*packets)])))
    save(root/"cost.json",t)
    seal(root,player,owner,seat,rivals,games,t)
    report(games,t["rows"],len(games),len(games),t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("job","out","direct","bank","finish","candidate","cohort","learner","transit","time-policy","market","encoder"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for key in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+key,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    run(p.parse_args())
