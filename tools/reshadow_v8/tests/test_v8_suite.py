"""Comprehensive unit & integration test suite for Reshadow V8 (Python + C# contract).

Covers all acceptance-review Stage 1 counterexamples & invariants:
  - Hidden metadata isolation
  - 4 Plan-Graph semantic counterexamples (guard threshold, binding entity, order_edges, obs_branch threshold)
  - Synonymous node_id renumbering positive control (bit-for-bit invariant)
  - Invalid / fallback equivalence-class masking (never silently defaults to index 0)
  - Rule namespace / parent_rules_hash mismatch loud rejection
  - Conditional-practice selector-head zero-gradient isolation
  - Unknown-status zero-loss and zero-gradient verification
  - Student-in-the-loop checkpoint probe + missing-checkpoint loud failure
  - C# --v8-self-test -> Python training roundtrip
"""

from __future__ import annotations

import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from tools.reshadow_v8.losses import compute_v8_losses
from tools.reshadow_v8.model import ReshadowV8Model, V8ModelConfig
from tools.reshadow_v8.schema import (
    V8RuleBank,
    V8Sample,
    assert_no_hidden_leakage,
    encode_actor_state,
    encode_legal_actions,
    encode_plan_graph,
    load_v8_samples,
    split_and_verify_no_leakage,
    verify_rule_compatibility,
)
from tools.reshadow_v8.train_v8 import (
    V8SampleDataset,
    collate_v8_batch,
    load_v8_checkpoint,
    save_v8_checkpoint,
    train_v8_epoch,
)


def _make_dummy_rule_bank(rules_hash: str = "deadbeef12345678") -> V8RuleBank:
    return V8RuleBank.from_dict(
        {
            "rules_hash": rules_hash,
            "operators": [
                {
                    "op_id": "core:attack_leader",
                    "is_core_action": True,
                    "base_cost": 0,
                    "static_numeric_magnitude": 2,
                    "action_kind": "attack",
                    "write_channels": ["enemy_leader_damage"],
                    "reads": [{"kind": "zone", "key": "board_ready_follower"}],
                    "writes": [{"kind": "leader_life", "key": "enemy_life_delta"}],
                    "consumes": [],
                },
                {
                    "op_id": "card:101:play",
                    "is_core_action": False,
                    "base_cost": 2,
                    "base_attack": 2,
                    "base_life": 2,
                    "static_numeric_magnitude": 4,
                    "is_loopable": True,
                    "has_scaling_expr": True,
                    "action_kind": "playcard",
                    "write_channels": ["enemy_leader_damage", "storm_or_rush_attack"],
                    "reads": [{"kind": "counter", "key": "combo"}],
                    "writes": [{"kind": "zone", "key": "board_ready_follower"}],
                    "consumes": [{"kind": "counter", "key": "pp"}],
                },
            ],
        }
    )


def _make_rich_plan_graph() -> dict:
    return {
        "plan_id": "p_rich",
        "win_mode": "combo_burst_lethal",
        "dependency_depth": 2,
        "required_turns": 1,
        "required_pp_total": 4,
        "nodes": [
            {"node_id": 0, "kind": "root", "operator_id": "root", "operator_ast_signature": "ROOT"},
            {
                "node_id": 1,
                "kind": "action_step",
                "operator_id": "card:101:play",
                "operator_ast_signature": "CARD:abc",
                "action_kind": "playcard",
                "estimated_pp_cost": 2,
                "guards": [{"op": "ge", "counter": "combo", "threshold": 1, "scope": "self", "zone": "hand"}],
                "bindings": [{"slot": "subject", "entity_id": 2}],
            },
            {
                "node_id": 2,
                "kind": "action_step",
                "operator_id": "core:attack_leader",
                "operator_ast_signature": "CORE:AttackLeader",
                "action_kind": "attack",
                "estimated_pp_cost": 0,
            },
        ],
        "order_edges": [
            {"from_node_id": 0, "to_node_id": 1, "kind": "must_precede"},
            {"from_node_id": 1, "to_node_id": 2, "kind": "must_precede"},
        ],
        "obs_branches": [
            {
                "from_node_id": 1,
                "to_node_id": 2,
                "condition": {"op": "ge", "counter": "own_pp", "threshold": 1, "scope": "self"},
            }
        ],
    }


