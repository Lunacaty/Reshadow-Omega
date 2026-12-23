using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

/// <summary>
/// Exports bit-exact V10 native observation + V10ActionAdapter incremental-AR option packets
/// paired with V10SymbolicTeacher decisions and exact terminal WDL outcomes (RV10BC01).
/// Strictly public/actor-observable state, zero card_id hardcoding.
/// </summary>
internal static class V10BcExporter
{
    private const int RoachDeck = 8;
    private const int HavenDeck = 11;

    public static int Run(string[] args)
    {
        if (args.Length < 4)
            throw new ArgumentException("Expected: --v10-export-bc OUT_FILE GAMES MODE(crucible|all14) [SEED] [WORKERS]");
        string outPath = args[1];
        int targetGames = Math.Clamp(int.Parse(args[2]), 10, 200_000);
        string mode = args[3].Trim().ToLowerInvariant();
        int baseSeed = args.Length >= 5 ? int.Parse(args[4]) : 20261220;
        int workers = args.Length >= 6
            ? Math.Clamp(int.Parse(args[5]), 1, 64)
            : Math.Clamp(Environment.ProcessorCount, 1, 16);

        var root = Stage1SelfTest.FindGameRoot();
        var pool = V9WaveServer.LoadStandardPool(root);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster = V9WaveServer.Load14DeckRoster(pool, root, Path.Combine(root, "build", "decks", "ladder-sv2-01"));
        var publicClans = roster.Select(x => x.Deck.LeaderClan).ToArray();
        var graph = V9RuleGraphCompiler.Compile(
            pool,
            roster.SelectMany(x => x.Deck.Cards.Select(c => c.cardId)).Distinct().ToArray(),
            permuteSeed: 0);
        var index = V9RuleGraphExporter.BuildIndexOnly(graph);
        var catalog = new V9AxisCatalog(graph);
        var kb = new V10SymbolicTeacher.AstKnowledge(graph, catalog);
        var sharedProfiles = pool.AllCards.Values.ToDictionary(c => c.CardId, c => AstCardRoleScanner.AnalyzeCard(c, pool));

        var workerPools = new CardPoolRuntime[workers];
        var workerViews = new CardPool[workers];
        for (int i = 0; i < workers; i++)
        {
            var wp = i == 0 ? pool : V9WaveServer.LoadStandardPool(root);
            if (i > 0) V9ObservationEncoder.PrewarmSchema(wp.Schema);
            workerPools[i] = wp;
            workerViews[i] = wp.ToCardPoolView();
        }

        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outPath))!);
        var fileLock = new object();
        int validGames = 0, invalidGames = 0, totalSteps = 0;
        int rvhGames = 0, rvhWins = 0, rvhBurst15 = 0, rvhBurst20 = 0, zHeldTotal = 0, zLegTotal = 0;
        int nextIdx = -1;
        var sw = Stopwatch.StartNew();

        using (var fs = new FileStream(outPath, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20))
        using (var gz = outPath.EndsWith(".gz", StringComparison.OrdinalIgnoreCase)
            ? (Stream)new GZipStream(fs, CompressionLevel.Fastest, leaveOpen: false)
            : fs)
        using (var bw = new BinaryWriter(gz))
        {
            bw.Write("RV10BC01"u8);
            bw.Flush();

            var tasks = Enumerable.Range(0, workers).Select(wi => Task.Run(() =>
            {
                var wp = workerPools[wi];
                var wv = workerViews[wi];
                var epBuf = new MemoryStream(1 << 20);
                var epWriter = new BinaryWriter(epBuf);
                var clock = new V10OwnHandClock();
                var ageScratch = new int[16];
                var prior = new float[15];

                while (true)
                {
                    int idx = Interlocked.Increment(ref nextIdx);
                    if (idx >= targetGames) break;

                    int cell = PickCell(idx, mode, roster.Count);
                    int seed = unchecked(baseSeed + idx * 104729) & 0x7fffffff;
                    if (seed == 0) seed = 1;

                    if (ExportOneGame(
                        wp, wv, roster, publicClans, graph, index, kb, sharedProfiles,
                        cell, seed, clock, ageScratch, prior, epBuf, epWriter,
                        out int stepsWritten, out int winner, out int d0, out int d1, out int first,
                        out int roachMaxFace, out int zHeld, out int zLeg))
                    {
                        lock (fileLock)
                        {
                            bw.Write(stepsWritten);
                            bw.Write(winner);
                            bw.Write(d0);
                            bw.Write(d1);
                            bw.Write(first);
                            bw.Write(roachMaxFace);
                            bw.Write(zHeld);
                            bw.Write(zLeg);
                            bw.Write(epBuf.GetBuffer(), 0, (int)epBuf.Length);
                            validGames++;
                            totalSteps += stepsWritten;
                            if (d0 == RoachDeck || d1 == RoachDeck)
                            {
                                rvhGames++;
                                int roachSeat = d0 == RoachDeck ? 0 : 1;
                                if (winner == roachSeat) rvhWins++;
                                if (roachMaxFace >= 15) rvhBurst15++;
                                if (roachMaxFace >= 20) rvhBurst20++;
                                zHeldTotal += zHeld;
                                zLegTotal += zLeg;
                            }
                            if (validGames % 50 == 0)
                            {
                                double el = sw.Elapsed.TotalSeconds;
                                double rwr = rvhGames > 0 ? 100.0 * rvhWins / rvhGames : 0.0;
                                double hpct = zLegTotal > 0 ? 100.0 * zHeldTotal / zLegTotal : 0.0;
                                Console.WriteLine($"[BC-Export] games={validGames}/{targetGames} ({validGames / Math.Max(0.1, el):F2} g/s) steps={totalSteps} invalid={invalidGames} | RvH={rvhWins}/{rvhGames} ({rwr:F1}%) >=15={rvhBurst15} >=20={rvhBurst20} zHeld={zHeldTotal}/{zLegTotal} ({hpct:F1}%)");
                            }
                        }
                    }
                    else
                    {
                        Interlocked.Increment(ref invalidGames);
                    }
                }
            })).ToArray();
            Task.WaitAll(tasks);
            bw.Write(-1); // EOF sentinel
            bw.Flush();
        }
        sw.Stop();
        double elapsed = sw.Elapsed.TotalSeconds;
        long bytes = new FileInfo(outPath).Length;
        Console.WriteLine($"[BC-Export] DONE: valid={validGames}/{targetGames} invalid={invalidGames} steps={totalSteps} size={bytes / (1024.0 * 1024.0):F1}MB time={elapsed:F1}s ({validGames / Math.Max(0.1, elapsed):F2} g/s)");
        if (rvhGames > 0)
            Console.WriteLine($"[BC-Export] RvH summary: WR={rvhWins}/{rvhGames} ({100.0 * rvhWins / rvhGames:F1}%), >=15dmg={rvhBurst15}, >=20dmg={rvhBurst20}, zHeld={zHeldTotal}/{zLegTotal} ({(zLegTotal > 0 ? 100.0 * zHeldTotal / zLegTotal : 0):F1}%)");
        return 0;
    }

    private static int PickCell(int idx, string mode, int deckCount)
    {
        if (mode.StartsWith("pair:", StringComparison.Ordinal))
        {
            var parts = mode.Substring(5).Split(',');
            int da = int.Parse(parts[0]), db = int.Parse(parts[1]);
            int first = idx % 2;
            int bucket = (idx / 2) % 4;
            int d0, d1;
            if (bucket == 0) { d0 = da; d1 = db; }
            else if (bucket == 1) { d0 = db; d1 = da; }
            else if (bucket == 2) { d0 = da; d1 = da; }
            else { d0 = db; d1 = db; }
            return (d0 * deckCount + d1) * 2 + first;
        }
        if (mode == "crucible")
        {
            int first = idx % 2;
            int bucket = (idx / 2) % 4;
            int d0, d1;
            if (bucket == 0) { d0 = RoachDeck; d1 = HavenDeck; }
            else if (bucket == 1) { d0 = HavenDeck; d1 = RoachDeck; }
            else if (bucket == 2) { d0 = RoachDeck; d1 = RoachDeck; }
            else { d0 = HavenDeck; d1 = HavenDeck; }
            return (d0 * deckCount + d1) * 2 + first;
        }
        // Balanced all-14 rotation
        int cellCount = 2 * deckCount * deckCount;
        return (idx * 131 + (idx / cellCount) * 17) % cellCount;
    }

    private static bool ExportOneGame(
        CardPoolRuntime pool,
        CardPool poolView,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        string[] publicClans,
        V9RuleGraph graph,
        V9RuleGraphIndex index,
        V10SymbolicTeacher.AstKnowledge kb,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        int cell,
        int seed,
        V10OwnHandClock clock,
        int[] ageScratch,
        float[] prior,
        MemoryStream epBuf,
        BinaryWriter epWriter,
        out int stepsWritten,
        out int winner,
        out int d0,
        out int d1,
        out int first,
        out int roachMaxFace,
        out int zHeld,
        out int zLeg)
    {
        epBuf.SetLength(0);
        stepsWritten = 0;
        winner = -1;
        roachMaxFace = 0;
        zHeld = 0;
        zLeg = 0;

        var world = new V9MatchWorld(pool, roster, graph, index, cell, seed, extended: true, cachedPoolView: poolView);
        d0 = world.Deck0Index;
        d1 = world.Deck1Index;
        first = world.FirstPlayer;
        int roachSeat = d0 == RoachDeck ? 0 : (d1 == RoachDeck ? 1 : -1);

        var beam0 = new BootstrapBeamTeacher(pool, roster[d0].Deck, sharedProfiles, beamWidth: 4, maxDepth: 4, bridgeTopK: 1, determinizations: 1);
        var beam1 = new BootstrapBeamTeacher(pool, roster[d1].Deck, sharedProfiles, beamWidth: 4, maxDepth: 4, bridgeTopK: 1, determinizations: 1);
        var teachers = new[]
        {
            new V10SymbolicTeacher(kb, 0, seed + 13, beam: beam0, solverBudget: 360),
            new V10SymbolicTeacher(kb, 1, seed + 29, beam: beam1, solverBudget: 360),
        };
        var audit = new V10Live.ZeroOpportunityAudit();
        clock.Reset(world.State);

        int turnSeat = -1, turnNum = -1, turnActions = 0;
        int curRoachTurn = -1, curRoachDmg = 0;
        int substeps = 0;

        while (substeps < 550)
        {
            if (world.Stopped || world.Runner.Phase == MatchPhase.Finished)
                break;

            if (!world.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: true))
                return false;

            int actor = world.CurrentActor;
            var st = world.State;
            int activeSeat = st.ActivePlayer;
            int activeTurn = st.PlayerTurnNumber(activeSeat);
            if (activeSeat != turnSeat || activeTurn != turnNum)
            {
                turnActions = 0;
                turnSeat = activeSeat;
                turnNum = activeTurn;
            }
            if (turnActions >= V10Live.MaxTurnActions)
                return false;

            var menu = new V10ActionAdapter(world, enableCancel: true);
            int handCount = st.Players[actor].Hand.Count;
            var ageSpan = handCount <= ageScratch.Length ? ageScratch.AsSpan(0, handCount) : new int[handCount].AsSpan();
            clock.CaptureAges(st, actor, ageSpan);
            var packet = V10FullObservation.Capture(world.CurrentObs, ageSpan);
            var oppClan = st.Players[1 - actor].Leader?.Def?.Clan;
            V10Live.WritePublicPriorPublic(oppClan is { IsValid: true } c ? c.Name : null, world.CurrentObs.GlobalVec[30] > 0, publicClans, prior);

            // Compute teacher's full native choice (for PendingChoice under incrementalAr, build FullMenu temporarily only for teacher target IDs)
            int teacherMainLeaf = -1;
            int[] targetChoiceIds = null;
            if (world.CurrentIsMulligan)
            {
                int mPick = teachers[actor].ChooseAction(world, out _);
                targetChoiceIds = world.CurrentPromptMenu.Choices[Math.Clamp(mPick, 0, world.CurrentPromptMenu.Choices.Count - 1)];
            }
            else if (world.CurrentPrompt != null)
            {
                var fullMenu = world.CurrentPromptMenu ?? V9MatchWorld.FullMenu(world.CurrentPrompt, world.Runner);
                int cPick = teachers[actor].ChoosePendingChoiceWithMenu(world, fullMenu, st.PlayerTurnNumber(actor));
                targetChoiceIds = fullMenu.Choices[Math.Clamp(cPick, 0, fullMenu.Choices.Count - 1)];
                teacherMainLeaf = cPick;
            }
            else
            {
                teacherMainLeaf = teachers[actor].ChooseAction(world, out _);
            }

            // Drive V10ActionAdapter incremental AR sub-steps matching teacher's exact decision!
            int? leaf = null;
            int arGuard = 0;
            while (!leaf.HasValue && ++arGuard <= 16)
            {
                int optIdx = menu.FindOptionForTeacher(teacherMainLeaf, targetChoiceIds, world);
                if (optIdx < 0 || optIdx >= menu.Options.Count)
                    return false;

                // Record every real decision (options > 1) in bit-exact V10 format!
                if (menu.Options.Count > 1)
                {
                    WriteBcStep(epWriter, world, actor, actor == 0 ? d0 : d1, optIdx, turnActions, prior, packet, menu);
                    stepsWritten++;
                }

                turnActions++;
                substeps++;
                leaf = menu.Pick(optIdx);
                if (menu.CommittedCancel) return false;
            }
            if (!leaf.HasValue) return false;

            // Audit 0-cost & face burst for telemetry
            int oppSeat = 1 - actor;
            int oppLifeBefore = st.Players[oppSeat].Leader?.Life ?? 0;
            int evStart = st.EventLog.Count;
            int actorTurn = world.CurrentIsMulligan ? 0 : st.PlayerTurnNumber(actor);
            var mainAct = world.CurrentPrompt == null && !world.CurrentIsMulligan
                ? menu.CommittedFuse ?? world.CurrentLegal[leaf.Value] : null;
            if (mainAct != null && actor == roachSeat)
            {
                foreach (var o in world.CurrentLegal)
                    if (o.Kind == PlayerActionKind.PlayCard && o.Subject is { } card &&
                        card.PlayerId == actor && st.EffectiveCost(card) == 0 && st.Players[actor].Hand.Contains(card))
                        audit.Observe(actor, card.EntityId, actorTurn, card.Def?.CardId ?? -1);
            }

            if (!world.Apply(leaf.Value, replay: false, menu.CommittedFuse, menu.CommittedChoice))
                return false;
            if (world.Runner.Vm.Status == VmStatus.Faulted || world.Runner.Vm.StateCorrupted || st.UnresolvedSpawnCount != 0)
                return false;

            clock.Observe(st);

            if (actor == roachSeat && mainAct != null)
            {
                if (actorTurn != curRoachTurn) { curRoachTurn = actorTurn; curRoachDmg = 0; }
                curRoachDmg += Math.Max(0, oppLifeBefore - (st.Players[oppSeat].Leader?.Life ?? 0));
                if (curRoachDmg > roachMaxFace) roachMaxFace = curRoachDmg;
            }
            if (roachSeat >= 0)
            {
                for (int ei = evStart; ei < st.EventLog.Count; ei++)
                {
                    var ev = st.EventLog[ei];
                    if (ev?.Subject is not { } sub) continue;
                    if (ev.Kind == CoreEvent.OnPlay && ev.PlayerId == roachSeat)
                        audit.Played(roachSeat, sub.EntityId, actorTurn, 0, 0);
                    else if (ev.Kind is CoreEvent.OnReturnToHand or CoreEvent.OnAddToHand or CoreEvent.OnDiscard or CoreEvent.OnTransform or CoreEvent.OnBanish)
                        audit.Close(roachSeat, sub.EntityId);
                }
                if (mainAct?.Kind == PlayerActionKind.EndTurn && actor == roachSeat)
                    audit.EndedTurn(roachSeat, actorTurn, (id, cid) => st.Players[roachSeat].Hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid && st.EffectiveCost(h) == 0));
                audit.Reconcile((seat, id, cid) => st.Players[seat].Hand.Any(h => h.EntityId == id && (h.Def?.CardId ?? -1) == cid));
            }
        }

        if (!world.Stopped && world.Runner.Phase != MatchPhase.Finished)
            return false;
        var sc0 = world.Score(0);
        if (!sc0.HasValue) return false;
        winner = sc0 == 1 ? 0 : sc0 == 0 ? 1 : -1;
        if (roachSeat >= 0)
        {
            Span<int> op = stackalloc int[16];
            audit.WriteTo(op);
            zLeg = op[roachSeat * 8 + 0];
            zHeld = op[roachSeat * 8 + 1];
        }
        return stepsWritten > 0;
    }

    private static void WriteBcStep(
        BinaryWriter w,
        V9MatchWorld world,
        int actor,
        int deck,
        int teacherOptIdx,
        int turnActions,
        float[] prior,
        V10FullObservation packet,
        V10ActionAdapter menu)
    {
        // Header: 9 int32s (actor, deck, teacherOptIdx, nOptions, minSelect, maxSelect, turnActions, turnNum, isPrompt)
        Span<int> hdr = stackalloc int[9];
        hdr[0] = actor;
        hdr[1] = deck;
        hdr[2] = teacherOptIdx;
        hdr[3] = menu.Options.Count;
        hdr[4] = world.CurrentPrompt?.MinSelect ?? 0;
        hdr[5] = world.CurrentPrompt?.MaxSelect ?? 0;
        hdr[6] = turnActions;
        hdr[7] = world.CurrentIsMulligan ? 0 : world.State.PlayerTurnNumber(actor);
        hdr[8] = world.CurrentPrompt != null ? 1 : 0;
        w.Write(MemoryMarshal.AsBytes(hdr));
        w.Write(MemoryMarshal.AsBytes(prior.AsSpan()));
        packet.WriteTo(w);
        for (int i = 0; i < menu.Options.Count; i++)
        {
            V10Live.WriteOptionPublic(w, menu.Options[i]);
            var compatible = menu.NativeIndicesAt(i);
            w.Write(compatible.Length);
            w.Write(MemoryMarshal.AsBytes(compatible));
        }
        w.Write(menu.Prefix.Count);
        foreach (var o in menu.Prefix)
            V10Live.WriteOptionPublic(w, o);
    }
}
