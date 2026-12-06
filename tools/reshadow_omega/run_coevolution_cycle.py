"""End-to-end Coevolution Cycle: CMA-MAE deck proposals -> empirical gate -> safe training roster update."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from deck_pool_updater import canonical_deck_digest, update_training_roster


def run_coevolution_cycle(
    *,
    roster_in: str | Path,
    roster_out: str | Path,
    proposals_path: str | Path,
    verified_scores_path: str | Path,
    audit_out: str | Path,
    ast_bank_path: str | Path | None = None,
    min_winrate: float = 0.52,
    replace_margin: float = 0.01,
    max_replace_per_clan: int = 1,
) -> dict:
    roster = json.loads(Path(roster_in).read_text(encoding="utf-8"))
    proposals = json.loads(Path(proposals_path).read_text(encoding="utf-8"))
    scores = json.loads(Path(verified_scores_path).read_text(encoding="utf-8"))

    card_clans = None
    token_ids: set[int] = set()
    if ast_bank_path and Path(ast_bank_path).is_file():
        bank = json.loads(Path(ast_bank_path).read_text(encoding="utf-8"))
        card_clans = {}
        for c in bank.get("cards", []):
            cid = int(c.get("cardId", c.get("card_id", -1)))
            if cid >= 0:
                card_clans[cid] = str(c.get("clan", c.get("clanName", "")))
                if c.get("isToken"):
                    token_ids.add(cid)

    expected_eval_digest = canonical_deck_digest(roster.get("evalDecks", []))
    updated, audit = update_training_roster(
        roster,
        proposals.get("proposedByClan", proposals),
        scores,
        expected_eval_digest=expected_eval_digest,
        min_verified_winrate=min_winrate,
        replace_margin=replace_margin,
        max_replace_per_clan=max_replace_per_clan,
        card_clans=card_clans,
        token_card_ids=token_ids,
    )
    Path(roster_out).write_text(json.dumps(updated, indent=2, ensure_ascii=False), encoding="utf-8")
    Path(audit_out).write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    return audit


def main():
    p = argparse.ArgumentParser(description="Run one CMA-MAE -> DeckPoolUpdater coevolution cycle")
    p.add_argument("--roster-in", required=True)
    p.add_argument("--roster-out", required=True)
    p.add_argument("--proposals", required=True)
    p.add_argument("--verified-scores", required=True)
    p.add_argument("--audit-out", required=True)
    p.add_argument("--ast-bank", default=None)
    p.add_argument("--cmamae-req", default=None, help="Optional CMA-MAE request JSON to run before updating")
    p.add_argument("--min-winrate", type=float, default=0.52)
    p.add_argument("--replace-margin", type=float, default=0.01)
    p.add_argument("--max-replace-per-clan", type=int, default=1)
    args = p.parse_args()

    if args.cmamae_req:
        subprocess.run([
            sys.executable, str(Path(__file__).with_name("surrogate_cmamae.py")),
            "--req", args.cmamae_req, "--out", args.proposals,
        ], check=True)

    audit = run_coevolution_cycle(
        roster_in=args.roster_in,
        roster_out=args.roster_out,
        proposals_path=args.proposals,
        verified_scores_path=args.verified_scores,
        audit_out=args.audit_out,
        ast_bank_path=args.ast_bank,
        min_winrate=args.min_winrate,
        replace_margin=args.replace_margin,
        max_replace_per_clan=args.max_replace_per_clan,
    )
    print(json.dumps(audit, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
