using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Paired Counterfactual Evaluator & First-Divergence Attribution
// (Section 5 of V8 Architecture)
//
// Implements:
//   1. Whole-Plan Paired Comparison:
//        Delta(I, P, Q) = mean_w [ Z(P, w) - Z(Q, w) ]
//      over W independent paired unseen futures `w` (same hidden opponent hand,
//      same future draw orders, same RNG stream, same opponent version).
//   2. Two-stage budget allocation (Section 7):
//      4 candidate plans x 4 screening futures -> top 2 finalists x 16 paired futures.
//   3. First-Divergence Single-Step Attribution:
//      Force two distinct legal first actions (a1 != a2) at I, then hand BOTH
//      arms to the exact same frozen controller + equal budget, zero arm-leakage.
//   4. Information-Set Integrity:
//      - Decisions before observation never inspect hidden world `w`.
//      - Budget-truncated rollouts become Status="unknown" (never negative).
//      - Hidden world metadata is returned separately for `hidden_meta.jsonl`.
// ============================================================================

public sealed record V8PairedPlanResult(
    V8PolicyGraph PlanA,
    V8PolicyGraph PlanB,
    float? MeanOutcomeA,
    float? MeanOutcomeB,
    float? DeltaAminusB,
    float? Ci95HalfWidth,
    int ValidWorlds,
    int TruncatedWorlds,
    bool PlanAPrefixCompleted,
    bool PlanAFullCompleted,
    bool PlanAUsedFallback,
    string PlanAFallbackReason,
    List<V8ExecutionStepTrace> RepresentativeTraceA,
    bool PlanBPrefixCompleted,
    bool PlanBFullCompleted,
    bool PlanBUsedFallback,
    string PlanBFallbackReason,
    List<V8ExecutionStepTrace> RepresentativeTraceB,
    string Status);

public sealed record V8FirstDivergenceResult(
    int DivergenceStepIndex,
    int ActionIndexA,
    int ActionIndexB,
    string ActionKeyA,
    string ActionKeyB,
    float? MeanOutcomeA,
    float? MeanOutcomeB,
    float? DeltaAminusB,
    float? Ci95HalfWidth,
    int ValidWorlds,
    int TruncatedWorlds,
    string Status);

public sealed class V8PairedEvaluator
{
    private readonly V8PlanExecutor _executor;
    private readonly int _maxRolloutDecisions;
    private readonly V8StudentBridge _seat0Bridge;
    private readonly V8StudentBridge _seat1Bridge;

    public V8PairedEvaluator(
        V8PlanExecutor executor = null,
        int maxRolloutDecisions = 360,
        V8StudentBridge studentBridge = null,
        V8StudentBridge opponentBridge = null)
    {
        _executor = executor ?? new V8PlanExecutor();
        _maxRolloutDecisions = Math.Clamp(maxRolloutDecisions, 40, 1200);
        _seat0Bridge = studentBridge;
        _seat1Bridge = opponentBridge ?? studentBridge;
    }

    private V8StudentBridge GetBridgeForSeat(int seat) => seat == 0 ? _seat0Bridge : _seat1Bridge;

