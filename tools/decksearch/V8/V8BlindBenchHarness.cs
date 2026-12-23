using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — 3-Gate Blind Verification Harness & Paired Dataset Collector
// (Sections 7 & 8 of V8 Architecture)
//
// Strictly isolated from legacy `ShadowverseFan.DeckSearch.Omega`.
// Uses only KernelV3 + root DeckSearch (`Arena.LegalActions`, `DeckFactory`,
// `SearchSettings`, `Stage1SelfTest.FindGameRoot`).
//
// Gates:
//   - Gate 1 (Zero-Experience Rule Compilation & ID-Permutation Invariance):
//       Verifies RulesHash + structural plan-graph hashes are 100% invariant
//       under bijective CardId permutation & name scrubbing, and that rule
//       perturbation (changing card cost/stats) adapts synthesized plans.
//   - Gate 2 (Counterfactual Attribution & Info-Set Integrity):
//       Verifies paired first-divergence attribution and whole-plan comparison
//       on cloned MatchRunner worlds, plus strict hidden-metadata isolation.
//   - Gate 3 (Natural-Start Paired Collection & Zero-Search vs Search Split):
//       Collects natural-prefix paired samples (and optional cold-start
//       conditional practice samples strictly tagged `conditional_practice`)
//       to `samples.jsonl` + `hidden_meta.jsonl` + `rule_index.json`.
// ============================================================================

public sealed record V8CollectionAccounting(
    int RequestedRoots,
    int StartedRoots,
    int DivergentRoots,
    int ComparedRoots,
    int TruncatedRoots,
    int ValidPairsTotal,
    int TrainableExecSamples,
    int TrainableSelectSamples,
    int FirstDivergenceSamples,
    int ConditionalAttempted,
    int ConditionalSucceeded,
    List<string> ConditionalFailReasons,
    int StudentCalls,
    int OpponentCalls,
    string StudentCkptSha256,
    string OpponentCkptSha256,
    int GridCellsCovered,
    int GridCellsTotal);

public sealed record V8GateReport(
    bool Gate1IdPermutationInvariant,
    bool Gate1RulePerturbationResponsive,
    bool Gate1UnrelatedFragmentsPreserved,
    int Gate1OperatorsCompiled,
    int Gate1FragmentsSynthesized,
    Dictionary<string, int> Gate1FragmentCountByMode,
    bool Gate2ZeroDeltaSelfControl,
    bool Gate2InfoSetInvariance,
    bool Gate2ObsBranchAndLoopVerified,
    bool Gate2EquivRejectionVerified,
    bool Gate2FirstDivergenceVerified,
    float? Gate2FirstDivergenceDelta,
    int Gate2FirstDivergenceValidPairs,
    bool Gate2ConditionalRealStateVerified,
    bool Gate2HiddenMetaIsolated,
    V8CollectionAccounting Accounting,
    int Gate3VerifiedSamples,
    int Gate3ConditionalSamples,
    int Gate3UnknownSamples,
    double ElapsedSeconds,
    string RulesHash,
    string ParentRulesHash);

public static class V8BlindBenchHarness
{
    private static readonly string[] DefaultClans =
        { "精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者" };

    /// <summary>
    /// Loads the standard card pool without referencing legacy Omega code.
    /// </summary>
    public static CardPoolRuntime LoadStandardPool(string gameRoot)
    {
        string preferred = Path.Combine(gameRoot, "data", "二代", "二代.pool.json");
        string poolFile = File.Exists(preferred)
            ? "data/二代/二代.pool.json"
            : Directory.GetFiles(Path.Combine(gameRoot, "data"), "*.pool.json", SearchOption.AllDirectories)
                .OrderBy(p => p, StringComparer.Ordinal).First();
        var settings = new SearchSettings
        {
            PacksDirectory = "data",
            PoolFile = poolFile,
            Ais = DefaultClans.Select(c => new AiSettings { Id = c, LeaderClan = c }).ToArray(),
        };
        return settings.LoadPool(gameRoot);
    }

    /// <summary>
    /// Generates deterministic valid constructed decks across all open clans
    /// directly via DeckFactory (zero archetype tables or card-name rules).
    /// </summary>
    public static List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> BuildCleanRoster(
        CardPoolRuntime pool,
        int decksPerClan = 2,
        int seed = 20261212)
    {
        string rosterDir = Environment.GetEnvironmentVariable("V8_ROSTER_DIR");
        if (!string.IsNullOrWhiteSpace(rosterDir)) return V8ExperimentRoster.Load(pool, rosterDir);
        var view = pool.ToCardPoolView();
        var rng = new Random(seed);
        var roster = new List<(string, ConstructedDeck, EffectiveDeckProfile)>();

        foreach (string clan in DefaultClans)
        {
            var ai = new AiSettings { Id = clan, LeaderClan = clan, IncludeNeutral = true };
            DeckFactory factory;
            try { factory = new DeckFactory(pool, view, ai); }
            catch { continue; }

            for (int i = 0; i < decksPerClan; i++)
            {
                var cand = factory.Propose(rng, null);
                if (cand != null && cand.Profile.IsValid)
                    roster.Add(($"{clan}_{i}", cand.Deck, cand.Profile));
            }
        }
        return roster;
    }