def _make_sample(
    sample_id: str = "s0",
    root_id: str = "r0",
    evidence_kind: str = "natural_paired",
    status: str = "verified",
    delta: float | None = 0.5,
    equiv_indices: list[int] | None = None,
    used_fallback: bool = False,
    exec_label_valid: bool = True,
    outcome_comparable: bool = True,
    rules_hash: str = "deadbeef12345678",
    parent_rules_hash: str = "deadbeef12345678",
    rule_namespace: str = "kernel_v3",
) -> V8Sample:
    return V8Sample.from_dict(
        {
            "sample_id": sample_id,
            "root_id": root_id,
            "parent_game": "g0",
            "rules_hash": rules_hash,
            "parent_rules_hash": parent_rules_hash,
            "rule_namespace": rule_namespace,
            "evidence_kind": evidence_kind,
            "comparison_kind": "whole_plan",
            "status": status,
            "used_fallback": used_fallback,
            "exec_label_valid": exec_label_valid,
            "outcome_comparable": outcome_comparable,
            "actor_state": {
                "actor": 0,
                "turn_number": 5,
                "own_leader_life": 18,
                "enemy_leader_life": 14,
                "own_pp": 5,
                "own_max_pp": 5,
                "own_hand_count": 4,
                "own_deck_count": 28,
                "enemy_hand_count": 4,
                "enemy_deck_count": 29,
                "visible_entities": [
                    {"entity_id": 2, "entry_serial": 1, "zone": "hand", "is_self": True, "cost": 2, "attack": 2, "life": 2, "max_life": 2, "has_storm": True},
                    {"entity_id": 5, "entry_serial": 2, "zone": "hand", "is_self": True, "cost": 4, "attack": 4, "life": 3, "max_life": 3, "has_storm": False},
                    {"entity_id": 21, "entry_serial": 1, "zone": "board", "is_self": False, "cost": 3, "attack": 3, "life": 3, "max_life": 3, "has_ward": True},
                ],
            },
            "plan_graph": _make_rich_plan_graph(),
            "competing_plan_graph": {
                "plan_id": "pB",
                "win_mode": "combat_lethal",
                "dependency_depth": 1,
                "required_turns": 1,
                "required_pp_total": 0,
                "nodes": [
                    {"node_id": 0, "kind": "root", "operator_id": "root", "operator_ast_signature": "ROOT"},
                    {"node_id": 1, "kind": "action_step", "operator_id": "core:attack_leader", "operator_ast_signature": "CORE:AttackLeader", "action_kind": "attack"},
                ],
                "order_edges": [{"from_node_id": 0, "to_node_id": 1, "kind": "must_precede"}],
            },
            "cursor": {"plan_id": "p_rich", "current_node_id": 1, "completed_steps": 0, "replan_count": 0, "aborted": False},
            "legal_set": [
                {"index": 0, "kind": "playcard", "subject_entity_id": 2, "target_entity_id": -1, "material_count": 0, "effective_cost": 2},
                {"index": 1, "kind": "endturn", "subject_entity_id": -1, "target_entity_id": -1, "material_count": 0, "effective_cost": 0},
            ],
            "equiv_action_indices": [0] if equiv_indices is None else equiv_indices,
            "chosen": 0,
            "outcome": 0.75,
            "delta": delta,
            "build_targets": {"feasible_provider_ids": ["card:101:play"], "conflict_reasons": []},
        }
    )


