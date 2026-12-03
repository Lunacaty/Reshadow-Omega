# 236 · Reshadow-Omega 强化学习系统多维度代码审阅与满分训练演进方案

> **审阅范围**：基于当前工作树（`RNETv214` / `OTRAJ007` / `64×40` 实体 / `动态 K×20` 动作）对 Python 训练引擎（`tools/reshadow_omega/`）与 C# 编码/推理/搜索/采集引擎（`game/tools/decksearch/Omega/`）进行独立一线源码审阅。
> **审阅焦点**：聚焦**神经网络架构、RL 算法与信用分配、信念建模、搜索-训练协同、联赛采样与蒸馏逻辑**——一切以**最大化实际训练效果（棋力上限、样本效率、零样本泛化与收敛稳定性）**为第一目标。

---

## 一、多维度总评与雷达诊断

| 维度 | 当前评分 | 权重 | 核心现状与最大短板 |
|---|---:|---:|---|
| **1. 状态表征与符号 AST 架构** | **7.5 / 10** | 20% | 骨架现代化（AdaLN / QK-Norm / SwiGLU / 动态 K `ActionSetAttention`），但离散类别（`zoneCode`/`ownClan`）被当连续标量线性投影；AST 默认模式缺兄弟序与多触发池化；墓地/敌方硬币/本局进化数等关键牌局信号缺失；动作特征掺杂人工启发式。 |
| **2. 信念网络与非完全信息建模** | **7.0 / 10** | 15% | 战争迷雾与构筑掩码隔离严谨，但 `bel_deck` 是纯 ID 线性头无法零样本泛化；课程训练（BCE）与 PPO（Smooth L1）损失割裂；暗手槽位独立打分且均值嵌入丢失不确定度与威胁分布。 |
| **3. 在线 RL 算法、Critic 与信用分配** | **6.5 / 10** | 25% | **当前最影响训练效果的瓶颈区**。每轮 PPO 重置 EMA 与优化器且导出慢速 EMA 吞掉 ~60% 更新；`learnability_weights` 以 6.7× 衰减斩杀/绝境关键步；特权 Critic 把暗手与牌库混池稀释 6× 且无交叉注意力；Critic 纯 MC 监督方差大；换牌/多选前缀重跑完整主干。 |
| **4. 搜索算法与搜索-训练协同** | **7.5 / 10** | 15% | Gumbel Sequential Halving + CRN + TT + 宽动作设计完整，但 `c_scale=0.15` 过小难以纠正过自信错误先验；PPO 与搜索完全割裂；敌方响应确定性 argmax 且叶模拟打断波次批处理；R-NaD 混合存在零概率坏动作复活与双重阻尼。 |
| **5. 联赛演化、采样与快照蒸馏** | **7.0 / 10** | 10% | `distill_snapshot_pool.py` 存在 `np` 未导入崩溃 Bug；等权蒸馏包含弱起点 `iter0` 拉低终模；四局块牌表对配对错位；缺 Exploiter 角色；构筑代理未复用已训练 AST 嵌入。 |
| **6. 优化器、稳定性与推理吞吐** | **8.0 / 10** | 10% | HybridMuonAdamW、FP16 原子门控、SIMD/CUDA Graph 工程扎实，但 PPO 缺跨轮优化器/EMA 持久化、换牌/多选推理期重复跑主干、同步串行管线导致 GPU/CPU 交替闲置。 |
| **7. 评估科学性与防泄露工程** | **9.0 / 10** | 5% | 项目最强项：逐位战争迷雾契约、留出零暴露审计、阻塞式比率门禁（`<5.5e-6`）、Panel C 规则消融。仅差更灵敏的配对区间估计（取代过保守 Hoeffding 界）与训练健康遥测。 |
| **加权综合评分** | **7.35 / 10** | 100% | **工程底座与可信度极高，但 RL 信号链与表征细节存在数个“高杠杆漏损点”，修复后训练效果与样本效率有望出现跃升。** |

> [!IMPORTANT]
> **为什么当前短程 PPO 实测提升偏弱（如 README 记录的 448 局 52.01%、区间 39.18%–64.84%）？**
> 源码审阅直接定位到了 4 个叠加放大效应：
> 1. **更新被 EMA 重置吞掉约 60%**（`train_policy_ppo.py:1404` + `run_v2_ppo_sprint.py:205,217`）；
> 2. **斩杀与绝境步梯度被 `learnability_weights` 压缩 6.7×**（`train_policy_ppo.py:1075` + `omega_optim.py:227`）；
> 3. **特权 Critic 过于薄弱 + 纯 MC 价值监督导致 GAE 信噪比受限**（`omega_core.py:488-495` + `train_policy_ppo.py:1093`）；
> 4. **单轮仅 80 局 + 保守 Hoeffding 界导致小幅进步被噪声淹没**（`run_v2_ppo_sprint.py:62`）。

---

## 二、逐维度深度代码审阅与满分具体方案

---

### 维度 1：状态表征与符号 AST 架构（当前 7.5 → 目标 10.0）

#### 1.1 源码定位问题

