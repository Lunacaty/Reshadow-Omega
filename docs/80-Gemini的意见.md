我仔细审阅了最新提交（`ac71bc4`，75 个文件）的全量代码，并逐行核对了附录中的《`00-总清单-审计汇总.md`》和《`05-测试集AST语义核对.md`》。

先给出全局诊断结论：
1. **架构进展**：上一轮指出的大部分主干问题（`Lexicon(Schema)` 注入、待机列正序压栈、`IsSilenced` 拦截、超进化溢出单次闸门、护符禁攻、`NotifySummoned` 进场通知、`FuseMaterial` 融合素材区、`CardDef.CrestDef/FaithDef` 字段等）已经落地。
2. **但是，通过交叉比对最新代码与两份自审报告，我抓出了 5 个「假修复（列表里标了已修、但代码实际没跑通或写反了）」**，同时彻底查清了《`05-测试集AST语义核对.md`》中 **D-1 ~ D-7** 以及《`00-总清单`》中所有剩余 **`未修` / `待确认`** 项目的底层根因。

下面分五大部分为你完整呈现：
* **第一部分**：抓出当前代码里的 **5 个「假修复」与架构隐患**（最危险，Agent 以为自己修好了）；
* **第二部分**：《05-测试集AST语义核对》**D-1 ~ D-7 七大语义错误**的逐条根因解剖与代码方案；
* **第三部分**：**纹章（Crest）与信仰（Faith）** 剩余缺口与 `5.4 待确认项` 的拍板定案；
* **第四部分**：《00-总清单》其余 **P1 / P2 未修项** 的逐条解决思路与核心代码；
* **第五部分**：给「笨 Agent」的 **7 步傻瓜式串行施工 SOP**。

---

# 第一部分：🚨 紧急抓捕 —— 当前代码中的 5 个「假修复」

Agent 在《`00-总清单`》里把下面这几项标成了「已修」，但看真实代码会发现它们**根本没生效**：

### ❌ 假修复 1：`P1-10` 纹章吟唱归 0 移除 —— 调了 `DestroyEntity`，但第 1 行就被 `Zone != Board` 拦回去了！
* **现状代码**：
  在 `TurnRunner.StepCrestArea`（`TurnRunner.cs:126`）中，Agent 写了：
  ```csharp
  if (cd == 0) {
      vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnCountdownExpire, Subject = EntityRef.From(e) });
      _state.DestroyEntity(e, byRule: true); // <--- 看这里！
  }
  ```
  然而去翻 `BattleState.DestroyEntity`（`BattleState.cs:550-552`）：
  ```csharp
  public void DestroyEntity(RuntimeEntity e, bool byRule = false) {
      if (e == null) return;
      if (e.Zone != ZoneRef.Board) return; // <--- 纹章在 CrestArea，直接 return 了！
  ```
* **后果**：纹章的 `Zone` 是 `ZoneRef.CrestArea` 而不是 `Board`，所以 `DestroyEntity` **什么都没做就直接返回了**！纹章依然永久卡在纹章区，且它的 `Last Words`（如 `81000032 Octrice`）永远不会触发！就算不 return，`DestroyEntity` 也会把纹章塞进墓场并令 `shadow + 1`（违反《76-c》纹章消失不加墓场的规则）。
* **✅ 正确改法**：
  在 `BattleState` 新增专用方法 `ExpireCrest(RuntimeEntity e)`：
  ```csharp
  public void ExpireCrest(RuntimeEntity e)
  {
      if (e == null || e.Zone != ZoneRef.CrestArea) return;
      Detach(e);
      e.EntrySerial++;
      // 暂存到 Cemetery 之外的 None，但发出 OnDestroy 供其自身的 Last Words 触发
      e.Zone = ZoneRef.None;
      EmitEvent(new VmEvent { Kind = CoreEvent.OnLeaveField, Subject = EntityRef.From(e) });
      EmitEvent(new VmEvent { Kind = CoreEvent.OnDestroy, Subject = EntityRef.From(e) });
  }
  ```
  并在 `CardVm.FlushNextTrigger` 中：若 `ev.Kind == CoreEvent.OnDestroy && ev.Subject != null`，额外检查 `_world.GetLive` 或刚到期的该纹章自身是否带有 `OnDestroy` 能力并压栈执行！

---

### ❌ 假修复 2：`P1-5`（`Shakdoh` 的 `cards_returned_to_hand`）—— 写成 `+= 1` 累加永不清零，第二轮循环抽双倍牌！
* **现状代码（`CardVm.Nodes.cs:473-478`）**：
  ```csharp
  if ((fromHand || fromBoard) && n.ToZone == ZoneRef.Deck) {
      var retKey = Schema.Counter("cards_returned_to_hand");
      _world.WriteCounter(t.PlayerId, retKey, _world.ReadCounter(t.PlayerId, retKey) + 1);
  }
  ```
* **后果**：
  1. `Shakdoh` 的效果是 `Do this 2 times: "Return your hand to deck. Draw X cards. X is the number of cards you returned."`。
  2. 第 1 轮循环退回 5 张牌，计数器从 `0` 变成 `5`，抽 5 张牌；
  3. 第 2 轮循环又退回 5 张牌，因为计数器**没有在本次 `DoMoveZone` 开始前清零**，计数器从 `5` 累加到了 **`10`**！第 2 轮直接抽了 10 张牌！
  4. 而且它只写了 `n.ToZone == ZoneRef.Deck`，如果另一张卡写的是「把场上的卡退回手牌（`ToZone == ZoneRef.Hand`），X 为你退回的卡数」，这里根本不计数！
* **✅ 正确改法**：
  在 `CardVm.DoMoveZone` 的 `foreach (var t in targets)` 循环**结束之后**，直接用本次实际移动的张数 `moved.Count` **覆写（不累加）**该计数器：
  ```csharp
  if (n.ToZone == ZoneRef.Deck || (n.ToZone == ZoneRef.Hand && !IsPlainDraw(n)))
  {
      var retKey = Schema.Counter("cards_returned_to_hand");
      _world.WriteCounter(scope.Controller, retKey, moved.Count);
  }
  ```

---

### ❌ 假修复 3：`P2-13` & `U-5`（`Twin-Faced Trickster` 的代词 `it`）—— `DefaultPronounSlot` 优先级依然压死 `SlotSelf` 和 `SlotCounter`！
* **现状代码（`TargetParser.cs:236-263`）**：
  ```csharp
  if (BoundSlots.Contains(TargetSpec.SlotSelected)) pronSlot = TargetSpec.SlotSelected;
  else if (BoundSlots.Contains(TargetSpec.SlotCreated)) pronSlot = TargetSpec.SlotCreated;
  else if (DefaultPronounSlot != null) pronSlot = DefaultPronounSlot; // <--- 还是拦在前面！
  else if (BoundSlots.Contains(TargetSpec.SlotCreated)) ... // 重复死代码
  else if (BoundSlots.Contains(TargetSpec.SlotCounter)) pronSlot = TargetSpec.SlotCounter;
  else if (BoundSlots.Contains(TargetSpec.SlotSelf)) pronSlot = TargetSpec.SlotSelf;
  ```
