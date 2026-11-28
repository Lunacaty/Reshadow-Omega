我对你提供的最新仓库（提交 `a80e341`，58 个文件）与附录中的《英文引擎设计3》《52/54/55 号架构蓝图》以及《76-a / b / c / d 四份整改意见》进行了逐行交叉审计。

先给出最直接的**总体审阅结论**：

> ### 总体结论：架构骨架已完成约 80%，但距离「完美落实 a/b/c/d」还有明显差距 —— 存在 4 处「致命级运行时断链」、6 处「76-a/d 点名要求修改但原封未动的编译器装死点」，以及多处「纸老虎式的假验收测试」。
>
> 编码 Agent 确实做了不少工作（如保留 `\n` 分段、区分 `IsDestroy`、引入 `MatchRunner`、为 `CreateEntity` 挂载常驻关键词与初始 `Countdown`、实现土之印单格堆叠等）。
> **但是**，它在编写 `DocAcceptanceTest` 时写出了不少**「只测表面、不测结果」的假断言**，掩盖了底层尚未打通的致命 Bug。例如：
> * **假测试实锤 1（`DocB.cs` 第 193 行 `b-规则6`）**：测试 `Fanfare: Draw a card. Enhance (4): Draw 2 cards.` 时，只断言了 `ppLeft == 1`，**根本没断言手牌抽了几张**！实际上因为 `TurnRunner.PlayCard` 先扣了 4 费，随后 `CardVm.FlushNextTrigger` 里的 `CostExecutor.CanPay` 再次检查 `pp >= 4`（此时剩 1 费 < 4）直接返回 `false`，**这张卡的入场曲和爆能强化在实战中被 100% 拦截跳过，1 张牌都没抽到！**
> * **假测试实锤 2（`DocC.cs` 第 308 行 `c-6.2-4`）**：初始墓场 `shadow = 5`，打出 `Necromancy (3)` 后，断言竟然写的是 **`shadowLeft <= 5`**（哪怕 1 点墓场都没扣，`5 <= 5` 也恒为真）！
> * **假测试实锤 3（`DocA.cs` 第 95 行 `a-病根4`）**：测试 `"Fanfare: Deal damage equal to your leader's attack..."`，这句英文根本不在 `ParseDeal` 支持的语法内，编译结果为空 `""`，而测试里只做了 `sb.Add(p2)`，**压根没有任何 `if` 检查 `p2` 的内容**就宣布通过了！

下面我将为你逐一掀开代码里真实存在的 **10 大偏离与硬伤（附精确文件名与行号）**，随后给出 **6 套根治级修改方案与核心代码设计**。

---

## 一、 深度代码审计：当前仓库的 10 大实锤问题

### 🚨 问题 1（致命级）：`InsteadWeaver.Merge` 覆写了外层 `Trigger` 与外层 `Condition`，导致全卡池 `instead` 卡的基础分支（`Else`）100% 成为死代码！
* **位置**：`src/KernelV3/Lang/InsteadWeaver.cs` 第 160～173 行
* **罪证代码**：
  ```csharp
  var branch = new ConditionalNode
  {
      Condition = cond,
      Then = thenBody,
      Else = prev.Body,
  };
  return new AbilityDef
  {
      Trigger = cur.Trigger, // ← 致命错误 A：用后一句的 Trigger 覆盖了前一句！
      Condition = cond,      // ← 致命错误 B：把内部分支条件 cond 同时挂到了外层 AbilityDef.Condition 上！
      Costs = prev.Costs,
      Body = new List<EffectNode> { branch },
  };
  ```
* **后果推演**：
  1. **基础效果（`Else`）永远无法执行**：以测试集 `81000070 Tidecaller Relic`（`"Fanfare: Deal 2 damage to the enemy leader. If you're in Overflow, deal 4 damage instead."`）为例。合并后的外层 `AbilityDef.Condition` 被设成了 `cond`（`max_pp >= 7`）。当你**未处于觉醒**（如第 3 回合）打出这张卡时，`CardVm.FlushNextTrigger`（第 285 行）检查外层 `ab.Condition` 为 `false`，**直接跳过整条能力**！里面的 `Else` 分支（打 2 血）成了永远走不到的死代码！
  2. **跨时机入场曲直接蒸发**：以测试集 `81000069 Duel of Wits`（`"Fanfare: Restore 2 defense to your leader. Super-Evolve: Restore 4 defense instead."`）为例。`prev.Trigger` 是 `OnPlay`，`cur.Trigger` 是 `OnSuperEvolve`。合并后 `Trigger` 被改成了 `OnSuperEvolve`，导致**从手牌打出这张卡时，`Fanfare` 完全消失**！

