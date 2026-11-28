这份文档是直接发给编码 Agent 的**《终极落地执行施工图（SOP）》**。

为了防止它像之前那样「东改一榔头、西打一补丁，改好一个弄坏三个」，我将前面三份回答的所有内容，拆解为 **5 个严格串行的施工阶段（5 个 Git Commit）**。

请直接把本文档连同前三个回答一起发给它，并要求它：**必须严格按 Phase 1 $\rightarrow$ Phase 5 的顺序执行，每完成一个 Phase 必须跑通对应的【验收门禁】，绝不允许跨阶段乱改！**

---

# 75 · Reshadow 编译器与《超凡世界》规则引擎 5 阶段根治施工手册

> **给编码 Agent 的最高指令**：
> 1. **严禁打孤立补丁**：不允许针对某一张卡的名字写特判，必须按本手册的架构方案成批解决问题。
> 2. **严格按 Phase 1 $\rightarrow$ 5 顺序推进**：每做完一个 Phase，运行编译与门禁测试，100% 通过后提交一个独立 Commit，再进入下一个 Phase。
> 3. **严禁吞异常与假兜底**：禁止写 `catch {}`、禁止返回 `UnitState.None` 充数、禁止把未识别的变量绑成 `Const(0)`。

---

## Phase 1：修好「眼睛」与「底层契约」（`Ast/` + `AstEnglishPrinter.cs`）

### 为什么必须第一步做？
目前 `AstEnglishPrinter.cs` 漏打印了触发器过滤条件、回合限制和属性归属（`e.Of`），导致 AST 里明明有数据，打印出来却是瞎的；同时 `TargetSpec` 的主战者定义和 `MoveZoneNode` 缺了关键字段。**先把眼睛擦亮、把 AST 字段补齐，后续改编译器才能立刻看到真实效果。**

### 具体修改清单

1. **`src/KernelV3/Core/Physics.cs`**：
   * 在 `UnitState` 枚举中新增：`HasFuse`（供 `"with Fuse"` 使用）。
   * 在 `CoreEvent` 枚举中区分手动进化头与泛用进化事件（或在 `TriggerSpec` 中增加 `public bool ManualEvolveOnly { get; init; }`，用于区分 `Evolve:` 冒号头与 `Whenever X evolves`）。

2. **`src/KernelV3/Ast/TargetSpec.cs`**：
   * 修改 `SelfLeader` 与 `OpponentLeader`（第 83～95 行）：
     * 将 `Zone = Core.ZoneRef.ExArea` 改为 **`Zone = Core.ZoneRef.Leader`**！
     * 将 `IncludeLeader = true` 改为 **`IncludeLeader = false`**！（`IncludeLeader = true` 仅用于 `"all enemies"` 这类「随从 + 额外包含主战者」的目标；主战者自身目标绝不能设 `IncludeLeader = true`，否则 `ParseDeal` 会打两次脸！）。

3. **`src/KernelV3/Ast/EffectNode.cs`**：
   * 在 `MoveZoneNode`（第 172 行）中补回字段：`public bool IsDestroy { get; init; }`（区分 `Destroy` 破坏进墓场 与 `Discard` 弃牌进墓场）。

