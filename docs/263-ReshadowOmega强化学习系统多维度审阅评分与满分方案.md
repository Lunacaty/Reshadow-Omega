# 263 - Reshadow-Omega 强化学习系统多维度审阅评分与满分方案

> **审阅范围**：基于当前源码（Omega V5 / `RNETv220` / `OTRAJ008–009`）独立审阅 Python 训练/模型/联赛层（`tools/reshadow_omega/`）与 C# 编码/推理/搜索/采集层（`tools/decksearch/Omega/`）。
> **审阅原则**：
> 1. 既有权重与旧契约未取得理想棋力，**完全不考虑向后兼容**；
> 2. 聚焦**训练效果（棋力上限与收敛稳定性）、训练/推理速率（GPU/CPU 吞吐）与拖累训练的隐蔽 BUG**；
> 3. **拒绝过度工程化**：不新增校验、历史追踪、模型档案/注册表等训练成功后才需要的附属功能，优先做减法与高性价比改造，避免无限期推迟正式开训。

---

## 一、多维度综合评分

| 评估维度 | 当前评分 | 满分目标 | 核心短板一句话总结 |
|---|---:|---:|---|
| **1. 神经网络架构与特征表征** | **7.2 / 10** | 10.0 | 信念槽位查询缺线性投影；非连续 `[B,L,H,S,S]` 关系偏置打断 FlashAttention2；`ActionSetBlock` 双重初始化衰减；部分核心局势特征漏编/混淆 |
| **2. 强化学习算法与训练稳定性** | **6.5 / 10** | 10.0 | 强制单动作步污染 GAE 链；`w_learn` 破坏零均值与磁体 KL 对齐；Stage 5 辅助损失（~2×策略损失）压垮主干；`ema_td` 离策略自举 |
| **3. 搜索算法与自博弈数据质量** | **5.8 / 10** | 10.0 | **全系统最大短板**：Stage 5 `GumbelSearchPilot` 实为 1-ply 扁平推演且 `N=1` 噪声被 `scale=10` 放大；`OmegaHistoryPilot(N=32)` 波次碰撞且无斩杀/抉择/换牌搜索 |
| **4. 训练与推理吞吐效率** | **6.4 / 10** | 10.0 | CUDA 守护进程缺跨客户端合批、11 遍 AoS 拷贝、`OMG8` 退回 Eager；PPO 每轮 4–5 遍全集前向 + 逐批 `.tolist()` 同步；C# 采集全局 `poolLock` 与 `O(N)` 锁内重建 |
| **5. 课程编排、联赛演化与代码健康度** | **6.8 / 10** | 10.0 | 前 4 轮 PFSP 池为空；4 轮一刀切回滚；`train_exploiter.py` `wideSimdReplay` 逻辑反了且后评估走 CPU；`CreateAdaptedForPool` 空引用崩溃 BUG |
| **加权总评** | **6.5 / 10** | **10.0** | 工程底座与 V5 梯度稳定设计扎实，但**搜索质量、吞吐瓶颈与若干静默 BUG** 直接限制了实测棋力（Stage 5 裸网反降 75.4%→68.3%，Gate-5A 仅 38.4%） |

---

## 二、取舍原则与开训前止损红线（防臃肿清单）

为避免项目陷入“无限重构—永不开训”的死循环，本文所有方案严格分为两档，并明确**砍掉/不做项**：

- **Tier 1（开训前必改，高 ROI，预计 1–2 天收口）**：修复直接导致崩溃、棋力倒退、算力白白浪费 2–3× 的 P0/高危 P1 问题。改完即刻开跑首轮正式 V5 基线。
- **Tier 2（首轮基线出分后冲满分）**：需要改编码契约或较大结构重构的进阶项，待 Tier 1 跑出稳定正向曲线后再分批合入。
- **明确不做（防臃肿）**：
  - 不加任何新的模型版本管理、血统档案、实验注册表、额外离线诊断脚本或额外数据校验。
  - 不保留旧权重兼容分支；能直接删除的冗余模块（如 `tree_qkv`、`wdl_deck_dropout`、`privileged_logits` 死代码、`compact_positions` 死缓冲）直接删除。

---

## 三、维度 1：神经网络架构与特征表征（7.2 → 10.0）

### 3.1 [P0 · Tier 1] 信念暗手槽位查询的双重 SiLU 无投影瓶颈
- **位置**：`tools/reshadow_omega/omega_core.py:973, 1049-1050`
- **问题**：
  ```python
  bel_h = F.silu(self.bel_hid(bel_in))
  slot_q = F.silu(self.bel_slot_feat(slot_f4)) + bel_h.unsqueeze(1)
  raw_dots = torch.matmul(slot_q, ast_only_emb.t()) / math.sqrt(self.d_model)
  ```
  两项求和均直接来自 `F.silu`（值域下界 `-0.2785`），导致 `slot_q` 每一维都被强行锁死在 `>= -0.557` 的单侧正半轴，却直接与 RMSNorm 后零均值、正负对称的 `ast_only_emb` 做点积；同时 `bel_h` 被迫同时承担 `bel_deck`、原型门控、上下文输出和槽位查询四个空间的表示。
- **满分方案**：
  - 新增一层无激活线性投影 `self.bel_slot_query = nn.Linear(d_model, d_model)`，改为 `slot_q = self.bel_slot_query(F.silu(self.bel_slot_feat(slot_f4)) + bel_h.unsqueeze(1))`（C# SIMD 侧同步加一次 `D×D` 矩阵乘，仅对 `<=9` 个暗手槽执行，开销可忽略）。

