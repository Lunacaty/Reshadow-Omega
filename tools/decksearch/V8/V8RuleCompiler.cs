using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Rule Compiler & Relation Index (Section 3.1 & Section 7)
//
// Compiles KernelV3 EffectNode AST, NumExpr, BoolExpr, CardDef, and core
// TurnRunner/CombatResolver/Winner() semantics into a parameterized relation
// index: preconditions, reads, writes, consumes, triggers, reset boundaries,
// visibility timing, and indirect reachability from a legal decklist.
//
// Strict Redlines:
//   - Zero card-name checks, zero deck-archetype tables, zero hardcoded roles.
//   - All operator semantics are derived purely from AST nodes & schema symbols.
//   - Supports bijective CardId permutation & name scrubbing for Gate-1 tests.
// ============================================================================

public enum V8EffectChannel
{
    EnemyLeaderDamage = 0,
    OwnLeaderHeal,
    BoardDamageOrDestroy,
    BoardPresenceAttack,
    StormOrRushAttack,
    DrawCards,
    ForceOpponentDraw,
    SpawnTokenOrCopy,
    ReturnToHand,
    CostReduction,
    StatBuff,
    CounterGain,
    CounterSpend,
    FuseTransform,
    EvolveOrSuperEvolve,
    ExtraTurn,
    VictoryCardMark,
    DirectWinMatch,
    DeckReplace,
    DamageShieldOrWard,
    PpRampOrRecover,
}

public sealed record V8ResourceTag(string Kind, string Key, ZoneScope Scope, bool ResetsAtTurnEnd);

public sealed record V8RuleOp
{
    public string OpId { get; init; } = "";
    public string AstSignature { get; init; } = "";
    public bool IsCoreAction { get; init; }
    public int CardId { get; init; } = -1;
    public CardKind CardKind { get; init; } = CardKind.Follower;
    public PlayerActionKind ActionKind { get; init; } = PlayerActionKind.PlayCard;
    public CoreEvent TriggerEvent { get; init; } = CoreEvent.OnPlay;
    public ActiveZoneScope ActiveZone { get; init; } = ActiveZoneScope.Hand;
    public int BaseCost { get; init; }
    public int BaseAttack { get; init; }
    public int BaseLife { get; init; }
    public int MaxTriggersPerTurn { get; init; }
    public bool IsIndirectReachable { get; init; }
    public bool IsLoopable { get; init; }
    public bool HasScalingExpr { get; init; }
    public int StaticNumericMagnitude { get; init; }
    public string ScalingCounterKey { get; init; } = "";
    public string VisibilityTiming { get; init; } = "public_on_play";
    public List<V8EffectChannel> WriteChannels { get; init; } = new();
    public List<V8ResourceTag> Reads { get; init; } = new();
    public List<V8ResourceTag> Writes { get; init; } = new();
    public List<V8ResourceTag> Consumes { get; init; } = new();
    public List<int> SpawnsOrTransformsCardIds { get; init; } = new();
    public List<string> ReplacedDeckNames { get; init; } = new();
}

public sealed class V8RuleIndex
{
    public string RulesHash { get; init; } = "";
    public int PermuteSeed { get; init; }
    public int InitialLeaderLife { get; init; } = 20;
    public int MaxBoardSize { get; init; } = 5;
    public int MaxHandSize { get; init; } = 9;
    public int MaxPpCap { get; init; } = 10;
    public List<V8RuleOp> Operators { get; init; } = new();
    public Dictionary<V8EffectChannel, List<V8RuleOp>> ByWriteChannel { get; init; } = new();
    public Dictionary<string, List<V8RuleOp>> ByWriteResource { get; init; } = new();
    public Dictionary<int, List<V8RuleOp>> ByCardId { get; init; } = new();
    public HashSet<int> ReachableCardIds { get; init; } = new();

    public IReadOnlyList<V8RuleOp> ProvidersFor(V8EffectChannel channel)
        => ByWriteChannel.TryGetValue(channel, out var list) ? list : Array.Empty<V8RuleOp>();

    public IReadOnlyList<V8RuleOp> ProvidersForResource(string resourceKey)
        => ByWriteResource.TryGetValue(resourceKey, out var list) ? list : Array.Empty<V8RuleOp>();
}

