# 64-E · DIY 系统（四端同构造卡）

> 提交：`785168d fix(195补): ResolveEventRef 兜底 EntitySnapshot 补填基础身材，避免同包内召唤即死实体替身 0 血`
> 文件数：6　总计：154.9 KB

## 文件树

```
src/
  KernelV3/
    Diy/
      DiyBlockModel.cs
      DiyBlockTree.cs
      DiyFormModel.cs
      DiyWorkspace.cs
      Json.cs
      ReanimateHelper.cs
```

## 文件内容

### `src/KernelV3/Diy/DiyBlockModel.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.KernelV3.Diy;

// ============================================================================
// Scratch 积木式 DIY —— 积木树 <-> CardDef 双向无损
// 双向无损同样是硬要求：30 张真卡必须能 Decompile → Compile 回来，
// ============================================================================

/// 积木形状。槽位只接受对应形状，这是拖拽期校验的依据。
public enum BlockShape
{
    Hat,
    C,
    Stack,
    Pill,
    Hex,
}

/// 槽位类型：决定这个孔能插什么。
public enum SlotKind
{
    None,
    /// 一串动作积木（可空）。
    StackSeq,
    /// 一个目标胶囊。
    Target,
    /// 一个数值表达式积木。
    Number,
    /// 一个布尔条件积木。
    Condition,
    /// 若干并列分支，每个分支是一串动作。
    StackSeqList,
}

/// 一颗积木。字段按 opcode 复用（积木语言天然如此）。
public sealed class Block
{
    /// 稳定唯一 id，用于错误提示与拖拽定位。
    public string Id { get; init; } = Guid.NewGuid().ToString("N").Substring(0, 8);

    public string Opcode { get; init; } = "";

    public BlockShape Shape => DiyBlockModel.ShapeOf(Opcode);

    // ---- 通用字段 ----
    public string Text { get; set; }
    /// 次要文本（构筑期修正的互斥组名等）。
    public string Text2 { get; set; }          // 卡名 / 关键词名 / 兵种名 / 事件名
    public int IntA { get; set; }             // 常量 / 计数器初值 / 序号
    public int IntB { get; set; }             // 副常量
    public bool FlagA { get; set; }           // 各种开关（IsCrest / IsExact / manualOnly …）
    public bool FlagB { get; set; }
    public bool FlagC { get; set; }
    public bool FlagD { get; set; }
    public bool FlagE { get; set; }
    public int IntC { get; set; }
    public string EnumC { get; set; }
    public string EnumA { get; set; }         // 枚举字面量（Zone / Owner / Mode / Op …）
    public string EnumB { get; set; }
    public string CardNameA { get; set; }     // 具名卡池（card("X", …)）

    // ---- 槽位 ----
    public List<Block> Stacks { get; set; } = new();          // StackSeq
    public List<Block> ElseStacks { get; set; } = new();      // if-else 的 else 支
    public List<List<Block>> Branches { get; set; } = new();  // mode 的多分支
    public Block Target { get; set; }                          // Target
    public Block Target2 { get; set; }                         // 第二个目标（变身/赋予等）
    public Block Number { get; set; }                          // Number
    public Block Number2 { get; set; }                         // 第二个数值
    public Block Condition { get; set; }                       // Condition

    // ---- 代价 / 触发附加 ----
    public List<(string kind, int amount)> Costs { get; set; } = new();
    public string ActiveZone { get; set; }
    public string DuringTurn { get; set; }

    public bool IsEmpty => string.IsNullOrEmpty(Opcode);
}

/// 一份积木文档 = 一张卡。
public sealed class CardBlockWorkspace
{
    /// 构筑期修正积木（不是能力，不挂在任何事件帽下）。
    public List<Block> DeckModBlocks { get; set; } = new();
    public int CardId { get; set; }
    public string Name { get; set; } = "";
    /// 子卡（纹章/信仰）的美术卡号。缺失会让四端同构比对断链：
    /// 原卡走 ArtCardId 打印成 #N，重建后 CardId=0 且 ArtCardId=0，只能退回卡名。
    public int SubArtCardId { get; set; }
    public string Kind { get; set; } = "Follower";

    /// 是否为 Token（衍生卡）。
    /// Token 只能由效果召唤 / 生成，不能直接进构筑。
    public bool IsToken { get; set; }
    public int Cost { get; set; }
    public int Attack { get; set; }
    public int Life { get; set; }
    public string Clan { get; set; }
    public List<string> Traits { get; set; } = new();

    /// 裸关键词（Ward / Rush …），编译成 PassiveAura 上的 Grant。
    public List<string> Keywords { get; set; } = new();

    /// 是否声明了融合（Fuse: …）。丢了它 Sinciro / Striker / Gear 全都不能融合。
    public bool HasFuse { get; set; }

    /// 融合材料筛选（可空 = 任意卡）。
    public Block FuseFilter { get; set; }

    public List<Block> Hats { get; set; } = new();

    public int AccelerateCost { get; set; } = -1;
    public List<Block> AccelerateHats { get; set; } = new();
    public int CrystallizeCost { get; set; } = -1;
    public List<Block> CrystallizeHats { get; set; } = new();
    public List<Block> CrestHats { get; set; } = new();
    public List<Block> FaithHats { get; set; } = new();
}
/// 积木形状表 + 面板目录 + 槽位校验。
public static class DiyBlockModel
{
    /// opcode → 形状。新增积木必须在这里登记，否则拖拽校验会静默放行。
    private static readonly Dictionary<string, BlockShape> Shapes = new(StringComparer.Ordinal)
    {
        // ---- 事件帽 ----
        ["hat_self_event"] = BlockShape.Hat,
        ["hat_watch_event"] = BlockShape.Hat,
        ["hat_passive"] = BlockShape.Hat,

        // ---- 控制流 ----
        ["c_if_else"] = BlockShape.C,
        ["c_repeat"] = BlockShape.C,
        ["c_repeat_until"] = BlockShape.C,
        ["c_mode"] = BlockShape.C,
        ["c_for_each"] = BlockShape.C,

        // ---- 动作 ----
        ["act_select"] = BlockShape.Stack,
        ["act_damage"] = BlockShape.Stack,
        ["act_split_damage"] = BlockShape.Stack,
        ["act_restore"] = BlockShape.Stack,
        ["act_full_restore"] = BlockShape.Stack,
        ["act_draw"] = BlockShape.Stack,
        ["act_summon"] = BlockShape.Stack,
        ["act_add_hand"] = BlockShape.Stack,
        ["act_copy"] = BlockShape.Stack,
        ["act_destroy"] = BlockShape.Stack,
        ["act_banish"] = BlockShape.Stack,
        ["act_discard"] = BlockShape.Stack,
        ["act_bounce"] = BlockShape.Stack,
        ["act_return_deck"] = BlockShape.Stack,
        ["act_move_to_board"] = BlockShape.Stack,
        ["act_buff"] = BlockShape.Stack,
        ["act_set_stats"] = BlockShape.Stack,
        ["act_swap_stats"] = BlockShape.Stack,
        ["act_mod_cost"] = BlockShape.Stack,
        ["act_grant_kw"] = BlockShape.Stack,
        // 118 轮新增的两个动作块与随机数胶囊
        ["act_reveal"] = BlockShape.Stack,
        ["act_damage_aura"] = BlockShape.Stack,
        ["num_rand"] = BlockShape.Pill,
        ["act_remove_kw"] = BlockShape.Stack,
        ["act_silence"] = BlockShape.Stack,
        ["act_evolve"] = BlockShape.Stack,
        ["act_super_evolve"] = BlockShape.Stack,
        ["act_mod_counter"] = BlockShape.Stack,
        ["act_transform"] = BlockShape.Stack,
        ["act_reanimate"] = BlockShape.Stack,
        ["act_gain_crest"] = BlockShape.Stack,
        ["act_replace_deck"] = BlockShape.Stack,
        ["act_invoke"] = BlockShape.Stack,
        ["act_grant_ability"] = BlockShape.Stack,
        ["act_grant_entity_ability"] = BlockShape.Stack,
        // 构筑期修正与卡池检索：需要参数但没有子动作，用胶囊形。
        ["act_deck_mod"] = BlockShape.Pill,
        ["act_discover"] = BlockShape.Stack,

        // ---- 胶囊 ----
        ["tgt_slot"] = BlockShape.Pill,
        ["tgt_leader"] = BlockShape.Pill,
        ["tgt_query"] = BlockShape.Pill,

        // ---- 表达式 ----
        ["bool_compare"] = BlockShape.Hex,
        ["bool_and"] = BlockShape.Hex,
        ["bool_or"] = BlockShape.Hex,
        ["bool_not"] = BlockShape.Hex,
        ["bool_has_kw"] = BlockShape.Hex,
        ["bool_has_trait"] = BlockShape.Hex,
        // 不登记的话 IsKnown 返回 false，形状退化成 Stack、UI 认不出，
        // 而编译/反编译逻辑其实都在 —— 表现为「积木面板里放不出来」。
        ["bool_has_pack"] = BlockShape.Hex,
        ["bool_has_clan"] = BlockShape.Hex,
        ["bool_has_state"] = BlockShape.Hex,
        ["bool_has_card_name"] = BlockShape.Hex,
        ["bool_exists"] = BlockShape.Hex,
        ["bool_true"] = BlockShape.Hex,

        ["num_const"] = BlockShape.Pill,
        ["num_counter"] = BlockShape.Pill,
        ["num_prop"] = BlockShape.Pill,
        ["num_count"] = BlockShape.Pill,
        ["num_max_group"] = BlockShape.Pill,
        ["num_arith"] = BlockShape.Hex,
        ["num_sum"] = BlockShape.Pill,
        ["num_distinct"] = BlockShape.Pill,
        ["num_cond"] = BlockShape.Pill,
        ["num_extreme"] = BlockShape.Pill,
        ["act_mark_victory"] = BlockShape.Stack,
    };

    public static BlockShape ShapeOf(string opcode)
        => Shapes.TryGetValue(opcode ?? "", out var s) ? s : BlockShape.Stack;

    public static bool IsKnown(string opcode) => Shapes.ContainsKey(opcode ?? "");

    /// 积木面板目录。
    public static BlockPalette GetAvailableBlocks(GameSchema schema)
    {
        return new BlockPalette
        {
            Traits = Names(schema?.Traits),
            Counters = Names(schema?.Counters),
            Keywords = Names(schema?.Keywords),
            Clans = Names(schema?.Clans),
            Opcodes = Shapes.Keys.OrderBy(x => x).ToList(),
        };
    }

    private static List<string> Names<T>(Core.SymbolRegistry<T> reg)
        => reg == null
           ? new List<string>()
           : reg.All.Select(x => x.Name)
                  .Where(x => !string.IsNullOrEmpty(x))
                  .Distinct()
                  .OrderBy(x => x, StringComparer.Ordinal)
                  .ToList();
}

/// 面板目录（UI 直接绑定它生成下拉项）。
public sealed class BlockPalette
{
    public List<string> Traits { get; set; } = new();
    public List<string> Counters { get; set; } = new();
    public List<string> Keywords { get; set; } = new();
    public List<string> Clans { get; set; } = new();
    public List<string> Opcodes { get; set; } = new();
}

/// 编译结果（错误信息精确到积木 id，便于 UI 高亮那一块）。
public sealed class BlockCompileResult
{
    public CardDef Def { get; set; }
    public List<string> Errors { get; } = new();

    /// 构筑期修正积木收集到的词条。
    /// 所以不能混进能力体，必须由这里单独回传给 CardDef.DeckModifiers。
    public List<DeckBuildModifier> DeckModsOut { get; } = new();

    public bool Ok => Errors.Count == 0 && Def != null;

    public void Fail(Block b, string msg)
        => Errors.Add("积木[" + (b?.Id ?? "?") + " " + (b?.Opcode ?? "?") + "]：" + msg);
}
/// 积木树 → CardDef。
public sealed class DiyBlockCompiler
{
    private readonly GameSchema _schema;
    private readonly Lang.Lexicon _lex;
    private readonly BlockCompileResult _res = new();

    /// 本次编译出的子卡，供「获得纹章」节点在构造时内嵌。
    private CardDef _pendingCrest;
    private CardDef _pendingFaith;

    public DiyBlockCompiler(GameSchema schema, Lang.Lexicon lexicon = null)
    {
        _schema = schema;
        _lex = lexicon;
    }

    /// 卡名 → 卡号。

    /// 按卡号补卡名。
    private string ResolveCardName(int cardId, string fallback)
    {
        if (cardId > 0 && _lex != null && _lex.TryGetCardName(cardId, out var nm)
            && !string.IsNullOrWhiteSpace(nm))
            return nm;
        return fallback ?? "";
    }

    private int CardIdOf(string name)
    {
        if (string.IsNullOrWhiteSpace(name) || _lex == null) return 0;
        return _lex.TryGetCardId(name.Trim(), out var id) ? id : 0;
    }

    public BlockCompileResult Compile(CardBlockWorkspace doc)
    {
        if (doc == null) { _res.Errors.Add("文档为空"); return _res; }

        // 先编纹章/信仰子卡：本体的「获得纹章」节点需要在构造时就把 CrestDef 填进去。
        // 运行期 GainCrest 建出的是一个没有任何能力的同名声望壳。
        _pendingCrest = BuildSub(0, doc.CrestHats, CardKind.Crest, doc, force: true);
        _pendingFaith = BuildSub(0, doc.FaithHats, CardKind.Faith, doc, force: true);

        // 构筑期修正块先处理：它们不是能力，只往 DeckModsOut 收集。
        foreach (var blk in doc.DeckModBlocks ?? new List<Block>())
        {
            if (blk?.Opcode != "act_deck_mod") continue;
            CompileDeckMod(blk);
        }

        var abilities = new List<AbilityDef>();

        // 关键词分两种编码，与 EnglishCompiler 同口径：
        // Substring 掉了，导致「1回合可攻击N次」实战退化成默认 1 次。
        var innateKeywords = new List<SymbolId<KeywordTag>>();
        foreach (var rawKw in (doc.Keywords ?? new List<string>()).Where(k => !string.IsNullOrWhiteSpace(k)))
        {
            string kwName = rawKw.Trim();
            NumExpr kwVal = null;
            int lp = kwName.IndexOf('(');
            if (lp > 0 && kwName.EndsWith(")"))
            {
                if (int.TryParse(kwName.Substring(lp + 1, kwName.Length - lp - 2), out int n))
                    kwVal = NumExpr.Const(n);
                kwName = kwName.Substring(0, lp).Trim();
            }

            var kwSym = _schema.Keyword(kwName);
            if (!kwSym.IsValid) continue;

            if (kwVal == null)
            {
                if (!innateKeywords.Contains(kwSym)) innateKeywords.Add(kwSym);
                continue;
            }

            abilities.Add(new AbilityDef
            {
                Trigger = new TriggerSpec { Event = CoreEvent.PassiveAura },
                Condition = BoolExpr.True,
                Body = new List<EffectNode>
                {
                    new ModifyKeywordNode
                    {
                        Target = TargetSpec.Self, Op = KeywordOp.Grant,
                        Keyword = kwSym, Value = kwVal,
                    },
                },
            });
        }

        foreach (var hat in doc.Hats ?? new List<Block>())
        {
            var ab = CompileHat(hat);
            if (ab != null) abilities.Add(ab);
        }

        var def = new CardDef
        {
            CardId = doc.CardId,
            Name = doc.Name,
            Kind = ParseKind(doc.Kind),
            // Token 标记必须在积木端往返中保留：
            // 丢一次就把衍生卡变成可进构筑的普通卡。
            IsToken = doc.IsToken,
            BaseCost = doc.Cost,
            BaseAttack = doc.Attack,
            BaseLife = doc.Life,
            Abilities = abilities,
            InnateKeywords = innateKeywords,
            Traits = (doc.Traits ?? new List<string>()).Select(t => _schema.Trait(t)).ToList(),
            Clan = string.IsNullOrEmpty(doc.Clan) ? SymbolId<ClanTag>.Invalid : _schema.Clan(doc.Clan),
            HasFuse = doc.HasFuse,
            FuseMaterialFilter = doc.HasFuse ? CompileTarget(doc.FuseFilter) : null,
            AccelerateDef = BuildSub(doc.AccelerateCost, doc.AccelerateHats, CardKind.Spell, doc),
            CrystallizeDef = BuildSub(doc.CrystallizeCost, doc.CrystallizeHats, CardKind.Amulet, doc),
            CrestDef = _pendingCrest,
            FaithDef = _pendingFaith,
            // 构筑期修正词条：编译期由 act_deck_mod 收集，不在能力体里。
            DeckModifiers = new List<DeckBuildModifier>(_res.DeckModsOut),
        };

        _res.Def = _res.Errors.Count == 0 ? def : null;
        return _res;
    }

    private CardDef BuildSub(int cost, List<Block> hats, CardKind kind, CardBlockWorkspace doc, bool force = false)
    {
        if (!force && (hats == null || hats.Count == 0)) return null;
        if (force && (hats == null || hats.Count == 0)) return null;

        var abil = new List<AbilityDef>();
        foreach (var h in hats)
        {
            var ab = CompileHat(h);
            if (ab != null) abil.Add(ab);
        }
        return new CardDef
        {
            CardId = 0, ArtCardId = doc.SubArtCardId, Name = doc.Name, Kind = kind, BaseCost = Math.Max(0, cost),
            Abilities = abil,
            Traits = (doc.Traits ?? new List<string>()).Select(t => _schema.Trait(t)).ToList(),
        };
    }

