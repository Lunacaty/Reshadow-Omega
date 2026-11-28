我已对当前仓库（提交 `4a64227`）进行了全链路推演。你想把测试从「看 AST 打印串（语义）」升维到「在后端跑通完整对局与真卡结算（效用）」，这个方向**完全正确**——因为只有真正在后端跑起完整对局，那些靠单点 mock 测试掩盖掉的流程断层才会全部暴露出来。

我先帮你把脈：**为什么那个编码 Agent 前两次在实现规则和游戏流程时会翻车？**

因为它犯了一个极其愚蠢的架构错误——**它把「可挂起的异步状态机（`CardVm`）」嵌进了「同步一竿子捅到底的 C# 函数（`TurnRunner` / `CombatResolver` / `MatchRunner`）」里！**
只要卡面效果里没有任何需要玩家选择（`Select` / `Select a Mode`）的牌，它的同步代码看起来能跑；**一旦遇到测试集里带 `Select` 或 `Mode` 的牌，VM 在半路挂起（`WaitingForInput`），外层的 `TurnRunner` 和 `CombatResolver` 却不看 VM 状态，直接往下执行「法术进墓地、加协作、交换战斗伤害、甚至直接结束回合」！**

除此之外，当我把 `data/cards/testset_cards.json` 里的 30 张多能力测试卡逐一放进当前引擎做真实效用推演时，还抓出了 **9 个在 AST 层完全看不出来、一跑真实对局必炸的规则与数据断层**。

下面是一份**事无巨细、防呆到牙齿的《后端完整对局与测试集效用验证架构设计规范》**。你直接把这份文档喂给它，按文末的 5 个 Step 逼它逐一交账。

---

# 一、 核心病根诊断：为什么现在跑不通完整对局与全量测试集效用？

## 死穴 1：外层流程（`TurnRunner` / `CombatResolver`）无视 `CardVm` 挂起，导致时序撕裂

在 `CardVm` 中，遇到 `SelectTargetNode` 或 `BranchModeNode(Choose)` 时，`vm.StepUntilBlocked()` 会立刻返回 `VmStatus.WaitingForInput` 并停住，等待外部调用 `vm.SubmitChoice(...)`。
但 Agent 在写 `TurnRunner.cs` 和 `CombatResolver.cs` 时，**把后续步骤直接写成了 `vm.StepUntilBlocked()` 下面的同步 C# 代码**：

1. **法术提前进墓地 & 提前触发魔力增幅（`TurnRunner.cs:306-315`）**：
   ```csharp
   vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnPlay, Subject = EntityRef.From(card) });
   vm?.StepUntilBlocked(); // ⚠️ 若法术含 Select / Mode，VM 在这里挂起，效果根本还没执行！
   _state.MoveEntity(card, ZoneRef.Cemetery, playerId); // ❌ 还没选目标，法术卡已经被扔进墓地了！
   _state.WriteCounter(playerId, shadowKey, ... + 1);   // ❌ 墓场数提前 +1！
   BumpSpellboost(playerId, vm);                        // ❌ 魔力增幅提前触发并插队！
   ```
   * **后果**：测试集里的 `81000033 Glittering Gold`（三选一模式法术）、`Nullifying Beam`（点选沉默打 3 法术）一旦在真实对局中打出，玩家还没选模式/目标，法术就已经进墓地、算完 `shadow+1` 和 `Spellboost` 了！如果是激奏法术（`TurnRunner.cs:358-366`），甚至在玩家选目标前就把 `card.Def` 还原成随从本体了！
2. **随从入场曲挂起时，协作（`rally`）提前 +1（`TurnRunner.cs:297-302`）**：
   * 《意见c》2.3-A 明确规定：**在入场曲结算完毕后，`rally` 才 +1**。现在若随从的 `Fanfare` 含 `Select`（如 `81000011 Runeblade Conductor`），`StepUntilBlocked()` 一挂起，下一行代码立刻执行 `rally + 1`！
3. **回合开始（`TurnStart`）第 7 步挂起时，第 8 步抽牌提前抢跑（`TurnRunner.cs:111-116`）**：
   * 若第 2～6 步的回合初能力需要玩家选择，`StepUntilBlocked()` 挂起后，代码直接往下跑第 8 步 `_state.DrawCards(playerId, 1)`，违反《意见c》2.2 第 7、8 步严格顺序！
4. **回合结束（`TurnEnd`）挂起时，临时 Buff 提前被清掉且直接切到对手回合（`TurnRunner.cs:166-175` & `MatchRunner.cs:175-183`）**：
   * 若回合末能力需要选择，`EndTurn` 不等玩家选完，直接调用 `ExpireTemporaryModifiers` 把本回合 Buff 全清了，然后 `MatchRunner.EndTurn()` 直接调用 `StartTurn(1 - cur)` 开启对手回合！
5. **战斗 12 步时序在 `Strike` / `Clash` 挂起时直接崩盘（`CombatResolver.cs:121-227`）**：
   * 若攻击方的 `Strike:`（攻击时）或双方的 `Clash:`（交战时）需要手选目标，`vm.StepUntilBlocked()` 挂起后，`ExecuteCombat` 根本不停，直接往下跑第 7、8 步交换战斗伤害、第 9 步判死、第 10 步超进化飞 1 血！等玩家选完 `Strike` 的目标时，战斗早就打完了！

---

## 死穴 2：潜伏在引擎与测试集里的 9 个具体 Bug（AST 看不出，一跑效用必死）

