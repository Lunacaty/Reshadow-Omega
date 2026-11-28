# 214 · Reshadow-Omega 第十二轮全栈代码审计与修改意见（实时确证落盘）

> **审计说明**：
> 1. 本报告基于第十一轮修改落地后的最新代码库（`RNETv211` / 30 维实体特征契约）进行全栈深度静态审计。
> 2. 遵循要求：**不使用子代理、不训练模型、不修改任何业务代码、忽略已废弃的旧版 28 维模型权重文件**，仅聚焦会导致后续从头训练产出缺陷模型、触发运行时崩溃、破坏战争迷雾或造成评估失真的**真实代码与系统问题**。
> 3. 每确证一个问题即刻写入本文档，附精确 `文件:行号`、完整触发因果链与可直接落地的修改方案，供执行模型逐条修复。

---

## 已确证问题清单

### 问题 #1（P0 · 运行时必崩）：`GumbelSearchPilot` 在结算中途挂起抉择（`PreAction == null && Vm.Pending != null`）时调用 `MatchRunner.AttachPlaying` 必抛 `InvalidOperationException`，导致任何未入队的结算期抉择（含全部 `DiscoverCard`、亡语/回合初末/攻击时选目标或选模式）直接炸毁自对弈与生态演化

#### 精确定位
1. `game/tools/decksearch/Omega/GumbelSearchPilot.cs:599-635`（`AnswerPendingChoice` 单选搜索分支）
2. `game/tools/decksearch/Omega/GumbelSearchPilot.cs:679-705`（`AnswerPendingChoice` 多选搜索分支）
3. `game/tools/decksearch/Omega/GumbelSearchPilot.cs:1155-1178`（`SimulateBeliefRolloutToLeaf` 中 `DiscoverCard` 兜底搜索分支）
4. 守卫定义：`game/src/KernelV3/Battle/MatchRunner.cs:59-68, 456-457` 与 `game/src/KernelV3/Vm/CardVm.cs:170-180`

#### 根因与完整因果链
1. **内核死律不变量**：在 `MatchRunner.cs:456-457` 中，`IsWaitingForInput => _preAction != null || (_vm != null && _vm.Pending != null)`。`MatchRunner.AttachPlaying(clonedState, sourceRunner)` 在第 `61-62` 行强制检查：
   ```csharp
   if (sourceRunner != null && sourceRunner.IsWaitingForInput)
       throw new InvalidOperationException("禁止在存在未决选择（IsWaitingForInput）的挂起态附着克隆运行器。");
   ```
   且即便不传 `sourceRunner`，`CardVm` 在结算中途挂起时其帧栈 `_frames`、待机列 `_triggerQueue` 与绑定了父级 `_state` 闭包的 `_hostContinuations` 也绝无法跨状态复制（新 `MatchRunner` 的 `PendingChoice` 恒为 `null`）。
2. **`AnswerPendingChoice` 误以为只要排除 `PreAction` 就能克隆（`GumbelSearchPilot.cs:599-626, 691`）**：
   - 第八轮审计只排除了 `bool isPreActionChoice = runner.PreAction != null;`（第 `599` 行），却保留了 `if (!isPreActionChoice && _simulationBudget >= 2 ...)`。
   - 然而只要进入 `AnswerPendingChoice`，`runner.PendingChoice` 必然非空！当 `runner.PreAction == null` 时，**100% 意味着 `runner.Vm.Pending != null`，即 `runner.IsWaitingForInput == true`**！
   - 何时会走入第 `600` 行？
     - **场景 A（100% 必现）**：打出任何带 `DiscoverCard`（随机发现）的卡牌。在 `ChooseActionIndex -> SimulateBeliefRolloutToLeaf` 中，第 `1000, 1023, 1092` 行因 `isRandomDiscover == true` 刻意不向 `choiceStatsByAction` / `_queuedVerifiedChoices` 入队；随后真实对局执行该动作挂起 `DiscoverCard`（`PreAction == null, Vm.Pending != null`），调用 `AnswerPendingChoice` 时队列为空，进入第 `600` 行，在第 `625` 行（单选）或第 `691` 行（多选）调用 `MatchRunner.AttachPlaying(bState, runner)` —— **当场抛出未捕获的 `InvalidOperationException`！**
     - **场景 B（100% 必现）**：任何非己方主动出牌预选触发的结算期抉择，包括谢幕曲（`OnDestroy`）、回合开始/结束（`TurnStart` / `TurnEnd`）、攻击时（`OnAttack`）、敌方回合触发的我方抉择，或同一次结算链中因抽牌/随机生成新目标导致 `_queuedVerifiedChoices` 未覆盖的次级抉择。
   - 由于 `OmegaTrainingPipeline.PlayAndRecordMatch`（`OmegaTrainingPipeline.cs:1709`）与 `OmegaEcologyLab` 的 `Parallel.For` 均未吞掉该异常，一旦在 Stage 5 自对弈、门禁评测或跨卡包生态演化中遇到上述任一卡牌，整场训练/演化进程直接崩溃退出！
3. **`SimulateBeliefRolloutToLeaf` 第 `1155-1178` 行的同类崩溃**：
   - 当 `SimulateBeliefRolloutToLeaf` 未走第 `993-1122` 行的前置跳转（例如 `existingEvalRounds >= 3` 后某决定化世界触发 `DiscoverCard`，或 `DiscoverCard` 去重后仅 1 个候选 `distinct.Length == 1` 使 `searchable == false`）时，第 `1127` 行 `simRunner.Execute(clonedAct)` 使 `simRunner` 进入 `Vm.Pending != null` 挂起态，紧接着第 `1165` 行 `MatchRunner.AttachPlaying(dState, simRunner)` 同样直接抛 `InvalidOperationException` 崩溃！

