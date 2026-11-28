我把最新仓库代码（《64》）和《74 · 卡面语义错误压缩清单》（32 类错误、127 张受损卡）逐行对质了一遍。

先给你一个最核心的诊断结论：

> **为什么它怎么改都改不好、越打补丁错越多？**
> 因为它在实现时**违背了《38》《54》《55》的 5 条核心架构设计**，并且写出了一套**「半盲的 AST 打印器（`AstEnglishPrinter`）」**。
> 这 32 类（127 张卡）错误根本不是 127 个孤立的个例，而是由 **5 个系统性架构病根** 衍生出来的表象！它不去修这 5 个病根，而是针对每张报错卡在 `ActionParser` 里塞 `if-else` 补丁，自然按下葫芦浮起瓢。

下面我先为你掀开这 **5 大系统性病根**，然后给出 **6 套根治级架构修改方案与核心代码设计**，最后附上一张 **《32 类错误 → 6 大方案精确映射表》**。你只需要让它照着这 6 个方案改，就能一次性扫平全部 32 类错误。

---

# 第一部分：五大系统性病根诊断（偏离原设计的根源）

## 病根 1：预处理暴力抹杀了换行符 `\n`，且用句号 `.` 强行切碎同一能力！（导致 E15、E21、E12、E18、E26、E29 共 41 张卡报错）

在官方数据（`cards_eng_flat.json`）和我们的 Stage 1 设计中，卡牌文本有着极其严格的**两级分隔语法**：
1. **能力级分隔符（`<hr>`、`<ev>`、`<sev>`、以及换行符 `\n`）**：分隔的是**不同的独立能力（`AbilityDef`）**。
   * 例：`Countdown (2)\nWhenever an allied Pixie follower enters...`（`\n` 前是护符初始吟唱属性，`\n` 后是独立触发能力）。
   * 例：`Fuse: Forestcraft cards\nDraw a card.`（`\n` 前是融合定义，`\n` 后是法术本身效果）。
2. **句级分隔符（同一行内的句号 `.`）**：分隔的是**同一个能力头（Header）下的多条顺序动作（`EffectNode`）**！
   * 例：`Engage: Destroy this card. Select an allied follower on the field and give it Rush.`（这两句话**共享同一个 `Engage:` 触发头**！）

**看看编码 Agent 在 `EnglishCompiler.cs` 里干了什么蠢事**：
* 在 `Preprocess`（第 129 行）：写了 `s = s.Replace("\n", " ");`，**把所有换行符 `\n` 全抹成空格了！**
  * 后果：原本靠 `\n` 隔开的 `Countdown (2)` 和 `Whenever...`、`Fuse: X` 和 `Draw a card` 被糊成了一句话，导致 **E21（Countdown 误绑，10 张）**、**E12（吟唱触发时机错，6 张）**、**E18（Fuse 空能力）**、**E26（Fuse 条件缺失）**！
* 在 `CompileSegment`（第 173～216 行）：按句号 `.` 切成 `sentences` 后，**每句话都 `new AbilityHeaderBuilder()`（默认 `Event = CoreEvent.OnPlay`）**！
  * 后果：只要一个 `Engage:`、`Evolve:`、`Last Words:` 或 `On Spellboost:` 后面有两句话（中间有个句号 `.`），第二句话因为没有能力头，立刻被当成 `OnPlay`（入场曲）拆成了另一条能力！直接制造了 **E15（能力头归属错，11 张）** 和 **E27/Dimension Climb（魔力增幅后面的句子被拆成 4 个 OnPlay）**！

---

## 病根 2：`TargetSpec.OpponentLeader` 与 `ParseDeal` 的「双重打脸 Bug」+ `enemies` 忘设 `ownerSet`！（导致 E6、E17 共 12 张卡报错）

看看 **E6（动作重复，11 张卡）** 为什么会把 `deal 1 damage to the enemy leader` 编译出**两条一模一样的打脸指令**，以及 **E17（Skullfane）** 为什么会把 `Deal X damage to all enemies` 编译成**打自己全场**：

1. **双重打脸 Bug**：
   * 在 `TargetSpec.cs`（第 90 行）中，它把 `OpponentLeader` 定义成了：
     ```csharp
     public static TargetSpec OpponentLeader => new() {
         Owner = ZoneScope.Opponent, Zone = ZoneRef.ExArea, IncludeLeader = true // ← 罪魁祸首！
     };
     ```
   * 然后在 `ActionParser.cs` 的 `ParseDeal`（第 318～326 行）里，它又写了：
     ```csharp
     var dmgNodes = new List<EffectNode> { new DealDamageNode { Target = target, ... } };
     if (target.IncludeLeader) // ← 当 target 本身就是 OpponentLeader 时，IncludeLeader 也是 true！
         dmgNodes.Add(new DealDamageNode { Target = TargetSpec.OpponentLeader, ... }); // ← 又加了一次打脸！！
     ```
   * **后果**：全卡池所有以 `the enemy leader` 为目标的伤害，100% 被复制成两份！而且主战者的 `Zone` 竟然写成了 `ZoneRef.ExArea`（额外区）而不是 `ZoneRef.Leader`！
