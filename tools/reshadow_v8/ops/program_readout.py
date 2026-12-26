"""Offline observer for one completed program_arena intake or evaluation.

All mechanism counts use games, including the intersection with wins.
Positions and results are postgame evidence only. No policy imports this file.
"""
import argparse
from collections import Counter
import gzip
import hashlib
from itertools import groupby
import json
from pathlib import Path

from skill_witness import FORMS, inspect


TARGETS = (8, 4, 12, 13)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trace_id(row):
    if "game" in row:
        return row["game"]
    stamp = row["stamp"]
    return 2 * stamp["i"] + stamp["lseat"]


def products(rows, seat):
    """Link a specific new product to a legal pass and its actual later use."""
    live = {}
    for row in rows:
        x = row.get("stamp")
        if not x or x["seat"] != seat:
            continue
        turn = x["turn"]
        hand = {(i, card) for i, card, _ in x["hand"]}
        for key, record in list(live.items()):
            if key not in hand:
                del live[key]
                continue
            entity = key[0]
            if x["kind"] == "EndTurn" and entity in x["playable"]:
                record.setdefault("held", turn)
            played = x["kind"] == "PlayCard" and entity == x["src"]
            material = x["kind"] == "FuseCards" and entity in (x.get("mats") or ())
            if played or material:
                del live[key]
                if record.get("held", turn) < turn:
                    yield dict(record, turn=turn, type="laterSale" if played else "laterMaterial")
        card = row.get("product")
        if x["kind"] == "FuseCards" and card in FORMS and (x["src"], card) not in hand:
            live[x["src"], card] = dict(entity=x["src"], product=FORMS[card], made=turn)


def arm():
    return dict(n=0, wins=0, draws=0, counts=Counter(), won=Counter(), examples={})


def read(root):
    summary = json.loads((root / "summary.json").read_bytes())
    protocol = json.loads((root / "protocol.json").read_bytes())
    assignment = root / "assignment.json"
    arena = root / "arena"
    source = arena / "games.jsonl"
    if digest(assignment) != protocol["assignment"] or digest(source) != summary["receipt"]:
        raise ValueError("unsealed pairing or results")
    labels = json.loads(assignment.read_bytes())
    with source.open("rb") as f:
        games = {g["id"]: g for g in map(json.loads, f)}
    if (len(games) != summary["games"] or summary["unknown"] or
            summary.get("incomplete", 0) or summary["complete"] * 2 != len(games)):
        raise ValueError("incomplete arena")
    decks = {k: dict(pairs=0, net=0, gains=0, losses=0, active=arm(), control=arm()) for k in TARGETS}
    pairs = zip(labels["active"], labels["base"], labels["seat"], strict=True)
    effects = {}
    for i, (a, b, seat) in enumerate(pairs):
        left, right = games[a], games[b]
        if ({a, b} != {2*i, 2*i+1}
                or any(g["i"] != i or g["lseat"] != seat or not g["known"] for g in (left, right))
                or any(left[k] != right[k] for k in ("first", "deck0", "deck1", "shuffle"))):
            raise ValueError(f"unmatched opening {i}")
        direct, base = (.5 if g["winner"] == -2 else int(g["winner"] == seat) for g in (left, right))
        delta = direct - base
        effects[i] = delta
        deck = left[f"deck{seat}"]
        if deck in decks:
            d = decks[deck]
            d["pairs"] += 1
            d["net"] += delta
            d["gains"] += int(delta > 0)
            d["losses"] += int(delta < 0)
    if len(effects) != summary["complete"] or sum(effects.values()) != summary["all_effect"]["net"]:
        raise ValueError("paired score mismatch")

    seen = set()
    path = arena / "private_steps.jsonl"
    with (path.open("rb") if path.exists() else gzip.open(str(path) + ".gz", "rb")) as f:
        for gid, records in groupby(map(json.loads, f), trace_id):
            game = games[gid]
            rows = list(records)
            if gid in seen or sum("stamp" in r for r in rows) != game["step"]:
                raise ValueError(f"incomplete trace {gid}")
            seen.add(gid)
            i, seat = game["i"], game["lseat"]
            deck = game[f"deck{seat}"]
            if deck not in decks:
                continue
            side = "active" if labels["active"][i] == gid else "control"
            out = decks[deck][side]
            won = game["winner"] == seat
            out["n"] += 1
            out["wins"] += int(won)
            out["draws"] += int(game["winner"] == -2)
            metrics, witnesses = inspect(game, seat, rows)
            if deck == 13:
                for event in products(rows, seat):
                    metrics["created_" + event["type"]] = 1
                    witnesses.append(event)
            for event in witnesses:
                kind = event["type"]
                if kind == "choice":
                    kind += "_" + event["product"]
                    metrics[kind] = 1
                if kind == "chain" and event["turn"] == 10 and event["pp"] == 10:
                    metrics["chainT10Pp10"] = 1
                    if event["end"]:
                        metrics["chainT10Pp10Finish"] = 1
                rank = (bool(event.get("end")), event.get("pp") == 10, max(event.get("linked_ages", []), default=0),
                        event.get("linked", 0), event.get("hp", 0), won, gid)
                prev = out["examples"].get(kind)
                if prev is None or rank > prev[0]:
                    out["examples"][kind] = (rank, dict(game=gid, paired=gid ^ 1, won=won,
                                                        activeNet=effects[i], **event))
            flags = {k: 1 for k, v in metrics.items() if v and k not in ("n", "w", "unknown")}
            out["counts"].update(flags)
            if won:
                out["won"].update(flags)
    if seen != set(games):
        raise ValueError("missing traces")
    for d in decks.values():
        for side in ("active", "control"):
            examples = d[side]["examples"]
            d[side]["examples"] = [entry for _, entry in examples.values()]
    return dict(source=digest(root / "summary.json"), split=protocol["split"],
                all=summary["all_effect"], decks=decks,
                scope="Game counts. Missing flags are zero. Won means eventual victory. Net is active minus control.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = read(args.root)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as output:
        json.dump(report, output, ensure_ascii=False, indent=1)
        output.write("\n")
    for deck, row in report["decks"].items():
        print(deck, row["pairs"], row["control"]["wins"], row["active"]["wins"], row["net"])
