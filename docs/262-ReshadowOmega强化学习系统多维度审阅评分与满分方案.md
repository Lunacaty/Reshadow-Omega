# 262 · Reshadow-Omega 强化学习系统多维度审阅评分与满分方案

> **审阅范围**：`tools/reshadow_omega/`（`omega_core.py`、`omega_optim.py`、`train_omega.py`、`train_policy_ppo.py`、`run_v2_ppo_sprint.py`、`pfsp_league.py`、`search_reanalysis.py`、`distill_snapshot_pool.py`、`training_columns.py`）与 `tools/decksearch/Omega/`（`OmegaEncoder.cs`、`OmegaInference.cs`、`OmegaSharedPayload.cs`、`GumbelSearchPilot.cs`、`OmegaHistoryPilot.cs`、`OpponentRosterBelief.cs`、`OmegaParticleFilter.cs`、`OmegaOnPolicyTrajectory.cs`、`OmegaSearchReanalysis.cs`、`OmegaTrainingPipeline.cs`）。
>
> **审阅原则**：
> 1. **忽略历史权重与旧契约包袱**：既有权重未取得理想棋力，不考虑向下兼容，一切以**训练上限、收敛稳定性、吞吐速率**为唯一标准。
> 2. **聚焦真 BUG 与训练核心**：不新增校验、历史留痕、模型档案/注册表等训练成功后才需要的外围工程。
> 3. **严控臃肿、明确取舍**：给出“必须立刻修（开训阻断）”与“可延后/建议裁剪”的清晰边界，避免无休止重构推迟正式训练。

---

## 一、多维度总评与打分

| 评估维度 | 当前得分 | 满分 | 核心现状与主要扣分项 |
|---|---:|---:|---|
| **1. 神经网络与符号表征架构** | **8.6** | 10 | V5（6L/256d/8H + 长度分桶 SDPA AST + 每层实体关系偏置 + 2 层 5-bit 双向 `ActionSetBlock` + 残差特权 Critic + 8 源梯度稳定）骨架已达一线水准。扣分：`forward()` 吞掉 `detach_heads`/`compact_slot_output` 参数；`ModelEma.update` 在 GPU 张量 `valid` 路径下 warmup 计数卡死；多阶段动作选择缺乏轻量“只重算策略头”推理路径。 |
| **2. 状态与动作编码 / 信息完备性** | **7.2** | 10 | 64×56 实体与动态 K×28 动作整体覆盖面广、战争迷雾隔离扎实。扣分：**4 个影响策略上限的真 BUG**：① 法术/谢幕曲触发的 `PendingChoice` 丢失 `sourceEntity` 变 `_nullSrc`；② `PendingChoice` 对敌方暗手目标强行置 `actDst=0` 盲化信念读牌；③ `foeDamageReduced` 把任何减伤/增伤/伤害上限全折叠成 `effDmg=0` 与 `lethal=0`；④ `SelectMode` 分支遍历不全且同类模式完全撞车不可区分。另有额外回合队列、护符本回合启动/融合冷却与墓地特定费用唤灵信息缺失。 |
| **3. 树搜索与信念过滤** | **6.4** | 10 | 拥有 Gumbel Sequential-Halving、双向 PUCT 信息集树与 32 粒子过滤，但**两套搜索器严重割裂且存在致命缺陷**：① `OmegaHistoryPilot` 在 Stage 5 权重上跑 OOD 自回归换牌/抉择 + 未训练 `KindStopChoice`；② `maxM=16` 过度稀释预算（`sims=32` 冠军仅 5 visits，`sims=64` 冠军仅 ~9 visits 导致 `_fastLeafEval` 树深不足退化为回合中段估值）且 1-visit 噪声乘以 `qScale=12.5` 掀翻先验；③ 精确斩杀搜索 `ComputeTurnStateHash` 漏算疾驰/突进/多攻/入场回合导致错剪斩杀线；④ `GumbelSearchPilot` 推演逐手串行 GPU RPC 拖垮自博弈速率（应统一收口至 `OmegaHistoryPilot`）。 |
| **4. 课程学习与自博弈管线** | **6.8** | 10 | Stage 4-BC → DAgger → Stage 5 Gumbel 自对弈闭环完整。扣分：**直接解释 Gate-5A 仅 38.4%**：① Stage 5 用 `GumbelSearchPilot` 训、Gate-5A 却用未对齐的 `OmegaHistoryPilot` 评；② Stage 4-BC 67% 与 DAgger 75% 对阵弱贪心，DAgger 教师反而比 BC 弱（`w=4,d=3`）且学生偏离后丢失全部抉择标签；③ Stage 5 仅 280 局/代被 Stage 4 旧数据稀释 + `train_omega.py` 的 `--kl-lr-target` 是死代码。 |
| **5. 在线强化学习与联赛算法** | **6.9** | 10 | 非对称特权 Critic + SPO/PPO + EMA 磁体 + 残局续局 + PFSP 骨架先进。扣分：**2 个必崩 P0 崩溃**（`distill_snapshot_pool.py` 与 V5 紧凑 9 槽元组完全不兼容；`run_v2_ppo_sprint.py` `--exploiter-every` 引用不存在的 `args.workers`）；**4 个算法/梯度真伤**：① `actor_stopped=True` 时 `search_value_loss` 与信念损失仍持续篡改主干与 AST；② `SPO + dual_clip=3.0` 在 `r=1.767` 提前掐死负优势拉回梯度；③ `total_planned_steps` 把离线对手行算进去导致 LR warmup 拉伸 1.5–2×；④ `pfsp_league.py` 的指数新鲜度衰减造成老对手饥饿循环；⑤ `OmegaOnPolicyTrajectory.cs` 额外回合与敌方回合抉择破坏 `turnBoundaries`/`wonThisTurn`。 |
| **6. 推理 / 采集 / 训练吞吐与显存效率** | **7.0** | 10 | CUDA Graph 13 档分桶、共享内存 `OMSH`、AVX2 4-Token 分块与列式缓存基础很好。扣分：PPO `_load_online_columns` 预先 4×–8× 升精度膨胀 RAM/PCIe 带宽且无宽页分桶；`OnlineColumnarView` 临时拷贝双分配；C# `GatherBatchesAsync` 的 `idleCap` 50µs 早刷失效且小批拆散；`NativeSimdInferencer` 信念矩阵对 ~80% 不可构筑卡白算 FLOPs；多步换牌/抉择重复跑完整 Transformer 主干；`train_omega.py` 宽页 batch 丢弃预取数据二次读 mmap。 |
| **7. 工程简洁度与开训可执行性** | **6.5** | 10 | 经过多轮迭代，当前代码已出现**双搜索器并存维护成本高**、死代码残留、部分新特性未端到端贯通（如 `distill_snapshot_pool` 崩、Exploiter 崩、`--kl-lr-target` 未接）等问题。**如果不做减法、继续堆特性，会继续拖延真正的大规模训练验证。** |
| **综合总分** | **7.06** | **10.0** | **骨架强、细节暗伤多；清掉 P0 崩溃、统一搜索/抉择口径、修掉 6 个核心训练拖累项后，即可直接冲击 9.5+ 并立刻开跑正式训练。** |