    /// 把一块 act_deck_mod 积木转成 DeckBuildModifier 并收集。
    private void CompileDeckMod(Block b)
    {
        var kind = b.Text switch
        {
            "size" => DeckModKind.ModifyDeckSize,
            "leader_life" => DeckModKind.ModifyLeaderStartLife,
            "hand" => DeckModKind.ModifyStartingHandSize,
            "ep" => DeckModKind.ModifyStartEvolvePoints,
            "sep" => DeckModKind.ModifyStartEvolvePoints,
            "self_copy" => DeckModKind.OverrideSelfCopyLimit,
            "allow_clan_fixed" => DeckModKind.AllowSpecificClan,
            "allow_clan_choose" => DeckModKind.AllowChosenClans,
            _ => DeckModKind.ModifyDeckSize,
        };

        bool isSep = b.Text == "sep";
        _res.DeckModsOut.Add(new DeckBuildModifier
        {
            Kind = kind,
            Value = isSep ? 0 : b.IntA,
            Value2 = isSep ? b.IntA : 0,
            TargetClan = b.CardNameA ?? "",
            StackPerCopy = b.FlagA,
            ExclusiveGroup = b.Text2 ?? "",
        });
    }

    private static CardKind ParseKind(string s) => s switch
    {
        "Spell" => CardKind.Spell,
        "Amulet" => CardKind.Amulet,
        "Crest" => CardKind.Crest,
        "Faith" => CardKind.Faith,
        _ => CardKind.Follower,
    };

    // ---------------------------------------------------------------- 帽子

    private AbilityDef CompileHat(Block hat)
    {
        if (hat == null || hat.IsEmpty) return null;

        CoreEvent ev;
        TargetSpec subject = null;

        switch (hat.Opcode)
        {
            case "hat_self_event":
                ev = EventOf(hat.Text);
                break;
            case "hat_watch_event":
                ev = EventOf(hat.Text);
                subject = CompileTarget(hat.Target);
                break;
            case "hat_passive":
                ev = CoreEvent.PassiveAura;
                break;
            default:
                _res.Fail(hat, "不是事件帽积木");
                return null;
        }

        var costs = new List<CostSpec>();
        foreach (var (kind, amount) in hat.Costs ?? new List<(string, int)>())
        {
            costs.Add(new CostSpec
            {
                Kind = kind switch
                {
                    "necromancy" => CostKind.Necromance,
                    "earth_rite" => CostKind.DestroyAlly,
                    "combo" => CostKind.TurnPlayCount,
                    "rally" => CostKind.MatchPlayCount,
                    "countdown" => CostKind.Countdown,
                    _ => CostKind.UsePp,
                },
                Amount = NumExpr.Const(amount),
                // Label 决定「爆能强化」与「启动」的区别：
                // 丢了它，Enhance(4) 会被当成普通启动费，爆能强化整条机制失效。
                Label = kind == "enhance" ? "enhance"
                      : kind == "engage" ? "engage"
                      : kind == "necromancy" ? "necromancy"
                      : kind == "earth_rite" ? "earth_rite"
                      : kind == "combo" ? "combo"
                      : kind == "rally" ? "rally"
                      : kind == "countdown" ? "countdown"
                      : "",
            });
        }

        var trig = new TriggerSpec
        {
            Event = ev,
            SubjectFilter = subject,
            ManualEvolveOnly = hat.FlagA,
            // 与反编译侧的 FlagB 成对：漏了这条，往返就把 IsFanfare 抹平成 false。
            // hat_self_event 上的 OnPlay 就是入场曲（与 CNL 的「Fanfare:」对齐）。
            IsFanfare = hat.FlagB,
            // 并列事件（打出**或融合**）与每回合次数上限都是运行期判定依据：
            // 丢了 MaxTriggersPerTurn，「每回合一次」会变成每次触发。
            SecondaryEvent = string.IsNullOrEmpty(hat.EnumB) ? null : EventOf(hat.EnumB),
            // 缺省是 0（= 不限制）。写成 1 会把所有能力都限制成「每回合一次」，
            // 而卡面文字完全看不出差别。
            MaxTriggersPerTurn = hat.IntA,
            ActiveZone = hat.ActiveZone switch
            {
                "Hand" => ActiveZoneScope.Hand,
                "Deck" => ActiveZoneScope.Deck,
                "ExArea" => ActiveZoneScope.ExArea,
                _ => ActiveZoneScope.Board,
            },
            DuringTurn = hat.DuringTurn switch
            {
                "Self" => TurnOwnerScope.Self,
                "Opponent" => TurnOwnerScope.Opponent,
                _ => TurnOwnerScope.Any,
            },
        };

        var body = CompileStackList(hat.Stacks);
        var cond = CompileCond(hat.Condition);

        return new AbilityDef
        {
            Trigger = trig,
            Condition = cond ?? BoolExpr.True,
            Costs = costs,
            Body = body,
        };
    }

    private List<EffectNode> CompileStackList(List<Block> blocks)
    {
        var list = new List<EffectNode>();
        foreach (var b in blocks ?? new List<Block>())
        {
            var n = CompileStack(b);
            if (n != null) list.Add(n);
        }
        return list;
    }

    private EffectNode CompileStack(Block b)
    {
        if (b == null || b.IsEmpty) return null;

        switch (b.Opcode)
        {
            case "c_if_else":
            {
                var cond = CompileCond(b.Condition);
                if (cond == null) { _res.Fail(b, "if 缺少条件"); return null; }
                return new ConditionalNode
                {
                    Condition = cond,
                    Then = CompileStackList(b.Stacks),
                    Else = CompileStackList(b.ElseStacks),
                };
            }
            case "c_repeat":
            {
                var n = CompileNumber(b.Number);
                return new LoopNode
                {
                    Kind = LoopKind.Times,
                    Count = n ?? NumExpr.Const(1),
                    Body = CompileStackList(b.Stacks),
                };
            }
            case "c_repeat_until":
            {
                var cond = CompileCond(b.Condition);
                return new LoopNode
                {
                    Kind = LoopKind.RepeatUntil,
                    Until = cond ?? BoolExpr.True,
                    Body = CompileStackList(b.Stacks),
                };
            }
            case "c_for_each":
            {
                var coll = CompileTarget(b.Target);
                return new LoopNode
                {
                    Kind = LoopKind.ForEach,
                    Collection = coll ?? TargetSpec.Self,
                    Body = CompileStackList(b.Stacks),
                    MaxIterations = 30,
                };
            }
            case "c_mode":
            {
                var opts = new List<IReadOnlyList<EffectNode>>();
                foreach (var br in b.Branches ?? new List<List<Block>>())
                    opts.Add(CompileStackList(br));
                return new BranchModeNode
                {
                    Kind = b.EnumA switch
                    {
                        "Random" => ModeDispatchKind.Random,
                        "Sequence" => ModeDispatchKind.Sequence,
                        "RandomUnused" => ModeDispatchKind.RandomUnused,
                        "SequenceUnused" => ModeDispatchKind.SequenceUnused,
                        _ => ModeDispatchKind.Choose,
                    },
                    // 优先读 Number 槽位：PickCount 可能是动态表达式
                    // （「发动 Y 个，Y 为此卡费用」），只读 IntA 会把它压成常数。
                    PickCount = CompileNumber(b.Number) ?? NumExpr.Const(Math.Max(1, b.IntA)),
                    Options = opts,
                };
            }

            case "act_select":
            {
                var t = CompileTarget(b.Target);
                if (t == null) { _res.Fail(b, "select 缺少目标胶囊"); return null; }
                return new SelectTargetNode { Target = t, OutSlot = b.Text ?? TargetSpec.SlotSelected };
            }

            case "act_damage":
                return new DealDamageNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Amount = CompileNumber(b.Number) ?? NumExpr.Const(0),
                    IsAbility = true,
                };

            case "act_split_damage":
                return new DealDamageNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Amount = CompileNumber(b.Number) ?? NumExpr.Const(0),
                    IsSplit = true,
                    IsAbility = true,
                };