2. **敌我反转 Bug（E17）**：
   * 在 `TargetParser.cs`（第 464 行）解析 `"enemies"` 时：
     ```csharp
     else if (cur.Current.IsAnyWord("enemies", "enemy") ...) {
         cur.Advance();
         if (!ownerSet) owner = ZoneScope.Opponent; // ← 改了 owner，但忘了写 ownerSet = true;！！
         includeLeader = true; matched = true;
     }
     ```
   * 然后在函数末尾（第 696 行）：`Owner = ownerSet ? owner : ZoneScope.Self` —— 因为 `ownerSet` 是 `false`，`owner` 被强行重置回了 `ZoneScope.Self`！导致 `"Deal X damage to all enemies"` 变成了打自己全场！

---

## 病根 3：违背 Stage 4「代词作用域绑定」与「引号内常驻效果」设计（导致 E4、E5、E1、E25 共 49 张卡报错）

1. **代词 `"it"` 盲目绑定 `$selected`（E4 的真病根）**：
   * 在《55》设计中，`it / them` 的含义取决于**当前所在的上下文槽位**：
     * 若前面有 `Select <Target>`，`it` 指向 `SlotSelected`（`$selected`）；
     * 若前面是 `Summon / Add / Draw`，`it` 指向 `SlotCreated`（`$created`）；
     * **若当前处于 `When / Whenever <Subject> enters/evolves/attacks` 触发器中，且本句未执行 `Select`，`it` 必须指向触发源 `SlotTrigger`（`$trigger`）**！
   * 编码 Agent 在 `TargetParser`（第 128 行）里把 `"it"` 死写成 `Slot = TargetSpec.SlotSelected`！导致 **30 张 `Whenever X enters the field, give it ...` 的卡，在触发时去读空的 `$selected`，效果 100% 落空**！
2. **引号内常驻效果被强套 `fanfare:`（E5，12 张卡）**：
   * 当卡面写 `give it "Can't attack followers or leaders"` 或 `give this follower "Can attack 2 times per turn"` 时，双引号里是一个**常驻关键词/属性修正**，没有任何触发头。
   * 但 `CompileQuotedAbility` 创建的 `AbilityHeaderBuilder` 默认 `Event = CoreEvent.OnPlay`（即 `fanfare`）！于是授予的常驻限制全变成了「被授予后再打出时才触发的入场曲」（在场上永远不生效）！

---

## 病根 4：`AstEnglishPrinter` 是一台「半盲打印器」，漏打了 5 个核心字段！（导致 E4、E3、E31、E32、E13、E8 在审计时报错）

请看 `AstEnglishPrinter.cs`，它在把 AST 打印成文本供《74》审计时，**漏写了以下打印逻辑**，导致 AST 里明明存了数据，打印出来却全丢了：
1. **`PrintAbility`（第 33 行）只打印了 `TriggerWord(a.Trigger)`（即 `a.Trigger.Event`）**：
   * **完全没打印** `a.Trigger.SubjectFilter`（谁触发的，导致 30 张卡报 **E4 主语过滤丢失**）！
   * **完全没打印** `a.Trigger.DuringTurn`（谁的回合，导致 11 张卡报 **E3 回合限制丢失**）！
   * **完全没打印** `a.Trigger.ActiveZone`（如 `Activates in hand` / `Activates in deck`）和 `MaxTriggersPerTurn`（`Once per turn`）！
2. **`PrintNum`（第 188 行）在打印 `NumOp.Property` 时写了 `NumOp.Property => "prop:" + e.Stat`**：
   * **完全没打印 `e.Of`（属性属于谁）**！
   * 所以当 `Limil`（10851130）正确编译出 `Prop(Life, SelfLeader) > Prop(Life, OpponentLeader)` 时，打印器打出来是 **`prop:Life > prop:Life`**，直接制造了 **E31（比较双侧同源）** 和 **E32（比较无 Of）** 的乌龙！
3. **`PrintNode`（第 147 行）漏了 `case GrantCounterAbilityNode`**：
   * 掉进了 `default: sb.Append(n.GetType().Name.ToLowerInvariant());`，直接打出了裸类名 `grantcounterabilitynode`（**E13**）！

---

## 病根 5：`ActionParser` 越权抢跑 `TargetParser`，以及模式/Instead 状态机残缺（导致 E19、E16、E9、E10、E24、E22、E20）

* **`ParseMove` 越权抢跑（E19）**：`TargetParser` 本来就能完美解析 `6 other random followers`，但 `ActionParser.ParseMove`（第 733～748 行）非要在调 `TargetParser` 之前自己手写一段半吊子的数字和 `random` 提取，然后用 `Mode = forcedRandom ? Random : Choose` **把 `TargetParser` 算出来的 `Random` 强行覆盖成了 `Choose`**！
* **模式引导句与元模式顺序错乱（E10、E24）**：
  * `ExtractModePick` 不认识 `"Give this follower 3 random abilities from the following"`，导致 `ParseGive` 先吐出一个空壳 `BranchModeNode`，后面又吐出一个 `Choose` 的 `BranchModeNode`（**E10**）。
  * 在 `Slice of Domesticity`（**E24**）中，`"Select a Mode to activate. If ..., activate all of them instead. 1. ... 2. ..."` 的 `instead` 句出现在选项 `1. 2.` **之前**，而 `MetaModeWeaver` 只往前找 `BranchModeNode`，当然找不到！

