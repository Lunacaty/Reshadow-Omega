我已对最新提交（`fb373e7`）进行了全量代码复审，并把 `testset_cards.json`（30 张代表卡）和 `testset_lexicon.json`（97 张词表卡）从编译到 `BattleState + TurnRunner + CardVm` 逐帧执行做了一次**全链路穿透推演**。

---

# 第一部分：总体审计结论

### 1. 上一轮 6 步 SOP 的落实情况
* ✅ **已修好 4.5 项**：
  * `EnglishCompiler.cs` 中违反铁律一的 `StringBuilder` 吞词块已删除；
  * `BattleState.MountInnateProperties` 已提取并在 `CreateEntity` / `TransformEntity` / `ResetToPrintedValues` 中复用；`VmEval.RefHasTrait` 已支持读取 `Def.Traits`；
  * `"damage_taken_bonus"` 与 `"cannot_attack_leaders"` 已对齐读写并注册进 `GameSchema.BuiltinKeywords`；
  * `VmEval.ReadStat` / `ReadStatFromSnapshot` 已补上 `StatKey.Countdown`；
  * `CoreEvent.OnEarthRite` 已打通，且 `MatchesTrigger` 已加上玩家归属守卫；
  * `BattleState.ExpireCrest` 已改为 `Detach(e); e.EntrySerial++; e.Zone = ZoneRef.None;`，不再污染消失区。

### 2. 🚨 为什么还要改？—— 本轮穿透推演抓出的 **6 个运行时真 Bug**
编码 Agent 在落实上一轮的「Step 6（结晶/激奏）」和「Step 1（`TargetParser`）」时**写出了新的运行时漏洞**；同时在对测试集 97 张卡做运行期行为核对时，发现了 **4 处「编译能过、AST 打印看着也像，但一跑 VM 就把随从全炸死或效果失效」的运行时致命 Bug**！

下面按严重程度逐一解剖这 **6 个问题**，并给出喂饭级的修改代码。

---
---

# 第二部分：6 个问题的深度解剖、解决思路与核心代码

---

## 🔥 问题 1（致命级）：`CardVm.DoModifyStats` 在单改攻击/单改防御时，把没改的另一项清零成 `0`（直接导致敌方全场随从暴毙）！

### 1.1 罪证代码
看测试卡池里的这两张卡：
* `81000035 League Enforcer`：`"Super-Evolve: Set the attack of all enemy followers on the field to 4."`
* `81000073 Binding Verse`：`"Select an enemy follower on the field, set its defense to 1, and, until the end of your opponent's turn, give it \"Can't attack.\""`

在 `src/KernelV3/Lang/ActionParser.cs` 第 1033～1063 行（`ParseSet`）中，编译器是这样构造 `ModifyStatsNode` 的：
```csharp
new ModifyStatsNode
{
    Target = tgt, Op = StatModOp.Set,
    Attack = statName.StartsWith("attack") ? v2 : null,   // 只改防御时 Attack 是 null！
    Life = statName.StartsWith("defense") ? v2 : null,    // 只改攻击时 Life 是 null！
}
```
现在打开 `src/KernelV3/Vm/CardVm.Nodes.cs` 第 199～212 行看 `DoModifyStats` 是怎么执行的：
```csharp
private bool DoModifyStats(ModifyStatsNode n, VmScope scope)
{
    var targets = ResolveOrBlock(n.Target, scope, TargetSpec.SlotSelected);
    if (targets == null) return true;   // 已挂起
    int atk = _eval.EvalNum(n.Attack, scope); // <--- 当 n.Attack == null 时，EvalNum 返回 0！
    int life = _eval.EvalNum(n.Life, scope);  // <--- 当 n.Life == null 时，EvalNum 返回 0！
    foreach (var t in targets)
    {
        switch (n.Op)
        {
            case StatModOp.Add: t.Attack += atk; t.Life += life; break;
            case StatModOp.Set: t.Attack = atk; t.Life = life; break; // <--- 直接赋 0！！
            case StatModOp.Swap: (t.Attack, t.Life) = (t.Life, t.Attack); break;
        }
```

### 1.2 灾难性的运行后果（一处代码连环引爆 4 个 Bug！）
1. **`81000035 League Enforcer` 变成全场死神**：
   卡面写的是「把敌方全体随从的**攻击力设为 4**」。因为 `n.Life == null`，`_eval.EvalNum(null)` 返回 `0`，`t.Life = 0` **把所有敌方随从的生命值全改成了 0**！紧接着下一步 `ProcessStateBasedActions()` 发现它们 `Life <= 0`，**当场把敌方全场随从全部炸死送进墓地**！
2. **`81000073 Binding Verse` 把目标攻击力清零**：
   卡面写的是「把敌方随从的**生命值设为 1**」。因为 `n.Attack == null`，`t.Attack = 0` **把该随从的攻击力清零成了 0**！
