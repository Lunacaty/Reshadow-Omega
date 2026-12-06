# Reshadow-Omega 强化学习系统多维度审阅评分与满分方案（第 61 次审阅）

> **审阅范围**：基于当前代码库实测审阅（`tools/reshadow_omega/*.py` 与 `tools/decksearch/Omega/*.cs`），并在初稿完成后逐项交叉核查了最近 8 篇编号审阅文档（`257`–`264` 号），已剔除全部可能把近期有意设计当成故障改回去的反复横跳项。  
> **审阅原则**：既有权重、契约与历史包袱均不重要；**只关注直接决定训练能否跑通、收敛效果好不好、训练/采集吞吐高不高的架构、算法逻辑与拖累训练的 BUG**；严禁继续堆叠“训练成功后才用得上”的校验、历史档案与监控仪式，坚决做取舍，避免项目继续臃肿而无限期推迟正式训练。

---

## 一、多维度综合评分（满分 10.0）

| 维度 | 当前评分 | 扣分核心原因（均为实代码定位） | 满分关键动作 |
|---|---:|---|---|
| **1. 神经网络架构与表达能力** | **7.9 / 10** | 5 个 `nn.Embedding` 默认 `std=1.0` 淹没线性特征投影 25–40× 方差；`ActionSetBlock` 缺自环偏置；`pol_logits`/`wdl_probs`/`deck_posterior` 在 FP32 算完后又无意义压回 BF16/FP16 造成量化损失；`belief` `prior_log` 硬截断 `1e-3` 截断低先验梯度且未传 `total_hidden_cap`；特权 Critic 默认 `0.1×` 梯度泄漏且仍用旧 `nn.MultiheadAttention`；`smoothed_wdl_cross_entropy` 对 Draw 零平滑 | 统一 Embedding 初始化尺度（保留 `tok_emb[0]=0`）、输出头保持 FP32、加自环偏置、平滑 `prior_log` 并补全容量约束（双端同步）、特权 Critic 改 SDPA 并彻底隔离梯度、修补 Draw 对称平滑 |
| **2. RL 算法正确性与样本效率** | **7.1 / 10** | **P0 必现崩溃**：`264` 引入的 `self,self,opp` 2:1 混排在第 2 轮直接触发 `RuntimeError` 且 `pfsp_league` 槽位映射错位；**P0 必现崩溃/零命中**：`ema_logp_cache` 写入/读取 `:ordinary_width` 与 64 宽张量形状不匹配且被 `not has_special` 锁死 ~0% 命中；`compute_ema_td_lambda_wdl` 未滤除 `action_count <= 1` 强制步；`SearchAdvice` 稀疏根池在 `search_step_scale <= 1.5` 保护下被静默缩水（应跨步均匀循环而非单步放大） | 修复 `slot_opp_ids` 全链路映射、重构 GPU 驻留 `ema_logp_cache`、补齐 TD($\lambda$) 强制步过滤、将重分析批次跨 PPO 步均匀循环 |
| **3. 状态/动作表示与游戏规则覆盖** | **8.0 / 10** | `teamHasThroughWardLethal` 在敌方有守护+主战者圣盾时误减 0；破盾攻击特征混用原始/修正伤害；`PlayCard` 用静态 `TacticalRole.HasStorm` 误报条件疾驰斩杀；缺失 `free_super_evolve`、独立 `ManualEvolvedThisTurn` 与主战者减伤上限数值；`SelectMode` 隐藏分支语义；`OmegaHistoryPilot` 未透传 `maskedZeroShotCardIds` 且非自回归模式下强选 `MaxSelect` | 修复 3 处动作特征逻辑 BUG、补齐 3 项 WB 核心局势信号、为 `SelectMode` 补充结构化分支能力位、透传零样本掩码并修补非自回归可选抉择早停 |
| **4. 搜索算法与自博弈/重分析质量** | **7.6 / 10** | `OmegaSearchReanalysis` 按 `Lineage` 复用粒子滤波器导致同块 4 局互相污染信念；`OmegaHistoryPilot` 对手节点用含 `EntityId` 的 `CanonicalActionKey` 导致跨决定化世界动作边碎片化与重复推理；叶扩展盲目请求 `OmegaOutput.Full` 传输从未使用的信念张量；`maxSearchDepth` 在 `maxSearchTurns > 0` 时被静默覆写为 24；OTRAJ008 换牌辅助目标与额外回合边界未对齐 OTRAJ009 | 重分析按 `(Lineage, MatchSeed, FirstPlayer)` 隔离、对手暗手动作去 `EntityId` 规范化、新增 `OmegaOutput.PolicyValue` 精简叶传输、清理 `maxSearchDepth` 静默覆写、对齐 OTRAJ008 回合边界 |
| **5. 训练与推理吞吐 / 硬件效率** | **7.0 / 10** | **严重吞吐杀手**：`CudaTcpBatchClient` 在单卡 `pipelines=2` 下 `_idleDispatchers > 0` 持续误触发 50 µs 早刷把批大小切碎成 1–4；`Muon.step` 逐参数发射 ~400 kernel；`SymbolicAstEncoder` 每步重转 `int64` 3D 树表；`bel_prototypes` 8× 零列矩阵乘；`train_omega.py` 温度校准跑全模型 FP32；CUDA 守护进程 8× 过量锁页内存；`OmegaHistoryPilot` 搜索叶节点反复“分页再合并”且 `OmegaEncoder` 热路径多处 LINQ 分配；`run_v2_ppo_sprint` 每 4 轮同步 224 局晋升耗时偏高 | 修复 `_idleDispatchers >= _pipelines` 判据、按形状批量化 `Muon.step`、AST 桶内改 `.int()`、`bel_prototypes` 切片 `bmm`、校准改 `output_mode=2` + `autocast`、精简叶编码与守护进程锁页缓冲、放宽 `promotion_every=8` |
| **6. 工程简洁度与“立刻开训”就绪度** | **6.4 / 10** | 经过 60 轮审阅，代码出现明显“补丁叠补丁”：`264` 刚加的 `self,self,opp` 和 `ema_logp_cache` 未闭环即引入新崩溃；`train_policy_ppo.py` 仍背负 OTRAJ004–007 兼容代码；`omega_core.py` 残留 V1–V4 语义标志与死变量；若干离线校验/诊断（每轮全量 `verify_ppo_ratio_unity`、`online_columnar_view` 内存去重、训后 `value_turn_buckets` 扫描）拖慢每轮迭代 25–35% | **只修 P0/P1 并砍冗余，冻结新功能**：清理 OTRAJ004–007 死分支、跳过非必要全量重扫、明确“修完 P0/P1 立即上卡长训 50–100 轮”的硬停止线 |
| **综合加权评分** | **7.3 / 10** | 底层设计（AST 符号编码、战争迷雾隔离、不对称特权 Critic、SPO/PPO + PFSP）已达一线水准，但**当前存在 2 个 P0 级必现崩溃（均来自近期 263/264 补丁未闭环）与 1 个单卡碎批杀手**，必须先止血再开训 | 完成下述 P0 + P1 清单后，训练可稳定高效长跑，综合可达 **9.3–9.6 / 10** |

