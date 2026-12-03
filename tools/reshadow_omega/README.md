# Reshadow-Omega 技术介绍与训练架构文档

**Reshadow-Omega** 是面向 *Shadowverse: Worlds Beyond*（影之诗 WB）同人复刻引擎（`game/src/KernelV3`）构建的**非完全信息卡牌博弈强化学习与元环境生态演化系统**。

它旨在回答一个核心工程与研究问题：**在不依赖大规模人类棋谱的前提下，如何训练一个严格遵守战争迷雾、能够理解卡牌可执行规则（AST）以零样本泛化至未见新卡、并在 7 职业非传递克制生态中持续自我进化的卡牌对战与构筑 AI？**

当前工作树使用 **64 槽 × 40 维实体、20 维动作、RNETv214**。历史基准保留其原版本信息。

- **在线训练**。C# 写出 OTRAJ007，Python 兼容读取 OTRAJ004/005/006。换牌是一项联合决策，每张起手牌的留换条件对数概率相加。结算多选按实际顺序记录，达到最少选择数后才允许选择停止。换牌与多选会根据已选前缀重新打分。PPO 和快照蒸馏按相同条件动作集合计算损失。
- **宽动作**。轨迹仍按 64 个动作一页存储，课程训练、在线 PPO、快照蒸馏和搜索均合并整组后执行动作注意力。固定宽度 CUDA 传输将宽决策交给 SIMD，同一批中的普通决策继续使用 CUDA。
- **在线联赛**。对手按四局区块安排席位和先后手。续局池在每批对局之间按固定顺序提交，按真实牌表对的频率做逆频加权。PFSP 的更新来自对应历史对手的有效新开局 W/D/L。
- **对照评估**。挑战配置可在 `arms.A.rnetPath` 与 `arms.B.rnetPath` 分别指定模型，`pilot: "bare"` 对应采集器的零搜索策略。评估采用留出牌组、28 个职业对阵格与每块四局的交换协议。新版区间按固定分层权重计算。

---

## 一、它是什么：核心定位与设计哲学

与传统只训练固定卡表黑盒策略的卡牌 AI 不同，Reshadow-Omega 采用**神经符号融合（Neuro-Symbolic）+ 搜索强化 + 元生态演化**三层设计：

| 层次 | 代码落点 | 核心职责 | 不可妥协的工程约束 |
|---|---|---|---|
| **符号内核与对弈引擎** | `game/src/KernelV3`<br>`game/tools/decksearch/Omega/` | 精确规则执行、AST 提取、战争迷雾编码、信念决定化克隆、高速并发自对弈、生态均衡求解 | 严格战争迷雾隔离；与 PyTorch 张量契约逐位对齐；纯 C# AVX2 推理误差 `< 1e-4` |
| **神经估值与信念网络** | `tools/reshadow_omega/omega_core.py` | 符号 AST 卡牌语义编码、对手暗牌后验推断、策略先验打分、纯真实胜平负（WDL）估值 | 严禁在推理期读取任何未公开实体；训练期特权/辅助头导出时完全裁剪 |
| **训练管线与代理演化** | `tools/reshadow_omega/` | BC / DAgger / Gumbel 自对弈、纯在线 PPO + EMA 策略 KL 正则、PFSP 联赛、快照池蒸馏、CMA-MAE 构筑代理 | 真实推演标注（拒绝伪造标签）；物理隔离离线行与零样本留出卡 |

核心特性一览：
- **零人类棋谱冷启动**：从符号集束教师（Beam Teacher）和残局演练场起步，经 DAgger 纠偏，再由树搜索自对弈与在线 PPO 突破教师上限。
- **规则级零样本泛化**：卡牌表征不死记 Card ID，而是直接由可执行规则 AST 经 Transformer 编码得到；配合 Card-ID Dropout 与留出卡物理隔离，新卡包无需重训即可自动适配。
- **完整覆盖所有决策阶段**：统一模型原生处理**主阶段操作（MainPhase）**、**起手换牌（Mulligan）**与**结算期抉择（PendingChoice）**。在线采集和支持宽动作的对照评估会把超过 64 个动作的决策作为一个集合打分。
- **双栈高性能推理**：同时支持零依赖的纯 C# SIMD（AVX2）CPU 推理引擎与 Python 多卡 CUDA Graph TCP 批推理守护进程。

---

## 二、端到端系统架构

