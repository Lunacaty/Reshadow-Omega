using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

internal static class V10TeacherProbe
{
    private enum Mode
    {
        GreedyVsGreedy = 0,
        SymFastVsGreedy = 1,
        BeamVsBeam = 2,
        SymBeamVsBeam = 3,
    }

    private sealed record GameSummary(
        int Seed,
        int Outcome, // 1=Roach win, 0=draw, -1=Roach loss, -9=invalid
        int Turns,
        int RoachMaxFaceDmg,
        int RoachMaxCombo,
        int ZeroLegal,
        int ZeroHeld,
        int ZeroGe2,
        int ZeroSame,
        int ProofHits,
        int LethalHits,
        int UnlockHits,
        int ShieldHits,
        int FinalOppHp,
        int FinalHandCount,
        int FinalZeroInHand,
        int FinalRoachInHand,
        int FinalBounceInHand,
        int MaxBoardWardTurnsLate,
        int PeakComboPotential,
        List<string> HighlightLog);

    public static int Run(string[] args)
    {
        int games = args.Length >= 2 && int.TryParse(args[1], out int g) ? Math.Clamp(g, 2, 200) : 30;

        var root = Stage1SelfTest.FindGameRoot();
        var pool = V9WaveServer.LoadStandardPool(root);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster = V9WaveServer.Load14DeckRoster(pool, root, Path.Combine(root, "build", "decks", "ladder-sv2-01"));
        var graph = V9RuleGraphCompiler.Compile(
            pool,
            roster.SelectMany(x => x.Deck.Cards.Select(c => c.cardId)).Distinct().ToArray(),
            permuteSeed: 0);
        var index = V9RuleGraphExporter.BuildIndexOnly(graph);
        var catalog = new V9AxisCatalog(graph);
        var kb = new V10SymbolicTeacher.AstKnowledge(graph, catalog);
        var cardProfiles = pool.AllCards.Values.ToDictionary(c => c.CardId, c => AstCardRoleScanner.AnalyzeCard(c, pool));

        Console.WriteLine($"[Probe] Loaded 14 decks. Deck 8={roster[8].DeckKey}, Deck 11={roster[11].DeckKey}");
        PrintDeck8Audit(pool, roster[8], kb);

        int workers = Math.Max(1, Math.Min(Environment.ProcessorCount, 48));
        var workerPools = Enumerable.Range(0, workers).Select(_ =>
        {
            var wp = V9WaveServer.LoadStandardPool(root);
            V9ObservationEncoder.PrewarmSchema(wp.Schema);
            return wp;
        }).ToArray();
        var workerViews = workerPools.Select(p => p.ToCardPoolView()).ToArray();

        bool baselineMode = args.Length >= 3 && args[2] == "baseline";
        if (baselineMode)
        {
            string deckPath = args.Length >= 4 ? args[3] : "/workspace/reshadow-v10-symteacher-test/3222d277.deck.json";
            RunBaselineSwordCheck(workerPools, workerViews, roster, deckPath, games);
            return 0;
        }
        bool rosterMode = args.Length >= 3 && args[2] == "roster";
        if (rosterMode)
        {
            RunRosterCheck(workerPools, workerViews, roster, graph, index, kb, cardProfiles, games);
            return 0;
        }
        bool fastOnly = args.Length >= 3 && args[2] == "fast";
        var modes = fastOnly ? new[] { Mode.SymFastVsGreedy } : new[] { Mode.GreedyVsGreedy, Mode.SymFastVsGreedy, Mode.BeamVsBeam, Mode.SymBeamVsBeam };
        foreach (var mode in modes)
        {
            var sw = Stopwatch.StartNew();
            var results = new GameSummary[games];
            int nextIdx = -1;
            var tasks = Enumerable.Range(0, workers).Select(wi => Task.Run(() =>
            {
                var wp = workerPools[wi];
                var wv = workerViews[wi];
                while (true)
                {
                    int idx = System.Threading.Interlocked.Increment(ref nextIdx);
                    if (idx >= games) break;
                    int firstPlayer = idx % 2;
                    int cell = (8 * 14 + 11) * 2 + firstPlayer;
                    int seed = 100001 + idx * 97;
                    results[idx] = PlayOne(wp, wv, roster, graph, index, kb, cardProfiles, cell, seed, mode);
                }
            })).ToArray();
            Task.WaitAll(tasks);
            sw.Stop();
            PrintModeSummary(mode, results, sw.Elapsed.TotalSeconds);
        }
        return 0;
    }

