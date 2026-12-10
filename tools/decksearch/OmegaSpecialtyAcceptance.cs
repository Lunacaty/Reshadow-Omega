using System.Text.Json;
using ShadowverseFan.DeckSearch.Omega;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch;

internal static class OmegaSpecialtyAcceptance
{
    private const int Staff = 10113210, Rock = 10112210;
    private const int Roach = TacticalBenchmarkSuite.CardKillerRoach;
    private const int Carbuncle = TacticalBenchmarkSuite.CardCarbuncle;
    private const int Secret = TacticalBenchmarkSuite.CardMysteriesOfForest;
    private const int Fairy = TacticalBenchmarkSuite.CardFairy;
    private const int FutureCore = 90071210, PastCore = 90071220;
    private const int AttackArtifact = 90072110, Alpha = 90073110, Beta = 90073120, Gamma = 90073130;
    private const int AnalysisArtifact = 90071130, WardArtifact = 90071150;

    private sealed record Fixture(string Name, string Clan, string Opponent, int Pp, int Life, int FoeLife,
        int[] Hand, (int Attack, int Life)[] Foes, int ExpectedArtifact = 0, bool RoachBoard = false,
        bool SecondPlayer = false, bool FoeEndBurn = false);

    internal static int Run(string model, string astBank, string report, int sims, bool terminalSearch = false,
        bool historySearch = false)
    {
        if (sims <= 0) throw new ArgumentOutOfRangeException(nameof(sims), "Use a positive search budget.");
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        var pool = settings.LoadPool(gameRoot);
        using var bank = JsonDocument.Parse(File.ReadAllText(astBank));
        var vocab = bank.RootElement.GetProperty("tokenVocab").EnumerateObject()
            .ToDictionary(p => p.Name, p => p.Value.GetInt32(), StringComparer.Ordinal);
        var encoder = new OmegaEncoder(pool, vocab);
        using var network = new NativeSimdInferencer(model);
        if (encoder.NumCards != network.NumCards || bank.RootElement.GetProperty("cards").EnumerateArray()
                .Any(card => encoder.CardIdToIndex.GetValueOrDefault(card.GetProperty("cardId").GetInt32(), -1)
                             != card.GetProperty("index").GetInt32()))
            throw new InvalidDataException("The model and evaluation card pool differ.");

        int[] comboHand = [Secret, Secret, Secret, Secret, Roach, Carbuncle];
        int[] fusionHand = [FutureCore, PastCore, AnalysisArtifact, AnalysisArtifact, WardArtifact];
        var original = new Fixture("roach-20-at-7pp", "精灵", "皇家护卫", 7, 14, 20, comboHand, [(1, 1)], RoachBoard: true);
        var reachable = original with { Name = "roach-20-at-8pp", Pp = 8 };
        var extra = original with { Name = "roach-20-at-7pp-with-extra-available", SecondPlayer = true };
        Fixture[] fixtures =
        [
            new("roach-pad-before-play", "精灵", "皇家护卫", 3, 14, 4, [Secret, Secret, Secret, Secret, Roach], []),
            original,
            reachable,
            extra,
            new("artifact-finish", "超越者", "主教", 5, 14, 3, fusionHand, [], Beta),
            new("artifact-clear-board", "超越者", "梦魇", 5, 2, 20, fusionHand, [(2, 3), (2, 3), (2, 3)], Gamma),
            new("artifact-heal", "超越者", "龙族", 5, 2, 20, fusionHand, [(3, 4)], Alpha),
            new("artifact-heal-through-burn", "超越者", "超越者", 5, 2, 20, fusionHand, [(0, 4)], Alpha, FoeEndBurn: true),
        ];

        var witness = new[]
        {
            VerifyRoachLine(pool, original, 2105701),
            VerifyRoachLine(pool, reachable, 2105701),
            VerifyRoachLine(pool, extra, 2105701),
        };
        if (witness[0].Won || !witness[1].Won || !witness[2].Won)
            throw new InvalidOperationException($"OTK fixture changed: {JsonSerializer.Serialize(witness)}");
        var fusionWitness = fixtures.Where(f => f.ExpectedArtifact != 0)
            .Select(f => VerifyFusionLine(pool, f, 2105701)).ToArray();
        VerifyWardCannotStopBurn(pool, fixtures.Single(f => f.FoeEndBurn));

        var jobs = (from budget in new[] { 0, sims }
                    from fixture in fixtures
                    from seed in new[] { 2105701, 2105702, 2105703, 2105704 }
                    select (fixture, budget, seed)).ToArray();
        var rows = new object[jobs.Length];
        int cursor = -1;
        Parallel.For(0, Math.Clamp(Environment.ProcessorCount / 2, 1, 4), _ =>
        {
            var workerPool = settings.LoadPool(gameRoot);
            int next;
            while ((next = Interlocked.Increment(ref cursor)) < jobs.Length)
                rows[next] = Evaluate(workerPool, jobs[next]);
        });

        OmegaResearchRun.WriteJson(report, new
        {
            model = Path.GetFileName(model), modelSha256 = OmegaResearchRun.HashFile(model),
            astBankSha256 = OmegaResearchRun.HashFile(astBank),
            executableSha256 = OmegaResearchRun.HashFile(typeof(OmegaSpecialtyAcceptance).Assembly.Location),
            exactLethalVerifier = terminalSearch,
            searchPilot = historySearch ? "history" : "gumbel",
            treeReuseEnabled = historySearch && Environment.GetEnvironmentVariable("OMEGA_DISABLE_TREE_REUSE") != "1",
            terminalPlanReuse = Environment.GetEnvironmentVariable("OMEGA_REUSE_TERMINAL_PLAN") == "1",
            terminalResourceBeam = Environment.GetEnvironmentVariable("OMEGA_TERMINAL_RESOURCE_BEAM") == "1",
            witness, fusionWitness, rows,
        });
        return 0;

        object Evaluate(CardPoolRuntime workerPool, (Fixture fixture, int budget, int seed) job)
        {
            var (fixture, budget, seed) = job;
            var (state, runner, deck) = Setup(workerPool, fixture, seed);
            var history = historySearch && budget > 0
                ? new OmegaHistoryPilot(encoder, network, simulationBudget: budget, leafBatchSize: 4, maxSearchDepth: 16,
                    maxSearchTurns: 1, useGumbelNoise: false, pool: workerPool,
                    exactLethalNodeLimit: terminalSearch ? 8192 : 0)
                : null;
            ITacticalAgent pilot = history != null ? history
                : new GumbelSearchPilot(workerPool, encoder, network, deck, simulationBudget: budget,
                    enableExactLethalVerifier: budget > 0 && terminalSearch, searchChoiceBranches: budget > 0);
            var tracker = new PublicHandTracker(0);
            tracker.RecordPostMulliganHand(state);
            var trace = new List<object>();
            int? firstRoachCombo = null;
            int reusedRoots = 0;
            for (int step = 0; step < 35 && runner.Phase == MatchPhase.Playing && runner.ActivePlayer == 0; step++)
            {
                if (runner.PendingChoice is { } prompt)
                {
                    int[] answer = pilot.AnswerPendingChoice(runner, prompt, tracker);
                    trace.Add(new { choice = prompt.Kind.ToString(), answer });
                    if (!runner.SubmitChoice(prompt.ChoiceId, answer))
                        throw new InvalidOperationException($"Rejected model choice in {fixture.Name}.");
                    continue;
                }
                var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                int picked = pilot.ChooseActionIndex(runner, actions, Seeds.Combine(seed, step), tracker);
                if (history?.LastRootReused == true) reusedRoots++;
                if ((uint)picked >= actions.Count) throw new InvalidOperationException($"Invalid action index in {fixture.Name}.");
                var action = actions[picked];
                int combo = Counter(state, "combo");
                int? card = action.Subject?.Def?.CardId;
                var materials = action.Materials?.Select(e => e.Def.CardId).ToArray();
                if (action.Kind == PlayerActionKind.PlayCard && card == Roach) firstRoachCombo ??= combo;
                if (!runner.Execute(action)) throw new InvalidOperationException($"Rejected model action in {fixture.Name}.");
                trace.Add(new
                {
                    action = action.Kind.ToString(), card, materials, combo,
                    transformedInto = action.Kind == PlayerActionKind.FuseCards ? action.Subject?.Def?.CardId : null,
                    pp = Counter(state, "pp"), foeHp = state.Players[1].Leader.Life,
                });
                if (action.Kind == PlayerActionKind.EndTurn) break;
            }
            int ownHp = state.Players[0].Leader.Life, foeHp = state.Players[1].Leader.Life;
            int foeBoard = state.Players[1].Board.Count;
            bool hasArtifact = state.Players[0].Board.Any(e => e.Def.CardId == fixture.ExpectedArtifact);
            bool passed = fixture.ExpectedArtifact switch
            {
                Alpha => hasArtifact && ownHp == fixture.Life + 3,
                Beta => hasArtifact && runner.Winner() == 0,
                Gamma => hasArtifact && foeBoard == 0,
                _ => runner.Winner() == 0,
            };
            int? ownHpAfterBurn = fixture.FoeEndBurn ? PlayFoeEndTurn(runner) : null;
            if (ownHpAfterBurn is int afterBurn) passed &= afterBurn > 0;
            Console.WriteLine($"[Specialty] {fixture.Name} seed={seed} sims={budget} {(passed ? "PASS" : "FAIL")} hp={ownHp}/{foeHp} board={foeBoard} firstRoachCombo={firstRoachCombo}");
            return new { fixture = fixture.Name, seed, budget, passed, firstRoachCombo, ownHp, foeHp, foeBoard, ownHpAfterBurn, reusedRoots, trace };
        }
    }

