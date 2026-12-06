# Reshadow-Omega 技术介绍与训练架构文档

**Reshadow-Omega** 是面向 *Shadowverse: Worlds Beyond*（影之诗 WB）同人复刻引擎（`game/src/KernelV3`）构建的**非完全信息卡牌博弈强化学习与元环境生态演化系统**。

它旨在回答一个核心工程与研究问题：**在不依赖大规模人类棋谱的前提下，如何训练一个严格遵守战争迷雾、能够理解卡牌可执行规则（AST）以零样本泛化至未见新卡、并在 7 职业非传递克制生态中持续自我进化的卡牌对战与构筑 AI？**

新建训练默认使用 **Omega V5（64 槽 × 56 维实体、28 维动作、6 层 256d / 8 heads、RNETv220）**，已彻底移除 V1–V4 旧权重与旧契约兼容分支。V5 在编码侧补齐 `isActivePlayer`、对手当前 PP、对手超进化解锁、已知暗手攻血费与 0 费唤灵桶并默认关闭人工换牌启发式；在架构侧升级为 3-Token 状态/策略读出（`[CLS]+[OPP_BELIEF_CTX]+[MY_DECK_CTX]`）、每层独立实体关系偏置（修复 `cannot_destroy` 规则 BUG）、2 层宽 FFN 5-bit 双向 `ActionSetBlock`、`act_in_norm` + `30*tanh` 策略软截断、残差化特权 Critic 与静态分桶原生 SDPA AST 编码器；并从数学结构上根治了 8 处梯度爆炸源。

- **在线训练**。C# 写出 OTRAJ009，记录各子步的 `old_action_logp`。Python 在线加载器兼容 OTRAJ004–007，课程和搜索轨迹使用 OTRAJ008。换牌和多选按已选前缀重新打分。单页 PPO 决策复用已预取的 GPU 数据，跨页决策合并全组动作。快照蒸馏沿用相同的条件动作集合，并跳过缺少有效选择记录的结构化样本。
- **宽动作**。轨迹仍按 64 个动作一页存储。课程训练、在线 PPO、快照蒸馏和搜索合并整组后执行动作注意力。CUDA 按 64 至 4096 个动作的二次幂分桶，宽度越大每批并发越低。纯价值请求只发送状态特征。
- **在线联赛**。对手按四局区块安排席位和先后手。续局池支持跨轮残局前缀持久化（`OmegaClosePrefixes`）与同盘面镜像续局，按真实牌表对的频率做逆频加权。PFSP 的更新来自对应历史对手的有效新开局 W/D/L，支持全局与按特定对手/先后手条件补弱采样，并提供独立 Exploiter 训练入口（`train_exploiter.py`）。
- **对照评估**。挑战配置可在 `arms.A.rnetPath` 与 `arms.B.rnetPath` 分别指定模型，`pilot: "bare"` 对应采集器的零搜索策略，历史搜索支持 `historyDepth`（1–8）与按回合展开 `historyTurns`。评估采用留出牌组、28 个职业对阵格与每块四局的交换协议，支持固定 5–6 跨代锚点 Bradley–Terry 评分（`bradley_terry.py`）与冻结评估牌组校验的 CMA-MAE 训练池安全更新（`deck_pool_updater.py`）。

---

## 一、它是什么：核心定位与设计哲学

与传统只训练固定卡表黑盒策略的卡牌 AI 不同，Reshadow-Omega 采用**神经符号融合（Neuro-Symbolic）+ 搜索强化 + 元生态演化**三层设计：

| 层次 | 代码落点 | 核心职责 | 不可妥协的工程约束 |
|---|---|---|---|
| **符号内核与对弈引擎** | `game/src/KernelV3`<br>`tools/decksearch/Omega/` | 精确规则执行、AST 提取、战争迷雾编码、信念决定化克隆、高速并发自对弈、生态均衡求解 | 严格战争迷雾隔离；与 PyTorch 张量契约逐位对齐；纯 C# AVX2 推理误差 `< 1e-4` |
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
    subgraph CS["C# 符号内核与仿真引擎 (tools/decksearch/Omega)"]
        K["KernelV3 战斗状态机<br/>精确规则 / CloneDeterminized"]
        ENC["OmegaEncoder<br/>战争迷雾隔离 · 64x56 实体(含8槽公开动作历史) · 动态 K×28 动作"]
        PILOT["搜索驾驶员<br/>GumbelSearchPilot / OmegaHistoryPilot<br/>公共随机数 · 双向 PUCT 信息集树 · 32 粒子过滤"]
        SIMD["NativeSimdInferencer<br/>纯 C# AVX2 FMA 4-Token 分块 + 向量 Exp/SiLU (RNETv220 · 动态 K)"]
        ECO["MetaEcologySolver & PopulationStudy<br/>72/28 双层均衡 · HodgeRank · 动态种群模拟"]
    end

    subgraph IPC["二进制数据与推理桥梁"]
        TCP["CUDA 守护进程 (OMG5/6/7/8 + OMSH)<br/>共享内存载荷 · 预分配 Pinned · 多模型 · CUDA Graphs"]
        SHARD["轨迹分片<br/>OTRAJ008（搜索/教师/重分析） · OTRAJ009（纯在线）"]
        RNET["轻量推理权重<br/>RNETv220 (.rnet，纯 V5 契约)"]
    end

    subgraph PY["Python 训练与演化引擎 (tools/reshadow_omega)"]
        MODEL["ReshadowOmegaModel V5<br/>分桶 SDPA AST + STE 信念 + 6L/256d 每层关系偏置 + 2层双向 ActionSetBlock"]
        TR1["课程训练器 train_omega.py<br/>BC -> DAgger -> Gumbel R-NaD (可选 --use-muon / --ema-decay)"]
        TR2["在线 RL 训练器 train_policy_ppo.py<br/>SPO/PPO + EMA 磁体 KL + 16-Query 特权 Critic + HL-Gauss"]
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

## 三、神经网络架构详解（`ReshadowOmegaModel` V5）

