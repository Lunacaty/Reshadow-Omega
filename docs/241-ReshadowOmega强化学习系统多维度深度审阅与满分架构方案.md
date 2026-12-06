# 241 · Reshadow-Omega 强化学习系统多维度深度审阅与满分演进方案

> **审阅范围**：基于当前工作树源码（`tools/reshadow_omega/*.py` 与 `tools/decksearch/Omega/*.cs`，对应 `README.md` 当前 `64×40` 实体、`20` 维动作、`OTRAJ007`、`RNETv215/v216/v217` 版本），从**第一性原理**独立审阅架构设计与代码实现，不参考任何历史审阅文档。  
> **审阅重点**：训练效果上限（棋力、泛化、收敛稳定性）与端到端训练/推理速率（GPU/CPU 利用率、数据管线吞吐、样本效率）。

---

## 一、多维度总览与综合评分

Reshadow-Omega 已经具备非常扎实且领先的底层设计：严格的战争迷雾隔离、可执行规则 Tree-Aware AST 零样本泛化、跨语言逐位对齐的纯 C# AVX2 推理、基于特权 Critic 的按回合非对称 PPO、以及 Gumbel-IS-MCTS 与 PFSP 联赛雏形。

但在**从“能跑通且正确”迈向“高吞吐、高样本效率、高棋力上限”**的工程与算法深水区，当前代码仍存在若干**P0 级隐蔽 Bug**、**关键训练信号失真**，以及**严重拖慢迭代速率的吞吐与统计瓶颈**。

| 维度 | 核心代码落点 | 当前得分 | 满分差距 | 核心瓶颈一句话总结 |
|---|---|---:|---:|---|
| **1. 状态表征与战争迷雾特征工程** | `OmegaEncoder.cs` | **7.8 / 10** | -2.2 | 墓地/放逐未 Token 化、缺失 `ctr:X`/护膜/攻击上限、PendingChoice 64 槽挤压、`FuseCards` 混叠、编码热路径高频 GC 分配 |
| **2. 神经网络架构与零样本泛化** | `omega_core.py` | **8.0 / 10** | -2.0 | `RMSNorm` FP16 溢出、全 Padding AST 卡 NaN、`ActionSetBlock` 负插值权、缺动作-场面 Cross-Attention、有状态缓存阻碍编译与并行 |
| **3. 在线 RL 算法、信用分配与优化工艺** | `train_policy_ppo.py` / `train_omega.py` / `omega_optim.py` / `distill_snapshot_pool.py` | **7.4 / 10** | -2.6 | `HybridMuonAdamW` 零初始化参数泄露与 QKV 漏切、PPO 每 Epoch 重置 LR/KL 刹车、`train_omega` 死刹车、多步联合 log-ratio 未归一化、蒸馏关掉 Card-ID Dropout |
| **4. 非完全信息树搜索与重分析质量** | `GumbelSearchPilot.cs` / `OmegaHistoryPilot.cs` / `OmegaSearchReanalysis.cs` | **7.2 / 10** | -2.8 | `ComputePublicStateHash` 纹章/ExArea 碰撞、TT 查询晚于全量编码、无回合内树复用、波次内同步阻塞抉择、重分析锁死深度 1 与 CPU SIMD |
| **5. 推理引擎与异构计算吞吐** | `OmegaInference.cs` / `omega_core.py` (Daemon) / `gpu_timeslice.py` | **7.0 / 10** | -3.0 | SIMD 逐 Token GEMV 未做 M-Tiling、Value/Policy 模式多余分配与计算；CUDA 守护进程锁内非固定内存拷贝、缺 TF32/BF16、Graph 缓存抖动、宽动作同步阻塞 |
| **6. 数据管线、IO 与训练循环效率** | `training_columns.py` / `train_policy_ppo.py` / `distill_snapshot_pool.py` / `OmegaOnPolicyTrajectory.cs` | **6.5 / 10** | -3.5 | `OnlineColumnarView` 懒加载被 `tensors[k][sub]` 击穿导致全列重复读盘、`page_to_state` 交错错位、Special 行 `B=1` 循环、蒸馏逐批 GPU 同步、采集 `Parallel.For` 饿死 GPU |
| **7. 联赛生态、对手调度与抗非传递性** | `pfsp_league.py` / `train_exploiter.py` / `OmegaCloseStatePool.cs` | **6.8 / 10** | -3.2 | `train_exploiter.py` 参数错配且未闭环注册、按对手/先后手补弱权重已写未用、PFSP 历史对手锁死 CPU SIMD、残局池锁内 $O(N)$ 扫描 |
| **8. 端到端闭环、晋升统计效率与健壮性** | `run_v2_ppo_sprint.py` | **6.4 / 10** | -3.6 | `shutil` 局部变量遮蔽必崩、Hoeffding 晋升门禁过严（56 块需 >69.8% 胜率，浪费 ~74% 算力）、忽略原子回滚仍跑晋升评估、投机采集与评估争抢 CPU |
| **综合总分** | 全栈 RL 系统 | **57.1 / 80 (71.4 / 100)** | **-28.6** | **架构底座扎实，修复 P0 缺陷 + 改造吞吐与统计闭环后可实现 3–8× 提速与显著棋力跃升** |

---

## 二、优先止血清单（P0 级确定性 Bug，建议立刻修复）

在展开各维度满分改造前，以下 **9 处代码逻辑 Bug** 会直接导致程序崩溃、梯度/数值污染或功能静默失效：

1. **`run_v2_ppo_sprint.py:536` `UnboundLocalError` 崩溃**：文件顶部 L18 全局导入 `shutil`，但 `main()` 末尾 L536 再次 `import shutil`，导致 Python 将 `shutil` 判定为 `main()` 局部变量。只要触发 `--persist-close-pool`、`--reanalyze-every`（L260）或投机采集失败/丢弃清理（L378/L381），立刻抛出 `UnboundLocalError`。**修复**：删除 L536 重复导入。
2. **`training_columns.py:437-452` 与 `train_policy_ppo.py:715, 922, 954, 1160` 懒加载击穿**：`OnlineColumnarView.__getitem__` 对大列每次都全量从 mmap 物化整个数组且不缓存，而 `privileged_logits`、`verify_ppo_ratio_unity` 和 `ppo_train_epoch` 多页分支仍写 `tensors[k][sub]`，造成 $O(N_{\text{batches}} \times N_{\text{rows}})$ 全盘重复物化；且 `load_otraj004_dataset`（L201-220）在检查缓存 `manifest.json` 之前就先把全部 `.otraj` 读入 RAM。**修复**：上述位置统一改用 `tensors.fetch_rows(k, idx)`，并在读 `.otraj` 前先命中缓存。
3. **`training_columns.py:467-472` 多页去重错位**：`write_online_columnar_cache` 用 `np.searchsorted(head_positions, np.arange(num_rows), side="right") - 1` 把续页绑定到前一个 `page_index == 0` 行。若多线程采集导致不同决策页交错落盘，续页会被静默绑定到错误的状态。**修复**：改按 `(file_idx, decision_id)` 映射（与 `train_policy_ppo.py:765` 对齐）。
4. **`omega_optim.py:115-134` Muon 零初始化泄露与 QKV 漏切**：
   - `omega_core.py:520, 524` 零初始化了 `bel_history_proj.weight` 和 `bel_card_query.weight`，但 `HybridMuonAdamW` 仅排除了 `ada_proj`，导致这两个矩阵进入 Muon，在第一步即被 Newton-Schulz 放大为全秩正交阵，摧毁零初始化稳定性。
   - `split_qkv=True` 仅匹配 `.qkv.weight` / `.tree_qkv.weight`，漏掉了 PyTorch `nn.MultiheadAttention` 的 `ast_transformer.*.in_proj_weight` 和 `priv_cross_attn.in_proj_weight`（`[3D, D]`），使其被错误施加 $\sqrt{3} \approx 1.73\times$ 纵横比放缩。
