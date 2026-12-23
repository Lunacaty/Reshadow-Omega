"""Training-only signed releases and proved completion sequences.

One-step matches are distinguished from the entire suffix. There is no
preparation label from a proof arm. Each non-free menu is tied to its owner.
"""
from collections import Counter,defaultdict
import gzip
import numpy as np
from .wave_client import HandoffSample
from .bridge_fit import read,sha,ROSTER,ANCHOR
from .prefix_credit import _signature
from .score_window import reserve

LOCK={
    49:('49_hold','1ad5caba771722ae8a0b258f8005f435d238a29fe2afa30fe0836bf51392cc1e'),
    50:('50_price','da285f5299e3d343286b76dbbfd4d11fd6d644722d1e71dcdd5d07101ffa4245'),
    51:('51_bundle','93029f57bef4639a74a38bdd7abbdb3577e8aa72c3dfcf4bef39b929d157370e'),
    52:('52_supply','c6d7a10429feeba038e9f1c50643459220fdb39ec4474db5caadcc77230ae88e')}
FIELDS="global_vec entity entity_rule event event_subject_rule event_target_rule legal subject target action_rule product_rule material_ptr material_idx old_logits".split()

def evidence(rows,p,tag):
    if tag in (49,50):
        j=p["prefix"][0]
        q,r,s,t,a,b,k=rows[j]
        if (s,r,k)!=(0,5,1) or p["parent"]!=q:raise ValueError("bad first entry")
        x,y=p["first"],p["second"]
        if not y:return None
        return j,a,b,x[1]-x[0],y[1]-y[0]
    j=p["root"]
    q,r,t,b,*options=rows[j]
    if r!=5 or q!=p["parent"] or b!=options[0]:raise ValueError("bad first entry")
    twin=tag==51
    x=p["first"]if twin else p["base"]
    y=p["second"]if twin else None
    if twin and not y:return None
    path=p["prefix"]if twin else p["onward"]
    # Precommitted, not selected for its outcome. A change wins attribution
    # only if the exact future after that one action belongs to the actor.
    for k,j2,j3 in ((1,7,6),(3,9,3),(2,8,2)):
        if options[k]==b or path.get(str(j2)) or (twin and path.get(str(j3))):continue
        return j,options[k],b,x[k]-x[0],(y[k]-y[0]if twin else None)
    return None

def proof(p):
    arms=(4,6,2,3)
    for i,r in enumerate(arms):
        ids=p["proof"].get(str(r))
        if p["assisted"][i]>p["base"][i]:
            if not ids:raise ValueError("unexplained endpoint")
            # Prioritize the unmodified root, not selection for density of rewards.
            return r,ids
    return None

def stamp(s,tag,name,preference,strength):
    if not 0<=s.parent_id<1_000_000 or not s.training_eligible:raise ValueError("unusable example")
    old=int(s.old_logits.argmax())
    if not 0<=preference<len(s.legal) or (s.is_handoff and old!=s.b):raise ValueError("wrong choice")
    ht=reserve("rescues-"+str(tag),s.parent_id)
    s.parent_id+=tag*1_000_000
    s.section=name;s.best=int(preference);s.power=float(strength);s.held=ht
    return s

def ingest(base,tag,pl,protocol):
    directory,digest=LOCK[tag]
    path=base/("v9_campaign_"+directory)
    if path.resolve()!=path or sha(path/"outcome.json")!=digest:raise ValueError("source changed")
    receipt=read(path/"outcome.json")
    expected={"plan.json","runtime_v9.json","timing_links.json","timing_visible.gz",
            "wave/protocol.json","wave/models.json","wave/wave_accounting.json"}
    if tag==52:expected.add("finish_visible.gz")
    if (set(receipt["receipt"])!=expected or any(sha(path/k)!=v for k,v in receipt["receipt"].items())):
        raise ValueError("wrong recording")
    info=read(path/"plan.json");w=read(path/"wave/protocol.json")
    m=read(path/"wave/models.json");n=receipt["parents"]
    if (any(info[k]!=pl[k]for k in ("generation","actor","weights","campaign"))
            or w["mode"]!="natural" or w["split"]!="train" or w["seed_domain"]!=0
            or w["roster_sha256"]!=ROSTER or w["seed"]!=info["seed"] or w["count"]!=n or n!=info["starts"]
            or w["seed"]==protocol["seed"] or not w["maturity"] or bool(w.get("supply_pair"))!=(tag==52)
            or m["version"]!=info["generation"] or m["accepted_parent_prefix"]!=n
            or m["weights"]["anchor"]!=m["weights"]["student"] or m["weights"]["student"]!=info["actor"]
            or m["weights"]["opponent"]!=ANCHOR
            or any(w[k]!=protocol[k]for k in ("graph_sha256","rule_tree_sha256"))):
        raise ValueError("not a sealed train-only contrast")
    a=read(path/"timing_links.json");links=a["rows"];samples=[];cases={};helps={};counts=Counter()
    for p in a["plans"]:
        if tag==52 and (rec:=proof(p)):
            r,ids=rec
            for step,j in enumerate(ids):
                if a["helps"][j][:2]!=[p["parent"],r] or j in helps:raise ValueError("wrong proof owner")
                helps[j]=(step,len(ids))
        row=evidence(links,p,tag)
        if not row:continue
        j,move,old,d,y=row
        if j in cases or not 0<=p["parent"]<n or move==old:raise ValueError("aliased question")
        counts["considered"]+=1
        if y is not None and d*y<0:counts["conflict"]+=1;continue
        weight=(d+y)*.5 if y is not None else .5*d
        if weight==0:continue
        cases[j]=(move,old,weight)
    for kind,rows,lookup in [("timing",links,cases)]+([("finish",a["helps"],helps)]if tag==52 else []):
        with gzip.open(path/(kind+"_visible.gz"),"rb")as tape:
            for j,row in enumerate(rows):
                v={k:np.load(tape,allow_pickle=False)for k in FIELDS}
                if j not in lookup:continue
                if kind=="timing":
                    p=row[0];r=row[1];t=row[3]if tag<51 else row[2]
                    move,b,d=lookup[j]
                    target=move if d>0 else b
                    scale=abs(d);step=0;section="spend"
                else:
                    p,r,t,move,b=row
                    step,length=lookup[j]
                    target=move;scale=1/length;section="finish"
                z=v["old_logits"]
                if (len(z)!=len(v["legal"]) or not np.isfinite(z).all() or z.argmax()!=b
                        or not 0<=move<len(z) or move==b):raise ValueError("wrong observation/decision")
                s=HandoffSample(parent_id=p,version=info["generation"],k=step+1,arm_role=r,
                    seat=0,turn=t,a=move,b=b,is_handoff=True,is_natural_student=False,visible_row=j,**v)
                if sum(_signature(s,i)==_signature(s,target)for i in range(len(z)))!=1:
                    counts["aliased"]+=1;continue
                samples.append(stamp(s,tag,section,target,scale))
                counts[section+("_propose" if target!=b else "_reject")]+=1
            if tape.read(1):raise ValueError("unused observations")
    # No false completion by omitting an ambiguous link in a winning chain.
    missing={i for i in helps}-{s.visible_row for s in samples if s.section=="finish"}
    reject={a["helps"][i][0]+tag*1_000_000 for i in missing}
    samples=[s for s in samples if s.parent_id not in reject or s.section!="finish"]
    counts["excluded_routes"]=len(reject)
    counts["direct_parents"]=len({s.parent_id for s in samples if s.section=="spend"})
    counts["suffix_parents"]=len({s.parent_id for s in samples if s.section=="finish"})
    return samples,dict(counts)