#### 修改意见（给执行模型）
1. **删除 `GumbelSearchPilot.AnswerPendingChoice` 中违反内核死律的挂起态克隆代码（`GumbelSearchPilot.cs:591-730`）**：
   - 任何进入 `AnswerPendingChoice` 且未命中 `_queuedVerifiedChoices` 的时刻，`runner.IsWaitingForInput` 恒为 `true`（无论是 `PreAction != null` 还是 `Vm.Pending != null`），在内核架构上**绝对不可能**从当前 `runner` 克隆出可继续 `SubmitChoice` 的 `MatchRunner`。
   - 将第 `591-730` 行整段不可达/必崩的 `if (!isPreActionChoice && _simulationBudget >= 2 ...)` 删除，统一走第 `732-737` 行的策略网络先验推断（对候选编码 `EncodePendingChoice` 后按 `probs` 选出 `chosenIds`，并在录制轨迹时如实记录校准先验分布 `probs`）。
   - *注*：主动动作（出牌/进化/启动护符）触发的首层抉择（含单选、多选与 `>8` 候选）已经在 `ChooseActionIndex -> SimulateBeliefRolloutToLeaf` 的空闲根状态 `baseClone` 上完成了多世界分支搜索并通过 `_queuedVerifiedChoices` 传回，不会丢失根部搜索能力。
2. **删除 `GumbelSearchPilot.SimulateBeliefRolloutToLeaf` 第 `1155-1178` 行的挂起后克隆死分支**：
   - 第 `993` 行将外层守卫由 `if (existingEvalRounds < 3)` 改为 `if (existingEvalRounds < 3)` 保持对确定性抉择最多搜 3 轮，但若根动作可能产生 `DiscoverCard`，前 3 轮已在第 `995-1122` 行通过空闲态 `baseClone` 合法展开；第 `4` 轮起（或 `distinct.Length == 1` 时）只需直接由第 `1179` 行的 `SettlePendingChoicesWithNet(simRunner, null, simTracker, me)` 用策略网络消解即可，直接删除第 `1155-1178` 行的 `else if (simRunner.PendingChoice is { Kind: ChoiceKind.DiscoverCard } ...)` 块。
3. **补充回归测试（`Stage1SelfTest.cs`）**：
   - 构造一个真实进入 `CardVm` 结算中途挂起（`runner.PreAction == null && runner.PendingChoice != null`，例如打出 `DiscoverCard` 卡或亡语/非预选能力挂起 `SelectTarget`/`SelectMode` 且候选数 `>= 2`）的局面，使用 `simulationBudget: 8` 的 `GumbelSearchPilot` 直接调用 `AnswerPendingChoice`（此时 `_queuedVerifiedChoices` 为空），断言不抛异常、返回合法候选且记录的 `PhaseFlag == 2` 标签概率和为 `1.0`。

---

### 问题 #2（P0 · 监督信号剧毒残留）：第十一轮新增的 `BootstrapBeamTeacher.SearchImmediateChoice` 因 `if (runner.IsWaitingForInput)` 恒真而 100% 退化为死代码，导致战术演练场与 Stage 4 / DAgger 仍在向 `SelectMode / DiscoverCard` 持续灌入「恒选第 0 项（`0.94 / 0.96` one-hot）」假标签

#### 精确定位
1. `game/tools/decksearch/BootstrapBeamTeacher.cs:112-174`（`SearchImmediateChoice`）
2. `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1437-1482`（`CollectGenericTacticalDrills` 中 `kind == 4` 多模式卡危局特训）
3. `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1168-1205`（`DaggerInteractiveAgent.AnswerPendingChoice`）
4. `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1709-1739`（`PlayAndRecordMatch` 教师轨迹录制）

#### 根因与完整因果链
1. **`SearchImmediateChoice` 的第 `118-122` 行使其后方 50 行克隆搜索逻辑 100% 永不可达**：
   - 在 `BootstrapBeamTeacher.cs:118-122` 中：
     ```csharp
     if (runner.IsWaitingForInput)
     {
         // 与 AttachPlaying 的守卫同源：挂起态无法克隆复现，只做保守合法裁剪。
         return distinct.Take(prompt.MinSelect).ToArray();
     }
     ```
   - 检查全仓库对 `SearchImmediateChoice` 的**全部 3 处调用点**（`BootstrapBeamTeacher.cs:377`、`BootstrapBeamTeacher.cs:512`、`OmegaTrainingPipeline.cs:1456`）：每一处都是在 `runner.PendingChoice is { } prompt` 非空时才调用！而只要 `PendingChoice != null`，`runner.IsWaitingForInput` **在数学上 100% 恒为 `true`**！
   - 因此 `SearchImmediateChoice` 的第 `124-173` 行是 **100% 死代码**，每次调用都无条件返回 `distinct.Take(prompt.MinSelect).ToArray()`（单选永远返回 `distinct[0]`，即第 0 个模式或第 0 张发现卡）！
2. **三处训练数据采集路径被该假实现误导，重新灌入高置信度毒标签**：
   - **重灾区 A（`CollectGenericTacticalDrills` `kind == 4`，`OmegaTrainingPipeline.cs:1437-1480`）**：
     - 代码先用 `Array.FindIndex` 找出打出模式卡 `mc` 的动作 `acts[idx]`（跳过 `teacher.ChooseActionIndex`，教师队列为空），紧接着第 `1445` 行**先在原 `runner` 上执行了 `runner.Execute(acts[idx])`**，使 `runner` 进入挂起态（`IsWaitingForInput == true`）！
     - 第 `1456` 行调用 `teacher.SearchImmediateChoice(runner, prompt, ...)`，直接触发 `if (runner.IsWaitingForInput)` 返回 `[distinct[0]]`，随后第 `1469-1479` 行把 **`tPol[0] = 0.94f`** 写入常驻全部 58+ 训练轮次的 `stage4_tactical_drills.otraj`！（例如 5 血面对 3 个 3/3 场攻打出《理光的证明》时，依然 100% 把「选模式 0 攒土印等死」标成 `0.94` 专家正解！）
   - **重灾区 B（`PlayAndRecordMatch`，`OmegaTrainingPipeline.cs:1716-1738`）**：
     - 第 `1716` 行写着 `bool expertReliable = !(runner.PreAction != null && prompt.Kind is ChoiceKind.SelectMode or ChoiceKind.PlayVariant);`——误以为当 `runner.PreAction == null`（如结算中途的 `DiscoverCard`、回合初末自动触发的 `SelectMode`、或超出预排队列的次级抉择）时教师已通过 `SearchImmediateChoice` 做了真实评估。实际上当教师 `_queuedChoices` 未命中时（`DiscoverCard` 100% 未命中，见 `BootstrapBeamTeacher.cs:469-476`），`AnswerPendingChoice -> SearchImmediateChoice` 恒返回第 0 项，而 `PlayAndRecordMatch` 将其标为 **`0.94` one-hot** 写入 720 局 `stage4_bootstrap.otraj`！
   - **重灾区 C（`DaggerInteractiveAgent.AnswerPendingChoice`，`OmegaTrainingPipeline.cs:1168-1205`）**：
     - 同理，当 `!expertHasPlan` 且 `runner.PreAction == null`（如 `DiscoverCard` 或结算期 `SelectMode`）时，`expertCannotRecover` 为 `false`，第 `1181` 行调用 `_expert.AnswerPendingChoice` 得到恒定的 `distinct[0]`，并以 **`0.96` one-hot** 写入 `stage4_dagger.otraj` 与 `stage5_strong_dagger.otraj`！

