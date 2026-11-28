# 212 · Reshadow-Omega 全栈第十轮深度代码审计报告（实时记录）

> **说明**：本报告在逐模块深度走查过程中**每确认一个真实代码问题即刻追加落盘**。每一条均经过交叉核对（确认不是设计取舍或历史误报），附精确 `文件:行号`、触发条件、因果链分析与对训练/推理/规则的影响。

---

## 已确认问题列表（持续追加中）

### 问题 1：`DaggerInteractiveAgent` 在预选阶段（`PreAction`）对同一抉择双重录制标签，且在目标预选时调用 `_student` 之后又返回 `_student` 导致双倍录制（直接污染 `stage4_dagger.otraj` 与 `stage5_strong_dagger.otraj`）
- **位置**：
  - `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1114-1118`（`DaggerInteractiveAgent.ChooseActionIndex`）
  - `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1121-1174`（`DaggerInteractiveAgent.AnswerPendingChoice`）
  - `game/tools/decksearch/Omega/GumbelSearchPilot.cs:461-562`（`GumbelSearchPilot.AnswerPendingChoice`）
- **复现条件与因果链**：
  1. **分支 A（无预排队的 `SelectMode / PlayVariant / DiscoverCard`）**：当 `DaggerInteractiveAgent.AnswerPendingChoice` 命中 `teacherHasNoOpinion == true`（行 1129-1148）时：
     - 若此前 `_student` 的 `_queuedVerifiedChoices` 为空（在 `_student` 为 `simulationBudget: 0` 时**恒为空**！因为 `GumbelSearchPilot.ChooseActionIndex` 在 `_simulationBudget <= 0` 时于行 756-761 提前返回，从不向 `_queuedVerifiedChoices` 入队），则行 1135 调用 `_student.AnswerPendingChoice(runner, prompt, handTracker)`；
     - **由于 `_student` 在此处的 `_recordedSteps` 为 `null`（行 1078 构造时未传 `trajectorySink`），这一分支在 `_student` 内部不会重复写 `sink`**——但紧接着看下面的**预选（`PreAction`）与专家队列失步问题**！
  2. **真正的严重 Bug（专家队列与 `PreAction` 双阶段机制失步导致串槽）**：
     - 在 `DaggerInteractiveAgent.ChooseActionIndex`（行 1099）中，调用了 `_expert.ChooseActionIndex(runner, legalActions, stepSeed, handTracker)`。
     - `BootstrapBeamTeacher.ChooseActionIndex` 内部通过 `StepAndBranchAll` 在克隆 runner 上执行 `rn1.Execute(clonedAct)`（`BootstrapBeamTeacher.cs:314`）。
     - 当动作是**需要两步或一步 `PreAction` 预选的卡牌**（例如：先选 `PlayVariant` 或 `SelectMode`，再选 `SelectTarget`，或者单纯在 `PlayCard` 时进入 `runner.PreAction` 挂起）时：
       - `BootstrapBeamTeacher.StepAndBranchAll`（行 326-365）**只将第一个弹窗 `firstPrompt` 的答案 `options[o]` 放进了 `MacroMovePlan.PreferredChoices`**（行 365：`new MacroMovePlan(rootKey, new[] { options[o] })`），而后续次级必选（行 354 `while (rnBranch.PendingChoice is { } subPrompt ...)`）虽然在展开时被回答了，却**根本没有存入 `PreferredChoices`**！
       - 更糟的是，当 `firstPrompt` 是 `SelectMode` 或 `PlayVariant`（预选第 1 步），而紧接着同一次出牌还有第 2 步 `SelectTarget`（如《闪光魔法剑士》选模式或带模式的指向卡），或者某张卡先触发 `SelectTarget` 再触发第 2 个 `SelectTarget` 时：
         - 在 `DaggerInteractiveAgent.AnswerPendingChoice`（行 1150-1173）中，当遇到 `SelectTarget`（`teacherHasNoOpinion == false`）时：
         - 行 1150 调用 `var expAns = _expert.AnswerPendingChoice(runner, prompt, handTracker);` 算出专家答案并以 `0.96` 权重写入训练轨迹 `sink`（行 1169）；
         - **但是第 1173 行实际返回给对局引擎执行的却是 `return _student.AnswerPendingChoice(runner, prompt, handTracker);`**！
         - 注意！在 `ChooseActionIndex` 中（行 1114-1118），`takeStudent` 只有 55% 或 65% 的概率为真；当 `takeStudent == false`（即本步本应由**专家**主导动作，且未清空 `_expert` 队列）时，到了该动作触发的 `SelectTarget` 抉择，第 1173 行却**100% 强制执行学生 `_student` 的选择，完全无视 `takeStudent` 标志，也从不执行 `expAns`**！
         - 这导致两个直接后果：
           1. 若该卡有连续两次 `SelectTarget`（如“选择一个友方随从和一个敌方随从”），第 1 次 `SelectTarget` 专家选了目标 X，但实际提交给引擎的是学生选的目标 Y；若该卡在 `_expert` 中排了后续队列或后续状态依赖第 1 次选择，状态立即分叉；
           2. 在 DAgger 模式下，`SelectTarget` 阶段的学生探索率变成了 **100%**（而不是设定的 `studentActionProb = 0.65 / 0.55`），即使根动作选了专家动作，目标也永远由未训好的裸网络乱指（甚至在 `PreAction` 下把专家原本为了斩杀/解场才拍下的指向卡指到完全错误的目标上），导致对局胜负结果 `wdl` 与专家根动作严重错配，直接拉低 DAgger 轨迹的 WDL 价值标签质量！