| 编号      | 所在文件与行号                                                      | 缺陷现象与后果（为什么之前测试没抓到）                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| :-------- | :------------------------------------------------------------------ | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Bug 1** | `CardVm.cs:291-314`<br>(`SubmitChoice`)                             | **`SelectMode` 顺序颠倒**：在 `SubmitChoice` 的 `SelectMode` 分支里，它先调了 `StepUntilBlocked()`，**然后**才调 `PushBody(branchNode.Options[...])`！导致外层帧（例如 `Do this 2 times: "Select a Mode..."` 的第二轮循环，或模式之后的后续动作）在当前选中的模式选项还没压栈前就被提前执行并弹栈了！                                                                                                                                                                                                                                                                   |
| **Bug 2** | `CardVm.cs:486-492`<br>(`ActsAsOnField`)<br>`PrefixParser.cs:458`   | **手牌融合触发器 100% 哑火**：测试集 `81000022 Striker Artifact` 和 `81000038 Gear of Ambition` 写着 `When you Fuse to this card, transform it...`。融合时卡在 **手牌（`Hand`）**，但编译器给它生成的默认 `ActiveZone` 是 `Board`，而 `MatchesTrigger` 的 `ActsAsOnField` 只豁免了 `OnPlay`、没豁免 `OnFuse`！结果在手牌里融合这两张卡时，变身永远不触发！且 `TransformEntity`（`BattleState.cs:801`）漏了 `e.FusedKinds.Clear()`。                                                                                                                                     |
| **Bug 3** | `TurnRunner.cs:507-569`<br>(`FuseCards`)<br>`PrefixParser.cs:130`   | **融合材料毫无校验**：① `PrefixParser.TryConsumeFusePrefix` 把 `Fuse: Loot cards` / `Fuse: Artifact amulets` 的材料条件直接当垃圾吞掉了，没存进 `CardDef`；② `TurnRunner.FuseCards` 既不检查 `baseCard` 有没有 `Fuse` 能力，也不检查材料是否等于 `baseCard` 自身，更不检查材料是否满足 `Loot cards` / `Artifact amulets` 过滤条件！                                                                                                                                                                                                                                     |
| **Bug 4** | `TurnRunner.cs:486-501`<br>(`EngageAmulet`)                         | **启动护符不读卡面费用、不验能力**：`EngageAmulet` 居然要外部手动传 `int cost`，且不检查护符是否真的有 `OnEngage` 能力、是否被沉默（`IsSilenced`）。任何没有 `Engage` 的白板护符都能被启动！                                                                                                                                                                                                                                                                                                                                                                            |
| **Bug 5** | `CardVm.cs:425-465`<br>(`FlushNextTrigger`)                         | **同事件下「自身能力（优先级 10）」与「全场监听（优先级 20）」顺序反了**：当触发 `OnEvolve` / `OnSuperEvolve` / `OnEngage` / `OnFuse` 时，`FlushNextTrigger` 直接按进场先后扫 `Board`。如果场上有个老随从写着 `Whenever an allied follower evolves`（优先级 20），后进场的随从手动进化触发 `Evolve:`（优先级 10），老随从的监听会排在进化随从自己的 `Evolve:` 前面执行，违反《意见c》第 4.1 节与 `VmEvent` 优先级定义！                                                                                                                                                 |
| **Bug 6** | `BattleState.cs:677-693`<br>(`DestroyByState`)                      | **幽灵（`81000020 Ghost`）战死或被打死时没有变消失**：`ShouldBanishOnLeave(e)` 只写在了 `DestroyEntity`（能力破坏）里，**忘写进 `DestroyByState`（SBA 生命 $\le 0$ 死亡）和 `MoveEntity`（回手/回牌库）里**！导致 `Ghost` 在战斗中撞死或被法术打死时，照样进了墓场、加了 `shadow+1`、还进了 `DestroyedThisMatch`！                                                                                                                                                                                                                                                      |
| **Bug 7** | `BattleState.cs:299-371`<br>(`SummonClue` & `MergeStackableAmulet`) | **线索（`Clue`）护符合并闹鬼**：① `SummonClue`（311 行）把 `oldClue.Zone = Banished` 并塞进 `Banished` 列表，却**忘了调 `Detach(oldClue)`**！导致旧线索护符永远赖在 `Board` 列表里白占 1 个格子，同时活在两个区域！② `MergeStackableAmulet`（362 行）在合并场上同名 `Clue` 护符时调了 `RemoveQuietly(old)` 而不是 `BanishEntity(old)`，违反《意见c》6.2-2「旧 `Clue` 护符被【消失 `Banish`】并触发消失时能力」！                                                                                                                                                        |
| **Bug 8** | `EnglishCompiler.cs:175`<br>`BattleState.cs:499`                    | **结晶（`Crystallize`）卡号丢失与离场未还原**：① `BuildAltModeDefs` 给 `CrystallizeDef` 和 `AccelerateDef` 的 `CardId` 硬写了 `0`（应继承本体 `CardId`）；② `81000004 Prostrating Coward` 结晶为护符进场后，倒计时归 0 破坏进墓场或回牌库时，`Def` 停留在 `CrystallizeDef` 没还原回 `OriginalDef`！                                                                                                                                                                                                                                                                     |
| **Bug 9** | `testset_cards.json`<br>`gen_testset.py`<br>`DeckDefTable.cs`       | **测试集分裂 + 衍生物/启示录牌组未注册进 `BattleState`**：<br>① `data/cards/testset_cards.json` 是 30 张带 `alt_modes` 的 V2 卡，而 `tools/gen_testset.py` 还是旧的 75 张 V1 卡（一运行脚本就会把 30 张 V2 卡覆盖掉！）；<br>② 测试集引用的衍生物（`Fairy` [需带 `Pixie` 兵种]、`Bat`、`Ominous Artifact α/β/γ`、`Remnant of Hollowness` [需带 `Loot` 兵种]）以及 `Apocalypse Deck` 的 4 张卡（`90004110` 等）在单局 `BattleState` 中没有統一注册入口，导致召唤出的 `Fairy` 没有 `Pixie` 兵种（`Aria` 纹章不触发），换成启示录牌组后抽上来的卡 `Def == null` 无法打出！ |

---

# 二、 架构方案设计（请严格按此规格实现）

## 方案 1：在 `CardVm` 引入「宿主续体队列（`HostContinuation`）」，彻底消灭同步撕裂

不要把 `TurnRunner` 和 `CombatResolver` 改成几百行的复杂状态机，只需在 `CardVm` 里加一个 **15 行代码的 `_hostContinuations` 队列（`Queue<Action>`）**。

### 1.1 工作原理
* 当 `TurnRunner` 或 `CombatResolver` 需要在「当前这批事件与帧栈**彻底结算完毕**（包括玩家完成了所有中途 `SubmitChoice`）之后」再执行某个收尾动作时，禁止直接写在 `vm.StepUntilBlocked()` 后面，而是调用 **`vm.EnqueueContinuation(Action continuation)`**！
* 在 `CardVm.StepUntilBlocked()` 的主循环中：
  1. 先检查 `Pending != null`（有挂起则立即返回 `WaitingForInput`，此时 `_hostContinuations` 里的后续步骤安全排队等待）。
  2. 再检查 `IsGameOver`（一旦分出胜负，立刻清空 `_frames`、`_triggerQueue` 和 **`_hostContinuations`**，直接返回 `GameOver`！）。
  3. 当 `_frames.Count == 0 && _triggerQueue.Count == 0` 时：如果 `_hostContinuations.Count > 0`，弹出队首的 `Action` 执行，然后 `continue` 继续主循环（因为该 `Action` 可能会入队新的事件或压入新帧，甚至再次压入新的 `Continuation`）！
  4. 只有当 `_frames`、`_triggerQueue`、`_hostContinuations` **三者全空** 时，才返回 `VmStatus.Completed`！

### 1.2 核心代码示范（`CardVm.cs`）
```csharp
private readonly Queue<Action> _hostContinuations = new();

/// <summary>
/// 注册一个宿主收尾动作：只有当目前所有的帧（_frames）和待机触发器（_triggerQueue）
/// 全部结算完毕（含玩家完成中途所有的 PendingChoice）且对局未结束时，才会按入队顺序执行。
/// </summary>
public void EnqueueContinuation(Action action)
{
    if (action != null) _hostContinuations.Enqueue(action);
}
```
在 `CardVm.StepUntilBlocked()` 中修改帧栈与触发队列判空处（`CardVm.cs:151-180`）：
```csharp
if (_world is Battle.BattleState bsNow && IsGameOver(bsNow))
{
    _frames.Clear();
    _triggerQueue.Clear();
    _hostContinuations.Clear(); // 终局立即丢弃一切后续步骤
    Pending = null;
    Status = VmStatus.GameOver;
    return Status;
}

if (_frames.Count == 0)
{
    if (_triggerQueue.Count > 0)
    {
        if (++StepsExecuted > _faultBudget) return Fault("触发链超过步数上限");
        FlushNextTrigger();
        continue;
    }
    if (_hostContinuations.Count > 0)
    {
        if (++StepsExecuted > _faultBudget) return Fault("宿主续体超过步数上限");
        var nextCont = _hostContinuations.Dequeue();
        nextCont();
        continue;
    }
    Status = VmStatus.Completed;
    return Status;
}
```
*(注：在 `Fault(...)` 和 `DropPendingTriggers()` 中也要同步调用 `_hostContinuations.Clear()`)*。

