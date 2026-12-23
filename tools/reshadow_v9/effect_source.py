"""Frozen training menus only. No isolated files, forecasts, or unobserved rows."""
from collections import defaultdict
import json,gzip
import numpy as np
import torch
from .wave_client import HandoffSample,collate_samples_to_batch
from .paired_evidence import read_history
from .ledger_sources import stamp
from .ledger_trial import batches
from .bridge_fit import read,sha,ROSTER,ANCHOR
from . import resource_guard

FUTURE=[0,1,4,5,6,7,8,9,10,11]
SCALES=np.asarray([5,5,3,3,2,2,4,3,8,8],np.float32)

def subsequent(witness,moves):
    # The same card/action under both observed futures is one target.
    # Missing poststates (including games ended) never imply an empty hand.
    d=defaultdict(list)
    root=witness["0"]["root"]
    if len(root)!=19:raise ValueError("unrecognized summary")
    for role in ((2,1,12),(15,14,13)):
        for j,i in enumerate(role):
            if j==2 and moves[j]==moves[1]:continue
            row=witness.get(str(i),{}).get("next")
            if row is None:continue
            if len(row)!=19:raise ValueError("bad summary")
            d[moves[j]].append((np.array(row,np.float32)-np.array(root,np.float32))[FUTURE]/SCALES)
    return [(k,np.mean(v,axis=0).clip(-4,4)) for k,v in d.items()]

@torch.no_grad()
def future(path,pl,proto,model,graph,dev):
    if sha(path/"outcome.json")!="b18706750ad25b903d0af62f4489890a6370effcbc5a921ae36506fd8c873c50":
        raise ValueError("foreign branch")
    r=read(path/"outcome.json")
    keys=["wave/models.json","wave/protocol.json","wave/menu_witness.jsonl.gz","wave/links.jsonl.gz",
          "wave/visible.v9.gz","choices.json","plan.json"]
    if any(sha(path/k)!=r["receipt"][k]for k in keys):raise ValueError("unauthenticated training source")
    m=read(path/"wave/models.json");pr=read(path/"wave/protocol.json")
    if (pr["split"]!="train" or pr["seed_domain"]!=0 or pr["seed"]!=255608537 or
            m["weights"]["student"]!=pl["actor"] or m["weights"]["opponent"]!=ANCHOR or
            pr["roster_sha256"]!=ROSTER or
            any(pr[k]!=proto[k]for k in ("graph_sha256","rule_tree_sha256"))):
        raise ValueError("wrong research domain")
    data=read(path/"choices.json")["rows"]
    markers=json.loads(gzip.decompress((path/"wave/menu_witness.jsonl.gz").read_bytes()))
    if markers["fields"][:12]!=["hp","foe_hp","pp","max_pp","hand","foe_hand","board","foe_board",
                                 "can_deploy","can_attack","face_power","at_risk"]:raise ValueError("bad measures")
    parent={x[0]:x for x in data}
    if len(parent)!=len(data) or len(data)!=m["visible_rows"]:raise ValueError("duplicate decision")
    visible=read_history(path/"wave/visible.v9.gz",model.spec)
    samples=[]
    with gzip.open(path/"wave/links.jsonl.gz","rt")as tape:
        for (j,_,obs),ln in zip(visible,tape,strict=True):
            row,p,role,lane,edge,t,k,fork,a,b=json.loads(ln)
            _,u,kk,tu,first,other,runner,*_terminal=parent.pop(p)
            if (row,j,role,fork,a,b,k,t)!=(u,u,0,1,other,first,kk,tu):raise ValueError("missing true root")
            y=subsequent(markers["witness"][str(p)],(b,a,runner))
            if not y:continue
            q=HandoffSample(parent_id=p,version=pl["generation"],k=k,arm_role=0,seat=0,turn=t,**obs,
                a=a,b=b,old_logits=np.zeros(len(obs["legal"]),np.float32),is_handoff=True,
                is_natural_student=False,visible_row=row)
            q.later=y
            q.runner=runner
            samples.append(q)
    if parent:raise ValueError("missing origins")
    model.eval();model.invalidate_rule_cache()
    for batch in batches(samples):
        resource_guard.poll()
        b=collate_samples_to_batch(batch,device=dev,spec=model.spec)
        logits=model(graph,b,use_rule_cache=True)["logits"].detach().float().cpu().numpy()
        for x,y in zip(batch,logits,strict=True):
            z=y[:len(x.legal)].copy()
            if (not np.isfinite(z).all() or int(z.argmax())!=x.b or x.a==x.b or
                    not 0<=x.runner<len(z) or not 0<=x.a<len(z)):raise ValueError("off-policy branch")
            x.old_logits=z
            stamp(x,55,"response",x.b,1.)
            # The new auxiliary labels alone do not prove the observed
            # response was desirable. Never train a winner from them.
    model.invalidate_rule_cache()
    return samples