            case "act_restore":
                return new RestoreLifeNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Amount = CompileNumber(b.Number) ?? NumExpr.Const(0),
                };

            case "act_full_restore":
                return new RestoreLifeNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    FullRestore = true,
                };

            case "act_draw":
                return new MoveZoneNode
                {
                    Target = new TargetSpec
                    {
                        SourceKind = TargetSourceKind.Zone, Owner = ZoneScope.Self, Zone = ZoneRef.Deck,
                        Mode = SelectMode.First, Count = CompileNumber(b.Number) ?? NumExpr.Const(1),
                    },
                    ToZone = ZoneRef.Hand,
                };

            case "act_summon":
            case "act_add_hand":
            case "act_gain_crest":
            {
                bool isCrest = b.Opcode == "act_gain_crest";
                // ToOwner 必须来自积木：Slaus 的「给**对手**贴纹章」写成固定 Self，
                // 往返后就成了「给自己贴纹章」，而卡面中文一模一样。
                var owner = b.EnumA switch
                {
                    "Opponent" => ZoneScope.Opponent,
                    "Any" => ZoneScope.Any,
                    _ => ZoneScope.Self,
                };
                int spawnId = isCrest ? 0 : (b.IntB != 0 ? b.IntB : CardIdOf(b.Text));
                return new SpawnCardNode
                {
                    // 纹章/信仰是**独立实体**，不继承主人卡的卡号：
                    // 给了主人卡号，运行期会按那个卡号去建实体，拿到的却是主人卡本身。
                    CardId = spawnId,
                    // 积木端只填卡号，这里按卡号补名，否则渲染会印出「同名卡牌」。
                    CardName = ResolveCardName(spawnId, b.Text),
                    Count = CompileNumber(b.Number) ?? NumExpr.Const(1),
                    // 纹章落在纹章区，不是战场。写成 Board 会让它在战场上占一个格子，
                    // 而且同名唯一/区域上限这些纹章规则全部失效。
                    ToZone = isCrest ? ZoneRef.CrestArea
                           : b.Opcode == "act_add_hand" ? ZoneRef.Hand : ZoneRef.Board,
                    IsCrest = isCrest,
                    ToOwner = owner,
                    // 纹章节点内嵌子卡定义，否则运行期建出的纹章没有能力。
                    CrestDef = isCrest
                        ? (b.Text == (_pendingFaith?.Name ?? "") ? _pendingFaith : _pendingCrest)
                        : null,
                };
            }

            case "act_destroy":
                return MoveTo(b, ZoneRef.Cemetery, true);
            case "act_banish":
                return MoveTo(b, ZoneRef.Banished, false);
            case "act_discard":
                return MoveTo(b, ZoneRef.Cemetery, false);
            case "act_bounce":
                return MoveTo(b, ZoneRef.Hand, false);
            case "act_return_deck":
                return MoveTo(b, ZoneRef.Deck, false);
            case "act_move_to_board":
                return MoveTo(b, ZoneRef.Board, false);

            case "act_buff":
                return new ModifyStatsNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = StatModOp.Add,
                    Attack = CompileNumber(b.Number),
                    Life = CompileNumber(b.Number2),
                    Duration = ParseDuration(b.EnumB),
                };

            case "act_set_stats":
                return new ModifyStatsNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = StatModOp.Set,
                    Attack = CompileNumber(b.Number),
                    Life = CompileNumber(b.Number2),
                    Duration = ParseDuration(b.EnumB),
                };

            case "act_swap_stats":
                return new ModifyStatsNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = StatModOp.Swap,
                };

            case "act_mod_cost":
                return new ModifyCostNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = b.EnumA switch
                    {
                        "Halve" => CostModOp.Halve,
                        "Set" => CostModOp.Set,
                        _ => CostModOp.Add,
                    },
                    Value = CompileNumber(b.Number) ?? NumExpr.Const(0),
                    Duration = ParseDuration(b.EnumB),
                };

            case "act_reveal":
                return new RevealCardNode { Target = CompileTarget(b.Target) ?? TargetSpec.Self };

            case "act_damage_aura":
            {
                System.Enum.TryParse<DamageAuraKind>(b.EnumA ?? "", out var dk);
                System.Enum.TryParse<DamageSourceMask>(b.EnumB ?? "", out var dsm);
                if (dsm == DamageSourceMask.None) dsm = DamageSourceMask.All;
                return new DamageModifierNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Kind = dk,
                    SourceMask = dsm,
                    Amount = CompileNumber(b.Number),
                    IsReduction = b.EnumC != "0",
                };
            }

            case "act_grant_kw":
                return new ModifyKeywordNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = KeywordOp.Grant,
                    Keyword = _schema.Keyword(b.Text ?? ""),
                    Value = CompileNumber(b.Number),
                    Duration = ParseDuration(b.EnumB),
                };

            case "act_remove_kw":
                return new ModifyKeywordNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = KeywordOp.Remove,
                    Keyword = _schema.Keyword(b.Text ?? ""),
                };

            case "act_silence":
                return new ModifyKeywordNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = KeywordOp.SilenceAll,
                };

            case "act_evolve":
            case "act_super_evolve":
                return new EvolveNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    IsSuperEvolve = b.Opcode == "act_super_evolve",
                };

            case "act_mod_counter":
            {
                var delta = CompileNumber(b.Number) ?? NumExpr.Const(1);
                if (b.FlagA) delta = NumExpr.Sub(NumExpr.Const(0), delta);
                return new ModifyCounterNode
                {
                    Target = b.Target != null ? CompileTarget(b.Target) : null,
                    Owner = ZoneScope.Self,
                    Counter = _schema.Counter(b.Text ?? ""),
                    // Op 必须保留：「信仰初始值为 0」是 Set，「+1」是 Add。
                    // 把 Set 统一写成 Add，初值语义就变了（Set 0 表示清空，Add 0 什么都不做）。
                    Op = b.EnumA switch
                    {
                        "Set" => CounterOp.Set,
                        "Fill" => CounterOp.Fill,
                        _ => CounterOp.Add,
                    },
                    Delta = delta,
                };
            }

            case "act_transform":
            {
                // DoTransform 只认 IntoCardId：没有它，变身是彻底的空操作。
                int intoId = b.IntB != 0 ? b.IntB : CardIdOf(b.Text);
                return new TransformNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    IntoCardId = intoId,
                    // 同 SpawnCardNode：积木端只填卡号，这里按卡号补名。
                    IntoCardName = ResolveCardName(intoId, b.Text),
                };
            }

            case "act_reanimate":
                // 用唯一标准构造：手写这条节点会漏掉 9 个字段里的某几个，
                // 而漏掉的后果是召唤出一个 CardId=0 的白壳。
                return ReanimateHelper.Build(CompileNumber(b.Number) ?? NumExpr.Const(0));

            case "act_replace_deck":
                return new ReplaceDeckNode { DeckName = b.Text ?? "", Owner = ZoneScope.Self };

            case "act_mark_victory":
                // Mjerrabaine 纹章的胜负改判：把牌库标记为「含胜利的卡牌」。
                return new MarkVictoryCardNode { Owner = ZoneScope.Self };

            case "act_invoke":
                // Target 缺了就是空操作：DoInvoke 第一行 Resolve(n.Target)。
                return new InvokeAbilityNode
                {
                    Event = EventOf(b.Text),
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                };

            case "act_copy":
                // 复制体：SourceKind 必须是 CopyOfTarget，否则运行期会去 SpawnCard(0)。
                return new SpawnCardNode
                {
                    SourceKind = CardSourceKind.CopyOfTarget,
                    CopyFrom = CompileTarget(b.Target) ?? TargetSpec.Self,
                    IsExactCopy = b.FlagA,
                    Count = CompileNumber(b.Number) ?? NumExpr.Const(1),
                    ToZone = b.EnumA == "Hand" ? ZoneRef.Hand : ZoneRef.Board,
                    ToOwner = ZoneScope.Self,
                };

            case "act_discover":
            {
                return new SpawnCardNode
                {
                    SourceKind = CardSourceKind.PoolQuery,
                    CopyFrom = CompileTarget(b.Target) ?? new TargetSpec
                    {
                        Zone = ZoneRef.CardPool, Mode = SelectMode.Choose,
                    },
                    ToZone = b.EnumA switch
                    {
                        "board" => ZoneRef.Board,
                        "deck" => ZoneRef.Deck,
                        "exarea" => ZoneRef.ExArea,
                        _ => ZoneRef.Hand,
                    },
                    ToOwner = ZoneScope.Self,
                    Count = NumExpr.Const(b.IntA > 0 ? b.IntA : 1),
                    OfferCount = b.IntB > 0 ? b.IntB : 3,
                };
            }

            case "act_grant_entity_ability":
            {
                // 给**实体**授予能力（不是给计数器）。
                // 与 GrantCounterAbilityNode 是两种节点，不能合并。
                return new GrantAbilityNode
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Granted = CompileGrantedAbility(b),
                    Duration = b.EnumA switch
                    {
                        "ThisTurn" => DurationKind.ThisTurn,
                        "UntilEndOfOpponentTurn" => DurationKind.UntilEndOfOpponentTurn,
                        _ => DurationKind.Permanent,
                    },
                };
            }

            case "act_grant_ability":
            {
                return new GrantCounterAbilityNode
                {
                    Counter = _schema.Counter(b.Text ?? ""),
                    Granted = CompileGrantedAbility(b),
                };
            }

            default:
                _res.Fail(b, "未知动作积木");
                return null;
        }
    }

    /// Duration 字面量 → DurationKind。
    private static DurationKind ParseDuration(string s) => s switch
    {
        "ThisTurn" => DurationKind.ThisTurn,
        "UntilEndOfOpponentTurn" => DurationKind.UntilEndOfOpponentTurn,
        "ThisMatch" => DurationKind.ThisMatch,
        _ => DurationKind.Permanent,
    };

    /// 还原被授予的能力：优先按整条事件帽解析，兼容旧的纯动作写法。
    private AbilityDef CompileGrantedAbility(Block b)
    {
        if (b?.Stacks != null && b.Stacks.Count == 1 && b.Stacks[0].Shape == BlockShape.Hat)
        {
            var ab = CompileHat(b.Stacks[0]);
            if (ab != null) return ab;
        }
        return new AbilityDef
        {
            Trigger = new TriggerSpec { Event = EventOf(b?.Text ?? "PassiveAura") },
            Body = b?.Stacks != null && b.Stacks.Count > 0
                ? CompileStackList(b.Stacks)
                : new List<EffectNode>(),
        };
    }

    private EffectNode MoveTo(Block b, ZoneRef zone, bool destroy)
        => new MoveZoneNode
        {
            Target = CompileTarget(b.Target) ?? TargetSpec.Self,
            ToZone = zone,
            IsDestroy = destroy,
        };

    // ---------------------------------------------------------------- 胶囊

    private TargetSpec CompileTarget(Block b)
    {
        if (b == null || b.IsEmpty) return null;

        switch (b.Opcode)
        {
            case "tgt_slot":
                return new TargetSpec { SourceKind = TargetSourceKind.Slot, Slot = b.Text ?? TargetSpec.SlotSelf };

            case "tgt_leader":
                return new TargetSpec
                {
                    SourceKind = TargetSourceKind.Zone,
                    Owner = b.EnumA switch
                    {
                        "Opponent" => ZoneScope.Opponent,
                        "Any" => ZoneScope.Any,
                        _ => ZoneScope.Self,
                    },
                    Zone = ZoneRef.Leader,
                    Mode = SelectMode.All,
                };

            case "tgt_query":
            {
                var parts = new List<BoolExpr>();
                var cond = CompileCond(b.Condition);
                if (cond != null && !(cond is ConstBoolExpr cb0 && cb0.Value)) parts.Add(cond);

                // 卡种、排除自己、附加条件三者是并列的，必须都能回到 Where。
                if (!string.IsNullOrEmpty(b.Text))
                {
                    parts.Add(new HasKindExpr
                    {
                        Kind = b.Text switch
                        {
                            "Follower" => CardKind.Follower,
                            "Spell" => CardKind.Spell,
                            "Amulet" => CardKind.Amulet,
                            _ => CardKind.Follower,
                        },
                        Of = TargetSpec.Item,
                    });
                }
                if (b.FlagA)
                {
                    parts.Add(new NotSameEntityExpr
                    {
                        ExcludeSlot = TargetSpec.SlotExcludeTriggerOrSelf,
                        Of = TargetSpec.Item,
                    });
                }

                BoolExpr where = parts.Count == 0 ? BoolExpr.True
                    : parts.Count == 1 ? parts[0] : new AndExpr(parts);

                var mode = b.EnumA switch
                {
                    "Random" => SelectMode.Random,
                    "Choose" => SelectMode.Choose,
                    "First" => SelectMode.First,
                    _ => SelectMode.All,
                };

                return new TargetSpec
                {
                    SourceKind = string.IsNullOrEmpty(b.CardNameA) ? TargetSourceKind.Zone : TargetSourceKind.CardId,
                    // 卡号必须填：CardId==0 时历史池筛选会退化成「任意卡」。
                    CardId = string.IsNullOrEmpty(b.CardNameA) ? 0 : CardIdOf(b.CardNameA),
                    CardName = b.CardNameA ?? "",
                    IncludeLeader = b.FlagB,
                    DuplicatesOnly = b.FlagC,
                    Sort = string.IsNullOrEmpty(b.EnumC) ? SortKey.None
                         : (Enum.TryParse<SortKey>(b.EnumC, true, out var sk2) ? sk2 : SortKey.None),
                    SortDescending = b.FlagD,
                    DistinctByName = b.FlagE,
                    TopN = b.IntC,
                    History = b.EnumB switch
                    {
                        "DestroyedThisMatch" => HistoryScope.DestroyedThisMatch,
                        "DestroyedThisTurn" => HistoryScope.DestroyedThisTurn,
                        "EnteredThisMatch" => HistoryScope.EnteredThisMatch,
                        _ => HistoryScope.None,
                    },
                    Owner = (b.IntB & 1) == 1 ? ZoneScope.Opponent
                          : (b.IntB & 2) == 2 ? ZoneScope.Any : ZoneScope.Self,
                    Zone = b.IntA switch
                    {
                        1 => ZoneRef.Hand,
                        2 => ZoneRef.Deck,
                        3 => ZoneRef.Cemetery,
                        4 => ZoneRef.Banished,
                        5 => ZoneRef.Leader,
                        6 => ZoneRef.CrestArea,
                        7 => ZoneRef.ExArea,
                        // 外部池：缺这两支会静默回落成 Board。
                        8 => ZoneRef.CardPool,
                        9 => ZoneRef.GlobalPool,
                        _ => ZoneRef.Board,
                    },
                    Mode = mode,
                    Count = mode == SelectMode.All ? null : CompileNumber(b.Number),
                    Where = where,
                };
            }

            default:
                _res.Fail(b, "不是目标胶囊");
                return null;
        }
    }

    private BoolExpr CompileCond(Block b)
    {
        if (b == null || b.IsEmpty) return null;

        switch (b.Opcode)
        {
            case "bool_true": return BoolExpr.True;
            case "bool_compare":
                return new CompareExpr
                {
                    Left = CompileNumber(b.Number),
                    Op = b.EnumA switch
                    {
                        "Le" => CompareOp.Le,
                        "Eq" => CompareOp.Eq,
                        "Gt" => CompareOp.Gt,
                        "Lt" => CompareOp.Lt,
                        _ => CompareOp.Ge,
                    },
                    Right = CompileNumber(b.Number2),
                };
            case "bool_and":
            case "bool_not":
            case "bool_or":
            {
                var items = new List<BoolExpr>();
                foreach (var x in b.Stacks ?? new List<Block>())
                {
                    var c = CompileCond(x);
                    if (c != null) items.Add(c);
                }
                if (b.Opcode == "bool_not")
                    return items.Count > 0 ? new NotExpr(items[0]) : null;
                if (items.Count == 0) return null;
                return b.Opcode == "bool_and" ? new AndExpr(items) : new OrExpr(items);
            }
            case "bool_has_kw":
                return new HasKeywordExpr
                {
                    Keyword = _schema.Keyword(b.Text ?? ""),
                    Of = CompileTarget(b.Target) ?? TargetSpec.Item,
                };
            case "bool_has_trait":
                return new HasTraitExpr
                {
                    Trait = _schema.Trait(b.Text ?? ""),
                    Of = CompileTarget(b.Target) ?? TargetSpec.Item,
                };
            // 发现的卡包/职业筛选。缺这两支会让积木端造不出
            // 「只从某卡包/某职业发现」的卡 —— 而脚本端与表单端都能造。
            case "bool_has_card_name":
                // 具名卡过滤（"Fuse: Ominous Artifact β" / "not named X"）。
                // 不支持的话这类卡切到积木视图会直接报「积木不支持条件」。
                return new HasCardNameExpr
                {
                    CardId = b.IntA != 0 ? b.IntA : CardIdOf(b.Text),
                    CardName = b.Text ?? "",
                    Of = CompileTarget(b.Target) ?? TargetSpec.Item,
                };

            case "bool_has_pack":
                return new HasPackExpr
                {
                    PackId = b.Text ?? "",
                    Of = CompileTarget(b.Target) ?? TargetSpec.Item,
                };
            case "bool_has_clan":
            {
                var txt = b.Text ?? "";
                if (string.Equals(txt, "self", StringComparison.OrdinalIgnoreCase))
                    return new HasClanExpr { IsSelfClan = true, Of = CompileTarget(b.Target) ?? TargetSpec.Item };

                var names = txt.Split('|', StringSplitOptions.RemoveEmptyEntries);
                if (names.Length > 1)
                    return new HasClanExpr
                    {
                        Clans = names.Select(x => _schema.Clan(x.Trim())).ToList(),
                        Of = CompileTarget(b.Target) ?? TargetSpec.Item,
                    };

                return new HasClanExpr
                {
                    Clan = _schema.Clan(txt),
                    Of = CompileTarget(b.Target) ?? TargetSpec.Item,
                };
            }
            case "bool_has_state":
                return new HasStateExpr
                {
                    State = b.EnumA switch
                    {
                        "Evolved" => Core.UnitState.Evolved,
                        "SuperEvolved" => Core.UnitState.SuperEvolved,
                        "Damaged" => Core.UnitState.Damaged,
                        "HasFuse" => Core.UnitState.HasFuse,
                        "HasLastWords" => Core.UnitState.HasLastWords,
                        "HasOnSpellboost" => Core.UnitState.HasOnSpellboost,
                        _ => Core.UnitState.Damaged,
                    },
                    // Of 必须还原：能力级条件判的是 $self，where 里判的是 $item。
                    // 因为触发那一刻作用域里只有 $self，$item 是空的。
                    Of = CompileTarget(b.Target) ?? TargetSpec.Item,
                };
            case "bool_exists":
                return new ExistsExpr
                {
                    Target = CompileTarget(b.Target) ?? TargetSpec.Self,
                    Op = CompareOp.Ge,
                    Count = CompileNumber(b.Number) ?? NumExpr.Const(1),
                };
            default:
                _res.Fail(b, "未知条件积木");
                return null;
        }
    }

    private NumExpr CompileNumber(Block b)
    {
        if (b == null || b.IsEmpty) return null;

        switch (b.Opcode)
        {
            case "num_const": return NumExpr.Const(b.IntA);
            case "num_rand":
                // IntA = 下界, IntB = 上界, IntC = 变量槽(0=X 1=Y 2=Z)
                return NumExpr.RandRange(b.IntA, b.IntB, b.IntC);
            case "num_counter": return NumExpr.Ctr(_schema.Counter(b.Text ?? ""));
            case "num_prop":
            {
                // 用 TryParse 覆盖**全部** StatKey：只列三种会让 BaseCost /
                // 而卡面中文完全一样（都读「攻击力」以外的词）。
                var sk = Enum.TryParse<StatKey>(b.EnumA, true, out var parsedSk)
                    ? parsedSk : StatKey.Attack;
                // Of 必须还原：缺省是 $item（筛选上下文），但「X = 本卡攻击力」用的是 $self。
                return NumExpr.Prop(sk, CompileTarget(b.Target) ?? TargetSpec.Item);
            }
            case "num_count":
                return NumExpr.CountOf(CompileTarget(b.Target) ?? TargetSpec.Self);
            case "num_max_group":
                return new NumExpr { Op = NumOp.MaxGroupSize, Of = CompileTarget(b.Target) ?? TargetSpec.Self };
            case "num_arith":
            {
                var l = CompileNumber(b.Number);
                var r = CompileNumber(b.Number2);
                if (l == null) return r;
                if (r == null) return l;
                return b.EnumA switch
                {
                    "Sub" => NumExpr.Sub(l, r),
                    "Mul" => NumExpr.Mul(l, r),
                    "Div" => NumExpr.Div(l, r),
                    _ => NumExpr.Add(l, r),
                };
            }
            case "num_sum":
            {
                var sk = Enum.TryParse<StatKey>(b.EnumA, true, out var parsedSk) ? parsedSk : StatKey.Cost;
                return NumExpr.SumOf(CompileTarget(b.Target) ?? TargetSpec.Self, sk);
            }
            case "num_distinct":
                return new NumExpr { Op = NumOp.DistinctCount, Of = CompileTarget(b.Target) ?? TargetSpec.Self };
            case "num_cond":
                return new NumExpr
                {
                    Op = NumOp.Cond,
                    Cond = CompileCond(b.Condition),
                    Then = CompileNumber(b.Number),
                    Else = CompileNumber(b.Number2),
                };
            case "num_extreme":
            {
                bool takeMax = b.EnumA == "Max";
                var l = CompileNumber(b.Number) ?? NumExpr.Const(0);
                var r = CompileNumber(b.Number2) ?? NumExpr.Const(0);
                return new NumExpr { Op = NumOp.Extreme, TakeMax = takeMax, Args = new[] { l, r } };
            }
            default:
                _res.Fail(b, "不是数值积木");
                return null;
        }
    }

    private static CoreEvent EventOf(string s) => s switch
    {
        "OnPlay" => CoreEvent.OnPlay,
        "OnEnterField" => CoreEvent.OnEnterField,
        "OnLeaveField" => CoreEvent.OnLeaveField,
        "OnDestroy" => CoreEvent.OnDestroy,
        "OnBanish" => CoreEvent.OnBanish,
        "OnDiscard" => CoreEvent.OnDiscard,
        "OnSummon" => CoreEvent.OnSummon,
        "OnEvolve" => CoreEvent.OnEvolve,
        "OnSuperEvolve" => CoreEvent.OnSuperEvolve,
        "OnAttack" => CoreEvent.OnAttack,
        "OnClash" => CoreEvent.OnClash,
        "OnDamaged" => CoreEvent.OnDamaged,
        "OnHealed" => CoreEvent.OnHealed,
        "OnEngage" => CoreEvent.OnEngage,
        "OnFuse" => CoreEvent.OnFuse,
        "OnSpellboost" => CoreEvent.OnSpellboost,
        "OnDraw" => CoreEvent.OnDraw,
        "OnReturnToHand" => CoreEvent.OnReturnToHand,
        "OnAddToHand" => CoreEvent.OnAddToHand,
        "OnTransform" => CoreEvent.OnTransform,
        "OnEarthRite" => CoreEvent.OnEarthRite,
        "OnSelectMode" => CoreEvent.OnSelectMode,
        "OnCountdownExpire" => CoreEvent.OnCountdownExpire,
        "PassiveAura" => CoreEvent.PassiveAura,
        "BattleStart" => CoreEvent.BattleStart,
        "TurnStart" => CoreEvent.TurnStart,
        "TurnEnd" => CoreEvent.TurnEnd,
        _ => CoreEvent.OnPlay,
    };
}
/// CardDef → 积木树。
/// 必须覆盖全部节点：30 张真卡里既有模式分支、历史池统计，也有纹章与信仰子块。
/// 遇到不认识的节点**必须报错**，不能静默丢 —— 静默丢会让「积木能造这张卡」
public sealed class DiyBlockDecompiler
{
    private readonly GameSchema _schema;
    public List<string> Errors { get; } = new();

    public DiyBlockDecompiler(GameSchema schema) { _schema = schema; }

    /// 把构筑期修正还原成积木块。
    /// 它们不是能力，不能混进任何事件帽的能力体，
    private List<Block> DeckModBlocks(CardDef card)
    {
        var list = new List<Block>();
        if (card?.DeckModifiers == null) return list;
        foreach (var m in card.DeckModifiers)
        {
            if (m == null) continue;
            string word = m.Kind switch
            {
                DeckModKind.ModifyDeckSize => "size",
                DeckModKind.ModifyLeaderStartLife => "leader_life",
                DeckModKind.ModifyStartingHandSize => "hand",
                DeckModKind.ModifyStartEvolvePoints => m.Value2 != 0 ? "sep" : "ep",
                DeckModKind.OverrideSelfCopyLimit => "self_copy",
                DeckModKind.AllowSpecificClan => "allow_clan_fixed",
                DeckModKind.AllowChosenClans => "allow_clan_choose",
                _ => "size",
            };
            int num = m.Kind == DeckModKind.ModifyStartEvolvePoints && m.Value2 != 0 ? m.Value2 : m.Value;
            list.Add(new Block
            {
                Opcode = "act_deck_mod",
                Text = word,
                Text2 = m.ExclusiveGroup ?? "",
                CardNameA = m.TargetClan ?? "",
                IntA = num,
                FlagA = m.StackPerCopy,
            });
        }
        return list;
    }