5. **`omega_core.py:285-287` `RMSNorm` FP16 溢出与 `L225-226` 全空 AST NaN**：
   - `RMSNorm.forward` 未升格 FP32 计算 `x.pow(2)`，在 `--fp16` 下 `|x| > 255.9` 即溢出 `Inf -> NaN`。
   - 默认路径 `deepAstAttention=False` 对无 AST 节点的白板/衍生卡（`ast_pad` 全 `True`）执行 MHA softmax 会产出 `NaN`，通过 `0.0 * NaN = NaN` 污染卡表。
6. **`omega_core.py:413, 739` 符号边界 Bug**：`ActionSetBlock.pointers` 用 `mix = self.null_mix.tanh()` 取值 $(-1, 1)$，当 `null_mix < 0` 时反向外推并放大缺失指针权重（应改 `sigmoid` 或 `abs().tanh()`）；历史权重 `recency = 1.25 - entity_feats[:,:,9] + 0.25 * entity_feats[:,:,10]` 未 `.clamp_min(0.0)`，可能翻转权重符号。
7. **`train_omega.py:676-684 vs 759` 死刹车与 `L540-550` 丢样本**：`kl_lr_target` 乘以 `0.85` 紧接着被 `CosineAnnealingLR.step()` 用 `base_lrs` 覆盖失效；`replay_bc_fraction` 切片覆盖 `batch[:-count]` 导致每 epoch 永久丢弃对应比例的活跃样本。
8. **`OmegaHistoryPilot.cs:1083-1086` 置换表哈希碰撞**：`ComputePublicStateHash` 对 `CrestArea` 哈希了 `cr.Life` 而非 `countdown`/`faith` 计数器，对 `ExArea` 仅哈希 `Count` 未哈希卡牌 ID 与费用，导致不同纹章倒数与 ExArea 盘面在树搜索 TT 中发生严重碰撞。
9. **`train_exploiter.py:122-128, 156-165` 端到端断链**：调用 `--omega-collect-onpolicy` 的位置参数与 C# 实际签名完全错位；`register_exploiter_in_league` 定义后从未调用；Manifest 遗漏架构维度且给 SIMD 设了 `ratioTol: 1e-4`。

---

## 三、分维度深度审阅与满分演进方案

---

### 维度 1：状态表征与战争迷雾特征工程（当前 7.8 / 10 → 满分方案）

#### 现存问题诊断
1. **关键对局信息缺失（限制策略上限）**：
   - **墓地与放逐区无实体感知**：`OmegaEncoder.cs` 仅把 `Cemetery.Count` 编为标量（L1229/L1497），`Banished.Count` 完全缺失。死灵（葬送/唤灵/复生）与依赖墓地种类/费用的体系无法获知自己墓地里有哪些随从。
   - **运行时状态属性不全（`WriteVisibleEntityToken` L1407-1499）**：缺失 `max_attacks_per_turn`（连击/二动随从与普通随从无法区分剩余攻击次数）、对手场面 `canHitAny` 与入场回合（`EnteredTurn`）、`cannot_be_targeted`（魔免）、`cannot_be_destroyed`（破坏免疫）、`immune_effect_damage`（效果伤免疫）、`damage_cap`（减伤上限）以及护符启迪就绪状态；最致命的是**自定义实体计数器 `ctr:X` 完全不可见**（`GumbelSearchPilot.HandSig` L2021 明确依赖 `ctr:X` 区分状态，但编码器仅读 `spellboost/fuse_count/countdown`）。
   - **主战者/全局信息缺口（L1140-1180）**：Token 0/1 仅编码 `barrier`，遗漏主战者 `immune_damage` / `damage_cap`；遗漏对手剩余 Extra PP 次数（`UsedEarlyExtraPp`/`UsedLateExtraPp`）、`foe.IsSuperEvolveUnlocked`、`foe.BonusPp`。
2. **64 槽预算在 `PendingChoice` 中被历史 Token 挤爆（L45, L1196-1317, L822）**：
   - 固定 3 槽 + 双方手牌最多 18 槽 + 双方场面 10 槽 + 纹章 + ExArea + 8 个历史槽极易达到 55–59 槽，导致 `EncodePendingChoice` 分配虚拟候选 Token（`zoneCode=14/15`）时溢出 64 槽而被迫退化为 `dstTok = 0`。
3. **动作特征瓶颈（`ActionFeatureDim = 20`）**：
   - **`FuseCards` 多素材混叠（L303, L480-493）**：仅将 `Materials[0]` 写入 `ActionDstTokens`，丢弃 `Materials[1..N]`，导致同首素材、同数量、同总费的不同融合组合对策略头完全不可区分。
   - **`EngageAmulet` 硬编码常量（L494-500）**：未反映启迪实际消耗的 PP（`af+8` 仍为扣费前 PP）。
   - **`EncodePendingChoice` 浪费 `af+8..19`（L749-758）**：沿用旧注释 `ActionFeatureDim = 8` 将角色标志压缩进单一浮点，浪费 12 维特征槽位。
   - **人工启发式耦合（L340-362, L599-608）**：`af+5` 留牌启发式含硬编码规则（`foe.Leader.Life > 10`、`BaseCost >= 5`），在强 RL 后期会诱导策略产生偏差。
4. **编码器热路径分配过重**：每次 `EncodeMainPhasePaginated` 分配 15+ 个数组/哈希表与 LINQ 闭包（L237-272, L327, L471）；`Value` 模式叶节点估值仍计算 `CanonicalActionKey` 字符串与 20 维动作特征；反复字符串查询 `s.Schema.Counter("...")`。

#### 满分改造具体方案
- **方案 1.1（实体槽位升级至 72/80 槽 + 优先级动态分配）**：
  - 在 `EncodePendingChoice` 时，先保留 `PendingChoice` 虚拟候选槽位，再用剩余槽位填充历史事件 Token（确保活跃抉择候选永不被历史 Token 挤出）。
  - 增设 **4–6 槽「己方墓地高价值随从摘要」**（按费用降序/去重编码 Top-K 随从 AST + 张数 `log1p(count)`，严格仅限己方公开墓地），直接补齐复生/唤灵卡组的战术盲区。
