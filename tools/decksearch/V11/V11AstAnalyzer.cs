using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V11;

/// <summary>
/// Pure-AST, zero-card-ID static analyzer over V9RuleGraph.
/// Derives generic structural action signals:
///   - Predicted OnPlay board slots required (for board-overflow awareness)
///   - Predicted OnPlay hand size delta (for hand-burn awareness)
///   - Whether an action introduces hidden-information / RNG chance (draw, shuffle, discover, random target)
///   - Whether a spell's OnPlay is pure board-summon vs direct utility (damage/heal/draw/destroy/buff)
/// Strictly card-agnostic: works identically on all current and future card sets.
/// </summary>
internal sealed class V11AstAnalyzer
{
    internal readonly record struct CardPlayProfile(
        int PredictedBoardSlots,
        int PredictedHandAdd,
        bool HasRandomOnPlay,
        bool HasNonSummonUtility,
        bool IsSpell);

    private readonly Dictionary<int, CardPlayProfile> _profiles = new();

    public V11AstAnalyzer(V9RuleGraph graph)
    {
        ArgumentNullException.ThrowIfNull(graph);
        foreach (var (cid, def) in graph.CompiledCards)
        {
            if (def == null) continue;
            _profiles[cid] = AnalyzeCard(def);
        }
    }

    public CardPlayProfile GetProfile(CardDef def)
    {
        if (def == null) return default;
        if (_profiles.TryGetValue(def.CardId, out var p)) return p;
        p = AnalyzeCard(def);
        _profiles[def.CardId] = p;
        return p;
    }

    /// <summary>
    /// Computes generic action overflow / chance signals strictly from public state + AST.
    /// </summary>
    public (int BoardOverflow, int HandBurn, bool IsChanceAction) InspectAction(
        BattleState state, int actor, PlayerAction act)
    {
        if (state == null || act == null) return (0, 0, false);
        var me = state.Players[actor];
        int maxBoard = state.Rules.MaxBoardSize;
        int maxHand = state.Rules.MaxHandSize;

        if (act.Kind == PlayerActionKind.PlayCard && act.Subject?.Def != null)
        {
            var prof = GetProfile(act.Subject.Def);
            int freeBoard = Math.Max(0, maxBoard - me.Board.Count);
            int overflow = Math.Max(0, prof.PredictedBoardSlots - freeBoard);
            // Playing the card removes 1 card from hand before OnPlay draw/spawn resolves
            int postHand = Math.Max(0, me.Hand.Count - 1) + prof.PredictedHandAdd;
            int burn = Math.Max(0, postHand - maxHand);
            return (overflow, burn, prof.HasRandomOnPlay);
        }

        if (act.Kind == PlayerActionKind.Evolve || act.Kind == PlayerActionKind.SuperEvolve)
        {
            if (act.Subject?.Def != null)
            {
                var ev = act.Kind == PlayerActionKind.SuperEvolve
                    ? CoreEvent.OnSuperEvolve : CoreEvent.OnEvolve;
                bool hasRand = HasRandomForTrigger(act.Subject.Def, ev);
                int slots = PredictBoardSummonsForTrigger(act.Subject.Def, ev);
                int overflow = Math.Max(0, slots - Math.Max(0, maxBoard - me.Board.Count));
                return (overflow, 0, hasRand);
            }
            return (0, 0, false);
        }

        if (act.Kind == PlayerActionKind.EngageAmulet && act.Subject?.Def != null)
        {
            bool hasRand = HasRandomForTrigger(act.Subject.Def, CoreEvent.OnEngage);
            return (0, 0, hasRand);
        }

        return (0, 0, false);
    }