    public CardBlockWorkspace Decompile(CardDef def)
    {
        Errors.Clear();
        if (def == null) { Errors.Add("CardDef 为空"); return null; }

        var ws = new CardBlockWorkspace
        {
            CardId = def.CardId,
            // 优先中文名：CompileFromBlocks 会用 blocks.Name 回写 NameChs，
            // 这里取英文名的话，去积木端改一个积木就会把中文卡名冲成英文。
            Name = !string.IsNullOrWhiteSpace(def.NameChs) ? def.NameChs : (def.Name ?? ""),
            Kind = def.Kind.ToString(),
            IsToken = def.IsToken,
            Cost = def.BaseCost,
            Attack = def.BaseAttack,
            Life = def.BaseLife,
            Clan = def.Clan.IsValid ? def.Clan.Name : null,
            Traits = (def.Traits ?? Array.Empty<SymbolId<TraitTag>>()).Select(t => t.Name).ToList(),
            HasFuse = def.HasFuse,
            FuseFilter = def.HasFuse ? Target(def.FuseMaterialFilter) : null,
            // 构筑期修正必须单独装：它们不是能力，混进事件帽会让
            // 对局中跑出「牌组张数 +20」这种根本不该发生的动作。
            DeckModBlocks = DeckModBlocks(def),
        };

        // 关键词有两个来源：卡牌定义属性（InnateKeywords，当前唯一编码）
        // 否则只认后者会让新造的卡在积木端「关键词消失」。
        foreach (var k in def.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>())
            if (k.IsValid && !string.IsNullOrEmpty(k.Name)) ws.Keywords.Add(k.Name);

        // 带参关键词（max_attacks_per_turn(3) / damage_cap(5)）以能力形式存在，
        // 必须带回 (N) 写进 ws.Keywords，否则反解只剩关键词名、次数丢失。
        // 注意只收「有 Value 的」：无参能力关键词（Can't be played）仍当能力处理，
        // 混进 ws.Keywords 会在重建时被写成 InnateKeywords，等于降级成裸词。
        foreach (var ab in def.Abilities ?? Array.Empty<AbilityDef>())
        {
            if (ab?.Trigger?.Event == CoreEvent.PassiveAura
                && (ab.Costs == null || ab.Costs.Count == 0)
                && ab.Body != null && ab.Body.Count == 1
                && ab.Body[0] is ModifyKeywordNode pmk && pmk.Op == KeywordOp.Grant
                && pmk.Value is NumExpr { Op: NumOp.Const } pv
                && pmk.Target != null && pmk.Target.SourceKind == TargetSourceKind.Slot
                && pmk.Target.Slot == TargetSpec.SlotSelf)
            {
                string pk = pmk.Keyword.Name + "(" + pv.Value + ")";
                if (!ws.Keywords.Contains(pk)) ws.Keywords.Add(pk);
                // 已收进 ws.Keywords，绝不能再进 ws.Hats：
                // 两处各存一份会让编译时生成两条能力，玩家每点一次操作卡面就多一条。
                continue;
            }

            var hat = Hat(ab);
            if (hat != null) ws.Hats.Add(hat);
        }

        if (def.AccelerateDef != null)
        {
            ws.AccelerateCost = def.AccelerateDef.BaseCost;
            ws.AccelerateHats = Hats(def.AccelerateDef.Abilities);
        }
        if (def.CrystallizeDef != null)
        {
            ws.CrystallizeCost = def.CrystallizeDef.BaseCost;
            ws.CrystallizeHats = Hats(def.CrystallizeDef.Abilities);
        }
        if (def.CrestDef != null)
        {
            ws.CrestHats = Hats(def.CrestDef.Abilities);
            // 美术卡号必须带过去：卡面上「获得纹章」只写卡号，丢了它比对必然不等价。
            ws.SubArtCardId = def.CrestDef.ArtCardId > 0 ? def.CrestDef.ArtCardId : def.CrestDef.CardId;
        }
        if (def.FaithDef != null) ws.FaithHats = Hats(def.FaithDef.Abilities);

        return ws;
    }

    private static bool IsBareKeyword(AbilityDef ab)
        => ab?.Trigger?.Event == CoreEvent.PassiveAura
           && (ab.Costs == null || ab.Costs.Count == 0)
           && ab.Condition is null or ConstBoolExpr
           && ab.Body != null && ab.Body.Count == 1
           && ab.Body[0] is ModifyKeywordNode mk && mk.Op == KeywordOp.Grant;

    private List<Block> Hats(IReadOnlyList<AbilityDef> abilities)
    {
        var list = new List<Block>();
        foreach (var ab in abilities ?? Array.Empty<AbilityDef>())
        {
            // 只跳「裸关键词」，不能把 PassiveAura 整体跳过。
            // 跳过它们，结晶护符进场后永远不会自己消失，信仰也没初值。
            if (IsBareKeyword(ab)) continue;
            var h = Hat(ab);
            if (h != null) list.Add(h);
        }
        return list;
    }

    /// 把被授予的能力整条装进事件帽积木。
    private List<Block> WrapGranted(AbilityDef granted)
    {
        var list = new List<Block>();
        if (granted == null) return list;
        var h = Hat(granted);
        if (h != null) list.Add(h);
        return list;
    }

    private Block Hat(AbilityDef ab)
    {
        if (ab?.Trigger == null) return null;

        // PassiveAura + 有代价（吟唱）或有效果体（计数器初值）时，必须当作常驻帽保留，
        // 否则子卡最关键的「吟唱 N」「初始值为 N」直接人间蒸发。
        string opcode = ab.Trigger.SubjectFilter != null ? "hat_watch_event"
                      : ab.Trigger.Event == CoreEvent.PassiveAura ? "hat_passive"
                      : "hat_self_event";

        var hat = new Block
        {
            Opcode = opcode,
            Text = ab.Trigger.Event.ToString(),
            FlagA = ab.Trigger.ManualEvolveOnly,
            // IsFanfare 是「真入场曲（受 suppress_fanfare 封印）」与
            // 而卡面中文一模一样，只有对上封印光环时才看得出差别。
            FlagB = ab.Trigger.IsFanfare,
            EnumB = ab.Trigger.SecondaryEvent?.ToString(),
            IntA = ab.Trigger.MaxTriggersPerTurn,
            ActiveZone = ab.Trigger.ActiveZone == ActiveZoneScope.Board ? null : ab.Trigger.ActiveZone.ToString(),
            DuringTurn = ab.Trigger.DuringTurn == TurnOwnerScope.Any ? null : ab.Trigger.DuringTurn.ToString(),
            Target = opcode == "hat_watch_event" ? Target(ab.Trigger.SubjectFilter) : null,
            Condition = Cond(ab.Condition),
        };

        foreach (var c in ab.Costs ?? Array.Empty<CostSpec>())
        {
            // 优先用 Label 还原具体种类：UsePp 既可能是「爆能强化」也可能是「启动」，
            // 归一成下划线才能与脚本/积木的关键字对上。
            string labelKey = c.Label?.ToLowerInvariant().Replace(' ', '_');
            string kind = !string.IsNullOrEmpty(labelKey) ? labelKey
                        : c.Kind switch
                        {
                            CostKind.Necromance => "necromancy",
                            CostKind.DestroyAlly => "earth_rite",
                            CostKind.TurnPlayCount => "combo",
                            CostKind.MatchPlayCount => "rally",
                            CostKind.Countdown => "countdown",
                            _ => "enhance",
                        };
            int amt = c.Amount != null && c.Amount.Op == NumOp.Const ? c.Amount.Value : 1;
            hat.Costs.Add((kind, amt));
        }

        hat.Stacks = Stacks(ab.Body);
        return hat;
    }

    private List<Block> Stacks(IReadOnlyList<EffectNode> nodes)
    {
        var list = new List<Block>();
        foreach (var n in nodes ?? Array.Empty<EffectNode>())
        {
            var b = Stack(n);
            if (b != null) list.Add(b);
        }
        return list;
    }

    private Block Stack(EffectNode n)
    {
        var blk = StackRaw(n);
        // 节点级条件（@if / EffectNode.If）还原为单分支 c_if_else 积木（178 号文档 二.2）。
        // 必须过滤掉恒真条件：EffectNode.If 的默认值是 BoolExpr.True，
        // 再次编译时当场报「if 缺少条件」（179 号文档 C1）。
        if (blk != null && n?.If != null && n.If is not ConstBoolExpr { Value: true })
        {
            var cond = Cond(n.If);
            if (cond != null)
            {
                return new Block
                {
                    Opcode = "c_if_else",
                    Condition = cond,
                    Stacks = new List<Block> { blk },
                };
            }
        }
        return blk;
    }

    private Block StackRaw(EffectNode n)
    {
        switch (n)
        {
            case RevealCardNode rv:
                return new Block { Opcode = "act_reveal", Target = Target(rv.Target) };

            case DamageModifierNode dm:
                return new Block
                {
                    Opcode = "act_damage_aura",
                    Target = Target(dm.Target),
                    EnumA = dm.Kind.ToString(),
                    EnumB = dm.SourceMask.ToString(),
                    EnumC = dm.IsReduction ? "1" : "0",
                    Number = Num(dm.Amount),
                };

            case SelectTargetNode st:
                return new Block { Opcode = "act_select", Text = st.OutSlot, Target = Target(st.Target) };

            case DealDamageNode d:
                return new Block
                {
                    Opcode = d.IsSplit ? "act_split_damage" : "act_damage",
                    Target = Target(d.Target), Number = Num(d.Amount),
                };

            case RestoreLifeNode r:
                return r.FullRestore
                    ? new Block { Opcode = "act_full_restore", Target = Target(r.Target) }
                    : new Block { Opcode = "act_restore", Target = Target(r.Target), Number = Num(r.Amount) };

            case MoveZoneNode m:
            {
                if (m.ToZone == ZoneRef.Hand && m.Target?.Zone == ZoneRef.Deck && m.Target.Mode == SelectMode.First)
                    return new Block { Opcode = "act_draw", Number = Num(m.Target.Count) };

                string op = m.ToZone switch
                {
                    ZoneRef.Cemetery => m.IsDestroy ? "act_destroy" : "act_discard",
                    ZoneRef.Banished => "act_banish",
                    ZoneRef.Hand => "act_bounce",
                    ZoneRef.Deck => "act_return_deck",
                    ZoneRef.Board => "act_move_to_board",
                    _ => null,
                };
                if (op == null) { Errors.Add("不支持的移区：" + m.ToZone); return null; }
                return new Block { Opcode = op, Target = Target(m.Target) };
            }

            case SpawnCardNode sp:
            {
                // 亡者召还：费用上限在 CopyFrom.Where 里，不在 Count。
                // Count 恒为 1（「召一个」），拿它当上限会让 Reanimate(8) 变成 Reanimate(1)。
                if (ReanimateHelper.IsReanimate(sp))
                {
                    ReanimateHelper.TryExtractCostCap(sp, out var cap);
                    return new Block { Opcode = "act_reanimate", Number = Num(cap) };
                }

                // 卡池检索：漏这一支会让带 discover 的卡掉进 act_add_hand，
                // 变成「把一张空名卡加入手牌」，条件与区域全丢。
                if (sp.SourceKind == CardSourceKind.PoolQuery)
                {
                    return new Block
                    {
                        Opcode = "act_discover",
                        Target = Target(sp.CopyFrom),
                        IntA = sp.Count != null && sp.Count.Op == NumOp.Const ? sp.Count.Value : 1,
                    IntB = sp.OfferCount,
                        EnumA = sp.ToZone switch
                        {
                            ZoneRef.Board => "board",
                            ZoneRef.Deck => "deck",
                            ZoneRef.ExArea => "exarea",
                            _ => "hand",
                        },
                    };
                }

                // 复制体与召唤是两种节点：SourceKind=CopyOfTarget 时没有 CardId，
                // CopyFrom 与 IsExactCopy 全部丢失。
                if (sp.SourceKind == CardSourceKind.CopyOfTarget)
                {
                    return new Block
                    {
                        Opcode = "act_copy",
                        Target = Target(sp.CopyFrom),
                        FlagA = sp.IsExactCopy,
                        Number = Num(sp.Count),
                        EnumA = sp.ToZone == ZoneRef.Hand ? "Hand" : "Board",
                    };
                }
                string op = sp.IsCrest ? "act_gain_crest"
                          : sp.ToZone == ZoneRef.Hand ? "act_add_hand" : "act_summon";
                // IntB 存真实卡号：卡名可能重名或被改名，卡号不会。
                return new Block
                {
                    Opcode = op, Text = sp.CardName, Number = Num(sp.Count),
                    IntB = sp.CardId, EnumA = sp.ToOwner.ToString(),
                };
            }

            case ModifyStatsNode ms:
            {
                string op = ms.Op switch
                {
                    StatModOp.Set => "act_set_stats",
                    StatModOp.Swap => "act_swap_stats",
                    _ => "act_buff",
                };
                return new Block
                {
                    Opcode = op, Target = Target(ms.Target),
                    Number = Num(ms.Attack), Number2 = Num(ms.Life),
                    EnumB = ms.Duration == DurationKind.Permanent ? null : ms.Duration.ToString(),
                };
            }

            case ModifyCostNode mc:
                return new Block
                {
                    Opcode = "act_mod_cost", Target = Target(mc.Target),
                    EnumA = mc.Op.ToString(), Number = Num(mc.Value),
                    EnumB = mc.Duration == DurationKind.Permanent ? null : mc.Duration.ToString(),
                };

            case ModifyKeywordNode mk:
            {
                if (mk.Op == KeywordOp.SilenceAll)
                    return new Block { Opcode = "act_silence", Target = Target(mk.Target) };
                return new Block
                {
                    Opcode = mk.Op == KeywordOp.Remove ? "act_remove_kw" : "act_grant_kw",
                    Target = Target(mk.Target), Text = mk.Keyword.Name, Number = Num(mk.Value),
                    EnumB = mk.Duration == DurationKind.Permanent ? null : mk.Duration.ToString(),
                };
            }

            case EvolveNode e:
                return new Block
                {
                    Opcode = e.IsSuperEvolve ? "act_super_evolve" : "act_evolve",
                    Target = Target(e.Target),
                };

            case ModifyCounterNode c:
            {
                bool neg = c.Delta != null && c.Delta.Op == NumOp.Arith
                           && c.Delta.Arith == ArithOp.Sub && c.Delta.Args.Count > 1
                           && c.Delta.Args[0].Op == NumOp.Const && c.Delta.Args[0].Value == 0;
                var delta = neg ? c.Delta.Args[1] : c.Delta;
                return new Block
                {
                    Opcode = "act_mod_counter", Text = c.Counter.Name,
                    Target = c.Target != null ? Target(c.Target) : null,
                    Number = Num(delta), FlagA = neg,
                    EnumA = c.Op.ToString(),
                };
            }

            case TransformNode t:
                return new Block { Opcode = "act_transform", Target = Target(t.Target), Text = t.IntoCardName, IntB = t.IntoCardId };

            case ConditionalNode cd:
                return new Block
                {
                    Opcode = "c_if_else",
                    Condition = Cond(cd.Condition),
                    Stacks = Stacks(cd.Then),
                    ElseStacks = Stacks(cd.Else),
                };

            case LoopNode lp:
                if (lp.Kind == LoopKind.ForEach)
                    return new Block { Opcode = "c_for_each", Target = Target(lp.Collection), Stacks = Stacks(lp.Body) };
                if (lp.Kind == LoopKind.RepeatUntil)
                    return new Block { Opcode = "c_repeat_until", Condition = Cond(lp.Until), Stacks = Stacks(lp.Body) };
                return new Block { Opcode = "c_repeat", Number = Num(lp.Count), Stacks = Stacks(lp.Body) };

            case BranchModeNode bm:
            {
                var blk = new Block
                {
                    Opcode = "c_mode",
                    EnumA = bm.Kind.ToString(),
                    IntA = bm.PickCount != null && bm.PickCount.Op == NumOp.Const ? bm.PickCount.Value : 1,
                    // 同时保留动态表达式：只写 IntA 会让 prop(cost, $self)
                    // 在往返一次后退化成常数 1，积木端再也看不出原本的语义。
                    Number = Num(bm.PickCount),
                };
                foreach (var opt in bm.Options ?? Array.Empty<IReadOnlyList<EffectNode>>())
                    blk.Branches.Add(Stacks(opt));
                return blk;
            }

            case MarkVictoryCardNode _:
                return new Block { Opcode = "act_mark_victory" };

            case ReplaceDeckNode rd:
                return new Block { Opcode = "act_replace_deck", Text = rd.DeckName };

            case InvokeAbilityNode ia:
                return new Block { Opcode = "act_invoke", Text = ia.Event.ToString(), Target = Target(ia.Target ?? TargetSpec.Self) };

            case GrantAbilityNode ga:
            {
                var gb = new Block
                {
                    Opcode = "act_grant_entity_ability",
                    Target = Target(ga.Target),
                    EnumA = ga.Duration == DurationKind.Permanent ? null : ga.Duration.ToString(),
                };
                // 被授予的能力必须**整条**装进事件帽：
                // 「每当友方随从进化」会退化成「常驻」、「若…则…」会变成无条件。
                gb.Stacks = WrapGranted(ga.Granted);
                return gb;
            }

            case GrantCounterAbilityNode gc:
            {
                var blk = new Block { Opcode = "act_grant_ability", Text = gc.Counter.Name };
                blk.Stacks = WrapGranted(gc.Granted);
                return blk;
            }

            default:
                Errors.Add("积木不支持节点：" + n.GetType().Name);
                return null;
        }
    }

