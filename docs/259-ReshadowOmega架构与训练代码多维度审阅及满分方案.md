# 259 · Reshadow-Omega 强化学习系统多维度代码审阅与满分优化方案

> **审阅范围**：独立通读 Python 侧（`tools/reshadow_omega/*.py`）与 C# 侧（`tools/decksearch/Omega/*.cs`）全部核心架构、训练、搜索、编码与推理代码；未参考历史审阅文档。  
> **核心原则**：既有权重与历史契约未取得好成绩，**完全抛弃向后兼容包袱**；聚焦**训练效果（棋力上限/收敛稳定性）**、**训练速率/吞吐**与**拖累训练的硬 BUG**；坚决不做校验、历史档案、模型注册表等“训练成功后才重要”的臃肿工程；讲究取舍，确保能尽快开训并打出成绩。

---

## 一、多维度综合评分总览

当前系统在工程设计蓝图上起点很高（Neuro-Symbolic AST、非对称特权 Critic、双向 PUCT、AVX2 + CUDA Graph 双栈），但**关键路径上存在多处致命 BUG、搜索-训练错配与严重的吞吐瓶颈**，直接导致 README 中记录的典型症状：
- 课程三阶段（BC / DAgger / Stage 5 Gen-3）**全部在第 2 轮过拟合早停**，导出的是峰值学习率下的噪声权重；
- Stage 5 自对弈后裸网对旧贪心反而从 **75.4% 倒退到 68.3%**；
- 完整搜索 `ReshadowZero` 对集束教师（w=5, d=4）仅 **38.4%**。

| 维度 | 当前评分 | 核心失分原因（一句话诊断） |
|---|---:|---|
| **1. 神经网络架构与数值稳定性** | **5.5 / 10** | 信念槽位损失存在 $10^5\sim 10^8$ 梯度爆炸极点；`_entity_attention_bias` 把“不可破坏”错算成“战斗无敌”；`x[:,1]` 被值头丢弃；主干/策略头偏浅且大量旧分支冗余 |
| **2. 状态/动作编码与规则保真度** | **6.0 / 10** | 缺 `active_player`、对手当前 PP、对手超进化解锁；已知暗手丢失攻血费；`EngageAmulet` 与 `PendingChoice` 存在盲区；`ExArea` 误用己方 PP |
| **3. 课程训练与快照蒸馏管线** | **4.5 / 10** | BF16/FP16 非有限梯度处理污染优化器与调度器；R-NaD 锚点 KL 与 30% Dropout 冲突触发棘轮式 LR 崩盘；`valComposite` 权重失衡导致全阶段 Epoch-2 早停；Stage 5 丢弃 BC 造成灾难性遗忘 |
| **4. 在线 RL 算法（SPO/PPO/Critic/重分析）** | **5.5 / 10** | `actor_stopped` 误 `break` 丢弃 Critic/Belief 更新；SPO 缺上界防护导致 20–60× 梯度放大；`gae_free_mask` 漏掉跨页与强制抉择；`is_online==0` 污染 `aux/hl`；重分析无截断脉冲干扰 PPO |
| **5. 树搜索与自博弈引擎** | **4.0 / 10** | `GumbelSearchPilot` 仅 1-ply 展开（第 2 步起全靠裸网贪心），N=10/16 极度饥饿，且推演期自动补脸打与实战不一致；`OmegaHistoryPilot` 哈希碰撞且尾局补脸破潜伏/不破盾 |
| **6. 联赛博弈与样本效率** | **5.0 / 10** | 评估/门禁耗掉 55% 对局预算；PFSP 衰减复活弱对手；回滚未清理联赛污点；CPU Exploiter 慢到阻塞冲刺且无法反馈；残局池默认不持久化 |
| **7. 端到端训练与推理吞吐** | **4.5 / 10** | C# `_bulkAdmission` 全局串行化且 `batch>=4` 绕过跨协程合批；Stage 4/5 线程上限卡死在 16 且双开 CUDA 进程；AST 编码按全库最长卡二次方填充；训练循环多处每步 GPU-CPU 同步 |
| **8. 代码精简度与迭代敏捷性** | **4.5 / 10** | 250+ 行旧权重迁移代码、7 套 `OMG2–OMG8` 协议、数十处永真 V4 分支与无用 `.clone()` 缠绕热路径；每轮空转 3 次 SHA-256 与 0% 命中率的列缓存落盘 |
| **加权综合总分** | **4.9 / 10** | **底座骨架优秀，但被 10+ 个致命训练 BUG、1-ply 搜索短板和串行化瓶颈严重拖垮；清理并修复后具备冲刺 9.5+ 的潜力** |

---

## 二、为什么当前还没打出好成绩？（根因链路复盘）

把代码审计结果与 README 实测数据对照，失败原因完全闭环：

1. **为什么 `ReshadowZero` 打不过集束教师（38.4%）？**
   - `OmegaTrainingPipeline.cs:956–964` 用的是 **`GumbelSearchPilot(N=16)`** 而非多步树搜索 `OmegaHistoryPilot`。
   - `GumbelSearchPilot` 只在 **depth=0（第 1 步）** 分支，第 2 步起全部走裸网 `argmax`。面对 4-ply 集束教师（会算连段、先 buff 后换、先解盾再进化打脸），只要裸网在第 2 步犯一次错，整条正确路线的 Q 值就被彻底污染。
   - 且 `N=16` 分 3 轮 Halving、8 候选，首轮**每动作仅 1 次单世界推演**就淘汰一半候选，方差大到近乎随机。