#### 修改意见（给执行模型）
1. **在 `BootstrapBeamTeacher.cs` 中明确区分「已有真实搜索支撑的选择」与「挂起态启发式兜底」，并清理死代码**：
   - 将 `SearchImmediateChoice` 重构为**在挂起态下无需克隆 VM 即可工作的真实启发式打分器** `ScoreImmediateChoiceHeuristic(MatchRunner runner, PendingChoice prompt)`（删除第 `124-173` 行在挂起态永远不可达的 `AttachPlaying` 死代码）：
     - 若 `prompt.Kind is ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant`：对每个候选卡号 `cid` 读取 `runner.State.CardDefOf(cid)`，结合当前可用 PP、主战者血量危局（是否急需守护/回血/解场）与卡牌角色/身材费用比打分排序（类似 `Arena.Choices` / `PilotObservations`），绝不盲取 `distinct[0]`；
     - 若 `prompt.Kind == ChoiceKind.SelectMode`：从当前帧 `runner.Vm.Frames.LastOrDefault()` 的 `BranchModeNode.Options`（或 `PreAction` 下的卡面 `BranchModeNode.Options`）提取各分支，计算分支的解场 AOE、回血、直伤、铺场/抽牌收益，结合当前双方血量与敌方场攻打分选优；
   - 同时在 `BootstrapBeamTeacher` 上增加只读属性 `public bool LastChoiceWasSearched { get; private set; }`：
     - 在 `AnswerPendingChoice` 中，**仅当命中了 `_queuedChoices`（由根部空闲态 `StepAndBranchAll` 真实克隆束搜索选出的计划）或 `prompt.Kind == ChoiceKind.SelectTarget`（`ScoreTarget` 有明确场面目标价值排序）时**置 `LastChoiceWasSearched = true`；
     - 当未命中队列而退回无克隆启发式兜底（如随机刷新的 `DiscoverCard` 或学生改道后的未预排 `SelectMode / PlayVariant`）时，置 `LastChoiceWasSearched = false`（虽然仍返回启发式最优解供对局正常推进不送死，但诚实告知外部录制器「此步未经束搜索树验证」）。
2. **修复 `CollectGenericTacticalDrills` 中 `kind == 4` 的执行时序（`OmegaTrainingPipeline.cs:1437-1482`）**：
   - **关键原理**：在第 `1445` 行调用 `runner.Execute(acts[idx])` **之前**，`runner` 正处于完全合法的主阶段空闲态（`!runner.IsWaitingForInput`），此时完全可以合法克隆搜索！
   - 具体改法：在调用 `runner.Execute(acts[idx])` 之前，先在空闲 `runner` 上探测一次克隆执行以确认 `acts[idx]` 会产生 `PendingChoice`（且候选数 `> 1`）；然后对每个候选模式组合 `combo`：
     1. 在**原空闲 `runner`** 上执行 `var bState = runner.State.CloneFastExact(Seeds.Combine(77000 + i, ci)); var bRunner = MatchRunner.AttachPlaying(bState, runner);`（100% 满足空闲守卫！）；
     2. 在 `bRunner` 上找到同 `ActionKey` 的出牌动作执行，提交 `combo` 并消解后续必选，调用 `teacher.EvaluateState(bState, 0, ...)`（或 `RolloutTrueOutcome`）取得真实盘面得分；
     3. 选出真实得分最高的 `bestCombo`！
   - 然后再在原 `runner` 上执行 `runner.Execute(acts[idx])` 挂起 `prompt`，编码 `obs = encoder.EncodePendingChoice(...)`，用刚刚由真实克隆搜索算出的 `bestCombo` 构造 `tPol`（`0.94f`）落盘，再 `runner.SubmitChoice(prompt.ChoiceId, bestCombo)` 推进 `RolloutTrueOutcome`！
3. **收紧 `PlayAndRecordMatch` 与 `DaggerInteractiveAgent.AnswerPendingChoice` 的落盘条件**：
   - 在 `DaggerInteractiveAgent.AnswerPendingChoice`（`OmegaTrainingPipeline.cs:1168-1182`）：用 `bool expertHasPlan = bootstrapExpert != null && bootstrapExpert.HasPlannedChoiceFor(prompt);`。若 `!expertHasPlan && prompt.Kind is ChoiceKind.SelectMode or ChoiceKind.PlayVariant or ChoiceKind.DiscoverCard`（即专家没有束搜索预排答案），清空专家队列，执行方按 `_studentInControl ? _student.AnswerPendingChoice(...) : _expert.AnswerPendingChoice(...)` 推进对局，但**跳过 `sink.Add` 不写入 `0.96` 假专家标签**（保留 `SelectTarget` 由专家 `ScoreTarget` 正常标注）。
   - 在 `PlayAndRecordMatch`（`OmegaTrainingPipeline.cs:1709-1718`）：当 `agents[cp] is BootstrapBeamTeacher bt` 时，直接以 `bool expertReliable = bt.LastChoiceWasSearched;` 判定是否落盘！这样教师在 `StepAndBranchAll` 中真实束搜索过的 `SelectMode / PlayVariant / SelectTarget` 100% 正常落盘，而因随机候选失配未经过树搜索的 `DiscoverCard` 自动跳过落盘，彻底杜绝任何「恒选第 0 项」假标签混入训练集。
4. **补充回归断言（合入 `Stage1SelfTest.cs`）**：
   - 构造「己方 5 血、手握土印、面对敌方 3 个 3/3 场攻」打出《理光的证明》（或同池多模式清场卡）的演练夹具，断言新演练分支选出的模式**不是**攒土印等死的模式 0，而是能解场/苟活的模式，且无任何异常抛出。

---

