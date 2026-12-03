# Reshadow-Omega 强化学习系统多维度代码审阅与满分演进方案

> **审阅范围**：基于工作树源码独立审阅，覆盖 Python 训练/推理/演化栈（`tools/reshadow_omega/`）与 C# 编码/推理/搜索/采集/评估/生态栈（`game/tools/decksearch/Omega/`），未参考任何历史审阅文档。  
> **审阅基准版本**：`RNETv214` / `OTRAJ007` / 64×40 实体 / 动态 K×20 动作。

---

## 一、总评与多维度评分总览

**Reshadow-Omega** 是一个在学术理念与底层工程野心上都极高的非完全信息卡牌 RL 系统：它把可执行规则 AST 零样本编码、双栈（PyTorch CUDA Graph + 纯 C# AVX2 SIMD）逐算子对齐、多选/换牌前缀条件化精确 on-policy PPO、特权 Critic GAE、以及 72/28 元生态演化整合进了同一套代码库。

但直接逐行审阅源码后，系统目前处于**「顶层架构达到一线研究水准，但关键胶水代码、统计门禁参数、搜索边界条件与联赛/生态闭环存在多处阻断级缺陷」**的状态——例如主入口脚本 `run_v2_ppo_sprint.py` 存在未定义变量 `NameError` 会立即崩溃、`IsValidCurrentRnet` 拒绝当前正在导出的 `RNETv214`、`DeckSetEncoder` 静默截断 17 维特征的前 10 维、PFSP 会立即驱逐新注册对手、默认 56 块 Hoeffding 半径高达 `±18.15%` 导致门禁几乎不可通过。

### 多维度评分矩阵（总分：**72.8 / 100**）

| 维度 | 权重 | 当前得分 | 评级 | 核心失分点摘要 |
|---|---:|---:|:---:|---|
| **1. 信息表征、规则编码与战争迷雾隔离** | 15% | **7.6 / 10** | B+ | 偷读敌方隐藏区 `IsOriginFromDeck`、`zoneCode==10` 三重碰撞、`FuseCards` 覆写动作特征 `8..16`、多选置换不变性破坏、关键机制特征缺失 |
| **2. 神经网络架构与跨语言推理对齐** | 15% | **7.8 / 10** | B+ | `IsValidCurrentRnet` 拒绝 `RNETv213/214`、CUDA TCP 异步 I/O 无真实超时、`OmegaOutput.Policy` 双端契约不一致、`train_omega.py` 无法训练 256/6 扩展档 |
| **3. 非完全信息搜索与信念推断** | 15% | **7.2 / 10** | B | `OmegaHistoryPilot` 置换表视角混叠、`OmegaParticleFilter` 重采样膨胀重复粒子、Halving 预算饿死+双重随机化、10-PP 桥接漏判平局、斩杀哈希碰撞 |
| **4. 强化学习算法、优化器与训练动力学** | 15% | **7.7 / 10** | B+ | 纯 MC Critic 高方差且缺续局池 IS 校正、多选重复前向主干与未归一化 KL/熵、`train_omega.py` Muon 缺 FP16 门控与学习率调度、信念损失跨阶段割裂 |
| **5. 联赛博弈、防遗忘与探索多样性** | 10% | **6.2 / 10** | C+ | `run_v2_ppo_sprint.py` 启动即 `NameError`、PFSP 立即驱逐新对手、无自动化 Exploiter/PSRO 闭环、Elo 只写不读且锚点失真、Stage 5 无晋升回滚 |
| **6. 评估严谨性、校准与防泄露体系** | 10% | **7.4 / 10** | B | 56 块 Hoeffding 半径 `±18.15%` 致门禁失效、契约测试未覆盖真实 SIMD/RNET/Mulligan/PendingChoice、暴露审计不支持 OTRAJ007/PPO、校准数据分布偏移 |
| **7. 元环境生态演化与构筑-对弈闭环** | 10% | **6.6 / 10** | C+ | `DeckSetEncoder` 静默丢弃 7 维核心特征、构筑演化与 RL 训练完全开环、CMA-MAE 按 UCB 驱逐档案库、均衡求解忽略收敛标志 |
| **8. 系统工程、吞吐性能与可运维性** | 10% | **7.1 / 10** | B | 多处硬编码路径/GUID、Sprint 无断点续跑、单局截断炸毁并发批、静态全局可变状态、蒸馏全教师常驻显存 |
| **加权总分** | **100%** | **72.8 / 100** | **B+** | **修复 P0 阻断缺陷即可升至 ~84 分；补齐闭环与算法深度可冲击 95–100 分** |

---

## 二、分维度深度审阅与满分演进方案

---

### 维度 1：信息表征、规则编码与战争迷雾隔离（7.6 / 10）

#### 1.1 亮点
- `SymbolicAstEncoder`（`omega_core.py:68-226`）结合 Tree-Aware 父子/兄弟边偏置、相对深度偏置与 `OrderedRuleEncoder`，离线烘焙为 `RNETv214` 卡表，实现推理期零延迟的规则级泛化。
- 引入 8 槽公开动作历史（`zone=11/12`）与 `symlog` 资源缩放，对暗牌槽位提供 16 维公开读牌特征（`SLOT_FEAT_START=24..39`）。

#### 1.2 缺陷清单（源码实证）
1. **[P0 · 战争迷雾违约] `EncodeCommonTokens` 直接读取隐藏区 `IsOriginFromDeck`**：
   - `OmegaEncoder.cs:1316-1319, 1326`：`hasDeckOriginInfo` 扫描 `foe.Deck.Any(x => x.IsOriginFromDeck)` 与 `foe.Hand.Any(x => x.IsOriginFromDeck)`，第 1326 行直接读取活体 `foe.Hand[i].IsOriginFromDeck`。在替换牌库或特殊生成局势下会直接泄露隐藏区信息。
2. **[P1 · 语义冲突] `zoneCode == 10f` 三重碰撞**：
   - `OmegaEncoder.cs:716`（`[CHOICE_CAND]`）、`815`（`SelectTarget` 动态检索目标）与 `1253`（`own.ExArea`）全部写入 `feats[o + 0] = 10f`，主干无法区分己方 ExArea 卡牌与结算期虚拟抉择候选。
3. **[P1 · 特征破坏] `FuseCards` 覆盖动作后果特征 `8..16`**：
   - `OmegaEncoder.cs:475-485` 将融合素材的手牌槽位 bitmask 写入 `fullFeats[af + 8 + slot]`，直接覆写 `remPp`、`morePlayable`、`baseEndTurnThreat`、`statDelta` 等通用战术后果特征；且 `fullDst[a]` 仅指向 `Materials[0]`（L298），丢失多素材组合语义。
