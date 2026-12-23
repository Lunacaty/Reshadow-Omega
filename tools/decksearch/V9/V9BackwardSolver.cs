using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using V9Agenda = System.Collections.Generic.PriorityQueue<ShadowverseFan.DeckSearch.V9.V9BackwardTask,(int Phase,int Round,int Seq)>;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — Resumable Fair-Share Backward Solver & CEGAR Loop (Section 3.2)
//
// Zero card-name, zero CardId, zero deck-archetype hardcoding.
// Strict fog-of-war isolation: reads ONLY actor-observable state; never touches
// Players[*].Deck card order or opponent hidden hand; stops at explicit
// ObsBranch on unknown draw or ReplaceDeckNode shuffle.
// ============================================================================

public readonly record struct TaskBucketKey(
    V9TerminalMode TerminalMode,
    int DependencyDepthBucket,
    int TurnSpanBucket);

public sealed record V9SolvedActionStep(
    int StepIndex,
    int TurnOffset,
    string OperatorId,
    PlayerActionKind ActionKind,
    int SubjectEntityId,
    int SubjectCardId,
    int TargetEntityId,
    IReadOnlyList<int> MaterialEntityIds,
    IReadOnlyList<int[]> ChoiceSelections,
    string Rationale);

public sealed record V9ObsBranchPoint(
    int AfterStepIndex,
    string ObservationKind,
    string TriggeringOperatorId,
    string Detail);

public sealed record V9CegarRefinementRecord(
    int Iteration,
    string FailedPrefixSignature,
    string FailureReason,
    string AddedConstraint);

public sealed record V9SolverAccounting(
    int BackwardExpansions,
    int EngineTransitions,
    int RefinementCount,
    int VerifiedPrefixes,
    int UnresolvedBudgetCount,
    double ElapsedMs);

public sealed record V9SolveResult(
    bool Solved,
    V9TerminalMode? WinningTerminalMode,
    IReadOnlyList<V9SolvedActionStep> VerifiedPrefix,
    V9ObsBranchPoint ObservationBranch,
    IReadOnlyList<V9CegarRefinementRecord> Refinements,
    V9SolverAccounting Accounting);

public sealed class V9BackwardTask
{
    public TaskBucketKey Bucket { get; init; }
    public int Depth { get; init; }
    public int TurnSpan { get; init; }
    public List<V9SolvedActionStep> PrefixSteps { get; init; } = new();
    public SymbolicWorldState State { get; init; }
    public SymbolicWorldState ParentState { get; init; }
    public V9ObsBranchPoint PendingObsBranch { get; init; }
    public string Signature { get; init; } = "";
    public bool IsCegarRecovery { get; internal set; }
    // Same already verified steps, corrected public outstanding damage. This task
    // may EXTEND that prefix, but may never claim it satisfied the original goal.
    internal bool ResidualPrefix { get; init; }
    // Each unresolved mode combination is a charged, resumable task, not a
    // recursive fan-out hidden inside one expansion. State is pre-play.
    internal int PendingPlay { get; init; } = -1;
    internal int[][] Modes { get; init; } = Array.Empty<int[]>();
    internal int WriterRound { get; set; }
    internal int Sequence { get; set; }
}

public sealed class V9BackwardSolver : IDisposable
{
    // Only the isolated differential harness may select the slow reference.
    internal bool TextReferenceForProbe { get; init; }
    private readonly V9SearchIndex _keys = new();
    public void Dispose() => _keys.Dispose();
    private readonly V9RuleGraph _graph;
    private readonly V9SolverPrograms _programs;
    // Verification re-determinizes the root, too. Keep observed slots fixed
    // in both candidate generation and verification, never just the former.
    private readonly V9PublicHand _observerSlots;
    internal V9BackwardSolver(V9RuleGraph graph, V9PublicHand slots) : this(graph) => _observerSlots=slots;
    internal BattleState SampleForVerification(BattleState root,int actor,int seed) =>
        V9Guide.DeterminizePublicState(root,actor,seed,_observerSlots);
    private readonly Dictionary<TaskBucketKey,V9Agenda> _buckets = new();
    private readonly Dictionary<(TaskBucketKey Bucket,string Writer),int> _writerRounds=new();
    private int _sequence, _queryExpansions;
    private readonly List<TaskBucketKey> _bucketOrder = new();
    private readonly HashSet<string> _triedWriterSignatures = new(StringComparer.Ordinal);
    private readonly HashSet<string> _visitedSymbolicStates = new(StringComparer.Ordinal);
    private readonly HashSet<string> _forbiddenPrefixSignatures = new(StringComparer.Ordinal);
    private readonly List<V9CegarRefinementRecord> _refinements = new();
    private readonly List<V9BackwardTask> _unresolvedBudget = new();
    private int _roundRobinIndex;
    internal int RecoveryPromotions { get; private set; }

    public V9BackwardSolver(V9RuleGraph graph)
    {
        _graph = graph ?? throw new ArgumentNullException(nameof(graph));
        _programs=V9SolverPrograms.For(graph);
    }

    public IReadOnlyList<V9BackwardTask> UnresolvedBudgetTasks => _unresolvedBudget;

    public void Reset()
    {
        _buckets.Clear();
        _bucketOrder.Clear();
        _keys.Reset();
        _triedWriterSignatures.Clear();
        _visitedSymbolicStates.Clear();
        _forbiddenPrefixSignatures.Clear();
        _refinements.Clear();
        _unresolvedBudget.Clear();
        _roundRobinIndex = 0;
        _writerRounds.Clear();
        _sequence=_queryExpansions=0;
        RecoveryPromotions = 0;
    }

    // §3.2: retire a task because its exact goal can be verified, NOT because
    // it happened to deal more damage. Otherwise rotate the legal writers in
    // each structural bucket, breaking ties by discovery, never card number.
    internal static (int Phase,int Round,int Seq) ScoreTaskPriority(V9BackwardTask task)
    {
        var s=task.State;
        bool observe=task.PendingObsBranch!=null;
        bool witness=IsGoalSatisfied(task.Bucket.TerminalMode,s) ||
            observe && (s.SelfReplacedDeckName!=null || s.SelfHasVictoryCard || s.SelfGrantedExtraTurn);
        int phase=task.IsCegarRecovery ? 0 : witness ? 1 : observe ? 3 : 2;
        return (phase,task.WriterRound,task.Sequence);
    }

    private static string BuildCanonicalStateSignature(V9BackwardTask task)
    {
        var s = task.State;
        // Dominance is local to a solve. A discounted instance, changed fuse contents,
        // enemy ward or a remaining evolve point can change reachability.
        var entKeys = s.Entities.Select(e =>
            $"{e.Id}:{(int)e.Owner}:{e.SymmetrySignature()}:{e.AttacksThisTurn}/{e.MaxAttacksPerTurn}:"+
            $"{e.EngagedThisTurn}:{e.HasWard}:{e.HasStorm}:{e.HasRush}:{e.FuseCount}:{string.Join(",",e.FusedKinds.Order())}")
            .OrderBy(x => x, StringComparer.Ordinal);
        return $"{(int)task.Bucket.TerminalMode}|t={s.TurnOffset}/{s.CurrentPlayerTurn}|life={s.SelfLeaderLife}/{s.EnemyLeaderLife}|"+
            $"pp={s.Pp}+{s.BonusPp}/{s.MaxPp}:{s.CanActivateExtraPp}:{s.UsedExtraPpThisTurn}|evo={s.Ep}/{s.Sep}/{s.ManualEvolvedThisTurn}|"+
            $"coin={s.IsSecondPlayer}/{s.UsedEarlyExtraPp}/{s.UsedLateExtraPp}|"+
            $"progress={s.Combo}:{s.Rally}:{s.Shadow}:{s.EarthSigil}:{s.ModeBonus}:{s.SelfEffectWin}|deck={s.SelfDeckCount}/{s.EnemyDeckCount}/{s.SelfHasVictoryCard}/{s.SelfGrantedExtraTurn}|"+
            $"rep={s.SelfReplacedDeckName??""}|obs={task.PendingObsBranch?.ObservationKind??""}|{string.Join(";",entKeys)}";
    }

    private void EnqueueTask(V9BackwardTask task)
    {
        if (!(TextReferenceForProbe ? _triedWriterSignatures.Add(task.Signature) : _keys.AddWriter(task))) return;
        if (task.PendingPlay < 0 && task.PendingObsBranch == null && !IsGoalSatisfied(task.Bucket.TerminalMode, task.State))
        {
            if (!(TextReferenceForProbe ? _visitedSymbolicStates.Add(BuildCanonicalStateSignature(task)) : _keys.AddPosition(task))) return;
        }
        if (!_buckets.TryGetValue(task.Bucket, out var q))
        {
            q = new V9Agenda();
            _buckets[task.Bucket] = q;
            _bucketOrder.Add(task.Bucket);
        }
        var writer = task.PendingPlay>=0 ? $"prompt:{task.PendingPlay}"
            : task.PrefixSteps.Count>0 ? task.PrefixSteps[^1].OperatorId : "root";
        var key=(task.Bucket,writer);
        task.WriterRound = _writerRounds.GetValueOrDefault(key);
        _writerRounds[key]=task.WriterRound+1;
        task.Sequence=_sequence++;
        q.Enqueue(task, ScoreTaskPriority(task));
    }

    private V9BackwardTask DequeueFairRoundRobin()
    {
        if (_bucketOrder.Count == 0) return null;
        int count = _bucketOrder.Count;
        for (int i = 0; i < count; i++)
        {
            int idx = (_roundRobinIndex + i) % count;
            var key = _bucketOrder[idx];
            if (_buckets.TryGetValue(key, out var q) && q.Count > 0)
            {
                _roundRobinIndex = (idx + 1) % count;
                return q.Dequeue();
            }
        }
        return null;
    }

