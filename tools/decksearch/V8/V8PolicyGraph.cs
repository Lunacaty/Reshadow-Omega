using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Conditional Policy Graph (P)
//
// Unified representation for plans, partial-order constraints, resource
// dependencies, observation branches, and persistent execution cursors.
//
// Invariants:
//   1. Information-set safety: every node guard inspects ONLY facts observable
//      to the acting player at that decision point. Undrawn cards may only
//      appear inside future ObservationBranch predicates.
//   2. No special "hoard/keep" action: retention arises naturally from
//      ResourceDep edges (Producer -> Reader/Consumer) and reset boundaries.
//   3. Structural hash is invariant to CardId/Name permutations.
// ============================================================================

public enum V8WinMode
{
    EnemyLeaderZero = 0,
    CombatLethal,
    DirectAbilityLethal,
    ComboBurstLethal,
    DeckOutOpponent,
    VictoryCardDraw,
    EffectWinMatch,
    SurvivalDefense,
    ResourceSetup,
}

public enum V8NodeKind
{
    Root = 0,
    ActionStep,
    ObservationBranch,
    LoopUnroll,
    AbortFallback,
    TerminalGoal,
}

public enum V8OrderKind
{
    MustPrecede = 0,
    SameTurn,
    CrossTurnPreserve,
    Commutable,
}

public enum V8ResourceRole
{
    Create = 0,
    Read,
    Consume,
    Preserve,
    ResetBoundary,
}

public enum V8FallbackMode
{
    Replan = 0,
    FrozenPolicy,
}

public enum V8GuardOp
{
    Always = 0,
    CounterGe,
    CounterLe,
    ZoneCountGe,
    ZoneCountLe,
    EntityInZone,
    EntityCostLe,
    LeaderLifeLe,
    LeaderLifeGe,
    TurnGe,
    ObservedEventCountGe,
    NotBlockedByWard,
}

/// <summary>
/// Observable information-set guard attached to a node or observation branch.
/// Never references hidden opponent hand/deck contents.
/// </summary>
public sealed record V8InfoGuard
{
    public V8GuardOp Op { get; init; } = V8GuardOp.Always;
    public ZoneScope Scope { get; init; } = ZoneScope.Self;
    public ZoneRef Zone { get; init; } = ZoneRef.None;
    public string CounterName { get; init; } = "";
    public string EventName { get; init; } = "";
    public string SymbolicSlot { get; init; } = "";
    public int Threshold { get; init; }
}

/// <summary>
/// Resource dependency edge between two nodes (or a node and a reset boundary).
/// Tracks entity instance + EntrySerial version when bound online.
/// </summary>
public sealed record V8ResourceDep
{
    public string ResourceKey { get; init; } = "";
    public V8ResourceRole Role { get; init; }
    public int ProducerNodeId { get; init; } = -1;
    public int ConsumerNodeId { get; init; } = -1;
    public ZoneRef Zone { get; init; } = ZoneRef.Hand;
    public bool ResetsAtTurnEnd { get; init; }
    public bool EntityBoundDiscount { get; init; }
    public int BoundEntityId { get; init; } = -1;
    public int BoundEntrySerial { get; init; } = -1;
}

/// <summary>Partial-order constraint between two policy graph nodes.</summary>
public sealed record V8PartialOrderEdge
{
    public int FromNodeId { get; init; }
    public int ToNodeId { get; init; }
    public V8OrderKind Kind { get; init; } = V8OrderKind.MustPrecede;
}

/// <summary>
/// Post-observation branch: splits execution ONLY after a newly observed
/// public or actor-private event (draw, random roll, opponent response).
/// </summary>
public sealed record V8ObsBranch
{
    public int FromNodeId { get; init; }
    public int ToNodeId { get; init; }
    public string ObservationKind { get; init; } = "any";
    public V8InfoGuard Condition { get; init; } = new();
    public bool IsFallbackBranch { get; init; }
}

/// <summary>Concrete runtime binding for a symbolic slot in a policy node.</summary>
public sealed record V8EntityBinding
{
    public string Slot { get; init; } = "";
    public int EntityId { get; init; } = -1;
    public int EntrySerial { get; init; } = -1;
    public int CardId { get; init; } = -1;
    public ZoneRef Zone { get; init; } = ZoneRef.None;
    public int EffectiveCost { get; init; }
}

