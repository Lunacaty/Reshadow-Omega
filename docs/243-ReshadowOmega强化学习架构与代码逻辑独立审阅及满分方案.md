# 243 · Reshadow-Omega 强化学习系统独立深度审阅与满分演进方案

> **审阅范围**：独立审阅 `tools/reshadow_omega/`（`omega_core.py`、`train_policy_ppo.py`、`train_omega.py`、`distill_snapshot_pool.py`、`omega_optim.py`、`search_reanalysis.py`、`pfsp_league.py`、`train_exploiter.py`、`run_v2_ppo_sprint.py`、`training_columns.py`、`gpu_timeslice.py`）与 `tools/decksearch/Omega/`（`OmegaEncoder.cs`、`OmegaInference.cs`、`GumbelSearchPilot.cs`、`OmegaHistoryPilot.cs`、`OmegaOnPolicyTrajectory.cs`、`OmegaCloseStatePool.cs`、`OmegaSearchReanalysis.cs`）全部核心源码。
>
> **审阅原则**：不参考历史审阅文档；**聚焦架构设计与代码逻辑**，一切问题诊断与满分方案均以**提升训练收敛效果、策略上限与端到端训练/推理吞吐**为唯一目标，不堆砌事后校验、历史归档或模型档案类需求。

---

## 一、多维度总评与雷达评分

| 评估维度 | 当前得分 | 权重 | 核心瓶颈一句话总结 |
|---|---:|---:|---|
| **1. 神经网络表征、AST 与信念架构** | **7.6 / 10** | 20% | 骨架先进，但编码存在关键状态盲区与硬编码启发式；信念网独立后验+均值注入丢失高阶不确定性；默认配置未激活深层 AST 树偏置与 Action FFN，且未用 SDPA 融合算子 |
| **2. 在线 RL 算法与信用分配** | **7.2 / 10** | 20% | 存在 4 处直接伤害梯度的隐藏 Bug（特权 Critic 30% 随机信念丢弃、样本内预热泄露、离策略对手胜负污染价值头、宽动作断层 TD 自举）及小样本分阶段归一化失真 |
| **3. 搜索算法与搜索-训练协同** | **6.3 / 10** | 15% | `EncodeStateOnly` 触发 CUDA 打包越界崩溃；历史树敌方节点未跑 PUCT；Gumbel 仅 1-ply 减半+微噪声贪心；重分析写死 CPU SIMD 且 16 模拟远低于分支因子 |
| **4. 联赛、探索与课程/蒸馏体系** | **6.5 / 10** | 15% | 78% 仿真算力被超高门槛晋升门禁吞噬导致训练停滞；PFSP `rnet_path` 崩溃 Bug 导致对手槽静默减半；Exploiter 预算极低且被磁体拉回目标 |
| **5. 训练管线与 GPU 计算效率** | **5.8 / 10** | 15% | PPO 每步 10+ 次、课程每步 4–5 次、蒸馏每特殊决策 6 次 GPU 同步停顿；特殊决策串行 `B=1` Python 循环；`--preload-training` 仍在 CPU 全量物化 18 列 |
| **6. 推理引擎与自博弈采集吞吐** | **5.5 / 10** | 15% | 采集端 `Parallel.For` + 16 局锁步屏障 + 同步阻塞把 GPU 批利用率锁死在 6–12%；非镜像对手强走 CPU；CUDA 守护进程每批 11 次 `pin_memory()` 分配 |
| **加权综合评分** | **6.57 / 10** | **100%** | **架构理念处于前沿（8.5+ 级设计），但被多处静默数值/算法 Bug、算力错配与 CPU/GPU 管线阻塞拖累了真实上限与训练速率** |

---

## 二、分维度深度诊断与满分（10/10）具体方案

### 维度 1：神经网络表征、AST 与信念架构（当前 7.6 → 满分 10.0）

#### 现有核心亮点
- Tree-Aware AST 离线烘焙、AdaLN Pre-RMSNorm + QK-Norm + SwiGLU、`DeckAttentionPool`、解耦动态 `K` 的 `ActionSetAttention` 及严格的战争迷雾隔离设计非常扎实。

#### 关键问题定位
1. **游戏状态编码存在明确信息盲区与硬编码偏置**（`OmegaEncoder.cs:340-362, 544-552, 1166-1548`）：
   - **激奏/结晶/爆能模式缺失**：`WriteVisibleEntityToken`（`:1478-1488`）把变体费用 `dispCost` 直接写进 `feats[o+2]`、差值写进 `feats[o+3]`，导致 7 费随从的 2 费激奏在特征上等价于「被减 5 费的本体随从」。
   - **关键词混并与关键状态缺失**：`ambush | intimidate` 混并在 `feats[o+18]`、`immune_damage | immune_combat_damage` 混并在 `feats[o+31]`；缺少 `max_attacks_per_turn`（连击/多攻随从盲区）、敌方 `canHitAny`（`:1515` 仅算己方）、`EnteredTurn`（召唤失调）、`untargetable`、`cannot_be_destroyed`、`free_evolve` 与自定义实体计数器 `X`。
   - **墓地/消失区身份完全不可见**：仅编码 `Cemetery.Count`（还冗余复制到每个实体槽 `:1538`），葬送/唤灵/复生/墓地联动体系无法判断墓地高费目标。
   - **多素材融合动作混叠与抉择位掩码压缩**：`FuseCards`（`:303-304, 480-508`）仅将 `Materials[0]` 写为 `dst`，不同多素材组合产生相同输入；`EncodePendingChoice`（`:803-805, 1559-1567`）把 4 个独立角色位压进单个浮点 `bits/15f`，而 `af+8..19` 却完全闲置；`SelectMode` 槽位溢出回退到 `0` 时特征跳变（`:834-840`）。
   - **主阶段动作特征内嵌无开关人工启发式**：`EncodeMainPhasePaginated`（`:340-362`）在 `af+5`/`af+6` 硬编码了诸如「0 费留连击」「5 费 AOE 敌方 <=1 随从扣分」等规则，且 `GumbelSearchPilot:809` 直接读取 `af+5 < -0.7f` 分配搜索预算，压制模型自主学习最优资源调度并破坏零样本泛化。
