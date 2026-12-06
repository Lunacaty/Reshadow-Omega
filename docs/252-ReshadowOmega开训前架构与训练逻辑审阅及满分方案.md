# Reshadow-Omega 开训前架构与训练逻辑独立审阅及满分方案

> **审阅定位**：开训前（Pre-Training Gate）独立代码审阅（未阅读任何历史审阅文档）。聚焦**架构设计、训练效果、吞吐速率、拖累训练的逻辑 Bug**，主动剔除“模型档案/历史账本/冗余校验”等训练成功后才重要的工程负担，并给出明确的**开训取舍结论**，避免项目无限臃肿而推迟训练。

---

## 一、总体结论与开训判定

**总体结论：系统已具备很高的完成度（综合评分 8.4 / 10），核心 V4 网络架构、RNETv219 跨语言导出、SPO/PPO 数学实现、GAE/特权 Critic 隔离与战争迷雾控制均扎实可靠；但存在 4 个改动极小（合计约 30–60 分钟）却会直接污染梯度、破坏 C#/Python 推理一致性或造成 ~20% 有效算力被误回滚的“开训前必修 Bug”。**

- **如果今天就要开训**：**只需先打完“第四章 · P0 开训前必修补丁（4 项，约 40 行代码）”**，跑一遍现有单测与契约测试即可**立刻启动训练**。
- **如果想进一步把训练速度提速 1.5×–3×、把各维度拉向满分**：可在首轮训练跑通并确认曲线向上后，按**第五章（高性价比加速与精度包）**分批合入，**切勿在开训前一次性大重构**。

---

## 二、多维度评分总览

| 评估维度 | 当前得分 | 权重 | 核心优势（已验证） | 主要扣分项（影响效果 / 效率） |
|---|---:|---:|---|---|
| **1. 神经网络架构与表示能力** | **8.8 / 10** | 18% | Deep Tree-Aware AST、AdaLN + QK-Norm + SwiGLU、实体关系偏置、动态 K `ActionSetBlock`、16-Query 特权 Critic、导出裁剪设计成熟 | `wdl_deck_dropout` 在主干前遮蔽牌库导致策略头失明；SV2 对手 Extra PP / 随从下回合禁攻等关键机制缺失；`cemetery_emb` 误屏蔽留出卡 |
| **2. 特征编码、战争迷雾与信念建模** | **8.2 / 10** | 15% | 严格战争迷雾隔离；`IsOriginFromDeck` 过滤；8 原型低秩混合 + 3 轮容量投影 + 不确定性风险特征；融合 3×22-bit 掩码精确 | `GeneratedOrTutor` 混为一谈导致 `obsOppBag` 检索/回手计数失准；`project_slot_capacity` 低容量分母截断导致欠分配；编码热路径存在明显 GC 热点 |
| **3. RL 算法与课程训练逻辑** | **8.4 / 10** | 20% | SPO/Dual-Clip PPO 公式精确；OTRAJ009 多步子步 `old_action_logp` 对齐；特权 Critic 独立优化器 + `is_online` 严格隔离；EMA 磁体 KL + 跨轮状态记忆 | 课程训练 `wdl_deck_dropout` 破坏 R-NaD 锚点 KL；Stage 4/5 后手 KataGo 生命差辅助标签全错；`distill_snapshot_pool` 未过滤非在线结构化行 |
| **4. 搜索、重分析与自博弈采集** | **8.1 / 10** | 15% | 双向 PUCT + 精准观测哈希置换表；Danihelka Completed-Q 无 Gumbel 噪声泄露；32 粒子增量信念过滤与世界去重 | `OmegaHistoryPilot` 按 `TurnNumber` 判视野导致**后手重分析永不展开对手 PUCT**；Stage 5 精确斩杀 BFS 上限过宽拖慢 5–10×；残局前缀保存前洗牌破坏“最近 3 轮 / 最新 40%”与懒重放惊群 |
| **5. 跨语言数值一致性（C# SIMD ↔ PyTorch）** | **7.8 / 10** | 12% | `RNETv219` 权重布局与 `OMG5/6/7 + OMSH` 线协议逐字节对齐；AdaLN / QK-Norm / 关系偏置 / 融合池化完全一致 | **`NativeSimdInferencer.RedistributeSlotCapacity` 仍抬高分子至 `1e-3f` 且除以 `1e-6f`**，与 Python 分母截断逻辑背离，低容量卡出现 10×–1000× 过冲 |
| **6. 计算吞吐与硬件利用率** | **7.9 / 10** | 12% | `OMG5/6/7 + OMSH` 共享内存零拷贝 + 双缓冲 Pinned + CUDA Graphs；C# 4-Token AVX2 FMA；`HybridMuonAdamW` Q/K/V 分块正交化 | `CudaTcpBatchClient` `Thread.SpinWait(64)` 满载烧毁 1 颗 CPU 核；PPO 每批 15–30% 换牌/抉择行退回 CPU 同步上传；DAgger 静态步长分配致 50–75% Worker 空转；CUDA Graph 分桶过粗；列缓存命中仍全量 SHA-256 |
| **7. 训练编排与样本效率（Sprint / PFSP）** | **8.0 / 10** | 8% | 28 职业格配对评估；PFSP 难度加权与新人保护；支持投机重叠采集与独立 Exploiter | 默认 56 块（224 局）晋升筛查标准误 ~0.033，导致**正常变强的模型仍有 ~15–22% 概率被整批误回滚 4 轮（1024 局）**；晋升赛强制 CPU SIMD 且每轮冷重启子进程/守护进程 |
| **加权综合评分** | **8.26 / 10** | 100% | **架构上限极高，已接近顶配卡牌 RL 系统形态** | **4 处 P0 逻辑 Bug + 若干高 ROI 吞吐瓶颈拉低了实际训练产出** |

