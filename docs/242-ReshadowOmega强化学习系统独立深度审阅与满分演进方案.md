# 242 - Reshadow-Omega 强化学习系统独立深度审阅与满分演进方案

> **审阅基准**：基于当前工作树源代码独立审阅（未参考任何历史审阅文档），覆盖 Python 训练/推理/生态侧（`tools/reshadow_omega/*.py`）与 C# 编码/推理/搜索/自对弈侧（`tools/decksearch/Omega/*.cs`）。  
> **审阅目标**：聚焦**系统架构与代码逻辑**，围绕**提升训练效果（棋力上限、样本效率、策略/价值校准、零样本泛化）**与**提升训练速率/吞吐（端到端 wall-clock 加速、GPU 利用率、CPU SIMD 与数据管线效率）**，给出多维度量化评分与可落地的满分演进方案。

---

## 一、总评与多维度评分卡

Reshadow-Omega 已经具备一套在非完全信息 CCG 领域极为罕见的工程底座：可执行规则 AST 零样本编码、严格的战争迷雾契约测试、双栈（C# AVX2 SIMD + Python CUDA Graph TCP）推理、特权 Critic 非对称 PPO、信息集搜索与反对称构筑代理。

但从源码逐行审计来看，系统当前处于**「顶层理念领先，但底层实现存在多处静默失真、P0 逻辑缺陷与严重吞吐瓶颈」**的状态——尤其是：
1. **多处静默失效/数据损坏 P0 Bug**（例如 `ActionSetBlock.null_mix` 梯度恒为 0、`train_exploiter.py` 在训练前评估且读错 JSON 键名、`distill_snapshot_pool.py` 绕过多页逻辑导致崩溃与换牌蒸馏失真、`train_omega.py` 预加载路径截断活跃样本且 KL 刹车被 `CosineAnnealingLR` 覆盖、CUDA 守护进程在 `bsz ∈ [129, 256]` 必崩、`surrogate_cmamae.py` 与 `deck_pool_updater.py` Schema 不兼容）；
2. **RL 数学与信用分配偏差**（多步换牌/抉择几何平均比率破坏单步信任域且与验证 KL 尺度错配、特权 Critic 样本内预热导致优势坍缩且逃逸回滚、续局池缺少 `!isResumed` 守卫形成残局套残局漂移）；
3. **吞吐与算力配比严重失衡**（同步单线程单局阻塞把 GPU 批大小卡死在 ≤16、PFSP 对手强行跑 CPU SIMD、默认冲刺 80% 仿真算力花在评估门禁而非训练、AST 编码在每步训练中重复执行多达 3 次、在线 PPO 无双缓冲且按列同步 H2D、`NativeSimdInferencer` 逐 Token GEMV 导致权重重复流式读取 64 次）。

### 多维度评分汇总

| 维度 | 权重 | 当前得分 | 核心失分点（一句话摘要） | 满分后预期收益 |
|---|---:|---:|---|---|
| **1. 神经网络架构与表征设计** | 15% | **7.5 / 10** | `null_mix` 死梯度+0 号槽语义冲突、动作特征硬编码启发式捷径、特征槽位复用与死维度、`slot_capacity` 梯度爆炸 | 策略上限提升、零样本泛化更稳、消除静默表征失真 |
| **2. 强化学习算法与训练稳定性** | 20% | **7.2 / 10** | 多页蒸馏/课程回放/KL刹车 P0 Bug、多步换牌比率与验证 KL 错配、特权 Critic 样本内过拟合、重分析 MSE 不可辨识 | PPO 单轮有效提升率显著提高、换牌/抉择收敛加快、消除误回滚 |
| **3. 推理引擎与跨语言服务吞吐** | 15% | **6.5 / 10** | CUDA Graph `[129,256]` 崩溃、SIMD 逐 Token GEMV 无批并行、TCP 逐样本通道开销+Value 传冗余动作、每批 11 次 `pin_memory` | CPU 推理提速 **2–4×**，GPU 批推理吞吐提速 **3–6×** |
| **4. 自对弈采集、数据管线与训练吞吐** | 15% | **6.0 / 10** | 同步单局采集卡死 GPU batch≤16、PFSP 对手落回 CPU、残局池自反馈漂移、AST 重复计算+同步读回、3× CPU 拷贝与无预取 H2D | 端到端单轮 wall-clock 缩短 **3–5×**，GPU 利用率从 <15% 提至 >65% |
| **5. 非完全信息搜索与信念决策质量** | 10% | **6.8 / 10** | 敌方纯贪心非对抗响应、`qScale≥25.5` 低访问方差放大、Rollout 浪费 `OmegaOutput.Full`、信息集哈希碎片化与遗漏倒数 | 搜索胜率再涨、搜索速度提速 **2–3×**、蒸馏目标更平滑准确 |
| **6. 联赛机制、外层编排与评估统计** | 10% | **6.2 / 10** | Exploiter 训前评估+错键名、蒸馏门禁误退回 Hoeffding、80% 算力耗在串行评估、Bradley-Terry 与条件补弱未接线、统计口径偏严/偏松并存 | 有效训练样本密度提升 **3–4×**，破解非传递循环遗忘 |
| **7. 元环境生态演化与构筑闭环** | 5% | **6.5 / 10** | CMA-MAE 与 `deck_pool_updater` Schema 崩溃、无闭环自动调度、构筑投影锁死 13×3+1 无法搜科技单卡、合法性校验漏职业检查 | 打通「构筑演化→实战复验→PPO 牌表池」全自动闭环 |
| **8. 工程可信度、契约一致性与可观测性** | 10% | **8.0 / 10** | `check=False` 吞异常、AST 语义标志加载静默错配、多项训练指标（`search_kl`/分阶段梯度/蒸馏均值）口径失真 | 零静默退化、全链路监控指标数学精确 |
| **加权综合得分** | **100%** | **6.87 / 10** | **架构立意优秀（9 分级），工程与算法细节落地拖累至 6.87** | **修复 P0 + 落地 P1/P2 后可达 9.5–10.0 / 10** |

---

## 二、分维度深度代码审阅与满分方案

---

### 维度 1：神经网络架构与表征设计（当前：7.5 / 10）

#### 1.1 已定位的关键问题（源码证据）

1. **[P0 死代码+语义冲突] `ActionSetBlock.pointers()` 梯度恒为 0，且 `index == 0` 语义三义冲突**
   - **代码位置**：`tools/reshadow_omega/omega_core.py:410-426`，`tools/decksearch/Omega/OmegaEncoder.cs:1229, 300-306, 768`
   - **问题**：
     - `self.null_mix = nn.Parameter(torch.zeros(()))`，前向计算 `mix = self.null_mix.abs().tanh()`。PyTorch 中 `d|x|/dx` 在 `x=0` 处为 `0.0`，导致 `null_mix.grad`、`null_src.grad`、`null_dst.grad` **永远恒为 0**，整个空指针机制完全失效并在 RNETv216/v217 中导出全 0。
     - 更严重的是，`OmegaEncoder.cs:1229` 将己方主战者 `own.Leader` 映射为 `token = 0`。于是 `destination_index == 0` 同时代表：(a) 无目标（`PlayCard`/`EndTurn`）、(b) 合法目标=己方主战者（`PendingChoice` 奶脸/贴盾）、(c) 实体槽溢出（`cursor >= 64`）。一旦修复 `null_mix`，所有指向己方主战者的动作都会被误判为「缺失指针」。
2. **[P0 静默架构错配] `use_checkpoint_semantics()` 对部分 Deep-AST 消融标志静默失效**
   - **代码位置**：`tools/reshadow_omega/omega_core.py:127-134, 1377-1388`
   - **问题**：`astTreeBias` 和 `astMetaRoot` 不引入新权重键，但 `use_checkpoint_semantics()` 仅通过 `"ast_enc.tree_rel_position_bias.weight" in weights` 推断 `deepAstAttention`。若训练时开启 `astTreeBias=True` 或 `astMetaRoot=True` 但关闭 `astRelPos=False`，推理/评估加载 checkpoint 时会静默关闭这两项结构注意力，导致卡表嵌入完全错乱。
3. **[P0 数值隐患] Deep-AST 分支在 `use_meta_root=False` 时缺少全 Padding（白板卡）防护**
   - **代码位置**：`tools/reshadow_omega/omega_core.py:225-234` vs `251-253`
   - **问题**：标准分支会为全 padding 白板卡临时解开 token 0 并在事后清零 `h`，但 `251-253` 行直接把全 `-1e4` 掩码送入 `ast_transformer` 且不清零，FP16 下极易产生 NaN 或脏梯度。
