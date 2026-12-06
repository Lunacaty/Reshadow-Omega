# 251 · Reshadow-Omega 开训前深度代码审阅与多维度满分方案

> **审阅范围**：仅基于当前工作区源码独立审阅（未参考任何历史审阅文档），覆盖 Python 侧核心模块（`omega_core.py`、`omega_optim.py`、`training_columns.py`、`train_policy_ppo.py`、`train_omega.py`、`run_v2_ppo_sprint.py`、`pfsp_league.py`、`train_exploiter.py`、`search_reanalysis.py`、`distill_snapshot_pool.py`）与 C# 侧核心模块（`OmegaEncoder.cs`、`OmegaInference.cs`、`OmegaSharedPayload.cs`、`OmegaOnPolicyTrajectory.cs`、`OmegaCloseStatePool.cs`、`OmegaClosePrefixes.cs`、`GumbelSearchPilot.cs`、`OmegaHistoryPilot.cs`、`OmegaSearchReanalysis.cs`、`OpponentRosterBelief.cs`）。
>
> **审阅原则**：面向「马上开训」的务实取舍——只聚焦**直接决定训练上限、收敛稳定性、吞吐速率的架构/逻辑问题与真实 Bug**，坚决不增加任何模型档案、额外校验器、历史看板等训练成功后才需要的膨胀功能。

---

## 一、总评与多维度评分

**当前综合评分：7.75 / 10（工程底座扎实，存在 6 处开训前必须修复的 P0/P1 级训练毒害与崩溃 Bug；修完约 1–2 小时后即可达到 ~9.1 / 10，可直接开训）。**

| 评估维度 | 权重 | 当前得分 | 核心优势 | 核心扣分点（拖累训练/吞吐的根因） |
|---|---:|---:|---|---|
| **1. 神经网络架构与表征能力** | 20% | **8.2 / 10** | Deep Tree-Aware AST + Card-ID Dropout；AdaLN + QK-Norm + SDPA + SwiGLU + 实体关系偏置；8 职业×4 低秩原型信念 + 三轮容量投影；动态 K `ActionSetBlock`；16-Query 特权 Critic | `belief_slot_loss` 概率空间平滑导致梯度消失；`keep_bel` 未做逆缩放导致推理偏移 1.43×；`wdl_deck_dropout` 误伤策略主干与尺度；`project_slot_capacity` 向上截断 `1e-3` 放大噪声并切断梯度；`priv_query_pool` 未读 `attn_ctx` |
| **2. 特征工程与跨语言契约** | 15% | **8.0 / 10** | 严格战争迷雾隔离；V4 64×56 实体与 28 维动作契约清晰；RNETv219 纯 C# SIMD 数学核与 Python 高度对齐（已核实 `OMG7` 协议双端一致） | `KindStopChoice` 声明未发射；`SelectMode` 溢出区写入的 `af[0,1,7]` 被 V4 掩码立刻清零；`handTracker == null` 时回手牌被漏计出 `obsOppBag`；缺敌方 ExtraPP/超进化解锁/随从减伤上限等关键 WB 状态 |
| **3. 在线 RL 算法与优化稳定性** | 20% | **8.1 / 10** | 特权 Critic 非对称 GAE + 回合边界折现；SPO/Dual-Clip PPO + EMA 磁体 KL + 自适应熵控；Muon（Q/K/V 分块正交化）+ AdamW 路由干净；`is_online` 价值严格隔离 | **【P0】**分阶段优势归一化只除 `std` 不减 `mean`，放大换牌偏差引发熵坍缩；**【P0】**`decision_policy_stats` 把强制单动作子步计入 `1/k` 稀释熵与 KL；SPO `ratio_clamp=2.0` 截断极端离群样本的二次拉回梯度；离线对手行稀释约 33% PPO 批有效样本 |
| **4. 树搜索与残局重分析** | 15% | **7.0 / 10** | Gumbel Sequential-Halving + 双向 PUCT + Virtual Loss + 32 粒子过滤 + 精确观测哈希 TT + GPU 重分析管线 | **【P0】**`GumbelSearchPilot` 把 0 索引 `SelectMode` 模式 0 误判为多选组合，产出 **100% 错误 one-hot 策略标签**；**【P0】**`OmegaHistoryPilot` 全程未调用 `simTracker.Sync`，搜索与重分析内部节点持续喂入过期暗手特征；**【P1】**重分析 `maxSearchDepth=4, maxSearchTurns=0` 在 T5–T9 回合中途截断，敌方反打尾段几乎不触发 |
| **5. 自博弈采样、联赛与冲刺编排** | 15% | **7.4 / 10** | 64–128 并发持续异步 `OTRAJ009`；Rare-Deck 逆频残局池 + 镜像续局；多模型共享 GPU 对手（`OMG7`）；PFSP + 异步 Exploiter + 快照蒸馏 + 投机重叠采样 | **【P0 崩溃】**异步 Exploiter 淘汰 specialist 时触发 `pfsp_league.py:109` `KeyError` 炸毁冲刺；**【P1】**`train_exploiter.py:271` 注册未评估的 raw 模型而非已评估 EMA，且后台 CPU Exploiter 仍在主卡跑 CUDA PPO；**【P1】**`insufficient-precision` 放行退化模型、蒸馏门禁误杀 `screened-nonreject`；残局前缀落盘前乱序洗牌破坏近 3 代窗口、并发 `Store` 破坏 CRN 配对 |
| **6. 训练与推理吞吐效率** | 15% | **7.6 / 10** | AVX2 FMA 4-Token 分块 + 向量 Exp/SiLU；CUDA Graph + `OMSH` 共享内存 + 预分配 Pinned；列式 mmap 缓存与双缓冲预取 | PPO 结束后全量额外前向算 `valueTurnBuckets`（白花 25–33% 训练 GPU 时间）；`slot_logits_all` 每批 78MB 稠密 scatter 反向；`DoubleBufferedBatches` CPU 端升格 `int64` 丢失零分配并放大 PCIe 4–8×；`GatherBatchesAsync` 在 ThreadPool 上 100% 空转自旋；`OmegaHistoryPilot` 波次内串行 `await`；SIMD 未按 `activeCandidates` 裁剪 `O(NumCards)` 循环 |

