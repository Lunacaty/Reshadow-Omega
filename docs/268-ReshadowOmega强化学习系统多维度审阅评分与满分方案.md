# 268 · Reshadow-Omega 强化学习系统多维度审阅评分与满分方案（260–267 交叉防反复修订版）

> **审阅日期**：2026-12-07  
> **审阅范围**：Omega V5（`RNETv220` / `OTRAJ008` / `OTRAJ009`）全栈源码，覆盖 `tools/reshadow_omega/`（模型、优化器、课程/在线 RL 训练器、CUDA 守护进程、列式缓存、联赛/重分析/蒸馏）与 `tools/decksearch/Omega/`（特征编码、SIMD/CUDA 推理、树搜索、轨迹采集与训练管线）。  
> **交叉防反复核对**：先独立审阅当前源码并完成初稿，随后通读近 8 篇历史审阅文档（**260–267 号**），主动拦截并撤回了 **2 处**与 264/265/266/267 刻意设计冲突的潜在反复横跳项（见文末第六节核对表），并确认本文保留的 **2 个 P0 与 4 个 P1 全部为近期施工引入的精确回归/遗漏**。  
> **审阅原则**：只看影响训练能否跑通、棋力上限与吞吐的真实 BUG；绝不硬编问题、绝不堆叠校验/日志/历史档案等非训练核心负担；**修完本文 6 处几十行级的精准修复后，立即停止审阅并正式开训**。

---

## 一、总体结论与多维度评分

经过对 Python 与 C# 全栈核心代码的逐行核验，**当前 V5 系统的底座已经完全达到可正式大规模训练的水准**：
- 神经网络架构（V5 6L/256d）、8 源梯度稳定化、RNETv220 双端算子逐位对齐、CUDA Graph + SHM 多管线推理、`HybridMuonAdamW` + `ModelEma`、列式 mmap 缓存、以及纯在线 SPO/PPO 的核心数学（GAE、特权 Critic 剥离、多页/前缀条件重放、`is_online` 隔离、PFSP 联赛、搜索重分析与快照蒸馏）**均已无重大缺陷**。
- 本次审阅查出的问题**全部是 264–267 号近期改动落地时留下的 6 处局部精确回归/遗漏**（总修改量约 40–60 行代码，零新增抽象层）：
  - **2 个 P0**（均为 267 P0-2 将 Stage 5 迁至 `OmegaHistoryPilot` 时引入的回归）：1 处首局落盘必崩异常，1 处 Stage 5 丢失换牌/抉择样本。
  - **4 个 P1**（分别来自 264/265/266/267 的小遗漏）：1 处敌方重复手牌 IS-MCTS 树边分裂、1 处 Exploiter 二阶段漏传 `firstBlock`、1 处 PPO 极小尾批单步 KL 尖峰误杀后续整轮 Actor、1 处 SIMD 热路径 `new byte[actN * actN]` 堆分配。

| 评估维度 | 当前评分 | 满分差距归因（仅计实证 BUG，不含已接受权衡） |
|---|---:|---|
| **1. 神经网络架构与数值稳定性**（`omega_core.py` / `omega_optim.py`） | **10.0 / 10** | V5 主干、分桶 SDPA AST、STE 槽位投影、2 层 5-bit `ActionSetBlock`、残差特权 Critic、Muon/EMA 均干净稳健，无训练阻断项 |
| **2. 跨语言推理与吞吐底座**（`OmegaInference.cs` / `OmegaSharedPayload.cs` / CUDA 守护进程） | **9.6 / 10** | RNETv220 算子对齐、CUDA Graph/SHM 并发与无死锁背压全部无错；仅 266 P1-4 #2 引入的 `new byte[actN * actN]` 需迁入 `ThreadScratch` 恢复零堆分配 |
| **3. 战争迷雾与状态/动作编码**（`OmegaEncoder.cs`） | **9.9 / 10** | 64×56 实体、动态 K×28 动作、核心战争迷雾与留出卡隔离完备；仅 `EncodePendingChoice` 对 tracker 已知未揭示敌方手牌有一处极窄边角 |
| **4. 课程训练与 Stage 5 自对弈**（`train_omega.py` / `OmegaTrainingPipeline.cs` / `OmegaHistoryPilot.cs`） | **7.2 / 10** | **存在 2 个 267 施工 P0 回归**：Stage 5 自对弈写入非空 `SearchWdl` 在首局落盘必崩；迁至 `OmegaHistoryPilot` 后不再向 `trajectorySink` 记录换牌与结算抉择；另含 1 处 265 敌方规范键未去重导致的树边分裂 |
| **5. 在线 SPO/PPO 与联赛机制**（`train_policy_ppo.py` / `OmegaOnPolicyTrajectory.cs` / `pfsp_league.py` / `train_exploiter.py`） | **9.4 / 10** | 核心 SPO/PPO/GAE/PFSP 数学与在线采集干净；仅余 2 处小遗漏：Exploiter 二阶段评估漏传 `firstBlock`、PPO 极小尾批单步 KL 尖峰可跨 Epoch 取消整轮 Actor 更新 |
| **6. 数据管线、搜索重分析与蒸馏**（`training_columns.py` / `search_reanalysis.py` / `distill_snapshot_pool.py`） | **10.0 / 10** | 列式 mmap 缓存、双缓冲预取、增量粒子重分析与快照集成蒸馏均无缺陷 |
| **综合评分** | **9.35 / 10** | **修完下文 2 个 P0 + 4 个 P1（总计 ~50 行改动）后即达满分就绪态，直接封板开训** |

