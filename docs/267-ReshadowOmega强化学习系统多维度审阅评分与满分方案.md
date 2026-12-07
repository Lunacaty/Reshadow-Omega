# 267 · Reshadow-Omega 强化学习系统多维度审阅评分与满分方案（259–266 交叉防反复修订版）

> **审阅范围**：`tools/reshadow_omega/`（`omega_core.py`、`omega_optim.py`、`train_omega.py`、`train_policy_ppo.py`、`distill_snapshot_pool.py`、`training_columns.py`、`pfsp_league.py`、`train_exploiter.py`、`search_reanalysis.py`、`run_v2_ppo_sprint.py`）与 `tools/decksearch/Omega/`（`OmegaEncoder.cs`、`OmegaInference.cs`、`GumbelSearchPilot.cs`、`OmegaHistoryPilot.cs`、`OmegaOnPolicyTrajectory.cs`、`OmegaTrainingPipeline.cs`、`OpponentRosterBelief.cs`、`OmegaSearchReanalysis.cs`）。
>
> **交叉防反复核对**：先基于当前源码独立完成初稿，再逐一通读近 8 篇历史审阅文档（**259–266 号**），主动拦截并撤回/修正了 **5 处**潜在反复横跳项（详见文末核对表）。
>
> **审阅原则**：
> 1. 既有权重、契约与架构不作为历史包袱，仅以**训练效果上限、收敛稳定性、训练/推理吞吐与真实 BUG**为唯一标尺。
> 2. **拒绝硬编 BUG、拒绝项目臃肿**：不增加校验器、历史档案、监控报表或“训练成功后才用得上”的外围设施；已经扎实过关的模块明确给出高分并禁止重复折腾。
> 3. 明确区分 **“开训前必改（直接影响棋力/吞吐/崩溃的少量精准项）”** 与 **“首轮基线跑出后再看”**，目标是**彻底结束第 67 次审阅、立刻进入实质训练**。

---

## 一、总体结论与多维度评分

先说结论：**Reshadow-Omega V5（`RNETv220`）的神经网络架构、优化器、列式数据管线、SIMD/CUDA 推理对齐与 SPO/PPO 核心数学已经相当成熟，不存在需要推翻重做的底层硬伤，完全不应该继续无限期推迟训练。**

当前真正拖累实战棋力（尤其是 Gate-5A 落后于 4-ply 集束教师）和训练吞吐的，不是模型主干，而是**集中在搜索侧与少量数据/同步路径上的 7 个具体、可快速定位的短板**。修完 P0/P1 精准项（总改动量可控、不引入新抽象层）后，应**立刻封板开训**，用真实训练曲线而非纸面审阅来驱动后续迭代。

| 评估维度 | 当前评分 | 满分差距核心归因 | 是否阻塞开训 |
|---|---:|---|---|
| **1. 神经网络架构与数值稳定性**（AST / Belief / Transformer / ActionSetBlock / 特权 Critic） | **9.3 / 10** | V5 主干、8 处梯度爆炸根治、残差特权 Critic、分桶 SDPA AST 均已扎实落地；仅余共享主干在 Muon 下的多任务梯度竞争待实测观察 | 否 |
| **2. 状态与动作编码完备性**（战争迷雾 / SV2 规则覆盖 / 推演一致性） | **8.5 / 10** | 战争迷雾隔离严格、C#/Python 逐算子对齐；但 `EncodeStateOnly` 漏算主战者减伤/上限、缺少 `free_super_evolve`、主战者护盾压缩为 1 bit、`SelectMode` 非衍生分支硬编码常量 | 部分（P1 项小改即补齐） |
| **3. 搜索算法与实战棋力**（Gumbel / IS-MCTS / 斩杀验证 / 信念过滤） | **7.7 / 10** | **当前最大短板**：`OmegaHistoryPilot` `useAutoregressiveChoice=false` 强制选满 `MaxSelect`（实锤 BUG）；缺少精确斩杀验证与换牌/抉择搜索；训练用 `GumbelSearchPilot` 与评估用 `OmegaHistoryPilot` 割裂；`N=32` 首轮 1-ply 单世界淘汰过浅 | **是（P0）** |
| **4. 在线 RL 算法与联赛机制**（SPO/PPO / GAE / EMA 磁体 / PFSP / 重分析） | **8.9 / 10** | SPO/PPO 数学、前缀条件多步抉择、特权 Critic 隔离、PFSP 层级收缩均很强；仅余 `ema_td` 强制单动作步残留硬 `one_hot` 与缺平滑、`actor_stopped` 稀释部分日志指标 | 部分（P1 小修） |
| **5. 课程训练、优化器与蒸馏管线**（BC / DAgger / Stage 5 / Muon / EMA / 蒸馏） | **8.9 / 10** | `HybridMuonAdamW`、`ModelEma`、`training_columns.py` 工程极佳；但 `distill_snapshot_pool.py` 存在 `prefix_conditioned=False` 崩溃 BUG 与槽位压缩死代码 | **是（P0 崩溃）** |
| **6. 训练与推理吞吐效率**（CUDA Graph / SHM / SIMD / 异步同步） | **8.6 / 10** | SIMD AVX2 与 CUDA Graph/SHM 底座强；但在线采集错用 `OmegaOutput.Full`（10×–18× 载荷浪费）、重分析增量粒子过滤从未真正增量生效、单页换牌/抉择未单独分桶导致主阶段批中途同步 | **是（P1 高收益）** |
| **综合评分** | **8.65 / 10** | **已具备开训底座；修完下方 P0+P1 共 7 项后预计可达 9.5+，应直接进入大规模训练** | — |