V5 默认规格为 **6 层 256d / 8 heads（~10.8M 参数）**，启用长度分桶原生 SDPA + QK-Norm AST 编码器、2 层宽 FFN 双向 5-bit `ActionSetBlock` + `act_in_norm` + `30*tanh` 软截断、每层独立实体关系偏置、3-Token 状态/策略读出（`CLS + OPP_BELIEF_CTX + MY_DECK_CTX`）、纯 `log_softmax` 槽位监督 + 无梯度 3 轮水填充 STE 投影，以及残差化特权 Critic（带独立 `priv_deck_pool` 与 `priv_kv_norm`）。C# SIMD 仅读取 V5 `RNETv220`（已删除 V1–V4 旧权重加载代码），CUDA 守护进程加载对应 `.pt` 权重。

```mermaid
flowchart LR
    AST["卡牌规则 AST + 17维元数据<br/>(+ Deep Tree-Aware 有向树/相对位置偏置)"] --> SE["SymbolicAstEncoder<br/>Tree-Aware Structural Attention<br/>+ 2层树偏置Transformer + 4-Query池化 + ID Residual"]
    SE -->|"ast_only / full_emb"| BEL["OpponentBeliefNet V4<br/>按职业混合低秩原型 + AST语义/历史池化 + 3轮槽位容量与不确定性"]
    BEL -->|"deck_posterior & 暗手期望/风险嵌入"| TOK["64 槽实体序列 [B, 64, 56]<br/>[CLS]+墓地摘要 + [MY_DECK_CTX] + 手牌/暗手/场面/纹章 + 8槽历史"]
    DECK["己方牌库袋 own_deck_bag"] --> DP["DeckAttentionPool<br/>4-Query 注意力池化"] --> TOK
    TOK --> BB["V4 Transformer 主干 (L 层)<br/>AdaLN Pre-RMSNorm + QK-Norm + SDPA + 实体关系偏置 + SwiGLU"]
    BB --> WDL["WDL 价值头 [Win/Draw/Loss]"]
    BB --> POL["解耦动态 K 策略头 (K 可至 4096)<br/>Pointer + Bilinear + 融合素材池化 + ActionSetBlock"]
    BB -.->|"仅训练期 · 导出裁剪"| AUX["训练期辅助头<br/>16-Query 特权 Critic · KataGo 4维 · HL-Gauss 30-bin"]
```

### 1. 支柱 I：`SymbolicAstEncoder`（Deep Tree-Aware 可执行符号 AST 编码器）
- **输入**：每张卡的规则 AST 节点序列（`typeId` 词表嵌入 + 节点深度 `depth ∈ [0,15]` 嵌入 + 2 维数值 `[symlog(v), is_nonzero]` 投影）、17 维元数据（8 职业 one-hot + 5 卡种 one-hot + 费用/攻/血/是否衍生卡）、先序遍历还原的**有向树结构偏置（父子/兄弟边 + 相对深度 + 相对位置偏置 + 元数据根节点）**，以及可选的 `OrderedRuleEncoder`（`Conv1d`）。V4 默认开启深层树偏置（`astTreeBias`/`astMetaRoot`/`astRelPos`），所有 AST 嵌入在导出 `RNETv219` 时离线烘焙为固定卡表，C# 推理期**零额外开销**。
- **双通道嵌入与零样本机制**：
  - `ast_only`：纯符号 AST 经 Tree-Aware + 2 层 Transformer 池化后的语义向量；
  - `full_emb = full_norm(ast_only + id_residual)`：叠加逐卡可学习残差。
  - 训练期施加 **30% Card-ID Dropout**，迫使主干始终依赖 AST 语义；对零样本留出卡（`zero_shot_mask`）或新卡包未知卡，物理清零 `id_residual` 并在 C#/Python 共享屏蔽掩码，用于隔离留出卡的 ID 残差，泛化强度由独立对弈验证。

### 2. 支柱 II：`OpponentBeliefNet` V4（低秩体系混合与不确定性感知信念网络）
- **输入**。使用对手职业、已公开牌袋 `obs_opp_bag / 3`、公开牌 AST 语义、出牌历史和全局局势。公开手牌追踪区分牌库检索、衍生生成和回手，只将有公开证据表明源自初始牌库的牌计入牌袋。
- **双级后验推断与风险注入**：
  1. **低秩体系混合牌库后验 `deck_posterior`**。经合法构筑掩码过滤后，用 `bel_deck` 和按职业混合的低秩原型预测每张候选卡在对手暗手和牌库中的期望剩余张数。公开墓地摘要仍可使用留出卡的纯 AST 嵌入。
  2. **三轮容量投影与不确定性注入**：结合每个暗手槽位的 **16 维公开读牌特征**（`SLOT_FEAT_START = 24..39`，含在手回合数、换牌保留 `KeptInMulligan`、`symlog` 增幅/墓地计数、敌方上回合未耗 PP、换牌抽入/衍生回手来源等）与 `ast_only_emb` 打分，经 **3 轮迭代容量分配（`project_slot_capacity`）**产出 `slot_probs`；同时向主干注入加权期望与 `top1` 门控融合向量及 **3 维槽位不确定性风险特征**（`[normalized_entropy, top1_prob, threat_mass]` via `bel_slot_risk`）。

### 3. 支柱 III：`DeckAttentionPool` + V4 AdaLN / 关系偏置主干
- **实体序列契约（64 槽 × 56 维）**：
  - Token 0：`[CLS_GLOBAL]`（含双方血量/血上限、回合、PP、EP/SEP、双方圣盾、进化解锁、己方职业 `feats[25]`、阶段标志 `feats[24]`、经 `symlog(x) = sign(x)·ln(1+|x|)/3.5` 缩放的连击/死灵/协作/土印资源计数，以及 **4 槽公开墓地关键随从摘要 `feats[52..55]`**）；
  - Token 2：`[MY_DECK_CTX]`，由 **`DeckAttentionPool`**（4 个可学习 Query + `log1p(copies)` 数量偏置）对己方牌库袋做注意力池化，并融入墓地摘要语义；
  - 实体槽位依次编码己方手牌（含激奏/结晶/爆能出牌形态 `feats[40]`）、对手暗手（严格走匿名分支，绝不读取真实卡号）、双方场面（含拆分的潜伏/威压、伤害免疫/交战免疫、不可指定、不可破坏、免费进化、实体计数器 `X`、最大攻击次数与剩余攻击次数、当回合入场、敌方 `canHitAny` 等 `41..52` 维 V4 扩展状态）、双方纹章，以及 **8 槽公开动作历史事件 Token**（己方最近 4 张出牌 `zone=11` + 敌方最近 4 张出牌 `zone=12`）。
