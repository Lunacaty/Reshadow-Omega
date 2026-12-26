"""Zero search on previously unseen ordinary shuffled starts. Runs only after the checkpoint is sealed."""
from pathlib import Path
from wave import sha,save,semantics,game_stream,Greedy,V8RuleBank,load_v8_checkpoint,verify_rule_compatibility
from open_league import summary,ci
import hashlib
import struct
from contextlib import nullcontext
import torch, json, argparse, time, numpy as np


def record_decisions(policy, stream):
    """Evaluation only. Seal each unpadded observation, menu and reply, including prompts."""
    stream.write(b"V8TAPE01")
    record = struct.Struct("<5i32s")

    def recorded(step, head, slab, e, a):
        choices = policy(step, head, slab, e, a)
        rows = slab.numpy()
        actions = 16 + 52 * e
        for row, (idx, actor, ents, legal, _), choice in zip(rows, head, choices, strict=True):
            digest = hashlib.sha256(row[:16 + 52 * int(ents)])
            digest.update(row[actions:actions + 172 * int(legal)])
            stream.write(record.pack(idx, actor, ents, legal, choice, digest.digest()))
        return choices
    return recorded


def review(root,tab,bank,left,right,seed,n,lanes,workers,job,generation,record=False):
    design=dict(seed=seed,deals=n,lanes=lanes,workers=workers,release=sha('files.sha256'),
                left=sha(left),right=sha(right),bank=bank.rules_hash,table=sha(tab),
                mode="raw",unknown="retain bounds, condition paired estimate on known pairs",
                holdout="evaluation only, no action labels or scores returned to training")
    save(root/"design.json",design)
    a,ma=load_v8_checkpoint(left,"cuda");b,mb=load_v8_checkpoint(right,"cuda")
    for meta in [ma,mb]:verify_rule_compatibility(bank,None,ckpt_meta=meta)
    policy=Greedy(a,b,n*2,"cuda")
    def report(results,rows,done,total,elapsed,phase="eval"):
        x=results[results[:,0]!=-999]
        known=x[:,1]!=-1
        w=int((x[:,1]==x[:,0]%2).sum());d=int((x[:,1]==-2).sum());u=int((~known).sum())
        y=done-w-d-u
        save(job/"public.json",dict(phase=phase,generation=generation,roots=done,requested=total,workers=workers,
                                      games=done,steps=rows,wins=w,draws=d,unknown=u,losses=y))
        print("BATCH",phase,f"{done}/{total} {w}/{d}/{y}/{u} steps={rows} seconds={elapsed:.2f}",flush=True)
    tape = root/"private_tape.bin"
    with tape.open("xb") if record else nullcontext() as stream:
        if record:
            policy = record_decisions(policy, stream)
        outcome,timing=game_stream(root/"arena",bank,tab,seed,n,lanes,workers,"eval",policy,report)
    rows=sorted([json.loads(s) for s in (root/"arena/games.jsonl").open()],key=lambda g:g["id"])
    if len(rows)!=n*2 or [x["id"] for x in rows]!=list(range(2*n)):raise ValueError("missing crossover")
    pairs=[];cells=set();group={}
    for i in range(n):
        x,y=rows[2*i:2*i+2]
        if (x["lseat"],y["lseat"])!=(0,1) or any(x[k]!=y[k] for k in ("i","deck0","deck1","first","shuffle")):
            raise ValueError("seat/shuffle mismatch")
        cells.add((x["first"],x["deck0"],x["deck1"]))
        if x["known"] and y["known"]:pairs.append((x["score"]+y["score"])/2)
        for g in (x,y):group.setdefault(g["deck"+str(g["lseat"])],[]).append(g)
    if n%392==0 and len(cells)!=392:raise ValueError("incomplete grid")
    s=summary(rows)
    if record:
        if tape.stat().st_size != 8 + 52 * timing["rows"]:
            raise ValueError("incomplete decision tape")
        s["tape_sha256"] = sha(tape)
    s.update(dict(deals=n,complete_deals=len(pairs),cells=len(cells),paired_score=float(np.mean(pairs)) if pairs else None,
                 paired_bootstrap_95=ci(pairs),by_deck={k:summary(rows) for k,rows in group.items()},
                 timing=timing))
    save(root/"summary.json",s)
    print("SCORE",{k:v for k,v in s.items() if k!="by_deck"},flush=True)
    report(outcome,timing["rows"],n*2,n*2,timing["seconds"],"done")


if __name__=="__main__":
    torch.set_num_threads(1)
    p=argparse.ArgumentParser()
    for k in ("left","right","bank","job","out"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--generation",type=int,default=1)
    p.add_argument("--count",type=int,default=392)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--lanes",type=int,default=128)
    p.add_argument("--record",action="store_true",help="save private replay indices and unpadded input hashes")
    a=p.parse_args()
    a.out.mkdir()
    bank=V8RuleBank.from_json(a.bank)
    tab=a.out/"semantics.bin";semantics(tab,bank)
    review(a.out,tab,bank,a.left,a.right,a.seed,a.count,a.lanes,a.workers,a.job,a.generation,a.record)