---

## 二、已经扎实过关、禁止重复折腾的模块

在列问题前，先明确哪些模块经逐行核验已经达到工业级水准，**后续审阅不应再反复翻炒**：

1. **`omega_core.py` V5 架构与数值稳定性**：长度分桶原生 SDPA AST、前 2 层连续关系偏置 + 后 4 层纯布尔 FlashAttention2、2 层宽 FFN 5-bit 双向 `ActionSetBlock`、`act_in_norm` + `30*tanh` 软截断、无梯度 3 轮水填充 STE 槽位投影 + 原始 `log_softmax` 监督、残差化独立特权 Critic，结构清晰且无隐藏泄露。
2. **`omega_optim.py`（Muon + AdamW + EMA）**：按形状分桶的批量 Newton-Schulz、Q/K/V 分块正交化、spectral muP 缩放、`<=512` 矩阵 FP32 正交化、NaN 安全动量更新、EMA 共享不可变静态缓冲。
3. **`training_columns.py`**：原子写入列式 mmap 缓存、紧致原生 dtype 传输（`u1`/`i2` 进 GPU 再转型省 4×–8× PCIe 带宽）、`DoubleBufferedBatches` 双缓冲预取、`OnlineColumnarView` 零复制切分。
4. **C# `NativeSimdInferencer`（`RNETv220`）与 `CudaTcpBatchClient`**：逐算子与 Python V5 对齐（含 `DamageCap` 反解、`cannot_destroy` 仅防必杀、超进化仅行动方免伤、5 阶多项式向量 Exp/SiLU、共享内存零拷贝 IPC 与无死锁背压）。
5. **在线 PPO 核心数学与 PFSP 联赛**：$C^1$ Huberized SPO、温度缩放 $T$/$T^2$ 一致性、Schulman $k_3$ KL、回合内无衰减 GAE、特权 Critic 独立优化器与 EV 回退保护、PFSP 层级贝叶斯收缩与无放回采样。

---

## 三、各维度达到满分的精准修复与补充方案

> 按 **P0（直接影响棋力/崩溃，开训前必修）→ P1（直接提升吞吐/训练信号，低成本高收益）→ P2（首轮基线后再决定，不阻塞开训）** 排序。

### P0-1：修复 `OmegaHistoryPilot` 在 `useAutoregressiveChoice=false` 时强制选满 `MaxSelect` 的 BUG（维度 3）

