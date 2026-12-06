# Reshadow-Omega 强化学习系统独立代码审阅与满分优化方案

> **审阅范围**：直接基于当前仓库源码（`tools/reshadow_omega/` 与 `tools/decksearch/Omega/`），未参考历史审阅文档。  
> **审阅原则**：只聚焦**架构与代码逻辑**——即**如何让训练效果更强、训练/采集/搜索速率更快、修复拖累训练的真实 BUG**；不引入模型档案、历史追踪、额外校验门禁等训练成功后才需要的治理项；强调**做减法与取舍**，拒绝无节制堆叠导致项目臃肿。

---

## 一、多维度评分总览

| 审阅维度 | 当前评分 | 核心优势 | 扣分主因（拖累训练效果或效率的瓶颈） |
|---|---:|---|---|
| **1. 神经网络架构与状态/动作表征** | **7.6 / 10** | AST 树偏置编码 + AdaLN/SwiGLU/QK-Norm + 解耦动态 K `ActionSetBlock` + 非对称特权 Critic 思路先进 | 实体关系偏置规则失真且阻断 FlashAttention；PendingChoice 覆盖 Token 0 槽位；敌方随从攻击就绪与多攻/免疫编码失真；全 64 槽算暗手信念浪费 7× 算力 |
| **2. 在线 RL 算法与优化动力学** | **6.8 / 10** | SPO/Dual-Clip PPO + R-NaD EMA 磁体 + 独立特权 Critic + Muon/AdamW 混合优化框架完整 | 特权 Critic 退回保护恒失效（字典键错）；`priv_nodecay` 漏裁剪/漏 LR 缩放；原子回滚丢弃衰减后的 `kl_lr_scale`；阶段优势归一化形同虚设；离线/无效行泄漏进信念与蒸馏损失 |
| **3. 非完全信息信念推断与粒子过滤** | **6.2 / 10** | 8 原型低秩构筑混合 + 三轮容量投影 + 槽位风险注入设计贴合卡牌博弈 | 粒子过滤容量 32 在 T0/T1 立即坍缩且无重采样恢复；内循环 `JsonSerializer.Serialize` 拖垮性能；C#/Python 容量投影存在 `1e-3` 分叉；`slot_capacity` 下低后验真卡产生无梯度 46.05 尖峰 |
| **4. 树搜索与残局重分析** | **5.8 / 10** | Gumbel Sequential Halving + 双向 PUCT + 公共随机数概念正确 | `OmegaHistoryPilot` 丢弃了 Sequential Halving 胜者；敌方公开哈希碰撞撕裂信息集树并中止模拟；`CVisit=50, CScale=0.50` 导致 Completed-Q 过锐化；`GumbelSearchPilot` 非抉择根动作每次双倍克隆且模拟内全 `batch=1`；重分析全局锁串行化复盘 |
| **5. 自博弈采集、课程调度与 PFSP 联赛** | **7.0 / 10** | 64–128 并发纯异步采集 + 焦灼残局池 + PFSP 多对手混排闭环清晰 | 辅助标签 `wonThisTurn`/换牌血差存在标注错误；对手侧非镜像仍请求 `Full` 输出；冲刺每轮冷启动多个进程与 CUDA Graph；Stage 5 自博弈默认 10 模拟且被 1400 局旧教师数据严重稀释 |
| **6. 跨语言推理、GPU/CPU 吞吐与数据管线** | **6.4 / 10** | 共享内存 IPC + CUDA Graphs + 纯 C# AVX2 SIMD + 列式 mmap 缓存底座扎实 | 宽动作 SHM 缓冲区可越界崩溃；250µs 自旋空等 + 单卡双管线锁竞争；采集禁用 TF32/BF16；训练每批 2 次 GPU→CPU 同步；C# SIMD 策略头逐动作 `LinearSpan` + 标量 `Silu`；列缓存/加载多重拷贝 |
| **综合评分（加权）** | **6.6 / 10** | **研究范式领先，已具备强卡牌 RL 系统雏形** | **存在若干高隐蔽度逻辑 BUG 与严重吞吐瓶颈，修完并做减法后可实现 2–4× 提速与显著棋力跃升** |

---

## 二、分维度深度诊断与满分方案

---

### 维度一：神经网络架构与状态/动作表征（7.6 / 10 → 10 / 10）

#### 已定位的 BUG 与架构缺陷
1. **场面实体关系偏置存在规则错误，且迫使 SDPA 放弃 FlashAttention**（`omega_core.py:363-364, 766-790, 980-981` & `OmegaInference.cs:1239`）
   - **规则 BUG**：
     - `survives`（`omega_core.py:784`、`OmegaInference.cs:1239`）仅检查 `hp > damage || source_protected`，**完全忽略敌方必杀（`bane`）**，把撞必杀随从误标为存活；
     - `source_protected`（`omega_core.py:781`）将 `super_evo` 无条件视作双方随从的免伤保护，但影之诗 WB 中**超进化仅在己方回合免伤**，敌方超进化随从在己方回合交战时并不免伤。
   - **吞吐瓶颈**：向 `F.scaled_dot_product_attention` 传入 `[B, H, 64, 64]` 浮点 `attn_mask`（`relation_bias`）会在 Ada/Ampere 显卡上禁用 FlashAttention-2，回退到慢速路径，且每步都要在 GPU 上做多次 `[B, 64, 64]` 广播与查表。
2. **暗手信念在训练期对全部 64 个 Token 密集计算，浪费 ~7× 算力**（`omega_core.py:920-960`）
   - 推理期有 `compact_slots`（只压缩真实暗手位置），但训练期 `hidden_positions is None`，导致 `bel_slot_feat`、`raw_dots = slot_q @ ast_only_emb.T`、`softmax`、3 轮 `project_slot_capacity`、`slot_probs @ full_emb`、`xlogy` 熵与 `bel_slot_risk` 全部在 `[B, 64, C]` 上运算，而对手手牌上限仅 9 张（~86% 计算被后续 `torch.where(opp_hid_mask, ...)` 丢弃）。