### 问题 #3（P1 · 战争迷雾与决定化采样失真）：`BattleState.Clone.cs` 存在三处决定化一致性缺陷（衍生物创造物计数清零、多信仰卡覆盖同一槽位、公开先验兜底突破拷贝上限并覆盖 `PinnedKnownCard`）

#### 精确定位
1. `game/src/KernelV3/Battle/BattleState.Clone.cs:175-186`（`ReconcileOpponentHiddenHistory` 中 `artifacts_added_to_deck` 重算）与对照测试 `game/tools/decksearch/Stage1SelfTest.cs:1024-1028`
2. `game/src/KernelV3/Battle/BattleState.Clone.cs:497-506`（`SampleOpponentFromBelief` 已激活信仰卡保底替换循环）
3. `game/src/KernelV3/Battle/BattleState.Clone.cs:598-672`（`FillOpponentFromPublicPrior` 中性先验兜底）

#### 根因与完整因果链
1. **缺陷 3A：`ReconcileOpponentHiddenHistory` 误筛 `IsToken: false`，把已公开的衍生物创造物计数全部清零（`BattleState.Clone.cs:181`）**：
   - 对照内核真实写入点 `BattleState.NotifyAddedToDeck`（`game/src/KernelV3/Battle/BattleState.cs:1224-1231`）：
     ```csharp
     if (e.Def?.Kind == CardKind.Follower && e.Traits.Contains(Schema.Trait("创造物")))
         AddCounter(e.PlayerId, Schema.Counter("artifacts_added_to_deck"), 1);
     ```
     内核统计的是**任何带「创造物」类型的随从**（不限 `IsToken`）！而在《影之诗》规则与卡池（`sv1`/`sv2` 复仇者体系，见 `Regress.Sv1Gaps.cs:2215`）中，洗入牌堆的创造物随从（解析/古老/神秘/璀璨的创造物 `#9007xxxx` 等）**几乎 100% 都是衍生物（`IsToken == true`）**！
   - 然而 `ReconcileOpponentHiddenHistory` 第 `181` 行写了 `if (snap?.Def is { IsToken: false, Kind: CardKind.Follower } ...)`。即便这些创造物已经从牌库抽上手并公开打出/进入墓地（在 `publiclyObservedEntityIds` 内合法保留于 `foe.AddedToDeckThisMatch`），重算时也会因 `IsToken == true` 被全部跳过，导致决定化副本中对手的 `artifacts_added_to_deck` 恒被压成 `0`，使依赖该计数器的复仇者卡牌在对手推演中完全失效！
   - *注*：`Stage1SelfTest.cs:1025` 也复制了同样的 `IsToken: false` 条件，所以未能捕获该偏差。
2. **缺陷 3B：多张未现身信仰卡保底时反复覆盖同一个末尾槽位（`BattleState.Clone.cs:497-506`）**：
   - 在 `SampleOpponentFromBelief` 第 `497-506` 行：
     ```csharp
     foreach (int fid in activeFaithCardIds)
     {
         ...
         sampledDefs[sampledDefs.Count - 1] = faithDef;
     }
     ```
   - 当公开信仰面板 `activeFaithCardIds` 含有 `>= 2` 张尚未现身的信仰卡时（例如多卡包 `standard`、双职业 `ChosenExtraClans` 或自定义多信仰套牌），第 1 张信仰卡写入 `sampledDefs[^1]` 后，第 2 张信仰卡又**无条件覆盖同一个下标 `sampledDefs[^1]`**，把刚刚保底放入的第 1 张信仰卡直接抹掉，违反了「公开信仰面板里的每张信仰卡都必须在套牌中现身」的不变量！
3. **缺陷 3C：`FillOpponentFromPublicPrior` 有放回采样突破同名上限，且信仰保底覆盖 `PinnedKnownCard` 明牌记忆（`BattleState.Clone.cs:624-671`）**：
   - 第 `624-629, 649, 654` 行：`Pick()` 对 `pool` 做均匀**有放回**随机抽取，既不统计公开区已消耗拷贝，也不限制单卡 `maxCopies`（例如小卡池下可给对手塞入 5 张同名虹卡或第 4 张同名卡），且第 `649` 行丢失了该手牌槽已知的 `SpellboostReceived` / `FuseReceived`；
   - 第 `632-635` 行：`pendingFaith` 只排除了公开手牌、墓地、消失区，漏排了**战场 `foe.Board`、`PlayedSnapshotsThisMatch`**，也没看变形前的 `OriginalDef`；
   - 第 `661-670` 行：`var hiddenTargets = foe.Hand.Where(h => h is { IsRevealed: false }).Concat(foe.Deck).ToList();` 没有排除已由第 `644-647` 行锚定的 **`PinnedKnownCard` 手牌槽**（公开回手/公开衍生入手的牌 `IsRevealed` 仍为 `false`，靠 `PinnedKnownCard` 锚定），且固定从 `faithCursor = 0`（即对手左手第 1 张暗牌 `foe.Hand[0]`）开始覆写，不但直接抹掉了 `PinnedKnownCard` 公开记忆，还把未打出的信仰卡 100% 确定性地钉死在对手第 0 张手牌槽位！

#### 修改意见（给执行模型）
1. **修复 `artifacts_added_to_deck` 重算（`BattleState.Clone.cs:181` 与 `Stage1SelfTest.cs:1025`）**：
   - 将 `if (snap?.Def is { IsToken: false, Kind: CardKind.Follower }` 改为 `if (snap?.Def is { Kind: CardKind.Follower }`（去掉 `IsToken: false`），与 `BattleState.NotifyAddedToDeck` 的真实口径严格对齐；同步更新 `Stage1SelfTest.cs:1025` 的一致性核验条件。
2. **修复多信仰卡保底游标（`BattleState.Clone.cs:497-506`）**：
   - 维护递减游标 `int replaceIdx = sampledDefs.Count - 1;`，每次替换前向低位寻找非保底信仰卡槽位（`while (replaceIdx >= 0 && activeFaithCardIds.Contains(sampledDefs[replaceIdx].CardId)) replaceIdx--;`），若 `replaceIdx < 0` 则跳出，写入 `sampledDefs[replaceIdx--] = faithDef;`。