* **后果**：
  在 `81000039 Twin-Faced Trickster`（`"Whenever you Engage a Clue amulet, swap this follower's attack and defense and give it +1/+0."`）中：
  因为它是 `Whenever` 触发器，`DefaultPronounSlot` 为 `"$trigger"`（指向那个 Clue 护符）。前半句 `swap this follower's attack and defense` 登记了 `BoundSlots.Add(SlotSelf)`，但到了后半句 `give it +1/+0` 时，因为 `DefaultPronounSlot != null` 排在 `SlotSelf` 前面，**`it` 依然指向了 `$trigger`（给没有攻防的 Clue 护符加 +1/+0，本随从毫无变化）**！
  同理，`Reduce your faith's value by 10 to give it "..."` 若在触发器下也会被 `DefaultPronounSlot` 截胡！
* **✅ 正确改法**：
  把 `SlotCounter` 和 `SlotSelf` **提到 `DefaultPronounSlot` 前面**！
  ```csharp
  if (BoundSlots.Contains(TargetSpec.SlotSelected)) pronSlot = TargetSpec.SlotSelected;
  else if (BoundSlots.Contains(TargetSpec.SlotCreated)) pronSlot = TargetSpec.SlotCreated;
  else if (BoundSlots.Contains(TargetSpec.SlotCounter)) pronSlot = TargetSpec.SlotCounter;
  else if (BoundSlots.Contains(TargetSpec.SlotSelf)) pronSlot = TargetSpec.SlotSelf;
  else if (DefaultPronounSlot != null) pronSlot = DefaultPronounSlot;
  ```
  并且检查 `EnglishCompiler.cs:555`：只在新能力头（`hb.EventExplicit || hb.Costs.Count > 0`）出现时调用 `_target.ResetSlots()`，不要在同能力内的第二个子句清空槽位！

---

### ❌ 假修复 4：`BattleState.SetupFaith` 完全没读 `card.Def.FaithDef`！
* **现状代码（`BattleState.cs:62-77`）**：
  虽然 Agent 在 `CardDef` 上加了 `FaithDef` 属性，但在 `BattleState.SetupFaith()` 里，它写的依然是：
  ```csharp
  if (!DefinesFaith(card.Def)) continue;
  ...
  _cardPool[fid] = new CardDef { CardId = fid, Name = card.Def.Name, Kind = CardKind.Faith, BaseCost = 0 }; // <--- Abilities 是空的！
  ```
* **后果**：开局生成的 `Faith` 实体依然是个没有 `Abilities` 的空壳！
* **✅ 正确改法**：
  在 `SetupFaith()` 中，若 `card.Def.FaithDef != null`，直接将 `card.Def.FaithDef`（附带 `CardId = fid`）注册进 `_cardPool[fid]` 并调用 `CreateEntity(fid, ZoneRef.CrestArea, pid)`！

---

### ❌ 假修复 5：交战（`Clash`）的两端（`$opposing` 绑定 + 防守方触发）全断！
* **现状代码**：
  看测试卡 `81000005 Duelist of the Reach`：`"Clash: Deal 1 damage to the opposing follower."`
  1. 在 `CombatResolver.ExecuteCombat`（第 116 行）：发出了 `VmEvent { Kind = CoreEvent.OnClash, Subject = attacker, Object = defender }`。
  2. 在 `CardVm.FlushNextTrigger`（第 379 行）：构造 `VmScope` 时**根本没有把 `ev.Object`（或防守方视角下的 `ev.Subject`）绑定到 `TargetSpec.SlotOpposing`（`$opposing`）**！且 `VmEval.ResolveRef` 里也没有 `$opposing` 的回退分支！结果 `the opposing follower` 永远解析为空列表 `[]`，**全场所有 `Clash` 伤害恒为 0**！
  3. 更严重的是：在 `CardVm.MatchesTrigger`（第 480 行）中，`if (trig.SubjectFilter == null) { if (ev.Subject != null && ev.Subject.Value.EntityId != owner.EntityId) return false; }` —— 因为 `OnClash` 的 `Subject` 只写了 `attacker`，**被攻击方（`defender`）自己的 `Clash:` 能力被第 480 行直接拒之门外，永远不会触发**！
* **✅ 正确改法**：
  1. 在 `CombatResolver.ExecuteCombat` 中：
     * 第 2 步（第 110 行攻击方触发）：除了发 `OnAttack`，若 `isFollowerTarget` 为真，同时为**攻击方**发一条 `OnClash { Subject = EntityRef.From(attacker), Object = EntityRef.From(defender) }`，并 `vm?.StepUntilBlocked(); _state.ProcessStateBasedActions();`。
     * 第 3 步（第 114 行被攻击方触发）：若此时 `attacker.Zone == ZoneRef.Board && defender.Zone == ZoneRef.Board`，为**被攻击方**发一条 `OnClash { Subject = EntityRef.From(defender), Object = EntityRef.From(attacker) }`，并 `vm?.StepUntilBlocked(); _state.ProcessStateBasedActions();`！
  2. 在 `CardVm.FlushNextTrigger`（第 386 行构造 `scope` 后）：
     加入一行：`if (ev.Object != null) scope.BindRefs(TargetSpec.SlotOpposing, new[] { ev.Object.Value });`！
  这样无论是攻击方还是防守方的 `Clash`，`ev.Subject` 都是它自己，`ev.Object`（即 `$opposing`）都是对面的随从，100% 严丝合缝！

---
---

# 第二部分：《05-测试集AST语义核对》7 大问题（D-1 ~ D-7）深度解剖与根治方案

下面对 Agent 在《`05-测试集AST语义核对.md`》中查出的 7 张问题卡逐一给出精确诊断与修改代码：

---

## 🛠️ D-1：`Amataz, Origin Blader`（`81000003`）—— `+X/+X` 的真相
* **Agent 的疑惑**：Agent 看到 `AstEnglishPrinter` 打印出 `modifystats Add count(...) / count(...) to slot:$self`，以为 `+X/+X` 被编成了除法 `X / X = 1`。
* **真相诊断**：
  看 `ActionParser.TryParseSingleGrant`（第 525 行）：`txt.IndexOf('/')` 把 `"+X/+X"` 拆成了 `Attack = ParseStatValue("+X")` 和 `Life = ParseStatValue("+X")`。**AST 里存的本来就是正确的「攻击力 +X、生命值 +X」，根本不是除法！**
  之所以打印出来像除法，是因为 `AstEnglishPrinter.PrintNode`（第 100 行）写的是 `PrintNum(m.Attack) + "/" + PrintNum(m.Life)`，当 `Attack` 和 `Life` 都是长表达式 `count(...)` 时，中间那个代表「攻/防分隔符」的斜杠 `/` 看起来像除号！
* **修改方案**：
  无需改 `ActionParser`，只需在 `AstEnglishPrinter.PrintNode`（第 100 行）把格式写清楚，避免审计误判（同时不影响任何已有断言测试，只要保持 `"/"` 存在或仅对复合式加括号）：
  * 保持现有代码即可，告诉 Agent：**这不是除法，`/` 是 `ModifyStatsNode` 打印攻击与生命的分隔符，真除法的打印格式是 `(A / B)` 带括号和空格！**

---