---

## 二、P0 阻断级 BUG（必须立刻修复，否则崩溃或训练方向错误）

### P0-1：`distill_snapshot_pool.py` 与 V5 紧凑 9 槽信念元组彻底不兼容（必崩）
- **问题定位**：
  - `omega_core.py:1055-1058`：V5 在 `training_mode=True, output_mode=0, hidden_positions=None, compact_slot_output=False` 时，将 `slot_logits_all` 返回为 3 元组 `(reported_slot_logits[B,9,C], compact_order[B,9], compact_active[B,9])`。
  - `distill_snapshot_pool.py:40, 51, 79, 124-126, 174-184, 208-209, 485`：全程假定 `slots` 是 `[B, 64, C]` 稠密张量，在 `teacher.slot_log_probabilities(slots, ...)` 首步即抛出 `AttributeError: 'tuple' object has no attribute 'float'`，并在 `_batched_special_outputs` / `_special_batch_loss` 中错误切片元组。
- **具体修复方案**：
  1. 在 `distill_snapshot_pool.py` 中统一解包紧凑 9 槽元组：对教师与学生直接取 `compact_logits[B, 9, C]` 与 `compact_active[B, 9]`，在 `[B, 9, C]` 上计算 `log_softmax` 和 KL，**不要还原回 `[B, 64, C]`**（既修崩溃又省 86% 显存与 CPU 缓存空间）。
  2. `_batched_special_outputs` 中对 3 元组按每个分量做 `tuple(part[i:i+1] for part in value)`，`_special_batch_loss` 中分别 `torch.cat` 三个分量。
  3. 同步去掉 `main:486` 的 `v.half()` 截断（或改为 `float32` 仅存紧凑 `[N, 9, C]` 的 Top-K/活跃槽，避免 FP16 下溢抹掉低概率构筑卡的 KL 尾部）。

### P0-2：`run_v2_ppo_sprint.py` 启用 `--exploiter-every` 时引用不存在的 `args.workers`（必崩）
- **问题定位**：`run_v2_ppo_sprint.py:737` 写了 `str(max(16, args.workers // 2))`，但 `argparse`（L209–260）从未定义 `--workers`，CUDA 冲刺开启 Exploiter 后在第 N 轮直接 `AttributeError` 崩溃。
- **具体修复方案**：替换为 `args.actor_workers`（或复用当前冲刺的采集并发数参数 `max(16, args.rollout_workers // 2)`，并在脚本参数表核对变量名），删除未定义属性引用。

### P0-3：`actor_stopped=True` 仍存在两处残留主干/AST 梯度泄漏（对 261 §3.1 的收尾补漏）
- **问题定位**：
  - `train_policy_ppo.py:1474, 1755-1811, 1884-1906` 与 `search_reanalysis.py:115-131` 与 `omega_core.py:1138-1148`。
  - 261 §3.1 已给 `encode_state` 加上了 `detach_heads=actor_stopped`（保留 259/261 早停后继续训 Critic 的路线、不退回 258 直接 `break`），但当前代码仍漏掉两处反传路径：
    1. `search_advice.losses(...)` 调用 `model(..., output_mode=2)`（走 `forward()`，而 `omega_core.py:1141-1148` 的 `forward()` 虽声明了 `detach_heads` 与 `compact_slot_output` 参数却**完全没有透传**给 `encode_state`），导致 `search_value_loss` 带着完整梯度反传修改 `blocks` 与 `ast_enc`，同时白算一遍 `score_actions` 再乘以 `0.0`。
    2. `bel_loss`、`slot_loss`、`count_loss`、`id_reg_loss` 发生在 `blocks` 之前，未受 `detach_heads`（仅截断 `blocks` 之后的 `hx`）拦截，继续通过 `optimizer.muon.step()` / `optimizer.adam.step()` 改写 `ast_enc` 与信念层，进而无约束地改变策略输出。
