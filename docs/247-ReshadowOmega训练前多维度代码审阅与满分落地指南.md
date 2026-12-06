# 247 — Reshadow-Omega 训练前多维度代码审阅与满分落地指南

> **审阅定位**：基于当前 `tools/reshadow_omega/` 与 `tools/decksearch/Omega/` 真实源码的**开训前独立审计**（未参考历史审阅文档）。  
> **审阅原则**：只聚焦直接影响**训练效果（收敛/样本质量/梯度流）**、**训练速率（GPU 利用率/IPC/数据管线）**以及**拖累或中断训练的真实 BUG**；明确**拒绝**在开训前引入模型档案、历史追踪、额外校验框架等非核心膨胀项，给出有取舍的落地优先级。

---

## 一、多维度综合评分总览

当前系统整体架构非常先进（Deep Tree-Aware AST、AdaLN+SDPA+关系偏置主干、动态 K `ActionSetBlock`、8 原型低秩信念、不对称特权 Critic、turn-based GAE、双向 PUCT 信息集树、OMSH 共享内存 CUDA Graph 守护进程），**但源码中存在若干隐蔽的高危 BUG 与吞吐瓶颈**——若不先修复直接开跑，轻则浪费 2×–4× 算力、搜索重分析标签与对手树被毒化，重则触发原子回滚或宽动作对齐时直接中断长程训练。

| 维度 | 当前评分 | 权重 | 核心扣分点（简述） | 满分目标状态 |
|---|---:|---:|---|---|
| **1. 神经网络架构与梯度数值稳定性** | **8.0 / 10** | 20% | `q_cond` 误入 Muon 破坏零初始化；`RMSNorm` BF16 隐式升回 FP32；`project_slot_capacity` 2–3 轮 `1e20` 梯度爆炸；特权 Critic 16-Token 截断丢弃场面；`wdl_deck_dropout` 误盲策略主干 | 全链路 BF16 零隐式转换、零梯度爆炸点、特权 Critic 完整可见全场面、各模块正则职责严格正交 |
| **2. 在线 RL / 课程 / 蒸馏算法正确性** | **7.4 / 10** | 25% | 原子回滚必触发次轮 `checkpointSha256` 崩溃；`kl_lr_scale` 回滚降速被次轮 `0.5+0.5*s` 拉回成锯齿；SPO `clamp(-10,10)` 二次项梯度爆炸；蒸馏 `single_idx` 未打乱且缺 `slot_capacity` 平滑；`train_exploiter` 回滚死代码 | 长程自博弈零无故崩溃、KL 步长自适应平稳、SPO/PPO 与蒸馏梯度低方差无畸变 |
| **3. 搜索、信念决定化与联赛样本质量** | **7.3 / 10** | 20% | 敌方节点 `CanonicalActionKey` 跨决定化世界碰撞；`LastSearchWdl` 混入淘汰动作毒化重分析价值标签；CUDA 路径静默丢弃 `OverrideDeckPosterior`；残局池双重加权成 `[p(1-p)]^6`；PFSP 一局覆盖 Exploiter 先验 | 信息集树边键零碰撞、搜索软标签无偏、CUDA/SIMD 行为严格等价、残局池与 PFSP 分布无扭曲 |
| **4. 训练与采样吞吐效率** | **6.9 / 10** | 20% | `verify_ppo_ratio_unity` 特殊步 `batch_size=1` 循环饿死 GPU；`SubmitBatchAsync` 绕过合批 + `GatherBatchesAsync` 100% CPU LINQ 空转；CUDA Daemon CPU 端扩宽致 H2D 膨胀 4–8×；`belief_slot_loss` 每步同步；课程多页混批致 4–9× 冗余算力 + 预取退化为主线程同步 | 采样/训练双端 GPU 持续高饱和、零每步无谓 CUDA-CPU 同步、零 CPU 空转、无多页 Padding 爆炸 |
| **5. 特征编码与跨语言契约一致性** | **8.5 / 10** | 10% | CUDA Sprint 漏设 `wideSimdReplay=True` 撞 `ratioTol=1e-4`；`foeBoardAtk` 误计冻结随从；`ComputePublicStateHash` 泄露未公开 `foe.ExArea`；`OpponentRosterBelief` 漏算 `BouncedKnown` | C#/Python 数值对齐、战争迷雾零泄露、关键场面威胁信号无误导 |
| **6. 开训前就绪度与工程精简度** | **7.7 / 10** | 5% | 后台 Exploiter 与主训练争抢同卡与 96 并发；`train_omega` 默认每 100 步落盘卡顿；每轮导出无用 `ema.rnet` | 去掉冗余开销后可直接一键启动多日无人值守训练 |
| **加权总分** | **75.5 / 100** | 100% | — | **修复 Tier 0 + Tier 1 后可达 95+ / 100** |

---

## 二、分维度深度问题诊断与满分具体方案

### 维度 1：神经网络架构与梯度数值稳定性（8.0 → 10.0）