4. **[P1 · 置换不变性破坏与槽位溢出] `EncodePendingChoice`**：
   - `OmegaEncoder.cs:781, 808` 仍把动作枚举下标 `(a + 1f) / MaxActions` 写入 `af + 7` 与 `af + 19`，破坏了 `ActionSetAttention` 的动作集置换不变性。
   - `OmegaEncoder.cs:1306-1307` 在 `EncodePendingChoice` 分配动态候选 token 之前先写入 8 槽历史 token；当手牌/场面/纹章/ExArea 较满时，低优先级历史 token 会挤占 64 槽预算，导致高优先级抉择候选溢出并退化为 `tok = 0`。
   - `OmegaEncoder.cs:690` 计算 `ownWardLife` 时漏掉 `!has(e, "ambush") && !has(e, "intimidate")`（主阶段 L235 有该判断），高估潜伏/威压守护随从的护脸能力。
5. **[P2 · 关键博弈状态缺失与截断]**：
   - 缺失敌方 `IsSuperEvolveUnlocked(1 - viewer)`、敌方后手 `canUseExtraPp` 状态、未公开 `foe.ExArea` 张数（L1259 直接跳过）。
   - `WriteVisibleEntityToken`（L1427-1482）缺失 `cannot_be_targeted`（魔免）、`immune_destroy`（破坏免疫）、`immune_effect_damage`（效果伤免疫）、`damage_cap`（减伤膜阈值）、剩余可攻击次数（仅记录已攻次数 `AttacksThisTurn`）与护符 `Engage` 就绪状态。
   - 己方手牌 `spellboost` 硬截断在 `Math.Min(15, ...)`（L1447），无法区分 15 增幅与 18 增幅的高费终端（如次元超越）；而敌方暗手已改用 `Symlog`（L1213）。
   - `AnalyzeModeBranch`（L976-1089）对非常量数值默认写死 `3`，且未处理 `Draw`/`Bounce`/`Transform`/`GrantKeyword`/`GainCrest`/`Evolve` 节点。
   - `OrderedRules`（L156）若文本以 `\n` 开头会触发 `LastIndexOf(" (", -1)` 越界异常。

#### 1.3 达到满分的具体方案
1. **彻底消除战争迷雾隐患**：
   - 删除对 `foe.Deck` / `foe.Hand` 的任何 `IsOriginFromDeck` 扫描。`hasDeckOriginInfo` 改为游戏模式/规则常量或仅由 `PublicHandTracker` 与公开区（场面/墓地/除外/已公开 ExArea）推断；暗手槽位来源全部由 `PublicHandTracker` 公开事件流维护。
2. **实体契约升级（64 槽 × 44 维，无碰撞分区）**：
   - 将 `zoneCode` 明确拆分为正交枚举：`10 = own.ExArea`、`11 = own.History`、`12 = foe.History`、`13 = [CHOICE_CAND]`、`14 = [RETRIEVED_TARGET]`（并在 `feat_proj` 改为 `zone_emb` 嵌入而非连续标量，消除整数编码线性假设）。
   - 调整 Token 分配优先级：**核心状态 → 己方手牌/场面/纹章 → 敌方场面/暗手/纹章 → PendingChoice 动态候选（预留至少 12 槽） → 双方 ExArea → 公开历史事件（按剩余预算截断，优先保留最近回合）**。
   - 扩展 4 维实体特征（40→44）：补齐 `cannot_be_targeted`、`immune_destroy`、`immune_effect_damage`、`damage_cap_norm`、剩余攻击次数；Token 0 补齐敌方超进化解锁、敌方 Extra PP 可用位、敌方暗 ExArea 张数；己方手牌 `spellboost` 统一改为 `Symlog(sb)`。
3. **融合动作与多选编码重构**：
   - 移除 `FuseCards` 对 `af + 8..16` 的覆写；改为引入「多素材聚合向量」：在 C# 端预留 `act_aux_tokens[A, 3]`（或把融合拆为与 `PendingChoice` 统一的前缀条件化序列选择：先选融合本体，再逐张选素材 + 停止），彻底统一所有多目标动作接口。
   - 删除 `EncodePendingChoice` 中的 `af + 7` / `af + 19` 枚举下标，修复 `ownWardLife` 过滤条件。
4. **AST 语义编码升级（规则结构无损化）**：
   - 在 `SymbolicAstEncoder` 中将静态 6 维元数据 + Tree-Aware AST 升级为**全节点类型词表 + 显式数字/变量槽位编码 + 关键字/触发器多标签辅助预测任务**（预训练阶段用 AST 预测卡牌的费用/身材/关键词/效果类别），并把 `AnalyzeModeBranch` 的缺失节点类型补齐或直接交由神经网络对分支子 AST 进行编码（消除手工启发式打分偏差）。

---

### 维度 2：神经网络架构与跨语言推理对齐（7.8 / 10）

#### 2.1 亮点
- `ReshadowOmegaModel` V3（`RNETv214`）设计紧凑现代：AdaLN（推理期每层合并 `EffGamma` 零逐 Token 开销）、QK-Norm、SwiGLU、`DeckAttentionPool`、二阶双线性 `src * dst` 与解耦动态 K `ActionSetAttention`。
- `NativeSimdInferencer` 实现了 4-row 寄存器分块 GEMM、稀疏 `bel_obs` 转置列累加与尾填充跳过，工程水准很高。

#### 2.2 缺陷清单（源码实证）
1. **[P0 · 阻断级] `ManagedCudaInferencer.IsValidCurrentRnet` 拒绝 `RNETv213`/`RNETv214`**：
   - `OmegaInference.cs:1739`：`if (magic != "RNETv211" && magic != "RNETv212") return false;`。导致所有最新 `RNETv214` 文件（含自建缓存 `adapted_*.rnet`）被判非法，每次启动反复重跑 Python `adapt`，纯 `.rnet` 部署直接抛 `InvalidOperationException`。
2. **[P0 · 死锁/挂起风险] `CudaTcpBatchClient` 异步 I/O 无有效超时**：
   - `OmegaInference.cs:1209-1210, 1291-1293`：`TcpClient.SendTimeout/ReceiveTimeout` 对 `WriteAsync/ReadExactlyAsync` 无效，且仅传入长期不取消的 `_cts.Token`。Python 守护进程一旦 OOM 卡死，C# 推理线程将永久挂起。
3. **[P1 · 跨后端契约撕裂] `OmegaOutput.Policy` 返回值不一致**：
   - `OmegaInference.cs:1344-1352`（CUDA）在 `Policy` 模式下返回 `WinScore = NaN` 和空信念数组；`724-726, 849`（SIMD）却照常计算并返回完整 WDL 与信念数组。同时 SIMD 在 `Value` 模式下（L435/459/461）仍分配信念数组后又丢弃。