- **具体修复方案（不退回 258 `break`，彻底堵死两处残留泄漏）**：
  1. 在 `omega_core.py:1141-1148` 的 `forward()` 中补齐 `detach_heads=detach_heads, compact_slot_output=compact_slot_output` 透传。
  2. 在 `train_policy_ppo.py` 中，当 `actor_stopped == True` 时：
     - **跳过** `search_advice.losses(...)` 的策略项（仅在 `detach_heads=True` 下更新 `wdl_head` 或直接跳过省算力）；
     - 冻结 `ast_enc` / `bel_*` / `blocks`：用 `torch.no_grad()` 跑 `encode_state` 拿 `CriticContext`，仅更新 `optimizer.privileged`（以及可选的 `detach` 后的 `wdl_head` 参数），不再对 `bel_loss`/`slot_loss`/`id_reg_loss` 步进 `optimizer.muon` 和 `ast_enc`。这样既保住 259/261 早停后继续校准 Critic 的收益，又把早停后剩余 epoch 耗时砍掉 ~70% 且实现 0 策略漂移。

### P0-4：统一搜索器与换牌/抉择训练-评估口径，根治 Gate-5A 仅 38.4% 的结构性退化
- **问题定位**：
  - `OmegaTrainingPipeline.cs:2082`（Stage 5 自博弈）仍停留在 `GumbelSearchPilot`（非自回归换牌/抉择、无 `KindStopChoice`、有精确斩杀验证），而 259 号文档已将 `OmegaTrainingPipeline.cs:959-960`（Gate-5A / 5B）切到 `OmegaHistoryPilot`（`sims=32`），导致三大问题叠加：
    1. **OOD 自回归抉择**：`OmegaHistoryPilot.cs:209-314` 在换牌和多选抉择中注入了 Stage 4/5 从未训练过的 `WithSelectionPrefix`（`af+8..9`）以及完全未训练的 `KindStopChoice` 动作，直接随机打断多选效果；
    2. **预算极度稀释**：`sims=32` 且合法动作 ≥16 时，`maxM = Math.Clamp(32/2, 2, 16) = 16`（L409-411），4 轮减半后一半候选仅 1 次决定化就被淘汰、冠军动作仅 5 visits；同理在 `OmegaSearchReanalysis`（`sims=64`）中 `maxM=16` 使冠军动作也只有 ~9 visits，在 261 引入 `_fastLeafEval=true`（直读叶价值头）后，9 visits 根本不够 PUCT 走完一个完整回合 + 敌方反打，导致 64-sim 重分析变成 1–2 ply 回合中段噪声；同时 `GumbelCVisit=24, GumbelCScale=0.50` 在 Round 0 给 1-visit 噪声乘以 `qScale = 12.5`，±0.15 估值波动直接掀翻先验；
    3. **低预算叶尾收尾缺陷**：`sims <= 32` 保留的 `CompleteOwnTurnTailsAsync` / `CompleteEnemyTailsAsync` 在步数触顶时强制 `EndTurn`，且免费打脸每次只走 1 步浪费多轮 GPU 往返。
- **具体修复方案（尊重 259 统一到 `OmegaHistoryPilot` 与 261 `_fastLeafEval` 分档，绝不反复横跳）**：
  1. **收紧 `maxM` 并修正 `qScale`（同时解决 32-sim 稀释与 64-sim `_fastLeafEval` 深度不足）**：
     - 将 `maxM` 改为 `Math.Clamp(_simulationBudget / 4, 2, 8)`（`sims=32` 时 `maxM=8`，3 轮减半，冠军获 8–10 visits；`sims=64` 时 `maxM=8`，冠军获 **18–24 visits**，在**保留 261 `_fastLeafEval=true` 的 5×–8× 吞吐红利**前提下，让 PUCT 树本身有足够深度走完本回合 + 敌方反打）；
     - 将 `GumbelCVisit` 从 `24.0` 调回 `12.0`（降低 1-visit 噪声放大倍数）；
     - 将 `Visits >= 4` 即硬跳 `±4.0` 的 `termBonus`（257 从 `±20` 降到 `±4`）进一步平滑为 `±1.5 * min(visits, 16) / 16`，避免 4 粒子偶然终局压出 one-hot 假目标。
  2. **修补低预算（`sims <= 32`）叶尾细节**：
     - 保持 261 的分档策略（`sims >= 64 && maxSearchTurns >= 1` 继续 `_fastLeafEval = true`，不回退）；
     - 在 `sims <= 32` 的 `CompleteOwnTurnTailsAsync` / `CompleteEnemyTailsAsync` 中，仅在严格满足 259 §5.3 安全守卫（非潜伏 `Ambush`、非 `CombatDamageByLife` 错算、不拿高攻撞主战者圣盾 `Barrier`）前提下，单步批量清空安全免费打脸，并修复 `_maxSearchTurns == 0 && atHorizon && LeafActive == viewer` 时漏掉收尾的问题。
  3. **统一训练与评估的搜索器及换牌/抉择口径**：
     - 沿 259 方向将 Stage 5 自博弈也迁至 `OmegaHistoryPilot`（彻底消除双搜索器维护与口径分裂）；在 Stage 4/5 尚未产出 `KindStopChoice` 监督前，给 `OmegaHistoryPilot` 提供开关仅在有训练支撑的权重上启用 `KindStopChoice` / 自回归前缀（或统一在 Stage 4/5 录制时即输出自回归前缀步）。