/// <summary>Single node in Conditional Policy Graph P.</summary>
public sealed record V8PolicyNode
{
    public int NodeId { get; init; }
    public V8NodeKind Kind { get; init; } = V8NodeKind.ActionStep;
    public string OperatorId { get; init; } = "";
    public string OperatorAstSignature { get; init; } = "";
    public PlayerActionKind? ActionKind { get; init; }
    public int TargetCardId { get; init; } = -1;
    public int LoopCount { get; init; } = 1;
    public int EstimatedPpCost { get; init; }
    public int EstimatedBoardDelta { get; init; }
    public int EstimatedProgress { get; init; }
    public int TurnOffset { get; init; }
    public List<V8InfoGuard> Guards { get; init; } = new();
    public List<V8EntityBinding> Bindings { get; init; } = new();
    public string SymbolicExpr { get; init; } = "";
}

/// <summary>Persistent execution cursor across turns and pending choices.</summary>
public sealed class V8PlanCursor
{
    public string PlanId { get; set; } = "";
    // Observation edges are consumed only at a subsequent settled decision.
    public int? StartActorTurn { get; set; }
    public int AwaitingObservationFrom { get; set; } = -1;
    public bool PathExhausted { get; set; }
    public int CurrentNodeId { get; set; }
    public int ActiveBranchNodeId { get; set; } = -1;
    public int CompletedSteps { get; set; }
    public int ReplanCount { get; set; }
    public bool Aborted { get; set; }
    public string AbortReason { get; set; } = "";
    public HashSet<int> ExecutedNodeIds { get; set; } = new();
    public Dictionary<int, int> NodeExecCounts { get; set; } = new();

    // Only a successful engine transition may commit a speculative cursor.
    internal void CopyFrom(V8PlanCursor next)
    {
        PlanId = next.PlanId;
        CurrentNodeId = next.CurrentNodeId;
        ActiveBranchNodeId = next.ActiveBranchNodeId;
        CompletedSteps = next.CompletedSteps;
        ReplanCount = next.ReplanCount;
        Aborted = next.Aborted;
        AbortReason = next.AbortReason;
        ExecutedNodeIds = next.ExecutedNodeIds;
        NodeExecCounts = next.NodeExecCounts;
        StartActorTurn = next.StartActorTurn;
        AwaitingObservationFrom = next.AwaitingObservationFrom;
        PathExhausted = next.PathExhausted;
    }

    public V8PlanCursor Clone() => new()
    {
        StartActorTurn = StartActorTurn,
        AwaitingObservationFrom = AwaitingObservationFrom,
        PathExhausted = PathExhausted,
        PlanId = PlanId,
        CurrentNodeId = CurrentNodeId,
        ActiveBranchNodeId = ActiveBranchNodeId,
        CompletedSteps = CompletedSteps,
        ReplanCount = ReplanCount,
        Aborted = Aborted,
        AbortReason = AbortReason,
        ExecutedNodeIds = new HashSet<int>(ExecutedNodeIds),
        NodeExecCounts = new Dictionary<int, int>(NodeExecCounts),
    };
}

/// <summary>
/// Executable Conditional Policy Graph P (Section 2 of V8 Architecture).
/// </summary>
public sealed class V8PolicyGraph
{
    public string PlanId { get; set; } = "";
    public string RulesHash { get; set; } = "";
    public V8WinMode WinMode { get; set; } = V8WinMode.EnemyLeaderZero;
    public int DependencyDepth { get; set; }
    public int RequiredTurns { get; set; } = 1;
    public int RequiredPpTotal { get; set; }
    public string SymbolicInequality { get; set; } = "";
    public V8FallbackMode FallbackMode { get; set; } = V8FallbackMode.FrozenPolicy;
    public List<V8PolicyNode> Nodes { get; set; } = new();
    public List<V8PartialOrderEdge> OrderEdges { get; set; } = new();
    public List<V8ResourceDep> ResourceDeps { get; set; } = new();
    public List<V8ObsBranch> ObsBranches { get; set; } = new();
    public List<string> CounterexampleConstraints { get; set; } = new();

