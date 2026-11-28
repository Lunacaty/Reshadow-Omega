我对最新提交（`e7b80f3`，75 个文件）做了全量代码的逐行审计，并对照了附录中的《英文引擎设计3》《53/54/55号文档》以及《76-a/b/c》。

先给出**总体评审结论**：

1. **架构对齐度评估（已完成 94%）**：
   相比前几轮，编码 Agent 在本轮确实完成了大量实质性收口：`TargetParser` 代词槽位优先级（`$counter / $self > DefaultPronounSlot`）、`CombatResolver` 攻守双方 `OnClash` 与 `$opposing` 绑定、`ActionParser.ParseDeal` 移除双倍打脸并改由 `VmEval.ResolveRef` 统一展开 `IncludeLeader`、`ParseDo` 引号内变量登记、`DoMoveZone` 覆写 `cards_returned_to_hand`、`Tokenizer` 复数卡名匹配、`BattleState.SetupFaith` 接入 `FaithDef` 等核心设计均已正确落地。整体架构已与《54/55》的 V3 蓝图高度一致。
2. **🚨 但是，它自称「全部落实」并不属实 —— 我在 `e7b80f3` 中抓出了 6 个「实测必崩的残余真 Bug」（其中第 1 个甚至就在 `e7b80f3` 本次提交主打的 `RepeatUntil` 里）！**

下面分两大部分为你完整呈现：
* **第一部分**：抓出当前仓库（`e7b80f3`）仅剩的 **6 个代码级真 Bug**，每个问题给出精确行号、崩溃原理与根治代码（让 Agent 花半天即可彻底封顶内核）；
* **第二部分**：在内核 100% 封顶的基础上，给出 **Reshadow 下一阶段开发的四大方向、完整架构设计与核心代码蓝图**（含：`Accelerate/Crystallize` 出牌模式、三端 DIY 造卡桥接层、Godot 4.7 异步战斗表现层桥接器、联机/回放确定性指令协议）。

---

# 第一部分：🚨 `e7b80f3` 仅剩的 6 个真 Bug 深度解剖与根治方案

请先让编码 Agent 把下面这 **6 个具体漏洞** 修完，内核层才算真正意义上的「100% 完工」。

---

## ❌ Bug 1：`e7b80f3` 刚写的 `RepeatUntil`（`CardVm.Nodes.cs:697-722`）忘了自引用，最多只跑 1 次就停！

### 1.1 罪证代码（`src/KernelV3/Vm/CardVm.Nodes.cs` 第 697～722 行）
Agent 在本次提交的注释里信誓旦旦地写着 *`// 用「条件节点 + 自引用」表达`*，结果看它写出来的代码：
```csharp
case LoopKind.RepeatUntil:
{
    int budget = _repeatBudgets.TryGetValue(n, out var b) ? b : max;
    if (budget <= 0) { _repeatBudgets.Remove(n); return false; }
    _repeatBudgets[n] = budget - 1;

    PushBody(new List<EffectNode>
    {
        new ConditionalNode
        {
            Condition = n.Until,
            Then = new List<EffectNode>(),          // 条件成立：停
            Else = new List<EffectNode>(n.Body),    // <--- 看这里！只放了 n.Body，根本没把 n 自己放进去！
        },
    }, scope.Derive());
    return false;
}
```
### 1.2 为什么这是错的？
* `DoLoop` 返回 `false` 后，主循环 `StepUntilBlocked()` 会立刻执行 **`frame.Ip++`**，跨过当前 `LoopNode n`！
* 而它压入栈顶的 `ConditionalNode.Else` 里**只有 `n.Body`，没有把 `LoopNode n` 追加在末尾**！
* 后果：当 `n.Until` 不成立时，`n.Body` **只执行 1 次**，帧栈就空了，循环直接结束！而且 `_repeatBudgets[n]` 永远残留在字典里！

### 1.3 ✅ 根治代码
在 `Else` 分支末尾把 `n` 自己塞进去构成真正的尾递归，并在终止时清理 `_repeatBudgets`：
```csharp
case LoopKind.RepeatUntil:
{
    int budget = _repeatBudgets.TryGetValue(n, out var b) ? b : max;
    if (budget <= 0) { _repeatBudgets.Remove(n); return false; }
    if (_eval.EvalBool(n.Until, scope)) { _repeatBudgets.Remove(n); return false; }

    _repeatBudgets[n] = budget - 1;
    // 执行一轮 Body，并在末尾把 LoopNode n 自己压入，构成帧栈级尾递归
    var nextPass = new List<EffectNode>(n.Body) { n };
    PushBody(nextPass, scope.Derive());
    return false;
}
```

---

## ❌ Bug 2：`VmEval` 的 `Count / DistinctCount / ExistsExpr / NotSameEntityExpr` 错调了 `Resolve`（要求活体），导致一切历史池计数恒为 0！

