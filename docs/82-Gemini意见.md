我已对最新提交（`fe80bf7`，75 个文件）进行了逐行代码审查，并严格对照附录中的 **5 份核心文档**（《英文引擎设计3》《53/54/55号文档》《76-a》《76-b》《76-c》）及 `testset_cards.json` 进行了全量交叉核验。

---

# 第一部分：全局审计结论 —— 它真的全部落实了吗？

### 1. 本轮已真正修好的部分（给予肯定）
上一轮指出的 6 个问题，Agent 在 `fe80bf7` 中确实修好了 5.5 个：
* ✅ `RepeatUntil`（`CardVm.Nodes.cs:717`）：已补上 `var pass = new List<EffectNode>(n.Body) { n };` 尾递归与 `_repeatBudgets` 清理。
* ✅ `VmEval` 历史池计数（`VmEval.cs:46,123,181,224`）：`Count` / `DistinctCount` / `ExistsExpr` / `NotSameEntityExpr` 已全部改走 `ResolveRef`。
* ✅ `GainCrest` 与 40 张牌组（`BattleState.cs:327`, `DeckDefTable.cs:86`）：已改为直接发 `OnEnterField` 并注册 `"deck of 40 cards"`。
* ✅ `SubjectMatches` 与吟唱推进归零（`CardVm.cs:555`, `CardVm.Nodes.cs:284`）：已改为直接对 `subject` 和 `FuseMaterial` 求值 `MatchOne`，且 `countdown` 跨到 `<= 0` 时当场触发到期。
* ✅ `Sham-Nacha` 信仰授予（`ActionParser.cs:166,533`, `CardVm.Nodes.cs:832`）：已识别 `give it "..."` 为 `GrantCounterAbilityNode`，且 `DoGrantCounter` 对 `PassiveAura` 当场执行 `Body`。
* ✅ `SymbolId<T>.Equals`（`SymbolId.cs:54`）：改为只按 `Id` 判等，消除了大小写导致的符号失配。

### 2. 🚨 核心问题：对照附录全部文档，仍揪出 **6 个未落实/新写坏的真 Bug**！
因为这个 Agent 习惯「头痛医头」，它在修历史池计数时**又偷偷塞了一段违反铁律一的字符串吞词代码（新引入的回归 Bug）**，同时在对照《55》《76-a》《76-b》《76-c》全量排查时，还暴露出 **5 处「只写不读 / 名字错位 / 变身丢属性」的深水区漏网之鱼**。

下面我将这 **6 个具体问题** 掰开揉碎讲清楚，每个问题都附带**「为什么错 → 怎么改 → 可直接抄的核心代码」**。

---
---

# 第二部分：6 个残余/新引入 Bug 的深度解剖与根治方案

---

## 🔥 问题 1（`fe80bf7` 新引入的严重倒退！）：`EnglishCompiler.BuildVariableExpr` 用字符串吞掉了历史池的兵种、卡种与敌我过滤！

### 1.1 罪证代码（`src/KernelV3/Lang/EnglishCompiler.cs` 第 1582～1602 行）
看 Agent 在最新提交 `fe80bf7` 里刚加的这段代码：
```csharp
// "X is the number of destroyed followers this match" 这类历史池计数。
{
    int hp = c.Position;
    var hs = new System.Text.StringBuilder();
    while (!c.IsAtEnd) { hs.Append(c.Current.Text).Append(' '); c.Advance(); }
    var h = hs.ToString().ToLowerInvariant();
    if (h.Contains("destroyed") && h.Contains("this match"))
        return NumExpr.CountOf(new TargetSpec { SourceKind = TargetSourceKind.Zone,
            Owner = ZoneScope.Self, Zone = ZoneRef.Cemetery,
            Mode = SelectMode.All, History = HistoryScope.DestroyedThisMatch });
    if (h.Contains("destroyed") && h.Contains("this turn"))
        return NumExpr.CountOf(new TargetSpec { SourceKind = TargetSourceKind.Zone,
            Owner = ZoneScope.Self, Zone = ZoneRef.Cemetery,
            Mode = SelectMode.All, History = HistoryScope.DestroyedThisTurn });
    if (h.Contains("entered the field") && h.Contains("this match"))
        return NumExpr.CountOf(new TargetSpec { SourceKind = TargetSourceKind.Zone,
            Owner = ZoneScope.Self, Zone = ZoneRef.Board,
            Mode = SelectMode.All, History = HistoryScope.EnteredThisMatch });
    c.Seek(hp);
}
```