```mermaid
flowchart TD
    subgraph CS["C# 符号内核与仿真引擎 (game/tools/decksearch/Omega)"]
        K["KernelV3 战斗状态机<br/>精确规则 / CloneDeterminized"]
        ENC["OmegaEncoder<br/>战争迷雾隔离 · 64x40 实体(含8槽公开动作历史) · 动态 K×20 动作"]
        PILOT["搜索驾驶员<br/>GumbelSearchPilot / OmegaHistoryPilot<br/>公共随机数 · 信息集树 · 冻结对手策略"]
        SIMD["NativeSimdInferencer<br/>纯 C# AVX2 4-row 分块 + AddScaled (RNETv214 · 动态 K · 异步零 LOH IPC)"]
        ECO["MetaEcologySolver & PopulationStudy<br/>72/28 双层均衡 · HodgeRank · 动态种群模拟"]
    end

    subgraph IPC["二进制数据与推理桥梁"]
        TCP["TCP CUDA 守护进程 (OMG2/3/4)<br/>CUDA Graphs + FP16 + 异步 ArrayPool 零 LOH"]
        SHARD["轨迹分片<br/>OTRAJ003 (搜索/教师) · OTRAJ007 (纯在线 PPO，兼容 OTRAJ004/005/006)"]
        RNET["轻量推理权重<br/>RNETv214 (.rnet，兼容 v211/v212)"]
    end

    subgraph PY["Python 训练与演化引擎 (tools/reshadow_omega)"]
        MODEL["ReshadowOmegaModel V3<br/>Tree-Aware AST + 暗牌信念 + V2 Transformer + 动态 K 动作自注意力"]
        TR1["课程训练器 train_omega.py<br/>BC -> DAgger -> Gumbel R-NaD (可选 --use-muon / --ema-decay)"]
        TR2["在线 RL 训练器 train_policy_ppo.py<br/>PPO + EMA 策略 KL 正则 + 特权 Critic + HL-Gauss"]
        OPT["训练工艺三件套<br/>HybridMuonAdamW · ModelEma · 快照池集成蒸馏"]
        PFSP["PFSP 优先虚拟自博弈对手池<br/>pfsp_league.py"]
        CMA["CMA-MAE 构筑代理演化<br/>surrogate_cmamae.py (反对称胜率预测)"]
    end

    K --> ENC
    ENC --> PILOT
    PILOT <-->|"本地 CPU 推理"| SIMD
    PILOT <-->|"高速批推理"| TCP
    TCP <--> MODEL
    PILOT -->|"落盘轨迹"| SHARD
    SHARD --> TR1
    SHARD --> TR2
    TR1 & TR2 --> OPT
    OPT --> MODEL
    PFSP -.->|"采样难缠历史对手"| PILOT
    MODEL -->|"导出裁剪推理头"| RNET
    RNET --> SIMD
    ECO <-->|"构筑提案与胜率回流"| CMA
    SIMD --> ECO
```

---

## 三、神经网络架构详解（`ReshadowOmegaModel` V3）

当前架构升级至 **V3（`RNETv214`）**：**`64×40` 实体序列（含 8 槽公开动作历史与 `symlog` 数值缩放）+ Tree-Aware AST 结构注意力 + AdaLN Conditioned RMSNorm + 解耦主干动态 K `ActionSetAttention`**，支持 `d_model=192, L=4` 标准档与 `d_model=256, L=6` 扩展档，定义于 `tools/reshadow_omega/omega_core.py`，C# 侧逐算子镜像实现于 `game/tools/decksearch/Omega/OmegaInference.cs`。

```mermaid
flowchart LR
    AST["卡牌规则 AST + 6维元数据<br/>(+ Tree-Aware 父子/兄弟偏置)"] --> SE["SymbolicAstEncoder<br/>Tree-Aware Structural Attention<br/>+ 2层Transformer + ID Residual"]
    SE -->|"ast_only / full_emb"| BEL["OpponentBeliefNet v2<br/>已公开牌袋(IsOriginFromDeck) + AST语义池化 + 16 维暗手读牌特征"]
    BEL -->|"deck_posterior & 暗手槽位期望嵌入"| TOK["56 槽实体序列 [B, 56, 38]<br/>[CLS] + [MY_DECK_CTX] + 手牌/暗手/场面/纹章 + 8槽公开历史事件"]
    DECK["己方牌库袋 own_deck_bag"] --> DP["DeckAttentionPool<br/>4-Query 注意力池化"] --> TOK
    TOK --> BB["V3 Transformer 主干 (L 层)<br/>AdaLN Conditioned Pre-RMSNorm + QK-Norm + SwiGLU"]
    BB --> WDL["WDL 价值头 [Win/Draw/Loss]"]
    BB --> POL["解耦动态 K 策略头 (K 可 > 64)<br/>Pointer + Tactical Edge + ActionSetAttention"]
    BB -.->|"仅训练期 · 导出裁剪"| AUX["训练期辅助头<br/>Privileged Critic · KataGo 4维 · HL-Gauss 30-bin"]
```