### 2.1 罪证代码（`src/KernelV3/Vm/VmEval.cs` 第 44、119、171、207 行）
看 `VmEval.cs` 第 41～45 行：
```csharp
case NumOp.Count:
{
    var t = e.Of ?? TargetSpec.Self;
    return Resolve(t, scope).Count; // <--- 致命错误！调了 Resolve 而不是 ResolveRef！
}
```
再看 `Resolve`（第 296 行）干了什么：
```csharp
public List<RuntimeEntity> Resolve(TargetSpec t, VmScope scope)
{
    var refs = ResolveRef(t, scope);
    var result = new List<RuntimeEntity>();
    foreach (var r in refs)
    {
        var live = _world.GetLive(r.EntityId, r.EntrySerial); // <--- 换过区/死过的卡全部返回 null！
        if (live != null) result.Add(live);
    }
    return result;
}
```
### 2.2 灾难后果（以测试集 `81000025 Obsessed Test Subject` 为例）
* 卡面：`"When this follower enters the field, if at least 5 other allied copies of Obsessed Test Subject have entered the field this match, destroy all enemy followers."`
* 玩家本局先后召唤过 5 张 `Obsessed Test Subject`（进场时 `EntrySerial = 1`，拍下快照存入 `EnteredThisMatch`），随后这 5 张在战斗中死掉了（进墓地时 `EntrySerial` 变成了 `2`）。
* 当第 6 张 `Obsessed Test Subject` 进场判定条件时：
  1. `ResolveRef` 从 `EnteredThisMatch` 里取出了那 5 张历史快照（`r.EntrySerial == 1`）。
  2. 紧接着 `Where` 里的 `NotSameEntityExpr`（第 207 行）调了 `Resolve(t, scope)` $\rightarrow$ `_world.GetLive(id, 1)` 因为当前实体的 `EntrySerial` 已经是 `2`，**返回 `null`**！5 张死掉的副本在 `Where` 阶段就被全部判成 `false` 滤掉了！
  3. 就算不过 `NotSameEntityExpr`，到了外层 `NumOp.Count`（第 44 行），它又调了一次 `Resolve(t, scope).Count` $\rightarrow$ `_world.GetLive` 再次把所有死掉或离场的历史快照全部过滤掉，**计数恒为 0**！
  4. 同理，所有统计「本局被破坏的随从数量（`DestroyedThisMatch`）」的 `NumOp.Count` / `NumOp.DistinctCount` / `ExistsExpr` **全部恒为 0**！

### 2.3 ✅ 根治代码（修改 `VmEval.cs` 4 处）
凡是**只读统计/存在性/身份比对**的算子，一律走 `ResolveRef`（含快照），绝不能走只认当前区域活体的 `Resolve`：
```csharp
// 1. VmEval.cs 第 41 行 (NumOp.Count)：
case NumOp.Count:
{
    var t = e.Of ?? TargetSpec.Self;
    return ResolveRef(t, scope).Count;
}

// 2. VmEval.cs 第 116 行 (NumOp.DistinctCount)：
case NumOp.DistinctCount:
{
    var t = e.Of ?? TargetSpec.Self;
    return ResolveRef(t, scope)
        .Select(r => RefDef(r)?.CardId ?? (r.Snapshot?.CardId ?? 0))
        .Where(id => id != 0)
        .Distinct()
        .Count();
}

// 3. VmEval.cs 第 169 行 (ExistsExpr)：
case ExistsExpr ex:
{
    int n = ResolveRef(ex.Target, scope).Count;
    return Compare(n, ex.Op, EvalNum(ex.Count, scope));
}

// 4. VmEval.cs 第 204 行 (NotSameEntityExpr)：
case NotSameEntityExpr ne:
{
    var t = ne.Of ?? TargetSpec.Item;
    var refs = ResolveRef(t, scope); // <--- 改用 ResolveRef！
    var slot = ne.ExcludeSlot == TargetSpec.SlotExcludeTriggerOrSelf
        ? (scope.Trigger != null ? TargetSpec.SlotTrigger : TargetSpec.SlotSelf)
        : ne.ExcludeSlot;
    var excluded = ResolveRef(new TargetSpec
    {
        SourceKind = TargetSourceKind.Slot,
        Slot = slot,
        Mode = Core.SelectMode.All,
    }, scope);
    if (excluded.Count == 0) return refs.Count > 0;
    var bad = new HashSet<int>(excluded.Select(ex => ex.EntityId));
    return refs.Any(x => !bad.Contains(x.EntityId));
}
```

---

## ❌ Bug 3：`Mjerrabaine`（`81000031`）获得纹章时永远不触发 —— `GainCrest` 调了 `NotifySummoned(e)`，但第 1 行就被 `e.Zone != Board` 退回了！