3. **`81000036 Culling Verdict`（`"Set your leader's max defense to 1"`）与所有 `+X/+Y` 从不更新 `MaxLife`**：
   * 在 `ActionParser.cs` 第 991 行解析 `"set your leader's max defense to 1"` 时，没写 `Attack = null`（导致 `Attack` 用了默认值 `Const(0)`），且 `DoModifyStats` **根本没改 `t.MaxLife`**！结果主战者的 `MaxLife` 还是 20，奶一口又回上去了！
   * 随从获得 `+2/+2` 时，`DoModifyStats` 只加了 `t.Life += 2`，**没加 `t.MaxLife += 2`**！结果一个 2/2 随从获得 `+2/+2` 变成 4/4 后，因为 `MaxLife` 还是 2，一旦对它执行 `RestoreLifeNode`（`Math.Min(t.MaxLife, t.Life + amt)`），**治疗它反而把它的生命值从 4 截断回 2**！
4. **`81000030 Pascale's Dance`（`"Double the attack and defense of an allied follower"`）翻倍错目标**：
   * 在 `ActionParser.ParseDouble`（第 846～862 行）中，把 `Choose` 模式的 `target` 传进了 `NumExpr.Prop(StatKey.Attack, target)`；
   * 而在 `DoModifyStats` 中，`EvalNum` 在 `foreach` 循环**外面**求值，`ResolveRef(target)` 返回整个候选池 `[随从A, 随从B]` 并永远取 `refsP[0]`（随从 A）的身材乘以 2，赋给玩家手选的随从 B！

### 1.3 ✅ 正确解决思路与核心代码
1. **在 `ModifyStatsNode`（`EffectNode.cs:79-80`）中**：将 `Attack` 和 `Life` 的默认值从 `NumExpr.Const(0)` 改为 **`null`**（`null` 明确代表「不修改该项属性」）。
2. **在 `ActionParser.ParseDouble`（`ActionParser.cs:846-862`）中**：属性读取统一指向当前遍历项 **`TargetSpec.Item`**：
   ```csharp
   return new List<EffectNode>
   {
       new ModifyStatsNode
       {
           Target = target,
           Op = StatModOp.Set,
           Attack = (atk || both)
               ? NumExpr.Mul(NumExpr.Prop(StatKey.Attack, TargetSpec.Item), NumExpr.Const(2))
               : null,
           Life = (def || both)
               ? NumExpr.Mul(NumExpr.Prop(StatKey.Life, TargetSpec.Item), NumExpr.Const(2))
               : null,
       },
   };
   ```
3. **在 `ActionParser.ParseHalve`（`ActionParser.cs:1330`）中**：生命上限减半只改 `Life`，不碰 `Attack`：
   ```csharp
   return new List<EffectNode>
   {
       new ModifyStatsNode
       {
           Target = target,
           Op = StatModOp.Set,
           Attack = null,
           Life = NumExpr.Div(
               NumExpr.Add(NumExpr.Prop(StatKey.MaxLife, TargetSpec.Item), NumExpr.Const(1)),
               NumExpr.Const(2)),
       },
   };
   ```
4. **在 `CardVm.DoModifyStats`（`CardVm.Nodes.cs:199-225`）中**：在 `foreach (var t in targets)` **内部**绑定 `$item = t` 再求值，且严格区分 `n.Attack != null` 与 `n.Life != null`，并同步更新 `t.MaxLife`（同时在 `BattleState.ExpireOn` 撤销临时血量加成时同步扣回 `MaxLife`）：
   ```csharp
   private bool DoModifyStats(ModifyStatsNode n, VmScope scope)
   {
       var targets = ResolveOrBlock(n.Target, scope, TargetSpec.SlotSelected);
       if (targets == null) return true;   // 已挂起
       foreach (var t in targets)
       {
           var itemScope = scope.Derive();
           itemScope.Bind(TargetSpec.SlotItem, new[] { t });
           int atk = n.Attack != null ? _eval.EvalNum(n.Attack, itemScope) : 0;
           int life = n.Life != null ? _eval.EvalNum(n.Life, itemScope) : 0;

           switch (n.Op)
           {
               case StatModOp.Add:
                   t.Attack += atk;
                   t.Life += life;
                   if (life > 0) t.MaxLife += life;
                   else if (life < 0 && t.Life < t.MaxLife) t.MaxLife = t.Life;
                   break;
               case StatModOp.Set:
                   if (n.Attack != null) t.Attack = atk;
                   if (n.Life != null)
                   {
                       t.Life = life;
                       t.MaxLife = life;
                   }
                   break;
               case StatModOp.Swap:
                   (t.Attack, t.Life) = (t.Life, t.Attack);
                   t.MaxLife = t.Life;
                   break;
           }

           if (n.Duration != DurationKind.Permanent)
               t.TempModifiers.Add(new TemporaryModifier
               {
                   Duration = n.Duration,
                   Attack = n.Op == StatModOp.Set ? 0 : atk,
                   Life = n.Op == StatModOp.Set ? 0 : life,
               });
       }
       return false;
   }
   ```

