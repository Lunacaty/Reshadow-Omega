"""Recompute exposure from every committed trajectory, including validation rows."""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
import torch

from run_generation_study import atomic_json, digest
from train_omega import build_traj_dtype
from omega_core import CEMETERY_FEATURE_START
from training_columns import CURRENT_EPISODE, episode_wire_dtype


def gradient_isolation(states, heldout_indices, verified_core_sha):
    failures = []
    for name, stage in states.items():
        inputs = stage["identity"]["inputs"]
        if inputs.get("heldout_candidate_isolation") != "strict-v1":
            failures.append(dict(stage=name, status="failed", reason="legacy-negative-candidate-and-hidden-embedding-path"))
        elif set(inputs.get("zero_shot_indices") or []) != set(heldout_indices):
            failures.append(dict(stage=name, status="failed", reason="heldout-mask-does-not-cover-the-declared-cards"))
        elif inputs.get("source", {}).get("omega_core.py") != verified_core_sha:
            failures.append(dict(stage=name, status="missing-evidence", reason="unverified-forward-source"))
        for field in ("init_ckpt", "rnad_anchor"):
            if any(item["name"] not in states for item in inputs.get(field) or []):
                failures.append(dict(stage=name, status="missing-evidence", reason="external-initialization-lineage"))
    status = ("failed" if any(row["status"] == "failed" for row in failures)
              else "missing-evidence" if failures or not states else "passed")
    return status, failures


def core_exposure_rows(data, card_ids, combinations):
    indices = {int(card): index for index, card in enumerate(card_ids)}
    values = data["card_idx"]
    decoded = np.where(values <= -2, -2 - values, values)
    visible = data["pad_mask"] == 0
    owner = data["feats"][:, :, 1]
    # Unattributed choice candidates remain conservatively visible to both
    # sides; they cannot certify an unobserved combination.
    unknown = owner == 0
    cemetery = data["feats"][:, 0, CEMETERY_FEATURE_START:]
    result = []
    for core in combinations:
        if len(set(core)) < 2 or any(int(card) not in indices for card in core):
            raise ValueError("A declared core requires at least two distinct bank cards")
        ours, foe = [], []
        for card in core:
            index = indices[int(card)]
            matches = (decoded == index) & visible
            ours.append((data["own_bag"][:, index] > 0) | (matches & ((owner > 0) | unknown)).any(axis=1)
                | (cemetery[:, :2] == index + 1).any(axis=1))
            foe.append((data["opp_bag"][:, index] > 0) | (data["true_opp_hid_bag"][:, index] > 0)
                | (data["true_slot_cards"] == index).any(axis=1) | (cemetery[:, 2:] == index + 1).any(axis=1)
                | (matches & ((owner < 0) | unknown | (data["feats"][:, :, 0] == 5))).any(axis=1))
        result.append(np.logical_and.reduce(ours) | np.logical_and.reduce(foe))
    return result