- **方案 1.2（补齐 48 维实体特征契约 `RNETv218`）**：
  - 扩展 `EntityFeatDim: 40 -> 48`，补齐：`max_attacks_per_turn - attacks_this_turn`（剩余可攻次数）、`cannot_be_targeted`、`cannot_be_destroyed`、`immune_effect_damage`、`damage_cap_norm`、自定义实体计数器聚合特征（`symlog(sum_ctr)` + `symlog(max_ctr)` + `has_ctr`）、对手 Extra PP 剩余标记与超进化解锁、双方 `symlog(Banished.Count)`。
  - 在 `OmegaEncoder` 静态初始化阶段缓存 `CounterId` / `KeywordId` 整型句柄，彻底消除热路径字符串字典查找。
- **方案 1.3（消除动作混叠与 `Value`-only 零动作编码）**：
  - `FuseCards` 改为类似 `PendingChoice` 的前缀序贯或池化多素材嵌入（在动作特征中编码素材费用分布/职业/种类，或为多素材融合生成虚拟聚合 Token）。
  - 新增 `EncodeStateOnly(state, viewer)` 专供 `OmegaOutput.Value` 叶估值路径调用，完全跳过合法动作展开、`CanonicalActionKey` 拼接与 20 维动作特征计算（预计降低搜索期编码 CPU 耗时 **45–60%**）。
  - 为 `OmegaEncoder` 引入 `ThreadLocal<EncoderScratch>` 池化 `entityIdToToken`、`cardIndices`、`feats` 与临时集合，消除热路径 LINQ 闭包与 GC 抖动。

---

### 维度 2：神经网络架构与零样本泛化（当前 8.0 / 10 → 满分方案）

#### 现存问题诊断
1. **数值与边界稳定性隐患**：
   - `RMSNorm.forward`（`omega_core.py:285-287`）未做 FP32 规约；
   - `SymbolicAstEncoder` 默认路径（L225-226）对全空 AST 卡有 NaN 风险；
   - `ActionSetBlock.pointers`（L413）`null_mix.tanh()` 可为负值；
   - `bel_history_proj` 权重 `recency`（L739）未做非负截断；
   - `load_compatible_state_dict`（L1174, L1224）在 `FEAT_DIM` 扩展时漏掉 `bel_ctx_proj.weight` 和 `cond_proj.weight`，导致旧权重静默随机初始化；
   - `use_checkpoint_semantics`（L1374）仅凭 `tree_rel_position_bias.weight` 推断 `deepAstAttention`，会丢掉单独开启的 `astTreeBias`/`astMetaRoot`。
2. **策略头表征瓶颈（无 Action-to-Entity Cross-Attention）**：
   - `score_actions`（L929-969）仅拼接 `src`、`dst`、`[CLS]` 后做 Action-to-Action Self-Attention。当一个动作涉及全局联动（如 AOE 清场计算、连击/增幅连锁、留费打多牌组合）时，动作 Token 无法直接 Attend 到场上其他随从或手牌其他牌，只能依赖 `[CLS]` 单向量瓶颈。
3. **架构可组合性与编译障碍**：
   - `self._last_state_sum` / `_last_full_emb` / `_last_x_cls`（L579-581, L880-887）把前向中间态挂载在 `Module` 实例属性上，破坏函数式纯度，直接阻碍 `torch.compile`、DDP 多卡与交替前向；
   - `transition_action` 非空时（L888, L964）先算 `aux_head` 又立刻覆盖丢弃。
4. **暗手信念梯度耦合**：`slot_capacity` 饱和时（L817-821）用 `slot_probs.clamp_min(1e-20).log()` 会导致低于 `1e-20` 处梯度截断，且把槽位 NLL 梯度强耦合进 `deck_posterior`。

#### 满分改造具体方案
- **方案 2.1（数值安全与架构配置显式化）**：
  - `RMSNorm.forward` 内部统一 `x_f = x.float(); rms = (x_f.pow(2).mean(-1, keepdim=True) + eps).rsqrt(); return (x_f * rms).to(x.dtype) * self.weight`；
  - `SymbolicAstEncoder` 对全 `True` 行自动强制保留位置 0（或直接默认启用 `astMetaRoot=True` 作为 RNETv217+ 标配）；
  - `ActionSetBlock.pointers` 将 `mix = torch.sigmoid(self.null_mix)`（或 `abs().tanh()`）；`recency.clamp_min(0.05)`；
  - 在 Checkpoint 元数据中写入显式 `arch_flags: dict`（而非靠 key 存在性猜测），并在 `load_compatible_state_dict` 补全 `bel_ctx_proj` 与 `cond_proj` 的列对齐拷贝。
- **方案 2.2（轻量级 Action-to-Entity Cross-Attention）**：
  - 在 `ActionSetBlock` 之前增加 1 层轻量 **Cross-Attention**（Query = 动作表示 `[B, K, D]`，Key/Value = 编码后的非 Padding 实体序列 `[B, S, D]`，含 `key_padding_mask`）。
  - 推理期实体 Key/Value 仅需投影 1 次（与 K 无关），在 C# SIMD 与 CUDA 上计算量极小（仅增加 ~6–8% FLOPs），但能让每个候选动作直接感知全场随从血量、守护、己方剩余手牌和纹章，显著提升斩杀、AOE 与多牌连携上限。
- **方案 2.3（函数式无状态前向 + `torch.compile` 支持）**：
  - 将 `_last_state_sum` / `_last_full_emb` / `_last_x_cls` 改为 `encode_state` 返回的 `StateContext` NamedTuple 字段，显式传给 `compute_privileged_wdl` 和 `compute_hl_gauss_logits`。
  - 在训练路径启用 `F.scaled_dot_product_attention`（FlashAttention / Memory-Efficient Attention），仅在契约对齐测试或导出验证时切换为显式 matmul，训练前向/反向可再提速 **20–35%**。
- **方案 2.4（解耦 `slot_capacity` 梯度与显式未知桶）**：
  - `project_slot_capacity` 对 `deck_posterior` 使用 `.detach()`（或 0.1× 梯度缩放）防止槽位噪声破坏牌库后验；在槽位分布中显式保留带平滑下界 $\epsilon = 10^{-5}$ 的「衍生/未知卡」logit 通道，消除 `clamp_min(1e-20).log()` 导致的梯度断层与蒸馏 KL 尖峰。

---

### 维度 3：在线 RL 算法、信用分配与优化工艺（当前 7.4 / 10 → 满分方案）

#### 现存问题诊断
1. **优化器与学习率调度缺陷**：
   - `HybridMuonAdamW`（`omega_optim.py:115-134`）未排除零初始化 `bel_history_proj`/`bel_card_query`，漏切 `in_proj_weight`；
   - `train_policy_ppo.py`（L1041-1042, L1358-1367）每个 epoch 都将 `kl_lr_scale` 重置为 `1.0` 并重新跑一遍完整 warmup + cosine decay，导致 Epoch 1 末尾触发 KL 刹车降速后，Epoch 2 第一步 LR 突然跳回峰值，引发策略震荡；
   - `train_omega.py`（L682 vs L759）的 `--kl-lr-target` 被 `CosineAnnealingLR.step()` 瞬间覆盖，实际为死代码。
