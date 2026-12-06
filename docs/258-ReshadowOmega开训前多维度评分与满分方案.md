# 258-ReshadowOmega 开训前多维度评分与满分方案

> 审阅范围：仅基于当前源码（`tools/reshadow_omega/` 与 `tools/decksearch/Omega/`）独立审阅，不参考历史审阅文档，不考虑既有权重兼容，不引入任何训练成功后才需要的校验、历史归档或模型档案系统。  
> 审阅目标：找出真正拖累**训练效果**与**采样/训练吞吐**的架构问题与 Bug，给出明确取舍——哪些必须在开训前修（P0），哪些顺手修或首轮基线后修（P1），哪些留作冲击满分的进阶方案（P2）。

---

## 一、开训前总评与一句话结论

**综合评分：`8.1 / 10`（修完 5 个 P0 即可达 `9.0+ / 10`，建议修完 P0 立即开训）**

- **底子非常扎实**：V4 的 64×56 实体契约、Deep Tree-Aware AST 编码、动态 K `ActionSetBlock`、低秩信念网络 + 3 轮容量投影、16-Query 非对称特权 Critic、SPO/PPO + EMA 磁体、C# SIMD / CUDA Graph 共享内存双栈推理已经构成一套完整且高上限的卡牌 RL 架构，**不需要任何推倒重来式的架构大改**。
- **但现在直接开训会踩到 5 个会实打实拖垮棋力或吞吐的 P0 Bug**：其中 `train_policy_ppo.py` 的 `actor_stopped` 会把 `kl_lr_scale` 直接打崩到 `0.01` 并跨轮锁死；`train_exploiter.py` 的默认门禁要求 87% 胜率导致 Exploiter 几乎无法入池；`OmegaHistoryPilot` 小预算搜索在自己回合中途就截断估值且波次内串行推理；`OverrideDeckPosterior` 让 Gumbel 搜索静默退回 CPU SIMD；课程训练每步 `.item()` 同步且宽动作残局会产出 0.06 质量污染标签。
- **明确取舍**：把下面 **P0 清单（约 1–2 小时改动量）** 修完就可以立刻去训练；P1 视你的时间挑吞吐收益最大的几项顺手改；P2 严禁在首轮开训前堆砌，等第一轮完整曲线出来再按需上。

---

## 二、多维度评分总览

| 维度 | 当前评分 | 核心优势 | 扣分主因（制约训练效果/速率） | 修完 P0/P1 后预期 |
|---|---:|---|---|---:|
| **1. 神经网络架构与表征能力** | **8.8 / 10** | Tree-Aware AST 零开销烘焙、动态 K `ActionSetBlock`、实体关系偏置、非对称特权 Critic | `SymbolicAstEncoder` 每步 `bool(.any())` 触发 GPU-CPU 同步；部分路径裸 FP16/BF16 dtype 失配；动作间缺少共享起终点偏置 | 9.5 / 10 |
| **2. 强化学习算法与策略优化** | **8.2 / 10** | SPO + EMA 磁体、独立特权 Critic、回合边界 GAE、多步换牌/抉择逐子步 `old_action_logp` 对齐 | **P0：`actor_stopped` 冻结 `ema_kl_val` 导致 `kl_lr_scale` 塌缩至 `0.01` 且跨轮持久化**；SPO `ratio_clamp=1.0` 截断恢复梯度；强制单动作混入 GAE 归一化 | 9.6 / 10 |
| **3. 搜索、信念与重分析闭环** | **7.3 / 10** | 双向 PUCT 信息集树、32 粒子增量过滤、公共随机数、Completed-Q 目标 | **P0：`OmegaHistoryPilot` 小预算半回合裸价值截断 + 波次内串行推理与冗余全量编码**；**P0：`OverrideDeckPosterior` 强制 Gumbel 退回 CPU SIMD**；粒子坍缩触发 4×–16× 重放风暴 | 9.4 / 10 |
| **4. 联赛生态与防遗忘机制** | **7.6 / 10** | PFSP 分层对手池、残局池逆频加权续局、Exploiter 机制、快照池集成蒸馏 | **P0：`train_exploiter.py` 默认 64 局 + `EmpiricalBernstein` 要求 >87% 胜率才注册**；回滚后未筛查快照仍污染 `snapshot_pts`/蒸馏；`overlap_rollout` 在 `insufficient-precision` 误杀预采 | 9.4 / 10 |
| **5. 特征工程与跨语言契约** | **8.9 / 10** | C# SIMD 与 PyTorch RNETv219 逐算子高度对齐、严格战争迷雾隔离、宽动作分页合并 | `_export_rnet` 漏将 `zero_shot_mask` 写入 `meta` 位导致 CPU/CUDA 信念支持集漂移；超 8 候选 `PendingChoice` 溢出丢失 AST 嵌入 | 9.6 / 10 |
| **6. 训练与采样吞吐效率** | **7.5 / 10** | CUDA Graph + 共享内存 `OMSH`、列式 mmap + 双缓冲预取、AVX2 4-Token SIMD | **P0：课程训练每步 `.item()` 同步阻断预取**；Stage 5/演练静态跨步分配导致尾部长尾与模别名；DAgger 浪费 35–45% 学生推理；PPO 每轮冷启动进程 + 未启列缓存 + 非锁页小张量搬运 | 9.5 / 10 |
| **7. 课程训练与数值稳定性** | **8.3 / 10** | BC→DAgger→Gumbel R-NaD 渐进路线清晰、Hybrid Muon/AdamW + EMA、宽动作无重复计权 | **P0：宽动作战术演练产出 0.06 质量错误标签**；FP16 `GradScaler` 与 `_zero_heldout_grad` 顺序存在半更新隐患；`Replay-BC` 破坏宽动作分桶与预取 | 9.5 / 10 |

---

## 三、开训前必须修复的 P0 问题（建议全修后再开训）

> 这 5 项全部是**代码逻辑级硬伤**，修复改动集中在几十行以内，不增加架构复杂度，却直接决定训练是否会“空转、慢跑或学歪”。

