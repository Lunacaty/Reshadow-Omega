"""Export a replay-only pure self-play prefix using the frozen train manifest."""
import argparse,gzip,json
from pathlib import Path
from .bridge_fit import ROSTER,sha

def read(x):return json.loads(x.read_text(encoding="utf-8-sig"))
def collect(job,inventory,*,mechanism_witness=False,after_replacement=False,chance_batch=0):
    if not 0<=chance_batch<=8 or chance_batch and not after_replacement:
        raise ValueError("alternate batch requires a post-replacement witness")
    if after_replacement and not mechanism_witness:
        raise ValueError("post-replacement reset needs a witnessed natural conversion")
    w=job/"corpus/wave"
    r=read(job/"receipt.json");p=read(w/"protocol.json")
    if (p["seed_domain"]!=0 or p["split"]!="train"or p["roster_sha256"]!=ROSTER or
        not p["runtime_symmetric"]or not r["only_offline_collection"]):
        raise ValueError("only actual naturally generated training tapes")
    for f in ("wave/public_lines.jsonl.gz","wave/protocol.json","wave/isolated_arms.json"):
        if sha(job/"corpus"/f)!=r["sha"][f]:raise ValueError("sealed source changed")
    schedule=p.get("full_route_train_schedule")
    if not schedule or len(schedule)!=p["count"]:
        raise ValueError("restore needs the actual precommitted training cell schedule")
    source=job.parent.name if job.name.startswith("resumed-instance-") else job.name
    games={g["parent"]:g for g in read(w/"isolated_arms.json")["rows"]}
    want_turns={}
    if mechanism_witness:
        # A diagnostic selection, never a rule or a reward. Begin with an
        # actually witnessed late conversion instead of "game ended well".
        admissions=[g for g in games.values()if (g["score"]==1 and (m:=g["mechanism"])and
          m.get("replacement") and m.get("regular_at_replacement")==10 and m.get("draws",0)>=5
          and m.get("turn")==m.get("climb_turn")==m.get("five_turn"))]
        if not admissions:raise ValueError("there is no witnessed real conversion to build this curriculum")
        g=min(admissions,key=lambda x:x["parent"])
        turn=g["mechanism"]["turn"]
        want_turns[g["parent"],0]=[turn]if after_replacement else [turn-1,turn]
        wanted={g["parent"]}
    else:
        # One trajectory per distinct candidate from the unlabelled inventory; no
        # card names, critical move indices, future outcome or deck script in the reset.
        selected={}
        for a in inventory["candidate_anchors"]:
            if a["source"]==source and a["source_receipt"]==sha(job/"receipt.json"):
                anchors=[t for t in a["anchors"]if t["own_turn"]>=3]
                if len(anchors)>=2 and a["deck"]not in selected:
                    selected[a["deck"]]=(a,anchors[1])
        choices=list(selected.values())[:4]
        if not choices:raise ValueError("no matching sealed natural origins")
        wanted={a["parent"]for a,_ in choices}
    by={}
    with gzip.open(w/"public_lines.jsonl.gz","rt",encoding="utf-8")as f:
        for row in map(json.loads,f):
            if row["parent"]not in wanted:continue
            key=(row["parent"],row["seat"])
            if key in by:raise ValueError("duplicate real seat")
            by[key]=row["rows"]
    if mechanism_witness:
        choices=[]
        for (parent,u),steps in want_turns.items():
            for turn in steps:
                rows=by[parent,u]
                if after_replacement:
                    pair=next((i+1 for i,q in enumerate(rows[:-1])if q["b"]["turn"]==turn
                        and q["b"]["epoch"]<q["epoch"] and rows[i+1]["b"]["turn"]==turn
                        and rows[i+1]["b"]["epoch"]==q["epoch"]),None)
                else:
                    pair=next((i for i,q in enumerate(rows)if q["b"]["turn"]==turn),None)
                if pair is None:raise ValueError("requested cut absent from actual natural itinerary")
                choices.append((dict(parent=parent,seat=u,opening=games[parent]["opening_sha256"]),
                                dict(own_turn=turn,owner_tape_ordinal=pair)))
    out=[]
    for a,t in choices:
        parent=a["parent"];cell=schedule[parent];g=games[parent]
        if g["opening_sha256"]!=a["opening"]or (g["deck"],g["other"],g["first"])!=(cell//28,(cell//2)%14,cell%2):
            raise ValueError("actual root in another matchup")
        u=a["seat"];turn=t["own_turn"];last=t["owner_tape_ordinal"]
        banks=[[],[]]
        for seat in (0,1):
            for j,n in enumerate(by[parent,seat]):
                if seat==u and j>last:break
                b=n["b"]
                if seat!=u and b["turn"]>turn-int(u==g["first"]):break
                e=dict(turn=b["turn"],legal=b["legal"],own_hand_faces_and_costs=[
                    v for k,v in enumerate(b["hand"])if k%3!=0])
                if seat!=u or j!=last:e.update(pick=b["pick"],move=b["move"])
                banks[seat].append(e)
        out.append(dict(parent=parent,seat=u,cell=cell,turn=turn,ordinal=last,opening_sha=a["opening"],
                        source_seed=p["seed"],tapes=banks))
        if after_replacement:out[-1].update(real_shuffle_cut=True,chance_batch=chance_batch)
    return dict(type="train-engine-prefix/1",seed_domain=0,roster=p["roster_sha256"],rules=p["rules_digest"],cases=out)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job",type=Path,required=True);p.add_argument("--inventory",type=Path)
    p.add_argument("--mechanism-witness",action="store_true")
    p.add_argument("--after-replacement",action="store_true")
    p.add_argument("--chance-batch",type=int,default=0)
    p.add_argument("--out",type=Path,required=True);z=p.parse_args()
    if not (z.inventory or z.mechanism_witness):raise ValueError("select from genuine archived ancestry")
    a=collect(z.job,read(z.inventory)if z.inventory else {},mechanism_witness=z.mechanism_witness,
              after_replacement=z.after_replacement,chance_batch=z.chance_batch)
    with z.out.open("x",encoding="utf-8")as f:json.dump(a,f,separators=(",",":"),ensure_ascii=False)
    print("prefix-only natural cases",[(x["parent"],x["seat"],x["turn"])for x in a["cases"]],flush=True)