2. **多步联合决策的 PPO 数学不一致**：
   - 换牌与多选决策在 `train_policy_ppo.py:843-848` 对 entropy 和 EMA magnet KL 按 `1/k` 归一化，但 `log_ratio = new_logp - old_logp`（L1215）仍是 $k$ 步之和。结果 4 张换牌或 3 目标抉择的 `|ratio - 1|` 和 `approx_kl` 放大 $k$ 倍，过早触发 `clipEps=0.15` 截断或全轮 KL 早停，导致换牌与多选策略学习严重滞后。
   - `mask_mulligan_heuristics`（L1098）仅在训练 epoch 清零 `act_feats[:,:,5:7]`，而 `verify_ppo_ratio_unity` 与采集端 `old_logp` 未清零，破坏初始 `ratio == 1.0`。
3. **价值目标与梯度竞争**：
   - `compute_ema_td_lambda_wdl`（L1468-1553）未应用与 GAE 一致的回合边界（`intra_turn_lambda=1.0`），导致单回合连出 5 张牌时终局 WDL 被错误衰减 $0.8^5 \approx 0.33$；且未在循环外预计算 `card_tables`（每 64 行重跑整张卡池的 AST Transformer）。
   - 13 个损失项（Policy + Public/Priv WDL + 3 项 Belief + Aux + HL-Gauss + Reanalyze）共用单一 `clip_grad_norm_(1.0)`（L1393），高幅值 Critic/Belief 梯度会直接压扁 Policy 更新步长。
   - `per-phase` 优势归一化（L695-702）当 `rem` 桶仅剩 1 条样本时未归一化，量纲失配。
4. **快照蒸馏与课程回放瑕疵**：
   - `distill_snapshot_pool.py`（L41, L333）在蒸馏期关闭了学生模型的 Card-ID Dropout，导致 `id_residual` 过度记忆教师输出，削弱零样本泛化；且在 `GradScaler` 跳过 step 时仍调用 `scheduler.step()`。
   - `train_omega.py`（L540-550）的 `replay_bc_fraction` 静默丢弃活跃训练样本。

#### 满分改造具体方案
- **方案 3.1（修复优化器与跨 Epoch 连续调度）**：
  - 在 `HybridMuonAdamW` 将 `bel_history_proj`、`bel_card_query` 加入 `is_emb_or_head` 与 `adam_nodecay`；将 `split_qkv` 匹配条件扩展至 `.in_proj_weight`（且校验 `shape[0] == 3 * shape[1]`）。
  - PPO 改为**跨全轮（`total_steps = ppo_epochs * steps_per_epoch`）统一余弦调度**，并将 `kl_lr_scale` 持久化跨 epoch 传递（仅当 `approx_kl < 0.5 * kl_lr_target` 时缓慢回升，类似 Schulman Adaptive KL Penalty）。
  - `train_omega.py` 中用独立的 `kl_scale` 因子或 `LambdaLR` 实现 KL 刹车，避免被 `CosineAnnealingLR` 覆盖。
- **方案 3.2（联合决策几何平均比率 + 分头梯度隔离）**：
  - 对 $k$ 步联合决策（换牌/多选），在 PPO 目标中使用**步均对数比率** $\bar{\Delta}_i = (\log \pi_\theta - \log \pi_{\text{old}}) / k_i$（等价于几何平均概率比 $r_i^{1/k_i}$），并在损失权重乘回 $k_i$（或保持与主阶段同权），彻底消除多步决策的过早裁剪与 KL 虚高。
  - **解耦主干与辅助头梯度**：对 Critic / Belief / Aux 传回主干的梯度施加可配置缩放（如 `0.25–0.5`）或采用分组梯度裁剪（先对 Policy Head + Backbone 裁剪，再对 Value/Belief 独立裁剪），防止辅助任务梯度淹没策略梯度。
- **方案 3.3（回合感知 EMA-TD($\lambda$) + PopArt / 价值归一化 + 蒸馏加固）**：
  - 在 `compute_ema_td_lambda_wdl` 中复用 `turn_number` 边界（同回合 `lambda_step = 1.0`），并在函数入口一次性 `with torch.no_grad(): card_tables = ema_model.compute_card_tables(...)`（同改 `turn-bucketed eval` L1935）。
  - `distill_snapshot_pool.py` 为学生默认开启 `apply_id_dropout=True`，并仅在 `scaler.get_scale()` 未下降时调用 `scheduler.step()`。
  - `train_omega.py` 修复 `replay_bc_fraction` 游标步进为 `batch_size - bc_count`。

---

### 维度 4：非完全信息树搜索与重分析质量（当前 7.2 / 10 → 满分方案）

#### 现存问题诊断
1. **置换表（TT）碰撞与前置开销倒挂（`OmegaHistoryPilot.cs`）**：
   - L1083-1086 `ComputePublicStateHash` 哈希 `CrestArea` 的 `cr.Life` 而非 `countdown`/`faith`，且忽略 `ExArea` 卡牌实体，导致严重哈希碰撞；`own.Hand` 未排序，降低置换命中率。
   - L415-439 在检查 `transposition` 和 `curNode.Children` **之前**就调用了全量 `EncodeMainPhasePaginated`（含 20 维动作特征计算），导致内部节点命中也要付全额编码成本。
2. **搜索深度、树复用与敌方建模短板**：
   - `OmegaHistoryPilot` 每次出牌后直接丢弃 `rootNode` 与 `transposition`（L290-293），**无回合内树复用**——同一回合连续打 4 张牌，前一步展开的后代子树全部白算。
   - 敌方节点（L903-911）始终贪心 `argmax(Priors)` 且不做探索，但仍分配 `HistoryNode` 并执行 `OmegaOutput.Full` 评估；同时 `CompleteEnemyTailsAsync`（L685）在 6 步硬截断且缺少 `FlushFreeFaceAttacksAsync`，系统性低估高操作数对手的斩杀伤害。
   - 波次主循环中遇到 `PendingChoice` 时调用同步单条 `SettleChoicesGreedy`（L387, L784），阻塞整批并发波次。
   - `OmegaHistoryPilot` 在 Mulligan 与 PendingChoice 阶段完全无搜索；`GumbelSearchPilot` 在多选场景下重复调用 3 次相同的 `SelectPriorTopCandidatesAsync`（L1126/1163/1168）。
3. **搜索重分析（`OmegaSearchReanalysis.cs`）算力浪费**：
   - 硬编码 `new NativeSimdInferencer`（L29），无法利用 GPU；
   - `lock (restoreLock)`（L39-40）包裹了整局 Turn 0→T5..9 的回放过程，彻底串行化了多核 CPU；
   - 仅使用深度 1 的 `GumbelSearchPilot` 而非多步 `OmegaHistoryPilot`，生成的搜索教师质量受限。

#### 满分改造具体方案
- **方案 4.1（轻量状态哈希前置 + 修复碰撞 + 回合内子树复用）**：
  - 修复 `ComputePublicStateHash`：纹章哈希 `countdown`/`faith`/`ctr:X` 全部计数器，`ExArea` 逐卡哈希 `(CardId, EffectiveCost)`，`own.Hand` 按卡牌指纹排序后异或/累加。
  - **两阶段查找**：树下行时先仅用 `ComputePublicStateHash(state, viewer)`（耗时 <1 µs，零分配）查 `curNode.Children` 和 `transposition`；仅在真正需要扩展新节点或叶估值时才调用 `EncodeMainPhasePaginated`（或叶节点 `EncodeStateOnly`）。
  - **同回合子树复用（Intra-Turn Tree Reuse）**：若上一步选择的动作未结束回合且无随机抽牌/随机目标，直接把对应子节点提升为新 `rootNode` 保留既有访问计数与 Q 值（有随机事件时仅复用 TT 中匹配新哈希的节点）。
