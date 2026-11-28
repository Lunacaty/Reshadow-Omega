我已对最新提交（`ec291e0`）进行了全仓复审，并对照附录中的全部五份文档（《英文引擎设计3》《Gemini针对52号文档的回答》《76-a》《76-b》《76-c》）以及 `testset_cards.json` / `testset_lexicon.json` 的全部 97 张测试卡做了逐行核验。

---

# 第一部分：总体审计结论

### 1. 上一轮 6 步 SOP 的落实评估
* ✅ **已真正修好的部分**：
  * `ModifyStatsNode` 的 `Attack / Life` 默认值已改为 `null`，`DoModifyStats` 已移入循环内绑定 `$item` 求值，单改攻/防不再把另一项清零；
  * `TurnRunner.PlayAsAltMode` 的结晶分支已清空随从身材与词条、不再当场把 `card.Def` 覆写回本体随从，且激奏已移到满场拦截之前；
  * `ActionParser.PayThenDo` 已为 `spend / reduce faith / consume clues` 加上 `ConditionalNode` 资源充足前置守卫；
  * `VmEval.MatchState` 已补上 `CostModified / HasFuse / HasLastWords / HasOnSpellboost`；
  * `BattleState.ClearGrantedAbilities` 已在变身、回手、沉默时清理授予能力。

### 2. 🚨 为什么还有问题？—— 抓出最后 **5 个「假修好 / 半截子」深层 Bug**
这个 Agent 有一个典型毛病：**改了 A 处，却忘了和它紧挨着的 B 处（或者用错了 C# 的引用相等 `==`）**。
本轮核对测试集 97 张卡的运行期行为与附录文档时，抓出了以下 **5 个实打实的真 Bug**：

1. **🔥 Bug 1（76-a E8 死灰复燃）：`ActionParser.cs:145` 写了 `ms.Target == TargetSpec.Self`，但 `TargetSpec.Self` 是每次 `=> new()` 的属性且未重载 `==`，引用比较恒为 `false`！** 导致测试卡 `81000039 Twin-Faced Trickster`（`"Whenever you Engage a Clue amulet, swap this follower's attack and defense and give it +1/+0"`）后半句的 `it` 依然错误指向了 Clue 护符（`$trigger`），随从自己根本没加到 `+1/+0`！
2. **🔥 Bug 2（76-c 第 5 章第 2/3 条 & 测试卡 `81000071` 彻底失效）：`DoMoveZone` 放逐不发 `OnBanish`、重复发两次 `OnLeaveField`，且 `CardVm.MatchesTrigger` 的 `graveSelf` 漏了 `OnDiscard / OnBanish`！** 导致测试卡 `81000071 Eld Lance Fragment`（`"When this card is discarded..."`）和《76-c》6.2-2 的 Clue 护符（`"When this card is banished..."`）在运行时 **100% 永不触发**！
3. **🔥 Bug 3（《对52号文档的回答》帧栈挂起契约漏洞）：`DoSelect` 与 `ResolveOrBlock` 仅靠 `scope.Read(slot).Count > 0` 判断玩家是否已选过目标！** 一旦同一条能力里有两次 `Select`（或两次 `Choose`），第二次 `Select` 看到第一次留下的 `$selected` 非空，**直接跳过玩家选择，把第二个效果打在第一个目标身上**！且 `DoSelect` 漏掉了 `IsProtectedAmulet`（土之印/Clue 免点选）过滤！
4. **🔥 Bug 4（76-c 第 2.4 节 & 第 5 章细节漏洞）：`BattleState.ExpireOn` 撤销临时生命加成时未扣回 `MaxLife` + `Remove Last Words` 未拦截 `_granted` 授予的谢幕曲 + `CombatResolver` 的 `OnAttack` 漏传 `Object = defender` + 反击 `Bane` 未判攻击方 `Barrier`！**
5. **🔥 Bug 5（测试卡 `81000042 Purifying Light` 炸穿牌库 Bug + Step 5 尾巴）：`TargetParser` 吃掉 `"duplicates"` 却没留过滤标记，导致 `"Banish all duplicates from your deck"` 把整副牌库 40 张牌全放逐光了！** 且 `TargetParser.cs:639` 仍在 `history == None` 时无条件吞 `"this turn"`，`ConditionCompiler.cs:151` 仍用 `while (!c.IsAtEnd) c.Advance()` 吞掉 `"or less"`！

下面逐一给出这 5 个问题的罪证代码、解决思路与核心代码。

---
---

# 第二部分：5 个问题的深度解剖、解决思路与核心代码

---

## 🔥 问题 1（严重级）：`ActionParser.cs:145` 用 `==` 比较两个 `new TargetSpec()` 实例，恒为 `false`，导致 `81000039 Twin-Faced Trickster`（76-a E8）依然把 `+1/+0` 加给了护符！

### 1.1 罪证代码
打开 `src/KernelV3/Ast/TargetSpec.cs` 第 48 行和第 153 行：
```csharp
public sealed class TargetSpec // <--- 注意：这是 class，没有重写 Equals 和 == ！
{
    ...
    public static TargetSpec Self => new() // <--- 每次访问 TargetSpec.Self 都会 new 一个新实例！
    {
        SourceKind = TargetSourceKind.Slot, Slot = SlotSelf,
        Mode = Core.SelectMode.All,
    };
```
再打开 `src/KernelV3/Lang/ActionParser.cs` 第 144～146 行：
```csharp
case EvolveNode: _target.MarkBound(TargetSpec.SlotSelf); break;
case ModifyStatsNode ms when ms.Target == TargetSpec.Self: _target.MarkBound(TargetSpec.SlotSelf); break;
case ModifyKeywordNode mk when mk.Target == TargetSpec.Self: _target.MarkBound(TargetSpec.SlotSelf); break;
```

