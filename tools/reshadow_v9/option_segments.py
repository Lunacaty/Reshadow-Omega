"""Resource lifetimes induce retrospective labels. Input: actor-visible train traces only.
No class is a hard-coded deck, reward or decision. No held game enters the codebook.
Only the loss and offline diagnostic use the realized trajectory.
"""
from collections import Counter
import gzip,json
import numpy as np
from .bridge_fit import sha,read,ROSTER
from .episode_bank import frames
from .episode_course import ACTOR,WEIGHTS
from .passage_data import hand,effect
FIT="799bf79762e85565f6b71f64c3ee4de2899b2355ccad515d287b9ba4f2ba568d"
PROBE="23990e1c8d8c443ac56e57ea9fa363a4db44199e3b3e4eb49df84c36d31b41e1"

def segment(rows):
    """Boundaries are turns without outstanding, subsequently used assets,
    or an actual change of deck epoch. Components can overlap and chain.
    IDs are local to a single visible trace; no face ID enters the features.
    A missing card is not evidence of use unless selected by an action.
    """
    windows=[];last_turn=-1;last_epoch=None
    for i,r in enumerate(rows):
        b=r["b"];t=b["turn"];e=b["epoch"]
        if t<last_turn or (i==0 and t):raise ValueError("nonmonotone turn")
        if not windows or e!=last_epoch:windows.append([])
        windows[-1].append((i,r))
        last_turn,last_epoch=t,e
    for parts in windows:
        born={};deployed={};edges=[]
        for i,r in parts:
            b=r["b"];h=hand(b["hand"]);after=hand(r["next"])
            field=set(b["field"][::4]);now=set(r["field"][::4])
            if b["turn"]==0:continue
            # Never count a card sent to the graveyard as a payoff by default.
            for u in set([b["src"],*(b.get("mats")or ())]):
                if u and u in h and u not in after and u in born:
                    edges.append((born[u],i,0,h[u]==0))
                if u and u in field and u in deployed and b["move"] in ("Attack","EngageAmulet"):
                    edges.append((deployed[u],i,1,False))
            for u in set(born)-after.keys():born.pop(u)
            for u in set(deployed)-now:deployed.pop(u)
            for u,cost in after.items():
                if u not in h or cost<h[u]:born.setdefault(u,i)
            for u in now-field:deployed[u]=i
        # Group the opening with the first actionable turn, not with every
        # later play of an opening card. Untied turns end the previous option.
        turns={i:r["b"]["turn"] for i,r in parts}
        chains=[(a,b,k,z)for a,b,k,z in edges if turns[a]!=turns[b]]
        split=[];ask=False;part=[]
        for i,r in parts:
            b=r["b"]
            if part and b["turn"]!=turns[part[-1][0]] and ask and not any(a<i<=c for a,c,_,_ in chains):
                split.append(part);part=[];ask=False
            part.append((i,r))
            ask|=bool(b["turn"]>0 and b["legal"]>1)
        if part:split.append(part)
        for part in split:
            positions=[i for i,r in part if r["b"]["legal"]>1]
            if not positions:continue
            lo,hi=part[0][0],part[-1][0]
            links=[(a,c,k,z) for a,c,k,z in chains if lo<=a and c<=hi]
            # Describe the realized route, not its first choice. No win,
            # actor identity, game seed, menu index or future tensor input.
            rest=[effect(r)for i,r in part if i>positions[0] and r["b"]["turn"]>0]
            early=len(rest)//2
            changes=np.asarray(rest,np.float32).reshape(-1,16)
            def tally(v):return np.log1p(v.sum(0))
            v=np.concatenate([tally(changes[:early]),tally(changes[early:]),
                np.log1p([sum(k==0 for a,c,k,z in links),sum(k==1 for a,c,k,z in links),
                          sum(z for a,c,k,z in links),sum(turns[c]-turns[a]for a,c,k,z in links)])])
            yield positions,v,len(links),turns[hi]-turns[lo]+1