### 3.2 [P0 · Tier 1] 非连续稠密 `[B, L, H, S, S]` 实体关系偏置打断 FlashAttention2
- **位置**：`tools/reshadow_omega/omega_core.py:395-399, 911-912, 1095-1097`
- **问题**：
  1. `relation` 布局为 `[B, L, H, S, S]`，循环中传入 `relation[:, li]` 是沿 dim 0 切片的**非连续跨步视图**，触发 PyTorch SDPA 隐式拷贝或回退至未融合 Math 核；
  2. 6 层每层一份稠密浮点 `[B, H, 64, 64]` 偏置在 `B=256` 下单次前向即占 **100–200 MB 显存**，且强制关闭 FlashAttention2，而实际非零项仅占场上随从对（通常仅 2–10 个 Token）；
  3. `entity_relation = nn.Embedding(16, L*H)` 中奇数项 `7, 9, 11, 13, 15` 永不使用。
- **满分方案**：
  - **Tier 1 速改（显存降 6× + 恢复连续内存）**：只计算一份共享的 `[B, H, S, S]`（或直接 permute 为 `[L, B, H, S, S].contiguous()`），若是共享一份 + 每层可学习标量门 `layer_rel_scale[L, H]`，既保留每层独立强度又减少 6× 显存与带宽开销。
  - **Tier 2 终极加速**：验证是否可将随从对攻/守护交互信息编码进 Token 特征或轻量稀疏图聚合层，让 6 层主干彻底改用纯布尔 `pad_mask` 走满速 FlashAttention2。

### 3.3 [P0 · Tier 1] `ActionSetBlock` 双重初始化衰减、残差流误加 SiLU 与重复 `[B, A, A]` 掩码
- **位置**：`tools/reshadow_omega/omega_core.py:455, 494-495, 508-541, 1208-1210`
- **问题**：
  1. `ffn_down.weight` 用 `std=0.02` 初始化，前向又乘 `self.ffn_scale=0.1`，等效初始化幅值仅 `0.002×`，且 `gate`/`ffn_scale` 是 0D AdamW 标量（`lr=3e-4`），前数千步几乎堵死动作交互 FFN 梯度；
  2. `joint = F.silu(self.act_in_norm(...))` 把 SiLU 直接套在进入 Pre-RMSNorm 残差流的输入上，使初始动作残差流单侧偏移；
  3. `_action_relation_bias` 在两层 `ActionSetBlock` 中各自构造 5 个 `[B, A, A]` `int64` 张量，宽动作（`A=512..4096`）带宽浪费翻倍；且 `dst_pos = act_dst > 0` 忽略了 `explicit_destination`（融合/Token 0）。
- **满分方案**：
  - 移除 `self.gate` 与 `self.ffn_scale`（或初始化为 `1.0` 并对 `wo`/`ffn_down` 使用标准 `1/sqrt(2*2)` 残差缩放）；
  - L1208 改为 `joint = self.act_in_norm(s_h + d_h + bilinear + k_h + a_h + ctx_vec)`（去掉外层 `F.silu`）；
  - 在 `score_actions` 中用 `uint8` **一次性**算好动作关系索引 `key`（对齐 `explicit_destination`），传入两层 `ActionSetBlock` 复用。

### 3.4 [P1 · Tier 1] 清理拖慢/阻碍从零训练的遗留结构（做减法）
- **位置**：`omega_core.py:178-189, 270-295, 418, 611-680, 974-991, 1010-1014, 1102-1109`
- **问题与方案**：
  1. **删除 `wdl_deck_dropout`（或前移至主干前）**：当前在 6 层主干**之后**把 `hx[:, 2]` 清零（L1103），此时 `hx[:, 0/1]` 早已通过注意力吸收了牌库信息，清零 `hx[:, 2]` 不仅藏不住牌库，还随机抹掉己方 HP/PP/EP 并迫使 `wdl_hid` 多跑一次前向。建议直接移除或改在 L1014 仅遮蔽 `my_deck_vec`。
  2. **删除 `SymbolicAstEncoder` 冗余的 `tree_qkv` 预注意力层**：紧随其后的 2 层 `AstTransformerLayer` 已经完整接收 `tree_bias + pos_bias + meta_root_bias`。由于训练每步全卡表重算 AST，砍掉 `tree_qkv` 可直接省 ~25–30% AST 编码耗时与显存。
  3. **取消从零训练期的非残差零初始化**：`bel_ctx_out`、`bel_history_proj`、`bel_card_query`、`deck_pool.q_cond`、`priv_slot_proj` 原本是为旧权重微调设计的零初始化；既有权重已弃用，改为小标准差正态初始化（`std=0.02`）以在 Step 0 即打通梯度（仅保留 `ada_proj` 与残差 `priv_wdl_head[2]` 零初始化）。
  4. **校准 `bel_deck.bias` 并修正 `keep_bel` 缩放**：`bel_deck.bias` 初始化为 `-2.30`（对齐约 92–95% 卡不在对手牌库的真实先验），避免前期浪费大量步数压低全表偏置；`keep_bel`（L974-991）按 `1/(1-p)` 做反向缩放以消除训练/推理期望偏移。
  5. **`project_slot_capacity` 避免训练期重复 FP32 Softmax**（L764, 785）：`base_probs = F.softmax(...)` 算一次，`no_grad` 内复用 `base_probs.detach()`。

