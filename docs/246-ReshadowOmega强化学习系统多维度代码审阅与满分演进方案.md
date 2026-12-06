# 246 - Reshadow-Omega 强化学习系统多维度代码审阅与满分演进方案

> **审阅范围**：基于当前代码库真实源码独立审阅（未参考任何历史审阅文档），覆盖 Python 训练/推理核心（`tools/reshadow_omega/omega_core.py`、`train_policy_ppo.py`、`train_omega.py`、`omega_optim.py`、`search_reanalysis.py`、`run_v2_ppo_sprint.py`、`pfsp_league.py`、`train_exploiter.py`、`distill_snapshot_pool.py`、`training_columns.py`、`gpu_timeslice.py`）与 C# 仿真/编码/搜索/推理引擎（`tools/decksearch/Omega/OmegaEncoder.cs`、`OmegaInference.cs`、`OmegaSharedPayload.cs`、`OmegaOnPolicyTrajectory.cs`、`OmegaHistoryPilot.cs`、`GumbelSearchPilot.cs`、`OpponentRosterBelief.cs`、`OmegaCloseStatePool.cs`、`OmegaSearchReanalysis.cs`、`OmegaChallengeStudy.cs`）。
>
> **审阅原则**：只聚焦**让模型棋力上限更高、训练更稳、吞吐更快**的架构与代码逻辑，以及正在拖累训练的真实 BUG；**坚决不做加法堆砌**（不加训练成功前无价值的校验、历史档案、模型注册表、重型审计），明确给出**减法与取舍**。

---

## 一、多维度总评与评分总览

Reshadow-Omega 是一套起点很高的神经符号非完全信息卡牌 RL 架构（AST 规则编码 + 低秩信念 + 16-Query 特权 Critic + 动态 K ActionSetBlock + C# AVX2/CUDA Graph 双栈推理）。但在当前 V4 实现中，**一批隐蔽的数学/契约 BUG** 和 **CPU-GPU 同步/批处理碎片瓶颈** 正在同时拖累「策略收敛上限」与「每小时有效训练步数」。

| 评估维度 | 当前评分 | 满分差距核心归因 |
|---|---:|---|
| **1. 神经网络架构与状态/动作表征** | **7.4 / 10** | Token 0 与 `null_dst` 哨兵冲突、`wdl_deck_dropout` 误杀 25 维公开状态、`ActionSetBlock.ffn_scale=0` 阻塞梯度、8 原型跨 8 职业容量不足、`SelectMode` 候选 Token 孤立 |
| **2. 在线 RL 算法与优化器逻辑** | **6.3 / 10** | BF16 下 7/8 批次跳过 NaN/Inf 检查可永久毒化权重；多步决策几何平均比率会正负抵消逃逸裁剪；分阶段优势归一化加回均值并压低 T0 方差；Muon 权重衰减为 AdamW 的 13.3× 且共享梯度裁剪 |
| **3. 非完全信息搜索、信念与重分析** | **6.6 / 10** | 敌方信息集树节点锁死首个决定化世界的手牌动作集（动作空间坍塌）；搜索重分析关闭 Gumbel 噪声退化为确定性剪枝且 WDL 目标混入旧网络先验；粒子重加权未归一化偏向 3 满卡组 |
| **4. 端到端训练与推理吞吐效率** | **6.2 / 10** | PPO 训练每批 8+ 次 GPU→CPU 同步 + 非锁页同步 H2D + 特殊决策 B=1 串行循环；CUDA Graph 双重拷贝 + 每步重铸权重；C# 每步 ~800 次字符串查表 + 多模型队列碎批 + SHM 三次拷贝 |
| **5. 联赛、残局池与快照蒸馏闭环** | **5.8 / 10** | 默认 `--promotion-margin -0.02` 直接触发 C# 异常崩溃；SPRT 偏移后放行退化模型；`insufficient-precision` 静默晋升污染快照池；蒸馏 `pos_weight=2.0` 系统性扭曲软目标；近 58% 局数耗在非训练评估 |
| **6. 架构简洁度与工程克制** | **6.5 / 10** | 存在大量单次使用落盘缓存、重复全量数据集扫描、死代码与未对齐的多重校验路径，拉慢迭代节奏 |
| **综合加权评分** | **6.5 / 10** | **骨架扎实（8.5 级潜力），但需止血 10+ 处真实训练 BUG 并清理同步/碎片瓶颈方可释放 V4 上限** |

---

## 二、维度一：神经网络架构与状态/动作表征（7.4 → 10.0）

### 2.1 拖累训练的核心 BUG

1. **己方主战者（Token 0）与 `ActionSetBlock` 空指针哨兵冲突**
   - **代码位置**：`OmegaEncoder.cs:1251`、`omega_core.py:442-450, 1127-1129`
   - **问题**：`EncodeCommonTokens` 将 `entityIdToToken[own.Leader.EntityId] = 0`，但 `ActionSetBlock.pointers` 用 `missing_dst = (destination_index == 0)` 表示「无目标」。在 V4（`hard_null=True`）下，任何指向己方主战者的 `PendingChoice`（如回血/增益/自残选主战者）都会被强制替换为 `null_dst` 且 `pair_weight = 0`，网络完全无法区分「指向自己主战者」与「无目标动作」。
2. **`wdl_deck_dropout` 误杀 25 维公开局势计数与己方墓地**
   - **代码位置**：`OmegaEncoder.cs:1310-1331`、`omega_core.py:899-907, 1002-1007, 1029-1031`
   - **问题**：Token 2（`[MY_DECK_CTX]`）不仅承载 `my_deck_vec`，还承载 25 维关键公开状态（`ownReanimateBuckets[0..7]`、墓地数、本回合进化数、土印、死灵、葬送、信仰、狂乱、回手、本局消耗 PP、融合数等）以及 V4 己方墓地关键随从 AST 嵌入。当前在进入 Transformer 前直接 `backbone_pad[drop_deck_mask, 2] = True`，导致命中 dropout 的样本**策略头和价值头同时失明这 25 维公开状态**。
3. **`EncodePendingChoice` 覆盖 Token 0 公开计数，污染信念网络与 AdaLN**
   - **代码位置**：`OmegaEncoder.cs:730-732` vs `1234, 1238`
   - **问题**：`EncodeCommonTokens` 在 Token 0 写入 `feats[26] = Symlog(own evolve_count)`、`feats[39] = Symlog(foe.DestroyedThisMatch.Count)`，而 `EncodePendingChoice` 直接将其覆写为 `MaxSelect/5f`、`MinSelect/5f`。Token 0 同时喂给 `bel_ctx_proj` 与 `cond_proj`（AdaLN），导致所有结算抉择阶段信念与全局条件调制接收到错误语义。
