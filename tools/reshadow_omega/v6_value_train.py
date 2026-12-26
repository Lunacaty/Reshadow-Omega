"""R2 terminal-only WDL update. This entry never accepts or opens a holdout."""
import argparse,json,sys
from pathlib import Path
from v6_value_contract import *
def main(argv=None):
    q=argparse.ArgumentParser(__doc__);q.add_argument("--capture",required=True);q.add_argument("--expected-capture-sha256",required=True);q.add_argument("--producer",required=True);q.add_argument("--expected-producer-sha256",required=True);q.add_argument("--audit-only",action="store_true");a=q.parse_args(argv)
    p,m=plans();pin(a.capture,a.expected_capture_sha256);pin(a.producer,a.expected_producer_sha256)
    rows,proof=capture(a.capture,TRAIN,p["parentRnetSha256"]); counts={str(i):sum(r["label"]==i for r in rows) for i in (0,1,2)}
    receipt=dict(schema="reshadow-v6-value-verified-step/v1",round2PlanSha256=PLAN,registrationSha256=REG,parentPtSha256=p["parentPtSha256"],parentRnetSha256=p["parentRnetSha256"],bankSha256=p["bankSha256"],inputCaptureSha256=a.expected_capture_sha256.lower(),collectorBinarySha256=a.expected_producer_sha256.lower(),collectorSourceSha256=digest(SOURCE),trainSeeds=TRAIN,heldoutInputs=0,acceptedGames=len(rows),labelCounts=counts,roots=proof,optimizerSteps=0)
    if not a.audit_only:
        from v6_value_omega_step import run_step
        dest=R/"round2/value";step=run_step(R/"c/candidate.pt",R/"genesis/genesis_ast_bank.json",architecture(p),rows,dest)
        need(set(step["changedKeys"])<=KEYS and bool(step["changedKeys"]),"unexpected parameter mutation")
        receipt.update(stepSha256=digest(dest/"step.json"),valuePtSha256=digest(dest/"candidate.pt"),valueRnetSha256=digest(dest/"candidate.rnet"),changedKeys=step["changedKeys"],optimizerSteps=1)
        pin(R/"c/candidate.pt",p["parentPtSha256"])
        with (dest/"learner-receipt.json").open("x",encoding="utf8") as f:json.dump(receipt,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in receipt.items() if k!="roots"},sort_keys=True))
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,KeyError,RuntimeError) as e:sys.exit("REFUSED: "+str(e))
