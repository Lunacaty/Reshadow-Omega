# 260 · Reshadow-Omega 强化学习系统多维度源码审阅、评分与满分重构方案

> **审阅范围**：基于当前代码库真实源码（Python `tools/reshadow_omega/` + C# `tools/decksearch/Omega/`）的独立一线审阅，不依赖任何过往审阅文档，不背负旧权重/旧契约包袱。  
> **审阅原则**：只聚焦**让模型变强（训练效果/收敛稳定性）**、**让训练变快（采样与更新吞吐）**和**消灭拖累训练的真 BUG**；坚决拒绝在训出强模型之前堆砌校验、审计、模型档案、历史追踪等臃肿仪式感。

---

## 一、多维度总评与评分总览

**综合加权得分：5.8 / 10**（架构底子很好、核心思路正确，但被几个**致命代码 BUG**、**严重的 GPU-CPU 同步与 FP32 吞吐瓶颈**、以及**过重的训练期仪式开销**严重拖累；修完 P0 即可立刻开训，做完 P1 吞吐可提速 **3×–5×**）。

| 维度 | 当前评分 | 核心结论（一句话） | 满分关键发力点 |
|---|---:|---|---|
| **1. 代码可运行性与正确性** | **4.5 / 10** | 存在导入崩溃、Muon NaN 毒化、`actor_stopped` 砸崩 LR、规则/双端错位等真 BUG | 立刻清零 7 个 P0 硬伤 |
| **2. 神经网络架构与表征** | **7.5 / 10** | 3-Token 读出 + QK-Norm + 5-bit ActionSet + 残差特权 Critic 思路先进，但有显存浪费与细节缺口 | 紧凑 9 槽信念损失、特权 Critic 补动态手牌特征、AST 池化归一化、Fused RMSNorm/FFN |
| **3. 纯在线 RL 与联赛机制** | **6.0 / 10** | 非对称特权 GAE + SPO + EMA 磁体框架扎实，但被早停雪崩、SPO+dual_clip 截断、离线行浪费和 PFSP 衰减拖累 | 修早停/回滚、解绑 SPO 与 dual_clip、去掉离线行无效前向、改 PFSP 采样 |
| **4. 课程训练与冷启动设计** | **5.5 / 10** | 10.8M 大模型喂 2.7 万 BC 行导致全阶段 Epoch-2 过拟合；Stage 5 浅层 1 步搜索反降棋力（75.4%→68.3%） | 砍掉低效 Stage 5 浅层自博弈，BC+DAgger 快速热启动后直切高吞吐在线 PPO |
| **5. 搜索算法与信念决定化** | **6.5 / 10** | Gumbel + Completed-Q + 双向 PUCT + 粒子过滤完整，但叶展开每次强制 22 步贪心尾模拟把搜索拖慢 5×–10× | 去掉/按需触发叶尾贪心展开、同回合树复用、换牌/多选复用主干 `encode_state` |
| **6. 训练与推理吞吐效率** | **5.0 / 10** | 在线采集默认 FP32、全量非 TF32 比率复算、每步 `.item()`/`.tolist()` 同步、AoS IPC 12 次跨步拷贝 | 默认 BF16 采集、消除全部逐批同步、SoA 共享内存、CUDA 晋升评估、Fused 算子 |
| **7. 系统精简度与开训节奏** | **5.5 / 10** | 训前复核、224 局 CPU 晋升门禁、重复哈希等占用 40%–60% 墙钟时间，推迟有效步数积累 | 砍掉/大幅缩减训练期重校验，执行三阶段短平快落地表 |

---

## 二、逐维度问题诊断与满分具体方案

### 维度 1：代码可运行性与正确性（4.5 / 10 → 10 / 10）

这部分全都是**已经躺在当前源码里的真 BUG**，直接导致崩溃、权重毒化、训练停滞或 C#/Python 行为分裂，必须 P0 清零。

#### BUG 1.1（致命崩溃）：`LEGACY_ACT_FEAT_DIM` 已从 `omega_core.py` 删除，但训练入口仍在导入
- **源码证据**：
  - `tools/reshadow_omega/training_columns.py:18`：`from omega_core import LEGACY_ACT_FEAT_DIM, LEGACY_FEAT_DIM`
  - `tools/reshadow_omega/train_policy_ppo.py:42`：`from omega_core import (..., LEGACY_ACT_FEAT_DIM, ...)`
  - `tools/reshadow_omega/omega_core.py:21-29`：仅定义了 `LEGACY_FEAT_DIM = 40`，**未定义 `LEGACY_ACT_FEAT_DIM`**。
- **后果**：`train_omega.py`（依赖 `training_columns.py`）和 `train_policy_ppo.py` 启动即抛 `ImportError`。
- **满分方案**：既然已放弃旧契约兼容，直接删除 `training_columns.py:44-45` 和 `train_policy_ppo.py:336-341` 中对 `OTRAJ002/003` 旧 20 维动作特征的兼容分支与导入，统一只认当前 V5 维度（`FEAT_DIM=56, ACT_FEAT_DIM=28`）。