4. **`_entity_attention_bias` 规则偏差与一半关系桶浪费**
   - **代码位置**：`omega_core.py:771-797`
   - **问题**：
     - `ward` 未排除 `ambush`/`intimidate`（与 `OmegaEncoder.cs:249, 267` 不一致）；
     - `source_protected` 漏掉 `cannot_destroy`（`feats[:,:,46]`），与 `target_protected` 不对称（`OmegaEncoder.cs:391` 同病）；
     - `board_pair = board[:, :, None] & board[:, None, :]` 包含**同阵营随从对与自身对（`i == j`）**，算出无意义的己方互杀标志，白白浪费 16 个关系偏置桶中的 8 个。
5. **`ActionSetBlock.ffn_scale` 零初始化阻塞 SwiGLU 梯度**
   - **代码位置**：`omega_core.py:440, 455`
   - **问题**：`self.ffn_scale = nn.Parameter(torch.zeros(()))` 乘在 `ffn_down(...)` 外部。训练初期 `ffn_norm / ffn_gate / ffn_up / ffn_down` 的梯度**恒为 0**，整个动作集 FFN 处于死区；若配合 Muon 优化器，还会因 `gnorm < 1e-6` 在权重衰减下持续萎缩。
6. **战斗特征与宽动作契约小缺陷**
   - `OmegaEncoder.cs:254-273, 651-665, 734`：己方斩杀伤害统计（`faceAttackDamages` / `allReadyCanHitFaceSum`）漏乘 `max_attacks_per_turn`（连击/疾驰多攻少算一半）；`EncodePendingChoice` 的 `clearedByAoe/clearedBySingle`（L796-815）只查 `barrier`，漏查 `immune_damage` 与 `cannot_be_destroyed`。
   - `omega_core.py:1113`：`SelectMode` 在 C# 侧创建了 `[CHOICE_CAND]`（`zone=14`）并让 `actDst` 指向它，但 Python 侧把 `act_dst` 掩码清零，使这些候选 Token 成为孤儿。
   - `omega_core.py:1122`：`FuseCards` 22-bit 整型位掩码（值域可达 $4.19 \times 10^6$）仅在 `if self.omega_v4:` 下清零，非 V4 对照模型会直接把百万级浮点灌入 `act_feat_proj`。

### 2.2 达到满分的具体改进方案

1. **修复指针哨兵与特征隔离（零增重、纯止血）**
   - **方案 A（推荐，不改编码维度）**：在 `OmegaEncoder.cs` 中为 `own.Leader` 明确写入「目标类型位」或将「无目标」约定为 `act_dst == 0 && act_feats[dst_valid_bit] == 0`（复用死维 `act_feats[19]` 作为 `has_explicit_dst` 标志位，0=无目标，1=有效目标包含 Token 0），`ActionSetBlock.pointers` 改为 `missing_dst = (destination_index == 0) & (has_explicit_dst < 0.5)`。
   - **修复 `wdl_deck_dropout`**：不要修改 `backbone_pad[:, 2]`，而是仅在 `omega_core.py:899` 处将 `my_deck_vec` 乘以 `(~drop_deck_mask).unsqueeze(-1)`（只丢弃牌库袋向量，保留 Token 2 的 25 维公开计数与己方墓地 AST 嵌入）。
   - **修复 `EncodePendingChoice` 覆写**：将 `MinSelect / MaxSelect / prompt.Kind` 写入空闲的动作特征或 Token 0 专属空槽（如 `feats[53..55]` 当前在 `projection_feats` 中恒为 0），绝不覆盖 `evolve_count` 和 `foe.DestroyedThisMatch`。
   - **修复 `ffn_scale`**：删除标量 `ffn_scale` 或初始化为 `0.1`（与 `ActionSetAttention.gate` 对齐），同时对 `ffn_down.weight` 做小方差初始化（`std=0.02`），保证 step 0 就有健康梯度。
   - **修复 `_entity_attention_bias`**：仅在跨阵营随从对（`own_board[:, :, None] & foe_board[:, None, :]` 及对称项）计算交战关系，其余同阵营对归入独立「同阵营协同」桶（如区分 `i == j`、同阵营普通、同阵营带守护）。

2. **增强三个关键表征瓶颈（高收益架构升级）**
   - **状态条件化的 `DeckAttentionPool`**：当前 4 个 Query 是静态参数（`omega_core.py:375-398`），1 费回合和 10 费回合用同一套 Query 检索牌库。改为 `q = self.queries[None] + self.q_cond(cls_feat).view(B, 4, D)`（极轻量单层线性调制，且只需对非零卡槽稀疏计算），让模型在缺斩杀时查直伤、缺过牌时查抽卡。
   - **按职业分组的低秩信念原型**：当前 `BELIEF_PROTOTYPES = 8` 跨 8 职业共享（每职业仅 1 个原型），无法表达同职业的「快攻 vs 控制 vs 组合技」。改为 **每职业 4 原型（共 32 原型，按 `opp_clan_idx` 索引切片出 4 个，计算量减半、表达力翻 4 倍）**。
   - **特权 Critic 纳入敌方主战者与纹章 + 可学习 Query 聚合**：`omega_core.py:736-740` 将 `zone == 2`（敌方主战者，含敌方墓地/死灵/狂乱/土印/葬送）与 `zone in {8, 9}`（双方纹章）纳入 Critic Query 池，并用轻量注意力权重替代 16 Token 等权均值，避免 `[CLS_GLOBAL]` 被 1/16 稀释。
   - **暗手 `exp_emb` 可微混合**：`omega_core.py:983-987` 中 `full_emb[top_id]` 硬 argmax 截断了非 top-1 候选卡的梯度；改为 Straight-Through 软硬混合或温度锐化后的 `softmax(slot_logits / tau) @ full_emb`，让策略/价值梯度平滑回传给信念头。

---

## 三、维度二：在线 RL 算法与优化器逻辑（6.3 → 10.0）

### 3.1 拖累训练的核心 BUG

1. **【严重】BF16 AMP 下 7/8 批次跳过 NaN/Inf 检查，可直接毒化整个训练**
   - **代码位置**：`train_policy_ppo.py:1481-1488`、`train_omega.py:746-753`
   - **问题**：在支持 BF16 的显卡上 `use_amp=True, use_scaler=False`。代码设 `error_if_nonfinite=not use_amp`，且只在 `batches % 8 == 0` 时检查 `torch.isfinite(...)`。其余 **7/8 批次 `updated` 恒为 `True`**——只要某一步出现 `NaN`/`Inf` 梯度，立刻执行 `part.step()` 永久污染模型权重、EMA 与动量缓冲。