2. **AST 编码器默认退化与训练期冗余重算**（`omega_core.py:127-130, 214-266`）：
   - 默认 `deepAstAttention=False`，第 1 层 `tree_qkv`（初始门控仅 `0.25`）之后的 2 层 `ast_transformer` **既无树结构偏置也无任何位置编码**，实际把 AST 当成无序词袋。
   - 训练期每个 minibatch 对全卡池所有卡重跑 3 层 AST Transformer，即便该 batch 只涉及其中 30–50 张卡。
3. **信念网络表达力与不确定性传递不足**（`omega_core.py:531-552, 749-795, 830-866`）：
   - `bel_obs` 是单层线性词袋 + `bel_hid` 单层 MLP，各卡后验独立 `sigmoid`，难以建模「体系内强共现、跨体系强互斥」的牌库联合分布。
   - 暗手槽位向主干注入一阶期望嵌入 `exp_emb = slot_probs @ full_emb`（`:861`）：50% 扫场 + 50% 疾驰斩杀的均值向量既不像扫场也不像斩杀，丢失了**后验熵与多峰风险**。
   - 默认 `slot_capacity=False`（RNETv215）时，训练期 `reported_slot_logits` 不做 `deck_posterior >= 0.02` 截断而推理期截断（`:847-853`），存在训练/推理错配。
4. **策略头与特权 Critic 交互上限受限**（`omega_core.py:347-352, 409-414, 664-713, 965-992`）：
   - 默认 RNETv215 使用 `ActionSetAttention`（无 FFN），且无源/无目标动作（`act_src==0` 或 `act_dst==0`）会直接取 `[CLS_GLOBAL]` 参与 `src * dst` 双线性项污染打分。
   - 主干和动作注意力均使用手动 `matmul + masked_fill + softmax + matmul`，未调用 `F.scaled_dot_product_attention`（FlashAttention / CuDNN SDPA）。
   - 特权 Critic `priv_cross_attn`（`:701-703`）只用单个全局向量 `x_cls` 去查询对手暗手，无法让对手暗手解牌直接与我方场面具体随从交互。

#### 达到 10/10 的具体实施方案
1. **升级实体与动作特征契约（消除信息盲区与启发式耦合）**：
   - 将 `FEAT_DIM` 扩至 48（或回收冗余的逐实体 `Cemetery.Count` 槽位）：拆开 `ambush`/`intimidate`、`immune_damage`/`immune_combat_damage`，补齐 `play_mode_flag`（Normal/Accelerate/Crystallize/Enhance）、`max_attacks_per_turn`、`remaining_attacks`、`entered_this_turn`、`untargetable`、`cannot_be_destroyed`、`free_evolve`、敌方 `canHitAny` 及实体计数器 `X`。
   - 增加 **4 槽墓地关键实体摘要**（己方/敌方墓地最高费 2 张随从，解决唤灵/复生/葬送盲区）或墓地类型/费用直方图。
   - `EncodePendingChoice` 直接将 4 个角色位展开到 `af+8..11`，废弃 `PackRoleFlags` 单标量压缩；`FuseCards` 为多素材融合聚合所有素材的 Embedding 均值或顺序特征；**移除或完全可开关消融主阶段 `af+5/af+6` 人工启发式**，搜索预算改由策略熵或 Top-2 价值差动态触发。
2. **默认启用 Deep Tree-Aware AST + 批内活跃卡按需编码**：
   - 默认开启 `astTreeBias=True, astMetaRoot=True, astRelPos=True`，让 3 层 AST 注意力全程感知父子/兄弟有向边与先序相对距离（推理期离线烘焙，零推理开销）。
   - 训练期 `compute_card_tables` 增加 `active_card_ids` 切片模式（或对当前 batch 未出现的卡跳过反向传播，仅在 `own_deck_bag`/`obs_opp_bag` 稀疏非零列上构建梯度图），可减少 50%+ AST 反向开销。
3. **升级信念网络为「低秩体系联合后验 + 不确定性感知槽位注入」**：
   - 在 `bel_deck` 上引入低秩潜变量/混合专家头（$K=8$ 个隐含构筑原型 $\pi_k(h)$ 与原型卡表分布 $P(c|k)$ 的混合，或两层残差 MLP），显式捕捉同体系卡牌共现与互斥。
   - 默认启用 `RNETv217` 的 `slot_capacity` + `bel_history_proj`，并将 `project_slot_capacity` 从 1 步缩放升级为 **2–3 步 Sinkhorn 归一化**，消除训练/推理阈值错配。
   - 为每个暗手槽位额外拼接 **3 维信念不确定性特征**：`[normalized_entropy, top1_prob, threat_mass(AOE/Storm/Removal 期望)]`（可由 AST 表投影得到），并把 `top1` 与 `exp_emb` 门控融合，让主干明确感知「对手可能捏着解牌」。
4. **全面启用 `ActionSetBlock` + SDPA 融合 + 全序列特权 Cross-Attention**：
   - 默认升级为 `ActionSetBlock`（消除 `src/dst==0` 污染并增加动作 FFN），并在主干加入轻量 **Entity Pairwise Relation Bias**（如 `same_owner`、攻击力 ≥ 血量斩杀/白吃关系、是否具守护，仅一个 `[B, H, 64, 64]` 低成本查表偏置），大幅提升场面交换推理能力。
   - `V2TransformerBlock` 与 `ActionSetAttention` 统一替换为 `F.scaled_dot_product_attention(q, k, v, attn_mask=...)`，直接走 Ada/Ampere Flash/CuDNN 融合核。
   - 特权 Critic `priv_cross_attn` 改为用**我方场面+手牌+CLS Token（最多 16 个关键公开 Token）**作为 Query 去 Cross-Attend 对手真实暗手，并将 `self._last_state_sum` 等可变实例状态改为显式返回值（兼容 `torch.compile`）。

