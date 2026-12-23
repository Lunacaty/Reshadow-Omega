using System.Security.Cryptography;
using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// Public = visible to ONE player, not shared between seats. A tape and both
// players' histories are evaluator-only. No old return, seed or tape enters
// the fragment index, network or selection score.
internal sealed record V8Frontier(int At, V8ActorStateSnapshot View, List<V8LegalActionFeat> Menu, string Digest);
internal sealed record V8TapeEvent(int Seat, string Kind, string Digest, string Action, int[] Reply);
internal sealed record V8ReplayTape(string Parent, int MatchSeed, int First, int Deck0, int Deck1)
{
    public List<V8TapeEvent> Events { get; init; } = new();
    [System.Text.Json.Serialization.JsonIgnore]
    public List<V8Frontier>[] Frames { get; } = [new(), new()];

    internal static V8Frontier Frame(MatchRunner runner, int at, List<PlayerAction> menu)
    {
        var view = V8SampleSerializer.CaptureActorObservableState(runner.State, runner.ActivePlayer);
        var legal = V8SampleSerializer.CaptureLegalActions(runner.State, menu);
        return new(at, view, legal, V8RouteArchive.Hash(new { view, legal }));
    }

    internal void RecordDecision(MatchRunner runner, List<PlayerAction> menu, int index)
    {
        var frame = Frame(runner, Events.Count, menu);
        Frames[runner.ActivePlayer].Add(frame);
        Events.Add(new(runner.ActivePlayer, "action", frame.Digest, V8PlanExecutor.FormatActionKey(menu[index]), null));
    }

    private static string PromptHash(MatchRunner runner, PendingChoice prompt) =>
        V8RouteArchive.Hash(new { view = V8SampleSerializer.CaptureActorObservableState(runner.State, prompt.PlayerId),
            prompt.Kind, prompt.MinSelect, prompt.MaxSelect, prompt.Candidates });

    internal void RecordChoice(MatchRunner runner, PendingChoice prompt, int[] reply, bool mulligan = false)
        => Events.Add(new(prompt.PlayerId, mulligan ? "mulligan" : "prompt", PromptHash(runner, prompt), "", reply.ToArray()));