def assemble(src,key):
    if key not in (FIT,PROBE) or src.resolve()!=src or sha(src/"outcome.json")!=key:
        raise ValueError("unsigned episode inputs")
    q=read(src/"outcome.json")
    for f in ("episodes.v9.gz","episodes.json","wave/public_lines.jsonl.gz","wave/protocol.json","wave/models.json"):
        if sha(src/f)!=q["sha"][f]:raise ValueError("changed source")
    proto=read(src/"wave/protocol.json")
    if not (proto["full_program"]and proto["episode_course"]and proto["mode"]=="natural"and
            proto["split"]=="train"and proto["seed_domain"]==0 and proto["roster_sha256"]==ROSTER and
            q["actor"]==ACTOR and q["source"]==WEIGHTS and
            proto["count"]==q["parents"]==(544 if key==FIT else 272) and not q["stats"]["identity_failure"]):
        raise ValueError("unusable episode bank")
    for f,m in (("rule_graph.json","graph_sha256"),("rule_tree.json","rule_tree_sha256")):
        if sha(src/"wave"/f).upper()!=proto[m]:raise ValueError("rule encoding changed")
    groups=read(src/"episodes.json")
    tape=list(frames(src/"episodes.v9.gz"))
    if len(groups)!=q["parents"]or len(tape)!=q["rows"]:raise ValueError("wrong length")
    points=[];summaries=[];claimed=set()
    with gzip.open(src/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as f:
        for line in f:
            r=json.loads(line);p=r["parent"];role=r["role"];rows=r["rows"]
            index=groups[p]["flat"if role==5 else"guided"]
            lookup={i:idx for i,idx in zip((i for i,x in enumerate(rows)if x["b"]["legal"]>1),index,strict=True)}
            for span,v,linked,turns in segment(rows):
                sec=len(points);points.append(v)
                summaries.append((len(span),linked,turns))
                for i in span:
                    k=lookup[i];s=tape[k];b=rows[i]["b"]
                    if k in claimed or (s.parent_id,s.arm_role,s.a,s.turn)!=(p,role,b["pick"],b["turn"]):
                        raise ValueError("incorrect trajectory join")
                    s.part=sec;claimed.add(k)
    if len(claimed)!=len(tape):raise ValueError("uncovered frame")
    return dict(key=key,tape=tape,groups=groups,points=np.stack(points),proto=proto,summaries=summaries)

def fit_codes(bank,k,seed):
    if bank["key"]!=FIT:raise ValueError("codebook must never fit on the diagnostic")
    a=bank["points"]
    avg=a.mean(0);scale=a.std(0).clip(.30)
    x=((a-avg)/scale).clip(-4,4)
    rng=np.random.default_rng(seed)
    means=[x[rng.integers(len(x))]]
    for _ in range(1,k):
        d=np.min([((x-z)**2).sum(1)for z in means],0)
        means.append(x[rng.choice(len(d),p=d/d.sum())])
    for _ in range(25):
        labels=np.argmin([((x-z)**2).sum(1)for z in means],0)
        if len(set(labels))!=k:raise ValueError("empty option")
        updated=np.stack([x[labels==j].mean(0)for j in range(k)])
        if np.array_equal(updated,means):break
        means=updated
    return dict(schema="span/1",mean=avg.tolist(),scale=scale.tolist(),centers=means.tolist())

def assign(bank,code):
    x=((bank["points"]-code["mean"])/code["scale"]).clip(-4,4)
    z=np.argmin([((x-m)**2).sum(1)for m in code["centers"]],0).tolist()
    tape=bank["tape"]
    for g in bank["groups"]:
        for name in ("flat","guided"):
            prev=-1
            for i in g[name]:
                s=tape[i];s.previous=prev;s.goal=prev=z[s.part]
    summary=bank["summaries"]
    return dict(segments=len(z),menus=len(tape),linked=sum(l>0 for n,l,t in summary),
                longest=max(n for n,l,t in summary),turns=max(t for n,l,t in summary),
                extended=sum(n>=5 and l>0 for n,l,t in summary),frequency=[z.count(j)for j in range(len(code["centers"]))])

def course(bank):
    """Use all steps of a genuinely better or tied-winning path. No weight
    from the held set, unresolved games or losing trajectories. Equalize
    exposure per parent; boost the first fork and split ties evenly.
    """
    if bank["key"]!=FIT:raise ValueError("train split")
    sample=[];parents=0.;tape=bank["tape"]
    for g in bank["groups"]:
        if g["first"]<0 or not g["same_inputs"]or g["old"]is None or g["new"]is None:continue
        routes=[name for name,val in (("flat",g["old"]),("guided",g["new"]))if val==1]
        if not routes:continue
        w=1. if len(routes)==1 else .35
        parents+=w
        for name in routes:
            positions=g[name]
            alt=g["flat"if name=="guided"else"guided"][g["first"]]
            for j,k in enumerate(positions):
                s=tape[k]
                s.mass=w*(1+3*(j==g["first"]))/((len(positions)+3)*len(routes))
                # Equivalent wins count as different ways to play; avoid
                # training the manager to choose between identical outcomes.
                s.choose=0. if len(routes)>1 and j<=g["first"]else 1.
                s.counter=tape[alt].goal if j==g["first"]else s.goal
                s.other=tape[alt].a if j==g["first"]else s.a
                sample.append(s)
    if not parents or abs(sum(s.mass for s in sample)-parents)>1e-5:raise ValueError("unbalanced parents")
    return sample,parents
