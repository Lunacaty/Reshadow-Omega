# 250 · Reshadow-Omega 开训前代码逻辑独立审阅与满分优化方案

> **审阅范围**：完全基于当前源码（`tools/reshadow_omega/*.py` 与 `tools/decksearch/Omega/*.cs`）独立审阅，未参考历史审阅文档。  
> **审阅定位**：开训前临门一脚把关。只看**影响训练效果、收敛稳定性、推理/训练吞吐以及会直接拖垮训练的 BUG**；不讨论模型档案、历史审计、额外校验等训练成功后再考虑的工程外壳。

---

## 一、开训 Go / No-Go 结论

**当前总评：88.5 / 100（核心架构与 RL 数学已经非常扎实，接近可直接开训，但存在 4 个必修 P0 BUG + 6 个极高性价比的 P1 吞吐/逻辑修复）。**

- **已验证扎实、无需折腾的核心模块**：
  - `RNETv219` 权重导出与 C# `NativeSimdInferencer`（AdaLN、QK-Norm、16 键实体关系偏置、32 原型信念、3 轮槽位容量投影、动态 K `ActionSetBlock`、融合多素材 3×22-bit 掩码）**逐位对齐**；
  - `OMG5/6/7 + OMSH` 跨语言二进制协议对齐；
  - 在线 RL 核心数学（SPO/PPO、`OTRAJ009` 换牌/多选逐子步前缀条件 `logp`、回合边界 GAE、前向 EMA TD(λ)、特权 Critic 公开梯度截断 + 独立 AdamW、战争迷雾与零样本留出隔离）无结构性缺陷。
- **开训前取舍建议（严格防臃肿、防无限期推迟训练）**：
  1. **必修（约 30 分钟）**：修完 **4 个 P0 BUG**（见第三节），否则 `--use-muon` 直接崩溃、搜索重分析信息集泄露、CUDA 故障死循环重启、回滚污染熵系数。
  2. **强烈建议顺手修（约 45–60 分钟）**：修完 **6 个短平快 P1**（见第四节「开训前顺手拿下的高 ROI 优化」），改动都在 5–30 行以内，但能直接把 CUDA 守护进程真正跑上异步 DMA、避免 BF16 下 Muon 冻层、省掉末轮白跑 Exploiter 和每轮 80 次冗余 AST 重算。
  3. **直接去开训**：以上做完后**立刻开始正式训练**。其余 P1-中期 / P2 方案（见第五节）全部留待第一轮真实训练跑出曲线、确认瓶颈后再按需合入，**绝不阻塞本次开训**。

---

## 二、多维度评分总览