2. **【严重】多步结构化决策（换牌 / 结算多选）的几何平均比率与梯度缩放缺陷**
   - **代码位置**：`train_policy_ppo.py:868-883, 1286-1309`
   - **问题**：
     - `step_log_ratio = (new_logp - old_logp) / joint_steps` 计算的是 $r = (\prod_{j=1}^k r_j)^{1/k}$。若第 1 步飘到 $r_1=2.0$、第 2 步飘到 $r_2=0.5$，总比率 $r=1.0$ **完全绕过 PPO 裁剪与 SPO 二次惩罚**，导致换牌与多选策略剧烈震荡。
     - `ratio` 对每步求导除以 $k$，乘以 `joint_steps.sqrt()` 后每步梯度变为 $1/\sqrt{k}$（4 张换牌衰减至 0.5×）；而 `ent_loss` 权重 $\propto \sqrt{k}$、`magnet_loss` 权重 $\propto 1$，三项比例在结构化决策上被扭曲为 $1 : 1 : 1/\sqrt{k}$。
3. **分阶段优势归一化加回均值偏移 + 过度钳制标准差**
   - **代码位置**：`train_policy_ppo.py:741-754`
   - **问题**：`adv[rows] = center + (values - center) / values.std().clamp(0.5, 1.5)`。全局标准化由占 90%+ 的主阶段主导，因此换牌（Phase 1）与抉择（Phase 2）的基线系统偏移 `center` 被**原样加回**，使换牌动作整体偏向全留或全换；同时 `.clamp(0.5, 1.5)` 压制了回合 0 较小方差的优势信号（2–3× 弱于主阶段）。此外 L708 轨迹分组键漏了 `lineage_id`（与 L1636 `compute_ema_td_lambda_wdl` 不一致）。
4. **Confident Subsampling 分母错误导致后期 PPO 学习率萎缩**
   - **代码位置**：`train_policy_ppo.py:1286-1288`
   - **问题**：`step_w = base_step_w * pol_is_b`，但 `step_denom = base_step_w.sum()`。随着策略变自信，更多样本被乘以 `kp < 1`，`ppo_loss` 相对 `wdl_loss / aux_loss / hl_loss / bel_loss` 按比例缩水，后期策略梯度被辅助头淹没。
5. **归一化熵 `entropy / log(num_legal)` 直接进入反传，造成 5× 分支扭曲**
   - **代码位置**：`train_policy_ppo.py:879-880, 1194-1195`
   - **问题**：启用 `target_entropy` 时，梯度里的熵项直接除以 `log(num_legal)`。二选一抉择获得 $1/\ln 2 \approx 1.44\times$ 熵梯度，32 动作复杂回合仅获得 $1/\ln 32 \approx 0.29\times$——对简单抉择过度随机、对复杂战术探索不足。
6. **多任务梯度冲突与 Muon/AdamW 耦合失衡**
   - **代码位置**：`train_policy_ppo.py:1318, 1385-1387, 1481, 1529-1535, 1913-1915`、`omega_optim.py:25-28, 88-91`、`search_reanalysis.py:28-37`
   - **问题**：
     - **SFT→PPO 标签平滑跳变**：`train_omega.py:153` 用 `[0.97, 0.0, 0.03]` 平滑，进入 PPO（L1318）骤变硬 one-hot CE，首轮 WDL 梯度暴涨冲击主干。
     - **12 个损失共用 `clip_grad_norm_(public_params, 1.0)`**：`hl_loss`（~0.54）+ `slot_loss`（~0.75）+ `wdl_loss`（~0.5）的稠密梯度在全局裁剪中把稀疏/被裁剪的 `ppo_loss` 梯度压缩数倍；且 Muon 矩阵梯度与 AdamW 嵌入/头梯度混在一起裁剪，大矩阵梯度直接把 AdamW 输出头学习率压扁。
     - **Muon 衰减 13.3× 失衡**：`Muon.step` 执行 `1 - lr * wd`，PPO 中 `lr_muon=4e-3` 而 `lr_adam=3e-4` 共用 `wd=1e-2`，导致主干线性层权重衰减是其余层的 13.3 倍；且 `gnorm < 1e-6` 时更新归零但仍做衰减，一旦跨过阈值又瞬间跳到满谱范数步长。
     - **KL-LR 棘轮锁死**：高 KL 乘 `0.7`，低 KL 仅乘 `1.05` 且带 8 批冷却（需 ~60 批恢复一次刹车），跨轮持久化后极易永久锁死低学习率。
     - **搜索重分析脉冲尖峰**：`SearchAdvice.batches` 只在少数几个 batch 注入满权重搜索损失，经 Muon 正交化变成单步满范数跳变；`ast_consistency` 漏乘 `ast_temp ** 2`（L1385）。

### 3.2 达到满分的具体改进方案

1. **无额外同步的全批次有限性保护（修掉 BF16 毒化）**
   - 将所有非有限检测与已有的 `approx_kl_b` 标量打包为**单个小张量** `stats = torch.stack([approx_kl_b, *norms, loss.detach()])`，每批仅做 **1 次** `.tolist()` 同步，彻底消除 7/8 批次裸奔风险。
2. **多步结构化决策改为「逐步比率 + 逐步约束」**
   - 换牌与多选在 `decision_policy_stats` 中本就逐前缀步计算 `logp_j` 与 `old_logp_j`（或可由 C# 在 `OTRAJ007` 存逐步 `old_logp_j`，若不改二进制格式则至少对联合 `log_ratio = new_logp - old_logp` 采用 `clip_eps_eff = clip_eps * sqrt(k)` 并在每步内监控 `max_j |logp_j - old_logp_j|` 或用逐步 KL 锚定）。**最优解**：在 C# 录制时对每个前缀子步单独存 `old_logp_j`（直接复用现有多页/子步结构），让换牌的每一张牌、多选的每一个选择都独立享受精确的 SPO/PPO 裁剪与统一权重，彻底消除几何平均抵消与 $1/\sqrt{k}$ 缩放扭曲。
3. **重做优势归一化与熵控公式**
   - 分阶段归一化改为**真去均值**（`adv[rows] = (values - center) / values.std().clamp_min(0.1)`），保证 Main / Mulligan / PendingChoice 各自零均值、单位方差，且不再压制回合 0 优势信号；分组键补齐 `lineage_id`。
   - **分离熵控统计量与梯度**：熵系数 $\beta$ 的双控制器可继续用归一化熵 $H / \ln K$ 判断探索是否枯竭，但反传的 `ent_loss` **必须用原始熵 $H$**（或按 $\sqrt{\ln K}$ 弱化），消除 5× 分支扭曲。
   - 修正 `step_denom = step_w.sum().clamp_min(1.0)`，避免 confident subsampling 稀释策略梯度。
