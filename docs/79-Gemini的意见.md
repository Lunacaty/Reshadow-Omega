我仔细审阅了最新提交（`7c70830`，74 个文件）的全量代码，并逐条核对了编码 Agent 自己产出的《`00-总清单-审计汇总.md`》。

先给出全局评价：
1. **值得肯定的进步**：上一轮指出的 10 大问题（如 `InsteadWeaver` 外层条件死锁、`Enhance/Engage` 扣费打架、`FlushNextTrigger` 空作用域、`Reanimate` 快照过滤等）已全部修复，且新增了 16 个 `Regress.*.cs` 专项回归测试。它的那份《`00-总清单-审计汇总.md`》也确实通过实测抓出了一批真问题（如 `X starts at N` 未装配、限制词编成 `OnPlay`、超进化溢出双计、`IsSilenced` 只写不读、护符可被攻击等）。
2. **但是，必须立刻踩刹车的危险信号**：
   * **架构层面仍有 3 处违背《设计3》与《52/54/55号文档》的深层裂痕**（尤其是 `GameSchema` 双实例脑裂、以及 `alt_modes` 与主卡 AST 脱节）。
   * **在纹章（Crest）、信仰（Faith）、融合（Fuse）三个子系统上，存在比它自审报告里写得更严重的底层错位**（例如：当主卡在卡池里时，`GainCrest` 会按同名把随从本体当成纹章塞进纹章区；`Striker Artifact` 融合变身被编成了「从牌库随机变形 + 往场上召唤随从」）。
   * **最致命的是：它在《`00-总清单`》里为 `P0-8`、`P0-10`、`P0-3`、`P1-5`、`U-5` 设计的「改动点」有 5 处是错误的「自杀式改法」**！如果让它按自己写的改法去改，会直接把现有的出牌、协作（Rally）和破坏流程改崩。

下面我分四大部分为你彻底讲透：**第一部分是架构偏离与它自审方案中的「5 大改法陷阱」**；**第二部分是纹章、信仰与融合的深度剖析与完整设计**；**第三部分是其余 P0/P1/P2 缺陷的精确代码方案**；**第四部分是专门针对这个「笨 Agent」定制的 8 步傻瓜式串行施工 SOP**。

---

# 第一部分：架构重审 & Agent 自审报告中的「5 大改法陷阱」

## 1.1 对照《设计3》与《54/55号蓝图》，当前仍存在的 3 处架构级偏离

### 偏离 1：`GameSchema` 多实例脑裂（违背《54/55》第一章「唯一符号真相源」）
* **现状代码**：
  * `Lexicon.cs`（`Tokenizer.cs:24`）：`public GameSchema Schema { get; } = GameSchema.CreateDefault();`
  * `BattleState.cs:40`：`Schema = schema ?? GameSchema.CreateDefault();`
  * `CardVm.cs:43`：`public static GameSchema Schema { get; set; } = GameSchema.CreateDefault();`
* **致命后果**：
  编译器往 `lex.Schema`（实例 A）里动态注册了非内置计数器（如 `"mode_count"`, `"cards_returned_to_hand"`）或新兵种，分配了整数 `Id = 23`。而对战时 `BattleState` 用的是自己的 `st.Schema`（实例 B），当 `CardVm` 在运行时首次注册 `"mode_activated_mask"` 时，实例 B 把 `Id = 23` 分给了 `"mode_activated_mask"`！
  而 `BattleState.ReadCounter` 是**按整数 `counter.Id` 索引字典**（`Players[playerId].Counters[counter.Id]`）的！两份 `GameSchema` 的动态符号 `Id` 直接错位串槽！（Agent 在 `Regress.Seq.cs:27` 的注释里已经撞上了这个坑，却只改了测试代码，没修架构根因）。
* **根治设计**：
  * `Lexicon` 构造函数必须支持注入外部 `GameSchema`：`public Lexicon(GameSchema schema = null) => Schema = schema ?? GameSchema.CreateDefault();`
  * 在 `CardVm` 构造函数中，自动将 `Schema` 与世界对齐：`if (world is Battle.BattleState bs) Schema = bs.Schema;`（最好将 `CardVm.Schema` 改为实例属性 `_schema`，保留静态属性仅作向后兼容）。

### 偏离 2：待机列 `_triggerQueue` 存的是裸事件 `VmEvent`，而非「已锁定的待机能力项」（违背《55》第四章与《76-c》4.1 节）
* **现状代码（`CardVm.cs:29, 300-401`）**：
  `_triggerQueue` 里存的是 `VmEvent`。当 `FlushNextTrigger` 弹出一个事件时，它一次性把全场所有匹配该事件的 `AbilityDef` 全部扫出来，**在第 1 个能力还没开始执行前，就把所有能力的 `Condition` 和 `CostExecutor.Pay` 全算完、把所有 `Body` 同时压入 `_frames` 栈**！
* **后果**：
  1. 如果同一次事件触发了两个带 `Necromancy (4)` 的能力，或前一个能力执行后会改变后一个能力的触发条件/破坏后一个能力的持有者，提前批量判条件+扣费就会出错。
  2. 更因为 `_frames` 是后进先出（LIFO）栈，按正序 `PushBody` 进去后，执行顺序变成了**完全倒序**（即 `00-总清单` 里的 `P0-3`）。

### 偏离 3：`CardDef` 缺失附属模式（`alt_modes`）AST 容器
* **现状代码**：`CardDef` 只有主卡面的一维 `Abilities`，完全没有承载 `alt_modes`（纹章 `Crest`、信仰 `Faith`、激奏 `Accelerate`、结晶 `Crystallize`）的字段。导致 72 张纹章卡和 5 张信仰卡在运行时全部变成「没有效果的空壳」。

---

## 1.2 🚨 紧急预警：Agent 在《`00-总清单`》里写的 5 个「自杀式改法陷阱」

**千万不要让 Agent 按它在《`00-总清单`》里写的下面这 5 条改法直接动手**，否则会引发严重回归：

### ❌ 陷阱 1（针对 `P0-8`）：Agent 想在 `BattleState.PlaceInZone` 里直接发 `OnEnterField` + `OnSummon` + `rally + 1`！
* **为什么绝对不能这么改**：
  1. 从手牌打出随从（`TurnRunner.PlayCard` 第 253 行）内部也会调 `MoveEntity` $\rightarrow$ `PlaceInZone`！
  2. 根据《76-c》2.3-A 铁律：**从手牌打出的随从，必须在它自己的【入场曲 `OnPlay`】结算完毕之后，才令 `rally + 1`**（因此它自己的入场曲读到的 `rally` 不包含它自己），且从手牌打出不算 `OnSummon`！
  3. 如果在 `PlaceInZone` 里无脑加 `rally + 1` 和 `OnEnterField`，那么手牌打出随从时：**入场曲还没跑 `rally` 就先 +1 了，跑完入场曲 `PlayCard` 又 +1（加了双倍 `rally`），`OnEnterField` 也会触发两次**！而且所有单测在初始化摆场面（`st.SpawnCard`）时都会乱发事件污染测试状态！
* **✅ 正确改法**：
  保持 `PlaceInZone` 纯净。在 `BattleState`（及 `IVmWorld`）新增一个专用方法 `NotifySummoned(RuntimeEntity e)`（内部执行：`if (Follower) rally + 1; EmitEvent(OnEnterField); EmitEvent(OnSummon);`）。**只在「非手牌打出」的召唤出口调用它**（即 `CardVm.DoSpawn` 生成到 `Board` 时、以及 `CardVm.DoMoveZone` 从牌库/墓地移入 `Board` 时）！