#### BUG 1.2（权重永久毒化）：`Muon.step()` 的 NaN/Inf 守卫乘法在 IEEE-754 下彻底失效
- **源码证据**：`tools/reshadow_omega/omega_optim.py:89-95`
  ```python
  norms = torch._foreach_norm(active_grads)
  finite_flags = [torch.isfinite(n) for n in norms]
  for g, ok in zip(active_grads, finite_flags):
      g.mul_(ok.to(dtype=g.dtype))
  ```
- **后果**：IEEE-754 规定 `NaN * 0.0 == NaN`、`Inf * 0.0 == NaN`。一旦某层梯度出现哪怕一个 `NaN` 或 `Inf`，`g.mul_(0.0)` 不仅清不掉，还会把 `Inf` 变成 `NaN` 写入 `momentum_buffer`，从此该层参数永久损坏。且这个 Python 循环每步发射 ~70 次零碎小 kernel。
- **满分方案**：改为 `g.masked_fill_(~ok, 0.0)`（GPU 原地零同步、真正用 0 覆盖 NaN/Inf）；更好的是在按 shape 拼成 `blocks` 之后，用单次 `torch.where(valid_mask, blocks, 0.0)` 批量处理，同时省掉 70 次 kernel 发射。

#### BUG 1.3（训练直接停摆）：`actor_stopped` 冻结 `ema_kl_val` 却不暂停 KL-LR 刹车，把学习率砸死到 1% 长达 30+ 轮
- **源码证据**：`tools/reshadow_omega/train_policy_ppo.py:1862-1925, 2380-2384, 2607`
  - 当 `approx_kl > target_kl` 触发 `actor_stopped = True` 后，第 1862 行 `if updated and not actor_stopped:` 停止更新 `ema_kl_val`；
  - 但该 epoch 继续跑完剩余 batch（为了继续训 Critic/Belief），而第 1917–1924 行的 KL-LR 刹车**没有检查 `not actor_stopped`**，于是每隔 4 个 batch 持续执行 `kl_lr_scale = max(0.01, kl_lr_scale * 0.7)`，直接把 `kl_lr_scale` 砸到地板 `0.01`；
  - 更糟的是：`kl_lr_scale` 同时缩放了 `adam` 和 `muon`（把剩下的 Critic/Belief 更新也一起锁死到 1% LR），并被持久化到 `trainer_state.pt`，后续每轮冲刺只恢复 `× 1.15`，**一次早停就废掉后面 ~33 轮训练**；
  - 同理，第 1910 行的 `target_entropy` 自适应控制器、第 1884 行的 `ema.update(model)` 和第 1892–1909 行的 actor 指标统计均缺少 `not actor_stopped` 保护。
- **满分方案**：
  1. 将 `target_entropy` 控制器、KL-LR 刹车、`ema.update(model)` 以及 actor 指标累加全部包进 `if not actor_stopped:`；
  2. `actor_stopped = True` 后，仅用 `base_lr`（不乘 `kl_lr_scale`）继续更新 Critic/Belief，且完全跳过 Actor/EMA 前向（见维度 6）；
  3. 仅在触发 `actor_stopped` 的**那一瞬间**做一次受控降速（例如 `kl_lr_scale = max(0.2, kl_lr_scale * 0.8)`），绝不连环刹车。

#### BUG 1.4（游戏规则错位）：`OmegaEncoder.cs` 的攻击与模式抉择特征仍残留 `CannotBeDestroyed` 误判
- **源码证据**：
  - `tools/decksearch/Omega/OmegaEncoder.cs:512-514`：
    ```csharp
    bool kills = !tBarrier && !tImmune && !tCannotDestroy && ((sBane && dmg > 0) || dmg >= targ.Life);
    bool survives = subj.IsSuperEvolved || sBarrier || sImmune || has(subj, ids.CannotBeDestroyedKeyword) || ((!tBane || tDmg <= 0) && subj.Life > tDmg);
    ```
  - `OmegaEncoder.cs:928, 932, 937, 943`（`EncodePendingChoice` 模式分支 AOE/单解清场统计）同样用 `!has(e, ids.CannotBeDestroyedKeyword)` 排除了可被伤害打死的随从。
- **后果**：影之诗 WB 中「不可破坏」只防必杀（Bane）和破坏效果，**不防伤害把血量打到 0 致死**。这导致攻击动作的 `kills/survives/tradeNet/statDelta` 和 AOE 清场特征全部喂给网络错误的物理规律。
- **满分方案**：与 `omega_core.py:859-863` 对齐：
  - `kills = !tBarrier && !tImmune && (dmg >= targ.Life || (sBane && dmg > 0 && !tCannotDestroy))`；
  - `survives = subj.IsSuperEvolved || sBarrier || sImmune || (subj.Life > tDmg && (!tBane || tDmg <= 0 || has(subj, ids.CannotBeDestroyedKeyword)))`；
  - 第 928/932/937/943 行移除 `!has(e, ids.CannotBeDestroyedKeyword)`。