4. **`src/KernelV3/Lang/AstEnglishPrinter.cs`（补齐 4 处打印盲区）**：
   * **`PrintAbility`（第 29 行）**：在 `sb.Append(TriggerWord(a.Trigger));` 后面，必须把 `a.Trigger` 的限定字段打印出来：
     * 若 `ActiveZone != ActiveZoneScope.Board`，追加 `" zone=" + a.Trigger.ActiveZone`；
     * 若 `DuringTurn != TurnOwnerScope.Any`，追加 `" turn=" + a.Trigger.DuringTurn`；
     * 若 `MaxTriggersPerTurn > 0`，追加 `" max=" + a.Trigger.MaxTriggersPerTurn`；
     * 若 `SubjectFilter != null`，追加 `" on(" + PrintTarget(a.Trigger.SubjectFilter) + ")"`；
     * 若 `SecondaryFilter != null`，追加 `" vs(" + PrintTarget(a.Trigger.SecondaryFilter) + ")"`。
   * **`PrintNum`（第 188 行）**：将 `NumOp.Property => "prop:" + e.Stat` 改为：
     `NumOp.Property => "prop:" + e.Stat + (e.Of != null ? "(" + PrintTarget(e.Of) + ")" : "")`。
   * **`PrintNode`（第 96、147 行）**：
     * `ModifyStatsNode`：当 `m.Op == StatModOp.Swap` 时，打印 `"modifystats Swap to " + PrintTarget(m.Target)`（不要打印假的 `0/0`）。
     * 增加 `case GrantCounterAbilityNode gc:` 分支，打印 `"grant to counter:" + gc.Counter.Name + " \"" + PrintAbility(gc.Granted) + "\""`。
   * **`PrintTarget`（第 161 行）**：当 `t.SourceKind == TargetSourceKind.CardId` 且 `t.Zone != ZoneRef.Board` 时，一并打印出 `t.Owner` 和 `t.Zone`。

### ✅ Phase 1 验收门禁
* `dotnet build` 0 错误、0 警告。
* 重新跑《74号文档》的代表卡打印：**E31（比较双侧同源）**、**E32（比较无 Of）**、**E13（节点未渲染）**、**E8（swap 0/0）**、**E3（回合限制不显示）** 立即消失！

---

## Phase 2：修好编译器「分段与句群骨架」（`EnglishCompiler.cs` + `PrefixParser.cs`）

### 为什么第二步做这个？
《74号文档》里最多的错误（E15、E21、E12、E18、E26、E29、E5、E25，共 50+ 张卡）全是因为 `Preprocess` 把 `\n` 抹成了空格，且 `CompileSegment` 按句号 `.` 把同一个能力头后面的句子拆成了独立的 `OnPlay`（入场曲）。

### 具体修改清单

1. **`EnglishCompiler.Preprocess`（第 122～133 行）**：
   * 先将 `<ridx=\d+>` 和 `</ridx>` 替换为空格（让模式选项紧跟引导句在同一段内）；
   * **将 `\n` 和 `<hr>` 统一替换为段落边界符 `\u0001`**！（绝对禁止把 `\n` 替换成空格！因为卡面上的 `Countdown (2)\nWhenever...`、`Fuse: X\nDraw a card.`、`Ward\nDuring your turn...` 都是靠 `\n` 分隔不同能力的！）。

2. **`EnglishCompiler.CompileSegment`（第 153～380 行）**：
   * 在遍历同一个段落内的 `sentences`（由句号 `.` 切分出的多个句子）时，维护一个局部变量 `AbilityDef currentAbility = null;` 和段级监听区 `ActiveZoneScope segmentZone = ActiveZoneScope.Board;`（遇到 `"Activates in hand"` 设为 `Hand`，`"Activates in deck"` 设为 `Deck`）。
   * 当解析第 `si` 个句子时：
     * 若该句是纯关键词（如 `Ward`）或 `Countdown (N)`，生成独立的 `PassiveAura` 能力，**不设为 `currentAbility`**；
     * 若该句通过 `_prefixes.ParseAll(c, hb)` 解析后，**没有显式声明新的触发事件（`!hb.EventExplicit`）且没有新的代价头（`hb.Costs.Count == 0`），并且 `currentAbility != null`**：
       * 说明它是前一句（如 `Engage: Destroy this card.` 或 `Evolve: ...` 或 `On Spellboost: ...`）的**后续动作句**（如 `Select an allied follower and give it Rush.`）！
       * 直接把本句解析出的 `EffectNode`（若有句首 `If` 条件则包一层 `ConditionalNode`）**追加到 `currentAbility.Body` 中**，绝不新建一条默认 `OnPlay` 的能力！
     * 否则，新建一条 `AbilityDef` 并赋给 `currentAbility`。