    private Block Target(TargetSpec t)
    {
        if (t == null) return null;

        if (t.SourceKind == TargetSourceKind.Slot)
            return new Block { Opcode = "tgt_slot", Text = t.Slot };

        // 具名卡池（card("X", … history=…)）不能走特例：
        // 于是「本局已进入战场的同名卡」反编译成「当前场上的所有卡」。
        if (t.Zone == ZoneRef.Leader && t.SourceKind == TargetSourceKind.Zone)
            return new Block { Opcode = "tgt_leader", EnumA = t.Owner.ToString() };

        // 卡种 / 排除自己 / 历史池 / 具名卡——这些都必须单独承载。
        // 于是「所有敌方随从」反编译成「所有敌方卡」，效果范围被悄悄放大。
        var (kindText, restWhere) = SplitKind(t.Where);
        bool excludeSelf = HasNotSame(restWhere, out var restWhere2);

        return new Block
        {
            Opcode = "tgt_query",
            IntA = ZoneCode(t.Zone),
            IntB = OwnerCode(t.Owner),
            EnumA = t.Mode.ToString(),
            Text = kindText,
            FlagA = excludeSelf,
            FlagB = t.IncludeLeader,
            FlagC = t.DuplicatesOnly,
            EnumB = t.History == HistoryScope.None ? null : t.History.ToString(),
            CardNameA = t.CardName,
            // 排序与去重是筛选语义的一部分：「基础费用最高的 1 个」与「任意 1 个」
            // 出天差地别，而打印器不输出它们时会被静默丢掉。
            EnumC = t.Sort == SortKey.None ? null : t.Sort.ToString(),
            FlagD = t.SortDescending,
            FlagE = t.DistinctByName,
            IntC = t.TopN,
            Number = t.Mode == SelectMode.All ? null : Num(t.Count),
            Condition = Cond(restWhere2),
        };
    }

    /// 从 Where 里抽出「卡种」文字，返回剩余条件。
    private static (string kind, BoolExpr rest) SplitKind(BoolExpr w)
    {
        if (w == null) return (null, null);
        if (w is HasKindExpr hk)
            return (hk.Kind switch
            {
                CardKind.Follower => "Follower",
                CardKind.Spell => "Spell",
                CardKind.Amulet => "Amulet",
                _ => null,
            }, null);

        if (w is AndExpr a)
        {
            string kind = null;
            var kept = new List<BoolExpr>();
            foreach (var x in a.Items)
            {
                if (x is HasKindExpr k2 && kind == null)
                {
                    kind = k2.Kind switch
                    {
                        CardKind.Follower => "Follower",
                        CardKind.Spell => "Spell",
                        CardKind.Amulet => "Amulet",
                        _ => null,
                    };
                    continue;
                }
                kept.Add(x);
            }
            if (kept.Count == 0) return (kind, null);
            if (kept.Count == 1) return (kind, kept[0]);
            return (kind, new AndExpr(kept));
        }
        return (null, w);
    }

    /// 从条件里检出并剥掉「排除自己」，返回是否命中。
    private static bool HasNotSame(BoolExpr w, out BoolExpr rest)
    {
        rest = w;
        if (w is NotSameEntityExpr) { rest = null; return true; }
        if (w is AndExpr a)
        {
            bool hit = false;
            var kept = new List<BoolExpr>();
            foreach (var x in a.Items)
            {
                if (x is NotSameEntityExpr) { hit = true; continue; }
                kept.Add(x);
            }
            if (!hit) return false;
            rest = kept.Count == 0 ? null : kept.Count == 1 ? kept[0] : new AndExpr(kept);
            return true;
        }
        return false;
    }

    /// 把 has kind X 从条件里抽出来（tgt_query 的卡种由 Text 承载）。
    private BoolExpr StripKind(BoolExpr w)
    {
        if (w is AndExpr a)
        {
            var kept = a.Items.Where(x => x is not HasKindExpr).ToList();
            if (kept.Count == 0) return null;
            if (kept.Count == 1) return kept[0];
            return new AndExpr(kept);
        }
        return w is HasKindExpr ? null : w;
    }

    private static int ZoneCode(ZoneRef z) => z switch
    {
        ZoneRef.Hand => 1, ZoneRef.Deck => 2, ZoneRef.Cemetery => 3,
        ZoneRef.Banished => 4, ZoneRef.Leader => 5, ZoneRef.CrestArea => 6,
        ZoneRef.ExArea => 7,
        // 外部池必须有自己的编码：缺这两支会静默回落成 0(=战场)，
        // 「从当前卡池发现」于是变成「从战场选」。
        ZoneRef.CardPool => 8, ZoneRef.GlobalPool => 9,
        _ => 0,
    };

    private static int OwnerCode(ZoneScope o) => o switch
    {
        ZoneScope.Opponent => 1, ZoneScope.Any => 2, _ => 0,
    };

    private Block Cond(BoolExpr e)
    {
        if (e == null) return null;
        if (e is ConstBoolExpr cb) return cb.Value ? null : new Block { Opcode = "bool_true", FlagA = false };

        switch (e)
        {
            case CompareExpr c:
                return new Block
                {
                    Opcode = "bool_compare", Number = Num(c.Left), Number2 = Num(c.Right),
                    EnumA = c.Op.ToString(),
                };
            case AndExpr a:
            {
                var b = new Block { Opcode = "bool_and" };
                foreach (var x in a.Items)
                {
                    var cb2 = Cond(x);
                    if (cb2 != null) b.Stacks.Add(cb2);
                }
                return b.Stacks.Count == 0 ? null : b;
            }
            case OrExpr o:
            {
                var b = new Block { Opcode = "bool_or" };
                foreach (var x in o.Items)
                {
                    var cb2 = Cond(x);
                    if (cb2 != null) b.Stacks.Add(cb2);
                }
                return b.Stacks.Count == 0 ? null : b;
            }
            case NotExpr nt:
            {
                var b = new Block { Opcode = "bool_not" };
                var inner = Cond(nt.Inner);
                if (inner != null) b.Stacks.Add(inner);
                return b;
            }
            case HasKeywordExpr hk:
                return new Block { Opcode = "bool_has_kw", Text = hk.Keyword.Name, Target = Target(hk.Of) };
            case HasTraitExpr ht:
                return new Block { Opcode = "bool_has_trait", Text = ht.Trait.Name, Target = Target(ht.Of) };
            case HasCardNameExpr hcn:
                return new Block
                {
                    Opcode = "bool_has_card_name",
                    Text = hcn.CardName,
                    IntA = hcn.CardId,
                    Target = Target(hcn.Of),
                };
            case HasPackExpr hp:
                return new Block { Opcode = "bool_has_pack", Text = hp.PackId, Target = Target(hp.Of) };
            case HasClanExpr hcl:
            {
                string txt = hcl.IsSelfClan ? "self"
                    : (hcl.Clans != null && hcl.Clans.Count > 0
                        ? string.Join("|", hcl.Clans.Select(x => x.Name))
                        : hcl.Clan.Name);
                return new Block { Opcode = "bool_has_clan", Text = txt, Target = Target(hcl.Of) };
            }
            case HasStateExpr hs:
                // Of 必须存下来：它区分「本卡是否已进化」与「被筛的那张是否已进化」。
                return new Block { Opcode = "bool_has_state", EnumA = hs.State.ToString(), Target = Target(hs.Of) };
            case ExistsExpr ex:
                return new Block
                {
                    Opcode = "bool_exists", Target = Target(ex.Target), Number = Num(ex.Count),
                };
            default:
                Errors.Add("积木不支持条件：" + e.GetType().Name);
                return null;
        }
    }

    private Block Num(NumExpr e)
    {
        if (e == null) return null;
        switch (e.Op)
        {
            case NumOp.Const: return new Block { Opcode = "num_const", IntA = e.Value };
            case NumOp.RandomRange: return new Block
            {
                Opcode = "num_rand", IntA = e.Value, IntC = e.RollId,
                IntB = e.Args != null && e.Args.Count > 0 && e.Args[0].Op == NumOp.Const
                    ? e.Args[0].Value : e.Value,
            };
            case NumOp.Counter: return new Block { Opcode = "num_counter", Text = e.Counter.Name };
            case NumOp.Property:
                return new Block { Opcode = "num_prop", EnumA = e.Stat.ToString(), Target = Target(e.Of) };
            case NumOp.Count:
                return new Block { Opcode = "num_count", Target = Target(e.Of) };
            case NumOp.MaxGroupSize:
                return new Block { Opcode = "num_max_group", Target = Target(e.Of) };
            case NumOp.Arith:
            {
                if (e.Args.Count < 2) return Num(e.Args.FirstOrDefault());
                return new Block
                {
                    Opcode = "num_arith", EnumA = e.Arith.ToString(),
                    Number = Num(e.Args[0]), Number2 = Num(e.Args[1]),
                };
            }
            case NumOp.Sum:
                return new Block { Opcode = "num_sum", Target = Target(e.Of), EnumA = e.Stat.ToString() };
            case NumOp.DistinctCount:
                return new Block { Opcode = "num_distinct", Target = Target(e.Of) };
            case NumOp.Cond:
                return new Block { Opcode = "num_cond", Condition = Cond(e.Cond), Number = Num(e.Then), Number2 = Num(e.Else) };
            case NumOp.Extreme:
                return new Block { Opcode = "num_extreme", EnumA = e.TakeMax ? "Max" : "Min", Number = Num(e.Args.ElementAtOrDefault(0)), Number2 = Num(e.Args.ElementAtOrDefault(1)) };
            default:
                Errors.Add("积木不支持数值：" + e.Op);
                return null;
        }
    }
}
```

### `src/KernelV3/Diy/DiyBlockTree.cs`

```csharp
using System;
using System.Collections.Generic;
using ShadowverseFan.KernelV3.Ast;

namespace ShadowverseFan.KernelV3.Diy;

/// 积木树的数据层操纵器：建默认积木、在任意嵌套层级里定位与增删移动。
public static class DiyBlockTree
{
    private static Block ConstNum(int v) => new() { Opcode = "num_const", IntA = v };

    private static Block SelfSlot() => new() { Opcode = "tgt_slot", Text = TargetSpec.SlotSelf };

    private static Block EnemyFollower() => new()
    {
        Opcode = "tgt_query", IntA = 0, IntB = 1, Text = "Follower",
        EnumA = "Choose", Number = ConstNum(1),
    };

    /// 按 opcode 造一颗带合理默认孔位的新积木（调色盘点击时用）。
    public static Block CreateDefaultBlock(string opcode)
    {
        switch (opcode)
        {
            // ---- 事件帽 ----
            case "hat_self_event":
                return new Block { Opcode = opcode, Text = "OnPlay" };
            case "hat_watch_event":
                return new Block
                {
                    Opcode = opcode, Text = "OnEnterField",
                    Target = new Block { Opcode = "tgt_query", IntA = 0, IntB = 0, Text = "Follower", EnumA = "All" },
                };
            case "hat_passive":
                return new Block { Opcode = opcode, Text = "PassiveAura" };

            // ---- 控制流 ----
            case "c_if_else":
                return new Block
                {
                    Opcode = opcode,
                    Condition = new Block
                    {
                        Opcode = "bool_compare", EnumA = "Ge",
                        Number = new Block { Opcode = "num_counter", Text = "combo" },
                        Number2 = ConstNum(3),
                    },
                };
            case "c_repeat":
                return new Block { Opcode = opcode, Number = ConstNum(2) };
            // 180 号文档 D7：从调色盘点「+ 重复直到…」时必须带一个可用的
            // 默认停止条件，否则新积木的 Condition 为空，编译直接报「缺少条件」。
            case "c_repeat_until":
                return new Block
                {
                    Opcode = opcode,
                    Condition = new Block
                    {
                        Opcode = "bool_compare", EnumA = "Ge",
                        Number = new Block { Opcode = "num_counter", Text = "combo" },
                        Number2 = ConstNum(3),
                    },
                };
            case "c_for_each":
                return new Block { Opcode = opcode, Target = EnemyFollower() };
            case "c_mode":
                return new Block
                {
                    Opcode = opcode, EnumA = "Choose", IntA = 1, Number = ConstNum(1),
                    Branches = new List<List<Block>> { new(), new() },
                };

            // ---- 伤害 / 回复 ----
            case "act_damage":
            case "act_split_damage":
                return new Block { Opcode = opcode, Target = EnemyFollower(), Number = ConstNum(2) };
            case "act_restore":
                return new Block
                {
                    Opcode = opcode,
                    Target = new Block { Opcode = "tgt_leader", EnumA = "Self" },
                    Number = ConstNum(2),
                };
            case "act_full_restore":
            case "act_evolve":
            case "act_super_evolve":
            case "act_reveal":
            case "act_swap_stats":
                return new Block { Opcode = opcode, Target = SelfSlot() };

            // ---- 抽牌 / 召唤 / 发现 ----
            case "act_draw":
                return new Block { Opcode = opcode, Number = ConstNum(1) };
            case "act_summon":
            case "act_add_hand":
                // 默认给一个真实卡号（妖精 90011110）：只填卡名的话编译出的 CardId=0，
                // 打出去召唤的是个白板空壳，而卡面看起来完全正常。
                return new Block { Opcode = opcode, IntB = 90011110, Number = ConstNum(1) };
            case "act_gain_crest":
                return new Block { Opcode = opcode, IntB = 90011110, Text = "Aria, Lady of the Woods", EnumA = "Self" };
            case "act_copy":
                return new Block
                {
                    Opcode = opcode, Target = SelfSlot(), FlagA = true,
                    Number = ConstNum(1), EnumA = "Board",
                };
            case "act_discover":
                return new Block
                {
                    Opcode = opcode, IntA = 1, IntB = 3, EnumA = "hand",
                    Target = new Block { Opcode = "tgt_query", IntA = 8, IntB = 0, Text = "Follower", EnumA = "Choose" },
                };
            case "act_reanimate":
                return new Block { Opcode = opcode, Number = ConstNum(3) };
            case "act_replace_deck":
                return new Block { Opcode = opcode, Text = "Apocalypse Deck" };

            // ---- 解场 / 移区 ----
            case "act_select":
                return new Block { Opcode = opcode, Target = EnemyFollower() };
            case "act_destroy":
            case "act_banish":
            case "act_bounce":
            case "act_return_deck":
            case "act_silence":
                return new Block { Opcode = opcode, Target = EnemyFollower() };
            case "act_discard":
                return new Block
                {
                    Opcode = opcode,
                    Target = new Block { Opcode = "tgt_query", IntA = 1, IntB = 0, EnumA = "Choose", Number = ConstNum(1) },
                };
            case "act_transform":
                return new Block { Opcode = opcode, Target = EnemyFollower(), IntB = 90011110, Text = "Fairy" };
            case "act_move_to_board":
                return new Block { Opcode = opcode, Target = SelfSlot() };

            // ---- 身材 / 费用 / 关键词 ----
            case "act_buff":
            case "act_set_stats":
                return new Block { Opcode = opcode, Target = SelfSlot(), Number = ConstNum(1), Number2 = ConstNum(1) };
            case "act_mod_cost":
                return new Block { Opcode = opcode, Target = SelfSlot(), EnumA = "Add", Number = ConstNum(-1) };
            case "act_grant_kw":
            case "act_remove_kw":
                return new Block { Opcode = opcode, Target = SelfSlot(), Text = "ward" };
            case "act_damage_aura":
                return new Block
                {
                    Opcode = opcode,
                    Target = new Block { Opcode = "tgt_leader", EnumA = "Self" },
                    EnumA = "TakenCap", EnumB = "All", EnumC = "1", Number = ConstNum(3),
                };

            // ---- 计数 / 赋能力 ----
            case "act_mod_counter":
                return new Block { Opcode = opcode, Text = "pp", EnumA = "Add", Number = ConstNum(1) };
            case "act_grant_entity_ability":
                return new Block
                {
                    Opcode = opcode, Target = SelfSlot(),
                    Stacks = new List<Block> { new() { Opcode = "hat_self_event", Text = "OnDestroy" } },
                };
            case "act_grant_ability":
                return new Block
                {
                    Opcode = opcode, Text = "faith",
                    Stacks = new List<Block> { new() { Opcode = "hat_self_event", Text = "OnEvolve" } },
                };
            case "act_invoke":
                return new Block { Opcode = opcode, Text = "OnPlay", Target = SelfSlot() };
            case "act_deck_mod":
                return new Block { Opcode = opcode, Text = "size", IntA = 10 };

            default:
                return new Block { Opcode = opcode, Number = ConstNum(1) };
        }
    }

    /// 工作区的六个根列表（能力域入口）。
    public static List<List<Block>> RootLists(CardBlockWorkspace ws)
    {
        var roots = new List<List<Block>>();
        if (ws == null) return roots;
        void Add(List<Block> l) { if (l != null) roots.Add(l); }
        Add(ws.Hats);
        Add(ws.CrestHats);
        Add(ws.FaithHats);
        Add(ws.AccelerateHats);
        Add(ws.CrystallizeHats);
        Add(ws.DeckModBlocks);
        return roots;
    }

    /// 在整棵积木树里递归找到「直接包含 target 的那个列表」。
    /// 递归必须覆盖三条子路径：Stacks（动作序列 / Then）、ElseStacks（Else）、
    public static List<Block> FindParentContainer(CardBlockWorkspace ws, Block target)
    {
        if (ws == null || target == null) return null;
        foreach (var root in RootLists(ws))
        {
            var hit = SearchInList(root, target);
            if (hit != null) return hit;
        }
        return null;
    }

