# 257 · Reshadow-Omega 开训前架构与代码逻辑深度审阅及多维度满分方案

> **审阅范围**：直接审阅当前工作区核心训练与仿真代码（`tools/reshadow_omega/*.py` 与 `tools/decksearch/Omega/*.cs`），未参考既有审阅文档，不考虑历史权重兼容性。  
> **审阅原则**：只聚焦**直接影响训练效果（棋力上限/收敛稳定性）、训练速率/硬件吞吐**的架构问题与实锤 BUG；不建议任何校验、历史归档、模型台账等训后工程。  
> **核心结论（Go / No-Go）**：系统整体底座非常扎实（战争迷雾契约、OTRAJ009 子步对数概率、V4 架构、SPO/特权 Critic、共享内存 CUDA Graph 均已对齐），**不存在需要推倒重来的底层缺陷**。但当前代码里有 **8 个高杠杆 P0 级 BUG/瓶颈**（集中于特征错位、Stage 5 自博弈退化根因、历史树先验偏置、重分析样本被腰斩、以及高频 GPU-CPU 同步与 CPU 分配），**修复工作量不大（均为局部精准改动），建议先修完 P0 项后立即开训**，P1/P2 留到拿到首轮基线后再按收益迭代，切勿无限期推迟开训。

---

## 一、多维度现状评分总览

| 评估维度 | 当前评分 | 满分差距核心归因 |
|---|---:|---|
| **1. 神经网络架构与表征（`omega_core.py` / `OmegaEncoder.cs`）** | **8.5 / 10** | 公开敌方手牌特征下标左移错位 + 减费缩放不一致 + 追踪器遮蔽；AST 编码每微批全卡池重算；`forward(compute_aux=False)` 被忽略 |
| **2. 课程训练与自博弈蒸馏（`train_omega.py` / `GumbelSearchPilot.cs` / `OmegaTrainingPipeline.cs`）** | **6.5 / 10** | Stage 5 裸网退化（75.4%→68.3%）与 Gate-5A 偏低（38.4%）有明确根因：1-ply 浅搜索、`termBonus=±20` 单访尖峰、Gen≥2 丢弃 BC 语料 + 滑动锚点、`valComposite` 选模与非策略 loss 权重压制 |
| **3. 在线 RL（SPO/PPO + 特权 Critic + PFSP + Exploiter）** | **7.8 / 10** | 重分析 1024 根每 epoch 被静默截断丢弃 45%–69%；`target_kl` 早停连带掐断 Critic/Belief/重分析更新；PFSP `snap_every` 死逻辑导致长冲刺前期缺对手；Exploiter 默认 `ema_td(0.997)` 锚死在旧主网；默认配置回滚崩溃 |
| **4. 树搜索与信念过滤（`OmegaHistoryPilot.cs` / `OpponentRosterBelief.cs` / `OmegaSearchReanalysis.cs`）** | **7.2 / 10** | 敌方动态节点 `logit-max` 与 `logit-lse` 归一化不一致导致首个世界动作先验虚高 5–20×；重分析未接入 `OpponentRosterBelief` 且仅限 T5–T9；`GetRosterHypotheses` 遇任意公开/衍生手牌直接退化为空 |
| **5. 训练与采集吞吐效率（CUDA 守护进程 / 列缓存 / C# 采集器）** | **7.4 / 10** | `Muon.step()` 与 `train_omega.py` 每步全量 GPU→CPU 同步；采集器无搜索模式下每步白做 `CanonicalActionKey` 拼接；CUDA RPC 每批 P/Invoke 查环境变量 + 全局 `TimerQueue` 锁；AoS→SoA 跨步拷贝与蒸馏逐条 `.cpu()` 同步 |
| **综合评分** | **7.5 / 10** | **修完 8 项 P0 可达 8.8+ 并立即开训；落地 P1 可达 9.5+** |

---

## 二、开训前取舍清单（先看这里再决定改什么）

为避免项目无限期膨胀、迟迟不开训，以下严格按**投入产出比（ROI）**分三档：

### 🔴 P0：开训前必改（8 项，高收益、低改动量，改完立刻开训）
1. **修复敌方公开手牌特征错位与遮蔽**（`OmegaEncoder.cs:1539-1555`）—— 直接修掉特征污染。
2. **修复 `OmegaHistoryPilot` 敌方动态动作先验 5–20× 偏置**（`OmegaHistoryPilot.cs:71-75`）—— 1 行改完，立竿见影改善重分析与搜索质量。
3. **修复 `termBonus=±20` 单访问尖峰 + `DanihelkaCVisit` 过放大**（`GumbelSearchPilot.cs:985,1003` & `OmegaHistoryPilot.cs:729,761,1078`）—— 消除 1 次随机决定化造出的伪 one-hot 蒸馏毒标签。
4. **修复 `SearchAdvice.batches` 静默丢弃一半重分析根节点**（`search_reanalysis.py:35-43`）—— 让昂贵的 64-sim MCTS 重分析 100% 进梯度。
5. **消除 `Muon.step()` 每步冗余 GPU→CPU 同步**（`omega_optim.py:89-90`）—— 几行代码解除训练步流水线停顿。
6. **消除纯在线采集器 100% 死算的 `CanonicalActionKey` 分配 + CUDA RPC 每批环境变量/定时器锁**（`OmegaHistoryPilot.cs:367`、`OmegaInference.cs:2003-2010,2217-2228`）—— 直接提速采集吞吐。
7. **修复 Stage 5 课程退化四连击**（若要重跑 Stage 5：`OmegaTrainingPipeline.cs:859,876`、`train_omega.py:740,770`）；若**直接从已有 V4 权重进在线 PPO 冲刺**，此项可延后。
8. **修复 PPO `snap_every` 死逻辑、回滚 `emaRnetSha256` 崩溃与 Exploiter `ema_td` 锚死**（`run_v2_ppo_sprint.py:676`、`train_policy_ppo.py:2576`、`train_exploiter.py:165`）。