---

### 🚨 问题 2（致命级）：`TurnRunner`、`AndCosts`、`EnhanceWeaver` 与 `CostExecutor` 四方打架，`Enhance (N)` 与 `Engage (N)` 陷入「扣费死锁 / 双倍扣费」！
* **位置**：`TurnRunner.cs`（第 195～218、343～346 行）、`EnglishCompiler.cs`（第 970 行 `AndCosts`）、`EnhanceWeaver.cs`（第 113 行）、`CardVm.cs`（第 291 行）
* **后果推演**：
  1. **带基础入场曲的 `Enhance (N)` 卡（经 `EnhanceWeaver` 合并）**：
     * `EnhanceWeaver` 把 `CostKind.UsePp(N)` 留在了外层 `AbilityDef.Costs` 上（第 113 行）。
     * 当你用 4 点 PP 打出 `2费 + Enhance(4)` 的随从时，`TurnRunner.PlayCard` 先扣掉 4 点 PP（剩余 `pp = 0`）。
     * 紧接着触发 `OnPlay`，进入 `CardVm.FlushNextTrigger`（第 291 行），调用 `CostExecutor.CanPay` 检查 `ab.Costs`（要求当前 `pp >= 4`）—— 因为 `pp` 已经是 `0`，**`CanPay` 返回 `false`，整条能力（连基础入场曲在内）被直接跳过**！如果你有 8 点 PP 打出它，就会被 `PlayCard` 扣 4 点、再被 `CostExecutor.Pay` 扣 4 点（**扣双倍费用**）！
  2. **只有单条 `Enhance (N)` 的卡（如测试集 `81000008 Stalwart Recruit`）**：
     * `EnhanceWeaver` 第 29 行写了 `if (abilities.Count < 2) return abilities;`，直接不管单条 `Enhance` 的卡！
     * 于是 `EnglishCompiler.AndCosts` 把 `CostKind.UsePp(4)` 转成了 `Condition: ctr:pp >= 4`（注意读的是扣费后的 `pp`，不是 `pp_at_play`！），同时 `Costs` 里还留着 `UsePp(4)`，同样在 `PlayCard` 扣完费后 100% 判定失败！
  3. **护符 `Engage (N)`（如 `Engage (1): Draw a card.`）**：
     * `TurnRunner.EngageAmulet`（第 345 行）先扣了 1 点 PP，随后 `CardVm.FlushNextTrigger` 里的 `ab.Condition`（`ctr:pp >= 1`）和 `CostExecutor.Pay` **再次检查并扣除 1 点 PP**！你只有 1 点 PP 时启动 `Engage (1)`，钱被扣了，牌却抽不出来！

---

### 🚨 问题 3（致命级）：`CardVm.FlushNextTrigger` 求值 `ab.Condition` 时漏传 `Source` 与 `Trigger`，导致 `<ev>`/`<sev>`、奥义与自身条件全部失明！
* **位置**：`src/KernelV3/Vm/CardVm.cs` 第 285 行
* **罪证代码**：
  ```csharp
  if (_eval.EvalBool(ab.Condition, new VmScope { Controller = e.PlayerId }) == false) continue;
  ```
* **后果推演**：
  1. 在第 285 行构造的临时 `VmScope` 中，**`Source` 是 `null`，`Trigger` 也是 `null`**（真正的 `scope` 要到第 295 行才构造）！
  2. 当求值 `ab.Condition` 时：
     * 所有 `<ev>` / `<sev>` 段落附加的 `HasStateExpr(Evolved/SuperEvolved, TargetSpec.Self)`，因为 `scope.Source == null`，`Resolve(TargetSpec.Self)` 返回空列表 `[]`，**求值恒为 `false`**！
     * 所有 **【奥义 `Skybound Art` / 解放奥义】**（`ctr:skybound_gauge >= 10`），因为 `skybound_gauge` 存在卡牌实体 `e.Counters` 上，而 `VmEval.EvalNum`（第 97 行）需要 `scope.Source != null` 才能读到实体计数器，此时 `scope.Source == null` 退回去读玩家计数器（恒为 `0`），导致**全卡池奥义在实战中永远无法触发**！
     * 所有带 `"if this follower is evolved / damaged"` 或 `"Whenever X enters, if it is evolved"` 的条件，在实战触发时全部求值为 `false`！

---

