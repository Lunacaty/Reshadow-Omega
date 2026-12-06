# Reshadow-Omega 开训前独立多维度代码审阅与满分优化方案

> **审阅定位**：本报告为**正式大规模开训前的独立代码审阅**（未参考任何历史审阅文档，直接基于当前 `tools/reshadow_omega/` 与 `tools/decksearch/Omega/` 源码逐行审计）。
> **审阅取舍原则**：严格聚焦**训练效果上限、训练/采集吞吐率、以及会静默拖累或毒化训练的 BUG**；刻意排除训练成功后才需要的历史档案、重型校验、模型库治理与可观测性装饰，避免项目臃肿导致无限期推迟开训。

---

## 一、多维度综合评分总览

| 评估维度 | 当前评分 | 权重 | 满分差距核心归因 |
|---|---:|---:|---|
| **1. 神经网络架构与表征能力** | **8.2 / 10** | 15% | 槽位容量投影存在梯度死区与容量违规；特权 Critic 丢失对手暗手动态费用/增幅特征；AST 元数据根节点经编码后被直接丢弃 |
| **2. RL 算法逻辑与数值稳定性** | **7.4 / 10** | 20% | BF16 下三条训练路径均存在 NaN/Inf 静默毒化权重漏洞；过时 `ema_kl_val` 双重触发 KL-LR 刹车；SPO `ratio_clamp=0.8` 阉割回拉梯度并致盲 KL 监控；多页宽动作末页单动作被静默丢弃 |
| **3. 优化器与训练动力学** | **7.9 / 10** | 10% | `HybridMuonAdamW` 对全部 Embedding、零初始化注意力偏置与未激活职业原型误施 Weight Decay；Newton-Schulz 归一化前过早降精至 BF16；`train_omega.py` 启用 Muon 缺少 Warmup |
| **4. C# 特征编码与战争迷雾契约** | **8.3 / 10** | 10% | `OpponentRosterBelief` 存在暗手 `IsOriginFromDeck` 战争迷雾泄露与缺 `ReplacedDeckEpoch` 守卫；明牌对手手牌动态数值全零；己方 `CannotAttackNextTurn` 与进化多攻特征缺失 |
| **5. 搜索、信念过滤与自博弈数据质量** | **7.5 / 10** | 15% | 敌方树节点哈希漏掉召唤失调（`EnteredTurn`）导致状态碰撞；Gumbel 粒子似然使用未剪枝动作集；换牌搜索未模拟 T1 抽牌；连续并发下 `OmegaCloseStatePool` 破坏 CRN 配对 |
| **6. 推理吞吐、搜索并发与 IPC 架构** | **7.3 / 10** | 15% | `GatherBatchesAsync` 的 `SpinWait.SpinOnce()` 在 Windows 下触发 15.6ms `Thread.Sleep(1)` 尖刺；`SubmitBatchAsync` 拆散调用方批次；CUDA Graph 未共享显存池；历史树内部命中重复编码与批大小 1 同步阻塞 |
| **7. 训练管线吞吐、数据流与算力调度** | **7.4 / 10** | 15% | 关闭回滚时默认白扔 12.5% 在线轨迹；晋升门禁在 CPU 上空转 GPU 且按噪声点估计误回滚 4 轮；`special_rows` 每批产生 60+ 次零碎同步 H2D；`SearchAdvice` 每批 `pin_memory()` 触发 WDDM 卡顿 |
| **加权总分** | **76.5 / 100** | **100%** | **架构底座非常扎实（神经符号 AST + 动态 K 策略头 + 双向 PUCT + OMSH CUDA Graph 均为一流水准），但开训前存在若干高隐蔽性 P0 数值/算法 BUG 与低成本高回报的吞吐瓶颈** |

---

## 二、各维度深度诊断与满分具体方案

### 维度 1：神经网络架构与表征能力（8.2 → 10.0）

#### 问题 1.1 `[P1]` `project_slot_capacity` 的 `clamp_min(1e-3)` 导致容量违规与梯度死区
- **代码位置**：`tools/reshadow_omega/omega_core.py:708, 715`（C# 镜像：`OmegaInference.cs:1217-1219`）
- **问题机制**：
  ```python
  safe_caps = torch.where(eff_caps > 0.0, eff_caps.clamp_min(1e-3), eff_caps)
  ...
  caps = torch.where(rem > 1e-6, rem.clamp_min(1e-3), torch.zeros_like(rem))
  ```
  对大量低概率合法构筑卡（`deck_posterior ∈ (0, 1e-3)`，例如 `sigmoid(-8) * 3 ≈ 1e-3`），强行将 `caps` 向上截断到 `1e-3` 会产生两个副作用：
  1. 将极低概率卡的槽位容量上限人为放大 10–100 倍，破坏 $\sum_h P(c \mid h) \le \text{deck\_posterior}[c]$ 的守恒约束；
  2. 在 `eff_caps < 1e-3` 区间上 `d(slot_probs)/d(deck_posterior) == 0`，切断了槽位监督回传给牌库后验的梯度。
- **满分修复方案**：移除对 `caps` 的抬高截断，改为在除法分母加平滑阻尼并直接保留真实 `eff_caps` / `rem`（C# 同步一行修改）：
  ```python
  caps = eff_caps if step == 0 else (eff_caps - projected.sum(dim=1)).clamp_min(0.0)
  scale = (caps / (proposed.sum(dim=1) + 1e-4)).clamp(max=1.0)
  ```

#### 问题 1.2 `[P1]` `OpponentBeliefNet` V4 牌库先验双重计权、槽位查询瓶颈与 `[B, 64, C]` 显存浪费
- **代码位置**：`tools/reshadow_omega/omega_core.py:671-677, 914-921, 1005-1033`
- **问题机制**：
  1. **先验双重计权**：`deck_posterior` 先以 `+ log(deck_posterior + 1e-4)` 乘性进入 `softmax`（L1007-1008），又作为 `capacities` 传入 `project_slot_capacity`（L1013），过度锐化高频卡槽位信念。
  2. **查询空间耦合**：L1005 `slot_q = F.silu(self.bel_slot_feat(slot_f4)) + bel_h.unsqueeze(1)` 将给 `bel_deck` / 原型门控共用的 `bel_h` 直接加进 `ast_only_emb` 内积空间，且最多 9 个暗手槽位间无交互。
  3. **训练期大张量往返**：L1016-1031 将 `[B, 9, C]` 经过 `.log()` 后 scatter 到稠密 `[B, 64, C]`（`B=256, C=1000` 时每批 ~64MB），随后 `belief_slot_loss`（L673）立刻再 `.exp()` 还原。
  4. **8× 无效原型 GEMM**：L914-921 `full_mix`（`[B, 32]`）中 28 列恒为 0，却执行完整 `[B, 32] @ [32, C]` 矩阵乘。