### 3.5 [P1 · Tier 1/2] `OmegaEncoder.cs` 核心规则特征修复与补齐
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs`
- **Tier 1 必修 BUG（不改维度，零契约成本）**：
  1. **`PendingChoice` 费用漏用有效费**（L1155）：`ent.Cost / 10f` 改为 `s.EffectiveCost(ent) / 10f`，否则增幅/减费卡在墓地/牌库/抉择目标中被错看成原费；
  2. **`PendingChoice` 元数据写错槽位**（L966-970）：注释写 Token 0，代码却写进了 `2 * EntityFeatureDim`（Token 2），导致读取 Token 0 的 AdaLN（`cond_proj`）完全看不到当前抉择类型与最小/最大选择数；
  3. **`feats[20]/feats[21]` 进化标志未校验剩余 EP/SEP**（L1496-1497）：改为 `s.IsEvolveUnlocked(viewer) && !own.ManualEvolvedThisTurn && own.EpCounter > 0`（超进化同理判 `SepCounter > 0`）；
  4. **`teamHasImmediateFaceLethal` 被任意伤害修正一刀切关闭**（L441-445）：既然 L381-410 已精确计算 `EffectiveFaceDamage`，不应在 `foeDamageMods.Count > 0` 时强行置 `false`；
  5. **复用浪费槽位补齐关键特征**：`feats[o + 36]`（L2056）在每个可见实体上重复写己方墓地数（Token 1/2 已有），可直接替换为 **`canAttackFace` 与 `canAttackFollower` 拆分**（修复 L2020-2023 突进与疾驰混写）；Token 0 补齐**剩余场面空位数 `(5 - own.Board.Count) / 5f`**（铺场/连击/超越/鱼丸卡组刚需）。
- **Tier 2 进阶项**：
  - 区分 Zone 特征投影（Global / Leader / Entity / History / HiddenSlot 走分块或独立投影，解除当前 64 槽共享同一 `_featProjW` 导致的语义碰撞）；
  - `ResolvePreActionModeOptions`（L1181-1208）支持嵌套/连续第二个 `SelectMode` 分支；攻击随从战斗预览接入 `QueryDamageModifiers`（L579-582）；`FuseCards` 关系偏置纳入全部融合素材。

---

## 四、维度 2：强化学习算法与训练稳定性（6.5 → 10.0）

### 4.1 [P0 · Tier 1] 根治 Stage 5 课程训练“越训越弱”（75.4% → 68.3%）的损失失衡
- **位置**：`tools/reshadow_omega/train_omega.py:318, 393-400, 510, 748-750, 787-803, 910-922, 1118-1122`
- **根因诊断**：
  1. **辅助/价值损失总和达策略损失的 ~2×**：`hl_row` 把两个 15-bin 交叉熵**相加**（~4.5–5.4 nats），CLI 默认 `hl_w=0.15`（与代码中 `getattr(..., 0.05)` 默认值还不一致！），叠加 `0.50*wdl + 0.35*bel + 0.10*aux + 0.35*priv`，非策略损失合计 `~2.0` 压过 `loss_pol ~ 1.0`，且全部反传至共享主干，用低质量自对弈终局噪声冲垮了 Stage 4 学到的战术策略表征；
  2. **验证选模污染**：`val_data = np.concatenate([val_data, bc_val])` 把旧 BC 验证集拼进当前 Stage 5 验证集，且 `valComposite` 用含目标熵 $H(\pi_{\text{target}})$ 的原始 CE 且忽略 `rnad_kl`；
  3. **微调 LR 过猛**：Stage 5 默认沿用从零训练的 `--lr 1.5e-3`（Muon 高达 `5.25e-3`，为 PPO 的 10×）且每代重置 Cosine；
  4. **`exit_margin_boost` 放大噪声搜索覆写**：在低模拟 Gumbel 自对弈中，搜索与裸网意见不一致时反而加权，把高方差噪声错步放大写入策略头。
- **满分方案**：
  - 将 `hl_row` 改为两头**均值**，Stage 5 微调下调非策略权重（`wdl_w=0.25, bel_w=0.15, hl_w=0.05, aux_w=0.05`）或直接对 `aux_head`/`hl_gauss_head` 施加 `.detach()`（仅保留主干对 WDL 和策略的共享）；统一 CLI 与代码默认值；
  - 验证指标分离 `active_val` 与 `bc_val`，策略验证改用**真 KL**（减去目标熵），避免因不同阶段目标熵不同导致选模失真；
  - Stage 5 微调默认 `lr=2e-4`（Muon `~7e-4`），关闭低模拟下的 `exit_margin_boost`。

### 4.2 [P0 · Tier 1] 修复在线 PPO 的 GAE 污染、加权偏移与磁体 KL 权重错配
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:780-819, 1698-1741, 2385-2419`
- **问题**：
  1. **强制单动作步留在 GAE 递归链中**：`gae_free_mask = (action_count > 1)` 仅用于归一化，**未过滤 `gae_groups`**。每个强制 `EndTurn` 或唯一目标抉择都在 TD($\lambda$) 链中插入额外一层 $\lambda$ 衰减与 Critic 估值噪声；
  2. **`w_learn` 破坏优势零均值**：优势在均匀权重下标准化后再乘 `w_learn * pol_is_b`，当接近 50% 局面的 Critic 偏差与碾压局不同时，$\mathbb{E}[w_{\text{learn}} A] \neq 0$，引入虚假策略梯度基线漂移；
  3. **分阶段硬阈值 z-score 放大换牌噪声**：Mulligan（`phase==1`）经 8–10 回合衰减后原始优势方差极小，单独拉成方差 1 会把极噪的 T0 换牌信用放大 ~2×；`PendingChoice` 在 64 样本处存在硬跳变；
  4. **磁体 KL 未乘 `w_learn`**：`ppo_loss`/`ent_loss` 乘了 `w_learn * pol_is_b`，而 `magnet_loss` 仅乘 `active_pol_f`。在优势明确/残局斩杀局面（`w_learn` 低至 0.15），磁体 KL 相对 PPO 拉力暴增 **6.7×**，把斩杀/确定局面死死锁在旧策略上。