## 🛠️ D-2：`Sinciro, Heir to Usurpation`（`81000021`）—— 两个真 Bug 根治
* **卡面**：`Fanfare: Deal X damage to all enemies. X is the number of differently named cards Fused to this card.`
* **病灶 1（`X` 被编成了场上不同名卡数，而非本卡的 `fuse_kinds`）**：
  在 `EnglishCompiler.BuildVariableExpr`（第 1502 行）中，匹配 `"the", "number", "of"` 后直接调了 `_target.TryParse(c)`。`TargetParser` 吃完 `"differently named cards"` 就停下了，把后面的 `"Fused to this card"` 丢在流里不管，于是返回了默认的 `self:board distinct`！
* **病灶 2（`all enemies` 产生两条 `DealDamageNode`，且 `Deal N damage split between all enemies` 无法分伤给主战者）**：
  * 目前 `TargetParser` 解析 `"all enemies"` 产出 `TargetSpec { Owner = Opponent, Zone = Board, IncludeLeader = true }`。
  * 然后 `ActionParser.ParseDeal`（第 413 行）看到 `target.IncludeLeader`，又手工追加了第 2 条打 `OpponentLeader` 的 `DealDamageNode`！
  * 这不仅导致 AST 出现两条伤害指令（且第一条还残留着 `+leader` 标记），更严重的是：**当遇到 `"Deal 7 damage split between all enemies"` 时，它会先分 7 点伤害给敌方随从，再额外打敌方主战者 7 点满额伤害（共打 14 点）**！而且 `"Restore 2 defense to all allies"` 因为不在 `ParseDeal` 里，主战者根本回不上血！
* **✅ 根治代码方案**：
  1. **修复病灶 1（`EnglishCompiler.cs` 第 1505 行 `if (c.MatchPhrase("the", "number", "of"))` 开头）**：
     ```csharp
     if (joined.Contains("fused"))
     {
         while (!c.IsAtEnd) c.Advance();
         string ctrName = joined.Contains("differently named") ? "fuse_kinds" : "fuse_count";
         return NumExpr.Ctr(_lex.Counter(ctrName), TargetSpec.Self);
     }
     ```
  2. **修复病灶 2（把 `IncludeLeader` 放到 `VmEval.ResolveRef` 统一生效，删掉 `ParseDeal` 的双节点复制）**：
     * 在 `ActionParser.ParseDeal`（第 413～420 行）：**删掉** `if (target.IncludeLeader && target.Zone != Core.ZoneRef.Leader) dmgNodes.Add(...)` 这段重复追加代码！
     * 在 `TargetParser.cs`（第 489、495 行 `"enemies"` / `"allies"` 分支）：不要往 `wheres` 里塞 `HasKindExpr(Follower)`（因为场上只有随从和护符，我们在 `VmEval.ResolveRef` 展开 `IncludeLeader` 时只取场上随从 + 主战者）。
     * 在 `VmEval.ResolveRef`（`VmEval.cs` 第 346 行 `Where` 过滤之后、排序之前）加入：
       ```csharp
       // IncludeLeader：当目标为「all enemies / all allies」时，
       // 场上只取随从（排除护符），并把对应主战者并入候选池末尾。
       if (t.SourceKind == TargetSourceKind.Zone && t.IncludeLeader && t.Zone == ZoneRef.Board)
       {
           pool = pool.Where(r => RefDef(r)?.Kind == CardKind.Follower).ToList();
           foreach (var ld in _world.EnumerateZone(ZoneRef.Leader, scope.ResolvePlayer(t.Owner)))
               pool.Add(EntityRef.From(ld));
       }
       ```
     这样 `Deal X damage to all enemies`、`Deal 7 damage split between all enemies`、`Restore 2 defense to all allies` 全部只有 **1 个干净的 AST 节点**，且运行时 100% 精确命中「敌方/我方全体随从 + 主战者」！

---

## 🛠️ D-3：`Shakdoh, Nightblossom`（`81000035`）—— 引号内变量声明未绑定
* **病灶**：
  `ActionParser.ParseDo`（`ActionParser.cs:1141`）在清洗 `"Return your hand to deck. Draw X cards. X is the number of cards you returned. ..."` 引号内的句子时，写了：
  ```csharp
  void Flush() {
      if (sentBuf.Count > 0 && !IsVariableDecl(sentBuf)) kept.AddRange(sentBuf);
      sentBuf.Clear();
  }
  ```
  它把 `X is the number of cards you returned` 从 `kept` 里剔除了，却**忘了调用 `EnglishCompiler.TryBindVariableDeclaration(sentBuf)`**！导致 `X` 没有绑定到 `cards_returned_to_hand`，`Draw X cards` 编译成了读空槽 `ctr:X`！
* **✅ 根治代码方案**：
  1. 在 `ActionParser.cs` 新增属性：
     `public Action<IReadOnlyList<Token>> VariableBinder { get; set; }`
  2. 在 `EnglishCompiler` 构造函数（第 30 行）注入：
     `_actions.VariableBinder = TryBindVariableDeclaration;`
  3. 在 `ActionParser.ParseDo` 的 `Flush()`（第 1141 行）中改为：
     ```csharp
     void Flush()
     {
         if (sentBuf.Count > 0)
         {
             if (IsVariableDecl(sentBuf)) VariableBinder?.Invoke(sentBuf);
             else kept.AddRange(sentBuf);
         }
         sentBuf.Clear();
     }
     ```
     并在第 1168 行 `var inner = new ActionParser(...)` 后加上：`inner.VariableBinder = VariableBinder;`！

---

## 🛠️ D-4：`Obsessed Test Subject`（`81000025`）—— 本局累计入场 `EnteredThisMatch` 与 `CardId` 冲突
* **卡面**：`When this follower enters the field, if at least 5 other allied copies of Obsessed Test Subject have entered the field this match, destroy all enemy followers.`
* **病灶**：
  1. `TargetParser.TryParse` 没有识别 `"have entered the field this match"`（或 `"entered the field this match"`），因此 `TargetSpec.History` 保持了默认的 `HistoryScope.None`（只数当前活在场上的，没数本局累计进场过的）！
  2. 在 `VmEval.ResolveRef`（`VmEval.cs:313`）中，`switch (t.SourceKind)` 先走了 `case TargetSourceKind.CardId:`（只查当前区域 `_world.FindByCardId`），完全忽略了 `t.History != HistoryScope.None`！
  3. 在 `AstEnglishPrinter.PrintTarget`（第 163 行）中，`case TargetSourceKind.CardId:` 漏打了 `t.Owner`。
* **✅ 根治代码方案**：
  1. 在 `TargetParser.cs`（第 112 行局部变量区）新增 `var history = HistoryScope.None;`，并在第 556 行及第 570 行后置循环中识别历史短语：
     ```csharp
     if (cur.MatchPhrase("have", "entered", "the", "field", "this", "match")
         || cur.MatchPhrase("entered", "the", "field", "this", "match"))
     { history = HistoryScope.EnteredThisMatch; matched = true; continue; }
     if (cur.MatchPhrase("destroyed", "this", "match"))
     { history = HistoryScope.DestroyedThisMatch; zone = ZoneRef.Cemetery; matched = true; continue; }
     if (cur.MatchPhrase("destroyed", "this", "turn"))
     { history = HistoryScope.DestroyedThisTurn; zone = ZoneRef.Cemetery; matched = true; continue; }
     ```
     并在第 740 行 `return new TargetSpec` 中补上 **`History = history,`**！
  2. 在 `VmEval.ResolveRef`（`VmEval.cs:313-325`）中，当 `t.History != HistoryScope.None` 时优先查历史池，再按 `CardId` 过滤：
     ```csharp
     case TargetSourceKind.CardId when t.History == HistoryScope.None:
         pool = _world.FindByCardId(t.Zone, scope.ResolvePlayer(t.Owner), t.CardId)
                      .Select(EntityRef.From).ToList();
         break;

     default:
         if (t.History != HistoryScope.None)
         {
             pool = _world.EnumerateHistory(t.History, scope.ResolvePlayer(t.Owner))
                          .Where(sn => t.CardId <= 0 || sn.CardId == t.CardId)
                          .Select(sn => new EntityRef(sn.EntityId, sn.EntrySerial, sn))
                          .ToList();
         }
         else ...
     ```
  3. 在 `AstEnglishPrinter.PrintTarget`（第 165 行 `case TargetSourceKind.CardId:`）改为：
     `sb.Append(t.Owner.ToString().ToLowerInvariant() + ":card:" + ...);`