### 🚨 问题 4（致命级）：`VmEval.ResolveRef` 在过滤与排序历史池时调用 `GetLive`，且 `Random` 模式直接洗掉 `Sort` 结果！
* **位置**：`src/KernelV3/Vm/VmEval.cs` 第 324、345、365 行
* **罪证代码**：
  ```csharp
  // 1. Where 过滤 (第 324 行)：
  var live = _world.GetLive(r.EntityId, r.EntrySerial);
  if (live == null) continue; // ← 墓地/历史池快照的 EntrySerial 已过期，GetLive 永远返回 null！

  // 2. Sort 排序后接 Random (第 357 & 365 行)：
  pool = t.SortDescending ? pool.OrderByDescending(key).ToList() : pool.OrderBy(key).ToList();
  ...
  case SelectMode.Random: return pool.OrderBy(_ => _world.Rng.Next()).Take(Math.Max(0, n)).ToList();
  ```
* **后果推演**：
  1. **【亡者召还 `Reanimate (N)`】在实战中 100% 召唤失败**：随从死掉进墓地时，`BattleState.DestroyEntity` 先拍快照 `snap`（比如 `EntrySerial = 1`），再执行 `e.EntrySerial++`（变成 `2`）。当 `Reanimate (4)` 从 `DestroyedThisMatch` 取出 `snap` 进入 `Where` 过滤（`Cost <= 4 && Kind == Follower`）时，`_world.GetLive(id, 1)` 因为流水号不匹配直接返回 `null`！哪怕流水号匹配，`EvalBool(HasKindExpr)` 内部调的也是 `Resolve()`（只认活体）而非读 `r.Snapshot`！
  2. **`"with the highest attack"` 和 `Reanimate` 的最高费筛选被 `Random` 洗掉**：当目标同时带有 `Sort`（如 `SortKey.Attack, SortDescending = true`）和 `Mode = SelectMode.Random` 时，第 357 行刚排好序，第 365 行立刻用 `OrderBy(_ => Rng.Next()).Take(n)` **把整个候选池重新随机打乱**！导致 `"destroy a random enemy follower with the highest attack"` 变成了「无视最高攻击力，随便乱杀一个敌方随从」；`Reanimate (4)` 也根本不会优先挑最高费随从，且漏了附加 `Departed`（死者）兵种标签！

---

### 🚨 问题 5（严重级）：战斗与对局层的 6 处《超凡世界》规则违背
1. **自动进化（`CardVm.DoEvolve`，`CardVm.Nodes.cs` 第 355 行）漏加属性，且进化不涨手牌奥义槽**：
   * `DoEvolve` 只改了 `t.IsEvolved = true`，**既没检查是否已进化，也没给随从加 `+2/+2`（或超进化 `+3/+3`）**！
   * 无论是手动进化（`TurnRunner.Evolve`）还是自动进化（`CardVm.DoEvolve`），**都没有调用 `BumpSkyboundGauge` 给手牌中的奥义卡 `+1`**！
2. **【毁灭 `Bane`】穿透【屏障 `Barrier`】（`CombatResolver.cs` 第 144 vs 195 行）**：
   * 在第 132 行调用 `ApplyDamage` 时，若防守方有 `Barrier`，第 195 行已经执行了 `target.Keywords.Remove(barrierKey)` 并返回 `0` 伤。
   * 到了第 144 行检查 `bool blockedByBarrier = dealtToDefender == 0 && Has(defender, "barrier");` 时，因为 `barrier` 刚才已经被删掉了，`Has(defender, "barrier")` **永远为 `false`**！导致 `Bane` 撞上 `Barrier` 依然把对方必杀破坏！
3. **有效守护漏判【威慑 `Intimidate`】（`CombatResolver.cs` 第 66 行）**：
   * 依然写着 `.Where(e => Has(e, "ward") && !Has(e, "ambush"))`，漏了 `&& !Has(e, "intimidate")`（《76-c》3.1 节与《76-d》Phase 5 第 5 条明确指出：同时拥有守护与威慑时，守护失效，否则玩家既不能打它也不能打别人，直接死锁）。
4. **分配伤害（`Deal N damage split between...`）仍在用整除（`CardVm.Nodes.cs` 第 166 行）**：
   * `int each = total / targets.Count;` 会导致 7 点伤害分给 2 个随从只打 3+3=6 点（丢 1 点），分给 8 个随从变成 `7 / 8 = 0` 点伤害！未按《76-c》第 5 章第 12 条「按进场顺序依次分配 `min(剩余伤害, 目标当前生命)`」实现。