---

## 🔥 问题 2（致命级）：`TurnRunner.PlayAsAltMode` 的 4 个实装漏洞，导致结晶（`81000004`）上场瞬间变回随从、谢幕曲完全失效！

### 2.1 罪证代码（`src/KernelV3/Battle/TurnRunner.cs` 第 201～223 行、第 257～305 行）
看 Agent 刚写的 `PlayAsAltMode`：
```csharp
card.Def = altDef;
card.Cost = cost;

if (isAccelerate)
{
    ...
}
else
{
    // 结晶：按护符进场，装配它自己的吟唱与关键词。
    _state.MoveEntity(card, ZoneRef.Board, playerId);
    _state.MountInnateProperties(card);
    vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnEnterField, Subject = EntityRef.From(card) });
    vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnPlay, Subject = EntityRef.From(card) });
    vm?.StepUntilBlocked();
}

// 还原本体卡面：这张卡之后若被回手 / 回收，手牌里必须是本体。
card.Def = original; // <--- 致命错误！！结晶护符还在场上，怎么能当场把 Def 还原回本体随从？！
return true;
```

### 2.2 为什么这会导致 `81000004 Prostrating Coward` 彻底坏掉？
1. **漏洞 A（结晶护符在场就被还原成随从）**：
   结晶（`Crystallize`）打出后，它作为**护符**留在战场上（倒计时 3 回合）。
   结果第 302 行**在它刚进场的同一帧，就执行了 `card.Def = original;`**！
   于是：
   * 它在场上时，`card.Def` 变成了 5 费 4/5 的本体随从 `Prostrating Coward`（`Kind == CardKind.Follower`），不仅能被敌方随从攻击，还会平白无故受随从规则结算；
   * 更要命的是：3 回合后它的 `Countdown (3)` 归零被破坏时，`CardVm.FlushNextTrigger` 去查 `card.Def.Abilities` 里的 `Last Words` —— **而 `original`（本体随从）根本没有谢幕曲（谢幕曲 `"Last Words: Summon a Prostrating Coward."` 写在 `CrystallizeDef` 上）**！导致结晶护符到期破裂后，**谢幕曲永远不触发，什么都召不出来**！
2. **漏洞 B（结晶进场前未清空本体随从的关键词与身材）**：
   `card` 在手牌创建时已经挂上了本体随从的 `Bane`、`Ward` 和 `4/5` 身材。`PlayAsAltMode` 切换成结晶护符时，没有先清空 `card.Keywords.Clear(); card.Counters.Clear(); card.Attack = 0; card.Life = 0; card.MaxLife = 0;`，导致结晶护符居然带着守护和必杀！
3. **漏洞 C（结晶重复发送两次 `OnEnterField`）**：
   第 291 行 `_state.MoveEntity(card, ZoneRef.Board, playerId)` 内部已经调用了 `NotifySummoned(card)` 发出了 `OnEnterField`；第 293 行又手写发了一次 `OnEnterField`！
4. **漏洞 D（满场时把激奏法术也禁了）**：
   在 `TurnRunner.PlayCard` 第 203 行：
   ```csharp
   bool isFollowerOrAmulet = card.Def.Kind == Ast.CardKind.Follower || card.Def.Kind == Ast.CardKind.Amulet;
   if (isFollowerOrAmulet && p.Board.Count >= PlayerState.MaxBoard) return false;
   ```
   这句检查放在了 `if (pp < pay)`（第 218 行）**前面**！因为带激奏（`Accelerate`）的卡本体是 `Follower`，当场上有 5 个随从、玩家只有 2 PP 想把它当**激奏法术**打出时，第 203 行直接 `return false` 拒绝打出！

### 2.3 ✅ 正确解决思路与核心代码
1. **在 `RuntimeEntity.cs` 中新增一个字段保存本体定义**：
   ```csharp
   /// <summary>结晶/变形前的本体卡面定义（回手洗白时还原）。</summary>
   public Ast.CardDef OriginalDef { get; set; }
   ```
2. **在 `CardVm.ResetToPrintedValues(RuntimeEntity t)`（`CardVm.Nodes.cs:552`）中**：
   当结晶护符被回手（`Board -> Hand`）时，若有 `t.OriginalDef != null`，先还原 `t.Def = t.OriginalDef; t.OriginalDef = null;` 再重置印刷值！而在场上和墓地触发谢幕曲期间，保持 `card.Def` 为 `CrystallizeDef`！