### P0-1：在线 PPO 的 `actor_stopped` 冻结 `ema_kl_val`，把 `kl_lr_scale` 砸到 `0.01` 并跨轮锁死
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:1822-1832, 1843, 1869-1884, 2543`
- **根因**：
  1. 一旦某批次触发 `target_kl`，代码设置 `actor_stopped = True`、`kl_lr_scale *= 0.7` 并 `continue`。
  2. 后续该 epoch 剩余的 critic-only 批次中，`L1822` (`if updated and not actor_stopped:`) 跳过更新 `ema_kl_val`，使其**永久冻结**在高于 `target_kl`（从而高于 `kl_lr_target`）的旧值上。
  3. 但 `L1876-1880` 的 KL-LR 刹车**没有判断 `not actor_stopped`**，导致每 3 个批次就再把 `kl_lr_scale *= 0.7`，几步内直接砸穿到下限 `0.01`（学习率暴跌 100×），随后被写入 `trainer_state.pt` 持久化到后续轮次（每轮最多恢复 `×1.15`，需要约 30 轮才能爬回来）。
  4. 同一个分支还有两个副作用：`actor_stopped=True` 时 `ema.update(model)`（`L1843`）与 `entropy_scale`（`L1869`）仍在更新，且公共主干仍在被 `wdl_loss`/`aux_loss`/`bel_loss` 改写（导致策略 logits 继续漂移）；同时 `L1832` 的 `continue` 没有递增 `batches`，导致 `search_batches.get(batches)`（`L1396`）重复命中同一个搜索批并丢掉最后一个搜索批。
- **具体修复方案**：
  - 方案 A（推荐，最干净）：触发 `target_kl` 时直接 `break` 结束当前 epoch（不再在共享主干上做会漂移策略的 critic-only 更新，或仅对独立 `priv_wdl_head` 参数更新后 `break`）。
  - 方案 B（若坚持继续更新 critic）：给 `L1843`、`L1869`、`L1876` 全部加上 `and not actor_stopped` 守卫，并在 `actor_stopped` 时冻结共享主干梯度；同时将 `search_batches` 索引与独立循环计数器 `batch_idx` 绑定而非 `batches`。

### P0-2：`OmegaHistoryPilot` 小预算搜索在“自己回合中途”直接截断估值 + 波次内串行推理与冗余编码
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:434-602`；`tools/decksearch/Omega/OmegaSearchReanalysis.cs:65-67`
- **根因**：
  1. **算法效果硬伤（解释为何 Gate-5A 与重分析偏弱）**：每次模拟在 `L577-583` 只展开 1 个未展开节点就 `break` 交由裸价值头估值；`CompleteEnemyTailsAsync` 仅在 `simRunner.ActivePlayer != viewer && atHorizon`（`L536`）才触发。当预算为 16–64 模拟、根候选 `maxM = 8` 时，Round 0 每候选仅 1 次访问，全部在**深度 1（刚出一张牌、PP/攻击未花完、完全没有敌方反打视野）**就用裸价值头淘汰一半候选！相比之下，`GumbelSearchPilot.SimulateBeliefRolloutToLeafAsync` 每次访问都把己方剩余回合 + 敌方完整反打回合走完再估值。
  2. **吞吐硬伤**：在 `for (int w = 0; w < waveSize; w++)` 波次循环内部，每条模拟都串行 `await SettleChoicesGreedyAsync`（`L496, L519`）和 `await EvaluatePaginatedAsync`（`L559`），把 `_leafBatchSize = 8` 退化成 batch=1；更糟的是 `L566-576` 每次经过已展开的己方子节点，都要做一次完整的 `_encoder.EncodeMainPhasePaginated(..., includeCanonicalKeys: true)`（重算全部 56 维实体、28 维动作、斩杀威胁）**仅仅为了算一个哈希查字典**，命中后直接扔掉 `nextPag`。
- **具体修复方案**：
  1. **叶展开补齐回合视野**：在 `OmegaHistoryPilot` 的叶展开评估阶段，对 `leafActive == viewer` 的叶节点先跑一个**批量贪心策略推演（Batch Rollout）**走完己方本回合（至 `EndTurn`），再统一走已有的 `CompleteEnemyTailsAsync` 批量推演敌方反打回合，最后统一调用 `EvaluateBatchAsync(..., OmegaOutput.Value)` 估值（注意保留展开节点的策略先验 `Policy` 供后续树扩展）。
  2. **消除查表冗余编码**：己方子节点查表先用轻量的 `ComputePublicStateHash(simRunner.State, leafActive)`（O(实体数)、零张量分配）作为 key，仅在缓存未命中（真正需要展开叶节点）时才调用 `EncodeMainPhasePaginated`。
  3. **波次级合并推理**：把波次内的 `PendingChoice` 结算与敌方缺失先验收集成 list，复用 `SettleChoicesBatchAsync` 思路一次 `EvaluateBatchAsync` 解决。

### P0-3：`train_exploiter.py` 默认 64 局 + `EmpiricalBernstein` 门禁要求 >87% 胜率，实质上禁用了 Exploiter 入池
- **位置**：`tools/reshadow_omega/train_exploiter.py:130-131, 168, 259, 273-274`；`tools/reshadow_omega/run_v2_ppo_sprint.py:691-700`
- **根因**：默认 `--eval-games 64` 对应 `16` 个 4 局配对块。`--omega-challenge-study` 输出的 `ciLow95 = mean - min(ebRadius, hoeffdingRadius) - 0.5`，在 `n=16, δ=0.05` 下 `hoeffdingRadius = sqrt(ln(80)/32) = 0.3701`（`ebRadius` 更大）。因此 `L130` 的 `ciLow95 > 0.0` 等价于要求 `mean > 0.8701`（**87%+ 胜率**）。任何对主模型打出 56%–86% 胜率的强力 Exploiter 都会被静默拒绝注册。
- **具体修复方案**：
  - 在 `train_exploiter.py` 中直接按配对块得分计算 **Paired-t 单侧 95% 下界**（与 `run_v2_ppo_sprint.py` 的 `promotion_interval(..., method="paired_t")` 保持同一统计口径），要求 `winrate >= min_winrate` 且 `paired_t_low > 0.50`（或将 `eval_games` 默认提升至 128 局 = 32 块配合 paired-t）。

