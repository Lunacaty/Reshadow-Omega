# 239 · Reshadow-Omega 强化学习系统多维度代码审阅与满分演进方案

> **审阅范围**：基于当前工作树（`RNETv215` / `OTRAJ007` / `64×40` 实体 / `20` 维动作）对 Python 训练侧（`tools/reshadow_omega/`）与 C# 编码/搜索/采集侧（`tools/decksearch/Omega/`）进行独立架构与代码逻辑审阅。  
> **核心目标**：以**提升强化学习训练效果与棋力上限**为唯一第一性原则，给出多维度量化评分、代码级缺陷定位，以及各维度达到 **10/10 满分** 的具体工程与算法落地方案。

---

## 一、多维度综合评分总览

| 序号 | 评估维度 | 当前评分 | 权重 | 核心现状评价 | 距离满分的最大瓶颈 |
|---|---|---:|---:|---|---|
| **D1** | 神经网络表征与零样本 AST 架构 | **8.2 / 10** | 15% | V3 主干（AdaLN + QK-Norm + SwiGLU + 动态 K 动作注意力）现代化程度高，C#/PyTorch 逐算子对齐 | AST 树结构偏置未贯通 2 层 Transformer、元数据晚融合、动作头缺 FFN 与无目标槽位混叠、编码器残留人工启发式偏置 |
| **D2** | 非完全信息信念建模 | **7.4 / 10** | 15% | 合法构筑掩码 + `IsOriginFromDeck` 过滤 + 16 维暗手读牌特征 + OTRAJ007 槽位监督，防泄露严谨 | `bel_deck` 纯 ID 索引无法零样本泛化新卡、信念网缺失场面/历史时序输入、暗手多槽独立 Softmax 无互斥约束、课程/PPO 损失口径漂移 |
| **D3** | 在线 RL 与 PPO 算法核心逻辑 | **7.3 / 10** | 20% | 阻塞式比率门禁 + 联合换牌/前缀多选精确回放 + 特权 Critic + EMA 磁体 KL + 双向 KL-LR 控制 | `train_omega.py` 漏传 `true_slots` 致特权交叉注意力冷启动、TD-WDL 软目标自举偏置与压制平局、`intraTurnLambda=0.85` 截断连招信用分配、`id_residual` L2 正则量级失效、缺 Dual-Clip 与 Critic 预热 |
| **D4** | 课程学习、优化器与蒸馏工艺 | **7.9 / 10** | 10% | BC→DAgger→Gumbel R-NaD 三段冷启动 + `HybridMuonAdamW` + `ModelEma` + 快照池蒸馏 | 晋升失败回滚模型时未回滚 `ppo_trainer_state.pt`、每轮在陈旧 Stage 5 轨迹上改写 `wdl_out` 破坏动量、Muon 分组误收输入投影与融合 QKV、蒸馏缺槽位/特权头与 AMP 一致性 |
| **D5** | 搜索算法与搜索-训练协同 | **7.6 / 10** | 10% | Gumbel Sequential Halving + CRN + Completed-Q + 双向历史树 + 置换表 | 敌方节点按私有手牌哈希分叉导致跨世界统计碎片化、敌方贪心收尾同步单推破坏 Wave Batching、默认树深 3 截断连招、路径 A（搜索）与路径 B（在线 PPO）割裂 |
| **D6** | 自博弈生态、PFSP 联赛与样本效率 | **7.5 / 10** | 10% | 分层 PFSP + 焦灼残局池逆频加权 + 四局配对块 | 默认每轮 80 局信号被 84 副牌方差淹没且评估开销倒挂 2.8×、焦灼池跨轮不持久化且未做同盘面镜像配对、PFSP 缺按克制矩阵定向采样与 Exploiter |
| **D7** | 跨语言推理吞吐与数据管线 | **8.3 / 10** | 10% | 纯 C# AVX2 SIMD + 零 LOH CUDA Graph 守护进程 + 列式缓存双缓冲 + 原子断点 | 在线 PPO 采集硬编码 CPU SIMD 无法接入 CUDA 批推理、采集与训练完全串行致 GPU/CPU 交替闲置、`evPublic/evPrivileged` 遥测键名错误恒报 `0.0` |
| **D8** | 评估体系、防泄露与构筑生态协同 | **8.6 / 10** | 10% | 战争迷雾契约测试 + 10 卡/2 联动物理隔离 + 去文件名内容哈希切分 + 反对称代理与 72/28 生态 | 构筑代理（CMA-MAE）与策略 PPO 尚未闭环协同演化、固定 56 块晋升赛低效（缺 SPRT 序贯检验） |
| **总评** | **加权综合得分** | **7.79 / 10** | **100%** | **工程纪律与防泄露基础设施已达顶级研究原型水准，当前制约棋力跃升的核心矛盾在于若干隐蔽的训练信号损耗 Bug 与在线 RL 样本/架构瓶颈。** | 修复 7 处 P0 代码缺陷 + 补齐架构/算法/异步采集三大拼图后可冲击 **9.5~10.0** |

---

## 二、立即修复清单：直接损害训练效果的代码级缺陷（P0/P1 Bugs）

在引入任何新算法之前，以下 10 处已在代码中实锤的逻辑缺陷正在直接稀释梯度信号、引入估计偏差或破坏跨轮训练稳定性，建议按优先级最先修复：