3. **收口 `FillOpponentFromPublicPrior`（`BattleState.Clone.cs:624-671`）**：
   - 复用与 `SampleOpponentFromBelief` 一致的公开拷贝扣减与单卡 `cardMax` 无放回签池（当签池不足未知实体数时才循环兜底），给非锚定手牌槽传入 `slotMap` 记录的 `SpellboostReceived` / `FuseReceived`；
   - `pendingFaith` 同步排除 `foe.Board` 与 `foe.PlayedSnapshotsThisMatch`（使用 `OriginalDef ?? Def`）；
   - `hiddenTargets` 必须排除 `slotMap` 中 `PinnedKnownCard != null` 的手牌下标，并用 `ShuffleZoneInPlace(hiddenTargets, rng)` 打乱后再写入 `pendingFaith`，严禁覆盖锚定明牌或硬编码塞进 `Hand[0]`。

---

### 问题 #4（P1 · 跨卡池适配崩溃与训练管线冗余重导）：`OmegaInference.EnsurePoolCompatibleWeightsEx` 在 `encoder == null` 时向 `ArgumentList.Add` 传入 `null` 必抛 `ArgumentNullException`、适配缓存漏检 `RNETv211` 契约，且 `OmegaTrainingPipeline` 拷贝顺序颠倒导致 Linux/Colab 下白跑冗余 Python 子进程

#### 精确定位
1. `game/tools/decksearch/Omega/OmegaInference.cs:991-1015`（`EnsurePoolCompatibleWeightsEx`）
2. `game/tools/decksearch/Stage3SelfTest.cs:397-402`（`RunPython` 中 `psi.ArgumentList.Add(a)`）
3. `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:176, 208-210, 218, 563-564, 598-599, 647-649, 654-655`

#### 根因与完整因果链
1. **`adaptedAst = null` 直接喂给 `ProcessStartInfo.ArgumentList.Add` 必抛 `ArgumentNullException`（`OmegaInference.cs:991-1011`）**：
   - 在 `EnsurePoolCompatibleWeightsEx` 第 `991-996` 行：当调用方未传 `encoder`（`encoder == null`）且传入的 `astBankPath` 卡数与目标 `numCards` 不一致时，第 `995` 行将 `adaptedAst = null;`。
   - 紧接着第 `1001-1011` 行执行零样本适配时，第 `1007` 行把 `"--ast-bank", adaptedAst`（即 `null`！）传给 `Stage3SelfTest.RunPython`；而 `Stage3SelfTest.cs:401` 执行 `foreach (var a in args) psi.ArgumentList.Add(a);`——.NET 标准库 `Collection<string>.Add(null)` 对 `ProcessStartInfo.ArgumentList` **当场抛出 `ArgumentNullException`**！（即便不抛异常，`omega_core.py --mode adapt` 也强制要求有效的 `--ast-bank` JSON 才能知道目标卡池的 AST 特征与卡序）。
   - 同时检查全仓库调用点：`OmegaTrainingPipeline.cs` 中**全部 5 处** `ManagedCudaInferencer.CreateBestAvailable` 调用（第 `176, 218, 563, 598, 654` 行）均未传 `encoder: encoder` 参数（默认 `encoder = null`）！
2. **缓存的 `adapted_{poolSig}.rnet` 漏检 `IsValidCurrentRnet`（`OmegaInference.cs:1001`）**：
   - 第 `962` 行对主路径 `rnetPath` 校验了 `IsValidCurrentRnet(rnetPath, numCards)`，但第 `1001` 行复用 `.omega-work/adapted_{poolSig}.rnet` 时只检查了文件存在性与修改时间 `File.GetLastWriteTimeUtc(adaptedRnet) < srcTime`。若 `.omega-work/` 下残留了旧版魔数/旧特征维或写半截中断的 `adapted_{poolSig}.rnet`，会直接跳过重导出并在 `new NativeSimdInferencer(effectiveRnet)` 时抛 `InvalidDataException` 炸毁任务。
3. **训练产物拷贝顺序颠倒，在 Linux/Colab 文件系统上 100% 触发 `rnetTime < ckptTime` 假失效（`OmegaTrainingPipeline.cs:208-210, 647-649`）**：
   - 在 Windows NTFS 上 `File.Copy` 保留源文件的 `LastWriteTimeUtc`，但在 **Linux ext4 / overlayfs（Colab 运行环境）** 上，.NET 的 `File.Copy` 先后打开写入目标文件，先拷完的 `finalProdRnet`（第 `208 / 647` 行）的纳秒级 `mtime` **严格早于** 后拷完的 `finalProdCkpt`（第 `209 / 648` 行，尤其 `.pt` 含优化器状态体积更大、写完更晚）！
   - 紧接着第 `218 / 654` 行调用 `CreateBestAvailable(..., finalProdCkpt, finalProdRnet, encoder.NumCards)`：
     - 在 `EnsurePoolCompatibleWeightsEx` 第 `965` 行，`File.GetLastWriteTimeUtc(rnetPath) >= File.GetLastWriteTimeUtc(ckptPath)` 判定为 `false`！
     - 于是刚刚导出的全新生产 `.rnet` 被误判为「比 `.pt` 旧的过期权重」，白白拉起一次 Python `omega_core.py --mode adapt` 重导出到 `adapted_*.rnet`；若此时恰好在跨池或 `astBankPath` 不匹配场景且 `encoder == null`，还会直接命中上面的缺陷 4.1 崩溃！

#### 修改意见（给执行模型）
1. **修复 `EnsurePoolCompatibleWeightsEx`（`OmegaInference.cs:991-1012`）**：
   - 当 `encoder == null && !AdaptedAstMatchesCardCount(adaptedAst, numCards)` 时：
     - 若缓存的 `adaptedRnet` 与 `adaptedCkpt` 均已存在、`IsValidCurrentRnet(adaptedRnet, numCards)` 为真且 `File.GetLastWriteTimeUtc(adaptedRnet) >= srcTime`，此时无需运行 Python `adapt`，才允许返回 `(adaptedCkpt, adaptedRnet, null)`（退回纯 SIMD）；
     - 否则需要运行 `omega_core.py --mode adapt`，此时若 `adaptedAst` 为空或卡数不匹配，直接抛出清晰的 `InvalidOperationException("跨卡池零样本适配需要传入目标卡池的 OmegaEncoder 或匹配的 astBankPath。")`，严禁把 `null` 传进 `Stage3SelfTest.RunPython`！
   - 在第 `1001` 行的重导出条件中补上 `|| !IsValidCurrentRnet(adaptedRnet, numCards)`。