---

### 维度 2：在线 RL 算法与信用分配（当前 7.2 → 满分 10.0）

#### 现有核心亮点
- 回合内不折扣（`gamma=1.0, intra_turn_lambda=1.0`）仅跨回合折扣的领域 GAE、Dual-Clip PPO、换牌/多选联合对数概率、EMA 磁体 KL 正则以及 `HybridMuonAdamW` 的 QKV 分块正交化设计都非常对路。

#### 关键问题定位
1. **【严重 Bug】`privileged_logits` 触发 30% 随机信念丢弃且漏传 `zero_shot_mask`**（`train_policy_ppo.py:743-752`）：
   - `privileged_logits` 调用 `model.encode_state(..., training_mode=True)` 却未传 `apply_id_dropout=False` 和 `zero_shot_mask=zero_shot_mask`。根据 `omega_core.py:741, 771`，这会导致在计算确定性 GAE 基线 $V_{\text{priv}}(s_t)$ 时随机清零 30% 的对手牌库信念权重，且未屏蔽留出卡，直接向优势函数 $A_t$ 注入巨大噪声。
2. **【严重 Bug】`warmup_privileged_critic` 导致样本内 Critic 泄露与优势衰减**（`train_policy_ppo.py:781-795, 1894-1913`，`run_v2_ppo_sprint.py:385`）：
   - 在同一批训练轨迹 `t` 上先对特权 Critic 拟合 1 个完整 epoch，紧接着就用它对 `t` 计算 `V_priv` 与 GAE。过拟合的 Critic 会把真实终局残差 $R - V_{\text{priv}}$ 压扁，直接削弱有效策略梯度；同时它直接调用共享 `opt.step()`，污染了 PPO 开始前的优化器动量。
3. **【严重 Bug】离策略对手胜负污染价值头 + 宽动作断层轨迹 TD($\lambda$) 损坏**（`train_policy_ppo.py:1287-1303, 1584-1626`）：
   - `wdl_loss` 和 `priv_loss` 仅用 `outcome_valid` 掩码而**未用 `is_online` 掩码**。对战弱历史对手时，对手视角的失败轨迹会被当成主模型的价值标签拟合，拉偏 $V^{\pi_\theta}(s)$。
   - `compute_ema_td_lambda_wdl`（`:1585`）用 `is_online | (page_count > 1)` 筛选行，导致非镜像对局中对手的宽动作页被拼成残缺的「跳步轨迹」做反向 TD 自举。
4. **小样本分阶段优势归一化与熵控/KL 守卫失真**（`train_policy_ppo.py:722-735, 1016-1021, 1130, 1178-1179, 1406-1412, 1946`）：
   - `per-phase adv norm` 对仅 32–100 行的换牌/抉择桶强行做零均值单位方差归一化，既抹掉了胜率 >50% 时的真实正向均值，又把高噪声 Turn-0 换牌放大到与关键斩杀步同等梯度量级。
   - 自适应熵控 `observed_entropy` 未排除仅 1 个合法动作的强制回合（熵恒为 0），系统性拉低观测熵并把 `entropy_scale` 虚推偏高。
   - `verify_ppo_ratio_unity` 未按 `joint_steps` 归一化 KL，导致验证 KL 与训练 `targetKl` 量纲差 $k^2$ 倍；`ppo_train_epoch` 每 epoch 重置 `ema_kl_val` 且第 0 批因 `batches > 0` 守卫绕过 KL 早停；`kl_lr_scale` 每轮归 1 不继承。

#### 达到 10/10 的具体实施方案
1. **立即修复 4 处核心数学 Bug**：
   - `privileged_logits` 显式传入 `apply_id_dropout=False, zero_shot_mask=zero_shot_mask`。
   - **消除样本内预热泄露**：移除同批次 `warmup_privileged_critic`；改用**上一轮的冻结特权 Critic**（或对 `t` 按 episode 做 **2-fold 交叉预测** `V_priv`）计算本轮 GAE，特权头使用独立 AdamW 优化器，绝不污染主干动量。
   - `wdl_loss` 与 `priv_loss` 严格使用 `online_f = (is_online & outcome_valid)`（若想利用对手轨迹数据，必须按对手/主策略重要性权重或仅用于辅助表征，绝不直接混入 $V^{\pi_\theta}$）；`compute_ema_td_lambda_wdl` 仅对 `is_online` 轨迹执行反向自举。
   - 统一 `verify_ppo_ratio_unity` 与训练的 `joint_steps` 归一化口径；移除 `batches > 0` 绕过漏洞，在 `kl_lr_scale` 持久化到 `trainer_state.pt` 中实现跨轮平滑步长自适应。
2. **改进信用分配与优势归一化**：
   - 将小桶 `per-phase adv norm` 改为**全局标准化 + 阶段方差上限裁剪（或仅在桶样本数 ≥ 512 时启用分层标准化，且仅缩方差不强减均值）**，保留跨阶段真实信号强度。
   - 自适应熵控仅在 `legal_mask.sum(-1) > 1` 的非强制决策上统计 `observed_entropy`，并同步应用 `w_learn` 权重。
   - 引入 **PopArt / 价值分布化（HL-Gauss 或 Categorical WDL + 血差协同）** 与 **Cross-Turn GAE + 行动价值基线**：对于高随机性卡牌对局，特权 Critic 在预测终局 WDL 的同时，利用 `ema_td`（修复断层后，配合 $\lambda=0.85$）能显著降低长局（T8+）蒙特卡洛方差。
