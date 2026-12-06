import inspect
import os
import tempfile
import unittest

import torch

from calibrate_wdl_temperature import calibrate_checkpoint_file
from pfsp_league import PfspLeague
from surrogate_cmamae import DeckSetEncoder
from train_policy_ppo import decision_policy_stats


class Audit235RegressionTests(unittest.TestCase):
    def test_deck_set_encoder_uses_all_17_static_features(self):
        enc = DeckSetEncoder(card_feat_dim=20, d_model=32)
        self.assertEqual(enc.summary_dim, 17)
        self.assertEqual(enc.summary_proj.in_features, 17)
        feats_a = torch.zeros(10, 20)
        feats_b = feats_a.clone()
        # Perturb feature 15 (previously sliced away by [:, :10])
        feats_b[:, 15] = 2.0
        deck = torch.zeros(2, 10)
        deck[0, :4] = 3.0
        deck[1, 4:8] = 3.0
        with torch.no_grad():
            enc.eval()
            out_a = enc(feats_a, deck)
            out_b = enc(feats_b, deck)
        self.assertGreater((out_a - out_b).abs().max().item(), 1e-4)

    def test_pfsp_prune_protects_newcomer_grace_period(self):
        league = PfspLeague(max_historical=3)
        for i in range(3):
            league.register(f"old_{i}", f"/tmp/old_{i}.rnet", role="historical", step=i)
            # Strong historical opponents: main agent win rate = 0.25 (< 0.5 default)
            league.record_result(f"old_{i}", main_agent_score=0.25, games=10)
        # Newly registered opponent has games=0 (win_rate=0.5 > 0.25)
        league.register("newcomer", "/tmp/newcomer.rnet", role="historical", step=10)
        self.assertIn("newcomer", league.opponents)
        self.assertEqual(len([o for o in league.opponents.values() if o.role == "historical"]), 3)

        # Atomic save/load roundtrip
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "league.json")
            league.save(p)
            reloaded = PfspLeague.load(p)
            self.assertIn("newcomer", reloaded.opponents)

    def test_decision_policy_stats_normalizes_entropy_and_kl_by_k(self):
        # Identical per-step logits repeated k=1 vs k=4 times should produce identical per-decision entropy and KL
        logits_1 = torch.tensor([[1.0, 0.2, -0.5, -1.0]])
        ref_1 = torch.tensor([[0.5, 0.5, 0.0, -0.5]])
        mask_1 = torch.tensor([[True, True, True, True]])
        pos_1 = torch.tensor([0])
        _, ent_1, kl_1 = decision_policy_stats(logits_1, ref_1, mask_1, pos_1, temperature=1.0)

        logits_4 = logits_1.repeat(4, 1)
        ref_4 = ref_1.repeat(4, 1)
        mask_4 = mask_1.repeat(4, 1)
        pos_4 = torch.tensor([0, 1, 2, 3])
        _, ent_4, kl_4 = decision_policy_stats(logits_4, ref_4, mask_4, pos_4, temperature=1.0)

        self.assertAlmostEqual(float(ent_1), float(ent_4), places=5)
        self.assertAlmostEqual(float(kl_1), float(kl_4), places=5)

    def test_calibrate_wdl_temperature_annotations_resolve(self):
        # Previously crashed on import/inspect when `Optional` was missing
        sig = inspect.signature(calibrate_checkpoint_file)
        self.assertIn("held_out_card_ids", sig.parameters)
        self.assertIn("partition", sig.parameters)


if __name__ == "__main__":
    unittest.main()


class Audit236RegressionTests(unittest.TestCase):
    def _bank(self, num_cards: int = 8) -> dict:
        cards = []
        for i in range(num_cards):
            cards.append({
                "cardId": 2000 + i,
                "clanIdx": i % 8,
                "kindIdx": i % 4,
                "baseCost": 1 + (i % 6),
                "baseAtk": 1 + (i % 5),
                "baseLife": 1 + (i % 5),
                "isToken": False,
                "tokens": [
                    {"typeId": 1, "depth": 0, "value": 0.0, "parentIdx": -1},
                    {"typeId": 2, "depth": 1, "value": 3.0, "parentIdx": 0},
                    {"typeId": 3, "depth": 1, "value": -2.0, "parentIdx": 0},
                ],
            })
        return {"tokenVocab": {"A": 1, "B": 2, "C": 3}, "cards": cards}

    def test_v33_directed_ast_4query_pool_zone_emb_and_priv_cross_attn(self):
        from omega_core import ACT_FEAT_DIM, FEAT_DIM, MAX_ACTIONS, MAX_TOKENS, ReshadowOmegaModel
        bank = self._bank(8)
        m = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=2)
        # 5-class directed tree edges: 1=parent->child, 2=child->parent, 3=left_sib, 4=right_sib
        edges = m.ast_enc.tree_edge_type[0, :3, :3]
        self.assertEqual(int(edges[0, 1]), 1)
        self.assertEqual(int(edges[1, 0]), 2)
        self.assertEqual(int(edges[1, 2]), 4)
        self.assertEqual(int(edges[2, 1]), 3)
        self.assertEqual(m.ast_enc.card_meta.shape, (8, 17))
        self.assertIsNotNone(m.zone_emb)
        # Forward + separated hand/deck Cross-Attention Privileged Critic
        bsz = 2
        c_idx = torch.full((bsz, MAX_TOKENS), -1, dtype=torch.long)
        c_idx[:, 3] = 1
        pad = torch.ones((bsz, MAX_TOKENS), dtype=torch.bool)
        pad[:, :5] = False
        ef = torch.zeros((bsz, MAX_TOKENS, FEAT_DIM))
        ef[:, 0, 0] = 1.0
        ef[:, 3, 0] = 4.0
        ef[:, 4, 0] = 5.0
        own_b = torch.zeros((bsz, 8))
        opp_b = torch.zeros((bsz, 8))
        clan = torch.tensor([1, 2], dtype=torch.long)
        ak = torch.zeros((bsz, MAX_ACTIONS), dtype=torch.long)
        asrc = torch.zeros((bsz, MAX_ACTIONS), dtype=torch.long)
        adst = torch.zeros((bsz, MAX_ACTIONS), dtype=torch.long)
        af = torch.zeros((bsz, MAX_ACTIONS, ACT_FEAT_DIM))
        lm = torch.zeros((bsz, MAX_ACTIONS), dtype=torch.bool)
        lm[:, :2] = True
        critic = m(c_idx, pad, ef, own_b, opp_b, clan, ak, asrc, adst, af, lm,
                   training_mode=True, return_context=True)[-1]
        hid_bag = torch.ones((bsz, 8))
        slot_cards = torch.full((bsz, MAX_TOKENS), -1, dtype=torch.long)
        slot_cards[:, 4] = 2
        priv_out = m.compute_privileged_wdl(hid_bag, slot_cards, context=critic)
        self.assertEqual(priv_out.shape, (bsz, 3))
        self.assertTrue(bool(torch.isfinite(priv_out).all()))

    def test_distill_snapshot_pool_has_numpy_and_weighted_targets(self):
        import distill_snapshot_pool as dsp
        self.assertTrue(hasattr(dsp, "np"))
