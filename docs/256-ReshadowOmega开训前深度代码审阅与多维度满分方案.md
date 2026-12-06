# 256 · Reshadow-Omega 开训前深度代码审阅与多维度满分方案

> **审阅定位**：开训前独立源码审阅（未查阅历史审阅文档，直接基于当前 Python 与 C# 核心训练/推理/搜索源码）。  
> **审阅原则**：只关注**训练效果、搜索强度、算法正确性、训练与采集吞吐效率**以及**真实拖累训练的 BUG**；坚决拒绝增加校验层、历史档案、模型治理之类训练成功后才重要的臃肿功能。  
> **核心结论（Go / No-Go）**：**主干神经网络与在线 SPO/PPO 算法本体已经达到可开训水准，但存在 6 个高影响、低改造成本的开训前必修项（预计 1–2 小时改完，零架构膨胀）**。修完这 6 项即可立刻开训，其余优化按收益分阶段在首轮基线跑出后再做，不要继续推迟训练。

---

## 一、多维度综合评分

| 评估维度 | 当前评分 | 权重 | 核心亮点 | 核心失分点（拖累效果 / 吞吐的根因） |
|---|---:|---:|---|---|
| **1. 神经架构、表征与特征编码** | **8.4 / 10** | 20% | V4 Deep Tree-Aware AST + 低秩信念原型 + AdaLN + 关系偏置 + 动态 K `ActionSetBlock` + 严格 C#/Python 数值对齐 | `project_slot_capacity` 存在 FP16 下溢 **NaN 梯度炸弹**；Token 1 (`[OPP_BELIEF_CTX]`) 未注入敌方牌库信念；`SelectMode` 缺多种常见效果导致不同选项退化为全零相同向量 |
| **2. 搜索算法与残局重分析** | **6.2 / 10** | 20% | 双向 PUCT 信息集树、32 粒子信念过滤、公共随机数 (CRN)、观测哈希置换表框架扎实 | **`qScale ≈ 2.4` 过弱（弱 ~20×）无法推翻错误先验**；`HistoryPilot`/`Reanalysis` 按步数截断在己方回合中途跳过敌方反击；`GumbelSearchPilot` 仅深度 1 展开；波次内串行 `await` 破坏批推理 |
| **3. 在线 RL 算法与训练稳定性** | **8.7 / 10** | 20% | Huberized SPO、结构化多步决策精确归因、16-Query 独立特权 Critic、低同步训练主循环、共享 AST 计算图 | 验证集 `approxKl` 计入强制单步且多步抉择未按决策归一（干扰回滚判定）；回滚后第 0 批 `kl_lr_scale` 立刻向上反弹；`verify_ppo_ratio_unity` 触发数千次串行 CUDA sync |
| **4. 课程训练、蒸馏与联赛演化** | **7.6 / 10** | 15% | 宽动作分桶不丢预取、Muon QKV 拆块正交化、去偶权重衰减、快照蒸馏按决策归一 | `PfspLeague.register()` 更新旧 ID 不清零统计；Exploiter 先触发 `_prune_role` 再写入战绩且全回滚仍评估注册；PFSP `strata` 无时间衰减且职业克制权重合并了有向胜负；默认 `--iters 4 --promotion-every 4` 饿死 PFSP 并跳过蒸馏 |
| **5. 跨语言推理与数据吞吐效率** | **7.4 / 10** | 15% | `OMSH` 共享内存 + CUDA Graph 13 档分桶、纯 C# AVX2 FMA 4-Token 分块、双缓冲异步预取 | `CudaTcpBatchClient` 把 250µs 等待 `Math.Max(1, ...)` 放大成 **Windows 1–15.6ms 停顿**；在线列缓存 CPU 端提前 4×–8× 升维且每轮重复 `cudaHostAlloc` + 26× 重复索引；多卡 daemon 静态连接绑卡不均衡；`CloseStatePool` 每次采样全局锁内 O(N) 重建 |
| **6. 开训就绪度与工程克制** | **8.5 / 10** | 10% | 战争迷雾与零样本隔离干净、端到端可跑通、断点续训完整 | 存在少量“修起来几行代码、不修会白烧几十小时 GPU”的隐性炸弹；冲刺串行冷启动与 Exploiter 阻塞空转 GPU |
| **加权总分** | **77.7 / 100** | **100%** | **底座上限极高，属于“核心强、局部卡脖子”状态** | **修完 Tier 0 的 6 项即可跃升至 ~88/100 并直接开训** |

---

## 二、开训前决策与取舍（先定边界，绝不无限推迟）

为了避免“边审边加功能导致永远不开训”，所有改动严格划分为三档，并给出明确的 **Anti-Bloat 红线**：

### Tier 0：开训前必修（Hotfix，预计 1–2 小时，零架构膨胀）
> 不修会直接导致：FP16 炸 NaN、搜索/重分析信号形同虚设、Windows 采集吞吐掉几倍、PFSP 采样失真、回滚保护失效。