3. **升级策略优化目标（从标准 Clip PPO 走向更稳健的 SPO / PPO-EWMA）**：
   - 将硬截断 PPO 替换为或引入 **SPO（Simple Policy Optimization）**：$L_{\text{SPO}} = r_t A_t - \frac{|A_t|}{2\epsilon}(r_t - 1)^2$，在保持信任域的同时避免硬 Clip 在大优势动作上梯度突然归零的问题，实测在多轮 epoch 与高方差非完全信息博弈中比硬 Clip 样本效率更高。
   - 在 `HybridMuonAdamW` 中将不同形状矩阵按 `(M, N)` 分桶做**批量 3D `zeropower_via_newtonschulz5`**，并补齐 BF16 分支的梯度非有限跳过保护（`train_omega.py:760`）。

---

### 维度 3：搜索算法与搜索-训练协同（当前 6.3 → 满分 10.0）

#### 现有核心亮点
- 公共随机数（CRN）波次批处理、Danihelka `v_mix` Completed-Q 改进目标、换牌/多选联合对数概率回放具备很好的数学基础。

#### 关键问题定位
1. **【致命崩溃 Bug】`EncodeStateOnly` 击溃 CUDA 守护进程**（`OmegaEncoder.cs:674-685`、`OmegaHistoryPilot.cs:425, 513`、`OmegaInference.cs:1476-1481`）：
   - `OmegaHistoryPilot` 对叶节点调 `EncodeStateOnly` 生成 `ActionCount=0` 且动作数组为空的观测，但 `CudaTcpBatchClient.PackBatchRequest` 强行按 `maxAct=64` 循环读取 `o.LegalActionMask[a]`，必抛 `IndexOutOfRangeException`，连续 3 次触发守护进程重启后永久降级为 CPU SIMD！
2. **【搜索逻辑 Bug】`OmegaHistoryPilot` 敌方节点从未执行 PUCT**（`OmegaHistoryPilot.cs:904-914`）：
   - 敌方节点明明花费 `OmegaOutput.Full` 展开了 `HistoryNode` 并维护 `Visits/ValueSum/VirtualInFlight`，但 `SelectPuctAction` 直接短路返回 `argmax(node.Priors)`，导致搜索永远看不到对手的次优/反制解牌路线，白白浪费展开算力。
3. **`GumbelSearchPilot` 本质是 1-ply 贪心 Rollout，无法扩展多步战术深度**（`GumbelSearchPilot.cs:879-963, 1298-1467`）：
   - 仅在深度 0 做 Sequential Halving，后续动作全靠 `argmax(logits + U(-0.275, 0.275))` 贪心走完（微噪声无法翻越 2–5 的 logit 差距）；选择分支串行 `await` 拖慢整个 Wave；`TryFindExactEngineTerminalWin` 伤害上界过松（非定值伤害直接 +20）且内部 `GetAwaiter().GetResult()` 阻塞线程池；后手换牌模拟强制 `Turn=1, pp=1` 丢失后手多抽与 Extra PP 且 `reps ≤ 2`。
4. **TT 碰撞与搜索重分析失配**（`OmegaHistoryPilot.cs:1021-1120`、`OmegaSearchReanalysis.cs:29, 43, 66`、`search_reanalysis.py:29, 47-51`）：
   - `ComputePublicStateHash` 遗漏 `PlayedSnapshotsThisMatch`、暗手槽追踪属性与多个关键词，导致不同网络输入的节点在 TT 中发生别名覆盖。
   - `OmegaSearchReanalysis` 写死 CPU SIMD + 1-ply `GumbelSearchPilot`，默认仅 16 模拟（低于主阶段分支因子），且 `.otraj` 丢弃价值标签；Python 侧 `SearchAdvice` 截断丢弃 38% 根、对 `wdl` 用饱和 MSE（权重仅主价值损失 1/100）且忽略 `sampling_temperature`。

#### 达到 10/10 的具体实施方案
1. **修复 `EncodeStateOnly` 与独立 Value-Only 极简线协议**：
   - 新增 `OMG3` 精简载荷格式：`OmegaOutput.Value` 请求**完全不发送 5,376 字节动作张量**，仅发送状态部分（省 ~40% TCP 带宽与序列化开销），彻底根除越界崩溃。
2. **统一升级为真正的多步信息集树搜索（Gumbel IS-MCTS）**：
   - 将 `OmegaHistoryPilot` 作为核心搜索引擎并修复敌方 `SelectPuctAction`：在敌方节点对**敌方视角**执行 PUCT（最大化敌方胜率，即最小化我方胜率，配合 Virtual Loss 支持并发 Wave），或支持 `OpponentModel = PUCT / Softmax-Prior` 混合，真正搜出对手反制线。
   - 补全 `ComputePublicStateHash`（纳入最近动作历史哈希、暗手槽位特征与全量关键词位图），消除 TT 碰撞；用**跨步信息集树（Information-Set Tree）**取代 `GumbelSearchPilot` 的 1-ply 贪心展开。
   - 彻底消除搜索内部的 sync-over-async（`EvaluatePaginated`、`SettleChoicesGreedy`、`TryFindExactEngineTerminalWin` 全部改为纯 `async` 并行 Wave）；收紧斩杀验证上界，当多条根动作均可斩杀时按平等权重分配目标概率而非压单边；修复后手换牌模拟的先手回合/后手多抽与 Extra PP 规则。
3. **重塑高效 GPU 搜索重分析（Reanalyze）闭环**：
   - `OmegaSearchReanalysis` 接入 `ManagedCudaInferencer` + `OmegaHistoryPilot`，将重分析预算提升至 **64–128 模拟**（高于分支因子才产生真实策略改进信号）。
   - `SearchAdvice`：遍历全部重分析根（不再截断丢弃 38%）、对齐 `sampling_temperature`、将价值蒸馏损失从饱和 MSE 改为 **WDL 软交叉熵（KL 散度，权重 0.25–0.5）**，并把搜索估算的 `[P_loss, P_draw, P_win]` 直接写入二进制轨迹。