### 1.2 为什么这是 100% 死代码？
在 C# 中，`TargetSpec` 是 `class` 且未重载 `operator ==`，因此 `ms.Target == TargetSpec.Self` 执行的是 **`object.ReferenceEquals`（引用地址比较）**！
而 `TargetSpec.Self` 是一个 `=> new()` 属性，每次访问都会 `new` 一个新对象！
所以 `ms.Target == TargetSpec.Self` 和 `mk.Target == TargetSpec.Self` **在任何情况下都恒等于 `false`**！

我们来看看测试集 `81000039 Twin-Faced Trickster`（也就是《76-a》点名的 **E8**）会发生什么：
> `"Whenever you Engage a Clue amulet, swap this follower's attack and defense and give it +1/+0."`
1. 前缀 `"Whenever you Engage a Clue amulet,"` 把 `_target.DefaultPronounSlot` 设为了 `$trigger`（指向被启动的 Clue 护符）。
2. 前半句 `"swap this follower's attack and defense"` 产出了 `ModifyStatsNode { Target = TargetSpec.Self, Op = StatModOp.Swap }`。
3. 到了 `ActionParser.cs:145`：`ms.Target == TargetSpec.Self` 因为是两个不同的 `new TargetSpec()` 实例，结果是 **`false`**！`SlotSelf` **根本没有被登记进 `_target.BoundSlots`**！
4. 后半句 `"and give it +1/+0"` 解析 `"it"` 时，去查 `BoundSlots.Contains(SlotSelf)` 为 **`false`**，于是回退到了 `DefaultPronounSlot`（**`$trigger`，即那个没有攻击力的 Clue 护符**）！
5. 实战跑起来：`Twin-Faced Trickster` 1/5 交换攻防变成 5/1 后，**`+1/+0` 加到了 Clue 护符头上，随从自己停在 5/1（期望是 6/1）**！

### 1.3 ✅ 正确解决思路与核心代码
在 `ActionParser.cs` 第 144～147 行，写一个静态辅助函数 `IsSelfTarget(TargetSpec t)` 按字段判断 `SourceKind == TargetSourceKind.Slot && Slot == TargetSpec.SlotSelf`：
```csharp
private static bool IsSelfTarget(TargetSpec t)
    => t != null && t.SourceKind == TargetSourceKind.Slot && t.Slot == TargetSpec.SlotSelf;
```
然后在 `switch (nd)` 中：
```csharp
case EvolveNode: _target.MarkBound(TargetSpec.SlotSelf); break;
case ModifyStatsNode ms when IsSelfTarget(ms.Target): _target.MarkBound(TargetSpec.SlotSelf); break;
case ModifyKeywordNode mk when IsSelfTarget(mk.Target): _target.MarkBound(TargetSpec.SlotSelf); break;
```

---

## 🔥 问题 2（严重级）：`DoMoveZone` 与 `MatchesTrigger` 的三连漏洞，导致 `"When this card is discarded"`（测试卡 `81000071`）与 `"When this card is banished"`（76-c 6.2-2）运行时 100% 永不触发！

### 2.1 罪证代码
请把 `CardVm.Nodes.cs`（第 528～547 行）和 `CardVm.cs`（第 509～518 行）对照起来看：

**罪证 A & B（`src/KernelV3/Vm/CardVm.Nodes.cs` 第 528～532 行 `DoMoveZone`）**：
```csharp
if (fromBoard && n.ToZone != ZoneRef.Board)
    _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnLeaveField, Subject = EntityRef.From(t) });
_world.MoveEntity(t, n.ToZone, t.PlayerId);
```
1. **重复发两次 `OnLeaveField`**：`BattleState.MoveEntity`（`BattleState.cs:543`）在 `leftBoard` 时**已经发了一次 `OnLeaveField`**！而 `DoMoveZone` 第 530 行在调 `MoveEntity` 之前又手发了一次！导致任何卡牌效果引起的回手、放逐、回牌库都会触发**两次** `OnLeaveField`！
2. **放逐漏发 `OnBanish`**：当卡牌效果执行 `Banish`（`MoveZoneNode { ToZone = ZoneRef.Banished }`，如测试卡 `81000020 Ghost`、`81000043 Meticulous Inquisitor`、`81000074 Piercing Verdict`）时，`DoMoveZone` 只调了 `_world.MoveEntity(t, ZoneRef.Banished, t.PlayerId)`，**既没有调 `BanishEntity(t)`，也没有发 `CoreEvent.OnBanish`**！导致一切能力放逐都静默吞掉了 `OnBanish` 事件！