3. **AST 编码器在每个微批次重复跑 3 层全卡池 Transformer**（`omega_core.py:221-288`）
   - `SymbolicAstEncoder.compute_card_tables` 在每个 batch 对全卡池（`C × max_ast_len`）跑 1 层自定义树注意力 + 2 层带 3D 浮点 `mask`（禁用 FastPath）的 `nn.TransformerEncoder`。在 `train_policy_ppo.py`（`ast_consistency_coef > 0` 时，`:1364`）与 `train_omega.py`（`cf_train`，`:303, 732`）中甚至单步内重复计算 2 次。
4. **`OmegaEncoder.cs` 状态/动作特征失真与槽位冲突**
   - **Token 0 槽位冲突**（`OmegaEncoder.cs:728-730` vs `:1231-1235`）：`EncodePendingChoice` 直接覆写了 `feats[26]`（原本是己方进化次数）和 `feats[39]`（原本是敌方本局破坏数），并复用 `feats[38]`（原本是明牌斩杀比），而 `feat_proj`、`bel_ctx_proj`、`cond_proj` 在三阶段共享权重，导致语义污染。
   - **敌方随从攻击就绪信号永远落后一回合**（`OmegaEncoder.cs:1622-1639`）：在己方回合对敌方随从调用 `Combat.CanAttack`，但敌方上回合刚进场的随从仍满足 `EnteredTurn == foeTurn`（召唤失调），上回合攻击过的随从 `AttacksThisTurn` 尚未重置，导致 `feats[o+52]` 对「下回合能打人的敌方随从」错误输出 `0`。
   - **斩杀与交战预计算遗漏关键机制**（`OmegaEncoder.cs:254-271, 389-390, 408, 649-663, 732, 1226-1229`）：己方斩杀与 `EncodePendingChoice.foeBoardAtk` 忽略 `max_attacks_per_turn`（多攻）；攻击特征忽略 `cannot_be_destroyed`（误判必杀/伤害可击杀不可破坏随从）；`remFoeAtk` 减伤害未考虑血量代攻/多攻；缺少 `cannot_attack_leaders` / `cannot_attack_followers` / `maneuver` 编码。
   - **敌方手牌区缺阵营符号与明牌属性**（`OmegaEncoder.cs:1357-1381`）：zone 5 实体 `feats[o+1]` 为 `0` 而非 `-1`；已被公开的敌方手牌仅填了 `cardIndices`，动态费用/攻防/增幅/融合次数全为 `0`。

#### 满分改造方案（10 / 10）
1. **修复实体关系偏置并向量化（或做性价比取舍）**
   - 修正 `survives`：加入 `& (~bane[:, None, :] | (damage[:, None, :] <= 0))`；修正 `super_evo` 保护仅作用于 `owner == +1`（当前行动方，即己方回合的己方随从）。同步修正 C# `OmegaInference.cs:1239`。
   - 若实测 `entity_relation` 消融增益 `< 0.5%` 胜率，**直接移除浮点 `attn_mask` 改为将「可击杀/必杀/保护」作为轻量边特征并入攻击动作特征**，即可在主干全面恢复 FlashAttention-2，直接换回 ~20–30% 前向/反向加速。
2. **训练期统一启用稀疏暗手压缩（Compact Hidden Slots）**
   - 在 `encode_state` 中，当 `hidden_positions is None` 时，直接按 `opp_hid_mask` 压缩出 `[B, max_opp_hand]`（上限 `9` 或批内最大值）个有效槽位，仅在这 ≤9 个槽位上运行 `bel_slot_feat` → `raw_dots` → `project_slot_capacity` → `bel_slot_risk`，再用 `scatter_add_` 写回 `x`。训练显存与信念前向耗时立降 **~7×**，且与推理期 `compact_slots` 路径统一，减少双路径维护负担。
3. **AST 编码器按「批内活跃卡子集」计算（或 PPO 期冻结/低频更新 AST）**
   - **方案 A（通用）**：在 `compute_card_tables` 中提取当前 batch 实际出现的卡集合 `active_cards`（通常仅 40–80 张），只对活跃卡跑 AST 编码，其余卡用 `no_grad` 缓存表；或者在 `train_policy_ppo.py` 中复用 `shared_tables`（修复 `:1364` 与 `train_omega.py:303` 的重复计算）。
   - **方案 B（PPO 专享提速，强烈推荐）**：PPO 阶段每轮仅 256 局、2 epoch，微调 AST 编码器收益极小却占 ~25–35% 反向耗时；在 PPO 阶段默认**每 epoch 初预计算并冻结 `ast_only_emb`**（仅保留 `id_residual` 与主干/头更新，或每 4 步解冻一次），零精度损失即可提速 **1.3–1.5×**。
4. **修复 `OmegaEncoder.cs` 状态语义（不扩维）**
   - PendingChoice 的 `(Kind, MinSelect, MaxSelect)` 改为写入 `[CHOICE_CAND]` 槽位或 `actFeats` 空闲位，**不再覆写 Token 0 的 `feats[26]` / `feats[39]`**；
   - 敌方随从 `feats[o+52]` 改为预测「敌方下一回合开始时是否可攻击」（即 `!cannot_attack && !frozen_next_turn`），不再调用当前回合的 `Combat.CanAttack`；
   - 统一提取一个 `EstimateFollowerAttackDamage(BattleState, RuntimeEntity)` 辅助函数供 `foeBoardAtk`、`faceAttackDamages`、`remFoeAtk`、`EncodePendingChoice` 共用，一并补齐 `cannot_be_destroyed` 与 `cannot_attack_leaders` 判定；
   - 敌方手牌 token 设置 `feats[off+1] = -1f`，对已知敌方手牌复用 `WriteVisibleEntityToken` 的费用/攻防/增幅字段（保留战争迷雾边界）。

---

### 维度二：在线 RL 算法与优化动力学（6.8 / 10 → 10 / 10）

#### 已定位的 BUG 与算法缺陷
1. **特权 Critic 解释方差安全回退逻辑彻底失效（死代码 BUG）**（`train_policy_ppo.py:1945-1950`）
   - `summarize_advantage()` 返回 `{"all": {"explainedVariance": ...}, 0: {...}}`，但 `:1946-1947` 调用 `.get("explainedVariance")` 恒得 `None`。
   - 后果：特权 Critic 在冷启动或分布偏移后表现弱于公开 Critic 时**永不触发回退**，同时白跑两次全量 Python 循环 GAE。