4. **[P1 梯度爆炸] `slot_capacity` 模式下 `deck_posterior` 梯度可放大至 `1e20` 且暗手嵌入坍缩**
   - **代码位置**：`tools/reshadow_omega/omega_core.py:600-609, 628-640, 826-830`
   - **问题**：当 `eff_caps < mass` 时，`slot_probs = probabilities * (eff_caps / mass)`，随后取 `-log(slot_probs.clamp_min(1e-20))` 计算监督损失，回传至 `deck_posterior` 的梯度为 `-1 / eff_caps`（趋近 0 时爆炸）；且按列缩减后未对行重归一化，导致 `sum_c slot_probs[s, c] << 1`，暗手期望嵌入 `exp_emb` 整体衰减。
5. **[P1 策略捷径] 动作特征内嵌过重的人工启发式规则**
   - **代码位置**：`tools/decksearch/Omega/OmegaEncoder.cs:340-362, 544-552, 628-659, 382`
   - **问题**：主阶段动作 `af+5` 注入硬编码 `retention` 分值，并在 `retention < -0.4f` 时强行覆写 `af+6`（费用效率）为 `-0.5f`；`EndTurn` 的 `af+5/6` 依赖 `nonReservedPlayable`；换牌默认开启人工曲线/协同打分；`af+17` 漏判 `DrawsCards`，把抽牌法术标成 `-0.25f` 亏牌。网络容易走捷径拟合人工规则，限制中后期 RL 上限并损害新卡泛化。
6. **[P1 特征槽位复用、位压缩与死维度]**
   - **代码位置**：`OmegaEncoder.cs:275, 743-745, 792-841, 875-902, 1269-1277, 1546, 1559-1567`
   - **问题**：
     - Token 0 的 `feats[38]` 在主阶段存明牌斩杀比、在抉择阶段存 `prompt.Kind/6f`，语义冲突却同时送入 `feat_proj`、`bel_ctx_proj`、`cond_proj`（而 `feats[27..29]` 闲置）；
     - `PackRoleFlags` 把 4 个独立布尔角色位压缩成单一标量 `bits / 15f`，而抉择/换牌阶段的 `af+8..af+19` 共 **12 维全为 0**；
     - `bel_slot_feat` 输入 16 维中 **8 维（28, 29, 34..39）恒为 0**；`Cemetery.Count` 在每个可见实体 Token 的 `feats[36]` 重复写入；
     - ExArea 卡牌未走 `EffectiveCost`/`isPlayableNow` 计算（L1478-1488）；公开历史时间衰减在剩余槽位 `<4` 时分母错用 `maxCount` 而非 `4f`（L1364-1366）；`remOwnWard` 未检查护盾/超进化/免疫（L440）；主战者 `immune_damage`/`damage_cap` 未编码进 Token 0/1。
7. **[P2 归纳偏置缺陷]**
   - `SymbolicAstEncoder` (`omega_core.py:188-190`) 过滤了 `parent_ids >= 0`，导致多异能卡（入场曲+进化+谢幕曲）的顶级根节点之间没有兄弟边；
   - `V2TransformerBlock` (`omega_core.py:317-347`) 的 AdaLN 仅做 Scale 调制（无 Shift 与残差 Gate $\alpha$），紧接的 `QK-Norm` 会把 Q/K 上的标量缩放大部分归一化抵消；
   - `DeckAttentionPool` (`omega_core.py:350-374`) 的 4 个 Query 与局势无关，且 `log1p(copies)` 在 softmax 下对牌库总张数尺度不变（10 张 1 挂与 30 张 3 挂权重相同）；
   - `compute_privileged_wdl()` (`omega_core.py:649-698`) 仅向特权 Critic 传入敌方暗手的静态卡嵌入，缺失暗手的**增幅次数、在手回合、融合数、换牌保留标记**，且在 `self._last_*` 上缓存计算图造成非重入与 VRAM 滞留。

#### 1.2 达到满分的具体演进方案

1. **修复指针契约与空指针机制（RNETv218 契约升级）**：
   - **独立空指针哨兵值**：在 `OmegaEncoder.cs` 与 `omega_core.py` 中约定无目标/空指针使用显式哨兵 `255`（或单独 2 bit 掩码 `has_src / has_dst`），彻底与 `token 0`（己方主战者）解耦。
   - **修复 `null_mix` 梯度**：改为 `self.null_mix_logit = nn.Parameter(torch.tensor(-2.0))` + `mix = torch.sigmoid(self.null_mix_logit)`，保证初始近 0 且梯度处处非零。
2. **显式持久化 AST 语义元数据 + 全填充防护**：
   - 在 checkpoint 中保存 `ast_flags` 字典（`astTreeBias`/`astMetaRoot`/`astRelPos`），`use_checkpoint_semantics()` 优先读取显式标志而非猜测权重键。
   - 为 `omega_core.py:251-253` 补齐 `all_padded` 首 token 解掩与输出置零；在 `omega_core.py:188` 允许 `parent_ids == -1` 的顶层异能节点建立左右兄弟边（`edge_type = 3/4`）。
3. **稳定 `slot_capacity` 概率投影与梯度**：
   - 采用**可微 Sinkhorn-Knopp / 带残余项的 Soft Capacity Projection**：将 `eff_caps` 与 `slot_probs` 的对齐改为 `KL(slot_probs.sum(1) || eff_caps)` 软惩罚，或在截断比例 `scale` 上对 `eff_caps` 施加 `.detach()` / `clamp_min(0.05)`，并对截断后的每行重新归一化（加一个 `<OTHER/GENERATED>` 吸收槽避免归一化失真）。
4. **表征清洗与去启发式化（提升 RL 天花板）**：
   - **释放 12 维闲置动作槽**：将 `PackRoleFlags` 解包为 4 个独立 0/1 特征放入 `af+8..11`，补齐 `DrawsCards` 判定，将 PendingChoice 的 `prompt.Kind` 移至 Token 0 闲置的 `feats[27..29]`，解除 `feats[38]` 复用。
   - **渐进式去启发式（Heuristic Annealing）**：在 BC 冷启动阶段保留人工 `retention`/换牌分以加速启动；进入在线 PPO 后，通过配置逐步将人工启发式特征置零（或仅保留客观引擎事实特征，如剩余费用、抽牌数、击杀/存活、破盾），强迫网络学出超越人类启发式的残局与资源决策。
   - **修复编码细节 Bug**：补齐 ExArea 费用/可打出计算、历史 recency 固定除以 `4f`、主战者免疫/伤害上限编码、`remOwnWard` 的护盾/超进化/免疫判定，以及 `HandSlotOrigin` 拆分 `TutoredFromDeck` 与 `Generated`。
5. **强化主干、牌库池化与特权 Critic 表达力**：
   - **AdaLN-Zero 完整化**：在 `V2TransformerBlock` 增加轻量 `shift`（`beta`）与零初始化残差门控 `alpha1, alpha2`（C# 侧每层仅增 1 次向量加/乘，开销极小），避免被 `QK-Norm` 吞噬。
   - **局势条件化 `DeckAttentionPool`**：将 `[CLS]` 投影加到 4 个 Deck Query 上，并把 `log1p(total_deck_cards)` 作为标量通道拼入 `[MY_DECK_CTX]`，让牌库摘要随回合/血量/牌库厚度动态变化。
   - **富信息特权 Critic**：为 `priv_wdl_head` 的每个敌方暗手 Token 拼接其真实 `SpellboostCount`、`FuseCount`、`TurnsHeld` 与 `KeptInMulligan`（仅训练期，导出自动裁剪），并取消 `self._last_*` 实例属性缓存，改为显式返回 `state_cache` dict。

---

### 维度 2：强化学习算法与训练稳定性（当前：7.2 / 10）

#### 2.1 已定位的关键问题（源码证据）

1. **[P0 崩溃与蒸馏损坏] `distill_snapshot_pool.py:347-356` 绕过 `distill_multipage_decision`**
   - **问题**：`main()` 对 `special_decisions`（多页决策 + 换牌/抉择）直接调用 `_backward(..., paged=True)` 而未计算 `support` 和 `prefix`：
     - 任意多页决策（`len(g_rows) > 1`）因 `support` 形状 `[P, 64]` 与 `logits` 形状 `[1, 64*P]` 不匹配**直接抛 `RuntimeError` 崩溃**；
     - 单页换牌/抉择因 `prefix=None`，被错误地压成扁平全局 softmax 蒸馏，而非按条件前缀逐子决策蒸馏。