2. **为什么 Stage 4 BC / DAgger / Stage 5 全部在第 2 轮早停且 Stage 5 倒退（75.4% → 68.3%）？**
   - `HybridMuonAdamW` 把 Muon 学习率拉到 `8× lr`（BC 达 `0.016`），而 `valComposite` 给非策略头（WDL/Aux/Belief）赋予 `1.95×` 权重。小数据集上 WDL/Belief 在第 2 轮就过拟合，触发早停，导出的权重在**98% 峰值学习率**下根本没退火，且 EMA 还没热身完。
   - Stage 5 Gen≥2 丢掉 720 局 Beam BC 数据，却用这个未退火、未校准（`--calibrate-wdl` 从未传入）的 Epoch-2 价值头去跑 `N=10` 的 1-ply Gumbel 产生训练标签，相当于用高噪声劣质标签洗掉了 Stage 4 学到的基本功。
   - 同时，R-NaD 锚点 KL 用 **30% Dropout 学生**去对比 **0% Dropout 锚点**，天然产生虚假正 KL，触发 `train_omega.py:868` 的**只降不升棘轮学习率刹车**（每 16 步 `×0.85`），迅速把学习率砸死。
3. **为什么梯度不稳定、训练效率低？**
   - `belief_slot_loss` 存在未抵消的 $1/(p+10^{-12})$ 梯度极点（$10^5\sim 10^8$）；BF16 非有限梯度分支清零梯度后仍执行 Muon 动量步；`_bulkAdmission` 串行化 GPU 批推理；每步 `.item()`/`.tolist()` 同步卡死 GPU 流水线。

---

## 三、分维度满分优化方案（具体可执行）

> 以下方案**不考虑任何旧权重/旧契约兼容**，直接面向新一次干净开训设计。每项均标注精确代码位置、问题根因与具体改法。

---

### 维度 1：神经网络架构与数值稳定性（5.5 → 10.0）

#### 1.1 修复 5 个致命数值与梯度 BUG（必做）
1. **彻底消除 `belief_slot_loss` 梯度爆炸极点**（`omega_core.py:745–753, 776–807, 1103–1106`）
   - **根因**：`slot_probs` 经过 `project_slot_capacity` 后做 `(slot_probs + 1e-12).log()`，反传时 `exp` 与 `log` 无法抵消；当真卡概率在 $[2\times 10^{-9}, 10^{-5}]$ 时，`-20` 截断不触发，梯度飙升至 $10^5\sim 5\times 10^8$；且 `project_slot_capacity` 第 2/3 轮 `denom.detach()` 丢掉了归一化雅可比项。
   - **方案**：
     - **训练期槽位损失直接作用在容量投影之前的原始 `raw_slot_logits`（`log_softmax` 空间）**，或采用直通估计器（STE）：前向仍用 `project_slot_capacity` 得到的 `slot_probs` 喂给主干实体嵌入，但 `belief_slot_loss` 直接对 `F.log_softmax(raw_slot_logits, dim=-1)` 计算带 label smoothing 的标准交叉熵（梯度有界且恒在 $[-1, 1]$）。
     - 若需保留容量约束梯度，可额外加一个轻量 L2 惩罚 $\lambda_{\text{cap}}\sum_c \text{ReLU}(\sum_s p_{s,c} - \text{cap}_c)^2$，彻底摆脱手写多轮 `detach` 投影的畸形反传。
2. **修复 `_entity_attention_bias` 规则逻辑 BUG**（`omega_core.py:911–922`）
   - **根因**：`cannot_destroy`（不被能力破坏）被放进 `source_protected` 和 `~(target_protected | cannot_destroy)`，导致所有“不可破坏”随从在注意力偏置中被编码成**战斗无敌（打不死、必存活）**。
   - **方案**：将 `cannot_destroy` 从 `source_protected` 和 `can_kill` 的整体保护中移除，**仅保留在 `source_bane_lethal` 与 `target_bane_lethal` 的判断中**（不可破坏防必杀，但不防战斗伤害减血致死）。
3. **修复 `SymbolicAstEncoder` ID-Dropout 训推分布偏移**（`omega_core.py:363–366`）
   - **方案**：改为标准的 inverted dropout：`res = res * (keep_mask / (1.0 - self.id_dropout))`，或在 `full_norm` 前做加权插值，消除推理期 `id_residual` 范数突增 1.43× 的偏移。
4. **修复 FP16 数值隐患**（`omega_core.py:336, 460, 587–594`）
   - **方案**：`hl_gauss_targets` 强制在 `float32` 下计算（防止 `1e-7` 在 FP16 下溢成 `0/0` NaN）；`DeckAttentionPool` 和 `SymbolicAstEncoder` 的 `F.softmax` 统一加 `.float()` 后再转回原 dtype；`tok_emb` 补上 `padding_idx=0`；`tree_edge_type` 为自环 `i == j` 分配独立边 ID，不与无关节点混用 `0`。
5. **修复 `HybridMuonAdamW` 与 `ModelEma` 漏洞**（`omega_optim.py:156–183, 290–313`）
   - **方案**：将 `priv_cross_attn.*` 显式归入 AdamW（与 `priv_wdl_head` 对齐，消除 16.7× LR 错配）；`ModelEma.update` 改为 `torch._foreach_lerp_` 向量化更新，并当 `valid` 为张量时用 `num_updates` GPU 标量累加，跳过无效步的 warmup 计数。

#### 1.2 针对 Shadowverse WB 的关键架构升级（有取舍，不大改参数爆炸）
1. **把 `x[:, 1]`（对手信念与墓地摘要）接入所有值头与策略上下文**（`omega_core.py:1163, 1232`）
   - **现状**：`state_sum = torch.cat([x[:, 0], x[:, 2]], dim=-1)` 直接扔掉了 `x[:, 1]`；`score_actions` 的 `ctx_vec` 只读 `x[:, 0]`。
   - **方案**：`state_sum` 改为 `cat([x[:, 0], x[:, 1], x[:, 2]])`（或线性投影融合三者到 `2D`），让 WDL、Aux、HL-Gauss、特权 Critic 和策略头都能直接读取对手暗牌威胁与墓地信息。