- **V4 主干块（`V2TransformerBlock` + AdaLN + SDPA + 实体关系偏置）**：**AdaLN Conditioned Pre-RMSNorm**（由 Token 0 全局上下文 + 对手职业经 `cond_proj` 与零初始化 `ada_proj` 调制每层 `ln1/ln2` 缩放，C# 侧每层仅算 1 次等效 Gamma）+ **Attention QK-Norm** + **PyTorch SDPA 融合注意力** + **场面实体成对关系偏置 `entity_relation`**（同阵营/可击杀/存活/守护）+ **SwiGLU FFN**（`ffn_dim ≈ 8/3 · d_model` 向上 32 对齐）。

### 4. 支柱 IV：解耦动态 K `ActionSetBlock` 策略头 + 公开/16-Query 特权双 Critic
- **28 维动作特征 + 动态 K `ActionSetBlock`**：
  - 每个合法动作拼接 `src_token`、`dst_token`（`FuseCards` 多素材动作按 `af[24..26]` 3×22 位掩码对全部素材 Token 做均值池化）、全局 `[CLS]`、动作类型 `kind_emb` 以及 **28 维动作特征**（补齐出牌形态、费用比、抉择展开角色位 `20..23`、`SelectMode` 标志 `27`，V4 屏蔽主阶段硬编码人工启发式）。
  - **解耦主干动态 K 打分（`score_actions`）**：当合法动作超过 64 个（最高 4096）时，合并全部合法动作仅执行 **1 次** Transformer 主干前向并一次性送入含硬空指针（`null_src`/`null_dst`）、4 关系 16 项 LUT 动作对偏置（`action_rel_bias`：`same_src`/`same_dst`/`same_kind`/`src_is_dst`，经 `RNETv219` 扩展位导出至 C# SIMD）与 SwiGLU FFN 的 **`ActionSetBlock`**，实现 100% 跨页置换不变性。
- **公开 WDL 价值头**：拼接 `[CLS]` 与 `[MY_DECK_CTX]` 预测 `[Loss, Draw, Win]` 三分类概率，100% 由真实对局终局监督。
- **训练期专属辅助头（导出 `RNETv219` 时裁剪，推理零开销）**：
  - `priv_wdl_head`（不对称特权 Critic）：通过显式 `CriticContext` 以最多 **16 个公开实体 Token（CLS/己方手牌/己方场面）**作为 Query 对对手真实暗手与剩余牌库做 Cross-Attention，独立 AdamW 优化器更新，直接驱动低方差特权 GAE；
  - `aux_head`（KataGo 4 维辅助头）+ `hl_gauss_head`（HL-Gauss 30-bin 分布头）。

---

## 四、训练架构详细介绍

Reshadow-Omega 的训练体系由**两条互补的训练路径**、**一套 V2 训练工艺组合**、**一套跨语言高性能推理/数据底座**以及**严格的防泄露与门禁协议**共同组成。

### 4.1 路径 A：渐进式课程训练管线（`--train-omega` / `train_omega.py`）

`OmegaTrainingPipeline.cs` 负责从冷启动到多代搜索蒸馏。课程冷启动默认使用 V4 192d / 6 heads / 4 layers、Hybrid Muon/AdamW、学习率预热和 EMA 0.995。CUDA 环境默认以列缓存和双缓冲预取供数。设 `OMEGA_TRAIN_PREFETCH=0` 可关闭自动预取，设 `OMEGA_TRAIN_COLUMN_CACHE=0` 可关闭列缓存，设 `OMEGA_DRILLS=0` 可跳过战术演练。

```mermaid
flowchart LR
    S4BC["Stage 4-BC<br/>集束教师对弈 + 4类残局演练<br/>(OTRAJ008)"] --> S4DAG["Stage 4-DAgger<br/>0-搜索裸网实战 + 教师在线纠偏<br/>(消除协变量偏移)"]
    S4DAG --> G4B{"Gate 4A / 4B<br/>信念召回 & 裸网胜率"}
    G4B --> S5G1["Stage 5 Gen-1<br/>Gumbel MCTS 自对弈<br/>+ R-NaD 锚点正则"]
    S5G1 --> S5GN["Stage 5 Gen-2..N<br/>滑动课程窗口 (剔除浅层BC)<br/>+ 持续自对弈提升"]
    S5GN --> G5{"Stage 5 硬门禁<br/>Gate 4B / 5A / 5B / 5C"}
```

1. **Stage 4-BC（监督冷启动）**：
   - C# 侧使用多步符号集束教师（Beam Teacher，`w=5, d=4`）在互不相交的训练牌组上高速采样实战轨迹，并补充 4 类通用战术残局演练（Tactical Drills），写入 `OTRAJ008` 分片。
   - **关键防毒守卫**：在挂起态（`IsWaitingForInput`）无法克隆推演时，系统明确标注 `PolicyTargetValid` / `LastChoiceWasSearched`，绝不将无搜索支撑的兜底动作伪造为高置信度标签。
2. **Stage 4-DAgger（协变量偏移校准）**：
   - 让 Stage 4-BC 产出的零搜索策略下场对战，由集束教师为策略实际遇到的盘面补充标注。DAgger 与强教师采集动态分配对局，空闲 worker 可继续接取任务。
3. **Stage 5（Gumbel Sequential-Halving 联赛自对弈 + R-NaD）**：
   - 使用 `GumbelSearchPilot` 执行信念采样决定化 + Gumbel Sequential-Halving 树搜索，构造 **Completed-Q 改进策略目标**。
   - **滑动课程窗口**：Gen 1 保留完整 Stage 4 基础，Gen ≥ 2 移除浅层 BC 轨迹，防止早期教师上限稀释高阶自对弈策略（可选通过 `--replay-bc-fraction` 混入受控比例防遗忘）。
   - **锚点正则**。R-NaD 用冻结上一代策略计算 KL，学生与锚点共用 `--deck-dropout` 扰动后的牌库袋。
   - **公开 WDL 正则**。`--wdl-deck-dropout` 在主阶段按设定概率遮蔽公开 WDL 头直接接收的 `[MY_DECK_CTX]`。共享主干、策略头、辅助头和特权 Critic 仍接收完整的共享表示。

### 4.2 路径 B：V4 纯在线非对称 SPO/PPO + PFSP 联赛（`train_policy_ppo.py`）

