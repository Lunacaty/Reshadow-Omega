# 266 · Reshadow-Omega 强化学习系统多维度审阅评分与满分方案（258–265 交叉防反复修订版）

> **审阅范围**：以 `tools/reshadow_omega/README.md` 为入口，全量实读 Python 训练/模型/推理守护进程（`omega_core.py`、`omega_optim.py`、`train_omega.py`、`train_policy_ppo.py`、`distill_snapshot_pool.py`、`search_reanalysis.py`、`pfsp_league.py`、`run_v2_ppo_sprint.py`、`training_columns.py`）与 C# 编码/搜索/采集/推理管线（`OmegaEncoder.cs`、`OmegaInference.cs`、`OmegaTrainingPipeline.cs`、`GumbelSearchPilot.cs`、`OmegaHistoryPilot.cs`、`OmegaOnPolicyTrajectory.cs`、`OmegaCloseStatePool.cs`、`OpponentRosterBelief.cs`）。
>
> **交叉防反复核对**：初稿完成后已对照近 8 篇审阅文档（**258–265 号**）逐条校准，彻底剔除所有与既有工程权衡冲突的“反复横跳”建议，并明确标注 **265 号落地过程中引入的 5 处真实回归 BUG**。
>
> **核心结论**：当前 V5 架构、梯度稳定化与 RL 数学底盘已经非常扎实，**不要再陷入无尽审阅**。只需花 ~1 小时修完本文 **P0（6 处精确到行的真崩溃/真毒化 BUG，绝大多数是 265 号施工时的回归遗漏，总改动 < 90 行）**，即可立刻启动首轮 V5 完整训练！

---

## 一、多维度独立评分总览

| 评估维度 | 当前得分 | 满分 | 核心现状与扣分点（仅计真实问题，不含已接受权衡） |
|---|---:|---:|---|
| **1. 状态/动作编码与战争迷雾隔离** | **9.4** | 10.0 | 56 维实体 / 28 维动作无槽位冲突，战争迷雾隔离严密，SV WB 机制覆盖极全。仅扣在 `Evolve/SuperEvolve` 面对圣盾误标即死、`kind==0` 换牌演练牌库 30/墓地 6 非法状态及 3 处极小边角。 |
| **2. 神经网络表征与数值稳定性** | **8.8** | 10.0 | V5 6L/256d + QK-Norm + AdaLN + 每层关系偏置 + `30*tanh` 软截断 + FP32 池化/损失 + STE 槽位投影，数值与梯度流极干净。扣分点仅在理论表征上限（留待 P2 首轮基线后再评估）：信念网位于主干之前（无场面负证据推理）、策略头缺少动作→实体交叉注意力、AST 仅 2 层。 |
| **3. 课程训练管线（BC / DAgger / Stage 5）** | **8.1** | 10.0 | R-NaD 锚点共享扰动、宽动作分桶、混合精度 Muon/AdamW 原子同步都很扎实。**主要扣分**：Stage 5 验证集与早停仍被未加权旧 DAgger/BC 回放淹没（占 60%–86%，263/264 曾提及但代码中仍未改），直接扼杀 Stage 5 提升；`RunCleanStage5Refinement` 存在 AST 词表错位风险。 |
| **4. 在线 RL（SPO/PPO + PFSP + 重分析 + 蒸馏）** | **8.0** | 10.0 | SPO 数学、按回合边界 GAE、特权 Critic 隔离、结构化多步重放、PFSP 联赛本身已达 ~9.5 水平。**硬伤扣分（均为 265 回归）**：`distill_snapshot_pool.py` 特殊批次必崩 `AttributeError`、`train_policy_ppo.py` `idx_dev` 覆盖为 `None` 触发无缓存/单轮 CUDA 崩溃；外加 `exploiter_every` 与 `promotion_every` 模耦合漏触发。 |
| **5. 树搜索、自博弈采集与信念过滤** | **8.7** | 10.0 | `OmegaHistoryPilot` 双向 PUCT + CRN + Completed-Q + 锁步波次批处理 + 32 粒子增量过滤已相当成熟。扣在 265 号回归遗漏：`OmegaHistoryPilot` 6 处内部编码遗漏 `_maskedZeroShotCardIds`、`OmegaOnPolicyTrajectory` 留出卡快照 `else` 分支写反；以及预热失败的懒前缀滞留池中。 |
| **6. 训练与推理全链路吞吐效率** | **8.2** | 10.0 | C# AVX2 SIMD、CUDA Graph 分桶、SHM IPC、Muon 分桶 Newton-Schulz、CUDA 晋升+8轮周期均设计得当。**硬伤扣分**：`OMG9 / output_mode=3` 与 `OMEGA_CUDA_GRAPHS=0` 双双必崩（触发降级 CPU 或崩溃）；265 新引入的 GPU EMA 缓存每批触发 4–6 次 GPU→CPU 同步；默认 dict 路径 `DoubleBufferedBatches` 双倍内存拷贝。 |
| **综合加权总分** | **8.53** | **10.0** | **底层实力已完全具备开训条件；扣分高度集中在 265 施工留下的几处小回归 BUG，修完即开训。** |