---

## 🛠️ D-5：`Sandalphon, Primarch Successor`（`81000024`）—— 跨段 `Activates in deck` 保持
* **真相诊断**：
  在《`05-测试集AST语义核对.md`》中，Agent 之所以没看到 `zone=Deck`，是因为它自己的转储脚本只打了 `[a.Trigger.Event]` 而没调 `AstEnglishPrinter.PrintAbility(a)`！
  **但是**，如果某张卡的 `"Activates in deck."` 与后面的 `"At the start of your turn..."` 之间隔了换行符 `\n`，`SplitSegments` 会把它们切成两个 `segment`，而 `segmentZone` 目前是 `CompileSegment` 的局部变量，跨 `\n` 就会丢失！
* **✅ 加固方案**：
  在 `EnglishCompiler.CompileCore` 中，把 `var activeZone = ActiveZoneScope.Board;` 提到外层循环（跨段落保持，遇到 `<ev>` / `<sev>` 时重置回 `Board`），传入 `CompileSegment(segment, zone, ref activeZone)`。这样无论 `Activates in deck.` 后面是句号 `.` 还是换行 `\n`，`ActiveZone = Deck` 都绝不丢失！

---

## 🛠️ D-6：`Mjerrabaine, Great Manifest`（`81000031`）—— `"When you gain this crest"` 触发时机与 40 张牌组
* **卡面**：`"When you gain this crest, replace your deck with a deck of 40 cards."`
* **病灶**：
  1. `PrefixParser.TryConsumeWhenClause` 的 `isYou` 分支（`PrefixParser.cs:325`）没有 `"gain"` 分支，落进了第 357 行的 `needSkipToComma` 兜底，把触发器错编成了 `CoreEvent.OnPlay`！
  2. `BattleState.GainCrest` 在创建纹章放进 `CrestArea` 后，没有发出任何事件！
  3. `DeckDefTable.CreateDefault()` 只注册了 `"Apocalypse Deck"`，没注册 `"deck of 40 cards"`，运行时 `DoReplaceDeck` 会抛异常。
* **✅ 根治代码方案**：
  1. 在 `PrefixParser.TryConsumeWhenClause`（第 335 行 `isYou` 分支内）加入：
     ```csharp
     else if (cur.MatchPhrase("gain", "this", "crest"))
     {
         b.Event = CoreEvent.OnEnterField;
         b.EventExplicit = true;
         b.SubjectFilter = TargetSpec.Self;
     }
     ```
  2. 在 `BattleState.GainCrest`（`BattleState.cs:268` 返回 `e` 之前）加入：
     ```csharp
     EmitEvent(new VmEvent { Kind = CoreEvent.OnEnterField, Subject = EntityRef.From(e) });
     ```
  3. 在 `DeckDefTable.CreateDefault()`（`DeckDefTable.cs:83`）注册 `"deck of 40 cards"`（生成 40 张不重复卡号 `90004110 .. 90004149`）。

---

## 🛠️ D-7：`Octrice, Hollowness Manifest`（`81000032`）—— 纹章倒计时指鹿为马 + 实体级 `Target` 丢失 + `play or Fuse` 双触发
* **卡面**：
  ```
  Countdown (8)
  Whenever you play or Fuse a Loot card, advance this crest's count by 1.
  Last Words: Add a Remnant of Hollowness to your hand.
  ```
* **病灶解剖（3 个真 Bug）**：
  1. **方向说明**：在影之诗中，吟唱 `Countdown (8)` 是从 8 倒数到 0。**`advance count by 1`（推进 1 回合）就是令剩余倒计时 `-1`（加速归零），`delay count by 1`（延后 1 回合）就是令剩余倒计时 `+1`！** 所以 `ActionParser` 传的 `sign = -1` 方向是**完全正确的**，Agent 在报告里以为 advance 是 `+1` 属于误读规则。
  2. **真 Bug 1（指鹿为马）**：在 `ActionParser.ParseAdvanceOrDelay`（第 1368 行）中，Agent 写了：
     `var counterName = sawCrest ? "crest" : "countdown";`
     这把推进纹章的吟唱倒计时（`countdown`）错改成了修改 `"crest"` 计数器！而纹章头上的 `Countdown (8)` 初始化的是 `"countdown"` 计数器！**无论是护符还是纹章，它们的 `count` 永远是 `"countdown"` 计数器**！
  3. **真 Bug 2（实体 `Target` 被置 `null`）**：在 `ActionParser.ParseAdvanceOrDelay`（第 1375 行）中，Agent 写了：
     `Target = target != TargetSpec.Self ? target : null,`
     因为 `target` 是 `TargetSpec.Self`，三元表达式居然把 `Target` 变成了 **`null`（修改玩家级计数器，而不是当前护符/纹章实体自己的计数器）**！这导致全卡池所有 `"Advance this amulet's count by 1"` 和 `"advance this crest's count by 1"` 都去改了玩家身上的数字，护符/纹章自己的 `countdown` 纹丝不动！
  4. **真 Bug 3（`Whenever you play or Fuse a Loot card` 在融合时不触发）**：
     `PrefixParser.cs:328` 把 `"play", "or", "fuse"` 只设成了 `b.Event = CoreEvent.OnPlay`。当玩家发动 `Fuse` 时发的是 `OnFuse`，不会触发这条能力！
* **✅ 根治代码方案**：
  1. 修改 `ActionParser.ParseAdvanceOrDelay`（`ActionParser.cs:1344-1384`）：
     * 固定 `var counterName = "countdown";`（删掉 `sawCrest ? "crest" : "countdown"`，并把 `BattleState.GainCrest` 第 267 行的默认计数器若无 `countdown` 时不影响 `countdown`）；
     * 将第 1375 行改为：**`Target = target ?? TargetSpec.Self,`**（绝不能在 `target == TargetSpec.Self` 时置 `null`！）。
  2. 在 `CardVm.DoModifyCounter`（`CardVm.Nodes.cs:270` 修改实体计数器后）加入吟唱归零即刻检查：
     ```csharp
     if (n.Counter.Name == "countdown" && nextE <= 0)
     {
         _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnCountdownExpire, Subject = EntityRef.From(e) });
         if (e.Zone == ZoneRef.Board) _world.DestroyEntity(e);
         else if (e.Zone == ZoneRef.CrestArea && _world is Battle.BattleState bsCrest) bsCrest.ExpireCrest(e);
     }
     ```
  3. 支持 `play or Fuse` 双事件触发：
     在 `TriggerSpec`（`CardDef.cs:17`）新增一个可选字段：
     `public Core.CoreEvent? SecondaryEvent { get; init; }`
     * 在 `PrefixParser.TryConsumeWhenClause`（第 328 行 `cur.MatchPhrase("play", "or", "fuse")`）中，同时设置：`b.Event = CoreEvent.OnPlay; b.SecondaryEvent = CoreEvent.OnFuse; b.EventExplicit = true;`；
     * 在 `CardVm.FlushNextTrigger`（第 369 行）中，将 `if (ab.Trigger.Event != ev.Kind) continue;` 改为：
       `if (ab.Trigger.Event != ev.Kind && ab.Trigger.SecondaryEvent != ev.Kind) continue;`；
     * 在 `TurnRunner.FuseCards` 中，发出 `OnFuse` 事件时，除了对 `baseCard` 发一次，对每个具有特定 `Trait`（如 `Loot`）的材料 `m` 或在 `SubjectMatches` 中允许检查刚融合进 `baseCard` 的 `FuseMaterial` 材料是否匹配 `SubjectFilter`！

