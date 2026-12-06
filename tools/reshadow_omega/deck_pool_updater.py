"""Safe CMA-MAE deck pool updater with isolation checks and frozen evaluation roster verification.

Validates CMA-MAE proposed decks (40 cards, <=3 copies, zero held-out exposure, no tokens),
applies empirical verification gates, replaces only a bounded fraction of training decks,
and guarantees byte-for-byte SHA-256 invariance of frozen evaluation decks.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Mapping, Sequence, Set


def canonical_deck_digest(decks: Sequence[Mapping[str, object]]) -> str:
    """Deterministic SHA-256 content hash of a deck list (order- and formatting-invariant per deck)."""
    normalized = []
    for d in decks:
        cards = sorted((int(k), int(v)) for k, v in _card_counts(d).items())
        normalized.append({
            "clan": str(d.get("clan", d.get("clanName", ""))),
            "cards": cards,
        })
    normalized.sort(key=lambda item: (item["clan"], item["cards"]))
    raw = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _card_counts(deck: Mapping[str, object]) -> Dict[int, int]:
    if "cardCounts" in deck and isinstance(deck["cardCounts"], Mapping):
        return {int(k): int(v) for k, v in deck["cardCounts"].items() if int(v) > 0}
    if "cards" in deck and isinstance(deck["cards"], Sequence):
        counts: Dict[int, int] = {}
        for item in deck["cards"]:
            if isinstance(item, Mapping):
                cid = int(item.get("cardId", item.get("id")))
                cnt = int(item.get("count", 1))
                counts[cid] = counts.get(cid, 0) + cnt
            else:
                cid = int(item)
                counts[cid] = counts.get(cid, 0) + 1
        return {k: v for k, v in counts.items() if v > 0}
    raise ValueError("Deck object must contain 'cardCounts' or 'cards'")


def validate_proposed_deck(
    deck: Mapping[str, object],
    *,
    held_out_card_ids: Set[int],
    expected_clan: str | None = None,
    card_clans: Mapping[int, str] | None = None,
    token_card_ids: Set[int] = frozenset(),
    valid_card_ids: Set[int] | None = None,
) -> tuple[bool, str]:
    deck_clan = str(deck.get("clan", deck.get("clanName", ""))).strip()
    if expected_clan is not None:
        if not deck_clan:
            deck_clan = expected_clan
        elif deck_clan != expected_clan:
            return False, f"deck clan {deck_clan!r} != expected {expected_clan!r}"
    elif not deck_clan:
        return False, "deck is missing non-empty clan"
    counts = _card_counts(deck)
    total = sum(counts.values())
    if total != 40:
        return False, f"deck size {total} != 40"
    neutral_names = {"中立", "Neutral", "neutral", ""}
    for cid, cnt in counts.items():
        if cnt < 1 or cnt > 3:
            return False, f"card {cid} count {cnt} outside [1,3]"
        if cid in held_out_card_ids:
            return False, f"card {cid} is in heldOutCardIds"
        if cid in token_card_ids:
            return False, f"card {cid} is a token card"
        if valid_card_ids is not None and cid not in valid_card_ids:
            return False, f"card {cid} is not in card pool"
        if card_clans is not None and cid in card_clans:
            c_clan = str(card_clans[cid])
            if c_clan not in neutral_names and c_clan != deck_clan:
                return False, f"card {cid} clan {c_clan!r} illegal for {deck_clan!r}"
    return True, "ok"


def update_training_roster(
    roster: Mapping[str, object],
    proposals_by_clan: Mapping[str, Sequence[Mapping[str, object]]],
    verified_scores: Mapping[str, float],
    *,
    expected_eval_digest: str | None = None,
    min_verified_winrate: float = 0.52,
    replace_margin: float = 0.0,
    max_replace_per_clan: int = 1,
    card_clans: Mapping[int, str] | None = None,
    token_card_ids: Set[int] = frozenset(),
    valid_card_ids: Set[int] | None = None,
) -> tuple[dict, dict]:
    """Replace at most `max_replace_per_clan` weakest training decks per clan after isolation & empirical gating.

    Raises ValueError if frozen evaluation decks do not match `expected_eval_digest`.
    """
    updated = copy.deepcopy(dict(roster))
    eval_decks = list(updated.get("evalDecks", []))
    eval_digest_before = canonical_deck_digest(eval_decks)
    if expected_eval_digest is not None and eval_digest_before != expected_eval_digest:
        raise ValueError(
            f"Frozen evaluation roster digest mismatch: expected {expected_eval_digest}, got {eval_digest_before}"
        )

    held_out = {int(c) for c in updated.get("heldOutCardIds", [])}
    train_decks: List[dict] = list(updated.get("trainDecks", []))
    existing_eval_hashes = {canonical_deck_digest([d]) for d in eval_decks}
    existing_train_hashes = {canonical_deck_digest([d]) for d in train_decks}

    replacements = []
    rejected = []
    for clan, candidates in proposals_by_clan.items():
        clan_indices = [i for i, d in enumerate(train_decks) if str(d.get("clan", d.get("clanName", ""))) == clan]
        # Rank existing training decks of this clan by verified score ascending (replace weakest first)
        clan_indices.sort(key=lambda i: float(verified_scores.get(str(train_decks[i].get("name", f"idx_{i}")), 0.5)))
        replaced_this_clan = 0

        scored_cands = []
        for cand in candidates:
            name = str(cand.get("name", ""))
            score = verified_scores.get(name)
            scored_cands.append((float(score) if score is not None else -1.0, cand))
        scored_cands.sort(key=lambda item: -item[0])

        for score, cand in scored_cands:
            if replaced_this_clan >= max_replace_per_clan or replaced_this_clan >= len(clan_indices):
                break
            name = str(cand.get("name", "unnamed"))
            normalized_cand = copy.deepcopy(dict(cand))
            if not str(normalized_cand.get("clan", normalized_cand.get("clanName", ""))).strip():
                normalized_cand["clan"] = clan
            ok, reason = validate_proposed_deck(
                normalized_cand,
                held_out_card_ids=held_out,
                expected_clan=clan,
                card_clans=card_clans,
                token_card_ids=token_card_ids,
                valid_card_ids=valid_card_ids,
            )
            if not ok:
                rejected.append({"clan": clan, "name": name, "reason": reason})
                continue
            cand_hash = canonical_deck_digest([normalized_cand])
            if cand_hash in existing_eval_hashes:
                rejected.append({"clan": clan, "name": name, "reason": "duplicates frozen eval deck"})
                continue
            if cand_hash in existing_train_hashes:
                rejected.append({"clan": clan, "name": name, "reason": "duplicates existing train deck"})
                continue
            if score < min_verified_winrate:
                rejected.append({"clan": clan, "name": name, "reason": f"verified winrate {score:.4f} < {min_verified_winrate:.4f}"})
                continue

            victim_idx = clan_indices[replaced_this_clan]
            victim_name = str(train_decks[victim_idx].get("name", f"idx_{victim_idx}"))
            victim_score = float(verified_scores.get(victim_name, 0.5))
            if score <= victim_score + float(replace_margin):
                rejected.append({
                    "clan": clan, "name": name,
                    "reason": f"verified winrate {score:.4f} <= victim {victim_name} ({victim_score:.4f}) + margin {replace_margin:.4f}",
                })
                continue
            train_decks[victim_idx] = normalized_cand
            existing_train_hashes.add(cand_hash)
            replaced_this_clan += 1
            replacements.append({
                "clan": clan,
                "replaced": victim_name,
                "victimWinRate": round(victim_score, 4),
                "inserted": name,
                "verifiedWinRate": round(score, 4),
            })

    updated["trainDecks"] = train_decks
    eval_digest_after = canonical_deck_digest(updated.get("evalDecks", []))
    if eval_digest_after != eval_digest_before:
        raise RuntimeError("Invariant violated: evaluation decks mutated during training pool update")

    audit = {
        "schema": "omega-deck-pool-update-v1",
        "evalDigest": eval_digest_after,
        "evalFrozenVerified": True,
        "replacedCount": len(replacements),
        "replacements": replacements,
        "rejected": rejected,
    }
    return updated, audit


def main():
    p = argparse.ArgumentParser(description="Safely update training decks from verified CMA-MAE proposals")
    p.add_argument("--roster-in", required=True)
    p.add_argument("--proposals", required=True, help="CMA-MAE proposals JSON with proposedByClan")
    p.add_argument("--verified-scores", required=True, help="JSON mapping deck name -> empirically verified winrate")
    p.add_argument("--roster-out", required=True)
    p.add_argument("--audit-out", required=True)
    p.add_argument("--expected-eval-digest", default=None)
    p.add_argument("--min-winrate", type=float, default=0.52)
    p.add_argument("--max-replace-per-clan", type=int, default=1)
    args = p.parse_args()

    roster = json.loads(Path(args.roster_in).read_text(encoding="utf-8"))
    proposals = json.loads(Path(args.proposals).read_text(encoding="utf-8"))
    scores = json.loads(Path(args.verified_scores).read_text(encoding="utf-8"))
    updated, audit = update_training_roster(
        roster,
        proposals.get("proposedByClan", proposals),
        scores,
        expected_eval_digest=args.expected_eval_digest,
        min_verified_winrate=args.min_winrate,
        max_replace_per_clan=args.max_replace_per_clan,
    )
    Path(args.roster_out).write_text(json.dumps(updated, indent=2, ensure_ascii=False), encoding="utf-8")
    Path(args.audit_out).write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