- **满分方案**：
  - 在 GAE 递归前压缩掉非终局的 `action_count <= 1` 步（将终局奖励保留在最后一个自由决策步上），彻底消除空回合衰减与伪自举；
  - 按 `w = w_learn * pol_is_b` 计算**加权均值与加权标准差**来归一化优势（或在每个 minibatch 内对 `action_adv` 按 `action_weight` 去中心化）；
  - 取消分阶段独立 z-score，统一使用全局加权标准化（或用先验样本数 $N_0=256$ 向全局统计量收缩，并对 Mulligan 缩放系数设上限 `<= 1.0`）；
  - `magnet_loss` 乘以与 `ppo_loss` 一致的 `row_weight`（至少乘 `w_learn`）。

### 4.3 [P1 · Tier 1] 修复 `ema_td` 离策略自举与搜索重分析失控
- **位置**：`train_policy_ppo.py:1829-1848, 2045-2146, 2522-2530`；`search_reanalysis.py:107-131`
- **问题**：
  1. `valueTargetMode == "ema_td"` 用滞后 3–4 轮的 `ema.shadow` 为当前行为策略算 TD($\lambda$) 目标，数学上是**离策略估计** $V^{\pi_{\text{EMA}}}$ 而非 $V^{\pi_{\text{old}}}$，且浪费一整遍无双缓冲的全集前向；
  2. `search_kl` 直接推策略 logits 却不受信任域监控，常把下一批 PPO 的 `approx_kl` 顶爆从而触发 `actor_stopped=True` 提前中止整轮 PPO；且 `search_batches` 在每个 PPO epoch 重复跑两遍，v1（MSE）与 v2（WDL CE）价值损失量级差 ~10×。
- **满分方案**：
  - `ema_td` 直接复用更新前 `verify_ppo_ratio_unity` 已经算好的当前行为模型 `value_tables=(pub, priv)` 做 TD($\lambda$) 自举——**同时修复离策略偏差并白嫖删掉一整遍全集前向**；
  - `search_kl` 仅在 Epoch 1 执行（或按 `max(0, 1 - ema_kl_val / target_kl)` 动态门控），并将 v1 MSE 统一换为 BCE 或乘 `4.0` 对齐量级。

### 4.4 [P1 · Tier 1] 修正 `HybridMuonAdamW` 权重衰减白名单与参数分类
- **位置**：`tools/reshadow_omega/omega_optim.py:127-135, 183-187`
- **问题**：
  1. `adam_decay_exempt` 豁免了 `ada_proj.weight`、`q_cond.weight`、`bel_history_proj.weight`、`bel_ctx_out.weight`、`bel_card_query.weight`、`bel_prototypes.weight` 等**超过 100 万个 2D 线性矩阵参数**，长程 RL 易出现权重范数漂移与可塑性丧失；
  2. `transition_head.0.weight` 漏出排除列表被分给了 Muon，而同头的 `transition_head.2.weight` 在 AdamW，优化器分裂。
- **满分方案**：
  - **Tier 1 速修**：将 `adam_decay_exempt` 收紧为仅豁免 1D 参数（bias / RMSNorm / 标量 gate）与嵌入/偏置查表，恢复 `ada_proj.weight`、`q_cond.weight`、`bel_history_proj.weight`、`bel_card_query.weight`、`bel_prototypes.weight` 等 2D 线性层的正常 Weight Decay；注：258 §1.3 将 `bel_ctx_out.` 豁免是因其当时采用零初始化，若按 §3.4 将其改为 `std=0.02` 正常初始化，则同步恢复 Weight Decay（否则保持豁免，不回退 258）；
  - 将 `name.startswith(("aux_head.", "hl_gauss_head.", "transition_head."))` 统一归入 AdamW。

---

## 五、维度 3：搜索算法与自博弈数据质量（5.8 → 10.0）

> 这是当前系统**棋力掉链子最严重**的维度：Stage 4 仅靠单步裸网已达 75.4% vs 贪心，而 Stage 5 自博弈后裸网反降至 68.3%，且搜索评估 Gate-5A 对集束教师仅 38.4%。