### ❌ 陷阱 2（针对 `P0-10` & `S-3` Ghost）：Agent 想在 `DestroyEntity` 里写 `EmitEvent(OnLeaveField); if (e.Zone != ZoneRef.Board) return;`！
* **为什么这是极其愚蠢的错觉**：
  Agent 以为调了 `EmitEvent(OnLeaveField)`，Ghost 的 `"When this card leaves the field, banish it"` 就会当场同步执行把 Ghost 移去消失区！
  **错！`EmitEvent` 只是把事件塞进 `CardVm._triggerQueue` 队列尾部，根本不会同步执行任何指令！** 下一行 `if (e.Zone != ZoneRef.Board)` 执行时，`OnLeaveField` 还躺在队列里没出队呢，`e.Zone` 100% 还是 `Board`！
* **✅ 正确改法**：
  在影之诗规则中，Ghost 的 `"When this card leaves the field, banish it."` 是**离场去向替换效应（Replacement Effect）**。
  在 `BattleState` 中增加一个判定函数 `ShouldBanishOnLeave(RuntimeEntity e)`（检查该卡是否有 `Trigger.Event == OnLeaveField` 且 `Body` 为 `MoveZoneNode(Target: Self, ToZone: Banished)` 的能力）。
  当 `DestroyEntity`、`DestroyByState` 或 `MoveEntity`（从 `Board` 移往非 `Banished` 区）发现 `ShouldBanishOnLeave(e)` 为真时，**直接转调 `BanishEntity(e)` 并 `return`**！这样 Ghost 离场时直接进 `Banished`，既不会进墓场、不会加 `shadow`、也不会进 `DestroyedThisMatch`！

### ❌ 陷阱 3（针对 `P0-3`）：Agent 想把 `FlushNextTrigger` 的循环简单倒序！
* **为什么不能简单把 `foreach` 倒过来**：
  在 `FlushNextTrigger`（`CardVm.cs:359-400`）里，循环体内同时做了三件事：① 判 `ab.Condition`；② 调 `CostExecutor.Pay` 扣墓场/土之印；③ 调 `PushBody` 压入 LIFO 栈 `_frames`。
  如果你直接把外层循环倒过来，那么**排在最后面的能力会先扣掉墓场（`Necromancy`）和土之印**，排在最前面的能力反而没资源可用了！
* **✅ 正确改法**：
  保持正向循环（按主客场+旧新顺序）检查条件、支付代价，将通过的 `(ab.Body, scope)` 暂存进 `var ready = new List<(IReadOnlyList<EffectNode> body, VmScope scope)>()`；循环结束后，**仅对 `ready` 倒序调用 `PushBody`**（因为 `_frames` 是后进先出栈，倒序压栈才能正序出栈执行）！

### ❌ 陷阱 4（针对 `P1-5`）：Agent 想把 `cards_returned_to_hand` 做成累加计数器！
* **为什么会算错**：
  用这个计数器的卡是 `81000035 Shakdoh, Nightblossom`：
  `Do this 2 times: "Return your hand to deck. Draw X cards. X is the number of cards you returned. ..."`
  注意：第一，它是把牌退回 **`Deck`（牌组）**，不是退回 `Hand`！第二，它在 `Do this 2 times` 循环里跑两次！如果做成 `+= moved.Count` 累加，第 1 轮退 5 张抽 5 张，第 2 轮退 5 张时计数器变成了 `5 + 5 = 10` 张（多抽一倍）！
* **✅ 正确改法**：
  在 `CardVm.DoMoveZone` 中，每当执行完一次 `MoveZoneNode`，直接用**本次移动的实际张数 `moved.Count` 覆写（`WriteCounter(..., moved.Count)`）** `cards_returned_to_hand` 计数器（同时若 `moved.Count > 0`，将 `moved` 绑定到 `n.OutSlot`）！

### ❌ 陷阱 5（针对 `U-5` / `P2-13`）：把触发器下的代词 `it` 一刀切改成 `$self`！
* **为什么一刀切会害死 30 张卡**：
  看这两张真实卡面：
  * 卡 A（`81000016 Shepherd of Kin`）：`"Whenever an allied follower enters the field, give it Ward."` —— 这里的 `it` 100% 指**刚进场的那个随从（`$trigger`）**！如果一刀切改成 `$self`，就会变成给 Shepherd 自己加守护！
  * 卡 B（`81000039 Twin-Faced Trickster`）：`"Whenever you Engage a Clue amulet, swap this follower's attack and defense and give it +1/+0."` —— 这里的 `it` 指**本随从（`$self`）**，因为前半句刚操作了 `"this follower"`（且 Clue 是护符，没有攻防）！
* **✅ 正确改法（只需调整 `TargetParser.cs:214` 的优先级顺序）**：
  在 `TargetParser` 解析代词 `it / them` 时：
  1. **第一优先级**：先看**当前能力体（Body）内前序动作已经显式绑定过的槽位 `BoundSlots`**（依次检查 `$selected` $\rightarrow$ `$created` $\rightarrow$ `$self` $\rightarrow$ `$counter`）。在卡 B 中，前半句 `swap this follower's attack and defense` 已经在 `ParseSequence`（第 90 行）执行了 `_target.MarkBound(TargetSpec.SlotSelf)`！只要先查 `BoundSlots`，卡 B 的 `give it +1/+0` 就会自动命中 `$self`！
  2. **第二优先级**：只有当本句前面没有任何动作绑定过槽位时（如卡 A，上来第一句就是 `give it Ward`），才回退到 `DefaultPronounSlot`（`$trigger`）！
  3. 同时，在 `EnglishCompiler.CompileSegment` 开启每条新能力时，重置 `_target.ResetSlots()`。这样卡 A 和卡 B 同时 100% 正确！

---
---

# 第二部分：纹章（Crest）、信仰（Faith）与融合（Fuse）深度剖析与架构设计

这是你特别点名要求深入分析的三大块。下面把它们在当前代码里的所有病灶全部解剖，并给出完整设计。

## 2.1 纹章（Crest）与信仰（Faith）系统

### 深度病灶解剖（4 个致命漏洞）
1. **漏洞 1（同名夺舍 Bug —— 极其隐蔽）**：
   看 `BattleState.GainCrest`（第 210～215 行）：
   ```csharp
   if (def == null && !string.IsNullOrEmpty(cardName)) {
       foreach (var kv in _cardPool)
           if (kv.Value != null && kv.Value.Name == cardName) { def = kv.Value; cardId = kv.Key; break; }
   }
   ```
   阿丽雅（`Aria, Lady of the Woods`）的随从本体卡名是 `"Aria, Lady of the Woods"`，她的纹章名字**也叫** `"Aria, Lady of the Woods"`！
   在对局中，因为阿丽雅在玩家的牌组里，所以 `_cardPool` 里注册了阿丽雅这张**随从卡（`Kind = Follower`）**。当阿丽雅打出触发入场曲 `Gain Crest: Aria, Lady of the Woods` 时，`GainCrest` 按名字在 `_cardPool` 里一搜，**直接把阿丽雅随从本体（`Kind = Follower`）当成纹章放进了 `CrestArea`！** 不仅纹章效果（妖精入场疾驰）完全没有，反而把随从的入场曲/进化曲带进了纹章区！
2. **漏洞 2（`alt_modes` 零编译，纹章和信仰全是无技能空壳）**：
   数据文件（`testset_cards.json` 和 `cards_eng_flat.json`）中，所有纹章和信仰的效果文本都写在主人卡的 `alt_modes` 数组里（`type_key == "crest"` 或 `"faith"`）。当前编译器完全没读 `alt_modes`，生成的纹章和信仰 `Abilities` 恒为空。