3. **`EnglishCompiler.CompileQuotedAbility`（第 70～116 行）与 `ActionParser.TryParseSingleGrant`**：
   * 在 `CompileQuotedAbility` 中，调完 `_prefixes.ParseAll(cur2, hb2)` 后，加上：
     `if (!hb2.EventExplicit) hb2.Event = CoreEvent.PassiveAura;`（**严禁讓引号内无触发头的能力默认成 `OnPlay / fanfare`**！）。
   * 在 `ActionParser.TryParseSingleGrant` 处理 `TokKind.Quoted` 时：如果 `granted.Trigger.Event == CoreEvent.PassiveAura` 且 `granted.Body` 全是 `ModifyKeywordNode`，直接将这些 `ModifyKeywordNode` 的 `Target` 设为被授予的目标 `t` 并返回（不包 `GrantAbilityNode`），使外层的 `until the end of your opponent's turn` 能直接赋给 `ModifyKeywordNode.Duration`！
   * 在 `ActionParser.ParseOne` 的 `"can't" / "cannot"` 分支（第 275 行），加上：`if (j.Contains("be played")) kw = "cannot_be_played";`，且当独立成句的 `Can't ...` 没有能力头时，在 `CompileSegment` 中将其 `Trigger.Event` 设为 `CoreEvent.PassiveAura`！

### ✅ Phase 2 验收门禁
* 跑代表卡验证：**E15（Adventurers' Guild 10002210）**、**E21 & E12（Wild Profusion 10011210）**、**E18（Garden's Allure 10213310）**、**E29（Leisurely Attendant 11032110）**、**E5（Yurius 引号内 fanfare）**、**E25（Gear of Ambition 90071210）** 全部修复通过！

---

## Phase 3：修好编译器「目标、代词、变量与模式缝合」（清空《74号》全部 32 类错误）

### 具体修改清单

1. **修复 `TargetParser.cs` 与 `ActionParser.cs` 的目标与代词问题（消灭 E4、E6、E7、E14、E16、E17、E19、E30）**：
   * **E17（敌我反转）**：在 `TargetParser.cs` 第 467 行（`enemies` 分支）和第 474 行（`allies` 分支），补上 **`ownerSet = true;`**！
   * **E6（双重打脸）**：在 `ActionParser.ParseDeal`（第 321 行），将 `if (target.IncludeLeader)` 改为 **`if (target.IncludeLeader && target.Zone != ZoneRef.Leader)`**！
   * **E19（Random 退化为 Choose）**：在 `ActionParser.ParseMove`（第 733～753 行），**彻底删掉手写的 `forcedCount` 和 `forcedRandom` 预解析与覆盖代码**，直接让 `_target.TryParse(cur)` 解析 `"6 other random followers"`！並设置 `IsDestroy = (verb == "destroy")`。
   * **E16（Reanimate 弹窗选择）**：在 `ActionParser.ParseReanimate`（第 1049 行），将 `Mode = SelectMode.Choose` 改为 **`Mode = SelectMode.Random, Sort = SortKey.Cost, SortDescending = true`**，并在 `Where` 中加上 `HasKindExpr(CardKind.Follower)`！
   * **E7（cost 属性被偷吃）**：在 `TargetParser.cs` 第 160 行（`its / their` 分支），**删掉 `cur.TryMatchAnyWord("defense", "attack", "cost", "life");`**！在 `ConditionCompiler.TryParseGenericComparison` 中读取属性名（`cost` $\rightarrow$ `StatKey.Cost`，`attack` $\rightarrow$ `StatKey.Attack`，`defense` $\rightarrow$ `StatKey.Life`）。
   * **E4（触发能力内代词 `it` 指代错位）**：在 `TargetParser` 增加属性 `public string DefaultPronounSlot { get; set; } = TargetSpec.SlotSelected;`。当 `EnglishCompiler` 编译 `When / Whenever` 触发的能力（`hb.SubjectFilter != null`）时，初始将 `DefaultPronounSlot` 设为 **`TargetSpec.SlotTrigger`**；一旦能力内解析过 `Select` 动作，再切回 `TargetSpec.SlotSelected`！
   * **E14（`with Fuse`）**：`TargetParser.cs` 第 565 行改为 `wheres.Add(new HasStateExpr { State = UnitState.HasFuse, Of = TargetSpec.Item });`。