### Bug 1 [P0]：`train_omega.py` 训练特权 Critic 时漏传 `true_slots`，导致 PPO 首轮特权交叉注意力冷启动
- **代码定位**：`tools/reshadow_omega/train_omega.py:614, 716` vs `tools/reshadow_omega/omega_core.py:522-547`
- **根因分析**：
  `train_omega.py:614` 已将 `true_slots = batch_tensor("true_slot_cards", np.int64)` 搬上 GPU，但在 `716` 行调用时写成了：
  ```python
  priv_logits = model.compute_privileged_wdl(true_hid_bag)  # 漏传 true_slots！
  ```
  而在 `omega_core.py:522-547` 中，当 `true_slot_cards is None` 时，`hand_cnt` 恒为 0，`kv` 退化为单 Token `deck_sem`，**`priv_cross_attn` 在整个 Stage 4-BC / DAgger / Stage 5 课程期间从未见过任何对手暗手 Token**。当进入 `train_policy_ppo.py` 第 1 轮时，`compute_privileged_values` 立即传入 `true_slot_cards`，用未经训练的 `priv_cross_attn` 产出 `V_priv` 去算首轮 GAE 优势，反而注入额外方差。
- **修复方案**：
  1. `train_omega.py:716` 改为 `priv_logits = model.compute_privileged_wdl(true_hid_bag, true_slots)`；
  2. 在 `train_policy_ppo.py` 第 1 轮（或检测到 `priv_wdl_head` 解释方差低于 `public` 时），先执行 1~2 epoch 的**冻结主干 Critic Warmup**，再计算 `V_priv` 用于 GAE。

### Bug 2 [P0]：`td_wdl_alpha` 混合 TD(λ)-WDL 软目标把特权自举误差注入公开 Critic 且系统性压制平局概率
- **代码定位**：`tools/reshadow_omega/train_policy_ppo.py:1131-1149`
- **根因分析**：
  当 `advantageBaseline == "privileged"` 时，`ret_b = gae + V_priv`。随后代码将 `wdl_soft_tgt = 0.6 * term_oh + 0.4 * [1 - td_v, 0, td_v]` **同时**用作公开头 `wdl_logits` 与特权头 `priv_wdl_logits` 的监督目标：
  1. **特权方差泄露与自举偏置**：`priv_wdl_head` 用自己的旧预测 `V_priv` 构造目标去监督自己（且无 Target Network 隔离），同时把含对手暗牌信息的单局特权回报灌入公开头 `wdl_head`；
  2. **平局概率归零偏置**：`td_soft` 中间位恒为 `0.0`，平局样本目标被强行压低 40%，破坏三分类校准。
- **修复方案**：
  1. 公开 `wdl_head` 必须用**纯终局真实 WDL**（或由**冻结 EMA 公开头**算出的独立公开 TD(λ) 三分类软分布 `P_ema(W,D,L)`），绝不混入 `V_priv` 标量；
  2. 若保留 TD(λ) 降方差，应改为**三分类向量 TD(λ)**：
     $$y_t^{\text{WDL}} = (1-\lambda)\sum_{k=1}^{T-t-1} \lambda^{k-1} \hat{p}_{\text{EMA}}(s_{t+k}) + \lambda^{T-t-1} e_{\text{term}}$$
     以冻结 `ema.shadow` 的三分类概率向量做自举，既保留 Draw 分量，又切断同网自举震荡。

### Bug 3 [P0]：`intraTurnLambda = 0.85` 截断单回合多步连招信用分配（且与 README 契约矛盾）
- **代码定位**：`tools/reshadow_omega/train_policy_ppo.py:638-643, 1454`；`tools/reshadow_omega/run_v2_ppo_sprint.py:210`
- **根因分析**：
  影之诗单回合常包含 5~10 个连续动作（过牌→拍随从→进化→解守护→直伤→打脸→结束回合）。当前默认 `intraTurnLambda = 0.85` 使同回合第 1 步只接收到第 10 步斩杀/铺场收益的 $0.85^9 \approx 23\%$，其余 77% 依赖连招中途尚未结算完毕的中间态 Critic $V(s_2)$，直接削弱了多步配合（如先过牌再打抉择、先破膜再打脸）的策略梯度。同时 README 第 165 行声称“默认同回合的折扣和迹系数均为 1”，代码与文档脱节。
- **修复方案**：
  将 `train_policy_ppo.py:1454` 与 `run_v2_ppo_sprint.py:210` 的默认 `intraTurnLambda` 改为 **`1.0`**（同回合内精确无损信用回传，仅在跨回合边界施加 `gamma=1.0, gae_lambda=0.95`）。

### Bug 4 [P0]：`run_v2_ppo_sprint.py` 晋升失败回滚权重时未回滚 `ppo_trainer_state.pt`
- **代码定位**：`tools/reshadow_omega/run_v2_ppo_sprint.py:177, 245-248`
- **根因分析**：
  `train_policy_ppo.py` 训练结束即覆写 `ppo_trainer_state.pt`（含 Muon/Adam 动量与慢速 EMA 磁体）。若随后的晋升赛未通过，`cur_pt` 回退至上一代，但 `ppo_trainer_state.pt` 仍停留在**被淘汰候选者**的动量与 EMA 上，下一轮加载后造成权重与优化器状态错配。
- **修复方案**：
  每轮先写入临时状态 `iter{it}_ppo/trainer_state_cand.pt`，**仅在晋升通过后**才原子替换全局 `ppo_trainer_state.pt`；若晋升失败，可顺带衰减下一轮 `lr_scale *= 0.7` 或提高 `magnet_kl`。

