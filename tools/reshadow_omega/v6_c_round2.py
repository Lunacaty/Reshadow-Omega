"""R2 auxiliary same-root route preference. It is NOT on-policy PPO or a strength claim.
Gate frozen BEFORE B2 outcomes: 48 useful native rows for each arm, verified complete
incumbents; one paired root preference only if both salts non-worse and >=1 strict.
Fewer rows are diagnostic only. Matching forward counts does not match CPU/time.
"""
import argparse,collections,hashlib,json,math,sys
from pathlib import Path
from v6_c_reanalysis import (sha,need,digest,pin,parse,integer,provenance_scan,catkey,legal_hash,seed_mix,winval,
                            strict_projection,observation,PROJECTION)
from v6_value_contract import R,ROOT,PLAN,plans,architecture
TRAIN=frozenset(range(2026121101,2026121115))
SCHEMA="reshadow-v6b2-pair/v1"
RECEIPT="ee092f1e96e5df39c72dee034c9b05674918f08dfb554dfe7a0f1088ff314b99"
PT="52621f947f06a24f0c24537ed108e3898af809b49acbb15510d6b362550ebcf2"
RNET="db4fdb9b867fea5bcad143aca046dfca7d9cb6df113e097f4069a35e776278ce"
B2_SRC="964b7c9be1c1ef96967671c4c790d1a6d0ee254dad73fd1cc09ca6b627ed555b"
B2_DLL="dd6d6c7feea1668a09682b333cead0f03a3a45878c8439069681f537dfb0f3c1"
ACTOR=R/"round2/actor"
def admit_actor():
    p,_=plans();pin(ACTOR/"receipt.json",RECEIPT);a=parse((ACTOR/"receipt.json").read_text("utf-8-sig"))
    need(a["schema"]=="reshadow-v6-round2-actor/v1" and a["planSha256"]==PLAN and a["actorPtSha256"]==PT and a["actorRnetSha256"]==RNET and a["bankSha256"]==p["bankSha256"] and a["heldoutInputs"]==0 and not a["cloudWrites"] and a["parentCompletionSha256"]==p["parentCompletionSha256"] and set(p["seeds"]["turnSearchTrain"])==TRAIN,"R2 actor receipt or training split unbound")
    pin(ACTOR/"actor.pt",PT);pin(ACTOR/"actor.rnet",RNET)
    pin(R/"round2/a/update/receipt.json",a["aReceiptSha256"]);pin(R/"round2/value/learner-receipt.json",a["valueReceiptSha256"])
    return p,a
def plan_hash(plan):
    fields=("phase","key","visible","legalContext","choice","seat")
    need(isinstance(plan,list) and all(isinstance(k,dict) and set(k)==set(fields) for k in plan),"wrong ordered TurnStep members")
    arr=[{key:step[key] for key in fields} for step in plan]
    # C# System.Text.Json default escaping; preserve canonical TurnStep member order.
    t=json.dumps(arr,ensure_ascii=False,separators=(",",":")).replace('\\"',r'\u0022')
    def esc(c):
        if ord(c)<128:return (r"\u%04X"%ord(c)) if c in "<>&+'" else c
        b=c.encode("utf-16-be")
        return "".join(r"\u%04X"%int.from_bytes(b[i:i+2],"big") for i in range(0,len(b),2))
    return hashlib.sha256("".join(esc(c) for c in t).encode("utf8")).hexdigest()