2. **修复变量 `X` 的引号穿透与初值（消灭 E20、E28）**：
   * **E20（引号内 `X is ...` 失效）**：在 `ActionParser.ParseDo`（第 1072 行）和 `CompileQuotedAbility`（第 84 行）中，遇到 `IsVariableDecl(sentBuf)` 时，**先调用 `_compiler.TryBindVariableDeclaration(sentBuf)`** 再剔除！且 `ParseDo` 必须把 `VariableResolver` 传给 `inner`（或直接用 `this.ParseSequence`）。在 `BuildVariableExpr` 中，遇到 `"cards you returned / discarded"` 或 `"amulets destroyed by this ability"`，返回 `NumExpr.CountOf(TargetSpec.Created)`。在 `ConditionCompiler` 中，遇到 `"cards with the same cost in your hand"`，返回 `new NumExpr { Op = NumOp.MaxGroupSize, Of = TargetSpec.InZone(ZoneRef.Hand, ZoneScope.Self) } >= N`！
   * **E28（`X starts at N` 初值丢失）**：在 `TryBindVariableDeclaration` 中，遇到 `X starts at N` 时，不要把 `_variableBindings["X"]` 绑成常数 `N`（否则动态增减失效），而是生成一个 `[PassiveAura] ModifyCounterNode(Counter = X, Op = Set, Delta = Const(N), Target = Self)` 放进结果能力列表，且保持 `X` 引用 `NumExpr.Ctr(Counter("X"), Self)`！

3. **修复模式（Mode）、元模式（MetaMode）、`Instead` 与分支表（消灭 E9、E10、E22、E24）**：
   * **E10（`Give this follower 3 random abilities from the following`）**：在 `EnglishCompiler` 中扩展 `ExtractModePick`，识别 `"give <Target> N random abilities from the following"`，提取出 `modeKind = ModeDispatchKind.Random`、`modePick = N`、`modeGrantTarget = Target`，不再让 `ParseGive` 提前吐出空壳 `BranchModeNode`！
   * **E24（`Slice of Domesticity` 元模式在前）**：在 `MetaModeWeaver.Weave` 中，当遇到 `IsMetaMode(cur)` 时，如果往前（`result` 中）找不到 `BranchModeNode`，则**往后在 `abilities` 中找紧邻的下一个含 `BranchModeNode` 的能力**并与之合并！
   * **E9（`Summon 2 instead` 丢卡名）**：在 `ActionParser.ParseSpawnCore` 分支 2d（第 643 行）生成 `SpawnCardNode(CopyOfPrevious)` 时，同时追加 `new MacroNode { Macro = _lex.Macro("instead_marker") }`；在 `InsteadWeaver.Merge` 中，若 `thenBody` 含 `CopyOfPrevious`，将 `prev.Body` 中 `SpawnCardNode` 的 `CardId` 和 `CardName` 复制过来！
   * **E22（`Striker Artifact` 分支表）**：在 `ParseFuseSwitchTable` 中，将 `1: A 2: B 3 or more: C` 编译为基于 `ctr:fuse_cost` 的嵌套 `ConditionalNode`（里面是 `TransformNode(Self, IntoCardName)`），并合并入前一条 `OnFuse` 能力！

4. **修复剩余 6 个单点映射（消灭 E1、E2、E11、E23、E26、E27）**：
   * **E1**：`ConditionCompiler` 第 581 行 `attacking a follower` $\rightarrow$ `new HasKindExpr { Kind = CardKind.Follower, Of = new TargetSpec { SourceKind = TargetSourceKind.Slot, Slot = TargetSpec.SlotOpposing } }`。
   * **E2**：`PrefixParser` 第 292 行 `skybound_art` $\rightarrow$ `ctr:skybound_gauge >= 10`；`super_skybound_art` $\rightarrow$ `ctr:skybound_gauge >= 15`。
   * **E11**：`ActionParser.ParseHalve` 区分 `cost` 与 `max defense`（后者生成 `ModifyStatsNode` 将 `Life` 设为 `MaxLife / 2`）。
   * **E23**：`ActionParser.ParseAdvanceOrDelay` 返回的 `ModifyCounterNode` 补上 `Target = target`。
   * **E26**：`PrefixParser.TryConsumeFusePrefix` 遇到 `When you've Fused both...` 时，向 `b.Condition` 添加 `ctr:fuse_count >= 2`。
   * **E27**：`ActionParser.ParseFully` 生成 `ModifyCounterNode { Counter = pp, Op = CounterOp.Set, Delta = NumExpr.Ctr(_lex.Counter("max_pp")) }`。

