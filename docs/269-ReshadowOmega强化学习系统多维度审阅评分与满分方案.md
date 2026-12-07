# 269 · Reshadow-Omega 强化学习系统多维度审阅评分与满分方案（261–268 交叉防反复修订版）

> **审阅日期**：2026-12-07（第 69 次审阅）  
> **审阅范围**：Omega V5（`RNETv220` / `OTRAJ008` / `OTRAJ009`）全栈源码，覆盖 `tools/reshadow_omega/`（模型、优化器、课程/在线 RL 训练器、CUDA 守护进程、列式缓存、联赛/重分析/蒸馏）与 `tools/decksearch/Omega/`（特征编码、SIMD/CUDA 推理、树搜索、轨迹采集与训练管线）。  
> **交叉防反复核对**：先独立审阅全栈源码并完成初稿，随后通读近 8 篇历史审阅文档（**261–268 号**），确认 **268 号的 6 项修复已全部落地且干净**，并主动降级/拦截了与 `261–268` 共识重叠或已定性非阻塞的条目（见文末第五节核对表）。  
> **放行结论**：**全栈仅剩 1 处 268 P0-2 施工引入的真实训练数据污染 BUG（3 行修复）与 1 处 1 行即可顺手消除的显存浪费（共 4 行代码）。修完这 4 行后，系统已达准满分封板状态，请立即正式开训，彻底结束审阅循环！**

---

## 一、多维度综合评分

| 审阅维度 | 当前评分 | 满分 | 现状简评（仅计实证 BUG，绝不硬编） |
|---|---:|---:|---|
| **1. 神经网络架构与表达能力**（`omega_core.py`） | **10.0** | 10.0 | V5 6L 256d/8h + 长度分桶 SDPA AST + 低秩职业混合信念 + 3 轮水填充 STE + 2 层 5-bit 双向 `ActionSetBlock` + 16-Query 残差特权 Critic，与 C# SIMD 逐算子对齐，无缺陷。 |
| **2. 数值稳定性与优化器工艺**（`omega_optim.py` / 梯度防线） | **10.0** | 10.0 | FP32 关键头、`30*tanh` 软截断、无死区 `log(deck_posterior + 1e-3)`、detached 风险统计、按形状分桶的 Muon（Q/K/V 分块正交 + spectral muP + NaN-safe）、共享静态 buffer 的 `ModelEma`，无梯度爆炸/污染源。 |
| **3. 战争迷雾隔离与零样本泛化**（`OmegaEncoder.cs` / `OpponentRosterBelief.cs`） | **10.0** | 10.0 | `OmegaEncoder` 严格匿名分支隔离暗手/牌库/未公开 ExArea、`OpponentRosterBelief` 纯公开信息精确超几何 + SMC 增量过滤、留出卡 `id_residual` 物理清零与梯度屏蔽，无信息泄露。 |
| **4. 课程训练与 Stage 5 自对弈**（`train_omega.py` / `OmegaTrainingPipeline.cs` / `OmegaHistoryPilot.cs`） | **8.8** | 10.0 | 课程管线、列式双缓冲预取、R-NaD 锚点、精确斩杀验证器、敌方重复手牌 `logsumexp` 规范键去重均已干净；**唯一扣分项为 P0-1（268 P0-2 施工新回归）**：`OmegaHistoryPilot.ChoosePendingAsync` 在 MCTS 内部推演多选 `PendingChoice` 时将模拟决定化盘面误写入 `_trajectorySink`。修完 3 行即达 **10.0 / 10**。 |
| **5. 在线 RL 与联赛蒸馏**（`train_policy_ppo.py` / `pfsp_league.py` / `train_exploiter.py` / `search_reanalysis.py` / `distill_snapshot_pool.py` / `run_v2_ppo_sprint.py`） | **9.9** | 10.0 | SPO/PPO 数学、按回合边界 GAE、冻结特权 Critic、`is_online` 隔离、3 桶分批、PFSP 滑窗与 Exploiter 28 职业格覆盖、流式蒸馏与冲刺状态机均无数学漏洞。仅 `actor_stopped` 早停路径漏传 `output_mode=2` 浪费少量显存带宽（P1-1，1 行）。 |
| **6. 跨语言推理与数据吞吐底座**（`OmegaInference.cs` / `OmegaSharedPayload.cs` / `training_columns.py` / CUDA 守护进程） | **10.0** | 10.0 | AVX2+FMA 4-Token GEMM + `ThreadScratch.ActRelKeys` 零堆分配、13 档 CUDA Graph + `OMSH` 共享内存 + `PolicyValue` 轻量协议 + `OnlineColumnarView` / `DoubleBufferedBatches` 均干净高效。 |
| **加权总评** | **9.78** | **10.0** | **修完下文 P0-1（3 行）+ P1-1（1 行）后即达 10.0 / 10 开训封板态。** |

