"""Offline-only clock intervention receipts for one sealed training run.

The role of a clock is measured by evaluating its actual action gate and
whether dropping the schedule would also admit the intervention. This is
not fed back to the learner. Ending a turn with something payable is not
itself a claim of strategic foresight.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import argparse,gzip,json
import numpy as np
from wave import save,sha
from skill_witness import inspect


def proof(path):
    manifest=json.loads((path/"sequence.json").read_text())
    if manifest["rollouts"]!=sha(path/"assigned.npz"):raise ValueError("missing branch tape")
    config=json.loads((path/"protocol.json").read_text())
    data=json.loads((path/"programs.json").read_text())
    if config["split"]!="train" or config["branches"]!=8:raise ValueError("incorrect scope")
    m=np.load(path/"assigned.npz",allow_pickle=False)["rows"]
    order=np.argsort(m[:,0],kind="stable")
    cuts=np.r_[0,np.bincount(m[:,0].astype("i"),minlength=8*config["roots"]).cumsum()]
    games={r["id"]:r for r in map(json.loads,(path/"arena/games.jsonl").open())}
    def index(row):return row["game"] if "game" in row else row["stamp"]["i"]*8+row["stamp"]["lseat"]
    tally=defaultdict(Counter);samples=[]
    with gzip.open(path/"arena/private_steps.jsonl.gz","rt") as f:
        for i,seq in groupby(map(json.loads,f),index):
            seat=data["seat"][i//8];r=games[i];deck=r["deck"+str(seat)]
            if deck not in (8,12,13):continue
            sequence=list(seq)
            obs=m[order[cuts[i]:cuts[i+1]]]
            played=[a.get("stamp",a) for a in sequence if a.get("stamp",a)["seat"]==seat
                    and a.get("stamp",a)["legal"]>1]
            if len(played)!=len(obs):raise ValueError("incomplete choices")
            stats,witness=inspect(r,seat,sequence)
            table=tally[str(i%8)+"/"+str(deck)]
            table.update(stats)
            history=[];terminal=[]
            for pos,(record,action) in enumerate(zip(played,obs)):
                if record["turn"]!=action[1] or record["picked"]!=action[7]:raise ValueError("nonmatching action")
                if deck==8 and record.get("kind")=="EndTurn" and set(record["zero"])&set(record["playable"]):
                    via="reference" if action[2]==action[7] else ("finisher" if action[8] else "clock")
                    table[via+"Ends"]+=1
                    if via=="clock" and i%8 in (2,3,4,7) and action[10]-action[9]<=0:table["needsSchedule"]+=1
                    history.append(dict(turn=int(action[1]),via=via,mechanism=float(action[9]),
                         switched=float(action[10]),deadline=int(action[13]),plan=int(action[12])))
                if action[8]:terminal.append(int(action[1]))
            if (deck==8 and history) or (deck==12 and stats["chain"]) or (deck==13 and stats["delayForm"]):
                samples.append(dict(id=i,arm=i%8,seat=seat,deck=deck,won=r["winner"]==seat,
                     decisions=history,finishTurns=sorted(set(terminal)),events=witness))
    return dict(scope="training diagnostics only; gated and ungated end turns",
               stats={k:dict(t) for k,t in sorted(tally.items())},samples=samples,source=manifest["rollouts"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("input","out"):p.add_argument("--"+k,type=Path,required=True)
    c=p.parse_args();v=proof(c.input)
    save(c.out,v)
    for k,t in v["stats"].items():
        if k.endswith("/8"):
            print(k,{field:t.get(field,0) for field in ("w","canZero","clockEnds","needsSchedule","cashTwo","twoAndHit","plannedFull")})