---

## 二、P0：开训前必须修复的真实 BUG（改动 < 90 行，零架构膨胀）

以下 6 项均为**代码逐行实证的硬 BUG**（其中 4 项为 265 号实施时的直接回归），不新增任何模块、协议或审计脚本：

### P0-1. CUDA 守护进程 `PolicyValue`（`output_mode == 3`）与 `OMEGA_CUDA_GRAPHS=0` 双双必崩【265 回归】
- **位置**：`tools/reshadow_omega/omega_core.py`：`encode_state` L956、`serve_cuda_daemon` L2147 & L2193。
- **根因**：
  1. 265 §3.2 #7 新增了非根节点 `OmegaOutput.PolicyValue`（`OMG9` / `output_mode == 3`），但 `encode_state` L956 漏改，仍写死 `if output_mode not in (0, 1, 2)`。任何 CUDA `PolicyValue` 请求都会直接抛 `ValueError`、断开连接、连续 3 次永久降级 CPU SIMD（或 `CreateOnPolicy` 直接崩溃）。而 L1088 本身就是 `if output_mode == 0`，支持 `3` 毫无障碍。
  2. 关闭 CUDA Graph（`OMEGA_CUDA_GRAPHS=0`）时，L2147 绑定接受 `*inputs` 解包参数的 `w_forwards[route]`，但 L2193 `fixed_batch_forward(inputs, chunk_physical, forward)` 把 `inputs` 作为单个 `tuple` 传入，必报 `AttributeError: 'tuple' object has no attribute 'long'`。
- **具体修复方案**：
  1. `omega_core.py` L956 改为 `if output_mode not in (0, 1, 2, 3) or ...`。
  2. `omega_core.py` L2193 改为 `fixed_batch_forward(inputs, chunk_physical, lambda batch: forward(*batch))`。

### P0-2. `train_policy_ppo.py` 中 `idx_dev` 被覆盖为 `None` 导致无缓存/单轮 CUDA PPO 崩溃【265 回归】
- **位置**：`tools/reshadow_omega/train_policy_ppo.py` L1450 vs L1531、L1727、L1783、L1792。
- **根因**：265 P0-2 把 `ema_logp_cache` 迁到 GPU 时，在 L1531 引入了同名覆盖：
  ```python
  idx_dev = idx.to(device, non_blocking=use_amp) if ema_logp_cache is not None else None
  ```
  当 `use_amp=True`、`magnet_kl_coef > 0` 且 `ema_logp_cache is None`（如 `epochs == 1` 或单测调用）时，`idx_dev` 覆盖 L1450 变为 `None`。随后 L1727 `pol_is_weight_dev[None]` 变成 `(1, N)` 广播，L1740 直接形状崩溃，L1783/L1792 索引 WDL 目标同样出错。即便有缓存，L1531 也多了一次冗余 H2D 拷贝。
- **具体修复方案**：直接删除 L1531，复用 L1450 的 `idx_dev`（L1450 改为 `idx_dev = idx.to(device, non_blocking=use_amp)` 以同时覆盖非 AMP CUDA 场景）。

### P0-3. `distill_snapshot_pool.py` 特殊批次必崩 `AttributeError` + 单页遗漏换牌消融掩码【265 回归】
- **位置**：`tools/reshadow_omega/distill_snapshot_pool.py` L339–361、L429–459、L569–572。
- **根因**：
  1. 265 §四 #2 要求把 `_special_batch_loss` 的硬编码权重改为透传参数，实施时 L571 改成了 `wdl_weight=args.wdl_weight, belief_weight=args.belief_weight`，却忘了在 `parser`（L339–361）注册 `--wdl-weight` 和 `--belief-weight`。每份真实 OTRAJ 都含换牌行（`kind == "special"`），只要快照数 ≥ 2 蒸馏必在第一个特殊批次崩溃。
  2. `prepare("single", payload)` 未在 `--mask-mulligan-heuristics` 时清零单页换牌行的 `act_feats[:, :, 5:7]`，与 `special` 路径不一致。