4. **解耦 Muon / AdamW 优化器与稳定多任务梯度**
   - **分组裁剪**：`clip_grad_norm_(adam_params, 1.0)` 单独裁剪 AdamW 参数；Muon 参数本身经 Newton-Schulz 正交化天然有界，仅需对原始梯度做温和范数上限或不做跨组耦合裁剪。
   - **对齐有效权重衰减**：将 `Muon` 的 `weight_decay` 按 `lr_adam / lr_muon` 缩放（例如 `wd_muon = 1e-3` 对应 `lr_muon = 4e-3`，有效衰减 $4 \times 10^{-6}$/步，与 AdamW $3 \times 10^{-6}$/步齐平），并在 `gnorm < 1e-6` 时跳过该层权重衰减。
   - **解耦 PPO 与辅助头梯度冲击**：
     - 统一 SFT 与 PPO 的 WDL 平滑系数（如均使用 `0.02` 轻平滑，或 PPO 初期前 200 步退火）；
     - 适当下调 PPO 期 `hl_loss` 与 `slot_loss` 权重，或对 `slot_loss` / `hl_loss` 梯度乘以 `0.3` 比例因子进入主干，确保主干更新由 `ppo_loss + wdl_loss + magnet_loss` 主导；
     - `SearchAdvice` 改为按比例**均匀摊平到每个 PPO batch**（例如每批混入 8–16 条重分析根样本），彻底消除脉冲尖峰；补齐 `ast_consistency * (ast_temp ** 2)`。
   - **对称化 KL-LR 控制器**：将恢复系数从 `1.05` 提到 `1.12`、冷却从 8 批降到 3 批，且跨轮继承时向 `1.0` 做 50% 回归（`kl_lr_scale = 0.5 + 0.5 * kl_lr_scale`），避免一轮震荡锁死后续所有轮次。

---

## 四、维度三：非完全信息搜索、信念与重分析（6.6 → 10.0）

### 4.1 拖累训练的核心 BUG

1. **【严重】敌方信息集节点动作空间坍塌（IS-MCTS 核心数学错误）**
   - **代码位置**：`OmegaHistoryPilot.cs:469-488, 580-582, 1040-1077`
   - **问题**：敌方节点用 `ComputePublicOpponentNodeHash` 在不同决定化世界间共享同一个 `HistoryNode`，但 `HistoryNode` 的 `ActionKeys / Priors / Visits` **锁死在首次展开世界 $W_1$ 的合法动作集**。当后续模拟携带不同敌方手牌 $W_2$ 到达该节点时，`SelectPuctAction` 只在 $W_1 \cap W_2$ 中筛选——$W_2$ 里独有的手牌**永远无法打出**！对手被人为阉割成只剩场攻和结束回合，深层搜索估值严重失真。
   - **伴随 PUCT BUG**：`SelectPuctAction` 过滤掉当前世界非法动作后，**未对剩余合法动作重归一化 `node.Priors`**，导致 $\sum_{a \in \text{legal}} P(a) \ll 1$，探索项 $U(a)$ 相对 $Q(a)$ 系统性缩水。
2. **【严重】搜索重分析（Search Reanalysis）退化为无噪声剪枝且价值目标混杂旧先验**
   - **代码位置**：`OmegaSearchReanalysis.cs:22, 52-64`、`OmegaHistoryPilot.cs:320-338, 662-673, 1095-1100`
   - **问题**：
     - `OmegaSearchReanalysis` 构造 `OmegaHistoryPilot` 时 `sampleFromVisitDistribution` 默认为 `false`，导致 `gumbelNoise` 完全关闭，Gumbel Sequential Halving 退化为确定性 top-`maxM` 先验剪枝，网络先验排在 `maxM` 之外的翻盘手永不被发现；
     - `LastSearchWdl`（L666-667）对未访问动作填入的是**未经搜索的旧网络 `rootEval`**（而非 `vMix` 对应的 WDL），把重分析价值目标往旧网络拉回；
     - 重分析把完整训练卡表塞进 `OpponentRosterBelief`（80% 精确卡组世界），让教师拥有学生永远看不到的「卡表上帝视角」，蒸馏时产生不可实现的目标偏差；
     - 重分析再温度缩放时对已 softmax 的概率做 `log(max(1e-8, p)) / T`，截断尾部精度，应直接缩放 `completedLogits`。
3. **信念粒子过滤与 `GumbelSearchPilot` 偏差**
   - `OmegaHistoryPilot.cs:982-996`：用期望剩余张数 `marginal[c] ∈ [0, 3]` 直接做几何平均重加权粒子，系统性偏爱 3 张满编构筑而非匹配后验分布。
   - `OpponentRosterBelief.cs:138`：在公开后验函数中读取未公开手牌的私有属性 `fh.IsOriginFromDeck`；L292 权重下溢为 0 时确定性返回最后一个粒子。
   - `GumbelSearchPilot.cs:1351 vs 1424`：模拟 rollout 中己方加 `±0.275` 噪声、敌方纯 argmax，引入系统性悲观偏差；`TrajectorySerializer.cs:91` 的 `wonThisTurn` 未检查 `step.Player == finalActivePlayer`，敌方回合疲劳/自残获胜被误标为己方斩杀。
   - `OmegaHistoryPilot.cs:174-208`：当 `MinSelect == MaxSelect == candidates.Length > 1`（全选且顺序无关的强制多选）时，仍自回归采样排列并写入非零 `old_logp` 污染 PPO。

### 4.2 达到满分的具体改进方案

1. **将敌方 `HistoryNode` 升级为标准动态动作表 IS-MCTS（修掉动作坍塌）**
   - `HistoryNode` 对敌方节点改用 `Dictionary<string, EdgeStats>`（按 `ActionKey` 动态扩展，或固定小容量开放寻址表），存储每条边的 `(Visits, ValueSum, PriorLogitSum, PriorCount, AvailabilityCount)`。
   - 当世界 $W_2$ 到达该节点时：
     - 将 $W_2$ 合法动作中尚未收录的 `ActionKey` 增量注册进节点（用当前世界评估的 logit 初始化先验）；
     - 仅在 $W_2$ 当前合法动作集合 $A(W_2)$ 上重归一化先验 $P'(a) = P(a) / \sum_{b \in A(W_2)} P(b)$，并用**可用次数 $N_{\text{avail}}(a)$**（Standard SO-ISMCTS 公式）替代总访问次数 $N$ 计算探索项 $U(a) = c_{\text{puct}} P'(a) \frac{\sqrt{N_{\text{avail}}(a)}}{1 + N(a)}$。
2. **修复搜索重分析目标纯净度**
   - `OmegaSearchReanalysis` 显式开启 `gumbelNoise`（`useGumbelNoise: true`，但动作选择仍可选用 argmax 或温度采样），确保重分析能探索先验之外的强手；
   - `LastSearchWdl` 对未访问动作使用**已访问动作的访问加权平均 WDL**（与 `vMix` 口径一致），或直接输出访问加权搜索 WDL，彻底去除旧网络 `rootEval` 回拉；
   - 直接保存并缩放 `completedLogits / temperature`，不再对 softmax 后概率取 `log(max(1e-8, p))`；
   - 重分析默认关闭上帝视角 roster 精确匹配（或仅使用网络自身 `OpponentDeckPosterior` 采样决定化世界），保证教师与学生观测空间严格一致。
