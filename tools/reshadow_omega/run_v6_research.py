"""Guard rails for the isolated, no-human-data Reshadow V6 experiment.

This command never runs production code or promotes a model. "freeze" pins sources
and seed roles; "verify" repeats the checks without writing a new plan.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN4 = Path("game/.omega-work/pure-queue-dot-gen34/g04-learn")
RUN = Path("game/.omega-work/v6-research-dot-20261209-01")
PLAN = RUN / "plan.json"
CLEAN_RUN = Path("game/.omega-work/v6-research-dot-20261209-02")
CLEAN_GENESIS = CLEAN_RUN / "genesis"
CLEAN_PINS = {
    "genesis.pt": "f41178c31f866668a3f3ffb8bf38e7bd02d534b69e9eb41a3f4d75d14c33d694",
    "genesis.rnet": "5f820ee7e7b70404fe954509f57bcb6596b1183d43c2bb521a10179b5df2955a",
    "genesis_ast_bank.json": "d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b",
    "genesis_base_vocab.json": "4bf18c09df47368c640f86d8c030fc01d27c76f4c5442fe1a9214f3a16389dca",
}
BASE = {
    "pt": (
        GEN4 / "learner/policy_v2_raw.pt",
        "e80aa9097a5174d23b4f389819574ed5d83dd3cfb80c8a76f40f890906689571",
    ),
    "rnet": (
        GEN4 / "learner/policy_v2_raw.rnet",
        "8fea109b4bf9c7be3ce9bbb85558219b465b3bfbd73714fe593bb279f3d7b67e",
    ),
}
PILOT_ACCEPT = "81788a51a62f0a63feb51154827987b9f9d47ba155a7d061f112d41e493d2daf"
SEEDS = {
    "a": tuple(range(2026120901, 2026120911)),
    "train_bc": tuple(range(2026120911, 2026120925)),
    "holdout": tuple(range(2026120951, 2026120965)),
}

def in_root(root: Path, relative: Path) -> Path:
    path = root / relative
    if path.resolve(strict=False) != path.absolute() or not path.is_relative_to(root):
        raise ValueError(f"unexpected redirected path: {relative}")
    return path

def check_seed_roles(roles: dict[str, tuple[int, ...]]) -> None:
    if set(roles) != {"a", "train_bc", "holdout"}:
        raise ValueError("all three seed roles are required")
    used: set[int] = set()
    for role, values in roles.items():
        if not values or len(set(values)) != len(values) or used.intersection(values):
            raise ValueError(f"missing, duplicate, or overlapping seeds: {role}")
        if any(type(seed) is not int or not 0 < seed < 2**31 for seed in values):
            raise ValueError(f"invalid signed-32-bit seed: {role}")
        used.update(values)

def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def diagnostic_plan_bytes(root: Path) -> bytes:
    check_seed_roles(SEEDS)
    accepted_path = in_root(root, GEN4 / "accepted.json")
    accepted = json.loads(accepted_path.read_text(encoding="utf-8-sig"))
    if accepted.get("schema") != "omega-pilot-accept/v1" or accepted.get("receiptPin") != PILOT_ACCEPT:
        raise ValueError("clean Gen4 acceptance pin mismatch")
    base = {}
    for kind, (relative, expected) in BASE.items():
        actual = sha256_file(in_root(root, relative))
        if actual != expected:
            raise ValueError(f"clean Gen4 {kind} checksum mismatch")
        base[kind] = {"path": relative.as_posix(), "sha256": actual}
    value = {
        "schema": "reshadow-v6-local-plan/v1",
        "kind": "research-only",
        "clean_pilot_accept": PILOT_ACCEPT,
        "base": base,
        "seeds": SEEDS,
        "constraints": {
            "human_games": False, "legacy_teacher": False, "cloud_peak_weights": False,
            "puzzle_training": False, "published_eval_training": False, "cloud_writes": False,
            "visible_model_inputs_only": True, "new_local_output_only": True,
        },
        "gates": {
            "a": "fresh engine action -> visible post-state -> verified model update",
            "b": "bounded complete-turn search -> ordered replay -> matched-cost comparison",
            "c": "same root -> independently replayed terminal improvement -> verified model update or no targets",
            "evaluation": "independent seeds, same cost and zero search split; smoke is not skill",
        },
    }
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def clean_plan_bytes(root: Path) -> bytes:
    seeds = dict(SEEDS, a=(2026120905, 2026120906))
    check_seed_roles(seeds)
    relative = CLEAN_GENESIS / "manifest.json"
    manifest_path = in_root(root, relative)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if (manifest.get("schema") != "omega-random-genesis/v1"
          or manifest.get("producer") != "cpu-random-initialization"
          or manifest.get("seed") != 2026120989
          or manifest.get("optimizerSteps") != 0
          or manifest.get("parentModels") != []
          or manifest.get("trajectories") != []
          or manifest.get("architecture") != {"dim": 32, "heads": 4, "layers": 1, "version": 5}
          or manifest.get("files") != CLEAN_PINS):
        raise ValueError("fresh random genesis contract mismatch")
    for name, digest in CLEAN_PINS.items():
        if sha256_file(in_root(root, CLEAN_GENESIS / name)) != digest:
            raise ValueError(f"fresh genesis {name} checksum mismatch")
    value = {
        "schema": "reshadow-v6-local-plan/v2",
        "kind": "research-only",
        "base": {
            "producer": manifest["producer"], "seed": manifest["seed"], "parent_models": [],
            "optimizer_steps": 0, "manifest": relative.as_posix(),
            "manifest_sha256": sha256_file(manifest_path), "files": CLEAN_PINS,
        },
        "seeds": seeds,
        "excluded": ["human matches", "teacher", "trained ancestors", "old Peak",
                     "Gen4 diagnostics", "P02", "previous frozen panels", "hidden observations"],
        "constraints": {"new_local_output_only": True, "cloud_writes": False,
                        "compose_a_then_c_from_same_random_genesis": True},
    }
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "verify"))
    parser.add_argument("--diagnostic-gen4", action="store_true", help="verify the separate tooling-only predecessor")
    args = parser.parse_args()
    try:
        expected = diagnostic_plan_bytes(ROOT) if args.diagnostic_gen4 else clean_plan_bytes(ROOT)
        relative = PLAN if args.diagnostic_gen4 else CLEAN_RUN / "plan.json"
        target = in_root(ROOT, relative)
        if args.mode == "freeze":
            target.parent.mkdir(exist_ok=True)
            try:
                with target.open("xb") as stream:
                    stream.write(expected)
            except FileExistsError:
                pass
        if target.read_bytes() != expected:
            raise ValueError("existing frozen plan differs; never overwrite")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"V6 preflight refused: {exc}\n")
    print(f"V6_PRE_FLIGHT_VERIFIED {hashlib.sha256(expected).hexdigest()} {relative.as_posix()}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