**罪证 C（`src/KernelV3/Vm/CardVm.cs` 第 509～518 行 `MatchesTrigger`）**：
```csharp
bool graveSelf = need == ZoneRef.Board
                 && (owner.Zone == ZoneRef.Cemetery
                     || owner.Zone == ZoneRef.Banished
                     || (owner.Zone == ZoneRef.None && owner.Def?.Kind == CardKind.Crest))
                 && (ev.Kind == CoreEvent.OnDestroy || ev.Kind == CoreEvent.OnLeaveField) // <--- 漏了 OnBanish 和 OnDiscard！！
                 && ev.Subject != null
                 && ev.Subject.Value.EntityId == owner.EntityId
                 && ev.Subject.Value.EntrySerial == owner.EntrySerial;
if (owner.Zone != need && !graveSelf && !(need == ZoneRef.Board && ActsAsOnField(ev, owner)))
    return false;
```
看测试集里的 `81000071 Eld Lance Fragment`：
> `"When this card is discarded, if its cost is 4, add a Kindled Blade to your hand."`
* 它被弃掉时，先通过 `MoveEntity` 从 `Hand` 移入 `ZoneRef.Cemetery`，然后才发出 `CoreEvent.OnDiscard`。
* 当 `CardVm` 处理 `OnDiscard` 时，这张卡**已经在 `ZoneRef.Cemetery`（墓地）里了**！
* 而它的 `Trigger.ActiveZone` 默认是 `Board`（`need == ZoneRef.Board`）。
* 到了 `MatchesTrigger` 第 513 行：因为 `graveSelf` 只放行了 `OnDestroy` 和 `OnLeaveField`，**没放行 `CoreEvent.OnDiscard` 和 `CoreEvent.OnBanish`**，`graveSelf` 为 `false`，第 517 行直接 `return false`！
* **结果**：全游戏所有写着 `"When this card is discarded, ..."`（`81000071`）和 `"When this card is banished, ..."`（《76-c》6.2-2 Clue 护符）的卡，在运行时 **100% 永远不会触发**！

### 2.2 ✅ 正确解决思路与核心代码
1. **在 `CardVm.Nodes.cs` 的 `DoMoveZone`（第 520～548 行）中**：
   * 若 `n.ToZone == ZoneRef.Banished` 且 `_world is Battle.BattleState bsBanish`，直接调用 `bsBanish.BanishEntity(t);`（它内部会调 `MoveEntity` 发一次 `OnLeaveField` 并补发 `OnBanish`）；若是 `MemoryWorld`，则 `MoveEntity` 后补发 `OnBanish`。
   * 删掉 `DoMoveZone` 第 529～530 行多余的 `_world.EmitEvent(OnLeaveField)`（仅在 `_world is not Battle.BattleState` 即 `MemoryWorld` 时才由 `DoMoveZone` 发 `OnLeaveField`，因为 `BattleState.MoveEntity` 已经统一发了）。
2. **在 `CardVm.cs` 第 509～518 行的 `MatchesTrigger` 中**：
   将 `OnBanish` 和 `OnDiscard` 加入 `graveSelf` 离场自身事件白名单：
   ```csharp
   bool graveSelf = need == ZoneRef.Board
                    && (owner.Zone == ZoneRef.Cemetery
                        || owner.Zone == ZoneRef.Banished
                        || (owner.Zone == ZoneRef.None && owner.Def?.Kind == CardKind.Crest))
                    && (ev.Kind == CoreEvent.OnDestroy
                        || ev.Kind == CoreEvent.OnLeaveField
                        || ev.Kind == CoreEvent.OnBanish
                        || ev.Kind == CoreEvent.OnDiscard)
                    && ev.Subject != null
                    && ev.Subject.Value.EntityId == owner.EntityId
                    && ev.Subject.Value.EntrySerial == owner.EntrySerial;
   ```

---

## 🔥 问题 3（严重级）：同一能力内有两次 `Select`（或两次 `Choose`）时，第二次 `Select` 误把第一次留在 `$selected` 里的结果当成「玩家已选过」而直接跳过！且 `DoSelect` 漏了 `IsProtectedAmulet` 过滤！

### 3.1 罪证代码
打开 `src/KernelV3/Vm/CardVm.Nodes.cs` 看第 56～66 行（`ResolveOrBlock`）和第 113～126 行（`DoSelect`）：
```csharp
private bool DoSelect(SelectTargetNode n, VmFrame frame)
{
    // 玩家已经选过（槽位已被 SubmitChoice 绑定）—— 直接放行，不要再次挂起
    if (frame.Scope.Read(n.OutSlot).Count > 0) return false;
```
**推演一下这有多可怕**：
假设一张卡写着：
> `"Engage: Select an allied follower on the field and give it Rush. Select an enemy follower on the field and deal it 2 damage."`
1. 第 1 句 `SelectTargetNode(allied follower)`（位于 `frame.Ip == 0`）挂起等待玩家选择，玩家选了我方随从 A，`$selected` 被绑定为 `[随从 A]`。
2. `frame.Ip == 1` 给 `$selected`（随从 A）加上 `Rush`。
3. 接着 `frame.Ip` 推进到 `2`，执行第 2 句 `SelectTargetNode(enemy follower)`！
4. `DoSelect` 第一行检查：`if (frame.Scope.Read("$selected").Count > 0) return false;` —— **因为 `$selected` 里还留着第 1 句选的 `[随从 A]`，`DoSelect` 误以为玩家已经为第 2 句选过目标了，直接 `return false` 跳过选择**！
5. 紧接着 `frame.Ip == 3` 执行 `DealDamageNode(Target = $selected, 2)` —— **直接把 2 点伤害打在了你自己的 `[随从 A]` 头上**！

