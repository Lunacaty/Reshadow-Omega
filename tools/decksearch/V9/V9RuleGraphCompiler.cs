using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — Universal Algebraic Rule Graph Compiler (Section 3.1)
//
// Zero card-name, zero CardId, zero deck-archetype hardcoding.
// Compiles KernelV3 EffectNode, NumExpr (all 16 NumOp), BoolExpr (all 21),
// CardDef, Winner() paths, and TurnRunner rules into a strongly-typed
// V9RuleGraph with static zero-rollout fusion outcome prediction and
// bijective CardId permutation invariance.
// ============================================================================

public enum V9ResetBoundary
{
    Permanent = 0,
    TurnStart,
    TurnEnd,
    TransformOrBounce,
}

public enum V9TerminalMode
{
    EnemyLeaderZero = 0,
    DirectEffectWin,
    VictoryCardDeckOut,
    OpponentDeckOut,
    SurvivalTurnEnd,
}

public enum V9DependencyEdgeKind
{
    Read = 0,
    Write,
    Consume,
}

public sealed record V9StateVar(
    string Domain,
    string Key,
    ZoneScope Scope,
    V9ResetBoundary ResetBoundary,
    bool IsEntityScoped = false);

public sealed record V9DependencyEdge(
    string OperatorId,
    V9DependencyEdgeKind Kind,
    V9StateVar Variable,
    string FieldPath,
    NumExpr ValueExpr = null,
    BoolExpr GuardExpr = null);

public sealed record V9UncertaintyMarkers(
    bool IsHiddenDraw,
    bool IsDeckReplaceShuffle,
    bool IsRandomTarget,
    bool RequiresChoice);

public sealed record V9FuseBranchPrediction(
    BoolExpr Condition,
    int TargetCardId,
    string TargetCardName,
    int MinFuseCost,
    int MinFuseCount,
    int MinFuseKinds);

public sealed record V9RuleOperator
{
    public string OperatorId { get; init; } = "";
    public string CanonicalAstSignature { get; init; } = "";
    public bool IsCoreEngineRule { get; init; }
    public int CardId { get; init; } = -1;
    public int PlayVariantCardId { get; init; } = -1;
    public bool IsAlternateForm { get; init; }
    // Identity keys for joining engine definitions to a rule, never feature data.
    internal AbilityDef GrantTemplate { get; init; }
    internal CardDef AlternateTemplate { get; init; }
    public CardKind CardKind { get; init; } = CardKind.Follower;
    public PlayerActionKind ActionKind { get; init; } = PlayerActionKind.PlayCard;
    public CoreEvent TriggerEvent { get; init; } = CoreEvent.OnPlay;
    public ActiveZoneScope ActiveZone { get; init; } = ActiveZoneScope.Hand;
    public int BaseCost { get; init; }
    public int BaseAttack { get; init; }
    public int BaseLife { get; init; }
    public IReadOnlyList<int> EnhanceTiers { get; init; } = Array.Empty<int>();
    public IReadOnlyList<string> InnateKeywords { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> InnateTraits { get; init; } = Array.Empty<string>();
    public int MaxTriggersPerTurn { get; init; }
    public bool IsIndirectReachable { get; init; }
    public bool HasFuse { get; init; }
    public TargetSpec FuseMaterialFilter { get; init; }
    public IReadOnlyList<V9FuseBranchPrediction> FuseBranches { get; init; } = Array.Empty<V9FuseBranchPrediction>();
    public IReadOnlyList<AbilityDef> ExpandedAbilities { get; init; } = Array.Empty<AbilityDef>();
    public IReadOnlyList<V9DependencyEdge> Edges { get; init; } = Array.Empty<V9DependencyEdge>();
    public V9UncertaintyMarkers Uncertainty { get; init; } = new(false, false, false, false);
    public IReadOnlyList<int> SpawnedOrTransformedCardIds { get; init; } = Array.Empty<int>();
    public IReadOnlyList<string> ReplacedDeckNames { get; init; } = Array.Empty<string>();
    public IReadOnlyList<V9TerminalMode> TerminalModes { get; init; } = Array.Empty<V9TerminalMode>();
}

public sealed class V9RuleGraph
{
    public string RulesDigest { get; init; } = "";
    public int PermuteSeed { get; init; }
    public MatchRules Rules { get; init; } = MatchRules.CreateStandard();
    public GameSchema Schema { get; init; } = GameSchema.CreateDefault();
    public IReadOnlyList<V9RuleOperator> Operators { get; init; } = Array.Empty<V9RuleOperator>();
    public IReadOnlyDictionary<int, CardDef> CompiledCards { get; init; } = new Dictionary<int, CardDef>();
    public IReadOnlyDictionary<int, List<V9RuleOperator>> OperatorsByCardId { get; init; } = new Dictionary<int, List<V9RuleOperator>>();
    public IReadOnlyDictionary<string, List<V9RuleOperator>> WritersByVarKey { get; init; } = new Dictionary<string, List<V9RuleOperator>>(StringComparer.Ordinal);
    public IReadOnlyDictionary<V9TerminalMode, List<V9RuleOperator>> TerminalProviders { get; init; } = new Dictionary<V9TerminalMode, List<V9RuleOperator>>();
    public IReadOnlySet<int> ReachableCardIds { get; init; } = new HashSet<int>();
    public int ExpandedMacroCount { get; init; }

    public static string VarLookupKey(V9StateVar v) => $"{v.Domain}:{v.Key}:{v.Scope}";

    public IReadOnlyList<V9RuleOperator> GetWriters(V9StateVar v)
        => WritersByVarKey.TryGetValue(VarLookupKey(v), out var list) ? list : Array.Empty<V9RuleOperator>();

    public IReadOnlyList<V9RuleOperator> GetTerminalProviders(V9TerminalMode mode)
        => TerminalProviders.TryGetValue(mode, out var list) ? list : Array.Empty<V9RuleOperator>();

    // A static preview may be incomplete when the guard reads a world fact.
    // Unknown is not "true"/0: withhold product features and leave resolution to the engine.
    private sealed class NeedsLiveFuseState : Exception { }
    public int PredictFuseProductCardId(CardDef baseDef,int existingFuseCount,int existingFuseCost,
        IReadOnlyCollection<int> existingFusedCardIds,IReadOnlyList<CardDef> addedMaterials, int? liveMaterialCost = null)
    {
        try { return PredictStaticProduct(baseDef,existingFuseCount,existingFuseCost,existingFusedCardIds,addedMaterials,liveMaterialCost); }
        catch (NeedsLiveFuseState) { return -1; }
    }

    private int PredictStaticProduct(
        CardDef baseDef,
        int existingFuseCount,
        int existingFuseCost,
        IReadOnlyCollection<int> existingFusedCardIds,
        IReadOnlyList<CardDef> addedMaterials, int? liveMaterialCost)
    {
        if (baseDef == null) return -1;
        if (addedMaterials == null || addedMaterials.Count == 0) return baseDef.CardId;

        int totalCount = existingFuseCount + addedMaterials.Count;
        // Runtime uses the material's stored Cost, not printed cost or the PP required to play it.
        // Only the synthetic static-card fixture has no live entities.
        int totalCost = existingFuseCost + (liveMaterialCost ?? 0);
        var distinctKinds = existingFusedCardIds != null ? new HashSet<int>(existingFusedCardIds) : new HashSet<int>();
        for (int i = 0; i < addedMaterials.Count; i++)
        {
            var m = addedMaterials[i];
            if (m == null) continue;
            if (!liveMaterialCost.HasValue) totalCost += m.BaseCost;
            if (m.CardId > 0) distinctKinds.Add(m.CardId);
        }
        int totalKinds = distinctKinds.Count;

        if (OperatorsByCardId.TryGetValue(baseDef.CardId, out var ops))
        {
            var fuseOp = ops.FirstOrDefault(o => o.ActionKind == PlayerActionKind.FuseCards);
            if (fuseOp != null && fuseOp.FuseBranches.Count > 0)
            {
                foreach (var branch in fuseOp.FuseBranches)
                {
                    if (EvaluateStaticFuseCondition(branch.Condition, totalCount, totalCost, totalKinds, distinctKinds))
                        return branch.TargetCardId > 0 ? branch.TargetCardId : baseDef.CardId;
                }
            }
        }

        foreach (var ab in baseDef.Abilities ?? Array.Empty<AbilityDef>())
        {
            if (ab?.Trigger?.Event != CoreEvent.OnFuse || !MayChangeProduct(ab.Body)) continue;
            if (!EvaluateStaticFuseCondition(ab.Condition, totalCount, totalCost, totalKinds, distinctKinds)) continue;
            int predicted = EvaluateBodyTransformStatic(ab.Body, totalCount, totalCost, totalKinds, distinctKinds);
            if (predicted > 0) return predicted;
        }

        return baseDef.CardId;
    }

    // Slice the preview by the value being queried. An unknown condition on an
    // unrelated side effect (draw, damage or summon) cannot change the fused card.
    private static bool MayChangeProduct(IReadOnlyList<EffectNode> body)
    {
        if (body==null) return false;
        foreach (var node in body)
        {
            if (node is TransformNode) return true;
            if (node is ConditionalNode c && (MayChangeProduct(c.Then) || MayChangeProduct(c.Else))) return true;
            if (node is LoopNode or BranchModeNode or InvokeAbilityNode or MacroNode)
                throw new NeedsLiveFuseState();
        }
        return false;
    }

    private static int EvaluateBodyTransformStatic(
        IReadOnlyList<EffectNode> body,
        int fuseCount,
        int fuseCost,
        int fuseKinds,
        HashSet<int> fusedIds)
    {
        if (body == null) return -1;
        foreach (var node in body)
        {
            if (node == null) continue;
            if (node is not (TransformNode or ConditionalNode)) continue;
            if (node is ConditionalNode branch && !MayChangeProduct(branch.Then) && !MayChangeProduct(branch.Else)) continue;
            if (node.If != null && !EvaluateStaticFuseCondition(node.If, fuseCount, fuseCost, fuseKinds, fusedIds))
                continue;
            switch (node)
            {
                case TransformNode tr when tr.IntoCardId > 0:
                    return tr.IntoCardId;
                case ConditionalNode cond:
                    bool ok = EvaluateStaticFuseCondition(cond.Condition, fuseCount, fuseCost, fuseKinds, fusedIds);
                    int sub = EvaluateBodyTransformStatic(ok ? cond.Then : cond.Else, fuseCount, fuseCost, fuseKinds, fusedIds);
                    if (sub > 0) return sub;
                    break;
            }
        }
        return -1;
    }

    internal static bool EvaluateStaticFuseCondition(
        BoolExpr expr,
        int fuseCount,
        int fuseCost,
        int fuseKinds,
        IReadOnlySet<int> fusedIds)
    {
        if (expr == null) return true;
        switch (expr)
        {
            case ConstBoolExpr cb:
                return cb.Value;
            case AndExpr and:
                foreach (var it in and.Items)
                    if (!EvaluateStaticFuseCondition(it, fuseCount, fuseCost, fuseKinds, fusedIds)) return false;
                return true;
            case OrExpr or:
                foreach (var it in or.Items)
                    if (EvaluateStaticFuseCondition(it, fuseCount, fuseCost, fuseKinds, fusedIds)) return true;
                return false;
            case NotExpr not:
                return !EvaluateStaticFuseCondition(not.Inner, fuseCount, fuseCost, fuseKinds, fusedIds);
            case CompareExpr cmp:
            {
                int l = EvalStaticFuseNum(cmp.Left, fuseCount, fuseCost, fuseKinds);
                int r = EvalStaticFuseNum(cmp.Right, fuseCount, fuseCost, fuseKinds);
                return cmp.Op switch
                {
                    CompareOp.Eq => l == r,
                    CompareOp.Ne => l != r,
                    CompareOp.Lt => l < r,
                    CompareOp.Le => l <= r,
                    CompareOp.Gt => l > r,
                    CompareOp.Ge => l >= r,
                    _ => throw new NeedsLiveFuseState(),
                };
            }
            case HasCardNameExpr hcn when hcn.CardId > 0:
                return (fusedIds??throw new NeedsLiveFuseState()).Contains(hcn.CardId);
            default:
                throw new NeedsLiveFuseState();
        }
    }