    /// <summary>
    /// Runs Gate 1 (zero-experience rule compilation + ID-permutation invariance
    /// + rule-perturbation responsiveness) and Gate 2 (counterfactual paired
    /// evaluation + hidden-metadata isolation).
    /// </summary>
    public static V8GateReport RunSelfTestAndGates(
        string gameRoot,
        int naturalRoots = 4,
        int screenWorlds = 2,
        int finalWorlds = 4,
        int seed = 20261212,
        string outputDir = null)
    {
        var sw = Stopwatch.StartNew();
        var pool = LoadStandardPool(gameRoot);
        var roster = BuildCleanRoster(pool, decksPerClan: 1, seed: seed);
        if (roster.Count < 2)
            throw new InvalidOperationException("V8 self-test requires at least 2 valid constructed decks.");

        // --- GATE 1A: Zero-Experience Compilation & ID-Permutation Invariance ---
        var deck0Ids = roster[0].Deck.Cards.Select(c => c.cardId).ToArray();
        var idxOriginal = V8RuleCompiler.Compile(pool, deck0Ids, permuteSeed: 0);
        var idxPermuted = V8RuleCompiler.Compile(pool, deck0Ids, permuteSeed: 777123);

        var solverOrig = new V8ConstraintSolver(idxOriginal, maxDepth: 3, maxFragmentsPerMode: 8);
        var solverPerm = new V8ConstraintSolver(idxPermuted, maxDepth: 3, maxFragmentsPerMode: 8);
        var cacheOrig = solverOrig.BuildOfflineFragmentCache("deck0");
        var cachePerm = solverPerm.BuildOfflineFragmentCache("deck0");

        var hashesOrig = cacheOrig.Fragments.Select(f => f.ComputeStructuralHash()).OrderBy(x => x, StringComparer.Ordinal).ToArray();
        var hashesPerm = cachePerm.Fragments.Select(f => f.ComputeStructuralHash()).OrderBy(x => x, StringComparer.Ordinal).ToArray();
        bool gate1PermInvariant = idxOriginal.RulesHash == idxPermuted.RulesHash
            && hashesOrig.Length > 0
            && hashesOrig.SequenceEqual(hashesPerm);

        // --- GATE 1B: True Same-Rule-Set Perturbation Responsiveness (P0-04) ---
        // Mutate a single operator's BaseCost (+4) on the EXACT same deck/pool rule index,
        // verify affected fragments change while unrelated fragments keep identical structural hashes.
        var (gate1PerturbResponsive, gate1UnrelatedPreserved) = VerifySameRuleSetPerturbation(idxOriginal, cacheOrig);

        // --- GATE 2 UNIT REGRESSIONS (ObsBranch + LoopUnroll + Strict Equiv Rejection) ---
        bool gate2ObsLoopOk = VerifyObsBranchAndLoopExecution(pool, roster[0], roster[1], seed);
        bool gate2EquivRejectOk = VerifyStrictEquivClassRejection(pool, roster[0], roster[1], seed);

        // --- GATE 2 & GATE 3: Paired Evaluation, Self-Control, Info-Set Invariance, First-Divergence & Isolated Output ---
        var fullIdx = V8RuleCompiler.Compile(pool);
        var (samples, hiddenMeta, accounting, gate2ZeroDelta, gate2InfoSet, firstDivRes, condRealOk) =
            CollectPairedDatasetInternal(
                pool, roster, fullIdx.RulesHash, naturalRoots, screenWorlds, finalWorlds, seed,
                disableBackwardSynth: false,
                studentBridge: null,
                opponentBridge: null,
                runDiagnosticChecks: true);

        bool hiddenIsolated = VerifyHiddenMetaIsolation(samples);

        if (!string.IsNullOrWhiteSpace(outputDir))
        {
            V8SampleSerializer.WritePairedDatasets(outputDir, samples, hiddenMeta);
            File.WriteAllText(
                Path.Combine(outputDir, "rule_index.json"),
                JsonSerializer.Serialize(fullIdx, V8SampleSerializer.JsonlOptions));
            File.WriteAllText(
                Path.Combine(outputDir, "collection_accounting.json"),
                JsonSerializer.Serialize(accounting, new JsonSerializerOptions { WriteIndented = true }));
            WriteSplitManifest(outputDir, samples);
        }

        sw.Stop();
        var modeCounts = cacheOrig.CountByMode.ToDictionary(kv => kv.Key.ToString(), kv => kv.Value);
        return new V8GateReport(
            Gate1IdPermutationInvariant: gate1PermInvariant,
            Gate1RulePerturbationResponsive: gate1PerturbResponsive,
            Gate1UnrelatedFragmentsPreserved: gate1UnrelatedPreserved,
            Gate1OperatorsCompiled: idxOriginal.Operators.Count,
            Gate1FragmentsSynthesized: cacheOrig.Fragments.Count,
            Gate1FragmentCountByMode: modeCounts,
            Gate2ZeroDeltaSelfControl: gate2ZeroDelta,
            Gate2InfoSetInvariance: gate2InfoSet,
            Gate2ObsBranchAndLoopVerified: gate2ObsLoopOk,
            Gate2EquivRejectionVerified: gate2EquivRejectOk,
            Gate2FirstDivergenceVerified: firstDivRes != null && firstDivRes.Status == "verified" && firstDivRes.ValidWorlds > 0,
            Gate2FirstDivergenceDelta: firstDivRes?.DeltaAminusB,
            Gate2FirstDivergenceValidPairs: firstDivRes?.ValidWorlds ?? 0,
            Gate2ConditionalRealStateVerified: condRealOk,
            Gate2HiddenMetaIsolated: hiddenIsolated,
            Accounting: accounting,
            Gate3VerifiedSamples: samples.Count(s => s.Status == "verified"),
            Gate3ConditionalSamples: samples.Count(s => s.EvidenceKind == "conditional_practice"),
            Gate3UnknownSamples: samples.Count(s => s.Status == "unknown"),
            ElapsedSeconds: Math.Round(sw.Elapsed.TotalSeconds, 2),
            RulesHash: idxOriginal.RulesHash,
            ParentRulesHash: fullIdx.RulesHash);
    }

