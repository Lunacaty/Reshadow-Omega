我把当前仓库（《64》）与我之前给你的《38》《54》《55》《66a》《66b》原版设计，以及**《影之诗：超凡世界（Shadowverse: Worlds Beyond）》官方规则书**做了一次全方位的逐行比对。

结论是：**不仅英文编译器偏离了原设计的 5 个关键约束，而且战斗与虚拟机层存在 10 处严重违背《影之诗：超凡世界》官方游戏规则的硬伤！**（有些地方它甚至自己编造了不存在的规则写进注释里）。

下面分两部分为你彻底清点：**第一部分是「对原架构设计的偏离」**，**第二部分是「对《超凡世界》官方规则的违背」**。

---

# 第一部分：当前代码对 Gemini 原架构设计的 6 处核心偏离

我们在《38》《54》《55》里设计的是一套**「边界清晰、正交无冗余、零副作用」**的架构，但编码 Agent 在实现时偷工减料，造成了以下 6 处架构偏离：

### 1. Stage 1 分段器偏离：我设计的是「保留结构树」，它写成了「暴力拍平字符串」
* **原设计（《55》3.2 节 `HtmlBlockSegmenter`）**：先提取 `<ridx=N>` 选项树，再按 `<hr>`、`<ev>`、`<sev>` 和换行符 `\n` 切出独立的能力块（`RawAbilityBlock`）。每个能力块内部的多句话（`.` 分隔）共享同一个触发器头。
* **它的偏离（`EnglishCompiler.cs` 第 129、173 行）**：在 `Preprocess` 里把 `\n` 全替换成了空格，然后按句号 `.` 切开后**每句话都新建一个默认 `OnPlay`（入场曲）的能力**。这直接导致护符的 `Countdown` 和下一行粘连、`Engage:` / `Evolve:` 的第二句话全部变成入场曲。

### 2. Stage 4 消解 Pass 偏离：我设计的是「4 个独立语义 Pass」，它把前 3 个 Pass 省掉了
* **原设计（《38》第 5 节）**：Stage 3 只管把词变成初步节点，随后由 4 个专门的 Pass 处理上下文：
  * `Pass 4.1 ModeTreeStitcher`（模式树缝合，含 `Give N random abilities from the following`）
  * `Pass 4.2 VariableResolver`（两遍扫描：先绑全卡/引号内的 `X is ...`，再解析动作）
  * `Pass 4.3 AnaphoraResolver`（代词寄存器绑定：区分触发源 `$trigger`、选中目标 `$selected`、新生成卡 `$created`）
  * `Pass 4.4 InsteadWeaver`（基于不可变 `record with` 的透镜覆写）
* **它的偏离**：
  * **彻底没写 `Pass 4.3`**：在 `TargetParser` 里把所有 `"it / them"` 硬编码绑死到 `$selected`。结果全卡池 30 张 `Whenever X enters the field, give it ...` 的卡全部去读空的 `$selected`（应该读 `$trigger`）。
  * **`InsteadWeaver` 不做属性覆写，而是整句替换**：我的设计（《55》3.4 节）是用 `with` 透镜只替换前一句的 `Amount` / `Count` / `Target`（从而保留前一句的卡名和目标，如 `Summon a Megalorca` + `Summon 2 instead` $\rightarrow$ `Summon 2 Megalorca`）。它倒好，直接把残缺的后一句放进 `Then` 分支，导致卡名和目标丢失。

### 3. AST 层偏离：`MoveZoneNode` 漏掉了 `bool IsDestroy` 区分标志
* **原设计（《55》2.3 节第 10 项）**：`MoveZoneNode` 明确带有 `bool IsDestroy = false`（区分「被破坏进墓地 `Destroy`」与「被弃牌进墓地 `Discard` / 法术结算完进墓地」）。
* **它的偏离（`EffectNode.cs` 第 172 行）**：把 `IsDestroy` 删了！结果在虚拟机里，`Destroy an enemy follower` 只是调用了普通的 `MoveEntity(..., Cemetery)`，**既不触发谢幕曲（`Last Words`），也不加墓场（`Shadows`）**！

