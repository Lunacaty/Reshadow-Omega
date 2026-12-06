# 264 · Reshadow-Omega 强化学习系统多维度代码审阅、评分与满分重构方案

> **审阅范围**：基于当前源码（Omega V5 / `RNETv220` / `OTRAJ008–009`）独立审阅 Python 训练/模型/优化器/联赛栈（`tools/reshadow_omega/`）与 C# 编码/搜索/采集/推理栈（`tools/decksearch/Omega/`），并在完稿后与近 8 篇历史审阅文档（`256`–`263`）逐项交叉核对、拦截全部反复横跳风险。  
> **审阅立场**：
> 1. 既有权重与旧契约均未取得理想棋力，**完全无需向后兼容**；
> 2. 聚焦**训练效果（收敛上限与稳定性）、端到端训练吞吐（GPU/CPU 利用率）与拖累训练的硬 BUG**（特别是近期 262/263 实施引入的新回归）；
> 3. **严禁堆砌**训练成功后才需要的校验、历史档案、元数据审计、多版本兼容层，**明确取舍与瘦身边界**，避免无限期推迟正式开训。

---

## 一、多维度评分总览（当前基线 vs 满分目标）

| 评估维度 | 当前评分 | 扣分核心症结（代码实证） | 达到 10/10 的关键抓手 |
|---|---:|---|---|
| **1. 神经网络架构与表达能力** | **7.8 / 10** | `ActionSetBlock` 5-bit 关系键对敌方主战者目标不对称误触发（263 回归）；`wdl_deck_dropout` 对非主阶段错误放大 `1.538×`（263 回归）；`belief_slot_loss` 与 `encode_state` 训练期候选掩码失配可触发 `1e9` 零梯度尖峰；`V2TransformerBlock` 缺全 padding 保护与深度残差缩放；`SymbolicAstEncoder` 静态表用 `int64` 浪费 8× 显存 | 向前修复 3 处前向/掩码 BUG，补齐主干深度残差初始化与全 pad 保护，将静态 AST 查表压缩为 `uint8`/`int16` |
| **2. 状态编码与搜索算法质量** | **7.2 / 10** | `EvaluateFaceThreat` 未调用 `EffectiveFaceDamage`（263 注释声称已修但实际漏改）导致假斩杀特征；精确斩杀搜索漏扫 `own.ExArea`（同时影响 `OmegaHistoryPilot`）；`HasLeaderDamageProtection` 将增伤光环误判为减伤；对手暗手来源 `Generated`/`TutoredFromDeck` 折叠；历史树节点哈希漏混状态导致动作键碰撞 | 补齐 `EffectiveFaceDamage` 与 `ExArea` 斩杀上界；修正护盾/光环与对手暗手来源编码；补全历史树哈希键；彻底收口至 `OmegaHistoryPilot` |
| **3. 课程学习与离线蒸馏逻辑** | **6.6 / 10** | **`RunLearner` 硬编码 `--d-model 192 --n-heads 6 --n-layers 4` 悄悄覆盖 V5 的 256d/8h/6L 默认规格**；Stage 5 仍用将退役的 Gumbel 采集却用 History 搜索评估；R-NaD 锚点 KL 存在 `wdl_deck_dropout` 0.35 vs 0.0 常数偏置且全程关闭 `id_dropout`；Gen-1 新自博弈数据被 80% 旧数据稀释 + EMA 0.995 滞后锁死权重；蒸馏在空对手手牌下 `reshape` 崩溃且多教师同时常驻 GPU | 删除 192d 硬编码；Stage 5 统一迁至 `OmegaHistoryPilot`；修复 R-NaD dropout 对称性与自适应 EMA；修复蒸馏崩溃与流式多教师加载 |
| **4. 在线 RL（SPO/PPO）与联赛动态** | **6.2 / 10** | **CUDA 下 `train_policy_ppo.py` 单页结构化决策路径存在确定性 CPU/CUDA 设备不匹配崩溃（263 回归）**；`gae_free_mask` 漏算 `page_count > 1`；263 宽动作分块交错排布的尾部短块错位把宽行混回普通批；minibatch 加权重居中引入每批 `.sum() > 1.0` CUDA 同步；PFSP 前 4–7 轮退化；Exploiter 后评估漏传 `zeroShotIndices` 且 64 局样本下门禁功效不足 | 立即修复 `single_rows_dev` 崩溃与 `gae_free_mask`；向前修尾部短块对齐与无分支加权居中；补全 PFSP 冷启动与 Exploiter 残局续局/评估功效 |
| **5. 端到端训练与推理吞吐效率** | **5.8 / 10** | **`CudaTcpBatchClient` `BatchGroup` 小批次路径存在多许可信号量死锁 + 取消时 `NullReferenceException`（263 回归）**；`ModelEma.update` 每步拷贝 65–130MB 不可变 `int64` AST 缓冲；`train_policy_ppo.py` 单轮跑 5–6 次全量前向；列缓存 4 遍读盘与 3 遍哈希；`Lazy<CloseStateSnapshot>` 同步重放阻塞 ThreadPool | 向前修复 `BatchGroup` 死锁与 NRE；`ModelEma` 共享静态 AST 缓冲（严守 261 NaN-safe 红线）；合并 PPO 冗余前向与缓存冻结 `ema_logp`；按单文件分片列缓存 |
| **6. 数值稳定性与优化器工艺** | **7.8 / 10** | `serve_cuda_daemon` 多块 `OMG8` 共享内存漏清 `override_arr` 引发 `BufferError`；`Muon.step()` 在 BF16 非有限梯度步上仍以陈旧动量满幅更新；`configure_rule_ablation(shuffled)` 破坏 `_bucket_idx_*` 分桶缓冲 | 补齐守护进程 `override_arr=None`、`configure_rule_ablation` 重建缓存；保留 259/262 `is_finite.item()` 直至 `Muon`/`AdamW` 双端实现 GPU 真跳过 |
| **7. 系统简洁度与开训就绪度** | **5.5 / 10** | `RunFullCurriculum` 评估局数（1,344 局）是 Stage 5 训练局数（840 局）的 1.6 倍；`run_v2_ppo_sprint.py` 35% 局数消耗在低功效晋升筛查与固定终末仪式；`OmegaTrainingPipeline.cs` 存在 3 份漂移的复制粘贴管线；`train_policy_ppo.py` 2,721 行塞满旧格式死代码与每轮全量校验仪式 | 新增 `OMEGA_FAST_BOOTSTRAP=1` 跳过重型评估与终末仪式，删除 2 份冗余管线与 `OTRAJ004–007` 死代码，将全量审计降频为首轮执行 |
| **综合加权总分** | **6.7 / 10** | **当前存在 7 处会直接阻断/污染 V5 CUDA 正式开训的 P0 硬伤（其中 5 处为 262/263 实施引入的新回归），以及 ~2–3× 的可回收吞吐浪费** | 按下方 **P0 → P1 → 瘦身** 顺序落地后可达到 **9.5–10 / 10** 并立即开训 |