    private static void PrintDeck8Audit(CardPoolRuntime pool, (string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile) deck8, V10SymbolicTeacher.AstKnowledge kb)
    {
        Console.WriteLine("=== DECK 8 AST RECOGNITION AUDIT (UPGRADED) ===");
        foreach (var (cid, cnt) in deck8.Deck.Cards.OrderBy(x => x.cardId))
        {
            pool.AllCards.TryGetValue(cid, out var def);
            kb.Catalog.Scale.Faces.TryGetValue(cid, out var f);
            bool engRet = kb.Catalog.Scale.EngageReturns.Contains(cid);
            bool disc = kb.SelfDiscountCards.Contains(cid);
            bool fDmg = kb.FollowerDamageOnPlay.Contains(cid);
            int sePp = kb.SuperEvoPpRecovery.GetValueOrDefault(cid);
            if (def == null) continue;
            if (def.BaseCost <= 1 || disc || fDmg || engRet || sePp > 0 || (f != null && (f.Strike >= 0 || f.Makes > 0 || f.Recycle)))
            {
                Console.WriteLine($"  cid={cid} x{cnt} cost={def.BaseCost} kind={def.Kind} name='{def.Name}' | " +
                    $"Strike={f?.Strike ?? -9} Makes={f?.Makes ?? 0}(At={f?.At ?? 0}) Recycle={f?.Recycle ?? false} EngageRet={engRet} SelfDiscount={disc} FollowerDmg={fDmg} SuperEvoPP=+{sePp}");
            }
        }
        Console.WriteLine($"  Global AST counts: SelfDiscount={kb.SelfDiscountCards.Count}, FollowerDmgOnPlay={kb.FollowerDamageOnPlay.Count}, Terminals={kb.Catalog.Scale.Terminals}, Pumps={kb.Catalog.Scale.Pumps}");
    }

