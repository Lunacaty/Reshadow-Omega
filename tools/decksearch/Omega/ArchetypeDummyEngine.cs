using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// 6-archetype abstract system sparring opponents ("新手村" pressure testers).
/// Deckless & handless (never decks out, never plays cards from hand), operating purely via
/// turn-start/turn-end archetype triggers + real KernelV3 board combat.
/// 100% generic across all 14 decks (0% human replays, 0% deck-specific reward shaping).
/// </summary>
public enum DummyArchetype
{
    BoardAggro = 0, // 1. 铺场快攻
    BurnAggro = 1,  // 2. 直伤快攻
    Midrange = 2,   // 3. 中速
    Combo = 3,      // 4. 组合技
    Control = 4,    // 5. 控制
    TallRamp = 5,   // 6. 大怪高墙
}

internal static class ArchetypeDummyEngine
{
    public static readonly DummyArchetype[] AllArchetypes =
    [
        DummyArchetype.BoardAggro,
        DummyArchetype.BurnAggro,
        DummyArchetype.Midrange,
        DummyArchetype.Combo,
        DummyArchetype.Control,
        DummyArchetype.TallRamp,
    ];

    public static string DisplayName(DummyArchetype a) => a switch
    {
        DummyArchetype.BoardAggro => "铺场快攻",
        DummyArchetype.BurnAggro => "直伤快攻",
        DummyArchetype.Midrange => "中速",
        DummyArchetype.Combo => "组合技",
        DummyArchetype.Control => "控制",
        DummyArchetype.TallRamp => "大怪高墙",
        _ => a.ToString(),
    };

    /// <summary>
    /// Map each dummy archetype to a distinct canonical Shadowverse clan (1..6) so the neural net
    /// can distinguish all 6 sparring archetypes from Mulligan (T0) onward via opp_clan.
    /// </summary>
    public static string DummyClanName(DummyArchetype a) => a switch
    {
        DummyArchetype.BoardAggro => "精灵",
        DummyArchetype.Midrange => "皇家护卫",
        DummyArchetype.Combo => "巫师",
        DummyArchetype.TallRamp => "龙族",
        DummyArchetype.BurnAggro => "梦魇",
        DummyArchetype.Control => "主教",
        _ => "中立",
    };

    private static void ClearDummyHandAndKeepDeckAlive(BattleState state, int dummySeat)
    {
        var dp = state.Players[dummySeat];
        // Clear any drawn card from dummy's hand so dummy has 0 hand cards
        for (int i = dp.Hand.Count - 1; i >= 0; i--)
        {
            var c = dp.Hand[i];
            state.MoveEntity(c, ZoneRef.None, dummySeat);
        }
        // Keep a few dummy cards in Deck so TurnRunner.StartTurn never triggers deckout
        while (dp.Deck.Count < 4)
            state.CreateEntity(TacticalBenchmarkSuite.CardGoliath, ZoneRef.Deck, dummySeat);
    }

    private static void SummonDummyFollower(BattleState state, int dummySeat, int atk, int life, params string[] keywords)
    {
        var dp = state.Players[dummySeat];
        if (dp.Board.Count >= state.Rules.MaxBoardSize) return;
        var f = state.CreateEntity(TacticalBenchmarkSuite.CardGoliath, ZoneRef.Board, dummySeat, atk, life);
        if (f == null) return;
        f.Attack = atk;
        f.Life = life;
        f.MaxLife = life;
        if (keywords != null)
            foreach (var kw in keywords)
                if (!string.IsNullOrEmpty(kw))
                    f.Keywords.Add(state.Schema.Keyword(kw));
    }

    private static void DealAoeToEnemyFollowers(BattleState state, int dummySeat, int dmg)
    {
        if (dmg <= 0) return;
        int aiSeat = 1 - dummySeat;
        var snapshot = state.Players[aiSeat].Board
            .Where(e => e.Def.Kind == CardKind.Follower && e.Life > 0)
            .ToArray();
        foreach (var f in snapshot)
        {
            if (f.Zone == ZoneRef.Board && f.Life > 0)
                state.ApplyDamage(f, dmg, dummySeat);
        }
        state.ProcessStateBasedActions();
    }