- **满分修复方案**：
  - 在 `slot_q` 后增加独立线性投影 `bel_slot_out`（并在开训后视信念指标决定是否对 ≤9 槽加 1 层轻量 Cross-Slot Self-Attention）；
  - `forward` 在训练期直接返回紧致 `(slot_probs[B, H, C], compact_slot_idx)`，在 `belief_slot_loss` 中直接按槽索引计算 NLL，彻底省掉 `[B, 64, C]` 的 scatter 与 `log/exp` 往返；
  - 将 `bel_prototypes.weight` 按 `[num_cards, 8, 4]` 索引当前 `opp_clan_idx` 后做 `einsum`，原型层算力与显存带宽立减 **8×**。

#### 问题 1.3 `[P1]` 特权 Critic 丢失暗手动态状态、盲池化 Query 且牌库均值池化稀释关键牌
- **代码位置**：`tools/reshadow_omega/omega_core.py:753-792`
- **问题机制**：
  1. **缺失动态手牌特征（L762）**：对手真实暗手仅用静态 `full_emb[h_ids]` 表示，完全丢弃了该暗手槽位的动态状态（如增幅次数、费用减免、手牌 Buff、在手回合数）。影之诗中 0 费增幅超越/疾走与 18 费原版胜率天壤之别，这直接增大了特权 Critic 的估值方差（进而拖累 GAE 质量）。
  2. **先池化后交互的逻辑倒置（L774-777）**：`scores = self.priv_query_pool(q)` 仅基于公开 Query `q` 计算注意力权重，在**未看到** `attn_ctx`（公开实体与对手真实暗手的匹配结果）前就定死了权重，导致 Critic 无法因为“对手暗手恰好有解牌/斩杀组件”而抬高对应场面/主战者 Query 的权重。
  3. **牌库无权均值池化（L755）**：`deck_only_bag @ full_emb / deck_cnt` 稀释了关键终端/检索牌；且 L753 `hand_cnt` 为 `float32`，在 L785 `torch.cat` 时把整个 `priv_in` 隐式升精为 `float32`。
- **满分修复方案**：
  - 将 `priv_query_pool` 的输入从 `q` 改为 `attn_ctx`（或 `cat([q, attn_ctx])`），几乎零额外参数即可让池化权重感知暗手威胁匹配；
  - 在 `CriticContext` 中透传对手暗手槽位的公开/真实动态特征（至少包含已有的 `entity_feats` 槽位特征 `24..39`，或在 OTRAJ009 已有字段基础上附加实时费用），经轻量线性层叠加到 `h_toks`；
  - 将 `hand_cnt` / `deck_cnt` 转成 `pub_sum.dtype` 避免不必要的 `bf16 → fp32` 隐式提升。

#### 问题 1.4 `[P1]` `SymbolicAstEncoder` 丢弃元数据根节点、白板卡偏置泄露与全库 3D Mask 瓶颈
- **代码位置**：`tools/reshadow_omega/omega_core.py:227-295`
- **问题机制**：
  1. L264-270 当 `use_meta_root=True`（V4 默认开启）时，将 `semantic` 作为 Token 0 送入 2 层 `ast_transformer`，输出后直接 `[:, 1:]` 切片丢弃，从未进入 4-Query 池化或残差回流；
  2. L282-289 对无 AST 节点的白板/衍生卡，`pooled_q` 全零但 `ast_pool_proj(0)` 会加上非零常数 `ast_pool_proj.bias`；
  3. 每步训练都在全卡池 `C` 上用稠密 3D float mask `[C * nhead, T+1, T+1]` 跑 `nn.TransformerEncoder`（无法走 FlashAttention），且每次调用都重算 `distance` 矩阵。
- **满分修复方案**：
  - 将 `distance` 注册为 `non-persistent buffer`；
  - 对无有效 AST 节点的卡牌用 `has_ast = ~self.ast_pad.all(dim=1)` 将 `rules` 清零；
  - 将经过 2 层树注意力精炼后的元数据根节点 `meta_out = x[:, 0]` 以残差形式融入 `semantic`（或保留在 `ast_pool_queries` 的 K/V 中），让费用/身材与规则文本在最终卡牌表征中真正双向融合。

#### 问题 1.5 `[P1]` 实体关系偏置将“不可被效果破坏”混同于“战斗伤害免疫”
- **代码位置**：`tools/reshadow_omega/omega_core.py:831-835`（C# 镜像：`OmegaInference.cs:1244, 1261`）
- **问题机制**：`cannot_destroy`（特征 46）被直接 OR 进 `target_protected` / `source_protected`，导致模型以为具有“不可被效果破坏”的随从对 `damage >= hp` 的战斗交战伤害也免疫。在影之诗规则中，不可破坏仅免疫必杀（`bane`）与破坏类效果，不免疫战斗伤害。
- **满分修复方案**：将 `cannot_destroy` 从 `damage >= hp` 的保护掩码中拆出，仅在判定 `bane` 击杀时生效（Python 与 `OmegaInference.cs` 同步 2 行修改）。

---

### 维度 2：RL 算法逻辑与数值稳定性（7.4 → 10.0）

#### 问题 2.1 `[P0]` BF16 下三条训练路径均存在 NaN/Inf 静默毒化权重与 EMA 的致命漏洞
- **代码位置**：
  - `tools/reshadow_omega/train_policy_ppo.py:1642-1677`（75% 批次无检查）
  - `tools/reshadow_omega/train_omega.py:742-753`（93.75% 批次无检查）
  - `tools/reshadow_omega/distill_snapshot_pool.py:213-216`（100% 批次检查为死代码）