    private static int EvalStaticFuseNum(NumExpr expr, int fuseCount, int fuseCost, int fuseKinds)
    {
        if (expr == null) return 0;
        switch (expr.Op)
        {
            case NumOp.Const:
                return expr.Value;
            case NumOp.Counter:
                return (expr.Counter.Name ?? "") switch
                {
                    "fuse_count" => fuseCount,
                    "fuse_cost" => fuseCost,
                    "fuse_kinds" => fuseKinds,
                    _ => throw new NeedsLiveFuseState(),
                };
            case NumOp.Arith:
                if (expr.Args == null || expr.Args.Count == 0) return 0;
                int acc = EvalStaticFuseNum(expr.Args[0], fuseCount, fuseCost, fuseKinds);
                for (int i = 1; i < expr.Args.Count; i++)
                {
                    int v = EvalStaticFuseNum(expr.Args[i], fuseCount, fuseCost, fuseKinds);
                    acc = expr.Arith switch
                    {
                        ArithOp.Add => acc + v,
                        ArithOp.Sub => acc - v,
                        ArithOp.Mul => acc * v,
                        ArithOp.Div => v == 0 ? 0 : acc / v,
                        ArithOp.Mod => v == 0 ? 0 : acc % v,
                        _ => throw new NeedsLiveFuseState(),
                    };
                }
                return acc;
            case NumOp.Clamp when expr.Args is { Count: >= 3 }:
                return Math.Clamp(
                    EvalStaticFuseNum(expr.Args[0], fuseCount, fuseCost, fuseKinds),
                    EvalStaticFuseNum(expr.Args[1], fuseCount, fuseCost, fuseKinds),
                    EvalStaticFuseNum(expr.Args[2], fuseCount, fuseCost, fuseKinds));
            case NumOp.Extreme when expr.Args is { Count: > 0 }:
            {
                int best = EvalStaticFuseNum(expr.Args[0], fuseCount, fuseCost, fuseKinds);
                for (int i = 1; i < expr.Args.Count; i++)
                {
                    int v = EvalStaticFuseNum(expr.Args[i], fuseCount, fuseCost, fuseKinds);
                    best = expr.TakeMax ? Math.Max(best, v) : Math.Min(best, v);
                }
                return best;
            }
            case NumOp.Cond:
                return EvaluateStaticFuseCondition(expr.Cond, fuseCount, fuseCost, fuseKinds, null)
                    ? EvalStaticFuseNum(expr.Then, fuseCount, fuseCost, fuseKinds)
                    : EvalStaticFuseNum(expr.Else, fuseCount, fuseCost, fuseKinds);
            default:
                throw new NeedsLiveFuseState();
        }
    }
}

public static class V9RuleGraphCompiler
{
    public static V9RuleGraph Compile(
        CardPoolRuntime runtime,
        IEnumerable<int> rootCardIds = null,
        int permuteSeed = 0)
    {
        ArgumentNullException.ThrowIfNull(runtime);
        var rules = runtime.Rules ?? MatchRules.CreateStandard();
        var schema = runtime.Schema ?? GameSchema.CreateDefault();
        var allCards = runtime.AllCards;
        var deckDefs = runtime.DeckDefs ?? DeckDefTable.CreateDefault();

        var reachable = new HashSet<int>();
        var indirect = new HashSet<int>();
        var queue = new Queue<int>();

        if (rootCardIds != null)
        {
            foreach (int id in rootCardIds)
                if (allCards.ContainsKey(id) && reachable.Add(id))
                    queue.Enqueue(id);
        }
        else
        {
            foreach (int id in allCards.Keys.OrderBy(x => x))
                if (reachable.Add(id))
                    queue.Enqueue(id);
        }

        var nameToIds = allCards.Values
            .GroupBy(c => c.Name ?? "", StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.Select(x => x.CardId).OrderBy(x => x).ToArray(), StringComparer.OrdinalIgnoreCase);

        while (queue.Count > 0)
        {
            int cid = queue.Dequeue();
            if (!allCards.TryGetValue(cid, out var def)) continue;
            foreach (int refId in CollectReferencedCardIds(def, allCards, nameToIds, deckDefs))
            {
                if (allCards.ContainsKey(refId) && reachable.Add(refId))
                {
                    indirect.Add(refId);
                    queue.Enqueue(refId);
                }
            }
        }

        var permMap = BuildBijectivePermutation(allCards.Keys, permuteSeed);
        int MapId(int id) => id > 0 && permMap != null && permMap.TryGetValue(id, out int mapped) ? mapped : id;

        var operators = new List<V9RuleOperator>();
        RegisterCoreEngineOperators(operators, rules);

        int macroExpansions = 0;
        var compiledCards = new Dictionary<int, CardDef>(reachable.Count);
        var cardOps = new List<V9RuleOperator>();

        foreach (int rawId in reachable.OrderBy(x => x))
        {
            if (!allCards.TryGetValue(rawId, out var rawDef)) continue;
            int mappedId = MapId(rawId);
            void Grant(AbilityDef raw,AbilityDef expanded)
            {
                // A grant is an observation-only program, not a free play or
                // a second writer/terminal available to the symbolic solver.
                var trigger=raw.Trigger?.Event??CoreEvent.OnAbilityActivated;
                var fragment=BuildSingleCardOperator(new CardDef{CardId=-1,Kind=CardKind.Amulet},
                    $"grant:{mappedId}:{cardOps.Count}",trigger==CoreEvent.OnEngage ?
                        PlayerActionKind.EngageAmulet : PlayerActionKind.PlayCard,
                    trigger,raw.Trigger?.ActiveZone??ActiveZoneScope.Board,true,false,-1,
                    new[]{expanded},fragment:true);
                cardOps.Add(fragment with {GrantTemplate=raw});
            }
            var expandedDef = ExpandAndRemapCardDef(rawDef, MapId, permuteSeed != 0, schema, ref macroExpansions,Grant);
            compiledCards[mappedId] = expandedDef;
            CompileCardOperators(expandedDef, indirect.Contains(rawId),cardOps,rawDef);
        }

        cardOps.Sort((a, b) =>
        {
            int cmp = StringComparer.Ordinal.Compare(a.CanonicalAstSignature, b.CanonicalAstSignature);
            if (cmp != 0) return cmp;
            cmp = a.ActionKind.CompareTo(b.ActionKind);
            if (cmp != 0) return cmp;
            cmp = a.BaseCost.CompareTo(b.BaseCost);
            if (cmp != 0) return cmp;
            return a.PlayVariantCardId.CompareTo(b.PlayVariantCardId);
        });
        operators.AddRange(cardOps);

        var byCard = new Dictionary<int, List<V9RuleOperator>>();
        var writersByVar = new Dictionary<string, List<V9RuleOperator>>(StringComparer.Ordinal);
        var byTerminal = new Dictionary<V9TerminalMode, List<V9RuleOperator>>();

        foreach (var op in operators)
        {
            if(op.GrantTemplate!=null) continue;
            if (op.CardId > 0)
            {
                if (!byCard.TryGetValue(op.CardId, out var cl))
                    byCard[op.CardId] = cl = new List<V9RuleOperator>();
                cl.Add(op);
            }
            foreach (var edge in op.Edges)
            {
                if (edge.Kind != V9DependencyEdgeKind.Write) continue;
                string vk = V9RuleGraph.VarLookupKey(edge.Variable);
                if (!writersByVar.TryGetValue(vk, out var wl))
                    writersByVar[vk] = wl = new List<V9RuleOperator>();
                if (!wl.Contains(op)) wl.Add(op);
            }
            foreach (var tm in op.TerminalModes)
            {
                if (!byTerminal.TryGetValue(tm, out var tl))
                    byTerminal[tm] = tl = new List<V9RuleOperator>();
                if (!tl.Contains(op)) tl.Add(op);
            }
        }

        string digest = ComputeCanonicalDigest(operators, rules);
        return new V9RuleGraph
        {
            RulesDigest = digest,
            PermuteSeed = permuteSeed,
            Rules = rules,
            Schema = schema,
            Operators = operators,
            CompiledCards = compiledCards,
            OperatorsByCardId = byCard,
            WritersByVarKey = writersByVar,
            TerminalProviders = byTerminal,
            ReachableCardIds = new HashSet<int>(reachable.Select(MapId)),
            ExpandedMacroCount = macroExpansions,
        };
    }

    private static void RegisterCoreEngineOperators(List<V9RuleOperator> ops, MatchRules rules)
    {
        var ownBoardReady = new V9StateVar("zone", "board_ready_follower", ZoneScope.Self, V9ResetBoundary.TurnEnd, true);
        var enemyWard = new V9StateVar("guard", "ward_blocker", ZoneScope.Opponent, V9ResetBoundary.Permanent);
        var enemyLife = new V9StateVar("leader", "life", ZoneScope.Opponent, V9ResetBoundary.Permanent);
        var ownLife = new V9StateVar("leader", "life", ZoneScope.Self, V9ResetBoundary.Permanent);
        var attackQuota = new V9StateVar("quota", "attacks_this_turn", ZoneScope.Self, V9ResetBoundary.TurnStart, true);
        var enemyBoard = new V9StateVar("zone", "board_follower", ZoneScope.Opponent, V9ResetBoundary.Permanent);
        var ownBoard = new V9StateVar("zone", "board_follower", ZoneScope.Self, V9ResetBoundary.Permanent);
        var ppVar = new V9StateVar("counter", "pp", ZoneScope.Self, V9ResetBoundary.TurnStart);
        var maxPpVar = new V9StateVar("counter", "max_pp", ZoneScope.Self, V9ResetBoundary.Permanent);
        var epVar = new V9StateVar("counter", "ep", ZoneScope.Self, V9ResetBoundary.Permanent);
        var sepVar = new V9StateVar("counter", "sep", ZoneScope.Self, V9ResetBoundary.Permanent);
        var evoQuota = new V9StateVar("quota", "manual_evolved_this_turn", ZoneScope.Self, V9ResetBoundary.TurnStart);
        var extraPpSlot = new V9StateVar("flag", "extra_pp_available", ZoneScope.Self, V9ResetBoundary.Permanent);
        var comboVar = new V9StateVar("counter", "combo", ZoneScope.Self, V9ResetBoundary.TurnStart);
        var handVar = new V9StateVar("zone", "hand", ZoneScope.Self, V9ResetBoundary.Permanent);

        ops.Add(new V9RuleOperator
        {
            OperatorId = "core:attack_leader",
            CanonicalAstSignature = "CORE:AttackLeader",
            IsCoreEngineRule = true,
            ActionKind = PlayerActionKind.Attack,
            TriggerEvent = CoreEvent.OnAttack,
            ActiveZone = ActiveZoneScope.Board,
            Edges = new[]
            {
                new V9DependencyEdge("core:attack_leader", V9DependencyEdgeKind.Read, ownBoardReady, "attacker.ready"),
                new V9DependencyEdge("core:attack_leader", V9DependencyEdgeKind.Read, enemyWard, "opponent.ward_count==0"),
                new V9DependencyEdge("core:attack_leader", V9DependencyEdgeKind.Consume, attackQuota, "attacker.attacks_this_turn"),
                new V9DependencyEdge("core:attack_leader", V9DependencyEdgeKind.Write, enemyLife, "opponent.leader.life"),
            },
            TerminalModes = new[] { V9TerminalMode.EnemyLeaderZero },
        });

        ops.Add(new V9RuleOperator
        {
            OperatorId = "core:attack_follower",
            CanonicalAstSignature = "CORE:AttackFollower",
            IsCoreEngineRule = true,
            ActionKind = PlayerActionKind.Attack,
            TriggerEvent = CoreEvent.OnAttack,
            ActiveZone = ActiveZoneScope.Board,
            Edges = new[]
            {
                new V9DependencyEdge("core:attack_follower", V9DependencyEdgeKind.Read, ownBoardReady, "attacker.ready"),
                new V9DependencyEdge("core:attack_follower", V9DependencyEdgeKind.Read, enemyBoard, "defender.exists"),
                new V9DependencyEdge("core:attack_follower", V9DependencyEdgeKind.Consume, attackQuota, "attacker.attacks_this_turn"),
                new V9DependencyEdge("core:attack_follower", V9DependencyEdgeKind.Write, enemyBoard, "defender.life"),
                new V9DependencyEdge("core:attack_follower", V9DependencyEdgeKind.Write, enemyWard, "opponent.ward_count"),
            },
        });

        ops.Add(new V9RuleOperator
        {
            OperatorId = "core:evolve",
            CanonicalAstSignature = "CORE:Evolve",
            IsCoreEngineRule = true,
            ActionKind = PlayerActionKind.Evolve,
            TriggerEvent = CoreEvent.OnEvolve,
            ActiveZone = ActiveZoneScope.Board,
            MaxTriggersPerTurn = 1,
            Edges = new[]
            {
                new V9DependencyEdge("core:evolve", V9DependencyEdgeKind.Read, ownBoard, "follower.unevolved"),
                new V9DependencyEdge("core:evolve", V9DependencyEdgeKind.Consume, epVar, "self.ep"),
                new V9DependencyEdge("core:evolve", V9DependencyEdgeKind.Consume, evoQuota, "self.manual_evolved_this_turn"),
                new V9DependencyEdge("core:evolve", V9DependencyEdgeKind.Write, ownBoardReady, "follower.rush_ready"),
            },
        });

        if (rules.SuperEvolutionEnabled)
        {
            ops.Add(new V9RuleOperator
            {
                OperatorId = "core:super_evolve",
                CanonicalAstSignature = "CORE:SuperEvolve",
                IsCoreEngineRule = true,
                ActionKind = PlayerActionKind.SuperEvolve,
                TriggerEvent = CoreEvent.OnSuperEvolve,
                ActiveZone = ActiveZoneScope.Board,
                MaxTriggersPerTurn = 1,
                Edges = new[]
                {
                    new V9DependencyEdge("core:super_evolve", V9DependencyEdgeKind.Read, ownBoard, "follower.unevolved"),
                    new V9DependencyEdge("core:super_evolve", V9DependencyEdgeKind.Consume, sepVar, "self.sep"),
                    new V9DependencyEdge("core:super_evolve", V9DependencyEdgeKind.Consume, evoQuota, "self.manual_evolved_this_turn"),
                    new V9DependencyEdge("core:super_evolve", V9DependencyEdgeKind.Write, ownBoardReady, "follower.rush_ready"),
                    new V9DependencyEdge("core:super_evolve", V9DependencyEdgeKind.Write, enemyLife, "opponent.leader.life"),
                },
                TerminalModes = new[] { V9TerminalMode.EnemyLeaderZero },
            });
        }

        ops.Add(new V9RuleOperator
        {
            OperatorId = "core:use_extra_pp",
            CanonicalAstSignature = "CORE:UseExtraPp",
            IsCoreEngineRule = true,
            ActionKind = PlayerActionKind.UseExtraPp,
            TriggerEvent = CoreEvent.TurnStart,
            ActiveZone = ActiveZoneScope.Hand,
            MaxTriggersPerTurn = 1,
            Edges = new[]
            {
                new V9DependencyEdge("core:use_extra_pp", V9DependencyEdgeKind.Read, extraPpSlot, "self.extra_pp_slot"),
                new V9DependencyEdge("core:use_extra_pp", V9DependencyEdgeKind.Consume, extraPpSlot, "self.extra_pp_slot"),
                new V9DependencyEdge("core:use_extra_pp", V9DependencyEdgeKind.Write, ppVar, "self.bonus_pp"),
            },
        });

        ops.Add(new V9RuleOperator
        {
            OperatorId = "core:end_turn",
            CanonicalAstSignature = "CORE:EndTurn",
            IsCoreEngineRule = true,
            ActionKind = PlayerActionKind.EndTurn,
            TriggerEvent = CoreEvent.TurnEnd,
            ActiveZone = ActiveZoneScope.Hand,
            Uncertainty = new V9UncertaintyMarkers(IsHiddenDraw: true, IsDeckReplaceShuffle: false, IsRandomTarget: false, RequiresChoice: false),
            Edges = new[]
            {
                new V9DependencyEdge("core:end_turn", V9DependencyEdgeKind.Write, maxPpVar, "self.max_pp+1"),
                new V9DependencyEdge("core:end_turn", V9DependencyEdgeKind.Write, ppVar, "self.pp=max_pp"),
                new V9DependencyEdge("core:end_turn", V9DependencyEdgeKind.Write, comboVar, "self.combo=0"),
                new V9DependencyEdge("core:end_turn", V9DependencyEdgeKind.Write, ownBoardReady, "board.summoning_sickness_cleared"),
                new V9DependencyEdge("core:end_turn", V9DependencyEdgeKind.Write, handVar, "self.turn_start_draw"),
                new V9DependencyEdge("core:end_turn", V9DependencyEdgeKind.Read, ownLife, "self.survives_opponent_turn"),
            },
            TerminalModes = new[] { V9TerminalMode.SurvivalTurnEnd },
        });
    }