2. **修复 `ActionSetBlock` 对称性与归一化**（`omega_core.py:506–576, 1276`）
   - **方案**：
     - 在 `score_actions` 中 `s_h + d_h + bilinear + k_h + a_h + ctx_vec` 进 `SiLU` 前加一层 `RMSNorm`（防止二次项 `bilinear` 淹没线性特征）；
     - 关系偏置补齐反向边 `act_dst[i] == act_src[j]`（5 bit / 32 项 LUT），让“目标动作”与“前置动作”双向互看，利于连段排序；
     - `ActionSetBlock` 扩为 **2 层**、FFN 宽度从 `D/2` 提升到 `D`，直接提升多步出牌/进化/解场排序精度（参数增加极小）。
3. **适度加深主干并扩展实体关系偏置**（`omega_core.py:47–49, 912–928`）
   - **方案**：主干从 `4 层 192d` 升级为 **`6 层 256d`（8 heads）**（~5–6M 参数，在 T4/4060 上仍极快，但战术推理深度质变）。
   - `entity_relation` 除场面随从两两互看外，增加轻量 **zone-pair 偏置（hand→board、board→leader、hand→hand）**，并改为**每层独立偏置头**，而非 6 层共享同一张表。
4. **增强特权 Critic 表达力**（`omega_core.py:817–876`）
   - **方案**：
     - 残差化设计：`priv_wdl_logits = pub_wdl_logits.detach() + priv_delta_head(...)`，让特权 Critic 专注学习“知道对手暗牌后胜率变化多少”，极大降低方差、加快收敛；
     - 给 `priv_cross_attn` 的 `kv` 加 `RMSNorm`，对手剩余牌库改用与己方相同的 `DeckAttentionPool`（而不是把 1 张终结技稀释 25 倍的均匀均值池化）；
     - 在 OTRAJ 槽位中附带对手真实手牌的 `(effCost, attack, life, spellboost)` 4 维动态标量拼到 `h_toks`，让特权 Critic 看得见对手手里的 0 费增幅牌与手牌 buff。
5. **简化并加速 `OpponentBeliefNet`**（`omega_core.py:967–1148`）
   - **方案**：在暗手槽位打分前对最多 9 个暗手槽位做 **1 层轻量 Self-Attention**（9×9 几乎零开销），让模型显式推理“如果槽 0 是某张关键卡，槽 1 是同类或配合卡的概率”，并解锁 `feats[40..55]` 进入槽位特征。

---

### 维度 2：状态/动作编码与规则保真度（6.0 → 10.0）

> 既然不兼容旧契约，直接一次性把 **Omega V5 统一契约** 补齐，彻底消灭盲区。

1. **补齐全局 Token 0 缺失的 3 个核心胜负信号**（`OmegaEncoder.cs:1332–1379`）
   - 新增 `isActivePlayer`（`s.ActivePlayer == viewer ? 1f : 0f`）——**最关键**，否则叶节点评估根本分不清当前是谁的回合、剩余 PP 是己方本回合还是上回合残留；
   - 新增对手当前可用 PP `oppAvailPp / 10f`（含 `BonusPp`）；
   - 新增对手超进化解锁 `s.IsSuperEvolveUnlocked(1 - viewer)`。
2. **修复已知对手手牌特征丢失**（`OmegaEncoder.cs:1559–1580`）
   - 只要 `fh.IsRevealed || sv?.KnownCardId != null`，一律写入基础费用/攻/血/卡种，并对已公开实体补齐 `FuseCount`、`XCounter` 与动态关键词，不再清零。
3. **修复 `ExArea`、`EngageAmulet`、动态关键词与 0 费葬送/死灵复苏**（`OmegaEncoder.cs:452–478, 616–636, 1423, 1789, 1836`）
   - `WriteVisibleEntityToken` 对对手 `ExArea` 卡牌改用 `oppAvailPp` 计算 `isPlayableNow`；
   - 场面护符写入 `canEngageNow` 到 `feats[o + 23]`；`EngageAmulet` 动作特征补齐动态费用与土印/墓地消耗；
   - `PlayCard` 的疾驰/守护等特征改读实体运行时动态关键词而非静态卡表；
   - 墓地按费分桶改为 `Math.Clamp(cost, 0, 7)`，区分 0 费与 1 费随从。
4. **根治 `PendingChoice` 盲区与溢出覆写**（`OmegaEncoder.cs:793–1064`）
   - `ResolvePreActionModeOptions` 改为按当前 VM 栈帧精准定位对应 `BranchModeNode`（不再硬编码 `FindFirstChooseMode`），并编码模式分支索引 one-hot + 费用/目标数摘要，杜绝所有模式特征全 0；
   - 己方目标选择编码来源效果类型（正面 Buff/进化/回复 vs 负面破坏/献祭/弃牌）；
   - 统一在 `OmegaEncoder` 内部编码多选已选前缀（`isSelected`、`remainingSelects`、`KindStopChoice`），让搜索、采集与训练完全一致；
   - 修复 `dstTok == 0` 溢出时 `actFeats[af + 2]` 覆写前面特征的 BUG。
5. **默认关闭人工换牌启发式**（`OmegaEncoder.cs:85–86, 733–764`）
   - 直接默认 `DisableMulliganHeuristics = true`，彻底消除手写留牌分对策略学习的误导。

---

### 维度 3：课程训练与蒸馏管线（4.5 → 10.0）

#### 3.1 修复 5 个拖垮课程训练的硬 BUG
1. **修复 BF16 / FP16 非有限梯度处理**（`train_omega.py:829–889`）
   - **BF16 方案**：在 `clip_grad_norm_` 之后检查 `is_finite`（每步仅 1 个标量，或通过 `found_inf` 逻辑），**若非有限则真正跳过 `part.step()`、`scheduler.step()` 和 `ema.update()`**，绝不能清零梯度后继续调 Muon/AdamW 的 `step()`（否则 Muon 会拿旧动量跑 Newton-Schulz 走满步！）。同时删掉每参数 `torch.where` 的 600 次小 kernel 循环。
   - **FP16 方案**：读取 `old_scale = scaler.get_scale()`，在 `scaler.update()` 后通过 `stepped = (scaler.get_scale() >= old_scale)` 判断本步是否真的执行了优化器更新，仅当 `stepped=True` 时推进 `scheduler.step()`、`ema.update()` 和步数统计。