    // Approximate public prior, NOT a learned or fully history-conditioned posterior.
    // Passing null here would silently reshuffle real opponent secrets.
    public const string TrialScope = "kernel_public_clan_prior_v1";
    private static BattleState SamplePublic(BattleState state, int actor, int seed)
        => state.CloneDeterminized(actor, seed == 0 ? 1 : seed,
            Array.Empty<(ShadowverseFan.KernelV3.Ast.CardDef, double)>());
    public static (MatchRunner WorldRunner, List<int> HiddenOppHandIds, string DeckOrderHash) SampleUnseenFutureWorld(
        MatchRunner baseRunner,
        int actor,
        int worldSeed)
    {
        if (baseRunner.IsWaitingForInput || baseRunner.Phase != MatchPhase.Playing)
            throw new InvalidOperationException("SampleUnseenFutureWorld requires an idle Playing MatchRunner.");

        var state = SamplePublic(baseRunner.State, actor, worldSeed);
        var foe = state.Players[1 - actor];
        var runner = MatchRunner.AttachPlaying(state, baseRunner);
        var hiddenOppHand = foe.Hand.Select(e => e.Def?.CardId ?? -1).ToList();
        string deckSig = string.Join(",", state.Players[actor].Deck.Select(e => e.Def?.CardId ?? -1))
            + "|" + string.Join(",", foe.Deck.Select(e => e.Def?.CardId ?? -1));
        string deckHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(deckSig)))[..12].ToLowerInvariant();
        return (runner, hiddenOppHand, deckHash);
    }

    /// <summary>
    /// Whole-plan paired comparison: Delta(I, P, Q) = mean_w [Z(P, w) - Z(Q, w)].
    /// CRITICAL (P0-06): Both Arm A and Arm B clone from the EXACT same `baseWorld`
    /// with the EXACT same `engineRolloutSeed` so both engine Random streams are identical.
    /// </summary>
    public (V8PairedPlanResult Result, List<V8HiddenMetaRecord> HiddenMeta) ComparePlansPaired(
        MatchRunner rootRunner,
        int actor,
        V8PolicyGraph planA,
        V8PolicyGraph planB,
        int pairedWorlds,
        int baseSeed,
        string rootId,
        string pairId,
        string rootActorSession = null,
        string rootOppSession = null,
        bool actorHasHistory = false,
        bool oppHasHistory = false)
    {
        var hiddenMeta = new List<V8HiddenMetaRecord>(pairedWorlds);
        var deltas = new List<double>(pairedWorlds);
        double sumA = 0.0, sumB = 0.0;
        int valid = 0, truncated = 0;
        bool anyPrefixA = false, anyFullA = pairedWorlds > 0, anyFallbackA = false;
        string firstFallbackReasonA = "";
        List<V8ExecutionStepTrace> repTraceA = null;
        bool anyPrefixB = false, anyFullB = pairedWorlds > 0, anyFallbackB = false;
        string firstFallbackReasonB = "";
        List<V8ExecutionStepTrace> repTraceB = null;

        for (int w = 0; w < pairedWorlds; w++)
        {
            int worldSeed = V8Seeds.Mix(baseSeed, w, 0x51A7);
            int rolloutSeed = V8Seeds.Mix(baseSeed, w, 0x29F3);
            int engSeed = rolloutSeed == 0 ? 1 : rolloutSeed;

            var (baseWorld, oppHandIds, deckHash) = SampleUnseenFutureWorld(rootRunner, actor, worldSeed);
            var worldA = MatchRunner.AttachPlaying(baseWorld.State.CloneFastExact(engSeed), baseWorld);
            var worldB = MatchRunner.AttachPlaying(baseWorld.State.CloneFastExact(engSeed), baseWorld);

            var curA = new V8PlanCursor { PlanId = planA?.PlanId ?? "baseline" };
            var curB = new V8PlanCursor { PlanId = planB?.PlanId ?? "baseline" };

            // Strictly isolate neural memory per (root, world, arm, seat) on the seat's OWN bridge (P0-06).
            var actorBridge = GetBridgeForSeat(actor);
            var oppBridge = GetBridgeForSeat(1 - actor);
            string sesA = $"{pairId}_w{w}_armA_s{actor}";
            string sesB = $"{pairId}_w{w}_armB_s{actor}";
            string sesAOpp = $"{pairId}_w{w}_armA_s{1 - actor}";
            string sesBOpp = $"{pairId}_w{w}_armB_s{1 - actor}";

            IV8FallbackController actorCtrlA = null, actorCtrlB = null, oppCtrlA = null, oppCtrlB = null;
            if (actorBridge != null)
            {
                actorBridge.CloneSession(rootActorSession ?? "", sesA, requireSrc: actorHasHistory);
                actorBridge.CloneSession(rootActorSession ?? "", sesB, requireSrc: actorHasHistory);
                actorCtrlA = actorBridge.CreateScopedController(sesA, planA, curA);
                actorCtrlB = actorBridge.CreateScopedController(sesB, planB, curB);
            }
            if (oppBridge != null)
            {
                oppBridge.CloneSession(rootOppSession ?? "", sesAOpp, requireSrc: oppHasHistory);
                oppBridge.CloneSession(rootOppSession ?? "", sesBOpp, requireSrc: oppHasHistory);
                oppCtrlA = oppBridge.CreateScopedController(sesAOpp);
                oppCtrlB = oppBridge.CreateScopedController(sesBOpp);
            }

            V8RolloutSummary resA, resB;
            try
            {
                resA = _executor.RolloutToEnd(worldA, actor, planA, curA, new Random(rolloutSeed), _maxRolloutDecisions,
                    overrideActorFallback: actorCtrlA, overrideOpponentController: oppCtrlA);
                resB = _executor.RolloutToEnd(worldB, actor, planB, curB, new Random(rolloutSeed), _maxRolloutDecisions,
                    overrideActorFallback: actorCtrlB, overrideOpponentController: oppCtrlB);
            }
            finally
            {
                if (actorBridge != null)
                {
                    actorBridge.DropSession(sesA);
                    actorBridge.DropSession(sesB);
                }
                if (oppBridge != null)
                {
                    oppBridge.DropSession(sesAOpp);
                    oppBridge.DropSession(sesBOpp);
                }
            }

            if (repTraceA == null && resA.Trace.Count > 0)
                repTraceA = resA.Trace;
            if (resA.PlanPrefixCompleted) anyPrefixA = true;
            anyFullA &= resA.FullPlanCompleted;
            if (resA.UsedFallback)
            {
                anyFallbackA = true;
                if (string.IsNullOrEmpty(firstFallbackReasonA)) firstFallbackReasonA = resA.FallbackReason;
            }

            if (repTraceB == null && resB.Trace.Count > 0)
                repTraceB = resB.Trace;
            if (resB.PlanPrefixCompleted) anyPrefixB = true;
            anyFullB &= resB.FullPlanCompleted;
            if (resB.UsedFallback)
            {
                anyFallbackB = true;
                if (string.IsNullOrEmpty(firstFallbackReasonB)) firstFallbackReasonB = resB.FallbackReason;
            }

            // Keep the raw terminal results, including early death. A route pair
            // is usable as a complete-plan label only when BOTH paths finished.
            bool causal = CompleteTrial(resA) && CompleteTrial(resB);
            hiddenMeta.Add(new V8HiddenMetaRecord
            {
                Stage = "final", EngineSeed = engSeed,
                ArmA = V8ArmReceipt.From(planA?.PlanId ?? "baseline", resA),
                ArmB = V8ArmReceipt.From(planB?.PlanId ?? "baseline", resB),
                SampleId = $"{pairId}_w{w}",
                RootId = rootId,
                PairId = pairId,
                WorldSeed = worldSeed,
                HiddenOpponentHandIds = oppHandIds,
                HiddenDeckOrderHash = deckHash,
                PairedWorldCount = pairedWorlds,
                VerificationNotes = new List<string>
                {
                    $"scope={TrialScope}", $"engine_seed={engSeed}", $"eligible={causal}",
                    $"outcomeA={resA.Outcome}", $"outcomeB={resB.Outcome}",
                    $"actionsA={resA.Trace.Count(t => !t.UsedFallback)}",
                    $"actionsB={resB.Trace.Count(t => !t.UsedFallback)}",
                    $"statusA={resA.Status}",
                    $"statusB={resB.Status}",
                    $"fullA={resA.FullPlanCompleted}",
                    $"fullB={resB.FullPlanCompleted}",
                    $"fbA={resA.UsedFallback}:{resA.FallbackReason}",
                    $"fbB={resB.UsedFallback}:{resB.FallbackReason}",
                },
            });

            if (causal)
            {
                sumA += resA.Outcome.Value;
                sumB += resB.Outcome.Value;
                deltas.Add(resA.Outcome.Value - resB.Outcome.Value);
                valid++;
            }
            else
            {
                truncated++;
            }
        }

        if (valid == 0 || truncated > 0)
        {
            return (new V8PairedPlanResult(
                planA, planB, null, null, null, null, valid, truncated,
                anyPrefixA, anyFullA, anyFallbackA, firstFallbackReasonA,
                repTraceA ?? new List<V8ExecutionStepTrace>(),
                anyPrefixB, anyFullB, anyFallbackB, firstFallbackReasonB,
                repTraceB ?? new List<V8ExecutionStepTrace>(),
                "unknown"), hiddenMeta);
        }

        double meanDelta = deltas.Average();
        float? ci95 = ComputeCi95(deltas, meanDelta);
        return (new V8PairedPlanResult(
            PlanA: planA,
            PlanB: planB,
            MeanOutcomeA: (float)(sumA / valid),
            MeanOutcomeB: (float)(sumB / valid),
            DeltaAminusB: (float)meanDelta,
            Ci95HalfWidth: ci95,
            ValidWorlds: valid,
            TruncatedWorlds: truncated,
            PlanAPrefixCompleted: anyPrefixA,
            PlanAFullCompleted: anyFullA,
            PlanAUsedFallback: anyFallbackA,
            PlanAFallbackReason: firstFallbackReasonA,
            RepresentativeTraceA: repTraceA ?? new List<V8ExecutionStepTrace>(),
            PlanBPrefixCompleted: anyPrefixB,
            PlanBFullCompleted: anyFullB,
            PlanBUsedFallback: anyFallbackB,
            PlanBFallbackReason: firstFallbackReasonB,
            RepresentativeTraceB: repTraceB ?? new List<V8ExecutionStepTrace>(),
            Status: "verified"), hiddenMeta);
    }
    internal static bool CompleteTrial(V8RolloutSummary arm) =>
        arm.Status == "verified" && arm.Outcome.HasValue && arm.FullPlanCompleted &&
        arm.FirstStepLegal && !arm.UsedFallback &&
        arm.Trace.Any(t => t.EngineAccepted && !t.UsedFallback && t.CursorBefore != null);

    internal static (int Chosen, int Other, bool Prefer) AlignDecision(int a, int b, float? delta)
        => delta < -1e-6f ? (b, a, true) : (a, b, delta > 1e-6f);

    /// <summary>
    /// True First-Divergence Attribution (P0-04):
    /// Runs `planA` vs baseline (no plan / frozen controller) from `rootRunner` until
    /// they genuinely diverge at a decision point, then swaps ONLY that single action
    /// and hands BOTH arms to the exact same frozen controller with aligned engine RNG.
    /// </summary>
    public (V8FirstDivergenceResult Result, V8SampleRecord Sample, List<V8HiddenMetaRecord> HiddenMeta) FindAndCompareFirstDivergence(
        MatchRunner rootRunner,
        int actor,
        V8PolicyGraph planA,
        int pairedWorlds,
        int baseSeed,
        string rootId,
        string parentGame,
        string rulesHash,
        string parentRulesHash,
        string studentModelId = "v8_neutral_0",
        string studentCkptSha = "",
        string opponentVersion = "v8_neutral_0",
        string opponentCkptSha = "",
        string controlMode = "neutral",
        string split = "train",
        string rootActorSession = null,
        string rootOppSession = null,
        bool actorHasHistory = false,
        bool oppHasHistory = false)
    {
        var legal = Arena.LegalActions(rootRunner);
        if (legal.Count < 2)
            return (new V8FirstDivergenceResult(-1, -1, -1, "", "", null, null, null, null, 0, 0, "unknown"), null, new List<V8HiddenMetaRecord>());

        var actorBridge = GetBridgeForSeat(actor);
        var oppBridge = GetBridgeForSeat(1 - actor);

        // Clone prefix sessions so probing for first divergence NEVER pollutes root sessions and
        // preserves exact prefix memory up to any late divergence step `divStep > 0`!
        string probeActSes = $"{rootId}_fdiv_probe_s{actor}";
        string probeOppSes = $"{rootId}_fdiv_probe_s{1 - actor}";
        bool divActorHasHist = actorHasHistory;
        bool divOppHasHist = oppHasHistory;
        if (actorBridge != null)
            actorBridge.CloneSession(rootActorSession ?? "", probeActSes, requireSrc: actorHasHistory);
        if (oppBridge != null)
            oppBridge.CloneSession(rootOppSession ?? "", probeOppSes, requireSrc: oppHasHistory);

        try
        {
            var curA = new V8PlanCursor { PlanId = planA?.PlanId ?? "planA" };
            IV8FallbackController actFallback = actorBridge != null
                ? actorBridge.CreateScopedController(probeActSes, null, null)
                : _executor.FallbackController;
            IV8FallbackController oppCtrl = oppBridge != null
                ? oppBridge.CreateScopedController(probeOppSes, null, null)
                : _executor.OpponentController;

            int PeekBaseline(MatchRunner mr, List<PlayerAction> lg, int rngSeed, string srcSes, bool srcHasHist)
            {
                if (actorBridge == null)
                    return _executor.FallbackController.ChooseActionIndex(mr, lg, new Random(rngSeed));
                string peekSes = $"{srcSes}_peek";
                actorBridge.CloneSession(srcSes, peekSes, requireSrc: srcHasHist);
                try
                {
                    return actorBridge.CreateScopedController(peekSes, null, null).ChooseActionIndex(mr, lg, new Random(rngSeed));
                }
                finally
                {
                    actorBridge.DropSession(peekSes);
                }
            }

            var probeHistory = new List<V8ActorStateSnapshot>();
            var beforeA = curA.Clone();
            var (idxA, equivA, fbA, _, _, _, _) = _executor.SelectActionWithFallback(rootRunner, actor, planA, curA, legal, new Random(baseSeed), new V8NeutralController());
            int idxB = PeekBaseline(rootRunner, legal, baseSeed, probeActSes, divActorHasHist);

            MatchRunner divRunner = rootRunner;
            int divStep = 0;
            if (idxA == idxB)
            {
                var probeState = SamplePublic(rootRunner.State, actor, baseSeed);
                var probeRunner = MatchRunner.AttachPlaying(probeState, rootRunner);
                var probeRng = new Random(baseSeed);
                var probeCur = new V8PlanCursor { PlanId = planA?.PlanId ?? "planA" };

                for (int step = 0; step < 12 && probeRunner.Phase == MatchPhase.Playing; step++)
                {
                    int safety = 0;
                    while (probeRunner.PendingChoice is { } p && ++safety < 32)
                    {
                        bool ours = p.PlayerId == actor;
                        if (ours) probeHistory.Add(V8SampleSerializer.CaptureActorObservableState(probeRunner.State, actor));
                        int[] pick = (ours ? actFallback : oppCtrl).ChoosePendingChoice(probeRunner, p, probeRng);
                        if (!V8PromptMenu.Submit(probeRunner, p, pick)) break;
                        if (ours && actorBridge != null) divActorHasHist = true;
                        if (!ours && oppBridge != null) divOppHasHist = true;
                    }
                    if (probeRunner.PendingChoice != null) break;
                    if (probeRunner.Phase != MatchPhase.Playing) break;

                    var pLegal = Arena.LegalActions(probeRunner);
                    if (pLegal.Count == 0) break;

                    if (probeRunner.ActivePlayer == actor)
                    {
                        var curCopy = probeCur.Clone();
                        int cb = PeekBaseline(probeRunner, pLegal, baseSeed + step, probeActSes, divActorHasHist);
                        var (ca, eqA, fba, _, _, _, _) = _executor.SelectActionWithFallback(probeRunner, actor, planA, curCopy, pLegal, new Random(baseSeed + step), new V8NeutralController());
                        if (fba) break;
                        if (ca != cb)
                        {
                            divRunner = probeRunner;
                            legal = pLegal;
                            idxA = ca;
                            idxB = cb;
                            equivA = eqA;
                            fbA = fba;
                            beforeA = probeCur.Clone();
                            curA = curCopy;
                            divStep = step;
                            break;
                        }
                        probeCur = curCopy;
                        probeHistory.Add(V8SampleSerializer.CaptureActorObservableState(probeRunner.State, actor));
                        if (actorBridge != null)
                        {
                            actFallback.ChooseActionIndex(probeRunner, pLegal, new Random(baseSeed + step));
                            divActorHasHist = true;
                        }
                        if (!probeRunner.Execute(pLegal[ca])) break;
                    }
                    else
                    {
                        int oppAct = oppCtrl.ChooseActionIndex(probeRunner, pLegal, probeRng);
                        if (oppBridge != null) divOppHasHist = true;
                        if (!probeRunner.Execute(pLegal[oppAct])) break;
                    }
                }
            }

            if (fbA || idxA == idxB || (uint)idxA >= legal.Count || (uint)idxB >= legal.Count)
                return (new V8FirstDivergenceResult(divStep, idxA, idxB, "", "", null, null, null, null, 0, 0, "unknown"), null, new List<V8HiddenMetaRecord>());

            var (divRes, divHidden) = CompareFirstDivergencePaired(
                divRunner, actor, idxA, idxB, pairedWorlds, baseSeed, rootId, $"{rootId}_fdiv", divStep,
                probeActSes, probeOppSes, divActorHasHist, divOppHasHist);

            var stateSnap = V8SampleSerializer.CaptureActorObservableState(divRunner.State, actor);
            var legalFeats = V8SampleSerializer.CaptureLegalActions(divRunner.State, legal);

            // Attribute a single forced move, never label B's move as execution of A's graph.
            var (chosenFinal, other, prefer) = AlignDecision(idxA, idxB, divRes.DeltaAminusB);
            bool execValid = prefer && divRes.Status == "verified";
            bool swapped = chosenFinal == idxB;
            var decision = SingleDecision($"{rootId}_decision", rulesHash, divRunner.State, legal[chosenFinal]);
            var alternative = SingleDecision($"{rootId}_alternative", rulesHash, divRunner.State, legal[other]);
            var equivFinal = execValid ? new List<int> { chosenFinal } : new();
            float? deltaFinal = divRes.DeltaAminusB is float d ? Math.Abs(d) : null;
            float? outcomeFinal = swapped ? divRes.MeanOutcomeB : divRes.MeanOutcomeA;
            string winnerTag = !execValid ? "winner=masked" : swapped ? "winner=B_replan" : "winner=A";

            var sample = new V8SampleRecord
            {
                SampleId = $"{rootId}_fdiv",
                RootId = rootId,
                ParentGame = parentGame,
                RulesHash = rulesHash,
                ParentRulesHash = parentRulesHash,
                RuleNamespace = "kernel_v3",
                StudentModelId = studentModelId,
                StudentCkptSha256 = studentCkptSha,
                OpponentVersion = opponentVersion,
                OpponentCkptSha256 = opponentCkptSha,
                ControlMode = controlMode,
                Split = split,
                EvidenceKind = "natural_paired",
                ComparisonKind = "first_divergence",
                FirstStepLegal = divRes.ValidWorlds > 0,
                PlanPrefixCompleted = divRes.ValidWorlds > 0,
                FullPlanCompleted = divRes.Status == "verified",
                UsedFallback = false,
                FallbackReason = "",
                OutcomeComparable = divRes.Status == "verified",
                ExecLabelValid = execValid,
                ObservationHistory = new() { $"div_step={divStep}", $"turn={stateSnap.TurnNumber}" },
                ActorState = stateSnap,
                PlanGraph = decision,
                CompetingPlanGraph = alternative,
                Bindings = decision.Nodes.SelectMany(n => n.Bindings).ToList(),
                Cursor = new V8PlanCursor { PlanId = decision.PlanId },
                LegalSet = legalFeats,
                EquivActionIndices = equivFinal,
                Chosen = chosenFinal,
                ObservedEvents = new List<string> { $"divA={divRes.ActionKeyA}", $"divB={divRes.ActionKeyB}", $"valid_pairs={divRes.ValidWorlds}", winnerTag },
                SourceCursorBefore = beforeA, PrefixStates = probeHistory,
                PairId = $"{rootId}_fdiv",
                Outcome = outcomeFinal,
                Delta = deltaFinal,
                Status = divRes.Status,
                BuildTargets = new V8BuildTargets(new List<string>(), new List<string>()),
            };

            return (divRes, sample, divHidden);
        }
        finally
        {
            actorBridge?.DropSession(probeActSes);
            oppBridge?.DropSession(probeOppSes);
        }
    }
    internal static V8PolicyGraph SingleDecision(string id, string hash, BattleState state, PlayerAction action)
        => new()
        {
            PlanId = id, RulesHash = hash, WinMode = V8WinMode.ResourceSetup, DependencyDepth = 1,
            Nodes = new() { new() { NodeId = 0, Kind = V8NodeKind.Root }, V8ConstraintSolver.BoundAction(action, state, 1, 0) },
            OrderEdges = new() { new() { FromNodeId = 0, ToNodeId = 1 } },
        };

    /// <summary>
    /// First-Divergence Single-Step Attribution (Section 5, aligned engine RNG):
    /// Forces two distinct legal first actions at I, then hands BOTH arms to the
    /// exact same frozen controller + equal budget + identical engine RNG stream.
    /// </summary>
    public (V8FirstDivergenceResult Result, List<V8HiddenMetaRecord> HiddenMeta) CompareFirstDivergencePaired(
        MatchRunner rootRunner,
        int actor,
        int actionIndexA,
        int actionIndexB,
        int pairedWorlds,
        int baseSeed,
        string rootId,
        string pairId,
        int divergenceStepIndex = 0,
        string rootActorSession = null,
        string rootOppSession = null,
        bool actorHasHistory = false,
        bool oppHasHistory = false)
    {
        var legal = Arena.LegalActions(rootRunner);
        if ((uint)actionIndexA >= legal.Count || (uint)actionIndexB >= legal.Count || actionIndexA == actionIndexB)
            throw new ArgumentException("First-divergence requires two distinct valid legal action indices.");

        var actA = legal[actionIndexA];
        var actB = legal[actionIndexB];
        string keyA = V8PlanExecutor.FormatActionKey(actA);
        string keyB = V8PlanExecutor.FormatActionKey(actB);

        var hiddenMeta = new List<V8HiddenMetaRecord>(pairedWorlds);
        var deltas = new List<double>(pairedWorlds);
        double sumA = 0.0, sumB = 0.0;
        int valid = 0, truncated = 0;

        var actorBridge = GetBridgeForSeat(actor);
        var oppBridge = GetBridgeForSeat(1 - actor);

        for (int w = 0; w < pairedWorlds; w++)
        {
            int worldSeed = V8Seeds.Mix(baseSeed, w, 0x73D1);
            int rolloutSeed = V8Seeds.Mix(baseSeed, w, 0x41B9);
            int engSeed = rolloutSeed == 0 ? 1 : rolloutSeed;

            var (baseWorld, oppHandIds, deckHash) = SampleUnseenFutureWorld(rootRunner, actor, worldSeed);
            var worldA = MatchRunner.AttachPlaying(baseWorld.State.CloneFastExact(engSeed), baseWorld);
            var worldB = MatchRunner.AttachPlaying(baseWorld.State.CloneFastExact(engSeed), baseWorld);

            string sesA = $"{pairId}_div_w{w}_A_s{actor}";
            string sesB = $"{pairId}_div_w{w}_B_s{actor}";
            string sesAOpp = $"{pairId}_div_w{w}_A_s{1 - actor}";
            string sesBOpp = $"{pairId}_div_w{w}_B_s{1 - actor}";
            IV8FallbackController ctrlA = null, ctrlB = null, oppCtrlA = null, oppCtrlB = null;
            if (actorBridge != null)
            {
                actorBridge.CloneSession(rootActorSession ?? "", sesA, requireSrc: actorHasHistory);
                actorBridge.CloneSession(rootActorSession ?? "", sesB, requireSrc: actorHasHistory);
                ctrlA = actorBridge.CreateScopedController(sesA, null, null);
                ctrlB = actorBridge.CreateScopedController(sesB, null, null);
            }
            if (oppBridge != null)
            {
                oppBridge.CloneSession(rootOppSession ?? "", sesAOpp, requireSrc: oppHasHistory);
                oppBridge.CloneSession(rootOppSession ?? "", sesBOpp, requireSrc: oppHasHistory);
                oppCtrlA = oppBridge.CreateScopedController(sesAOpp, null, null);
                oppCtrlB = oppBridge.CreateScopedController(sesBOpp, null, null);
            }

            V8RolloutSummary resA, resB;
            try
            {
                resA = _executor.RolloutToEnd(worldA, actor, null, null, new Random(rolloutSeed), _maxRolloutDecisions, forcedFirstAction: actA, overrideActorFallback: ctrlA, overrideOpponentController: oppCtrlA);
                resB = _executor.RolloutToEnd(worldB, actor, null, null, new Random(rolloutSeed), _maxRolloutDecisions, forcedFirstAction: actB, overrideActorFallback: ctrlB, overrideOpponentController: oppCtrlB);
            }
            finally
            {
                if (actorBridge != null)
                {
                    actorBridge.DropSession(sesA);
                    actorBridge.DropSession(sesB);
                }
                if (oppBridge != null)
                {
                    oppBridge.DropSession(sesAOpp);
                    oppBridge.DropSession(sesBOpp);
                }
            }

            hiddenMeta.Add(new V8HiddenMetaRecord
            {
                Stage = "divergence", EngineSeed = engSeed,
                ArmA = V8ArmReceipt.From(keyA, resA), ArmB = V8ArmReceipt.From(keyB, resB),
                SampleId = $"{pairId}_div_w{w}",
                RootId = rootId,
                PairId = pairId,
                WorldSeed = worldSeed,
                HiddenOpponentHandIds = oppHandIds,
                HiddenDeckOrderHash = deckHash,
                PairedWorldCount = pairedWorlds,
                VerificationNotes = new() { $"scope={TrialScope}", $"engine_seed={engSeed}",
                    $"divA={resA.Status}", $"divB={resB.Status}", $"outcomeA={resA.Outcome}", $"outcomeB={resB.Outcome}" },
            });

            if (resA.Status == "verified" && resB.Status == "verified" && resA.Outcome.HasValue && resB.Outcome.HasValue)
            {
                sumA += resA.Outcome.Value;
                sumB += resB.Outcome.Value;
                deltas.Add(resA.Outcome.Value - resB.Outcome.Value);
                valid++;
            }
            else
            {
                truncated++;
            }
        }

        if (valid == 0 || truncated > 0)
        {
            return (new V8FirstDivergenceResult(divergenceStepIndex, actionIndexA, actionIndexB, keyA, keyB, null, null, null, null, valid, truncated, "unknown"), hiddenMeta);
        }

        double meanDelta = deltas.Average();
        return (new V8FirstDivergenceResult(
            DivergenceStepIndex: divergenceStepIndex,
            ActionIndexA: actionIndexA,
            ActionIndexB: actionIndexB,
            ActionKeyA: keyA,
            ActionKeyB: keyB,
            MeanOutcomeA: (float)(sumA / valid),
            MeanOutcomeB: (float)(sumB / valid),
            DeltaAminusB: (float)meanDelta,
            Ci95HalfWidth: ComputeCi95(deltas, meanDelta),
            ValidWorlds: valid,
            TruncatedWorlds: truncated,
            Status: "verified"), hiddenMeta);
    }

    /// <summary>
    /// Section 7 Two-Stage Root Budget Evaluator:
    /// Filters verified-executable candidates, screens up to 4 on `screenWorlds`,
    /// then advances the top 2 finalists to `finalWorlds` paired futures.
    /// Records explicit execution/fallback flags and real execution trace (P0-03).
    /// </summary>
    public (V8SampleRecord PairedSample, List<V8HiddenMetaRecord> HiddenMeta) EvaluateRootCandidatesTwoStage(
        MatchRunner rootRunner,
        int actor,
        List<V8BindingResult> candidates,
        string rootId,
        string parentGame,
        string rulesHash,
        string parentRulesHash,
        int baseSeed,
        int screenWorlds = 4,
        int finalWorlds = 16,
        string evidenceKind = "natural_paired",
        string studentModelId = "v8_neutral_0",
        string studentCkptSha = "",
        string opponentVersion = "v8_neutral_0",
        string opponentCkptSha = "",
        string controlMode = "neutral",
        string split = "train",
        string rootActorSession = null,
        string rootOppSession = null,
        bool actorHasHistory = false,
        bool oppHasHistory = false)
    {
        if (candidates == null || candidates.Count < 2) return (null, new List<V8HiddenMetaRecord>());

        var legal = Arena.LegalActions(rootRunner);
        var stateSnap = V8SampleSerializer.CaptureActorObservableState(rootRunner.State, actor);
        var legalFeats = V8SampleSerializer.CaptureLegalActions(rootRunner.State, legal);
        var actorBridge = GetBridgeForSeat(actor);
        var oppBridge = GetBridgeForSeat(1 - actor);

        candidates = candidates.Where(c => c.IsVerifiedExecutable && V8ConstraintSolver.OpeningKey(c.Plan, legal) != "").ToList();
        if (candidates.Select(c => V8ConstraintSolver.OpeningKey(c.Plan, legal)).Distinct().Count() < 2)
            return (null, new());
        // When an actor bridge is active, score candidate plans with that seat's OWN bridge & prefix session (P0-01/P0-06).
        List<V8BindingResult> orderedCandidates;
        float[] studentScores = null;
        if (actorBridge != null)
        {
            var poolCands = candidates.Take(12).ToList();
            var rankCursor = new V8PlanCursor { PlanId = "rank_probe" };
            var (sc, _) = actorBridge.RankCandidates(
                stateSnap,
                poolCands.Select(c => c.Plan).ToList(),
                rankCursor,
                legalFeats,
                sessionId: rootActorSession ?? $"{rootId}_rank");
            studentScores = sc;
            orderedCandidates = poolCands
                .Select((c, idx) => (Cand: c, Score: idx < sc.Length ? sc[idx] : 0f))
                .OrderByDescending(x => x.Cand.IsVerifiedExecutable)
                .ThenByDescending(x => x.Score)
                .Select(x => x.Cand)
                .ToList();
        }
        else
        {
            orderedCandidates = candidates
                .OrderByDescending(c => c.IsVerifiedExecutable)
                .ToList();
        }

        // Reserve two distinct observable, independently proposed routes; use the
        // remaining slots for neural ranking and one reverse-regressed dependency.
        var selected = candidates.Where(x => x.Plan.PlanId.StartsWith("visible_", StringComparison.Ordinal))
            .DistinctBy(c => V8ConstraintSolver.OpeningKey(c.Plan, legal)).Take(2).ToList();
        selected.AddRange(orderedCandidates.Where(x => x.Plan.PlanId.StartsWith("neural_pair_",StringComparison.Ordinal)).Take(1));
        selected.AddRange(candidates.Where(c => c.Plan.PlanId.StartsWith("repair_", StringComparison.Ordinal)).Take(1));
        selected.AddRange(orderedCandidates.Where(c => c.Plan.ResourceDeps.Count != 0 && !selected.Contains(c)).Take(1));
        foreach (var c in orderedCandidates)
            if (!selected.Any(x => V8ConstraintSolver.OpeningKey(x.Plan, legal) == V8ConstraintSolver.OpeningKey(c.Plan, legal)))
                selected.Add(c);
        orderedCandidates = selected.Concat(orderedCandidates).Distinct().Take(4).ToList();

        // Stage 1: Screen all candidates (up to 4) on `screenWorlds` shared paired worlds with isolated per-seat sessions.
        int candCount = orderedCandidates.Count;
        var scores = new double[candCount];
        var counts = new int[candCount];
        var allHidden = new List<V8HiddenMetaRecord>();

        for (int w = 0; w < screenWorlds; w++)
        {
            int worldSeed = V8Seeds.Mix(baseSeed, w, 0x1A2B);
            int rolloutSeed = V8Seeds.Mix(baseSeed, w, 0x3C4D);
            int engSeed = rolloutSeed == 0 ? 3 : rolloutSeed;
            var (baseWorld, _, _) = SampleUnseenFutureWorld(rootRunner, actor, worldSeed);

            for (int c = 0; c < candCount; c++)
            {
                var st = baseWorld.State.CloneFastExact(engSeed);
                var mr = MatchRunner.AttachPlaying(st, baseWorld);
                var cur = new V8PlanCursor { PlanId = orderedCandidates[c].Plan.PlanId };
                string sesC = $"{rootId}_scr_w{w}_c{c}_s{actor}";
                string sesCOpp = $"{rootId}_scr_w{w}_c{c}_s{1 - actor}";
                IV8FallbackController actCtrl = null, oppCtrl = null;
                if (actorBridge != null)
                {
                    actorBridge.CloneSession(rootActorSession ?? "", sesC, requireSrc: actorHasHistory);
                    actCtrl = actorBridge.CreateScopedController(sesC, orderedCandidates[c].Plan, cur);
                }
                if (oppBridge != null)
                {
                    oppBridge.CloneSession(rootOppSession ?? "", sesCOpp, requireSrc: oppHasHistory);
                    oppCtrl = oppBridge.CreateScopedController(sesCOpp);
                }
                V8RolloutSummary res;
                try
                {
                    res = _executor.RolloutToEnd(mr, actor, orderedCandidates[c].Plan, cur, new Random(rolloutSeed), _maxRolloutDecisions,
                        overrideActorFallback: actCtrl, overrideOpponentController: oppCtrl);
                }
                finally
                {
                    if (actorBridge != null) actorBridge.DropSession(sesC);
                    if (oppBridge != null) oppBridge.DropSession(sesCOpp);
                }
                allHidden.Add(new() { RootId = rootId, PairId = $"{rootId}_screen",
                    Stage = "screen", EngineSeed = engSeed, ArmA = V8ArmReceipt.From(orderedCandidates[c].Plan.PlanId, res),
                    SampleId = $"{rootId}_scr_{w}_{c}", WorldSeed = worldSeed,
                    VerificationNotes = new() { $"plan={orderedCandidates[c].Plan.PlanId}", $"scope={TrialScope}",
                        $"engine_seed={engSeed}", $"full={res.FullPlanCompleted}", $"reason={res.FallbackReason}",
                        $"steps={res.Trace.Count(t => !t.UsedFallback)}", $"status={res.Status}" } });
                if (CompleteTrial(res))
                {
                    scores[c] += res.Outcome.Value;
                    counts[c]++;
                }
            }
        }

        var ranked = Enumerable.Range(0, candCount)
            .OrderByDescending(c => counts[c] == screenWorlds && counts[c] > 0)
            .ThenByDescending(c => counts[c] > 0 ? scores[c] / counts[c] : -1.0)
            .DistinctBy(c => V8ConstraintSolver.OpeningKey(orderedCandidates[c].Plan, legal)).ToArray();
        if (ranked.Length < 2 || counts[ranked[1]] != screenWorlds || screenWorlds <= 0)
            return (null, allHidden);
        var finalistA = orderedCandidates[ranked[0]];
        var finalistB = orderedCandidates[ranked[1]];

        string pairId = $"{rootId}_pair";
        var (pairRes, pairHidden) = ComparePlansPaired(
            rootRunner, actor, finalistA.Plan, finalistB.Plan,
            finalWorlds, V8Seeds.Mix(baseSeed, 997), rootId, pairId,
            rootActorSession: rootActorSession, rootOppSession: rootOppSession,
            actorHasHistory: actorHasHistory, oppHasHistory: oppHasHistory);
        allHidden.AddRange(pairHidden);

        // CRITICAL (P0-03): When Plan B wins, swap ALL evidence atomically (plan, delta, outcome,
        // completion flags, fallback reason, and representative trace). On exact ties (|delta| <= 1e-6),
        // mark execLabelValid=false so ties NEVER bias L_exec toward arbitrary slot A.
        bool bWon = pairRes.DeltaAminusB.HasValue && pairRes.DeltaAminusB.Value < -1e-6f;
        bool isTie = pairRes.DeltaAminusB.HasValue && Math.Abs(pairRes.DeltaAminusB.Value) <= 1e-6f;
        var execTarget = bWon ? finalistB : finalistA;
        var competing = bWon ? finalistA : finalistB;
        float? alignedDelta = bWon && pairRes.DeltaAminusB.HasValue ? -pairRes.DeltaAminusB.Value : pairRes.DeltaAminusB;
        float? alignedOutcome = bWon ? pairRes.MeanOutcomeB : pairRes.MeanOutcomeA;
        bool winPrefixDone = bWon ? pairRes.PlanBPrefixCompleted : pairRes.PlanAPrefixCompleted;
        bool winFullDone = bWon ? pairRes.PlanBFullCompleted : pairRes.PlanAFullCompleted;
        bool winUsedFb = bWon ? pairRes.PlanBUsedFallback : pairRes.PlanAUsedFallback;
        string winFbReason = bWon ? pairRes.PlanBFallbackReason : pairRes.PlanAFallbackReason;
        var winTrace = bWon ? pairRes.RepresentativeTraceB : pairRes.RepresentativeTraceA;

        var probeCursor = new V8PlanCursor { PlanId = execTarget.Plan.PlanId };
        var (chosenIdx, equivIdx, usedFb, fbReason, _, _, _) =
            _executor.SelectActionWithFallback(rootRunner, actor, execTarget.Plan, probeCursor, legal,
                new Random(baseSeed), new V8NeutralController());

        bool outcomeComparable = pairRes.Status == "verified" && alignedDelta.HasValue;
        var witness = winTrace.FirstOrDefault(t => !t.UsedFallback && t.EngineAccepted);
        bool execLabelValid = outcomeComparable && !usedFb && !isTie && equivIdx.Length > 0 &&
            !winUsedFb && winFullDone && witness?.ChosenLegalIndex == chosenIdx && witness.CursorBefore != null;

        var obsEvents = new List<string>
        {
            $"legal_count={legal.Count}",
            $"valid_pairs={pairRes.ValidWorlds}",
            $"truncated_pairs={pairRes.TruncatedWorlds}",
            $"winner={(!outcomeComparable ? "unresolved" : isTie ? "tie" : bWon ? "B" : "A")}",
        };
        if (studentScores != null && studentScores.Length > 0)
            obsEvents.Add($"student_rank_scores={string.Join(",", studentScores.Select(s => s.ToString("F4")))}");

        var sample = new V8SampleRecord
        {
            SampleId = $"{rootId}_s0",
            RootId = rootId,
            ParentGame = parentGame,
            RulesHash = rulesHash,
            ParentRulesHash = parentRulesHash,
            RuleNamespace = "kernel_v3",
            StudentModelId = studentModelId,
            StudentCkptSha256 = studentCkptSha,
            OpponentVersion = opponentVersion,
            OpponentCkptSha256 = opponentCkptSha,
            ControlMode = controlMode,
            Split = split,
            EvidenceKind = evidenceKind,
            ComparisonKind = "whole_plan",
            FirstStepLegal = !usedFb && execTarget.IsVerifiedExecutable,
            PlanPrefixCompleted = winPrefixDone,
            FullPlanCompleted = winFullDone,
            UsedFallback = usedFb || winUsedFb,
            FallbackReason = usedFb ? fbReason : (isTie ? "paired_tie_no_exec_pref" : winFbReason),
            OutcomeComparable = outcomeComparable,
            ExecLabelValid = execLabelValid,
            ExecTrace = winTrace,
            ObservationHistory = new List<string> { $"turn={stateSnap.TurnNumber}", $"life={stateSnap.OwnLeaderLife}v{stateSnap.EnemyLeaderLife}" },
            ActorState = stateSnap,
            PlanGraph = execTarget.Plan,
            CompetingPlanGraph = competing.Plan,
            Bindings = execTarget.Plan.Nodes.SelectMany(n => n.Bindings).ToList(),
            Cursor = witness?.CursorBefore ?? new V8PlanCursor { PlanId = execTarget.Plan.PlanId },
            LegalSet = legalFeats,
            EquivActionIndices = execLabelValid ? equivIdx.ToList() : new List<int>(),
            Chosen = Math.Max(0, chosenIdx),
            ObservedEvents = obsEvents,
            PairId = pairId,
            Outcome = alignedOutcome,
            Delta = alignedDelta,
            Status = pairRes.Status,
            BuildTargets = new V8BuildTargets(
                FeasibleProviderIds: execTarget.FeasibleProviderIds,
                ConflictReasons: execTarget.ConflictReasons),
        };

        return (sample, allHidden);
    }

    private static float? ComputeCi95(List<double> values, double mean)
    {
        if (values.Count < 2) return null;
        double varSum = 0.0;
        foreach (double v in values)
        {
            double d = v - mean;
            varSum += d * d;
        }
        double std = Math.Sqrt(varSum / (values.Count - 1));
        return (float)(1.96 * std / Math.Sqrt(values.Count));
    }

}