| 评估维度 | 当前评分 | 权重 | 核心现状与扣分点 | 达到满分的最小闭环 |
|---|---:|---:|---|---|
| **1. 特征编码与状态表征** | **8.5 / 10** | 15% | V4 64×56 / 28 维编码与战争迷雾整体干净；扣分在 `SelectMode` 候选特征坍缩、墓地摘要错读 `Cemetery` 且未去重、`obsOppBag` 漏掉检索明牌、缺敌方 Extra PP/超进化解锁 | 补齐模式分支区分特征、墓地改读 `DestroyedThisMatch` 去重、拆分检索与衍生来源 |
| **2. 神经网络架构与跨语言对齐** | **9.3 / 10** | 15% | V4 主干 + Tree-Aware AST + 32 原型信念 + 16-Query 特权 Critic + `RNETv219` 导出/SIMD 零误差对齐；扣分在 `SymbolicAstEncoder` 的 FP32 `deep_bias` 拖累 BF16/FP16 SDPA、`cemetery_emb` 对留出卡多了一层纯 AST 遮蔽 | 对齐 `deep_bias` dtype 与 `neg_inf`；统一留出卡纯 AST 策略 |
| **3. 在线 RL 算法与优化稳定性** | **8.6 / 10** | 20% | SPO/PPO + 独立特权 Critic + EMA 磁体数学正确；扣分在 **`train_omega.py` 缺 `import math` 必崩**、**回滚未恢复 `entropy_coef`**、**`Muon.step()` 先写动量缓冲易被单次 NaN 永久冻层**、蒸馏未隔离特权梯度 | 补 `import math`、回滚同步恢复 `entropy_coef`、Muon 有限性前置守卫、蒸馏开启 `detach_public` |
| **4. 采样采集、残局池与联赛调度** | **8.5 / 10** | 15% | `OTRAJ009` 录制与持续异步并发框架完整；扣分在**末轮白跑并阻塞等待 Exploiter**、**`--overlap-rollout` 误杀 `insufficient-precision` 轨迹**、残局池存盘前打乱破坏新近 40% 与 `TakeLast(3)` 世代保留、并发写池破坏 CRN 配对 | 末轮跳过 Exploiter、保留 `insufficient-precision` 预采集、按世代有序保存残局池、配对共享残局采样 |
| **5. 树搜索与信念过滤** | **8.3 / 10** | 15% | 双向 PUCT + 32 粒子增量过滤架构先进；扣分在 **`ComputePublicOpponentNodeHash` 反转可见性判断**、**边界步 `&& !atHorizon` 跳过敌方反杀前瞻**、wave 循环内存在 batch=1 串行等待、`OpponentRosterBelief.Sample` 明牌槽位索引错位 | 修正 `p == 1 - actor`、允许边界步强制单动作自动过回合、wave 锁步批处理 |
| **6. 推理与训练吞吐效率** | **8.6 / 10** | 20% | 有 CUDA Graph + OMSH 共享内存 + AVX2 SIMD 底座，但被几个隐蔽性能杀手拉低：**CUDA 守护进程非连续 pinned 切片破坏异步 DMA**、尾批未缩回小 Graph 桶、`GatherBatchesAsync` 满桶饿死超时桶、`eval_panel` 每轮重算 80 次 AST、`NativeSimdInferencer` 28 维跳过 FMA + `ActionSetBlock` 逐动作循环 | 改 1D 连续 pinned `.view()`、尾批动态选桶、修复 `earliestDeadline`、预计算评估 AST、SIMD 宽化到 32 维并走 `LinearTokens` |
| **综合加权总分** | **88.5 / 100** | 100% | **底座一流，修完 P0 + 6 个高 ROI P1 后可达到 ~95/100，完全满足高强度正式开训条件** | 全部 P0+P1+P2 落地后可达 99–100/100 |

---

## 三、开训前必修：P0 级 BUG（4 项，约 30 分钟，不修不要开训）

### P0-1：`train_omega.py` 缺少 `import math`，启用 `--use-muon` 必然崩溃
- **定位**：`tools/reshadow_omega/train_omega.py`（顶部 lines `1-30`，报错点 lines `349, 354`）
- **问题机制**：文件顶部从未导入 `math`，但 `--use-muon` 分支直接调用 `math.ceil(total_steps * 0.03)` 和 `math.cos(math.pi * progress)`，一旦开启 Muon 课程训练立即抛出 `NameError: name 'math' is not defined`。
- **修复方案**：在 `train_omega.py` 顶部添加 `import math`。