2. **修复 R-NaD 锚点 KL 的 Dropout 错配**（`train_omega.py:724–781`）
   - **方案**：在计算 `loss_rnad` 时，给学生与锚点提供**同一份无 Card-ID Dropout 的表征**（或对学生额外关闭 ID/Belief dropout 算 KL；更省算力的做法是直接用**在线采集/重分析阶段的离线缓存锚点 logits**，且在 Stage 5 降低 `id_dropout` 至 `0.15` 并仅作用于监督策略损失，不污染 KL 锚点）。
3. **重构 `--kl-lr-target` 为双向 PI 控制器或直接移除**（`train_omega.py:862–878`）
   - **方案**：课程训练本身已有余弦退火 + R-NaD KL 惩罚项，**直接删除棘轮式只降不升的 `kl_lr_target` 刹车**（若保留，必须双向可恢复且仅在 KL 超过目标 2× 时温和回调 0.95×，低于目标 0.5× 时恢复 1.05×）。
4. **过滤强制单动作行 & 修正宽动作统计**（`train_omega.py:187–192, 749–751, 1055`）
   - `policy_target_loss` 与 `loss_rnad` 显式要求 `legal_mask.sum(dim=-1) > 1`；宽动作统计改按全页聚合。
5. **修复 `distill_snapshot_pool.py` 槽位梯度消失、FP16 截断与批次权重扭曲**（`distill_snapshot_pool.py:156–226, 499–502`）
   - 槽位蒸馏改为 `log_softmax` 空间交叉熵；目标张量改用 `float32`（或按需在线计算而非整库常驻 RAM）；统一 `single` 与 `special` 批次的按决策平均权重；关闭蒸馏期学生的 30% ID-Dropout；放开全部有效状态（不再丢弃 50% 的 `is_online == 0` 局面）。

#### 3.2 解决 Epoch-2 过拟合早停与 Stage 5 倒退的算法重构
1. **调平损失权重 + 以纯策略/校准 WDL 选模**（`train_omega.py:507, 783–800`）
   - 将 `loss_pol` 权重拉回主导地位，压低辅助头权重：
     - `wdl`: `0.50`，`priv`: `0.25`，`bel_deck`: `0.25`，`bel_slot`: `0.10`，`aux`: `0.10`，`hl_gauss`: `0.05`（且去掉 `aux_targets[:, 1..3]` 的双重监督，保留 HL-Gauss 即可）。
   - 早停指标改用 **`val_pol + 0.35 * val_wdl`**（不再被 200 分类槽位信念主导），并且**强制在余弦退火完成 ≥50% 后才允许早停**，或者直接用 **EMA 权重在验证集评估**选模，彻底终结“Epoch-2 峰值 LR 导出”。
2. **修复 Muon 过猛过拟合**（`train_omega.py:397–403`）
   - 在小数据阶段（<100k 行），将 Muon/AdamW 学习率比从 `8×` 降至 **`3×–4×`**，权重衰减提高到 `1e-3 ~ 5e-3`，并降低总 epoch 数（BC 6–8 轮、DAgger 4–6 轮）让余弦退火真正走完。
3. **统一 Mulligan 监督口径**（`train_omega.py:731–753`）
   - 课程训练的换牌损失改为与在线 PPO/推理一致的**逐槽二分类（keep vs toss）+ 前缀条件化**，不再对 2N 动作做单次全局 softmax。
4. **根治 Stage 5 灾难性遗忘与价值头未校准**（`OmegaTrainingPipeline.cs:868–895`）
   - **保留混训比例**：Stage 5 Gen≥2 默认设置 `--replay-bc-fraction 0.15~0.20`（或保留高置信 DAgger 数据），防止策略崩塌；
   - **每代必做 WDL 温度校准**：在 Stage 4 结束和 Stage 5 每代导出前自动拟合 WDL 温度标量，确保搜索叶估值校准良好；
   - **提升 Stage 4 教师规格并对齐评估**：直接用 `BootstrapBeamTeacher(w=5, d=4)` 采 BC/DAgger（通过下述并发修复补回耗时），让训练教师与评估对手同级，不再拿弱教师训完去考强教师。

---

### 维度 4：在线 RL 算法（SPO/PPO/Critic/重分析）（5.5 → 10.0）

1. **修复 `actor_stopped` 误杀 Critic/Belief 更新**（`train_policy_ppo.py:1781, 1860–1870, 2507–2510`）
   - **方案**：触发 `target_kl` 后，**不要 `break` 退出 epoch**，而是真正生效 `actor_scale = 0.0`，继续跑完当前 epoch 的 `wdl_loss`、`priv_loss`、`bel_loss`、`slot_loss`，让价值头与信念头吃满数据。同时取消跨 epoch 的 `initial_kl = recent_kl` 继承，避免 epoch 2 第 0 批瞬间自爆。
2. **解耦 `kl_lr_scale` 并限制下限**（`train_policy_ppo.py:1837–1839, 1866`）
   - **方案**：`kl_lr_scale` **只缩放策略头/Actor 相关的学习率**，不缩放公共 Critic、特权 Critic 和信念头；将下限从 `0.01` 提高到 `0.25`，采用对称调速（超标 `×0.85`，偏低 `×1.10`）；去掉每轮内部重复的 `0.2→1.0→0.2` 锯齿形余弦周期，改用平滑全局学习率调度。
