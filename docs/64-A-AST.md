# 64-A · AST（抽象语法与效果节点）

> 提交：`785168d fix(195补): ResolveEventRef 兜底 EntitySnapshot 补填基础身材，避免同包内召唤即死实体替身 0 血`
> 文件数：6　总计：55.7 KB

## 文件树

```
src/
  KernelV3/
    Ast/
      BoolExpr.cs
      CardDef.cs
      DeckBuildModifier.cs
      EffectNode.cs
      NumExpr.cs
      TargetSpec.cs
```

## 文件内容

### `src/KernelV3/Ast/BoolExpr.cs`

```csharp
using System;
using System.Collections.Generic;

namespace ShadowverseFan.KernelV3.Ast;

// ============================================================================
// 布尔表达式树 (BoolExpr)
// ============================================================================

public abstract class BoolExpr
{
    public static readonly BoolExpr True = new ConstBoolExpr(true);
    public static readonly BoolExpr False = new ConstBoolExpr(false);

    /// 构造 AND，并**折叠冗余项**：
    public static BoolExpr And(params BoolExpr[] items)
    {
        if (items == null || items.Length == 0) return True;
        var flat = new List<BoolExpr>();
        foreach (var it in items)
        {
            if (it == null) continue;
            if (it is ConstBoolExpr cb)
            {
                if (cb.Value) continue;      // true 是单位元，丢掉
                return False;                 // false 短路
            }
            if (it is AndExpr inner) { flat.AddRange(inner.Items); continue; }
            flat.Add(it);
        }
        return flat.Count == 0 ? True : flat.Count == 1 ? flat[0] : new AndExpr(flat);
    }

    public static BoolExpr Or(params BoolExpr[] items)
    {
        if (items == null || items.Length == 0) return False;
        var flat = new List<BoolExpr>();
        foreach (var it in items)
        {
            if (it == null) continue;
            if (it is ConstBoolExpr cb)
            {
                if (!cb.Value) continue;      // false 是单位元
                return True;                  // true 短路
            }
            if (it is OrExpr inner) { flat.AddRange(inner.Items); continue; }
            flat.Add(it);
        }
        return flat.Count == 0 ? False : flat.Count == 1 ? flat[0] : new OrExpr(flat);
    }
    public static BoolExpr Not(BoolExpr e) => new NotExpr(e);
}

public sealed class ConstBoolExpr : BoolExpr
{
    public bool Value { get; }
    public ConstBoolExpr(bool value) => Value = value;
}

public sealed class AndExpr : BoolExpr
{
    public IReadOnlyList<BoolExpr> Items { get; }
    public AndExpr(IReadOnlyList<BoolExpr> items) => Items = items ?? Array.Empty<BoolExpr>();
}

public sealed class OrExpr : BoolExpr
{
    public IReadOnlyList<BoolExpr> Items { get; }
    public OrExpr(IReadOnlyList<BoolExpr> items) => Items = items ?? Array.Empty<BoolExpr>();
}

public sealed class NotExpr : BoolExpr
{
    public BoolExpr Inner { get; }
    public NotExpr(BoolExpr inner) => Inner = inner;
}

/// 数值比较。左侧是一个 NumExpr，不是一个裸字段。
public sealed class CompareExpr : BoolExpr
{
    public NumExpr Left { get; init; }
    public Core.CompareOp Op { get; init; }
    public NumExpr Right { get; init; }
}

/// 某个目标集合里是否存在满足条件的实体（或数量比较）。
public sealed class ExistsExpr : BoolExpr
{
    public TargetSpec Target { get; init; }
    public Core.CompareOp Op { get; init; } = Core.CompareOp.Ge;
    public NumExpr Count { get; init; } = NumExpr.Const(1);
}

/// 实体拥有某关键词。
public sealed class HasKeywordExpr : BoolExpr
{
    public Core.SymbolId<Core.KeywordTag> Keyword { get; init; }
    public TargetSpec? Of { get; init; }
}

/// 实体处于某状态。
public sealed class HasStateExpr : BoolExpr
{
    public Core.UnitState State { get; init; }
    public TargetSpec? Of { get; init; }
}

/// 实体拥有某兵种。
public sealed class HasTraitExpr : BoolExpr
{
    public Core.SymbolId<Core.TraitTag> Trait { get; init; }
    public TargetSpec? Of { get; init; }
}

/// 实体属于某职业。
public sealed class HasClanExpr : BoolExpr
{
    public Core.SymbolId<Core.ClanTag> Clan { get; init; }

    /// 多职业区间（如同时允许皇家或巫师）。为空时只看 Clan。
    public IReadOnlyList<Core.SymbolId<Core.ClanTag>> Clans { get; init; }

    /// true = 动态匹配**我方主战者**的职业（「本职业」）。
    public bool IsSelfClan { get; init; }

    public TargetSpec? Of { get; init; }
}

/// 牌库满足某规则。
public sealed class DeckRuleExpr : BoolExpr
{
    public Core.DeckRule Rule { get; init; }
    public Core.ZoneScope Owner { get; init; } = Core.ZoneScope.Self;
}

/// 实体属于某卡种（随从 / 法术 / 护符）。
public sealed class HasKindExpr : BoolExpr
{
    public CardKind Kind { get; init; }
    public TargetSpec? Of { get; init; }
}

/// 当前候选实体与某槽位里的实体**不是同一个**（"another / other" 的真实语义）。
public sealed class NotSameEntityExpr : BoolExpr
{
    public string ExcludeSlot { get; init; } = TargetSpec.SlotSelf;
    public TargetSpec? Of { get; init; }
}

/// 本次效果的上一条动作是否影响了某实体（"it" 的存在性检查）。
public sealed class IsPreviousExpr : BoolExpr
{
    public string Slot { get; init; } = "$selected";
}

/// 实体是某张特定卡（按卡号或卡名匹配）。
public sealed class HasCardNameExpr : BoolExpr
{
    public int CardId { get; init; }
    public string CardName { get; init; } = "";
    public TargetSpec Of { get; init; }
}

/// 实体所属卡包匹配指定 PackId（用于「只从某个卡包发现卡片」）。
public sealed class HasPackExpr : BoolExpr
{
    public string PackId { get; init; } = "";
    public TargetSpec Of { get; init; }
}
```