3. **修正粒子重加权与强制多选噪音**
   - 粒子重加权先将 `OpponentDeckPosterior` 归一化为合法概率分布 $p(c) = \text{posterior}[c] / \sum_{c'} \text{posterior}[c']$，再按多项分布对数似然比评分；权重和为 0 时回退均匀采样；移除 `fh.IsOriginFromDeck` 私有读取。
   - `ChoosePendingAsync` 在 `prompt.MinSelect == candidates.Length`（必全选）且引擎不依赖顺序时，直接短路按确定性顺序返回且**不写入可学习策略步**（`old_logp = 0, legal = 1`）。

---

## 五、维度四：端到端训练与推理吞吐效率（6.2 → 10.0）

这是**最容易立竿见影、直接把每小时有效训练样本翻 2.5–4 倍**的维度。

### 5.1 Python 训练侧瓶颈与满分方案

| 瓶颈 | 定位 | 根因 | 满分改造方案 |
|---|---|---|---|
| **1. 每批 8+ 次 GPU→CPU 同步** | `omega_core.py:913,919,934,1005`<br>`train_policy_ppo.py:1163,1369,1440` | `norm_mask.any()`、`zs_mask.any()`、`opp_hid_mask.sum(1).max().item()`、`active_ids.unique()`、`mull_rows.any()` 每批强行打断 CUDA 流 | ① 去掉 `.any()` 分支，直接用 `torch.where` 无分支执行；② 影之诗手牌上限恒为 **9**，`compact_slots` 直接固定宽度 9，**彻底消灭 `.max().item()`**；③ `id_residual` L2 正则直接用 `id_residual.pow(2).sum()` 或乘静态掩码，消灭 `.unique()`；④ `mull_rows` 标志在 CPU 侧由已有 numpy 索引直接判断 |
| **2. 特殊决策 B=1 串行循环** | `train_policy_ppo.py:1183,1218-1270`<br>`distill_snapshot_pool.py:368-384` | 先全批跑 `score_actions` 再丢弃 `special` 行，随后用 Python `for` 循环逐条 H2D + B=1 启动 `model` 和 `ema` | 将单批内所有 `special` 决策的子步展平拼成一个 **padded 批张量 `[N_sub, A_max, ...]`**，1 次 H2D + **1 次** `score_actions` 前向完成全部换牌/多选/宽动作打分；普通行跳过 `special` 索引避免白算 |
| **3. 非锁页同步 H2D + 重复全量 AST** | `training_columns.py:486-492`<br>`train_policy_ppo.py:1160,1201`<br>`train_omega.py:730` | `fetch_rows` 返回普通 pageable numpy 包装，`non_blocking=True` 静默退化为同步阻塞；`ema.shadow` 与 `ast_consistency` 默认 `output_mode=0` 白算 `[B,64,C]` 槽位分布；`transition_loss` 重算全卡池 AST | ① 为 PPO 训练分配 **2 组预分配 Pinned Memory 缓冲 + `DoubleBufferedBatches` 预取线程**，真正实现 H2D 与前向/反向重叠；② `ema.shadow` 与 `ast_consistency` 显式传 `output_mode=2`（仅输出策略/价值，省掉 `[B,64,C]` 矩阵乘）；③ `train_omega.py:730` 传入 `precomputed_tables`；④ PPO 默认 `batchSize` 从 64 提到 128–256，摊薄 2–4× 全卡池 AST 编码开销 |
| **4. 单次用完的 `.npy` 落盘与重复验证扫描** | `training_columns.py:518-589`<br>`train_policy_ppo.py:1854,1961,2073` | 仅跑 2 epoch 的在线 PPO 轨迹先在 RAM 组装，又复制写盘再 mmap 读回；训练前后对同一批数据用同一冻结模型反复扫描 2–3 遍（且验证全跑 FP32） | ① 2-epoch 在线 PPO 轨迹直接在 RAM 用向量化 NumPy 去重成列式张量，**取消写盘再 mmap**；② 合并训练前「比率检验 + 特权 Critic 估值」为**单遍前向**，合并训练后验证为**单遍 BF16 前向**（同时顺带修复 `OnlineColumnarView.close()` 误关共享 mmap 的 BUG） |

### 5.2 CUDA Graph 推理守护进程瓶颈与满分方案（`omega_core.py:1616-2016`）

1. **消灭每批 12 次临时 GPU 分配与 D2D 拷贝（L1651, 2005）**：当前先 `t.to(w_dev)` 分配临时 GPU 张量，再 `static_input.copy_(source)`。改为直接从预分配 Pinned `host_tensors` 执行 `static_input[:bsz].copy_(host_t[:bsz], non_blocking=True)`，一步到位。
2. **消除 CUDA Graph 内部每步权重重铸（L2007）**：`torch.autocast(..., cache_enabled=not use_graphs)` 导致每次 replay 都把 FP32 权重重铸成 BF16/FP16。推理守护进程里的模型全部是冻结的，**加载时直接 `.to(dtype=torch.bfloat16)`**（LayerNorm/Softmax 保留 FP32），彻底省去所有权重转换内核。
3. **紧缩 `compact_slots` 与补齐小 Batch 桶（L1672, 1956）**：
   - 敌方手牌最多 9 张，把 `compact_slots` 宽度固定为 **9**（或 `(4, 9)`），替代当前最小 `16`，隐藏手牌信念计算量直接砍掉 **44%–75%**；
   - `graph_buckets` 从 `(16, 32, 64, 128, 256)` 增加 `(4, 8)` 桶，避免搜索尾波/小并发请求 4→16 浪费 75% 算力；
   - `zero_shot_indices` 为空时跳过 `graph_safe` 下的无条件 `full_norm(ast_only_emb)`（L918-922）。
4. **缩小锁粒度（L1992-2016）**：`w_lock` 只包 GPU 提交，把 CPU `np.copyto` 与输出解包移出锁外，配合双槽 `static_inputs` 实现 Host Staging 与 GPU Replay 流水线重叠。

### 5.3 C# 仿真、编码与 IPC 侧瓶颈与满分方案

1. **`OmegaEncoder.cs` 热路径零分配与 Schema ID 预解析**
   - **现状**：每个状态做 **~700–1000 次** `s.Schema.Keyword("...")` / `Counter("...")` 字符串哈希查表；重复调用 `EvaluateHandCardPresentation`（手牌编码 + PlayCard 动作各一次）和 `AnalyzeModeBranch`（同一分支跑两次）；热路径大量 LINQ 闭包与 `Dictionary/HashSet` 分配。
   - **方案**：在 `OmegaEncoder` 构造时一次性解析所有常用关键词/计数器 `int` ID 到 `readonly struct SchemaIds` 字段；缓存当前状态的 `HandCardPresentation[]`；用栈上/复用缓冲的 2-max 扫描替代墓地 LINQ 排序；单页时（99%+ 场景）直接复用 `full*` 数组避免二次拷贝。仅此一项可将 C# 编码耗时降低 **50%+**，GC 暂停锐减。