5. **能力抽牌不走 `DrawCards`、回手不洗白状态、融合材料进墓场**：
   * `ParseDraw` 生成的是 `MoveZoneNode(Deck -> Hand)`，`CardVm.DoMoveZone` 直接调 `MoveEntity`：**不触发 `OnDraw` 事件，牌库抽空时也不触发 `LostByDeckOut` 判负**！
   * `DoMoveZone` 把场上随从移回 `Hand` 时，未重置其生命值、进化状态和临时 Buff。
   * `TurnRunner.FuseCards`（第 378 行）写了 `_state.MoveEntity(m, ZoneRef.Cemetery, playerId)`，违反了《76-c》2.3-C「被融合吞掉的材料卡不进墓场」的铁律。
6. **费用减半（`CostModOp.Halve`）向零截断而非向上取整（`CardVm.Nodes.cs` 第 219 行）**：
   * 写成了 `t.Cost / 2`（1 费变 0 费），违反《76-c》第 5 章第 11 条 `(t.Cost + 1) / 2`（奇数费用减半向上取整）。

---

### 🚨 问题 6（严重级）：《76-a / 76-d》点名要求修复，但代码里原封未动的 6 处编译器硬伤
1. **`E1`（`ConditionCompiler.cs` 第 581 行 `"attacking a follower"`）**：原封未动，依然返回 `new HasStateExpr { State = UnitState.None, Of = TargetSpec.Trigger }`（在 `VmEval` 中恒为 `false`）。
2. **`"takes damage but isn't destroyed"`（`PrefixParser.cs` 第 405 行）**：原封未动，依然返回 `BoolExpr.Not(new HasStateExpr { State = UnitState.None, Of = TargetSpec.Item })`。
3. **`E20`（`EnglishCompiler.BuildVariableExpr` 与 `ConditionCompiler`）**：
   * `"X is the number of cards you returned"`：`_target.TryParse` 吃完 `"cards"` 后停在 `"you returned"`，直接返回了「统计我方场上卡牌数量」！
   * `"if you have at least 4 cards with the same cost in your hand"`：`TargetParser` 不认识 `"with the same cost"`，提前退出，连后面的 `"in your hand"` 都没读到，变成了「场上至少有 4 张卡」！`NumOp.MaxGroupSize` 在整个 `Lang/` 目录下是 **0 引用**！
4. **`E22`（`EnglishCompiler.ParseFuseSwitchTable` 第 711～766 行）**：原封未动，依然把融合变身表 `1: α 2: β 3 or more: γ` 编译成 `ModeDispatchKind.Sequence` 依次凭空召唤 3 个随从！
5. **`E26`（`PrefixParser.TryConsumeFusePrefix` 第 136～147 行）**：原封未动，依然用 `while` 循环把 `"When you've Fused both to this card,"` 白白吞掉，不生成任何条件！
6. **`E11`（`ActionParser.ParseHalve` 第 1277 行）**：虽加了 `isLife` 分支，但把生命值写成了 `NumExpr.Div(NumExpr.Prop(StatKey.Life, TargetSpec.Item), NumExpr.Const(2))`。而在 `DoModifyStats` 执行时，`$item` 根本未绑定，求值结果为 `0`，导致「将敌方主战者生命上限减半」变成**「将敌方主战者当前生命设为 0（当场暴毙）」**！

---
---

## 二、 根治方案与核心代码设计

下面给出针对上述全部问题的 **6 大模块化根治方案与核心 C# 代码示例**。

### 方案 1：重构 `InsteadWeaver` —— 区分「同触发条件替代」与「跨触发覆写」，绝不污染外层 `Condition`

#### 设计要点
1. **同触发时机（`prev.Trigger.Event == cur.Trigger.Event`，如 `Fanfare: Deal 2. If Overflow, deal 4 instead.`）**：
   * 外层 `AbilityDef.Trigger` 保持 `prev.Trigger`；
   * **外层 `AbilityDef.Condition` 必须保持 `prev.Condition`（通常是 `BoolExpr.True`）**！绝不能设成 `cond`，否则 `Else` 分支永远进不去！
   * 若替代条件来自消耗型代价（如 `Necromancy (4) - Deal 4 instead`），只有走 `Then` 分支时才扣除该代价。
2. **跨触发时机（`prev.Trigger.Event != cur.Trigger.Event`）**：
   * **情况 A（`Fanfare: Restore 2. Super-Evolve: Restore 4 instead.`）**：`Fanfare` 是从手牌打出时触发（`OnPlay`），`Super-Evolve` 是超进化时触发（`OnSuperEvolve`）。两者**不能合并成一条能力**！正确做法是：保留 `prev`（`OnPlay: Restore 2`），同时用 `ApplyLens(prev.Body, thenBody)` 补全 `cur` 省略的目标（使 `cur` 变成完整的 `OnSuperEvolve: Restore 4 to your leader`），输出两条独立能力！
   * **情况 B（`Evolve: Summon 1 X. Super-Evolve: Summon 2 instead.`）**：因为手动超进化会同时发出 `OnEvolve` 和 `OnSuperEvolve`，为了防止超进化时触发两次（1+2=3 个），应将 `prev`（`OnEvolve`）加上条件 `Not(HasState(SuperEvolved, Self))`，并将 `cur`（`OnSuperEvolve`）经 `ApplyLens` 补全为 `Summon 2 X`！