### 1. 支柱 I：`SymbolicAstEncoder`（Tree-Aware 可执行符号 AST 编码器）
- **输入**：每张卡的规则 AST 节点序列（`typeId` 词表嵌入 + 节点深度 `depth ∈ [0,15]` 嵌入 + 归一化数值 `tanh(val/10)` 投影）、6 维基础元数据（职业、种类、费用、攻、血、是否衍生卡）、先序遍历还原的**树结构偏置（父子/兄弟边 + 相对深度注意力偏置）**，以及可选的 `OrderedRuleEncoder`（`Conv1d`）。所有 AST 嵌入在导出 `RNETv214` 时离线烘焙为固定卡表，C# 推理期**零额外开销**。
- **双通道嵌入与零样本机制**：
  - `ast_only`：纯符号 AST 经 Tree-Aware + 2 层 Transformer 池化后的语义向量；
  - `full_emb = full_norm(ast_only + id_residual)`：叠加逐卡可学习残差。
  - 训练期施加 **30% Card-ID Dropout**，迫使主干始终依赖 AST 语义；对零样本留出卡（`zero_shot_mask`）或新卡包未知卡，物理清零 `id_residual` 并在 C#/Python 共享屏蔽掩码，用于隔离留出卡的 ID 残差，泛化强度由独立对弈验证。

### 2. 支柱 II：`OpponentBeliefNet` v2（对手暗牌信念网络）
- **输入**：对手职业嵌入 + 已公开对手牌袋 `obs_opp_bag / 3`（由 KernelV3 `IsOriginFromDeck` 过滤衍生/发现非 Token 卡，防止 `maxCopyCap=3` 污染）+ 已公开牌的 AST 语义加权平均 `bel_sem_proj` + 全局局势上下文 `bel_ctx_proj(entity_feats[:, 0, :])`。
- **双级后验推断**：
  1. **牌库剩余张数后验 `deck_posterior`**：经合法构筑掩码过滤（物理屏蔽衍生卡、外职业卡与留出卡），预测每张候选卡在对手暗手+牌库中的期望剩余张数 $\in [0, 3]$；
  2. **暗手槽位期望嵌入**：结合每个暗手槽位的 **16 维公开读牌特征**（`SLOT_FEAT_START = 24..39`，含在手回合数、换牌保留 `KeptInMulligan`、`symlog` 增幅/墓地计数、敌方上回合未耗 PP、换牌抽入/衍生回手来源等）与 `ast_only_emb` 做点积加先验偏置，计算暗手槽位的软概率分布 `slot_probs`，并将加权期望卡牌向量 `exp_emb` 注入主干对应暗手 token。

### 3. 支柱 III：`DeckAttentionPool` + V3 AdaLN 主干
- **实体序列契约（64 槽 × 40 维）**：
  - Token 0：`[CLS_GLOBAL]`（含双方血量/血上限、回合、PP、EP/SEP、双方圣盾、进化解锁、己方职业 `feats[25]`、阶段标志 `feats[24]`，以及经 `symlog(x) = sign(x)·ln(1+|x|)/3.5` 缩放的双方连击/死灵/协作/土印资源计数）；
  - Token 2：`[MY_DECK_CTX]`，由 **`DeckAttentionPool`**（4 个可学习 Query + `log1p(copies)` 数量偏置）对己方牌库袋做注意力池化；
  - 实体槽位依次编码己方手牌、对手暗手（严格走匿名分支，绝不读取真实卡号）、双方场面（含 Aura/威压/疾驰/突进/免疫/不可攻击/必杀等 30..37 维扩展状态）、双方纹章，以及 **8 槽公开动作历史事件 Token**（己方最近 4 张出牌 `zone=11` + 敌方最近 4 张出牌 `zone=12`，携带出牌 AST 嵌入与当回合/爆能/进化标记）。
- **V3 主干块（`V2TransformerBlock` + AdaLN）**：**AdaLN Conditioned Pre-RMSNorm**（由 Token 0 全局上下文 + 对手职业经 `cond_proj` 与零初始化 `ada_proj` 调制每层 `ln1/ln2` 缩放，C# 侧每层仅算 1 次等效 Gamma，零逐 Token 开销）+ **Attention QK-Norm** + **SwiGLU FFN**（`ffn_dim ≈ 8/3 · d_model` 向上 32 对齐）。

### 4. 支柱 IV：解耦动态 K 动作自注意力策略头 + 公开/特权双 Critic
- **20 维动作特征 + 动态 K `ActionSetAttention`**：
  - 每个合法动作拼接 `src_token`、`dst_token`、全局 `[CLS]`、动作类型 `kind_emb` 以及 **20 维动作特征**（0..7 为基础特征，8..19 为 C# 引擎预计算的确定性后果：剩余 PP、可继续出牌数、交换击杀/存活、破守护/破膜、明牌斩杀、反杀风险、场面身材净值、手牌差、进化/连击推进等）。
  - **解耦主干动态 K 打分（`score_actions`）**：当合法动作超过 64 个（如 `K=129`）时，C# `OmegaActionAudit.EvaluatePaginated` 合并全部合法动作，仅执行 **1 次** Transformer 主干前向并一次性送入全量 `ActionSetAttention`，实现 100% 跨页置换不变性并免除重复主干计算。