4. **信念粒子过滤（Belief Particle Filtering）替代静态单步采样**：
   - 在一局对战中维护 $M=16\sim 32$ 个对手牌组/暗手粒子，随对手每回合出牌与未耗 PP 增量重加权与重采样（结合 `OpponentBeliefNet` 似然），让多步搜索与决定化克隆具备跨回合一致的后验推理能力。

---

### 维度 4：联赛、探索与课程/蒸馏体系（当前 6.5 → 满分 10.0）

#### 现有核心亮点
- PFSP 分层补弱、Rare-Deck 焦灼残局池（同盘面镜像续局）、快照池集成蒸馏与滑动课程窗口的顶层设计非常完整。

#### 关键问题定位
1. **【严重算力错配】晋升门禁吞噬 78% 仿真算力且统计学上必然扼杀单轮 PPO 进步**（`run_v2_ppo_sprint.py:63-112, 410-441`）：
   - 默认每轮仅采 **80 局**（训练仅 70 局），却花 **224 局**跑晋升门禁（+224 局蒸馏门禁），**近 8 成仿真算力没用于强化学习**！
   - `promotion_interval` 使用极保守的 sub-Gaussian 尾界 `z = sqrt(2*ln(2/alpha)) = 2.96`（比正态分位数宽 32%），在 224 局下要求单轮胜率净增 **+9.9%（60% vs 40%）** 才允许 `low > 0` 晋升。70 局小步 PPO 真实涨幅仅 +1–3%，导致绝大多数真实进步被判 `insufficient-precision` 丢弃，训练长期原地踏步！
2. **【直接崩溃 + 对手槽静默减半】`pfsp_league.py:198` Bug**：
   - `sample_opponents` 访问 `self.opponents[oid].rnet_path`（字段实际叫 `checkpoint_path`）直接抛 `AttributeError`。
   - `run_v2_ppo_sprint.py:284-285` 被迫事后剔除 `learner_rnet`，导致刚入池的新快照常被抽中后丢弃，联赛对手槽从 2 个静默缩水为 1 个。
3. **Exploiter 无法真正形成克制且污染 PFSP 分布**（`train_exploiter.py:34-70, 116-121, 142-221`、`pfsp_league.py:56-63`）：
   - 仅在 CPU SIMD（4 线程）上打 40 局（约 25 步梯度），且用 `magnetKlCoef=0.02` 把 Exploiter 往它要克制的目标拉回；20 局验收噪声极高（50% 平手有 43% 概率误入池）；`_prune_historical` 不淘汰 `specialist`，导致旧 Exploiter 不断累积并借 `min_prob_floor=0.05` 把 PFSP 稀释回均匀采样。
4. **蒸馏与残局池细节缺陷**（`distill_snapshot_pool.py:112-126, 257-270, 289, 319-326`、`OmegaCloseStatePool.cs:145-179`）：
   - 蒸馏脚本未调用 `infer_model_config_from_checkpoint`（扩容架构直接加载失败）；短程蒸馏 `EMA(0.995, warmup=0)` 残留 37% 初始权重；尾批 1–2 条决策仍走满步长更新；`bel_loss` 分母被已打光卡（`max_rem==0`）稀释；容量约束 `slot_loss` 存在梯度死区；残局池冷启动第 1 块过度复用刚采的少数快照。

#### 达到 10/10 的具体实施方案
1. **彻底重构算力配比：把 ≥80% 仿真算力还给 RL 体验采集**：
   - 将单轮 PPO 采集规模提升至 **256–512 局/轮**，并将重型晋升门禁改为**每 4–5 轮执行一次**（中间轮次仅用极低成本的训练期 KL / 价值损失防崩溃护栏直接连续推进），彻底解除单轮 +10% 的不可能门槛。
   - 晋升统计检验改用**非退化检验（Non-Inferiority，如 `low > -0.02`）+ 正常 Student-t / 聚类自助法分位数**，仅在显著退化时回退，让 +1–2% 的渐进式 RL 收益顺畅复利叠加。
2. **修复 PFSP 并升级为样本量加权 + 全角色动态淘汰**：
   - 修复 `pfsp_league.py:198`（`.rnet_path` → `.checkpoint_path`），在 `run_v2_ppo_sprint.py` 采样前直接排除当前 learner。
   - `sampling_probabilities` 改为跨近 3 代的**样本量加权 Beta 后验困难度**（避免 1 局偶然失败主导采样）；对 `specialist` 同样设置上限（如最多 4–6 个）并按主模型胜率淘汰已被攻克的旧 Exploiter。
3. **打造真正有效的异步 Exploiter 与残局池冷启动保护**：
   - Exploiter 训练**关闭 `magnetKlCoef`（设为 0）**、启用 CUDA 采集、连续训练 3–5 轮（共 200+ 局），并仅在胜率显著高于主模型（如 ≥ 64 局且胜率 > 56%）时入池。
   - `OmegaCloseStatePool` 增加最小池容量阈值（如 `pool.Count >= 64` 后才按比例续局，之前线性爬坡），防止冷启动初期过度过拟合少数残局。
4. **修复快照蒸馏脚本**：
   - 接入 `infer_model_config_from_checkpoint`；短程蒸馏启用 `EMA warmup_steps = total_steps // 4`；尾批按 `len(batch) / batch_size` 线性缩放梯度或丢弃过小尾批；`bel_loss` 仅对 `constructible & (obs_opp_bag < 3)` 计算；容量约束 `slot_loss` 用平滑软剩余质量 `(1 - sum_p + eps)` 消除梯度死区。

---

### 维度 5：训练管线与 GPU 计算效率（当前 5.8 → 满分 10.0）

#### 现有核心亮点
- `train_omega.py` 的 GPU 侧 `float64` 指标累加、`OnlineColumnarView` 的多页状态去重、`ModelEma` 的 `torch._foreach_*` 以及蒸馏中的共享 AST Proxy-Leaf 梯度累积都是很好的底层优化。