此外，对比 `ResolveOrBlock`（第 78 行）和 `DoSelect`（第 120 行）：
* `ResolveOrBlock` 过滤了 `if (live != null && _world is Battle.BattleState bs && bs.IsProtectedAmulet(live)) return false;`（土之印和 Clue 护符不能被能力选中）；
* **而 `DoSelect` 完全漏写了这行 `IsProtectedAmulet` 过滤**！`TurnRunner.CountLegalTargets`（`TurnRunner.cs:414`）在预检法术是否有合法手选目标时，也漏了 `IsProtectedAmulet` 和 `spec.Where` 条件过滤！

### 3.2 ✅ 正确解决思路与核心代码
1. **在 `VmFrame.cs` 中增加一个字段记录「刚刚完成玩家选择的指令下标」**：
   ```csharp
   /// <summary>刚刚通过 SubmitChoice 完成选择的指令下标（未完成时为 -1）。</summary>
   public int ResolvedChoiceIp { get; set; } = -1;
   ```
2. **在 `CardVm.SubmitChoice`（`CardVm.cs:322`）中**：
   绑定完 `Pending.Slot` 后，记下 `frame.ResolvedChoiceIp = frame.Ip;`。
3. **在 `CardVm.Nodes.cs` 的 `DoSelect` 和 `ResolveOrBlock` 中**：
   * 只有当 `frame.ResolvedChoiceIp == frame.Ip` 时，才代表「当前这条指令刚刚由玩家选完重入」，此时重置 `frame.ResolvedChoiceIp = -1;` 并直接放行/读取 `scope.Read(slot)`！
   * 否则（说明这是一条全新的 `SelectTargetNode` 或 `Choose` 节点），**先调用 `frame.Scope.Clear(slot)` 清掉旧槽位**，再去筛选候选池！
   * 在 `DoSelect` 的候选过滤中补上 `IsProtectedAmulet` 检查（与 `ResolveOrBlock` 对齐），并在 `max > candidates.Count` 时钳制 `max = candidates.Count`：
   ```csharp
   private bool DoSelect(SelectTargetNode n, VmFrame frame)
   {
       if (frame.ResolvedChoiceIp == frame.Ip)
       {
           frame.ResolvedChoiceIp = -1;
           return false;
       }
       frame.Scope.Clear(n.OutSlot);

       var candidates = _eval.Resolve(n.Target, frame.Scope);
       var controller = frame.Scope.ResolvePlayer(Core.ZoneScope.Self);
       var ambushKw = Schema.Keyword("ambush");
       var auraKw = Schema.Keyword("aura");
       candidates = candidates.Where(c =>
       {
           if (c == null || c.Zone != ZoneRef.Board) return true;
           if (_world is Battle.BattleState bs && bs.IsProtectedAmulet(c)) return false;
           if (c.PlayerId == controller) return true;
           return !c.Keywords.Contains(ambushKw) && !c.Keywords.Contains(auraKw);
       }).ToList();

       if (candidates.Count == 0) return false;

       if (n.Target.Mode == SelectMode.Choose)
       {
           int min = 1;
           int max = n.Target.Count != null ? _eval.EvalNum(n.Target.Count, frame.Scope) : 1;
           if (max <= 0) max = 1;
           if (max > candidates.Count) max = candidates.Count;
           return Block(new PendingChoice
           {
               Player = frame.Scope.Owner,
               Kind = ChoiceKind.SelectTarget,
               Candidates = candidates.Select(c => c.EntityId).ToList(),
               MinSelect = min,
               MaxSelect = max,
               Slot = n.OutSlot,
               Prompt = "请选择目标",
           });
       }

       frame.Scope.Bind(n.OutSlot, candidates);
       return false;
   }
   ```
   （同理在 `ResolveOrBlock` 中传入 `VmFrame frame`，用 `frame.ResolvedChoiceIp == frame.Ip` 替代 `scope.Read(slot).Count > 0`；在 `TurnRunner.CountLegalTargets` 中改用 `new VmEval(_state).ResolveRef(spec, new VmScope { Owner = ZoneScope.Self, Controller = playerId })` 并过滤 `IsProtectedAmulet` 与敌方 `ambush / aura`）。

---

## 🔥 问题 4（中等级）：4 处战斗与状态收尾漏洞（限时生命上限未撤回 / 授予的谢幕曲未被 `Remove Last Words` 拦截 / `OnAttack` 漏传 `Object` / 反击必杀漏判屏障）

### 4.1 四处具体漏洞与修复代码
1. **`BattleState.ExpireOn`（`BattleState.cs:898`）与 `MemoryWorld.ExpireOn`（`MemoryWorld.cs:265`）撤销临时属性时未同步扣回 `MaxLife`**：
   * 在 Step 1 中，`DoModifyStats` 给随从加临时 `+2/+2 until the end of the turn` 时，同步加了 `t.MaxLife += 2`（变成 4/4，上限 4）。
   * 但回合结束 `ExpireOn` 执行 `e.Attack -= m.Attack; e.Life -= m.Life;` 时，**没扣回 `e.MaxLife`**！结果回合结束后，这个没受过伤的 2/2 随从变成了 `Life = 2, MaxLife = 4`，被永久误判为 `UnitState.Damaged`（已受伤）！
   * **修复**：在 `ExpireOn` 中加上：
     ```csharp
     e.Attack -= m.Attack;
     e.Life -= m.Life;
     if (m.Life > 0) e.MaxLife = Math.Max(e.Life, e.MaxLife - m.Life);
     ```