1. **离散类别 ID 被当成连续标量送入 `nn.Linear(40, d_model)`**
   - `OmegaEncoder.cs:1135, 1179, 1187, 1205, 1229, 1236, 1243, 1249, 1256, 1263, 1293, 720, 817` 将 15 种完全不同语义的实体区域（`[CLS]=1, [FOE_LEADER]=2, [MY_DECK]=3, own.Hand=4, foe.Hand=5, own.Board=6, foe.Board=7, own.Crest=8, foe.Crest=9, own.Ex=10, own.Hist=11, foe.Hist=12, foe.Ex=13, [CHOICE_CAND]=14, retrieved=15`）直接写为浮点数 `feats[off + 0] = zoneCode`。
   - 同理，`OmegaEncoder.cs:1164` 把 `ownClanIdx / 7f` 写入 `feats[25]`；`OmegaEncoder.cs:689` 把 `(int)prompt.Kind / 6f` 写入 `feats[38]`；`omega_core.py:90-91` 把 `clanIdx / 7.0` 和 `kindIdx / 4.0` 写入 `card_meta`。
   - **对训练的伤害**：`feat_proj` 是单层线性投影，迫使 15 种区域落在同一条 1D 射线上且幅值跨越 `1.0` 到 `15.0`（远大于其他归一化到 `[0, 1]` 的特征），导致首层注意力被迫消耗大量容量去“解码区位”，且不同职业被施加了虚假的线性序关系（如龙族被夹在精灵和超越者中间）。
2. **`SymbolicAstEncoder` 树结构丢失兄弟顺序 + 全节点均值池化稀释关键效果**
   - `omega_core.py:169-173` 中 `parent_edges` 将父→子与子→父合并为同一边类 `1`，`siblings` 不区分左兄弟/右兄弟；`omega_core.py:184` 的 `h = tok_emb + depth_emb + val_proj` 在默认 `legacy` 模式下**无任何位置/兄弟序编码**，导致 `IF(cond, then, else)` 或有序多参效果在 AST 侧近似置换不变。
   - `omega_core.py:202` 用全节点简单平均 `(h * valid).sum(dim=1) / len` 聚合整张卡：一张带有 3 节点“疾驰/守护”+ 35 节点复杂“超进化效果”的卡，其核心关键词在表征上被稀释超过 10 倍。
3. **关键影之诗 WB 牌局状态信号缺失 + 动作特征硬编码启发式偏置**
   - `OmegaEncoder.cs:1133-1265` 缺失：
     - **墓地（Cemetery）语义摘要**：仅编码了 `shadow` 与 `foe.Cemetery.Count`，网络完全不知道墓地里死了什么随从（梦魇唤灵/死灵术、主教护符破坏数、超越者造物破坏数、皇家士兵/指挥官破坏数均依赖墓地构成）。
     - **敌方 Extra PP（后手硬币）状态**：`feats[23]` 仅编码了己方 `canUseExtraPp`，缺失敌方是否仍持有硬币（决定能否防住敌方提前 1 费的 T5/T6 爆发）。
     - **双方本局已进化/超进化次数、本回合已出牌/已破坏随从数**。
     - **`SelectMode` 结算分支信息过窄**：`OmegaEncoder.cs:978-1090` 仅统计 `aid/harm/aoeDmg/singleDmg/healAmt`，对抽牌、跳费、增幅、回手、消失、检索、铺场等分支缺乏结构化表征。
   - `OmegaEncoder.cs:336-358`（主阶段 `retention`）与 `594-601`（换牌 `keepCurveSignal/keepSynergySignal`）写入了大量写死规则的启发式分数（例如“敌血 > 10 时扣减 0 费牌和连击疾驰的 retention”），在新卡包或非典型构筑下会给策略头注入错误先验偏置。
4. **`ActionSetAttention` 表达力受限**
   - `omega_core.py:318-346` 仅有单层自注意力（无 FFN、初始 `gate = 0.1`），面对复杂回合内多步顺序规划（如先过牌看抽到什么、再决策进化与交换顺序）容量偏浅。

#### 1.2 达到满分的具体实施方案

- **方案 1.1：离散类别全面 Embedding / One-Hot 化（零/极低推理开销）**
  - 在 `ReshadowOmegaModel` 中新增 `zone_emb = nn.Embedding(16, d_model)`（由 `entity_feats[:, :, 0].round().long().clamp(0, 15)` 查表），并在进入 `feat_proj` 前将 `entity_feats[:, :, 0]` 置 0（或直接从 C# 传独立 `zone_id` 字节数组），消除 15× 线性幅值畸变。
  - 将 Token 0 的 `own_clan` 改为复用的 `self.clan_emb(own_clan_idx)` 加到 `x[:, 0, :]` 与 `cond_vec` 中；`phase_flag` 改为 `phase_emb(4, d_model)`。
  - `SymbolicAstEncoder` 的 `card_meta` 将 `clanIdx`（8 维 one-hot）与 `kindIdx`（5 维 one-hot）展开为 17 维静态特征（因离线烘焙进 RNET 卡表，C# 推理期 **0 额外开销**）。
- **方案 1.2：升级 `SymbolicAstEncoder` 为有向树注意力 + 多触发查询池化（离线烘焙，推理零延迟）**
  - 将 `tree_edge_type` 从 3 类扩展为 **5 类**：`0=无关, 1=父→子, 2=子→父, 3=左兄弟, 4=右兄弟`，并叠加可学习的节点前序位置编码 `pos_emb` 或相对兄弟偏移 `sibling_delta_emb`。
  - 将 `omega_core.py:202` 的均值池化替换为 **4-Query 注意力池化（`AstAttentionPool`，类似 `DeckAttentionPool`）**，让不同 Query 自动专攻「基础身材/关键词」「入场曲/主效果」「进化/超进化效果」「费用/条件限制」。
  - `num_vals` 改为 `[symlog(val), is_nonzero_flag]` 两维特征，避免 `val=0` 污染非数值节点及 `tanh(val/10)` 在大数值区饱和。