2. **[P0 静默丢样本+崩末尾] `train_omega.py:571-587` 预加载/预取路径在 `--replay-bc-fraction > 0` 时截断活跃样本**
   - **问题**：`current` 长度已是 `active_stride = batch_size - bc_count`（如 192），但 L576/L582 写了 `current[:-len(bc_indices)]`，白白砍掉 64 条活跃自对弈样本；且在 epoch 最后一个不满批上当 `len(active_indices) <= len(bc_indices)` 时产生空切片并与 `wide_actions` 错位崩溃。
3. **[P0 控制失效] `train_omega.py:678-688, 336, 759, 764` KL 刹车被 `CosineAnnealingLR` 覆盖且 `T_max` 算错**
   - **问题**：KL 超标时将 `pg["lr"] *= 0.85`，但同一步 L759 的 `scheduler.step()` 立刻按未修改的 `base_lrs` 重写 `pg["lr"]`（彻底无效）；且 `total_steps` 用 `batch_size` 而非 `active_stride` 计算，导致 `CosineAnnealingLR` 在最后 25% 训练步数中**越过波谷反向抬头升 LR**；断点续训保存 `start + batch_size` 跳过 `bc_count` 条样本。
4. **[P1 信任域破坏与 KL 错配] 多步换牌/抉择的 PPO 几何平均比率问题**
   - **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:867-882, 1269-1281, 1016-1020`
   - **问题**：
     - 将 $k$ 步联合对数概率差除以 $k$ 再做 PPO Clip：不同子步骤的正负漂移会互相抵消（例如第 1 张牌漂移 $+0.6$、第 2 张 $-0.5$，均值仅 $+0.05$ 逃过裁剪），同时每张牌的策略梯度被衰减 $1/k$（4 张换牌衰减至 $0.25\times$）。
     - 训练内 `approx_kl` 按 $1/k$ 归一化，但 `verify_ppo_ratio_unity`（验证集 KL 与原子回滚门禁）使用未归一化的联合 `new_lp - old_lp`，KL 放大 $O(k^2)$，造成训练早停与验证回滚的阈值尺度严重错配。
5. **[P1 优势坍缩+逃逸回滚] `warmup_privileged_critic` 在同批 rollout `t` 上先过拟合再算 GAE**
   - **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:781-796, 1860-1878, 1913`
   - **问题**：在计算 `t` 的 GAE 前，先用主优化器 `opt` 在 `t` 上拟合特权 Critic，随后立即在同一个 `t` 上求 $V_{\text{priv}}$ 算 GAE。这导致 TD 误差被样本内过拟合系统性压扁（优势信号丢失）；且 `pre_update_snapshot` 在 warmup **之后**拍摄，触发原子回滚时无法回到初始权重与优化器状态。
6. **[P1 信用分配与权重偏差]**
   - **分阶段 Z-score 放大换牌噪声（L722-735, 1259-1260）**：换牌阶段原始 GAE 方差远小于后期斩杀回合，独立 Z-score 把 Turn-0 噪声放大到单位方差，再被 `critical_mask` 强行托底权重 `>= 1.0`；且样本数 31→32 存在归一化跳变悬崖。
   - **`compute_ema_td_lambda_wdl`（L1526-1613）**：漏滤 `is_online` 混入离线行、硬编码 `intraTurnLambda=1.0` 忽略配置、无 `trainerStateIn` 时 EMA 与主网同权自举。
   - **`confident_keep_prob` 与 `learnability_weights`（L1107-1122, 1254-1265, 1475-1477）**：`learnability_weights` 的均值分母包含离线/无效行；`pol_is_b` 引入 `1/kp` 方差尖峰并可能把观测熵推高到 `>1.0`，扰乱自适应熵控制器。
   - **`search_reanalysis.py`（L27-52）**：用 `MSE(P(W)+0.5P(D), v)` 监督价值，无法区分「100% 平局」与「50% 胜 50% 负」，且在 0/1 附近梯度消失；搜索批次稀疏造成梯度脉冲式注入。
7. **[P2 状态与显存隐患]**
   - `snapshot_training_state` (`train_policy_ppo.py:1671`) 对 `opt.state_dict()` 做 GPU 端 `copy.deepcopy`，整个 PPO 训练期间**显存翻倍**；
   - `train_omega.py:727-759` 在 FP16 `GradScaler` 跳过 NaN/Inf 步时仍推进 `ema.update()` 与 `scheduler.step()`；
   - `omega_optim.py:223-234` 的 `ModelEma.update()` 对常量浮点 Buffer（`card_meta`/`num_vals`）每步做无效 EMA 读写。

#### 2.2 达到满分的具体演进方案

1. **立即修复 3 项 P0 逻辑 Bug**：
   - `distill_snapshot_pool.py:351` 统一走 `distill_multipage_decision`（透传 `sync_metrics=False`），确保多页与换牌/抉择前缀蒸馏完全一致；
   - `train_omega.py:576, 582` 去掉 `[:-len(bc_indices)]` 切片，将 `total_steps` 与 `next_batch` 统一按 `active_stride` 计算，并在 KL 刹车触发时同步缩放 `_MultiScheduler` 内部每个 scheduler 的 `base_lrs` 与 `eta_min`；
   - `train_omega.py` 对齐 `train_policy_ppo.py` 的 `GradScaler` 跳步守卫，避免脏步污染 EMA。
2. **子决策级 PPO（Sub-Decision Clipped PPO）修复换牌与抉择**：
   - 在 `OTRAJ007`（或回放预检阶段）保留每步子决策的 `old_logp_j`（$j=1\dots k$），PPO 策略损失改为**逐子决策独立裁剪**：
     $$\mathcal{L}_{\text{clip}}^{\text{multi}} = \frac{1}{k}\sum_{j=1}^{k} \min\Big(\rho_j A,\ \text{clip}(\rho_j, 1-\epsilon, 1+\epsilon) A\Big),\quad \rho_j = \exp(\log \pi_\theta(a_j|s,a_{<j}) - \log \pi_{\text{old}}(a_j|s,a_{<j}))$$
   - `verify_ppo_ratio_unity` 同步采用逐子决策平均 KL，使训练早停 `targetKl` 与验证回滚 `rollbackMaxValKl` 严格同纲。
3. **无泄露特权 Critic 训练与 K-Fold / 历史批预热**：
   - 删除「在当前 rollout `t` 上预热后再在 `t` 上算 GAE」的逻辑；若需冷启动特权 Critic，改为**使用上一轮历史轨迹**或**对 `t` 做 2-Fold 交叉拟合**（Fold A 训临时副本估 Fold B 的 $V_{\text{priv}}$，反之亦然），且预热使用独立临时优化器。
   - 将 `pre_update_snapshot` 移至任何参数更新之前，并将 `opt.state_dict()` 递归 `.cpu()` 后再快照，彻底消除双倍显存占用。
4. **更稳健的 Advantage 归一化、价值目标与重分析融合**：
   - **全局尺度 + 分阶段中心化**：对所有阶段使用**统一全局标准差**做缩放（仅按阶段减均值去偏），或对 Phase 1/2 施加软收缩方差 $\sigma_p = \sqrt{\frac{n_p \sigma_p^2 + n_0 \sigma_{\text{global}}^2}{n_p + n_0}}$（$n_0 = 64$），消除 31→32 跳变与换牌噪声放大。
   - **修复 `ema_td` 与重分析价值损失**：`compute_ema_td_lambda_wdl` 严格过滤 `is_online & outcome_valid` 并透传 `intraTurnLambda`；`search_reanalysis.py` 改为导出搜索 3 分类 WDL 概率目标并用**软目标交叉熵**替代 MSE，且把重分析样本按均匀小批混入每一个 PPO 更新步（消除脉冲梯度）。
   - **修复 `confident_keep_prob` 熵估计与 `ModelEma`**：熵控制器使用未乘 `pol_is_b` 的原始分布熵；`ModelEma.update()` 仅遍历 `named_parameters()`，跳过常量 buffer。
5. **从纯单轮抛弃式 PPO 演进为「Off-Policy 修正小滑窗（V-trace / PPG 辅助价值轮）」**：
   - 卡牌对局终局奖励稀疏，单轮 80 局仅训 2 epoch 后全部丢弃样本效率极低。建议引入 **PPG（Phasic Policy Gradient）式辅助阶段**：策略头仅在当前 on-policy 批上做 2–3 epoch PPO 更新，而 **WDL 价值头、特权 Critic 与对手信念头**可安全复用最近 3–4 轮历史轨迹（配合 KL 约束保护共享主干表征，即 PPG auxiliary phase），价值与信念样本量瞬间提升 **3–4×** 且不引入策略 off-policy 偏差。