4. **[P1 · 缓冲区越界风险] `CudaTcpBatchClient.PackBatchRequest` 未校验 `ActionCount <= 64`**：
   - `OmegaInference.cs:1303-1331` 直接按 `o.ActionKinds.Length` 拷贝进固定 64 动作槽位的 `reqBuf`，若宽动作直连 CUDA 客户端会内存越界。
5. **[P1 · 扩容能力名存实亡] `train_omega.py` 硬编码模型规格**：
   - `train_omega.py:193` 写死 `ReshadowOmegaModel(ast_bank)`（默认 `d=192, L=4`），未调用 `infer_model_config_from_checkpoint` 也无 `--d-model/--n-layers/--n-heads` CLI 参数，无法通过课程管线训练或续训 `d=256, L=6` 扩展档。
6. **[P2 · 并发与性能细节]**：
   - `ManagedCudaInferencer._cudaClient`（L1406）缺 `volatile`；`DispatchLoopAsync`（L1233）在异步任务内 `Thread.SpinWait(32)` 持续空转；`Evaluate/EvaluateBatch`（L1165, 1204）sync-over-async；单次网络错误永久熔断 `_cudaStartFailed = true`（L1499）；`PickFreePort`（L1814）存在 TOCTOU 端口竞争。
   - `NativeSimdInferencer.Evaluate:559` 在 `NumCards` 内层循环反复算 `MathF.Sqrt(d)`；`EvaluateBatch`（L360）纯串行未利用多线程并发；`OmegaActionAudit` 使用进程全局静态状态且 `CanonicalActionKey` 忽略出牌变体/模式导致键碰撞。

#### 2.3 达到满分的具体方案
1. **统一 `RNET` 版本注册表与严格头校验**：
   - 在 `OmegaInference.cs` 中抽出单一常量表 `SupportedRnetMagics = { "RNETv211", "RNETv212", "RNETv213", "RNETv214" }`，`NativeSimdInferencer` 与 `IsValidCurrentRnet` 共用同一解析函数 `RnetHeader.TryRead(Stream)`，校验魔数、特征维度、以及精确文件字节长度。
2. **健壮的 CUDA IPC 协议与超时熔断**：
   - 每次 `SendBatchOverStreamAsync` 使用 `CancellationTokenSource.CreateLinkedTokenSource(_cts.Token)` 并设置 `CancelAfter(TimeSpan.FromMilliseconds(15000))`，超时即触发熔断并安全关闭 socket。
   - 实现**半开重连（Circuit Breaker）**而非永久熔断：记录连续失败次数，允许后台重建守护进程最多 3 次，期间无缝降级到 SIMD。
   - 消除 `PickFreePort` TOCTOU：Python daemon 绑定 `port=0` 由 OS 分配空闲端口，通过 `READY port=<actual>` stdout 协议回传给 C#。
   - 在 `PackBatchRequest` 入口硬断言 `o.ActionCount <= MaxActions && o.ActionKinds.Length <= MaxActions`，否则自动路由至 SIMD 或抛出明确契约异常。
   - 用 `Channel<T>` + `PeriodicTimer` 或条件信号替代 `Thread.SpinWait(32)`，避免空转烧满 ThreadPool。
3. **跨后端契约严格一致与动态 K CUDA 支持**：
   - 对 `NativeSimdInferencer` 按 `outputMode` 做真正短路：`Value` 模式不计算策略头与信念槽位返回数组；`Policy` 模式显式返回 `NaN` WDL 与空信念数组（与 CUDA 100% 一致），消除隐式依赖。
   - 在 TCP 协议新增 `OMG5`（变长宽动作协议：主干特征发 1 份 + `K` 个动作结构体紧随其后），让宽动作（`K > 64`）也能走 GPU 批推理而不必全部回退 CPU。
4. **神经网络架构扩容与表达力增强**：
   - 为 `train_omega.py` 补充 `--d-model`、`--n-heads`、`--n-layers` 与自动 `infer_model_config_from_checkpoint`。
   - 为实体交互引入**实体对关系偏置（Entity-Pair Relational Attention Bias）**（如「同阵营」「可攻击目标」「同名卡」「同源衍生」），直接增强主干对场面交换与配合链的归纳偏置。
   - 在 `NativeSimdInferencer` 中将 `invSqrtD` 提到循环外，并为 `EvaluateBatch(batch.Length >= 8)` 提供可配置的 `Parallel.For` 批并发（复用已有 `ThreadLocal<ThreadScratch>`），提升无卡 CPU 推理吞吐 3–6×。

---

### 维度 3：非完全信息搜索与信念推断（7.2 / 10）

#### 3.1 亮点
- `OmegaHistoryPilot.cs` 在敌方树节点使用冻结先验而非基于根世界回报的敌方 PUCT，避免了经典「全知对手策略融合」陷阱。
- `GumbelSearchPilot.cs` 实现了基于 CRN 的成对波次批处理，并在任意 rollout 失效时整波丢弃以保证配对无偏。
- `OpponentRosterBelief.cs` 使用精确超几何对数似然做牌表后验更新。

#### 3.2 缺陷清单（源码实证）
1. **[P0 · 严重搜索错误] `OmegaHistoryPilot` 置换表视角混叠**：
   - `OmegaHistoryPilot.cs:416-425, 843-867`：`transposition` 键为 `(worldSeed, leafHash)`，其中 `leafHash` 由**当前行动方 `leafActive` 视角**编码生成。当我方结束回合进入敌方回合时（`leafActive != viewer`），我方手牌被隐藏；两条我方不同出牌/抽牌/留牌路线只要结束回合时场面相同，就会命中同一缓存键并错误复用前一条路线的 `viewer` 估值！
2. **[P0 · 粒子滤波退化] `OmegaParticleFilter.Resample` 不合并重复粒子**：
   - `OmegaParticleFilter.cs:35-54`：重采样时直接生成 `capacity`（如 64）个等权粒子而不去重。当只有 5 个不同世界且有效粒子数下降时，会把 5 个世界膨胀成 64 份重复拷贝，导致下游 `transition` 与 `primeLikelihood` 做 12× 冗余计算，且 `EffectiveSize` 虚高为 `capacity` 掩盖粒子贫化。
3. **[P1 · Gumbel 算法实现偏差] `OmegaHistoryPilot` Halving 预算饿死 + 双重随机化**：
   - `OmegaHistoryPilot.cs:299-315`：`maxM = Math.Clamp(_simulationBudget, 2, 8)`，当 `budget == 8` 且合法动作 `>= 8` 时，第 0 轮 `visitsPerCand = 1` 直接耗尽全部 8 次模拟，后续轮次永不执行（未像 `GumbelSearchPilot:838` 那样限制 `m <= budget / 2`）。
   - `OmegaHistoryPilot.cs:543, 554-555`：根节点已加 `Gumbel(0,1)` 噪声做 Sequential Halving，最终选动作又对 `completedLogits / T` 做了一次 Softmax 采样，造成双重随机化；且淘汰阶段未访问动作回退到 `rootEval.WinScore` 而非 `v_mix`（L533）。