### 1.3 用 `EnqueueContinuation` 改造 4 处撕裂点
1. **`TurnRunner.StartTurn`（第 7 步 $\rightarrow$ 第 8 步抽牌）**：
   ```csharp
   vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.TurnStart });
   if (vm != null)
   {
       vm.EnqueueContinuation(() => _state.DrawCards(playerId, 1));
       vm.StepUntilBlocked();
   }
   else
   {
       _state.DrawCards(playerId, 1);
   }
   ```
2. **`TurnRunner.EndTurn`（第 7 步结算回合末能力 $\rightarrow$ 第 8 步清理到期临时修正）**：
   ```csharp
   vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.TurnEnd });
   if (vm != null)
   {
       vm.EnqueueContinuation(() => _state.ExpireTemporaryModifiers(playerId));
       vm.StepUntilBlocked();
   }
   else
   {
       _state.ExpireTemporaryModifiers(playerId);
   }
   ```
3. **`TurnRunner.PlayCard` & `PlayAsAltMode`（入场曲后加 `rally` / 法术结算后进墓地 + `shadow+1` + `Spellboost`）**：
   * **随从本体入场**：将 `if (isFollower) _state.WriteCounter(playerId, rallyKey, ... + 1)` 放进 `vm.EnqueueContinuation(...)`（当 `vm == null` 时直接执行）。
   * **法术 / 激奏法术**：将「移入 `Cemetery`、`shadow + 1`、`BumpSpellboost`、以及激奏的 `card.Def = original; card.OriginalDef = null;`」全部包进 `vm.EnqueueContinuation(...)`！这样当法术因 `Select` 或 `Select a Mode` 挂起时，法术卡老老实实待在原处，等玩家选完、法术效果真正执行完之后，才自动进墓地、加墓场数、触发魔力增幅！
4. **`CombatResolver.ExecuteCombat`（12 步战斗时序）**：
   * 当 `vm != null` 时，把「第 2 步攻击方 `OnAttack` + `OnClash`」$\rightarrow$「第 3 步被攻击方 `OnClash`」$\rightarrow$「第 4～10 步能力击杀溢出伤 / 战斗伤害交换 / `Drain` / `Bane` / 第 9 步战斗破坏 / 第 10 步交战击杀溢出 1 伤」分阶段通过 `vm.EnqueueContinuation(...)` 串接！
   * 这样哪怕攻击方的 `Strike:` 或防守方的 `Clash:` 弹出了目标选择框（`WaitingForInput`），战斗后续步骤也会在 `_hostContinuations` 中安静等待玩家选完，绝不抢跑！

---

## 方案 2：逐一修复 9 个潜伏 Bug 的精确指令

### 2.1 修复 Bug 1：`CardVm.SubmitChoice` 中 `SelectMode` 的执行顺序（`CardVm.cs:291-314`）
* **问题**：在 `Pending.Kind == ChoiceKind.SelectMode` 分支中，严禁在 `PushBody` 之前调用 `StepUntilBlocked()`！且 `SubmitChoice` 本身只负责消解 `Pending` 并压入分支帧，由外部调用方统一调用 `StepUntilBlocked()`（与 `SelectTarget` 保持 100% 一致的契约）。
* **改法**：
  ```csharp
  if (Pending.Kind == ChoiceKind.SelectMode)
  {
      var branchNode = frame.Ip < frame.Code.Count ? frame.Code[frame.Ip] as Ast.BranchModeNode : null;
      frame.Ip++;
      var chosenModes = selectedEntityIds ?? Array.Empty<int>();
      Pending = null;
      Status = VmStatus.Running;

      if (branchNode != null)
      {
          // 多选模式按选项编号升序执行，倒序压入 LIFO 帧栈
          var ordered = chosenModes.Where(x => x >= 0 && x < branchNode.Options.Count)
                                   .OrderBy(x => x).ToList();
          for (int i = ordered.Count - 1; i >= 0; i--)
              PushBody(branchNode.Options[ordered[i]], DeriveForBranch(branchNode, frame.Scope));
      }

      // 发出 OnSelectMode 事件（入列 _triggerQueue，在当前能力帧跑完后触发信仰 +1 等监听）
      _world.EmitEvent(new VmEvent
      {
          Kind = CoreEvent.OnSelectMode,
          PlayerId = frame.Scope.ResolvePlayer(frame.Scope.Owner),
      });
      return;
  }
  ```
  *(注意：上面压栈时要调 `DeriveForBranch(branchNode, frame.Scope)`，这样带 `GrantTarget` 的模式也能继承目标！另外检查所有调用 `SubmitChoice` 的地方，确保调用后都调了 `StepUntilBlocked()`)。*

### 2.2 修复 Bug 2 & Bug 3：手牌融合触发与融合材料过滤（`PrefixParser.cs` / `CardDef.cs` / `CardVm.cs` / `TurnRunner.cs` / `BattleState.cs`）
1. **在 `CardDef.cs` 与 `EnglishCompiler.Result` 新增**：
   ```csharp
   public TargetSpec FuseMaterialFilter { get; init; }
   ```
2. **在 `PrefixParser.TryConsumeFusePrefix`（`PrefixParser.cs:118-153`）**：
   * 消费完 `Fuse:` 冒号后，收集到下一个句首头词或段末之前的 token，交给 `_target.TryParse(new TokenCursor(matTokens))` 解析出 `TargetSpec`，存入 `b.FuseMaterialFilter`，并在 `EnglishCompiler.Compile` 中赋给 `Result.FuseMaterialFilter`（以及构造 `CardDef` 时传入）。
   * 在 `PrefixParser.TryConsumeWhenClause` 中，当匹配到 `"fuse", "to", "this", "card"` 或 `"fused"` 时，将 `b.ActiveZone = ActiveZoneScope.Hand;`！
3. **在 `CardVm.ActsAsOnField`（`CardVm.cs:486-492`）**：
   * 将 `return ev.Kind == CoreEvent.OnPlay;` 扩充为：
     ```csharp
     return ev.Kind == CoreEvent.OnPlay || ev.Kind == CoreEvent.OnFuse;
     ```
     这样即使某张卡的自身 `OnFuse` 能力未显式标 `ActiveZone = Hand`，当它在手牌中作为融合主体收到 `OnFuse` 时也能正常触发！
4. **在 `BattleState.TransformEntity`（`BattleState.cs:801`）**：
   * 增加 `e.FusedKinds.Clear();` 和 `e.FusedThisTurn = false;`（注：如果是融合触发的变身，`TurnRunner.FuseCards` 是在 `EmitEvent(OnFuse)` 之前置 `baseCard.FusedThisTurn = true`，变身后同一张卡在規則上视为新卡，或者保持本回合已融合过一次，但 `FusedKinds` 必须清空以免污染新卡的种类计数）。
5. **在 `TurnRunner.FuseCards`（`TurnRunner.cs:507-569`）**：
   * 抽出纯校验函数 `public bool CanFuseCards(int playerId, RuntimeEntity baseCard, IReadOnlyList<RuntimeEntity> materials)`：
     * 校验 `baseCard` 在当前回合玩家手牌中、且 `!baseCard.FusedThisTurn`；
     * 校验 `baseCard.Def != null` 且（`baseCard.Def.HasFuse` 或 `baseCard.Def.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnFuse || a.HasFuse)`）；
     * 校验 `materials != null && materials.Count > 0`，每个材料 `m` 都在该玩家手牌中、**`m.EntityId != baseCard.EntityId`**、且材料列表内无重复 `EntityId`；
     * 若 `baseCard.Def.FuseMaterialFilter != null`，用 `VmEval` 校验每个材料 `m` 满足 `FuseMaterialFilter`（如 `HasTrait(Loot)`、`HasTrait(Artifact) && HasKind(Amulet)`、`HasClan(Forestcraft)`）！

