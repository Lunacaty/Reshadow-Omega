import os
import sys
import unittest

import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omega_core as oc
from omega_optim import HybridMuonAdamW, ModelEma


def _make_stress_ast_bank(num_cards: int = 32):
    cards = []
    for i in range(num_cards):
        # Mix tokenless vanilla cards (len=0), short cards (len=4), and long cards (len=48)
        if i % 5 == 0:
            tokens = []
        elif i % 3 == 0:
            tokens = [{"typeId": 2 + (t % 2), "depth": min(t, 4), "parentIdx": t - 1 if t > 0 else -1, "value": float(t)} for t in range(48)]
        else:
            tokens = [{"typeId": 2 + (t % 2), "depth": t % 3, "parentIdx": t - 1 if t > 0 else -1, "value": float(t * 2)} for t in range(4)]
        cards.append({
            "cardIdx": i,
            "cardId": 100000 + i,
            "name": f"card_{i}",
            "clanIdx": (i % 7) + 1 if i > 0 else 0,
            "kindIdx": i % 3,
            "baseCost": (i % 10),
            "baseAtk": (i % 8) + 1,
            "baseLife": (i % 8) + 1,
            "isToken": i >= num_cards - 4,
            "tokens": tokens,
        })
    return {"tokenVocab": {"PAD": 0, "UNK": 1, "kw_storm": 2, "act_damage_opponent_leader": 3}, "cards": cards}


