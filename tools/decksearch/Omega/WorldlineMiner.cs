using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// Offline high-quality winning-worldline miner (v54):
/// Fixed deck order + value-guided intra-turn mini-beam dynamic opponent (oppBeam) +
/// lossless TurnStateSignature deduplication + low-prior-reliance intra-turn wide expansion
/// (action-kind stratified + stochastic low-prior exploration + value-rescued & diversity frontier) +
/// multi-turn beam search + unseen-shuffle robustness gate against the dynamic opponent.
/// Exports verified comeback/combo trajectories to OTRAJ010 (.otraj) with zero human data or deck shaping.
/// </summary>
internal static class WorldlineMiner
{
    private sealed class BeamNode
    {
        public required MatchRunner Runner;
        public required PublicHandTracker Tracker;
        public required List<List<ActionKey>> PlanTurnActions;
        public required List<TrajectoryStepRecord> RecordedSteps;
        public double Score;
        public int LowPriorHits;
        public bool UsedDeepLowPrior;
    }

    private sealed class OppBeamNode
    {
        public required MatchRunner Runner;
        public required PublicHandTracker Tracker0;
        public required PublicHandTracker OppTracker;
        public double Score;
    }

    public static int Run(
        string rnetPath,
        int numRoots,
        int beamWidth,
        int horizonTurns,
        string outOtrajPath,
        int workers = 8,
        int seedOffset = 0,
        int oppBeam = 3)
    {
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        int wCount = Math.Clamp(workers, 1, 32);
        var workerPools = new CardPoolRuntime[wCount];
        Parallel.For(0, wCount, i => workerPools[i] = settings.LoadPool(gameRoot));
        var workerViews = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var masterPool = workerPools[0];
        var encoder = new OmegaEncoder(masterPool);
        var ladder = OmegaTrainingPipeline.LoadCuratedLadderDecks(gameRoot, masterPool, workerViews[0], settings);
        using var inf = new NativeSimdInferencer(rnetPath);

        outOtrajPath ??= Path.ChangeExtension(rnetPath, null) + "_worldlines.otraj";
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outOtrajPath))!);

        Console.WriteLine($"[WorldlineMiner] START v54 rnet={Path.GetFileName(rnetPath)} roots={numRoots} beam={beamWidth} horizon={horizonTurns} workers={wCount} seedOffset={seedOffset} oppBeam={oppBeam} startTurn=1 out={outOtrajPath}");
        Console.Out.Flush();

        int rootsProbed = 0;
        int baselineLosses = 0;
        int worldlinesFound = 0;
        int robustVerified = 0;
        int lowPriorExported = 0;
        int exportedEpisodes = 0;
        int exportedSteps = 0;
        int completedRoots = 0;

        using var fs = new FileStream(outOtrajPath, FileMode.Create, FileAccess.Write, FileShare.Read);
        using var bw = new BinaryWriter(fs);
        object writeLock = new();

        int slotCounter = -1;
        var po = new ParallelOptions { MaxDegreeOfParallelism = wCount };
        Parallel.For(0, numRoots, po, () => Interlocked.Increment(ref slotCounter) % wCount, (seedIdx, _, slot) =>
        {
            var pool = workerPools[slot];
            var view = workerViews[slot];
            int globalIdx = seedIdx + seedOffset;
            var ownDeck = ladder[((globalIdx % ladder.Count) + ladder.Count) % ladder.Count];
            var oppDeck = ladder[(((globalIdx * 7 + 3) % ladder.Count) + ladder.Count) % ladder.Count];
            int matchSeed = 910000 + globalIdx * 131;
            int firstPlayer = ((globalIdx % 2) + 2) % 2;

            var state = pool.CreateBattleState(matchSeed, view, loadInstalledContent: false, captureBattleLogs: false);
            var runner = new MatchRunner(state);
            var a0 = new GumbelSearchPilot(pool, encoder, inf, ownDeck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);
            var a1 = new GumbelSearchPilot(pool, encoder, inf, oppDeck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);
            var trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };

            runner.StartWithProfiles(firstPlayer, ownDeck.Deck, ownDeck.Profile, oppDeck.Deck, oppDeck.Profile);
            int og = 0;
            while (runner.PendingChoice is { } op && og++ < 16)
                if (!runner.SubmitChoice(op.ChoiceId, op.Candidates.Take(Math.Max(1, op.MinSelect)).ToArray())) break;
            trackers[0].RecordPreMulliganHand(state);
            trackers[1].RecordPreMulliganHand(state);
            runner.Mulligan(0, Array.Empty<RuntimeEntity>());
            runner.Mulligan(1, Array.Empty<RuntimeEntity>());
            runner.ConfirmMulligan();
            trackers[0].RecordPostMulliganHand(state);
            trackers[1].RecordPostMulliganHand(state);

            // Start mining right from our Turn 1 (if going second, let opponent take their T1 with dynamic response)
            if (runner.Phase == MatchPhase.Playing && runner.ActivePlayer == 1)
            {
                (runner, trackers[0]) = StepStrongOpponentTurn(runner, trackers[0], a0, a1, encoder, inf, oppBeam, Seeds.Combine(matchSeed, 17));
                state = runner.State;
            }
            int guard = 0;
            while (runner.Phase == MatchPhase.Playing && guard++ < 80)
            {
                if (runner.PendingChoice is { } pr)
                {
                    var ag = pr.PlayerId == 0 ? a0 : a1;
                    var ans = ag.AnswerPendingChoice(runner, pr, trackers[pr.PlayerId]);
                    if (!runner.SubmitChoice(pr.ChoiceId, ans)) break;
                    continue;
                }
                if (runner.ActivePlayer == 0 && state.PlayerTurnNumber(0) >= 1)
                    break;
                var act = SelectBareAction(runner, encoder, inf, trackers[runner.ActivePlayer], runner.ActivePlayer);
                if (act == null || !runner.Execute(act)) break;
                trackers[0].Sync(state);
                trackers[1].Sync(state);
            }

            if (runner.Phase == MatchPhase.Playing && runner.ActivePlayer == 0 && !runner.IsWaitingForInput)
            {
                Interlocked.Increment(ref rootsProbed);
                int baseWinner = PlayBaselineToEnd(state.CloneFastExact(matchSeed + 1), runner, trackers[0].CloneForRollout(), a0, a1, encoder, inf, oppBeam, matchSeed + 2);
                if (baseWinner != 0)
                {
                    Interlocked.Increment(ref baselineLosses);
                    var winningNode = MineWinningWorldline(runner, trackers[0], a0, a1, encoder, inf, encoder.NumCards, beamWidth, horizonTurns, oppBeam, matchSeed);
                    if (winningNode != null)
                    {
                        Interlocked.Increment(ref worldlinesFound);

                        int unseenWins = 0;
                        const int verifyWorlds = 4;
                        for (int vw = 0; vw < verifyWorlds; vw++)
                        {
                            var wState = GumbelSearchPilot.CloneSearchWorld(runner.State, viewer: 0, Seeds.Combine(matchSeed, 5000 + vw), null, null, null);
                            var wRunner = MatchRunner.AttachPlaying(wState, runner);
                            var wTracker = trackers[0].CloneForRollout();
                            int replayTurns = Math.Min(4, winningNode.PlanTurnActions.Count);
                            bool diverged = false;
                            for (int rt = 0; rt < replayTurns && !diverged && wRunner.Phase == MatchPhase.Playing; rt++)
                            {
                                foreach (var ak in winningNode.PlanTurnActions[rt])
                                {
                                    if (wRunner.Phase != MatchPhase.Playing || wRunner.ActivePlayer != 0) break;
                                    var act = Arena.SmartLegalActions(wRunner, capForFixedPolicy: false).FirstOrDefault(a => ActionKey.From(a) == ak);
                                    if (act == null || !wRunner.Execute(act)) { diverged = true; break; }
                                    while (wRunner.PendingChoice is { } p)
                                    {
                                        var ag = p.PlayerId == 0 ? a0 : a1;
                                        var ans = ag.AnswerPendingChoice(wRunner, p, wTracker);
                                        if (!wRunner.SubmitChoice(p.ChoiceId, ans)) break;
                                    }
                                    wTracker.Sync(wRunner.State);
                                }
                                if (!diverged && wRunner.Phase == MatchPhase.Playing && wRunner.ActivePlayer == 1)
                                {
                                    (wRunner, wTracker) = StepStrongOpponentTurn(wRunner, wTracker, a0, a1, encoder, inf, oppBeam, Seeds.Combine(matchSeed, 6000 + vw * 31 + rt));
                                    wState = wRunner.State;
                                }
                            }
                            int wWin = wRunner.Phase == MatchPhase.Playing
                                ? PlayBaselineToEnd(wState, wRunner, wTracker, a0, a1, encoder, inf, oppBeam, Seeds.Combine(matchSeed, 7000 + vw))
                                : wState.Winner();
                            if (wWin == 0) unseenWins++;
                        }

                        if (unseenWins >= 2 && winningNode.RecordedSteps.Count > 0)
                        {
                            Interlocked.Increment(ref robustVerified);
                            if (winningNode.UsedDeepLowPrior)
                                Interlocked.Increment(ref lowPriorExported);
                            lock (writeLock)
                            {
                                TrajectorySerializer.AppendMatchSteps(bw, winningNode.RecordedSteps, winner: 0, numCards: encoder.NumCards, episodeId: matchSeed);
                                bw.Flush();
                                exportedEpisodes++;
                                exportedSteps += winningNode.RecordedSteps.Count;
                            }
                        }
                    }
                }
            }

            int done = Interlocked.Increment(ref completedRoots);
            if (done % 5 == 0 || done == numRoots)
            {
                double secs = Math.Max(0.1, sw.Elapsed.TotalSeconds);
                lock (writeLock)
                {
                    Console.WriteLine($"[WorldlineMiner] progress {done}/{numRoots} ({done / secs * 60.0:F1} roots/min) baseLosses={baselineLosses} found={worldlinesFound} robust={robustVerified} lowPrior={lowPriorExported} exported={exportedEpisodes} ({exportedSteps} steps) elapsed={secs:F1}s");
                    Console.Out.Flush();
                }
            }
            return slot;
        }, _ => { });

        Console.WriteLine($"[WorldlineMiner] DONE v54 roots={rootsProbed} baseLosses={baselineLosses} found={worldlinesFound} robust={robustVerified} lowPrior={lowPriorExported} exportedEpisodes={exportedEpisodes} exportedSteps={exportedSteps} elapsed={sw.Elapsed.TotalSeconds:F1}s out={outOtrajPath}");
        Console.Out.Flush();
        return 0;
    }

    private static int PlayBaselineToEnd(
        BattleState state,
        MatchRunner templateRunner,
        PublicHandTracker tracker0,
        GumbelSearchPilot a0,
        GumbelSearchPilot a1,
        OmegaEncoder encoder,
        NativeSimdInferencer inf,
        int oppBeam,
        int seed)
    {
        var r = MatchRunner.AttachPlaying(state, templateRunner);
        var tr0 = tracker0;
        var tr1 = new PublicHandTracker(1);
        int guard = 0;
        int oppTurns = 0;
        while (r.Phase == MatchPhase.Playing && guard++ < 400)
        {
            if (r.PendingChoice is { } pr)
            {
                var ag = pr.PlayerId == 0 ? a0 : a1;
                var ans = ag.AnswerPendingChoice(r, pr, pr.PlayerId == 0 ? tr0 : tr1);
                if (!r.SubmitChoice(pr.ChoiceId, ans)) break;
                continue;
            }
            if (r.ActivePlayer == 1 && oppBeam >= 2)
            {
                (r, tr0) = StepStrongOpponentTurn(r, tr0, a0, a1, encoder, inf, oppBeam, Seeds.Combine(seed, ++oppTurns * 43));
                state = r.State;
                tr1.Sync(state);
                continue;
            }
            var act = SelectBareAction(r, encoder, inf, r.ActivePlayer == 0 ? tr0 : tr1, r.ActivePlayer);
            if (act == null || !r.Execute(act)) break;
            tr0.Sync(state);
            tr1.Sync(state);
        }
        return state.Winner();
    }

    private static BeamNode? MineWinningWorldline(
        MatchRunner rootRunner,
        PublicHandTracker rootTracker,
        GumbelSearchPilot a0,
        GumbelSearchPilot a1,
        OmegaEncoder encoder,
        NativeSimdInferencer inf,
        int numCards,
        int beamWidth,
        int horizonTurns,
        int oppBeam,
        int seed)
    {
        var beam = new List<BeamNode>
        {
            new()
            {
                Runner = MatchRunner.AttachPlaying(rootRunner.State.CloneFastExact(seed + 10), rootRunner),
                Tracker = rootTracker.CloneForRollout(),
                PlanTurnActions = [],
                RecordedSteps = [],
                Score = 0.5,
                LowPriorHits = 0,
                UsedDeepLowPrior = false,
            }
        };

        int maxPreOppCandidates = Math.Max(beamWidth * 3, 12);

        for (int turn = 0; turn < horizonTurns && beam.Count > 0; turn++)
        {
            var preOppCandidates = new List<BeamNode>(beamWidth * 6);
            var preOppSeen = new HashSet<TurnStateKey128>();

            foreach (var node in beam)
            {
                var endStates = ExpandTurnDeduplicated(node, a0, a1, encoder, inf, numCards, recordPlanTurn: turn < 4, Seeds.Combine(seed, turn * 97 + 13));
                foreach (var es in endStates)
                {
                    if (es.Runner.State.Winner() == 0)
                        return es;
                    if (es.Runner.State.Winner() == 1 || es.Runner.Phase != MatchPhase.Playing)
                        continue;

                    var preSig = TurnStateSignature.Compute(es.Runner.State, 0);
                    if (!preOppSeen.Add(preSig))
                        continue;

                    es.Score = EvaluateWinScoreFor(es.Runner, 0, es.Tracker, encoder, inf);
                    preOppCandidates.Add(es);
                }
            }

            if (preOppCandidates.Count == 0)
                break;

            // Prune pre-opponent turn-endings while preserving both high-value and low-prior/diverse lines
            List<BeamNode> toEvaluateOpp;
            if (preOppCandidates.Count <= maxPreOppCandidates)
            {
                toEvaluateOpp = preOppCandidates;
            }
            else
            {
                int valCap = (maxPreOppCandidates * 2) / 3;
                var picked = preOppCandidates.OrderByDescending(b => b.Score).Take(valCap).ToList();
                var pickedSet = new HashSet<BeamNode>(picked);
                var diverse = preOppCandidates
                    .Where(b => !pickedSet.Contains(b))
                    .OrderByDescending(b => b.Score + Math.Min(b.LowPriorHits, 4) * 0.06 + b.Runner.State.Players[0].Hand.Count * 0.02)
                    .Take(maxPreOppCandidates - picked.Count);
                picked.AddRange(diverse);
                toEvaluateOpp = picked;
            }

            var nextTurnBeam = new List<BeamNode>(toEvaluateOpp.Count);
            var endSeen = new HashSet<TurnStateKey128>();

            for (int ci = 0; ci < toEvaluateOpp.Count; ci++)
            {
                var es = toEvaluateOpp[ci];
                (es.Runner, es.Tracker) = StepStrongOpponentTurn(
                    es.Runner, es.Tracker, a0, a1, encoder, inf, oppBeam, Seeds.Combine(seed, turn * 313 + ci * 19));

                if (es.Runner.State.Winner() == 0)
                    return es;
                if (es.Runner.State.Winner() == 1 || es.Runner.Phase != MatchPhase.Playing)
                    continue;

                var sig = TurnStateSignature.Compute(es.Runner.State, 0);
                if (!endSeen.Add(sig)) continue;

                es.Score = EvaluateWinScoreFor(es.Runner, 0, es.Tracker, encoder, inf);
                nextTurnBeam.Add(es);
            }

            if (nextTurnBeam.Count <= beamWidth)
            {
                beam = nextTurnBeam;
            }
            else if (turn < horizonTurns - 1 && beamWidth >= 4)
            {
                int valSlots = beamWidth - 2;
                var selected = nextTurnBeam.OrderByDescending(b => b.Score).Take(valSlots).ToList();
                var chosenSet = new HashSet<BeamNode>(selected);
                var diverse = nextTurnBeam
                    .Where(b => !chosenSet.Contains(b))
                    .OrderByDescending(b =>
                    {
                        var p0 = b.Runner.State.Players[0];
                        return b.Score + Math.Min(b.LowPriorHits, 6) * 0.05 + p0.Hand.Count * 0.025;
                    })
                    .Take(2);
                selected.AddRange(diverse);
                beam = selected;
            }
            else
            {
                beam = nextTurnBeam.OrderByDescending(b => b.Score).Take(beamWidth).ToList();
            }
        }
        return null;
    }

    private static List<BeamNode> ExpandTurnDeduplicated(
        BeamNode rootNode,
        GumbelSearchPilot a0,
        GumbelSearchPilot a1,
        OmegaEncoder encoder,
        NativeSimdInferencer inf,
        int numCards,
        bool recordPlanTurn,
        int seed)
    {
        var visited = new HashSet<TurnStateKey128> { TurnStateSignature.Compute(rootNode.Runner.State, 0) };
        var startPlan = recordPlanTurn
            ? [.. rootNode.PlanTurnActions, new List<ActionKey>()]
            : rootNode.PlanTurnActions;
        var seedNode = new BeamNode
        {
            Runner = rootNode.Runner,
            Tracker = rootNode.Tracker,
            PlanTurnActions = startPlan,
            RecordedSteps = rootNode.RecordedSteps,
            Score = rootNode.Score,
            LowPriorHits = rootNode.LowPriorHits,
            UsedDeepLowPrior = rootNode.UsedDeepLowPrior,
        };
        var frontier = new List<BeamNode> { seedNode };
        var results = new List<BeamNode>(24);
        const int maxTurnSteps = 12;
        const int maxFrontier = 10;
        var rng = new Random(seed ^ 0x517CC1B7);

        for (int step = 0; step < maxTurnSteps && frontier.Count > 0; step++)
        {
            var next = new List<BeamNode>(frontier.Count * 6);
            foreach (var cur in frontier)
            {
                if (cur.Runner.Phase != MatchPhase.Playing || cur.Runner.ActivePlayer != 0)
                {
                    results.Add(cur);
                    continue;
                }
                var acts = Arena.SmartLegalActions(cur.Runner, capForFixedPolicy: false);
                if (acts.Count == 0) continue;

                var obs = encoder.EncodeFullMainPhase(cur.Runner, acts, 0, cur.Tracker);
                var pred = inf.EvaluateAsync(obs, OmegaOutput.Policy).GetAwaiter().GetResult();

                // Rank all legal actions by policy prior
                var ranked = Enumerable.Range(0, obs.ActionCount)
                    .OrderByDescending(i => pred.PolicyLogits[i])
                    .ToArray();

                var rankOf = new int[obs.ActionCount];
                for (int r = 0; r < ranked.Length; r++)
                    rankOf[ranked[r]] = r;

                // Low-prior-reliance wide action selection (100% general, zero deck heuristics):
                // 1) Top-4 by policy prior
                var chosenIndices = new List<int>(8);
                var chosenMask = new HashSet<int>();
                int topK = Math.Min(4, ranked.Length);
                for (int r = 0; r < topK; r++)
                {
                    if (chosenMask.Add(ranked[r]))
                        chosenIndices.Add(ranked[r]);
                }

                // 2) Action-kind stratified coverage: include top-1 action of EVERY distinct PlayerActionKind
                //    so high-logit attacks never crowd out PlayCard/Evolve/SuperEvolve/Activate/Fuse/EndTurn.
                var coveredKinds = new HashSet<PlayerActionKind>();
                foreach (int idx in chosenIndices)
                    coveredKinds.Add(acts[idx].Kind);
                for (int r = topK; r < ranked.Length; r++)
                {
                    int idx = ranked[r];
                    if (coveredKinds.Add(acts[idx].Kind) && chosenMask.Add(idx))
                        chosenIndices.Add(idx);
                }

                // 3) Low-prior stochastic exploration: sample up to 2 remaining unpicked actions
                //    uniformly (temperature-flat) so low-prior combo enablers/targets can emerge.
                var remaining = new List<int>(ranked.Length);
                for (int r = topK; r < ranked.Length; r++)
                {
                    int idx = ranked[r];
                    if (!chosenMask.Contains(idx))
                        remaining.Add(idx);
                }
                int exploreQuota = Math.Min(2, remaining.Count);
                for (int eq = 0; eq < exploreQuota; eq++)
                {
                    int pickPos = rng.Next(remaining.Count);
                    int idx = remaining[pickPos];
                    remaining.RemoveAt(pickPos);
                    if (chosenMask.Add(idx))
                        chosenIndices.Add(idx);
                }

                foreach (int aIdx in chosenIndices)
                {
                    var chosen = acts[aIdx];
                    var cState = cur.Runner.State.CloneFastExact(Seeds.Combine(seed, step * 64 + aIdx));
                    var cRunner = MatchRunner.AttachPlaying(cState, cur.Runner);
                    var cTracker = cur.Tracker.CloneForRollout();
                    var cAct = Arena.SmartLegalActions(cRunner, capForFixedPolicy: false).FirstOrDefault(a => ActionKey.From(a) == ActionKey.From(chosen));
                    if (cAct == null || !cRunner.Execute(cAct)) continue;
                    while (cRunner.PendingChoice is { } p)
                    {
                        var ag = p.PlayerId == 0 ? a0 : a1;
                        var ans = ag.AnswerPendingChoice(cRunner, p, cTracker);
                        if (!cRunner.SubmitChoice(p.ChoiceId, ans)) break;
                    }
                    cTracker.Sync(cState);

                    var pol = new float[obs.ActionCount];
                    pol[aIdx] = 1f;
                    var rec = new TrajectoryStepRecord(
                        Player: 0,
                        TurnNumber: cur.Runner.State.TurnNumber,
                        OwnLifeNorm: cur.Runner.State.Players[0].Leader.Life / 20f,
                        FoeLifeNorm: cur.Runner.State.Players[1].Leader.Life / 20f,
                        PhaseFlag: 0,
                        Obs: obs,
                        TargetPolicy: pol,
                        TrueOpponentHiddenBag: new byte[numCards],
                        TrueHiddenSlotCards: new short[OmegaEncoder.MaxEntityTokens],
                        Source: LabelSource.Search,
                        PolicyTargetValid: true,
                        PolicyHeadIdx: 0,
                        ChosenActionIdx: (short)aIdx);

                    List<List<ActionKey>> childPlan = cur.PlanTurnActions;
                    if (recordPlanTurn && cur.PlanTurnActions.Count > 0)
                    {
                        childPlan = new List<List<ActionKey>>(cur.PlanTurnActions.Count);
                        for (int pi = 0; pi < cur.PlanTurnActions.Count - 1; pi++)
                            childPlan.Add(cur.PlanTurnActions[pi]);
                        childPlan.Add([.. cur.PlanTurnActions[^1], ActionKey.From(chosen)]);
                    }

                    int priorRank = rankOf[aIdx];
                    var child = new BeamNode
                    {
                        Runner = cRunner,
                        Tracker = cTracker,
                        PlanTurnActions = childPlan,
                        RecordedSteps = [.. cur.RecordedSteps, rec],
                        Score = cur.Score + pred.PolicyLogits[aIdx] * 0.08,
                        LowPriorHits = cur.LowPriorHits + (priorRank >= 2 ? 1 : 0),
                        UsedDeepLowPrior = cur.UsedDeepLowPrior || priorRank >= 3,
                    };

                    if (cState.Winner() == 0 || cRunner.Phase != MatchPhase.Playing || cRunner.ActivePlayer != 0)
                    {
                        results.Add(child);
                        if (cState.Winner() == 0) return results;
                    }
                    else
                    {
                        var sig = TurnStateSignature.Compute(cState, 0);
                        if (visited.Add(sig))
                            next.Add(child);
                    }
                }
            }

            if (next.Count <= maxFrontier)
            {
                frontier = next;
            }
            else
            {
                // Hybrid intra-turn frontier pruning (low-prior-reliance):
                // - 5 slots: prior-guided top score
                // - 3 slots: value-rescued from non-top-5 candidates (lets high-value low-prior lines survive)
                // - 2 slots: seeded random/diverse survivors (lets temporary-dip combo setups survive)
                var nextFrontier = next.OrderByDescending(n => n.Score).Take(5).ToList();
                var keepSet = new HashSet<BeamNode>(nextFrontier);
                var poolRest = next.Where(n => !keepSet.Contains(n)).ToList();

                if (poolRest.Count > 0)
                {
                    // Evaluate Value on up to 8 low-prior / diverse candidates
                    var evalBatch = poolRest
                        .OrderByDescending(n => n.LowPriorHits)
                        .ThenByDescending(n => n.Score)
                        .Take(8)
                        .Select(n => (Node: n, Val: EvaluateWinScoreFor(n.Runner, 0, n.Tracker, encoder, inf)))
                        .OrderByDescending(x => x.Val)
                        .Take(3)
                        .ToList();

                    foreach (var item in evalBatch)
                    {
                        if (keepSet.Add(item.Node))
                            nextFrontier.Add(item.Node);
                    }

                    var remForRand = poolRest.Where(n => !keepSet.Contains(n)).ToList();
                    int randQuota = Math.Min(maxFrontier - nextFrontier.Count, remForRand.Count);
                    for (int rq = 0; rq < randQuota; rq++)
                    {
                        int pos = rng.Next(remForRand.Count);
                        var picked = remForRand[pos];
                        remForRand.RemoveAt(pos);
                        if (keepSet.Add(picked))
                            nextFrontier.Add(picked);
                    }
                }

                frontier = nextFrontier;
            }
        }
        return results;
    }

    private static double EvaluateWinScoreFor(
        MatchRunner runner,
        int targetPlayer,
        PublicHandTracker? trackerForTarget,
        OmegaEncoder encoder,
        NativeSimdInferencer inf)
    {
        int w = runner.State.Winner();
        if (w == targetPlayer) return 1.0;
        if (w == 1 - targetPlayer) return 0.0;
        if (w == -2) return 0.5;
        int active = runner.ActivePlayer;
        var obs = encoder.EncodeStateOnly(runner, active, active == targetPlayer ? trackerForTarget : null);
        var pred = inf.EvaluateAsync(obs, OmegaOutput.Value).GetAwaiter().GetResult();
        return active == targetPlayer ? pred.WinScore : (1.0 - pred.WinScore);
    }

    private static PlayerAction? SelectBareAction(MatchRunner runner, OmegaEncoder encoder, NativeSimdInferencer inf, PublicHandTracker tracker, int player)
    {
        var acts = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
        if (acts.Count == 0) return null;
        if (acts.Count == 1) return acts[0];
        var obs = encoder.EncodeFullMainPhase(runner, acts, player, tracker);
        var pred = inf.EvaluateAsync(obs, OmegaOutput.Policy).GetAwaiter().GetResult();
        int best = Enumerable.Range(0, obs.ActionCount).MaxBy(i => pred.PolicyLogits[i]);
        return acts[best];
    }

    /// <summary>
    /// Stronger dynamic opponent turn response:
    /// Runs a deduplicated intra-turn mini-beam (oppBeam) for player 1, catches immediate lethal,
    /// and selects the end-of-turn state with highest opponent Value (OmegaOutput.Value).
    /// Falls back to fast bare-policy greedy turn when oppBeam &lt;= 1.
    /// </summary>
    private static (MatchRunner Runner, PublicHandTracker Tracker0) StepStrongOpponentTurn(
        MatchRunner runner,
        PublicHandTracker tracker0,
        GumbelSearchPilot a0,
        GumbelSearchPilot a1,
        OmegaEncoder encoder,
        NativeSimdInferencer inf,
        int oppBeam,
        int seed)
    {
        if (runner.Phase != MatchPhase.Playing || runner.ActivePlayer != 1)
            return (runner, tracker0);

        if (oppBeam <= 1)
        {
            StepOpponentTurnBare(runner, tracker0, a0, a1, encoder, inf);
            return (runner, tracker0);
        }

        int frontierCap = Math.Clamp(oppBeam, 2, 4);
        const int maxOppSteps = 8;
        const int oppTopK = 3;

        var visited = new HashSet<TurnStateKey128> { TurnStateSignature.Compute(runner.State, 1) };
        var frontier = new List<OppBeamNode>
        {
            new()
            {
                Runner = runner,
                Tracker0 = tracker0,
                OppTracker = new PublicHandTracker(1),
                Score = 0.0,
            }
        };
        var endStates = new List<OppBeamNode>(frontierCap * 3);

        for (int step = 0; step < maxOppSteps && frontier.Count > 0; step++)
        {
            var next = new List<OppBeamNode>(frontier.Count * oppTopK);
            foreach (var cur in frontier)
            {
                if (cur.Runner.Phase != MatchPhase.Playing || cur.Runner.ActivePlayer != 1)
                {
                    endStates.Add(cur);
                    continue;
                }

                while (cur.Runner.PendingChoice is { } pr)
                {
                    var ag = pr.PlayerId == 0 ? a0 : a1;
                    var ans = ag.AnswerPendingChoice(cur.Runner, pr, pr.PlayerId == 0 ? cur.Tracker0 : cur.OppTracker);
                    if (!cur.Runner.SubmitChoice(pr.ChoiceId, ans)) break;
                }
                if (cur.Runner.Phase != MatchPhase.Playing || cur.Runner.ActivePlayer != 1)
                {
                    if (cur.Runner.State.Winner() == 1)
                        return (cur.Runner, cur.Tracker0);
                    endStates.Add(cur);
                    continue;
                }

                var acts = Arena.SmartLegalActions(cur.Runner, capForFixedPolicy: false);
                if (acts.Count == 0)
                {
                    endStates.Add(cur);
                    continue;
                }

                if (acts.Count == 1)
                {
                    if (cur.Runner.Execute(acts[0]))
                    {
                        while (cur.Runner.PendingChoice is { } p)
                        {
                            var ag = p.PlayerId == 0 ? a0 : a1;
                            var ans = ag.AnswerPendingChoice(cur.Runner, p, p.PlayerId == 0 ? cur.Tracker0 : cur.OppTracker);
                            if (!cur.Runner.SubmitChoice(p.ChoiceId, ans)) break;
                        }
                        cur.Tracker0.Sync(cur.Runner.State);
                        cur.OppTracker.Sync(cur.Runner.State);
                        if (cur.Runner.State.Winner() == 1)
                            return (cur.Runner, cur.Tracker0);
                        if (cur.Runner.Phase != MatchPhase.Playing || cur.Runner.ActivePlayer != 1)
                            endStates.Add(cur);
                        else if (visited.Add(TurnStateSignature.Compute(cur.Runner.State, 1)))
                            next.Add(cur);
                    }
                    continue;
                }

                var obs = encoder.EncodeFullMainPhase(cur.Runner, acts, 1, cur.OppTracker);
                var pred = inf.EvaluateAsync(obs, OmegaOutput.Policy).GetAwaiter().GetResult();
                int k = Math.Min(oppTopK, obs.ActionCount);
                var picked = Enumerable.Range(0, obs.ActionCount)
                    .OrderByDescending(i => pred.PolicyLogits[i])
                    .Take(k)
                    .ToList();

                int endIdx = acts.FindIndex(a => a.Kind == PlayerActionKind.EndTurn);
                if (endIdx >= 0 && !picked.Contains(endIdx))
                    picked.Add(endIdx);

                foreach (int aIdx in picked)
                {
                    var chosen = acts[aIdx];
                    var cState = cur.Runner.State.CloneFastExact(Seeds.Combine(seed, step * 32 + aIdx));
                    var cRunner = MatchRunner.AttachPlaying(cState, cur.Runner);
                    var cTr0 = cur.Tracker0.CloneForRollout();
                    var cOppTr = cur.OppTracker.CloneForRollout();
                    var cAct = Arena.SmartLegalActions(cRunner, capForFixedPolicy: false)
                        .FirstOrDefault(a => ActionKey.From(a) == ActionKey.From(chosen));
                    if (cAct == null || !cRunner.Execute(cAct)) continue;
                    while (cRunner.PendingChoice is { } p)
                    {
                        var ag = p.PlayerId == 0 ? a0 : a1;
                        var ans = ag.AnswerPendingChoice(cRunner, p, p.PlayerId == 0 ? cTr0 : cOppTr);
                        if (!cRunner.SubmitChoice(p.ChoiceId, ans)) break;
                    }
                    cTr0.Sync(cState);
                    cOppTr.Sync(cState);

                    if (cState.Winner() == 1)
                        return (cRunner, cTr0);

                    var child = new OppBeamNode
                    {
                        Runner = cRunner,
                        Tracker0 = cTr0,
                        OppTracker = cOppTr,
                        Score = cur.Score + pred.PolicyLogits[aIdx] * 0.1,
                    };

                    if (cRunner.Phase != MatchPhase.Playing || cRunner.ActivePlayer != 1)
                    {
                        endStates.Add(child);
                    }
                    else
                    {
                        var sig = TurnStateSignature.Compute(cState, 1);
                        if (visited.Add(sig))
                            next.Add(child);
                    }
                }
            }

            frontier = next.OrderByDescending(n => n.Score).Take(frontierCap).ToList();
        }

        // If any frontier node is still in player 1's turn after maxOppSteps, finish it with bare policy
        if (endStates.Count == 0 && frontier.Count > 0)
        {
            foreach (var rem in frontier)
            {
                StepOpponentTurnBare(rem.Runner, rem.Tracker0, a0, a1, encoder, inf);
                if (rem.Runner.State.Winner() == 1)
                    return (rem.Runner, rem.Tracker0);
                endStates.Add(rem);
            }
        }

        if (endStates.Count == 0)
        {
            StepOpponentTurnBare(runner, tracker0, a0, a1, encoder, inf);
            return (runner, tracker0);
        }

        if (endStates.Count == 1)
            return (endStates[0].Runner, endStates[0].Tracker0);

        // Deduplicate opponent turn endings and pick the strongest one by opponent Value
        var endSeen = new HashSet<TurnStateKey128>();
        OppBeamNode bestEnd = endStates[0];
        double bestVal = double.NegativeInfinity;
        int evaluated = 0;

        foreach (var es in endStates.OrderByDescending(x => x.Score))
        {
            if (es.Runner.State.Winner() == 1)
                return (es.Runner, es.Tracker0);
            if (es.Runner.State.Winner() == 0)
            {
                if (bestVal < -1.0) { bestVal = -1.0; bestEnd = es; }
                continue;
            }
            var sig = TurnStateSignature.Compute(es.Runner.State, 1);
            if (!endSeen.Add(sig)) continue;

            double oppWinScore = EvaluateWinScoreFor(es.Runner, 1, es.OppTracker, encoder, inf);
            if (oppWinScore > bestVal)
            {
                bestVal = oppWinScore;
                bestEnd = es;
            }
            if (++evaluated >= frontierCap + 2)
                break;
        }

        return (bestEnd.Runner, bestEnd.Tracker0);
    }

    private static void StepOpponentTurnBare(MatchRunner runner, PublicHandTracker tracker0, GumbelSearchPilot a0, GumbelSearchPilot a1, OmegaEncoder encoder, NativeSimdInferencer inf)
    {
        var oppTracker = new PublicHandTracker(1);
        int guard = 0;
        while (runner.Phase == MatchPhase.Playing && runner.ActivePlayer == 1 && guard++ < 80)
        {
            if (runner.PendingChoice is { } pr)
            {
                var ag = pr.PlayerId == 0 ? a0 : a1;
                var ans = ag.AnswerPendingChoice(runner, pr, pr.PlayerId == 0 ? tracker0 : oppTracker);
                if (!runner.SubmitChoice(pr.ChoiceId, ans)) break;
                continue;
            }
            var act = SelectBareAction(runner, encoder, inf, oppTracker, 1);
            if (act == null || !runner.Execute(act)) break;
            tracker0.Sync(runner.State);
            oppTracker.Sync(runner.State);
        }
    }
}