### 5.1 [P0 · Tier 1] 根治 Stage 5 `GumbelSearchPilot` 的 1-ply 扁平推演与 `N=1` 噪声放大
- **位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:432-546, 728-729, 897-911, 997-1011, 1141-1345`；`OmegaTrainingPipeline.cs:871-910, 2047-2109`
- **根因链条**：
  1. **1-ply 伪树搜索**：根部只做扁平 Sequential Halving（`m <= 6`），执行 1 步根动作后，己方后续动作与对手回合全部用**裸网贪心 argmax** 跑完，没有任何多步树展开——对影之诗这种单回合 3–8 步的组合卡牌游戏，无法发现多步连招/解场交换；
  2. **`N=1` 单样本 MC 噪声被 `scale=10.0` 暴力放大**：`stage5Sims=24, m=6` 下 Phase 0 每候选仅 **1 次**随机决定化推演即淘汰一半候选；更致命的是 L997-1008 对所有已访问动作（含 `visitCounts[a] == 1`）统一乘 `scale = (12 + 8) * 0.5 = 10.0`——单次坏抽牌（$\Delta Q = -0.20$）直接把该动作 logit 砸低 `-2.0`（概率变 0.13×），制造海量高噪声蒸馏标签；
  3. **抉择与换牌自我确认漂移**：`AnswerPendingChoiceAsync`（L728-729）在未入队抉择上把**裸网自身先验 `probs`** 记为 `ValidTarget`；`MulliganAsync` 仅用 2 次随机抽牌评估 4 种换牌掩码；
  4. **课程失血**：Gen 2–3 扔掉了 720 局 BC + 420 局 DAgger，85% 换成每代仅 280 局的高噪声 1-ply 自对弈，且 R-NaD 锚定在漂移的 `currentCkpt` 上。
- **满分方案（对齐 259/262 退役 `GumbelSearchPilot` 路线，不再向旧搜索器大投精力）**：
  - **直接统一收口至 `OmegaHistoryPilot`**：不再为 `GumbelSearchPilot` 开发新特性；将 Stage 5 自对弈（若仍保留）与评估统一迁至升级后的 `OmegaHistoryPilot`（见 5.2），彻底消除双搜索器维护与训评不一致；
  - **若过渡期仍跑一次 `GumbelSearchPilot` 的最小止血**：对 Completed-Q 施加访问数收缩 `q_shrunk(a) = (N(a)*Q(a) + 4*vMix) / (N(a) + 4)`；未做真实搜索的 `AnswerPendingChoice` 强制 `ValidTarget = false`；关闭 2-rep 高噪声换牌搜索；
  - **课程路线取舍（对齐 260/262 共识）**：Stage 4-BC → Strong DAgger 后，若 Stage 5 仅作短程热身（保留 257–259/262 要求的 10%–15% DAgger/BC 回放防灾难性遗忘），尽快切入高吞吐在线 SPO/PPO + PFSP + 搜索重分析主循环。

### 5.2 [P0 · Tier 1] 修复 `OmegaHistoryPilot` 波次碰撞、缺斩杀/抉择与强行空过
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:215-290, 417-439, 617-641, 795-802, 1053-1192`
- **问题**：
  1. **波次碰撞导致树深枯竭**：`N=32, leafBatchSize=8` 下，第 0 轮 8 候选各仅 1 模拟即淘汰 4 个；第 2 轮仅剩 2 候选却同波次发 8 个 walker，导致 4 个 walker 撞在同一个未展开子节点上浪费预算，实际树深仅 2–3 步（远逊于集束教师 `w=5, d=4`）；
  2. **缺三大关键战术能力**：没有 `ExactLethalVerifier` / 立即场攻斩杀检测，且 `ChoosePendingAsync` 与 `SampleMulliganAsync` 在 `N=32` 下仍做 **0 搜索**；
  3. **尾部截断强行 `EndTurn` 漏打脸**：`CompleteOwnTurnTailsAsync` 仅走 6 步（敌方 8 步）后直接强行 `EndTurn`，**未调用 `SelectSafeFreeFaceAttack`**，连击/后期回合白白浪费场攻。
- **满分方案（尊重 261/262 `_fastLeafEval` 按预算分档，绝不回退）**：
  - 将单树内 `leafBatchSize` 降至 `2..4`（靠多局并行喂满 GPU，而非单树内 8 个 walker 互相撞车）；
  - 为 `OmegaHistoryPilot` 接入 `ExactLethalVerifier` / 立即场攻斩杀与根节点 `PendingChoice` 展开搜索；
  - 保持 261/262 分档（`sims >= 64` 继续 `_fastLeafEval = true`），仅对低预算 `sims <= 32` 的尾补全将步数上限提至 12 步，并在强制 `EndTurn` 前按 259 §5.3 安全守卫（不破潜伏、不拿高攻撞圣盾）循环清空免费打脸攻击；
  - **Tier 2**：在回合内树节点引入换序置换表合并（A→B 与 B→A 共享节点访问计数与价值和）。

### 5.3 [P1 · Tier 1] 修复 DAgger、轨迹记录与战术演练的静默数据 BUG
- **位置**：`OmegaTrainingPipeline.cs:1540-1562, 1647-1671, 1845, 2449-2454`；`OmegaEncoder.cs:1914-1926`；`GumbelSearchPilot.cs:75-91`
- **具体修复**：
  1. **DAgger 学生偏离时丢失全部 `PendingChoice` 标注**（L1540, 1552-1562）：学生选了与教师不同动作时 `_expert.ClearPlannedChoices()` 清空计划，导致随后的抉择全部跳过录制。改为在该挂起态即时调用教师评估一次，补全抉择监督；
  2. **额外回合破坏课程轨迹 `wonThisTurn` / `PublicTransition`**（`OmegaTrainingPipeline.cs:2449-2454`, `GumbelSearchPilot.cs:75, 90-91`）：移植 `OmegaOnPolicyTrajectory.cs` 的单调递增 `turnSegmentId`；
  3. **`ObservedOppBag` 回手双重计数**（`OmegaEncoder.cs:1914-1926`）：当 `handTracker == null` 且已出牌被回手时，`obsOppBag` 与 `TrueOpponentHiddenBag` 重复计数同一张卡，需扣除已回手未公开实例；
  4. **战术演练大小写 BUG 与职业覆盖**：`OmegaTrainingPipeline.cs:1845` 写入 `Counter("X")`（大写）而编码器 `OmegaEncoder.cs:135` 读 `Counter("x")`（小写），统一小写；后续按需补充皇/龙/梦魇/鱼丸演练或直接依赖在线 PPO 残局池。

---

## 六、维度 4：训练与推理吞吐效率（6.4 → 10.0）

> 吞吐翻倍 = 同等算力下训练步数翻倍 = 棋力上限直接抬升。以下改进几乎零架构风险，收益立竿见影。