---
---

# 第二部分：六大系统级修改方案与核心代码设计

请要求编码 Agent **停止打碎补丁**，严格按以下 6 个系统级方案修改对应模块。

---

## 方案一：重写 Stage 1 段落与句群切分器（彻底根治 E15、E21、E12、E18、E26、E29）

### 设计原则
1. **保留换行符 `\n` 作为能力级分隔符（Paragraph Break）**：在 `Preprocess` 中，将 `<hr>` 和 `\n` 统一映射为段落分隔符 `\u0001`（代表不同 `AbilityDef` 的边界）。
2. **同一段落（Paragraph）内的多句（以 `.` 分隔）共享同一个触发器上下文**：
   * 当段落内第 1 句解析出 `Engage:`、`Evolve:`、`Super-Evolve:`、`Last Words:`、`Fanfare:`、`On Spellboost:` 或 `Whenever/When/At...` 时，**后续没有新能力头的句子，直接把解析出的 `EffectNode` 追加到当前 `AbilityDef.Body` 中**，绝不允许另起炉灶变成 `OnPlay`！
   * 只有当后续句子以新的能力头（如 `Super-Evolve:`、`Enhance (X):`）开头，但若该句是 `instead` 替代表达式，则交由 `InsteadWeaver` 合成。
3. **`Fuse:` 行独立建模**：以 `Fuse: <Materials>` 开头的独立行，生成 `Trigger = OnFuse` 的材质定义（或与紧随其后的 `When you Fuse to this card, ...` 合并），绝不吞掉下一行的 `Draw a card.`！

### 核心代码示例（替换 `EnglishCompiler.Preprocess` 与 `CompileSegment` 的句群归并逻辑）

```csharp
// 1. Preprocess：严格保留 \n 作为能力级边界，绝不替换成空格！
private static string Preprocess(string text)
{
    var s = text ?? "";
    // <hr> 与换行符 \n 都是独立能力段落的分界线（但 <ridx=N> 选项行紧跟在模式引导句后，先把 <ridx> 换行内联）
    s = System.Text.RegularExpressions.Regex.Replace(s, @"\s*<ridx=\d+>", " ");
    s = s.Replace("</ridx>", " ");
    s = s.Replace("<hr>", "\u0001").Replace("\n", "\u0001").Replace("\r", "");
    s = s.Replace("<ev>", "\u0002").Replace("</ev>", "\u0003");
    s = s.Replace("<sev>", "\u0004").Replace("</sev>", "\u0005");
    s = System.Text.RegularExpressions.Regex.Replace(s, @"<[^>]+>", "");
    s = System.Text.RegularExpressions.Regex.Replace(s, @"[ \t]+", " ");
    return s.Trim();
}

// 2. 在 CompileSegment 中：维护 currentAbility，同段落内无新 Header 的句子追加进同一个 Body！
AbilityDef currentAbility = null;

for (int si = 0; si < sentences.Count; si++)
{
    var sent = sentences[si];
    if (sentOptions[si] == -2 || sentOptions[si] >= 0) { /* 选项句与变量声明句原有逻辑 */ continue; }

    var c = new TokenCursor(sent);
    // ... 处理纯状态短语（如 "Activates in hand." -> 记入段级 activeZone = ActiveZoneScope.Hand） ...

    var hb = new AbilityHeaderBuilder { ActiveZone = segmentActiveZone };
    _prefixes.ParseAll(c, hb);

    // 关键规则：如果本句没有显式声明新事件 (!hb.EventExplicit)，且没有新的代价头 (hb.Costs.Count == 0)，
    // 且当前段落已经有正在构建的 currentAbility (例如前一句是 "Engage: Destroy this card.")：
    // 则本句 ("Select an allied follower and give it Rush.") 直接并入 currentAbility.Body！
    if (!hb.EventExplicit && hb.Costs.Count == 0 && currentAbility != null)
    {
        var contBody = _actions.ParseSequence(c);
        c.AssertEnd(Trunc(segment));
        if ( hb.Condition != null && hb.Condition is not ConstBoolExpr)
            contBody = new List<EffectNode> { new ConditionalNode { Condition = hb.Condition, Then = contBody } };

        ((List<EffectNode>)currentAbility.Body).AddRange(contBody);
        continue;
    }

    // 否则开启一条新 AbilityDef，并设为 currentAbility
    ...
}
```
> **立竿见影的效果**：
> * `Adventurers' Guild`（10002210）：`Engage: Destroy this card. Select an allied follower...` 两句全部归入同一个 `[OnEngage]`（消灭 **E15** 全部 11 张卡）！
> * `Dimension Climb`（10134310）：`On Spellboost: Reduce cost...` 与后面的法术正文因 `\n` 分属不同段落，正文 4 句合并为 1 条 `[OnPlay]`（消灭 **E29**）！
> * `Wild Profusion`（10011210）：`Countdown (2)\nWhenever...` 因 `\n` 切分为独立两段，`Countdown (2)` 不再污染 `Whenever` 的条件（消灭 **E21** 全部 10 张卡 + **E12** 全部 6 张卡）！