2. **C# ↔ CUDA 调度器去碎片化与零拷贝 SHM（`OmegaInference.cs:1675-1848`、`OmegaSharedPayload.cs:46-55`）**
   - **按 `(Model, OutputMode, ActionWidth)` 分队列攒批**：当前单队列出队 128 条再 `GroupBy` 串行发送，PFSP 多模型并发时批次被切碎成 4–16 条且彼此阻塞。改为**按 Key 独立分桶队列**，哪个桶先满（或达 150µs 微超时）就整批发送，平均 GPU Batch Size 提升 **3–5×**。
   - **消除 SHM 三次拷贝**：直接把序列化写入/读出目标指向 `MemoryMappedViewAccessor` 的 `SafeMemoryMappedViewHandle` 指针（配合 `Span<byte>`），砍掉 `reqBuf -> SHM` 和 `SHM -> respBuf` 两次整包拷贝。
   - **`EvaluateBatchAsync` 整批直发**：停止把现成批次拆成 `N` 个独立 `SubmitAsync`（省去 `N` 个 TCS/Semaphore/ConcurrentDictionary 开销）。
   - **消除 Sync-Over-Async 线程池饿死**：将 `GumbelSearchPilot.cs` 中的 `.GetAwaiter().GetResult()`（L2181, 2570, 2670）全部改为真 `async/await`；`NativeSimdInferencer.EvaluateBatchAsync` 在外层已有高并发游戏线程时关闭内层嵌套 `Parallel.For`。
3. **搜索树热路径去重（`OmegaHistoryPilot.cs:469-482`、`OpponentRosterBelief.cs:88-161`）**
   - 敌方节点先算 `ComputePublicOpponentNodeHash` 查树命中，**仅在未命中需要展开时**才调 `EncodeMainPhasePaginated`；
   - `OmegaSearchReanalysis.cs:57` 直接复用 `pilot` 刚算好的根节点编码；
   - `OpponentRosterBelief` 构造时预构建每个卡组的卡号计数数组，彻底消除每次后验计算里上百次 `ToDictionary()` 堆分配；
   - `OmegaOnPolicyTrajectory.cs:528` 复用已预解析的 `resolvedDecks`，不在每局开局重复校验；
   - `NativeSimdInferencer`（CPU 推理）：对 `OwnDeckBag` / `ObservedOppBag` 做一次稀疏非零索引压缩替代 12 遍全卡池扫描；`LinearTokens` 跳过 `PadMask` 与非法动作行，并用 `Avx2` + `Fma.MultiplyAdd` 替代通用 `Vector<float>`。

---

## 六、维度五：联赛、残局池与快照蒸馏闭环（5.8 → 10.0）

### 6.1 拖累训练的核心 BUG

1. **【崩溃 BUG】默认 `--promotion-margin -0.02` 直接触发 C# 异常**
   - **代码位置**：`run_v2_ppo_sprint.py:134, 202` vs `OmegaChallengeStudy.cs:75-76`
   - **问题**：Python 默认 `--promotion-margin -0.02` 并写入 JSON `"practicalMargin": -0.02`，C# 直接 `if (margin is < 0 or >= 0.5) throw new ArgumentOutOfRangeException`。默认参数跑起来第一道晋升门禁必崩。
2. **SPRT 与 `insufficient-precision` 双重逻辑失灵**
   - **代码位置**：`run_v2_ppo_sprint.py:70-85, 475-484`
   - **问题**：
     - SPRT 把 `p0=0.48, p1=0.53` 加上 `margin=-0.02` 变成 **H0=0.46 vs H1=0.51**，一个**退化到 49% 胜率**的模型会被 SPRT 放行；且把每 4 局配对块当成 4 次独立伯努利试验，低估方差。
     - 默认 `paired_t` 在 56 块（224 局）下 95% 置信半宽约 `0.06–0.08`，绝大多数正常更新落入 `insufficient-precision`。此时代码**照样接受新模型、注册进 PFSP、塞进快照池，却不更新 `screened_checkpoint`**——花了 224 局算力既没拦住退化，又让基线越来越陈旧。
3. **非训练开销吃掉 ~58% 对局算力 + 晋升评估锁死 4 核 CPU**
   - **代码位置**：`run_v2_ppo_sprint.py:124-135, 605-646`、`OmegaChallengeStudy.cs:71, 92-93`
   - **问题**：
     - `screen_promotion` 未传 `"workers"`，C# 默认 **`workers = 4`** 且写死纯 CPU `NativeSimdInferencer`（不走 CUDA），每轮还冷启 `dotnet` 重载卡池；
     - 默认 4 轮冲刺：有效 RL 采集 1,024 局，而晋升（224×2）+ 校准（80）+ 两次教师诊断（64，含每回都重复跑的静态 `iter0`）高达 **592 局**。
4. **`--overlap-rollout` 管道死锁风险与过期 PFSP 状态**
   - **代码位置**：`run_v2_ppo_sprint.py:440-471`
   - **问题**：`Popen(..., stdout=PIPE, stderr=PIPE)` 后去阻塞执行 `screen_promotion`，期间无人读管；一旦子进程输出超过 Windows ~4KB 管道缓冲即**永久死锁**。且投机采集在 `league.register` 之前组装对手池，采样不到刚产出的模型。
5. **PFSP 概率公式、非对称克制抹平与 Exploiter 缺陷**
   - **代码位置**：`pfsp_league.py:67, 85-95, 110-160`、`train_exploiter.py:155-243`、`run_v2_ppo_sprint.py:292, 486-506`
   - **问题**：
     - `min_prob_floor` 在归一化**之前**施加，16 个对手时实际保底仅 1.25% 而非 5%；
     - `record_result` 用 `1 - 0.9^n_games`，85 局时 `eff_alpha ≈ 0.9999`，单批直接覆盖历史胜率，且淘汰用 `op.win_rate` 而采样用近 3 代 `strata`，两套口径打架；
     - `matchup_weights` 用 `sorted((learner, opp_clan))` 把 `A打B (70%)` 与 `B打A (30%)` 混成 50% 抹平了非对称短板（已写好的有向版本 `opponent_conditional_matchup_weights` 是死代码）；
     - `train_exploiter.py` 回滚时丢弃减半后的 `kl_lr_scale`（易陷入重复回滚），未透传 `--workers`，且同步阻塞主冲刺流程。
