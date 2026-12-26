"""C3 gate, registered B3b engine turn routes only; offline audit is default.
No automatic promotion. Under 12 comparable roots, a nonzero approved auxiliary
update is exploratory only. No evaluation seeds or policy inputs from old rounds.
"""
import argparse,collections,hashlib,json,math,sys
from pathlib import Path
from v6_c_reanalysis import (sha,need,digest,pin,parse,integer,provenance_scan,catkey,legal_hash,seed_mix,winval,
                            strict_projection,observation,PROJECTION)
from v6_c_round2 import check_cost,admit_actor,plan_hash,PT,RNET,RECEIPT,PLAN,ACTOR
from v6_value_contract import R,ROOT,architecture
BASE_C2="f548ed30da35aaa833a6478a6d0dbc9973df1b945f1004fe56dfa621805c86ea"
OMEGA_STEP="f102c6f5e99f9f029377babdb568b9c3cccfacc9c6d79ba3fe299d946351aa3c"
ALG="bb2d08842f59bb29dad317a65beb5fff51798fd10def47597e8f11b88ccbf64a"
FROZEN="32838de46c753eb23d52c080658fbb6aa07a5fb62b8a722095314981a8a09ddd"
SOURCE="9fd943a004640e4d53082d8b40bb5d2ddaefabbafb408a51b1c55ac9d1506d59"
BINARY="5fcb52168ad54ee40eb844611cef59ab7917a73a19157cca927f251036425a6b"
REG3="31f78a76f1693fb27833ffb59c6b7c39bc758285e39bac0928e2a9748e5a09ef"
TRAIN=frozenset(range(2026122101,2026122125)); HOLD=frozenset(range(2026122151,2026122165))
SCHEMA="reshadow-v6b3b-pair/v1"
LABELS={"control":"v6b3b-sequential-limited-discrepancy","candidate":"v6b3b-sequential-diverse-families"}
DIR=ROOT/"_re/astra_turn_search_v6b3b_registry_20261209"
REGP=R/"round3/plan.json"
def admit_r3():
    p,a=admit_actor();pin(REGP,REG3); j=parse(REGP.read_text("utf-8-sig"))
    need(j["schema"]=="reshadow-v6b3b-registry/v1" and j["status"]=="sealed" and j["algorithmSha256"]==ALG and j["frozenSourceSha256"]==FROZEN and j["actorPtSha256"]==PT and j["actorRnetSha256"]==RNET and j["parentActorReceiptSha256"]==RECEIPT,"unbound R3 registry")
    need(j["seeds"]["turnSearchTrain"]==sorted(TRAIN) and j["seeds"]["turnSearchHoldout"]==sorted(HOLD) and not (TRAIN&HOLD) and j["caps"]==dict(nativeRows=48,engineEdges=256,wallMs=1500) and j["gates"]["comparableCoverageBeforeUpgradeDecision"]==12 and j["gates"]["minimumSaltPairCount"]==2 and j["gates"]["keepAllRegisteredRoots"] and j["gates"]["holdoutRequiresSeparateApproval"],"R3 thresholds changed")
    f=DIR/"V6B.cs"; old=ROOT/"_re/astra_turn_search_v6b3b_20261209/V6B.cs"
    pin(f,SOURCE);pin(old,FROZEN);pin(DIR/"bin/Release/net10.0/AstraB3Registered.dll",BINARY)
    pin(Path(__file__).with_name("v6_c_round2.py"),BASE_C2);pin(Path(__file__).with_name("v6_c_omega_step.py"),OMEGA_STEP)
    marker=b"internal static class V6BEvidence{"
    def algorithm(q):
        b=q.read_bytes();need(b.count(marker)==1,"ambiguous algorithm boundary");return b.split(marker)[0]
    pre=algorithm(f);need(pre==algorithm(old) and hashlib.sha256(pre).hexdigest()==ALG,"search/meter/projection implementation drift")
    return p,j
def replay_id(seed,salt,label,plan,trace):
    # B3b HH(new{seed,salt,lab,plan,trace}) uses camelCase System.Text.Json.
    fields=("phase","key","visible","legalContext","choice","seat")
    plan=[{k:x[k] for k in fields} for x in plan]
    v=dict(seed=seed,salt=salt,lab=label,plan=plan,trace=trace)
    t=json.dumps(v,ensure_ascii=False,separators=(",",":")).replace('\\"',r'\u0022')
    def esc(c):
        if ord(c)<128:return (r"\u%04X"%ord(c)) if c in "<>&+'" else c
        b=c.encode("utf-16-be");return "".join(r"\u%04X"%int.from_bytes(b[i:i+2],"big") for i in range(0,len(b),2))
    return hashlib.sha256("".join(esc(c) for c in t).encode()).hexdigest()