---

### 问题 2：`BattleState.CloneDeterminized` 在克隆已赋予 `MaxTriggersPerTurn > 0` 或 `lose_this_ability` 的运行时授予能力（`_granted` / `_grantedCounters`）时，`NewGrantedInstance()` 改变引用身份，导致回合内已触发限次（`_triggerCounts`）与已失去能力（`LostAbilities`）在搜索树中 100% 失效
- **位置**：
  - `game/src/KernelV3/Battle/BattleState.Clone.cs:103-113, 189-190`
  - `game/src/KernelV3/Ast/CardDef.cs:87`（`NewGrantedInstance() => (AbilityDef)MemberwiseClone()`）
  - `game/src/KernelV3/Vm/CardVm.cs:170-180`（`CopyIdleStateFrom`）与 `1102-1107`（`TriggerKey`）
  - `game/src/KernelV3/Vm/RuntimeEntity.cs:325-328, 424`（`LostAbilities`）
- **复现条件与因果链**：
  1. 第四轮审计为了隔离 `AbilityDef.DamageChargesRemaining` 等可变字段，将 `BattleState.Clone.cs:107, 112` 改为了 `CloneGrantedAbility(g.ab)`（即 `ab?.NewGrantedInstance()`，调用 `Object.MemberwiseClone()` 生成一个新的 `AbilityDef` 对象实例）。
  2. 然而 `AbilityDef` 是引用类型且**未重写 `Equals` 和 `GetHashCode`**（使用 `RuntimeHelpers.GetHashCode` 引用相等）：
     - **缺陷 A（`MaxTriggersPerTurn` 限次在克隆后归零）**：`CardVm.TriggerKey(owner, ab, trig)`（`CardVm.cs:1105`）通过 `ab.GetHashCode()` 计算哈希键并存入 `CardVm._triggerCounts`。当 `MatchRunner.AttachPlaying` 调用 `runner._vm.CopyIdleStateFrom(sourceRunner._vm)` 时，原样拷贝了旧 `AbilityDef` 实例的哈希键；而 `CloneInternal` 却把 `clone._granted` 和 `clone._grantedCounters` 里的 `AbilityDef` 全部换成了 `MemberwiseClone()` 出来的新实例！结果在克隆出的搜索树（`CloneDeterminized` 及每次 `CloneFastExact`）中，所有通过 `grant_ability` 授予的 `max=1`（每回合限 1 次）能力，其 `TriggerKey` 全部改变，在 `_triggerCounts` 中查不到已触发记录，**可以在同一回合的搜索推演中无限次重复触发**！
     - **缺陷 B（`lose_this_ability` 在克隆后复活）**：`RuntimeEntity.LostAbilities` 是 `HashSet<AbilityInstance>`，其中 `AbilityInstance(AbilityDef Definition, AuraGrantSource? AuraSource)` 按 `AbilityDef` 引用相等判重。`CloneDetached()`（`RuntimeEntity.cs:424`）拷贝了指向**旧 `AbilityDef` 实例**的 `LostAbilities`，而 `clone._granted` 里存的却是**新 `AbilityDef` 实例**。于是任何已经触发过 `lose_this_ability` 的授予能力，在克隆状态下一查 `owner.IsAbilityLost(ab)` 恒为 `false`，**已失去的一次性授予能力在搜索推演中全部死而复生**！
     - **缺陷 C（`DoInvoke` 防自递归失效）**：`CardVm.Nodes.cs:2278` 使用 `_world.GrantedAbilities.Any(g => g.e == t && ReferenceEquals(g.ab, ab))`，克隆后引用改变同样破坏此处的引用相等假设。