### 1.2 为什么这是极其愚蠢的倒退？
1. **直接违背《英文引擎设计3》铁律一**：在语法层把 `TokenCursor` 剩余的所有词拼成字符串 `h`，用 `h.Contains(...)` 硬吞整句！
2. **把句中所有限定词全部吃进垃圾桶**：
   这段代码排在 `var tgt = _target.TryParse(c);`（第 1647 行）**前面**！
   于是当遇到官方卡池里的这些句子时：
   * `"X is the number of allied amulets destroyed this match."`（《76-a》点名的 `Skullfane`！）$\rightarrow$ **它把 `"amulets"` 吞了，返回 `Where = True`，把死掉的随从也算进护符数量里！**
   * `"X is the number of allied Shikigami followers destroyed this match."` $\rightarrow$ **它把 `"Shikigami"` 兵种吞了，只要是死掉的随从全算进去！**
   * `"X is the number of differently named allied followers destroyed this match."` $\rightarrow$ **它把 `"differently named"`（`DistinctByName`）吞了！**
   * `"X is the number of enemy followers destroyed this turn."` $\rightarrow$ **它把 `"enemy"` 吞了，硬编码返回 `Owner = ZoneScope.Self`（去数自己死掉的卡）！**

### 1.3 ✅ 正确解决思路与核心代码
为什么 Agent 要写上面那段蠢代码？因为有些测试句写的是前置修饰语 `"destroyed followers this match"`（`"destroyed"` 在 `"followers"` 前面），而 `TargetParser` 只在后置定语里写了 `"destroyed", "this", "match"`。
**根治方法**：
1. **直接删掉 `EnglishCompiler.cs` 第 1582～1602 行那段用 `StringBuilder` 吞词的代码**，让它正常走到第 1647 行的 `var tgt = _target.TryParse(c);`！
2. **在 `TargetParser.cs` 里让前置修饰词循环（第 445 行附近）和后置定语循环（第 615 行附近）支持分开的 `"destroyed"` + `"this match / turn"`**：
   ```csharp
   // 1. 在 TargetParser.cs 第 445 行（步骤 3 前置修饰词循环，"damaged" 分支下方）增加：
   if (cur.Current.IsWord("destroyed"))
   {
       cur.Advance();
       zone = ZoneRef.Cemetery;
       history = Core.HistoryScope.DestroyedThisMatch;
       matched = true;
       continue;
   }

   // 2. 在 TargetParser.cs 第 620 行（步骤 9 后置定语循环，"destroyed this turn" 下方）增加：
   if (cur.MatchPhrase("this", "match") && history == Core.HistoryScope.DestroyedThisMatch)
   {
       matched = true; continue;
   }
   if (cur.MatchPhrase("this", "turn") && history == Core.HistoryScope.DestroyedThisMatch)
   {
       history = Core.HistoryScope.DestroyedThisTurn; matched = true; continue;
   }
   ```
   这样无论是 `"allied Shikigami followers destroyed this match"` 还是 `"destroyed followers this match"`，全都由 `_target.TryParse(c)` 正规解析，兵种、卡种、敌我归属、`differently named` 一个都不会丢！

---

## 🔥 问题 2（违背《55》&《76-b/c》）：`CreateEntity` 从未挂载 `CardDef.Traits`，且 `TransformEntity` 变身后丢失新卡的全部常驻关键词与初始计数器！

### 2.1 罪证代码
1. **病灶 A（`CardDef.Traits` 从未装入实体）**：
   打开 `src/KernelV3/Battle/BattleState.cs` 第 449～451 行看 `CreateEntity`：
   ```csharp
   foreach (var k in def.InnateKeywords) if (!e.Keywords.Contains(k)) e.Keywords.Add(k);
   foreach (var kv in def.InnateCounters) e.Counters[kv.Key] = kv.Value;
   // <--- 根本没有拷贝 def.Traits 到 e.Traits！
   ```
   再看 `VmEval.RefHasTrait`（`VmEval.cs:295-307`）：
   ```csharp
   private bool RefHasTrait(EntityRef r, SymbolId<TraitTag> trait)
   {
       var carrier = RefCarrier(r);
       if (carrier != null && carrier.Traits.Contains(trait)) return true;
       return r.Snapshot != null && r.Snapshot.Traits.Contains(trait);
   }
   ```
   **后果**：如果一张卡在注册 `CardDef` 时把兵种写在 `CardDef.Traits` 上（如 `Traits = new[] { schema.Trait("Pixie") }`），`CreateEntity` 造出来的实体 `e.Traits` **竟然是空的**！快照 `e.TakeSnapshot().Traits` **也是空的**！`RefHasTrait` 既不看 `RefDef(r).Traits`，`CreateEntity` 又不拷贝 `def.Traits`，导致所有印在 `CardDef.Traits` 上的兵种全部失效！