    private static List<Block> SearchInList(List<Block> list, Block target)
    {
        if (list == null) return null;
        if (list.Contains(target)) return list;
        foreach (var b in list)
        {
            if (b == null) continue;
            var r = SearchInList(b.Stacks, target) ?? SearchInList(b.ElseStacks, target);
            if (r != null) return r;
            if (b.Branches != null)
            {
                foreach (var br in b.Branches)
                {
                    var rb = SearchInList(br, target);
                    if (rb != null) return rb;
                }
            }
        }
        return null;
    }

    /// 在兄弟列表里上下移动一格。返回是否真的动了。
    public static bool Move(CardBlockWorkspace ws, Block blk, int dir)
    {
        var list = FindParentContainer(ws, blk);
        if (list == null) return false;
        int idx = list.IndexOf(blk);
        int ni = idx + dir;
        if (idx < 0 || ni < 0 || ni >= list.Count) return false;
        (list[idx], list[ni]) = (list[ni], list[idx]);
        return true;
    }

    /// 从它所属的父列表里摘掉。
    public static bool Remove(CardBlockWorkspace ws, Block blk)
    {
        var list = FindParentContainer(ws, blk);
        return list != null && list.Remove(blk);
    }

    /// 把 blk 插到它同级的下一个位置（复制用）。
    public static bool Duplicate(CardBlockWorkspace ws, Block blk)
    {
        var list = FindParentContainer(ws, blk);
        if (list == null) return false;
        int idx = list.IndexOf(blk);
        if (idx < 0) return false;
        list.Insert(idx + 1, Clone(blk));
        return true;
    }

    /// 深拷贝一颗积木（含全部子容器与孔位）。
    public static Block Clone(Block b)
    {
        if (b == null) return null;
        var c = new Block
        {
            Opcode = b.Opcode, Text = b.Text, Text2 = b.Text2,
            IntA = b.IntA, IntB = b.IntB, IntC = b.IntC,
            FlagA = b.FlagA, FlagB = b.FlagB, FlagC = b.FlagC,
            FlagD = b.FlagD, FlagE = b.FlagE,
            EnumA = b.EnumA, EnumB = b.EnumB, EnumC = b.EnumC,
            CardNameA = b.CardNameA,
            Target = Clone(b.Target),
            Number = Clone(b.Number),
            Number2 = Clone(b.Number2),
            Condition = Clone(b.Condition),
            // 事件帽专属：漏了这几个，复制出来的帽子会丢掉
            // 「在哪个区域生效 / 哪个回合生效 / 第二个目标 / 发动代价」。
            Target2 = Clone(b.Target2),
            ActiveZone = b.ActiveZone,
            DuringTurn = b.DuringTurn,
            Costs = b.Costs != null ? new List<(string kind, int amount)>(b.Costs) : new(),
        };
        if (b.Stacks != null) foreach (var x in b.Stacks) c.Stacks.Add(Clone(x));
        if (b.ElseStacks != null) foreach (var x in b.ElseStacks) c.ElseStacks.Add(Clone(x));
        if (b.Branches != null)
            foreach (var br in b.Branches)
            {
                var nb = new List<Block>();
                if (br != null) foreach (var x in br) nb.Add(Clone(x));
                c.Branches.Add(nb);
            }
        return c;
    }

    /// 把 blk 追加到指定列表末尾。空列表返回 false。
    public static bool AppendTo(List<Block> list, Block blk)
    {
        if (list == null || blk == null) return false;
        list.Add(blk);
        return true;
    }
}
```

### `src/KernelV3/Diy/DiyFormModel.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.KernelV3.Diy;

// ============================================================================
// 表单向导式 DIY —— 扁平表单 <-> CardDef 双向
// ============================================================================


/// 整张卡的表单。
/// 表单里的一行构筑期修正。
public sealed class DeckModRow
{
    /// size / leader_life / hand / ep / sep / self_copy / allow_clan_fixed / allow_clan_choose
    public string Kind { get; set; } = "size";
    public int Value { get; set; }
    /// allow_clan_fixed 时的职业名；其余种类可留空。
    public string Arg { get; set; } = "";
    /// 互斥组：同组只生效一次。
    public string ExclusiveGroup { get; set; } = "";
    public bool StackPerCopy { get; set; }
}

public sealed class CardFormModel
{
    /// 构筑期修正（对局中不生效）。表单三行：种类 / 数值 / 备注（互斥组或职业）。
    public List<DeckModRow> DeckModRows { get; set; } = new();
    public int CardId { get; set; }
    public string NameChs { get; set; } = "";
    public string NameEng { get; set; } = "";
    public string Kind { get; set; } = "Follower";   // Follower / Spell / Amulet
    public string Clan { get; set; }
    public List<string> Traits { get; set; } = new();
    public int Cost { get; set; }
    public int Attack { get; set; }
    public int Life { get; set; }
    /// 关键词列表。UI 用一个输入框收集，玩家按英文逗号分隔（Ward, Storm, Rush）。
    public List<string> Keywords { get; set; } = new();
    /// 初始吟唱（0 表示无）。
    public int Countdown { get; set; }
    /// 稀有度（0 = 未指定）。卡面框色与分解价值用，不影响对局。
    public int Rarity { get; set; }

    /// 是否为 Token（衍生卡）。
    /// 不能直接放进牌组。官方卡池里 9 开头的号段全部是 Token。
    public bool IsToken { get; set; }

    // 注意：表单**不含** Abilities。
    // 表单编不了复杂效果，硬塞进去势必超纲并静默丢动作。
}
/// 表单 -> CardDef / CardDef -> 表单。
public sealed class DiyFormCompiler
{
    private readonly GameSchema _schema;
    private readonly Lang.Lexicon _lex;
    public List<string> Errors { get; } = new();

    public DiyFormCompiler(GameSchema schema, Lang.Lexicon lexicon = null)
    {
        _schema = schema;
        _lex = lexicon;
    }

    /// 卡名 → 卡号。DoSpawn 只认 CardId、DoTransform 只认 IntoCardId，
    private int CardIdOf(string name)
    {
        if (string.IsNullOrWhiteSpace(name) || _lex == null) return 0;
        return _lex.TryGetCardId(name.Trim(), out var id) ? id : 0;
    }

    /// 触发时机下拉项（UI 直接绑定）。
    public static readonly (string key, string labelChs, string labelEng)[] TriggerChoices =
    {
        ("OnPlay",             "入场曲",       "Fanfare"),
        ("OnDestroy",          "谢幕曲",       "Last Words"),
        ("OnEvolve",           "进化时",       "Evolve"),
        ("OnSuperEvolve",      "超进化时",     "Super-Evolve"),
        ("OnAttack",           "攻击时",       "Strike"),
        ("OnClash",            "交战时",       "Clash"),
        ("OnEngage",           "启动",         "Engage"),
        ("TurnStart",          "回合开始时",   "At the start of your turn"),
        ("TurnEnd",            "回合结束时",   "At the end of your turn"),
        ("OnEnterField",       "进入战场时", "Whenever an allied follower enters the field"),
        ("OnDraw",             "抽牌时",       "Whenever you draw"),
        ("OnSpellboost",       "魔力增幅时",   "On Spellboost"),
        ("OnFuse",             "融合时",       "Whenever you Fuse"),
        ("OnDamaged",          "受到伤害时",   "Whenever this takes damage"),
    };

    /// 门槛下拉项。
    public static readonly (string key, string labelChs)[] GateChoices =
    {
        ("None", "无"),
        ("Combo", "连击 (N)"),
        ("Necromancy", "唤灵 (N)"),
        ("EarthRite", "土之秘术 (N)"),
        ("Enhance", "爆能强化 (N)"),
        ("Overflow", "觉醒"),
    };

    // ---------------------------------------------------------------- 表单 → CardDef

    public CardDef FormToCardDef(CardFormModel form)
    {
        Errors.Clear();
        if (form == null) { Errors.Add("表单为空"); return null; }

        // 表单级防呆：这些是「填错了不会报错、只会造出一张废卡」的组合。
        var kind = form.Kind switch
        {
            "Spell" => CardKind.Spell,
            "Amulet" => CardKind.Amulet,
            "Crest" => CardKind.Crest,
            _ => CardKind.Follower,
        };

        if (kind == CardKind.Spell && (form.Attack != 0 || form.Life != 0))
            Errors.Add("法术卡不能填攻击力/生命值");
        if (kind == CardKind.Amulet && form.Attack != 0)
            Errors.Add("护符不能填攻击力");
        if (form.Cost < 0) Errors.Add("费用不能为负");
        if (form.Cost > 20) Errors.Add("费用上限为 20");
        if (string.IsNullOrWhiteSpace(form.NameChs)) Errors.Add("卡名不能为空");

        var abilities = new List<AbilityDef>();

        // 关键词是卡牌定义属性，写进 InnateKeywords，不生成 PassiveAura 能力 ——
        // 「可攻击 2 次」降级成「可攻击 1 次」，而且卡面看不出区别。
        var innateKeywords = new List<SymbolId<KeywordTag>>();
        foreach (var rawKw in (form.Keywords ?? new List<string>()).Where(k => !string.IsNullOrWhiteSpace(k)))
        {
            string kwName = rawKw.Trim();
            NumExpr kwVal = null;
            int lp = kwName.IndexOf('(');
            if (lp > 0 && kwName.EndsWith(")"))
            {
                if (int.TryParse(kwName.Substring(lp + 1, kwName.Length - lp - 2), out int n))
                    kwVal = NumExpr.Const(n);
                kwName = kwName.Substring(0, lp).Trim();
            }

            var kwSym = _schema.Keyword(kwName);
            if (!kwSym.IsValid) continue;

            if (kwVal == null)
            {
                if (!innateKeywords.Contains(kwSym)) innateKeywords.Add(kwSym);
                continue;
            }

            abilities.Add(new AbilityDef
            {
                Trigger = new TriggerSpec { Event = CoreEvent.PassiveAura },
                Condition = BoolExpr.True,
                Body = new List<EffectNode>
                {
                    new ModifyKeywordNode
                    {
                        Target = TargetSpec.Self, Op = KeywordOp.Grant,
                        Keyword = kwSym, Value = kwVal,
                    },
                },
            });
        }

        // 初始吟唱：与官方卡同一编码（PassiveAura + Countdown 代价）
        if (form.Countdown > 0)
        {
            abilities.Add(new AbilityDef
            {
                Trigger = new TriggerSpec { Event = CoreEvent.PassiveAura },
                Costs = new List<CostSpec>
                {
                    new CostSpec { Kind = CostKind.Countdown, Amount = NumExpr.Const(form.Countdown) },
                },
                Body = new List<EffectNode>(),
            });
        }

        // 表单不编效果：效果由积木 / AST 规范语法 / 官方英文三端负责。

        if (Errors.Count > 0) return null;

        return new CardDef
        {
            CardId = form.CardId,
            Name = string.IsNullOrWhiteSpace(form.NameChs) ? form.NameEng : form.NameChs,
            Kind = kind,
            BaseCost = form.Cost,
            BaseAttack = kind == CardKind.Spell ? 0 : form.Attack,
            BaseLife = kind == CardKind.Spell ? 0 : (kind == CardKind.Amulet ? 0 : form.Life),
            Abilities = abilities,
            InnateKeywords = innateKeywords,
            Rarity = form.Rarity,
            IsToken = form.IsToken,
            Traits = (form.Traits ?? new List<string>()).Select(t => _schema.Trait(t)).ToList(),
            Clan = string.IsNullOrEmpty(form.Clan) ? SymbolId<ClanTag>.Invalid : _schema.Clan(form.Clan),
            // 构筑期修正：对局中不生效，单独成一组，不进 Abilities。
            DeckModifiers = (form.DeckModRows ?? new List<DeckModRow>())
                .Where(r => r != null)
                .Select(RowToDeckMod)
                .Where(m => m != null)
                .ToList(),
        };
    }

    /// 构筑修正行 -> DeckBuildModifier。
    private DeckBuildModifier RowToDeckMod(DeckModRow r)
    {
        if (r == null) return null;
        var kind = r.Kind switch
        {
            "size" => DeckModKind.ModifyDeckSize,
            "leader_life" => DeckModKind.ModifyLeaderStartLife,
            "hand" => DeckModKind.ModifyStartingHandSize,
            "ep" or "sep" => DeckModKind.ModifyStartEvolvePoints,
            "self_copy" => DeckModKind.OverrideSelfCopyLimit,
            "allow_clan_fixed" => DeckModKind.AllowSpecificClan,
            "allow_clan_choose" => DeckModKind.AllowChosenClans,
            _ => DeckModKind.ModifyDeckSize,
        };
        return new DeckBuildModifier
        {
            Kind = kind,
            Value = r.Value,
            TargetClan = r.Arg ?? "",
            ExclusiveGroup = r.ExclusiveGroup ?? "",
            StackPerCopy = r.StackPerCopy,
        };
    }

    /// DeckBuildModifier -> 构筑修正行。
    private static DeckModRow DeckModToRow(DeckBuildModifier m)
    {
        if (m == null) return null;
        return new DeckModRow
        {
            Kind = m.Kind switch
            {
                DeckModKind.ModifyDeckSize => "size",
                DeckModKind.ModifyLeaderStartLife => "leader_life",
                DeckModKind.ModifyStartingHandSize => "hand",
                DeckModKind.ModifyStartEvolvePoints => "ep",
                DeckModKind.OverrideSelfCopyLimit => "self_copy",
                DeckModKind.AllowSpecificClan => "allow_clan_fixed",
                DeckModKind.AllowChosenClans => "allow_clan_choose",
                _ => "size",
            },
            Value = m.Value,
            Arg = m.TargetClan ?? "",
            ExclusiveGroup = m.ExclusiveGroup ?? "",
            StackPerCopy = m.StackPerCopy,
        };
    }

    /// 把 CardDef 反填回表单。
    /// 这时候**不能**返回一个「少了几个效果」的表单 —— 那会让玩家
    public bool TryCardDefToForm(CardDef def, out CardFormModel form, out string reason)
    {
        form = null;
        reason = "";
        if (def == null) { reason = "CardDef 为空"; return false; }

        // 含激奏/结晶/纹章/信仰/融合的卡超出表单表达能力。
        // 把整条融合链/结晶效果删掉，而界面上看不出任何异常。
        if (def.AccelerateDef != null || def.CrystallizeDef != null
            || def.CrestDef != null || def.FaithDef != null || def.HasFuse)
        {
            reason = "该卡含激奏/结晶/纹章/信仰/融合，超出表单表达能力（请改用积木或脚本模式）";
            return false;
        }

        var f = new CardFormModel
        {
            CardId = def.CardId,
            NameChs = def.Name ?? "",
            NameEng = def.Name ?? "",
            Kind = def.Kind.ToString(),
            Clan = def.Clan.IsValid ? def.Clan.Name : null,
            Traits = (def.Traits ?? Array.Empty<SymbolId<TraitTag>>()).Select(t => t.Name).ToList(),
            Cost = def.BaseCost,
            Attack = def.BaseAttack,
            Life = def.BaseLife,
            IsToken = def.IsToken,
            // 构筑期修正反译成表单行。不处理的话，一张带扩容的卡
            // 用表单读回再存，扩容效果就悄悄没了 —— 而卡面中文看不出区别。
            DeckModRows = (def.DeckModifiers ?? new List<DeckBuildModifier>())
                .Where(m => m != null)
                .Select(DeckModToRow)
                .Where(r => r != null)
                .ToList(),
        };

        // InnateKeywords 是卡牌定义属性，不在 Abilities 里。
        // 玩家再存一次就把关键词全弄丢了 —— 而卡面中文看不出区别。
        foreach (var ik in def.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>())
            if (ik.IsValid && !string.IsNullOrWhiteSpace(ik.Name) && !f.Keywords.Contains(ik.Name))
                f.Keywords.Add(ik.Name);

        foreach (var ab in def.Abilities ?? Array.Empty<AbilityDef>())
        {
            // 关键词 → 勾选项。带参的要把 (N) 一起带上，否则读回后次数没了。
            if (ab?.Trigger?.Event == CoreEvent.PassiveAura
                && (ab.Costs == null || ab.Costs.Count == 0)
                && ab.Body != null && ab.Body.Count == 1
                && ab.Body[0] is ModifyKeywordNode mk && mk.Op == KeywordOp.Grant)
            {
                string kwEntry = mk.Value is NumExpr { Op: NumOp.Const } kv
                    ? mk.Keyword.Name + "(" + kv.Value + ")"
                    : mk.Keyword.Name;
                if (!f.Keywords.Contains(kwEntry)) f.Keywords.Add(kwEntry);
                continue;
            }

            // 初始吟唱
            if (ab?.Trigger?.Event == CoreEvent.PassiveAura
                && ab.Costs != null && ab.Costs.Count == 1
                && ab.Costs[0].Kind == CostKind.Countdown
                && (ab.Body == null || ab.Body.Count == 0))
            {
                f.Countdown = ab.Costs[0].Amount != null && ab.Costs[0].Amount.Op == NumOp.Const
                    ? ab.Costs[0].Amount.Value : 0;
                continue;
            }

            // 除关键词与吟唱外的任何能力，表单都表达不了 ——
            // 表单只负责基础信息，效果一律交给效果端。
            reason = "该卡含效果能力，表单只处理基础信息；请在积木 / AST / 英文端编辑效果";
            return false;
        }

        form = f;
        return true;
    }
}
```

### `src/KernelV3/Diy/DiyWorkspace.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Lang;