---
---

# 第三部分：纹章（Crest）与信仰（Faith）系统剩余缺口定案（回应 `00-总清单` 第五部分）

针对《`00-总清单`》5.4 ~ 5.6 节提出的所有待确认项与编译缺口，这里给出最终定案：

### 3.1 `00-总清单` 5.4 待确认项拍板
1. **编译入口签名**：保持现有的 `Compile(string text, IReadOnlyList<(string typeEng, int cost, string textEng)> altModes = null, string cardName = null)` 即可（默认参数兼容所有老调用方，无需破坏性变更）。
2. **`SetupFaith` 的定义来源**：采用 **方案 B**（即直接挂在 `CardDef.FaithDef` 上）。当 `BattleState.SetupFaith()` 扫描牌组时：
   * 若 `card.Def.FaithDef != null`：直接基于 `card.Def.FaithDef` 创建 `CardKind.Faith` 实体（保留其全部 `Abilities` 与初始计数器）；
   * 若 `card.Def.FaithDef == null` 且 `DefinesFaith(card.Def)` 为真（兼容未传 `altModes` 的纯文本单测）：退回创建默认 `Faith` 实体。
3. **「只能被主人获取」的校验**：当主卡有 `alt_modes[type=crest]` 时，`SpawnCardNode.CrestDef` 必然非空，`GainCrest` 直接用 `CrestDef`；只有在脱离 `alt_modes` 的单句测试（如 `Fanfare: Gain Crest: Alpha.`）中，`CrestDef` 为空时才退回按名字合成空壳，兼顾真实对局与单句测试。

### 3.2 补齐 `00-总清单` 5.5 & 5.6 的 5 个编译缺口
1. **缺口 1（5.6：`Gain Crest: Aria, Lady of the Woods.` 逗号截断）**：
   在 `ActionParser.ParseGain`（`ActionParser.cs:1185`）中，读取 `Crest:` 后的名字时，把 `&& cur.Current.Kind != TokKind.Comma` 改为：只有当逗号后面紧跟动作连词/动词（`cur.Peek(1).IsAnyWord("and", "then", "return", "draw", "deal", "destroy", "give", "summon", "banish", "restore")`）时才在逗号处停下，否则把逗号和后面的词一起拼进 `crestName`！
2. **缺口 2（5.5：`This faith's value starts at 0.`）**：
   * 在 `EnglishCompiler.IsVariableDeclaration`（第 1300 行）和 `ActionParser.IsVariableDecl`（第 621 行）中：增加对 `sent.Count >= 5 && sent[0].IsWord("this") && sent[1].IsWord("faith's") && sent[2].IsWord("value") && sent[3].IsWord("starts")` 的识别，返回 `true`。
   * 在 `EnglishCompiler.TryBindVariableDeclaration`（第 1380 行）中：若匹配 `"this faith's value starts at N"`，写入 `_initialCounters["faith"] = sent[numIdx].Value;`。
3. **缺口 3（5.5：`Whenever you select Modes, increase this faith's value by 1.`）**：
   * 在 `CoreEvent`（`Physics.cs`）新增 `OnSelectMode`；在 `CardVm.DoBranch` 执行模式或 `SubmitChoice(SelectMode)` 恢复时，发出 `_world.EmitEvent(new VmEvent { Kind = CoreEvent.OnSelectMode, PlayerId = frame.Scope.Controller });`。
   * 在 `PrefixParser.TryConsumeWhenClause`（第 325 行 `isYou` 分支）中，增加：
     `else if (cur.MatchPhrase("select", "modes") || cur.MatchPhrase("select", "mode")) { b.Event = CoreEvent.OnSelectMode; b.EventExplicit = true; }`
   * 在 `ActionParser.ParseCostChange`（`ActionParser.cs:1224`）中，将 `if (cur.Current.IsWord("your") && cur.Peek().IsAnyWord("faith's", "crest's"))` 改为：
     `if (cur.Current.IsAnyWord("your", "this") && cur.Peek().IsAnyWord("faith's", "crest's"))`！
4. **缺口 4（5.5：`If your faith's value is at least 5`）**：
   * 在 `ConditionCompiler.ParseAtom`（`ConditionCompiler.cs:190`）中增加：
     ```csharp
     if ((c.MatchPhrase("your", "faith's", "value") || c.MatchPhrase("this", "faith's", "value"))
         && c.MatchWord("is"))
     {
         var op = CompareOp.Eq;
         if (c.MatchPhrase("at", "least")) op = CompareOp.Ge;
         else if (c.MatchPhrase("at", "most")) op = CompareOp.Le;
         int n = ReadNumber(c);
         if (c.MatchWord("or")) { if (c.MatchWord("more")) op = CompareOp.Ge; else if (c.MatchWord("less")) op = CompareOp.Le; }
         return new CompareExpr { Left = NumExpr.Ctr(lex.Counter("faith")), Op = op, Right = NumExpr.Const(n) };
     }
     ```
5. **缺口 5（5.5：`Sham-Nacha` 的 `Reduce your faith's value by 10 to give it "Increase the number of Modes you can select by 1."`）**：
   * 在 `ActionParser.ParseGive`（`ActionParser.cs:439`）中，不仅识别 `your faith "..."`，还要识别 **`cur.Current.IsWord("it") && _target.BoundSlots.Contains(TargetSpec.SlotCounter) && cur.Peek().Kind == TokKind.Quoted`**：
     命中时消费 `it` 与引号块，生成 `GrantCounterAbilityNode { Counter = _lex.Counter("faith"), Owner = ZoneScope.Self, Granted = _compileQuotedAbility(q0.Inner) }`！
   * 在 `CardVm.DoGrantCounter`（`CardVm.Nodes.cs:718`）中：当挂载的 `n.Granted.Trigger?.Event == CoreEvent.PassiveAura` 且 `n.Granted.Body.Count > 0` 时（如 `"Increase the number of Modes you can select by 1."` 编译出的 `ModifyCounterNode(mode_count, Add, 1)`），**立即调 `PushBody(n.Granted.Body, scope.Derive())` 让该常驻修正生效**！

---
---

# 第四部分：《`00-总清单`》其余未修项（P1 / P2）逐条解决思路

这里将《`00-总清单`》里所有还标着 `未修` 的项目一次性给出解决思路与代码落点：