### 4. VM 与 Battle 层边界偏离：两套伤害、两套进化、两套破坏各自为政！
* **原设计（《66b》3.3 节）**：`CardVm` 的所有伤害、破坏、进化指令，**必须统一走 `BattleState` 的规则管线（`ApplyDamagePipeline`、`DestroyEntity`）**。
* **它的偏离**：
  * 它在 `CombatResolver.cs` 写了一套带屏障（`Barrier`）、超进化免伤的 `ApplyDamage`，却在 `CardVm.Nodes.cs`（第 99 行）写了一套只有 `t.Life -= amount;` 的裸扣血！导致**所有法术和能力造成的伤害，完全无视屏障、无视伤害上限、无视超进化免伤**！

### 5. `CardDef.InnateKeywords` 与 `InnateCounters` 形同虚设
* **原设计（《55》2.1 节）**：卡牌自带的常驻关键词（`Ward`, `Storm`, `Rush`）和初始计数器（`Countdown(3)`, `X starts at 2`）直接存在 `CardDef.InnateKeywords` 和 `InnateCounters` 里，实体入场时自动挂载到 `RuntimeEntity.Keywords` 和 `Counters` 上。
* **它的偏离**：`EnglishCompiler` 把裸关键词编译成了 `AbilityDef { Trigger = PassiveAura, Body = [ModifyKeywordNode] }`，但在 `BattleState.CreateEntity` 和 `CardVm` 里**根本没有任何地方去执行 `PassiveAura` 能力**！这意味着：**现在一张印着 `Ward` 或 `Storm` 的随从被召唤上场后，它的 `entity.Keywords` 是空的，既没有守护也没有疾驰！**

---
---

# 第二部分：当前代码违背《影之诗：超凡世界》官方规则的 10 大硬伤

如果你的目标是复刻《影之诗：超凡世界（SV:WB）》，下面这 **10 处规则错误** 每一处都会让对局变成另一个游戏，必须让它逐条修正：

---

## ❌ 规则违背 1：自己瞎编了「先手第一回合不抽牌」！（`TurnRunner.cs` 第 81 行）
* **罪证代码**：
  ```csharp
  // 6. 常规抽 1 张（先手第一回合不抽，这是 WB 规则）
  bool isFirstTurnOfFirstPlayer = _state.TurnNumber == 1 && playerId == 0;
  if (!isFirstTurnOfFirstPlayer)
      _state.DrawCards(playerId, 1);
  ```
* **《超凡世界》真实官方规则**：
  * 它把《炉石传说》或《游戏王》的规则安到《影之诗：超凡世界》头上了！
  * 在 **《影之诗：超凡世界》** 中：双方起手抽 **4 张牌**（可换牌 1 次）；**从先手第 1 回合开始，每个回合开始时当前回合玩家都抽 1 张牌**（先手第 1 回合抽 1 张变 5 张，后手第 1 回合也抽 1 张变 5 张；一代是后手第 1 回合抽 2 张，WB 改成了后手第 1 回合也只抽 1 张，但先手第 1 回合永远是抽 1 张的！）。
* **修复**：删掉 `isFirstTurnOfFirstPlayer` 判断，每回合开始无条件 `_state.DrawCards(playerId, 1);`！

---

## ❌ 规则违背 2：《超凡世界》最核心的「后手额外能量点（Extra PP）」机制完全缺失！
* **《超凡世界》真实官方规则**：
  * 为了补偿后手，后手玩家（`playerId == 1`）拥有 **额外能量点（Extra Play Point / 额外 PP）** 按钮：
  * 一局对战中可使用 **2 次**（**第 1～5 回合期间可使用 1 次，第 6 回合及以后可使用 1 次**；若前 5 回合没用，也不会累加到第 6 回合用 2 次，每回合最多按 1 次）。
  * 按下后，本回合临时获得 `pp + 1`（允许临时突破当前 `max_pp`，但不增加 `max_pp`）。
* **现状与修复**：`PlayerState` 和 `TurnRunner` 里完全没写。必须在 `PlayerState` 增加 `bool UsedEarlyExtraPp, UsedLateExtraPp, UsedExtraPpThisTurn`，并在 `TurnRunner` 提供 `ActivateExtraPp(int playerId)`！

---