### 2.3 修复 Bug 4：`TurnRunner.EngageAmulet` 自动校验 `OnEngage` 能力与读取费用（`TurnRunner.cs:486-501`）
* 新增重载 `public bool EngageAmulet(int playerId, RuntimeEntity amulet, CardVm vm)` 和纯查询 `public bool CanEngageAmulet(int playerId, RuntimeEntity amulet, out int engageCost)`：
  1. 若 `amulet == null || amulet.Zone != ZoneRef.Board || amulet.PlayerId != playerId || amulet.EngagedThisTurn || amulet.IsSilenced` $\rightarrow$ 返回 `false`。
  2. 检查 `amulet.Def?.Abilities`（以及 `_state.GrantedAbilities` 中挂在该护符上的能力）是否存在 `ab.Trigger?.Event == CoreEvent.OnEngage`。**若没有任何 `OnEngage` 能力，返回 `false`！**
  3. 从该 `OnEngage` 能力的 `Costs` 中读取 `CostKind.UsePp`（`Label == "engage"`）的费用值作为 `engageCost`（无费用则为 `0`）。
  4. 检查 `_state.ReadCounter(playerId, ppKey) >= engageCost`，满足才扣费并触发 `OnEngage`。
  5. 原有的 `EngageAmulet(int playerId, RuntimeEntity amulet, int cost, CardVm vm)` 保留兼容：当传入的 `cost >= 0` 时按 `Math.Max(cost, engageCost)` 扣费，但同样必须检查该护符未被沉默且拥有 `OnEngage` 能力（若旧单测里传了空壳护符，可在 `amulet.Def?.Abilities == null || amulet.Def.Abilities.Count == 0` 且显式传了 `cost` 时兼容旧单测，但对有 `Abilities` 的真实卡必须校验存在 `OnEngage`）。

### 2.4 修复 Bug 5：`CardVm.FlushNextTrigger` 同一事件内「自身能力」优先于「旁观监听」（`CardVm.cs:425-480`）
* 在 `FlushNextTrigger` 收集 `toPush` 时，区分两类触发：
  * **第一梯队（自身直接能力，对应优先级 10）**：`e.EntityId == ev.Subject?.EntityId` 且（`ab.Trigger.SubjectFilter == null` 或 `ab.Trigger.ManualEvolveOnly` 或 `TargetSpec.Self`）。例如随从自己的 `Fanfare:`、`Evolve:`、`Super-Evolve:`、护符自己的 `Engage:`、融合卡自己的 `When you Fuse to this card`。
  * **第二梯队（全场/手牌/纹章监听能力，对应优先级 20+）**：其他卡（或自身通过泛化 `SubjectFilter`）监听 `Whenever an allied follower enters/evolves`、`Whenever you Engage/Fuse`。
* 先把第一梯队按序加入 `orderedToPush`，再把第二梯队（已按「当前回合玩家纹章 $\rightarrow$ 当前回合玩家战场 $\rightarrow$ 对手纹章 $\rightarrow$ 对手战场」排好序）加入 `orderedToPush`，最后倒序压入 `_frames`！

### 2.5 修复 Bug 6：`DestroyByState` 与 `MoveEntity` 补齐 `ShouldBanishOnLeave`（`BattleState.cs:499, 677`）
1. 在 `BattleState.DestroyByState(RuntimeEntity e)`（`BattleState.cs:677`）开头加上与 `DestroyEntity` 相同的拦截：
   ```csharp
   if (ShouldBanishOnLeave(e))
   {
       BanishEntity(e);
       if (e.Zone != ZoneRef.Board) return;
   }
   ```
2. 在 `BattleState.MoveEntity(RuntimeEntity e, ZoneRef toZone, int toPlayerId)` 中：
   当 `e.Zone == ZoneRef.Board && toZone != ZoneRef.Board && toZone != ZoneRef.Banished` 且 `ShouldBanishOnLeave(e)` 为真时（例如场上的 `Ghost` 被效果回手 `Hand` 或移回 `Deck`），将目标区域重定向为 `BanishEntity(e); return;`！

### 2.6 修复 Bug 7：`Clue` 护符进场合并时必须 `Detach` 并走 `BanishEntity`（`BattleState.cs:299-371`）
1. 在 `BattleState.SummonClue(int playerId)`（`BattleState.cs:307-316`）：
   删掉手写的 `oldClue.Zone = ZoneRef.Banished; Players[playerId].Banished.Add(oldClue);`，直接调用 **`BanishEntity(oldClue);`**！
2. 在 `BattleState.MergeStackableAmulet(RuntimeEntity fresh)`（`BattleState.cs:348-371`）：
   * 当 `isSigil`（土之印）合并旧护符时：调用 `RemoveQuietly(old)`（安静合并，不触发谢幕曲/消失）。
   * 当 `isClue`（线索护符）合并旧护符时：调用 **`BanishEntity(old)`**（《意见c》6.2-2 铁律：旧 `Clue` 护符被【消失 `Banish`】，触发其 `When this card is banished` 能力）！
   * 同时放宽 `MergeStackableAmulet` 对 `isClue` 的识别：不仅识别 `ClueDefaultCardId`，凡是带有 `Clue` 兵种（`e.Traits.Contains(Schema.Trait("Clue"))`）的护符进场，都按线索护符合并规则处理！

### 2.7 修复 Bug 8：结晶（`Crystallize`）与激奏（`Accelerate`）的卡号继承与离场还原（`EnglishCompiler.cs:175` & `BattleState.cs:499`）
1. 在 `EnglishCompiler.Compile` 增加可选参数 `int cardId = 0`，并在 `BuildAltModeDefs` 中，为 `isAccel` 和 `isCryst` 生成的 `CardDef` 赋 `CardId = _currentCardId`（而不是 `0`）。
2. 当结晶护符在场上因倒计时归零或能力破坏离开战场（`leftBoard`）进入 `Cemetery`、`Banished` 或 `Deck` 时：
   * 注意：结晶护符自身的 `Last Words`（如 `81000004 Prostrating Coward` 的 `Last Words: Summon a Prostrating Coward`）挂在 `CrystallizeDef` 上，必须在 `FlushNextTrigger` 扫完它的 `OnDestroy` / `OnLeaveField` **之后**（或者在 `FlushNextTrigger` 读取能力时同时允许读取刚刚离场的 `CrystallizeDef`），再把墓地/牌库里那张卡还原回本体 `OriginalDef`（如果在 `Deck` 里不还原，抽上来会变成护符；如果在 `Cemetery` 里，注意结晶护符死掉时拍下的 `EntitySnapshot` 的 `Kind` 必须是 `Amulet`，这样 `Reanimate` 才不会把没以随从身份死过的结晶护符当随从复活！）。