### 🟡 P1：拿到首轮基线后、大算力冲刺前落地（提速 1.5–2× & 稳步涨分）
- Actor `target_kl` 早停与 Critic/Belief/重分析解耦（早停只停 Actor，不饿死 Critic）。
- `OmegaSearchReanalysis` 接入 `OpponentRosterBelief`、放宽回合窗口（T3–T12）、过滤前置到 `Restore` 之前并移除全局 `createStateLock`。
- `train_omega.py` 选模口径修正（剥离 `bc_val` 稀释、按 `source_weight` 评估、调整 Stage 5 非策略权重）+ 异步跳过非有限步（延迟同步替代每步 `.item()`）。
- `distill_snapshot_pool.py` 教师预计算向量化 + 双缓冲预取；`OmegaEncoder` 热循环零 LINQ 分配 + 消除 >64 动作三次拷贝。
- `OpponentRosterBelief` 补齐 `FuseMaterial` 计数并支持带公开/衍生手牌的局面的条件采样。
- `NativeSimdInferencer` 补齐 `ActionFeatureDim=28` 的 AVX2 FMA 尾块与稀疏候选集迭代。

### 🟢 P2：冲 10/10 满分的中长期架构升级（首轮训练前绝对不要动）
- Stage 5 搜索从 1-ply `GumbelSearchPilot` 升级为多步双向信息集树（`OmegaHistoryPilot`）并补全波次批量扩展（消除树下降期 `batch=1` 推理）。
- 共享内存推理协议从 AoS（结构体数组）升级为 SoA（列式布局），彻底消灭守护进程 CPU 侧跨步 `np.copyto`。
- 在线 PPO 冲刺采用常驻 Python Learner 进程（消除每轮冷启 CUDA/解析 AST/建图开销）+ 异步 Exploiter 切 GPU 微批分时。
- `SymbolicAstEncoder` 引入批量激活卡子集编码或 `torch.compile` 融合图。

---

## 三、分维度问题诊断与满分具体方案

### 维度 1：神经网络架构与特征编码（当前 8.5 / 10）

#### 发现 1.1 [P0 BUG] 敌方公开手牌特征下标左移错位 + 减费缩放 2× 偏差 + 追踪器遮蔽
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs:1539-1555` vs `1775-1781`
- **根因**：
  1. `WriteVisibleEntityToken` 契约是：`off+3 = (BaseCost - effCost)/10f`，`off+6 = MaxLife/10f`，`off+7 = Follower`，`off+8 = Spell`，`off+9 = Amulet`。
  2. 但 `EncodeCommonTokens` 处理 `fh.IsRevealed` 敌方公开手牌时，把 `Follower/Spell/Amulet` 写进了 `off+6 / off+7 / off+8`（把随从标志写进血量上限槽，法术写进随从槽，护符写进法术槽），且 `off+3` 除以 `5f` 而非 `10f`。
  3. 更隐蔽的是 `if (sv?.KnownCardId ...)` 排在 `else if (fh.IsRevealed ...)` 前面：一旦敌方公开手牌同时被 `PublicHandTracker` 追踪（如回手、检索、衍生牌），直接命中第一个 `if`，跳过整个 `else if`，导致 `effCost / 减费 / 攻 / 血 / 卡种 / 增幅` 全部为 0。
- **满分修复方案**：
  - 将 `if (sv?.KnownCardId ...)` 与 `if (fh.IsRevealed ...)` 拆分为独立逻辑：先确定 `cardIndices[cursor]`（优先 `fh.IsRevealed` 真实定义，其次 `sv.KnownCardId`），再只要 `fh.IsRevealed && fh.Def != null` 就按与 `WriteVisibleEntityToken` **完全一致**的下标与缩放写入 `off+2..9` 与 `off+20`（`off+3` 改为 `/ 10f`，`off+6` 写 `BaseLife/10f`，`off+7/8/9` 写 `Follower/Spell/Amulet`）。

#### 发现 1.2 [P1 BUG] Extra Turn 导致 `TurnNumber` 与 `OwnTurnsStarted` 口径错位，污染辅助头标签
- **位置**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:687-692, 714, 810-816`；`OmegaHistoryPilot.cs:899`
- **根因**：`turnBoundaries` 记录 `PlayerState.OwnTurnsStarted`（额外回合会递增），而 `OnPolicyStepRecord.TurnNumber` 记录 `state.TurnNumber`（额外回合不递增）。超越/额外回合卡组在额外回合内，`FindIndex(turn => turn.Active == st.Player && turn.Turn > st.TurnNumber)` 会错误匹配到**当前额外回合起点**（时间倒流），`wonThisTurn` 会误标前一回合，且 `lastCapturedTurn` 会屏蔽额外回合的焦灼残局捕获。
- **满分修复方案**：
  - `turnBoundaries`、`OnPolicyStepRecord.TurnNumber`（或新增/复用 `OwnTurnsStarted` 语义）和 `lastCapturedTurn` 统一使用 `state.Players[active].OwnTurnsStarted` 作为回合边界键，保证额外回合与普通回合单调递增且严格对齐。