### P0-2：`OmegaHistoryPilot.cs` 敌方信息集哈希可见性判断写反，污染搜索与重分析
- **定位**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:1326`（`ComputePublicOpponentNodeHash(BattleState s, int actor)`）
- **问题机制**：该函数在 line `536` 以 `actor = leafActive = 1 - viewer`（即敌方）调用，因此 `viewer` 是 `1 - actor`（line `1329` 明确用 `if (p == 1 - actor)` 哈希己方手牌）。但 line `1326` 写成了：
  ```csharp
  if (ex.IsRevealed || p == actor)
      Mix((uint)(ex.Def?.CardId ?? 0));
  ```
  导致两个反方向的错误：
  1. 把**敌方未公开的 `ExArea` 暗牌**混入了敌方节点哈希，破坏敌方信息集聚合（不同决定化无法共享统计）；
  2. 漏掉了**己方未公开的 `ExArea` 牌**，导致己方不同暗牌状态发生哈希碰撞。
- **修复方案**：将 line `1326` 改为 `if (ex.IsRevealed || p == 1 - actor)`。

### P0-3：`ManagedCudaInferencer` 故障熔断失效（无限重启死循环）与 `Dispose()` 并发异常
- **定位**：`tools/decksearch/Omega/OmegaInference.cs:2226, 2248-2266`；`1714, 1783, 2108-2116`
- **问题机制**：
  1. **无限重启死循环**：`DisableFaultedCudaClient` 累加 `_cudaStartAttempts` 并在 `>= 3` 时永久熔断回退 SIMD；但 `TryGetOrStartCudaClient` 在 line `2226` 只要守护进程启动 `READY` 就立即 `_cudaStartAttempts = 0`。一旦遇到运行期故障（如特定宽动作形状 OOM、协议异常、驱动重置），计数器会在 `0 → 1 → 0 → 1` 之间无限震荡，每次花 5–10 秒重启 Python 守护进程并再次崩溃，整轮采集直接卡死。
  2. **`ObjectDisposedException` 掩盖真实故障**：`CudaTcpBatchClient.Dispose()` 在 line `2114` 释放 `_admission`，而异步在途的 `SubmitAsync` / `SubmitBatchAsync` 随后执行 `finally { _admission.Release(); }` 时会直接抛出 `ObjectDisposedException`；此外 `_bulkAdmission` 从未释放。
- **修复方案**：
  1. 新增独立的 `_cudaRuntimeFaults` 计数（仅在连续成功完成例如 50 个 CUDA 批后再清零），`_cudaRuntimeFaults >= CudaStartMaxAttempts` 时触发永久回退 SIMD；
  2. 移除 `Dispose()` 中对 `_admission.Dispose()` 的调用（未访问 `AvailableWaitHandle` 时无 OS 句柄泄漏），或在 `finally` 中安全吞掉 `ObjectDisposedException`。

### P0-4：`train_policy_ppo.py` 原子回滚未恢复 `entropy_coef`，坏轮次会污染后续轮次
- **定位**：`tools/reshadow_omega/train_policy_ppo.py:2202, 2250, 2291-2296, 2335-2343`
- **问题机制**：触发 `atomic_rollback` 时，模型权重、EMA、优化器和 `kl_lr_scale` 都会回滚，但 `entropy_coef` 在失败 epoch 内已被 line `2250` 改写，且回滚块未将其还原，随后 line `2341` 把被坏更新推到边界（如 `0.1` 或 `1e-5`）的 `entropy_coef` 持久化进 `trainer_state.pt`，直接毒害下一轮策略探索。
- **修复方案**：在 line `2202` 记录 `initial_entropy_coef = entropy_coef`，在 line `2293` 回滚块内补一行 `entropy_coef = initial_entropy_coef`。

---

## 四、开训前顺手拿下的高 ROI 优化（6 项 P1，约 45–60 分钟）

这 6 项改动量都很小，但对**训练速度**或**训练稳定性**提升立竿见影，强烈建议和 P0 一起改完再开训：

### P1-1（吞吐大杀器）：修复 CUDA 守护进程非连续 pinned 切片破坏异步 DMA + 尾批 Graph 桶浪费
- **定位**：`tools/reshadow_omega/omega_core.py:1899-1910, 2071-2112`
- **问题机制**：
  1. **H2D/D2H 双双退化为同步拷贝**：`staging` 按宽度 `512` 预分配（`output_buffer` 按 `~4500+` 列预分配）。常规请求 `action_width=64`、`positions` 宽 `9`、`OMG6` 纯价值输出宽 `3`，切片 `tensor[:count, :action_width]` 和 `output_buffer[:count, :cols]` 在 `count > 1` 时都是**非连续跨步视图**。PyTorch 无法对非连续 pinned 张量做单次 `cudaMemcpyAsync`，H2D 时被迫在 `w_lock` 内调用 `.contiguous()` 分配普通 pageable 内存并退化为同步拷贝；D2H 同样无法走单次异步 DMA，且 line `2112` 的 `.ravel()` 额外触发整块拷贝。
  2. **尾批空跑大 Graph**：`physical_batch` 在 `for start in range(0, bsz, chunk_size)` 外只算了一次。若 `bsz = 257, chunk_size = 256`，第 2 个 chunk 只有 1 条样本却仍重放 `physical_batch = 256` 的 Graph，255 条全是无效重复计算。
- **修复方案**：
  - 将所有二维/多维 pinned 缓冲改为按 1D 扁平前缀切片再 `.view(...)` 为紧凑连续视图：
    ```python
    # column >= 6:
    tail = tensor.shape[2:]
    n = count * action_width * math.prod(tail)
    host_t = tensor.view(-1)[:n].view(count, action_width, *tail)
    # positions:
    host_positions = positions.view(-1)[:count * pos_w].view(count, pos_w)
    # output_buffer:
    host_output = output_buffer.view(-1)[:count * out_cols].view(count, out_cols)
    ```
  - 在 chunk 循环内按 `count` 动态选取最小匹配的 `chunk_physical` Graph 桶（`min(batch_cap, next(b for b in graph_buckets if b >= count))`）。

### P1-2（BF16 稳定性）：修复 `Muon.step()` 单次非有限梯度永久冻死整层权重
- **定位**：`tools/reshadow_omega/omega_optim.py:88-105`
- **问题机制**：`zeropower_via_newtonschulz5` 虽然对非有限 `gnorm` 做了清零保护，但 `Muon.step()` 在 line `90` 先执行了 `torch._foreach_add_(active_bufs, active_grads)`。BF16 训练无 `GradScaler` 跳步保护，只要出现 1 次 `NaN`/`Inf` 梯度，对应层的 `momentum_buffer` 就会**永久变成 NaN**，此后每一步 `orth = 0`，该层彻底冻死；同时 line `103` 的 `(active >= 1e-6)` 未检查 `torch.isfinite(active)`，遇到 `+Inf` 会白扣一次 weight decay。
- **修复方案**：更新 `active_bufs` 前对每个 `g` 检查有限性（或用 `torch.where(torch.isfinite(g), g, 0)` 过滤非有限梯度后再更新动量），并将 line `103` 改为 `((active >= 1e-6) & torch.isfinite(active)).any(dim=1)`。

### P1-3（训练耗时）：消除 `train_policy_ppo.py` 轮末 80 次冗余 AST 重算与特殊行逐条验证
- **定位**：`tools/reshadow_omega/train_policy_ppo.py:1084-1107, 2298-2311`
- **问题机制**：
  1. 默认 `validationFraction == 0.0` 时，每轮训练结束都会跑 lines `2298-2311` 统计 `eval_panel`，但既没切 `model.eval()`，也没传 `precomputed_tables`，导致每 128 行就重跑一次全卡表 AST Transformer（每 256 局重复算 ~80 次）。
  2. `verify_ppo_ratio_unity`（lines `1084-1107`）对每条换牌/抉择行逐条以 `batch_size=1` 调用 `score_actions`（每轮 ~700 次小 kernel 启动）。
- **修复方案**：
  - lines `2298` 前调用 `model.eval()` 并一次性预计算 `eval_tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)` 传入 `encode_state(..., precomputed_tables=eval_tables)`；
  - `verify_ppo_ratio_unity` 复用 `ppo_train_epoch` 的做法，按 chunk 拼接 `actions` 后单次批量调用 `model.score_actions`。

### P1-4（冲刺算力浪费）：修复 `run_v2_ppo_sprint.py` 末轮白跑 Exploiter 与 `--overlap-rollout` 误杀轨迹
- **定位**：`tools/reshadow_omega/run_v2_ppo_sprint.py:508, 551-569, 622`
- **问题机制**：
  1. 当 `args.exploiter_every` 整除 `args.iters`（如 `iters=8, exploiter_every=4`）时，最后一轮仍派生 `train_exploiter.py`，随后 line `622` 阻塞等它跑完，但已没有任何后续 PPO 轮次会用到它，白白浪费数分钟算力。
  2. 开启 `--overlap-rollout` 时，若晋升评估返回 `"insufficient-precision"`，line `539` 实际会保留并推进到 `(next_pt, next_rnet)`，但 line `508` 却只认 `("passed", "screened-nonreject")`，把已经用 `(next_pt, next_rnet)` 采好的一整轮 256 局轨迹直接杀掉删盘，下一轮又原样重采一遍。
- **修复方案**：
  - line `551` 补条件 `and it < args.iters`；
  - line `508` 改为 `if promotion["status"] in ("passed", "screened-nonreject", "insufficient-precision"):`（并避免 line `500` 提前把 `next_rnet` 注册进 `projected_league` 挤掉历史对手）。

### P1-5（搜索战术质量）：修复 `OmegaHistoryPilot.cs` 边界步跳过敌方反杀/清场前瞻
- **定位**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:499-524`
- **问题机制**：line `499` 条件 `if (!simRunner.IsWaitingForInput && nextActs.Count == 1 && !atHorizon)` 禁止在最大搜索深度边界自动执行唯一合法动作（最常见场景：己方打完费用只剩 `EndTurn`）。结果回合未交给敌方，`simRunner.ActivePlayer` 仍是 `viewer`，导致 line `519` 的 `CompleteEnemyTailsAsync` 被静默跳过——凡是恰好在 `maxSearchDepth` 打空 PP 的连招，搜索都不会检查下回合是否被对手反杀。
- **修复方案**：当 `leafActive == viewer && nextActs.Count == 1` 时，即使 `atHorizon == true` 也先执行该唯一强制动作，再进入 line `519` 判断是否需要 `CompleteEnemyTailsAsync`。

