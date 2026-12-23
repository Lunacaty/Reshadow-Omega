using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// Phase A Diagnostic: Go-Explore Midgame Return vs Normal Full-Game Rollouts.
/// 100% generic state archiving (zero card-name or deck-specific logic in archiving or exploration).
/// Card names are resolved strictly post-hoc for reporting.
/// </summary>
internal static class GoExploreMidgameDiag
{
    private sealed class MidgameCellSnapshot
    {
        public string CellKey;
        public int Turn;
        public int AiSeat;
        public int EpisodeSeed;
        public bool OriginalWon;
        public bool FidelityOk;
        public BattleState Snapshot;
    }

    private sealed class EpisodeMetrics
    {
        public bool Won;
        public int MaxTurnDmg;
        public bool GainedZero;
        public bool RetainedZero;
        public bool ZeroUsedInBurst;
        public HashSet<string> ArtifactsPlayed = new();
    }

    private static void AutoResolvePrompts(MatchRunner runner, ITacticalAgent aiAgent, ITacticalAgent oppAgent,
        int aiSeat, PublicHandTracker aiTracker, PublicHandTracker oppTracker)
    {
        int guard = 0;
        while (runner.Phase == MatchPhase.Playing && runner.PendingChoice is { } prompt && guard++ < 16)
        {
            int[] ans;
            if (prompt.PlayerId == aiSeat && aiAgent != null)
                ans = aiAgent.AnswerPendingChoice(runner, prompt, aiTracker);
            else if (prompt.PlayerId != aiSeat && oppAgent != null)
                ans = oppAgent.AnswerPendingChoice(runner, prompt, oppTracker);
            else
                ans = prompt.Candidates.Take(Math.Max(1, prompt.MinSelect)).ToArray();
            if (!runner.SubmitChoice(prompt.ChoiceId, ans)) break;
        }
    }

    private static string GenericCellKey(BattleState s, int seat)
    {
        var me = s.Players[seat];
        var foe = s.Players[1 - seat];
        int turn = Math.Clamp(s.TurnNumber, 1, 12);
        int handB = Math.Min(4, me.Hand.Count / 2);
        int lowCost = me.Hand.Count(c => c.Cost <= 1);
        int lowB = Math.Min(3, lowCost);
        int hpB = Math.Clamp(me.Leader.Life / 5, 0, 4);
        int foeCnt = foe.Board.Count(e => e.Def?.Kind == CardKind.Follower && e.Life > 0);
        int foeB = Math.Min(3, foeCnt);
        return $"T{turn}_H{handB}_L{lowB}_HP{hpB}_FB{foeB}";
    }