#### 1.1 `[P0 阻断BUG]` `deck_pool.q_cond.weight` 误入 Muon，第一步即摧毁零初始化
- **位置**：[omega_optim.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_optim.py#L130-L158)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L382-L384)
- **机理**：`DeckAttentionPool.q_cond` 是零初始化的原始 56 维特征投影（shape `(768, 56)`）。`HybridMuonAdamW` 显式排除了 `ada_proj`、`cond_proj`、`feat_proj` 等输入/零初始化层，唯独漏掉 `q_cond`。它进入 Muon 后（`lr_muon=5e-3`，`scale=sqrt(768/56)≈3.70`），第一步 Newton-Schulz 正交化就会施加约 `0.0185` 谱范数的跳变，直接淹没 `self.queries`（初始化 std `0.02`），破坏牌库注意力热启动。
- **具体修复方案**：
  ```python
  # tools/reshadow_omega/omega_optim.py
  # L135: is_emb_or_head 中追加
  or "q_cond" in name
  # L153: adam_nodecay 分支中追加
  elif "ada_proj" in name or "q_cond" in name or "bi_scale" in name or name.startswith(("bel_history_proj.", "bel_card_query.")):
  ```

#### 1.2 `[P0 阻断BUG]` `RMSNorm.forward()` 在 BF16 下静默升回 FP32
- **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L320-L323)（及 `serve_cuda_daemon` [omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1749-L1753)）
- **机理**：`return (x_f * rms).to(x.dtype) * self.weight` 中，无论在 `autocast(bfloat16)` 还是 `serve_cuda_daemon(use_bf16=True)`（显式保留 `RMSNorm` 为 FP32）下，先截断为 BF16 再乘以 FP32 `self.weight`，**立刻把输出提升回 FP32**。既损失了乘权重前的精度，又让每层 `V2TransformerBlock` 和 `ActionSetAttention` 的 AdaLN、QK-Norm、SDPA、SwiGLU 全程反复插入隐藏的 FP32↔BF16 类型转换；若脱离 `autocast` 直接跑 BF16 还会触发 SDPA dtype 冲突。
- **具体修复方案**：
  ```python
  # tools/reshadow_omega/omega_core.py L323
  return (x_f * rms * self.weight.float()).to(x.dtype)
  ```
  同时在 `omega_core.py` 的 `906 / 909 / 1018 / 1024` 处将 `mixture`、`slot_probs` 显式 `.to(bel_h.dtype)` / `.to(full_emb.dtype)`，消除无 `autocast` 场景下的隐式转换。

#### 1.3 `[P0 阻断BUG]` `project_slot_capacity` 第 2–3 轮存在 `1e20` 级梯度爆炸
- **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L695-L714)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L997-L1022)
- **机理**：第 0 轮特意用 `safe_caps = torch.where(eff_caps > 0.0, eff_caps.clamp_min(1e-3), eff_caps)` 防止 `-1/cap` 梯度爆炸，但 V4 默认 `rounds=3`，第 1、2 轮中 `caps = (eff_caps - projected.sum(dim=1)).clamp_min(0.)` 无下界保护，且第 710/712 行除以 `.clamp_min(1e-20)`。当某暗手槽位高置信指向已在第 0 轮耗尽容量的卡时，残余概率质量仅 `1e-18`，反向雅可比直接飙升到 `1e18–1e20` 灌入 `bel_slot_feat` 与 `ast_enc`；第 1021–1022 行的 `xlogy` 也用了 `1e-20`（导数 `-46.05`）。
- **具体修复方案**：
  ```python
  # tools/reshadow_omega/omega_core.py L706-L713
  if step == 0:
      caps = safe_caps
  else:
      rem = (eff_caps - projected.sum(dim=1)).clamp_min(0.0)
      caps = torch.where(rem > 1e-6, rem.clamp_min(1e-3), torch.zeros_like(rem))
  proposed = probabilities
  if step > 0:
      weights = probabilities * (caps[:, None, :] > 1e-6)
      proposed = weights / weights.sum(dim=-1, keepdim=True).clamp_min(1e-6)
      proposed = proposed * (1.0 - projected.sum(dim=-1, keepdim=True)).clamp_min(0.0)
  scale = (caps / proposed.sum(dim=1).clamp_min(1e-6)).clamp(max=1.0)
  ```
  并将第 1021–1022 行的 `1e-20` 改为 `1e-7`。

#### 1.4 `[P1 高收益]` 特权 Critic 16-Token 截断在中后期静默丢弃 `foe.Board` 与 `own.Board`
- **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L790-L806)
- **机理**：`_critic_context` 将 Query 数硬截断为 `size = min(x.shape[1], 16)`。其中优先级 0（`[CLS]`、`[OPP_CTX]`、`[MY_DECK_CTX]` + 双方纹章）占 3–7 槽；优先级 1 中 `own.Hand`（最多 9）、`own.Board`（最多 5）、`foe.Board`（最多 5）同级且按序列顺序 `stable=True` 排列。中后期手牌多于 6 张时，**全部敌方场面与部分己方场面被直接裁掉**，特权 Critic 无法用场面随从去交叉注意对手暗手里的解牌/疾驰。
- **具体修复方案**：将 `size = min(x.shape[1], 16)` 放宽至 `32`（覆盖全部最多 27 个公开实体槽，32×13 Cross-Attention 开销几乎为零），或者给 `zones == 6 | zones == 7`（双方场面）分配高于 `own.Hand` 的优先级。因为特权 Critic 导出 `RNET` 时完全裁剪，**不影响任何 C# 推理契约**。