def evidence_row(x,registry,fp=RNET):
    need(isinstance(x,dict) and x.get("schema")==SCHEMA,"wrong evidence schema")
    need(x.get("source")=="autonomous-selfplay" and x.get("split")=="train","refused fixture, holdout or unproven origin")
    need(x.get("registrySha256")==registry==REG3 and x.get("algorithmSha256")==ALG and x.get("frozenSourceSha256")==FROZEN,"wrong R3 registry, algorithm, or frozen source")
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
        expected=LABELS[label];need(arm.get("label")==expected,"unapproved R3 arm selector")
        if not arm.get("terminal") or arm.get("scoreSource")!="engine-terminal":return seed, None,"no_engine_terminal"
        if arm.get("replayVerified") is not True:return seed,None,"unverified_replay"
        need(isinstance(arm.get("continuationFingerprint"),str) and arm["continuationFingerprint"].lower()==fp,"unmatched continuation")
        aid=arm.get("rootActionIndex");need(integer(aid) and 0<=aid<len(keys) and obs["legal_mask"][aid],"index outside ordered root")
        plan=arm.get("plan");need(isinstance(plan,list) and len(plan)>0,"empty route")
        head=plan[0];need(isinstance(head,dict) and head.get("phase")=="main" and head.get("visible")==root and head.get("legalContext")==lc and head.get("key")==keys[aid],"route start or action-order mismatch")
        for step in plan:
            need(isinstance(step,dict) and step.get("phase") in ("main","pending","choice","opening","opening-choice","end","mulligan") and sha(step.get("visible")) and sha(step.get("legalContext")),"incomplete ordered route")
        rid=arm.get("replayId");need(isinstance(rid,str) and len(rid)>=8,"missing replay identity")
        trace=arm.get("repeatedReplayTraceHash")
        need(sha(trace) and rid==replay_id(seed,x["rolloutRngSeed"],expected,plan,trace),"terminal/replay ID not bound to actual salt, plan and trajectory")
        need(arm.get("completedSteps")==len(plan) and arm.get("error")=="" and integer(arm.get("continuationDecisions")) and arm["continuationDecisions"]>=0,"incomplete independent engine replay")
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
def group(records,registry):
    need(registry==REG3,"unregistered R3 plan")
    groups=collections.defaultdict(list); exclusions={}; seen_salts=set()
    for no,record in enumerate(records,1):
        try:
            x=record
            if x.get("schema")=="reshadow-v6b3b-exclusion/v1":
                seed=x.get("episodeSeed")
                need(x.get("split")=="train" and integer(seed) and seed in TRAIN and seed not in exclusions and not groups.get(seed),"invalid duplicated exclusion")
                need(x.get("registrySha256")==registry and x.get("algorithmSha256")==ALG,"unregistered R3 exclusion")
                reason=x.get("error")
                need(reason in ("no eligible natural root","no matched certified route","alternate concealed deal did not reproduce exact checkpoint/plan","native run rejected or timed out; raw log retained"),"unrecognized exclusion")
                if reason=="native run rejected or timed out; raw log retained":need(integer(x.get("returnCode")) and x["returnCode"]!=0,"exclusion is not a native failure")
                elif reason!="no eligible natural root":need(x.get("rnetSha256")==RNET and integer(x.get("commonNetRows")),"unbound exclusion")
                exclusions[seed]={"no eligible natural root":"no_natural_root","no matched certified route":"no_matched_certified_route","alternate concealed deal did not reproduce exact checkpoint/plan":"hidden_perturbation_not_invariant","native run rejected or timed out; raw log retained":"native_failure"}[reason];continue
            seed,row,reason=evidence_row(x,registry,RNET)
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
    rows=[]; counts=collections.Counter(); coverage=0
    counts.update(exclusions.values())
    for seed,pairs in sorted(groups.items()):
        need(len({p[1] for p in pairs})==1,"matched root or plan mismatch between rollouts")
        if len(pairs)!=2:counts["incomplete_rollout_pair"]+=1;continue
        reasons=[p[3] for p in pairs]
        if all(p[4]["commonNetRows"]==48 and all(p[4][k].get("terminal") is True and p[4][k].get("replayVerified") is True and p[4][k].get("scoreSource")=="engine-terminal" for k in ("candidate","control")) for p in pairs):
            coverage+=1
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
    return rows,dict(counts),sorted(set(exclusions)|set(groups)),coverage