#### 发现 1.3 [P1 细节] `omega_core.py` 的 `forward(compute_aux=False)` 参数被静默忽略；`EncodePendingChoice` 注入实体传 `availPp: 0`
- **位置**：`tools/reshadow_omega/omega_core.py:1123-1131`；`tools/decksearch/Omega/OmegaEncoder.cs:966`
- **根因**：
  - `ReshadowOmegaModel.forward` 接收 `compute_aux: bool = True`，但调用 `encode_state` 时写死了 `compute_aux=transition_action is None`，导致显式传 `compute_aux=False` 仍执行 `aux_head`。
  - `EncodePendingChoice` 第 831 行已算出 `availPp`，但第 966 行注入实体 Token 时写死 `availPp: 0`。
- **满分修复方案**：
  - `omega_core.py:1130` 改为 `compute_aux=compute_aux and transition_action is None`。
  - `OmegaEncoder.cs:966` 传入已计算的 `availPp`。

#### 发现 1.4 [P2 架构] `SymbolicAstEncoder` 每微批重算全卡池 2 层 Transformer
- **位置**：`tools/reshadow_omega/omega_core.py:243-337`
- **根因**：每次前向（每个微批）都对全部 `num_cards × max_ast_len` 运行 `tree_qkv`（手写 matmul+softmax，未走 SDPA）+ 2 层 `nn.TransformerEncoder`（带 3D float mask，无法触发 FlashAttention 路径）。
- **满分升级方案**：
  - 将 `tree_qkv` 替换为 `F.scaled_dot_product_attention`；训练期在每 N 步或同微批内复用 `shared_tables`（目前 `train_omega.py` 仅在 `cf_train` 时预计算，`train_policy_ppo.py` 仅在 `search/ast_consistency` 时预计算），长期可结合 `torch.compile(model.ast_enc)` 融合 AST 编码图。

---

### 维度 2：课程训练与 Stage 5 自博弈蒸馏（当前 6.5 / 10）

> 历史基准中 **Stage 4 裸网 75.4% → Stage 5 裸网跌至 68.3%**、**Gate-5A 对集束教师仅 38.4%**，代码审阅直接定位到了 4 个叠加的根因。

#### 发现 2.1 [P0 根因] `GumbelSearchPilot` 是 1-ply 扁平 rollout，且 `DanihelkaCVisit=24` + `termBonus=±20` 制造单访伪 one-hot 毒标签
- **位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:253-254, 861-862, 978-1007, 1333-1466`；`OmegaHistoryPilot.cs:729, 761, 1078`
- **根因**：
  1. **1-ply vs 4-ply 结构性劣势**：`GumbelSearchPilot` 只在深度 0 分叉，己方后续步骤和敌方回合全靠 1 步策略网络贪心走完；Gate-5A 对手 `BootstrapBeamTeacher(w=5, d=4)` 做 4 步回合内搜索，1-ply 搜不出多卡连段与交换顺序。
  2. **1 次访问就触发 ±20 尖峰**：Stage 5 默认 `OMEGA_STAGE5_SIMS=10`（`m=5`），一半候选只拿 **1 次**访问；此时 `scale = (24 + maxN) * 0.5 ≈ 13.5` 已把单次决定化 ±0.25 的噪声放大成 ±3.4 logit（>30× 概率比）；更致命的是 `termBonus` 不检查 `visitCounts[a]`，只要 1 次随机世界碰到终局就加 `±20.0`，`SoftmaxFromLog(completedLogits)` 直接变成 **1.000 / 0.000 伪 one-hot 毒标签**，把策略熵砸穿。
  3. **Rollout 攻防不对称 + CRN 破坏**：敌方 rollout 回合启用了 `TrySelectImmediateBoardLethalAction` 与无条件 `FlushFreeFaceAttacksAsync`（L1421, L1439），己方 rollout 未调用前者且只在超步数上限时调用后者，导致 Q 值系统性悲观；且 Phase 0 (`repIdx==0`) 无噪声贪心、Phase 1+ 注入 `±0.275` 随机噪声且按步消耗同一个 `rng`，破坏公共随机数（CRN）并混用两种 rollout 策略。
- **满分修复方案**：
  - **P0 立刻改**：
    - `termBonus` 仅在**确证必胜/必败**（例如 `visitCounts[a] >= 4` 且所有访问均终局，或引擎直接返回终局状态）时生效，且幅度收敛到 `±4.0`；低预算（`N <= 16`）下将 `DanihelkaCVisit` 从 `24.0` 降至 `8.0–12.0`（或随 `visitCounts[a] / (visitCounts[a] + 2)` 做置信收缩），避免 1 访噪声覆盖先验。
    - 己方 rollout 对齐敌方：同样启用 `TrySelectImmediateBoardLethalAction` 与 `EndTurn` 前的 `FlushFreeFaceAttacksAsync`；所有 Phase 统一使用确定性 rollout（或按 `(worldId, turn, step)` 哈希派生的独立 CRN 噪声），不再混用 greedy 与 noisy。
  - **P2 升级**：将 Stage 5 自博弈与 Gate-5A 搜索底座切换为多步双向信息集树 `OmegaHistoryPilot`（深度 3–4）。

#### 发现 2.2 [P0 根因] Stage 5 Gen≥2 彻底丢弃 720 局 BC 语料 + 滑动 R-NaD 锚点放大累积漂移
- **位置**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs:641-642, 858-895`
- **根因**：`RunFullCurriculum` 在 `gen == 1` 保留 `bootTrajPath`，但 `gen >= 2` 直接移除（且 `replayBcFraction` 默认未设即 0）；同时每代训练 10 epoch、`lr=8e-4`，并把 `--rnad-anchor` 滑动更新为 `currentCkpt`。3 代累计 30 epoch 在高噪声 1-ply 轨迹上无防遗忘锚点地漂移，直接导致裸网从 75.4% 掉到 68.3%。
- **满分修复方案**：
  - `RunFullCurriculum` 中 `gen >= 2` 默认开启 `--replay-bc-fraction 0.15`（或保留 `bootTrajPath` 的固定回放比例），且 Stage 5 的学习率下调至 `3e-4`、每代 `4–6` epoch；R-NaD 锚点采用跨代慢速 EMA（或以 Stage 4 强基线做混合锚点）而非每代完全丢弃旧锚。