- **公开 WDL 价值头**：拼接 `[CLS]` 与 `[MY_DECK_CTX]` 预测 `[Loss, Draw, Win]` 三分类概率，100% 由真实对局终局监督。
- **训练期专属辅助头（导出 `RNETv214` 时裁剪，推理零开销）**：
  - `priv_wdl_head`（不对称特权 Critic）：训练期额外输入对手真实暗牌袋 `true_opp_hid_bag` 的语义均值与剩余牌数，直接驱动低方差特权 GAE；
  - `aux_head`（KataGo 4 维辅助头）+ `hl_gauss_head`（HL-Gauss 30-bin 分布头）。

---

## 四、训练架构详细介绍

Reshadow-Omega 的训练体系由**两条互补的训练路径**、**一套 V2 训练工艺组合**、**一套跨语言高性能推理/数据底座**以及**严格的防泄露与门禁协议**共同组成。

### 4.1 路径 A：渐进式课程训练管线（`--train-omega` / `train_omega.py`）

这是全栈冷启动与多代搜索蒸馏的主管线，由 `OmegaTrainingPipeline.cs` 编排调度，按阶段自动推进并执行学术硬门禁考核：

```mermaid
flowchart LR
    S4BC["Stage 4-BC<br/>集束教师对弈 + 4类残局演练<br/>(OTRAJ003)"] --> S4DAG["Stage 4-DAgger<br/>0-搜索裸网实战 + 教师在线纠偏<br/>(消除协变量偏移)"]
    S4DAG --> G4B{"Gate 4A / 4B<br/>信念召回 & 裸网胜率"}
    G4B --> S5G1["Stage 5 Gen-1<br/>Gumbel MCTS 自对弈<br/>+ R-NaD 锚点正则"]
    S5G1 --> S5GN["Stage 5 Gen-2..N<br/>滑动课程窗口 (剔除浅层BC)<br/>+ 持续自对弈提升"]
    S5GN --> G5{"Stage 5 硬门禁<br/>Gate 4B / 5A / 5B / 5C"}
```

1. **Stage 4-BC（监督冷启动）**：
   - C# 侧使用多步符号集束教师（Beam Teacher，`w=5, d=4`）在互不相交的训练牌组上高速采样实战轨迹，并补充 4 类通用战术残局演练（Tactical Drills），写入 `OTRAJ003` 分片。
   - **关键防毒守卫**：在挂起态（`IsWaitingForInput`）无法克隆推演时，系统明确标注 `PolicyTargetValid` / `LastChoiceWasSearched`，绝不将无搜索支撑的兜底动作伪造为高置信度标签。
2. **Stage 4-DAgger（协变量偏移校准）**：
   - 让 Stage 4-BC 产出的 0-搜索裸网络直接下场对战，对裸网实际踏入的分布外（OOD）盘面由集束教师在线标注正解并聚合回训练集，根除纯模仿学习的误差累积。
3. **Stage 5（Gumbel Sequential-Halving 联赛自对弈 + R-NaD）**：
   - 使用 `GumbelSearchPilot` 执行信念采样决定化 + Gumbel Sequential-Halving 树搜索，构造 **Completed-Q 改进策略目标**。
   - **滑动课程窗口**：Gen 1 保留完整 Stage 4 基础，Gen ≥ 2 移除浅层 BC 轨迹，防止早期教师上限稀释高阶自对弈策略（可选通过 `--replay-bc-fraction` 混入受控比例防遗忘）。
   - **锚点正则**。策略目标几何混合上一代策略，并叠加 KL 惩罚。它借鉴 R-NaD 的正则化思想，其效果由固定锚点消融测量。
   - **防背牌表正则**：训练期对己方牌库袋施加单卡伯努利扰动（`--deck-dropout`，默认 12%），并在主阶段以概率 `--wdl-deck-dropout` 整颗屏蔽 `[MY_DECK_CTX]` Token（不乘 Inverted Dropout 缩放以保持推理期尺度校准一致），防止网络偷记 40 张牌表签名。

### 4.2 路径 B：V3 纯在线非对称 PPO + PFSP 联赛（`train_policy_ppo.py`）

为解决离线搜索蒸馏中行为策略偏移、搜索成本高以及 7 职业循环遗忘问题，V3 构建了带全链路门禁与零样本隔离的工业级纯在线 RL 训练架构：