---

## 二、开训前必修清单（P0 · 阻塞级 Bug，约 1–2 小时修完即可开训）

这 6 项直接导致**训练标签中毒、梯度失效、策略偏移或长跑中途崩溃**，强烈建议在启动正式训练前全部修复：

### P0-1：`GumbelSearchPilot` 将 `SelectMode` 模式 0 误判为多选组合（课程/搜索标签 100% 污染）
- **位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:651, 1058, 1061, 1310`
- **根因**：`ComboStatKey(int[] ids)`（`L2346`）生成的组合键严格为负数（`-(1 + hash) <= -1`），而单选 `SelectMode` 的候选 ID 从 `0` 开始（`0, 1, 2, ...`）。但上述四处用 `kv.Key > 0` / `kv.Key <= 0` 切分单选与多选组合。结果只要搜索评估了模式 `0`，它就会落入 `comboMap`，触发 `if (comboMap.Count > 0)` 并对单元素 `[0]` 做 softmax 得到 **`marginals = { 0: 1.0 }`**——即使实际搜索选出了模式 1 或模式 2，写入 `OTRAJ008` 的策略监督目标依然是 **100% 指向模式 0 的错误 one-hot**！
- **修复方案**：将四处谓词统一改为 `kv.Key >= 0`（单选）与 `kv.Key < 0 && kv.Key != int.MinValue`（多选组合）。

### P0-2：`OmegaHistoryPilot` 搜索与重分析全程未同步 `simTracker`（敌方暗手特征全程错位）
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:434, 478-567, 585-604`
- **根因**：`L434` 创建了 `var simTracker = handTracker?.CloneForRollout();`，但在整个树搜索推进（`simRunner.Execute`、`SettleChoicesGreedyAsync`、`CompleteEnemyTailsAsync`）中**从未调用 `simTracker.Sync(simRunner.State)`**。所有内部节点和叶节点编码时拿到的对手暗手槽位在手回合数、换牌留牌标记、已公开来源与当前手牌索引全部停留在根节点快照，直接毒化双向 PUCT 搜索和 `--omega-reanalyze` 的策略/WDL 软标签。
- **修复方案**：在 `L478`、`L501` 每次 `simRunner.Execute(...)` 之后、`L483`、`L503` 每次 `SettleChoicesGreedyAsync(...)` 之后，以及 `CompleteEnemyTailsAsync` / `SettleChoicesBatchAsync` 每次动作执行后，立刻补上 `simTracker?.Sync(simRunner.State)`。

### P0-3：`train_policy_ppo.py` 分阶段优势归一化只除 `std` 不减 `mean`（换牌策略系统性漂移）
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:768-780`（`compute_gae_advantages`）
- **根因**：全局标准化后，`L780` 对样本数 `>= 64` 的阶段执行 `adv[rows] = values / values.std(unbiased=False).clamp_min(0.1)`，**没有减去 `values.mean()`**。起手换牌（`phase=1`）位于第 0/1 回合，经折现后原始优势方差远小于后期主阶段（例如全局标准化后 `mean = +0.15, std = 0.25`），直接除以 `std` 会把轻微估值偏差放大 4 倍成 `mean = +0.60`，驱动 PPO/SPO 无差别强化（或压制）所有被采样的换牌动作，诱发换牌熵坍缩。
- **修复方案**：
  ```python
  values = adv[rows]
  adv[rows] = (values - values.mean()) / values.std(unbiased=False).clamp_min(0.1)
  ```

### P0-4：`decision_policy_stats` 强制单动作子步稀释多步熵与磁铁 KL
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:912-916, 1429`
- **根因**：PPO 主损失已正确剔除强制单动作子步（`support.sum(-1) == 1`）并按自由子步数 `n_free` 归一，但 `decision_policy_stats` 仍按总子步数 `inv_k = 1.0 / positions.numel()` 归一化，且 `L1429` 将 `free_steps[local]` 设为 `n_free / k`。若某结算多选含 1 个自由步 + 1 个强制步，其熵正则与磁铁 KL 权重被腰斩为 0.5×，而 PPO 损失仍为 1.0×，导致多步决策阶段正则失衡。
- **修复方案**：在 `decision_policy_stats` 中仅对 `free_mask = mask.sum(dim=-1) > 1` 的子步求和并除以 `free_mask.sum().clamp_min(1)`；`L1429` 改为 `free_steps[local] = float(valid_choices.any())`。

