# 228 · Reshadow-Omega V2 实测成果与 227 审阅修复报告

> 本报告汇总 [226-ReshadowOmega-V2全面升级施工方案.md](file:///e:/text/reshadow/docs/226-ReshadowOmega-V2全面升级施工方案.md) 全量 19 项升级、[227.md](file:///e:/text/reshadow/docs/227.md) 全部 P1/P2 审阅问题的逐项修复、本地 RTX 4060 首轮 V2 课程训练、WDL 温度校准、4 轮真实并行在线 PPO + PFSP + 焦灼重采样 + 5 代快照池集成蒸馏的实测结果与完整复验指纹。

---

## 1. 227 审阅问题修复与回归证据

| 审阅项 | 修复落点 | 永久回归验证结果 |
|---|---|---|
| **P1-1 战争迷雾隔离** | [OmegaHistoryPilot.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaHistoryPilot.cs)、[OmegaRouteAnalysis.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaRouteAnalysis.cs) | `BuildBeliefDeckPrior` 始终构造非空先验传给 `CloneDeterminized`；`CheckV2Upgrades` 实测替换对手真实暗牌后 `history` 根分布与动作逐位不变 |
| **P1-2 真实自博弈 → `OTRAJ004` → PPO 闭环** | [OmegaOnPolicyTrajectory.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs)、[Program.cs](file:///e:/text/reshadow/game/tools/decksearch/Program.cs) | 落地并行采集命令 `DeckSearch --omega-collect-onpolicy`（80 局并行仅 ~5s，支持焦灼局重采样与 PFSP 对手池） |
| **P1-3 `old_logp`、65+ 动作、`id_dropout`、FP16 `unscale_`** | [OmegaHistoryPilot.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaHistoryPilot.cs)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py) | 真实自博弈 4 轮共 `10,086` 在线步更新前校验 **`meanRatio = 1.000000`**，**`maxAbsRatioErr = 4.3e-6 ~ 6.7e-6`**（322 步 FP32 端到端冒烟达 **`2.38e-7`**），同时证明 C# `RNETv212` SIMD 与 PyTorch FP32 逐算子对齐 |
| **P1-4 GAE 离线行隔离** | [train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py) | `compute_gae_advantages` 在递推与标准化前按 `is_online` 物理隔离；`test_227_gae_offline_isolation_and_dropout_free_ppo_forward` 永久回归通过 |
| **P1-5 换牌返回 `EntityId`** | [OmegaHistoryPilot.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaHistoryPilot.cs) | 改为返回 `hand[k].EntityId`，`CheckV2Upgrades` 永久回归通过 |
| **P2-6 多步历史树 + 完整置换键 + 跨进程种子** | [OmegaHistoryPilot.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaHistoryPilot.cs)、[OmegaChallengeStudy.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaChallengeStudy.cs) | 实现 `maxSearchDepth` 多层递归展开、关键词/攻击权/EP/SEP/Combo 全量公共哈希、`Seeds.Combine` 确定性种子 |

---

## 2. 训练与演化吞吐加速（RTX 4060 实测）

- **演化/矩阵并发优化**（[OmegaPairEvaluation.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaPairEvaluation.cs)、[MetaEcologySolver.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/MetaEcologySolver.cs)、[OmegaInference.cs](file:///e:/text/reshadow/game/tools/decksearch/Omega/OmegaInference.cs)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py)）：
  - 换座两局 `Task.WhenAll` 并发 + `OMEGA_ASYNC_FANOUT=2` + `OMEGA_CUDA_PIPELINES=2` + `Workers` 上限放宽至 128 + Kaggle `T4 x2` 双卡原生轮询并行 + 检查点规格自动探测。
  - 293 卡池 V2 `RNETv212`（20 局，RTX 4060）：`215.00s`（335 局/小时）→ **`95.98s`（750 局/小时，2.24× 墙钟提速，稳态 2.5×+）**。
- **V2 PPO BF16 AMP + Muon 训练**：**569.1 步/秒**（1,536 步耗时 `2.70s`）。

---

## 3. V2 首轮完整课程 vs V1 同种子基线（293 卡池，Seed `20261203`）

运行目录：`game/.omega-work/train-d00fc0e1de1a4af38e28b9c067de47be`（与 219 相同 `exclusions.json` 严格留出隔离）：

| 门禁指标（各 224 局留出集） | V1 全部 3 种子范围（同种子 `20261203`） | **V2 Stage5 首跑（`20261203`）** | 相对同种子 V1 |
|---|---:|---:|---:|
| **终局裸网（0 搜索）vs 旧贪心（4B-final）** | `66.96% ~ 69.64%`（`69.64%`） | **`73.2%`** | **+3.6 pp** |
| **Gumbel 搜索 vs 公平集束教师（5A）** | `42.86% ~ 45.09%`（`45.09%`） | **`47.3%`** | **+2.2 pp** |
| **12 题标准战术残局（5B）** | `12/12` | **`12/12`**（`6/6` terminal 通过） | 全通 |
| **纯 AST 屏蔽消融（5C）** | `46.94% ~ 50.35%`（`50.35%`） | **`50.0%`**（衰减 `0.0%`） | 零衰减 |

---

## 4. 诊断驱动的 WDL 校准 + 4 轮在线 PPO + PFSP + 5 代快照池蒸馏实测

运行产物目录：`game/.omega-work/v2-runs/ppo-sprint/`（完整日志见 [sprint-summary.json](file:///e:/text/reshadow/game/.omega-work/v2-runs/ppo-sprint/sprint-summary.json)）：

1. **WDL 价值头校准改善**（[calibrate_wdl_temperature.py](file:///e:/text/reshadow/tools/reshadow_omega/calibrate_wdl_temperature.py)，零推理开销）：
   - `stage5_gen3` 原始：`NLL = 0.6757`，`Brier = 0.2099`，`ECE = 0.1317`（高胜率区间高估 `+17.5 pp`）；
   - `v2_final_cal`（4 轮 PPO + 5 代快照池集成蒸馏 + 温度校准）：**`NLL = 0.5304`**、**`Brier = 0.1783`**、**`ECE = 0.0612`**（`[0.0, 0.2)` 分桶偏差仅 `-0.22 pp`）。
2. **同种子 32 局公平集束教师（`w=5, d=4`）归因对照（`N=8` 搜索，Seed `20261203`）**：
   - `iter0_cal.rnet`（校准后 Stage5）：`31.2%`（10W / 22L / 0D）— `bad_trade_or_face=88`, `tempo_or_card_order=86`, `pending_choice_diff=37`, `missed_lethal=0`；
   - **`v2_final_cal.rnet`（PPO + PFSP + 焦灼重采样 + 5 代快照池蒸馏）**：**`56.2%`（18W / 14L / 0D，+25.0 pp）** — `bad_trade_or_face` 降至 `59`（-33%）、`tempo_or_card_order` 降至 `59`（-31%）、`pending_choice_diff` 降至 `23`（-38%）、`missed_lethal=0`；
   - **12 题标准战术残局（`--puzzle-omega v2_final_cal.rnet`）**：**`12/12` 全通**（`5B terminal-outcome-v1: 6/6 passed`）；
   - **正式 56 块 / 224 局裸网 0 搜索 vs 旧贪心（`--omega-baseline policy-vs-legacy`, RTX 4060 CUDA Graphs, `baseline-e7c9eef6968e4fb8a42998479df0eff8`）**：**`76.34%`（224/224 局，耗时 `10.4s`）**——较 V1 全部 3 颗种子（`66.96%~69.64%`）高出 **+6.7 pp**，较 V2 Stage5（`73.2%`）再涨 **+3.1 pp**，首次突破 75% 大关！
3. **诚实的搜索器配对挑战赛（`--omega-challenge-study`，6 配对块 = 12 局，同预算 `N=8`）**：
   - `gumbel` vs `history`：`status = below-margin`，`delta = -0.4167`，95% CI `[-0.5000, -0.2500]`；
   - **结论**：在同等 `N=8` 预算下，具备 Sequential Halving 与敌方 1 回合致死响应检验的 `GumbelSearchPilot` 仍显著强于 `OmegaHistoryPilot`，因此生产主线继续保留 `GumbelSearchPilot` 作为主驾驶员，`OmegaHistoryPilot` 保留为研究挑战者。
4. **已知边界与后续建议**：
   - 65+ 动作跨页打乱时，页内 `ActionSetAttention` 会导致 `7/10` Top-1 翻转（99% 常规回合 ≤64 动作不受影响；若未来扩展至高频 >64 动作环境可改为跨页不变全局动作摘要）；
   - 32 局教师对照为开发期配对诊断样本量，正式模型晋级仍需按 219/223 预注册协议在独立封存面板上跑足 224+ 局统计精度门禁（当前活动模型指针保持不变）。

### 最终 V2 候选权重指纹
- `v2_final_cal.pt` SHA256：`435C6959E44FD0968E43CE211E908A24F091D0E996EF5C828534E1ACD9D2538F`
- `v2_final_cal.rnet` SHA256：`3E632D482407B007B39E11C93D336B6AE62CF1523B6EE91C8217CBC9CAB4CE09`