def trajectory_exposure(path, dtype, card_ids, combinations=()):
    exposed = np.zeros(len(card_ids), dtype=bool)
    core_rows = [0] * len(combinations)
    core_episodes = [0] * len(combinations)
    episodes, rows, unique = 0, 0, set()
    with Path(path).open("rb") as source:
        version = source.read(8)
        if version not in (b"OTRAJ003", CURRENT_EPISODE):
            raise ValueError("Exposure audit requires explicit target validity and complete episodes")
        encoding = episode_wire_dtype(dtype, version)
        while header := source.read(12):
            if len(header) != 12:
                raise ValueError("Incomplete episode header")
            episode, count = struct.unpack("<qi", header)
            if episode in unique or not 1 <= count <= 100000:
                raise ValueError("Duplicate or invalid exposure episode")
            unique.add(episode)
            raw = source.read(count * encoding.itemsize)
            if len(raw) != count * encoding.itemsize:
                raise ValueError("Incomplete exposure episode")
            data = np.frombuffer(raw, dtype=encoding)
            if np.any((data["phase_flag"] & 4) == 0):
                raise ValueError("Exposure row lacks target validity")
            for values in (data["card_idx"][data["pad_mask"] == 0], data["true_slot_cards"].ravel()):
                values = np.where(values <= -2, -2 - values, values)
                valid = values[values >= 0]
                if np.any(valid >= len(card_ids)):
                    raise ValueError("Exposure card index is outside the frozen bank")
                exposed[np.unique(valid)] = True
            for field in ("own_bag", "opp_bag", "true_opp_hid_bag"):
                exposed |= data[field].any(axis=0)
            if version == CURRENT_EPISODE:
                cemetery = data["feats"][:, 0, CEMETERY_FEATURE_START:]
                if (np.any(~np.isfinite(cemetery)) or np.any(cemetery != np.floor(cemetery))
                        or np.any(cemetery < 0) or np.any(cemetery > len(card_ids))):
                    raise ValueError("Invalid cemetery summary card index")
                exposed[np.unique(cemetery[cemetery > 0].astype(np.int64) - 1)] = True
            for index, matches in enumerate(core_exposure_rows(data, card_ids, combinations)):
                core_rows[index] += int(matches.sum())
                core_episodes[index] += int(matches.any())
            episodes += 1
            rows += count
    if episodes == 0:
        raise ValueError("Empty exposure trajectory")
    return {"sha256": digest(path), "episodes": episodes, "rows": rows,
            "coreExposures": [dict(coreCardIds=core, rows=core_rows[index], episodes=core_episodes[index])
                              for index, core in enumerate(combinations)]}, exposed