### ✅ Phase 3 验收门禁
* 对全量 982 张卡运行编译器与《74号文档》的审计脚本：**《74号文档》中的 32 类错误（127 张卡）必须全部清零（0 错误）！**

---

## Phase 4：打通 `Vm/` 与 `Battle/` 的统一物理管线（消除规则割裂）

### 为什么第四步做这个？
现在编译器产出的 AST 已经 100% 准确了，接下来必须把 `CardVm` 里的「私刑扣血」和「私刑移墓地」全部统一收归到 `BattleState` 的官方规则管线中。

### 具体修改清单

1. **在 `IVmWorld.cs` 接口中增加两个核心规则方法**：
   * `int ApplyDamage(RuntimeEntity target, int amount, bool isAbility);`
   * `void DestroyEntity(RuntimeEntity e, bool byAbility = true);`

2. **在 `BattleState.cs` 中实现统一规则**：
   * **`CreateEntity`（第 129 行）**：创建实体时，遍历 `def.InnateKeywords`、`def.InnateCounters` 以及 `def.Abilities` 中所有 `Trigger.Event == CoreEvent.PassiveAura` 的初始 `ModifyKeywordNode` / `ModifyCounterNode`，**把常驻关键词（`Ward`, `Storm`, `Rush` 等）和初始计数器（`Countdown`, `X`）真正写入 `e.Keywords` 和 `e.Counters` 中**！
   * **`PlaceInZone`（第 156 行，修复区域满员溢出铁律）**：
     * `zone == ZoneRef.Board` 且满 5 张：直接从游戏移除/进 `Banished`（**绝不能进 `Cemetery`，不加 `shadow`**）！
     * `zone == ZoneRef.Hand` 且满 9 张：进 `Cemetery`，且**必须执行 `shadow + 1`**（但**不进** `DestroyedThisMatch`，不触发 `OnDiscard` 和 `OnDestroy`）！
     * `zone == ZoneRef.CrestArea`：若已满 5 个，**或者 `p.CrestArea` 中已存在同名 `Crest`（非 `Faith`）**，直接 `return` 忽略！
   * **`DestroyEntity(RuntimeEntity e, bool byAbility = true)`**：
     * 若 `byAbility == true`（能力破坏或必杀 `Bane`）：检查 `if (e.Keywords.Contains(Schema.Keyword("cannot_destroy"))) return;` 以及 `if (e.IsSuperEvolved && e.PlayerId == ActivePlayer) return;`（**超进化随从在自己回合免疫能力破坏**）！
   * **`ApplyDamage`**：将 `CombatResolver.ApplyDamage` 移入 `BattleState.ApplyDamage`（依次检查：超进化我方回合免伤变 0 $\rightarrow$ `+ damage_taken_bonus` $\rightarrow$ `Min(damage_cap)` $\rightarrow$ `Barrier` 破盾变 0 $\rightarrow$ 扣减 `Life` 并向 VM 入队 `OnDamaged`）。