---

## 二、P0 级必修复阻断项（不修禁止开训）

> 以下 9 项均为**直接崩溃、死锁、规格降级或严重污染训练信号**的硬 BUG，修复代码量极小且 100% 向前演进（零回退）。

### P0-1：`train_policy_ppo.py` CUDA 下单页 Mulligan/PendingChoice 确定性崩溃（263 新回归）
- **代码定位**：`tools/reshadow_omega/train_policy_ppo.py:1544-1583`（`ppo_train_epoch`）
- **根因**：263 §6.1.6 将 `selection_order` 的 `nonzero` 移至 GPU，在第 1547 行创建了 `single_rows_dev = single_rows.to(device, non_blocking=use_amp)`，但第 **1566、1568、1569、1570、1576、1579、1581** 行仍误用 CPU 端的 `single_rows` 传入 CUDA 的 `index_copy`、张量索引与 `torch.cat`。只要 CUDA 训练批次包含任意单页换牌或抉择行，立即抛出 `RuntimeError: Expected all tensors to be on the same device`。
- **具体方案**：保留 263 的 GPU 路径，将第 1566、1568、1569、1570、1576、1579、1581 行的 `single_rows` 全部替换为 `single_rows_dev`（仅保留第 1562 行 `len(single_rows)` 作为标量长度）。

### P0-2：`CudaTcpBatchClient` `BatchGroup` 多许可死锁 + 取消时 `NullReferenceException`（263 新回归）
- **代码定位**：`tools/decksearch/Omega/OmegaInference.cs:1893-1917`（`SubmitBatchAsync`）与 `:2132-2138`（`GatherBatchesAsync`）
- **根因**：263 §6.2.2 引入 `BatchGroup` 消除小批拆散开销，但遗漏两处防护：
  1. 小批次路径在 `for` 循环中逐个 `await _admission.WaitAsync()` 获取 `count` 个许可，**未先获取 `_bulkAdmission`**（大块路径第 1937 行有 `_bulkAdmission`），高并发下多协程互持部分许可可形成永久死锁；
  2. `BatchGroup` 请求中 `request.Tcs` 为 `null`（`:1909`），但 `GatherBatchesAsync` 的 `finally` 块（`:2136-2137`）无条件调用 `request.Tcs.TrySetCanceled()`，取消或销毁时抛出 `NullReferenceException`。
- **具体方案（保留 `BatchGroup`，向前补漏）**：
  1. 在小批次路径的 `for (; acquired < count; ...)` 外包裹 `await _bulkAdmission.WaitAsync(_cts.Token)` 与 `finally { _bulkAdmission.Release(); }`；
  2. 清理块改为 `if (request.Group != null) request.Group.Tcs.TrySetCanceled(); else request.Tcs?.TrySetCanceled();`。