- **具体修复方案**：
  1. 在 `parser` 补齐 `--wdl-weight`（默认 `1.0`）与 `--belief-weight`（默认 `0.25`），L556 与 L571 统一传入。
  2. 在 `prepare("single", payload)` 中当 `args.mask_mulligan_heuristics` 开启时，按 `phase_flag == 1` 清零 `act_feats[:, :, 5:7]`。

### P0-4. Stage 5 验证集与早停仍被未加权旧 DAgger/BC 回放淹没（严重拖累 Stage 5 棋力）
- **位置**：`tools/reshadow_omega/train_omega.py` L318、L483、L929–949；`tools/decksearch/Omega/OmegaTrainingPipeline.cs` L109–112、L883–912。
- **根因**：263 §4.1 曾指出该问题但代码中仍未落地。Stage 5 训练期 `--replay-bc-fraction 0.15` 只让旧数据占 15%，但 `_train_pipeline` L318 把 `bc_val` 直接 `np.concatenate` 进 `val_data` 且 `eval_validation_losses` 不加权。由于 DAgger/BC 行数远多于单代 Gumbel 自博弈（占验证集 60%–86%），模型越向 Gumbel 改进策略收敛，旧验证集 `valPolicyLoss` 越高，`best_state` 与 `patience=3` 早停会系统性地选回接近初始 DAgger 的保守权重。
- **具体修复方案**：将主轨迹 `val_data` 与 `bc_val` 分开评估：`best_state` 选择与早停仅追踪主轨迹 `valComposite`（或按 `1 - replay_bc_fraction` 与 `replay_bc_fraction` 精确加权），`bc_val` 单独打日志监控防遗忘即可。

### P0-5. `OmegaHistoryPilot` 6 处内部路径漏传零样本掩码 + `OmegaOnPolicyTrajectory` 留出卡分支写反【265 回归】
- **位置**：
  - `tools/decksearch/Omega/OmegaHistoryPilot.cs` L612、L719、L740、L1097、L1180、L1264。
  - `tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs` L751–754。
- **根因**：
  1. 265 §3.2 #8 补传 `_maskedZeroShotCardIds` 时漏了 6 处内部搜索编码：叶节点 `EncodeStateOnly`（L612/719/740）、敌我回合尾段 `EncodeFullMainPhase`（L1097/1180）和批量抉择 `EncodePendingChoice`（L1264 甚至显式传 `null`），导致带搜索评估留出卡时泄露 `id_residual`。
  2. 265 §3.3 #11 改写即刻写入 `closePool` 时，L751–754 的 `else` 分支写反：
     ```csharp
     if (excludedCardIds.Count == 0 || !OmegaTrainingPipeline.CaptureContainsExcludedCard(state, excludedCardIds))
         closePool.Store(snapshot);
     else
         captures.Add(snapshot); // BUG：把已被留出卡污染的快照塞进了 captures！
     ```
     同时 L755–761 也在未排除污染的情况下写入了 `newPrefixes[g]`。
- **具体修复方案**：
  1. 上述 6 处编码调用统一补传 `_maskedZeroShotCardIds`。
  2. 删除 `OmegaOnPolicyTrajectory.cs` L753–754 的 `else captures.Add(snapshot);`，并将 `if (prefixTrace != null)` 移入未污染的 `if` 分支内。

### P0-6. 其余 3 处极小改动高确定性 BUG 顺手清理
1. **`OmegaEncoder.cs` 圣盾下进化误标即死 & `kind==0` 换牌演练非法墓地**：
   - `OmegaEncoder.cs` L663：当 `foe.Leader` 有圣盾且 `subj` 是唯一攻击者（或被圣盾吸收的最小攻击者）时，进化加攻不会突破圣盾，不应计入 `effFaceBoost` 触发 `fullFeats[af + 14] = 1.0`；同时 L1542 `throughWardDmg` 补齐减去 `minFaceDamage`。
   - `OmegaTrainingPipeline.cs` L1765：`PopulateLegalDeck` 增加 `bool allowCemeteryOverflow = true`，`kind == 0`（T1 换牌演练）传 `false`，保持合法的 36 张牌库 / 0 墓地。