4. **[P1 · 平局丢波与死锁风险] `GumbelSearchPilot`**：
   - `GumbelSearchPilot.cs:1435-1452`：10-PP 桥接循环漏判 `Winner() == -2`（平局），导致返回无效结果并丢弃整波 CRN 模拟（且不退还 `remainingBudget`）。
   - `GumbelSearchPilot.cs:2521-2597`：`StageRosterActionEvidenceAsync` 使用未裁剪的 `GetLegalActions()` 而非 `SmartLegalActions`，导致动作似然分母偏移；内部通过 `.GetAwaiter().GetResult()` 同步阻塞异步推理，存在线程池死锁风险；增量更新未传入 `revealedSlots` 导致抽牌+立即打出时粒子意外塌缩。
5. **[P1 · 换牌/多选/斩杀搜索边界缺陷] `GumbelSearchPilot`**：
   - `MulliganAsync`（L447-480）手工构造 Turn 1 状态时跳过了 T1 回合开始抽牌及后手额外抽牌/Extra PP 规则；且搜索完成后仍以 `LabelSource.PolicyPrior` 写入轨迹（L557）。
   - Rollout 策略非平稳（L1272-1299）：World 0 用纯贪心、World 1..N 加 `±0.275` 均匀噪声，破坏跨世界 i.i.d. 假设。
   - 多选分支 `isMultiPick = MinSelect > 1`（L1113）忽略了 `MinSelect <= 1 && MaxSelect > 1`（如选 0..2 个目标）的组合；`ComboEvaluated` 丢弃了先验 logits（L1029）。
   - 斩杀搜索 `ComputeTurnStateHash`（L2232-2263）只哈希布尔 `AttackedThisTurn` 而非整型 `AttacksThisTurn`（破坏二连击/疾驰多攻），且遗漏 `ExArea`/`CrestArea`/`Deck.Count`/`Cemetery.Count`/手牌计数，导致不同斩杀状态哈希碰撞被误剪枝。

#### 3.3 达到满分的具体方案
1. **修复置换表键与粒子滤波数学正确性**：
   - `OmegaHistoryPilot` 置换表键改为 `(worldSeed, leafActive, viewerHash, oppHash)`（或直接基于 `KernelV3` 双方完整规范态哈希，因为已固定 `worldSeed` 决定化世界，同一决定化世界内物理状态相等才可共享叶估值）。
   - `OmegaParticleFilter.Resample` 改为**仅当 `_worlds.Count > capacity` 时才触发系统重采样，并立即按 `WorldKey` 聚合权重**；`EffectiveSize` 始终基于去重后的权重分布计算；引入最小多样性保底（如保留权重前 `K` 个不同构筑原型 + 轻量 Dirichlet 扰动防彻底塌缩）。
2. **严格对齐 Danihelka Gumbel MuZero 数学规格**：
   - `OmegaHistoryPilot` 统一采用 `m = Math.Min(legalCount, Math.Max(2, budget / 2))`；淘汰阶段统一使用 `v_mix` 构造 `completedQ`；探索模式最终选动作严格执行 `argmax_{a ∈ surviving}(g_a + sigma(completedQ_a))`，不叠加二次 Softmax 采样。
   - `GumbelSearchPilot` 修复 10-PP 桥接与全循环中的 `Winner() == -2` 平局处理（回传 `0.5f`）；统一 `SmartLegalActions` 动作空间；全链路纯 `async/await` 消除 `.GetAwaiter().GetResult()`；所有世界采用一致的 rollout 策略；`MulliganAsync` 走引擎真实的 `ResolveMulligan` 状态推进并正确标记 `LabelSource.Search`；补齐 `ComputeTurnStateHash` 的完整状态字段。
3. **迈向真正非完全信息博弈最优搜索（冲刺 10/10 核心升级）**：
   - 当前架构本质仍是**后验决定化 + 单边树搜索（Determinized Gumbel-MCTS）**，在存在信息泄露与诈唬博弈（如刻意捏解牌、防特定 AOE）的场景下，仍受限于「非局部性（Non-locality）」与固定对手策略假设。
   - **升级路径**：
     1. **敌方响应模型升级**：在树搜索敌方回合，用「当前网络策略 + 轻量 1-ply 战术反制校验（检查敌方明牌斩杀与高效交换）」替代纯 0-搜索冻结先验，大幅降低盲目送人头风险；
     2. **公共信念状态值网络（PBS / ReBeL-lite）**：利用已有 `OpponentBeliefNet` 输出的 `deck_posterior` 与 `slot_probs` 作为公共信念摘要，结合反事实遗憾最小化（CFR / Safe Subgame Solving）在关键高杠杆回合（如 6–9 费斩杀/防斩回合）执行有限深度子博弈求解，从根源解决策略融合与可利用度问题。

---

### 维度 4：强化学习算法、优化器与训练动力学（7.7 / 10）

#### 4.1 亮点
- `OTRAJ007` 对主阶段、换牌联合决策、结算期前缀条件化多选、以及 `K > 64` 跨页动作实现了严格的逐位概率重放与阻塞式 `verify_ppo_ratio_unity` 门禁（实测误差 `5.48e-6`），这在多阶段卡牌 RL 中极为罕见。
- 引入特权 Critic GAE、按回合折扣（Turn-based Discounting）、`HybridMuonAdamW` 与滑窗 EMA KL 冷却刹车，显著改善了训练稳定性。

#### 4.2 缺陷清单（源码实证）
1. **[P1 · 训练吞吐与多选梯度失衡] `train_policy_ppo.py`**：
   - `prefix_policy_logits`（L728-741）对多选/换牌的每一步都**完整重跑一遍 Transformer 主干**（如 3 张换牌重跑 3 次主干），且在 `ppo_train_epoch`（L1025-1064）中以单样本 Python 循环执行，实际只需前向主干 1 次 + 多次调用 `score_actions`。
   - `decision_policy_stats`（L744-754）将 $k$ 个子步骤的 `log_prob`、`entropy`、`kl` 直接**求和**，导致 3 步换牌或 4 步多选的熵/KL 权重是单步主阶段的 3–4 倍，且联合重要性比率 $\prod_{j=1}^k r_j$ 更容易触发 PPO clip 截断。
2. **[P1 · Critic 方差与续局池分布偏移]**：
   - `train_policy_ppo.py:1088-1097`：公开与特权 Critic 均仅用纯 Monte Carlo 终局 WDL 交叉熵监督，未引入 TD($\lambda$) / 混合回报目标；卡牌游戏早期回合（T1–T4）终局噪声极大，限制了 GAE 基线的方差缩减上限。
   - `OmegaCloseStatePool` 以 35% 比例从焦灼中盘续局（按 $[p(1-p)]^3/\sqrt{1+\text{freq}}$ 加权），但 PPO 训练对续局步与新开局步的 WDL/策略损失一视同仁，导致价值头对「中盘焦灼态」过拟合而校准偏移；且 `OmegaOnPolicyTrajectory.cs:445` 仅在 `mainSeat` 回合抓拍快照，复局时 `mainSeat = g % 2` 随机分配席位，导致 50% 续局让主策略接管了原本历史对手打出的残局，且同一 4 局配对块内不共享同一续局快照。