2. **`CardVm.FlushNextTrigger`（`CardVm.cs:416`）未对 `_world.GrantedAbilities` 检查 `lastWordsRemoved`**：
   * 第 409 行只跳过了 `e.Def.Abilities` 里的 `OnDestroy`，但第 416 行遍历 `_world.GrantedAbilities` 时**没加同样的判断**！如果随从的谢幕曲是后天被 `GrantAbility` 授予的，`Remove Last Words` 依然拦不住它！
   * **修复**：在第 417 行加上：
     ```csharp
     foreach (var (ge, gab) in _world.GrantedAbilities)
     {
         if (ge == null || ge.EntityId != e.EntityId) continue;
         if (lastWordsRemoved && gab?.Trigger != null
             && gab.Trigger.Event == CoreEvent.OnDestroy) continue;
         AddCandidate(byEntity, ge, gab);
     }
     ```
3. **`CombatResolver.ExecuteCombat`（`CombatResolver.cs:118, 191, 202`）的两处对称遗漏**：
   * 第 118 行发 `CoreEvent.OnAttack` 时漏传了 `Object = EntityRef.From(defender)`，导致 `Strike:` 能力无法通过 `$opposing` 引用被攻击目标（如 `"Strike: Deal 2 damage to the opposing follower"`）；
   * 第 184～203 行只记录了防守方的 `defenderHadBarrier` 来阻止攻击方的 `Bane`，**却忘了记录攻击方的 `attackerHadBarrier` 来阻止防守方的 `defenderHasBane`**！当带屏障（`Barrier`）的随从主动攻击带必杀（`Bane`）的敌方随从时，屏障挡下了反击伤害，但攻击方依然被 `defenderHasBane` 必杀炸死！
   * **修复**：
     ```csharp
     // 第 118 行：
     vm?.EnqueueEvent(new VmEvent
     {
         Kind = CoreEvent.OnAttack,
         Subject = EntityRef.From(attacker),
         Object = EntityRef.From(defender),
     });
     // 第 184～203 行：
     bool defenderHadBarrier = Has(defender, "barrier");
     bool attackerHadBarrier = Has(attacker, "barrier");
     int dealtToDefender = ApplyDamage(defender, atk, attacker.PlayerId, vm);
     ApplyDrain(attacker, dealtToDefender, vm);
     int dealtToAttacker = ApplyDamage(attacker, defender.Attack, defender.PlayerId, vm);

     bool blockedByBarrier = dealtToDefender == 0 && defenderHadBarrier;
     bool blockedAttackerByBarrier = dealtToAttacker == 0 && attackerHadBarrier;
     if (attackerHasBane && !blockedByBarrier && defender.Zone == ZoneRef.Board)
         _state.DestroyEntity(defender);
     if (defenderHasBane && !blockedAttackerByBarrier && attacker.Zone == ZoneRef.Board)
         _state.DestroyEntity(attacker);
     ```
4. **`CardDef.HasFuse` 在调用方只传 `Abilities = r.Abilities` 时丢失**：
   * 在 `AbilityDef`（`CardDef.cs:71`）上也加一个 `public bool HasFuse { get; init; }`（或由 `EnglishCompiler.Compile` 在 `_sawFuseDecl` 为真且 `r.Abilities.Count > 0` 时标记在 `r.Abilities[0]` 上），并在 `VmEval.MatchState` 的 `UnitState.HasFuse` 中同时检查 `e.Def?.HasFuse == true || HasAbilityOf(e, CoreEvent.OnFuse) || (e.Def?.Abilities?.Any(a => a != null && a.HasFuse) ?? false)`。这样即使测试代码用 `new CardDef { Abilities = r.Abilities }` 构造卡牌（如 `81000080 Fusion Codifier`），`"with Fuse"` 也能 100% 命中！

---

## 🔥 问题 5（中等级）：`81000042 Purifying Light`（`"Banish all duplicates from your deck"`）把整副牌库全放逐了 + `TargetParser` / `ConditionCompiler` 的吞词尾巴！

### 5.1 罪证代码
1. **测试卡 `81000042 Purifying Light`（`"Fanfare: Banish all duplicates from your deck."`）把非重复卡也全放逐了**：
   * 看 `TargetParser.cs` 第 513～516 行：
     ```csharp
     else if (cur.Current.IsAnyWord("duplicate", "duplicates"))
     {
         cur.Advance(); matched = true;
     }
     ```
   * 它把 `"duplicates"` 词吃掉了，却**没有在 `TargetSpec` 上设置任何标志**！
   * 于是 `"all duplicates from your deck"` 编译出来的 `TargetSpec` 就是 `self:deck All where true`（**牌库里的所有牌**）！一旦打出 `81000042 Purifying Light`，你牌库里 40 张牌（哪怕每张都是宇宙单卡）被**全部放逐得一张不剩**，下回合抽牌直接 DeckOut 判负！
2. **`TargetParser.cs` 第 639～650 行仍在 `history == HistoryScope.None` 时无条件吞掉 `"this match"` / `"this turn"`**：
   * 上一轮 Step 5 明确要求：把后置 `"destroyed"` 放在 `"this match"` / `"this turn"` **前面**，且只有当 `history != Core.HistoryScope.None` 时才消费 `"this match"` / `"this turn"`。
   * 但 Agent 没挪顺序，也没加 `history != Core.HistoryScope.None` 守卫！导致 `"Halve the cost of all cards in your hand this turn"` 里的 `"this turn"` 被 `TargetParser` 当空气吞掉，外层 `ActionParser.ConsumeDuration` 根本拿不到持续时间！