2. **修复 `OmegaTrainingPipeline.cs` 的全部 `CreateBestAvailable` 调用与文件拷贝顺序**：
   - 在第 `176, 218, 563, 598, 654` 行共 5 处 `ManagedCudaInferencer.CreateBestAvailable(...)` 调用中，全部显式传入 `encoder: encoder`！
   - 在第 `208-209` 行与第 `647-648` 行，改为**先 `File.Copy(ckpt, finalProdCkpt)`，再 `File.Copy(rnet, finalProdRnet)`**（或拷完后显式对齐时间戳 `File.SetLastWriteTimeUtc(finalProdRnet, DateTime.UtcNow)`），确保在 Linux/Colab ext4/overlayfs 上 `finalProdRnet` 的修改时间恒不早于 `finalProdCkpt`。

---

### 问题 #5（P1 · 检索盲区与暗区选目标透视）：`OmegaEncoder.EncodePendingChoice` 与 `BootstrapBeamTeacher` 漏扫 `ZoneRef.Deck` 导致牌库定向检索特征全归零，且对敌方暗区目标未做战争迷雾可见性裁剪

#### 精确定位
1. `game/tools/decksearch/Omega/OmegaEncoder.cs:522-525` 与 `609-645`（`EncodePendingChoice` 中 `allZoneEntities` 与 `KindSelectTarget` 分支）
2. `game/tools/decksearch/BootstrapBeamTeacher.cs:747-786`（`OrderImmediateChoiceCandidates` 中 `entityLookup` 与 `ScoreTarget`）

#### 根因与完整因果链
1. **漏扫 `ZoneRef.Deck`，导致牌库检索抉择（`SelectTarget` on `Deck`）全部退化为全 0 盲选**：
   - `OmegaEncoder.cs:634` 的注释明确写着 `// 墓地/牌库/消失区检索或超出 48 槽上限的目标：补充完整属性与角色边特征`，说明设计上要把牌库定向检索目标编码进 `actFeats`。
   - 但第 `522` 行构造查找表时却漏掉了 `ZoneRef.Deck`：
     ```csharp
     var allZoneEntities = new[] { ZoneRef.Board, ZoneRef.Hand, ZoneRef.Cemetery, ZoneRef.Banished, ZoneRef.Leader, ZoneRef.ExArea, ZoneRef.CrestArea }
     ```
   - `BootstrapBeamTeacher.cs:747` 的 `entityLookup` 也完全漏掉了 `ZoneRef.Deck`！
   - 后果：凡是卡池中出现「检视牌库/从牌库中选择一张满足条件的卡加入手牌或召唤」的 `SelectTarget` 抉择，`allZoneEntities.TryGetValue(cid, out var ent)` 与 `entityLookup.TryGetValue(id, out var ent)` **100% 返回 `false`** —— 网络看到所有候选的 `dstTok = 0`、`actFeats = 全 0`，集束教师对所有候选打分全为 `0`（退化为永远盲拿第 0 张）！
2. **敌方未公开区域（暗手牌 / 未公开 `ExArea` / 敌方牌库）成为 `SelectTarget` 候选时直接泄漏真实卡面与属性**：
   - 对照 `FogOfWarSanitizer.cs:74` 与 `Pilot.cs:205`：当 `ent.PlayerId != viewer` 且 `ent.Zone is ZoneRef.Hand or ZoneRef.Deck or ZoneRef.ExArea` 且 `!ent.IsRevealed`（且不在 `handTracker` 的公开明牌锚点 `KnownCardId` 中）时，观察者**绝无权限**获知该敌方实体的真实 `CardId`、费用、攻防或关键词。
   - 但在 `OmegaEncoder.EncodePendingChoice` 第 `611-645` 行：
     - 若该敌方暗区实体未在 `entityIdToToken` 中（例如未公开 `foe.ExArea`、敌方 `Deck` 或超出 48 槽的敌方手牌），第 `613` 行直接调用 `WriteVisibleEntityToken` 把真实卡号与属性写进实体槽！
     - 即便在 `entityIdToToken` 中（常规敌方暗手牌），第 `617` 行仍直接读取 `ent.Def.CardId` 查 `_profiles` 角色，第 `627` 行读取 `has(ent, "ward")`，第 `635-644` 行在非手牌/溢出时直接把真实 `ent.Cost / Attack / Life / tRoles` 写进 `actFeats`！
   - 同样地，`BootstrapBeamTeacher.cs:771-777` 在 `ent.PlayerId != me` 时未判断 `ent.Zone == ZoneRef.Board || ent.IsRevealed`，若出现针对敌方暗手牌的指定弃牌/干扰抉择，会直接按真实 `ent.Attack * 1.5 + ent.Life * 0.7` 透视打分。
   - *区分己方牌库检索*：当 `ent.PlayerId == viewer && ent.Zone == ZoneRef.Deck` 且 `cid` 已由内核放入当前玩家自己的 `PendingChoice.Candidates`（见 `FogOfWarSanitizer.cs:155`，`isMyChoice` 时候选公开下发给本人）时，该候选对 `viewer` 本人是合法可见的检索展示项（仅不暴露牌库顺序）。

#### 修改意见（给执行模型）
1. **补齐 `ZoneRef.Deck` 并加严战争迷雾可见性守卫（`OmegaEncoder.cs:522, 609-645`）**：
   - 第 `522` 行在 `allZoneEntities` 的区域数组中加入 `ZoneRef.Deck`。
   - 在 `EncodePendingChoice` 进入循环前提取 `handTracker` 的敌方已知手牌映射（或复用 `SnapshotHandViews` 得到已知明牌 `EntityId -> KnownCardId`）。
   - 在第 `609` 行命中 `ent` 后，先判定观察者可见性：
     ```csharp
     bool isVisibleToViewer = ent.PlayerId == viewer
         || ent.IsRevealed
         || ent.Zone is ZoneRef.Board or ZoneRef.Cemetery or ZoneRef.Banished or ZoneRef.Leader or ZoneRef.CrestArea
         || foeKnownEntityIds.Contains(ent.EntityId);
     ```
   - 若 `!isVisibleToViewer`：
     - 不得调用 `WriteVisibleEntityToken`（若不在 `entityIdToToken` 中，只写带 `zoneCode = 10f`、`cardIndices = -1` 的匿名掩码槽），`actFeats` 仅允许写入区域编码 `actFeats[af + 0] = (int)ent.Zone / 8f` 与来自 `handTracker` 的公开手牌行为统计（持有回合/增幅次数），**严禁读取 `ent.Def`、`ent.Cost`、`ent.Attack`、`ent.Life`、`has(ent, "ward")` 或 `_profiles`**！
   - 若 `isVisibleToViewer == true`（包含己方牌库检索候选）：正常写入完整属性与角色边特征。