    [JsonIgnore]
    public bool HasCrossTurnPreservation =>
        OrderEdges.Any(e => e.Kind == V8OrderKind.CrossTurnPreserve)
        || ResourceDeps.Any(r => r.Role == V8ResourceRole.Preserve);

    /// <summary>
    /// Computes a canonical structural hash that depends strictly on AST operator
    /// signatures, dependency topology, and guards — completely invariant to
    /// CardId or CardName permutations (Gate 1 requirement).
    /// </summary>
    public string ComputeStructuralHash()
    {
        var sb = new StringBuilder(512);
        sb.Append("mode=").Append(WinMode).Append(";depth=").Append(DependencyDepth)
          .Append(";turns=").Append(RequiredTurns).Append(";pp=").Append(RequiredPpTotal)
          .Append(";sym=").Append(SymbolicInequality).Append('|');

        foreach (var n in Nodes.OrderBy(x => x.NodeId))
        {
            sb.Append("N:").Append(n.NodeId).Append(':').Append(n.Kind).Append(':')
              .Append(n.ActionKind?.ToString() ?? "-").Append(':')
              .Append(n.OperatorAstSignature).Append(':').Append(n.LoopCount).Append(':')
              .Append(n.EstimatedPpCost).Append(':').Append(n.EstimatedBoardDelta).Append(':')
              .Append(n.TurnOffset).Append(';');
            foreach (var g in n.Guards)
            {
                sb.Append("G(").Append(g.Op).Append(',').Append(g.Scope).Append(',')
                  .Append(g.Zone).Append(',').Append(g.CounterName).Append(',')
                  .Append(g.EventName).Append(',').Append(g.Threshold).Append(')');
            }
        }
        sb.Append('|');
        foreach (var e in OrderEdges.OrderBy(x => x.FromNodeId).ThenBy(x => x.ToNodeId).ThenBy(x => x.Kind))
            sb.Append("O:").Append(e.FromNodeId).Append('>').Append(e.ToNodeId).Append(':').Append(e.Kind).Append(';');
        sb.Append('|');
        foreach (var r in ResourceDeps.OrderBy(x => x.ProducerNodeId).ThenBy(x => x.ConsumerNodeId).ThenBy(x => x.Role))
            sb.Append("R:").Append(r.ResourceKey).Append(':').Append(r.Role).Append(':')
              .Append(r.ProducerNodeId).Append('>').Append(r.ConsumerNodeId).Append(':')
              .Append(r.Zone).Append(':').Append(r.ResetsAtTurnEnd).Append(';');
        sb.Append('|');
        foreach (var b in ObsBranches.OrderBy(x => x.FromNodeId).ThenBy(x => x.ToNodeId))
            sb.Append("B:").Append(b.FromNodeId).Append('>').Append(b.ToNodeId).Append(':')
              .Append(b.ObservationKind).Append(':').Append(b.IsFallbackBranch).Append(':')
              .Append(b.Condition?.Op).Append(',').Append(b.Condition?.CounterName).Append(',')
              .Append(b.Condition?.Threshold ?? 0).Append(';');

        byte[] hash = SHA256.HashData(Encoding.UTF8.GetBytes(sb.ToString()));
        return Convert.ToHexString(hash)[..16].ToLowerInvariant();
    }

    public V8PolicyGraph CloneWithNewBindings(string newPlanId)
    {
        return new V8PolicyGraph
        {
            PlanId = newPlanId,
            RulesHash = RulesHash,
            WinMode = WinMode,
            DependencyDepth = DependencyDepth,
            RequiredTurns = RequiredTurns,
            RequiredPpTotal = RequiredPpTotal,
            SymbolicInequality = SymbolicInequality,
            FallbackMode = FallbackMode,
            Nodes = Nodes.Select(n => n with
            {
                Guards = new List<V8InfoGuard>(n.Guards),
                Bindings = new List<V8EntityBinding>(n.Bindings),
            }).ToList(),
            OrderEdges = new List<V8PartialOrderEdge>(OrderEdges),
            ResourceDeps = new List<V8ResourceDep>(ResourceDeps),
            ObsBranches = new List<V8ObsBranch>(ObsBranches),
            CounterexampleConstraints = new List<string>(CounterexampleConstraints),
        };
    }
}