2. **病灶 B（`TransformEntity` 变身后变成白板，丢光新卡的常驻关键词与吟唱）**：
   看测试集第 29 张卡 `81000038 Gear of Ambition`：
   `"When you Fuse to this card, transform it into a Striker Artifact."`
   而 `81000022 Striker Artifact` 卡面上印着常驻关键词 **`Rush`（突进）**！
   现在看 `BattleState.TransformEntity`（`BattleState.cs` 第 778～803 行）：
   ```csharp
   public void TransformEntity(RuntimeEntity e, int intoCardId)
   {
       if (e == null) return;
       if (!_cardPool.TryGetValue(intoCardId, out var d)) return;

       e.Def = d;
       e.Attack = d.BaseAttack;
       e.Life = d.BaseLife;
       e.MaxLife = d.BaseLife;
       e.Cost = d.BaseCost;

       // 旧卡的状态一律不继承
       e.Keywords.Clear();
       e.KeywordValues.Clear();
       e.Counters.Clear();
       e.TempModifiers.Clear();
       ...
       // <--- 清空完旧状态后，竟然没有挂载新卡 d 的 InnateKeywords / InnateCounters / PassiveAura / Traits！！
   ```
   **后果**：任何卡牌通过 `Transform` 变身成另一张带 `Rush` / `Storm` / `Ward` / `Countdown` 的卡后，**新卡自带的所有关键词和初始计数器全部丢失，变成一张纯白板**！

### 2.2 ✅ 正确解决思路与核心代码
1. 在 `BattleState.cs` 中把 `CreateEntity` 里装配常驻属性的那段代码提取成一个共用方法 `MountInnateProperties(RuntimeEntity e)`，并在 **`CreateEntity`** 和 **`TransformEntity`** 中都调用它（同时在 `CardVm.ResetToPrintedValues` 中也补齐 `Traits` 和 `Countdown`）：
   ```csharp
   // BattleState.cs 中提取共用装配方法：
   public void MountInnateProperties(RuntimeEntity e)
   {
       var def = e?.Def;
       if (def == null) return;

       if (def.Traits != null)
           foreach (var tr in def.Traits) e.Traits.Add(tr);
       if (def.InnateKeywords != null)
           foreach (var k in def.InnateKeywords) e.Keywords.Add(k);
       if (def.InnateCounters != null)
           foreach (var kv in def.InnateCounters) e.Counters[kv.Key] = kv.Value;

       foreach (var ab in def.Abilities ?? Array.Empty<Ast.AbilityDef>())
       {
           if (ab?.Trigger == null || ab.Trigger.Event != CoreEvent.PassiveAura) continue;
           foreach (var n in ab.Body ?? Array.Empty<Ast.EffectNode>())
           {
               switch (n)
               {
                   case Ast.ModifyKeywordNode mk when mk.Op == Ast.KeywordOp.Grant:
                       e.Keywords.Add(mk.Keyword);
                       if (mk.Value?.Op == Ast.NumOp.Const) e.KeywordValues[mk.Keyword] = mk.Value.Value;
                       break;
                   case Ast.ModifyCounterNode mc when mc.Op == Ast.CounterOp.Set && mc.Delta?.Op == Ast.NumOp.Const:
                       e.Counters[mc.Counter] = mc.Delta.Value;
                       break;
                   case Ast.ModifyStatsNode ms when ms.Op == Ast.StatModOp.Add:
                       if (ms.Attack?.Op == Ast.NumOp.Const) e.Attack += ms.Attack.Value;
                       if (ms.Life?.Op == Ast.NumOp.Const) { e.Life += ms.Life.Value; e.MaxLife += ms.Life.Value; }
                       break;
               }
           }
           foreach (var c in ab.Costs ?? Array.Empty<Ast.CostSpec>())
           {
               if (c.Kind == Ast.CostKind.Countdown && c.Amount?.Op == Ast.NumOp.Const)
                   e.Counters[Schema.Counter("countdown")] = c.Amount.Value;
           }
       }
   }
   ```
2. 在 `BattleState.TransformEntity` 清空旧状态后，立即调用 `MountInnateProperties(e);`！
3. 在 `VmEval.RefHasTrait`（`VmEval.cs:295`）中，补上对 `RefDef(r)?.Traits` 的兜底检查：
   ```csharp
   private bool RefHasTrait(EntityRef r, SymbolId<TraitTag> trait)
   {
       var carrier = RefCarrier(r);
       if (carrier != null)
       {
           if (carrier.Traits.Contains(trait)) return true;
           if (carrier.Def?.Traits != null && carrier.Def.Traits.Contains(trait)) return true;
       }
       return r.Snapshot != null && r.Snapshot.Traits.Contains(trait);
   }
   ```

---

## 🔥 问题 3（违背《76-c》3.1 & 4.2）：两处关键词「写读名字不一致 / 粒度错位」导致效果失效！