    private static void DealSplitRandomDamage(BattleState state, int dummySeat, int totalDmg, Random rng)
    {
        if (totalDmg <= 0) return;
        int aiSeat = 1 - dummySeat;
        var aiPlayer = state.Players[aiSeat];
        for (int i = 0; i < totalDmg; i++)
        {
            if (aiPlayer.Leader.Life <= 0) break;
            var targets = new List<RuntimeEntity>(aiPlayer.Board.Count + 1) { aiPlayer.Leader };
            foreach (var f in aiPlayer.Board)
                if (f.Def.Kind == CardKind.Follower && f.Life > 0)
                    targets.Add(f);
            var picked = targets[rng.Next(targets.Count)];
            state.ApplyDamage(picked, 1, dummySeat);
            state.ProcessStateBasedActions();
        }
    }

    private static void DealFaceDamage(BattleState state, int dummySeat, int dmg)
    {
        if (dmg <= 0) return;
        int aiSeat = 1 - dummySeat;
        state.ApplyDamage(state.Players[aiSeat].Leader, dmg, dummySeat);
        state.ProcessStateBasedActions();
    }

    private static void HealDummyLeader(BattleState state, int dummySeat, int amount)
    {
        if (amount <= 0) return;
        var leader = state.Players[dummySeat].Leader;
        if (leader.Life <= 0) return;
        leader.Life = Math.Min(leader.MaxLife, leader.Life + amount);
    }

    private static void ExecuteDummyTurnStart(BattleState state, int dummySeat, DummyArchetype archetype, int t)
    {
        switch (archetype)
        {
            case DummyArchetype.BoardAggro:
                if (t <= 3)
                {
                    SummonDummyFollower(state, dummySeat, 1, 1, "storm");
                    SummonDummyFollower(state, dummySeat, 1, 1, "storm");
                }
                else
                {
                    SummonDummyFollower(state, dummySeat, 2, 2, "storm");
                    SummonDummyFollower(state, dummySeat, 2, 2, "storm");
                }
                break;

            case DummyArchetype.BurnAggro:
                // BurnAggro acts at end of turn
                break;

            case DummyArchetype.Midrange:
                if (t <= 4 || t >= 10)
                {
                    SummonDummyFollower(state, dummySeat, 2, 2, "rush");
                }
                else
                {
                    SummonDummyFollower(state, dummySeat, 3, 3, "rush");
                    SummonDummyFollower(state, dummySeat, 3, 3, "rush");
                }
                break;

            case DummyArchetype.Combo:
                if (t is >= 3 and <= 4)
                {
                    DealAoeToEnemyFollowers(state, dummySeat, 1);
                }
                else if (t >= 5)
                {
                    DealAoeToEnemyFollowers(state, dummySeat, Math.Min(t - 2, 4));
                    HealDummyLeader(state, dummySeat, 2);
                }
                break;

            case DummyArchetype.Control:
                if (t is >= 2 and <= 4)
                {
                    DealAoeToEnemyFollowers(state, dummySeat, Math.Min(t - 1, 3));
                }
                else if (t >= 5)
                {
                    DealAoeToEnemyFollowers(state, dummySeat, Math.Min(t, 7));
                    HealDummyLeader(state, dummySeat, 4);
                    SummonDummyFollower(state, dummySeat, 3, 4, "ward");
                }
                break;

            case DummyArchetype.TallRamp:
                if (t is >= 2 and <= 3)
                {
                    SummonDummyFollower(state, dummySeat, 2, 2, "ward");
                    HealDummyLeader(state, dummySeat, 2);
                }
                else if (t is >= 4 and <= 5)
                {
                    SummonDummyFollower(state, dummySeat, 4, 5, "ward", "rush");
                }
                else if (t is >= 6 and <= 7)
                {
                    SummonDummyFollower(state, dummySeat, 6, 6, "ward", "rush");
                }
                else if (t >= 8)
                {
                    SummonDummyFollower(state, dummySeat, 7, 8, "ward", "rush");
                    HealDummyLeader(state, dummySeat, 2);
                }
                break;
        }
    }

