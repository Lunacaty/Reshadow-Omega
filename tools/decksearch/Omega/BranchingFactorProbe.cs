using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// Empirical branching-factor & deduplicated end-of-turn state-space probe for Shadowverse matches.
/// Measures per-turn: raw legal actions, average micro-step branching, unique intermediate states,
/// and exact deduplicated reachable end-of-turn states (under fixed deck order, capped at nodeCap).
/// </summary>
internal static class BranchingFactorProbe
{
    private static ulong HashTurnState(BattleState state, int viewer)
    {
        unchecked
        {
            ulong h = 14695981039346656037UL;
            void Mix(long v) { h ^= (ulong)v; h *= 1099511628211UL; }

            var p0 = state.Players[viewer];
            var p1 = state.Players[1 - viewer];
            Mix(state.ReadCounter(viewer, state.Schema.Counter("pp")));
            Mix(p0.BonusPp);
            Mix(state.ReadCounter(viewer, state.Schema.Counter("ep")));
            Mix(state.ReadCounter(viewer, state.Schema.Counter("sep")));
            Mix(state.ReadCounter(viewer, state.Schema.Counter("combo")));
            Mix(p0.Leader.Life);
            Mix(p1.Leader.Life);
            Mix(p0.Cemetery.Count);
            Mix(p1.Cemetery.Count);

            // Hand multiset (order-independent)
            var handCodes = new List<long>(p0.Hand.Count);
            foreach (var c in p0.Hand)
                handCodes.Add(((long)c.Def.CardId << 12) | ((long)(c.Cost & 0x3F) << 6) | (c.FusedThisTurn ? 1L : 0L));
            handCodes.Sort();
            Mix(handCodes.Count);
            foreach (var hc in handCodes) Mix(hc);

            // Own board multiset
            var b0 = new List<long>(p0.Board.Count);
            foreach (var f in p0.Board)
                b0.Add(((long)f.Def.CardId << 24) | ((long)(f.Attack & 0xFF) << 16) | ((long)(f.Life & 0xFF) << 8)
                    | (f.IsEvolved ? 4L : 0L) | (f.AttackedThisTurn ? 2L : 0L) | (f.EngagedThisTurn ? 1L : 0L));
            b0.Sort();
            Mix(b0.Count);
            foreach (var bc in b0) Mix(bc);

            // Opponent board multiset
            var b1 = new List<long>(p1.Board.Count);
            foreach (var f in p1.Board)
                b1.Add(((long)f.Def.CardId << 20) | ((long)(f.Attack & 0xFF) << 12) | ((long)(f.Life & 0xFF) << 4)
                    | (f.IsEvolved ? 1L : 0L));
            b1.Sort();
            Mix(b1.Count);
            foreach (var bc in b1) Mix(bc);

            return h;
        }
    }

    private sealed record TurnProbeResult(
        int Turn,
        int Pp,
        int HandCount,
        int OwnBoard,
        int FoeBoard,
        int RootLegalActions,
        double AvgMicroBranching,
        int UniqueStatesExplored,
        int UniqueEndTurnStates,
        int RawActionPaths,
        bool Capped);