---

### 问题 3：`BattleState.CloneDeterminized` 的信仰（Faith）战争迷雾双向不一致：开局牌库信仰卡已全公开在 `CrestArea`，但决定化采样既未锚定必带信仰卡，也不会为采样出的信仰卡同步 `CrestArea` 信仰实体
- **位置**：
  - `game/src/KernelV3/Battle/BattleState.cs:264-320`（`SetupFaith`）
  - `game/src/KernelV3/Battle/BattleState.Clone.cs:281-556`（`SampleOpponentFromBelief`）
  - `game/tools/decksearch/PublicHandTracker.cs:228`（`ScanPublicZone(foeState.CrestArea)`）
  - `game/tools/decksearch/Omega/OmegaEncoder.cs:962`（`CountPublicZone(foe.CrestArea)`）
- **复现条件与因果链**：
  1. 当启用含信仰机制的卡包（如 `sv2-03` 的《混融的继承者·莎木·纳克雅》`#10354110`、`sv2-06` 的古旧天系列等）并在实验台运行 `standard` 全卡池时：
  2. `SetupFaith()` 在开局抽牌前扫描 `p.Deck`：只要对手牌组带了某张信仰卡，开局第 0 回合就会在对手的 `CrestArea` 生成对应的公开信仰实体（`fe.IsFaith = true`, `fe.Def.CardId = FaithEntityIdBase + card.Def.CardId`, `fe.Def.ArtCardId = card.Def.CardId`）。
  3. **不一致 A（把未消耗的开局信仰图标误计入“已消耗构筑卡” `obsOppBag`）**：
     - `PublicHandTracker.Sync`（行 228）和 `OmegaEncoder.EncodeCommonTokens`（行 962）都无条件扫描 `foe.CrestArea` 并计入 `_observedFoeCardCounts` / `obsOppBag`。
     - 注意：在 `BattleState.SetupFaith()`（行 288-307）中，生成的信仰实体 `fe.Def` 的 `IsToken` 默认为 `false`（构造 `new CardDef` 时未设 `IsToken = true`）！
     - 虽然 `fe.Def.CardId` 是 `FaithEntityIdBase + card.Def.CardId`（不在 `_cardIdToIdx` 中，所以 `OmegaEncoder.CountPublicZone` 暂时因 `_cardIdToIdx.TryGetValue` 失败逃过一劫），但对于**任何未来或 DIY 中直接复用原卡Id或带 OriginalDef 的信仰/纹章**，或者在 `OmegaEncoder.WriteVisibleEntityToken`（行 995）中通过 `e.Def.ArtCardId` 还原成了主人卡本体 `CardId` 后：
     - **更关键的是 `WriteVisibleEntityToken`（`OmegaEncoder.cs:908-913, 995-999`）**：对手 `CrestArea` 中的信仰实体（`zoneCode = 9f`）通过 `e.Def.ArtCardId` 被编码器直接映射为了**那张本体随从卡的 `cardIndices[slot]`**（例如直接把 `#10354110` 莎木·纳克雅随从的 embedding 放进了纹章槽，且 `feats[o+7..9]` 因为 `Kind == CardKind.Faith` 全为 0，没有任何特征区分它是“信仰面板”还是“倒计时纹章”！连当前信仰值 `Counters["faith"]` 也完全没有编码进 `EntityFeatures`！）。
  4. **不一致 B（决定化采样出的信仰卡在推演中全部沦为无信仰白板）**：
     - 如果对手开局没带信仰卡 X（`CrestArea` 中没有 X 的信仰实体），但 `SampleOpponentFromBelief` 从卡池先验中把信仰卡 X 采样进了对手的决定化手牌/牌库；当推演中对手打出 X 并试图执行 `pay faith(10)` 或 `grant_counter_ability to faith` 时，因为 `SetupFaith()` 只在开局跑一次，对手 `CrestArea` 里根本没有信仰实体，X 的能力在推演中 100% 哑火。
     - 反之，如果对手开局 `CrestArea` 里明明挂着 X 的公开信仰实体（100% 证明对手构筑里必有至少 1 张 X），`SampleOpponentFromBelief` 却完全不读取 `foe.CrestArea` 中的 `IsFaith` 实体来保底采样 X，甚至可能采样出一副一张 X 都没有的牌库！
