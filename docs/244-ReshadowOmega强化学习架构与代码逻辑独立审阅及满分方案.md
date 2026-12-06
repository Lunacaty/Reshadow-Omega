# 244 · Reshadow-Omega 强化学习系统多维度代码审阅与满分演进方案

> **审阅范围**：直接基于当前仓库源码（`tools/reshadow_omega/` 与 `tools/decksearch/Omega/`），未参考任何历史审阅文档，从第一性原理独立审查**架构设计、算法逻辑、拖累训练的 Bug、端到端训练/推理吞吐与代码精简度**。
>
> **审阅原则与取舍边界**：
> 1. **只聚焦“让模型更强、收敛更稳、训练更快”**：不增加模型档案库、历史谱系治理、重复性合规校验等“训练成功后才重要”的附属设施。
> 2. **有加必有减**：在补充高 ROI 能力的同时，明确指出哪些死代码、兼容包袱和低收益脚手架应当直接删除或收编，防止项目无限膨胀。

---

## 一、多维度综合评分总览

| 评估维度 | 当前得分 | 核心优势 | 扣分主因（拖累效果/速率的关键短板） |
|---|---:|---|---|
| **1. 神经网络表征与信念建模** | **7.4 / 10** | 符号 AST 零样本范式扎实；AdaLN + QK-Norm + 实体关系偏置 + 动态 K `ActionSetBlock` 方向正确 | 特权 Critic 漏掉 `[CLS_GLOBAL]` 与敌方场面；`EncodeStateOnly` 漏填斩杀特征；`bel_prototypes` 绕过 Card-ID Dropout；`project_slot_capacity` 梯度死区与 `deck_posterior` 未投影；历史/暗手列语义冲突 |
| **2. RL 算法、信用分配与蒸馏** | **7.2 / 10** | SPO + EMA 磁体 KL + 独立特权 Critic + 在线/离线严格隔离思路清晰；Muon+AdamW 分组有效 | 原子回滚重置而非衰减 `kl_lr_scale`；PPO Confident Subsampling 零提速反增方差；`learnability_weights` 依赖实现优势引入选择偏差；`id_residual` 双重衰减导致稀有卡遗忘；快照池蒸馏用 Smooth L1 蒸馏后验且按 batch=1 逐条算特例 |
| **3. 非完全信息搜索与重分析** | **6.8 / 10** | 公共随机数 + 双向 PUCT + 粒子过滤 + 搜索重分析闭环设计完整 | `OmegaHistoryPilot` 敌方节点哈希混入采样暗手导致跨世界 0% 树复用，且敌方仅 1-ply 估值；`OmegaParticleFilter` 合并后算 ESS 触发雪崩式重采样；`OmegaSearchReanalysis` 并发缺锁且仅 8 workers 喂不饱 GPU |
| **4. 自博弈采集、残局池与联赛** | **7.0 / 10** | 64–128 并发异步采集、逆频残局池、PFSP 对手池与 Exploiter 闭环齐备 | 后手方 `AuxTargets`（50% 样本）全部算错为终局血差；镜像自博弈续局 100% 比特级重复；默认 `paired_t` 晋升门禁 Look 1 必败且 56 块需 +5.9% 胜率，饿死 PFSP 与快照池；`--overlap-rollout` 联赛过期且无取消机制 |
| **5. 跨语言推理与端到端吞吐** | **6.5 / 10** | C# AVX2 SIMD + CUDA Graph + 共享内存多模型守护进程底座完善 | `ReservationPerRequest` 按 4096 动作预留（22× 过度预留）卡死并发；`DispatchLoopAsync` 将 250μs 向上取整为 Windows 1–15.6ms 定时停顿；CUDA Graph 12 槽被耗尽；晋升评估纯 CPU SIMD 跑 224 局让 GPU 空转；PPO 存在 4–5 遍冗余全量 FP32 扫描 |
| **6. 架构精简度与复杂度控制** | **6.7 / 10** | 模块边界尚清晰，在线与课程两条路径职责分明 | 维护 8 代 RNET（v211–v218）+ 6 套协议魔数；V4 仍在编码已被置零的 Zone-14 候选和启发式列；`omega_core.py` 混入大量消融脚手架；多处死代码与重复评估循环 |
| **综合加权总分** | **6.93 / 10** | **范式先进、端到端闭环已成** | **暗伤 Bug 直接拖累信噪比，IPC/调度瓶颈吞噬过半算力** |

---

## 二、维度一：神经网络表征与信念建模（7.4 → 10.0）

### 2.1 必须立即修复的训练暗伤 Bug

#### Bug 1.1：V4 特权 Critic 的 16-Query Cross-Attention 漏掉了 `[CLS_GLOBAL]` 和敌方场面
- **代码位置**：`tools/reshadow_omega/omega_core.py:750-760`（`_critic_context`）对照 `tools/decksearch/Omega/OmegaEncoder.cs:1152`。
- **根因**：`_critic_context` 试图用 `visible = valid & ((zones == 0) | (zones == 4) | (zones == 6))` 选中 `[CLS_GLOBAL]`、己方手牌和己方场面，但 `OmegaEncoder.cs:1152` 写入的 `[CLS_GLOBAL]` 的 `zone` 是 **`1f`**（`0f` 仅属于 padding 槽，其 `valid == False`）。因此 `[CLS_GLOBAL]` **永远不会被选中**，同时敌方场面（`zone == 7`）也被遗漏。在空场空手（摸一打一）残局中，`visible` 全为 `False`，特权 Cross-Attention 输出全零。
- **修复方案**：
  ```python
  # omega_core.py: _critic_context
  # zone: 1=[CLS_GLOBAL], 2=[MY_DECK_CTX], 4=own.Hand, 6=own.Board, 7=foe.Board
  visible = valid & ((zones == 1) | (zones == 2) | (zones == 4) | (zones == 6) | (zones == 7))
  ```
  并将 `size` 保持在 `16`（优先保留 `zone ∈ {1, 2}`，再依次取场面与手牌），确保特权 Critic 能结合双方场面与全局血量/PP 去查询对手真实暗手（例如判断对手暗手里的直伤/解场是否构成斩杀或返场）。