    private static CardPlayProfile AnalyzeCard(CardDef def)
    {
        int boardSlots = def.Kind is CardKind.Follower or CardKind.Amulet ? 1 : 0;
        int handAdd = 0;
        bool hasRand = false;
        bool hasNonSummon = false;

        if (def.Abilities != null)
        {
            foreach (var ab in def.Abilities)
            {
                if (ab?.Body == null) continue;
                var ev = ab.Trigger?.Event;
                if (ev != CoreEvent.OnPlay) continue;

                foreach (var node in WalkEffects(ab.Body))
                {
                    if (node is SpawnCardNode sp)
                    {
                        int cnt = sp.Count is { Op: NumOp.Const, Value: > 0 } cv ? Math.Min(5, cv.Value) : 1;
                        if (sp.SourceKind == CardSourceKind.PoolQuery)
                        {
                            hasRand = true;
                            hasNonSummon = true;
                        }
                        if (!sp.IsCrest && sp.ToOwner == ZoneScope.Self && sp.ToZone == ZoneRef.Board)
                            boardSlots += cnt;
                        else if (!sp.IsCrest && sp.ToOwner == ZoneScope.Self && sp.ToZone == ZoneRef.Hand)
                        {
                            handAdd += cnt;
                            hasNonSummon = true;
                        }
                        else if (sp.IsCrest)
                        {
                            hasNonSummon = true;
                        }
                    }
                    else if (node is MoveZoneNode mz)
                    {
                        if (mz.ToZone == ZoneRef.Hand && mz.Target?.Owner == ZoneScope.Self && mz.Target.Zone == ZoneRef.Deck)
                        {
                            int cnt = mz.Target.Count is { Op: NumOp.Const, Value: > 0 } cv ? Math.Min(9, cv.Value) : 1;
                            handAdd += cnt;
                            hasRand = true;
                            hasNonSummon = true;
                        }
                        else if (mz.ToZone == ZoneRef.Deck)
                        {
                            hasRand = true;
                            hasNonSummon = true;
                        }
                        else if (mz.ToZone is ZoneRef.Cemetery or ZoneRef.Banished or ZoneRef.Hand)
                        {
                            hasNonSummon = true;
                        }
                    }
                    else if (node is DealDamageNode or RestoreLifeNode or ModifyStatsNode or TransformNode or ModifyCounterNode or ModifyKeywordNode or GrantAbilityNode)
                    {
                        hasNonSummon = true;
                    }
                    else if (node is SelectTargetNode stn && stn.Target?.Mode == SelectMode.Random)
                    {
                        hasRand = true;
                    }
                }
            }
        }

        return new CardPlayProfile(
            PredictedBoardSlots: Math.Min(5, boardSlots),
            PredictedHandAdd: Math.Min(9, handAdd),
            HasRandomOnPlay: hasRand,
            HasNonSummonUtility: hasNonSummon,
            IsSpell: def.Kind == CardKind.Spell);
    }

    private static bool HasRandomForTrigger(CardDef def, CoreEvent trigger)
    {
        if (def?.Abilities == null) return false;
        foreach (var ab in def.Abilities)
        {
            if (ab?.Body == null || ab.Trigger?.Event != trigger) continue;
            foreach (var node in WalkEffects(ab.Body))
            {
                if (node is SpawnCardNode sp && sp.SourceKind == CardSourceKind.PoolQuery) return true;
                if (node is MoveZoneNode mz && mz.Target?.Zone == ZoneRef.Deck) return true;
                if (node is SelectTargetNode stn && stn.Target?.Mode == SelectMode.Random) return true;
            }
        }
        return false;
    }

    private static int PredictBoardSummonsForTrigger(CardDef def, CoreEvent trigger)
    {
        if (def?.Abilities == null) return 0;
        int sum = 0;
        foreach (var ab in def.Abilities)
        {
            if (ab?.Body == null || ab.Trigger?.Event != trigger) continue;
            foreach (var node in WalkEffects(ab.Body))
            {
                if (node is SpawnCardNode sp && !sp.IsCrest && sp.ToOwner == ZoneScope.Self && sp.ToZone == ZoneRef.Board)
                    sum += sp.Count is { Op: NumOp.Const, Value: > 0 } cv ? Math.Min(5, cv.Value) : 1;
            }
        }
        return sum;
    }

    private static IEnumerable<EffectNode> WalkEffects(IReadOnlyList<EffectNode> body)
    {
        if (body == null) yield break;
        foreach (var n in body)
        {
            if (n == null) continue;
            yield return n;
            IEnumerable<EffectNode> children = n switch
            {
                ConditionalNode c => (c.Then ?? (IEnumerable<EffectNode>)Array.Empty<EffectNode>())
                    .Concat(c.Else ?? (IEnumerable<EffectNode>)Array.Empty<EffectNode>()),
                LoopNode l => l.Body ?? (IEnumerable<EffectNode>)Array.Empty<EffectNode>(),
                BranchModeNode b => b.Options?.SelectMany(o => o) ?? Array.Empty<EffectNode>(),
                _ => Array.Empty<EffectNode>(),
            };
            foreach (var sub in WalkEffects(children.ToArray()))
                yield return sub;
        }
    }
}