#### 核心代码示例（`InsteadWeaver.cs`）
```csharp
private static IEnumerable<AbilityDef> MergeOrSplit(AbilityDef prev, AbilityDef cur, Lexicon lex)
{
    var thenBody = cur.Body
        .Where(n => !(n is MacroNode m && m.Macro.Name == "instead_marker"))
        .ToList();
    thenBody = ApplyLens(prev.Body, thenBody);

    var pev = prev.Trigger?.Event ?? Core.CoreEvent.OnPlay;
    var cev = cur.Trigger?.Event ?? Core.CoreEvent.OnPlay;

    // 1. 跨时机：前句是 Fanfare (OnPlay)，后句是 Evolve / SuperEvolve
    //    说明后句只是借用前句的动作骨架，两者在不同时机各自独立触发！
    if (pev == Core.CoreEvent.OnPlay && (cev == Core.CoreEvent.OnEvolve || cev == Core.CoreEvent.OnSuperEvolve))
    {
        yield return prev;
        yield return new AbilityDef
        {
            Trigger = cur.Trigger,
            Condition = cur.Condition,
            Costs = cur.Costs,
            Body = thenBody,
        };
        yield break;
    }

    // 2. 跨时机：前句是 Evolve，后句是 SuperEvolve (手动超进化会同时发 OnEvolve 和 OnSuperEvolve)
    if (pev == Core.CoreEvent.OnEvolve && cev == Core.CoreEvent.OnSuperEvolve)
    {
        var notSuper = BoolExpr.Not(new HasStateExpr { State = Core.UnitState.SuperEvolved, Of = TargetSpec.Self });
        yield return new AbilityDef
        {
            Trigger = prev.Trigger,
            Condition = BoolExpr.And(prev.Condition, notSuper),
            Costs = prev.Costs,
            Body = prev.Body,
        };
        yield return new AbilityDef
        {
            Trigger = cur.Trigger,
            Condition = cur.Condition,
            Costs = cur.Costs,
            Body = thenBody,
        };
        yield break;
    }

    // 3. 同时机替代：合成 ConditionalNode，外层保持 prev.Trigger 与 prev.Condition！
    var costCond = BuildCostCondition(cur.Costs, lex);
    var cond = costCond != null
        ? (cur.Condition != null && cur.Condition is not ConstBoolExpr ? BoolExpr.And(cur.Condition, costCond) : costCond)
        : cur.Condition;

    // 若 cur 带有消耗型代价（如 Necromancy / Earth Rite），在 Then 分支头部插入扣费节点
    var thenWithCost = PrependCostPayment(cur.Costs, thenBody, lex);

    yield return new AbilityDef
    {
        Trigger = prev.Trigger,
        Condition = prev.Condition, // 🔥 绝不能写成 cond，否则 Else 分支永远无法执行！
        Costs = prev.Costs,
        Body = new List<EffectNode>
        {
            new ConditionalNode { Condition = cond, Then = thenWithCost, Else = prev.Body }
        },
    };
}
```

---

### 方案 2：理顺 `Enhance` / `Engage` 费用管线（消除四方打架）

#### 设计要点
1. **谁负责扣 PP？**
   * `Enhance (N)` 的 PP 在 `TurnRunner.PlayCard` 出牌时**已经按最高可付档位扣除**，并把出牌前的可用 PP 记入了 `pp_at_play` 计数器。
   * `Engage (N)` 的 PP 在 `TurnRunner.EngageAmulet` 启动护符时**已经扣除**。
   * 因此：**`EnglishCompiler.AndCosts` 和 `CostExecutor` 绝对不能再去检查或扣除 `CostKind.UsePp`（`pp`）**！否则必然在扣完费后判定失败或扣双倍费用！