    private static CardDef ExpandAndRemapCardDef(
        CardDef raw,
        Func<int, int> mapId,
        bool scrubNames,
        GameSchema schema,
        ref int macroCount,Action<AbilityDef,AbilityDef> onGrant)
    {
        int mappedId = mapId(raw.CardId);
        int counter = macroCount;

        IReadOnlyList<EffectNode> ExpandList(IReadOnlyList<EffectNode> nodes)
        {
            if (nodes == null || nodes.Count == 0) return Array.Empty<EffectNode>();
            var list = new List<EffectNode>(nodes.Count);
            foreach (var node in nodes)
            {
                if (node == null) continue;
                switch (node)
                {
                    case MacroNode m:
                        counter++;
                        list.AddRange(ExpandMacroNode(m, schema));
                        break;
                    case ConditionalNode c:
                        list.Add(new ConditionalNode
                        {
                            If = RemapBoolExpr(c.If, mapId, scrubNames),
                            Condition = RemapBoolExpr(c.Condition, mapId, scrubNames),
                            Then = ExpandList(c.Then),
                            Else = ExpandList(c.Else),
                        });
                        break;
                    case LoopNode l:
                        list.Add(new LoopNode
                        {
                            If = RemapBoolExpr(l.If, mapId, scrubNames),
                            Kind = l.Kind,
                            Count = RemapNumExpr(l.Count, mapId, scrubNames),
                            Collection = RemapTargetSpec(l.Collection, mapId, scrubNames),
                            Until = RemapBoolExpr(l.Until, mapId, scrubNames),
                            Body = ExpandList(l.Body),
                            MaxIterations = l.MaxIterations,
                        });
                        break;
                    case BranchModeNode b:
                        list.Add(new BranchModeNode
                        {
                            If = RemapBoolExpr(b.If, mapId, scrubNames),
                            Kind = b.Kind,
                            PickCount = RemapNumExpr(b.PickCount, mapId, scrubNames),
                            Options = (b.Options ?? Array.Empty<IReadOnlyList<EffectNode>>()).Select(ExpandList).ToArray(),
                            GrantTarget = RemapTargetSpec(b.GrantTarget, mapId, scrubNames),
                        });
                        break;
                    case GrantAbilityNode g when g.Granted != null:
                        list.Add(new GrantAbilityNode
                        {
                            If = RemapBoolExpr(g.If, mapId, scrubNames),
                            Target = RemapTargetSpec(g.Target, mapId, scrubNames),
                            Duration = g.Duration,
                            UniqueKey = g.UniqueKey,
                            Granted = new AbilityDef
                            {
                                Trigger = RemapTrigger(g.Granted.Trigger, mapId, scrubNames),
                                Condition = RemapBoolExpr(g.Granted.Condition, mapId, scrubNames),
                                Costs = RemapCosts(g.Granted.Costs, mapId, scrubNames),
                                Body = ExpandList(g.Granted.Body),
                                HasFuse = g.Granted.HasFuse,
                            },
                        });
                        onGrant(g.Granted,((GrantAbilityNode)list[^1]).Granted);
                        break;
                    case GrantCounterAbilityNode gc when gc.Granted != null:
                        list.Add(new GrantCounterAbilityNode
                        {
                            If = RemapBoolExpr(gc.If, mapId, scrubNames),
                            Counter = gc.Counter,
                            Owner = gc.Owner,
                            Granted = new AbilityDef
                            {
                                Trigger = RemapTrigger(gc.Granted.Trigger, mapId, scrubNames),
                                Condition = RemapBoolExpr(gc.Granted.Condition, mapId, scrubNames),
                                Costs = RemapCosts(gc.Granted.Costs, mapId, scrubNames),
                                Body = ExpandList(gc.Granted.Body),
                                HasFuse = gc.Granted.HasFuse,
                            },
                        });
                        onGrant(gc.Granted,((GrantCounterAbilityNode)list[^1]).Granted);
                        break;
                    default:
                        list.Add(RemapLeafNode(node, mapId, scrubNames));
                        break;
                }
            }
            return list;
        }

        AbilityDef ExpandAbility(AbilityDef ab)
        {
            if (ab == null) return null;
            return new AbilityDef
            {
                Trigger = RemapTrigger(ab.Trigger, mapId, scrubNames),
                Condition = RemapBoolExpr(ab.Condition, mapId, scrubNames),
                Costs = RemapCosts(ab.Costs, mapId, scrubNames),
                Body = ExpandList(ab.Body),
                HasFuse = ab.HasFuse,
            };
        }

        var abilities = (raw.Abilities ?? Array.Empty<AbilityDef>()).Select(ExpandAbility).ToArray();
        var variants = (raw.PlayVariants ?? Array.Empty<PlayVariant>())
            .Select(v => new PlayVariant(mapId(v.CardId), scrubNames ? "" : v.CardName, RemapBoolExpr(v.Condition, mapId, scrubNames)))
            .ToArray();
        var accDefs = (raw.AccelerateDefs ?? Array.Empty<CardDef>())
            .Select(a => a == null ? null : ExpandAndRemapCardDef(a, mapId, scrubNames, schema, ref counter, onGrant))
            .ToArray();
        var crystDef = raw.CrystallizeDef == null ? null : ExpandAndRemapCardDef(raw.CrystallizeDef, mapId, scrubNames, schema, ref counter, onGrant);
        var crestDef = raw.CrestDef == null ? null : ExpandAndRemapCardDef(raw.CrestDef, mapId, scrubNames, schema, ref counter, onGrant);
        var faithDef = raw.FaithDef == null ? null : ExpandAndRemapCardDef(raw.FaithDef, mapId, scrubNames, schema, ref counter, onGrant);

        macroCount = counter;
        return new CardDef
        {
            CardId = mappedId,
            ArtCardId = raw.ArtCardId > 0 ? mapId(raw.ArtCardId) : 0,
            PackId = raw.PackId,
            IsToken = raw.IsToken,
            DeckModifiers = raw.DeckModifiers,
            Name = scrubNames ? $"card_{mappedId}" : raw.Name,
            NameChs = scrubNames ? "" : raw.NameChs,
            Kind = raw.Kind,
            Clan = raw.Clan,
            Traits = raw.Traits,
            Rarity = raw.Rarity,
            BaseCost = raw.BaseCost,
            BaseAttack = raw.BaseAttack,
            BaseLife = raw.BaseLife,
            EvolvedStats = raw.EvolvedStats,
            SuperEvolvedStats = raw.SuperEvolvedStats,
            InnateKeywords = raw.InnateKeywords,
            InnateCounters = raw.InnateCounters,
            Abilities = abilities,
            PlayVariants = variants,
            HasFuse = raw.HasFuse,
            FuseMaterialFilter = RemapTargetSpec(raw.FuseMaterialFilter, mapId, scrubNames),
            TreatedAsCardIds = (raw.TreatedAsCardIds ?? new List<int>()).Select(mapId).ToList(),
            AlternatePlayCondition = RemapBoolExpr(raw.AlternatePlayCondition, mapId, scrubNames),
            CrestDef = crestDef,
            FaithDef = faithDef,
            AccelerateDefs = accDefs,
            CrystallizeDef = crystDef,
        };
    }

    private static IReadOnlyList<EffectNode> ExpandMacroNode(MacroNode macro, GameSchema schema)
    {
        string mname = macro.Macro.Name ?? "";
        var arg0 = macro.Args is { Count: > 0 } ? macro.Args[0] : NumExpr.Const(1);

        if (mname.Contains("spellboost", StringComparison.OrdinalIgnoreCase))
        {
            return new EffectNode[]
            {
                new ModifyCounterNode
                {
                    If = macro.If,
                    Counter = schema.Counter("spellboost"),
                    Op = CounterOp.Add,
                    Delta = arg0,
                    Target = new TargetSpec
                    {
                        SourceKind = TargetSourceKind.Zone,
                        Owner = ZoneScope.Self,
                        Zone = ZoneRef.Hand,
                        Mode = SelectMode.All,
                    },
                },
            };
        }

        if (mname.Contains("reanimate", StringComparison.OrdinalIgnoreCase))
        {
            return new EffectNode[]
            {
                new SpawnCardNode
                {
                    If = macro.If,
                    SourceKind = CardSourceKind.CopyOfTarget,
                    ToOwner = ZoneScope.Self,
                    ToZone = ZoneRef.Board,
                    AddDepartedTrait = true,
                    CopyFrom = new TargetSpec
                    {
                        SourceKind = TargetSourceKind.Zone,
                        Owner = ZoneScope.Self,
                        Zone = ZoneRef.Board,
                        History = HistoryScope.DestroyedThisMatch,
                        Mode = SelectMode.Random,
                        Count = NumExpr.Const(1),
                        Where = new CompareExpr
                        {
                            Left = NumExpr.Prop(StatKey.BaseCost, TargetSpec.Item),
                            Op = CompareOp.Le,
                            Right = arg0,
                        },
                    },
                },
            };
        }

        if (mname.Contains("earth_rite", StringComparison.OrdinalIgnoreCase))
        {
            return new EffectNode[]
            {
                new ModifyCounterNode
                {
                    If = macro.If,
                    Counter = schema.Counter("earth_sigil"),
                    Op = CounterOp.SpendEarthRite,
                    Delta = arg0,
                    Owner = ZoneScope.Self,
                },
            };
        }

        if (mname.Contains("burial_rite", StringComparison.OrdinalIgnoreCase))
        {
            return new EffectNode[]
            {
                new BurialRiteNode
                {
                    If = macro.If,
                    Count = arg0,
                },
            };
        }

        return new EffectNode[] { macro };
    }