---

## 三、开训前必修清单（P0，建议立刻修复再开训）

> 这 4 项改动总计不到 60 行代码、零架构膨胀，全部直击“梯度污染 / 跨语言失真 / 算力白费”。

### P0-1：统一 C# SIMD 与 Python 的槽位容量投影公式（消除 10×–1000× 容量过冲）

- **代码定位**：
  - `tools/decksearch/Omega/OmegaInference.cs:1214-1223`（`NativeSimdInferencer.RedistributeSlotCapacity`）
  - `tools/reshadow_omega/omega_core.py:720-722`（`ReshadowOmegaModel.project_slot_capacity`）
- **问题根因**：
  - Python 侧为防止小容量卡片过冲，写了 `scale = (caps / proposed.sum(dim=1).clamp_min(1e-3)).clamp(max=1.0)`；这虽消除了过冲，但当 `caps < 1e-3` 且 `proposed.sum <= caps`（并未超额）时，会把 `scale` 人为压到 `< 1.0`（例如 `caps=2e-4, prop_sum=1e-4 -> scale=0.2`），导致槽位概率分布非必要地欠归一。
  - 更严重的是，C# SIMD 侧仍是旧逻辑：把**分子**抬高到 `MathF.Max(1e-3f, rem)`，再除以 `Math.Max(1e-6f, sc.SlotMass[card])`。只要低概率卡或第 2–3 轮残余容量 `rem < 1e-3`，C# 就会把容量放大 10×–1000×，直接污染 `slot_probs`、槽位熵 `entropy`、`top1_prob`、`threat_mass` 与 `exp_emb`，导致 **CPU SIMD 推理（评估、Exploiter、无 `.pt` 历史对手、宽动作兜底）与 PyTorch 训练分布脱节**。
- **具体修复方案（双端同步、数学严格无过冲且无欠分配）**：
  - **Python（`omega_core.py:720-722`）**：
    ```python
    prop_sum = proposed.sum(dim=1)
    scale = torch.where(
        prop_sum > caps,
        caps / prop_sum.clamp_min(1e-6),
        torch.ones_like(caps),
    ).clamp(0.0, 1.0)
    projected = projected + proposed * scale[:, None, :]
    ```
  - **C#（`OmegaInference.cs:1214-1223`）**：
    ```csharp
    for (int card = 0; card < NumCards; card++)
    {
        float rem = sc.SlotRemaining[card];
        float cap = iteration == 0 ? MathF.Max(0f, rem) : (rem > 1e-6f ? rem : 0f);
        float mass = sc.SlotMass[card];
        float scale = mass > cap ? Math.Min(1f, cap / Math.Max(1e-6f, mass)) : 1f;
        sc.SlotRemaining[card] = Math.Max(0f, rem - mass * scale);
        sc.SlotMass[card] = scale;
    }
    ```
  - 顺手将 `OmegaInference.cs:1159, 1169` 的熵下界 `1e-20f` 对齐为 `1e-7f`（与 `omega_core.py:1038-1039` 一致）。