COHORT_RUNNER="a1e75a94b86645fba9b96a5d3b98824080252da10cd8c7f130a1dec2aebc52a6"
def verify_cohort(evidence,evidence_sha,cohort_sha):
    path=Path(evidence).resolve();b=R/"round3/b"
    need(path==(b/"train-pairs.jsonl").resolve(),"only frozen native cohort path allowed")
    pin(DIR/"cohort.py",COHORT_RUNNER);pin(b/"cohort.json",cohort_sha);pin(path,evidence_sha)
    m=parse((b/"cohort.json").read_text("utf8"))
    need(m.get("schema")=="reshadow-v6b3b-cohort/v1" and m.get("count")==24 and m.get("holdoutRuns")==0 and m.get("optimizerSteps")==0 and m.get("registrySha256")==REG3 and m.get("algorithmSha256")==ALG and m.get("sourceSha256")==SOURCE and m.get("dllSha256")==BINARY and m.get("artifactSha256")==evidence_sha.lower(),"producer cohort source, plan, or artifact mismatch")
    slots=m.get("slots");need(isinstance(slots,list) and len(slots)==24,"missing cohort slots")
    combine=hashlib.sha256()
    for i,(seed,slot) in enumerate(zip(sorted(TRAIN),slots)):
        folder=b/"shards"/f"{i:02d}";f=folder/"sealed.jsonl";pin(f,slot.get("sha256"));blob=f.read_bytes();combine.update(blob)
        rr=[parse(l) for l in blob.decode("utf-8-sig").splitlines() if l.strip()]
        need(slot.get("episodeSeed")==seed and slot.get("index")==i and slot.get("rows")==len(rr) and len(rr) in (1,2) and all(r.get("episodeSeed")==seed and r.get("split")=="train" for r in rr),"wrong source slot/order or unexpected row count")
        need((len(rr)==2 and all(r.get("schema")==SCHEMA for r in rr)) or (len(rr)==1 and rr[0].get("schema")=="reshadow-v6b3b-exclusion/v1"),"unsealed missing second comparison")
        rc=slot.get("returnCode");need(integer(rc) and (folder/"stderr.raw").is_file(),"missing process status")
        raw=(folder/"stdout.raw").read_bytes()
        if rc==0:
            native=[parse(l) for l in raw.decode("utf-8-sig").splitlines() if l.startswith("{")]
            need(native==rr,"sealed evidence differs from original native process output")
        else:
            need(len(rr)==1 and rr[0].get("error")=="native run rejected or timed out; raw log retained" and rr[0].get("returnCode")==rc,"failed producer entered as successful")
    need(combine.hexdigest()==evidence_sha.lower(),"merged artifact differs from ordered sealed shards")
def main():
    q=argparse.ArgumentParser(__doc__);q.add_argument("--evidence",required=True);q.add_argument("--expected-evidence-sha256",required=True)
    q.add_argument("--expected-cohort-sha256",required=True)
    q.add_argument("--apply",action="store_true");q.add_argument("--admission");q.add_argument("--expected-admission-sha256")
    a=q.parse_args();p,_=admit_r3();verify_cohort(a.evidence,a.expected_evidence_sha256,a.expected_cohort_sha256)
    with Path(a.evidence).open(encoding="utf-8-sig") as f:rows,counts,seeds,coverage=group((parse(l) for l in f if l.strip()),REG3)
    r=dict(schema="reshadow-v6-c3/v1",registrySha256=REG3,actorReceiptSha256=RECEIPT,basePtSha256=PT,actorRnetSha256=RNET,bankSha256=p["bankSha256"],
        evidenceSha256=a.expected_evidence_sha256.lower(),cohortSha256=a.expected_cohort_sha256.lower(),producerSourceSha256=SOURCE,producerBinarySha256=BINARY,algorithmSha256=ALG,frozenSourceSha256=FROZEN,
        trainSeeds=seeds,heldoutInputs=0,counts=counts,completeCohort=(set(seeds)==TRAIN and not counts.get("incomplete_rollout_pair",0)),usableTargets=len(rows),
        exact48BothSaltsTerminalRoots=coverage,minimumCoverage=12,coverageGateMet=coverage>=12,claimOfStrength=False,optimizerSteps=0)
    if a.apply:
        need(r["completeCohort"],"incomplete registered cohort; no learner")
        need(a.admission and a.expected_admission_sha256,"root approval bound to sealed R3 evidence required")
        pin(a.admission,a.expected_admission_sha256);d=parse(Path(a.admission).read_text("utf-8-sig"))
        need(d.get("schema")=="reshadow-v6-c3-apply-admission/v1" and d.get("registrySha256")==REG3 and d.get("algorithmSha256")==ALG and d.get("producerBinarySha256")==BINARY and d.get("evidenceSha256")==r["evidenceSha256"] and d.get("cohortSha256")==r["cohortSha256"] and d.get("parentActorReceiptSha256")==RECEIPT and d.get("authorizedOptimizerSteps")==1 and d.get("heldoutInputs")==0 and d.get("exact48BothSaltsTerminalRoots")==coverage and d.get("usableTargets")==len(rows) and d.get("independentNativeLedgerVerified") is True,"wrong C3 apply decision")
        if rows:
            from v6_c_omega_step import run_step
            dest=R/"round3/c";step=run_step(ACTOR/"actor.pt",R/"genesis/genesis_ast_bank.json",dict(architecture(p),baseSha256=PT),rows,dest)
            r.update(optimizerSteps=1,exploratoryOnly=coverage<12,applyAdmissionSha256=a.expected_admission_sha256,
                     stepSha256=digest(dest/"step.json"),candidatePtSha256=digest(dest/"candidate.pt"),candidateRnetSha256=digest(dest/"candidate.rnet"),
                     targets=[{k:v for k,v in row.items() if k!="obs"} for row in rows])
            with (dest/"admission.json").open("x",encoding="utf8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,RuntimeError,KeyError) as e:sys.exit("REFUSED: "+str(e))