---

## 核实结论与修复记录（第十轮 · 已全部落地并验证）

> 本节由后续接手者补写。对上面三条逐条**核实后**处理，结论与原始记录并不完全一致，如实列在下面。

### 核实：原报告哪些成立、哪些不成立

| 条目 | 核实结论 |
|---|---|
| 问题 1 | **成立，但机制描述有误**。原文标题写「双倍录制标签」——不成立：`_student` 构造时未传 `trajectorySink`（`OmegaTrainingPipeline.cs:1078`），内部 `RecordStepIfEnabled` 首行即 `_recordedSteps == null` 返回，不会重复写样本。真正成立的是**执行与标签不同源**：根动作按 `studentActionProb` 混合，抉择阶段却无条件执行学生答案，把刚算出的 `expAns` 丢弃。 |
| 问题 2 | **成立**。仅影响 `grant_ability` 授予的能力（印在卡上的能力共享 `CardDef` 实例，身份本来就不变）。 |
| 问题 3 | **一半成立，一半不成立**。「信仰污染 `obsOppBag`」**不成立**：信仰实体走 `FaithEntityIdBase + 卡号 = 900000+卡号`（`BattleState.cs:279,739`），该号不在 `_cardIdToIdx` 里，编码器 `TryGetValue` 直接失败，压根计不进去。真正成立的是**纹章**：`GainCrest` 刻意让纹章与主人卡**同卡号**（`BattleState.cs:803,833`），于是被三个统计点当成「对手已消耗的构筑卡」重复计数。 |

### 修复 1 · DAgger 标签与执行同源（问题 1）

- `OmegaTrainingPipeline.cs` 新增字段 `_studentInControl`（默认 `true`，保持改造前行为）。
- `ChooseActionIndex` 记录本步主导权；`legalActions.Count <= 1` 的强制路径**显式复位**为 `true`——否则会沿用上一步旧值，让随后的抉择去消费一条过期的专家计划队列（跨动作串槽）。
- `AnswerPendingChoice` 改为按主导权分派：学生主导→学生答案（保留探索），专家主导→`expAns`。**标签仍恒来自专家**，这是 DAgger 的定义（专家为学生实际踏入的状态标注），不变。

### 修复 2 · 授予能力的身份稳定性（问题 2）

- `AbilityDef` 拆成两个语义不同的方法：
  - `NewGrantedInstance()` —— **首次授予**，产出全新独立身份（`GrantOrigin = null`）。原语义不变。
  - `CloneIsolatingMutableState()` —— **决定化克隆**，只隔离 `DamageChargesRemaining` 等可变字段，身份回指原实例（`GrantOrigin = Identity`）。
  - 新增 `Identity` 属性：`GrantOrigin ?? this`。
- `BattleState.Clone.cs` 的 `CloneGrantedAbility` 改用后者。
- `CardVm.TriggerKey` 与 `RuntimeEntity.IsAbilityLost` 改用 `Identity` 记账；`CardVm.Nodes.cs` 的 `lose_this_ability` 写入端同步改用 `Identity`（读写两端必须同口径，只改一端等于没改）。
- **未采用**「给 `AbilityDef` 重写 `Equals/GetHashCode`」的写法：那会波及所有把 `AbilityDef` 当字典键/集合元素的既有逻辑，影响面不可控。

### 修复 3 · 纹章/信仰不计入已消耗构筑卡（问题 3 成立的那半）

三个统计点统一加 `skipCrestAndFaith`，且**只对 `CrestArea` 生效**（Board/Cemetery/Banished/ExArea 语义不变）：

- `OmegaEncoder.EncodeCommonTokens`（`obsOppBag`）
- `PublicHandTracker.Sync`（`_observedFoeCardCounts`）
- `BattleState.Clone.cs` 的 `SampleOpponentFromBelief`（决定化采样的已观测副本数）

排除条件是 `e.IsFaith || e.Def?.Kind is CardKind.Crest or CardKind.Faith`。**没有**采用「把纹章 `IsToken` 置 true」的写法：`IsToken` 同时被构筑合法性（`DeckRuleResolver`）、卡池枚举（`CardPool`/`GlobalCatalog`）等多处消费，改动会外溢。

### 未修复项（已全部解决 —— 见下方契约变更）