## ❌ 规则违背 3：超进化（Super-Evolve）违反了 3 条官方铁律！
* **《超凡世界》真实官方规则**：
  1. **同时触发两种能力**：当随从进行「超进化」时，**同时触发其 `Evolve:`（进化时）和 `Super-Evolve:`（超进化时）两种能力**！（除非卡面写明 `Super-Evolve: ... instead` 替代了原进化效果）。
  2. **我方回合无敌**：超进化随从在**自己的回合内**，受到的伤害强制变为 `0`，且**不能被任何能力破坏**。
  3. **击飞贯穿 1 伤**：每当超进化随从攻击并破坏敌方随从时（**无论是通过攻击伤害本身，还是攻击时触发的能力将其破坏**），对敌方主战者造成 1 点伤害。
* **当前代码的错误**：
  * `TurnRunner.Evolve`（第 184 行）：无论普通进化还是超进化，**只发了 `CoreEvent.OnEvolve`，根本没发 `CoreEvent.OnSuperEvolve`**！导致所有卡的 `Super-Evolve:` 能力在手动超进化时**永远不触发**！
  * 反过来，`CardVm.DoEvolve`（第 300 行，效果自动进化）：超进化时只发 `OnSuperEvolve` 不发 `OnEvolve`，且**忘了把 `t.IsEvolved` 设为 `true`，也忘了加 `+2/+2` 或 `+3/+3` 属性**！
  * `BattleState.DestroyEntity`（第 224 行）：根本没检查 `if (e.IsSuperEvolved && e.PlayerId == ActivePlayer && e.Life > 0) return;`，导致超进化随从在自己回合会被破坏法术直接炸死！

---

## ❌ 规则违背 4：能力造成的「破坏（Destroy）」不触发谢幕曲、不加墓场、不能被亡者召还！
* **位置**：`CardVm.Nodes.cs` 第 240～258 行 `DoMoveZone`
* **致命漏洞**：
  * 当卡牌效果写 `"Destroy an enemy follower"` 时，编译器生成 `MoveZoneNode { ToZone = ZoneRef.Cemetery }`。
  * 在 `CardVm.DoMoveZone` 执行时，它直接调了 `_world.MoveEntity(t, ZoneRef.Cemetery, t.PlayerId)`，而**没有调用 `BattleState.DestroyEntity(t)`**！
  * 同时，手牌弃牌（`Discard`）也是 `MoveZoneNode { ToZone = ZoneRef.Cemetery }`！
* **灾难后果**：
  1. 场上随从/护符被法术或能力破坏时，**不触发 `OnDestroy`（谢幕曲 `Last Words` 全部失灵）**！
  2. **不加 `shadow`（墓场数不 +1）**，且不记入 `DestroyedThisMatch`（导致 `Reanimate` 亡者召还永远找不到被法术解掉的随从）！
  3. 相反，如果把所有进墓地都算破坏，那弃牌（`Discard`）又会错误触发谢幕曲！
* **修复**：
  * 在 `MoveZoneNode` 上恢复我们原设计的 `public bool IsDestroy { get; init; }`（`ParseMove("destroy")` 时设为 `true`，`"discard"` 时为 `false`）；
  * 在 `IVmWorld` 接口增加 `void DestroyEntity(RuntimeEntity e);`；
  * 当 `n.IsDestroy && t.Zone == ZoneRef.Board` 时，调用 `_world.DestroyEntity(t)`（并在里面检查 `cannot_destroy` 和超进化免死）！
  * 当 `t.Zone == ZoneRef.Hand && n.ToZone == ZoneRef.Cemetery`（即弃牌 `Discard`）时，发出 `CoreEvent.OnDiscard` 并令 `shadow + 1`！

---

## ❌ 规则违背 5：灵气（`Aura`）与潜行（`Ambush`）的规则写反了！
* **《超凡世界》真实官方规则**：
  * **`Ambush`（潜行）**：既不能被敌方随从攻击，也**不能被敌方能力选中（Choose）**。且潜行随从**造成伤害或攻击时解除潜行**。
  * **`Intimidate`（威慑）**：**不能被敌方随从攻击**（但可以被敌方能力选中）。
  * **`Aura`（灵气）**：**不能被敌方能力选中（Choose）**（但**可以被敌方随从正常攻击**！）。