---

## 二、P0 阻断问题（2 项，均为 267 P0-2 施工新回归，必须修复）

### P0-1：Stage 5 自对弈写入非空 `SearchWdl`，首局落盘即确定性崩溃

- **代码定位**：
  - `tools/decksearch/Omega/OmegaTrainingPipeline.cs:2140-2176`（`CollectGumbelSelfPlayStreaming`）
  - `tools/decksearch/Omega/OmegaHistoryPilot.cs:477, 1054-1055, 1070-1081`（`RecordSearchTrajectoryStep`）
  - `tools/decksearch/Omega/GumbelSearchPilot.cs:100-105`（`TrajectorySerializer.AppendMatchSteps`）
- **根因分析**：
  - `267 P0-2` 将 Stage 5 自对弈的 `a0` / `a1` 统一迁移至 `OmegaHistoryPilot(..., trajectorySink: steps)`。
  - `OmegaHistoryPilot.RecordSearchTrajectoryStep` 在向 `_trajectorySink` 写入主阶段搜索轨迹时，传入了非空的 `SearchWdl: wdl`（line 1080）。
  - 完整对局结束（`winner is 0 or 1 or -2`）后，`shards.Commit(episode, seed, steps, winner)` 调用 `TrajectorySerializer.AppendMatchSteps`。此时 `outcomeKnown == true` 且 `step.SearchWdl` 非空，无条件抛出异常：
    ```csharp
    if (step.SearchWdl is { } search)
    {
        if (outcomeKnown || step.Source != LabelSource.Search)
            throw new InvalidDataException("Search WDL requires a masked search root.");
    ```
  - 即使跳过该异常，line 104 也会用 `search` 覆盖掉已回填的 4 维 KataGo `PublicTransition` 辅助目标。`SearchWdl` 仅用于 `OmegaSearchReanalysis` 的截断重分析根（`winner: -1, allowTruncated: true`），绝不应出现在完整终局自对弈轨迹中。
- **具体修复方案（~5 行）**：
  1. 修改 `OmegaHistoryPilot.RecordSearchTrajectoryStep`，固定传 `SearchWdl: null`，并增加 `LabelSource source = LabelSource.Search` 参数：
     ```csharp
     private void RecordSearchTrajectoryStep(BattleState state, int viewer, PublicHandTracker tracker,
         EncodedObservation[] pages, float[] targetPolicy, LabelSource source = LabelSource.Search)
     {
         ...
         _trajectorySink.Add(new TrajectoryStepRecord(
             viewer, state.TurnNumber, state.Players[viewer].Leader.Life / 20f,
             state.Players[1 - viewer].Leader.Life / 20f, 0, merged, targetPolicy, bag, slots,
             Source: source, RootBudget: _simulationBudget, SearchWdl: null));
     }
     ```
  2. 精确斩杀验证器命中分支（`OmegaHistoryPilot.cs:477`）调用时传入 `LabelSource.SampledLethal`。

---

### P0-2：Stage 5 自对弈迁至 `OmegaHistoryPilot` 后，完全不记录换牌（`PhaseFlag=1`）与结算抉择（`PhaseFlag=2`）样本