- **方案 4.2（全异步波次化抉择 + 敌方尾段补全 + 多步重分析）**：
  - 将 `OmegaHistoryPilot` 中的 `SettleChoicesGreedy` 纳入 `SettleChoicesBatchAsync` 统一波次推理，彻底消除波次内同步阻塞。
  - 敌方节点若仅用冻结策略响应，跳过完整节点扩展改走轻量采样（支持温度 $\tau=0.5$ 或 Top-2 抽样，避免对手总是确定性 argmax 导致己方过拟合），并在 `CompleteEnemyTailsAsync` 末尾接入 `FlushFreeFaceAttacksAsync`。
  - **升级 `OmegaSearchReanalysis.cs`**：(a) 移除粗粒度 `restoreLock`（或仅锁不可并行的工厂初始化）；(b) 支持 `--actor-backend cuda` + 64 并发 `async Task` 共享 CUDA 批推理；(c) 切换或可选 `OmegaHistoryPilot` 多步历史树（`depth=4..6`）生成高质量 Completed-Q 目标，配合 PPO 重分析损失实现真正的 AlphaZero-style 策略精炼。
  - 修复 `GumbelSearchPilot` L1126/1163/1168 的 3 次重复调用，并在 Sequential Halving 中把余数预算分配给当前 Top-2 候选。

---

### 维度 5：推理引擎与异构计算吞吐（当前 7.0 / 10 → 满分方案）

#### 现存问题诊断
1. **纯 C# `NativeSimdInferencer`（`OmegaInference.cs`）内存带宽受限**：
   - `EvaluateBatch` 只是 `for` 循环逐条调用 `Evaluate`，且 `Evaluate` 内部逐 Token 调用 `LinearSpan`（GEMV）。在 `d_model=256, L=6` 下，每层权重矩阵（数 MB）要从 L2/L3 重复读取 `activeLen`（~30–40）次，成为纯粹的 Memory-Bound 瓶颈。
   - `Silu` 和 `Softmax` 的 `MathF.Exp` 全是标量循环；`JointActs` 特征拼接与双线性项（L851-867）未向量化；未使用 `Fma.MultiplyAdd` 硬件指令。
   - `OmegaOutput.Value` / `Policy` 模式下每步仍堆分配 `new float[NumCards]`、`new short[maxTok]`、`new float[maxTok]`（L492, L516, L518）；`Policy` 模式仍计算 WDL 头随后丢弃（L804-815）。
2. **CUDA TCP 推理链路（`OmegaInference.cs` + `omega_core.py`）高开销与锁竞争**：
   - **Python 侧（`omega_core.py:1653-1701`）**：
     - 9 个非连续 Strided NumPy 字段在持有 `w_lock` 与 `gpu_slice` 期间做同步 H2D 拷贝（无 Pinned Memory）；
     - 未开启 TF32（`torch.set_float32_matmul_precision("high")`），Ampere+ GPU 损失 2–3× 矩阵乘吞吐；`--fp16` 硬编码 FP16 而非 BF16；
     - 默认 `OMEGA_INFERENCE_FIXED_BATCH=0` + `limit=8` 导致变长 Batch 迅速打满 Graph 缓存并永久退化为 Eager 模式（同时 `graph_safe_inference=True` 强制执行全部分支，反而比普通 Eager 更慢）；
     - `recv_exact` -> `bytes` -> `bytearray` 与 `astype(np.float32)` -> `tobytes()` 产生 4 次无意义内存拷贝。
   - **C# 侧（`OmegaInference.cs:1332-1755`）**：
     - 固定 `K=64` 协议导致任何 `ActionCount > 64` 的样本在 `EvaluateBatchAsync` 中**在调用线程同步跑 CPU SIMD**，阻塞整批普通样本发往 CUDA；
     - 固定 18 KB/item 传输帧，哪怕 `OmegaOutput.Value` 根本不需要 64×20 动作张量、或 `activeLen` 只有 20；
     - `pipelines = 2` 配合 `Thread.SpinWait(32)` 争抢同一 `Channel`，把小波次撕裂成半尺寸 Batch 并空烧 CPU；`EvaluateBatchAsync` 把已成批的数组拆成单条 `SubmitAsync`，平添每条 Semaphore/TCS/Dict 开销。

#### 满分改造具体方案
- **方案 5.1（C# SIMD 推理引擎 3–5× 提速）**：
  - **Token-Tiled Mini-GEMM（M-Blocking）**：把 `LinearSpan` 升级为 `LinearBatchTokens(float* X, int M, int K, float* W, int N, float* Y)`，按 `MR = 4` 或 `6` 个 Token 为一块，一次加载权重向量 `W[n, k..k+8]` 并同时对 `MR` 个 Token 执行 `Fma.MultiplyAdd`，直接将权重内存带宽消耗降低 **4–6×**。
  - **快速向量化 `FastExp` / `FastSilu`**：用 5 阶 Estrada/Cephes 多项式 AVX2 向量化 `Exp`（精度 `< 1e-6`，完全满足 `< 1e-4` 契约），消除 `LinearSiLU` 与 `Softmax` 的标量瓶颈。
  - **零分配路径**：非 `Full` 模式复用 `ThreadScratch` 临时缓冲区，彻底消除 L492/L516/L518 的每步堆分配；`Policy` 模式跳过 WDL 价值头。
- **方案 5.2（CUDA 守护进程与 TCP 协议升级 `OMG5`）**：
  - **开启 TF32 & 默认 BF16**：启动时 `torch.set_float32_matmul_precision("high")`，支持 BF16 的 GPU 默认优先 `torch.bfloat16`。
  - **锁外 Pinned 解包 + 零拷贝 IPC**：在 `w_lock` 外部完成全部 11 个字段到预分配 `pin_memory()` CPU Buffer 的解包，`w_lock` 内仅做 `non_blocking=True` H2D + Graph Replay；`recv_exact` 直接返回 `memoryview(bytearray)`。
  - **2 的幂次分桶 CUDA Graphs**：默认启用 `[16, 32, 64, 128, 256]` 固定 5 档幂次分桶（自动 Pad 到最近档位），彻底消除 Graph 缓存抖动，保证 100% 命中 CUDA Graph。
  - **变长紧凑协议 `OMG5` + 异步宽动作**：
    - `Value` 模式包头不发送 `act_feats`/`act_kind`/`act_src`/`act_dst`/`legal_mask`（单条流量从 18 KB 降至 ~8 KB，带宽减半）；
    - 支持可选 `K=128` 档位或把超宽动作异步投递到 `Task.Run(() => _simdFast.Evaluate(...))` 与 CUDA 批次并发执行，绝不阻塞主批发送；
    - 取消双 Pipeline 争抢，改为单 `DispatchLoopAsync` + `ValueTask` 批量入队（`TryRead` 贪心凑批 + 轻量 `AutoResetEvent`/`Task.Delay` 替代忙等 `SpinWait`）。