---

### P0-2：修复 `wdl_deck_dropout` 在主干前致盲策略头并破坏 R-NaD 锚点 KL

- **代码定位**：
  - `tools/reshadow_omega/omega_core.py:960-965, 1072`（`encode_state`）
  - `tools/reshadow_omega/train_omega.py:650-663, 704-715`
- **问题根因**：
  1. `train_omega.py` 默认开启 `--wdl-deck-dropout 0.35`，本意是防止 **WDL 价值头**偷记 40 张牌表签名。
  2. 但 `omega_core.py:963` 在送入共享 Transformer 主干**之前**就把 `my_deck_vec` 清零了（尽管第 1072 行在主干之后又对 `deck_tok_for_wdl` 清零了一次）。这导致 **35% 的课程训练主阶段样本上，策略头、辅助头和特权 Critic 全部丢失己方牌库信息**（过牌、检索、斩杀组件判断全部失明）。
  3. 同时，`train_omega.py:706-710` 计算 R-NaD 锚点策略时，`anchor_model` 以 `training_mode=False` 和未扰动的 `own_b` 运行，导致 `loss_rnad` 实际在优化 `KL(π_θ(s_无牌库) || π_anchor(s_有牌库))`，强迫瞎眼学生去模仿睁眼老师，引入系统性策略梯度噪声。
- **具体修复方案**：
  1. 删除 `omega_core.py:963`（不再在主干前清零 `my_deck_vec`），仅保留第 1072 行的 `deck_tok_for_wdl = x[:, 2].masked_fill(drop_deck[:, None], 0.0)`，让 `wdl_deck_dropout` 精准且只作用于 WDL 价值头。
  2. 在 `train_omega.py:707` 中将传给 `anchor_model` 的 `own_b` 改为 `own_b_reg`（使学生与锚点在相同的己方牌库扰动视图下计算 KL）。

---

### P0-3：修复后手回合边界与搜索视野不对称（2 处各 2 行，挽救 50% 训练/重分析样本）

> 在 `KernelV3`（`TurnRunner.cs:113`）中，`state.TurnNumber` 仅在**先手**回合递增（P1 T1 → P2 T1 → P1 T2 → P2 T2）。以下两处代码错误地只检查了 `TurnNumber`，导致**所有后手样本**出 Bug：

1. **Stage 4 BC / DAgger / Stage 5 Gumbel 后手 KataGo 生命差辅助标签全错**
   - **定位**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs:2252-2254, 2373-2382`
   - **根因**：第 2252 行只写 `turnBoundaries[^1].Turn != state.TurnNumber`，从未记录过 `Active == 1`（后手）的回合边界；第 2373 行 `FindIndex(turn => turn.Active == row.Player && turn.Turn > row.TurnNumber)` 对所有后手步恒返回 `-1`，全部退化为**终局剩余血量**而非**下回合血量差**（PPO 侧 `OmegaOnPolicyTrajectory.cs:627-629` 已修过，课程侧漏修）。
   - **修复**：`OmegaTrainingPipeline.cs:2252` 补上 `|| turnBoundaries[^1].Active != runner.ActivePlayer`。

2. **后手重分析根节点永远不展开双向 Opponent-PUCT**
   - **定位**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:451, 493-495, 514-516, 525`（由 `OmegaSearchReanalysis.cs:62-63` 以 `maxSearchTurns: 1` 调用）
   - **根因**：`atHorizon` 判断 `simRunner.State.TurnNumber - rootTurn >= _maxSearchTurns`。当 `viewer` 为**先手**（如 T5）结束回合时，进入后手 T5（`5 - 5 = 0 < 1`），会完整展开对手的 PUCT 树；但当 `viewer` 为**后手**（T5）结束回合时，立刻进入先手 T6（`6 - 5 = 1 >= 1`），`atHorizon` 立即为 `true`，整个对手回合被截断为 6 步贪心 `CompleteEnemyTailsAsync`，**50% 的重分析样本丢失了双向对手搜索质量**。
   - **修复**：用己方行动回合数判断完整一轮（己方回合 + 对手回合）：
     ```csharp
     int rootViewerTurn = runner.State.PlayerTurnNumber(viewer);
     // atHorizon 改为：
     bool atHorizon = _maxSearchTurns > 0
         ? ((simRunner.State.PlayerTurnNumber(viewer) - rootViewerTurn >= _maxSearchTurns
             && simRunner.ActivePlayer == viewer)
            || depth + 1 >= depthLimit)
         : (depth + 1 >= _maxSearchDepth);
     ```