#### Bug 1.2：搜索叶节点 `EncodeStateOnly` 丢失斩杀伤害比特征（`feats[38]`），造成训练/搜索分布偏移
- **代码位置**：`OmegaEncoder.cs:271`（`EncodeMainPhasePaginated`）对照 `OmegaEncoder.cs:630-641`（`EncodeStateOnly`）。
- **根因**：训练轨迹与根节点编码均在 `[CLS_GLOBAL]` 的 `feats[38]` 写入“场上明牌可打出的穿墙斩杀伤害比”（范围 `[0, 1.5]`），该特征直接进入 `feat_proj`、`bel_ctx_proj` 和 AdaLN 的 `cond_proj`。但搜索叶节点纯价值估值调用的 `EncodeStateOnly` 只调了 `EncodeCommonTokens`，从未填充 `feats[38]`，导致搜索叶节点永远看到 `0.0` 明牌场攻斩杀比。
- **修复方案**：将 `feats[38]`（明牌斩杀比计算）下沉进 `EncodeCommonTokens`，使 `EncodeMainPhasePaginated` 与 `EncodeStateOnly` 共享同一段逻辑，彻底消除训练与搜索叶估值的输入不一致。

#### Bug 1.3：`bel_prototypes` 绕过 Card-ID Dropout，削弱零样本牌库信念泛化
- **代码位置**：`omega_core.py:830-840`（`encode_state`）。
- **根因**：训练期开启 `use_id_drop=True` 时，`bel_deck.weight` 会以 30% 概率被置零以逼迫 `bel_card_query` 学习 AST 语义信念；但 `bel_prototypes`（`nn.Linear(8, num_cards, bias=False)`，纯卡号查找表）在 L840 被**无条件叠加**，未乘 `keep` 掩码，使网络可以直接用 8 个原型表死记卡号共现而绕过 AST 语义通道。
- **修复方案**：
  ```python
  if self.omega_v4:
      mixture = self.bel_prototype_gate(bel_h).float().softmax(-1)
      proto_logits = self.bel_prototypes(mixture)
      if use_id_drop and self.ast_enc.id_dropout > 0:
          proto_logits = proto_logits * keep.unsqueeze(0)
      deck_post_logits = deck_post_logits + proto_logits
  ```

#### Bug 1.4：`project_slot_capacity` 在 V4 中保护失效且存在梯度抵消，且 `deck_posterior` 未做总张数投影
- **代码位置**：`omega_core.py:649-679, 856, 912-918`；`OmegaInference.cs:1100-1101`。
- **根因**：
  1. `project_deck_posterior` 已写好（L649-657）用于约束 `sum(deck_posterior) <= total_hidden_cap`，但 `encode_state` 从未调用它，中后期对手只剩 10 张暗牌时 `deck_posterior` 之和仍可达 60–100+，导致容量投影形同虚设。
  2. `project_slot_capacity`（L668-671）计算的 `safe_caps = eff_caps.clamp_min(1e-3)` **只在 `rounds == 1` 时生效**，V4 默认 `rounds=3` 完全绕过了该保护；而 C# `ApplySlotCapacity`（L1101）连 `rounds==1` 也没加 `1e-3` clamp，存在双端微差。
  3. 当容量约束触发（`proposed.sum > cap`）时，`projected = proposed * (cap / proposed.sum)` 会让单槽的 `proposed` 分子分母约掉，导致 `bel_slot_feat` 梯度为零而把 `-log(cap)` 反向灌入 `bel_deck`，与 `belief_deck_loss` 冲突；且 `slot_probs.clamp_min(1e-20).log()` 在容量耗尽时落入零梯度死区。
- **修复方案**：
  1. 在 `encode_state` L856 后直接接入轻量的软总容量缩放（按对手剩余总暗牌数 `opp_deck_left + opp_hand_hidden` 归一上限），C# SIMD 侧同步调用 `ProjectDeckPosterior`。
  2. 训练期 `belief_slot_loss` 改为**容量投影前对数概率 `slot_logits`（或 `detach()` 容量缩放因子 `scale = (cap / total).detach()`）做监督**：前向仍保留完整 3 轮容量投影给主干和推理使用，反向不让容量截断杀死 `bel_slot_feat` 的梯度，也不反向污染 `bel_deck`。

#### Bug 1.5：`entity_relation` 注意力偏置存在 Key-0 语义碰撞且缺失核心战斗关键词
- **代码位置**：`omega_core.py:762-775` 与 `OmegaInference.cs:1190-1214`。
- **根因**：
  1. `keys = keys * (board[:, :, None] & board[:, None, :])` 将所有非场面 token 对（占全部注意力对的 >85%）映射到 `key = 0`，同时将“敌我场面间、不可击杀、不能存活、非守护”的劣质随从交换也映射到 `key = 0`，导致 `entity_relation[0]` 语义污染。
  2. `board = (zone == 6) | (zone == 7)` 把护符（Amulet）当成 0/0 随从参与交战关系计算。
  3. `can_kill` / `survives` 忽略了 **必杀（Bane）、圣盾（Barrier）、交战免疫（Immune）与超进化无伤**。
- **修复方案**：
  - 将 `entity_relation` 词表从 16 扩到 **17**（`0` 专用于非随从/非场面连接且强制置零或独立学习，`1..16` 专用于随从对随从关系）；
  - `board` 条件改为 `((zone == 6) | (zone == 7)) & (is_follower > 0.5)`；
  - `can_kill` 纳入 `bane | (damage >= hp)` 且排除目标 `barrier | combat_immune`；`survives` 纳入自身 `barrier | combat_immune | super_evolve_active_turn`。

#### Bug 1.6：共享 `feat_proj` 下历史 Token 与暗手 Token 的列语义错位
- **代码位置**：`OmegaEncoder.cs:1326-1337`（`WriteHistoryTokens`）vs `1471-1482`（`WriteVisibleEntityToken`）。
- **根因**：所有 64 个槽位共用同一个 `nn.Linear(56, d_model)`，但历史出牌 Token 把 `Attack` 写在 `slot[3]`（可见实体 `slot[3]` 是 `costDelta`）、`Life` 写在 `slot[4]`（可见实体是 `Attack`）、`Kind` 写在 `slot[5]`（可见实体是 `Life`），迫使共享线性层在同一维度上兼顾完全无关的物理量。
- **修复方案**：直接对齐 `WriteHistoryTokens` 的特征列索引（`Attack→4, Life→5, IsFollower/Spell/Amulet→7..9, IsEvolved→10, IsSuperEvolved→46`，将 `recency`/`thisTurn` 放入空闲位 `50..51`），零参数成本消除列冲突。

---

### 2.2 达到满分需补充的核心架构能力（有取舍）