def ledger(a,common):
    points=a.get("checkpoints");need(isinstance(points,list),"native checkpoint ledger missing")
    if common==0 and not points and not a.get("plan"):return
    need(points,"no actual complete incumbent")
    h=plan_hash(a["plan"]);need(a.get("planHash")==h,"selected plan digest mismatch")
    prev=(-1,-1,-1.0);chosen=[]
    for p in points:
        need(isinstance(p,dict),"bad native checkpoint")
        n,e,w=p.get("netRows"),p.get("engineEdges"),p.get("wallMs")
        need(integer(n) and prev[0]<n<=a["paidNetRows"] and integer(e) and prev[1]<=e<=a["paidEngineEdges"] and type(w) in (int,float) and math.isfinite(w) and prev[2]<=w<=a["paidWallMs"]+1e-6,"nonmonotonic, duplicate or unpaid native checkpoint")
        need(sha(p.get("planHash")) and integer(p.get("completedCount")) and integer(p.get("firstFamilies")) and 1<=p["firstFamilies"]<=p["completedCount"],"no completed searched action family")
        if n==common:chosen.append((p["planHash"],e,w))
        prev=(n,e,w)
    need(len(chosen)==1 and chosen[0][:2]==(h,a["engineEdges"]) and abs(chosen[0][2]-a["wallMs"])<=1e-6,"no independently matched selected ledger timestamp/edges/plan")
def check_cost(x):
    need(x.get("requestedNetRows")==48 and x.get("edgeCap")==256 and x.get("wallCapMs")==1500,"unregistered compute contract")
    common=x.get("commonNetRows");need(integer(common) and 0<=common<=48 and x.get("hitRequested") is (common==48),"wrong common native checkpoint")
    need(x.get("actorReceiptSha256")==RECEIPT and x.get("planSha256")==PLAN,"wrong actor or R2 plan proof")
    for side in ("control","candidate"):
        a=x[side]
        for k in ("netRows","engineEdges","paidNetRows","paidEngineEdges"):need(integer(a.get(k)) and a[k]>=0,"invalid metering count")
        for k in ("wallMs","paidWallMs"):need(type(a.get(k)) in (int,float) and math.isfinite(a[k]) and a[k]>=0,"invalid wall clock")
        need(a["netRows"]==common and a["paidNetRows"]>=common and a["engineEdges"]<=a["paidEngineEdges"] and a["wallMs"]<=a["paidWallMs"]+1e-6,"reported checkpoint/paid cost mismatch")
        ledger(a,common)
        need(a["engineEdges"]<=256 and a["wallMs"]<=1500,"selected checkpoint exceeds declared hard cap")
    shared={p["netRows"] for p in x["control"]["checkpoints"]} & {p["netRows"] for p in x["candidate"]["checkpoints"]}
    need(common==max((j for j in shared if j>0),default=0),"reported checkpoint is not the greatest real common count")
    return common==48