    private static (bool AffectedChanged, bool UnrelatedPreserved) VerifySameRuleSetPerturbation(
        V8RuleIndex origIdx,
        V8FragmentCache origCache)
    {
        // Pick an operator that is referenced by at least one fragment, and also ensure some fragments don't use it.
        var usedOps = origCache.Fragments
            .SelectMany(f => f.Nodes.Select(n => n.OperatorId))
            .Where(id => !string.IsNullOrEmpty(id) && !id.StartsWith("core:", StringComparison.Ordinal))
            .GroupBy(id => id)
            .OrderBy(g => g.Count())
            .Select(g => g.Key)
            .FirstOrDefault();

        if (string.IsNullOrEmpty(usedOps))
            return (false, false);

        var mutatedOps = origIdx.Operators.Select(op =>
            op.OpId == usedOps
                ? op with
                {
                    BaseCost = op.BaseCost + 8,
                }
                : op
        ).ToList();

        var byWriteChannel = new Dictionary<V8EffectChannel, List<V8RuleOp>>();
        var byWriteResource = new Dictionary<string, List<V8RuleOp>>(StringComparer.Ordinal);
        var byCardId = new Dictionary<int, List<V8RuleOp>>();
        foreach (var op in mutatedOps)
        {
            foreach (var ch in op.WriteChannels)
            {
                if (!byWriteChannel.TryGetValue(ch, out var chList))
                    byWriteChannel[ch] = chList = new List<V8RuleOp>();
                chList.Add(op);
            }
            foreach (var wr in op.Writes)
            {
                string rKey = $"{wr.Kind}:{wr.Key}:{wr.Scope}";
                if (!byWriteResource.TryGetValue(rKey, out var rList))
                    byWriteResource[rKey] = rList = new List<V8RuleOp>();
                rList.Add(op);
            }
            if (op.CardId >= 0)
            {
                if (!byCardId.TryGetValue(op.CardId, out var cList))
                    byCardId[op.CardId] = cList = new List<V8RuleOp>();
                cList.Add(op);
            }
        }

        var mutatedIdx = new V8RuleIndex
        {
            RulesHash = origIdx.RulesHash + "_mut",
            PermuteSeed = origIdx.PermuteSeed,
            InitialLeaderLife = origIdx.InitialLeaderLife,
            MaxBoardSize = origIdx.MaxBoardSize,
            MaxHandSize = origIdx.MaxHandSize,
            MaxPpCap = origIdx.MaxPpCap,
            Operators = mutatedOps,
            ByWriteChannel = byWriteChannel,
            ByWriteResource = byWriteResource,
            ByCardId = byCardId,
            ReachableCardIds = new HashSet<int>(origIdx.ReachableCardIds),
        };

        var mutatedCache = new V8ConstraintSolver(mutatedIdx, maxDepth: 3, maxFragmentsPerMode: 8)
            .BuildOfflineFragmentCache("deck0");

        var origAffected = origCache.Fragments
            .Where(f => f.Nodes.Any(n => n.OperatorId == usedOps))
            .Select(f => f.ComputeStructuralHash())
            .OrderBy(x => x, StringComparer.Ordinal)
            .ToArray();
        var mutAffected = mutatedCache.Fragments
            .Where(f => f.Nodes.Any(n => n.OperatorId == usedOps))
            .Select(f => f.ComputeStructuralHash())
            .OrderBy(x => x, StringComparer.Ordinal)
            .ToArray();

        var origUnrelated = origCache.Fragments
            .Where(f => f.Nodes.All(n => n.OperatorId != usedOps))
            .Select(f => f.ComputeStructuralHash())
            .OrderBy(x => x, StringComparer.Ordinal)
            .ToArray();
        var mutUnrelatedSet = new HashSet<string>(
            mutatedCache.Fragments
                .Where(f => f.Nodes.All(n => n.OperatorId != usedOps))
                .Select(f => f.ComputeStructuralHash()),
            StringComparer.Ordinal);

        bool affectedChanged = origAffected.Length > 0 && !origAffected.SequenceEqual(mutAffected);
        bool unrelatedPreserved = origUnrelated.Length > 0 && origUnrelated.All(h => mutUnrelatedSet.Contains(h));
        return (affectedChanged, unrelatedPreserved);
    }