2. **特权 Critic 的 `priv_nodecay` 参数组漏出梯度裁剪、NaN 检查与 LR 调度**（`omega_optim.py:208-209` & `train_policy_ppo.py:1143, 1467-1471`）
   - `HybridMuonAdamW.privileged` 有两个 `param_groups`（`[0]=priv_decay`, `[1]=priv_nodecay`），但 `set_lr_scale` 只改 `[0]`，`private_params` 只取 `[0]`。
   - 后果：偏置与归一化参数在 LR 衰减/刹车时维持全额初始 LR，且在 BF16/FP16 下遇到 NaN/Inf 梯度时绕过 `isfinite` 守卫直接污染权重。
3. **原子回滚后 `kl_lr_scale` 折半被冲刺脚本静默丢弃**（`train_policy_ppo.py:2070-2071` vs `run_v2_ppo_sprint.py:420-421`）
   - `train_policy_ppo.py` 回滚后将 `kl_lr_scale * 0.5` 写入 `candidate_trainer_state`，但 `run_v2_ppo_sprint.py:421` 执行 `candidate_trainer_state = accepted_trainer_state` 将其覆盖。下一轮继续用未衰减的高 LR 训练，极易陷入连续回滚死循环。
4. **分阶段优势归一化形同虚设，多选步重要度比率有偏**（`train_policy_ppo.py:746-753, 1283`）
   - `:750` 要求每阶段桶 `>= 512` 样本（256 局去掉 12.5% 验证集后，换牌仅 ~224 条、抉择常不足 512 条），且 `.clamp_min(1.0)` 是单边截断，无法拉升低方差阶段的梯度信噪比。
   - `:1283` 对 $k$ 步联合决策（换牌/多选）用 `step_log_ratio = (new_logp - old_logp) / joint_steps`，这把策略梯度相对主阶段动作缩小了 $1/k$ 倍，且几何平均比率不是无偏重要度采样。
5. **离线行与无效行泄漏进信念损失、可学习度权重与快照蒸馏**
   - `train_policy_ppo.py:1100-1104, 1268, 1345-1352`：`bel_loss`/`count_loss`/`slot_loss` 未按 `outcome_valid` 过滤；`learnability_weights` 在包含非在线行的全 batch 上求均值归一化；`total_planned_steps`（`:1988`）按包含续页的 `len(adv)` 而非 `len(train_indices)` 估算，导致余弦退火未退到底。
   - `distill_snapshot_pool.py:310-313`：蒸馏未过滤 `outcome_valid == 0` 的截断/异常局，将无效状态蒸馏进终模。
   - `train_policy_ppo.py:1355`：`id_residual` L2 正则仍对全卡池求均值，而非仅对当前批活跃卡施加，持续侵蚀低频卡的 ID 残差。
   - `train_omega.py:819`：零样本清零遗漏了 V4 的 `bel_prototypes.weight[zero_shot_mask]`。

#### 满分改造方案（10 / 10）
1. **立即修复全部 P0 训练 BUG（低改动、零膨胀）**
   - `train_policy_ppo.py:1946-1947` 改为 `summarize_advantage(...).get("all", {}).get("explainedVariance")`，并复用已计算的 `adv` 避免重复跑 GAE；
   - `omega_optim.py:208-209` 改为 `for g in self.privileged.param_groups: g["lr"] = base_adam * scale`；`train_policy_ppo.py:1143` 改为遍历 `optimizer.privileged.param_groups` 全部参数；同时 `AdamW` 在 CUDA 上开启 `fused=True`；
   - `run_v2_ppo_sprint.py:420-421`：回滚时保留 `candidate_trainer_state`（其内部模型/EMA/优化器已被 `train_policy_ppo.py` 原子恢复，仅 `kl_lr_scale` 折半保留），绝不覆盖回 `accepted_trainer_state`；
   - 统一用 `online_f` / `valid_out` 掩码过滤 `learnability_weights` 的分母、`bel_loss`、`slot_loss`、`count_loss` 与 `distill_snapshot_pool.py` 样本集；`total_planned_steps` 改为按 `len(train_indices)` 计算；`id_reg_loss` 仅对批内出现的活跃 `card_indices` 求 L2；`train_omega.py:819` 补清 `bel_prototypes.weight[zero_shot_mask]`。
2. **改进分阶段优势归一化与联合决策 PPO/SPO 目标**
   - 将 `per_phase` 桶阈值从 `512` 降至 `64`，并对每个阶段做**保均值双向温和缩放**（例如将阶段 `std` 裁剪至 `[0.5, 1.5]` 再归一，既防止小样本方差爆炸，又恢复换牌/抉择步的有效策略梯度幅值）。
   - 对于 $k$ 步联合决策（换牌/多选），保持 `step_log_ratio = (new_logp - old_logp) / joint_steps` 用于稳定 Trust-Region 裁剪与 KL 统计，但将 `ppo_loss` 中该样本的策略权重乘以 `sqrt(k)`（或按子步展开为独立 PPO 步共享同一 `adv`），避免 4 步换牌梯度被压缩 4 倍。
3. **特权 Critic 采用 Value-Head Pre-Warmup（1 Epoch 冻结主干热身，无样本内泄露）**
   - 当前代码中 `criticWarmup` 是死代码存根（`train_policy_ppo.py:2140`）。在 PPO 刚从课程检查点切换过来（或新架构初期）时，若 `priv_ev < pub_ev`，先用**上一轮**数据或训练集的 `priv_loss` 单独更新 `optimizer.privileged`（冻结主干）直到 `priv_ev > pub_ev`，而非直接拿欠拟合的特权 Critic 算高方差 GAE。
4. **移除 `train_policy_ppo.py` 与 `train_omega.py` 的逐批 GPU→CPU 同步**
   - `terminal_head_losses`（`train_omega.py:155-158`）：用无分支 `torch.where` 替代 `bool(is_loss.any())` / `bool(is_win.any())`；
   - BF16 模式下禁用 `GradScaler`，将 `isfinite` 检查改为**仅在 FP16 或每 16 步抽检**（BF16 指数位与 FP32 一致，配合 `clip_grad_norm_(1.0)` 几乎不溢出）；
   - `approx_kl` 制动改为每 4 步同步检查一次（或仅在 `batches % 4 == 0` 读一次标量），消除 PPO 每批 2 次 CUDA 流水线停顿。

---

### 维度三：非完全信息信念推断与粒子过滤（6.2 / 10 → 10 / 10）

