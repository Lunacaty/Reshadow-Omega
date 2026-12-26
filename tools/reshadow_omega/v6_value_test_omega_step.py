"""Temporary synthetic mechanics test only; not training evidence or an official candidate."""
import tempfile
import unittest
from pathlib import Path
import export_random_genesis as gen
from test_export_random_genesis import rules
from v6_c_test_reanalysis import example
import v6_value_omega_step as step

class PublicTerminalWDL(unittest.TestCase):
    def test_head_only_on_synthetic_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); raw=root/"fixture_rules.json"
            raw.write_bytes(gen.json_bytes(rules()))
            d=root/"temporary-fixture-base";out=root/"temporary-fixture-result"
            meta=gen.generate(raw,step.sha(raw),d,seed=17,profile="smoke")
            pt,bank=d/"genesis.pt",d/"genesis_ast_bank.json"
            arch=dict(meta["architecture"],baseSha256=step.sha(pt),bankSha256=step.sha(bank))
            o=example()["rootObservation"]
            rows=[dict(obs=o,label=label,episodeSeed=seed) for seed,label in ((111,0),(111,1),(222,2))]
            with self.assertRaisesRegex(ValueError,"zero verified"):
                step.run_step(pt,bank,arch,[],out)
            forbidden=dict(o,opp_bag=[1,0])
            with self.assertRaises(ValueError):step.run_step(pt,bank,arch,[dict(rows[0],obs=forbidden)],out)
            with self.assertRaises(ValueError):step.run_step(pt,bank,arch,[dict(rows[0],true_opp_hid_bag=[0,0])],out)
            r=step.run_step(pt,bank,arch,rows,out)
            self.assertEqual((r["games"],r["rows"],r["policySteps"],r["valueSteps"]),(2,3,0,1))
            self.assertEqual(r["outcomeCounts"],dict(loss=1,draw=1,win=1))
            self.assertTrue(r["policyLogitsBitwiseIdentical"])
            self.assertGreater(r["wdlLogitsMaxAbsDelta"],0.)
            self.assertLess(r["lossAfter"],r["lossBefore"])
            self.assertTrue(r["changedKeys"])
            self.assertTrue(all(k.startswith(step.HEADS) for k in r["changedKeys"]))
            self.assertEqual(step.sha(pt),arch["baseSha256"])
            self.assertEqual(r["candidateRnetSha256"],step.sha(out/"candidate.rnet"))
            self.assertNotEqual(r["candidateRnetSha256"],step.sha(d/"genesis.rnet"))
            with self.assertRaises(FileExistsError):step.run_step(pt,bank,arch,rows,out)
if __name__=="__main__":unittest.main()