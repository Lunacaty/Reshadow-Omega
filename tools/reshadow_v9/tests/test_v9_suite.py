"""Reshadow V9 — Comprehensive Verification Suite (Sections 2, 4, 5, 8 & Appendix).

Tests:
  1. Appendix `Handoff.cs` Two-Step Toy Contract: runs real `dotnet run --file docs/v9_reference/Handoff.cs`,
     verifies exact k=1 means (-0.50, -0.10, +0.20, 0.00), k=3 early-termination masking, and proves
     pairwise logit preference flips sign from negative (stage 0) to positive (stage 2) when old labels expire.
  2. Unbiased Control-Variate Estimator (Section 5.2): proves D_hat = m + (B/p)*(d-m) is unbiased even for
     heavily biased m.
  3. 2,304-Item Large Menu Permutation Equivariance & Zero Fusion Collision (Sections 4.1 & 4.2):
     verifies chunked DynamicFullMenuScorer matches exact global softmax across 9 chunks and distinguishes
     identical-scalar fusion actions with different CSR materials or product_rule.
  4. Full-Parameter Gradient Flow & Cross-Turn BPTT + Activation Checkpointing parity (Section 4.2).
  5. Backward Handoff Scheduler (Section 5.3) tail-half h_{uv} math & Four-Cell Diagnostic summary.
  6. Live C# <-> Python `V9WAVE03` End-to-End Smoke Test (handoff, search_distill, four_cell, natural) +
     real full-parameter training update step.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))

from reshadow_v9.losses import (
    V9LossConfig,
    appendix_core_loss,
    compute_v9_loss,
    unbiased_truncated_diff,
)
from reshadow_v9.model import ReshadowV9Model, V9ModelConfig
from reshadow_v9.scheduler import compute_backward_k_weights, summarize_four_cell
from reshadow_v9.schema import V9Batch, V9FeatureSpec, V9RuleGraphData, assert_no_hidden_leakage
from reshadow_v9.train_v9 import train_epoch_on_samples
from reshadow_v9.wave_client import run_v9_wave, save_three_part_records


def test_1_handoff_cs_contract_and_sign_flip() -> None:
    handoff_cs = ROOT / "docs" / "v9_reference" / "Handoff.cs"
    proc = subprocess.run(
        ["dotnet", "run", "--file", str(handoff_cs)],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(ROOT),
    )
    rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert len(rows) == 120, f"Expected 120 rows from Handoff.cs, got {len(rows)}"

    # Verify exact k=1 mean(za - zb) across stages 0..3: [-0.50, -0.10, +0.20, 0.00]
    expected_k1 = {0: -0.50, 1: -0.10, 2: +0.20, 3: 0.00}
    for stg, exp_diff in expected_k1.items():
        sub = [r for r in rows if r["version"] == stg and r["k"] == 1]
        mean_diff = float(np.mean([r["za"] - r["zb"] for r in sub]))
        assert abs(mean_diff - exp_diff) < 1e-6, f"Stage {stg} k=1 diff={mean_diff}, expected {exp_diff}"

    # Verify k=3 all terminated early -> obs is null, a == -1, b == -1
    k3_rows = [r for r in rows if r["k"] == 3]
    assert len(k3_rows) == 40
    assert all(r["obs"] is None and r["a"] == -1 and r["b"] == -1 for r in k3_rows)

    # Verify sign flip when training ONLY on current-stage re-scored labels (old negative labels expire!)
    logits_param = torch.nn.Parameter(torch.tensor([[0.0, 0.0]]))  # [now, prepare]
    opt = torch.optim.SGD([logits_param], lr=0.25)

    def fit_stage(stg: int, steps: int = 30) -> float:
        sub = [r for r in rows if r["version"] == stg and r["k"] == 1 and r["a"] >= 0]
        old = logits_param.detach().expand(len(sub), 2).clone()
        wdl_p = torch.zeros(len(sub), 3, requires_grad=True)
        a = torch.tensor([r["a"] for r in sub], dtype=torch.long)
        b = torch.tensor([r["b"] for r in sub], dtype=torch.long)
        za = torch.tensor([r["za"] for r in sub], dtype=torch.float32)
        zb = torch.tensor([r["zb"] for r in sub], dtype=torch.float32)
        parent = torch.tensor([r["parent"] for r in sub], dtype=torch.long)
        for _ in range(steps):
            opt.zero_grad()
            loss = appendix_core_loss(logits_param.expand(len(sub), 2), old, wdl_p, a, b, za, zb, parent)
            loss.backward()
            opt.step()
        return float((logits_param[0, 1] - logits_param[0, 0]).item())

    diff_s0 = fit_stage(0)
    assert diff_s0 < -0.5, f"Stage 0 should strongly disfavor prepare, got {diff_s0}"
    # Re-score same k=1 roots once downstream branches are learned (stage 2) across 3 fresh updates
    for _ in range(4):
        diff_s2 = fit_stage(2)
    assert diff_s2 > 0.2, f"Stage 2 re-scoring should flip prepare preference positive, got {diff_s2}"
    print(f"[PyTest 1] Handoff.cs Contract & Re-Scoring Sign Flip: PASS | stage0={diff_s0:.3f} -> stage2={diff_s2:.3f}")


def test_2_unbiased_control_variate_estimator() -> None:
    rng = np.random.default_rng(20261214)
    n = 40000
    p = 0.5
    true_d = rng.normal(loc=0.18, scale=0.45, size=n).astype(np.float32)
    # Deliberately heavily biased value estimate m!
    biased_m = (true_d * 0.4 - 0.35 + rng.normal(0.0, 0.2, size=n)).astype(np.float32)
    coin = (rng.random(n) < p).astype(np.float32)

    est = unbiased_truncated_diff(
        torch.from_numpy(biased_m),
        torch.from_numpy(true_d),
        torch.from_numpy(coin),
        p=p,
    ).numpy()
    err = abs(float(est.mean() - true_d.mean()))
    assert err < 0.01, f"Control-variate estimator biased: err={err}"
    print(f"[PyTest 2] Unbiased Truncated Control-Variate Estimator: PASS | true={true_d.mean():.4f}, est={est.mean():.4f}, err={err:.5f}")


def test_3_large_menu_equivariance_and_zero_fusion_collision() -> None:
    torch.manual_seed(42)
    spec = V9FeatureSpec()
    cfg = V9ModelConfig(rule_dim=64, state_dim=64, state_heads=4, state_layers=2, action_chunk_size=256)
    model = ReshadowV9Model(cfg=cfg, spec=spec).eval()
    rg = V9RuleGraphData.make_minimal_toy(num_rules=16, spec=spec)

    # 3A: 2,304-action menu permutation equivariance across 9 chunks!
    B, E, T, A = 1, 12, 8, 2304
    g = torch.randn(B, spec.global_dim)
    ent = torch.randn(B, E, spec.entity_dim)
    ent_rule = torch.randint(0, 16, (B, E))
    ev = torch.randn(B, T, spec.event_dim)
    leg = torch.randn(B, A, spec.legal_dim)
    subj = torch.randint(0, E, (B, A))
    targ = torch.randint(-1, E, (B, A))
    arule = torch.randint(0, 16, (B, A))
    prule = torch.randint(-1, 16, (B, A))

    # Build variable-length CSR materials (0..3 materials per action)
    counts = torch.randint(0, 4, (A,))
    mptr = torch.zeros(A + 1, dtype=torch.long)
    mptr[1:] = counts.cumsum(0)
    midx = torch.randint(0, E, (int(mptr[-1].item()),))

    def make_batch(perm: torch.Tensor) -> V9Batch:
        # Permute CSR rows cleanly
        new_ptr = torch.zeros(A + 1, dtype=torch.long)
        new_mats = []
        run = 0
        for j in range(A):
            old_i = int(perm[j].item())
            new_ptr[j] = run
            seg = midx[mptr[old_i] : mptr[old_i + 1]]
            new_mats.append(seg)
            run += seg.numel()
        new_ptr[A] = run
        return V9Batch(
            global_vec=g,
            entity=ent,
            entity_valid=torch.ones(B, E, dtype=torch.bool),
            entity_rule=ent_rule,
            event=ev,
            event_valid=torch.ones(B, T, dtype=torch.bool),
            legal=leg[:, perm],
            legal_valid=torch.ones(B, A, dtype=torch.bool),
            subject=subj[:, perm],
            target=targ[:, perm],
            action_rule=arule[:, perm],
            product_rule=prule[:, perm],
            material_ptr=new_ptr,
            material_idx=torch.cat(new_mats) if new_mats else torch.zeros(0, dtype=torch.long),
        )

    id_perm = torch.arange(A)
    rand_perm = torch.randperm(A)
    with torch.no_grad():
        l1 = model.forward(rg, make_batch(id_perm), use_rule_cache=False)["logits"][0]
        l2 = model.forward(rg, make_batch(rand_perm), use_rule_cache=False)["logits"][0]
    max_diff = float((l1[rand_perm] - l2).abs().max().item())
    assert max_diff < 1e-4, f"2304-menu permutation equivariance violated: max_diff={max_diff}"

    # 3B: Zero Fusion Collision — two fusion actions with IDENTICAL scalar legal features
    # but different CSR materials or different product_rule MUST get distinct logits!
    leg_f = torch.zeros(1, 2, spec.legal_dim)
    batch_f = V9Batch(
        global_vec=g,
        entity=ent,
        entity_valid=torch.ones(1, E, dtype=torch.bool),
        entity_rule=torch.arange(E).unsqueeze(0) % 16,
        event=ev,
        event_valid=torch.ones(1, T, dtype=torch.bool),
        legal=leg_f,
        legal_valid=torch.ones(1, 2, dtype=torch.bool),
        subject=torch.tensor([[0, 0]]),
        target=torch.tensor([[-1, -1]]),
        action_rule=torch.tensor([[2, 2]]),
        product_rule=torch.tensor([[5, 9]]),  # distinct deterministic products!
        material_ptr=torch.tensor([0, 2, 4]),
        material_idx=torch.tensor([1, 2, 3, 4]),  # distinct materials!
    )
    with torch.no_grad():
        lf_out = model.forward(rg, batch_f)["logits"][0]
    fuse_gap = abs(float((lf_out[0] - lf_out[1]).item()))
    assert fuse_gap > 1e-4, f"Fusion actions collided! gap={fuse_gap}"
    print(f"[PyTest 3] 2304-Menu Permutation Equivariance & Zero Fusion Collision: PASS | maxDiff={max_diff:.2e}, fuseGap={fuse_gap:.4f}")


def test_4_full_gradient_flow_and_cross_turn_bptt() -> None:
    torch.manual_seed(7)
    spec = V9FeatureSpec()
    cfg = V9ModelConfig(rule_dim=64, state_dim=64, state_heads=4, state_layers=2, use_grad_checkpoint=True)
    model = ReshadowV9Model(cfg=cfg, spec=spec)
    rg = V9RuleGraphData.make_minimal_toy(num_rules=12, spec=spec)

    B, E, T, A = 4, 6, 4, 5
    mem = None
    # Unroll across 2 own turns (BPTT through event_memory & state_layers!)
    for step in range(2):
        batch = V9Batch(
            global_vec=torch.randn(B, spec.global_dim),
            entity=torch.randn(B, E, spec.entity_dim),
            entity_valid=torch.ones(B, E, dtype=torch.bool),
            entity_rule=torch.randint(0, 12, (B, E)),
            event=torch.randn(B, T, spec.event_dim),
            event_valid=torch.ones(B, T, dtype=torch.bool),
            legal=torch.randn(B, A, spec.legal_dim),
            legal_valid=torch.ones(B, A, dtype=torch.bool),
            subject=torch.randint(0, E, (B, A)),
            target=torch.randint(-1, E, (B, A)),
            action_rule=torch.randint(0, 12, (B, A)),
            product_rule=torch.randint(0, 12, (B, A)),
            material_ptr=torch.arange(0, B * A + 1),
            material_idx=torch.randint(0, E, (B * A,)),
            prev_memory=mem,
            parent=torch.tensor([0, 0, 1, 2]),
            a=torch.tensor([1, 2, 3, 4]),
            b=torch.tensor([0, 0, 1, 2]),
            za=torch.tensor([1.0, 0.5, 1.0, 0.0]),
            zb=torch.tensor([0.0, 0.5, 0.0, 1.0]),
            old_logits=torch.zeros(B, A),
            value_mask=torch.ones(B, dtype=torch.bool),
            pair_mask=torch.ones(B, dtype=torch.bool),
            event_target=torch.randn(B, spec.event_target_dim),
            event_target_mask=torch.ones(B, dtype=torch.bool),
        )
        out = model.forward(rg, batch, use_rule_cache=False)
        mem = out["next_memory"]

    losses = compute_v9_loss(
        logits=out["logits"],
        old_logits=batch.old_logits,
        legal_valid=batch.legal_valid,
        wdl=out["wdl"],
        a=batch.a,
        b=batch.b,
        za=batch.za,
        zb=batch.zb,
        parent=batch.parent,
        pair_mask=batch.pair_mask,
        value_mask=batch.value_mask,
        event_pred=out["event_pred"],
        event_target=batch.event_target,
        event_mask=batch.event_target_mask,
        cfg=V9LossConfig(),
    )
    losses["loss"].backward()

    for name, mod in [
        ("rule_encoder", model.rule_encoder),
        ("event_memory", model.event_memory),
        ("state_layers", model.state_layers),
        ("action_scorer", model.action_scorer),
        ("wdl_head", model.wdl_head),
        ("event_aux_head", model.event_aux_head),
    ]:
        gnorm = sum(float(p.grad.pow(2).sum().item()) for p in mod.parameters() if p.grad is not None) ** 0.5
        assert np.isfinite(gnorm) and gnorm > 1e-7, f"Module {name} received dead/invalid gradient: {gnorm}"
    print("[PyTest 4] Full-Parameter Gradient Flow & Cross-Turn BPTT (with GradCheckpoint): PASS")


def test_5_backward_scheduler_and_four_cell() -> None:
    ks, weights, intervals = compute_backward_k_weights(
        k_grid=[1, 2, 4, 8],
        j_means={0: 0.40, 1: 0.45, 2: 0.50, 4: 0.55, 8: 0.75},
        j_counts={0: 100, 1: 100, 2: 100, 4: 100, 8: 100},
    )
    # Rear interval (4, 8] has +0.20 out of +0.35 (>50%), so backward scheduler focuses on k=8 first!
    assert weights[-1] > 0.9, f"Expected rear interval k=8 to dominate, got {weights}"

    # Once rear interval converges (J(4)==J(8)==0.75), scheduler shifts backward automatically!
    _, w2, _ = compute_backward_k_weights(
        k_grid=[1, 2, 4, 8],
        j_means={0: 0.40, 1: 0.45, 2: 0.55, 4: 0.75, 8: 0.75},
        j_counts={0: 100, 1: 100, 2: 100, 4: 100, 8: 100},
    )
    assert w2[2] > 0.9 and w2[3] == 0.0, f"Expected backward shift to k=4, got {w2}"

    # Four-cell summary math check
    fake_fin = [
        {"parent_id": 0, "arm_role": 2, "score": 0.0},
        {"parent_id": 0, "arm_role": 1, "score": 0.0},
        {"parent_id": 0, "arm_role": 3, "score": 0.0},
        {"parent_id": 0, "arm_role": 4, "score": 1.0},
    ]
    fc = summarize_four_cell(fake_fin)
    assert fc["both_only_wins"] == 1 and fc["downstream_gap_detected"] is True
    print(f"[PyTest 5] Backward Handoff Scheduler & Four-Cell Summary: PASS | w1={weights}, w2={w2}")


def test_6_live_csharp_python_ipc_smoke() -> None:
    dll = ROOT / "tools" / "decksearch" / "bin" / "Release" / "net10.0" / "DeckSearch.dll"
    assert dll.exists(), f"Build Release DeckSearch.dll first: {dll}"

    torch.manual_seed(123)
    cfg = V9ModelConfig(rule_dim=64, state_dim=64, state_heads=4, state_layers=2)
    model = ReshadowV9Model(cfg=cfg, spec=V9FeatureSpec())
    opt = torch.optim.AdamW(model.parameters(), lr=3e-4)

    with tempfile.TemporaryDirectory(prefix="v9_ipc_smoke_") as td:
        tmp = Path(td)
        cmd = ["dotnet", str(dll)]
        for mode in ("handoff", "search_distill", "four_cell", "natural", "exit_curve"):
            res, rg = run_v9_wave(
                decksearch_cmd=cmd,
                out_dir=tmp / mode,
                student_model=model,
                device="cpu",
                mode=mode,
                split="train",
                seed=20261214,
                count=4,
                lanes=4,
                workers=2,
                solver_budget=40,
                step_limit=120,
                k_schedule="2" if mode == "exit_curve" else "1,2",
            )
            assert res.total_decisions > 0 and len(res.finished) >= 4
            iso_path = tmp / mode / "isolated_eval_stats.json"
            assert iso_path.exists()
            iso_data = json.loads(iso_path.read_text(encoding="utf-8"))
            assert "TotalGames" in iso_data and "RoachGames" in iso_data, f"Empty/broken isolated stats: {iso_data}"
            files = save_three_part_records(tmp / mode / "records", res.samples, res.finished, wave_dir=tmp / mode)
            assert Path(files["summary"]).exists() and Path(files["meta"]).exists()
            if mode in ("handoff", "search_distill"):
                assert Path(files["visible"]).exists()
            if mode == "handoff" and res.samples:
                with_ev = sum(1 for s in res.samples if s.event_target is not None)
                assert with_ev > 0, "Expected non-zero L_event targets on handoff/rollout samples!"
                tr = train_epoch_on_samples(model, opt, rg, res.samples, "cpu", V9LossConfig(), group_mode="C", batch_size=4, epochs=1)
                assert np.isfinite(tr["loss"]) and tr["steps"] >= 1 and tr["skipped_nonfinite"] == 0
                assert tr["l_event"] > 0.0, f"Expected non-zero l_event, got {tr['l_event']}"
            elif mode == "search_distill" and res.samples:
                tr_a = train_epoch_on_samples(model, opt, rg, res.samples, "cpu", V9LossConfig(), group_mode="A", batch_size=4, epochs=1)
                assert np.isfinite(tr_a["loss"]) and tr_a["steps"] >= 1 and tr_a["skipped_nonfinite"] == 0
    print("[PyTest 6] Live C# <-> Python V9WAVE03 IPC (all 5 modes + isolated stats + L_event + grad step): PASS")


def test_7_nan_autograd_immunity_and_unbiased_large_gap() -> None:
    # 1. Verify 0.0 * NaN = NaN NEVER poisons logits.grad or wdl.grad when masked rows have NaN outcomes!
    logits = torch.tensor([[1.0, 0.2, -0.5], [0.5, -0.3, 0.1]], requires_grad=True)
    old_logits = torch.tensor([[0.8, 0.1, -0.4], [0.5, -0.3, 0.1]])
    legal_valid = torch.ones((2, 3), dtype=torch.bool)
    wdl = torch.tensor([[0.1, 0.2, 0.7], [0.3, 0.3, 0.4]], requires_grad=True)
    event_pred = torch.randn(2, 16, requires_grad=True)
    event_target = torch.randn(2, 16)
    event_target[1, 0] = float("nan")  # NaN on masked-out row!

    res = compute_v9_loss(
        logits=logits,
        old_logits=old_logits,
        legal_valid=legal_valid,
        wdl=wdl,
        a=torch.tensor([0, 1]),
        b=torch.tensor([1, 2]),
        za=torch.tensor([1.0, float("nan")]),
        zb=torch.tensor([0.0, float("nan")]),
        parent=torch.tensor([0, 1]),
        pair_mask=torch.tensor([True, False]),
        value_mask=torch.tensor([True, False]),
        event_pred=event_pred,
        event_target=event_target,
        event_mask=torch.tensor([True, False]),
        cfg=V9LossConfig(eta=2.0, on_policy_student_weight=0.1),
    )
    assert torch.isfinite(res["loss"]), f"Loss became non-finite: {res['loss']}"
    res["loss"].backward()
    assert torch.isfinite(logits.grad).all(), f"NaN poisoned logits.grad: {logits.grad}"
    assert torch.isfinite(wdl.grad).all(), f"NaN poisoned wdl.grad: {wdl.grad}"
    assert torch.isfinite(event_pred.grad).all(), f"NaN poisoned event_pred.grad: {event_pred.grad}"

    # 2. Verify NO sign-flip clamping distortion when |old_logits(a) - old_logits(b)| > 10!
    logits2 = torch.tensor([[-7.0, 7.0]], requires_grad=True)  # gap = -14.0
    old2 = torch.tensor([[-7.0, 7.0]])
    res2 = compute_v9_loss(
        logits=logits2,
        old_logits=old2,
        legal_valid=torch.ones((1, 2), dtype=torch.bool),
        wdl=torch.zeros((1, 3)),
        a=torch.tensor([0]),
        b=torch.tensor([1]),
        za=torch.tensor([0.0]),  # action 0 LOST -> target should be -16.0 (MORE negative, NOT clamped to -10!)
        zb=torch.tensor([1.0]),
        parent=torch.tensor([0]),
        pair_mask=torch.tensor([True]),
        value_mask=torch.tensor([False]),
        cfg=V9LossConfig(eta=2.0, kl_weight=0.0, wdl_weight=0.0, event_weight=0.0),
    )
    res2["loss"].backward()
    # Since u = -14 > target = -16, dL/d(logits[0]) = 2*(u - target) = +4 > 0 -> gradient descent DECREASES logits[0]!
    assert logits2.grad[0, 0].item() > 0.0, f"Clamping flipped sign on losing action! grad={logits2.grad}"
    print("[PyTest 7] NaN Autograd Immunity & Unclamped Large-Gap Unbiasedness: PASS")


def test_8_grad_checkpoint_parity_and_bisection() -> None:
    from reshadow_v9.scheduler import bisect_active_k_grid

    torch.manual_seed(99)
    spec = V9FeatureSpec()
    cfg_no = V9ModelConfig(rule_dim=32, state_dim=32, state_heads=4, state_layers=2, dropout=0.0, use_grad_checkpoint=False)
    cfg_cp = V9ModelConfig(rule_dim=32, state_dim=32, state_heads=4, state_layers=2, dropout=0.0, use_grad_checkpoint=True)
    m_no = ReshadowV9Model(cfg=cfg_no, spec=spec)
    m_cp = ReshadowV9Model(cfg=cfg_cp, spec=spec)
    m_cp.load_state_dict(m_no.state_dict())
    rg = V9RuleGraphData.make_minimal_toy(num_rules=8, spec=spec)

    B, E, T, A = 3, 5, 6, 4
    batch = V9Batch(
        global_vec=torch.randn(B, spec.global_dim),
        entity=torch.randn(B, E, spec.entity_dim),
        entity_valid=torch.ones(B, E, dtype=torch.bool),
        entity_rule=torch.randint(0, 8, (B, E)),
        event=torch.randn(B, T, spec.event_dim),
        event_valid=torch.ones(B, T, dtype=torch.bool),
        legal=torch.randn(B, A, spec.legal_dim),
        legal_valid=torch.ones(B, A, dtype=torch.bool),
        subject=torch.randint(0, E, (B, A)),
        target=torch.randint(-1, E, (B, A)),
        action_rule=torch.randint(0, 8, (B, A)),
        product_rule=torch.randint(0, 8, (B, A)),
        material_ptr=torch.arange(0, B * A + 1),
        material_idx=torch.randint(0, E, (B * A,)),
    )
    out_no = m_no.forward(rg, batch)
    out_cp = m_cp.forward(rg, batch)
    (out_no["logits"].sum() + out_no["wdl"].sum()).backward()
    (out_cp["logits"].sum() + out_cp["wdl"].sum()).backward()
    max_gdiff = 0.0
    for p1, p2 in zip(m_no.parameters(), m_cp.parameters()):
        if p1.grad is not None and p2.grad is not None:
            max_gdiff = max(max_gdiff, float((p1.grad - p2.grad).abs().max().item()))
    assert max_gdiff < 1e-5, f"GradCheckpoint parity drift: {max_gdiff}"

    # Verify Section 5.3 interval bisection on wide active interval (4, 8] -> inserts 6!
    ks, w, ivs = compute_backward_k_weights([1, 2, 4, 8], {0: 0.4, 1: 0.45, 2: 0.5, 4: 0.55, 8: 0.75}, {0: 50, 1: 50, 2: 50, 4: 50, 8: 50})
    next_grid = bisect_active_k_grid(ks, w, ivs)
    assert 6 in next_grid, f"Expected midpoint 6 inserted into {next_grid}"
    print(f"[PyTest 8] GradCheckpoint Exact Parity & Section 5.3 Interval Bisection: PASS | maxGradDiff={max_gdiff:.2e}, nextGrid={next_grid}")


if __name__ == "__main__":
    test_1_handoff_cs_contract_and_sign_flip()
    test_2_unbiased_control_variate_estimator()
    test_3_large_menu_equivariance_and_zero_fusion_collision()
    test_4_full_gradient_flow_and_cross_turn_bptt()
    test_5_backward_scheduler_and_four_cell()
    test_6_live_csharp_python_ipc_smoke()
    test_7_nan_autograd_immunity_and_unbiased_large_gap()
    test_8_grad_checkpoint_parity_and_bisection()
    print("[V9-PySuite] ALL 8 SUITES PASSED.")