    private static bool VerifyObsBranchAndLoopExecution(
        CardPoolRuntime pool,
        (string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile) d0,
        (string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile) d1,
        int seed)
    {
        var view = pool.ToCardPoolView();
        var st = pool.CreateBattleState(seed + 42, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(st);
        runner.StartWithProfiles(0, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        var rng = new Random(seed + 42);
        var exec = new V8PlanExecutor();
        while (runner.PendingChoice is { } p)
            runner.SubmitChoice(p.ChoiceId, exec.AnswerPendingChoice(runner, p, rng));
        runner.Mulligan(0, Array.Empty<KernelV3.Vm.RuntimeEntity>());
        runner.Mulligan(1, Array.Empty<KernelV3.Vm.RuntimeEntity>());
        runner.ConfirmMulligan();

        int actor = runner.ActivePlayer;
        var legal = Arena.LegalActions(runner);
        if (legal.Count == 0) return false;

        // Build a conditional graph with an ObservationBranch splitting on pp >= 5 (branch A: EndTurn)
        // vs fallback (branch B: PlayCard or EndTurn), plus a LoopUnroll(LoopCount=2).
        var plan = new V8PolicyGraph
        {
            PlanId = "test_obs_loop",
            Nodes = new List<V8PolicyNode>
            {
                new() { NodeId = 0, Kind = V8NodeKind.Root },
                new() { NodeId = 1, Kind = V8NodeKind.ObservationBranch },
                new() { NodeId = 2, Kind = V8NodeKind.LoopUnroll, ActionKind = PlayerActionKind.EndTurn, LoopCount = 2 },
                new() { NodeId = 3, Kind = V8NodeKind.AbortFallback },
            },
            OrderEdges = new List<V8PartialOrderEdge>
            {
                new() { FromNodeId = 0, ToNodeId = 1, Kind = V8OrderKind.MustPrecede },
            },
            ObsBranches = new List<V8ObsBranch>
            {
                new()
                {
                    FromNodeId = 1,
                    ToNodeId = 2,
                    ObservationKind = "pp_high",
                    Condition = new V8InfoGuard { Op = V8GuardOp.CounterGe, CounterName = "pp", Threshold = 5 },
                    IsFallbackBranch = false,
                },
                new()
                {
                    FromNodeId = 1,
                    ToNodeId = 3,
                    ObservationKind = "pp_low_abort",
                    Condition = new V8InfoGuard { Op = V8GuardOp.Always },
                    IsFallbackBranch = true,
                },
            },
        };

        // Branch 1 (current low PP < 5): must take fallback branch 1->3 (AbortFallback) and report UsedFallback=true.
        var curLow = new V8PlanCursor { PlanId = plan.PlanId };
        var resLow = exec.SelectAction(runner, actor, plan, curLow, legal, new Random(1));
        bool lowTookFallback = resLow.UsedFallback && curLow.Aborted && resLow.EquivIndices.Length == 0;

        // Branch 2 (mutated clone with PP = 6 >= 5): must take branch 1->2, ACTUALLY execute EndTurn
        // on Turn 1, advance opponent's real turn in KernelV3, and execute step 2 of LoopUnroll(LoopCount=2) on Turn 2!
        var highState = runner.State.CloneFastExact(99);
        highState.Players[actor].BonusPp += 6;
        var highRunner = MatchRunner.AttachPlaying(highState, runner);
        int turn1 = highRunner.State.TurnNumber;
        var highLegal1 = Arena.LegalActions(highRunner);
        var curHigh = new V8PlanCursor { PlanId = plan.PlanId };
        var resHigh1 = exec.SelectAction(highRunner, actor, plan, curHigh, highLegal1, new Random(1));
        // After 1st execution of LoopUnroll(LoopCount=2), node 2 must NOT yet be in ExecutedNodeIds!
        bool loopStep1Ok = !resHigh1.UsedFallback
            && resHigh1.ObsBranchTaken.Contains("1->2", StringComparison.Ordinal)
            && resHigh1.NodeExecCount == 1
            && !curHigh.ExecutedNodeIds.Contains(2);

        // Execute step 1 in real engine and advance opponent's real turn until actor's next turn.
        highRunner.Execute(highLegal1[resHigh1.ChosenIndex]);
        var neutralCtrl = new V8NeutralController();
        var advRng = new Random(seed + 142);
        for (int guard = 0; guard < 60 && highRunner.Phase == MatchPhase.Playing; guard++)
        {
            while (highRunner.PendingChoice is { } p)
                highRunner.SubmitChoice(p.ChoiceId, exec.AnswerPendingChoice(highRunner, p, advRng));
            if (highRunner.Phase != MatchPhase.Playing) break;
            if (highRunner.ActivePlayer == actor && highRunner.State.TurnNumber > turn1)
                break;
            var oppLegal = Arena.LegalActions(highRunner);
            if (oppLegal.Count == 0) break;
            int oppPick = neutralCtrl.ChooseActionIndex(highRunner, oppLegal, advRng);
            highRunner.Execute(oppLegal[oppPick]);
        }

        int turn2 = highRunner.State.TurnNumber;
        bool reachedNextTurn = highRunner.Phase == MatchPhase.Playing
            && highRunner.ActivePlayer == actor
            && turn2 > turn1;
        if (!reachedNextTurn)
            return false;

        // Ensure PP >= 5 on Turn 2 so branch 1->2 remains active across turns, then execute step 2.
        highRunner.State.Players[actor].BonusPp += 5;
        var highLegal2 = Arena.LegalActions(highRunner);
        var resHigh2 = exec.SelectAction(highRunner, actor, plan, curHigh, highLegal2, new Random(1));
        bool loopStep2Ok = !resHigh2.UsedFallback
            && resHigh2.NodeExecCount == 2
            && curHigh.ExecutedNodeIds.Contains(2);

        return lowTookFallback && loopStep1Ok && reachedNextTurn && loopStep2Ok;
    }

    private static bool VerifyStrictEquivClassRejection(
        CardPoolRuntime pool,
        (string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile) d0,
        (string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile) d1,
        int seed)
    {
        var view = pool.ToCardPoolView();
        var st = pool.CreateBattleState(seed + 99, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(st);
        runner.StartWithProfiles(0, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        var own = runner.State.Players[0];
        if (own.Hand.Count < 3) return true;

        var e0 = own.Hand[0];
        var e1 = own.Hand[1];
        var e2 = own.Hand[2];
        // Synthetic legal list: same subject e0, different target (e1 vs e2)
        var legalTargets = new List<PlayerAction>
        {
            new() { Kind = PlayerActionKind.Attack, Subject = e0, Target = e1 },
            new() { Kind = PlayerActionKind.Attack, Subject = e0, Target = e2 },
        };
        var nodeTarget = new V8PolicyNode
        {
            NodeId = 1,
            ActionKind = PlayerActionKind.Attack,
            Bindings = new List<V8EntityBinding>
            {
                new() { Slot = "subject", EntityId = e0.EntityId, EntrySerial = e0.EntrySerial },
                new() { Slot = "target", EntityId = e1.EntityId, EntrySerial = e1.EntrySerial },
            },
        };
        var matchedT = V8PlanExecutor.FindAllMatchingActionIndices(nodeTarget, legalTargets);
        bool targetStrictOk = matchedT.Count == 1 && matchedT[0] == 0;

        // Synthetic legal list: same material count (1), different material entities (e1 vs e2)
        var legalMats = new List<PlayerAction>
        {
            new() { Kind = PlayerActionKind.FuseCards, Subject = e0, Materials = new List<KernelV3.Vm.RuntimeEntity> { e1 } },
            new() { Kind = PlayerActionKind.FuseCards, Subject = e0, Materials = new List<KernelV3.Vm.RuntimeEntity> { e2 } },
        };
        var nodeMat = new V8PolicyNode
        {
            NodeId = 2,
            ActionKind = PlayerActionKind.FuseCards,
            Bindings = new List<V8EntityBinding>
            {
                new() { Slot = "subject", EntityId = e0.EntityId, EntrySerial = e0.EntrySerial },
                new() { Slot = "material", EntityId = e2.EntityId, EntrySerial = e2.EntrySerial },
            },
        };
        var matchedM = V8PlanExecutor.FindAllMatchingActionIndices(nodeMat, legalMats);
        bool matStrictOk = matchedM.Count == 1 && matchedM[0] == 1;

        return targetStrictOk && matStrictOk;
    }

    public static (
        List<V8SampleRecord> Samples,
        List<V8HiddenMetaRecord> HiddenMeta,
        V8CollectionAccounting Accounting,
        bool ZeroDeltaSelfControlOk,
        bool InfoSetInvarianceOk,
        V8FirstDivergenceResult FirstDivResult,
        bool ConditionalRealStateOk)
        CollectPairedDatasetInternal(
            CardPoolRuntime pool,
            List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
            string parentRulesHash,
            int targetRoots,
            int screenWorlds,
            int finalWorlds,
            int seed,
            bool disableBackwardSynth,
            V8StudentBridge studentBridge = null,
            V8StudentBridge opponentBridge = null,
            bool runDiagnosticChecks = false, string archiveDir = null, string priorArchive = null,
            int rosterSeed = 20261212, int decksPerClan = 2, int prefixLimit = 9)
    {
        var view = pool.ToCardPoolView();
        IV8FallbackController actorFallback = (IV8FallbackController)studentBridge ?? new V8NeutralController();
        IV8FallbackController oppController = (IV8FallbackController)opponentBridge ?? actorFallback;
        var executor = new V8PlanExecutor(actorFallback, oppController);
        var evaluator = new V8PairedEvaluator(executor, maxRolloutDecisions: 320, studentBridge: studentBridge, opponentBridge: opponentBridge);

        string studentId = studentBridge?.ModelId ?? "v8_neutral_0";
        string studentSha = studentBridge?.CkptSha256 ?? "";
        string oppId = opponentBridge?.ModelId ?? studentId;
        string oppSha = opponentBridge?.CkptSha256 ?? studentSha;
        string controlMode = studentBridge != null ? "plan_plus_student" : "neutral";

        var samples = new List<V8SampleRecord>();
        var allHidden = new List<V8HiddenMetaRecord>();
        bool zeroDeltaOk = false;
        bool infoSetOk = false;
        bool condRealOk = false;
        V8FirstDivergenceResult firstDivResult = null;

        int startedRoots = 0, divergentRoots = 0, comparedRoots = 0, truncatedRoots = 0;
        int validPairsTotal = 0, firstDivCount = 0;
        int condAttempted = 0, condSucceeded = 0;
        var condFailReasons = new List<string>();
        var coveredCells = new HashSet<(int, int, int)>();
        int totalCells = roster.Count * roster.Count * 2;

        // Cache compiled rule indices & fragment caches per deck.
        var deckCaches = new Dictionary<string, (V8RuleIndex Index, V8ConstraintSolver Solver, V8FragmentCache Cache)>();
        foreach (var (key, deck, _) in roster)
        {
            var idx = V8RuleCompiler.Compile(pool, deck.Cards.Select(c => c.cardId));
            var solver = new V8ConstraintSolver(idx, maxDepth: 5, maxFragmentsPerMode: 16);
            var cache = disableBackwardSynth
                ? new V8FragmentCache { RulesHash = idx.RulesHash, DeckSignature = key, Fragments = new() }
                : solver.BuildOfflineFragmentCache(key);
            deckCaches[key] = (idx, solver, cache);
        }

        var archive = archiveDir == null || disableBackwardSynth ? null : new V8RouteArchive(archiveDir, priorArchive,
            parentRulesHash, rosterSeed, decksPerClan, V8RouteArchive.Roster(roster.Select(x => x.Deck)),
            studentBridge?.CkptSha256 ?? "neutral", (opponentBridge ?? studentBridge)?.CkptSha256 ?? "neutral");
        // Explicit full-grid enumeration (P1-02): covers all N x N x 2 (deckA, deckB, firstPlayer) cells
        // including mirrors and both first/second players without parity locking!
        var schedule = OrderedCells(roster.Select(x => x.Deck).ToArray());
        int begin = V8ExperimentRoster.Offset();
        int end = checked(begin + targetRoots);
        for (int r = begin; r < end; r++)
        {
            int cellIdx = schedule[r % schedule.Length];
            var rng = new Random(V8Seeds.Mix(seed, r, 0xA47));
            int firstPlayer = cellIdx % 2;
            int pairFlat = cellIdx / 2;
            int d0Idx = pairFlat / roster.Count;
            int d1Idx = pairFlat % roster.Count;
            coveredCells.Add((d0Idx, d1Idx, firstPlayer));

            var d0 = roster[d0Idx];
            var d1 = roster[d1Idx];
            // Deterministic content-based SHA-256 split on canonical constructed deck signatures
            // (holds out full deck pairs for val & blind_test; independent of process HashCode randomization).
            string split = ComputeDeckPairSplit(d0.Deck, d1.Deck);
            int matchSeed = V8Seeds.Mix(seed, r, 0x9E37);

            string pairHash = DeckPairHash(d0.Deck, d1.Deck);
            string fingerprint = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
                $"{pairHash}:{d0Idx}:{d1Idx}:{firstPlayer}:{matchSeed}")))[..20];
            string rootId = $"root_{fingerprint}";
            string parentGame = $"game_{fingerprint}";
            var tape = archive == null ? null : new V8ReplayTape(parentGame, matchSeed, firstPlayer, d0Idx, d1Idx);
            allHidden.Add(new() { RootId = rootId, SampleId = $"{rootId}_prefix", WorldSeed = matchSeed,
                VerificationNotes = new() { $"split={split}", $"cell={cellIdx}", $"round={r}", $"seed={seed}",
                    $"first_player={firstPlayer}", $"deck_pair={pairHash}" } });
            string rootSes0 = $"{rootId}_p0";
            string rootSes1 = $"{rootId}_p1";
            IV8FallbackController prefixCtrl0 = studentBridge != null
                ? studentBridge.CreateScopedController(rootSes0, null, null)
                : actorFallback;
            IV8FallbackController prefixCtrl1 = opponentBridge != null
                ? opponentBridge.CreateScopedController(rootSes1, null, null)
                : (studentBridge != null ? studentBridge.CreateScopedController(rootSes1, null, null) : oppController);

            if (!disableBackwardSynth)
            {
                var cfg0 = deckCaches[d0.DeckKey];
                var cfg1 = deckCaches[d1.DeckKey];
                if (studentBridge != null) prefixCtrl0 = new V8ZeroSearchStudent(studentBridge, rootSes0, cfg0.Solver, cfg0.Cache);
                if ((opponentBridge ?? studentBridge) is { } b1)
                    prefixCtrl1 = new V8ZeroSearchStudent(b1, rootSes1, cfg1.Solver, cfg1.Cache);
            }

            try
            {
            var state = pool.CreateBattleState(matchSeed, view, loadInstalledContent: false, captureBattleLogs: false);
            var runner = new MatchRunner(state);
            runner.StartWithProfiles(firstPlayer, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
            startedRoots++;

            var prefixRng = new Random(V8Seeds.Mix(seed, r, 0x1357));
            var streams = new V8PrefixStreams(runner, prefixRng, prefixCtrl0, prefixCtrl1,
                studentBridge, opponentBridge ?? studentBridge, rootSes0, rootSes1, tape);
            if (!streams.Drain()) continue;
            streams.Mulligan();
            runner.ConfirmMulligan();

            // Extend past forced-only boundaries, never select by private future outcomes.
            int prefixSteps = 2 + prefixRng.Next(Math.Clamp(prefixLimit, 3, 240) - 2);
            for (int s = 0; s < prefixSteps + 8 && runner.Phase == MatchPhase.Playing; s++)
            {
                if (!streams.Drain() || runner.Phase != MatchPhase.Playing) break;
                var legal = Arena.LegalActions(runner);
                if (legal.Count == 0 || (s >= prefixSteps && legal.Count >= 2)) break;
                if (!streams.Decide(legal)) break;
            }
            if (!streams.Drain()) continue;

            if (runner.Phase != MatchPhase.Playing || runner.IsWaitingForInput) continue;

            int actor = runner.ActivePlayer;
            string rootActorSession = actor == 0 ? rootSes0 : rootSes1;
            string rootOppSession = streams.PublicSession(1 - actor);
            bool actorHasHistory = streams.HasHistory(actor);
            bool oppHasHistory = streams.HasHistory(1 - actor);
            string actorId = actor == 0 ? studentId : oppId, actorSha = actor == 0 ? studentSha : oppSha;
            string foeId = actor == 0 ? oppId : studentId, foeSha = actor == 0 ? oppSha : studentSha;
            V8SampleRecord Attach(V8SampleRecord row) => row with
            {
                DeckPairHash = pairHash, PrefixStates = streams.States[actor].Concat(row.PrefixStates).ToList(),
                StudentModelId = actorId, StudentCkptSha256 = actorSha,
                OpponentVersion = foeId, OpponentCkptSha256 = foeSha,
            };
            string actorDeckKey = actor == 0 ? d0.DeckKey : d1.DeckKey;
            var (idx, solver, cache) = deckCaches[actorDeckKey];
            var rootLegal = Arena.LegalActions(runner);
            if (tape != null) tape.Frames[actor].Add(V8ReplayTape.Frame(runner, tape.Events.Count, rootLegal));
            if (rootLegal.Count < 2) continue;
            divergentRoots++;


            // 1. Candidate generation: backward synthesis OR trajectory-only ablation (P1-01).
            var candidates = disableBackwardSynth
                ? solver.ProposeCandidatesFromTrajectoriesOnly(runner, actor, executor, rng, maxCandidates: 12)
                : solver.BindCandidatesOnline(runner, actor, cache, maxCandidates: 12);

            if (split == "train" && archive?.Rebind(runner, actor == 0 ? d0.Deck : d1.Deck, idx, solver) is { } repaired)
                candidates.Insert(0, repaired);
            var builder = actor == 0 ? studentBridge : opponentBridge ?? studentBridge;
            if (!disableBackwardSynth && builder != null)
                candidates.InsertRange(0,builder.Construct(runner,solver,rootActorSession,verify:true));
            // Diagnostic checks on first valid root when requested:
            //   (a) P0-06 Zero-Delta Self-Control (PlanA vs PlanA == 0.0 exactly)
            //   (b) P0-06 Info-Set Invariance (swapping hidden opponent hand/deck yields identical observation & candidates)
            if (runDiagnosticChecks && !zeroDeltaOk && candidates.Count > 0)
            {
                var reference = candidates.FirstOrDefault(x => x.Plan.PlanId.StartsWith("visible_")
                    && x.Plan.Nodes[1].ActionKind != PlayerActionKind.EndTurn) ?? candidates[0];
                var (selfRes, _) = evaluator.ComparePlansPaired(
                    runner, actor, reference.Plan, reference.Plan,
                    Math.Max(2, finalWorlds), V8Seeds.Mix(seed, r, 0x3141), rootId, $"{rootId}_self",
                    rootActorSession, rootOppSession, actorHasHistory, oppHasHistory);
                zeroDeltaOk = selfRes.Status == "verified"
                    && selfRes.DeltaAminusB.HasValue
                    && MathF.Abs(selfRes.DeltaAminusB.Value) < 1e-6f;
            }
            if (runDiagnosticChecks && !infoSetOk)
            {
                var (altWorld, _, _) = V8PairedEvaluator.SampleUnseenFutureWorld(runner, actor, seed + 8881);
                string obsOrig = JsonSerializer.Serialize(
                    V8SampleSerializer.CaptureActorObservableState(runner.State, actor), V8SampleSerializer.JsonlOptions);
                string obsAlt = JsonSerializer.Serialize(
                    V8SampleSerializer.CaptureActorObservableState(altWorld.State, actor), V8SampleSerializer.JsonlOptions);
                var candOrig = solver.BindCandidatesOnline(runner, actor, cache, maxCandidates: 4)
                    .Select(c => c.Plan.ComputeStructuralHash()).ToArray();
                var candAlt = solver.BindCandidatesOnline(altWorld, actor, cache, maxCandidates: 4)
                    .Select(c => c.Plan.ComputeStructuralHash()).ToArray();
                infoSetOk = obsOrig == obsAlt && candOrig.SequenceEqual(candAlt);
            }

            // 2. Whole-plan two-stage paired evaluation (with per-root/world/arm/seat memory isolation).
            var (sample, hidden) = evaluator.EvaluateRootCandidatesTwoStage(
                runner, actor, candidates, rootId, parentGame, idx.RulesHash, parentRulesHash,
                baseSeed: V8Seeds.Mix(seed, r, 0x55AA),
                screenWorlds: screenWorlds,
                finalWorlds: finalWorlds,
                evidenceKind: "natural_paired",
                studentModelId: studentId,
                studentCkptSha: studentSha,
                opponentVersion: oppId,
                opponentCkptSha: oppSha,
                controlMode: controlMode,
                split: split,
                rootActorSession: rootActorSession,
                rootOppSession: rootOppSession,
                actorHasHistory: actorHasHistory,
                oppHasHistory: oppHasHistory);

            allHidden.AddRange(hidden);
            if (sample != null)
            {
                comparedRoots++;
                if (sample.Status == "unknown") truncatedRoots++;
                validPairsTotal += CountVerifiedPairedWorlds(hidden);
                samples.Add(Attach(sample));
            }

            // 3. True First-Divergence Attribution (P0-04): linked to winning finalist plan & root_id.
            if (candidates.Count > 0)
            {
                var finalistPlan = sample?.PlanGraph ?? candidates[0].Plan;
                var (divRes, divSample, divHidden) = evaluator.FindAndCompareFirstDivergence(
                    runner, actor, finalistPlan, Math.Max(2, finalWorlds),
                    V8Seeds.Mix(seed, r, 0x77CC), rootId, parentGame, idx.RulesHash, parentRulesHash,
                    studentId, studentSha, oppId, oppSha, controlMode, split,
                    rootActorSession, rootOppSession, actorHasHistory, oppHasHistory);
                allHidden.AddRange(divHidden);
                if (divRes.Status == "verified" && divRes.ValidWorlds > 0 && divSample != null)
                {
                    divSample.ObservedEvents.Add($"paired_root_id={rootId}");
                    firstDivResult = divRes;
                    validPairsTotal += divRes.ValidWorlds;
                    samples.Add(Attach(divSample));
                    firstDivCount++;
                }
            }

            // 4. Real Materialized Conditional Practice Start (P0-05):
            //    STRICTLY require binding the requested materialized fragment `frag` (zero fallback to reactive_*),
            // Prefer joint, multi-action premises. A completed fragment is only
            // an execution witness; it never labels a natural win or selector.
            if (split == "train" && cache.Fragments.Count > 0 && !disableBackwardSynth)
            {
                condAttempted++;
                var ownDeck = actor == 0 ? d0.Deck : d1.Deck;
                bool materialized = false;
                string lastFail = "no_fragment_materialized";
                foreach (var frag in solver.RegressVisibleSources(runner.State, actor).Concat(cache.Fragments)
                             .Where(x => x.Nodes.Count(n => n.ActionKind != null) > 1)
                             .OrderBy(x => x.DependencyDepth).Take(24))
                {
                    if (solver.TryMaterializeConditionalState(runner, actor, frag, ownDeck, rng, out var synthRunner, out var synthHand, out var fReason))
                    {
                        var synthLegal = Arena.LegalActions(synthRunner);
                        var synthSnap = V8SampleSerializer.CaptureActorObservableState(synthRunner.State, actor);
                        var synthLegalFeats = V8SampleSerializer.CaptureLegalActions(synthRunner.State, synthLegal);
                        var singleFragCache = new V8FragmentCache
                        {
                            RulesHash = idx.RulesHash,
                            DeckSignature = actorDeckKey,
                            Fragments = new List<V8PolicyGraph> { frag },
                        };
                        var synthCands = solver.BindCandidatesOnline(synthRunner, actor, singleFragCache, maxCandidates: 4);
                        var targetCand = synthCands.FirstOrDefault(c =>
                            c.IsVerifiedExecutable && c.Plan.PlanId.StartsWith(frag.PlanId, StringComparison.Ordinal));
                        if (targetCand != null)
                        {
                            var synthCur = new V8PlanCursor { PlanId = targetCand.Plan.PlanId };
                            var (sChosen, sEquiv, sFb, sFbReason, _, _, _) =
                                executor.SelectActionWithFallback(synthRunner, actor, targetCand.Plan, synthCur, synthLegal, rng,
                                    new V8NeutralController());
                            var traceClone = MatchRunner.AttachPlaying(synthRunner.State.CloneFastExact(seed + r + 501), synthRunner);
                            var traceCur = new V8PlanCursor { PlanId = targetCand.Plan.PlanId };
                            var traceRollout = new V8PlanExecutor().RolloutToEnd(traceClone, actor, targetCand.Plan,
                                traceCur, new Random(seed + r + 501), maxDecisions: 24, stopWhenPlanExhausted: true);
                            int targetExecSteps = traceRollout.Trace.Count(t => !t.UsedFallback && t.PlanId == targetCand.Plan.PlanId);
                            bool firstStepAligned = traceRollout.Trace.Count > 0 && traceRollout.Trace[0].ChosenLegalIndex == sChosen;
                            bool sExecValid = !sFb && sEquiv.Length > 0 && targetCand.IsVerifiedExecutable &&
                                targetExecSteps >= 2 && firstStepAligned && traceRollout.FullPlanCompleted && !traceRollout.UsedFallback;
                            if (!sExecValid)
                            {
                                lastFail = $"requested_fragment_exec_failed(steps={targetExecSteps},aligned={firstStepAligned},fb={sFb})";
                                continue;
                            }
                            var condSample = new V8SampleRecord
                            {
                                SampleId = $"{rootId}_cond0",
                                RootId = $"{rootId}_cond",
                                ParentGame = parentGame,
                                RulesHash = idx.RulesHash,
                                ParentRulesHash = parentRulesHash,
                                RuleNamespace = "kernel_v3",
                                StudentModelId = studentId,
                                StudentCkptSha256 = studentSha,
                                OpponentVersion = oppId,
                                OpponentCkptSha256 = oppSha,
                                ControlMode = "conditional_materialized",
                                Split = split,
                                EvidenceKind = "conditional_practice",
                                ComparisonKind = "whole_plan",
                                FirstStepLegal = true,
                                PlanPrefixCompleted = traceRollout.PlanPrefixCompleted,
                                FullPlanCompleted = traceRollout.FullPlanCompleted,
                                UsedFallback = false,
                                FallbackReason = "",
                                OutcomeComparable = false,
                                ExecLabelValid = true,
                                ObservationHistory = new List<string> { "synthetic_conditional_start", $"hand_size={synthSnap.OwnHandCount}" },
                                ActorState = synthSnap,
                                PlanGraph = targetCand.Plan,
                                CompetingPlanGraph = null,
                                Bindings = targetCand.Plan.Nodes.SelectMany(n => n.Bindings).ToList(),
                                Cursor = traceRollout.Trace[0].CursorBefore,
                                LegalSet = synthLegalFeats,
                                EquivActionIndices = sEquiv.ToList(),
                                Chosen = sChosen,
                                ExecTrace = traceRollout.Trace,
                                ObservedEvents = new List<string>
                                {
                                    $"synth_hand_count={synthHand.Count}",
                                    $"requested_fragment_id={frag.PlanId}",
                                    $"bound_plan_id={targetCand.Plan.PlanId}",
                                    $"target_executed_steps={targetExecSteps}",
                                    $"first_step_aligned={firstStepAligned}",
                                },
                                PairId = "",
                                Outcome = null,
                                Delta = null, // Selector NEVER trains on conditional practice!
                                Status = "verified",
                                BuildTargets = new V8BuildTargets(targetCand.FeasibleProviderIds, targetCand.ConflictReasons),
                            };
                            samples.Add(condSample with { DeckPairHash = pairHash, StudentModelId = "neutral_practice",
                                StudentCkptSha256 = "", OpponentVersion = "neutral_practice", OpponentCkptSha256 = "" });
                            condSucceeded++;
                            condRealOk = synthSnap.OwnHandCount <= 9 && synthLegal.Count > 0 && targetExecSteps > 0 && firstStepAligned;
                            materialized = true;
                            break;
                        }
                        lastFail = "synthetic_state_requested_fragment_not_bindable";
                    }
                    else
                    {
                        lastFail = fReason;
                    }
                }
                if (!materialized)
                    condFailReasons.Add(lastFail);
            }
            }
            finally
            {
                if (archive != null)
                {
                    var cfg0 = deckCaches[d0.DeckKey]; var cfg1 = deckCaches[d1.DeckKey];
                    archive.Capture(tape, split, 0, d0.Deck, cfg0.Index, cfg0.Cache);
                    archive.Capture(tape, split, 1, d1.Deck, cfg1.Index, cfg1.Cache);
                }
                foreach (var (seat, ctrl) in new[] { (0, prefixCtrl0), (1, prefixCtrl1) })
                    if (ctrl is V8ZeroSearchStudent student)
                        allHidden.Add(new() { RootId = rootId, SampleId = $"{rootId}_student_{seat}", Stage = "zero_search",
                            VerificationNotes = new() { $"seat={seat}", $"ranks={student.RankCalls}",
                                $"agreed={student.AcceptedMatches}", $"deviated={student.Deviations}" } });
                studentBridge?.DropSession(rootSes0 + "_public");
                (opponentBridge ?? studentBridge)?.DropSession(rootSes1 + "_public");
                studentBridge?.DropSession(rootSes0);
                studentBridge?.DropSession(rootSes1);
                opponentBridge?.DropSession(rootSes0);
                opponentBridge?.DropSession(rootSes1);
                V8ExperimentRoster.Progress(r - begin + 1, targetRoots, comparedRoots, truncatedRoots, validPairsTotal);
            }
        }

        archive?.Finish();
        var accounting = new V8CollectionAccounting(
            RequestedRoots: targetRoots,
            StartedRoots: startedRoots,
            DivergentRoots: divergentRoots,
            ComparedRoots: comparedRoots,
            TruncatedRoots: truncatedRoots,
            ValidPairsTotal: validPairsTotal,
            TrainableExecSamples: samples.Count(s => s.Split == "train" && s.Status == "verified" && s.ExecLabelValid && !s.UsedFallback && s.EquivActionIndices.Count > 0),
            TrainableSelectSamples: samples.Count(s => s.Split == "train" && CanSelect(s)),
            FirstDivergenceSamples: firstDivCount,
            ConditionalAttempted: condAttempted,
            ConditionalSucceeded: condSucceeded,
            ConditionalFailReasons: condFailReasons,
            StudentCalls: studentBridge?.CallCount ?? 0,
            OpponentCalls: opponentBridge?.CallCount ?? 0,
            StudentCkptSha256: studentSha,
            OpponentCkptSha256: oppSha,
            GridCellsCovered: coveredCells.Count,
            GridCellsTotal: totalCells);

        return (samples, allHidden, accounting, zeroDeltaOk, infoSetOk, firstDivResult, condRealOk);
    }

    public static string ComputeDeckSignature(ConstructedDeck deck)
    {
        if (deck == null || deck.Cards == null) return "empty";
        var parts = deck.Cards
            .OrderBy(c => c.cardId)
            .Select(c => $"{c.cardId}x{c.count}");
        return string.Join(",", parts);
    }

    private static bool CanSelect(V8SampleRecord s) => s.Status == "verified" && s.FullPlanCompleted &&
        !s.UsedFallback && s.OutcomeComparable && s.EvidenceKind == "natural_paired" &&
        s.CompetingPlanGraph != null && Math.Abs(s.Delta ?? 0) > 1e-6;

    internal static int[] OrderedCells(ConstructedDeck[] decks)
    {
        var bins = Enumerable.Range(0, decks.Length * decks.Length * 2)
            .GroupBy(i => ComputeDeckPairSplit(decks[i / 2 / decks.Length], decks[i / 2 % decks.Length]))
            .ToDictionary(g => g.Key, g => new Queue<int>(g));
        var cells = new List<int>();
        if (bins.Count == 0) throw new InvalidDataException("Missing legal decks.");
        while (bins.Values.Any(q => q.Count != 0))
            foreach (string part in new[] { "train", "val", "blind_test", "train", "train", "train" })
                if (bins.TryGetValue(part, out var q) && q.TryDequeue(out int cell)) cells.Add(cell);
        return cells.ToArray();
    }

    private static string DeckPairHash(ConstructedDeck d0, ConstructedDeck d1)
    {
        // Symmetric unordered pair key: (d0, d1) and (d1, d0) ALWAYS map to the exact same split!
        string s0 = ComputeDeckSignature(d0);
        string s1 = ComputeDeckSignature(d1);
        string sig = string.CompareOrdinal(s0, s1) <= 0 ? $"{s0}|{s1}" : $"{s1}|{s0}";
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sig))).ToLowerInvariant();
    }

    public static string ComputeDeckPairSplit(ConstructedDeck d0, ConstructedDeck d1)
    {
        ulong raw = Convert.ToUInt32(DeckPairHash(d0,d1)[..8], 16);
        ulong bucket = (raw * 100) >> 32;
        if (bucket < 70) return "train";
        if (bucket < 85) return "val";
        return "blind_test";
    }

    public static int CountVerifiedPairedWorlds(IEnumerable<V8HiddenMetaRecord> hiddenRecords)
    {
        if (hiddenRecords == null) return 0;
        int valid = 0;
        foreach (var h in hiddenRecords)
        {
            var notes = h.VerificationNotes;
            if (notes == null) continue;
            bool okWhole = notes.Contains("eligible=True");
            bool okDiv = notes.Contains("divA=verified") && notes.Contains("divB=verified");
            if (okWhole || okDiv)
                valid++;
        }
        return valid;
    }

    public static void WriteSplitManifest(string outDir, List<V8SampleRecord> samples)
    {
        var manifest = new
        {
            split_rule = "floor(100 * sha256(unordered_deck_pair)[0:4]_big_endian / 2^32): 70/15/15; all children inherit parent",
            counts_by_split = samples.GroupBy(s => s.Split).ToDictionary(g => g.Key, g => g.Count()),
            breakdown_by_split = samples.GroupBy(s => s.Split).ToDictionary(
                g => g.Key,
                g => new
                {
                    rows = g.Count(),
                    unique_roots = g.Select(x => x.RootId).Distinct().Count(),
                    trainable_exec_rows = g.Count(x => x.Status == "verified" && x.ExecLabelValid && !x.UsedFallback && x.EquivActionIndices.Count > 0),
                    trainable_select_rows = g.Count(CanSelect),
                    deck_pair_hashes = g.Select(x => x.DeckPairHash).Distinct().Order().ToList(),
                    complete_route_rows = g.Count(x => x.ComparisonKind == "whole_plan" && x.FullPlanCompleted && !x.UsedFallback),
                    positive_delta_rows = g.Count(x => x.Delta.HasValue && x.Delta.Value > 1e-6f),
                    tie_delta_rows = g.Count(x => x.Delta.HasValue && MathF.Abs(x.Delta.Value) <= 1e-6f),
                    negative_delta_rows = g.Count(x => x.Delta.HasValue && x.Delta.Value < -1e-6f),
                    conditional_rows = g.Count(x => x.EvidenceKind == "conditional_practice"),
                }),
            roots_by_split = samples.GroupBy(s => s.Split).ToDictionary(g => g.Key, g => g.Select(x => x.RootId).Distinct().OrderBy(x => x, StringComparer.Ordinal).ToList()),
            parent_games_by_split = samples.GroupBy(s => s.Split).ToDictionary(g => g.Key, g => g.Select(x => x.ParentGame).Distinct().OrderBy(x => x, StringComparer.Ordinal).ToList()),
        };
        File.WriteAllText(
            Path.Combine(outDir, "split_manifest.json"),
            JsonSerializer.Serialize(manifest, new JsonSerializerOptions { WriteIndented = true }));
    }

    private static bool VerifyHiddenMetaIsolation(List<V8SampleRecord> samples)
    {
        string[] forbiddenKeys =
        {
            "hidden_opponent_hand_ids",
            "hidden_deck_order_hash",
            "world_seed",
            "verification_notes",
        };
        foreach (var s in samples)
        {
            string json = JsonSerializer.Serialize(s, V8SampleSerializer.JsonlOptions);
            foreach (string key in forbiddenKeys)
                if (json.Contains(key, StringComparison.Ordinal))
                    return false;
        }
        return true;
    }
}