为解决离线搜索蒸馏中行为策略偏移、搜索成本高以及 7 职业循环遗忘问题，V4 构建了带全链路门禁、独立特权 Critic 与零样本隔离的高吞吐纯在线 RL 训练架构：

1. **双向 PUCT 历史搜索与 `OTRAJ009` 异步纯在线采集**
   - 搜索启用时，根候选用公共随机数逐轮缩减；己方与敌方节点均按各自可见信息集执行 **双向 PUCT**（带 Virtual Loss），结合 `OpponentRosterBelief.IncrementalFilter`（32 粒子信念过滤）与精确观测哈希置换表（`ComputePolicyObservationHash`）缓存叶估值。
   - **Rare-Deck 焦灼残局池 + 64–128 并发持续异步自博弈 + PFSP 多对手混排**：在线 RL 采集强制 `simulations == 0`，采用全量持续 `Parallel.ForEachAsync` 维持 64–128 局并发（无硬波次长尾屏障）；残局池带冷启动爬坡保护，按 $[p(1-p)]^3 / \sqrt{1+\text{freq}}$ 逆频加权续局，跨轮载入前缀限制在池容量 40% 以内并按需懒重放；支持逗号分隔多对手路径按四局区块轮换，继承 `rosters.json` 84 副零样本隔离牌组。
   - 训练前核对行为权重指纹、输入有限性、留出卡及组合暴露，并重放三个阶段的动作对数概率。
   - `--persist-close-pool` 按轮次保存最近三轮的残局前缀，文件最多保留 2048 条。抽到无效前缀时移除该槽并重抽。采样权重随牌表频次和快照使用次数衰减，非镜像换座续局共享同一份快照与洗牌种子。`--adaptive-matchups` 启用均匀覆盖与 PFSP 难度加权混排。

2. **非对称 SPO/PPO、EMA 锚点与采样控制**：
   - **独立特权 Critic GAE + 保均值分阶段归一化**：使用冻结 `priv_wdl_head`（无样本内预热泄露、独立 AdamW 优化器、关闭信念 Dropout）产出低方差特权基线 $V_{\text{priv}}$，按回合边界（默认同回合折扣与迹系数均为 1）计算 $\text{GAE}(\lambda)$；先做全局标准化，仅当阶段桶 ≥ 64 样本时做保均值方差缩放；
   - **默认 SPO 与可选 Dual-Clip PPO**。V4 的 SPO 在比率偏离较大时使用线性尾部惩罚，`--policy-objective ppo` 可切换至 Dual-Clip PPO。强制单动作步不计入熵和策略 KL。Actor 的 `kl_lr_scale` 与特权 Critic 的学习率调度独立。
   - **严格在策略公开/特权 WDL 与残局搜索重分析**：`wdl_loss`、`priv_loss` 与 `ema_td` 严格按 `is_online` 隔离离策略对手局；支持 `--reanalyze-every` 将 64 模拟双向 PUCT 搜索产出的 Completed-Q 策略与 WDL 软标签（交叉熵，`search_value_coef=0.25`）作为辅助损失；
   - **采样与非劣效晋升**。默认保留全样本。启用 `confidentKeepProb` 后只对高置信主阶段策略项抽样并修正权重。冲刺默认每轮 256 局，每 4 轮及末轮用 56 个配对块（224 局）筛查。置信区间上界不超过 `margin` 或配对点估计低于 `margin - SE` 时回滚。证据精度不足且未达到回滚阈值时继续训练。
   - **信念损失与消融**。信念损失只在对手职业和中立的合法构筑候选上计算 BCE，并排除留出卡。可用 `OMEGA_DISABLE_MULLIGAN_HEURISTIC=1` 或 `--mask-mulligan-heuristics` 做人工留牌分消融。

3. **跨语言推理与吞吐加速基础设施**：
   - **纯 C# `NativeSimdInferencer`**（`RNETv219`，兼容 `v211–v218`）：稀疏 `bel_obs` 列累加、4-Token 分块 AVX2 FMA `LinearTokens`（覆盖 `Wqkv`/`Wo`/`FfnGate`/`FfnUp`/`FfnDown`）、5 阶多项式向量 `Exp`/`SiLU`、`EvaluateBatch`/`EvaluateBatchAsync` 多核并行与全量 `SimdOps.AddScaled / MulInPlace`；
   - **CUDA 守护进程**。使用预分配的页锁定缓冲区、按槽复用的 `torch.cuda.Event()`、13 档批大小的 CUDA Graph，以及异步 TCP 连接。宽动作、纯价值、多模型与贝叶斯先验覆写（`OverrideDeckPosterior`）请求使用 `OMG5/6/7/8`。共享载荷使用 `OMSH`，校验读写边界并在连接结束时清理 `.ipc` 文件。设置 `OMEGA_CUDA_SHM=0` 可切换到纯 TCP。
   - 使用 `--actor-backend cuda` 启用异步 CUDA 采集。在线采集默认使用完整 FP32 精度，与训练前的行为概率复算一致。设 `OMEGA_DAEMON_FP16=1` 可显式切换为 BF16/FP16。配有同名 `.pt` 的历史对手可共用守护进程，单独提供 `.rnet` 的对手使用 SIMD。采集报告记录对手后端，`--calibration-games` 控制最终独立校准局数。
   - `--reanalyze-every` 使用带公共牌组先验和增量粒子过滤的历史树，默认每根 64 次模拟，轨迹包含搜索 WDL 软标签。V4 默认使用 SPO，`--policy-objective ppo` 可切换到 Dual-Clip PPO 做对照。