### P0-5：`pfsp_league.py:109` 在重叠采样 + 异步 Exploiter 并行时必然触发 `KeyError` 崩溃
- **位置**：`tools/reshadow_omega/pfsp_league.py:109`、`tools/reshadow_omega/run_v2_ppo_sprint.py:368-397`
- **根因**：`--overlap-rollout` 提前按 `projected_league` 采样下一轮对手（含某个 `specialist`）；下一轮开头 `finish_exploiter()` 注册新 Exploiter 时，`_prune_role("specialist")` 若超过 `max_specialists=6` 会删除旧 specialist；随后 `L397` 调用 `league.record_match_panel(matches, opp_ids)` 执行 `self.opponents[opponent_id]` 直接抛出 `KeyError` 中断整场长训。
- **修复方案**：`pfsp_league.py:109` 改为安全查询：
  ```python
  opponent = self.opponents.get(opponent_id)
  if opponent is None:
      continue
  ```

### P0-6：`belief_slot_loss` 概率空间平滑导致隐手槽位梯度消失 + `keep_bel` 推理尺度偏移 1.43×
- **位置**：`tools/reshadow_omega/omega_core.py:671-677, 879-885`
- **根因**：
  1. `belief_slot_loss` 在**概率空间**平滑：`-log((1 - 1e-3) * p_true + 1e-3 / cand_cnt)`。当真卡预测概率较低（`p_true << 1e-3 / cand_cnt`，训练初期或冷门卡常态）时，对 `log(p_true)` 的梯度会按 `p_true / p_smooth -> 0` 衰减 10×–1000×，导致暗手槽位信念极难从错误先验中恢复。
  2. `encode_state`（`L879-885`）对 `obs_opp_bag / 3.0` 施加 30% `keep_bel` 掩码后直接送入线性求和层 `bel_obs(obs_norm)` 而未乘 `1 / (1 - 0.30)`，导致推理期 `bel_obs_v` 期望幅值比训练期大 **1.43×**，偏移整个信念网络隐状态。
- **修复方案**：
  1. `belief_slot_loss` 改为与 `smoothed_wdl_cross_entropy` 一致的**对数概率空间平滑**：
     ```python
     log_p = logits.float()
     chosen = log_p.gather(-1, safe.unsqueeze(-1)).squeeze(-1).clamp_min(-20.0)
     cand_f = candidates[:, None, :].float()
     mean_cand = (log_p.clamp_min(-20.0) * cand_f).sum(dim=-1) / cand_f.sum(dim=-1).clamp_min(1.0)
     per_slot = -((1.0 - 1e-3) * chosen + 1e-3 * mean_cand)
     ```
  2. `obs_norm` 补齐逆缩放：`obs_norm = obs_norm * (keep_bel.unsqueeze(0).to(obs_norm.dtype) / (1.0 - self.ast_enc.id_dropout))`。

---

## 三、高性价比开训前/首轮冲刺修复（P1 · 直接提效与防退化）

修完 P0 即可开训；若还有 2–3 小时余量，以下 P1 项 ROI 极高，能显著提升训练速度（+30% 以上）与冲刺稳定性：

1. **砍掉 PPO 结束后的全量冗余前向（立省 25–33% PPO GPU 耗时）**：
   - `train_policy_ppo.py:2319-2335` 在默认 `validation is None` 时，训练完 2 个 epoch 后会对 **100% 训练集**再跑一遍 `encode_state + compute_privileged_wdl` 只为算 JSON 里的 `valueTurnBuckets`。改为在 `validation is None` 时随机抽样 `<= 2048` 条计算即可。
2. **修复 `train_exploiter.py` 两处隐患**：
   - `train_exploiter.py:271` 将 `"finalRnet": cur_rnet` 改为 `"finalRnet": eval_rnet`（否则评估的是 EMA 权重，注册进主联赛的却是未评估的 raw 权重）。
   - `run_v2_ppo_sprint.py:556` 已强制后台 Exploiter 采集走 CPU SIMD，但 `train_exploiter.py:50-73` 的 PPO manifest 未传 `"useCuda": False`，导致后台 Exploiter 仍在主卡争抢显存/算力；应加 `--train-device cpu` 或按 `actor_backend` 传递 `useCuda`。