### 2.8 修复 Bug 9：统一测试卡池（`gen_testset.py`）与内置衍生卡注册器（`TestsetPool.cs`）
1. **更新 `tools/gen_testset.py`**：
   * 不要让 `gen_testset.py` 和 `data/cards/testset_cards.json` 处于精神分裂状态！
   * 将目前 `testset_cards.json` 里的 30 张带 `alt_modes`（`Crystallize` / `Accelerate` / `Crest` / `Faith`）和豐富多段落的 V2 卡，与 `gen_testset.py` 里的其余单要素覆盖卡合并（保持 ID 唯一且全部在 `testset_cards.json` 中），并在 `testset_cards.json` 中**显式收录所有被引用的衍生卡（Token）**：
     * `Fairy`（Follower, 1费 1/1, `tribe_name_eng: "Pixie"`, `class: "forestcraft"`）
     * `Knight`（Follower, 1费 1/1, `tribe_name_eng: "Officer"`, `class: "swordcraft"`）
     * `Guardian Golem`（Follower, 2费 2/2, `tribe_name_eng: "Golem"`, `class: "runecraft"`, `eng_text: "<b><color=Keyword>Ward</color></b>"`）
     * `Bat`（Follower, 1费 1/1, `class: "abysscraft"`）
     * `Ominous Artifact α`（Follower, 1费 2/1, `tribe_name_eng: "Artifact"`, `class: "portalcraft"`）
     * `Ominous Artifact β`（Follower, 2费 3/2, `tribe_name_eng: "Artifact"`, `class: "portalcraft"`）
     * `Ominous Artifact γ`（Follower, 3费 5/3, `tribe_name_eng: "Artifact"`, `class: "portalcraft"`）
     * `Remnant of Hollowness`（Spell, 1费, `tribe_name_eng: "Loot"`, `class: "swordcraft"`, `eng_text: "Deal 2 damage to the enemy leader."`）
     * `Ersatz Elimination`（Spell, 3费, `eng_text: "Select an enemy follower on the field and banish it."`）
     * `Kindled Blade`（Spell, 2费, `eng_text: "Deal 2 damage to the enemy leader."`）
     * 以及 `DeckDefTable.CreateDefault()` 中的启示录四卡：
       * `90004110 Silent Rider`（Follower, 6费 8/8, `Storm`）
       * `90004120 Servant of Cocytus`（Follower, 1费 13/13）
       * `90004130 Demon of Purgatory`（Follower, 4费 9/6, `Fanfare: Deal 4 damage to all enemy followers.`）
       * `90004310 Astaroth's Reckoning`（Spell, 10费, `Set the enemy leader's max defense to 1.`）
2. **在 `BattleState` 初始化或 `DeckDefTable` 中提供 `RegisterBuiltinTokens(BattleState state, Lexicon lex)`**：
   * 保证任何 `BattleState` 实例都天然认识 `Magic Sediment (90031210)`、`Divine Evidence (90001210)`、以及 `Apocalypse Deck` 的 4 张卡，绝不出现 `ReplaceDeck` 后抽上来 `Def == null` 的废卡！

---

# 三、 完整后端对局引擎设计（升级 `MatchRunner.cs`）

目前的 `MatchRunner.cs` 只有 200 行，既拿不到 `PendingChoice`，也不知道当前有哪些合法操作，一旦卡面弹出选择就会卡死。请按以下规格升级 `MatchRunner`：

## 3.1 暴露交互状态与选择策略接口（`IChoicePolicy`）

```csharp
public interface IChoicePolicy
{
    /// <summary>当 VM 挂起等待玩家做选择时，返回选中的实体 ID 或模式下标列表。</summary>
    IReadOnlyList<int> Select(BattleState state, PendingChoice pending);
}

/// <summary>默认确定性策略：永远按顺序取前 MinSelect 个合法候选（用于自动化回归与快速模拟）。</summary>
public sealed class FirstLegalChoicePolicy : IChoicePolicy
{
    public static readonly FirstLegalChoicePolicy Instance = new();
    public IReadOnlyList<int> Select(BattleState state, PendingChoice p)
        => p.Candidates.Take(Math.Max(1, p.MinSelect)).ToList();
}

/// <summary>脚本化策略：按测试预设的队列依次喂入选择，队列空时回退到 FirstLegalChoicePolicy。</summary>
public sealed class ScriptedChoicePolicy : IChoicePolicy
{
    private readonly Queue<IReadOnlyList<int>> _script = new();
    public void Enqueue(params int[] choices) => _script.Enqueue(choices);
    public IReadOnlyList<int> Select(BattleState state, PendingChoice p)
        => _script.Count > 0 ? _script.Dequeue() : FirstLegalChoicePolicy.Instance.Select(state, p);
}
```

在 `MatchRunner` 中：
1. 暴露属性：
   * `public BattleState State => _state;`
   * `public CardVm Vm => _vm;`
   * `public PendingChoice PendingChoice => _vm.Pending;`
   * `public bool IsWaitingForInput => _vm.Status == VmStatus.WaitingForInput && _vm.Pending != null;`
   * `public IChoicePolicy AutoChoicePolicy { get; set; }`（为 `null` 时挂起等待外部手动调 `SubmitChoice`；非 `null` 时由 `DrainVm()` 自动完成选择并继续推进！）
2. 统一推进入口 `private void DrainVm()`：
   ```csharp
   private void DrainVm()
   {
       int guard = 0;
       while (true)
       {
           var status = _vm.StepUntilBlocked();
           if (CheckFinished()) return;
           if (status != VmStatus.WaitingForInput || _vm.Pending == null) return;
           if (AutoChoicePolicy == null) return; // 交给外部 UI 或测试手动 SubmitChoice
           if (++guard > 200) throw new InvalidOperationException("自动选择死循环");

           var chosen = AutoChoicePolicy.Select(_state, _vm.Pending);
           _vm.SubmitChoice(_vm.Pending.ChoiceId, chosen);
       }
   }
   ```
3. 新增手动提交入口 `public bool SubmitChoice(int choiceId, IReadOnlyList<int> selectedIds)`：
   * 调用 `_vm.SubmitChoice(choiceId, selectedIds);`
   * 调用 `DrainVm();`
   * 返回 `!CheckFinished()`。
4. **操作防呆守卫**：当 `IsWaitingForInput == true` 时，禁止执行 `PlayCard / Evolve / EngageAmulet / FuseCards / UseExtraPp / Attack / EndTurn`（返回 `false` 或抛异常），必须先 `SubmitChoice` 消解当前挂起！

---

## 3.2 完整合法动作枚举器（`GetLegalActions`）

为了让后端能够自己跑完一整局对战（Bot vs Bot），`MatchRunner` 必须提供 `GetLegalActions()`，涵盖《意见c》2.3 节的全部 6 种主阶段主动操作：

```csharp
public enum PlayerActionKind
{
    PlayCard,       // 打出手牌 (TargetEntityId = 手牌 EntityId)
    EngageAmulet,   // 启动护符 (TargetEntityId = 场上护符 EntityId)
    FuseCards,      // 手牌融合 (TargetEntityId = 主体卡 EntityId, MaterialIds = 材料 EntityId 列表)
    Evolve,         // 手动普通进化 (TargetEntityId = 场上随从 EntityId)
    SuperEvolve,    // 手动超进化 (TargetEntityId = 场上随从 EntityId)
    UseExtraPp,     // 后手按额外能量点
    Attack,         // 随从攻击 (SourceEntityId = 攻击方随从, TargetEntityId = 防守方随从或主战者)
    EndTurn         // 结束回合
}
```
`GetLegalActions()` 依次扫描当前回合玩家 `p = _state.ActivePlayer`：
1. **出牌**：遍历 `Players[p].Hand`，调用 `_turns.CanPlayCard(p, card, out _)`，合法则产出 `PlayCard`。
2. **启动护符**：遍历 `Players[p].Board`，调用 `_turns.CanEngageAmulet(p, e, out _)`，合法则产出 `EngageAmulet`。
3. **融合**：遍历 `Players[p].Hand` 中可融合的 `baseCard`，找出手牌中所有满足 `CanFuseCards(p, baseCard, new[]{ m })` 的材料 `m`，产出 `FuseCards`。
4. **手动进化 / 超进化**：若 `_turns.CanEvolve(p)` 或 `_turns.CanSuperEvolve(p)`，遍历 `Players[p].Board` 中未进化的随从，产出 `Evolve` / `SuperEvolve`。
5. **额外能量点**：若 `_turns.CanUseExtraPp(p)`，产出 `UseExtraPp`。
6. **攻击**：遍历 `Players[p].Board` 中的随从 `atk`，遍历对手场上随从与对手主战者 `def`，若 `_combat.CanAttack(atk, def, out _)` 为真，产出 `Attack(atk, def)`。
7. **结束回合**：永远包含 `EndTurn`。