#### 已定位的 BUG 与瓶颈
1. **粒子过滤器在 T0/T1 立即支持集坍缩，引发高频全历史重放**（`OmegaParticleFilter.cs:13, 36-63`, `OpponentRosterBelief.cs:213-232, 259-283`, `GumbelSearchPilot.cs:340`）
   - 默认 `capacity = 32`；单次 `Draw` 事件展开 `|rosters| × |distinct_cards|`（约 `12 × 15 = 180` 粒子）瞬间突破 32，触发无恢复重采样（`Resample` 按 `Key` 合并、无抖动/补充），永久丢弃 >80% 合法假设。
   - 增量 `Update` 缺少 `ConditionParticles` 中的 `revealedSlots` 回溯信息，一旦对手打出被提前淘汰的假设卡，`merged.Length == 0`，被迫触发最高 16× 容量的全历史重放或直接回退 `history-outside-particle-support`。
2. **粒子过滤内循环调用 `JsonSerializer.Serialize` 做去重 Key**（`OmegaRosterWorld.cs:16-18`, `OmegaParticleFilter.cs:30`）
   - 每次粒子扩展都把整套 40 张牌库 + 手牌 + 已离场字典序列化为 JSON 字符串作为哈希键，造成巨大的 GC 压力与 CPU 浪费。
3. **变身/变形卡破坏 `ComputeExpectedRemainingDeckPosterior`**（`OpponentRosterBelief.cs:123-128, 155`）
   - `AddReveal` 读取 `e.Def.CardId` 而非 `(e.OriginalDef ?? e.Def).CardId`。一旦敌方牌库起源的卡在场上/手牌被变形，`cards.GetValueOrDefault(id) < exposed` 使全部候选牌表判定为不兼容，函数整局返回 `null`。
4. **C#/Python 槽位容量投影分叉 & 训练期低后验真卡产生 46.05 无梯度损失尖峰**
   - **跨语言分叉**（`omega_core.py:671-674` vs `OmegaInference.cs:1178-1204`）：Python 在第 0 轮对非零容量做了 `clamp_min(1e-3)`，C# `RedistributeSlotCapacity` 未做此下界截断，导致低概率候选卡在 CPU SIMD 与 CUDA 之间输出分叉；且 Python 第 1/2 轮硬阈值 `caps > 1e-7` 不可微、除以 `clamp_min(1e-20)` 存在梯度爆炸隐患。
   - **损失尖峰**（`omega_core.py:641-642, 936`）：`slot_capacity` 开启时，`belief_slot_loss` 对 `slot_probs.clamp_min(1e-20).log()` 取负对数。若真卡的 `deck_posterior ≈ 0`，损失瞬间飙升至 `46.05` 且梯度被 `clamp_min` 截断为 `0`。
   - **检索卡低估**（`OmegaEncoder.cs:1490-1505`）：`sv.Origin != HandSlotOrigin.GeneratedOrTutor` 把「衍生卡」与「牌库检索卡」混为一谈，导致对手公开检索的牌库卡未计入 `obsOppBag`。

#### 满分改造方案（10 / 10）
1. **用「精确牌表权重 + 轻量槽位条件化」替代脆弱的 32 粒子全展开过滤（大幅减负且提质）**
   - 观察核心事实：对手的候选牌表集合 `Rosters` 数量有限（每个职业仅十余套到几十套）。与其在 `Deck × Hand` 组合空间里暴力展开 180+ 粒子再因 `capacity=32` 惨烈坍缩，不如采用 **Rao-Blackwellized 分层信念**：
     - 外层精确维护每个候选牌表 $r$ 的对数后验权重 $\log w_r$（每次公开出牌/揭示按超几何似然 $O(1)$ 更新，永不坍缩）；
     - 内层在采样决定化世界时，先按 $w_r$ 抽取牌表 $r$，再按神经网络 `slot_probs` 与公开槽位约束（`KeptInMulligan` / `TurnsHeld` / `Spellboost`）无放回采样暗手分配。
   - **收益**：彻底删除 `JsonSerializer.Serialize` Key 分配与 16× 全历史重放，CPU 耗时降低 **10× 以上**，且彻底根除 `history-outside-particle-support` 崩溃。
2. **修复变形卡与检索卡统计**
   - `OpponentRosterBelief.cs:123` 统一使用 `(e.OriginalDef ?? e.Def).CardId`；
   - `HandSlotOrigin` 将 `GeneratedOrTutor` 拆分为 `Generated`（非牌库起源）与 `Tutored`（牌库起源），使公开检索卡正确计入 `obsOppBag`。
3. **稳定 `project_slot_capacity` 并严格对齐 C#/Python**
   - 用单调可微的 **Sinkhorn-Knopp（2–3 轮 Log-Domain 迭代）** 或统一带 `eps = 1e-4` 软保底的容量投影替代当前的硬阈值分段截断，并在 C# `RedistributeSlotCapacity` 中逐算子对齐同一 `eps`。
   - `belief_slot_loss` 改为在 `slot_probs` 上做平滑混合 `p_smooth = (1 - 1e-3) * slot_probs + 1e-3 * uniform_candidates` 后再取 `-log`，彻底消除 `46.05` 零梯度尖峰，保持真卡始终有正向拉升梯度。

---

### 维度四：树搜索与残局重分析（5.8 / 10 → 10 / 10）

> **这是当前系统拖累训练上限最严重的短板维度**——搜索质量直接决定 Stage 5 自博弈与 `--reanalyze-every` 搜索蒸馏的目标质量。

#### 已定位的 BUG 与缺陷
1. **`OmegaHistoryPilot` 丢弃了 Gumbel Sequential Halving 的胜者**（`OmegaHistoryPilot.cs:317-335, 593-601, 607, 631-632`）
   - 搜索耗尽全部预算把 `activeCandidates` 逐轮淘汰到最终胜者，但在选动作时**完全没读取 `activeCandidates`**，而是用全体合法动作的 `BuildGumbelCompletedQDistribution` 重新取 argmax/采样。
   - 后果：未访问动作（用 `vMix` 填充）可能击败实测 `Q < vMix` 的已访问动作，违背 Gumbel MuZero 策略改进定理；采样模式下还叠加了双重随机噪声。