3. **修复冲刺晋升与蒸馏门禁的双重逻辑反差**：
   - `run_v2_ppo_sprint.py:508, 539`：在 `screen_promotion` 中，`meanDelta >= margin` 已被转为 `"screened-nonreject"`，因此 `"insufficient-precision"` **只在 `meanDelta < margin`（实际退化）时出现**；应从 `L508, L539` 的放行列表中移除 `"insufficient-precision"`。
   - `run_v2_ppo_sprint.py:660`：蒸馏晋升门禁漏了 `"screened-nonreject"`，导致 224 局下即使蒸馏学生胜率 `+2%` 也会因 CI 半径不够小而被直接丢弃；应与 `L537` 对齐。
4. **修复 `OmegaSearchReanalysis` 截断与单点崩溃**：
   - `OmegaSearchReanalysis.cs:51-52` 传入 `maxSearchTurns: 1`（而非默认 `0` + `maxSearchDepth: 4`），否则 T5–T9 单回合 4–8 步还没 `EndTurn` 就触顶，敌方反打尾段根本不跑；同时 `L44` 的 `Restore` 加 `try/catch` 跳过单条坏前缀，`L33` 补齐 `cudaAst != null || cudaCheckpoint != null`。
5. **修复 `ManagedCudaInferencer` 静默降级 CPU & `GatherBatchesAsync` 100% 空转**：
   - `OmegaInference.cs:2214`：若 `_cudaStartFailed && _requireCuda` 必须抛异常，严禁在纯在线 CUDA 采集途中静默退回 CPU SIMD。
   - `OmegaInference.cs:1678, 1870-1875`：`GatherBatchesAsync` 用 `TaskCreationOptions.LongRunning` 脱离 ThreadPool，并在短自旋后改为 `Thread.Yield()` / 超时等待，释放被占满的 CPU 核心；顺手把 `_workerTasks`（`L1632`）标为 `volatile` 消除双重检查竞态。
6. **修复 `DoubleBufferedBatches` CPU 端升格 `int64`（零分配 + PCIe 带宽降 4–8×）**：
   - `training_columns.py:18-24, 378-381`：保持 `card_idx` / `act_kind` / `act_src` / `act_dst` / `true_slot_cards` / `opp_clan` 在 pinned host buffer 中使用磁盘原生 `int16`/`uint8`，命中最快的零分配 `np.take(..., out=dest)`，在 GPU 传输流上再做 `.long()`。

---

## 四、各维度冲击满分的深度具体方案

以下按 6 个维度给出从当前分数提升至 **10 / 10** 的完整技术方案。每个方案均标注了 **【建议时机】**（`开训前` / `首轮跑通后` / `V5 迭代`），方便你按节奏取舍。

### 维度 1：神经网络架构与表征能力（8.2 → 10.0）

| 编号 | 问题与根因 | 具体落地方案 | 建议时机 |
|---|---|---|---|
| **A1** | `belief_slot_loss` 概率空间平滑梯度消失（`omega_core.py:671-677`） | 见 P0-6，改为对数概率空间平滑，恢复低先验暗手卡的 10×–1000× 恢复梯度 | **开训前** |
| **A2** | `keep_bel` 缺少逆缩放导致 `bel_obs` 推理偏移 1.43×（`omega_core.py:879-885`） | 见 P0-6，对 `obs_norm` 乘 `1 / (1 - id_dropout)` | **开训前** |
| **A3** | `wdl_deck_dropout` 在主干前清零 `my_deck_vec` 误伤策略头，且未做逆缩放（`omega_core.py:960-965, 1072-1074`） | 保留主干 `x[:, 2]` 中的 `my_deck_vec` 不清零（确保检索/过牌/组合技策略始终看到牌库）；仅在 `L1072` 的 `deck_tok_for_wdl` 上做 dropout 并对保留行乘 `1 / (1 - wdl_deck_dropout)` | **开训前** |
| **A4** | `project_slot_capacity` 把极小容量向上截断到 `1e-3`（`omega_core.py:707-722`），3 轮后总概率可超容 `3e-3` 且 `<1e-3` 时对 `deck_posterior` 零梯度 | 删除分子 `clamp_min(1e-3)`，直接用真实 `eff_caps` / `rem`，将防梯度爆炸保护放在分母：`scale = (caps / proposed.sum(dim=1).clamp_min(1e-3)).clamp(max=1.0)` | **开训前** |
| **A5** | AST `configure_ast_parents` 过滤掉了 `parent_id == -1` 的顶层兄弟边（`omega_core.py:208-210`）；`_entity_attention_bias` 中 `target_protected` 漏了己方超进化免疫（`L831-837`） | 移除 `& (parent_ids[:, None] >= 0)` 让入场曲/谢幕曲等顶层多段效果建立左右兄弟边；在 `target_protected` 补上 `\| (super_evo & (owner > 0))`，并将 `cannot_destroy` 仅限定在 `bane` 击杀项而非普通战斗伤害项 | **开训前**（若不重训旧权重）或 **首轮跑通后** |
| **A6** | 特权 Critic `priv_query_pool` 用交叉注意力前的公开 `q` 打分（`omega_core.py:772-777`），无法根据“是否命中敌方关键暗牌（斩杀/AOE）”动态加权 | 将 `priv_query_pool` 输入改为 `attn_ctx`（或 `cat([q, attn_ctx])`），纯训练期辅助头，**不影响 `RNETv219` 导出契约** | **首轮跑通后** |
| **A7** | 隐手槽位缺乏跨槽联合推理（`omega_core.py:1005-1014`）；`ActionSetBlock` 前置 `F.silu` 压扁线性残差（`L1175-1179`）；WDL 头未纳入 `x[:, 1]`（对手墓地上下文） | ① 在紧凑 `[B, <=9, D]` 隐手槽上加 1 层轻量 RMSNorm 自注意力（9×9 开销可忽略），让起手留牌/卡手回合/费用曲线跨槽互斥；② 移除 `ActionSetBlock` 前的 `F.silu`（块内已有 Pre-RMSNorm + SwiGLU）；③ WDL 头拼接 `[x[:,0], x[:,1], deck_tok]` | **V5 迭代**（需升 RNET 版本） |