def evidence_row(x, fp=RNET):
    need(isinstance(x,dict) and x.get("schema")==SCHEMA,"wrong evidence schema")
    need(x.get("source")=="autonomous-selfplay" and x.get("split")=="train","refused fixture, holdout or unproven origin")
    provenance_scan(x)
    seed=x.get("episodeSeed"); need(integer(seed) and seed in TRAIN,"not registered C train seed")
    need(isinstance(x.get("rnetSha256"),str) and x["rnetSha256"].lower()==fp==RNET,"behavior model identity mismatch")
    viewer=x.get("viewer"); need(integer(viewer) and viewer in (0,1),"invalid root viewer")
    need(integer(x.get("worldSeed")) and integer(x.get("rolloutRngSeed")),"missing paired RNG provenance")
    need(x["worldSeed"]==seed_mix(seed,70421) and x["rolloutRngSeed"] in (seed_mix(seed,80881),seed_mix(seed,80882)),"unregistered world or continuation RNG")
    root=x.get("rootVisibleHash");lc=x.get("rootLegalHash");need(sha(root) and sha(lc),"missing root/ordered legal digest")
    keys=x.get("rootLegalKeys");need(isinstance(keys,list) and 1<len(keys)<=4096 and all(isinstance(k,str) for k in keys),"missing canonical action order")
    vals=[parse(k) for k in keys];need(all(isinstance(v,dict) for v in vals) and len({catkey(v) for v in vals})==len(keys),"ambiguous canonical action")
    need(legal_hash(keys)==lc.lower(),"ordered canonical legal hash mismatch")
    obs=observation(x.get("rootObservation"),len(keys))
    if fp == RNET:
        need(x.get("observationContract")==x.get("behaviorProjection")==PROJECTION,"missing matched actor observation provenance")
        strict_projection(obs)
        need(x.get("hiddenPerturbationInvariant") is True and x.get("projectionImplementation")=="A-ProjectStrict-direct-port","missing B hidden-world falsification check")
        need(x.get("comparison")=="complete-own-turn-route" and x.get("firstPlayer")==viewer==(seed//2)%2,"wrong formal route/seating protocol")
    budget=check_cost(x)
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
    if not budget:return seed,None,"budget_shortfall"
    if ci==wi:return seed,None,"same_entry"
    if wv<=cv:return seed,None,"route_tied_or_worse"
    return seed,dict(obs=obs,controlIndex=ci,candidateIndex=wi,margin=wv-cv,episodeSeed=seed,
                     rootVisibleHash=root,rootLegalHash=lc,worldSeed=x["worldSeed"],rolloutRngSeed=x["rolloutRngSeed"],
                     controlReplayId=cr,candidateReplayId=wr,controlValue=cv,candidateValue=wv), "strict_win"
def group(records):
    groups=collections.defaultdict(list); exclusions={}; seen_salts=set()
    for no,record in enumerate(records,1):
        try:
            x=record
            if x.get("schema")=="reshadow-v6b2-exclusion/v1":
                seed=x.get("episodeSeed")
                need(x.get("split")=="train" and integer(seed) and seed in TRAIN and seed not in exclusions and not groups.get(seed),"invalid duplicated exclusion")
                reason=x.get("error")
                need(reason in ("no eligible natural root","no matched certified route","alternate concealed deal did not reproduce exact checkpoint/plan"),"unrecognized exclusion")
                if reason!="no eligible natural root":need(x.get("rnetSha256")==RNET and integer(x.get("commonNetRows")),"unbound exclusion")
                exclusions[seed]={"no eligible natural root":"no_natural_root","no matched certified route":"no_matched_certified_route","alternate concealed deal did not reproduce exact checkpoint/plan":"hidden_perturbation_not_invariant"}[reason];continue
            seed,row,reason=evidence_row(x,RNET)
            salt=x["rolloutRngSeed"];need((seed,salt) not in seen_salts,"duplicate continuation salt")
            need(seed not in exclusions,"evidence contradicts root exclusion")
            seen_salts.add((seed,salt))
            # Deliberately compare plan inventory, observer input and root before reading labels.
            stable={k:x.get(k) for k in ("viewer","firstPlayer","worldSeed","rootVisibleHash","rootLegalHash","rootLegalKeys","rootObservation","rnetSha256","split")}
            stable["budget"]=[x["commonNetRows"],x["hitRequested"],[(x[k]["netRows"],x[k]["engineEdges"],x[k]["paidNetRows"],x[k]["paidEngineEdges"],[(z["netRows"],z["engineEdges"],z["planHash"],z["completedCount"],z["firstFamilies"]) for z in x[k]["checkpoints"]]) for k in ("control","candidate")]]
            stable["plans"]=[[x[k].get("rootActionIndex"),x[k].get("plan")] for k in ("control","candidate")]
            sig=hashlib.sha256(catkey(stable).encode()).hexdigest()
            groups[seed].append((salt,sig,row,reason,x))
        except (ValueError,TypeError,KeyError,AttributeError) as e:raise ValueError(f"rejected evidence line {no}: {e}") from e
    rows=[]; counts=collections.Counter()
    counts.update(exclusions.values())
    for seed,pairs in sorted(groups.items()):
        need(len({p[1] for p in pairs})==1,"matched root or plan mismatch between rollouts")
        if len(pairs)!=2:counts["incomplete_rollout_pair"]+=1;continue
        reasons=[p[3] for p in pairs]
        if any(r in ("no_engine_terminal","unverified_replay","same_entry","budget_shortfall") for r in reasons):
            counts[next(r for r in reasons if r in ("no_engine_terminal","unverified_replay","same_entry","budget_shortfall"))]+=1;continue
        diffs=[p[4]["candidate"]["outcome"]-p[4]["control"]["outcome"] for p in pairs]
        if min(diffs)<0 or max(diffs)<=0:
            counts["mixed_or_nonwinning"]+=1;continue
        chosen=dict(next(p[2] for p in pairs if p[2] is not None)); chosen["margin"]=sum(diffs)/2
        chosen["pairedRollouts"]=[dict(seed=p[0],control=p[4]["control"]["outcome"],candidate=p[4]["candidate"]["outcome"],
            controlReplayId=p[4]["control"]["replayId"],candidateReplayId=p[4]["candidate"]["replayId"],
            controlTrace=p[4]["control"]["repeatedReplayTraceHash"],candidateTrace=p[4]["candidate"]["repeatedReplayTraceHash"]) for p in sorted(pairs,key=lambda p:p[0])]
        rows.append(chosen);counts["strict_win"]+=1
    return rows,dict(counts),sorted(set(exclusions)|set(groups))
def main():
    q=argparse.ArgumentParser(__doc__)
    for k in ("evidence","expected-evidence-sha256","producer-source","expected-source-sha256","producer-binary","expected-binary-sha256"):
        q.add_argument("--"+k,required=True)
    q.add_argument("--apply",action="store_true");q.add_argument("--engine-admission");q.add_argument("--expected-admission-sha256")
    a=q.parse_args();p,_=admit_actor()
    need(a.expected_source_sha256.lower()==B2_SRC and a.expected_binary_sha256.lower()==B2_DLL,"only pre-inspected B2 source and binary are accepted")
    for f,h in [(a.evidence,a.expected_evidence_sha256),(a.producer_source,a.expected_source_sha256),(a.producer_binary,a.expected_binary_sha256)]:pin(f,h)
    with Path(a.evidence).open(encoding="utf-8-sig") as f: rows,counts,seeds=group(parse(l) for l in f if l.strip())
    r=dict(schema="reshadow-v6-c2/v1",actorReceiptSha256=RECEIPT,basePtSha256=PT,actorRnetSha256=RNET,round2PlanSha256=PLAN,bankSha256=p["bankSha256"],
        evidenceSha256=a.expected_evidence_sha256,producerSourceSha256=a.expected_source_sha256,producerBinarySha256=a.expected_binary_sha256,
        trainSeeds=seeds,heldoutInputs=0,counts=counts,usableTargets=len(rows),optimizerSteps=0)
    if a.apply:
        need(set(seeds)==TRAIN and not counts.get("incomplete_rollout_pair"),"partial registered cohort not trainable")
        need(a.engine_admission and a.expected_admission_sha256,"independently pinned native-meter admission required")
        pin(a.engine_admission,a.expected_admission_sha256)
        ev=parse(Path(a.engine_admission).read_text("utf-8-sig"))
        need(ev.get("schema")=="reshadow-v6b2-native-admission/v1" and ev.get("actorReceiptSha256")==RECEIPT and
             ev.get("sourceSha256")==a.expected_source_sha256.lower() and ev.get("binarySha256")==a.expected_binary_sha256.lower()
             and ev.get("evidenceSha256")==a.expected_evidence_sha256.lower() and ev.get("actualUsefulNativeRowsVerified") is True,
             "independent source/call ledger admission mismatch")
        r["nativeAdmissionSha256"]=a.expected_admission_sha256
        if rows:
            from v6_c_omega_step import run_step
            arch=dict(architecture(p),baseSha256=PT);dest=R/"round2/c"
            step=run_step(ACTOR/"actor.pt",R/"genesis/genesis_ast_bank.json",arch,rows,dest)
            r.update(optimizerSteps=1,stepSha256=digest(dest/"step.json"),candidatePtSha256=digest(dest/"candidate.pt"),candidateRnetSha256=digest(dest/"candidate.rnet"),
                     targets=[{k:v for k,v in row.items() if k!="obs"} for row in rows])
            with (dest/"admission.json").open("x",encoding="utf8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,RuntimeError,KeyError) as e:sys.exit("REFUSED: "+str(e))
