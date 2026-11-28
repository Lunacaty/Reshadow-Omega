# 55 · Reshadow V3 重写总纲：全部现状、全部问题、全部待决策

> 更新：2026-10-30
> 用途：给 Gemini 的**完整信息包**。看完这份 + 52 号，即可独立判断 V3 怎么设计。

---

## 零、已确认的三个战略决策

| # | 决策 | 影响 |
|---|---|---|
| 1 | **全新 V3，不做局部手术** | 现有 12583 行可丢弃，不必背兼容包袱 |
| 2 | **要极致自由度**：玩家可 DIY 兵种 / 资源 / 关键词 | AST 必须引入符号注册表，`enum` 不够 |
| 3 | **局域网起步，但要为服务器联机留路** | `ExecFrame` / `Pending` 必须完全可序列化 |

---

## 一、项目是什么

Shadowverse: Worlds Beyond 粉丝引擎，核心诉求：

> **让玩家用脚本语言 / Scratch 积木 / 表单 UI 三种方式自己造卡，三者产出同一份 AST。**

---

## 二、现有代码的真实状态

### 2.1 规模

| 模块 | 行数 | 文件 |
|---|---:|---|
| AST | ~1200 | `Ast/*.cs`（Verb / Timing / Predicate / ValueExpr / ActionNodes…） |
| 战斗层 | 2885 | `Battle/*.cs`（8 个文件） |
| 英文编译器 | 3606 | `English/Compiler/*.cs`（16 个文件） |
| 旧英文层（待删） | ~2700 | `English/*.cs`（EnglishGrammar / EnglishMapper） |
| **合计** | **12583** | |

### 2.2 AST 的真实字段

```csharp
public sealed class Ability
{
    public IReadOnlyList<Timing> Timings { get; init; }   // 85 个枚举值
    public Predicate Condition { get; init; }
    public IReadOnlyList<Preprocess> Costs { get; init; }
    public IReadOnlyList<ActionNode> Body { get; init; }
}
```

### 2.3 Verb 枚举：93 个，但实际只用 9 个

**完整 93 个（从 SV1 直接继承）：**

```
None, DamageModifier, DamageCut, Drain, AttackByLife, AttackCount, Reflection,
HealModifier, Powerup, PowerDown, BpModifier, PowerModifier, GenericValueModifier,
Banish, RemoveByBanish, RemoveByDestroy, Discard, ReturnCard, UpdateDeck,
Draw, TokenDraw, TokenDrawModifier, SpecialTokenDraw, SummonCard, SummonToken,
ChangeCemetery, ClearDestroyedAndDiscardedCardList, ClearSummonedCardList,
CantEvolution, Metamorphose, Transform, FusionMetamorphose, EvolveToOther,
ForceSkillTarget, AttractSkillTarget, Select, Choice, RandomArray,
NoDuplicationRandomArray, RandomAttack, Rush, Quick, Sneak, Shield, Untouchable,
Independent, Indestructible, Killer, IgnoreGuard, NotBeAttacked, NotBeDebuffed,
NotDecreasePp, CantAttack, CantPlay, CantSummon, Unite, CanPlaySelf,
PpModifier, PpFixedUse, PossessEpModifier, ConsumeEpModifier, TurnStartFixedPp,
ChantCountChange, ChangeRallyCount, ChangeUnionBurstCount, ChangeSkyboundArtCount,
ChangeSuperSkyboundArtCount, ChangeWhiteRitualStack, StackWhiteRitual,
PlayCountChange, NotAttachedResidentChantCountChange, ForceBerserk, ForceAvarice,
ForceWrath, RepeatSkill, LoopSkill, CopySkill, RobSkill, InvokeSkill, AttachSkill,
InvokeEmote, InvokeVoice, SpecialLose, ShortageDeckWin, CantActivateShortageDeckWin,
CantActivateFanfare, ExtraTurn, Lose, LifeZeroActivateLeonSkill, Fusion,
GetOn, GetOff, ChangeAffiliation
```

**实际用到的只有 9 个：**

```
CostChange, Damage, Draw, Heal, HealModifier, PowerDown, PowerModifier, Powerup
```

**ActionNode 只有 16 个子类：**

```
BuffAction, CostChangeAction, CounterAction, DamageAction, DrawAction,
EvolveAction, HealAction, InvokeSkillAction, KeywordAction, ModifyAction,
PlainAction, SelectModesAction, TransformAction, WrappedAction, ZoneMoveAction,
IfNode / RepeatNode / ChooseNode / SequenceNode（控制流）
```

### 2.4 Timing 枚举：85 个，实际用到 60 个

实际用到的：