    public V9SolveResult Solve(
        MatchRunner runner,
        int actor,
        int expansionBudget = 600,
        int maxTurnSpan = 1,
        bool resumeExistingQueue = false,
        bool simulateActiveOpponent = true,
        int minTurnSpan = 0,
        int verifySeed = 0)
    {
        ArgumentNullException.ThrowIfNull(runner);
        var sw = Stopwatch.StartNew();
        int backwardExpansions = 0;
        int engineTransitions = 0;
        int verifiedPrefixes = 0;

        if (!resumeExistingQueue)
        {
            Reset();
            var rootSym = SymbolicWorldState.FromObservableState(runner.State, actor, _graph);
            SeedSharedFrontier(rootSym);
        }
        else
        {
            foreach (var t in _unresolvedBudget)
            {
                if (_buckets.TryGetValue(t.Bucket, out var q))
                    q.Enqueue(t, ScoreTaskPriority(t));
            }
            _unresolvedBudget.Clear();
        }

        while (backwardExpansions < expansionBudget)
        {
            var task = DequeueFairRoundRobin();
            if (task == null) break;
            backwardExpansions++;
            _queryExpansions++;

            string prefixSig = TextReferenceForProbe || _forbiddenPrefixSignatures.Count != 0
                ? BuildPrefixSignature(task.PrefixSteps) : null;
            if (prefixSig != null && _forbiddenPrefixSignatures.Contains(prefixSig) && !task.ResidualPrefix) continue;

            bool meetsSpan = task.TurnSpan >= minTurnSpan;
            bool isGoal = meetsSpan && IsGoalSatisfied(task.Bucket.TerminalMode, task.State);
            // Treat an ObsBranch as a solved goal ONLY after a real deck-transforming, victory-card,
            // or extra-turn setup (NEVER accept [EndTurn, RandomDraw] as solved!).
            bool isMeaningfulObsBranch = meetsSpan
                && task.PendingObsBranch != null
                && (task.State.SelfReplacedDeckName != null || task.State.SelfHasVictoryCard || task.State.SelfGrantedExtraTurn);
            if (isGoal || isMeaningfulObsBranch)
            {
                if (task.PrefixSteps.Count > 0)
                {
                    int callSeed = verifySeed != 0
                        ? unchecked(verifySeed ^ (_queryExpansions * 7919) ^ (task.PrefixSteps.Count * 131))
                        : unchecked((runner.State.PlayerTurnNumber(actor) * 265443576) ^ (actor * 997) ^ (_queryExpansions * 7919) ^ 0x517CC1B7);
                    int residual=0;
                    if (VerifyPrefixInEngine(
                        runner,
                        actor,
                        task.PrefixSteps,
                        task.Bucket.TerminalMode,
                        !isGoal && isMeaningfulObsBranch,
                        simulateActiveOpponent,
                        callSeed,
                        ref engineTransitions,
                        out int verifiedLen,
                        out var failReason,
                        out var addedConstraint,
                        task.PendingObsBranch?.ObservationKind, left=>residual=left))
                    {
                        verifiedPrefixes++;
                        sw.Stop();
                        IReadOnlyList<V9SolvedActionStep> finalSteps = verifiedLen > 0 && verifiedLen < task.PrefixSteps.Count
                            ? task.PrefixSteps.Take(verifiedLen).ToList()
                            : task.PrefixSteps;
                        return new V9SolveResult(
                            Solved: true,
                            WinningTerminalMode: task.Bucket.TerminalMode,
                            VerifiedPrefix: finalSteps,
                            ObservationBranch: !isGoal ? task.PendingObsBranch : null,
                            Refinements: _refinements.ToArray(),
                            Accounting: new V9SolverAccounting(
                                backwardExpansions,
                                engineTransitions,
                                _refinements.Count,
                                verifiedPrefixes,
                                CountQueuedTasks(),
                                sw.Elapsed.TotalMilliseconds));
                    }
                    else
                    {
                    prefixSig ??= BuildPrefixSignature(task.PrefixSteps);
                    _forbiddenPrefixSignatures.Add(prefixSig);
                        _refinements.Add(new V9CegarRefinementRecord(
                            _refinements.Count + 1,
                            prefixSig,
                            failReason,
                            addedConstraint));
                        if (residual>0 && task.PendingObsBranch==null && _refinements.Count<=16)
                        {
                            // The engine really executed every proposed action but a
                            // visible defense or damage cap left life. Keep all symbolic
                            // resource costs, add the witnessed deficit, and ask for the
                            // next action. Never import any card or state from the rollout.
                            var corrected=task.State.Clone();
                            corrected.EnemyLeaderLife=residual;
                            EnqueueTask(new V9BackwardTask {
                                Bucket=task.Bucket, TurnSpan=task.TurnSpan, Depth=task.Depth,
                                PrefixSteps=task.PrefixSteps, State=corrected,
                                Signature=TextReferenceForProbe ? $"residual:{task.Signature}:{residual}" : "",
                                IsCegarRecovery=true, ResidualPrefix=true
                            });
                        }
                        InjectCounterexampleRecoveryTasks(task, failReason);
                    }
                }
                continue;
            }
            // Stop expanding non-terminal hidden-draw branches that have no deck-replace / victory / extra-turn setup
            if (task.PendingObsBranch != null || task.State.EnemyLeaderLife <= 0 || task.State.SelfEffectWin || task.State.SelfLeaderLife <= 0)
                continue;

            ExpandTaskSuccessors(task, maxTurnSpan);
        }

        // Reading the frontier at a budget boundary is not a scheduling turn.
        int savedIndex=_roundRobinIndex;
        while (DequeueFairRoundRobin() is { } rem)
            _unresolvedBudget.Add(rem);
        _roundRobinIndex=savedIndex;

        sw.Stop();
        return new V9SolveResult(
            Solved: false,
            WinningTerminalMode: null,
            VerifiedPrefix: Array.Empty<V9SolvedActionStep>(),
            ObservationBranch: null,
            Refinements: _refinements.ToArray(),
            Accounting: new V9SolverAccounting(
                backwardExpansions,
                engineTransitions,
                _refinements.Count,
                verifiedPrefixes,
                _unresolvedBudget.Count,
                sw.Elapsed.TotalMilliseconds));
    }

    private int CountQueuedTasks() => _buckets.Values.Sum(q => q.Count);

    // An unresolved public prefix has the same feasible successors for every
    // win condition. It used to occupy one identical queue per terminal writer
    // in the *entire card pool*, even if not a single such writer was in play.
    // Share the prefix; split on the actual rule transition. The end-turn
    // successor is generated normally, not seeded a second time at fake depth.
    private void SeedSharedFrontier(SymbolicWorldState root)
    {
        EnqueueTask(new V9BackwardTask {
            Bucket = new TaskBucketKey(root.SelfHasVictoryCard ? V9TerminalMode.VictoryCardDeckOut
                : V9TerminalMode.EnemyLeaderZero, 1, 0),
            State = root, Signature = "seed:public"
        });
    }

    internal static V9TerminalMode RouteTerminalBucket(SymbolicWorldState before,
        SymbolicWorldState after,V9TerminalMode route)
    {
        if (after.SelfEffectWin) return V9TerminalMode.DirectEffectWin;
        if (after.EnemyLeaderLife<=0) return V9TerminalMode.EnemyLeaderZero;
        if (after.SelfHasVictoryCard && (!before.SelfHasVictoryCard || after.SelfDeckCount<0))
            return V9TerminalMode.VictoryCardDeckOut;
        if (after.EnemyDeckCount<before.EnemyDeckCount) return V9TerminalMode.OpponentDeckOut;
        return route;
    }

    private static bool IsGoalSatisfied(V9TerminalMode mode, SymbolicWorldState s) => mode switch
    {
        V9TerminalMode.EnemyLeaderZero => s.EnemyLeaderLife <= 0,
        V9TerminalMode.DirectEffectWin => s.SelfEffectWin,
        // BattleState.DrawCards checks deck-out *before* removing each card.
        V9TerminalMode.VictoryCardDeckOut => s.SelfHasVictoryCard && s.SelfDeckCount < 0,
        V9TerminalMode.OpponentDeckOut => s.EnemyDeckCount < 0,
        _ => false,
    };

    private void InjectCounterexampleRecoveryTasks(V9BackwardTask failedTask, string failReason)
    {
        // The parent, its writer signatures AND the generated successor states
        // have already been visited. Re-enqueuing the parent just burns a step.
        // Promote an actual as-yet untested sibling at the nearest divergence.
        if (_refinements.Count > 16) return;
        var failed = failedTask.PrefixSteps;
        if (failed.Count == 0) return;
        V9BackwardTask next = null;
        V9Agenda owner = null;
        int bestCommon = -1;
        (int blocked,(int,int,int) priority) bestCost = default;
        foreach (var queue in _buckets.Values)
        foreach (var (t, cost) in queue.UnorderedItems)
        {
            if (t.IsCegarRecovery || t.Bucket.TerminalMode != failedTask.Bucket.TerminalMode
                || t.PrefixSteps.Count == 0 || t.PrefixSteps.Count > failed.Count) continue;
            int depth = t.PrefixSteps.Count - 1;
            if (depth < bestCommon || ReferenceEquals(t.PrefixSteps[depth], failed[depth])) continue;
            bool sibling = true;
            for (int k = 0; k < depth; k++)
                if (!ReferenceEquals(t.PrefixSteps[k], failed[k])) { sibling = false; break; }
            if (!sibling || _forbiddenPrefixSignatures.Contains(BuildPrefixSignature(t.PrefixSteps))) continue;
            var s=t.State;
            bool blocked = failReason.Contains("pp",StringComparison.OrdinalIgnoreCase) ? s.TotalAvailablePp==0
                : failReason.Contains("ward",StringComparison.OrdinalIgnoreCase) ? s.EnemyWardCount>0
                : failReason.Contains("board_full",StringComparison.OrdinalIgnoreCase) && s.BoardCount(ZoneScope.Self)>=s.Rules.MaxBoardSize;
            var rank=(blocked ? 1:0,cost);
            if (depth == bestCommon && rank.CompareTo(bestCost)>=0) continue;
            next=t; owner=queue; bestCommon=depth; bestCost=rank;
        }
        if (next == null || !owner.Remove(next, out _, out _)) return;
        next.IsCegarRecovery = true;
        owner.Enqueue(next, ScoreTaskPriority(next));
        _roundRobinIndex = _bucketOrder.IndexOf(next.Bucket);
        RecoveryPromotions++;
    }

