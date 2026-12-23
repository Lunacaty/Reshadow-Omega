using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// The only intervention is availability of the SAME fixed suffix after
// forcing one of two legal first actions. No session carries a treatment
// indicator, the earlier root is not reselected after looking at returns.
internal sealed record V8Cell(string First, bool Enabled, V8ArmReceipt Result, int SuffixSteps, string Opening);
internal sealed record V8Contrast(int World, string StateHash, V8Cell[] Cells, float? With, float? Without,
    float? Interaction, bool BothComplete);
internal sealed record V8Window(string Status, int At, string Digest, int Tested, string Witness,
    bool? Naked, bool? ZeroSearch);
internal sealed record V8Seal(string Version, string ArchiveHash, string BankHash, string Student, string Opponent,
    string Engine, string Split, int Seat, int Worlds, int Steps, int WindowBudget, int Seed, string TrialScope);

internal static class V8Intervention
{
    private sealed class FrozenNeutral(int seed) : IV8FallbackController
    {
        private readonly Random _rng = new(seed);
        private readonly V8NeutralController _base = new();
        public int ChooseActionIndex(MatchRunner r, List<PlayerAction> a, Random _) => _base.ChooseActionIndex(r, a, _rng);
        public int[] ChoosePendingChoice(MatchRunner r, PendingChoice p, Random _) => _base.ChoosePendingChoice(r, p, _rng);
    }

    internal static void RestoreMemory(V8StudentBridge net, string session, List<V8ActorStateSnapshot> history, bool redact)
    {
        if (net == null) return;
        net.DropSession(session);
        foreach (var view in history)
        {
            var visible = redact ? view with { VisibleEntities = view.VisibleEntities
                .Where(e => e.Zone is "board" or "crest" or "hand_revealed").ToList() } : view;
            // The recurrent state consumes the player observation only.
            net.QueryAct(visible, null, null, new() { new(0, "observe", -1, -1, -1, -1, 0, 0) }, session);
        }
    }

    internal static V8Contrast RunWorld(MatchRunner root, List<V8ActorStateSnapshot>[] history,
        V8Repair issue, int seed, int worldIndex, int steps, V8StudentBridge student, V8StudentBridge opponent,
        bool reverse = false)
    {
        int actor = root.ActivePlayer;
        if (actor != issue.Seat || issue.AlternativeIndex == issue.PrepareIndex)
            throw new InvalidDataException("invalid_intervention");
        var rootLegal = Arena.LegalActions(root);
        int eng = V8Seeds.Mix(seed, worldIndex, 901);
        var (world, _, hash) = V8PairedEvaluator.SampleUnseenFutureWorld(root, actor, V8Seeds.Mix(seed, worldIndex, 902));
        string p = "contrast_p", q = "contrast_q";
        RestoreMemory(student, p, history[actor], false);
        RestoreMemory(opponent, q, history[1 - actor], true);
        var cells = new V8Cell[4];
        try
        {
            foreach (int i in reverse ? new[] { 3, 2, 1, 0 } : new[] { 0, 1, 2, 3 })
            {
                bool enabled = i < 2, prepare = i % 2 == 0;
                string a = "contrast_actor", b = "contrast_foe";
                student?.CloneSession(p, a, history[actor].Count != 0);
                opponent?.CloneSession(q, b, history[1 - actor].Count != 0);
                IV8FallbackController ctrl = student?.CreateScopedController(a) ?? new FrozenNeutral(V8Seeds.Mix(eng, 1));
                IV8FallbackController foe = opponent?.CreateScopedController(b) ?? new FrozenNeutral(V8Seeds.Mix(eng, 2));
                var match = MatchRunner.AttachPlaying(world.State.CloneFastExact(eng), world);
                var first = rootLegal[prepare ? issue.PrepareIndex : issue.AlternativeIndex];
                var suffix = enabled ? issue.Suffix.CloneWithNewBindings("frozen_suffix") : null;
                // A suffix starts on the NEXT own decision. If the first
                // action consumed a required copy, the interpreter must find
                // an observable replacement or abstain, not relabel failure.
                var result = new V8PlanExecutor(ctrl, foe).RolloutToEnd(match, actor, suffix,
                    suffix == null ? null : new() { PlanId = suffix.PlanId }, new Random(eng), steps, forcedFirstAction: first);
                var trace = result.Trace.Where(x => !x.IsPrompt).ToList();
                string opening = trace.FirstOrDefault()?.ChosenActionKey ?? "";
                if (opening != V8PlanExecutor.FormatActionKey(first))
                    throw new InvalidDataException("opening_changed");
                int taken = trace.Skip(1).Count(t => t.EngineAccepted && !t.UsedFallback && t.CursorBefore != null);
                string name = enabled ? "allow_suffix" : "frozen";
                var receipt = V8ArmReceipt.From(name, result) with { PlanActions = taken };
                cells[i] = new(prepare ? "prepare" : "alternative", enabled, receipt, taken, opening);
            }
        }
        finally
        {
            student?.DropSession(p); opponent?.DropSession(q);
            student?.DropSession("contrast_actor"); opponent?.DropSession("contrast_foe");
        }
        float? with = cells[0].Result.Score - cells[1].Result.Score;
        float? without = cells[2].Result.Score - cells[3].Result.Score;
        return new(worldIndex, hash, cells, with, without, with - without,
            cells.Take(2).All(c => c.Result.PathComplete && !c.Result.UnplannedFallback && c.SuffixSteps > 0));
    }