public static class V8RuleCompiler
{
    /// <summary>
    /// Compiles a CardPoolRuntime (optionally scoped to a legal decklist plus its
    /// transitive indirect-reachability closure) into a V8RuleIndex.
    /// When permuteSeed != 0, applies a deterministic bijective CardId permutation
    /// and ignores card names entirely (Gate 1 blind-test invariant).
    /// </summary>
    public static V8RuleIndex Compile(
        CardPoolRuntime runtime,
        IEnumerable<int> deckCardIds = null,
        int permuteSeed = 0)
    {
        ArgumentNullException.ThrowIfNull(runtime);
        var rules = runtime.Rules ?? MatchRules.CreateStandard();
        var allCards = runtime.AllCards;

        // 1. Compute indirect reachability closure from legal decklist (or full pool).
        var reachable = new HashSet<int>();
        var queue = new Queue<int>();
        if (deckCardIds != null)
        {
            foreach (int cid in deckCardIds)
                if (allCards.ContainsKey(cid) && reachable.Add(cid))
                    queue.Enqueue(cid);
        }
        else
        {
            foreach (int cid in allCards.Keys.OrderBy(x => x))
                if (reachable.Add(cid))
                    queue.Enqueue(cid);
        }

        var indirectSet = new HashSet<int>();
        var deckDefs = runtime.DeckDefs ?? DeckDefTable.CreateDefault();
        var nameToIds = allCards.Values
            .GroupBy(c => c.Name ?? "", StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.Select(x => x.CardId).OrderBy(x => x).ToArray(), StringComparer.OrdinalIgnoreCase);

        while (queue.Count > 0)
        {
            int cid = queue.Dequeue();
            if (!allCards.TryGetValue(cid, out var def)) continue;
            foreach (int nextId in ExtractReferencedCardIds(def, allCards, nameToIds, deckDefs))
            {
                if (allCards.ContainsKey(nextId) && reachable.Add(nextId))
                {
                    indirectSet.Add(nextId);
                    queue.Enqueue(nextId);
                }
            }
        }

        // 2. Optional bijective CardId permutation (for Gate-1 invariance testing).
        var idMap = BuildPermutationMap(allCards.Keys, permuteSeed);
        int MapId(int rawId) => idMap != null && idMap.TryGetValue(rawId, out int mapped) ? mapped : rawId;

        var ops = new List<V8RuleOp>();

        // 3. Register core engine operators (TurnRunner / CombatResolver / Winner()).
        RegisterCoreEngineOperators(ops, rules);

        // 4. Compile every reachable CardDef AST into parameterized V8RuleOps.
        // Order by canonical AST signature when permuted so ordering is also ID-invariant.
        var compiledCardOps = new List<V8RuleOp>();
        foreach (int rawCid in reachable)
        {
            if (!allCards.TryGetValue(rawCid, out var def)) continue;
            bool isIndirect = indirectSet.Contains(rawCid);
            CompileCardDef(def, MapId(rawCid), isIndirect, MapId, compiledCardOps);
        }

        compiledCardOps.Sort((a, b) =>
        {
            int cmp = StringComparer.Ordinal.Compare(a.AstSignature, b.AstSignature);
            if (cmp != 0) return cmp;
            cmp = a.BaseCost.CompareTo(b.BaseCost);
            if (cmp != 0) return cmp;
            return a.TriggerEvent.CompareTo(b.TriggerEvent);
        });
        ops.AddRange(compiledCardOps);

        // 5. Build lookup indices.
        var byChannel = new Dictionary<V8EffectChannel, List<V8RuleOp>>();
        var byResource = new Dictionary<string, List<V8RuleOp>>(StringComparer.Ordinal);
        var byCard = new Dictionary<int, List<V8RuleOp>>();
        foreach (var op in ops)
        {
            foreach (var ch in op.WriteChannels)
            {
                if (!byChannel.TryGetValue(ch, out var list))
                    byChannel[ch] = list = new List<V8RuleOp>();
                list.Add(op);
            }
            foreach (var w in op.Writes)
            {
                string rk = $"{w.Kind}:{w.Key}:{w.Scope}";
                if (!byResource.TryGetValue(rk, out var list))
                    byResource[rk] = list = new List<V8RuleOp>();
                list.Add(op);
            }
            if (op.CardId >= 0)
            {
                if (!byCard.TryGetValue(op.CardId, out var list))
                    byCard[op.CardId] = list = new List<V8RuleOp>();
                list.Add(op);
            }
        }

        string rulesHash = ComputeCanonicalRulesHash(ops, rules);
        var mappedReachable = new HashSet<int>(reachable.Select(MapId));

        return new V8RuleIndex
        {
            RulesHash = rulesHash,
            PermuteSeed = permuteSeed,
            InitialLeaderLife = rules.LeaderInitialLife,
            MaxBoardSize = rules.MaxBoardSize,
            MaxHandSize = rules.MaxHandSize,
            MaxPpCap = rules.MaxPpCap,
            Operators = ops,
            ByWriteChannel = byChannel,
            ByWriteResource = byResource,
            ByCardId = byCard,
            ReachableCardIds = mappedReachable,
        };
    }