- **方案 1.3：补全影之诗 WB 牌局关键特征并清理启发式偏置**
  - 利用当前 40 维未满槽位或扩至 48 维（RNETv215），补充：
    1. 全局槽：`foe_can_use_extra_pp`、双方 `evolve_count_this_match`、`cards_played_this_turn`、`followers_destroyed_this_turn`、`own_max_destroyed_follower_cost`（唤灵核心）、`own_destroyed_followers_cnt`、`own_destroyed_amulets_cnt`。
    2. 新增 2 个固定摘要 Token：`[OWN_CEMETERY_CTX]` 与 `[FOE_CEMETERY_CTX]`，复用 `DeckAttentionPool` 对双方墓地牌袋做注意力池化（严格公开信息，零迷雾泄露）。
    3. 对 `SelectMode` 候选分支，在 C# 导出每个分支的 AST 子序列嵌入（或在编码期补齐 10 维事实型效果统计：`draw_cnt / spawn_cnt / buff_atk / buff_hp / ramp_pp / spellboost_cnt / bounce_cnt / banish_cnt / destroy_cnt / is_payable`）。
    4. 逐步将 `OmegaEncoder.cs:336-358` 与 `594-601` 的主观打分（`retention / keepCurveSignal`）替换为纯客观事实特征（如 `is_zero_cost`、`is_duplicate_in_hand`、`remaining_pp_after_play`、`combo_after_play`），把战术价值判断完全交给 RL 自主习得。
- **方案 1.4：增强 `ActionSetAttention` 块**
  - 为 `ActionSetAttention` 补齐 Pre-RMSNorm + 轻量 SwiGLU FFN（`ffn_dim = d_model`）并将 `gate` 改为逐通道向量 `nn.Parameter(torch.full((d_model,), 0.1))`，让模型能区分“哪些通道做动作间竞争对比、哪些通道保留自身特征”。

---

### 维度 2：信念网络与非完全信息建模（当前 7.0 → 目标 10.0）

#### 2.1 源码定位问题

1. **`bel_deck` 是纯 ID 线性分类器，对零样本新卡完全失明**
   - `omega_core.py:432, 545, 995-1001`：`deck_post_logits = self.bel_deck(bel_h)`。当加载新卡包或留出卡时，`bel_deck.weight[new_i]` 被填零，信念网络无法依据新卡的 AST 语义（如“费用曲线匹配/增幅体系/职业协同”）推断对手可能携带该新卡。
2. **课程训练与在线 PPO 的信念损失函数不一致**
   - `train_omega.py:663-666` 使用 `F.binary_cross_entropy_with_logits(deck_post_logits, true_hid_bag / max_rem)`；
   - `train_policy_ppo.py:1131-1137` 却使用 `F.smooth_l1_loss(deck_posterior, true_opp_hid_bag)`！Smooth L1 作用于 `sigmoid` 输出后，在低携带率（~90% 的候选卡为 0）处不仅容易把稀有核心卡压塌向 0，还在 `sigmoid` 饱和区造成梯度消失。
3. **暗手槽位独立推断 + 均值嵌入模糊化**
   - `omega_core.py:598-602`：每个暗手槽位 `slot_q` 独立点积 `ast_only_emb`，槽与槽之间没有交互（无法表达“若槽 1 留牌且增幅 6 次，槽 2 大概率是另一张非重复组件”）。
   - `omega_core.py:621`：`exp_emb = torch.matmul(slot_probs, full_emb)` 直接取期望向量，把“高确定度单卡”和“均匀不确定多卡”混为一谈，主干无法感知对手手牌的**后验熵**与**关键威胁概率**（如 `P(手上有扫场)`、`P(手上有疾驰斩杀)`）。

#### 2.2 达到满分的具体实施方案

- **方案 2.1：AST 语义点积 + ID 残差分解的零样本信念头**
  - 将 `bel_deck` 改为双通道（与 `SymbolicAstEncoder` 哲学完全一致）：
    $$\text{deck\_post\_logits} = \frac{\text{bel\_sem\_q}(\text{bel\_h}) \cdot \text{ast\_only\_emb}^T}{\sqrt{D}} + \text{bel\_id\_res}(\text{bel\_h}) + b_{\text{card}}$$
  - 训练期对 `bel_id_res` 同步施加 30% Dropout，迫使信念网络学会“从已公开对手牌的 AST 风格推断剩余牌库的 AST 风格”；零样本新卡自动继承纯语义预测能力。
- **方案 2.2：统一信念损失为 Masked BCE + 剩余张数软/硬校准 + 稀缺正类加权**
  - 在 `train_policy_ppo.py` 中将 `bel_loss` 统一改回 `binary_cross_entropy_with_logits(deck_post_logits, target_frac)`，并对正样本（`true_hid_bag > 0`）施加 `pos_weight = 2.0~3.0` 平衡稀疏正负类。
  - 利用公开已知的 `rem_total = foe.Deck.Count + foe.Hand.Count - known_foe_hand_cnt`，在推理期与训练期将 `deck_posterior` 软缩放使其总和贴近 `rem_total`（消除高/低估整体牌库密度的系统性偏差）。