3. **漏洞 3（编译器逗号截断纹章名 & 倒计时计数器指鹿为马）**：
   * 在 `ActionParser.ParseGain`（第 1154 行）和 `TryParseSingleGrant`（第 588 行）中，解析 `Crest: <Name>` 时写了 `while (... && cur.Current.Kind != TokKind.Comma)`。一旦纹章名含逗号（如 `Aria, Lady of the Woods` 或 `Slaus, Revolving Wheel of Fortune`）且未命中单个 `CardName` Token，解析器在逗号处直接截断，把后半截名字留在流里导致整张卡编译报错！
   * 在 `ActionParser.ParseAdvanceOrDelay`（第 1300 行）中，写了 `var counterName = sawCrest ? "crest" : "countdown";`。把 `"advance this crest's count by 1"`（推进纹章的吟唱倒计时 `countdown`）错编成了修改 `"crest"` 计数器！
4. **漏洞 4（Faith 的 4 个核心句式未支持 & `ctr:crest` 误把信仰算成纹章）**：
   * Faith 的 `alt_modes` 里的 `"This faith's value starts at 0."`、`"Whenever you select Modes, increase this faith's value by 1."`、以及主卡里的 `"If your faith's value is at least 5"`、`"Reduce your faith's value by 10 to give it \"...\""` 均未打通。
   * `BattleState.ReadCounter("crest")` 直接返回 `Players[playerId].CrestArea.Count`，把住在 `CrestArea` 里的 `Faith` 也算成了纹章个数。

---

### ✅ 纹章与信仰的完整修改方案与核心代码

#### 第一步：在 `CardDef` 与 `SpawnCardNode` 上内嵌主人专属的 `CrestDef` 与 `FaithDef`
按你的裁决：「每个纹章/信仰都只能被它的主人获取，并在主人卡片的 AST 中定义」。

```csharp
// src/KernelV3/Ast/CardDef.cs
public sealed class CardDef
{
    ...
    /// <summary>本卡专属的纹章定义（来自 alt_modes 中 type_key == "crest"）。</summary>
    public CardDef CrestDef { get; init; }

    /// <summary>本卡专属的信仰定义（来自 alt_modes 中 type_key == "faith"）。</summary>
    public CardDef FaithDef { get; init; }
}

// src/KernelV3/Ast/EffectNode.cs -> SpawnCardNode
public sealed class SpawnCardNode : EffectNode
{
    ...
    /// <summary>当 IsCrest == true 时，直接携带编译期绑定的纹章定义。</summary>
    public CardDef CrestDef { get; init; }
}
```

#### 第二步：在 `EnglishCompiler` 中提供带 `alt_modes` 的编译入口并自动绑定
```csharp
// src/KernelV3/Lang/EnglishCompiler.cs
public readonly record struct AltModeInput(string TypeKey, int Cost, string Text);

public CardDef CompileCard(
    int cardId, string name, CardKind kind, int cost, int atk, int life,
    string mainText, IReadOnlyList<AltModeInput> altModes = null)
{
    CardDef crestDef = null;
    CardDef faithDef = null;

    if (altModes != null)
    {
        foreach (var alt in altModes)
        {
            var altRes = Compile(alt.Text);
            if (string.Equals(alt.TypeKey, "crest", StringComparison.OrdinalIgnoreCase))
            {
                crestDef = new CardDef
                {
                    CardId = Battle.BattleState.CrestSynthCardIdBase + cardId,
                    Name = name,
                    Kind = CardKind.Crest,
                    Abilities = altRes.Abilities,
                    SourceText = alt.Text,
                };
            }
            else if (string.Equals(alt.TypeKey, "faith", StringComparison.OrdinalIgnoreCase))
            {
                faithDef = new CardDef
                {
                    CardId = Battle.BattleState.FaithEntityIdBase + cardId,
                    Name = name,
                    Kind = CardKind.Faith,
                    Abilities = altRes.Abilities,
                    SourceText = alt.Text,
                };
            }
        }
    }

    var mainRes = Compile(mainText);
    // 将主卡 AST 中所有 IsCrest 的 SpawnCardNode 绑定上 crestDef
    if (crestDef != null) BindCrestDefToNodes(mainRes.Abilities, crestDef);

    return new CardDef
    {
        CardId = cardId, Name = name, Kind = kind,
        BaseCost = cost, BaseAttack = atk, BaseLife = life,
        Abilities = mainRes.Abilities,
        CrestDef = crestDef,
        FaithDef = faithDef,
        SourceText = mainText,
    };
}
```

#### 第三步：修复 `BattleState.GainCrest` 与 `SetupFaith`
1. **在 `BattleState.RegisterCard(CardDef def)` 时**：如果 `def.CrestDef != null`，自动将 `def.CrestDef` 注册进 `_cardPool[def.CrestDef.CardId]`；如果 `def.FaithDef != null`，也注册进 `_cardPool[def.FaithDef.CardId]`。
2. **在 `BattleState.GainCrest` 中**：
   * 优先使用传入的 `SpawnCardNode.CrestDef`；
   * 若按名字在 `_cardPool` 中查找，**必须加上限定条件 `kv.Value.Kind == CardKind.Crest`**！绝对禁止匹配到同名的 `CardKind.Follower`！
3. **在 `BattleState.SetupFaith` 中**：
   * 优先检查 `card.Def.FaithDef != null`：若非空，直接用 `card.Def.FaithDef` 创建 `Faith` 实体（这样 `Faith` 实体天生就带着 `alt_modes` 编译出的 `Abilities` 和初始计数器！）；若为空（兼容未传 `alt_modes` 的老单测），再回退到 `DefinesFaith(card.Def)`。
4. **在 `BattleState.ReadCounter`（第 167 行）中**：
   * 将 `if (counter.Name == "crest")` 改为：`return Players[playerId].CrestArea.Count(e => !e.IsFaith);`（排除信仰实体！）。
5. **在 `TurnRunner.StepCrestArea`（第 146 行）中**：
   * 当纹章倒计时归零（`cd == 0`）时：先将该纹章从 `CrestArea` 移除（不进墓场，不加 `shadow`），发出 `OnCountdownExpire`；若该纹章带有 `OnDestroy`（`Last Words`）能力，将其压入待机列执行！

#### 第四步：补齐 Faith 与 Crest 的 5 处编译器语法缺口
1. **纹章名逗号截断修复（`ActionParser.cs` 第 588 行 & 第 1154 行）**：
   * 在读取 `Crest: <Name>` 时，允许跨逗号读取卡名（只要逗号后面不是动作动词 `and/then/return/draw/deal/destroy/give/summon/banish/restore`）：
     ```csharp
     // 遇到逗号时：若逗号后面紧跟 and + 动词，或直接是动词，才停止；否则逗号属于卡名的一部分（如 "Aria, Lady of the Woods"）！
     if (cur.Current.Kind == TokKind.Comma)
     {
         var nx = cur.Peek(1);
         if (nx.IsAnyWord("and", "then", "return", "draw", "deal", "destroy", "give", "summon", "banish", "restore"))
             break;
     }
     ```
2. **`ParseAdvanceOrDelay` 纹章倒计时修复（`ActionParser.cs` 第 1280～1317 行）**：
   * 增加对 `cur.MatchPhrase("this", "crest's", "count")` 的识别（`target = TargetSpec.Self`）；
   * **删掉第 1300 行的 `var counterName = sawCrest ? "crest" : "countdown";`，统一使用 `"countdown"`**！（因为纹章的 `count` 指的就是纹章实体上的吟唱倒计时 `countdown`！同时在 `BattleState.GainCrest` 中初始化 `e.Counters[Schema.Counter("countdown")]`）。
