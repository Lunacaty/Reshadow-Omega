"""Lease-safe content sharing for completed V8 index shards only."""
import sys,os,fcntl,re
from pathlib import Path
from collections import defaultdict
# Deployed alongside the existing volume guard. No checkpoint path is eligible.
from storage_care import HERE,available,safe,file_hash,t,in_use,token,is_own,event

def merge():
    groups=defaultdict(list)
    for p in t.glob("e[0-7][0-9]/**/rule_index.json"):
        rel=p.relative_to(t);job=rel.parts[0]
        if not is_own(job) or not safe(p,t):continue
        if not (re.fullmatch(r"e[0-7][0-9]/gen_[0-9]+/data/rule_index\.json",str(rel)) or
                re.fullmatch(r"e[0-7][0-9]/parts/[0-9]+/rule_index\.json",str(rel))):continue
        if p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077:continue
        groups[file_hash(p)].append(p)
    before=available()
    count=0
    for digest,members in groups.items():
        readonly=[p for p in members if p.stat().st_mode&0o777==0o400]
        if not readonly:continue
        base=readonly[0]
        src=token(base)
        for old in members:
            tok=token(old)
            if tok[:2]==src[:2] or old.stat().st_nlink!=1:continue
            pending=old.with_name("rule_index.link.pending")
            opened=in_use()
            if tok[:2] in opened or src[:2] in opened or pending.exists() or pending.is_symlink():continue
            if token(base)!=src or file_hash(old)!=digest:raise ValueError("modified index")
            os.link(base,pending,follow_symlinks=False)
            if token(pending)!=src or tok!=token(old) or file_hash(pending)!=digest or tok[:2] in in_use():
                raise ValueError("index raced")
            os.replace(pending,old)
            if token(old)!=src:raise ValueError("link not committed")
            count+=1
            event("immutable-index",file=str(old.relative_to(t)),peer=str(base.relative_to(t)),digest=digest,length=src[2])
    after=available()
    print("INDEX",count,"BEFORE",before,"AFTER",after,flush=True)
    event("index-summary",count=count,before=before,after=after)
if __name__=="__main__":
    with (HERE/"guard.lock").open("a+") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        merge()