### P1-6（CUDA 批处理延迟）：修复 `GatherBatchesAsync` 满桶刷出时饿死其他已超时桶
- **定位**：`tools/decksearch/Omega/OmegaInference.cs:1835-1845`
- **问题机制**：某路由桶凑满 `_maxBatch` 刷出时，若它恰好等于 `earliestDeadline`，line `1841` 直接把 `earliestDeadline = long.MaxValue` 而不重算剩余桶的最早截止时间。在高并发连续流下（例如大量 `Value` 请求持续涌入），其他已经超时的 `Full`/`Policy` 桶会被一直饿死到通道彻底为空。
- **修复方案**：将 line `1841` 改为 `earliestDeadline = buckets.Count > 0 ? 0 : long.MaxValue;`，使下一次循环立即检查并刷出所有已到期桶。

---

## 五、各维度达到满分的进阶具体方案（首轮开训后再按需分批合入）

> 以下方案按维度整理，全部直指**策略上限、搜索质量、采样方差与硬件吞吐**，不含任何冗余外壳。**建议先跑完第一轮正式训练，结合实际曲线与 profiling 数据按需挑取落地。**

### 维度 1：特征编码与状态表征（8.5 → 10.0）

1. **根除 `SelectMode` / `PlayVariant` 候选特征坍缩**（`OmegaEncoder.cs:844-925, 1117-1231`）
   - **现状问题**：`AnalyzeModeBranch` 只识别伤害/回血/破坏/召唤/改攻血/计数器，忽略了 `DrawCardNode`、`GrantKeywordNode`、`GainCrestNode`/`GainFaithNode`、`EvolveNode`、`TransformNode`、`AddCardToHandNode` 和回手/洗回牌库。当一张抉择牌的两个模式都落入未识别节点（或同为不同衍生物的 `SpawnCardNode`）时，两个候选 Token 与动作特征**逐位完全相同**，置换不变的 `ActionSetBlock` 在数学上只能输出完全相等的 logits。
   - **具体方案**：
     - 在 `AnalyzeModeBranch` 中补齐抽牌、贴词条、纹章/信仰、进化/变形、回手与衍生物费用/攻血加权；
     - 为每个模式候选写入标准化的分支语义哈希/分支顺序特征槽（或把模式分支 AST 子树独立编码后挂载到 `[CHOICE_CAND]`），确保不同模式永远可区分。