1. **修复 `project_slot_capacity` 的 `0 / (den * den)` NaN 梯度炸弹**（`omega_core.py:761-764`）
2. **修复 Gumbel / HistoryPilot `qScale ≈ 2.4` 过弱与终局硬隔离**（`GumbelSearchPilot.cs:253-256, 978-999`，`OmegaHistoryPilot.cs:43-44, 709-759`）
3. **修复 `OmegaHistoryPilot` & `OmegaSearchReanalysis` 己方回合中途截断、跳过敌方反击**（`OmegaHistoryPilot.cs:146, 498-544, 908`，`OmegaSearchReanalysis.cs:62-63`）
4. **修复 `CudaTcpBatchClient.GatherBatchesAsync` Windows 1–15.6ms 定时器停顿**（`OmegaInference.cs:2065-2078`）
5. **修复 `PfspLeague.register()` 不清零旧统计 & Exploiter 先裁剪后记分/全回滚仍注册**（`pfsp_league.py:50-72`，`train_exploiter.py:132-135, 236-244`）
6. **修复验证 `approxKl` 口径漂移 + 回滚后 batch 0 `kl_lr_scale` 立即反弹**（`train_policy_ppo.py:1082, 1114, 1854`）

### Tier 1：首轮基线跑通后、扩规模前的高 ROI 加速与提效（不阻塞首轮开训）
- **吞吐大头**：`OmegaHistoryPilot` 消除波次内串行 `await`；`OnlineColumnarView` 紧凑 dtype GPU 异步升维 + `DoubleBufferedBatches` 复用 pinned buffer + 消除 26× 索引重算；`verify_ppo_ratio_unity` 消除 6,000+ 次串行 CUDA sync；多卡 daemon 按请求动态派卡；`OmegaCloseStatePool` Fenwick 树/分批刷新；`distill_snapshot_pool` `special` 批量传输。
- **策略上限大头**：`OmegaEncoder` 补齐 `SelectMode` 常见效果特征与敌方公开手牌动态属性；`GumbelSearchPilot` 与 `OmegaHistoryPilot` 统一多步搜索；`OmegaSearchReanalysis` 接入 `OpponentRosterBelief` 与留出卡屏蔽；PFSP `strata` 老化衰减与有向职业权重；`OmegaOnPolicyTrajectory` 额外回合边界修复与回合中段残局采样。

### Tier 2：首轮强基线之后冲刺满分的架构演进（涉及 RNET 版本升级）
- Token 1 (`[OPP_BELIEF_CTX]`) 注入 `OpponentBeliefNet` 牌库后验摘要；
- 特权 Critic `priv_query_pool` 改为基于 `q + attn_ctx` 打分；
- `SymbolicAstEncoder` FP16 AMP mask dtype 统一与常量缓冲预计算。

### 明确不做（Anti-Bloat 红线）
- **不加**新的训练前/后校验器、暴露审计扩展、模型注册中心或实验血缘追踪；
- **不重构**已有通过契约测试的 `OTRAJ008/009` 二进制协议与 `RNETv219`（留到 Tier 2）；
- **不为了“理论完美”大改**已经验证稳定的 Huberized SPO、Muon QKV 正交化和 16-Query 特权 Critic 结构。

---

## 三、各维度深度问题剖析与满分具体方案

---

### 维度一：神经架构、表征与特征编码（当前 8.4 → 目标 10.0）

#### 1.1 [P0 · Tier 0] `project_slot_capacity` 的 FP16/小质量 NaN 梯度炸弹
- **代码位置**：`tools/reshadow_omega/omega_core.py:761-764`
- **根因**：
  ```python
  mass = proposed.sum(dim=1)
  over_capacity = mass > caps
  scale = torch.where(over_capacity, caps, 1.0) / torch.where(over_capacity, mass, 1.0)
  ```
  当 `step == 0` 且在 FP16 AMP 或极端负 logit 下 `deck_posterior` 下溢为 `0.0`（如 `sigmoid(-17) == 0.0`），而 `proposed` 来自 softmax 仍有极小正值 `mass < 1e-23` 时，`over_capacity` 为 `True`（`mass > 0`），此时分子 `caps = 0.0`、分母 `mass < 1e-23`。反向传播 `div_backward` 计算 `-grad_out * num / (den * den)` 时，`den * den` 在 FP32 中下溢为 `0.0`，产生 **`0.0 / 0.0 = NaN`**，直接沿 `bel_slot_feat -> bel_hid -> ast_enc` 污染整张图；即使 `mass ~ 1e-15`，`1 / mass = 1e15` 也会引发剧烈梯度尖峰。
- **具体修复方案**：
  ```python
  over_capacity = (mass > caps) & (mass > 1e-12)
  safe_mass = torch.where(over_capacity, mass.clamp_min(1e-12), 1.0)
  scale = torch.where(over_capacity, torch.where(caps > 0.0, caps / safe_mass, 0.0), 1.0)
  ```
  仅 3 行，推理前向数值与 C# `RedistributeSlotCapacity` 完全兼容，彻底根除 NaN 炸弹。