#### BUG 1.5（双端不一致 + 语义污染）：融合动作 `act_dst` 被强行覆写为 `1`（`OPP_BELIEF_CTX`）
- **源码证据**：`omega_core.py:1141, 1160` vs `OmegaInference.cs:1032, 1088, 1095`
  - Python 第 1141 行：`act_dst = torch.where(has_materials, act_dst.clamp_min(1), act_dst)`，把 `act_dst == 0` 的融合动作改成了 `1`，随后把改坏的 `act_dst` 传给 `ActionSetBlock._action_relation_bias`，导致无关融合动作之间误触发 `same_dst`，并与任何 `src == 1` 的动作误触发 `src == dst`；
  - C# SIMD 没有改写 `ActionDstTokens[a]`，两边行为不一致。
- **满分方案**：删除 `omega_core.py:1141`，改为在第 1156 行传 `explicit_destination = explicit_destination | has_materials` 给 `pointers(...)`。

#### BUG 1.6（双端不一致）：暗牌槽位候选掩码未过滤 `deck_posterior <= 0`
- **源码证据**：`omega_core.py:1012`（`candidates = constructible_mask & (max_rem > 0)`）vs `OmegaInference.cs:776`（`if (deckPosterior[c] <= 0f) continue;`）。当粒子/贝叶斯先验覆写（`override_deck_posterior`）将某些卡置 0 时，Python 仍以 `log(1e-3)` 让其进入 softmax 抢占概率质量。
- **满分方案**：`omega_core.py:1012` 改为 `candidates = constructible_mask & (max_rem > 0) & (deck_posterior > 0.0)`。

#### BUG 1.7（缓存失效）：`IsValidCurrentRnet` 仍校验旧魔数 `"RNETv219"`
- **源码证据**：`tools/decksearch/Omega/OmegaInference.cs:2857` 检查 `magic != "RNETv219"`，而 V5 导出的是 `"RNETv220"`。每次启动都被判缓存失效，被迫拉起慢速 Python `--mode adapt` 子进程。
- **满分方案**：改为 `magic != "RNETv220"` 并严格比对 `fDim/aDim/sDim`。

---

### 维度 2：神经网络架构与表征能力（7.5 / 10 → 10 / 10）

V5 主干（6L 256d / 8H, AdaLN, QK-Norm, SwiGLU, 3-Token 读出, 2 层双向 ActionSetBlock, 残差特权 Critic）设计水准很高，但存在以下直接影响**表征质量与显存/算力效率**的短板：

1. **特权 Critic 丢失对手暗手的动态槽位特征（直接限制 GAE 方差降低上限）**
   - **现状**：`omega_core.py:795-800` 中 `h_toks = full_emb[h_ids]` 只把对手暗手的静态卡面嵌入送入 `priv_cross_attn`，丢弃了 `entity_feats` 里的动态特征（增幅次数、融合次数、减费、持有回合数、是否起手保留）。在影之诗中，一张 18 费超越和一张减到 0 费的超越完全是两张牌。
   - **方案**：在 `compute_privileged_wdl` 中按 `order_h` 同步 gather 对应的 `entity_feats` 槽位特征，经一层轻量线性投影（`priv_slot_proj`）加到 `h_toks` 上再过 `priv_kv_norm`。仅增 ~10K 参数，特权价值对增幅/连击/减费套的解释方差会显著提升。

2. **AST 编码器池化前缺少 RMSNorm，残差流尺度失控**
   - **现状**：`SymbolicAstEncoder._encode_ast_bucket`（`omega_core.py:292-296`）直接拿未经归一化的 Pre-RMSNorm 残差流 `h`（叠加了 `tok_emb + depth_emb + val_proj + tree_out + 2 层 ast_layers`）和 `ast_pool_queries` 做点积注意力，容易早期 softmax 饱和，且与 `meta_out` 相加时量级失配。
   - **方案**：在 `pool_scores` 前加一层 `self.ast_pool_norm = RMSNorm(d_model)`。

3. **实体关系偏置 `super_evo` 保护判定与 FlashAttention 退化**
   - **现状**：
     - `omega_core.py:858`：`source_protected = barrier | immune | (super_evo & (owner > 0))` 用了观察者视角 `owner > 0` 而非当前回合行动方；
     - `omega_core.py:871, 1048`：为全部 6 层生成稠密 `[B, 6, 8, 64, 64]` 浮点偏置（`B=512` 时单步 ~200 MB），尽管 97.5% 的元素都是 0（非随从对），却导致 6 层全部无法走 FlashAttention。
   - **方案**：
     - 读取 `feats[:, 1, 31] > 0.5`（`isActivePlayer`）决定哪一方享有超进化回合免伤，或按行动方修正；
     - 将 `entity_relation` 仅施加在 **Layer 0–1**（前两层足以完成全部随从交换关系推理），Layer 2–5 改用纯布尔 `pad_mask` 走原生 FlashAttention，兼顾表达力与 ~25% 主干提速。