#### 关键问题定位
1. **灾难性的高频 GPU→CPU 同步停顿**（`train_policy_ppo.py:1148-1474`、`train_omega.py:683, 700, 707, 721, 765`、`distill_snapshot_pool.py:134, 207-212`）：
   - `train_policy_ppo.py` 每个 `B=64` minibatch 触发 **10–11 次** `cudaStreamSynchronize`（`mull_rows.any()`、`isfinite().all()` ×2、`float(...)` ×4、`int(...)`、`.cpu()`、`error_if_nonfinite=True`、`.tolist()`）。
   - `train_omega.py` 每步触发 **4–5 次**同步（静态 `zero_shot_mask.any()` 每步问两次、`terminal_valid.any()` 每步问两次、`loss_rnad.cpu()` 每步读回却每 8 步才用）。
   - `distill_snapshot_pool.py` 每个特殊决策触发 **6 次**同步（每 64 条块 384 次同步！），且 `if not isfinite: raise` 破坏了 FP16 `GradScaler` 的自动降尺度恢复。
2. **特殊决策的串行 `batch_size=1` Python 循环**（`train_policy_ppo.py:1198-1249`、`distill_snapshot_pool.py:296-300, 340-362`）：
   - PPO 中每个随机打散的 minibatch 都先对 64 行跑完 batched `score_actions`，再丢弃特殊行，进 Python `for` 循环逐条以 `B=1` 重跑 `model` 和 `ema.shadow`！
   - 蒸馏中每块 64 条特殊决策逐条做 ~20 次零散 `.to(device)`（单块 >1,200 次 H2D）并串行跑 `K`（8–16）个教师 `B=1` 前向（单块 **1,088 次**微型 Transformer 前向），GPU SM 利用率趋近于 0。
3. **数据加载、预加载与缓存的多重无效拷贝**（`train_omega.py:496-525, 549-590, 671-675`、`training_columns.py:218-240, 283-316`、`train_policy_ppo.py:241-257, 1142-1145`、`distill_snapshot_pool.py:256-366`）：
   - `train_omega.py` 启用 `--preload-training` 时，`:549` 仍每步在 CPU 上执行 `train_data[active_indices]` 从 18 个 mmap 文件拼出完整 AoS 批次随后丢弃！且预加载提前把 `uint8/int16` 扩成 `int64/float32` 导致显存暴涨 4–8×。
   - `DoubleBufferedBatches` 在主线程同步运行（无后台线程），先 AoS 拼装再 SoA 拆包，并对 `float32` 列强制 `copy=True` 做双份 CPU 拷贝。
   - `train_policy_ppo.py` 每步用 unpinned 内存拷贝全部 39 列（含 14 列 GPU 从不使用的元数据），且 `run_v2_ppo_sprint.py:396` 每轮创建新目录写一次性磁盘缓存却从不复用。
   - `train_omega.py` 未对冻结的 `anchor_model` 预计算 AST 表；`distill_snapshot_pool.py` 每 epoch 重复跑所有冻结教师前向并把 `K` 个教师全塞进显存；`load_columnar_splits` 循环顺序反置产生 `18 × N_episodes` 次 mmap 开关，启动时还全盘重算多 GB 缓存哈希。
4. **`gpu_timeslice.py` 锁开销过大且把 CPU 活锁进租约**：
   - 哪怕无竞争也每批执行 ~10 次文件 I/O + `cuda.synchronize()`；竞争时 1kHz 轮询 `flock`；`train_omega.py` 把全部 CPU 拷贝、验证扫盘与信念评估都放在 `gpu_slice("learning")` 内部阻塞推理。

#### 达到 10/10 的具体实施方案
1. **彻底清零热循环内的 GPU→CPU 同步**：
   - 将所有诊断指标（loss、KL、clip_frac、var_y）全部累加到 GPU 端标量张量，**每 Epoch 仅回传 1 次**；静态属性（`has_zero_shot`）训练前缓存为 Python `bool`。
   - KL 早停改为每 8–16 步异步检查 1 次（单次标量回传）；移除热循环内 `torch.isfinite().all()` 同步检查，交由 `GradScaler`（FP16）或每 Epoch 末单次检查（BF16 改用无同步 `clip_grad_norm_` 并在优化器前加设备端条件掩码跳过）。
2. **特殊决策分桶批处理（消灭 `B=1` 循环）**：
   - PPO 与蒸馏均将「单页主阶段」「单页换牌/抉择（按 `prefix_steps` 分桶）」「多页宽动作（按 `page_count` 分桶）」**分开成批**，每桶内直接跑大 Batch GPU 前向；标量元数据（`phase_flag`/`min_selections`/`max_selections`）在 CPU 端提取后再送 GPU。
   - 蒸馏改为**离线单教师流式打标（Offline Teacher Pass）**：逐个加载教师到 GPU，以大 Batch（256–512）一次性算出全部样本的集成软目标并释放教师显存，随后学生纯在显存/高速缓存上跑多 Epoch 蒸馏，彻底省去 `epochs×` 重复教师计算与 `K×` 显存占用。
3. **重构零拷贝紧致数据管线 + 真正的多线程 Pinned Prefetcher**：
   - `train_omega.py` 启用 `--preload-training` 时彻底跳过 `train_data[active_indices]`；GPU 预加载保持原生 `uint8 / int16` 紧致存储，在 microbatch 切片上现场 `.long()/.float()`（显存降 4–6×）。
   - `train_policy_ppo.py` 仅传输训练实际用到的 ~24 列，使用预分配 Pinned Memory + 后台 `ThreadPoolExecutor` 异步预取下一批；单轮一次性轨迹直接走内存 `OnlineColumnarView`，不再落盘写一次性 `columnar_cache`。
   - `train_omega.py` 为冻结 `anchor_model` 预计算 `anchor_tables`；`train_policy_ppo.py` 对缓慢漂移的 `ema.shadow` 每 8–16 步刷新一次 `ema_tables`（误差 `<1e-4` 却省去近半 AST 编码）。
   - `load_columnar_splits` 翻转外内循环（单遍顺序读文件），缓存校验改用 `(size, mtime)` 快速元数据检查而非全盘重算 SHA256。