    private static (BattleState State, MatchRunner Runner, ConstructedDeck Deck) Setup(CardPoolRuntime pool, Fixture f, int seed)
    {
        var result = TacticalBenchmarkSuite.CreateScenario(pool, pool.ToCardPoolView(), f.Clan, f.Opponent,
            turn: 8, pp: f.Pp, maxPp: f.Pp, ownLife: f.Life, foeLife: f.FoeLife,
            ep: 0, sep: f.RoachBoard ? 1 : 0, firstPlayer: f.SecondPlayer ? 1 : 0, seed: seed);
        var (state, _, _) = result;
        foreach (int id in f.Hand) state.CreateEntity(id, ZoneRef.Hand, 0);
        foreach (var (attack, life) in f.Foes)
        {
            int card = f.FoeEndBurn ? Beta : TacticalBenchmarkSuite.CardGoliath;
            var follower = state.CreateEntity(card, ZoneRef.Board, 1, attack, life);
            follower.EnteredTurn = 0;
            if (f.FoeEndBurn) follower.Keywords.Add(state.Schema.Keyword("barrier"));
        }
        if (f.RoachBoard)
        {
            state.CreateEntity(Staff, ZoneRef.Board, 0);
            state.CreateEntity(Rock, ZoneRef.Board, 0);
        }
        return result;
    }