- **数据加载与断点续训**：
  - `training_columns.py` 为课程训练提供列式缓存（`--columnar-cache`）、显存直载与双缓冲异步预取。缓存命中默认校验输入路径、大小、修改时间及 manifest，`--verify-cache` 可执行完整 SHA-256 校验。在线 PPO 侧支持带页索引与多页状态去重的列式 mmap 缓存、延迟按行解码和零复制切分。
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
| `omega_core.py` | `ReshadowOmegaModel` V4（Deep Tree-Aware AST、按职业混合的低秩信念、动态 K `ActionSetBlock`、16-Query 特权 Critic）、`RNETv219` 导出与多模型共享内存 CUDA Graph 守护进程 |
| `train_omega.py` | 课程训练器（BC / DAgger / Gumbel R-NaD + 紧致原生类型 `--preload-training` + 预计算锚点 AST + Muon/EMA） |
| `train_policy_ppo.py` | V4 纯在线非对称 SPO/PPO（独立特权 Critic AdamW、严格 `is_online` 价值隔离、保均值分阶段方差缩放、跨轮 `kl_lr_scale`、搜索重分析 WDL 交叉熵、原子回滚与比率门禁） |
| `search_reanalysis.py` | 残局搜索重分析加载器与辅助策略/WDL 交叉熵损失（`omega-search-reanalysis-v2`，配合 C# `--omega-reanalyze`） |
| `omega_optim.py` | 批量 3D Newton-Schulz `Muon`（Q/K/V 分块正交化）、`HybridMuonAdamW`（支持独立特权 Critic 组）、`ModelEma`、`learnability_weights` |
| `pfsp_league.py` / `train_exploiter.py` | PFSP 分层对手池（近 3 代样本量加权 Beta 困难度 + `max_specialists` 淘汰上限）与无磁体多轮 CUDA Exploiter 训练注册脚本 |
| `distill_snapshot_pool.py` | 跨代快照池集成蒸馏（自动推断模型规格 + EMA Warmup + 尾批梯度缩放 + 槽位/特权 WDL 蒸馏 + 共享 AST 反向图） |
| `calibrate_wdl_temperature.py` / `diagnose_v2_calibration.py` | WDL 温度校准、T1–T3/T4–T6/T7+ 回合分桶指标、信念容量违规与生成牌切片诊断 |
| `run_v2_ppo_sprint.py` | 端到端 V4 SPO/PPO + PFSP + 256 局异步采集 + 64 模拟重分析 + 每 4 轮非劣效晋升 + 蒸馏 + 独立校准一键冲刺脚本 |
| `bradley_terry.py` | 固定 5–6 跨代锚点校验与 Bradley–Terry（MM + Bootstrap 95% 区间）评分器 |
| `surrogate_cmamae.py` / `deck_pool_updater.py` | 反对称构筑胜率代理 + CMA-MAE 构筑演化 + 隔离复验与冻结评估牌组哈希校验的训练池安全更新器 |
| `training_columns.py` / `training_state.py` | 单遍顺序构建课程列式缓存、在线多页去重列式 mmap 缓存（`OnlineColumnarView`）、双缓冲预取与原子训练状态 |
| `gpu_timeslice.py` | 同卡训练/推理微批次时分仲裁 |
| `test_*.py` / `verify_*.py` | 训练契约、轨迹兼容性、搜索重分析及缓存生命周期的自动化测试 |

### C# 侧（`tools/decksearch/Omega/`）

| 文件 | 职责 |
|---|---|
| `OmegaEncoder.cs` | 符号 AST 导出、V4 全阶段 64×56 / 动态 K×28 编码（含墓地摘要、出牌形态、完整关键词、融合多素材掩码）、战争迷雾与 `IsOriginFromDeck` 隔离 |
| `OmegaInference.cs` / `OmegaSharedPayload.cs` | `NativeSimdInferencer`（`RNETv219` + 4-Token AVX2 FMA `LinearTokens` + 向量 `Exp/SiLU` + 并行批推理）与 `Channel<T>` 多管线 `OMG5/6/7 + OMSH` 共享内存 CUDA 客户端 |
| `GumbelSearchPilot.cs` | Gumbel Sequential-Halving 信念决定化搜索（按需 `Policy`/`Value` 编码推理 + Wave Batching）与 `OTRAJ008` 轨迹录制 |
| `OmegaHistoryPilot.cs` / `OpponentRosterBelief.cs` | V4 双向 PUCT 信息集历史树搜索（深度 1–8 / 按回合展开、精确观测哈希 TT、32 粒子增量信念过滤 `IncrementalFilter`） |
| `OmegaOnPolicyTrajectory.cs` / `OmegaCloseStatePool.cs` / `OmegaClosePrefixes.cs` | `OTRAJ009` 64–128 并发持续异步采集器（多模型共享 GPU 对手）、冷启动爬坡残局池与按需懒重放跨轮残局前缀持久化 |
| `OmegaSearchReanalysis.cs` | `--omega-reanalyze` GPU 异步双向 PUCT 残局重分析（默认 64 模拟，写出含搜索 WDL 软标签的 `OTRAJ008` 与 `.reanalyze.json`） |
| `OmegaLossDiagnosis.cs` | 公平教师对弈败因归因诊断（错斩/交换/节奏/换牌/抉择统计） |
| `OmegaTrainingPipeline.cs` | Stage 4-BC / DAgger / Stage 5 自对弈编排、配对消融与学术硬门禁考核 |
| `MetaEcologySolver.cs` / `OmegaPopulationStudy.cs` | 72/28 环境均衡、HodgeRank、单卡消融、动态多轮种群模拟 |
| `OmegaContractChecks.cs` | 全量端到端 C# 契约、战争迷雾、克隆等价性与跨轮残局前缀异常注入自测套件 |

---

## 八、当前验证与历史基准

### 259 号文档 · Omega V5（`RNETv220`）全栈升级与梯度爆炸根治（2026-12-06）

- **梯度爆炸 8 源根治**：`belief_slot_loss` 改用原始 `unmasked_slot_logits` 的 `log_softmax` 交叉熵（梯度恒有界于 `[-1, 1]`）；`project_slot_capacity` 改用无梯度 3 轮水填充 + 纯 softmax STE；`bel_slot_risk` 统计量（`xlogy`/max/威胁质量）全面 `detach`；`prior_log` 下界 `1e-3` 且 slot logits 截断 `[-30, 30]`；动作头加 `act_in_norm` 与 `30*tanh(logit/30)` 软截断；`hl_gauss_targets`/`DeckAttentionPool`/`SymbolicAstEncoder` 池化关闭 autocast 强制 FP32；修复 `train_omega.py` BF16/FP16 非有限梯度步进污染与 Muon `3.5×` LR 配平；在线 SPO `ratio_clamp` 收紧至 `1.5` 并补齐 `dual_clip`。
- **V5 架构、编码与搜索升级**：默认主干扩容至 **6L 256d / 8 heads（10.8M 参数）**，清理 C#/Python 旧 V1–V4 兼容分支，导出格式升级为 `RNETv220`；补齐 `isActivePlayer`、`oppAvailPp`、`oppSuperEvolveUnlocked`、已知暗手基础攻血费并默认关闭换牌启发式；修复双端 `cannot_destroy` 误判战斗无敌 BUG；解除 `CudaTcpBatchClient` `_bulkAdmission` 串行锁并允许 `< maxBatch` 全量跨协程合批；Stage 5 评估与 Gate-5A/5B 切换至多步 `OmegaHistoryPilot`（`N=32`，深度上限放宽至 24，按回合覆盖己方完整回合 + 敌方反打）；修复课程早停权重、R-NaD 30% Dropout 错配、PPO `actor_stopped` 误 `break`、`is_online` 隔离泄漏与 PFSP 衰减复活弱对手。
- **验证结果**：C# Release 构建 `0 错误`，`--omega-contract-test` 通过；RTX 4060 Laptop GPU `--stage3-test` 共享内存 CUDA FP32 与 C# V5 SIMD 最大偏差 **`4.768 × 10⁻⁷`**（WDL `5.96e-8`、Policy `1.64e-7`、Deck `4.77e-7`、Slots `2.24e-8`）；新增 `test_v5_gradient_stability.py` 梯度爆炸专项压力测试 `3/3` 通过。

