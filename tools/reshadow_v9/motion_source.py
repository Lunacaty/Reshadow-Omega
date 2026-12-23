"""Read the private training split of common-world measurements.
No isolated games, future features, WDL labels or free wins.
"""
from collections import Counter
import gzip
import numpy as np
from .bridge_fit import sha,read,ROSTER,ANCHOR
from .wave_client import HandoffSample
from .ledger_sources import FIELDS,stamp
from .menu_dynamics import validate

SCALE=np.asarray([5,5,3,3,3,3,6,6,6,6,4,2,3,3,6,4,
                  5,5,3,3,3,3,6,6,6,6],np.float32)

def label(t):
    """Mean ONLY matched pairs. No imputed health for truncated/ended worlds."""
    n=t.shape[0];validate(t,n)
    ready=(t[:,:,28]==1).all(1)
    y=np.mean(t[:,:,:26],axis=1)/SCALE
    y[~ready,16:]=0.
    signs=np.stack([t[:,:,26]==2,t[:,:,27]==2,t[:,:,27]==-2],-1).mean(1)
    return np.column_stack([y.clip(-4.,4.),signs,ready]).astype(np.float32)

def open_menus(path,pl,proto):
    if path.resolve()!=path or sha(path/"outcome.json")!=pl["motion"]:raise ValueError("untrusted menu")
    m=read(path/"outcome.json")
    if (set(m["receipt"])!={"plan.json","runtime_v9.json","wave/protocol.json","wave/models.json",
                "roots.json","actions.v9.gz","wave/wave_accounting.json"} or
             any(sha(path/k)!=v for k,v in m["receipt"].items())):raise ValueError("missing action proof")
    plan=read(path/"plan.json");q=read(path/"wave/protocol.json")
    models=read(path/"wave/models.json")
    if (q["roster_sha256"]!=ROSTER or not q["measure_choices"] or q["measure_width"]!=30 or
        q["mode"]!="natural" or q["split"]!="train" or q["seed_domain"]!=0 or q["count"]!=272 or
        q["seed"]!=259517179 or plan["seed"]!=q["seed"] or plan["actor"]!=pl["actor"]
        or plan["weights"]!=pl["weights"] or models["weights"]["student"]!=pl["actor"] or
        models["weights"]["opponent"]!=ANCHOR or models["accepted_parent_prefix"]!=272 or
        any(q[k]!=proto[k] for k in ("rule_tree_sha256","graph_sha256"))):
        raise ValueError("not an eligible training menu")
    games=read(path/"roots.json");seen=Counter()
    if len(games)!=m["measured"]["offered"]:raise ValueError("bad count")
    with gzip.open(path/"actions.v9.gz","rb")as f:
        for k,(p,t,n,j) in enumerate(games):
            seen[p,t]+=1
            arrays={key:np.load(f,allow_pickle=False)for key in FIELDS}
            y=np.load(f,allow_pickle=False)
            if (not 0<=p<272 or not 1<=t<=12 or seen[p,t]>2 or y.shape[0]!=n or n!=len(arrays["legal"]) or
                  arrays["old_logits"].shape!=(n,) or arrays["old_logits"].argmax()!=j):
                raise ValueError("foreign visible menu")
            row=HandoffSample(parent_id=p,version=pl["generation"],k=t,arm_role=5,seat=0,turn=t,
                 a=j,b=j,is_handoff=False,is_natural_student=False,visible_row=k,**arrays)
            row.effects=label(y)
            yield stamp(row,59,"response",j,1.)
        if f.read(1):raise ValueError("unpaired measurements")