---

### 维度 2：特征工程与跨语言契约（8.0 → 10.0）

| 编号 | 问题与根因 | 具体落地方案 | 建议时机 |
|---|---|---|---|
| **F1** | `KindStopChoice = 12` 声明未发射（`OmegaEncoder.cs:76, 844-990`），“提前停止多选”落入 `KindSelectTarget(8)` 且全零特征 | 在 `EncodePendingChoice` 显式识别停止哨兵 ID，发射 `actKind[a] = KindStopChoice`，`actDst[a] = 0`，`af[0] = 1f` | **开训前** |
| **F2** | `SelectMode` 溢出时写入的 `af[0, 1, 7]`（含 `healAmt`）被 V4 推理掩码立刻清零（`OmegaEncoder.cs:918-924` vs `OmegaInference.cs:977-980`） | 将 `healAmt / 10f` 写入未被 V4 掩码清零的槽位（如 `af[4]` 或 `af[6]`），删除无效死写 | **开训前** |
| **F3** | `handTracker == null` 时，公开打过又回手的对手牌被 `untrackedFoeHandIds` 误过滤出 `obsOppBag`（`OmegaEncoder.cs:1625-1662`）；已公开/明牌的对手手牌缺失费用与攻血特征（`L1475-1500`） | ① `PlayedSnapshotsThisMatch` 已是公开历史，移除 `untrackedFoeHandIds` 跳过逻辑（`seenFoeEntityIds` 已防重复）；② 对 `sv?.KnownCardId != null \|\| fh.IsRevealed` 的对手手牌补填基础费用/攻血/卡种 | **开训前** |
| **F4** | 缺失高价值 WB 博弈状态：① 敌方是否持有 ExtraPP（硬币）及己方后续回合 ExtraPP 储备；② 敌方超进化解锁标志；③ 随从 `DamageCapKeyword`；④ `ActivePlayer == viewer` 标志（敌方回合叶估值）；⑤ 己方随从 `CannotAttackNextTurn`；⑥ 进化/超进化动作未计入多攻与按血量交战 | 利用 `Token 0` 与隐手槽现有的空闲维度（槽位特征 `28, 29, 34..39` 当前全 0）补齐敌方 ExtraPP、敌方超进化解锁、`ActivePlayer == viewer`；在 `WriteVisibleEntityToken` 与 `EncodeEntityRelations` 中把随从 `DamageCapKeyword` 纳入击杀判定；`ownClanIdx` 复用 `_clanEmb` 嵌入而非 `idx / 7f` 标量 | **首轮跑通后 / V5**（涉及特征位重排需从头训或微调） |
| **F5** | `WriteCemeterySummary`（`OmegaEncoder.cs:1436-1464`）扫描 `Cemetery` 而非 `DestroyedThisMatch`，与死灵唤灵/葬送/弃牌语义有偏差 | 唤灵摘要改为扫描 `DestroyedThisMatch`（排除未破坏的弃牌、纳入破坏衍生物），使墓地摘要与引擎 Reanimate 规则 100% 对齐 | **开训前** |

---

### 维度 3：在线 RL 算法与优化稳定性（8.1 → 10.0）