### 3.1 病灶 A：`"Takes 1 more damage"` 写入叫 `"takes_more_damage"`（且没存数值），读取却叫 `"damage_taken_bonus"`！
对比这两处代码：
* **写入端（`src/KernelV3/Lang/ActionParser.cs` 第 286～299 行）**：
  ```csharp
  case "takes":
  {
      // "Takes 1 more damage." —— 受伤增幅，用关键词承载
      while (!cur.IsAtEnd && cur.Current.Kind != TokKind.Period) cur.Advance();
      return new List<EffectNode>
      {
          new ModifyKeywordNode
          {
              Target = TargetSpec.Self,
              Op = KeywordOp.Grant,
              Keyword = _lex.Keyword("takes_more_damage"), // <--- 名字叫 takes_more_damage，且 Value 是 null！
          },
      };
  }
  ```
* **读取端（`src/KernelV3/Battle/CombatResolver.cs` 第 228～229 行）**：
  ```csharp
  var bonusKey = _schema.Keyword("damage_taken_bonus"); // <--- 名字叫 damage_taken_bonus，且从 KeywordValues 读数值！
  if (target.KeywordValues.TryGetValue(bonusKey, out var bonus)) amount += bonus;
  ```
* **为什么 `tools/check_keywords.py` 没抓出来？**
  因为这两个名字**都没注册进 `GameSchema.BuiltinKeywords`**！所以静态检查脚本根本没扫它们！

### 3.2 病灶 B：`"Can't attack leaders"` 被错误合并成了 `"cannot_attack"`（连随从也不让打了）！
* 看 `ActionParser.cs` 第 318～319 行：
  ```csharp
  if (j.Contains("attack followers") || j.Contains("attack leaders"))
      kw = "cannot_attack";
  ```
* 对照 **《76-c》3.1 第 1 条**：若随从带有 `"Can't attack leaders"`（不能攻击主战者），它**仍然可以正常攻击敌方随从**！只有写 `"Can't attack"` 或 `"Can't attack followers or leaders"` 才是完全不能攻击。

### 3.3 ✅ 正确解决思路与核心代码
1. **在 `GameSchema.BuiltinKeywords`（`GameSchema.cs:111`）中正式注册**：
   加入 `"damage_taken_bonus"`、`"max_attacks_per_turn"`、`"cannot_attack_leaders"`、`"targeting_restriction"`，让 `check_keywords.py` 納入监管！
2. **修复 `ActionParser.cs` 第 286～299 行（`case "takes":`）**：
   读取句中的数字（默认 1），把关键词名统一为 `"damage_taken_bonus"` 并填入 `Value`：
   ```csharp
   case "takes":
   {
       int bonusVal = 1;
       while (!cur.IsAtEnd && cur.Current.Kind != TokKind.Period)
       {
           if (cur.Current.Kind == TokKind.Number) bonusVal = cur.Current.Value;
           cur.Advance();
       }
       return new List<EffectNode>
       {
           new ModifyKeywordNode
           {
               Target = TargetSpec.Self,
               Op = KeywordOp.Grant,
               Keyword = _lex.Keyword("damage_taken_bonus"),
               Value = NumExpr.Const(bonusVal),
           },
       };
   }
   ```
3. **修复 `ActionParser.cs` 第 318 行与 `CombatResolver.CanAttack`**：
   * 在 `ActionParser.cs` 第 318 行：
     ```csharp
     if (j.Contains("attack leaders") && !j.Contains("followers"))
         kw = "cannot_attack_leaders";
     else if (j.Contains("attack followers"))
         kw = "cannot_attack";
     ```
   * 在 `CombatResolver.CanAttack`（`CombatResolver.cs:46`）加入：
     ```csharp
     if (isLeaderTarget && Has(attacker, "cannot_attack_leaders"))
     { reason = "该随从不能攻击主战者"; return false; }
     ```

---

## 🔥 问题 4（违背《55》&《76-a》）：`ConditionCompiler` 产出的 `StatKey.Countdown` 在 `VmEval.ReadStat` 中漏写分支，永远返回 0！

### 4.1 罪证代码
* 在 `src/KernelV3/Lang/ConditionCompiler.cs` 第 183 行（解析 `"if countdown 2 or more"` / `"if countdown is at least 2"`）：
  ```csharp
  return new CompareExpr
  {
      Left = NumExpr.Prop(StatKey.Countdown, TargetSpec.Self),
      Op = CompareOp.Ge,
      Right = NumExpr.Const(v),
  };
  ```