---

# 四、 从「语义测试」升维到「效用测试」的完整验收规范

这是本次任务最核心的交付物。请在 `src/KernelV3/Vm/` 下新建两个测试文件：**`Regress.TestsetUtility.cs`**（单卡效用实测）与 **`Regress.FullMatch.cs`**（完整对局模拟与不变量门禁），并接入自测入口。

## 4.1 第一层：`testset_cards.json` 全卡「效用级」实测矩阵（`Regress.TestsetUtility.cs`）

**铁律：严禁只测 `Compile().Ok`！每张卡必须放进真实的 `BattleState + TurnRunner + CombatResolver + CardVm` 中打出去/触发出来，并断言它对世界状态造成的真实改变（效用）！**

下面是 `testset_cards.json` 全部 30 张核心卡（及其 `alt_modes`）的必测效用清单，**一张都不许漏**：

| 卡号与卡名                                      | 必须构造的实战场景与动作                                                                                                                                                                                                                          | 必须断言的真实效用（World State Delta）                                                                                                                                                                                                                                  |
| :---------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`81000000`<br>Indomitable Fighter**           | ① 从手牌打出；<br>② 敌方场上有 2 个随从（3血），手动普通进化本随从并选择其中 1 个；<br>③ 下一回合我方手牌有 3 张牌，再打出一张本随从并手动超进化                                                                                                  | ① 打出抽 1 张牌；<br>② 普通进化身材变 `4/4`，被选中的敌方随从掉 2 血剩 `1` 血，未选中的仍 `3` 血；<br>③ 超进化同时触发 `Evolve:`（点选打 2）与 `Super-Evolve:`（全场敌方随从吃 `X=手牌数` 点伤害）！                                                                     |
| **`81000001`<br>Detective's Lens**              | ① 打出护符；<br>② 场上放 1 个友方随从（无突进），对该护符执行 `Engage`                                                                                                                                                                            | ① 打出后手牌新增 1 张 `Fairy`（且 `Countdown = 2`）；<br>② `Engage` 后该护符进入 `Cemetery`（`shadow + 1`），选中的友方随从获得 `rush` 关键词，当回合可攻击敌方随从！                                                                                                    |
| **`81000002`<br>Bug Alert**                     | 敌方场上放 1 个 `3/3` 随从和 1 个 `4/4` 随从；打出本法术                                                                                                                                                                                          | `3/3` 随从被破坏进墓地，`4/4` 随从存活在场；我方抽 1 张牌；本法术进墓地且 `shadow + 1`。                                                                                                                                                                                 |
| **`81000003`<br>Amataz, Origin Blader**         | 手牌里放 2 张 `Fairy`（带 `Pixie` 兵种）和 1 张非 `Pixie` 卡：<br>① 打出 `Amataz`；<br>② 敌方放 1 个 `4` 血随从，手动进化 `Amataz`                                                                                                                | ① `Amataz` 自带 `ward`，且获得 `+2/+2`（身材从 `2/2` 变 `4/4`，只算 2 张 `Pixie`）；<br>② 手动进化后（`+2/+2` 变 `6/6`），触发 `Do this 2 times: Deal 1 damage`，敌方随从掉 2 血剩 `2` 血！                                                                              |
| **`81000004`<br>Prostrating Coward**            | 主战者先扣到 15 血：<br>① **2 费时打出**：触发 `Crystallize (2)`；<br>② 连续经过 3 个我方回合开始，使 `Countdown (3)` 归 0                                                                                                                        | ① 2 费打出时作为护符进场（`Countdown = 3`），不触发随从入场回血；<br>② 3 回合后护符倒计时归 0 被破坏，触发 `Last Words` 召唤本体 `Prostrating Coward`（`4/5`，带 `bane` + `ward`），且本体进场触发 `When this follower enters the field` 为主战者回 2 血（`15 -> 17`）！ |
| **`81000005`<br>Shoddy Plaything**              | ① **2 费时打出**：触发 `Accelerate (2)`；<br>② **6 费时打出**：按本体打出                                                                                                                                                                         | ① 2 费按激奏法术打出：召唤 1 个 `1/3` 带 `ward` 的 `Shoddy Plaything` 上场，但**不触发** `Fanfare: Draw 3 cards`；<br>② 6 费按本体打出：上场且触发 `Fanfare` 抽 3 张牌！                                                                                                 |
| **`81000006`<br>Aria, Lady of the Woods**       | ① 打出 `Aria`；<br>② 手动进化 `Aria`                                                                                                                                                                                                              | ① 打出后我方 `CrestArea` 获得 `Crest: Aria, Lady of the Woods`；<br>② 进化后召唤 3 只 `Fairy`（带 `Pixie` 兵种）上场，纹章监听到每次 `Pixie` 入场，**3 只 `Fairy` 全部获得 `storm`（疾驰）**，当回合可直接打敌方主战者！                                                 |
| **`81000007`<br>Sham-Nacha, Heir to Entwining** | ① 牌组含 `Sham-Nacha`，调用 `SetupFaith()`；<br>② 打出 `81000033 Glittering Gold` 选择模式（验证信仰 `+1`）；<br>③ 当信仰 < 10 时打出 `Sham-Nacha`（不扣信仰、不加模式数）；<br>④ 当信仰 = 10 时打出 `Sham-Nacha`，随后再打一张 `Glittering Gold` | ① 开局纹章区生成 `Faith` 实体（初始 0）；<br>② 每次选模式后 `faith` 自动 `+1`；<br>③ 信仰不足 10 时不白嫖；<br>④ 信仰 = 10 时扣到 0，且 `mode_count + 1`——随后打出的 `Glittering Gold` 挂起时 `MaxSelect == 2`（可选 2 个模式）！                                        |
| **`81000010`<br>Witch's New Brew**              | ① `max_pp = 5` 时打出；<br>② `max_pp = 7`（觉醒）时打出                                                                                                                                                                                           | ① 未觉醒抽 1 张；<br>② 觉醒抽 2 张（且绝不是 `2 + 1 = 3` 张）。                                                                                                                                                                                                          |
| **`81000011`<br>Runeblade Conductor**           | 先打出 2 张牌使 `combo = 2`，再打出本卡（此时 `combo = 3`）并选敌方 5 血随从                                                                                                                                                                      | 被选中的敌方随从受到 `X = 3` 点伤害（剩 `2` 血）。                                                                                                                                                                                                                       |
| **`81000012`<br>Blaze Destroyer**               | 本卡（7费）在手牌中；我方连续打出 2 张法术卡                                                                                                                                                                                                      | 每次打出法术触发手牌中的 `On Spellboost`，本卡费用 `7 -> 6 -> 5`。                                                                                                                                                                                                       |
| **`81000013`<br>Godwood Staff**                 | ① 打出本护符（此时 `combo = 1`），结束回合（不抽牌）；<br>② 下回合先打 3 张牌（`combo = 3`），结束回合（抽 1 张）；<br>③ 启动 `Engage` 并选场上另一个友方随从                                                                                     | ① `combo < 3` 回合末不抽牌；<br>② `combo >= 3` 回合末抽 1 张；<br>③ `Engage` 自毁并给另一个友方随从上 `ward`（候选池排除自身）。                                                                                                                                         |
| **`81000014`<br>Edelweiss, Sagelight Ward**     | ① 场上无土之印时打出；<br>② 场上有 2 层土之印、敌方有 1 个 4 血随从时打出                                                                                                                                                                         | ① 无土之印时不进化、不打伤害；<br>② 有 2 层土之印时：扣除 2 层土之印（土之印护符归 0 破坏）$\rightarrow$ 自动进化（变 `5/6`）$\rightarrow$ 触发 `<ev>When this follower evolves` 打死敌方 4 血随从！                                                                     |
| **`81000015`<br>Reno, Luxwing Featherfolk**     | 打出 `Reno`，手动超进化（变 `5/5`，获 `max_attacks_per_turn = 2`），1 回合内连续攻击 2 个敌方随从                                                                                                                                                 | 每次与敌方随从交战触发 `Clash:` 打敌方主战者 1 血（共 2 血），加上超进化击杀 2 个随从的 2 次 1 点溢出伤害，敌方主战者共掉 `4` 血，且 1 回合成功攻击 2 次！                                                                                                               |
| **`81000020`<br>Ghost**                         | ① 打出 `Ghost` 直接攻击敌方主战者，然后结束回合；<br>② 召唤另一只 `Ghost` 与敌方 `2/2` 随从交战被打死                                                                                                                                             | ① 带 `storm` 当回合打脸 1 血，回合结束被 `Banish`；<br>② 战死时触发离场替代，进入 `Banished` 而不是 `Cemetery`，`shadow` 不增加，`DestroyedThisMatch` 为空！                                                                                                             |
| **`81000021`<br>Sinciro, Heir to Usurpation**   | 手牌中将 2 张不同名的 `Loot` 卡和 1 张重复名的 `Loot` 卡融合进 `Sinciro`：<br>① 打出 `Sinciro`；<br>② 手动超进化 `Sinciro`                                                                                                                        | ① `fuse_kinds == 2`（同名只算 1 种），`Fanfare` 对敌方全体随从+主战者造成 2 点伤害；<br>② 超进化复刻 `Fanfare`，再次对敌方全体造成 2 点伤害！                                                                                                                            |
| **`81000022`<br>Striker Artifact**              | 手牌中分别测试融合总费用为 `1`、`2`、`3` 的 `Artifact` 卡进 `Striker Artifact`                                                                                                                                                                    | 在手牌中立即触发 `OnFuse` 变身，分别变为 `Ominous Artifact α`、`Ominous Artifact β`、`Ominous Artifact γ`！                                                                                                                                                              |
| **`81000023`<br>Slaus, Revolving Wheel**        | ① 打出 `Slaus`（带 `ambush`），未进化结束回合；<br>② 下回合手动进化 `Slaus` 后结束回合                                                                                                                                                            | ① 未进化时回合末不给纹章；<br>② 进化后回合末给**对手（Player 1）**的 `CrestArea` 贴上 `Crest: Slaus`。                                                                                                                                                                   |
| **`81000024`<br>Sandalphon, Primarch**          | 将 `Sandalphon` 放在牌库中：<br>① `evolve_count = 5` 时开始回合；<br>② `evolve_count = 6` 时开始回合                                                                                                                                              | ① 5 次进化时留在牌库；<br>② 6 次进化时在 `TurnStart` 自动从牌库跳到战场（`Board`）！                                                                                                                                                                                     |
| **`81000025`<br>Obsessed Test Subject**         | 依次召唤/打出第 1、2、3、4、5、6 张 `Obsessed Test Subject`（前 5 张可中途死掉离场），敌方场上放随从                                                                                                                                              | 第 1～5 张进场时敌方随从无事；第 6 张进场时（此前已有 5 张其他同名卡在本局进过场），敌方全场随从被破坏！                                                                                                                                                                 |
| **`81000030`<br>Pascale's Dance**               | 场上放 1 个 `3/4` 友方随从：<br>① 土之印 = 5 层时打出；<br>② 土之印 = 10 层时打出                                                                                                                                                                 | ① 层数不足 10 时不消耗土之印，随从仍为 `3/4`；<br>② 10 层时消耗 10 层土之印，随从攻防翻倍变为 `6/8`（`MaxLife = 8`）！                                                                                                                                                   |
| **`81000031`<br>Mjerrabaine, Great Manifest**   | 获得该纹章/入场                                                                                                                                                                                                                                   | 牌库被原子替换为 40 张新卡（旧牌库不进 `Banished`、不加 `shadow`），且新牌库抽上来的卡 `Def != null` 可正常打出！                                                                                                                                                        |
| **`81000032`<br>Octrice, Hollowness**           | 在场时（`Countdown = 8`），每次打出或融合 1 张 `Loot` 卡                                                                                                                                                                                          | 每次打出或融合 `Loot` 卡，倒计时推进 1（`-1`）；推进到 0 时触发 `Last Words` 将 `Remnant of Hollowness` 加入手牌！                                                                                                                                                       |
| **`81000033`<br>Glittering Gold**               | 打出法术，挂起后分别测试选模式 `1`、`2`、`3`                                                                                                                                                                                                      | 选完模式后法术才进墓地；模式 1 抽 1 张、模式 2 打敌方主战者 2 血、模式 3 回我方主战者 2 血。                                                                                                                                                                             |
| **`81000034`<br>City of Babelon**               | 打出护符（`Countdown = 1`），结束回合                                                                                                                                                                                                             | 回合末不弹窗，自动按 `1 -> 2 -> 3` 顺序执行：随机打敌方随从 2 伤 $\rightarrow$ 抽 1 张牌 $\rightarrow$ 主战者回 2 血；下回合初倒计时归 0 破坏。                                                                                                                          |
| **`81000035`<br>Shakdoh, Nightblossom**         | 手牌有 4 张同费用卡，牌库有 10 张同费用卡，打出 `Shakdoh`                                                                                                                                                                                         | 循环执行 2 次「手牌洗回牌库 $\rightarrow$ 抽等量张数（4张）$\rightarrow$ 判定手牌有 4 张同费卡对敌方全体打 4 伤」，敌方主战者共吃 `8` 点伤害！                                                                                                                           |
| **`81000036`<br>Adventurers' Guild**            | ① 牌库顶是法术、第 2 张是随从，打出本护符；<br>② 启动 `Engage` 并选友方随从                                                                                                                                                                       | ① `Fanfare: Draw a follower` 跳过法术定向检索抽到随从；<br>② `Engage` 自毁、给友方随从 `rush`、再抽 1 张牌（三动作全执行）！                                                                                                                                             |
| **`81000037`<br>Ancient Cannon**                | ① 打出护符（手牌获得 `Gear of Ambition`）；<br>② 在手牌中对 `Gear of Ambition` 进行一次 `Fuse`                                                                                                                                                    | ① 手牌拿到 `81000038 Gear of Ambition`；<br>② 融合时触发 `Ancient Cannon` 的 `Whenever you Fuse`，对随机敌方随从造成 2 点伤害！                                                                                                                                          |
| **`81000038`<br>Gear of Ambition**              | ① 在手牌中尝试直接 `PlayCard`；<br>② 将 1 张 `Artifact` 护符融合进手牌中的 `Gear of Ambition`                                                                                                                                                     | ① 因 `Can't be played`，直接打出返回 `false`；<br>② 融合后在手牌中立即变身为 `81000022 Striker Artifact`（带 `rush`，可正常打出或继续融合）！                                                                                                                            |
| **`81000039`<br>Yuna, Occult Hunter**           | 打出 `Yuna`（自带 `ward`），然后将其破坏                                                                                                                                                                                                          | 触发 `Last Words`，手牌中同时加入 1 张 `Ghost` 和 1 张 `Bat`（共 +2 张手牌）！                                                                                                                                                                                           |