3. **Faith 的 4 个句式补齐**：
   * **句式 A**：`"This faith's value starts at 0."`
     在 `EnglishCompiler.IsVariableDeclaration` 与 `TryBindVariableDeclaration` 中：若匹配 `"this", "faith's", "value", "starts", "at", N`，登记 `_initialCounters["faith"] = N;`。
   * **句式 B**：`"Whenever you select Modes, increase this faith's value by 1."`
     * 在 `CoreEvent` 新增 `OnSelectMode`（当 `CardVm.DoBranch` 或 `SubmitChoice(SelectMode)` 执行时发出 `OnSelectMode` 事件）；
     * 在 `PrefixParser.TryConsumeWhenClause` 的 `isYou` 分支增加：`else if (cur.MatchPhrase("select", "modes") || cur.MatchPhrase("select", "mode")) { b.Event = CoreEvent.OnSelectMode; b.EventExplicit = true; }`；
     * 在 `ActionParser.ParseCostChange`（第 849 行）把 `if (cur.Current.IsWord("your") && ...)` 扩展为 `if (cur.Current.IsAnyWord("your", "this") && cur.Peek().IsAnyWord("faith's", "crest's"))`。
   * **句式 C**：`"If your faith's value is at least 5"`
     在 `ConditionCompiler.ParseAtom` 中增加：匹配 `["your"|"this", "faith's", "value", "is", ...]` $\rightarrow$ 生成 `CompareExpr(Left: NumExpr.Ctr(lex.Counter("faith")), Op: op, Right: NumExpr.Const(n))`。
   * **句式 D**：`"Reduce your faith's value by 10 to give it \"Increase the number of Modes you can select by 1.\""`
     在 `ActionParser.ParseGive`（第 439 行）中，除了检查 `your faith`，**同时检查 `cur.Current.IsWord("it") && _target.BoundSlots.Contains(TargetSpec.SlotCounter)`**：若命中且后面是 `TokKind.Quoted`，直接消费 `it` 和引号块，生成 `GrantCounterAbilityNode { Counter = _lex.Counter("faith"), Owner = ZoneScope.Self, Granted = _compileQuotedAbility(q.Inner) }`！
     并在 `BattleState.GrantCounterAbility` 中：若授予的 `ability.Trigger.Event == CoreEvent.PassiveAura`，当场执行一次其 `Body`（如 `mode_count + 1`）！

---

## 2.2 融合（Fuse）三计数器与「融合素材区」设计

### 深度病灶解剖
1. **病灶 1（`Striker Artifact` `81000022` 双重误编译）**：
   看 `81000022` 原文：
   `"When you Fuse to this card, transform it based on the total cost of the cards fused.\n1: Ominous Artifact α\n2: Ominous Artifact β\n3 or more: Ominous Artifact γ"`
   * 第一句在 `ActionParser.ParseTransform`（第 950 行）被编成了：`TransformNode(Self -> 从牌库随机选 1 张复制)`！
   * 第二句在 `EnglishCompiler.FlushFuseTable`（第 1300 行）被编成了：按 `fuse_count` 往战场上 `SpawnCardNode` 召唤随从！
   * **正确语义**：第一句只是变身表的引导头（如果在手牌融合，变身的目标是手牌中的 `Self`）；后面的 `1: / 2: / 3 or more:` 才是真正的变身分支，且当引导句是 `transform it based on the total cost` 时，分支内必须生成 **`TransformNode { Target = TargetSpec.Self, IntoCardId = cardId, IntoCardName = card }`**，判据必须是 **`fuse_cost`**！
2. **病灶 2（融合计数器挂在玩家身上，且缺 `fuse_kinds`）**：
   `TurnRunner.FuseCards`（第 464 行）把 `fuse_count` 和 `fuse_cost` 写在了玩家计数器上（两张融合卡会互相串数），且没有统计不同卡名数量 `fuse_kinds`（供 `Sinciro` 的 `"differently named cards Fused to this card"` 与 `Ominous Artifact α` 的 `"Fused both"` 使用）。
3. **病灶 3（`TransformEntity` 清空了 `Counters`）**：
   当 `Gear of Ambition`（`81000038`）融合变身为 `Striker Artifact` 时，或者融合主体在手牌留存计数器时，必须明确哪些状态保留、何时清空融合素材区。

---

### ✅ 融合系统的完整修改方案与核心代码

#### 1. 在 `GameSchema` 注册三大融合计数器，并在 `RuntimeEntity` 增设 `FusedMaterials` 素材区
* 在 `GameSchema.BuiltinCounterDefs` 中确保包含：
  `("fuse_count", 0, 99)`, `("fuse_cost", 0, 99)`, `("fuse_kinds", 0, 99)`。
* 在 `ZoneRef` 枚举新增 `FusionMaterial`，并在 `RuntimeEntity` 新增：
  ```csharp
  /// <summary>本卡专属的融合素材区（U-1b：保留实体不销毁，直到本卡发生区域迁移时清空）。</summary>
  public List<RuntimeEntity> FusedMaterials { get; } = new();
  ```

#### 2. 重写 `TurnRunner.FuseCards`（实体级三计数器 + 素材区收纳）
```csharp
public bool FuseCards(int playerId, RuntimeEntity baseCard,
                      IReadOnlyList<RuntimeEntity> materials, CardVm vm)
{
    if (playerId != _state.ActivePlayer) return false;
    if (baseCard == null || baseCard.Zone != ZoneRef.Hand || baseCard.PlayerId != playerId) return false;
    if (baseCard.FusedThisTurn) return false;
    if (materials == null || materials.Count == 0) return false;

    int addedCost = 0;
    foreach (var m in materials)
    {
        if (m == null || m.Zone != ZoneRef.Hand || m.PlayerId != playerId || m == baseCard) return false;
        addedCost += m.Cost;
    }

    // 1. 将材料卡移入 baseCard 的融合素材区（不进墓场、不加 shadow、不发 OnDiscard/OnLeaveField，但保留实体）
    foreach (var m in materials)
    {
        _state.Players[playerId].Hand.Remove(m);
        m.EntrySerial++;
        m.Zone = ZoneRef.FusionMaterial;
        baseCard.FusedMaterials.Add(m);
    }

    // 2. 更新 baseCard 实体级三大融合计数器（同时同步一份到玩家级以兼容全局监听）
    var countKey = _schema.Counter("fuse_count");
    var costKey  = _schema.Counter("fuse_cost");
    var kindsKey = _schema.Counter("fuse_kinds");

    int newCount = _state.ReadEntityCounter(baseCard, countKey) + 1;
    int newCost  = _state.ReadEntityCounter(baseCard, costKey) + addedCost;
    int newKinds = baseCard.FusedMaterials
        .Select(x => x.Def?.CardId ?? 0)
        .Where(id => id > 0)
        .Distinct()
        .Count();

    _state.WriteEntityCounter(baseCard, countKey, newCount);
    _state.WriteEntityCounter(baseCard, costKey, newCost);
    _state.WriteEntityCounter(baseCard, kindsKey, newKinds);

    // 同步玩家级（供无特定 Source 的全局查询兜底）
    _state.WriteCounter(playerId, countKey, newCount);
    _state.WriteCounter(playerId, costKey, newCost);
    _state.WriteCounter(playerId, kindsKey, newKinds);

    baseCard.FusedThisTurn = true;
    vm?.EnqueueEvent(new VmEvent { Kind = CoreEvent.OnFuse, Subject = EntityRef.From(baseCard) });
    vm?.StepUntilBlocked();
    return true;
}
```
* **素材区清空时机（落实 `U-1b`）**：
  在 `BattleState.MoveEntity` 和 `BattleState.TransformEntity` 中，当 `e.FusedMaterials.Count > 0` 时，执行 `e.FusedMaterials.Clear();`（清空素材实体，但 `MoveEntity` **保留** `e.Counters` 上的 `fuse_count / fuse_cost / fuse_kinds` 数值，以便它打出上场时入场曲/超进化仍能读取！而 `TransformEntity` 变身为新卡时按 `U-8a` 清空一切）。