* 然而去翻 `src/KernelV3/Vm/VmEval.cs` 第 242～270 行的 `ReadStatFromSnapshot` 和 `ReadStat`：
  ```csharp
  private static int ReadStat(RuntimeEntity e, StatKey k) => k switch
  {
      StatKey.Attack => e.Attack,
      StatKey.Life => e.Life,
      StatKey.MaxLife => e.MaxLife,
      StatKey.Cost => e.Cost,
      StatKey.BaseAttack => e.Def?.BaseAttack ?? 0,
      StatKey.BaseLife => e.Def?.BaseLife ?? 0,
      StatKey.BaseCost => e.Def?.BaseCost ?? 0,
      _ => 0, // <--- StatKey.Countdown 落入 default，永远返回 0！！
  };
  ```

### 4.2 ✅ 正确解决思路与核心代码
在 `VmEval.ReadStat` 和 `ReadStatFromSnapshot` 中补上 `StatKey.Countdown` 与 `StatKey.ChantCount` 的读取（直接从实体的 `Counters` 字典中取 `Name == "countdown"` 的值）：
```csharp
private static int ReadCountdown(IReadOnlyDictionary<SymbolId<CounterTag>, int> ctrs)
{
    if (ctrs == null) return 0;
    foreach (var kv in ctrs)
        if (string.Equals(kv.Key.Name, "countdown", StringComparison.OrdinalIgnoreCase))
            return kv.Value;
    return 0;
}
```
并在 `ReadStat` 和 `ReadStatFromSnapshot` 的 `switch` 中加上：
```csharp
StatKey.Countdown or StatKey.ChantCount => ReadCountdown(e.Counters), // 快照版传 sn.Counters
```

---

## 🔥 问题 5（违背《76-c》6.2-1）：`"Whenever you perform Earth Rite"` 被错编成 `OnCountdownExpire`，且发动土之秘术时不发事件！

### 5.1 罪证代码
1. 看 `src/KernelV3/Lang/PrefixParser.cs` 第 365 行：
   ```csharp
   else if (cur.MatchPhrase("perform", "earth", "rite"))
   {
       b.Event = CoreEvent.OnCountdownExpire; // <--- 指鹿为马！发动土之秘术怎么会是吟唱到期？！
       b.EventExplicit = true;
       b.SubjectFilter = TargetSpec.Self;
   }
   ```
2. 再看 `src/KernelV3/Vm/CostExecutor.cs` 第 78～84 行：
   ```csharp
   case CostKind.DestroyAlly:
       world.WriteCounter(playerId, earthSigilKey,
           world.ReadCounter(playerId, earthSigilKey) - need);
       break; // <--- 扣完土之印后，根本没发任何事件！
   ```
* **后果**：《76-c》6.2-1 明确规定的 *"执行后续效果，并触发全场监听 `'Whenever you perform Earth Rite'` 的能力"* 完全不触发！

### 5.2 ✅ 正确解决思路与核心代码
1. 在 `src/KernelV3/Core/Physics.cs` 的 `CoreEvent` 枚举中新增 **`OnEarthRite`**。
2. 在 `src/KernelV3/Lang/PrefixParser.cs` 第 365 行改为：
   ```csharp
   else if (cur.MatchPhrase("perform", "earth", "rite"))
   {
       b.Event = CoreEvent.OnEarthRite;
       b.EventExplicit = true;
       b.SubjectFilter = null; // 玩家级事件，不限本卡为主体
   }
   ```
3. 在 `src/KernelV3/Vm/CostExecutor.cs` 第 83 行扣除 `earth_sigil` 后，发出事件：
   ```csharp
   world.WriteCounter(playerId, earthSigilKey,
       world.ReadCounter(playerId, earthSigilKey) - need);
   world.EmitEvent(new VmEvent
   {
       Kind = CoreEvent.OnEarthRite,
       PlayerId = playerId,
       Subject = source != null ? EntityRef.From(source) : null,
   });
   ```
4. 在 `src/KernelV3/Vm/CardVm.cs` 的 `MatchesTrigger`（第 504 行 `if (trig.SubjectFilter == null)` 处）：
   当 `ev.Kind == CoreEvent.OnEarthRite || ev.Kind == CoreEvent.OnSelectMode || ev.Kind == CoreEvent.OnSpellboost` 这类「你（玩家）执行某操作」的事件触发时，只需校验 **`ev.PlayerId < 0 || ev.PlayerId == owner.PlayerId`**，而不要求 `ev.Subject.EntityId == owner.EntityId`！
   *(🚨 注意：顺手检查 `OnSelectMode` —— 当 `81000007 Sham-Nacha` 的信仰监听 `Whenever you select Modes` 时，`OnSelectMode` 的 `ev.Subject` 是 `null`，`ev.PlayerId` 是选模式的玩家！如果对手选了模式，`ev.PlayerId != owner.PlayerId`，必须在 `MatchesTrigger` 里拦截 `if (ev.PlayerId >= 0 && ev.PlayerId != owner.PlayerId) return false;`，否则**对手选模式也会给你涨信仰**！)*