2. **同步修复 `BootstrapBeamTeacher.OrderImmediateChoiceCandidates`（`BootstrapBeamTeacher.cs:747-786`）**：
   - 第 `747` 行在 `entityLookup` 中加入 `ZoneRef.Deck`；
   - 在 `ScoreTarget` 中：
     - 若 `ent.PlayerId != me && !ent.IsRevealed && ent.Zone is ZoneRef.Hand or ZoneRef.Deck or ZoneRef.ExArea`：直接返回常量 `1.0`（不透视暗牌攻防）；
     - 若 `ent.PlayerId == me && ent.Zone == ZoneRef.Deck`：按卡牌战术价值（当前费用可打出的核心牌/过牌/解场牌优先）打分，使牌库定向检索具备正常启发式区分度。

---

### 问题 #6（P2 · 模式特征误导）：`OmegaEncoder.AnalyzeModeBranch` 完全忽略分支前置条件/资源支付能力与伤害/治疗目标范围，导致资源不足无法发动的模式或打脸法术被编码为「能清场苟活（`survivesNextTurn = +1.0`）」

#### 精确定位
1. `game/tools/decksearch/Omega/OmegaEncoder.cs:564-603`（`EncodePendingChoice` 模式分支特征写入）
2. `game/tools/decksearch/Omega/OmegaEncoder.cs:758-799`（`AnalyzeModeBranch` 静态 AST 扫描）
3. 对照内核结算语义：`game/src/KernelV3/Vm/CardVm.Nodes.cs:1059-1063, 1904-1928`

#### 根因与完整因果链
1. **无视条件与支付守卫（如土之秘术/死灵术/连击不足时仍谎报满额 AOE 与回血）**：
   - 在 KernelV3 中，带资源消耗或条件门槛的模式分支（典型如 `sv2-01` `#10132310`《理光的证明》：模式 1「土之秘术 1：回主战者 4 血」、模式 2「土之秘术 3：敌方全体随从打 4」）编译为 `ConditionalNode`（或带 `EffectNode.If` / 首指令 `ModifyCounterNode { Op = SpendEarthRite / SpendNecromancy / SpendPlayPoints / SpendEvolutionPoints }`，见 `CardVm.Nodes.cs:1905-1928`）。
   - 然而 `AnalyzeModeBranch` 是完全脱离 `BattleState` 的纯静态函数（第 `788-795` 行对 `ConditionalNode` 无条件取 `Math.Max(Then, Else)`，且完全不检查 `n.If` 与计数器余额）！
   - 后果：当巫师玩家手头 **`earth_sigil == 0`（0 土印）**、剩 3 血面对敌方 3 个 2/2 随从打出《理光的证明》时，选模式 1 或模式 2 在运行时会因支付失败而**什么都不发生（空过等死）**；但 `OmegaEncoder` 第 `590-594` 行却算出模式 1 `healAmt = 4 -> survivesNextTurn = +1.0f`，模式 2 `aoeDmg = 4, clearedAtk = 6 -> actFeats[af + 2] = 0.75f, survivesNextTurn = +1.0f`，向神经网络灌入完全相反的生死存活信号！
2. **把单体伤害 / 打主战者直伤 / 自残伤害全部当成「敌方全场无差别 AOE 清场」**：
   - 第 `766-770` 行：遇到任何 `DealDamageNode d` 都无条件执行 `aoeDmg = Math.Max(aoeDmg, dv);`，紧接着第 `591-592` 行用 `aoeDmg` 把敌方场上**所有** `Life <= aoeDmg` 的随从攻击力全部计入 `clearedAtk`！
   - 若某模式是「对敌方主战者造成 4 点伤害」（`Zone == ZoneRef.Leader`，解场数为 0）或「对 1 个敌方随从造成 4 点伤害」（`Mode != SelectMode.All`，最多只能解 1 个随从），编码器都会谎报「该模式能把敌方全场 4 血以下随从全部清光」！
3. **把给随从回血当成给己方主战者回血**：
   - 第 `771-775` 行：遇到任何 `RestoreLifeNode r` 都累加进 `healAmt`，即便 `r.Target` 仅指向战场随从（`Zone == ZoneRef.Board && !IncludeLeader`），也会在第 `593` 行被加到 `own.Leader.Life + healAmt` 上虚增主战者苟活线。

#### 修改意见（给执行模型）
1. **将 `AnalyzeModeBranch` 改为接收当前状态上下文 `(BattleState s, int viewer, RuntimeEntity sourceEntity, IEnumerable<EffectNode> nodes)`**：
   - 对每个节点先检查 `if (n.If != null && !EvalCondition(s, viewer, sourceEntity, n.If)) continue;`；
   - 若节点序列首项是资源支付节点 `ModifyCounterNode { Op: SpendEarthRite or SpendNecromancy or SpendPlayPoints or SpendEvolutionPoints }`，检查当前玩家对应资源是否足够支付（如土印数 `< delta`、墓场 `< delta`、可用 PP `< delta`、EP `< delta`），**不足支付时后续依赖支付的效果直接按 0 收益提前终止返回**！
   - 对 `ConditionalNode cond`：用 `VmEval(s).EvalBool(cond.Condition, scope)` 按当前真实局面求值，只递归当前真正会走到的那一支（`cond.Then` 或 `cond.Else`），求值异常时才保守回退；同时补充 `case LoopNode loop when loop.Kind == LoopKind.Times:` 按循环次数累加。
2. **精确区分 AOE 清场、单体解场与主战者回血**：
   - `DealDamageNode d`：
     - 仅当目标可命中敌方战场随从（`d.Target == null || (d.Target.Owner != ZoneScope.Self && d.Target.Zone == ZoneRef.Board)`）时才计入解场：若 `d.Target?.Mode == SelectMode.All && !d.IsSplit` 记入 `aoeDmg`；否则（单体/随机单点）单独记入 `singleTargetDmg`，在第 `592` 行最多只抵消敌方场上 **1 个** 满足 `Life <= singleTargetDmg && !barrier` 的最高攻随从！
   - `RestoreLifeNode r`：
     - 仅当 `r.Target == null || (r.Target.Owner != ZoneScope.Opponent && (r.Target.Zone == ZoneRef.Leader || r.Target.IncludeLeader))` 时才累加进主战者 `healAmt`（随从回血仅计入 `aid`，不计入主战者 `healAmt`）。