    private static TurnProbeResult MeasureTurn(MatchRunner rootRunner, int viewer, int nodeCap)
    {
        var st = rootRunner.State;
        int pp = st.ReadCounter(viewer, st.Schema.Counter("pp"));
        int hand = st.Players[viewer].Hand.Count;
        int ownB = st.Players[viewer].Board.Count;
        int foeB = st.Players[1 - viewer].Board.Count;
        var rootActs = Arena.SmartLegalActions(rootRunner, capForFixedPolicy: false);

        var visited = new HashSet<ulong>();
        var endStates = new HashSet<ulong>();
        var queue = new Queue<MatchRunner>();

        var initState = GumbelSearchPilot.CloneSearchWorld(st, viewer, 1, null, null, null);
        var initRunner = MatchRunner.AttachPlaying(initState, rootRunner);
        visited.Add(HashTurnState(initState, viewer));
        queue.Enqueue(initRunner);

        int rawPaths = 0;
        long totalMicroBranchSum = 0;
        int expandedNodes = 0;
        bool capped = false;

        while (queue.Count > 0)
        {
            if (visited.Count >= nodeCap)
            {
                capped = true;
                break;
            }
            var cur = queue.Dequeue();
            if (cur.Phase != MatchPhase.Playing || cur.ActivePlayer != viewer)
            {
                endStates.Add(HashTurnState(cur.State, viewer));
                continue;
            }
            if (cur.PendingChoice is { } prompt)
            {
                // Auto-resolve pending choice with first minSelect candidates to keep probe focused on main turn tree
                var ans = prompt.Candidates.Take(Math.Max(1, prompt.MinSelect)).ToArray();
                if (cur.SubmitChoice(prompt.ChoiceId, ans))
                {
                    ulong h = HashTurnState(cur.State, viewer);
                    if (visited.Add(h)) queue.Enqueue(cur);
                }
                continue;
            }

            var acts = Arena.SmartLegalActions(cur, capForFixedPolicy: false);
            expandedNodes++;
            totalMicroBranchSum += acts.Count;

            foreach (var a in acts)
            {
                rawPaths++;
                if (a.Kind == PlayerActionKind.EndTurn)
                {
                    endStates.Add(HashTurnState(cur.State, viewer));
                    continue;
                }
                if (visited.Count >= nodeCap)
                {
                    capped = true;
                    break;
                }
                var nextState = GumbelSearchPilot.CloneSearchWorld(cur.State, viewer, rawPaths + 1, null, null, null);
                var nextRunner = MatchRunner.AttachPlaying(nextState, cur);
                // Re-find matching legal action in cloned runner
                var nextActs = Arena.SmartLegalActions(nextRunner, capForFixedPolicy: false);
                var matched = nextActs.FirstOrDefault(x =>
                    x.Kind == a.Kind
                    && x.Subject?.EntityId == a.Subject?.EntityId
                    && x.Target?.EntityId == a.Target?.EntityId
                    && (a.Materials == null ? x.Materials == null
                        : x.Materials != null && a.Materials.Count == x.Materials.Count
                          && a.Materials.Select(m => m.EntityId).SequenceEqual(x.Materials.Select(m => m.EntityId))));
                if (matched == null || !nextRunner.Execute(matched)) continue;

                // Resolve any immediate forced single-candidate pending choices
                int pg = 0;
                while (nextRunner.PendingChoice is { } np && pg++ < 8)
                {
                    var ans = np.Candidates.Take(Math.Max(1, np.MinSelect)).ToArray();
                    if (!nextRunner.SubmitChoice(np.ChoiceId, ans)) break;
                }

                ulong h = HashTurnState(nextRunner.State, viewer);
                if (nextRunner.Phase != MatchPhase.Playing || nextRunner.ActivePlayer != viewer)
                {
                    endStates.Add(h);
                }
                else if (visited.Add(h))
                {
                    queue.Enqueue(nextRunner);
                }
            }
        }

        double avgMicro = expandedNodes > 0 ? (double)totalMicroBranchSum / expandedNodes : rootActs.Count;
        return new TurnProbeResult(
            Turn: st.PlayerTurnNumber(viewer),
            Pp: pp,
            HandCount: hand,
            OwnBoard: ownB,
            FoeBoard: foeB,
            RootLegalActions: rootActs.Count,
            AvgMicroBranching: Math.Round(avgMicro, 2),
            UniqueStatesExplored: visited.Count,
            UniqueEndTurnStates: endStates.Count,
            RawActionPaths: rawPaths,
            Capped: capped);
    }

