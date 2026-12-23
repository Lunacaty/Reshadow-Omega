using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.DeckSearch.V10;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V11;

internal enum V11LeafScoreMode
{
    /// <summary>Evaluate every completed turn-end candidate AFTER EndTurn via -V_opp(EndTurn(u)) averaged over legal determinizations (zero unspent-PP bias!).</summary>
    PostEndTurnOppDet = 0,
    /// <summary>Evaluate completed turn-end candidates right BEFORE EndTurn via V_actor(u).</summary>
    PreEndTurnSelf = 1,
    /// <summary>Blend both: (1 - OppWeight) * V_actor(u) + OppWeight * (-V_opp_det(EndTurn(u))).</summary>
    Hybrid = 2,
}

internal sealed class V11SearchConfig
{
    public int MaxDepth { get; init; } = 5;
    public int BeamWidth { get; init; } = 5;
    public int BranchTopK { get; init; } = 4;
    public int ChanceDeterminizations { get; init; } = 2;
    public int PostChanceGreedySteps { get; init; } = 3;
    public int PostEndTurnSamples { get; init; } = 2;
    public V11LeafScoreMode ScoreMode { get; init; } = V11LeafScoreMode.PreEndTurnSelf;
    public float OppWeight { get; init; } = 0.25f;
    public float MinBranchProb { get; init; } = 0.005f;
    public float PriorTieBreak { get; init; } = 0.002f;
    public float WastedSummonPenalty { get; init; } = 0.04f;
    public int MaxTimeMs { get; init; } = 1200;
}

internal sealed record V11EvalRequest(
    V9MatchWorld World,
    V10ActionAdapter Menu,
    V10FullObservation Packet,
    int Actor,
    int TurnActions);

internal sealed record V11EvalResult(
    float Value,
    float[] Probs,
    float[] Logits);

internal sealed record V11SearchOutcome(
    ActionKey BestFirstAction,
    List<ActionKey> PlannedTurnSequence,
    float BestScore,
    float RootRawValue,
    int NodesEvaluated,
    int BatchCalls,
    long ElapsedMs,
    string BestLineSummary,
    List<(ActionKey FirstAct, float Score, string Summary)> CandidateSummaries);

/// <summary>
/// Generic, card-agnostic Within-Turn Deterministic Tree Search with Chance-Node
/// Determinization and Post-EndTurn Opponent-Perspective Alignment.
///
/// Key properties:
///   1. Zero card_id or card-name hardcoding; strictly uses KernelV3 + V11AstAnalyzer.
///   2. Strictly enforces fog-of-war via V9MatchWorld.CloneForWithinTurnSearch (legally shuffles hidden zones).
///   3. Uses ONE batched neural forward pass per search depth for low CPU/GPU latency.
///   4. Evaluates every candidate line at its TRUE Turn-End leaf (including resolving post-draw
///      follow-up on determinized shuffles for Chance actions like Draw/D-Climb) so unspent PP on
///      a 5/5 full board cannot fool the Value head.
/// </summary>
internal sealed class V11TurnSearch
{
    private readonly V11AstAnalyzer _ast;
    private readonly V11SearchConfig _cfg;

    public V11TurnSearch(V11AstAnalyzer ast, V11SearchConfig cfg = null)
    {
        _ast = ast ?? throw new ArgumentNullException(nameof(ast));
        _cfg = cfg ?? new V11SearchConfig();
    }

    private sealed class SearchNode
    {
        public V9MatchWorld World;
        public V10OwnHandClock Clock;
        public List<ActionKey> Path;
        public List<string> Labels;
        public float SumLogProb;
        public float Penalty;
        public int TurnActions;
        public bool EndedTurn;
        public bool IsChanceLeaf;
        public bool IsTerminal;
        public float TerminalValue;
        public float CachedSelfValue;
        public V10ActionAdapter PreparedMenu;
        public V11EvalResult PreparedEval;
    }

