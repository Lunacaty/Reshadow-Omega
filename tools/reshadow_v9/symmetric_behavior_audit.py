"""Read finished symmetric V9 tapes, never starts a game or enters training.

Existing engine attribution is the strict owner-seat result. The other seat's
observable action tape is a witness to inspect, not a replacement for damage,
regular-PP or rule attribution. Game names/IDs here are REPORTING ONLY.
"""
import argparse
from collections import Counter,defaultdict
import gzip,json
from pathlib import Path
from .bridge_fit import sha

INSECT,REPLACE,CLIMB=10113140,10104120,10134310
PRODUCTS=(90073110,90073120,90073130,90074110)
TARGETS={4:"混土增幅法",8:"虫妖",12:"纯增幅法",13:"造物鱼"}
EXACT={
  8:("zero_legal","held_zero_two","spent_zero_after_two","zero_cashed_two","from20","both_and_from20"),
  13:("multiple","same_materials","playable_deferred","used_original","spent_original","copied_later"),
  4:("ten","replacement","regular_at_replacement","draws","judgment_played","from20"),
  12:("ten","replacement","regular_at_replacement","draws","judgment_played","from20")
}

def _triples(a):
    if len(a)%3:raise ValueError("wrong visible hand")
    return {k:(c,n)for k,c,n in zip(a[::3],a[1::3],a[2::3],strict=True)}

def audit_tape(rows,deck):
    have={};product={};start={};damage=defaultdict(list);changed=defaultdict(list);out={}
    k=Counter();swapped={}
    for x in rows:
        b=x["b"];t=b["turn"];p=b["src"];card=b["card"];move=b["move"]
        if t==0:continue
        n,d=_triples(b["hand"]),_triples(x["next"])
        start.setdefault(t,b["foe"])
        for j,(c,cost)in n.items():
            if cost<=0 and c!=INSECT:have.setdefault(j,t)
        k["observed_menus"]+=1
        if deck==8:
            if move in ("PlayCard","PlayVariant") and p in have and p in n and n[p][1]==0:
                age=t-have[p];k["zero_spend"]+=1;k["zero_after_two_own_turns"]+=age>=2
                if age>=2:changed[t].append(dict(played_zero=card,carried_from=have[p],played_on=t,reason=b["why"]))
            if move=="Attack" and b["face"]and card==INSECT and b["foe"]>x["foe"]:
                damage[t].append((b["foe"],x["foe"],b["why"]))
                k["roach_face_hits"]+=1
            if x["foe"]<=0 and start[t]>=20 and damage[t] and changed[t]:
                out["candidate_full_hp"]={"turn":t,"roach_attacks":damage[t],"banking":changed[t],
                                          "starting_visible_hp":start[t]}
            k["positive_turns_after_bank"]+=bool(changed[t] and damage[t] and x["foe"]<=0)
        if deck==13:
            if move=="FuseCards":
                # Fuse mutates its host in place. A changed face on the same
                # public instance is a new product, not retention of the old one.
                for m in b["mats"]or():
                    if m in n and product.get(m)==n[m][0]:k["locally_created_used_as_material"]+=1
                got={j:c for j,(c,_)in d.items()if n.get(j,(0,))[0]!=c and c in PRODUCTS}
                product.update(got)
                k["synthesized"]+=len(got)
                for card in got.values():k[f"made/{card}"]+=1
            if move in ("PlayCard","PlayVariant")and p in n and product.get(p)==n[p][0]:
                k["locally_created_directly_played"]+=1
            if product:
                product={j:c for j,c in product.items()if d.get(j,(0,))[0]==c}
        if deck in (4,12):
            if x["epoch"]>b["epoch"] and card==REPLACE:
                swapped[t]=dict(turn=t,total_pp_with_bonus=b["pp"],foe=b["foe"],reason=b["why"])
                k["swap"]+=1
            if move=="PlayCard"and card==CLIMB and t in swapped:
                k["overrun_after_same_turn_swap"]+=1
                out["candidate_swap_overrun"]={**swapped[t],"paid_overrun_from_hand":n.get(p,[None,None])[1]}
        have={j:q for j,q in have.items()if j in d}
        for j,(c,cost)in d.items():
            if cost<=0 and c!=INSECT:have.setdefault(j,t)
    return dict(k),out

def audit(job,out):
    d=job/"corpus"
    q=json.loads((job/"receipt.json").read_bytes())
    cert=json.loads((d/"corpus.json").read_bytes())
    if q["sha"]!=cert["sha"] or not q["both_seats_same_model"]:raise ValueError("source unsealed")
    names=("wave/public_lines.jsonl.gz","wave/isolated_arms.json","episodes.json")
    for n in names:
        if sha(d/n)!=q["sha"][n]:raise ValueError("changed sealed witness")
    ex=json.loads((d/names[1]).read_bytes());g={x["parent"]:x for x in ex["rows"]}
    if len(g)!=len(ex["rows"])or len(g)!=q["physical_games"]:raise ValueError("missing real games")
    exact={k:Counter()for k in TARGETS};tape={k:Counter()for k in TARGETS};witness=[]
    seen=set()
    with gzip.open(d/names[0],"rt",encoding="utf-8")as stream:
        for line in stream:
            x=json.loads(line);j,u=x["parent"],x["seat"]
            if (j,u)in seen or u not in (0,1)or x["role"]!=7 or j not in g:raise ValueError("bad tape")
            seen.add((j,u))
            a=g[j];k=a["deck" if u==0 else "other"];s=a["score"]
            if k not in TARGETS:continue
            st=tape[k];st["seen"]+=1;st["unresolved"]+=s is None
            if s is None:continue
            score=s if u==0 else 1-s;st["wins"]+=score==1
            m,w=audit_tape(x["rows"],k);st.update(m)
            st.update({f"games/{key}":1 for key,value in m.items()if value and key!="observed_menus"})
            if u==0:
                ex=exact[k];ex["seen"]+=1;ex["wins"]+=score==1
                for l in EXACT[k]:ex[l]+=(a["mechanism"]or{}).get(l,0)
            if w and len(witness)<20:witness.append(dict(parent=j,seat=u,deck=TARGETS[k],score=score,
                    evidence=w,strict_engine_metrics=(a["mechanism"]if u==0 else None)))
    if len(seen)!=2*len(g):raise ValueError("unrepresented actor")
    result=dict(kind="sealed self-play behavior audit/2",physical_games=len(g),new_games=0,
                exact_owner0={TARGETS[i]:dict(x)for i,x in exact.items()},
                visible_both_seats={TARGETS[i]:dict(x)for i,x in tape.items()},
                no_bare_net_or_independent_claim=True,witnesses=witness)
    with out.open("x",encoding="utf-8")as f:json.dump(result,f,ensure_ascii=False,indent=2)
    return {k:v for k,v in result.items()if k!="witnesses"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();print(audit(a.job,a.out))