- **代码定位**：
  - `tools/decksearch/Omega/OmegaTrainingPipeline.cs:2140-2162`
  - `tools/decksearch/Omega/OmegaHistoryPilot.cs:235-263`（`SampleMulliganAsync`）、`268-344`（`ChoosePendingAsync`）
- **根因分析**：
  - 原 `GumbelSearchPilot` 会把换牌（`PhaseFlag=1`）和结算抉择（`PhaseFlag=2`）步骤写入 `trajectorySink`。
  - 迁至 `OmegaHistoryPilot` 后，`CollectGumbelSelfPlayStreaming` 设置了 `recordFromTeacherP0: false, recordFromTeacherP1: false`，而 `OmegaHistoryPilot` 只在主阶段 `RecordSearchTrajectoryStep` 写入 `_trajectorySink`；`SampleMulliganAsync` 和 `ChoosePendingAsync` 仅写入在线 PPO 的 `_onPolicyLog`（课程自对弈中为 `null`）。
  - 结果是 Stage 5 自对弈产出的全部 `OTRAJ008` 分片中，换牌与结算抉择样本数为 **0**，导致这两类策略头在 Stage 5 多代迭代中完全脱离自对弈监督（只能靠极少量 DAgger 回放兜底）。
- **具体修复方案（~15 行，不引入新搜索复杂度）**：
  - 在 `OmegaHistoryPilot` 中，当 `_trajectorySink != null && _simulationBudget > 0` 时：
    - 在 `SampleMulliganAsync` 与 `ChoosePendingAsync` 末尾，将当前编码观测 `obs` 写入 `_trajectorySink`，但**明确设 `PolicyTargetValid: false`（`Source: LabelSource.Fallback`, `TargetPolicy: null`, `SearchWdl: null`）**，仅记录真实终局 WDL 与对手信念真值（`CaptureGroundTruthForBelief`），绝不用 0-搜索裸网输出伪造策略标签；
    - 这样既严格遵守“无搜索不造假策略标签”的防毒原则，又让 Stage 5 自对弈在换牌与结算抉择盘面上持续校准 WDL 与对手信念（换牌/抉择的策略进化则由紧随其后的在线 SPO/PPO 阶段原生驱动）。

---

## 三、P1 高性价比精准修复（4 项，均为 264–266 施工遗漏，总改动 < 40 行）

### P1-1：`OmegaHistoryPilot` 敌方回合 `HistoryNode` 未对重复手牌的规范动作键去重（265 §3.2 #7 遗漏）

- **代码定位**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:79-102, 108-138, 1565-1617`
- **根因分析**：
  - `265 §3.2 #7` 正确地引入 `CanonicalOpponentActionKey` 将敌方暗手主体归一化为 `subjId = -2` 以消除跨世界碎片化。
  - 但当敌方手牌持有 2–3 张同名同费卡时，`Arena.SmartLegalActions` 会返回多条不同 `EntityId` 的合法动作，它们映射为**同一个规范键**。
  - `HistoryNode` 构造函数未去重，保留了所有重复槽位 `i1, i2, ...`，而 `_actionIndex.TryAdd(key, i)` 仅指向首槽 `i1`。在 `SelectPuctAction`（lines 1581–1615）中遍历 `0..ActionKeys.Length` 会导致：
    1. `priorSum` 将同名卡先验质量重复累加 2–3 倍；
    2. `Visits` / `ValueSum` / `VirtualInFlight` / `Availability` 分裂到多条重复边；
    3. `AddActionPriors`（line 134）只更新 `_actionIndex[key] == i1`，次槽 `i2` 永远保留首个决定化世界的冻结 `RawLogits[i2]` 且因 `Visits[i2]==0` 被反复误探。
- **具体修复方案**：
  - 在 `HistoryNode` 构造（`dynamicActions == true`）与 `AddActionPriors` 中，先按规范键将当前世界的重复 `(key, logit)` 用 `logsumexp` 合并去重（等价于同名卡出牌概率求和），确保每个规范键严格对应唯一 1 条树边。

---

### P1-2：`train_exploiter.py` 二阶段评估漏传 `firstBlock`，128 局仍遗漏 43%（12/28）职业对阵格（264 §3.2.4 遗漏）