* **当前代码的荒唐实现**：
  * 在 `CombatResolver.CanAttack`（第 59 行）：居然写了 `if (Has(defender, "aura")) { reason = "灵气(Aura)的随从不能被对手能力选中"; return false; }` —— **把 `Aura` 写进了随从攻击检查里，导致带「灵气」的随从无法被随从攻击**！
  * 而在 `VmEval.ResolveRef` / `CardVm.ResolveOrBlock`（能力选目标的地方）：**完全没有检查敌方目标的 `Aura` 和 `Ambush`**！导致敌方法术可以随便点选你的「灵气」和「潜行」随从！
  * 而且在 `CombatResolver.ExecuteCombat` 中：**攻击者攻击后忘了移除自身的 `ambush`（潜行）关键词**！

---

## ❌ 规则违背 6：爆能强化（`Enhance`）先扣基础费再判剩余 PP，且不扣爆能费！
* **位置**：`TurnRunner.PlayCard`（第 120 行） vs `EnhanceWeaver.cs`（第 84 行） vs `CostExecutor.cs`
* **当前代码的荒唐逻辑**：
  * 假设你手里有一张 **2 费、Enhance (4)** 的随从（`Indomitable Fighter`），你当前有 **4 点 PP**。
  * 你调用 `TurnRunner.PlayCard`：
    1. 第 124 行：`PlayCard` 先扣掉了基础费用 `card.Cost`（2 点 PP），你现在**只剩 2 点 PP**；
    2. 第 138 行：触发 `OnPlay`，进入 `EnhanceWeaver` 生成的 `if (ctr:pp >= 4)` 判断 —— 因为你刚才已经被扣了 2 点 PP，只剩 2 点 PP，`pp >= 4` 判定为 **false**！
    3. 结果：**你有 4 点 PP 打出 Enhance(4) 的卡，只花了 2 点 PP，且 Enhance(4) 效果根本不触发**！
    4. 反过来，如果你有 6 点 PP 打出它：`PlayCard` 扣 2 点剩 4 点，`EnhanceWeaver` 看到 `pp >= 4` 触发了效果，但 `EnhanceWeaver` 把 `Costs` 清空了（第 99 行 `Costs = Array.Empty<CostSpec>()`），所以**额外那 2 点 Enhance 费用永远没扣（白嫖爆能）**！
* **《超凡世界》真实官方规则与修复**：
  * 在 `TurnRunner.PlayCard` 出牌扣费时：检查该卡所有 `OnPlay` 能力上的 `Enhance (N)` 阈值。若当前 `pp >= N`，则**本次出牌实际消耗的 PP 为最高满足的 `Enhance` 阈值 `N`**（直接扣除 `N` 点 PP），并在 `VmEvent(OnPlay)` 的 `Amount` 字段记录本次实际支付的 PP（`paidPp = N`）！
  * `EnhanceWeaver` 判定条件改为比较本次出牌支付的 PP（或 `paid_pp >= N`），彻底解决先扣费导致判定失败和白嫖费用的 Bug！

---

## ❌ 规则违背 7：《超凡世界》的「土之印（Earth Sigil）」堆叠规则与「土之秘术（Earth Rite）」完全脱节！
* **《超凡世界》真实官方规则**：
  * 在《超凡世界》中，土之印（`Earth Sigil`）规则做了重大革新：**全场土之印护符自动合并堆叠为 1 个**！
  * 当一个带 `Earth Sigil` 的护符入场时，计数设为 1；场上已有的其他友方 `Earth Sigil` 护符会被合并，其层数全部加到这个新护符上（只占 1 个格子）；`Gain X earth sigils` 会给场上的土之印护符层数 `+X`（若场上没有，则召唤 1 个层数为 `X` 的土之印护符）；当层数归 0 时该护符被破坏。
* **当前代码的矛盾**：
  * `ActionParser` 把 `Gain an earth sigil` 编译成了修改玩家计数器 `_lex.Counter("earth_sigil")`，`EnglishCompiler.AndCosts` 也是查玩家计数器 `ctr:earth_sigil >= N`。
  * 但是 `CostExecutor.CanPay`（第 44 行）却去查 `world.EnumerateZone(Board, playerId).Count(e => e.Def.Kind == Amulet) < need`（去数场上有几个护符实体，而且在 `Pay` 里根本没扣减 `earth_sigil` 计数器）！
  * **结果**：只要场上没有足够数量的护符实体，哪怕你有 10 层 `earth_sigil` 计数器，`CostExecutor` 也会拦住不让触发；而一旦触发了，你的 `earth_sigil` 层数一分钱都不扣！