#### 1.2 [P1 · Tier 1] `SelectMode` 抉择编码漏掉高频效果，导致不同选项退化为完全相同的全零向量
- **代码位置**：`tools/decksearch/Omega/OmegaEncoder.cs:861-943`, `:1090-1119`, `:1134-1248` (`AnalyzeModeBranch`, `FindFirstChooseMode`)
- **根因**：
  `AnalyzeModeBranch` 只识别伤害、回血、破坏/消失、召唤、身材变更与计数器，**完全未处理抽牌（`MoveZoneNode` 到手牌）、回手（Bounce）、赋予关键词（守护/疾驰/圣盾/必杀）、进化（`EvolveNode`）、变身（`TransformNode`）、减费（`ModifyCostNode`）与 `MacroNode`**；同时 `FindFirstChooseMode` 未递归 `LoopNode`/`GrantAbilityNode`。当一张抉择卡的选项 0 是“抽 2 张”、选项 1 是“赋予守护与疾驰”时，所有分支特征全为 `(0,0,0,0,0)`，且 `[CHOICE_CAND]` 的 `cardIndices = -1`，网络接收到的两个动作张量**逐位完全一致**，从数学上不可能学会分辨。
  此外，`OmegaEncoder.cs:934-941` 写入的 `actFeats[0..1]` 和 `actFeats[7]`（`healAmt`）会被 V4 `score_actions`（`omega_core.py:1196-1204`）针对 `KindSelectModeOrCard` 和 `af[27] > 0.5` 无条件清零，导致回血模式信息静默丢失。
- **具体修复方案**：
  1. 在 `AnalyzeModeBranch` 中补齐抽牌、回手、关键词赋予、进化、变身、减费与 `MacroNode` 统计，在 `FindFirstChooseMode` 中补充递归遍历 `LoopNode`/`GrantAbilityNode`。
  2. 将 `healAmt / 10f` 及上述扩展模式摘要写入未被 V4 屏蔽的动作特征槽位（如 `af[4..6]` 与 `af[20..26]`），同时写入稳定的模式序号特征，确保不同模式永不坍缩为相同向量。

#### 1.3 [P1 · Tier 1] 敌方已公开/揭示手牌缺少实时费用、攻血与增幅特征
- **代码位置**：`tools/decksearch/Omega/OmegaEncoder.cs:1514-1539` (`EncodeCommonTokens`)
- **根因**：敌方手牌通过检索、回手或公开效果已知时（`fh.IsRevealed` 或 `sv?.KnownCardId != null`），仅写入了 `cardIndices` 和槽位追踪特征 `24..27, 30..33`，跳过了 `feats[2..23]`。被减费、增幅或公开加攻的敌方手牌在模型视角下丧失全部动态属性。
- **具体修复方案**：对 `fh.IsRevealed` 填充完整公开实时属性 `feats[2..18]` 与 `feats[20]`；对仅通过检索/回手知晓卡名但未持续明牌的 `sv?.KnownCardId`，使用基础卡属性 + 公开追踪到的 `SpellboostCountReceived` 填充，严格不泄露暗牌动态 buff。

#### 1.4 [P1 · Tier 2] 架构瓶颈：Token 1 (`[OPP_BELIEF_CTX]`) 从未注入对手牌库后验信念
- **代码位置**：`tools/reshadow_omega/omega_core.py:948-1017, 1047-1099, 1115`
- **根因**：己方 Token 2 (`[MY_DECK_CTX]`) 拥有专属 4-Query `DeckAttentionPool` 并直接拼接进价值头 `state_sum = cat([x[:, 0], x[:, 2]])`；但 `OpponentBeliefNet` 产出的 `bel_h` 和 `deck_posterior` **只注入到敌方暗手槽位（zone 5）**，从未进入 Token 1 (`[OPP_BELIEF_CTX]`)。当对手手牌为 0（残局抽一打一）时，主干 Transformer 获取不到任何信念输出；即使对手有手牌，主干也缺乏“对手牌库还剩多少解场/斩杀/关键虹卡”的全局摘要。
- **具体修复方案**（留待 V4 跑出首轮基线后随 RNETv220 升级）：
  新增零初始化线性层 `self.bel_ctx_out = nn.Linear(d_model, d_model, bias=False)`（不施加 Muon/WD），在 `encode_state` 中执行 `x[:, 1] = x[:, 1] + self.bel_ctx_out(bel_h)`（或按 `deck_posterior` 归一化的 `full_emb` 加权和），并在 C# `NativeSimdInferencer` 同步一行矩阵乘。

#### 1.5 [P2 · Tier 2] `SymbolicAstEncoder` FP16 AMP 隐式转换与热路径冗余分配
- **代码位置**：`omega_core.py:256-300, 816-819, 883, 993, 1120, 1223`
- **具体修复方案**：
  1. `compute_card_tables` 在 FP16 AMP 下将 `deep_bias` 统一为 `float("-inf")` 并提前转成 `attn_dtype`，避免 2 层 `MultiheadAttention` 每步重复 cast `[C*4, T+1, T+1]` 及 `-1e9` 溢出；将常量 `distance` 矩阵注册为非持久化 buffer。
  2. `encode_state:993` 改为原地 `projection_feats[:, :, 0] = 0.0`（避免每步分配 `arange` + 全张量乘法）；`_entity_attention_bias:883` 预注册 `(MAX_TOKENS, MAX_TOKENS)` bool eye buffer；`encode_state` 增加 `compute_aux` 开关避免 `transition_action` 模式下白算 `aux_head`。
  3. `compute_privileged_wdl:816-819` 的 `priv_query_pool` 改为对 `q + attn_ctx` 打分，使特权 Critic 能根据交叉注意力命中敌方关键暗牌的程度动态加权查询槽位。

---

### 维度二：搜索算法与残局重分析（当前 6.2 → 目标 10.0）