### Kaggle 双 T4 冷启动配置（2026-12-05）

- 4 个 CPU 核用于教师采集，CUDA 推理用 `OMEGA_MULTI_GPU=1` 和 `OMEGA_CUDA_PIPELINES=2` 分配到两张 T4。课程学习使用单卡原生 FP16、GradScaler 和双缓冲预取。CUDA Graph 在完成预热的同一流上捕获。
- 远程用 PyTorch 2.11/CUDA 13 和 .NET 10 验证。256 行微批的 FP16 学习烟测完成 2 次优化和 EMA 更新。双卡 FP16 推理短测为 12,892 局面/秒，两张卡各处理 5,120 个局面。共享内存 FP32 路径与 C# SIMD 的最大偏差为 `2.211 × 10⁻⁵`。
- 教师束搜索按生成顺序处理子局面，保留每个根动作的最高分结束局面和规定宽度的活跃前沿。同分顺序和随机种子保持原口径。Kaggle 上 7 个重叠战术演练样本逐字节一致，原先触发内存不足的 137 号演练已独立落盘。
- 首次 V4 冷启动的 BC 用时 363 秒，16 轮累计处理 430,480 行，约 1,185 行/秒，按验证综合损失导出第 2 轮。DAgger 两个采集工作线程用时 1,229 秒完成 420 局，产出 11,749 个纠偏决策，轨迹文件含 12,468 行，留出卡暴露为 0。
- **Stage 4 与 Stage 5 全课程完成（总耗时 13,245.6 秒）**：DAgger 12 轮微调后（第 2 轮 `valComposite=2.7893`，Top-10 信念召回 `0.5069`、`10.04×`），Gate-4A 通过（`0.033`），Stage 4 裸网络对旧贪心胜率 `75.4% [57.3%, 93.6%]`（169/224，`insufficient-precision`）。Stage 5 完成 3 代各 280 局 Gumbel 自对弈与 R-NaD 更新（`anchorKl=0.06`，Gen-3 第 2 轮 `valComposite=2.8955`、Top-10 信念召回 `0.4961`）。
- **Stage 5 内置评估与审计**：最终裸网络 vs 旧贪心 `68.3% [50.2%, 86.5%]`（153/224，`insufficient-precision`）；`ReshadowZero` vs 旧贪心 `78.6% [60.4%, 96.7%]`（176/224）；`ReshadowZero` vs 裸网络 `60.3% [42.1%, 78.4%]`（135/224）；Gate-5A `ReshadowZero` vs 集束教师（w=5,d=4）`38.4% [20.2%, 56.5%]`（86/224，`failed`）；Gate-5B 标准战术残局 `12/12` 通过；Gate-5C Seen-card ID 消融 `50.1% [31.8%, 68.4%]`（112/224，`insufficient-precision`）。`training-exposure-audit.json` 暴露与梯度隔离均 `passed`（`heldOutExposures=[]`），`candidate.json` 为 `awaiting-sealed-evaluation`，产物已校验取回至 `game/.omega-work/kaggle-v4-recovery/final/`。

### V4 开训预检与吞吐短测（2026-12-05）

- 冲刺先用 `--preflight` 验证起始权重规格、采集和学习端的 CUDA Python、牌组隔离及输出目录。默认候选 `stage5_gen3.pt` 如果早于 V4，脚本会要求显式指定起点。`sprint-inputs.json` 保存本轮输入摘要，输出目录以每次冲刺为单位。
- 严格模式重新校验宽松模式生成的列缓存，缓存身份包含轨迹和对局谱系文件。OTRAJ009 的有效终局奖励必须与 WDL 标签匹配。短采集复核了 84 副训练牌组、21 副留出牌组，以及 10 张留出卡、2 组留出联动。4 局 CUDA 采集的 231 个决策中暴露为 0，缓存前后最大 PPO 比率误差均为 `2.384 × 10⁻⁷`。历史初始化权重的训练来源需要单独核对。
- RTX 4060 Laptop GPU 本地 A/B 中，4,096 个决策的概率回放中位耗时从 1.446 秒降到 1.125 秒。8,192 行的暴露审计从 0.155 秒降到 0.141 秒。1,536 行、12 步的合成 PPO 更新从 2.486 秒降到 2.424 秒。更新时按普通批中最大合法动作位置裁去填充，宽动作和结构化分支沿用原有处理。数据用于比较局部路径，远程全流程吞吐仍需实测。

### 258 号文档全量实施与验证（2026-12-06）