2. **敌方节点公开哈希碰撞撕裂双向 PUCT 树，大量模拟中途夭折**（`OmegaHistoryPilot.cs:393-399, 444-456, 1066-1095`）
   - 敌方节点按忽略手牌的 `ComputePublicOpponentNodeHash` 合并，但节点内 `ActionKeys` 却绑定了 **World 0 决定化敌方手牌的 `PlayCard` 动作**。
   - 后续模拟抽取不同敌方手牌时，PUCT 选中了 World `k` 手里根本没有的卡，导致 `MatchActionByKeyExact` 返回 `-1`、`LastActionMatchFailures++` 并直接中止整条模拟！不仅浪费大量算力，还系统性偏置敌方节点少出牌、多空过。
   - 且 `ComputePublicOpponentNodeHash` 漏掉了 `ep/sep/combo/shadow/rally/earth_sigil/CrestArea/ExArea` 及所有随从关键词，导致截然不同的局面发生哈希碰撞。
3. **只剩 `EndTurn` 时提前截断，直接跳过敌方反击模拟**（`OmegaHistoryPilot.cs:420-436`）
   - 当己方出完牌只剩唯一合法动作 `EndTurn`（`nextActs.Count == 1`）时，`willExpand` 为 `false`，搜索直接退出循环评估当前静态盘面，**既不执行 `EndTurn` 也不触发 `CompleteEnemyTailsAsync`**。任何花光 PP 的出牌路线都对对手下回合的反杀/清场完全致盲！
4. **Completed-Q 温度系数严重过锐化，扭曲策略蒸馏目标**（`OmegaHistoryPilot.cs:40-42, 579-580` & `GumbelSearchPilot.cs:252-256, 978-1000`）
   - 两处均写死 `CVisit = 50.0, CScale = 0.50` 且 `Q ∈ [0, 1]`，导致 `qScale = (50 + maxN) * 0.50 >= 25.5`（16 次访问时高达 `33.0`）。
   - 在低模拟数（10–64 次）和非完全信息高方差下，1–2 次访问带来的 `ΔQ = 0.10` 随机波动就会把 logit 拉偏 `+2.6..3.3`，彻底压倒网络先验和 Gumbel 噪声，使蒸馏目标坍缩为高噪声的近似 one-hot。
5. **`GumbelSearchPilot` 每次非抉择根动作双倍克隆 + 模拟内全 `batch=1` 串行推理**（`GumbelSearchPilot.cs:1130-1137, 1283` 及多处 `EvaluateAsync`）
   - `existingEvalRounds` 对不触发 `PendingChoice` 的 80%+ 根动作永远停留在 `0 < 3`，导致**每一次 rollout** 都先 `CloneFastExact` + `Execute` 探测一次，发现无抉择后丢弃克隆体，再在 `simRunner` 上重跑一遍——白白翻倍根动作仿真开销！
   - 模拟过程中的中间步、敌方步、10pp 桥接步与抉择分支评估全部是 `batch=1` 串行 `EvaluateAsync`（甚至在 `TryFindExactEngineTerminalWin` 中存在 `.GetAwaiter().GetResult()` 阻塞线程池）。
   - Sequential Halving 在 `remainingBudget < activeCandidates.Count`（`GumbelSearchPilot.cs:910, 974`）时会跳过末轮或令 `hasSearchEvidence = false` 整步作废。
6. **残局重分析全局锁串行化全对局复盘**（`OmegaSearchReanalysis.cs:38, 46-49`）
   - 64 个并发 worker 共享一个 `CardPoolRuntime`，所有 `OmegaClosePrefixes.Restore`（重放 5–9 回合）全部挤在 `lock (poolLock)` 里单线程排队。

#### 满分改造方案（10 / 10）
1. **将两套搜索驾驶员合并/主推修复后的 `OmegaHistoryPilot`（消除维护双份搜索的臃肿）**
   - Stage 5 自博弈与 `--omega-reanalyze` 统一使用修复后的 `OmegaHistoryPilot`，逐步淘汰 1-ply 且充满启发式补丁的 `GumbelSearchPilot`（仅保留其精确斩杀验证器与克隆辅助方法）。
2. **修复 `OmegaHistoryPilot` 四大核心算法 BUG**
   - **严格 Gumbel 根选择**：动作选择严格在 `activeCandidates` 内取 `argmax(gumbelNoise[a] + rawLogit[a] + sigma(Q[a]))`；策略训练目标继续由全集 Completed-Q 构造（用于蒸馏），两者解耦，消除双重采样噪声。
   - **真 IS-MCTS（SO-ISMCTS）敌方节点**：敌方树节点不再绑定 World 0 的固定 `ActionKeys` 数组，而是将统计量按**动态动作字典 `Dictionary<string, EdgeStats>`** 存储；每次模拟到达敌方节点时，只对当前决定化世界 `simActs` 中**实际合法的动作子集**计算 PUCT 并更新其 `AvailabilityCount`（标准 SO-ISMCTS），彻底根除 `MatchActionByKeyExact` 失败与偏置！同时补全 `ComputePublicOpponentNodeHash` 的资源计数器与随从关键词。
   - **强制 `EndTurn` 穿透**：当 `nextActs.Count == 1`（唯一动作 `EndTurn`）且未到 `atHorizon` 时，直接自动执行该 `EndTurn` 并继续循环进入敌方回合（或触发 `CompleteEnemyTailsAsync`），绝不在己方回合末盲目截断。
   - **校准 Completed-Q 缩放系数**：将 `CVisit = 50, CScale = 0.50` 下调为适合 `Q ∈ [0, 1]` 与低模拟数的 `CVisit = 16, CScale = 0.12`（即 `qScale ≈ 2.0–4.0`，与 `Gumbel(0,1)` 标准差 `1.28` 和 logit 尺度匹配），并按批内访问次数做 `Q` 标准化（`(Q - minQ) / max(0.05, maxQ - minQ)` 或固定合理尺度），防止噪声坍缩。