1. **补齐高价值全局对局状态与墓地分布（低成本、高收益）**：
   - 在 `[CLS_GLOBAL]` 空闲槽位补入：**本局已进化次数、本局已超进化次数、本回合已出牌数、已使用法术数、已破坏随从数、主战者伤害减免/上限标志**（影之诗 WB 进化轴/法术增幅/死灵协作/直伤职业的核心决策依据）。
   - 墓地摘要不再只取费用最高的 2 个随从并生硬 `0.5*` 加到 `MY_DECK_CTX`，改为编码 **8 维费用桶随从存在掩码（`Reanimate(1..8+)` 精确可见）+ 法术/护符墓地计数**，直接提升唤灵/死灵职业上限。
   - 随从状态区分 **`canAttackLeader`（疾驰/已站场）与 `canAttackFollower`（突进）**，并补入 **`canEngage`（护符启动）** 标志。
2. **修复 `ast_transformer` 丢弃 Meta Root 的信息浪费（`omega_core.py:268`）**：
   - V4 开启 `use_meta_root=True` 后将卡牌元数据拼到位置 0 进 Transformer，却在 L268 直接 `[:, 1:]` 切片丢弃。改为保留位置 0 并直接作为融合向量之一（或拼接进 4-Query 池化），零增参提升多能力卡的费用/身材/关键词绑定精度。
3. **价值头升级为轻量实体注意力池化（Entity Attention Pooling）**：
   - 当前公开 WDL 价值头仅读取 `[x[:, 0], x[:, 2]]`，高度依赖 4 层主干把全场压缩到 Token 0。增加一个 2-Query 轻量注意力池化（仅几千参数，C# SIMD 可直接复现）聚合全场 Token 后拼入 `wdl_hid`，可显著降低残局场面估值方差。
4. **移除换牌阶段残留的硬编码人工启发式（`OmegaEncoder.cs:584-615`）**：
   - V4 已清除主阶段人工启发式，但换牌 `actFeats[5..6]` 默认仍注入硬编码的 `keepCurveSignal`（例如强行给所有非 2 费随从打 `-0.6`，给终端大哥打 `-1.1`），严重压制跳费/组合技卡组留核心组件的能力。默认置零，改由 AST + `own_deck_bag` 端到端学习。

> **架构取舍（明确不做）**：暂不盲目加深主干（保持 4–6 层）或扩大 `d_model > 256`，也不给 13 种 `act_kind` 分别建独立 MLP（会大幅拖慢 C# SIMD 与动作注意力）；保持单一紧凑主干，把算力留给更多自博弈局数与更准的梯度信号。

---

## 三、维度二：RL 算法、信用分配与蒸馏（7.2 → 10.0）

### 3.1 必须立即修复的算法与训练 Bug