---

## 三、问题优先级汇总与推荐修复顺序

| 编号 | 级别 | 模块 | 核心症状 | 推荐修复顺序 |
| :--- | :--- | :--- | :--- | :--- |
| **#1** | **P0（运行时必崩）** | `GumbelSearchPilot.cs` | 结算中途挂起抉择（全部 `DiscoverCard`、谢幕曲/回合初末/攻击时抉择、抽牌后动态目标）调用 `AttachPlaying(..., runner)` 必抛 `InvalidOperationException` | **第 1 步** |
| **#2** | **P0（标签剧毒残留）** | `BootstrapBeamTeacher.cs`、`OmegaTrainingPipeline.cs` | `SearchImmediateChoice` 因 `if (runner.IsWaitingForInput)` 恒真而 100% 死代码，战术演练场与 Stage 4/DAgger 仍在灌入 `0.94 / 0.96`「恒选第 0 项」毒标签 | **第 2 步** |
| **#3** | **P1（决定化失真）** | `BattleState.Clone.cs`、`Stage1SelfTest.cs` | 衍生物创造物计数被 `IsToken: false` 清零；多张信仰卡保底互相覆盖 `sampledDefs[^1]`；公开先验兜底突破拷贝上限并覆盖 `PinnedKnownCard` | **第 3 步** |
| **#4** | **P1（适配崩溃/重导）** | `OmegaInference.cs`、`OmegaTrainingPipeline.cs` | `encoder == null` 时 `adaptedAst = null` 传入 `ArgumentList.Add` 必崩；缓存 `.rnet` 漏检 `IsValidCurrentRnet`；先拷 `.rnet` 后拷 `.pt` 在 Linux/Colab 必触发假过期重导 | **第 4 步** |
| **#5** | **P1（盲区与防透视）** | `OmegaEncoder.cs`、`BootstrapBeamTeacher.cs` | `SelectTarget` 查找表漏扫 `ZoneRef.Deck` 致牌库检索全 0 盲选；敌方暗区候选未做战争迷雾可见性裁剪 | **第 5 步** |
| **#6** | **P2（模式特征失真）** | `OmegaEncoder.cs` | `AnalyzeModeBranch` 忽略条件/土印墓场余额与目标范围，把无法支付的空过模式和打脸单解谎报为全场 AOE 清场苟活 | **第 6 步** |

---

## 四、已核查确认无误、执行模型严禁误改的红线（Do Not Touch）

1. **`MatchRunner.AttachPlaying` 的 `sourceRunner.IsWaitingForInput` 守卫（`MatchRunner.cs:61-62`）严禁放宽或删除**：挂起态 `CardVm` 持有闭包与帧栈，放宽守卫只会把显式异常变成静默丢帧和幽灵状态篡改。所有修复必须在空闲态克隆或改走无克隆网络/启发式推断。
2. **`RNETv211` 二进制契约与 30 维实体特征（`omega_core.py` <-> `OmegaEncoder.cs` <-> `OmegaInference.cs` <-> `SyntheticRnet.cs`）已严格对齐**：
   - `EntityFeatureDim = 30`、`ActionFeatureDim = 8`、`AstFeatureDim = 18`；
   - `OpponentBeliefNet` 的 `constructible_mask` 在 Python 与 C# SIMD 两侧已逐元素一致；
   - `[MY_DECK_CTX]` 模态 Dropout 已保持训练/推理 `1.0x` 尺度一致（无 `1/(1-p)` 放大）；
   - `BattleState.SpawnCopy(exact: true)` 的 `CloneIsolatingMutableState()` 与 `CardVm.TriggerKey` 按 `EntityId` 隔离计数均已验证正确，无需改动。
3. **旧权重文件 `game/tools/decksearch/models/sv2_01_omega.{pt,rnet}` 属于废弃的 28 维历史产物**：正式重训前直接删除或由 `--train-omega` 覆盖即可，无需为其编写向后兼容降级分支。

---

## 五、执行模型改完后的强制验收清单（全部通过方可启动正式训练）

1. **零警告编译通过**：
   ```powershell
   dotnet build game/tools/decksearch/DeckSearch.csproj -c Release
   ```
2. **新增单元测试并跑通 `--self-test`**：
   - 在 `Stage1SelfTest.cs` 中补充以下 4 项回归断言：
     1. **结算期挂起抉择不崩溃**：构造 `runner.PreAction == null && runner.PendingChoice != null`（如 `DiscoverCard` 或谢幕曲/抽牌后抉择，候选 `>= 2`），用 `simulationBudget: 8` 的 `GumbelSearchPilot` 在空队列下调用 `AnswerPendingChoice`，断言零异常且输出合法；
     2. **多模式危局演练标签正确**：构造 5 血有土印面对 3 个 3/3 场攻打出《理光的证明》的演练夹具，断言演练采集选出的专家模式为清场模式而非模式 0，且 0 土印时 `EncodePendingChoice` 不会将土之秘术模式标为 `survivesNextTurn = +1.0`；
     3. **衍生物创造物重算与多信仰保底**：向对手 `AddedToDeckThisMatch` 放入已公开的衍生物创造物（`IsToken == true`），断言 `CloneDeterminized` 后 `artifacts_added_to_deck == 1`；在对手 `CrestArea` 放入 2 张未打出的不同 `IsFaith` 面板，断言决定化采样后对手暗牌区同时包含这 2 张信仰卡；
     4. **`EnsurePoolCompatibleWeightsEx` 空词表防护**：断言 `encoder == null` 且 `astBankPath` 卡数不匹配时不会触发 `ArgumentNullException`。
   - 运行 `./game/tools/decksearch/bin/Release/net10.0/DeckSearch.exe --self-test` 全部通过。
3. **跑通 `--stage3-test`（无需依赖旧模型权重，使用临时自生成词表与新初始化检查点）**：
   - 运行 `./game/tools/decksearch/bin/Release/net10.0/DeckSearch.exe --stage3-test`，确认 PyTorch <-> C# AVX2/FMA 最大绝对误差 `< 1e-4`、双端协议与批推理吞吐全部达标。