3. **在 `TurnRunner.PlayCard` 与 `PlayAsAltMode`（`TurnRunner.cs:200-305`）中**：
   * 把「本体费用不够时转走 `AccelerateDef` / `CrystallizeDef`」提到满场检查之前（或对 `Accelerate` 不要求战场空位，只检查 `HasLegalTargetForSpell`）；
   * 在 `PlayAsAltMode` 中：
     ```csharp
     private bool PlayAsAltMode(int playerId, RuntimeEntity card, Ast.CardDef altDef,
                                bool isAccelerate, CardVm vm)
     {
         var p = _state.Players[playerId];
         var ppKey = _schema.Counter("pp");
         int pp = _state.ReadCounter(playerId, ppKey);
         int cost = altDef.BaseCost;
         if (pp < cost) return false;
         if (!isAccelerate && p.Board.Count >= PlayerState.MaxBoard) return false;

         var original = card.Def;
         card.OriginalDef = original;
         card.Def = altDef;
         card.Cost = cost;

         if (isAccelerate && !HasLegalTargetForSpell(card))
         {
             card.Def = original;
             card.OriginalDef = null;
             card.Cost = original.BaseCost;
             return false;
         }

         _state.WriteCounter(playerId, _schema.Counter("pp_at_play"), pp);
         _state.WriteCounter(playerId, ppKey, pp - cost);
         _state.WriteCounter(playerId, _schema.Counter("combo"),
             _state.ReadCounter(playerId, _schema.Counter("combo")) + 1);

         if (isAccelerate)
         {
             // 激奏：按法术结算 —— 效果 → 进墓地 → shadow +1 → 魔力增幅 → 还原本体 Def。
             vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnPlay, Subject = EntityRef.From(card) });
             vm?.StepUntilBlocked();
             _state.MoveEntity(card, ZoneRef.Cemetery, playerId);
             var shadowKey = _schema.Counter("shadow");
             _state.WriteCounter(playerId, shadowKey, _state.ReadCounter(playerId, shadowKey) + 1);
             BumpSpellboost(playerId, vm);
             card.Def = original;
             card.OriginalDef = null;
         }
         else
         {
             // 结晶：先洗掉本体随从的攻防和常驻关键词，再装配结晶护符自己的吟唱与关键词。
             card.Attack = 0;
             card.Life = 0;
             card.MaxLife = 0;
             card.Keywords.Clear();
             card.KeywordValues.Clear();
             card.Counters.Clear();
             _state.MountInnateProperties(card);

             // MoveEntity 内部已通过 NotifySummoned 发出 OnEnterField，这里只发 OnPlay！
             _state.MoveEntity(card, ZoneRef.Board, playerId);
             vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnPlay, Subject = EntityRef.From(card) });
             vm?.StepUntilBlocked();
             // 注意：结晶护符在场上必须保持 card.Def = altDef，绝不能在这里还原成 original！
             // 否则在场上变成随从，且吟唱到期时找不到 CrystallizeDef 上的谢幕曲！
         }

         return true;
     }
     ```

---

## 🔥 问题 3（严重级）：`VmEval.MatchState` 漏写 4 个 `UnitState` 分支，导致 `with Fuse`（76-a E14）/ `with Last Words` / `with On Spellboost` / `whose cost has been changed` 运行时恒为 `false`！

### 3.1 罪证代码
* 在 `TargetParser.cs`（第 616、676、710、717 行）中，解析器正确产出了以下 4 种状态过滤：
  * `"whose cost has been changed"` $\rightarrow$ `UnitState.CostModified`
  * `"with Fuse"`（《76-a》点名的 E14） $\rightarrow$ `UnitState.HasFuse`
  * `"with On Spellboost"` $\rightarrow$ `UnitState.HasOnSpellboost`
  * `"with Last Words"` $\rightarrow$ `UnitState.HasLastWords`
* 但是看 `src/KernelV3/Vm/VmEval.cs` 第 217～240 行的 `MatchState`：
  ```csharp
  private static bool MatchState(RuntimeEntity e, UnitState s) => s switch
  {
      UnitState.Damaged => e.Life < e.MaxLife,
      UnitState.Evolved => e.IsEvolved,
      UnitState.SuperEvolved => e.IsSuperEvolved,
      UnitState.Silenced => e.IsSilenced,
      UnitState.AttackedThisTurn => e.AttackedThisTurn,
      UnitState.AttackedLeaderLastTurn => e.AttackedLeaderLastTurn,
      _ => false, // <--- 上面那 4 个状态全部落入 _ => false，运行时永远返回 false！！
  };
  ```

