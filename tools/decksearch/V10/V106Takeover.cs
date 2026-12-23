using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

/// <summary>
/// V10.6 Section 4.3 Takeover Ladder (T0 / T-1 / T-3) Bank Builder & Live Evaluator.
///
/// 1) `--v10-v106-build-takeover-bank OUT_JSON TARGET_CASES MAX_GAMES BASE_SEED [WORKERS]`
///    Runs independent machine games (Deck 08 vs Deck 04 on disjoint bank seeds, never human OTK
///    regression fixtures). Whenever Roach achieves an engine-verified same-turn lethal on turn T,
///    records exact legal move prefixes for T0 (start of turn T), T-1 (start of turn T-1), and
///    T-3 (start of turn T-3), plus a shared deterministic resample seed. Never injects artificial hands.
///
/// 2) `--v10-v106-takeover BANK_JSON TIER(t0|t1|t3) LANES`
///    Speaks standard RV10LIV4 wire protocol. Each lane receives a case index via matchup `seed`
///    (or sequential index), legally replays the prefix, resamples hidden remaining decks identically
///    across all arms for T-1/T-3, and evaluates T0 same-turn lethal realization or T-1/T-3 full outcome.
/// </summary>
internal static class V106Takeover
{
    private const int RoachDeck = 8;
    private const int RuneDeck = 4;
    private const int Ongoing = -2, Invalid = -3, Draw = -1;

    internal sealed class SavedMove
    {
        public int MenuIdx { get; set; }
        public int[] ChoiceIds { get; set; }
    }

    internal sealed class TakeoverCase
    {
        public int CaseId { get; set; }
        public int Cell { get; set; }
        public int OrigSeed { get; set; }
        public int RoachSeat { get; set; }
        public int FirstPlayer { get; set; }
        public int LethalTurn { get; set; }
        public int ResampleSeed { get; set; }
        public int PrefixLenT0 { get; set; }
        public int PrefixLenT1 { get; set; } // -1 if unavailable
        public int PrefixLenT3 { get; set; } // -1 if unavailable
        public List<SavedMove> Moves { get; set; }
    }

    internal sealed class TakeoverBank
    {
        public string Format { get; set; } = "reshadow-v10.6-takeover-bank/1";
        public int BaseSeed { get; set; }
        public int GamesScanned { get; set; }
        public int InvalidScanned { get; set; }
        public int CountT0 { get; set; }
        public int CountT1 { get; set; }
        public int CountT3 { get; set; }
        public List<TakeoverCase> Cases { get; set; } = new();
    }

