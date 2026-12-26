"""No games, optimizer steps or file writes. Set V8_PROBE_DLL for the bounded engine test."""
import json
import os
import subprocess
import unittest
from dataclasses import replace
from pathlib import Path

import torch

from tools.reshadow_v8.schema import V8Sample, expand_verified_paths, split_and_verify_no_leakage, encode_legal_actions
from tools.reshadow_v8.train_v8 import V8SampleDataset, collate_v8_batch, replay_prefix
from tools.reshadow_v8.model import ReshadowV8Model, V8ModelConfig
from tools.reshadow_v8.losses import compute_build_loss
from tools.reshadow_v8.tests.test_v8_suite import _make_dummy_rule_bank, _make_sample


class TransitionContract(unittest.TestCase):
    def test_tie_no_action_or_selector(self):
        item = V8SampleDataset([_make_sample(delta=0.0)], _make_dummy_rule_bank())[0]
        self.assertFalse(item["select_eligible"])
        self.assertFalse(item["exec_eligible"])

    def test_unknown_provider_not_a_negative(self):
        raw = torch.tensor([[0.2, 1.0]], requires_grad=True)
        value = compute_build_loss(raw, torch.zeros(1), torch.tensor([[1., -1.]]),
                                   torch.zeros(1), torch.ones(1).bool(), torch.ones(1))
        grad, = torch.autograd.grad(value, raw)
        self.assertEqual(grad[0, 1], 0)
        self.assertLess(grad[0, 0], 0)

    def test_symmetric_deck_pair_independent_of_parent(self):
        a = replace(_make_sample(), deck_pair_hash="sealed")
        b = replace(a, split="blind_test", root_id="new", parent_game="another")
        with self.assertRaisesRegex(ValueError, "deck pair"):
            split_and_verify_no_leakage([a, b])

    def test_material_and_prompt_semantics(self):
        state = _make_sample().actor_state
        menus = [{"kind": "fusecards", "material_count": 1, "material_entity_ids": [i]} for i in (2, 5)]
        menus += [{"kind": kind} for kind in ("choice_SelectMode", "choice_SelectTarget", "endturn")]
        self.assertEqual(torch.unique(encode_legal_actions(menus, state), dim=0).shape[0], len(menus))

    @torch.no_grad()
    def test_train_context_matches_online(self):
        a = _make_sample()
        b = replace(a, prefix_states=[a.actor_state, a.actor_state])
        batch = collate_v8_batch([V8SampleDataset([s], _make_dummy_rule_bank())[0] for s in (a, b)])
        net = ReshadowV8Model(V8ModelConfig(d_model=24, n_heads=3, state_layers=1)).eval()
        replayed = replay_prefix(net, batch)
        self.assertEqual(replayed[0].abs().sum().item(), 0)
        prev = None
        for _ in range(2):
            _, prev = net.state_encoder(batch["global_vec"][1:], batch["entity_feats"][1:], prev_memory=prev)
        torch.testing.assert_close(replayed[1:], prev, atol=1e-5, rtol=1e-5)

    @unittest.skipUnless(os.environ.get("V8_PROBE_DLL"), "Set V8_PROBE_DLL to the isolated build")
    def test_actual_two_step_engine_to_dataset(self):
        p = subprocess.run(["dotnet", os.environ["V8_PROBE_DLL"], "--v8-contract-probe", "--emit-transitions"],
                           cwd=Path(__file__).resolve().parents[3], encoding="utf8", capture_output=True,
                           timeout=40, check=True)
        report = json.loads(p.stdout)
        self.assertTrue(report["pass"])
        self.assertGreaterEqual(report["distinct_complete_openings"], 2)
        fixture = report["fixture"]
        step = fixture["exec_trace"][0]
        raw = dict(fixture, sample_id="fixture", root_id="fixture", parent_game="fixture",
                   deck_pair_hash="fixture", trial_scope=report["scope"], split="train",
                   contract_version="v8.1-before-action", status="verified", evidence_kind="conditional_practice",
                   comparison_kind="whole_plan", first_step_legal=True, full_plan_completed=True,
                   exec_label_valid=True, outcome_comparable=False,
                   actor_state=step["state_before"], legal_set=step["legal_before"], cursor=step["cursor_before"],
                   chosen=step["chosen_legal_index"], equiv_action_indices=step["equiv_action_indices"])
        rows = expand_verified_paths([V8Sample.from_dict(raw)])
        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(rows[1].cursor["completed_steps"], 1)
        self.assertGreater(len(rows[1].prefix_states), len(rows[0].prefix_states))
        ds = V8SampleDataset(rows, _make_dummy_rule_bank())
        self.assertTrue(all(ds[i]["exec_eligible"] and not ds[i]["select_eligible"] for i in range(len(rows))))
        with self.assertRaises(ValueError):
            V8Sample.from_dict(dict(raw, cursor=step["cursor_after"]))
        with self.assertRaises(ValueError):
            V8Sample.from_dict(dict(raw, full_plan_completed=False))
        with self.assertRaises(ValueError):
            V8Sample.from_dict(dict(raw, trial_scope="real_hidden_shuffle"))