### 3.2 ✅ 正确解决思路与核心代码
在 `VmEval.cs` 的 `MatchState(RuntimeEntity e, UnitState s)` 和 `RefMatchState(EntityRef r, UnitState s)` 中补齐这 4 个分支：
```csharp
private static bool HasAbilityFor(CardDef def, CoreEvent ev)
    => def?.Abilities != null && def.Abilities.Any(a => a?.Trigger != null && a.Trigger.Event == ev);

private static bool CardHasFuse(CardDef def)
{
    if (def == null) return false;
    if (HasAbilityFor(def, CoreEvent.OnFuse)) return true;
    return !string.IsNullOrEmpty(def.SourceText)
        && def.SourceText.Contains("Fuse", StringComparison.OrdinalIgnoreCase);
}

private static bool MatchState(RuntimeEntity e, UnitState s) => s switch
{
    UnitState.Damaged => e.Life < e.MaxLife,
    UnitState.Evolved => e.IsEvolved,
    UnitState.SuperEvolved => e.IsSuperEvolved,
    UnitState.Silenced => e.IsSilenced,
    UnitState.AttackedThisTurn => e.AttackedThisTurn,
    UnitState.AttackedLeaderLastTurn => e.AttackedLeaderLastTurn,
    UnitState.CostModified => e.Def != null && e.Cost != e.Def.BaseCost,
    UnitState.HasFuse => !e.IsSilenced && CardHasFuse(e.Def),
    UnitState.HasLastWords => !e.IsSilenced
        && (HasAbilityFor(e.Def, CoreEvent.OnDestroy)
            || e.Keywords.Any(k => string.Equals(k.Name, "last words", StringComparison.OrdinalIgnoreCase))),
    UnitState.HasOnSpellboost => !e.IsSilenced && HasAbilityFor(e.Def, CoreEvent.OnSpellboost),
    _ => false,
};
```
（快照版 `MatchState(EntitySnapshot sn, UnitState s)` 同样加上 `UnitState.CostModified => sn.Cost != sn.BaseCost`，并在 `RefMatchState` 中用 `RefDef(r)` 兜底判断 `HasFuse / HasLastWords / HasOnSpellboost`）。

---

## 🔥 问题 4（严重级）：`"Reduce your faith's value by N to ..."` / `"Consume N clues to ..."` / `"Spend N play points to ..."` 没有检查资源是否足够，0 资源也能白嫖效果！

### 4.1 罪证代码
看 `src/KernelV3/Lang/ActionParser.cs` 的三处「消耗资源以执行某动作」：
1. 第 198 行（`case "spend":` `"Spend N play points to <动作>"`）
2. 第 225 行（`case "reduce":` `"Reduce your faith's value by 10 to give it ..."` —— 测试集 `81000007 Sham-Nacha`）
3. 第 1429 行（`ParseConsume`: `"Consume 2 clues to destroy a random enemy follower..."` —— 测试集 `81000051 Investigator's Verdict`）

这三处全都写成了一个无条件的 `ModifyCounterNode(-N)` 直接拼上 `ParseSequence(cur)`！
**后果**：因为 `BattleState.WriteCounter` 会把负数钳制到 `0`（`ClampCounter`），当玩家的信仰值为 `0`（不足 10）或线索为 `0`（不足 2）时打出卡牌，`0 - 10` 被钳制成 `0`，**然后 `to` 后面的效果照常全额触发（0 信仰白嫖模式 +1、0 线索白嫖炸随从）**！这直接违反了《76-c》6.2-2 与 6.2-6 的规则！

### 4.2 ✅ 正确解决思路与核心代码
在 `ActionParser.cs` 的这三处（`spend`、`reduce your faith's value`、`ParseConsume`）中，只要后面跟着 `"to <后续动作>"`，就用 `ConditionalNode` 检查该资源计数器 `>= 消耗量`：
```csharp
// 以 Reduce your faith's value by N to <动作> 为例（spend 和 ParseConsume 同理）：
var payAndAct = new List<EffectNode>
{
    new ModifyCounterNode
    {
        Counter = _lex.Counter("faith"),
        Op = CounterOp.Add,
        Delta = NumExpr.Sub(NumExpr.Const(0), amt),
    },
};
_target.MarkBound(TargetSpec.SlotCounter);
if (cur.MatchWord("to"))
{
    payAndAct.AddRange(ParseSequence(cur));
    return new List<EffectNode>
    {
        new ConditionalNode
        {
            Condition = new CompareExpr
            {
                Left = NumExpr.Ctr(_lex.Counter("faith")),
                Op = CompareOp.Ge,
                Right = amt,
            },
            Then = payAndAct,
        },
    };
}
return payAndAct;
```

---

## 🔥 问题 5（中等级）：`TargetParser.cs` 在后置定语中无条件把裸 `"this match"` / `"this turn"` 改写成 `DestroyedThisMatch / DestroyedThisTurn`！