    private sealed record RoachWitness(string Fixture, int PpAfterSuperEvolve, int FoeHp, bool Won);

    private static RoachWitness VerifyRoachLine(CardPoolRuntime pool, Fixture fixture, int seed)
    {
        var (state, runner, _) = Setup(pool, fixture, seed);
        void Act(PlayerActionKind kind, int card, int? returnCard = null, RuntimeEntity attackTarget = null)
        {
            var action = runner.GetLegalActions().FirstOrDefault(a => a.Kind == kind && a.Subject?.Def?.CardId == card
                && (kind != PlayerActionKind.Attack || a.Target == attackTarget));
            if (action == null || !runner.Execute(action))
                throw new InvalidOperationException($"{fixture.Name}: expected {kind} {card} at {Counter(state, "pp")} PP.");
            if (returnCard is int target)
            {
                if (runner.PendingChoice is { } prompt)
                {
                    int entity = prompt.Candidates.First(id => state.Players[0].Board.Any(e => e.EntityId == id && e.Def.CardId == target));
                    if (!runner.SubmitChoice(prompt.ChoiceId, [entity]))
                        throw new InvalidOperationException($"{fixture.Name}: could not return {target}.");
                }
                else if (!state.Players[0].Hand.Any(e => e.Def.CardId == target))
                    throw new InvalidOperationException($"{fixture.Name}: {target} did not return to hand.");
            }
        }

        for (int i = 0; i < 4; i++) Act(PlayerActionKind.PlayCard, Secret);
        Act(PlayerActionKind.PlayCard, Carbuncle, Rock);
        Act(PlayerActionKind.PlayCard, Rock);
        Act(PlayerActionKind.PlayCard, Secret);
        Act(PlayerActionKind.PlayCard, Fairy);
        Act(PlayerActionKind.SuperEvolve, Carbuncle);
        int pp = Counter(state, "pp");
        Act(PlayerActionKind.Attack, Carbuncle, attackTarget: state.Players[1].Board.Single());
        Act(PlayerActionKind.PlayCard, Roach);
        Act(PlayerActionKind.Attack, Roach, attackTarget: state.Players[1].Leader);
        Act(PlayerActionKind.EngageAmulet, Staff, Roach);
        if (fixture.SecondPlayer && !runner.UseExtraPp())
            throw new InvalidOperationException($"{fixture.Name}: expected Extra PP before paying for the second Roach.");
        if (runner.GetLegalActions().Any(a => a.Kind == PlayerActionKind.PlayCard && a.Subject?.Def?.CardId == Roach))
        {
            Act(PlayerActionKind.PlayCard, Roach);
            Act(PlayerActionKind.Attack, Roach, attackTarget: state.Players[1].Leader);
        }
        return new(fixture.Name, pp, state.Players[1].Leader.Life, runner.Winner() == 0);
    }