    public V11SearchOutcome Search(
        V9MatchWorld rootWorld,
        V10OwnHandClock rootClock,
        int actor,
        int baseTurnActions,
        int seed,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> batchEval)
    {
        var sw = Stopwatch.StartNew();
        int totalEvals = 0;
        int batchCalls = 0;

        V11EvalResult[] RunBatch(IReadOnlyList<V11EvalRequest> reqs)
        {
            if (reqs.Count == 0) return Array.Empty<V11EvalResult>();
            batchCalls++;
            totalEvals += reqs.Count;
            return batchEval(reqs);
        }

        // 1. Prepare and evaluate root
        var rootClone = rootWorld.CloneForWithinTurnSearch(actor, seed ^ 0x13579B);
        var rootClockClone = CloneClock(rootClock, rootClone.State);
        var rootNode = new SearchNode
        {
            World = rootClone,
            Clock = rootClockClone,
            Path = new List<ActionKey>(),
            Labels = new List<string>(),
            TurnActions = baseTurnActions,
        };
        if (!PrepareAndEvalNodes(new List<SearchNode> { rootNode }, actor, RunBatch))
        {
            return new V11SearchOutcome(default, new List<ActionKey>(), 0f, 0f, totalEvals, batchCalls, sw.ElapsedMilliseconds, "empty", new());
        }

        float rootRawVal = ClampValue(rootNode.PreparedEval.Value);
        var rootLegal = rootNode.World.CurrentLegal;
        if (rootLegal == null || rootLegal.Count <= 1)
        {
            var onlyKey = rootLegal is { Count: 1 } ? ActionKey.From(rootLegal[0]) : default;
            return new V11SearchOutcome(onlyKey, new List<ActionKey> { onlyKey }, rootRawVal, rootRawVal, totalEvals, batchCalls, sw.ElapsedMilliseconds, "single", new());
        }

        var finishedLeaves = new List<SearchNode>();
        var frontier = new List<SearchNode> { rootNode };
        int rngStep = 0;

        // 2. Beam expansion across within-turn depths
        for (int depth = 0; depth < _cfg.MaxDepth && frontier.Count > 0; depth++)
        {
            if (sw.ElapsedMilliseconds >= _cfg.MaxTimeMs && finishedLeaves.Count > 0)
                break;

            var nextFrontier = new List<SearchNode>();
            var chanceQueue = new List<(SearchNode Parent, PlayerAction Act, float LogProb, string Label)>();
            var seenSignatures = new HashSet<string>(StringComparer.Ordinal);

            foreach (var node in frontier)
            {
                var menu = node.PreparedMenu;
                var eval = node.PreparedEval;
                if (menu == null || eval == null || menu.Options.Count == 0)
                {
                    finishedLeaves.Add(node);
                    continue;
                }

                // Select top-K distinct concrete root actions from AR options + ALWAYS include EndTurn and any Attack options
                var candidates = ExtractCandidateActions(node, actor, _cfg.BranchTopK, RunBatch);

                foreach (var (act, prob, label) in candidates)
                {
                    float lp = (float)Math.Log(Math.Max(1e-4f, prob));
                    var (overflow, burn, isChance) = _ast.InspectAction(node.World.State, actor, act);
                    float stepPenalty = 0f;
                    if (act.Kind == PlayerActionKind.PlayCard && overflow > 0 && !_ast.GetProfile(act.Subject?.Def).HasNonSummonUtility)
                    {
                        var prof = _ast.GetProfile(act.Subject?.Def);
                        bool totallyWasted = overflow >= prof.PredictedBoardSlots; // 0 bodies actually fit on board!
                        stepPenalty += _cfg.WastedSummonPenalty * (totallyWasted ? 2.5f : 1.0f) * overflow;
                    }

                    if (act.Kind == PlayerActionKind.EndTurn)
                    {
                        var endLeaf = new SearchNode
                        {
                            World = node.World, // pre-EndTurn state preserved for scoring!
                            Clock = node.Clock,
                            Path = new List<ActionKey>(node.Path) { ActionKey.From(act) },
                            Labels = new List<string>(node.Labels) { "结束回合" },
                            SumLogProb = node.SumLogProb + lp,
                            Penalty = node.Penalty,
                            TurnActions = node.TurnActions + 1,
                            EndedTurn = true,
                            CachedSelfValue = ClampValue(eval.Value),
                        };
                        finishedLeaves.Add(endLeaf);
                        continue;
                    }

                    if (isChance && _cfg.ChanceDeterminizations > 0)
                    {
                        chanceQueue.Add((node, act, lp, label));
                        continue;
                    }

                    // Deterministic step: clone, execute, resolve immediate pending choices via policy
                    var child = StepChild(node, actor, act, lp, label, seed ^ (++rngStep * 0x9E3779B), RunBatch);
                    if (child == null) continue;
                    child.Penalty = node.Penalty + stepPenalty;

                    if (child.IsTerminal)
                    {
                        finishedLeaves.Add(child);
                        continue;
                    }
                    if (child.World.Runner.ActivePlayer != actor)
                    {
                        child.EndedTurn = true;
                        finishedLeaves.Add(child);
                        continue;
                    }

                    string sig = ComputeStateSignature(child.World.State, actor);
                    if (seenSignatures.Add(sig))
                        nextFrontier.Add(child);
                }
            }

            // Expand ALL Chance actions (Draw / Shuffle / D-Climb) in batched waves using Common Random Numbers (CRN)
            // Use depth-independent crnBaseSeed so depth=0 vs depth=1 chance lines see the EXACT same deck shuffles!
            if (chanceQueue.Count > 0 && !(sw.ElapsedMilliseconds >= _cfg.MaxTimeMs && finishedLeaves.Count > 0))
            {
                var chanceLeaves = EvaluateChanceActionsBatched(chanceQueue, actor, seed ^ 0x517CC1B, RunBatch);
                finishedLeaves.AddRange(chanceLeaves);
            }

            if (nextFrontier.Count == 0) break;

            // Single batched evaluation of ALL new frontier nodes at this depth!
            PrepareAndEvalNodes(nextFrontier, actor, RunBatch);

            // Keep top BeamWidth nodes by self Value (+ mild prior tie-break)
            frontier = nextFrontier
                .Where(n => n.PreparedEval != null)
                .OrderByDescending(n => ClampValue(n.PreparedEval.Value) - n.Penalty + _cfg.PriorTieBreak * n.SumLogProb)
                .Take(_cfg.BeamWidth)
                .ToList();
        }

        // Any remaining unfinished frontier nodes become implicit EndTurn candidates
        foreach (var rem in frontier)
        {
            if (rem.Path.Count == 0) continue;
            finishedLeaves.Add(new SearchNode
            {
                World = rem.World,
                Clock = rem.Clock,
                Path = new List<ActionKey>(rem.Path),
                Labels = new List<string>(rem.Labels),
                SumLogProb = rem.SumLogProb,
                Penalty = rem.Penalty,
                TurnActions = rem.TurnActions,
                EndedTurn = true,
                CachedSelfValue = rem.PreparedEval != null ? ClampValue(rem.PreparedEval.Value) : 0f,
            });
        }

        if (finishedLeaves.Count == 0)
        {
            int bestOpt = ArgMax(rootNode.PreparedEval.Logits);
            var fallback = ResolveOptionToLeafAction(rootNode, bestOpt, actor, RunBatch) ?? rootLegal[0];
            var fk = ActionKey.From(fallback);
            return new V11SearchOutcome(fk, new List<ActionKey> { fk }, rootRawVal, rootRawVal, totalEvals, batchCalls, sw.ElapsedMilliseconds, "fallback", new());
        }

        // 3. Score ALL finished turn-end leaves on a unified, unbiased scale!
        //    If PostEndTurnOppDet or Hybrid is enabled, execute EndTurn on K determinized worlds
        //    and evaluate ALL post-EndTurn opponent states in ONE SINGLE BATCHED PASS!
        var leafScores = ScoreLeavesBatched(finishedLeaves, actor, seed ^ 0x7F4A7C15, RunBatch);

        int bestIdx = 0;
        float bestScore = float.NegativeInfinity;
        for (int i = 0; i < finishedLeaves.Count; i++)
        {
            float sc = leafScores[i] - finishedLeaves[i].Penalty + _cfg.PriorTieBreak * (finishedLeaves[i].SumLogProb / Math.Max(1, finishedLeaves[i].Path.Count));
            if (sc > bestScore)
            {
                bestScore = sc;
                bestIdx = i;
            }
        }

        var bestLeaf = finishedLeaves[bestIdx];
        var bestSeq = bestLeaf.Path.Count > 0 ? bestLeaf.Path : new List<ActionKey> { ActionKey.From(rootLegal[0]) };

        // Summarize distinct first actions for diagnostics
        var byFirst = new Dictionary<ActionKey, (float Score, string Summary)>();
        for (int i = 0; i < finishedLeaves.Count; i++)
        {
            var leaf = finishedLeaves[i];
            if (leaf.Path.Count == 0) continue;
            var fk = leaf.Path[0];
            float sc = leafScores[i];
            string sum = string.Join(" -> ", leaf.Labels);
            if (!byFirst.TryGetValue(fk, out var prev) || sc > prev.Score)
                byFirst[fk] = (sc, sum);
        }
        var summaryList = byFirst
            .OrderByDescending(kv => kv.Value.Score)
            .Select(kv => (kv.Key, kv.Value.Score, kv.Value.Summary))
            .ToList();

        return new V11SearchOutcome(
            BestFirstAction: bestSeq[0],
            PlannedTurnSequence: bestSeq,
            BestScore: bestScore,
            RootRawValue: rootRawVal,
            NodesEvaluated: totalEvals,
            BatchCalls: batchCalls,
            ElapsedMs: sw.ElapsedMilliseconds,
            BestLineSummary: string.Join(" -> ", bestLeaf.Labels),
            CandidateSummaries: summaryList);
    }