### Bug 5 [P0]：`run_v2_ppo_sprint.py` 每轮 PPO 后在陈旧 Stage 5 离线轨迹上执行 WDL 温度缩放
- **代码定位**：`tools/reshadow_omega/run_v2_ppo_sprint.py:91-95, 226`
- **根因分析**：
  每轮 PPO 结束后都调用 `calibrate_checkpoint_file(..., val_trajs, ...)`，直接执行 `model.wdl_out.weight.div_(best_t)`。这带来双重伤害：
  1. `val_trajs` 是 PPO 之前的静态 Stage 5 Gumbel 轨迹，随 PPO 策略漂移，该校准目标已过时；
  2. 在每轮之间外部放缩 `wdl_out` 参数，而 `ppo_trainer_state.pt` 里 AdamW 对 `wdl_out` 的一阶/二阶矩并未同步缩放，导致下一轮 `wdl_out` 有效学习率突变。
- **修复方案**：
  1. **PPO 迭代循环内部严禁修改 `wdl_out` 权重**：直接以 `rawPt` 导出 `rnet` 推进下一轮（`wdl_out` 仅用于 Critic/搜索，且纯在线采集 `simulations=0` 时不影响采样策略）；
  2. 仅在最终交付/搜索部署前，使用**最新在线自博弈验证轨迹（`cal_fit`）**做一次性独立温度校准（或保留只读 `temperature` 标量于导出元数据，不污染训练态权重）。

### Bug 6 [P0]：`id_residual_l2_coef = 1e-4` 因 `.mean()` 稀释约 60,000 倍而实际上失效
- **代码定位**：`tools/reshadow_omega/train_policy_ppo.py:1205-1209`
- **根因分析**：
  `model.ast_enc.id_residual.pow(2).mean()` 对 `[num_cards, d_model]`（约 `300 × 192 = 57,600` 个元素）求均值，乘以 `1e-4` 后每个元素的正则梯度仅为 $2 \times 10^{-4} / 57600 \cdot w \approx 3.5 \times 10^{-9} w$，比权重衰减（`1e-2`）还小 6 个数量级，根本起不到防 ID 过拟合作用。
- **修复方案**：
  改为按批次实际出现的卡或按单卡 L2 范数均值计算：`id_residual.pow(2).sum(dim=-1).mean()`（仅除以 `num_cards`，并配合 `id_residual_l2_coef = 1e-3 ~ 5e-3`），或直接将 `id_residual` 单独放入 AdamW 高权重衰减分组（`weight_decay = 0.05`）。

### Bug 7 [P1]：`run_v2_ppo_sprint.py` 遥测键路径错误，`evPublic / evPrivileged` 恒为 `0.0`
- **代码定位**：`tools/reshadow_omega/run_v2_ppo_sprint.py:250-252` vs `tools/reshadow_omega/train_policy_ppo.py:1344-1360`
- **根因分析**：
  `summarize_advantage` 返回按阶段分组的嵌套字典 `{0: {"explainedVariance": ...}, 1: ..., 2: ...}`（JSON 序列化后键为 `"0"/"1"/"2"`），而 `run_v2_ppo_sprint.py:251` 读取顶层 `.get("explainedVariance", 0.0)`，导致整个冲刺报告中 Critic 解释方差增益监控完全失明。
- **修复方案**：
  在 `summarize_advantage` 中增加 `"all"` 汇总键（按决策数加权），并在 `run_v2_ppo_sprint.py` 中分别读取 `"all"` 与主阶段 `"0"` 的 `explainedVariance`。

### Bug 8 [P1]：`target_kl` 早停使用累计均值而非滑动窗口 KL
- **代码定位**：`tools/reshadow_omega/train_policy_ppo.py:1315-1318`
- **根因分析**：
  `mean_kl = totals["approx_kl"] / batches` 从第 1 批开始平均。若前半 epoch KL=0.005、后半 epoch 飙升至 0.12，累计均值仍低于 `0.05`，无法及时阻断策略崩溃。
- **修复方案**：
  直接用已维护的滑动均值 `ema_kl_val`（`0.7 * ema + 0.3 * cur`，且 `batches >= 4`）触发早停，与自适应 LR 刹车共享同一实时 KL 指标。

### Bug 9 [P1]：`HybridMuonAdamW` 将 `ast_enc.meta_proj` 与融合 `qkv.weight` 纳入高学习率 Muon
- **代码定位**：`tools/reshadow_omega/omega_optim.py:111-126`
- **根因分析**：
  1. `ast_enc.meta_proj.weight` 形状为 `[d_model, 17]`，满足 `min(shape) >= 8`，未被排除在输入投影之外，导致 17 维卡面基础属性投影承受 10~16× 的 Muon 学习率；
  2. `qkv.weight` 是 `[3*d_model, d_model]` 拼接矩阵，对整块做 Newton-Schulz 正交化会耦合 Q、K、V 的奇异值谱。
- **修复方案**：
  1. 在 `is_emb_or_head` 中补充排除 `ast_enc.meta_proj.`、`ast_enc.val_proj.`、`ast_enc.ast_pool_proj.`；
  2. 在 `Muon.step()` 中对 `qkv.weight`（或标记 `is_qkv=True` 的参数）按 `chunk(3, dim=0)` 分别做 Newton-Schulz 正交化再拼接。

### Bug 10 [P1]：`distill_snapshot_pool.py` 蒸馏路径存在 4 处训练缺陷
- **代码定位**：`tools/reshadow_omega/distill_snapshot_pool.py:112, 119, 318, 356-373`
- **缺陷**：
  1. `bel_loss = F.smooth_l1_loss(student_deck, target_deck)` 未乘合法构筑掩码，约 85% 零列稀释信念蒸馏梯度；
  2. 完全不蒸馏 `slot_logits` 与 `priv_wdl_head`，若在蒸馏后继续 PPO，暗手槽位与特权头失配；
  3. `special` 分支（`distill_multipage_decision`）未包 `autocast` 与 `GradScaler`，FP16 模式下与 `single` 分支混用同一优化器存在缩放不一致；
  4. 无 Cosine LR 调度，且 `training_mode=True` 在仅 2 epoch 蒸馏中开启 30% Card-ID Dropout。