- **代码定位**：`tools/reshadow_omega/train_exploiter.py:259-269, 302-313`（对照 `OmegaEvaluationProtocol.cs:57-59`）
- **根因分析**：
  - `OmegaEvaluationProtocol.BuildSchedule` 按 `(firstBlock + i) % 28` 分配职业格。
  - `264 §3.2.4` 新增了第二阶段追加 16 块（64 局）评估，但 `_run_eval_stage` 未写入 `"firstBlock"`（默认 `0`）。导致两阶段重复测试 `cells[0..15]`，完全遗漏 `cells[16..27]`，使 Exploiter 准入判定和 PFSP 初始胜率偏置到前 16 个职业对阵。
- **具体修复方案（3 行）**：
  - `_run_eval_stage` 增加 `first_block: int = 0` 并写入 `config["schedule"]["firstBlock"] = first_block`；Stage 1 传 `first_block=0`，Stage 2 传 `first_block=base_blocks`（共用 `args.seed + 99991` 无缝覆盖全部 28 职业格）。

---

### P1-3：`train_policy_ppo.py` 极小尾批单步 KL 尖峰可跨 Epoch 取消后续整轮 Actor 更新（264 §3.2.3 + 267 P1-5 副作用）

- **代码定位**：`tools/reshadow_omega/train_policy_ppo.py:1386-1392, 1973-1986, 2717-2720`
- **根因分析**：
  - 3 桶分批逻辑将普通/结构化/宽动作 3 个桶的不满批 `tail_chunks` 统一放到 epoch 末尾，因此最后 1–3 个 minibatch 可能只有 1–4 条决策（且集中于方差更高的换牌/抉择/宽动作样本）。
  - Line 1976 的单批尖峰熔断 `cur_kl > 2.5 * target_kl` 未校验本批有效决策数。若 Epoch 1 末尾一个 2 条决策的尾批出现随机尖峰，会置 `actor_stopped = True`、衰减 `kl_lr_scale *= 0.85`，并通过 `actor_stopped_carry = True` **跳过整个 Epoch 2 的全部 Actor 更新**。
- **具体修复方案（2 行）**：
  - 为单批尖峰分支增加最小有效样本门限 `action_denom >= max(16, batch_size // 4)`：
    ```python
    if target_kl is not None and target_kl > 0.0 and (
        (batches >= 3 and ema_kl_val > target_kl)
        or (action_denom >= max(16, batch_size // 4) and cur_kl > 2.5 * target_kl)
    ):
    ```
  - 极小尾批仍正常参与 `ema_kl_val` 平滑更新，避免单批噪声一票否决整轮训练。

---

### P1-4：`NativeSimdInferencer.Evaluate` 热路径每步堆分配 `new byte[actN * actN]`（266 P1-4 #2 遗漏）

- **代码定位**：`tools/decksearch/Omega/OmegaInference.cs:1082`（对照 `ThreadScratch.EnsureActionCapacity` lines 208-218）
- **根因分析**：
  - `266 P1-4 #2` 将 5-bit 动作关系键提到 2×4 循环外预计算，但在 line 1082 直接写了 `var actRelKeys = new byte[actN * actN];`。
  - 常规 64 动作每次堆分配 4 KB，宽动作 SIMD 回退（`actN >= 292`，最高 4096）每次直接进入 85 KB+ LOH（最高 16 MB/次），引发 Gen2 GC 停顿。
- **具体修复方案（5 行）**：
  - 在 `ThreadScratch` 中新增 `public byte[] ActRelKeys = [];`，在 `EnsureActionCapacity(int actN, int d)` 中按 `actN * actN` 扩容复用，恢复 `Evaluate` 真正的零堆分配热路径。

---

## 四、极窄边界项（不阻断开训，可不改或顺手 2 行带走）

以下 3 项完全不影响默认 V5 正式训练主路径，**绝不因此推迟开训**：

1. **`OmegaEncoder.cs:1132-1135, 1170-1190`**：`EncodePendingChoice` 将 `foeKnownEntityIds.Contains(ent.EntityId)` 归入 `isVisibleToViewer`，使针对“tracker 已知但 `!IsRevealed` 敌方手牌”的 `SelectTarget` 读取了实时 `Ward`（及 64 槽溢出时的实时费用/攻血），略偏离 `EncodeCommonTokens` 的纯静态 `CardDef` 规则。
2. **`OmegaInference.cs:1814, 1841`**：`CudaTcpBatchClient` 构造未解析 `OMEGA_CUDA_PIPELINES`（仅 `EnsureWorkerStarted` 局部解析），但实际主路径 `ManagedCudaInferencer` 已预先解析，训练不受影响。
3. **`omega_core.py:192-196, 1651-1657`**：`SymbolicAstEncoder` 未注册 `semantic_mode_id` 缓冲，仅影响 `--semantics id / text` 消融检查点重载（默认 `legacy / ordered` 训练不受影响）。