class TestReshadowV8Suite(unittest.TestCase):
    def test_hidden_metadata_isolation_rejects_leakage(self) -> None:
        clean = {"sample_id": "ok", "actor_state": {"own_pp": 3}}
        assert_no_hidden_leakage(clean)

        leaked = {"sample_id": "bad", "nested": {"hidden_opponent_hand_ids": [101, 102]}}
        with self.assertRaises(ValueError):
            assert_no_hidden_leakage(leaked)

    def test_plan_graph_4_counterexamples_and_renumbering_invariance(self) -> None:
        rb = _make_dummy_rule_bank()
        actor_state = _make_sample().actor_state
        base_plan = _make_rich_plan_graph()
        base_n, base_o, base_e = encode_plan_graph(base_plan, rb, actor_state=actor_state)

        # Counterexample 1: guard threshold 1 -> 9
        p1 = copy.deepcopy(base_plan)
        p1["nodes"][1]["guards"][0]["threshold"] = 9
        n1, _, e1 = encode_plan_graph(p1, rb, actor_state=actor_state)
        self.assertFalse(torch.equal(base_n, n1) and torch.equal(base_e, e1), "Guard threshold change must alter plan encoding")

        # Counterexample 2: binding entity 2 -> 5
        p2 = copy.deepcopy(base_plan)
        p2["nodes"][1]["bindings"][0]["entity_id"] = 5
        n2, _, e2 = encode_plan_graph(p2, rb, actor_state=actor_state)
        self.assertFalse(torch.equal(base_n, n2) and torch.equal(base_e, e2), "Binding entity change must alter plan encoding")

        # Counterexample 3: delete order_edges
        p3 = copy.deepcopy(base_plan)
        p3["order_edges"] = []
        n3, _, e3 = encode_plan_graph(p3, rb, actor_state=actor_state)
        self.assertFalse(torch.equal(base_n, n3) and torch.equal(base_e, e3), "Deleting order_edges must alter plan encoding")

        # Counterexample 4: obs_branch threshold 1 -> 9
        p4 = copy.deepcopy(base_plan)
        p4["obs_branches"][0]["condition"]["threshold"] = 9
        n4, _, e4 = encode_plan_graph(p4, rb, actor_state=actor_state)
        self.assertFalse(torch.equal(base_n, n4) and torch.equal(base_e, e4), "ObsBranch threshold change must alter plan encoding")

        # Positive control: synonymous node_id renumbering (0->10, 1->42, 2->99) + shuffled node list
        remap = {0: 10, 1: 42, 2: 99}
        p_renum = copy.deepcopy(base_plan)
        for nd in p_renum["nodes"]:
            nd["node_id"] = remap[nd["node_id"]]
        p_renum["nodes"] = list(reversed(p_renum["nodes"]))
        p_renum["order_edges"] = [
            {**e, "from_node_id": remap[e["from_node_id"]], "to_node_id": remap[e["to_node_id"]]}
            for e in p_renum["order_edges"]
        ]
        for br in p_renum["obs_branches"]:
            br["from_node_id"] = remap[br["from_node_id"]]
            br["to_node_id"] = remap[br["to_node_id"]]
        nr, or_, er = encode_plan_graph(p_renum, rb, actor_state=actor_state)
        self.assertTrue(torch.equal(base_n, nr), "Node renumbering must preserve node_feats")
        self.assertTrue(torch.equal(base_o, or_), "Node renumbering must preserve op_indices")
        self.assertTrue(torch.equal(base_e, er), "Node renumbering must preserve edge_feats")

    def test_invalid_or_fallback_equiv_class_never_defaults_to_index_zero(self) -> None:
        rb = _make_dummy_rule_bank()
        model = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
        s_empty = _make_sample("e0", "r0", equiv_indices=[], used_fallback=True, exec_label_valid=False)
        s_oob = _make_sample("e1", "r1", equiv_indices=[99], used_fallback=False, exec_label_valid=True)

        ds = V8SampleDataset([s_empty, s_oob], rb)
        batch = collate_v8_batch([ds[0], ds[1]])
        self.assertFalse(bool(batch["equiv_mask"].any().item()), "Invalid equiv indices must NEVER set equiv_mask[0]=True")
        self.assertFalse(bool(batch["exec_eligible_mask"].any().item()), "Invalid/fallback samples must not be exec-eligible")

        model.zero_grad(set_to_none=True)
        out = model(
            rule_bank=rb,
            global_vec=batch["global_vec"],
            entity_feats=batch["entity_feats"],
            plan_node_feats=batch["plan_node_feats"],
            plan_op_indices=batch["plan_op_indices"],
            plan_edge_feats=batch["plan_edge_feats"],
            cursor_vec=batch["cursor_vec"],
            legal_action_feats=batch["legal_action_feats"],
            competing_plan_node_feats=batch["competing_plan_node_feats"],
            competing_plan_op_indices=batch["competing_plan_op_indices"],
            competing_plan_edge_feats=batch["competing_plan_edge_feats"],
            entity_pad_mask=batch["entity_pad_mask"],
            plan_pad_mask=batch["plan_pad_mask"],
            competing_plan_pad_mask=batch["competing_plan_pad_mask"],
            legal_pad_mask=batch["legal_pad_mask"],
        )
        losses = compute_v8_losses(out, batch)
        self.assertEqual(float(losses["l_exec"].item()), 0.0)
        losses["loss"].backward()
        for name, p in model.exec_query.named_parameters():
            self.assertTrue(p.grad is None or torch.all(p.grad == 0), f"exec_query.{name} leaked gradient from fallback/empty equiv")

    def test_rule_namespace_and_hash_compatibility_rejects_mismatch(self) -> None:
        rb = _make_dummy_rule_bank(rules_hash="deadbeef12345678")
        good = [_make_sample()]
        verify_rule_compatibility(rb, good, ckpt_meta={"parent_rules_hash": "deadbeef12345678", "rule_namespace": "kernel_v3"})

        bad_ns = [_make_sample(parent_rules_hash="ffffffff00000000", rule_namespace="other_game_v1")]
        with self.assertRaises(ValueError):
            verify_rule_compatibility(rb, bad_ns)

        with self.assertRaises(ValueError):
            verify_rule_compatibility(rb, good, ckpt_meta={"parent_rules_hash": "0000000011111111", "rule_namespace": "kernel_v3"})

    def test_model_size_vram_budget_and_zero_search_cursor(self) -> None:
        rb = _make_dummy_rule_bank()
        model = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
        num_params = sum(p.numel() for p in model.parameters())
        self.assertGreater(num_params, 1_000_000)
        self.assertLess(num_params, 10_000_000)

        s = _make_sample()
        g, ents = encode_actor_state(s.actor_state)
        pn, po, pe = encode_plan_graph(s.plan_graph, rb, actor_state=s.actor_state)
        la = encode_legal_actions(s.legal_set)
        cur = torch.tensor([0.125, 0.0, 0.0, 0.0])

        act_idx, probs, mem = model.zero_search_act(rb, g, ents, pn, po, cur, la, plan_edge_feats=pe)
        self.assertIn(act_idx, (0, 1))
        self.assertAlmostEqual(float(probs.sum().item()), 1.0, places=4)
        self.assertEqual(tuple(mem.shape), (1, 192))
        self.assertEqual(model._cached_rules_hash, rb.rules_hash)

    def test_conditional_practice_never_updates_selector_head(self) -> None:
        rb = _make_dummy_rule_bank()
        model = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
        cond_samples = [
            _make_sample("c0", "r0", evidence_kind="conditional_practice", status="verified", delta=0.8),
            _make_sample("c1", "r1", evidence_kind="conditional_practice", status="verified", delta=-0.6),
        ]
        ds = V8SampleDataset(cond_samples, rb)
        batch = collate_v8_batch([ds[0], ds[1]])

        model.zero_grad(set_to_none=True)
        out = model(
            rule_bank=rb,
            global_vec=batch["global_vec"],
            entity_feats=batch["entity_feats"],
            plan_node_feats=batch["plan_node_feats"],
            plan_op_indices=batch["plan_op_indices"],
            plan_edge_feats=batch["plan_edge_feats"],
            cursor_vec=batch["cursor_vec"],
            legal_action_feats=batch["legal_action_feats"],
            competing_plan_node_feats=batch["competing_plan_node_feats"],
            competing_plan_op_indices=batch["competing_plan_op_indices"],
            competing_plan_edge_feats=batch["competing_plan_edge_feats"],
            entity_pad_mask=batch["entity_pad_mask"],
            plan_pad_mask=batch["plan_pad_mask"],
            competing_plan_pad_mask=batch["competing_plan_pad_mask"],
            legal_pad_mask=batch["legal_pad_mask"],
        )
        losses = compute_v8_losses(out, batch)
        self.assertEqual(float(losses["l_select"].item()), 0.0)
        losses["loss"].backward()

        for name, p in model.selector_head.named_parameters():
            self.assertTrue(p.grad is None or torch.all(p.grad == 0), f"Selector param {name} leaked gradient from conditional_practice!")
        exec_grad_norm = sum(p.grad.abs().sum().item() for p in model.exec_query.parameters() if p.grad is not None)
        self.assertGreater(exec_grad_norm, 0.0)

    def test_unknown_status_produces_zero_loss_and_zero_grad(self) -> None:
        rb = _make_dummy_rule_bank()
        model = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
        unk_samples = [_make_sample("u0", "r0", evidence_kind="natural_paired", status="unknown", delta=0.5)]
        ds = V8SampleDataset(unk_samples, rb)
        batch = collate_v8_batch([ds[0]])
        model.zero_grad(set_to_none=True)
        out = model(
            rule_bank=rb,
            global_vec=batch["global_vec"],
            entity_feats=batch["entity_feats"],
            plan_node_feats=batch["plan_node_feats"],
            plan_op_indices=batch["plan_op_indices"],
            plan_edge_feats=batch["plan_edge_feats"],
            cursor_vec=batch["cursor_vec"],
            legal_action_feats=batch["legal_action_feats"],
            competing_plan_node_feats=batch["competing_plan_node_feats"],
            competing_plan_op_indices=batch["competing_plan_op_indices"],
            competing_plan_edge_feats=batch["competing_plan_edge_feats"],
        )
        losses = compute_v8_losses(out, batch)
        self.assertEqual(float(losses["loss"].item()), 0.0)
        if losses["loss"].requires_grad:
            losses["loss"].backward()
        for name, p in model.named_parameters():
            self.assertTrue(p.grad is None or torch.all(p.grad == 0), f"Param {name} received non-zero grad from unknown sample")

    def test_end_to_end_csharp_selftest_student_probe_and_missing_ckpt_failure(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dll_path = repo_root / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"
        if not dll_path.exists():
            self.skipTest("DeckSearch.dll not built yet.")

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "v8_smoke"
            proc = subprocess.run(
                ["dotnet", str(dll_path), "--v8-self-test", "--out", str(out_dir), "--roots", "6", "--seed", "20261212"],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"C# --v8-self-test failed: {proc.stderr}\n{proc.stdout}")
            self.assertTrue((out_dir / "samples.jsonl").exists())
            self.assertTrue((out_dir / "hidden_meta.jsonl").exists())
            self.assertTrue((out_dir / "rule_index.json").exists())
            self.assertTrue((out_dir / "collection_accounting.json").exists())

            rb = V8RuleBank.from_json(out_dir / "rule_index.json")
            samples = load_v8_samples(out_dir / "samples.jsonl")
            self.assertGreaterEqual(len(samples), 3)

            # Round 3 regression checks on C# self-test raw JSONL samples:
            raw_rows = [json.loads(line) for line in (out_dir / "samples.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
            for row in raw_rows:
                if row.get("evidence_kind") == "conditional_practice" and row.get("exec_label_valid"):
                    plan_id = (row.get("plan_graph") or {}).get("plan_id", "")
                    trace = row.get("exec_trace") or []
                    self.assertTrue(len(trace) > 0, f"Conditional sample {row.get('sample_id')} missing exec_trace")
                    self.assertEqual(
                        trace[0].get("chosen_legal_index"),
                        row.get("chosen"),
                        f"Conditional sample {row.get('sample_id')} step 0 mismatch",
                    )
                    target_steps = [
                        st for st in trace
                        if not st.get("used_fallback", False) and st.get("plan_id") == plan_id
                    ]
                    self.assertGreaterEqual(
                        len(target_steps),
                        1,
                        f"Conditional sample {row.get('sample_id')} did not execute target plan {plan_id}",
                    )
                if row.get("comparison_kind") == "first_divergence" and row.get("delta") is not None and abs(float(row["delta"])) <= 1e-6:
                    self.assertFalse(
                        row.get("exec_label_valid"),
                        f"First-divergence tie sample {row.get('sample_id')} must have exec_label_valid=False",
                    )
                    self.assertEqual(
                        row.get("equiv_action_indices"),
                        [],
                        f"First-divergence tie sample {row.get('sample_id')} must have empty equiv_action_indices",
                    )

            ds = V8SampleDataset(samples, rb)
            loader = DataLoader(ds, batch_size=2, shuffle=False, collate_fn=collate_v8_batch)
            torch.manual_seed(11)
            model_a = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
            opt_a = torch.optim.AdamW(model_a.parameters(), lr=3e-4)
            metrics = train_v8_epoch(model_a, rb, loader, opt_a, torch.device("cpu"))
            self.assertGreater(metrics["loss"], 0.0)
            self.assertTrue(torch.isfinite(torch.tensor(metrics["loss"])))

            ckpt_a = Path(tmp) / "v8_a.pt"
            ckpt_b = Path(tmp) / "v8_b.pt"
            meta_common = {
                "rules_hash": rb.rules_hash,
                "parent_rules_hash": rb.rules_hash,
                "rule_namespace": "kernel_v3",
            }
            save_v8_checkpoint(ckpt_a, model_a, opt_a, meta=meta_common)

            torch.manual_seed(99)
            model_b = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
            opt_b = torch.optim.AdamW(model_b.parameters(), lr=3e-4)
            save_v8_checkpoint(ckpt_b, model_b, opt_b, meta=meta_common)

            reloaded, meta = load_v8_checkpoint(ckpt_a, device="cpu")
            self.assertEqual(meta["rules_hash"], rb.rules_hash)
            self.assertEqual(reloaded.cfg.d_model, 192)

            # Student-in-the-loop probe: ckpt_a vs ckpt_b must produce different logits on same observable state
            probe = subprocess.run(
                [
                    "dotnet",
                    str(dll_path),
                    "--v8-probe-student",
                    str(ckpt_a),
                    str(ckpt_b),
                    "--rule-bank",
                    str(out_dir / "rule_index.json"),
                ],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(probe.returncode, 0, f"Student probe failed: {probe.stderr}\n{probe.stdout}")
            probe_json = json.loads(probe.stdout)
            self.assertTrue(probe_json["logits_differ"])
            self.assertGreater(probe_json["max_logit_diff"], 1e-6)
            self.assertTrue(probe_json["missing_source_rejected"])
            self.assertTrue(probe_json["neural_aa_zero_delta"])
            self.assertTrue(probe_json["neural_order_swap_exact"])

            # Missing checkpoint must fail loudly (non-zero exit), never silently fall back
            missing_proc = subprocess.run(
                [
                    "dotnet",
                    str(dll_path),
                    "--v8-collect-paired",
                    str(Path(tmp) / "bad_run"),
                    "--roots",
                    "1",
                    "--student-ckpt",
                    str(Path(tmp) / "does_not_exist.pt"),
                ],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(missing_proc.returncode, 0, "Missing --student-ckpt must fail loudly!")

    def test_holdout_split_isolation_and_overlap_rejection(self) -> None:
        rb = _make_dummy_rule_bank()
        s_tr = _make_sample("tr0", "r_tr")
        s_tr.parent_game = "g_tr"
        s_tr.split = "train"
        s_val = _make_sample("va0", "r_va")
        s_val.parent_game = "g_va"
        s_val.split = "val"
        s_bt = _make_sample("bt0", "r_bt")
        s_bt.parent_game = "g_bt"
        s_bt.split = "blind_test"

        tr, va, bt = split_and_verify_no_leakage([s_tr, s_val, s_bt])
        self.assertEqual(len(tr), 1)
        self.assertEqual(len(va), 1)
        self.assertEqual(len(bt), 1)

        # V8SampleDataset with allowed_splits=("train",) must strictly reject val/blind_test samples.
        V8SampleDataset(tr, rb, allowed_splits=("train",))
        with self.assertRaises(ValueError):
            V8SampleDataset([s_tr, s_val], rb, allowed_splits=("train",))
        with self.assertRaises(ValueError):
            V8SampleDataset([s_bt], rb, allowed_splits=("train",))

        # Root/parent_game overlap across splits must raise ValueError.
        s_leak = _make_sample("lk0", "r_tr")
        s_leak.parent_game = "g_other"
        s_leak.split = "val"
        with self.assertRaises(ValueError):
            split_and_verify_no_leakage([s_tr, s_leak])

        s_gleak = _make_sample("glk0", "r_other")
        s_gleak.parent_game = "g_tr"
        s_gleak.split = "blind_test"
        with self.assertRaises(ValueError):
            split_and_verify_no_leakage([s_tr, s_gleak])

    def test_serve_v8_clone_drop_session_zero_memory_drift(self) -> None:
        rb = _make_dummy_rule_bank()
        s = _make_sample()
        with tempfile.TemporaryDirectory() as tmp:
            rb_path = Path(tmp) / "rb.json"
            rb_path.write_text(
                json.dumps(
                    {
                        "rules_hash": rb.rules_hash,
                        "operators": [
                            {
                                "op_id": "core:attack_leader",
                                "is_core_action": True,
                                "base_cost": 0,
                                "static_numeric_magnitude": 2,
                                "action_kind": "attack",
                                "write_channels": ["enemy_leader_damage"],
                                "reads": [{"kind": "zone", "key": "board_ready_follower"}],
                                "writes": [{"kind": "leader_life", "key": "enemy_life_delta"}],
                                "consumes": [],
                            },
                            {
                                "op_id": "card:101:play",
                                "is_core_action": False,
                                "base_cost": 2,
                                "base_attack": 2,
                                "base_life": 2,
                                "static_numeric_magnitude": 4,
                                "is_loopable": True,
                                "has_scaling_expr": True,
                                "action_kind": "playcard",
                                "write_channels": ["enemy_leader_damage", "storm_or_rush_attack"],
                                "reads": [{"kind": "counter", "key": "combo"}],
                                "writes": [{"kind": "zone", "key": "board_ready_follower"}],
                                "consumes": [{"kind": "counter", "key": "pp"}],
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            ckpt_path = Path(tmp) / "m.pt"
            torch.manual_seed(7)
            model = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
            opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
            save_v8_checkpoint(
                ckpt_path,
                model,
                opt,
                meta={"rules_hash": rb.rules_hash, "parent_rules_hash": rb.rules_hash, "rule_namespace": "kernel_v3"},
            )
            repo_root = Path(__file__).resolve().parents[3]
            proc = subprocess.Popen(
                [
                    "python",
                    "-m",
                    "tools.reshadow_v8.serve_v8",
                    "--ckpt",
                    str(ckpt_path),
                    "--rule-bank",
                    str(rb_path),
                    "--device",
                    "cpu",
                ],
                cwd=str(repo_root),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                ready = json.loads(proc.stdout.readline())
                self.assertEqual(ready["status"], "ready")

                def rpc(payload: dict) -> dict:
                    proc.stdin.write(json.dumps(payload) + "\n")
                    proc.stdin.flush()
                    return json.loads(proc.stdout.readline())

                # Advance root session once, then clone to armA and armB.
                rpc({"cmd": "act", "session_id": "root0", "reset_memory": True, "actor_state": s.actor_state, "legal_set": s.legal_set})
                self.assertTrue(rpc({"cmd": "clone_session", "src_session_id": "root0", "dst_session_id": "armA"}).get("ok"))
                self.assertTrue(rpc({"cmd": "clone_session", "src_session_id": "root0", "dst_session_id": "armB"}).get("ok"))

                # Step armA twice (advancing its GRU state), then step armB once.
                rA1 = rpc({"cmd": "act", "session_id": "armA", "reset_memory": False, "actor_state": s.actor_state, "legal_set": s.legal_set})
                rpc({"cmd": "act", "session_id": "armA", "reset_memory": False, "actor_state": s.actor_state, "legal_set": s.legal_set})
                rB1 = rpc({"cmd": "act", "session_id": "armB", "reset_memory": False, "actor_state": s.actor_state, "legal_set": s.legal_set})

                max_drift = max(abs(a - b) for a, b in zip(rA1["logits"], rB1["logits"]))
                self.assertEqual(max_drift, 0.0, f"Cross-branch memory drift must be exact 0.0, got {max_drift}")

                # Missing source with require_src=True must fail loudly.
                miss = rpc({"cmd": "clone_session", "src_session_id": "nonexistent_src", "dst_session_id": "armFail", "require_src": True})
                self.assertFalse(miss.get("ok"))
                self.assertFalse(miss.get("cloned"))
                self.assertIn("missing_source_session", miss.get("error", ""))

                # Drop sessions cleanly.
                self.assertTrue(rpc({"cmd": "drop_session", "session_id": "armA"}).get("ok"))
                self.assertTrue(rpc({"cmd": "drop_session", "session_id": "armB"}).get("ok"))
                self.assertTrue(rpc({"cmd": "drop_session", "session_id": "root0"}).get("ok"))
            finally:
                proc.stdin.close()
                proc.terminate()
                proc.wait(timeout=5)

    def test_different_action_student_probe_positive_control(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dll_path = repo_root / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"
        if not dll_path.exists():
            self.skipTest("DeckSearch.dll not built yet.")

        with tempfile.TemporaryDirectory() as tmp:
            rb_path = Path(tmp) / "rule_index.json"
            comp = subprocess.run(
                ["dotnet", str(dll_path), "--v8-compile-rules", str(rb_path)],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(comp.returncode, 0, comp.stderr)
            rb = V8RuleBank.from_json(rb_path)
            meta = {"rules_hash": rb.rules_hash, "parent_rules_hash": rb.rules_hash, "rule_namespace": "kernel_v3"}

            # Construct two checkpoints with opposite exec_query weights so argmax action strictly differs!
            torch.manual_seed(101)
            m_pos = ReshadowV8Model(V8ModelConfig(d_model=192, n_heads=6))
            m_neg = copy.deepcopy(m_pos)
            with torch.no_grad():
                for p in m_neg.exec_query.parameters():
                    p.mul_(-1.0)
            ckpt_pos = Path(tmp) / "pos.pt"
            ckpt_neg = Path(tmp) / "neg.pt"
            save_v8_checkpoint(ckpt_pos, m_pos, torch.optim.AdamW(m_pos.parameters(), lr=1e-4), meta=meta)
            save_v8_checkpoint(ckpt_neg, m_neg, torch.optim.AdamW(m_neg.parameters(), lr=1e-4), meta=meta)

            probe = subprocess.run(
                ["dotnet", str(dll_path), "--v8-probe-student", str(ckpt_pos), str(ckpt_neg), "--rule-bank", str(rb_path)],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(probe.returncode, 0, f"Positive-control student probe failed: {probe.stderr}\n{probe.stdout}")
            data = json.loads(probe.stdout)
            self.assertTrue(data["logits_differ"])
            self.assertTrue(data["actions_differ"], f"Expected different argmax actions, got {data}")
            self.assertTrue(data["session_isolation_exact_zero"], f"Expected exact 0 session drift, got {data}")
            self.assertTrue(data["missing_source_rejected"], f"Expected missing_source_rejected=True, got {data}")
            self.assertTrue(data["neural_aa_zero_delta"], f"Expected neural_aa_zero_delta=True, got {data}")
            self.assertTrue(data["neural_order_swap_exact"], f"Expected neural_order_swap_exact=True, got {data}")


if __name__ == "__main__":
    unittest.main()