### 1. `P1-6`：`InsteadWeaver` 跨时机 + 复数卡名（`Super-Evolve: Summon 2 Ghosts instead.`）
* **原因**：词典里只有单数 `"Ghost"`，当卡面写 `"Summon 2 Ghosts instead."` 时，`"Ghosts"` 没命中 `CardName`，掉进 `ParseSpawnCore` 分支 3 被编成了 `MoveZoneNode`，且没带 `instead_marker`！
* **解决思路**：
  1. 在 `Lexicon.MatchLongestCardName`（`Tokenizer.cs:75`）中：当精确前缀匹配完 `name` 后，如果原文紧接着的是复数词尾 `"s"`（或 `"es"`）且再往后是词边界（非字母），也视为命中该 `CardName`（消费长度 `name.Length + 1`）！这样 `"2 Ghosts"` 直接识别为 `Number(2)` + `CardName("Ghost")`！
  2. 在 `ActionParser.ParseSpawnCore` 中，消费完目的地后，若句尾紧跟 `cur.MatchWord("instead")`，追加 `new MacroNode { Macro = _lex.Macro("instead_marker") }`。

### 2. `P1-7`：土之印 / Clue 从手牌打出或直接召唤进场时未自动合并
* **原因**：目前合并逻辑只写在 `WriteCounter("earth_sigil")` / `WriteCounter("clues")` 里，而 `SpawnCard(MagicSedimentCardId, ZoneRef.Board, pid)` 或 `PlayCard` 打出土之印/Clue 护符走的是 `CreateEntity -> PlaceInZone`。
* **解决思路**：
  在 `BattleState.PlaceInZone`（`BattleState.cs:465` `if (zone == ZoneRef.Board)` 处）：
  * 若新进场的 `e` 是土之印护符（`e.Def?.CardId == MagicSedimentCardId` 或带有 `earth_sigil` 初始层数），且场上已有另一个土之印护符 `oldSigil != e`：将 `oldSigil` 的层数加到 `e` 上（默认每张至少 1 层），并调用 `RemoveQuietly(oldSigil)`！
  * 若新进场的 `e` 带有 `Clue` 兵种，且场上已有另一个 `Clue` 护符 `oldClue != e`：将 `oldClue` 的层数加到 `e` 上，并对 `oldClue` 调用 `BanishEntity(oldClue)`（触发旧 Clue 的 `OnBanish`）！

### 3. `P1-11`：对手回合开始时纹章/战场响应（第 4/5 步）
* **原因**：`TurnRunner.StartTurn` 的 `StepCrestArea` 只推进了吟唱，而「在你的回合开始时 / 在对手的回合开始时」的能力其实都是监听 `CoreEvent.TurnStart`（靠 `TriggerSpec.DuringTurn = Self / Opponent / Any` 区分）！
* **解决思路**：
  在 `CardVm.FlushNextTrigger` 中，`TurnStart` 事件本来就会同时扫描 `curP`（当前回合玩家）和 `othP`（对手）的 `CrestArea` 和 `Board`，并在 `MatchesTrigger`（第 469 行）按 `trig.DuringTurn` 严格匹配：
  * 当前回合玩家的 `DuringTurn == Self` 能力触发；
  * 对手的 `DuringTurn == Opponent`（`"At the start of your opponent's turn"`）能力也自然触发！
  只需检查 `PrefixParser.TryConsumeTurnBoundary`（`PrefixParser.cs:238`）：确认 `"At the start of your opponent's turn"` 已设置 `b.DuringTurn = TurnOwnerScope.Opponent`（第 247 行已有），即可正常触发！

### 4. `P2-14`：`ParseSwap` 只认本卡（`Swap an enemy follower's attack and defense`）
* **解决思路**：
  修改 `ActionParser.ParseSwap`（`ActionParser.cs:1425`）：
  ```csharp
  private List<EffectNode> ParseSwap(TokenCursor cur)
  {
      cur.ExpectWord("swap");
      TargetSpec target = TargetSpec.Self;
      if (cur.MatchPhrase("the", "attack", "and", "defense", "of"))
          target = _target.TryParse(cur) ?? TargetSpec.Self;
      else if (cur.MatchPhrase("this", "follower's") || cur.MatchPhrase("this", "card's"))
      {
          cur.TryMatchAnyWord("attack"); cur.TryMatchAnyWord("and"); cur.TryMatchAnyWord("defense");
          target = TargetSpec.Self;
      }
      else
      {
          target = _target.TryParse(cur) ?? TargetSpec.Self;
          while (cur.Current.IsAnyWord("'s", "s", "attack", "and", "defense")) cur.Advance();
      }
      return new List<EffectNode> { new ModifyStatsNode { Target = target, Op = StatModOp.Swap } };
  }
  ```

### 5. `P2-16`：前置 `"until the end of your opponent's turn, give it ..."` 时限被丢弃
* **原因**：在 `81000073 Binding Verse`（`"Select an enemy follower on the field, set its defense to 1, and, until the end of your opponent's turn, give it \"Can't attack.\""`）中，`ActionParser.ParseSequence`（第 69 行）遇到 `"until"` 时调用了 `ConsumeDuration(cur);`，但**没有保存返回值**！
* **解决思路**：
  在 `ActionParser.ParseSequence`（`ActionParser.cs:51`）维护一个局部变量 `var pendingDuration = DurationKind.Permanent;`：
  * 在第 70 行：`if (cur.Current.IsWord("until")) { pendingDuration = ConsumeDuration(cur); ... continue; }`
  * 在第 81 行 `var node = ParseOne(cur);` 拿到节点后：若 `pendingDuration != DurationKind.Permanent`，对 `node` 里的每个元素调 `WithDuration(nd, pendingDuration)`，随后将 `pendingDuration` 重置为 `DurationKind.Permanent`！

### 6. `P2-17`：`"Give <Target> N random abilities from the following"` 的 `GrantTarget` 绑定
* **解决思路**：
  在 `EnglishCompiler.CompileSegment` 中，当 `ExtractModePick` 识别到以 `"give"` 引导的模式句时，用 `_target.TryParse` 取出 `give` 后面的目标存入 `modeGrantTarget`，并在 `FlushModeBlock` 构造 `BranchModeNode` 时赋给 `GrantTarget = modeGrantTarget`！

---
---

# 第五部分：给「笨 Agent」的 7 步防呆串行施工 SOP

> **给用户的提示**：请将下面这段 SOP 直接复制给你的编码 Agent。每一步都限定了具体文件、行号、改法和硬性验收标准，严禁它跳步或自行发挥。

---

## 📋 给编码 Agent 的刚性执行指令（7-Step Serial SOP）

你必须严格按以下 **Step 1 $\rightarrow$ Step 7** 串行执行。**每完成一个 Step，必须立即运行编译与测试，确认零报错且测试全绿后提交一个独立 Git Commit，再进入下一步！**

---