3. **给 SPO 补上双边梯度安全阀（或默认切回 Dual-Clip PPO）**（`train_policy_ppo.py:1670–1688`）
   - **根因**：SPO 在 `ratio_clamp=3.0`（线性比达 20×）下无 `dual_clip`，小概率动作抬头时梯度被放大 20–60×。
   - **方案**：SPO 的 `ratio` 截断收紧至 `log_ratio ∈ [-1.5, +1.5]`（即 $r \in [0.22, 4.48]$），并对 $A < 0$ 且 $r > 2.5$ 同样施加 Dual-Clip 保护；或者默认直接使用稳定成熟的 **Dual-Clip PPO**（`clip=0.2, dual_clip=3.0`），避免在未收效前引入不稳定目标函数。
4. **修复 `gae_free_mask` 与强制步 GAE 泄漏**（`train_policy_ppo.py:783–821, 2304`）
   - **方案**：`gae_free_mask` 改为按**全决策所有页聚合后的真实自由选择步数**判断（`total_legal_actions > 1` 且非 `min_sel == max_sel == legal_count` 的强制多选）；并在 GAE 递推中对强制单动作步（`~free_mask`）跳过衰减（`gamma=1, lam=1` 透传），防止强制回合结束偷走优势信号。
5. **彻底隔离 `is_online == 0` 轨迹**（`train_policy_ppo.py:1342–1349, 1714–1746`）
   - **方案**：`aux_loss` 和 `hl_loss` 与 `wdl_loss` 一样严格乘以 `online_f`（它们同样是策略相关的终局标签）。更进一步：直接把 `is_online == 0` 行移出 PPO `train_indices`（仅在需要时单独抽一小批算纯策略无关的 `bel_loss`），立刻省下大量无效前向/反传算力并消除批大小抖动。
6. **修复搜索重分析（Search Reanalysis）脉冲干扰与过时问题**（`search_reanalysis.py:35–43, 107–132`, `train_policy_ppo.py:1775–1793`）
   - **方案**：
     - 每个 PPO batch 均匀混入少量重分析样本（如每批 16 条，权重固定 `0.25`），**彻底取消 `search_step_scale`（高达 4× 的脉冲放大）**；
     - 重分析的策略蒸馏项仅在 `not actor_stopped` 时生效，且与 PPO 共享梯度裁剪，不单独引爆 `approx_kl`；
     - 用显式 `phase_flag` 替代硬编码的 `state_t[2][:, 0, 24] ≈ 0.5`，并去掉 `ema_td` 中滞后一轮的旧 EMA 引导（初期直接用**真实终局 WDL + 特权 Critic GAE**，简单无偏）。

---

### 维度 5：树搜索与自博弈引擎（4.0 → 10.0）

> 这是当前系统**棋力提升杠杆最大**的维度。

1. **淘汰 1-ply `GumbelSearchPilot`，统一以 `OmegaHistoryPilot` 作为唯一搜索内核**（`GumbelSearchPilot.cs`, `OmegaTrainingPipeline.cs:956–964`）
   - **根因**：`GumbelSearchPilot` 本质是 1-ply 蒙特卡洛展开，在影之诗这种一回合内要连打 3–6 张牌的组合博弈中天然打不过 4-ply 集束搜索。
   - **方案**：直接把 Stage 5 自对弈、Gate-5A 评估与在线重分析全部统一到**多步双向 PUCT 信息集树搜索 `OmegaHistoryPilot`**（深度覆盖完整己方回合 + 敌方反打回合），删除重复维护两套搜索代码的负担。
2. **把 `OmegaHistoryPilot` 改造成真正的“本回合完全展开 + 跨回合信念树”**（`OmegaHistoryPilot.cs`）
   - 影之诗的回合内操作（出牌/进化/攻击/发动护符）大多是**确定性或局部随机（抽牌）**的，根本不需要每步重新决定化对手整副牌库：
     - **回合内子搜索（Intra-turn MCTS / Beam-guided PUCT）**：固定同一组粒子（如 8–16 个信念世界），在己方回合内真正展开多层动作序列，自然学会“先 buff 再攻击”、“先破盾再超进化斩杀”、“先抽牌再决定路线”；
     - **跨回合叶估值**：己方 `EndTurn` 后进入敌方反打层（或 1–2 层敌方 PUCT + 终局价值网络评估），把搜索预算花在刀刃上。
3. **修复 `OmegaHistoryPilot` 3 个核心 BUG**（`OmegaHistoryPilot.cs:407, 1013–1109, 1467–1581`）
   - **补全节点哈希**：把 `drain`、`cannot_be_destroyed`、`immune_damage`、`immune_combat_damage`、`untargetable`、`cannot_attack_next_turn`、`silenced`、`max_attacks_per_turn`、`damage_cap`、`combat_damage_by_life`、`x` 计数器、主战者圣盾/减伤、`UsedExtraPp`、本回合已出牌数全部纳入 `ComputePublicOpponentNodeHash`，消除战术态碰撞；
   - **修复尾局自动补脸逻辑**：`CompleteOwnTurnTailsAsync` / `CompleteEnemyTailsAsync` 禁止破坏 `Ambush`（潜伏），按 `combat_damage_by_life` 算伤害，面对主战者圣盾时优先用**最小攻击力**破盾；且确保推演规则与实战规则完全一致（要么实战也自动补明显免费斩杀，要么推演不偷偷补脸）；
   - **用增量 Zobrist / 紧凑状态哈希替代 `ComputePolicyObservationHash`**（不再每步哈希 `64×56=3584` 个浮点数）；修复 `maxM` 在 63→64 处 4× 跳变。
4. **修复 `GumbelSearchPilot` 斩杀验证与信念回退（如过渡期仍保留）**
   - 斩杀验证器按“已清守护数 + 剩余场攻 + 敌方剩余血量”排序并限制节点上限（如 128）；`GetRosterHypotheses` 不再因为敌方有 1 张公开/衍生手牌就整局放弃牌表先验，改为仅对**未公开槽位**保留牌表先验过滤。