---

## 🔥 问题 6（违背《76-c》1.2 & 测试集 `81000004 / 81000005`）：纹章到期污染消失区 + 结晶（`Crystallize`）/ 激奏（`Accelerate`）未接通！

### 6.1 病灶 A：`BattleState.ExpireCrest` 把到期纹章塞进 `Banished`（消失区）
* 在 `BattleState.cs` 第 654 行：`MoveEntity(e, ZoneRef.Banished, e.PlayerId);`
* 这会导致纹章到期后：① 触发全场的 `"Whenever a card is banished"`；② 污染 `Players[pid].Banished.Count`。
* **修复**：`ExpireCrest` 应将纹章移入 `ZoneRef.ExArea` 之外的独立收容或直接在 `Detach(e); e.EntrySerial++; e.Zone = ZoneRef.None;` 后发 `OnLeaveField` 和 `OnDestroy`；并在 `CardVm.FlushNextTrigger` 中，若 `(ev.Kind == CoreEvent.OnDestroy || ev.Kind == CoreEvent.OnLeaveField) && ev.Subject != null`，把 `_world.GetLive(ev.Subject.Value.EntityId, ev.Subject.Value.EntrySerial)`（若尚未在 `candidates` 中）加入 `candidates`，并在 `MatchesTrigger` 的 `graveSelf` 中允许 `owner.Zone == ZoneRef.None && owner.Def?.Kind == CardKind.Crest`！

### 6.2 病灶 B：`testset_cards.json` 中的 `81000004`（`Crystallize` 结晶）和 `81000005`（`Accelerate` 激奏）在 `alt_modes` 中被跳过
* 看 `testset_cards.json` 的 `81000004 Prostrating Coward`（本体 5 费随从，`alt_modes` 为 `Crystallize` 2 费护符）和 `81000005 Shoddy Plaything`（本体 6 费随从，`alt_modes` 为 `Accelerate` 2 费法术）。
* 目前 `EnglishCompiler.BuildAltModeDefs`（`EnglishCompiler.cs:163`）只处理了 `Crest` 和 `Faith`，遇到 `Crystallize` 和 `Accelerate` 直接 `continue` 跳过了！
* **修复思路与代码**：
  1. 在 `CardDef.cs` 和 `EnglishCompiler.Result` 中增加：
     ```csharp
     public CardDef AccelerateDef { get; init; }
     public CardDef CrystallizeDef { get; init; }
     ```
  2. 在 `EnglishCompiler.BuildAltModeDefs` 中，把 `Accelerate` 编译成 `CardKind.Spell`（`BaseCost = cost`）挂到 `r.AccelerateDef`；把 `Crystallize` 编译成 `CardKind.Amulet`（`BaseCost = cost`）挂到 `r.CrystallizeDef`。
  3. 在 `TurnRunner.PlayCard`（`TurnRunner.cs:204` `if (pp < pay)` 处）：
     当玩家当前 `pp` 不足支付本体费用 `pay` 时：
     * 若 `card.Def.AccelerateDef != null && pp >= card.Def.AccelerateDef.BaseCost`：
       以激奏法术模式打出（扣 `AccelerateDef.BaseCost` 点 PP，`combo + 1`，临时将 `card.Def` 设为 `AccelerateDef` 触发 `OnPlay`、进墓地、`shadow + 1`、`BumpSpellboost`，最后还原 `card.Def`）！
     * 若 `card.Def.CrystallizeDef != null && pp >= card.Def.CrystallizeDef.BaseCost && p.Board.Count < PlayerState.MaxBoard`：
       以结晶护符模式打出（扣 `CrystallizeDef.BaseCost` 点 PP，`combo + 1`，将 `card.Def = card.Def.CrystallizeDef`，调用 `_state.MountInnateProperties(card)` 装入 `Countdown (3)`，移入 `Board` 并触发 `OnPlay`）！

---
---

# 第三部分：给「笨 Agent」的 6 步傻瓜式防呆施工 SOP

> **给用户的提示**：请直接把下面这 6 步 SOP 复制给你的编码 Agent。每一步都标明了文件名、行号区间、改法和硬性测试门禁，不给它任何自由发挥乱写补丁的空间。

---

## 📋 给编码 Agent 的刚性执行指令（6-Step Final Closure SOP）

你必须严格按以下 **Step 1 $\rightarrow$ Step 6** 顺序执行，每一步改完必须编译并运行全部回归测试，确认全绿后再进入下一步。**严禁使用 `StringBuilder` + `Contains` 吞词！**