### 🔧 Step 1：修复 3 个「假修复」（代词 `it` 优先级、`Clash` 的 `$opposing` 绑定、`until` 前置时限）
1. **修改 `src/KernelV3/Lang/TargetParser.cs`（第 236～265 行）**：
   * 将 `BoundSlots.Contains(TargetSpec.SlotCounter)` 和 `BoundSlots.Contains(TargetSpec.SlotSelf)` **移到 `else if (DefaultPronounSlot != null)` 之前**（并删掉重复的 `SlotCreated` 分支）：
     ```csharp
     if (BoundSlots.Contains(TargetSpec.SlotSelected)) pronSlot = TargetSpec.SlotSelected;
     else if (BoundSlots.Contains(TargetSpec.SlotCreated)) pronSlot = TargetSpec.SlotCreated;
     else if (BoundSlots.Contains(TargetSpec.SlotCounter)) pronSlot = TargetSpec.SlotCounter;
     else if (BoundSlots.Contains(TargetSpec.SlotSelf)) pronSlot = TargetSpec.SlotSelf;
     else if (DefaultPronounSlot != null) pronSlot = DefaultPronounSlot;
     ```
2. **修改 `src/KernelV3/Battle/CombatResolver.cs`（第 109～124 行）与 `src/KernelV3/Vm/CardVm.cs`（第 386 行）**：
   * 在 `CombatResolver.ExecuteCombat` 中：
     * 第 2 步：若 `isFollowerTarget` 为真，额外入队一条攻击方的交战事件：`vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnClash, Subject = EntityRef.From(attacker), Object = EntityRef.From(defender) });`，然后调用 `vm?.StepUntilBlocked(); _state.ProcessStateBasedActions();`。
     * 第 3 步：若此时 `attacker.Zone == ZoneRef.Board && defender.Zone == ZoneRef.Board && isFollowerTarget`，入队被攻击方的交战事件：`vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnClash, Subject = EntityRef.From(defender), Object = EntityRef.From(attacker) });`，然后调用 `vm?.StepUntilBlocked(); _state.ProcessStateBasedActions();`。
   * 在 `CardVm.FlushNextTrigger`（第 386 行构造 `scope` 之后）：
     增加：`if (ev.Object != null) scope.BindRefs(TargetSpec.SlotOpposing, new[] { ev.Object.Value });`。
3. **修改 `src/KernelV3/Lang/ActionParser.cs`（第 52～85 行 `ParseSequence` & 第 1425 行 `ParseSwap`）**：
   * 在 `ParseSequence` 开头定义 `var pendingDuration = DurationKind.Permanent;`；第 70 行改为 `pendingDuration = ConsumeDuration(cur);`；第 83 行若 `pendingDuration != DurationKind.Permanent`，将 `node` 用 `WithDuration` 附上时限后重置 `pendingDuration = DurationKind.Permanent`。
   * 在 `ParseSwap` 中支持 `_target.TryParse(cur)` 解析非自身目标。
4. **门禁验证**：验证 `81000039 Twin-Faced Trickster` 的 `give it +1/+0` 绑到 `$self`；验证 `81000005 Duelist of the Reach`（`Clash: Deal 1 damage to the opposing follower.`）交战时对敌方随从造成 1 点伤害；验证 `81000073 Binding Verse` 的 `"Can't attack"` 带有 `UntilEndOfOpponentTurn` 时限。通过后提交 Commit 1。

---

### 🔧 Step 2：根治 D-2（`Sinciro` 的 `fuse_kinds` 与 `all enemies` 单节点化）
1. **修改 `src/KernelV3/Lang/EnglishCompiler.cs`（第 1503 行 `BuildVariableExpr` 的 `if (c.MatchPhrase("the", "number", "of"))` 块首）**：
   * 在块首加入：
     ```csharp
     if (joined.Contains("fused"))
     {
         while (!c.IsAtEnd) c.Advance();
         var fk = joined.Contains("differently named") ? "fuse_kinds" : "fuse_count";
         return NumExpr.Ctr(_lex.Counter(fk), TargetSpec.Self);
     }
     ```
2. **修改 `src/KernelV3/Lang/ActionParser.cs`（第 413～420 行 `ParseDeal`）与 `src/KernelV3/Vm/VmEval.cs`（第 346 行 `ResolveRef`）**：
   * 在 `ActionParser.ParseDeal` 中：**删掉** `if (target.IncludeLeader && target.Zone != Core.ZoneRef.Leader) dmgNodes.Add(...)` 这段重复生成第二条 `DealDamageNode` 的代码！
   * 在 `VmEval.ResolveRef`（`Where` 过滤之后、排序之前）加入：
     ```csharp
     if (t.SourceKind == TargetSourceKind.Zone && t.IncludeLeader && t.Zone == ZoneRef.Board)
     {
         pool = pool.Where(r => RefDef(r)?.Kind == CardKind.Follower).ToList();
         foreach (var ld in _world.EnumerateZone(ZoneRef.Leader, scope.ResolvePlayer(t.Owner)))
             pool.Add(EntityRef.From(ld));
     }
     ```
3. **门禁验证**：验证 `81000021 Sinciro` 编译后只有 **1 条** `DealDamageNode`，`X` 为 `ctr:fuse_kinds@self`，且融合 2 张不同名卡打出后对敌方随从和敌方主战者各打 2 血（主战者 `20 -> 18` 而非 `16`）！通过后提交 Commit 2。

---

### 🔧 Step 3：根治 D-3（`Shakdoh` 引号内变量绑定与 `DoMoveZone` 计数覆写）
1. **修改 `src/KernelV3/Lang/ActionParser.cs` 与 `EnglishCompiler.cs`**：
   * 在 `ActionParser` 新增 `public Action<IReadOnlyList<Token>> VariableBinder { get; set; }`；
   * 在 `EnglishCompiler` 构造函数中注入 `_actions.VariableBinder = TryBindVariableDeclaration;`；
   * 在 `ActionParser.ParseDo`（第 1141 行 `Flush`）中，当 `IsVariableDecl(sentBuf)` 为真时调用 `VariableBinder?.Invoke(sentBuf);`，并将 `inner.VariableBinder = VariableBinder;` 传给内层 `ActionParser`。
2. **修改 `src/KernelV3/Vm/CardVm.Nodes.cs`（`DoMoveZone` 第 470～495 行）**：
   * **删掉** `foreach` 循环内部的 `cards_returned_to_hand` `+ 1` 累加代码；
   * 在 `foreach` 循环**结束之后**，写入本次实际移动的张数（覆写，不累加）：
     ```csharp
     if (n.ToZone == ZoneRef.Deck || (n.ToZone == ZoneRef.Hand && !IsPlainDraw(n)))
     {
         var retKey = Schema.Counter("cards_returned_to_hand");
         _world.WriteCounter(scope.Controller, retKey, moved.Count);
     }
     ```
3. **门禁验证**：编译并实跑 `81000035 Shakdoh, Nightblossom`：手牌 5 张（另加 Shakdoh）打出后，两轮循环均退 5 张抽 5 张，最终手牌仍为 5 张！通过后提交 Commit 3。

---

### 🔧 Step 4：根治 D-4、D-5、P1-6（`Obsessed Test Subject` 历史池、跨段 `ActiveZone`、复数卡名匹配）
1. **修改 `src/KernelV3/Lang/TargetParser.cs` 与 `src/KernelV3/Vm/VmEval.cs`**：
   * 在 `TargetParser.TryParse` 中增加 `var history = HistoryScope.None;`，识别 `have entered the field this match` / `entered the field this match` $\rightarrow$ `HistoryScope.EnteredThisMatch`，`destroyed this match` $\rightarrow$ `HistoryScope.DestroyedThisMatch`，`destroyed this turn` $\rightarrow$ `HistoryScope.DestroyedThisTurn`，并写入返回的 `TargetSpec.History`。
   * 在 `VmEval.ResolveRef` 中：当 `t.History != HistoryScope.None` 时，即使 `t.SourceKind == TargetSourceKind.CardId`，也必须从 `_world.EnumerateHistory(t.History, scope.ResolvePlayer(t.Owner))` 取池并按 `sn.CardId == t.CardId` 筛选！