5. **修正重分析 `Completed-Q` 温度缩放**（`OmegaSearchReanalysis.cs:72`）
   - `BuildGumbelCompletedQLogits` 的 `qScale` 已高达 12–28，外部不再叠乘额外锐化温度，确保蒸馏目标平滑可学（保留次优合法动作的概率质量）。

---

### 维度 6：联赛博弈与样本效率（5.0 → 10.0）

1. **大幅砍掉训练期门禁评估开销**（`run_v2_ppo_sprint.py:124–125, 216–248, 817–838`）
   - **现状**：每 1024 局训练要花 560 局做晋升/蒸馏/校准评估（占 55% 对局量），且 `paired_t`/`sprt` 强行把早停步长改成了全量 56 块（224 局）。
   - **方案**：
     - 在线 PPO 冲刺期**每 8–10 轮再做一次评估**（而非每 4 轮），且真正启用序列早停（如每 16 块 = 64 局检查一次，明显赢或明显输立刻截断）；
     - 训练尚未稳定收敛前，**关闭默认 sprint 末尾的快照蒸馏与二次 224 局筛选**，把全部算力投入在线强化学习轮次本身；
     - 取消每 3 轮强制塞入 `iter0`（`sentinel`）占 1/3 对局的硬规则，仅当 `iter0` 胜率 > 15% 时才以低概率（≤5%）抽样防遗忘。
2. **修复 PFSP 衰减公式与回滚污点**（`pfsp_league.py:181–196`, `run_v2_ppo_sprint.py:693–705`）
   - **根因**：对 `losses` 和 `games` 同时乘 `exp(-age/12)` 会把胜率 10% 的老弱对手拉回 `difficulty=0.5`（权重暴涨 25×），把强对手拉低。
   - **方案**：改用**固定滑动窗口或低先验权重（如虚拟样本 0.5 局）的 EMA 胜率**，不再向 0.5 衰减；或者直接按标准 AlphaStar PFSP 权重 $f(1 - p_{\text{win}}) = (1 - p_{\text{win}})^2$ + 温和新鲜度系数（衰减的是**选中权重**而非胜率估计）。
   - **修复联赛污点**：仅在通过晋升门禁后才把检查点注册进 `league`，或回滚时同步从 `league` 删除被拒检查点，并同步衰减 `kl_lr_scale *= 0.7`。
3. **默认开启残局池持久化并改用价值不确定度 + 淘汰优先级**（`OmegaCloseStatePool.cs:115–130, 225–230`, `run_v2_ppo_sprint.py:222`）
   - 冲刺默认开启 `--persist-close-pool`；
   - 淘汰策略从纯均匀随机改为**优先淘汰高复用次数（`SampledCount` 大）和一边倒局面**，保留新鲜焦灼残局；每次采样立刻增量更新该槽权重（不再等 16 次才脏标重建）。
4. **解决 Exploiter 慢到不可用的问题**（`train_exploiter.py`, `run_v2_ppo_sprint.py:413–434, 781`）
   - **方案（务实取舍）**：在主模型刚起步（连教师/贪心都没打穿）的阶段，**默认关闭 Exploiter**；当主模型达到强基线后，将 Exploiter 改为**共用 CUDA 守护进程与 GPU 训练**（与主训练轮间交替，或独占第二张 T4），严禁在 CPU 上跑 Transformer PPO 阻塞主冲刺。
5. **简化条件对阵加权**（`pfsp_league.py:225–256`）
   - 删掉每格仅 0.56 局、全是噪声的 98 格 `(learnerClan, oppClan, first)` 细分加权，改为仅按 **7 个己方职业（或 7 个对手职业）** 做粗粒度补弱采样，统计显著且稳定。

---

### 维度 7：端到端训练与推理吞吐（4.5 → 10.0）

> 这一维度的改动**投入产出比最高**，保守估计可把端到端训练速率提升 **3×–6×**。

#### 7.1 C# 推理客户端与采集并发重构（立竿见影 2×–4× 提速）
1. **彻底干掉 `_bulkAdmission` 全局串行锁 & 允许中小批跨协程合批**（`OmegaInference.cs:1994, 2013, 2021–2030`）
   - **根因**：64–128 个搜索协程发出的 `batch.Count = 4~16` 请求不仅全部绕过 `_channel` 合批，还被 `_bulkAdmission = new SemaphoreSlim(1, 1)` 排成单列队串行进 GPU！
   - **方案**：所有 `batch.Count < maxBatch` 的请求一律进入无锁/低争用合批队列，由单一 Gatherer 凑满 `maxBatch=128`（或等待 `200~500us`）一次性发给 GPU；消除单 chunk 的 `Task.Run` 包装；将 `SpinWait` 忙等改为混合自旋 + `ManualResetEventSlim`/`Channel.WaitToReadAsync`，释放白白烧满的 CPU 核心。
2. **解除 Stage 4/5 16 线程硬上限 & 合并双 CUDA 进程**（`OmegaTrainingPipeline.cs:238, 508, 640, 853–856`）
   - CUDA 模式下并发采集线程数直接放开到 **64–128**（对齐在线采集器），把 GPU 批大小从 4–16 拉满到 64–128；
   - 双模型对弈（当前网 vs 锚点/旧网）一律通过**同一个 CUDA 守护进程的多模型槽位**共享服务，省掉一半显存与 GPU 上下文切换。
3. **消除 `poolLock` 锁竞争与热路径冷重放**（`OmegaOnPolicyTrajectory.cs:449, 478–492, 545–566`）
   - 为每个工作线程分配线程局部 `CardPoolRuntime` 克隆（或无锁只读卡表），彻底消除 128 协程抢一把 `poolLock`；
   - 残局前缀在进入工作池前后台预热还原（或直接序列化紧凑 `BattleState` 快照），不在热路径现从 Turn 0 重放；
   - 取消 `Task.WhenAll(RunGame(g), RunGame(g+1))` 成对等待，改为独立任务流式调度，消除长尾空闲。