3. **`ConditionCompiler.cs` 第 147～153 行（`"if its cost is 4"`）漏判 `"or less" / "or more"` 且用 `while (!c.IsAtEnd) c.Advance()` 吞掉了后续条件**：
   * 在 `ConditionCompiler.cs` 第 149～153 行：
     ```csharp
     if (c.Current.Kind == TokKind.Number)
     {
         int n = c.Current.Value;
         c.Advance();
         while (!c.IsAtEnd) c.Advance(); // <--- 直接把后面的 "or less" 或 "and ..." 全吞了！
     ```
   * 如果句子是 `"if its cost is 4 or less"` 或 `"if its defense is 3 or more"`，`op` 仍然是 `CompareOp.Eq`，后面的 `"or less"` 被直接吞掉！

### 5.2 ✅ 正确解决思路与核心代码
1. **支持 `"duplicates"` 只筛选重复卡（保留每张卡的第 1 份，放逐多余的重复份）**：
   * 在 `TargetSpec.cs` 中新增 `public bool DuplicatesOnly { get; init; }`；
   * 在 `TargetParser.cs` 第 513 行识别 `"duplicate", "duplicates"` 时设 `duplicatesOnly = true;`，并在返回 `TargetSpec` 时赋给 `DuplicatesOnly = duplicatesOnly`；
   * 在 `VmEval.ResolveRef`（`VmEval.cs:426`，紧挨着 `if (t.DistinctByName)` 下方）中：
     ```csharp
     if (t.DuplicatesOnly)
     {
         var seen = new HashSet<int>();
         pool = pool.Where(r => !seen.Add(r.Snapshot?.CardId ?? 0)).ToList();
     }
     ```
     这样牌库 `[A, A, A, B, C]` 执行 `"Banish all duplicates from your deck"` 后，多余的 2 张 `A` 被放逐，牌库剩下 `[A, B, C]`，紧接着检查 `DeckRule.NoDuplicates`（宇宙条件）正好为 `true`！
2. **修正 `TargetParser.cs` 第 639～667 行的顺序与守卫**：
   ```csharp
   // 先识别后置的单独 destroyed
   if (cur.Current.IsAnyWord("destroyed"))
   {
       cur.Advance();
       zone = ZoneRef.Cemetery;
       if (history == Core.HistoryScope.None) history = Core.HistoryScope.DestroyedThisMatch;
       matched = true; continue;
   }
   // 只有已经进入历史池（见到了 destroyed / entered）时，才吃掉后面的 this match / this turn
   if (history != Core.HistoryScope.None && cur.MatchPhrase("this", "match"))
   {
       if (history == Core.HistoryScope.DestroyedThisTurn)
           history = Core.HistoryScope.DestroyedThisMatch;
       matched = true; continue;
   }
   if (history != Core.HistoryScope.None && cur.MatchPhrase("this", "turn"))
   {
       if (history == Core.HistoryScope.DestroyedThisMatch)
           history = Core.HistoryScope.DestroyedThisTurn;
       matched = true; continue;
   }
   ```
3. **修正 `ConditionCompiler.cs` 第 147～160 行（`"if its cost is N [or less/more]"`）**：
   在读完数字 `n` 后，检查 `if (c.MatchWord("or")) { if (c.MatchWord("less")) op = CompareOp.Le; else if (c.MatchWord("more")) op = CompareOp.Ge; }`，并删掉 `ParseAtom` 各分支里会吞掉 `and / or` 复合连接的 `while (!c.IsAtEnd) c.Advance();`（或在遇到 `"and"` / `"or"` 时停下）。

---
---

# 第三部分：给「笨 Agent」的 5 步终极收官 SOP

> **给用户的提示**：请直接把下面这 5 步 SOP 复制给你的编码 Agent。每一步都标清了精确的文件名、行号和替换代码，没有给它留任何自由发挥犯傻的空间。

---

## 📋 给编码 Agent 的刚性执行指令（5-Step Final Polish SOP）

你必须严格按以下 **Step 1 $\rightarrow$ Step 5** 顺序执行，每一步改完必须编译并运行全部测试，严禁偷懒跳步。

### 🔧 Step 1：修复 `ActionParser.cs:145` 的 `TargetSpec.Self` 引用判等死代码（修复问题 1）
1. 打开 `src/KernelV3/Lang/ActionParser.cs`（第 140～152 行）：
   * 因为 `TargetSpec` 是 `class` 且 `TargetSpec.Self` 每次 `new()`，禁止写 `ms.Target == TargetSpec.Self`！
   * 改为使用辅助判断 `IsSelfTarget`：
     ```csharp
     case EvolveNode: _target.MarkBound(TargetSpec.SlotSelf); break;
     case ModifyStatsNode ms when IsSelfTarget(ms.Target): _target.MarkBound(TargetSpec.SlotSelf); break;
     case ModifyKeywordNode mk when IsSelfTarget(mk.Target): _target.MarkBound(TargetSpec.SlotSelf); break;
     ```
     并在类中添加：
     ```csharp
     private static bool IsSelfTarget(TargetSpec t)
         => t != null && t.SourceKind == TargetSourceKind.Slot && t.Slot == TargetSpec.SlotSelf;
     ```