---

## 二、唯一需要修复的问题清单（共 2 项，总计 4 行代码）

### P0-1（必须修复 · 268 P0-2 施工引入的训练数据污染）：`OmegaHistoryPilot.ChoosePendingAsync` 在 MCTS 内部推演中向 `_trajectorySink` 泄漏模拟盘面

- **代码位置**：
  - `tools/decksearch/Omega/OmegaHistoryPilot.cs:373-374`（`ChoosePendingAsync`）
  - 内部推演调用点：`tools/decksearch/Omega/OmegaHistoryPilot.cs:1417`（`SettleChoicesBatchAsync`）与 `1449`（`SettleChoicesGreedyAsync`）
  - 触发路径：`tools/decksearch/Omega/OmegaTrainingPipeline.cs:2140-2150`（Stage 5 自对弈以 `simulationBudget: stage5Sims` 与 `trajectorySink: steps` 构造 `OmegaHistoryPilot`）
- **根因分析**：
  `268 P0-2` 正确地为 `OmegaHistoryPilot` 补回了 Stage 5 换牌与结算抉择的轨迹观测记录（`RecordUnsearchedPhaseTrajectoryStep`）。`SampleMulliganAsync`（L290）只会在真实开局调用，没有问题；但 `ChoosePendingAsync` 同时被两类路径调用：
  1. **真实对局挂起抉择**（经 `AnswerPendingChoice` / `ChoosePending`）；
  2. **MCTS 内部推演中的多选挂起抉择**（`SettleChoicesBatchAsync` 对非 `MinSelect == 1 && maximum == 1` 的多选提示调用 `ChoosePendingAsync(runner, prompt, ..., null)`；`SettleChoicesGreedyAsync` 同样传 `seed: null`）。

  `ChoosePendingAsync` 尾部 L369 的在线 PPO 记录用 `if (seed.HasValue && obs.ActionCount > 1)` 隔离了内部推演，但 L373 的课程轨迹写入条件为：
  ```csharp
  if (_simulationBudget > 0 && _trajectorySink != null && obs.ActionCount > 1)
      RecordUnsearchedPhaseTrajectoryStep(runner.State, prompt.PlayerId, obs, phaseFlag: 2, turnNumber: runner.State.TurnNumber);
  ```
  **未区分真实对局与 MCTS 内部模拟推演**。
- **训练后果**：
  在 Stage 5 自对弈中，只要任一 MCTS 模拟波次触发一次多选 `PendingChoice`，模拟推演里的**假想决定化盘面**就会被直接写入真实对局的 `_trajectorySink`：
  1. 将模拟决定化编造的对手暗手/牌库当作 `TrueOpponentHiddenBag` 与 `TrueHiddenSlotCards` 真值监督信念网；
  2. 将敌方反打推演中 `prompt.PlayerId == 1 - viewer` 的模拟步混入当前局轨迹；
  3. 模拟推演可能推进到超过真实终局的 `TurnNumber`，导致 `TrajectorySerializer.AppendMatchSteps` 回填的整局 `maxTurn`、`wonThisTurn`、`remTurnsNorm` 全部失真。
- **具体修复方案（3 行改动，严格保留 `268 P0-2` 的真实对局记录）**：
  1. `ChoosePendingAsync` 增加默认参数 `bool recordTrajectory = true`：
     ```csharp
     internal async Task<int[]> ChoosePendingAsync(
         MatchRunner runner, PendingChoice prompt, PublicHandTracker tracker, int? seed,
         bool recordTrajectory = true)
     ```
  2. L373 改为：
     ```csharp
     if (recordTrajectory && _simulationBudget > 0 && _trajectorySink != null && obs.ActionCount > 1)
         RecordUnsearchedPhaseTrajectoryStep(runner.State, prompt.PlayerId, obs, phaseFlag: 2, turnNumber: runner.State.TurnNumber);
     ```
  3. `SettleChoicesBatchAsync`（L1417）与 `SettleChoicesGreedyAsync`（L1449）显式传入 `recordTrajectory: false`。

---

### P1-1（1 行顺手修 · 消除早停期无用显存分配）：`train_policy_ppo.py` 的 `actor_stopped` 路径漏传 `output_mode=2`

- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1495-1504`
- **根因分析**：
  `262 P0-3` 新增的 `actor_stopped=True` 路径用 `with torch.no_grad(): model.encode_state(..., training_mode=False, return_context=True, compute_aux=False, detach_heads=True)` 仅提取 `critic` 以更新特权 Critic 与独立价值/辅助头，但未传 `output_mode=2`，导致默认 `output_mode=0`。在 `omega_core.py:1088-1099` 中，`output_mode=0` + `training_mode=False` 会每批分配并 scatter 完整的 `[B, 64, num_cards]` float32 `slot_logits_all`（`B=128, C≈1000` 时约 32 MB/批），随后在 `actor_stopped` 下直接丢弃。
- **具体修复方案（1 行改动）**：
  在 `train_policy_ppo.py:1495-1504` 的 `model.encode_state(...)` 调用中补入 `output_mode=2`（与同文件 L1016、L1578、L2152 保持一致）。

---

## 三、明确不做（克制膨胀、绝不推迟开训）

以下审阅中观察到的非核心项，**明确不在开训前改动**：

1. **`OmegaInference.cs:1818, 1845` `OMEGA_CUDA_PIPELINES` 构造与 `EnsureWorkerStarted` 局部变量未同步**：已在 `268 §四 #2` 定性为极窄边角，主路径 `ManagedCudaInferencer` 已预先解析该环境变量，完全不影响正式训练。
2. **`train_omega.py:868` BF16 下的 `is_finite.item()` 同步**：Kaggle T4（FP16 `GradScaler`）不走该分支；Ampere+ BF16 下它是 `262–267` 反复确认的防 Muon/AdamW 非有限梯度污染安全阀，严禁盲目移除。
3. **`train_omega.py` Stage 5 `--replay-bc-file` 的同步 `np.take` / 跨代双扫 / 宽页回放采样**：Stage 5 的真实耗时在 C# 搜索自对弈而非 Python 几秒钟的 SFT，开训前无需把 `DoubleBufferedBatches` 和列缓存复杂化。
4. **`GumbelSearchPilot.cs` 中的串行开局/假设推理**：Stage 5 自对弈与评估已统一迁至 `OmegaHistoryPilot`（`265–267`），旧搜索器不再投入改造。
5. **`distill_snapshot_pool.py:536` `topk(..., sorted=False)` 与 `train_policy_ppo.py:1596` FP16 `-inf` 缓存**：均有严格掩码保护，实际运行安全，零紧迫性。

---

## 四、终结审阅地狱：立即封板开训

1. 用 2 分钟合入上述 **4 行代码**（`OmegaHistoryPilot.cs` 3 行 + `train_policy_ppo.py` 1 行）。
2. 跑一次 `dotnet build -c Release` + `--omega-contract-test` 验证无回归。
3. **正式启动 V5 大规模训练（Stage 4-BC → DAgger → Stage 5 → 在线 SPO/PPO 冲刺）**——在拿到首轮真实训练胜率曲线与败因分布前，**不再进行任何开训前代码审阅**。

---

## 五、与近 8 篇审阅文档（261–268）防反复横跳交叉核对表

完成独立初稿后通读了 `261`–`268` 全部 8 篇历史审阅文档，确认零反复横跳：

| 核对点 | 近 8 篇文档演进轨迹（261–268） | 本文（269）最终裁定（100% 单调向前） |
|---|---|---|
| **1. `OmegaHistoryPilot.ChoosePendingAsync` 写入 `_trajectorySink`** | `268 P0-2` 刚补齐 Stage 5 换牌与结算抉择的 `RecordUnsearchedPhaseTrajectoryStep` | **保留 `268 P0-2` 的真实对局记录**；`P0-1` 仅向前修补内部 MCTS 推演（`SettleChoicesBatchAsync` / `SettleChoicesGreedyAsync`）漏传 `recordTrajectory: false` 的回归 |
| **2. `train_policy_ppo.py` `actor_stopped` `no_grad` 分支** | `262 P0-3` 确立早停后 `no_grad` 跑主干仅训特权 Critic 与独立头 | **保留 `262 P0-3` 设计**；`P1-1` 仅向前补 1 行 `output_mode=2` 跳过无用稠密槽位 scatter |
| **3. `CudaTcpBatchClient` `OMEGA_CUDA_PIPELINES` 局部变量** | `265 P0-3` 引入 `_idleDispatchers >= _pipelines`；`268 §四 #2` 已定性为不影响 `ManagedCudaInferencer` 主路径的极窄边角 | **已从初稿 P1-2 降级撤出问题清单**，避免重复计分与拖延开训 |
| **4. `train_omega.py:868` BF16 `is_finite.item()`** | `262–267` 连续多篇确认在 `Muon`/`AdamW` 缺 GPU 真跳过前必须保留 | **不列入问题清单**，维持现有 NaN 安全防线 |
| **5. `ModelEma.update(valid=Tensor)` `torch.where` 循环** | `261 / 264–268` 多次确认严禁改回裸 `_foreach_lerp_`（`0.0 * NaN = NaN`） | **不列入问题清单**，维持现有 NaN-safe 实现 |
| **6. `GumbelSearchPilot.cs` 串行推理** | `265–267` 已决定 Stage 5 统一迁至 `OmegaHistoryPilot`、旧搜索器退役 | **不列入问题清单**，避免在已退役路径上浪费精力 |