3. **在 `CardVm.Nodes.cs` 中接入统一管线**：
   * **`DoDamage`**：删掉私自 `t.Life -= amount;` 的 `ApplyDamage`，改为调用 `_world.ApplyDamage(t, amount, n.IsAbility)`！
   * **`DoMoveZone`**：
     * 当 `n.IsDestroy && t.Zone == ZoneRef.Board` 时，调用 **`_world.DestroyEntity(t, byAbility: true)`**！
     * 当 `t.Zone == ZoneRef.Hand && n.ToZone == ZoneRef.Cemetery`（即 `Discard` 舍弃手牌）时，调用 `_world.MoveEntity`，令主人 `shadow + 1`，并入队 `CoreEvent.OnDiscard`！
     * 当 `t.Zone == ZoneRef.Board && n.ToZone == ZoneRef.Hand`（即回手）时，重置 `t` 的属性、伤害、进化状态与临时 Buff 为 `Def` 的初始印刷值！
     * 当 `n.ToZone == ZoneRef.Banished` 时，调用 `_world.BanishEntity(t)`（并入队 `CoreEvent.OnBanish`）！
   * **`ResolveOrBlock` / `VmEval.ResolveRef`（目标选择保护）**：
     * 当 `spec.Mode == SelectMode.Choose` 时，过滤掉满足 `e.PlayerId != scope.Controller` 且持有 **`Aura`（灵气）** 或 **`Ambush`（潜行）** 的敌方随从！（敌方能力不能点选灵气和潜行随从）。

### ✅ Phase 4 验收门禁
* 编写并跑通 5 项管线自测：
  1. 法术 `Deal 3 damage` 打在带 `Barrier` 的随从上，伤害为 0 且 `Barrier` 消失；
  2. 法术 `Destroy an enemy follower` 打在自己回合的超进化随从上，随从不死；打在普通随从上，随从进墓地、`shadow + 1`、记入 `DestroyedThisMatch` 且触发 `Last Words`；
  3. 打出带 `Ward` 和 `Countdown (2)` 的卡，场上实体的 `Keywords` 含有 `ward`、`Counters` 含有 `countdown = 2`；
  4. 敌方带 `Aura` 的随从无法被我方 `Select an enemy follower` 选中，但可以被我方随从攻击；
  5. 满场 5 随从时召唤第 6 个随从，第 6 个随从不进墓地、`shadow` 不变。

---

## Phase 5：对齐《影之诗：超凡世界》完整对局状态机（`TurnRunner.cs` + `CombatResolver.cs`）

### 具体修改清单

1. **`TurnRunner.StartTurn`（严格对齐 8 步顺序）**：
   * **删掉第 81 行错误的 `if (!isFirstTurnOfFirstPlayer)`** —— 先手第 1 回合也必须在第 8 步抽 1 张牌！
   * 在第 1 步涨费时，给当前玩家手牌中所有卡牌的 `skybound_gauge` 计数器 `+1`。
   * 调整顺序：先执行纹章/护符倒计时与 `TurnStart` 事件并调 `vm.StepUntilBlocked()` 清空队列（第 2～7 步），**最后（第 8 步）才调用 `_state.DrawCards(playerId, 1)`**！

2. **补齐后手【额外能量点 `UseExtraPp`】、【护符启动 `EngageAmulet`】与【手牌融合 `FuseCards`】**：
   * 在 `PlayerState` 增加 `UsedEarlyExtraPp`（1～5 回合）和 `UsedLateExtraPp`（6+ 回合），在 `TurnRunner` 实现 `UseExtraPp(int playerId)`（仅 `playerId == 1` 可用，当回合 `pp + 1`，不改 `max_pp`）。
   * 在 `TurnRunner` 实现 `EngageAmulet(int playerId, RuntimeEntity amulet, CardVm vm)`（每回合每护符限 1 次，扣除 `Engage (N)` 的 `pp`，触发 `OnEngage`）。
   * 在 `TurnRunner` 实现 `FuseCards(int playerId, RuntimeEntity baseCard, IReadOnlyList<RuntimeEntity> materials, CardVm vm)`（每回合每卡限 1 次，移除材料卡，累加 `fuse_count` 与 `fuse_cost`，触发 `OnFuse`）。