4. **启用 `torch.compile` 与轻量化 GPU 仲裁**：
   - 在清理可变实例属性与动态控制流后，对 `ReshadowOmegaModel.encode_state` 与 `score_actions` 启用 `torch.compile(mode="default" / "reduce-overhead")`，配合 SDPA 可获 **1.8×–3×** 前反向加速。
   - `gpu_timeslice.py` 仅包裹纯 GPU 计算段（把 CPU 拷贝、验证扫盘移出锁外），无竞争时走无锁快路径，竞争时用事件通知或指数退避替代 1kHz `flock` 空转。

---

### 维度 6：推理引擎与自博弈采集吞吐（当前 5.5 → 满分 10.0）

#### 现有核心亮点
- C# SIMD 4-row 寄存器分块、`ThreadLocal<ThreadScratch>` 零分配、稀疏转置 `bel_obs`、异步 `ArrayPool` TCP 帧封装与 CUDA Graph 分桶思路非常清晰。

#### 关键问题定位
1. **【最大吞吐杀手】自博弈采集把 GPU 批利用率锁死在 6–12%**（`OmegaOnPolicyTrajectory.cs:287, 313-344, 396-405, 500-564`）：
   - `CollectRealSelfPlay` 用 `Parallel.For`（默认 4–16 线程）在每局内调同步阻塞 `GetAwaiter().GetResult()`，同时在途请求永远 ≤ 16，而 GPU `maxBatch=128`，显卡长期饥饿！
   - 每 16 局强行设一次全局同步屏障（`captureBlockSize=16`），慢局拖死整组并发。
   - 所有非镜像 PFSP 对手（`opp != "self"`）硬编码走 `new NativeSimdInferencer`，导致非镜像对局一半步数卡在 CPU 上，GPU 空转等待。
2. **CUDA 守护进程隐蔽的 WDDM 性能杀手与批处理短板**（`omega_core.py:1466-1490, 1707-1755`、`OmegaInference.cs:1374-1398`）：
   - `serve_cuda_daemon` 每次收到 TCP 批次都对 11 个张量调用 `t.pin_memory()`（`:1707-1708`），在 Windows/WDDM 上每次 `cudaHostAlloc`/`cudaFreeHost` 耗时数百微秒到数毫秒甚至触发隐式同步！
   - 守护进程无跨连接动态微批合并；`bsz > 256` 绕过分桶直接按原 `bsz` 捕获 CUDA Graph，迅速打满 `limit=8` 退化回 Eager。
   - C# `CudaTcpBatchClient` 用 `Thread.SpinWait(32)` 忙等烧毁仿真线程 CPU，且同一 TCP 流内 `Full/Value/Policy` 串行逐组往返。
3. **协议膨胀、宽动作回退与 SIMD/编码器瓶颈**（`GumbelSearchPilot.cs:496-676, 1323-1514`、`OmegaInference.cs:400-417, 721-796, 1713-1775`、`OmegaEncoder.cs:207-209, 723-726`）：
   - 搜索中 12+ 处只需 Policy 的调用与多处只需 Value 的调用都请求了 `OmegaOutput.Full`（回包大 8–10×），或先算全量 20D 动作特征再只取 Value。
   - 宽动作（`K > 64`）计算量最大却被逐出 GPU 回退 CPU SIMD，拖慢整个 Wave 的尾延迟，且在 `requireCuda=true` 下静默混入 CPU 数值。
   - `NativeSimdInferencer` 对 `activeLen` 个 Token 逐个跑 GEMV（权重反复冲刷 L2/L3 缓存）、未使用 `Fma.MultiplyAdd` 与向量化近似 `Exp`、`EvaluateBatch` 单线程串行；`OmegaEncoder` 热路径存在分页后立刻合并的双倍分配与 8 区 LINQ 字典分配。

#### 达到 10/10 的具体实施方案
1. **纯异步高并发自博弈引擎（GPU 批利用率从 ~10% 拉满至 80%+）**：
   - 废除 `Parallel.For` + sync-over-async + 16 局锁步屏障，改为 **64–128 局并发 `async Task` 协程池**（通过 `SemaphoreSlim` 维持恒定在途局数，一局结束立刻补入下一局，彻底消除长尾屏障）。
   - **多模型共享 CUDA 守护进程**：扩展守护进程协议头增加 `model_id`（1 字节），单张 GPU 显存可轻松常驻 4–8 个轻量模型权重（`d=192/256` 仅 ~10–25 MB/个），所有 PFSP 历史对手与 Exploiter **全部走 GPU 批推理**！
2. **彻底优化 CUDA 守护进程与跨进程通信**：
   - 在 `serve_cuda_daemon` 启动时为每个 worker **预分配固定容量的 Reusable Pinned Buffers**（容量 256 项），收到请求直接 `np.copyto` 写入预分配 pinned buffer 再 `non_blocking=True` 拷贝上卡，**彻底消除每批 11 次 `cudaHostAlloc` 开销**。
   - `bsz > 256` 统一按 `256` 切片复用已捕获的 CUDA Graph（`fixed_batch_forward`），确保 100% Graph 命中零 Eager 回退。
   - 将 C# `CudaTcpBatchClient` 忙等改为 `ManualResetEventSlim` / `Channel<T>` 唤醒，并**升级为进程内共享内存环形缓冲（`MemoryMappedFile` + 原子门铃）**或双工异步流水线（收发分离，允许多个 `Full/Value/Policy` 批次在途重叠）。