> **关键发现**：README 中记录的 Stage 5 `ReshadowZero` 对集束教师仅 `38.4%` 胜率，不是神经网络学不会，而是以下 4 个搜索代码缺陷共同把树搜索退化成了“几乎不动先验的 1 步短视采样”。

#### 2.1 [P0 · Tier 0] `qScale ≈ 2.4` 过弱 ~20 倍，搜索根本无法推翻错误先验
- **代码位置**：
  - `tools/decksearch/Omega/GumbelSearchPilot.cs:253-256, 978-999`
  - `tools/decksearch/Omega/OmegaHistoryPilot.cs:43-44, 709-759, 1046-1054`
- **根因**：两处驾驶员都将 `c_visit = 16.0, c_scale = 0.12`。在 16–32 次模拟下（`maxN ≈ 4..8`），`qScale = (16 + maxN) * 0.12 ≈ 2.40..2.88`（Danihelka 原论文为 `c_visit = 50, c_scale = 1.0`）。即使搜索 100% 证明动作 A 必胜（`Q = 1.0`）、动作 B 必败（`Q = 0.0`），Q 项最多只提供 `2.4` 的 logit 差。只要裸网络先验有 91% vs 9% 的偏好（`Δlogit > 2.4`，在训练后的策略网上司空见惯），**搜索会被迫选择必败动作**！在 `OmegaSearchReanalysis` 中，这也导致 `LastRootSearchLogits` 几乎贴着旧先验不动，重分析蒸馏信号严重缩水。
- **具体修复方案**：
  1. 对已访问候选的 Q 做区间归一化 `q_norm = (q - q_min) / max(q_max - q_min, 0.05)`（或直接将 `c_scale` 提升至 `0.5–1.0`、`c_visit = 24–50`，使 `qScale` 落在 `12–30` 区间）。
  2. 对搜索已证实的终局必胜（`Q >= 0.999`）与必败（`Q <= 0.001`）动作施加显式终局边界隔离（与 `AnswerPendingChoiceAsync` 649–650 行逻辑对齐），杜绝先验推翻已证明的胜负。

#### 2.2 [P0 · Tier 0] `OmegaHistoryPilot` & `OmegaSearchReanalysis` 在己方回合中途截断，直接跳过敌方反击回合
- **代码位置**：
  - `tools/decksearch/Omega/OmegaHistoryPilot.cs:146, 498-544, 908` (`_maxSearchDepth`, `ChooseActionIndexAsync`, `CompleteEnemyTailsAsync`)
  - `tools/decksearch/Omega/OmegaSearchReanalysis.cs:62-63`
- **根因**：
  `OmegaHistoryPilot` 默认 `maxSearchDepth = 3, maxSearchTurns = 0`，`OmegaSearchReanalysis` 写死 `maxSearchDepth = 4, maxSearchTurns = 0`。影之诗 5–9 费回合通常包含 5–8 个微动作（出牌 + 进化 + 随从交换 + 打脸 + `EndTurn`）。模拟在第 3–4 步就撞到 `depth + 1 >= depthLimit`，此时 **`simRunner.ActivePlayer` 仍是己方（`viewer`）**，导致 529 行 `simRunner.ActivePlayer != viewer && atHorizon` 为 `false`！叶节点在己方还剩费用/未攻击的半截盘面上直接调用 `EncodeStateOnly` 估值，**完全跳过了对手的反击回合**。
  即便勉强进入敌方回合，`CompleteEnemyTailsAsync`（908 行）上限仅 6 步且**没有自由打脸冲刷（FlushFreeFaceAttacks）**，严重低估对手反杀。
- **具体修复方案**：
  1. 将 `OmegaSearchReanalysis` 与战术搜索默认改为**按回合视野截断**（`maxSearchTurns = 1, depthLimit = 24`）；若确实在己方回合触及步数上限，先用批处理贪心尾步走完己方剩余回合再进入 `CompleteEnemyTailsAsync`。
  2. 将 `CompleteEnemyTailsAsync` 步数上限从 `6` 提高到 `12`，并在估值前调用自由打脸冲刷（同时修复 `TrySelectImmediateBoardLethalAction` 在 `GumbelSearchPilot.cs:1588-1598` 漏算多攻随从剩余攻击次数的 bug）。

#### 2.3 [P0 · Tier 1] `GumbelSearchPilot` 缺乏回合内多步树搜索，且波次重试机制浪费整批有效模拟
- **代码位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:928-935, 1326-1497`
- **根因**：`GumbelSearchPilot` 仅在根节点分叉，己方回合第 2–10 步全靠带均匀噪声 `[-0.275, +0.275]` 的单线贪心 rollout。只要裸网在第 2 步犯一次出牌/交换顺序错误，整个最优根动作的 Q 值就被污染；反观集束教师是完整的回合内多步展开。此外，928–935 行只要单波次中任意 1 个候选返回 `!IsValid`，就丢弃整波次全部配对估值，重试 3 次后甚至直接退化为裸网先验。
- **具体修复方案**：
  1. 将 Stage 5 自博弈与重分析统一收敛到修复后的 `OmegaHistoryPilot`（双向多步树）+ 复用 `GumbelSearchPilot.TryFindExactEngineTerminalWinAsync`（顺手修复 `GumbelSearchPilot.cs:2066` `HandSig` 中 `"X"` 与 `"x"` 大小写不匹配导致多张不同 X 计数手牌被错误去重的 bug）。
  2. 若继续保留 `GumbelSearchPilot`，928–935 行改为仅剔除/重试失败候选，不再丢弃同波次有效估值。

#### 2.4 [P0 · Tier 1] `OmegaHistoryPilot` 波次循环内串行 `await`，导致 GPU 批推理退化为 Batch=1
- **代码位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:427-595`（具体 `:489, :512, :552`）
- **根因**：`for (int w = 0; w < waveSize; w++)` 是串行循环，但内部直接 `await SettleChoicesGreedyAsync`（489/512 行）和 `await EvaluatePaginatedAsync`（552 行）。只要波次中有一条路径遇到 `PendingChoice` 或未见过的对手动作，整条波次就卡在 Batch=1 的同步 RPC 上。
- **具体修复方案**：将 `waveSize` 条模拟改为锁步推进（每步收集本波次所有需要抉择或未见对手先验的盘面，统一走 `SettleChoicesBatchAsync` / 批量 `EvaluatePaginatedAsync` 一次性提交 GPU）。