### P0-4：`OverrideDeckPosterior` 让 `GumbelSearchPilot` 静默绕过 CUDA，全量退回 CPU SIMD
- **位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:684-688, 748-752`；`tools/decksearch/Omega/OmegaInference.cs:2613-2619, 2650-2694`
- **根因**：只要启用 `_rosterBelief`，`GumbelSearchPilot` 会给每个根与抉择观测挂上 `OverrideDeckPosterior = bayesPost`。而 `ManagedCudaInferencer` 只要检测到 `obs.OverrideDeckPosterior != null`，就会直接跳过 CUDA 守护进程，在 CPU 上调用 `_simdFast.Evaluate`（批处理也会拆出来塞进 `Task.Run` 跑 CPU）。在双 T4 / 独立 GPU 上跑 Stage 5 Gumbel 自博弈时，GPU 利用率会被这一行直接腰斩甚至归零。
- **具体修复方案**：
  - **短平快方案（开训立即可用）**：在 CUDA 协议 `OMG5/6/7` 增加一个 1 字节标志位 + 可选 `float[numCards]` 的 `override_deck_posterior` 字段，并在 `omega_core.py` 的 `encode_state` 入口支持 `override_deck_posterior`（替换 `bel_net` 输出的 `deck_posterior` 即可，约 20 行代码）。
  - **替代方案**：若在 Stage 5 训练期不依赖贝叶斯牌库后验覆写（模型自身已有 `OpponentBeliefNet`），提供开关在 CUDA 自博弈采集时默认关闭 `OverrideDeckPosterior`，仅在纯评估期按需启用。

### P0-5：课程训练两处开训必踩硬伤（每步 GPU-CPU 同步 + 宽动作演练 0.06 质量毒标签）
- **位置**：`tools/reshadow_omega/train_omega.py:816, 839`；`tools/decksearch/Omega/OmegaTrainingPipeline.cs:1980-1983`
- **根因**：
  1. `train_omega.py:816` 每一步都执行 `bool(torch.stack([*grad_norms, total_loss.detach()]).isfinite().all().item())`，强制触发一次完整的 `cudaStreamSynchronize()`，把双缓冲异步预取、`fused=True` AdamW 和 Muon 的 GPU 侧无分支有限性守卫全部打回串行等待。
  2. `OmegaTrainingPipeline.cs:1980-1983`（`RecordSingleTeacherMainStep`）调用截断在 64 动作的 `EncodeMainPhase` 且未检查 `chosen < obs.ActionCount`。当战术演练盘面合法动作 `> 64` 且教师选中 `chosen >= 64` 时，`k == chosen` 永假，构造出一个**总和仅 0.06 的均匀错误分布**，且因 `PolicyTargetValid` 默认 `true` 被直接用于监督策略头。
- **具体修复方案**：
  1. `RecordSingleTeacherMainStep` 改为调用 `encoder.EncodeFullMainPhase(runner, acts, 0, tracker, zeroShotMask)`，并加守卫 `if (chosen >= 0 && chosen < obs.ActionCount)`（越界则置空目标并标 `PolicyTargetValid: false`）。
  2. `train_omega.py` 去掉每步 `.item()`：FP16 路径完全交由 `GradScaler` 的 GPU 侧 `found_inf` 机制；BF16 路径用 GPU 标量 `is_finite` 张量配合 `ModelEma` 的无分支 `torch.where` 与 PyTorch fused AdamW 的 `found_inf` 接口（或至少仅每 16/32 步检查一次并在 `optimizer_steps` 计数器上异步追踪）。

---

## 四、各维度满分重构与优化方案（按 P1 / P2 明确分层）

> **执行原则**：P1 都是“投入产出比极高、直接提速或消除隐性训练噪声”的改进，可在修完 P0 后挑最痛的做，或跑完第 1 轮基线后立刻补上；P2 为各维度冲击 `10/10` 的深度增强方案，**不要在首轮开训前为了 P2 推迟训练**。

---

### 维度 1：神经网络架构与表征能力（当前 8.8 → 满分 10.0）

#### [P1] 1.1 消除 `SymbolicAstEncoder.compute_card_tables` 每步的 GPU-CPU 同步
- **位置**：`tools/reshadow_omega/omega_core.py:261-265, 272-279, 298-306`
- **问题**：每次训练前向都会执行 `if bool(tree_all_padded.any()):` 和 `if bool(all_padded.any()):` 并 `.clone()`，而 `self.ast_pad` 在整个训练过程中是完全静态的。这在 PPO 与课程训练的每一步都会强行插入主机-设备同步气泡。
- **方案**：在 `SymbolicAstEncoder.__init__`（以及 `_load_from_state_dict`、`configure_rule_ablation`）中预先计算并注册非持久化 buffer `ast_all_padded`、`ast_safe_pad`（已把全 padding 行第 0 列置 `False`）以及纯 Python 布尔标志 `self._has_all_padded`，前向零同步、零 `.clone()`。

#### [P1] 1.2 修复裸 FP16/BF16 前向的 dtype 失配
- **位置**：`tools/reshadow_omega/omega_core.py:430-436, 911, 772, 804-810`
- **问题**：`DeckAttentionPool` 的 `copy_bias`、`encode_state` 的 `obs_opp_bag` 和 `compute_privileged_wdl` 的 `valid_h.float()` 会把张量提升为 FP32，与 FP16/BF16 嵌入相乘时在非 `autocast` 路径下直接报 `RuntimeError`，在 `autocast` 下也会多出隐式类型转换。
- **方案**：在 `L436` 用 `weights.to(card_emb.dtype)`、`L911` 用 `obs_opp_bag.to(ast_only_emb.dtype)`、`L772` 用 `valid_h.to(full_emb.dtype)`。

#### [P1] 1.3 `HybridMuonAdamW` 权重衰减配平与零初始化层豁免补全
- **位置**：`tools/reshadow_omega/omega_optim.py:115-122, 170, 232-241`
- **问题**：零初始化残差投影 `bel_ctx_out.` 漏加进 `adam_decay_exempt`（会受到额外权重衰减压制信念信号学习）；`set_lr_scale` 动态调学习率时未同步重算 `muon_weight_decay`，如果 Adam/Muon 基准 LR 比值变动，等效衰减 `lr * wd` 会失衡。
- **方案**：把 `"bel_ctx_out."` 加入 `adam_decay_exempt`；在 `set_lr_scale` 内按 `self.base_weight_decay * base_adam / max(base_muon, 1e-12)` 刷新 Muon 组的 `weight_decay`。同时在 `ModelEma.update`（`L286-301`）同步拷贝 `named_buffers()` 防止未来动态修改 buffer 时影子模型脱节。

#### [P2] 1.4 冲击满分的表征增强（零或极低推理成本）
1. **AST 编码器按层解耦树偏置 + 元数据根双向偏置**（`omega_core.py:148-151, 260, 282-288`）：当前 `tree_qkv` 与 2 层 `ast_transformer` 共用同一份 `tree_rel_depth_bias`/`tree_edge_bias`，且 `meta_root` 行列偏置全零。由于 AST 表在导出 RNET 时离线烘焙，给每层独立缩放系数 + 2 项 `root-in/root-out` 偏置在 C# 推理期**零额外开销**。
2. **`ActionSetBlock` 增加动作对共享端点关系偏置**（`omega_core.py:441-505`）：在 `ActionSetAttention` 中加入 4 项可学习头偏置（`same_src`：同一随从攻击不同目标或进化/攻击二选一；`same_dst`：多张解牌/随从集火同一敌方守护/主战者；`same_kind`；`src_is_dst`），直接把动作集合的组合结构暴露给策略头。
3. **消除 `project_slot_capacity` 容量耗尽时的零梯度死区**（`omega_core.py:1037`）：将 `slot_probs.clamp_min(1e-20).log()` 改为 `(slot_probs + 1e-12).log()` 或对 `unmasked_slot_logits` 加 0.1 权重辅助交叉熵，防止某张卡容量归零后梯度永久消失无法恢复。

---

### 维度 2：强化学习算法与策略优化（当前 8.2 → 满分 10.0）

#### [P1] 2.1 修复 SPO `ratio_clamp = 1.0` 截断极端离策略恢复梯度
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:1636-1647`
- **问题**：SPO 本身在 `|r - 1| > 2 * clip_eps` 处设计了 Huber 线性恢复惩罚，但 `L1636` 把 `action_log_ratio` 硬截断在 `[-1.0, 1.0]`，导致极端离策略样本梯度直接归零，无法被拉回锚点附近。
- **方案**：将 SPO 的 `ratio_clamp` 放宽至 `2.5`–`3.0`（仅作防 `exp` 溢出保护），让线性恢复斜率真正生效。

