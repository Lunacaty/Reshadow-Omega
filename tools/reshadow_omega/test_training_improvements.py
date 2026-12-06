import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch
import torch.nn.functional as F

from omega_core import (
    ACT_FEAT_DIM, FEAT_DIM, MAX_ACTIONS, MAX_TOKENS, SV2_RULE_FEATURE_START,
    ReshadowOmegaModel, cuda_amp_dtype, load_compatible_state_dict, use_checkpoint_semantics,
)
from omega_optim import zeropower_via_newtonschulz5
from run_v2_ppo_sprint import promotion_interval, promotion_screen_status
from test_audit_232_regressions import _tiny_bank
from train_policy_ppo import (
    ACTION_COLUMNS, decision_action_support, prefix_action_tensors,
    single_page_prefix_actions, summarize_advantage, verify_ppo_ratio_unity,
)


class TrainingImprovements(unittest.TestCase):
    def test_t4_uses_fp16_and_ast_pooling_accepts_autocast(self):
        with patch("torch.cuda.get_device_capability", return_value=(7, 5)):
            self.assertEqual(cuda_amp_dtype(0), torch.float16)
        with patch("torch.cuda.get_device_capability", return_value=(8, 6)):
            self.assertEqual(cuda_amp_dtype(0), torch.bfloat16)

        bank = dict(_tiny_bank(), deepAstAttention=True)
        bank["cards"][0]["tokens"] = []
        model = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        with torch.autocast(device_type="cpu", dtype=torch.float16):
            ast, full = model.ast_enc.compute_card_tables()
        self.assertTrue(ast.isfinite().all())
        self.assertTrue(full.isfinite().all())

    def test_sv2_features_preserve_old_checkpoints_and_warm_starts(self):
        bank = dict(_tiny_bank(), omegaV4=True)
        old = ReshadowOmegaModel(dict(bank, sv2RuleFeatures=False), d_model=32, n_heads=4, n_layers=1)
        cards = torch.full((1, 5), -1)
        pad = torch.zeros_like(cards, dtype=torch.bool)
        feats = torch.zeros((1, 5, FEAT_DIM))
        feats[0, :, 0] = torch.tensor([1., 2., 3., 6., 7.])
        bag = torch.ones(1, old.num_cards)
        clan = torch.ones(1, dtype=torch.long)

        def encoded(model, features):
            with torch.no_grad():
                return model.encode_state(cards, pad, features, bag, bag * 0, clan, output_mode=2)[0]

        old_input = encoded(old, feats)
        feats[:, 1:, SV2_RULE_FEATURE_START:] = 1
        torch.testing.assert_close(encoded(old, feats), old_input)
        with tempfile.TemporaryDirectory() as out:
            ckpt = Path(out) / "legacy.pt"
            torch.save(old.state_dict(), ckpt)
            use_checkpoint_semantics(bank, ckpt)
            self.assertFalse(bank["sv2RuleFeatures"])
            bank["sv2RuleFeatures"] = True
            upgraded = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
            load_compatible_state_dict(upgraded, ckpt, bank, torch.device("cpu"))
            torch.testing.assert_close(encoded(upgraded, feats), old_input)
            with torch.no_grad():
                upgraded.feat_proj.weight[0, SV2_RULE_FEATURE_START] = 1.
            self.assertFalse(torch.allclose(encoded(upgraded, feats), old_input))
            torch.save(upgraded.state_dict(), ckpt)
            use_checkpoint_semantics(bank, ckpt)
            self.assertTrue(bank["sv2RuleFeatures"])

    def test_small_slot_caps_only_scale_overallocated_cards(self):
        prior = torch.tensor([[[1e-4, 5e-5, 0.99985]]])
        capacity = torch.tensor([[2e-4, 2e-7, 1.0]])
        projected = ReshadowOmegaModel.project_slot_capacity(
            prior.log(), torch.ones((1, 1), dtype=torch.bool), capacity,
            torch.ones_like(capacity, dtype=torch.bool), rounds=1,
        )
        torch.testing.assert_close(projected[0, 0], torch.tensor([1e-4, 2e-7, 0.99985]), atol=1e-9, rtol=1e-5)

    def test_wdl_dropout_preserves_policy_and_critic_state(self):
        model = ReshadowOmegaModel(dict(_tiny_bank(), omegaV4=True), d_model=32, n_heads=4, n_layers=1)
        cards = torch.full((1, 8), -1)
        pad = torch.zeros_like(cards, dtype=torch.bool)
        feats = torch.zeros((1, 8, FEAT_DIM))
        feats[0, :3, 0] = torch.tensor([1., 2., 3.])
        bag = torch.ones(1, model.num_cards)
        inputs = cards, pad, feats, bag, torch.zeros_like(bag), torch.ones(1, dtype=torch.long)
        options = dict(training_mode=True, apply_id_dropout=False, return_context=True)
        full = model.encode_state(*inputs, **options)
        masked = model.encode_state(*inputs, **options, wdl_deck_dropout=1.0)
        torch.testing.assert_close(full[0], masked[0])
        torch.testing.assert_close(full[6], masked[6])
        torch.testing.assert_close(model.compute_privileged_wdl(bag, context=full[-1]),
                                   model.compute_privileged_wdl(bag, context=masked[-1]))
        self.assertFalse(torch.allclose(full[1], masked[1]))

    def test_sprint_rejects_large_regression_and_accepts_ordinary_noise(self):
        result = {"status": "insufficient-precision", "meanDelta": -.022, "se": .033}
        self.assertEqual(promotion_screen_status(result, -.02, allow_uncertain=True), "screened-nonreject")
        self.assertEqual(promotion_screen_status(result, -.02), "insufficient-precision")
        result["meanDelta"] = -.06
        self.assertEqual(promotion_screen_status(result, -.02, allow_uncertain=True), "large-estimated-regression")
        result["status"] = "below-margin"
        self.assertEqual(promotion_screen_status(result, -.02, allow_uncertain=True), "below-margin")

    def test_single_page_prefix_actions_match_paged_replay(self):
        kinds = torch.tensor([[13, 14, 13, 14], [10, 10, 10, 12]])
        batch = dict(
            act_kinds=kinds, act_src=torch.zeros_like(kinds), act_dst=torch.ones_like(kinds),
            act_feats=torch.rand(2, 4, ACT_FEAT_DIM), legal_mask=torch.ones_like(kinds, dtype=torch.bool),
            phase_flag=torch.tensor([1, 2]), selection_order=torch.tensor([[1, 0, 0, 2], [0, 2, 1, 3]]),
            min_selections=torch.tensor([0, 1]), max_selections=torch.tensor([2, 3]),
            prefix_conditioned=torch.ones(2, dtype=torch.bool),
        )
        owners, positions = (batch["selection_order"] != 0).nonzero(as_tuple=True)
        actions, support = single_page_prefix_actions(batch, owners, positions)
        for row in range(2):
            pages = {key: batch[key][row:row + 1] for key in ACTION_COLUMNS}
            order = batch["selection_order"][row]
            phase = int(batch["phase_flag"][row])
            expected_support, selected = decision_action_support(
                pages["legal_mask"][0], kinds[row], order, phase, int(batch["min_selections"][row]), torch.tensor(0))
            expected_actions = prefix_action_tensors(pages, order, selected, phase, int(batch["max_selections"][row]))
            by_rank = order[positions[owners == row]].argsort()
            for actual, expected in zip(actions, expected_actions):
                torch.testing.assert_close(actual[owners == row][by_rank], expected)
            torch.testing.assert_close(support[owners == row][by_rank], expected_support)

    def test_per_step_replay_rejects_canceling_joint_ratios(self):
        model = ReshadowOmegaModel(_tiny_bank(), d_model=32, n_heads=4, n_layers=1)
        with torch.no_grad():
            model.pol_out.weight.zero_()
            model.pol_out.bias.zero_()
        legal = torch.zeros(1, MAX_ACTIONS, dtype=torch.bool)
        legal[0, :4] = True
        order = torch.zeros(1, MAX_ACTIONS, dtype=torch.uint8)
        order[0, 0], order[0, 2] = 1, 2
        old_steps = torch.zeros(1, MAX_ACTIONS)
        old_steps[0, 0] = torch.tensor(.25).log()
        tensors = {
            "card_indices": torch.full((1, MAX_TOKENS), -1),
            "pad_mask": torch.zeros(1, MAX_TOKENS, dtype=torch.bool),
            "entity_feats": torch.zeros(1, MAX_TOKENS, FEAT_DIM),
            "own_deck_bag": torch.zeros(1, model.num_cards),
            "obs_opp_bag": torch.zeros(1, model.num_cards),
            "opp_clan_idx": torch.zeros(1, dtype=torch.long),
            "act_kinds": torch.zeros(1, MAX_ACTIONS, dtype=torch.long),
            "act_src": torch.zeros(1, MAX_ACTIONS, dtype=torch.long),
            "act_dst": torch.zeros(1, MAX_ACTIONS, dtype=torch.long),
            "act_feats": torch.zeros(1, MAX_ACTIONS, ACT_FEAT_DIM),
            "legal_mask": legal,
            "phase_flag": torch.tensor([1]),
            "selection_order": order,
            "min_selections": torch.tensor([0]),
            "chosen_local": torch.tensor([0]),
            "is_online": torch.tensor([True]),
            "old_logp": old_steps.sum(dim=1),
            "old_action_logp": old_steps,
        }
        stats = verify_ppo_ratio_unity(model, tensors, torch.device("cpu"))
        self.assertAlmostEqual(stats["meanRatio"], 1.0, places=6)
        self.assertAlmostEqual(stats["maxAbsRatioErr"], 1.0, places=6)
        self.assertEqual(stats["byPhase"][1]["count"], 2)

    def test_v4_capacity_refills_unassigned_mass_without_exceeding_deck(self):
        logits = torch.tensor([[[9.0, 0.0], [9.0, 0.0]]], requires_grad=True)
        active = torch.ones((1, 2), dtype=torch.bool)
        caps = torch.tensor([[.2, 1.2]], requires_grad=True)
        legal = torch.ones_like(caps, dtype=torch.bool)
        first = ReshadowOmegaModel.project_slot_capacity(logits, active, caps, legal, rounds=1)
        balanced = ReshadowOmegaModel.project_slot_capacity(logits, active, caps, legal, rounds=3)
        self.assertTrue(torch.all(balanced.sum(dim=1) <= caps + 1e-6))
        self.assertTrue(torch.all(balanced.sum(dim=-1) <= 1.0 + 1e-6))
        self.assertGreater(balanced.sum().item(), first.sum().item() + .8)
        balanced.square().sum().backward()
        self.assertTrue(torch.isfinite(logits.grad).all())

    def test_v4_action_features_preserve_material_identity_and_ignore_main_heuristics(self):
        model = ReshadowOmegaModel(dict(_tiny_bank(), omegaV4=True), d_model=32, n_heads=4, n_layers=1).eval()
        state = torch.randn(1, 6, 32)
        feats = torch.zeros(1, 4, ACT_FEAT_DIM)
        kinds = torch.tensor([[2, 2, 9, 9]])
        source = torch.ones((1, 4), dtype=torch.long)
        destination = torch.tensor([[2, 2, 3, 0]])
        legal = torch.ones_like(source, dtype=torch.bool)
        feats[0, :2, 24] = torch.tensor([(1 << 2) | (1 << 3), (1 << 2) | (1 << 4)])
        feats[0, 2:, 27] = 1.0
        feats[0, 2:, 20] = .4
        feats[0, 3, 0] = .4
        with torch.no_grad():
            logits = model.score_actions(state, kinds, source, destination, feats, legal)[0]
            changed = feats.clone()
            changed[0, :2, 5:7] = 9.0
            torch.testing.assert_close(model.score_actions(state, kinds, source, destination, changed, legal)[0], logits)
        self.assertGreater(abs(float(logits[0, 0] - logits[0, 1])), 1e-5)
        self.assertGreater(abs(float(logits[0, 2] - logits[0, 3])), 1e-5)

    def test_v4_returns_critic_context_for_visible_hand_and_board(self):
        model = ReshadowOmegaModel(dict(_tiny_bank(), omegaV4=True), d_model=32, n_heads=4, n_layers=1)
        feats = torch.zeros(1, 8, FEAT_DIM)
        feats[0, :, 0] = torch.tensor([1, 2, 3, 4, 5, 6, 7, 0])
        cards = torch.tensor([[-1, -1, -1, 0, -1, 0, 1, -1]])
        pad = torch.tensor([[False] * 7 + [True]])
        bag = torch.ones(1, model.num_cards)
        result = model.encode_state(cards, pad, feats, bag, torch.zeros_like(bag), torch.ones(1, dtype=torch.long),
                                    training_mode=True, apply_id_dropout=False, return_context=True)
        critic = result[-1]
        # Selects CLS(1), MY_DECK_CTX(3), own.Hand(4), own.Board(6), foe.Board(7); excludes FOE_LEADER(2), hidden hand(5), pad.
        self.assertEqual(critic.query_mask.sum().item(), 6)
        value = model.compute_privileged_wdl(bag, context=critic)
        model.encode_state(cards, pad, feats, bag * 0, bag, torch.ones(1, dtype=torch.long))
        self.assertTrue(torch.isfinite(value).all())
        torch.testing.assert_close(model.compute_privileged_wdl(bag, context=critic), value)

    def test_slot_capacity_preserves_masks_and_reserves_unknown_mass(self):
        bank = _tiny_bank()
        model = ReshadowOmegaModel(dict(bank, slotCapacity=True), d_model=32, n_heads=4, n_layers=1)
        slots = torch.tensor([[True, True, True, False]])
        legal = torch.tensor([[True, True, False]])
        caps = torch.tensor([[1.0, 0.01, 0.0]], requires_grad=True)
        raw = torch.tensor([[[8.0, 0.0, 20.0]] * 4], requires_grad=True)
        probabilities = model.project_slot_capacity(raw, slots, caps, legal)
        self.assertTrue(bool((probabilities.sum(dim=1) <= caps + 1e-6).all()))
        self.assertEqual(float(probabilities[:, 3].detach().sum()), 0.0)
        self.assertEqual(float(probabilities[..., 2].detach().sum()), 0.0)
        self.assertLess(float(probabilities[0, 0].detach().sum()), 0.5)
        (-probabilities[:, 0, 0].log().sum()).backward()
        self.assertGreater(float(caps.grad[0, 0].abs()), 0.0)
        with tempfile.TemporaryDirectory() as out:
            model.export_rnet(Path(out) / "capacity.rnet")
            self.assertEqual((Path(out) / "capacity.rnet").read_bytes()[:8], b"RNETv219")

    def test_action_set_block_warm_start_and_learnable_null_pointers(self):
        bank = _tiny_bank()
        extended = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        state = torch.randn(2, 6, 32)
        kinds = torch.zeros(2, 3, dtype=torch.long)
        source = torch.tensor([[0, 1, 2], [2, 0, 1]])
        target = torch.tensor([[2, 0, 1], [0, 1, 2]])
        features = torch.randn(2, 3, ACT_FEAT_DIM)
        legal = torch.tensor([[True, True, False], [True, True, True]])
        args = (state, kinds, source, target, features, legal)
        with torch.no_grad():
            extended.action_attn.ffn_scale.fill_(0.25)
        actual = extended.score_actions(*args)[0]
        actual[legal].square().mean().backward()
        for parameter in (extended.action_attn.null_src, extended.action_attn.null_dst, extended.action_attn.ffn_down.weight):
            self.assertGreater(float(parameter.grad.abs().sum()), 0.0)
        with tempfile.TemporaryDirectory() as out:
            path = Path(out) / "action.rnet"
            extended.export_rnet(path)
            self.assertEqual(path.read_bytes()[:8], b"RNETv220")

    def test_explained_variance_is_pooled_and_ignores_invalid_rows(self):
        tensors = {
            "is_online": torch.tensor([True, True, True, False]),
            "outcome_valid": torch.tensor([True, True, False, True]),
            "phase_flag": torch.tensor([0, 1, 0, 1]),
            "terminal_reward": torch.tensor([0., 1., .5, .5]),
        }
        baseline = torch.tensor([0., 1., 20., 20.])
        result = summarize_advantage(tensors, baseline, torch.zeros(4))
        self.assertEqual(result["all"]["decisions"], 2)
        self.assertEqual(result["all"]["explainedVariance"], 1.)
        self.assertIsNone(result[0]["explainedVariance"])
        self.assertIsNone(result[1]["explainedVariance"])

    def test_qkv_blocks_have_independent_normalization(self):
        torch.manual_seed(42)
        fused = torch.randn(3, 32, 32)
        fused[1].mul_(0.001)
        fused[2].zero_()
        expected = torch.stack([zeropower_via_newtonschulz5(matrix) for matrix in fused])
        torch.testing.assert_close(zeropower_via_newtonschulz5(fused), expected)
        self.assertEqual(int(torch.count_nonzero(expected[2])), 0)

    def test_repeated_promotion_requires_coverage_and_spends_error_budget(self):
        missing = {("A", "A"): [.5] * 100}
        self.assertEqual(promotion_interval(missing, 2, 0., 2)["status"], "insufficient-precision")
        full = {("A", "A"): [.5] * 100, ("A", "B"): [.5] * 100}
        single = promotion_interval(full, 2, 0., 1)
        repeated = promotion_interval(full, 2, 0., 2)
        self.assertEqual(repeated["status"], "passed")
        self.assertLess(repeated["ciLow95"], single["ciLow95"])

    def test_optional_ast_features_round_trip_legacy_rnet_layout(self):
        bank = _tiny_bank()
        bank["cards"][-1]["tokens"] = []
        model = ReshadowOmegaModel(dict(bank, deepAstAttention=True, semanticDeckBelief=True),
                                   d_model=32, n_heads=4, n_layers=1)
        with torch.no_grad():
            model.bel_card_query.weight.normal_(std=0.1)
            ast_only, embeddings = model.ast_enc.compute_card_tables()
            self.assertTrue(torch.isfinite(embeddings).all())
            features = torch.randn(3, 32)
            separate = model.bel_deck(features) + model.bel_card_query(features) @ ast_only.T / (32 ** 0.5)
            torch.testing.assert_close(F.linear(features, model.deck_belief_weight(ast_only), model.bel_deck.bias),
                                       separate)
        with tempfile.TemporaryDirectory() as out:
            checkpoint, binary = Path(out) / "test.pt", Path(out) / "test.rnet"
            torch.save(model.state_dict(), checkpoint)
            use_checkpoint_semantics(bank, checkpoint)
            loaded = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
            load_compatible_state_dict(loaded, checkpoint, bank, torch.device("cpu"))
            torch.testing.assert_close(loaded.ast_enc.compute_card_tables()[1], embeddings)
            loaded.export_rnet(binary)
            self.assertEqual(binary.read_bytes()[:8], b"RNETv219")