---

### 维度 6：数据管线、IO 与训练循环效率（当前 6.5 / 10 → 满分方案）

#### 现存问题诊断
1. **PPO 数据加载与 GPU 利用率极低**：
   - `OnlineColumnarView` 懒加载被 `tensors[k][sub]` 击穿（见 P0 #2），且 `fetch_rows` 无 Pinned Memory 导致 `non_blocking=True` 退化为同步拷贝；
   - `train_policy_ppo.py`（L1149-1195）和 `distill_snapshot_pool.py`（L337-346）对所有 `special` 行（换牌、多选、多页）先在主批里白算一遍，再进入 Python `for` 循环以 **`B = 1` 逐条执行 GPU 前向/反向**，CUDA Kernel 启动开销淹没实际计算。
2. **隐蔽的 CPU-GPU 同步停顿（Sync Stalls）**：
   - `distill_snapshot_pool.py:183` 每批（包括每条 `B=1` special 行）调用 6 次 `float(value.detach())`，强制 GPU 流水线每步停顿；
   - `train_omega.py:721-725` 在 FP16+Muon 模式下逐参数执行 `bool(torch.isfinite(p.grad).all())`，每步触发上百次同步；
   - `distill_snapshot_pool.py`（L80-95, L310-352）在 `epochs >= 2` 时每轮重跑全部 $K$ 个教师模型前向（同一份静态轨迹重复算 $K \times E$ 次教师）。
3. **C# 采集端架构饿死 GPU**：
   - `OmegaOnPolicyTrajectory.cs:396-404` 用同步 `Parallel.For` 跑 4–16 个线程，每线程阻塞等待 `.GetAwaiter().GetResult()`。这把 CUDA 推理实际并发度锁死在 $\le 16$（远低于最优 Batch 64–128），同时每 16 局设一次硬同步屏障（`captureBlockSize = 16`），长对局拖慢全部核心；
   - 写 `OTRAJ007` 未包 `BufferedStream`（L61-141），且整轮所有步全驻留内存再一次性落盘。
4. **多页 Padding 浪费**：`DecisionPages.actions`（`training_columns.py:41-58`）单页固定 Pad 到 64，批次里只要混入 1 条 3 页样本，全批 256 条全被 Pad 到 192 动作，策略头算力白白膨胀 3×。

#### 满分改造具体方案
- **方案 6.1（全异步高并发采集 Actor 架构）**：
  - 将 `CollectRealSelfPlay` 从 `Parallel.For(16)` 改造为 **`64–128` 路并发 `async Task` 协程池**（通过 `SemaphoreSlim(maxInFlightGames)` 控流，移除 16 局块级硬屏障，改为完成一局立刻补位下一局，保持统计分组不变）。
  - 这样单台机器即可稳定把 CUDA 推理 Batch 喂满到 `64–128`，预计纯在线采集吞吐直接提升 **3–5×**。
  - 轨迹写入改用 `BufferedStream(fs, 1 << 20)` + 逐局流式刷盘（消除 GB 级内存驻留），并并行化启动时的 `OmegaClosePrefixes.Restore`（L360-371）与预解析 `decks[]`（L482）。
- **方案 6.2（彻底消灭 `B = 1` 循环与同步停顿）**：
  - **结构化 Special 行按前缀展开批处理**：把换牌（每局 4 个条件步）与多选（$k$ 个条件步）展开为同长度微批，共享 1 次 `encode_state` 后批量送入 `score_actions`（单次 GPU Kernel 完成整批所有换牌/抉择打分），彻底删除 Python 逐条循环。
  - **长度分桶采样（Length-Bucketed Batching）**：按动作数/页数分桶（`K <= 32`, `33..64`, `>64`），避免单条宽动作样本把整个 256 批次 Pad 到 192 动作。
  - **延迟标量聚合**：训练/蒸馏循环内所有 metric 均在 GPU 上用 `0-d tensor` 原地累加，仅在 Epoch 结束或日志间隔执行 **1 次** `.cpu()` 同步；`train_omega.py` 复用 `train_policy_ppo.py` 的单次 `grad_norm` 有限性检查。
- **方案 6.3（蒸馏教师离线预缓存 + 固定内存异步预取）**：
  - `distill_snapshot_pool.py` 在 Epoch 0 开始前（当 `epochs >= 2`）将 $K$ 个教师的集成软目标（Top-K policy logits/probs + WDL + belief）一次性以 FP16 缓存到内存/mmap，后续 Epoch 直接读取，训练提速 **$3\text{–}6\times$**。
  - `OnlineColumnarView` 接入双缓冲 `pin_memory()` 预取线程，并修复 `load_columnar_splits`（L228）未关闭 mmap 句柄的问题。

---

### 维度 7：联赛生态、对手调度与抗非传递性（当前 6.8 / 10 → 满分方案）

#### 现存问题诊断
1. **Exploiter 机制未闭环**：`train_exploiter.py` 参数错配且未接入 `run_v2_ppo_sprint.py` 或 `pfsp_league.py`，当前抗非传递性仅靠静态历史快照，遇到循环克制生态（7 职业 RPS）容易局部过拟合。
2. **精细化补弱采样未接线**：`pfsp_league.py` 已实现 `opponent_conditional_matchup_weights`（L148-179）和 `weakest_strata_for`（L181-185），但 `run_v2_ppo_sprint.py:255` 只调用了粗粒度 `matchup_weights(opp_ids)`，丢弃了先后手与特定对手维度的补弱信息。
3. **对手池数据结构与硬件利用缺陷**：
   - `opponent.strata`（`pfsp_league.py:104`）按学习者版本无限追加永不裁剪，`next(reversed(...))` 混杂不同时代的统计；
   - Elo 锚定主模型为 1500（L87-89）导致历史对手分数漂移，且 Elo 未参与采样或淘汰；
   - `OmegaOnPolicyTrajectory.cs:337-339` 把所有 PFSP 历史对手硬编码为 CPU `NativeSimdInferencer`，即使主模型运行在 CUDA 上，历史对手的慢速 CPU 推理也会拖慢整局游戏。
4. **残局池锁竞争**：`OmegaCloseStatePool.TrySampleResumedRunner`（L131-150）在排他 `_lock` 内做两次 $O(N)$ 全表扫描加字典查找和 `Math.Sqrt`。

#### 满分改造具体方案
- **方案 7.1（真·闭环 PFSP + 轻量周期性 Exploiter）**：
  - 修复 `train_exploiter.py` CLI 签名与 Manifest 构造，并在 `run_v2_ppo_sprint.py` 中增加 `--exploiter-every N` 开关：每 N 轮自动针对当前主模型冻结权重，用 1–2 轮短程 PPO 训练一个专攻弱点职业/构筑的 Exploiter，验证其对主模型胜率 `> 55%` 后自动注册为 `role="exploiter"` 注入 PFSP 对手池（保持池中最多 2–3 个活跃 Exploiter）。
  - 在 `run_v2_ppo_sprint.py` 接线 `opponent_conditional_matchup_weights`，使每次采集真正按 `(opponent, learnerClan, oppClan, firstSeat)` 精准补齐当前模型的最弱对局与弱势先后手。
  - `pfsp_league.py` 改用滑窗（仅保留最近 5 代 learner 的 strata）并接入 `bradley_terry.py` 的锚点 Elo 作为全局可比评分与智能淘汰依据（保留高覆盖率、高多样性及对主模型仍具威胁的对手，而非简单 FIFO）。