2. **`run_v2_ppo_sprint.py` Exploiter 步长耦合漏触发**（L740）：`it % args.exploiter_every == 0 ... and screened` 在 `promotion_every`（默认 8）与 `exploiter_every` 不成倍数时（如 8 和 5）会静默跳过直到最小公倍数 40。**修复**：记录 `last_exploiter_iter`，改为 `(it - last_exploiter_iter) >= args.exploiter_every and screened`。
3. **仅当仍调用旧路径时的 2 处 2 行小修**：
   - `OmegaTrainingPipeline.cs` L257：`RunCleanStage5Refinement` 加载 `inputRun` 的 `stage4_bootstrap.pt` 时应复用 `inputRun` 的 `ast_bank.json` 词表而非读取磁盘旧 `sv2_01_base_vocab.json`（若按 264 §四 #2 直接废弃该副本入口则无需改）。
   - `GumbelSearchPilot.cs` L407/457：换牌阶段 `TurnNumber == 0` 且手牌 `EntityId` 固定导致 Gumbel 噪声常量化，将 `matchSeed`（或手牌 `CardId` 哈希）混入 `Seeds.Combine`（仅当仍使用 `GumbelSearchPilot` 时需要；`GumbelSearchPilot` 自身按 262–265 决议已进入退役状态，不再做其他投资）。

---

## 三、P1：高 ROI 吞吐与收敛效率优化（纯局部清理，不改网络/协议）

以下 5 项均经过 258–265 历史核对、无反复横跳风险，可在修完 P0 后顺手带走或在首轮训练空档合入：

### P1-1. 消除 265 新增的 PPO `ema_logp_cache` 每批 4–6 次 GPU→CPU 同步
- **位置**：`tools/reshadow_omega/train_policy_ppo.py` L1534–1571。
- **问题**：265 P0-2 把缓存与 1D 命中位图一起放进 GPU 后，`bool(ord_cached.all())`、`bool(ema_need_mask.all())`、`ema_need_mask.nonzero()`、`bool(ord_cached.any())` 在 Epoch 0 每批强制 4–6 次设备同步，抵消了无同步流水线收益。
- **方案**：缓存张量 `ema_logp_cache[0]` 仍驻留 GPU，仅把 1D 命中位图改为 CPU `torch.zeros(N, dtype=torch.bool)`，用 CPU `idx` 零同步算出命中/未命中整数索引后再送 GPU。

### P1-2. 修复默认 dict 路径下 `DoubleBufferedBatches` 的双倍内存分配与拷贝
- **位置**：`tools/reshadow_omega/training_columns.py` L410–416。
- **问题**：265 §四 #1 跳过构建 `OnlineColumnarView`（当 `columnarCacheDir is None` 且跨页 < 5%）后，默认 PPO 走回 dict 路径，触发 `host[field][:count].copy_(fetch(...))`，每批对 ~23 列先分配临时张量再拷贝进 pinned buffer，浪费一倍 CPU 内存带宽。
- **方案**：在 dict 路径直接使用 `torch.index_select(col, 0, indices, out=host[field][:count])`（零临时分配、单次拷贝，与 `OnlineColumnarView` 路径对齐）。

### P1-3. 小残局池重分析的软衰减护栏（保留 265 循环均匀分布）
- **位置**：`tools/reshadow_omega/train_policy_ppo.py` L1453。
- **背景与方案**：261 §6.3 与 265 §3.2 #6 刻意采用 `search_batch_list[batch_idx % len(search_batch_list)]` 均匀循环以避免前期脉冲打破 PPO 信任域，**不要回退为前段集中跑完后置 `None`**。只需增加一个平滑小池护栏：当单 epoch 重复遍历超过 2 遍时，按 `search_step_scale = min(1.0, 2.0 * len(search_batch_list) / max(1, num_ppo_batches))` 自动衰减每步权重，既保持整轮均匀分布，又防止极小残局池（如 64–128 根）在单 epoch 过拟合 10× 以上。