#### Bug 2.1：原子回滚触发后重置 `kl_lr_scale`，导致跨轮死循环震荡
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:2049-2055, 2105`。
- **根因**：当验证集 KL 或 Ratio 越界触发 `atomic_rollback` 时，L2051 执行 `kl_lr_scale = initial_kl_lr_scale` 并写回 `trainer_state.pt`。这意味着一旦当前学习率偏大导致发散回滚，下一轮会用**完全相同的学习率**再次发散回滚。
- **修复方案**：回滚时主动退避学习率：`kl_lr_scale = max(min_kl_lr_scale, initial_kl_lr_scale * 0.5)`，并同步写入 `trainer_state.pt`。

#### Bug 2.2：PPO `Confident Subsampling` 零计算节省却大幅放大梯度方差
- **代码位置**：`train_policy_ppo.py:1105-1120, 1272-1294`。
- **根因**：开启 `confident_keep_prob < 1.0` 时，高置信步（`old_p > 0.92`）仍然完整跑完前向与反向传播，只是把策略损失随机置 `0` 或乘以 `1 / kp`（例如 `kp=0.1` 时放大 10 倍）。既没省一毫秒算力，又用 Horvitz-Thompson 逆概率加权白白把策略和熵梯度方差放大数倍。
- **修复方案**：直接删除随机 IS 重加权，改为 `train_omega.py:649-651` 的**确定性软降权**（`pol_w = torch.where(confident, conf_keep, 1.0)`），或者在构建 minibatch 前真正跳过高置信步的策略打分。前者改动 5 行且方差严格更低。

#### Bug 2.3：`learnability_weights` 的 `critical_mask` 依赖实现优势 `|adv_b| > 1.0`，引入策略梯度选择偏差
- **代码位置**：`train_policy_ppo.py:1263-1270`。
- **根因**：`critical_mask = ... | (adv_b.abs() > 1.0) | ...` 在优势计算完成后按事后实现值 `|A|` 把低权状态（`w ≈ 0.15`）拉回 `1.0`（放大 ~6.7×）。在同一劣势盘面下，偶发神抽/翻盘（`|A| > 1`）比正常输掉的轨迹权重高 6.7 倍，导致梯度期望偏向高方差赌博动作。
- **修复方案**：`critical_mask` **只能依赖状态先验特征**（`own_hp <= 0.4 | foe_hp <= 0.4 | lethal_near | phase_flag != 0`），彻底移除 `(adv_b.abs() > 1.0)`。

#### Bug 2.4：`ast_enc.id_residual` 遭受双重正则，稀有/特定体系卡牌在在线 PPO 中持续遗忘
- **代码位置**：`omega_optim.py:145-146, 165-166` + `train_policy_ppo.py:1351-1355`。
- **根因**：`id_residual` 同时挂了 `5.0 * weight_decay` 的 AdamW 解耦权重衰减和显式 L2 惩罚。AdamW 解耦衰减每步对**整张卡表**生效——哪怕某张卡在本轮 256 局里一次都没出现，它的 `id_residual` 也会被持续缩向零。
- **修复方案**：移除 `adam_card_ids` 的 `5x` 解耦衰减（归入 `adam_nodecay`），只保留按**本批实际出现卡牌掩码**计算的 `id_reg_loss`，防止未出场卡被静默抹平。

#### Bug 2.5：`HybridMuonAdamW` 对独立特权 Critic 的 1D Bias/Norm 错误施加 Weight Decay
- **代码位置**：`omega_optim.py:121-123, 168-170`。
- **根因**：`separate_privileged_critic=True` 时，所有 `priv_cross_attn.*` 和 `priv_wdl_head.*` 参数（含 1D bias 和 RMSNorm/LayerNorm weight）被塞进同一个 `weight_decay=1e-2` 的 AdamW 组。
- **修复方案**：将 `priv_params` 按 `p.ndim >= 2` 拆为 `priv_decay` 与 `priv_nodecay` 两组，并在 `adam_param_count` 中正确计入（或单列 `priv_param_count`）。

#### Bug 2.6：`distill_snapshot_pool.py` 信念蒸馏退化 & `train_omega.py` 1% 平局标签冲突
- **代码位置**：`distill_snapshot_pool.py:109-110`；`train_omega.py:150-152` vs `train_policy_ppo.py:1304`。
- **根因**：
  1. 快照池蒸馏用 `smooth_l1_loss` 对 sigmoid 后的 `deck` 概率在 400+ 张候选卡上取均值，既有 sigmoid 饱和梯度消失，又被 95% 接近 0 的非卡组卡稀释 ~100 倍。
  2. 课程训练 `train_omega.py` 对 WDL 标签做 `0.97 * hard + 0.01` 平滑，强行给胜/负盘面注入 **1% 平局概率**（影之诗实际平局率 `< 0.1%`），转入无平滑的 PPO 时触发价值头分布冲击。
- **修复方案**：
  1. `distill_snapshot_pool.py` 改用 **BCEWithLogitsLoss（对 `deck_post_logits` 和目标 `target_deck / max_rem`，按 `pos_weight=2.0` 或仅在 `target_deck > 0.01` 上加权）**，并同步蒸馏 `slot_probs` 的 KL 散度；
  2. `train_omega.py` 的 WDL 平滑改为**仅在 Win/Loss 两类之间平滑**（`[0.015, 0.0, 0.985]`，Draw 保持 `0` 除非真实平局），消除平局偏置。

#### Bug 2.7：`SearchAdvice` 批次超限 OOM 与温度梯度缩放缺失
- **代码位置**：`search_reanalysis.py:28-34, 50-51`。
- **根因**：`np.array_split(order, min(updates, ...))` 在重分析根节点数超过 `updates * batch_size` 时会静默构造超大 batch 引发 OOM；且 `logits / T` 后计算 `kl_div` 未乘 `T^2`（与 `distill_snapshot_pool.py:107` 不一致）。
- **修复方案**：每个 update 按 `batch_size` 切片上限（多余节点顺延或随机子采样），并补上 `* (self.sampling_temperature ** 2)`。

---

### 3.2 达到满分需补充的核心 RL 机制（有取舍）

1. **特权 Critic 质量自动回退与轻预热（防止冷启动污染 GAE）**：
   - 当前 `train_policy_ppo.py:1935-1937` 无条件相信 `priv_wdl_head` 作为 GAE 基线。在计算 `explained_variance(priv)` 与 `explained_variance(public)` 后，若 `EV(priv) < EV(public) - 0.02`（例如架构升级后首轮），自动退回 `public` 基线或按 `alpha = clamp((EV_priv - EV_pub) / 0.1, 0, 1)` 混合基线，只需 10 行代码即可杜绝烂 Critic 毁掉整轮策略更新。
2. **多步联合决策（换牌/多选）的统一比率门禁口径**：
   - `verify_ppo_ratio_unity`（L1011-1015）对 `approxKl` 除以步数 `k`，却对 `maxAbsRatioErr` 使用未归一化的 `joint_log_ratio`，导致 4 步换牌的漂移灵敏度是主阶段的 4 倍。统一按每步平均对数比 `joint_log_ratio / k` 评估 `ratio_val`，避免换牌轻微变动误触发整轮回滚。
3. **小规模 Off-Policy Replay + V-trace / PopArt 风格的分阶段价值校准**：
   - 当前每轮 256 局只用 1–2 个 epoch 就丢弃，价值头（尤其是 `priv_wdl_head` 与 `bel_deck`）样本利用率偏低。**策略头严格保持纯在线**（防止 off-policy 漂移），但**信念头 + 价值头（public & privileged）可复用最近 2–3 轮的滑动窗口样本**（无需重要性采样，因为信念监督只依赖状态与真实暗手，终局价值在近 2 轮策略接近时方差远小于收益）。这能将信念与特权 Critic 的有效数据量直接扩大 **3×**，且不增加一局采集开销。
4. **自适应探索温度退火（Per-Phase Temperature）**：
   - 当前 `run_v2_ppo_sprint.py` 全程固定 `--temperature 1.0`。建议支持按阶段设置采样温度（例如 `MainPhase=1.0→0.75`，`Mulligan=0.85`，`PendingChoice=0.8`），避免后期在高分盘面被过高的采样温度稀释关键斩杀/护脸决策。

---

## 四、维度三：非完全信息搜索与重分析（6.8 → 10.0）

### 4.1 必须立即修复的搜索与粒子过滤 Bug

#### Bug 3.1：`OmegaHistoryPilot` 双向敌方 PUCT 跨世界 0% 树复用 + 仅 1-ply 敌方回传
- **代码位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:402-416, 455-465, 510-539, 612-617`。
- **根因**（三连环 Bug）：
  1. **敌方暗手泄露进树节点 Key（L455-461）**：在敌方回合节点，代码对 `leafActive != viewer` 编码并调用 `ComputePolicyObservationHash`，而该函数哈希了 `CardIndices` 和 `OwnDeckBag`（此时是**当前随机决定化世界里采样出的敌方暗手和牌库**）。因此不同 `sampleSlot` 算出的 `nodeHash` 全部不同，导致 `curNode.Children.TryGetValue` **次次未命中**，敌方子树跨世界 0% 复用！
  2. **敌方节点只做 1-ply 估值（L615）**：树回传循环明确跳过了 `node.ActiveSeat != viewer`，敌方节点永远收不到深层叶节点的回传值，只用 `opponentSamples` 走一步后的单步估值更新，完全看不到敌方的多牌连招/斩杀。
  3. **失败模拟泄露进 `opponentSamples`（L415, 478-483）**：深度 1 记录的 `opponentSamples` 在深度 2+ 模拟失败（`simFailed=true`）后未清除，仍被当成有效访问计入敌方节点。
- **修复方案**：
  1. 树节点状态哈希改为**严格基于己方视角公开历史与公开场面（Public Information Set Hash）**：敌方节点只哈希“双方公开场面 + 双方血量/PP/EP + 公开出牌历史 + 敌方手牌数”，绝不哈希决定化采样出的敌方暗手/牌库；
  2. 取消 L615 的 `if (node.ActiveSeat != viewer) continue;`，直接用 `1.0 - leafValue`（从敌方视角取反）对路径上的敌方节点执行标准 Minimax/PUCT 完整回传，删除多余的 1-ply `opponentSamples` 分支（既修复 Bug 又减少一半额外推理请求！）。