    private void ExpandTaskSuccessors(V9BackwardTask task, int maxTurnSpan)
    {
        var s = task.State;
        // No arbitrary ten-step cut. Expansion budget, symbolic dominance and
        // resumable pending tasks are the limits, not sequence length.

        var candidates = new List<(V9SolvedActionStep Step, SymbolicWorldState NextState, V9ObsBranchPoint Obs)>();

        bool ordinary = task.PendingPlay < 0;
        if (ordinary && s.CanActivateExtraPp && !s.UsedExtraPpThisTurn && _programs.Core("core:use_extra_pp") is { } extraOp)
        {
            if (V9SymbolicConstraints.ValidateActionPreconditions(s, extraOp, null, null, out _))
            {
                var ns = s.Clone();
                ns.BonusPp += 1;
                ns.UsedExtraPpThisTurn = true;
                ns.CanActivateExtraPp = false;
                if (ns.CurrentPlayerTurn <= ns.Rules.ExtraPpEarlyPhaseLastTurn) ns.UsedEarlyExtraPp = true;
                else ns.UsedLateExtraPp = true;
                var step = new V9SolvedActionStep(task.PrefixSteps.Count, s.TurnOffset, extraOp.OperatorId,
                    PlayerActionKind.UseExtraPp, -1, -1, -1, Array.Empty<int>(), Array.Empty<int[]>(), "activate_extra_pp");
                candidates.Add((step, ns, null));
            }
        }

        var attackLeaderOp = _programs.Core("core:attack_leader");
        var attackFollowerOp = _programs.Core("core:attack_follower");
        var seenAttackerSigs = new HashSet<string>(StringComparer.Ordinal);
        foreach (var atk in s.Entities.Where(e => ordinary && e.Owner == ZoneScope.Self && e.Zone == ZoneRef.Board && e.Kind == CardKind.Follower
            && (e.CanAttackLeader || e.CanAttackFollower) && e.AttacksThisTurn < e.MaxAttacksPerTurn && e.Attack > 0))
        {
            if (!seenAttackerSigs.Add(atk.SymmetrySignature())) continue;
            if (atk.CanAttackLeader && attackLeaderOp != null && V9SymbolicConstraints.ValidateActionPreconditions(s, attackLeaderOp, atk, null, out _))
            {
                var ns = s.Clone();
                var natk = ns.Entities.First(x => x.Id == atk.Id);
                natk.AttacksThisTurn++;
                if (natk.AttacksThisTurn >= natk.MaxAttacksPerTurn)
                {
                    natk.CanAttackLeader = false;
                    natk.CanAttackFollower = false;
                }
                ns.EnemyLeaderLife -= Math.Max(0, natk.Attack);
                var step = new V9SolvedActionStep(task.PrefixSteps.Count, s.TurnOffset, attackLeaderOp.OperatorId,
                    PlayerActionKind.Attack, atk.Id.EntityId, atk.CardId, -1, Array.Empty<int>(), Array.Empty<int[]>(),
                    $"attack_leader_dmg={atk.Attack}");
                candidates.Add((step, ns, null));
            }
            if (atk.CanAttackFollower && attackFollowerOp != null)
            {
                bool hasEnemyWard = s.EnemyWardCount > 0;
                foreach (var def in s.Entities.Where(e => e.Owner == ZoneScope.Opponent && e.Zone == ZoneRef.Board && e.Kind == CardKind.Follower))
                {
                    if (hasEnemyWard && !def.HasWard) continue;
                    if (!V9SymbolicConstraints.ValidateActionPreconditions(s, attackFollowerOp, atk, null, out _)) continue;
                    var ns = s.Clone();
                    var natk = ns.Entities.First(x => x.Id == atk.Id);
                    var ndef = ns.Entities.First(x => x.Id == def.Id);
                    natk.AttacksThisTurn++;
                    if (natk.AttacksThisTurn >= natk.MaxAttacksPerTurn)
                    {
                        natk.CanAttackLeader = false;
                        natk.CanAttackFollower = false;
                    }
                    int atkDmg = Math.Max(0, natk.Attack);
                    int defDmg = Math.Max(0, ndef.Attack);
                    ndef.Life -= atkDmg;
                    if (!natk.IsSuperEvolved) natk.Life -= defDmg;
                    if (ndef.Life <= 0)
                    {
                        RemoveAndNotify(ns, ndef);
                        if (natk.IsSuperEvolved) ns.EnemyLeaderLife -= ns.Rules.SuperEvolveOverflowDamage;
                    }
                    if (natk.Life <= 0) RemoveAndNotify(ns, natk);

                    var step = new V9SolvedActionStep(task.PrefixSteps.Count, s.TurnOffset, attackFollowerOp.OperatorId,
                        PlayerActionKind.Attack, atk.Id.EntityId, atk.CardId, def.Id.EntityId, Array.Empty<int>(), Array.Empty<int[]>(),
                        def.HasWard ? "clear_ward_blocker" : "trade_follower");
                    candidates.Add((step, ns, null));
                }
            }
        }

        if (ordinary && !s.ManualEvolvedThisTurn && (s.Ep > 0 || s.Sep > 0))
        {
            var sepOp = _programs.Core("core:super_evolve");
            var epOp = _programs.Core("core:evolve");
            foreach (var flw in s.Entities.Where(e => e.Owner == ZoneScope.Self && e.Zone == ZoneRef.Board && !e.IsEvolved && e.Kind == CardKind.Follower))
            {
                var cdef = _graph.CompiledCards.GetValueOrDefault(flw.CardId);
                for (int modeIdx = 0; modeIdx < 2; modeIdx++)
                {
                    bool useSep = modeIdx == 0;
                    var evoOp = useSep ? sepOp : epOp;
                    if (evoOp == null || !V9SymbolicConstraints.ValidateActionPreconditions(s, evoOp, flw, null, out _)) continue;
                    var ns = s.Clone();
                    var nflw = ns.Entities.First(x => x.Id == flw.Id);
                    ns.ManualEvolvedThisTurn = true;
                    if (useSep) ns.Sep--; else ns.Ep--;
                    nflw.IsEvolved = true;
                    if (useSep) nflw.IsSuperEvolved = true;
                    var (da, dl) = ns.Rules.EvolutionDelta(cdef, useSep);
                    nflw.Attack += da;
                    nflw.Life += dl;
                    // Manual evolve grants Rush (CanAttackFollower), NEVER illegal Storm to summoning-sick followers!
                    nflw.CanAttackFollower = true;
                    var step = new V9SolvedActionStep(task.PrefixSteps.Count, s.TurnOffset, evoOp.OperatorId,
                        useSep ? PlayerActionKind.SuperEvolve : PlayerActionKind.Evolve, flw.Id.EntityId, flw.CardId, -1,
                        Array.Empty<int>(), Array.Empty<int[]>(), useSep ? "super_evolve_tempo" : "evolve_tempo");
                    candidates.Add((step, ns, null));
                }
            }
        }

        var handEntities = s.Entities.Where(e => e.Owner == ZoneScope.Self && e.Zone == ZoneRef.Hand).ToList();
        var seenFuseBases = new HashSet<string>(StringComparer.Ordinal);
        foreach (var baseEnt in handEntities.Where(_ => ordinary))
        {
            if (baseEnt.FusedThisTurn) continue;
            if (!seenFuseBases.Add(baseEnt.SymmetrySignature())) continue;
            if (!_graph.OperatorsByCardId.TryGetValue(baseEnt.CardId, out var cardOps)) continue;
            var fuseOp = cardOps.FirstOrDefault(o => o.ActionKind == PlayerActionKind.FuseCards);
            if (fuseOp == null) continue;

            var eligibleMats = handEntities.Where(m => m.Id != baseEnt.Id && MatchesMaterialFilter(m, fuseOp.FuseMaterialFilter)).ToList();
            if (eligibleMats.Count == 0) continue;

            var materialSets = new List<List<SymbolicEntityState>>();
            if (fuseOp.FuseBranches.Count > 0)
            {
                foreach (var br in fuseOp.FuseBranches)
                {
                    var sets = V9SymbolicConstraints.SelectKnapsackFusionMaterialSets(
                        baseEnt, eligibleMats, br.MinFuseCost, br.MinFuseCount, br.MinFuseKinds, maxSets: 4);
                    materialSets.AddRange(sets);
                }
            }
            if (materialSets.Count == 0)
                materialSets.Add(new List<SymbolicEntityState> { eligibleMats[0] });

            foreach (var matSet in materialSets)
            {
                if (!V9SymbolicConstraints.ValidateActionPreconditions(s, fuseOp, baseEnt, matSet, out _)) continue;
                var matDefs = matSet.Select(m => _graph.CompiledCards.GetValueOrDefault(m.CardId)).Where(d => d != null).ToList();
                var baseDef = _graph.CompiledCards.GetValueOrDefault(baseEnt.CardId);
                int predictedId = _graph.PredictFuseProductCardId(baseDef, baseEnt.FuseCount, baseEnt.FuseCost, baseEnt.FusedKinds, matDefs, matSet.Sum(m => m.MaterialCost));

                var ns = s.Clone();
                var nbase = ns.Entities.First(x => x.Id == baseEnt.Id);
                nbase.FusedThisTurn = true;
                nbase.FuseCount += matSet.Count;
                foreach (var m in matSet)
                {
                    nbase.FuseCost += m.MaterialCost;
                    nbase.FusedKinds.Add(m.CardId);
                    ns.Entities.RemoveAll(x => x.Id == m.Id);
                }
                if (predictedId > 0 && predictedId != nbase.CardId && _graph.CompiledCards.TryGetValue(predictedId, out var prodDef))
                {
                    var prodOp = _graph.OperatorsByCardId.GetValueOrDefault(predictedId)?.FirstOrDefault(o => o.ActionKind == PlayerActionKind.PlayCard && !o.IsAlternateForm);
                    var transformed = nbase.TransformInto(prodDef, prodOp?.EnhanceTiers);
                    ns.Entities.Remove(nbase);
                    ns.Entities.Add(transformed);
                }

                var matIds = matSet.Select(m => m.Id.EntityId).ToArray();
                var step = new V9SolvedActionStep(task.PrefixSteps.Count, s.TurnOffset, fuseOp.OperatorId,
                    PlayerActionKind.FuseCards, baseEnt.Id.EntityId, baseEnt.CardId, -1, matIds, Array.Empty<int[]>(),
                    $"fuse_product={predictedId}");
                candidates.Add((step, ns, null));
            }
        }

        foreach(var item in s.Entities)
        {
            if(item.Zone!=ZoneRef.Board || item.Owner!=ZoneScope.Self || item.EngagedThisTurn ||
               (!ordinary && item.Id.EntityId!=task.PendingPlay)) continue;
            var activate=_programs.Activation(item);
            if(activate==null || !V9SymbolicConstraints.ValidateActionPreconditions(s,activate,item,null,out _))
                continue;
            int cost=V9SolverPrograms.Fee(activate);
            var ns=s.Clone();
            DeductSymbolicPp(ns,cost);
            var host=ns.Entities.First(e=>e.Id==item.Id);
            host.EngagedThisTurn=true;
            // Activation is not card play: no combo, spellboost, hand payment,
            // or second copy of this entity. Let the actual effect move it.
            int target=-1;
            V9ObsBranchPoint observation=null;
            var choices=new List<int[]>();
            SimulateCompiledOperatorEffects(ns,activate,host,s.Combo,cost,task.PrefixSteps.Count,
                ref target,choices,ref observation,task.Modes,out var requested);
            if(requested!=null)
            {
                foreach(var pick in requested)
                    EnqueueTask(new V9BackwardTask{
                        Bucket=task.Bucket,TurnSpan=task.TurnSpan,Depth=task.Depth+1,
                        PrefixSteps=task.PrefixSteps,State=s,PendingPlay=item.Id.EntityId,
                        ResidualPrefix=task.ResidualPrefix,Modes=task.Modes.Append(pick).ToArray(),
                        Signature=TextReferenceForProbe?$"{task.Signature}/activate:{item.Id}:{string.Join(",",pick)}":""
                    });
                continue;
            }
            var step=new V9SolvedActionStep(task.PrefixSteps.Count,s.TurnOffset,activate.OperatorId,
                PlayerActionKind.EngageAmulet,item.Id.EntityId,item.CardId,target,Array.Empty<int>(),choices,
                $"activation_cost={cost}");
            candidates.Add((step,ns,observation));
        }

        var seenHandPlaySigs = new HashSet<string>(StringComparer.Ordinal);
        foreach (var card in handEntities)
        {
            if (!ordinary && task.PendingPlay != card.Id.EntityId) continue;
            if (!seenHandPlaySigs.Add(card.SymmetrySignature())) continue;
            if (!_graph.OperatorsByCardId.TryGetValue(card.CardId, out var cardOps)) continue;
            var playOp = cardOps.FirstOrDefault(o => o.ActionKind == PlayerActionKind.PlayCard && !o.IsAlternateForm);
            if (playOp == null) continue;
            if (!V9SymbolicConstraints.ValidateActionPreconditions(s, playOp, card, null, out _)) continue;

            var ns = s.Clone();
            int paidPp = V9SymbolicConstraints.ComputeEffectivePlayPpCost(ns, card);
            int comboBefore = ns.Combo;
            DeductSymbolicPp(ns, paidPp);
            ns.Combo++;
            ns.Entities.RemoveAll(x => x.Id == card.Id);

            if (card.Kind is CardKind.Follower or CardKind.Amulet)
            {
                var onBoard = card.Clone();
                onBoard.Zone = ZoneRef.Board;
                onBoard.CanAttackFollower = card.Kind == CardKind.Follower && (card.HasStorm || card.HasRush);
                onBoard.CanAttackLeader = card.Kind == CardKind.Follower && card.HasStorm;
                ns.Entities.Add(onBoard);
                if (card.Kind == CardKind.Follower) ns.Rally++;
            }
            else if (card.Kind == CardKind.Spell)
            {
                ns.Shadow++;
                foreach (var h in ns.Entities) ApplySpellboost(h,1);
            }

            V9ObsBranchPoint obsBranch = null;
            int targetEntityId = -1;
            var choiceSelections = new List<int[]>();
            SimulateCompiledOperatorEffects(ns, playOp, card, comboBefore, paidPp, task.PrefixSteps.Count,
                ref targetEntityId, choiceSelections, ref obsBranch, task.Modes, out var requestedModes);
            if (requestedModes != null)
            {
                foreach (var modes in requestedModes)
                {
                    var stack = task.Modes.Append(modes).ToArray();
                    EnqueueTask(new V9BackwardTask {
                        Bucket = task.Bucket, TurnSpan = task.TurnSpan, Depth = task.Depth + 1,
                        PrefixSteps = task.PrefixSteps, State = s, PendingPlay = card.Id.EntityId, ResidualPrefix=task.ResidualPrefix,
                        Modes = stack, Signature = TextReferenceForProbe ? $"{task.Signature}/mode:{card.Id}:{string.Join(",", modes)}" : ""
                    });
                }
                continue;
            }

            if (ns.SelfReplacedDeckName != null && s.SelfReplacedDeckName == null && obsBranch == null)
            {
                bool hasAffordableDeckDraw = ns.Entities.Any(h =>
                    h.Owner == ZoneScope.Self && h.Zone == ZoneRef.Hand
                    && _graph.OperatorsByCardId.TryGetValue(h.CardId, out var hops)
                    && hops.Any(ho => ho.ActionKind == PlayerActionKind.PlayCard && !ho.IsAlternateForm
                        && ho.Uncertainty.IsHiddenDraw
                        && V9SymbolicConstraints.ValidateActionPreconditions(ns, ho, h, null, out _)));
                if (!hasAffordableDeckDraw)
                {
                    obsBranch = new V9ObsBranchPoint(task.PrefixSteps.Count, "deck_replace_shuffle", playOp.OperatorId, $"deck={ns.SelfReplacedDeckName}");
                }
            }



            var step = new V9SolvedActionStep(task.PrefixSteps.Count, s.TurnOffset, playOp.OperatorId,
                PlayerActionKind.PlayCard, card.Id.EntityId, card.CardId, targetEntityId,
                Array.Empty<int>(), choiceSelections, $"play_cost={paidPp}");
            candidates.Add((step, ns, obsBranch));
        }

        if (ordinary && s.TurnOffset < maxTurnSpan && _programs.Core("core:end_turn") is { } endOp)
        {
            var ns = s.Clone();
            V9SymbolicConstraints.AdvanceAcrossOwnTurnBoundary(ns);
            var step = new V9SolvedActionStep(task.PrefixSteps.Count, s.TurnOffset, endOp.OperatorId,
                PlayerActionKind.EndTurn, -1, -1, -1, Array.Empty<int>(), Array.Empty<int[]>(), "end_turn_carry");
            candidates.Add((step, ns, null));
        }

        foreach (var cand in candidates)
        {
            var nextSteps = new List<V9SolvedActionStep>(task.PrefixSteps.Count + 1);
            nextSteps.AddRange(task.PrefixSteps);
            nextSteps.Add(cand.Step);
            int nextSpan = cand.NextState.TurnOffset;
            int depthBucket = Math.Min(4, (nextSteps.Count + 1) / 2);
            var mode=RouteTerminalBucket(s,cand.NextState,task.Bucket.TerminalMode);
            var bucket = new TaskBucketKey(mode, depthBucket, nextSpan);
            EnqueueTask(new V9BackwardTask
            {
                Bucket = bucket,
                Depth = task.Depth + 1,
                TurnSpan = nextSpan,
                PrefixSteps = nextSteps,
                State = cand.NextState,
                ParentState = TextReferenceForProbe ? s.Clone() : null,
                PendingObsBranch = cand.Obs,
                Signature = TextReferenceForProbe ? $"{mode}|t={nextSpan}|{BuildPrefixSignature(nextSteps)}" : "",
            });
        }
    }

