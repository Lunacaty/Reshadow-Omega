"""Synthetic engine-independent mechanics tests. Temporary files are not training candidates."""
import tempfile
import unittest
from pathlib import Path
import torch
from test_export_random_genesis import rules
import export_random_genesis as gen
import v6_c_omega_step as step


class PairUpdate(unittest.TestCase):
    def test_real_omega_mechanics_on_synthetic_input_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            raw=root/"fixture.json"
            raw.write_bytes(gen.json_bytes(rules()))
            d=root/"temporary-test-model"
            manifest=gen.generate(raw, step.sha(raw), d, seed=4, profile="smoke")
            pt,bank=d/"genesis.pt",d/"genesis_ast_bank.json"
            arch=dict(manifest["architecture"], baseSha256=step.sha(pt),bankSha256=step.sha(bank))
            s,f,a=gen.core.MAX_TOKENS,gen.core.FEAT_DIM,gen.core.ACT_FEAT_DIM
            obs=dict(card_idx=[-1]*s,pad_mask=[False]*3+[True]*(s-3),feats=[0.]*(s*f),
                     own_bag=[0.,0.],opp_bag=[0.,0.],opp_clan=1,act_kind=[1,2,3],act_src=[0,0,1],
                     act_dst=[0,1,2],act_feats=[0.]*(3*a),legal_mask=[True,True,False])
            row=dict(obs=obs, candidateIndex=1,controlIndex=0,margin=1.)
            new=root/"synthetic-test-output"
            with self.assertRaisesRegex(ValueError,"no accepted"):
                step.run_step(pt,bank,arch,[],new)
            with self.assertRaisesRegex(ValueError,"checkpoint or AST"):
                step.run_step(pt,bank,dict(arch,bankSha256="0"*64),[row],new)
            with self.assertRaisesRegex(ValueError,"distinct legal"):
                step.run_step(pt,bank,arch,[dict(row,candidateIndex=2)],new)
            with self.assertRaisesRegex(ValueError,"schema mismatch"):
                step.run_step(pt,bank,arch,[dict(row,obs=dict(obs,true_opp_hid_bag=[2,3]))],new)
            r=step.run_step(pt,bank,arch,[row],new)
            self.assertEqual(r["ppoSteps"],0)
            self.assertEqual(r["auxiliarySteps"],1)
            self.assertGreater(r["logOddsAfter"][0],r["logOddsBefore"][0])
            self.assertEqual(step.sha(pt),arch["baseSha256"])
            self.assertEqual(r["candidateRnetSha256"],step.sha(new/"candidate.rnet"))
            self.assertNotEqual(r["candidateRnetSha256"],step.sha(d/"genesis.rnet"))
            self.assertEqual(torch.load(new/"candidate.pt",weights_only=True).keys(),torch.load(pt,weights_only=True).keys())
            with self.assertRaises(FileExistsError):
                step.run_step(pt,bank,arch,[row],new)

if __name__=="__main__":
    unittest.main()