    // Natural-window diagnostic is NOT a preference sample. Use only the
    // actual legal prefix and compare on one realized continuation. A changed
    // shuffle or random event cannot silently turn a witness into a negative.
    private static V8Window Window(V8ReplayTape tape, V8Frontier frame, CardPoolRuntime pool,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V8ConstraintSolver solver, V8FragmentCache cache, V8StudentBridge net, V8StudentBridge opponent, int seed, int steps)
    {
        var (root, history) = tape.Restore(pool, roster, frame);
        int actor = frame.View.Actor;
        var plans = solver.BindCandidatesOnline(root, actor, cache, 12, replayFirstAction: false);
        bool? Play(V8PolicyGraph plan, bool ranked)
        {
            if (net == null && plan == null) return null;
            // Replay from opening, NOT CloneFastExact: preserve natural RNG and
            // all pending-effect semantics in this held-out diagnostic.
            var (copy, _) = tape.Restore(pool, roster, frame);
            RestoreMemory(net, "window", history[actor], false);
            RestoreMemory(opponent, "window_foe", history[1-actor], false);
            IV8FallbackController ctrl = ranked ? new V8ZeroSearchStudent(net, "window", solver, cache)
                : net?.CreateScopedController("window") ?? new FrozenNeutral(V8Seeds.Mix(seed, 1));
            var foe = opponent?.CreateScopedController("window_foe") ?? new FrozenNeutral(V8Seeds.Mix(seed, 2));
            var result = new V8PlanExecutor(ctrl, foe).RolloutToEnd(copy, actor, plan,
                plan == null ? null : new() { PlanId = plan.PlanId }, new Random(seed), steps,
                stopWhenPlanExhausted: plan != null, stopAtTurnBoundary: true);
            if (result.Status == "failed" || result.FallbackReason is "execute_rejected" or "pending_choice_rejected")
                return null;
            if (result.Outcome == 1 && (plan == null || result.FullPlanCompleted && !result.UsedFallback) &&
                result.Trace.All(t => t.IsPrompt || !t.ChosenActionKey.StartsWith("EndTurn:")))
                return true;
            return result.Outcome.HasValue || copy.ActivePlayer != actor ||
                copy.State.PlayerTurnNumber(actor) != frame.View.TurnNumber ||
                result.Trace.Any(t => t.ChosenActionKey.StartsWith("EndTurn:")) ? false : null;
        }
        int tested = 0;
        foreach (var candidate in plans)
        {
            tested++;
            if (Play(candidate.Plan, false) != true) continue;
            if (Play(candidate.Plan, false) != true)
                return new("U:nonrepeatable_witness", frame.At, frame.Digest, tested, "", null, null);
            return new("L:replayed_same_turn", frame.At, frame.Digest, tested,
                candidate.Plan.ComputeStructuralHash(), Play(null, false), Play(null, true));
        }
        return new("U:bounded_search", frame.At, frame.Digest, tested, "", null, null);
    }