---

### 维度 3：推理引擎与跨语言服务吞吐（当前：6.5 / 10）

#### 3.1 已定位的关键问题（源码证据）

1. **[P0 必现崩溃] CUDA Graph 守护进程在 `bsz ∈ [129, 256]` 直接抛异常断连**
   - **代码位置**：`tools/reshadow_omega/omega_core.py:1421, 1488, 1690-1691, 1723`
   - **问题**：`graph_buckets = (16, 32, 64, 128, 256)` 允许 `bsz ∈ [129, 256]` 落入 `256` 桶，但 `fixed_batch_forward` 硬检查 `1 <= size <= 128`，触发 `ValueError` 直接终止连接。
   - **并发与死开关缺陷（L1549, 1593, 1693, 1707-1714）**：多卡模式下 `gpu_lock` 未使用导致 `captured_items` 竞态；`record_stats` 只统计 GPU 0；默认启用 `use_graph_buckets` 时 `OMEGA_COMPACT_HIDDEN_SLOTS=1` 被 `not physical_batch` 条件静默跳过。
2. **[P1 CPU SIMD 算力浪费] `NativeSimdInferencer` 逐 Token GEMV，无矩阵分块 GEMM 与批并行**
   - **代码位置**：`tools/decksearch/Omega/OmegaInference.cs:400-417, 721-796, 1002-1123`
   - **问题**：
     - `EvaluateBatch` 串行逐样本调用 `Evaluate`；
     - 在每个样本内，Transformer 的 `Wqkv`/`Wo`/`FfnGate/Up/Down` 和策略头的 `srcProj`/`dstProj`/`actAttnWqkv`/`actAttnWo` 全部在 `for (int t = 0; t < activeLen; t++)` 循环里调用 4-row GEMV。权重矩阵每层被从 L2/L3 缓存重复流式读取高达 **64 次**，完全受限于内存带宽而非 AVX2 FMA 算力；
     - `Silu`、Softmax/Sigmoid 中的 `MathF.Exp`、`JointActs` 双线性项、AdaLN `EffGamma1/2`、`LayerNorm`、`LinearGeluSpan` 仍为标量循环；
     - `ObservedOppBag`、`OwnDeckBag`、暗手槽位在单次前向中对 `NumCards` 重复线性扫描多次（仅 `OwnDeckBag` 就扫 `1 + 3 * DeckQueries = 13` 遍）。
3. **[P1 IPC 与序列化瓶颈] CUDA TCP 客户端逐样本通道开销 + 冗余带宽 + 每批 11 次 `pin_memory()`**
   - **代码位置**：`OmegaInference.cs:1340-1484`，`omega_core.py:1671-1688`
   - **问题**：
     - `EvaluateBatchAsync` 把调用方已经凑好的 batch 拆成逐个 `SubmitAsync`（每条分配 `TaskCompletionSource` + `ConcurrentDictionary` + `SemaphoreSlim` + `Channel`），且 2 条 pipeline 可能把同一批次拆散；
     - `DispatchLoopAsync` 在未满批时用 `Thread.SpinWait(32)` 忙等高达 250µs；每次 dispatch 产生 LINQ `GroupBy/ToArray` 分配；
     - `PackBatchRequest` 对 `OmegaOutput.Value`（`OMG3`）仍传输 64 个完整动作张量（**每样本浪费 5,376 字节**，占载荷 >50%）；
     - Python 守护进程每收到一个 TCP 批，都新建 11 个 NumPy 数组并调用 `.pin_memory()`（触发 11 次 OS 级 `cudaHostAlloc`/`cudaFreeHost` 锁页系统调用）；
     - 在线采集（`CreateOnPolicy`）强行禁用 FP16（`fp16: !_requireCuda`），放弃了 TensorCore **1.5–2×** 加速。
4. **[P1 宽动作回退瓶颈]**
   - 任何 `ActionCount > 64` 的状态均被踢回 CPU SIMD；批量推理中还为每个宽动作样本 `Task.Run`，与自对弈工作线程争抢线程池。

#### 3.2 达到满分的具体演进方案

1. **修复 CUDA 守护进程 P0 崩溃与多卡并发问题**：
   - 将 `fixed_batch_forward` 上限同步放宽至 `max(graph_buckets)`（256）；用专用锁保护 `captured_items` 并聚合所有 GPU 的统计；将 `compact_slots` 与 `graph_buckets` 解耦（在 padding 到 `physical_batch` 之前压缩隐槽）。
2. **CUDA 守护进程与 TCP 协议零分配重构（预期 GPU 推理提速 3–6×）**：
   - **预分配 Pinned Staging Ring Buffer**：每个 GPU worker 预先分配固定 `max_batch=256` 的 Pinned CPU Tensor 池，socket 直接 `recv_into` 写入其 NumPy 视图后立刻 `non_blocking=True` 拷贝进静态 CUDA Graph 输入缓冲，彻底消除每批 11 次 `cudaHostAlloc`。
   - **新增 `OMG5` 紧凑协议（按 `OmegaOutput` 分流 + 变长/动态 K 支持）**：
     - `Value` 模式不传输任何动作张量（带宽立减 >50%）；
     - 支持在固定 64 动作快路径之外，携带 `K > 64` 的动态动作载荷（在 GPU 侧走非 Graph eager 路径直接执行一次主干 + 动态 K `ActionSetAttention`），彻底消除宽动作 CPU SIMD 回退。
   - **批单元直提交（Batch-Native Submission）**：`EvaluateBatchAsync` 将整批作为一个 `BatchRequest` 直接入队，消除逐样本 `TaskCompletionSource`/LINQ 分配；用自适应 `ManualResetEventSlim` / 微秒级 `Yield` 替代 250µs 死自旋。
   - **BF16/TF32 + 行为权重同精度校验**：在 Ampere/Ada（RTX 4060 等）上开启 `TF32`（`torch.backends.cuda.matmul.allow_tf32 = True`）或在 C# 采集与 Python PPO 比率预检中统一使用 `BF16/FP16`（保持采集与回放同 dtype 即可保证 ratio 误差 `< 1e-4`），白嫖 TensorCore 1.5–2× 推理提速。
3. **`NativeSimdInferencer` 升级为微内核 Tiled GEMM + 向量化激活（预期 CPU 推理提速 2–4×）**：
   - **6×8 / 4×16 Register-Blocked GEMM（`LinearTokensGemm`）**：一次加载 4–8 行权重到 AVX2 寄存器，同时与 4–6 个 Token 的输入做 FMA（`Vector256.FusedMultiplyAdd`），将权重带宽需求降低 **4–6×**；
   - **快速向量化 `Exp256`（Estrin/Cephes 多项式近似，精度 `< 1e-6`）**：向量化 Softmax、Sigmoid、SiLU、AdaLN 与 `LayerNorm`；
   - **稀疏索引压缩**：前向开头扫描一次 `ObservedOppBag` 与 `OwnDeckBag`，记录非零 `(cardIdx, count)` 稀疏列表（牌库最多 40 张卡、通常 ≤16 种卡），将后续 13 遍 `O(NumCards)` 扫描降为 `O(16)`；
   - **`EvaluateBatch` 线程并行 + Scratchpad 复用**：当 `batch.Count >= 4` 且调用方不在外层并行池内时，按 batch 分片并行，并提供可复用输出结构体避免每步堆分配。

---

### 维度 4：自对弈采集、数据管线与训练吞吐（当前：6.0 / 10）

#### 4.1 已定位的关键问题（源码证据）