def audit(directory, output):
    directory = Path(directory).resolve()
    candidate = json.loads((directory / "candidate.json").read_text(encoding="utf-8"))
    weights = directory / Path(candidate["rnet"]).name
    checkpoint = directory / Path(candidate["checkpoint"]).name
    for path, key in ((weights, "weightsSha256"), (checkpoint, "checkpointSha256")):
        if digest(path).upper() != candidate[key].upper():
            raise ValueError("Candidate output changed")
    bank_path = directory / "sv2_01_ast_bank.json"
    roster_path = directory / "rosters.json"
    for path, key in ((bank_path, "astBankSha256"), (roster_path, "trainingRosterSha256"),
                      (directory / "training-report.json", "reportSha256")):
        if digest(path).upper() != candidate[key].upper():
            raise ValueError("Candidate input/report changed")
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    teacher_provenance = None
    if candidate.get("teacherCorpusProvenanceSha256"):
        provenance_path = directory / "teacher-corpus-provenance.json"
        if digest(provenance_path).upper() != candidate["teacherCorpusProvenanceSha256"].upper():
            raise ValueError("Imported teacher provenance changed")
        teacher_provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        for name, record in teacher_provenance.items():
            if (digest(record["manifest"]) != record["manifestSha256"].lower() or
                digest(directory / name) != record["sourceSha256"].lower() or
                digest(str(directory / name) + ".capture.json") != record["sourceCaptureSha256"].lower() or
                digest(str(record["source"]) + ".capture.json") != record["sourceCaptureSha256"].lower()):
                raise ValueError("Imported teacher source no longer matches its frozen provenance")
    card_ids = np.array([entry["cardId"] for entry in bank["cards"]])
    dtype = build_traj_dtype(len(card_ids))
    roster = json.loads(roster_path.read_text(encoding="utf-8"))
    combinations = roster.get("heldOutCoreCombinations", [])
    seen = np.zeros(len(card_ids), dtype=bool)
    trajectories = {}
    for name, expected in candidate["trajectoryHashes"].items():
        path = directory / name
        if digest(path).upper() != expected.upper():
            raise ValueError("Committed training trajectory changed: " + name)
        information, exposure = trajectory_exposure(path, dtype, card_ids, combinations)
        trajectories[name] = information
        seen |= exposure

    # All learner stages must be explained, not just the final generation.
    states = {}
    for path in sorted(directory.glob("*.pt.training-state.pt")):
        state = torch.load(path, map_location="cpu", weights_only=False)
        if state.get("version") != 1 or state.get("epoch_state") is not None:
            raise ValueError("Learner checkpoint is incomplete")
        identity = state["identity"]
        inputs = identity["inputs"]
        if len(state["history"]) != inputs["epochs"]:
            raise ValueError("Learner did not complete its registered epochs")
        checkpoint_name = path.name.removesuffix(".training-state.pt")
        model = directory / checkpoint_name
        if not model.exists():
            raise ValueError("A learner stage is missing its exported model")
        vocab_path = directory / (model.stem + "_base_vocab.json")
        vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
        if vocab.get("tokenVocab") != bank["tokenVocab"] or vocab.get("baseCardIds") != card_ids.tolist():
            raise ValueError("Exported learner vocabulary differs from the frozen bank")
        for key in ("ast_bank", "traj_files", "replay_bc_file", "counterfactual_file", "init_ckpt", "rnad_anchor"):
            for item in inputs.get(key) or []:
                source = directory / item["name"]
                if digest(source).lower() != item["sha256"].lower():
                    raise ValueError("Learner input changed: " + str(source))
                if key in ("traj_files", "replay_bc_file", "counterfactual_file") and source.name not in trajectories:
                    raise ValueError("A learner consumed an unregistered trajectory")
        states[checkpoint_name] = {"stateSha256": digest(path), "checkpointSha256": digest(model), "vocabularySha256": digest(vocab_path),
                                   "identity": identity}
    expected_stages = {"stage4_bc.pt", "stage4_bootstrap.pt"} | {
        f"stage5_gen{generation}.pt" for generation in range(1, candidate["rnadGens"] + 1)}
    if set(states) != expected_stages or checkpoint.name not in states:
        raise ValueError("The complete curriculum lineage is not available")
    exposed_ids = set(int(card) for card in card_ids[seen])
    leaks = sorted(exposed_ids.intersection(roster["heldOutCardIds"]))
    core_leaks = [dict(coreCardIds=core,
        rows=sum(info["coreExposures"][index]["rows"] for info in trajectories.values()),
        episodes=sum(info["coreExposures"][index]["episodes"] for info in trajectories.values()))
        for index, core in enumerate(combinations)]
    heldout_indices = [index for index, card in enumerate(card_ids) if int(card) in roster["heldOutCardIds"]]
    gradient_status, gradient_failures = gradient_isolation(states, heldout_indices,
        digest(Path(__file__).with_name("omega_core.py")))
    core_status = "failed" if any(core["rows"] for core in core_leaks) else "passed" if combinations else "not-requested"
    # 232.md 维度6 P0 修复：单卡泄露、梯度隔离失败、或核心组合泄露任意一项触发均必须判 failed 并以非零退出码阻断
    overall_failed = bool(leaks) or (gradient_status != "passed") or (core_status == "failed")
    result = {"protocol": "omega-training-exposure-audit-v1", "status": "failed" if overall_failed else "passed",
              "scope": "all committed train and validation episodes in all curriculum stages",
              "candidateSha256": digest(weights), "checkpointSha256": digest(checkpoint),
              "vocabularySha256": states[checkpoint.name]["vocabularySha256"],
              "candidateManifestSha256": digest(directory / "candidate.json"),
              "trainingRosterSha256": digest(roster_path), "bankSha256": digest(bank_path),
              "recordedExposureCardIds": sorted(exposed_ids), "heldOutExposures": leaks,
              "heldOutCardIds": roster["heldOutCardIds"],
              "gradientIsolationProtocol": "heldout-candidate-gradient-v1",
              "gradientIsolationStatus": gradient_status, "gradientIsolationFailures": gradient_failures,
              "gradientIsolationScope": "every learner source, complete holdout mask, and closed initialization lineage",
              "heldOutCoreCombinations": combinations, "heldOutCoreExposures": core_leaks,
              "coreIsolationStatus": core_status,
              "coreIsolationScope": "same-side co-occurrence in a recorded observation or target; unknown-owner candidates conservative",
              "trajectories": trajectories, "learnerLineage": states}
    result["importedTeacherProvenance"] = teacher_provenance
    atomic_json(output, result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = audit(args.run, args.output)
    print(json.dumps({"status": result["status"], "heldOutExposures": result["heldOutExposures"],
                      "trajectories": len(result["trajectories"])}), flush=True)
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