---

## 方案二：修复主战者目标定义、双重伤害 Bug 与 `ParseMove` 越权（彻底根治 E6、E17、E19、E16、E30）

### 设计原则
1. **`TargetSpec.SelfLeader` 与 `OpponentLeader` 的 `Zone` 必须是 `ZoneRef.Leader`，且 `IncludeLeader = false`！**
   * `IncludeLeader = true` 的唯一语义是：**「目标区域是 `ZoneRef.Board`（随从），同时额外包含主战者」**（如 `"all enemies"` 或 `"all enemy followers and the enemy leader"`）。
   * 当目标本身就已经是 `ZoneRef.Leader` 时，`IncludeLeader` 必须为 `false`，否则 `ParseDeal` 会再追加一次主战者伤害！
2. **`TargetParser.cs` 中 `"enemies"` 与 `"allies"` 分支必须设置 `ownerSet = true;`！**
3. **删除 `ActionParser.ParseMove` 里手写的 `forcedCount` / `forcedRandom` 抢跑逻辑**，完全交由 `_target.TryParse(cur)` 解析！
4. **`ParseReanimate` 的 `TargetSpec.Mode` 改为 `SelectMode.Random`，并加上 `Sort = SortKey.Cost, SortDescending = true`、`Where` 加上 `HasKindExpr(Follower)`**！

### 核心代码示例

```csharp
// 1. TargetSpec.cs：修正 SelfLeader 与 OpponentLeader
public static TargetSpec SelfLeader => new()
{
    SourceKind = TargetSourceKind.Zone, Owner = Core.ZoneScope.Self,
    Zone = Core.ZoneRef.Leader, IncludeLeader = false, Mode = Core.SelectMode.All,
};

public static TargetSpec OpponentLeader => new()
{
    SourceKind = TargetSourceKind.Zone, Owner = Core.ZoneScope.Opponent,
    Zone = Core.ZoneRef.Leader, IncludeLeader = false, Mode = Core.SelectMode.All,
};

// 2. TargetParser.cs (第 464～476 行)：补上 ownerSet = true！
else if (cur.Current.IsAnyWord("enemies", "enemy") && !cur.Peek().IsAnyWord("follower", "followers"))
{
    cur.Advance();
    if (!ownerSet) { owner = ZoneScope.Opponent; ownerSet = true; } // 🔥 必须置 ownerSet = true！
    wheres.Add(new HasKindExpr { Kind = CardKind.Follower, Of = TargetSpec.Item });
    includeLeader = true;
    matched = true;
}
else if (cur.Current.IsAnyWord("allies", "ally"))
{
    cur.Advance();
    if (!ownerSet) { owner = ZoneScope.Self; ownerSet = true; }     // 🔥 必须置 ownerSet = true！
    wheres.Add(new HasKindExpr { Kind = CardKind.Follower, Of = TargetSpec.Item });
    includeLeader = true;
    matched = true;
}

// 3. ActionParser.cs ParseDeal (第 321 行)：只有 Target.Zone != ZoneRef.Leader 且 IncludeLeader 时才追加打脸！
if (target.IncludeLeader && target.Zone != ZoneRef.Leader)
{
    var leaderTgt = target.Owner == ZoneScope.Self ? TargetSpec.SelfLeader
                  : target.Owner == ZoneScope.Opponent ? TargetSpec.OpponentLeader
                  : new TargetSpec { Owner = ZoneScope.Any, Zone = ZoneRef.Leader, Mode = SelectMode.All };
    dmgNodes.Add(new DealDamageNode { Target = leaderTgt, Amount = amount, IsAbility = true });
}

// 4. ActionParser.cs ParseMove (第 733～753 行)：删掉手写的 forcedRandom 覆盖！
// 直接調用 var target = _target.TryParse(cur) ?? TargetSpec.InZone(ZoneRef.Board, ZoneScope.Opponent);
// TargetParser 自己就能处理 "6 other random followers" 或 "X random enemy followers"！
```

---

## 方案三：上下文感知代词解析（`$trigger` vs `$selected`）与引号内被动能力识别（彻底根治 E4、E5、E1、E25）

### 设计原则
1. **代词 `"it / them"` 的槽位由当前作用域决定**：
   * 在 `ActionParser` / `TargetParser` 中维护一个当前能力级的默认指代槽位 `DefaultPronounSlot`：
     * 当能力触发器是 `When / Whenever`（存在 `SubjectFilter`）或 `Clash / Follower Strike` 时，初始 `DefaultPronounSlot = TargetSpec.SlotTrigger`（或 `SlotOpposing`）。
     * 一旦当前能力内部执行了 `SelectTargetNode`，`DefaultPronounSlot` 切换为 `TargetSpec.SlotSelected`。
     * 一旦执行了 `SpawnCardNode`（`Summon / Add`），`DefaultPronounSlot` 切换为 `TargetSpec.SlotCreated`。