    // Restore the engine from a legal initial shuffle, including the VM prompt
    // stack. Never attach a clone at a pending choice. Replay drift is UNKNOWN.
    internal (MatchRunner State, List<V8ActorStateSnapshot>[] Histories) Restore(
        CardPoolRuntime pool, List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V8Frontier target)
    {
        if (target.At > Events.Count || target.At < 2 || MatchSeed == 0)
            throw new InvalidDataException("invalid_prefix_address");
        var state = pool.CreateBattleState(MatchSeed, pool.ToCardPoolView(), loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        var d0 = roster[Deck0]; var d1 = roster[Deck1];
        runner.StartWithProfiles(First, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        List<V8ActorStateSnapshot>[] histories = [new(), new()];
        int swaps = 0;
        for (int i = 0; i < target.At; i++)
        {
            var row = Events[i];
            int seat = row.Seat;
            histories[seat].Add(V8SampleSerializer.CaptureActorObservableState(state, seat));
            if (row.Kind == "action")
            {
                if (runner.IsWaitingForInput || runner.Phase != MatchPhase.Playing || runner.ActivePlayer != seat)
                    throw new InvalidDataException("prefix_actor_changed");
                var legal = Arena.LegalActions(runner);
                var action = legal.Find(a => V8PlanExecutor.FormatActionKey(a) == row.Action);
                if (Frame(runner, i, legal).Digest != row.Digest || action == null || !runner.Execute(action))
                    throw new InvalidDataException("prefix_action_or_digest_changed");
            }
            else if (row.Kind == "mulligan")
            {
                var hand = state.Players[seat].Hand;
                var prompt = V8PrefixStreams.MulliganPrompt(runner, seat);
                if (runner.Phase != MatchPhase.Mulligan || seat != swaps ||
                    PromptHash(runner, prompt) != row.Digest || V8PromptMenu.Create(prompt, state).Find(row.Reply) < 0)
                    throw new InvalidDataException("mulligan_changed");
                runner.Mulligan(seat, hand.Where(e => row.Reply.Contains(e.EntityId)).ToArray());
                if (++swaps == 2) runner.ConfirmMulligan();
            }
            else if (row.Kind != "prompt" || runner.PendingChoice is not { } choice ||
                choice.PlayerId != seat || PromptHash(runner, choice) != row.Digest ||
                V8PromptMenu.Create(choice, state).Find(row.Reply) < 0 || !V8PromptMenu.Submit(runner, choice, row.Reply))
                throw new InvalidDataException("prompt_or_reply_changed");
        }
        if (runner.Phase != MatchPhase.Playing || runner.IsWaitingForInput || runner.ActivePlayer != target.View.Actor ||
            Frame(runner, target.At, Arena.LegalActions(runner)).Digest != target.Digest ||
            V8RouteArchive.Hash(new { view = target.View, legal = target.Menu }) != target.Digest)
            throw new InvalidDataException("root_digest_changed");
        return (runner, histories);
    }
}

internal sealed record V8Gap(string Resource, int Count, int TurnOffset, bool Reset);
internal sealed record V8Repair(string Parent, int Seat, int MissingAt, int RetryAt, string Deck, string Kind,
    int PrepareIndex, int AlternativeIndex, V8Gap[] Gaps, V8PolicyGraph Suffix);
internal sealed record V8ArchiveManifest(string Contract, string Rules, int RosterSeed, int DecksPerClan,
    string RosterHash, int Parents, int Repaired, int Imported, int Rebound, string Source0, string Source1, Dictionary<string, string> Files);
internal sealed record V8PrefixRecord(string Parent, string Split, int Seat, string Deck, V8Frontier[] Frames);

internal sealed class V8RouteArchive
{
    internal const string Version = "v8.2-natural-replay-1";
    public static JsonSerializerOptions Json => V8SampleSerializer.JsonlOptions;
    internal static string Hash<T>(T obj) => Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(obj, Json)));
    internal static string FileHash(string file)
    {
        using var stream = File.OpenRead(file);
        return Convert.ToHexString(SHA256.HashData(stream));
    }
    internal static string Roster(IEnumerable<ConstructedDeck> decks)
        => Hash(decks.Select(V8BlindBenchHarness.ComputeDeckSignature).ToArray());
    internal static string Deck(ConstructedDeck deck) => Hash(V8BlindBenchHarness.ComputeDeckSignature(deck));
    internal static T Read<T>(string path) => JsonSerializer.Deserialize<T>(File.ReadAllText(path), Json);
    internal static IEnumerable<T> Rows<T>(string path) => File.ReadLines(path).Select(s => JsonSerializer.Deserialize<T>(s, Json));
    internal static void Save<T>(string path, T obj)
    {
        using var stream = new FileStream(path, FileMode.CreateNew);
        JsonSerializer.Serialize(stream, obj, Json);
    }
    internal static V8ArchiveManifest Check(string dir, string rules, string roster)
    {
        var m = Read<V8ArchiveManifest>(Path.Combine(dir, "archive.json"));
        if (m.Contract != Version || m.Rules != rules || m.RosterHash != roster ||
            !m.Files.Keys.Order().SequenceEqual(Files.Order()) ||
            Files.Any(name => FileHash(Path.Combine(dir, name)) != m.Files[name]))
            throw new InvalidDataException("Incompatible/corrupt V8 archive. Rebuild for the new rules or roster.");
        return m;
    }

