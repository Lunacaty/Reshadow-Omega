"""Targeted regression tests for the V9 3-layer red-team audit fixes."""
from __future__ import annotations

import json
import tempfile
import os
from types import SimpleNamespace
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.reshadow_v9.model import RMSNorm, ReshadowV9Model, V9ModelConfig
from tools.reshadow_v9.paired_evidence import VISIBLE_MAGIC, WaveEvidence
from tools.reshadow_v9.schema import V9Batch, V9FeatureSpec, V9RuleGraphData
from tools.reshadow_v9.wave_client import run_v9_wave


def _make_sample(spec: V9FeatureSpec, n_ent: int, n_ev: int, n_act: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    ev = rng.uniform(-0.2, 0.2, size=(n_ev, spec.event_dim)).astype(np.float32)
    ev[:, :16] = 0.0
    for t in range(n_ev):
        ev[t, t % 10] = 1.0
    ev[:, 18] = np.clip((np.arange(n_ev) % max(1, n_ent) + 1) / 32.0, 0.0, 1.0)
    ev[:, 19] = np.clip(((np.arange(n_ev) + 1) % max(1, n_ent) + 1) / 32.0, 0.0, 1.0)
    return dict(
        global_vec=rng.normal(0.0, 0.5, size=(spec.global_dim,)).astype(np.float32),
        entity=rng.normal(0.0, 0.5, size=(n_ent, spec.entity_dim)).astype(np.float32),
        entity_rule=rng.integers(0, 16, size=(n_ent,), dtype=np.int64),
        event=ev,
        event_subject_rule=rng.integers(-1, 16, size=(n_ev,), dtype=np.int64),
        event_target_rule=rng.integers(-1, 16, size=(n_ev,), dtype=np.int64),
        legal=rng.normal(0.0, 0.5, size=(n_act, spec.legal_dim)).astype(np.float32),
        subject=rng.integers(-1, n_ent, size=(n_act,), dtype=np.int64),
        target=rng.integers(-1, n_ent, size=(n_act,), dtype=np.int64),
        action_rule=rng.integers(0, 16, size=(n_act,), dtype=np.int64),
        product_rule=rng.integers(-1, 16, size=(n_act,), dtype=np.int64),
    )


def _collate(samples: list[dict], spec: V9FeatureSpec) -> V9Batch:
    B = len(samples)
    e_max = max(s["entity"].shape[0] for s in samples)
    t_max = max(s["event"].shape[0] for s in samples)
    a_max = max(s["legal"].shape[0] for s in samples)

    g = np.stack([s["global_vec"] for s in samples], axis=0)
    ent = np.zeros((B, e_max, spec.entity_dim), dtype=np.float32)
    ent_v = np.zeros((B, e_max), dtype=bool)
    ent_r = np.full((B, e_max), -1, dtype=np.int64)
    ev = np.zeros((B, t_max, spec.event_dim), dtype=np.float32)
    ev_v = np.zeros((B, t_max), dtype=bool)
    ev_sr = np.full((B, t_max), -1, dtype=np.int64)
    ev_tr = np.full((B, t_max), -1, dtype=np.int64)
    leg = np.zeros((B, a_max, spec.legal_dim), dtype=np.float32)
    leg_v = np.zeros((B, a_max), dtype=bool)
    subj = np.full((B, a_max), -1, dtype=np.int64)
    targ = np.full((B, a_max), -1, dtype=np.int64)
    ar = np.full((B, a_max), -1, dtype=np.int64)
    pr = np.full((B, a_max), -1, dtype=np.int64)

    for i, s in enumerate(samples):
        ne, nt, na = s["entity"].shape[0], s["event"].shape[0], s["legal"].shape[0]
        ent[i, :ne] = s["entity"]
        ent_v[i, :ne] = True
        ent_r[i, :ne] = s["entity_rule"]
        ev[i, :nt] = s["event"]
        ev_v[i, :nt] = True
        ev_sr[i, :nt] = s["event_subject_rule"]
        ev_tr[i, :nt] = s["event_target_rule"]
        leg[i, :na] = s["legal"]
        leg_v[i, :na] = True
        subj[i, :na] = s["subject"]
        targ[i, :na] = s["target"]
        ar[i, :na] = s["action_rule"]
        pr[i, :na] = s["product_rule"]

    return V9Batch(
        global_vec=torch.from_numpy(g),
        entity=torch.from_numpy(ent),
        entity_valid=torch.from_numpy(ent_v),
        entity_rule=torch.from_numpy(ent_r),
        event=torch.from_numpy(ev),
        event_valid=torch.from_numpy(ev_v),
        event_subject_rule=torch.from_numpy(ev_sr),
        event_target_rule=torch.from_numpy(ev_tr),
        legal=torch.from_numpy(leg),
        legal_valid=torch.from_numpy(leg_v),
        subject=torch.from_numpy(subj),
        target=torch.from_numpy(targ),
        action_rule=torch.from_numpy(ar),
        product_rule=torch.from_numpy(pr),
        material_ptr=torch.zeros(B * a_max + 1, dtype=torch.long),
        material_idx=torch.zeros(0, dtype=torch.long),
    )


def test_batch_invariance_ragged_events() -> None:
    """P0-A1 + P0-A2 + P1-A1: 10-event sample alone vs batched with 160-event sample must match."""
    torch.manual_seed(42)
    spec = V9FeatureSpec()
    rg = V9RuleGraphData.make_minimal_toy(num_rules=16, spec=spec)
    cfg = V9ModelConfig(rule_dim=64, state_dim=64, state_heads=4, state_layers=2)
    model = ReshadowV9Model(cfg=cfg, spec=spec)
    model.eval()

    s_short = _make_sample(spec, n_ent=8, n_ev=10, n_act=7, seed=101)
    s_long = _make_sample(spec, n_ent=14, n_ev=160, n_act=19, seed=202)

    b_solo = _collate([s_short], spec)
    b_pair = _collate([s_short, s_long], spec)

    with torch.no_grad():
        out_solo = model(rg, b_solo)
        out_pair = model(rg, b_pair)

    diff_logits = (out_solo["logits"][0, :7] - out_pair["logits"][0, :7]).abs().max().item()
    diff_wdl = (out_solo["wdl"][0] - out_pair["wdl"][0]).abs().max().item()
    diff_ev = (out_solo["event_pred"][0] - out_pair["event_pred"][0]).abs().max().item()
    assert diff_logits < 1e-4, f"Ragged-batch logits diverged: {diff_logits}"
    assert diff_wdl < 1e-4, f"Ragged-batch WDL diverged: {diff_wdl}"
    assert diff_ev < 1e-4, f"Ragged-batch event_pred diverged: {diff_ev}"
    assert int(out_solo["logits"][0, :7].argmax()) == int(out_pair["logits"][0, :7].argmax())
    print(f"[RegTest 1] Ragged-event batch invariance (10 vs 160): PASS | diff_logits={diff_logits:.2e}, diff_wdl={diff_wdl:.2e}")


def test_event_tref_opcode_gating() -> None:
    """P0-A3: ev[19] on opcode >= 10 (visible change / binding) must NOT alias entity_history target ref."""
    spec = V9FeatureSpec()

    _compute_links = ReshadowV9Model.entity_history_links

    s1 = _make_sample(spec, n_ent=6, n_ev=4, n_act=5, seed=303)
    s1["entity"][:, 15] = np.arange(1, 7, dtype=np.float32) / 32.0
    s1["event"][:, :16] = 0.0
    s1["event"][:, 11] = 1.0  # opcode 11 (NOT in 0..9!)
    s1["event"][:, 18] = 0.0
    s1["event"][:, 19] = 1.0 / 32.0
    links_non_action = _compute_links(_collate([s1], spec))
    assert not links_non_action.any(), "Non-action opcode 11 falsely matched entity_history via ev[19]!"

    s2 = _make_sample(spec, n_ent=6, n_ev=4, n_act=5, seed=303)
    s2["entity"][:, 15] = np.arange(1, 7, dtype=np.float32) / 32.0
    s2["event"][:, :16] = 0.0
    s2["event"][:, 1] = 1.0  # opcode 1 = Attack (in 0..9!)
    s2["event"][:, 18] = 0.0
    s2["event"][:, 19] = 1.0 / 32.0
    links_action = _compute_links(_collate([s2], spec))
    assert links_action[0, 0].all(), "Action opcode 1 should match entity 0 via ev[19]!"
    assert not links_action[0, 1:].any(), "Other entities should not match!"
    print("[RegTest 2] Entity-history opcode 0..9 tref gating: PASS")


def test_rmsnorm_bf16_precision_and_dtype() -> None:
    """P1-A2: RMSNorm computes variance in fp32 and returns input dtype (bf16)."""
    norm = RMSNorm(64)
    x_fp32 = torch.randn(4, 16, 64, dtype=torch.float32) * 50.0
    x_bf16 = x_fp32.to(torch.bfloat16)
    y_fp32 = norm(x_fp32)
    y_bf16 = norm(x_bf16)
    assert y_bf16.dtype == torch.bfloat16, f"Expected bfloat16 output, got {y_bf16.dtype}"
    assert torch.isfinite(y_bf16).all(), "RMSNorm produced non-finite bf16 values!"
    rel_err = (y_bf16.float() - y_fp32).abs().max().item()
    assert rel_err < 0.05, f"bf16 RMSNorm drifted too far from fp32: {rel_err}"
    print(f"[RegTest 3] RMSNorm fp32-variance + bf16 dtype preservation: PASS | max_err={rel_err:.4f}")


def test_paired_evidence_magic_and_hist_cleanup() -> None:
    """P1: VISIBLE_MAGIC is V9VIS007 and paired WaveEvidence does not leak hist after k transitions."""
    assert VISIBLE_MAGIC[:8] == b"V9VIS007", f"Unexpected magic: {VISIBLE_MAGIC[:8]}"
    with tempfile.TemporaryDirectory(prefix="v9-evidence-") as tmp:
        ev_dir = Path(tmp)
        we = WaveEvidence(ev_dir, mode="four_cell", paired=True)
        dummy_obs = (
            np.zeros(V9FeatureSpec().global_dim, dtype=np.float32),
            np.zeros((2, V9FeatureSpec().entity_dim), dtype=np.float32),
            np.zeros(2, dtype=np.int32),
            np.zeros((1, 32), dtype=np.float32),
            np.zeros(1, dtype=np.int32),
            np.zeros(1, dtype=np.int32),
            np.zeros((2, 36), dtype=np.float32),
            np.zeros(2, dtype=np.int32),
            np.zeros(2, dtype=np.int32),
            np.zeros(2, dtype=np.int32),
            np.zeros(2, dtype=np.int32),
            np.zeros(3, dtype=np.int32),
            np.zeros(0, dtype=np.int32),
        )
        for step in range(5):
            we.observe(pid=0, role=9, lid=1, previous=0, step=step, k=2, fork=False, b=0, guide=-1, a=0, data=dummy_obs)
        assert (0, 9) not in we.hist, "WaveEvidence leaked hist entry after reaching k transitions!"
        assert "normal" in we.evidence[0], "Expected recorded normal hash at step k=2!"
        we.close()
    print("[RegTest 4] V9VIS007 magic & WaveEvidence hist cleanup: PASS")


def test_wave_server_engine_cap_no_survivorship_bias() -> None:
    """Layer C: When engine_cap truncates a wave, isolated_arms.json must ONLY contain parent < complete_prefix."""
    dll = Path(os.environ.get("V9_TEST_DLL", ROOT / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"))
    assert dll.exists(), f"Missing {dll}"
    with tempfile.TemporaryDirectory(prefix="v9-cap-") as tmp:
        out_dir = Path(tmp)
        torch.manual_seed(99)
        cfg = V9ModelConfig(rule_dim=64, state_dim=64, state_heads=4, state_layers=2)
        model = ReshadowV9Model(cfg=cfg, spec=V9FeatureSpec())
        run_v9_wave(
            decksearch_cmd=["dotnet", str(dll)],
            out_dir=out_dir,
            student_model=model,
            device="cpu",
            mode="handoff",
            split="train",
            seed=20261214,
            count=8,
            lanes=8,
            workers=2,
            solver_budget=40,
            step_limit=120,
            k_schedule="1,2",
            engine_cap=120,
        )
        acc = json.loads((out_dir / "wave_accounting.json").read_text(encoding="utf-8"))
        arms = json.loads((out_dir / "isolated_arms.json").read_text(encoding="utf-8"))
        cp = acc["complete_prefix"]
        assert arms["accepted_parent_prefix"] == cp
        for row in arms["rows"]:
            assert row["parent"] < cp, f"Survivorship bias leak: row parent={row['parent']} >= complete_prefix={cp}!"
        print(f"[RegTest 5] EngineCap survivorship-bias immunity: PASS | complete_prefix={cp}, rows={len(arms['rows'])}")


def test_s0_checkpoint_identity_and_padding() -> None:
    """No optimizer steps; inject a stale moment and ensure the saved instance is the reset one."""
    from tools.reshadow_v9.r127_bootstrap import _imitation_batches, _imitation_optimizer
    fake = torch.nn.Linear(2, 1)
    opt = torch.optim.AdamW(fake.parameters(), lr=1e-2)
    opt.state[fake.weight]["step"] = torch.tensor(4.)
    active = _imitation_optimizer(fake, opt, 2e-4)
    assert active is opt and not opt.state and opt.param_groups[0]["lr"] == 2e-4
    active.state[fake.weight]["step"] = torch.tensor(1.)
    assert next(iter(opt.state_dict()["state"].values()))["step"].item() == 1
    rows = [SimpleNamespace(legal=np.empty((n, 0))) for n in ([2296] * 18 + [3] * 15)]
    groups = _imitation_batches(rows, 32, 16384)
    assert [s for g in groups for s in g] == rows
    assert all(len(g)*max(len(s.legal) for s in g) <= 16384 for g in groups)
    print("[RegTest 6] Matched S0 optimizer / 2296-action padding budget: PASS")


if __name__ == "__main__":
    test_batch_invariance_ragged_events()
    test_event_tref_opcode_gating()
    test_rmsnorm_bf16_precision_and_dtype()
    test_paired_evidence_magic_and_hist_cleanup()
    test_wave_server_engine_cap_no_survivorship_bias()
    test_s0_checkpoint_identity_and_padding()
    print("[RedTeamRegressions] ALL 6/6 PASSED.")