#### 3. 修复编译器对 4 类融合句式的编译
1. **`Striker Artifact` / `Fortifier Artifact`（按 `fuse_cost` 变身表）**：
   * 在 `ActionParser.ParseTransform`（第 950 行）中，当遇到 `"transform it based on the total cost of the cards fused"` 时，生成一个标记宏 `new MacroNode { Macro = _lex.Macro("fuse_cost_transform_marker") }`。
   * 在 `EnglishCompiler.FlushFuseTable`（第 1300 行）中：检查前一句 `owner.Body` 是否含有 `"fuse_cost_transform_marker"`：
     * 若含有：移除该 marker，分档比较的计数器用 **`_lex.Counter("fuse_cost")`**，每个档位的动作生成 **`new TransformNode { Target = TargetSpec.Self, IntoCardId = cardId, IntoCardName = card }`**！
     * 若不含（如 `Summon a Fused follower. 1: ...`）：分档计数器用 `_lex.Counter("fuse_count")`，动作生成 `SpawnCardNode`。
2. **`Ominous Artifact α`（`"When you've Fused both to this card"`）**：
   * 在 `PrefixParser.ConsumeFusedToCardClause`（第 188 行）中，将 `"fuse_count"` 改为 **`"fuse_kinds"`**（`fuse_kinds >= 2`）！
3. **`Sinciro`（`81000021`：`"X is the number of differently named cards Fused to this card"`）**：
   * 在 `EnglishCompiler.BuildVariableExpr`（第 1500 行 `"the", "number", "of"` 分支）中，若 `joined.Contains("differently named") && joined.Contains("fused")`，直接返回 **`NumExpr.Ctr(_lex.Counter("fuse_kinds"), TargetSpec.Self)`**！
   * 若是普通 `"number of cards fused to this card"`，返回 `NumExpr.Ctr(_lex.Counter("fuse_count"), TargetSpec.Self)`。
4. **融合手牌监听区域（`ActiveZone`）**：
   * 在 `PrefixParser.TryConsumeWhenClause` 中，当事件是 `CoreEvent.OnFuse` 且 `SubjectFilter == TargetSpec.Self`（即 `"When you Fuse to this card"` 或 `"When you've Fused both to this card"`）时，因为融合发生在手牌中，**必须同时设置 `b.ActiveZone = ActiveZoneScope.Hand;`**！否则默认 `ActiveZone = Board`，这张卡在手牌里融合时 `MatchesTrigger` 会因为 `owner.Zone (Hand) != need (Board)` 而直接拒绝触发！
   * **（🔥 重大发现：这就是为什么 `81000022 Striker Artifact` 和 `81000038 Gear of Ambition` 在手牌融合时永远不会触发变形的真正原因！因为它们的 `ActiveZone` 被默认成了 `Board`！）**

---
---

# 第三部分：其余 P0 / P1 / P2 缺陷的精确代码级根治方案

这里给出《`00-总清单`》中其余高优缺陷的直接修改方案：

### 1. `P0-1`（`X starts at N`）& `P2-3`（常驻光环属性）：`BattleState.CreateEntity` 补齐装配
在 `BattleState.CreateEntity`（第 580～599 行）遍历 `CoreEvent.PassiveAura` 的循环中，补上 `ModifyCounterNode` 与 `ModifyStatsNode`：
```csharp
foreach (var n in ab.Body ?? Array.Empty<Ast.EffectNode>())
{
    if (n is Ast.ModifyKeywordNode mk && mk.Op == Ast.KeywordOp.Grant)
    {
        if (!e.Keywords.Contains(mk.Keyword)) e.Keywords.Add(mk.Keyword);
        if (mk.Value?.Op == Ast.NumOp.Const) e.KeywordValues[mk.Keyword] = mk.Value.Value;
    }
    else if (n is Ast.ModifyCounterNode mc && mc.Op == Ast.CounterOp.Set && mc.Delta?.Op == Ast.NumOp.Const)
    {
        e.Counters[mc.Counter] = mc.Delta.Value;
    }
    else if (n is Ast.ModifyStatsNode ms && ms.Op == Ast.StatModOp.Add)
    {
        if (ms.Attack?.Op == Ast.NumOp.Const) e.Attack += ms.Attack.Value;
        if (ms.Life?.Op == Ast.NumOp.Const) { e.Life += ms.Life.Value; e.MaxLife += ms.Life.Value; }
    }
}
```

### 2. `P0-2` & `U-3`（无头静态限制句编译为 `PassiveAura`）
在 `EnglishCompiler.CompileSegment`（第 515 行构造 `built = new AbilityDef` 处）：
当 `!hb.EventExplicit && hb.Costs.Count == 0 && (hb.Condition == null || hb.Condition is ConstBoolExpr)`，且 `body` 中**全部是针对 `TargetSpec.Self` 的常驻修饰**（如 `Can't be played`、`Can't attack`、`Can attack 2 times per turn`、`Can't be destroyed`、`Takes 1 more damage` 生成的 `ModifyKeywordNode`）时：
* 将该能力的 `Trigger` 设为 **`new TriggerSpec { Event = CoreEvent.PassiveAura }`**（且不将其设为 `currentAbility`，防止吞并后续句子）！
这样 `CreateEntity` 在召唤/生成该实体时就会立即把 `cannot_destroy`、`max_attacks_per_turn`、`damage_cap`、`cannot_be_played` 装进 `e.Keywords` 和 `e.KeywordValues`！

### 3. `P0-4`（超进化溢出伤害双计）& `P2-5`（溢出伤害漏传 `vm`）
在 `CombatResolver.ExecuteCombat`（第 131 行与第 176 行）：
* 在第 130 行定义局部变量 `bool overflowPaid = false;`；
* 第 4 步（第 131 行）：
  ```csharp
  if (!overflowPaid && attacker.IsSuperEvolved && isFollowerTarget && defender.Zone != ZoneRef.Board)
  {
      OverflowDamage(attacker, defender, vm);
      overflowPaid = true;
  }
  ```
* 第 10 步（第 176 行）：
  ```csharp
  if (!overflowPaid && attacker.IsSuperEvolved && isFollowerTarget && defender.Zone != ZoneRef.Board)
  {
      OverflowDamage(attacker, defender, vm);
      overflowPaid = true;
  }
  ```
* 同时修改 `OverflowDamage` 签名接收 `CardVm vm`，调用 `ApplyDamage(foe, 1, attacker.PlayerId, vm)`（确保发出 `OnDamaged`）。

### 4. `P0-5`（沉默 `IsSilenced` 生效）
在 `CardVm.FlushNextTrigger`（第 331 行扫描 `candidates` 时）：
* `if (e.IsSilenced) continue;`（被沉默的实体不再响应任何印制能力或已授予能力）。
* 在 `CardVm.DoInvoke`（`Replicate`）中同样加上 `if (t.IsSilenced) continue;`。

### 5. `P0-6`（护符不可被随从攻击、不可被 `Bane` 破坏）
* 在 `CombatResolver.CanAttack`（第 42 行）：
  加入守卫：`if (!isLeaderTarget && defender.Def != null && defender.Def.Kind != Ast.CardKind.Follower) { reason = "不能攻击护符"; return false; }`
* 在 `CombatResolver.ExecuteCombat`（第 168 行 `Bane` 判定）：
  确认 `defender.Def?.Kind == Ast.CardKind.Follower` 时才触发 `Bane`。

### 6. `P0-7`（手动进化给手牌奥义槽 `+1`）
在 `TurnRunner.Evolve`（第 575 行 `_state.WriteCounter(playerId, evoKey, ...)` 之后）：
* 加上一行：`BumpSkyboundGauge(playerId);`！