- **修复方案**：
  统一 `single` 与 `special` 的 `autocast + scaler` 路径；给 `bel_loss` 施加 `constructible_mask`；增加 `slot_logits` KL 蒸馏与 `priv_wdl_head` 软目标蒸馏；蒸馏时关闭 `id_dropout`（或降至 `0.1`）并加入 Cosine LR 退火。

---

## 三、分维度满分演进方案（从 7.8 迈向 10.0）

以下按 8 个维度逐一给出**架构级与算法级的具体升级方案**，每项均附带实现落点与可量化验收标准。

---

### 维度 1：神经网络表征与零样本 AST 架构（8.2 → 10.0）

#### 1.1 让树结构偏置贯通整个 `SymbolicAstEncoder`，并实现元数据早融合
- **现状痛点**（`omega_core.py:198-225`）：`tree_qkv` 仅在入口施加一次 `0.25` 门控残差，随后的 2 层 `nn.TransformerEncoder` 既无位置编码又无树边偏置；`card_meta` 在池化后才相加，导致 AST 内部无法感知卡牌自身费用/攻血。
- **具体方案**：
  1. **Tree-Bias 注入每一层 AST Transformer**：用自定义 `TreeTransformerLayer`（Pre-RMSNorm + QK-Norm + SwiGLU + 每层复用 `tree_rel_depth_bias + tree_edge_bias`）替换 `nn.TransformerEncoderLayer`。额外增加**先序相对位置偏置** `rel_pos_bias(clamp(i - j, -16, 16))`（区分同一效果块内连续语句的先后顺序，如“先抽 2 张再弃 1 张” vs “先弃 1 张再抽 2 张”）。
  2. **元数据早融合（Meta-Conditioned AST）**：将 `meta_proj(card_meta)` 作为第 0 个虚拟 `[CARD_META]` 根节点拼入 AST 序列（与所有 AST 节点建立双向注意力），并经由轻量 AdaLN 调制 AST 层。这样“造成等同于自身攻击力的伤害”等 AST 节点在编码期就能直接结合自身攻血与费用。
  3. **零推理开销**：以上升级全部在导出 `RNET` 时离线烘焙为 `[num_cards, d_model]` 静态卡表，**C# 推理耗时增加 0.00 ms**。

#### 1.2 升级策略头：无目标专用嵌入 + 完整 `ActionSetBlock`（Attention + FFN）
- **现状痛点**（`omega_core.py:338-365, 798-807`）：
  1. 无源/无目标动作（`EndTurn`、无指向法术、`StopChoice`）的 `act_src=0` / `act_dst=0` 复用 `[CLS_GLOBAL]`，导致 `s_h * d_h` 双线性项被 `[CLS]^2` 噪声污染；
  2. `ActionSetAttention` 只有一层注意力且无 FFN，难以表达多动作间的非线性组合权衡（如“剩 5 PP 时先打 2 费过牌再决定剩 3 PP 打什么”）。
- **具体方案**：
  1. 在 `score_actions` 中为 `act_src == 0` 和 `act_dst == 0` 分别引入可学习的 `null_src_emb` / `null_dst_emb`（或保留 `src_all[:, 0]` 但仅对 `act_src > 0 & act_dst > 0` 激活双线性项 `(s_h * d_h) * bi_scale`）；
  2. 将 `ActionSetAttention` 升级为完整 1 层（或 2 层）**`ActionSetBlock`**（`Pre-RMSNorm + MHA(QK-Norm) + 残差门控 + Pre-RMSNorm + SwiGLU FFN`），并在 `RNETv216` 中同步镜像至 C# SIMD（`K` 通常为 5~25，额外 FFN 开销 < 5%）。

#### 1.3 为 8 槽公开动作历史增加显式时序位置嵌入，并去偏置化动作特征
- **具体方案**：
  1. 在 `OmegaEncoder.cs` 中将 8 槽历史事件（己方最近 4 步、敌方最近 4 步）的**距今步数**与**距今回合数**写入实体特征固定槽位（或将 `zone=11/12` 细分为带 recency 索引的 embedding），让主干明确区分“刚打出的连击前置牌”与“3 回合前的铺垫牌”；
  2. 逐步剔除 `OmegaEncoder.cs:336-358` 与 `594-601` 中基于人工规则的 `retention`、`keepCurveSignal`、`keepSynergySignal` 主观加减分，改为纯粹的**客观确定性事实特征**（如 `effectiveCost`, `remPP`, `handComboCount`, `isDuplicateInHand`, `deckAvgCost`, `exactLethalFlag`, `wardClearFlag`），避免人工先验锁死高阶 RL 的策略天花板。

---

### 维度 2：非完全信息信念建模（7.4 → 10.0）

#### 2.1 双通道零样本牌库信念头（AST 双线性主干 + ID 残差）
- **现状痛点**（`omega_core.py:452-454, 606`）：`bel_deck = nn.Linear(d_model, num_cards)` 对新卡包/留出卡完全零权重，无法做零样本读牌。
- **具体方案**：
  将 `deck_post_logits` 升级为：
  $$\text{deck\_post\_logits} = \frac{1}{\sqrt{d}} \big(W_{\text{bel\_q}} \cdot \text{bel\_h}\big) \cdot \text{ast\_only\_emb}^\top + \text{bel\_deck\_id}(\text{bel\_h})$$
  其中 `bel_deck_id` 在训练期施加与 `id_residual` 相同的 30% Dropout（并在留出卡/新卡上清零）。由此，即使面对从未见过的新卡，只要知道对手职业与已打出的 AST 风格（如快攻/增幅/土印），信念网就能直接通过 AST 语义相似度推断新卡的携带概率。