- **问题机制**：
  - 在 RTX 40 系列等 BF16 GPU 上，`use_amp=True` 且 `use_scaler/scaled=False`，`clip_grad_norm_` 传入 `error_if_nonfinite=False`。一旦某步出现 `Inf` 梯度，`clip_coef = max_norm / Inf = 0.0`，`0.0 * Inf` 会瞬间把梯度变成 `NaN`。
  - `train_policy_ppo.py` 仅在 `batches % 4 == 0` 时检查 `isfinite`，其余 75% 批次无条件 `updated = True`；`train_omega.py` 仅每 16 步检查一次；`distill_snapshot_pool.py:215` 的 `(not use_cuda) or (not scaled) or ...` 在 BF16 下因 `not scaled == True` 直接短路。
  - 结果：`NaN` 梯度直接写入模型参数、Adam 一二阶矩、Muon 动量缓存与 `ema.shadow`，整轮训练不可逆崩毁。
- **满分修复方案**：三条路径统一在**每一步**执行单标量融合有限性检查（仅 1 次极小标量 D2H 同步，耗时 `< 0.05ms`，远小于单步前反向数毫秒开销）：
  ```python
  finite_ok = bool(torch.stack((loss.detach(), *norms)).isfinite().all().item())
  ```
  仅将重型指标日志打包延后，**绝不对 NaN 守卫做抽检**。

#### 问题 2.2 `[P0]` `ema_kl_val` 过期导致 KL-LR 刹车/回升双倍误触，且 BF16 下自适应熵慢 4×
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1645-1666, 1701-1715`
- **问题机制**：
  - BF16 下 `ema_kl_val` 仅在 `sync_batch`（`batches % 4 == 0`）刷新，但 `brake_cooldown` 递减与 `kl_lr_target` 判定（L1706-1715）却在**每个 batch** 都运行。
  - 推演：Batch 0 检测到 `ema_kl_val > kl_lr_target`，将 `kl_lr_scale *= 0.7` 并置 `brake_cooldown = 3`。Batch 1、2、3 均未测量新 KL，却把 `brake_cooldown` 减到 `0`，于是 **Batch 3 拿着 Batch 0 的旧 `ema_kl_val` 立刻二次刹车（总计 `0.49×`）**，随后 Batch 4 真正测到新 KL 时又被新的 `brake_cooldown` 挡住。Epoch 初期 `1.12×` 回升同理双倍误触。
  - 同时 `entropy_reading` 在 75% 批次为 `None`，导致自适应熵控在 BF16 下比 FP16/CPU 慢 4 倍。
- **满分修复方案**：将 `brake_cooldown` 与 `kl_lr_target` 逻辑严格移入 `if sync_batch and updated:` 内（冷却周期改为 sync 步数单位，如 `1`），或配合 2.1 修复每步同步 `approx_kl_b` 与 `observed_entropy`（打包进同一次 3–5 元素的 `.tolist()`，零额外同步次数）。

#### 问题 2.3 `[P0]` SPO `ratio_clamp = 0.8` 阉割核心回拉梯度并致盲 `approx_kl_b`
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1469-1478, 1589-1590`
- **问题机制**：
  - SPO 相对 PPO 的本质优势在于当比率 $r$ 越过 $[1-\epsilon, 1+\epsilon]$ 时，二次惩罚项 $-\frac{|A|}{2\epsilon}(r-1)^2$ 提供指向 $r=1$ 的平滑回拉梯度。但 L1469-1470 在进入 SPO 公式前将 `action_log_ratio` 硬截断到 `[-0.8, 0.8]`，导致大偏移离群样本的回拉梯度直接变 0。
  - 更严重的是，L1589-1590 用截断后的 `step_log_ratio` 计算 `approx_kl_b`，将单样本 KL 强行封顶在 $e^{0.8}-1-0.8 = 0.425$，使 `target_kl` 早停和 `kl_lr_target` 刹车对剧烈策略漂移“失明”。
- **满分修复方案**：
  1. `approx_kl_b` 必须基于**未截断**的 `action_log_ratio.detach().clamp(-10.0, 10.0)` 计算；
  2. SPO 代理目标若需防极端离群梯度爆炸，可将 `ratio_clamp` 放宽至 `2.0`，或在 $|r - 1| > \delta$ 处对二次项做 Huber 化（保持恒定斜率的线性回拉梯度而非截断为 0）。