```
Accelerate, AttachAbility, Attack, AttackSelfAndOther, AttackSelfAndOtherAfter,
Banish, BattleStart, Buff, BuffSelfAndOther, BurialRiteOther, ChangeClassLifeInPlay,
ChangeClassLifeSelfHand, ChangeInPlay, ChangeInPlayImmediate, ChangeInPlaySelfHand,
ChangePpTotal, ChantCountGainSelfAndOther, ChoiceBrave, ChoicePlay, Crystallize,
Damage, DamageSelfAndOther, DebuffIncludeSetMaxLife, DebuffSelfAndOther, Destroy,
Draw, Enhance, Evolve, EvolveBefore, EvolveOther, EvolveSelfAndOther, ExtraTurnStart,
Fight, Fusion, GetOff, GetOn, Healing, HealingSelfAndOther, Leave, Necromance,
OppTurnEnd, OppTurnStart, Play, PlayOther, PpHealing, ResonanceStart, Return,
ReturnSkillActivate, SelfTurnEnd, SelfTurnStart, ShortageDeck, ShortageDeckWinSkillActivate,
SkillActivated, SpellCharge, Summon, SuperEvolve, TurnStartImmediate,
UseEpSelfAndOther, UseWhiteRitualStack
```

**Gemini 的批评成立**：`Play` / `PlayOther`、`Summon` / `SummonOther`、
`Destroy` / `DestroyOther` 把「什么事件」和「谁触发的」混在一个枚举里。

### 2.5 PropertyKey：48 个

```
None, Attack, Life, MaxLife, Cost, BaseCost, BaseAttack, BaseLife, Countdown,
ChantCount, IndividualId, CardId, BaseCardId, Rarity, Tribe, Clan, PlayPoint,
MaxPlayPoint, EvolvePoint, MaxEvolvePoint, HandCount, DeckCount, BoardCount,
CemeteryCount, CrestCount, FaithCount, Turn, SpellCharge, Rally, UnionBurst,
SkyboundArt, SuperSkyboundArt, WhiteRitualStack, Damage, OriginalAttack,
OriginalLife, PlayCount, TurnPlayCount, SkillActivatedCount, GamePlayCount,
GamePlayCardCount, TurnPlayCardsOtherSelfCount, FusionCount, NecromanceCount,
BurialRiteThisTurnCount, DamageCount, ResonanceCount, BerserkCount, WrathCount,
AwakeCount, RandomIndex, SelectIndex, GameConditionFulfilledTurnPlayCount,
FixedDamage, GameUsedPpCount, UniqueTribeCount
```

---

## 三、现有系统已知的四个结构性缺陷

### 3.1 同步执行栈，无法挂起等玩家选择

**证据**：`Effects.cs` 第 206 行

```csharp
private void Execute(ActionNode node, Scope scope)
{
    if (node == null) return;
    if (node.Condition != null && node.Condition.Op != PredOp.True)
    {
        var subject = scope.Source ?? scope.Trigger;
        if (subject != null && !Matches(node.Condition, subject)) return;
    }

    switch (node)
    {
        case SequenceNode s: Push(s.Body, scope); return;
        case IfNode n: DoIf(n, scope); return;
        case ChooseNode n: DoChoose(n, scope); return;
        case DamageAction n: DoDamage(n, scope); return;
        ...
    }
}
```

**这是同步方法调用，没有帧栈，没有程序计数器。**

**更严重的证据**：`DoChoose`（第 272 行）遇到需要玩家选择的场景，**直接取前 N 个**：

```csharp
private void DoChoose(ChooseNode n, Scope scope)
{
    if (n.Options == null || n.Options.Count == 0)
    {
        Events.Add(ViewEvent.Info("抉择没有选项，已跳过"));
        return;
    }
    int pick = n.Pick != null && n.Pick.IsConst ? (int)n.Pick.Scalar : 1;
    pick = Math.Clamp(pick, 1, n.Options.Count);

    var picked = new List<ActionNode>();
    if (n.Random)
    {
        var idx = Enumerable.Range(0, n.Options.Count).OrderBy(_ => _s.Rng.Next()).Take(pick);
        foreach (var i in idx) picked.AddRange(n.Options[i]);
    }
    else
    {
        for (int i = 0; i < pick; i++) picked.AddRange(n.Options[i]);   // ← 直接取前 N 个！
    }
    Push(picked, scope);
}
```

**接 UI 时会直接出错**：玩家没有选择的机会。

### 3.2 指代用活体引用，没有快照

```csharp
public sealed class Scope
{
    public Unit Source;
    public Unit SourceSnapshot;   // 有这个字段，但只对 Source 用
    public Unit Trigger;
    public int Owner;

    public readonly List<Unit> Previous = new();   // ← 活体 List<Unit>
    public Unit Chosen;
    public int SelfOwner => Owner;
}
```

**问题**：`Previous` 存的是 `Unit` 活体引用，且只有一个槽位。