3. **[P1 · `train_omega.py` 优化器与损失缺陷]**：
   - `train_omega.py:302-304`：`--use-muon` 时 `scheduler = None`，无 warmup 与 cosine 退火。
   - `train_omega.py:708-723`：FP16 + Muon 路径缺少 `train_policy_ppo.py:1193` 那样的原子有限性门控，可能出现 Adam 跳过而 Muon 用脏梯度更新的分裂；且未在 `step()` 前清零 `id_residual.grad[zero_shot_mask]`，导致 Adam 动量槽位持续积累留出卡脏动量。
   - `train_omega.py:639`：`loss_bel_slot` 未屏蔽非法职业/衍生卡列，且 `clamp(min=-20.0)` 把被 `-1e9` 屏蔽的留出卡强行抬升回 `-20.0` 参与 softmax 竞争。
   - **信念损失跨阶段割裂**：`train_omega.py:626` 用 `BCEWithLogits(deck_post_logits, target_frac)`，而 `train_policy_ppo.py:1129` 用 `SmoothL1(deck_posterior, true_opp_hid_bag)`，阶段切换时引发信念头分布跳变。
4. **[P1 · R-NaD 锚点语义退化与轨迹口径偏差]**：
   - `train_policy_ppo.py:1402, 1218`：每次 PPO 运行从 `initCheckpoint` 重新初始化 `ModelEma` 并每 minibatch 更新，在短程 sprint（数十个 batch）中 `ema.shadow` 几乎就是当前迭代的微滞后拷贝，而非 R-NaD 要求的「外层周期冻结的慢锚点策略 $\pi_{\text{reg}}$」。
   - `OmegaOnPolicyTrajectory.cs:348-386`：镜像自博弈中两个 `OmegaHistoryPilot` 各自维护 `_loggedDecisionCounter` 从 0 计数，导致同一局内 `(EpisodeId, StepIndex)` 跨席位重复。
   - `wonThisTurn` 辅助标签在 `GumbelSearchPilot.cs:89-90` 与 `OmegaOnPolicyTrajectory.cs:531` 计算口径不一致（前者在对方回合抽牌死/谢幕曲获胜时误标）。
   - `OmegaCloseStatePool.cs:110, 117`：空签名 `""` 入池计数但淘汰时不减计数。

#### 4.3 达到满分的具体方案
1. **解耦主干的前缀条件化批处理（提速 3–5×）**：
   - 将 `ReshadowOmegaModel.forward` 显式拆分为 `encode_state(...) -> (x, wdl_logits, ...)` 与 `score_actions(x, ...)`。对多选/换牌步，先整批调用 `encode_state` 1 次得到 `x`，再仅对 `act_feats[:, :, 8:10]` 构造前缀张量批量调用 `score_actions`。
   - 对结构化多步决策（$k > 1$）：改为**子步级 PPO（Per-Subdecision PPO）**——对每个子步 $j=1..k$ 独立计算比率 $r_j = \exp(\log\pi_\theta(a_j|s, a_{<j}) - \log\pi_{\text{old}}(a_j|s, a_{<j}))$ 并做 clip，再按 $1/k$ 平均聚合（同时 entropy 与 KL 也按 $1/k$ 归一化），彻底消除多步连乘导致的梯度爆炸与过早 clip。
2. **低方差混合 Critic（MC + 冻结特权 TD($\lambda$)）与续局池去偏**：
   - 将 Critic 目标升级为**混合软标签 WDL**：$y_{\text{mix}} = (1 - \alpha) \cdot y_{\text{terminal}} + \alpha \cdot \text{WDL}_{\text{TD}(\lambda)}$（$\alpha \in [0.2, 0.4]$，随回合临近终局线性衰减至 0），在保持终局无偏性的同时大幅降低 T1–T5 价值方差。
   - 为 `OTRAJ007` 显式增加 `is_resumed_state` 位与采样权重字段：对续局步仅用于策略梯度（或按逆倾向权重修正 WDL 损失），避免污染全局开局-中盘价值校准；续局池改为**成对镜像续局**（同一快照由双方互换席位各打 1 局，直接构成极低方差配对优势基线！）。
3. **真正的双层 R-NaD + 统一训练器契约**：
   - 将 PPO 的 `magnet_kl` 拆为两个显式项：**内层 Trust-Region KL**（对当轮冻结的 `behavior_model`）+ **外层 R-NaD 锚点 KL**（对每 $N$ 轮才更新一次的 `rnad_anchor_pt`），并在迭代间持久化 `rnad_anchor_pt` 与优化器/EMA 状态。
   - 统一 `train_omega.py` 与 `train_policy_ppo.py` 的共享损失模块（新建 `omega_losses.py`）：统一使用 `BCEWithLogits(deck_post_logits, target_frac)` + `count_loss` + 严格掩码的 `slot_loss`；为 `train_omega.py` 补齐 Muon 的 cosine 调度、FP16 原子有限性门控与 `zero_shot_mask` 梯度前清零；修复 `StepIndex` 全局单调性与 `wonThisTurn` 口径。

---

### 维度 5：联赛博弈、防遗忘与探索多样性（6.2 / 10）

#### 5.1 亮点
- 引入了 `PfspLeague`（`(1 - wr)^p` 优先难缠对手采样）与 `distill_snapshot_pool.py`（跨代多快照集成蒸馏），具备对抗 7 职业非传递循环的正确意识。

#### 5.2 缺陷清单（源码实证）
1. **[P0 · 致命崩溃] `run_v2_ppo_sprint.py` 未定义变量 `NameError`**：
   - `run_v2_ppo_sprint.py:108` 定义 `held_out_card_ids`，但 **L126、L217、L288** 全部传了未定义的 `held_out_ids`，脚本在 Step 0 即崩溃。
2. **[P0 · 逻辑反转] `PfspLeague._prune_historical` 立即驱逐新注册对手**：
   - `pfsp_league.py:56-63` 按 `(op.win_rate, -op.added_step)` 降序淘汰前缀；而新注册对手 `games=0` 默认 `win_rate=0.5`（L30-32）。一旦现有池内对手平均胜率 `< 0.5`（正是需要重点训练的强对手池），每个新注册对手都会排在 `hist[0]` 并**在打 0 局前被当场驱逐**！