- **方案 2.3：暗手槽间注意力（`HiddenSlotAttention`）+ 威胁/熵特征注入**
  - 在 `slot_q`（最多 9 个暗手槽，计算量极小）上叠加 1 层轻量 Self-Attention，使各暗手槽能协同竞争牌库后验。
  - 由 `slot_probs` 计算每个暗手槽的 **6 维摘要特征**：`[归一化熵 H/log(K), top1_prob, E[cost]/10, E[atk]/10, P(Storm/Burn), P(AoE/Removal)]`，经线性层加到对应暗手 Token 上，让主干显式感知“是否需要防对手高概率清场/斩杀”。

---

### 维度 3：在线 RL 算法、Critic 与信用分配（当前 6.5 → 目标 10.0）

> [!CAUTION]
> **这是决定 Reshadow-Omega 能否靠纯 RL 持续突破棋力天花板的最核心维度。**

#### 3.1 源码定位问题

1. **Bug / 设计缺陷 A：每轮 PPO 重置 `ModelEma` 与优化器状态，并导出慢速 EMA 导致 ~60% 学习被吞掉**
   - `train_policy_ppo.py:1397-1408, 1467` 每轮重建 `HybridMuonAdamW` 和 `ModelEma(model, decay=0.995, warmup_steps=0)`；
   - `run_v2_ppo_sprint.py:178, 205, 217, 238` 每轮仅 80 局（约 100 个 batch），`0.995^100 ≈ 0.606`，导出 `emaPt` 作为下一轮 `initCheckpoint`：每轮 PPO 刚走出的有效策略更新有 **60%+ 被强行拉回原地**！同时 Muon（`momentum=0.95`）和 AdamW 每轮丢失动量与二阶矩统计。
2. **设计缺陷 B：`learnability_weights` 在 PPO 中错误压制斩杀与绝境关键步（6.7× 衰减）**
   - `train_policy_ppo.py:1075, 1085, 1087` + `omega_optim.py:221-228`：当胜率 `p ≈ 0.95`（手握斩杀）或 `p ≈ 0.05`（唯一解苟活）时，`learnability_weights` 将策略梯度权重压到 `0.15`。影之诗中“优势局稳健斩杀”和“劣势局极限翻盘/防斩杀”恰恰是胜率差距最大的关键决策！此外，它使用本 batch 动态变化的 `wdl_probs` 而非冻结 `old_v`，且与全局未加权优势标准化不匹配。
3. **架构缺陷 C：特权 Critic（`priv_wdl_head`）表征过弱，方差缩减远未达上限**
   - `omega_core.py:488-495` 将对手**真实暗手（~5 张）**与**剩余牌库（~25 张）**混入同一 `true_opp_hid_bag` 做均值池化 `hid_sem`，真正决定下回合生死的暗手信息被稀释 6 倍！且 `priv_wdl_head` 仅是接在公开 `state_sum` 后的 2 层 MLP，无法对“对手手里具体哪张卡克制我方当前场面”建模。
4. **信用分配缺陷 D：Critic 纯 MC 终局监督高方差 + `lambda_per_turn=True` 丢失回合内信用分配 + 跨阶段混归一化**
   - `train_policy_ppo.py:1093` Critic 仅用终局 0/1 交叉熵，前中期（T1-T4）受后续抽牌随机性污染方差极大；
   - `train_policy_ppo.py:631-638` 同回合强制 `step_lambda = 1.0` 时，同回合内先打出好手（$V: 0.5\to 0.7$）后出现失误（$V: 0.7\to 0.4$），好手也会被赋予负优势 $-0.10$；
   - `train_policy_ppo.py:642-646` 将主阶段、换牌、结算抉择混在一个分布里做 Z-score 标准化，导致分布尺度不同的三类决策梯度失衡。
5. **校准漂移缺陷 E：每轮 PPO 仍在旧 Stage-5 离线轨迹上校准 WDL 温度**
   - `run_v2_ppo_sprint.py:89-93, 217` 始终使用 `stage5_gumbel_gen1..3.otraj` 校准每轮 PPO 产出的模型，随着策略分布演化，旧轨迹上的最优温度不再匹配当前在线策略。
6. **计算效率缺陷 F：`prefix_policy_logits` 串行重跑完整 Transformer 主干**
   - `train_policy_ppo.py:728-741, 1027-1066`：一条 4 张牌的换牌决策会重复运行 4 次完整的信念网 + 主干 Transformer，且以 `batch=1` 的 Python 循环串行执行。

#### 3.2 达到满分的具体实施方案

- **方案 3.1：双轨持久化训练态（Learner 与 R-NaD 磁体锚点彻底解耦）**
  - 在 `train_policy_ppo.py` 中新增 `--trainer-state`（持久化 `optimizer.state_dict()`、跨轮 `ema`、以及 `magnet_anchor`）。
  - **解耦磁体与推进权重**：
    - 下一轮采集与继续训练使用 **Learner（或短窗快速 EMA，如有效半衰期 1 轮，而非把 60% 留在上一轮）**；
    - R-NaD 磁体锚点 $\pi_{\text{reg}}$ 使用**跨轮慢速 EMA（`decay=0.997` 跨所有迭代连续平滑，永不重置）**或每隔 $K$ 轮硬同步一次（忠实于 Perolat et al., Science 2022 R-NaD 双时间尺度理论）。