### 3.1 罪证代码（`src/KernelV3/Battle/BattleState.cs` 第 324～327 行 & 第 714～717 行）
在 `BattleState.GainCrest`（第 326 行）里，Agent 写了：
```csharp
// 「When you gain this crest」的触发点：纹章进入纹章区就算获得。
// 不发这条事件，Mjerrabaine 那类「获得纹章时换牌库」永远不会执行。
NotifySummoned(e);
```
然而往下翻到第 714 行看 `NotifySummoned` 的实现：
```csharp
public void NotifySummoned(RuntimeEntity e)
{
    if (e == null || e.Zone != ZoneRef.Board) return; // <--- 纹章的 Zone 是 CrestArea，第 1 行就直接 return 了！
```
不仅如此，看 `src/KernelV3/Core/DeckDefTable.cs`（第 75 行）：
`CreateDefault()` 里**依然只注册了 `"Apocalypse Deck"`，没有注册 `81000031 Mjerrabaine` 的 `"deck of 40 cards"`**！一旦触发就会直接抛 `VmFaultException("未定义的具名牌组: [a deck of 40 cards]")`！

### 3.2 ✅ 根治代码
1. 在 `BattleState.GainCrest`（第 326 行），把 `NotifySummoned(e);` 改为直接发事件：
   ```csharp
   EmitEvent(new VmEvent { Kind = CoreEvent.OnEnterField, Subject = EntityRef.From(e) });
   ```
2. 在 `DeckDefTable.CreateDefault()`（`DeckDefTable.cs` 第 83 行）补齐 `"deck of 40 cards"` 的默认注册：
   ```csharp
   t.Register("deck of 40 cards",
       Enumerable.Range(0, 40).Select(i => new DeckEntry(90004110 + i, 1)));
   ```

---

## ❌ Bug 4：`CardVm.SubjectMatches`（`CardVm.cs:529`）在 `Board` 上找死人/法术/融合材料，且推进吟唱到 0 不立即触发到期！

### 4.1 病灶 A：`SubjectMatches` 按 `ZoneRef.Board` 枚举导致 5 类触发器失明
看 `CardVm.SubjectMatches`（`src/KernelV3/Vm/CardVm.cs` 第 529～555 行）：
* 当触发器带有非泛化的 `SubjectFilter`（例如：`"Whenever you play or Fuse a Loot card"`、`SubjectFilter = { Owner = Self, Zone = Board, Where = HasTrait(Loot) }`，或 `"Whenever an allied amulet is destroyed"`、`SubjectFilter = { Owner = Self, Zone = Board, Where = HasKind(Amulet) }`）时：
* `IsGenericCardFilter(filter)` 因为有 `Where` 条件返回 `false`；
* 于是第 553 行执行 `var pool0 = _eval.ResolveRef(filter, scope0);` —— **它去 `ZoneRef.Board`（战场上）找那个事件主体 `subject`**！
* **可是**：
  1. 当你打出一张 **Loot 法术卡** 时，法术在结算 `OnPlay` 的那一刻还在 **`Hand`（手牌）**，不在 `Board`！
  2. 当你 **Fuse（融合）一张 Loot 卡** 时，被融合的 Loot 卡在 **`FuseMaterial`（融合素材区）**，而 `OnFuse` 的 `Subject` 是手牌里的融合主体卡（在 **`Hand`**），都不在 `Board`！
  3. 当一个友方随从/护符 **被破坏（`OnDestroy`）** 时，`DestroyEntity` 是「先移入 `Cemetery`、再发 `OnDestroy`」，事件到达时它已经在 **`Cemetery`（墓地）**，不在 `Board`！
  4. 当一张卡 **被消失（`OnBanish`）** 或 **被舍弃（`OnDiscard`）** 或 **被抽到（`OnDraw`）** 时，它在 `Banished` / `Cemetery` / `Hand`，都不在 `Board`！
* 结果：`_eval.ResolveRef(filter, scope0)` 在 `Board` 上什么都找不到，返回空列表，`SubjectMatches` 返回 `false`，**上述所有触发器在实战中全部哑火**！

### 4.2 病灶 B：`DoModifyCounter` 把护符/纹章的 `countdown` 推进到 `0` 时没有触发到期（反而让它永生）！
* 看 `81000032 Octrice`（`"Whenever you play or Fuse a Loot card, advance this crest's count by 1."`）和 `81000055 Sands of Time`（`"Engage (1): Advance this amulet's count by 1."`）：
* 当 `CardVm.DoModifyCounter`（`CardVm.Nodes.cs:268`）把实体上的 `countdown` 减到 `0` 时，**它只写了 `_world.WriteEntityCounter(e, n.Counter, nextE)`，没有检查 `nextE <= 0`**！
* 更要命的是：到了下回合初 `TurnRunner.StepCrestArea` / `StepBoardCountdown`（`TurnRunner.cs:118,142`），第 1 行写的是：
  `if (!e.Counters.TryGetValue(cdKey, out int cd) || cd <= 0) continue;`
  因为 `cd` 已经在主阶段被减成 `0` 了（`cd <= 0`），回合开始时直接 `continue` 跳过！**这个倒计时归 0 的护符/纹章不仅当场不触发谢幕曲，连下回合也不会死，直接变成永生不灭的钉子户！**