- **架构与推理底座**：`SymbolicAstEncoder` 预缓存静态 padding 掩码消除每步 GPU-CPU 同步，新增按层树偏置缩放与元数据根双向偏置（离线烘焙零推理开销）；`ActionSetBlock` 新增 4 关系 16 项 LUT 动作对偏置并通过 `RNETv219` 扩展位与 C# SIMD 逐算子对齐；修复裸 FP16/BF16 dtype 失配、`_export_rnet` `zero_shot_mask` 信念屏蔽位、`belief_slot_loss` 零梯度死区、`HybridMuonAdamW` 衰减配平与 `ModelEma` buffer 同步；CUDA 守护进程新增 `OMG8` 协议支持 `OverrideDeckPosterior` 直通 GPU，并预分配可复用 `torch.cuda.Event()`。
- **在线 PPO、搜索与课程吞吐**：修复 `actor_stopped` 冻结 `ema_kl_val` 砸崩 `kl_lr_scale` 至 `0.01` 的硬伤；`train_exploiter.py` 改用配对块单侧 95% Paired-t 下界；SPO `ratio_clamp` 放宽至 `3.0`、GAE 向量化并从归一化排除强制单动作步、熵梯度按温度缩放、冲刺开启 `columnarCacheDir` 并在回滚时隔离未筛查快照。课程训练消除每步 `.item()` 同步、修复宽动作战术演练标签污染与 `Replay-BC` 分桶纯净度，列缓存复用单文件 `mmap` 并补全 `mode="clip"`。C# 侧 `OmegaHistoryPilot` 叶展开补齐己方回合收尾与敌方反打视野、查表改用轻量 `ComputeFastViewerNodeHash`，Stage 5 / 演练 / 评估全面切换 `Interlocked` 动态工作窃取，DAgger 消除无效学生推理，宽 `PendingChoice` 预留扩容至 24 槽。
- **验证结果**：C# Release 构建 0 错误，`--omega-contract-test` 通过；Python 单元测试 114 项（112 通过，2 项 Linux 专属跳过，0 失败）；RTX 4060 Laptop GPU `--stage3-test` 通过，共享内存 CUDA FP32 与 C# SIMD 最大偏差 `3.576 × 10⁻⁷`，FP16 批推理吞吐 `5,389 局面/秒`。

### 253 号文档实施

- 在线列缓存由父视图、切分和延迟列共享 mmap，最后一个使用者释放后关闭映射。缓存完整写入后发布，替换失败时恢复旧缓存。PPO 可将所需列直接取入锁页缓冲。
- 剩余 7 项开训前修复覆盖 Exploiter 原始权重、重分析去重采样、信念容量投影梯度、AST 树偏置初始化、对手公开计数器、Gumbel 重试预算和 CUDA staging。`--mask-mulligan-heuristics` 同步作用于采集、PPO 重放、蒸馏和 Exploiter。
- 课程训练按动作宽度组织主批次和 BC 回放，保留普通批次的预取路径。`paired_t` 和 `sprt` 要求 `--promotion-blocks` 为 0 或至少 56。更小的正数可配合 `hoeffding` 使用。

### 254 号文档实施

- 新权重使用 AST 元数据根的 Transformer 输出，旧检查点沿用其原有 AST 语义。Python 与 C# 的实体关系同时计入不可破坏词条，主阶段、状态估值和挂起抉择共用场面斩杀率。
- Stage 5 用当前权重作下一代的 R-NaD 锚点。蒸馏按行取数并按决策形状批量计算损失。重分析采用 4 步搜索预算，未访问动作的 WDL 使用与 Completed-Q 对齐的混合估值，小规模重分析数据可常驻 CUDA。
- 开局双方并行推理换牌。Exploiter 的 `--train-device auto|cuda|cpu` 独立于采集后端，CUDA 冲刺在轮次之间使用 GPU 更新 Exploiter，并用原始权重进行评估与注册。
- 本轮保留了课程训练的逐步非有限值检查，避免某一优化器跳步时其余优化器和 EMA 仍提交更新。完整历史树波次并行、单页编译、协议 SoA、模型结构升级及更大规模的课程和联赛调整留待首轮基线后评估。

### 253 / 254 号轻量验证（2026-12-05）

- C# Release 构建和 Omega 契约测试通过。Python 共 109 项，107 项通过，2 项 Linux 专属 GPU 时间片测试跳过。
- RTX 4060 Laptop GPU 的 Stage 3 自检通过。共享内存路径的 PyTorch FP32 与 C# SIMD 最大偏差为 `2.208 × 10⁻⁵`，FP16 批推理短测为 13,816 局面/秒。CUDA 重分析预载与 mmap 双缓冲的小样本张量对照通过。
- 启用换牌消融的 CUDA 采集短测完成 4 局、231 个决策。首次建缓存与重新打开缓存后的行为概率回放结果一致，最大比率误差为 `2.384 × 10⁻⁷`。
- 本轮验证使用契约测试和短测。棋力、收敛稳定性和完整训练吞吐仍待首轮数据验证。

### 252 号文档实施验证

- 四项 P0 已核对。C# SIMD 与 Python 使用一致的槽位容量投影。牌库 dropout 只遮蔽 WDL 的直接牌库输入，R-NaD 锚点使用同一扰动视图。课程轨迹记录双方回合边界，重分析按发起搜索一方实际开启的回合数截断。PPO 晋升筛查在置信区间上界低于或等于门槛，或点估计低于门槛减一个标准误时回滚。
- 已核对单页 PPO 快路径、蒸馏的在线决策筛选、公开对局特征、残局前缀按轮保序及惰性重放、动态教师采集、CUDA 批处理、SIMD 推理和列缓存。Stage 5 的精确斩杀搜索默认每根最多扩展 128 个节点，覆盖高血量下仍可能成立的连段斩杀。
- Gumbel 换牌推演使用规则引擎结算抽牌、PP 和回合触发。后手分支在先手 T1 最多做一步策略决策，再进入后手 T1 评估。重分析到达回合视野上限时直接评估该局面。损坏的残局回放事件会走新开局回退，PPO 的跨页校验跳过无分页数据的决策分组扫描，并仍会拒绝混入跨页组的单页记录。
- 2026-12-05 轻量复验通过 C# Release 构建和 Omega 契约测试。Python 共 106 项，104 项通过，2 项 Linux 专属 GPU 时间片测试跳过。本次未启动正式训练或重新跑 CUDA 基准。
- 历史 GPU 短测中，C# SIMD 与 PyTorch FP32 的最大偏差为 `8.702 × 10⁻⁶`。CUDA 晋升完成一个四局配对块，单页和跨页的合成 PPO 批次通过 CPU 与 CUDA 短测。正式训练的棋力、吞吐增益、Critic 更新配比和跨轮常驻进程收益仍待测量。

### 2026-12-03 · RNETv215 / OTRAJ006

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