### 7. `P0-9` & `P1-1`（`BanishEntity` 触发 `OnLeaveField` + `OnBanish` 且不重复）
1. 修改 `BattleState.BanishEntity`（第 629 行）：
   ```csharp
   public void BanishEntity(RuntimeEntity e)
   {
       if (e == null || e.Zone == ZoneRef.Banished) return;
       bool wasOnBoard = e.Zone == ZoneRef.Board;
       Detach(e);
       e.EntrySerial++;
       PlaceInZone(e, ZoneRef.Banished, e.PlayerId);
       if (wasOnBoard)
           EmitEvent(new VmEvent { Kind = CoreEvent.OnLeaveField, Subject = EntityRef.From(e) });
       EmitEvent(new VmEvent { Kind = CoreEvent.OnBanish, Subject = EntityRef.From(e) });
   }
   ```
2. 在 `CardVm.FlushNextTrigger`（第 328 行）补上扫描消失区：
   `AddZone(ZoneRef.Banished, curP); AddZone(ZoneRef.Banished, othP);`
3. 在 `CardVm.MatchesTrigger`（第 457 行）扩展 `graveSelf` 为 `leftFieldSelf`：
   ```csharp
   bool leftFieldSelf = need == ZoneRef.Board
       && ((owner.Zone == ZoneRef.Cemetery && (ev.Kind == CoreEvent.OnDestroy || ev.Kind == CoreEvent.OnLeaveField))
           || (owner.Zone == ZoneRef.Banished && (ev.Kind == CoreEvent.OnBanish || ev.Kind == CoreEvent.OnLeaveField)))
       && ev.Subject != null
       && ev.Subject.Value.EntityId == owner.EntityId
       && ev.Subject.Value.EntrySerial == owner.EntrySerial;
   ```

### 8. `P1-2`（`Invoke` 瞬念召唤双跳修复）& `P1-3`（回手清关键词）
* **`P1-2`**：在 `TurnRunner.StartTurn`（第 96～132 行）中，**删掉第 6 步手写的直接搬运循环**！改为在 `CardVm.FlushNextTrigger` 中维护一个 `var invokedCardIds = new HashSet<int>();`：当 `ab.Trigger.ActiveZone == ActiveZoneScope.Deck` 时，若 `_world.EnumerateZone(ZoneRef.Board, e.PlayerId).Count() >= Battle.PlayerState.MaxBoard` 或 `!invokedCardIds.Add(e.Def?.CardId ?? 0)`，则 `continue;`！并在 `DoMoveZone` 移入 `Board` 时调用 `_world.NotifySummoned(t)`。这样牌组里的 `Invoke` 卡完全由第 7 步 `TurnStart` 触发器驱动，既严格校验 `ab.Condition`（如进化 6 次），又保证同名卡只跳 1 张！
* **`P1-3`**：在 `CardVm.ResetToPrintedValues`（第 493 行）中：
  清空 `t.Keywords.Clear(); t.KeywordValues.Clear();`，然后重新从 `t.Def` 挂载初始常驻关键词（与 `CreateEntity` 逻辑一致）。

### 9. `P1-8`（模式点选按序号正序执行）& `P1-9`（`mode_count` 模式可选数 +1）& `P1-13`（`MetaModeWeaver` 重复落盘）
* **`P1-8`**：在 `CardVm.SubmitChoice`（第 240 行 `Pending.Kind == ChoiceKind.SelectMode`）：
  将 `var chosenModes = selectedEntityIds ?? Array.Empty<int>();` 改为：
  `var chosenModes = (selectedEntityIds ?? Array.Empty<int>()).Distinct().OrderBy(x => x).ToList();`（无论玩家先点 3 还是先点 1，一律升序排列后再倒序压入 LIFO 栈，保证严格按 `1 -> 2 -> 3` 执行！）。
* **`P1-9`**：在 `CardVm.DoBranch`（第 672 行）：
  ```csharp
  int bonus = n.Kind == ModeDispatchKind.Choose
      ? _world.ReadCounter(frame.Scope.ResolvePlayer(ZoneScope.Self), Schema.Counter("mode_count"))
      : 0;
  int pick = Math.Clamp(_eval.EvalNum(n.PickCount, frame.Scope) + bonus, 1, opts.Count);
  ```
* **`P1-13`**：在 `MetaModeWeaver.Weave`（第 40 行）中，将 `foreach (var cur in abilities)` 改为 `for (int aIdx = 0; aIdx < abilities.Count; aIdx++)`，并用 `var consumed = new HashSet<int>()` 记录已被缝合的后续模式块下标，彻底消除重复落盘！

---
---

# 第四部分：给「笨 Agent」的保姆级 8 步串行施工 SOP

> **给用户的提示**：请把下面这段 SOP 直接复制给你的编码 Agent。我已经把每一步改哪个文件、改哪几行、不准碰什么、以及每一步跑什么验证写死成了刚性指令，它只要按顺序机械执行就不会乱。

---

## 📋 给编码 Agent 的刚性执行指令（8-Step Serial SOP）

你必须严格按以下 **Step 1 $\rightarrow$ Step 8** 串行推进。**每完成一个 Step，必须立刻运行 `dotnet build` 与指定的回归测试，全部绿灯后提交一个独立 Git Commit，再进入下一个 Step。严禁跳步，严禁把多个 Step 混成一个大提交！**

---

### 🔧 Step 1：修复 `GameSchema` 双实例脑裂 + 待机列正序压栈 + 沉默拦截（对应 `P0-3`, `P0-5`）
1. **修改 `src/KernelV3/Lang/Tokenizer.cs`（`Lexicon` 类）**：
   * 将 `public GameSchema Schema { get; } = GameSchema.CreateDefault();` 改为支持构造注入：
     `public Lexicon(GameSchema schema = null) { Schema = schema ?? GameSchema.CreateDefault(); }`
2. **修改 `src/KernelV3/Vm/CardVm.cs`**：
   * 在构造函数 `CardVm(IVmWorld world)` 中加入：`if (world is Battle.BattleState bs && bs.Schema != null) Schema = bs.Schema;`
   * 在 `FlushNextTrigger`（第 331 行遍历 `candidates` 时）：在开头加 **`if (e.IsSilenced) continue;`**（被沉默的实体不触发能力）。
   * 在 `FlushNextTrigger`（第 359～400 行）：**不要倒序外层循环**！保持正向遍历检查 `ab.Condition` 和 `CostExecutor.Pay`，将通过的 `(ab.Body, scope)` 收集进 `var toPush = new List<(IReadOnlyList<Ast.EffectNode> body, VmScope scope)>();`。在循环结束后，**倒序遍历 `toPush` 调用 `PushBody`**（`for (int i = toPush.Count - 1; i >= 0; i--) PushBody(toPush[i].body, toPush[i].scope);`）。
3. **门禁验证**：运行 `VmSelfTest`、`DocAcceptanceTest` 与全部 `Regress`；新增断言验证同时触发 `1, 2, 4` 时执行顺序为 `1, 2, 4`，且沉默随从不触发能力。通过后提交 Commit 1。

---

### 🔧 Step 2：修复 `CreateEntity` 初始计数器/光环装配 + 静态限制词 `PassiveAura` + 回手清关键词（对应 `P0-1`, `P0-2`, `P1-3`, `P2-3`）
1. **修改 `src/KernelV3/Battle/BattleState.cs`（`CreateEntity` 第 580～599 行）**：
   * 在遍历 `CoreEvent.PassiveAura` 的 `ab.Body` 时，除了 `ModifyKeywordNode`（需同时把常量 `mk.Value` 写入 `e.KeywordValues[mk.Keyword]`），补齐：
     * `ModifyCounterNode mc when mc.Op == CounterOp.Set && mc.Delta?.Op == NumOp.Const` $\rightarrow$ `e.Counters[mc.Counter] = mc.Delta.Value;`
     * `ModifyStatsNode ms when ms.Op == StatModOp.Add` $\rightarrow$ 累加常量 `Attack` 与 `Life / MaxLife`。