#### 1.5 `[P0 阻断BUG]` `wdl_deck_dropout=0.35` 误盲策略主干并扭曲 R-NaD Anchor KL
- **位置**：[train_omega.py](file:///e:/text/reshadow/tools/reshadow_omega/train_omega.py#L628-L641)、[train_omega.py](file:///e:/text/reshadow/tools/reshadow_omega/train_omega.py#L682-L699)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L945-L949)
- **机理**：`wdl_deck_dropout` 在 `self.blocks` 之前就直接清零 `x[:, 2, :]`（`[MY_DECK_CTX]`），导致 35% 主阶段样本连同**策略头、辅助头、特权 Critic** 一起失去己方牌库信息；更糟的是，Stage 5 中 `anchor_model` 以 `training_mode=False`（`wdl_deck_dropout=0`）运行，而主模型有 35% 行被清零牌库，导致 `KL(pi_model || pi_anchor)` 产生虚假基底漂移，提前触发 `--kl-lr-target` 学习率衰减。
- **具体修复方案**：
  - 将 `wdl_deck_dropout` 严格限定在构造 `wdl_state_sum` 时（[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1055)）：`deck_for_wdl = x[:, 2].masked_fill(drop_deck[:, None], 0.0)`，不污染主干和策略头；
  - `anchor_model` 改传干净的 `own_b`（而非加了 `deck_dropout` 的 `own_b_reg`），保持锚点分布平稳。

---

### 维度 2：在线 RL / 课程 / 蒸馏算法正确性（7.4 → 10.0）

#### 2.1 `[P0 阻断BUG]` 原子回滚必然导致下一轮 `checkpointSha256` 崩溃
- **位置**：[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L2054-L2056)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L2261-L2273)、[run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L474-L481)、[train_exploiter.py](file:///e:/text/reshadow/tools/reshadow_omega/train_exploiter.py#L216-L221)
- **机理**：触发 `atomic_rollback` 时，`train_policy_ppo.py` 恢复权重后新写 `policy_v2_raw.pt`，并将 `trainer_state.pt` 的 `checkpointSha256` 记为 `file_sha256(raw_pt)`；但 `run_v2_ppo_sprint.py`（以及 `train_exploiter.py`）回退 `cur_pt` 到上一轮旧文件，却保留了新保存的 `trainer_state.pt`。下一轮校验 `saved_tr["checkpointSha256"] != file_sha256(init_ckpt)`（新旧 ZIP 字节不同）**必然抛出 `ValueError` 中断整个训练冲刺**。
- **具体修复方案**：
  ```python
  # tools/reshadow_omega/train_policy_ppo.py L2268
  "checkpointSha256": file_sha256(init_ckpt) if (atomic_rollback["triggered"] and init_ckpt) else file_sha256(raw_pt),
  ```

#### 2.2 `[P0 阻断BUG]` 回滚后的 `kl_lr_scale` 减半被下一轮 `0.5 + 0.5 * s` 强制拉回，形成锯齿死循环
- **位置**：[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L2071)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L2227)
- **机理**：回滚时将 `kl_lr_scale` 减半（如 `0.5` 甚至 `0.05`），但下一轮加载 `trainer_state.pt` 时无条件执行 `initial_kl_lr_scale = 0.5 + 0.5 * saved`——直接把 `0.5` 拉回 `0.75`、`0.05` 拉回 `0.525`，`initial_kl_lr_scale` 永远无法低于 `0.5`，极易连续多轮反复 KL 超标→回滚→拉回→再超标。
- **具体修复方案**：在 `trainer_state.pt` 中增加 `"rolled_back": bool(atomic_rollback["triggered"])`；次轮加载时若 `rolled_back` 为真则直接沿用 `saved_scale`，否则改为温和恢复 `min(1.0, saved_scale * 1.15)`。

#### 2.3 `[P1 高收益]` SPO 目标下 `clamp(-10, 10)` 存在 `3e9` 级单样本二次项梯度爆炸
- **位置**：[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L1415-L1422)
- **机理**：PPO 在 `ratio > 1 + eps` 后梯度归零，但 V4 默认的 **SPO**（`surr1 - |A| (r - 1)^2 / (2 * eps)`）在超界后仍有二次项拉回梯度 `r(r - 1) / eps`。当 `step_log_ratio` 上限高达 `10.0`（`r ≈ 22026`）时，单个离群动作就能产生 `~3.2e9` 梯度，经全局 `clip_grad_norm_` 后把整个 minibatch 其余正常样本的梯度全部压成 0。
- **具体修复方案**：当 `policy_objective == "spo"` 时将 `step_log_ratio` 收紧为 `action_log_ratio.clamp(-4.0, 4.0)`（`r ∈ [0.018, 54.6]`，已远超信赖域且彻底杜绝梯度淹没）。

