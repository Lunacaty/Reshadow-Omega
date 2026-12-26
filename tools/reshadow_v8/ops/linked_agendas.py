"""Create outcome-free and outcome-conditional replay targets on training games.

An agenda is the set of visible resources, their next use and their relation
in time. Engine instance handles join a player's OWN sealed events only;
the output contains anonymous current token slots, delays, public operations,
and precedence. It never serializes physical card IDs, opponent hand, order,
any game-specific objective or labels from the separate benchmark.
"""
from pathlib import Path
import argparse, gzip, json
from collections import defaultdict,Counter
import numpy as np
from wave import sha, save

def read(path):return json.loads(path.read_text())

def opened(root,g):
    seal=read(root/"jobs"/"e214"/("g%03d_teach.seal.json"%g))
    if seal["location"] not in ["g%03d_teach_%d"%(g,x) for x in (1,2,3)]:raise ValueError("not a committed teacher")
    recipe=read(root/"jobs"/"e214"/(seal["location"]+".recipe.json"))
    if recipe["protocol"]!=seal["protocol"]:raise ValueError("teacher recipe")
    return seal["location"],seal

def label(path,seal,work,actor):
    p,s,d,u=[read(path/x) for x in ("protocol.json","summary.json","arena/design.json","assignment.json")]
    if (p["split"]!="train" or not p["learn_live"] or not d["training_critic"] or p.get("compare")
         or p["seed"]!=d["seed"] or p["weights"]!=sha(actor) or s["unknown"] or s["complete"]!=s["deals"]
         or s["incomplete"] or s["unchanged_mismatch"] or p["assignment"]!=sha(path/"assignment.json")
         or s["teacher"]["file"]!=sha(path/"playbook.npz") or s["receipt"]!=sha(path/"arena/games.jsonl")
         or seal["hash"]!=sha(path/"summary.json")):raise ValueError("unverified teacher stream")
    with np.load(path/"playbook.npz",allow_pickle=False) as f:
        h=f["h"].astype(np.int32);chosen=f["actual"]
        x,y,g=f["x"],f["y"],f["g"]
        score=f["outcome"]
    n=len(h);active=np.zeros(len(score),dtype=bool);active[u["active"]]=True
    if not np.all(active[::2]^active[1::2]):raise ValueError("assignment")
    loc=np.r_[0,np.cumsum(h[:,2])]
    menu=np.r_[0,np.cumsum(h[:,3])]
    slot=np.full((n,10),-1,dtype=np.int8)
    row,col=np.where((x[:,0:1]>0)&(x[:,1:2]>0))
    game=np.repeat(np.arange(n),h[:,2])[row]
    order=np.arange(len(row))-np.repeat(np.r_[0,np.cumsum(np.bincount(game,minlength=n))[:-1]],np.bincount(game,minlength=n))
    if len(order) and order.max()>9:raise ValueError("hand overflow")
    slot[game,order]=row-loc[game]
    primary=y[menu[:-1],0]>=0
    sequence=defaultdict(list)
    for r in np.flatnonzero(primary):sequence[h[r,0]].append(int(r))
    events=defaultdict(list)
    # Only the actual owner's pre-move public hand, never either library.
    with gzip.open(path/"arena/private_steps.jsonl.gz","rb") as f:
        for line in f:
            if b'"stamp":' not in line:continue
            a=json.loads(line).get("stamp")
            if a is None or a["seat"]!=u["seat"][a["i"]]:continue
            index=a["i"]*2+a["lseat"]
            events[index].append((a["turn"],a["legal"],a["picked"],
               [(e[0],e[1]) for e in a["hand"]],a.get("src"),a.get("mats") or [],a["kind"]))
    # For each hand member: zero = no observed future use, or (age,operation).
    # At age zero the operation is now; age 1 later this turn, 2 next turn, etc.
    # Store ordering steps within the realized future, not a model feature.
    age=np.full((n,10),-1,dtype=np.int8)
    role=np.full_like(age,-1);count=np.full_like(age,-1)
    next_order=np.full((n,10),-1,dtype=np.int16)
    for j,trace in events.items():
        order_rows=sequence[j]
        if sum(r[1]>1 for r in trace)!=len(order_rows):raise ValueError(("unaligned book",j))
        current={}
        for step in range(len(trace)-1,-1,-1):
            turn,width,pick,hand,subject,mats,kind=trace[step]
            # A change of public object incarnation or loss of visibility
            # breaks a link. Two identical objects stay separate throughout.
            previous={}
            for key in hand:
                who=key[0]
                op=3 if who in mats else (2 if kind=="FuseCards" else 1) if who==subject else 0
                if op:previous[key]=(turn,step,op)
                elif key in current:previous[key]=current[key]
            current=previous
            if width<2:continue
            r=order_rows.pop()
            if (h[r,1]!=turn or h[r,3]!=width or chosen[r]!=pick or len(hand)!=(slot[r]>=0).sum()):
                raise ValueError(("inconsistent physical row",j,step,r,h[r].tolist(),width,pick,chosen[r]))
            duration=Counter(k[0] for k in current.values())
            for i,key in enumerate(hand):
                if key not in current:
                    age[r,i]=role[r,i]=count[r,i]=0;continue
                at,idx,use=current[key]
                if idx<step or at<turn:raise ValueError("negative delay")
                age[r,i]=1 if idx==step else min(5,2+at-turn)
                role[r,i]=use;next_order[r,i]=idx-step
                count[r,i]=min(4,duration[at])
        if order_rows:raise ValueError("no event")
    if not np.array_equal(age>=0,primary[:,None]&(slot>=0)):raise ValueError("hand coverage")

    # Match only the first genuine pre-action fork. Future labels are
    # exclusively fitted to the examples in the same training split.
    take=np.zeros(n,np.int8)
    first=np.full(n,-1,np.int32)
    sorted_rows=defaultdict(list)
    for r,k in enumerate(h[:,0]):sorted_rows[int(k)].append(r)
    for a,b in zip(u["active"],u["base"]):
        for i,j in zip(sorted_rows[a],sorted_rows[b]):
            if not (h[i,1]==h[j,1] and h[i,2]==h[j,2] and h[i,3]==h[j,3]):break
            if chosen[i]==chosen[j]:continue
            if (np.array_equal(g[i],g[j]) and np.array_equal(x[loc[i]:loc[i+1]],x[loc[j]:loc[j+1]]) and
                np.array_equal(y[menu[i]:menu[i+1]],y[menu[j]:menu[j+1]])):
                first[i]=j;first[j]=i
                take[i]=np.sign(int(score[a])-int(score[b]));take[j]=-take[i]
            break
    frozen=np.random.default_rng(302441+p["seed"]).permutation(s["deals"])%6==0
    if not np.array_equal(first[first[first>=0]],np.flatnonzero(first>=0)):raise ValueError("pivot")
    np.savez_compressed(work,slot=slot,age=age,role=role,count=count,order=next_order,
                        fork=first,take=take,valid=frozen)
    valid=~frozen[h[:,0]//2]
    mask=valid[:,None]&(age>=0)
    timeline=((age>=3)&(count>=2)&mask).any(1)
    summary=dict(path=path.name,sha=sha(work),teacher=s["teacher"]["file"],seed=p["seed"],
       rows=n,held=int((~valid).sum()),tokens=int(mask.sum()),same_or_later=int((mask&(age>=2)).sum()),
       next_turn=int((mask&(age>=3)).sum()),joins=int(timeline.sum()),
       links_win=int((timeline&(score[h[:,0]]==1)).sum()),first_changed=int(((take==1)&valid).sum()),
       assists=int(((h[:,11]>0)&valid).sum()))
    print("AGENDA",summary,flush=True)
    return summary

def run(c):
    c.out.mkdir()
    entries=[]
    total=sum(read(c.store/"e214"/opened(c.root,n)[0]/"summary.json")["teacher"]["rows"]
              for n in range(c.first,c.last+1))
    for n in range(c.first,c.last+1):
        loc,seal=opened(c.root,n)
        info=label(c.store/"e214"/loc,seal,c.out/("g%03d.npz"%n),c.actor)
        entries.append(dict(generation=n,**info))
        save(c.job/"public.json",dict(phase="collect",roots=sum(r["rows"] for r in entries),
             requested=total,generation=n,steps=len(entries)))
    totals={k:sum(v[k] for v in entries) for k in ("rows","held","tokens","same_or_later","next_turn","joins","links_win","first_changed","assists")}
    save(c.out/"summary.json",dict(split="train",label="visible-lifetimes-1",base=sha(c.actor),
         source=sha(__file__),streams=entries,summary=totals))
    print("TOTAL",totals,flush=True)
    save(c.job/"public.json",dict(phase="done",roots=totals["rows"],requested=totals["rows"],
                                  generation=c.last,steps=len(entries)))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","store","root","actor"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("first","last"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