- **实证位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:255, 273-277`，调用点 `OmegaTrainingPipeline.cs:985, 998, 1012, 1024`。
- **问题根因**：
  ```csharp
  int maximum = Math.Min(prompt.MaxSelect, candidates.Length);
  ...
  int targetCount = _useAutoregressiveChoice ? maximum : Math.Max(prompt.MinSelect, Math.Min(maximum, candidates.Length));
  ```
  由于 `maximum <= candidates.Length` 且 `prompt.MinSelect <= maximum`，当 `_useAutoregressiveChoice == false` 时，`targetCount` **恒等于 `maximum`** 且 `mayStop` 恒为 `false`。而 Gate-5A、Gate-5B、Ablation 2/3 全部以 `useAutoregressiveChoice: false` 构造 `OmegaHistoryPilot`。这意味着所有“至多选择 N 个”（`MinSelect < MaxSelect`，如至多弃牌、可选目标、可选负面效果）的结算抉择，评估驾驶员都会被迫选满 `MaxSelect`，白白送节奏甚至自残。
- **具体修复方案（严守 `262 P0-4` 结论，不对未训练 `KindStopChoice` 的 Stage 4/5 权重硬开自回归）**：
  - **保留** `OmegaTrainingPipeline.cs` 对 Stage 4/5 课程权重使用 `useAutoregressiveChoice: false`（避免 OOD 随机触发未训练的 `KindStopChoice`）；仅对经过 OTRAJ009 在线 PPO 训练的权重开启 `useAutoregressiveChoice: true`。
  - **直接修复 `OmegaHistoryPilot.cs:273` 非自回归分支**：参照 `GumbelSearchPilot.cs:707-710`，当 `!_useAutoregressiveChoice && prompt.MinSelect < maximum` 时，超过 `prompt.MinSelect` 后仅继续选择概率高于阈值（如 `p > 0.85f / candidates.Length`）的候选（或对非 `SelectTarget` 类可选提示默认停在 `prompt.MinSelect`），彻底消除强制选满 `MaxSelect` 的 BUG。

---

### P0-2：补齐 Gate-5A 实战搜索短板并消除训练/评估搜索割裂（维度 3）

- **实证位置**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs:983-1024, 2139-2155`、`OmegaHistoryPilot.cs:209-295, 422-436`、`GumbelSearchPilot.cs:438-552, 844-861, 1113-1596`。
- **问题根因**（直接解释为何历史基线 Gate-5A `ReshadowZero` vs 集束教师仅 `38.4%`）：
  1. **`OmegaHistoryPilot` 缺少精确斩杀验证器与 rollout 立即斩杀快捷路径**：`GumbelSearchPilot` 具备 `TryFindExactEngineTerminalWinAsync`（AST 剪枝 + 8 世界确定性验证）和 `TrySelectImmediateBoardLethalAction`，但 `OmegaHistoryPilot` 两者皆无，连简单多步直伤/进化斩杀都可能因 `N=32` 预算耗尽而漏斩。
  2. **`OmegaHistoryPilot` 在换牌与结算抉择上是 0-搜索裸网**：面对 4-ply 集束教师，关键起手换牌和复杂 `PendingChoice` 没有任何前瞻推演。
  3. **训练与评估搜索器割裂**：Stage 5 自对弈用 `GumbelSearchPilot`（本质是 1-ply 贪心 rollout，深度 0 之后无树展开，无法发现非斩杀的 2–3 步组合技），评估却切到 `OmegaHistoryPilot`（IS-MCTS，且评估时未接 `OpponentRosterBelief`）。
  4. **`N=32` 下首轮淘汰过于草率**：`OmegaHistoryPilot.cs:422-436` 在 `N=32` 时取 `maxM=8, rounds=3`，第 0 轮 `visitsPerCand = Max(1, 32/(3*8)) = 1`，每个候选仅跑 **1 次 1-ply 单世界采样** 就直接淘汰一半，噪声极大；最终留下的 2 个动作也只分到约 10 次访问。
- **具体修复方案**：
  1. **给 `OmegaHistoryPilot.ChooseActionIndexAsync` 接入 `GumbelSearchPilot` 现成的精确斩杀验证器**：在主阶段进入 IS-MCTS 循环前，若 `_simulationBudget > 0 && !runner.IsWaitingForInput`，直接复用 `GumbelSearchPilot.TryFindExactEngineTerminalWinAsync`（零重复开发，立竿见影消除错斩）；并在 `CompleteOwnTurnTailsAsync` 中复用 `TrySelectImmediateBoardLethalAction`。
  2. **优化小预算（`N <= 32`）的候选宽度（保留 `262 P0-4` 对 `N >= 64` 的 `maxM=8` 与 `_fastLeafEval=true`）**：仅对 `budget <= 32` 将 `maxM` 进一步收紧为 `Clamp(budget / 8, 2, 4)`（`N >= 64` 继续维持 `Clamp(budget / 4, 2, 8)`）。在 `N=32` 时 `maxM=4, rounds=2`：第 0 轮每候选获得 **4 次访问**（可跨越多个随机世界并下探 2–3 步），第 1 轮前 2 候选各获 **8 次访问**（总计 12 次/候选），大幅降低单世界噪声淘汰率。
  3. **统一 Stage 5 自对弈与评估的搜索后端**：Stage 5 自对弈优先使用接入斩杀验证后的 `OmegaHistoryPilot`（或至少在 `N >= 32` 时启用多步树搜索），确保自对弈能发现 2–3 步非斩杀战术连段，且蒸馏目标分布与最终评估完全同构。