#### 2.4 `[P1 高收益]` OTRAJ009 结构化多步决策在 `ppo_loss` / `ent_loss` / `magnet_loss` 间权重口径不一致
- **位置**：[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L909-L914)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L1361-L1431)
- **机理**：`decision_policy_stats` 把 `entropy` 和 `kl` 除以总子步数 `k` 以保持「每决策 1× 权重」，但 `ppo_train_epoch` 中：`ppo_loss` 每个自由子步各记 `1×`（3 张换牌变成主阶段的 3×）；`ent_loss` 乘以 `joint_steps = n_free`（有强制子步时产生 `n_free / k` 畸变）；`magnet_loss` 没乘 `joint_steps`（保持 1×）；且全强制子步时 `joint_steps` 仍保留为 `1.0`。
- **具体修复方案**：统一为「每决策 1× 权重」契约——每个自由子步的 `action_weight` 除以 `n_free`，`ent_loss` 去掉 `joint_steps` 乘法，全强制决策时 `joint_steps[local] = 0.0`。

#### 2.5 `[P0 阻断BUG]` `distill_snapshot_pool.py` 未打乱 `single_idx` + `slot_capacity` 缺平滑致 `46.05` 零梯度尖峰 + 全局裁剪压垮 AdamW
- **位置**：[distill_snapshot_pool.py](file:///e:/text/reshadow/tools/reshadow_omega/distill_snapshot_pool.py#L168-L179)、[distill_snapshot_pool.py](file:///e:/text/reshadow/tools/reshadow_omega/distill_snapshot_pool.py#L203)、[distill_snapshot_pool.py](file:///e:/text/reshadow/tools/reshadow_omega/distill_snapshot_pool.py#L353-L363)、[distill_snapshot_pool.py](file:///e:/text/reshadow/tools/reshadow_omega/distill_snapshot_pool.py#L401-L409)
- **机理**：
  1. `single_idx` 按原始轨迹顺序直接切块（`[0:64], [64:128]...`），后续仅打乱块顺序，导致**每个 batch 都是 1–3 局的连续 64 个回合**，梯度高度自相关；
  2. `slot_capacity=True` 时 `slot_logp` 来自 `clamp_min(1e-20).log()`，缺 `1e-3` 候选均匀平滑，遇零概率候选直接爆出 `46.05 * target` 的零梯度尖峰；
  3. 混合教师缺头（`priv` 或 `slots` 为 `None`）时未按有效教师权重重新归一化，导致 `target_priv` 和 `< 1`、`unknown_target` 虚高；
  4. `clip_grad_norm_(student.parameters(), 1.0)` 将 Muon 与 AdamW 合并裁剪，大范数 Muon 矩阵梯度直接把 AdamW 输出头与嵌入梯度压死。
- **具体修复方案**：切块前先 `torch.randperm` 打乱 `single_idx` 与 `special_decisions`；对 `slot_capacity=True` 复用 `1e-3` 候选平滑；按头累计 `w_sum` 归一化教师集成；像 `train_omega.py` 一样分开裁剪 `opt.muon (10.0)` 与 `opt.adam (2.0)`，并将短程蒸馏 EMA decay 封顶为 `min(0.995, 1.0 - 4.0 / max(20, scheduled_updates))`。

#### 2.6 `[P1 高收益]` `train_exploiter.py` 回滚配置为死代码 + 56 局小样本用高方差 `terminal` 价值目标
- **位置**：[train_exploiter.py](file:///e:/text/reshadow/tools/reshadow_omega/train_exploiter.py#L40-L72)、[train_exploiter.py](file:///e:/text/reshadow/tools/reshadow_omega/train_exploiter.py#L216-L252)
- **机理**：Manifest 未设置 `rollbackMaxValKl`，白白切走 12.5%（8/64 局）做验证却永远无法触发回滚；仅剩 56 局训练样本却默认使用纯蒙特卡洛 `terminal` 价值目标；最终注册进 PFSP 的也是噪声更大的 `rawRnet` 而非 `emaRnet`；默认 `exploiter_id = f"exploiter_{args.seed}"` 跨次运行会互相覆盖。
- **具体修复方案**：在 Manifest 中显式设置 `rollbackMaxValKl: 0.15`（或不需要回滚时置 `validationFraction: 0.0` 立刻白赚 +14% 样本）；默认 `valueTargetMode` 改为 `"ema_td"`；最终评估与注册使用 `emaRnet`；新增 `--exploiter-id` 避免覆盖。

---

### 维度 3：搜索、信念决定化与联赛样本质量（7.3 → 10.0）

#### 3.1 `[P0 阻断BUG]` 敌方节点 `CanonicalActionKey` 跨决定化世界碰撞，直接污染信息集树 Q 值与先验
- **位置**：[OmegaActionAudit.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaActionAudit.cs#L100-L111)、[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L535-L564)、[BattleState.Clone.cs](file:///e:/text/reshadow/game/src/KernelV3/Battle/BattleState.Clone.cs#L149-L162)
- **机理**：`CloneDeterminized` / `CloneExplicitHiddenWorld` 是在原 `RuntimeEntity` 上**原地重绑**暗手卡，因此不同决定化世界里同一暗手槽位的 `EntityId` 完全相同，只有 `Def.CardId` 不同。而 `CanonicalActionKey` 只拼了 `"{Kind}:{subjId}:{targId}:c{cost}"`（**不含 `CardId`**）。在共享的敌方 `HistoryNode` 上，只要两个不同决定化世界抽到同费用的不同暗牌，`NeedsActionPriors` 就会误判已有先验，`SelectPuctAction` 会把两张完全不同卡牌的 Q 值、访问次数、策略先验硬合并到同一条边！
- **具体修复方案**：在 `CanonicalActionKey` 中加入 `act.Subject?.Def?.CardId ?? -1`（以及融合素材的 `CardId`），如 `"{(int)act.Kind}:{subjId}#{subjCardId}:{targId}:c{cost}"`。改动仅 3 行，彻底根治信息集树跨世界碰撞。

#### 3.2 `[P0 阻断BUG]` `LastSearchWdl` 平均了全部被淘汰的 Sequential Halving 动作，毒化 `OmegaSearchReanalysis` 价值标签
- **位置**：[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L744-L755)、[OmegaSearchReanalysis.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaSearchReanalysis.cs#L59-L63)
- **机理**：`LastSearchWdl` 直接用 `sum(rootWdlSums) / rootNode.TotalVisits` 计算所有探索过动作的无权均值。在 Gumbel Sequential Halving 中，第 0 轮探索的大量劣质/送死动作（如 7 个必败动作 vs 1 个必胜斩杀）占了超过一半访问量，会把一个 95% 胜率的斩杀残局 `SearchWdl` 硬拉低到 ~0.45，直接污染 `OTRAJ008` 重分析软标签。
- **具体修复方案**：改为按改进策略分布 `baseProbs` 加权期望 `sum_a baseProbs[a] * WDL(a)`（未访问动作退回根估值 `rootEval.Wdl`），或直接取最终胜出动作 `gumbelWinner` 的均值 WDL。

#### 3.3 `[P0 阻断BUG]` `OverrideDeckPosterior` 在 CUDA 推理路径上被静默丢弃
- **位置**：[OmegaInference.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaInference.cs#L566-L569)、[OmegaInference.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaInference.cs#L1963-L1996)、[OmegaInference.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaInference.cs#L2231-L2316)
- **机理**：`GumbelSearchPilot` 通过 `obs with { OverrideDeckPosterior = bayesPost }` 注入贝叶斯花名册后验。`NativeSimdInferencer` 正确消费了它，但 `CudaTcpBatchClient.PackBatchPayload` 与 `ManagedCudaInferencer` 完全没检查该字段，导致 CUDA 模式下花名册信念覆盖静默失效且与 SIMD 数值分叉。
- **具体修复方案**（开训前最小改动）：在 `ManagedCudaInferencer.EvaluateAsync` / `EvaluateBatchAsync` 中检测 `obs.OverrideDeckPosterior != null`，命中时自动路由至 `_simdFast`（若 `_requireCuda` 且不允许回退则显式抛异常），无需大改 OMG5/OMSH 二进制协议。

#### 3.4 `[P1 高收益]` `OmegaCloseStatePool` 双重加权导致残局采样坍缩为 `[p(1-p)]^6 / (1 + freq)`
- **位置**：[OmegaCloseStatePool.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaCloseStatePool.cs#L100-L170)
- **机理**：`Store()` 用 `w = [p(1-p)]^3 / sqrt(1 + freq)` 做 A-Res 加权蓄水池准入，入池概率已正比于 `w`；`TrySampleResumedRunner()` 抽样时又按 `w` 加权一次，导致满池后有效采样概率变成 `w^2 = [p(1-p)]^6 / (1 + freq)`（`p=0.50` 与 `p=0.20` 权重差被拉大 14.6 倍），同时早期 `freq=0` 进来的热门卡组被永久锁死在池中。
- **具体修复方案**：`Store()` 改为均匀蓄水池（或 FIFO 环形覆盖），只在 `TrySampleResumedRunner()` 中用实时 `_deckFreq` 应用**一次** `[p(1-p)]^3 / sqrt(1 + freq)` 加权。

#### 3.5 `[P0 阻断BUG]` `PfspLeague.record_match_panel` 仅凭 1 局新对局即抹除 Exploiter 64 局先验战绩
- **位置**：[pfsp_league.py](file:///e:/text/reshadow/tools/reshadow_omega/pfsp_league.py#L94-L122)、[run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L300-L303)
- **机理**：Exploiter 注册时调用 `record_result` 写入 `op.games=64, op.score_sum=...`，但 `op.strata` 为空。下一轮只要新采到哪怕 1 局对阵该 Exploiter 的比赛，`record_match_panel` 就会用 `strata` 汇总**无条件覆盖** `profile.games` 和 `profile.score_sum`。若主模型恰好赢下这 1 局，该 Exploiter 的难度估计瞬间从 `0.70` 跌到 `0.33`，PFSP 平方采样权重暴跌 4 倍以上。
- **具体修复方案**：在 `register` / `record_result` 时将初始评估战绩写入 `op.strata["__prior__"]`（或在 `LeagueOpponent` 保留 `prior_games`/`prior_score`，当 `strata` 有效局数 `< 16` 时与先验贝叶斯融合）。

#### 3.6 `[P1 高收益]` `CreateParticleSampler` 存在 async 线程死锁隐患与 35 卡对数比求和导致的 ESS 坍缩
- **位置**：[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L1058-L1115)
- **机理**：在 `async` 路径内同步阻塞调用 `_particles.Update(...)`（内部 `.GetAwaiter().GetResult()`），在等待 CUDA 时有线程池饿死风险；此外将 25–35 张暗牌的 `logRatio` 直接求和，微小边际误差被放大 35 倍，32 粒子有效样本量（ESS）直接坍缩为 ~1。
- **具体修复方案**：改为 `await _particles.UpdateAsync(...)`，并对边际重加权求和除以 `Math.Max(1, hiddenCards[i].Length)`（或乘以温度系数 `β ≈ 0.1`）防止粒子退化。

---

### 维度 4：训练与采样吞吐效率（6.9 → 10.0）

#### 4.1 `[P1 极高ROI]` `verify_ppo_ratio_unity` 对换牌/抉择执行 `batch_size=1` 循环，每轮饿死 GPU 两次
- **位置**：[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L950-L957)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L1042-L1103)
- **机理**：每轮 256 局含 1,000–3,000 个换牌/结算抉择步，全部进入 `special_rows`，而 `verify_ppo_ratio_unity` 用 `for r in special_rows:` 逐条以 `batch_size=1` 调起 `encode_state` + `compute_privileged_wdl` + `score_actions` 并同步 `.cpu()`，且每轮运行两次（训前门禁 + 训后验证），把本该 `<1s` 的计算拖成数十秒。
- **具体修复方案**：按 `batch_size` 分块批跑 `encode_state` 与 `compute_privileged_wdl`，复用 `ppo_train_epoch`（L1337–1350）已有的填充批 `score_actions` 逻辑；仅当 `wide_simd_replay=True` 且 `len(group_rows) > 1` 时路由到 CPU `wide_model`。

#### 4.2 `[P1 极高ROI]` `CudaTcpBatchClient` 合批旁路与 `GatherBatchesAsync` 100% CPU LINQ 空转
- **位置**：[OmegaInference.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaInference.cs#L1722-L1812)
- **机理**：
  1. `SubmitBatchAsync` 绕过 `_channel` / `GatherBatchesAsync` 直接塞进 `_batches`，导致 32–64 并发搜索/重分析 worker 提交的 2–8 条小批（`leafBatchSize=8` 按 `Full/Value` 拆分后更小）无法跨 worker 拼成 128 满批，GPU 反复吃满固定图开销却只算几条样本；且多宽度分桶被串行 `await`。
  2. `GatherBatchesAsync` 等待 250–2000µs 窗口期时，每轮 `Thread.Yield()` 空转都执行 `buckets.Values.Any(...)` 和 `buckets.Keys.Where(...).ToArray()`，吃满一个 CPU 核心并疯狂制造 Gen0 GC 垃圾。
- **具体修复方案**：
  - `observations.Length < _maxBatch` 时走 `_channel` 参与跨 worker 合批，多宽度桶用 `Task.WhenAll` 并发；
  - `GatherBatchesAsync` 维护标量 `long earliestDeadline` 与可复用 `List<Route> expired`，彻底消除循环内 LINQ 与数组分配，用短 `SpinWait` 替代无界空转。

#### 4.3 `[P1 极高ROI]` `serve_cuda_daemon` CPU 端扩宽导致 PCIe H2D 膨胀 4×–8× + SHM 二次拷贝
- **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1856-L1861)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L2054-L2107)
- **机理**：线协议已紧致压缩为 `int16`/`uint8`，但 Python 端先在 CPU 上用 `np.copyto` 扩宽成 `int64`/`float32` 再做 H2D DMA，白白放大 PCIe 带宽 4×–8×；SHM 回写时又多做一次 `host_output.numpy().copy(order="C")`。
- **具体修复方案**：直接将紧致 `int16`/`uint8` DMA 到 GPU，把 `.long()` / `.to(amp_dtype)` 放进 CUDA Graph 内在 HBM 上完成；单 chunk SHM 请求直接将 `host_output.numpy()` 写入 `shared[4:4+nbytes]` 省去中间拷贝。

#### 4.4 `[P1 高收益]` `belief_slot_loss` 每步触发 `.nonzero()` CUDA-CPU 硬同步 + 65 MB 冗余 Scatter
- **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L661-L675)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1011-L1015)
- **机理**：`valid.nonzero(as_tuple=True)` 具数据依赖形状，每步训练都会强制阻塞 GPU-CPU 同步；`encode_state` 还分配了 `[B, 64, C]`（~65 MB）只为把 ≤9 个暗手槽位 scatter 进去再 gather 出来。
- **具体修复方案**：将 `belief_slot_loss` 改为 100% 无分支 `gather` + `valid.float()` 掩码求平均（零同步），并把 `SymbolicAstEncoder` 的 `all_padded.any()` 预计算缓存到 `__init__`。

#### 4.5 `[P1 高收益]` 课程训练多页混批致 4×–9× 算力浪费 + `--prefetch-training` 实际未异步
- **位置**：[train_omega.py](file:///e:/text/reshadow/tools/reshadow_omega/train_omega.py#L526-L599)、[training_columns.py](file:///e:/text/reshadow/tools/reshadow_omega/training_columns.py#L339-L398)
- **机理**：
  1. `batch_size=256` 随机混入哪怕 1% 的多页（>64 动作）决策，就会让 92% 的 batch 被迫 pad 到 128–192 动作（`ActionSetAttention` O(A²) 计算暴涨 4×–9×），同时绕过 `--preload-training` / `--prefetch-training` 退回慢速 CPU 随机读；
  2. `DoubleBufferedBatches` 仅在 `columns is not None` 时才建线程池，而 `train_omega.py:541` 传的 `columns=None`，导致 17 路 mmap 读取 + 类型转换全部阻塞在主线程；
  3. `train_omega.py:749` 每步做 `bool(torch.stack(...).isfinite().all())` 硬同步，且 `--checkpoint-every` 默认 100 步过于频繁。
- **具体修复方案**：按 `width == 1` 与 `width > 1` 分桶建批（99% 单页批稳吃全速路径）；无条件启用 1-worker 预取线程；BF16 下改为每 16–32 步检查有限性，默认 `--checkpoint-every` 提高到 `1000`。

#### 4.6 `[P1 高收益]` `OmegaHistoryPilot` 波次循环内串行 `await` + Sprint 冗余开销
- **位置**：[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L483-L542)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L1734)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L2263-L2264)、[training_columns.py](file:///e:/text/reshadow/tools/reshadow_omega/training_columns.py#L525-L552)
- **机理与精简修复**：
  1. `OmegaHistoryPilot` 波次内遇到 `PendingChoice`（L483/503）或敌方新动作先验（L542）会逐条串行 `await`，打断整波合批——改为按波次收集后批量推理（复用已有的 `SettleChoicesBatchAsync` 思路）；
  2. `compute_ema_td_lambda_wdl`（`train_policy_ppo.py:1734`）误用 `training_mode=True`，改成 `training_mode=False, output_mode=2` 省去全套信念/辅助头计算；
  3. `run_v2_ppo_sprint.py` 每轮给 PPO 传 `"exportEmaRnet": False`，跳过从未使用的 `ema.rnet` 导出与哈希；
  4. `online_columnar_view` 在全单页（`len(heads) == len(keys)`）时直接零拷贝返回，避免 3× 峰值内存复制。

---

### 维度 5：特征编码与跨语言契约一致性（8.5 → 10.0）

#### 5.1 `[P0 阻断BUG]` CUDA 冲刺漏设 `wideSimdReplay=True`，撞击 `ratioTol=1e-4` 门禁
- **位置**：[run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L429-L430)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L1045-L1050)
- **机理**：`--actor-backend cuda` 下 C# 采集器将 >64 动作决策路由至 CPU SIMD，但 Sprint 传入的 Manifest 设了严格的 `ratioTol=1e-4` 却未设 `wideSimdReplay=True`，导致 Python 在 CUDA 上重放 SIMD 采样的宽动作，一旦数值漂移超 `1e-4` 即误报中断训练。
- **具体修复方案**：在 [run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L430) 的 Manifest 中增加 `"wideSimdReplay": args.actor_backend == "cuda"`（1 行修复）。

#### 5.2 `[P1 轻量修复]` 3 处编码/哈希/信念小 BUG（均 1–3 行代码）
1. **冻结随从误计入敌方场攻威胁**（[OmegaEncoder.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaEncoder.cs#L310)、[OmegaEncoder.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaEncoder.cs#L821)）：`foeBoardAtk` 漏检 `!has(e, ids.CannotAttackNextTurnKeyword)`，补上即可。
2. **`ComputePublicStateHash` 泄露未公开 `foe.ExArea`**（[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L1395-L1396)）：加 `if (ex.IsRevealed)` 守卫。
3. **`OpponentRosterBelief` 漏算回手已知牌 `BouncedKnown`**（[OpponentRosterBelief.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OpponentRosterBelief.cs#L141)）：改为 `slots[i].Origin != HandSlotOrigin.GeneratedOrTutor` 与 `OmegaEncoder.cs:1606` 对齐。

---

### 维度 6：开训前就绪度与工程精简度（7.7 → 10.0）

- **后台 Exploiter 争抢同卡**（[run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L547-L561)）：启用 `--exploiter-every` 时异步 `Popen` 会与主训练争抢同一张 GPU 和 96 并发 worker，极易 OOM/颠簸。改为轮间同步执行，或后台仅限低并发 CPU SIMD。
- **反事实评估 `cf_val` 错用训练态 `model` 且每批重算 AST**（[train_omega.py](file:///e:/text/reshadow/tools/reshadow_omega/train_omega.py#L785-L793)）：改为传入 `eval_target` 与预计算 `val_tables` 并包 `autocast`。
- **单卡/轻量热身细节**（[train_omega.py](file:///e:/text/reshadow/tools/reshadow_omega/train_omega.py#L353-L357)）：`ModelEma` 补 `warmup_steps=min(200, total_steps // 4)`，非 Muon `AdamW` 补 `fused=True` 并免除 `id_residual`/1D 权重衰减。

---

## 三、开训前取舍路线图（严防项目臃肿）

为避免无限期推迟开训，所有改进严格按**投入产出比**切分为三档：

### Tier 0：开训前必改清单（预计 0.5 天，纯手术刀修复，几乎零代码膨胀）
| # | 目标文件 | 核心动作 | 收益 |
|---|---|---|---|
| 1 | `omega_optim.py:135,153` | 将 `q_cond` 移出 Muon，归入 `adam_nodecay` | 防止首步摧毁牌库注意力零初始化 |
| 2 | `omega_core.py:323` | `RMSNorm` 改为 `(x_f * rms * self.weight.float()).to(x.dtype)` | 消除每层 BF16→FP32 隐式升格 |
| 3 | `omega_core.py:706-713,1021` | `project_slot_capacity` 第 2–3 轮加 `1e-3`/`1e-6` 下界保护 | 根除 `1e20` 信念梯度爆炸 |
| 4 | `train_policy_ppo.py:2071,2268` | 修复回滚 `checkpointSha256` 崩溃 + `rolled_back` 保留 `kl_lr_scale` | 避免长程 Sprint 回滚即崩与锯齿死循环 |
| 5 | `run_v2_ppo_sprint.py:430` | 增加 `"wideSimdReplay": args.actor_backend == "cuda"` | 消除 CUDA 宽动作 `ratioTol` 误报中断 |
| 6 | `OmegaActionAudit.cs:100-111` | `CanonicalActionKey` 加入 `CardId` | 根除敌方信息集树跨世界边碰撞 |
| 7 | `OmegaHistoryPilot.cs:744-755` | `LastSearchWdl` 改按 `baseProbs` 加权（或胜出动作均值） | 消除 `OmegaSearchReanalysis` 价值标签毒化 |
| 8 | `OmegaInference.cs:2231+` | CUDA 遇 `OverrideDeckPosterior != null` 自动回退 `_simdFast` | 消除 CUDA/SIMD 花名册信念静默分叉 |
| 9 | `pfsp_league.py:94-122` | `record_match_panel` 保留 Exploiter 注册先验 | 防止 1 局新赛抹除 64 局 Exploiter 战绩 |
| 10 | `train_omega.py:639,685` + `distill_snapshot_pool.py:173,203,353` | `wdl_deck_dropout` 仅限 WDL 头；蒸馏打乱 `single_idx` + `slot_capacity` 平滑 + 分开裁剪 Muon/AdamW | 根除策略主干盲化、锚点 KL 漂移与蒸馏梯度相关性/尖峰 |

### Tier 1：高 ROI 吞吐与效果倍增项（预计 1–1.5 天，建议紧接 Tier 0 合入，整体提速 2×–4×）
1. **`train_policy_ppo.py` 批处理 `verify_ppo_ratio_unity` 特殊步** + `compute_ema_td_lambda_wdl` 改 `output_mode=2` + Sprint 关闭无用 `ema.rnet` 导出；
2. **`OmegaInference.cs` 修复 `SubmitBatchAsync` 跨 worker 合批 + 消除 `GatherBatchesAsync` LINQ 空转**；
3. **`omega_core.py` `belief_slot_loss` 去 `.nonzero()` 同步** + 特权 Critic `size` 扩至 `32` + `serve_cuda_daemon` 紧致类型直传 GPU；
4. **`OmegaCloseStatePool.cs` 去掉 `Store()` 二次加权**（修复 `[p(1-p)]^6` 坍缩）；
5. **`train_policy_ppo.py` SPO 收紧 `clamp(-4, 4)`** + 统一 OTRAJ009 子步 1× 权重；
6. **`train_omega.py` + `training_columns.py` 多页分桶 + 真正启用异步预取线程**；
7. **`OmegaEncoder.cs` / `OmegaHistoryPilot.cs` / `OpponentRosterBelief.cs`** 3 处 1–3 行小修（冻结场攻、`ExArea` 迷雾、`BouncedKnown`）与粒子重加权温度化。

### Tier 2：明确延后 / 开训前不做（防臃肿红线）
以下事项**不要在开训前动手**，待第一轮真实大模型跑出有效曲线后再按瓶颈决策：
- **不改 `RNET` 二进制格式**（例如把 `x[:, 1]` 并入 `wdl_state_sum`、或扩展 OMG5/OMSH 协议传 `OverrideDeckPosterior`）：会牵动 C# 推理器与历史权重兼容，性价比远低于立刻开训。
- **不做跨轮常驻 Python 训练/推理大重构**：虽然能省掉每轮冷启动几十秒，但改动跨进程生命周期管理复杂度高，且单轮 256+ 局下占比可控，开训后再优化。
- **不加任何模型档案、实验历史库、额外统计报表或校验脚本**：当前契约测试已足够，把全部算力与时间留给真正的训练步数。

---

## 四、开训前最小验证闭环（不增新框架）

完成 Tier 0（及可选 Tier 1）后，仅用仓库**现有命令**跑通一次最小烟雾验证即可直接启动正式训练：
1. `dotnet build tools/decksearch/DeckSearch.csproj -c Release`
2. `dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --omega-contract-test`
3. `python -m unittest discover -s tools/reshadow_omega`
4. 跑一次 2 轮小规模 `run_v2_ppo_sprint.py --iters 2 --games-per-iter 32 --actor-backend cuda`（故意触发一次极小 `rollbackMaxValKl` 验证回滚次轮不崩后恢复正常参数），确认 GPU 吞吐与 `ratioErr` 正常后即刻进入长程训练。