### `src/KernelV3/Ast/CardDef.cs`

```csharp
using System;
using System.Collections.Generic;

namespace ShadowverseFan.KernelV3.Ast;

// ============================================================================
// 顶层结构：卡片与能力
// ============================================================================

/// 触发规格 —— 取代 V2 的 Timings 数组。
public sealed class TriggerSpec
{
    public Core.CoreEvent Event { get; init; } = Core.CoreEvent.OnPlay;

    /// 这是不是真正的【入场曲】（Fanfare）。
    public bool IsFanfare { get; init; }

    /// 第二个可触发的事件。用于「Whenever you play **or Fuse** a Loot card」
    public Core.CoreEvent? SecondaryEvent { get; init; }

    /// 谁触发才算数？null 表示「本卡自己」（Self）。
    public TargetSpec SubjectFilter { get; init; }

    /// 事件副目标过滤（如 Follower Strike 要求攻击目标是随从）。
    public TargetSpec SecondaryFilter { get; init; }

    /// 该能力在哪个区域监听。
    public Core.ActiveZoneScope ActiveZone { get; init; } = Core.ActiveZoneScope.Board;

    /// 限制在谁的回合。
    public Core.TurnOwnerScope DuringTurn { get; init; } = Core.TurnOwnerScope.Any;

    /// 每回合最多次数。0 表示不限；1 对应 Once on each of your turns。
    public int MaxTriggersPerTurn { get; init; }

    /// 只用「手动进化」触发。
    public bool ManualEvolveOnly { get; init; }

    public static TriggerSpec Of(Core.CoreEvent ev) => new() { Event = ev };
}

/// 代价规格。
public sealed class CostSpec
{
    public CostKind Kind { get; init; }
    public NumExpr Amount { get; init; } = NumExpr.Const(1);
    /// 原始文本（Enhance (4) 的 "Enhance"），仅供展示与校验。
    public string Label { get; init; } = "";
}

public enum CostKind
{
    None = 0,
    UsePp,         // Enhance (N) / Engage (N)
    Necromance,    // Necromancy (N)
    DestroyAlly,   // Earth Rite (N)
    TurnPlayCount, // Combo (N) —— 条件型代价
    MatchPlayCount,// Rally (N)
    Countdown,     // Countdown (N)
}

/// 一条能力 = 触发规格 + 条件 + 代价 + 动作。
public sealed class AbilityDef
{
    public TriggerSpec Trigger { get; init; }
    public BoolExpr Condition { get; init; } = BoolExpr.True;
    public IReadOnlyList<CostSpec> Costs { get; init; } = Array.Empty<CostSpec>();
    public IReadOnlyList<EffectNode> Body { get; init; } = Array.Empty<EffectNode>();

    /// 这条能力所属的卡出现过 `Fuse: ...` 材料声明。
    /// 拿不到任何 Trigger.Event == OnFuse 的能力可查 —— 必须由编译期
    public bool HasFuse { get; init; }
}

/// 卡种。
public enum CardKind { Follower = 0, Spell, Amulet, Crest, Leader, Faith }

/// 一张卡。
public sealed class CardDef
{
    public int CardId { get; init; }

    /// 立绘用的卡号。0 表示用 CardId 本身。
    public int ArtCardId { get; init; }

    /// 定义这张卡的卡包 ID（空 = 引擎内置）。跨包冲突检测与来源追溯用。
    public string PackId { get; init; } = "";

    /// true = 衍生卡（Token）：仅供召唤/变身/加手牌/替换牌组使用，
    public bool IsToken { get; init; }

    /// 构筑期修正词条（对局中不生效）。
    public List<DeckBuildModifier> DeckModifiers { get; init; } = new();
    public string Name { get; init; } = "";
    public string NameChs { get; init; } = "";
    public CardKind Kind { get; init; }

    public Core.SymbolId<Core.ClanTag> Clan { get; init; } = Core.SymbolId<Core.ClanTag>.Invalid;
    public IReadOnlyList<Core.SymbolId<Core.TraitTag>> Traits { get; init; } = Array.Empty<Core.SymbolId<Core.TraitTag>>();

    /// 稀有度：1=青铜 2=白银 3=黄金 4=虹彩 0=未标注。
    public int Rarity { get; init; }

    public int BaseCost { get; init; }
    public int BaseAttack { get; init; }
    public int BaseLife { get; init; }

    /// 卡牌自带的常驻关键词（Ward / Rush / Storm）。
    /// V2 把裸关键词塞进 Ability.Body 冒充动作，V3 提到顶层。
    public IReadOnlyList<Core.SymbolId<Core.KeywordTag>> InnateKeywords { get; init; }
        = Array.Empty<Core.SymbolId<Core.KeywordTag>>();

    /// 卡牌自带的初始计数器（Countdown(3) / "X starts at 0"）。
    public IReadOnlyDictionary<Core.SymbolId<Core.CounterTag>, int> InnateCounters { get; init; }
        = new Dictionary<Core.SymbolId<Core.CounterTag>, int>();

    public IReadOnlyList<AbilityDef> Abilities { get; init; } = Array.Empty<AbilityDef>();

    /// 这张卡是否有 `Fuse: ...` 材料声明。
    /// 但「with Fuse」这类**谓词**问的正是「这张卡能不能融合」。
    /// 只查 OnFuse 能力会把纯材料声明卡误判成不能融合。
    public bool HasFuse { get; init; }

    /// `Fuse: <材料>` 声明里的材料过滤条件。
    /// 为空表示「不限材料」。融合前必须用它逐张校验，
    public TargetSpec FuseMaterialFilter { get; init; }

    /// 原始英文文本（仅诊断用，不参与执行）。
    public string SourceText { get; init; } = "";

    /// 这张卡自己会生成的那个**纹章**的完整定义（含 Abilities）。
    /// 必须随主人卡一起编译进 AST。
    public CardDef CrestDef { get; init; }

    /// 这张卡自己生成的那个**信仰**的完整定义（含 Abilities）。
    public CardDef FaithDef { get; init; }

    /// 激奏（Accelerate）：本体费用不够时可以按这个**法术**打出。
    public CardDef AccelerateDef { get; init; }

    /// 结晶（Crystallize）：本体费用不够时可以按这个**护符**打出。
    public CardDef CrystallizeDef { get; init; }
}
```