2. **引号内无触发头的能力（如 `"Can't attack..."`、`"Barrier"`）必须标记为 `CoreEvent.PassiveAura`，或直接展开为 `ModifyKeywordNode`**：
   * 在 `CompileQuotedAbility` 中，如果 `!hb2.EventExplicit`（即引号内没有写 `Last Words:`、`Fanfare:`、`At the end of...` 等任何触发词），**其 `Trigger.Event` 必须设为 `CoreEvent.PassiveAura`**，绝不能用默认的 `CoreEvent.OnPlay`（`fanfare`）！
   * 更进一步：如果引号内编译出的 `Body` 只有 `ModifyKeywordNode` 且无触发器，在 `TryParseSingleGrant` 中直接将 `ModifyKeywordNode(Target = t)` 提出来，这样外层的 `until the end of your opponent's turn` 就能直接挂载在该 `ModifyKeywordNode.Duration` 上！

### 核心代码示例

```csharp
// 1. CompileQuotedAbility (EnglishCompiler.cs 第 99 行)：无显式触发头时必须是 PassiveAura！
var cur2 = new TokenCursor(kept);
var hb2 = new AbilityHeaderBuilder();
_prefixes.ParseAll(cur2, hb2);
if (!hb2.EventExplicit)
    hb2.Event = CoreEvent.PassiveAura; // 🔥 绝不能默认成 OnPlay (fanfare)！

// 2. TryParseSingleGrant (ActionParser.cs 第 535 行)：
// 若引号内只是单纯授予关键词/属性限制（PassiveAura 且无条件），直接展开为对目标 t 的 ModifyKeywordNode，
// 这样外层的 Duration ("until the end of your opponent's turn") 就能直接生效在关键词上！
if (cur.Current.Kind == TokKind.Quoted)
{
    var quoted = cur.Current;
    cur.Advance();
    var granted = _compileQuotedAbility(quoted.Inner);
    if (granted.Trigger.Event == CoreEvent.PassiveAura
        && granted.Condition is ConstBoolExpr { Value: true }
        && granted.Body.All(n => n is ModifyKeywordNode))
    {
        foreach (var t in targets)
            foreach (ModifyKeywordNode kn in granted.Body)
                outNodes.Add(new ModifyKeywordNode {
                    Target = t, Op = kn.Op, Keyword = kn.Keyword, Value = kn.Value, Duration = kn.Duration
                });
        return outNodes;
    }
    foreach (var t in targets)
        outNodes.Add(new GrantAbilityNode { Target = t, Granted = granted });
    return outNodes;
}

// 3. ActionParser.cs "can't / can" 分支 (第 268 行)：补上 "be played" -> "cannot_be_played"！
if (j.Contains("be played")) kw = "cannot_be_played";
```

---

## 方案四：统一模式引导头（`ModeHeader`）与双向 `MetaMode` / `Instead` 缝合（彻底根治 E10、E24、E9、E22）

### 设计原则
1. **解决 E10（`Beast Lost to the Dark`）**：
   * `Give this follower 3 random abilities from the following.` 既是模式引导句，又带有 `Kind = ModeDispatchKind.Random`、`PickCount = 3`、`GrantTarget = TargetSpec.Self`！
   * 在 `EnglishCompiler` 中，不要让 `ParseGive` 自己吐一个空 `BranchModeNode`，而是让 `ExtractModeHeader(sent)` 统一提取出 `(ModeDispatchKind Kind, NumExpr PickCount, TargetSpec GrantTarget)`，等收集完后面的 `1. ... 6.` 选项后，一次性装进同一个 `BranchModeNode`！
2. **解决 E24（`Slice of Domesticity`）**：
   * 当 `"If ..., activate all of them instead."` 出现在 `"Select a Mode to activate."` 之后、但在选项 `"1. ... 2. ..."` **之前**时，此时 `modePick` 已经存在（正在等待收集选项），或者在 `MetaModeWeaver` 中支持**向后寻找紧邻的 `BranchModeNode`**！
   * 最简单的做法：在 `MetaModeWeaver.Weave` 中，如果往前找不到 `BranchModeNode`，就**往后找紧邻的下一个 `BranchModeNode`** 并与之缝合！
3. **解决 E9（`Ocean Rider` 的 `Summon 2 instead`）**：
   * 在 `ActionParser.ParseSpawnCore` 分支 2d（第 643 行）中，当遇到 `Summon 2 instead` 时，除了生成 `SpawnCardNode { SourceKind = CopyOfPrevious, Count = 2 }`，**还必须追加一个 `new MacroNode { Macro = _lex.Macro("instead_marker") }`！**
   * 然后在 `InsteadWeaver.Merge` 中，如果 `thenBody` 里有 `SpawnCardNode { SourceKind = CopyOfPrevious }`，直接从 `prev.Body` 的 `SpawnCardNode` 继承 `CardId` 和 `CardName`！
4. **解决 E22（`Striker Artifact` 融合分支表）**：
   * 在 `ParseFuseSwitchTable` 中，`1: CardA 2: CardB 3 or more: CardC` 是根据 `ctr:fuse_cost` 分支变形（`TransformNode`），应该生成嵌套的 `ConditionalNode`（`if fuse_cost >= 3 then Transform(CardC) else if fuse_cost == 2 then Transform(CardB) else Transform(CardA)`），并合并进前一条 `OnFuse` 能力，而不是生成 `Sequence` 连招 3 个随从！