### 6.1 [P0 · Tier 1] 消除 PPO 冗余全集前向与逐批 GPU-CPU 同步（预计 PPO 训练提速 1.8×–2.5×）
- **位置**：`train_policy_ppo.py:1381-1391, 1527-1552, 1569-1572, 1916-1917, 2524, 2604-2606`；`train_omega.py:639-670, 825, 849`；`omega_optim.py:295-321`
- **具体方案**：
  1. **预计算冻结 `ema_logp`（单这项省 30–35% PPO 时间）**：将 R-NaD 磁体锚点在单轮 2-epoch PPO 更新期间保持冻结（本来每轮内 EMA 移动微乎其微，且 R-NaD 理论本身即推荐块内冻结锚点），更新前用 1 遍快速 `no_grad`（首轮直接复用 `verify_ppo_ratio_unity`！）算好 `ema_logp` 存为 FP16，**彻底消除 2 个 Epoch 中每批重复跑 `ema.shadow` 的全网前向**；更新结束后统一 `ema.update` 一次（同时消除了 `ema_tables` 每 32 批才刷新的内部错配）；
  2. **复用 `verify_ppo_ratio_unity` 价值输出替代 `compute_ema_td_lambda_wdl`**：在保留 259/261「初期默认 `terminal` 无偏」原则前提下，当后期开启 `ema_td` 时直接复用行为模型价值输出，同时消除离策略偏差与整遍冗余前向；
  3. **严守 259/261/262 有限性防线，安全降同步**：
     - **绝不盲目删除 `train_omega.py` 的 BF16 `is_finite.item()`**（259/262 已证实清零梯度后仍调用 `Muon.step()` 会用旧动量走满步毒化权重）；仅在给 `Muon.step()` 补齐 GPU 侧真跳过动量/权重分支后才可移除；当前优先把 `replay_bc` 的 `np.take` 与传输移入双缓冲预取线程（零风险提速）；
     - **保留 `train_policy_ppo.py:1916-1917` 的 NaN 有限性防护**（249/261/262 共识），优先通过上面的预计算冻结 `ema_logp`（立省 30–35%）拿大头收益；
  4. **升级 262 P2-2 的 PPO 宽页分桶为分块交错排布**（`train_policy_ppo.py:1381-1391`）：保留 262 引入的单页/宽页分桶收益，但将其从“全部宽页拼在末尾（早停时 0 更新）”升级为与 `train_omega.py:582-597` 一致的**分块交错排布（chunk-interleaved bucketing）**；
  5. **优化 `ModelEma.update()` 且严守 261 NaN-safe 红线**（`omega_optim.py:295-321`）：261 §2.2 已证实 `0.0 * NaN = NaN` 会毒化影子权重，**不可直接退回无保护的 `_foreach_lerp_`**；保持 `torch.where` NaN 安全语义（或先 `nan_to_num` 再融合 `_foreach_lerp_`），同时修复 GPU `valid` 路径下漏同步 `named_buffers()` 与无效步仍递增 `num_updates` 的 BUG；
  6. **小清理**：`train_policy_ppo.py:1569` 直接在 GPU 上对 `b["selection_order"]` 做 `nonzero`；`training_columns.py:663` 全单页时跳过 `np.unique(keys, axis=0)` 2D 排序；`run_v2_ppo_sprint.py` 传入 `columnarCacheDir` 复用在线列缓存。

### 6.2 [P0 · Tier 1] 解放 CUDA 推理守护进程与 C# 客户端批处理吞吐（预计采集/搜索提速 2×–4×）
- **位置**：`omega_core.py:1701-1705, 1768-1793, 2000-2227`；`OmegaInference.cs:1855-1909, 2016-2067`
- **具体方案**：
  1. **`OMG8`（`override_deck_posterior`）接入 CUDA Graph**（`omega_core.py:2100-2155`）：为 `override_deck_posterior` 预分配 pinned 缓冲并注册图路由，消除带信念覆写搜索时掉出 CUDA Graph + pageable `.copy()` 的断崖式减速；
  2. **消除守护进程跨客户端串行锁与 AoS 11 遍拷贝**（`omega_core.py:2000-2132`）：
     - **Tier 1**：剥离守护进程 VRAM 中无用的 `ast_enc` 与训练专属头（`priv_*`/`aux_head`/`hl_gauss_head`/`transition_head`），删除 `positions` 死缓冲；推理默认启用 BF16/FP16 并仅在入口做一次连续特征类型转换（去掉重复 `autocast(cache_enabled=False)`）；
     - **Tier 1**：优化 C# `CudaTcpBatchClient`（尊重 257/261/262，**绝不引入 Windows `CTS/CancelAfter` 定时器**，**保留 261/262 的 `idleEarlyFlush` 低并发低延迟能力**）：重点修 `SubmitBatchAsync` 小于 `_maxBatch` 时不再拆成 `N` 个独立 `TaskCompletionSource`/字典项，而是作为单个整组直接入队；仅在 64-worker 高并发实测出现小批碎片时，为 `idleEarlyFlush` 补一个轻量在途批量下限；
     - **Tier 2**：共享内存载荷改为 **SoA 布局**（或单次 H2D 传整块原始字节并在 GPU 侧解包），把 11 遍 CPU 跨步拷贝 + 11 次 H2D DMA 压成 **1 次**；并在守护进程侧支持跨 TCP 连接微批聚合。

### 6.3 [P1 · Tier 1] 解除 C# 并发锁争用、重复守护进程与 SIMD 热点
- **位置**：`OmegaOnPolicyTrajectory.cs:449, 482, 648-651`；`OmegaCloseStatePool.cs:196-226`；`OmegaTrainingPipeline.cs:855-858, 1162-1165`；`OmegaInference.cs:1291-1389`
- **具体方案**：
  1. **`CollectRealSelfPlay` 去全局 `poolLock`**：为每个 worker 分配独立 `CardPoolRuntime`（或无锁构造 `BattleState`），消除 64 线程开局与懒重放串行排队；
  2. **`OmegaCloseStatePool` 去锁内 `O(N)` 重建（同时守住 259 §6.3 即时更新语义）**：259 要求每次采样立刻更新该槽权重，不要退回每 K 次延迟重建；直接把线性前缀和数组换为 **树状数组（Fenwick Tree）**，做到每次采样均精确即时更新且锁内复杂度从 `O(N)` 降至 `O(log N)`；
  3. **消除重复 Python CUDA 守护进程**：`OmegaTrainingPipeline.cs` 的 Stage 5 锚点与 Seen-ID 消融改用 `SharedCudaOpponent` 复用同一多模型守护进程，VRAM 减半、合批翻倍；
  4. **SIMD 两大免费加速**（仅影响纯 CPU 推理/评估）：`EncodeEntityRelations` 跳过非场面行（只遍历 `<=10` 个场面槽，`O(64²) -> O(10²)`）；`LinearTokens` 改为 `4×4` 输出分块减少 L2/L3 权重流式读取 4×。