### `src/KernelV3/Ast/DeckBuildModifier.cs`

```csharp
using System.Collections.Generic;

namespace ShadowverseFan.KernelV3.Ast;

/// 构筑期修正的种类。
public enum DeckModKind
{
    /// 修改构筑牌组的张数上下限（如 +20 → 60 张构筑）。
    ModifyDeckSize = 0,

    /// 允许本构筑额外投入某个固定指定职业的卡牌。
    AllowSpecificClan,

    /// 允许玩家在构筑时自由任选 N 个额外职业。
    AllowChosenClans,

    /// 修改本卡自身的同名卡投入上限。
    OverrideSelfCopyLimit,

    /// 修改该构筑对局开始时的主战者初始生命与上限。
    ModifyLeaderStartLife,

    /// 修改该构筑对局开始时的起手抽牌数。
    ModifyStartingHandSize,

    /// 修改该构筑对局开始时的初始进化点 / 超进化点增量。
    ModifyStartEvolvePoints,
}

/// 卡牌携带的「构筑期规则修正词条」。
public sealed class DeckBuildModifier
{
    public DeckModKind Kind { get; init; }

    /// 数值参数（容量 +20、同名上限 10、生命 +10、任选 1 个职业）。
    public int Value { get; init; }

    /// 次要参数（ModifyStartEvolvePoints：Value=EP 增量，Value2=SEP 增量）。
    public int Value2 { get; init; }

    /// 指定职业名（Kind == AllowSpecificClan 时有效）。
    public string TargetClan { get; init; } = "";

    /// 是否按投入张数叠加。
    public bool StackPerCopy { get; init; }

    /// 互斥组标识。非空时同一牌组内相同组的修正只生效第 1 个
    public string ExclusiveGroup { get; init; } = "";
}
```

### `src/KernelV3/Ast/EffectNode.cs`