    /// <summary>
    /// CLI entry: --omega-branching-probe <rnet> <max_turns> <node_cap> <out.json>
    /// </summary>
    public static int Run(string rnetPath, int maxTurns, int nodeCap, string outJsonPath)
    {
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        var pool = settings.LoadPool(gameRoot);
        var view = pool.ToCardPoolView();
        var encoder = new OmegaEncoder(pool);
        var ladder = OmegaTrainingPipeline.LoadCuratedLadderDecks(gameRoot, pool, view, settings);
        using var inf = new NativeSimdInferencer(rnetPath);

        string[] targetNames = ["中速皇", "虫妖", "造物鱼", "混土增幅法"];
        var oppDeck = ladder.FirstOrDefault(d => d.Deck.Name == "中速皇") ?? ladder[0];
        var report = new Dictionary<string, object>();

        Console.WriteLine($"[BranchingProbe] maxTurns={maxTurns} nodeCap={nodeCap} opp={oppDeck.Deck.Name}");
        foreach (string name in targetNames)
        {
            var deck = ladder.FirstOrDefault(d => d.Deck.Name == name);
            if (deck == null) continue;

            var state = pool.CreateBattleState(777001, view, loadInstalledContent: false, captureBattleLogs: false);
            var runner = new MatchRunner(state);
            var a0 = new GumbelSearchPilot(pool, encoder, inf, deck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);
            var a1 = new GumbelSearchPilot(pool, encoder, inf, oppDeck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);
            var trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };

            runner.StartWithProfiles(0, deck.Deck, deck.Profile, oppDeck.Deck, oppDeck.Profile);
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

            var turnResults = new List<TurnProbeResult>();
            int lastProbedTurn = 0;
            int guard = 0;
            while (runner.Phase == MatchPhase.Playing && guard++ < 500)
            {
                if (runner.PendingChoice is { } pr)
                {
                    var ag = pr.PlayerId == 0 ? a0 : a1;
                    var ans = ag.AnswerPendingChoice(runner, pr, trackers[pr.PlayerId]);
                    if (!runner.SubmitChoice(pr.ChoiceId, ans)) break;
                    continue;
                }
                int active = runner.ActivePlayer;
                if (active == 0)
                {
                    int pTurn = state.PlayerTurnNumber(0);
                    if (pTurn > maxTurns) break;
                    if (pTurn > lastProbedTurn)
                    {
                        lastProbedTurn = pTurn;
                        var res = MeasureTurn(runner, 0, nodeCap);
                        turnResults.Add(res);
                        Console.WriteLine($"  [{name}] T{res.Turn} (PP={res.Pp}, hand={res.HandCount}, board={res.OwnBoard}v{res.FoeBoard}) rootActs={res.RootLegalActions} avgMicro={res.AvgMicroBranching} uniqueStates={res.UniqueStatesExplored}{(res.Capped ? "+" : "")} endTurnStates={res.UniqueEndTurnStates}{(res.Capped ? "+" : "")} rawPaths={res.RawActionPaths}");
                    }
                }
                var acts = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                if (acts.Count == 0) break;
                var pilot = active == 0 ? a0 : a1;
                int pick = pilot.ChooseActionIndex(runner, acts, Seeds.Combine(777001, guard), trackers[active]);
                if (!runner.Execute(acts[Math.Clamp(pick, 0, acts.Count - 1)])) break;
            }

            double log10Cumulative = 0.0;
            foreach (var tr in turnResults)
                log10Cumulative += Math.Log10(Math.Max(1, tr.UniqueEndTurnStates));
            report[name] = new
            {
                turnsProbed = turnResults.Count,
                log10CumulativeEndTurnStatesLowerBound = Math.Round(log10Cumulative, 2),
                turns = turnResults,
            };
            Console.WriteLine($"  ==> [{name}] T1..T{turnResults.Count} 去重后累计世界线数下界 ≈ 10^{log10Cumulative:F2}");
        }

        if (!string.IsNullOrWhiteSpace(outJsonPath))
            OmegaResearchRun.WriteJson(outJsonPath, report);
        return 0;
    }
}