4. **槽位信念损失 `slot_logits_all` 分配 `[B, 64, C]` 造成 7.1× 显存与算力浪费**
   - **现状**：`omega_core.py:1014-1020` 与 `belief_slot_loss:692-709` 明明最多只有 **9 个对手暗手槽**（`compact_order` 宽 9），却分配 `[B, 64, C]` FP32 张量并在全 64 槽上跑 `log_softmax`（86% 是 `-1e9` 填充）。
   - **方案**：训练期直接返回紧凑 `(reported_slot_logits [B, 9, C], compact_order [B, 9], compact_active [B, 9])`，在 `belief_slot_loss` 内部 `targets.gather(1, compact_order)`，立刻减少 **86%** 槽位信念显存与计算。

5. **`Muon` 宽矩阵步长偏小（`omega_optim.py:105`）**
   - **现状**：`scale = max(1.0, height / float(cols)) ** 0.5` 对宽矩阵（`ffn_down [256, 672]`、`ctx_proj [256, 768]`、`wdl_hid [256, 768]`、`deck_pool.out_proj [256, 1024]`）恒给 `1.0`，导致它们的逐元素 RMS 更新比 `ffn_gate` 小 **1.6×–2.0×**。
   - **方案**：改用 Moonlight 标准的 RMS 对齐缩放 `scale = 0.2 * max(height, cols) ** 0.5`（对应 `lr_muon ≈ lr_adam` 即可同尺度，或保持 `max(height, cols) / cols` 校正），并把 `cuda_amp_dtype` 按 device index 缓存起来避免每步反复查设备属性。

---

### 维度 3：纯在线 RL 算法与样本效率（6.0 / 10 → 10 / 10）

在线 PPO/SPO 是突破教师上限、真正产出超人棋力的主引擎，当前有 5 个直接制约学习信号质量的问题：

1. **修复 `actor_stopped` 早停雪崩（见 BUG 1.3）**
   - 这是目前在线 RL 最大的隐形杀手：只要有一轮稍有波动触发 `target_kl`，后续 30 轮相当于停训。

2. **解除 SPO 与 `dual_clip = 3.0` 的过早梯度截断冲突**
   - **现状**：`train_policy_ppo.py:1670-1688` 中，当 `policy_objective == "spo"`、`clip_eps = 0.15`、`dual_clip = 3.0` 且 `A < 0` 时，SPO 的线性 Huber 惩罚在 `ratio ≈ 1.77` 处就撞上 `3.0 * A`，`dual_clip` 直接把拉回 `ratio` 的负梯度截断为 0！
   - **方案**：`policy_objective == "spo"` 时默认关闭 `dual_clip`（SPO 自身已有 `ratio_clamp` 与线性尾部惩罚，天然有界）；仅在 `ppo` 模式下保留 `dual_clip`。

3. **晋升回滚机制改进：不要无脑白丢 4 轮且原样重踩同一个坑**
   - **现状**：`run_v2_ppo_sprint.py:698-701` 每 4 轮晋升筛查一次，一旦拒绝就回退到 4 轮前并原样恢复 `kl_lr_scale`，白扔 4 轮算力后用同样的步长再撞一次墙。
   - **方案**：
     - 回滚时自动将恢复的 `trainer_state.pt` 中 `kl_lr_scale` 乘以 `0.6`（与 `atomic_rollback` 保持一致）；
     - 晋升筛查改用 CUDA 后端（见维度 6），并把日常门禁改为「每 4 轮快速 32 块（128 局）CUDA 筛查」，把 224 局大评估留给里程碑节点。

4. **消除在线 minibatch 中离线行（`is_online == 0`）的无效主干与 Critic 前向**
   - **现状**：`train_policy_ppo.py:1341-1349, 1705-1737` 当轨迹中混入非在线行时，`wdl_loss` / `priv_loss` / `aux_loss` / `hl_loss` 全部乘 `online_f` 清零，但 `encode_state`、`compute_privileged_wdl`、`compute_hl_gauss_logits` 仍对全批跑完前向与反向，白烧算力并缩小有效在线 batch size。
   - **方案**：`train_indices` 直接只取 `is_online == 1`（或将 `compute_privileged_wdl` / `compute_hl_gauss_logits` 仅对 `online` 子切片执行），保证每个 minibatch 100% 是有效在线决策。