```csharp
using System;
using System.Collections.Generic;

namespace ShadowverseFan.KernelV3.Ast;

// ============================================================================
// 动作节点 —— 16 个正交原子指令 + 1 个宏节点
// ============================================================================

public abstract class EffectNode
{
    /// 本节点可选的前置条件（满足才执行）。
    /// 必须是 set 而不是 init：PyAST 的 @if 装饰器要在构造之后把条件挂到
    public BoolExpr If { get; set; }
}

// ---------- 1. 选择目标 ----------

/// 显式选择目标并写入槽位（Select X...）。
public sealed class SelectTargetNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public string OutSlot { get; init; } = TargetSpec.SlotSelected;

    /// true = 把本次选中的目标**追加**到 OutSlot 已有的列表末尾，而不是清空覆盖。
    /// 需要连选两次、最后一起处理 —— 第二次必须累加而不是覆盖，
    public bool AppendToSlot { get; init; }
}

// ---------- 2. 伤害 ----------

/// 造成伤害。分伤由 IsSplit 表达，群体由 Target.Mode 表达。
public sealed class DealDamageNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public NumExpr Amount { get; init; }
    /// true 表示把总伤害分配给目标们（Deal N damage split）。
    public bool IsSplit { get; init; }
    /// 伤害来源是否为能力（影响「能力伤害免疫」类判定）。
    public bool IsAbility { get; init; } = true;
}

// ---------- 3. 恢复 ----------

/// 恢复生命。完全恢复由 FullRestore 表达。
public sealed class RestoreLifeNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public NumExpr Amount { get; init; }
    public bool FullRestore { get; init; }
}

// ---------- 4. 属性修改 ----------

public enum StatModOp { Add = 0, Set, Swap }

public enum DurationKind
{
    Permanent = 0,
    ThisTurn,
    ThisMatch,
    UntilEndOfOpponentTurn,
}

/// 修改攻防（+2/+2 / set to X/Y / swap）。
public sealed class ModifyStatsNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public StatModOp Op { get; init; } = StatModOp.Add;

    // null 表示「不修改这一项」，与「修改为 0」是两件完全不同的事。
    // 敌方全场随从当场因 Life<=0 被状态结算炸死。
    public NumExpr Attack { get; init; }
    public NumExpr Life { get; init; }
    public DurationKind Duration { get; init; } = DurationKind.Permanent;
}

// ---------- 5. 费用修改 ----------

public enum CostModOp { Add = 0, Set, Halve }

/// 修改费用（reduce cost by 1 / set cost to 0）。
public sealed class ModifyCostNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public CostModOp Op { get; init; } = CostModOp.Add;
    public NumExpr Value { get; init; }
    public DurationKind Duration { get; init; } = DurationKind.Permanent;
}

// ---------- 6. 关键词 ----------

public enum KeywordOp { Grant = 0, Remove, SilenceAll }

/// 授予 / 移除关键词（Give Ward / Remove all abilities）。
public sealed class ModifyKeywordNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public KeywordOp Op { get; init; } = KeywordOp.Grant;
    public Core.SymbolId<Core.KeywordTag> Keyword { get; init; } = Core.SymbolId<Core.KeywordTag>.Invalid;
    public DurationKind Duration { get; init; } = DurationKind.Permanent;

    /// 带参关键词的数值（可空）。
    public NumExpr Value { get; init; }
}

// ---------- 7. 授予能力 ----------

/// 授予一段完整子能力（Give it "Last Words: ..."）。
public sealed class GrantAbilityNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public AbilityDef Granted { get; init; }
    public DurationKind Duration { get; init; } = DurationKind.Permanent;
}

/// 给一个**资源计数器**挂载能力（而非给实体）。
public sealed class GrantCounterAbilityNode : EffectNode
{
    public Core.SymbolId<Core.CounterTag> Counter { get; init; } = Core.SymbolId<Core.CounterTag>.Invalid;
    public Core.ZoneScope Owner { get; init; } = Core.ZoneScope.Self;
    public AbilityDef Granted { get; init; }
}

// ---------- 8. 生成卡 ----------

public enum CardSourceKind
{
    CardId = 0,
    /// 从某个目标集合复制。
    CopyOfTarget,
    /// "Summon 2 instead" —— 重复上一个动作生成的卡，只改次数。
    CopyOfPrevious,

    /// 从外部卡池检索：由 CopyFrom 的 Zone（CardPool / GlobalPool）决定是
    PoolQuery,
}

/// 凭空生成（召唤衍生物 / 加手牌 / 复制体）。
public sealed class SpawnCardNode : EffectNode
{
    /// PoolQuery + Choose 时：从池中抽样展示给玩家的候选数 X（1~5，默认 3）。
    public int OfferCount { get; init; } = 3;
    public CardSourceKind SourceKind { get; init; } = CardSourceKind.CardId;
    public int CardId { get; init; }
    public string CardName { get; init; } = "";
    /// 是否是「获得纹章」。
    public bool IsCrest { get; init; }

    /// 纹章/信仰的**效果定义**，由主人卡编译期内嵌（见 CardDef.CrestDef）。
    /// 必须是 set：解析端在子卡段（crest "..."）解析完之后才能把定义回填回来，
    public CardDef CrestDef { get; set; }

    /// 是否是「exact copy」（完整复制）。
    public bool IsExactCopy { get; init; }

    /// 生成后是否额外附加 Departed（死者）兵种标签。
    public bool AddDepartedTrait { get; init; }

    /// SourceKind == CopyOfTarget 时，从哪个目标复制。
    public TargetSpec CopyFrom { get; init; }
    public Core.ZoneScope ToOwner { get; init; } = Core.ZoneScope.Self;
    public Core.ZoneRef ToZone { get; init; } = Core.ZoneRef.Board;
    public NumExpr Count { get; init; } = NumExpr.Const(1);
    public string OutSlot { get; init; } = TargetSpec.SlotCreated;
}

// ---------- 9. 移区 ----------

/// 现有实体跨区域移动（破坏 / 放逐 / 弃牌 / 抽牌 / 回手 / 回牌库）。
public sealed class MoveZoneNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public Core.ZoneRef ToZone { get; init; }
    public string OutSlot { get; init; } = TargetSpec.SlotCreated;

    /// 这是否是「破坏」。
    public bool IsDestroy { get; init; }
}

// ---------- 10. 变形 ----------

/// 变形为另一张卡。

/// 把目标牌换成「胜利的卡牌」（官方 Mjerrabaine 纹章机制）。
public sealed class MarkVictoryCardNode : EffectNode
{
    /// 作用对象：必须是主战者（Own = Self / Opponent）。
    public Core.ZoneScope Owner { get; init; } = Core.ZoneScope.Self;
}

public sealed class TransformNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public int IntoCardId { get; init; }
    public string IntoCardName { get; init; } = "";

    /// 变形源不是具体卡名而是目标集合时使用。
    public TargetSpec CopySource { get; init; }
}

// ---------- 11. 进化 ----------

/// 进化 / 超进化。
public sealed class EvolveNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public bool IsSuperEvolve { get; init; }
}

// ---------- 12. 计数器 ----------

public enum CounterOp { Add = 0, Set, Fill }

/// 修改计数器（PP / EP / 墓地 / 连击 / 增幅 / 玩家自定义资源）。
public sealed class ModifyCounterNode : EffectNode
{
    public Core.SymbolId<Core.CounterTag> Counter { get; init; } = Core.SymbolId<Core.CounterTag>.Invalid;
    public CounterOp Op { get; init; } = CounterOp.Add;
    public NumExpr Delta { get; init; } = NumExpr.Const(1);

    /// 计数器持有者：
    public TargetSpec Target { get; init; }

    /// Target 为 null 时的玩家归属。
    public Core.ZoneScope Owner { get; init; } = Core.ZoneScope.Self;
}

// ---------- 13. 复刻能力 ----------

/// 复刻本卡某时机的能力（Replicate the effects of this card Fanfare）。
public sealed class InvokeAbilityNode : EffectNode
{
    public TargetSpec Target { get; init; }
    public Core.CoreEvent Event { get; init; }
}

// ---------- 14. 条件 ----------

/// 条件分支。
public sealed class ConditionalNode : EffectNode
{
    public BoolExpr Condition { get; init; }
    public IReadOnlyList<EffectNode> Then { get; init; } = Array.Empty<EffectNode>();
    public IReadOnlyList<EffectNode> Else { get; init; } = Array.Empty<EffectNode>();
}

// ---------- 15. 循环 ----------

public enum LoopKind { Times = 0, ForEach, RepeatUntil }

/// 循环控制流（Do this N times / For each / Repeat until）。
public sealed class LoopNode : EffectNode
{
    public LoopKind Kind { get; init; }
    public NumExpr Count { get; init; }
    public TargetSpec Collection { get; init; }
    public BoolExpr Until { get; init; }
    public IReadOnlyList<EffectNode> Body { get; init; } = Array.Empty<EffectNode>();
    /// 硬上限，防止玩家 DIY 出无限循环。默认 30。
    public int MaxIterations { get; init; } = 30;
}

// ---------- 16. 模式分支 ----------

// 几种引导句是**互不相同**的语义，不能压成一种：
// 后两个带 "that hasn't been activated yet"（"未激活过"）时，必须再分出两种：
/// 伤害来源分类：区分「战斗伤害」与「能力伤害」。
[Flags]
public enum DamageSourceMask
{
    None = 0,
    /// 随从主动攻击与反击交换的伤害。
    Combat = 1 << 0,
    /// 法术、入场曲、谢幕曲、超进化击飞溢出等能力伤害。
    Ability = 1 << 1,
    All = Combat | Ability,
}

/// 伤害修正的种类。
public enum DamageAuraKind
{
    /// 受到的伤害 +X / -X（减伤时 IsReduction = true）。
    TakenDelta,
    /// 受到的伤害不能超过 X；X = 0 即不受该类伤害。
    TakenCap,
    /// 造成的伤害 +X / -X。
    DealtDelta,
    /// 造成的伤害不能超过 X。
    DealtCap,
}

/// 伤害修正与护盾节点。
public sealed class DamageModifierNode : EffectNode
{
    /// 受保护或受限制的目标。
    public TargetSpec Target { get; init; } = TargetSpec.Self;
    public DamageAuraKind Kind { get; init; }
    public DamageSourceMask SourceMask { get; init; } = DamageSourceMask.All;

    /// 动态数值表达式（可以是 Const(3)，也可以是「己方战场随从数」）。
    public NumExpr Amount { get; init; } = NumExpr.Const(0);

    /// TakenDelta / DealtDelta：true 表示减伤，false 表示增伤。
    public bool IsReduction { get; init; } = true;

    public DurationKind Duration { get; init; } = DurationKind.Permanent;
}

/// 公开一张牌：把手牌里的某张卡亮给对手看。
public sealed class RevealCardNode : EffectNode
{
    public TargetSpec Target { get; init; } = TargetSpec.Self;
}

public enum ModeDispatchKind
{
    Choose = 0,
    Random,
    Sequence,
    /// 随机取一个尚未激活过的选项（"activate a random ability that hasn't been activated yet"）。
    RandomUnused,
    /// 按卡面顺序取尚未激活过的下一个选项，取 PickCount 个。
    SequenceUnused,
}

/// 模式抉择 / 随机分支 / 顺序分支（Select a Mode）。
public sealed class BranchModeNode : EffectNode
{
    public ModeDispatchKind Kind { get; init; } = ModeDispatchKind.Choose;
    public NumExpr PickCount { get; init; } = NumExpr.Const(1);
    public IReadOnlyList<IReadOnlyList<EffectNode>> Options { get; init; } = Array.Empty<IReadOnlyList<EffectNode>>();

    /// 模式选项作用的目标（"give this follower 3 random abilities from the following"）。
    public TargetSpec GrantTarget { get; init; }
}

// ---------- 17. 牌库替换 ----------

/// 整副牌库替换（"Replace your deck with the Apocalypse Deck"）。
public sealed class ReplaceDeckNode : EffectNode
{
    /// 具名牌组名（"Apocalypse Deck"）。由 DeckDefTable 解析成卡表。
    public string DeckName { get; init; } = "";
    public Core.ZoneScope Owner { get; init; } = Core.ZoneScope.Self;
}

// ---------- 18. 宏 ----------

/// 机制宏（Reanimate(4) / SpellboostHand(2) / 玩家自定义复合动作）。
public sealed class MacroNode : EffectNode
{
    public Core.SymbolId<Core.MacroTag> Macro { get; init; } = Core.SymbolId<Core.MacroTag>.Invalid;
    public IReadOnlyList<NumExpr> Args { get; init; } = Array.Empty<NumExpr>();
}
```