3. **修复 `TurnRunner.PlayCard` 的【爆能强化 `Enhance`】与【连击/协作】时序**：
   * 出牌扣费前，检查该卡是否有满足 `pp >= N` 的 `Enhance (N)`；若有，**强制扣除 `N` 点 `pp`**（而非 `card.Cost`），并将实际支付的 `paidPp` 存入作用域，供 `Enhance` 分支判断！
   * 若打出的是**法术卡（`Spell`）**，且其能力要求 `Select` 目标而场上无合法候选目标，直接返回 `false` 禁止打出！
   * 出牌时先令 `combo + 1`；随从入场触发完 `OnPlay` 后令 `rally + 1`；法术打出时令手牌 `spellboost + 1` 并触发 `OnSpellboost`。

4. **严格区分「手动进化」与「效果自动进化」（`TurnRunner.Evolve` vs `CardVm.DoEvolve`）**：
   * **`TurnRunner.Evolve`（手动花费 EP/SEP）**：
     * 普通进化：`+2/+2`，设 `IsEvolved = true`，手牌 `skybound_gauge + 1`，`evolve_count + 1`，入队 `OnEvolve`。
     * 超进化：`+3/+3`，设 `IsSuperEvolved = true` 且 `IsEvolved = true`，手牌 `skybound_gauge + 1`，`evolve_count + 1`，**同时入队 `OnEvolve` 和 `OnSuperEvolve` 两个事件**！
   * **`CardVm.DoEvolve`（卡牌效果自动进化）**：
     * 同样加 `+2/+2`（超进化 `+3/+3`）、设 `IsEvolved = true`、加 `evolve_count` 和手牌 `skybound_gauge`，但**只触发 `When/Whenever ... evolves` 监听能力，不触发 `Evolve:` / `Super-Evolve:` 手动冒号头能力**！

5. **修复 `CombatResolver.cs` 的 4 处战斗规则**：
   * **`CanAttack`**：
     * **删掉第 59 行的 `if (Has(defender, "aura")) return false;`**（灵气随从可以被随从正常攻击！）；
     * 在第 66 行筛选敌方有效守护（`guards`）时，改为：`Where(e => Has(e, "ward") && !Has(e, "ambush") && !Has(e, "intimidate"))`（同时持有潜行或威慑时，守护失效！）。
   * **`ExecuteCombat`**：
     * 攻击宣言时立即移除攻击者的 `ambush`（潜行：`attacker.Keywords.Remove(_schema.Keyword("ambush"))`）；
     * 攻击随从时先结算攻方 `OnAttack` / `OnClash`，若防守随从此时已被能力破坏且攻方是超进化随从，立即对敌方主战者造成 1 点溢出伤害并中止后续交战；
     * 只有攻击方主动攻击造成的实际伤害 $>0$ 才触发 `ApplyDrain`（防守方反击不触发 `Drain`）；
     * 第 10 步超进化交战击杀敌方随从的 **1 点主战者溢出伤害，必须在第 9 步 `DestroyEntity` 之后、第 11 步执行死去随从的 `OnDestroy`（谢幕曲）之前立即结算**！

6. **补齐【土之印 `Earth Sigil`】、【线索 `Clue`】堆叠与【亡者召还 `Reanimate`】加权随机**：
   * `Earth Sigil` 护符进场时合并场上已有友方 `Earth Sigil` 层数；`CostExecutor` 执行 `Earth Rite (N)` 时检查并扣减 `earth_sigil` 层数（归 0 破坏），触发 `Whenever you perform Earth Rite`。
   * `Clue` 护符进场时，将场上已有的友方 `Clue` 护符执行 **`BanishEntity`（触发其 `OnBanish` 消失时能力）** 并累加层数。
   * `Reanimate (N)` 在 `VmEval.ResolveRef` 中：从 `DestroyedThisMatch` 筛选 `Kind == Follower && BaseCost <= N`，取其中**最高 `BaseCost` 的那一组**随机抽 1 个召唤，并给召唤出的实体加上 `_schema.Trait("Departed")`！

### ✅ Phase 5 最终验收门禁
* 全部旧有 VM 自测 + 新增《超凡世界》规则自测 100% 通过；
* 全卡池 982 张卡编译 0 报错，《74号文档》32 类语义错误 0 残留！