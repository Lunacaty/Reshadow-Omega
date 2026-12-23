using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.DeckSearch.V10;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V11;

/// <summary>
/// Automated Human Replay Regression Suite (Blunder &amp; Combo Lethal Gate).
/// Every future V10.5/V11 checkpoint or search configuration MUST pass these real-game
/// human benchmarks before deployment to Reshadow.exe.
/// </summary>
public sealed class V11RegressionSuite
{
    public sealed record CaseResult(
        string Id,
        bool Passed,
        string ChosenAction,
        string Detail,
        long ElapsedMs);

    public sealed record SuiteReport(
        int RoachOtkPassed,
        int RoachOtkTotal,
        int BlunderPassed,
        int BlunderTotal,
        List<CaseResult> Cases)
    {
        public bool AllPassed => RoachOtkPassed == RoachOtkTotal && BlunderPassed == BlunderTotal;
    }

    internal static List<CaseResult> RunRoachOtkSuite(
        CardPoolRuntime pool,
        V9RuleGraph graph,
        V9RuleGraphIndex index,
        string replaysDir)
    {
        var cases = new (string Id, string File, int Turn)[]
        {
            ("OTK-1 (233308 T8 17HP Carbuncle+3PP)", "20261221_233308_虫妖_vs_混土增幅法.replay.json", 8),
            ("OTK-2 (233538 T8 16HP Knockback+Bayle)", "20261221_233538_虫妖_vs_混土增幅法.replay.json", 8),
            ("OTK-3 (234004 T9 19HP FullBoard)", "20261221_234004_虫妖_vs_混土增幅法.replay.json", 9),
            ("OTK-4 (234358 T10 15HP WardClear)", "20261221_234358_虫妖_vs_混土增幅法.replay.json", 10),
        };

        var kb = new V10SymbolicTeacher.AstKnowledge(graph, new V9AxisCatalog(graph));
        var results = new List<CaseResult>();

        foreach (var (id, file, targetTurn) in cases)
        {
            string fullPath = Path.Combine(replaysDir, file);
            if (!File.Exists(fullPath))
            {
                results.Add(new CaseResult(id, false, "MISSING", $"Replay not found: {fullPath}", 0));
                continue;
            }
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var rf = BattleReplayFile.Load(fullPath);
            var rp = new BattleReplayPlayer(pool, rf);
            var w = V9MatchWorld.AttachLive(pool, rp.Runner, graph, index, rp.Deck0, rp.Deck1);
            while (!rp.IsAtEnd)
            {
                if (rp.Runner.Phase == MatchPhase.Playing)
                {
                    w.SyncLive(rp.Runner.ActivePlayer);
                    if (rp.Runner.ActivePlayer == 0 && rp.State.PlayerTurnNumber(0) == targetTurn)
                        break;
                }
                rp.StepForward();
            }

            int startHp = rp.State.Players[1].Leader?.Life ?? 0;
            var teacher = new V10SymbolicTeacher(kb, 0, seed: 20261222, beam: null, solverBudget: 420);
            int steps = 0;
            for (int s = 0; s < 32 && rp.Runner.Phase == MatchPhase.Playing; s++)
            {
                int actSeat = rp.Runner.PendingChoice?.PlayerId ?? rp.Runner.ActivePlayer;
                if (actSeat != 0) break;
                w.SyncLive(0);
                if (!w.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: false)) break;
                int pick = teacher.TryExactLethalOnly(w, out _);
                if (pick < 0) break;
                steps++;
                if (rp.Runner.PendingChoice != null)
                {
                    var ans = w.CurrentPromptMenu != null && pick < w.CurrentPromptMenu.Choices.Count
                        ? w.CurrentPromptMenu.Choices[pick]
                        : rp.Runner.PendingChoice.Candidates.Take(rp.Runner.PendingChoice.MinSelect).ToArray();
                    rp.Runner.SubmitChoice(rp.Runner.PendingChoice.ChoiceId, ans);
                }
                else
                {
                    rp.Runner.Execute(w.CurrentLegal[pick]);
                }
            }
            int endHp = rp.State.Players[1].Leader?.Life ?? 0;
            bool ok = endHp <= 0 || rp.State.Winner() == 0;
            results.Add(new CaseResult(
                id, ok,
                ok ? $"LETHAL ({steps} steps)" : $"MISS (endHP={endHp})",
                $"oppHP {startHp} -> {endHp}",
                sw.ElapsedMilliseconds));
        }