1. **历史搜索与 `OTRAJ007` 纯在线采集**
   - 搜索启用时，根候选用公共随机数逐轮缩减。子节点按行动方的可见输入和合法动作索引，己方用 PUCT，敌方用冻结策略响应。叶估值按采样世界和估值输入缓存。
   - **Rare-Deck 焦灼残局池 + PFSP 按局多对手混排**：在线 PPO 采集强制 `simulations == 0`；默认 35% 的指定续局比例，从 `OmegaCloseStatePool`（`CloneFastExact` 保留手牌与 `PublicHandTracker` 一致性，仅重洗牌库，按 $[p(1-p)]^3 / \sqrt{1+\text{freq}}$ 逆频加权罕见对局）续局；支持逗号分隔多对手路径（`self,hist1.rnet,hist2.rnet`）按四局区块轮换；完整区块保持新开局先后手均衡，继承 `rosters.json` 84 副零样本隔离牌组。
   - 训练前核对行为权重指纹、输入有限性、留出卡及组合暴露，并重放三个阶段的动作对数概率。

2. **非对称 PPO、EMA 锚点与采样控制**：
   - **特权 Critic GAE + 按回合折扣**：使用冻结 `priv_wdl_head` 产出低方差特权基线 $V_{\text{priv}}$，按回合边界（默认同回合的折扣和迹系数均为 1）计算 $\text{GAE}(\lambda)$；
   - 默认保留全样本。启用 `confidentKeepProb` 后，只对高置信主阶段策略项抽样并修正权重。超过 `klLrTarget` 会降学习率，超过 `targetKl` 会提前结束训练。
   - **可学习度加权 + 合法构筑掩码信念损失 + `id_residual` L2 正则**：信念损失仅对敌方职业+中立非衍生非留出列计算（消除 6~7× 零列稀释），`train_omega.py` 同步支持 `--use-muon`、`--ema-decay`、`--confident-keep-prob`、`--exit-margin-boost` 与 `--kl-lr-target`。

3. **跨语言推理与吞吐加速基础设施**：
   - **纯 C# `NativeSimdInferencer`**（`RNETv214`，兼容 `v211/v212`）：稀疏 `bel_obs` 列累加、4-row 寄存器分块 `LinearSpan`、向量化 `RmsNorm` 与全量 `SimdOps.AddScaled / MulInPlace`；
   - **异步零 LOH CUDA TCP 客户端**：`SendBatchOverStreamAsync` 采用 `ArrayPool<byte>.Shared` + `MemoryMarshal.Cast` + `WriteAsync / ReadExactlyAsync`，搭配 `GumbelSearchPilot` 同世界轮次 `Task.WhenAll` 波次批处理（Wave Batching）与多卡 CUDA Graph 守护进程（`OMG2/3/4`）。
- **数据加载与断点续训**：
  - `training_columns.py`：支持列式缓存（`--columnar-cache`）、显存直载（`--preload-training`，带 1/3 剩余显存上限保护）与有界双缓冲异步预取（`DoubleBufferedBatches`）。
  - `training_state.py`：原子写入训练断点（含模型、优化器、Scheduler、Epoch 排列与全套 RNG 状态），支持无损续训与确定性复现。

---

## 五、质量门禁、反泄露协议与可复现性

Reshadow-Omega 将「防止静默退化与数据泄露」作为一等工程原则：

1. **战争迷雾硬隔离**：`OmegaEncoder` 通过 `isVisibleToViewer` 对对手暗手、牌库与未公开 ExArea 强制走匿名分支；`OmegaContractChecks.cs`（`--omega-contract-test`）会在修改隐藏牌时逐位校验编码张量与网络输出完全不变。
2. **留出卡物理隔离与去文件名切分**：训练前固定 10 张虹/金卡与 2 组核心联动作为零样本留出集，在课程训练、PPO 采集（`rosters.json`）、信念监督与快照池蒸馏中全程物理隔离并输出暴露审计报告；课程训练/验证切分采用文件 SHA256 去重与 去除 episode ID 后的内容哈希。训练、列缓存和温度校准采用同一个切分函数，`<轨迹>.split-lineage.json` 可指定续局与重搜索共享的分组。
3. **S0 动作目录三层审计（`OmegaActionAudit.cs`）**：记录 `kernel` / `expanded` / `offered` 三层动作数量，检测动作截断与口径漂移。
4. **配对对阵门禁**。主门禁以四局配对块为统计单位，按职业格等权加总，以加权 Hoeffding 95% 区间判定。核心门禁包括：
   - **Gate 4A**：信念网络 Top-10 召回率相对均匀随机的倍数（要求 `≥ 2.50x`）；
   - **Gate 4B**：0-搜索裸网络 vs 旧贪心 AI 胜率（要求 `≥ 75.0%`）；
   - **Gate 5A**：完整搜索（ReshadowZero）vs 符号集束教师胜率（要求 `> 58.0%`）；
   - **Gate 5B**：12 道标准战术残局通过率（要求 `12 / 12`）；
   - **Gate 5C**：已见卡的 ID 残差消融，胜负得分的 95% 下界要求 `≥ 0.47`。真正的未见卡 AST 效应由独立的 Panel C 对照估计；
   - **V2 扩展评估**：G1–G4 未见体系泛化驾驶差 `skill_gap`、S3 共享种子母子配对复赛与 `AnalyzePrefix` 策略路线 DAG。