### `src/KernelV3/Ast/NumExpr.cs`

```csharp
using System;
using System.Collections.Generic;

namespace ShadowverseFan.KernelV3.Ast;

// ============================================================================
// 数值表达式树 (NumExpr)
// ============================================================================

public enum NumOp
{
    Const = 0,
    /// 取某实体的属性（Attack / Life / Cost …）。
    Property,
    /// 对一个目标集合求基数。
    Count,
    /// 对一个目标集合的某属性求和。
    Sum,
    /// 四则运算：Args[0] op Args[1] op …（左结合）。
    Arith,
    /// 条件取值：Cond ? Then : Else。
    Cond,
    /// 取最大/最小。
    Extreme,

    /// 同一次能力结算内**锁定**的随机整数。
    /// 这里的 X 被读取三次，必须是**同一个**数。
    RandomRange,
    /// 区间钳制 clamp(Value, Min, Max)。
    Clamp,
    /// 计数器当前值（需要 CounterTag）。
    Counter,
    /// 把某计数器随机拆成三份，取其中一份（X / Y / Z）。
    SplitOf,
    /// 目标池中不同卡名的数量（"differently named"）。
    DistinctCount,
    /// 目标池中同费用的最大张数（"cards with the same cost"）。
    MaxGroupSize,
}

public enum ArithOp { Add = 0, Sub, Mul, Div, Mod }

public sealed class NumExpr
{
    public NumOp Op { get; init; } = NumOp.Const;

    /// Const 时有效。
    public int Value { get; init; }

    /// Property 时有效：从哪个实体取。
    public Core.StatKey Stat { get; init; } = Core.StatKey.None;

    /// Property / Counter 时的取值对象；null 表示「本卡」。
    public TargetSpec? Of { get; init; }

    /// Counter 时有效。
    public Core.SymbolId<Core.CounterTag> Counter { get; init; } = Core.SymbolId<Core.CounterTag>.Invalid;

    /// Arith 时有效。
    public ArithOp Arith { get; init; } = ArithOp.Add;

    /// Arith / Extreme / Clamp 时的子表达式。
    public IReadOnlyList<NumExpr> Args { get; init; } = Array.Empty<NumExpr>();

    /// Cond 时有效。
    public BoolExpr? Cond { get; init; }
    public NumExpr? Then { get; init; }
    public NumExpr? Else { get; init; }

    /// Extreme 时：true 取最大，false 取最小。
    public bool TakeMax { get; init; }

    /// RandomRange 的「变量编号」：0 = X，1 = Y，2 = Z。
    public int RollId { get; init; }

    /// 构造一个「同作用域内锁定」的随机整数表达式。
    public static NumExpr RandRange(int min, int max, int rollId = 0) => new()
    {
        Op = NumOp.RandomRange,
        Value = min,
        Args = new[] { Const(max) },
        RollId = rollId,
    };

    // ---------- 构造快捷方式 ----------

    public static NumExpr Const(int v) => new() { Op = NumOp.Const, Value = v };

    public static NumExpr Prop(Core.StatKey key, TargetSpec of = null)
        => new() { Op = NumOp.Property, Stat = key, Of = of };

    public static NumExpr Add(NumExpr a, NumExpr b)
        => new() { Op = NumOp.Arith, Arith = ArithOp.Add, Args = new[] { a, b } };

    public static NumExpr Sub(NumExpr a, NumExpr b)
        => new() { Op = NumOp.Arith, Arith = ArithOp.Sub, Args = new[] { a, b } };

    public static NumExpr Mul(NumExpr a, NumExpr b)
        => new() { Op = NumOp.Arith, Arith = ArithOp.Mul, Args = new[] { a, b } };

    public static NumExpr Div(NumExpr a, NumExpr b)
        => new() { Op = NumOp.Arith, Arith = ArithOp.Div, Args = new[] { a, b } };

    public static NumExpr CountOf(TargetSpec target)
        => new() { Op = NumOp.Count, Of = target };

    public static NumExpr SumOf(TargetSpec target, Core.StatKey key)
        => new() { Op = NumOp.Sum, Of = target, Stat = key };

    /// 把计数器随机拆成 3 份并取第 index 份（0=X, 1=Y, 2=Z）。
    public static NumExpr SplitOf(Core.SymbolId<Core.CounterTag> counter, int index, TargetSpec of = null)
        => new() { Op = NumOp.SplitOf, Counter = counter, Value = index, Of = of };

    /// 读一个具名计数器。调用方必须传入带真实 Id 的 SymbolId（禁止 FromName）。
    public static NumExpr Var(Core.SymbolId<Core.CounterTag> counter, TargetSpec of = null)
        => new() { Op = NumOp.Counter, Counter = counter, Of = of };

    public static NumExpr Ctr(Core.SymbolId<Core.CounterTag> counter, TargetSpec of = null)
        => new() { Op = NumOp.Counter, Counter = counter, Of = of };
}
```

