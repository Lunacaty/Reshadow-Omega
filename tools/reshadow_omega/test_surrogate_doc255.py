import json
import os
import tempfile
import unittest
from types import SimpleNamespace

import numpy as np
import torch

import surrogate_cmamae as sc


class TestSurrogateDoc255(unittest.TestCase):
    def _make_bank(self, num_cards=20):
        cards = []
        for i in range(num_cards):
            cards.append({
                "cardId": 1000 + i,
                "clanIdx": 1 if i < 14 else 0,
                "kindIdx": i % 3,
                "baseCost": (i % 7) + 1,
                "baseAtk": (i % 5) + 1,
                "baseLife": (i % 5) + 1,
                "isToken": False,
                "paceRole": 0.99 if i % 2 == 0 else 0.01,
                "burstRole": 0.99 if i % 2 == 0 else 0.01,
                "tokens": [{"typeId": (i % 6) + 1, "depth": 0, "value": 1.0}],
            })
        return {"cards": cards, "tokenVocab": {f"T{k}": k for k in range(1, 8)}}

    def test_static_features_ignore_hardcoded_pace_and_burst_roles(self):
        bank_a = self._make_bank(16)
        bank_b = self._make_bank(16)
        for c in bank_b["cards"]:
            c["paceRole"] = 1.0 - c["paceRole"]
            c["burstRole"] = 1.0 - c["burstRole"]
        fa = sc.build_static_card_features(bank_a, torch.device("cpu"))
        fb = sc.build_static_card_features(bank_b, torch.device("cpu"))
        self.assertTrue(torch.equal(fa, fb))

    def test_novelty_ucb_and_weighted_observed_behavior(self):
        bank = self._make_bank(28)
        rng = np.random.default_rng(255)
        decks = []
        paces = []
        bursts = []
        for d in range(8):
            counts = np.zeros(28, dtype=int)
            # 4 distinct card subsets with distinct real (pace, burst) targets so beh_head populates multiple 4x4 grid cells
            lo = (d % 4) * 4
            pool = np.arange(lo, lo + 16)
            rem = 40
            for c in rng.permutation(pool):
                take = min(3, rem)
                counts[c] = take
                rem -= take
                if rem == 0:
                    break
            decks.append([[int(i), int(counts[i])] for i in range(28) if counts[i] > 0])
            paces.append([0.1, 0.35, 0.65, 0.9][d % 4])
            bursts.append([0.9, 0.2, 0.85, 0.15][d % 4])

        records = []
        for i in range(len(decks)):
            for j in range(i + 1, len(decks)):
                s = float(0.2 + 0.6 * ((i + j) % 5) / 4.0)
                records.append({
                    "deckA": decks[i], "deckB": decks[j], "scoreAB": s, "pairs": 2,
                    "paceA": paces[i], "burstA": bursts[i], "behWeightA": 1.0,
                })
                records.append({
                    "deckA": decks[j], "deckB": decks[i], "scoreAB": 1.0 - s, "pairs": 2,
                    "paceA": paces[j], "burstA": bursts[j], "behWeightA": 1.0,
                })

        req = {
            "matchupRecords": records,
            "metaElites": [
                {"id": f"e{i}", "metaShare": 0.25, "deck": decks[i]} for i in range(4)
            ],
            "clanConfigs": [{
                "clan": "Elf",
                "deckSize": 40,
                "eligibleCardIndices": list(range(28)),
                "copyLimits": [3] * 28,
                "minCopies": [0] * 28,
                "seedLocalCounts": [2] * 28,
                "nicheSeedLocalCounts": [
                    [3 if (lo <= idx < lo + 13) else (1 if idx == lo + 13 else 0) for idx in range(28)]
                    for lo in (0, 4, 8, 12)
                ],
                "eliteBehaviors": [[0.2, 0.2], [0.25, 0.3], [0.3, 0.25], [0.22, 0.28]],
            }],
            "modelFingerprint": "doc255-test",
            "generation": 1,
        }

        with tempfile.TemporaryDirectory() as tmp:
            bank_path = os.path.join(tmp, "bank.json")
            req_path = os.path.join(tmp, "req.json")
            out_path = os.path.join(tmp, "out.json")
            with open(bank_path, "w", encoding="utf-8") as f:
                json.dump(bank, f)
            with open(req_path, "w", encoding="utf-8") as f:
                json.dump(req, f)
            old_dev = os.environ.get("OMEGA_SURROGATE_DEVICE")
            os.environ["OMEGA_SURROGATE_DEVICE"] = "cpu"
            try:
                args = SimpleNamespace(
                    ast_bank=bank_path, request_json=req_path, out_json=out_path,
                    epochs=12, cma_pop=48, cma_iters=6, ucb_beta=0.85,
                    challengers_per_clan=4, omega_ckpt=None, seed=255,
                )
                sc.run_surrogate_cmamae(args)
            finally:
                if old_dev is None:
                    os.environ.pop("OMEGA_SURROGATE_DEVICE", None)
                else:
                    os.environ["OMEGA_SURROGATE_DEVICE"] = old_dev

            with open(out_path, "r", encoding="utf-8") as f:
                out = json.load(f)
            proposed = out["proposedByClan"]["Elf"]
            self.assertGreaterEqual(len(proposed), 3)
            sources = [p["source"] for p in proposed]
            self.assertNotIn("behavior-niche", sources)
            self.assertTrue(any(src == "novelty-ucb" for src in sources))


if __name__ == "__main__":
    unittest.main()