---

## 方案五：修复变量 `X` 的引号穿透与 `X starts at N` 初始计数器落地（彻底根治 E20、E28）

### 设计原则
1. **解决 E20（`Shakdoh` 引号内 `X is the number of cards you returned` 失效）**：
   * 在 `ActionParser.ParseDo`（第 1072 行）和 `CompileQuotedAbility` 中，遇到引号内的 `IsVariableDecl(sentBuf)` 时，**必须先调用 `TryBindVariableDeclaration(sentBuf)` 登记变量绑定**，再将其从动作流中剔除！
   * 在 `ParseDo` 创建子 `ActionParser` 时，**必须传递 `inner.VariableResolver = this.VariableResolver;`**（或者直接复用 `this` 调用 `ParseSequence`）！
   * 在 `EnglishCompiler.BuildVariableExpr` 中，优先匹配历史动作数量：
     ```csharp
     if (joined.Contains("returned") || joined.Contains("discarded") || joined.Contains("destroyed by this ability"))
         return NumExpr.CountOf(TargetSpec.Created); // 或带 History = AffectedByThisAbility
     ```
2. **解决 E28（`Stormy Blast` 的 `X starts at 2` 丢失）**：
   * `"X starts at 2."` 不是一个编译期宏替换常量（因为后面有 `On Spellboost: Increase X by 1` 会动态修改它！），而是该卡牌自带的初始计数器（`InnateCounters[X] = 2`）！
   * 在 `TryBindVariableDeclaration` 中，遇到 `X starts at N` 时，**绝不能把 `_variableBindings["X"]` 绑成 `NumExpr.Const(N)`**（绑成常数会导致后面 `Deal X damage` 永远打固定 2 点伤害，或者被忽略），而应该：
     1. 保持 `X` 解析为 `NumExpr.Ctr(_lex.Counter("X"), TargetSpec.Self)`；
     2. 生成一条 `[PassiveAura] counter X Set 2 of slot:$self`（或写入 `CardDef.InnateCounters`），让 AST 和打印器明确保留初值 `2`！

---

## 方案六：补齐 `AstEnglishPrinter` 的 4 处打印盲区与单点语义修复（彻底根治 E3、E4、E31、E32、E13、E8、E7、E11、E14、E23、E27、E2）

### 6.1 补齐 `AstEnglishPrinter.cs` 的 4 处打印盲区

```csharp
// 1. PrintAbility (AstEnglishPrinter.cs 第 29 行)：必须打印 Trigger 的完整限定信息！
public static string PrintAbility(AbilityDef a)
{
    if (a == null) return "";
    var sb = new StringBuilder();

    sb.Append(TriggerWord(a.Trigger));
    if (a.Trigger != null)
    {
        if (a.Trigger.ActiveZone != ActiveZoneScope.Board)
            sb.Append(" zone=" + a.Trigger.ActiveZone);
        if (a.Trigger.DuringTurn != TurnOwnerScope.Any)
            sb.Append(" turn=" + a.Trigger.DuringTurn);
        if (a.Trigger.MaxTriggersPerTurn > 0)
            sb.Append(" max=" + a.Trigger.MaxTriggersPerTurn);
        if (a.Trigger.SubjectFilter != null)
            sb.Append(" on(" + PrintTarget(a.Trigger.SubjectFilter) + ")");
        if (a.Trigger.SecondaryFilter != null)
            sb.Append(" vs(" + PrintTarget(a.Trigger.SecondaryFilter) + ")");
    }
    ...
}

// 2. PrintNum (AstEnglishPrinter.cs 第 188 行)：Property 必须打印所属目标 e.Of！
case NumOp.Property:
    return "prop:" + e.Stat + (e.Of != null ? "(" + PrintTarget(e.Of) + ")" : "");

// 3. PrintNode (AstEnglishPrinter.cs 第 96 & 147 行)：
case ModifyStatsNode m:
    sb.Append(m.Op == StatModOp.Swap
        ? "modifystats Swap to " + PrintTarget(m.Target) // Swap 不打印假的 0/0 (解决 E8)
        : "modifystats " + m.Op + " " + PrintNum(m.Attack) + "/" + PrintNum(m.Life) + " to " + PrintTarget(m.Target));
    break;
case GrantCounterAbilityNode gc: // 解决 E13
    sb.Append("grant to counter:" + gc.Counter.Name + " \"" + PrintAbility(gc.Granted) + "\"");
    break;
```

### 6.2 其余 7 个单点语义 Bug 的精确修复点

1. **E1（`If attacking a follower` 退化为 `is None`）**：
   * 位置：`ConditionCompiler.cs` 第 581 行。
   * 修复：`if (c.MatchWord("attacking"))` 解析后面的目标 `_target.TryParse(c)`（随从），返回 `new HasKindExpr { Kind = CardKind.Follower, Of = new TargetSpec { SourceKind = TargetSourceKind.Slot, Slot = TargetSpec.SlotOpposing } }`！绝不能返回 `UnitState.None`！