#### Bug 3.2：`OmegaParticleFilter.Resample` 引发雪崩式重采样与粒子坍缩
- **代码位置**：`tools/decksearch/Omega/OmegaParticleFilter.cs:35-36, 40-59`。
- **根因**：`Resample()` 重采样后按 `WorldKey` 合并重复粒子（L53-57），之后每次 `Observe()` 却用**合并后的权重**算 `EffectiveSize` 并与 `Math.Min(capacity, _worlds.Count) / 2.0` 比较。当某个主世界占 29/32、3 个次世界各占 1/32 时，重采样刚结束 `ESS = 1.21 < 4/2 = 2.0` 立刻再次为真，导致**每一次观测都触发重采样**，迅速用蒙特卡洛噪声把所有次要假设全部杀光，频繁触发 `OpponentRosterBelief` 的全量重放回退。
- **修复方案**：
  - 保留未合并的粒子多重度或直接用**粒子权重熵/有效唯一假设数**控制重采样，并在刚执行完 `Resample()` 后记录 `weightSinceResample`（只在**似然更新确实改变权重分布**，即 `max_w / min_w` 变化超过阈值或 `ESS_new < 0.5 * ESS_post_resample` 时才触发下一次重采样）。

#### Bug 3.3：`OmegaSearchReanalysis` 并发调用未加锁（线程安全隐患）
- **代码位置**：`tools/decksearch/Omega/OmegaSearchReanalysis.cs:39-43` 对照 `OmegaOnPolicyTrajectory.cs:510-513`。
- **根因**：`OmegaClosePrefixes.Restore` 内部调用 `pool.CreateBattleState(...)`，在采集器里有 `lock (poolLock)` 保护，但在 `OmegaSearchReanalysis` 的 `Parallel.ForEachAsync` 中**完全无锁**，高并发下存在竞态风险。
- **修复方案**：在 `OmegaSearchReanalysis` 中加 `lock (poolLock)` 包裹 `Restore`，或在 `OmegaDeckPool.CreateBattleState` 内部实现无状态只读克隆。

#### Bug 3.4：`GumbelSearchPilot` 边缘 Bug（首轮无效波次误中断、Sync-over-Async 与无用全头推理）
- **代码位置**：`GumbelSearchPilot.cs:919, 962-963, 2165, 2220, 2256, 2344, 1184`。
- **根因与修复**：
  1. `perCand == 1` 时单次无效波次会让 `visitCounts == 0` 触发 L962 提前中止整个搜索；修复为对无效波次补抽 1 次重试（上限 2 次）。
  2. `TryFindExactEngineTerminalWin` 在异步上下文里同步调用 `.GetAwaiter().GetResult()`（L2165/2220），高并发 CUDA 下易饿死线程池；改为 `async Task`。
  3. `SettlePendingChoicesWithNetAsync`（L2256）和 `SelectPriorTopCandidatesAsync`（L2344）只需策略先验却调用了默认 `OmegaOutput.Full`，改为 `OmegaOutput.Policy` 省去价值与信念头计算。
  4. 多选 `MinSelect == 0` 强制 `Math.Max(1, ...)`（L1184），修复为允许“选 0 个（立即停止）”作为候选。

### 4.2 达到满分需补充的搜索/重分析能力

1. **重分析引入受控 Gumbel 探索噪声**：
   - `OmegaSearchReanalysis.cs:50` 当前固定 `sampleFromVisitDistribution = false`（零 Gumbel 噪声），只会在网络已有 Top-M 先验内精调，难以发现策略盲区。在重分析根节点开启轻量 Gumbel 噪声（如 `gumbelScale = 0.25`）并按 Completed-Q 产出目标分布，显著提升对隐藏强手/错斩线的发现率。
2. **叶节点跨对局波次批处理（Cross-Game Wave Batching）**：
   - `OmegaSearchReanalysis` 当前硬编码 `workers = 8`、`leafBatchSize = 8`，且 `GumbelSearchPilot` 的 rollout 内部逐单步 `await EvaluateAsync`。将重分析默认并发提升至 `48–64`（CUDA 模式下），让 GPU 动态合批器稳定吃到 `batch=128+`，可将重分析耗时缩短 **4–6×**。

---

## 五、维度四：自博弈采集、残局池与联赛演化（7.0 → 10.0）

### 5.1 必须立即修复的采集与联赛 Bug

#### Bug 4.1：后手方 50% 样本的 KataGo 血量辅助标签（`ownLifeDelta`, `foeLifeLoss`）全部损坏
- **代码位置**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:547-553, 669-676`。
- **根因**：`KernelV3` 的 `state.TurnNumber` 按完整回合递增（先手 T1 = 1，后手 T1 = 1）。L551 仅判断 `turnBoundaries[^1].Turn != state.TurnNumber`，导致**后手方回合切换永远不会写入 `turnBoundaries`**！到了 L669 查找 `turn.Active == st.Player && turn.Turn > st.TurnNumber` 时，后手方的所有步 `next` 恒为 `-1`，全部退化为用**终局血量**充当“下一回合血量”（额外回合也会漏记）。全量在线轨迹中整整 **50%** 的 `ownLifeDelta`/`foeLifeLoss` 标签是错的，持续向共享主干灌入噪声梯度。
- **修复方案**（1 行修复）：
  ```csharp
  if (turnBoundaries.Count == 0
      || turnBoundaries[^1].Turn != state.TurnNumber
      || turnBoundaries[^1].Active != runner.ActivePlayer)
      turnBoundaries.Add((state.TurnNumber, runner.ActivePlayer,
          state.Players[0].Leader.Life / 20f, state.Players[1].Leader.Life / 20f));
  ```

#### Bug 4.2：镜像自博弈的续局（Resumed Games）产生 100% 比特级重复轨迹
- **代码位置**：`OmegaOnPolicyTrajectory.cs:451, 456-470, 483-487, 560, 572`。
- **根因**：配对续局 `(g = 2k, g = 2k+1)` 共用相同的 `resumeSeed` 和 `oppSlot`。当 `oppSlot` 为 `"self"`（镜像自博弈）时，两局的双方都是 `mainInf`、都写入 `epLog`、且 L487 把两局的 `matchSeed` 都设为 `resumeSeed`。结果两局的牌库洗牌、每步动作采样种子 `Seeds.Combine(matchSeed, guard * 19)` **逐比特完全相同**！Iter 1（100% 镜像）里约 **35%** 的整轮数据是完全重复的 2× 克隆，白白浪费采集算力并把续局梯度权重翻倍。
- **修复方案**：当 `mirrorSelfPlay && isResumed` 时，为 `g = 2k + 1` 派生不同的采样/发牌子种子（`matchSeed = Seeds.Combine(resumeSeed, (g & 1) == 0 ? 1 : 2)`），从同一焦灼盘面展开两条不同走势的独立续局（仍保持镜像均值无偏，且信息量翻倍）。

#### Bug 4.3：默认 `paired_t` 晋升门禁 Look 1 必败且门槛虚高，饿死 PFSP 联赛与快照池
- **代码位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:87-107, 195-203, 449-457`。
- **根因**：
  1. 7 职业有 `28` 个对阵格，默认 `--promotion-blocks 56 --promotion-look-every 28 --promotion-method paired_t`。Look 1 每格只有 1 块，必然命中 L90 `any(len(values) < 2)` 返回 `insufficient-precision`，却仍然为 Look 2 招来 2× Bonferroni 惩罚（`adj_alpha = 0.025`）。
  2. Look 2（56 块）的置信半径约 `±0.079`，要通过 `low > -0.02` 需要净胜率超过 **`+5.9%`（>55.9%）**！
  3. 当返回 `insufficient-precision` 时，L449 允许模型继续训练，但 L452-455 **跳过了 `league.register` 和 `snapshot_pts.append`**。结果真实提升 `+2%~+5%` 的迭代永远无法入池，PFSP 永远只剩 `iter0`，最终快照池蒸馏也被静默跳过！