#### 发现 2.3 [P1 算法] `train_omega.py` 非策略 loss 权重过重、反向 KL 压制新走法、`valComposite` 选模失真
- **位置**：`tools/reshadow_omega/train_omega.py:304-315, 472-501, 722-789, 825-841`
- **根因**：
  1. **非策略权重淹没策略蒸馏**：`0.85(wdl) + 0.30(aux) + 0.80(bel) + 0.35(priv) + 0.15(hl) = 2.45`（其中 1.65 来自高方差自博弈终局/辅助标签）vs `1.0(policy)`；开启 `--confident-keep-prob < 1.0` 时第 740 行仍用 `base_valid_w.sum()` 作分母，导致策略梯度被进一步动态缩小。
  2. **反向 KL + Dropout 不对称 + 永久锁死 LR**：`loss_rnad` 计算反向 KL `KL(pi || pi_anchor)`，当搜索发现锚点低概率的强手时梯度爆炸拉回旧策略；且 `loss_rnad` 忽略 `source_weight`（`policyPrior` 行锚点拉力相对强 4×）；`model` 开 dropout 而 `anchor_model` 关 dropout 引入噪声；`--kl-lr-target` 触发后永久乘 `0.85` 修改 `sc.base_lrs` 从不恢复。
  3. **`valComposite` 选模偏向旧策略**：传入 `--replay-bc-file` 时会把全部 `bc_val` 无加权拼进 `val_data`，且验证集忽略 `source_weight`、非策略头占 1.95 权重，经常把最像旧锚点的第 1–2 个 epoch 选为 `best_state`。
- **满分修复方案**：
  - 第 740 行分母改为 `pol_valid_w.sum().clamp_min(1.0)`；Stage 5 蒸馏时降低终局/辅助权重（如 `wdl=0.4, bel=0.4, aux=0.15, priv=0.2, hl=0.1`），突出搜索策略主信号。
  - `loss_rnad` 改为按 `source_weight` 加权（或仅对 `search` 行施加温和前向/对称 KL），且在计算 `loss_rnad` 时对 `model` 与 `anchor_model` 使用一致的 `apply_id_dropout=False`；`kl_lr_target` 改为像 PPO 一样的双向自适应缩放因子而非永久篡改 `base_lrs`。
  - 验证集不把 `bc_val` 混入主 `val_data`（单独记录 `bcValLoss` 监控遗忘即可），`eval_validation_losses` 传入 `source_weight`。

#### 发现 2.4 [P1 BUG] `train_omega.py` 宽动作 BC 回放偏差、尾部聚类、步数错账与零样本信念偏置校准失真
- **位置**：`tools/reshadow_omega/train_omega.py:579-592, 619-624, 629-632, 811-857, 903-924`；`training_state.py:22-34`
- **根因**：
  - `replay_heads = replay_pages.wide_heads if width > 1 ... else replay_pages.single`：宽动作 BC 样本仅在主批次恰为宽动作时才会被抽到，导致 0% 采样或严重过采样。
  - 当 `len(wide_perm) < active_stride_cfg` 时，`wide_full_end == 0`，全部宽动作聚在每个 epoch 最后 1 步。
  - `optimizer_steps += 1` 在 `stepped` 检查之前执行，BF16 跳步仍计数且无警告日志。
  - 训后零样本 `calib_bias` 只算了 `model.bel_deck(b_h0)`，忽略 V4 的 `bel_card_query` 与 `bel_prototypes`；最终 `evaluate_belief_recall` 漏传 `zero_shot_mask`。
- **满分修复方案**：
  - BC 回放按 `replay_pages.heads` 真实比例抽样（仅按目标宽度分桶配对，不把采样率绑定到主批次宽度）；`wide_perm` 不足一整批时随机插入 epoch 中间批次而非全部堆到末尾。
  - `optimizer_steps` / `optimized_rows` 移至 `if stepped:` 内部，并为跳过步数累加 `skipped_steps` 计数。
  - 零样本偏置校准改用 `model.deck_belief_weight(ast_only)` + 原型输出口径，且 `evaluate_belief_recall` 传入 `zero_shot_mask`。