- `Deal 3 damage to an enemy, give it +1/+1, then give it Ward` —— `Previous` 会被覆盖
- `Select an enemy, destroy it, add a copy of it to your hand` —— 卡已死，读不到属性

### 3.3 魔法字符串

```csharp
Predicate.CarriesFlag("state:damaged")
Predicate.CarriesFlag("countdown:2")
Predicate.CarriesFlag("keyword:ward")
Predicate.CarriesFlag("deck:no_duplicates")
Predicate.CarriesFlag("event:follower_enter")
Predicate.CarriesFlag("turn:end_own")
Predicate.CarriesFlag("battle:attacking_follower")
Predicate.CarriesFlag("history:leader_attacked")
Predicate.CarriesFlag("fuse_material:any")
Predicate.CarriesFlag("cond:self_state")
Predicate.CarriesFlag("target:opposing_follower")
Predicate.CarriesFlag("select:any")
```

**这些字符串是解析器为了「不丢信息」临时加的，但它等于 Bloodymoon 的 `GetTag(string)`。**

### 3.4 AST 概念与 TargetSpec 职责重叠

`DamageAction` 里已经有 `TargetSpec`，而 `TargetSpec.Mode` 已经有 `Choose / All / Random`。
但 Verb 里还有 `DamageAll` / `DamageRandom` —— 两个地方都能表达「打全体」，会打架。

---

## 四、现有英文编译器：98.1% / 87.0%

### 4.1 数据

```
卡池            982
真实解析通过     963 (98.1%)
守恒校验通过     854 (87.0%)
全量耗时         ~160ms
编译器代码      3606 行
```

失败分布：NUM_MISSING 69 / KW_MISSING 32 / ACTION 19 / KW_EXTRA 6 / EMPTY_BODY 2

### 4.2 六层流水线

```
eng_text
   │
   ▼ ① TextPreprocessor        <hr>/<ev>/<sev>/<ridx> → 结构标记
   ▼ ② CardLexicon + Tokenizer  981 卡名最长前缀匹配 → Token 流
   ▼ ③ ModeBlockExtractor       Select a Mode + ridx 选项 → 占位块
   ▼ ④ SplitByHeader           Fanfare:/Evolve:/... → 分段
   ▼ ⑤ ActionSkeletonParser    23 组动词骨架 → ActionNode
   ▼ ⑥ InsteadWeaver           instead → IfNode
   ▼
  AbilitySet { Normal, Evolved, SuperEvolved }
```

### 4.3 剩余失败（Gemini 可针对性给方案）

| 类型 | 数量 | 典型例子 |
|---|---:|---|
| NUM_MISSING | 69 | `Reanimate (2) and Reanimate (1)` 第二个数；`set the cost to 1`；引号内数值 |
| KW_MISSING | 32 | 关键词藏在「条件 + instead + 模式选项」嵌套组合里 |
| ACTION | 19 | 卡名被逗号切开；`Countdown (4)` 单独成句 |

---

## 五、「时机 / 条件 / 目标筛选」的实现细节（Gemini 要的）

### 5.1 时机（Timing）如何工作

**挂载**：能力在 `Ability.Timings` 里声明时机数组。

**触发**：

```csharp
// 引擎产生事件 → 翻译成 Timing → 查索引 → 逐个结算
// 索引结构：Dictionary<Timing, List<(CardDef, AbilityIndex)>>
```

**现有 85 个时机的分类**：

| 组 | 值 |
|---|---|
| 对局/回合 | `BattleStart` `TurnStart` `SelfTurnStart` `OppTurnStart` `TurnEnd` `SelfTurnEnd` `OppTurnEnd` `TurnStartImmediate` `ExtraTurnStart` |
| 卡牌操作 | `Play` `PlayOther` `Summon` `SummonOther` `SummonSelfAndOther` `Draw` `DrawOther` `AddToHand` `AddToDeck` `Discard` `DiscardOther` `Destroy` `DestroyOther` `Banish` `BanishOther` `Leave` `LeaveOther` `Return` `ReturnOther` |
| 战斗伤害 | `Attack` `BeforeAttack` `AttackAfter` `AttackSelfAndOther` `AttackSelfAndOtherAfter` `Fight` `FightAfter` `Damage` `DamageSelfAndOther` `SpecialLose` |
| 进化变身 | `Evolve` `EvolveOther` `EvolveBefore` `EvolveSelfAndOther` `ChoiceEvolve` `Fusion` `FusionOther` `Fusioned` `FusionMetamorphose` `Transform` `SuperEvolve` `SuperEvolveOther` |
| 能力触发 | `SpellCharge` `Strike` `Clash` `Engage` `Enhance` `Choice` |
| 计数变化 | `ChantCount` `Rally` `UnionBurst` `SkyboundArt` `SuperSkyboundArt` `WhiteRitualStack` |

### 5.2 条件（Predicate）如何工作

**谓词树，递归求值：**

