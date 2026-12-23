"""Read only sealed, actor-visible, matched natural interventions from resolve/1.
The recommender can walk the rest of a turn; its score does NOT label this
choice. Only the exact one-move-then-actor lane is a supervisor.
"""
from collections import Counter
import gzip
import numpy as np
from .bridge_fit import sha,read,ROSTER,ANCHOR
from .wave_client import HandoffSample
from .ledger_sources import FIELDS,stamp
from .prefix_credit import _signature

def decide(x,y,mode):
    if not y:return None
    if (len(x)!=4 or len(y)!=4 or any(z not in (0,.5,1)for z in x+y) or
        mode not in ("survive","convert")):raise ValueError("wrong paired values")
    d=x[2]-x[0];h=y[2]-y[0]
    if d*h<0:return None
    if d+h>0:return "finish",True, (d+h)*.5
    if d+h<0:return "finish",False,-(d+h)*.5
    if mode=="convert" and x[0]==1 and y[0]==1:
        # No value target and no gate target for equivalent wins.
        return "demo",True,1.
    return None

def examples(base,pl,protocol):
    path=base/"v9_campaign_61_resolve"
    if path.resolve()!=path or sha(path/"outcome.json")!=pl["resolve"]:raise ValueError("unsealed")
    rec=read(path/"outcome.json")
    if (set(rec["receipt"])!={"plan.json","runtime_v9.json","wave/protocol.json",
             "timing_visible.gz","timing_links.json","wave/wave_accounting.json","wave/models.json"}
        or any(sha(path/k)!=h for k,h in rec["receipt"].items())):raise ValueError("stale proof")
    q=read(path/"wave/protocol.json");p=read(path/"plan.json");m=read(path/"wave/models.json")
    if (p["intervention"]!="resolve/1" or p["seed"]!=261917337 or p["starts"]!=544 or
        any(p[k]!=pl[k] for k in ("actor","weights","generation","campaign")) or
        not q["resolve_choices"] or not q["maturity"] or q["roster_sha256"]!=ROSTER or
        q["split"]!="train" or q["seed_domain"]!=0 or q["seed"]!=p["seed"] or q["count"]!=544 or
        m["weights"]["student"]!=pl["actor"] or m["weights"]["opponent"]!=ANCHOR or
        m["accepted_parent_prefix"]!=544 or q["mode"]!="natural" or
        any(q[k]!=protocol[k] for k in ("graph_sha256","rule_tree_sha256"))):
        raise ValueError("not a compatible natural run")
    tape=read(path/"timing_links.json")
    labels={};counts=Counter()
    for item in tape["plans"]:
        i=item["root"];x=item["first"];y=item["other"];p=item["parent"]
        if not 0<=p<544 or tape["rows"][i][:2]!=[p,5] or i in labels:raise ValueError("alias root")
        lab=decide(x,y,item["kind"])
        if lab:labels[i]=lab
    rows=[]
    with gzip.open(path/"timing_visible.gz","rb") as f:
        for i,link in enumerate(tape["rows"]):
            fields={k:np.load(f,allow_pickle=False) for k in FIELDS}
            if i not in labels:continue
            p,r,t,old,b,next_,alt,refined=link
            name,flip,w=labels[i]
            z=fields["old_logits"]
            if (r!=5 or old!=b or old!=z.argmax() or not 0<=alt<len(z) or old==alt
                    or alt!=refined or len(z)!=len(fields["legal"]) or not np.isfinite(z).all()):
                raise ValueError("unbound choice")
            s=HandoffSample(parent_id=p,version=pl["generation"],k=1,arm_role=5,seat=0,turn=t,
                  a=alt,b=old,is_handoff=True,is_natural_student=False,visible_row=i,**fields)
            goal=alt if flip else old
            if sum(_signature(s,j)==_signature(s,goal) for j in range(len(z)))!=1:
                counts["ambiguous"]+=1;continue
            s=stamp(s,61,name,goal,w)
            s.fresh_decision=True
            counts[("held_"if s.held else "train_")+name+("_move"if flip else "_keep")]+=1
            rows.append(s)
        if f.read(1):raise ValueError("unused tape")
    return rows,dict(counts)