---

## 4.2 第二层：完整对局模拟与 7 大全局不变量门禁（`Regress.FullMatch.cs`）

除了单卡效用测试外，必须编写一个 **`RunFullMatchSimulation()`**，用测试集卡池组出两副 40 张牌组，通过 `MatchRunner` 跑完 **10 局不同随机种子（`seed = 1..10`）的完整对战**：

1. **驱动方式**：
   * 调用 `mr.Start(firstPlayer: seed % 2, deck0, deck1)`；
   * 执行 `mr.Mulligan(0, ...)` 与 `mr.Mulligan(1, ...)`，然后 `mr.ConfirmMulligan()`；
   * 在主循环中（当 `mr.Phase == MatchPhase.Playing`）：
     * 从 `mr.GetLegalActions()` 中按确定性启发策略（优先使用 `ExtraPp` $\rightarrow$ `Fuse` $\rightarrow$ `PlayCard` $\rightarrow$ `Engage` $\rightarrow$ `SuperEvolve / Evolve` $\rightarrow$ `Attack` $\rightarrow$ `EndTurn`）挑一个动作执行；
     * 若遇到 `mr.IsWaitingForInput`，由 `FirstLegalChoicePolicy` 提交选择；
     * **每执行完任何一个动作后，立即调用 `AssertMatchInvariants(st, vm)` 检查以下 7 条铁律**！