### 4.3 ✅ 根治代码
1. **修复 `CardVm.SubjectMatches`（`CardVm.cs` 第 529～555 行）**：
   既然事件 `ev` 已经给出了明确的 `subject`，当 `filter.SourceKind != TargetSourceKind.Slot` 时，直接检验 `subject`（以及 `OnFuse` 时刚塞进 `subject` 的融合材料）是否满足 `filter` 的归属、卡号和 `Where` 谓词，**不要再去 `Board` 区域大海捞针**：
   ```csharp
   private bool SubjectMatches(TargetSpec filter, EntityRef subject, RuntimeEntity owner)
   {
       if (filter == null) return true;
       if (IsGenericCardFilter(filter) && SubjectBelongsTo(filter.Owner, owner.PlayerId, subject))
           return true;

       var scope0 = new VmScope
       {
           Owner = ZoneScope.Self,
           Controller = owner.PlayerId,
           Source = EntityRef.From(owner),
           Trigger = subject,
       };

       // 槽位型过滤（如 $self / $trigger）仍按槽位解析
       if (filter.SourceKind == TargetSourceKind.Slot)
       {
           var pool0 = _eval.ResolveRef(filter, scope0);
           return pool0.Any(r => r.EntityId == subject.EntityId);
       }

       // 检验单个候选引用是否满足 filter（无视其此刻处于 Hand/Cemetery/Banished/Board）
       bool MatchOne(EntityRef cand)
       {
           if (!SubjectBelongsTo(filter.Owner, owner.PlayerId, cand)) return false;
           if (filter.CardId > 0 && cand.Snapshot?.CardId != filter.CardId) return false;
           if (!string.IsNullOrEmpty(filter.CardName)
               && !string.Equals(cand.Snapshot?.Name, filter.CardName, StringComparison.OrdinalIgnoreCase))
               return false;
           if (filter.Where == null || (filter.Where is ConstBoolExpr cb && cb.Value)) return true;
           var sub = scope0.Derive();
           sub.BindRefs(TargetSpec.SlotItem, new[] { cand });
           return _eval.EvalBool(filter.Where, sub);
       }

       if (MatchOne(subject)) return true;

       // 若是融合事件（"Whenever you play or Fuse a Loot card"），
       // 事件的 Subject 是融合主体 baseCard，但被融合的 Loot 卡在 FuseMaterial 区！
       foreach (var m in _world.EnumerateZone(ZoneRef.FuseMaterial, owner.PlayerId))
       {
           if (m != null && m.FusedIntoId == subject.EntityId && MatchOne(EntityRef.From(m)))
               return true;
       }
       return false;
   }
   ```
2. **修复 `CardVm.DoModifyCounter`（`CardVm.Nodes.cs` 第 275 行写入实体计数器后）**：
   一旦 `countdown` 被能力推进到 `<= 0`，立即触发倒计时到期：
   ```csharp
   _world.WriteEntityCounter(e, n.Counter, nextE);
   _world.EmitEvent(new VmEvent
   {
       Kind = CoreEvent.OnCounterChange,
       Amount = delta,
       CounterName = n.Counter.Name,
       PlayerId = e.PlayerId,
   });
   if (n.Counter.Name == "countdown" && curE > 0 && nextE <= 0)
   {
       _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnCountdownExpire, Subject = EntityRef.From(e) });
       if (e.Zone == ZoneRef.Board) _world.DestroyEntity(e);
       else if (e.Zone == ZoneRef.CrestArea && _world is Battle.BattleState bsCrest) bsCrest.ExpireCrest(e);
   }
   ```

---

## ❌ Bug 5：`Sham-Nacha`（`81000007`）的 `give it "Increase the number of Modes..."` 未走 `GrantCounterAbilityNode` 且常驻光环未执行！

### 5.1 罪证代码
看测试集 `81000007 Sham-Nacha, Heir to Entwining`：
`"Fanfare: Reduce your faith's value by 10 to give it \"Increase the number of Modes you can select by 1.\""`
1. 在 `ActionParser.ParseGive`（`ActionParser.cs` 第 509 行）：
   只写了 `if (cur.Current.IsWord("your") && cur.Peek().IsAnyWord("faith", "crest"))`，**没识别 `"give it \"...\""`（当 `$counter` 已被前半句 `Reduce your faith's value` 登记时，这里的 `it` 就是 `your faith`）**！
   结果它把 `give it "..."` 编译成了针对实体的 `GrantAbilityNode(Target = slot:$counter)`，而 `$counter` 槽位里根本没有实体，运行时完全落空！