---

## 六、元环境生态演化闭环（构筑 + 对弈协同）

除了训练“怎么打牌”，Omega 还包含完整的**构筑演化与环境均衡求解系统**：

- **反对称构筑胜率代理 + CMA-MAE（`surrogate_cmamae.py`）**：
  - `DeckSetEncoder`（Set-Transformer）将任意 40 张合法构筑编码为置换不变的隐向量 $z$ 与二维风格行为描述符（节奏 Pace / 爆发 Burst）；
  - `AntisymmetricMatchupSurrogate` 按 $\hat{w}(A, B) = \sigma\big(g(z_A, z_B) - g(z_B, z_A)\big)$ 建模对局胜率，**从结构上恒满足** $\hat{w}(A,A) = 0.5$ 且 $\hat{w}(A,B) + \hat{w}(B,A) = 1.0$；
  - 结合 CMA-MAE 质量多样性优化与合法卡组投影，高效探索 7 职业新构筑并回流 C# 实战复验。
- **双层生态均衡与动态种群模拟（`MetaEcologySolver.cs` & `OmegaPopulationStudy.cs`）**：
  - 求解 **72/28 双层环境均衡**（72% 追逐胜率的流动玩家 + 28% 均匀分布在 7 个职业的忠诚玩家，辅以 50/50 与 90/10 敏感性分析）；
  - 通过 **HodgeRank 分解**量化环境的传递性强度（Transitive Energy）与剪刀石头布循环度（Cyclic RPS Ratio）；
  - 支持单卡边际消融（Champion Card Ablation）以及带滞后/惯性/换职成本的多轮动态种群模拟。

---

## 七、目录结构速览

### Python 侧（`tools/reshadow_omega/`）

| 文件 | 职责 |
|---|---|
| `omega_core.py` | `ReshadowOmegaModel` V3（Tree-Aware AST + AdaLN + 动态 K `ActionSetAttention`）、`RNETv214` 导出、CUDA Graph TCP 推理守护进程 |
| `train_omega.py` | 课程训练器（BC / DAgger / Gumbel R-NaD + Muon/EMA + Confident Subsampling + ExIt Margin + `kl_lr_target`） |
| `train_policy_ppo.py` | V3 纯在线非对称 PPO（EMA 策略 KL 正则、特权 GAE、按回合折扣、Confident Subsampling、KL 双刹车、零样本审计与比率门禁） |
| `omega_optim.py` | `Muon`、`HybridMuonAdamW`、`ModelEma`、`learnability_weights` |
| `pfsp_league.py` | PFSP 优先虚拟自博弈对手池管理（按有效局数等价更新滑窗胜率） |
| `distill_snapshot_pool.py` | 跨代快照池集成蒸馏（多快照教师 → 单 EMA 学生，输出 `.lineage.json` 谱系审计） |
| `calibrate_wdl_temperature.py` / `diagnose_v2_calibration.py` | WDL 温度校准与独立三切分（`cal_fit` / `cal_test`）校准及信念诊断 |
| `run_v2_ppo_sprint.py` | V2.1 端到端 PPO + PFSP + 蒸馏 + 独立校准 + 残局/教师诊断一键冲刺脚本 |
| `surrogate_cmamae.py` | Set-Transformer 构筑编码 + 反对称胜率代理 + CMA-MAE 构筑演化（牌组键规范排序与 `valMeasured` 标记） |
| `training_columns.py` / `training_state.py` | 内容哈希列式缓存（`episode-columns-v4`）、双缓冲预取、原子训练状态保存与恢复 |
| `gpu_timeslice.py` | 同卡训练/推理微批次时分仲裁 |
| `test_*.py` / `verify_*.py` | 56 项自动化测试套件（含 `test_v2_upgrades.py`、`test_audit_229_regressions.py`、`test_audit_231_regressions.py`） |

### C# 侧（`game/tools/decksearch/Omega/`）