2. **门禁验证**：实跑测试卡 `81000039 Twin-Faced Trickster`（`"Whenever you Engage a Clue amulet, swap this follower's attack and defense and give it +1/+0."`）：1/5 随从在友方启动 Clue 护符后，必须变成 **6/1**（绝不能停在 5/1 把 +1/+0 加给护符）！

### 🔧 Step 2：修复 `DoMoveZone` 漏发 `OnBanish` / 重复发 `OnLeaveField` 及 `MatchesTrigger` 漏放行 `OnDiscard / OnBanish`（修复问题 2）
1. 打开 `src/KernelV3/Vm/CardVm.Nodes.cs`（第 520～548 行 `DoMoveZone`）：
   * 当 `n.ToZone == ZoneRef.Banished` 时：
     * 若 `_world is Battle.BattleState bsBanish`，直接调用 `bsBanish.BanishEntity(t);`；
     * 否则（`MemoryWorld`），在 `MoveEntity` 后补发 `_world.EmitEvent(new VmEvent { Kind = CoreEvent.OnBanish, Subject = EntityRef.From(t) });`。
   * 对于其他非破坏移区（`else` 分支）：
     * 仅在 `_world is not Battle.BattleState` 时才在 `DoMoveZone` 手发 `OnLeaveField`（因为 `BattleState.MoveEntity` 在 `leftBoard` 时已经统一发过一次 `OnLeaveField` 了，手发会导致重复触发两次）。
2. 打开 `src/KernelV3/Vm/CardVm.cs`（第 509～518 行 `MatchesTrigger`）：
   * 在 `graveSelf` 的事件判断中补上 `CoreEvent.OnBanish` 和 `CoreEvent.OnDiscard`：
     ```csharp
     bool graveSelf = need == ZoneRef.Board
                      && (owner.Zone == ZoneRef.Cemetery
                          || owner.Zone == ZoneRef.Banished
                          || (owner.Zone == ZoneRef.None && owner.Def?.Kind == CardKind.Crest))
                      && (ev.Kind == CoreEvent.OnDestroy
                          || ev.Kind == CoreEvent.OnLeaveField
                          || ev.Kind == CoreEvent.OnBanish
                          || ev.Kind == CoreEvent.OnDiscard)
                      && ev.Subject != null
                      && ev.Subject.Value.EntityId == owner.EntityId
                      && ev.Subject.Value.EntrySerial == owner.EntrySerial;
     ```
3. **门禁验证**：
   * 实跑测试卡 `81000071 Eld Lance Fragment`（4 费手牌，`"When this card is discarded, if its cost is 4, add a Kindled Blade to your hand."`）：将其从手牌舍弃后，我方手牌中必须成功生成 1 张 `Kindled Blade`！
   * 实跑带 `"When this card is banished, draw a card."` 的场上护符：被 `Banish` 放逐后，必须成功抽 1 张牌，且 `OnLeaveField` 只触发 1 次！

### 🔧 Step 3：修复同一能力内多次 `Select / Choose` 串槽跳过 Bug 与 `DoSelect` 漏过滤保护护符（修复问题 3）
1. 打开 `src/KernelV3/Vm/VmFrame.cs`：在 `VmFrame` 类上新增 `public int ResolvedChoiceIp { get; set; } = -1;`。
2. 打开 `src/KernelV3/Vm/CardVm.cs`（第 322 行 `SubmitChoice`）：
   * 在 `frame.Scope.BindRefs(Pending.Slot, refs);` 下方加上：`frame.ResolvedChoiceIp = frame.Ip;`。
3. 打开 `src/KernelV3/Vm/CardVm.Nodes.cs`：
   * 在 `DoSelect(SelectTargetNode n, VmFrame frame)` 中：
     * 将开头的 `if (frame.Scope.Read(n.OutSlot).Count > 0) return false;` 替换为：
       ```csharp
       if (frame.ResolvedChoiceIp == frame.Ip)
       {
           frame.ResolvedChoiceIp = -1;
           return false;
       }
       frame.Scope.Clear(n.OutSlot);
       ```
     * 在 `candidates` 过滤（第 120 行）中补上：`if (_world is Battle.BattleState bs && bs.IsProtectedAmulet(c)) return false;`；
     * 在 `if (max > candidates.Count)` 时钳制 `max = candidates.Count;`。
   * 在 `ResolveOrBlock` 中传入 `VmFrame frame`（将 `ExecNode` 里调用 `ResolveOrBlock` 的 4 处节点 `DoDamage / DoRestore / DoModifyStats / DoMoveZone` 改为传 `frame`）：
     * 在 `if (spec.Mode == SelectMode.Choose)` 分支开头，只有当 `frame != null && frame.ResolvedChoiceIp == frame.Ip` 时才重置 `frame.ResolvedChoiceIp = -1` 并读取 `scope.Read(slot)`；否则先 `scope.Clear(slot)` 再计算 `pool`！
   * 在 `TurnRunner.CountLegalTargets`（`TurnRunner.cs:403`）中：用 `new VmEval(_state).ResolveRef(spec, new VmScope { Owner = ZoneScope.Self, Controller = playerId })` 取候选池，并过滤掉 `IsProtectedAmulet` 以及对手的 `ambush / aura`。