2. **单条 `Enhance (N)` 能力（无基础 Fanfare，如 `Stalwart Recruit`）**：
   * 在 `EnglishCompiler.AndCosts` 中，将 `CostKind.UsePp`（当 `Label == "enhance"` 时）映射为比较 **`ctr:pp_at_play >= Amount`**（而不是 `ctr:pp >= Amount`）！当 `Label == "engage"` 时，不生成 `ctr:pp` 条件（由 `EngageAmulet` 入口检查）。
   * 在 `CostExecutor.CanPay` 和 `CostExecutor.Pay` 中，将 `case CostKind.UsePp:` 设为空操作（`break;`），只让 `CostExecutor` 负责 `Necromance`（唤灵扣墓场）和 `DestroyAlly`（土之秘术扣土之印）！

#### 核心代码示例（`EnglishCompiler.cs` & `CostExecutor.cs`）
```csharp
// 1. EnglishCompiler.AndCosts (第 964 行)：
var expr = c.Kind switch
{
    CostKind.TurnPlayCount  => Compare("combo", c.Amount),
    CostKind.MatchPlayCount => Compare("rally", c.Amount),
    CostKind.Necromance     => Compare("shadow", c.Amount),
    CostKind.DestroyAlly    => Compare("earth_sigil", c.Amount),
    // 🔥 Enhance 必须读出牌前的 pp_at_play！Engage 由 EngageAmulet 检查，不加后置 pp 条件！
    CostKind.UsePp => string.Equals(c.Label, "enhance", StringComparison.OrdinalIgnoreCase)
        ? Compare("pp_at_play", c.Amount)
        : null,
    _ => null,
};

// 2. CostExecutor.cs：UsePp 已由 PlayCard / EngageAmulet 支付，此处不再拦截或二次扣费
case CostKind.UsePp:
    break;
```

---

### 方案 3：修复 `CardVm.FlushNextTrigger` 作用域与 `VmEval` 快照求值、极值随机与分伤管线

#### 设计要点
1. **`CardVm.FlushNextTrigger`（`CardVm.cs` 第 285 行）**：先把完整的 `scope`（含 `Source = EntityRef.From(e)`, `Trigger = ev.Subject`, `Event = ev`）构造出来，再传给 `_eval.EvalBool(ab.Condition, scope)`！
2. **`VmEval` 支持对离场/墓地快照（`EntitySnapshot`）做 `Where` 过滤与 `Sort` 排序**：
   * 在 `ResolveRef` 中，不要因为 `_world.GetLive(...) == null` 就丢弃候选引用 `r`（当 `r.Snapshot != null` 时照常绑定到 `$item` 求值）！
   * 在 `EvalBool` 的 `HasKindExpr`、`HasTraitExpr`、`HasClanExpr`、`HasKeywordExpr`、`HasStateExpr` 中，改用 `ResolveRef(t, scope)` 读取 `r.Snapshot`（优先取活体，若已离场则取 `Snapshot`），彻底打通 `Reanimate (N)` 和墓地/历史池查询！
3. **修复 `Sort` + `SelectMode.Random` 的极值同分抽选**：
   * 当 `t.Sort != SortKey.None` 且 `t.TopN == 0` 且 `t.Mode == SelectMode.Random` 时（如 `"a random enemy follower with the highest attack"` 或 `"Reanimate (4)"`），先算出排在第一位的极值 `bestVal = key(pool[0])`，将 `pool` 收缩为所有 `key(r) == bestVal` 的并列第一名集合，再从中随机抽取 `n` 个！

#### 核心代码示例（`CardVm.cs` & `VmEval.cs`）
```csharp
// 1. CardVm.FlushNextTrigger (第 280～303 行)：先建完整 scope，再判 Condition！
var scope = new VmScope
{
    Owner = ZoneScope.Self,
    Controller = e.PlayerId,
    Source = EntityRef.From(e),
    Trigger = ev.Subject,
    Event = ev,
};
if (!_eval.EvalBool(ab.Condition, scope)) continue;

// 2. VmEval.ResolveRef (第 318～368 行)：支持快照过滤 + 极值同分随机抽选
if (t.Where != null && !(t.Where is ConstBoolExpr { Value: true }))
{
    var filtered = new List<EntityRef>();
    foreach (var r in pool)
    {
        if (_world.GetLive(r.EntityId, r.EntrySerial) == null && r.Snapshot == null) continue;
        var sub = scope.Derive();
        sub.BindRefs(TargetSpec.SlotItem, new[] { r });
        if (EvalBool(t.Where, sub)) filtered.Add(r);
    }
    pool = filtered;
}

if (t.Sort != SortKey.None && pool.Count > 0)
{
    int KeyOf(EntityRef r)
    {
        var s = _world.GetLive(r.EntityId, r.EntrySerial)?.TakeSnapshot() ?? r.Snapshot;
        if (s == null) return 0;
        return t.Sort switch
        {
            SortKey.Attack => s.Attack,
            SortKey.Life => s.Life,
            SortKey.Cost => s.Cost,
            SortKey.BaseCost => s.BaseCost,
            SortKey.AttackDiff => s.Attack - s.BaseAttack,
            _ => 0,
        };
    }
    pool = t.SortDescending ? pool.OrderByDescending(KeyOf).ToList() : pool.OrderBy(KeyOf).ToList();

    // 🔥 若是取极值 ("with the highest attack" / Reanimate)，且未指定 TopN，
    //    则只保留并列极值的第一梯队，防止后续 SelectMode.Random 把非极值目标洗进来！
    if (t.TopN == 0 && t.Mode == SelectMode.Random)
    {
        int best = KeyOf(pool[0]);
        pool = pool.Where(r => KeyOf(r) == best).ToList();
    }
}
```