- **修复方案**：
  1. 将“**无退化放行（Non-regression）**”与“**入池多样性（League Registration）**”解耦：只要没有被判定为 `below-margin`（未显著退化），就定期将检查点注册进 `PfspLeague` 与 `snapshot_pts`；
  2. 修复 `paired_t` 的 Look 逻辑：禁止在 `size < 2 * expected_strata` 时做无效 Look 1（直接单次 Look 消除 2× Bonferroni 惩罚），或采用真正按**配对块方差（Paired-Block Variance）**校正的 SPRT（当前 SPRT 把 4 局块当成 4 局独立伯努利试验，忽略了块内换边配对的方差缩减）。

#### Bug 4.4：`--overlap-rollout` 存在联赛过期、无法取消与临时目录泄漏
- **代码位置**：`run_v2_ppo_sprint.py:429-478`。
- **根因**：投机采集在 `league.register` 和 `train_exploiter.py` 之前启动（用到旧联赛）；晋升拒绝后 `future.result()` 没有杀掉子进程，仍死等整轮采集跑完再丢弃；晋升通过后临时目录未清理。
- **修复方案**：使用 `subprocess.Popen` 替代 `ThreadPoolExecutor + subprocess.run`，晋升拒绝时立即 `proc.terminate()` 释放 GPU/CPU；且在 `--exploiter-every` 命中轮禁用投机重叠。

#### Bug 4.5：`train_exploiter.py` 注册门禁过脆（1 局超时即拒）且忽略原子回滚
- **代码位置**：`tools/reshadow_omega/train_exploiter.py:49-70, 212-216, 234-241`。
- **根因**：默认评估 64 局却硬要求 `min_games=64`，只要 1 局到达 600 步上限截断（`eval_games=63`），哪怕 100% 胜率也会被静默拒收；且 L212-215 忽略了 `report["atomicRollback"]`。
- **修复方案**：`min_games` 改为 `int(args.eval_games * 0.9)`（如 58），并检查 `atomicRollback` 状态。

### 5.2 达到满分需补充的联赛与采样改进

1. **修复 `PfspLeague.matchup_weights` 的噪声聚合（`pfsp_league.py:145-160`）**：
   - 当前只读最新 1 代（~55 局分摊到 28 个职业对阵，每格不到 2 局，基本是纯噪声），改用与 `sampling_probabilities` 一致的**近 3 代加权滑动窗口**，并按 `(learnerClan, oppClan)` 有序统计，真正补强薄弱对局。
2. **Exploiter 轻量化**：
   - 当前 Exploiter 同步阻塞主循环跑 576 局 + 4 轮 PPO。改为 **2 轮 × 128 局 + 2 轮 PPO**（仅针对当前主模型的弱点快速过拟合即可，Exploiter 不需要追求泛化），耗时砍半且更契合“狙击手”定位。

---

## 六、维度五：跨语言推理与端到端吞吐（6.5 → 10.0）

> 这是**当前性价比最高的提速金矿**：不改任何模型参数量，仅修复以下 IPC、CUDA Graph、数据管道与评估调度瓶颈，预计可将单轮端到端壁钟耗时压缩 **2.5×–4×**。

### 6.1 跨语言 CUDA 推理通道三大致命瓶颈

#### 瓶颈 5.1：`ReservationPerRequest` 按 4096 动作过度预留 22×，卡死并发与磁盘 IPC
- **代码位置**：`tools/decksearch/Omega/OmegaInference.cs:1553-1561, 1673, 1918`。
- **根因**：`ReservationPerRequest` 按极限宽动作 `MaxCudaActions = 4096` 计算（~508 KB/请求），尽管 >99% 请求只有 `<= 64` 动作（~22 KB）。在默认 64 MB 预算下，`InFlightLimit = 64MB / 508KB = 126`，**竟然小于单个 `maxBatch = 128`**！双管线平分后每条管线最多攒 ~63 个请求，永远凑不满 `maxBatch`，且每条管线在磁盘创建 65 MB 的 `.ipc` 映射文件。
- **修复方案**：
  - 将 `_admission` 从固定槽位计数改为**按实际 `ActionWidth(obs.ActionCount)` 估算字节数配额**（或默认按 64 动作计 1 单位，宽动作按 `ActionWidth / 64` 扣多单位），使 `InFlightLimit` 在同等内存预算下恢复到 `maxBatch * 4 = 512+`；
  - `OmegaSharedPayload` 按常见最大批载荷（如 `128 × 64 动作 ≈ 3 MB`）分配常驻 shm，仅在极少数宽动作批超过容量时自动扩容或走 TCP 回退。

#### 瓶颈 5.2：`DispatchLoopAsync` 将 `250 μs` 向上取整为 Windows 1–15.6 ms 定时停顿
- **代码位置**：`OmegaInference.cs:1649-1660, 1955-1956`。
- **根因**：默认 `_batchWaitUs = 250`，但 L1652 写成 `TimeSpan.FromMilliseconds(Math.Ceiling(_batchWaitUs / 1000))` = **`1 ms`**。在 Windows 上 `CancelAfter(1ms)` 受系统时钟节拍限制，实际停顿 **`1 ms ~ 15.6 ms`**！叠加瓶颈 5.1（永远凑不满 `maxBatch`），**几乎每一个推理批次都在白白空等 Windows 定时器**！
- **修复方案**：
  - 当 `_batchWaitUs < 1000` 时，改用 `Stopwatch.GetTimestamp()` 短自旋/微让步（`Thread.Yield()` 配合 `Channel.Reader.TryRead` 循环直到达到 `250 μs` 或凑满 `maxBatch`），彻底摆脱 Windows 15.6ms 计时器精度陷阱；
  - 或在启动期调用一次 `timeBeginPeriod(1)` 并只在 `list.Count < minBatch`（如 32）时才等待。

