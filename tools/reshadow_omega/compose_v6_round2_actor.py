"""Compose verified, disjoint round-2 V6 A and WDL changes in the local actor."""
import argparse
import json
import math
from pathlib import Path

from compose_v6_first_cycle import need, path, pin, publish_once, read
from run_v6_research import CLEAN_GENESIS, CLEAN_PINS, CLEAN_RUN, sha256_file
import torch

R = CLEAN_RUN / "round2"
P = CLEAN_RUN / "c"
R2_PIN = "f0932649a3df834b494a18925dec0594e4db134c9aa85336a0b20bc096e1e4d3"

def delta(base, new):
    need(base.keys() == new.keys(), "model schemas differ")
    result = set()
    for k, x in base.items():
        y = new[k]
        need(torch.is_tensor(x) and torch.is_tensor(y) and x.shape == y.shape and x.dtype == y.dtype,
             f"tensor contract changed: {k}")
        if not torch.equal(x, y):
            need(torch.isfinite(y).all().item(), f"nonfinite update: {k}")
            result.add(k)
    return result

def merge_tensors(base, action, value, expected_action, expected_value):
    a = delta(base, action)
    v = delta(base, value)
    need(a == expected_action and v == expected_value and a and v and not a & v,
         f"round branches violate disjoint tensor contract: A={sorted(a)} WDL={sorted(v)}")
    merged = {k: action[k] if k in a else value[k] if k in v else u for k, u in base.items()}
    need(delta(base, merged) == a | v and delta(action, merged) == v and delta(value, merged) == a,
         "merge did not preserve both updates")
    return merged, sorted(a), sorted(v)