    // These rules are printed in the engine program, not tactical advice.
    // Bind to each *living* hand instance and update both the payable price
    // and the stored price used for fusion. A card just bounced was not a
    // listener at the instant it left the board.
    private static void ApplySelfPrice(SymbolicEntityState card, int delta)
    {
        if (delta==0 || card.HandPriceSuppressed) return;
        int before=card.MaterialCost;
        int after=Math.Max(0,before+delta);
        card.StoredCost=after;
        card.EffectiveCost=Math.Max(0,card.EffectiveCost+(after-before));
    }
    private void RemoveAndNotify(SymbolicWorldState state, SymbolicEntityState left)
    {
        if (!state.Entities.Remove(left) || left.Zone!=ZoneRef.Board) return;
        foreach(var h in state.Entities)
        {
            if(h.Zone!=ZoneRef.Hand || h.Owner!=ZoneScope.Self || _programs.Leave(h.CardId) is not { } rules) continue;
            foreach(var rule in rules)
                if((rule.Side==ZoneScope.Any || rule.Side==left.Owner) && (rule.Kind==null || rule.Kind==left.Kind))
                    ApplySelfPrice(h,rule.Delta);
        }
    }
    private void ApplySpellboost(SymbolicEntityState card,int count)
    {
        if (card.Owner!=ZoneScope.Self || card.Zone!=ZoneRef.Hand || count<=0 || !_programs.Receives(card.CardId))return;
        card.Spellboost+=count;
        ApplySelfPrice(card,_programs.BoostPrice(card.CardId)*count);
    }