#### 2.5 [P1 · Tier 1] 重分析未启用 Roster 信念与留出卡屏蔽，且粒子过滤在未知衍生牌上易退化
- **代码位置**：`OmegaSearchReanalysis.cs:62-64`，`OmegaHistoryPilot.cs:115-123, 683-688`，`OmegaRosterWorld.cs:77-83`，`OpponentRosterBelief.cs:245-249`
- **具体修复方案**：
  1. `OmegaSearchReanalysis` 构造 `OpponentRosterBelief(decks)` 并传入 `OmegaHistoryPilot`；给 `OmegaHistoryPilot` 增加 `maskedZeroShotCardIds` 透传到所有 `Encode*` 调用，防止模拟中衍生出留出卡时绕过零样本掩码。
  2. `HistoryNode.AddActionPriors` 改为累加 `log_softmax`（或以 `EndTurn` logit 为锚）而非 `logits[i] - maxLogit`，消除跨决定化世界基准漂移；683–688 行叶节点未命中时同步回滚 `availabilityUpdates`。
  3. `OmegaRosterWorld.Transition` 对未知 `Generated` 牌限定在可衍生卡子集（或直接返回 `Unsupported` 快速走低成本回退），避免对 300+ 全卡池暴力分叉；补充手牌内变身（Transform）状态转移。

---

### 维度三：在线 RL 算法与训练稳定性（当前 8.7 → 目标 10.0）

#### 3.1 [P1 · Tier 0] 验证集 `approxKl` 与训练口径不一致，导致 `atomicRollback` 门禁失准
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1033-1042, 1082, 1108-1114, 2433-2448`
- **根因**：
  1. 单页分支（1082 行）把强制单动作步（`legal_mask.sum(-1) == 1`，`log_ratio == 0`）计入 `track()`，人为稀释了 `validation_stats["learner"]["approxKl"]`，可能掩盖自由决策上的真实策略偏移，错过应触发的回滚。
  2. 结构化决策（换牌 / 多选抉择，1114 行）把长度 `k` 的子步向量直接塞进 `track()`，使 1 个 3 换牌或 5 多选决策在验证 KL 中占了主阶段决策 3×–5× 的权重，违背训练循环（1737–1739 行）“每条自由决策等权 1.0”的契约。
- **具体修复方案**：给 `track()` 增加 `weights` 参数——单页传 `(legal_mask.sum(-1) > 1).float()`，结构化决策传 `free_mask.float() / free_mask.sum().clamp_min(1)`，按加权均值统计 `approxKl` 与 `clipFractionAtPointTwo`。

#### 3.2 [P1 · Tier 0] 回滚后 `kl_lr_scale` 在 Epoch 1 Batch 0 立即反弹，削弱防崩保护
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1799, 1847-1856, 2286-2290`
- **根因**：原子回滚将学习率减半并跳过跨轮 `1.15×` 恢复，但进入新一轮 Epoch 1 Batch 0 时尚未更新参数，`cur_kl ≈ 0`，`ema_kl_val == 0 < 0.35 * kl_lr_target` 且 `brake_cooldown == 0`，1854 行立刻触发 `kl_lr_scale *= 1.12`（Batch 3 还会再弹一次）。
- **具体修复方案**：1854 行向上恢复条件加上 `(initial_kl is not None or batches >= 3)`，与 1801 行 `target_kl` 预热守卫对齐。