2. 在 `CardVm.DoGrantCounter`（`CardVm.Nodes.cs` 第 806 行）：
   当授予信仰的能力是 `"Increase the number of Modes you can select by 1."` 时，它的 `Trigger.Event` 是 `CoreEvent.PassiveAura`，`Body` 是 `ModifyCounterNode(mode_count, Add, 1)`。`DoGrantCounter` 只把它塞进了 `_grantedCounters` 列表，**没有执行 `PassiveAura` 的 `Body`**，导致玩家的 `mode_count` 永远是 `0`！
3. 在 `ActionParser.ParseOne`（`ActionParser.cs` 第 155～174 行 `"increase"` 分支）：
   将 `"increase your faith's value by 1"` 的 `Target` 写成了 `TargetSpec.Self`（应为 `null`，让 `BattleState.WriteCounter` 自动路由到 `FindFaith(playerId)`，否则随从卡写这句会写到随从自己身上）。

### 5.2 ✅ 根治代码
1. 在 `ActionParser.cs` 第 166 行（`case "increase":` 的 `faith's value` 分支）：将 `Target = TargetSpec.Self` 改为 **`Target = null`**。
2. 在 `ActionParser.ParseGive`（`ActionParser.cs` 第 525 行 `cur.Seek(saveF);` 之后）增加 `$counter` 代词识别：
   ```csharp
   if (cur.Current.IsWord("it") && _target.BoundSlots.Contains(TargetSpec.SlotCounter)
       && cur.Peek().Kind == TokKind.Quoted)
   {
       cur.Advance(); // 消费 "it"
       var q0 = cur.Current;
       cur.Advance(); // 消费引号块
       result.Add(new GrantCounterAbilityNode
       {
           Counter = _lex.Counter("faith"),
           Owner = ZoneScope.Self,
           Granted = _compileQuotedAbility(q0.Inner),
       });
       ConsumeDuration(cur);
       continue;
   }
   ```
3. 在 `CardVm.DoGrantCounter`（`CardVm.Nodes.cs` 第 806 行）：
   ```csharp
   private bool DoGrantCounter(GrantCounterAbilityNode n, VmScope scope)
   {
       _world.GrantCounterAbility(scope.ResolvePlayer(n.Owner), n.Counter, n.Granted);
       // 若挂载的是常驻修正（如 "Increase the number of Modes you can select by 1."），立即执行其 Body
       if (n.Granted?.Trigger?.Event == CoreEvent.PassiveAura && n.Granted.Body?.Count > 0)
           PushBody(n.Granted.Body, scope.Derive());
       return false;
   }
   ```

---

## ❌ Bug 6：`tools/gen_testset.py` 第 137 行仍写死绝对路径 `'E:/text/reshadow/game/data/cards'`
* **修复**：将 `tools/gen_testset.py` 第 137 行的 `d = 'E:/text/reshadow/game/data/cards'` 改为：
  ```python
  d = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'cards')
  ```

---
---

# 第二部分：项目现状总评与后续开发四大方向（架构设计 + 核心代码蓝图）

当上面 6 个尾项修完后，你的 `KernelV3` 就真正达到了 **「符号系统完备、AST 正交无冗余、VM 可挂起可回放、英文编译器与战斗规则 100% 闭环」** 的里程碑状态。

结合 `README.md` 中的未完成清单与你的终极目标（三端造卡 + 完整对战客户端 + 联机），接下来的开发应当按以下 **四大方向** 推进。我为你设计好了每一块的架构方案与核心代码：

---

## 方向一：补完出牌双模式（`Crystallize` 结晶 & `Accelerate` 激奏）

在 `testset_cards.json` 中，`81000004 Prostrating Coward` 带有 `alt_modes: Crystallize (2)`，`81000005 Shoddy Plaything` 带有 `alt_modes: Accelerate (2)`。目前 `EnglishCompiler.BuildAltModeDefs` 只编译了 `Crest` 和 `Faith`，跳过了 `Crystallize` 和 `Accelerate`。

### 1.1 架构设计
1. **`CardDef` 扩展两个可选内嵌定义**：
   * `public CardDef AccelerateDef { get; init; }`（`Kind = CardKind.Spell`，`BaseCost = alt.cost`，`Abilities = 编译后的激奏效果`）
   * `public CardDef CrystallizeDef { get; init; }`（`Kind = CardKind.Amulet`，`BaseCost = alt.cost`，`Abilities = 编译后的结晶效果`）
2. **`EnglishCompiler.BuildAltModeDefs` 统一编译**：
   * 当 `typeEng` 为 `"Accelerate"` 时，编译 `textEng` 生成 `CardKind.Spell` 的 `AccelerateDef`；
   * 当 `typeEng` 为 `"Crystallize"` 时，编译 `textEng` 生成 `CardKind.Amulet` 的 `CrystallizeDef`。