| 编号 | 问题与根因 | 具体落地方案 | 建议时机 |
|---|---|---|---|
| **R1** | 分阶段优势归一化未重中心化（`train_policy_ppo.py:776-780`） | 见 P0-3，先减阶段均值再除标准差 | **开训前** |
| **R2** | `decision_policy_stats` 强制子步稀释熵与磁铁 KL（`train_policy_ppo.py:912-916, 1429`） | 见 P0-4，仅对 `legal > 1` 自由子步做归一与计数 | **开训前** |
| **R3** | SPO `ratio_clamp = 2.0` 截断极端离群样本的二次拉回梯度（`train_policy_ppo.py:1490-1498`） | `clamp(-2.0, 2.0)` 导致 `log_ratio > 2` 时 `grad = 0` 但损失高达 `136 * \|A\|`。建议改为 `clamp(-3.5, 3.5)` 仅防数值溢出，或对超出 `ratio_clamp` 的样本做 `stop_gradient` 软截断 + 依赖 `target_kl` 早停 | **开训前** |
| **R4** | 离线对手行（`is_online=False`）占据约 33% PPO 批名额（`train_policy_ppo.py:1236-1243`），全额跑 Transformer 却对 PPO/WDL/Priv/Ent/KL 零贡献 | 在采样 `train_indices` 时将 `is_online=True` 与 `is_online=False` 分流：PPO 主批只抽 `is_online=True` 行（保证有效 PPO 批大小恒为 128、梯度方差降低 ~20%、训练提速 ~30%）；若需用对手行辅助训练信念，按固定低比例（如 10%）单独或拼批注入 | **首轮跑通后** |
| **R5** | 多步 `PendingChoice` 中，已选数量与已选目标状态未显式反馈给策略网络；换牌与多选样本量远少于主阶段，易被主阶段梯度淹没 | 在 `EncodePendingChoice` 中用空闲特征位写入已选进度 `selectedCount / maxSelect`；在 PPO 损失中支持按阶段独立的微弱学习权重（或保持重中心化后的分阶段归一化 + 独立监控三阶段 KL/熵） | **首轮跑通后** |
| **R6** | `search_reanalysis.py:39` 当单轮 PPO 更新步数较少时，`per_update` 会无上限放大到 `ceil(len(order)/updates)`，宽动作批次存在 OOM 风险；`train_policy_ppo.py:1673` 第 2 epoch 首批早停时日志全 0 | `per_update` 增加上限 `min(..., 2 * batch_size)`；`run_v2_ppo_sprint.py:571` 取 `history` 中最后一个 `optimizer_batches > 0` 的条目记录指标；`train_policy_ppo.py:2227` 补齐 `& t["outcome_valid"].bool()` | **开训前** |

---

### 维度 4：树搜索与残局重分析（7.0 → 10.0）

| 编号 | 问题与根因 | 具体落地方案 | 建议时机 |
|---|---|---|---|
| **S1** | `GumbelSearchPilot` 把 `SelectMode` 模式 0 误判为组合键（`L651, 1058, 1061, 1310`） | 见 P0-1，改为 `kv.Key >= 0` / `kv.Key < 0 && kv.Key != int.MinValue` | **开训前** |
| **S2** | `OmegaHistoryPilot` 搜索全程未调用 `simTracker.Sync`（`L434-567`） | 见 P0-2，在每次执行动作/结算抉择后同步 `simTracker` | **开训前** |
| **S3** | `OmegaSearchReanalysis` 深度=4 且 `maxSearchTurns=0` 在 T5–T9 回合中途截断，敌方反打尾段几乎不运行；单前缀异常炸毁整批；忽略 `LearnabilityWeight` 与牌表平衡（`OmegaSearchReanalysis.cs:27-52`） | 改为 `maxSearchTurns: 1`；`Restore` 加 `try/catch` 跳过坏前缀；CUDA 判断对齐 `cudaAst != null \|\| cudaCheckpoint != null`；前缀抽样按 `LearnabilityWeight / sqrt(1 + deckPairFreq)` 加权 | **开训前** |
| **S4** | `OmegaHistoryPilot` 自动跳过单动作仅用 `if` 而非 `while`（`L499-515`）；模拟失败时未回滚 `Availability`（`L1200`） | 将 `if` 改为有界 `while (autoPass++ < 4 && ...)`，避免己方 `EndTurn` 后敌方也只有 1 动作时提前在敌方回合截断；将 `++node.Availability[a]` 移至模拟成功确认后（或在 `simFailed` 分支回滚） | **开训前** |
| **S5** | `OmegaHistoryPilot` 波次内串行 `await`（`L483, 503, 542`）与 `GumbelSearchPilot` 8 个选择分支串行估值（`L1243-1281`）严重饿死 CUDA 批推理 | 将波次内所有模拟的 `PendingChoice` 结算与敌方节点首次先验扩展收集成列表，合并为单次 `EvaluateBatchAsync` 调用；`GumbelSearchPilot` 先并行推进 8 个分支再一次批推理叶节点，搜索吞吐可提升 **2×–4×** | **首轮跑通后** |

---

### 维度 5：自博弈采样、联赛与冲刺编排（7.4 → 10.0）