    private float[] ScoreLeavesBatched(
        List<SearchNode> leaves,
        int actor,
        int seed,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> runBatch)
    {
        var scores = new float[leaves.Count];
        bool needOpp = _cfg.ScoreMode != V11LeafScoreMode.PreEndTurnSelf && _cfg.PostEndTurnSamples > 0;
        int opp = 1 - actor;

        var oppEvalReqs = new List<V11EvalRequest>();
        var oppReqMap = new List<(int LeafIdx, bool IsTerm, float TermVal)>();

        for (int i = 0; i < leaves.Count; i++)
        {
            var leaf = leaves[i];
            if (leaf.IsTerminal)
            {
                scores[i] = leaf.TerminalValue;
                continue;
            }
            if (!needOpp)
            {
                scores[i] = leaf.CachedSelfValue;
                continue;
            }

            // For non-terminal leaves, execute EndTurn across PostEndTurnSamples determinizations
            // CRITICAL: Use Common Random Numbers (same k-th seed across ALL leaves i!) so random opponent hand variance cancels out!
            int kSamples = leaf.IsChanceLeaf ? 1 : _cfg.PostEndTurnSamples;
            for (int k = 0; k < kSamples; k++)
            {
                var wOpp = leaf.World.CloneForWithinTurnSearch(actor, seed ^ ((k + 1) * 9176 + 17));
                if (wOpp.Runner.Phase == MatchPhase.Playing && wOpp.Runner.ActivePlayer == actor)
                {
                    var endAct = wOpp.Runner.GetLegalActions(includeExtraPpCancellation: true)
                        .FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                    if (endAct != null) wOpp.Runner.Execute(endAct);
                }
                if (wOpp.Runner.Phase != MatchPhase.Playing)
                {
                    int win = wOpp.State.Winner();
                    float tv = win == actor ? 10f : (win == opp ? -10f : 0f);
                    oppReqMap.Add((i, true, tv));
                    continue;
                }
                int nextAct = wOpp.Runner.ActivePlayer;
                wOpp.SyncLive(nextAct);
                if (!wOpp.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: true))
                {
                    oppReqMap.Add((i, true, 0f));
                    continue;
                }
                var oppMenu = new V10ActionAdapter(wOpp, enableCancel: false);
                var oppClock = new V10OwnHandClock();
                oppClock.Reset(wOpp.State);
                var pkt = CapturePacket(wOpp, oppClock, nextAct);
                oppReqMap.Add((i, false, nextAct == opp ? -1f : 1f)); // sign stored in TermVal
                oppEvalReqs.Add(new V11EvalRequest(wOpp, oppMenu, pkt, nextAct, 0));
            }
        }