1. **[P0 吞吐死穴] 同步单局线程模型把 GPU 批大小死锁在 ≤16，且 PFSP 对手被踢回 CPU**
   - **代码位置**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:287, 338, 396-405, 536`
   - **问题**：
     - 采集器用 `Parallel.For` 跑 16 局一个 block，每个线程同步阻塞在 1 局的 `Evaluate()` 上，导致 GPU 瞬时并发上限 ≤16（永远吃不满 `_maxBatch=128`）；
     - 每 16 局一个同步屏障，长对局尾部 GPU 批大小退化到 1–2；
     - **致命遗漏（L338）**：即使主模型开启 `--actor-backend cuda`，所有非 self 的 PFSP 历史对手仍被硬编码为 `new NativeSimdInferencer(...)` 跑在 CPU 上！非镜像局 50% 的决策回合全部卡死在 CPU，既拖慢单局又饿死 GPU 批处理。
2. **[P0 分布漂移] 残局续局池缺少 `!isResumed` 守卫，形成「残局套残局」自反馈循环**
   - **代码位置**：`OmegaOnPolicyTrajectory.cs:538-561`，`OmegaCloseStatePool.cs:164-174`
   - **问题**：续局游戏不写持久化 `newPrefixes`，但 L538 仍把续局过程中产生的状态抓入内存 `closePool` 供后续 block 采样，导致续局池随采集进程不断向后期回合（T7–T9）漂移；且 `TrySampleResumedRunner` 仅重洗牌库不重采样双方暗手，高权重快照被反复复用时手牌完全冻结。
3. **[P1 训练期算力黑洞] AST 重复编码 + 每步 8–10 次 CUDA 同步 + 手写 Attention + 串行换牌循环**
   - **代码位置**：`omega_core.py:229, 233, 335-340, 397-402, 803-859`，`train_omega.py:669`，`train_policy_ppo.py:1166-1209, 1325-1326, 1348`
   - **问题**：
     - 冻结的 `anchor_model`（`train_omega.py`）和缓慢移动的 `ema.shadow`（`train_policy_ppo.py`）在**每一个 minibatch** 都重新跑一遍全卡库 2 层 AST Transformer；`ast_consistency_coef > 0` 时同批还多跑一次；
     - `omega_core.py` 中 6–8 处 `if tensor.any():` 与 `train_policy_ppo.py:1325-1326` 的 `if float(margin_w.sum()) > 0` 每批强制触发 GPU→CPU 同步读回；
     - `V2TransformerBlock` 与 `ActionSetAttention` 使用手写 `matmul + softmax + matmul` 而非 PyTorch 融合 `F.scaled_dot_product_attention`；
     - `train_policy_ppo.py` 中每个换牌/抉择样本在 Python `for` 循环中逐条 `_fetch_rows().to(device)` 并单独发射一次小 kernel。
4. **[P1 数据管线低效与锁竞争]**
   - **代码位置**：`tools/reshadow_omega/training_columns.py:80-87, 268-317, 329-492`，`gpu_timeslice.py:17-75`，`OmegaEncoder.cs:286-350, 723-726, 1178-1183`
   - **问题**：
     - 课程 `DoubleBufferedBatches` 在主线程同步预取且做 **3 次完整主机内存拷贝**（随机 mmap 索引拷贝 → `astype(copy=True)` 二次拷贝 → 拷贝进 pinned 内存）；
     - 在线 PPO (`OnlineColumnarView`) **完全没有双缓冲、未用 pinned memory、每批 12–15 次阻塞式逐列 `.to(device)`**；`write_online_columnar_cache` 统计 `lineage_counts` 复杂度为 $O(N \times \text{num\_lineages})$；
     - `gpu_timeslice.py` 每个微批次执行 `touch + flock + json解析 + glob + os.kill + torch.cuda.synchronize() + rename + unlink`，彻底打断 GPU 异步流水线；
     - C# `OmegaEncoder.cs` 在每个合法动作循环内部反复跑循环不变的 LINQ（`own.Hand.Any/Count`、`own.Board.Any`），无条件拼接 `CanonicalActionKey` 字符串，每次 `PendingChoice` 全 8 区 `SelectMany().GroupBy().ToDictionary()`。

#### 4.2 达到满分的具体演进方案

1. **异步多局协程步进采集器（Async Coroutine Rollout Pool，预期采集提速 4–8×）**：
   - 废除「16 线程同步阻塞 16 局 + 16 局大屏障」模式，改为 **64–128 局并发轻量状态机（`GameFiber`）** 驱动于 8–16 个工作线程之上：
     - 每局推进到需要神经网络决策时，**立即 `await` 挂起**并将编码后的状态投入共享批量推理队列；
     - 推理引擎每次凑齐 `64–128` 个请求（或超时 0.5–1ms）一次性送入 CUDA Graph，返回后唤醒对应局继续推进；
     - 任意一局结束立即补位开启新局（无 16 局尾延迟气泡），并在后台异步流式写出轨迹分片。
2. **多模型共享 CUDA 守护进程（解决 PFSP 对手落回 CPU）**：
   - 在 `serve_cuda_daemon` 中维护一个轻量 **LRU 模型权重槽（可常驻 4–8 个 `model_id` 的 4–6MB RNET 权重，显存总占用 < 50MB）**，TCP 请求头增加 2 字节 `model_id`。PFSP 所有历史对手与 Exploiter 全部走 GPU 批推理，CPU 彻底解放只做规则仿真与编码。
3. **消除训练期 35–50% 冗余计算**：
   - **冻结/EMA 卡表缓存**：`anchor_model` 的 `card_tables` 在 epoch 前只算 1 次；`ema.shadow` 的 `card_tables` 每 $K=16$ 步刷新一次（`decay=0.997` 下 16 步漂移 `< 0.5%`），或每 PPO epoch 开始时一次性缓存 `ema_logp`（严格等价于固定锚点 R-NaD）；`ast_consistency_coef` 直接复用主前向产出的 `ast_only`；
   - **批量化 `special` 决策**：把一个 minibatch 内所有换牌/抉择前缀展平拼接为 `[sum(k_i), ...]` 一次发射 `score_actions`；
   - **零同步前向与融合 SDPA**：用 `torch.where` 替换 `omega_core.py` 全部 6–8 处 `.any()` 分支与 `train_policy_ppo.py:1325-1326` 的同步判断；将 `V2TransformerBlock` 与 `ActionSetAttention` 切换为 `F.scaled_dot_product_attention`。
4. **重写数据加载管线与 C# 零分配编码器**：
   - **真后台线程预取 + 零多余拷贝**：为 `OnlineColumnarView` 和 `DoubleBufferedBatches` 统一实现后台 `ThreadPoolExecutor` 预取器，直接将 mmap 列读入预分配 Pinned Buffer（去除 `astype(copy=True)`），打包为单一连续 pinned 视图后在独立 CUDA Stream 上 `non_blocking=True` 异步传输；`write_online_columnar_cache` 用 `np.unique(lineage_np, return_counts=True)` 替代 $O(N \times L)$ 循环。
   - **移除 `OmegaEncoder.cs` 热路径分配**：把 `bossPlayableInHand`/`zeroRefillInHand`/`boardHasBoss` 提到动作循环外；用 `ThreadStatic` 可复用数组/小型 `Span` 字典替代 `EncodeCommonTokens` 的 4 个集合与 `EncodePendingChoice` 的 LINQ；仅在需要哈希/审计时延迟生成 `CanonicalActionKey`（平时用 64-bit 整型 `ActionKey64` 替代字符串）。
5. **修复残局池反馈漂移与多样性**：
   - 在 `OmegaOnPolicyTrajectory.cs:538` 加上 `if (!isResumed)` 守卫，严禁续局产生二次残局快照；
   - `TrySampleResumedRunner` 抽中快照后，调用 `OpponentBelief` / 牌库分布对**未公开暗手槽**做合法重决定化（保持已公开牌与手牌张数不变），消除固定手牌记忆过拟合。

---

### 维度 5：非完全信息搜索与信念决策质量（当前：6.8 / 10）

#### 5.1 已定位的关键问题（源码证据）

1. **[P1 非对抗敌方模型] 敌方响应纯贪心，导致搜索高估脆弱战术**
   - **代码位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:688, 720-723, 906-914`，`GumbelSearchPilot.cs:1324, 1365-1436`
   - **问题**：`OmegaHistoryPilot` 在敌方节点忽略 `Visits`/`ValueSum` 永远走 `argmax(Priors)`，`CompleteEnemyTailsAsync` 也纯贪心且最多截断 6 步；`GumbelSearchPilot` 中己方 rollout 加了 `±0.275` 探索噪声，敌方却纯贪心+强制执行启发式 `FlushFreeFaceAttacksAsync`（易误判护盾/反伤/守护）。