#### 2.2 信念网络接入场面/历史摘要，并引入暗手跨槽位竞争（Slot-to-Slot Attention + Sinkhorn 软约束）
- **现状痛点**：
  1. `OpponentBeliefNet` 仅以平坦 `obs_opp_bag` 和 `[CLS]` 为输入，看不到对手历史出牌节奏与当前场面结构；
  2. 多个暗手槽位各自独立做 Softmax，可能同时把 5 张暗手都高置信度预测为同一张仅剩 1 张的卡。
- **具体方案**：
  1. **轻量两段式信念（Backbone-Informed Belief）或历史池化输入**：将对手 4 槽公开出牌历史与对手场面随从的 `ast_only_emb` 按费用/回合加权池化后注入 `bel_obs_v`，让信念网区分“对手 T1 拍 1 费快攻”与“对手 T6 才打出该卡”；
  2. **暗手槽位互注意力 + 剩余张数软归一**：对 `[B, H_opp, D]` 的暗手槽位查询 `slot_q` 施加 1 层极轻量 `MultiheadAttention`（`H_opp ≤ 9`，计算量几乎可忽略），并执行 2 步可微 **Sinkhorn / 剩余张数上限归一化**：
     $$\sum_{h=1}^{H_{\text{opp}}} P(\text{slot}_h = c) \le \text{deck\_posterior}_c$$
     使暗手多槽预测在概率结构上自动满足“同卡总期望张数不超过牌库剩余上限”。

#### 2.3 统一课程训练与 PPO 的信念损失口径，消除 `0.02` 硬阈值断层
- **具体方案**：
  1. 将 `train_omega.py:665` 与 `train_policy_ppo.py:1184` 统一为完全一致的 `Focal-BCE` 或 `pos_weight=2.0` 的 Masked BCE；
  2. 用平滑温度截断替代 `deck_posterior >= 0.02` 的硬开关（例如 `prior_log = log(deck_posterior + 1e-4)` 仅用 `constructible_mask` 屏蔽非法列，不再用 `0.02` 硬归零），保证训练期 `slot_logits` 与推理期 `slot_probs` 100% 同口径。

---

### 维度 3：在线 RL 与 PPO 算法核心逻辑（7.3 → 10.0）

#### 3.1 修复信用分配与 Critic 训练契约（立即提升 PPO 稳定度）
1. **同回合无损信用分配**：设 `intraTurnLambda = 1.0`，仅跨回合按 `gamma = 1.0, gae_lambda = 0.95` 衰减；
2. **解耦公开/特权 Critic 训练目标**：
   - `priv_wdl_head` 使用纯终局 WDL（或冻结 EMA 特权头构造的三分类向量 TD(λ)），并在每轮 PPO 开始前若 `EV(priv) < EV(public) + 0.02`，自动执行 1 epoch 冻结主干的 `priv_wdl_head` 预热；
   - `wdl_head` 使用纯终局 WDL（或冻结 EMA 公开头构造的三分类向量 TD(λ)），绝不混入 `V_priv`；
   - 修复 `train_omega.py:716` 传入 `true_slots`，确保冷启动结束时 `priv_cross_attn` 已经过充分预训练。
3. **加入 PPO 价值裁剪（Value Clipping）与梯度权重平衡**：
   - 对 `wdl_loss` 施加 `vf_coef = 0.5`（当前为 `1.0`，在交叉熵梯度量级上盖过 PPO 策略梯度）；
   - 或对共享主干采用 **GradNorm / 梯度裁剪分层**（将 Critic/Aux/Belief 回传至共享主干的梯度范数限制在不超过 Policy 梯度范数的 `1.0×`），防止辅助任务主导主干更新方向。

#### 3.2 引入 Dual-Clip PPO + 熵目标自适应（Auto-Entropy）
- **问题**：影之诗单步合法动作数可达 30~129 个，当 `adv_b < 0` 且小概率动作的 `ratio` 飙升时，标准 PPO `min(r*A, clip(r)*A)` 不会截断 `r > 1 + eps` 的负优势爆炸。
- **具体方案**：
  1. **Dual-Clip PPO**（Ye et al., AAAI 2020）：对负优势样本追加下界裁剪 $c = 3.0$：
     $$L^{\text{dual-clip}} = \begin{cases} \min(r A, \text{clip}(r, 1-\varepsilon, 1+\varepsilon) A), & A \ge 0 \\ \max\big(\min(r A, \text{clip}(r, 1-\varepsilon, 1+\varepsilon) A), \; c \cdot A\big), & A < 0 \end{cases}$$
  2. **按动作数归一化的自适应熵正则（Normalized Target Entropy）**：当前固定 `entropyCoef = 0.006` 对 2 动作局（最大熵 `0.69`）与 60 动作局（最大熵 `4.09`）施加了极不均衡的探索拉力。应改为对归一化熵 $H(\pi) / \ln(\max(2, K_{\text{legal}}))$ 设定目标区间（如 `0.25 → 0.10` 随迭代退火），用拉格朗日乘子 $\alpha$ 自动调节 `entropy_coef`，防止过早策略塌缩或后期探索过散。

#### 3.3 向量化批处理 `special`（换牌 / 抉择 / 宽动作）前向，消除冗余 `encode_state`
- **现状痛点**（`train_policy_ppo.py:1054-1096`）：每个 batch 内遇到换牌、结算抉择或宽动作，都在 Python 循环里逐条重新调用 `encode_state`，导致同一状态算两次主干，GPU 利用率骤降。
- **具体方案**：
  在 `model.encode_state(...)` 主干前向已产出 `x [B, S, D]` 后，直接缓存 `x`：
  - 对于单页结构化决策（所有换牌与绝大多数抉择），**直接复用 `x[local_b_i]`**，把同一 batch 内所有结构化步展开为单个大张量一次性送入 `model.score_actions(...)`，将 `encode_state` 冗余开销降至 **0%**；
  - 对于宽动作多页决策，也直接复用 `x[local_b_i]` 仅拼接动作列调用 `score_actions`。