### P0-3：`OmegaTrainingPipeline.RunLearner` 硬编码 192d/6h/4L 覆盖 V5 架构
- **代码定位**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs:109-110`
- **根因**：`if (!arguments.Contains("--init-ckpt")) arguments.AddRange(["--d-model", "192", "--n-heads", "6", "--n-layers", "4"]);` 在从零启动 `--train-omega` 时悄悄将 V5 默认的 `256d / 8 heads / 6 layers` 降格回旧版 192d 4 层小模型。
- **具体方案**：删除第 109–110 行硬编码，直接沿用 `train_omega.py` / `omega_core.py` 的 `DEFAULT_D_MODEL=256, DEFAULT_N_HEADS=8, DEFAULT_N_LAYERS=6`（如需调参，改为可选读取 `OMEGA_D_MODEL / OMEGA_N_HEADS / OMEGA_N_LAYERS` 环境变量）。

### P0-4：`ActionSetBlock.compute_relation_key` 主战者目标不对称误触发（263 新回归）
- **代码定位**：`tools/reshadow_omega/omega_core.py:496-510`（同步检查 C# `OmegaInference.cs` 对应实现）
- **根因**：263 §3.3.3 让 `dst_pos = (act_dst > 0) | explicit_dst` 以支持主战者目标（`act_dst==0, explicit_dst==True`），但 Bit 1（`same_dst`）与 Bit 4（`dst_i == src_j`）只检查了左端点 `dst_pos[i]`，未检查右端点 `dst_pos[j]` / `src_pos[j]`。导致“攻击敌方主战者”与无目标的“结束回合”（`act_dst==0, act_src==0`）在 `(i, j)` 方向上不对称误匹配。
- **具体方案**：两端点均必须校验有效性（Python 与 C# 同步修改）：
  - Bit 1：`dst_pos[:, :, None] & dst_pos[:, None, :] & (act_dst[:, :, None] == act_dst[:, None, :])`
  - Bit 3：`src_pos[:, :, None] & dst_pos[:, None, :] & (act_src[:, :, None] == act_dst[:, None, :])`
  - Bit 4：`dst_pos[:, :, None] & src_pos[:, None, :] & (act_dst[:, :, None] == act_src[:, None, :])`

### P0-5：`OmegaEncoder.EvaluateFaceThreat` 未调用 `EffectiveFaceDamage`（263 未完修复）
- **代码定位**：`tools/decksearch/Omega/OmegaEncoder.cs:272-318, 438-446, 1515-1521`
- **根因**：第 442 行注释写明 `263.md 3.5：totalVisibleFaceDmg 已过 EffectiveFaceDamage 修正` 并据此放开了 `teamHasImmediateFaceLethal` 判定；但 `EvaluateFaceThreat` 内部仍直接累加原始 `Attack/Life`，完全未调用 `EffectiveFaceDamage` 也未检查 `foeDamageBlocked`。面对限伤（`DamageCap`）或减伤/免疫主战者时，会持续注入虚假必杀特征与 `1.5f` 全局威胁度。
- **具体方案**：将 `EffectiveFaceDamage` 与 `foeDamageBlocked` 传入 `EvaluateFaceThreat`，对每次攻击伤害先过 `EffectiveFaceDamage(dmg, DamageSourceMask.Combat)` 再累加 `damage * swings`，免疫时直接返回 `0`；同步修正 `EncodeCommonTokens:1517-1520` 的 `feats[38]`。

### P0-6：`wdl_deck_dropout` 非目标阶段 `1.538×` 放大 + R-NaD 锚点不对称（263 新回归）
- **代码定位**：`tools/reshadow_omega/omega_core.py:1015-1018`；`tools/reshadow_omega/train_omega.py:721-730, 772-785`
- **根因**：
  1. 263 §3.4.1 将 `wdl_deck_dropout` 前移至主干前 `L1015-1017`（严禁退回主干后，因 6 层注意力会穿透），但实现时对 `entity_feats[:, 0, 24] >= 0.1`（换牌/抉择，丢弃概率为 0%）仍无条件除以 `1 - wdl_deck_dropout`（造成 `1.538×` 训练/推理分布偏移）；
  2. `train_omega.py:722` 为规避 R-NaD 噪声直接全程关闭 Stage 5 的 `id_dropout`，导致 `id_residual` 过拟合已见卡；同时学生端开 `wdl_deck_dropout=0.35` 而锚点端是 `0.0`，即使权重完全一致也产生常数虚假 KL 惩罚。
- **具体方案（尊重 261/263，绝不退回主干后）**：
  1. 若保留 `wdl_deck_dropout`，在 `L1015-1017` 仅对 `eligible = entity_feats[:, 0, 24] < 0.1` 的行应用 `1/(1-p)` 缩放，且在计算 R-NaD KL 时保证学生与锚点使用完全一致的 dropout 掩码（或直接按 263 §3.4.1 备选方案彻底移除 `wdl_deck_dropout` 以简化逻辑）；
  2. Stage 5 保留轻量 `id_dropout`（如 `0.15`），并在学生与锚点间对齐同一掩码或无 dropout 分支。

### P0-7：三处数值/运行时崩溃修复（`belief_slot_loss` / `OMG8` / 蒸馏空手牌）
- **代码定位**：
  - `tools/reshadow_omega/omega_core.py:1058-1063` vs `:700-732`
  - `tools/reshadow_omega/omega_core.py:2201-2203`
  - `tools/reshadow_omega/distill_snapshot_pool.py:169-175`
- **根因与向前修复**：
  1. **`belief_slot_loss` 训练期 `1e9` 零梯度尖峰（守住 260 推理对齐红线）**：260 BUG 1.6 为保证 `override_deck_posterior` 推理期 C#/Python 一致，在 `encode_state:1061` 加了 `& (deck_posterior > 0.0)`；但训练期若某张真实暗手卡 `sigmoid` 下溢为 0，会被置 `-1e9` 而 `belief_slot_loss` 仍视其合法，瞬间炸出 `1e9` 损失且无梯度。**修复**：仅在 `not training_mode or override_deck_posterior is not None` 时叠加 `deck_posterior > 0.0`，训练期 `reported_slot_logits` 仅按 `constructible_mask & (max_rem > 0)` 掩码。
  2. **`serve_cuda_daemon` 多块 `OMG8` `BufferError` 崩溃**：第 2201 行漏写 `override_arr = None`，导致 `OMG8` 大批次 `payload.release()` 抛出 `BufferError` 杀死客户端线程。**修复**：改为 `rows = arr = override_arr = None`。
  3. **蒸馏空对手手牌崩溃（262 紧凑 9 槽遗留）**：`distill_snapshot_pool.py:173` `masked_mean` 在对手 0 暗手时对 0 元素张量 `reshape(G, -1)` 抛出 `RuntimeError`。**修复**：入口加 `if values.numel() == 0: return values.new_zeros(())`。

### P0-8：`train_policy_ppo.py` `gae_free_mask` 漏算多页决策（263 压缩 GAE 后暴露）
- **代码定位**：`tools/reshadow_omega/train_policy_ppo.py:2366`
- **根因**：263 §4.2.1 将 `~gae_free_mask` 的强制单动作步从 GAE 链中压缩移除，但 `gae_free_mask = (t["action_count"] > 1)` 仅检查当前页动作数。若 65 个合法动作中选了第 2 页唯一动作（该页 `action_count == 1`），该决策会被误删出 GAE 链并赋 `adv = 0`。
- **具体方案**：改为 `gae_free_mask = (t["action_count"] > 1) | (t["page_count"] > 1)`（当存在 `page_count` 列时）。

### P0-9：精确斩杀搜索漏扫 `own.ExArea`（直接影响 `OmegaHistoryPilot`）
- **代码定位**：`tools/decksearch/Omega/GumbelSearchPilot.cs:1974-2096`（`TryFindExactEngineTerminalWinAsync`，为 `OmegaHistoryPilot` 复用）
- **根因**：可达性上界（`hasFreeEvo`、`ppRefillUpper`、`bypassBound`、`totalUpper`）扫描了 `Board`/`CrestArea`/`Hand`/`Deck`，但**完全漏扫 `own.ExArea`**，会错误剪枝依赖 EX 区疾驰/直伤/回费牌的斩杀线。
- **具体方案**：在 `TryFindExactEngineTerminalWinAsync` 的全部上界循环中补入 `own.ExArea`。（注：遵循 259/262/263 共识，**不再投入改造 `GumbelSearchPilot` 本身的多选逻辑**，统一将 Stage 5 迁至 `OmegaHistoryPilot` 即可消除双 Pilot 协议分裂。）

---

## 三、P1 级高回报改进方案（训练效果 + 2–3× 吞吐跃升）

### 3.1 吞吐与显存优化（消除 CPU/GPU 空转，严守数值防线）

1. **`ModelEma` 共享不可变 AST 缓冲 + `SymbolicAstEncoder` `uint8`/`int16` 8× 显存压缩**
   - **定位**：`omega_optim.py:279, 299-325`；`omega_core.py:128-129, 193, 217-218, 253-254`
   - **方案（严守 261/263 NaN-safe 红线）**：
     - `ReshadowOmegaModel` 没有任何 BatchNorm 可变缓冲，全部 buffer 均为静态 AST 查表（`tree_edge_type` + `tree_rel_depth` 在 `int64` 下占 **65–130+ MB**）。`ModelEma.__init__` 应与主模型**共享静态非浮点/AST buffer 引用**而非深拷贝，且 `update()` 跳过静态 buffer 拷贝（仅当模型存在可变浮点缓冲时按需同步）。
     - 将 `SymbolicAstEncoder` 的 `tree_edge_type` / `tree_rel_depth` / `depths` / `rel_pos_dist` 改为 `uint8`，`tok_ids` 改为 `int16`（AST 显存直降 **8×**），仅在 `_encode_ast_bucket` 切片后转 `.long()`。
     - **严守 261 §2.2 / 263 §6.1.5**：`ModelEma.update()` 的 GPU `valid` 分支**绝不退回裸 `_foreach_lerp_`**（`0.0 * NaN = NaN` 会毒化影子权重），保持 NaN-safe `torch.where` 或先 `nan_to_num` 再融合更新。

2. **安全降低每步 GPU→CPU 同步开销（严守 259/262 有限性防线）**
   - **`train_policy_ppo.py:1700, 1403-1409`**（263 §4.2.2 遗留同步）：将 `if action_weight.sum() > 1.0:` 改为无分支 `torch.where`（或在 epoch 前全局预计算加权均值，**不恢复 263 已删除的分阶段独立 z-score**）；`max_legal_col_cpu` 在 `train()` 中一次性预计算而非每 epoch 重算；`mask_mulligan_heuristics` 仅在批次确实包含换牌行时克隆 `act_feats`。
   - **`train_omega.py:850` 与 `Muon.step()`（严守 259/262/263）**：**不要在 `Muon.step()` 与 `AdamW` 具备 GPU 侧“真跳过动量+权重更新”前盲目删除 `is_finite.item()`**（实测确认 `Muon.step():101-107` 在非有限梯度步上清零 `g` 后仍会用陈旧动量走满步）。先修复 `Muon.step()` 非有限步动量跳过逻辑作为防线加固，再视实测吞吐决定是否移除 `.item()`。

3. **砍掉 `train_policy_ppo.py` 中的冗余全量前向（单轮 5–6 次 → 2–3 次）**
   - **合并 Pass 1 与 Pass 2**：`verify_ppo_ratio_unity`（`:2320`）传入 `value_tables=(initial_pub_values, initial_values)`，开启 `ema_td` 时直接复用该结果，**彻底省去 `compute_ema_td_lambda_wdl`（`:2506`）的整遍同步前向**。
   - **缓存迭代级冻结 `ema_logp`**：单轮 2-epoch 内冻结 EMA 锚点，Epoch 1 缓存 FP16 `ema_logp`（~2.5MB/2万行）供 Epoch 2 复用，**EMA 前向算力立省 50%**。
   - **首轮全检、后续抽检**：`verify_ppo_ratio_unity` 与 `audit_zero_shot_exposure` 仅在 Iter 1（或权重/牌表变更时）全量运行，后续迭代仅做 512 行抽检（基线估值仅跑 `encode_state` + `compute_privileged_wdl`，跳过 `score_actions`）。

4. **列缓存按单 `.otraj` 文件分片 + 预取管道复用（`training_columns.py`、`train_omega.py`）**
   - 以单个 `.otraj` 为粒度缓存列式分片，加载时按多文件索引视图拼接，彻底消除每次 Stage 5 新增轨迹导致的 4 遍读盘与 3 遍哈希，以及 `--replay-bc-file` 的双倍重复建表；
   - 默认跳过输出 `.npy` 的二次 SHA-256 哈希（仅 `--verify-cache` 时开启）；在 `write_online_columnar_cache` 补齐 `page_count <= 1` 的 $O(N)$ 快路径；
   - `DoubleBufferedBatches` 跨 epoch 复用 pinned buffer 与线程池，并将 `bc_indices` 采样移入预取线程；
   - 修复 Windows `msvcrt.locking` 10s 硬超时，改为带退避的 `LK_NBLCK` 循环。

5. **C# 采集与蒸馏显存微调**
   - `OmegaOnPolicyTrajectory.cs:478-492`：将残局前缀 `Lazy<CloseStateSnapshot>` 改为启动阶段并行异步预热（`Task.WhenAll` 限并发），消除开局 ThreadPool 阻塞导致的 GPU 批大小塌陷。
   - `OmegaTrainingPipeline.cs:642`：仅在 **CPU-SIMD 模式**下将默认 `OMEGA_WORKERS` 限制在 `Math.Clamp(ProcessorCount, 4, 32)`（**保留 259 §7.1.2 对 CUDA 模式的 64–128 高并发设定**，避免降低 GPU 合批吞吐）。
   - `distill_snapshot_pool.py:485-517`：改为逐个流式加载教师模型累加软目标（教师显存直降 $K\times$）；缓存 `target_slots` **使用 `bfloat16` 或 `float32`**（**严守 259/261/262 红线，绝不使用 `float16`**，防止 `< 6e-5` 暗知识尾部下溢）；补齐无 `selection_order` 单页换牌/抉择行的静默丢弃修复。

### 3.2 训练效果与收敛上限优化（算法、搜索与联赛）

1. **架构细节补强（零臃肿、纯提效）**
   - `V2TransformerBlock`（`omega_core.py:354, 358, 379-391`）：补齐全 padding 行保护（对齐 `ActionSetAttention` 的 `has_legal`），并对 `wo` / `ffn_down` 施加 `(2 * n_layers) ** -0.5` 深度残差初始化；`ast_pool_queries` 初始化 std 从 `0.02` 提至 `0.25` 避免 4 个池化 Query 初期塌缩为同一均值；
   - `configure_rule_ablation(..., mode="shuffled")`（`omega_core.py:1607-1610`）：移除 `_bucket_specs` 直接拷贝并调用 `encoder._refresh_pad_cache()`，修复规则消融分桶错位；
   - 评估移除 `encode_state:1080-1084` 中前后向均近乎空转的 `hard` STE 混合分支（省一次 `full_emb[top_id]` gather）；
   - （注：263 §3.4.4 刚为信念 `keep_bel` 引入 `1/(1-p)` 缩放，**不直接回退**；若首轮基线观察到信念校准训练/评估温度偏移，再做针对性消融。）

2. **Stage 5 统一迁至 `OmegaHistoryPilot` + 解除 Gen-1 稀释与 EMA 锁死**
   - 遵循 259/262/263 共识，将 Stage 5 自博弈统一迁至 `OmegaHistoryPilot`（彻底退役 `GumbelSearchPilot`）；对阵教师的 20% 对局中，若教师获胜则以教师动作为监督目标（DAgger 纠偏）而非监督学生败局；
   - Gen-1 将 `boot/dagger` 轨迹移入 `--replay-bc-file`（保留 257–262 共识的 10%–15% 防遗忘比例，消除 80% 旧数据淹没 280 局新数据）；
   - `train_omega.py` 的 EMA 衰减率随总步数自适应：`min(ema_decay, 1.0 - 4.0 / max(20, total_steps))`，防止短微调被 `0.995` 锁死；对齐 `valComposite` 与训练损失权重并真正实现 `--early-stop-patience 3`。

3. **修复在线 PPO 训练动态的 3 处遗留问题**
   - **宽动作分块交错排布的尾部错位（263 §6.1.4 新回归，`train_policy_ppo.py:1357-1368`）**：保留 263 的分块交错排布，但先打乱满 `batch_size` 整块、将单页与宽页各自不足 `batch_size` 的尾块固定置于末尾，避免尾块偏移把宽动作行混入普通批；
   - **搜索重分析不挤爆信任域（`train_policy_ppo.py:1810-1829, 2573`）**：`search_advice` 仅在 Epoch 1 施加（或按 `1/epochs` 缩放）；当 Epoch 1 触发 `actor_stopped` 时，保留 259/261/262 的 Critic-only 路线（配合 262 P0-3 完整主干/AST 隔离），不要在 `train():2573` 直接 `break` 丢弃 Epoch 2 的 Critic 更新；
   - **保持 256 `1/K` 决策等权与 259 `±1.5` `log_ratio` 截断**：不擅自放宽 `ratio_clamp` 或打破决策等权，在在线 RL 中可选评估对 `prior_log` 中的 `deck_posterior` 施加 `detach()` 防止策略梯度干扰信念校准。

4. **PFSP 与 Exploiter 补漏（严守 258/259/263 安全红线）**
   - **PFSP（`run_v2_ppo_sprint.py:453-464, 631-648`）**：池内不足 2 个已验证对手时，优先用已验证 Stage 4/5 权重预填或仅提供**严格不进 `snapshot_pts`、回滚即删**的临时槽位（严守 258/259 隔离原则）；对 `iter0` 胜率超过 75% 后取消每 3 轮强制 1/3 `iter0` 席位；修复 `insufficient-precision` 下 `prepared_rollout` 与 `league` 注册不同步的 BUG；对 `pfsp_league.py:244` 的自适应对阵权重做层级贝叶斯收缩（`prior_n = 8~12`）。
   - **Exploiter（`train_exploiter.py:64-72, 263-266`）**：**严守 256/258 `ci_low_95 > 0.0` Paired-t 门禁与 263 §7.2.2 `magnetKlCoef=0.02` 防回滚配置**；修复 CUDA `post_eval` 漏传 `zeroShotIndices` 的 BUG；开启残局续局（`closeFrac=0.25`）提升战术利用效率；当 64 局初筛胜率 `> 0.53` 但精度不足时追加 64 局复筛，使真实 56% 胜率的 Exploiter 能够可靠跨过 `ci_low_95 > 0.0`（而非被迫打到 61%+）。

5. **编码与数据细节补强**
   - `OmegaEncoder.cs`：`HasLeaderDamageProtection` 过滤 `IsReduction == true` 排除增伤光环；利用 `bel_slot_feat` 空闲槽位拆分 `Generated`（非牌库衍生）与 `TutoredFromDeck`（牌库检索）；补全双方 `ManualEvolvedThisTurn`；删除未使用的 `untrackedFoeHandIds` 分配。
   - `OmegaHistoryPilot.cs:1551-1648`：在 `ComputePublicOpponentNodeHash` 中混入 `EngagedThisTurn`、`FusedThisTurn`、`Silenced`、`FreeEvolve` 与敌方已明示手牌，杜绝动作键碰撞。
   - `OmegaTrainingPipeline.cs:1552-1561`：DAgger 中学生偏离专家主阶段动作后触发的 `PendingChoice`，调用 `_expert.SearchImmediateChoice` 补标而非 100% 丢弃；修正 `BuildMulliganTargetPolicy` 为逐卡二分类或自回归监督，消除 `ln(H)` 不可约熵底；停用/精简仅覆盖 3 职业且伪造非法身材的合成战术演练。

---

## 四、架构瘦身与取舍清单（明确“什么不该做、什么该砍”）

> 为了**尽快启动高质量正式训练**，防止项目持续膨胀，以下内容明确**砍除或延后至首轮强基线跑通后**：

1. **砍掉训练中途的重型评估与终末仪式（立省 35%–60% 端到端时间）**
   - `OmegaTrainingPipeline.cs`：新增 `OMEGA_FAST_BOOTSTRAP=1`，课程训练期间仅跑轻量 16 块（64 局）裸网门禁，**跳过 1,344 局重型学术对照与每块 4 份录像写出**，尽快产出 V5 冷启动权重交棒给在线 RL。
   - `run_v2_ppo_sprint.py`：短冲刺支持 `--skip-final-ceremony` 跳过末尾强制执行的“快照蒸馏 + 224 局复赛 + 80 局校准 + 32 局教师诊断”（改为独立后处理脚本按需触发），并允许拉长晋升筛查周期（如每 8 轮）。
2. **清理死代码与单用途冗余**
   - 收束 `OmegaTrainingPipeline.cs` 中漂移的 `RunCleanStage5Refinement` / `VerifySavedModelAndRunMeta` 复制粘贴代码块为单一参数化入口。
   - 删除 `train_policy_ppo.py` 中已废弃的 `OTRAJ004–007` 兼容写入器与 `wide_simd_replay`（全仓库已硬编码 `False`）。
   - 删除 `omega_core.py` 中 `use_checkpoint_semantics` 的 12 个已忽略 V1–V4 键、`zone_zero_mask`、`compact_slots` 等死变量；将 `train_omega.py` 每 epoch 同步落盘 150–300MB `.training-state.pt` 改为 `--save-resume-state` 显式开启。
3. **明确暂缓（P2，首轮 V5 正式训练出成绩前不做）**
   - **Sprint 进程内常驻 PPO 训练器与守护进程 `RELOAD_WEIGHTS` RPC**（对齐 258/261 延后决策，先用 P0+P1 跑通首轮 V5 基线再做进程常驻化）；
   - IPC 协议全量 AoS→SoA 重构与多客户端跨线程微批聚合器；
   - `RNETv221` 协议升级（`bel_card_query` 仅在迁移未见新卡包时影响 C# SIMD，且在线采集走 CUDA）；
   - 对手公开牌袋 4-Query 注意力池化与 C# `GatherBatchesAsync` `idleEarlyFlush` 激进改写（保留 261/262/263 现有低延迟配置，待 64-worker 实测出现碎片后再调）。

---

## 五、推荐最小闭环落地顺序（开训倒计时）

| 阶段 | 包含任务 | 预期收益 |
|---|---|---|
| **Step 1：修 P0 硬伤（0.5 天）** | P0-1 (`single_rows_dev`) + P0-2 (`BatchGroup` `_bulkAdmission` 死锁 & 取消 NRE) + P0-3 (删 192d 硬编码) + P0-4 (`compute_relation_key` 双端) + P0-5 (`EvaluateFaceThreat` 接入 `EffectiveFaceDamage`) + P0-6 (`wdl_deck_dropout` 仅缩放 `eligible` + R-NaD 对齐) + P0-7 (`belief_slot_loss` 区分训练/推理 + `OMG8` `override_arr=None` + 蒸馏空手牌保护) + P0-8 (`gae_free_mask`) + P0-9 (`ExArea` 斩杀上界) | 彻底消除全部 CUDA 崩溃、死锁、规格降级与 262/263 遗留回归 |
| **Step 2：收割高 ROI 吞吐（0.5 天）** | `ModelEma` 共享静态 AST 缓冲 + `uint8`/`int16` AST 压缩 + 合并 PPO Pass 1/2 + 缓存迭代级冻结 `ema_logp` + `train_policy_ppo.py` 无分支加权居中与尾部短块对齐 + 单 `.otraj` 列缓存分片 + `OMEGA_FAST_BOOTSTRAP=1` | 端到端单轮耗时预计缩短 **2–3×**，显存占用显著下降，零回退风险 |
| **Step 3：调顺 RL 动力学（0.5 天）** | Stage 5 统一迁至 `OmegaHistoryPilot` & 自适应 EMA + 重分析仅 Epoch 1 / 早停后保留 Critic-only Epoch 2 + PFSP 初始池/收缩 + Exploiter 残局续局与 `zeroShotIndices` + 编码/哈希补漏 | 消除前期算力空转，确保课程→在线 PPO 持续稳定涨分 |
| **Step 4：立即开训** | 跑通 V5 (256d/6L) 完整冷启动 + 16–32 轮在线 SPO/PPO 冲刺，以真实对局曲线驱动下一轮迭代 | 拿到首个可信 V5 强基线 |

---

## 六、与近 8 篇审阅文档（256–263）防反复横跳交叉核对表

完成独立源码审阅与初稿后，逐一通读了 `256`–`263` 八篇历史审阅文档，主动拦截并修正了 **12 处**潜在反复横跳风险，并明确区分出 **6 处由 262/263 实施引入的新回归**（只向前修、绝不回退）：

| 核对点 | 近 8 篇文档演进轨迹（256–263） | 本文（264）最终裁定（零反复横跳） |
|---|---|---|
| **1. `ModelEma.update()` NaN-safe 与静态缓冲** | 261 §2.2 & 263 §6.1.5 证明 `0.0 * NaN = NaN` 毒化影子权重，禁用裸 `_foreach_lerp_` | **严守 261/263**：保留 NaN-safe `torch.where`；仅优化静态 65–130MB `int64` AST 缓冲共享与 `uint8`/`int16` 压缩 |
| **2. `wdl_deck_dropout` 位置与非目标阶段缩放** | 261 §2.3.1 & 263 §3.4.1 明确前移至主干前（或直接删除），因 6 层注意力会穿透主干后遮蔽 | **绝不退回主干后**；仅向前修复 263 引入的非主阶段 `1.538×` 放大 BUG 与 R-NaD 不对称（或直接删除） |
| **3. `belief_slot_loss` `deck_posterior > 0.0`** | 260 BUG 1.6 刻意加入 `& (deck_posterior > 0.0)` 对齐 C# SIMD 覆写推理 | **不回退 260**：仅在 `not training_mode or override_deck_posterior is not None` 时过滤，消除训练期 `1e9` 尖峰 |
| **4. `train_omega.py` BF16 `is_finite.item()`** | 258 移除 → 259 刻意恢复 → 262/263 确认保留（因 `Muon` 清零梯度仍用旧动量走满步） | **严守 259/262/263**：在 `Muon`/`AdamW` 双端实现 GPU 真跳过前，绝不盲目移除 `.item()` |
| **5. 蒸馏 `target_slots` 缓存精度** | 259 §3.1.5 / 261 §6.2.2 / 262 P0-1.3 明确禁用 `float16`（`< 6e-5` 抹掉暗知识尾部） | **禁用 `float16`**；流式多教师加载 + `bfloat16`/`float32` 缓存 |
| **6. `OMEGA_WORKERS` 并发上限** | 259 §7.1.2 刻意将 CUDA 模式并发提高至 64–128 以喂满 GPU 合批 | **不降低 CUDA 模式并发**；仅对 CPU-SIMD 模式限制 `Clamp(ProcessorCount, 4, 32)` |
| **7. `GumbelSearchPilot` 退役与 `ExArea` BUG** | 259 §5.1 / 262 P0-4 / 263 §5.1 决定退役 `GumbelSearchPilot`、统一至 `OmegaHistoryPilot` | **不再改造 `GumbelSearchPilot` 多选逻辑**；仅修其被 `OmegaHistoryPilot` 复用的 `TryFindExactEngineTerminalWinAsync` `ExArea` 漏扫 |
| **8. `Exploiter` 门禁与 `magnetKlCoef`** | 256/258 确立 `ci_low_95 > 0.0` Paired-t 底线；263 §7.2.2 加 `magnetKlCoef=0.02` 防回滚 | **不放宽 `ci_low_95` 底线、不拆 `magnetKlCoef=0.02`**；改为修 `zeroShotIndices`、开 `closeFrac=0.25` 与两阶段追加评估 |
| **9. 信念 `keep_bel` `1/(1-p)` 与多步 `1/K` 权重** | 263 §3.4.4 刚引入 `keep_bel` `1/(1-p)`；256 §3.1 确立多步结构化决策 `1/K` 等权 | **不擅自回退**：保持 `1/K` 与 `keep_bel` 现状，仅作后续消融观察项 |
| **10. `GatherBatchesAsync` `idleEarlyFlush` 与进程常驻化** | 261/262/263 保留 `idleEarlyFlush` 与无定时器设计；258/261 延后常驻训练器至首轮基线后 | **保留 `idleEarlyFlush`**；将进程内常驻训练器与 `RELOAD_WEIGHTS` 归入 P2（首轮基线后再做） |
| **11. `train_policy_ppo.py` 263 实施新回归（3 处）** | 263 §6.1.6 GPU `selection_order`、§6.1.4 分块交错排布、§4.2.2 minibatch 加权居中 | **全部向前修复**：补齐 7 处 `single_rows_dev`、将尾部短块置末尾、改无分支 `torch.where`（不恢复分阶段 z-score） |
| **12. C#/模型 263 实施新回归（3 处）** | 263 §6.2.2 `BatchGroup`、§3.3.3 `explicit_dst`、§3.5.4 `teamHasImmediateFaceLethal` | **全部向前修复**：补 `_bulkAdmission` + 取消判空、补双端点有效性校验、在 `EvaluateFaceThreat` 真正接入 `EffectiveFaceDamage` |