6. **残局池多样性坍塌与镜像重复**
   - **代码位置**：`OmegaOnPolicyTrajectory.cs:436-449, 464, 496-501, 734-735`、`OmegaCloseStatePool.cs:166-174`
   - **问题**：无预置残局池时仅从前 64 局（16 对卡组）收割快照后永久冻结；镜像自博弈中 `g=2k` 与 `g=2k+1` 共享同一 `resumeSeed`，产出完全相同的残局与洗牌顺序；跨轮持久化用 `TakeLast` 丢弃前半段对阵，而非水塘/分层采样。
7. **快照池蒸馏系统性偏差 + 显存爆炸**
   - **代码位置**：`distill_snapshot_pool.py:110-114, 275-287, 302, 368-384`、`run_v2_ppo_sprint.py:277, 331, 480, 567`
   - **问题**：
     - `bel_loss` 对软教师概率施加 `pos_weight=2.0`，使最优解偏移至 $\sigma(x^*) = \frac{2y}{1+y} \neq y$（0.5 偏到 0.667），系统性抬高蒸馏模型的信念预测；
     - `snapshot_pts` 无上限且把全部 $K$ 个教师同时驻留 GPU 跑 $E \times K$ 遍前向；且 `all_otrajs` 混入了被回滚/拒绝的劣质轨迹；
     - 默认 4 轮冲刺蒸馏 `[iter0, iter4]` 时给未训练的 `iter0` 分配 31% 权重，直接把 `iter4` 拉回退化；且蒸馏起步 LR（`3e-4 / 4e-3`）反而是 PPO 的 2–2.6× 且零 warmup。

### 6.2 达到满分的具体改进方案

1. **轻量快速晋升机制（砍掉 60%+ 评估耗时，修掉崩溃与假阴性）**
   - **修复契约**：`OmegaChallengeStudy.cs` 仅负责产出配对块原始胜负（`practicalMargin` 传 `abs(margin)` 或删除 C# 侧的负值抛错），非劣效阈值判断统一留在 Python。
   - **走 CUDA + 高并发**：`screen_promotion` 显式传 `workers = 16`（SIMD）或复用已常驻的 CUDA Graph 推理守护进程（`OMG7` 原生支持同卡多模型，224 局只需数秒，彻底告别 4 核 CPU 慢跑）。
   - **修正判定语义**：改用**配对块均值 t 检验 / Wilcoxon 检验**；明确区分 `reject`（显著低于 `-0.02` 才回滚）与 `accept`（不显著退化即推进 `screened_checkpoint`）；若用 SPRT，H0/H1 必须围绕真实非劣效边界（如 H0=0.47 vs H1=0.515）并基于块均值的正态/t 似然比而非拆成 4 次独立伯努利。
   - **修复 `--overlap-rollout`**：子进程 `stdout/stderr` 全部重定向到日志文件（彻底消灭管道死锁）；仅在确认非显著退化后再注册并消费投机轨迹，清理临时目录。
2. **PFSP 与残局池提纯**
   - `min_prob_floor` 改为**归一化之后**混入均匀底噪：`p = (1 - eps) * p_norm + eps / N`；
   - 统一 `record_result` 与采样权重口径（均基于近 3 代窗口或固定衰减步长 `alpha=0.25/轮`）；
   - 启用已写好的**有向职业+先后手权重** `opponent_conditional_matchup_weights` 替换无向 `sorted((a, b))`；
   - 残局池改为**持续水塘采样（Reservoir Sampling）**，在整轮采集过程中持续按权重替换旧快照，打破前 64 局冻结限制；镜像自博弈的 `resumeSeed` 包含 `g` 本身而非 `g / 2`。
3. **重做快照池蒸馏（提速 5–10×，消除偏置）**
   - 立即删除 `distill_snapshot_pool.py:113` 的 `pos_weight=2.0`；
   - **单遍预计算教师集成目标**（逐个加载教师到 GPU 累加平均目标到内存后卸载，显存恒为 $O(1)$，教师前向从 $E \times K$ 降到 $K$）；
   - `snapshot_pts` 仅保留**最近 3–4 个已晋升检查点**（剔除 `iter0` 与未晋升/回滚快照），`all_otrajs` 仅保留**最近 2–3 轮已接受轮次的轨迹**；
   - 蒸馏起步 LR 降至 PPO 的 `0.5×`（`lr_adam=1e-4, lr_muon=1e-3`）并加 10% 线性 warmup。
4. **Exploiter 减负与修复**
   - 透传 `--workers` 与 `heldOutCoreCombinations`；回滚时保留 `next_state` 中减半后的 `kl_lr_scale`；
   - 将 Exploiter 注册前评估改为复用轻量配对评估（不再写无用的 `post_eval.otraj` 落盘）；注册后立即在下一轮赋予保留采样席位。

---

## 七、维度六：架构取舍与减法清单（防止项目臃肿）

遵循**「训练成功前绝不堆砌周边设施，优先做减法」**的原则，明确以下取舍边界：

### 7.1 当前阶段坚决「不要加」的东西
- ❌ **不要加**模型档案库、实验元数据仓库、自动血缘追踪 UI 或跨运行历史比对平台；
- ❌ **不要加**更多全量数据校验门禁、额外暴露审计或每轮重复运行的离线基准；
- ❌ **不要加**复杂的自动超参搜索框架（PBT/BO）——先修完上面的 BUG，当前固定超参体系已足够清晰；
- ❌ **不要把** `gpu_timeslice.py` 扩建成跨平台分布式调度器——本地单机单卡训练不需要复杂的跨进程文件锁仲裁，只需串行「GPU 采集 → GPU 训练」或在 uncontended 路径做到零同步。

### 7.2 建议立即「砍掉/瘦身」的现有冗余
1. **砍掉单次使用的在线 PPO `.npy` 写盘中转**：2-epoch 在线轨迹直接在 RAM 向量化去重，省掉 `write_online_columnar_cache` 写盘 + mmap 读回开销。
2. **砍掉训练前后重复的冻结模型全量扫描**：把 `verify_ppo_ratio_unity` 与 `compute_privileged_values` 合并为 1 遍；训练后验证合并为 1 遍 BF16 扫描（无需每轮在训练主循环里跑 3 遍 FP32 验证）。
3. **砍掉每轮冲刺重复跑静态 `iter0` 教师诊断**：`iter0` 是固定起点，最多首次跑一次缓存结果，不在每次 sprint 里白烧 32 局 CPU 教师搜索。
4. **砍掉 `gpu_timeslice.py` 热路径每批 `synchronize()` 和 `service.jsonl` 追加**：仅在检测到 `pending_other == True` 时才同步让步；删除热路径日志追加，捕获 `PermissionError`。
5. **清理已失效的死代码**：删除从未调用的 `omega_optim.py:learnability_weights`、`pfsp_league.py` 中无效的 `role_bonus` 与 `op.elo`、`omega_core.py` V4 下不用的 `ActionSetBlock.null_mix`，以及 `training_columns.py:307` 刚建完缓存立刻重算一遍所有 `.npy` 哈希的冗余校验。