namespace ShadowverseFan.KernelV3.Diy;

/// DIY 工作区：把「编译期」与「运行时」的符号表、词法表、术语表绑成一套。
/// 新兵种「机甲」、新计数器「剑意」、新职业。这些词必须同时进入四处，
public sealed class DiyWorkspace
{
    public CompileContext Context { get; }
    public BattleState State => Context.State;
    public GameSchema Schema => Context.Schema;
    public Lexicon Lexicon => Context.Lexicon;
    public Glossary Glossary { get; }
    public ChineseCardPrinter Printer { get; }

    /// 本工作区里由玩家 DIY 出来的卡（按卡号索引）。
    private readonly Dictionary<int, CardDef> _diyCards = new();

    public IReadOnlyDictionary<int, CardDef> DiyCards => _diyCards;

    private DiyWorkspace(CompileContext ctx, Glossary glossary)
    {
        Context = ctx;
        Glossary = glossary ?? Glossary.CreateDefault();
        Printer = new ChineseCardPrinter(Glossary);
    }

    public static DiyWorkspace Create(int seed = 1, Glossary glossary = null)
    {
        var ctx = CompileContext.Create(seed);
        return new DiyWorkspace(ctx, glossary);
    }

    /// 换一个全新的 BattleState，并把已登记的卡定义重新灌进去。
    public BattleState ResetState()
    {
        // 必须复用工作区的 Schema，**不能** new BattleState(seed:31) 新造一套。
        // 规则也一并沿用，否则 ResetState 出来的局面与工作区其余部分不一致。
        var fresh = new BattleState(Context.Schema, 31, Context.State?.Rules);
        // 内置衍生卡（Fairy / Ominous Artifact 等）必须一起灌：
        // 而现象只是「召唤了 0 个妖精」，看起来像效果没实现。
        fresh.RegisterBuiltinTokens(Lexicon);
        // 卡定义属于「工作区」，不属于某一局：重建 State 后要灌回去。
        foreach (var kv in _diyCards) fresh.RegisterCard(kv.Value);
        foreach (var def in _registered) fresh.RegisterCard(def);
        return fresh;
    }

    private readonly List<CardDef> _registered = new();

    /// 接管一个已存在的上下文（共享它已有的词条与卡池）。
    public static DiyWorkspace For(CompileContext ctx, Glossary glossary = null)
        => new(ctx, glossary);

    // ---------------------------------------------------------------- 词条定义

    /// 注册自定义兵种。
    public SymbolId<TraitTag> DefineTrait(string name, string nameChs, string modSource = "diy")
    {
        if (string.IsNullOrWhiteSpace(name)) return SymbolId<TraitTag>.Invalid;
        var id = Schema.Trait(name.Trim(), modSource);
        Lexicon.AddTrait(name.Trim());
        if (!string.IsNullOrEmpty(nameChs)) Glossary.Add(name.Trim(), nameChs.Trim());
        Rebuild();
        return id;
    }

    /// 注册自定义计数器。
    public SymbolId<CounterTag> DefineCounter(string name, string nameChs, int min = 0, int max = 99,
                                              string modSource = "diy")
    {
        if (string.IsNullOrWhiteSpace(name)) return SymbolId<CounterTag>.Invalid;
        var id = Schema.Counter(name.Trim(), modSource);
        Schema.CounterLimits[name.Trim()] = (min, max);
        if (!string.IsNullOrEmpty(nameChs)) Glossary.Add(name.Trim(), nameChs.Trim());
        // 计数器初值也要落到运行时，否则卡面写「初始 0」而实际读不到。
        State.WriteCounter(0, id, min);
        State.WriteCounter(1, id, min);
        Rebuild();
        return id;
    }

    /// 注册自定义职业。
    public SymbolId<ClanTag> DefineClan(string name, string nameChs, string modSource = "diy")
    {
        if (string.IsNullOrWhiteSpace(name)) return SymbolId<ClanTag>.Invalid;
        var id = Schema.Clan(name.Trim(), modSource);
        Lexicon.AddClan(name.Trim());
        if (!string.IsNullOrEmpty(nameChs)) Glossary.Add(name.Trim(), nameChs.Trim());
        Rebuild();
        return id;
    }

    /// 注册自定义关键词。
    public SymbolId<KeywordTag> DefineKeyword(string name, string nameChs, string modSource = "diy")
    {
        if (string.IsNullOrWhiteSpace(name)) return SymbolId<KeywordTag>.Invalid;
        var id = Schema.Keyword(name.Trim(), modSource);
        Lexicon.AddKeyword(name.Trim());
        if (!string.IsNullOrEmpty(nameChs)) Glossary.Add(name.Trim(), nameChs.Trim());
        Rebuild();
        return id;
    }

    /// 注册卡名（让「Add a X to your hand」之类句子认得出 X）。
    public void DefineCardName(string name, int cardId)
    {
        if (string.IsNullOrWhiteSpace(name) || cardId <= 0) return;
        Lexicon.AddCard(name.Trim(), cardId);
        Rebuild();
    }

    private void Rebuild() => Lexicon.Build();

    // ---------------------------------------------------------------- 方式 ④：受限英文 CNL

    /// 受限英文造卡的入参。
    public sealed class CnlCardSpec
    {
        public int CardId { get; init; }
        public string Name { get; init; } = "";
        public string NameChs { get; init; } = "";
        public CardKind Kind { get; init; } = CardKind.Follower;
        public int Cost { get; init; }
        public int Attack { get; init; }
        public int Life { get; init; }
        public string Clan { get; init; }
        public IReadOnlyList<string> Traits { get; init; } = Array.Empty<string>();

        /// 整段官方英文卡面（含 Fanfare: / Evolve: / 关键词行）。
        public string EngText { get; init; } = "";

        /// 可选的 alt_modes（激奏/结晶/纹章/信仰）。
        public IReadOnlyList<(string typeEng, int cost, string textEng)> AltModes { get; init; }
            = Array.Empty<(string, int, string)>();
    }

    /// 受限英文自然语言造卡。
    public CardDef CompileFromEnglishCnl(CnlCardSpec spec, out IReadOnlyList<string> errors)
    {
        if (spec == null) { errors = new[] { "spec 为空" }; return null; }

        if (!string.IsNullOrEmpty(spec.Name)) DefineCardName(spec.Name, spec.CardId);

        var traits = new List<SymbolId<TraitTag>>();
        foreach (var t in spec.Traits ?? Array.Empty<string>())
            traits.Add(Schema.Trait(t));

        var clan = string.IsNullOrEmpty(spec.Clan)
            ? SymbolId<ClanTag>.Invalid
            : Schema.Clan(spec.Clan);

        var res = Context.Compile(spec.EngText, spec.AltModes?.ToArray(), spec.Name, spec.CardId);
        errors = res.Errors;

        var def = new CardDef
        {
            CardId = spec.CardId,
            Name = string.IsNullOrEmpty(spec.NameChs) ? spec.Name : spec.NameChs,
            Kind = spec.Kind,
            BaseCost = spec.Cost,
            BaseAttack = spec.Attack,
            BaseLife = spec.Life,
            Abilities = res.Abilities,
            // 卡面裸关键词（Ward / Rush …）是卡牌定义属性，编译期收集在 Result 上。
            // 不传会让 DIY 造的卡「卡面写着守护、实际不守护」。
            InnateKeywords = res.InnateKeywords,
            Traits = traits,
            Clan = clan,
            HasFuse = res.HasFuse,
            FuseMaterialFilter = res.FuseMaterialFilter,
            CrestDef = res.CrestDef,
            FaithDef = res.FaithDef,
            AccelerateDef = res.AccelerateDef,
            CrystallizeDef = res.CrystallizeDef,
            SourceText = spec.EngText,
        };
        return def;
    }


    // ---------------------------------------------------------------- 方式 ⑤：PyAST DSL

    /// 从 PyAST DSL 文本编译一张卡（204 号文档第五节第 2 步）。
    public CardDef CompileFromCanonicalAst(string dslText, out IReadOnlyList<string> errors)
    {
        if (string.IsNullOrWhiteSpace(dslText))
        {
            errors = new[] { "DSL 文本为空" };
            return null;
        }

        var parser = new AstCanonicalParser(Schema, Lexicon);
        var def = parser.ParseCard(dslText);
        errors = parser.Errors.ToList();

        if (def == null) return null;
        // 解析器只填 AST 字段，卡名要先登记进词法层，
        // 否则同一张卡里的 summon/transform 按名反查会查不到自己。
        if (!string.IsNullOrEmpty(def.Name)) DefineCardName(def.Name, def.CardId);
        def = new CardDef
        {
            CardId = def.CardId,
            Name = def.Name,
            NameChs = def.NameChs,
            Kind = def.Kind,
            BaseCost = def.BaseCost,
            BaseAttack = def.BaseAttack,
            BaseLife = def.BaseLife,
            Abilities = def.Abilities,
            Traits = def.Traits,
            InnateKeywords = def.InnateKeywords,
            Clan = def.Clan,
            HasFuse = def.HasFuse,
            FuseMaterialFilter = def.FuseMaterialFilter,
            CrestDef = def.CrestDef,
            FaithDef = def.FaithDef,
            AccelerateDef = def.AccelerateDef,
            CrystallizeDef = def.CrystallizeDef,
            IsToken = def.IsToken,
            // rarity 与 innate counters 也必须带走：
            // 漏了它们，导入导出一轮后稀有度归 0、纹章层数归 0。
            Rarity = def.Rarity,
            InnateCounters = def.InnateCounters,
            SourceText = dslText,
        };
        return def;
    }


    /// 从 PyAST DSL 的**效果块**（纯能力列表，无卡头）编译。
    public List<AbilityDef> CompileAbilitiesFromCanonicalAst(string effectBlock, out IReadOnlyList<string> errors)
    {
        var parser = new AstCanonicalParser(Schema, Lexicon);
        List<AbilityDef> abilities = null;
        try { abilities = parser.ParseAbilities(effectBlock ?? ""); }
        catch (Exception ex)
        {
            errors = new[] { "AST 解析失败：" + ex.Message };
            return null;
        }
        errors = parser.Errors.ToList();
        return abilities;
    }

    /// 把一张卡导出成 PyAST DSL 文本（与 CompileFromCanonicalAst 互逆）。
    public string ExportCanonicalAst(CardDef def) => AstCanonicalPrinter.PrintCard(def);

    /// 把造好的卡登记进本工作区与运行时卡池。
    public void Register(CardDef def)
    {
        if (def == null || def.CardId <= 0) return;
        _diyCards[def.CardId] = def;
        _registered.Add(def);
        State.RegisterCard(def);
        DefineCardName(def.Name, def.CardId);
    }

    /// 渲染中文卡面（造卡结果立刻能看到人话）。
    public string PrintChinese(CardDef def) => Printer.PrintCard(def);

    // ---------------------------------------------------------------- 门禁辅助

    /// 两张卡的**结构等价**判定，用于四端同构门禁。
    /// 只要语义一致就必须判等，而注释、空白、字段书写顺序都不该影响结论。
    private static string PrintNormalized(IReadOnlyList<AbilityDef> abilities)
    {
        var norm = new List<AbilityDef>();
        foreach (var ab in abilities ?? Array.Empty<AbilityDef>())
        {
            norm.Add(new AbilityDef
            {
                Trigger = ab.Trigger,
                Condition = NormalizeBoolDeep(ab.Condition),
                Costs = ab.Costs,
                Body = (ab.Body ?? Array.Empty<EffectNode>()).Select(NormalizeNode).ToList(),
            });
        }
        return AstCanonicalPrinter.PrintAbilities(norm);
    }

    /// 归一化一条 AbilityDef（用于被授予的能力）。
    private static AbilityDef NormalizeAbility(AbilityDef ab)
    {
        if (ab == null) return null;
        return new AbilityDef
        {
            Trigger = ab.Trigger,
            Condition = NormalizeBoolDeep(ab.Condition),
            Costs = ab.Costs,
            Body = (ab.Body ?? Array.Empty<EffectNode>()).Select(NormalizeNode).ToList(),
        };
    }

    private static BoolExpr NormalizeBool(BoolExpr e)
    {
        if (e is AndExpr a)
        {
            var kept = a.Items.Where(x => !(x is ConstBoolExpr c && c.Value)).ToList();
            if (kept.Count == 0) return BoolExpr.True;
            if (kept.Count == 1) return kept[0];
            return new AndExpr(kept);
        }
        return e;
    }

    /// All 模式的 Count 归一成 null（语义等价，避免假红）。
    private static EffectNode NormalizeNode(EffectNode n)
    {
        switch (n)
        {
            case DealDamageNode d:
                return new DealDamageNode { Target = NormalizeTarget(d.Target), Amount = NormalizeNum(d.Amount), IsSplit = d.IsSplit, IsAbility = d.IsAbility };
            case RestoreLifeNode r:
                return new RestoreLifeNode { Target = NormalizeTarget(r.Target), Amount = NormalizeNum(r.Amount), FullRestore = r.FullRestore };
            case MoveZoneNode m:
                return new MoveZoneNode { Target = NormalizeTarget(m.Target), ToZone = m.ToZone, IsDestroy = m.IsDestroy, OutSlot = m.OutSlot };
            case SelectTargetNode s:
                return new SelectTargetNode { Target = NormalizeTarget(s.Target), OutSlot = s.OutSlot };
            case ModifyStatsNode ms:
                return new ModifyStatsNode { Target = NormalizeTarget(ms.Target), Op = ms.Op, Attack = NormalizeNum(ms.Attack), Life = NormalizeNum(ms.Life), Duration = ms.Duration };
            case ModifyKeywordNode mk:
                return new ModifyKeywordNode { Target = NormalizeTarget(mk.Target), Op = mk.Op, Keyword = mk.Keyword, Value = mk.Value, Duration = mk.Duration };

            // 被授予的能力内部同样有条件与目标，也必须归一化：
            // [Compare, HasKind] 会被判成两个不同的卡。
            case SpawnCardNode sp:
                return new SpawnCardNode
                {
                    SourceKind = sp.SourceKind, CardId = sp.CardId, CardName = sp.CardName,
                    IsCrest = sp.IsCrest, CrestDef = sp.CrestDef, IsExactCopy = sp.IsExactCopy,
                    AddDepartedTrait = sp.AddDepartedTrait,
                    CopyFrom = NormalizeTarget(sp.CopyFrom),
                    ToOwner = sp.ToOwner, ToZone = sp.ToZone,
                    Count = NormalizeNum(sp.Count), OutSlot = sp.OutSlot,
                    OfferCount = sp.OfferCount,
                };

            case GrantAbilityNode ga:
                return new GrantAbilityNode
                {
                    Target = NormalizeTarget(ga.Target),
                    Granted = NormalizeAbility(ga.Granted),
                    Duration = ga.Duration,
                };

            case GrantCounterAbilityNode gc:
                return new GrantCounterAbilityNode
                {
                    Counter = gc.Counter,
                    Owner = gc.Owner,
                    Granted = NormalizeAbility(gc.Granted),
                };
            case ConditionalNode cd:
                return new ConditionalNode
                {
                    Condition = NormalizeBoolDeep(cd.Condition),
                    Then = (cd.Then ?? Array.Empty<EffectNode>()).Select(NormalizeNode).ToList(),
                    Else = (cd.Else ?? Array.Empty<EffectNode>()).Select(NormalizeNode).ToList(),
                };
            case LoopNode lp:
                return new LoopNode { Kind = lp.Kind, Count = NormalizeNum(lp.Count), Collection = NormalizeTarget(lp.Collection), Until = NormalizeBoolDeep(lp.Until), Body = (lp.Body ?? Array.Empty<EffectNode>()).Select(NormalizeNode).ToList(), MaxIterations = lp.MaxIterations };
            case BranchModeNode bm:
                return new BranchModeNode
                {
                    Kind = bm.Kind,
                    PickCount = bm.PickCount,
                    Options = (bm.Options ?? Array.Empty<IReadOnlyList<EffectNode>>())
                        .Select(o => (IReadOnlyList<EffectNode>)o.Select(NormalizeNode).ToList()).ToList(),
                };
            default:
                return n;
        }
    }

    private static NumExpr NormalizeNum(NumExpr e)
    {
        if (e == null) return null;
        return new NumExpr
        {
            Op = e.Op, Value = e.Value, Stat = e.Stat,
            Of = NormalizeTarget(e.Of), Counter = e.Counter, Arith = e.Arith,
            Args = (e.Args ?? Array.Empty<NumExpr>()).Select(NormalizeNum).ToList(),
            Cond = NormalizeBool(e.Cond),
            Then = NormalizeNum(e.Then),
            Else = NormalizeNum(e.Else),
            TakeMax = e.TakeMax,
        };
    }