    private static void ExecuteDummyTurnEnd(BattleState state, int dummySeat, DummyArchetype archetype, int t, Random rng)
    {
        switch (archetype)
        {
            case DummyArchetype.BurnAggro:
            {
                int dmg = Math.Max(0, (6 * (10 * t - t * t)) / 25);
                DealSplitRandomDamage(state, dummySeat, dmg, rng);
                break;
            }
            case DummyArchetype.Midrange:
                if (t is >= 5 and <= 9)
                {
                    DealSplitRandomDamage(state, dummySeat, Math.Min(t - 2, 5), rng);
                    HealDummyLeader(state, dummySeat, 2);
                }
                break;
            case DummyArchetype.Combo:
                if (t >= 8)
                {
                    DealSplitRandomDamage(state, dummySeat, 8 * (t - 7), rng);
                }
                break;
            case DummyArchetype.Control:
                if (t >= 10)
                {
                    DealFaceDamage(state, dummySeat, 4 * (t - 9));
                }
                break;
            case DummyArchetype.TallRamp:
                if (t >= 10)
                {
                    DealFaceDamage(state, dummySeat, 3 * (t - 9));
                }
                break;
        }
    }

    private static void ExecuteDummyCombat(MatchRunner runner, int dummySeat)
    {
        int aiSeat = 1 - dummySeat;
        int guard = 0;
        while (runner.Phase == MatchPhase.Playing && runner.ActivePlayer == dummySeat && guard++ < 20)
        {
            if (runner.PendingChoice is { } prompt)
            {
                var ans = prompt.Candidates.Take(Math.Max(1, prompt.MinSelect)).ToArray();
                if (!runner.SubmitChoice(prompt.ChoiceId, ans)) break;
                continue;
            }
            var attacks = runner.GetLegalActions()
                .Where(a => a.Kind == PlayerActionKind.Attack && a.Subject != null && a.Target != null)
                .ToList();
            if (attacks.Count == 0) break;

            // Simple generic combat heuristic for dummy followers:
            // 1) If lethal on face is available, hit leader.
            // 2) Otherwise prefer hitting leader if attackable; if blocked by Ward or Rush-only,
            //    trade into highest-attack killable enemy follower, else highest-attack enemy follower.
            PlayerAction best = null;
            double bestScore = double.NegativeInfinity;
            foreach (var a in attacks)
            {
                bool isFace = a.Target == runner.State.Players[aiSeat].Leader;
                double sc;
                if (isFace)
                {
                    sc = 100.0 + a.Subject.Attack * 2.0;
                }
                else
                {
                    bool kills = a.Subject.Attack >= a.Target.Life;
                    bool survives = a.Target.Attack < a.Subject.Life;
                    sc = (kills ? 50.0 : 10.0) + (survives ? 20.0 : 0.0) + a.Target.Attack * 3.0 + a.Target.Life * 0.5;
                }
                if (sc > bestScore)
                {
                    bestScore = sc;
                    best = a;
                }
            }
            if (best == null || !runner.Execute(best)) break;
        }
    }