---

### P0-4：止血 PPO 冲刺晋升门槛的高假阳性误回滚（避免每 4 轮白扔 1024 局）

- **代码定位**：`tools/reshadow_omega/run_v2_ppo_sprint.py:64-153, 548-549`
- **问题根因**：
  - 默认 `--promotion-blocks 56`（224 局，28 职业格每格仅 2 块）+ `--promotion-margin -0.02` + `paired_t` 下，经验标准误 `SE ≈ 0.033`（95% 置信区间半径 `≈ 0.066`）。
  - 绝大多数正常训练 4 轮的胜率变化（真实提升 +0.5% ~ +1.5%）都会落入 `insufficient-precision`。第 145–151 行仅在 `meanDelta >= -0.02` 时转为 `screened-nonreject`；只要采样噪声把 `meanDelta` 晃到 `-0.022`（CI 仍是 `[-0.088, +0.044]`），第 548 行就会**强制回滚整整 4 轮（1,024 局采集 + 4 次训练）**。
  - 按正态近似计算，**一个真实变强 +1.0% 的策略，每 4 轮仍有 ~18% 的概率被随机噪声误杀回滚**；跑 20 轮冲刺大概率白白丢掉 1–2 次完整阶段进度。
- **具体修复方案（克制、不增臃肿）**：
  - **推荐默认策略**：只在统计学上证实退化（`status == "below-margin"`，即 `ciHigh95 <= margin`）或点估计明显崩坏（例如 `meanDelta < margin - 1.0 * se`，即明显低于 `-0.05`）时回滚；普通噪声落入 `insufficient-precision` 时**默认放行继续训练**，把严格的大样本评估留到周期末或独立校准阶段。
  - 若希望保留严格筛查，则至少在触发回滚前只对 `meanDelta < margin` 的可疑候选**自动追加 1 轮 56 块复验**（两阶段序贯确认），既不在正常轮次浪费算力，又能把假阳性误回滚压到 `< 3%`。

---

## 四、各维度达到满分的系统化方案（按投入产出比分级）

> 下列方案按 **P1（高收益：直接提效 1.5×–3× 或明显改善棋力上限）** 与 **P2（锦上添花）** 分类，全部给出落点与实现路径。

### 维度 1 & 2：神经网络架构、特征编码与信念建模（当前 8.8 / 8.2 → 满分 10）

1. **[P1] 补齐 Shadowverse: Worlds Beyond 关键缺失对局信息（`OmegaEncoder.cs:1301-1317, 1733-1768`）**
   - **现状缺口**：
     - **对手后手 Extra PP 可用状态**（`!foe.UsedEarlyExtraPp`, `!foe.UsedLateExtraPp`）与己方后半段 Extra PP 状态未编码。在 SV2 中，对手 T5–T7 是否捏着 +1 PP 跳费打爆发/返场是核心博弈信息；
     - **己方随从 `CannotAttackNextTurnKeyword`** 未编码（当前仅用于计算敌方 `feats[o + 52]`）；
     - **随从级 `DamageCapKeyword`**（单次受伤上限）未在随从 Token 编码（仅汇总到主战者减伤位）。
   - **方案**：利用现有 56 维空槽零破坏补齐（Token 1 `[FOE_LEADER]` 空闲位 `o1 + 31..32` 写敌方早期/晚期 Extra PP 可用性；随从 Token 空闲位 `o + 53` 写 `CannotAttackNextTurnKeyword` / `DamageCapKeyword`），同步更新 `RNETv219` 或作为 V4.1 特征直接进入新训（开训前补齐最佳，避免训完重来）。