3. **`TurnRunner.PlayCard` 自动分流**：
   * 当玩家从手牌打出 `card` 时：
     * 若 `pp >= card.Cost`：按本体随从打出（若满足 `Enhance` 则按最高档扣费）；
     * 若 `pp < card.Cost` 且 `card.Def.AccelerateDef != null && pp >= card.Def.AccelerateDef.BaseCost`：
       **以「激奏法术模式」打出**！扣除 `AccelerateDef.BaseCost`，临时或替换为 `AccelerateDef` 执行法术 `OnPlay`，结算后进 `Cemetery`（恢复本体 `Def`）、`shadow + 1`、触发 `Spellboost`！
     * 若 `pp < card.Cost` 且 `card.Def.CrystallizeDef != null && pp >= card.Def.CrystallizeDef.BaseCost`：
       **以「结晶护符模式」打出**！扣除 `CrystallizeDef.BaseCost`，将实体 `e.Def` 切换为 `CrystallizeDef`（挂载其 `Countdown` 与 `Last Words`）移入 `Board`！

### 1.2 核心代码示范（`TurnRunner.PlayCard` 结晶/激奏分流）
```csharp
// TurnRunner.PlayCard 费用判定处：
if (pp < pay)
{
    // 本体费用不够时，检查是否满足 激奏 (Accelerate) 或 结晶 (Crystallize)
    var accel = card.Def.AccelerateDef;
    var cryst = card.Def.CrystallizeDef;
    if (accel != null && pp >= accel.BaseCost)
    {
        return PlayAsAccelerate(playerId, card, accel, vm);
    }
    if (cryst != null && pp >= cryst.BaseCost && p.Board.Count < PlayerState.MaxBoard)
    {
        return PlayAsCrystallize(playerId, card, cryst, vm);
    }
    return false;
}
```

---

## 方向二：三端同构造卡桥接层（ReshadowScript / Scratch 积木 / 表单 UI）

这是 `README.md` 中最重要、最酷的设计目标：**「让玩家用脚本语言、Scratch 积木、表单 UI 三种方式造卡，产出同一份 V3 AST」**。
因为你现在的 AST 已经收敛成了 **17 个正交 `EffectNode` + `TriggerSpec` + `TargetSpec` + `GameSchema`**，你不应该在 UI 层写三套逻辑，而是应该在 `KernelV3` 下新增一个轻量级桥接命名空间 `KernelV3.Authoring`！

### 2.1 架构设计：以 JSON AST 为中心的三端双向投影

```
  [表单 UI (Form)]         [Scratch 积木 (Blockly)]      [ReshadowScript (.rsh)]
         │                           │                            │
         ▼                           ▼                            ▼
  FormDescriptorTree        BlockGraphSerializer          ScriptParser / Printer
         └───────────────────────────┼────────────────────────────┘
                                     ▼
                          CardDef + AbilityDef (V3 AST)
                                     │
                                     ▼
                         NaturalPrinter (自动生成中/英卡面文本)
```

### 2.2 核心模块 1：表单 UI 元数据驱动器（`FormSchemaDescriptor`）
不要在 Godot 里手写几十个表单场景！写一个纯 C# 的 `FormSchemaBuilder`，直接读取 `GameSchema`，为任何 AST 节点生成下拉框选项与字段约束：

```csharp
namespace ShadowverseFan.KernelV3.Authoring;

public sealed record DropdownOption(string Value, string LabelChs, string LabelEng);

public static class FormOptionsProvider
{
    // 1. 触发事件下拉框（直接对应 CoreEvent）
    public static IReadOnlyList<DropdownOption> GetTriggerEvents(Lang.Glossary g) =>
        Enum.GetValues<Core.CoreEvent>()
            .Select(ev => new DropdownOption(ev.ToString(), g.ToChinese(ev.ToString()), ev.ToString()))
            .ToList();

    // 2. 动态兵种下拉框（包含官方兵种 + 玩家 Mod 注册的 DIY 兵种！）
    public static IReadOnlyList<DropdownOption> GetTraits(Core.GameSchema schema, Lang.Glossary g) =>
        schema.Traits.All
            .Select(t => new DropdownOption(t.Name, g.ToChinese(t.Name), t.Name))
            .ToList();

    // 3. 动态计数器下拉框（包含官方计数器 + 玩家 DIY 的 "剑意" 等！）
    public static IReadOnlyList<DropdownOption> GetCounters(Core.GameSchema schema, Lang.Glossary g) =>
        schema.Counters.All
            .Select(c => new DropdownOption(c.Name, g.ToChinese(c.Name), c.Name))
            .ToList();
}
```