---

## 二、P0 级止血修复（不修无法正常跑完 2 轮训练）

### P0-1：修复 `self,self,opp` 2:1 混排导致的第 2 轮必现崩溃与 PFSP 槽位错位（补全 `264 §3.2.4` 闭环）
- **代码位置**：
  - [run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L470-L497) 与 [run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L534-L537)
  - [pfsp_league.py](file:///e:/text/reshadow/tools/reshadow_omega/pfsp_league.py#L125-L135)
- **问题根因**：
  - `264 §3.2.4` 在对手池只有 1 个历史快照（Iter 2–4 的常态）时，于 L472 构造 `self_slots = ["self", "self"]`，传给 C# 的 `opp_rnet` 有 **3 个槽位**（`[self, self, iter0]`），C# 写出的 `matches["opponents"]` 长度为 3。
  - 但下游三处仍硬编码假定 `self` 只占 1 个槽位：
    1. L535 断言 `len(matches["opponents"]) != len(opp_ids) + 1`（`3 != 2`），**第 2 轮采集刚结束就会直接抛出 `RuntimeError` 中断训练**；
    2. L487–488 给 `opp_ids[0]` 写入 `"opponentSlot": 1`（实际指向第 2 个 `self` 槽而非槽 2 的 `iter0`）；
    3. `pfsp_league.py:128` 用 `slot = match["opponentSlot"] - 1` 把自博弈槽 1 误记到 `iter0` 头上，却把真实 `iter0` 对局（槽 2）静默丢弃。
- **具体修复方案**（保留 264 的 2:1 `self,self,opp` 比例，向前闭环）：
  1. 在 `RolloutRequest` 中保存完整槽位表 `slot_opp_ids: list[str | None] = [None] * len(self_slots) + opp_ids`。
  2. L535 改为校验 `len(matches["opponents"]) != len(slot_opp_ids)`。
  3. L486–490 改为 `for slot, opponent_id in enumerate(slot_opp_ids): if opponent_id is not None: ...`，输出真实 `"opponentSlot": slot`。
  4. `PfspLeague.record_match_panel(match_evidence, slot_opp_ids)` 直接查 `opponent_id = slot_opp_ids[match["opponentSlot"]]`，为 `None`（自博弈槽）时跳过。

### P0-2：修复 `ema_logp_cache` 形状不匹配崩溃、~0% 命中率与前向期 D2H 同步（补全 `263 §6.1.1` / `264 §3.1.3` 闭环）
- **代码位置**：[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L1516-L1556)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L2588-L2591)
- **问题根因**：
  1. `_score_ordinary_policy` 总是把 `ema_logits` 填充回 `MAX_ACTIONS`（64）宽，因此 `ema_logp` 与 `log_probs` 恒为 `(B, 64)`。但 L1551 却写入 `ema_logp_cache[0][idx, :ordinary_width]`，L1525 读出 `(B, ordinary_width)` 后与 `(B, 64)` 的 `log_probs` 相减 —— **只要任意纯普通批次的 `ordinary_width < 64` 就会直接形状不匹配崩溃**。
  2. 因为单页结构化行（换牌/抉择，占 10–15%）随机混入每个 128 行批次，`has_special = bool(special.any())` 在 >99.9% 的批次中为 `True`，导致 L1520/L1550 的 `not has_special` 几乎永远不命中，**Epoch 2 白白重算整轮 `ema.shadow` 前向（浪费 ~25–30% PPO GPU 时间）**，也恰好掩盖了上述崩溃。
  3. L1551 在前向传播中同步 `.to(device="cpu", dtype=torch.float16)`，打断 GPU 流水线。