| 文件 | 职责 |
|---|---|
| `OmegaEncoder.cs` | 符号 AST 导出、全阶段 64×40（含 8 槽公开动作历史与 `symlog`）/ 动态 K×20 编码、战争迷雾与 `IsOriginFromDeck` 隔离 |
| `OmegaInference.cs` | `NativeSimdInferencer`（`RNETv214` AdaLN + 4-row SIMD + `AddScaled` + 稀疏 `bel_obs`）与异步零 LOH CUDA TCP 客户端 |
| `GumbelSearchPilot.cs` | Gumbel Sequential-Halving 信念决定化搜索（Wave Batching + 跨世界均值抉择）与 `OTRAJ003` 轨迹录制 |
| `OmegaHistoryPilot.cs` | V3 双向 Opponent-PUCT Gumbel-IS-MCTS（Gumbel(0,1)+CRN + 敌方回合入树 + 4 页深展） |
| `OmegaOnPolicyTrajectory.cs` / `OmegaCloseStatePool.cs` | `OTRAJ007` 并发纯在线采集器、留出名单与按牌表对加权的续局池 |
| `OmegaLossDiagnosis.cs` | 公平教师对弈败因归因诊断（错斩/交换/节奏/换牌/抉择统计） |
| `OmegaTrainingPipeline.cs` | Stage 4-BC / DAgger / Stage 5 自对弈编排、配对消融与学术硬门禁考核 |
| `MetaEcologySolver.cs` / `OmegaPopulationStudy.cs` | 72/28 环境均衡、HodgeRank、单卡消融、动态多轮种群模拟 |
| `OmegaContractChecks.cs` | 全量端到端 C# 契约与战争迷雾/克隆等价性自测套件 |

---

## 八、当前验证与历史基准

### 2026-12-03 · RNETv214 / OTRAJ006

- **轨迹回放**。16 局自对弈采集到 799 个有效决策，其中主阶段 725 个、换牌 32 个、结算抉择 42 个。C# 采样概率与 Python 重算的最大比率误差为 `5.48 × 10⁻⁶`。10 张留出卡和 2 组留出联动均为零暴露。跨页另有 65 和 129 动作的回归用例。
- **短程棋力对照**。从相同初始权重出发，PPO 更新一轮后的裸网与初始裸网在留出牌组上打了 448 局，覆盖 28 个职业对阵格，233 胜、215 负，得分 **52.01%**。分层 95% 区间为 **39.18%–64.84%**，当前样本不足以确认棋力提升。448 局的引擎回放均复现了原终局。

### 历史基准（RTX 4060 Laptop GPU）

| 模型 / 配置 | 对手（224 局配对） | 总胜率 | 先手 | 后手 | 零样本留出隔离 |
|---|---|---:|---:|---:|:---:|
| `v2_final_cal.rnet`（0 搜索裸网） | Legacy Greedy | **76.34%** | 75.89% | 76.79% | 全卡池 |
| `v2_final_cal.rnet`（`search16`） | 自家 0 搜索裸网 | **73.66%** | 69.64% | **77.68%** | 全卡池 |
| `v21_final_cal.rnet`（0 搜索裸网，320 局 PPO） | Legacy Greedy | **72.32%** | 69.64% | 75.00% | **严格隔离（0/10 暴露）** |

- V2.1 32 局公平教师诊断（`w=5, d=4, N=8`）：从 `iter0_cal` 的 `37.5%` 提升至 **`50.0%`（+12.5 pp，`missed_lethal=0`）**；
- 早期 V3 `RNETv213` 跨语言回放覆盖 449 步，最大概率比率误差为 `4.49×10⁻⁴`。

---

## 训练与评估对照

- OTRAJ003 仍使用固定 64 动作物理行。行标志的最高位标记同一决策的续页，训练按决策头采样、拼接动作列，WDL 与信念监督每个决策只计算一次。OTRAJ007 另存初始牌组来源的暗手槽监督。采集器为 PPO 轨迹写入与文件哈希绑定的 `.matches.json`，记录母局分组、版本、对手、先后手与终局。
- PPO manifest 使用 `advantageBaseline` 选择 `public`、`privileged` 或 `monte-carlo`。启用 `compareGaeBaselines` 可以在同一批轨迹上输出三种基线的分阶段解释方差。用 `validationFraction` 按母局预留一组采集轨迹检查更新后 KL，`slotBeliefCoef=0` 可做槽位监督消融。
- Sprint 支持 `--seed`、`--close-fraction`、`--advantage-baseline`、`--slot-belief-coef`、`--league-specialist` 和 `--promotion-blocks`。对比续局比例时固定初始产物、训练量、评估牌表和每组训练种子。候选须通过配对晋升检查才进入下一轮采集。
- 双臂挑战支持 `pilot: "bare"`、`"sampled-bare"`、`"gumbel"` 和 `"history"`，可分别固定权重、采样温度与搜索预算。显式设 `OMEGA_GUMBEL_FORCE_END_TURN=1` 可对照强制保留结束回合的搜索变体。
- 已见卡 ID 消融可用 `OMEGA_ID_ABLATION_BLOCKS` 指定预算。严格 Panel C 可设 `ruleAblations: true`，在已核对训练暴露证据的未见卡上用同一冻结权重比较完整 AST、基础属性和交换规则三种配置，输出 `rule-ablation-report.json`。默认按 3 个百分点的目标半宽定预算，缩减块数的运行会标记为筛查。
- 构筑代理报告未见牌表的校准与验证结果。若请求提供 `timeHoldoutRecords`，这些跨期实测对局只进入外部验证。建议基于真实复赛结果对比高预测收益、新颖生态位与随机候选。