2. **修正墓地摘要数据源与去重**（`OmegaEncoder.cs:1436-1464`）
   - **现状问题**：`WriteCemeterySummary` 读的是 `player.Cemetery`（含弃牌/爆牌且未必含衍生破坏）而非死灵葬送/亡者召还真正使用的 `DestroyedThisMatch`；且未按 `CardId` 去重，两张同费同名高费随从会占满两个摘要槽（平均后等价于只提供了 1 张牌的信息）。
   - **具体方案**：改为遍历 `player.DestroyedThisMatch`，并在选 `second` 时增加 `card.Def.CardId != first.Def.CardId` 去重条件。

3. **修复 `obsOppBag` 遗漏检索明牌 & 补齐敌方关键公开节奏状态**（`OmegaEncoder.cs:1298-1317, 1609-1624`）
   - **现状问题**：`HandSlotOrigin.GeneratedOrTutor` 把「衍生牌」和「牌库检索牌」混为一谈，导致对手检索后公开的牌被排除在 `obsOppBag` 之外，信念网络估算的剩余张数上限虚高 1 张；同时 Token 0/1 编码了己方 Extra PP 与超进化解锁，却遗漏了敌方 Extra PP（早期/后期）是否可用及 `IsSuperEvolveUnlocked(1 - viewer)`。
   - **具体方案**：
     - 对 `fh.IsRevealed` 且 `hasDeckOriginInfo` 为真的敌方手牌直接使用公开的 `fh.IsOriginFromDeck`（或将 `HandSlotOrigin` 拆分为 `Generated` 与 `TutoredFromDeck`）；
     - 利用 Token 1（`[FOE_LEADER_TARGET_TOKEN]`）空闲槽位 `31..33` 写入 `!foe.UsedEarlyExtraPp`、`!foe.UsedLateExtraPp` 与 `s.IsSuperEvolveUnlocked(1 - viewer)`。
   - **附带小修**：`EncodeStateOnly`（`OmegaEncoder.cs:734-750`）计算 `feats[38]`（场攻斩杀标记）时补上 `if (s.ActivePlayer == viewer)` 守卫。