    private static string Digest(string path) => path == null ? "neutral" : V8RouteArchive.FileHash(path);
    internal static int Run(string gameRoot, string[] args)
    {
        string Opt(string key, string fallback = null)
        {
            int i = Array.IndexOf(args, key);
            return i < 0 ? fallback : i + 1 < args.Length ? args[i + 1] : throw new ArgumentException(key);
        }
        string dir = Opt("--archive") ?? throw new ArgumentException("--archive");
        string output = Opt("--out") ?? throw new ArgumentException("--out");
        string bank = Opt("--rule-bank"), actorPath = Opt("--student-ckpt"), foePath = Opt("--opponent-ckpt");
        string meta = Path.Combine(dir, "archive.json");
        var m = V8RouteArchive.Read<V8ArchiveManifest>(meta);
        var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
        var roster = V8BlindBenchHarness.BuildCleanRoster(pool, m.DecksPerClan, m.RosterSeed);
        var rules = V8RuleCompiler.Compile(pool);
        V8RouteArchive.Check(dir, rules.RulesHash, V8RouteArchive.Roster(roster.Select(x => x.Deck)));
        var spec = new V8Seal(V8RouteArchive.Version, Digest(meta), Digest(bank), Digest(actorPath), Digest(foePath),
            Digest(typeof(V8Intervention).Assembly.Location), Opt("--split","blind_test"), int.Parse(Opt("--seat","0")),
            int.Parse(Opt("--worlds","16")), int.Parse(Opt("--steps","320")), int.Parse(Opt("--window-budget","4")),
            int.Parse(Opt("--seed","20261214")), V8PairedEvaluator.TrialScope);
        if (spec.Split is not ("train" or "val" or "blind_test") || spec.Seat is not (0 or 1) ||
            spec.Worlds < 1 || spec.Steps < 1 || spec.WindowBudget < 1 ||
            (actorPath == null) != (foePath == null) || actorPath != null && bank == null)
            throw new ArgumentException("Invalid V8 paired protocol.");
        string seal = Path.Combine(output, "protocol.json");
        if (args.Contains("--seal-only"))
        {
            Directory.CreateDirectory(output);
            V8RouteArchive.Save(seal, spec);
            Console.WriteLine("Frozen V8 protocol: " + Digest(seal));
            return 0;
        }
        if (V8RouteArchive.Read<V8Seal>(seal) != spec || Digest(seal) != Opt("--protocol-sha"))
            throw new InvalidDataException("Seal first; exact same manifest and SHA required.");
        using var net = actorPath == null ? null : new V8StudentBridge(actorPath, bank);
        using var foe = foePath == null ? null : new V8StudentBridge(foePath, bank);
        if (net != null && (net.RulesHash != rules.RulesHash || foe.RulesHash != rules.RulesHash))
            throw new InvalidDataException("rule bank changed");
        var tapes = V8RouteArchive.Rows<V8ReplayTape>(Path.Combine(dir, V8RouteArchive.Files[0])).ToDictionary(t => t.Parent);
        var templates = V8RouteArchive.Rows<V8Repair>(Path.Combine(dir, "library.jsonl")).ToLookup(x => x.Deck);
        var training = V8RouteArchive.Rows<V8Repair>(Path.Combine(dir, "problems.jsonl")).ToLookup(x => x.Parent);
        string frameFile = Path.Combine(dir, $"seat{spec.Seat}.jsonl");
        var cases = new HashSet<string>();
        int n = 0, l = 0, naked = 0, nakedUnknown = 0, ranked = 0, rankedUnknown = 0, visited = 0;
        int completed = 0, observed = 0, strict = 0;
        var interactions = new List<double>();
        var byDeck = new Dictionary<string, (V8RuleIndex, V8ConstraintSolver, V8FragmentCache)>();
        using var log = new StreamWriter(new FileStream(Path.Combine(output, "paired.jsonl"), FileMode.CreateNew)) { AutoFlush = true };
        foreach (var record in V8RouteArchive.Rows<V8PrefixRecord>(frameFile))
        {
            int seat = spec.Seat;
            var tape = tapes[record.Parent];
            var deck = roster[seat == 0 ? tape.Deck0 : tape.Deck1].Deck;
            if (!cases.Add(record.Parent) || record.Seat != seat || V8RouteArchive.Deck(deck) != record.Deck ||
                record.Split != V8BlindBenchHarness.ComputeDeckPairSplit(roster[tape.Deck0].Deck, roster[tape.Deck1].Deck))
                throw new InvalidDataException("duplicate or mislabelled parent/seat/split");
            if (record.Split != spec.Split) continue;
            n++;
            int seed = V8Seeds.Mix(spec.Seed, n, seat);
            if (!byDeck.TryGetValue(record.Deck, out var config))
            {
                var r = V8RuleCompiler.Compile(pool, deck.Cards.Select(c => c.cardId));
                var s = new V8ConstraintSolver(r, 5, 16);
                byDeck[record.Deck] = config = (r, s, s.BuildOfflineFragmentCache());
            }
            var (index, solver, cache) = config;
            var rows = new List<V8Contrast>();
            var windows = new List<V8Window>();
            string status = "U:no_applicable_fragment";
            V8Repair picked = null;
            try
            {
                // Held-out roots are selected in chronological order by frozen
                // train-only templates and the CURRENT view. No later failures
                // or witness success may decide which intervention is run.
                if (spec.Split == "train")
                    picked = training[tape.Parent].FirstOrDefault(x => x.Seat == seat && x.RetryAt >= 0);
                else
                    picked = record.Frames.SelectMany(f => templates[record.Deck].Select(x =>
                        V8RouteArchive.Locate(x, f, index))).FirstOrDefault(x => x != null) is { } held
                            ? held with { Parent = tape.Parent, Seat = seat } : null;
                if (picked != null)
                {
                    var frame = record.Frames.Single(f => f.At == picked.RetryAt);
                    var (root, histories) = tape.Restore(pool, roster, frame);
                    if (V8RouteArchive.Locate(picked, frame, index) is not { } check ||
                        check.PrepareIndex != picked.PrepareIndex || check.AlternativeIndex != picked.AlternativeIndex)
                        throw new InvalidDataException("repair_no_longer_applicable");
                    visited++;
                    for (int w = 0; w < spec.Worlds; w++)
                        rows.Add(RunWorld(root, histories, picked, seed, w, spec.Steps, net, foe));
                    status = rows.All(x => x.Interaction != null) ? "complete_raw" : "U:incomplete_quartet";
                }
                // Predeclared sample of actual decision frames across each
                // prefix. A miss or short prefix remains unresolved, NOT no-win.
                int k = Math.Min(spec.WindowBudget, record.Frames.Length);
                for (int j = 0; j < k; j++)
                {
                    int at = ((j + 1) * record.Frames.Length - 1) / k;
                    var window = Window(tape, record.Frames[at], pool, roster, solver, cache, net, foe,
                        V8Seeds.Mix(seed, j, 193), Math.Min(48, spec.Steps));
                    windows.Add(window);
                    if (!window.Status.StartsWith("L:")) continue;
                    l++;
                    if (window.Naked == true) naked++; else if (window.Naked == null) nakedUnknown++;
                    if (window.ZeroSearch == true) ranked++; else if (window.ZeroSearch == null) rankedUnknown++;
                    break;
                }
            }
            catch (InvalidDataException e) { status = "U:" + e.Message; }
            observed += rows.Count(x => x.Interaction.HasValue);
            strict += rows.Count(x => x.Interaction.HasValue && x.BothComplete);
            if (rows.Count == spec.Worlds && rows.All(x => x.Interaction.HasValue))
            {
                interactions.Add(rows.Average(x => (double)x.Interaction.Value));
                completed++;
            }
            log.WriteLine(JsonSerializer.Serialize(new { record.Parent, record.Deck, record.Split, seat, tape.First,
                status, picked?.RetryAt, picked?.Kind, fragment = picked?.Suffix.ComputeStructuralHash(), rows, windows },
                V8RouteArchive.Json));
        }
        if (n == 0 || cases.Count != m.Parents || cases.Count != tapes.Count) throw new InvalidDataException("missing stratum or parent");
        var summary = new { protocol = Digest(seal), spec.Split, spec.Seat, n, l, unresolved = n-l,
            coverage = new[] { (double)l/n, 1.0 }, naked, nakedUnknown, ranked, rankedUnknown,
            natural_policy0 = m.Source0, natural_policy1 = m.Source1,
            note = "bounded natural prefix, realized same-turn win only, not proof of forced lethal or a matchup",
            visited, requestedQuartets = spec.Worlds * visited, observed, strict, completeParents = completed,
            interactionAmongFullyMeasuredParents = completed > 0 ? interactions.Average() : (double?)null,
            trainingLabelsWritten = false, skillClaim = false };
        V8RouteArchive.Save(Path.Combine(output, "summary.json"), summary);
        Console.WriteLine(JsonSerializer.Serialize(summary, V8RouteArchive.Json));
        return 0;
    }
}