### P0-5：修复编码侧 4 个直接损害策略上限的真 BUG（`OmegaEncoder.cs`）
1. **法术/谢幕曲 `PendingChoice` 丢失 `sourceEntity`（L847–850）**：
   - **修法**：当 `sourceEntity` 不在 `entityIdToToken`（例如已进入墓地/堆叠/消失的法术或谢幕曲随从）时，若 `cursor < MAX_TOKENS`（可预留 1 槽），用其 `CardDef` 构造一个 `zone = 15`（或专门的源事件槽）实体 Token 写入序列并把 `srcTok` 指向它；同时优先从 `runner.PreAction?.Subject` / `runner.Vm.Frames.LastOrDefault()?.Scope.Source` 按 `EntityId` 在 `Cemetery`/`Banished` 回查，而非仅 `s.GetLive`。这样法术选目标、谢幕曲选目标立刻重新获得完整的 AST 规则语义。
2. **`PendingChoice` 盲化敌方暗手目标（L1013–1025）**：
   - **修法**：对 `!isVisibleToViewer` 的敌方手牌目标，**不要提前 `actDst[a] = 0; continue;`**；先查 `entityIdToToken.TryGetValue(cid, out int dt)`，将 `actDst[a] = (byte)dt`（仍绝不读取 `ent.Def` 任何隐藏字段，100% 遵守战争迷雾）。这样弃牌/偷牌/揭示类抉择能直接利用 `OpponentBeliefNet` 与公开在手回合/增幅特征精准狙击核心牌。
3. **`foeDamageReduced` 把所有伤害修正与上限折叠为 0（L376–377, 407, 494, 509, 551, 585–593）**：
   - **修法**：拆分为真正免疫（`ImmuneDamage || ImmuneCombatDamage` → 0）与数值修正（调用/近似引擎伤害修正后的有效单段伤害：`min(max(0, dmg + flatMod), cap)`），绝不再把减伤 1 点、上限 4 点或**增伤**错误折叠成 `effDmg = 0` 和 `lethal = 0`。
4. **`SelectMode` 候选特征撞车与 AST 遍历不全（L917–999, 1147–1329）**：
   - **修法**：
     - `FindFirstChooseMode` 递归覆盖 `LoopNode`/`InvokeAbilityNode`/`SelectTargetNode`/`SequenceNode` 等所有容器节点；
     - 即使 AST 静态摘要相同，也必须把 **分支自身编码区分开**：在 `SelectMode` 候选的 `actFeats`（利用已清空的 `af+0..1` 或预留槽）写入 `modeIndex / maxModes`、分支内召唤衍生卡的 `CardId`（写入候选 Token 的 `cardIndices` 让模型直接读衍生卡 AST！），并修正 `ModifyStatsNode`/`ModifyKeywordNode` 对敌方目标误加 `aid` 而非 `harm` 的符号错误。

### P0-6：修复 `SPO + dual_clip` 提前掐死负优势梯度的数学 BUG（`train_policy_ppo.py`）
- **问题定位**：`train_policy_ppo.py:1686-1705`。259 号文档为了防止 SPO 在大比率下梯度爆炸，将 `log_ratio` 的 `ratio_clamp` 从 `3.0` 收紧回 `±1.5`（对应 $r \in [0.22, 4.48]$）并叠加了 `dual_clip = 3.0`。但当 `policy_objective == "spo"`、`clip_eps = 0.15`、`action_adv < 0` 时，SPO 尾部惩罚使 `surrogate = (-3r + 2.3) * |A|` 在 **`r = 1.767`** 就提前触碰 `dual_bound = -3.0 * |A|`，之后 `torch.maximum(surrogate, dual_bound)` 直接将梯度清零——既抹掉了策略梯度，也抹掉了 SPO 本身用于把坏动作拉回 trust region 的线性拉回力。
- **具体修复方案（守住 259 梯度防爆红线，绝不放宽 `log_ratio` 上限）**：
  - **严格保留** 259 设定的 `log_ratio` 截断 `±1.5`（注意这是对 `log_ratio` 截断，绝不可放宽到 `2.0` 否则 $e^2 \approx 7.39$ 会重新触发梯度爆炸）；
  - 将 `dual_clip = 3.0` 限定在 `policy_objective == "ppo"` 分支，对 SPO 取消 `r = 1.767` 的过早硬截断，让 SPO 在有界区间 $r \in [0.22, 4.48]$ 内保持完整的平滑线性拉回斜率。

### P0-7：修复额外回合与敌方回合抉择破坏 `turnBoundaries` / `wonThisTurn`（`OmegaOnPolicyTrajectory.cs`）
- **问题定位**：`OmegaOnPolicyTrajectory.cs:676-681, 788-809`。额外回合（如超越/次元跃升）中 `state.TurnNumber` 不递增而 `ExtraTurnsStarted` 递增，导致额外回合边界丢失、上一回合被误标 `wonThisTurn = 1`；且后手在先手回合 `T` 内做 `PendingChoice` 时，`turn.Turn > st.TurnNumber` 会跳过后手自己的回合 `T`。
- **具体修复方案**：
  - 用单调递增的复合回合序 `turnOrdinal = (state.TurnNumber, state.ExtraTurnsStarted, runner.ActivePlayer)`（或直接在 `PlayAsync` 维护一个每当回合切换/额外回合开始就 `+1` 的 `int turnSegmentId`）替代 `(state.TurnNumber, ActivePlayer)`；
  - `next` 边界查找直接按 `segmentId > st.SegmentId && turn.Active == st.Player` 查找；`wonThisTurn` 判断 `st.SegmentId == finalSegmentId`。3 行代码彻底根治。