    public static int BuildBank(string[] args)
    {
        if (args.Length < 5)
            throw new ArgumentException("Expected: --v10-v106-build-takeover-bank OUT_JSON TARGET_CASES MAX_GAMES BASE_SEED [WORKERS]");
        string outPath = args[1];
        int targetCases = Math.Clamp(int.Parse(args[2]), 1, 2000);
        int maxGames = Math.Clamp(int.Parse(args[3]), 1, 50000);
        int baseSeed = int.Parse(args[4]);
        int workers = args.Length >= 6 ? Math.Clamp(int.Parse(args[5]), 1, 32) : Math.Clamp(Environment.ProcessorCount / 2, 1, 8);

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

        var workerPools = new CardPoolRuntime[workers];
        var workerViews = new CardPool[workers];
        for (int i = 0; i < workers; i++)
        {
            var wp = i == 0 ? pool : V9WaveServer.LoadStandardPool(root);
            if (i > 0) V9ObservationEncoder.PrewarmSchema(wp.Schema);
            workerPools[i] = wp;
            workerViews[i] = wp.ToCardPoolView();
        }

        var bank = new TakeoverBank { BaseSeed = baseSeed };
        var bankLock = new object();
        int nextIdx = -1;
        int gamesScanned = 0, invalidScanned = 0;
        var sw = Stopwatch.StartNew();

        var tasks = Enumerable.Range(0, workers).Select(wi => Task.Run(() =>
        {
            var wp = workerPools[wi];
            var wv = workerViews[wi];
            while (true)
            {
                lock (bankLock)
                {
                    if (bank.Cases.Count >= targetCases) break;
                }
                int idx = Interlocked.Increment(ref nextIdx);
                if (idx >= maxGames) break;

                int first = idx % 2;
                int d0 = (idx / 2) % 2 == 0 ? RoachDeck : RuneDeck;
                int d1 = d0 == RoachDeck ? RuneDeck : RoachDeck;
                int cell = (d0 * roster.Count + d1) * 2 + first;
                int seed = unchecked(baseSeed + idx * 104729) & 0x7fffffff;
                if (seed == 0) seed = 1;

                var found = ScanOneGameForVerifiedLethal(wp, wv, roster, graph, index, kb, cell, seed, out bool isInvalid);
                Interlocked.Increment(ref gamesScanned);
                if (isInvalid) Interlocked.Increment(ref invalidScanned);
                if (found != null)
                {
                    lock (bankLock)
                    {
                        if (bank.Cases.Count < targetCases)
                        {
                            found.CaseId = bank.Cases.Count;
                            bank.Cases.Add(found);
                            if (found.PrefixLenT0 >= 0) bank.CountT0++;
                            if (found.PrefixLenT1 >= 0) bank.CountT1++;
                            if (found.PrefixLenT3 >= 0) bank.CountT3++;
                        }
                    }
                }
            }
        })).ToArray();
        Task.WaitAll(tasks);

        bank.GamesScanned = gamesScanned;
        bank.InvalidScanned = invalidScanned;
        bank.Cases.Sort((a, b) => a.OrigSeed.CompareTo(b.OrigSeed));
        for (int i = 0; i < bank.Cases.Count; i++) bank.Cases[i].CaseId = i;

        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outPath))!);
        File.WriteAllText(outPath, JsonSerializer.Serialize(bank, new JsonSerializerOptions { WriteIndented = false }));
        Console.WriteLine(
            $"[TakeoverBank] DONE: scanned={gamesScanned} (inv={invalidScanned}) cases={bank.Cases.Count} " +
            $"(T0={bank.CountT0}, T-1={bank.CountT1}, T-3={bank.CountT3}) time={sw.Elapsed.TotalSeconds:F1}s -> {outPath}");
        return 0;
    }

    private static TakeoverCase ScanOneGameForVerifiedLethal(
        CardPoolRuntime pool,
        CardPool poolView,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,
        V9RuleGraphIndex index,
        V10SymbolicTeacher.AstKnowledge kb,
        int cell,
        int seed,
        out bool isInvalid)
    {
        isInvalid = false;
        var world = new V9MatchWorld(pool, roster, graph, index, cell, seed, extended: true, cachedPoolView: poolView);
        int roachSeat = world.Deck0Index == RoachDeck ? 0 : 1;
        var teachers = new[]
        {
            new V10SymbolicTeacher(kb, 0, seed + 13, beam: null, solverBudget: 240),
            new V10SymbolicTeacher(kb, 1, seed + 29, beam: null, solverBudget: 240),
        };

        var moves = new List<SavedMove>(128);
        var roachTurnStart = new Dictionary<int, int>(); // roachTurnNum -> move index at start of that Roach turn
        int lastSeenRoachTurn = 0;
        int steps = 0;

        while (steps < 320 && !world.Stopped && world.Runner.Phase != MatchPhase.Finished)
        {
            if (!world.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: false))
            {
                isInvalid = true;
                return null;
            }
            int actor = world.CurrentActor;
            if (!world.CurrentIsMulligan && world.CurrentPrompt == null && actor == roachSeat)
            {
                int t = world.State.PlayerTurnNumber(roachSeat);
                if (t > lastSeenRoachTurn)
                {
                    lastSeenRoachTurn = t;
                    roachTurnStart[t] = moves.Count;
                }
            }

            int pick = teachers[actor].ChooseAction(world, out _);
            int[] choiceIds = null;
            if (world.CurrentPrompt != null && world.CurrentPromptMenu != null &&
                (uint)pick < (uint)world.CurrentPromptMenu.Choices.Count)
            {
                choiceIds = (int[])world.CurrentPromptMenu.Choices[pick].Clone();
            }
            moves.Add(new SavedMove { MenuIdx = pick, ChoiceIds = choiceIds });

            if (!world.Apply(pick, replay: false, null, choiceIds))
            {
                isInvalid = true;
                return null;
            }
            if (world.Runner.Vm.Status == VmStatus.Faulted || world.Runner.Vm.StateCorrupted || world.State.UnresolvedSpawnCount != 0)
            {
                isInvalid = true;
                return null;
            }
            steps++;
        }

        if (!world.Stopped && world.Runner.Phase != MatchPhase.Finished) { isInvalid = true; return null; }
        var sc0 = world.Score(0);
        if (!sc0.HasValue) { isInvalid = true; return null; }
        int winner = sc0 == 1 ? 0 : sc0 == 0 ? 1 : -1;
        // Must be Roach winning on Roach's own turn (engine-verified executable same-turn lethal!)
        if (winner != roachSeat) return null;
        if (world.State.ActivePlayer != roachSeat) return null;
        int lethalTurn = world.State.PlayerTurnNumber(roachSeat);
        if (!roachTurnStart.TryGetValue(lethalTurn, out int lenT0)) return null;

        int lenT1 = roachTurnStart.TryGetValue(lethalTurn - 1, out int p1) ? p1 : -1;
        int lenT3 = roachTurnStart.TryGetValue(lethalTurn - 3, out int p3) ? p3 : -1;

        return new TakeoverCase
        {
            Cell = cell,
            OrigSeed = seed,
            RoachSeat = roachSeat,
            FirstPlayer = world.FirstPlayer,
            LethalTurn = lethalTurn,
            ResampleSeed = unchecked(seed ^ 0x5A17C93B) & 0x7fffffff,
            PrefixLenT0 = lenT0,
            PrefixLenT1 = lenT1,
            PrefixLenT3 = lenT3,
            Moves = moves.Take(lenT0).ToList(),
        };
    }

    private sealed class TakeoverLane
    {
        internal int CaseIdx, Episode, Outcome = Ongoing, TurnActions, EpisodeSubsteps, TurnSeat = -1, Turn = -1;
        internal int ExtraPpTogglesThisTurn, CancelsThisTurn;
        internal TakeoverCase ActiveCase;
        internal readonly V10OwnHandClock Clock = new();
        internal readonly V10Live.EpTelemetryTracker Telemetry = new();
        internal readonly V10Live.ZeroOpportunityAudit OperatingAudit = new();
        internal readonly float[] CompletedTelemetry = new float[V10Live.EpTelemetryDim];
        internal readonly int[] CompletedOperating = new int[V10Live.OperatingTelemetryDim];
        internal readonly int[] AgeScratch = new int[16];
        internal readonly MemoryStream WireBuf = new(4096);
        internal readonly BinaryWriter WireWriter;
        internal V10FullObservation Packet, SentPacket;
        internal readonly float[] Prior = new float[15];
        internal V9MatchWorld World;
        internal V10ActionAdapter Menu;

        internal TakeoverLane()
        {
            WireWriter = new BinaryWriter(WireBuf, System.Text.Encoding.UTF8, leaveOpen: true);
        }

        internal void FinalizeEpisode()
        {
            Telemetry.FinalizeTo(World, Outcome, CompletedTelemetry);
            CompletedOperating[0] = World.Deck0Index;
            CompletedOperating[1] = World.Deck1Index;
            CompletedOperating[2] = World.FirstPlayer;
            OperatingAudit.WriteTo(CompletedOperating.AsSpan(3));
        }
    }

    public static int RunLiveTakeover(string[] args)
    {
        if (args.Length < 4)
            throw new ArgumentException("Expected: --v10-v106-takeover BANK_JSON TIER(t0|t1|t3) LANES");
        string bankPath = args[1];
        string tier = args[2].Trim().ToLowerInvariant();
        if (tier is not ("t0" or "t1" or "t3"))
            throw new ArgumentException($"Unsupported takeover tier: {tier}");
        int count = int.Parse(args[3]);
        var bank = JsonSerializer.Deserialize<TakeoverBank>(File.ReadAllText(bankPath))
            ?? throw new InvalidDataException("Empty takeover bank JSON");

        var tierCases = bank.Cases.Where(c => tier switch
        {
            "t0" => c.PrefixLenT0 >= 0,
            "t1" => c.PrefixLenT1 >= 0,
            "t3" => c.PrefixLenT3 >= 0,
            _ => false,
        }).ToList();
        if (tierCases.Count == 0)
            throw new InvalidDataException($"Takeover bank has 0 cases for tier {tier}");

        var outStream = Console.OpenStandardOutput();
        Console.SetOut(Console.Error);
        using var w = new BinaryWriter(new BufferedStream(outStream, 1 << 20));
        using var r = new BinaryReader(new BufferedStream(Console.OpenStandardInput(), 1 << 16));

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
        var poolView = pool.ToCardPoolView();

        bool Prepare(TakeoverLane lane)
        {
            var l = lane.World;
            var runner = l.Runner;
            int observer = runner.PendingChoice?.PlayerId ?? (runner.Phase == MatchPhase.Mulligan ? l.MulliganCount : runner.ActivePlayer);
            if (!l.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: true)) return false;
            if (observer != l.CurrentActor) throw new InvalidDataException("Takeover acting seat mismatch");
            int currentSeat = l.State.ActivePlayer;
            int currentTurn = l.State.PlayerTurnNumber(currentSeat);
            if (currentSeat != lane.TurnSeat || currentTurn != lane.Turn)
            {
                lane.TurnActions = 0; lane.TurnSeat = currentSeat; lane.Turn = currentTurn;
                lane.ExtraPpTogglesThisTurn = 0; lane.CancelsThisTurn = 0;
            }
            lane.Menu = new V10ActionAdapter(l, enableCancel: lane.CancelsThisTurn < 2, forbidExtraPp: lane.ExtraPpTogglesThisTurn >= 2);
            lane.Telemetry.ObserveOptionWidth(lane.Menu.Options.Count);
            int handCount = l.State.Players[l.CurrentActor].Hand.Count;
            var ageSpan = handCount <= lane.AgeScratch.Length ? lane.AgeScratch.AsSpan(0, handCount) : new int[handCount].AsSpan();
            lane.Clock.CaptureAges(l.State, l.CurrentActor, ageSpan);
            lane.Packet = V10FullObservation.Capture(l.CurrentObs, ageSpan);
            var clan = l.State.Players[1 - l.CurrentActor].Leader?.Def?.Clan;
            V10Live.WritePublicPriorPublic(clan is { IsValid: true } c ? c.Name : null, l.CurrentObs.GlobalVec[30] > 0, publicClans, lane.Prior);
            return true;
        }

        void Reset(TakeoverLane lane)
        {
            var c = tierCases[lane.CaseIdx % tierCases.Count];
            lane.ActiveCase = c;
            int prefixLen = tier switch { "t0" => c.PrefixLenT0, "t1" => c.PrefixLenT1, _ => c.PrefixLenT3 };
            var world = new V9MatchWorld(pool, roster, graph, index, c.Cell, c.OrigSeed, extended: true, cachedPoolView: poolView);
            lane.Clock.Reset(world.State);
            for (int m = 0; m < prefixLen; m++)
            {
                if (!world.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: false))
                    throw new InvalidDataException($"Takeover prefix prepare failed at step {m} case={c.CaseId}");
                var mv = c.Moves[m];
                if (!world.Apply(mv.MenuIdx, replay: true, null, mv.ChoiceIds))
                    throw new InvalidDataException($"Takeover prefix replay failed at step {m} case={c.CaseId}");
                lane.Clock.Observe(world.State);
            }
            // For early takeover (T-1 / T-3), deterministically resample hidden un-drawn decks compatibly with public history
            if (tier is "t1" or "t3")
            {
                for (int seat = 0; seat < 2; seat++)
                {
                    var deck = world.State.Players[seat].Deck;
                    var rng = new Random(unchecked(c.ResampleSeed ^ ((seat + 1) * 0x1D39CDF)));
                    for (int i = deck.Count - 1; i > 0; i--)
                    {
                        int j = rng.Next(i + 1);
                        (deck[i], deck[j]) = (deck[j], deck[i]);
                    }
                }
            }
            lane.World = world;
            lane.Episode++;
            lane.TurnActions = 0; lane.EpisodeSubsteps = 0; lane.TurnSeat = -1; lane.Turn = -1;
            lane.ExtraPpTogglesThisTurn = 0; lane.CancelsThisTurn = 0;
            lane.Telemetry.Reset();
            lane.OperatingAudit.Reset();
            lane.SentPacket = null;
            if (!Prepare(lane))
                throw new InvalidDataException($"Takeover failed to prepare start state for case={c.CaseId} tier={tier}");
        }

        void SerializeLane(TakeoverLane l)
        {
            l.WireBuf.SetLength(0);
            var bw = l.WireWriter;
            var world = l.World;
            int actor = world.CurrentActor;
            Span<int> hdr = stackalloc int[8];
            hdr[0] = actor; hdr[1] = actor == 0 ? world.Deck0Index : world.Deck1Index;
            hdr[2] = l.Outcome; hdr[3] = l.Episode; hdr[4] = l.Menu.Options.Count;
            hdr[5] = world.CurrentPrompt?.MinSelect ?? 0; hdr[6] = world.CurrentPrompt?.MaxSelect ?? 0; hdr[7] = l.TurnActions;
            bw.Write(MemoryMarshal.AsBytes(hdr));
            bw.Write(MemoryMarshal.AsBytes(l.Prior.AsSpan()));
            bool fresh = !ReferenceEquals(l.Packet, l.SentPacket);
            bw.Write(fresh);
            if (fresh) { l.Packet.WriteTo(bw); l.SentPacket = l.Packet; }
            for (int i = 0; i < l.Menu.Options.Count; i++)
            {
                V10Live.WriteOptionPublic(bw, l.Menu.Options[i]);
                var compat = l.Menu.NativeIndicesAt(i);
                bw.Write(compat.Length);
                bw.Write(MemoryMarshal.AsBytes(compat));
            }
            bw.Write(l.Menu.Prefix.Count);
            foreach (var o in l.Menu.Prefix) V10Live.WriteOptionPublic(bw, o);
            if (l.Outcome != Ongoing)
            {
                bw.Write(MemoryMarshal.AsBytes(l.CompletedTelemetry.AsSpan()));
                bw.Write(MemoryMarshal.AsBytes(l.CompletedOperating.AsSpan()));
            }
            bw.Flush();
        }

        w.Write("RV10LIV4"u8); w.Write(count); w.Flush();
        var lanes = new TakeoverLane[count];
        for (int i = 0; i < count; i++)
        {
            int cell = r.ReadInt32(), caseIdx = r.ReadInt32(), legacySeat = r.ReadInt32();
            lanes[i] = new TakeoverLane { CaseIdx = Math.Max(0, caseIdx) };
            Reset(lanes[i]);
            SerializeLane(lanes[i]);
        }

        var requested = new int[count];
        while (true)
        {
            w.Write(count);
            for (int i = 0; i < count; i++)
            {
                var buf = lanes[i].WireBuf;
                w.Write(buf.GetBuffer(), 0, (int)buf.Length);
            }
            w.Flush();
            int close = 0;
            for (int i = 0; i < count; i++)
            {
                try { requested[i] = r.ReadInt32(); }
                catch (EndOfStreamException) when (i == 0) { return 0; }
                if (requested[i] == -1) close++;
            }
            if (close == count) return 0;

            for (int i = 0; i < count; i++)
            {
                var l = lanes[i];
                l.Outcome = Ongoing;
                if ((uint)requested[i] >= (uint)l.Menu.Options.Count)
                {
                    l.Outcome = Invalid;
                    l.FinalizeEpisode();
                    Reset(l);
                    SerializeLane(l);
                    continue;
                }
                try
                {
                    l.TurnActions++;
                    l.EpisodeSubsteps++;
                    var leaf = l.Menu.Pick(requested[i]);
                    if (l.Menu.CommittedCancel)
                    {
                        l.CancelsThisTurn++;
                        if (!l.World.ApplyPendingCancel() || !Prepare(l)) l.Outcome = Invalid;
                        if (l.Outcome != Ongoing) { l.FinalizeEpisode(); Reset(l); }
                        SerializeLane(l);
                        continue;
                    }
                    if (!leaf.HasValue)
                    {
                        if (l.TurnActions >= V10Live.MaxTurnActions || l.EpisodeSubsteps >= V10Live.MaxEpisodeSteps)
                        {
                            l.Outcome = Invalid; l.FinalizeEpisode(); Reset(l);
                        }
                        SerializeLane(l);
                        continue;
                    }
                    var auditMain = l.World.CurrentPrompt == null && !l.World.CurrentIsMulligan
                        ? l.Menu.CommittedFuse ?? l.World.CurrentLegal[leaf.Value] : null;
                    if (auditMain?.Kind == PlayerActionKind.UseExtraPp) l.ExtraPpTogglesThisTurn++;
                    if (!l.World.Apply(leaf.Value, replay: false, l.Menu.CommittedFuse, l.Menu.CommittedChoice))
                        throw new InvalidOperationException("takeover apply rejected");
                    if (l.World.Runner.Vm.Status == VmStatus.Faulted || l.World.Runner.Vm.StateCorrupted || l.World.State.UnresolvedSpawnCount != 0)
                        throw new InvalidOperationException("takeover VM faulted");
                    l.Clock.Observe(l.World.State);

                    if (l.World.Stopped)
                    {
                        l.Outcome = l.World.Score(0) switch { 1 => 0, 0 => 1, 0.5 => Draw, _ => Invalid };
                    }
                    else if (tier == "t0")
                    {
                        // T0 requires actual lethal during that exact Roach turn!
                        int rs = l.ActiveCase.RoachSeat;
                        if (l.World.State.ActivePlayer != rs || l.World.State.PlayerTurnNumber(rs) > l.ActiveCase.LethalTurn)
                            l.Outcome = 1 - rs;
                    }
                    if (l.Outcome == Ongoing)
                    {
                        if (l.EpisodeSubsteps >= V10Live.MaxEpisodeSteps || l.TurnActions >= V10Live.MaxTurnActions || !Prepare(l))
                            l.Outcome = Invalid;
                    }
                }
                catch
                {
                    l.Outcome = Invalid;
                }
                if (l.Outcome != Ongoing)
                {
                    l.FinalizeEpisode();
                    Reset(l);
                }
                SerializeLane(l);
            }
        }
    }
}