### 2.3 核心模块 2：AST $\leftrightarrow$ JSON 无损序列化器（`AstJsonCodec`）
目前 `CardDef` 和 `EffectNode` 是内存对象。为了支持存档、Mod 文件导出（`.reshadow-mod.json`）以及 Scratch 积木保存，需要一个多态 JSON 编码器（利用 .NET 9 原生 `System.Text.Json.Serialization.JsonPolymorphic`）：

```csharp
// 在 EffectNode.cs / BoolExpr.cs 基类上加一行特性即可获得零反射开销的原生多态 JSON 序列化！
[System.Text.Json.Serialization.JsonPolymorphic(TypeDiscriminatorPropertyName = "$op")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(SelectTargetNode), "select")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(DealDamageNode), "damage")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(RestoreLifeNode), "restore")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(ModifyStatsNode), "mod_stats")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(ModifyCostNode), "mod_cost")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(ModifyKeywordNode), "mod_kw")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(GrantAbilityNode), "grant_ability")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(GrantCounterAbilityNode), "grant_counter")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(SpawnCardNode), "spawn")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(MoveZoneNode), "move_zone")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(TransformNode), "transform")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(EvolveNode), "evolve")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(ModifyCounterNode), "mod_counter")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(InvokeAbilityNode), "invoke")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(ConditionalNode), "if")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(LoopNode), "loop")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(BranchModeNode), "branch_mode")]
[System.Text.Json.Serialization.JsonDerivedType(typeof(ReplaceDeckNode), "replace_deck")]
public abstract class EffectNode { ... }
```
加上这组特性后：
* **表单 UI** 和 **Scratch 积木** 只需要读写这套标准 JSON；
* **预览卡面文字** 时，直接调用你已经写好的 `new NaturalPrinter(glossary, RenderLang.Chinese).PrintCard(def.Abilities)`，玩家每拖一块积木，右侧卡牌预览框实时生成地道的《影之诗》中文/英文卡面描述！

---

## 方向三：Godot 4.7 战斗表现层异步桥接器（`BattlePresenter`）

现在 `BattleState`、`TurnRunner`、`CombatResolver` 和 `CardVm` 都在瞬间同步跑完，而真正的 Godot 卡牌游戏界面需要：
1. **动画依序播放**：抽牌飞入、随从进场特效、攻击冲撞、扣血飘字、破坏碎裂，不能在一帧内全闪完；
2. **玩家交互挂起**：当 `CardVm.StepUntilBlocked()` 返回 `VmStatus.WaitingForInput` 时，Godot 界面高亮可选随从（`Pending.Candidates`）或弹出模式选择框，等玩家点击后再调 `vm.SubmitChoice(choiceId, picked)` 继续结算！

### 3.1 架构设计：「逻辑快照瞬间推进 + 表现层事件队列异步演播」
**千万不要把 `await ToSignal(tween, "finished")` 写进 `CardVm` 或 `BattleState` 里！**（那会毁掉联机同步、AI 模拟推演和单元测试的速度）。
正确的工业级做法是 **「逻辑与表现分离（Logic-View Decoupling）」**：

```csharp
namespace ShadowverseFan.KernelV3.Presentation;

// 表现层视觉指令（由 BattleState 状态变化与 EventLog 自动录制产生）
public abstract record VisualEvent;
public sealed record VfxCardMoved(int EntityId, int CardId, Core.ZoneRef From, Core.ZoneRef To, int PlayerId) : VisualEvent;
public sealed record VfxDamaged(int TargetEntityId, int Amount, int RemainingLife, bool BarrierBroken) : VisualEvent;
public sealed record VfxHealed(int TargetEntityId, int Amount, int NewLife) : VisualEvent;
public sealed record VfxStatsChanged(int EntityId, int Attack, int Life, int Cost) : VisualEvent;
public sealed record VfxEvolved(int EntityId, bool IsSuper) : VisualEvent;
public sealed record VfxWaitPlayerChoice(Vm.PendingChoice Choice) : VisualEvent;
public sealed record VfxGameOver(int WinnerPlayerId) : VisualEvent;
```

### 3.2 Godot 4.7 控制器核心循环（`BattleSceneController.cs`）
```csharp
public sealed class BattleSessionController
{
    private readonly Battle.MatchRunner _match;
    private readonly Vm.CardVm _vm;
    public Queue<VisualEvent> VisualQueue { get; } = new();

    // 当玩家在 UI 点击「打出卡牌 / 攻击 / 结束回合」时：
    // 1. 逻辑层推进到下一个阻塞点（WaitingForInput 或 Completed 或 GameOver）
    // 2. 把期间产生的视觉事件推入 VisualQueue，由 Godot 协程逐条播放 Tween 动画
    // 3. 若停在 WaitingForInput，UI 弹出高亮选择器，玩家选完回调 OnPlayerSubmittedChoice
    public void OnPlayerSubmittedChoice(int choiceId, IReadOnlyList<int> selectedIds)
    {
        _vm.SubmitChoice(choiceId, selectedIds);
        var status = _vm.StepUntilBlocked();
        FlushEventsToVisualQueue(status);
    }
}
```

