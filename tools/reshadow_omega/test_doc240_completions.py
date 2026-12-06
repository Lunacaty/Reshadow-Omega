import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import torch

from bradley_terry import bootstrap_bradley_terry, fit_bradley_terry, validate_anchor_panel
from deck_pool_updater import canonical_deck_digest, update_training_roster
from omega_core import ACT_FEAT_DIM, FEAT_DIM, MAX_ACTIONS, MAX_TOKENS, ReshadowOmegaModel
from omega_optim import HybridMuonAdamW, ModelEma
from pfsp_league import PfspLeague
from test_audit_232_regressions import _tiny_bank
from train_exploiter import build_exploiter_ppo_manifest, register_exploiter_in_league
from train_policy_ppo import (
    compute_ema_td_lambda_wdl,
    ppo_train_epoch,
    restore_training_state,
    snapshot_training_state,
    split_validation_rollouts,
    summarize_wdl_by_turn_buckets,
)
from training_columns import (
    OnlineColumnarView,
    load_online_columnar_cache,
    write_online_columnar_cache,
)


def _synthetic_online_tensors(num_cards: int, num_rows: int = 8) -> dict:
    torch.manual_seed(1234)
    # Rows 0..1 are a 2-page decision (page_index 0, 1) sharing identical state
    page_index = torch.zeros(num_rows, dtype=torch.long)
    page_count = torch.ones(num_rows, dtype=torch.long)
    decision_id = torch.arange(num_rows, dtype=torch.long)
    page_index[1] = 1
    page_count[0] = 2
    page_count[1] = 2
    decision_id[1] = 0

    card_indices = torch.randint(0, num_cards, (num_rows, MAX_TOKENS), dtype=torch.long)
    pad_mask = torch.zeros((num_rows, MAX_TOKENS), dtype=torch.bool)
    pad_mask[:, 8:] = True
    entity_feats = torch.randn((num_rows, MAX_TOKENS, FEAT_DIM), dtype=torch.float32) * 0.1
    own_deck_bag = torch.zeros((num_rows, num_cards), dtype=torch.float32)
    obs_opp_bag = torch.zeros((num_rows, num_cards), dtype=torch.float32)
    true_opp_hid_bag = torch.zeros((num_rows, num_cards), dtype=torch.float32)
    true_opp_hid_bag[:, 0] = 1.0
    true_slot_cards = torch.full((num_rows, 9), -1, dtype=torch.long)
    true_slot_cards[:, 0] = 0
    aux_targets = torch.zeros((num_rows, 4), dtype=torch.float32)

    # Make row 1 share state with row 0
    for t in (card_indices, pad_mask, entity_feats, own_deck_bag, obs_opp_bag, true_opp_hid_bag, true_slot_cards, aux_targets):
        t[1] = t[0]

    legal_mask = torch.zeros((num_rows, MAX_ACTIONS), dtype=torch.bool)
    legal_mask[:, :4] = True
    chosen_local = torch.zeros(num_rows, dtype=torch.long)
    chosen_local[1] = -1  # continuation page without chosen action
    is_online = torch.ones(num_rows, dtype=torch.bool)
    is_online[1] = False

    lineage_id = torch.tensor([10, 10, 10, 10, 20, 20, 20, 20][:num_rows], dtype=torch.long)
    episode_id = torch.tensor([1, 1, 1, 1, 2, 2, 2, 2][:num_rows], dtype=torch.long)
    step_index = torch.tensor([0, 0, 1, 2, 0, 1, 2, 3][:num_rows], dtype=torch.long)
    turns = torch.tensor([1, 1, 4, 8, 2, 5, 7, 9][:num_rows], dtype=torch.long)
    phase_flag = torch.tensor([1, 1, 0, 2, 1, 0, 0, 2][:num_rows], dtype=torch.long)
    wdl_label = torch.tensor([2, 2, 2, 2, 1, 1, 1, 1][:num_rows], dtype=torch.long)
    terminal_reward = torch.where(wdl_label == 2, 1.0, torch.where(wdl_label == 1, 0.5, 0.0))

    return {
        "file_idx": torch.zeros(num_rows, dtype=torch.long),
        "run_id": torch.zeros(num_rows, dtype=torch.long),
        "sampling_temperature": torch.ones(num_rows, dtype=torch.float32),
        "aux_valid_mask": torch.ones((num_rows, 4), dtype=torch.bool),
        "step_index": step_index,
        "decision_id": decision_id,
        "page_index": page_index,
        "page_count": page_count,
        "true_slot_cards": true_slot_cards,
        "selection_order": torch.zeros((num_rows, MAX_ACTIONS), dtype=torch.long),
        "max_selections": torch.zeros(num_rows, dtype=torch.long),
        "prefix_conditioned": torch.zeros(num_rows, dtype=torch.bool),
        "min_selections": torch.zeros(num_rows, dtype=torch.long),
        "lineage_id": lineage_id,
        "episode_id": episode_id,
        "player": torch.zeros(num_rows, dtype=torch.long),
        "turn": turns,
        "phase_flag": phase_flag,
        "is_online": is_online,
        "outcome_valid": torch.ones(num_rows, dtype=torch.bool),
        "wdl_label": wdl_label,
        "opp_clan_idx": torch.ones(num_rows, dtype=torch.long),
        "action_count": torch.full((num_rows,), 4, dtype=torch.long),
        "chosen_local": chosen_local,
        "old_logp": torch.full((num_rows,), -1.3863, dtype=torch.float32),
        "old_v": torch.full((num_rows,), 0.5, dtype=torch.float32),
        "terminal_reward": terminal_reward,
        "aux_targets": aux_targets,
        "card_indices": card_indices,
        "pad_mask": pad_mask,
        "entity_feats": entity_feats,
        "own_deck_bag": own_deck_bag,
        "obs_opp_bag": obs_opp_bag,
        "act_kinds": torch.zeros((num_rows, MAX_ACTIONS), dtype=torch.long),
        "act_src": torch.zeros((num_rows, MAX_ACTIONS), dtype=torch.long),
        "act_dst": torch.zeros((num_rows, MAX_ACTIONS), dtype=torch.long),
        "act_feats": torch.randn((num_rows, MAX_ACTIONS, ACT_FEAT_DIM), dtype=torch.float32) * 0.1,
        "legal_mask": legal_mask,
        "true_opp_hid_bag": true_opp_hid_bag,
    }