### P1-4. C# 侧 3 处零风险局部提速
1. **BC 教师采集防 CPU 超订**（`OmegaTrainingPipeline.cs` L1345）：纯 CPU `BootstrapBeamTeacher` 并发度上限设为 `Environment.ProcessorCount`（而非 `ProcessorCount * 2`），减少上下文切换与一半 `CardPoolRuntime` 内存占用。
2. **`NativeSimdInferencer` `ActionSetBlock` 预计算动作关系键表**（`OmegaInference.cs` L1078–1126）：把 2 层 × 4 头 = 8 次重复计算的 5-bit 动作关系键提到外层预存 `byte[actN * actN]` 表（与主干 `EncodeEntityRelations` 及 Python 侧 261 §2.4.1 对齐）。
3. **`OmegaCloseStatePool` 预热失败懒前缀即刻剔除**（`OmegaOnPolicyTrajectory.cs` L485–504）：先 `Parallel.ForEach` 预热 `lazy.Value`，仅把 `SnapshotState != null` 的有效快照写入 `closePool.Store`，避免死槽位污染采样权重并耗尽 `TrySampleSnapshot` 的 4 次重试。

---

## 四、P2：达到架构满分的长期升级（严格等首轮 V5 真实训练数据出炉后再动！）

> **严正纪律**：以下 4 项均属于“首轮 V5 完整训练基线跑出来之前绝对不动”的 Tier-2 升级，避免再次推迟开训：

1. **后置信念精炼头（Post-Backbone Belief Refinement）**：当前 `OpponentBeliefNet` 位于主干之前，无法利用场面负证据（如对手面对铺场空过 5 PP 未交清场）。首轮基线后可在主干输出后接极轻量残差打分头，用全局交互后的暗手 Token 精炼后验。
2. **策略头轻量 Action→Entity Cross-Attention**：`score_actions` 目前把全局状态压成 3 Token，对 `dst == 0` 的全场 AoE / `SelectMode` / 融合动作存在信息瓶颈。未来可在 2 层 `ActionSetBlock` 间插 1 层轻量交叉注意力（并将 `has_materials` 纳入动作关系偏置）。
3. **AST 编码器深度消融（2 层 → 3–4 层）**：`RNETv220` 导出时离线烘焙 AST 嵌入、**推理零开销**，未来可无痛消融更深层数以更好表达 SV WB 多段复合规则。
4. **常驻 Learner 进程 & CUDA 守护进程 SoA 列式协议**（沿用 261/263/264/265 既定延期）：首轮 50–100 轮长训后，按实测 profiler 数据决定是否消除每轮 Python 冷启及 11 次跨步 `np.copyto` 转置。

---

## 五、防反复横跳与刻意做减法清单（明确不改 / 不加）

经 258–265 历史交叉核对，以下组件均为**深思熟虑后的有意设计或已稳定底座，后续审阅严禁再反复横跳**：

1. **保留 `ModelEma.update` 的 `torch.where` 分支（严禁改回 `eff_alpha = valid * alpha` + `_foreach_lerp_`）**：261/263/264/265 已多次验证，IEEE-754 下非有限步 `0.0 * NaN = NaN` 会永久毒化 EMA 影子权重，且 0-D CUDA 标量传入 `_foreach_lerp_` 会触发隐式同步。
2. **保留 `--promotion-backend cuda` + `promotion_every=8`（严禁切回默认 `simd` 重叠）**：260 T7 与 265 §3.3 #11 已实测 CPU SIMD 慢 4–8× 且与 64–96 采集协程抢核，保持现状即可。
3. **保留 `train_omega.py` BF16 下的 `is_finite.item()` 保护**：262–265 一致确认在 Muon/AdamW 缺乏 GPU 侧全状态真跳过机制前，该单步同步是防梯度爆炸污染的必要代价。
4. **不要再折腾在线磁盘列缓存开关**：259 已证明一次性在线轨迹磁盘缓存命中率为 0%；配合本文 `P1-2` 修好内存 dict 路径的 `index_select(..., out=...)`，默认关闭 `columnarCacheDir` 就是最优解。
5. **不加任何新校验/历史/档案；顺手可删的死代码**：`run_v2_ppo_sprint.py` 中实际只转发给 `paired_t` 的伪 `--promotion-method sprt` 选项，以及全部统一 `OTRAJ009` 后的旧 `OTRAJ004–007` 兼容分支与已退役的 `GumbelSearchPilot`。

---

## 六、立刻行动：终结审阅地狱，马上开训

1. **现在（~45 分钟）**：只改 **P0-1 ~ P0-6**（以及顺手把 10 行级别的 **P1-1 / P1-2** 一起带走），跑 `--omega-contract-test`、`--stage3-test` 和 Python 单元测试。
2. **立刻启动首轮 V5 完整训练**：拿到真实 BC → DAgger → Stage 5 与在线 SPO/PPO 胜率曲线，**在第一份 V5 真实训练曲线和败因报告出来之前，停止一切代码审阅！**