---

## 三、P1 核心训练效果与算法提分方案（从 7 分冲向满分的关键）

### P1-1：修复 `train_policy_ppo.py` LR 调度步数虚高 1.5–2× 与回滚 `kl_lr_scale` 不累乘
1. **步数统计对齐**（`train_policy_ppo.py:2498-2501`）：将 `train_row_count` 改为严格与 `ppo_train_epoch:1358` 一致的 `int((t["is_online"] & valid_mask_all).sum())`，修复 PFSP 联赛和 Exploiter 中 warmup 拉伸 1.5–2×、cosine 衰减走到一半就截断的问题。
2. **回滚衰减累乘**（`run_v2_ppo_sprint.py:705-715`）：晋升拒绝后把衰减后的 `rb_state_path` 同步写回 `screened_checkpoint = (cur_pt, cur_rnet, rb_state_path)`，确保连续两次晋升失败能正确累乘 `0.6^2 = 0.36` 而不是死锁在 `0.6`。
3. **`target_kl` 触发批计入统计**（`train_policy_ppo.py:1884-1895`）：触发 `actor_stopped` 的当前批应计入 `skipped_updates += 1`；若按 P0-3 方案走“仅更新特权 Critic”，则该批的特权 Critic 更新不必丢弃。

### P1-2：修复 `pfsp_league.py` 老对手饥饿反馈循环（守住 259 不复活弱对手的原则）
- **问题定位**：`pfsp_league.py:181-193`。259 号文档废除了 256“向 0.5 衰减胜率（复活弱对手）”的做法，改为对采样权重乘以 `freshness = max(0.50, exp(-age / 48))`；但这会无差别把久未交手的**强敌/难缠职业**采样权也压低 50%，造成“越久不打越难被抽到”的循环遗忘盲区。
- **具体修复方案（绝不退回 256 胜率衰减）**：
  - 仅对已被打爆的高胜率简单对手（如胜率 > 65%）保留 `freshness` 衰减；对难缠/胜率接近或低于 50% 的老对手，移除 50% 衰减惩罚，保持中性 `1.0` 并给予轻量 UCB 探索保底（如 `min(1.25, 1.0 + 0.005 * age)`）。

### P1-3：重构 Stage 4 → Stage 5 课程配比，打破教师上限天花板
- **问题定位**：`OmegaTrainingPipeline.cs:845-905, 1325-1449` + `train_omega.py:521-554, 1129`。
  - Stage 4-BC 67% 与 DAgger 75% 对阵弱贪心，且 DAgger 专家仅 `w=4,d=3`；
  - Stage 5 每代仅 280 局却无权重硬混入 1,780 局 Stage 4 旧数据；`train_omega.py` 中 259 已移除 `--kl-lr-target` 刹车逻辑但残留死 CLI 参数与 checkpoint 字段。
- **具体修复方案**：
  1. **提升 Stage 4 对局质量**：Stage 4-BC 将 Beam Teacher 内战比例从 33% 提高到 **60%**（保留 40% vs Greedy 覆盖碾压/斩杀盘面）；Stage 4-DAgger 默认教师统一升至 `(w=5, d=4)`，且对手分布改为 50% Beam Teacher + 50% Greedy（直接复用 `CollectStrongTeacherDagger` 逻辑，删除重复代码）。
  2. **Stage 5 消除稀释同时防灾难性遗忘（遵守 257–259 共识）**：
     - 取消把 1,780 局 Stage 4 数据直接与 280 局自博弈等权硬拼的做法；
     - **保留 257–259 防遗忘共识**：Gen ≥ 2 以当轮+上一代自博弈为主，严格通过 `--replay-bc-fraction 0.10~0.15`（或高质量 DAgger 回放 + 5% Drills）控制旧数据占比，既防止裸网胜率从 75.4% 掉回 68.3%，又不让旧教师稀释自博弈梯度；
     - **直接删除** `train_omega.py` 中 259 已废弃的死参数 `--kl-lr-target` 和无用的 `ema_rnad_kl` 状态字段（不要重新接回单向棘轮刹车）。
  3. **尽快切入在线 PPO**：不要把大量算力耗在 Stage 5 多代离线 Gumbel 上；Stage 4-BC → Strong DAgger → 1–2 代高质量搜索自博弈（验证 Gate-4B ≥ 78%、Gate-5B = 12/12）后，立刻进入 `run_v2_ppo_sprint.py` 纯在线 SPO + PFSP + 残局重分析主循环。