---

## 七、维度 5：课程编排、联赛演化与代码健康度（6.8 → 10.0）

### 7.1 [P0 · Tier 1] 修复 3 处立刻会撞墙的硬 BUG
1. **`NativeSimdInferencer.CreateAdaptedForPool` 必现 `NullReferenceException`**（`OmegaInference.cs:389-490, 602`）：私有适配构造函数漏初始化 `_constructibleByClan`，任何适配卡池的 SIMD 推理在 L602 直接崩溃。立即在私有构造函数中按 `newCardClan`/`newCardIsToken` 重建 `_constructibleByClan`。
2. **`train_exploiter.py:229` 逻辑反转导致 CUDA Exploiter 跑 CPU 逐行回放**：
   ```python
   manifest["wideSimdReplay"] = args.actor_backend == "cuda"  # BUG：应为 False！
   ```
   当使用 CUDA 时反而把 `wideSimdReplay` 设为 `True`，触发 `copy.deepcopy(model).cpu()` 逐行 CPU 重放；同时 L254-261 的 `post_eval.json` 未传 `"cuda"` 配置，导致同步等待期间 GPU 彻底空转跑 CPU SIMD 评估！立即将 `wideSimdReplay` 设为 `False`，并在 `actor_backend == "cuda"` 时让 `post_eval` 走 CUDA。
3. **`kl_lr_scale` 地板不统一导致学习假死**（`train_policy_ppo.py:1929, 1983, 2466, 2625`；`run_v2_ppo_sprint.py:711, 721`）：4 处地板混用 `0.05 / 0.20 / 0.25`，一次原子回滚把 `kl_lr_scale` 砸到 `0.05` 后（每轮仅恢复 `1.15×`），连续 10+ 轮几乎学不动。统一地板为 `0.25`。

### 7.2 [P0 · Tier 1] 修复 PFSP 联赛前 4 轮空转与冲刺编排浪费
- **位置**：`run_v2_ppo_sprint.py:258-268, 397-400, 453-464, 608, 696-749`；`train_exploiter.py:36-73`
- **问题与方案**：
  1. **解决前 `promotion_every`（4）轮 PFSP 池仅有 `iter0`（严守 258/259 隔离未筛查快照原则）**：不把未筛查快照写入永久 `league` 或 `snapshot_pts`；改为在冲刺初始化时用已验证的 Stage 4 / Stage 5 历史检查点预填充初始池，或在中间轮提供**严格临时且不进 `snapshot_pts`、回滚即删**的对手槽位；
  2. **修复 4 轮一刀切回滚与 Exploiter 误触发**：
     - 仅在 `screened == True` 且 `cur_rnet != prev_screened_rnet` 时启动 Exploiter（绝不在刚回滚或未筛查模型上空跑 Exploiter）；
     - 晋升失败时优先复检中间快照（如 `it-2`），避免丢弃前几轮已取得的有效进展；
     - 降低 Exploiter `lrMuon`（`2e-3 -> 8e-4`），加轻量 `magnetKlCoef=0.02`，提高 `batchSize=128`，防止 64 局小数据上频繁触发 `rollbackMaxValKl` 白跑；
  3. **修正残局池过度极端采样**：`OmegaCloseStatePool.cs:71-76` 的 `[p(1-p)]^3` 把 `p=0.2` 压低 3.8× 且仅限 T5–T9，容易让策略遗忘前 4 回合节奏与 10 费终结；建议降为 `[p(1-p)]^2`（或 `p(1-p)`），放宽采样窗至 T3–T11，并改用 FIFO 环形淘汰替代均匀水库抽样，防止陈旧策略代际的残局长期滞留。

---

## 八、推荐执行清单（按投入产出比排序）