#### 问题 2.4 `[P0]` 多页宽动作若选中末页唯一动作，会被 `joint_steps == 0` 静默丢弃
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1326-1327, 1422-1429, 1447`
- **问题机制**：`joint_steps` 由单页 `b["legal_mask"].sum(-1) > 1` 初始化。当一个多页决策（如 65 个合法动作，第 65 个动作落在第 2 页且该页仅有 1 个合法动作）进入 `elif valid_choices.any():` 分支（L1422-1427）时，代码漏写了 `joint_steps[local] = 1.0`。于是 L1447 `active_pol_f = online_f * (joint_steps > 0)` 为 0，该决策的 PPO/SPO、熵与磁体 KL 损失全部归零。
- **满分修复方案**：在 L1427 后补一行 `joint_steps[local] = 1.0`。

#### 问题 2.5 `[P1/P2]` 强制单动作稀释 KL/Clip 统计、公开 `ema_td` 自举方差偏高与蒸馏空指针缺守卫
- **代码位置**：`train_policy_ppo.py:912-916, 1592-1598, 1847-1848`；`distill_snapshot_pool.py:187-191`
- **具体修复**：
  1. **修复 KL/Clip 稀释**：L1592 将 `online_actions = online_f[action_owner]` 改为 `active_actions = active_pol_f[action_owner] / joint_steps[action_owner].clamp_min(1.0)`，消除强制单动作步对 `approx_kl_b` 和 `clip_frac_b` 约 15–20% 的低估；
  2. **修复部分强制抉择的熵/KL 权重**：`decision_policy_stats` 中 `inv_k` 按自由子步数 `(mask.sum(-1) > 1).sum().clamp_min(1)` 归一化，与 PPO 权重口径严格一致；
  3. **利用塔性质降低公开价值自举方差**：`compute_ema_td_lambda_wdl`（L1847）中，当特权 Critic 解释方差不低于公开 Critic 时，公开 `g_pub` 可直接用冻结 `priv_probs[next_head]` 做自举（由条件期望塔性质 $\mathbb{E}[V_{\text{priv}}(s_{t+1}) \mid s_t^{\text{pub}}] = \mathbb{E}[Z \mid s_t^{\text{pub}}]$，无偏且方差显著更低）；
  4. **补齐空值守卫**：`distill_snapshot_pool.py:187` 改为 `if priv is not None and target_priv is not None:`。

---

### 维度 3：优化器与训练动力学（7.9 → 10.0）

#### 问题 3.1 `[P1]` Decoupled Weight Decay 误侵蚀全部 Embedding、零初始化偏置与休眠职业原型
- **代码位置**：`tools/reshadow_omega/omega_optim.py:128-165`
- **问题机制**：`HybridMuonAdamW` 仅将 `id_residual`、`ada_proj`、`q_cond`、`bi_scale` 等少数层放入 `adam_nodecay`，而其余全部 `ndim >= 2` 参数都被送入 `adam_decay` / `priv_decay`（PPO 默认 `weight_decay = 1e-2`），包括：
  - 全部 `nn.Embedding`：`ast_enc.tok_emb`、`depth_emb`、`zone_emb`、`clan_emb`、`kind_emb`；
  - 零初始化结构/关系偏置：`entity_relation.weight`、`tree_rel_position_bias.weight`、`tree_rel_depth_bias.weight`、`tree_edge_bias.weight`、`priv_query_pool.weight`；
  - 可学习查询向量：`ast_enc.ast_pool_queries`、`deck_pool.queries`；
  - 8 职业原型矩阵 `bel_prototypes.weight`（`[C, 32]`，每批仅 4 列活跃，其余 28 列无梯度却步步衰减）。
- **满分修复方案**：在 `omega_optim.py:128-164` 将上述所有 Embedding、`"queries" in name`、`"entity_relation"`、`"tree_rel_"`、`"tree_edge_"`、`"priv_query_pool"` 与 `"bel_prototypes"` 全部路由至 `adam_nodecay` / `priv_nodecay`。

#### 问题 3.2 `[P1]` Newton-Schulz 归一化前过早降精至 BF16，小矩阵零加速却引入正交误差
- **代码位置**：`tools/reshadow_omega/omega_optim.py:26-31`
- **问题机制**：`g` 在除以 `safe_norm` 前被转成 7 位尾数的 `bfloat16`（下一行除法又隐式升回 `float32` 再转回 `bfloat16`）。对于本模型 `d_model=192` 的小矩阵（`192×192`、`512×192`），5 步 Newton-Schulz 瓶颈在 CUDA Kernel Launch 而非算力，BF16 几乎无加速，却每步引入 ~1% 正交化误差。
- **满分修复方案**：先在 `float32` 完成归一化，且当 `max(g.shape[-2:]) <= 512` 时全程在 `float32` 执行 Newton-Schulz；同时用 `torch._foreach_mul_` / `_foreach_add_` 替换 `Muon.step`（L74-86）的逐参数 Python 循环，减少每步 ~40 次小 Kernel 启动。

#### 问题 3.3 `[P1]` 课程训练启用 `--use-muon` 缺少 Warmup；蒸馏器硬编码高 WD
- **代码位置**：`tools/reshadow_omega/train_omega.py:346-352`；`tools/reshadow_omega/distill_snapshot_pool.py:354`
- **问题机制**：
  - `train_omega.py` 启用 `--use-muon` 时直接以 `lr_muon = 8 * lr`（默认 `1.2e-2`）进入 `CosineAnnealingLR`，冷启动动量在第 1 步（尤其是从 `--init-ckpt` 续训时）会对所有 2D 权重施加满幅正交步长，引发初期 Loss 尖峰与表征震荡；
  - `distill_snapshot_pool.py:354` 硬编码 `weight_decay=1e-2`（SFT 的 100 倍）且未暴露 LR/WD 命令行参数；
  - SFT（`separate_privileged_critic=False`）下 `priv_wdl_head.0.weight` 被误路由至 Muon，但其末 2 列输入是未归一化标量计数（`hand_cnt/9`, `deck_cnt/40`）。
- **满分修复方案**：
  - `train_omega.py` 增加 `--warmup-ratio`（默认 `0.03`），使用线性 Warmup + Cosine；
  - `omega_optim.py` 始终将 `priv_wdl_head.0.weight` 排除在 Muon 之外；
  - `distill_snapshot_pool.py` 暴露 `--lr-adam` / `--lr-muon` / `--weight-decay`（默认 `1e-4`）。

---

### 维度 4：C# 特征编码与战争迷雾契约（8.3 → 10.0）

#### 问题 4.1 `[P0]` `OpponentRosterBelief` 存在战争迷雾泄露、漏检换牌库与检索牌扣重
- **代码位置**：`tools/decksearch/Omega/OpponentRosterBelief.cs:116-163`
- **问题机制**：
  1. **战争迷雾泄露（L140）**：对**未明牌**的对手手牌（`!fh.IsRevealed`），直接读取引擎隐藏字段 `fh.IsOriginFromDeck`；
  2. **缺少换牌库守卫（L119-163）**：未检查 `foe.ReplacedDeckEpoch > 0`（如撒旦/启示牌库替换后仍沿用初始 40 张牌表后验）；
  3. **检索牌遗漏（L141）**：`slots[i].Origin != HandSlotOrigin.GeneratedOrTutor` 把从牌库检索上手的明牌排除出 `reveals`，导致剩余牌库后验高估已被检索出的卡牌张数。
- **满分修复方案**：函数开头加 `if (foe.ReplacedDeckEpoch > 0) return null;`；将 `HandSlotOrigin` 拆分为 `Generated` 与 `Tutored`，仅凭公开 `slots[i]` 信息判定，绝不触碰未明牌实体的 `fh.IsOriginFromDeck`。

#### 问题 4.2 `[P1]` 已明牌对手手牌动态数值全零、己方冻伤/禁攻缺失与进化动作特征失真
- **代码位置**：`tools/decksearch/Omega/OmegaEncoder.cs:498-510, 1475-1500, 1764-1787`
- **问题机制**：
  1. **明牌对手手牌无动态属性（L1475-1500）**：即使对手手牌 `fh.IsRevealed == true`，编码器也只写了 `cardIndices`，`feats[2..23]`（当前费用、减费、手牌 Buff 攻血、卡种与关键词）全为 `0f`；
  2. **己方下回合禁攻缺失（L1764-1787）**：`CannotAttackNextTurnKeyword` 仅写入敌方场面 `feats[o+52]`，己方场面随从被锁/冻结时模型无法感知；
  3. **进化动作特征硬编码（L498-510）**：`Evolve/SuperEvolve` 硬编码 `boost = isSep ? 3 : 2`，忽略非标准进化身材变化、`CombatDamageByLife` 以及 `RemainingFaceAttacks > 1`（双攻/疾走进化斩杀判定失准）。
- **满分修复方案**：
  - 当 `fh.IsRevealed` 时，按与己方手牌一致的逻辑写入当前费用/攻/血/卡种特征；
  - 将 `canAttackNextTurn` 同步写入己方场面随从的 `feats[o + 52]`（Token 0 以外 `52..55` 未被墓地摘要占用）；
  - 进化特征从 `subj.Def` 读取实际进化身材增量并乘以 `RemainingFaceAttacks`。

---

### 维度 5：搜索、信念过滤与自博弈数据质量（7.5 → 10.0）

#### 问题 5.1 `[P0]` 敌方历史树节点哈希漏掉召唤失调（`EnteredTurn`），导致致命状态碰撞
- **代码位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:535-548, 1267-1326`
- **问题机制**：`ComputePublicOpponentNodeHash` 哈希了场面攻血、攻击次数与关键词，但**漏掉了 `e.EnteredTurn`**（以及纹章 `faith`、`Banished.Count`、`UsedExtraPpThisTurn` 与 `viewer` 自身手牌）。结果：本回合刚拍下、处于召唤失调无法打脸的随从，与上回合留场可直接打脸斩杀的随从碰撞到同一个 `HistoryNode`，直接污染双向 PUCT 的 Q 值与先验。
- **满分修复方案**：在 `ComputePublicOpponentNodeHash` 中补齐 `e.EnteredTurn < s.PlayerTurnNumber(p)`、`pl.Banished.Count`、`pl.UsedExtraPpThisTurn`、纹章 `faith` 及 `viewer` 手牌多重集哈希。