### 5.1 罪证代码（`src/KernelV3/Lang/TargetParser.cs` 第 639～651 行）
看 Agent 在上一轮 Step 1 里写的这段代码：
```csharp
if (cur.MatchPhrase("this", "match"))
{
    if (history == Core.HistoryScope.None) history = Core.HistoryScope.DestroyedThisMatch;
    matched = true; continue;
}
if (cur.MatchPhrase("this", "turn"))
{
    if (history == Core.HistoryScope.DestroyedThisMatch
        || history == Core.HistoryScope.None)
        history = Core.HistoryScope.DestroyedThisTurn;
    matched = true; continue;
}
```
**为什么这是错的？**
当 `history == HistoryScope.None`（前面根本没有出现过 `"destroyed"` 或 `"entered the field"`）时，目标短语后面紧跟的 `"this turn"` 往往是句尾的持续时间或条件状语（例如 `ConditionCompiler.cs:568` 的 `"you've Engaged a Clue amulet this turn"`，或者 `"Give an allied follower Rush this turn"`）！
如果在这里当 `history == None` 时也把 `"this turn"` 吞掉并设成 `history = DestroyedThisTurn`（且第 820 行会把 `Zone` 改成 `ZoneRef.Cemetery`），就会把一个好端端的场上/手牌目标变成「墓地里本回合被破坏的目标」！

### 5.2 ✅ 正确解决思路与核心代码
在 `TargetParser.cs` 第 639～668 行：
1. 把 `if (cur.Current.IsAnyWord("destroyed"))` 放在 `"this match"` / `"this turn"` **前面**；
2. 只有当 **`history != Core.HistoryScope.None`**（即前置或后置已经见到过 `"destroyed"` 或 `"entered the field"`）时，才消费 `"this match"` 或 `"this turn"`！
```csharp
// 1. 先匹配后置的 destroyed
if (cur.Current.IsAnyWord("destroyed"))
{
    cur.Advance();
    zone = ZoneRef.Cemetery;
    if (history == Core.HistoryScope.None) history = Core.HistoryScope.DestroyedThisMatch;
    matched = true; continue;
}

// 2. 只有已经处于历史池（见到了 destroyed / entered）时，才吃掉后面的 this match / this turn
if (history != Core.HistoryScope.None && cur.MatchPhrase("this", "match"))
{
    matched = true; continue;
}
if (history == Core.HistoryScope.DestroyedThisMatch && cur.MatchPhrase("this", "turn"))
{
    history = Core.HistoryScope.DestroyedThisTurn;
    matched = true; continue;
}
```

---

## 🔥 问题 6（中等级）：`TransformEntity` 与 `ResetToPrintedValues` 未清理运行时授予能力 `_granted`，且 `Remove Last Words` 未拦截谢幕曲触发！

### 6.1 罪证代码
1. 在 `BattleState.cs` 中，`_granted`（`List<(RuntimeEntity e, AbilityDef ab)>`）保存了通过 `GrantAbility` 授予实体的能力。
   当一个随从被 **变身（`TransformEntity`）** 或 **回手（`ResetToPrintedValues`）** 时，`e.EntityId` 不变，但 `_granted` 里挂在它身上的旧能力**没有被清除**！这违反了《76-c》第 5 章第 5、7 条（回手/变身必须清空一切已获得的授予能力）。
2. 当卡牌写 `"Remove Last Words from an enemy follower"` 时（`ActionParser.cs:555, 1212`），它产出的是 `ModifyKeywordNode { Op = KeywordOp.Remove, Keyword = _lex.Keyword("last words") }`。但谢幕曲是 `AbilityDef`（`Trigger.Event == CoreEvent.OnDestroy`），不是关键词！`t.Keywords.Remove("last words")` 根本拦不住它的谢幕曲触发！

### 6.2 ✅ 正确解决思路与核心代码
1. 在 `BattleState.cs` 中增加 `public void ClearGrantedAbilities(RuntimeEntity e) => _granted.RemoveAll(x => x.e != null && x.e.EntityId == e.EntityId);`，并在 `TransformEntity`、`ResetToPrintedValues`、以及 `DoModifyKeyword` 的 `KeywordOp.SilenceAll` 中调用它！
2. 当 `DoModifyKeyword` 执行 `KeywordOp.Remove` 且 `n.Keyword.Name.Equals("last words", StringComparison.OrdinalIgnoreCase)` 时：
   * 从 `_granted` 中移除该实体的 `OnDestroy` 能力；
   * 在 `RuntimeEntity` 上设一个 `public bool LastWordsRemoved { get; set; }`（在 `TransformEntity` / `ResetToPrintedValues` 中重置为 `false`），并在 `CardVm.FlushNextTrigger` 中若 `ab.Trigger.Event == CoreEvent.OnDestroy && e.LastWordsRemoved` 则直接 `continue` 跳过！

---
---

# 第三部分：给「笨 Agent」的 6 步傻瓜式防呆施工 SOP

> **给用户的提示**：请直接把下面这 6 步 SOP 复制给你的编码 Agent。这次我们已经把测试集全部 97 张卡的运行路径都犁了一遍，修完这 6 步即可彻底收官。

---

## 📋 给编码 Agent 的刚性执行指令（6-Step Runtime Closure SOP）

你必须严格按以下 **Step 1 $\rightarrow$ Step 6** 顺序执行，每一步改完必须编译并运行全部测试，确认全绿后再进入下一步。