- **具体修复方案**：
  1. 将 `ema_logp_cache` 直接分配在 GPU 上（1 万行 × 64 × fp16 仅占 **1.28 MB 显存**！），初始化为 0，读写统一使用完整 `(B, MAX_ACTIONS)`，彻底去掉 `:ordinary_width` 切片。
  2. 移除 `not has_special` 门禁：对每个批次内的 `ordinary_rows` 独立按行命中/回填缓存；Epoch 2 只需对未缓存行（或仅 `special` 行）跑一次 `ema.shadow.encode_state`，普通行直接复用缓存，立省 ~25% PPO 训练时间。

### P0-3：修复 `CudaTcpBatchClient` 在单卡 `pipelines=2` 下 `_idleDispatchers > 0` 误触发 50 µs 碎批
- **代码位置**：[OmegaInference.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaInference.cs#L2082-L2133)
- **问题根因**：
  - 默认 `pipelines = 2` 用于重叠 TCP/SHM 传输，但在单 GPU 守护进程下同一时刻只有 1 条管线能持有 `w_lock` 执行推理，另一条管线必然处于空闲态（`_idleDispatchers == 1 > 0`）。
  - L2083 与 L2119 判断 `Volatile.Read(ref _idleDispatchers) > 0` 恒为真，导致每次合批等待窗口都被强压到 **50 µs** 并立刻刷空所有 bucket，把本可合并成 32–64 的大包切碎成大量 batch=1–4 的碎包排队卡在 Python `w_lock` 上，严重拉低单卡推理吞吐。
- **具体修复方案**（保留 `261/262` 的真饿死早刷与无 Windows 定时器等待）：
  1. 将 L2083 与 L2119 的条件从 `Volatile.Read(ref _idleDispatchers) > 0` 改为 `Volatile.Read(ref _idleDispatchers) >= _pipelines`——**仅当全部管线都空闲、GPU 真正饿着时才触发 50 µs 早刷**，同时保持 `pipelines = 2` 的收发重叠能力。
  2. **保留** L2096–2106 的 `SpinWait` + `Thread.Sleep(0)` 等待逻辑，**严禁重新引入 `CTS/CancelAfter` 或 `Task.Delay` 定时器**（遵守 `257/262/263` 的 Windows 15.6 ms 定时器禁令）。

---

## 三、P1 级核心提效与算法修正（显著提升收敛效果与训练速率）

### 3.1 神经网络架构与梯度质量

1. **修复 5 处 `nn.Embedding` 默认 `std=1.0` 淹没线性特征投影（25–40× 方差失配）**
   - **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L164-L165)（`tok_emb`, `depth_emb`）、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L597-L598)（`zone_emb`, `clan_emb`）、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L662)（`kind_emb`）。
   - **方案**：在 `__init__` 中对这 5 个 Embedding 显式 `nn.init.normal_(w, std=0.05)`，并**在初始化后将 `tok_emb.weight.data[0].zero_()`** 以维持 `padding_idx=0`（遵守 `259 §1.1.4`）。