---

### 维度 2：神经网络架构与跨语言对齐（9.3 → 10.0）

1. **`SymbolicAstEncoder` 混合精度 `deep_bias` 对齐**（`omega_core.py:238-241, 256-271`）
   - **现状问题**：`tree_bias` 来自 FP32 `nn.Embedding`，导致 `deep_bias` 以 FP32 + `-1e9` 传入 BF16/FP16 `ast_transformer`，不仅触发额外 dtype cast 影响 SDPA 融合，在 FP16 下 `-1e9` 还会溢出为 `-inf`。
   - **具体方案**：在传入 `self.ast_transformer` 前，将 `deep_bias` 的 mask 值与 dtype 对齐到当前 autocast / `h` 的精度（FP16/BF16 用 `-1e4`，FP32 用 `-1e9`）。

2. **统一 `bel_prototype_gate` 正则与 `cemetery_emb` 留出卡策略**
   - `omega_optim.py:174`：将 `"bel_prototype_gate."` 加入 `adam_nodecay`（与 `"bel_prototypes."` 一致，防止未激活职业行被 weight decay 衰减），同时 lines `196, 203` 将 `any(p.is_cuda ...)` 改为 `bool(groups) and all(p.is_cuda ...)`。
   - `omega_core.py:970-972` & `OmegaInference.cs:687`：`cemetery_emb` 已经只读 `ast_only_emb`，可移除对 `candidate_holdout` 的额外清零（两端同步改），让零样本留出卡在墓地摘要中与手牌/场面保持一致的纯 AST 表达。

---

### 维度 3：在线 RL 算法与优化稳定性（8.6 → 10.0）

1. **隔离快照蒸馏中的特权 Critic 梯度**（`distill_snapshot_pool.py:43, 55, 358`）
   - **现状问题**：`train_policy_ppo.py` 严格隔离了特权 Critic 梯度，但 `distill_snapshot_pool.py` 调用 `compute_privileged_wdl` 时未传 `detach_public=True`，且 `HybridMuonAdamW` 未开启 `separate_privileged_critic=True`，导致蒸馏阶段暗牌特权梯度以 `0.1x` 渗入公开主干并耦合梯度裁剪范数。
   - **具体方案**：在 lines `43, 55` 补 `detach_public=True`，在 line `358` 补 `separate_privileged_critic=True`。

2. **消除结构化决策中强制子步对熵与磁体 KL 的稀释**（`train_policy_ppo.py:912-916, 1413-1433`）
   - **现状问题**：`ppo_loss` 剔除了强制单动作子步并按自由子步数 `n_free` 归一，但 `decision_policy_stats` 对 `entropy` 和 `kl` 按总子步数 `k` 归一，导致含强制子步的抉择决策熵/KL 权重被稀释为 `n_free / k`。
   - **具体方案**：在 `decision_policy_stats` 中改为按 `(mask.sum(dim=-1) > 1).sum().clamp_min(1)` 归一化。