4. **门禁验证**：实跑包含连续两句 `Select` 的能力：`"Fanfare: Select an allied follower on the field and give it Rush. Select an enemy follower on the field and deal it 2 damage."`，断言挂起 2 次，分别对选中的友方随从赋予突进、对选中的敌方随从打 2 伤！

### 🔧 Step 4：修复 `ExpireOn` 生命上限未扣回、授予谢幕曲未拦截、`OnAttack` 漏传 `Object` 与反击必杀漏判屏障（修复问题 4）
1. 打开 `src/KernelV3/Battle/BattleState.cs`（第 898 行 `ExpireOn`）和 `src/KernelV3/Vm/MemoryWorld.cs`（第 265 行 `ExpireOn`）：
   * 在 `e.Life -= m.Life;` 下方加上：`if (m.Life > 0) e.MaxLife = Math.Max(e.Life, e.MaxLife - m.Life);`。
2. 打开 `src/KernelV3/Vm/CardVm.cs`（第 416 行 `FlushNextTrigger`）：
   * 遍历 `_world.GrantedAbilities` 时，若 `lastWordsRemoved && gab?.Trigger != null && gab.Trigger.Event == CoreEvent.OnDestroy` 则 `continue` 跳过。
3. 打开 `src/KernelV3/Battle/CombatResolver.cs`：
   * 第 118 行发 `CoreEvent.OnAttack` 时补上 `Object = EntityRef.From(defender)`；
   * 第 184～203 行补上 `bool attackerHadBarrier = Has(attacker, "barrier");` 和 `bool blockedAttackerByBarrier = dealtToAttacker == 0 && attackerHadBarrier;`，在 `if (defenderHasBane && !blockedAttackerByBarrier && attacker.Zone == ZoneRef.Board)` 中拦截被屏障抵消的反击必杀。
4. 打开 `src/KernelV3/Ast/CardDef.cs`（第 71 行 `AbilityDef`）、`EnglishCompiler.cs`（第 93 行）和 `VmEval.cs`（第 233 行）：
   * 在 `AbilityDef` 上新增 `public bool HasFuse { get; init; }`；当 `_sawFuseDecl` 为真且 `r.Abilities.Count > 0` 时，将 `r.Abilities[0]` 标记 `HasFuse = true`；在 `VmEval.MatchState` 的 `UnitState.HasFuse` 中同时检查 `e.Def?.Abilities?.Any(a => a != null && a.HasFuse) == true`。
5. **门禁验证**：验证 2/2 随从获得 `+2/+2 until the end of the turn` 并在回合结束撤销后，恢复为 `Life = 2, MaxLife = 2`（不处于 `Damaged` 状态）；带 `Barrier` 的随从攻击带 `Bane` 的随从后破盾存活。

### 🔧 Step 5：修复 `81000042 Purifying Light` 放逐重复卡、修正 `TargetParser` 后置 `this turn` 守卫与 `ConditionCompiler` 吞词（修复问题 5）
1. 打开 `src/KernelV3/Ast/TargetSpec.cs`：新增 `public bool DuplicatesOnly { get; init; }`（并在 `WithWhere` / `NormalizeAllCount` / `InheritTarget` 中透传该属性）。
2. 打开 `src/KernelV3/Lang/TargetParser.cs`：
   * 在第 513 行识别 `"duplicate", "duplicates"` 时记录 `bool duplicatesOnly = true;`，并在结尾构造 `TargetSpec` 时设置 `DuplicatesOnly = duplicatesOnly`；
   * 在第 639～667 行：将 `if (cur.Current.IsAnyWord("destroyed"))` 移到 `"this match"` / `"this turn"` **之前**，并给 `"this match"` 和 `"this turn"` 加上 `history != Core.HistoryScope.None` 前置条件！
3. 打开 `src/KernelV3/Vm/VmEval.cs`（第 426 行 `ResolveRef`）：
   * 在 `if (t.DistinctByName)` 下方加上：
     ```csharp
     if (t.DuplicatesOnly)
     {
         var seen = new HashSet<int>();
         pool = pool.Where(r => !seen.Add(r.Snapshot?.CardId ?? 0)).ToList();
     }
     ```
4. 打开 `src/KernelV3/Lang/ConditionCompiler.cs`（第 147～160 行 `"if its cost is N"`）：
   * 在读取数字 `n` 后，补上 `if (c.MatchWord("or")) { if (c.MatchWord("less")) op = CompareOp.Le; else if (c.MatchWord("more")) op = CompareOp.Ge; }`，并把 `ParseAtom` 里的 `while (!c.IsAtEnd) c.Advance();` 改为遇到 `"and"` / `"or"` 即停止（`while (!c.IsAtEnd && !c.Current.IsAnyWord("and", "or")) c.Advance();`）。
5. **最终门禁验证**：
   * 实跑测试卡 `81000042 Purifying Light`（`"Fanfare: Banish all duplicates from your deck."`）：牌库放入 `[卡A, 卡A, 卡A, 卡B, 卡C]` 共 5 张，打出后断言放逐了 2 张重复的 `卡A`，牌库剩余 `[卡A, 卡B, 卡C]` 3 张且满足 `DeckRule.NoDuplicates`！
   * 运行 `VmSelfTest`、`DocAcceptanceTest`、全部 `Regress.*` 以及 `python tools/check_engine.py`，确保 100% 全绿通过！