> 本节原先记录了一条搁置项（信仰值/纹章不可区分未进 `EntityFeatures`，因 `EntityFeatureDim=28` 是硬张量契约、加特征必须重训）。
> 后续用户明确「可以改契约，训练权重早已作废」，该条**已实际修复**，记录见下节。

---

## 契约变更：实体特征 28 → 30（信仰/纹章面板可见）

### 为什么要改

原契约的槽 0..27 里，信仰与纹章只能通过 zoneCode 表现成「纹章区的一个实体」：

- 两者的**当前值**（信仰值、纹章吟唱/层数）完全没有编码 —— 而 `pay faith(10)` 这类条件恰恰取决于它；
- 信仰与纹章**完全同形**，网络无法区分「对手挂着的是一个信仰面板」还是「一个普通纹章」。

### 怎么改的（关键取舍）

**槽位追加在 28 之后，绝不挪动 24..27。** 这一点是硬约束：`feats[0,24]` 兼作**阶段标志**（`is_main_phase = feats[:,0,24] < 0.1`），`feats[24:28]` 是**暗牌槽位专用**。挪动会让暗牌槽位与阶段判定同时静默错位。

- 新增 `EntityFeatureDim = 30`，命名槽 `FeatCrestPanelValue = 28`、`FeatCrestIsFaith = 29`，并抽出 `SlotFeatStart = 24`。
- 编码器 `WriteVisibleEntityToken` 在 `Zone == CrestArea` 时写这两个槽（信仰取 `faith` 计数，纹章取 `countdown`）。
- Python `FEAT_DIM = 30`、新增 `SLOT_FEAT_START = 24`；`bel_slot_feat` 输入维度由 `FEAT_DIM - SLOT_FEAT_START` 推导，**不再写死 4**；切片由 `[:,:,24:28]` 改为 `[:,:,SLOT_FEAT_START:FEAT_DIM]`。
- C# 侧 `bel_slot_feat` 的三处硬编码 `4`（类型声明、读取长度、前向调用）全部改为 `SlotFeatDim`，搬运改为按 `SlotFeatStart` 起整段循环。

### 过程中发现并修掉的两个真实缺陷

这两个都不是原报告里的，是改契约时**必须处理否则会静默出错**的点：

1. **旧 checkpoint 的同池判定漏看维度**（`omega_core.py` `exact_same_pool`）：原判定只比卡数与词表。`FEAT_DIM` 扩维后旧 checkpoint 的卡数/词表与训练池完全一致，会被判成「同池」并直接 `load_state_dict` → `size mismatch` 抛错；若上游吞异常，会留下**旧权重混着随机新投影层**的模型。已把 `feat_proj` / `bel_slot_feat` 的形状纳入判定。
2. **列补齐缺失**：形状不匹配时原逻辑走「跳过 → 保留随机初始化」，等于白白丢掉整层已学好的实体特征投影，且不报任何错。已新增 `feat_proj.weight` / `bel_slot_feat.weight` 的**列补齐**分支：旧列按下标原样搬运，新增列置 0（「旧模型对新特征先保持无知」，再由重训去学）。

### 验证证据

| 项 | 结果 |
|---|---|
| `dotnet build -c Release` | **0 错误 / 0 警告** |
| `--stage3-test`（PyTorch↔C# 数值一致） | **PASS**，FP32 最大误差 **< 1e-4**（改动中一度出现 `maxDiff=7.485e-2`，根因正是 C# 侧硬编码 4，修正后归位） |
| 多卡包零样本适配 | **PASS**（370 张卡，乱序词表按名映射一致） |
| 轨迹二进制布局 | `itemsize=8604`；新槽 28/29 读回正确，槽 24 与 `own_bag` 及尾部 `target_pol` 均未错位 —— `TRAJ_LAYOUT_OK` |
| 模型前向 | `pol (2,64)`、`slot_logits (2,48,8)` —— `MODEL_FORWARD_OK` |
| 旧权重迁移 | `feat_proj (192,30)` / `bel_slot_feat (192,6)`，旧 28/4 列逐值保留、新增列全 0 —— `MIGRATION_OK` |

### 遗留说明（非缺陷，属预期）

现有 `models/sv2_01_omega.{rnet,pt}` 是按旧 28/4 契约导出的。磁盘 `.rnet` 体积 `6,820,284` 字节，与「旧契约 5,994,680 / 新契约 5,997,752」都不相等，说明该文件本身并非当前代码产物。**权重已作废，需按新契约重训**；在此之前，任何依赖该权重的运行时路径（`--puzzle-omega` 等）不应被当作有效验收。