    // Split files prevent the solver from receiving an opponent's private prefix.
    internal static readonly string[] Files = ["private/replay.jsonl", "seat0.jsonl", "seat1.jsonl", "problems.jsonl", "library.jsonl"];
    private readonly string _dir;
    private readonly V8ArchiveManifest _meta;
    private readonly Dictionary<string, List<V8Repair>> _prior = new();
    private readonly Dictionary<string, V8Repair> _next = new();
    private int _parents, _repairs, _rebound;
    public V8RouteArchive(string dir, string prior, string rules, int rosterSeed, int perClan, string roster, string source0, string source1)
    {
        _dir = dir;
        if (Directory.Exists(dir) && Directory.EnumerateFileSystemEntries(dir).Any())
            throw new IOException("V8 archive requires a fresh directory.");
        _meta = new(Version, rules, rosterSeed, perClan, roster, 0, 0, 0, 0, source0, source1, new());
        if (prior != null)
        {
            Check(prior, rules, roster);
            foreach (var p in Rows<V8Repair>(Path.Combine(prior, "library.jsonl")))
            {
                if (!_prior.TryGetValue(p.Deck, out var list)) _prior.Add(p.Deck, list = new());
                list.Add(p);
                Remember(p);
            }
        }
        Directory.CreateDirectory(Path.Combine(dir, "private"));
        foreach (string file in Files) File.Open(Path.Combine(dir, file), FileMode.CreateNew).Dispose();
    }
    private void Append<T>(string file, T value) => File.AppendAllText(Path.Combine(_dir, file),
        JsonSerializer.Serialize(value, Json) + "\n");
    private void Remember(V8Repair p)
    {
        // No source frame addresses or training-game IDs are carried into reuse.
        string key = $"{p.Deck}:{p.Suffix.ComputeStructuralHash()}:{p.Kind}:{Hash(p.Gaps)}";
        _next[key] = p with { Parent = "", Seat = -1, MissingAt = -1, RetryAt = -1, PrepareIndex = -1, AlternativeIndex = -1 };
    }
    internal void Capture(V8ReplayTape tape, string split, int seat, ConstructedDeck own, V8RuleIndex rules,
        V8FragmentCache cache)
    {
        if (seat == 0) { Append(Files[0], tape); _parents++; }
        var frames = tape.Frames[seat].ToArray();
        var deck = Deck(own);
        Append(Files[seat + 1], new V8PrefixRecord(tape.Parent, split, seat, deck, frames));
        if (split != "train") return; // NOT EVEN a missing-condition query on held-out outcomes.
        foreach (var row in FindRepairs(tape.Parent, seat, deck, frames, rules, cache).Take(8))
        {
            Append(Files[3], row);
            _repairs++;
            if (row.RetryAt >= 0) Remember(row);
        }
    }
    internal void Finish()
    {
        foreach (var p in _next.Values.GroupBy(x => x.Deck).SelectMany(g => g.TakeLast(128)))
            Append(Files[4], p);
        Save(Path.Combine(_dir, "archive.json"), _meta with { Parents = _parents, Repaired = _repairs,
            Imported = _prior.Values.Sum(x => x.Count), Rebound = _rebound,
            Files = Files.ToDictionary(x => x, x => FileHash(Path.Combine(_dir, x))) });
    }

    // A missing matching card, missing copies, an illegal first step, or a
    // shortfall in observable payment is a query, NOT a binary negative label.
    // Later draws can choose what to investigate on train parents, but the
    // template itself comes from the static rules, never the later draw.
    internal static V8Gap[] Deficits(V8Frontier f, V8PolicyGraph g)
    {
        var cards = f.View.VisibleEntities.Where(x => x.IsSelf && x.Zone == "hand").ToList();
        var missing = new List<V8Gap>();
        int cost = 0;
        foreach (var node in g.Nodes.Where(n => n.ActionKind == PlayerActionKind.PlayCard && n.TargetCardId > 0))
        {
            for (int j = 0; j < Math.Max(1, node.LoopCount); j++)
            {
                var card = cards.FirstOrDefault(c => c.CardId == node.TargetCardId);
                if (card == null) missing.Add(new($"entity:hand:{node.TargetCardId}", 1, node.TurnOffset, false));
                else
                {
                    cards.Remove(card);
                    if (node.TurnOffset == 0) cost += card.Cost;
                }
            }
        }
        int extra = cost - f.View.OwnPp - f.View.OwnBonusPp;
        if (extra > 0) missing.Add(new("counter:pp", extra, 0, true));
        var first = g.Nodes.First(n => n.ActionKind != null);
        if (missing.Count == 0 && !f.Menu.Any(m => m.Kind == first.ActionKind.ToString().ToLowerInvariant()
            && (first.TargetCardId <= 0 || m.SubjectCardId == first.TargetCardId)))
            missing.Add(new("menu:" + first.OperatorId, 1, 0, true));
        return missing.GroupBy(x => x).Select(x => x.Key with { Count = x.Sum(t => t.Count) }).ToArray();
    }

