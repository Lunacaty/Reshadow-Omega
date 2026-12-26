"""Produce a random CPU Omega genesis; never reads a checkpoint, replay or optimizer.

--ast-sha256 pins the supplied rule bank. The caller must verify its origin:
a matching hash is not proof that the rules came from the game engine.
"""
import argparse
import hashlib
import json
import platform
import re
from pathlib import Path

import torch

import omega_core as core


def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()


def digest_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


def rule_projection(raw, semantics="ordered"):
    """Keep rule AST/facts and optional engine-printed rule order, never role labels."""
    if semantics not in ("ordered", "legacy"):
        raise ValueError("only ordered/executable or legacy/numeric AST is supported")
    if "semanticMode" in raw and raw["semanticMode"] != semantics:
        raise ValueError("declared AST semanticMode conflicts with requested semantics")
    if raw.get("explicitAstParents", True) is not True:
        raise ValueError("only explicit AST parents are supported")
    cards = raw["cards"]
    vocab = raw["tokenVocab"]
    if not cards or not vocab or len({int(c["cardId"]) for c in cards}) != len(cards):
        raise ValueError("empty bank or duplicate card IDs")
    ids = set(vocab.values())
    if len(ids) != len(vocab) or any(type(i) is not int for i in ids) or ids != set(range(len(ids))):
        raise ValueError("expected contiguous token IDs from zero")
    out = []
    for index, c in enumerate(cards):
        if c.get("index", index) != index:
            raise ValueError("card index does not match ordered position")
        fields = ("cardId", "baseCost", "baseAtk", "baseLife", "clanIdx", "kindIdx", "isToken")
        row = {k: c[k] for k in fields}
        if any(type(row[k]) is not int for k in fields[:-1]) or type(row["isToken"]) is not bool:
            raise ValueError("unexpected card facts")
        tokens = [{k: t[k] for k in ("typeId", "depth", "parentIdx", "value")} for t in c["tokens"]]
        if not tokens:
            raise ValueError("empty rule token sequence")
        for j, t in enumerate(tokens):
            if (type(t["typeId"]) is not int or t["typeId"] not in ids or
                    type(t["parentIdx"]) is not int or not -1 <= t["parentIdx"] < j or
                    type(t["depth"]) is not int or t["depth"] < 0 or
                    type(t["value"]) not in (int, float)):
                raise ValueError("invalid AST token or parent")
        if semantics == "ordered":
            # OmegaEncoder.OrderedRules serializes executable rules via AstCanonicalPrinter.
            # Trust its origin through the externally pinned bank, not arbitrary prose.
            rules = c.get("orderedRules")
            if not isinstance(rules, str) or not rules.strip():
                raise ValueError("missing engine-printed orderedRules")
            row["orderedRules"] = rules
        out.append(dict(row, index=index, tokens=tokens))
    return dict(poolId=raw["poolId"], tokenVocab=vocab, cards=out, semanticMode=semantics,
                explicitAstParents=True)


def state_digest(state):
    """Canonical digest independent of torch.save container framing."""
    h = hashlib.sha256()
    for k in sorted(state):
        t = state[k].detach().cpu().contiguous()
        h.update(json_bytes([k, str(t.dtype), list(t.shape), t.numel() * t.element_size()]))
        h.update(t.numpy().tobytes())
    return h.hexdigest()


def generate(bank_path, expected_sha256, output, seed, profile="default", semantics="ordered"):
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("seed must be an explicit 63-bit nonnegative integer")
    if profile not in ("default", "smoke"):
        raise ValueError("unknown profile")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256):
        raise ValueError("invalid AST SHA-256")
    src, dest = Path(bank_path), Path(output)
    if src.suffix.lower() != ".json":
        raise ValueError("input must be a game rules JSON")
    content = src.read_bytes()
    if digest_bytes(content) != expected_sha256.lower():
        raise ValueError("AST SHA-256 mismatch")
    bank = rule_projection(json.loads(content.decode("utf-8-sig")), semantics)
    projected = json_bytes(bank)
    dim, heads, layers = ((core.DEFAULT_D_MODEL, core.DEFAULT_N_HEADS, core.DEFAULT_N_LAYERS)
                          if profile == "default" else (32, 4, 1))
    # A new directory is the writer's exclusive reservation. A failed partial
    # directory has no manifest and must never be resumed or treated as valid.
    dest.mkdir(exist_ok=False, parents=False)
    nthreads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]), torch.device("cpu"), torch.no_grad():
            torch.default_generator.manual_seed(seed)
            model = core.ReshadowOmegaModel(bank, d_model=dim, n_heads=heads, n_layers=layers,
                                            arch_version=core.DEFAULT_ARCH_VERSION).eval()
            sd = model.state_dict()
            root_digest = state_digest(sd)
            torch.save(sd, dest / "genesis.pt")
            model.export_rnet(str(dest / "genesis.rnet"))
    finally:
        torch.set_num_threads(nthreads)
    (dest / "genesis_ast_bank.json").write_bytes(projected)
    (dest / "genesis_base_vocab.json").write_bytes(json_bytes(dict(
        poolId=bank["poolId"], tokenVocab=bank["tokenVocab"],
        baseCardIds=[c["cardId"] for c in bank["cards"]])))
    names = ("genesis.pt", "genesis.rnet", "genesis_ast_bank.json", "genesis_base_vocab.json")
    report = dict(schema="omega-random-genesis/v1", seed=seed, profile=profile, semantics=semantics, explicitAstParents=True,
                  architecture=dict(version=model.arch_version, dim=dim, heads=heads, layers=layers),
                  producer="cpu-random-initialization", parentModels=[], trajectories=[],
                  optimizerSteps=0, stateSha256=root_digest, inputRuleBankSha256=expected_sha256.lower(),
                  files={name: digest_file(dest / name) for name in names},
                  sourceSha256={p.name: digest_file(p) for p in
                                (Path(__file__), Path(core.__file__), Path(core.__file__).with_name("gpu_timeslice.py"))},
                  runtime=dict(torch=torch.__version__, python=platform.python_version(),
                               numpy=core.np.__version__, device="cpu", threads=1),
                  scope="Random root only; not certification of rules origin, subsequent actors or training.",
                  knownArchitecturePrior="Omega V5 derives card_threat from selected rule-token names.")
    # Publish the completion marker only after all four files have been hashed.
    tmp = dest / "manifest.partial"
    tmp.write_bytes(json_bytes(report))
    tmp.replace(dest / "manifest.json")
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--ast-sha256", required=True)
    p.add_argument("--out", required=True, help="new directory under an existing parent; never overwritten")
    p.add_argument("--seed", required=True, type=int)
    p.add_argument("--profile", choices=("default", "smoke"), default="default")
    p.add_argument("--semantics", choices=("ordered", "legacy"), default="ordered",
                   help="ordered adds canonical executable rule strings; legacy uses numeric AST only")
    a = p.parse_args(argv)
    try:
        result = generate(a.ast_bank, a.ast_sha256, a.out, a.seed, a.profile, a.semantics)
    except (ValueError, OSError, KeyError, TypeError) as e:
        p.exit(2, f"Genesis refused: {e}\n")
    print(json.dumps({"manifest": str(Path(a.out) / "manifest.json"),
                      "stateSha256": result["stateSha256"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())