2. **修改 `src/KernelV3/Lang/Tokenizer.cs`（`MatchLongestCardName` 第 75 行）**：
   * 支持复数后缀匹配：若卡名匹配后紧跟 `'s'`（或 `"es"`）且下一个字符不是字母，则消费该复数词尾并返回该 `CardName` Token（解决 `"Summon 2 Ghosts instead"`）。
3. **修改 `src/KernelV3/Lang/EnglishCompiler.cs`**：
   * 将 `segmentZone` 提升到 `CompileCore` 的段落循环层（遇到 `<ev>`/`<sev>` 重置为 `Board`），确保 `Activates in deck.` 即使与后文隔了 `\n` 也不会丢失 `ActiveZone = Deck`。
4. **门禁验证**：验证 `81000025 Obsessed Test Subject` 在前 5 张同名友方随从进场并死掉后，第 6 张进场能触发清场；验证 `Summon 2 Ghosts instead` 正确继承 `Ghost`。通过后提交 Commit 4。

---

### 🔧 Step 5：根治 D-6、D-7、P1-10（`Mjerrabaine` 获得纹章时触发、`Octrice` 纹章倒计时与到期移除）
1. **修改 `src/KernelV3/Lang/ActionParser.cs`（`ParseAdvanceOrDelay` 第 1344～1384 行）**：
   * 将 `var counterName = sawCrest ? "crest" : "countdown";` 改为 **`var counterName = "countdown";`**；
   * 将 `Target = target != TargetSpec.Self ? target : null` 改为 **`Target = target ?? TargetSpec.Self`**（修复实体级 `countdown` 变成玩家级计数器的致命 Bug！）。
2. **修改 `src/KernelV3/Lang/PrefixParser.cs`、`Ast/CardDef.cs`、`Vm/CardVm.cs`**：
   * `TriggerSpec` 增加 `public Core.CoreEvent? SecondaryEvent { get; init; }`；
   * `PrefixParser.TryConsumeWhenClause`：
     * `"play", "or", "fuse"` 同时设置 `b.Event = CoreEvent.OnPlay; b.SecondaryEvent = CoreEvent.OnFuse;`；
     * 增加 `else if (cur.MatchPhrase("gain", "this", "crest")) { b.Event = CoreEvent.OnEnterField; b.EventExplicit = true; b.SubjectFilter = TargetSpec.Self; }`。
   * `CardVm.FlushNextTrigger`：匹配 `ab.Trigger.Event == ev.Kind || ab.Trigger.SecondaryEvent == ev.Kind`。
3. **修改 `src/KernelV3/Battle/BattleState.cs`、`TurnRunner.cs`、`Core/DeckDefTable.cs`**：
   * 在 `BattleState` 新增 `ExpireCrest(RuntimeEntity e)`（从 `CrestArea` 移除，不进墓场、不加 `shadow`，将 `e.Zone = ZoneRef.Banished` 或在 `MatchesTrigger` 豁免，发出 `OnCountdownExpire` 与 `OnDestroy`）；
   * 将 `TurnRunner.StepCrestArea` 第 126 行的 `_state.DestroyEntity(e, byRule: true)` 替换为 `_state.ExpireCrest(e)`；在 `CardVm.DoModifyCounter` 中若实体 `countdown <= 0` 也触发到期！
   * 在 `BattleState.GainCrest` 成功放入 `CrestArea` 后，发出 `EmitEvent(new VmEvent { Kind = CoreEvent.OnEnterField, Subject = EntityRef.From(e) })`。
   * 在 `DeckDefTable.CreateDefault()` 注册 `"deck of 40 cards"`。
4. **门禁验证**：验证 `81000031 Mjerrabaine` 获得纹章时替换 40 张牌库；验证 `81000032 Octrice` 打出或融合 Loot 卡时推进自身 `countdown` 并在归 0 时移出纹章区、触发 `Last Words` 将 `Remnant of Hollowness` 加入手牌！通过后提交 Commit 5。

---

### 🔧 Step 6：全面打通「信仰（Faith）」与「纹章（Crest）」剩余缺口（对应第三部分）
1. **修改 `src/KernelV3/Core/Physics.cs`、`Vm/CardVm.Nodes.cs`、`Vm/CardVm.cs`**：
   * `CoreEvent` 新增 `OnSelectMode`；在 `DoBranch` / `SubmitChoice(SelectMode)` 触发 `OnSelectMode`。
   * 在 `DoGrantCounter` 中：若授予的 `n.Granted.Trigger?.Event == CoreEvent.PassiveAura`，立即 `PushBody(n.Granted.Body, scope.Derive())`。
2. **修改 `src/KernelV3/Lang/EnglishCompiler.cs`、`ActionParser.cs`、`PrefixParser.cs`、`ConditionCompiler.cs`**：
   * 按本文档 **第三部分 3.2 节** 补齐：
     1. `ParseGain` 读 `Crest: <Name>` 允许跨非动词逗号（修 `Aria, Lady of the Woods`）；
     2. `IsVariableDeclaration` & `TryBindVariableDeclaration` 支持 `"This faith's value starts at N."`；
     3. `PrefixParser` 支持 `"Whenever you select Modes"` $\rightarrow$ `CoreEvent.OnSelectMode`；
     4. `ParseCostChange` 支持 `"increase this faith's value by N"`；
     5. `ConditionCompiler` 支持 `"If your faith's value is at least N"`；
     6. `ParseGive` 支持 `"Reduce your faith's value by 10 to give it '...'"` 生成 `GrantCounterAbilityNode`。
3. **修改 `src/KernelV3/Battle/BattleState.cs`（`SetupFaith` 第 55～86 行 & `PlaceInZone` 土之印/Clue 合并）**：
   * `SetupFaith` 优先使用 `card.Def.FaithDef` 注册并创建带完整 `Abilities` 的 `Faith` 实体！
   * `PlaceInZone` 对直接进场的 `Magic Sediment` / `Clue` 护符执行层数合并。
4. **门禁验证**：编译并端到端实跑 `81000006 Aria`（含 `alt_modes`）与 `81000007 Sham-Nacha`（含 `alt_modes`：开局信仰为 0，每次选 Mode 信仰 +1，满 10 后打出 Sham-Nacha 扣 10 信仰并令后续选 Mode 可选数 +1）！通过后提交 Commit 6。

---

### 🔧 Step 7：重跑 30 张测试集 AST 核对与全量回归门禁
1. 修复 `tools/gen_testset.py` 第 137 行写死的绝对路径，改为基于 `__file__` 的相对路径。
2. 重新对 `data/cards/testset_cards.json` 全部 30 张卡（含 `alt_modes`）运行 AST 语义核对，确认《`05-测试集AST语义核对.md`》中的 **D-1 ~ D-7 全部清零（30/30 语义 100% 一致）**。
3. 运行 `VmSelfTest`、`DocAcceptanceTest`、全部 `Regress.*` 以及 `python tools/check_engine.py`，确保 100% 绿灯，提交最终 Commit 7。