    /// <summary>
    /// Async version of PlayDummyMatch for CUDA-batched bootcamp trajectory collection.
    /// Records AI player (seat 0) trajectory steps into externalSink via OmegaHistoryPilot.
    /// </summary>
    internal static async Task<(int Winner, int Turns)> PlayDummyMatchAsync(
        CardPoolRuntime rt,
        CardPool vw,
        Candidate aiDeck,
        ITacticalAgent aiAgent,
        DummyArchetype archetype,
        int seed,
        int firstPlayer,
        List<TrajectoryStepRecord> externalSink = null,
        byte headIdxP0 = 0,
        int maxDecisions = 600)
    {
        const int aiSeat = 0;
        const int dummySeat = 1;
        var state = rt.CreateBattleState(seed, vw, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        if (aiAgent is OmegaHistoryPilot history)
            history.InitializeMatchSampling(Seeds.Combine(seed, 5671));
        var aiTracker = new PublicHandTracker(aiSeat);
        var rng = new Random(Seeds.Combine(seed, 42421 + (int)archetype * 131));

        var dummyDeck = new ConstructedDeck
        {
            Name = DisplayName(archetype),
            PoolId = aiDeck.Deck.PoolId,
            LeaderClan = DummyClanName(archetype),
            Cards = aiDeck.Deck.Cards,
        };
        runner.StartWithProfiles(firstPlayer, aiDeck.Deck, aiDeck.Profile, dummyDeck, aiDeck.Profile);
        int openGuard = 0;
        while (runner.PendingChoice is { } openP && openGuard++ < 32)
        {
            int[] ans = openP.PlayerId == aiSeat
                ? (aiAgent is IAsyncTacticalAgent aa
                    ? await aa.AnswerPendingChoiceAsync(runner, openP, aiTracker).ConfigureAwait(false)
                    : aiAgent.AnswerPendingChoice(runner, openP, aiTracker))
                : openP.Candidates.Take(Math.Max(1, openP.MinSelect)).ToArray();
            if (!runner.SubmitChoice(openP.ChoiceId, ans)) break;
        }

        aiTracker.RecordPreMulliganHand(state);
        var retList = aiAgent is IAsyncTacticalAgent ma
            ? await ma.MulliganAsync(state, aiSeat).ConfigureAwait(false)
            : aiAgent.Mulligan(state, aiSeat);
        var returned = retList.ToHashSet();
        runner.Mulligan(aiSeat, state.Players[aiSeat].Hand.Where(e => returned.Contains(e.EntityId)).ToArray());
        runner.Mulligan(dummySeat, Array.Empty<RuntimeEntity>());
        runner.ConfirmMulligan();

        ClearDummyHandAndKeepDeckAlive(state, dummySeat);
        aiTracker.RecordPostMulliganHand(state);

        int decisions = 0;
        int aiTurnCount = 0;
        int lastActive = -1;
        int lastTurnNum = -1;

        while (runner.Phase == MatchPhase.Playing && decisions++ < maxDecisions)
        {
            if (runner.PendingChoice is { } prompt)
            {
                int[] ans = prompt.PlayerId == aiSeat
                    ? (aiAgent is IAsyncTacticalAgent aa
                        ? await aa.AnswerPendingChoiceAsync(runner, prompt, aiTracker).ConfigureAwait(false)
                        : aiAgent.AnswerPendingChoice(runner, prompt, aiTracker))
                    : prompt.Candidates.Take(Math.Max(1, prompt.MinSelect)).ToArray();
                if (!runner.SubmitChoice(prompt.ChoiceId, ans)) break;
                continue;
            }

            int active = runner.ActivePlayer;
            if (active == dummySeat)
            {
                ClearDummyHandAndKeepDeckAlive(state, dummySeat);
                int t = Math.Max(1, state.ReadCounter(dummySeat, state.Schema.Counter("max_pp")));
                ExecuteDummyTurnStart(state, dummySeat, archetype, t);
                if (runner.Phase != MatchPhase.Playing) break;

                ExecuteDummyCombat(runner, dummySeat);
                if (runner.Phase != MatchPhase.Playing) break;

                ExecuteDummyTurnEnd(state, dummySeat, archetype, t, rng);
                if (runner.Phase != MatchPhase.Playing) break;

                ClearDummyHandAndKeepDeckAlive(state, dummySeat);
                var endAct = runner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                if (endAct == null || !runner.Execute(endAct)) break;
            }
            else
            {
                if (active != lastActive || state.TurnNumber != lastTurnNum)
                {
                    aiTurnCount++;
                    lastActive = active;
                    lastTurnNum = state.TurnNumber;
                }
                if (aiTurnCount > 25) break;
                var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                if (actions.Count == 0) break;
                int preCount = externalSink?.Count ?? 0;
                int picked = aiAgent is IAsyncTacticalAgent aa
                    ? await aa.ChooseActionIndexAsync(runner, actions, Seeds.Combine(seed, decisions), aiTracker).ConfigureAwait(false)
                    : aiAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), aiTracker);
                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                if (!runner.Execute(actions[picked])) break;
                if (externalSink != null && externalSink.Count > preCount)
                {
                    for (int si = preCount; si < externalSink.Count; si++)
                    {
                        var rec = externalSink[si];
                        bool validChoice = rec.PhaseFlag == 0 && picked < rec.Obs.ActionCount;
                        externalSink[si] = rec with
                        {
                            PolicyHeadIdx = headIdxP0,
                            ChosenActionIdx = validChoice ? (short)picked : rec.ChosenActionIdx,
                        };
                    }
                }
            }
        }