3. **对齐晋升门槛策略与学习率步数估算**
   - `run_v2_ppo_sprint.py:145-151, 537, 660`：PPO 轮次接受 `screened-nonreject`（`meanDelta >= -0.02` 即可过），而快照蒸馏要求严格 `passed`（`ciLow95 > -0.02`，在默认 56 块下需要实测赢 `+4%` 才能过）。建议统一口径：若蒸馏目标是平滑提纯而非单步暴涨，可把蒸馏评估块数提高或允许 `meanDelta >= 0.0` 的 `screened-nonreject`。
   - `train_policy_ppo.py:2207`：`train_row_count` 补上 `& t["outcome_valid"].bool()`，避免超时/中断局高估余弦退火总步数。

---

### 维度 4：采样采集、残局池与联赛调度（8.5 → 10.0）

1. **修复残局前缀池跨轮持久化破坏新近截断与世代保留**（`OmegaOnPolicyTrajectory.cs:454-456, 796-800`）
   - **现状问题**：存盘前 line `799` 对 `eligible` 做了全局随机 `Shuffle`。下一轮加载时 line `454` 取末尾 40% 以为是“最新前缀”，实际是随机切片；再下一轮存盘时 line `797` 的 `Distinct().TakeLast(3)` 因顺序被打乱，会随机丢弃**最新世代**而保留**旧世代**。
   - **具体方案**：按 `CollectionSeed` 分组，仅在**每个世代桶内部**洗牌，按世代从旧到新顺序拼接后截断存盘（或在 `ClosePrefixPool` 显式保存有序的 `RecentCollectionSeeds`）。

2. **修复并发写残局池破坏 CRN 先后手配对**（`OmegaOnPolicyTrajectory.cs:506-512, 560-562`）
   - **现状问题**：`g = 4k` 与 `g = 4k+1` 共享 `resumeSeed` 以实现同盘面 CRN 先后手配对，但 `Parallel.ForEachAsync` 运行期间不断调用 `closePool.Store(snapshot)` 修改池大小与前缀权重数组，导致同一对局的两个席位一个重开、一个续局，或同一 `resumeSeed` 二分落到不同快照。
   - **具体方案**：以配对 `(2k, 2k+1)` 为单位在调度前一次性采样 `(isResumed, CloseStateSnapshot)`，两局共享克隆同一快照。

3. **残局懒重放线程去重**（`OmegaCloseStatePool.cs:177-187`）
   - **具体方案**：将 `Func<CloseStateSnapshot> LazyRestore` 替换为 `Lazy<CloseStateSnapshot>(..., LazyThreadSafetyMode.ExecutionAndPublication)`，避免 64–128 并发启动初期多个 worker 重复从第 0 回合重放同一个残局前缀。

---

### 维度 5：树搜索与信念过滤（8.3 → 10.0）

1. **将 `OmegaHistoryPilot` wave 内部串行 batch=1 改造为锁步批处理**（`OmegaHistoryPilot.cs:425-583`）
   - **现状问题**：在 `for (int w = 0; w < waveSize; w++)` 循环内，遇到挂起抉择（lines `483, 503`）或敌方新展开节点（line `542`）时直接逐条 `await` 发起 batch=1 推理。在 `--omega-reanalyze`（64 模拟、wave=8）和 CUDA 搜索评估中会显著打碎 GPU 批处理。
   - **具体方案**：参照已有的 `CompleteEnemyTailsAsync` + `SettleChoicesBatchAsync`（lines `871-973`），将 `waveSize` 条模拟按深度锁步推进，把同一深度的挂起抉择与敌方动态先验打包成单次批量推理。

2. **修复 `OpponentRosterBelief.Sample` 在存在明牌时的槽位错位**（`OpponentRosterBelief.cs:329-347`）
   - **具体方案**：同步 `SampleParticles`（line `322`）的做法，先过滤 `var hiddenSlots = slots.Where(s => !s.IsCurrentlyRevealed).ToArray();`，再用 `hiddenSlots[i].SlotIndex` 构造 `OmegaHiddenHand`。

---

### 维度 6：推理与训练吞吐效率（8.6 → 10.0）