        if (!needOpp) return scores;

        var oppRes = runBatch(oppEvalReqs);
        var oppSum = new float[leaves.Count];
        var oppCnt = new int[leaves.Count];
        int reqCursor = 0;

        foreach (var (leafIdx, isTerm, tvOrSign) in oppReqMap)
        {
            float v;
            if (isTerm) v = tvOrSign;
            else v = tvOrSign * ClampValue(oppRes[reqCursor++].Value);
            oppSum[leafIdx] += v;
            oppCnt[leafIdx]++;
        }

        for (int i = 0; i < leaves.Count; i++)
        {
            if (leaves[i].IsTerminal) continue;
            float vSelf = leaves[i].CachedSelfValue;
            float vOpp = oppCnt[i] > 0 ? oppSum[i] / oppCnt[i] : vSelf;
            scores[i] = _cfg.ScoreMode == V11LeafScoreMode.PostEndTurnOppDet
                ? vOpp
                : (1f - _cfg.OppWeight) * vSelf + _cfg.OppWeight * vOpp;
        }
        return scores;
    }

    private List<SearchNode> EvaluateChanceActionsBatched(
        List<(SearchNode Parent, PlayerAction Act, float LogProb, string Label)> queue,
        int actor,
        int crnBaseSeed,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> runBatch)
    {
        int kSamples = Math.Max(1, _cfg.ChanceDeterminizations);
        int qCount = queue.Count;
        var active = new List<(int QueueIdx, int SampleIdx, SearchNode Node)>(qCount * kSamples);
        var valSums = new float[qCount];
        var valCounts = new int[qCount];
        var reprs = new SearchNode[qCount];

        // Step 0: execute the chance action under Common Random Numbers (same crnBaseSeed ^ k for every item!)
        for (int qi = 0; qi < qCount; qi++)
        {
            var (parent, act, lp, label) = queue[qi];
            for (int k = 0; k < kSamples; k++)
            {
                int sampleSeed = crnBaseSeed ^ ((k + 1) * 0x45D9F3B);
                var cur = StepChild(parent, actor, act, lp, label, sampleSeed, runBatch);
                if (cur == null) continue;
                reprs[qi] ??= cur;
                if (cur.IsTerminal)
                {
                    valSums[qi] += cur.TerminalValue;
                    valCounts[qi]++;
                }
                else if (cur.World.Runner.ActivePlayer == actor)
                {
                    active.Add((qi, k, cur));
                }
            }
        }

        // Batched greedy post-chance rollout so post-draw PP is actually tested on the real board!
        for (int g = 0; g < _cfg.PostChanceGreedySteps && active.Count > 0; g++)
        {
            var batchNodes = active.Select(x => x.Node).ToList();
            PrepareAndEvalNodes(batchNodes, actor, runBatch);

            var nextActive = new List<(int QueueIdx, int SampleIdx, SearchNode Node)>();
            foreach (var (qi, k, cur) in active)
            {
                if (cur.PreparedEval == null) continue;
                int bestOpt = ArgMax(cur.PreparedEval.Logits);
                var nextAct = ResolveOptionToLeafAction(cur, bestOpt, actor, runBatch);
                if (nextAct == null || nextAct.Kind == PlayerActionKind.EndTurn ||
                    (nextAct.Kind == PlayerActionKind.UseExtraPp && cur.World.State.Players[actor].BonusPp > 0))
                {
                    valSums[qi] += ClampValue(cur.PreparedEval.Value);
                    valCounts[qi]++;
                    reprs[qi] = cur;
                    continue;
                }
                int stepSeed = crnBaseSeed ^ (((k + 1) * 31 + g + 1) * 0x27D4EB2D);
                var nextCur = StepChild(cur, actor, nextAct, 0f, ShortActLabel(nextAct), stepSeed, runBatch);
                if (nextCur == null)
                {
                    valSums[qi] += ClampValue(cur.PreparedEval.Value);
                    valCounts[qi]++;
                    continue;
                }
                reprs[qi] = nextCur;
                if (nextCur.IsTerminal)
                {
                    valSums[qi] += nextCur.TerminalValue;
                    valCounts[qi]++;
                }
                else if (nextCur.World.Runner.ActivePlayer == actor)
                {
                    nextActive.Add((qi, k, nextCur));
                }
            }
            active = nextActive;
        }

        // Final batched evaluation for any still-active chance branches
        if (active.Count > 0)
        {
            var finalNodes = active.Select(x => x.Node).ToList();
            PrepareAndEvalNodes(finalNodes, actor, runBatch);
            foreach (var (qi, _, cur) in active)
            {
                if (cur.PreparedEval != null)
                {
                    valSums[qi] += ClampValue(cur.PreparedEval.Value);
                    valCounts[qi]++;
                    reprs[qi] = cur;
                }
            }
        }

        var results = new List<SearchNode>(qCount);
        for (int qi = 0; qi < qCount; qi++)
        {
            var repr = reprs[qi];
            if (repr == null || valCounts[qi] == 0) continue;
            var (parent, act, lp, label) = queue[qi];
            results.Add(new SearchNode
            {
                World = repr.World,
                Clock = repr.Clock,
                Path = new List<ActionKey>(parent.Path) { ActionKey.From(act) },
                Labels = new List<string>(parent.Labels) { label + "(chance)" },
                SumLogProb = parent.SumLogProb + lp,
                Penalty = parent.Penalty,
                TurnActions = repr.TurnActions,
                EndedTurn = true,
                IsChanceLeaf = true,
                IsTerminal = repr.IsTerminal,
                TerminalValue = repr.TerminalValue,
                CachedSelfValue = valSums[qi] / valCounts[qi],
            });
        }
        return results;
    }

    private SearchNode StepChild(
        SearchNode parent,
        int actor,
        PlayerAction templateAct,
        float lp,
        string label,
        int seed,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> runBatch)
    {
        var w = parent.World.CloneForWithinTurnSearch(actor, seed);
        var clk = CloneClock(parent.Clock, w.State);
        var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
        var key = ActionKey.From(templateAct);
        var matched = legal.FirstOrDefault(a => ActionKey.From(a).Equals(key));
        if (matched == null) return null;

        w.Runner.Execute(matched);

        // Auto-resolve any immediate pending choice (target/mode) via neural policy!
        int guard = 0;
        while (w.Runner.Phase == MatchPhase.Playing && w.Runner.PendingChoice != null && guard++ < 6)
        {
            int pActor = w.Runner.PendingChoice.PlayerId;
            w.SyncLive(pActor);
            clk.Observe(w.State);
            if (!w.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: true))
                break;
            var pMenu = new V10ActionAdapter(w, enableCancel: false);
            var pPkt = CapturePacket(w, clk, pActor);
            int[] ans = null;
            for (int ar = 0; ar < 8; ar++)
            {
                int pick = 0;
                if (pMenu.Options.Count > 1)
                {
                    var res = runBatch(new List<V11EvalRequest> { new(w, pMenu, pPkt, pActor, parent.TurnActions + 1) });
                    pick = ArgMax(res[0].Logits);
                }
                var leaf = pMenu.Pick(pick);
                if (leaf.HasValue)
                {
                    ans = pMenu.CommittedChoice
                        ?? (w.CurrentPromptMenu != null && leaf.Value < w.CurrentPromptMenu.Choices.Count
                            ? w.CurrentPromptMenu.Choices[leaf.Value] : null);
                    break;
                }
            }
            ans ??= w.Runner.PendingChoice.Candidates.Take(w.Runner.PendingChoice.MinSelect).ToArray();
            w.Runner.SubmitChoice(w.Runner.PendingChoice.ChoiceId, ans);
        }

        clk.Observe(w.State);
        if (w.Runner.Phase != MatchPhase.Playing)
        {
            int win = w.State.Winner();
            float tv = win == actor ? 10f : (win == 1 - actor ? -10f : 0f);
            return new SearchNode
            {
                World = w,
                Clock = clk,
                Path = new List<ActionKey>(parent.Path) { key },
                Labels = new List<string>(parent.Labels) { label },
                SumLogProb = parent.SumLogProb + lp,
                TurnActions = parent.TurnActions + 1,
                EndedTurn = true,
                IsTerminal = true,
                TerminalValue = tv,
            };
        }

        return new SearchNode
        {
            World = w,
            Clock = clk,
            Path = new List<ActionKey>(parent.Path) { key },
            Labels = new List<string>(parent.Labels) { label },
            SumLogProb = parent.SumLogProb + lp,
            TurnActions = parent.TurnActions + 1,
        };
    }

    private List<(PlayerAction Act, float Prob, string Label)> ExtractCandidateActions(
        SearchNode node,
        int actor,
        int topK,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> runBatch)
    {
        var menu = node.PreparedMenu;
        var eval = node.PreparedEval;
        var legal = node.World.CurrentLegal;
        var picked = new List<(PlayerAction Act, float Prob, string Label)>();
        var seen = new HashSet<ActionKey>();

        // Sort AR options by probability descending
        var order = Enumerable.Range(0, menu.Options.Count)
            .OrderByDescending(i => eval.Probs[i])
            .ToList();

        void TryAddOption(int optIdx, bool bypassMinProb = false)
        {
            if (!bypassMinProb && eval.Probs[optIdx] < _cfg.MinBranchProb) return;
            var act = ResolveOptionToLeafAction(node, optIdx, actor, runBatch);
            if (act == null) return;
            // Never expand ExtraPP cancellation loops (BonusPp > 0 means ExtraPP is already active this turn)
            if (act.Kind == PlayerActionKind.UseExtraPp && node.World.State.Players[actor].BonusPp > 0)
                return;
            var k = ActionKey.From(act);
            if (seen.Add(k))
                picked.Add((act, eval.Probs[optIdx], ShortActLabel(act)));
        }

        // 1. Always take Top-K policy options above MinBranchProb (at least the #1 option)
        for (int idx = 0; idx < Math.Min(topK, order.Count); idx++)
            TryAddOption(order[idx], bypassMinProb: idx == 0);

        // 2. Always include EndTurn so stopping early is explicitly compared!
        for (int i = 0; i < legal.Count; i++)
        {
            if (legal[i].Kind == PlayerActionKind.EndTurn)
            {
                var ek = ActionKey.From(legal[i]);
                if (seen.Add(ek))
                {
                    float ep = FindOptionProbForNative(menu, eval.Probs, i);
                    picked.Add((legal[i], Math.Max(0.01f, ep), "结束回合"));
                }
                break;
            }
        }

        // 3. Always include at least the highest-prior Attack option (cures policy blind spots like ignoring free 3/3 -> 2/2 trades!)
        if (!picked.Any(x => x.Act.Kind == PlayerActionKind.Attack))
        {
            int bestAtkOpt = -1;
            float bestAtkProb = -1f;
            for (int oi = 0; oi < menu.Options.Count; oi++)
            {
                var comp = menu.NativeIndicesAt(oi);
                if (comp.Length > 0 && comp[0] >= 0 && comp[0] < legal.Count &&
                    legal[comp[0]].Kind == PlayerActionKind.Attack && eval.Probs[oi] > bestAtkProb)
                {
                    bestAtkProb = eval.Probs[oi];
                    bestAtkOpt = oi;
                }
            }
            if (bestAtkOpt >= 0) TryAddOption(bestAtkOpt, bypassMinProb: true);
        }

        return picked;
    }

    private PlayerAction ResolveOptionToLeafAction(
        SearchNode node,
        int rootOptIdx,
        int actor,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> runBatch)
    {
        var comp = node.PreparedMenu.NativeIndicesAt(rootOptIdx);
        var legal = node.World.CurrentLegal;
        if (comp.Length == 1 && comp[0] >= 0 && comp[0] < legal.Count)
            return legal[comp[0]];

        // Multi-step AR option (e.g., Attack with multiple targets or Fuse): step a fresh adapter greedily
        var subMenu = new V10ActionAdapter(node.World, enableCancel: false);
        var leaf = subMenu.Pick(rootOptIdx);
        var pkt = CapturePacket(node.World, node.Clock, actor);
        int guard = 0;
        while (!leaf.HasValue && guard++ < 8)
        {
            int subPick = 0;
            if (subMenu.Options.Count > 1)
            {
                var res = runBatch(new List<V11EvalRequest> { new(node.World, subMenu, pkt, actor, node.TurnActions) });
                subPick = ArgMax(res[0].Logits);
            }
            leaf = subMenu.Pick(subPick);
        }
        return subMenu.CommittedFuse
            ?? (leaf.HasValue && leaf.Value >= 0 && leaf.Value < legal.Count ? legal[leaf.Value] : null);
    }

    private static bool PrepareAndEvalNodes(
        List<SearchNode> nodes,
        int actor,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> runBatch)
    {
        var reqs = new List<V11EvalRequest>(nodes.Count);
        var validNodes = new List<SearchNode>(nodes.Count);
        foreach (var n in nodes)
        {
            if (n.World.Runner.Phase != MatchPhase.Playing || n.World.Runner.ActivePlayer != actor)
                continue;
            n.World.SyncLive(actor);
            n.Clock.Observe(n.World.State);
            if (!n.World.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: true))
                continue;
            var menu = new V10ActionAdapter(n.World, enableCancel: false);
            var pkt = CapturePacket(n.World, n.Clock, actor);
            n.PreparedMenu = menu;
            validNodes.Add(n);
            reqs.Add(new V11EvalRequest(n.World, menu, pkt, actor, n.TurnActions));
        }
        if (reqs.Count == 0) return false;
        var results = runBatch(reqs);
        for (int i = 0; i < validNodes.Count; i++)
        {
            validNodes[i].PreparedEval = results[i];
            validNodes[i].CachedSelfValue = ClampValue(results[i].Value);
        }
        return true;
    }

    private static V10FullObservation CapturePacket(V9MatchWorld world, V10OwnHandClock clock, int actor)
    {
        var st = world.State;
        clock.Observe(st);
        int hc = st.Players[actor].Hand.Count;
        var ages = hc > 0 ? new int[hc] : Array.Empty<int>();
        if (hc > 0) clock.CaptureAges(st, actor, ages);
        return V10FullObservation.Capture(world.CurrentObs, ages);
    }

    private static V10OwnHandClock CloneClock(V10OwnHandClock src, BattleState st)
    {
        var c = src != null ? src.Clone() : new V10OwnHandClock();
        if (src == null) c.Reset(st);
        else c.Observe(st);
        return c;
    }

    private static float FindOptionProbForNative(V10ActionAdapter menu, float[] probs, int nativeIdx)
    {
        for (int i = 0; i < menu.Options.Count; i++)
        {
            var comp = menu.NativeIndicesAt(i);
            for (int j = 0; j < comp.Length; j++)
                if (comp[j] == nativeIdx) return probs[i];
        }
        return 0f;
    }

    private static int ArgMax(float[] arr)
    {
        if (arr == null || arr.Length == 0) return 0;
        int best = 0;
        for (int i = 1; i < arr.Length; i++)
            if (arr[i] > arr[best]) best = i;
        return best;
    }

    private static float ClampValue(float v) => Math.Clamp(v, -1.5f, 1.5f);

    private static string ComputeStateSignature(BattleState st, int actor)
    {
        var me = st.Players[actor];
        var opp = st.Players[1 - actor];
        int pp = st.ReadCounter(actor, st.Schema.Counter("pp"));
        int sep = st.ReadCounter(actor, st.Schema.Counter("sep"));
        int ep = st.ReadCounter(actor, st.Schema.Counter("ep"));
        int combo = st.ReadCounter(actor, st.Schema.Counter("combo"));
        return $"{pp}:{me.BonusPp}:{ep}:{sep}:{combo}:{me.Leader?.Life}:{opp.Leader?.Life}:" +
               $"{string.Join(",", me.Board.Select(e => $"{e.Def?.CardId}/{e.Attack}/{e.Life}/{(e.IsSuperEvolved ? 2 : e.IsEvolved ? 1 : 0)}/{e.AttacksThisTurn}"))}|" +
               $"{string.Join(",", opp.Board.Select(e => $"{e.Def?.CardId}/{e.Attack}/{e.Life}"))}|" +
               $"{string.Join(",", me.Hand.Select(e => $"{e.Def?.CardId}@{st.EffectiveCost(e)}"))}";
    }

    private static string ShortActLabel(PlayerAction a)
    {
        if (a == null) return "null";
        string sn = a.Subject?.Def?.NameChs ?? a.Subject?.Def?.Name ?? "";
        string tn = a.Target?.Zone == ZoneRef.Leader ? "Face" : (a.Target?.Def?.NameChs ?? a.Target?.Def?.Name ?? "");
        return a.Kind switch
        {
            PlayerActionKind.EndTurn => "结束回合",
            PlayerActionKind.UseExtraPp => "额外PP",
            PlayerActionKind.PlayCard => $"出{sn}" + (tn.Length > 0 ? $"->{tn}" : ""),
            PlayerActionKind.Attack => $"攻{sn}->{tn}",
            PlayerActionKind.Evolve => $"进{sn}",
            PlayerActionKind.SuperEvolve => $"超进{sn}",
            PlayerActionKind.EngageAmulet => $"启{sn}",
            PlayerActionKind.FuseCards => $"融{sn}({a.Materials?.Count ?? 0})",
            _ => a.Kind.ToString(),
        };
    }
}