class TestV5GradientStability(unittest.TestCase):
    def test_belief_slot_and_capacity_ste_bounded_gradients(self):
        """Torture-test belief_slot_loss & 3-round capacity projection STE under extreme near-zero posteriors."""
        torch.manual_seed(42)
        bank = _make_stress_ast_bank(32)
        model = oc.ReshadowOmegaModel(bank, d_model=64, n_heads=4, n_layers=2)
        model.train()

        # Force bel_deck bias extremely negative so deck_posterior ~ 1e-6 (previously caused 1e8 gradient spikes!)
        with torch.no_grad():
            model.bel_deck.bias.fill_(-14.0)

        bsz, seq_len, act_n = 4, 20, 16
        card_idx = torch.full((bsz, seq_len), -1, dtype=torch.long)
        pad_mask = torch.zeros((bsz, seq_len), dtype=torch.bool)
        feats = torch.zeros((bsz, seq_len, oc.FEAT_DIM), dtype=torch.float32)
        feats[:, 0, 0] = 1.0
        feats[:, 1, 0] = 2.0
        feats[:, 2, 0] = 3.0
        # 9 hidden opponent hand slots competing for scarce capacity
        for s in range(3, 12):
            feats[:, s, 0] = 5.0
            feats[:, s, 1] = -1.0
        # Remaining slots are board followers
        for s in range(12, seq_len):
            card_idx[:, s] = s % 20
            feats[:, s, 0] = 6.0 if s < 16 else 7.0
            feats[:, s, 1] = 1.0 if s < 16 else -1.0
            feats[:, s, 4] = 5.0
            feats[:, s, 5] = 5.0
            feats[:, s, 7] = 1.0

        own_bag = torch.zeros((bsz, 32))
        own_bag[:, 1:10] = 3.0
        opp_bag = torch.zeros((bsz, 32))
        opp_bag[:, 1:4] = 2.0
        opp_clan = torch.tensor([1, 2, 3, 4], dtype=torch.long)
        act_kinds = torch.zeros((bsz, act_n), dtype=torch.long)
        act_src = torch.arange(act_n).unsqueeze(0).expand(bsz, -1) % seq_len
        act_dst = (torch.arange(act_n) + 1).unsqueeze(0).expand(bsz, -1) % seq_len
        act_feats = torch.randn((bsz, act_n, oc.ACT_FEAT_DIM)) * 2.0
        act_feats[:, :, oc.MATERIAL_MASK_START:oc.MATERIAL_MASK_START + 3] = 0.0
        legal = torch.ones((bsz, act_n), dtype=torch.bool)

        pol, wdl, _, d_logits, d_post, slot_logits, aux, ctx = model(
            card_idx, pad_mask, feats, own_bag, opp_bag, opp_clan,
            act_kinds, act_src, act_dst, act_feats, legal,
            training_mode=True, return_context=True,
        )
        self.assertTrue(torch.isfinite(pol).all())
        self.assertLessEqual(float(pol.abs().max()), 30.001)

        cands = model.belief_candidates(opp_clan, opp_bag)
        true_slots = torch.full((bsz, seq_len), -1, dtype=torch.long)
        true_slots[:, 3:12] = 0  # Neutral card 0 (valid for all clans)
        true_hid = torch.zeros((bsz, 32))
        true_hid[:, 0] = 3.0
        true_hid[:, 5] = 2.0

        loss_slot = model.belief_slot_loss(slot_logits, true_slots, cands)
        loss_deck = model.belief_deck_loss(d_logits, true_hid, opp_bag, cands)
        loss_pol = -F.log_softmax(pol.float(), dim=-1)[:, 0].mean()
        loss_wdl = oc.smoothed_wdl_cross_entropy(wdl, torch.tensor([0, 1, 2, 2])).mean()
        priv_wdl = model.compute_privileged_wdl(true_hid, true_slots, context=ctx)
        loss_priv = oc.smoothed_wdl_cross_entropy(priv_wdl, torch.tensor([0, 1, 2, 2])).mean()
        m_log, r_log = model.compute_hl_gauss_logits(ctx)
        hl_m = oc.hl_gauss_targets(torch.tensor([-2.5, 0.0, 1.0, 2.9], dtype=torch.float16), -3.0, 3.0, 15)
        self.assertTrue(torch.isfinite(hl_m).all())
        loss_hl = -(hl_m * F.log_softmax(m_log.float(), dim=-1)).sum(dim=-1).mean()

        total = loss_pol + loss_wdl + loss_priv + loss_deck + loss_slot + loss_hl
        total.backward()

        max_grad = 0.0
        for name, p in model.named_parameters():
            if p.grad is not None:
                self.assertTrue(torch.isfinite(p.grad).all(), f"Non-finite grad in {name}")
                gmax = float(p.grad.abs().max())
                max_grad = max(max_grad, gmax)
        # Previously reached 1e5 ~ 1e10; V5 must stay strictly small and bounded!
        self.assertLess(max_grad, 25.0, f"Gradient spike detected: max_grad={max_grad}")

    def test_cannot_destroy_does_not_grant_combat_immortality(self):
        """Verify V5 fix: cannot_destroy blocks Bane only, NOT combat damage lethal."""
        bank = _make_stress_ast_bank(16)
        model = oc.ReshadowOmegaModel(bank, d_model=64, n_heads=4, n_layers=2)
        with torch.no_grad():
            # Mark each key uniquely in layer 0 head 0 so we can read back the exact relation key
            for k in range(16):
                model.entity_relation.weight[k, 0] = float(k)
        feats = torch.zeros((1, 4, oc.FEAT_DIM))
        # Token 1: ally 5/5 follower; Token 2: enemy 2/5 follower with cannot_destroy (slot 46 = 1)
        feats[0, 1, 0] = 6.0; feats[0, 1, 1] = 1.0; feats[0, 1, 4] = 0.5; feats[0, 1, 5] = 0.5; feats[0, 1, 7] = 1.0
        feats[0, 2, 0] = 7.0; feats[0, 2, 1] = -1.0; feats[0, 2, 4] = 0.2; feats[0, 2, 5] = 0.5; feats[0, 2, 7] = 1.0
        feats[0, 2, 46] = 1.0  # cannot_destroy
        bias = model._entity_attention_bias(feats)  # [B, L, H, S, S]
        key_1_to_2 = int(round(float(bias[0, 0, 0, 1, 2])))
        # Bit 1 (value 2) = can_kill, Bit 2 (value 4) = survives -> expect key == 6 (can_kill=True, survives=True)
        self.assertEqual(key_1_to_2, 6, f"Expected can_kill=1 & survives=1 (key=6), got {key_1_to_2}")

    def test_multistep_hybrid_muon_adamw_and_ema_stability(self):
        """Run 15 consecutive HybridMuonAdamW + ModelEma steps and verify finite bounded weights & grads."""
        torch.manual_seed(7)
        bank = _make_stress_ast_bank(24)
        model = oc.ReshadowOmegaModel(bank, d_model=64, n_heads=4, n_layers=2)
        opt = HybridMuonAdamW(model, lr_adam=3e-4, lr_muon=1e-3, weight_decay=1e-3, separate_privileged_critic=True)
        ema = ModelEma(model, decay=0.99, warmup_steps=5)
        bsz, seq_len, act_n = 4, 12, 8
        card_idx = torch.randint(0, 20, (bsz, seq_len))
        card_idx[:, 0:3] = -1
        pad_mask = torch.zeros((bsz, seq_len), dtype=torch.bool)
        feats = torch.zeros((bsz, seq_len, oc.FEAT_DIM))
        feats[:, 0, 0] = 1.0; feats[:, 1, 0] = 2.0; feats[:, 2, 0] = 3.0; feats[:, 3:, 0] = 4.0
        own_bag = torch.ones((bsz, 24))
        opp_bag = torch.zeros((bsz, 24))
        opp_clan = torch.ones(bsz, dtype=torch.long)
        act_kinds = torch.zeros((bsz, act_n), dtype=torch.long)
        act_src = torch.zeros((bsz, act_n), dtype=torch.long)
        act_dst = torch.zeros((bsz, act_n), dtype=torch.long)
        act_feats = torch.zeros((bsz, act_n, oc.ACT_FEAT_DIM))
        legal = torch.ones((bsz, act_n), dtype=torch.bool)

        for _ in range(15):
            opt.zero_grad()
            pol, wdl, _, d_log, _, s_log, _, ctx = model(
                card_idx, pad_mask, feats, own_bag, opp_bag, opp_clan,
                act_kinds, act_src, act_dst, act_feats, legal, training_mode=True, return_context=True)
            priv = model.compute_privileged_wdl(torch.ones((bsz, 24)), context=ctx)
            loss = (-F.log_softmax(pol.float(), dim=-1)[:, 0].mean()
                    + oc.smoothed_wdl_cross_entropy(wdl, torch.zeros(bsz, dtype=torch.long)).mean()
                    + oc.smoothed_wdl_cross_entropy(priv, torch.zeros(bsz, dtype=torch.long)).mean())
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            ema.update(model)
            self.assertTrue(torch.isfinite(loss))
        for p in model.parameters():
            self.assertTrue(torch.isfinite(p).all())


if __name__ == "__main__":
    unittest.main()