### 🔧 Step 1：删除 `EnglishCompiler.cs` 的字符串吞词补丁，改在 `TargetParser.cs` 正规支持历史限定词（修复问题 1）
1. 打开 `src/KernelV3/Lang/EnglishCompiler.cs`，**彻底删除第 1582～1602 行**用 `StringBuilder` 和 `h.Contains("destroyed")` 硬吞整句的代码块！
2. 打开 `src/KernelV3/Lang/TargetParser.cs`：
   * 在前置修饰词循环（第 445 行 `"damaged"` 分支下方）增加：
     ```csharp
     if (cur.Current.IsWord("destroyed"))
     {
         cur.Advance();
         zone = ZoneRef.Cemetery;
         history = Core.HistoryScope.DestroyedThisMatch;
         matched = true;
         continue;
     }
     ```
   * 在后置定语循环（第 620 行 `"destroyed this turn"` 分支下方）增加：
     ```csharp
     if (cur.MatchPhrase("this", "match") && history == Core.HistoryScope.DestroyedThisMatch)
     {
         matched = true; continue;
     }
     if (cur.MatchPhrase("this", "turn") && history == Core.HistoryScope.DestroyedThisMatch)
     {
         history = Core.HistoryScope.DestroyedThisTurn; matched = true; continue;
     }
     ```
3. **门禁验证**：验证 `"X is the number of allied Shikigami followers destroyed this match."` 编译出的 `TargetSpec` 同时包含 `history=DestroyedThisMatch`、`has trait Shikigami` 和 `is Follower`；验证 `"X is the number of destroyed followers this match."` 同样编译出 `history=DestroyedThisMatch` 和 `is Follower`。

### 🔧 Step 2：补齐 `CreateEntity` / `TransformEntity` / `ResetToPrintedValues` 的 `Traits` 与常驻属性装配（修复问题 2）
1. 打开 `src/KernelV3/Battle/BattleState.cs`：
   * 将 `CreateEntity`（第 395～453 行）中装配 `def.Traits`、`def.InnateKeywords`、`def.InnateCounters` 及 `PassiveAura`（含关键词、初始计数器、常驻加攻防、`CostKind.Countdown`）的逻辑提取为 `public void MountInnateProperties(RuntimeEntity e)`。
   * 在 `CreateEntity` 中调用 `MountInnateProperties(e)`。
   * 在 `TransformEntity`（第 796 行清空旧状态之后、`EmitEvent(OnTransform)` 之前）调用 **`MountInnateProperties(e)`**！
2. 打开 `src/KernelV3/Vm/CardVm.Nodes.cs`：
   * 在 `ResetToPrintedValues`（第 552 行）中，同步清空 `t.Traits.Clear()` 并重新拷入 `def.Traits`，且在遍历 `PassiveAura` 时补上 `CostKind.Countdown` 的重置。
3. 打开 `src/KernelV3/Vm/VmEval.cs`：
   * 在 `RefHasTrait`（第 295 行）中，当 `carrier != null` 时，同时检查 `carrier.Traits.Contains(trait) || (carrier.Def?.Traits != null && carrier.Def.Traits.Contains(trait))`。
4. **门禁验证**：测试 `81000038 Gear of Ambition` 融合后变身为 `81000022 Striker Artifact`，断言变身后的实体拥有 `rush` 关键词且入场当回合可攻击敌方随从！

### 🔧 Step 3：对齐 `"damage_taken_bonus"` 与 `"cannot_attack_leaders"` 关键词读写，并注册进 `GameSchema`（修复问题 3）
1. 打开 `src/KernelV3/Core/GameSchema.cs`（第 111 行 `BuiltinKeywords`）：
   * 加入 `"damage_taken_bonus"`、`"max_attacks_per_turn"`、`"cannot_attack_leaders"`、`"targeting_restriction"`。
2. 打开 `src/KernelV3/Lang/ActionParser.cs`：
   * 第 286～299 行（`case "takes":`）：提取句中数字（默认 1），产出 `Keyword = _lex.Keyword("damage_taken_bonus"), Value = NumExpr.Const(bonusVal)`。
   * 第 318 行（`case "can't":`）：若 `j.Contains("attack leaders") && !j.Contains("followers")`，设 `kw = "cannot_attack_leaders"`。
3. 打开 `src/KernelV3/Battle/CombatResolver.cs`（第 46 行 `CanAttack`）：
   * 增加：`if (isLeaderTarget && Has(attacker, "cannot_attack_leaders")) { reason = "该随从不能攻击主战者"; return false; }`。
4. **门禁验证**：运行 `python tools/check_engine.py` 确认零 `WRITE-ONLY` 报错；实跑给敌方主战者授予 `"Takes 1 more damage."` 后造成 2 点伤害，断言实际扣减 3 点生命；实跑带 `"Can't attack leaders."` 的随从可打敌方随从但不可打敌方主战者。