---

## ❌ 规则违背 8：纹章区（`CrestArea`）满 5 个上限失效，且未限制同名纹章唯一性！
* **《超凡世界》真实官方规则**：
  * 主战者最多同时拥有 **5 个纹章（Crest）**，且**不能同时拥有两个同名纹章**（若已有同名纹章或已满 5 个纹章，无法再获得新纹章）。
* **位置**：`BattleState.cs` 第 160～181 行 `PlaceInZone`
* **罪证代码**：
  ```csharp
  int cap = PlayerState.Capacity(zone); // CrestArea 返回 5
  if (cap >= 0 && list.Count >= cap) {
      if (zone == ZoneRef.Board) { ... return; }
      if (zone == ZoneRef.Hand) { ... return; }
      // ← 漏写了 ZoneRef.CrestArea！！代码直接往下走，执行了 list.Add(e)！
  }
  ```
* **后果**：当 `CrestArea` 满 5 个时，上面的 `if` 块既没有处理 `CrestArea` 也没有 `return`，直接往下执行 `list.Add(e)`，导致纹章可以无限塞进纹章区！且没有检查同名纹章是否已存在。

---

## ❌ 规则违背 9：手牌爆牌（第 10 张牌）时漏加墓场（`Shadows + 1`）！
* **《超凡世界》真实官方规则**：手牌上限为 **9 张**。当手牌已满 9 张时，抽到的牌会被直接破坏送入墓场，**并且使墓场（Shadows）+1**（但不触发谢幕曲）。
* **位置**：`BattleState.cs` 第 170 行 `PlaceInZone`
* **现状**：当 `zone == ZoneRef.Hand` 且已满 9 张时，代码只写了 `p.Cemetery.Add(e); return;`，**漏写了令该玩家的 `shadow` 计数器 +1**！

---

## ❌ 规则违背 10：常驻关键词（`InnateKeywords`）与初始吟唱（`Countdown`）入场时不生效！
* **位置**：`BattleState.cs` 第 129～153 行 `CreateEntity` & `EnglishCompiler.cs`
* **现状**：
  * 卡牌编译出来的常驻关键词（如 `Ward`、`Storm`、`Rush`、`Bane`、`Drain`）和初始吟唱（`Countdown (2)`），全被 `EnglishCompiler` 放进了 `AbilityDef { Trigger = PassiveAura }` 里。
  * 但是当 `BattleState.CreateEntity` 创建实体或 `TurnRunner.PlayCard` 把随从/护符放上场时，**既没有把 `CardDef.InnateKeywords` / `InnateCounters` 拷给 `RuntimeEntity`，也没有执行 `PassiveAura` 能力**！
  * **灾难后果**：你在实战中打出一张 `Flashstep Quickblader`（1 费 1/1 疾驰 `Storm`）或 `Leah`（2 费 0/2 守护 `Ward`），它上场后**既没有 `Storm` 也没有 `Ward`**，全成了白板随从！打出一张吟唱护符，它上场后 `Counters["countdown"]` 是 `0`，回合开始根本不会倒数！

---

# 总结：给编码 Agent 的整改优先级清单

为了让你的项目真正立住脚，请让编码 Agent 按以下两步走：

1. **第一步（修规则与底层契约）**：先把上面列出的 **《超凡世界》10 大规则违背点** 修好（特别是：① 常驻关键词与初始 Countdown 在 `CreateEntity` 时挂载到 `RuntimeEntity`；② `CardVm` 的伤害和破坏统一调 `BattleState` 的管线；③ 先手第 1 回合正常抽牌 + 补上后手 Extra PP；④ 超进化同时触发 `OnEvolve` 和 `OnSuperEvolve`；⑤ 移走 `CombatResolver` 里误放的 `Aura` 并放到目标选择器里）。
2. **第二步（修编译器 6 大方案）**：按照我上一条回复给你的 **6 大系统级方案**（保留 `\n` 分段、同段句号共享能力头、`$trigger` 代词绑定、去掉 `OpponentLeader` 的 `IncludeLeader = true`、补齐 `AstEnglishPrinter` 盲区），一次性把《74号文档》的 32 类编译错误清零。