---

### P0-3：修复 `distill_snapshot_pool.py` 在 `prefix_conditioned=False` 时的张量拼接崩溃（维度 5）

- **实证位置**：`tools/reshadow_omega/distill_snapshot_pool.py:58, 166, 220-241, 324-335`。
- **问题根因**：当结构化样本（换牌/抉择）的 `prefix_conditioned=False` 时，`_decision_support` 返回形状 `[K, A]` 的 `support`，但 `_batched_special_outputs` 走 `paged_actions` 返回 `[1, A]` 的 `policy`。`_special_batch_loss` 按 `(tuple(support.shape), slots_dim)` 分组拼接时，当同组样本数 `G >= 2`，`support` 变为 `[G*K, A]` 而 `policy` 变为 `[G, A]`，进入 `_distill_loss` 第 166 行 `masked_fill(~support, -1e9)` 直接抛 `RuntimeError`。
- **具体修复方案**：
  - 在 `_special_batch_loss` 拼接 `outputs[i][0]` 前，若 `out_pol.shape[0] == 1` 且 `support_i.shape[0] > 1`，显式 `out_pol.expand(support_i.shape[0], -1)`（与 `ensemble_teacher_targets` 第 128 行语义保持一致）；同时在 `groups` 键中无需额外拆组，一行代码根治。

---

### P1-1：在线采集将 `OmegaOutput.Full` 改为 `OmegaOutput.PolicyValue`，砍掉 10×–18× 通信与 GPU 开销（维度 6）