#### 问题 5.2 `[P0]` `GumbelSearchPilot` 粒子似然使用未剪枝动作集 & 换牌搜索缺失 T1 抽牌
- **代码位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:489-495, 2546-2551, 2613-2617`
- **问题机制**：
  1. **粒子似然分布外（L2546, L2613）**：`StageRosterActionEvidenceAsync` 调用原始 `branch.GetLegalActions()` 而非训练/搜索统一的 `Arena.SmartLegalActions(branch, capForFixedPolicy: false)`，导致策略 Softmax 分母与 logits 分布偏移，扭曲贝叶斯粒子权重；
  2. **换牌搜索缺失 T1 抽牌（L489-495）**：`MulliganAsync` 手动设置 `TurnNumber = 1, pp = 1` 并直接 `AttachPlaying`，未执行 `ConfirmMulligan` 或 T1 抽牌，导致先手按 3 张手牌（实为 4 张）、后手按 3 张手牌（实为 5 张）评估换牌，系统性扭曲 Stage 5 换牌蒸馏标签。
- **满分修复方案**：
  - 将两处 `branch.GetLegalActions()` 替换为 `Arena.SmartLegalActions(branch, capForFixedPolicy: false)`；
  - 在 `MulliganAsync` 模拟分支中补上标准 T1 抽牌（先手抽 1 张、后手抽 2 张或走 `ConfirmMulligan` 流程）后再推演。

#### 问题 5.3 `[P1]` 连续并发下 `OmegaCloseStatePool` 实时写入破坏 CRN 配对与确定性
- **代码位置**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:501-578`
- **问题机制**：非镜像 PFSP 的席位交换对 `g = 2k` 与 `g = 2k+1` 共享 `resumeSeed`，本意是用公共随机数（CRN）在同一残局快照上互换席位以压低方差。但连续 `Parallel.ForEachAsync` 期间 `closePool.Store()` 实时改变 `_ring` 与 `_totalWeight`，导致 `2k` 和 `2k+1` 抽到**完全不同的残局**，同时爬坡期 `resumeChance` 在 4 局块内漂移，破坏 4 局分层均衡。
- **满分修复方案**：对非镜像配对 `(2k, 2k+1)` 使用 `ConcurrentDictionary<int, CloseStateSnapshot>`（按 `g / 2` 键共享首次抽出的残局快照），并在同一 `g / 4` 块内基于固定基准决定是否续局；若需复现，按批次边界提交新快照。

#### 问题 5.4 `[P1]` `IncrementalFilter` 缺乏明牌前瞻提示导致频繁粒子塌缩与无效重放
- **代码位置**：`tools/decksearch/Omega/OpponentRosterBelief.cs:218-238, 269-293`
- **问题机制**：`IncrementalFilter.UpdateAsync` 推进 32 粒子时未传入 `revealedSlots` 前瞻提示，对手打出/明牌一张此前抽入的牌时极易导致 32 粒子全军覆没；触发回退重放时（L272）`attempt = 0` 又先用 32 粒子白跑一遍从 T0 开始的完整历史策略重算，失败后才扩容到 128/512。
- **满分修复方案**：增量过滤失效触发全量重放时直接从 `attempt = 1`（`4 * count = 128` 粒子）起步，并在可用时传入新明牌槽位提示。

---

### 维度 6：推理吞吐、搜索并发与 IPC 架构（7.3 → 10.0）