---

## 八、分阶段实施路线图（按 ROI 排序）

### Phase 1：P0 止血修复（1–2 天，预计直接消除崩盘/退化与假信号）
1. **防崩溃 & 防毒化**：修复 `run_v2_ppo_sprint.py` 默认 `--promotion-margin` 崩溃；修复 `train_policy_ppo.py` / `train_omega.py` BF16 7/8 批次跳过 NaN 检查。
2. **表征与搜索正确性**：修复 `own.Leader` Token 0 与 `null_dst` 冲突；修复 `wdl_deck_dropout` 仅清零 `my_deck_vec`；修复 `EncodePendingChoice` 覆写 Token 0 公开计数；修复 `ActionSetBlock.ffn_scale=0` 零梯度；修复 `OmegaHistoryPilot` 敌方节点动态动作集与合法先验重归一化。
3. **RL 数学与蒸馏修正**：修复分阶段优势归一化加回均值、confident subsampling 分母、`target_entropy` 梯度扭曲、蒸馏 `bel_loss` 的 `pos_weight=2.0`、搜索重分析开启 Gumbel 噪声与 `LastSearchWdl` 基准。

### Phase 2：P1 吞吐翻倍（2–4 天，目标端到端训练速率提升 2.5–4×）
1. **消除 GPU 同步与碎片**：固定 `compact_slots=9`、无分支 `torch.where`、移除 `.unique()`，将 PPO 每批 GPU→CPU 同步压到 1 次；把换牌/多选/宽动作 B=1 串行循环改为批处理；PPO 接入 Pinned Memory 双缓冲预取并取消 2-epoch `.npy` 写盘中转。
2. **CUDA Graph 与 C# IPC 提速**：推理守护进程加载时预转 BF16 + 直拷 `static_inputs` + 增补 `(4, 8)` 桶；C# `CudaTcpBatchClient` 按 `(Model, OutputMode, ActionWidth)` 分队列攒批 + SHM `Span` 零拷贝 + 消除 Sync-Over-Async。
3. **C# 编码与晋升加速**：`OmegaEncoder` 预解析 Schema ID + 去 LINQ 分配；晋升门禁走高并发/CUDA 并砍掉冗余评估与 `iter0` 重复诊断。

### Phase 3：P2 棋力冲顶（3–5 天，进一步抬高策略与泛化上限）
1. **多步决策逐步 PPO 比率**：在 `OTRAJ007` 记录换牌/多选逐步 `old_logp_j`，彻底根除几何平均比率抵消。
2. **优化器与多任务精调**：解耦 Muon / AdamW 梯度裁剪与有效权重衰减；重分析样本均匀混入每个 PPO batch；统一 SFT→PPO 轻标签平滑。
3. **架构表达力升级**：状态条件化 `DeckAttentionPool`、每职业 4 原型（32 原型）信念网络、特权 Critic 纳入敌方主战者/纹章与注意力聚合、残局池持续水塘采样与有向 PFSP 权重上线。

## 九、实施记录

### 编码、搜索与训练

- Python 与 C# 共享主战者目标标志、模式候选指针、战斗关系和多次攻击编码。牌库 dropout 只屏蔽牌库袋向量，结算元数据使用牌库上下文的空槽。
- 对手信息集节点随决定化世界补充合法边，并按当前世界归一先验。重分析启用 Gumbel 探索，直接对搜索 logits 调温，价值目标来自实际访问，采样时使用公开信念。
- 在线分片 `OTRAJ009` 记录每个已选子步的行为 logp。`OTRAJ008` 是仓库已有的离线分片格式。旧在线分片继续使用联合比率与随决策长度调整的裁剪范围。
- 每个 SFT 和 PPO 批次在更新优化器前检查梯度和损失。PPO 按阶段去均值，拆分熵控制统计与原始熵梯度，分别裁剪 Muon 和 AdamW，并均匀混入重分析样本。
- 新 V4 模型导出 `RNETv219`，包含状态条件化牌库查询与每职业四个信念原型。`RNETv218` 和旧检查点保留原有权重布局。新 V4 的特权 Critic 核心查询覆盖敌方主战者、双方纹章以及可见实体。

### 吞吐与联赛

- 在线训练默认使用 RAM 去重、锁页双缓冲预取和批量结构化决策打分。冻结模型的比率回放与特权估值共用状态编码。
- CUDA Graph 支持小批次桶，直接从锁页缓冲写入图输入。C# 按模型、输出模式和动作宽度攒批，现成批次可直发，共享内存直接序列化。历史粒子打分与斩杀验证走异步调用。
- 晋升默认按配对块计算区间。完整面板未发现显著退化时推进已筛选基线，面板不足时保留基线。投机采集以文件接收输出，只在通过筛选后接收轨迹。
- PFSP 混合均匀保底，按对手、职业方向和先后手使用短板权重。残局池持续抽样。快照蒸馏只使用已接受的近期检查点和轨迹，每个教师只预计算一次目标。Exploiter 使用配对评估，并在有合格结果时为后续采集预留席位。

### 验证

- Windows Release 构建及 C# Omega 契约检查通过。Python 100 项测试中 98 项通过，两项 Linux GPU 仲裁测试由 Windows 跳过。
- RTX 4060 Laptop 的 Stage 3 实测最大数值偏差为 `8.702e-6`，CUDA 批推理两次实测分别为每秒 6,496 和 7,176 个局面。
- 12 局 V4 实际采集写出 1,266 条在线决策。C# 与 Python 用同一权重回放的最大 PPO 比率误差为 `4.77e-7`。双模型 CUDA 共享内存采集及 BF16 PPO 均已跑通。
- 在 BF16 PPO 第二批梯度中注入 NaN，跳过该批，其余三批正常更新，EMA 共更新三次，模型参数保持有限。
- 采用默认 `-0.02` 晋升边界完成 56 个配对块共 224 局。另完成两轮快照蒸馏和 RNET 导出。
- 使用新版采集器生成的战术数据完成一轮 CUDA SFT。训练后 V4 检查点的牌库查询已产生非零调制权重，375 条跨语言 PPO 回放的最大比率误差为 `2.38e-7`。
- Exploiter 独立完成 64 局配对评估，得分率 `0.50`，按 `0.56` 注册条件未进入联赛。
- 两轮缩小预算的冲刺完成了 PPO、重分析、投机采集、晋升筛选、快照蒸馏和独立校准。初始权重与最终产物均为战术题 10/12，严格门槛要求 12/12。记录时教师对局仍在运行，最终冲刺报告尚未生成。