2. **[P1 高方差与搜索偏差]**
   - **过激 `qScale`（`OmegaHistoryPilot.cs:39-41, 847`；`GumbelSearchPilot.cs:246-248, 954`）**：`CVisit=50, CScale=0.5` 使 $N=1$ 时 `qScale >= 25.5`，单次 rollout 的 `0.10` 估值波动就让 logit 剧烈偏移 `2.55`（>12× 概率跳变），在 Sequential Halving 早期极易误杀好招并产出过尖的蒸馏目标；
   - **配对世界失效预算泄露（`GumbelSearchPilot.cs:901-913`）**：波次内任意候选失败导致整波丢弃，但 `remainingBudget` 已扣除全部候选消耗；
   - **换牌搜索浅视偏差（`GumbelSearchPilot.cs:430-546`）**：最多只评 4 个掩码、1–2 个世界，且只推演到 Turn 1（`max_pp=1`，不含对手回合），强烈偏向 1 费快攻曲线而忽视中后期核心留牌；
   - **抽样斩杀短路（`GumbelSearchPilot.cs:820-832`）**：单世界 BFS 搜到斩杀并在 8 世界复验后，直接绕过 Gumbel 注入 `0.68` one-hot 目标，对依赖摸牌/随机弹射的线路存在过拟合风险。
3. **[P1 搜索热路径浪费与信息集缺陷]**
   - `GumbelSearchPilot` 在仅需策略先验的 rollout 步骤（L496, 1321, 1394, 1455, 2243, 2331）全调 `OmegaOutput.Full`（白算 WDL+Belief+SlotCap），且在仅需 `Value` 的叶节点调全量 `EncodeFullMainPhase`；
   - `OmegaHistoryPilot` 先执行全量编码与哈希再查子节点缓存（L428-438），每次命中都白做编码；用字符串 `MatchActionByKeyExact` 匹配动作；`SettleChoicesGreedy` 同步推理打断波次批处理；默认 `_leafBatchSize = 4` 太小且按 `OmegaOutput` 二次拆分；
   - `ComputePublicStateHash`（L1114-1117）漏哈希场上护符倒数（`Board` 实体未像 `CrestArea` 那样计入 countdown），存在同世界置换表碰撞；敌方节点哈希包含敌方决定化手牌导致子树碎片化。

#### 5.2 达到满分的具体演进方案

1. **轻量对抗敌方搜索（Minimax-PUCT / Top-2 Counter-Response）**：
   - 在 `OmegaHistoryPilot` 敌方节点启用对称的**反向 PUCT（最小化己方价值）**，使搜索能发现对手的解场/反斩杀惩罚；在 `GumbelSearchPilot` 中移除强制 `FlushFreeFaceAttacksAsync` 启发式，改由神经网络先验统一控制，并对敌方 top-2 高概率动作做分支评估。
2. **平滑 Gumbel 温度与预算守恒**：
   - 将 `Gumbel` 的 `sigma(Q)` 改为标准 AlphaZero/Gumbel-MuZero 公式 `(CVisit + maxVisit) * CScale` 中更稳健的低访问配置（例如 `CVisit = 10..20, CScale = 0.25` 或按 `min(maxVisit, ...)` 渐进拉升 `qScale`），避免 1–2 次访问就锁死分支；
   - 仅在实际计入统计的有效评估完成后扣减 `remainingBudget`；
   - 将换牌搜索从「Turn 1 短推演」改为「**信念采样 4–8 世界 + 直接用校准后的 WDL 价值头评估换牌后手牌期望价值**」（或推演至双方各结束 1 回合），消除 1 费曲线偏置。
3. **搜索管线提速 2–3×（零冗余编码与大波次）**：
   - 引入 `OmegaOutput.PolicyOnly`（跳过 WDL 与 Belief 后半段）和 `EncodeStateOnly`（Value 叶节点跳过所有动作编码）；
   - `OmegaHistoryPilot` 改为先用轻量 64-bit `ActionKey64` + 状态增量哈希查 `curNode.Children`，未命中再编码；
   - 将 `SettleChoicesGreedy` 纳入异步波次队列，把 `_leafBatchSize` 默认提升至 `16–32`（配合 `GameFiber` 跨局合批），并在 `ComputePublicStateHash` 补齐场上护符倒数、潜行、光环与主战者状态。

---

### 维度 6：联赛机制、外层编排与评估统计（当前：6.2 / 10）

#### 6.1 已定位的关键问题（源码证据）

1. **[P0 彻底失效] `train_exploiter.py` 在训练前评估 + 读错 JSON 键名 + 吞异常 + 永不清理**
   - **代码位置**：`tools/reshadow_omega/train_exploiter.py:38, 68, 99-100, 145-150, 170-192`，`run_v2_ppo_sprint.py:450-458`
   - **问题**：
     - 先跑 `collect_cmd` 统计 `last_main_score`，**之后才跑 `train_cmd`**！默认 `--rounds 1` 时，注册到联赛的胜率其实是**未训练初始权重的镜像局噪声**，训完的 Exploiter 从未被评估；
     - L176 读 `m.get("mainSeat", 0)` 且用 `winner == -1` 判平局，而 C# 实际写入 `"learnerSeat"` 与 `-2`！结果永远把 Seat 0 当主席（Seat 1 胜负全反），且所有平局记 0 分；
     - 在 CPU SIMD 上硬设 `ratio_tol=1e-3`（易触雷），而 `run_v2_ppo_sprint.py:458` 用 `check=False` 静默吞掉失败；注册的 `role="specialist"` 永不被 `_prune_historical` 清理，长期稀释采样池。