- **实证位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:224-225, 265-266, 388`、`OmegaInference.cs:2314-2318`、`omega_core.py:1858-1859, 1941`。
- **问题根因**：在线 PPO 采集（`_simulationBudget == 0 && _onPolicyLog != null`）在换牌、抉择和主阶段全部请求 `OmegaOutput.Full`，每次返回 `3 + maxAct + numCards + 2*64` 个 float（约 700–1200 个 float）并触发 GPU 端全量槽位 scatter；但 `OmegaHistoryPilot` 仅读取 `RawLogits` 和 `WinScore`（第 978–982 行），其余 90%+ 载荷被直接丢弃。而 `OmegaOutput.PolicyValue`（协议 `OMG9`）已经在 C# 和 Python 两端完整实现，只返回 `3 + maxAct` 个 float。
- **具体修复方案**：
  - 将 `OmegaHistoryPilot.cs:224-225, 265-266, 388` 三处改为：
    - `_simulationBudget > 0` → `OmegaOutput.Full`（搜索需要信念后验）；
    - `_simulationBudget == 0 && _onPolicyLog != null` → `OmegaOutput.PolicyValue`；
    - `_simulationBudget == 0 && _onPolicyLog == null` → `OmegaOutput.Policy`。
  - 改动仅 3 行，零契约变化，直接大幅降低在线自博弈的 SHM/TCP 带宽、CPU 反序列化与 GPU 输出拷贝耗时。

---

### P1-2：修复 `OmegaSearchReanalysis` 增量粒子过滤从未真正增量运行的问题（维度 3 & 6）

- **实证位置**：`tools/decksearch/Omega/OmegaSearchReanalysis.cs:45-78`、`OpponentRosterBelief.cs:211-237`。
- **问题根因**：`OmegaSearchReanalysis` 专门按 `(Lineage, MatchSeed, FirstPlayer)` 分组并按 `Events.Length` 升序排列前缀，意图复用 `IncrementalFilter`。但第 61 行每次都调用 `OmegaClosePrefixes.Restore(...)` 创建全新的 `PublicHandTracker` 实例，导致 `OpponentRosterBelief.IncrementalFilter.UpdateAsync:211` 的 `ReferenceEquals(_tracker, tracker)` **恒为 `false`**，每次都回退到 `ConditionParticlesAsync` 从第 0 个事件重放整局历史。
- **具体修复方案**：
  - 在 `OmegaSearchReanalysis.cs` 对同一 `(Lineage, MatchSeed, FirstPlayer)` 分组维护单一 `MatchRunner` + `PublicHandTracker` 实例：首个前缀正常 `Restore`，后续前缀只增量回放 `prevEventCount .. curEventCount` 的差量事件（若事件前缀不匹配再回退完整 `Restore`）。这样既省去大量重复引擎回放，又真正激活 32 粒子增量过滤。

---

### P1-3：补齐 `OmegaEncoder` 4 处高价值特征缺口（维度 2）

- **实证位置**：`tools/decksearch/Omega/OmegaEncoder.cs:93-111, 425-428, 891-903, 1037-1053, 1360-1376, 1542-1593, 2042`。
- **具体问题与修复方案**：
  1. **`EncodeStateOnly` 补齐主战者减伤/伤害上限计算**：第 899 行调用 `EncodeCommonTokens` 时未传 `boardThreat`，导致第 1547 行计算 `feats[38]`（可见场面斩杀率）时漏掉了 `EffectiveFaceDamage`（`foeDamageMods` + `foeLeaderCap`），造成训练主阶段观测与搜索叶估值观测口径不一致。修复：将 `EffectiveFaceDamage` 抽为公共辅助方法，在 `EncodeCommonTokens` 内部统一调用。
  2. **补齐 `free_super_evolve` 编码**：`SchemaIds` 与 `WriteVisibleEntityToken` 编码了 `free_evolve`（`feats[o + 47]`），却遗漏了 `free_super_evolve`（而 `GumbelSearchPilot.cs:1984` 明确依赖它）。可直接复用 `feats[o + 47]`（如 `0.5` 表示免费进化、`1.0` 表示免费超进化，或占用保留位）让策略头与价值头能准确识别 0 SEP 超进化。
  3. **拆解主战者减伤/上限特征（避免 1 bit 混叠）**：`HasLeaderDamageProtection` 将全伤害免疫、交战免疫、`DamageCap`、固定减伤全部压成 1 bit（`feats[50]/feats[51]`），模型无法区分“免伤”和“单次伤害上限 3”。建议改为 2 个连续/分级信号（免疫标志 + `symlog` 化伤害上限/减伤值），无需大幅扩维。
  4. **`SelectMode` 非衍生分支用 `VmEval` 替代硬编码常量**：`AnalyzeModeBranch:1362, 1375` 对非常量伤害/回血表达式硬编码 `dv = 3 / rv = 3`，改为调用现有 `VmEval` 求当前真实数值，让增幅/连击/土印类模式抉择不再失明。

---

### P1-4：修复 `train_policy_ppo.py` 中 `ema_td` 强制步目标残留与 `actor_stopped` 统计污染（维度 4）

- **实证位置**：`tools/reshadow_omega/train_policy_ppo.py:1790-1806, 2004-2007, 2040-2056, 2146-2201`。
- **具体问题与修复方案（严守 `263 §4.3 / 264 §3.1.3 / 265 §五` 结论，保留复用当前 `model` 预计算价值、不退回 `ema.shadow` 离策略自举）**：
  1. **`ema_td` 模式 2 处向前补漏**：
     - **强制单动作步（`action_count <= 1`）**：`265 §3.2.5` 跳过这些步后，它们停留在初始硬 `one_hot`，在训练 WDL 头时与邻近步的软 TD($\lambda$) 目标混训。修复：在 backward 循环结束后，将强制单动作步的目标直接继承同局下一个自由步的 `g_pub`/`g_priv`（因无决策分支，真实价值期望严格等于下一自由步目标），既保持 `265` 无多余 $(1-\lambda)$ 衰减的初衷，又消除硬 0/1 噪声。
     - **补齐 2% 终局标签平滑**：对 `one_hot` 终局初始化应用与 `smoothed_wdl_cross_entropy` 一致的 `0.98/0.02` 对称平滑（对齐 `261 §3.4`），防止 `ema_td` 相比 `terminal` 出现过拟合尖峰。（注：训练初期仍按 `259/261` 共识默认使用 `terminal`。）
  2. **修复 `actor_stopped` 下的指标稀释**：第 2004 行改为 `if search_indices is not None and not actor_stopped:`；第 2040 行 `actor_metric_keys` 补入 `"belief"`, `"belief_slots"`, `"belief_count"`，确保早停后日志反映真实的 actor 阶段指标。

---

### P1-5：消除蒸馏槽位压缩死代码与 PPO 主阶段批中途同步（维度 5 & 6）

- **实证位置**：`tools/reshadow_omega/distill_snapshot_pool.py:195-197, 530, 537`、`train_policy_ppo.py:1366-1385, 1611-1614`。
- **具体问题与修复方案（严守 `259/262–266` 结论：保留 `train_omega.py` / `distill_snapshot_pool.py` 的 BF16 `is_finite.item()` 防护，不退回 `263 §6.1.6` GPU `selection_order` 路径）**：
  1. **`distill_snapshot_pool.py:530, 537` 槽位压缩死代码**：教师以 `training_mode=True` 输出 9 槽紧凑 logits（`value.shape[1] == 9`），而 `hidden.shape[1] == 64`，导致 `value.shape[1] == hidden.shape[1]` 恒为 `False`，整套槽位压缩从未触发，CPU RAM 白白存下 50%–80% 无效零槽。修复：直接利用教师返回的 `compact_active` 掩码按 `value[compact_active]` 压缩并保存索引，立省一半以上蒸馏缓存内存（仍保持 `bfloat16`/`float32`，严守 `259/264` 禁用 `float16` 截断暗知识）。
  2. **`train_policy_ppo.py:1366-1385` 将单页换牌/抉择（`special & ~wide`）单独分桶**：当前只把 `wide` 单独分桶，`special & ~wide` 混在几乎每个 128 行普通批中，导致每批都在第 1613 行触发 GPU `nonzero()` 同步，并在 Epoch 1 反复为 1–5 行 `special` 样本启动低占空比 `ema.shadow` 前向。向前优化：将 `special & ~wide` 像 `wide` 一样在 `bucket_batch_indices` 中单独成批（保留 `263 §6.1.6` 在 `special` 批内的 GPU 路径，不回退 CPU），使 85%–95% 的纯主阶段 batch 完全跳过 `single_rows` 分支与中途同步。

---

## 四、首轮基线跑出后再评估的 P2 观察项（严禁阻塞开训）

以下项目**有理论依据但高度依赖真实训练曲线**，绝不在没有大规模训练数据前盲改：

1. **共享主干在 Muon 正交化下的多任务梯度竞争**（`train_policy_ppo.py:1882-1893`）：在线 PPO 中策略梯度与 WDL/Aux/Belief/HL-Gauss 梯度求和后进入 Muon 正交化。开训后记录各损失项对 `blocks` 的梯度范数占比，仅当确实观察到辅助头压制策略提升时，再调低在线阶段的 `aux`/`belief` 权重或对辅助头采用 `detach` / 梯度缩放。
2. **R-NaD EMA 磁体半衰期**（`run_v2_ppo_sprint.py:584`）：`emaDecay=0.997` 在 256 局/轮下约 1–1.5 轮半衰。若在线冲刺出现 7 职业循环震荡，再将其提高至 `0.999` 或按总步数自适应设定。
3. **`OmegaOnPolicyTrajectory.cs:540-543, 748` 死代码 `captures` 列表清理**：`265 §3.3 #11` 刻意改为局中即刻 `closePool.Store` 消除首波续局冷启动真空，`266 P0-5` 删除了误写分支后仅剩空的 `captures` 声明与循环，顺手删掉死变量即可（**绝不退回局末延迟写入**）。
4. **`OmegaTrainingPipeline.cs:356, 880, 1205` 双开 CUDA 守护进程**：可改为复用 `ManagedCudaInferencer.UseOpponent` 单进程多模型，节省显存与启动时间。
5. **跨轮常驻 Python/CUDA 进程**（`run_v2_ppo_sprint.py`）：Windows 下每轮冷启 Python+CUDA 有固定开销，待确认单轮 256 局耗时占比后再决定是否常驻化。
6. **课程与自博弈数据规模**：历史记录中 Stage 4（720 局）/ DAgger（420 局）/ Stage 5（3×280 局）明显偏小，对 10.8M 参数模型而言严重欠拟合；开训时直接放大局数与训练步数，这比再改 10 轮代码收益大一个数量级。