- **方案 3.2：用「关键度感知加权（Criticality-Aware Weighting）」替代盲目降权**
  - 改为使用冻结的 `old_v`（或 `v_priv`）计算基础权，且对以下关键状态**强制保底权重 `≥ 1.0`**（绝不衰减）：
    1. 低血量/斩杀线状态（`own_hp <= 0.4` 或 `foe_hp <= 0.4` 或 `feats[0, 38] >= 0.8` 明牌接近斩杀）；
    2. 高价值跳变步（`|raw_adv| > 1.0 * std`——即一念天堂/地狱的关键失误或妙手）；
    3. 换牌与结算抉择步（`phase_flag != 0`）。
  - 或在 Close-State Pool 已完成中盘焦灼重采样的前提下，直接关闭 `ppo_loss` 上的 `learnability_weights`（避免双重重加权扭曲无偏策略梯度）。
- **方案 3.3：升级为「暗手/牌库分离式 Cross-Attention 特权 Critic」（仅训练期，推理零开销）**
  - 利用 `OTRAJ007` 已记录的 `true_slot_cards`（对手每个暗手槽位的真实卡号），将特权 Critic 输入拆分为两部分：
    1. **真实暗手 Token 序列** `H_true = full_emb[true_slot_cards] + slot_feat_proj(slot_f)`（形状 `[B, K_hand, D]`）；
    2. **剩余暗牌库池化向量** `D_true = DeckAttentionPool_priv(true_opp_deck_only_bag, full_emb)`（从 `true_opp_hid_bag` 减去暗手后得到纯牌库袋）。
  - 用 1 层 `CrossAttention(Q=x_public, K/V=concat([H_true, D_true]))` 输出特权状态表示，再预测 `priv_wdl_logits`；同时用 `.detach()` 隔离主干（或用独立 `0.1×` 梯度缩放因子），避免特权梯度干扰公开策略表征。
- **方案 3.4：混合 TD($\lambda$)-WDL 价值目标 + 适度回合内 $\lambda_{\text{intra}}$ + 分阶段优势标准化**
  - **Critic 目标**：对 `wdl_head` 与 `priv_wdl_head` 采用混合软标签：
    $$y^{\text{WDL}}_t = (1 - \alpha) \cdot \text{WDL}_{\text{TD}(\lambda)}(s_t) + \alpha \cdot y^{\text{terminal}} \quad (\alpha \in [0.5, 0.7])$$
    在保持终局无偏锚定的同时大幅降低 T1-T5 的 Critic 方差（可通过 `compareGaeBaselines` 实测验证 EV 提升）。
  - **GAE 回合内系数**：将同回合内 `step_lambda` 从硬 `1.0` 改为可配参数 `intraTurnLambda = 0.85`（跨回合 `interTurnLambda = 0.95`），保留同回合内每步的独立信用分配。
  - **分阶段优势标准化**：在 `compute_gae_advantages` 中按 `phase_flag ∈ {0, 1, 2}` 分别归一化（当该阶段样本数 `>= 32` 时），避免换牌/抉择梯度被主阶段淹没或放大。
  - **在线验证集校准**：用 `split_validation_rollouts` 留出的最新在线验证轨迹（或近 2 轮滚动在线验证集）拟合 WDL 温度，替代过时的 Stage-5 轨迹。
- **方案 3.5：重构 `prefix_policy_logits` 复用主干表示 `x` 并实现批量化**
  - 将 `ReshadowOmegaModel.forward` 拆出 `encode_state(...) -> (x, wdl_logits, ...)`，在 `prefix_policy_logits` 中仅跑 **1 次** `encode_state`，再将所有前缀步打包成一个 batch 调用 `score_actions(x_expanded, ...)`——训练速度提升 3~4× 且彻底消除重复主干梯度。

---

### 维度 4：搜索算法与搜索-训练协同（当前 7.5 → 目标 10.0）

#### 4.1 源码定位问题

1. **Completed-Q 的 `c_scale = 0.15` 偏小，搜索难以翻盘过自信的错误先验**
   - `OmegaHistoryPilot.cs:37-38, 711` 与 `GumbelSearchPilot.cs:245-246` 均设 `c_visit = 50.0, c_scale = 0.15`。在预算 `N=16`（`maxVisit ≈ 2~4`）下，`qScale ≈ 7.8~8.1`。当裸网对一个错误动作给出 `logit` 差 `3.0` 时，即使搜索测出正确动作胜率高出 **+35%**，`8.0 × 0.35 = 2.80 < 3.0`，搜索仍选不出正确动作！
2. **纯在线 PPO 与搜索完全割裂，缺乏搜索引导的高阶战术发现**
   - `OmegaOnPolicyTrajectory.cs:224-225` 强制 PPO `simulations == 0`。对于影之诗 WB 中需要 4~6 步精确顺序的斩杀/解场连招，纯 0-搜索采样极难偶然踩中正奖励路径，导致 PPO 样本效率受限。
3. **敌方树响应与结算抉择存在盲区与性能瓶颈**
   - `OmegaHistoryPilot.cs:770-778` 敌方树节点固定取 `argmax(Priors)`，完全不探索敌方次优但高概率的威胁路线（如 45% 扫场 vs 40% 疾驰）。
   - `OmegaHistoryPilot.cs:385-414` 深度触底后的敌方回合模拟在循环内逐动作同步调用 `_inferencer.EvaluatePaginated`，打断 Wave Batching。
   - `OmegaHistoryPilot.cs:651-661` 树内所有 `PendingChoice` 全部贪心结算，无法搜索关键抉择分支（如三选一模式、牌库定向检索）。
4. **课程训练 R-NaD 目标混合存在双重阻尼与零概率动作复活**
   - `train_omega.py:701-715` 既把 `target_pol.clamp(min=1e-4)` 与 `log_anc` 几何混合（可能给搜索已证伪的 `0` 概率动作复活概率），又叠加了 `args.rnad_kl * loss_rnad` 的二次 KL 惩罚。