#### [P1] 2.2 将强制单动作步（`action_count == 1`）排除出 GAE 优势归一化统计
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:789-802`
- **问题**：`compute_gae_advantages` 对所有在线步（含只有 1 个合法动作的强制 `EndTurn` 等）做全局与分阶段均值/方差归一化，而 `ppo_train_epoch`（`L1442`）在策略损失里排除了这些步，导致有效决策步的优势均值偏移、方差被稀释。
- **方案**：GAE 递推仍保留全部在线步以维持价值轨迹完整，但 `norm_mask` 额外与 `action_count > 1` 相与，只用真正有选择权的决策步计算归一化均值和标准差。

#### [P2] 2.3 温度缩放熵梯度与搜索重分析均匀步权
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:1421-1422, 1655`；`tools/reshadow_omega/search_reanalysis.py:35-43`
- **问题**：
  1. `magnet_loss` 乘了 $T^2$ 保持 logits 梯度尺度不变，但 `ent_loss` 未乘 $T$，当采样温度 $T \ne 1.0$ 时熵梯度按 $1/T$ 漂移。
  2. `search_reanalysis.py` 在搜索批数少于 PPO 更新步数时，只对前若干步施加全权搜索损失、后面步为 0，等效搜索权重随总步数变化；且 `L1421` 用 `training_mode=False` 预计算 `shared_tables` 喂给学习器，导致搜索批上的 Card-ID Dropout 被关闭。
- **方案**：`ent_loss` 对梯度项乘以 `temp.squeeze(-1)`（监控指标保持原熵）；搜索批按 `step % len(batches)` 循环采样或按 `len(batches) / total_steps` 归一化权重；学习器路径预计算 `shared_tables` 使用 `training_mode=True`。

---

### 维度 3：搜索、信念与重分析闭环（当前 7.3 → 满分 10.0）