4. **修复 SIMD 嵌套并行**（`OmegaInference.cs:590, 604, 893`）
   - 当外层已是多线程采集时，`NativeSimdInferencer.EvaluateBatch` 禁止内层 `Parallel.For` 造成线程超卖；暗手 softmax 仅遍历 `activeCandidates` 而非全卡池 `NumCards`。

#### 7.2 CUDA 守护进程协议与图缓存重构
1. **将 wire 协议统一为单一紧凑 SoA（Structure-of-Arrays）格式**（`omega_core.py:1979–2295`）
   - **根因**：当前 22KB/行的 AoS 结构体导致 Python 侧在 GIL 下对大缓冲区做 11 遍跨步拷贝，再经 `mmap -> pinned -> GPU` 双重拷贝。
   - **方案**：不兼容旧协议，直接定义唯一 **SoA 共享内存协议 `OMG9`**：C# 直接按列写入共享内存，Python 用 `torch.frombuffer` 零拷贝视图直接异步 DMA 到 GPU（`feats`/`act_feats` 在 `--fp16` 下直接以 `float16` 传输，PCIe 带宽减半），且类型转换放到 C# 或非图外完成；同时为 `OverrideDeckPosterior` 开启 CUDA Graph（固定额外 1 个输入槽位，无覆盖时传零/掩码即可）。
2. **扩大 CUDA Graph 缓存并收紧分桶**（`omega_core.py:1781–1848`）
   - 缓存上限从 48 提到 128，消除运行时驱逐触发的 `torch.cuda.synchronize()`。

#### 7.3 Python 训练循环零同步与算子加速
1. **消除全部热路径 GPU-CPU 同步**
   - `omega_core.py:1247`：直接删掉 `has_materials.any().item()` 判断，无条件执行那个极小的矩阵乘（比一次 `cudaStreamSynchronize` 快 100 倍）；
   - `train_policy_ppo.py:1855–1856`：不要每批 `.tolist()` 同步，改为**每 8 步或每半个 epoch 同步一次**监控 KL/熵（非有限检查交给 GradScaler 或 BF16 向量化检查）；
   - `train_omega.py:641`：为 `bc_replay` 配双缓冲，去掉每步 `replay_transfer.synchronize()`；
   - `distill_snapshot_pool.py:251`：去掉每步 `.isfinite().all().item()`。
2. **`SymbolicAstEncoder` 按长度分桶 + 换原生 SDPA**（`omega_core.py:268–352`）
   - **根因**：当前每个训练 step 都把全卡池所有卡（含白板卡）填充到最长那张卡的长度，跑 2 层私有 `_sa_block` Transformer，造成 4×–20× 二次方计算浪费。
   - **方案**：
     - 离线把卡池按 AST 长度分成 3–4 个静态桶（`T=0` 白板直接跳过 Transformer，`T<=16`, `T<=32`, `T>32`），分桶并行前向；
     - 用标准 `F.scaled_dot_product_attention` 替换 `layer._sa_block`；
     - 在线 PPO 中一个 epoch 内卡表变化很小，每步只重算**本批次实际出现过的卡牌子集**的 AST（通常仅 40–80 张卡而非全库 600+ 张卡），**AST 编码算力直降 8×–10×**！
3. **彻底修好宽动作分桶与预取**（`train_omega.py:582–663`, `train_policy_ppo.py:1561–1646`, `training_columns.py:510, 617`）
   - 按 `page_count` 分桶（`1`, `2`, `3..4`, `5+`），严禁把 128 动作和 1024 动作混进同一批次引发 $O(B\cdot A^2)$ 爆炸；
   - 宽动作不再先预取再扔掉重读 mmap；PPO 宽动作改为按桶向量化批量处理，消灭逐行 Python `.to(device)` 循环；
   - 修复 `OnlineLazyColumn.fetch_into` dtype 崩溃 BUG，`OnlineColumnarView.fetch_batch_into` 改用 `torch.index_select(..., out=dest)` 零分配；
   - 课程训练/PPO 消除每轮对固定锚点/EMA 的冗余前向：Stage 5 锚点 logits 在读入数据时一次性预计算缓存；PPO `magnet_kl` 改用本轮开始的冻结快照 logits（已在 `verify_ppo_ratio_unity` 时算过一次，直接复用，立省 35%–45% PPO 训练时间！）。
4. **砍掉在线 PPO 0% 命中率的列缓存落盘与冗余全量 FP32 校验**（`run_v2_ppo_sprint.py:521, 553, 560`, `train_policy_ppo.py:1028–1031`）
   - 在线轨迹只用 1 轮就丢，**直接内存直读**，不要写 `.npy` 再 mmap 再删，也不做 3 遍 SHA-256；
   - 去掉 `wideSimdReplay=True`（它会 `deepcopy` 模型到 CPU 逐条 FP32 重算宽动作）；将 `verify_ppo_ratio_unity` 改为默认仅抽检 64–128 条样本（或开启 TF32/BF16），且把复算得到的 `old_logits`/`priv_v` 直接缓存给训练复用。
5. **常驻 Python 训练守护进程 + 流水线并行**（`run_v2_ppo_sprint.py`）
   - 消除每轮冷启动 Python + CUDA + AST 解析 + 权重加载的固定开销；
   - 开启全轮次 **Rollout(round t+1) 与 Learn(round t) 异步重叠**（或在单卡上用同一进程内切换，零进程启动开销）。

---

### 维度 8：代码精简度与迭代敏捷性（4.5 → 10.0）

借“无需兼容旧权重与旧契约”的契机，果断做减法：
1. **删除 `omega_core.py` 约 500+ 行历史包袱**：
   - 删除 `load_compatible_state_dict`（232 行）、V1/V2/V3 兼容分支、所有永真标志（`omega_v4`, `clan_deck_context`, `slot_capacity`, `hard_null_only`, `use_deep_tree_bias`, `use_meta_root`, `use_rel_pos_bias`）、废弃的 `ActionSetAttention` 基类、`null_mix` 迁移代码、`OMG2`–`OMG8` 七套协议分支，以及前向中 3 处无意义 `.clone()` 与 6 处旧特征屏蔽。