### P1-4：修复精确斩杀搜索哈希碰撞与 `GumbelSearchPilot` 抉择分支锁定偏差
1. **`GumbelSearchPilot.ComputeTurnStateHash`（L2370–2409）**：补齐己方场上随从的 `storm`、`rush`、`ambush`、`barrier`、`bane`、`cannot_attack`、`max_attacks_per_turn`、`EnteredTurn`，以及己方手牌的 `ctr:x`、`fuse_count`、`Attack`、`Life`（与 `HandSig` L2147–2153 对齐），避免给随从贴疾驰/多攻的斩杀顺序被错误剪枝。
2. **`GumbelSearchPilot.MulliganAsync`（L432–542）**：T1 视野太短却用 `MulliganQScale = 3.5` 强行覆盖先验；改为至少模拟到己方 T2 结束（或把 `MulliganQScale` 降至 `1.0` 并在在线 PPO 中交给真实终局回报学习换牌）；同时修复 L496 当 `TryPlayOpeningActionAsync` 结束回合时静默丢弃 rollout 的逻辑。
3. **`OmegaHistoryPilot.CreateParticleSamplerAsync`（L1368）**：在 `OmegaSearchReanalysis`（牌表 100% 在训练集内）中，去掉无条件 20% 丢弃粒子后验的退化回退（仅在未知构筑评估时保留 5–10% 平滑底噪）；并将默认粒子数从 `32` 提至 `64`（配合增量过滤的轻量化），大幅减少重放回溯。
4. **`OmegaEncoder.cs` 补齐 3 项高价值游戏状态特征**（无需扩维，复用现有/保留槽即可）：
   - Token 0 补 `own.ExtraTurnsPending > 0` 与 `foe.ExtraTurnsPending > 0`；
   - 实体 Token 补护符 `EngagedThisTurn` 与手牌 `FusedThisTurn`；
   - `WriteCommonTokens` 修复 `handTracker == null` 时把已公开回手牌从 `obsOppBag` 误剔除的 BUG（L1810）；
   - `PlayCard` 动作特征中 `morePlayable` 计入 `own.ExArea`，`stormDmg` 改读动态 `HasEffectiveKeyword(subj, StormKeyword)`。

---

## 四、P2 训练与推理吞吐 / 显存提效方案（直接加快训练速度 2×–4×）

### P2-1：安全降低 Python 训练循环同步开销（严守 259/261 有限性保护红线）
- **问题定位**：
  - `train_policy_ppo.py:1879-1880` 每步 `torch.stack(...).tolist()`；
  - `train_omega.py:853` 每步 `bool(is_finite.item())`（系 259 号文档刻意恢复：若仅在 GPU 清零梯度但照常执行 `Muon.step()`，Muon 会拿旧动量走满一整步正交更新）。
  - 同时发现 `omega_optim.py:300-301` 存在潜在 BUG：`ModelEma.update` 在 `valid` 为 GPU 张量且 `num_updates < warmup_steps` 时从不递增 `num_updates`，导致 warmup 永久卡死在 0。
- **具体修复方案（不退回 258 的“清零梯度却照常 step Muon”险招）**：
  1. **先修 `ModelEma.update` 的 `num_updates` 计数 BUG**（`omega_optim.py:300-301`）。
  2. **SFT (`train_omega.py`)**：在 `Muon.step()` 与 `AdamW` 未支持 GPU 侧“无同步真跳过动量+权重更新”之前，**保留 259 的 `is_finite.item()` 防护**（单步同步代价远小于 Muon 旧动量毒化权重）；仅当未来给 `Muon.step()` 补齐 GPU-side `valid` `torch.where` 真跳过分支后，再移除该 `.item()`。
  3. **PPO (`train_policy_ppo.py`)**：保留 249/261 的 NaN 有限性防护，优先把纯监控统计与非关键标量移出热路径；若实测 `.tolist()` 成为瓶颈，仅在 GPU 侧确认有限性守卫完备的前提下改为 1 步延迟异步 pinned D2H。

### P2-2：修复 PPO 数据加载的 4×–8× 带宽膨胀与宽页回退循环
- **问题定位**：
  - `train_policy_ppo.py:589-621` 在 CPU 把 `uint8`/`int16` 预先展开成 `int64`/`float32`；
  - `training_columns.py:624-625` `OnlineColumnarView.fetch_batch_into` 用 `col[sel]` 分配临时张量再二次拷贝；
  - `train_policy_ppo.py:1380, 1578-1663` 未按单页/宽页分桶，只要一个 batch 混进 1 条宽页记录就掉入逐行 Python 循环。
- **具体修复方案**：
  1. `OnlineColumnarView.fetch_batch_into` 改为 `torch.index_select(col, 0, sel_t, out=dest)`（零临时分配）；
  2. `_load_online_columns` 保持原生 `uint8`/`int16` 传输至 GPU 后再 `.long()`/`.float()`（PCIe H2D 带宽与 CPU 内存立减 4×–8×）；
  3. 复用 `train_omega.py:586-601` 的单页/多页分桶策略，把 `page_count == 1` 和 `page_count > 1` 分开组批，99% 的普通 batch 永远走纯 GPU 向量化快路径；
  4. `train_omega.py:654-666` 宽页 batch 直接复用已预取到 GPU 的 `buffered_columns`，不再二次读 mmap 和重传 H2D。