#### 补充：`CardVm.DoDamage` 的顺序分配伤害（`IsSplit`）实现
```csharp
if (n.IsSplit && targets.Count > 0)
{
    int remaining = total;
    var barrierKw = Schema.Keyword("barrier");
    foreach (var t in targets)
    {
        if (remaining <= 0) break;
        if (t.Life <= 0 && t.Zone == ZoneRef.Board) continue;
        // 分配额度 = min(剩余伤害, 目标当前生命值)；即便目标有屏障，也消耗等量分配额度
        int alloc = t.Zone == ZoneRef.Leader ? remaining : Math.Min(remaining, Math.Max(1, t.Life));
        remaining -= alloc;
        ApplyDamage(t, alloc, n.IsAbility, scope);
    }
}
```

---

### 方案 4：修复战斗与进化状态机的 5 处细节漏洞

1. **`CombatResolver.ExecuteCombat` 修复 `Bane` vs `Barrier` 判定（第 132～146 行）**：
   * 在调用 `ApplyDamage` **之前**先记录 `bool hadBarrier = Has(defender, "barrier");`！
   * 第 144 行改为：`bool blockedByBarrier = dealtToDefender == 0 && hadBarrier;`。
2. **`CombatResolver.CanAttack` 补上威慑守护失效（第 66 行）**：
   * 改为 `.Where(e => Has(e, "ward") && !Has(e, "ambush") && !Has(e, "intimidate"))`。
3. **手动/自动进化统一加属性并推进手牌奥义槽（`TurnRunner.Evolve` & `CardVm.DoEvolve`）**：
   * 在 `TurnRunner.Evolve` 中调用 `BumpSkyboundGauge(playerId)`；
   * 在 `CardVm.DoEvolve` 中：若 `t.IsEvolved` 已为真则跳过；否则普通进化加 `+2/+2`、超进化加 `+3/+3`，并给 `t.PlayerId` 手牌中带奥义的卡 `skybound_gauge + 1`。
4. **能力抽牌走 `DrawCards` & 回手洗白状态（`CardVm.DoMoveZone`）**：
   * 当 `n.ToZone == ZoneRef.Hand && n.Target.Zone == ZoneRef.Deck && n.Target.Mode == SelectMode.First`（普通牌库顶抽牌）时，直接调用 `_world.DrawCards(playerId, count)`（确保牌库抽空判负与触发 `OnDraw`）！
   * 当从 `Board` 移回 `Hand` 时，将 `t.Attack = t.Def.BaseAttack; t.Life = t.MaxLife = t.Def.BaseLife; t.Cost = t.Def.BaseCost; t.IsEvolved = t.IsSuperEvolved = t.IsSilenced = false; t.TempModifiers.Clear();`。
5. **`TurnRunner.FuseCards` 材料移除（第 378 行）**：
   * 不要调 `_state.MoveEntity(m, ZoneRef.Cemetery, playerId)`，改为从 `Hand` 移除并将 `m.Zone = ZoneRef.None`（同时记录到 `baseCard` 的融合历史中）。

---

### 方案 5：彻底清零《76-a / 76-d》遗留的 6 处编译器装死点

请让编码 Agent 直接按以下代码替换那 6 处未完成的逻辑：