---

## 五、终结审阅地狱：修完这 6 项立刻开训

1. **修完上述 P0-1、P0-2（必须，防 Stage 5 崩溃与样本断层）及 P1-1 ~ P1-4（总改动 ~50 行，约 20 分钟完成）**。
2. 跑一次 C# Release 构建 + `--omega-contract-test` + Python 单测确认通过。
3. **停止一切代码审阅，直接启动 V5 正式大规模训练**（Stage 4-BC → DAgger → Stage 5 → 在线 SPO/PPO 长训）。在拿到真实 V5 长训胜率曲线与败因分布前，不再开第 69 次审阅。

---

## 六、与近 8 篇审阅文档（260–267）防反复横跳交叉核对表

完成初稿后通读了 `260`–`267` 全部 8 篇历史审阅文档，主动拦截并撤回 **2 处**反复横跳项，并确认其余 **6 项**均为单调向前修复近期施工回归：

| 核对点 | 近 8 篇文档演进轨迹（260–267） | 本文（268）最终裁定（零反复横跳） |
|---|---|---|
| **1. `OmegaOnPolicyTrajectory.cs:748` 局中即刻 `closePool.Store`** | `265 §3.3 #11` 刻意改为局中即刻入池消除首波 64–96 局续局真空；`266 P0-5` 补齐抓拍时留出卡检查；`267 §七 #5` 明确禁止退回局末延迟写入 | **已从初稿 P1 彻底撤回**：绝不改回 `captures.Add` 局末延迟入池（若想整洁仅顺手删掉空 `captures` 死变量即可） |
| **2. `OmegaOnPolicyTrajectory.cs:488-499` 启动期 `Parallel.For` 预热残局前缀** | `264 §3.1.5` & `266 P1-4 #3` 刻意在启动期限并发预热还原，避免失败死槽污染采样权重与开局阻塞 ThreadPool | **已从初稿彻底撤回**：维持现有启动预热设计，不退回纯懒加载 |
| **3. `OmegaHistoryPilot` Stage 5 写入 `SearchWdl` 崩溃 & 缺换牌/抉择样本** | `267 P0-2` 刚将 Stage 5 自对弈迁至 `OmegaHistoryPilot` | **保留为 P0-1 / P0-2**：属于 `267 P0-2` 施工引入的新回归，向前修补 `SearchWdl: null` 与写入 `PolicyTargetValid: false` 的换牌/抉择观测，绝不退回 `GumbelSearchPilot` |
| **4. `OmegaHistoryPilot` 敌方重复手牌规范键未去重** | `265 §3.2 #7` 刚引入无 `EntityId` 的 `CanonicalOpponentActionKey` | **保留为 P1-1**：向前在 `HistoryNode` 补齐按规范键 `logsumexp` 去重，绝不退回带 `EntityId` 的碎片化键 |
| **5. `train_exploiter.py` Stage 2 漏传 `firstBlock`** | `264 §3.2.4` 新增二阶段追加 16 块评估 | **保留为 P1-2**：向前补传 `firstBlock: base_blocks`，让 32 块完整覆盖 28 职业格 |
| **6. `NativeSimdInferencer` `new byte[actN * actN]` 堆分配** | `266 P1-4 #2` 将 5-bit 动作关系键提到循环外预计算 | **保留为 P1-4**：向前迁入 `ThreadScratch.ActRelKeys` 复用，保留预计算加速同时消除 LOH 分配 |
| **7. `train_policy_ppo.py` 极小尾批单步 KL 尖峰** | `264 §3.2.3` + `267 P1-5` 将 3 桶尾块固定排在 epoch 末尾 | **保留为 P1-3**：向前为 `cur_kl > 2.5 * target_kl` 加最小有效决策数门限，保留 3 桶分批与尾块对齐 |
| **8. `ModelEma.update(valid=Tensor)` 的 `torch.where` 分支** | `261 §2.2` / `264–267` 多次确认严禁改回裸 `_foreach_lerp_`（`0.0 * NaN = NaN`） | **已拦截不写入**：保持现有 NaN-safe 实现，且当前训练主路径均传 `valid=None` 不触发该分支 |