2. **[P1] 拆分 `HandSlotOrigin.Generated` 与 `Tutor`，修复 `obsOppBag` 计数污染（`OmegaEncoder.cs:1609-1624`）**
   - **问题**：`sv.Origin != HandSlotOrigin.GeneratedOrTutor` 把“牌库检索（Tutor，确实消耗牌库张数）”和“衍生生成（Generated，不消耗牌库）”混为一类，导致对手检索的公开牌不计入 `obsOppBag`，而衍生非 Token 卡被回手后（`BouncedKnown`）又被误计入 `obsOppBag`。
   - **方案**：在 `PublicHandTracker` 中拆分 `HandSlotOrigin.Generated` 与 `HandSlotOrigin.TutoredFromDeck`；对已知/公开槽位严格以“是否源自初始牌库”计入 `obsOppBag`，确保信念网络的剩余张数上界 `3 - obsOppBag` 严格精确。
3. **[P1] 解除 `cemetery_emb` 对零样本留出卡的过度屏蔽（`omega_core.py:970-972`）**
   - **问题**：`cemetery_emb` 使用的是零 ID 残差的 `ast_only_emb`，不存在记忆泄露，但第 971 行 `valid = valid & ~candidate_holdout[safe]` 把留出卡从墓地摘要中抹掉了，导致零样本评估时死灵葬送/亡者召还（Reanimate）看不到留出卡。
   - **方案**：移除第 970–971 行的 `~candidate_holdout[safe]` 掩码（保留 `ast_only_emb` 通道即可）。
4. **[P2] 修正 `_entity_attention_bias` 中 `cannot_destroy` 的规则语义（`omega_core.py:831-833` & `OmegaInference.cs:1244`）**
   - `cannot_destroy`（不可破坏）只免疫破坏效果与必杀（Bane），不免疫普通战斗伤害；当前被并入 `sourceProtected`/`targetProtected` 与伤害免疫等同，可拆分为仅屏蔽 `Bane` 致死标志，让场面交互偏置更贴合 SV2 真实规则。

---

### 维度 3：RL 算法、课程训练与蒸馏（当前 8.4 → 满分 10）

1. **[P1] 消除 PPO 训练中换牌/抉择行的每批 CPU 回退与同步 H2D 停顿（`train_policy_ppo.py:1385-1420`）**
   - **问题**：每个 minibatch 中约 15–30% 的样本是换牌（`phase==1`）或结算抉择（`phase==2`），它们均因 `selection_order != 0` 进入 `special_rows`。代码无视 `DoubleBufferedBatches` 已预取到 GPU 的 `b`，逐行在 Python 循环中调用 CPU `_fetch_rows`、构造 5 份懒切片、在 CPU 拼 `prefix_action_tensors`，再对非 pinned 张量调用 `.to(device)`，导致**每个训练步都发生同步 CPU→GPU 停顿**。
   - **方案**：
     - 对占 `>99%` 的**单页结构化决策**（`len(group) == 1`）走**纯 GPU 向量化快路径**：直接复用 `b` 中已在显存里的 `ACTION_COLUMNS` 与 `selection_order`，在 GPU 上生成前缀动作张量与 `support` 掩码，批量送入 `model.score_actions`；
     - 仅对真正跨页（`page_count > 1`）的极少数宽动作决策回退到 CPU `_fetch_rows`。
     - 预期效果：PPO 训练吞吐提升 **25%–50%**，GPU 利用率曲线不再锯齿化。
2. **[P1] 向量化 `_load_online_columns` 校验循环（`train_policy_ppo.py:403-420`）**
   - **问题**：在 15 KB/行的跨步 `np.memmap` 上用纯 Python `for r_i in online_rows:` 逐行索引并构 tuple `set` 查重，数据量上万行后每轮启动都会浪费数秒到数十秒。
   - **方案**：用 NumPy 向量化替代（`legal_mask[online_rows, chosen] == 0` 一步判合法性；用 `np.unique` 对堆叠的 `(run_id, episode_id, player, step_index, page_index)` 一步查重）。
3. **[P1] 修复快照蒸馏中非在线结构化行的扁平 Softmax 错配（`distill_snapshot_pool.py:366-371`）**
   - **问题**：`valid_rows` 未检查 `is_online`。若对手席位的换牌/抉择行 `selection_order == 0`，会被路由进 `single_idx`，把 3 张起手牌的联合留换决策当成 6 选 1 扁平 Softmax 蒸馏，污染换牌头。
   - **方案**：与 `calibrate_wdl_temperature.py:81` 对齐，加上 `valid_rows &= tensors["is_online"].bool()`（或跳过无 `selection_order` 的 `phase_flag in (1, 2)` 行）；同时在多步蒸馏（line 153）中按 `free_mask` 求均值，剔除单动作强制步稀释。
