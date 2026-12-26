import json
import tempfile
import unittest
from pathlib import Path

import torch

import export_random_genesis as gen


def rules():
    return dict(poolId="synthetic-test", tokenVocab={"PAD": 0, "UNK": 1, "Header_Follower": 2},
                cards=[dict(index=i, cardId=100+i, clanIdx=i, kindIdx=1, baseCost=2,
                            baseAtk=2, baseLife=3, isToken=False, paceRole=99,
                            burstRole=88, ruleDescription="not consumed", orderedRules="(Follower, cost=2):",
                            tokens=[dict(typeId=2, depth=0, parentIdx=-1, value=2)])
                       for i in range(2)])


class GenesisTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)
        self.bank = self.work / "rules.json"
        self.bank.write_bytes(gen.json_bytes(rules()))
        self.pin = gen.digest_file(self.bank)

    def export(self, name, seed):
        return gen.generate(self.bank, self.pin, self.work / name, seed, "smoke")

    def test_seeded_artifacts_and_strict_checkpoint_forward(self):
        a, b, c = self.export("a", 4), self.export("b", 4), self.export("c", 5)
        self.assertEqual(a["stateSha256"], b["stateSha256"])
        self.assertEqual(a["files"]["genesis.rnet"], b["files"]["genesis.rnet"])
        self.assertNotEqual(a["stateSha256"], c["stateSha256"])
        self.assertEqual((a["parentModels"], a["trajectories"], a["optimizerSteps"]), ([], [], 0))
        for file, sha in a["files"].items():
            self.assertEqual(gen.digest_file(self.work / "a" / file), sha)
        self.assertEqual(json.loads((self.work/"a"/"genesis_base_vocab.json").read_bytes())["baseCardIds"], [100, 101])
        saved = torch.load(self.work/"a"/"genesis.pt", map_location="cpu", weights_only=True)
        self.assertEqual(gen.state_digest(saved), a["stateSha256"])
        bank = json.loads((self.work/"a"/"genesis_ast_bank.json").read_bytes())
        gen.core.use_checkpoint_semantics(bank, self.work/"a"/"genesis.pt")
        self.assertEqual(bank["semanticMode"], "ordered")
        self.assertTrue(bool(saved["ast_enc.ast_parent_mode"]))
        model = gen.core.ReshadowOmegaModel(bank, 32, 4, 1, 5).eval()
        model.load_state_dict(saved, strict=True)
        S, F, A = gen.core.MAX_TOKENS, gen.core.FEAT_DIM, gen.core.ACT_FEAT_DIM
        pad = torch.ones(1, S, dtype=torch.bool)
        pad[:, :3] = False
        with torch.no_grad():
            logits, _, wdl, *_ = model(torch.full((1,S), -1), pad, torch.zeros(1,S,F),
                torch.zeros(1,2), torch.zeros(1,2), torch.ones(1,dtype=torch.long),
                *[torch.zeros(1,2,dtype=torch.long) for _ in range(3)], torch.zeros(1,2,A),
                torch.ones(1,2,dtype=torch.bool))
        self.assertTrue(torch.isfinite(logits).all())
        self.assertAlmostEqual(float(wdl.sum()), 1.0, places=5)

    def test_pin_and_no_overwrite(self):
        out = self.work / "preserve"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            gen.generate(self.bank, "0"*64, out, 1, "smoke")
        self.assertFalse(out.exists())
        out.mkdir()
        (out/"existing").write_text("keep")
        with self.assertRaises(FileExistsError):
            self.export("preserve", 1)
        self.assertEqual([p.name for p in out.iterdir()], ["existing"])

    def test_projection_drops_role_labels_and_text(self):
        bank = gen.rule_projection(rules())
        for c in bank["cards"]:
            self.assertFalse({"paceRole", "burstRole", "ruleDescription", "name"} & c.keys())
        self.assertIn("orderedRules", bank["cards"][0])
        self.assertNotIn("orderedRules", gen.rule_projection(rules(), "legacy")["cards"][0])
        with self.assertRaisesRegex(ValueError, "conflicts"):
            gen.rule_projection(dict(rules(), semanticMode="text"), "ordered")
        with self.assertRaisesRegex(ValueError, "parents"):
            gen.rule_projection(dict(rules(), explicitAstParents=False), "ordered")
        with self.assertRaisesRegex(ValueError, "missing"):
            del_rules = rules()
            del del_rules["cards"][0]["orderedRules"]
            gen.rule_projection(del_rules)
        bad = rules()
        bad["cards"][0]["tokens"][0]["parentIdx"] = 0
        with self.assertRaises(ValueError):
            gen.rule_projection(bad)


if __name__ == "__main__":
    unittest.main()