### 🔧 Step 1：修复 `DoModifyStats` 单改攻/防时清零另一项与 `MaxLife` 丢失 Bug（修复问题 1）
1. 打开 `src/KernelV3/Ast/EffectNode.cs`（第 79～80 行 `ModifyStatsNode`）：
   * 将 `Attack` 和 `Life` 的默认初始值从 `= NumExpr.Const(0);` 改为 **`= null;`**（`null` 表示不修改该属性）。
2. 打开 `src/KernelV3/Lang/ActionParser.cs`：
   * 在 `ParseDouble`（第 851～858 行）中，改为：
     ```csharp
     Attack = (atk || both)
         ? NumExpr.Mul(NumExpr.Prop(StatKey.Attack, TargetSpec.Item), NumExpr.Const(2))
         : null,
     Life = (def || both)
         ? NumExpr.Mul(NumExpr.Prop(StatKey.Life, TargetSpec.Item), NumExpr.Const(2))
         : null,
     ```
   * 在 `ParseHalve`（第 1330 行 `isLife` 分支）中，设 `Attack = null`，`Life` 里的 `NumExpr.Prop(StatKey.MaxLife, target)` 改为 `NumExpr.Prop(StatKey.MaxLife, TargetSpec.Item)`。
3. 打开 `src/KernelV3/Vm/CardVm.Nodes.cs`（第 199～225 行 `DoModifyStats`）：
   * 将 `atk` 和 `life` 的求值移入 `foreach (var t in targets)` 内部，并绑定 `$item = t`；
   * `StatModOp.Set` 时必须判断 `if (n.Attack != null)` 和 `if (n.Life != null)`，绝不能把 `null` 当成 `0` 覆写！
   * 同步更新 `t.MaxLife`（见上面第二部分 1.3 节代码）。
4. **门禁验证**：
   * 实跑 `81000035 League Enforcer`（`"Super-Evolve: Set the attack of all enemy followers on the field to 4."`）：敌方 2/5 随从结算后必须变成 **4/5 存活在场**（绝不能变成 4/0 死掉）！
   * 实跑 `81000073 Binding Verse`（`"Select an enemy follower on the field, set its defense to 1..."`）：敌方 3/5 随从结算后必须变成 **3/1**（绝不能变成 0/1）！
   * 实跑 `81000036 Culling Verdict`（`"Fanfare: Set your leader's max defense to 1."`）：我方主战者变成 `Life = 1, MaxLife = 1`，随后对其回复 5 点生命，生命值仍为 `1`！

### 🔧 Step 2：修复 `TurnRunner.PlayAsAltMode` 结晶与激奏的 4 个漏洞（修复问题 2）
1. 打开 `src/KernelV3/Vm/RuntimeEntity.cs`：新增 `public Ast.CardDef OriginalDef { get; set; }`。
2. 打开 `src/KernelV3/Vm/CardVm.Nodes.cs`（第 552 行 `ResetToPrintedValues`）：
   * 在方法开头加上：`if (t.OriginalDef != null) { t.Def = t.OriginalDef; t.OriginalDef = null; }`。
3. 打开 `src/KernelV3/Battle/TurnRunner.cs`（`PlayCard` 与 `PlayAsAltMode`）：
   * 在 `PlayCard` 中，把 `if (pp < pay)` 的激奏/结晶分流放到 `if (isFollowerOrAmulet && p.Board.Count >= PlayerState.MaxBoard) return false;` **之前**（避免满场时把激奏法术拦住）；
   * 按第二部分 2.3 节代码重写 `PlayAsAltMode`：
     * 结晶（`!isAccelerate`）时：检查战场未满 5 张 $\rightarrow$ 清空本体随从的 `Attack/Life/MaxLife/Keywords/KeywordValues/Counters` $\rightarrow$ 调用 `_state.MountInnateProperties(card)` $\rightarrow$ 调用 `_state.MoveEntity(card, ZoneRef.Board, playerId)`（不要再重复发 `OnEnterField`！） $\rightarrow$ 发 `OnPlay` $\rightarrow$ **保持 `card.Def = altDef` 留在场上，绝不在 `PlayAsAltMode` 末尾把结晶护符的 `card.Def` 改回 `original`**！
     * 激奏（`isAccelerate`）时：检查 `HasLegalTargetForSpell(card)`，结算完进墓地后再还原 `card.Def = original; card.OriginalDef = null;`。
4. **门禁验证**：
   * 实跑 `81000004 Prostrating Coward`：在只有 2 PP 时打出，断言场上生成的是 `CardKind.Amulet`、无 `Ward/Bane`、`countdown == 3`；经过 3 个我方回合开始后，该护符倒计时归零被破坏，触发谢幕曲在场上召唤出 4/5 带 `Bane` 和 `Ward` 的 `Prostrating Coward` 随从！
   * 实跑 `81000005 Shoddy Plaything`：在只有 2 PP 时打出，断言消耗 2 PP、召唤出 1/3 带 `Ward` 的 `Shoddy Plaything` 随从（且不触发其抽 3 张牌的 Fanfare），原卡进墓地且 `shadow + 1`。