3. **跨 Wave / 跨局全批处理搜索推理**
   - 将 `OmegaHistoryPilot` 中的 `SettleChoicesGreedyAsync` 从 `for (w)` 同步等待改为**收集整波待抉择状态统一 `EvaluateBatchAsync`**；取消 `_leafBatchSize <= 16` 的硬上限（允许 32–64），并让重分析并发的 48–64 棵树共享同一个 `ManagedCudaInferencer` 批量合批。
   - 修复 `OmegaSearchReanalysis.cs:38`：为每个 worker 分配独立 `CardPoolRuntime`（与 `OmegaTrainingPipeline.cs:639` 一致），彻底移除 `lock (poolLock)`。
   - 若短期仍保留 `GumbelSearchPilot`，立即在 `:1130` 为「已确认无 `PendingChoice` 的根动作」加布尔标记跳过二次探测克隆，立省 50% 根仿真开销。

---

### 维度五：自博弈采集、课程调度与 PFSP 联赛（7.0 / 10 → 10 / 10）

#### 已定位的 BUG 与低效点
1. **KataGo 辅助标签存在系统性标注错误**（`OmegaOnPolicyTrajectory.cs:660-679`）
   - **`wonThisTurn` 假阳性**（`:674`）：`TurnNumber` 是大回合数（仅在先手回合递增）。若先手在第 `T` 回合结束回合，后手在自己的第 `T` 回合因抽穿/自伤死亡，`st.TurnNumber >= finalTurn` 会把先手整回合操作误标为 `wonThisTurn = 1`。
   - **换牌阶段血差标签无意义**（`:671-679`）：换牌记在 `Turn == 0`，匹配到的下个边界是 `Turn == 1`（双方均满血 20），产出恒为 `(0, 0)` 的垃圾标签却标了 `AuxValidMask = 0b1111`。
2. **PFSP 非镜像对手过度请求 `OmegaOutput.Full` + 多步换牌/抉择串行重算主干**（`OmegaHistoryPilot.cs:152-160, 188-201, 299`）
   - 对手席位不写轨迹、不用搜索，却每步请求 `OmegaOutput.Full`（白算并传输 WDL + 全卡池 `deck_posterior` + 暗手槽位）。
   - 多张换牌与多目标抉择每选一项都发一次完整 `EvaluateAsync`，重复计算整条信念网 + Transformer 主干。
3. **冲刺脚本（`run_v2_ppo_sprint.py`）每轮冷启动 3–4 个独立进程，开销巨大**
   - 每轮依次冷启动：`dotnet --omega-collect-onpolicy`（内部再冷启动 Python CUDA daemon + 加载最多 8 个模型 + 捕获 CUDA Graphs）→ `train_policy_ppo.py`（重导入 PyTorch + 重载模型）→ 可选 `--omega-reanalyze`（再起一次 CUDA daemon）→ 每 4 轮 `--omega-challenge-study`。在 Windows 上仅进程冷启动与 CUDA Graph 重捕每轮就白耗 30–60 秒。
   - 每轮 PPO 默认开启 `compareGaeBaselines: True`（跑 4–5 次 GAE）、导出未使用的 `ema_pt`/`ema_rnet`、并在更新前后共跑 3 次严格非 TF32 FP32 的全量 `verify_ppo_ratio_unity`！
4. **残局池预加载单线程串行 + 捕获不对称**（`OmegaOnPolicyTrajectory.cs:384-395, 423, 577`）
   - 启动时加载最多 2048 个跨轮残局前缀在单线程串行复盘，且每局重复调用 `DeckRuleResolver.ResolveAndValidate`（最多 4096 次）。
   - 非镜像 PFSP 局中，仅在 `mainSeat` 回合捕获残局（`:577`），导致敌方先手压迫的残局分布缺失。
5. **课程 Stage 5 算力浪费与数据稀释**（`OmegaTrainingPipeline.cs:298, 833-844, 2010-2062`）
   - `RunCleanStage5Refinement` 把 220 局自博弈混入 1400 局旧教师/DAgger 轨迹，严重稀释自博弈信号；
   - Gen 1 中 25% 的「历史锚点局」实际在打自己却丢弃了另一半步数；20% 局同步跑 CPU `BootstrapBeamTeacher` 阻塞 worker；静态步长分配（`g += workers`）造成长尾控制局拖慢整批。

#### 满分改造方案（10 / 10）
1. **修复辅助标签与残局池并行化**
   - `wonThisTurn` 判定同时核对 `st.Player == finalActivePlayer`（或直接记录终局时的 `(TurnNumber, ActivePlayer)` 精确对）；换牌阶段（`PhaseFlag == 1`）将血差两维 `AuxValidMask` 置 `0`；
   - `DeckRuleResolver.ResolveAndValidate` 在 `CollectRealSelfPlay` 入口对 `decks[]` 预计算缓存 1 次；`closePoolPath` 前缀复盘改为 `Parallel.ForEach`（每线程独立 `CardPoolRuntime`）；
   - 非镜像对手在 `simulations == 0` 时直接请求 `OmegaOutput.Policy`，省去 WDL/信念头计算与大体积后验回传。
2. **引入「常驻 CUDA 推理守护进程 + 权重热重载（RELOAD 命令）」**（最高性价比的冲刺提速）
   - 在 `omega_core.py` 的 CUDA daemon 增加一个极简 `RELD` 控制命令：收到新 checkpoint 路径后原地 `load_state_dict` + 重算 `ast_only/full_emb` 表，**无需销毁进程、无需重新捕获 CUDA Graphs**（图结构不变，仅权重指针内容原地 `copy_` 更新！）。
   - `run_v2_ppo_sprint.py` 整个冲刺只起 1 次常驻守护进程，采集、重分析复用同一端口，单轮省去 20–45 秒冷启动。
3. **精简 `run_v2_ppo_sprint.py` 与 `train_policy_ppo.py` 的默认运行时冗余**
   - `compareGaeBaselines` 默认改为 `False`（仅做消融实验时手动开启）；
   - `train_policy_ppo.py` 仅在需要导出 EMA 时才写 `ema_pt`/`ema_rnet`（冲刺推进使用的是 `rawPt`）；
   - `verify_ppo_ratio_unity` 在日常训练中改为**抽样校验（如 256 条随机步）**而非每轮全量跑 2–3 遍严格 FP32 前向，既保留防错能力又省下 ~30% PPO 耗时。
4. **修复课程 Stage 5 调度**
   - `OmegaTrainingPipeline.cs` 全部并发采集改用 `ConcurrentQueue` 动态抢占替代静态步长；
   - Stage 5 Gen 2+ 限制旧教师回放比例 `<= 10–15%`（通过 `--replay-bc-fraction` 显式控制），避免稀释高阶自博弈策略；Gen 1 历史对手与当前模型相同时改为双边均记录轨迹。

