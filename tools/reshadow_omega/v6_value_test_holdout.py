"""Synthetic temporary scoring-only tests; the real holdout is never opened here."""
import math
import tempfile
import unittest
from pathlib import Path
from statistics import mean
from unittest.mock import patch
import torch
import export_random_genesis as gen
from test_export_random_genesis import rules
from v6_c_test_reanalysis import example
import v6_value_holdout as h

class ProperScores(unittest.TestCase):
    def test_eight_seed_read_only_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=root/"rules.json";raw.write_bytes(gen.json_bytes(rules()))
            d=root/"fixture";meta=gen.generate(raw,h.sha(raw),d,seed=271,profile="smoke")
            pt=d/"genesis.pt"; bank=d/"genesis_ast_bank.json"
            sd=torch.load(pt,weights_only=True)
            sd["wdl_out.bias"]=sd["wdl_out.bias"]+torch.tensor([0.,0.,.8])
            candidate=root/"synthetic-only.pt";torch.save(sd,candidate)
            arch=dict(meta["architecture"],baseSha256=h.sha(pt),candidateSha256=h.sha(candidate),bankSha256=h.sha(bank))
            rows=[dict(obs=example()["rootObservation"],episodeSeed=s,label=i%3) for i,s in enumerate(sorted(h.HOLDOUT))]
            rows.append(dict(rows[0],label=2))
            with self.assertRaisesRegex(ValueError,"eight preregistered"):
                h.score_models(pt,candidate,bank,arch,rows[1:-1])
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                h.score_models(pt,candidate,bank,dict(arch,candidateSha256="a"*64),rows)
            names=set(root.rglob("*"))
            with patch.object(torch,"save",side_effect=AssertionError("read-only holdout wrote a model")):
                report=h.score_models(pt,candidate,bank,arch,rows)
            self.assertEqual(names,set(root.rglob("*")))
            self.assertTrue(report["policyLogitsBitwiseIdentical"])
            self.assertEqual((report["games"],report["rows"],report["optimizationSteps"]),(8,9,0))
            summary=report["summary"];by=report["perSeed"]
            for side in ("base","candidate"):
                nll=[];bs=[]
                for seed,r in by.items():
                    one=[];two=[]
                    for v in r["predictions"]:
                        y=v["label"];p=v[side]["probabilities"]
                        one.append(-math.log(p[y]));two.append(sum((x-(j==y))**2 for j,x in enumerate(p)))
                    nll.append(mean(one));bs.append(mean(two))
                self.assertAlmostEqual(summary[side]["nll"],mean(nll),places=11)
                self.assertAlmostEqual(summary[side]["brier"],mean(bs),places=11)
            self.assertNotEqual(summary["candidateMinusBase"]["nll"],0)
            sd["pol_out.bias"]=sd["pol_out.bias"]+torch.ones_like(sd["pol_out.bias"])
            bad=root/"policy-changed.pt";torch.save(sd,bad)
            with self.assertRaisesRegex(ValueError,"policy logits differ"):
                h.score_models(pt,bad,bank,dict(arch,candidateSha256=h.sha(bad)),rows)
if __name__=="__main__": unittest.main()