#### 问题 6.1 `[P0]` `GatherBatchesAsync` 在 Windows 上触发 15.6ms `Thread.Sleep(1)` 延迟尖刺
- **代码位置**：`tools/decksearch/Omega/OmegaInference.cs:1819, 1872-1877`
- **问题机制**：凑批循环在等待 `_batchWaitUs`（250 μs）时调用 `spinner.SpinOnce()`。在 Windows 默认时钟精度下，`SpinWait.SpinOnce()` 自旋 10 次后即进入 `Thread.Sleep(1)`——实际休眠 **~15.6 毫秒（比 250 μs 慢 62 倍！）**。每当 GPU 凑批未满 `_maxBatch`（例如收尾期、重分析小波次或低并发），整个批次都会被硬生生卡住 15ms。
- **满分修复方案**：用受截止时间约束的短自旋替代 `SpinWait.SpinOnce()`（`Thread.SpinWait(64)` 循环至 `deadline` 到期，若 `waitUs <= 500` 则绝不触发 `Thread.Sleep(1)`；且每读 8 次再查一次 `Stopwatch.GetTimestamp()` 减少时钟读取开销）。预计可直接大幅压低 CUDA 采集与重分析的尾延迟。

#### 问题 6.2 `[P0]` `pool.CreateBattleState` 存在双锁竞态风险
- **代码位置**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:442, 464, 487, 583-586`；`OmegaClosePrefixes.cs:47-55`
- **问题机制**：新开局用 `poolLock` 保护 `pool.CreateBattleState`，而懒重放残局的 `LazyRestore` 却锁在另一个独立的 `restoreStateLock` 上。128 并发下两者同时调用 `CreateBattleState` 无互斥。
- **满分修复方案**：删除 `restoreStateLock`，统一传 `poolLock` 给 `OmegaClosePrefixes.Restore`。

#### 问题 6.3 `[P1]` `SubmitBatchAsync` 拆散调用方批次 + CUDA Graph 未共享显存池 + 桶粒度过大
- **代码位置**：`tools/decksearch/Omega/OmegaInference.cs:1735-1741`；`tools/reshadow_omega/omega_core.py:1676-1721, 1738`
- **问题机制**：
  1. 当搜索调用 `SubmitBatchAsync` 提交 8–64 规模的叶子批次（小于 `_maxBatch`）时，L1735 将其打散成逐条 `SubmitAsync`（每条分配 `TaskCompletionSource`、抢信号量、插字典），一旦凑批超时，同一搜索波次会被劈成两次 GPU 往返；
  2. `CudaInferenceGraphs`（`omega_core.py:1707`）每次建图未传共享 `pool=torch.cuda.graph_pool_handle()`，多模型 × 多宽动作桶 × 3 输出模式造成 **5–10× 显存浪费**；
  3. `graph_buckets` 从 `4` 起步，小批（`bsz=1, 2`）白白浪费 2–4× GPU 算力。
- **满分修复方案**：
  - `CudaTcpBatchClient` 支持整批入队（一次获取 `batch.Count` 许可、单次写入 `_channel` 供 `GatherBatchesAsync` 合并，绝不拆散同批请求）；
  - 每个 GPU Worker 创建一个 `pool = torch.cuda.graph_pool_handle()`，所有 `torch.cuda.graph(g, pool=pool)` 共享激活显存池；
  - `graph_buckets` 扩展为 `(1, 2, 4, 8, 16, 32, 64, 128, 256)`。

#### 问题 6.4 `[P1]` 历史树/Gumbel 搜索热点浪费 & `OmegaCloseStatePool` 懒重放惊群效应
- **代码位置**：`OmegaHistoryPilot.cs:425-568, 626-637`；`GumbelSearchPilot.cs:1132-1289`；`OmegaCloseStatePool.cs:134-187`
- **问题机制**：
  1. **内部树命中重复编码（`OmegaHistoryPilot.cs:549-559`）**：每次经过已展开的己方内部节点，都要完整执行 `EncodeMainPhasePaginated` + 逐浮点哈希 `ComputePolicyObservationHash`，查表命中后直接丢弃，造成重分析阶段大量无用 CPU/GC 开销；
  2. **波次内批大小 1 同步推理（`OmegaHistoryPilot.cs:483, 503, 542, 630`）**：在 `for w < waveSize` 内同步 `await` 批大小 1 的 `SettleChoicesGreedyAsync` 和 `NeedsActionPriors`，阻塞整波；且小混合波次被拆成 `Full`/`Value` 两次小批提交；同一 `worldSeed` 在每个候选上重复 `CloneDeterminized`；
  3. **Gumbel 2× 克隆与串行分支（`GumbelSearchPilot.cs:1134-1289`）**：无 `PendingChoice` 的动作被 `probeState` 克隆执行后丢弃再重新执行一次；有 `PendingChoice` 的 ≤8 个分支串行 `EvaluateAsync`；
  4. **懒重放惊群 + O(N) 锁竞争（`OmegaCloseStatePool.cs:134-187`）**：高权重的懒加载残局前缀在开局瞬间被几十个 Worker 同时从 T0 重放一遍；每次 `Store()` 都使下次采样在全局锁内 O(N) 重建 2048 项前缀和。
- **满分修复方案**：
  - 内部己方节点改用零分配 `ComputePublicStateHash`（已在 L1356 实现）查表，仅在 Cache Miss 展开新叶时才调用 `EncodeMainPhasePaginated`；
  - 同一 `(r, sampleSlot)` 只决定化一次，候选间用 `CloneFastExact`；波次内改用已写好的 `SettleChoicesBatchAsync`（L919）并批量查询 `NeedsActionPriors`；小波次（≤16）合并为单次 `Full` 批推理；
  - `GumbelSearchPilot` 在 `probeRunner.PendingChoice == null` 时直接复用 `probeRunner`，分支评估改为 `EvaluateBatchAsync`；
  - `LazyRestore` 包装为 `Lazy<CloseStateSnapshot>(ExecutionAndPublication)` 保证每条前缀最多重放一次；前缀和改用按批次刷新或 Fenwick 树消除锁内 O(N) 重建。

#### 问题 6.5 `[P2]` `OmegaEncoder` 热路径 LINQ 分配与 `NativeSimdInferencer` 冗余全卡扫描
- **代码位置**：`OmegaEncoder.cs:296, 309-344, 368, 734-750, 1548-1604`；`OmegaInference.cs:530-772, 945-947, 1086-1103`
- **满分修复方案**：
  - 将 `OmegaEncoder` 每次节点评估的 7+ 条 LINQ 链、4 个 `HashSet<int>` 与非必要 `CanonicalActionKey` 字符串拼接替换为 `for` 循环 + `stackalloc`；
  - `NativeSimdInferencer` 预建按职业索引的合法卡列表，跳过 `bel_deck` / 原型点积中 ~85% 的无效职业列，并在暗手槽 Softmax 中遍历 `activeCandidates` + 调用 `SimdOps.ExpNonPositiveInPlace`。

---

### 维度 7：训练管线吞吐、数据流与算力调度（7.4 → 10.0）

#### 问题 7.1 `[P1]` 关闭回滚时默认白白丢弃 12.5% 昂贵的在线自博弈轨迹
- **代码位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:184, 457`
- **问题机制**：`--rollback-max-val-kl` 默认关闭（`None`），但脚本仍硬编码 `"validationFraction": 0.125`，导致每轮训练直接扔掉 12.5% 辛苦采集的在线轨迹，还多跑一遍全验证集前向只为打印日志。
- **满分修复方案**：改为 `"validationFraction": 0.125 if args.rollback_max_val_kl is not None else 0.0`，零成本立增 **+14.3% 有效在线训练样本**。