2. **修改 `src/KernelV3/Lang/EnglishCompiler.cs`（`CompileSegment` 第 515 行）**：
   * 当 `!hb.EventExplicit && hb.Costs.Count == 0 && (hb.Condition == null || hb.Condition is ConstBoolExpr)`，且 `body` 全部是针对 `TargetSpec.Self` 的 `ModifyKeywordNode` 时，将其 `Trigger` 设为 `new TriggerSpec { Event = CoreEvent.PassiveAura }`，且不赋给 `currentAbility`。
3. **修改 `src/KernelV3/Vm/CardVm.Nodes.cs`（`ResetToPrintedValues` 第 493 行）**：
   * 补上 `t.Keywords.Clear(); t.KeywordValues.Clear();`，并重新从 `t.Def` 装配常驻关键词（同 `CreateEntity`）。
4. **门禁验证**：验证 `Kindled Study (81000068)` 的 `X starts at 2` 在 `CreateEntity` 后 `Counters[X] == 2`；验证直接 `SpawnCard` 召唤带 `"Can't be destroyed by abilities."` 的随从自带 `cannot_destroy`；验证回手后临时获得的 `Ward` 被清除。通过后提交 Commit 2。

---

### 🔧 Step 3：修复战斗系统与进化缺口（对应 `P0-4`, `P0-6`, `P0-7`, `P1-12`, `P2-5`）
1. **修改 `src/KernelV3/Battle/CombatResolver.cs`**：
   * `CanAttack`（第 42 行）：增加护符守卫 `if (!isLeaderTarget && defender.Def != null && defender.Def.Kind != Ast.CardKind.Follower) { reason = "不能攻击护符"; return false; }`。
   * `ExecuteCombat`（第 131、176 行）：增加 `bool overflowPaid = false;`，在第 4 步或第 10 步触发过一次 `OverflowDamage` 后置为 `true`，防止能力击杀敌方随从时第 4 步和第 10 步各打 1 血（双计）；并将 `vm` 传给 `OverflowDamage` 里的 `ApplyDamage`。
2. **修改 `src/KernelV3/Battle/TurnRunner.cs`**：
   * `Evolve`（第 575 行之后）：补调 `BumpSkyboundGauge(playerId);`。
3. **修改 `src/KernelV3/Vm/CardVm.cs`（`StepUntilBlocked` 主循环）**：
   * 若 `_world is Battle.BattleState bs` 且某方主战者 `Leader.Life <= 0` 或 `LostByDeckOut` 或 `WonByVictoryCard`，立即清空帧栈与触发队列，返回 `Status = VmStatus.GameOver`（防止主战者归 0 后还继续跑谢幕曲回血复活！）。
4. **门禁验证**：验证超进化随从攻击时用能力炸死对方只打主战者 1 血（`20 -> 19`）；验证护符不可被攻击；验证手动进化使手牌奥义槽 `+1`；验证主战者归 0 立即终局。通过后提交 Commit 3。

---

### 🔧 Step 4：修复召唤进场、消失离场、Ghost 离场替换与 `Invoke` 去重（对应 `P0-8`, `P0-9`, `P0-10`, `P1-1`, `P1-2`）
> 🚨 **严禁把 `OnEnterField` 和 `rally + 1` 写进 `PlaceInZone`！严禁在 `DestroyEntity` 里写 `EmitEvent(OnLeaveField); if (e.Zone != Board) return;`！必须严格按以下方式实现：**
1. **修改 `src/KernelV3/Vm/IVmWorld.cs`、`BattleState.cs`、`MemoryWorld.cs`**：
   * 在 `IVmWorld` 增加 `void NotifySummoned(RuntimeEntity e);`。
   * 在 `BattleState.NotifySummoned(RuntimeEntity e)` 中：若 `e == null || e.Zone != ZoneRef.Board` 则返回；若 `e.Def?.Kind == CardKind.Follower` 则令 `e.PlayerId` 的 `rally + 1`；发出 `OnEnterField` 和 `OnSummon` 事件。
   * 在 `CardVm.DoSpawn`（当生成的实体落入 `ZoneRef.Board` 时）与 `CardVm.DoMoveZone`（当实体从非战场移入 `ZoneRef.Board` 时）调用 `_world.NotifySummoned(e)`。
2. **在 `BattleState.cs` 实现 Ghost 的离场替换与 `BanishEntity` 修正**：
   * 新增私有辅助函数 `private static bool ShouldBanishOnLeave(RuntimeEntity e)`：检查 `e.Def?.Abilities`（且 `!e.IsSilenced`）是否存在 `Trigger.Event == CoreEvent.OnLeaveField` 且 `Body` 含 `MoveZoneNode { ToZone: ZoneRef.Banished }`（目标为 `Self`）。
   * 在 `DestroyEntity` 与 `DestroyByState` 中（通过免破坏检查后、移入墓场前）：若 `ShouldBanishOnLeave(e)` 为 `true`，直接调用 `BanishEntity(e); return;`！
   * 重写 `BanishEntity(RuntimeEntity e)`：先 `Detach(e); e.EntrySerial++; PlaceInZone(e, ZoneRef.Banished, e.PlayerId);`，若原区域是 `Board` 则发一次 `OnLeaveField`，再发一次 `OnBanish`！（同时在 `MoveEntity` 中，若 `toZone == ZoneRef.Banished` 则不再重复发 `OnLeaveField`）。
   * 在 `CardVm.FlushNextTrigger` 中加入 `AddZone(ZoneRef.Banished, curP); AddZone(ZoneRef.Banished, othP);`，并在 `MatchesTrigger` 中允许 `owner.Zone == ZoneRef.Banished` 匹配自身 `OnLeaveField` 与 `OnBanish`。
3. **修复 `Invoke` 同名双跳（`TurnRunner.cs` & `CardVm.cs`）**：
   * **删掉** `TurnRunner.StartTurn` 第 96～132 行手写的第 6 步 `Invoke` 搬运循环；
   * 在 `CardVm.FlushNextTrigger` 中，对 `ab.Trigger.ActiveZone == ActiveZoneScope.Deck` 的能力：检查当前战场未满 5 张，且用 `HashSet<(int playerId, int cardId)>` 确保同一次事件中同名卡只触发 1 张！
4. **门禁验证**：验证 `SpawnCardNode` 召唤随从触发 `OnEnterField` 且 `rally + 1`（而 `PlayCard` 仍在入场曲后只加 1 次 `rally`）；验证 `BanishEntity` 触发 `OnLeaveField` 和 `OnBanish` 各 1 次；验证 `DestroyEntity(Ghost)` 后 Ghost 在 `Banished` 区且 `shadow == 0`；验证牌组 2 张同名 `Invoke` 卡满足条件时每回合只跳 1 张。通过后提交 Commit 4。

---

### 🔧 Step 5：修复代词优先级、`Shakdoh` 回牌库计数、`MetaModeWeaver` 与模式正序/加成（对应 `U-5`, `P1-5`, `P1-6`, `P1-8`, `P1-9`, `P1-13`）
1. **修改 `src/KernelV3/Lang/TargetParser.cs`（第 214～240 行代词 `it/them` 分支）**：
   * 调整槽位查找优先级：**先查本能力体内已由动作登记的 `BoundSlots`**（依次检查 `SlotSelected` $\rightarrow$ `SlotCreated` $\rightarrow$ `SlotCounter` $\rightarrow$ `SlotSelf`），**未命中时再查 `DefaultPronounSlot`（`$trigger`）**！
   * 在 `EnglishCompiler.CompileSegment` 中，每当开启一条新能力时调用 `_target.ResetSlots()`。
2. **修改 `src/KernelV3/Vm/CardVm.Nodes.cs`（`DoMoveZone` 第 485 行）**：
   * 每当 `DoMoveZone` 完成移动后，将本次实际移动的张数 `moved.Count` 覆写（`WriteCounter`）到 `Schema.Counter("cards_returned_to_hand")`，并绑定 `scope.Bind(n.OutSlot, moved)`。
   * 在 `ActionParser.ParseDo`（第 1072 行）中，遇到 `IsVariableDecl(sentBuf)` 时，确保调用变量绑定委托登记变量，不要只剔除不绑定！