3. **[P1 · 缺乏自动化 Exploiter 与博弈论均衡]**：
   - 仅有 1-vs-N 胜率追踪，无两两对阵胜率矩阵（Payoff Matrix），无自动训练的 Main Exploiter / League Exploiter（`--league-specialist` 全靠人工传入），无法量化或系统性压低策略的 **Exploitability（可利用度）**。
   - `pfsp_league.py:126` 给 `"latest"`/`"ema"` 加 `1.5×` 权重属于死代码（Sprint 从未注册这两个角色）。
   - `pfsp_league.py:87-89` 的 `elo` 永远把学习者锚定在 `1500.0`，导致老对手 Elo 持续通缩、新老不可比，且该字段全库从未被读取。
   - `pfsp_league.py:104, 119-123`：`strata` 字典无限增长永不清理，且采样时取 `next(reversed(op.strata.values()))`（可能拿到过时学习者数据）并对不同局数的职业格做等权平均。
4. **[P1 · 晋升陷阱与课程退化]**：
   - `run_v2_ppo_sprint.py:219, 235`：`--promotion-blocks 0` 会让 `promotion["status"] == "missing-evidence"`，导致模型永不晋升，所有迭代都在反复重训 `iter0_cal`。
   - `OmegaTrainingPipeline.cs:823, 833, 882-885`：Stage 5 课程仅打 `55% self + 25% 上一代 + 20% 教师`，不回访更早世代，且无头对头晋升门禁，存在策略退化静默覆盖风险。
   - `distill_snapshot_pool.py` 缺少 `--seed`（不可复现），且保存 `ema.shadow.state_dict()`（L348）前未清零 `id_residual[zero_shot_mask]`。

#### 5.3 达到满分的具体方案
1. **立即修复 P0 缺陷**：
   - 修复 `run_v2_ppo_sprint.py` 全部 3 处 `held_out_ids -> held_out_card_ids`；支持 `--promotion-blocks 0` 显式视为 `unconditional` 晋升。
   - 修复 `PfspLeague._prune_historical`：引入**保护期（Grace Period，如 `games < min_eval_games` 不得淘汰）**与**多样性保留（至少保留每个职业/策略簇的最强代表与最近 $K$ 个世代）**，仅在超过保护期的低威胁冗余对手中按 `(win_rate, -diversity_score)` 淘汰。
2. **升级为三角色 PSRO / AlphaStar 风格联赛**：
   - 维护**完整 $M \times M$ 联赛对阵矩阵**与**Bradley-Terry / Nash-Equilibrium 混合权重**：
     - **Main Agent**：对主池与 Exploiter 池按 `0.35 self-play + 0.50 PFSP(main_hist) + 0.15 PFSP(exploiters)` 采样；
     - **Main Exploiter（周期重置）**：每 $N$ 轮从初始检查点重启，专打当前 Main Agent（寻找特定职业/构筑盲区），胜率超过阈值（如 60%）即冻结入库；
     - **League Exploiter**：对整个历史池的 Nash 混合分布寻找最优响应，确保生态整体覆盖度。
   - 使用 **TrueSkill / Bradley-Terry MLE** 联合求解全局锚定评分（将 `LegacyGreedy` 或 `BeamTeacher` 锚定为 1000 分基准），替代失真的局部 Elo。
   - 将 PFSP 联赛与晋升回滚机制同步接入 `OmegaTrainingPipeline.cs` 的 Stage 5 课程循环，消除离线课程与在线 PPO 的联赛割裂。
3. **蒸馏模块工程化**：
   - 为 `distill_snapshot_pool.py` 加入 `--seed`、强制清零 `ema.shadow` 留出卡 `id_residual`、启用 AMP/GradScaler，并支持**离线教师 Logits 缓存（两阶段蒸馏）**，将显存占用从 $O(K)$ 降至 $O(1)$。

---

### 维度 6：评估严谨性、校准与防泄露体系（7.4 / 10）

#### 6.1 亮点
- 4 局换席换牌配对块 + 28 职业对阵格分层协议 + 原始块 `Recomputes` 防篡改校验，统计实验设计意识远超普通 RL 项目。
- `audit_training_exposure.py` 的加密哈希链与运行时随机发现留出卡自动剔除机制非常扎实。

#### 6.2 缺陷清单（源码实证）
1. **[P0 · 统计学效能崩塌] 默认 56 块下 Hoeffding 半径高达 `±18.15%`**：
   - `OmegaEvaluationProtocol.cs:92-97` 使用极度保守的 Hoeffding 界 $\sqrt{\ln(40) \cdot \sum w_i^2 / 2}$。在 28 格 × 2 块 = 56 块（默认 `evaluationBlocks=56`, `promotion_blocks=56`）下，`radius = 0.1815`。
   - 直接后果：`Teacher` 门禁（`low95 > 0.53`）需实测胜率 `> 71.2%` 才能过；`FinalPolicy`（`low95 >= 0.75`）需实测 `>= 93.2%`；`Mask`（`low95 >= 0.47`）在 48 块下即使真实胜率 50% 也必然报 `insufficient-precision`；PPO Sprint 单轮 +2~4% 提升永远过不了晋升门槛，导致快照池只剩 `[iter0_pt]` 退化为自我蒸馏！
2. **[P0 · 契约测试盲区导致 P0 Bug 漏网] `OmegaContractChecks.cs`**：
   - 全套 C# 契约测试从未实例化运行真实 `NativeSimdInferencer`、从未调用 `IsValidCurrentRnet`、从未做 C# SIMD vs PyTorch 实时数值对齐校验（这直接导致 `RNETv214` 拒绝 Bug 无人发现）。
   - 战争迷雾测试仅覆盖 T1 `EncodeMainPhase` 改敌方暗手/牌库，**完全未测** `EncodeMulligan`、`EncodePendingChoice`、敌方暗 `ExArea`、`IsOriginFromDeck` 变异。
   - 无 `EncodeMulligan` / `EncodePendingChoice` 张量级单测；无动作集置换不变性测试；`CheckBatchBroker` 未测 `OmegaOutput.Policy`、多流水线、`ActionCount > 64` 拦截或网络超时；宽动作测试仅重复 `actions[0]` 129 次进假推理器，未触达真实 `ActionSetAttention`。
3. **[P1 · 暴露审计与校准链路断层]**：
   - `audit_training_exposure.py:63, 166-168` 硬编码 `OTRAJ003` 与 Stage 4/5 阶段名，无法审计 V2.1 PPO（`OTRAJ007`）与蒸馏产物；L178 用磁盘实时 `omega_core.py` 哈希校验历史报告，代码一改历史证据全失效。
   - `calibrate_wdl_temperature.py:13, 167-168, 206-216`：缺少 `Optional` 导入；`val_data[:max_samples]` 前缀截断偏向最早分片；CLI 缺少 `--partition` / `--held-out-card-ids`；Sprint 反复用离线 Stage 5 Gumbel 轨迹校准在线 PPO 模型（分布严重偏移）。
   - 缺少真正「在含物理留出卡的留出牌组上，对比外部基线或无规则消融」的自动化零样本棋力门禁（当前 Gate 5C 仅测已见卡的 ID 残差消融）。