### Phase A：开训前必做（Tier 1，直击棋力与 2–3× 吞吐）
1. **修硬 BUG（0.5h）**：`CreateAdaptedForPool` 补 `_constructibleByClan`；`train_exploiter.py` `wideSimdReplay=False` + CUDA `post_eval`；统一 `kl_lr_scale` 地板 `0.25`；`OmegaEncoder.cs` `EffectiveCost` / `PendingChoice` Token 0 / `Ep>0` / `Counter("x")` / `teamHasImmediateFaceLethal`。
2. **模型架构速修（2h）**：`bel_slot_query` 线性投影；`entity_relation` 改为共享 `[B,H,S,S]` + 每层标量门（或 `[L,B,H,S,S].contiguous()`）；`ActionSetBlock` 去双重衰减与残差 SiLU、复用 `uint8` 关系索引；删 `tree_qkv` 与 `wdl_deck_dropout`；校准 `bel_deck.bias=-2.30` 与非残差小正态初始化；修正 `adam_decay_exempt` 与 `transition_head.0`。
3. **RL 算法修复（3h）**：GAE 跳过强制单动作步；`w_learn` 加权标准化优势 + 对齐 `magnet_loss` 权重；`ema_td` 复用行为模型价值输出（初期仍默认 `terminal`）；冻结单轮 `ema_logp`（省 30%+ PPO 时间）；将 262 宽页分桶升级为分块交错排布；修复 `ModelEma.update()` 的 buffer 同步与 `num_updates` 计数（保持 261 NaN-safe）；把 `replay_bc` 移入双缓冲预取线程（保留 259/262 `is_finite.item()` 防护）。
4. **搜索与 Stage 5 止血（3h）**：统一收口到 `OmegaHistoryPilot`，接入斩杀检测、`leafBatchSize=2..4`、低预算 `sims<=32` 强制 `EndTurn` 前按 259 安全守卫清免费打脸（保留 261/262 `sims>=64` `_fastLeafEval=true`）；Stage 5 下调非策略损失权重与微调 LR（或 Stage 4-DAgger 后尽快切入在线 PPO + 重分析）。
5. **采集与推理提速（2h）**：`OMG8` 接入 CUDA Graph + 守护进程剥离训练头；`CudaTcpBatchClient` `SubmitBatchAsync` 整组入队（保留 261/262 `idleEarlyFlush` 且不加回定时器）；`CollectRealSelfPlay` 去全局 `poolLock`；`OmegaCloseStatePool` 换 Fenwick Tree（`O(log N)` 即时更新）；Stage 5 复用 `SharedCudaOpponent`；PFSP 初始池预填与 Exploiter 触发条件修复。

### Phase B：首轮基线跑出正向提升后（Tier 2，冲 10 分）
1. 共享内存 IPC 改 SoA（单次 DMA + GPU 侧解包）+ 守护进程跨客户端动态微批聚合；
2. `OmegaEncoder` 分 Zone 特征投影与 `ResolvePreActionModeOptions` 嵌套抉择支持；
3. `OmegaHistoryPilot` 回合内换序置换表合并与多步 `PendingChoice` 树展开；
4. 评估移除 6 层主干稠密 `entity_relation` 偏置以跑满 FlashAttention2。

---

## 九、与近 5 篇审阅文档（258–262）防反复横跳交叉核对表

完成独立源码审阅并写出初稿后，逐一通读了 `258`、`259`、`260`、`261`、`262` 五篇历史审阅文档，主动拦截并修正了 **9 处**潜在反复横跳风险，确保本文（263）全部建议均为**单调演进**：

| 核对点 | 近 5 篇文档演进轨迹（258–262） | 本文（263）最终裁定（零反复横跳） |
|---|---|---|
| **1. `train_omega.py` BF16 `is_finite.item()`** | 258 移除 `.item()` → 259 刻意恢复（防 `Muon` 清零梯度后用旧动量走满步）→ 262 确认保留 | **严守 259/262**：不盲目移除 `is_finite.item()`，仅把 `replay_bc` 移入双缓冲预取线程 |
| **2. `ModelEma.update()` `torch.where` vs `_foreach_lerp_`** | 261 §2.2 指出 `0.0 * NaN = NaN` 会毒化 EMA 影子权重并引入 `torch.where` | **不退回裸 `_foreach_lerp_`**；保持 NaN-safe，仅修复 GPU `valid` 路径下 buffer 未同步与无效步误增 `num_updates` |
| **3. `train_policy_ppo.py` `.tolist()` 有限性检查** | 249/261/262 刻意保留单次融合 `.tolist()` 防 BF16 NaN 毒化与精确 KL 早停 | **不弱化有限性保护**；优先用预计算冻结 `ema_logp`（省 30–35% PPO 耗时）拿大头加速 |
| **4. `CudaTcpBatchClient` `idleEarlyFlush` 与 `SpinWait`** | 257 删 `CTS/CancelAfter` 避 15.6ms 定时器粒度 → 261/262 加 50 µs `idleEarlyFlush` + `Thread.Sleep(0)` | **绝不加回定时器，不回退 `idleEarlyFlush`**；聚焦修 `SubmitBatchAsync` 小批拆成 `N` 个 TCS 的真开销 |
| **5. `train_policy_ppo.py` 宽页分桶（262 P2-2）** | 262 P2-2 新加入单页/宽页分桶，但写成了 `cat(single, wide)` 把宽页全堆末尾 | **不回退分桶，单调升级**为 `train_omega.py` 同款分块交错排布，避免早停饿死后期宽局面 |
| **6. `OmegaCloseStatePool` 权重重建** | 259 §6.3 刻意改为每次采样即时更新权重，不再延迟每 16 次重建 | **不退回延迟批量重建**；改用 Fenwick Tree 同时保住即时更新语义与 `O(log N)` 锁内复杂度 |
| **7. `pending_snapshots` 与 PFSP 联赛隔离** | 258/259 刻意隔离未筛查快照，防止回滚后污染 `league` 与 `snapshot_pts` | **严守隔离**：不把未筛查快照混入永久池/蒸馏；改用已验证旧阶段权重预填初始池或严格临时槽位 |
| **8. `OmegaHistoryPilot` `_fastLeafEval` 与退役 `GumbelSearchPilot`** | 259 决策退役 `GumbelSearchPilot`；261/262 按预算分档（`sims>=64` 开 `_fastLeafEval=true`） | **完全对齐**：不再大改 `GumbelSearchPilot`，保留 `sims>=64` `_fastLeafEval=true`，仅补 `OmegaHistoryPilot` 波次碰撞/斩杀/低预算安全打脸 |
| **9. `CreateAdaptedForPool` `_constructibleByClan` NPE（新回归）** | 262 P2-4 新增 `_constructibleByClan` 优化，但私有适配构造函数漏初始化 | **263 独立新发现的回归崩溃 BUG**，列为 P0 立即补齐 |