- OTRAJ008 使用固定 64 动作物理行。行标志的最高位标记同一决策的续页，训练按决策头采样、拼接动作列，WDL 与信念监督每个决策只计算一次。OTRAJ009 另存初始牌组来源的暗手槽监督与多步逐子步采样对数概率。采集器为 PPO 轨迹写入与文件哈希绑定的 `.matches.json`，记录母局分组、版本、对手、先后手与终局。
- PPO manifest 使用 `advantageBaseline` 选择 `public`、`privileged` 或 `monte-carlo`。启用 `compareGaeBaselines` 可以在同一批轨迹上输出三种基线的分阶段解释方差。用 `validationFraction` 按母局预留一组采集轨迹检查更新后 KL，`slotBeliefCoef=0` 可做槽位监督消融。
- Sprint 支持 `--seed`、`--close-fraction`、`--advantage-baseline`、`--slot-belief-coef`、`--league-specialist` 和 `--promotion-blocks`。使用 CUDA 采集、SIMD 晋升筛查时默认重叠运行，可用 `--no-overlap-rollout` 关闭。`--promotion-backend cuda` 可让两个裸策略共用一个 CUDA 守护进程进行晋升筛查。
- Stage 5 自博弈每次精确斩杀验证默认最多扩展 128 个节点。可通过 `OMEGA_STAGE5_LETHAL_NODES` 调整采集预算。
- 双臂挑战支持 `pilot: "bare"`、`"sampled-bare"`、`"gumbel"` 和 `"history"`，可分别固定权重、采样温度与搜索预算。显式设 `OMEGA_GUMBEL_FORCE_END_TURN=1` 可对照强制保留结束回合的搜索变体。
- 已见卡 ID 消融可用 `OMEGA_ID_ABLATION_BLOCKS` 指定预算。严格 Panel C 可设 `ruleAblations: true`，在已核对训练暴露证据的未见卡上用同一冻结权重比较完整 AST、基础属性和交换规则三种配置，输出 `rule-ablation-report.json`。默认按 3 个百分点的目标半宽定预算，缩减块数的运行会标记为筛查。
- 构筑代理报告未见牌表的校准与验证结果。若请求提供 `timeHoldoutRecords`，这些跨期实测对局只进入外部验证。建议基于真实复赛结果对比高预测收益、新颖生态位与随机候选。

## 九、快速上手与常用命令

### 1. 构建与全量契约自检

以下命令从仓库根目录运行。

```powershell
# 构建 Release 版本
dotnet build tools/decksearch/DeckSearch.csproj -c Release

# 运行 C# 全量 Omega 契约测试（战争迷雾、决定化克隆、SIMD/RNET 对齐等）
dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --omega-contract-test

# 运行真实 GPU 推理与跨语言数值对照
dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --stage3-test

# 运行 Python 单元测试
python -m unittest discover -s tools/reshadow_omega -v
```

### 2. 启动训练与研究任务
```powershell
# 全课程端到端训练（Stage 4-BC -> DAgger -> Stage 5 Gumbel 自对弈 + 门禁复验）
dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --train-omega

# 使用包含 AST bank 和 rosters.json 的训练目录，先预检 V4 起点
python tools/reshadow_omega/run_v2_ppo_sprint.py --preflight --train-dir <train-dir> --init-ckpt <v4.pt> --out-dir <new-run-dir> --actor-backend cuda

# V4 在线 SPO/PPO 冲刺（默认 4 轮，每轮 256 局）
python tools/reshadow_omega/run_v2_ppo_sprint.py --train-dir <train-dir> --init-ckpt <v4.pt> --out-dir <new-run-dir> --actor-backend cuda

# 单独采集 OTRAJ009 纯在线自博弈轨迹（继承 rosters.json 零样本隔离）
dotnet tools/decksearch/bin/Release/net10.0/DeckSearch.dll --omega-collect-onpolicy `
  <model.rnet> <out.otraj> 256 20261400 1.0 0 96 none 0.35 <rosters.json>

# 224 局正式配对基准（policy-vs-legacy / search16）
dotnet tools/decksearch/bin/Release/net10.0/DeckSearch.dll --omega-baseline policy-vs-legacy 56 0 24 20261203 <model.rnet>
dotnet tools/decksearch/bin/Release/net10.0/DeckSearch.dll --omega-baseline search16 56 0 24 20261203 <model.rnet>
```

### 3. 生态演化与专题研究
```powershell
# 12 道标准战术残局考核（--require-all 严格要求 12/12）
dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --puzzle-omega <model.rnet> --require-all

# 动态种群生态模拟（72/28 忠诚+流动玩家）
dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --omega-population <model.rnet> 10 3 8 42 4 250

# V2 挑战者统一研究 / 策略路线 DAG 分析
dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --omega-challenge-study <study.json>
dotnet run --project tools/decksearch/DeckSearch.csproj -c Release -- --omega-route-study <route.json>
```

---

## 十、延伸设计文档索引

更细粒度的演进历史、代码审计记录与实验数据见仓库的 `docs/` 目录。

- [258 号开训前多维度评分与满分方案](../../docs/258-ReshadowOmega开训前多维度评分与满分方案.md)记录独立七维度审阅、P0/P1/P2 全量修复实施与验证结果。
- [252 号开训前审阅](../../docs/252-ReshadowOmega开训前架构与训练逻辑审阅及满分方案.md)记录 P0 和 P1 的问题与修复方案。
- [253 号开训前架构代码审阅](../../docs/253-ReshadowOmega开训前架构代码审阅与满分方案.md)记录在线缓存、搜索及训练稳定性修复。
- [254 号开训前架构逻辑与吞吐审阅](../../docs/254-ReshadowOmega开训前架构逻辑与吞吐审阅及满分方案.md)记录课程配置、SPO、蒸馏和采集优化。
- `docs/248-ReshadowOmega训练前多维度审阅与满分优化方案.md`：开训前多维度代码审阅与 P0/P1 核心修复（宽动作/蒸馏崩溃修复、终局 WDL 防覆写、无偏信念损失、SPO 梯度防护、TF32 默认加速、持续并发与残局懒重放）
- `docs/243-ReshadowOmega强化学习架构与代码逻辑独立审阅及满分方案.md`：独立多维度架构与吞吐审阅及 Omega V4 满分演进路线图
- `docs/240-ReshadowOmega训练架构复核评分与实施记录.md`：239 号十项问题复核、独立评分、RNETv216/v217 与满分方案全量工程落地记录
- `docs/239-ReshadowOmega强化学习系统多维度审阅与满分演进方案.md`：RL 训练架构多维度审阅与十项关键问题诊断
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