### P2-3：修复 C# CUDA 批收集器早刷失效、小批拆散与锁外释放（严禁引入 Windows `TimerQueue`）
- **问题定位**：`OmegaInference.cs:1851-1857, 1983-2032, 2495-2514`。
- **具体修复方案**：
  1. **修复 `idleCap` 早刷失效**（补完 261 §5.2）：在 `GatherBatchesAsync` 中，若 `Volatile.Read(ref _idleDispatchers) > 0` 且 channel 暂时为空且已有非空 bucket 等待超过 50µs，直接将该 bucket 标记到期并 flush（注意只 flush 实际非空 bucket，避免重犯 258 `earliestDeadline = 0` 提前退出的问题）。
  2. **优化短自旋但不引入 `CancellationTokenSource.CancelAfter`**：257 号文档已明确移除按批 `CTS`/`CancelAfter` 以规避 Windows 15.6ms 定时器粒度与全局 `TimerQueue` 锁争用，**绝不可改回定时器**；仅需在 `SpinWait` 达到 `NextSpinWillYield` 后调用轻量 `Thread.Sleep(0)` 让出时间片即可缓解烧核。
  3. **取消小批拆散**：`SubmitBatchAsync` 不再把 `< maxBatch` 的整批（如 16–64 个叶节点）拆成 N 个单条 `SubmitAsync`（省去 N 次 `TCS`/字典/信号量开销），改为作为单个 group 写入 `_channel`（保留 259 的跨协程合批能力）。
  4. **锁外释放**：`DisableFaultedCudaClient` 将 `faulted.Dispose()` 移出 `_daemonLock` 锁体，避免同步 `Wait(500)` 卡死全并发线程。

### P2-4：优化 `NativeSimdInferencer` 5× 信念裁剪与内存复用
1. **按职业预索引合法构筑卡**（`OmegaInference.cs:590-638`）：初始化时为每个职业 `0..7` 预存合法非衍生卡索引数组 `int[][] _constructibleByClan`，信念层 `_belDeckW` 和 `_prototypeW` 仅对这 ~15–20% 的合法卡做点积，直接砍掉 **~80% 信念层 FLOPs**；同时删去 V5 中 `SlotMass` 的死写入（L819–824），并将 `EncodeEntityRelations` 里的 `MathF.Exp` 提到外层循环预计算 `O(activeLen)`。
2. **不再投入 `GumbelSearchPilot` 改造（对齐 259 瘦身决策）**：259 §5.1 已决定逐步退役 `GumbelSearchPilot`、统一到 `OmegaHistoryPilot`；因此无需再为 `GumbelSearchPilot` 开发波次批处理，集中精力完善 `OmegaHistoryPilot` 即可。
3. **跨前缀复用 `IncrementalFilter` 与清理 `pairSnapshots`**：
   - `OmegaSearchReanalysis.cs:65-68` 按母局复用粒子过滤器而非每条前缀从 T0 重放（此项落地后再考虑将粒子数从 32 提至 64，切忌未复用先加倍粒子数）；
   - `OmegaOnPolicyTrajectory.cs:545-553` 每对 `(2k, 2k+1)` 消费完立刻 `TryRemove` 释放 `CloseStateSnapshot`；跳过 `outcomeValid == false` 的超长局落盘。
4. **多步换牌/抉择缓存主干输出（可选 P2 进阶）**：若换牌/多选在采集期耗时占比高，可在 `NativeSimdInferencer` / CUDA 守护进程增加 `EncodeState` + `ScoreActions` 两段缓存（与 `train_policy_ppo.py:947-951` 一致），避免 4 步换牌重复算 4 遍 6 层 Transformer。

---

## 五、取舍与裁剪清单（防止项目无限臃肿、保证尽快开训）

> **核心原则**：在第一个真正打赢 Beam Teacher `(w=5, d=4)` 的权重诞生之前，**任何不能直接提升棋力或训练速度的新功能都不应该加**。

### 明确建议【不做 / 延后】的项目
1. **不做**：新增更多验证脚本、契约审计字段、模型注册表/历史档案、暴露审计扩展。现有契约已足够，继续加只会增加维护面。
2. **不做**：把 `SymbolicAstEncoder` 改成按 batch 动态子集编码。当前卡池几百张卡，V5 静态分桶已经很快；等扩展到 2000+ 张跨版本全卡池时再改。
3. **不做**：在 `OmegaEncoder.cs` 中继续堆复杂的人工战术启发式（例如复杂 overkill 背包估算）。把现有 `foeDamageReduced` / `SelectMode` / `sourceEntity` / 暗手目标这 4 个**信息丢失 BUG** 修好，比写 200 行手工启发式强得多。
4. **不做**：在尚未跑通第一轮 V5 完整训练前就大改网络结构（例如改 MoE、改 12 层、改全新信念架构）。当前 V5（6L/256d/10.8M + 梯度稳定）容量完全足够在单卡/双卡上打爆 Beam Teacher，瓶颈在于**上面的 P0/P1 逻辑 BUG 和训练配方**，而不是模型不够复杂。

### 明确建议【做减法 / 合并】的项目
1. **合并两套搜索器（最关键的架构瘦身）**：目前同时维护 159KB 的 `GumbelSearchPilot.cs` 和 97KB 的 `OmegaHistoryPilot.cs`，不仅导致 Stage 5 训练与 Gate-5A 评估口径撕裂，而且每次修 BUG 都要改两份。建议以 `OmegaHistoryPilot`（已有 lockstep 波次批处理、双向 PUCT、观测哈希 TT）或增强版 `GumbelSearchPilot` 为**唯一主力搜索器**，把另一套逐步冻结/归档。
2. **删除死代码**：清理 `train_omega.py` 未接线的 `--kl-lr-target`（若不启用）、`GumbelSearchPilot.cs` 未引用的 `QuickEvaluateAfterRootChoiceAsync` 与死变量 `ComboSeedKey`、`OmegaInference.cs` V5 死代码 `SlotMass` 累加。