2. **统一轨迹与权重格式**：
   - 仅保留一套 **V5 轨迹格式**（课程与在线统一，去掉 OTRAJ004–008 兼容）与一套 **V5 权重格式**（去掉 RNETv211–v218 兼容）。
3. **精简 `train_policy_ppo.py` 与 `run_v2_ppo_sprint.py`**：
   - 去掉 `ema_td` 死分支（或简化）、去掉每轮写后即焚的在线列缓存逻辑、去掉热路径里的 98 格稀疏条件权重与重复 SHA-256 校验。

---

## 四、严格取舍：开训前“坚决不做”清单（Anti-Bloat）

为了避免陷入“改架构改到天荒地老、永远不开训”的陷阱，以下事项**在模型真正打赢集束教师（Gate-5A > 60%）之前坚决不做**：

1. **不做**任何新的数据校验、文件哈希审计、历史谱系追踪、模型档案库、暴露审计报告增强；
2. **不做**构筑演化（`surrogate_cmamae.py` / `deck_pool_updater.py`）与元生态求解（`MetaEcologySolver`）的升级——先把固定牌组下的**打牌棋力**练强；
3. **不做**复杂多阶段 Exploiter 联赛与频繁快照池集成蒸馏——等单主干在线 PPO + 树搜索能稳定涨分后再开启；
4. **不做** `torch.compile` 全图编译、自定义 CUDA C++ 算子或 Triton Kernel——先把上面的同步点、锁争用、AST 全库重算和 1-ply 搜索修掉，收益远大于底层算子魔改且零调试风险；
5. **不做**过于激进的超大模型（如 12 层 512d）——`6 层 256d` 在 T4/4060 上吞吐与表达力最均衡，跑通涨分曲线后再按需扩容。

---

## 五、分阶段实施路线图（最快开训、步步见效）

### Phase 0：止血修 BUG + 吞吐解除封印（1–2 天，直接决定能否练起来）
- **Python 数值与训练 BUG**：
  1. `belief_slot_loss` 改 `log_softmax` 空间，消灭 $10^8$ 梯度极点；
  2. `_entity_attention_bias` 修复 `cannot_destroy` 战斗无敌 BUG；
  3. `train_omega.py` 修复 BF16/FP16 非有限步处理、移除棘轮 `kl_lr_target`、修复 R-NaD 30% Dropout 错配、调平损失权重与早停策略；
  4. `train_policy_ppo.py` 修复 `actor_stopped` 误 `break`、`gae_free_mask`、`is_online` 隔离、SPO 上界保护（或默认 Dual-Clip PPO）、取消每步 `.tolist()` 同步、去掉在线列缓存写后即焚与 `wideSimdReplay`；
  5. `omega_core.py` 删掉 `has_materials.any().item()` 同步、`SymbolicAstEncoder` 仅编码批内活跃卡（或分桶），`hl_gauss_targets` 强制 FP32。
- **C# 吞吐与搜索核心**：
  6. `OmegaInference.cs` 删除 `_bulkAdmission` 串行锁，合并 `batch >= 4` 到统一合批队列；
  7. `OmegaTrainingPipeline.cs` 解除 16 线程上限（CUDA 下 64 线程）、单 CUDA 进程共享多模型、Stage 4 升至 `w=5, d=4`、Stage 5 保留 15% BC 回放并开启 WDL 温度校准；
  8. Stage 5 与 Gate-5A 切换至 **`OmegaHistoryPilot` 多步树搜索**（替代 1-ply `GumbelSearchPilot`），并补齐节点哈希与尾局补脸修复。
- **里程碑**：跑一轮完整 Stage 4 + Stage 5 冒烟，验证 **Epoch 不再第 2 轮早停、Stage 5 裸网不倒退、`ReshadowZero` 对集束教师显著突破 50%+**。

### Phase 1：V5 干净契约 + 架构提上限（2–3 天，突破棋力天花板）
1. 一次性清理 `omega_core.py` / C# 旧版本兼容包袱，切到 **V5 契约**：
   - 编码补齐 `isActivePlayer`、`oppAvailPp`、`oppSuperEvo`、已知暗手攻血费、`EngageAmulet` 状态、`PendingChoice` 精准分支与多选前缀、默认关闭换牌启发式；
   - 协议统一为单一 SoA `OMG9`（支持 `OverrideDeckPosterior` 走 CUDA Graph）。
2. 网络结构升级：`6 层 256d` 主干、`x[:,1]` 接入值头与策略上下文、`ActionSetBlock` 2 层 + 双向关系偏置 + RMSNorm、残差化特权 Critic（带动态手牌标量与 `DeckAttentionPool`）、暗手槽 1 层 Self-Attention。
3. 课程训练统一 Mulligan 逐槽条件监督；PPO 复用冻结旧快照 logits 算 `magnet_kl`（省 40% 时间）；重分析取消 `4×` 脉冲放大改为均匀混批。
- **里程碑**：正式跑通 **Stage 4 → Stage 5 → 20 轮在线 PPO 冲刺**，冲击 **Gate-4B ≥ 85%、Gate-5A ≥ 65%**。

### Phase 2：长程联赛强化（待 Phase 1 稳定涨分后再开）
1. 启用修复后的 PFSP（无 0.5 衰减、仅晋升后入池、粗粒度职业补弱）+ 持久化残局池（高复用优先淘汰）；
2. 开启异步 GPU Exploiter（仅在双卡或轮间交替时启用）；
3. 视 Elo 平台期决定是否做单次高质量快照池蒸馏（已修复槽位梯度消失与 FP16 截断）与模型扩容。