5. **修复 PFSP 对手池的 `freshness` 惩罚与过细分层噪声**
   - **现状**：
     - `pfsp_league.py:183`：`freshness = max(0.25, math.exp(-age / 24.0))` 会把久未出场的强力历史对手/专家采样概率压低最多 **4×**，形成「越不打越不抽」的遗忘闭环；
     - `pfsp_league.py:240`：按 `7×7×2 = 98` 个 `(己方职业, 敌方职业, 先后手)` 细分桶统计，每轮每对手仅 ~55 局新开局（每桶 0.56 局），再叠 `Beta(3,3)` 先验，权重基本是围绕 `1.0` 的噪声。
   - **方案**：
     - 去掉 `freshness` 衰减，改为对 `games < 32` 的新/冷门对手给轻量探索下界（如 `min_prob = 0.05`）；
     - 条件补弱先聚合到 28 个无向职业对或 7 个己方职业（样本量提升 3.5×–14×），先验降为 `+1.5 / +3.0`。

---

### 维度 4：课程训练与冷启动设计（5.5 / 10 → 10 / 10）

README 中的历史实测已经暴露了核心病因：**Stage 4-BC、DAgger、Stage 5 全部在 Epoch 2 就早停过拟合**，且 **Stage 5 自博弈后裸网胜率从 75.4% 反而掉到 68.3%**，Gate-5A 对集束教师只有 38.4%。从源码看，原因非常清楚：

1. **数据量与模型容量严重失配（10.8M 模型喂 2.7 万行）**
   - **现状**：`OmegaTrainingPipeline.cs:766-768` 用 10.8M 模型、`lr=2e-3`（Muon `7e-3`）、`epochs=16` 去训仅 ~2.7 万行 BC 数据，2 个 epoch（~210 步）就直接记背过拟合；`ema_decay=0.995` 还没预热完就被早停选中导出。
   - **方案**：
     - **冷启动先用轻量合理规模或扩大冷启动数据**：在当前数据规模下，要么把 BC 教师局数拉到 **2,000–3,000 局**（~10 万+ 决策行）并把 `lr` 降到 `8e-4`（`epochs=6~8`），要么先用 `4L 192d`（~4.5M）快速跑通整个 RL 闭环验证胜率曲线，跑通后再扩 `6L 256d`；
     - 严禁在 2.7 万行数据上配 `lr=2e-3` 训 16 个 epoch。

2. **修复 `eval_validation_losses` 口径错位与早停指标失衡**
   - **源码证据**：`train_omega.py:480-481, 508`
     - 验证集 `policy_target_loss(l_pi, t_pol)` 漏传 `legal_mask=l_msk`，把大量 0-loss 的强制单动作行算进平均，稀释了 `valPolicyLoss`；
     - `valComposite = vp + 0.35*vw + 0.10*va + 0.20*vb`，而 WDL 和 Belief 在小数据集上极早过拟合（Epoch 2 反弹），把还在下降的 Policy 强行锁死在 Epoch 2。
   - **方案**：验证集补传 `legal_mask=l_msk`，并用 `valPolicyLoss + 0.20 * valWdlLoss + 0.10 * valBeliefLoss` 选模，同时把 `train_omega.py:724` 改为「R-NaD 激活时保留学生 Card-ID Dropout，仅在计算 `loss_rnad` 时与锚点共享同一无 Dropout 视图或同一掩码」，避免 Stage 5 彻底丢掉零样本泛化训练。

3. **战略取舍：砍掉低效的 Stage 5 浅层 1 步 Gumbel 自博弈，BC + DAgger 后直切在线 PPO**
   - **现状**：`OmegaTrainingPipeline.cs:845-905, 2083` 的 Stage 5 仍用 1 步浅层 `GumbelSearchPilot`（280 局/代），Gen≥2 还扔掉了 BC 数据，结果用带噪声的 1 步搜索标签覆盖了多步集束教师学到的连招直觉，导致棋力倒退（75.4% → 68.3%）。
   - **方案**：
     - **最短强路径**：`Stage 4-BC（多步教师） → Stage 4-DAgger（纠偏到裸网 75%+） → 直接进入高吞吐纯在线 SPO/PPO + PFSP 联赛 + 定期少量 32-sim 搜索重分析`；
     - 把 Stage 5 离线搜索自博弈改为**可选路径**而非必经瓶颈，省下 3+ 小时无效算力，把所有 GPU 时间集中砸在在线 PPO 的大规模自博弈步数上。

---

### 维度 5：搜索算法与信念决定化（6.5 / 10 → 10 / 10）