#### 3.3 [P1 · Tier 1] `verify_ppo_ratio_unity` 在结构化行上触发 6,000–8,000 次串行 CUDA sync
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1099-1121, 1151-1172`
- **根因**：`gpu_special_meta` 批量跑完 GPU 前向后，在 `_finish_special_row` 中对每条换牌/抉择/多页记录单独执行 4 次阻塞式 GPU→CPU 同步（`isfinite().all()`、`step_logp.sum().cpu()`、`selected.cpu()`、`step_logp.cpu()`）；更糟的是 `mask`/`selected`/`order` 本就在 CPU 上，1151 行拷到 GPU 又在 1110 行拷回 CPU。
- **具体修复方案**：在 1165 行 `score_actions` 后整块执行一次 `special_logits_cpu = special_logits.float().cpu()` 和一次 `isfinite().all()`，其余子步 logp 复算全在 CPU 上完成，彻底消除冗余 H2D 与数千次同步。

#### 3.4 [P2 · Tier 1] 在线 PPO 训练细节与算力浪费清理
- **代码位置**：`train_policy_ppo.py:790-801, 1387-1441, 1507-1587, 1700-1711, 2499-2500`，`search_reanalysis.py:67-86`
- **具体修复方案**：
  1. **跳过强制单步的策略头与 EMA 前向**：`action_count <= 1` 的行策略梯度/熵/KL 恒为 0，将其排除出 `ordinary_mask_cpu` 和非特殊行的 `ema.shadow.encode_state`，可节省约 10–20% 策略/EMA 算力；同时每 epoch 预计算 1D `row_max_legal` 数组，避免每批重复 `_fetch_rows("legal_mask")` 计算 `ordinary_width`。
  2. **修复分阶段优势双重 clamp**：`790-801` 行改为直接基于原始 `adv` 做分阶段归一化，仅当阶段桶 `< 64` 行时回退全局标准差（若未来开启 `gamma < 1.0`，需将 `[0, 1]` 胜率中心化为 `2r - 1` 再算 TD 残差）。
  3. **`SearchAdvice._batch_tensors` 单页快路径**：当 `width == 1`（占 ~98% 批次）直接用 `heads_t` 索引 GPU 张量，跳过构造 `offsets`/`valid`/`masked_fill`/`flatten`。
  4. **回滚时不白导出 `.pt`/`.rnet`**（`train_policy_ppo.py:2499`）；`ast_consistency` 按实际计算次数（`batches // 4`）做分母而非总批次数。

---

### 维度四：课程训练、蒸馏与联赛演化（当前 7.6 → 目标 10.0）

#### 4.1 [P0 · Tier 0] `PfspLeague.register()` 覆盖旧 ID 不清零战绩，Exploiter 先裁剪后记分且全回滚仍注册
- **代码位置**：
  - `tools/reshadow_omega/pfsp_league.py:50-55, 64-72, 82-84`
  - `tools/reshadow_omega/train_exploiter.py:132-135, 236-244, 263-276`
- **根因**：
  1. `register()` 遇到已存在的 `opponent_id`（如 `"latest"`、`"ema"` 或默认 `"exploiter_20261203"`）时，只改了 `checkpoint_path` 就 `return`，**旧模型的 `games`/`score_sum`/`strata`/`prior_*` 全部残留**，导致新权重被按旧权重的胜率采样，且 `record_result()` 因 `op.games != 0` 直接跳过写入新先验。
  2. `register_exploiter_in_league()` 先调 `register()` 触发 `_prune_role()`（此时新 Exploiter `games=0` 享受保护期），再调 `record_result()`。当专家槽位（6 个）满员时，一个 56% 胜率的弱 Exploiter 会直接踢掉 70%+ 胜率的强专家。
  3. 如果 Exploiter 所有 PPO 轮次均触发 `atomicRollback`，`train_exploiter.py` 仍会跑完后评估并可能把未训练的初始权重注册进联赛；且注册只看 64 局点估计 `>= 0.56`（50/50 模型的假阳性率约 10–17%），忽略了 `--omega-challenge-study` 已算出的 `ciLow95`。
- **具体修复方案**：
  1. `PfspLeague.register()` 发现路径变更时直接重建 `LeagueOpponent`（清零所有旧统计并更新 `added_step`），并支持可选参数 `prior_main_score` / `prior_games` 在 `_prune_role()` **之前**写入先验。
  2. `train_exploiter.py` 在所有轮次均回滚（`cur_rnet == args.init_rnet`）时直接跳过后评估与注册；注册条件改为 `last_main_score >= args.min_winrate and ci_low_95 > 0.0`。

#### 4.2 [P1 · Tier 1] PFSP `strata` 无时间衰减（循环遗忘盲区）+ 职业克制权重抹平有向弱点
- **代码位置**：`tools/reshadow_omega/pfsp_league.py:121-125, 148-182`
- **根因**：
  1. 对手若在 20 代前被 90% 胜率打穿，其采样概率跌至 `min_prob_floor / N` 且 `strata` 永不衰减；主模型后续遗忘该流派对策时，PFSP 几乎不会再抽到它来发现退化。
  2. `matchup_weights()` 177 行用 `tuple(sorted((learner, opponent_clan)))` 把 `(妖精打法师)` 和 `(法师打妖精)` 合并统计。如果主模型妖精打法师 0/10、法师打妖精 10/10，合并后看似 50% 均势，完全掩盖单边弱点（且 171 行缺少 `opponent_id in self.opponents` 保护，对手被裁剪后会抛 `KeyError`）。
- **具体修复方案**：
  1. 记录联赛单调步数 `league_step` 与对手 `last_played_step`，在 `sampling_probabilities()` 中对陈旧战绩施加指数衰减 `exp(-age / tau)`，使长期未交手的老对手平滑回归 Beta(1,1) 先验 `0.5` 并获得定期复检。
  2. `matchup_weights()` 保留有向 `(learner, opponent_clan)`（若下游需无向键，则取 `max(weight_AB, weight_BA)` 而非混合胜负），并加上成员存在性检查。