#### 6.3 达到满分的具体方案
1. **升级统计推断引擎（高功效 + 严格覆盖率）**：
   - 保留 Hoeffding 作为最坏情况参考项，主门禁判定升级为**分层成对经验伯恩斯坦界（Stratified Empirical Bernstein）或分层块 Bootstrap BCa 95% CI**（利用配对块均值方差远小于 `[0, 1]` 极值方差的特性，同等 56 块下半宽可从 `±18.2%` 收窄至 `±4.5%~6.5%`）。
   - 为 PPO 晋升评估引入 **SPRT（序贯概率比检验，如 Elo0=0 vs Elo1=+15, α=0.05, β=0.05）**，按 28 格整轮（每轮 28 块 = 112 局）动态早停：强提升 1 轮速通，弱提升自动加赛至上限，彻底解决固定小样本假阴性与大样本算力浪费。
2. **补全端到端真实契约测试套件（Zero-Mock Parity Gate）**：
   - 在 `OmegaContractChecks.cs` 新增 6 项硬核测试：
     1. 导出真实微型 `RNETv214` 权重，验证 `IsValidCurrentRnet`、`NativeSimdInferencer`（含 `K=129` 宽动作）与 PyTorch 前向逐位误差 `< 1e-4`；
     2. 覆盖全阶段（MainPhase / Mulligan / PendingChoice）与隐藏 `ExArea` / `IsOriginFromDeck` 的战争迷雾变异测试；
     3. 动作列表随机打乱后的**动作特征与策略 logits 置换等变性测试**；
     4. `OmegaOutput.Policy / Value / Full` 在 SIMD 与 CUDA 守护进程下的输出契约一致性测试；
     5. 模拟 TCP 守护进程无响应卡死时的**超时熔断与无缝降级 SIMD**测试；
     6. 真实 Panel C 零样本留出卡规则消融（完整 AST vs 仅属性 vs 规则置换）自动化门禁。
3. **统一审计与在线滚动校准**：
   - 升级 `audit_training_exposure.py` 支持 `OTRAJ003`–`OTRAJ007` 与蒸馏 `.lineage.json` 全链路校验，并将 `omega_core.py` 哈希比对改为「记录快照哈希 + 允许可选 `--verify-live-code`」。
   - `calibrate_wdl_temperature.py` 改用等步长分层抽样替代 `[:max_samples]`，补齐 CLI 参数；Sprint 中使用**上一轮留出的 on-policy 验证局**（`validationFraction` 预留分片）进行实时温度校准，消除离线/在线分布偏移。

---

### 维度 7：元环境生态演化与构筑-对弈闭环（6.6 / 10）

#### 7.1 亮点
- `AntisymmetricMatchupSurrogate` 从网络结构上严格保证 $\hat{w}(A,B) + \hat{w}(B,A) = 1$ 与 $\hat{w}(A,A) = 0.5$，配合牌组不交切分与成对聚类 Bootstrap，建模优雅。
- `MetaEcologySolver` 结合 72/28 忠诚/流动双层均衡与 HodgeRank 分解，能定量刻画 7 职业环境的传递性与剪刀石头布循环度。

#### 7.2 缺陷清单（源码实证）
1. **[P0 · 特征静默丢弃] `DeckSetEncoder` 截断 17 维特征至前 10 维**：
   - `surrogate_cmamae.py:102-116` 将静态卡牌特征扩至 17 维，但 `DeckSetEncoder.__init__`（L30，`nn.Linear(10, d_model)`）与 `forward`（L53，`card_feats[:, :10]`）未同步更新，直接静默丢弃了护符类别、费用、攻血、节奏、爆发与 AST 长度 7 维最核心构筑特征！
2. **[P1 · 构筑与对弈完全开环]**：
   - `OmegaEcologyLab` 仅在冻结 `.rnet` 上演化构筑并输出报告，新发现的强力构筑与环境变迁从未自动回流至 `rosters.json` 与 RL 训练循环，导致「策略只会打老牌表，构筑演化基于过时策略」。
3. **[P1 · CMA-MAE 与不确定性校准缺陷]**：
   - `surrogate_cmamae.py:467-477, 527`：档案库格子用 `ucb_w = mu + 0.85 * std` 做替换准入，导致高方差 OOD 烂牌组可以凭不确定性覆写格内真正高胜率的低方差构筑。
   - `surrogate_cmamae.py:163-170, 456`：在单对局残差上校准的 `uncertainty_scale` 被直接套用到 28 精英加权均值的集成标准差上，量纲与方差缩减系数不匹配。
   - `surrogate_cmamae.py:251`：Beta(0.5, 0.5) 平滑误用 `pairs_np` 而非 `2 * pairs_np`（差 2 倍）；`cma_iters=28` 搭配非连续硬阈值秩投影（L123-160）导致步长自适应失真；AST 特征用 `typeId % 64` 词袋哈希丢失结构。
4. **[P1 · 均衡求解静默发散与小样本噪音]**：
   - `MetaEcologySolver.cs:182-205, 212, 232, 239`：所有调用方均丢弃 `SettleCoupledFixedPoint()` 返回的 `Converged` 标志，在尖锐温度 `loyalTemp=0.035` 下可能静默产出未收敛的伪均衡。
   - 早期代仅用 `screenPairs = 3`（6 局/对）构矩阵，生态位替换仅用硬阈值 `+0.01`（L869）无统计显著性检查，易触发「赢家诅咒」。

#### 7.3 达到满分的具体方案
1. **修复代理模型并接入神经网络 AST 表征**：
   - 将 `DeckSetEncoder` 输入维度动态绑定为 `card_feats.shape[-1]`（17 维），并在前向加形状断言；进一步支持直接导入冻结的 `SymbolicAstEncoder` 输出的 `ast_only` 卡牌语义嵌入替代 `typeId % 64` 哈希词袋，让构筑代理天然具备新卡零样本构筑能力。
   - 修复 Beta 平滑系数（`2 * pairs_np`）与组合均值不确定性缩放（按独立对阵方差加权聚合 $\sqrt{\sum_j p_j^2 \sigma_j^2}$）。
   - **分离档案库准入与探索发射器**：档案库格子严格按 `predicted_mean`（或保守下界 LCB）保留精英；UCB 仅用于 CMA-MAE 的发射器排序与待复赛候选筛选，避免 OOD 污染精英库。
   - 引入**离散-连续混合变异算子**（在保留连续 CMA 探索的同时，加入 1–3 张单卡替换/费用曲线微调的离散局部搜索），解决硬秩投影与 CSA 冲突。