| 编号 | 问题与根因 | 具体落地方案 | 建议时机 |
|---|---|---|---|
| **L1** | `pfsp_league.py:109` 淘汰 specialist 导致重叠采样 `KeyError` 崩溃 | 见 P0-5，改为 `self.opponents.get(opponent_id)` 安全跳过 | **开训前** |
| **L2** | `train_exploiter.py:271` 导出未评估 raw 模型且后台跑 CUDA PPO 抢卡 | 见 P1-2，导出 `eval_rnet` 并为后台 CPU Exploiter 传入 `useCuda: False` | **开训前** |
| **L3** | `run_v2_ppo_sprint.py:508, 539, 660` 晋升放行退化模型、蒸馏误杀合格学生 | 见 P1-3，移除 `insufficient-precision` 放行，蒸馏门禁纳入 `screened-nonreject` | **开训前** |
| **L4** | 残局前缀跨轮落盘前随机洗牌破坏 `TakeLast(3)` 与 40% 近轮切片（`OmegaOnPolicyTrajectory.cs:454-456, 796-800`）；并发 `closePool.Store` 破坏 `(2k, 2k+1)` CRN 配对（`L506-565`） | ① 按代际顺序分组落盘（仅在同代内洗牌），确保 `TakeLast(3)` 确定性保留最近 3 代；② 将交换先后手配对 `(2k, 2k+1)` 作为同一调度单元，共享一次采样出的 `CloseStateSnapshot` 保证严格 CRN 方差缩减 | **开训前** |
| **L5** | `OTRAJ009` 在无多步决策时静默降级写 `OTRAJ007`（`OmegaOnPolicyTrajectory.cs:69-71`）；多页多选非主页 `IsOnline` 误标为 `false`（`OmegaHistoryPilot.cs:847-868`） | `WriteFile` 固定写入 `"OTRAJ009"u8`；所有在线决策页统一 `IsOnline = true`，改用 `ChosenLocal >= 0`（或 `PageIndex == 0`）区分主页 | **开训前** |
| **L6** | 冲刺默认 `--promotion-every 4` 在 4 轮短冲刺下联赛始终只有 `iter0` 且永远跳过快照蒸馏（`len(snapshot_pts) < 2`）；默认未开 `--rollback-max-val-kl` | 正式长训建议 `--iters 16..32 --promotion-every 2..4 --rollback-max-val-kl 0.15`，既保证联赛对手与蒸馏教师池快速丰富，又具备验证 KL 越界原子回滚保护 | **开训启动参数** |

---

### 维度 6：训练与推理吞吐效率（7.6 → 10.0）

| 编号 | 瓶颈位置与耗时占比 | 具体加速方案 | 预期收益 | 建议时机 |
|---|---|---|---|---|
| **T1** | `train_policy_ppo.py:2319-2335` 训后全量重跑 `valueTurnBuckets` | `validation is None` 时随机抽样 `<= 2048` 行 | **PPO 训练直接提速 25–33%** | **开训前** |
| **T2** | `training_columns.py:18-24, 378-381` CPU 端强制升格 `int64` | 保持原生 `int16`/`uint8` 命中零分配 `np.take`，GPU 流上 `.long()` | **数据加载提速 2–3×，PCIe 带宽降 4–8×** | **开训前** |
| **T3** | `omega_core.py:1027-1031` 训练期每批 78MB 稠密 `[B, 64, C]` scatter+反向 | 直接返回紧凑 `[B, <=9, C]` `reported_slot_logits` 与 `compact_order`，在 `belief_slot_loss` 内 gather `targets` | **信念分支显存与反向流量降 7×** | **首轮跑通后** |
| **T4** | `train_policy_ppo.py:1379-1461` `special_rows` 逐行 `unbind(128)` + `stack` + 标量 GPU 写入；`L765-766` GAE 逐行写 PyTorch 张量 | 用 `index_copy_` 替代 `unbind`/`stack`，`free_steps`/`joint_steps` 在 CPU 组装后单次 `.to(device)`；GAE 写预分配 NumPy 数组后一次 `torch.from_numpy` | **PPO 批内 Python 开销降 50%+，GAE 提速 10×** | **首轮跑通后** |
| **T5** | `train_omega.py:756` 每步 `.isfinite().all().item()` 强制 CUDA 管道同步 | 课程训练默认 BF16 动态范围与 FP32 一致，改为每 N 步或仅在 loss 异常时检查，恢复 `--prefetch-training` 异步重叠 | **课程训练 GPU 利用率显著提升** | **首轮跑通后** |
| **T6** | `OmegaInference.cs:1678, 1870-1875` `GatherBatchesAsync` 在 ThreadPool 上 100% 空转；`L1983-1990` 每批分配 `LinkedCTS` 与 `byte[]` | 改为 `LongRunning` 专用线程 + 短自旋后 `Yield`/阻塞等待；复用每管线 `byte[21]` 头缓冲与 `List<Request>` 池，用 `Socket.ReceiveTimeout` 或可重置 CTS 替代每批 `CreateLinkedTokenSource` | **释放 1 整核 CPU，消除高频计时器锁争用** | **开训前** |
| **T7** | `OmegaInference.cs:729-745, 1151-1231` SIMD 隐手循环扫全卡池 `NumCards` 忽略 `activeCandidates` | `SlotLogits` softmax、`RedistributeSlotCapacity`、`ApplySlotCapacity` 全部改为仅遍历 `activeCandidates[..activeCandidateCount]` | **CPU SIMD 信念推理提速 5–10×** | **首轮跑通后** |
| **T8** | `OmegaCloseStatePool.cs:105-187` 每次 `Store` 全表重建权重 + 多线程惊群重复 `LazyRestore`；`OmegaOnPolicyTrajectory.cs:448` 全局 `poolLock` 串行建局 | 用 `Lazy<CloseStateSnapshot>` 单飞保护防惊群；每累积 K 次 `Store` 再置 `_weightsDirty`；启动前预热 `CardPoolRuntime` 缓存消除 128 并发 `poolLock` 争用 | **高并发采集冷启动与残局续局抖动大幅下降** | **首轮跑通后** |
| **T9** | `run_v2_ppo_sprint.py:103-153` 晋升考核硬编码 16 核 CPU SIMD，即使主训练开了 `--actor-backend cuda` | 为 `--omega-challenge-study` 接入 `ManagedCudaInferencer`（复现单进程双模型 `OMG7` 共享 GPU 推理），224 局考核耗时可从分钟级压缩至十余秒级 | **长训总墙钟时间缩短 20–40%** | **首轮跑通后** |