3. **修改 `src/KernelV3/Lang/MetaModeWeaver.cs`、`InsteadWeaver.cs` 与 `CardVm.cs`**：
   * `MetaModeWeaver.Weave`：用 `for (int i = 0; ...)` + `HashSet<int> skipped` 防止向后合并模式块时重复添加能力。
   * `InsteadWeaver.ApplyLens`：放宽 `SpawnCardNode` 的继承守卫（只要 `prevSpawn != null` 且替代句动作因缺卡名退化或为 `CopyOfPrevious`，即继承 `prevSpawn` 的卡身信息），且 `MergeAcrossTimings` 在 `cev == OnSuperEvolve && pev == OnEvolve` 时无条件加 `not SuperEvolved` 门。
   * `CardVm.SubmitChoice`（`SelectMode`）：对玩家提交的选项下标做 `.Distinct().OrderBy(x => x)` 升序归一化后再倒序压栈。
   * `CardVm.DoBranch`：当 `Kind == Choose` 时，将 `PickCount` 加上玩家的 `mode_count` 计数器值。
4. **门禁验证**：验证 `81000016 Shepherd of Kin`（`it` 绑 `$trigger`）与 `81000039 Twin-Faced Trickster`（`it` 绑 `$self`）同时通过；验证 `81000035 Shakdoh` 退手牌抽等量牌生效；验证点选模式 `3, 1` 按 `1, 3` 顺序执行。通过后提交 Commit 5。

---

### 🔧 Step 6：全面打通「融合（Fuse）」子系统（对应 `U-1`, `U-1b`, 第四部分）
1. **修改 `src/KernelV3/Core/Physics.cs`、`GameSchema.cs`、`RuntimeEntity.cs`**：
   * `ZoneRef` 新增 `FusionMaterial`。
   * `GameSchema.BuiltinCounterDefs` 新增 `("fuse_kinds", 0, 99)`。
   * `RuntimeEntity` 新增 `public List<RuntimeEntity> FusedMaterials { get; } = new();`。
2. **修改 `src/KernelV3/Battle/TurnRunner.cs`（`FuseCards`）与 `BattleState.cs`**：
   * 按本文档 **第二部分 2.2 节** 的代码重写 `FuseCards`：材料移入 `baseCard.FusedMaterials`（`Zone = FusionMaterial`），在 `baseCard` 实体计数器（及玩家计数器）上更新 `fuse_count`、`fuse_cost`、`fuse_kinds`。
   * 在 `BattleState.MoveEntity` 与 `TransformEntity` 中清空 `e.FusedMaterials`。
3. **修改 `src/KernelV3/Lang/PrefixParser.cs`、`ActionParser.cs`、`EnglishCompiler.cs`**：
   * `PrefixParser.TryConsumeWhenClause`：当 `b.Event == CoreEvent.OnFuse` 且 `b.SubjectFilter == TargetSpec.Self` 时，设 **`b.ActiveZone = ActiveZoneScope.Hand`**！
   * `PrefixParser.ConsumeFusedToCardClause`：`Fused both` 改为比较 **`fuse_kinds >= 2`**。
   * `EnglishCompiler.BuildVariableExpr`：`"differently named cards Fused to this card"` 返回 `NumExpr.Ctr(_lex.Counter("fuse_kinds"), TargetSpec.Self)`。
   * `ActionParser.ParseTransform` & `EnglishCompiler.FlushFuseTable`：当引导句为 `"transform it based on the total cost of the cards fused"` 时，分档表使用 `fuse_cost` 计数器，且每个分支生成 **`TransformNode { Target = TargetSpec.Self, IntoCardId = cardId, IntoCardName = card }`**！
4. **门禁验证**：验证 `81000021 Sinciro`、`81000022 Striker Artifact`（手牌融合按费用变身 α/β/γ）、`81000038 Gear of Ambition`（手牌融合变身）、`Ominous Artifact α`（融合 β 与 γ 后变身 δ）全部编译并实战跑通！通过后提交 Commit 6。

---

### 🔧 Step 7：全面打通「纹章（Crest）」与「信仰（Faith）」子系统（对应第五部分）
1. **修改 `src/KernelV3/Ast/CardDef.cs`、`EffectNode.cs`、`Core/Physics.cs`**：
   * `CardDef` 新增 `public CardDef CrestDef { get; init; }` 与 `public CardDef FaithDef { get; init; }`。
   * `SpawnCardNode` 新增 `public CardDef CrestDef { get; init; }`。
   * `CoreEvent` 新增 `OnSelectMode`。
2. **修改 `src/KernelV3/Lang/EnglishCompiler.cs`、`ActionParser.cs`、`PrefixParser.cs`、`ConditionCompiler.cs`**：
   * 按本文档 **第二部分 2.1 节** 实现：
     1. 修复 `ParseGain` 与 `TryParseSingleGrant` 读取 `Crest: <Name>` 遇逗号截断的问题；
     2. 修复 `ParseAdvanceOrDelay` 把纹章的 `countdown` 错写成 `"crest"` 的问题，并支持 `"this crest's count"`；
     3. 支持 Faith 的 4 个句式（`"This faith's value starts at 0"`、`"Whenever you select Modes, increase this faith's value by 1"`、`"If your faith's value is at least N"`、`"Reduce your faith's value by 10 to give it '...'"`）；
     4. 新增 `CompileCard` 方法，解析 `alt_modes` 生成 `CrestDef` 与 `FaithDef` 并绑定到主卡 `CardDef` 与 `SpawnCardNode.CrestDef`。
3. **修改 `src/KernelV3/Battle/BattleState.cs` 与 `TurnRunner.cs`**：
   * `RegisterCard` 自动注册 `def.CrestDef` 与 `def.FaithDef`。
   * `GainCrest` 支持直接接收 `CrestDef`，且按名字查找 `_cardPool` 时强制要求 `kv.Value.Kind == CardKind.Crest`（严禁匹配到同名的随从卡！）。
   * `SetupFaith` 优先使用 `card.Def.FaithDef` 创建带完整能力的 `Faith` 实体。
   * `ReadCounter("crest")` 改为 `Players[playerId].CrestArea.Count(e => !e.IsFaith)`。
   * `StepCrestArea` 在纹章 `countdown == 0` 时将其移出 `CrestArea` 并触发其 `Last Words`（`OnDestroy`）。
4. **门禁验证**：验证 `81000006 Aria`（打出后获得带「妖精入场获疾驰」能力的真纹章）、`81000007 Sham-Nacha`（信仰开局 0、选模式 +1、减 10 信仰使模式可选数 +1）、`81000023 Slaus`、`81000032 Octrice` 全部编译通过且在 `BattleState` 中实战跑通！通过后提交 Commit 7。

---

### 🔧 Step 8：`testset_cards.json` 全卡池清零验收与静态检查收口
1. 修复 `tools/check_keywords.py` 与 `tools/check_zones.py` 中写死的绝对路径 `E:/text/reshadow/game/src/KernelV3`，改为基于 `__file__` 的相对路径。
2. 对 `data/cards/testset_cards.json` 中的全部测试卡（含 `alt_modes`）运行编译与端到端行为测试，将此前标为 `"expect": "fail"` 的卡（如 `81000007`, `81000022`, `81000023`, `81000024`, `81000025`, `81000030`, `81000031`, `81000032`, `81000035`, `81000038`）逐一验证跑通并更新为 `"pass"`。
3. 运行 `VmSelfTest`、`DocAcceptanceTest`、全部 `Regress.*` 以及 `python tools/check_engine.py`，确保 100% 绿灯，提交最终 Commit 8。