    private static void CompileCardOperators(CardDef def,bool isIndirect,List<V9RuleOperator> output,CardDef raw)
    {
        var baseOp = BuildSingleCardOperator(
            def,
            operatorId: $"card:{def.CardId}:play",
            actionKind: PlayerActionKind.PlayCard,
            triggerEvent: CoreEvent.OnPlay,
            activeZone: ActiveZoneScope.Hand,
            isIndirect: isIndirect,
            isAlternateForm: false,
            variantCardId: -1,
            abilitiesToScan: def.Abilities);
        output.Add(baseOp);

        int altIndex=0;
        foreach (var acc in def.AccelerateDefs ?? Array.Empty<CardDef>())
        {
            var actual=raw.AccelerateDefs[altIndex++];
            if (acc == null) continue;
            output.Add(BuildSingleCardOperator(
                acc,
                operatorId: $"card:{def.CardId}:accel:{acc.CardId}:{altIndex}",
                actionKind: PlayerActionKind.PlayCard,
                triggerEvent: CoreEvent.OnPlay,
                activeZone: ActiveZoneScope.Hand,
                isIndirect: isIndirect,
                isAlternateForm: true,
                variantCardId: acc.CardId,
                abilitiesToScan: acc.Abilities) with { CardId=def.CardId,AlternateTemplate=actual });
        }

        if (def.CrystallizeDef != null)
        {
            output.Add(BuildSingleCardOperator(
                def.CrystallizeDef,
                operatorId: $"card:{def.CardId}:cryst:{def.CrystallizeDef.CardId}",
                actionKind: PlayerActionKind.PlayCard,
                triggerEvent: CoreEvent.OnPlay,
                activeZone: ActiveZoneScope.Hand,
                isIndirect: isIndirect,
                isAlternateForm: true,
                variantCardId: def.CrystallizeDef.CardId,
                abilitiesToScan: def.CrystallizeDef.Abilities)
                    with {CardId=def.CardId,AlternateTemplate=raw.CrystallizeDef});
            var activate=(def.CrystallizeDef.Abilities??Array.Empty<AbilityDef>())
                .Where(a=>a?.Trigger?.Event==CoreEvent.OnEngage).ToArray();
            if(activate.Length!=0)
                output.Add(BuildSingleCardOperator(def.CrystallizeDef,$"card:{def.CardId}:cryst-engage",
                    PlayerActionKind.EngageAmulet,CoreEvent.OnEngage,ActiveZoneScope.Board,isIndirect,true,
                    def.CrystallizeDef.CardId,activate) with {CardId=def.CardId,AlternateTemplate=raw.CrystallizeDef});
        }

        var engageAbilities = (def.Abilities ?? Array.Empty<AbilityDef>())
            .Where(a => a?.Trigger?.Event == CoreEvent.OnEngage)
            .ToArray();
        if (engageAbilities.Length > 0)
        {
            output.Add(BuildSingleCardOperator(
                def,
                operatorId: $"card:{def.CardId}:engage",
                actionKind: PlayerActionKind.EngageAmulet,
                triggerEvent: CoreEvent.OnEngage,
                activeZone: ActiveZoneScope.Board,
                isIndirect: isIndirect,
                isAlternateForm: false,
                variantCardId: -1,
                abilitiesToScan: engageAbilities));
        }

        var fuseAbilities = (def.Abilities ?? Array.Empty<AbilityDef>())
            .Where(a => a?.Trigger?.Event == CoreEvent.OnFuse)
            .ToArray();
        if (def.HasFuse || fuseAbilities.Length > 0)
        {
            output.Add(BuildSingleCardOperator(
                def,
                operatorId: $"card:{def.CardId}:fuse",
                actionKind: PlayerActionKind.FuseCards,
                triggerEvent: CoreEvent.OnFuse,
                activeZone: ActiveZoneScope.Hand,
                isIndirect: isIndirect,
                isAlternateForm: false,
                variantCardId: -1,
                abilitiesToScan: fuseAbilities));
        }

        // P0-B5: Dedicated Crest and Faith operators with full ExpandedAbilities AST!
        // Keep CardId = def.CardId and variantCardId = -1 so V9TypedRuleShadow never sees
        // unregistered synthetic 4xxxxxxxx CrestDef IDs; V9RuleGraphExporter indexes both
        // def.CardId and crestDef.CardId / faithDef.CardId.
        if (def.CrestDef != null && (def.CrestDef.Abilities?.Count ?? 0) > 0)
        {
            var crestDef = def.CrestDef;
            var crestWrap = new CardDef
            {
                CardId = def.CardId,
                ArtCardId = def.CardId,
                Kind = CardKind.Crest,
                Clan = def.Clan,
                Traits = crestDef.Traits,
                BaseCost = crestDef.BaseCost,
                BaseAttack = crestDef.BaseAttack,
                BaseLife = crestDef.BaseLife,
                InnateKeywords = crestDef.InnateKeywords,
                InnateCounters = crestDef.InnateCounters,
                Abilities = crestDef.Abilities,
            };
            output.Add(BuildSingleCardOperator(
                crestWrap,
                operatorId: $"card:{def.CardId}:crest",
                actionKind: PlayerActionKind.PlayCard,
                triggerEvent: crestDef.Abilities[0]?.Trigger?.Event ?? CoreEvent.TurnEnd,
                activeZone: crestDef.Abilities[0]?.Trigger?.ActiveZone ?? ActiveZoneScope.Board,
                isIndirect: isIndirect,
                isAlternateForm: true,
                variantCardId: -1,
                abilitiesToScan: crestDef.Abilities));
        }

        if (def.FaithDef != null && (def.FaithDef.Abilities?.Count ?? 0) > 0)
        {
            var faithDef = def.FaithDef;
            var faithWrap = new CardDef
            {
                CardId = def.CardId,
                ArtCardId = def.CardId,
                Kind = CardKind.Faith,
                Clan = def.Clan,
                Traits = faithDef.Traits,
                BaseCost = faithDef.BaseCost,
                BaseAttack = faithDef.BaseAttack,
                BaseLife = faithDef.BaseLife,
                InnateKeywords = faithDef.InnateKeywords,
                InnateCounters = faithDef.InnateCounters,
                Abilities = faithDef.Abilities,
            };
            output.Add(BuildSingleCardOperator(
                faithWrap,
                operatorId: $"card:{def.CardId}:faith",
                actionKind: PlayerActionKind.PlayCard,
                triggerEvent: faithDef.Abilities[0]?.Trigger?.Event ?? CoreEvent.TurnEnd,
                activeZone: faithDef.Abilities[0]?.Trigger?.ActiveZone ?? ActiveZoneScope.Board,
                isIndirect: isIndirect,
                isAlternateForm: true,
                variantCardId: -1,
                abilitiesToScan: faithDef.Abilities));
        }
    }