2. **E2（`Skybound Art` / `Super Skybound Art` 退化为 `is None`）**：
   * 位置：`PrefixParser.cs` 第 292 行。
   * 修复：当 `condFlag == "skybound_art"` 时，生成 `new CompareExpr { Left = NumExpr.Ctr(_lex.Counter("skybound_gauge")), Op = CompareOp.Ge, Right = NumExpr.Const(10) }`；`"super_skybound_art"` 则为 `>= 15`！
3. **E7（`if its cost is 4` 被当成 `prop:Life = 4`）**：
   * 位置：`TargetParser.cs` 第 160 行 vs `ConditionCompiler.cs` 第 63 行。
   * 原因：`TargetParser` 在解析 `"its"` 时写了 `cur.TryMatchAnyWord("defense", "attack", "cost", "life");`，**把后面的属性名 `"cost"` 偷吃掉了**！然后 `ConditionCompiler.TryParseGenericComparison` 看到后面只剩 `"is 4"`，就盲猜了一个默认属性 `var stat = StatKey.Life;`！
   * 修复：立刻删掉 `TargetParser.cs` 第 160 行偷吃 `"defense", "attack", "cost", "life"` 的代码！并在 `TryParseGenericComparison` 中根据属性词（`cost` -> `StatKey.Cost`，`attack` -> `StatKey.Attack`，`defense` -> `StatKey.Life`）设置 `stat`！
4. **E11（`halve the enemy leader's max defense` 被当成 `modifycost Halve`）**：
   * 位置：`ActionParser.cs` `ParseHalve` 第 1236 行。
   * 修复：检查 `halve` 后面是 `cost` 还是 `max defense` / `defense`。若是 `defense`，生成 `ModifyStatsNode { Target = target, Op = StatModOp.Set, Life = NumExpr.Div(NumExpr.Prop(StatKey.MaxLife, target), NumExpr.Const(2)) }`！
5. **E14（`with Fuse` 被打印成 `where is selected`）**：
   * 位置：`TargetParser.cs` 第 565 行 & `UnitState`（`Physics.cs`）。
   * 修复：在 `UnitState` 枚举中增加 `HasFuse`，`with Fuse` 生成 `new HasStateExpr { State = UnitState.HasFuse, Of = TargetSpec.Item }`，不要借用 `IsPreviousExpr`！
6. **E23（`Delay the counts of all your crests by 1` 丢了 `Target`）**：
   * 位置：`ActionParser.cs` `ParseAdvanceOrDelay` 第 1261 行。
   * 修复：在返回 `ModifyCounterNode` 时补上 **`Target = target`**！
7. **E27（`Fully recover your play points` -> `Fill 0` 没回满）**：
   * 位置：`ActionParser.cs` `ParseFully` 第 1353 行 & `CardVm.Nodes.cs` 第 236 行。
   * 修复：`ParseFully` 生成 `ModifyCounterNode { Counter = _lex.Counter("pp"), Op = CounterOp.Set, Delta = NumExpr.Ctr(_lex.Counter("max_pp")) }`（直接把 `pp` 设为 `max_pp` 的当前值）！

---
---

# 第三部分：《74号文档》32 类错误与修复方案一键对照表

把下面这张表直接发给编码 Agent，让它按模块逐项勾掉，不准再写任何破坏性的临时 Hack：