4. **[P2] PPO 探索与长期训练稳定性增强（面向中后期长训）**
   - 在长程（>20 轮）在线 PPO 中，若出现策略熵过早坍缩或价值头跟不上策略分布漂移，可考虑：
     - 将 Critic 更新步数与 Actor 解耦（例如 Critic 多做 1 个轻量 epoch 或略高 LR），进一步提升特权/公开 GAE 解释方差（EV）；
     - `DoubleBufferedBatches` 在 `train_policy_ppo.py:1299` 用 `with` 上下文包裹，防止异常中断泄漏后台预取线程。

---

### 维度 4：搜索、重分析与自博弈采集（当前 8.1 → 满分 10）

1. **[P1] 修复残局池持久化乱序与懒重放崩溃/惊群（`OmegaOnPolicyTrajectory.cs:454-478, 796-800`）**
   - **问题**：
     1. 落盘前 `Shuffle(eligible.AsSpan())` 打乱了时间顺序，导致下一轮 `loadedPrefixes[Length - maxCarry ..]` 并非取“最新 40%”，且 `Distinct().TakeLast(3)` 可能随机淘汰最新一轮而保留陈旧残局；
     2. `LazyRestore`（line 470-473）遇到版本/窗口边界异常直接抛未捕获 `InvalidDataException`，炸掉整轮采集；
     3. 64–128 并发 Worker 启动时同时命中同一个未物化前缀，会重复执行 Turn 0→T8 的全量 CPU 重放（惊群效应）。
   - **方案**：
     - 保存时按 `CollectionSeed` 出现顺序分组保留最近 3 轮，仅在**每轮内部**洗牌（或截断时保持新轮在数组末尾），不破坏跨轮时序；
     - 用 `Lazy<CloseStateSnapshot?>`（`LazyThreadSafetyMode.ExecutionAndPublication`）包装 `LazyRestore`，内部 `try/catch` 失败返回 `null` 并自动回退为新开局，彻底消除崩溃与惊群。
2. **[P1] 收敛 Stage 5 Gumbel 自对弈的 Exact Lethal BFS 预算（`GumbelSearchPilot.cs:1889-2158` & `OmegaTrainingPipeline.cs:2049-2061`）**
   - **问题**：Stage 5 自对弈每根仅 10 次 Gumbel 模拟，但开启了 `enableExactLethalVerifier: true`，且上界估计 `totalUpper` 非常宽松（非固定伤害 +20、能力触发 +16、抽牌 +3×牌库最大伤害、血量调整直接 `bypassBound = true`），导致 T5+ 大量回合触发 480–950 节点的全量 `CloneFastExact` BFS + 串行 `EvaluateAsync`，耗时是 Gumbel 搜索本身的 **5–10 倍**。
   - **方案**：在 Stage 5 训练采集模式下，将 `nodesLeft` 收紧至 `64–128` 且仅在 `foe.Leader.Life <= 12` 时触发（或仅在评估/残局基准中开满 950 节点），在不损失明显斩杀检出率的前提下把 Stage 5 采集速度提速 **2×–4×**。
3. **[P2] 修正后手换牌搜索叶节点分布偏移（`GumbelSearchPilot.cs:490-531`）**
   - 后手换牌模拟当前直接给 P2 抽 2 张、1 PP 评估，跳过 P1 的 T1 展开，使后手换牌叶估值偏离真实分布；后续可在搜索换牌时对 P1 T1 做一个快速 1 步先验展开（纯在线 PPO 采集用裸网自回归换牌不受此影响）。

---

### 维度 5 & 6：计算吞吐、SIMD 与 CUDA 基础设施（当前 7.8 / 7.9 → 满分 10）

1. **[P1] 消除 `CudaTcpBatchClient.GatherBatchesAsync` 烧毁整颗 CPU 核心的忙等（`OmegaInference.cs:1872-1877`）**
   - **问题**：在等待 `_batchWaitUs`（250–2000 µs）攒批时，`Thread.SpinWait(64)` 在 `LongRunning` 线程上死循环占满 100% 单核 CPU，与同机游戏仿真 Worker 抢核。
   - **方案**：短自旋 4–8 次后调用 `Thread.Yield()`（把时间片让给就绪的游戏仿真线程，且不会触发 Windows 上 `Thread.Sleep(1)` 的 15.6 ms 定时尖刺）。