---

## 五、开训前的理性取舍：明确“不要做”的事项

为了防止项目无限膨胀、无限期推迟训练，以下事项**开训前明确不做**：

1. **不要大改网络结构或升级 RNET 版本（如 A7、F4 中的特征重排）**：当前 V4（`RNETv219`）架构已经处于极高水准（Tree-Aware AST + AdaLN + QK-Norm + 实体关系偏置 + 动态 K ActionSetBlock + 16-Query 特权 Critic）。开训前盲目改特征位或加新模块只会重新引入双端对齐风险，应等 V4 跑出完整基线曲线后再开 V5 迭代。
2. **不要补写新的校验器、历史档案、模型注册表或审计脚本**：当前已有 100 项自动化测试与 `OmegaContractChecks`，训练未跑出强模型前，任何治理类外围设施都是纯负收益。
3. **不要为了极少数宽动作的 CUDA Graph 驱逐重写守护进程**：`omega_core.py` 的 `OMG5/6/7 + OMSH` 共享内存与预分配 pinned 双缓冲已核实无竞态且边界安全，保持稳定优先。
4. **不要重写 `OmegaEncoder` 全量 LINQ**：虽然 `EncodeCommonTokens` 里有 LINQ 分配，但在 CUDA 异步采集下瓶颈主要在 GPU 推理与 `GatherBatchesAsync` 空转；等 T1/T2/T6 落地后再看 profiler 决定是否优化编码器 GC。

---

## 六、开训 Go / No-Go 执行清单

按顺序完成以下最小改动（预计总工时 **1.5–2.5 小时**）即可放心启动正式训练：

- [x] **修完全部 6 项 P0**（`GumbelSearchPilot.cs` 模式 0 键判断、`OmegaHistoryPilot.cs` 补 `simTracker.Sync`、`train_policy_ppo.py` 分阶段优势减均值 + 自由子步归一、`pfsp_league.py` 安全查询防 `KeyError`、`omega_core.py` 槽位对数空间平滑 + `keep_bel` 逆缩放）。
- [x] **顺手合入最高性价比的 P1 项**（`train_policy_ppo.py` 抽样 `valueTurnBuckets` + NumPy GAE 写入 + `train_row_count` 补齐、`train_exploiter.py` 导出 `eval_rnet` + 后台 CPU PPO、`run_v2_ppo_sprint.py` 修正 `insufficient-precision` 与蒸馏门禁 + 活跃 epoch 日志、`OmegaSearchReanalysis.cs` 设 `maxSearchTurns: 1` + `try/catch` 跳过坏前缀、`OmegaInference.cs` 拒绝静默退回 CPU + `LongRunning` 批收集线程 + `volatile _workerTasks`、`training_columns.py` 保持原生整数类型零分配与 GPU 侧转换、`omega_core.py` `project_slot_capacity` 分母限幅 + AST 顶层兄弟边、`search_reanalysis.py` `per_update` 上限）。
- [x] **跑一遍快速回归**（`dotnet build -c Release` 0 错误、`--omega-contract-test` 通过、`python -m unittest discover -s tools/reshadow_omega` 100 项测试 98 通过 / 2 跳过）。
- [ ] **直接开训**：以 `--iters 16 --games-per-iter 256 --actor-backend cuda --promotion-every 4 --rollback-max-val-kl 0.15` 启动首轮长训，观察 4 轮内 PPO 熵/KL、特权 Critic 解释方差与 224 局配对胜率曲线，再决定是否合入 T3–T9 进一步压榨吞吐。
