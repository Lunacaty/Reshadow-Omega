"""Build the realized shared-prefix tree of six actual full games per deal.

There is deliberately no "best subsequent line" label in the collector.
Only siblings with the same past decisions can become a continuation.
"""
from pathlib import Path
import argparse,json
import torch,numpy as np
from viable_programs import Family,FAMILY,seal_family,N,CODE
from wave import game_stream,V8RuleBank,semantics,sha,save

def members(bits):
    return [i for i in range(N) if bits>>i&1]

def check(tr,score):
    count=len(score)
    nodes={};bad=set();reasons={}
    def fail(root,why):
        bad.add(root);reasons[why]=reasons.get(why,0)+1
    for row in tr["tree"]:
        i,t,bits,depth,size=row[:5];d=i//N;code=(d,bits)
        if code in nodes or members(bits)[0]!=i%N:fail(d,"multiple records")
        nodes[code]=row
    signatures=set()
    for row in tr["record"]:
        i,t,bits,depth,size=row[:5];d=i//N;k=(d,bits)
        ref=nodes.get(k)
        sub=members(bits)
        if (ref is None or i%N not in sub or not np.array_equal(ref[1:5],row[1:5]) or
            not np.array_equal(ref[5:][sub],row[5:][sub]) or (i,bits) in signatures):
            fail(d,"unstable fork")
        signatures.add((i,bits))
    for d in range(count):
        seen=0
        def follow(bits,depth):
            nonlocal seen
            subset=members(bits)
            at=nodes.get((d,bits))
            if at is None:
                ix=N*d+np.asarray(subset)
                if np.ptp(score[d,subset])!=0 or (tr["leaf"][ix]!=bits).any() or (tr["depth"][ix]!=depth).any():
                    fail(d,"terminal mismatch")
                return
            children={}
            if at[3]!=depth:fail(d,"depth mismatch")
            seen+=1
            for j in subset:
                if (N*d+j,bits) not in signatures:fail(d,"unsupported member")
                a=int(at[5+j])
                children[a]=children.get(a,0)|(1<<j)
            if len(children)<2:fail(d,"empty fork");return
            for tag in children.values():follow(tag,depth+1)
        follow((1<<N)-1,0)
        if seen>N-1:fail(d,"oversized tree")
    mask=np.ones(count,bool)
    if bad:mask[list(bad)]=False
    return mask,reasons

def run(c):
    if c.count%544:raise ValueError("complete conditioned schedule required")
    torch.set_num_threads(1);c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    family=seal_family(c,bank)
    ids=np.arange(c.count)
    rng=np.random.default_rng(c.seed+41871)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*N;seats=seat.repeat(N);roles=np.arange(n)%N
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist()))
    save(c.out/"protocol.json",dict(schema=CODE,split="train",seed=c.seed,branches=N,roots=c.count,
          actor=sha(c.direct),finish=sha(c.finish),family=sha(family),lines=0,bank=bank.rules_hash,
          hands="G81",arms=list(FAMILY),bridge=sha("wave.py"),driver=sha(__file__),
          engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json")))
    expert=Family(c,bank,seats,roles,family)
    def report(out,rows,done,total,t,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
                                   workers=c.workers,games=done))
        print("PATHS",phase,done,total,int(rows),round(t,1),expert.nodes,flush=True)
    games,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",
                         expert,report,guide=guide,branches=N,details=True)
    result=games[:,1].reshape(-1,N)
    if np.any(result==-1):raise ValueError("unfinished games")
    tr,stamp=expert.archive(c.out)
    opening=tr["opening"].reshape(-1,N)
    if np.any(opening<0) or np.any(np.ptp(opening,1)!=0):raise ValueError("changed mulligan")
    score=np.where(result==-2,.5,(result==seat[:,None]).astype(float))
    valid,reasons=check(tr,score)
    path=c.out/"value.npz"
    np.savez_compressed(path,terminal=score,valid=valid)
    metrics=dict(deals=c.count,complete=c.count,unknown=0,mismatched=0,
          valid_support=int(valid.sum()),issues=reasons,discarded=int((~valid).sum()),
          tree_nodes=len(tr["tree"]),forks=int(len(tr["record"])),rows=expert.rows,
          later=int((tr["last"]>tr["first"]).sum()),different=int((np.ptp(score,1)>0).sum()),
          points=score.sum(0).tolist(),timing=t,trace=stamp,terminal=sha(path),family=sha(family),
          receipt=sha(c.out/"arena/games.jsonl"))
    save(c.out/"summary.json",metrics);print("SEALED",metrics,flush=True)
    report(games,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("job","out","direct","bank","finish","previous"):p.add_argument("--"+name,type=Path,required=True)
    for name in ("seed","count","workers","lanes"):p.add_argument("--"+name,type=int,required=True)
    run(p.parse_args())
