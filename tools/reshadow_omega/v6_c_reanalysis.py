"""V6-C: audited sibling-route preferences, distinct from PPO and evaluation.
The only target is the relative entry action of two complete plans from one
visible root. It is not an estimate of an isolated first-action effect.
"""
import argparse, collections, hashlib, json, math, os, re, sys
from pathlib import Path

SCHEMA = "reshadow-v6b-pair/v1"
TRAIN = frozenset(range(2026120911, 2026120925))
G4 = "8fea109b4bf9c7be3ce9bbb85558219b465b3bfbd73714fe593bb279f3d7b67e"
V6 = "5f820ee7e7b70404fe954509f57bcb6596b1183d43c2bb521a10179b5df2955a"
V6_PT = "f41178c31f866668a3f3ffb8bf38e7bd02d534b69e9eb41a3f4d75d14c33d694"
V6_BANK = "d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b"
V6_MANIFEST = "0870b88de1c652a7911b03508c1914437d85a9ecb22716b00f773889366c9a03"
FIELDS = ("card_idx","pad_mask","feats","own_bag","opp_bag","opp_clan","act_kind","act_src","act_dst","act_feats","legal_mask")
# Source assertions may not substitute for immutable, independently accepted producer/evidence hashes.
BAD = re.compile(r"\b(p02|teacher|human[-_ ]?(?:data|demo|replay)|archive(?:d)?|fixture|frozen[-_ ]?(?:suite|eval|benchmark)|oracle)\b", re.I)
def need(ok, reason):
    if not ok: raise ValueError(reason)
def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1<<20), b""): h.update(b)
    return h.hexdigest()
def sha(x): return isinstance(x,str) and bool(re.fullmatch(r"[0-9a-fA-F]{64}",x))
def integer(x): return type(x) is int
def no_dups(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,"duplicate JSON key");d[k]=v
    return d
def parse(s): return json.loads(s,object_pairs_hook=no_dups,parse_constant=lambda k:need(False,"non-finite JSON"))
def pin(path, expected):
    need(sha(expected) and digest(path)==expected.lower(), "source digest mismatch: "+str(path))
def provenance_scan(x):
    if isinstance(x,dict):
        for key,v in x.items():
            low=re.sub(r"[^a-z]","",key.lower())
            if any(token in low for token in ("hiddenhand","trueopp","privileged","observeronly","actualopponent","teacherlabels","humandata","hiddencards")):
                need(v is False or v is None or v == [],"non-actor or supervised evidence field: "+key)
            if key not in ("rootObservation","rootLegalKeys","key"):
                if isinstance(v,str): need(not BAD.search(v), "forbidden source tag: "+key)
                elif isinstance(v,(dict,list)): provenance_scan(v)
    elif isinstance(x,list):
        for v in x:
            if isinstance(v,(dict,list)): provenance_scan(v)
def ints(a,n,low,high): return isinstance(a,list) and len(a)==n and all(integer(x) and low<=x<=high for x in a)
def bools(a,n): return isinstance(a,list) and len(a)==n and all(type(x) is bool or (integer(x) and x in (0,1)) for x in a)
def matrix(a,n,m):
    if not isinstance(a,list): return False
    if len(a)==n and all(isinstance(row,list) for row in a):
        if not all(len(row)==m for row in a):return False
        a=[x for row in a for x in row]
    return len(a)==n*m and all(type(x) in (float,int) and math.isfinite(x) for x in a)
def observation(obs, n):
    need(isinstance(obs,dict) and set(obs)==set(FIELDS),"exact actor-visible observation fields required")
    num=len(obs["own_bag"]);need(num>0 and ints(obs["own_bag"],num,0,255) and ints(obs["opp_bag"],num,0,255),"deck bags")
    need(ints(obs["card_idx"],64,-num-2,num-1) and bools(obs["pad_mask"],64) and matrix(obs["feats"],64,56),"state tensor shape/value")
    need(integer(obs["opp_clan"]) and 0<=obs["opp_clan"]<=255,"clan id")
    need(ints(obs["act_kind"],n,0,15) and ints(obs["act_src"],n,0,63) and ints(obs["act_dst"],n,0,63),"action fields not aligned")
    need(matrix(obs["act_feats"],n,28) and bools(obs["legal_mask"],n) and all(obs["legal_mask"]),"root legal context differs")
    return obs