#### 4.3 [P1 · Tier 1] 冲刺默认节奏饿死 PFSP 与快照蒸馏 + 蒸馏 `special` 批次逐条 H2D 传输瓶颈
- **代码位置**：`run_v2_ppo_sprint.py:668-673, 785-787`，`distill_snapshot_pool.py:427-476, 516`
- **具体修复方案**：
  1. `run_v2_ppo_sprint.py` 默认 `--iters 4 --promotion-every 4` 时，前 3 轮不注册任何历史快照导致 PFSP 为空，结束时 `len(snapshot_pts) == 1 < 2` 静默跳过蒸馏。将快照入池节奏与晋升筛查解耦，或默认 `--promotion-every <= max(1, iters // 2)`。
  2. `distill_snapshot_pool.py` 在外层教师循环前预计算每条 `special` 决策的 `(support, prefix)`，并按批在 CPU 拼装 `STATE_COLUMNS`/`ACTION_COLUMNS` 后一次性 `.to(device, non_blocking=True)`，消除每批 1,400+ 次零散同步传输。

#### 4.4 [P2 · Tier 1] 课程训练（`train_omega.py`）权重归一化与校准细节修复
- **代码位置**：`tools/reshadow_omega/train_omega.py:86-126, 705-720, 791-835, 921`
- **具体修复方案**：
  1. `705-720` 行开启 `confident_keep_prob` 时，分母改为未重加权的 `((target_pol.sum(-1) > 0).float() * source_weight).sum().clamp_min(1.0)`，防止全简单批 `conf_keep` 抵消、混合批困难样本被放大 5×。
  2. `evaluate_belief_recall()` 按 `args.batch_size` 分块并启用 `torch.autocast`（防 1024 行 FP32 OOM）、传入 `zero_shot_mask`；`--calibrate-wdl` 超过 4000 行时改为 `np.linspace` 均匀抽样而非只取前 4000 行；`optimizer_steps`/`optimized_rows` 移入 `if stepped:` 块内计数。

---

### 维度五：跨语言推理与数据吞吐效率（当前 7.4 → 目标 10.0）

#### 5.1 [P1 · Tier 0] `CudaTcpBatchClient.GatherBatchesAsync` 在 Windows 上把 250µs 聚批放大成 1–15.6ms 停顿
- **代码位置**：`tools/decksearch/Omega/OmegaInference.cs:2065-2078`
- **根因**：
  ```csharp
  using var wait = CancellationTokenSource.CreateLinkedTokenSource(_cts.Token);
  wait.CancelAfter(TimeSpan.FromMilliseconds(Math.Max(1, 1000d * remaining / Stopwatch.Frequency)));
  ```
  默认聚批等待仅 `250µs`，但 `Math.Max(1, ...)` 直接抬高到 ≥1ms，且在 Windows 上 .NET `Timer` 受系统时钟滴答（默认 **15.6ms**）限制！只要批次不满 128（搜索波次、尾批几乎全是不满 128），就会分配一个 linked CTS + Timer 并卡死数毫秒到 15.6ms。
  连带问题：`SubmitBatchAsync:1922-1928` 把 `< 128` 的成组请求拆成 `N` 个独立 `SubmitAsync`（产生 `N` 倍 TCS/信号量/字典竞争），进一步制造大量不满批。
- **具体修复方案**：
  1. 当 `_batchWaitUs <= 1000` 且 `buckets.Count > 0` 时，去掉 `CreateLinkedTokenSource` + `CancelAfter`，改用基于 `Stopwatch.GetTimestamp()` 的短 `SpinWait` / `Thread.Yield` 循环轮询 `_channel.Reader.TryRead`，超时立刻派发（零堆分配、真实亚毫秒延迟）。
  2. `SubmitBatchAsync` 仅对极小请求（如 `batch.Count <= 8`）拆单聚批，中等批次（如 16–64）直接作为一个批单元入队。

#### 5.2 [P1 · Tier 1] 在线列缓存提前 4×–8× CPU 升维 + 每轮 `cudaHostAlloc` 抖动 + 26× 重复索引
- **代码位置**：
  - `tools/reshadow_omega/train_policy_ppo.py:592-624, 1056-1057, 1360-1395`
  - `tools/reshadow_omega/training_columns.py:350-364, 397-424, 480-505, 585-595, 683-696`
- **根因**：
  1. `_load_online_columns` 在 CPU 端把 `u1` 的 `own_deck_bag`/`obs_opp_bag`/`act_kinds`/`act_src`/`act_dst` 与 `i2` 的 `card_indices`/`true_slot_cards` 提前转成 `float32`/`int64`，使内存、`.npy` 缓存、锁页缓冲和 PCIe H2D 流量平白膨胀 **4×–8×**（而离线课程管线已在 GPU 端异步升维）。
  2. 每次 `verify_ppo_ratio_unity` 和每个 PPO epoch 都新建 `DoubleBufferedBatches`，反复申请/释放 ~52 块 `cudaHostAlloc` 锁页内存（Windows WDDM 下极慢）。
  3. `_schedule` 对同一批 `indices` 逐列调用 `fetch_into`，导致 `OnlineLazyColumn._resolve`（含 `_row_indices` 与 `_page_to_state` 映射）**每批重复算 26 遍**。
  4. `ppo_train_epoch` 中的 `advantages[idx]`、`pol_is_weight_all[idx]`、`public/priv_wdl_targets[idx]` 从可分页 CPU 内存拷贝，CUDA 会退化为同步阻塞拷贝。