2. **每步必查的 7 条全局不变量（`AssertMatchInvariants`）**：
   * **不变量 1（区域容量铁律）**：双方 `Board.Count <= 5`、`Hand.Count <= 9`、`CrestArea.Count <= 5`。
   * **不变量 2（区域归属唯一铁律）**：没有任何一个 `RuntimeEntity` 同时出现在两个区域列表里，且每个区域列表里的实体 `e.Zone` 必须等于该区域的 `ZoneRef`（直接抓死 `SummonClue` 漏 `Detach` 那种 Bug！）。
   * **不变量 3（计数器上下限铁律）**：双方 `0 <= pp <= 10`、`0 <= max_pp <= 10`、`0 <= ep <= 2`、`0 <= sep <= 2`、`shadow >= 0`、`combo >= 0`、`rally >= 0`。
   * **不变量 4（场上无死尸铁律）**：当 `!mr.IsWaitingForInput` 时，双方 `Board` 上绝不存在 `Def.Kind == CardKind.Follower && Life <= 0` 的随从，也绝不存在 `Def == null` 的幽灵空壳实体！
   * **不变量 5（纹章同名唯一铁律）**：双方 `CrestArea` 中，非信仰（`!e.IsFaith`）的纹章绝不存在两个相同 `Def.CardId` 的实例。
   * **不变量 6（可堆叠护符唯一铁律）**：双方 `Board` 上最多只有 1 个 `Earth Sigil` 护符（且层数 $> 0$），最多只有 1 个 `Clue` 护符（且层数 $> 0$）。
   * **不变量 7（正常终局铁律）**：10 局对战全部在有限回合内（$\le 50$ 回合）进入 `MatchPhase.Finished`，`mr.Winner()` 为 `0`、`1` 或 `-2`，且全程 `vm.Status != VmStatus.Faulted`、`!vm.StateCorrupted`！

---

# 五、 给编码 Agent 的五步施工指令（按顺序推进，每步自检）

请将以下五步作为硬性任务清单交给编码 Agent：

* **Step 1：在 `CardVm` 落地 `_hostContinuations` 并修复 `SubmitChoice(SelectMode)` 与触发排序**
  * 实现方案 1（`CardVm._hostContinuations`），改造 `TurnRunner.StartTurn`、`TurnRunner.EndTurn`、`TurnRunner.PlayCard`、`TurnRunner.PlayAsAltMode`、`CombatResolver.ExecuteCombat`。
  * 修复 Bug 1（`CardVm.SubmitChoice` 的 `SelectMode` 分支不再提前调 `StepUntilBlocked()`）。
  * 修复 Bug 5（`CardVm.FlushNextTrigger` 同一事件内自身直接能力优先于旁观监听能力）。
* **Step 2：修复融合、启动护符、幽灵离场、线索合并、结晶卡号（Bug 2, 3, 4, 6, 7, 8）**
  * 修复手牌 `OnFuse` 触发与 `FuseMaterialFilter` 校验（Bug 2 & 3）。
  * 修复 `EngageAmulet` 自动读取护符 `OnEngage` 能力与费用（Bug 4）。
  * 修复 `DestroyByState` 与 `MoveEntity` 的 `ShouldBanishOnLeave` 检查（Bug 6）。
  * 修复 `SummonClue` 漏 `Detach` 与 `MergeStackableAmulet` 线索护符走 `BanishEntity`（Bug 7）。
  * 修复 `CrystallizeDef / AccelerateDef` 继承本体 `CardId` 与离场还原 `OriginalDef`（Bug 8）。
* **Step 3：统一测试集数据与内置衍生卡池（Bug 9）**
  * 同步更新 `tools/gen_testset.py` 与 `data/cards/testset_cards.json`，把 30 张带 `alt_modes` 的 V2 测试卡、单要素覆盖卡、以及所有被引用的 Token 卡（`Fairy`、`Knight`、`Guardian Golem`、`Bat`、`Ominous Artifact α/β/γ`、`Remnant of Hollowness`、`Ersatz Elimination`、`Kindled Blade`）和启示录牌组 4 张卡全部纳入统一卡池注册器。
* **Step 4：升级 `MatchRunner`（支持 `PendingChoice`、`IChoicePolicy`、`GetLegalActions`）**
  * 按第三章设计补全 `CanPlayCard`、`CanEngageAmulet`、`CanFuseCards`、`CanUseExtraPp` 与 `GetLegalActions()`。
* **Step 5：编写并跑通 `Regress.TestsetUtility.cs`（30 卡全效用矩阵）与 `Regress.FullMatch.cs`（10 局完整对战 + 7 大不变量检查）**
  * 严格执行 `AGENT_RULES.md` 第七节的提交门禁：
    1. `dotnet build ShadowverseFan.csproj -v q --nologo` $\rightarrow$ 0 错误
    2. 运行全部测试（含新增的 `RunTestsetUtility()` 与 `RunFullMatch()`）$\rightarrow$ 100% 全绿
    3. `python tools/check_engine.py` $\rightarrow$ `ALL ENGINE CHECKS PASSED`