def check_sources():
    pin(R / "plan.json", R2_PIN)
    plan = read(R / "plan.json")
    need(plan["schema"] == "reshadow-v6-round2-plan/v1", "unexpected round plan")
    pin(CLEAN_RUN/"cycle-completed.json", plan["parentCompletionSha256"])
    previous = read(CLEAN_RUN/"cycle-completed.json")
    need(previous["composedCandidateVerified"] is True and previous["newRandomRoot"] is True
         and plan["parentPtSha256"] == previous["candidatePtSha256"]
         and plan["parentRnetSha256"] == previous["candidateRnetSha256"], "unexpected validated parent")
    pin(P/"candidate.pt", plan["parentPtSha256"])
    pin(P/"candidate.rnet", plan["parentRnetSha256"])
    bank = CLEAN_GENESIS/"genesis_ast_bank.json"
    pin(bank, plan["bankSha256"])
    need(plan["bankSha256"] == CLEAN_PINS["genesis_ast_bank.json"], "rule bank changed")
    pin(CLEAN_RUN/"a/update/v6a_head.pt", plan["priorAuxSha256"])
    a_dir = R/"a/update"
    v_dir = R/"value"
    a = read(a_dir/"receipt.json")
    v = read(v_dir/"learner-receipt.json")
    w = read(v_dir/"step.json")
    need(a["schema"] == "v6a-round-carry.v1" and a["round"] == 2
         and a["parentCompose"] == previous["composeReceiptSha256"] and a["parentCompletion"] == plan["parentCompletionSha256"]
         and a["registration"] == R2_PIN and a["priorHead"] == plan["priorAuxSha256"]
         and a["headInitialization"] == "strict-load-parent-A" and a["optimizerSteps"] == 1
         and a["seeds"] == plan["seeds"]["action"] and a["sampledRows"] > 0
         and a["inputs"]["base"] == plan["parentPtSha256"] and a["inputs"]["nativeActor"] == plan["parentRnetSha256"]
         and a["inputs"]["bank"] == plan["bankSha256"] and 0 <= a["nativeParityMaxAbs"] < .003
         and math.isfinite(a["gradientNorm"]["trunk"]) and a["gradientNorm"]["trunk"] > 0,
         "round2 A receipt not admitted")
    pin(R/"a/fresh-public.jsonl", a["inputs"]["capture"])
    pin(a_dir/"v6a_base.pt", a["baseOutput"])
    pin(a_dir/"v6a_head.pt", a["auxOutput"])
    need(a["auxOutput"] != plan["priorAuxSha256"], "the auxiliary head did not move")
    need(v["schema"] == "reshadow-v6-value-verified-step/v1" and v["optimizerSteps"] == 1 and v["parentPtSha256"] == plan["parentPtSha256"] and v["parentRnetSha256"] == plan["parentRnetSha256"]
         and v["bankSha256"] == plan["bankSha256"] and v["round2PlanSha256"] == R2_PIN
         and v["heldoutInputs"] == 0 and v["trainSeeds"] == plan["seeds"]["value"], "round2 WDL receipt not admitted")
    capture = Path("tools/reshadow_omega/v6_value_capture/value_terminal_0967_0974.jsonl")
    pin(capture, v["inputCaptureSha256"])
    rows = [json.loads(line) for line in path(capture).read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    need([x["episodeSeed"] for x in rows] == v["trainSeeds"] and all(
        x["schema"] == "reshadow.v6.value_terminal_capture.v1" and x["source"] == "autonomous-selfplay"
        and x["split"] == "value-train" and x["terminal"] is True and x["replayVerified"] is True
        and x["winner"] in (0,1,-2) and x["winner"] == x["replayWinner"]
        and x["traceSha256"] == x["replayTraceSha256"] and x["behaviorRnetSha256"] == plan["parentRnetSha256"]
        and x["observationContract"] == x["behaviorProjection"] == "reshadow.v6a.strict_public_action_capture.v1"
        and not any(x["obs"]["own_bag"]) and not any(x["obs"]["opp_bag"])
        for x in rows), "value capture lineage or replay differs")
    pin(v_dir/"step.json", v["stepSha256"])
    need(w["schema"] == "reshadow-v6-public-terminal-wdl-step/v1" and w["valueSteps"] == 1
         and w["policySteps"] == 0 and w["ppoSteps"] == 0 and w["games"] == len(v["trainSeeds"])
         and w["episodeSeeds"] == v["trainSeeds"] and w["baseSha256"] == v["parentPtSha256"]
         and w["checkpointRoundtrip"] is True and w["policyLogitsBitwiseIdentical"] is True
         and w["lossAfter"] < w["lossBefore"] and w["gradientNorm"] > 0
         and set(v["changedKeys"]) == set(w["changedKeys"])
         and v["valuePtSha256"] == w["candidatePtSha256"] and v["valueRnetSha256"] == w["candidateRnetSha256"],
         "round2 WDL step deviates from isolated update")
    pin(v_dir/"candidate.pt", v["valuePtSha256"])
    pin(v_dir/"candidate.rnet", v["valueRnetSha256"])
    return plan, a, v, a_dir, v_dir, bank

def test_logic():
    base = {"a": torch.tensor([1.]), "v": torch.tensor([3.]), "other": torch.tensor([9.])}
    a = dict(base, a=torch.tensor([2.]))
    v = dict(base, v=torch.tensor([4.]))
    m, da, dv = merge_tensors(base, a, v, {"a"}, {"v"})
    need(m["a"].item()==2 and m["v"].item()==4 and da==["a"] and dv==["v"], "merge test")
    for bad in (dict(v, a=torch.tensor([2.])), dict(v, v=torch.tensor([float("nan")])), dict(v, other=torch.tensor([3.]))):
        try:
            merge_tensors(base, a, bad, {"a"}, {"v"})
        except ValueError:
            pass
        else:
            raise AssertionError("conflict, NaN, or forbidden key was accepted")
    print("V6_R2_MERGE_GUARD_OK four synthetic mechanical checks; no real data writes")

def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("mode", choices=["test-logic","verify","merge"])
    mode = args.parse_args().mode
    if mode == "test-logic":
        test_logic()
        return
    plan, a, v, a_dir, v_dir, bankpath = check_sources()
    load = lambda n: torch.load(path(n), weights_only=True, map_location="cpu")
    merged, ak, vk = merge_tensors(load(P/"candidate.pt"), load(a_dir/"v6a_base.pt"),
            load(v_dir/"candidate.pt"), set(plan["allowedTensorChanges"]["action"]),
            set(plan["allowedTensorChanges"]["value"]))
    result = {"schema":"reshadow-v6-round2-actor/v1","planSha256":R2_PIN,
              "parentCompletionSha256":plan["parentCompletionSha256"],
              "aReceiptSha256":sha256_file(path(a_dir/"receipt.json")),
              "valueReceiptSha256":sha256_file(path(v_dir/"learner-receipt.json")),
              "bankSha256":plan["bankSha256"],"aKeys":ak,"wdlKeys":vk,"priorAuxSha256":plan["priorAuxSha256"],
              "newAuxSha256":a["auxOutput"],"bTrainGenerated":False,"heldoutInputs":0,"cloudWrites":0}
    if mode == "merge":
        import omega_core as core
        torch.set_num_threads(1)
        bank = read(bankpath)
        arch = read(CLEAN_GENESIS/"manifest.json")["architecture"]
        model = core.ReshadowOmegaModel(bank,d_model=arch["dim"],n_heads=arch["heads"],n_layers=arch["layers"],
                                         arch_version=arch["version"]).eval()
        model.load_state_dict(merged,strict=True)
        out = R/"actor"
        path(out).mkdir(exist_ok=False)
        torch.save(merged,path(out/"actor.pt"))
        model.export_rnet(str(path(out/"actor.rnet")))
        need(not delta(merged,load(out/"actor.pt")),"merged candidate fails serialization round trip")
        result.update(actorPtSha256=sha256_file(path(out/"actor.pt")),actorRnetSha256=sha256_file(path(out/"actor.rnet")))
        result.update(receiptSha256=publish_once(out/"receipt.json",result))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False))

if __name__=="__main__":
    main()