2. **取消 `pol_logits`、`wdl_probs`、`deck_posterior` 的无意义 BF16/FP16 回降**
   - **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1126-L1128)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1234-L1236)。
   - **问题**：刚在 FP32 算完 `30*tanh` 和 `softmax`，又立刻 `.to(dtype)` 压回 BF16（7 bit 尾数导致策略 logit 量化误差达 0.08–0.25，WDL 概率误差 ~0.4%），紧接着损失函数和守护进程又 `.float()` 转回 FP32。
   - **方案**：直接保持输出头返回 `float32`，非法动作掩码统一用 `-1e9`（与 `261 §2.4.2` 对齐，且不动内部 matmul 的 dtype 契约）。

3. **修复 `belief` 槽位先验硬截断与容量约束缺失（Python + C# SIMD 双端同步）**
   - **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1068-L1073)、[OmegaInference.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaInference.cs)。
   - **方案**：
     - L1068 将 `torch.log(deck_posterior.clamp_min(1e-3))` 改为 `torch.log(deck_posterior + 1e-3)`：既消除 `< 1e-3` 候选卡的死区梯度，又将梯度上界锁在 `1e3` 以内（遵守 `259 §1.1.1` 防信念梯度尖峰，同时保留 `264 P0-7a` 的 `candidates & (deck_posterior > 0.0)` 拆分）。
     - `encode_state` 调用 `project_slot_capacity` 时传入对手已知剩余暗牌总数 `total_hidden_cap`（暗手槽数 + 牌库剩余张数），让容量投影真正守恒。
     - **强制约束**：上述两项改动必须同步更新 C# `NativeSimdInferencer`，保持双端数值误差 `< 1e-4`（`258/260` 契约）。
     - *说明*：关于 `ast_enc.id_residual` 是否取消 `adam_decay_exempt`，因训练端已存在显式 `id_reg_loss`（`262 P0-3`），若取消豁免须同步下调 `id_reg_loss` 避免双重过度正则化；**本轮建议保持现状，避免无谓调参**。

4. **修复 `ActionSetBlock` 自环偏置缺失、特权 Critic 梯度泄漏与 `Draw` 标签零平滑**
   - **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L501-L515)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L544-L549)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L846-L861)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1097-L1100)。
   - **方案**：
     - `smoothed_wdl_cross_entropy` 对 `label == 1 (Draw)` 改为对称平滑 `0.98 * logp[1] + 0.01 * logp[0] + 0.01 * logp[2]`（保持期望胜率 0，无推理导出契约变动）。
     - `compute_privileged_wdl` 在独立特权优化器模式下强制 `detach_public=True`，并将 `nn.MultiheadAttention` 替换为 QK-Norm + SDPA Cross-Attention（仅训练期生效，导出裁剪，零 C# 契约变动）；将 `encode_state` L1097 的 STE 分支条件由 `training_mode` 改为 `torch.is_grad_enabled()`。
     - `ActionSetBlock` 增加对角线每头可学习自环偏置（需同步导出至 `RNET` 与 C# SIMD；若不想动 `RNET` 格式可留作 Batch 2 后置项）。