#### 4.2 达到满分的具体实施方案

- **方案 4.1：引入自适应值域缩放的 Completed-Q 变换**
  - 参考 Danihelka et al. (ICLR 2022) 与 KataGo：将 `q` 在根已访问动作集合内按标准差或 `[q_min, q_max]` 归一化（带下界 `max(0.10, q_max - q_min)` 防噪），或将 `c_scale` 调优至 `0.5~1.0`（在 12 道战术残局 + 224 局配对基准上做消融标定），确保明显高胜率动作（`ΔQ ≥ 0.15`）能果断覆盖错误先验。
- **方案 4.2：建立「在线 PPO + MuZero Reanalyze（焦灼状态搜索重分析）」混合训练闭环**
  - 在线采集仍保持 0-搜索高速生成 `OTRAJ007`（保证 PPO 比率严格为 1.0），同时从每轮 `OmegaCloseStatePool` 抽取 200~400 个最焦灼中盘状态，用 `OmegaHistoryPilot(N=32)` 离线重算 **Completed-Q 改进策略目标 $\pi_{\text{search}}$**，在 `train_policy_ppo.py` 中作为辅助蒸馏项 `reanalyze_coef * CE(pi_theta, pi_search)` 联合优化！
  - 这兼顾了**纯在线 PPO 的无偏策略梯度**与**树搜索的多步战术发现能力**，能以极低算力代价打破 0-搜索探索瓶颈。
- **方案 4.3：敌方节点 Top-2 / 温度采样 + 敌方叶模拟状态机波次批处理 + 关键抉择 2-分支展开**
  - 敌方节点按 `worldSeed` 在 Top-2 高概率动作（当次优概率 `≥ 0.20` 时）间随机选择，覆盖多种反制风险；
  - 将深度触底后的敌方回合模拟改造成按步推进的 Wave Batch 状态机（所有待模拟叶子的第 `k` 步敌方动作合并为一次 `EvaluateBatchAsync`），消除同步单条推理瓶颈；
  - 对 `PendingChoice` 中 Top-2 概率接近（`p2 / p1 >= 0.35`）的节点允许在搜索树中按 2 分支展开。
- **方案 4.4：清理 `train_omega.py` 的 R-NaD 双重阻尼**
  - 保留清晰的单一机制：要么仅在 `target_pol > 1e-3` 的合法支撑集上做锚点平滑，要么直接使用纯 KL 阻尼 `rnad_kl * KL(pi || pi_anc)` 而不再篡改搜索目标分布。

---

### 维度 5：联赛演化、数据采样与快照蒸馏（当前 7.0 → 目标 10.0）

#### 5.1 源码定位问题

1. **直接崩溃 Bug：`distill_snapshot_pool.py:260` 未导入 `numpy`**
   - 第 260 行调用了 `np.random.seed(args.seed)`，但文件顶部（lines 1-28）从未 `import numpy as np`，直接从 CLI 运行（包括 `run_v2_ppo_sprint.py:264` 调用）必抛 `NameError`。
2. **快照池蒸馏等权平均弱快照 + 特殊决策集中在 Epoch 末尾**
   - `run_v2_ppo_sprint.py:135, 237, 266` 将起点 `iter0_pt` 与所有后续模型以完全相同的权重 `1/N` 蒸馏，拖累已进化出的强模型；
   - `distill_snapshot_pool.py:319-348` 先跑完所有单页主阶段样本，最后才集中跑所有 `special_decisions`（换牌/多选/宽动作），导致每个 Epoch 结束前的最后若干步权重被换牌/抉择样本主导。
3. **采集配对错位与单轮样本量偏小**
   - `OmegaOnPolicyTrajectory.cs:330, 343-344`：`pairIdx = g / 2`，但 4 局区块是 `g / 4`（`mainSeat = g % 2, firstPlayer = (g / 2) % 2`），导致同一个 4 局块内前两局与后两局用了**两副不同的牌表对**，未能实现“同牌表对四局完整先后手互换”的方差缩减。
   - `run_v2_ppo_sprint.py:62` 默认 `games_per_iter = 80`（跨 28 职业格 × 3 对手），每轮数据量过小，策略梯度信噪比低。
4. **联赛缺少 Exploiter 角色 & 构筑代理未复用主模型 AST 表征**
   - `pfsp_league.py` 仅在历史快照间采样，缺少专门针对当前主智能体弱势对阵训练的 **Exploiter**；
   - `surrogate_cmamae.py:118-120` 用 64 桶哈希编码 AST Token，未利用 `ReshadowOmegaModel` 已训练好的 `ast_only_emb`。

#### 5.2 达到满分的具体实施方案

- **方案 5.1：立即修复 `distill_snapshot_pool.py` 并升级加权交错蒸馏**
  - 补上 `import numpy as np`；
  - 将 `single_idx` 切片与 `special_decisions` 切片按 batch 粒度统一混洗交错更新；
  - 改为 **质量/近期加权集成**：按 Elo 或晋升胜率赋予教师权重 $w_i \propto \exp(\beta \cdot \text{Elo}_i / 400)$，并剔除低于当前最佳超过一定阈值的早期弱快照（如 `iter0`）。