2. **构建「构筑-对弈」双闭环协同演化（Co-Evolution Loop）**：
   - 每完成 $K$ 轮 RL（PPO/Gumbel）迭代 → 触发一轮增量 `OmegaEcologyLab` 演化 → 将统计显著胜出（Empirical Bernstein 下界 $> 0$）的新生态位构筑按比例（如 30% 新构筑 + 70% 历史基线构筑，同时严格过滤留出卡）注入下一轮训练 `rosters.json`；同步在 `MetaEcologySolver` 中强制检查 `Converged`（不收敛时自动加大阻尼或改用镜像下降/Fictitious Play 兜底），并用自适应预算分配（UCB/Successive Rejects）替代固定 `screenPairs=3`。

---

### 维度 8：系统工程、吞吐性能与可运维性（7.1 / 10）

#### 8.1 亮点
- `training_columns.py`（内容哈希列式缓存 + 有界双缓冲预取）、`training_state.py`（原子写 + 全 RNG 状态恢复）、`OmegaDuelJournal` / `OmegaTrajectoryShards`（断点恢复与冲突检测）与 `_start_parent_watchdog`（防孤儿 GPU 进程）体现了极强的生产工程意识。

#### 8.2 缺陷清单（源码实证）
1. **[P1 · 运维脆弱性] 多处硬编码路径与单实例冲突**：
   - `run_v2_ppo_sprint.py:58, 316` 硬编码默认目录 `train-d00fc0e1...` 与 `stage5_gen3_base_vocab.json`；无断点续跑状态机，`pfsp-league.json` 直到全部迭代结束才落盘（L256），中途断电前功尽弃；L312-313 存在未关闭文件句柄泄露。
   - `MetaEcologySolver.cs:1735-1742` 硬编码固定发布 GUID `20260418-0001-...-000000000209`，多次运行互相覆盖；`OmegaTrainingPipeline.cs:113` 使用 `static _gates` 列表，并发调用相互污染。
2. **[P1 · 容错不足] 单局失败拖垮整批并发与词表漂移**：
   - `OmegaTrainingPipeline.cs:2069`：`CollectGumbelSelfPlayStreaming` 遇到单局截断直接抛 `InvalidDataException` 中止整批并行任务。
   - `OmegaTrainingPipeline.cs:2113`：`CollectGumbelDistillStandalone` 用新构造的 `new OmegaEncoder(basePool)` 而非检查点冻结词表，存在死 token 错位风险。
3. **[P2 · 训练/蒸馏吞吐瓶颈]**：
   - `distill_snapshot_pool.py:269-278` 同时把全部 $K$ 个教师模型 + 学生 + EMA 载入显存且多页路径缺 AMP/GradScaler。
   - `train_policy_ppo.py` 对 `special` 步逐条执行 Python 循环。

#### 8.3 达到满分的具体方案
1. **统一配置契约与可恢复工作流状态机**：
   - 为 `run_v2_ppo_sprint.py` 消除所有硬编码路径，引入 `sprint-state.json` 原子状态机（每完成 Step 0 / Collect / PPO / Promote / Calibrate / Distill 立即原子落盘 `pfsp-league.json` 与阶段状态，支持 `--resume` 无损续跑）。
   - 将 `OmegaTrainingPipeline._gates` 改为实例字段；`WritePublishedDashboardRun` 支持参数化或基于内容时间戳生成的唯一 `runId`；`CollectGumbelDistillStandalone` 强制从 checkpoint 绑定的 `base_vocab.json` 构造编码器。
2. **故障隔离与吞吐压榨**：
   - 并发采集器采用**单局故障隔离 + 熔断阈值**（单局异常记录错误日志并按确定性重试种子补采，仅当失败率超过 2% 时才中止整批）。
   - 为整个训练管线接入结构化指标输出（JSONL / TensorBoard / Weights & Biases 可选后端），统一监控每轮胜率曲线、Exploitability 代理、KL/Clip/EV、信念 Top-10 Recall、GPU 利用率与每秒决策吞吐。

---

## 三、冲刺全维度满分的分阶段施工路线图

| 阶段 | 优先级 | 核心交付项（对应源码落点） | 预计分数跃升 |
|---|---|---|---:|
| **Phase 1：P0 止血与契约闭环**（1–2 天） | **P0** | 1. 修复 `run_v2_ppo_sprint.py` `held_out_ids` 崩溃与 `PfspLeague._prune_historical` 新手驱逐 Bug<br>2. 修复 `OmegaInference.cs:1739` `IsValidCurrentRnet` 支持 `RNETv213/214` 与 TCP 异步真实超时<br>3. 修复 `surrogate_cmamae.py` `DeckSetEncoder` 17 维特征截断<br>4. 修复 `OmegaEncoder.cs` 偷读敌方隐藏 `IsOriginFromDeck`、`zoneCode==10` 冲突、`FuseCards` 覆写特征<br>5. 修复 `OmegaHistoryPilot.cs` 置换表视角混叠、Halving 饿死+双重随机化、`OmegaParticleFilter` 粒子重复<br>6. 升级 `OmegaEvaluationProtocol` 门禁为 Stratified Empirical Bernstein / SPRT，解决 56 块 Hoeffding `±18%` 死锁 | **72.8 → 84.5** |
| **Phase 2：训练动力学与测试加固**（3–5 天） | **P1** | 1. `train_policy_ppo.py` 主干解耦前缀批处理 + 子步级 PPO/KL/Entropy 归一化 + 混合 TD($\lambda$) Critic + 成对续局池去偏<br>2. 统一 `omega_losses.py`；补齐 `train_omega.py` 扩展档 CLI、Muon 调度与 FP16 原子门控<br>3. 补齐 `OmegaContractChecks.cs` 真实 `RNETv214` SIMD/PyTorch 对齐、全阶段战争迷雾、置换不变性与故障注入测试<br>4. 升级 `audit_training_exposure.py` 覆盖 `OTRAJ007`/PPO/蒸馏，Sprint 改用 on-policy 留出局滚动校准 + 原子断点续跑 | **84.5 → 92.0** |
| **Phase 3：博弈深度与双闭环演化**（1–2 周） | **P2** | 1. 落地三角色 PSRO 联赛（Main + Main Exploiter + League Exploiter）+ $M \times M$ 对阵矩阵与 Bradley-Terry 全局锚定评分<br>2. 打通 `OmegaEcologyLab` ↔ `rosters.json` 构筑-对弈双闭环协同演化；代理接入 AST 嵌入与分离式 UCB 探索<br>3. 实体特征升级至 44 维 + 关系注意力偏置 + `OMG5` 变长宽动作 GPU 推理协议<br>4. 关键回合敌方 1-ply 反制校验 + 公共信念子博弈求解（ReBeL-lite），从根本上降低可利用度 | **92.0 → 98–100** |