        int winner = runner.Winner();
        if (winner is not (0 or 1)) winner = -2;
        return (winner, aiTurnCount);
    }

    /// <summary>
    /// Runs a full match between an AI-piloted deck (seat 0) and a system DummyArchetype (seat 1).
    /// Returns (Winner: 0=AI, 1=Dummy, -2=Draw, Turns: total AI turns).
    /// </summary>
    internal static (int Winner, int Turns) PlayDummyMatch(
        CardPoolRuntime rt,
        CardPool vw,
        Candidate aiDeck,
        ITacticalAgent aiAgent,
        DummyArchetype archetype,
        int seed,
        int firstPlayer,
        int maxDecisions = 600)
    {
        const int aiSeat = 0;
        const int dummySeat = 1;
        var state = rt.CreateBattleState(seed, vw, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        if (aiAgent is OmegaHistoryPilot history)
            history.InitializeMatchSampling(Seeds.Combine(seed, 5671));
        var aiTracker = new PublicHandTracker(aiSeat);
        var rng = new Random(Seeds.Combine(seed, 42421 + (int)archetype * 131));

        // Start match with aiDeck on both seats to initialize rules/mulligan cleanly, then strip dummy's hand
        var dummyDeck = new ConstructedDeck
        {
            Name = DisplayName(archetype),
            PoolId = aiDeck.Deck.PoolId,
            LeaderClan = DummyClanName(archetype),
            Cards = aiDeck.Deck.Cards,
        };
        runner.StartWithProfiles(firstPlayer, aiDeck.Deck, aiDeck.Profile, dummyDeck, aiDeck.Profile);
        int openGuard = 0;
        while (runner.PendingChoice is { } openP && openGuard++ < 32)
        {
            int[] ans = openP.PlayerId == aiSeat
                ? aiAgent.AnswerPendingChoice(runner, openP, aiTracker)
                : openP.Candidates.Take(Math.Max(1, openP.MinSelect)).ToArray();
            if (!runner.SubmitChoice(openP.ChoiceId, ans)) break;
        }

        aiTracker.RecordPreMulliganHand(state);
        var returned = aiAgent.Mulligan(state, aiSeat).ToHashSet();
        runner.Mulligan(aiSeat, state.Players[aiSeat].Hand.Where(e => returned.Contains(e.EntityId)).ToArray());
        runner.Mulligan(dummySeat, Array.Empty<RuntimeEntity>());
        runner.ConfirmMulligan();

        ClearDummyHandAndKeepDeckAlive(state, dummySeat);
        aiTracker.RecordPostMulliganHand(state);

        int decisions = 0;
        int dummyTurnCount = 0;
        int aiTurnCount = 0;
        int lastActive = -1;
        int lastTurnNum = -1;

        while (runner.Phase == MatchPhase.Playing && decisions++ < maxDecisions)
        {
            if (runner.PendingChoice is { } prompt)
            {
                int[] ans = prompt.PlayerId == aiSeat
                    ? aiAgent.AnswerPendingChoice(runner, prompt, aiTracker)
                    : prompt.Candidates.Take(Math.Max(1, prompt.MinSelect)).ToArray();
                if (!runner.SubmitChoice(prompt.ChoiceId, ans)) break;
                continue;
            }

            int active = runner.ActivePlayer;
            if (active == dummySeat)
            {
                dummyTurnCount++;
                ClearDummyHandAndKeepDeckAlive(state, dummySeat);
                int t = Math.Max(1, state.ReadCounter(dummySeat, state.Schema.Counter("max_pp")));
                ExecuteDummyTurnStart(state, dummySeat, archetype, t);
                if (runner.Phase != MatchPhase.Playing) break;

                ExecuteDummyCombat(runner, dummySeat);
                if (runner.Phase != MatchPhase.Playing) break;

                ExecuteDummyTurnEnd(state, dummySeat, archetype, t, rng);
                if (runner.Phase != MatchPhase.Playing) break;

                ClearDummyHandAndKeepDeckAlive(state, dummySeat);
                var endAct = runner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                if (endAct == null || !runner.Execute(endAct)) break;
            }
            else
            {
                if (active != lastActive || state.TurnNumber != lastTurnNum)
                {
                    aiTurnCount++;
                    lastActive = active;
                    lastTurnNum = state.TurnNumber;
                }
                if (aiTurnCount > 25) break; // safety cap against infinite stall
                var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                if (actions.Count == 0) break;
                int picked = aiAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), aiTracker);
                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                if (!runner.Execute(actions[picked])) break;
            }
        }

        int winner = runner.Winner();
        if (winner is not (0 or 1)) winner = -2;
        return (winner, aiTurnCount);
    }

    /// <summary>
    /// CLI entry: --omega-dummy-bench <rnet> <games_per_pair> <sims> <workers> <out.json>
    /// Runs all 14 curated ladder decks against all 6 abstract system dummies.
    /// </summary>
    public static int RunDummyBench(string rnetPath, int gamesPerPair, int sims, int workers, string outJsonPath)
    {
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        int wCount = Math.Clamp(workers, 1, 24);
        var workerPools = Enumerable.Range(0, wCount).AsParallel().Select(_ => settings.LoadPool(gameRoot)).ToArray();
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var masterPool = workerPools[0];
        var masterView = views[0];
        var encoder = new OmegaEncoder(masterPool);
        var ladder = OmegaTrainingPipeline.LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings)
            .Where(d => !string.IsNullOrWhiteSpace(d.Deck.Name))
            .ToArray();
        using var inf = new NativeSimdInferencer(rnetPath);

        int nDecks = ladder.Length;
        int nDummies = AllArchetypes.Length;
        int totalPairs = nDecks * nDummies;
        var wins = new int[totalPairs];
        var losses = new int[totalPairs];
        var draws = new int[totalPairs];
        var turnSums = new int[totalPairs];

        var jobs = new List<(int DeckIdx, int DummyIdx, int Seed, int First)>(totalPairs * gamesPerPair);
        for (int di = 0; di < nDecks; di++)
            for (int ai = 0; ai < nDummies; ai++)
                for (int g = 0; g < gamesPerPair; g++)
                    jobs.Add((di, ai, 880000 + di * 1000 + ai * 100 + (g / 2), g % 2));

        int cursor = -1;
        Parallel.For(0, wCount, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int idx;
            while ((idx = Interlocked.Increment(ref cursor)) < jobs.Count)
            {
                var job = jobs[idx];
                var deck = ladder[job.DeckIdx];
                var arch = AllArchetypes[job.DummyIdx];
                ITacticalAgent agent = new GumbelSearchPilot(rt, encoder, inf, deck.Deck,
                    simulationBudget: sims, enableExactLethalVerifier: sims > 0);
                var (winner, turns) = PlayDummyMatch(rt, vw, deck, agent, arch, job.Seed, job.First);
                int cell = job.DeckIdx * nDummies + job.DummyIdx;
                if (winner == 0) Interlocked.Increment(ref wins[cell]);
                else if (winner == 1) Interlocked.Increment(ref losses[cell]);
                else Interlocked.Increment(ref draws[cell]);
                Interlocked.Add(ref turnSums[cell], turns);
            }
        });

        var matrix = new Dictionary<string, object>();
        Console.WriteLine($"[DummyBench] model={System.IO.Path.GetFileName(rnetPath)} sims={sims} games/pair={gamesPerPair} decks={nDecks}");
        string header = $"{"卡组",-10} | " + string.Join(" | ", AllArchetypes.Select(a => $"{DisplayName(a),6}")) + " |  均胜";
        Console.WriteLine(header);

        double grandSum = 0;
        for (int di = 0; di < nDecks; di++)
        {
            string dname = ladder[di].Deck.Name;
            var rowObj = new Dictionary<string, object>();
            double deckWrSum = 0;
            var cells = new List<string>();
            for (int ai = 0; ai < nDummies; ai++)
            {
                int cell = di * nDummies + ai;
                int w = wins[cell], l = losses[cell], dr = draws[cell];
                double wr = (w + 0.5 * dr) / Math.Max(1, w + l + dr);
                double avgT = (double)turnSums[cell] / Math.Max(1, w + l + dr);
                deckWrSum += wr;
                cells.Add($"{wr * 100,5:F1}%");
                rowObj[DisplayName(AllArchetypes[ai])] = new
                {
                    wins = w, losses = l, draws = dr,
                    winRate = Math.Round(wr, 4),
                    avgTurns = Math.Round(avgT, 2),
                };
            }
            double avgWr = deckWrSum / nDummies;
            grandSum += avgWr;
            rowObj["avgWinRate"] = Math.Round(avgWr, 4);
            matrix[dname] = rowObj;
            Console.WriteLine($"{dname,-10} | {string.Join(" | ", cells)} | {avgWr * 100,5:F1}%");
        }
        double overallAvg = grandSum / Math.Max(1, nDecks);
        Console.WriteLine($"[DummyBench] Overall Avg WinRate = {overallAvg * 100:F2}%");

        if (!string.IsNullOrWhiteSpace(outJsonPath))
        {
            OmegaResearchRun.WriteJson(outJsonPath, new
            {
                model = System.IO.Path.GetFileName(rnetPath),
                sims,
                gamesPerPair,
                overallAvgWinRate = Math.Round(overallAvg, 4),
                archetypes = AllArchetypes.Select(DisplayName).ToArray(),
                decks = matrix,
            });
        }
        return 0;
    }
}