    private void SimulateCompiledOperatorEffects(
        SymbolicWorldState ns,
        V9RuleOperator op,
        SymbolicEntityState sourceCard,
        int comboBeforePlay,
        int paidPp,
        int stepIdx,
        ref int targetEntityId,
        List<int[]> choiceSelections,
        ref V9ObsBranchPoint obsBranch, int[][] modes, out List<int[]> requestedModes)
    {
        int modeAt = 0;
        List<int[]> request = null;
        var selectedTargets = new List<SymbolicEntityState>();
        var createdEntities = new List<SymbolicEntityState>();
        int localTargetEntityId = targetEntityId;
        var localObsBranch = obsBranch;

        void EvalNodes(IReadOnlyList<EffectNode> nodes)
        {
            if (nodes == null) return;
            foreach (var node in nodes)
            {
                if (request != null) return;
                if (node == null) continue;
                if (node.If != null && !EvalSymbolicBool(node.If, ns, sourceCard, selectedTargets, createdEntities, paidPp))
                    continue;

                switch (node)
                {
                    case SelectTargetNode st:
                    {
                        var resolved = ResolveSymbolicTargets(st.Target, ns, sourceCard, selectedTargets, createdEntities);
                        if (st.Target?.Mode == SelectMode.Choose)
                        {
                            if (op.ActionKind==PlayerActionKind.EngageAmulet &&
                                st.Target.Count is null or {Op:NumOp.Const,Value:1})
                            {
                                var available=resolved.Select(e=>e.Id.EntityId).Distinct().ToList();
                                if(st.Target.IncludeLeader && st.Target.Owner!=ZoneScope.Self && ns.EnemyLeaderEntityId>0)
                                    available.Add(ns.EnemyLeaderEntityId);
                                if(available.Count>1)
                                {
                                    if(modeAt>=modes.Length)
                                    {
                                        request=available.Select(id=>new[]{id}).ToList();
                                        return;
                                    }
                                    int[] chosen=modes[modeAt++];
                                    if(chosen.Length!=1 || !available.Contains(chosen[0]))
                                        throw new InvalidOperationException("Activation target no longer bound");
                                    if(!st.AppendToSlot) selectedTargets.Clear();
                                    if(localTargetEntityId<0) localTargetEntityId=chosen[0];
                                    var chosenObject=resolved.FirstOrDefault(e=>e.Id.EntityId==chosen[0]);
                                    if(chosenObject!=null) selectedTargets.Add(chosenObject);
                                    choiceSelections.Add(chosen);
                                    break;
                                }
                            }
                            if (st.Target.IncludeLeader && st.Target.Owner != ZoneScope.Self && ns.EnemyLeaderEntityId > 0)
                            {
                                if (!st.AppendToSlot) selectedTargets.Clear();
                                if (localTargetEntityId < 0) localTargetEntityId = ns.EnemyLeaderEntityId;
                                choiceSelections.Add(new[] { ns.EnemyLeaderEntityId });
                            }
                            else if (resolved.Count > 0)
                            {
                                var chosen = resolved[0];
                                if (!st.AppendToSlot) selectedTargets.Clear();
                                selectedTargets.Add(chosen);
                                if (localTargetEntityId < 0) localTargetEntityId = chosen.Id.EntityId;
                                choiceSelections.Add(new[] { chosen.Id.EntityId });
                            }
                        }
                        else if (!st.AppendToSlot)
                        {
                            selectedTargets.Clear();
                            selectedTargets.AddRange(resolved);
                        }
                        break;
                    }
                    case DealDamageNode dmg:
                    {
                        int amt = EvalSymbolicNum(dmg.Amount, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                        bool hitsEnemyLeader = dmg.Target == null
                            || (dmg.Target.Owner != ZoneScope.Self && (dmg.Target.Zone == ZoneRef.Leader || dmg.Target.IncludeLeader))
                            || (dmg.Target.SourceKind == TargetSourceKind.Slot && dmg.Target.Slot == TargetSpec.SlotSelected
                                && selectedTargets.Count == 0 && localTargetEntityId == ns.EnemyLeaderEntityId && ns.EnemyLeaderEntityId > 0);
                        if (hitsEnemyLeader)
                        {
                            if (dmg.Target?.Mode == SelectMode.Choose && ns.EnemyLeaderEntityId > 0)
                            {
                                if (localTargetEntityId < 0) localTargetEntityId = ns.EnemyLeaderEntityId;
                                choiceSelections.Add(new[] { ns.EnemyLeaderEntityId });
                            }
                            ns.EnemyLeaderLife -= Math.Max(0, amt);
                        }
                        else
                        {
                            var targets = ResolveSymbolicTargets(dmg.Target, ns, sourceCard, selectedTargets, createdEntities);
                            if (dmg.Target?.Mode == SelectMode.Choose && targets.Count > 0)
                            {
                                var chosen = targets[0];
                                choiceSelections.Add(new[] { chosen.Id.EntityId });
                                targets = new List<SymbolicEntityState> { chosen };
                            }
                            foreach (var t in targets)
                            {
                                t.Life -= Math.Max(0, amt);
                                if (t.Life <= 0) RemoveAndNotify(ns, t);
                            }
                        }
                        break;
                    }
                    case RestoreLifeNode heal:
                    {
                        int amt = heal.FullRestore ? 20 : EvalSymbolicNum(heal.Amount, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                        if (heal.Target?.Owner != ZoneScope.Opponent)
                            ns.SelfLeaderLife = Math.Min(ns.Rules.LeaderMaxLife, ns.SelfLeaderLife + Math.Max(0, amt));
                        break;
                    }
                    case ModifyStatsNode mod:
                    {
                        int da = EvalSymbolicNum(mod.Attack, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                        int dl = EvalSymbolicNum(mod.Life, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                        var targets = ResolveSymbolicTargets(mod.Target, ns, sourceCard, selectedTargets, createdEntities);
                        foreach (var t in targets)
                        {
                            if (mod.Op == StatModOp.Add) { t.Attack += da; t.Life += dl; }
                            else if (mod.Op == StatModOp.Set) { if (mod.Attack != null) t.Attack = da; if (mod.Life != null) t.Life = dl; }
                        }
                        break;
                    }
                    case ModifyCounterNode mc:
                    {
                        string cname = mc.Counter.Name ?? "";
                        int val = EvalSymbolicNum(mc.Delta, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                        if (cname == "pp" && mc.Owner == ZoneScope.Self)
                        {
                            if (mc.Op == CounterOp.Fill) ns.Pp = ns.MaxPp;
                            else if (mc.Op == CounterOp.Set) ns.Pp = Math.Clamp(val, 0, ns.Rules.MaxPpCap);
                            else if (mc.Op == CounterOp.Add) ns.Pp = Math.Clamp(ns.Pp + val, 0, ns.Rules.MaxPpCap);
                        }
                        else if (cname == "max_pp" && mc.Owner == ZoneScope.Self)
                        {
                            if (mc.Op == CounterOp.Add) ns.MaxPp = Math.Clamp(ns.MaxPp + val, 0, ns.Rules.MaxPpCap);
                            else if (mc.Op == CounterOp.Set) ns.MaxPp = Math.Clamp(val, 0, ns.Rules.MaxPpCap);
                        }
                        else if (cname == "spellboost" && mc.Target!=null)
                        {
                            // A slot is not a blanket boost of the entire hand.
                            foreach(var h in ResolveSymbolicTargets(mc.Target,ns,sourceCard,selectedTargets,createdEntities))
                            {
                                int add=mc.Op switch {
                                    CounterOp.Add => val,
                                    CounterOp.Fill or CounterOp.Set => val-h.Spellboost,
                                    _ => 0
                                };
                                ApplySpellboost(h,add);
                            }
                        }
                        break;
                    }
                    case MoveZoneNode mv:
                    {
                        if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Deck)
                        {
                            int cnt = mv.Target.Count != null ? EvalSymbolicNum(mv.Target.Count, ns, sourceCard, selectedTargets, createdEntities, paidPp) : 1;
                            if (mv.Target.Owner == ZoneScope.Self)
                            {
                                ns.SelfDeckCount -= Math.Max(0, cnt);
                                localObsBranch ??= new V9ObsBranchPoint(stepIdx, "hidden_deck_draw", op.OperatorId, $"draw_count={cnt}");
                            }
                            else
                            {
                                ns.EnemyDeckCount -= Math.Max(0, cnt);
                            }
                        }
                        else if (mv.ToZone == ZoneRef.Hand && (mv.Target?.Zone == ZoneRef.Board || mv.Target?.SourceKind == TargetSourceKind.Slot))
                        {
                            var targets = ResolveSymbolicTargets(mv.Target, ns, sourceCard, selectedTargets, createdEntities);
                            if (mv.Target?.Mode == SelectMode.Choose && targets.Count > 0)
                            {
                                var chosen = targets[0];
                                choiceSelections.Add(new[] { chosen.Id.EntityId });
                                targets = new List<SymbolicEntityState> { chosen };
                            }
                            foreach (var t in targets)
                            {
                                var def = _graph.CompiledCards.GetValueOrDefault(t.CardId);
                                var bounced = t.ResetOnBounce(t.Id.EntrySerial + 1, def?.BaseCost ?? t.BaseCost, def?.BaseAttack ?? t.Attack, def?.BaseLife ?? t.Life);
                                RemoveAndNotify(ns, t);
                                if (ns.HandCount(t.Owner) < ns.Rules.MaxHandSize)
                                    ns.Entities.Add(bounced);
                            }
                        }
                        else if (mv.IsDestroy || mv.ToZone is ZoneRef.Cemetery or ZoneRef.Banished)
                        {
                            var targets = ResolveSymbolicTargets(mv.Target, ns, sourceCard, selectedTargets, createdEntities);
                            if (mv.Target?.Mode == SelectMode.Choose && targets.Count > 0)
                            {
                                var chosen = targets[0];
                                choiceSelections.Add(new[] { chosen.Id.EntityId });
                                targets = new List<SymbolicEntityState> { chosen };
                            }
                            foreach (var t in targets)
                                RemoveAndNotify(ns, t);
                        }
                        break;
                    }
                    case SpawnCardNode sp:
                    {
                        int count = Math.Max(1, EvalSymbolicNum(sp.Count, ns, sourceCard, selectedTargets, createdEntities, paidPp));
                        if (sp.SourceKind == CardSourceKind.CopyOfTarget)
                        {
                            var srcList = ResolveSymbolicTargets(sp.CopyFrom, ns, sourceCard, selectedTargets, createdEntities);
                            if (sp.CopyFrom?.Mode == SelectMode.Choose && srcList.Count > 0)
                            {
                                var chosen = srcList[0];
                                choiceSelections.Add(new[] { chosen.Id.EntityId });
                                srcList = new List<SymbolicEntityState> { chosen };
                            }
                            foreach (var srcEnt in srcList)
                            {
                                for (int k = 0; k < count; k++)
                                {
                                    if (sp.ToZone == ZoneRef.Board && ns.BoardCount(sp.ToOwner) >= ns.Rules.MaxBoardSize)
                                        break;
                                    if (sp.ToZone == ZoneRef.Hand && ns.HandCount(sp.ToOwner) >= ns.Rules.MaxHandSize)
                                        break;
                                    var copy = srcEnt.SpawnReadOnlyCopy(ns.NextSyntheticEntityId++, sp.ToZone, sp.IsExactCopy);
                                    ns.Entities.Add(copy);
                                    createdEntities.Add(copy);
                                }
                            }
                        }
                        else if (sp.CardId > 0 && _graph.CompiledCards.TryGetValue(sp.CardId, out var tokDef))
                        {
                            for (int k = 0; k < count; k++)
                            {
                                if (sp.ToZone == ZoneRef.Board && ns.BoardCount(sp.ToOwner) >= ns.Rules.MaxBoardSize)
                                    break;
                                if (sp.ToZone == ZoneRef.Hand && ns.HandCount(sp.ToOwner) >= ns.Rules.MaxHandSize)
                                    break;
                                var tokOp = _graph.OperatorsByCardId.GetValueOrDefault(tokDef.CardId)?.FirstOrDefault(o => o.ActionKind == PlayerActionKind.PlayCard && !o.IsAlternateForm);
                                var kw = tokDef.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>();
                                bool hasSt = kw.Any(x => string.Equals(x.Name, "storm", StringComparison.OrdinalIgnoreCase));
                                bool hasRu = kw.Any(x => string.Equals(x.Name, "rush", StringComparison.OrdinalIgnoreCase));
                                var spawned = new SymbolicEntityState
                                {
                                    Id = new EntityVersionId(ns.NextSyntheticEntityId++, 1, 1),
                                    CardId = tokDef.CardId,
                                    Kind = tokDef.Kind,
                                    Owner = sp.ToOwner,
                                    Zone = sp.ToZone,
                                    BaseCost = tokDef.BaseCost,
                                    EffectiveCost = tokDef.BaseCost,
                                    Attack = tokDef.BaseAttack,
                                    Life = tokDef.BaseLife,
                                    CanAttackFollower = sp.ToZone == ZoneRef.Board && tokDef.Kind == CardKind.Follower && (hasSt || hasRu),
                                    CanAttackLeader = sp.ToZone == ZoneRef.Board && tokDef.Kind == CardKind.Follower && hasSt,
                                    HasWard = kw.Any(x => string.Equals(x.Name, "ward", StringComparison.OrdinalIgnoreCase)),
                                    HasStorm = hasSt,
                                    HasRush = hasRu,
                                    Traits = (tokDef.Traits ?? Array.Empty<SymbolId<TraitTag>>()).Select(t => t.Name ?? "").ToArray(),
                                    EnhanceTiers = tokOp?.EnhanceTiers ?? Array.Empty<int>(),
                                };
                                ns.Entities.Add(spawned);
                                createdEntities.Add(spawned);
                            }
                        }
                        break;
                    }
                    case ReplaceDeckNode rep:
                    {
                        if (rep.Owner == ZoneScope.Self)
                        {
                            ns.SelfReplacedDeckName = rep.DeckName;
                        }
                        break;
                    }
                    case MarkVictoryCardNode mvc:
                    {
                        if (mvc.Owner == ZoneScope.Self) ns.SelfHasVictoryCard = true;
                        break;
                    }
                    case GrantExtraTurnNode get:
                    {
                        if (get.Owner == ZoneScope.Self)
                        {
                            ns.SelfGrantedExtraTurn = true;
                            localObsBranch ??= new V9ObsBranchPoint(stepIdx, "extra_turn_granted", op.OperatorId, "extra_turn");
                        }
                        break;
                    }
                    case WinMatchNode wm:
                    {
                        if (wm.Owner == ZoneScope.Self) ns.SelfEffectWin=true;
                        break;
                    }
                    case ConditionalNode cond:
                    {
                        bool taken = EvalSymbolicBool(cond.Condition, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                        EvalNodes(taken ? cond.Then : cond.Else);
                        break;
                    }
                    case LoopNode loop when loop.Kind == LoopKind.Times:
                    {
                        int iters = Math.Clamp(EvalSymbolicNum(loop.Count, ns, sourceCard, selectedTargets, createdEntities, paidPp), 0, loop.MaxIterations);
                        for (int i = 0; i < iters; i++) EvalNodes(loop.Body);
                        break;
                    }
                    case BranchModeNode bm when bm.Options is { Count: > 0 }:
                    {
                        int pick = Math.Clamp(EvalSymbolicNum(bm.PickCount, ns, sourceCard, selectedTargets,
                            createdEntities, paidPp), 0, bm.Options.Count);
                        if (pick == 0) break;
                        if (bm.Kind == ModeDispatchKind.Choose)
                        {
                            pick = Math.Min(bm.Options.Count, pick + Math.Max(0, ns.ModeBonus));
                            if (modeAt >= modes.Length)
                            {
                                request = V9MatchWorld.FullMenu(new PendingChoice {
                                    Kind = ChoiceKind.SelectMode, MinSelect = pick, MaxSelect = pick,
                                    Candidates = Enumerable.Range(0, bm.Options.Count).ToArray()
                                }).Choices;
                                return;
                            }
                            var picked = modes[modeAt++];
                            choiceSelections.Add(picked);
                            foreach (int m in picked) EvalNodes(bm.Options[m]);
                        }
                        else if (bm.Kind == ModeDispatchKind.Sequence)
                        {
                            foreach (var opt in bm.Options.Take(pick)) EvalNodes(opt);
                        }
                        else localObsBranch ??= new V9ObsBranchPoint(stepIdx, "unresolved_mode",
                            op.OperatorId, "random_or_history_dependent_mode");
                        break;
                    }
                }
            }
        }

        foreach (var ab in op.ExpandedAbilities)
        {
            if (ab == null) continue;
            var expected=op.ActionKind==PlayerActionKind.EngageAmulet ? CoreEvent.OnEngage : CoreEvent.OnPlay;
            if (ab.Trigger != null && ab.Trigger.Event != expected) continue;
            if (ab.Trigger?.SubjectFilter != null
                && !(ab.Trigger.SubjectFilter.SourceKind == TargetSourceKind.Slot && ab.Trigger.SubjectFilter.Slot == TargetSpec.SlotSelf))
                continue;
            if (!EvalSymbolicBool(ab.Condition, ns, sourceCard, selectedTargets, createdEntities, paidPp)) continue;
            EvalNodes(ab.Body);
        }
        requestedModes = request;
        targetEntityId = localTargetEntityId;
        obsBranch = localObsBranch;
    }

    private List<SymbolicEntityState> ResolveSymbolicTargets(
        TargetSpec spec,
        SymbolicWorldState ns,
        SymbolicEntityState sourceCard,
        List<SymbolicEntityState> selectedTargets,
        List<SymbolicEntityState> createdEntities)
    {
        if (spec == null) return new List<SymbolicEntityState>();
        if (spec.SourceKind == TargetSourceKind.Slot)
        {
            if (spec.Slot == TargetSpec.SlotSelf)
            {
                var liveSelf = ns.Entities.FirstOrDefault(e => e.Id == sourceCard.Id);
                return liveSelf != null ? new List<SymbolicEntityState> { liveSelf } : new List<SymbolicEntityState> { sourceCard };
            }
            if (spec.Slot == TargetSpec.SlotSelected)
                return new List<SymbolicEntityState>(selectedTargets);
            if (spec.Slot == TargetSpec.SlotCreated)
                return new List<SymbolicEntityState>(createdEntities);
            return new List<SymbolicEntityState>();
        }

        var pool = ns.Entities.Where(e =>
        {
            if (spec.Owner == ZoneScope.Self && e.Owner != ZoneScope.Self) return false;
            if (spec.Owner == ZoneScope.Opponent && e.Owner != ZoneScope.Opponent) return false;
            if (e.Zone != spec.Zone) return false;
            if (spec.CardId > 0 && e.CardId != spec.CardId) return false;
            return MatchesWhereFilter(e, spec.Where, sourceCard);
        }).ToList();

        return pool;
    }

    private bool MatchesMaterialFilter(SymbolicEntityState item, TargetSpec filter)
    {
        if (filter == null || filter.Where == null) return true;
        return MatchesWhereFilter(item, filter.Where, null);
    }

    private bool MatchesWhereFilter(SymbolicEntityState item, BoolExpr where, SymbolicEntityState self)
    {
        if (where == null) return true;
        switch (where)
        {
            case ConstBoolExpr cb:
                return cb.Value;
            case AndExpr and:
                return and.Items.All(x => MatchesWhereFilter(item, x, self));
            case OrExpr or:
                return or.Items.Any(x => MatchesWhereFilter(item, x, self));
            case NotExpr not:
                return !MatchesWhereFilter(item, not.Inner, self);
            case HasStateExpr {State: UnitState.HasOnSpellboost}:
                return _programs.Receives(item.CardId);
            case HasKindExpr hk:
                return item.Kind == hk.Kind;
            case HasTraitExpr ht:
                string tname = ht.Trait.Name ?? "";
                return item.Traits.Any(t => string.Equals(t, tname, StringComparison.OrdinalIgnoreCase));
            case HasKeywordExpr hkw:
                string kname = hkw.Keyword.Name ?? "";
                if (kname.Equals("ward", StringComparison.OrdinalIgnoreCase)) return item.HasWard;
                if (kname.Equals("storm", StringComparison.OrdinalIgnoreCase)) return item.HasStorm;
                if (kname.Equals("rush", StringComparison.OrdinalIgnoreCase)) return item.HasRush;
                return true;
            case NotSameEntityExpr:
                return self == null || item.Id != self.Id;
            case CompareExpr cmp:
            {
                int l = ReadItemStat(item, cmp.Left);
                int r = ReadItemStat(item, cmp.Right);
                return cmp.Op switch
                {
                    CompareOp.Eq => l == r,
                    CompareOp.Ne => l != r,
                    CompareOp.Lt => l < r,
                    CompareOp.Le => l <= r,
                    CompareOp.Gt => l > r,
                    CompareOp.Ge => l >= r,
                    _ => true,
                };
            }
            default:
                return true;
        }
    }

    private static int ReadItemStat(SymbolicEntityState item, NumExpr expr)
    {
        if (expr == null) return 0;
        if (expr.Op == NumOp.Const) return expr.Value;
        if (expr.Op == NumOp.Property)
        {
            return expr.Stat switch
            {
                StatKey.Cost or StatKey.BaseCost => item.EffectiveCost,
                StatKey.Attack => item.Attack,
                StatKey.Life => item.Life,
                StatKey.BaseCardId => item.CardId,
                _ => 0,
            };
        }
        return 0;
    }

    private int EvalSymbolicNum(
        NumExpr expr,
        SymbolicWorldState ns,
        SymbolicEntityState sourceCard,
        List<SymbolicEntityState> selectedTargets,
        List<SymbolicEntityState> createdEntities,
        int paidPp = 0)
    {
        if (expr == null) return 0;
        switch (expr.Op)
        {
            case NumOp.Const:
                return expr.Value;
            case NumOp.Counter:
            {
                string cname = expr.Counter.Name ?? "";
                if (cname == "combo") return ns.Combo;
                if (cname == "pp") return ns.Pp;
                if (cname == "max_pp") return ns.MaxPp;
                if (cname == "pp_at_play") return paidPp;
                if (cname == "shadow") return ns.Shadow;
                if (cname == "rally") return ns.Rally;
                if (cname is "earth_sigil" or "earth_rite") return ns.EarthSigil;
                if (cname == "fuse_count") return sourceCard?.FuseCount ?? 0;
                if (cname == "fuse_cost") return sourceCard?.FuseCost ?? 0;
                if (cname == "fuse_kinds") return sourceCard?.FusedKinds.Count ?? 0;
                if (cname == "spellboost") return sourceCard?.Spellboost ?? 0;
                return 0;
            }
            case NumOp.Property:
            {
                var t = ResolveSymbolicTargets(expr.Of ?? TargetSpec.Self, ns, sourceCard, selectedTargets, createdEntities);
                if (t.Count == 0) return 0;
                return ReadItemStat(t[0], expr);
            }
            case NumOp.Count:
                return ResolveSymbolicTargets(expr.Of, ns, sourceCard, selectedTargets, createdEntities).Count;
            case NumOp.Sum:
                return ResolveSymbolicTargets(expr.Of, ns, sourceCard, selectedTargets, createdEntities)
                    .Sum(x => ReadItemStat(x, new NumExpr { Op = NumOp.Property, Stat = expr.Stat }));
            case NumOp.Arith:
                if (expr.Args == null || expr.Args.Count == 0) return 0;
                int acc = EvalSymbolicNum(expr.Args[0], ns, sourceCard, selectedTargets, createdEntities, paidPp);
                for (int i = 1; i < expr.Args.Count; i++)
                {
                    int v = EvalSymbolicNum(expr.Args[i], ns, sourceCard, selectedTargets, createdEntities, paidPp);
                    acc = expr.Arith switch
                    {
                        ArithOp.Add => acc + v,
                        ArithOp.Sub => acc - v,
                        ArithOp.Mul => acc * v,
                        ArithOp.Div => v == 0 ? 0 : acc / v,
                        ArithOp.Mod => v == 0 ? 0 : acc % v,
                        _ => acc,
                    };
                }
                return acc;
            case NumOp.Cond:
                return EvalSymbolicBool(expr.Cond, ns, sourceCard, selectedTargets, createdEntities, paidPp)
                    ? EvalSymbolicNum(expr.Then, ns, sourceCard, selectedTargets, createdEntities, paidPp)
                    : EvalSymbolicNum(expr.Else, ns, sourceCard, selectedTargets, createdEntities, paidPp);
            default:
                return expr.Value;
        }
    }

    private bool EvalSymbolicBool(
        BoolExpr expr,
        SymbolicWorldState ns,
        SymbolicEntityState sourceCard,
        List<SymbolicEntityState> selectedTargets,
        List<SymbolicEntityState> createdEntities,
        int paidPp = 0)
    {
        if (expr == null) return true;
        switch (expr)
        {
            case ConstBoolExpr cb:
                return cb.Value;
            case AndExpr and:
                return and.Items.All(x => EvalSymbolicBool(x, ns, sourceCard, selectedTargets, createdEntities, paidPp));
            case OrExpr or:
                return or.Items.Any(x => EvalSymbolicBool(x, ns, sourceCard, selectedTargets, createdEntities, paidPp));
            case NotExpr not:
                return !EvalSymbolicBool(not.Inner, ns, sourceCard, selectedTargets, createdEntities, paidPp);
            case CompareExpr cmp:
            {
                int l = EvalSymbolicNum(cmp.Left, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                int r = EvalSymbolicNum(cmp.Right, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                return cmp.Op switch
                {
                    CompareOp.Eq => l == r,
                    CompareOp.Ne => l != r,
                    CompareOp.Lt => l < r,
                    CompareOp.Le => l <= r,
                    CompareOp.Gt => l > r,
                    CompareOp.Ge => l >= r,
                    _ => false,
                };
            }
            case ExistsExpr ex:
            {
                int cnt = ResolveSymbolicTargets(ex.Target, ns, sourceCard, selectedTargets, createdEntities).Count;
                int req = EvalSymbolicNum(ex.Count, ns, sourceCard, selectedTargets, createdEntities, paidPp);
                return ex.Op switch
                {
                    CompareOp.Eq => cnt == req,
                    CompareOp.Ne => cnt != req,
                    CompareOp.Lt => cnt < req,
                    CompareOp.Le => cnt <= req,
                    CompareOp.Gt => cnt > req,
                    CompareOp.Ge => cnt >= req,
                    _ => false,
                };
            }
            default:
                return true;
        }
    }

    private static void DeductSymbolicPp(SymbolicWorldState ns, int cost)
    {
        if (cost <= 0) return;
        if (ns.Pp >= cost)
        {
            ns.Pp -= cost;
            return;
        }
        int rem = cost - ns.Pp;
        ns.Pp = 0;
        ns.BonusPp = Math.Max(0, ns.BonusPp - rem);
    }

    internal bool VerifyPrefixInEngine(
        MatchRunner rootRunner,
        int actor,
        IReadOnlyList<V9SolvedActionStep> steps,
        V9TerminalMode targetMode,
        bool stopAtObsBranch,
        bool simulateActiveOpponent,
        int verifySeed,
        ref int engineTransitions,
        out int verifiedLen,
        out string failReason,
        out string addedConstraint,
        string expectedObservation = null, Action<int> residualDamage = null)
    {
        verifiedLen = 0;
        failReason = "";
        addedConstraint = "";

        if (rootRunner.IsWaitingForInput || rootRunner.Phase != MatchPhase.Playing)
        {
            failReason = "runner_not_idle_playing";
            addedConstraint = "require_idle_playing_phase";
            return false;
        }

        // Strictly public-only determinization with canonical own-deck sort + per-call deterministic seed!
        var clonedState = SampleForVerification(rootRunner.State,actor,verifySeed);
        var sim = MatchRunner.AttachPlaying(clonedState, rootRunner);

        int executedSteps = 0;
        int lastStart=0, lastEpoch=0, lastExtra=0;
        for (int i = 0; i < steps.Count; i++)
        {
            var step = steps[i];
            int oppTurnGuard = 0;
            while (sim.ActivePlayer != actor && sim.Phase == MatchPhase.Playing && ++oppTurnGuard <= 8)
            {
                if (!simulateActiveOpponent)
                {
                    failReason="opponent_response_required";
                    addedConstraint="reject_passive_response"; return false;
                }
                V9Guide.PlaySinglePublicTurnFor(sim, sim.ActivePlayer, ref engineTransitions);
            }

            if (sim.Phase != MatchPhase.Playing) break;
            if (sim.ActivePlayer != actor || sim.PendingChoice != null ||
                sim.State.PlayerTurnNumber(actor) - rootRunner.State.PlayerTurnNumber(actor) != step.TurnOffset)
            {
                failReason = "opponent_response_unresolved";
                addedConstraint = "abort_opponent_stall";
                return false;
            }
            // The verifier and live executor must accept exactly the same legal
            // menu and bindings. Never synthesize a FuseCards absent from that menu.
            var legal = Arena.LegalActions(sim);
            int bound = V9Guide.BindStepToLegalMenu(step, legal, sim.State);
            var matched = bound >= 0 ? legal[bound] : null;
            if (matched == null)
            {
                failReason = DiagnoseIllegalAction(sim.State, actor, step);
                addedConstraint = $"forbid_or_repair:{failReason}";
                return false;
            }

            int choiceCursor = 0;
            lastStart=sim.State.EventLog.Count;
            lastEpoch=sim.State.Players[actor].ReplacedDeckEpoch;
            lastExtra=sim.State.Players[actor].PendingExtraTurns;
            V9WorkMeter.Tick(speculative: true);
            if (!sim.Execute(matched) && sim.Phase != MatchPhase.Finished)
            {
                failReason = $"engine_rejected:{step.ActionKind}";
                addedConstraint = $"reject_step:{step.OperatorId}";
                return false;
            }
            executedSteps++;
            engineTransitions++;

            int guard = 0;
            while (sim.PendingChoice is { } prompt && sim.Phase == MatchPhase.Playing && ++guard < 32)
            {
                var publicMenu = V9MatchWorld.FullMenu(prompt,sim);
                var menu = publicMenu.Choices;
                if (menu.Count == 0)
                {
                    failReason = $"choice_empty:{prompt.Kind}";
                    addedConstraint = $"invalid_choice:{prompt.Kind}";
                    return false;
                }
                int[] pick = null;
                if (prompt.PlayerId==actor && choiceCursor < step.ChoiceSelections.Count)
                {
                    var desired = step.ChoiceSelections[choiceCursor++];
                    int menuIndex=V9MatchWorld.FindChoice(publicMenu,desired);
                    if (menuIndex<0)
                    {
                        failReason="binding_unavailable";
                        addedConstraint="refresh_visible_target";
                        return false;
                    }
                    pick=menu[menuIndex];
                }
                else
                {
                    int menuIndex=V9Guide.SelectPublicPendingChoiceIndex(prompt,publicMenu,sim.State,prompt.PlayerId,sim);
                    pick=menu[menuIndex>=0 && menuIndex<menu.Count ? menuIndex : 0];
                }
                V9WorkMeter.Tick(speculative: true);
                if (!sim.SubmitChoice(prompt.ChoiceId, pick) && sim.Phase != MatchPhase.Finished)
                {
                    failReason = $"choice_rejected:{prompt.Kind}";
                    addedConstraint = $"invalid_choice:{prompt.Kind}";
                    return false;
                }
                engineTransitions++;
            }

            if (choiceCursor != step.ChoiceSelections.Count && sim.Phase == MatchPhase.Playing)
            {
                failReason="expected_choice_not_reached";
                addedConstraint="do_not_reuse_stale_binding"; return false;
            }
            if (sim.PendingChoice!=null && sim.Phase==MatchPhase.Playing)
            {
                failReason="choice_did_not_settle"; addedConstraint="do_not_skip_prompt"; return false;
            }
            if (sim.Vm.StateCorrupted || sim.Vm.Status==VmStatus.Faulted || sim.State.UnresolvedSpawnCount!=0)
            {
                failReason = $"vm_fault:{sim.Vm.FaultMessage}";
                addedConstraint = "avoid_vm_fault";
                return false;
            }
        }

        int winner = sim.Winner();
        if (winner == -2)
        {
            failReason="draw_during_prefix"; addedConstraint="require_live_observation_or_win"; return false;
        }
        if (winner == 1 - actor)
        {
            failReason = "actor_lost_during_prefix";
            addedConstraint = "forbid_self_lethal";
            return false;
        }

        // Accept early-winning lines cleanly by trimming to executedSteps!
        if (winner == actor && executedSteps > 0)
        {
            verifiedLen = executedSteps;
            return true;
        }

        if (executedSteps != steps.Count)
        {
            failReason="prefix_ended_before_bound_steps"; addedConstraint="retry_shorter_prefix"; return false;
        }
        verifiedLen = executedSteps;
        if (stopAtObsBranch)
        {
            // A legal action is not proof its symbolic precondition fired. In particular,
            // a conditional zero-card draw or a suppressed replace-deck is not a setup.
            var side=sim.State.Players[actor];
            bool setup=side.HasVictoryCard || side.PendingExtraTurns>0 || side.ReplacedDeckEpoch>0;
            bool witness=expectedObservation switch {
                "deck_replace_shuffle" => side.ReplacedDeckEpoch>lastEpoch,
                "extra_turn_granted" => side.PendingExtraTurns>lastExtra,
                "hidden_deck_draw" => sim.State.EventLog.Skip(lastStart).Any(e=>e!=null
                    && e.Kind is CoreEvent.OnDeckToHand or CoreEvent.OnDraw
                    && (e.PlayerId is 0 or 1 ? e.PlayerId : e.Subject?.Snapshot?.PlayerId)==actor),
                _ => false
            };
            if (setup && witness) return true;
            verifiedLen=0;
            failReason = "obs_branch_not_witnessed";
            addedConstraint = "require_observed_setup_and_actual_branch";
            return false;
        }

        if (targetMode == V9TerminalMode.EnemyLeaderZero)
        {
            int remLife = sim.State.Players[1 - actor].Leader?.Life ?? 0;
            if (remLife>0 && sim.Phase==MatchPhase.Playing && sim.ActivePlayer==actor
                && sim.PendingChoice==null && !sim.Vm.StateCorrupted && sim.Vm.Status!=VmStatus.Faulted)
                residualDamage?.Invoke(remLife);
            failReason = $"insufficient_damage:enemy_life_remaining={remLife}";
            addedConstraint = $"require_additional_damage>={remLife}";
            return false;
        }

        failReason = $"terminal_not_reached:{targetMode}";
        addedConstraint = $"require_terminal:{targetMode}";
        return false;
    }


    private static string DiagnoseIllegalAction(BattleState state, int actor, V9SolvedActionStep step)
    {
        var me = state.Players[actor];
        var foe = state.Players[1 - actor];
        if (step.ActionKind == PlayerActionKind.Attack && step.TargetEntityId < 0)
        {
            if (foe.Board.Any(e => state.HasEffectiveKeyword(e, state.Schema.Keyword("ward"))))
                return "blocked_by_enemy_ward";
            return "attacker_cannot_attack_leader";
        }
        if (step.ActionKind == PlayerActionKind.PlayCard)
        {
            var card = me.Hand.FirstOrDefault(h => h.EntityId == step.SubjectEntityId || h.Def?.CardId == step.SubjectCardId);
            if (card == null) return "card_not_in_hand";
            if (card.Def?.Kind is CardKind.Follower or CardKind.Amulet && me.Board.Count >= state.Rules.MaxBoardSize)
                return "board_full_5";
            int pp = state.ReadCounter(actor, state.Schema.Counter("pp")) + me.BonusPp;
            int cost = state.EffectiveCost(card);
            if (pp < cost) return $"pp_insufficient:need={cost},have={pp}";
            if (card.Def?.Kind == CardKind.Spell) return "spell_no_legal_target";
        }
        return $"action_illegal:{step.ActionKind}";
    }

    private static List<int[]> BuildPromptMenu(PendingChoice prompt,BattleState state)
        => V9MatchWorld.FullMenu(prompt).Choices;

    private static string BuildPrefixSignature(IReadOnlyList<V9SolvedActionStep> steps)
        => string.Join(";", steps.Select(s =>
            $"{s.TurnOffset}:{s.ActionKind}:{s.SubjectEntityId}:{s.TargetEntityId}:{string.Join(",", s.MaterialEntityIds)}:{string.Join("/",s.ChoiceSelections.Select(x=>string.Join(",",x)))}"));
}

internal static class SymbolicWorldStateExtensions
{
    public static int EnemyBoardCount(this SymbolicWorldState s)
        => s.Entities.Count(e => e.Owner == ZoneScope.Opponent && e.Zone == ZoneRef.Board);
}