#### [P1] 3.1 `GumbelSearchPilot` 批量化抉择分支评估 + 收紧精确斩杀 BFS 上界剪枝
- **位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:1238-1276, 1889-2175`
- **问题**：
  1. `L1238-1276` 对最多 8 个 `pickCandidates` 逐个 `await QuickEvaluateAfterRootChoiceAsync` 串行调用单次推理。
  2. `TryFindExactEngineTerminalWinAsync`（`L1978-2065`）的 `totalUpper` 上界过于宽松（把手牌/场面/牌库所有直伤、buff、疾驰、抽牌上限全加在一起），导致中盘以后频繁剪枝失败，每一步搜索前都在 CPU 上同步跑 480–950 个完整的 `CloneFastExact + Execute + SmartLegalActions` BFS 节点。
- **方案**：
  1. 将 `pickCandidates` 的后续状态合并成一次 `EvaluateBatchAsync(..., OmegaOutput.Value)`。
  2. 收紧斩杀 BFS 触发门槛（例如当无特殊胜利条件且 `foe.Leader.Life > 14` 且 `boardFaceDmg + immediateHandBurn < foeLife` 时直接跳过，或在自博弈/重分析模式把 `nodesLeft` 上限降至 96–128）。

#### [P1] 3.2 修复 `OpponentRosterBelief.IncrementalFilter` 粒子坍缩后的 4×–16× 粒子重放风暴
- **位置**：`tools/decksearch/Omega/OpponentRosterBelief.cs:222-244, 275-296`；`tools/decksearch/Omega/GumbelSearchPilot.cs:2590-2631`
- **问题**：增量更新无法前瞻未来明牌，一旦对手 6 费打出 1 费就上手的牌导致粒子坍缩，重放逻辑直接从 `minAttempt = 1` 起跳（4× 粒子 = 128，最高 16× = 512），且在开启行动证据时要对每个粒子×每个历史动作跑神经网络前向。
- **方案**：首次全历史带前瞻（lookahead）重放先从 `minAttempt = 0`（标准 32 粒子）开始——因为有了已明牌的前瞻约束，32 粒子本身就能通过，仅在 `attempt == 0` 仍失败时再升级粒子数。

#### [P2] 3.3 敌方公共哈希补齐费用/增幅信息 + 放弃叶节点完整回滚 `Availability`
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:691-699, 1397-1408`
- **方案**：`ComputePublicOpponentNodeHash` 将己方手牌的 `EffectiveCost`/`Spellboost`/`FuseCount` 纳入哈希，避免不同费用态混用同一信息集节点；叶节点异常丢弃时遍历 `availabilityUpdates` 完整递减计数。

---

### 维度 4：联赛生态与防遗忘机制（当前 7.6 → 满分 10.0）

#### [P1] 4.1 晋升回滚时隔离未筛查快照，防止被拒权重污染 `snapshot_pts`、PFSP 与最终蒸馏
- **位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:670-685, 767-795`
- **问题**：在 `promotion_every = 4` 的中间轮（如第 2 轮，`status == "scheduled-later"`），代码提前把未筛查的 `next_pt` / `otraj_path` 写入了 `league`、`snapshot_pts` 和 `all_otrajs`。一旦第 4 轮晋升门禁拒绝并回滚，这些未通过验证的退化快照仍留在 `snapshot_pts` 中，最终快照池集成蒸馏反而会去蒸馏退化权重！此外若在筛查轮发生回滚，同一权重可能被重复注册并重复塞进 `snapshot_pts`。
- **方案**：在两次晋升门禁之间用 `pending_snapshots` / `pending_otrajs` 暂存；门禁通过时按 `os.path.realpath` 去重提交，门禁拒绝时直接清空暂存列表。

#### [P1] 4.2 `overlap_rollout` 在 `insufficient-precision` 时不要误杀预采进程
- **位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:634-654, 665`
- **问题**：`L665` 在 `insufficient-precision` 时选择接受候选模型继续训练，但 `L634` 只在 `("passed", "screened-nonreject")` 时保留并行预采的下一轮轨迹，导致 `insufficient-precision` 时白白杀掉并删除了已经跑完一大半的预采进程，下一轮重新从头采集。
- **方案**：将 `L634` 的保留条件改为 `in ("passed", "screened-nonreject", "insufficient-precision")`。

#### [P1] 4.3 残局前缀池跨轮持久化过滤掉已损坏/失效前缀
- **位置**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:461-494, 856-869`；`tools/decksearch/Omega/OmegaCloseStatePool.cs:189-222`
- **问题**：`LazyRestore` 失败的前缀只从内存 `_ring` 移除，没有从 `carriedPrefixes` 移除，写出到 `closePoolPath` 后会在接下来 3 轮里反复被加载、反复重放失败。
- **方案**：记录失败的 `CaptureSeed` 集合（或持久化时直接导出 `closePool` 中仍存活的前缀），彻底杜绝坏前缀跨轮循环。

---

### 维度 5：特征工程与跨语言契约（当前 8.9 → 满分 10.0）

#### [P1] 5.1 修复 `_export_rnet` 漏写 `zero_shot_mask` 到 `meta` 令牌位
- **位置**：`tools/reshadow_omega/omega_core.py:1232-1259`
- **问题**：PyTorch `encode_state`（`L963-966`）会将 `zero_shot_mask` 排除出对手信念的 `constructible_mask`，但 `_export_rnet` 在打包每个卡的 `meta` 字节（`0x80` 非构筑位）时只检查了 `card_is_token`，没检查 `zero_shot_mask`，导致导出后的 `.rnet` 在 CPU SIMD 推理时与 CUDA 守护进程的信念输出产生静默偏差。
- **方案**：在 `_export_rnet` 的 `L1254-1258` 中，当 `zero_shot_mask is not None` 时将 `bool(tok_np[c_i]) or bool(zs_np[c_i])` 一并置入 `0x80` 位。

#### [P1] 5.2 宽 `PendingChoice`（>8 个牌库/墓地检索候选）保留溢出候选的 AST 卡牌嵌入
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs:803, 980-985, 1004-1015, 1673`
- **问题**：`EncodePendingChoice` 最多只给候选卡预留 8 个实体槽位；当检索 15–30 张卡的牌库或大墓地时，第 9 张起的溢出候选 `dstTok = 0`，被 `ActionSetBlock` 替换成 `null_dst`，丢失全部 AST 语义，仅靠费用/攻血区分，导致同身材异能卡完全不可分辨。
- **方案**：当 `distinctCandidates.Count > 8` 时，动态压缩低优先级的历史事件槽（`zoneCode 11/12`），将候选实体预留上限提升至 `Math.Min(24, distinctCandidates.Count)`（同步放宽 `L1673` 的 `reserveSlots` 上限）。

#### [P2] 5.3 小特征打磨（不破契约即可做）
1. `EncodeMainPhaseCore`（`OmegaEncoder.cs:404-406, 444-446`）：`handCosts[hi]` 优先使用已算好的 `handPresentation[hi].Cost`（覆盖激奏/结晶费用），避免低估 `morePlayable` 与 `UseExtraPp` 解锁收益。
2. `EncodePendingChoice`（`OmegaEncoder.cs:848-852`）：将 `(Kind, MinSelect, MaxSelect)` 同时（或改为）写入 Token 0 的空闲槽位，使 AdaLN `cond_proj` 能直接感知抉择类型与选卡数量上下界。

