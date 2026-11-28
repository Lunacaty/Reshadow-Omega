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