    internal static IEnumerable<V8Repair> FindRepairs(string parent, int seat, string deck,
        V8Frontier[] frames, V8RuleIndex rules, V8FragmentCache cache)
    {
        if (frames.Length < 2) yield break;
        var seen = new HashSet<string>();
        var unresolved = new List<V8Repair>();
        var proposals = cache.Fragments.Concat(new V8ConstraintSolver(rules).BacktrackTemplates())
            .Where(x => x.Nodes.Any(n => n.ActionKind == PlayerActionKind.PlayCard))
            .OrderByDescending(x => x.DependencyDepth > 1).ToList();
        foreach (var late in frames.Skip(1).Reverse())
        {
            foreach (var g in proposals)
            {
                var gaps = Deficits(late, g);
                if (gaps.Length == 0) continue;
                var key = g.ComputeStructuralHash() + Hash(gaps);
                if (seen.Contains(key)) continue;
                var row = new V8Repair(parent, seat, late.At, -1, deck, "unknown", -1, -1, gaps, g);
                var found = Enumerable.Reverse(frames).Where(x => x.At < late.At)
                    .Select(x => Locate(row, x, rules)).FirstOrDefault(x => x != null);
                if (found == null) { if (unresolved.Count < 4) unresolved.Add(row); continue; }
                seen.Add(key);
                yield return found;
            }
        }
        foreach (var p in unresolved.Where(p => !seen.Contains(p.Suffix.ComputeStructuralHash() + Hash(p.Gaps)))) yield return p;
    }

    // Joint feasibility: each consumed copy has to be present or supplied.
    // Single-step writers are only hypotheses; cap/reaction/discount effects
    // are certified exclusively by the engine, on fresh worlds.
    internal static V8Repair Locate(V8Repair problem, V8Frontier early, V8RuleIndex rules)
    {
        var g = problem.Suffix;
        if (g.RulesHash != rules.RulesHash || early.Menu.Count < 2) return null;
        var hand = early.View.VisibleEntities.Where(e => e.IsSelf && e.Zone == "hand").ToArray();
        var need = g.Nodes.Where(n => n.ActionKind == PlayerActionKind.PlayCard && n.TargetCardId > 0)
            .GroupBy(n => n.TargetCardId).ToDictionary(x => x.Key, x => x.Sum(n => Math.Max(1, n.LoopCount)));
        if (need.Count == 0) return null;
        var count = hand.GroupBy(e => e.CardId).ToDictionary(g => g.Key, g => g.Count());
        bool Uses(V8LegalActionFeat a) => a.Kind == "playcard" && need.ContainsKey(a.SubjectCardId) ||
            hand.Any(e => need.ContainsKey(e.CardId) && a.MaterialEntityIds?.Contains(e.EntityId) == true);
        var lose = early.Menu.FirstOrDefault(Uses);
        bool shortage = problem.Gaps.Any(x => x.Resource == "counter:pp");
        foreach (var a in early.Menu.OrderBy(x => x.Kind == "endturn"))
        {
            var spent = hand.Where(x => a.Kind == "playcard" && x.EntityId == a.SubjectEntityId ||
                a.MaterialEntityIds?.Contains(x.EntityId) == true).Select(x => x.CardId).ToArray();
            var missing = need.Where(x => count.GetValueOrDefault(x.Key) - spent.Count(v => v == x.Key) < x.Value).ToArray();
            var op = rules.Operators.FirstOrDefault(o => o.ActionKind.ToString().ToLowerInvariant() == a.Kind &&
                (o.CardId > 0 ? o.CardId == a.SubjectCardId : a.SubjectCardId <= 0));
            if (op == null) continue;
            bool makes = missing.Length > 0 && missing.All(x => op.SpawnsOrTransformsCardIds.Contains(x.Key) &&
                count.GetValueOrDefault(x.Key) - spent.Count(v => v == x.Key) + 1 >= x.Value);
            if (missing.Length > 0 && !makes) continue;
            bool pay = shortage && (op.WriteChannels.Contains(V8EffectChannel.CostReduction) ||
                op.Writes.Any(t => t.Key == "pp" && t.Scope == ZoneScope.Self));
            bool preserve = lose != null && !Uses(a) && a.Kind == "endturn";
            if (!makes && !pay && !preserve) continue;
            var alternative = lose != null && lose.Index != a.Index ? lose : early.Menu.First(x => x.Index != a.Index);
            return problem with { RetryAt = early.At, PrepareIndex = a.Index, AlternativeIndex = alternative.Index,
                Kind = makes ? (Uses(a) ? "replace" : "create") : preserve ? "preserve" : "pay" };
        }
        return null;
    }