class Doc240CompletionTests(unittest.TestCase):
    def test_online_columnar_cache_dedup_lazy_fetch_and_zero_copy_split(self):
        bank = _tiny_bank()
        tensors = _synthetic_online_tensors(len(bank["cards"]))
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "online_cache"
            write_online_columnar_cache(cache_dir, tensors, source_fingerprints={"a.otraj": "abc"})
            view, meta = load_online_columnar_cache(cache_dir)
            try:
                self.assertEqual(meta["numRows"], 8)
                self.assertEqual(meta["numUniqueStates"], 7)
                self.assertLess(meta["stateDeduplicationRatio"], 1.0)
                idx = torch.tensor([0, 1, 4, 7])
                for key, expected in tensors.items():
                    torch.testing.assert_close(view.fetch_rows(key, idx), expected[idx])
                tr, va = split_validation_rollouts(view, 0.5, seed=7)
                self.assertIsInstance(tr, OnlineColumnarView)
                self.assertIsInstance(va, OnlineColumnarView)
                self.assertEqual(tr.num_rows + va.num_rows, 8)
                self.assertTrue(set(tr["lineage_id"].tolist()).isdisjoint(set(va["lineage_id"].tolist())))
                view.close()
                self.assertGreater(len(tr["action_count"]), 0)
                tr.close()
                va.close()
            finally:
                view.close()

    def test_online_cache_replacement_preserves_previous_cache_on_failed_publish(self):
        tensors = _synthetic_online_tensors(8)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "cache"
            write_online_columnar_cache(directory, tensors, dataset_meta={"fingerprints": ["first"]})
            with patch.object(Path, "rename", autospec=True, side_effect=self._fail_cache_publish):
                with self.assertRaisesRegex(OSError, "injected"):
                    write_online_columnar_cache(directory, tensors, dataset_meta={"fingerprints": ["second"]})
            view, manifest = load_online_columnar_cache(directory)
            try:
                self.assertEqual(manifest["datasetMeta"], {"fingerprints": ["first"]})
                subset = view.select([5, 1, 3])
                view.close()
                try:
                    out = np.empty((2, *tensors["entity_feats"].shape[1:]), dtype=np.float32)
                    subset.fetch_into("entity_feats", torch.tensor([2, 1]), out)
                    np.testing.assert_array_equal(out, tensors["entity_feats"][[3, 0]].numpy())
                finally:
                    subset.close()
            finally:
                view.close()
            write_online_columnar_cache(directory, tensors, dataset_meta={"fingerprints": ["second"]})
            latest, manifest = load_online_columnar_cache(directory)
            latest.close()
            self.assertEqual(manifest["datasetMeta"], {"fingerprints": ["second"]})

    @staticmethod
    def _fail_cache_publish(src, dst):
        if src.name.startswith(".online-cache-"):
            raise OSError("injected publish failure")
        src.replace(dst)

    def test_ast_meta_root_mode_preserves_legacy_weights_and_rule_ablation(self):
        bank = {**_tiny_bank(), "deepAstAttention": True}
        fresh = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1).eval()
        encoder = fresh.ast_enc
        self.assertTrue(encoder.use_meta_root_output)
        self.assertEqual(encoder.tree_rel_depth_bias.weight.count_nonzero().item(), 0)
        self.assertEqual(encoder.tree_edge_bias.weight.count_nonzero().item(), 0)
        legacy_state = fresh.state_dict()
        legacy_state.pop("ast_enc.meta_root_output_mode")
        legacy = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1).eval()
        legacy.load_state_dict(legacy_state)
        self.assertFalse(legacy.ast_enc.use_meta_root_output)
        with torch.no_grad():
            self.assertFalse(torch.allclose(encoder.compute_card_tables()[0], legacy.ast_enc.compute_card_tables()[0]))
            for ast in (encoder, legacy.ast_enc):
                ast.suppress_rules = torch.ones(fresh.num_cards, dtype=torch.bool)
            torch.testing.assert_close(encoder.compute_card_tables()[0], legacy.ast_enc.compute_card_tables()[0])

    def test_grouped_distillation_matches_individual_paged_losses(self):
        from distill_snapshot_pool import (
            _batched_special_outputs, _belief_masks, _decision_support, _distill_loss,
            _special_batch_loss, ensemble_teacher_targets,
        )

        bank = {**_tiny_bank(), "omegaV4": True}
        model = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1).eval()
        tensors = _synthetic_online_tensors(len(bank["cards"]))
        tensors["card_indices"][:, 4] = -1
        tensors["entity_feats"][:, 4, 0] = 5
        decisions = []
        for i, rows in enumerate(([0, 1], [2, 3], [4])):
            batch = {key: value[rows] for key, value in tensors.items()}
            support, prefix = _decision_support(batch)
            decisions.append((i, batch, support, prefix))
        outputs = _batched_special_outputs(model, decisions, None, None)
        targets, losses = [], []
        for (_, batch, support, prefix), output in zip(decisions, outputs):
            _, candidates, hidden = _belief_masks(model, batch, True, None)
            target = list(ensemble_teacher_targets(
                [model], batch, 1.2, paged=True, prefix=prefix, support=support, full_heads=True,
                slot_candidates=candidates, predictions=[output],
            ))
            if target[3] is not None:
                target[3] = target[3][hidden]
            targets.append(target)
            losses.append(_distill_loss(model, None, batch, 1.2, 1., .25, None, None, paged=True,
                                        support=support, cached_targets=target, student_outputs=output)["loss"])
        result = _special_batch_loss(model, decisions, outputs, targets, 1.2, None)
        torch.testing.assert_close(result, torch.stack(losses).sum())
        result.backward()
        self.assertTrue(torch.isfinite(model.wdl_out.weight.grad).all())

    def test_trimmed_ordinary_action_scoring_preserves_sparse_legal_actions(self):
        from train_policy_ppo import ACTION_COLUMNS, _score_ordinary_policy

        bank = {**_tiny_bank(), "omegaV4": True}
        model = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1).eval()
        encoded = torch.randn(3, MAX_TOKENS, 32)
        batch = _synthetic_online_tensors(len(bank["cards"]), num_rows=3)
        batch["legal_mask"].zero_()
        batch["legal_mask"][:, [0, 3, 13]] = True
        batch["act_kinds"][:, 13] = 2
        batch["act_dst"][:, 3] = 4
        with torch.no_grad():
            reference = model.score_actions(encoded, *(batch[key] for key in ACTION_COLUMNS))[0]
            for rows in (torch.arange(3), torch.tensor([0, 2])):
                trimmed = _score_ordinary_policy(model, encoded, batch, rows, 16)
                torch.testing.assert_close(trimmed[rows][batch["legal_mask"][rows]],
                                           reference[rows][batch["legal_mask"][rows]], atol=1e-6, rtol=1e-5)

    def test_sprint_preflight_rejects_overlapping_rosters(self):
        from run_v2_ppo_sprint import check_sprint_rosters

        def deck(ids):
            return {"deck": {"leaderClan": "Forest", "cards": [{"card_id": cid, "count": 1} for cid in ids]}}

        roster = {"train": [deck([1, 2]), deck([3, 4])], "holdout": [deck([1, 2])]}
        with self.assertRaisesRegex(ValueError, "also appears"):
            check_sprint_rosters(roster, [], [])
        roster["holdout"] = [deck([5, 6])]
        with self.assertRaisesRegex(ValueError, "held-out card or core"):
            check_sprint_rosters(roster, [], [[3, 4]])
        self.assertEqual(check_sprint_rosters(roster, [5], [[1, 3]]), {"trainingDecks": 2, "holdoutDecks": 1})

    def test_ppo_two_sided_clip_phase_grad_atomic_rollback_and_ema_td_lambda(self):
        bank = _tiny_bank()
        device = torch.device("cpu")
        model = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1).to(device)
        ema = ModelEma(model, decay=0.99)
        opt = HybridMuonAdamW(model, lr_adam=1e-3, lr_muon=1e-3, weight_decay=1e-2)
        tensors = _synthetic_online_tensors(len(bank["cards"]))

        pub_td, priv_td = compute_ema_td_lambda_wdl(ema.shadow, tensors, device, td_lambda=0.8)
        self.assertEqual(tuple(pub_td.shape), (8, 3))
        self.assertEqual(tuple(priv_td.shape), (8, 3))
        # Terminal step of episode 1 (row 3) must equal exact WDL one-hot [0, 0, 1]
        torch.testing.assert_close(pub_td[3], torch.tensor([0.0, 0.0, 1.0]))
        torch.testing.assert_close(priv_td[7], torch.tensor([0.0, 1.0, 0.0]))
        # Continuation page (row 1) shares target with head (row 0)
        torch.testing.assert_close(pub_td[0], pub_td[1])
        # Probabilities sum to 1 everywhere
        torch.testing.assert_close(pub_td.sum(dim=-1), torch.ones(8))

        snap = snapshot_training_state(model, ema, opt)
        before_w = model.wdl_out.weight.detach().clone()
        adv = torch.randn(8)
        stats = ppo_train_epoch(
            model, ema, opt, tensors, adv, None, device,
            batch_size=8, public_wdl_targets=pub_td, priv_wdl_targets=priv_td,
            mask_mulligan_heuristics=True,
        )
        for key in ("clip_frac_upper", "clip_frac_lower", "dual_clip_frac",
                    "phase_grad_main", "phase_grad_mulligan", "phase_grad_choice"):
            self.assertIn(key, stats)
        self.assertFalse(torch.allclose(model.wdl_out.weight.detach(), before_w))

        restore_training_state(model, ema, opt, snap)
        torch.testing.assert_close(model.wdl_out.weight.detach(), before_w)

    def test_wide_off_policy_decision_does_not_bootstrap_learner_value(self):
        bank = _tiny_bank()
        model = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        tensors = _synthetic_online_tensors(len(bank["cards"]))
        tensors["is_online"][:2] = False
        tensors["wdl_label"][2] = 0
        public, privileged = compute_ema_td_lambda_wdl(model, tensors, torch.device("cpu"), td_lambda=0.0)
        terminal = torch.tensor([[0., 0., 1.], [0., 0., 1.]])
        torch.testing.assert_close(public[:2], terminal)
        torch.testing.assert_close(privileged[:2], terminal)

    def test_ppo_kl_guard_stops_first_optimizer_update(self):
        bank = _tiny_bank()
        model = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        ema = ModelEma(model, decay=0.99)
        opt = HybridMuonAdamW(model, lr_adam=1e-3, lr_muon=1e-3, separate_privileged_critic=True)
        tensors = _synthetic_online_tensors(len(bank["cards"]))
        tensors["old_logp"].fill_(-10.)
        stats = ppo_train_epoch(
            model, ema, opt, tensors, torch.ones(8), None, torch.device("cpu"),
            batch_size=8, target_kl=.01)
        self.assertTrue(stats["early_stopped"])
        self.assertEqual(stats["optimizer_batches"], 0)
        self.assertLess(stats["kl_lr_scale"], 1.)
        self.assertEqual(ema.num_updates, 0)

    def test_turn_bucket_wdl_summary(self):
        turns = torch.tensor([1, 2, 5, 6, 8, 10])
        valid = torch.ones(6, dtype=torch.bool)
        labels = torch.tensor([2, 1, 0, 1, 2, 1])
        probs = torch.tensor([
            [0.1, 0.1, 0.8],
            [0.1, 0.7, 0.2],
            [0.8, 0.1, 0.1],
            [0.4, 0.3, 0.3],
            [0.1, 0.1, 0.8],
            [0.1, 0.8, 0.1],
        ])
        buckets = summarize_wdl_by_turn_buckets(turns, valid, labels, probs)
        self.assertEqual(buckets["T1-T3"]["decisions"], 2)
        self.assertEqual(buckets["T4-T6"]["decisions"], 2)
        self.assertEqual(buckets["T7+"]["decisions"], 2)
        self.assertAlmostEqual(buckets["T1-T3"]["drawRecall"], 1.0, places=5)
        self.assertAlmostEqual(buckets["T4-T6"]["drawRecall"], 0.0, places=5)
        self.assertAlmostEqual(buckets["T7+"]["drawRecall"], 1.0, places=5)

    def test_belief_feasible_projection_and_independent_ast_ablation_flags(self):
        bank = _tiny_bank()
        for flags in (
            {"astTreeBias": True, "astMetaRoot": False, "astRelPos": False},
            {"astTreeBias": False, "astMetaRoot": True, "astRelPos": False},
            {"astTreeBias": False, "astMetaRoot": False, "astRelPos": True},
        ):
            m = ReshadowOmegaModel(dict(bank, **flags), d_model=32, n_heads=4, n_layers=1)
            ast_only, full_emb = m.ast_enc.compute_card_tables()
            self.assertTrue(bool(torch.isfinite(ast_only).all()))
            self.assertTrue(bool(torch.isfinite(full_emb).all()))

        raw_post = torch.tensor([[2.5, 2.5, 2.5, 0.5]])
        max_rem = torch.tensor([[3.0, 2.0, 3.0, 3.0]])
        cands = torch.tensor([[True, True, True, False]])
        proj = ReshadowOmegaModel.project_deck_posterior(raw_post, max_rem, cands, total_hidden_cap=torch.tensor([4.0]))
        self.assertLessEqual(float(proj.sum()), 4.0 + 1e-5)
        self.assertEqual(float(proj[0, 3]), 0.0)
        self.assertLessEqual(float(proj[0, 1]), 2.0 + 1e-5)

    def test_league_opponent_conditional_weights_and_exploiter_registration(self):
        league = PfspLeague()
        league.register("opp1", "a.rnet", role="historical")
        league.opponents["opp1"].strata["iter1"] = {
            '["Elf", "Royal", true]': [1, 0, 5],
            '["Elf", "Royal", false]': [5, 0, 1],
        }
        cond = league.opponent_conditional_matchup_weights("opp1", include_seat=True)
        self.assertEqual(len(cond), 2)
        weakest = league.weakest_strata_for("opp1", top_k=1)
        self.assertTrue(weakest[0]["first"])
        self.assertGreater(weakest[0]["weight"], 1.0)

        with tempfile.TemporaryDirectory() as tmp:
            lpath = str(Path(tmp) / "league.json")
            league.save(lpath)
            res = register_exploiter_in_league(lpath, "exp1", "e.rnet", "e.pt", vs_main_winrate=0.60)
            self.assertTrue(res["registered"])
            reloaded = PfspLeague.load(lpath)
            self.assertIn("exp1", reloaded.opponents)
            m = build_exploiter_ppo_manifest(
                ast_bank="b.json", init_ckpt="i.pt", behavior_rnet="i.rnet",
                trajectories=["t.otraj"], out_dir=tmp, held_out_card_ids=[], seed=1,
            )
            self.assertEqual(m["ratioTol"], 1e-2)

    def test_doc241_p0_fixes_muon_rmsnorm_vanilla_ast_null_mix_interleaved_cache_and_sprt(self):
        from omega_core import RMSNorm
        from run_v2_ppo_sprint import promotion_interval

        # 1. RMSNorm FP16 overflow guard
        norm = RMSNorm(16).half()
        big_x = torch.full((2, 4, 16), 500.0, dtype=torch.float16)
        out = norm(big_x)
        self.assertTrue(bool(torch.isfinite(out).all()))

        # 2. Vanilla tokenless card under default deepAstAttention=False must produce finite tables
        bank = _tiny_bank()
        bank["cards"][-1]["tokens"] = []
        m_default = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        ast_only, full_emb = m_default.ast_enc.compute_card_tables()
        self.assertTrue(bool(torch.isfinite(ast_only).all()) and bool(torch.isfinite(full_emb).all()))

        # 3. V4 ActionSetBlock hard-null pointers zero bilinear pair_weight on missing src/dst
        m_full = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        src = torch.ones(1, 2, 32)
        dst = torch.ones(1, 2, 32)
        _, _, pw = m_full.action_attn.pointers(src, dst, torch.tensor([[0, 1]]), torch.tensor([[1, 0]]), hard_null=True)
        self.assertTrue(bool((pw == 0.0).all()))

        # 4. HybridMuonAdamW excludes bel_history_proj/bel_card_query and splits in_proj_weight
        opt = HybridMuonAdamW(m_full, lr_adam=1e-3, lr_muon=1e-3)
        muon_all = {id(p) for g in opt.muon.param_groups for p in g["params"]}
        muon_qkv = {id(p) for g in opt.muon.param_groups if g.get("split_qkv") for p in g["params"]}
        self.assertNotIn(id(m_full.bel_history_proj.weight), muon_all)
        self.assertNotIn(id(m_full.bel_card_query.weight), muon_all)
        self.assertIn(id(m_full.priv_cross_attn.in_proj_weight), muon_qkv)

        # 5. Interleaved multi-page decisions map to exact decision head state
        tensors = _synthetic_online_tensors(len(bank["cards"]), num_rows=4)
        # Interleave: row0=(dec0,p0), row1=(dec1,p0), row2=(dec0,p1), row3=(dec1,p1)
        tensors["decision_id"] = torch.tensor([0, 1, 0, 1], dtype=torch.long)
        tensors["page_index"] = torch.tensor([0, 0, 1, 1], dtype=torch.long)
        tensors["page_count"] = torch.tensor([2, 2, 2, 2], dtype=torch.long)
        tensors["entity_feats"][0] = 1.0
        tensors["entity_feats"][1] = 2.0
        tensors["entity_feats"][2] = 1.0
        tensors["entity_feats"][3] = 2.0
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "cache"
            write_online_columnar_cache(cache, tensors)
            view, _ = load_online_columnar_cache(cache)
            try:
                torch.testing.assert_close(view.fetch_rows("entity_feats", torch.tensor([2])), tensors["entity_feats"][0:1])
                torch.testing.assert_close(view.fetch_rows("entity_feats", torch.tensor([3])), tensors["entity_feats"][1:2])
            finally:
                view.close()

        # 6. paired_t and sprt pass a realistic +8% winrate gain at 56 blocks (28 strata x 2 blocks)
        # while Hoeffding still requires >+19.8% and rejects it as insufficient-precision
        groups = {(f"c{i}", f"c{j}"): [0.08, 0.08] for i in range(7) for j in range(i, 7)}
        self.assertEqual(promotion_interval(groups, 28, 0.0, 2, method="hoeffding")["status"], "insufficient-precision")
        self.assertEqual(promotion_interval(groups, 28, 0.0, 2, method="paired_t")["status"], "passed")
        self.assertEqual(promotion_interval(groups, 28, 0.0, 2, method="sprt")["status"], "passed")

    def test_doc242_p0_and_integration_contracts(self):
        import json
        import numpy as np
        from omega_core import fixed_batch_forward, use_checkpoint_semantics
        from run_coevolution_cycle import run_coevolution_cycle
        from surrogate_cmamae import project_batch_vectors_to_legal_decks
        from train_exploiter import score_matches_json
        from distill_snapshot_pool import distill_multipage_decision

        # 1. fixed_batch_forward supports bsz=192 -> bucket 256 without raising
        x = (torch.randn(192, 4),)
        out = fixed_batch_forward(x, 256, lambda ins: ins[0] * 2.0)
        self.assertEqual(tuple(out.shape), (192, 4))
        torch.testing.assert_close(out, x[0] * 2.0)

        # 2. V4 ActionSetBlock hard-null pointers propagate gradients to null_src and null_dst
        bank = _tiny_bank()
        m = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        src = torch.randn(1, 2, 32)
        dst = torch.randn(1, 2, 32)
        s_out, d_out, pw = m.action_attn.pointers(src, dst, torch.tensor([[0, 1]]), torch.tensor([[1, 0]]), hard_null=True)
        loss = (s_out.sum() + d_out.sum() + pw.sum())
        loss.backward()
        self.assertGreater(float(m.action_attn.null_src.grad.abs().sum()), 0.0)
        self.assertGreater(float(m.action_attn.null_dst.grad.abs().sum()), 0.0)

        # 3. V4 checkpoint round-trips omegaV4 + full Deep-AST flags through use_checkpoint_semantics
        m_ast = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        with tempfile.TemporaryDirectory() as tmp:
            ckpt = Path(tmp) / "ast_flags.pt"
            torch.save(m_ast.state_dict(), ckpt)
            bank_loaded = _tiny_bank()
            use_checkpoint_semantics(bank_loaded, str(ckpt))
            self.assertTrue(bank_loaded.get("omegaV4"))
            m_reloaded = ReshadowOmegaModel(bank_loaded, d_model=32, n_heads=4, n_layers=1)
            self.assertTrue(m_reloaded.ast_enc.use_deep_tree_bias)
            self.assertTrue(m_reloaded.ast_enc.use_meta_root)
            self.assertTrue(m_reloaded.ast_enc.use_rel_pos_bias)

        # 4. distill_multipage_decision works on 2-page decision with sync_metrics=False
        student = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1)
        teacher = ReshadowOmegaModel(bank, d_model=32, n_heads=4, n_layers=1).eval()
        opt = HybridMuonAdamW(student, lr_adam=1e-3, lr_muon=1e-3)
        t_all = _synthetic_online_tensors(len(bank["cards"]), num_rows=4)
        bg = {k: v[:2] for k, v in t_all.items()}
        m_dict, stepped = distill_multipage_decision(student, [teacher], bg, opt, sync_metrics=False)
        self.assertTrue(stepped)
        self.assertTrue(bool(torch.isfinite(m_dict["loss"])))

        # 5. train_exploiter score_matches_json parses learnerSeat and draw=-2 accurately
        with tempfile.TemporaryDirectory() as tmp:
            mp = Path(tmp) / "m.matches.json"
            mp.write_text(json.dumps({"matches": [
                {"learnerSeat": 0, "winner": 0},   # win = 1.0
                {"learnerSeat": 1, "winner": 1},   # win = 1.0
                {"learnerSeat": 1, "winner": -2},  # draw = 0.5
                {"learnerSeat": 1, "winner": 0},   # loss = 0.0
            ]}), encoding="utf-8")
            self.assertAlmostEqual(score_matches_json(mp), 2.5 / 4.0, places=6)

        # 6. CMA-MAE continuous projection unlocks 1-of/2-of tech cards & coevolution enforces clan/victim gates
        u = np.array([[2.0] * 8 + [0.0] * 10 + [-1.5] * 6], dtype=np.float32)
        lims = np.full(24, 3.0, dtype=np.float32)
        cnts = project_batch_vectors_to_legal_decks(u, lims, deck_size=40)[0]
        self.assertEqual(int(cnts.sum()), 40)
        self.assertTrue(any(c in (1, 2) for c in cnts))

        with tempfile.TemporaryDirectory() as tmp:
            def mk(name, clan, base):
                return {"name": name, "clan": clan, "cardCounts": {str(base + i): (3 if i < 13 else 1) for i in range(14)}}
            r_in = Path(tmp) / "roster_in.json"
            r_out = Path(tmp) / "roster_out.json"
            prop = Path(tmp) / "proposals.json"
            scores = Path(tmp) / "scores.json"
            audit = Path(tmp) / "audit.json"
            r_in.write_text(json.dumps({
                "heldOutCardIds": [],
                "trainDecks": [mk("old_strong", "Elf", 100)],
                "evalDecks": [mk("eval_0", "Elf", 300)],
            }), encoding="utf-8")
            prop.write_text(json.dumps({"proposedByClan": {"Elf": [mk("new_weaker", "Elf", 500)]}}), encoding="utf-8")
            scores.write_text(json.dumps({"old_strong": 0.60, "new_weaker": 0.55}), encoding="utf-8")
            res = run_coevolution_cycle(
                roster_in=r_in, roster_out=r_out, proposals_path=prop,
                verified_scores_path=scores, audit_out=audit,
            )
            self.assertEqual(res["replacedCount"], 0)
            self.assertIn("victim", res["rejected"][0]["reason"])

    def test_bradley_terry_anchor_panel_and_rating_monotonicity(self):
        anchors = [{"id": f"a{i}", "sha256": f"h{i}"} for i in range(5)]
        meta = validate_anchor_panel(anchors, verify_files=False)
        self.assertEqual(meta["anchorCount"], 5)
        with self.assertRaises(ValueError):
            validate_anchor_panel(anchors[:3], verify_files=False)

        matches = [
            ("cand", "a0", 16.0, 20.0),
            ("cand", "a1", 14.0, 20.0),
            ("cand", "a2", 12.0, 20.0),
            ("cand", "a3", 10.0, 20.0),
            ("cand", "a4", 8.0, 20.0),
            ("a4", "a0", 16.0, 20.0),
            ("a3", "a1", 14.0, 20.0),
            ("a2", "a0", 13.0, 20.0),
        ]
        ratings = bootstrap_bradley_terry(matches, anchor_ids=meta["anchors"], resamples=40, seed=42)
        anchor_mean = sum(ratings[a]["elo"] for a in meta["anchors"]) / 5.0
        self.assertAlmostEqual(anchor_mean, 1500.0, delta=0.1)
        self.assertGreater(ratings["a4"]["elo"], ratings["a0"]["elo"])
        self.assertLessEqual(ratings["cand"]["ciLow95"], ratings["cand"]["ciHigh95"])

    def test_cmamae_deck_pool_updater_preserves_frozen_eval_and_blocks_heldout(self):
        def make_deck(name, clan, base_id):
            return {"name": name, "clan": clan, "cardCounts": {str(base_id + i): (3 if i < 13 else 1) for i in range(14)}}

        roster = {
            "heldOutCardIds": [999],
            "trainDecks": [make_deck("train_weak", "Elf", 100), make_deck("train_strong", "Elf", 200)],
            "evalDecks": [make_deck("eval_frozen", "Elf", 300)],
        }
        eval_digest = canonical_deck_digest(roster["evalDecks"])
        bad_heldout = {"name": "cand_leak", "clan": "Elf", "cardCounts": {"999": 1, **{str(400 + i): 3 for i in range(13)}}}
        good_cand = make_deck("cand_good", "Elf", 500)
        dup_eval = make_deck("cand_dup_eval", "Elf", 300)

        updated, audit = update_training_roster(
            roster,
            {"Elf": [bad_heldout, dup_eval, good_cand]},
            {"train_weak": 0.42, "train_strong": 0.58, "cand_leak": 0.80, "cand_dup_eval": 0.80, "cand_good": 0.61},
            expected_eval_digest=eval_digest,
            min_verified_winrate=0.52,
            max_replace_per_clan=1,
        )
        self.assertEqual(audit["replacedCount"], 1)
        self.assertEqual(audit["replacements"][0]["replaced"], "train_weak")
        self.assertEqual(audit["replacements"][0]["inserted"], "cand_good")
        self.assertEqual(canonical_deck_digest(updated["evalDecks"]), eval_digest)
        reasons = {r["name"]: r["reason"] for r in audit["rejected"]}
        self.assertIn("heldOutCardIds", reasons["cand_leak"])
        self.assertIn("frozen eval", reasons["cand_dup_eval"])


if __name__ == "__main__":
    unittest.main()