### 🔧 Step 4：补齐 `VmEval.ReadStat` 的 `StatKey.Countdown` 分支（修复问题 4）
1. 打开 `src/KernelV3/Vm/VmEval.cs`（第 242～270 行 `ReadStatFromSnapshot` 与 `ReadStat`）：
   * 增加 `StatKey.Countdown or StatKey.ChantCount => ReadCountdown(...)`，从 `e.Counters` / `sn.Counters` 中读取 `"countdown"` 的当前值。
2. **门禁验证**：编译并执行 `"Fanfare: If countdown is at least 2, draw a card."`，断言护符倒计时为 2 时抽 1 张牌，倒计时为 1 时不抽牌。

### 🔧 Step 5：打通 `CoreEvent.OnEarthRite` 与玩家级事件归属校验（修复问题 5）
1. 在 `src/KernelV3/Core/Physics.cs` 的 `CoreEvent` 中新增 `OnEarthRite`。
2. 在 `src/KernelV3/Lang/PrefixParser.cs` 第 365 行（`cur.MatchPhrase("perform", "earth", "rite")`）：改为 `b.Event = CoreEvent.OnEarthRite; b.EventExplicit = true; b.SubjectFilter = null;`。
3. 在 `src/KernelV3/Vm/CostExecutor.cs` 第 83 行（`CostKind.DestroyAlly` 扣减 `earth_sigil` 后）：调用 `world.EmitEvent(new VmEvent { Kind = CoreEvent.OnEarthRite, PlayerId = playerId, Subject = source != null ? EntityRef.From(source) : null });`。
4. 在 `src/KernelV3/Vm/CardVm.cs` 的 `MatchesTrigger`（第 504 行 `if (trig.SubjectFilter == null)` 块内）：
   * 加入玩家归属守卫：`if (ev.PlayerId >= 0 && ev.PlayerId != owner.PlayerId) return false;`（防止对手选 Mode 或对手发动土之秘术触发我方监听！）；
   * 若 `ev.Kind == CoreEvent.OnEarthRite`，不要求 `ev.Subject.EntityId == owner.EntityId`。
5. **门禁验证**：验证我方发动 `Earth Rite (1)` 时触发我方场上的 `"Whenever you perform Earth Rite, draw a card."`；验证对手选 Mode 不会给我的 `Sham-Nacha` 信仰 +1。

### 🔧 Step 6：清理 `ExpireCrest` 对消失区的污染 + 接通 `Accelerate / Crystallize` 出牌模式（修复问题 6）
1. 打开 `src/KernelV3/Battle/BattleState.cs`（第 651 行 `ExpireCrest`）与 `src/KernelV3/Vm/CardVm.cs`：
   * `ExpireCrest(e)` 改为 `Detach(e); e.EntrySerial++; e.Zone = ZoneRef.None;` 后发 `OnLeaveField` 和 `OnDestroy`（不进 `Banished`，不触发 `OnBanish`）；
   * 在 `CardVm.FlushNextTrigger` 中，若 `(ev.Kind == CoreEvent.OnDestroy || ev.Kind == CoreEvent.OnLeaveField) && ev.Subject != null`，将 `_world.GetLive(ev.Subject.Value.EntityId, ev.Subject.Value.EntrySerial)` 加入 `candidates`，并在 `MatchesTrigger` 的 `graveSelf` 中允许 `owner.Zone == ZoneRef.None && owner.Def?.Kind == CardKind.Crest`。
2. 打开 `src/KernelV3/Ast/CardDef.cs`、`Lang/EnglishCompiler.cs`、`Battle/TurnRunner.cs`：
   * 按第二部分 6.2 节，在 `CardDef` 和 `EnglishCompiler.Result` 上增加 `AccelerateDef` 与 `CrystallizeDef`；
   * 在 `BuildAltModeDefs` 中编译 `Accelerate`（`CardKind.Spell`）和 `Crystallize`（`CardKind.Amulet`）；
   * 在 `TurnRunner.PlayCard` 中，当 `pp < pay` 时支持按 `AccelerateDef`（法术结算进墓地）或 `CrystallizeDef`（护符进场带吟唱）打出！
3. **最终门禁验证**：
   * 实跑 `testset_cards.json` 里的 `81000004 Prostrating Coward`（2 PP 时结晶为 `Countdown (3)` 护符，3 回合后到期触发谢幕曲召唤本体随从）与 `81000005 Shoddy Plaything`（2 PP 时激奏召唤本体随从，激奏法术进墓地 `shadow + 1`）；
   * 运行 `VmSelfTest`、`DocAcceptanceTest`、全部 `Regress.*` 及 `python tools/check_engine.py`，确保 100% 全绿通过！