---

## 五、明确不做的清单（反臃肿原则）

为了彻底跳出“无尽审阅地狱”，以下方向**本阶段一律不做**：
- 不再新增额外的输入校验、契约检查脚本、审计报表、模型谱系档案或历史版本兼容代码；
- 不再重写 `omega_core.py` 主干、不更换优化器、不引入更复杂的搜索树变体（先让现有 `OmegaHistoryPilot + 精确斩杀 + maxM 收紧` 跑出实测胜率）；
- 不再对 `pfsp_league.py`、`train_exploiter.py` 做统计检验微调（当前 Paired-t + `min_winrate=0.56` 已足够可靠）。

---

## 六、开训前最小执行清单（建议半天内完成并直接开训）

1. **[P0]** 修复 `OmegaHistoryPilot.cs:273` `MaxSelect` 强制选满问题，并在 `OmegaTrainingPipeline.cs` 对齐评估抉择模式。
2. **[P0]** 为 `OmegaHistoryPilot` 接入 `GumbelSearchPilot` 现成精确斩杀验证器 + 收紧 `N<=32` 时 `maxM` 至 `4`，并在 Stage 5 自对弈与评估间统一搜索口径。
3. **[P0]** 修复 `distill_snapshot_pool.py:234` 在 `prefix_conditioned=False` 下的 `[1, A]` 维度拼接崩溃。
4. **[P1]** `OmegaHistoryPilot.cs` 在线采集切换 `OmegaOutput.PolicyValue`（3 行改动，立省 10×–18× 载荷）。
5. **[P1]** `OmegaSearchReanalysis.cs` 同局分组复用 `MatchRunner`/`PublicHandTracker` 真正激活增量粒子过滤。
6. **[P1]** `OmegaEncoder.cs` 补齐 `EncodeStateOnly` 的 `EffectiveFaceDamage`、`free_super_evolve` 与 `SelectMode` `VmEval`。
7. **[P1]** `train_policy_ppo.py` 修复 `ema_td` 强制步目标与 `actor_stopped` 指标统计，并将 `special & ~wide` 单独分桶消除主阶段 batch 中途同步。