PROJECTION="reshadow.v6a.strict_public_action_capture.v1"
def strict_projection(o):
    need(not any(o["own_bag"]) and not any(o["opp_bag"]),"private or unapproved deck bag")
    def rows(a,n):return a if a and isinstance(a[0],list) else [a[i:i+n] for i in range(0,len(a),n)]
    ent=rows(o["feats"],56); af=rows(o["act_feats"],28);ci=o["card_idx"]; pad=o["pad_mask"]
    for i,row in enumerate(ent):
        z=row[0]
        need(z in (0,1,2,3,4,6,7) and (z==(i+1) if i<3 else z in (0,4,6,7)), "unapproved entity zone")
        need(bool(pad[i])==(z==0) and ((z not in (0,1,2,3)) or ci[i]==-1),"private card identity/padding")
        use={0,1,2,3,4,5,6,7,12,18} if i==0 else ({0} if i<3 else (set() if z==0 else set(range(10))))
        need(not any(v for k,v in enumerate(row) if k not in use),"unapproved public entity column")
    need(all(not any(v for k,v in enumerate(row) if k not in (19,24,25,26)) for row in af),"unapproved action feature")
def catkey(obj): return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True)
def seed_mix(seed, idx):
    x=(seed+0x9E3779B9*(idx+1)) & 0xffffffff
    x=((x^(x>>16))*0x85EBCA6B) & 0xffffffff
    x=((x^(x>>13))*0xC2B2AE35) & 0xffffffff
    return ((x^(x>>16))&0x7ffffffe)+1
def legal_hash(keys):
    # System.Text.Json default encoder escapes quotes IN string values as \u0022.
    s=json.dumps(keys,ensure_ascii=True,separators=(",",":")).replace('\\"',r'\u0022')
    for c in "<>&+'":s=s.replace(c,r"\u%04X"%ord(c))
    return hashlib.sha256(s.encode("utf8")).hexdigest()
def winval(w,viewer):
    need(integer(w) and w in (-2,0,1),"invalid terminal winner")
    return 0.5 if w == -2 else float(w==viewer)