- **方案 7.2（多模型共享 CUDA 推理守护进程）**：
  - 扩展 CUDA TCP 守护进程支持 `model_id` 槽位（例如常驻 1 个主模型 + 2–3 个活跃 PFSP 对手模型在显存中，单模型仅占 ~15–30 MB 显存），使采集时主模型与历史对手全部走异步 CUDA 批推理，消除混合对局的 CPU 拖尾瓶颈。
- **方案 7.3（残局池 $O(1)$ 采样）**：
  - `OmegaCloseStatePool` 维护 Fenwick Tree / 前缀和数组或按更新时机缓存权重分布，将采样从锁内 $O(N)$ 降至 $O(\log N)$ 或无锁快照采样。

---

### 维度 8：端到端闭环、晋升统计效率与工程健壮性（当前 6.4 / 10 → 满分方案）

#### 现存问题诊断
1. **晋升门禁样本效率灾难（全系统最大吞吐黑洞）**：
   - `run_v2_ppo_sprint.py:63-73` 采用分层加权 **Hoeffding-Bonferroni** 界：
     $$\text{radius} = \sqrt{\frac{\ln(40 \times \text{planned\_looks})}{2 \times \text{blocks}}}$$
   - 在默认 `promotion_blocks = 56`（224 局，28 个职业格各 2 块）、`planned_looks = 2` 时，$\text{radius} \approx \mathbf{0.1978}$。这意味着即便 `margin = 0.0`，新模型必须在单次 2-epoch PPO 更新后打出 **> 69.8% 胜率**（Look 1 更是需要 **> 78.0%**）才能晋升！
   - 实际健康的单轮 PPO 提升通常在 `+1% ~ +5%` 胜率之间，在 Hoeffding 界下几乎**100% 被判为 `insufficient-precision` 而丢弃**。结果每轮花 **224 局评估算力** 去否定 **80 局训练算力**（超过 **74% 仿真时间被浪费**），训练实质停滞。
2. **原子回滚与投机采集联动缺陷**：
   - `train_policy_ppo.py` 触发 `atomicRollback` 后仍返回退出码 0，`run_v2_ppo_sprint.py` 未检查 `atomicRollback.triggered`，依然拿回滚后的旧模型和旧模型自己打 224 局晋升赛。
   - `--overlap-rollout`（L366-383）在本地同机同时跑 16 核晋升评估 + 16 核投机采集，引发严重 CPU 过载争抢，且投机采集在候选注册入联赛前启动，对手采样口径滞后。
3. **进程冷启动与缓存未打通**：
   - 每轮迭代重复启停 4–5 个短命进程（`dotnet` 采集、重分析、Python PPO 冷启 CUDA/AST、多次 `dotnet` 评估），且 `run_v2_ppo_sprint.py` 生成的 PPO Manifest 未配置 `columnarCacheDir`，白白浪费已实现的列式缓存。

#### 满分改造具体方案
- **方案 8.1（用配对经验方差检验 / 序贯 SPRT 替代 Hoeffding）**：
  - 四局配对块（互换先后手+牌组）的块内得分差 $d_b \in [-0.5, 0.5]$ 实际经验标准差远小于 Hoeffding 最坏情况假设（$\sigma_{\text{emp}} \approx 0.18\text{–}0.25$ vs Hoeffding 隐含 $0.5$）。
  - **推荐分层配对 t 置信区间 / Empirical Bernstein + 非对称晋升策略**：
    - **快速主线迭代（非回归门禁 / Non-Regression Gate）**：单轮 PPO 更新只需证明「未显著退化」（例如配对 $t$-CI 下界 $> -0.02$ 且点估计 $\ge 0.0$），或采用 **SPRT（序贯概率比检验）** 检验 $H_0: p \le 0.48$ vs $H_1: p \ge 0.53$，平均仅需 **40–80 局** 即可做出高置信判决，样本效率提升 **4–6×**；
    - **里程碑硬门禁（每 4–5 轮）**：保留 224–448 局全量 28 格分层评估 + 固定跨代锚点 `bradley_terry.py` Elo 评分，严格把关长期单调进步，既不放过退化，也不扼杀小步快跑的 PPO 增益。
- **方案 8.2（打通常驻 Worker 与无浪费编排）**：
  - 检查 `ppo_report["atomicRollback"]["triggered"]`：若触发回滚，立刻跳过晋升赛与投机采集，自动衰减下一轮学习率并重新采样或复用安全状态。
  - 修复 `shutil` 遮蔽 Bug，自动在 PPO Manifest 中开启 `columnarCacheDir`，并为 `--overlap-rollout` 动态切分 CPU 核数（如评估 60% / 投机采集 40%，或在 CUDA 模式下分离 GPU 推理与 CPU 仿真）。
  - **长驻 Trainer / Actor 进程模式**：把 `run_v2_ppo_sprint.py` 演进为常驻 Python 进程（常驻 CUDA 上下文、预编译 AST 表与常驻 `CudaInferenceServer`），通过热加载权重（`reload_weights` RPC）驱动 C# 采集与评估，彻底省去每轮 10–20 秒的 CUDA/PyTorch 冷启动开销。

---

## 四、实施路线图与预期收益汇总

建议按 **3 个阶段** 推进，每阶段均有清晰可量化的验收指标：