---

### 维度 6：训练与采样吞吐效率（当前 7.5 → 满分 10.0）

> 这是最容易立竿见影把单日迭代轮数翻倍的维度，全部属于纯工程加速、不改数学定义。

#### [P1] 6.1 C# 采集与评估全面切换动态工作窃取 + 消除 DAgger 无效学生推理
- **位置**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs:1498-1521, 1636, 2029, 2451`
- **问题**：
  1. Stage 5 自博弈（`L2029`）、战术演练（`L1636`）、配对评估（`L2451`）仍使用静态跨步 `for (int g = w; g < games; g += workers)`，不仅对局时长方差大导致尾部长尾 worker 饿死 GPU 批处理，还与 `episode % 20` / `i % 5` 发生模别名，把最慢的教师局和 `kind == 4` 演练集中砸在少数核上。
  2. `DaggerInteractiveAgent.ChooseActionIndexAsync`（`L1498`）无条件先跑学生网络 GPU 推理，再掷骰子决定是否采用学生动作（`L1514`），白白浪费 35%–45% 的 GPU 推理调用。
- **方案**：
  1. 三处静态循环全部改为 `Interlocked.Increment(ref nextIdx)` 动态任务队列（与已改好的 BC/DAgger 对齐）。
  2. DAgger 先按 `stepSeed` 计算 `takeStudent`，仅当 `takeStudent == true` 时调用 `_student.ChooseActionIndexAsync`（随机流与行为 100% 等价）。

#### [P1] 6.2 `CudaTcpBatchClient` 批提交合并 + 修复 `GatherBatchesAsync` 提前跳出 Bug
- **位置**：`tools/decksearch/Omega/OmegaInference.cs:1976-1983, 2005-2006, 2089-2098`
- **问题**：对于搜索最常见的 8–64 规模波次（`batch.Count <= maxBatch/2`），`SubmitBatchAsync` 会把整批拆成几十个独立的 `SubmitAsync` 任务（逐个分配 `TaskCompletionSource`、逐个抢信号量、逐个进 Channel 并触发 250µs SpinWait）；同时 `GatherBatchesAsync` 在任一桶满时把 `earliestDeadline = 0`（`L2095`），导致循环在读完 8 条后立即跳出，无法继续排空队列中的其他就绪请求。
- **方案**：将小/中批作为单个 batch slice 直接入队合并，消除逐元素 `TaskCompletionSource` 与信号量争用；`L2095` 改为重新计算剩余桶的最早截止时间而非置 `0`。

#### [P1] 6.3 消除 PPO 冲刺循环中的“重复前向 + 非锁页小张量搬运 + 缺失列缓存”
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:501-507, 749-785, 1022-1083, 1588-1672, 1959-1972, 2487-2510`；`tools/reshadow_omega/run_v2_ppo_sprint.py:543-591`
- **问题**：
  1. `ppo_train_epoch` 内 `pol_is_weight_all[idx]`、`public_wdl_targets[idx]`、`priv_wdl_targets[idx]`、`free` 每批从非锁页 CPU 内存向 GPU 传输，在 Windows WDDM 上造成同步 staging 停顿。
  2. `run_v2_ppo_sprint.py` 没向 PPO manifest 传 `columnarCacheDir`，且 `distill_snapshot_pool.py` 每次从头重读所有 `.otraj`；`verify_ppo_ratio_unity`、`compute_ema_td_lambda_wdl`、post-train `valueTurnBuckets` 各自做同步 `.cpu()` 的全量前向。
- **方案**：
  1. 把 `pol_is_weight_all`、`public_wdl_targets`、`priv_wdl_targets`、`free_mask` 在 epoch 开始前一次性 `.to(device)`（总计仅几百 KB），批内直接 GPU 索引。
  2. 在 `run_v2_ppo_sprint.py` 中传入持久化 `columnarCacheDir`；将 `verify_ppo_ratio_unity` 的 `ratios`/`log_ratios` 留在 GPU 累积，循环结束后一次性 `.cpu()`；将 GAE 分组改为 `np.lexsort` 向量化并复用 public/privileged 两条基线的分组结果。

#### [P1] 6.4 课程列式缓存按单个 `.otraj` 粒度缓存 + 消除逐局 Windows mmap 震荡
- **位置**：`tools/reshadow_omega/training_columns.py:234-308, 409, 610`
- **问题**：当前缓存指纹哈希整个 `split_sources` 列表，导致 4-BC → 4-DAgger → Stage 5 Gen 1/2/3 每加一个分片就 100% 缓存未命中并全量重建（一轮完整课程重建 7 次，每次读原文件 3 遍），且 `L274` 按**每个 episode** 打开/关闭一次 `np.memmap`（Windows 上数千次 `CreateFileMapping` 系统调用）；`L409, L610` 的 `np.take` 漏了 `mode="clip"` 导致每列每批额外分配临时缓冲区。
- **方案**：
  1. `L409` 和 `L610` 立刻补上 `mode="clip"`（1 行改动）。
  2. 每个源文件只打开一次 `np.memmap`（或顺序缓冲读）而非按 episode 打开。
  3. 将列式缓存按单个 `.otraj` 文件粒度缓存（因为 train/val 切分本身由每局 `group_key` 确定性决定），新增分片时直接零拷贝拼接已有分片缓存，并跳过 `verify_cache=False` 时的 34 个 `.npy` 重复 SHA-256 校验。

#### [P2] 6.5 跨轮常驻进程与 CUDA 守护进程微优化（首轮基线后再做）
1. `serve_cuda_daemon`（`omega_core.py:1708-1712, 2163`）：在 `staging_slots` 中预分配可复用 `torch.cuda.Event()` 替代每块新建销毁；将 11–12 个小 H2D 拷贝打包为 1–2 个连续锁页大块，显著降低 Windows WDDM 提交开销。
2. PPO 冲刺跨轮常驻化：用持久化 CUDA 推理守护进程 + 权重热重载 IPC 替代每轮冷启动 Python/CUDA 与重复解析 `ast_bank` JSON（在每轮 256 局短冲刺中可省下 15%–30% 墙钟时间）。
3. `score_actions`（`omega_core.py:1169-1175`）：在训练态与非 CUDA Graph 的宽动作路径，当 `not has_materials.any()` 时跳过 `[B, A, 64] @ [B, 64, D]` 融合素材矩阵乘。