#### 3.4 解决 PPO 期 `Card-ID Dropout` 缺失导致的零样本退化风险
- **问题**：为保证 `ratio == 1.0`，PPO 硬编码 `apply_id_dropout = False`，长期 PPO 微调后网络可能逐渐把知识从 `ast_only` 迁移到 `id_residual`，削弱对未见新卡的泛化。
- **具体方案**：
  1. 修复 Bug 6（正确的 `id_residual` L2 惩罚）；
  2. 在 PPO 损失中增加 **AST-Consistency 自蒸馏正则**：每 $N$ 步（例如每 4 个 batch）对同一 batch 以 `id_residual = 0`（纯 AST 路径）跑一次轻量前向，施加 `0.05 * KL(sg(pi_full) || pi_ast_only)`。这**完全不影响在线行为比率 `ratio == 1.0`**，同时在整段 PPO 期间持续把策略知识同步压进纯 AST 表征空间！

---

### 维度 4：课程学习、优化器与蒸馏工艺（7.9 → 10.0）

#### 4.1 跨轮持久化与原子回滚机制
- 参见 Bug 4 & Bug 5：将 `trainer_state` 绑定到晋升门禁（仅晋升后覆盖主状态）；移除 PPO 循环内的陈旧离线 `calibrate_checkpoint_file`；为每轮 PPO 内部补充短期线性 Warmup（前 10% step 从 `0.2×LR` 升至 `1.0×LR`）+ Cosine 退火，避免加载新一批轨迹时首几步梯度冲击。

#### 4.2 精修 `HybridMuonAdamW` 分组与权重衰减策略
- 修复 Bug 9（排除 `ast_enc.meta_proj` 等输入投影 + `qkv` 分块正交化）；
- 对 `id_residual` 单独设立高权重衰减分组（`wd = 0.05`），对 `ada_proj` 与 `bi_scale` 设为 `wd = 0.0` 避免零初始化门控被权重衰减拉回 0。

#### 4.3 升级快照池蒸馏为“全头 + 掩码 + 搜索混合”蒸馏
- 修复 Bug 10 的 4 处缺陷；
- 在蒸馏阶段可选混入少量**高搜索预算（`search32/64`）自对弈焦灼局面**（如 20% 比例），用搜索 Completed-Q 目标与多代快照集成目标联合蒸馏，使最终裸网同时获得“多代集成去方差”与“深搜策略突破”双重增益。

---

### 维度 5：搜索算法与搜索-训练协同（7.6 → 10.0）

#### 5.1 修复敌方信息集分叉与深度截断，实现真正的高效 IS-MCTS
- **现状痛点**（`OmegaHistoryPilot.cs:83, 386-445`）：
  1. 敌方节点用敌方私有手牌编码计算 `nodeHash`，导致不同决定化世界无法共享敌方子树；
  2. `_maxSearchDepth = 3` 在 5~8 动作的复杂回合中根本搜不到回合结束；
  3. 敌方回合贪心收尾循环内部逐条同步推理，摧毁 Wave Batching。
- **具体方案**：
  1. **公开历史树键（Public-History / Information-Set Key）**：敌方节点的子节点键只使用**公开可观察事件哈希**（出牌、攻击目标、场面/血量变化），不混入敌方未公开手牌；对每个节点按**当前决定化世界的合法动作交集**做 Masked PUCT（标准 SO-ISMCTS / MO-ISMCTS 范式），彻底恢复跨世界统计复用；
  2. **按“回合内动作不计深度 / 或动态深度上限 8”展开**：将 `_maxSearchDepth` 提升至 `6~8`（或以“最多跨越 1 次回合切换”为深度预算），保证单回合多步连招完整搜到 `EndTurn`；
  3. **全异步波次化敌方展开**：将敌方贪心收尾移出同步循环，纳入外层 `waveSize` 统一 `EvaluateBatchAsync` 状态机（维护每个仿真槽位的状态机 `RunningOwn / RunningEnemy / Done`），使整波仿真 100% 批处理提交给 GPU。

#### 5.2 打通路径 A（搜索）与路径 B（在线 PPO）：引入 **Reanalyze / Search-Guided PPO**
- **核心洞察**：在 7 职业非完全信息卡牌中，纯 0-搜索 PPO 方差极高（尤其在 80~320 局规模下），而纯离线 Gumbel 蒸馏又有策略滞后。将两者融合可获得 **1+1 > 2** 的样本效率：
  1. **高频低成本 PPO 主干**：在线采集 `simulations = 0`（批量化 GPU 推理，单轮 640~1,280 局）快速推进策略与 Critic；
  2. **定期 Reanalyze 搜索锚点注入**：每 2~3 轮 PPO，对焦灼残局池中抽出的 1,000~2,000 个关键 T5~T9 状态运行轻量 `Gumbel-IS-MCTS (N=16~32)`，生成高质量 Completed-Q 改进分布 $\pi_{\text{search}}$ 与低方差估值 $v_{\text{search}}$，在 PPO 训练中以 `0.15~0.25` 权重作为**辅助策略蒸馏 + 价值监督项**注入：
     $$\mathcal{L}_{\text{total}} = \mathcal{L}_{\text{PPO}} + \lambda_{\text{reanalyze}} \cdot \text{KL}(\pi_{\text{search}} \parallel \pi_\theta) + \dots$$
  这在 MuZero Reanalyze / AlphaZero-PPO 实践中被证明可将达到同等 Elo 所需的自博弈局数缩减 **3~5 倍**。