---

### 维度 3：在线 RL 训练（SPO/PPO + 特权 Critic + PFSP + Exploiter）（当前 7.8 / 10）

#### 发现 3.1 [P0 BUG] 昂贵的 64-sim MCTS 重分析根节点每 epoch 被静默丢弃 45%–69%
- **位置**：`tools/reshadow_omega/search_reanalysis.py:35-43`；`train_policy_ppo.py:1341-1342, 2237`；`run_v2_ppo_sprint.py:233`
- **根因**：`run_v2_ppo_sprint.py` 默认采 `--reanalyze-roots 1024`，但 `train_policy_ppo.py` 默认 `reanalyzeBatchSize = 16`。每轮 256 局、batch=128 仅有约 `20–35` 个更新步，`SearchAdvice.batches` 写死 `count = min(len(heads), updates * batch_size)`，导致每 epoch 只用掉 `320–560` 个根，其余 `464–704` 个 MCTS 精搜样本直接被截断扔掉。
- **满分修复方案**：
  - 动态计算每步重分析批大小：`eff_bs = max(batch_size, math.ceil(len(heads) / max(1, updates)))`，并在 `batches()` 中打乱覆盖全部 `len(heads)` 个根节点（100% 利用率）。

#### 发现 3.2 [P0 BUG] PFSP `snap_every` 死逻辑导致长冲刺前期缺历史对手 + 回滚重复注册
- **位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:601, 674-680`
- **根因**：进入 `status == "scheduled-later"` 分支的前提就是 `it % promotion_every != 0`；但 `snap_every = min(promotion_every, iters // 2)`，当 `iters >= 2 * promotion_every`（如默认 `promotion_every=4` 且 `iters >= 8`）时，`snap_every == promotion_every`，导致 `it % snap_every == 0` **恒为 False**，前 `promotion_every` 轮对手池永远只有 `iter0`。而在短冲刺（如 `iters=4`）触发回滚时，`next_rnet != prev_screened_rnet` 仍可能为 True，把同一份权重重复注册成新对手 ID。
- **满分修复方案**：
  - 将 `snap_every` 改为独立参数（默认 `max(1, promotion_every // 2)`，如每 2 轮入池一次），且注册前按 `os.path.realpath(next_rnet)` 与池内已有 `checkpoint_path` 去重（或在 `rolled_back` 时直接跳过注册）。

#### 发现 3.3 [P0 BUG] `train_policy_ppo.py` 原子回滚在默认 `exportEmaRnet=True` 时必崩
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:2514-2536, 2572-2576`
- **根因**：`atomic_rollback["triggered"]` 为 True 时跳过写出 `raw_pt/raw_rnet/ema_pt/ema_rnet`，但第 2576 行无条件对 `ema_rnet` 调用 `file_sha256(ema_rnet)` 抛出 `FileNotFoundError`。
- **满分修复方案**：
  - 第 2576 行改为 `file_sha256(ema_rnet) if (ema_rnet and os.path.isfile(ema_rnet)) else None`，且回滚时 `rawPt / rawRnet` 显式置 `None` 或指回 `init_ckpt / behavior_rnet`。

#### 发现 3.4 [P0 算法] Exploiter 默认使用 `ema_td` + `emaDecay=0.997`，把 Critic 锚死在被针对的主网旧估值上
- **位置**：`tools/reshadow_omega/train_exploiter.py:40, 68, 165, 223`
- **根因**：`train_exploiter.py` CLI 将 `--value-target-mode` 默认设为 `ema_td`，同时未传 `emaDecay`（沿用 `0.997`）。Exploiter 从目标主网初始化，每轮仅 64 局（~35 步），`0.997^35` 仅移动 10%——结果 Exploiter 的公/特权 WDL 目标全程被旧主网的过时估值 bootstrap，严重拖慢 Exploiter 的针对性价值适应（并在 CPU 上白跑一轮全量 EMA 前向）。此外，64 局（16 配对块）后验评估同时要求 `winrate >= 0.56` 且 `ci_low_95 > 0.0`，小样本下假阴性率极高。
- **满分修复方案**：
  - `train_exploiter.py:165` 将默认值改回 `terminal`（若用 `ema_td` 则把 `emaDecay` 降至 `0.95`）；后验评估块数提升至 28 块（112 局，或仅要求 `winrate >= 0.55` 且单侧置信下界 `> 0`）。

#### 发现 3.5 [P1 算法] Actor `target_kl` 早停连带掐断 Critic / Belief / 重分析更新 + 温度缩放不一致
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:1425-1458, 1817-1824, 2436-2439`
- **根因**：
  1. Actor 一旦触发 `ema_kl_val > target_kl`（或单批 `> 2.5 * target_kl`），直接 `break` 跳出整个 epoch 与后续 epoch，导致 `wdl_loss / priv_loss / bel_loss / slot_loss / search_kl` 全部停更；偏偏在高 KL 波动轮次，Critic 与 Belief 最需要充分更新以降低下一轮 GAE 方差。
  2. `kl_per_step` 与 `entropy` 在 `logits / temp` 上计算却未乘 `temp ** 2`（与 `search_reanalysis.py`、`distill_snapshot_pool.py` 口径不一致），一旦调高 `--temperature`（如 1.3–1.5），磁体 KL 梯度被静默削弱 `1/T^2`。
- **满分修复方案**：
  - 触发 `target_kl` 早停后，置 `actor_stopped = True`（将 `ppo_loss / ent_loss / magnet_loss` 权重置 0，仅继续跑完剩余批次的 `wdl_loss + priv_loss + bel_loss + slot_loss + aux_loss + search_value_loss`），保证每轮 Critic 与信念网 100% 收敛到位。
  - `magnet_loss` 乘以 `temp ** 2`（或在 `T=1.0` 无温缩放的裸 logits 上计算磁体 KL），保持探索温度与正则强度解耦。

---

### 维度 4：树搜索与信念过滤（当前 7.2 / 10）

#### 发现 4.1 [P0 BUG] `HistoryNode` 动态动作先验归一化不一致，首个决定化世界动作虚高 5–20×
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:71-75` vs `115-125`
- **根因**：构造敌方动态节点时，第 74 行做的是 `logit - max`（最高动作 = `0.0`）；后续世界发现新动作调用 `AddActionPriors` 时，第 124 行做的是 `logit - lse`（最高动作 = `-log(Z) ≈ -1.5 ~ -3.0`）。`SelectPuctAction` 对 `RawLogits` 取 `exp`，导致第一个世界见过的敌方动作比后续世界新发现的动作平白多出 `Z` 倍（5–20×）先验概率！
- **满分修复方案**：
  - `HistoryNode` 构造函数第 71–75 行统一改为 `logit - lse`（与 `AddActionPriors` 完全一致，共 5 行代码）。

#### 发现 4.2 [P1 BUG] `OmegaSearchReanalysis` 漏接 `OpponentRosterBelief`、硬限 T5–T9、全局锁争用且先重放后丢弃
- **位置**：`tools/decksearch/Omega/OmegaSearchReanalysis.cs:19, 38, 49, 56-63`
- **根因**：
  1. 第 19 行加载了 `roster`，但第 62 行构造 `OmegaHistoryPilot` 时根本没传 `opponentRoster`，重分析全程退化为无粒子过滤的盲决定化。
  2. 硬编码跳过 `TurnNumber is < 5 or > 9`，丢失前 4 回合关键节奏与 T10+ 斩杀残局。
  3. 128 个 worker 争抢单一 `createStateLock`，且在完整从 T0 重放完整个对局前缀之后才检查回合数、留出卡和 `actions.Count < 2`。
- **满分修复方案**：
  - 在 `OmegaClosePrefixes` 元数据中记录 `TurnNumber` 与卡组指纹，重放前先按回合窗口（建议放宽至 `T3–T12`）与留出卡过滤；每个 worker 使用线程本地的 `CardPoolRuntime` 消除 `createStateLock`；将 `roster` 传入 `OmegaHistoryPilot` 启用 32 粒子过滤。

#### 发现 4.3 [P1 BUG] `OpponentRosterBelief` 漏扣 `FuseMaterial` + 任意公开/衍生手牌导致非粒子信念退化为空
- **位置**：`tools/decksearch/Omega/OpponentRosterBelief.cs:126-145, 328-346`；`GumbelSearchPilot.cs:2518-2532`
- **根因**：
  - `ComputeExpectedRemainingDeckPosterior` 统计了 `Board/Cemetery/Banished/ExArea/Hand`，却漏掉了 `foe.FuseMaterial`，导致融合职业已公开消耗的素材仍被算作敌方剩余牌库。
  - `OpponentRosterBelief.Sample` 盲填所有手牌槽位，导致 `GetRosterHypotheses` 只要看到敌方手牌有任意 1 张公开牌、衍生牌（妖精/人偶）或融合槽就直接返回空，中后期大量局面信念系统直接失效。
- **满分修复方案**：
  - `ComputeExpectedRemainingDeckPosterior` 补上 `foe.FuseMaterial` 遍历扣除。
  - `OpponentRosterBelief.Sample` 仅对 `unknownSlotIndices`（非公开、无 `KnownCardId` 且源自牌库的暗手槽）填充采样牌，保留已知/衍生槽原样，取消 `GetRosterHypotheses` 的一刀切熔断。

#### 发现 4.4 [P1 BUG] `OmegaHistoryPilot` 细微边界缺陷
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:591-592, 686-690, 818-821, 913-979`
- **根因**：`predMap` 未命中回滚时漏减 `node.Availability[a]`；`CompleteEnemyTailsAsync` 达 12 步上限未强制 `EndTurn` 导致对半回合残态估值；`_simulationBudget > 0` 时直接返回 `gumbelWinner` 忽略温度采样。
- **满分修复方案**：回滚分支补 `--node.Availability[a]`；敌方尾步超限时强制执行 `EndTurn` 再叶估值；采样模式按 `LastRootSamplingProbs` 抽样。

---

### 维度 5：训练与采集吞吐效率（当前 7.4 / 10）

#### 发现 5.1 [P0 瓶颈] `Muon.step()` 每步触发冗余 GPU→CPU 同步；`train_omega.py` 每微批 `.item()` 打断流水线
- **位置**：`tools/reshadow_omega/omega_optim.py:89-90`；`tools/reshadow_omega/train_omega.py:811`
- **根因**：
  - `train_policy_ppo.py:1810` 与 `train_omega.py:811` 在调优化器之前已经做过一次全量 `grad_norms` 有限性同步检查；紧接着 `Muon.step()` 第 90 行又执行 `if not torch.stack(norms).isfinite().all():`，**每步多触发一次全卡 `cudaStreamSynchronize`**。
  - `train_omega.py:811` 每微批 `.item()` 同步，导致 `DoubleBufferedBatches` 的 CPU-GPU 异步重叠收益大打折扣。
- **满分修复方案**：
  - **P0 立刻改**：给 `Muon.step(skip_finite_check: bool = False)` 增加标志位（或完全用无分支 `torch.where` 在 GPU 上把非有限梯度置 0 而不做 Python `if` 分支——**零 CPU 同步**！）：
    ```python
    finite_mask = torch.stack(norms).isfinite()
    # 无需 Python if 同步，直接按向量化标量在 GPU 上清零非有限项，或在调用方已验有限时跳过
    ```
  - **P1 改**：在 `train_omega.py` 中，FP16 路径本就由 `GradScaler` 在设备端自动跳过非有限步（只需把 `ema.update` / `scheduler.step` 绑定到 `scaler.get_scale()` 是否下降），BF16 路径可把非有限检查改为异步设备端置零保护，彻底消灭每步 `.item()` 同步。

#### 发现 5.2 [P0 瓶颈] 采集器在纯在线模式（`sims=0`）每步白做 `CanonicalActionKey` 字符串拼接 + CUDA RPC 每批 P/Invoke 与全局锁
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:367`；`OmegaEncoder.cs:408`；`OmegaInference.cs:2003-2010, 2217-2228`；`OmegaSharedPayload.cs:51-80`
- **根因**：
  1. `OmegaHistoryPilot.ChooseActionIndexAsync` 第 367 行无条件传 `includeCanonicalKeys: true`，但 `CanonicalKeys` 只在 `if (_simulationBudget > 0)` 时读取。纯在线 PPO 采集（`sims=0`）每步为所有合法动作（含 `FuseCards` 的 LINQ 排序+`string.Join`）分配大量临时字符串并直接丢弃。
  2. `CudaTcpBatchClient.SendBatchOverStreamAsync` **每发送 1 个推理批次**：调两次 `Environment.GetEnvironmentVariable`（Win32 P/Invoke）、建一个 `CancellationTokenSource.CreateLinkedTokenSource` + `CancelAfter`（争抢 .NET 全局 `TimerQueue` 锁）、再分配 2 个闭包 + 2 个委托。
- **满分修复方案**：
  - `OmegaHistoryPilot.cs:367` 改为 `includeCanonicalKeys: _simulationBudget > 0`。
  - `ResolveIoTimeoutMs()` 在静态构造器中缓存一次；去掉热路径每批 `CreateLinkedTokenSource`（改用 `Socket.ReceiveTimeout/SendTimeout` 或复用的超时令牌）；给 `OmegaSharedPayload.WriteRequest / ReadResponse` 加泛型 `TState` 参数消除每批闭包分配。

#### 发现 5.3 [P1 瓶颈] `OmegaEncoder` 热循环 LINQ 分配 & >64 动作三次拷贝；`CudaTcpBatchClient.SubmitBatchAsync` 绕过批合并
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs:441, 568, 640-676, 1307, 1617, 1666-1673, 1819`；`OmegaInference.cs:1943-1996`
- **根因**：
  - `EncodeMainPhaseCore` 内层动作循环含 `own.Hand.Count(...)`（`O(|Hand|^2)` + 闭包）和 `act.Materials.Sum(...)`；`EncodeCommonTokens` 每步分配 1 个 `Dictionary` + 4 个 `HashSet` + 6 次 `Enumerable.Any`；>64 动作时先拼平数组 → 拆成 64 槽分页 → 推理前 `MergeActionPages` 再拼回平数组（三次拷贝）。
  - `SubmitBatchAsync` 当 `batch.Count > 8` 时绕过 `GatherBatchesAsync`，9–32 大小的 MCTS 波次无法跨 worker 拼满 128 批，且逐个 `for` 循环 `WaitAsync` 抢 `_admission` 信号量。
- **满分修复方案**：
  - 预计算手牌有效费用数组 `int[9]` 替代内层 `Count` 闭包；用 `stackalloc`/复用缓冲替换每步 `Dictionary` 与 `HashSet`；推理路径直接读取平铺动作缓冲，仅在落盘 `OTRAJ` 时按需分页。
  - `SubmitBatchAsync` 对 `batch.Count < _maxBatch / 2` 统一走 `GatherBatchesAsync` 合并，`_admission` 改用按需批量扣减（或 `Channel` 令牌）替代逐个 `WaitAsync`。

#### 发现 5.4 [P1 瓶颈] `distill_snapshot_pool.py` 教师预计算逐条 `.cpu()` 同步 + `train_policy_ppo.py` 每批冗余 CPU `legal_mask` 收集
- **位置**：`tools/reshadow_omega/distill_snapshot_pool.py:476-505, 533-552`；`train_policy_ppo.py:1009-1012, 1405-1410`；`run_v2_ppo_sprint.py:688`
- **根因**：
  - `distill_snapshot_pool.py` 预计算 special 决策时，每个教师重复做一次 H2D 拷贝，且在 Python 单条循环中每决策调一次 `.cpu().mul_(weight)`（数千次 CUDA 同步）；学生训练循环未用 `DoubleBufferedBatches`。
  - `train_policy_ppo.py:1407` 每批在 CPU 主线程重复 `_fetch_rows(tensors, "legal_mask", ...)` 仅为了算 `ordinary_width`（实际上整个 epoch 前预计算 1D `max_legal_col[N]` 即可 `O(1)` 查出）。
  - `verify_ppo_ratio_unity` 在 `wide_simd_replay=True` 且存在任意 1 条宽动作时，整模 `deepcopy` 到 CPU 并重跑全卡池 AST Transformer。
  - `run_v2_ppo_sprint.py:688` 硬编码 Exploiter 在 CPU 跑完整 Transformer PPO，与主进程 96 线程采集争抢 CPU。
- **满分修复方案**：
  - `distill_snapshot_pool.py` 改为先一次性 H2D 传批、所有教师在 GPU 累加完集成目标后整批 `.cpu()` 一次，学生循环接入 `DoubleBufferedBatches`。
  - `train_policy_ppo.py` epoch 开始前预计算 `max_legal_col` 1D 数组；`verify_ppo_ratio_unity` 的宽动作回放复用 GPU FP32（关 TF32）直接校验，不再 CPU 拷贝整模跑 AST。
  - 若启用 `--exploiter-every`，在主 PPO 轮次间隙用 GPU 跑 Exploiter（30 秒内完事），不再放后台 CPU 龟速抢核。

#### 发现 5.5 [P1/P2 瓶颈] `train_omega.py` BC 回放主线程同步、启动全量 SHA-256 与 `evaluate_belief_recall` 4GB 峰值内存
- **位置**：`tools/reshadow_omega/train_omega.py:139-142, 627-628, 657-660, 673`；`training_columns.py:242-306, 410-415`；`omega_core.py:2140-2146`
- **根因**：
  - `bc_train` 回放未进 `DoubleBufferedBatches`，在 `gpu_slice` 租约内于主线程同步做 17 次 `np.take`。
  - `evaluate_belief_recall` 第 142 行对全训练集分配 `(train_bags > 0).astype(np.int64)`（100 万行 × 500 卡 ≈ 4 GB 临时内存）。
  - `NativeSimdInferencer.LinearSpan` 仅在 `inDim % 8 == 0` 走 AVX2 FMA，导致 `ActionFeatureDim = 28` 每条动作全掉出 FMA 快路径；`RedistributeSlotCapacity` 遍历全卡表 `NumCards` 而非仅 `activeCandidates`（~1/7）。
  - `serve_cuda_daemon` 接收 AoS 结构体数组，CPU 每批做 11 次跨步 `np.copyto`（P2 升级 SoA 可根治）。
- **满分修复方案**：
  - `evaluate_belief_recall` 改分块（chunk=65536）统计频次，内存降至 <20 MB。
  - `NativeSimdInferencer.LinearSpan` 放宽为 `inDim >= 8` 走 8-wide FMA 主循环 + 4/标量尾处理；`RedistributeSlotCapacity` 改遍历 `activeCandidates` 索引列表。
  - `bc_train` 索引与拼接移入 `DoubleBufferedBatches` 后台线程，且 `gpu_slice` 仅包裹实际 GPU 前反向而非 CPU `np.take`。

---

## 四、推荐执行路线（最小阻力立刻开训）

1. **今天就能改完并立刻开训的 P0 补丁包（约 150 行总改动）**：
   - `OmegaEncoder.cs`：修敌方公开手牌 `off+3/6/7/8/9` 错位与 `KnownCardId` 遮蔽。
   - `OmegaHistoryPilot.cs`：修 `HistoryNode` 动态动作 `logit - lse` 一致性 + `includeCanonicalKeys: _simulationBudget > 0`。
   - `GumbelSearchPilot.cs` & `OmegaHistoryPilot.cs`：给 `termBonus` 加上 `visitCounts[a] >= 4` 门槛与幅度限制，调低低预算 `CVisit`，对齐己方/敌方 rollout 斩杀逻辑。
   - `OmegaInference.cs` & `OmegaSharedPayload.cs`：缓存 `ResolveIoTimeoutMs()`、去热路径每批 `TimerQueue` 锁与闭包。
   - `omega_optim.py`：消除 `Muon.step()` 冗余 GPU→CPU 同步。
   - `search_reanalysis.py`：动态扩 `eff_bs` 吃满 100% 重分析根节点。
   - `run_v2_ppo_sprint.py` / `train_policy_ppo.py` / `train_exploiter.py`：修 `snap_every`、回滚 `emaRnetSha256`、Exploiter 默认 `terminal`。
   - （若重跑 Stage 5）`OmegaTrainingPipeline.cs`：Gen≥2 默认保留 15% BC 回放 + 降 `lr` 至 `3e-4`。
2. **改完上述 P0、跑一遍现有契约测试通过后，直接启动首轮正式训练**，拿真实棋力曲线与吞吐 Profiling 数据。
3. **拿到首轮基线后**，再按实测瓶颈有针对性地合入 P1（Actor/Critic 早停解耦、重分析接粒子过滤、编码器零 LINQ、蒸馏批量化）与 P2（多步树进 Stage 5、SoA 协议）。