- **方案 5.2：修复 4 局块牌表配对 + 扩大每轮有效样本量**
  - 将 `OmegaOnPolicyTrajectory.cs:330` 改为 `int pairIdx = g / 4;`，使每个 4 局块在同一副牌表对上完整覆盖 `(席位0先/后, 席位1先/后)`，显著降低对局分配方差；
  - 将默认 `games_per_iter` 提升至 `256~512`（并按职业对阵格分层采样，而非纯随机抽牌表，确保 28 个职业格均衡覆盖）。
- **方案 5.3：引入轻量 League Exploiter（专攻弱势职业格）**
  - 每隔 4~6 轮 PPO，从 `PfspLeague.strata` 找出主智能体胜率最低的 2 个职业对阵，克隆主权重用少量局数（如 120 局）单向训练一个 `specialist/exploiter` 针对主智能体弱点，再注册回 `PfspLeague` 倒逼主智能体补齐短板。
- **方案 5.4：打通 `SymbolicAstEncoder` → `DeckSetEncoder` 表征迁移**
  - 在 `surrogate_cmamae.py` 中支持传入 `--omega-ckpt` 导出冻结的 `ast_only_emb`（经 PCA 或线性投影至 64 维）拼接进 `card_feats`，使构筑演化代理直接继承对弈网络学到的卡牌战术语义，显著提升新卡构筑预测相关性。

---

### 维度 6：优化器、稳定性与系统吞吐（当前 8.0 → 目标 10.0）

#### 6.1 源码定位问题

1. **PPO 缺少跨轮优化器继承与自适应 KL 惩罚（`adaptive_kl_coef`）**
   - `train_policy_ppo.py:1397, 1245-1251` 每轮新建优化器；且 `kl_lr_target` 只会单向把 LR 乘 `0.7` 衰减，不会在 KL 过小时恢复，也不动态调节 `magnet_kl_coef`。
2. **C# 推理期换牌/多选重复运行完整主干**
   - `OmegaHistoryPilot.cs:135, 168` 在 `SampleMulligan` 与 `ChoosePending` 的每一步前缀都调用 `_inferencer.Evaluate(WithSelectionPrefix(...))`，导致 4 张换牌跑 4 次完整 4/6 层 Transformer。
3. **默认配置与语义模式分裂**
   - `omega_core.py:27-29` 默认 `d=192, h=6, L=4, semanticMode="legacy"`，而 `train_omega.py:206-209, 981` 默认 `d=128, h=4, L=3, semanticMode="ordered"`，极易在无意中混用架构规格。
4. **同步串行 Sprint 管线硬件利用率低**
   - `run_v2_ppo_sprint.py` 顺序执行“C# SIMD 采集（GPU 闲置）→ Python GPU 训练（CPU 闲置）→ 校准 → 评估”，单位墙钟时间吞吐受限。

#### 6.2 达到满分的具体实施方案

- **方案 6.1：`NativeSimdInferencer` 两阶段状态/动作解耦推理**
  - 新增 `EncodeStateOnly(obs) -> CachedState` 与 `ScoreActionsFromState(cachedState, obs) -> float[]`，在 `SampleMulligan` 和 `ChoosePending` 中只执行 1 次主干前向，后续前缀步仅重跑指针头 + `ActionSetAttention`，降低换牌/多选推理延迟 **65%~75%**。
- **方案 6.2：PPO 自适应学习率/KL 控制与状态持久化**
  - 持久化 `HybridMuonAdamW` 状态；引入 **Schulman Adaptive KL + 双向 LR 调控**（KL 过高降 LR / 升 `magnet_kl_coef`，KL 持续偏低则温和回升 LR 至基准值），避免短程冲刺后期学习率锁死在极小值。
- **方案 6.3：统一架构默认值 + 流水线异步化**
  - 将 `omega_core.py` 与 `train_omega.py` 的默认尺寸和 `semanticMode="ordered"` 统一到单一配置常量；
  - 在多轮 PPO 中支持“后台评估/校准与下一轮采集重叠”，并允许在线采集在大批量下通过 CUDA Graph 守护进程加速（与 SIMD 误差 `< 1e-4` 且共享比率门禁）。

---

### 维度 7：评估科学性与防泄露工程（当前 9.0 → 目标 10.0）

#### 7.1 源码定位问题

1. **Hoeffding 95% 区间过保守，小幅持续进步难以通过晋升门禁**
   - `README.md:250` 实测 448 局（28 职业格 × 4 块）得分 `52.01%`，但分层 Hoeffding 95% 区间宽达 `[39.18%, 64.84%]`（半宽 `±12.83%`）！在固定 28 职业格的 4 局配对块设计下，块内配对已大幅消除了先后手与牌表方差，但 Hoeffding 界完全忽略了实际块间方差，导致统计学功效（Power）偏低——模型实际提升了 +3% 胜率却经常无法通过晋升检查。
2. **缺少跨轮 RL 训练健康度遥测（Telemetry）**
   - 目前只有每轮结束的汇总 JSON，缺乏关键 RL 诊断曲线的自动比对告警（如：分阶段策略熵坍缩、`V_priv` 相对 `V_pub` 的 EV 增益、EMA 与 Learner 策略 KL 距离、12 道残局逐轮退化检测）。

#### 7.2 达到满分的具体实施方案

- **方案 7.1：升级为「分层配对 Empirical Bernstein / Studentized Bootstrap 区间 + SPRT 序贯早停」**
  - 仍以 4 局配对块为独立统计单元（严格保留无泄露与等权职业格协议），但用**分层配对 Studentized Bootstrap（或 Empirical Bernstein 界）**利用真实块方差计算 95% CI：在同等 448 局下可将区间半宽从 `±12.8%` 收窄至 **`±4.5%~5.5%`**；
  - 对晋升门禁引入 **SPRT（序贯概率比检验，`H0: p <= 0.50` vs `H1: p >= 0.53`）**：明显退化或明显提升的候选在 112~224 局即可提前判定，把算力留给焦灼边界候选。