    private static void RegisterCoreEngineOperators(List<V8RuleOp> ops, MatchRules rules)
    {
        ops.Add(new V8RuleOp
        {
            OpId = "core:attack_leader",
            AstSignature = "CORE:AttackLeader",
            IsCoreAction = true,
            ActionKind = PlayerActionKind.Attack,
            TriggerEvent = CoreEvent.OnAttack,
            ActiveZone = ActiveZoneScope.Board,
            BaseCost = 0,
            StaticNumericMagnitude = 2,
            IsLoopable = true,
            VisibilityTiming = "public_on_attack",
            WriteChannels = new() { V8EffectChannel.EnemyLeaderDamage },
            Reads = new()
            {
                new("zone", "board_ready_follower", ZoneScope.Self, true),
                new("guard", "no_enemy_ward", ZoneScope.Opponent, true),
            },
            Writes = new() { new("leader_life", "enemy_life_delta", ZoneScope.Opponent, false) },
            Consumes = new() { new("action_quota", "follower_attack_quota", ZoneScope.Self, true) },
        });

        ops.Add(new V8RuleOp
        {
            OpId = "core:attack_follower",
            AstSignature = "CORE:AttackFollower",
            IsCoreAction = true,
            ActionKind = PlayerActionKind.Attack,
            TriggerEvent = CoreEvent.OnAttack,
            ActiveZone = ActiveZoneScope.Board,
            BaseCost = 0,
            StaticNumericMagnitude = 2,
            IsLoopable = true,
            VisibilityTiming = "public_on_attack",
            WriteChannels = new() { V8EffectChannel.BoardDamageOrDestroy },
            Reads = new() { new("zone", "board_ready_follower", ZoneScope.Self, true) },
            Writes = new() { new("board", "enemy_board_clear", ZoneScope.Opponent, false) },
            Consumes = new() { new("action_quota", "follower_attack_quota", ZoneScope.Self, true) },
        });

        ops.Add(new V8RuleOp
        {
            OpId = "core:evolve",
            AstSignature = "CORE:Evolve",
            IsCoreAction = true,
            ActionKind = PlayerActionKind.Evolve,
            TriggerEvent = CoreEvent.OnEvolve,
            ActiveZone = ActiveZoneScope.Board,
            BaseCost = 0,
            MaxTriggersPerTurn = 1,
            StaticNumericMagnitude = 2,
            VisibilityTiming = "public_on_evolve",
            WriteChannels = new() { V8EffectChannel.EvolveOrSuperEvolve, V8EffectChannel.StatBuff, V8EffectChannel.StormOrRushAttack },
            Reads = new() { new("counter", "ep", ZoneScope.Self, false), new("zone", "board_follower", ZoneScope.Self, false) },
            Writes = new() { new("counter", "evolve_count", ZoneScope.Self, false), new("state", "rush_ready", ZoneScope.Self, true) },
            Consumes = new() { new("counter", "ep", ZoneScope.Self, false), new("quota", "manual_evolve_turn", ZoneScope.Self, true) },
        });

        if (rules.SuperEvolutionEnabled)
        {
            ops.Add(new V8RuleOp
            {
                OpId = "core:super_evolve",
                AstSignature = "CORE:SuperEvolve",
                IsCoreAction = true,
                ActionKind = PlayerActionKind.SuperEvolve,
                TriggerEvent = CoreEvent.OnSuperEvolve,
                ActiveZone = ActiveZoneScope.Board,
                BaseCost = 0,
                MaxTriggersPerTurn = 1,
                StaticNumericMagnitude = 3,
                VisibilityTiming = "public_on_super_evolve",
                WriteChannels = new()
                {
                    V8EffectChannel.EvolveOrSuperEvolve,
                    V8EffectChannel.StatBuff,
                    V8EffectChannel.StormOrRushAttack,
                    V8EffectChannel.EnemyLeaderDamage,
                },
                Reads = new() { new("counter", "sep", ZoneScope.Self, false), new("zone", "board_follower", ZoneScope.Self, false) },
                Writes = new()
                {
                    new("counter", "evolve_count", ZoneScope.Self, false),
                    new("leader_life", "enemy_life_delta", ZoneScope.Opponent, false),
                },
                Consumes = new() { new("counter", "sep", ZoneScope.Self, false), new("quota", "manual_evolve_turn", ZoneScope.Self, true) },
            });
        }

        ops.Add(new V8RuleOp
        {
            OpId = "core:use_extra_pp",
            AstSignature = "CORE:UseExtraPp",
            IsCoreAction = true,
            ActionKind = PlayerActionKind.UseExtraPp,
            TriggerEvent = CoreEvent.TurnStart,
            ActiveZone = ActiveZoneScope.Hand,
            BaseCost = 0,
            MaxTriggersPerTurn = 1,
            StaticNumericMagnitude = 1,
            VisibilityTiming = "public_on_action",
            WriteChannels = new() { V8EffectChannel.PpRampOrRecover },
            Reads = new() { new("flag", "second_player_extra_pp", ZoneScope.Self, false) },
            Writes = new() { new("counter", "pp", ZoneScope.Self, true) },
            Consumes = new() { new("flag", "extra_pp_slot", ZoneScope.Self, false) },
        });

        ops.Add(new V8RuleOp
        {
            OpId = "core:end_turn_advance",
            AstSignature = "CORE:EndTurnAdvance",
            IsCoreAction = true,
            ActionKind = PlayerActionKind.EndTurn,
            TriggerEvent = CoreEvent.TurnEnd,
            ActiveZone = ActiveZoneScope.Hand,
            BaseCost = 0,
            StaticNumericMagnitude = 1,
            VisibilityTiming = "public_on_turn_end",
            WriteChannels = new() { V8EffectChannel.PpRampOrRecover, V8EffectChannel.DrawCards },
            Reads = new(),
            Writes = new()
            {
                new("counter", "max_pp", ZoneScope.Self, false),
                new("counter", "pp", ZoneScope.Self, true),
                new("zone", "hand_card", ZoneScope.Self, false),
            },
            Consumes = new() { new("turn", "turn_boundary_reset", ZoneScope.Self, true) },
        });
    }