### `src/KernelV3/Ast/TargetSpec.cs`

```csharp
using System;
using System.Collections.Generic;

namespace ShadowverseFan.KernelV3.Ast;

// ============================================================================
// 目标选择器 (TargetSpec)
// ============================================================================

/// TargetSpec 的字段位集，用于记录「哪些字段是解析器兜底填的」。
[Flags]
public enum TargetField
{
    None = 0,
    SourceKind = 1 << 0,
    Owner = 1 << 1,
    Zone = 1 << 2,
    Slot = 1 << 3,
    /// CardId + CardName。
    Card = 1 << 4,
    Where = 1 << 5,
    /// Sort + SortDescending。
    Sort = 1 << 6,
    TopN = 1 << 7,
    DistinctByName = 1 << 8,
    Mode = 1 << 9,
    Count = 1 << 10,
    History = 1 << 11,
    IncludeLeader = 1 << 12,

    /// 整段目标都是兜底出来的（原文没写目标）。
    All = SourceKind | Owner | Zone | Slot | Card | Where | Sort | TopN
        | DistinctByName | Mode | Count | History | IncludeLeader,
}

/// 目标候选池从哪来。
public enum TargetSourceKind
{
    /// 从游戏区域捞（默认）。
    Zone = 0,
    /// 从寄存器槽位捞（"it" / "them" / "the exact copy"）。
    Slot,
    /// 指向一个具名卡（用于「召唤某张具体卡」）。
    CardId,
}

public sealed class TargetSpec
{
    public TargetSourceKind SourceKind { get; init; } = TargetSourceKind.Zone;

    // ---- SourceKind.Zone 时有效 ----
    public Core.ZoneScope Owner { get; init; } = Core.ZoneScope.Any;
    public Core.ZoneRef Zone { get; init; } = Core.ZoneRef.Board;

    // ---- SourceKind.Slot 时有效 ----
    public string Slot { get; init; } = "";

    // ---- SourceKind.CardId 时有效 ----
    public int CardId { get; init; }
    public string CardName { get; init; } = "";

    // ---- 过滤 / 排序 / 选取（Slot 来源同样适用）----
    /// 过滤条件。真值走 BoolExpr，不再是魔法字符串。
    public BoolExpr Where { get; init; } = BoolExpr.True;
    public Core.SortKey Sort { get; init; } = Core.SortKey.None;
    public bool SortDescending { get; init; }

    /// 取排序后的前 N 项（如「the 3 highest base costs」里的 3）。0 表示不限。
    public int TopN { get; init; }

    public bool DistinctByName { get; init; }

    /// 只保留**重复**的那些（每张卡的第一张留下，多余的取出）。
    public bool DuplicatesOnly { get; init; }
    public Core.SelectMode Mode { get; init; } = Core.SelectMode.All;

    /// 选取数量。**默认 null**。
    public NumExpr Count { get; init; }
    /// 历史池作用域：把候选池从"场上/手牌"切换到"本局/本回合的历史记录"。
    public Core.HistoryScope History { get; init; } = Core.HistoryScope.None;

    /// 是否把主战者纳入候选池。
    public bool IncludeLeader { get; init; }

    /// 这个 TargetSpec 里哪些字段是「解析器兜底填的、原文没写」。
    public TargetField OmittedFields { get; init; } = TargetField.None;

    /// 这个目标是不是整段都由解析器兜底出来的（原文压根没写目标）。
    public bool IsOmitted => OmittedFields != TargetField.None;

    /// 我方主战者。
    public TargetSpec AsPoolFilter() => Mode == Core.SelectMode.All && Count == null ? this : new()
    {
        SourceKind = SourceKind, Owner = Owner, Zone = Zone, Slot = Slot,
        CardId = CardId, CardName = CardName, Sort = Sort,
        SortDescending = SortDescending, DistinctByName = DistinctByName, DuplicatesOnly = DuplicatesOnly,
        TopN = TopN, History = History,
        Mode = Core.SelectMode.All, Count = null,
        IncludeLeader = IncludeLeader,
        OmittedFields = OmittedFields,
        Where = Where,
    };

    public TargetSpec WithWhere(BoolExpr extra) => new()
    {
        // 每个字段都必须显式拷贝：漏一个，经过一次条件追加之后该字段就静默消失。
        // tools/check_ast_traps.py 会逐个核对这张清单，漏了直接构建失败。
        SourceKind = SourceKind, Owner = Owner, Zone = Zone, Slot = Slot,
        CardId = CardId, CardName = CardName, Sort = Sort,
        SortDescending = SortDescending, DistinctByName = DistinctByName, DuplicatesOnly = DuplicatesOnly,
        TopN = TopN, History = History,
        Mode = Mode, Count = Count,
        IncludeLeader = IncludeLeader,
        OmittedFields = OmittedFields & ~TargetField.Where,
        Where = BoolExpr.And(Where, extra),
    };

    public static TargetSpec SelfLeader => new()
    {
        SourceKind = TargetSourceKind.Zone, Owner = Core.ZoneScope.Self,
        Zone = Core.ZoneRef.Leader, IncludeLeader = false, Mode = Core.SelectMode.All,
    };

    /// 敌方主战者。
    /// IncludeLeader 必须为 false：它的语义是「随从 + 额外包含主战者」。
    public static TargetSpec OpponentLeader => new()
    {
        SourceKind = TargetSourceKind.Zone, Owner = Core.ZoneScope.Opponent,
        Zone = Core.ZoneRef.Leader, IncludeLeader = false, Mode = Core.SelectMode.All,
    };

    // ---------- 内置槽位名 ----------
    public const string SlotSelf = "$self";
    public const string SlotTrigger = "$trigger";
    public const string SlotOpposing = "$opposing";
    public const string SlotSelected = "$selected";
    public const string SlotCreated = "$created";

    /// 多目标序数槽位的前缀：$choose1, $choose2, … $chooseN。
    public const string SlotChoosePrefix = "$choose";

    /// 构造第 index 个序数槽位名（1 起）。
    public static string SlotChoose(int index) => SlotChoosePrefix + index;

    /// 第 index 个所选目标的 TargetSpec。
    public static TargetSpec ChooseSlot(int index) => new()
    {
        SourceKind = TargetSourceKind.Slot,
        Slot = SlotChoose(index),
        Mode = Core.SelectMode.All,
    };

    /// 把 "$choose3" / "choose3" 解析成序号 3；不是这个形态返回 false。
    public static bool TryParseChooseSlotIndex(string text, out int index)
    {
        index = 0;
        if (string.IsNullOrEmpty(text)) return false;
        var s = text.StartsWith("$", StringComparison.Ordinal) ? text.Substring(1) : text;
        if (!s.StartsWith("choose", StringComparison.OrdinalIgnoreCase)) return false;
        return int.TryParse(s.Substring(6), out index) && index >= 1;
    }

    /// \u88AB\u64cd\u4F5C\u7684\u8D44\u6E90\u8BA1\u6570\u5668\uFF08\u5982\u300CReduce your faith's value ... to give it\u300D\u91CC\u7684 it\uFF09\u3002
    public const string SlotCounter = "$counter";
    public const string SlotItem = "$item";

    /// "other / another" 的排除槽位**待定**：编译期还不知道这句话落在哪种上下文里。
    public const string SlotExcludeTriggerOrSelf = "$excludeTriggerOrSelf";

    // ---------- 常用构造 ----------

    /// 本卡自身。
    public static TargetSpec Self => new()
    {
        SourceKind = TargetSourceKind.Slot, Slot = SlotSelf,
        Mode = Core.SelectMode.All,
    };

    /// 上一条动作选中的目标（"it" / "them"）。
    public static TargetSpec Previous => new()
    {
        SourceKind = TargetSourceKind.Slot, Slot = SlotSelected,
        Mode = Core.SelectMode.All,
    };

    /// 刚生成 / 召唤 / 抽到的卡（"the exact copy" / "followers drawn"）。
    public static TargetSpec Created => new()
    {
        SourceKind = TargetSourceKind.Slot, Slot = SlotCreated,
        Mode = Core.SelectMode.All,
    };

    /// 循环当前项 / 过滤器里的「当前实体」。
    public static TargetSpec Item => new()
    {
        SourceKind = TargetSourceKind.Slot, Slot = SlotItem,
        Mode = Core.SelectMode.All,
    };

    /// 触发本次能力的实体。
    public static TargetSpec Trigger => new()
    {
        SourceKind = TargetSourceKind.Slot, Slot = SlotTrigger,
        Mode = Core.SelectMode.All,
    };

    /// 从某区域取。
    public static TargetSpec InZone(Core.ZoneRef zone, Core.ZoneScope owner = Core.ZoneScope.Self)
        => new() { Zone = zone, Owner = owner, Mode = Core.SelectMode.All };

    /// 从某区域随机取 N 个。
    public static TargetSpec RandomInZone(Core.ZoneRef zone, Core.ZoneScope owner, int n)
        => new() { Zone = zone, Owner = owner, Mode = Core.SelectMode.Random, Count = NumExpr.Const(n) };

    /// 从某区域由玩家选 N 个。
    public static TargetSpec ChooseInZone(Core.ZoneRef zone, Core.ZoneScope owner, int n)
        => new() { Zone = zone, Owner = owner, Mode = Core.SelectMode.Choose, Count = NumExpr.Const(n) };
}
```