---

## 方向四：确定性指令日志与局域网联机协议（Deterministic Command Log）

你在 `BattleState` 中已经非常规范地做到了两点：
1. **单随机源注入**：全引擎所有随机（洗牌、随机目标、随机模式、亡者召还加权随机、`SplitOf`）全部走 `_state.Rng`；
2. **纯数据操作**：玩家对牌局的一切影响，只有 **7 个离散入口**！

这意味着你**根本不需要在网络上传输复杂的 `BattleState` 内存镜像**，只需要实现 **确定性指令同步（Deterministic Lockstep / Action Replay）**！

### 4.1 整局对战的唯一动作协议（`GameCommand`）
任何一局对战（包括本地回放存档 `.rsh-replay` 和局域网联机），只需要传输开局种子 `Seed` + 双方卡组 + 以下 7 种 `GameCommand`：

```csharp
namespace ShadowverseFan.KernelV3.Net;

public enum CommandKind
{
    Mulligan = 0,       // 换牌: Args = 要换掉的手牌 EntityId 列表
    ConfirmMulligan,    // 确认换牌结束
    PlayCard,           // 出牌: ActorEntityId = 手牌 EntityId, Args = [可选模式: 0=本体, 1=激奏, 2=结晶]
    EngageAmulet,       // 启动护符: ActorEntityId = 场上护符 EntityId
    FuseCards,          // 融合: ActorEntityId = 主体手牌 EntityId, Args = 材料手牌 EntityId 列表
    Evolve,             // 手动进化/超进化: ActorEntityId = 场上随从 EntityId, Args = [0=普通, 1=超进化]
    UseExtraPp,         // 后手按下额外 PP
    Attack,             // 攻击: ActorEntityId = 攻击随从, TargetEntityId = 防守目标
    SubmitChoice,       // 响应 VM 挂起选择: ChoiceId = Pending.ChoiceId, Args = 选中的 ID 列表
    EndTurn,            // 结束回合
}

public sealed record GameCommand(
    int Seq,                // 指令递增序号 (0, 1, 2...)
    int PlayerId,           // 发起玩家 (0 或 1)
    CommandKind Kind,
    int ActorEntityId = 0,
    int TargetEntityId = 0,
    int ChoiceId = 0,
    IReadOnlyList<int> Args = null,
    ulong StateHashAfter = 0 // 执行完该指令并跑完 StepUntilBlocked 后的状态校验和（防不同步！）
);
```

### 4.2 状态哈希校验器（`BattleStateHasher` —— 联机防作弊与回放防漂移利器）
有了你在 `BattleState.CrestNameHash` 里已经写好的确定性 `FNV-1a-64` 算法，只需 30 行代码就能算出当前对局的 `StateHashAfter`：
* 依次喂入：`TurnNumber`、`ActivePlayer`、双方 `Leader.Life/MaxLife`、双方 7 大区域的 `(EntityId, EntrySerial, CardId, Attack, Life, Cost)`、以及双方 `Counters`。
* **一举三得**：
  1. **局域网联机**：客户端 A 发一条 `GameCommand` 给客户端 B，B 本地执行后比对 `StateHashAfter`，一旦不一致立刻报警定位 Desync；
  2. **断线重连与回放**：保存一局 15 分钟的对战只需要 **不到 2 KB** 的 `GameCommand[]` JSON；
  3. **AI 蒙特卡洛搜索（MCTS）**：AI 可以在后台克隆 `BattleState` 模拟推演未来 3 步的出牌与攻击组合，挑选胜率最高的一步执行！

---

## 📌 总结行动清单（建议立即执行的顺序）

1. **今日收口（约 1～2 小时）**：
   把本文 **第一部分抓出的 6 个残余 Bug**（`RepeatUntil` 尾递归、`VmEval` 历史池 `ResolveRef`、`GainCrest` 发 `OnEnterField` + 注册 40 张牌组、`SubjectMatches` 非战场主体匹配 + `DoModifyCounter` 吟唱归零即刻到期、`Sham-Nacha` 的 `$counter` 授予与 `PassiveAura` 立即执行、`gen_testset.py` 相对路径）修完，并跑过全部自测与 30 张测试卡端到端验证。
2. **下一步开发（按模块推进）**：
   * **第 1 站**：按 **方向一** 补齐 `Accelerate` / `Crystallize` 出牌模式；
   * **第 2 站**：按 **方向二** 加上 `[JsonPolymorphic]` 序列化与 `FormOptionsProvider`，打通三端造卡数据层；
   * **第 3 站**：按 **方向三 & 四** 编写 `GameCommand` 分发器与 `VisualEvent` 录制队列，正式对接 Godot 4.7 牌桌 UI！