- **具体修复方案**：
  1. `OnlineColumnarView` 与 `write_online_columnar_cache` 保留紧凑 wire dtype（`uint8`/`int16`），在 `DoubleBufferedBatches` 的 GPU 流上按 `target_dtypes` 异步升维。
  2. 给 `DoubleBufferedBatches` 增加 `reset(permutation)` 跨 epoch 复用锁页缓冲；给 `OnlineColumnarView` 增加 `fetch_batch_into(...)` 每批只解析一次 `row_idx`/`state_idx`（`_is_identity` 时零索引开销）。
  3. 将仅 ~1.6MB 的 `advantages` / `pol_is_weight_all` / `wdl_targets` 在 epoch 开始前一次性常驻 GPU，循环内直接 GPU 切片。

#### 5.3 [P1 · Tier 1] 多卡 Daemon 静态绑卡 + 共享内存拷贝开销 + `CloseStatePool` 锁竞争 + C# SIMD 热点
- **代码位置**：
  - `omega_core.py:2051, 2262-2266` (`serve_cuda_daemon`)
  - `OmegaCloseStatePool.cs:162-177, 196-226`
  - `OmegaInference.cs:874-907, 1147-1166, 1444-1492, 2182-2253`
  - `OmegaOnPolicyTrajectory.cs:687-691, 713-736`
  - `run_v2_ppo_sprint.py:460-467, 525-538, 677-699`
- **具体修复方案**：
  1. **多卡动态派发**：`serve_cuda_daemon` 改为按请求挑选空闲 worker（优先 `not w["lock"].locked()`，否则原子轮询），消除单连接或奇数连接时一张卡满载、另一张卡空转。
  2. **`CloseStatePool` 去锁重建**：每采样一次就触发 `_weightsDirty = true` 并在 `_lock` 内 O(N) 重建 2048 项前缀和，改为每 `K = 16` 次采样批量刷新或用 Fenwick 树实现 O(log N) 更新。
  3. **C# 序列化与 SIMD 热路径**：`PackBatchPayload` 用 `MemoryMarshal.AsBytes` 批量拷贝 `bool[]` 掩码替代逐字节分支循环；`LinearTokens`/`LinearSpan` 提前取出 `MemoryMarshal.GetArrayDataReference` 消除内层 JIT 边界检查；隐藏槽位 softmax 只遍历 `activeCandidates` 而非全卡池；向量化联合动作装配循环。
  4. **残局池与回合边界质量**：`OmegaOnPolicyTrajectory.cs:687` 的 `turnBoundaries` 改用 `state.PlayerTurnNumber(runner.ActivePlayer)`（修复额外回合 `GrantExtraTurnNode` 漏记导致 KataGo 辅助标签跨回合错位）；残局池支持回合内随机步水塘采样（不再 100% 仅截回合首步）。
  5. **冲刺编排去空转**：`run_v2_ppo_sprint.py` 取消 `serial_exploiter` 在 CPU SIMD 采集期间阻塞主循环（改为与主 GPU 阶段重叠）；中长期支持常驻 CUDA 守护进程/训练 worker 消除每轮冷启动。

---

## 四、推荐执行路线图（直接指导开训）

| 阶段 | 包含项目 | 预计耗时 | 收益与目标 |
|---|---|---:|---|
| **现在（开训前 1–2 小时）** | **Tier 0 全部 6 项 Hotfix**：<br>1. `project_slot_capacity` 防 NaN<br>2. `qScale` 强化 + 终局硬隔离<br>3. `HistoryPilot`/`Reanalysis` 按回合截断 + 敌方尾步补全<br>4. `GatherBatchesAsync` 去 1–15.6ms 定时器停顿<br>5. `PfspLeague.register` 清零 + Exploiter 裁剪/回滚/CI 修复<br>6. 验证 `approxKl` 加权对齐 + 回滚后 `kl_lr_scale` 防反弹 | **1–2 小时** | 彻底消除已知会炸梯度、废搜索、拖垮采集和误判回滚的硬伤；**做完立刻启动正式 V4 训练，不要再拖！** |
| **首轮 4–8 轮基线跑出后** | **Tier 1 吞吐 & 效果包**：<br>- `OnlineColumnarView` 紧凑 dtype + pinned 复用 + 消 `_finish_special_row` 同步<br>- `OmegaHistoryPilot` 锁步批处理波次 + 接入 Roster 信念与留出卡屏蔽<br>- `SelectMode` 补全效果特征 + 敌方明牌动态属性<br>- PFSP `strata` 衰减 + 有向职业权重 + Exploiter 异步重叠 | **半天–1 天** | 训练与搜索采集吞吐预计提升 **1.8×–3×**；补齐抉择盲区与防循环遗忘能力，支撑长程 20+ 轮冲刺 |
| **长程冲刺前（V4 → V4.5）** | **Tier 2 架构微升（RNETv220）**：<br>- Token 1 (`[OPP_BELIEF_CTX]`) 注入牌库后验<br>- `priv_query_pool` 改为 `q + attn_ctx` 打分<br>- `SymbolicAstEncoder` FP16 mask 统一 | **半天** | 消除残局空手无信念的结构性天花板，各维度向 9.5–10 分靠拢 |