---

### 维度 7：课程训练与数值稳定性（当前 8.3 → 满分 10.0）

#### [P1] 7.1 修复 FP16 `GradScaler` 与 `_zero_heldout_grad()` 的调用顺序隐患
- **位置**：`tools/reshadow_omega/train_omega.py:806-824`
- **问题**：`_zero_heldout_grad()` 在 `scaler.unscale_(part)` **之后**调用。若留出卡梯度里出现非有限值，`scaler.unscale_(adam)` 会把 AdamW 标为 `found_inf=1`，随后 `_zero_heldout_grad()` 把该非有限值清零，导致 `clip_grad_norm_` 认为全员有限（`stepped=True`），最终 `scaler.step(muon)` 执行更新而 `scaler.step(adam)` 跳过更新，造成模型半更新分裂。
- **方案**：将 `_zero_heldout_grad()` 移至 `scaler.unscale_(part)` **之前**执行，并在任一优化器分片检测到 `found_inf` 时同步阻断所有分片与 EMA 更新。

#### [P1] 7.2 修复 `Replay-BC` 破坏双缓冲预取与宽动作分桶
- **位置**：`tools/reshadow_omega/train_omega.py:631-665`
- **问题**：Stage 5 Gen 2+ 启用 `replay_bc_fraction = 0.15`（每批 38 行）时，`bc_train` 未进入 `DoubleBufferedBatches`，在主线程同步调用 `replay_transfer.synchronize()` + 17 次 `np.take` + 17 次 `torch.cat`；更致命的是 `L631` 从 `replay_pages.heads` 混合抽样，哪怕只有 1% 宽动作样本，也会让约 32% 的单页批被拖宽到 `width >= 2`（`ActionSetBlock` 计算量暴涨 4× 并放弃已预取的 GPU 动作列）。
- **方案**：单页主批只从 `replay_pages.single` 抽回放样本（宽动作主批从 `replay_pages.wide_heads` 抽），并将 `bc_train` 采样纳入 `DoubleBufferedBatches` 后台线程预取。

#### [P2] 7.3 细节卫生修复
- `train_omega.py:859-864`：中段保存条件补上 `if stepped and (... (args.stop_after_steps > 0 and ...))`，避免第 0 批或 NaN 跳过批触发无意义的 `atomic_save + fsync`。
- `OmegaTrainingPipeline.cs:335-351`（`RunCleanStage5Refinement`）：与 `RunFullCurriculum` 对齐，把 `bootTrajPath` 移至 `--replay-bc-file 0.15` 并补上 `--kl-lr-target 0.08`，避免 >85% 旧教师数据稀释精炼阶段的自博弈轨迹。
- `OmegaTrainingPipeline.cs:232, 499, 645`：多 worker `LoadPool` 改为 `Parallel.For` 并行加载，缩短冷启动等待。

---

## 五、推荐执行路线（严格控范围，不拖延开训）

| 阶段 | 包含项 | 预计工时 | 收益 |
|---|---|---|---|
| **立刻修完即开训（P0 必做）** | **P0-1**（PPO `actor_stopped` LR 塌缩）、**P0-2**（`OmegaHistoryPilot` 回合视野补全 + 查表去重编码 + 波次批推理）、**P0-3**（Exploiter Paired-t 门禁）、**P0-4**（`OverrideDeckPosterior` 不踢出 CUDA）、**P0-5**（课程训练去掉每步 `.item()` + 修复宽动作演练 0.06 毒标签） | 1.5 – 2.5 小时 | 消除 5 个会直接打崩学习率、废掉 Exploiter、压低搜索棋力和腰斩 GPU 利用率的硬伤，**修完直接开训** |
| **顺手可做（高 ROI P1，≤1 小时）** | **1.1**（AST 静态 pad 缓存去同步）、**1.2**（FP16/BF16 dtype）、**4.1/4.2**（回滚隔离快照 + 不误杀 `overlap_rollout`）、**5.1**（`_export_rnet` `zero_shot_mask`）、**6.1**（动态工作窃取 + DAgger 去冗余推理）、**6.3**（PPO 锁页/常驻 GPU 小张量 + 启列缓存）、**6.4**（`np.take` `mode="clip"`）、**7.1**（`_zero_heldout_grad` 移至 `unscale_` 前） | 1 – 1.5 小时 | 训练与采集综合吞吐提升 **1.5×–2.5×**，杜绝回滚脏快照与 CPU/CUDA 信念漂移 |
| **首轮基线后再评估（其余 P1 & P2）** | 1.4（AST 按层偏置 / ActionSet 共享端点偏置）、2.3（温度熵缩放）、3.1/3.2（Gumbel 斩杀剪枝 / 粒子回放优化）、5.2（宽 PendingChoice 槽位扩容）、6.2/6.5（TCP 批对象合并 / 跨轮常驻守护进程） | 按首轮日志瓶颈按需投入 | 向各维度 `10/10` 逼近，避免在没有首轮实测曲线前过度工程化 |

---

## 六、全量实施与验证记录（P0 + P1 + P2 已全部落地）

所有 P0、P1 及 P2 项均已完成代码实施并通过端到端验证：