完成以上 7 项后，**停止审阅，立即启动 V5 正式训练**。

---

## 七、与近 8 篇审阅文档（259–266）防反复横跳交叉核对表

完成独立初稿后，逐一通读了 `259`–`266` 八篇历史审阅文档，主动拦截并修正了 **5 处**潜在反复横跳风险，确保本文全部 7 项建议均为 **100% 单调向前演进**：

| 核对点 | 近 8 篇文档演进轨迹（259–266） | 本文（267）最终裁定（零反复横跳） |
|---|---|---|
| **1. `ema_td` 使用 `model` vs `ema.shadow`** | `263 §4.3` / `264 §3.1.3` 刻意改为复用当前 `model` 预计算价值消除离策略 EMA 滞后与冗余前向；`265 §五` 明确撤回改回 `ema.shadow` | **已撤回初稿中改回 `ema.shadow` 的建议**；仅保留向前修复 `265 §3.2.5` 遗留的强制单动作步硬 `one_hot` 残留与 2% 终局平滑 |
| **2. `train_omega.py` / `distill` BF16 `is_finite.item()`** | `259` 刻意恢复，`262`–`266` 连续 5 篇确认在 AdamW/Muon 缺 GPU 真跳过机制前必须保留 | **已从 P1-5 撤回**，维持现有 NaN 安全守卫，不再折腾 |
| **3. `train_policy_ppo.py:1613` GPU `selection_order.nonzero()`** | `263 §6.1.6` 刻意迁至 GPU，`264 P0-1` 修复设备对齐 | **不退回 CPU `nonzero()`**；向前升级为将 `special & ~wide` 单独分桶，使 85%–95% 主阶段批完全不进该分支 |
| **4. `OmegaHistoryPilot` `useAutoregressiveChoice: false`** | `262 P0-4` 刻意对未训过 `KindStopChoice` 的 Stage 4/5 权重关闭自回归，防止 OOD 随机停选 | **不盲目在 `OmegaTrainingPipeline.cs` 翻回 `true`**；保持 Stage 4/5 为 `false`，仅向前修复 `OmegaHistoryPilot.cs:273` 非自回归分支强制选满 `MaxSelect` 的真 BUG |
| **5. `OmegaOnPolicyTrajectory.cs:748` 局中即刻 `closePool.Store`** | `265 §3.3 #11` 刻意改为局中即刻入池消除首波续局真空；`266 P0-5` 修复留出卡分支后遗留空 `captures` 列表 | **不退回局末延迟写入**；仅在 P2 标注顺手删除死变量 `captures` |

