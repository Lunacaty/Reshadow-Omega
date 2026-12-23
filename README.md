# Reshadow

**English** | [简体中文](README.zh-CN.md)

**Reshadow** is a deterministic neuro-symbolic reinforcement learning engine and evaluation harness for imperfect-information collectible card games (built on the C#/.NET 10 `KernelV3` executable-AST rule engine and a PyTorch policy/value training stack).

It investigates a concrete frontier RL and long-horizon planning problem:

> **Without human replay datasets or card-ID hardcoding, how can an agent learn to parse executable rule ASTs under strict fog-of-war isolation, discover multi-turn combinatorial resource synergies, and convert those representations into winning policies under sparse terminal win/loss rewards?**

---

## Architecture Overview

| Layer | Location | Core Responsibilities | Hard Invariants |
|---|---|---|---|
| **Symbolic Kernel & Match Bridge** | `tools/decksearch/V10/`, `V9/`, `V11/`, `Omega/` | Deterministic rule VM (`KernelV3`), compiled rule graph (205 AST operators, 9,023 nodes), fog-of-war encoder, pure-AST counterfactual resource labeler (`V106ConditionProbe`), legal-history takeover evaluator (`V106Takeover`), AVX2 C# inference | Strict fog-of-war isolation; zero hidden-info leakage; C#/PyTorch tensor alignment; anti-loop guards for ExtraPP & Cancel |
| **Neural Policy, Value & Resource Heads** | `tools/reshadow_v10/` (`model.py`, `v105_wdl.py`, `v106_condition.py`) | 2.78M–3.74M Transformer over `[Global, Entities, RecentEvents, Prefix, Options]`, 4-query SwiGLU WDL value head, 66.7K 8-dim counterfactual `ConditionHead`, zero-initialized 33.4K `ResourceAdapter` residual logit pathway | Bit-exact warm-start policy equivalence (`max_diff = 0.0`); strict `delta_b.detach()` 3-way gradient isolation; public-only `cond_valid` masking |
| **Training, Ablation & Meta-Ecology** | `tools/reshadow_v10/` (`v106_step0.py`, `v106_phase0_wdl.py`, `v106_train_ppo.py`, `v106_gate1.py`), `tools/reshadow_omega/` | Single-sided frozen-opponent PPO, fixed offline probe replay pool, key-paired `(seed, seat, first)` stratified bootstrap evaluation, `T0 / T-1 / T-3` takeover ladder, PFSP league & CMA-MAE deck ecology | Pure terminal win/draw/loss reward (zero reward shaping); hard global episode budget cap; disjoint train/phase-0/takeover/eval seed namespaces |

---

## Current Research Focus: V10.6 Condition Probe Ablation

Across 10+ documented architectural iterations (`V1` through `V10.6`), our primary failure mode has been **long-horizon combinatorial credit assignment**: on combo decks (e.g., holding zero-cost combo resources on turns 3–6 before drawing a finisher), value networks accurate under the *current* non-combo policy reinforce greedy immediate plays.

**V10.6** tests a minimal, falsifiable hypothesis without expanding the 2.78M backbone or introducing reward shaping:
1. **Pure-AST 8-Dim Counterfactual Capacity Probes** (`V106ConditionProbe.cs`): Reuses `V9Debt.Atlas.Capacity` over a read-only projection (`2 PP budgets × 2 virtual-finisher × 2 virtual-recycler` conditions, weighted by exact remaining counts in `OwnVisibleLedger`, zero card-ID hardcoding).
2. **Detached Residual Policy Adapter** (`v106_condition.py`): `ConditionHead (512 → 128 → 8)` predicts per-card marginal capacity drops; a zero-initialized `ResourceAdapter (520 → 64 → 1)` injects bounded residual logits (`±1.5`) strictly on `Main → PlayCard` options with invalid probe dimensions masked via public observation only.
3. **4-Arm Ablation Protocol**: `Control` vs. `A` (ConditionLoss only) vs. `A+B` (ConditionLoss + ResourceAdapter) vs. inference-time `Shuffle` (stratified by effective cost `entity[13]`, turn `global_ctx[0]*12`, and 8-bit `cond_valid` mask) + `AdapterOff`.

### Verified Local Step 0 & Contract Results

All contract suites and offline Step 0 gates pass locally with **0 invalid games**:

- **C# AST Probe Contract Suite** (`--v10-v106-probe-test`): **12 / 12 PASS** (including bit-exact invariance across hidden-deck shuffles, hand permutation invariance, same-card distinct effective cost isolation, and without-replacement dual-role masking).
- **Python Model & Isolation Suite** (`python -m tools.reshadow_v10.v106_condition`): **8 / 8 PASS** (3,740,585 total params; `0.0` max logit diff vs. `u800` across 160 live frames; strict PPO / Condition / WDL 3-way gradient isolation; **100.0% bit-exact** public `cond_valid` agreement with C#).
- **Step 0 Offline Held-Out Evaluation** (1,000 complete legal games, `0` invalid, `50,815` main-phase decisions, `949` critical T3–T6 no-finisher states, strict 70/15/15 game-level split, frozen `2.78M` `u800` backbone):

| Metric (Held-Out Test Set, 150 Unseen Games) | All-Zero Baseline | Cost + AST-Role Mean | **V10.6 ConditionHead** | Gate | Status |
|---|---:|---:|---:|---:|:---:|
| Overall Valid MAE (damage) | 0.2638 | 0.2705 | **0.1582** | ≤ 0.50 | PASS |
| Critical T3–T6 No-Finisher MAE | 0.2019 | 0.2111 | **0.1293** | ≤ 0.75 | PASS |
| Non-Zero Marginal Value MAE | 1.9153 | 1.1236 | **0.7425** | ≤ 0.85 | PASS |
| Same-State Pairwise Ranking Acc (`\|Δ\| ≥ 1`) | — | 94.14% | **95.01%** (crit **96.68%**) | ≥ 80% | PASS |
| High-Potential Resource AUROC (`max ≥ 2`) | — | 0.8831 | **0.9456** (crit **0.9474**) | ≥ 0.85 | PASS |
| Critical-Set MAE Improvement vs. Best Baseline | — | — | **+35.97%** | ≥ +20% | PASS |

- **Phase 0 Shared WDL Warmup** (256 disjoint games, `0` invalid): Held-out test `CE = 0.4553`, `Brier = 0.2704` (beating constant-prior baseline `CE = 0.4926`, `Brier = 0.3106`), paired with an 8,192-frame fixed offline probe replay pool.

---

## Quick Verification Commands

```bash
# 1. Build C# DeckSearch & KernelV3 harness (.NET 10)
dotnet build tools/decksearch/DeckSearch.csproj -c Release

# 2. Run 12-item C# pure-AST counterfactual probe contract tests
dotnet tools/decksearch/bin/Release/net10.0/DeckSearch.dll --v10-v106-probe-test

# 3. Run 8-item Python V10.6 model, gradient-isolation & public-mask contract tests
python -m tools.reshadow_v10.v106_condition

# 4. Run P1 paired-bootstrap, Phase-0 guard, GAE-boundary & Gate-1 self-tests
python -m tools.reshadow_v10.v106_train_ppo --self-test
python -m tools.reshadow_v10.v106_gate1 --self-test
```

---

## Documentation & Contact

- Detailed Chinese technical guide (Omega V4 architecture, SIMD inference, PFSP & CMA-MAE): [README.zh-CN.md](README.zh-CN.md)
- Full V1–V10.5 architectural retrospective & failure analysis (Chinese): [docs/项目全景复盘与技术编年史_V1至V10.5.md](docs/%E9%A1%B9%E7%9B%AE%E5%85%A8%E6%99%AF%E5%A4%8D%E7%9B%98%E4%B8%8E%E6%8A%80%E6%9C%AF%E7%BC%96%E5%B9%B4%E5%8F%B2_V1%E8%87%B3V10.5.md)
- Lab Website: [https://komeijikoishi.cv](https://komeijikoishi.cv)
- Contact: `rlresearchlab@komeijikoishi.cv`