| 阶段 | 实施内容（按性价比排序） | 预计工期 | 预期量化收益 |
|---|---|---|---|
| **Phase 1：止血与立竿见影提速** | 1. 修复全部 9 项 P0 Bug（`shutil`、`OnlineColumnarView`、`page_to_state`、`HybridMuonAdamW`、`RMSNorm` FP32、全空 AST NaN、`ActionSetBlock`/`recency`、`ComputePublicStateHash`、`train_exploiter.py`）<br>2. 替换 Hoeffding 为配对经验方差 / SPRT 晋升门禁 + 跳过回滚评估<br>3. 开启 TF32/BF16 + `serve_cuda_daemon` 锁外 Pinned 解包 + 幂次分桶 Graph<br>4. 修复 PPO 跨 Epoch 调度、步均联合 log-ratio、回合感知 EMA-TD($\lambda$) 与蒸馏 Card-ID Dropout | 2–3 天 | • 有效训练算力占比从 **~26% 提升至 >75%**<br>• PPO 训练循环提速 **2–3×**<br>• 彻底消除崩溃、TT 碰撞与梯度污染 |
| **Phase 2：吞吐大跃升与搜索精炼** | 1. `CollectRealSelfPlay` 改造为 64–128 路 `async Task` + 去掉 16 局屏障 + 流式 `BufferedStream`<br>2. `NativeSimdInferencer` 实现 Token-Tiled Mini-GEMM（4-row M-blocking + FMA + 向量化 `FastExp`）与零分配 `Value/Policy` 路径<br>3. 消灭 PPO/蒸馏中 `B=1` Special 循环与同步停顿；蒸馏教师离线缓存<br>4. `OmegaHistoryPilot` 轻量哈希前置 + 回合内树复用 + 异步波次抉择 + `OmegaSearchReanalysis` 接入 CUDA 与多步历史树 | 4–6 天 | • 纯在线自博弈采集吞吐提升 **3–5×**<br>• CPU SIMD 推理提速 **2.5–4×**<br>• 搜索有效模拟/秒（NPS）提升 **2–3×**<br>• 蒸馏多 Epoch 训练提速 **3–6×** |
| **Phase 3：棋力天花板与生态闭环** | 1. 实体表征升级（`RNETv218`：48 维特征 + 墓地高价值随从槽 + `ctr:X`/护膜/攻击上限 + `PendingChoice` 槽位优先 + 解决 `FuseCards` 混叠）<br>2. 策略头增加 1 层轻量 Action-to-Entity Cross-Attention + 函数式无状态前向 + `torch.compile`<br>3. 接入 `opponent_conditional_matchup_weights` + 多模型共享 CUDA 守护进程 + 周期性闭环 Exploiter 训练 | 5–7 天 | • 死灵/连携/复杂残局战术上限显著提高<br>• 裸网与搜索棋力在 28 职业格稳定突破当前瓶颈<br>• 7 职业非传递生态下抗克制鲁棒性显著增强 |

---

## 五、满分验收标准（Definition of Done）

当上述三阶段落地后，可通过以下硬指标验证各维度达到满分水平：
1. **正确性与数值零回归**：`--omega-contract-test` 全通过，Python 单元测试全通过，C#/Python 跨语言回放比率误差 `< 1e-4`（CUDA）/ `< 1e-3`（SIMD），FP16/BF16 下无 NaN，留出卡 0 暴露。
2. **吞吐与效率**：单卡（如 RTX 4060 / 4090）在线 PPO 采集 GPU 利用率稳定 `> 60%`，单轮 80–160 局采集 + 训练 + 门禁总墙钟时间较当前缩短 **3× 以上**，评估算力占比降至 `< 30%`。
3. **棋力与收敛**：在严格留出牌组 28 职业格评估及固定 5–6 跨代锚点 Bradley–Terry 体系下，连续 8–12 轮在线 PPO 呈现**单调可复现的 Elo 净增长**（95% 置信区间显著高于基线），且未见卡规则消融（Panel C）与 12 道战术残局（`12/12`）保持领先。

---

## 六、复核与实施记录（2026-12-03）

### 1. 属实性复核
- 9 项 P0 Bug 及各维度绝大多数源码级诊断均**完全属实**；仅两处细节存在细微差异：
  - `train_omega.py` 的 `CosineAnnealingLR.step()` 在常规步骤中使用递推公式（非直接以 `base_lrs` 覆写），0.85× 刹车在 `lr > eta_min` 时可生效，但未同步缩放 `eta_min` 导致低 LR 时被拉回；
  - `OmegaHistoryPilot.cs` 主循环确为先编码再查 TT，敌方尾段分支已前置 TT 查询。

### 2. 已落地修复与升级
- **全部 9 项 P0 Bug 清零**：
  - 删除 `run_v2_ppo_sprint.py` 末尾重复 `import shutil`；检查 `atomicRollback.triggered` 跳过无效晋升与投机采集；自动传入 `columnarCacheDir`；
  - `training_columns.py` 按 `(file_idx, decision_id)` 映射 `page_to_state` 消除交错错位；`train_policy_ppo.py` 先命中列式缓存再读盘，并将 `privileged_logits` / `verify_ppo_ratio_unity` / `ppo_train_epoch` 全量改用 `_fetch_rows` 消除懒加载击穿；
  - `omega_optim.py` 排除零初始化 `bel_history_proj` / `bel_card_query` 出 Muon 并将 `.in_proj_weight` 纳入 `split_qkv=True`；
  - `omega_core.py`：`RMSNorm` 升格 FP32；默认路径全空 AST 白板卡 NaN 保护；`ActionSetBlock` 改用 `null_mix.abs().tanh()`（同步导出与 C#）；`recency` 截断非负（同步 C#）；`load_compatible_state_dict` 补齐 `bel_ctx_proj.weight` 与 `cond_proj.weight`；
  - `train_omega.py`：同步缩放 `eta_min`、修复 `replay_bc_fraction` 步进不丢活跃样本、FP16+Muon 改为单次全局 `grad_norm` 有限性检查；
  - `OmegaHistoryPilot.cs`：修复 `ComputePublicStateHash` 纹章 `countdown`/`faith`、ExArea 卡牌实体与有序 `own.Hand` 哈希；
  - `train_exploiter.py`：修正 `--omega-collect-onpolicy` 位置参数顺序、自动推断模型架构维度、设 `ratioTol=1e-3`，并闭环调用 `register_exploiter_in_league`。
- **算法、搜索与吞吐升级**：
  - PPO 跨 Epoch 连续余弦调度与 `kl_lr_scale` 持久化、多步联合决策步均 log-ratio、`verify_ppo_ratio_unity` 同步 `mask_mulligan_heuristics`、回合感知且预计算 `card_tables` 的 EMA TD(λ)、单样本优势归一化保护；
  - `distill_snapshot_pool.py` 恢复学生 Card-ID Dropout、仅在 `GradScaler` 实际步进时调用 `scheduler.step()`、GPU 端累加指标消除逐批同步；
  - `omega_core.py` CUDA 守护进程开启 TF32/BF16、锁外连续解包与 pinned staging、2 的幂次分桶 CUDA Graph；
  - `run_v2_ppo_sprint.py` 新增 `--promotion-method`（`paired_t` / `sprt` / `hoeffding`）与 `--exploiter-every`；`pfsp_league.py` 对 `strata` 施以 5 代滑窗裁剪；
  - C# 搜索与推理：`OmegaHistoryPilot.cs` 主循环 TT 查询前置与 `EncodeStateOnly` 叶编码；`GumbelSearchPilot.cs` 消除多选 3 次重复先验排序；`OmegaSearchReanalysis.cs` 移除 `restoreLock` 串行瓶颈；`OmegaInference.cs` 非 `Full` 模式零堆分配复用缓冲、`Policy` 跳过 WDL 头、宽动作异步并发不阻塞 CUDA 批次；`OmegaOnPolicyTrajectory.cs` 写盘加 1 MiB `BufferedStream`；`OmegaCloseStatePool.cs` 升级为前缀和 $O(\log N)$ 二分采样；`OmegaEncoder.cs` 新增 `EncodeStateOnly`、`EncodePendingChoice` 槽位预留、`FuseCards` 多素材消歧特征与 `EngageAmulet` 真实启动费特征。
- **验证**：Python **93 项**单元测试全部通过（91 通过，2 项 Linux GPU 时间片跳过）；C# `DeckSearch` Release 编译 0 错误，`--omega-contract-test` 全部通过。