### 3.2 RL 算法、搜索与编码正确性

5. **补齐 `compute_ema_td_lambda_wdl` 的强制单动作步过滤**
   - **位置**：[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L2053-L2170)。
   - **方案**：保留 `263 §4.3` / `264 §3.1.3` 的设计（继续复用 `model` 的 `precomputed_values` 避免离策略 EMA 滞后偏差与额外全量前向），仅补齐在 TD($\lambda$) 递推中应用与 GAE 一致的 `gae_free_mask`（跳过 `action_count <= 1 && page_count <= 1` 的强制步），消除强制单动作步带来的多余 $(1 - \lambda)$ bootstrap 衰减。

6. **修复 `OmegaSearchReanalysis` 跨局粒子滤波器污染与 `SearchAdvice` 稀疏批次覆盖**
   - **位置**：[OmegaSearchReanalysis.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaSearchReanalysis.cs#L46-L79)、[train_policy_ppo.py](file:///e:/text/reshadow/tools/reshadow_omega/train_policy_ppo.py#L1838-L1843)。
   - **问题**：同块 4 局共享同一 `Lineage`，重分析按 `Lineage` 复用带状态粒子滤波器会串局污染信念；训练侧当重分析根池少于 `n_batches * search_batch_size` 时，受 `search_step_scale <= 1.5` 保护（`259 §4.6`），后半段 PPO 步没有重分析梯度，导致有效蒸馏权重随样本量波动。
   - **方案**：
     - C# 改为按 `(prefix.Lineage, prefix.MatchSeed, prefix.FirstPlayer)` 分组，彻底隔离不同对局的粒子滤波器。
     - Python **严禁把 `search_step_scale` 上限放回 `4.0`**（防止 `259 §4.6` 的 4× 脉冲冲击破坏信任域）；改为将 `search_batches` 在每个 PPO epoch 内按 `search_batches[step % len(search_batches)]` **均匀循环覆盖全步**（固定缩放 `1.0`），并将 `reanalyzeBatchSize` 适度提至 `32`–`64` 提高 Tensor Core 利用率。

7. **修复 `OmegaHistoryPilot` 对手节点动作边碎片化、叶节点冗余传输与 `maxSearchDepth` 静默覆写**
   - **位置**：[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L451)、[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L616-L629)、[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L758)。
   - **方案**：
     - 对手 `dynamicActions` 节点的暗手动作键去掉 `EntityId`，改按 `(Kind, CardId, Cost, TargetKey, MaterialCardIds)` 规范化，彻底消除跨决定化世界的重复边与重复策略推理。
     - 新增 `OmegaOutput.PolicyValue`（仅返回 `3 + maxAct` 浮点数，跳过从未被树搜索读取的 `OpponentDeckPosterior` 与暗手槽分布），所有非根叶节点统一使用该模式，大幅削减 IPC 带宽与托管分配。
     - L451 将 `depthLimit = _maxSearchTurns > 0 ? 24 : _maxSearchDepth` 改为 `Math.Min(_maxSearchDepth, 24)`（同时**保留** `261–263` 刻意设置的 `sims <= 32 -> leafBatchSize <= 3` 与 `sims >= 64 -> _fastLeafEval = true` 保护默认值，不破坏低预算防碰撞与高预算直读价值）。

8. **修复 `OmegaEncoder` 3 处动作特征 BUG、补齐 WB 核心信号与对齐 OTRAJ008**
   - **位置**：[OmegaEncoder.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaEncoder.cs#L309-L310)、[OmegaEncoder.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaEncoder.cs#L447-L454)、[OmegaEncoder.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaEncoder.cs#L524-L564)、[OmegaEncoder.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaEncoder.cs#L1505-L1567)、[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L220-L384)、[OmegaTrainingPipeline.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaTrainingPipeline.cs#L2473-L2491)。
   - **方案**：
     - `EvaluateFaceThreat` 额外记录 `minDamageIgnoringWard`，修复“敌方守护 + 主战者圣盾”时 `teamHasThroughWardLethal` 误减 0 的问题。
     - 破盾最优攻击手判断（L563）改为比较 `EffectiveFaceDamage(dmg, Combat) == minFacePopDmg`。
     - `PlayCard` 立即疾驰判断（L524）去掉静态 `TacticalRole.HasStorm`，仅基于实际生效的疾驰词条，消除条件疾驰牌误报斩杀。
     - 利用 Token 1/2 空闲特征槽补齐 `free_super_evolve`、独立 `!own.ManualEvolvedThisTurn`、以及 `Symlog(leaderDamageCap + 1)` 与战斗/能力免疫分拆标志；为 `SelectMode` 补充结构化分支能力位。
     - `OmegaHistoryPilot` 透传 `maskedZeroShotCardIds`；在 `useAutoregressiveChoice == false` 且 `MinSelect < MaxSelect` 时增加早停阈值（对已训 OTRAJ009 模型则直接用默认的 `true`）。
     - `OmegaTrainingPipeline.cs`（OTRAJ008）按 `OmegaOnPolicyTrajectory.cs` 对齐：换牌记 `TurnNumber = 0` 并屏蔽换牌血量差辅助目标，用单调 `SegmentId` 替代 `turn.Turn > row.TurnNumber` 修复额外回合归属。

### 3.3 GPU 与 CPU 训练/推理吞吐提速

9. **按形状批量化 `Muon.step`（~400 → ~15 kernels/step）与完善 `ModelEma` 不可变 Buffer 共享**
   - **位置**：[omega_optim.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_optim.py#L101-L111)、[omega_optim.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_optim.py#L285-L335)。
   - **方案**：
     - `Muon.step` 先按参数形状分桶堆叠 `[K, rows, cols]`，在堆叠张量上一次性完成 NaN 安全（`torch.where`/`masked_fill_`，**绝不用 `mul_(0.0)`**）的动量更新、Nesterov 混合与批量 Newton-Schulz。
     - `ModelEma.__init__` 除已共享的 `ast_enc` buffer 外，一并共享其余模型级不可变 buffer（`card_is_token`、`card_clan_idx`、`entity_eye`、`_proj_feat_mask` 等）；`num_updates` 改为 GPU 标量避免跳过步误递增。**严格保留** GPU-`valid` 路径上的 NaN 安全 `torch.where`（绝不退回裸 `_foreach_lerp_`，防止 `0.0 * NaN = NaN`）。

10. **消除 AST `int64` 重复转换、`bel_prototypes` 8× 零列矩阵乘与 SFT 校准全模型前向**
    - **位置**：[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L258-L268)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L991-L997)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1227-L1229)、[train_omega.py](file:///e:/text/reshadow/tools/reshadow_omega/train_omega.py#L790-L802)、[train_omega.py](file:///e:/text/reshadow/tools/reshadow_omega/train_omega.py#L1009-L1022)。
    - **方案**：
      - `SymbolicAstEncoder._encode_ast_bucket` 直接把 `.long()` 改为 `.int()`（`nn.Embedding` 原生支持 `int32`），零额外静态显存占用即砍半临时索引带宽（完整保留 `264 §3.1.1` 的 `uint8` 静态显存压缩）。
      - `bel_prototypes` 改用按职业切片的 `torch.bmm`，消除 8× 零列矩阵乘；`score_actions` 预先算一次 `rel_key.int()` 供两层 `ActionSetBlock` 共享。
      - `train_omega.py:1009` 温度校准改用 `model.encode_state(..., output_mode=2)` + `torch.autocast`。
      - `train_omega.py:790` 仅当 `wdl_deck_dropout == 0` 且无逐 epoch 随机 `deck_drop_mask` 时，在 Epoch 1 缓存冻结 `anchor_model` 的 fp16 输出供 Epoch 2..N 复用（确保不破坏 `264 P0-6` 的 R-NaD dropout 对称性）。

11. **清理搜索叶节点三重拷贝、编码器 LINQ 分配、过量锁页内存与晋升频次**
    - **位置**：[run_v2_ppo_sprint.py](file:///e:/text/reshadow/tools/reshadow_omega/run_v2_ppo_sprint.py#L263-L270)、[OmegaHistoryPilot.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaHistoryPilot.cs#L623)、[OmegaEncoder.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaEncoder.cs#L384)、[OmegaOnPolicyTrajectory.cs](file:///e:/text/reshadow/tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs#L534-L549)、[omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py#L1936-L1940)。
    - **方案**：
      - 冲刺脚本保持 `promotion_backend = cuda`（遵守 `260 T7`，不退回慢速 CPU SIMD），改为将默认 `promotion_every` 从 4 放宽至 **8**（`259 §6.1` / `264 §四 #1`），直接砍半长训期间的同步筛查耗时。
      - `OmegaHistoryPilot` 搜索叶节点直接调用 `EncodeFullMainPhase`，跳过“分页再合并”三重拷贝；`OmegaEncoder` 干掉热路径 `.ToList()` / `.Any()` LINQ 分配，用 `[ThreadStatic]` 池化临时集合。
      - `OmegaCloseStatePool` 在 `PlayAsync` 抓拍时即刻写入（池内已有锁），消除首波 64–96 并发局 0% 续局的冷启动真空。
      - `serve_cuda_daemon` 将 `staging` 锁页动作容量从 `256 × 512` 修正为 `256 × 64`（实测已覆盖全部 `action_width <= 512` 的 `batch_cap` 上限），单卡立省 ~51 MB 锁页内存。

---

## 四、坚决做减法：应该砍掉/推迟的内容（打破“61 次审阅仍未长训”死循环）

1. **跳过非必要的每轮全量重扫**：
   - `train_policy_ppo.py:281`：当 `columnar_cache_dir is None` 且跨页行占比 `< 5%` 时，跳过 CPU 全量哈希去重构造 `online_columnar_view`，直接使用原 `tensors` 字典。
   - `train_policy_ppo.py:2365`：`verify_ppo_ratio_unity` 从 Iter 2 起仅对 512 行分层抽样重算 `score_actions`（保留全量 `encode_state` + `compute_privileged_wdl` 给 GAE），不再每轮全量重放全部结构化子步。
   - `train_policy_ppo.py:2685`：当 `validation is None` 时跳过训后 2,048 行 `value_turn_buckets` 诊断前向。
2. **清理已无价值的旧契约与死代码**：
   - 删掉 `train_policy_ppo.py` 中 OTRAJ004–007 兼容 struct/writer 与热路径分支（只保留 OTRAJ009）。
   - 删掉 `omega_core.py` 中 `SV2_RULE_FEATURE_START`、`compact_slots`/`compact_positions`、`use_checkpoint_semantics` 里被 V5 忽略的 12 个旧标志；删掉 `pfsp_league.py` 死方法 `matchup_weights`。
   - 修复 `distill_snapshot_pool.py:239` `_special_batch_loss` 硬编码 `wdl_weight=1.0, belief_weight=0.25` 的小 BUG，但**在长训出基线前不再扩展蒸馏或生态演化模块**。
3. **明确暂不做的大改动（等跑完首轮 50–100 轮长训后再看）**：
   - 不大改 C#↔Python 共享内存二进制协议为 SoA（先修完 P0-3 `idleEarlyFlush` 实测 GPU 利用率再决定）。
   - 不在 `GumbelSearchPilot` 上投入大改造（后续 Stage 5 自博弈直接统一到 `OmegaHistoryPilot` 维护一套即可）。
   - 不新增任何统计门禁、模型注册表、暴露审计、历史谱系或训练后诊断报表。

---

## 五、防反复横跳校准记录（对照 257–264 号文档）

在完成独立初稿后，已逐项核对 `257`–`264` 号文档，**主动撤回了初稿中 6 处会与近期刻意设计冲突的建议**，并细化了 4 处保护边界：

| 校准项 | 历史出处 | 撤回/保留决定与原因 |
|---|---|---|
| **PPO 每步 `.tolist()` 降频至每 4 步** | `249 / 261 / 262 / 263` | **已撤回**：保留每步 1 次融合 `.tolist()`，防止 BF16 在 3/4 步跳过 NaN/Inf 检查污染 AdamW，并维持即时 `cur_kl > 2.5 * target_kl` 刹车。 |
| **SFT BF16 移除 `is_finite.item()`** | `259 / 262 / 263 / 264` | **已撤回**：`AdamW` 尚无 GPU 侧真正跳过步进的守卫，移除 `.item()` 会导致非有限梯度永久污染 `exp_avg`/`exp_avg_sq` 与推进 scheduler。 |
| **`ModelEma` GPU-`valid` 路径改裸 `_foreach_lerp_`** | `260 / 261 / 263 / 264` | **已撤回**：IEEE-754 `0.0 * NaN = NaN` 会毒化 EMA 影子权重；仅保留共享剩余不可变 buffer 与 GPU 标量 `num_updates`。 |
| **`promotion_backend` 退回 `simd`** | `260 T7` | **已撤回**：CPU SIMD 跑 224 局慢 4–8× 且与 96 协程抢核；改为保留 `cuda` 并放宽 `promotion_every = 8`（`259 / 264`）。 |
| **`search_step_scale` 上限从 `1.5` 放宽至 `4.0`** | `259 §4.6` | **已撤回**：4× 脉冲重分析梯度会击穿 PPO 信任域；改为保持 `<= 1.5` 并将重分析批次跨步均匀循环。 |
| **`ema_td` 从 `model` 预计算价值改回 `ema.shadow`** | `263 §4.3 / 264 §3.1.3` | **已撤回**：保留 `model` 预计算价值以消除离策略 EMA 滞后与省去整轮前向（默认本就是 `terminal`），仅保留补齐 `gae_free_mask` 强制步过滤。 |
| **4 处细化保护边界** | `257–264` | `P0-3` 保留 `pipelines=2` 与无定时器等待；`OmegaHistoryPilot` 保留 `sims<=32 -> leafBatch<=3` 与 `sims>=64 -> _fastLeafEval=true`；`anchor_model` 仅在无随机 dropout 时跨 epoch 缓存；AST 仅在桶内 `.long()->.int()` 不增加静态显存。 |

---

## 六、推荐落地顺序（立刻止血，随后强行开训）

| 批次 | 内容 | 预计收益 |
|---|---|---|
| **Batch 1（必做，止血）** | **P0-1**（`slot_opp_ids` 全链路修复）、**P0-2**（GPU `ema_logp_cache` 修复）、**P0-3**（`_idleDispatchers >= _pipelines` 碎批修复） | 消除第 2 轮必现崩溃与形状崩溃；恢复单卡 GPU 批大小与 ~25% PPO 提速 |
| **Batch 2（高性价比信号与正确性）** | 5 处 Embedding `std=0.05` 初始化、输出头保持 FP32、`OmegaSearchReanalysis` 按三元组隔离粒子滤波、重分析批次均匀循环、`OmegaEncoder` 3 处动作特征 BUG 修复、`OmegaHistoryPilot` 对手暗手去 `EntityId` + `OmegaOutput.PolicyValue` | 显著改善前期收敛速度、策略/价值信噪比、搜索与重分析质量 |
| **Batch 3（纯提速与减法）** | 形状批量化 `Muon.step`、AST 桶内 `.int()`、`bel_prototypes` 切片 `bmm`、跳过非必要全量重扫、`promotion_every=8`、清理 OTRAJ004–007 死分支 | 端到端训练+采集吞吐再提 **1.4–2.0×**，代码更清爽 |
| **Hard Stop（硬停止线）** | **停止继续审阅与加功能，立刻启动完整 Stage 4→5 + 50–100 轮在线 PPO 长训**，以真实对弈胜率曲线作为后续唯一迭代依据 | 打破“61 次审阅仍未拿到强权重”的死循环 |