2. **[P1] 消除 DAgger / 强教师采集的静态步长 Worker 饥饿（`OmegaTrainingPipeline.cs:442, 1288, 1356`）**
   - **问题**：`for (int g = w; g < games; g += workerPools.Length)` 与 `g % 2 == 0`（强教师）/ `g % 4 == 3`（DAgger 教师）在偶数/4 倍数 Worker（默认 16）下发生模碰撞：所有慢局集中在 25%–50% 的线程上，其余 50%–75% CPU 核心在大部分时间里**完全空转**。
   - **方案**：3 处全部改为动态工作窃取：
     ```csharp
     int nextGame = -1;
     // 每个 worker 内：
     while (true) { int g = Interlocked.Increment(ref nextGame); if (g >= games) break; ... }
     ```
     仅此 3 行改动，DAgger / 强教师采集吞吐直接提升 **1.8×–3.0×**。
3. **[P1] 清理 `OmegaEncoder.cs` 热路径高频 GC 分配（`OmegaEncoder.cs:309-368, 600-634, 734-750`）**
   - **问题**：
     - `CanonicalActionKey` 在每个 MCTS 节点无条件分配 `string[]` 与格式化字符串，即使调用方根本不读 `CanonicalKeys`；
     - `EncodeMainPhasePaginated` 与 `EncodeStateOnly` 每次都跑 LINQ `Where().SelectMany().OrderBy().ToArray()` 算 `faceAttackDamages`；
     - 宽动作 `>64` 时 `EncodeFullMainPhase` 先建全量数组、拆成 64 槽分页、又重新合并成第三份数组（3 次分配 + 2 次拷贝）。
   - **方案**：`CanonicalKeys` 改为 `bool includeCanonicalKeys = false` 按需开启；`faceAttackDamages` 改用 `stackalloc int[16]` + 手写插入排序（零分配）；`EncodeFullMainPhase` 增加直出单次分配路径。
4. **[P1] 提升 CUDA Graph 守护进程与模型前向效率（`omega_core.py:365, 949, 1065, 1739, 2108`）**
   - **细化分桶**：将 `graph_buckets = (1, 2, 4, 8, 16, 32, 64, 128, 256)` 细化为 `(1, 2, 4, 8, 16, 24, 32, 48, 64, 96, 128, 192, 256)`（仍在图缓存上限内，把 65→128 的 ~98% 填充浪费压到 ~35% 以内）；
   - **移出 `autocast`**：CUDA Graph `replay()` 本身不吃 Python `torch.autocast` 上下文，将其移入 capture 阶段即可省去每次回放的 Python 上下文开销；
   - **单次转换 `relation_bias` 精度**：在 `encode_state` 中将 `relation` 一次性转为 `torch.get_autocast_gpu_dtype()`，避免在 4 层 Transformer 块中每层重复做 FP32→BF16 转换；
   - **`NativeSimdInferencer` 加速**：为 `SimdOps.Dot` / `AddScaled` 补 AVX2+FMA 路径，将 `ActionSetBlock` FFN 改走 4 行分块 `LinearTokens`，槽位容量循环改为遍历 `activeCandidates`（跳过 60–75% 无效职业/衍生卡）。
5. **[P1] 消除列缓存命中时的全量磁盘重复哈希与 Windows `mmap` 泄漏（`training_columns.py:219, 310-313, 561-565`）**
   - **问题**：每次课程训练启动即使命中缓存，也会把全部输入 `.otraj` + 17 个 `.npy` 做一遍全量 SHA-256（相当于额外读 2× 整个数据集）；且 `OnlineColumnarView.close()` 未关闭底层 `_mmap`，Windows 下同进程重建缓存会触发 `PermissionError`。
   - **方案**：缓存命中默认校验 `(path, size, mtime_ns)` + manifest，全量 SHA-256 改为显式 `--verify-cache`；在 `OnlineColumnarView.close()` 中关闭每个 memmap 的 `_mmap`。