#### 瓶颈 5.3：Python 守护进程 `w_lock` 串行化 + `CudaInferenceGraphs(limit=12)` 槽位耗尽
- **代码位置**：`omega_core.py:1579, 1617, 1689, 1905, 1936-1960`。
- **根因**：
  1. 单卡下多条 C# 管线全锁在同一个 `w_lock` 上，连 CPU `np.copyto`（格式转换）、H2D、GPU 执行、D2H `.cpu().numpy().tobytes()` 都全部串行，流水线零重叠。
  2. V4 开启 `compact_slots=True` 后，仅 64 动作宽度就有 `5 个 batch 桶 × 3 个 slot 宽度 (16/32/64) = 15` 种形状，加上宽动作远超 `limit=12` 且**无 LRU 淘汰**，导致最常用的 `batch=128/256` 永久退化为 Eager 模式！
- **修复方案**：
  1. 将 `CudaInferenceGraphs` 的 `limit` 提高到 `32` 并支持 **LRU 淘汰**（或对 `slot_width` 只分 `32 / 64` 两档，减少 1/3 组合爆炸）；
  2. 拆分 `w_lock`：把 `mmap → pinned numpy` 解包和 `numpy → mmap` 写回移到锁外（每连接独立双缓冲 pinned staging tensor），`w_lock` 只包裹真正的 GPU `replay()` + `event.synchronize()`，实现双管线 H2D/Compute/D2H 重叠。
  3. 允许采集期使用 **BF16 + TF32**（只在 PPO ratio 门禁需要严格复现时开启同精度对齐，而不是强制全流程 FP32 `highest`）：RTX 4060 上 BF16 Tensor Core 推理吞吐可提升 **1.8×–2.5×**。

### 6.2 Python 训练侧四大吞吐瓶颈

#### 瓶颈 5.4：PPO 存在 4–5 遍冗余的全量 FP32（无 autocast、无 TF32）前向扫描
- **代码位置**：`train_policy_ppo.py:1775-1777, 1834, 1936, 1962, 2034-2037, 2065-2077`。
- **根因**：单轮 1–2 epoch 的 PPO 更新，竟额外跑了 4–5 遍全数据集前向（`verify_ppo_ratio_unity`、`compute_privileged_values`、`compute_ema_td_lambda_wdl`、验证集 learner/EMA 校验、`eval_panel` 且未先按 `eval_valid_mask` 过滤），且全程锁死 `allow_tf32 = False`、无 `bf16` autocast。
- **修复方案**：
  1. 将 `compute_privileged_values` 直接**融合进更新前的首次前向扫描**（同一个冻结 `model`、同一批状态，立省 1 整遍全量扫描）；
  2. `eval_panel` 先按 `eval_valid_mask` 过滤后再跑 `encode_state`；
  3. 仅在 `verify_ppo_ratio_unity` 内部临时禁用 TF32，其余训练与估值全部恢复 **BF16 autocast + TF32**。

#### 瓶颈 5.5：换牌/多选（`special` 决策）的 Batch-Size-1 Python 循环
- **代码位置**：`distill_snapshot_pool.py:362-378`；`train_policy_ppo.py:976-1021, 1210-1255`。
- **根因**：`distill_snapshot_pool.py` 对每条换牌/多选决策，以 `batch=1` 逐条跑完**全部 8–16 个教师模型 + 学生模型的前向和反向**（慢 2×–10×）；`train_policy_ppo.py` 对每批里的 `special` 行在已经浪费了一次完整批量 `score_actions` 后，又以 `batch=1` 逐条重算 `model` 和 `ema.shadow`。
- **修复方案**：将同一 minibatch 内所有 `prefix_conditioned` 子步展平打包成一次批量张量 `[M_total, W, ...]`，利用已算好的 `x` 做单次 `score_actions` 批量前向；在 `train_policy_ppo.py` 中对主阶段与特例阶段分流，不再对特例行浪费初始 `score_actions`。

#### 瓶颈 5.6：数据加载、曝光审计与逐 Batch GPU 同步开销
- **代码位置**：`train_policy_ppo.py:609-652, 1149, 1422-1467`；`train_omega.py:296, 631, 742, 763, 849`；`training_columns.py:96-103, 334-342`。
- **修复方案**：
  1. **修复 `audit_zero_shot_exposure` 重复读盘 Bug**：在循环外一次性读取 4 个列张量（或分块流式扫描），消除 $3H + 4C + 4$ 次全量 mmap 重复物化；
  2. **消除每步 2 次 CUDA-CPU 同步**：将 `torch.isfinite().all()` 与 `approx_kl` 同步改为每 8–16 步检查一次（BF16 无 GradScaler 溢出问题）；
  3. **修复 `train_omega.py` 漏传 `precomputed_tables`**：在 `transition_loss`（L296）和 WDL 校准循环（L849）复用已算好的 `card_tables`；在 PPO 小数据集（<50k 行）上支持直接常驻 GPU/Pinned 内存，消除 23 次 pageable H2D 拷贝；
  4. **引入 `torch.compile(mode="reduce-overhead")`** 包裹 `encode_state` 与 `score_actions`（固定形状或 dynamic=True），对 `d_model=192` 的小 Transformer 通常有 **1.5×–2×** 免费提速。

### 6.3 冲刺编排（Sprint）级壁钟瓶颈

1. **晋升评估（224 局）纯 CPU SIMD 跑、GPU 全程空转**（`OmegaChallengeStudy.cs:92-93`）：
   - 给 `--omega-challenge-study` 接入 `--cuda` 选项（复用现有 `ManagedCudaInferencer` 多模型守护进程，同时加载 A/B 两个 `.pt` 权重），224 局晋升评估耗时可从分钟级降至 **10 秒级**。
2. **残局前缀池单线程重放阻塞**（`OmegaOnPolicyTrajectory.cs:384-395`）：
   - 每轮开局单线程从 Turn 0 重放最多 2,048 局残局前缀，GPU 干等。改为并行 `Parallel.For` 重放（加 `poolLock`）并将单轮携带上限从 2,048 降到实际会消费的 **256–512**。