    private static void CompileCardDef(
        CardDef def,
        int mappedCardId,
        bool isIndirect,
        Func<int, int> mapId,
        List<V8RuleOp> output)
    {
        var writeChannels = new HashSet<V8EffectChannel>();
        var reads = new List<V8ResourceTag>();
        var writes = new List<V8ResourceTag>();
        var consumes = new List<V8ResourceTag>();
        var spawns = new HashSet<int>();
        var replacedDecks = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        bool hasStorm = def.InnateKeywords.Any(k => string.Equals(k.Name, "storm", StringComparison.OrdinalIgnoreCase));
        bool hasRush = def.InnateKeywords.Any(k => string.Equals(k.Name, "rush", StringComparison.OrdinalIgnoreCase));
        bool hasWard = def.InnateKeywords.Any(k => string.Equals(k.Name, "ward", StringComparison.OrdinalIgnoreCase));
        bool hasDrain = def.InnateKeywords.Any(k => string.Equals(k.Name, "drain", StringComparison.OrdinalIgnoreCase));

        int staticMag = 0;
        bool hasScaling = false;
        string scalingCounter = "";

        if (def.Kind == CardKind.Follower)
        {
            writeChannels.Add(V8EffectChannel.BoardPresenceAttack);
            writes.Add(new("zone", "board_follower", ZoneScope.Self, false));
            consumes.Add(new("slot", "board_slot", ZoneScope.Self, false));
            if (hasStorm)
            {
                writeChannels.Add(V8EffectChannel.StormOrRushAttack);
                writeChannels.Add(V8EffectChannel.EnemyLeaderDamage);
                writes.Add(new("zone", "board_ready_follower", ZoneScope.Self, true));
                staticMag = Math.Max(staticMag, def.BaseAttack);
            }
            else if (hasRush)
            {
                writeChannels.Add(V8EffectChannel.StormOrRushAttack);
                writeChannels.Add(V8EffectChannel.BoardDamageOrDestroy);
                staticMag = Math.Max(staticMag, def.BaseAttack);
            }
            if (hasWard)
            {
                writeChannels.Add(V8EffectChannel.DamageShieldOrWard);
                writes.Add(new("guard", "own_ward", ZoneScope.Self, false));
            }
            if (hasDrain)
            {
                writeChannels.Add(V8EffectChannel.OwnLeaderHeal);
            }
        }
        else if (def.Kind == CardKind.Amulet)
        {
            consumes.Add(new("slot", "board_slot", ZoneScope.Self, false));
            writes.Add(new("zone", "board_amulet", ZoneScope.Self, false));
        }

        // Playing any card consumes PP and increments combo/played_this_turn.
        if (def.BaseCost > 0)
            consumes.Add(new("counter", "pp", ZoneScope.Self, true));
        consumes.Add(new("zone", "hand_card", ZoneScope.Self, false));
        writes.Add(new("counter", "combo", ZoneScope.Self, true));
        writes.Add(new("event", "on_play", ZoneScope.Self, true));

        // Walk all abilities' AST nodes.
        var astSigBuilder = new StringBuilder();
        astSigBuilder.Append(def.Kind).Append("|c=").Append(def.BaseCost)
            .Append("|a=").Append(def.BaseAttack).Append("|l=").Append(def.BaseLife)
            .Append("|kw=").Append(string.Join(",", def.InnateKeywords.Select(k => k.Name).OrderBy(x => x, StringComparer.Ordinal)))
            .Append("|fuse=").Append(def.HasFuse ? 1 : 0);

        if (def.HasFuse)
        {
            writeChannels.Add(V8EffectChannel.FuseTransform);
            reads.Add(new("zone", "hand_fuse_material", ZoneScope.Self, false));
        }

        foreach (var ab in def.Abilities)
        {
            astSigBuilder.Append("|AB(").Append(ab.Trigger?.Event.ToString() ?? "None")
                .Append(',').Append(ab.Trigger?.ActiveZone.ToString() ?? "Board")
                .Append(',').Append(ab.Trigger?.MaxTriggersPerTurn ?? 0).Append(')');

            // Inspect Costs
            foreach (var cost in ab.Costs)
            {
                switch (cost.Kind)
                {
                    case CostKind.UsePp:
                        consumes.Add(new("counter", "pp", ZoneScope.Self, true));
                        break;
                    case CostKind.Necromance:
                        consumes.Add(new("counter", "shadow", ZoneScope.Self, false));
                        break;
                    case CostKind.DestroyAlly:
                        consumes.Add(new("zone", "earth_sigil", ZoneScope.Self, false));
                        break;
                    case CostKind.TurnPlayCount:
                        reads.Add(new("counter", "combo", ZoneScope.Self, true));
                        break;
                    case CostKind.MatchPlayCount:
                        reads.Add(new("counter", "rally", ZoneScope.Self, false));
                        break;
                }
            }

            // Inspect Condition BoolExpr
            InspectBoolExpr(ab.Condition, reads, ref hasScaling, ref scalingCounter, astSigBuilder);

            // Inspect EffectNode Body
            foreach (var node in ab.Body)
                InspectEffectNode(node, writeChannels, reads, writes, consumes, spawns, replacedDecks,
                    mapId, ref staticMag, ref hasScaling, ref scalingCounter, astSigBuilder);
        }

        // Also inspect CrestDef / FaithDef if embedded.
        if (def.CrestDef != null)
        {
            foreach (var ab in def.CrestDef.Abilities)
                foreach (var node in ab.Body)
                    InspectEffectNode(node, writeChannels, reads, writes, consumes, spawns, replacedDecks,
                        mapId, ref staticMag, ref hasScaling, ref scalingCounter, astSigBuilder);
        }

        string sig = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(astSigBuilder.ToString())))[..12].ToLowerInvariant();
        bool isLoopable = writeChannels.Contains(V8EffectChannel.ReturnToHand)
            || writeChannels.Contains(V8EffectChannel.CostReduction)
            || def.BaseCost == 0
            || hasScaling;

        output.Add(new V8RuleOp
        {
            OpId = $"card:{mappedCardId}:play",
            AstSignature = $"CARD:{sig}",
            IsCoreAction = false,
            CardId = mappedCardId,
            CardKind = def.Kind,
            ActionKind = PlayerActionKind.PlayCard,
            TriggerEvent = CoreEvent.OnPlay,
            ActiveZone = ActiveZoneScope.Hand,
            BaseCost = def.BaseCost,
            BaseAttack = def.BaseAttack,
            BaseLife = def.BaseLife,
            IsIndirectReachable = isIndirect,
            IsLoopable = isLoopable,
            HasScalingExpr = hasScaling,
            StaticNumericMagnitude = staticMag,
            ScalingCounterKey = scalingCounter,
            VisibilityTiming = "public_on_play",
            WriteChannels = writeChannels.OrderBy(x => x).ToList(),
            Reads = reads.Distinct().ToList(),
            Writes = writes.Distinct().ToList(),
            Consumes = consumes.Distinct().ToList(),
            SpawnsOrTransformsCardIds = spawns.OrderBy(x => x).ToList(),
            ReplacedDeckNames = replacedDecks.OrderBy(x => x, StringComparer.Ordinal).ToList(),
        });

        // If the card has Engage or Fuse abilities, also emit dedicated operators for those actions.
        if (def.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnEngage))
        {
            output.Add(new V8RuleOp
            {
                OpId = $"card:{mappedCardId}:engage",
                AstSignature = $"ENGAGE:{sig}",
                IsCoreAction = false,
                CardId = mappedCardId,
                CardKind = def.Kind,
                ActionKind = PlayerActionKind.EngageAmulet,
                TriggerEvent = CoreEvent.OnEngage,
                ActiveZone = ActiveZoneScope.Board,
                BaseCost = 0,
                MaxTriggersPerTurn = 1,
                IsIndirectReachable = isIndirect,
                HasScalingExpr = hasScaling,
                StaticNumericMagnitude = staticMag,
                ScalingCounterKey = scalingCounter,
                VisibilityTiming = "public_on_engage",
                WriteChannels = writeChannels.OrderBy(x => x).ToList(),
                Reads = reads.Distinct().ToList(),
                Writes = writes.Distinct().ToList(),
                Consumes = new() { new("quota", "engage_per_turn", ZoneScope.Self, true) },
                SpawnsOrTransformsCardIds = spawns.OrderBy(x => x).ToList(),
            });
        }

        if (def.HasFuse || def.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnFuse))
        {
            output.Add(new V8RuleOp
            {
                OpId = $"card:{mappedCardId}:fuse",
                AstSignature = $"FUSE:{sig}",
                IsCoreAction = false,
                CardId = mappedCardId,
                CardKind = def.Kind,
                ActionKind = PlayerActionKind.FuseCards,
                TriggerEvent = CoreEvent.OnFuse,
                ActiveZone = ActiveZoneScope.Hand,
                BaseCost = 0,
                MaxTriggersPerTurn = 1,
                IsIndirectReachable = isIndirect,
                HasScalingExpr = hasScaling,
                StaticNumericMagnitude = staticMag,
                ScalingCounterKey = scalingCounter,
                VisibilityTiming = "public_on_fuse",
                WriteChannels = writeChannels.OrderBy(x => x).ToList(),
                Reads = reads.Distinct().ToList(),
                Writes = writes.Distinct().ToList(),
                Consumes = new() { new("zone", "hand_fuse_material", ZoneScope.Self, false) },
                SpawnsOrTransformsCardIds = spawns.OrderBy(x => x).ToList(),
            });
        }
    }

    private static void InspectEffectNode(
        EffectNode node,
        HashSet<V8EffectChannel> channels,
        List<V8ResourceTag> reads,
        List<V8ResourceTag> writes,
        List<V8ResourceTag> consumes,
        HashSet<int> spawns,
        HashSet<string> replacedDecks,
        Func<int, int> mapId,
        ref int staticMag,
        ref bool hasScaling,
        ref string scalingCounter,
        StringBuilder sig)
    {
        if (node == null) return;
        sig.Append('[').Append(node.GetType().Name);
        if (node.If != null)
            InspectBoolExpr(node.If, reads, ref hasScaling, ref scalingCounter, sig);

        switch (node)
        {
            case DealDamageNode dmg:
                InspectNumExpr(dmg.Amount, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                bool hitsEnemyLeader = dmg.Target == null
                    || (dmg.Target.Owner != ZoneScope.Self
                        && (dmg.Target.Zone == ZoneRef.Leader || dmg.Target.IncludeLeader));
                if (hitsEnemyLeader)
                {
                    channels.Add(V8EffectChannel.EnemyLeaderDamage);
                    writes.Add(new("leader_life", "enemy_life_delta", ZoneScope.Opponent, false));
                }
                else
                {
                    channels.Add(V8EffectChannel.BoardDamageOrDestroy);
                    writes.Add(new("board", "enemy_board_clear", ZoneScope.Opponent, false));
                }
                break;

            case RestoreLifeNode heal:
                InspectNumExpr(heal.Amount, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                if (heal.Target == null || heal.Target.Owner != ZoneScope.Opponent)
                {
                    channels.Add(V8EffectChannel.OwnLeaderHeal);
                    writes.Add(new("leader_life", "own_life_delta", ZoneScope.Self, false));
                }
                break;

            case ModifyStatsNode mod:
                InspectNumExpr(mod.Attack, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                InspectNumExpr(mod.Life, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                channels.Add(V8EffectChannel.StatBuff);
                writes.Add(new("stat", "attack_buff", ZoneScope.Self, mod.Duration == DurationKind.ThisTurn));
                break;

            case ModifyCostNode costMod:
                InspectNumExpr(costMod.Value, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                channels.Add(V8EffectChannel.CostReduction);
                writes.Add(new("cost", "hand_cost_discount", ZoneScope.Self, costMod.Duration == DurationKind.ThisTurn));
                break;

            case ModifyKeywordNode kw:
                sig.Append(':').Append(kw.Op).Append(':').Append(kw.Keyword.Name);
                if (kw.Op == KeywordOp.Grant)
                {
                    string kname = kw.Keyword.Name ?? "";
                    if (kname.Equals("storm", StringComparison.OrdinalIgnoreCase)
                        || kname.Equals("rush", StringComparison.OrdinalIgnoreCase))
                        channels.Add(V8EffectChannel.StormOrRushAttack);
                    if (kname.Equals("ward", StringComparison.OrdinalIgnoreCase)
                        || kname.Equals("barrier", StringComparison.OrdinalIgnoreCase))
                        channels.Add(V8EffectChannel.DamageShieldOrWard);
                }
                break;

            case SpawnCardNode spawn:
                InspectNumExpr(spawn.Count, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                channels.Add(V8EffectChannel.SpawnTokenOrCopy);
                if (spawn.CardId > 0) spawns.Add(mapId(spawn.CardId));
                if (spawn.ToZone == ZoneRef.Hand && spawn.ToOwner == ZoneScope.Self)
                    writes.Add(new("zone", "hand_token", ZoneScope.Self, false));
                else if (spawn.ToZone == ZoneRef.Board && spawn.ToOwner == ZoneScope.Self)
                    writes.Add(new("zone", "board_follower", ZoneScope.Self, false));
                break;

            case MoveZoneNode mv:
                sig.Append(':').Append(mv.ToZone).Append(':').Append(mv.IsDestroy ? 1 : 0);
                if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Deck)
                {
                    if (mv.Target.Owner == ZoneScope.Opponent)
                    {
                        channels.Add(V8EffectChannel.ForceOpponentDraw);
                        writes.Add(new("deck", "enemy_deck_reduce", ZoneScope.Opponent, false));
                    }
                    else
                    {
                        channels.Add(V8EffectChannel.DrawCards);
                        writes.Add(new("zone", "hand_card", ZoneScope.Self, false));
                    }
                }
                else if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Board && mv.Target.Owner == ZoneScope.Self)
                {
                    channels.Add(V8EffectChannel.ReturnToHand);
                    writes.Add(new("zone", "hand_bounce_reuse", ZoneScope.Self, false));
                }
                else if (mv.IsDestroy || mv.ToZone == ZoneRef.Banished)
                {
                    channels.Add(V8EffectChannel.BoardDamageOrDestroy);
                    writes.Add(new("board", "enemy_board_clear", ZoneScope.Opponent, false));
                }
                break;

            case TransformNode tr:
                channels.Add(V8EffectChannel.FuseTransform);
                if (tr.IntoCardId > 0) spawns.Add(mapId(tr.IntoCardId));
                break;

            case MergeBoardNode mb:
                channels.Add(V8EffectChannel.FuseTransform);
                if (mb.ResultCardId > 0) spawns.Add(mapId(mb.ResultCardId));
                break;

            case EvolveNode:
                channels.Add(V8EffectChannel.EvolveOrSuperEvolve);
                writes.Add(new("counter", "evolve_count", ZoneScope.Self, false));
                break;

            case ModifyCounterNode ctr:
                InspectNumExpr(ctr.Delta, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                string cname = ctr.Counter.Name ?? "unknown";
                sig.Append(':').Append(ctr.Op).Append(':').Append(cname);
                if (ctr.Op is CounterOp.SpendNecromancy or CounterOp.SpendPlayPoints
                    or CounterOp.SpendEvolutionPoints or CounterOp.SpendEarthRite)
                {
                    channels.Add(V8EffectChannel.CounterSpend);
                    consumes.Add(new("counter", cname, ctr.Owner, cname is "pp" or "combo"));
                }
                else
                {
                    channels.Add(V8EffectChannel.CounterGain);
                    if (cname is "pp" or "max_pp")
                        channels.Add(V8EffectChannel.PpRampOrRecover);
                    writes.Add(new("counter", cname, ctr.Owner, cname is "pp" or "combo"));
                }
                break;

            case MarkVictoryCardNode:
                channels.Add(V8EffectChannel.VictoryCardMark);
                writes.Add(new("terminal", "victory_card_marked", ZoneScope.Self, false));
                break;

            case WinMatchNode:
                channels.Add(V8EffectChannel.DirectWinMatch);
                writes.Add(new("terminal", "effect_win_match", ZoneScope.Self, false));
                break;

            case GrantExtraTurnNode:
                channels.Add(V8EffectChannel.ExtraTurn);
                writes.Add(new("turn", "extra_turn", ZoneScope.Self, false));
                break;

            case ReplaceDeckNode rep:
                channels.Add(V8EffectChannel.DeckReplace);
                if (!string.IsNullOrWhiteSpace(rep.DeckName))
                    replacedDecks.Add(rep.DeckName);
                writes.Add(new("deck", "deck_replaced", rep.Owner, false));
                break;

            case DamageModifierNode dm:
                if (dm.IsReduction || dm.Kind == DamageAuraKind.TakenCap)
                    channels.Add(V8EffectChannel.DamageShieldOrWard);
                break;

            case ConditionalNode cond:
                InspectBoolExpr(cond.Condition, reads, ref hasScaling, ref scalingCounter, sig);
                foreach (var t in cond.Then)
                    InspectEffectNode(t, channels, reads, writes, consumes, spawns, replacedDecks, mapId, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                foreach (var e in cond.Else)
                    InspectEffectNode(e, channels, reads, writes, consumes, spawns, replacedDecks, mapId, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                break;

            case LoopNode loop:
                InspectNumExpr(loop.Count, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                foreach (var b in loop.Body)
                    InspectEffectNode(b, channels, reads, writes, consumes, spawns, replacedDecks, mapId, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                break;

            case BranchModeNode br:
                foreach (var opt in br.Options)
                    foreach (var step in opt)
                        InspectEffectNode(step, channels, reads, writes, consumes, spawns, replacedDecks, mapId, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                break;

            case GrantAbilityNode ga when ga.Granted != null:
                foreach (var step in ga.Granted.Body)
                    InspectEffectNode(step, channels, reads, writes, consumes, spawns, replacedDecks, mapId, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                break;

            case MacroNode macro:
                string mname = macro.Macro.Name ?? "";
                sig.Append(':').Append(mname);
                if (mname.Contains("spellboost", StringComparison.OrdinalIgnoreCase))
                {
                    channels.Add(V8EffectChannel.CounterGain);
                    channels.Add(V8EffectChannel.CostReduction);
                    writes.Add(new("counter", "spellboost", ZoneScope.Self, false));
                }
                else if (mname.Contains("reanimate", StringComparison.OrdinalIgnoreCase))
                {
                    channels.Add(V8EffectChannel.SpawnTokenOrCopy);
                    reads.Add(new("history", "destroyed_this_match", ZoneScope.Self, false));
                }
                break;
        }
        sig.Append(']');
    }

    private static void InspectNumExpr(
        NumExpr expr,
        List<V8ResourceTag> reads,
        ref int staticMag,
        ref bool hasScaling,
        ref string scalingCounter,
        StringBuilder sig)
    {
        if (expr == null) return;
        sig.Append('(').Append(expr.Op);
        switch (expr.Op)
        {
            case NumOp.Const:
                staticMag = Math.Max(staticMag, Math.Abs(expr.Value));
                sig.Append(':').Append(expr.Value);
                break;
            case NumOp.Counter:
                hasScaling = true;
                string cname = expr.Counter.Name ?? "counter";
                if (string.IsNullOrEmpty(scalingCounter)) scalingCounter = cname;
                reads.Add(new("counter", cname, ZoneScope.Self, cname is "pp" or "combo"));
                sig.Append(':').Append(cname);
                break;
            case NumOp.Count:
            case NumOp.Sum:
            case NumOp.DistinctCount:
            case NumOp.MaxGroupSize:
            case NumOp.ExtremeOf:
                hasScaling = true;
                if (expr.Of != null)
                    reads.Add(new("zone", $"{expr.Of.Zone}:{expr.Of.History}", expr.Of.Owner, false));
                break;
            case NumOp.Arith:
            case NumOp.Extreme:
            case NumOp.Clamp:
                foreach (var a in expr.Args)
                    InspectNumExpr(a, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                break;
            case NumOp.Cond:
                InspectBoolExpr(expr.Cond, reads, ref hasScaling, ref scalingCounter, sig);
                InspectNumExpr(expr.Then, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                InspectNumExpr(expr.Else, reads, ref staticMag, ref hasScaling, ref scalingCounter, sig);
                break;
        }
        sig.Append(')');
    }

    private static void InspectBoolExpr(
        BoolExpr expr,
        List<V8ResourceTag> reads,
        ref bool hasScaling,
        ref string scalingCounter,
        StringBuilder sig)
    {
        if (expr == null || expr is ConstBoolExpr) return;
        int dummyMag = 0;
        switch (expr)
        {
            case AndExpr and:
                foreach (var item in and.Items)
                    InspectBoolExpr(item, reads, ref hasScaling, ref scalingCounter, sig);
                break;
            case OrExpr or:
                foreach (var item in or.Items)
                    InspectBoolExpr(item, reads, ref hasScaling, ref scalingCounter, sig);
                break;
            case NotExpr not:
                InspectBoolExpr(not.Inner, reads, ref hasScaling, ref scalingCounter, sig);
                break;
            case CompareExpr cmp:
                InspectNumExpr(cmp.Left, reads, ref dummyMag, ref hasScaling, ref scalingCounter, sig);
                InspectNumExpr(cmp.Right, reads, ref dummyMag, ref hasScaling, ref scalingCounter, sig);
                break;
            case ExistsExpr ex when ex.Target != null:
                reads.Add(new("zone", $"{ex.Target.Zone}:{ex.Target.History}", ex.Target.Owner, false));
                break;
        }
    }

    private static IEnumerable<int> ExtractReferencedCardIds(
        CardDef def,
        IReadOnlyDictionary<int, CardDef> allCards,
        Dictionary<string, int[]> nameToIds,
        DeckDefTable deckDefs)
    {
        var ids = new HashSet<int>();
        if (def.PlayVariants != null)
            foreach (var pv in def.PlayVariants)
                if (pv.CardId > 0) ids.Add(pv.CardId);
        if (def.AccelerateDefs != null)
            foreach (var acc in def.AccelerateDefs)
                if (acc?.CardId > 0) ids.Add(acc.CardId);
        if (def.CrystallizeDef?.CardId > 0)
            ids.Add(def.CrystallizeDef.CardId);

        foreach (var ab in def.Abilities)
            WalkNodesForRefs(ab.Body, ids, allCards, nameToIds, deckDefs);
        if (def.CrestDef != null)
            foreach (var ab in def.CrestDef.Abilities)
                WalkNodesForRefs(ab.Body, ids, allCards, nameToIds, deckDefs);
        return ids;
    }

    private static void WalkNodesForRefs(
        IReadOnlyList<EffectNode> nodes,
        HashSet<int> ids,
        IReadOnlyDictionary<int, CardDef> allCards,
        Dictionary<string, int[]> nameToIds,
        DeckDefTable deckDefs)
    {
        if (nodes == null) return;
        foreach (var node in nodes)
        {
            switch (node)
            {
                case SpawnCardNode sp:
                    if (sp.CardId > 0 && allCards.ContainsKey(sp.CardId)) ids.Add(sp.CardId);
                    else if (!string.IsNullOrWhiteSpace(sp.CardName) && nameToIds.TryGetValue(sp.CardName, out var found))
                        foreach (int f in found) ids.Add(f);
                    break;
                case TransformNode tr:
                    if (tr.IntoCardId > 0 && allCards.ContainsKey(tr.IntoCardId)) ids.Add(tr.IntoCardId);
                    break;
                case MergeBoardNode mb:
                    if (mb.ResultCardId > 0 && allCards.ContainsKey(mb.ResultCardId)) ids.Add(mb.ResultCardId);
                    break;
                case ReplaceDeckNode rep when !string.IsNullOrWhiteSpace(rep.DeckName):
                    if (deckDefs.TryGet(rep.DeckName) is { } deckCards)
                        foreach (var dc in deckCards)
                            if (allCards.ContainsKey(dc.CardId)) ids.Add(dc.CardId);
                    break;
                case ConditionalNode cond:
                    WalkNodesForRefs(cond.Then, ids, allCards, nameToIds, deckDefs);
                    WalkNodesForRefs(cond.Else, ids, allCards, nameToIds, deckDefs);
                    break;
                case LoopNode loop:
                    WalkNodesForRefs(loop.Body, ids, allCards, nameToIds, deckDefs);
                    break;
                case BranchModeNode br:
                    foreach (var opt in br.Options)
                        WalkNodesForRefs(opt, ids, allCards, nameToIds, deckDefs);
                    break;
                case GrantAbilityNode ga when ga.Granted != null:
                    WalkNodesForRefs(ga.Granted.Body, ids, allCards, nameToIds, deckDefs);
                    break;
            }
        }
    }

    private static Dictionary<int, int> BuildPermutationMap(IEnumerable<int> keys, int permuteSeed)
    {
        if (permuteSeed == 0) return null;
        var sorted = keys.OrderBy(x => x).ToArray();
        var shuffled = (int[])sorted.Clone();
        var rng = new Random(permuteSeed);
        for (int i = shuffled.Length - 1; i > 0; i--)
        {
            int j = rng.Next(i + 1);
            (shuffled[i], shuffled[j]) = (shuffled[j], shuffled[i]);
        }
        var map = new Dictionary<int, int>(sorted.Length);
        for (int i = 0; i < sorted.Length; i++)
            map[sorted[i]] = shuffled[i];
        return map;
    }

    private static string ComputeCanonicalRulesHash(List<V8RuleOp> ops, MatchRules rules)
    {
        var sb = new StringBuilder(1024);
        // Runtime semantics changed even though the card AST did not. Old
        // route libraries, paired comparisons and checkpoints must not mix.
        sb.Append("engine:named-replacement-shuffle-v1|");
        sb.Append("L=").Append(rules.LeaderInitialLife).Append(";B=").Append(rules.MaxBoardSize)
          .Append(";H=").Append(rules.MaxHandSize).Append(";P=").Append(rules.MaxPpCap).Append('|');
        foreach (var op in ops.OrderBy(x => x.AstSignature, StringComparer.Ordinal).ThenBy(x => x.ActionKind))
        {
            sb.Append(op.AstSignature).Append(':').Append(op.ActionKind).Append(':')
              .Append(op.BaseCost).Append(':').Append(string.Join(",", op.WriteChannels)).Append(';');
        }
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sb.ToString())))[..16].ToLowerInvariant();
    }
}
