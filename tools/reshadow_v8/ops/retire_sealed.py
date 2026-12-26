"""Retire only redundant archived training telemetry when temporary storage is low.

Requires: original client archive hash, member hash, independent server receipt,
closed successful job, exact same current bytes and no open handle. This is a
single pass rather than a new daemon. The recovery index remains beside the
original data; checkpoints, training sources, logs and all other projects are
outside the allowlist. No recursive operations.
"""
from pathlib import Path
import os, re, sys, json, fcntl, time
from storage_care import available,b,t,event,HERE,is_own,token,file_hash,safe,in_use,running
from replay_receipts import eligible
LEDGER=Path(__file__).resolve().parent/"replay-v8-field-02.json"
DIGEST="ace478ae65734d59d26029c30a7b8ef88e39b3196289450bc35cf86ae8a028dc"
M=1024**2

def recognized(record,cache):
    name,receipt=record["archive"],record["receipt"]
    if not re.fullmatch(r"e[0-9a-z-]+\.tar\.gz",name):return False
    if not re.fullmatch("[a-f0-9]{64}",receipt):return False
    # The new stream is hashed in flight rather than retained as a file
    # on the allocation. Its client ledger is pinned above. Match the
    # server's own exact summary and raw data bytes independently.
    return cache.get(name,receipt)==receipt and bool(re.fullmatch("[0-9a-f]{64}",record["server"]))

def evidence():
    if not safe(LEDGER,b) or file_hash(LEDGER)!=DIGEST:raise ValueError("different ledger")
    return json.loads(LEDGER.read_text())

def transfer(commit=False):
    os.umask(0o077)
    index=evidence();existing=json.loads((HERE/"local-verified.json").read_text())
    start=available()[1];moved=0;rows=0;owned=0;matched=0
    if commit and (start>=2400 or not running() or (HERE/"STOP").exists()):
        print("reserve adequate or user paused",start);return
    with (HERE/"guard.lock").open("a+") as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        opened=in_use()
        # Latest generated receipts and the explicitly protected research
        # anchors are never cooled. Prioritize the largest proven duplicates.
        for rel,info in sorted(index.items(),key=lambda kv:-kv[1]["bytes"]):
            if commit and (available()[1]>=3250 or (HERE/"STOP").exists()):break
            if not eligible(rel):continue
            tag=rel.split("/")[0]
            if int(tag[1:]) not in {259,261,265,268,270,275} or not is_own(tag):continue
            if rel!=tag+"/arena/private_steps.jsonl.gz":continue
            if not info["archive"].startswith(tag+"-"):continue
            summary=t/tag/"summary.json"
            if not safe(summary,t) or file_hash(summary)!=info["server"]:continue
            flag=b/"jobs"/tag/"result.code"
            if not safe(flag,b) or flag.read_text().strip()!="0":continue
            p=t/rel
            if not safe(p,t):continue
            tok=token(p)
            if tok[:2] in opened or tok[2]!=info["bytes"] or p.stat().st_nlink!=1:continue
            owned+=1
            if not recognized(info,existing):continue
            matched+=1
            if info["sha"]!=file_hash(p) or token(p)!=tok:continue
            if commit:
                if tok[:2] in in_use() or not running():continue
                sidecar=p.with_name(p.name+".client-archive.json")
                record=dict(member=rel,backed_up_on="EroPC",manifest=LEDGER.name,**info)
                if sidecar.exists():
                    if not safe(sidecar,t) or json.loads(sidecar.read_text())!=record:continue
                else:
                    with sidecar.open("x") as f:
                        json.dump(record,f);f.flush();os.fsync(f.fileno())
                if token(p)!=tok or tok[:2] in in_use():continue
                event("duplicate-telemetry",file=rel,size=tok[2],sha=info["sha"],archive=info["archive"])
                p.unlink()
            moved+=tok[2];rows+=1
        print("committed" if commit else "eligible",dict(rows=rows,owned=owned,receipts=matched,
              MiB=moved//M,before=start,after=available()[1]))
if __name__=="__main__":
    if sys.argv[1:] not in (["status"],["retire"]):raise SystemExit("use status or retire")
    transfer(sys.argv[1]=="retire")