### 🔧 Step 3：补齐 `VmEval.MatchState` 缺失的 4 个 `UnitState` 分支（修复问题 3）
1. 打开 `src/KernelV3/Vm/VmEval.cs`（第 217～240 行 `MatchState` 与第 312 行 `RefMatchState`）：
   * 按第二部分 3.2 节代码，补齐 `UnitState.CostModified`、`UnitState.HasFuse`、`UnitState.HasLastWords`、`UnitState.HasOnSpellboost` 四个分支。
2. **门禁验证**：编译并实跑 `"Fanfare: Draw a follower with Last Words from your deck."` 和 `"Fanfare: Draw a card with Fuse from your deck."`，断言能从牌库精准检索出带谢幕曲/带融合的卡（不抽白板卡）。

### 🔧 Step 4：为 `Spend / Reduce faith / Consume clues to ...` 加上资源充足前置条件（修复问题 4）
1. 打开 `src/KernelV3/Lang/ActionParser.cs`：
   * 在第 198 行（`case "spend":`）、第 225 行（`case "reduce":` 的 `your faith's value` 分支）、第 1429 行（`ParseConsume`）中：
   * 当存在 `"to <后续动作>"`（或逗号后的后续动作）时，按第二部分 4.2 节代码，将 `[扣除计数器节点, ...后续动作]` 包装在 `ConditionalNode { Condition = CompareExpr(ctr >= need), Then = ... }` 中！
2. **门禁验证**：
   * 实跑 `81000007 Sham-Nacha`：当信仰为 `5`（不足 10）时打出，信仰保持 `5` 且 `mode_count` 仍为 `0`；当信仰为 `12`（`>= 10`）时打出，信仰扣为 `2` 且 `mode_count` 变为 `1`！
   * 实跑 `81000051 Investigator's Verdict`：当线索为 `1`（不足 2）时打出，不扣线索且不破坏敌方随从；当线索为 `2` 时打出，线索归 `0` 且破坏敌方最高攻随从！

### 🔧 Step 5：修正 `TargetParser.cs` 后置 `"this match" / "this turn"` 的触发条件（修复问题 5）
1. 打开 `src/KernelV3/Lang/TargetParser.cs`（第 639～668 行）：
   * 按第二部分 5.2 节代码，将后置 `"destroyed"` 移到 `"this match"` / `"this turn"` 之前；
   * 将 `"this match"` 和 `"this turn"` 的匹配条件加上 `history != Core.HistoryScope.None` 守卫（当 `history == None` 时绝不吞 `"this match"` / `"this turn"`，也不改写 `history`）。
2. **门禁验证**：验证 `"If you've Engaged a Clue amulet this turn, draw a card."` 正常编译通过，且不会把 `"a Clue amulet"` 的 `History` 误设为 `DestroyedThisTurn`。

### 🔧 Step 6：在变形/回手/沉默时清理 `_granted` 授予能力 + 支持 `Remove Last Words`（修复问题 6）
1. 打开 `src/KernelV3/Vm/RuntimeEntity.cs`：新增 `public bool LastWordsRemoved { get; set; }`。
2. 打开 `src/KernelV3/Battle/BattleState.cs`：
   * 新增 `public void ClearGrantedAbilities(RuntimeEntity e) => _granted.RemoveAll(x => x.e != null && x.e.EntityId == e.EntityId);`；
   * 在 `TransformEntity(e, intoCardId)` 中调用 `ClearGrantedAbilities(e); e.LastWordsRemoved = false;`。
3. 打开 `src/KernelV3/Vm/CardVm.Nodes.cs` 与 `CardVm.cs`：
   * 在 `ResetToPrintedValues(t)` 中调用 `if (_world is Battle.BattleState bsG) bsG.ClearGrantedAbilities(t); t.LastWordsRemoved = false;`；
   * 在 `DoModifyKeyword` 中：
     * `KeywordOp.SilenceAll` 时调用 `if (_world is Battle.BattleState bsS) bsS.ClearGrantedAbilities(t);`；
     * `KeywordOp.Remove` 且 `string.Equals(n.Keyword.Name, "last words", StringComparison.OrdinalIgnoreCase)` 时，设 `t.LastWordsRemoved = true;`；
   * 在 `CardVm.FlushNextTrigger`（`CardVm.cs:405`）中，若 `ab.Trigger.Event == CoreEvent.OnDestroy && e.LastWordsRemoved` 则 `continue` 跳过！
4. **最终门禁验证**：运行 `VmSelfTest`、`DocAcceptanceTest`、全部 `Regress.*` 以及 `python tools/check_engine.py`，确保 100% 全绿通过！