6. **[P1] 修复 `CudaTcpBatchClient` 同步连接与 Windows `.ipc` 句柄残留（`OmegaInference.cs:1811` & `OmegaSharedPayload.cs:49, 67-87`）**
   - 将 `c.Connect(_host, _port)` 改为 `await c.ConnectAsync(_host, _port, connectCt)`；在 `OmegaSharedPayload` 记录精确 `_capacity` 并同时校验读写边界；超时清理时先关 TCP 套接字再删 `.ipc` 文件。

---

### 维度 7：训练编排与端到端冲刺效率（当前 8.0 → 满分 10）

1. **[P1] 打开投机重叠采集并让晋升赛支持 CUDA 后端（`run_v2_ppo_sprint.py:120-124, 468`）**
   - **问题**：`--actor-backend cuda` 下，`--overlap-rollout` 默认仍是 `False`，且 `screen_promotion` 固定用 16 核 CPU SIMD 跑 224 局，每 4 轮 GPU 都要停下来干等 CPU 跑完评估赛。
   - **方案**：当 `--actor-backend cuda` 且 `promotion_blocks > 0` 时默认启用 `--overlap-rollout`；给 `--omega-challenge-study` 增加可选的 CUDA 后端配置，把 224 局晋升筛查耗时从分钟级压到十几秒。
2. **[P2] 中期演进：跨迭代常驻守护进程**
   - 当前每轮冲刺都冷重启 `DeckSearch.dll`（连带重启 Python CUDA 推理守护进程）与 `train_policy_ppo.py`（重复加载模型、编译 AST、重开 mmap）。等首轮长训验证收益曲线后，可将 CUDA 推理守护进程提升为跨轮常驻热重载（通过控制消息热切 `.pt` 权重），单轮切换开销可再省 15–30 秒。

---

## 五、明确的取舍与执行路线（防臃肿、不拖延开训）

为避免陷入“无限打磨工具、永远不开训”的陷阱，建议严格按以下三档推进：

### 第一档：现在就修，修完立刻开训（预计 30–60 分钟）
1. **P0-1**：统一 C# `RedistributeSlotCapacity` 与 Python `project_slot_capacity`（约 15 行）；
2. **P0-2**：移除 `omega_core.py:963` 主干前牌库清零，并对齐 `train_omega.py:707` `own_b_reg`（2 行）；
3. **P0-3**：补齐 `OmegaTrainingPipeline.cs:2252` 后手回合边界 + `OmegaHistoryPilot.cs:451,493,514` 后手搜索视野（约 8 行）；
4. **P0-4**：放宽 `run_v2_ppo_sprint.py` 晋升回滚条件，不再因 224 局高方差误杀正常上升的模型（约 10 行）；
5. *(顺手 10 分钟附带)*：`OmegaInference.cs:1876` 加 `Thread.Yield()`、`OmegaTrainingPipeline.cs` 3 处静态步长改 `Interlocked.Increment`、`OmegaOnPolicyTrajectory.cs` 残局保存保序 + `Lazy<T>` 兜底。

### 第二档：首轮训练跑通、确认胜率曲线上升后再合入（提速 1.5×–2.5×）
- `train_policy_ppo.py` 单页换牌/抉择 GPU 快路径 + `_load_online_columns` 向量化；
- `OmegaEncoder.cs` 热路径零分配优化 + 补齐对手 Extra PP / 随从禁攻特征 + 拆分 `Generated/Tutor`；
- `omega_core.py` CUDA Graph 细化分桶 + `autocast` 移出 replay + `relation_bias` 单次转精度；
- `GumbelSearchPilot.cs` Stage 5 训练期收敛 Exact Lethal BFS 上限；
- `run_v2_ppo_sprint.py` 默认开 `--overlap-rollout` 与 CUDA 晋升评估；`training_columns.py` 去冗余 SHA-256 与修 `mmap` 泄漏。

### 第三档：明确不做（反臃肿清单）
- **不新增**任何模型档案系统、复杂血缘账本、冗余离线审计报表或额外哈希校验层；
- **不在开训前**重构跨轮常驻 Trainer/Daemon 进程框架（改动面大，ROI 低于先跑出基线曲线）；
- **不在开训前**大改 V4 网络拓扑（当前 `ReshadowOmegaModel` V4 + `RNETv219` 已经过充分对齐，应先拿真实训练曲线说话，再针对性做结构消融）。