#### 问题 7.2 `[P1]` 晋升门禁在 CPU 上空转 GPU、按噪声点估计误回滚 4 轮且存在联赛脱节
- **代码位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:103-153, 369-371, 498-551`
- **问题机制**：
  1. `screen_promotion` 硬编码 `"pilot": "bare"`（16 线程 CPU SIMD），不开 `--overlap-rollout` 时 GPU 100% 闲置，开启时 16 个评估线程与 96 个采集仿真线程抢 CPU；
  2. 224 局配对的 95% 置信半径约 ±0.06–0.08，而代码在 `insufficient-precision` 下只要点估计 `meanDelta < -0.02` 就直接回滚**整整 4 轮 PPO 训练成果**，随机噪声即可频繁误杀有效更新；
  3. 回滚分支与投机采集 `projected_league` 注册条件不一致（L501 vs L546）；异步 Exploiter 到达时直接丢弃整轮已采完的投机轨迹（L369-371）。
- **满分修复方案**：
  - 仅在统计显著退化（`status == "below-margin"`，即 `ciHigh95 <= margin`）时才回滚；对 `insufficient-precision` 且 `meanDelta < margin` 的灰区可追加少量配对块复核而非直接一刀切回滚；
  - 晋升对局在 `--actor-backend cuda` 时复用 CUDA 守护进程推理（或在快速开训探索期支持 `--promotion-blocks 0` 关闭高频筛选）；
  - 异步 Exploiter 到达时保留已采完的投机轨迹用于本轮，将 Exploiter 顺延至下一轮注册；对齐 L501 与 L546 注册条件。

#### 问题 7.3 `[P1]` `special_rows` 每批 60+ 次零碎同步 H2D & `SearchAdvice` 触发 WDDM 卡顿
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py:1077-1108, 1360-1440`；`tools/reshadow_omega/search_reanalysis.py:42-63`
- **问题机制**：
  1. `ppo_train_epoch` 中几乎每个 128 样本的 batch 都含 12–20 个换牌/抉择行。当前对每个 `special_row` 逐行从 CPU 重新取 5 个动作列（即使 99% 是单页且已在 GPU `b` 中）、在 CPU 拼前缀、再用未锁页内存做 4 次零碎同步 `.to(device)` 并逐行调 `decision_policy_stats`——单批产生 **60+ 次小同步**；
  2. `verify_ppo_ratio_unity`（L1077-1108）每轮在 FP32 下逐条（`batch_size=1`）跑所有 `special_rows` 的 `score_actions`；
  3. `SearchAdvice.losses`（`search_reanalysis.py:42-63`）在训练主循环里每批新建 12 个 numpy 数组并调用 `t.pin_memory()`，在 Windows WDDM 下触发昂贵的 `cudaHostAlloc/cudaFreeHost` 全局同步。
- **满分修复方案**：
  - 将批内所有 `special_rows` 的 `support` / `selected` / `old_steps` 在 CPU 拼成单一张量一次 H2D 传输，单页结构化行直接从 GPU 缓冲 `b` 取动作特征；`verify_ppo_ratio_unity` 复用同一批合并逻辑消除 `batch_size=1`；
  - `SearchAdvice` 仅含 ≤2048 条根记录，在 `__init__` 时一次性转成常驻连续张量（直接放 CPU 固定锁页缓冲或常驻 GPU），彻底消灭每批 `pin_memory()`。

#### 问题 7.4 `[P1]` 数据加载冗余拷贝、宽动作分桶错位与蒸馏 FP32 内存膨胀
- **代码位置**：`training_columns.py:369-373, 443-461`；`train_omega.py:523-556, 790-795`；`distill_snapshot_pool.py:398-435`；`OmegaOnPolicyTrajectory.cs:62-68`
- **具体修复**：
  1. **`DoubleBufferedBatches` 零临时拷贝**：`OnlineColumnarView` 缓存 `torch.LongTensor` 版 `_row_indices`，新增 `fetch_rows_into` 用 `torch.index_select(..., out=host[field][:count])` 直接写入锁页缓冲；从 GPU 传输列中移除 GPU 上从未读取的 `selection_order`；
  2. **`train_omega.py` 宽动作对齐与安全退出**：按 `active_stride`（而非 `batch_size`）切分宽动作桶并将尾部残缺桶固定放末尾，避免 `--replay-bc-fraction > 0` 时把普通批次拉宽成 `O(K^2)`；在 `--stop-after-steps` 提前返回前调用 `batches.close()` 防止后台预取线程访问已关闭的 mmap；
  3. **蒸馏缓存半精度化**：`distill_snapshot_pool.py` 教师目标聚合完成后将 `target_deck` / `target_slots` 降精为 `fp16/bf16`，宿主机内存立省 **50%**；
  4. **`OTRAJ009` 原子写盘**：`OmegaOnPolicyTrajectory.WriteFile` 固定写出 `"OTRAJ009"` 头并改为 `.tmp` + `File.Move(..., overwrite: true)` 原子替换，防止中途断电/强杀产生半截坏文件。

