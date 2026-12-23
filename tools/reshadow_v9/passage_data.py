"""Training-domain option demonstrations from a signed-off full-program wave.
Public transitions are training TARGETS, not inference features. Source is an
ordinary train wave; isolated mechanisms/hold-outs are intentionally not read."""
from collections import Counter
import gzip,json
import numpy as np
from .wave_client import HandoffSample
from .bridge_fit import sha,read,ROSTER
from .paired_evidence import FIELDS as PUBLIC
FIELDS=(*PUBLIC,"old_logits")
def reserve(family,parent):
    import hashlib
    return int.from_bytes(hashlib.sha256(f"{family}/{parent}/cut".encode()).digest()[:4],"big")%5==0

BASE="181c95528e8fae5701e3c355b881b3e17af429bb4a24a93b1016fd88c7709cdf"
START="a8596f298cdfc9aec2dd9bdf044a8c7ebaaafecdebb329389a431781f9ca6c8a"
def hand(arr):
    if len(arr)%3:raise ValueError("malformed hand")
    return {u:cost for u,_,cost in zip(*[iter(arr)]*3)}

def effect(row):
    b=row["b"];h=hand(b["hand"]);after=hand(row["next"])
    deleted=set(h)-set(after);added=set(after)-set(h)
    live=set(after)&set(h);a=b["move"];d=b["foe"]-row["foe"]
    # Each feature is an observed change, not a score. New resource and
    # commitment are distinct, as are board presence and leader damage.
    return np.asarray([a=="PlayCard",a=="FuseCards",a=="EngageAmulet",
        a in ("Evolve","SuperEvolve"),len(added),sum(after[j]==0 for j in added),
        sum(after[j]==0 and h[j]>0 for j in live),sum(h[j]==0 for j in deleted),
        sum(max(0,h[j]-after[j])for j in live),row["epoch"]!=b["epoch"],
        max(0,row["pp"]-b["pp"]),max(0,row["hp"]-b["hp"]),
        max(0,(len(row["field"])-len(b["field"]))//4),a=="Attack"and not b["face"],
        max(0,d),b["face"]],np.float32)

def bars(rows):
    turns=np.asarray([a["b"]["turn"]for a in rows])
    if np.any(np.diff(turns)<0) or turns[0]!=0:raise ValueError("turn reversal")
    effects=np.asarray([effect(x)for x in rows])
    tail=np.vstack([np.zeros((1,16),np.float32),effects.cumsum(0)])
    now=turns.searchsorted(turns,side="right")
    later=turns.searchsorted(turns+2,side="right")
    # Every decision has two separate clocks: the still-executable tail
    # including this decision, and the next two owner turns. A game ending
    # now does not train a fictitious empty next-turn plan.
    return np.concatenate((tail[now]-tail[:-1],tail[later]-tail[now]),axis=1).clip(0,1),later>now

def prepare(d):
    if d.resolve()!=d or sha(d/"outcome.json")!=BASE:raise ValueError("missing 68 commit")
    q=read(d/"outcome.json")
    for k in ("plan.json","timing_links.json","timing_visible.gz","wave/public_lines.jsonl.gz",
              "wave/protocol.json","wave/models.json"):
        if sha(d/k)!=q["receipt"][k]:raise ValueError("input changed")
    p=read(d/"wave/protocol.json")
    if not (q["actor"]==START and p["full_program"] and p["count"]==q["parents"]==272 and
            p["mode"]=="natural" and p["split"]=="train" and p["seed_domain"]==0 and p["roster_sha256"]==ROSTER and
            p["seed"]==268412867 and p["graph_sha256"]==sha(d/"wave/rule_graph.json").upper() and
            p["rule_tree_sha256"]==sha(d/"wave/rule_tree.json").upper() and
            set(read(d/"wave/models.json")["weights"].values())=={START}):
        raise ValueError("wrong actor or source")
    links=read(d/"timing_links.json");indices=links["rows"]
    groups={x["parent"]:x for x in links["traces"]}
    if set(groups)!=set(range(272)):raise ValueError("missing parent")
    accepted={};used=set()
    with gzip.open(d/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as z:
        for line in z:
            x=json.loads(line);r=x["role"];a=x["parent"];g=groups[a]
            # Use terminal wins as imitation opportunities. This is neither
            # proof of individual early choices nor a set of causal labels.
            if r not in (6,9)or g["scores"][str(r)]!=1:continue
            moves=x["rows"];ids=g["rows"][str(r)]
            if not ids:continue
            targets,mask=bars(moves)
            choices=[j for j,x in enumerate(moves) if x["b"]["pick"]!=x["b"]["raw"]]
            for i,j in zip(ids,choices,strict=True):
                b=moves[j]["b"]
                if i in accepted or indices[i]!=[a,b["turn"],b["raw"],-r if b["why"]=="verified-solver" else r,b["pick"]]:
                    raise ValueError("wrong intervention")
                accepted[i]=(targets[j],mask[j],len(ids),b["legal"])
                used.add((a,r))
    if len(indices)!=q["rows"]or not accepted:raise ValueError("empty bank")
    train=[];held=[];per=Counter(a for a,r in used)
    with gzip.open(d/"timing_visible.gz","rb")as f:
        for idx,(a,t,b,r,j) in enumerate(indices):
            raw={k:np.load(f,allow_pickle=False)for k in FIELDS}
            if idx not in accepted:continue
            y,future,n,size=accepted[idx]
            if (len(raw["legal"])!=size or not 0<=j<size or b==j or raw["old_logits"].argmax()!=b or
                raw["old_logits"].shape!=(size,)):raise ValueError("bad menu")
            s=HandoffSample(parent_id=a,version=0,k=t,turn=t,arm_role=abs(r),seat=0,
                     a=j,b=b,is_handoff=False,is_natural_student=False,**raw)
            s.effect=y;s.later=bool(future);s.mass=1./(n*per[a]);s.step=idx
            (held if reserve("passage-68",a) else train).append(s)
        if f.read(1):raise ValueError("extra data")
    if {s.parent_id for s in train}&{s.parent_id for s in held}:raise ValueError("parent overlap")
    return train,held,p