---

## 六、最短开训落地路线图（按投入产出比排序）

| 阶段 | 改动项 | 预计工作量 | 预期收益 |
|---|---|---:|---|
| **Day 1（止血，必做）** | P0-1 修 `distill_snapshot_pool` 9 槽元组崩溃；P0-2 修 `run_v2_ppo_sprint` `args.workers` 崩溃；P0-3 修 `actor_stopped` 主干/AST 梯度泄漏（早停后仅训特权 Critic）；P0-6 修 `SPO + dual_clip`；P0-7 修额外回合 `turnSegmentId` | 小（~0.5 天） | 消除所有必崩点和静默梯度漂移，确保 PPO 冲刺与蒸馏全程稳定 |
| **Day 2（提棋力，必做）** | P0-4 修 `OmegaHistoryPilot` 预算稀释/`_fastLeafEval`/OOD 抉择与对齐 Stage 5 评估；P0-5 修 `OmegaEncoder` 4 处信息盲区；P1-1 修 PPO LR 步数与回滚累乘；P1-2 修 PFSP 饥饿循环；P1-4 修精确斩杀哈希碰撞 | 中（~1–1.5 天） | 彻底解除 Gate-5A 38.4% 与策略信息盲区瓶颈 |
| **Day 3（提速 + 开训）** | P2-1 修 `ModelEma` warmup 计数 BUG（保留 259/261 有限性保护）；P2-2 修 PPO 4×–8× H2D 膨胀与单/宽页分桶；P2-3 修 C# 批收集器 `idleCap` 早刷与小批拆散；P1-3 调优 Stage 4→5 配方后**立即启动 V5 正式训练** | 中（~1 天） | 训练与采集吞吐提升 2×–4×，立刻产出第一版 V5 真实棋力基线 |

---

## 七、与近 5 篇审阅文档（257–261）防反复横跳交叉核对表

完成独立源码审阅与初稿后，已逐项核对 `257`、`258`、`259`、`260`、`261` 五篇编号文档，主动拦截并修正了 **8 处**潜在“反复横跳”冲突：

| 核对项 | 近 5 篇文档演进轨迹（257–261） | 本文（262）最终裁定（零反复横跳） |
|---|---|---|
| **1. `OmegaHistoryPilot` `_fastLeafEval`** | 258 为低预算加叶尾补全 → 260 指出高预算慢 5–10× → 261 按预算分档（`sims>=64` 开 `_fastLeafEval=true`） | **不取消 `_fastLeafEval=true`**；改为收紧 `maxM = Clamp(sims/4, 2, 8)` 让 64-sim 冠军拿到 18–24 visits，同时保住 261 吞吐红利与搜索深度 |
| **2. `SPO + dual_clip` 与 `ratio_clamp`** | 258 放宽 `ratio_clamp` 到 `3.0` → 259 收回 `±1.5` 并加 `dual_clip` 防爆 | **严守 `log_ratio` 截断 `±1.5` 不放宽**（避免 $e^2=7.39$ 重演爆炸），仅取消 SPO 在 `r=1.767` 的过早 `dual_clip` 梯度归零 |
| **3. `train_omega.py` BF16 `.item()` 检查** | 257/258 移除 `.item()` → 259 刻意恢复（防止清零梯度后 `Muon.step()` 用旧动量走满步） | **不回退 259**：在 `Muon.step()` 实现 GPU 侧真跳过动量更新前，保留 `is_finite.item()`，仅修 `ModelEma.update` 的 `num_updates` 计数 BUG |
| **4. `actor_stopped=True` 处理** | 257 继续训 → 258 改 `break` → 259 改回继续训 → 261 加 `detach_heads` 护主干 | **不退回 258 裸 `break`**：沿 259/261 路线，仅补全 261 遗漏的两处反传泄漏（`forward()` 透传 `detach_heads` + 早停时跳过 `bel_*` 对 `ast_enc` 更新） |
| **5. `GatherBatchesAsync` 定时器 vs 自旋** | 257 删除 `CTS`/`CancelAfter`（避 Windows 15.6ms 粒度与 `TimerQueue` 锁） → 261 加 `idleCap` | **严禁加回 `CTS`/`CancelAfter` 定时器**；仅修 261 `idleCap` 未更新 deadline 导致早刷失效的 BUG |
| **6. `Stage 5 Gen>=2` 回放占比** | 257/258/259 一致要求保留 10%–15% BC/DAgger 回放防灾难性遗忘 | **不彻底删除回放**：改为去掉 1,780 vs 280 的无权重硬混，保留受控 `10%–15%` 回放比例 |
| **7. `train_omega.py` `--kl-lr-target`** | 259 刻意删除单向棘轮刹车，仅残留死 CLI 参数 | **直接删除死参数**，不重新接回棘轮刹车 |
| **8. `PFSP freshness` 与退役 `GumbelSearchPilot`** | 259 废除 256 胜率向 0.5 衰减、并规划退役 `GumbelSearchPilot`；261 发现 `exp(-age/48)` 误伤冷门强敌 | **不退回 256 胜率衰减**（仅衰减已打爆的简单对手）；**不再投入改造 `GumbelSearchPilot`**，统一收口到 `OmegaHistoryPilot` |