    internal static V8PolicyGraph Prepend(V8PolicyGraph suffix, PlayerAction preparation, BattleState state)
    {
        var g = suffix.CloneWithNewBindings("repair_" + suffix.ComputeStructuralHash() + "_" + preparation.Kind);
        int offset = preparation.Kind == PlayerActionKind.EndTurn ? 1 : 0;
        var first = V8ConstraintSolver.BoundAction(preparation, state, 1, 0);
        g.Nodes = g.Nodes.Select(n => n.NodeId == 0 ? n : n with {
            NodeId = n.NodeId + 1, TurnOffset = n.TurnOffset + offset, Bindings = new(),
            Guards = n.Guards.Where(x => x.CounterName != "pp").ToList()
        }).ToList();
        g.Nodes.Insert(1, first);
        g.OrderEdges = g.OrderEdges.Select(x => x with { FromNodeId = x.FromNodeId + 1, ToNodeId = x.ToNodeId + 1,
            Kind = x.FromNodeId == 0 ? (offset > 0 ? V8OrderKind.CrossTurnPreserve : V8OrderKind.SameTurn) : x.Kind }).ToList();
        g.OrderEdges.Insert(0, new() { FromNodeId = 0, ToNodeId = 1 });
        g.ObsBranches = g.ObsBranches.Select(x => x with { FromNodeId = x.FromNodeId + 1, ToNodeId = x.ToNodeId + 1 }).ToList();
        g.ObsBranches.Insert(0, new() { FromNodeId = 1, ToNodeId = 2, ObservationKind = "after_preparation" });
        g.ResourceDeps = g.ResourceDeps.Select(x => x with { ProducerNodeId = x.ProducerNodeId < 0 ? -1 : x.ProducerNodeId + 1,
            ConsumerNodeId = x.ConsumerNodeId < 0 ? -1 : x.ConsumerNodeId + 1 }).ToList();
        g.ResourceDeps.Add(new() { ResourceKey = "prefix:precondition", Role = offset > 0 ? V8ResourceRole.Preserve : V8ResourceRole.Create,
            ProducerNodeId = 1, ConsumerNodeId = 2 });
        g.RequiredPpTotal += first.EstimatedPpCost;
        g.RequiredTurns += offset;
        g.DependencyDepth++;
        return g;
    }
    internal V8BindingResult Rebind(MatchRunner runner, ConstructedDeck deck, V8RuleIndex rules, V8ConstraintSolver solver)
    {
        if (!_prior.TryGetValue(Deck(deck), out var prior)) return null;
        var legal = Arena.LegalActions(runner);
        var frame = V8ReplayTape.Frame(runner, 0, legal);
        foreach (var old in prior)
        {
            var now = Locate(old, frame, rules);
            if (now == null) continue;
            var action = legal[now.PrepareIndex];
            var repaired = Prepend(now.Suffix, action, runner.State);
            var bound = solver.BindPrepared(runner, repaired, action, true);
            if (bound == null) continue;
            _rebound++;
            return bound;
        }
        return null;
    }
}
