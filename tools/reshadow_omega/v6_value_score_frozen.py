"""Independent, no-training, 8-game WDL evaluation for the already-frozen value branch."""
import argparse, json, sys
from pathlib import Path
from v6_value_contract import *
def main():
    q=argparse.ArgumentParser(__doc__)
    for k in ("capture","expected-capture-sha256","producer","expected-producer-sha256"):q.add_argument("--"+k,required=True)
    a=q.parse_args();p,m=plans();pin(a.capture,a.expected_capture_sha256);pin(a.producer,a.expected_producer_sha256)
    rec=R/"round2/value/learner-receipt.json";pin(rec,"5a0050b76a366654e2abbad91f6f717a5af2feaeae5c4b2c7552aa822a417dba")
    tr=parse(rec.read_text("utf8"));need(tr["trainSeeds"]==TRAIN and tr["heldoutInputs"]==0 and tr["optimizerSteps"]==1,"branch not sealed")
    base=R/"c/candidate.pt";candidate=R/"round2/value/candidate.pt";pin(candidate,tr["valuePtSha256"])
    rows,proof=capture(a.capture,HOLD,p["parentRnetSha256"])
    from v6_value_holdout import score_models
    result=score_models(base,candidate,R/"genesis/genesis_ast_bank.json",
        dict(architecture(p),candidateSha256=tr["valuePtSha256"]),rows)
    receipt=dict(schema="reshadow-v6-value-holdout-receipt/v1",heldoutSeeds=HOLD,rootProofs=proof,
        inputCaptureSha256=a.expected_capture_sha256.lower(),collectorBinarySha256=a.expected_producer_sha256.lower(),
        parentBehaviorRnetSha256=p["parentRnetSha256"],trainingReceiptSha256=digest(rec),round2PlanSha256=PLAN,
        scoringCodeSha256=digest(Path(__file__).with_name("v6_value_holdout.py")),
        assessment="8 fixed games, one fixed viewer-visible root each. Descriptive paired prediction scores; not calibrated strength or gameplay evidence.",result=result)
    dest=R/"round2/value-holdout";dest.mkdir(exist_ok=False)
    with (dest/"score.json").open("x",encoding="utf8") as f:json.dump(receipt,f,indent=2,allow_nan=False)
    print(json.dumps(dict(summary=result["summary"],games=result["games"],receiptSha256=digest(dest/"score.json"),policyLogitsBitwiseIdentical=result["policyLogitsBitwiseIdentical"]),sort_keys=True))
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,KeyError,RuntimeError) as e:sys.exit("REFUSED: "+str(e))
