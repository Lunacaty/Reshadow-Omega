import os
import tempfile
import unittest
import torch

from omega_core import FEAT_DIM, MAX_TOKENS, ReshadowOmegaModel
from omega_optim import HybridMuonAdamW, zeropower_via_newtonschulz5
from pfsp_league import PfspLeague
from surrogate_cmamae import build_static_card_features
from train_policy_ppo import compute_gae_advantages


def _tiny_bank(num_cards: int = 8) -> dict:
    cards = []
    for i in range(num_cards):
        cards.append({
            "cardId": 1000 + i,
            "clanIdx": i % 8,
            "kindIdx": i % 3,
            "baseCost": 2 + (i % 5),
            "baseAtk": 2 + (i % 4),
            "baseLife": 2 + (i % 4),
            "isToken": False,
            "tokens": [{"typeId": 1 + (i % 4), "depth": 0, "value": 1.0}, {"typeId": 2 + (i % 3), "depth": 1, "value": 2.0}],
        })
    return {"tokenVocab": {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5}, "cards": cards}


class TestAudit232Regressions(unittest.TestCase):
    def test_v32_constants_persistent_tree_buffers_and_rnetv214(self):
        self.assertEqual(FEAT_DIM, 56)
        self.assertEqual(MAX_TOKENS, 64)
        bank = _tiny_bank(8)
        m = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=2)
        sd = m.state_dict()
        # tree_edge_type & tree_rel_depth must be persistent=False
        self.assertNotIn("ast_enc.tree_edge_type", sd)
        self.assertNotIn("ast_enc.tree_rel_depth", sd)
        self.assertIn("bi_scale", sd)
        with tempfile.TemporaryDirectory() as td:
            rnet = os.path.join(td, "v32.rnet")
            m.export_rnet(rnet)
            with open(rnet, "rb") as f:
                self.assertEqual(f.read(8), b"RNETv220")

    def test_muon_excludes_ada_proj_and_guards_near_zero_grad(self):
        bank = _tiny_bank(8)
        m = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=2)
        opt = HybridMuonAdamW(m, lr_adam=3e-4, lr_muon=5e-3)
        muon_ids = {id(p) for g in opt.muon.param_groups for p in g["params"]} if opt.muon else set()
        for blk in m.blocks:
            self.assertNotIn(id(blk.ada_proj.weight), muon_ids)
        self.assertNotIn(id(m.cond_proj.weight), muon_ids)
        self.assertNotIn(id(m.feat_proj.weight), muon_ids)
        self.assertNotIn(id(m.act_feat_proj.weight), muon_ids)
        self.assertNotIn(id(m.bel_obs.weight), muon_ids)
        # Near-zero gradient must return zeros, never explode to unit norm
        tiny_g = torch.full((16, 16), 1e-12)
        ortho = zeropower_via_newtonschulz5(tiny_g)
        self.assertEqual(float(ortho.abs().max()), 0.0)

    def test_gae_sorts_by_step_index_and_defaults_gamma_one(self):
        # Out-of-order step_index [2, 0, 1] in same episode
        ep = torch.tensor([1, 1, 1], dtype=torch.long)
        pl = torch.tensor([0, 0, 0], dtype=torch.long)
        v = torch.tensor([0.8, 0.2, 0.5], dtype=torch.float32)
        rew = torch.tensor([1.0, 1.0, 1.0], dtype=torch.float32)
        ok = torch.tensor([True, True, True])
        step_idx = torch.tensor([2, 0, 1], dtype=torch.long)
        adv_unsorted, _ = compute_gae_advantages(ep, pl, v, rew, ok, step_indices=step_idx)
        # Compare against explicitly sorted order
        perm = torch.tensor([1, 2, 0], dtype=torch.long)
        adv_sorted, _ = compute_gae_advantages(ep[perm], pl[perm], v[perm], rew[perm], ok[perm], step_indices=step_idx[perm])
        self.assertTrue(torch.allclose(adv_unsorted[perm], adv_sorted, atol=1e-6))

    def test_pfsp_without_replacement_and_difficulty_update(self):
        lg = PfspLeague()
        for i in range(4):
            lg.register(f"opp_{i}", f"/tmp/opp_{i}.rnet", role="historical")
        picked = lg.sample_opponents(3, seed=7)
        self.assertEqual(len(picked), 3)
        self.assertEqual(len({o.opponent_id for o in picked}), 3)
        lg.record_result("opp_0", 0.9, games=10)
        probs = lg.sampling_probabilities()
        self.assertLess(probs["opp_0"], probs["opp_1"])
        self.assertGreaterEqual(min(probs.values()), 0.05 / len(probs))

    def test_surrogate_one_hot_clan_features(self):
        bank = _tiny_bank(8)
        feats = build_static_card_features(bank, torch.device("cpu"))
        # First 8 columns must be exact one-hot clan encoding
        for i in range(8):
            row_clan = feats[i, :8]
            self.assertEqual(float(row_clan.sum()), 1.0)
            self.assertEqual(float(row_clan[i]), 1.0)


if __name__ == "__main__":
    unittest.main()