    private static GameSummary PlayOne(
        CardPoolRuntime pool,
        CardPool poolView,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,
        V9RuleGraphIndex index,
        V10SymbolicTeacher.AstKnowledge kb,
        Dictionary<int, CardSemanticProfile> cardProfiles,
        int cell,
        int seed,
        Mode mode)
    {
        var world = new V9MatchWorld(pool, roster, graph, index, cell, seed, extended: true, cachedPoolView: poolView);
        const int roachSeat = 0;
        const int havenSeat = 1;

        bool useBeamRoach = mode is Mode.BeamVsBeam or Mode.SymBeamVsBeam;
        bool useBeamHaven = mode is Mode.BeamVsBeam or Mode.SymBeamVsBeam;
        bool useSymRoach = mode is Mode.SymFastVsGreedy or Mode.SymBeamVsBeam;

        var beamRoach = useBeamRoach
            ? new BootstrapBeamTeacher(pool, roster[8].Deck, cardProfiles, beamWidth: 10, maxDepth: 9, bridgeTopK: 1, determinizations: 1)
            : null;
        var beamHaven = useBeamHaven
            ? new BootstrapBeamTeacher(pool, roster[11].Deck, cardProfiles, beamWidth: 10, maxDepth: 9, bridgeTopK: 1, determinizations: 1)
            : null;
        var symRoach = useSymRoach
            ? new V10SymbolicTeacher(kb, roachSeat, seed, beam: beamRoach, solverBudget: 420)
            : null;

        var audit = new V10Live.ZeroOpportunityAudit();
        int curTurn = -1, curTurnFaceDmg = 0, roachMaxFaceDmg = 0, roachMaxCombo = 0;
        int wardLateTurns = 0, lastWardTurn = -1, peakPot = 0;
        var log = new List<string>();
        int steps = 0;
        int outcome = -9;

        while (steps < 450)
        {
            if (world.Runner.Phase == MatchPhase.Finished)
            {
                var sc = world.Score(roachSeat);
                outcome = sc == 1 ? 1 : sc == 0 ? -1 : 0;
                break;
            }
            if (!world.PrepareDecision() || world.ActionCount <= 0)
            {
                outcome = -9;
                break;
            }

            int actor = world.CurrentActor;
            var st = world.State;
            int turn = world.CurrentIsMulligan ? 0 : st.PlayerTurnNumber(actor);
            int pick;
            string tag = "base";

            if (actor == roachSeat && symRoach != null)
            {
                if (turn >= 7 && world.CurrentPrompt == null && !world.CurrentIsMulligan && turn != lastWardTurn)
                {
                    lastWardTurn = turn;
                    if (st.Players[1 - roachSeat].Board.Any(e => st.HasEffectiveKeyword(e, st.Schema.Keyword("ward"))))
                        wardLateTurns++;
                    int pot = symRoach.EstimateTurnPotential(world);
                    if (pot > peakPot) peakPot = pot;
                }
                pick = symRoach.ChooseAction(world, out tag);
            }
            else if (world.CurrentIsMulligan)
            {
                var b = actor == roachSeat ? beamRoach : beamHaven;
                if (b != null)
                {
                    var toss = b.Mulligan(st, actor);
                    pick = Math.Max(0, V9MatchWorld.FindChoice(world.CurrentPromptMenu, toss));
                }
                else pick = V9Guide.SelectPublicPendingChoiceIndex(world.CurrentPrompt, world.CurrentPromptMenu, st, actor, world.Runner);
            }
            else if (world.CurrentPrompt != null)
            {
                var b = actor == roachSeat ? beamRoach : beamHaven;
                if (b != null)
                {
                    var ans = b.AnswerPendingChoice(world.Runner, world.CurrentPrompt);
                    pick = V9MatchWorld.FindChoice(world.CurrentPromptMenu, ans);
                    if (pick < 0) pick = V9Guide.SelectPublicPendingChoiceIndex(world.CurrentPrompt, world.CurrentPromptMenu, st, actor, world.Runner);
                }
                else pick = V9Guide.SelectPublicPendingChoiceIndex(world.CurrentPrompt, world.CurrentPromptMenu, st, actor, world.Runner);
            }
            else
            {
                var b = actor == roachSeat ? beamRoach : beamHaven;
                pick = b != null
                    ? b.ChooseActionIndex(world.Runner, world.CurrentLegal, seed + steps * 31)
                    : V9Guide.PickGreedyPublicAction(world.Runner, world.CurrentLegal);
            }

            int oppSeat = 1 - actor;
            int oppLifeBefore = st.Players[oppSeat].Leader?.Life ?? 0;
            int actorLifeBefore = st.Players[actor].Leader?.Life ?? 0;
            int evStart = st.EventLog.Count;
            var mainAct = world.CurrentPrompt == null && !world.CurrentIsMulligan ? world.CurrentLegal[pick] : null;
            if (mainAct != null)
            {
                foreach (var opt in world.CurrentLegal)
                    if (opt.Kind == PlayerActionKind.PlayCard && opt.Subject is { } card &&
                        card.PlayerId == actor && st.EffectiveCost(card) == 0 &&
                        st.Players[actor].Hand.Contains(card))
                        audit.Observe(actor, card.EntityId, turn, card.Def?.CardId ?? -1);
            }

            string actDesc = null;
            if (actor == roachSeat && mainAct != null)
            {
                int zeroInHand = st.Players[roachSeat].Hand.Count(h => st.EffectiveCost(h) == 0);
                int pp = st.ReadCounter(roachSeat, st.Schema.Counter("pp")) + st.Players[roachSeat].BonusPp;
                int cmb = st.ReadCounter(roachSeat, st.Schema.Counter("combo"));
                string subj = mainAct.Subject?.Def?.Name ?? mainAct.Kind.ToString();
                int cost = mainAct.Subject != null ? st.EffectiveCost(mainAct.Subject) : 0;
                actDesc = $"T{turn}(pp={pp},c={cmb},z={zeroInHand},oppHP={oppLifeBefore}) [{tag}] {mainAct.Kind}:{subj}(c{cost})";
            }

            if (!world.Apply(pick))
            {
                outcome = -9;
                break;
            }

            int oppLifeAfter = st.Players[oppSeat].Leader?.Life ?? 0;
            int dmg = Math.Max(0, oppLifeBefore - oppLifeAfter);
            int heal = Math.Max(0, (st.Players[actor].Leader?.Life ?? 0) - actorLifeBefore);
            if (actor == roachSeat && mainAct != null)
            {
                if (turn != curTurn) { curTurn = turn; curTurnFaceDmg = 0; }
                curTurnFaceDmg += dmg;
                if (curTurnFaceDmg > roachMaxFaceDmg) roachMaxFaceDmg = curTurnFaceDmg;
                int c0 = st.ReadCounter(roachSeat, st.Schema.Counter("combo"));
                if (c0 > roachMaxCombo) roachMaxCombo = c0;
                if (dmg > 0 || tag != "base" || mainAct.Kind == PlayerActionKind.EndTurn)
                    log.Add(actDesc + (dmg > 0 ? $" -> DMG={dmg} (turnTotal={curTurnFaceDmg})" : ""));
            }

            for (int ei = evStart; ei < st.EventLog.Count; ei++)
            {
                var ev = st.EventLog[ei];
                if (ev?.Subject is not { } subject) continue;
                if (ev.Kind == CoreEvent.OnPlay && ev.PlayerId == actor)
                {
                    bool chosen = mainAct?.Kind == PlayerActionKind.PlayCard && mainAct.Subject?.EntityId == subject.EntityId;
                    audit.Played(actor, subject.EntityId, turn, chosen ? dmg : 0, chosen ? heal : 0);
                }
                else if (ev.Kind is CoreEvent.OnReturnToHand or CoreEvent.OnAddToHand or CoreEvent.OnDiscard or CoreEvent.OnTransform or CoreEvent.OnBanish)
                {
                    audit.Close(0, subject.EntityId);
                    audit.Close(1, subject.EntityId);
                }
            }
            if (mainAct?.Kind == PlayerActionKind.EndTurn)
            {
                var hand = st.Players[actor].Hand;
                audit.EndedTurn(actor, turn, (id, cid) => hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid && st.EffectiveCost(h) == 0));
            }
            audit.Reconcile((seat, id, cid) => st.Players[seat].Hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid));
            steps++;
        }

        if (outcome == -9 && world.Runner.Phase == MatchPhase.Finished)
        {
            var sc = world.Score(roachSeat);
            outcome = sc == 1 ? 1 : sc == 0 ? -1 : 0;
        }
        Span<int> op = stackalloc int[16];
        audit.WriteTo(op);
        int turns = Math.Max(world.State.PlayerTurnNumber(0), world.State.PlayerTurnNumber(1));
        var rHand = world.State.Players[roachSeat].Hand;
        int finalOppHp = world.State.Players[1 - roachSeat].Leader?.Life ?? 0;
        int finalZ = rHand.Count(h => world.State.EffectiveCost(h) == 0);
        int finalRoach = rHand.Count(h => h.Def != null && kb.Catalog.Scale.Faces.TryGetValue(h.Def.CardId, out var ff) && ff.Strike >= 0);
        int finalBounce = rHand.Count(h => h.Def != null && kb.Catalog.Scale.Faces.TryGetValue(h.Def.CardId, out var ff) && ff.Recycle);
        return new GameSummary(
            seed, outcome, turns, roachMaxFaceDmg, roachMaxCombo,
            op[0], op[1], op[2], op[3],
            symRoach?.ProofHits ?? 0, symRoach?.LethalCommitHits ?? 0,
            symRoach?.UnlockHits ?? 0, symRoach?.ShieldHits ?? 0,
            finalOppHp, rHand.Count, finalZ, finalRoach, finalBounce, wardLateTurns, peakPot, log);
    }

    private static void PrintModeSummary(Mode mode, GameSummary[] rs, double sec)
    {
        int n = rs.Length;
        int wins = rs.Count(x => x.Outcome == 1);
        int draws = rs.Count(x => x.Outcome == 0);
        int inv = rs.Count(x => x.Outcome == -9);
        int w1 = rs.Where((_, i) => i % 2 == 0).Count(x => x.Outcome == 1);
        int n1 = rs.Where((_, i) => i % 2 == 0).Count();
        int w2 = rs.Where((_, i) => i % 2 == 1).Count(x => x.Outcome == 1);
        int n2 = rs.Where((_, i) => i % 2 == 1).Count();
        int zLeg = rs.Sum(x => x.ZeroLegal);
        int zHeld = rs.Sum(x => x.ZeroHeld);
        int zGe2 = rs.Sum(x => x.ZeroGe2);
        int zSame = rs.Sum(x => x.ZeroSame);
        int b15 = rs.Count(x => x.RoachMaxFaceDmg >= 15);
        int b20 = rs.Count(x => x.RoachMaxFaceDmg >= 20);
        double avgDmg = rs.Average(x => x.RoachMaxFaceDmg);
        int maxDmg = rs.Max(x => x.RoachMaxFaceDmg);
        double avgCmb = rs.Average(x => x.RoachMaxCombo);
        int maxCmb = rs.Max(x => x.RoachMaxCombo);
        double avgT = rs.Average(x => x.Turns);
        Console.WriteLine($"\n=== MODE {mode} ({n} games in {sec:F1}s = {n / Math.Max(0.1, sec):F2} g/s) ===");
        Console.WriteLine($"  Roach WR: {wins}/{n} ({100.0 * wins / n:F1}%) [1st: {w1}/{n1} ({100.0 * w1 / Math.Max(1, n1):F1}%), 2nd: {w2}/{n2} ({100.0 * w2 / Math.Max(1, n2):F1}%)] draws={draws} inv={inv} avgT={avgT:F1}");
        Console.WriteLine($"  Zero-Cost: legal={zLeg}, held={zHeld} ({(zLeg > 0 ? 100.0 * zHeld / zLeg : 0):F1}%), ge2={zGe2}, sameTurn={zSame}");
        Console.WriteLine($"  Burst: avgMaxFace={avgDmg:F1}, maxFace={maxDmg}, >=15dmg={b15}/{n}, >=20dmg={b20}/{n} | avgMaxCombo={avgCmb:F1}, maxCombo={maxCmb}");
        Console.WriteLine($"  Symbolic: proof={rs.Sum(x => x.ProofHits)}, lethal={rs.Sum(x => x.LethalHits)}, unlock={rs.Sum(x => x.UnlockHits)}, shield={rs.Sum(x => x.ShieldHits)}");

        if (mode == Mode.SymFastVsGreedy)
        {
            var losses = rs.Where(x => x.Outcome == -1).ToArray();
            if (losses.Length > 0)
            {
                Console.WriteLine($"  [LOSS AUTOPSY ({losses.Length} losses)]: avgT={losses.Average(x => x.Turns):F1}, avgOppHP={losses.Average(x => x.FinalOppHp):F1}, avgHand={losses.Average(x => x.FinalHandCount):F1}, " +
                    $"hadRoachAtDeath={losses.Count(x => x.FinalRoachInHand > 0)}/{losses.Length}, hadZeroAtDeath={losses.Count(x => x.FinalZeroInHand > 0)}/{losses.Length}, " +
                    $"hadBounceAtDeath={losses.Count(x => x.FinalBounceInHand > 0)}/{losses.Length}, avgLateWardTurns={losses.Average(x => x.MaxBoardWardTurnsLate):F1}, " +
                    $"peakPot>=15={losses.Count(x => x.PeakComboPotential >= 15)}/{losses.Length}, peakPot>=20={losses.Count(x => x.PeakComboPotential >= 20)}/{losses.Length}, avgPeakPot={losses.Average(x => x.PeakComboPotential):F1}");
                foreach (var l in losses.OrderByDescending(x => x.PeakComboPotential).Take(5))
                    Console.WriteLine($"    loss seed={l.Seed}: T={l.Turns} oppHP={l.FinalOppHp} hand={l.FinalHandCount}(z={l.FinalZeroInHand},r={l.FinalRoachInHand},b={l.FinalBounceInHand}) lateWards={l.MaxBoardWardTurnsLate} peakPot={l.PeakComboPotential} maxFace={l.RoachMaxFaceDmg}");
            }
        }
        var best = rs.Where(x => x.Outcome == 1).OrderByDescending(x => x.RoachMaxFaceDmg).ThenByDescending(x => x.ZeroHeld).FirstOrDefault();
        if (best != null && mode is Mode.SymFastVsGreedy or Mode.SymBeamVsBeam)
        {
            Console.WriteLine($"  [Best Roach Win Trace: seed={best.Seed}, maxFace={best.RoachMaxFaceDmg}, maxCombo={best.RoachMaxCombo}, zeroHeld={best.ZeroHeld}/{best.ZeroLegal}, ge2={best.ZeroGe2}]");
            foreach (var line in best.HighlightLog.TakeLast(24))
                Console.WriteLine("    " + line);
        }
    }

    private static void RunRosterCheck(
        CardPoolRuntime[] workerPools,
        CardPool[] workerViews,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,
        V9RuleGraphIndex index,
        V10SymbolicTeacher.AstKnowledge kb,
        Dictionary<int, CardSemanticProfile> cardProfiles,
        int totalGames)
    {
        int n = Math.Max(14, totalGames);
        var sw = Stopwatch.StartNew();
        var outcomes = new (int d0, int d1, int outc, int turns, int proofs, int maxFace, int zHeld, int zLeg, int fuses, int transforms, int replaced, int routeHits, int asmHits, List<string> sampleLog)[n];
        int nextIdx = -1;
        var tasks = Enumerable.Range(0, workerPools.Length).Select(wi => Task.Run(() =>
        {
            var wp = workerPools[wi];
            var wv = workerViews[wi];
            while (true)
            {
                int idx = System.Threading.Interlocked.Increment(ref nextIdx);
                if (idx >= n) break;
                int d0 = idx % 14;
                int d1 = (d0 + 1 + (idx / 14) * 3) % 14;
                int first = (idx / 14) % 2;
                int cell = (d0 * 14 + d1) * 2 + first;
                int seed = 200001 + idx * 131;
                var world = new V9MatchWorld(wp, roster, graph, index, cell, seed, extended: true, cachedPoolView: wv);
                var sym = new V10SymbolicTeacher(kb, 0, seed, beam: null, solverBudget: 360);
                var audit = new V10Live.ZeroOpportunityAudit();
                bool wantLog = idx < 14 && d0 is 1 or 2 or 3 or 4 or 11 or 12 or 13;
                var slog = wantLog ? new List<string>() : null;
                int steps = 0, outc = -9, curTurn = -1, curDmg = 0, maxDmg = 0;
                int fuses = 0, transforms = 0, routeHits = 0, asmHits = 0;
                while (steps < 450)
                {
                    if (world.Runner.Phase == MatchPhase.Finished)
                    {
                        var sc = world.Score(0);
                        outc = sc == 1 ? 1 : sc == 0 ? -1 : 0;
                        break;
                    }
                    if (!world.PrepareDecision() || world.ActionCount <= 0) break;
                    int actor = world.CurrentActor;
                    var st = world.State;
                    int turn = world.CurrentIsMulligan ? 0 : st.PlayerTurnNumber(actor);
                    string tag = "base";
                    int pick = actor == 0
                        ? sym.ChooseAction(world, out tag)
                        : (world.CurrentPrompt != null
                            ? V9Guide.SelectPublicPendingChoiceIndex(world.CurrentPrompt, world.CurrentPromptMenu, st, actor, world.Runner)
                            : V9Guide.PickGreedyPublicAction(world.Runner, world.CurrentLegal));
                    if (actor == 0)
                    {
                        if (tag.StartsWith("route:")) routeHits++;
                        else if (tag.StartsWith("asm:")) asmHits++;
                    }
                    int oppLifeBefore = st.Players[1 - actor].Leader?.Life ?? 0;
                    int evStart = st.EventLog.Count;
                    var mainAct = world.CurrentPrompt == null && !world.CurrentIsMulligan ? world.CurrentLegal[pick] : null;
                    if (mainAct != null && actor == 0)
                    {
                        foreach (var opt in world.CurrentLegal)
                            if (opt.Kind == PlayerActionKind.PlayCard && opt.Subject is { } card &&
                                card.PlayerId == 0 && st.EffectiveCost(card) == 0 && st.Players[0].Hand.Contains(card))
                                audit.Observe(0, card.EntityId, turn, card.Def?.CardId ?? -1);
                        if (slog != null && (mainAct.Kind is PlayerActionKind.PlayCard or PlayerActionKind.FuseCards or PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve or PlayerActionKind.EngageAmulet || tag != "base"))
                        {
                            int pp = st.ReadCounter(0, st.Schema.Counter("pp")) + st.Players[0].BonusPp;
                            int cost = mainAct.Subject != null ? st.EffectiveCost(mainAct.Subject) : 0;
                            string sname = mainAct.Subject?.Def?.Name ?? mainAct.Kind.ToString();
                            slog.Add($"T{turn}(pp={pp},opp={oppLifeBefore}) [{tag}] {mainAct.Kind}:{sname}(c{cost})");
                        }
                    }
                    var fuseHost = mainAct?.Kind == PlayerActionKind.FuseCards ? mainAct.Subject : null;
                    int fuseCidBefore = fuseHost?.Def?.CardId ?? -1;
                    if (!world.Apply(pick)) { outc = -9; break; }
                    if (actor == 0 && mainAct != null)
                    {
                        if (turn != curTurn) { curTurn = turn; curDmg = 0; }
                        curDmg += Math.Max(0, oppLifeBefore - (st.Players[1].Leader?.Life ?? 0));
                        if (curDmg > maxDmg) maxDmg = curDmg;
                        if (mainAct.Kind == PlayerActionKind.FuseCards)
                        {
                            fuses++;
                            if (fuseHost != null && (fuseHost.Def?.CardId ?? -1) != fuseCidBefore) transforms++;
                        }
                    }
                    for (int ei = evStart; ei < st.EventLog.Count; ei++)
                    {
                        var ev = st.EventLog[ei];
                        if (ev?.Subject is not { } sub) continue;
                        if (ev.Kind == CoreEvent.OnPlay && ev.PlayerId == 0)
                            audit.Played(0, sub.EntityId, turn, 0, 0);
                        else if (ev.Kind is CoreEvent.OnReturnToHand or CoreEvent.OnAddToHand or CoreEvent.OnDiscard or CoreEvent.OnTransform or CoreEvent.OnBanish)
                            audit.Close(0, sub.EntityId);
                    }
                    if (mainAct?.Kind == PlayerActionKind.EndTurn && actor == 0)
                        audit.EndedTurn(0, turn, (id, cid) => st.Players[0].Hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid && st.EffectiveCost(h) == 0));
                    audit.Reconcile((seat, id, cid) => st.Players[seat].Hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid));
                    steps++;
                }
                if (outc == -9 && world.Runner.Phase == MatchPhase.Finished)
                {
                    var sc = world.Score(0);
                    outc = sc == 1 ? 1 : sc == 0 ? -1 : 0;
                }
                Span<int> op = stackalloc int[16];
                audit.WriteTo(op);
                int rep = world.State.Players[0].ReplacedDeckEpoch > 0 ? 1 : 0;
                outcomes[idx] = (d0, d1, outc, Math.Max(world.State.PlayerTurnNumber(0), world.State.PlayerTurnNumber(1)), sym.ProofHits, maxDmg, op[1], op[0], fuses, transforms, rep, routeHits, asmHits, slog);
            }
        })).ToArray();
        Task.WaitAll(tasks);
        sw.Stop();
        int wins = outcomes.Count(x => x.outc == 1);
        int inv = outcomes.Count(x => x.outc == -9);
        Console.WriteLine($"\n=== 14-DECK ROSTER AUDIT (SymTeacher vs Greedy: {n} games in {sw.Elapsed.TotalSeconds:F1}s = {n / Math.Max(0.1, sw.Elapsed.TotalSeconds):F2} g/s) ===");
        Console.WriteLine($"  Overall WR: {wins}/{n} ({100.0 * wins / n:F1}%), invalid={inv}, totalProofs={outcomes.Sum(x => x.proofs)}");
        for (int d = 0; d < 14; d++)
        {
            var g = outcomes.Where(x => x.d0 == d).ToArray();
            int dw = g.Count(x => x.outc == 1);
            int dinv = g.Count(x => x.outc == -9);
            Console.WriteLine($"  Deck {d:00}: WR={dw,2}/{g.Length} ({100.0 * dw / g.Length,4:F0}%) avgT={g.Average(x => x.turns):F1} inv={dinv} proofs={g.Sum(x => x.proofs),2} route={g.Sum(x => x.routeHits),3} asm={g.Sum(x => x.asmHits),3} fuse={g.Sum(x => x.fuses),2}(tr={g.Sum(x => x.transforms),2}) repl={g.Sum(x => x.replaced)} maxF={g.Max(x => x.maxFace),2}(avg={g.Average(x => x.maxFace):F1}) zHeld={g.Sum(x => x.zHeld)}/{g.Sum(x => x.zLeg)}");
        }
        foreach (int d in new[] { 3, 4, 12, 13 })
        {
            var sample = outcomes.FirstOrDefault(x => x.d0 == d && x.sampleLog != null);
            if (sample.sampleLog != null)
            {
                Console.WriteLine($"\n  [Sample Trace Deck {d:00} vs Deck {sample.d1:00} | out={sample.outc} T={sample.turns} maxF={sample.maxFace} fuse={sample.fuses} repl={sample.replaced}]");
                foreach (var ln in sample.sampleLog.TakeLast(18))
                    Console.WriteLine("    " + ln);
            }
        }
    }

    private static void RunBaselineSwordCheck(
        CardPoolRuntime[] workerPools,
        CardPool[] workerViews,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster14,
        string baselineDeckPath,
        int totalGames)
    {
        using var baseDoc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(baselineDeckPath));
        var baseRoot = baseDoc.RootElement;
        var baseDeck = new ConstructedDeck
        {
            DeckId = "baseline_sword_3222d277",
            Name = "baseline_sword_3222d277",
            PoolId = workerPools[0].PoolId,
            LeaderClan = baseRoot.GetProperty("leader_clan").GetString(),
            Cards = baseRoot.GetProperty("cards").EnumerateArray()
                .Select(x => (cardId: x.GetProperty("card_id").GetInt32(), count: x.GetProperty("count").GetInt32()))
                .OrderBy(x => x.cardId).ToList(),
        };
        var baseProfile = DeckRuleResolver.ResolveAndValidate(baseDeck, workerViews[0]);
        var roster15 = new List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)>(roster14)
        {
            ("baseline_sword_3222d277", baseDeck, baseProfile)
        };
        const int baseIdx = 14;
        var graph = V9RuleGraphCompiler.Compile(
            workerPools[0],
            roster15.SelectMany(x => x.Deck.Cards.Select(c => c.cardId)).Distinct().ToArray(),
            permuteSeed: 0);
        var index = V9RuleGraphExporter.BuildIndexOnly(graph);
        var catalog = new V9AxisCatalog(graph);
        var kb = new V10SymbolicTeacher.AstKnowledge(graph, catalog);
        var sharedProfiles = workerPools[0].AllCards.Values.ToDictionary(c => c.CardId, c => AstCardRoleScanner.AnalyzeCard(c, workerPools[0]));

        int n = Math.Max(14, totalGames);
        foreach (bool oppUsesSym in new[] { false, true })
        {
            var sw = Stopwatch.StartNew();
            var outcomes = new (int d0, int outc, int turns, int proofs, int maxFace, int zHeld, int zLeg)[n];
            int nextIdx = -1;
            var tasks = Enumerable.Range(0, workerPools.Length).Select(wi => Task.Run(() =>
            {
                var wp = workerPools[wi];
                var wv = workerViews[wi];
                while (true)
                {
                    int idx = System.Threading.Interlocked.Increment(ref nextIdx);
                    if (idx >= n) break;
                    int d0 = idx % 14;
                    int first = (idx / 14) % 2;
                    int cell = (d0 * 15 + baseIdx) * 2 + first;
                    int seed = 300001 + idx * 137;
                    var world = new V9MatchWorld(wp, roster15, graph, index, cell, seed, extended: true, cachedPoolView: wv);
                    var beam0 = new BootstrapBeamTeacher(wp, roster15[d0].Deck, sharedProfiles, beamWidth: 8, maxDepth: 8, bridgeTopK: 1, determinizations: 1);
                    var sym0 = new V10SymbolicTeacher(kb, 0, seed, beam: beam0, solverBudget: 360);
                    var sym1 = oppUsesSym ? new V10SymbolicTeacher(kb, 1, seed + 53, beam: null, solverBudget: 360) : null;
                    var audit = new V10Live.ZeroOpportunityAudit();
                    int steps = 0, outc = -9, curTurn = -1, curDmg = 0, maxDmg = 0;
                    while (steps < 450)
                    {
                        if (world.Runner.Phase == MatchPhase.Finished)
                        {
                            var sc = world.Score(0);
                            outc = sc == 1 ? 1 : sc == 0 ? -1 : 0;
                            break;
                        }
                        if (!world.PrepareDecision() || world.ActionCount <= 0) break;
                        int actor = world.CurrentActor;
                        var st = world.State;
                        int turn = world.CurrentIsMulligan ? 0 : st.PlayerTurnNumber(actor);
                        int pick = actor == 0
                            ? sym0.ChooseAction(world, out _)
                            : (sym1 != null
                                ? sym1.ChooseAction(world, out _)
                                : (world.CurrentPrompt != null
                                    ? V9Guide.SelectPublicPendingChoiceIndex(world.CurrentPrompt, world.CurrentPromptMenu, st, actor, world.Runner)
                                    : V9Guide.PickGreedyPublicAction(world.Runner, world.CurrentLegal)));
                        int oppLifeBefore = st.Players[1 - actor].Leader?.Life ?? 0;
                        int evStart = st.EventLog.Count;
                        var mainAct = world.CurrentPrompt == null && !world.CurrentIsMulligan ? world.CurrentLegal[pick] : null;
                        if (mainAct != null && actor == 0)
                            foreach (var opt in world.CurrentLegal)
                                if (opt.Kind == PlayerActionKind.PlayCard && opt.Subject is { } card &&
                                    card.PlayerId == 0 && st.EffectiveCost(card) == 0 && st.Players[0].Hand.Contains(card))
                                    audit.Observe(0, card.EntityId, turn, card.Def?.CardId ?? -1);
                        if (!world.Apply(pick)) { outc = -9; break; }
                        if (actor == 0 && mainAct != null)
                        {
                            if (turn != curTurn) { curTurn = turn; curDmg = 0; }
                            curDmg += Math.Max(0, oppLifeBefore - (st.Players[1].Leader?.Life ?? 0));
                            if (curDmg > maxDmg) maxDmg = curDmg;
                        }
                        for (int ei = evStart; ei < st.EventLog.Count; ei++)
                        {
                            var ev = st.EventLog[ei];
                            if (ev?.Subject is not { } sub) continue;
                            if (ev.Kind == CoreEvent.OnPlay && ev.PlayerId == 0) audit.Played(0, sub.EntityId, turn, 0, 0);
                            else if (ev.Kind is CoreEvent.OnReturnToHand or CoreEvent.OnAddToHand or CoreEvent.OnDiscard or CoreEvent.OnTransform or CoreEvent.OnBanish)
                                audit.Close(0, sub.EntityId);
                        }
                        if (mainAct?.Kind == PlayerActionKind.EndTurn && actor == 0)
                            audit.EndedTurn(0, turn, (id, cid) => st.Players[0].Hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid && st.EffectiveCost(h) == 0));
                        audit.Reconcile((seat, id, cid) => st.Players[seat].Hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid));
                        steps++;
                    }
                    if (outc == -9 && world.Runner.Phase == MatchPhase.Finished)
                    {
                        var sc = world.Score(0);
                        outc = sc == 1 ? 1 : sc == 0 ? -1 : 0;
                    }
                    Span<int> op = stackalloc int[16];
                    audit.WriteTo(op);
                    outcomes[idx] = (d0, outc, Math.Max(world.State.PlayerTurnNumber(0), world.State.PlayerTurnNumber(1)), sym0.ProofHits, maxDmg, op[1], op[0]);
                }
            })).ToArray();
            Task.WaitAll(tasks);
            sw.Stop();
            int wins = outcomes.Count(x => x.outc == 1);
            int inv = outcomes.Count(x => x.outc == -9);
            string oppLabel = oppUsesSym ? "基准皇(SymTeacher驱动)" : "基准皇(Greedy驱动)";
            Console.WriteLine($"\n=== ALL 14 DECKS (SymTeacher) vs {oppLabel}: {n} games in {sw.Elapsed.TotalSeconds:F1}s ===");
            Console.WriteLine($"  Overall WR: {wins}/{n} ({100.0 * wins / n:F1}%), invalid={inv}, totalProofs={outcomes.Sum(x => x.proofs)}");
            for (int d = 0; d < 14; d++)
            {
                var g = outcomes.Where(x => x.d0 == d).ToArray();
                int dw = g.Count(x => x.outc == 1);
                Console.WriteLine($"  Deck {d:00} vs 基准皇: WR={dw,2}/{g.Length} ({100.0 * dw / g.Length,4:F0}%) avgT={g.Average(x => x.turns):F1} proofs={g.Sum(x => x.proofs),2} maxF={g.Max(x => x.maxFace),2} zHeld={g.Sum(x => x.zHeld)}/{g.Sum(x => x.zLeg)}");
            }
        }
    }
}