1. **`NativeSimdInferencer`（CPU SIMD）三大热点提速**（`OmegaInference.cs`）
   - **解锁 `_actFeatProjW` AVX2/FMA**（lines `1003, 1329`）：`ActionFeatureDim = 28` 不满足 `inDim % 8 == 0`，导致每个合法动作都跳过 FMA 走回退路径。加载权重时将 `_actFeatProjW` 零填充宽化至 `32` 列（对应 `stackalloc float[32]`），即可全速命中 4-row AVX2 FMA。
   - **`ActionSetBlock` FFN 与策略头改走 4-Token `LinearTokens`**（lines `1013-1029, 1086-1103`）：当前逐动作循环反复从 L2/L3 读权重，改为跨 `actN` 批量调用 `LinearTokens`（复用 `ActAttnWqkv` 的成熟路径），并向量化 `jDst` 累加。
   - **信念候选稀疏化 + 原型矩阵转置**（lines `544-545, 739-745, 1151-1231`）：32 原型模式下每职业仅 4 个原型（`< Vector<float>.Count`），按卡循环调 `SimdOps.Dot` 退化为纯标量；将 `_prototypeW` 预转置为 `[Prototypes × NumCards]` 后用 4 次 `SimdOps.AddScaled` 即可全量 SIMD；同时将 `activeCandidates[..activeCandidateCount]` 传入 softmax、3 轮 `RedistributeSlotCapacity` 与 `ApplySlotCapacity`，跳过全部无效/零概率卡。

2. **训练侧消除隐性 GPU-CPU 同步与小包传输**
   - `train_omega.py:755`：每步无条件 `.item()` 检查梯度有限性会导致每 2–5ms 强刷一次 `cudaStreamSynchronize`。FP16 下直接依赖 `GradScaler` 异步跳步；BF16 下改为按间隔检查或仅在异常回滚时触发。
   - `train_policy_ppo.py:1410-1422, 1642-2025`：将 `zero_shot_mask` 在训练前一次性常驻 GPU（消除每批 4 次 H2D）；特殊行循环内的 `free_steps`/`joint_steps` 与 `valid_choices` 改为 CPU 侧聚合后单次 scatter。
   - `distill_snapshot_pool.py:386-397, 473`：`special` 批次当前逐决策 `.to(device)` 产生 ~830 次同步 H2D，改为 CPU 侧拼接完每列后一次性传输。

3. **CUDA 守护进程与客户端并发细节**
   - `omega_core.py:1897`：将 `staging_slots` 从 `maxsize=2` 提高到 `4`（仅多占 ~20MB pinned RAM），消除 3+ 并发管线在 `np.copyto` 与 `done.synchronize()` 间的等待。
   - `OmegaInference.cs:1653-1656`：宽动作请求（`ActionCount > 64`，最高 4096）内存占用可达常规请求的 18 倍，按实际 `ReservationPerRequest(NumCards, width)` 占对应比例的信号量许可，防止宽动作突发撑爆 `maxPayloadBytes`。

---

## 六、开训执行路线图（极简版）

| 阶段 | 包含项目 | 预计耗时 | 收益 |
|---|---|---:|---|
| **Stage 0：开训前必做** | P0-1 ~ P0-4（4 项崩溃/状态/信息集 BUG） | ~30 分钟 | 消除必现崩溃、静默信息集泄露、CUDA 死循环、熵污染 |
| **Stage 1：开训前强烈建议** | P1-1 ~ P1-6（Pinned 连续切片 DMA、尾批选桶、Muon NaN 防冻层、`eval_panel` AST 预计算、末轮跳过 Exploiter & overlap 修复、边界步反杀前瞻、桶调度防饿死） | ~50 分钟 | 显著提升 GPU/CPU 采集与训练吞吐，防 BF16 冻层与无效算力浪费 |
| **Stage 2：立刻开训** | 运行 `--omega-contract-test` + `python -m unittest`，直接启动正式训练 | — | 拿到真实多轮训练曲线与棋力基准 |
| **Stage 3：首轮后精调（可选）** | 第五节维度 1–6 进阶项（`SelectMode` 编码、残局池有序持久化与 CRN 配对、wave 锁步批处理、SIMD 宽化/批化等） | 按需分批 | 冲击各维度 10/10 满分上限 |