    private static BoolExpr NormalizeBoolDeep(BoolExpr e)
    {
        if (e == null) return null;
        if (e is AndExpr a)
        {
            // And 是集合语义：项目顺序不影响含义，归一化时排序，
            // 还必须**扁平化嵌套 And**：积木端会把 where 拆成
            // 只排顶层不拍平的话两者结构仍然不同 —— 表现为积木往返判等失败。
            var kept = new List<BoolExpr>();
            void Flatten(BoolExpr x)
            {
                if (x is ConstBoolExpr cb) { if (cb.Value) kept.Add(BoolExpr.True); return; }
                var nx = NormalizeBoolDeep(x);
                if (nx is AndExpr na) { foreach (var y in na.Items) kept.Add(y); return; }
                kept.Add(nx);
            }
            foreach (var x in a.Items) Flatten(x);
            kept = kept.Where(x => !(x is ConstBoolExpr c2 && c2.Value)).ToList();
            if (kept.Count == 0) return BoolExpr.True;
            if (kept.Count == 1) return kept[0];
            // 排序键必须含内容：只按类型名排的话，两个 CompareExpr
            // 不同端产出的顺序不同，判等就随机失败。
            kept = kept.OrderBy(x => x.GetType().Name, StringComparer.Ordinal)
                       .ThenBy(x => AstCanonicalPrinter.PrintBoolExpr(x), StringComparer.Ordinal)
                       .ToList();
            return new AndExpr(kept);
        }
        if (e is CompareExpr cmp)
            return new CompareExpr { Left = NormalizeNum(cmp.Left), Op = cmp.Op, Right = NormalizeNum(cmp.Right) };
        if (e is HasKindExpr hk)
            return new HasKindExpr { Kind = hk.Kind, Of = NormalizeTarget(hk.Of) };
        if (e is HasTraitExpr ht)
            return new HasTraitExpr { Trait = ht.Trait, Of = NormalizeTarget(ht.Of) };
        if (e is HasClanExpr hcl)
            return new HasClanExpr { Clan = hcl.Clan, Clans = hcl.Clans,
                                     IsSelfClan = hcl.IsSelfClan, Of = NormalizeTarget(hcl.Of) };
        if (e is HasPackExpr hpk)
            return new HasPackExpr { PackId = hpk.PackId, Of = NormalizeTarget(hpk.Of) };
        if (e is NotSameEntityExpr ne)
            return new NotSameEntityExpr { ExcludeSlot = ne.ExcludeSlot, Of = NormalizeTarget(ne.Of) };
        return e;
    }

    private static TargetSpec NormalizeTarget(TargetSpec t)
    {
        if (t == null) return null;
        // 无论 Count 是否已为 null，Where 都要深归一 —— 嵌套的 count(...)/where(...)
        // 里还有目标，只在外层判断会漏掉它们。
        if (t.Mode != SelectMode.All)
        {
            return new TargetSpec
            {
                SourceKind = t.SourceKind, Owner = t.Owner, Zone = t.Zone, Slot = t.Slot,
                Mode = t.Mode, Count = t.Count, Where = NormalizeBoolDeep(t.Where), Sort = t.Sort,
                SortDescending = t.SortDescending, DistinctByName = t.DistinctByName,
                DuplicatesOnly = t.DuplicatesOnly, History = t.History, IncludeLeader = t.IncludeLeader,
                TopN = t.TopN, CardId = t.CardId, CardName = t.CardName,
            };
        }
        return new TargetSpec
        {
            SourceKind = t.SourceKind, Owner = t.Owner, Zone = t.Zone, Slot = t.Slot,
            Mode = t.Mode, Count = null, Where = NormalizeBoolDeep(t.Where), Sort = t.Sort,
            SortDescending = t.SortDescending, DistinctByName = t.DistinctByName,
            DuplicatesOnly = t.DuplicatesOnly, History = t.History, IncludeLeader = t.IncludeLeader,
            TopN = t.TopN, CardId = t.CardId, CardName = t.CardName,
        };
    }

    /// 两张子卡（激奏/结晶/纹章/信仰）是否等价。
        /// 把构筑期修正打成一行的稳定文本，用于判等。
    private static string PrintDeckMods(IReadOnlyList<DeckBuildModifier> mods)
    {
        if (mods == null || mods.Count == 0) return "";
        return string.Join(";", mods
            .Where(m => m != null)
            .Select(m => m.Kind + "/" + m.Value + "/" + m.Value2 + "/" + (m.TargetClan ?? "")
                         + "/" + m.StackPerCopy + "/" + (m.ExclusiveGroup ?? "")));
    }

private static bool SubEqual(CardDef x, CardDef y, string label, out string diff)
    {
        diff = "";
        if (x == null && y == null) return true;
        if (x == null || y == null) { diff = label + " 子卡一方为 null"; return false; }
        if (x.BaseCost != y.BaseCost) { diff = label + " 费用不同：" + x.BaseCost + " vs " + y.BaseCost; return false; }

        var (kx, rx) = SplitKeywords(x.Abilities);
        var (ky, ry) = SplitKeywords(y.Abilities);
        string skx = string.Join(",", kx.OrderBy(z => z, StringComparer.Ordinal));
        string sky = string.Join(",", ky.OrderBy(z => z, StringComparer.Ordinal));
        if (skx != sky) { diff = label + " 关键词不同：A=[" + skx + "] B=[" + sky + "]"; return false; }

        string sx = AstCanonicalPrinter.PrintAbilities(rx);
        string sy = AstCanonicalPrinter.PrintAbilities(ry);
        if (sx != sy) { diff = label + " 能力不同：\n  A=" + sx + "\n  B=" + sy; return false; }
        return true;
    }

    private static (List<string> keywords, List<AbilityDef> rest) SplitKeywords(
        IReadOnlyList<AbilityDef> abilities)
    {
        var kws = new List<string>();
        var rest = new List<AbilityDef>();
        foreach (var ab in abilities ?? Array.Empty<AbilityDef>())
        {
            bool isBareKeyword = ab?.Trigger?.Event == CoreEvent.PassiveAura
                                 && ab.Body != null && ab.Body.Count == 1
                                 && ab.Body[0] is ModifyKeywordNode mk
                                 && mk.Op == KeywordOp.Grant;
            if (isBareKeyword)
            {
                var mk2 = (ModifyKeywordNode)ab.Body[0];
                kws.Add(mk2.Value != null && mk2.Value.Op == NumOp.Const
                    ? mk2.Keyword.Name + "(" + mk2.Value.Value + ")"
                    : mk2.Keyword.Name);
                continue;
            }
            rest.Add(ab);
        }
        return (kws, rest);
    }

    public static bool StructurallyEqual(CardDef a, CardDef b, out string diff)
    {
        diff = "";
        if (a == null || b == null) { diff = "一方为 null"; return false; }
        if (a.Kind != b.Kind) { diff = "卡种不同"; return false; }
        if (a.BaseCost != b.BaseCost) { diff = "费用不同"; return false; }
        if (a.BaseAttack != b.BaseAttack) { diff = "攻击不同"; return false; }
        if (a.BaseLife != b.BaseLife) { diff = "生命不同"; return false; }

        // 裸关键词（PassiveAura 上的 Grant）是**集合**，不是序列：
        // 只比后者会把「InnateKeywords 丢了」判成等价。
        var (ka, ra) = SplitKeywords(a.Abilities);
        var (kb, rb) = SplitKeywords(b.Abilities);
        ka.AddRange((a.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>()).Select(x => x.Name));
        kb.AddRange((b.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>()).Select(x => x.Name));
        ka = ka.Where(x => !string.IsNullOrEmpty(x)).Distinct().ToList();
        kb = kb.Where(x => !string.IsNullOrEmpty(x)).Distinct().ToList();

        string sak = string.Join(",", ka.OrderBy(x => x, StringComparer.Ordinal));
        string sbk = string.Join(",", kb.OrderBy(x => x, StringComparer.Ordinal));
        if (sak != sbk) { diff = "裸关键词不同：A=[" + sak + "] B=[" + sbk + "]"; return false; }

        string sa = PrintNormalized(ra);
        string sb = PrintNormalized(rb);
        if (sa != sb)
        {
            diff = "能力不同：\n  A=" + sa + "\n  B=" + sb;
            return false;
        }

        // 卡牌顶层的融合声明与四个子卡必须纳入判等。
        // 不判它们，「Fuse: Loot cards」往返后变成「不能融合」也会被判成等价 ——
        // 而这正是「打印出来一样、实战完全不同」的盲区。
        if (a.HasFuse != b.HasFuse) { diff = "HasFuse 不同"; return false; }

        // All 模式的 Count 是等价字段（null 与 Const(1) 都表示「所有」），
        // 比对前先归一，否则会把同一份筛选判成两份。
        string fa = AstCanonicalPrinter.PrintTargetExpr(
            a.FuseMaterialFilter == null ? null : NormalizeTarget(a.FuseMaterialFilter));
        string fb = AstCanonicalPrinter.PrintTargetExpr(
            b.FuseMaterialFilter == null ? null : NormalizeTarget(b.FuseMaterialFilter));
        if (fa != fb) { diff = "融合材料过滤不同：A=" + fa + " B=" + fb; return false; }

        if (!SubEqual(a.AccelerateDef, b.AccelerateDef, "激奏", out diff)) return false;
        if (!SubEqual(a.CrystallizeDef, b.CrystallizeDef, "结晶", out diff)) return false;
        if (!SubEqual(a.CrestDef, b.CrestDef, "纹章", out diff)) return false;
        if (!SubEqual(a.FaithDef, b.FaithDef, "信仰", out diff)) return false;

        string ta = string.Join(",", (a.Traits ?? Array.Empty<SymbolId<TraitTag>>()).Select(x => x.Name).OrderBy(x => x));
        string tb = string.Join(",", (b.Traits ?? Array.Empty<SymbolId<TraitTag>>()).Select(x => x.Name).OrderBy(x => x));
        if (ta != tb) { diff = "兵种不同：A=[" + ta + "] B=[" + tb + "]"; return false; }

        // 构筑期修正也必须纳入判等。
        // 而卡面中文读起来完全一样，只有组牌时才会发现牌组上限没变。
        string da = PrintDeckMods(a.DeckModifiers);
        string db = PrintDeckMods(b.DeckModifiers);
        if (da != db) { diff = "构筑期修正不同：A=[" + da + "] B=[" + db + "]"; return false; }

        // 卡包归属与 Token 标记同样影响「能否进构筑」，一并纳入。
        if (!string.Equals(a.PackId ?? "", b.PackId ?? "", StringComparison.OrdinalIgnoreCase))
        { diff = "PackId 不同：A=" + a.PackId + " B=" + b.PackId; return false; }
        if (a.IsToken != b.IsToken) { diff = "IsToken 不同"; return false; }

        // 卡面自带关键词（InnateKeywords）也参与判等：
        // 它决定「守护魔像有没有守护」，而卡面中文只在 Abilities 里体现。
        string ika = string.Join(",", (a.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>()).Select(x => x.Name).OrderBy(x => x));
        string ikb = string.Join(",", (b.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>()).Select(x => x.Name).OrderBy(x => x));
        if (ika != ikb) { diff = "自带关键词不同：A=[" + ika + "] B=[" + ikb + "]"; return false; }

        return true;
    }
}
```

### `src/KernelV3/Diy/Json.cs`

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace ShadowverseFan.KernelV3.Diy;

/// 极简 JSON 写入器（只做序列化，不做解析）。
public static class Json
{
    public static string Write(object o)
    {
        var sb = new StringBuilder();
        Emit(sb, o);
        return sb.ToString();
    }


    /// 缩进版输出：给玩家看的 AST JSON 必须是能读的，一行流没法改。
    public static string WritePretty(object o, int indentWidth = 2)
    {
        var sb = new StringBuilder();
        EmitPretty(sb, o, 0, indentWidth);
        return sb.ToString();
    }

    private static void EmitPretty(StringBuilder sb, object o, int depth, int iw)
    {
        string pad = new string(' ', depth * iw);
        string padIn = new string(' ', (depth + 1) * iw);

        switch (o)
        {
            case null: sb.Append("null"); return;
            case string s: Escape(sb, s); return;
            case bool b: sb.Append(b ? "true" : "false"); return;
            case int i: sb.Append(i.ToString(CultureInfo.InvariantCulture)); return;
            case long l: sb.Append(l.ToString(CultureInfo.InvariantCulture)); return;
            case IDictionary<string, object> map:
            {
                if (map.Count == 0) { sb.Append("{}"); return; }
                sb.Append('{').Append('\n');
                bool first = true;
                foreach (var kv in map)
                {
                    if (!first) sb.Append(',').Append('\n');
                    first = false;
                    sb.Append(padIn);
                    Escape(sb, kv.Key);
                    sb.Append(": ");
                    EmitPretty(sb, kv.Value, depth + 1, iw);
                }
                sb.Append('\n').Append(pad).Append('}');
                return;
            }
            case IEnumerable seq:
            {
                var items = new List<object>();
                foreach (var x in seq) items.Add(x);
                if (items.Count == 0) { sb.Append("[]"); return; }
                sb.Append('[').Append('\n');
                for (int i = 0; i < items.Count; i++)
                {
                    if (i > 0) sb.Append(',').Append('\n');
                    sb.Append(padIn);
                    EmitPretty(sb, items[i], depth + 1, iw);
                }
                sb.Append('\n').Append(pad).Append(']');
                return;
            }
            default: Escape(sb, o.ToString()); return;
        }
    }
    private static void Emit(StringBuilder sb, object o)
    {
        switch (o)
        {
            case null:
                sb.Append("null");
                return;
            case string s:
                Escape(sb, s);
                return;
            case bool b:
                sb.Append(b ? "true" : "false");
                return;
            case int i:
                sb.Append(i.ToString(CultureInfo.InvariantCulture));
                return;
            case long l:
                sb.Append(l.ToString(CultureInfo.InvariantCulture));
                return;
            case IDictionary<string, object> map:
                EmitMap(sb, map);
                return;
            case IEnumerable seq:
                EmitSeq(sb, seq);
                return;
            default:
                Escape(sb, o.ToString());
                return;
        }
    }

    private static void EmitMap(StringBuilder sb, IDictionary<string, object> m)
    {
        sb.Append('{');
        bool first = true;
        foreach (var kv in m)
        {
            if (!first) sb.Append(", ");
            first = false;
            Escape(sb, kv.Key);
            sb.Append(": ");
            Emit(sb, kv.Value);
        }
        sb.Append('}');
    }

    private static void EmitSeq(StringBuilder sb, IEnumerable seq)
    {
        sb.Append('[');
        bool first = true;
        foreach (var it in seq)
        {
            if (!first) sb.Append(", ");
            first = false;
            Emit(sb, it);
        }
        sb.Append(']');
    }

    private static void Escape(StringBuilder sb, string s)
    {
        sb.Append('"');
        foreach (var c in s)
        {
            switch (c)
            {
                case '"': sb.Append("\\\""); break;
                case '\\': sb.Append("\\\\"); break;
                case '\n': sb.Append("\\n"); break;
                case '\r': sb.Append("\\r"); break;
                case '\t': sb.Append("\\t"); break;
                default: sb.Append(c); break;
            }
        }
        sb.Append('"');
    }
}
```

### `src/KernelV3/Diy/ReanimateHelper.cs`

```csharp
using System;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.KernelV3.Diy;

// ============================================================================
// 亡者召还（Reanimate N）的标准 AST 构造与解构
// 为什么必须收成一个助手：这条节点有 9 个字段缺一不可
// ============================================================================
public static class ReanimateHelper
{
    /// 构造 Reanimate(N) 节点。
    /// 口径必须是 BaseCost 而不是 Cost：被减费过的随从，当前费用与基础费用不同，
    public static SpawnCardNode Build(NumExpr costCap)
    {
        var cap = costCap ?? NumExpr.Const(0);
        return new SpawnCardNode
        {
            SourceKind = CardSourceKind.CopyOfTarget,
            CopyFrom = new TargetSpec
            {
                SourceKind = TargetSourceKind.Zone,
                Zone = ZoneRef.Cemetery,
                Owner = ZoneScope.Self,
                Mode = SelectMode.Random,
                Count = NumExpr.Const(1),
                History = HistoryScope.DestroyedThisMatch,
                Sort = SortKey.BaseCost,
                SortDescending = true,
                Where = BoolExpr.And(
                    new CompareExpr
                    {
                        Left = NumExpr.Prop(StatKey.BaseCost, TargetSpec.Item),
                        Op = CompareOp.Le,
                        Right = cap,
                    },
                    new HasKindExpr { Kind = CardKind.Follower, Of = TargetSpec.Item }),
            },
            ToZone = ZoneRef.Board,
            ToOwner = ZoneScope.Self,
            Count = NumExpr.Const(1),
            AddDepartedTrait = true,
        };
    }

    /// 判断这是不是一个标准的 Reanimate 节点。
    public static bool IsReanimate(SpawnCardNode sp)
        => sp != null && sp.AddDepartedTrait && sp.SourceKind == CardSourceKind.CopyOfTarget;

    /// 从 Reanimate 节点里取出费用上限 N。
    public static bool TryExtractCostCap(SpawnCardNode sp, out NumExpr costCap)
    {
        costCap = null;
        if (!IsReanimate(sp)) return false;

        var w = sp.CopyFrom?.Where;
        var items = w is AndExpr a ? a.Items : new[] { w };
        foreach (var x in items)
        {
            if (x is CompareExpr c && c.Left != null
                && c.Left.Op == NumOp.Property && c.Left.Stat == StatKey.BaseCost
                && c.Op == CompareOp.Le)
            {
                costCap = c.Right;
                return true;
            }
        }
        return false;
    }
}
```