1. **神经网络、优化器与 CUDA 守护进程**（`omega_core.py`、`omega_optim.py`）：
   - `SymbolicAstEncoder` 预缓存 `ast_all_padded` / `ast_safe_pad` / `_has_all_padded`，消除每步 GPU-CPU 同步；新增按层树偏置缩放 `deep_tree_bias_scale` 与元数据根双向偏置 `meta_root_bias`（离线烘焙零推理开销），并绕过 PyTorch CPU eval 态 `TransformerEncoderLayer` 3D mask 快速路径 NaN 缺陷。
   - `ActionSetBlock` 新增 4 关系（`same_src` / `same_dst` / `same_kind` / `src_is_dst`）16 项 LUT 动作对偏置 `action_rel_bias`，同步扩展 `RNETv219` 扩展位 `RNET_ACTION_REL_FLAG = 16` 与 C# `NativeSimdInferencer`（向后兼容旧 RNET）。
   - 修复裸 FP16/BF16 matmul dtype 失配、`_export_rnet` `zero_shot_mask` `meta` 位同步、`belief_slot_loss` `(slot_probs + 1e-12).log()` 防零梯度死区、宽动作 eager 融合素材矩阵乘跳过、`HybridMuonAdamW` `bel_ctx_out.` 豁免与 `set_lr_scale` 权重衰减配平、`ModelEma.update` buffer 同步与 GPU 无分支 `valid` 守卫。
   - CUDA 守护进程新增 `OMG8` (`0x4F4D4738`) 协议原生支持 `override_deck_posterior`，按设备独立计算 `amp_dtype`，并在 `staging_slots` 预分配可复用 `torch.cuda.Event()`。
2. **在线 PPO、重分析、Exploiter、冲刺与蒸馏**（`train_policy_ppo.py`、`search_reanalysis.py`、`train_exploiter.py`、`run_v2_ppo_sprint.py`、`distill_snapshot_pool.py`）：
   - 修复 `actor_stopped` 冻结 `ema_kl_val` 导致 `kl_lr_scale` 塌缩至 `0.01` 并跨轮锁死，改为触发 `target_kl` 立即 `break` 且用独立 `batch_idx` 调度搜索批与 AST 一致性。
   - `train_exploiter.py` 改为按配对块计算单侧 95% Paired-t 下界，解除默认 64 局下要求 >87% 胜率的死锁。
   - SPO `ratio_clamp` 放宽至 `3.0`；GAE 向量化（`np.lexsort` 并跨基线复用）且从归一化中排除强制单动作步；熵梯度乘采样温度 $T$；搜索重分析透传 `mask_mulligan_heuristics` 并做步数均匀缩放；`ast_consistency` 按 `ordinary_width` 切片；小张量每 epoch 一次性驻留 GPU、`verify_ppo_ratio_unity` GPU 侧累积。
   - `run_v2_ppo_sprint.py` 引入 `pending_snapshots` / `pending_otrajs` 在回滚时隔离未筛查快照、开启 `columnarCacheDir`、在 `insufficient-precision` 保留 `overlap_rollout` 预采。
3. **课程训练与列式缓存**（`train_omega.py`、`training_columns.py`）：
   - 消除课程训练每步 `.item()` 同步（FP16 跨优化器分片 GPU 侧同步 `found_inf` + BF16 GPU 侧无分支清零非有限梯度与 `ModelEma` 守卫），`_zero_heldout_grad` 移至 `scaler.unscale_` 之前。
   - `Replay-BC` 按单页/宽页分桶纯净抽样；中段保存补齐 `stepped` 与 `stop_after_steps > 0` 守卫；修复 `trainOutcomeRows` / `trainPolicyRows` 统计口径。
   - `training_columns.py` 每个源文件复用单个 `mmap.mmap` 消除逐局 Windows 映射震荡，并补全 `np.take(..., mode="clip")`。
4. **C# 编码器、推理/IPC、采集器、搜索驾驶员与课程管线**（`OmegaEncoder.cs`、`OmegaInference.cs`、`OmegaHistoryPilot.cs`、`GumbelSearchPilot.cs`、`OpponentRosterBelief.cs`、`OmegaOnPolicyTrajectory.cs`、`OmegaTrainingPipeline.cs`）：
   - `OmegaHistoryPilot` 叶展开补齐己方回合批量收尾（`CompleteOwnTurnTailsAsync`）+ 敌方反打视野；己方子节点查表改用轻量 `ComputeFastViewerNodeHash` 消除冗余全量编码；补齐 `ComputePublicOpponentNodeHash` 手牌费用/增幅/融合特征与异常叶 `Availability` 回滚。
   - `ManagedCudaInferencer` 与 `CudaTcpBatchClient` 打通 `OMG8` 协议不再将 `OverrideDeckPosterior` 踢回 CPU SIMD；修复 `GatherBatchesAsync` `earliestDeadline` 提前跳出并降低批拆分开销。
   - `GumbelSearchPilot` 批量化 `pickCandidates` 估值并收紧高血量非终盘精确斩杀 BFS 上限；`OpponentRosterBelief` 全历史前瞻重放从 `minAttempt: 0` 起步。
   - `OmegaEncoder` 宽 `PendingChoice` 预留槽位扩容至 24，`handCosts` 计入激奏/结晶费用；`OmegaOnPolicyTrajectory` 持久化过滤失效残局前缀。
   - `OmegaTrainingPipeline` 修复宽动作战术演练 `EncodeFullMainPhase` 与越界守卫；Stage 5 自博弈、战术演练、配对评估全部改为 `Interlocked` 动态工作窃取；DAgger 先判 `takeStudent` 再调学生推理；`RunCleanStage5Refinement` 对齐 `--replay-bc-file` 与 `--kl-lr-target`；多 worker `LoadPool` 并行化。

### 验证结果
- **Python 单元测试**：`python -m unittest discover -s tools/reshadow_omega -v` → **114 项（112 通过，2 项 Linux 专属跳过，0 失败）**。
- **C# Release 构建**：`dotnet build tools/decksearch/DeckSearch.csproj -c Release` → **0 错误**。
- **C# Omega 契约自检**：`--omega-contract-test` → **通过（11s）**。
- **Stage 3 GPU/SIMD 跨语言数值对照**：`--stage3-test` → **通过**，共享内存 CUDA FP32 与 C# AVX2 SIMD（含新 `action_rel_bias` 与 `RNETv219` 扩展位）最大偏差 **`3.576 × 10⁻⁷`**（远小于 `1e-4` 门槛），FP16 批推理吞吐 **`5,389 局面/秒`**。