def evidence_row(x, fp):
    need(isinstance(x,dict) and x.get("schema")==SCHEMA,"wrong evidence schema")
    need(x.get("source")=="autonomous-selfplay" and x.get("split")=="train","refused fixture, holdout or unproven origin")
    provenance_scan(x)
    seed=x.get("episodeSeed"); need(integer(seed) and seed in TRAIN,"not registered C train seed")
    need(isinstance(x.get("rnetSha256"),str) and x["rnetSha256"].lower()==fp and fp in (V6,G4),"behavior model identity mismatch")
    viewer=x.get("viewer"); need(integer(viewer) and viewer in (0,1),"invalid root viewer")
    need(integer(x.get("worldSeed")) and integer(x.get("rolloutRngSeed")),"missing paired RNG provenance")
    need(x["worldSeed"]==seed_mix(seed,70421) and x["rolloutRngSeed"] in (seed_mix(seed,80881),seed_mix(seed,80882)),"unregistered world or continuation RNG")
    root=x.get("rootVisibleHash");lc=x.get("rootLegalHash");need(sha(root) and sha(lc),"missing root/ordered legal digest")
    keys=x.get("rootLegalKeys");need(isinstance(keys,list) and 1<len(keys)<=4096 and all(isinstance(k,str) for k in keys),"missing canonical action order")
    vals=[parse(k) for k in keys];need(all(isinstance(v,dict) for v in vals) and len({catkey(v) for v in vals})==len(keys),"ambiguous canonical action")
    need(legal_hash(keys)==lc.lower(),"ordered canonical legal hash mismatch")
    obs=observation(x.get("rootObservation"),len(keys))
    if fp == V6:
        need(x.get("observationContract")==x.get("behaviorProjection")==PROJECTION,"missing matched actor observation provenance")
        strict_projection(obs)
        need(x.get("hiddenPerturbationInvariant") is True and x.get("projectionImplementation")=="A-ProjectStrict-direct-port","missing B hidden-world falsification check")
        need(x.get("comparison")=="complete-own-turn-route" and x.get("firstPlayer")==viewer==(seed//2)%2,"wrong formal route/seating protocol")
    t=[]
    for label in ("control","candidate"):
        arm=x.get(label);need(isinstance(arm,dict),"missing paired route")
        if not arm.get("terminal") or arm.get("scoreSource")!="engine-terminal":return seed, None,"no_engine_terminal"
        if arm.get("replayVerified") is not True:return seed,None,"unverified_replay"
        need(isinstance(arm.get("continuationFingerprint"),str) and arm["continuationFingerprint"].lower()==fp,"unmatched continuation")
        aid=arm.get("rootActionIndex");need(integer(aid) and 0<=aid<len(keys) and obs["legal_mask"][aid],"index outside ordered root")
        plan=arm.get("plan");need(isinstance(plan,list) and len(plan)>0,"empty route")
        head=plan[0];need(isinstance(head,dict) and head.get("phase")=="main" and head.get("visible")==root and head.get("legalContext")==lc and head.get("key")==keys[aid],"route start or action-order mismatch")
        for step in plan:
            need(isinstance(step,dict) and step.get("phase") in ("main","pending","choice","opening","opening-choice","end","mulligan") and sha(step.get("visible")) and sha(step.get("legalContext")),"incomplete ordered route")
        rid=arm.get("replayId");need(isinstance(rid,str) and len(rid)>=8,"missing replay identity")
        value=winval(arm.get("winner"),viewer)
        need(type(arm.get("outcome")) in (float,int) and arm["outcome"]==value,"reported terminal perspective disagrees with winner")
        need(sha(arm.get("repeatedReplayTraceHash")),"missing repeated engine replay trace digest")
        if "replayWinner" in arm:need(arm["replayWinner"]==arm["winner"],"independent replay winner differs")
        if "replayRolloutRngSeed" in arm:need(arm["replayRolloutRngSeed"]==x["rolloutRngSeed"],"independent replay seed differs")
        t.append((aid,value,rid))
    (ci,cv,cr),(wi,wv,wr)=t
    need(cr!=wr or ci==wi,"same replay used for distinct branches")
    if ci==wi:return seed,None,"same_entry"
    if wv<=cv:return seed,None,"route_tied_or_worse"
    return seed,dict(obs=obs,controlIndex=ci,candidateIndex=wi,margin=wv-cv,episodeSeed=seed,
                     rootVisibleHash=root,rootLegalHash=lc,worldSeed=x["worldSeed"],rolloutRngSeed=x["rolloutRngSeed"],
                     controlReplayId=cr,candidateReplayId=wr,controlValue=cv,candidateValue=wv), "strict_win"
def read_pairs(path,fp):
    groups=collections.defaultdict(list); exclusions=set(); seen_salts=set()
    with Path(path).open(encoding="utf-8-sig") as f:
        for no,line in enumerate(f,1):
            if not line.strip():continue
            try:
                x=parse(line)
                if x.get("schema")=="reshadow-v6b-exclusion/v1":
                    seed=x.get("episodeSeed")
                    need(x.get("split")=="train" and integer(seed) and seed in TRAIN and seed not in exclusions and not groups.get(seed),"invalid duplicated exclusion")
                    need(x.get("error")=="no eligible natural root","unrecognized exclusion");exclusions.add(seed);continue
                seed,row,reason=evidence_row(x,fp)
                salt=x["rolloutRngSeed"];need((seed,salt) not in seen_salts,"duplicate continuation salt")
                need(seed not in exclusions,"evidence contradicts root exclusion")
                seen_salts.add((seed,salt))
                # Deliberately compare plan inventory, observer input and root before reading labels.
                stable={k:x.get(k) for k in ("viewer","firstPlayer","worldSeed","rootVisibleHash","rootLegalHash","rootLegalKeys","rootObservation","rnetSha256","split")}
                stable["plans"]=[[x[k].get("rootActionIndex"),x[k].get("plan")] for k in ("control","candidate")]
                sig=hashlib.sha256(catkey(stable).encode()).hexdigest()
                groups[seed].append((salt,sig,row,reason,x))
            except (ValueError,TypeError,KeyError,AttributeError) as e:raise ValueError(f"rejected evidence line {no}: {e}") from e
    rows=[]; counts=collections.Counter()
    if exclusions: counts["no_natural_root"]=len(exclusions)
    for seed,pairs in sorted(groups.items()):
        need(len({p[1] for p in pairs})==1,"matched root or plan mismatch between rollouts")
        if len(pairs)!=2:counts["incomplete_rollout_pair"]+=1;continue
        reasons=[p[3] for p in pairs]
        if any(r in ("no_engine_terminal","unverified_replay","same_entry") for r in reasons):
            counts[next(r for r in reasons if r in ("no_engine_terminal","unverified_replay","same_entry"))]+=1;continue
        diffs=[p[4]["candidate"]["outcome"]-p[4]["control"]["outcome"] for p in pairs]
        if min(diffs)<0 or max(diffs)<=0:
            counts["mixed_or_nonwinning"]+=1;continue
        chosen=dict(next(p[2] for p in pairs if p[2] is not None)); chosen["margin"]=sum(diffs)/2
        chosen["pairedRollouts"]=[dict(seed=p[0],control=p[4]["control"]["outcome"],candidate=p[4]["candidate"]["outcome"],
            controlReplayId=p[4]["control"]["replayId"],candidateReplayId=p[4]["candidate"]["replayId"],
            controlTrace=p[4]["control"]["repeatedReplayTraceHash"],candidateTrace=p[4]["candidate"]["repeatedReplayTraceHash"]) for p in sorted(pairs,key=lambda p:p[0])]
        rows.append(chosen);counts["strict_win"]+=1
    return rows,dict(counts),sorted(exclusions|set(groups))
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("evidence","expected-evidence-sha256","behavior-rnet","expected-behavior-sha256"):
        p.add_argument("--"+name,required=True)
    for name in ("base-checkpoint","expected-base-sha256","bank","expected-bank-sha256","architecture-manifest","output"):
        p.add_argument("--"+name)
    p.add_argument("--base-lineage-receipt");p.add_argument("--expected-lineage-sha256")
    p.add_argument("--audit-only",action="store_true"); a=p.parse_args(argv)
    fp=a.expected_behavior_sha256.lower()
    need(fp==V6 or (a.audit_only and fp==G4),"training requires newly randomized registered V6 root; Gen4 diagnostic only")
    for path,fp in ((a.evidence,a.expected_evidence_sha256),(a.behavior_rnet,fp)):pin(path,fp)
    rows,counts,seeds=read_pairs(a.evidence,fp)
    stats=dict(schema="reshadow-v6c-reanalysis/v1",usableTargets=len(rows),counts=counts,trainSeeds=seeds,
               evidenceSha256=a.expected_evidence_sha256.lower(),behaviorSha256=fp,formalRoot=fp==V6,
               architecture="auxiliary same-candidate masked preference on whole-turn route entry; independent of PPO",
               optimizerSteps=0,checkpointWritten=False,heldoutInputs=0)
    if not a.audit_only:
        need(set(seeds)==TRAIN and not counts.get("incomplete_rollout_pair",0),"formal training requires all preregistered roots, both continuation salts per observed root; partial evidence is audit-only")
    if not a.audit_only and rows:
        for k in ("base_checkpoint","expected_base_sha256","bank","expected_bank_sha256","architecture_manifest","output"):
            need(getattr(a,k),f"missing {k}")
        pin(a.base_checkpoint,a.expected_base_sha256);pin(a.bank,a.expected_bank_sha256)
        pin(a.architecture_manifest,V6_MANIFEST)
        need(a.expected_bank_sha256.lower()==V6_BANK,"not registered projected rules bank")
        if a.expected_base_sha256.lower()!=V6_PT:
            need(a.base_lineage_receipt and a.expected_lineage_sha256,"A intermediate must bind immutable random-root lineage receipt")
            pin(a.base_lineage_receipt,a.expected_lineage_sha256)
            receipt=parse(Path(a.base_lineage_receipt).read_text(encoding="utf-8-sig"))
            need(receipt.get("schema")=="reshadow-v6c-admitted-parent/v1" and receipt.get("genesisPtSha256")==V6_PT
                 and receipt.get("basePtSha256")==a.expected_base_sha256.lower() and receipt.get("bankSha256")==V6_BANK
                 and receipt.get("source")=="autonomous-selfplay" and receipt.get("heldoutInputs")==0
                 and isinstance(receipt.get("trainSeeds"),list) and bool(receipt["trainSeeds"])
                 and all(integer(k) and k in range(2026120901,2026120911) for k in receipt["trainSeeds"]),
                 "A intermediate lineage or train split does not match registration")
        raw=parse(Path(a.architecture_manifest).read_text(encoding="utf-8-sig"));arch=dict(raw["architecture"] if "architecture" in raw else raw)
        need(raw.get("schema")=="omega-random-genesis/v1" and raw.get("producer")=="cpu-random-initialization" and raw.get("optimizerSteps")==0 and raw.get("parentModels")==[] and raw.get("trajectories")==[] and raw.get("files",{}).get("genesis.rnet")==V6,"not an empty-parent randomized root")
        arch.update(baseSha256=a.expected_base_sha256.lower(),bankSha256=a.expected_bank_sha256.lower())
        from v6_c_omega_step import run_step
        result=run_step(a.base_checkpoint,a.bank,arch,rows,a.output)
        stats.update(optimizerSteps=1,checkpointWritten=True,step=result,
                     targets=[{k:v for k,v in r.items() if k!="obs"} for r in rows])
    print(json.dumps(stats,ensure_ascii=True,sort_keys=True,allow_nan=False));return stats
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,RuntimeError,KeyError) as e:
        print("REFUSED: "+str(e),file=sys.stderr);sys.exit(2)