```csharp
public sealed class Predicate
{
    public PredOp Op { get; init; }        // 30 种
    public PropertyKey Property { get; init; }
    public CompareOp Compare { get; init; }
    public ValueExpr? Right { get; init; }
    public IReadOnlyList<Predicate>? Items { get; init; }
    public Predicate? Operand { get; init; }
    public CardType CardType { get; init; }
    public ZoneScope Owner { get; init; }
    public string? Text { get; init; }     // ← CarriesFlag / HasKeyword 用的
}
```

**PredOp 30 种：**

```
True, And, Or, Not, InZone, OwnedBy, CardType, Tribe, Clan, CardId, Name,
StatCompare, HasKeyword, Evolved, IsPrevious, IsTriggerSource, IsSelf,
HasFlag, ...
```

**工厂方法：**

```csharp
Predicate.OfType(CardType.Follower, ZoneScope.Self)
Predicate.Stat(PropertyKey.BoardCount, CompareOp.Ge, ValueExpr.Const(2))
Predicate.Keyword("ward")
Predicate.CarriesFlag("state:damaged")
Predicate.And(a, b) / Or(a, b) / Not(a)
```

**求值**：`Matches(Predicate, Unit)` 递归。

**问题**：`CarriesFlag(string)` 无约束，拼错不报错。

### 5.3 目标筛选（TargetSpec）如何工作

```csharp
public sealed class TargetSpec
{
    public ZoneScope Owner { get; init; }      // Self / Opponent / Any
    public ZoneRef Zone { get; init; }         // Board / Hand / Deck / Cemetery / ExArea
    public SelectMode Mode { get; init; }      // All / Choose / Random / First
    public ValueExpr? Count { get; init; }
    public Predicate Where { get; init; }
    public SortKey Sort { get; init; }
    public bool SortDescending { get; init; }
    public bool DistinctByName { get; init; }
    public int MinCount { get; init; }
    public bool RequireNonEmpty { get; init; }

    public static readonly TargetSpec Self;
    public static readonly TargetSpec Previous;
}
```

**求值顺序**：

```
1. 圈定区域（Zone + Owner）
2. Where 过滤（谓词树求值）
3. Sort 排序（若有）
4. Count 取前 N（若有）
5. Mode 决定最终集合（All=全取 / Choose=等玩家 / Random=随机 / First=取第一个）
```

**关键设计**：`with the highest attack` → `Sort=Attack, SortDescending=true`，
不是 `Attack >= 99` 硬编码。

### 5.4 数值（ValueExpr）如何工作

```csharp
public sealed class ValueExpr
{
    public ValueOp Op { get; init; }        // Const / Count / Sum / Property / Arith / Cond / Extreme / Fold / History / Clamp
    public int Scalar { get; init; }
    public PropertyKey Property { get; init; }
    public TargetSpec? Of { get; init; }
    public ValueExpr? Left, Right;
    public IReadOnlyList<ValueExpr>? Args;
}
```

### 5.5 代价（Preprocess）如何工作

```csharp
public enum PreprocessKind
{
    None, UsePp, Necromance, DestroyTribe, TimesPerTurn, TimesPerGame, TurnEndRemove
}
```

| Kind | 对应英文 |
|---|---|
| `UsePp` | `Enhance (N)` / `Engage (N)` |
| `Necromance` | `Necromancy (N)` |
| `DestroyTribe` | `Earth Rite (N)` |
| `TimesPerTurn` | `Combo (N)` |
| `TimesPerGame` | `Rally (N)` |
| `TurnEndRemove` | `Countdown (N)` |

---

## 六、四条路线的对比（详见 52 号文档）

| 维度 | Bloodymoon | SVLab | 本项目 V2 | SV1 本体 |
|---|---|---|---|---|
| 语言 | C# | GDScript | C# | C#（反编译） |
| 规模 | 2304 行 | SV1 全卡池 | 12583 行 | 数千 Skill 类 |
| 动作对象化 | ✅ | 🟡 | ✅ | ❌ |
| 数值表达式树 | ✅（4 洞） | 🟡 | ✅ | ❌（字符串） |
| 谓词-选择器分离 | ✅（5 bug） | ❌ | ✅ | 🟡（查询串） |
| 触发系统 | ❌（3 套并存） | ✅ | ⚠️ | ✅ |
| 帧栈挂起 | ❌ | ✅ | ❌ | ✅ |
| 实体快照 | ❌ | ✅ | ⚠️ | ✅ |
| 能力数据化 | ❌ | ❌ | ✅ | ❌ |
| 英文本编译 | ❌ | ❌ | ✅ 98.1% | ❌ |
| 玩家可编辑 | ❌ | ❌ | ✅（目标） | ❌ |
| 结局 | 崩殂 | SV1 全量 | 待重写 | 官方产品 |

---
