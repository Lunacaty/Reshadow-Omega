using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V8;

// Bounded engine transitions only. No winner oracle, training, snapshots or file writes.
internal static class V8ContractProbe
{
    internal static int Replay(string gameRoot, string output)
    {
        const int seed = 20261212;
        var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
        var roster = V8BlindBenchHarness.BuildCleanRoster(pool, 1, seed);
        int cell = V8BlindBenchHarness.OrderedCells(roster.Select(x => x.Deck).ToArray()).First();
        int i = cell / 2 / roster.Count, j = cell / 2 % roster.Count, first = cell % 2;
        var d0 = roster[i]; var d1 = roster[j];
        string split = V8BlindBenchHarness.ComputeDeckPairSplit(d0.Deck, d1.Deck);
        if (split != "train") throw new InvalidDataException("fixture requires a training cell");
        var tape = new V8ReplayTape("contract_only", seed, first, i, j);
        var state = pool.CreateBattleState(seed, pool.ToCardPoolView(), loadInstalledContent: false, captureBattleLogs: false);
        var root = new MatchRunner(state);
        root.StartWithProfiles(first, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        var neutral = new V8NeutralController();
        var stream = new V8PrefixStreams(root, new Random(seed), neutral, neutral, null, null, "a", "b", tape);
        if (!stream.Drain()) throw new InvalidDataException("opening rejected");
        stream.Mulligan(); root.ConfirmMulligan();
        for (int step = 0; step < 9; step++)
        {
            if (!stream.Drain() || !stream.Decide(Arena.LegalActions(root))) throw new InvalidDataException("prefix rejected");
        }
        if (!stream.Drain()) throw new InvalidDataException("settlement rejected");
        tape.Frames[root.ActivePlayer].Add(V8ReplayTape.Frame(root, tape.Events.Count, Arena.LegalActions(root)));
        var whole = V8RuleCompiler.Compile(pool);
        var listHash = V8RouteArchive.Roster(roster.Select(x => x.Deck));
        string dir = Path.Combine(output, "a");
        var archive = new V8RouteArchive(dir, null, whole.RulesHash, seed, 1, listHash, "neutral", "neutral");
        for (int s = 0; s < 2; s++)
        {
            var own = s == 0 ? d0.Deck : d1.Deck;
            var rules = V8RuleCompiler.Compile(pool, own.Cards.Select(x => x.cardId));
            var solver = new V8ConstraintSolver(rules, 5, 16);
            archive.Capture(tape, split, s, own, rules, solver.BuildOfflineFragmentCache());
        }
        archive.Finish();
        var meta = V8RouteArchive.Check(dir, whole.RulesHash, listHash);
        bool staleRejected = false, tamperRejected = false;
        try { V8RouteArchive.Check(dir, "wrong_rules", listHash); } catch (InvalidDataException) { staleRejected = true; }
        var disk = V8RouteArchive.Rows<V8ReplayTape>(Path.Combine(dir, V8RouteArchive.Files[0])).Single();
        var early = V8RouteArchive.Rows<V8Repair>(Path.Combine(dir,"problems.jsonl")).Where(z => z.RetryAt >= 0).ToList();
        int replayed = 0;
        var other = new V8RouteArchive(Path.Combine(output, "b"), dir, whole.RulesHash, seed, 1, listHash, "neutral", "neutral");
        V8Contrast forward = null, inverse = null;
        int seat = -1, rebind = 0, end = 0;
        foreach (var s in new[] { 0, 1 })
        {
            var frames = V8RouteArchive.Rows<V8PrefixRecord>(Path.Combine(dir, $"seat{s}.jsonl")).Single().Frames;
            var own = s == 0 ? d0.Deck : d1.Deck;
            var rules = V8RuleCompiler.Compile(pool, own.Cards.Select(x => x.cardId));
            var solver = new V8ConstraintSolver(rules, 5, 16);
            foreach (var frame in frames)
            {
                var (restored, history) = disk.Restore(pool, roster, frame);
                replayed++;
                if (!tamperRejected)
                    try { disk.Restore(pool, roster, frame with { Digest = "tamper" }); } catch (InvalidDataException) { tamperRejected = true; }
                if (other.Rebind(restored, own, rules, solver) is { IsVerifiedExecutable: true }) rebind++;
                var issue = early.FirstOrDefault(z => z.Seat == s && z.RetryAt == frame.At);
                if (issue == null || forward != null) continue;
                seat = s; end = issue.MissingAt;
                forward = V8Intervention.RunWorld(restored, history, issue, seed, 0, 5, null, null);
                inverse = V8Intervention.RunWorld(restored, history, issue, seed, 0, 5, null, null, reverse: true);
            }
            other.Capture(tape, split, s, own, rules, solver.BuildOfflineFragmentCache());
        }
        other.Finish();
        bool frozen = forward != null && V8RouteArchive.Hash(forward) == V8RouteArchive.Hash(inverse) &&
            forward.Cells[0].Opening == forward.Cells[2].Opening && forward.Cells[1].Opening == forward.Cells[3].Opening &&
            forward.Cells[0].Opening != forward.Cells[1].Opening && forward.Cells.Skip(2).All(x => x.SuffixSteps == 0);
        bool pass = frozen && staleRejected && tamperRejected && rebind > 0 && replayed == 10 &&
            early.All(x => x.RetryAt < x.MissingAt) && forward.Interaction == null;
        Console.WriteLine(JsonSerializer.Serialize(new { pass, replayed, rebind, seat, end, problems = early.Count, first = early.FirstOrDefault()?.Kind,
            staleRejected, tamperRejected, frozen, prompts = disk.Events.Count(e => e.Kind != "action"), forward }, V8RouteArchive.Json));
        return pass ? 0 : 1;
    }

    internal static int Run(string gameRoot, int seed, string student, string opponent, string bank, bool emitTransitions)
    {
        var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
        var roster = V8BlindBenchHarness.BuildCleanRoster(pool, 1, seed);
        var d0 = roster[0]; var d1 = roster[1];
        var state = pool.CreateBattleState(seed, pool.ToCardPoolView(), loadInstalledContent: false, captureBattleLogs: false);
        var root = new MatchRunner(state);
        root.StartWithProfiles(0, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        var rng = new Random(seed);
        var neutral = new V8NeutralController();
        using var a = student == null ? null : new V8StudentBridge(student, bank);
        using var b = opponent == null ? null : new V8StudentBridge(opponent, bank);
        if ((a == null) != (b == null)) throw new ArgumentException("Supply both probe checkpoints or neither.");
        V8ZeroSearchStudent Student(V8StudentBridge net, int seat)
        {
            if (net == null) return null;
            var ops = V8RuleCompiler.Compile(pool, roster[seat].Deck.Cards.Select(x => x.cardId));
            var planner = new V8ConstraintSolver(ops, 5, 16);
            return new(net, $"p{seat}", planner, planner.BuildOfflineFragmentCache());
        }
        var zero0 = Student(a, 0);
        var zero1 = Student(b, 1);
        var streams = new V8PrefixStreams(root, rng,
            (IV8FallbackController)zero0 ?? neutral,
            (IV8FallbackController)zero1 ?? neutral, a, b, "p0", "p1");
        if (!streams.Drain()) throw new InvalidDataException("Opening rejected.");
        streams.Mulligan();
        root.ConfirmMulligan();
        int prefix = 0;
        while (prefix < 14)
        {
            if (!streams.Drain()) throw new InvalidDataException("Prompt rejected.");
            var menu = Arena.LegalActions(root);
            if (prefix >= 2 && menu.Any(x => x.Kind == PlayerActionKind.PlayCard) && menu.Count > 1) break;
            if (!streams.Decide(menu)) throw new InvalidDataException("Prefix rejected.");
            prefix++;
        }
        if (!streams.Drain()) throw new InvalidDataException("Not settled.");
        int actor = root.ActivePlayer;
        var legal = Arena.LegalActions(root);
        var actorDeck = actor == 0 ? d0.Deck : d1.Deck;
        var index = V8RuleCompiler.Compile(pool, actorDeck.Cards.Select(c => c.cardId));
        var solver = new V8ConstraintSolver(index, maxDepth: 5, maxFragmentsPerMode: 16);
        var cache = solver.BuildOfflineFragmentCache();
        var candidates = solver.BindCandidatesOnline(root, actor, cache, 12);
        var (world, _, _) = V8PairedEvaluator.SampleUnseenFutureWorld(root, actor, V8Seeds.Mix(seed, 41));
        var (alt, _, _) = V8PairedEvaluator.SampleUnseenFutureWorld(root, actor, V8Seeds.Mix(seed, 42));
        string Obs(MatchRunner r) => JsonSerializer.Serialize(V8SampleSerializer.CaptureActorObservableState(r.State, actor));
        bool invariance = Obs(root) == Obs(world) && Obs(world) == Obs(alt) &&
            candidates.Select(x => x.Plan.ComputeStructuralHash()).SequenceEqual(
                solver.BindCandidatesOnline(alt, actor, cache, 12).Select(x => x.Plan.ComputeStructuralHash()));
        V8RolloutSummary Probe(V8PolicyGraph p)
        {
            var mr = MatchRunner.AttachPlaying(world.State.CloneFastExact(seed), world);
            return new V8PlanExecutor().RolloutToEnd(mr, actor, p, new V8PlanCursor { PlanId = p.PlanId },
                new Random(seed), maxDecisions: 16, stopWhenPlanExhausted: true);
        }
        var rows = new List<object>();
        object fixture = null;
        var openings = new HashSet<string>();
        bool crossed = false, damagedRejected = false, paid = false;
        foreach (var c in candidates)
        {
            var result = Probe(c.Plan);
            var path = result.Trace.Where(x => !x.UsedFallback && !x.IsPrompt).ToArray();
            bool good = result.FullPlanCompleted && !result.UsedFallback && path.Length >= 2 &&
                path.Select((s,i) => s.EngineAccepted && s.CursorBefore?.CompletedSteps == i &&
                    s.CursorAfter?.CompletedSteps == i + 1 && s.EquivActionIndices.Contains(s.ChosenLegalIndex) &&
                    s.LegalBefore.Count == s.LegalCount).All(x => x);
            if (good)
            {
                openings.Add(path[0].ChosenActionKey);
                if (emitTransitions && fixture == null)
                    fixture = new { provenance = "contract_test_only_nonterminal", plan_graph = c.Plan,
                        prefix_states = streams.States[actor], exec_trace = result.Trace };
                paid |= path.Any(s => s.LegalBefore[s.ChosenLegalIndex].Kind == "playcard" &&
                    s.LegalBefore[s.ChosenLegalIndex].EffectiveCost > 0);
                if (path[0].ChosenActionKey.StartsWith("EndTurn") && path[1].TurnNumber > path[0].TurnNumber &&
                    path[1].ObsBranchTaken.Length > 0)
                {
                    crossed = true;
                    var corrupt = c.Plan.CloneWithNewBindings("negative");
                    corrupt.Nodes = corrupt.Nodes.Select(n => n with { TurnOffset = 0 }).ToList();
                    var broken = Probe(corrupt);
                    damagedRejected |= !broken.FullPlanCompleted && broken.UsedFallback && broken.FallbackReason == "turn_offset_mismatch";
                }
            }
            rows.Add(new { plan = c.Plan.PlanId, good, result.FullPlanCompleted, result.UsedFallback, result.FallbackReason,
                status = result.Status, terminal = result.Outcome.HasValue,
                path = path.Select(t => new { t.TurnNumber, t.ChosenActionKey, t.ObsBranchTaken,
                    before = t.CursorBefore.CompletedSteps, after = t.CursorAfter.CompletedSteps, t.ObservedEvents }) });
        }
        bool aligned = V8PairedEvaluator.AlignDecision(1,2,0.5f) == (1,2,true)
            && V8PairedEvaluator.AlignDecision(1,2,-0.5f) == (2,1,true)
            && !V8PairedEvaluator.AlignDecision(1,2,null).Prefer && !V8PairedEvaluator.AlignDecision(1,2,0f).Prefer;
        bool sessions = true;
        if (a != null)
        {
            for (int seat = 0; seat < 2; seat++)
            {
                var net = seat == 0 ? a : b;
                var view = streams.States[seat].Last();
                var forced = new List<V8LegalActionFeat> { new(0, "endturn", -1,-1,-1,-1,0,0) };
                bool missing = false;
                try { net.CloneSession("does_not_exist", "must_reject", true); } catch (InvalidOperationException) { missing = true; }
                net.QueryAct(view, null, null, forced, "forced_only");
                sessions &= missing && streams.HasHistory(seat) && net.CloneSession("forced_only", "forced_copy", true);
                foreach (var src in new[] { $"p{seat}", streams.PublicSession(seat) })
                {
                    net.CloneSession(src, "arm1", true);
                    net.CloneSession(src, "arm2", true);
                    var left = net.QueryAct(view, null, null, forced, "arm1");
                    var right = net.QueryAct(view, null, null, forced, "arm2");
                    sessions &= left.Logits.SequenceEqual(right.Logits);
                    right = net.QueryAct(view, null, null, forced, "arm2");
                    left = net.QueryAct(view, null, null, forced, "arm1");
                    sessions &= left.Logits.SequenceEqual(right.Logits);
                }
            }
        }
        bool pass = openings.Count >= 2 && crossed && damagedRejected && invariance && aligned && sessions && paid;
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            pass, seed, prefix, actor, scope = V8PairedEvaluator.TrialScope, invariance, fixture,
            aligned, crossed, damagedRejected, paid, sessions = a == null ? (bool?)null : sessions,
            seatStates = streams.States.Select(x => x.Count), candidateCount = rows.Count,
            zero_search = new[] { zero0, zero1 }.Where(s => s != null)
                .Select(s => new { s.RankCalls, s.AcceptedMatches, s.Deviations }),
            distinctCompleteOpenings = openings.Count, depths = cache.CountByDepth, rows,
        }, V8SampleSerializer.JsonlOptions));
        return pass ? 0 : 1;
    }
}