    private static V9RuleOperator BuildSingleCardOperator(
        CardDef def,
        string operatorId,
        PlayerActionKind actionKind,
        CoreEvent triggerEvent,
        ActiveZoneScope activeZone,
        bool isIndirect,
        bool isAlternateForm,
        int variantCardId,
        IReadOnlyList<AbilityDef> abilitiesToScan, bool fragment=false)
    {
        var edges = new List<V9DependencyEdge>();
        var spawns = new HashSet<int>();
        var replacedDecks = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var terminalModes = new HashSet<V9TerminalMode>();
        var fuseBranches = new List<V9FuseBranchPrediction>();
        var enhanceTiers = new SortedSet<int>();

        bool isHiddenDraw = false;
        bool isDeckReplaceShuffle = false;
        bool isRandomTarget = false;
        bool requiresChoice = false;
        int maxTriggersPerTurn = actionKind is PlayerActionKind.EngageAmulet or PlayerActionKind.FuseCards ? 1 : 0;

        var ppVar = new V9StateVar("counter", "pp", ZoneScope.Self, V9ResetBoundary.TurnStart);
        var comboVar = new V9StateVar("counter", "combo", ZoneScope.Self, V9ResetBoundary.TurnStart);
        var ownHand = new V9StateVar("zone", "hand", ZoneScope.Self, V9ResetBoundary.Permanent);
        var ownBoard = new V9StateVar("zone", "board_follower", ZoneScope.Self, V9ResetBoundary.Permanent);
        var ownBoardReady = new V9StateVar("zone", "board_ready_follower", ZoneScope.Self, V9ResetBoundary.TurnEnd, true);
        var ownWard = new V9StateVar("guard", "ward_blocker", ZoneScope.Self, V9ResetBoundary.Permanent);
        var ownLife = new V9StateVar("leader", "life", ZoneScope.Self, V9ResetBoundary.Permanent);
        var enemyLife = new V9StateVar("leader", "life", ZoneScope.Opponent, V9ResetBoundary.Permanent);

        var kwNames = (def.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>())
            .Select(k => k.Name ?? "")
            .Where(n => n.Length > 0)
            .OrderBy(n => n, StringComparer.Ordinal)
            .ToArray();
        var traitNames = (def.Traits ?? Array.Empty<SymbolId<TraitTag>>())
            .Select(t => t.Name ?? "")
            .Where(n => n.Length > 0)
            .OrderBy(n => n, StringComparer.Ordinal)
            .ToArray();

        // A passive face is not a second play of its owner. Its own trigger
        // body may have costs; the generic hand/PP/Combo writes below may not.
        if (def.Kind is CardKind.Crest or CardKind.Faith)
        {
            var zone = new V9StateVar("zone", def.Kind == CardKind.Crest ? "crest" : "faith",
                ZoneScope.Self, V9ResetBoundary.Permanent);
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Read, zone, "passive_face_present"));
        }
        else if(!fragment && actionKind == PlayerActionKind.PlayCard)
        {
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Read, ownHand, "self.hand.contains(card)"));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume, ownHand, "self.hand_card", NumExpr.Const(1)));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume, ppVar, "self.pp", NumExpr.Prop(StatKey.Cost, TargetSpec.Self)));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, comboVar, "self.combo+1", NumExpr.Const(1)));

            if (def.Kind is CardKind.Follower or CardKind.Amulet)
            {
                edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume, ownBoard, "self.board_slot", NumExpr.Const(1)));
                edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, ownBoard, "self.board_entity", NumExpr.Const(1)));
            }

            if (def.Kind == CardKind.Follower)
            {
                if (kwNames.Any(k => k.Equals("storm", StringComparison.OrdinalIgnoreCase)))
                {
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, ownBoardReady, "self.storm_ready", NumExpr.Const(1)));
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, enemyLife, "storm_attack_potential", NumExpr.Const(def.BaseAttack)));
                    terminalModes.Add(V9TerminalMode.EnemyLeaderZero);
                }
                else if (kwNames.Any(k => k.Equals("rush", StringComparison.OrdinalIgnoreCase)))
                {
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, ownBoardReady, "self.rush_ready", NumExpr.Const(1)));
                }
                if (kwNames.Any(k => k.Equals("ward", StringComparison.OrdinalIgnoreCase)))
                {
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, ownWard, "self.ward_blocker", NumExpr.Const(1)));
                }
                if (kwNames.Any(k => k.Equals("drain", StringComparison.OrdinalIgnoreCase)))
                {
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, ownLife, "self.drain_heal", NumExpr.Const(def.BaseAttack)));
                }
            }
        }
        else if (actionKind == PlayerActionKind.EngageAmulet)
        {
            var engageQuota = new V9StateVar("quota", "engaged_this_turn", ZoneScope.Self, V9ResetBoundary.TurnStart, true);
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Read, ownBoard, "self.board_amulet"));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume, engageQuota, "entity.engaged_this_turn"));
        }
        else if (actionKind == PlayerActionKind.FuseCards)
        {
            var fuseQuota = new V9StateVar("quota", "fused_this_turn", ZoneScope.Self, V9ResetBoundary.TurnStart, true);
            var fuseCostVar = new V9StateVar("counter", "fuse_cost", ZoneScope.Self, V9ResetBoundary.TransformOrBounce, true);
            var fuseCountVar = new V9StateVar("counter", "fuse_count", ZoneScope.Self, V9ResetBoundary.TransformOrBounce, true);
            var fuseKindsVar = new V9StateVar("counter", "fuse_kinds", ZoneScope.Self, V9ResetBoundary.TransformOrBounce, true);
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Read, ownHand, "self.hand_fuse_base_and_materials"));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume, ownHand, "self.hand_material", NumExpr.Const(1)));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume, fuseQuota, "entity.fused_this_turn"));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, fuseCostVar, "entity.fuse_cost"));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, fuseCountVar, "entity.fuse_count"));
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write, fuseKindsVar, "entity.fuse_kinds"));
        }

        var sigBuilder = new StringBuilder(256);
        if(fragment) sigBuilder.Append("grant|");
        sigBuilder.Append(def.Kind).Append("|alt=").Append(isAlternateForm ? 1 : 0)
            .Append("|c=").Append(def.BaseCost).Append("|a=").Append(def.BaseAttack).Append("|l=").Append(def.BaseLife)
            .Append("|kw=").Append(string.Join(",", kwNames))
            .Append("|tr=").Append(string.Join(",", traitNames))
            .Append("|fuse=").Append(def.HasFuse ? 1 : 0);

        if (def.FuseMaterialFilter != null)
        {
            sigBuilder.Append("|fuseFilter=");
            AppendTargetSignature(def.FuseMaterialFilter, sigBuilder);
        }

        foreach (var ab in abilitiesToScan ?? Array.Empty<AbilityDef>())
        {
            if (ab == null) continue;
            if (ab.Trigger?.MaxTriggersPerTurn > 0)
                maxTriggersPerTurn = maxTriggersPerTurn == 0 ? ab.Trigger.MaxTriggersPerTurn : Math.Min(maxTriggersPerTurn, ab.Trigger.MaxTriggersPerTurn);

            sigBuilder.Append("|AB(").Append(ab.Trigger?.Event.ToString() ?? "None")
                .Append(',').Append(ab.Trigger?.SecondaryEvent?.ToString() ?? "-")
                .Append(',').Append(ab.Trigger?.ActiveZone.ToString() ?? "Board")
                .Append(',').Append(ab.Trigger?.DuringTurn.ToString() ?? "Any")
                .Append(',').Append(ab.Trigger?.MaxTriggersPerTurn ?? 0)
                .Append(',').Append(ab.Trigger?.IsFanfare == true ? 1 : 0)
                .Append(',').Append(ab.Trigger?.ManualEvolveOnly == true ? 1 : 0)
                .Append(')');

            if (ab.Trigger?.SubjectFilter != null)
            {
                sigBuilder.Append("subj=");
                AppendTargetSignature(ab.Trigger.SubjectFilter, sigBuilder);
            }

            foreach (var cost in ab.Costs ?? Array.Empty<CostSpec>())
            {
                sigBuilder.Append("|cost:").Append(cost.Kind).Append(':').Append(cost.Label);
                AppendNumSignature(cost.Amount, sigBuilder);
                if (cost.Kind == CostKind.UsePp && string.Equals(cost.Label, "enhance", StringComparison.OrdinalIgnoreCase) && cost.Amount?.Op == NumOp.Const)
                    enhanceTiers.Add(cost.Amount.Value);

                var cVar = cost.Kind switch
                {
                    CostKind.UsePp => ppVar,
                    CostKind.Necromance => new V9StateVar("counter", "shadow", ZoneScope.Self, V9ResetBoundary.Permanent),
                    CostKind.DestroyAlly => new V9StateVar("counter", "earth_sigil", ZoneScope.Self, V9ResetBoundary.Permanent),
                    CostKind.TurnPlayCount => comboVar,
                    CostKind.MatchPlayCount => new V9StateVar("counter", "rally", ZoneScope.Self, V9ResetBoundary.Permanent),
                    CostKind.Countdown => new V9StateVar("counter", "countdown", ZoneScope.Self, V9ResetBoundary.TurnStart, true),
                    _ => null,
                };
                if (cVar != null)
                {
                    var kind = cost.Kind is CostKind.TurnPlayCount or CostKind.MatchPlayCount
                        ? V9DependencyEdgeKind.Read : V9DependencyEdgeKind.Consume;
                    edges.Add(new V9DependencyEdge(operatorId, kind, cVar, $"cost.{cost.Kind}", cost.Amount, ab.Condition));
                }
            }

            InspectBoolExpr(ab.Condition, operatorId, edges, ref isRandomTarget, ref requiresChoice, sigBuilder);

            if (actionKind == PlayerActionKind.FuseCards && ab.Trigger?.Event == CoreEvent.OnFuse)
                ExtractFuseBranches(ab.Condition, ab.Body, fuseBranches);

            InspectEffectNodes(
                ab.Body,
                operatorId,
                ab.Condition,
                edges,
                spawns,
                replacedDecks,
                terminalModes,
                ref isHiddenDraw,
                ref isDeckReplaceShuffle,
                ref isRandomTarget,
                ref requiresChoice,
                sigBuilder);
        }

        // Link each printed face once; only its dedicated operator contributes
        // the future effects (not a fictitious immediate second Fanfare).
        if (actionKind == PlayerActionKind.PlayCard && def.Kind is not (CardKind.Crest or CardKind.Faith))
        {
            foreach (string face in new[] { def.CrestDef != null ? "crest" : null, def.FaithDef != null ? "faith" : null })
            {
                if (face == null) continue;
                edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                    new V9StateVar("zone", face, ZoneScope.Self, V9ResetBoundary.Permanent), "bind_passive_face"));
            }
        }

        string sig = "V9:" + Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sigBuilder.ToString())))[..16].ToLowerInvariant();
        return new V9RuleOperator
        {
            OperatorId = operatorId,
            CanonicalAstSignature = sig,
            IsCoreEngineRule = false,
            CardId = def.CardId,
            PlayVariantCardId = variantCardId,
            IsAlternateForm = isAlternateForm,
            CardKind = def.Kind,
            ActionKind = actionKind,
            TriggerEvent = triggerEvent,
            ActiveZone = activeZone,
            BaseCost = def.BaseCost,
            BaseAttack = def.BaseAttack,
            BaseLife = def.BaseLife,
            EnhanceTiers = enhanceTiers.ToArray(),
            InnateKeywords = kwNames,
            InnateTraits = traitNames,
            MaxTriggersPerTurn = maxTriggersPerTurn,
            IsIndirectReachable = isIndirect,
            HasFuse = def.HasFuse,
            FuseMaterialFilter = def.FuseMaterialFilter,
            FuseBranches = fuseBranches,
            ExpandedAbilities = abilitiesToScan ?? Array.Empty<AbilityDef>(),
            Edges = edges,
            Uncertainty = new V9UncertaintyMarkers(isHiddenDraw, isDeckReplaceShuffle, isRandomTarget, requiresChoice),
            SpawnedOrTransformedCardIds = spawns.OrderBy(x => x).ToArray(),
            ReplacedDeckNames = replacedDecks.OrderBy(x => x, StringComparer.Ordinal).ToArray(),
            TerminalModes = terminalModes.OrderBy(x => x).ToArray(),
        };
    }

    private static void ExtractFuseBranches(
        BoolExpr abilityCondition,
        IReadOnlyList<EffectNode> body,
        List<V9FuseBranchPrediction> output)
    {
        if (body == null) return;
        foreach (var node in body)
        {
            if (node == null) continue;
            var combined = BoolExpr.And(abilityCondition, node.If);
            switch (node)
            {
                case TransformNode tr when tr.IntoCardId > 0:
                    ExtractFuseThresholds(combined, out int minCost, out int minCount, out int minKinds);
                    output.Add(new V9FuseBranchPrediction(combined, tr.IntoCardId, tr.IntoCardName ?? "", minCost, minCount, minKinds));
                    break;
                case ConditionalNode cond:
                    ExtractFuseBranches(BoolExpr.And(combined, cond.Condition), cond.Then, output);
                    ExtractFuseBranches(BoolExpr.And(combined, BoolExpr.Not(cond.Condition)), cond.Else, output);
                    break;
            }
        }
    }

    private static void ExtractFuseThresholds(BoolExpr cond, out int minCost, out int minCount, out int minKinds)
    {
        int mc = 0;
        int mcnt = 0;
        int mk = 0;
        void Walk(BoolExpr b)
        {
            if (b == null) return;
            switch (b)
            {
                case AndExpr and:
                    foreach (var it in and.Items) Walk(it);
                    break;
                case CompareExpr { Left: { Op: NumOp.Counter } ctr, Right: { Op: NumOp.Const } cst } cmp:
                {
                    int req = cmp.Op switch
                    {
                        CompareOp.Ge or CompareOp.Eq => cst.Value,
                        CompareOp.Gt => cst.Value + 1,
                        _ => 0,
                    };
                    string cname = ctr.Counter.Name ?? "";
                    if (cname == "fuse_cost") mc = Math.Max(mc, req);
                    else if (cname == "fuse_count") mcnt = Math.Max(mcnt, req);
                    else if (cname == "fuse_kinds") mk = Math.Max(mk, req);
                    break;
                }
            }
        }
        Walk(cond);
        minCost = mc;
        minCount = mcnt;
        minKinds = mk;
    }

    private static void InspectEffectNodes(
        IReadOnlyList<EffectNode> nodes,
        string operatorId,
        BoolExpr guard,
        List<V9DependencyEdge> edges,
        HashSet<int> spawns,
        HashSet<string> replacedDecks,
        HashSet<V9TerminalMode> terminalModes,
        ref bool isHiddenDraw,
        ref bool isDeckReplaceShuffle,
        ref bool isRandomTarget,
        ref bool requiresChoice,
        StringBuilder sig)
    {
        if (nodes == null) return;
        foreach (var node in nodes)
        {
            if (node == null) continue;
            sig.Append('[').Append(node.GetType().Name);
            var localGuard = BoolExpr.And(guard, node.If);
            if (node.If != null)
                InspectBoolExpr(node.If, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);

            switch (node)
            {
                case SelectTargetNode st:
                    InspectTargetSpec(st.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case DealDamageNode dmg:
                    InspectTargetSpec(dmg.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(dmg.Amount, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    bool hitsEnemyLeader = dmg.Target == null
                        || (dmg.Target.Owner != ZoneScope.Self
                            && (dmg.Target.Zone == ZoneRef.Leader || dmg.Target.IncludeLeader));
                    if (hitsEnemyLeader)
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("leader", "life", ZoneScope.Opponent, V9ResetBoundary.Permanent),
                            "opponent.leader.life", dmg.Amount, localGuard));
                        terminalModes.Add(V9TerminalMode.EnemyLeaderZero);
                    }
                    else
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("zone", "board_follower", ZoneScope.Opponent, V9ResetBoundary.Permanent),
                            "opponent.board.life", dmg.Amount, localGuard));
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("guard", "ward_blocker", ZoneScope.Opponent, V9ResetBoundary.Permanent),
                            "opponent.ward_blocker", dmg.Amount, localGuard));
                    }
                    break;

                case RestoreLifeNode heal:
                    InspectTargetSpec(heal.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(heal.Amount, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    var healScope = heal.Target?.Owner == ZoneScope.Opponent ? ZoneScope.Opponent : ZoneScope.Self;
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("leader", "life", healScope, V9ResetBoundary.Permanent),
                        "leader.life.restore", heal.Amount, localGuard));
                    if (healScope == ZoneScope.Self)
                        terminalModes.Add(V9TerminalMode.SurvivalTurnEnd);
                    break;

                case AdjustLifeNode adj:
                    InspectTargetSpec(adj.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(adj.Value, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    if (adj.Target?.Owner == ZoneScope.Opponent && adj.Target.Zone == ZoneRef.Leader)
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("leader", "life", ZoneScope.Opponent, V9ResetBoundary.Permanent),
                            "opponent.leader.life.set", adj.Value, localGuard));
                        terminalModes.Add(V9TerminalMode.EnemyLeaderZero);
                    }
                    break;

                case ResetAttackNode rst:
                    InspectTargetSpec(rst.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("zone", "board_ready_follower", ZoneScope.Self, V9ResetBoundary.TurnEnd, true),
                        "follower.attacks_reset", NumExpr.Const(1), localGuard));
                    break;

                case ModifyStatsNode mod:
                    InspectTargetSpec(mod.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(mod.Attack, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(mod.Life, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    var statReset = mod.Duration == DurationKind.ThisTurn ? V9ResetBoundary.TurnEnd : V9ResetBoundary.TransformOrBounce;
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("stat", "attack", ZoneScope.Self, statReset, true),
                        $"stat.{mod.Op}", mod.Attack, localGuard));
                    break;

                case ModifyCostNode cm:
                    InspectTargetSpec(cm.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(cm.Value, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    var costReset = cm.Duration == DurationKind.ThisTurn ? V9ResetBoundary.TurnEnd : V9ResetBoundary.TransformOrBounce;
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("cost", "effective_cost", cm.Target?.Owner ?? ZoneScope.Self, costReset, true),
                        $"cost.{cm.Op}", cm.Value, localGuard));
                    break;

                case ModifyKeywordNode kw:
                    sig.Append(':').Append(kw.Op).Append(':').Append(kw.Keyword.Name);
                    InspectTargetSpec(kw.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(kw.Value, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    string kname = kw.Keyword.Name ?? "";
                    if (kw.Op == KeywordOp.Grant && (kname.Equals("storm", StringComparison.OrdinalIgnoreCase) || kname.Equals("rush", StringComparison.OrdinalIgnoreCase)))
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("zone", "board_ready_follower", ZoneScope.Self, V9ResetBoundary.TurnEnd, true),
                            $"keyword.{kname}", NumExpr.Const(1), localGuard));
                        if (kname.Equals("storm", StringComparison.OrdinalIgnoreCase))
                            terminalModes.Add(V9TerminalMode.EnemyLeaderZero);
                    }
                    else if (kw.Op is KeywordOp.Remove or KeywordOp.SilenceAll)
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("guard", "ward_blocker", ZoneScope.Opponent, V9ResetBoundary.Permanent),
                            "keyword.silenced", NumExpr.Const(1), localGuard));
                    }
                    break;

                case SpawnCardNode sp:
                    InspectTargetSpec(sp.CopyFrom, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(sp.Count, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(sp.OfferCountExpr, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    if (sp.CardId > 0) spawns.Add(sp.CardId);
                    if (sp.SourceKind == CardSourceKind.PoolQuery)
                    {
                        if (sp.CopyFrom?.Mode == SelectMode.Choose) requiresChoice = true;
                        else isRandomTarget = true;
                    }
                    if (sp.ToZone == ZoneRef.Hand)
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("zone", "hand", sp.ToOwner, V9ResetBoundary.Permanent),
                            sp.SourceKind == CardSourceKind.CopyOfTarget ? "hand.spawn_copy" : "hand.spawn",
                            sp.Count, localGuard));
                    }
                    else if (sp.ToZone == ZoneRef.Board)
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume,
                            new V9StateVar("zone", "board_follower", sp.ToOwner, V9ResetBoundary.Permanent),
                            "board.slot_consume", sp.Count, localGuard));
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("zone", "board_follower", sp.ToOwner, V9ResetBoundary.Permanent),
                            sp.SourceKind == CardSourceKind.CopyOfTarget ? "board.spawn_copy" : "board.spawn",
                            sp.Count, localGuard));
                    }
                    break;

                case MoveZoneNode mv:
                    sig.Append(':').Append(mv.ToZone).Append(':').Append(mv.IsDestroy ? 1 : 0);
                    InspectTargetSpec(mv.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Deck)
                    {
                        isHiddenDraw = true;
                        if (mv.Target.Owner == ZoneScope.Opponent)
                        {
                            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                                new V9StateVar("deck", "deck_count", ZoneScope.Opponent, V9ResetBoundary.Permanent),
                                "opponent.draw", mv.Target.Count, localGuard));
                            terminalModes.Add(V9TerminalMode.OpponentDeckOut);
                        }
                        else
                        {
                            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                                new V9StateVar("zone", "hand", ZoneScope.Self, V9ResetBoundary.Permanent),
                                "self.draw", mv.Target.Count, localGuard));
                            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                                new V9StateVar("deck", "deck_count", ZoneScope.Self, V9ResetBoundary.Permanent),
                                "self.deck_count", mv.Target.Count, localGuard));
                        }
                    }
                    else if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Board)
                    {
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("zone", "hand", mv.Target.Owner, V9ResetBoundary.Permanent),
                            "board.bounce_to_hand", NumExpr.Const(1), localGuard));
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("zone", "board_follower", mv.Target.Owner, V9ResetBoundary.Permanent),
                            "board.slot_freed", NumExpr.Const(1), localGuard));
                    }
                    else if (mv.IsDestroy || mv.ToZone is ZoneRef.Cemetery or ZoneRef.Banished)
                    {
                        var targetOwner = mv.Target?.Owner ?? ZoneScope.Opponent;
                        edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                            new V9StateVar("zone", "board_follower", targetOwner, V9ResetBoundary.Permanent),
                            "board.removed", NumExpr.Const(1), localGuard));
                        if (targetOwner == ZoneScope.Opponent)
                        {
                            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                                new V9StateVar("guard", "ward_blocker", ZoneScope.Opponent, V9ResetBoundary.Permanent),
                                "opponent.ward_removed", NumExpr.Const(1), localGuard));
                        }
                    }
                    break;

                case TransformNode tr:
                    InspectTargetSpec(tr.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectTargetSpec(tr.CopySource, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    if (tr.IntoCardId > 0) spawns.Add(tr.IntoCardId);
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("entity", "card_def", tr.Target?.Owner ?? ZoneScope.Self, V9ResetBoundary.TransformOrBounce, true),
                        $"transform:{tr.IntoCardId}", NumExpr.Const(1), localGuard));
                    break;

                case MergeBoardNode mb:
                    InspectTargetSpec(mb.Partner, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    if (mb.ResultCardId > 0) spawns.Add(mb.ResultCardId);
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("zone", "board_follower", ZoneScope.Self, V9ResetBoundary.Permanent),
                        $"merge:{mb.ResultCardId}", NumExpr.Const(1), localGuard));
                    break;

                case EvolveNode ev:
                    InspectTargetSpec(ev.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("zone", "board_ready_follower", ZoneScope.Self, V9ResetBoundary.TurnEnd, true),
                        "effect.evolve", NumExpr.Const(1), localGuard));
                    break;

                case ModifyCounterNode mc:
                    string cname = mc.Counter.Name ?? "unknown";
                    sig.Append(':').Append(mc.Op).Append(':').Append(cname);
                    InspectTargetSpec(mc.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(mc.Delta, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    var reset = cname is "pp" or "combo" or "pp_at_play" ? V9ResetBoundary.TurnStart
                        : mc.Target != null ? V9ResetBoundary.TransformOrBounce
                        : V9ResetBoundary.Permanent;
                    var varDef = new V9StateVar("counter", cname, mc.Owner, reset, mc.Target != null);
                    bool isSpend = mc.Op is CounterOp.SpendNecromancy or CounterOp.SpendPlayPoints
                        or CounterOp.SpendEvolutionPoints or CounterOp.SpendEarthRite;
                    edges.Add(new V9DependencyEdge(operatorId,
                        isSpend ? V9DependencyEdgeKind.Consume : V9DependencyEdgeKind.Write,
                        varDef, $"counter.{mc.Op}", mc.Delta, localGuard));
                    break;

                case MarkVictoryCardNode mvc:
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("terminal", "victory_card", mvc.Owner, V9ResetBoundary.Permanent),
                        "victory_card.marked", NumExpr.Const(1), localGuard));
                    if (mvc.Owner == ZoneScope.Self)
                        terminalModes.Add(V9TerminalMode.VictoryCardDeckOut);
                    break;

                case WinMatchNode wm:
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("terminal", "win_match", wm.Owner, V9ResetBoundary.Permanent),
                        "win_match.direct", NumExpr.Const(1), localGuard));
                    if (wm.Owner == ZoneScope.Self)
                        terminalModes.Add(V9TerminalMode.DirectEffectWin);
                    break;

                case GrantExtraTurnNode et:
                    InspectNumExpr(et.Count, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("turn", "extra_turns", et.Owner, V9ResetBoundary.Permanent),
                        "extra_turn.grant", et.Count, localGuard));
                    break;

                case ReplaceDeckNode rep:
                    isDeckReplaceShuffle = true;
                    if (!string.IsNullOrWhiteSpace(rep.DeckName)) replacedDecks.Add(rep.DeckName);
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Write,
                        new V9StateVar("deck", "replaced_deck", rep.Owner, V9ResetBoundary.Permanent),
                        $"replace_deck:{rep.DeckName}", NumExpr.Const(1), localGuard));
                    break;

                case DamageModifierNode dm:
                    InspectTargetSpec(dm.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(dm.Amount, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectNumExpr(dm.MaxIncoming, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    if (dm.IsReduction || dm.Kind == DamageAuraKind.TakenCap)
                        terminalModes.Add(V9TerminalMode.SurvivalTurnEnd);
                    break;

                case BurialRiteNode br:
                    requiresChoice = true;
                    InspectNumExpr(br.Count, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Consume,
                        new V9StateVar("zone", "hand", ZoneScope.Self, V9ResetBoundary.Permanent),
                        "burial_rite.hand_follower", br.Count, localGuard));
                    break;

                case MountPilotNode mp:
                    InspectTargetSpec(mp.Pilot, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case ChangeAffiliationNode ca:
                    InspectTargetSpec(ca.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case CopyTriggeredAbilitiesNode cta:
                    InspectTargetSpec(cta.Donor, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case InvokeAbilityNode inv:
                    InspectTargetSpec(inv.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case RevealCardNode rev:
                    InspectTargetSpec(rev.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case ConditionalNode cond:
                    InspectBoolExpr(cond.Condition, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectEffectNodes(cond.Then, operatorId, BoolExpr.And(localGuard, cond.Condition), edges, spawns, replacedDecks, terminalModes,
                        ref isHiddenDraw, ref isDeckReplaceShuffle, ref isRandomTarget, ref requiresChoice, sig);
                    InspectEffectNodes(cond.Else, operatorId, BoolExpr.And(localGuard, BoolExpr.Not(cond.Condition)), edges, spawns, replacedDecks, terminalModes,
                        ref isHiddenDraw, ref isDeckReplaceShuffle, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case LoopNode loop:
                    InspectNumExpr(loop.Count, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectTargetSpec(loop.Collection, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectBoolExpr(loop.Until, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectEffectNodes(loop.Body, operatorId, localGuard, edges, spawns, replacedDecks, terminalModes,
                        ref isHiddenDraw, ref isDeckReplaceShuffle, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case BranchModeNode bm:
                    if (bm.Kind == ModeDispatchKind.Choose) requiresChoice = true;
                    else if (bm.Kind is ModeDispatchKind.Random or ModeDispatchKind.RandomUnused) isRandomTarget = true;
                    InspectNumExpr(bm.PickCount, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectTargetSpec(bm.GrantTarget, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    foreach (var opt in bm.Options ?? Array.Empty<IReadOnlyList<EffectNode>>())
                        InspectEffectNodes(opt, operatorId, localGuard, edges, spawns, replacedDecks, terminalModes,
                            ref isHiddenDraw, ref isDeckReplaceShuffle, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case GrantAbilityNode ga when ga.Granted != null:
                    InspectTargetSpec(ga.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                    InspectEffectNodes(ga.Granted.Body, operatorId, localGuard, edges, spawns, replacedDecks, terminalModes,
                        ref isHiddenDraw, ref isDeckReplaceShuffle, ref isRandomTarget, ref requiresChoice, sig);
                    break;

                case GrantCounterAbilityNode gca when gca.Granted != null:
                    InspectEffectNodes(gca.Granted.Body, operatorId, localGuard, edges, spawns, replacedDecks, terminalModes,
                        ref isHiddenDraw, ref isDeckReplaceShuffle, ref isRandomTarget, ref requiresChoice, sig);
                    break;
            }
            sig.Append(']');
        }
    }

    private static void InspectNumExpr(
        NumExpr expr,
        string operatorId,
        List<V9DependencyEdge> edges,
        ref bool isRandomTarget,
        ref bool requiresChoice,
        StringBuilder sig)
    {
        if (expr == null) return;
        sig.Append('(').Append(expr.Op);
        switch (expr.Op)
        {
            case NumOp.Const:
                sig.Append(':').Append(expr.Value);
                break;
            case NumOp.Property:
                sig.Append(':').Append(expr.Stat);
                InspectTargetSpec(expr.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NumOp.Count:
            case NumOp.Sum:
            case NumOp.DistinctCount:
            case NumOp.MaxGroupSize:
            case NumOp.ExtremeOf:
                sig.Append(':').Append(expr.Stat).Append(':').Append(expr.TakeMax ? 1 : 0);
                InspectTargetSpec(expr.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NumOp.Arith:
                sig.Append(':').Append(expr.Arith);
                foreach (var a in expr.Args ?? Array.Empty<NumExpr>())
                    InspectNumExpr(a, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NumOp.Cond:
                InspectBoolExpr(expr.Cond, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                InspectNumExpr(expr.Then, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                InspectNumExpr(expr.Else, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NumOp.Extreme:
                sig.Append(':').Append(expr.TakeMax ? 1 : 0);
                foreach (var a in expr.Args ?? Array.Empty<NumExpr>())
                    InspectNumExpr(a, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NumOp.RandomRange:
                isRandomTarget = true;
                sig.Append(':').Append(expr.Value).Append(":r=").Append(expr.RollId);
                foreach (var a in expr.Args ?? Array.Empty<NumExpr>())
                    InspectNumExpr(a, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NumOp.Clamp:
                foreach (var a in expr.Args ?? Array.Empty<NumExpr>())
                    InspectNumExpr(a, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NumOp.Counter:
            {
                string cname = expr.Counter.Name ?? "unknown";
                sig.Append(':').Append(cname);
                var reset = cname is "pp" or "combo" or "pp_at_play" ? V9ResetBoundary.TurnStart
                    : cname is "fuse_cost" or "fuse_count" or "fuse_kinds" or "spellboost" ? V9ResetBoundary.TransformOrBounce
                    : V9ResetBoundary.Permanent;
                var scope = expr.Of?.Owner ?? ZoneScope.Self;
                edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Read,
                    new V9StateVar("counter", cname, scope, reset, expr.Of?.SourceKind == TargetSourceKind.Slot),
                    $"read.counter.{cname}", expr));
                InspectTargetSpec(expr.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            }
            case NumOp.SplitOf:
            {
                isRandomTarget = true;
                string cname = expr.Counter.Name ?? "unknown";
                sig.Append(':').Append(cname).Append(':').Append(expr.Value).Append('/').Append(expr.SplitCount);
                edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Read,
                    new V9StateVar("counter", cname, expr.Of?.Owner ?? ZoneScope.Self, V9ResetBoundary.Permanent),
                    $"read.split.{cname}", expr));
                InspectTargetSpec(expr.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            }
            case NumOp.EventAmount:
            case NumOp.EventSecondaryAmount:
                sig.Append(':').Append(expr.Op);
                break;
        }
        sig.Append(')');
    }

    private static void InspectBoolExpr(
        BoolExpr expr,
        string operatorId,
        List<V9DependencyEdge> edges,
        ref bool isRandomTarget,
        ref bool requiresChoice,
        StringBuilder sig)
    {
        if (expr == null) return;
        sig.Append('{').Append(expr.GetType().Name);
        switch (expr)
        {
            case ConstBoolExpr cb:
                sig.Append(':').Append(cb.Value ? 1 : 0);
                break;
            case AndExpr and:
                foreach (var it in and.Items ?? Array.Empty<BoolExpr>())
                    InspectBoolExpr(it, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case OrExpr or:
                foreach (var it in or.Items ?? Array.Empty<BoolExpr>())
                    InspectBoolExpr(it, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NotExpr not:
                InspectBoolExpr(not.Inner, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case CompareExpr cmp:
                sig.Append(':').Append(cmp.Op);
                InspectNumExpr(cmp.Left, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                InspectNumExpr(cmp.Right, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case ExistsExpr ex:
                sig.Append(':').Append(ex.Op);
                InspectTargetSpec(ex.Target, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                InspectNumExpr(ex.Count, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case HasKeywordExpr hk:
                sig.Append(':').Append(hk.Keyword.Name);
                InspectTargetSpec(hk.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case GainedKeywordExpr gk:
                sig.Append(':').Append(gk.Keyword.Name);
                break;
            case HasAccelerateExpr ha:
                InspectTargetSpec(ha.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case HasFanfareExpr hf:
                InspectTargetSpec(hf.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case HasStateExpr hs:
                sig.Append(':').Append(hs.State);
                InspectTargetSpec(hs.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case HasTraitExpr ht:
                sig.Append(':').Append(ht.Trait.Name);
                InspectTargetSpec(ht.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case HasClanExpr hc:
                sig.Append(':').Append(hc.Clan.Name).Append(':').Append(hc.IsSelfClan ? 1 : 0);
                InspectTargetSpec(hc.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case DeckRuleExpr dr:
                sig.Append(':').Append(dr.Rule).Append(':').Append(dr.Owner);
                break;
            case HasKindExpr hkd:
                sig.Append(':').Append(hkd.Kind);
                InspectTargetSpec(hkd.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case NotSameEntityExpr nse:
                sig.Append(':').Append(nse.ExcludeSlot);
                InspectTargetSpec(nse.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case SameEntityExpr se:
                sig.Append(':').Append(se.Slot);
                InspectTargetSpec(se.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case IsPreviousExpr ip:
                sig.Append(':').Append(ip.Slot);
                break;
            case HasCardNameExpr hcn:
                sig.Append(":cardRef");
                InspectTargetSpec(hcn.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case HasPackExpr hp:
                sig.Append(':').Append(hp.PackId);
                InspectTargetSpec(hp.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
            case SharesTraitExpr st:
                InspectTargetSpec(st.Reference, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                InspectTargetSpec(st.Of, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
                break;
        }
        sig.Append('}');
    }

    private static void InspectTargetSpec(
        TargetSpec spec,
        string operatorId,
        List<V9DependencyEdge> edges,
        ref bool isRandomTarget,
        ref bool requiresChoice,
        StringBuilder sig)
    {
        if (spec == null) return;
        if (spec.Mode == SelectMode.Choose) requiresChoice = true;
        else if (spec.Mode == SelectMode.Random) isRandomTarget = true;

        AppendTargetSignature(spec, sig);
        if (spec.SourceKind == TargetSourceKind.Zone)
        {
            edges.Add(new V9DependencyEdge(operatorId, V9DependencyEdgeKind.Read,
                new V9StateVar("zone", $"{spec.Zone}:{spec.History}", spec.Owner, V9ResetBoundary.Permanent),
                $"target.{spec.Mode}"));
        }
        InspectBoolExpr(spec.Where, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
        InspectNumExpr(spec.Count, operatorId, edges, ref isRandomTarget, ref requiresChoice, sig);
    }

    private static void AppendTargetSignature(TargetSpec spec, StringBuilder sig)
    {
        if (spec == null) return;
        sig.Append('<').Append(spec.SourceKind).Append(':').Append(spec.Owner).Append(':').Append(spec.Zone)
            .Append(':').Append(spec.Slot).Append(':').Append(spec.Mode).Append(':').Append(spec.History)
            .Append(':').Append(spec.Sort).Append(':').Append(spec.TopN).Append('>');
    }

    private static void AppendNumSignature(NumExpr expr, StringBuilder sig)
    {
        if (expr == null) return;
        sig.Append('(').Append(expr.Op).Append(':').Append(expr.Value).Append(')');
    }

    private static TriggerSpec RemapTrigger(TriggerSpec tr, Func<int, int> mapId, bool scrubNames)
    {
        if (tr == null) return null;
        return new TriggerSpec
        {
            Event = tr.Event,
            IsFanfare = tr.IsFanfare,
            SecondaryEvent = tr.SecondaryEvent,
            SubjectFilter = RemapTargetSpec(tr.SubjectFilter, mapId, scrubNames),
            SecondaryFilter = RemapTargetSpec(tr.SecondaryFilter, mapId, scrubNames),
            ActiveZone = tr.ActiveZone,
            DuringTurn = tr.DuringTurn,
            MaxTriggersPerTurn = tr.MaxTriggersPerTurn,
            ManualEvolveOnly = tr.ManualEvolveOnly,
        };
    }

    private static IReadOnlyList<CostSpec> RemapCosts(IReadOnlyList<CostSpec> costs, Func<int, int> mapId, bool scrubNames)
    {
        if (costs == null || costs.Count == 0) return Array.Empty<CostSpec>();
        return costs.Select(c => new CostSpec
        {
            Kind = c.Kind,
            Amount = RemapNumExpr(c.Amount, mapId, scrubNames),
            Label = c.Label,
        }).ToArray();
    }

    private static EffectNode RemapLeafNode(EffectNode node, Func<int, int> mapId, bool scrubNames)
    {
        var remappedIf = RemapBoolExpr(node.If, mapId, scrubNames);
        return node switch
        {
            SelectTargetNode st => new SelectTargetNode { If = remappedIf, Target = RemapTargetSpec(st.Target, mapId, scrubNames), OutSlot = st.OutSlot, AppendToSlot = st.AppendToSlot },
            DealDamageNode d => new DealDamageNode { If = remappedIf, Target = RemapTargetSpec(d.Target, mapId, scrubNames), Amount = RemapNumExpr(d.Amount, mapId, scrubNames), OrderedAmounts = d.OrderedAmounts, IsSplit = d.IsSplit, IsAbility = d.IsAbility },
            RestoreLifeNode r => new RestoreLifeNode { If = remappedIf, Target = RemapTargetSpec(r.Target, mapId, scrubNames), Amount = RemapNumExpr(r.Amount, mapId, scrubNames), FullRestore = r.FullRestore },
            AdjustLifeNode a => new AdjustLifeNode { If = remappedIf, Target = RemapTargetSpec(a.Target, mapId, scrubNames), Value = RemapNumExpr(a.Value, mapId, scrubNames) },
            ResetAttackNode ra => new ResetAttackNode { If = remappedIf, Target = RemapTargetSpec(ra.Target, mapId, scrubNames) },
            ModifyStatsNode ms => new ModifyStatsNode { If = remappedIf, Target = RemapTargetSpec(ms.Target, mapId, scrubNames), Op = ms.Op, Attack = RemapNumExpr(ms.Attack, mapId, scrubNames), Life = RemapNumExpr(ms.Life, mapId, scrubNames), Duration = ms.Duration, MaxLifeOnly = ms.MaxLifeOnly },
            ModifyCostNode mc => new ModifyCostNode { If = remappedIf, Target = RemapTargetSpec(mc.Target, mapId, scrubNames), Op = mc.Op, Value = RemapNumExpr(mc.Value, mapId, scrubNames), Duration = mc.Duration },
            ModifyKeywordNode mk => new ModifyKeywordNode { If = remappedIf, Target = RemapTargetSpec(mk.Target, mapId, scrubNames), Op = mk.Op, Keyword = mk.Keyword, Duration = mk.Duration, Value = RemapNumExpr(mk.Value, mapId, scrubNames) },
            SpawnCardNode sp => new SpawnCardNode
            {
                If = remappedIf,
                OfferCount = sp.OfferCount,
                OfferCountExpr = RemapNumExpr(sp.OfferCountExpr, mapId, scrubNames),
                SourceKind = sp.SourceKind,
                CardId = sp.CardId > 0 ? mapId(sp.CardId) : 0,
                CardName = scrubNames ? "" : sp.CardName,
                IsCrest = sp.IsCrest,
                CrestDef = sp.CrestDef,
                IsExactCopy = sp.IsExactCopy,
                AddDepartedTrait = sp.AddDepartedTrait,
                CopyFrom = RemapTargetSpec(sp.CopyFrom, mapId, scrubNames),
                ToOwner = sp.ToOwner,
                ToZone = sp.ToZone,
                Count = RemapNumExpr(sp.Count, mapId, scrubNames),
                OutSlot = sp.OutSlot,
            },
            MoveZoneNode mv => new MoveZoneNode { If = remappedIf, Target = RemapTargetSpec(mv.Target, mapId, scrubNames), ToZone = mv.ToZone, OutSlot = mv.OutSlot, IsDestroy = mv.IsDestroy },
            TransformNode tr => new TransformNode { If = remappedIf, Target = RemapTargetSpec(tr.Target, mapId, scrubNames), IntoCardId = tr.IntoCardId > 0 ? mapId(tr.IntoCardId) : 0, IntoCardName = scrubNames ? "" : tr.IntoCardName, CopySource = RemapTargetSpec(tr.CopySource, mapId, scrubNames) },
            MergeBoardNode mb => new MergeBoardNode { If = remappedIf, Partner = RemapTargetSpec(mb.Partner, mapId, scrubNames), UseSelectedMaterials = mb.UseSelectedMaterials, ResultCardId = mb.ResultCardId > 0 ? mapId(mb.ResultCardId) : 0, ResultCardName = scrubNames ? "" : mb.ResultCardName, Removal = mb.Removal, OutSlot = mb.OutSlot },
            EvolveNode ev => new EvolveNode { If = remappedIf, Target = RemapTargetSpec(ev.Target, mapId, scrubNames), IsSuperEvolve = ev.IsSuperEvolve },
            ModifyCounterNode ctr => new ModifyCounterNode { If = remappedIf, Counter = ctr.Counter, Op = ctr.Op, Delta = RemapNumExpr(ctr.Delta, mapId, scrubNames), Target = RemapTargetSpec(ctr.Target, mapId, scrubNames), Owner = ctr.Owner },
            BurialRiteNode br => new BurialRiteNode { If = remappedIf, Count = RemapNumExpr(br.Count, mapId, scrubNames), OutSlot = br.OutSlot },
            MountPilotNode mp => new MountPilotNode { If = remappedIf, Pilot = RemapTargetSpec(mp.Pilot, mapId, scrubNames), PreserveState = mp.PreserveState },
            ChangeAffiliationNode ca => new ChangeAffiliationNode { If = remappedIf, Target = RemapTargetSpec(ca.Target, mapId, scrubNames), Clan = ca.Clan, Trait = ca.Trait, FromTrait = ca.FromTrait, ReplaceTraits = ca.ReplaceTraits },
            CopyTriggeredAbilitiesNode cta => new CopyTriggeredAbilitiesNode { If = remappedIf, Donor = RemapTargetSpec(cta.Donor, mapId, scrubNames), Event = cta.Event, Steal = cta.Steal },
            DuplicateHandAdditionsNode dha => new DuplicateHandAdditionsNode { If = remappedIf, CardId = dha.CardId > 0 ? mapId(dha.CardId) : 0, CardName = scrubNames ? "" : dha.CardName, Owner = dha.Owner },
            InvokeAbilityNode inv => new InvokeAbilityNode { If = remappedIf, Target = RemapTargetSpec(inv.Target, mapId, scrubNames), Event = inv.Event },
            DamageModifierNode dm => new DamageModifierNode { If = remappedIf, Target = RemapTargetSpec(dm.Target, mapId, scrubNames), Kind = dm.Kind, SourceMask = dm.SourceMask, Amount = RemapNumExpr(dm.Amount, mapId, scrubNames), MaxIncoming = RemapNumExpr(dm.MaxIncoming, mapId, scrubNames), Charges = dm.Charges, IsReduction = dm.IsReduction, Duration = dm.Duration },
            RevealCardNode rev => new RevealCardNode { If = remappedIf, Target = RemapTargetSpec(rev.Target, mapId, scrubNames) },
            MarkVictoryCardNode mvc => new MarkVictoryCardNode { If = remappedIf, Owner = mvc.Owner },
            GrantExtraTurnNode get => new GrantExtraTurnNode { If = remappedIf, Owner = get.Owner, Count = RemapNumExpr(get.Count, mapId, scrubNames) },
            WinMatchNode wm => new WinMatchNode { If = remappedIf, Owner = wm.Owner },
            LoseThisAbilityNode => new LoseThisAbilityNode { If = remappedIf },
            ReplaceDeckNode rep => new ReplaceDeckNode { If = remappedIf, DeckName = rep.DeckName, Owner = rep.Owner },
            _ => node,
        };
    }

    private static TargetSpec RemapTargetSpec(TargetSpec s, Func<int, int> mapId, bool scrubNames)
    {
        if (s == null) return null;
        return new TargetSpec
        {
            SourceKind = s.SourceKind,
            Owner = s.Owner,
            Zone = s.Zone,
            Slot = s.Slot,
            CardId = s.CardId > 0 ? mapId(s.CardId) : 0,
            CardName = scrubNames ? "" : s.CardName,
            Where = RemapBoolExpr(s.Where, mapId, scrubNames),
            Sort = s.Sort,
            SortDescending = s.SortDescending,
            TopN = s.TopN,
            DistinctByName = s.DistinctByName,
            DuplicatesOnly = s.DuplicatesOnly,
            Mode = s.Mode,
            Count = RemapNumExpr(s.Count, mapId, scrubNames),
            History = s.History,
            IncludeLeader = s.IncludeLeader,
            OmittedFields = s.OmittedFields,
        };
    }

    private static NumExpr RemapNumExpr(NumExpr e, Func<int, int> mapId, bool scrubNames)
    {
        if (e == null) return null;
        return new NumExpr
        {
            Op = e.Op,
            Value = e.Value,
            Stat = e.Stat,
            Of = RemapTargetSpec(e.Of, mapId, scrubNames),
            Counter = e.Counter,
            Arith = e.Arith,
            Args = (e.Args ?? Array.Empty<NumExpr>()).Select(a => RemapNumExpr(a, mapId, scrubNames)).ToArray(),
            Cond = RemapBoolExpr(e.Cond, mapId, scrubNames),
            Then = RemapNumExpr(e.Then, mapId, scrubNames),
            Else = RemapNumExpr(e.Else, mapId, scrubNames),
            TakeMax = e.TakeMax,
            RollId = e.RollId,
            SplitCount = e.SplitCount,
        };
    }

    private static BoolExpr RemapBoolExpr(BoolExpr b, Func<int, int> mapId, bool scrubNames)
    {
        if (b == null) return null;
        return b switch
        {
            ConstBoolExpr => b,
            AndExpr and => new AndExpr((and.Items ?? Array.Empty<BoolExpr>()).Select(x => RemapBoolExpr(x, mapId, scrubNames)).ToArray()),
            OrExpr or => new OrExpr((or.Items ?? Array.Empty<BoolExpr>()).Select(x => RemapBoolExpr(x, mapId, scrubNames)).ToArray()),
            NotExpr not => new NotExpr(RemapBoolExpr(not.Inner, mapId, scrubNames)),
            CompareExpr cmp => new CompareExpr { Left = RemapNumExpr(cmp.Left, mapId, scrubNames), Op = cmp.Op, Right = RemapNumExpr(cmp.Right, mapId, scrubNames) },
            ExistsExpr ex => new ExistsExpr { Target = RemapTargetSpec(ex.Target, mapId, scrubNames), Op = ex.Op, Count = RemapNumExpr(ex.Count, mapId, scrubNames) },
            HasKeywordExpr hk => new HasKeywordExpr { Keyword = hk.Keyword, Of = RemapTargetSpec(hk.Of, mapId, scrubNames) },
            GainedKeywordExpr => b,
            HasAccelerateExpr ha => new HasAccelerateExpr { Of = RemapTargetSpec(ha.Of, mapId, scrubNames) },
            HasFanfareExpr hf => new HasFanfareExpr { Of = RemapTargetSpec(hf.Of, mapId, scrubNames) },
            HasStateExpr hs => new HasStateExpr { State = hs.State, Of = RemapTargetSpec(hs.Of, mapId, scrubNames) },
            HasTraitExpr ht => new HasTraitExpr { Trait = ht.Trait, Of = RemapTargetSpec(ht.Of, mapId, scrubNames) },
            HasClanExpr hc => new HasClanExpr { Clan = hc.Clan, Clans = hc.Clans, IsSelfClan = hc.IsSelfClan, Of = RemapTargetSpec(hc.Of, mapId, scrubNames) },
            DeckRuleExpr => b,
            HasKindExpr hkd => new HasKindExpr { Kind = hkd.Kind, Of = RemapTargetSpec(hkd.Of, mapId, scrubNames) },
            NotSameEntityExpr nse => new NotSameEntityExpr { ExcludeSlot = nse.ExcludeSlot, Of = RemapTargetSpec(nse.Of, mapId, scrubNames) },
            SameEntityExpr se => new SameEntityExpr { Slot = se.Slot, Of = RemapTargetSpec(se.Of, mapId, scrubNames) },
            IsPreviousExpr => b,
            HasCardNameExpr hcn => new HasCardNameExpr
            {
                CardId = hcn.CardId > 0 ? mapId(hcn.CardId) : 0,
                CardName = scrubNames ? "" : hcn.CardName,
                Of = RemapTargetSpec(hcn.Of, mapId, scrubNames),
            },
            HasPackExpr hp => new HasPackExpr { PackId = hp.PackId, Of = RemapTargetSpec(hp.Of, mapId, scrubNames) },
            SharesTraitExpr st => new SharesTraitExpr { Reference = RemapTargetSpec(st.Reference, mapId, scrubNames), Of = RemapTargetSpec(st.Of, mapId, scrubNames) },
            _ => b,
        };
    }

    private static IEnumerable<int> CollectReferencedCardIds(
        CardDef def,
        IReadOnlyDictionary<int, CardDef> allCards,
        Dictionary<string, int[]> nameToIds,
        DeckDefTable deckDefs)
    {
        var ids = new HashSet<int>();
        var seen = new HashSet<CardDef>(ReferenceEqualityComparer.Instance);
        void VisitFace(CardDef body)
        {
            if (body == null || !seen.Add(body)) return;
            foreach (var pv in body.PlayVariants ?? Array.Empty<PlayVariant>())
                if (pv.CardId > 0) ids.Add(pv.CardId);
            foreach (var ab in body.Abilities ?? Array.Empty<AbilityDef>())
                if (ab != null) WalkNodesForRefs(ab.Body, ids, allCards, nameToIds, deckDefs);
            // An alternate face can share its printed id; visiting just that id
            // silently loses e.g. cards summoned only from its Crystallize text.
            foreach (var alt in body.AccelerateDefs ?? Array.Empty<CardDef>()) VisitFace(alt);
            VisitFace(body.CrystallizeDef);
            VisitFace(body.CrestDef);
            VisitFace(body.FaithDef);
            if (body.CardId > 0 && allCards.ContainsKey(body.CardId)) ids.Add(body.CardId);
        }
        VisitFace(def);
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
                case SpawnCardNode sp when sp.SourceKind == CardSourceKind.PoolQuery:
                    // The kernel applies a runtime predicate. Its safe static
                    // superset is the local discoverable pool, not an empty list.
                    foreach (var d in allCards.Values)
                        if (!d.IsToken && d.Kind is CardKind.Follower or CardKind.Spell or CardKind.Amulet)
                            ids.Add(d.CardId);
                    break;
                case SpawnCardNode sp:
                    if (sp.CardId > 0 && allCards.ContainsKey(sp.CardId)) ids.Add(sp.CardId);
                    else if (!string.IsNullOrWhiteSpace(sp.CardName) && nameToIds.TryGetValue(sp.CardName, out var found))
                        foreach (int f in found) ids.Add(f);
                    break;
                case TransformNode tr:
                    if (tr.IntoCardId > 0 && allCards.ContainsKey(tr.IntoCardId)) ids.Add(tr.IntoCardId);
                    else if (!string.IsNullOrWhiteSpace(tr.IntoCardName) && nameToIds.TryGetValue(tr.IntoCardName, out var foundTr))
                        foreach (int f in foundTr) ids.Add(f);
                    break;
                case MergeBoardNode mb:
                    if (mb.ResultCardId > 0 && allCards.ContainsKey(mb.ResultCardId)) ids.Add(mb.ResultCardId);
                    else if (!string.IsNullOrWhiteSpace(mb.ResultCardName) && nameToIds.TryGetValue(mb.ResultCardName, out var foundMb))
                        foreach (int f in foundMb) ids.Add(f);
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
                    foreach (var opt in br.Options ?? Array.Empty<IReadOnlyList<EffectNode>>())
                        WalkNodesForRefs(opt, ids, allCards, nameToIds, deckDefs);
                    break;
                case GrantAbilityNode ga when ga.Granted != null:
                    WalkNodesForRefs(ga.Granted.Body, ids, allCards, nameToIds, deckDefs);
                    break;
                case GrantCounterAbilityNode gca when gca.Granted != null:
                    WalkNodesForRefs(gca.Granted.Body, ids, allCards, nameToIds, deckDefs);
                    break;
            }
        }
    }

    private static Dictionary<int, int> BuildBijectivePermutation(IEnumerable<int> keys, int permuteSeed)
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

    private static string ComputeCanonicalDigest(List<V9RuleOperator> ops, MatchRules rules)
    {
        var sb = new StringBuilder(1024);
        sb.Append("v9:rule-graph-v1|L=").Append(rules.LeaderInitialLife)
          .Append(";B=").Append(rules.MaxBoardSize)
          .Append(";H=").Append(rules.MaxHandSize)
          .Append(";P=").Append(rules.MaxPpCap).Append('|');
        foreach (var op in ops.OrderBy(x => x.CanonicalAstSignature, StringComparer.Ordinal).ThenBy(x => x.ActionKind))
        {
            sb.Append(op.CanonicalAstSignature).Append(':').Append(op.ActionKind).Append(':')
              .Append(op.BaseCost).Append(':').Append(op.Edges.Count).Append(';');
        }
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sb.ToString())))[..16].ToLowerInvariant();
    }
}