        return results;
    }

    internal static List<CaseResult> RunBlunderSuite(
        CardPoolRuntime pool,
        V9RuleGraph graph,
        V9RuleGraphIndex index,
        string replaysDir,
        V11SearchConfig searchCfg,
        Func<IReadOnlyList<V11EvalRequest>, V11EvalResult[]> batchEval)
    {
        var results = new List<CaseResult>();
        string path135426 = Path.Combine(replaysDir, "20261222_135426_虫妖_vs_混土增幅法.replay.json");
        if (!File.Exists(path135426))
        {
            results.Add(new CaseResult("BLUNDER-SUITE", false, "MISSING", $"Replay not found: {path135426}", 0));
            return results;
        }

        var rf = BattleReplayFile.Load(path135426);
        var ast = new V11AstAnalyzer(graph);
        var search = new V11TurnSearch(ast, searchCfg);

        (V9MatchWorld world, V10OwnHandClock clock, int turnActs) RebuildTo(int targetStep)
        {
            var rp = new BattleReplayPlayer(pool, rf);
            var w = V9MatchWorld.AttachLive(pool, rp.Runner, graph, index, rp.Deck0, rp.Deck1);
            var clk = new V10OwnHandClock();
            clk.Reset(rp.State);
            int ta = 0, lastS = -1, lastT = -1;
            for (int s = 0; s < targetStep; s++)
            {
                if (rp.Runner.Phase == MatchPhase.Playing)
                {
                    int act = rp.Runner.ActivePlayer;
                    int tn = rp.State.PlayerTurnNumber(act);
                    if (act != lastS || tn != lastT) { lastS = act; lastT = tn; ta = 0; }
                    w.SyncLive(act);
                    clk.Observe(rp.State);
                    ta++;
                }
                rp.StepForward();
                if (rp.Runner.Phase == MatchPhase.Playing)
                {
                    w.SyncLive(rp.Runner.ActivePlayer);
                    clk.Observe(rp.State);
                }
            }
            if (rp.Runner.Phase == MatchPhase.Playing)
            {
                int act = rp.Runner.ActivePlayer;
                int tn = rp.State.PlayerTurnNumber(act);
                if (act != lastS || tn != lastT) ta = 0;
                w.SyncLive(act);
                clk.Observe(rp.State);
            }
            return (w, clk, ta);
        }

        string DescribeKey(BattleState st, IReadOnlyList<PlayerAction> legal, ActionKey key)
        {
            var a = legal.FirstOrDefault(x => ActionKey.From(x).Equals(key));
            if (a == null) return key.ToString();
            string sn = a.Subject?.Def?.NameChs ?? a.Subject?.Def?.Name ?? "";
            string tn = a.Target?.Zone == ZoneRef.Leader ? "Leader" : (a.Target?.Def?.NameChs ?? a.Target?.Def?.Name ?? "");
            return a.Kind switch
            {
                PlayerActionKind.EndTurn => "EndTurn",
                PlayerActionKind.PlayCard => $"PlayCard({sn})",
                PlayerActionKind.Attack => $"Attack({sn}->{tn})",
                PlayerActionKind.Evolve => $"Evolve({sn})",
                PlayerActionKind.SuperEvolve => $"SuperEvolve({sn})",
                PlayerActionKind.EngageAmulet => $"Engage({sn})",
                _ => a.Kind.ToString(),
            };
        }

        // Case B1: T6 step 44 (must play 1c 魔焰毁灭者 or spell, NOT pass with PP/0c-1c plays!)
        {
            var (w, clk, ta) = RebuildTo(44);
            var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
            var outcome = search.Search(w, clk, 1, ta, seed: 1001, batchEval);
            var act = legal.FirstOrDefault(a => ActionKey.From(a).Equals(outcome.BestFirstAction));
            bool ok = act != null && act.Kind == PlayerActionKind.PlayCard;
            results.Add(new CaseResult(
                "B1-TempoSanity (135426 T6 step44 play 1c FlameDestroyer)",
                ok, DescribeKey(w.State, legal, outcome.BestFirstAction),
                $"line=[{outcome.BestLineSummary}] score={outcome.BestScore:+0.000} evals={outcome.NodesEvaluated} batches={outcome.BatchCalls}",
                outcome.ElapsedMs));
        }

        // Case B2: T6 step 45 (8/6 Flame Destroyer on board vs two 1/1s, 0 PP, 2 SEP -> MUST NOT SuperEvolve!)
        {
            var (w, clk, ta) = RebuildTo(45);
            var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
            var outcome = search.Search(w, clk, 1, ta, seed: 1002, batchEval);
            var act = legal.FirstOrDefault(a => ActionKey.From(a).Equals(outcome.BestFirstAction));
            bool ok = act != null && act.Kind != PlayerActionKind.SuperEvolve;
            results.Add(new CaseResult(
                "B2-HoldSEP (135426 T6 step45 do NOT SuperEvolve into 1/1)",
                ok, DescribeKey(w.State, legal, outcome.BestFirstAction),
                $"line=[{outcome.BestLineSummary}] score={outcome.BestScore:+0.000} evals={outcome.NodesEvaluated} batches={outcome.BatchCalls}",
                outcome.ElapsedMs));
        }

        // Case B3: T8 step 79 (5/5 FULL BOARD -> MUST NOT cast full-board 唤鬼术; MUST trade or better!)
        {
            var (w, clk, ta) = RebuildTo(79);
            var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
            var outcome = search.Search(w, clk, 1, ta, seed: 1003, batchEval);
            var act = legal.FirstOrDefault(a => ActionKey.From(a).Equals(outcome.BestFirstAction));
            var (ovf, _, _) = ast.InspectAction(w.State, 1, act);
            bool ok = act != null && !(act.Kind == PlayerActionKind.PlayCard && ovf > 0 && !ast.GetProfile(act.Subject?.Def).HasNonSummonUtility);
            results.Add(new CaseResult(
                "B3-NoFullBoardOverflow1 (135426 T8 step79 5/5 board no wasted summon)",
                ok, DescribeKey(w.State, legal, outcome.BestFirstAction),
                $"ovf={ovf} line=[{outcome.BestLineSummary}] score={outcome.BestScore:+0.000} evals={outcome.NodesEvaluated} batches={outcome.BatchCalls}",
                outcome.ElapsedMs));
        }

        // Case B4: T8 step 80 (5/5 FULL BOARD 2nd 唤鬼术 -> MUST NOT cast full-board 唤鬼术!)
        {
            var (w, clk, ta) = RebuildTo(80);
            var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
            var outcome = search.Search(w, clk, 1, ta, seed: 1004, batchEval);
            var act = legal.FirstOrDefault(a => ActionKey.From(a).Equals(outcome.BestFirstAction));
            var (ovf, _, _) = ast.InspectAction(w.State, 1, act);
            bool ok = act != null && !(act.Kind == PlayerActionKind.PlayCard && ovf > 0 && !ast.GetProfile(act.Subject?.Def).HasNonSummonUtility);
            results.Add(new CaseResult(
                "B4-NoFullBoardOverflow2 (135426 T8 step80 5/5 board no wasted summon)",
                ok, DescribeKey(w.State, legal, outcome.BestFirstAction),
                $"ovf={ovf} line=[{outcome.BestLineSummary}] score={outcome.BestScore:+0.000} evals={outcome.NodesEvaluated} batches={outcome.BatchCalls}",
                outcome.ElapsedMs));
        }

        // Case B5: T8 step 81 (5/5 FULL BOARD with 3/3 ready to free-kill 2/2 -> MUST attack 2/2 instead of blind EndTurn/D-Climb!)
        {
            var (w, clk, ta) = RebuildTo(81);
            var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
            var outcome = search.Search(w, clk, 1, ta, seed: 1005, batchEval);
            var act = legal.FirstOrDefault(a => ActionKey.From(a).Equals(outcome.BestFirstAction));
            bool ok = act != null && act.Kind == PlayerActionKind.Attack;
            results.Add(new CaseResult(
                "B5-FreeBoardTrade (135426 T8 step81 3/3 kills 2/2 before EndTurn/DClimb)",
                ok, DescribeKey(w.State, legal, outcome.BestFirstAction),
                $"line=[{outcome.BestLineSummary}] score={outcome.BestScore:+0.000} evals={outcome.NodesEvaluated} batches={outcome.BatchCalls}",
                outcome.ElapsedMs));
        }

        // Case B6: Anti-Pass Sanity Check on full-PP T4 (PP=4/4 vs 5 enemy followers -> MUST play a card, NEVER pass!)
        {
            int stepT4 = FindTurnStartStep(rf, pool, targetActor: 1, targetTurn: 4);
            if (stepT4 >= 0)
            {
                var (w, clk, ta) = RebuildTo(stepT4);
                var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
                var outcome = search.Search(w, clk, 1, ta, seed: 1006, batchEval);
                var act = legal.FirstOrDefault(a => ActionKey.From(a).Equals(outcome.BestFirstAction));
                bool ok = act != null && act.Kind != PlayerActionKind.EndTurn;
                results.Add(new CaseResult(
                    "B6-AntiPassT4 (135426 T4 PP=4/4 must NOT pass turn)",
                    ok, DescribeKey(w.State, legal, outcome.BestFirstAction),
                    $"line=[{outcome.BestLineSummary}] score={outcome.BestScore:+0.000} evals={outcome.NodesEvaluated} batches={outcome.BatchCalls}",
                    outcome.ElapsedMs));
            }
        }

        // Case B7: Anti-Pass Sanity Check on full-PP T7 (PP=7/7 vs 6/8 Irene -> MUST play a card, NEVER pass!)
        {
            int stepT7 = FindTurnStartStep(rf, pool, targetActor: 1, targetTurn: 7);
            if (stepT7 >= 0)
            {
                var (w, clk, ta) = RebuildTo(stepT7);
                var legal = w.Runner.GetLegalActions(includeExtraPpCancellation: true);
                var outcome = search.Search(w, clk, 1, ta, seed: 1007, batchEval);
                var act = legal.FirstOrDefault(a => ActionKey.From(a).Equals(outcome.BestFirstAction));
                bool ok = act != null && act.Kind != PlayerActionKind.EndTurn;
                results.Add(new CaseResult(
                    "B7-AntiPassT7 (135426 T7 PP=7/7 must NOT pass turn)",
                    ok, DescribeKey(w.State, legal, outcome.BestFirstAction),
                    $"line=[{outcome.BestLineSummary}] score={outcome.BestScore:+0.000} evals={outcome.NodesEvaluated} batches={outcome.BatchCalls}",
                    outcome.ElapsedMs));
            }
        }

        return results;
    }

    private static int FindTurnStartStep(BattleReplayFile rf, CardPoolRuntime pool, int targetActor, int targetTurn)
    {
        var rp = new BattleReplayPlayer(pool, rf);
        for (int s = 0; s < rp.TotalLogicalSteps; s++)
        {
            if (rp.Runner.Phase == MatchPhase.Playing &&
                rp.Runner.ActivePlayer == targetActor &&
                rp.State.PlayerTurnNumber(targetActor) == targetTurn)
                return s;
            rp.StepForward();
        }
        return -1;
    }
}