---

### 维度六：跨语言推理、GPU/CPU 吞吐与数据管线（6.4 / 10 → 10 / 10）

#### 已定位的 BUG 与吞吐瓶颈
1. **严重崩溃 BUG：宽动作批次可触发共享内存缓冲区越界**（`OmegaInference.cs:1583, 1723-1725`, `OmegaSharedPayload.cs:49`）
   - SHM 容量仅按 `max(4 * 4096_width, _maxBatch * 64_width)`（约 3.3 MB）分配，但准入控制 `_admission` 对所有请求一律按 64 宽度的内存预算放行。
   - 一旦一批凑齐 >6 条 `Width=4096` 请求，`view.WriteArray` 直接抛 `ArgumentException`，撕裂连接甚至触发 `_requireCuda` 采集崩溃。
2. **CUDA 采集吞吐被 4 重开销锁死**
   - **默认禁用 TF32/BF16**（`omega_core.py:1632-1633`）：纯在线采集用 FP32 + `matmul_precision="highest"` + `allow_tf32=False`，在 RTX 4060 等 Ada 显卡上比 TF32/BF16 慢 **2–3×**（PPO 重要度比率天然容忍 $10^{-3}$ 级精度差异，无需为 $10^{-6}$ 逐位回放牺牲 2× 采集速度）。
   - **必然触发 250µs 忙等自旋**（`OmegaInference.cs:1679-1695`）：默认 64 并发 < `_maxBatch=128`，导致 `list.Count < _maxBatch` 恒成立，每批固定空转 `Thread.Yield()` 250µs。
   - **单卡双管线竞争 + 混合批碎片化**（`OmegaInference.cs:1730-1737, 2005` & `omega_core.py:1956`）：单 GPU 上 2 条 dispatch 管线拆小了批次却争同一把 `w_lock`；`GroupBy(Output, Model, Width)` 把单批切碎成多个小请求，在 CUDA Graph 分桶（最小 16）下产生大量填充浪费；且 `omega_core.py:1956` 把 CPU `np.copyto` 与同步 `.cpu()` 锁死在 `w_lock` 内，输出还经过 `numpy -> tobytes -> b"".join -> mmap` 三重拷贝。
   - **C# 共享内存双重拷贝**（`OmegaSharedPayload.cs:49, 53`）：先打包到 `byte[] reqBuf` 再 `view.WriteArray`，回包先 `view.ReadArray` 到 `respBuf` 再解析到 `float[]`。
3. **纯 C# `NativeSimdInferencer` 热路径未充分向量化**（`OmegaInference.cs:1000-1019, 1073-1090, 1249-1333`）
   - 策略头中 5 个大矩阵乘法（`_actAttnWo`, `_actFfnGateW`, `_actFfnUpW`, `_actFfnDownW`, `_polHidW`）在循环中**逐动作调用 `LinearSpan`**，把 5 份权重矩阵重复从 L2/L3 流式读取 `actN` 遍；
   - `JointActs` 激活调用了 `actN * D` 次标量 `Silu(float)`（64 动作 = 12,288 次标量 `MathF.Exp`）而非向量 `SimdOps.SiluInPlace`；
   - `LinearSpan` 用普通 `Vector<float>` 乘加而非 `Fma.MultiplyAdd`；槽位信念循环遍历全 `NumCards` 而非仅遍历 `activeCandidates`。
4. **Python 数据加载与批处理存在多重拷贝与 BS=1 循环**
   - `train_policy_ppo.py:1214-1260` 与 `distill_snapshot_pool.py:366-384`：几乎每个 batch 都包含换牌/抉择/多页样本，进入 Python 循环逐条做 **BS=1** GPU 前向与反向（蒸馏侧 64 条特殊决策 × 5 教师 = 320 次 BS=1 推理 + 64 次 BS=1 反向！）。
   - `training_columns.py:334-342`（`DoubleBufferedBatches`）：先把列式 mmap 拼成行主序结构体数组，再逐列 `np.ascontiguousarray` 拆开，再拷进 pinned memory（3 次拷贝）；`load_columnar_splits`（`:218, 303-305`）每次启动把全部 `.otraj` 与 `.npy` 重算一遍全量 SHA-256；`OnlineColumnarView` 每批对 22 列做 22 次 `idx.cpu().numpy()` 转换。
   - `train_policy_ppo.py`（`compute_privileged_values`, `compute_ema_td_lambda_wdl`）与 `train_omega.py`（`eval_validation_losses`, `evaluate_belief_recall`, WDL 校准）全部缺少 `torch.amp.autocast`，白跑纯 FP32。

#### 满分改造方案（10 / 10）
1. **修复 SHM 越界并零拷贝化 IPC**
   - `OmegaInference.cs:1730` 在分发宽动作组时按 `capacity / itemBytes` 自动分片（chunking），彻底杜绝 `view.WriteArray` 越界崩溃；
   - `OmegaSharedPayload` 使用 `SafeMemoryMappedViewHandle.AcquirePointer` 直接将 `EncodedObservation` 打包进共享内存指针并直接反序列化输出，消除 C# 侧 2 次全批内存拷贝；Python 侧直接 `np.frombuffer(shared, ...)` 写入输出，消除 `tobytes` + `b"".join` 拷贝；
   - Python `handle_client` 将 `np.copyto`（CPU 打包）移出 `w_lock`（改为每连接独立小 pinned staging 或双缓冲），单 GPU 时 C# 仅用 1 条高合批管线并动态将 `_maxBatch` 上限对齐活跃并发数（如 `min(128, parWorkers)`），同时缩短自旋等待至 `50µs` 或在达到 `activeWorkers` 时立即发射。
2. **开启 TF32 / BF16 采集与全链路 AMP**
   - 采集守护进程默认启用 `TF32`（或 `--fp16` BF16 推理，将 PPO `ratioTol` 放宽至合理的 `2e-2`），单此一项在 RTX 4060 上即可带来 **1.8–2.5× 采集加速**；
   - 为 `compute_privileged_values`、`compute_ema_td_lambda_wdl`、`eval_validation_losses`、`evaluate_belief_recall` 统一加上 `torch.amp.autocast(bf16)`。