2. **[P0 门禁误退化] 蒸馏晋升门禁漏传 `method=args.promotion_method`**
   - **代码位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:115, 410-413, 545-547`
   - **问题**：PPO 晋升传入 `method="paired_t"`，但蒸馏晋升漏传该参数，静默退回 `method="hoeffding"`。在 56 块（224 局）下 Hoeffding 半径高达 **±19.8%**，导致蒸馏产物几乎不可能通过晋升，白耗 224 局评估。
3. **[P1 算力配比倒挂与串行空转] 80% 仿真花在评估，GPU 90% 时间空转**
   - **代码位置**：`run_v2_ppo_sprint.py:122-149, 294, 340, 356, 418-434`
   - **问题**：默认 4 轮冲刺仅采 **320 局**训练，却要打 **1,264 局**评估/门禁/校准/诊断；各阶段严格串行且多为 CPU 单进程，每轮 `look` 还冷启动新的 `dotnet` 进程；`--overlap-rollout` 在联赛注册和 Exploiter 更新之前启动（拿到过期对手池），且与晋升评估抢占同一批 CPU 核心。
4. **[P1 核心算法模块未接线 & PFSP 缺陷]**
   - `bradley_terry.py` 与 `pfsp_league.py` 的 `opponent_conditional_matchup_weights` 仅存在于单元测试，生产冲刺完全未调用；
   - 当前 `matchup_weights` 把 `(A vs B)` 与 `(B vs A)` 折叠为无序对，克制关系正负抵消；
   - `sample_opponents` 在采样后才过滤 `cur_rnet` 自身，导致对手槽从 2 缩水为 1；单局噪声主导无权重 `hard` 打分；缺少 Nash / Fictitious-Play 混合策略权重。
5. **[P1 统计口径与校准缺陷]**
   - `promotion_interval` (`run_v2_ppo_sprint.py:63-112`) 的 `paired_t` 用了 Chernoff 界 `2.96` 而非 Student-t，却又在 L105 允许 `low > margin - 0.02` 放行统计上可能退步 `-1.9%` 的候选；`sprt` 把 4 局镜像块错当 4 次独立伯努利试验；
   - `calibrate_wdl_temperature.py` 仅在冲刺末尾运行（中段搜索重分析全用未校准 WDL），全局单标量且按状态等权（长控局权重是快攻局的 4 倍），并把 `1/T*` 直接烘焙进 `wdl_out` 权重，污染续训优化器尺度；
   - `bradley_terry.py:146-152` 参数自助法忽略平局且在全胜/全败格 CI 宽度坍缩为 0。

#### 6.2 达到满分的具体演进方案

1. **修复 Exploiter 与蒸馏门禁 P0 Bug**：
   - `train_exploiter.py`：训练结束后追加一轮独立的评估采集（或评估新权重），修正 `"learnerSeat"` 与 `winner == -2`，对齐 SIMD `ratio_tol=1e-2`，`run_v2_ppo_sprint.py` 改为记录显式错误告警而非静默 `check=False`；为 `specialist/exploiter` 增加容量上限（如最多保留最近 4 个 + 最难缠 2 个）。
   - `run_v2_ppo_sprint.py:545-547` 补传 `method=args.promotion_method`。
2. **重构外层冲刺架构：把训练/评估算力比从 20:80 扭转为 75:25**：
   - **轻量连续训练 + 定期里程碑门禁**：取消每 80 局就打 224 局完整晋升门禁的昂贵做法。改为每轮采 **160–256 局**（借由异步协程采集+GPU 批推理，耗时反比之前更短），先用**免仿真门禁**（验证集 KL + 比率一致性 + 12 题残局快速校验，耗时 < 5 秒）决定是否立即推进权重；每 **3–4 轮**才做一次完整的跨代锚点 **Bradley-Terry** 配对评测。
   - **流水线并行（Learner-Actor 解耦）**：GPU 执行当前轮 PPO + PPG 辅助价值/信念更新的同时，CPU/GPU 异步采集下一轮（使用已更新好的最新联赛状态，并严格隔离线程配额避免 CPU 过载）。
3. **升级 PFSP 为「有向对阵条件采样 + 近似 Nash 元博弈联赛」**：
   - 接线 `opponent_conditional_matchup_weights`，按有向三元组 `(learnerClan, oppClan, first)` 统计胜率，并使用 **Beta-Binomial 经验贝叶斯平滑**（先验 $\alpha_0=\beta_0=2$）消除单局噪声；
   - 在 `sample_opponents` 内部预先排除 `cur_rnet`，保证每次精确采满目标对手数；
   - 维护历史快照间的稀疏胜率矩阵，用 **Bradley-Terry + Replicator Dynamics / AlphaStar-PFSP 混合分布**（例如 50% Self-Play + 35% PFSP 难缠历史 + 15% Active Exploiter）调度对手，真正破解 7 职业非传递循环。
4. **修正统计检验与分桶温度校准**：
   - `paired_t` 改用标准分组配对 t 分布（或区块级 Stratified Bootstrap CI），`sprt` 以**每 4 局配对块均分**为基本独立观测单位而非 4 个独立伯努利试验；
   - 接线 `bradley_terry.py` 到冲刺主循环，改用**区块级非参数 Bootstrap**（保留平局与配对相关性，避免全胜格 0 宽 CI）；
   - 将 WDL 温度校准改为**显式只读校准参数 `wdl_temp`（不改动 `wdl_out` 权重）**，按**每局等权（episode-weighted）**拟合，并支持按回合阶段（T1–T3 / T4–T6 / T7+）分段温度或轻量化缩放，在每次 `--omega-reanalyze` 前自动刷新校准。

---

### 维度 7：元环境生态演化与构筑闭环（当前：6.5 / 10）

#### 7.1 已定位的关键问题（源码证据）

1. **[P0 联调崩溃] `surrogate_cmamae.py` 与 `deck_pool_updater.py` 数据契约完全不兼容**
   - **代码位置**：`surrogate_cmamae.py:536-544`，`deck_pool_updater.py:32-46, 110, 184`
   - **问题**：CMA-MAE 输出的是 `deck: [[ast_card_index, count]]`，缺失 `name`/`clan`/`cards`/`cardCounts` 且用的是 AST 内部索引而非游戏 `cardId`，传给 `deck_pool_updater.py` 直接抛 `ValueError`。
2. **[P0 校验与替换漏洞] `deck_pool_updater.py:49-69, 105-141`**
   - `validate_proposed_deck()` 从未校验卡牌是否属于合法职业（本职业+中立）；
   - 候选缺 `"clan"` 字段时以 `clan=""` 算哈希，可绕过冻结评估集与训练集去重检测；
   - `update_training_roster()` 替换旧卡组时不校验 `candidate_score > victim_score`，可能用 52% 胜率的新卡组覆盖 56% 的老强卡组。
3. **[P1 搜索空间阉割与闭环断链]**
   - `surrogate_cmamae.py:147` 强制前 13 张高分卡各拉满 3 张（`13×3 + 1 = 40`），从结构上锁死了 14 种卡结构，**永远无法搜索 15–20 种卡带 1 挂/2 挂科技单卡的真实构筑**；
   - `uncertainty_scale` (`L164-171, 476`) 把含单局二项噪声的误差尺度乘到了不含单局噪声的元环境期望胜率标准差上；
   - 整个「CMA-MAE 提案 → C# 隔离复验 → `deck_pool_updater` 更新 `rosters.json` → 下一代 PPO 训练」闭环没有任何脚本自动串联。

#### 7.2 达到满分的具体演进方案

1. **统一构筑交换 Schema 并补全强校验**：
   - 在 `surrogate_cmamae.py` 导出时通过 `ast_index -> cardId` 映射输出标准格式 `{"name", "clan", "cardCounts": {cardId: count}, "source", "metrics"}`；
   - `deck_pool_updater.py` 强制校验 `clan` 非空、每张卡属于 `{clan, Neutral}`、非衍生/非留出卡，且替换时严格要求 `candidate_score > victim_score + replace_margin`。
2. **解锁真实 CCG 1-of/2-of 科技卡构筑空间**：
   - 重写 `project_legal_deck`：改用**连续张数映射**（例如 `desired = clamp(round(3 * sigmoid(u_pop / tau)), 0, avail)` 后按边际 `u_pop` 贪心补齐或裁减至 40 张），自然支持 1 挂解场/斩杀、2 挂润滑与 3 挂核心的真实构筑分布。
3. **打通「构筑-对弈协同演化」闭环脚本（`run_coevolution_cycle.py`）**：
   - 每完成 1 个大代（如 10–15 轮 PPO），自动触发：① `MetaEcologySolver` 算当前 72/28 均衡分布 $\pi_t$ → ② `surrogate_cmamae.py` 结合最新实战战绩微调代理并按 $\pi_t$ 提案各职业新构筑 → ③ C# 对新构筑与当前训练池做快速配对复验 → ④ `deck_pool_updater.py` 在严格校验证冻结评估池哈希后安全注入新强构筑进入下一代 PPO 的 `rosters.json`。

---

### 维度 8：工程可信度、契约一致性与可观测性（当前：8.0 / 10）

#### 8.1 已定位的关键问题

- 多处静默降级/吞错：`run_v2_ppo_sprint.py:458` (`check=False`)、`use_checkpoint_semantics` 静默关 AST 标志、`OMEGA_COMPACT_HIDDEN_SLOTS=1` 静默被忽略；
- 指标口径失真：`train_policy_ppo.py:1390-1394` 分阶段梯度量漏乘 `1/k`（换牌梯度虚高 3–4×）；`train_policy_ppo.py:1496` `search_kl`/`search_value_mse` 除以总批次数而非重分析批次数；`distill_snapshot_pool.py:337 vs 357` `avg_loss` 把单条特殊决策与整批 64 条普通决策等权平均；`bradley_terry.py:165` CLI 帮助文档与代码解析格式不符。

#### 8.2 达到满分的具体演进方案

- **Fail-Fast 原则**：移除主循环中吞掉子进程异常的 `check=False`；当检测到互斥配置（如 `OMEGA_COMPACT_HIDDEN_SLOTS=1` 与不兼容选项）时显式打印警告或报错。
- **统一监控仪表板指标**：修正上述 4 处指标统计口径，并新增关键吞吐与健康指标输出：`gpu_util_ratio`（采集/训练各自耗时占比）、`effective_batch_size`（CUDA 守护进程真实平均 batch size）、`wide_action_fallback_ratio`、`phase_adv_std`（分阶段优势原始/归一化方差）、`bt_anchor_elo`（跨代固定锚点 Elo 曲线）。
- **端到端冒烟集成测试**：在现有 92 项单元测试基础上，新增 1 个覆盖「`surrogate_cmamae` → `deck_pool_updater`」、「`train_exploiter`（含 `.matches.json` 解析）」、「`distill_snapshot_pool` 含多页+换牌决策」、「CUDA Graph `bsz=192`」的端到端集成测试，防止回归。

---

## 三、面向满分的分阶段落地路线图

按 **投入产出比（ROI）与依赖关系** 划分为三个冲刺阶段：

### Phase 1：P0 止血与正确性修复（预计 1–2 天，立即解锁隐藏棋力）
1. 修复 `omega_core.py`：`fixed_batch_forward` 支持到 256、`ActionSetBlock.null_mix` 梯度 + 空指针哨兵 `255`、Deep-AST 白板卡防护与显式标志持久化、`gpu_lock` 竞态。
2. 修复 `train_policy_ppo.py` / `train_omega.py` / `distill_snapshot_pool.py`：多页蒸馏路由、`replay-bc` 预加载切片、KL 刹车缩放 `base_lrs`、`GradScaler` 跳步守卫、修复 `warmup_privileged_critic` 样本内过拟合与 `snapshot_training_state` 显存翻倍。
3. 修复 `train_exploiter.py` & `run_v2_ppo_sprint.py`：训后评估、修正 `"learnerSeat"` & `winner==-2`、蒸馏门禁补传 `method=args.promotion_method`、修复 `OmegaOnPolicyTrajectory.cs:538` `!isResumed` 守卫。
4. 修复 `surrogate_cmamae.py` ↔ `deck_pool_updater.py` Schema 对齐与职业合法性/胜率替换校验。

### Phase 2：吞吐 3–5× 革命（预计 3–5 天，单位时间有效训练步数翻倍再翻倍）
1. **采集侧**：`OmegaOnPolicyTrajectory.cs` 改造为 64–128 局异步 `GameFiber` 协程池 + CUDA 守护进程多模型 LRU 槽（PFSP 对手全部上 GPU）+ 预分配 Pinned Ring Buffer + `OMG5` 紧凑协议（Value 省 50% 带宽 + GPU 原生支持宽动作 `K>64`）。
2. **训练侧**：缓存冻结 `anchor_model` 与周期性刷新 `ema.shadow` 的 AST 卡表、消除 `omega_core.py` 全部 `.any()` 同步点、切换融合 `F.scaled_dot_product_attention`、为 `OnlineColumnarView` 增加后台线程 Pinned 双缓冲预取、批处理换牌/抉择前缀。
3. **CPU 侧**：`NativeSimdInferencer` 升级 4×8 Tiled GEMM + 向量化 `Exp256` + 牌袋稀疏索引；清理 `OmegaEncoder.cs` 热路径 LINQ 与字符串分配。
4. **编排侧**：将冲刺训练/评估比调整为 75:25（轻量免仿真门禁每轮推进 + 每 3–4 轮一次跨代锚点 Bradley-Terry 评测）。

### Phase 3：算法上限与生态闭环突破（预计 5–7 天，冲刺 9.5–10 分）
1. **RL 算法升级**：落地逐子决策独立裁剪 PPO（修好换牌与抉择信任域）、PPG 辅助价值/信念多轮复用（样本效率 3–4×）、重分析 3 分类软 CE 价值目标、富信息特权 Critic（含暗手增幅/融合/在手回合）、稳定 `slot_capacity` 投影与渐进式去启发式特征清洗。
2. **搜索升级**：`OmegaHistoryPilot` 敌方反向 PUCT、平滑低访问 `qScale`、无偏换牌价值评估与 `PolicyOnly`/`EncodeStateOnly` 加速路径。
3. **联赛与构筑闭环**：上线有向贝叶斯平滑 PFSP + Active Exploiter 混合联赛、解锁 CMA-MAE 1-of/2-of 科技卡构筑投影，并串联 `run_coevolution_cycle.py` 实现「构筑演化 ↔ 对弈强化」自动正向飞轮。

---

## 四、复核与实施记录（2026-12-04）

### 1. 属实性复核
- 本文档定位的绝大多数 P0 逻辑 Bug 与工程/算法缺陷均**完全属实**，包括：`ActionSetBlock.null_mix.abs().tanh()` 在 0 点梯度为 0、`fixed_batch_forward` 128 上限与 `graph_buckets` 256 桶冲突崩溃、`distill_snapshot_pool.py` 绕过 `distill_multipage_decision` 导致多页崩溃与换牌失真、`train_omega.py` 预加载路径截断活跃样本及 `T_max`/`next_batch` 步长错配、`train_exploiter.py` 训前评估与读错 `learnerSeat`/`draw=-2`、`run_v2_ppo_sprint.py` 蒸馏晋升漏传 `method`、`surrogate_cmamae.py` 与 `deck_pool_updater.py` Schema 不兼容、`OmegaOnPolicyTrajectory.cs` 缺 `!isResumed` 守卫、`OmegaHistoryPilot.cs` 漏哈希场上护符倒数、`GumbelSearchPilot.cs` 无效配对世界泄露预算、`snapshot_training_state` GPU 端 `deepcopy` 显存翻倍、`ModelEma.update()` 无效读写常量 buffer 等。

### 2. 已落地修复与升级
- **架构与推理（`omega_core.py`）**：
  - `fixed_batch_forward` 上限放宽至 256 对齐 `graph_buckets`；`gpu_lock` 保护多卡 `captured_items` 并聚合全卡 Graph 统计；
  - `ActionSetBlock.pointers` 与 RNET 导出改用 `null_mix.tanh().clamp(0.0, 1.0)`（保留 0 点热启动恒等且梯度非零）；
  - Deep-AST `use_meta_root=False` 分支补齐 `all_padded` 白板卡防护；新增 `ast_enc.ast_flags_buf` 显式持久化 `astTreeBias`/`astMetaRoot`/`astRelPos` 并在 `use_checkpoint_semantics()` 优先恢复；
  - `project_slot_capacity` 对非零 `eff_caps` 施加下界保护避免 `-1/eff_caps` 梯度爆炸。
- **训练算法与数据管线（`distill_snapshot_pool.py` / `train_omega.py` / `omega_optim.py` / `train_policy_ppo.py` / `training_columns.py`）**：
  - `distill_snapshot_pool.py` 恢复走 `distill_multipage_decision(..., sync_metrics=False)` 修复多页/换牌前缀蒸馏并按决策数加权计算 `avg_loss`；
  - `train_omega.py` 移除预加载/预取 `[:-len(bc_indices)]` 截断、按 `active_stride` 统一计算 `total_steps` 与断点 `next_batch`、KL 刹车同步缩放 `base_lrs` 与 `eta_min`、`GradScaler` 跳步时不推进 EMA/Scheduler；
  - `omega_optim.py` `ModelEma.update()` 仅更新 `named_parameters()` 跳过常量 buffer；
  - `train_policy_ppo.py`：`snapshot_training_state` 递归移至 CPU 消除双倍显存、`pre_update_snapshot` 移至 `warmup_privileged_critic` 之前、`compute_ema_td_lambda_wdl` 过滤非在线离线步（保留多页续页）并透传 `intraTurnLambda`、修正 `search_kl`/`search_value_mse` 分母为实际重分析批次数、修正分阶段梯度按 `1/joint_steps` 缩放、熵控制器改用未加权原始分布熵；
  - `training_columns.py` 改用 `np.unique(..., return_counts=True)` 替代 $O(N \times L)$ 循环。
- **联赛、评估与构筑闭环（`train_exploiter.py` / `run_v2_ppo_sprint.py` / `pfsp_league.py` / `bradley_terry.py` / `surrogate_cmamae.py` / `deck_pool_updater.py` / `run_coevolution_cycle.py`）**：
  - `train_exploiter.py` 新增训后独立评估，修正 `score_matches_json` 读取 `learnerSeat` 与 `winner == -2`，对齐 SIMD `ratio_tol=1e-2`；
  - `run_v2_ppo_sprint.py` 蒸馏晋升补传 `method=args.promotion_method`、`paired_t` 收紧至 `low > margin`、`exploiter` 异常显式告警；`pfsp_league.py` 支持 `exclude_rnet` 预过滤自身；`bradley_terry.py` 修正 CLI 帮助并采用 Jeffreys 平滑 Bootstrap 防 0 宽 CI；
  - `surrogate_cmamae.py` 解锁连续张数投影（支持 1-of/2-of 科技单卡）并输出标准 `name`/`clan`/`cardCounts`；`deck_pool_updater.py` 补齐职业合法性与 `score > victim_score + replace_margin` 替换门禁；新增 `run_coevolution_cycle.py` 串联完整构筑-训练闭环。
- **C# 采集、搜索与编码（`OmegaOnPolicyTrajectory.cs` / `OmegaHistoryPilot.cs` / `GumbelSearchPilot.cs` / `OmegaEncoder.cs`）**：
  - `OmegaOnPolicyTrajectory.cs` 增补 `!isResumed` 守卫彻底消除残局套残局漂移；
  - `OmegaHistoryPilot.cs` `ComputePublicStateHash` 补齐场上护符 `countdown` 哈希；
  - `GumbelSearchPilot.cs` 修复无效配对世界波次预算泄露；
  - `OmegaEncoder.cs` 修正历史时间衰减分母固定除以 `4f`。
- **最新验证**：Python 全量单元测试（含 242 端到端集成测试）**94 项全部通过**（92 通过，2 项 Linux GPU 时间片跳过）；C# `DeckSearch` Release 编译 0 错误，`--omega-contract-test` 全部通过。