    private static EpisodeMetrics PlayFromState(
        CardPoolRuntime rt, BattleState state, int aiSeat, int seed,
        Candidate aiDeck, Candidate oppDeck, OmegaEncoder encoder, IOmegaInferencer inf,
        int sims, bool alreadyPlaying, bool exploreFirstTurn, List<MidgameCellSnapshot> outSnapshots = null)
    {
        var runner = alreadyPlaying ? MatchRunner.AttachPlaying(state) : new MatchRunner(state);
        var aiTracker = new PublicHandTracker(aiSeat);
        var oppTracker = new PublicHandTracker(1 - aiSeat);
        var aiAgent = new GumbelSearchPilot(rt, encoder, inf, aiDeck.Deck, simulationBudget: sims, enableExactLethalVerifier: true);
        var oppAgent = new GumbelSearchPilot(rt, encoder, inf, oppDeck.Deck, simulationBudget: sims, enableExactLethalVerifier: true);
        var rng = new Random(Seeds.Combine(seed, 31337));

        if (runner.Phase != MatchPhase.Playing)
        {
            runner.StartWithProfiles(seed % 2, aiDeck.Deck, aiDeck.Profile, oppDeck.Deck, oppDeck.Profile);
            AutoResolvePrompts(runner, aiAgent, oppAgent, aiSeat, aiTracker, oppTracker);
            aiTracker.RecordPreMulliganHand(state);
            oppTracker.RecordPreMulliganHand(state);
            var m0 = aiAgent.Mulligan(state, 0).ToHashSet();
            var m1 = oppAgent.Mulligan(state, 1).ToHashSet();
            runner.Mulligan(0, state.Players[0].Hand.Where(e => m0.Contains(e.EntityId)).ToArray());
            runner.Mulligan(1, state.Players[1].Hand.Where(e => m1.Contains(e.EntityId)).ToArray());
            runner.ConfirmMulligan();
            aiTracker.RecordPostMulliganHand(state);
            oppTracker.RecordPostMulliganHand(state);
        }

        int startTurn = state.TurnNumber;
        var snappedTurns = new HashSet<int>();
        var turnFoeHpStart = new Dictionary<int, int>();
        var turnFoeHpMin = new Dictionary<int, int>();
        var turnZeroStart = new Dictionary<int, int>();
        var turnHadLegalZero = new HashSet<int>();
        var turnZeroPlayed = new Dictionary<int, int>();
        var turnPlayedHighBurst = new HashSet<int>();
        var met = new EpisodeMetrics();

        int decisions = 0;
        while (runner.Phase == MatchPhase.Playing && decisions++ < 480)
        {
            if (runner.PendingChoice != null)
            {
                AutoResolvePrompts(runner, aiAgent, oppAgent, aiSeat, aiTracker, oppTracker);
                continue;
            }
            int active = runner.ActivePlayer;
            var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
            if (actions.Count == 0) break;

            if (active == aiSeat)
            {
                int t = state.TurnNumber;
                int foeHp = state.Players[1 - aiSeat].Leader.Life;
                if (!turnFoeHpStart.ContainsKey(t)) turnFoeHpStart[t] = foeHp;
                if (!turnFoeHpMin.TryGetValue(t, out int curMin) || foeHp < curMin) turnFoeHpMin[t] = foeHp;

                var zeroCards = state.Players[aiSeat].Hand.Where(c => c.Cost == 0).Select(c => c.EntityId).ToHashSet();
                if (zeroCards.Count > 0) met.GainedZero = true;
                if (!turnZeroStart.ContainsKey(t)) turnZeroStart[t] = zeroCards.Count;
                if (zeroCards.Count > 0 && actions.Any(a => a.Kind == PlayerActionKind.PlayCard && a.Subject != null && zeroCards.Contains(a.Subject.EntityId)))
                    turnHadLegalZero.Add(t);

                // Archive natural midgame state at start of AI turn T4..T6 (100% generic)
                if (outSnapshots != null && t >= 4 && t <= 6 && snappedTurns.Add(t))
                {
                    var cloned = state.CloneFastExact(seed);
                    // Snapshot-restore equivalence check: verify cloned runner matches live state
                    var checkRunner = MatchRunner.AttachPlaying(cloned.CloneFastExact(seed));
                    var checkActs = Arena.SmartLegalActions(checkRunner, capForFixedPolicy: false);
                    bool fidelityOk = checkRunner.ActivePlayer == runner.ActivePlayer
                        && cloned.TurnNumber == state.TurnNumber
                        && cloned.Players[aiSeat].Leader.Life == state.Players[aiSeat].Leader.Life
                        && cloned.Players[1 - aiSeat].Leader.Life == state.Players[1 - aiSeat].Leader.Life
                        && cloned.Players[aiSeat].Hand.Count == state.Players[aiSeat].Hand.Count
                        && checkActs.Count == actions.Count;
                    outSnapshots.Add(new MidgameCellSnapshot
                    {
                        CellKey = GenericCellKey(state, aiSeat),
                        Turn = t,
                        AiSeat = aiSeat,
                        EpisodeSeed = seed,
                        FidelityOk = fidelityOk,
                        Snapshot = cloned,
                    });
                }

                int picked;
                if (exploreFirstTurn && t == startTurn && actions.Count > 1 && rng.NextDouble() < 0.65)
                {
                    // Generic Boltzmann/top-k branch perturbation on the return turn
                    int k = Math.Min(actions.Count, 4);
                    picked = rng.Next(k);
                }
                else
                {
                    picked = aiAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), aiTracker);
                }
                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                var act = actions[picked];
                if (act.Kind == PlayerActionKind.PlayCard && act.Subject != null)
                {
                    if (zeroCards.Contains(act.Subject.EntityId))
                        turnZeroPlayed[t] = turnZeroPlayed.TryGetValue(t, out int zp) ? zp + 1 : 1;
                    string cname = Arena.CardName(act.Subject.Def) ?? act.Subject.Def?.Name ?? "";
                    if (cname.Contains("创造物")) met.ArtifactsPlayed.Add(cname);
                }
                if (!runner.Execute(act)) break;
                int afterFoeHp = state.Players[1 - aiSeat].Leader.Life;
                if (afterFoeHp < turnFoeHpMin[t]) turnFoeHpMin[t] = afterFoeHp;
            }
            else
            {
                int picked = oppAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), oppTracker);
                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                if (!runner.Execute(actions[picked])) break;
            }
        }

        met.Won = runner.Winner() == aiSeat;
        var sortedTurns = turnZeroStart.Keys.OrderBy(x => x).ToList();
        int firstRetainTurn = int.MaxValue;
        for (int i = 0; i < sortedTurns.Count - 1; i++)
        {
            int t = sortedTurns[i];
            int tNext = sortedTurns[i + 1];
            int zp = turnZeroPlayed.TryGetValue(t, out int c) ? c : 0;
            if (turnHadLegalZero.Contains(t) && turnZeroStart[tNext] > 0 && zp < turnZeroStart[t])
            {
                met.RetainedZero = true;
                if (t < firstRetainTurn) firstRetainTurn = t;
            }
        }
        foreach (int t in sortedTurns)
        {
            int dmg = Math.Max(0, turnFoeHpStart[t] - turnFoeHpMin[t]);
            if (dmg > met.MaxTurnDmg) met.MaxTurnDmg = dmg;
            if (met.RetainedZero && t > firstRetainTurn && dmg >= 10 && (turnZeroPlayed.TryGetValue(t, out int zp) && zp > 0))
                met.ZeroUsedInBurst = true;
        }
        if (outSnapshots != null)
            foreach (var sn in outSnapshots) sn.OriginalWon = met.Won;
        return met;
    }

    public static int Run(string rnetPath, int gamesPerMatchup, int workers, string outJsonPath)
    {
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        int wCount = Math.Clamp(workers, 1, 16);
        var workerPools = Enumerable.Range(0, wCount).AsParallel().Select(_ => settings.LoadPool(gameRoot)).ToArray();
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var masterPool = workerPools[0];
        var masterView = views[0];
        var encoder = new OmegaEncoder(masterPool);
        var ladder = OmegaTrainingPipeline.LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);
        using var inf = new NativeSimdInferencer(rnetPath);

        var matchups = new (string AiName, string OppName)[]
        {
            ("虫妖", "混土增幅法"),
            ("造物鱼", "中速皇"),
            ("混土增幅法", "中速皇"),
        };

        var summaryList = new List<object>();
        const int sims = 4;
        const int branchesPerReturn = 4;

        foreach (var (aiName, oppName) in matchups)
        {
            var aiDeck = ladder.First(d => d.Deck.Name == aiName);
            var oppDeck = ladder.First(d => d.Deck.Name == oppName);

            // Arm 1: Normal full games + generic midgame snapshot archive
            var normalMetrics = new ConcurrentBag<EpisodeMetrics>();
            var archive = new ConcurrentBag<MidgameCellSnapshot>();
            int cursor = -1;
            Parallel.For(0, wCount, w =>
            {
                var rt = workerPools[w];
                var vw = views[w];
                int idx;
                while ((idx = Interlocked.Increment(ref cursor)) < gamesPerMatchup)
                {
                    int seed = 910000 + idx * 31;
                    var state = rt.CreateBattleState(seed, vw, loadInstalledContent: false, captureBattleLogs: false);
                    var snaps = new List<MidgameCellSnapshot>();
                    var m = PlayFromState(rt, state, 0, seed, aiDeck, oppDeck, encoder, inf, sims, alreadyPlaying: false, exploreFirstTurn: false, outSnapshots: snaps);
                    normalMetrics.Add(m);
                    foreach (var sn in snaps) archive.Add(sn);
                }
            });

            // Select rarest/most-novel generic cells (equal budget: M = gamesPerMatchup / branchesPerReturn)
            var cellCounts = archive.GroupBy(s => s.CellKey).ToDictionary(g => g.Key, g => g.Count());
            int returnCount = Math.Max(4, gamesPerMatchup / branchesPerReturn);
            var selectedRoots = archive
                .OrderBy(s => cellCounts[s.CellKey])
                .ThenBy(s => s.EpisodeSeed)
                .Take(returnCount)
                .ToList();

            // Arm 2: Paired Same-Root Control vs Go-Explore on IDENTICAL 4 determinized worlds & IDENTICAL budget
            var ctrlMetrics = new ConcurrentBag<EpisodeMetrics>();
            var geAllMetrics = new ConcurrentBag<EpisodeMetrics>();
            int geBetterRoots = 0, ctrlBetterRoots = 0, tieRoots = 0;
            int ctrlBestOf4Wins = 0, geBestOf4Wins = 0;
            int fidelityMismatches = selectedRoots.Count(r => !r.FidelityOk);
            int rootCursor = -1;
            Parallel.For(0, wCount, w =>
            {
                var rt = workerPools[w];
                int rIdx;
                while ((rIdx = Interlocked.Increment(ref rootCursor)) < selectedRoots.Count)
                {
                    var root = selectedRoots[rIdx];
                    int cWins = 0, gWins = 0;
                    for (int b = 0; b < branchesPerReturn; b++)
                    {
                        int bSeed = Seeds.Combine(root.EpisodeSeed, 55000 + b * 997);
                        // Exact same determinized hidden world & search budget for both Control and Explore!
                        var detCtrl = root.Snapshot.CloneDeterminized(root.AiSeat, bSeed);
                        var mc = PlayFromState(rt, detCtrl, root.AiSeat, bSeed, aiDeck, oppDeck, encoder, inf, sims, alreadyPlaying: true, exploreFirstTurn: false);
                        ctrlMetrics.Add(mc);
                        if (mc.Won) cWins++;

                        var detExp = root.Snapshot.CloneDeterminized(root.AiSeat, bSeed);
                        var mg = PlayFromState(rt, detExp, root.AiSeat, bSeed, aiDeck, oppDeck, encoder, inf, sims, alreadyPlaying: true, exploreFirstTurn: true);
                        geAllMetrics.Add(mg);
                        if (mg.Won) gWins++;
                    }
                    if (cWins > 0) Interlocked.Increment(ref ctrlBestOf4Wins);
                    if (gWins > 0) Interlocked.Increment(ref geBestOf4Wins);
                    if (gWins > cWins) Interlocked.Increment(ref geBetterRoots);
                    else if (cWins > gWins) Interlocked.Increment(ref ctrlBetterRoots);
                    else Interlocked.Increment(ref tieRoots);
                }
            });

            var nm = normalMetrics.ToList();
            var cm = ctrlMetrics.ToList();
            var gm = geAllMetrics.ToList();
            double ctrlMeanWr = cm.Average(x => x.Won ? 1.0 : 0.0);
            double geMeanWr = gm.Average(x => x.Won ? 1.0 : 0.0);
            var entry = new
            {
                matchup = $"{aiName} vs {oppName}",
                normalGames = nm.Count,
                normalWinRate = Math.Round(nm.Average(x => x.Won ? 1.0 : 0.0), 4),
                normalAvgMaxTurnDmg = Math.Round(nm.Average(x => (double)x.MaxTurnDmg), 2),
                normalBurst15Rate = Math.Round(nm.Average(x => x.MaxTurnDmg >= 15 ? 1.0 : 0.0), 4),
                uniqueMidgameCells = cellCounts.Count,
                pairedRoots = selectedRoots.Count,
                snapshotFidelityMismatches = fidelityMismatches,
                pairedRolloutsPerArm = gm.Count,
                pairedControlMeanWR = Math.Round(ctrlMeanWr, 4),
                pairedExploreMeanWR = Math.Round(geMeanWr, 4),
                pairedMeanDelta = Math.Round(geMeanWr - ctrlMeanWr, 4),
                pairedControlBestOf4WR = Math.Round((double)ctrlBestOf4Wins / Math.Max(1, selectedRoots.Count), 4),
                pairedExploreBestOf4WR = Math.Round((double)geBestOf4Wins / Math.Max(1, selectedRoots.Count), 4),
                pairedExploreBetterRoots = geBetterRoots,
                pairedControlBetterRoots = ctrlBetterRoots,
                pairedTieRoots = tieRoots,
                pairedControlAvgMaxTurnDmg = Math.Round(cm.Average(x => (double)x.MaxTurnDmg), 2),
                pairedExploreAvgMaxTurnDmg = Math.Round(gm.Average(x => (double)x.MaxTurnDmg), 2),
                pairedControlBurst15Rate = Math.Round(cm.Average(x => x.MaxTurnDmg >= 15 ? 1.0 : 0.0), 4),
                pairedExploreBurst15Rate = Math.Round(gm.Average(x => x.MaxTurnDmg >= 15 ? 1.0 : 0.0), 4),
            };
            summaryList.Add(entry);
            Console.WriteLine($"[GoExplore-Paired] {aiName} vs {oppName}: roots={selectedRoots.Count} (fidelityErr={fidelityMismatches}) | CtrlMeanWR={entry.pairedControlMeanWR:P1} vs ExpMeanWR={entry.pairedExploreMeanWR:P1} (delta={entry.pairedMeanDelta:+0.0%;-0.0%}) | BestOf4 Ctrl={entry.pairedControlBestOf4WR:P1} vs Exp={entry.pairedExploreBestOf4WR:P1} | PairW/L/T={geBetterRoots}/{ctrlBetterRoots}/{tieRoots}");
        }

        var output = new
        {
            rnet = Path.GetFileName(rnetPath),
            elapsedSec = Math.Round(sw.Elapsed.TotalSeconds, 1),
            matchups = summaryList,
        };
        string json = JsonSerializer.Serialize(output, new JsonSerializerOptions { WriteIndented = true });
        if (!string.IsNullOrWhiteSpace(outJsonPath))
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outJsonPath))!);
            File.WriteAllText(outJsonPath, json);
        }
        Console.WriteLine($"[GoExplore] DONE in {sw.Elapsed.TotalSeconds:F1}s");
        return 0;
    }
}