---

### 维度 6：自博弈生态、PFSP 联赛与样本效率（7.5 → 10.0）

#### 6.1 提升单轮有效样本量与信噪比（解决“80 局方差淹没梯度”与“评估倒挂”）
- **现状问题**：`--games-per-iter 80` 平均每副牌仅打 ~1 局，28 个职业对阵格每格仅 ~2.8 局，梯度噪声极大；同时每轮跑 224 局晋升赛，评估耗时是训练采集的 2.8 倍。
- **具体方案**：
  1. 将单轮 PPO 采集规模提升至 **512~1,024 局**（配合 D7 的 GPU 批推理采集，总耗时反而比现在 CPU 80 局更快），覆盖所有 28 个职业格每格 18~36 局；
  2. 对 224 局固定晋升赛改为 **成对 SPRT（序贯概率比检验）**（详见 D8.2），每 16 局（4 块）早检一次，明显变强/变弱在 48~96 局内即可定论，把 70% 算力还给训练本身。

#### 6.2 跨轮持久化焦灼残局池 + 同盘面镜像配对续局（Variance Reduction）
- **现状痛点**（`OmegaOnPolicyTrajectory.cs:293, 364-386`）：每轮新建空 `OmegaCloseStatePool`，前 16 局无续局、后 64 局反复抽少量相同快照，且续局未做席位镜像。
- **具体方案**：
  1. **跨轮持久化环形残局池**（保留最近 2~3 轮的 2,048 个焦灼状态，序列化轻量状态快照或动作前缀种子），第 1 局起即可均匀采样；
  2. **同盘面镜像配对续局（Paired Antithetic Resumption）**：每次从残局池抽中一个快照 $s_{\text{mid}}$，安排 **2 局配对**：局 A 由 `main` 执 seat 0、`opp` 执 seat 1；局 B 在**完全相同的 $s_{\text{mid}}$ 和相同的牌库洗牌种子下**互换席位（`main` 执 seat 1、`opp` 执 seat 0）。在 PPO 中，这两局的终局结果天然构成**零偏差反方差对照（Antithetic Variates）**，可显著降低非对称牌组/起手运气的优势估计方差！

#### 6.3 职业克制矩阵定向采样 + 主体/克制者（Main + Exploiter）联赛
- **具体方案**：
  1. `PfspLeague` 已经维护了按 `(learnerClan, opponentClan, first)` 分层的 `strata`（`pfsp_league.py:103`），目前仅用于算对手权重，**尚未回传给采集器指导牌组对阵抽样**！建议导出 `matchup_weights.json`，在 `CollectRealSelfPlay` 中以 50% 均匀覆盖 + 50% 逆胜率加权抽样弱势职业对阵格，精准补短板；
  2. 在联赛中增加 1~2 个轻量的 **League Exploiter**（定期从当前主模型分叉，冻结其余所有对手、仅针对当前主模型跑 2 轮高 LR PPO 专找策略漏洞，再注册进 PFSP 对手池迫使主模型修补漏洞），打破自博弈局部纳什均衡停滞。

---

### 维度 7：跨语言推理吞吐与数据管线（8.3 → 10.0）

#### 7.1 为在线 PPO 采集接入异步批量 CUDA Graph 守护进程
- **现状痛点**（`OmegaOnPolicyTrajectory.cs:257`）：`CollectRealSelfPlay` 硬编码 `new NativeSimdInferencer(...)`，在 CPU 上以 batch=1 串行推理，成为扩大模型规模（`d=256, L=6`）和扩大每轮局数（512~1024 局）的最大卡点。
- **具体方案**：
  1. 给 `--omega-collect-onpolicy` 增加 `--cuda-port`（或共享 `CudaDaemonInferencer`）参数，支持通过现有异步零 LOH `OMG2/3/4` 协议将 16~32 个并发对局协程的决策请求动态微批（Dynamic Micro-Batching，聚合窗口 `0.5~1.5 ms` 或满 16/32 条即发）送入 GPU CUDA Graph 守护进程；
  2. **数值一致性保证**：在采集器启动前用 8 条样本自动校验 `CUDA Daemon` vs `PyTorch fp32` 比率误差 `< 1e-4`（FP16 时 `< 5e-3`），确保 `verify_ppo_ratio_unity` 门禁 100% 通过。

#### 7.2 异步 Actor-Learner 流水线（消除 GPU/CPU 交替闲置）
- **现状痛点**：`run_v2_ppo_sprint.py` 串行执行 `Collect(CPU) -> Train(GPU) -> Eval(CPU)`，硬件利用率不足 50%。
- **具体方案**：
  引入 **1-Step Lag 异步双工流水线**（或利用已有 `gpu_timeslice.py`）：
  - 在 `Train(iter k)` 跑完导出 `iter_k.rnet` 后，立刻后台启动 `Eval(iter k)`（CPU SIMD）与 `Collect(iter k+1)` 并行，或者在多卡/强 CPU 机器上采用 **IMPALA / V-Trace 轻度离策略修正**（裁剪重要性权重 $\bar{\rho} = \min(1.0, \pi/\mu)$），允许 Actor 持续产流而 Learner 连续消费，将端到端吞吐提升 **2.0~3.5×**。

---

### 维度 8：评估体系、防泄露与构筑生态协同（8.6 → 10.0）