3. **补齐 C# `NativeSimdInferencer` 策略头批处理与 SIMD**
   - 将策略头 5 处逐动作 `LinearSpan` 全部替换为 `LinearTokens`（4-Token/8-Token 分块），`JointActs` 标量 `Silu` 替换为 `SimdOps.SiluInPlace`，`LinearSpan` 补齐 `Avx2/Fma` 路径，槽位信念仅迭代 `activeCandidates`；预计纯 C# SIMD 推理（尤其宽动作与评估局）再提速 **1.6–2.2×**。
4. **消除 Python 侧 BS=1 循环与数据拷贝**
   - **批处理化特殊决策**：在 `train_policy_ppo.py` 与 `distill_snapshot_pool.py` 中，将批内同宽度（单页 64 动作）的换牌与抉择样本按前缀展开后**拼成一个大张量一次性调用 `score_actions`**（例如 8 条换牌 × 4 步 = 1 次 `batch=32` 推理，而非 8 次 Python 循环），多页宽动作按页数分桶合批；
   - **精简列缓存加载**：`DoubleBufferedBatches` 直接按列索引 `self.rows.columns[field][indices]` 拷入 pinned 缓冲（3 次拷贝 → 1 次）；列缓存校验改用 `(file_size, mtime_ns)` 替代每次启动全盘重读算 SHA-256；`OnlineColumnarView` 对全在内存中的 tensor 字典直接透传索引，不套壳转 numpy。

---

## 三、架构瘦身与取舍清单（防项目臃肿原则）

为了确保优化后系统**更轻、更快、更好维护**，而不是继续堆砌补丁，明确以下**做减法**清单：

| 类别 | 建议删减 / 降级项 | 理由 |
|---|---|---|
| **合并重复搜索** | 逐步退役 `GumbelSearchPilot` 主搜索循环，统一收口到修复后的 `OmegaHistoryPilot` | 当前两套搜索代码超 2,200 行，逻辑重复且各自藏有不同的 BUG，统一后维护成本减半 |
| **替换重型粒子过滤** | 用 Rao-Blackwellized 精确牌表权重 + 槽位采样替代 `OmegaParticleFilter`（JSON Key + 16× 重放） | 代码量减少 ~60%，速度提升 10×+，彻底消除粒子坍缩 |
| **剔除死代码与无用桩** | 删除 `omega_optim.py` 死 `adam_card_ids`、`OmegaHistoryPilot.cs` 死 `BuildSequentialHalvingSchedule`/`ComputePublicStateHash`/`OpponentDeckPosterior`、`train_policy_ppo.py` 死 `criticWarmup` 桩、`pfsp_league.py` 未调用的 `opponent_conditional_matchup_weights` | 消除阅读与维护干扰，不留未接入训练循环的孤岛代码 |
| **降级日常训练期重校验** | `compareGaeBaselines` 默认关闭；`verify_ppo_ratio_unity` 改为 256 步抽样；列缓存改用 `(size, mtime)` 快速校验；冲刺不导出未使用的 `ema_pt`/`ema_rnet` | 把每轮浪费在重复校验与磁盘 I/O 上的 20–35% 时间还给有效梯度更新与自博弈 |
| **明确不做的事** | **不加**模型版本档案库、历史指标数据库、全链路哈希血缘审计扩展、多格式兼容层（如继续兼容 OTRAJ004/RNETv211 可视机冻结清理） | 训练尚未跑出最终棋力前，任何治理基础设施都是纯负重 |

---

## 四、优先级施工路线图

### Phase 1：P0 止血修复（1–2 天，几乎零新增代码，直接修复拖累训练的 BUG）
1. 修复 `train_policy_ppo.py` 4 处训练 BUG：特权 Critic EV 键名错（`:1946`）、`priv_nodecay` 漏裁剪/漏 LR 缩放（`omega_optim.py:208`, `:1143`）、原子回滚丢弃 `kl_lr_scale`（`run_v2_ppo_sprint.py:421`）、离线/无效行掩码泄漏（`:1268, 1345`, `distill_snapshot_pool.py:310`）。
2. 修复 `OmegaHistoryPilot.cs` 3 处搜索 BUG：使用 `activeCandidates` 选根动作、穿透唯一 `EndTurn` 触发敌方响应、调低 Completed-Q 缩放至 `CVisit=16, CScale=0.12`。
3. 修复 `OmegaInference.cs` SHM 宽动作分片越界崩溃（`:1730`）与 C#/Python `project_slot_capacity` `1e-3` 对齐。
4. 修复 `OmegaEncoder.cs` PendingChoice Token 0 槽位覆写、敌方 `CanAttack` 滞后、必杀/超进化关系偏置与 `wonThisTurn` 辅助标签。

### Phase 2：P1 吞吐倍增（2–3 天，预计端到端冲刺提速 2.5–4×）
1. 采集守护进程默认启用 TF32/BF16 + 常驻 `RELD` 热重载 + 移出 `w_lock` 内的 CPU 拷贝 + SHM 零拷贝指针读写；取消 `250µs` 必然自旋。
2. 训练侧消除每批 GPU→CPU 同步（`terminal_head_losses` 无分支、`isfinite`/KL 降频检查）、开启稀疏暗手压缩（64 → ≤9 槽）、为评估/特权计算补齐 `autocast(bf16)`、将 PPO/蒸馏中的换牌/抉择 BS=1 循环合并为单次批前向。
3. C# `NativeSimdInferencer` 策略头改用 `LinearTokens` + `SimdOps.SiluInPlace`；`OmegaSearchReanalysis.cs` 与残局池预加载去全局锁并行化；`DoubleBufferedBatches` 去三重拷贝。

### Phase 3：P2 算法与搜索上限突破（3–5 天，拉升棋力天花板）
1. `OmegaHistoryPilot` 敌方节点升级为标准 **SO-ISMCTS 动态合法子集 PUCT**，并实现跨 Wave 批量抉择评估，统一接管 Stage 5 自博弈与残局重分析。
2. 用 **Rao-Blackwellized 精确牌表权重 + 槽位采样** 替换 `OmegaParticleFilter`，并平滑 `belief_slot_loss` 消除 46.05 尖峰。
3. 落地分阶段保均值双向优势归一化、特权 Critic 冻结主干热身（当 `priv_ev < pub_ev` 时触发）以及 PPO 期低频/冻结 AST 编码提速。