3. **精准按需输出 + GPU 原生宽动作支持**：
   - 全面审计 `GumbelSearchPilot` 与 `OmegaHistoryPilot`：仅需策略处严格传 `OmegaOutput.Policy`，仅需价值处调 `EncodeStateOnly` + `OmegaOutput.Value`（配合精简无动作载荷 `OMG3`）。
   - 扩展守护进程支持 **GPU 宽动作协议（`OMG5`）**：1 次 `encode_state` + 变长 `K`（如分桶 128/256）`score_actions`，彻底消除宽动作回退 CPU SIMD 造成的 Wave 尾延迟与跨设备数值漂移。
4. **CPU SIMD 与编码器极速化（兼顾无卡/混合部署）**：
   - `NativeSimdInferencer` 升级为 **Token-Tiled 4×8 / 8×8 AVX2 FMA Micro-Kernel（GEMM）**，一次加载权重矩阵块同时乘 4–8 个 Token（L1/L2 带宽利用率提升 3–5×）；用 **5 阶 minimax 多项式向量 `FastExpAvx2`** 替代标量 `MathF.Exp`（SiLU/Softmax/Sigmoid 提速 4–6×）；`EvaluateBatch` 接入并行分片。
   - `OmegaEncoder` 提供直出全量动作路径（跳过分页再合并），`EncodePendingChoice` 改用实体 ID 直接索引或复用 `Dictionary` 池，彻底消灭热路径 LINQ 与每步 GC 分配。

---

## 三、分阶段实施路线图（按「单位工程投入产出比」排序）

### P0（立即修复：1–2 天，立竿见影消除静默退化与 3–5× 吞吐跃升）
1. **修 5 处高危/致命 Bug**：
   - `OmegaEncoder.EncodeStateOnly` + `CudaTcpBatchClient.PackBatchRequest` 越界崩溃（顺手砍掉 Value 请求的动作字节）。
   - `train_policy_ppo.py`：`privileged_logits` 补传 `apply_id_dropout=False, zero_shot_mask`；移除同批次 `warmup_privileged_critic`；`wdl_loss`/`priv_loss` 严格按 `is_online` 过滤；修复 `compute_ema_td_lambda_wdl` 断层对手行。
   - `pfsp_league.py:198` `.rnet_path` → `.checkpoint_path` 并给 `specialist` 加淘汰上限。
   - `OmegaHistoryPilot.SelectPuctAction` 为敌方节点启用真实 PUCT。
2. **解除算力错配**：将冲刺改为 256+ 局/轮、每 4–5 轮做一次非退化晋升检验，把仿真算力从评估还给 RL 训练。
3. **砍掉最痛的显性性能瓶颈**：
   - `serve_cuda_daemon` 改为预分配 Pinned Buffers（消灭每批 11 次 `cudaHostAlloc`）。
   - `train_policy_ppo.py` / `train_omega.py` / `distill_snapshot_pool.py` 清除热循环 `cudaStreamSynchronize`、修复 `--preload-training` 无效 CPU 拷贝、预计算 `anchor_model` AST 表。

### P1（核心提速与上限突破：3–7 天，整体训练速率再提 3–5×，棋力曲线陡峭化）
1. **异步 64–128 并发局自博弈 + 多模型共享 CUDA 守护进程**：彻底淘汰 `Parallel.For` 锁步屏障与对手 CPU 回退，把采集端 GPU 利用率拉到 80%+。
2. **GPU 原生宽动作协议（`OMG5`） + 全量 `F.scaled_dot_product_attention` + `torch.compile`**。
3. **PPO & 蒸馏特殊决策分桶批处理 + 离线单教师流式蒸馏**：彻底消灭 `B=1` 串行 Python 循环。
4. **升级 GPU `OmegaHistoryPilot` 搜索重分析（64–128 sims + WDL 交叉熵）与无磁体多轮 CUDA Exploiter**。

### P2（迈向各维度 10/10 理论天花板：1–2 周）
1. **特征契约 V4**：补齐激奏/结晶/爆能、完整关键词与多攻次数、墓地关键实体摘要、多素材融合特征，彻底移除主阶段硬编码启发式。
2. **模型架构 V4**：默认启用 Deep Tree-Aware AST + `ActionSetBlock` + Entity Pairwise Relation Bias + 低秩体系信念网/Sinkhorn 容量分配/槽位不确定性注入 + 全序列特权 Cross-Attention。
3. **算法与底层极致化**：SPO 替代硬 Clip PPO、信念粒子过滤、共享内存 IPC 替代 TCP、C# AVX2 FMA Token-Tiled GEMM 与向量化 `FastExp`。

---

## 四、预期收益汇总

| 核心指标 | 当前基线表现 | P0+P1 落地后预期 | P2 全量满分后预期 |
|---|---|---|---|
| **自博弈采集吞吐（局/秒）** | GPU 利用率 ~6–12%，非镜像回退 CPU | **5× – 8×**（64–128 协程 + 全员 GPU + 零 `pin_memory` 抖动） | **8× – 12×**（共享内存 IPC + GPU 宽动作 + 零分配编码） |
| **PPO / 蒸馏单步训练耗时** | 每步 10+ 同步 + `B=1` 串行循环 | **2.5× – 4× 提速**（零同步 + 分桶批处理 + SDPA） | **4× – 6× 提速**（`torch.compile` + 紧致显存预加载 + 批量 Muon） |
| **有效 RL 算力占比** | ~22%（78% 耗在高频门禁） | **≥ 80%**（大 Batch 采集 + 低频非退化检验） | **≥ 85%**（异步评估与采集解耦） |
| **策略收敛上限与搜索增益** | 受 4 处梯度 Bug、1-ply 搜索与编码盲区制约 | **显著突破**（纯净特权 GAE + 真多步敌我 PUCT + 强 Exploiter） | **体系级跃迁**（无盲区 V4 编码 + 联合信念 + 粒子过滤 + SPO） |