```csharp
// 1. ConditionCompiler.cs (第 581 行) —— 修复 E1 "attacking a follower"
if (c.MatchWord("attacking"))
{
    var atkTgt = new TargetParser(lex).TryParse(c);
    var opposing = new TargetSpec { SourceKind = TargetSourceKind.Slot, Slot = TargetSpec.SlotOpposing, Mode = SelectMode.All };
    return new HasKindExpr { Kind = CardKind.Follower, Of = opposing };
}

// 2. ConditionCompiler.cs (第 485 行 "you have at least N ...") —— 修复 E20 "cards with the same cost in your hand"
if (c.MatchPhrase("you", "have"))
{
    bool atLeast = c.MatchPhrase("at", "least");
    int n = ReadNumber(c);
    if (c.MatchPhrase("cards", "with", "the", "same", "cost", "in", "your", "hand"))
    {
        return new CompareExpr
        {
            Left = new NumExpr { Op = NumOp.MaxGroupSize, Of = TargetSpec.InZone(ZoneRef.Hand, ZoneScope.Self) },
            Op = CompareOp.Ge,
            Right = NumExpr.Const(n),
        };
    }
    ...
}

// 3. EnglishCompiler.BuildVariableExpr (第 858 行) —— 修复 E20 "the number of cards you returned / discarded"
if (c.MatchPhrase("the", "number", "of"))
{
    if (joined.Contains("you returned") || joined.Contains("you discarded") || joined.Contains("destroyed by this ability"))
        return NumExpr.CountOf(TargetSpec.Created);
    ...
}

// 4. PrefixParser.TryConsumeFusePrefix (第 136 行) —— 修复 E26 "When you've Fused both to this card"
if (cur.Current.IsAnyWord("when", "whenever"))
{
    int probe = cur.Position;
    cur.Advance();
    if (cur.Current.IsAnyWord("you've", "you"))
    {
        bool fusedBoth = false;
        while (!cur.IsAtEnd && cur.Current.Kind != TokKind.Comma)
        {
            if (cur.Current.IsWord("both")) fusedBoth = true;
            cur.Advance();
        }
        if (cur.Current.Kind == TokKind.Comma) cur.Advance();
        if (fusedBoth)
        {
            b.Condition = BoolExpr.And(b.Condition, new CompareExpr
            {
                Left = NumExpr.Ctr(_lex.Counter("fuse_count")),
                Op = CompareOp.Ge,
                Right = NumExpr.Const(2),
            });
        }
    }
    else cur.Seek(probe);
}

// 5. ActionParser.ParseHalve (第 1270 行) —— 修复 E11 减半主战者最大生命值
if (isLife)
{
    return new List<EffectNode>
    {
        new ModifyStatsNode
        {
            Target = target,
            Op = StatModOp.Set,
            Attack = null,
            // 🔥 用 target 而不是未绑定的 TargetSpec.Item，且取 MaxLife 向上取整！
            Life = NumExpr.Div(NumExpr.Add(NumExpr.Prop(StatKey.MaxLife, target), NumExpr.Const(1)), NumExpr.Const(2)),
        },
    };
}
```

---

## 三、 验收测试整改要求（加固 `DocAcceptanceTest`）

为了防止编码 Agent 再次用「只测 `ppLeft == 1` 或 `shadowLeft <= 5`」蒙混过关，请要求它在修完上述代码后，将 `DocAcceptanceTest` 中的以下 4 条断言收紧为**真实业务结果断言**：

1. **`DocB.cs` `b-规则6`（Enhance 强制高档）**：
   * 不仅要断言 `left == 1`，**必须同时断言 `st.EnumerateZone(ZoneRef.Hand, 0).Count() == 3`**（基础抽 1 张 + Enhance(4) 抽 2 张 = 实打实抽上 3 张牌）！
2. **`DocC.cs` `c-6.2-4`（Necromancy 扣除墓场）**：
   * 将 `shadowLeft <= 5` 改为 **`shadowLeft == 2 && st.EnumerateZone(ZoneRef.Hand, 0).Count() == 1`**（必须实打实扣掉 3 点墓场，并抽到 1 张牌）！
3. **新增 `InsteadWeaver` 双分支实战门禁**：
   * 针对测试集 `81000070 Tidecaller Relic`（`"Fanfare: Deal 2 damage to the enemy leader. If you're in Overflow, deal 4 damage instead."`）：
     * 在 `max_pp = 3`（未觉醒）时打出，断言敌方主战者生命值从 `20` 变为 **`18`**（验证 `Else` 分支未死锁）；
     * 在 `max_pp = 7`（已觉醒）时打出，断言敌方主战者生命值从 `18` 变为 **`14`**（验证 `Then` 分支替代生效，不会打 2+4=6 血）。
4. **新增 `Reanimate (4)` 实战门禁**：
   * 先在场上生成 1 个 2 费随从和 1 个 4 费随从，调用 `st.DestroyEntity` 将两者破坏送入墓场（此时 `EntrySerial` 已递增），再执行编译出的 `"Fanfare: Reanimate (4)."`，断言我方战场上成功召唤出了那个 **4 费随从**（验证历史池快照过滤与最高费极值抽选真正跑通）。