1. **消除 `OmegaHistoryPilot` 叶展开时的「22 步贪心尾模拟」吞吐黑洞**
   - **源码证据**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:576-579, 602-651, 971-1111`
   - **问题**：每次扩展一个叶节点，`needsOwnTail = true` 都要串联跑最多 **10 步 `CompleteOwnTurnTailsAsync`** + 最多 **12 步 `CompleteEnemyTailsAsync`**，导致 32 次模拟实际触发 **150–400 次网络前向**（拖慢 5×–10×），而且在早期裸策略还不强时，贪心尾 rollout 会引入巨大的策略偏差，污染叶估值。
   - **满分方案**：
     - **默认直读叶节点 Value 头**（AlphaZero/Gumbel MuZero 标准范式）：叶展开时只做 1 次 `OmegaOutput.Full`（同时拿子节点策略先验和当前叶估值），不再跑 10+12 步贪心尾 rollout；
     - 仅在**回合结束切到敌方回合且己方血量危急 / 可斩杀边缘**（或作为可选开关 `--search-rollout-tail`）才做轻量敌方响应检查；
     - 把省下来的 5×–10× 推理预算直接换成更大的树模拟数（例如 `N=64~128` 双向 PUCT），真实前瞻深度更深且完全由树搜索而非弱贪心主导。

2. **换牌与多选决策复用 `encode_state`（砍掉 75% 冗余主干前向）**
   - **源码证据**：`OmegaHistoryPilot.cs:217-220, 262-263`
   - **问题**：4 张牌换牌或 3 选多目标时，每选 1 步都重跑整套 6 层 Transformer 主干，尽管实体状态 `x` 100% 没变，只改了 `act_feats[8..9]`。
   - **方案**：在推理接口（至少 SIMD 与训练期重算）缓存一次 `encode_state` 输出 `x`，后续子步仅重跑轻量 `score_actions(x, ...)`（耗时不到主干的 10%）。

3. **同回合搜索树复用**
   - **现状**：`OmegaHistoryPilot.cs:389-390` 每走一步就丢弃整棵 `rootNode` 和 `transposition` 表。影之诗一回合通常连续执行 4–8 个动作，同回合内大量子树被反复重算。
   - **方案**：在 `OmegaHistoryPilot` 内缓存上一步执行动作对应的子节点 `Children[(chosenActIdx, nextPostHash)]`，若仍在同一己方回合且命中则直接继承子树与访问计数。

---

### 维度 6：训练与推理吞吐效率（5.0 / 10 → 10 / 10）

这是**投资回报率最高**的维度：不需要改任何算法思想，纯粹消灭不必要的 FP32、同步停顿与内存拷贝，就能把端到端训练速度提升 **3×–5×**，同等时间多打 3–5 倍对局，棋力自然水涨船高。

| 序号 | 瓶颈位置 | 当前痛点 | 具体优化方案 | 预期收益 |
|---|---|---|---|---|
| **T1** | `OmegaInference.cs:2405-2410, 2653` | 在线 CUDA 自博弈 `CreateOnPolicy` 默认 `useFp16 = false`（纯 FP32），浪费 Tensor Core 且与 BF16 训练精度不一致 | SM80+ 默认开启 **BF16** 推理（T4 等 SM75 用 FP16），仅在显式设 `OMEGA_DAEMON_FP16=0` 时回退 FP32 | 在线采集提速 **1.8×–2.5×** |
| **T2** | `train_policy_ppo.py:1033-1051, 2262-2268` | 每轮 PPO 开训前跑**全量 100% 数据、纯 FP32 且关闭 TF32** 的 `verify_ppo_ratio_unity`，且每 batch `.cpu()` 同步，单次耗时堪比一整个训练 epoch | 1. 比率抽检只抽固定 **512 行**（足够抓契约漂移）；<br>2. 特权基线 `initial_values` 改用 **BF16 + TF32** 批量算完后一次性 D2H | 每轮 PPO 开训准备提速 **5×–8×** |
| **T3** | `train_policy_ppo.py:1857-1858`<br>`train_omega.py:851`<br>`omega_optim.py:298-299`<br>`search_reanalysis.py:111` | 四处每步强制 GPU-CPU 同步：PPO 每 minibatch `.tolist()`；课程 BF16 每步 `is_finite.item()`；`ModelEma` 传 0-d CUDA tensor 给 `_foreach_lerp_` 隐式 `.item()`；重分析 `bool(mull_rows.any())` | 1. PPO 改为每 4/8 步或异步 pinned D2H 检查 `kl/entropy`；<br>2. `train_omega.py` BF16 改用 GPU 侧 `torch.where` 守卫或每 8 步抽查；<br>3. `ModelEma` 传 `[w_base] * len(floating)`；<br>4. `search_reanalysis.py` 预载时直接掩码 | GPU 利用率显著拉升，训练提速 **25%–45%** |
| **T4** | `omega_core.py:345-348, 365-366, 311, 986-990, 1014-1020` | 1. 自定义 `RMSNorm` 每次发 6 个小 kernel（单前向 ~300 次）；<br>2. `ffn_gate`/`ffn_up` 未融合；<br>3. `compute_card_tables` 每步 4 次 CPU→GPU 拷贝索引；<br>4. `zs_full_ast` 对 `[B,64,D]` 无条件做 `full_norm`；<br>5. `slot_logits_all` 膨胀 7.1× | 1. 换成原生融合 `F.rms_norm(...)`；<br>2. 融合 `ffn_gate_up = Linear(d, 2*ffn_dim)`；<br>3. `_refresh_pad_cache` 预注册桶索引 buffer；<br>4. `zs_table` 在 `[C, D]` 上算一次；<br>5. 紧凑 9 槽 `belief_slot_loss` | 前向+反向提速 **35%–60%**，显存省 **~30%** |
| **T5** | `train_policy_ppo.py:1465-1694, 1481` | `actor_stopped=True` 后仍白跑全部 Actor + EMA 前向；`ema_tables` 每 8 个 batch 就重算全库 AST | `actor_stopped=True` 时跳过 Actor/EMA/AST 一致性分支；`ema_tables` 改为每 epoch 算一次（`decay=0.997` 下 8 步几乎无变化） | 早停后剩余 epoch 提速 **~2×** |
| **T6** | `omega_core.py:2044-2109`<br>`OmegaInference.cs:1839-1845, 1944-1946` | 共享内存是 AoS 布局，Python 在 GIL 下做 12 次跨步拷贝；C# `SubmitBatchAsync` 把 `<128` 批次拆成 N 个独立 TCS 任务，`GatherBatchesAsync` 死循环 `SpinWait` 烧满一核 | IPC/SHM 改为 **SoA 列式布局**（单次连续 `memcpy`）；`_channel` 直接接收小批次结构体；`SpinWait` 加迭代上限后 `Yield` | 推理守护进程 CPU 瓶颈下降 **60%+** |
| **T7** | `run_v2_ppo_sprint.py:248` | 默认 `--promotion-backend simd` 在 CPU 上打 **224 局**晋升评估，即使开了 `--actor-backend cuda` 也不走 GPU | `--promotion-backend` 默认跟随 `--actor-backend`（CUDA），且日常筛查默认降为 32 块（128 局） | 晋升评估耗时缩短 **4×–8×** |
| **T8** | `OmegaEncoder.cs:1322-1780` | 每次编码大量 `new Dictionary` / `new HashSet` / LINQ，64–128 并发自博弈产生高额 GC 停顿 | 用 `ArrayPool` / 线程局部复用的 `Dictionary` 和手写 `for` 循环替换热路径 LINQ 与临时集合 | 64–128 并发自博弈 CPU 提速 **20%–35%** |

> **补充加速利器**：在完成 T3 + T4 后，对 `ReshadowOmegaModel.encode_state` 和 `score_actions` 的定长主干开启 `torch.compile(mode="default")`（仅训练期，CUDA 守护进程继续用已有的 CUDA Graphs），在 PyTorch 2.x + SM80+ 上可再白拿 **20%–35%** 训练吞吐。

---

### 维度 7：系统精简度与开训节奏（5.5 / 10 → 10 / 10）

这是决定项目能不能**尽快训出强 AI**而不是陷入「永远在修基建、永远不开训」死循环的关键。

#### 必须执行的「减法清单」（训出强模型前坚决不做 / 立即关闭）
1. **不再保留任何旧权重/旧轨迹格式兼容代码**（直接删掉 `OTRAJ002/003/004-007` 兼容分支、`load_compatible_state_dict` 里冗长的旧维度补齐逻辑），代码立刻清爽一半且杜绝 `LEGACY_ACT_FEAT_DIM` 这类残留事故。
2. **训练循环内不做全量复核与重复哈希**：
   - `verify_ppo_ratio_unity` 从全量纯 FP32 改为「随机 256–512 行快检」；
   - 去掉同一份权重/轨迹在单轮冲刺里被重复算 3 次 SHA-256；
   - 训练期默认关闭 `--verify-cache`、`--verify-preloaded-batches`、2048 行回合分桶诊断等额外全量扫描。
3. **不新增、不扩展任何「训成之后才有用」的周边系统**：
   - 暂缓动 `bradley_terry.py`、`surrogate_cmamae.py`、`deck_pool_updater.py`、`MetaEcologySolver.cs`、`OmegaModelRegistry.cs`、`OmegaExposureAudit.cs` 等；
   - 删掉 `train_policy_ppo.py:838-864` 死代码 `compute_privileged_values()`。
4. **两条训练路线合流，不要同时维护两套重型流程**：
   - 课程管线只负责 **Stage 4-BC + DAgger 快速出冷启动种子**；
   - 主战场全部押注在 **纯在线 SPO/PPO + PFSP 联赛 + 轻量残局池**。

---

## 三、分阶段落地路线图（有取舍、最快开训）

严格按「先止血开训 → 再拉满吞吐 → 最后冲刺上限」三步走，**不要等全部改完才开始第一轮训练**！

### 阶段 A（P0：半天内改完，立刻具备健康开训条件）
1. **删残留修崩溃**：移除 `training_columns.py` / `train_policy_ppo.py` 对 `LEGACY_ACT_FEAT_DIM` 的旧格式导入。
2. **修 `Muon.step` NaN 毒化**：`g.mul_(ok...)` → `g.masked_fill_(~ok, 0.0)`（`omega_optim.py:92-93`）。
3. **修 `actor_stopped` LR 雪崩**：把 KL-LR 刹车、熵控制、EMA 更新、Actor/EMA 前向全部包进 `if not actor_stopped:`（`train_policy_ppo.py:1862-1925`）；SPO 关闭 `dual_clip`；晋升回滚时衰减 `kl_lr_scale *= 0.6`。
4. **修规则与双端一致**：
   - `OmegaEncoder.cs:512-514, 928-943` 修复 `CannotBeDestroyed` 伤害致死判定；
   - `omega_core.py:1141` 去掉 `act_dst` 覆写，改传 `explicit_destination | has_materials`；
   - `omega_core.py:1012` 补 `& (deck_posterior > 0.0)`；
   - `OmegaInference.cs:2857` 魔数改为 `"RNETv220"`。
5. **开训前立刻打开的两个零风险提速开关**：
   - `OmegaInference.cs:2405-2410` 在线 CUDA 采集默认启用 BF16/FP16；
   - `train_policy_ppo.py:2262-2268` 把 `verify_ppo_ratio_unity` 缩减为 512 行抽检 + BF16/TF32 算基线；
   - `run_v2_ppo_sprint.py:248` 晋升筛查默认跟随 `--actor-backend cuda`。

> **里程碑 A**：完成上述 5 项后，**立刻启动一轮基线训练**（BC + DAgger 2,000 局冷启动 → 在线 SPO/PPO 冲刺 20–40 轮），拿到真实的 V5 胜率曲线与瓶颈计时数据。

### 阶段 B（P1：吞吐提速 3×–5×，把每轮采集从 256 局拉到 1024+ 局）
1. **消除全部每步 GPU-CPU 同步**：`train_policy_ppo.py:1857`（每 4/8 步异步检）、`train_omega.py:851`、`omega_optim.py:298`（`ModelEma` 传 list）、`search_reanalysis.py:111`。
2. **模型算子与显存瘦身**：`RMSNorm` → `F.rms_norm`、融合 `ffn_gate_up`、紧凑 9 槽 `belief_slot_loss`、预注册 AST 桶索引 buffer、`zs_table` 仅算 `[C, D]`、`entity_relation` 仅放前 2 层（后 4 层走 FlashAttention）、`ema_tables` 改为每 epoch 重算。
3. **清理在线批离线行浪费**：`train_indices` 仅保留 `is_online == 1`。
4. **升级 IPC 为 SoA 共享内存** + 修复 `CudaTcpBatchClient` 拆批与 `SpinWait` 空转。
5. **搜索加速**：`OmegaHistoryPilot` 默认关闭每叶 22 步贪心尾模拟，改为叶直读 Value 头 + 增大树模拟预算。

> **里程碑 B**：同等 GPU 时间下，在线自博弈局数与梯度步数提升 **3×–5×**，开始在大样本低方差条件下稳定爬分。

### 阶段 C（P2：架构精修与棋力冲顶）
1. **特权 Critic 补全对手暗手动态槽位特征**（增幅/减费/融合/持有回合），进一步压低 GAE 方差。
2. **`SymbolicAstEncoder` 池化前补 `RMSNorm`**；修复 `Muon` 宽矩阵 Moonlight RMS 缩放；验证集 `eval_validation_losses` 补传 `legal_mask`。
3. **PFSP 去 `freshness` 衰减 + 合理聚合职业对统计**，防止遗忘历史强对手。
4. **换牌/多选复用 `encode_state`** + **同回合搜索树复用**，把推理与搜索重分析的效率推到极致。
5. **`OmegaEncoder.cs` 热路径零 GC 化**（复用容器、去 LINQ），消除 128 并发自博弈时的 GC 抖动。

---

## 四、总结

Reshadow-Omega 已经把最难的骨架搭出来了（精确内核、战争迷雾隔离、AST 符号编码、非对称特权 Critic、CUDA Graph 批推理、双栈 SIMD）。之前迟迟没出好成绩，**并不是路线错了**，而是被两类东西拖垮了：
1. **隐蔽但致命的训练逻辑 BUG**（`actor_stopped` 把 LR 砸死到 1%、`Muon` NaN 毒化、`LEGACY_ACT_FEAT_DIM` 崩溃、规则/双端错位、Stage 5 浅层搜索覆盖教师）；
2. **严重的有效吞吐损耗**（FP32 在线采集、全量 FP32 复算、逐批 GPU 同步、224 局 CPU 晋升门禁、22 步叶尾模拟），导致单位时间喂给 10.8M 模型的真实对局样本太少。

按本文 **阶段 A → 立刻开训 → 阶段 B 拉吞吐 → 阶段 C 冲上限** 的节奏推进，不做无谓的周边系统膨胀，就能最快看到棋力稳定突破教师并持续进化。