#### 8.1 用成对 SPRT 替代固定 56 块晋升赛，并维护跨代 Elo 阶梯
- **具体方案**：
  1. 在 `OmegaChallengeStudy` / `run_v2_ppo_sprint.py` 中实现**四局块级配对 SPRT**（$H_0: \Delta \le 0.00$ vs $H_1: \Delta \ge 0.03$，$\alpha = 0.05, \beta = 0.10$，最小 12 块 = 48 局，最大 56 块 = 224 局），每完成 4 块实时计算对数似然比 $LLR$，提前接受或拒绝候选模型；
  2. 固定一组 5~6 个跨越历史强度的 **Anchor Elo 基准池**（Legacy Greedy、Stage 4-DAgger、Stage 5-Gen3、Beam Teacher、历史最优裸网），每 3 轮计算一次统一 **Bradley-Terry Elo 曲线**，让每一项架构或超参改动都有客观、可比的棋力尺标。

#### 8.2 打通构筑代理（CMA-MAE）与策略 RL 的动态协同演化闭环
- **现状痛点**：`rosters.json` 84 副训练牌组静态固定，模型容易对固定 84 副牌表形成隐式记忆，且无法适应 CMA-MAE 演化出的新环境强力构筑。
- **具体方案**：
  建立 **Outer Meta-Evolution Loop（外层构筑-策略协同演化）**：
  1. 每完成 1 轮大型 PPO（如 8~12 迭代），调用 `surrogate_cmamae.py`（传入最新 Omega 检查点的冻结 `ast_only_emb`）在 7 职业中各演化出 2~3 套**新颖高胜率构筑**（严格经过留出卡/留出联动过滤器）；
  2. 用最新模型实测复验，将胜率前 50% 的新构筑按滑动窗口替入 `rosters.json` 的活跃训练池（保留 70% 经典牌组 + 30% 新演化牌组）；
  3. 同步在留出测试牌组上监控泛化胜率，形成“构筑变强逼出更强打法 → 更强打法发掘更优构筑”的正向飞轮。

---

## 四、分阶段实施路线图与验收指标

为避免一次性大改导致难以归因，建议按以下 **3 个里程碑** 推进，每一步均通过固定种子 A/B 对照验证：

| 阶段 | 核心交付内容 | 预计工程量 | 量化验收标准 |
|---|---|---|---|
| **Phase 1：止血与信号修复**（P0/P1 Bugs 全清） | 修复 Bug 1~10（`true_slots` 补传、三分类 EMA TD(λ)、`intraTurnLambda=1.0`、原子回滚 `trainer_state`、移除循环内陈旧温度缩放、修复 `id_residual` L2 与遥测键、Dual-Clip PPO、滑动 KL 早停、向量化 `special` 批处理） | 1~2 天 | 1. `evPrivileged > evPublic` 真实可见且增益 `≥ +0.04`；<br>2. PPO 训练步时降低 `15~25%`；<br>3. 同等 320 局 PPO 预算下，相对原版裸网配对胜率 `≥ +2.5%` |
| **Phase 2：高信噪比规模化与搜索协同**（D3/D5/D6/D7） | 1. 在线采集接入 CUDA Graph 批推理 + 扩至 512 局/轮；<br>2. 跨轮持久化焦灼池 + 同盘面镜像配对续局；<br>3. 公开历史键 IS-MCTS + 波次化敌方展开；<br>4. 成对 SPRT 晋升门禁 + 职业克制格定向采样 + Reanalyze 搜索辅助蒸馏 | 3~5 天 | 1. 单轮 512 局采集耗时 `<` 原 CPU 80 局耗时；<br>2. 448 局留出牌组评测 95% 置信下界稳定 `> 52%`（确认显著棋力提升）；<br>3. 12 道战术残局 `12/12`，公平教师胜率 `≥ 60%` |
| **Phase 3：表征与零样本天花板突破**（D1/D2/D8） | 1. `RNETv216`：全层 Tree-Bias + Meta 早融合 AST、`ActionSetBlock`(Attn+FFN)、无目标 Null Embedding；<br>2. 双通道 AST 零样本 `bel_deck` + 暗手跨槽注意力与剩余张数软归一；<br>3. AST-Consistency PPO 自蒸馏正则；<br>4. CMA-MAE 与 PPO 外层协同演化闭环 | 5~7 天 | 1. 信念 Top-10 召回率提升 `≥ +15%`，且对留出未见卡具备非平凡零样本后验召回；<br>2. Panel C 未见卡完整 AST vs 仅属性/打乱规则胜率差显著扩大；<br>3. 0-搜索裸网 vs Legacy Greedy `≥ 82%`，`search16` vs 符号集束教师 `≥ 68%` |

---

## 五、总结

Reshadow-Omega 已经拥有远超一般同人/研究项目的**工程底座**（严格的战争迷雾物理隔离、跨语言比特级比率回放门禁、零样本留出审计、纯 C# AVX2 与 CUDA Graph 双推理栈）。当前制约训练效果跃升的并非“缺少概念性组件”，而是：
1. **隐蔽的训练信号损耗**（特权交叉注意力在课程期漏传 `true_slots`、TD-WDL 软目标自举与平局压制、`intraTurnLambda=0.85` 截断连招信用、`id_residual` 正则失效、晋升回滚状态错配、每轮陈旧校准破坏动量）；
2. **在线 RL 的信噪比与规模瓶颈**（每轮 80 局 CPU 串行采集被 84 副牌方差淹没，且缺乏同盘面镜像续局与 Reanalyze 搜索协同）；
3. **AST 与信念头的结构上限**（AST 树偏置未贯通深层、`bel_deck` 纯 ID 化、敌方 IS-MCTS 按私有手牌分叉）。

按上述三阶段路线逐一落地，系统将在**训练稳定性、单 GPU 小时 Elo 增速、多步连招精度与新卡包零样本泛化**四个核心维度上实现质的飞跃。