## 九、快速上手与常用命令

### 1. 构建与全量契约自检
```powershell
# 构建 Release 版本
dotnet build game/tools/decksearch/DeckSearch.csproj -c Release

# 运行 C# 全量 Omega 契约测试（战争迷雾、决定化克隆、SIMD/RNET 对齐等）
dotnet run --project game/tools/decksearch/DeckSearch.csproj -c Release -- --omega-contract-test

# 运行 Python 单元测试
python -m unittest discover -s tools/reshadow_omega -v
```

### 2. 启动训练与研究任务
```powershell
# 全课程端到端训练（Stage 4-BC -> DAgger -> Stage 5 Gumbel 自对弈 + 门禁复验）
dotnet run --project game/tools/decksearch/DeckSearch.csproj -c Release -- --train-omega

# V2.1 端到端纯在线 PPO + PFSP + 零样本隔离蒸馏 + 独立 cal_test 评估冲刺
python tools/reshadow_omega/run_v2_ppo_sprint.py --iters 4 --games-per-iter 80 --temperature 1.0

# 单独采集 OTRAJ007 纯在线自博弈轨迹（继承 rosters.json 零样本隔离）
dotnet game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll --omega-collect-onpolicy `
  <model.rnet> <out.otraj6> 80 20261400 1.0 0 16 none 0.35 <rosters.json>

# 224 局正式配对基准（policy-vs-legacy / search16）
dotnet game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll --omega-baseline policy-vs-legacy 56 0 24 20261203 <model.rnet>
dotnet game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll --omega-baseline search16 56 0 24 20261203 <model.rnet>
```

### 3. 生态演化与专题研究
```powershell
# 12 道标准战术残局考核
dotnet run --project game/tools/decksearch/DeckSearch.csproj -c Release -- --puzzle-omega <model.rnet>

# 动态种群生态模拟（72/28 忠诚+流动玩家）
dotnet run --project game/tools/decksearch/DeckSearch.csproj -c Release -- --omega-population <model.rnet> 10 3 8 42 4 250

# V2 挑战者统一研究 / 策略路线 DAG 分析
dotnet run --project game/tools/decksearch/DeckSearch.csproj -c Release -- --omega-challenge-study <study.json>
dotnet run --project game/tools/decksearch/DeckSearch.csproj -c Release -- --omega-route-study <route.json>
```

---

## 十、延伸设计文档索引

更细粒度的演进历史、代码审计记录与实验数据请参阅 `docs/` 目录：
- `docs/234-SpireNet调研与ReshadowOmega可借鉴技术报告.md`：SpireNet 调研与 AdaLN、Confident Subsampling、Rare-Deck、`symlog`、KL 自动刹车落地依据
- `docs/231.md`：Reshadow-Omega 8 维度代码深度审阅与 V3 架构/搜索/RL/吞吐升级路线图
- `docs/230-229审阅全量修复与V2.1零样本隔离实测报告.md`：V2.1 全量加固修复、回归测试与零样本实测报告
- `docs/229.md`：Reshadow-Omega 工程可信度与在线 PPO 专项独立审阅
- `docs/228-ReshadowOmega-V2实测成果与227修复报告.md`：V2 首次全链路训练成果与 227 Bug 修复记录
- `docs/226-ReshadowOmega-V2全面升级施工方案.md`：V2 19 项核心升级总览与二进制契约说明
- `docs/222-AlphaDefect调研与ReshadowOmega可借鉴技术报告.md`：Muon、EMA、快照池蒸馏与可学习度加权理论依据
- `docs/223-Omega挑战者代码施工规格.md`：S0–S4 挑战者框架、历史树与在线 PPO 施工规格
- `docs/221-ReshadowOmega-演化吞吐性能报告.md`：SIMD vs CUDA 批推理与多叶批处理性能归因
- `docs/215-ReshadowOmega-初期技术报告.md`：v0.1 首次全栈训练基准与工程教训
- `docs/220-项目目录导览.md`：整个 Reshadow 双仓库结构边界与资产说明
