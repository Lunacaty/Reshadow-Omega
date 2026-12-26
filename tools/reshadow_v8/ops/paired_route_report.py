"""Offline only. Compare sealed route_control and development experiments.

Each contrast uses complete, aligned openings across *all* arms. Confidence
intervals resample openings, including zeros. Mechanism counts describe the
observed histories and cannot be used as actor inputs or training labels.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import io
from itertools import groupby
import json
from pathlib import Path
import tarfile

import numpy as np
from skill_witness import inspect, FORMS

TARGETS = (8, 12, 13)
ARMS = ("base", "first", "continuation", "joint")


def load_trial(path):
    """Also read a local evidence archive without extracting it."""
    if path.is_dir():
        return path.name, lambda name: (path / name).read_bytes()
    with tarfile.open(path) as archive:
        roots = [x.name.rsplit("/", 1)[0] for x in archive
                 if x.isfile() and x.name.endswith("/summary.json") and x.name.count("/") == 1]
        if len(roots) != 1:
            raise ValueError("expected one sealed trial")
        names = {"summary.json", "protocol.json", "arena/design.json", "arena/games.jsonl",
                 "arena/private_steps.jsonl.gz", "choices.npz", "moves.npz", "programs.json",
                 "assignment.json"}
        files = {n: archive.extractfile(x).read() for x in archive if x.isfile()
                 and x.name.startswith(roots[0] + "/") and (n := x.name.split("/", 1)[1]) in names}
        return roots[0], files.__getitem__


def contrast(delta):
    # The paired score difference has finite support, so multinomial counts
    # implement the empirical bootstrap without allocating 5000 x N indices.
    result = dict(net=float(delta.sum()), good=int((delta > 0).sum()), bad=int((delta < 0).sum()),
                  pp=None, ci95_pp=None)
    if len(delta):
        result["pp"] = round(100 * float(delta.mean()), 4)
    if len(delta) > 1:
        points, counts = np.unique(delta, return_counts=True)
        reps = np.random.default_rng(819062).multinomial(len(delta), counts / len(delta), size=5000)
        result["ci95_pp"] = (100 * np.sort(reps @ points)[[124, 4874]] / len(delta)).round(4).tolist()
    return result


def paired(names, score, changes, edits):
    output = {"pairs": len(score)}
    for j, name in enumerate(names):
        diff = score[:, j] - score[:, 0]
        arm = dict(wins=int((score[:, j] == 1).sum()), draws=int((score[:, j] == .5).sum()),
                   changed=int(changes[:, j].sum()), edited=int((edits[:, j] > 0).sum()),
                   edits=int(edits[:, j].sum()))
        if j:
            arm.update(contrast(diff), unexplained=int(((diff != 0) & (edits[:, j] == 0)).sum()))
        output[name] = arm
    if len(names) == 4:
        base, first, follow, joint = score.T
        output.update(joint_vs_first=contrast(joint - first),
                      joint_vs_continuation=contrast(joint - follow),
                      interaction=contrast(joint - first - follow + base),
                      unique_wins=int(((joint == 1) & (score[:, :3].max(1) == 0)).sum()),
                      unique_losses=int(((joint == 0) & (score[:, :3].min(1) == 1)).sum()))
    return output


def product_history(rows, seat, counters, examples):
    """Follow each newly fused entity until played, recycled, lost or transformed."""
    live = {}
    for event in rows:
        x = event.get("stamp")
        if not x or x["seat"] != seat:
            continue
        hand = {(i, c) for i, c, _ in x["hand"]}
        turn = x["turn"]
        for key in list(live):
            if key not in hand:
                del live[key]
                continue
            record = live[key]
            entity = key[0]
            if x["kind"] == "EndTurn" and entity in x["playable"]:
                record.setdefault("held", turn)
                counters["createdHeldLegal"] = 1
            played = x["kind"] == "PlayCard" and x.get("src") == entity
            recycled = entity in (x.get("mats") or ())
            if played or recycled:
                record.update(used=turn, how="play" if played else "material")
                if turn == record["turn"] and played:
                    counters["createdPlayedImmediately"] = 1
                if record.get("held", turn) < turn:
                    counters["createdLaterPlay" if played else "createdLaterMaterial"] = 1
                del live[key]
        card = event.get("product")
        if x["kind"] == "FuseCards" and card in FORMS and (x["src"], card) not in hand:
            entity = x["src"]
            enemy = sum(item[2] == 0 for item in x["position"]["field"])
            record = dict(type="product", entity=entity, product=FORMS[card], turn=turn, enemy=enemy)
            live[entity, card] = record
            examples.append(record)
            counters["created"] = 1


def read(path):
    name, get = load_trial(path)
    def checked(file, digest):
        data = get(file)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("receipt mismatch in " + file)
        return data

    summary = json.loads(get("summary.json"))
    protocol = json.loads(get("protocol.json"))
    design = json.loads(get("arena/design.json"))
    b, n = design["siblings"], design["count"]
    split = protocol["split"]
    if b not in (2, 4) or summary["games"] != n*b or design["seed"] != protocol["seed"]:
        raise ValueError("trial dimensions or seed mismatch")
    raw = checked("arena/games.jsonl", summary["receipt"])
    games = sorted(map(json.loads, raw.splitlines()), key=lambda g: g["id"])
    if [g["id"] for g in games] != list(range(n*b)):
        raise ValueError("missing or repeated game")
    if b == 4:
        if design["mode"] != "frontier" or split != "train" or protocol["branches"] != b:
            raise ValueError("expected four-arm route_control")
        names = ARMS
        seat = np.array(json.loads(checked("programs.json", protocol["programs"]))["seat"])
        index = np.arange(n*b).reshape(n, b)
        with np.load(io.BytesIO(checked("choices.npz", summary["trace"]))) as z:
            aligned = z["aligned"]
            actions = z["actions"]
            changed = actions[actions[:, 2] != actions[:, 3], 0]
            edits = np.bincount(changed, minlength=n*b)[index]
    else:
        if (design["mode"] != "online" or split not in ("train", "evaluation only")
                or bool(design["training_critic"]) != (split == "train")):
            raise ValueError("invalid online split")
        names = ("base", "active")
        a = json.loads(checked("assignment.json", protocol["assignment"]))
        seat = np.array(a["seat"])
        index = np.stack([a[k] for k in names], 1)
        if index.shape != (n, b) or not np.array_equal(np.sort(index, axis=1), np.arange(n*b).reshape(n, b)):
            raise ValueError("assignment mismatch")
        with np.load(io.BytesIO(checked("moves.npz", summary["trace"]))) as z:
            panel = z["draw"][index]
            aligned = (panel[:, 0] == panel[:, 1]).all(1) & (panel[:, :, 0] >= 0).all(1)
        edits = np.array([sum(r["accept"] for r in g["ballot"]["reviews"]) for g in games])[index]
    if seat.shape != (n,) or not np.isin(seat, [0, 1]).all() or edits[:, 0].any():
        raise ValueError("invalid actors or control edits")
    deck = np.empty(n, int)
    first = np.empty(n, bool)
    for i, ids in enumerate(index):
        base = games[ids[0]]
        deck[i] = base["deck" + str(seat[i])]
        first[i] = base["first"] == seat[i]
        for j in ids:
            game = games[j]
            if (game["i"] != i or (game["arm"] != j % b if b == 4 else game["lseat"] != seat[i])
                    or any(game[k] != base[k] for k in ("deck0", "deck1", "first", "shuffle"))):
                raise ValueError("unmatched opening")
    winner = np.array([g["winner"] for g in games])[index]
    known = np.array([g["known"] for g in games])[index]
    valid = aligned & known.all(1)
    score = np.where(winner == -2, .5, winner == seat[:, None])
    if (int(valid.sum()) != summary["complete"] or not np.array_equal(known, winner != -1)
            or (b == 4 and (score[valid] == 1).sum(0).tolist() != summary["wins"])
            or (b == 2 and (score[valid, 1] - score[valid, 0]).sum() != summary["all_effect"]["net"])):
        raise ValueError("sealed results disagree")

    signatures = {}
    counts, examples = defaultdict(Counter), []
    def game_id(row):
        if "game" in row:
            return row["game"]
        stamp = row["stamp"]
        return b * stamp["i"] + stamp["lseat"]

    with gzip.open(io.BytesIO(get("arena/private_steps.jsonl.gz"))) as f:
        for j, group in groupby(map(json.loads, f), game_id):
            rows = list(group)
            if j in signatures or sum("stamp" in row for row in rows) != games[j]["step"]:
                raise ValueError("incomplete or split trajectory")
            signatures[j] = tuple((x["seat"], x["picked"]) for x in (r.get("stamp", r) for r in rows))
            i = j // b
            if not valid[i] or deck[i] not in TARGETS:
                continue
            arm = int(np.flatnonzero(index[i] == j)[0])
            metrics, evidence = inspect(games[j], int(seat[i]), rows)
            if deck[i] == 13:
                product_history(rows, seat[i], metrics, evidence)
            metrics["d"] = int(winner[i, arm] == -2)
            counts[f"{names[arm]}/{deck[i]}"].update(metrics)
            for rec in evidence:
                examples.append(dict(game=j, opening=i, arm=names[arm], deck=int(deck[i]), seat=int(seat[i]),
                                     score=float(score[i, arm]), reference=float(score[i, 0]), **rec))
    if len(signatures) != n*b:
        raise ValueError("missing histories")
    changes = np.array([[signatures[j] != signatures[ids[0]] for j in ids] for ids in index])
    target = np.isin(deck, TARGETS)
    masks = dict(all=valid, targets=valid & target, other=valid & ~target,
                 first=valid & first, second=valid & ~first)
    masks.update({str(k): valid & (deck == k) for k in range(14)})
    report = {k: paired(names, score[m], changes[m], edits[m]) for k, m in masks.items()}
    return dict(trial=name, seed=protocol["seed"], split=split, policy=protocol["scope"],
                source=hashlib.sha256(get("summary.json")).hexdigest(), requested=n, aligned=int(aligned.sum()),
                complete=int(valid.sum()), scorecard=report, counts=counts, examples=examples,
                scope="Postgame only. Paired score change vs base in percentage points, 5000 opening bootstraps. "
                      "Changed compares seat and picked action histories. Edits count direct replacements in four "
                      "arms or accepted ballots in two. Skill counts are observed, not causal. Menu counts require "
                      "recorded forecasts. Product tracking follows a specific fused entity while still in hand.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("roots", nargs="+", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for root in args.roots:
        result = read(root)
        out = args.out / (result["trial"] + "-route.json")
        with out.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
            f.write("\n")
        print(out, result["split"], result["scorecard"]["all"])
        for deck_id in TARGETS:
            print(deck_id, result["scorecard"][str(deck_id)])