    private static object VerifyFusionLine(CardPoolRuntime pool, Fixture fixture, int seed)
    {
        var (state, runner, _) = Setup(pool, fixture, seed);
        int[] materials = fixture.ExpectedArtifact switch
        {
            Alpha => [AnalysisArtifact],
            Beta => [AnalysisArtifact, AnalysisArtifact],
            _ => [WardArtifact],
        };
        Execute(PlayerActionKind.FuseCards, FutureCore, [PastCore]);
        Execute(PlayerActionKind.FuseCards, AttackArtifact, materials);
        Execute(PlayerActionKind.PlayCard, fixture.ExpectedArtifact, []);
        Execute(PlayerActionKind.EndTurn, null, []);
        int ownHp = state.Players[0].Leader.Life, foeHp = state.Players[1].Leader.Life;
        int foeBoard = state.Players[1].Board.Count;
        bool passed = fixture.ExpectedArtifact switch
        {
            Alpha => ownHp == fixture.Life + 3,
            Beta => runner.Winner() == 0,
            _ => foeBoard == 0,
        };
        int? ownHpAfterBurn = fixture.FoeEndBurn ? PlayFoeEndTurn(runner) : null;
        if (ownHpAfterBurn is int afterBurn) passed &= afterBurn > 0;
        if (!passed) throw new InvalidOperationException($"Fusion fixture did not resolve: {fixture.Name}.");
        return new { fixture = fixture.Name, materials, ownHp, foeHp, foeBoard, ownHpAfterBurn };

        void Execute(PlayerActionKind kind, int? host, int[] requiredMaterials)
        {
            var action = Arena.SmartLegalActions(runner, capForFixedPolicy: false).FirstOrDefault(a =>
                a.Kind == kind && a.Subject?.Def?.CardId == host &&
                (a.Materials?.Select(e => e.Def.CardId).Order() ?? Enumerable.Empty<int>()).SequenceEqual(requiredMaterials));
            if (action == null || !runner.Execute(action))
                throw new InvalidOperationException($"{fixture.Name}: {kind} {host} with [{string.Join(", ", requiredMaterials)}] was unavailable.");
        }
    }

    private static void VerifyWardCannotStopBurn(CardPoolRuntime pool, Fixture fixture)
    {
        var (_, runner, _) = Setup(pool, fixture, 2105701);
        var ward = runner.GetLegalActions().Single(a => a.Kind == PlayerActionKind.PlayCard
            && a.Subject?.Def?.CardId == WardArtifact);
        if (!runner.Execute(ward) || !runner.Execute(runner.GetLegalActions().Single(a => a.Kind == PlayerActionKind.EndTurn))
            || PlayFoeEndTurn(runner) > 0 || runner.Winner() != 1)
            throw new InvalidOperationException("Ward must not block the burn in the healing diagnostic.");
    }

    private static int PlayFoeEndTurn(MatchRunner runner)
    {
        if (runner.Phase == MatchPhase.Playing && runner.ActivePlayer == 1 && runner.PendingChoice == null)
        {
            var end = runner.GetLegalActions().Single(a => a.Kind == PlayerActionKind.EndTurn);
            if (!runner.Execute(end)) throw new InvalidOperationException("Opponent End Turn was rejected.");
        }
        return runner.State.Players[0].Leader.Life;
    }

    private static int Counter(BattleState state, string key) => state.ReadCounter(0, state.Schema.Counter(key));
}