| 错误编号与名称 | 受损卡数 | 所属病根与修复方案 | 精确修改位置（文件 + 函数） |
| :--- | :---: | :--- | :--- |
| **E4\_触发主语过滤丢失** | 30 | 方案三 + 方案六 | `AstEnglishPrinter.PrintAbility` 补打 `SubjectFilter`；`TargetParser` 在 `When` 能力内将 `"it"` 绑到 `$trigger` |
| **E5\_引号内误套能力头** | 12 | 方案三 | `EnglishCompiler.CompileQuotedAbility`：当 `!hb2.EventExplicit` 时设 `Event = PassiveAura`；纯关键词直接展开 |
| **E6\_动作重复** | 11 | 方案二 | `TargetSpec.OpponentLeader` 设 `Zone = Leader, IncludeLeader = false`；`ParseDeal` 判断 `target.Zone != Leader` |
| **E15\_能力头归属错** | 11 | 方案一 | `EnglishCompiler.CompileSegment`：同一 `\n` 段落内无新 Header 的句子追加到前一个 `AbilityDef.Body` |
| **E3\_回合限制丢失** | 11 | 方案一 + 方案六 | `AstEnglishPrinter.PrintAbility` 补打 `DuringTurn`；`SplitKeywordThenHeader` 切开 `Ward` 后保留 `During` |
| **E21\_Countdown误绑** | 10 | 方案一 | `EnglishCompiler.Preprocess`：保留 `\n` 为段落边界 `\u0001`，使 `Countdown (N)` 与下一行能力彻底分離 |
| **E12\_吟唱触发时机错** | 6 | 方案一 | 同上，保留 `\n` 边界后，下一行的 `Whenever` / `Earth Rite` 自然成为独立触发能力 |
| **E1\_条件退化恒真** | 6 | 方案六 (6.2.1) | `ConditionCompiler.ParseAtom`：`attacking a follower` 生成 `HasKindExpr(Follower, SlotOpposing)`，禁返 `UnitState.None` |
| **E2\_奥义退化** | 5 | 方案六 (6.2.2) | `PrefixParser.TryConsumeKeywordHeader`：`skybound_art` 生成 `ctr:skybound_gauge >= 10`（解放奥义 `>= 15`） |
| **E19\_Random退化为Choose** | 4 | 方案二 | `ActionParser.ParseMove`：删掉第 733～753 行手写的 `forcedCount/forcedRandom` 覆盖逻辑，直接用 `TargetParser` 结果 |
| **E20\_变量名直出** | 4 | 方案五 | `ActionParser.ParseDo`：引号内先调 `TryBindVariableDeclaration`，且把 `VariableResolver` 传给子 `ActionParser` |
| **E16\_Reanimate弹出选择** | 3 | 方案二 | `ActionParser.ParseReanimate`：`Mode` 改为 `SelectMode.Random`，加 `Sort = Cost, SortDescending = true` |
| **E9\_卡名丢失** | 2 | 方案四 | `ActionParser.ParseSpawnCore`：`Summon 2 instead` 补发 `instead_marker`，在 `InsteadWeaver` 继承前句卡名 |
| **E8\_swap数值丢** | 2 | 方案六 (6.1) | `AstEnglishPrinter.PrintNode`：`StatModOp.Swap` 打印 `modifystats Swap to <Target>`，且 `give it` 指代 `$self` |
| **E7\_cost属性错** | 2 | 方案六 (6.2.3) | `TargetParser.cs` 第 160 行删掉偷吃 `"cost/attack/defense"` 的代码；`ConditionCompiler` 按属性词映射 `StatKey` |
| **E14\_过滤错误** | 2 | 方案六 (6.2.5) | `TargetParser.cs` 第 565 行：`with Fuse` 改为 `HasStateExpr(UnitState.HasFuse)` |
| **E24\_元模式误译** | 2 | 方案四 | `MetaModeWeaver.Weave`：往前找不到 `BranchModeNode` 时，往后找紧邻的下一个 `BranchModeNode` 缝合 |
| **E11\_属性误用** | 1 | 方案六 (6.2.4) | `ActionParser.ParseHalve`：区分 `halve cost` 与 `halve max defense` |
| **E10\_模式选项丢失** | 1 | 方案四 | `EnglishCompiler.ExtractModePick`：支持 `"Give <Target> N random abilities from the following"` 引导句 |
| **E31\_比较双侧同源** | 1 | 方案六 (6.1) | `AstEnglishPrinter.PrintNum`：`NumOp.Property` 打印 `e.Of`（如 `prop:Life(self:leader) > prop:Life(opponent:leader)`） |
| **E13\_节点未渲染** | 1 | 方案六 (6.1) | `AstEnglishPrinter.PrintNode`：增加 `case GrantCounterAbilityNode` 分支 |
| **E17\_目标方向反** | 1 | 方案二 | `TargetParser.cs` 第 467 行：`enemies` 分支补上 `ownerSet = true;` |
| **E28\_变量初值丢失** | 1 | 方案五 | `EnglishCompiler.TryBindVariableDeclaration`：`X starts at N` 生成初始计数器设定，不抹除 `X` 的计数器引用 |
| **E25\_关键词错位** | 1 | 方案三 | `ActionParser.cs` 第 277 行：增加 `j.Contains("be played") => "cannot_be_played"`，且无头能力设为 `PassiveAura` |
| **E22\_分支表误译** | 1 | 方案四 | `EnglishCompiler.ParseFuseSwitchTable`：按 `ctr:fuse_cost` 生成条件变形分支，而非 `Sequence` 召唤 3 个 |
| **E26\_条件缺失** | 1 | 方案一 | `PrefixParser.TryConsumeFusePrefix`：不要把 `When you've Fused both...` 当无意义词跳过，生成 `fuse_count >= 2` 条件 |
| **E27\_Fill参数错** | 1 | 方案六 (6.2.7) | `ActionParser.ParseFully`：生成 `Op = CounterOp.Set, Delta = NumExpr.Ctr(_lex.Counter("max_pp"))` |
| **E32\_比较无 Of** | 1 | 方案六 (6.1) | 同 E31，`AstEnglishPrinter.PrintNum` 打印 `e.Of` |
| **E18\_空能力** | 1 | 方案一 | 保留 `\n` 分段后，`Fuse: Forestcraft cards` 与 `Draw a card.` 不再粘连 |
| **E30\_区域与数量丢失** | 1 | 方案二 + 方案六 | `TargetParser` 处理 `"in your hand and deck"`；`AstEnglishPrinter.PrintTarget` 在 `CardId` 时同样打印 `Zone` |
| **E29\_能力未合并** | 1 | 方案一 | 保留 `\n` 分段 + 同段落句号 `.` 归并到同一 `AbilityDef.Body` |
| **E23\_计数器误用** | 1 | 方案六 (6.2.6) | `ActionParser.ParseAdvanceOrDelay`：`ModifyCounterNode` 补上 `Target = target` |