- **方案 7.2：自动输出跨轮 RL 遥测报告**
  - 在 `run_v2_ppo_sprint.py` 汇总中自动追踪每轮：`phase_entropy(main/mulligan/choice)`、`ev_priv - ev_pub`、`learner_vs_ema_kl`、`ratio_clip_frac`、`missed_lethal_rate` 与相对 `sentinel` 锚点池的 BayesElo 曲线，任一指标异常即触发告警。

---

## 三、实施优先级路线图（按「投入产出比 / 对训练效果的直接增益」排序）

| 优先级 | 编号 | 改动项 | 预计对训练效果的直接收益 | 改造复杂度 |
|---|---|---|---|---|
| **P0（立即修复）** | 5.1a | 修复 `distill_snapshot_pool.py` 缺失 `import numpy as np` | 消除 CLI 蒸馏必现崩溃 | 极低（1 行） |
| **P0（立即修复）** | 3.1 | PPO 跨轮持久化 Optimizer/EMA，解耦 R-NaD 磁体与推进权重 | **找回被 EMA 重置吞掉的 ~60% 策略更新** | 低 |
| **P0（立即修复）** | 3.2 | 修正 `learnability_weights`（斩杀/绝境/高优势步豁免衰减） | 显著降低错斩率、提升终局转化与防斩杀 | 低 |
| **P0（立即修复）** | 2.2a | 统一 PPO 信念损失为 Masked BCE-with-logits（替代 Smooth L1） | 防止 PPO 阶段稀疏暗牌信念塌缩 | 低 |
| **P0（立即修复）** | 4.1 | 校准 Gumbel Completed-Q `c_scale`（`0.15 → 0.5~1.0` 或值域归一化） | 释放树搜索纠错能力，突破错误先验束缚 | 低 |
| **P0（立即修复）** | 5.2a | 修复 `OmegaOnPolicyTrajectory.cs` `pairIdx = g / 4` + 蒸馏剔除弱旧快照/交错采样 | 降低采集方差、避免弱 `iter0` 拉低终模 | 低 |
| **P1（核心提效）** | 1.1 | `zone_emb(16, D)` + `own_clan_emb` + `card_meta` one-hot 化 | 消除 15× 线性区位畸变，全面提升策略/价值/信念拟合力 | 中（需 RNETv215） |
| **P1（核心提效）** | 3.3 | 暗手/牌库分离式 Cross-Attention 特权 Critic（推理零开销） | 大幅提升 `V_priv` 解释方差，降低 PPO GAE 噪声 | 中（纯 Python） |
| **P1（核心提效）** | 3.4 | 混合 TD($\lambda$)-WDL 价值目标 + `intraTurnLambda=0.85` + 分阶段优势标准化 + 在线集温度校准 | 改善前中期信用分配与价值校准 | 中 |
| **P1（核心提效）** | 3.5 + 6.1 | `prefix_policy_logits` 与 C# `SampleMulligan/ChoosePending` 复用主干 `x` | 训练与推理吞吐大幅提升，支持 3~4× 更大单轮局数 | 中 |
| **P1（核心提效）** | 4.2 | 在线 PPO + 焦灼池 `Gumbel(N=32)` Reanalyze 辅助蒸馏闭环 | 结合在线策略梯度与多步搜索发现能力，突破连招天花板 | 中 |
| **P2（上限突破）** | 1.2 + 2.1 | 有向树边 + 4-Query AST 池化 + 语义点积零样本信念头 | 显著增强新卡包/留出卡零样本泛化与暗牌推断精度 | 中高 |
| **P2（上限突破）** | 1.3 + 2.3 | 墓地摘要 Token + 敌方 ExtraPP + 暗手槽间注意力与威胁摘要 | 补全影之诗 WB 复杂职业机制的决策信息闭环 | 中高 |
| **P2（上限突破）** | 5.3 + 5.4 + 7.1 | League Exploiter + AST 迁移至构筑代理 + Stratified Paired Bootstrap/SPRT | 打破 7 职业循环瓶颈，提高晋升评估统计功效 | 中高 |

---

## 四、推荐验证闭环（如何确认每一项改动真正提升了训练效果）

建议严格按 **P0 → P1 → P2** 分批落地，每批固定初始权重、留出牌组与评估种子，运行以下三项对照验证：
1. **P0 验证（纯算法修复，零架构变更）**：直接复用现有 `RNETv214` 权重跑 4 轮 PPO（每轮 256 局），对比修复前后的 `ev_priv`、12 道战术残局、32 局公平教师胜率（重点看 `missed_lethal`）与 448 局 Stratified Paired Bootstrap 胜率区间；
2. **P1 验证（表征 + 特权 Critic + Reanalyze）**：在相同训练步数预算下，对比 `V_priv` 解释方差提升幅度、早期回合（T1-T4）Brier Score 下降幅度，以及 `bare` vs `bare` 配对胜率净增益；
3. **P2 验证（零样本泛化 + 生态上限）**：在 Panel C 未见卡留出集上对比 AST 语义信念召回率与零样本对弈 `skill_gap`，并在 7 职业动态种群模拟中检验 Exploiter 对非传递循环的抑制效果。