3. **跨轮复用常驻 CUDA 守护进程**：
   - 当前每轮采集、重分析、晋升都要冷启动 `dotnet` + Python CUDA 进程并重新捕获 CUDA Graph。支持给 `run_v2_ppo_sprint.py` 起一个**长驻 CUDA 守护进程**（加一个轻量的 `RELOAD <slot> <ckpt_path>` 控制命令），消除每轮 5–10 秒的冷启动和图捕获损耗。
4. **C# `NativeSimdInferencer` 热点微优化（`OmegaInference.cs:696-707, 1143-1253`）**：
   - `MathF.Log(deckPosterior[c] + 1e-4f)` 在 `EncodeState` 里每评估重复算 9 次 → 预计算 1 次；
   - `RedistributeSlotCapacity` 只遍历 `deckPosterior[c] > 0` 的活跃候选索引列表而非扫描全卡表 3 遍；
   - `SlotLogits` 改为批量调用 `LinearTokens`。

---

## 七、维度六：架构精简度与复杂度控制（6.7 → 10.0）

为避免项目在“打补丁”中持续臃肿，建议同步执行以下**“减法清单”**：

| 可删减/收编项 | 代码位置 | 减负收益 |
|---|---|---|
| **废弃旧 RNETv211–v216 与 OMG2–OMG4 协议** | `omega_core.py:465-495, 1112-1230, 1747`；`OmegaInference.cs:215-337, 865-1086` | 仅保留当前 V4（`RNETv218` + `OMG5/6/7 + OMSH`）及最多 1 个对照组（`v217`），可砍掉 C#/Python 双端 **~800 行**高危分支与维护负担 |
| **清除 V4 中已置零的死编码逻辑** | `OmegaEncoder.cs:727-748, 796-803`；`omega_core.py:1058-1069` | 不再为 `SelectMode` 分配 Zone-14 占位 Token、不再计算已被 V4 置零的 `actFeats[0..1, 7]`；清理 `bel_slot_feat` 永远为 0 的 8 个输入维 |
| **抽离研究消融代码出核心模型** | `omega_core.py:47-79, 1473-1499` | 将 `OrderedRuleEncoder`、`semanticMode(text/ordered)`、`configure_rule_ablation` 移出 `omega_core.py` 热路径，保持核心模型纯粹 |
| **删除未使用的死代码** | `OmegaHistoryPilot.cs:875-898`（`BuildSequentialHalvingSchedule`）；`GumbelSearchPilot.cs:1174-1224`（`ComboSeedKey`）；`pfsp_league.py:162-199`（未调用的权重函数）；`train_policy_ppo.py:2119`（`criticWarmup` 空壳） | 减少阅读干扰与误用陷阱 |
| **解耦冲刺后置诊断** | `run_v2_ppo_sprint.py:578-624` | 将 `iter0` 教师诊断按 `rnet` SHA256 缓存（避免每次冲刺重跑 32 局 CPU 教师局），并将最终校准/残局/教师诊断设为可选后缀阶段，让训练冲刺专注训练本身 |

---

## 八、按 ROI 排序的满分施工路线图

### P0：止血修 Bug + 立刻释放吞吐（改动小、收益极大，建议优先一次落地）
1. **修 50% 数据损坏**：`OmegaOnPolicyTrajectory.cs:551` 补 `|| turnBoundaries[^1].Active != runner.ActivePlayer`；同文件 L487 修复镜像续局重复种子。
2. **修特权 Critic 与信念/搜索致命错位**：
   - `omega_core.py:754` 修正 `_critic_context` 选中 `zone ∈ {1, 2, 4, 6, 7}`；
   - `OmegaEncoder.cs` 将 `feats[38]` 斩杀比移入 `EncodeCommonTokens`；
   - `omega_core.py:840` 给 `bel_prototypes` 加上 `id_dropout` 掩码；
   - `omega_core.py:762-775` 修复 `entity_relation` Key-0 碰撞与护符误判。
3. **修训练稳定性 Bug**：
   - `train_policy_ppo.py:2051` 回滚时 `kl_lr_scale *= 0.5`；
   - 移除 `learnability_weights` 的 `(adv_b.abs() > 1.0)` 与 PPO 随机 `Confident Subsampling`；
   - 修复 `audit_zero_shot_exposure` 重复读盘；
   - `omega_optim.py:121-168` 拆分 `priv_params` 的 1D no-decay，取消 `id_residual` 的 5× 解耦衰减。
4. **立刻解锁 2×–3× 吞吐**：
   - `OmegaInference.cs:1553, 1652` 修复 `ReservationPerRequest` 按实际动作宽度配额，修复 `DispatchLoopAsync` 250μs→15.6ms Windows 定时器停顿；
   - `omega_core.py:1579` 将 `CudaInferenceGraphs` 上限提至 `32` 并支持 LRU；
   - `train_policy_ppo.py` 融合 `compute_privileged_values` 与首次前向、在非 ratio-gate 路径恢复 BF16/TF32。

### P1：拉满训练上限与搜索/联赛质量（核心棋力跃升）
1. **修好双向 PUCT 树搜索与粒子过滤**：`OmegaHistoryPilot` 改用公开信息集哈希 + 完整深层敌方回传；`OmegaParticleFilter` 修复雪崩重采样；`OmegaSearchReanalysis` 加锁 + 提升并发至 48–64 + 轻量 Gumbel 噪声。
2. **修好晋升门禁与联赛闭环**：`run_v2_ppo_sprint.py` 消除 `paired_t` 无效 Look 1，解耦非退化放行与 PFSP/快照池入池，给 `OmegaChallengeStudy` 加上 `--cuda`；`distill_snapshot_pool.py` 改 BCE 信念蒸馏并批量化 `special` 决策。
3. **特征与容量投影补强**：接入 `project_deck_posterior`、分离 `belief_slot_loss` 梯度与容量截断、对齐 `WriteHistoryTokens` 列索引、补入全局进化/法术/墓地费用桶与 `canAttackLeader` 特征、价值头加轻量实体注意力池化。

### P2：深度提速与代码瘦身（长期可演进性）
1. **Python 守护进程无锁解包 + 双管线重叠** + 冲刺长驻守护进程（支持权重热重载）+ `torch.compile`。
2. **信念/价值头近 3 轮滑动窗口复用**（策略保持纯在线，3× 提升信念与特权 Critic 数据效率）。
3. **执行第七节减法清单**：清理 `RNETv211–v216`、`OMG2–OMG4`、Zone-14 死代码与 `omega_core.py` 中的研究消融脚手架，让核心代码体积净减少同时性能翻倍。