---

## 三、开训前工程取舍与执行路线图（拒绝臃肿，尽快开训）

为了**不无限期推迟开训**，将全部改进严格划分为三个梯队。**只需完成第一梯队（预计 0.5–1 天工作量）即可放心启动首轮大规模训练**；第二梯队在首轮训练观察到真实曲线与 Profiling 热点后按需合入；第三梯队明确克制不做。

### 第一梯队：开训前必改项（止毒 + 极低成本大收益，约 0.5–1 天）

| 序号 | 修复项 | 改动位置 | 预计改动量 | 收益 |
|---|---|---|---|---|
| **1** | **全路径 BF16 每步 NaN/Inf 守卫** | `train_policy_ppo.py:1645`<br>`train_omega.py:745`<br>`distill_snapshot_pool.py:215` | ~10 行 | 杜绝 BF16 下权重与 EMA 静默崩毁 |
| **2** | **修复 `ema_kl_val` 双重刹车 + SPO `ratio_clamp` 致盲 KL + 宽动作末页 `joint_steps`** | `train_policy_ppo.py:1427, 1469, 1589, 1706` | ~20 行 | 修复 RL 算法核心数学正确性与自适应步长稳定性 |
| **3** | **修复 `HybridMuonAdamW` 误施 WD + Newton-Schulz 先 FP32 归一化 + SFT Muon Warmup** | `omega_optim.py:26-31, 128-165`<br>`train_omega.py:346-352` | ~25 行 | 防止稀缺卡/零初始化结构偏置被持续侵蚀，消除 SFT 起步尖峰 |
| **4** | **修复 `GatherBatchesAsync` Windows 15.6ms `SpinOnce` 尖刺** | `OmegaInference.cs:1819, 1872-1877` | ~15 行 | 消除 GPU 凑批 62× 尾延迟尖刺，采集与重分析立提速 |
| **5** | **修复 3 个 C# 正确性/安全 P0**（双锁竞态、战争迷雾泄露+换牌库守卫、敌方树哈希漏 `EnteredTurn`） | `OmegaOnPolicyTrajectory.cs:442`<br>`OpponentRosterBelief.cs:119-142`<br>`OmegaHistoryPilot.cs:1267-1326` | ~30 行 | 消除多线程竞态、战争迷雾违规与搜索树状态碰撞 |
| **6** | **修复 `GumbelSearchPilot` 粒子似然 `SmartLegalActions` 与换牌 T1 抽牌**（若先跑课程/搜索） | `GumbelSearchPilot.cs:489-495, 2546, 2613` | ~20 行 | 消除换牌与粒子信念的系统性标签偏差 |
| **7** | **开训即止损的 3 个一键吞吐/样本开关**：① 无回滚时 `validationFraction=0.0`；② 晋升仅对 `below-margin` 回滚；③ CUDA Graph 共享显存池 + `SearchAdvice` 去每批 `pin_memory()` | `run_v2_ppo_sprint.py:145, 184`<br>`omega_core.py:1707`<br>`search_reanalysis.py:42` | ~25 行 | 立增 +14.3% 有效在线样本、避免误回滚 4 轮算力、显存减 5–10× |

### 第二梯队：首轮开训跑通后的高收益迭代（数据驱动，不阻塞开训）

1. **吞吐深度优化（看首轮 `OMEGA_DAEMON_STATS` 与步时分布决定优先级）**：
   - `train_policy_ppo.py` `special_rows` 批合并 H2D 与 `OnlineColumnarView.fetch_rows_into` 零临时拷贝；
   - `OmegaHistoryPilot` 内部命中改用零分配 `ComputePublicStateHash` + 波次内批量 `SettleChoicesBatchAsync`；
   - `CudaTcpBatchClient.SubmitBatchAsync` 整批入队不拆散 + `OmegaCloseStatePool` `Lazy<T>` 防惊群；
   - `OmegaEncoder` 热路径去 LINQ / `stackalloc`。
2. **架构与表征满分级升级（配合下一代 RNET 权重切换时一起上）**：
   - 特权 Critic 融入暗手动态特征 + `priv_query_pool` 改评 `attn_ctx`（纯训练期改动，**不破坏 RNET 导出契约**，随时可上）；
   - `project_slot_capacity` 去 `clamp_min(1e-3)` 死区 + `entity_relation` 拆分 `cannot_destroy` 与战斗伤害免疫；
   - `OpponentBeliefNet` 紧致槽位损失 + `bel_prototypes` 8× 稀疏索引；
   - `OmegaEncoder` 补全明牌对手手牌动态数值、己方 `CannotAttackNextTurn` 与进化多攻特征；
   - `SymbolicAstEncoder` 保留元数据根节点残差 + 屏蔽白板卡偏置。

### 第三梯队：开训前坚决不做项（避免项目臃肿）

- **不新增**任何离线的历史指标面板、模型档案库、跨代元数据库或重型回归验证门禁；
- **不在开训前强上**复杂的新网络分支（例如重构整个 AST Transformer 为新算子、在信念网络中堆叠多层 Cross-Slot Attention、或重写 C#→Python SoA 二进制协议），除非首轮训练曲线明确暴露了对应瓶颈；
- **不在开训前追求** `NativeSimdInferencer` 的极限微优化——主力采集与重分析已切至 `--actor-backend cuda`，CPU SIMD 仅作兜底与轻量对照。

---

## 四、总结

Reshadow-Omega 目前已经具备非常成熟、高上限的端到端神经符号强化学习架构，整体代码质量达到 **76.5 / 100**（已越过“能跑通”阶段，处于“清掉隐藏暗礁即可起飞”的临门一脚）。只要优先花 **半天到一天** 落地**第一梯队的 7 项精准修复**（总改动约 150 行），即可在**不增加任何系统复杂度**的前提下，消除静默 NaN 崩训风险、修正 SPO/KL/搜索树/战争迷雾核心逻辑误差，并立竿见影地释放 GPU 吞吐与有效样本量，马上进入正式训练。
