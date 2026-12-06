using System.Text.Json;
using System.Collections.Immutable;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

internal static class OmegaContractChecks
{
    private static void CheckEngineReplay(string root, ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool,
        IReadOnlyList<Candidate> decks)
    {
        string directory = Path.Combine(root, ".omega-work", "contract-replay-" + Guid.NewGuid().ToString("N"));
        try
        {
            var trace = new OmegaReplayTrace();
            var a = decks[0];
            // Initial list order affects the seeded shuffle even when the
            // multiset is identical. Replay must preserve the actual list.
            a = a with { Deck = new ShadowverseFan.KernelV3.Packs.ConstructedDeck
            {
                DeckId = a.Deck.DeckId, Name = a.Deck.Name, PoolId = a.Deck.PoolId, LeaderClan = a.Deck.LeaderClan,
                Cards = a.Deck.Cards.AsEnumerable().Reverse().ToList(), ChosenExtraClans = a.Deck.ChosenExtraClans.ToList()
            } };
            var b = decks[3];
            var (_, winner) = OmegaTrainingPipeline.PlayAndRecordMatch(pool, pool.ToCardPoolView(), null, a, b,
                new LegacyPilotAdapter(new Pilot(a.Ai, 77)), new LegacyPilotAdapter(new Pilot(b.Ai, 77)),
                20261203, 1, replayTrace: trace);
            Require(OmegaEvaluationProtocol.IsValid(winner), "engine replay fixture reaches a terminal outcome");
            var reference = trace.Save(directory, "fixture", OmegaReplayTrace.Rules(pool), a, b, 20261203, 1, 900, winner);
            string path = Path.Combine(directory, reference.File);
            Require(OmegaReplayTrace.Verify(path, pool) == winner, "recorded moves reproduce the terminal game without policy inference");
            string shared = Path.Combine(directory, "shared-reference");
            var imported = OmegaReplayTrace.Import(directory, shared, reference);
            using (var journal = new OmegaDuelJournal(shared, "shared-reference-fixture", gamesPerBlock: 2))
            {
                int reversed = winner is 0 or 1 ? 1 - winner : winner;
                var fixture = new OmegaScheduleBlock(0, 20261203, a.Key, b.Key, a.Deck.LeaderClan, b.Deck.LeaderClan);
                journal.Commit(new(0, fixture.Seed, a.Key, b.Key, fixture.ClanA, fixture.ClanB,
                    [winner, reversed], 0, [imported, imported with { ScorePlayer = 1 }]));
                Require(journal.Restore(fixture) != null, "shared reference results retain their raw replay and scoring perspective");
                File.AppendAllText(Path.Combine(shared, imported.File), "corrupt");
                bool badReferenceRejected = false;
                try { journal.Restore(fixture); }
                catch (InvalidDataException) { badReferenceRejected = true; }
                Require(badReferenceRejected, "a corrupt shared control cannot be reused as new evidence");
            }
            var recorded = JsonSerializer.Deserialize<OmegaReplayFile>(File.ReadAllText(path), SearchSettings.JsonOptions);
            var corrupt = recorded.Events.ToArray();
            corrupt[0] = corrupt[0] with { Context = "incorrect-decision-context" };
            OmegaResearchRun.WriteJson(path, recorded with { Events = corrupt });
            bool rejected = false;
            try { OmegaReplayTrace.Verify(path, pool); }
            catch (InvalidDataException) { rejected = true; }
            Require(rejected, "a divergent replay context is rejected before it can certify a result");
        }
        finally { if (Directory.Exists(directory)) Directory.Delete(directory, true); }
    }

    private static void CheckEmergentEcologyDoc255()
    {
        // 1. Empirical Bayes shrinkage & special-win burst handling
        var acc = new OmegaEcologyLab.DeckBehaviorAccumulator();
        var (p0, b0, s0, _) = acc.GetEstimate();
        Require(s0 == 0 && Math.Abs(p0 - 0.5) < 1e-9 && Math.Abs(b0 - 0.5) < 1e-9, "empty behavior accumulator returns prior 0.5");
        for (int i = 0; i < 4; i++) acc.RecordGame(true, new OmegaMatchBehavior(Turns: 4, LethalTurnDamage: 20, SpecialWin: false));
        var (p1, b1, s1, avg1) = acc.GetEstimate();
        Require(s1 == 4 && Math.Abs(avg1 - 4.0) < 1e-9, "behavior accumulator tracks win turns");
        Require(Math.Abs(p1 - 0.25) < 1e-6 && Math.Abs(b1 - 0.75) < 1e-6, "empirical bayes shrinkage (m=4, b0=0.5) matches formula");

        // 2. Natural emergent archiving: same-niche replacement, new-archetype weakest replacement, and clone rejection
        Candidate MakeCand(string key, int baseCardId, int shift = 0)
        {
            var cards = new List<(int cardId, int count)>();
            for (int k = 0; k < 13; k++) cards.Add((baseCardId + k + shift, 3));
            cards.Add((baseCardId + 13 + shift, 1));
            var deck = new ShadowverseFan.KernelV3.Packs.ConstructedDeck { LeaderClan = "精灵", Cards = cards };
            return new Candidate(new AiSettings { Id = "elf", LeaderClan = "精灵" }, deck, null, key);
        }

        var e0 = MakeCand("e0", 100);
        var e1 = MakeCand("e1", 200);
        var e2 = MakeCand("e2", 300);
        var e3 = MakeCand("e3", 400);
        var panelA = MakeCand("pA", 900);
        var panelB = MakeCand("pB", 950);
        var elites = new List<ArchetypeSlot>
        {
            new(0, "elf·席位1", "精灵", "待测#1", 0.5, 0.5, e0),
            new(1, "elf·席位2", "精灵", "待测#2", 0.5, 0.5, e1),
            new(2, "elf·席位3", "精灵", "待测#3", 0.5, 0.5, e2),
            new(3, "elf·席位4", "精灵", "待测#4", 0.5, 0.5, e3),
        };
        var panel = new List<ArchetypeSlot>
        {
            new(0, "pA", "龙族", "pA", 0.5, 0.5, panelA),
            new(1, "pB", "巫师", "pB", 0.5, 0.5, panelB),
        };
        var eq = new EcologyEquilibrium(0.72, 0.04, 0,
            new Dictionary<string, double> { ["精灵"] = 1.0 },
            new Dictionary<string, double> { ["elf·席位1"] = 0.25, ["elf·席位2"] = 0.25, ["elf·席位3"] = 0.25, ["elf·席位4"] = 0.25, ["pA"] = 0.5, ["pB"] = 0.5 },
            new Dictionary<string, double>(), new HodgeMetrics(1, 0, new Dictionary<string, double>()));
        var cache = new System.Collections.Concurrent.ConcurrentDictionary<(string A, string B), List<double>>();
        void SetScore(Candidate a, Candidate b, double score)
        {
            bool flip = string.CompareOrdinal(a.Key, b.Key) > 0;
            cache[flip ? (b.Key, a.Key) : (a.Key, b.Key)] = [flip ? 1.0 - score : score];
        }
        SetScore(e0, panelA, 0.60); SetScore(e0, panelB, 0.60); // 0.60
        SetScore(e1, panelA, 0.50); SetScore(e1, panelB, 0.50); // 0.50
        SetScore(e2, panelA, 0.45); SetScore(e2, panelB, 0.45); // 0.45
        SetScore(e3, panelA, 0.30); SetScore(e3, panelB, 0.30); // 0.30 (weakest)

        var beh = new System.Collections.Concurrent.ConcurrentDictionary<string, OmegaEcologyLab.DeckBehaviorAccumulator>(StringComparer.Ordinal);
        // Same-niche upgrade for e0 (L1 = 6 < 12) should replace e0, NOT e3
        var upgradeE0 = MakeCand("up0", 100, shift: 1);
        SetScore(upgradeE0, panelA, 0.70); SetScore(upgradeE0, panelB, 0.70);
        // Distinct new archetype (L1 = 80 >= 12, high score, different matchup profile) should replace weakest slot e3
        var newArch = MakeCand("newA", 600);
        SetScore(newArch, panelA, 0.95); SetScore(newArch, panelB, 0.25); // mean 0.60 > e3 (0.30), far L2
        OmegaEcologyLab.ApplyEmergentGroupArchiving(elites, 0, [upgradeE0, newArch], panel, eq, cache, beh);
        Require(elites[0].Candidate.Key == "up0", "same-niche stronger candidate replaces its nearest incumbent");
        Require(elites[3].Candidate.Key == "newA", "distinct new archetype replaces weakest slot");
        Require(elites[1].Candidate.Key == "e1" && elites[2].Candidate.Key == "e2", "other slots remain intact");
    }

    public static int Run()
    {
        CheckEmergentEcologyDoc255();
        using (var gradientAudit = JsonDocument.Parse("""
            {"gradientIsolationProtocol":"heldout-candidate-gradient-v1","gradientIsolationStatus":"passed","heldOutCardIds":[1,2]}
            """))
        using (var legacyAudit = JsonDocument.Parse("""
            {"gradientIsolationStatus":"failed","heldOutCardIds":[1,2]}
            """))
        {
            Require(OmegaExposureAudit.GradientIsolationComplete(gradientAudit.RootElement, new HashSet<int> { 2, 1 }) &&
                !OmegaExposureAudit.GradientIsolationComplete(gradientAudit.RootElement, new HashSet<int> { 1 }) &&
                !OmegaExposureAudit.GradientIsolationComplete(legacyAudit.RootElement, new HashSet<int> { 1, 2 }),
                "strict unseen-card claims require verified candidate-gradient isolation for the exact card set");
        }
        CheckParticleHistory();
        CheckHistoricalLikelihoodBatches();
        CheckResourceReferences();
        CheckAuraQueryContexts();
        CheckSnapshotCollections();
        using (var coreAudit = JsonDocument.Parse("""
            {"coreIsolationStatus":"passed","heldOutCoreCombinations":[[2,1]],
             "heldOutCoreExposures":[{"coreCardIds":[1,2],"rows":0,"episodes":0}]}
            """))
        using (var missingCore = JsonDocument.Parse("""
            {"coreIsolationStatus":"passed","heldOutCoreCombinations":[[1,2]],"heldOutCoreExposures":[]}
            """))
        {
            Require(OmegaExposureAudit.CoreIsolationComplete(coreAudit.RootElement, [[1, 2]]) &&
                !OmegaExposureAudit.CoreIsolationComplete(coreAudit.RootElement, [[1, 3]]) &&
                !OmegaExposureAudit.CoreIsolationComplete(missingCore.RootElement, [[1, 2]]),
                "mechanism isolation requires actual zero-exposure measurements for the exact held-out combinations");
        }
        using (var exposure = JsonDocument.Parse(JsonSerializer.Serialize(new { protocol = "omega-training-exposure-audit-v1",
            status = "passed", candidateSha256 = "candidate", checkpointSha256 = "checkpoint", trainingRosterSha256 = "roster",
            vocabularySha256 = "vocabulary",
            trajectories = new { bc = "frozen" }, learnerLineage = new { stage4 = "completed" } })))
        {
            Require(OmegaExposureAudit.IsComplete(exposure.RootElement, "candidate", "checkpoint", "roster", "vocabulary") &&
                !OmegaExposureAudit.IsComplete(exposure.RootElement, "other", "checkpoint", "roster", "vocabulary") &&
                !OmegaExposureAudit.IsComplete(exposure.RootElement, "candidate", "other", "roster", "vocabulary") &&
                !OmegaExposureAudit.IsComplete(exposure.RootElement, "candidate", "checkpoint", "roster", "other"),
                "unseen-card evidence belongs to the exact candidate, checkpoint, and full training lineage");
        }
        var damage = new DealDamageNode { Target = TargetSpec.OpponentLeader, Amount = NumExpr.Const(1) };
        var heal = new RestoreLifeNode { Target = TargetSpec.SelfLeader, Amount = NumExpr.Const(2) };
        var a = Rules(1, damage, heal);
        var b = Rules(2, heal, damage);
        var same = Rules(3, damage, heal);
        Require(a != b && a == same, "ordered AST distinguishes branch roles without the outer card ID");

        string root = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(root);
        var pool = settings.LoadPool(root);
        OmegaTrainingPipeline.RequireStandardSubset(pool);
        bool expandedPoolRejected = false;
        try
        {
            OmegaTrainingPipeline.RequireStandardSubset(new ShadowverseFan.KernelV3.Packs.CardPoolRuntime
            {
                EnabledPackIds = new HashSet<string> { "基本卡", "传说揭幕", "无限进化" }
            });
        }
        catch (InvalidOperationException) { expandedPoolRejected = true; }
        Require(expandedPoolRejected, "formal ecology rejects an expanded pack set");
        CheckAdaptiveAllocation();
        var view = pool.ToCardPoolView();
        var encoder = new OmegaEncoder(pool);
        var (_, test) = OmegaTrainingPipeline.BuildDisjointTrainAndHoldoutDecks(pool, view, settings, encoder);
        CheckEngineReplay(root, pool, test);
        var identityDeck = test[0].Deck;
        var reorderedDeck = new ShadowverseFan.KernelV3.Packs.ConstructedDeck
        {
            PoolId = identityDeck.PoolId, LeaderClan = identityDeck.LeaderClan,
            ChosenExtraClans = identityDeck.ChosenExtraClans.ToList(), Cards = identityDeck.Cards.AsEnumerable().Reverse().ToList(),
            DeckId = "different-storage-id", Name = "renamed"
        };
        var anotherClan = new ShadowverseFan.KernelV3.Packs.ConstructedDeck
        {
            PoolId = identityDeck.PoolId, LeaderClan = identityDeck.LeaderClan == "精灵" ? "龙族" : "精灵",
            Cards = identityDeck.Cards.ToList()
        };
        Require(OmegaEvidence.DeckKey(identityDeck) == OmegaEvidence.DeckKey(reorderedDeck) &&
            OmegaEvidence.DeckKey(identityDeck) != OmegaEvidence.DeckKey(anotherClan),
            "deck identity is stable under storage metadata and card order, and distinguishes leader clans");
        var schedule = OmegaEvaluationProtocol.BuildSchedule(test, 56, 0, 1128);
        Require(schedule.SequenceEqual(OmegaEvaluationProtocol.BuildSchedule(test.AsEnumerable().Reverse().ToArray(), 56, 0, 1128)),
            "schedule is independent of roster input order");
        Require(schedule.GroupBy(b => (b.ClanA, b.ClanB)).Count() == 28
            && schedule.GroupBy(b => (b.ClanA, b.ClanB)).All(g => g.Count() == 2), "56 blocks cover 28 strata twice");
        Require(schedule[13] == OmegaEvaluationProtocol.BuildSchedule(test, 1, 13, 1128)[0],
            "standalone block matches the full schedule");
        var scores = schedule.Select(b => new OmegaDuelBlock(b.Index, b.Seed, b.DeckA, b.DeckB, b.ClanA, b.ClanB,
            [0, 1, 0, 1], 0)).ToArray();
        CheckDuelRecovery(root, schedule[0], scores[0]);
        CheckGatePersistence(root, pool, test);
        CheckEcologyPairPersistence(root, pool, new OmegaEncoder(pool), test);
        var outcomeReview = new TacticalReview("terminal-outcome-v1", new string('A', 64), new string('B', 64),
            ["P07"], TacticalBenchmarkSuite.TerminalCaseIds.ToDictionary(id => id,
                id => new TacticalCertificate(id == "P09" ? 1 : 0, id == "P09" ? 1 : 0, ["executed-action"])));
        Require(OmegaEvaluationProtocol.TacticsGate(outcomeReview).Passed,
            "a conditional legacy mismatch does not veto terminal wins");
        outcomeReview.TerminalCases["P08"] = new(0, -1, ["executed-action"]);
        Require(!OmegaEvaluationProtocol.TacticsGate(outcomeReview).Passed &&
            !OmegaEvaluationProtocol.TacticsGate(outcomeReview with { Protocol = "unknown" }).Passed,
            "missing terminal win and unknown tactical protocols fail");
        var (interval, strata, full) = OmegaEvaluationProtocol.Summarize(scores, 28);
        Require(full && interval.Mean == 0.5, "stratified mirror score");
        var mirror = new AblationMatchupSummary("a", "b", 224, 112, 0, 112, interval, 224, 0, scores, strata, full,
            OmegaEvaluationProtocol.ConfidenceMethod);
        Require(OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Teacher, mirror).Status == "insufficient-precision"
            && OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Teacher,
                mirror with { Interval = interval with { Mean = 0.90, Low95 = 0.89 } }).Status == "invalid-run",
            "new gates audit the interval against raw stratified blocks");
        var wide = new AblationMatchupSummary("a", "b", 224, 180, 0, 44,
            new(56, 0.80, 0, 0.50, 0.90), 224);
        Require(OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.FinalPolicy, wide).Status == "insufficient-precision"
            && OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.FinalPolicy, wide with { InvalidGames = 1 }).Status == "invalid-run"
            && OmegaEvaluationProtocol.BeliefGate(default).Status == "missing-evidence",
            "wide intervals, invalid runs and missing metrics have distinct gate statuses");
        var state = pool.CreateBattleState(1128, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        runner.StartWithProfiles(0, test[0].Deck, test[0].Profile, test[3].Deck, test[3].Profile);
        var tracker = new PublicHandTracker(0);
        tracker.RecordPreMulliganHand(state);
        runner.ConfirmMulligan();
        tracker.RecordPostMulliganHand(state);
        state.WriteCounter(0, state.Schema.Counter("pp"), 10);
        state.WriteCounter(0, state.Schema.Counter("max_pp"), 10);
        var actions = Arena.SmartLegalActions(runner);
        CheckCatalogIsolation(state, pool.AllCards.Values.First());
        CheckPublicSv2Features(encoder, state, pool.AllCards.Values.First(card => card.Kind == CardKind.Follower));
        Require(actions.Count > 1, "fixture offers decisions");
        var profiles = encoder.SemanticProfiles.ToDictionary();
        BootstrapBeamTeacher NewTeacher() => new(pool, test[0].Deck, profiles,
            beamWidth: 3, maxDepth: 2, bridgeTopK: 0, determinizations: 1);
        int baselineDecision = NewTeacher().ChooseActionIndex(runner, actions, 404, tracker);
        var encodedFixture = encoder.EncodeMainPhase(runner, actions, 0, tracker);
        CheckBatchBroker(encodedFixture, encoder.NumCards);
        CheckAsyncSearch(pool, encoder, test[0].Deck, runner, actions);
        CheckAsyncDagger(pool, encoder, test[0].Deck, runner, actions);
        CheckWorldProvider(pool, encoder, test);
        CheckSafetyProof(runner, pool);
        CheckV2Upgrades(pool, encoder, test[0].Deck, runner, actions);
        var targets = new float[encodedFixture.ActionCount];
        targets[baselineDecision] = 1;
        var (hiddenBag, hiddenSlots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, 0, encoder, encodedFixture);
        CheckInterruptedCapture(root, encoder.NumCards, new TrajectoryStepRecord(0, 1, 1, 1, 0,
            encodedFixture, targets, hiddenBag, hiddenSlots, Source: LabelSource.Dagger));
        var obs = JsonSerializer.Serialize(encoder.EncodeMainPhase(runner, actions, 0, tracker));
        var publicPrior = Array.Empty<(CardDef, double)>();
        var beforeClone = state.CloneDeterminized(0, 1129, publicPrior);
        var before = Fingerprint(beforeClone.Players[1].Hand, beforeClone.Players[1].Deck);
        var enemy = state.Players[1];
        var original = Fingerprint(enemy.Hand, enemy.Deck);
        CardDef alternative = pool.AllCards.Values.First(c => !c.IsToken && c.Kind == CardKind.Spell);
        var roster = new OpponentRosterBelief(test);
        var slots = tracker.SnapshotHandViews(state);
        var hypotheses = roster.Condition(test[3].Deck.LeaderClan, new Dictionary<int, int>(), enemy.Deck.Count + slots.Length);
        var particleBefore = roster.ConditionParticles(test[3].Deck.LeaderClan, tracker.BeliefHistory, 32, 9471, []);
        Require(particleBefore.Filter != null && particleBefore.Filter.Worlds.All(w =>
            w.World.Hand.Count == slots.Length && w.World.DeckCount == enemy.Deck.Count), "public initialization produces executable particle worlds");
        string historyBefore = tracker.BeliefHistory.Digest;
        string particleSnapshot = JsonSerializer.Serialize(particleBefore.Filter.Worlds.Select(w => new { w.World.Key, w.Weight }));
        Require(hypotheses.Length > 0, "roster has a complete hypothesis");
        var explicitWorld = OpponentRosterBelief.Sample(hypotheses, slots.Length, 1129, slots, state.CardDefOf);
        string explicitExpected = string.Join(",", explicitWorld.Hand.Select(h => h.Card.CardId)) + "|" +
            string.Join(",", explicitWorld.Deck.Select(c => c.CardId));
        foreach (var entity in enemy.Hand.Concat(enemy.Deck).Where(e => !e.IsRevealed))
            entity.Def = entity.OriginalDef = alternative;
        Require(original != Fingerprint(enemy.Hand, enemy.Deck), "fixture really changes hidden truth");
        var afterClone = state.CloneDeterminized(0, 1129, publicPrior);
        var exact = state.CloneExplicitHiddenWorld(0, 1129, explicitWorld);
        Require(Fingerprint(exact.Players[1].Hand, exact.Players[1].Deck) == explicitExpected,
            "explicit world is installed in its original order without drawing from hidden truth");
        Require(before == Fingerprint(afterClone.Players[1].Hand, afterClone.Players[1].Deck),
            "public prior is invariant to changed hidden truth");
        Require(obs == JsonSerializer.Serialize(encoder.EncodeMainPhase(runner, actions, 0, tracker)),
            "visible encoding is invariant to changed hidden truth");
        var particleAfter = roster.ConditionParticles(test[3].Deck.LeaderClan, tracker.BeliefHistory, 32, 9471, []);
        Require(historyBefore == tracker.BeliefHistory.Digest && particleSnapshot == JsonSerializer.Serialize(
            particleAfter.Filter.Worlds.Select(w => new { w.World.Key, w.Weight })), "public history and complete posterior ignore altered hidden truth");
        state.EventLog.Clear();
        tracker.ResetEventCursor();
        tracker.Sync(state);
        Require(historyBefore == tracker.BeliefHistory.Digest && tracker.CloneForRollout().BeliefHistory.Digest == historyBefore,
            "event-log trimming and branch cloning preserve the public observation sequence");
        Require(baselineDecision == NewTeacher().ChooseActionIndex(runner, actions, 404, tracker),
            "fair teacher is invariant to changed hidden truth");

        // V3.2 架构契约自检：64 实体槽位（含 ExArea + 8 槽公开动作历史 Token）、40 维特征、中盘池手牌-追踪器一致性、OTRAJ005、公开哈希敌方资源差分
        Require(OmegaEncoder.MaxEntityTokens == 64 && OmegaEncoder.EntityFeatureDim == 56 && OmegaEncoder.ActionFeatureDim == 28,
            "V3.2 encoder constants locked at 64 entity tokens and 40 entity features");
        {
            ulong h1 = OmegaHistoryPilot.ComputePublicStateHash(state, viewer: 0);
            var cloneDiff = state.CloneFastExact(909);
            var ppCounter = cloneDiff.Schema.Counter("pp");
            cloneDiff.WriteCounter(1, ppCounter, cloneDiff.ReadCounter(1, ppCounter) + 3);
            ulong h2 = OmegaHistoryPilot.ComputePublicStateHash(cloneDiff, viewer: 0);
            Require(h1 != h2, "ComputePublicStateHash must distinguish opponent resource changes");
        }
        {
            var cpPool = new OmegaCloseStatePool(capacity: 8, minTurn: 1, maxTurn: 20, minWinScore: 0.0f, maxWinScore: 1.0f);
            var t0 = new PublicHandTracker(0);
            var t1 = new PublicHandTracker(1);
            t0.RecordPostMulliganHand(state);
            t1.RecordPostMulliganHand(state);
            var h0Before = state.Players[0].Hand.Select(x => x.Def?.CardId ?? 0).ToArray();
            var h1Before = state.Players[1].Hand.Select(x => x.Def?.CardId ?? 0).ToArray();
            cpPool.TryCapture(runner, viewer: 0, winScore: 0.5f, captureSeed: 777, t0, t1);
            Require(cpPool.Count == 1, "OmegaCloseStatePool captures snapshot");
            Require(cpPool.TrySampleResumedRunner(888, out var resumedRunner, out var resSnap),
                "OmegaCloseStatePool resumes captured snapshot");
            var h0After = resumedRunner.State.Players[0].Hand.Select(x => x.Def?.CardId ?? 0).ToArray();
            var h1After = resumedRunner.State.Players[1].Hand.Select(x => x.Def?.CardId ?? 0).ToArray();
            Require(h0Before.SequenceEqual(h0After) && h1Before.SequenceEqual(h1After),
                "OmegaCloseStatePool preserves both players' exact hands while shuffling only decks");
            Require(resSnap.Tracker0 != null && resSnap.Tracker1 != null,
                "OmegaCloseStatePool preserves both PublicHandTrackers");
        }
        {
            string tmpOtraj = Path.Combine(root, ".omega-work", $"omega_contract_v6_{Guid.NewGuid():N}.otraj6");
            try
            {
                var enc = new OmegaEncoder(pool);
                var v3Obs = enc.EncodeMainPhase(runner, actions, runner.ActivePlayer, tracker);
                var rec = new OnPolicyStepRecord(
                    EpisodeId: 1, Player: (byte)runner.ActivePlayer, TurnNumber: 1, PhaseFlag: 0,
                    IsOnline: true, OutcomeValid: true, WdlLabel: 2, ChosenLocal: 0,
                    OldLogp: -0.5f, OldV: 0.5f, TerminalReward: 1f,
                    AuxTargets: new float[4], Obs: v3Obs, TrueOpponentHiddenBag: new byte[enc.NumCards],
                    AuxValidMask: 0b1111, StepIndex: 0, DecisionId: 1, PageIndex: 0, PageCount: 1);
                OnPolicyTrajectorySerializer.WriteFile(tmpOtraj, enc.NumCards, new[] { rec }, "contractfp", 1.0f, 12345);
                byte[] bytes = File.ReadAllBytes(tmpOtraj);
                int rowBytes = 48 + OmegaEncoder.MaxEntityTokens * (3 + 4 * OmegaEncoder.EntityFeatureDim)
                    + 3 * enc.NumCards + OmegaEncoder.MaxActions * (5 + 4 * OmegaEncoder.ActionFeatureDim) + 17 + 4;
                Require(bytes.Length == 100 + rowBytes && System.Text.Encoding.ASCII.GetString(bytes, 0, 8) == "OTRAJ006",
                    "OnPolicyTrajectorySerializer writes the OTRAJ006 layout");
                var wideActions = Enumerable.Range(0, 129).Select(i => actions[i % actions.Count]).ToArray();
                var widePages = enc.EncodeMainPhasePaginated(runner, wideActions, runner.ActivePlayer, tracker);
                var merged = OmegaActionAudit.MergeActionPages(widePages.Pages);
                var direct = enc.EncodeFullMainPhase(runner, wideActions, runner.ActivePlayer, tracker);
                Require(widePages.CanonicalKeys.Length == 0 && direct.ActionCount == merged.ActionCount
                    && direct.ActionKinds.SequenceEqual(merged.ActionKinds)
                    && direct.ActionSrcTokens.SequenceEqual(merged.ActionSrcTokens)
                    && direct.ActionDstTokens.SequenceEqual(merged.ActionDstTokens)
                    && direct.ActionFeatures.SequenceEqual(merged.ActionFeatures)
                    && direct.LegalActionMask.SequenceEqual(merged.LegalActionMask),
                    "Direct wide action encoding matches the merged trajectory pages");
                using var fixtureModel = new DeterministicFixtureInferencer(enc.NumCards);
                var widePolicy = OmegaActionAudit.EvaluatePaginated(fixtureModel, widePages);
                Require(widePolicy.RawLogits.Length == 129 && Math.Abs(widePolicy.RawLogits[0] - 129 * 0.15f) < 1e-5f &&
                    Math.Abs(widePolicy.RawLogits[128] - 0.15f) < 1e-5f,
                    "A paginated policy scores all 129 actions in one context");
            }
            finally { if (File.Exists(tmpOtraj)) File.Delete(tmpOtraj); }
        }

        ProgressDocLogger.Log("", "Omega contract checks passed.");
        return 0;

        static string Rules(int id, EffectNode first, EffectNode second) => OmegaEncoder.OrderedRules(new CardDef
        {
            CardId = id, Name = "fixture-" + id, Kind = CardKind.Spell, BaseCost = 2,
            Abilities = [new AbilityDef { Body = [new ConditionalNode
            {
                Condition = new ConstBoolExpr(true), Then = [first], Else = [second]
            }] }]
        });
    }

    private static string Fingerprint(IEnumerable<RuntimeEntity> hand, IEnumerable<RuntimeEntity> deck)
        => string.Join(",", hand.Select(e => e.Def.CardId)) + "|" + string.Join(",", deck.Select(e => e.Def.CardId));

    private static void CheckPublicSv2Features(OmegaEncoder encoder, BattleState source, CardDef follower)
    {
        var state = source.CloneFastExact(252);
        var runner = MatchRunner.AttachPlaying(state);
        int first = state.FirstPlayer, second = 1 - first;
        state.TurnNumber = state.Rules.ExtraPpEarlyPhaseLastTurn;
        state.ActivePlayer = first;
        var board = state.SpawnCard(follower.CardId, ZoneRef.Board, second);
        var cannotAttack = state.Schema.Keyword("cannot_attack_next_turn");
        var damageCap = state.Schema.Keyword("damage_cap");
        board.Keywords.Add(cannotAttack);
        board.KeywordValues[damageCap] = 0;

        float Feature(int viewer, int token, int feature) =>
            encoder.EncodeStateOnly(runner, viewer).EntityFeatures[token * OmegaEncoder.EntityFeatureDim + feature];

        Require(Feature(first, 1, OmegaEncoder.EarlyExtraPpFeature) == 1f
            && Feature(first, 1, OmegaEncoder.LateExtraPpFeature) == 1f
            && Feature(first, 1, OmegaEncoder.AvailableExtraPpFeature) == 0f
            && Feature(first, 2, OmegaEncoder.LateExtraPpFeature) == 0f,
            "opponent Extra PP exposes the available phases and respects the active seat");
        state.ActivePlayer = second;
        state.TurnNumber++;
        Require(Feature(second, 2, OmegaEncoder.EarlyExtraPpFeature) == 0f
            && Feature(second, 2, OmegaEncoder.LateExtraPpFeature) == 1f
            && Feature(second, 2, OmegaEncoder.AvailableExtraPpFeature) == 1f,
            "own Extra PP switches from early to late on the rule boundary");
        state.Players[second].UsedLateExtraPp = true;
        Require(Feature(first, 1, OmegaEncoder.AvailableExtraPpFeature) == 0f,
            "spent late Extra PP is unavailable");

        var features = encoder.EncodeStateOnly(runner, second).EntityFeatures;
        int width = OmegaEncoder.EntityFeatureDim;
        int boardSlot = Enumerable.Range(3, OmegaEncoder.MaxEntityTokens - 3)
            .FirstOrDefault(slot => features[slot * width] == 6f
                && features[slot * width + OmegaEncoder.CannotAttackNextTurnFeature] == 1f);
        Require(boardSlot > 0 && features[boardSlot * width + OmegaEncoder.DamageCapFeature] > 0f,
            "own follower encodes next-turn attack restriction and distinguishes a zero damage cap");
        board.Keywords.Remove(cannotAttack);
        board.KeywordValues.Remove(damageCap);
        Require(Feature(second, boardSlot, OmegaEncoder.CannotAttackNextTurnFeature) == 0f
            && Feature(second, boardSlot, OmegaEncoder.DamageCapFeature) == 0f,
            "removed follower effects clear both rule features");
    }

    private static void CheckResourceReferences()
    {
        static double Choose(int n, int k)
        {
            double value = 1;
            for (int i = 1; i <= k; i++) value *= (double)(n - i + 1) / i;
            return value;
        }
        double hit = 1 - Choose(8, 5) / Choose(10, 5);
        Require(Math.Abs(hit - 7.0 / 9) < 1e-12 && hit < .8 && hit > .6 &&
            1 - Choose(10, 5) / Choose(10, 5) == 0, "draw-healing reference changes its preferred action only when terminal payoffs justify it");
        Require(.9 * (1 - .2) > .6 && .9 * (1 - .5) < .6 && Math.Abs(.9 * (1 - 1.0 / 3) - .6) < 1e-12,
            "last-evolution-point reference reverses across the declared opponent burst distribution");
        string old = Environment.GetEnvironmentVariable("OMEGA_ROOT_BUDGET");
        try
        {
            Environment.SetEnvironmentVariable("OMEGA_ROOT_BUDGET", "adaptive");
            var deep = OmegaRootBudget.Choose([.51f, .49f], false, false, 771, 10, true);
            Require(deep.PolicyLabel && deep.DeepSelectionProbability == 1, "uncertain roots receive a deep policy label");
            var fixedEval = OmegaRootBudget.Choose([.99f, .01f], true, true, 771, 10, false);
            Require(fixedEval.Simulations == 10 && fixedEval.PolicyLabel, "evaluation retains its registered fixed budget");
            var probes = Enumerable.Range(0, 1000).Select(seed => OmegaRootBudget.Choose([.99f, .01f], false, false, seed, 10, true)).ToArray();
            Require(probes.Count(p => p.PolicyLabel) is > 50 and < 160 && probes.All(p => p.DeepSelectionProbability == .1),
                "confident roots preserve independent deep-search audits and their sampling probabilities");
        }
        finally { Environment.SetEnvironmentVariable("OMEGA_ROOT_BUDGET", old); }
    }

    private static void CheckSafetyProof(MatchRunner source, ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool)
    {
        var state = source.State.CloneFastExact(7731);
        var runner = MatchRunner.AttachPlaying(state, source);
        foreach (var player in state.Players) { player.Hand.Clear(); player.Board.Clear(); }
        int follower = pool.AllCards.Values.First(c => !c.IsToken && c.Kind == CardKind.Follower && c.BaseCost >= 2).CardId;
        state.Players[1].Deck.Clear();
        for (int i = 0; i < 3; i++) state.CreateEntity(follower, ShadowverseFan.KernelV3.Core.ZoneRef.Deck, 1);
        var threat = state.CreateEntity(follower, ShadowverseFan.KernelV3.Core.ZoneRef.Board, 1, 2, 2);
        threat.EnteredTurn = 0;
        threat.AttacksThisTurn = 0;
        threat.AttackedThisTurn = false;
        state.Players[0].Leader.Life = 1;
        state.WriteCounter(1, state.Schema.Counter("max_pp"), 0);
        state.WriteCounter(1, state.Schema.Counter("pp"), 0);
        state.WriteCounter(1, state.Schema.Counter("ep"), 0);
        state.WriteCounter(1, state.Schema.Counter("sep"), 0);
        var end = runner.GetLegalActions().Single(a => a.Kind == PlayerActionKind.EndTurn);
        Require(runner.Execute(end), "safety fixture reaches the opponent turn");
        var losing = OmegaSafetyProof.ThroughOpponentTurn(runner, 0, 7733, nodeLimit: 500);
        Require(losing.LosingBranches > 0 && losing.Counterexample is { Length: > 0 } && !losing.ProvenWithinScope,
            "exhaustive responses find a legal lethal counterexample");
        state.Players[0].Leader.Life = 20;
        var safe = OmegaSafetyProof.ThroughOpponentTurn(runner, 0, 7733, nodeLimit: 500);
        Require(safe.ProvenWithinScope, "safety accepts every legal surviving response without requiring a particular friendly card");
        var bounded = OmegaSafetyProof.ThroughOpponentTurn(runner, 0, 7733, nodeLimit: 0);
        Require(!bounded.ProvenWithinScope && bounded.UnresolvedBranches > 0, "bounded-out response trees cannot claim a survival proof");
    }

    private static void CheckHistoricalLikelihoodBatches()
    {
        var worlds = Enumerable.Range(0, 700).Select(index => new OmegaRosterWorld("batch-" + index,
            ImmutableDictionary<int, int>.Empty, [], ImmutableDictionary<string, OmegaParticleCard>.Empty,
            ImmutableDictionary<string, OmegaParticleCard>.Empty)).ToArray();
        double Value(OmegaRosterWorld world) => world.Roster.EndsWith("0", StringComparison.Ordinal) ? .2 : .8;
        int scalarCalls = 0, batchCalls = 0;
        var batch = new PublicHandTracker(0);
        batch.RecordParticleAction(1, new Dictionary<string, double>(), "pass",
            world => { scalarCalls++; return Value(world); },
            missing => { batchCalls++; return missing.Select(Value).ToArray(); });
        var observation = batch.BeliefHistory.Events.Single();
        var requested = worlds.Take(600).Concat(worlds.Take(10)).ToArray();
        batch.PrimeParticleActionLikelihood(requested, observation);
        Require(requested.All(world => batch.ParticleActionLikelihood(world, observation) == Value(world)) &&
            scalarCalls == 0 && batchCalls == 1,
            "historical batches cover duplicate worlds and requests beyond the persistent 512-entry cache");
        batch.PrimeParticleActionLikelihood(requested, observation);
        Require(batchCalls == 1, "a repeated historical batch reads its cached values");
        var clone = batch.CloneForRollout();
        clone.PrimeParticleActionLikelihood(worlds.Skip(100).ToArray(), observation);
        Require(requested.All(world => batch.ParticleActionLikelihood(world, observation) == Value(world)) && scalarCalls == 0,
            "a rollout's likelihood cache cannot evict or change its parent's cache");
        var scalar = new PublicHandTracker(0);
        scalar.RecordParticleAction(1, new Dictionary<string, double>(), "pass", Value);
        var prior = requested.Select(world => new OmegaWeightedWorld<OmegaRosterWorld>(world, 1)).ToArray();
        var first = new OmegaParticleFilter<OmegaRosterWorld>(prior, world => world.Key, 64, 781);
        var second = new OmegaParticleFilter<OmegaRosterWorld>(prior, world => world.Key, 64, 781);
        first.Observe(1, world => world.Transition(observation, [], scalar.ParticleActionLikelihood));
        second.Observe(1, world => world.Transition(observation, [], batch.ParticleActionLikelihood));
        Require(first.Worlds.Select(world => (world.World.Key, world.Weight)).SequenceEqual(
            second.Worlds.Select(world => (world.World.Key, world.Weight))),
            "batched and scalar likelihoods preserve posterior normalization and seeded resampling exactly");
        var invalid = new PublicHandTracker(0);
        invalid.RecordParticleAction(1, new Dictionary<string, double>(), "pass", Value, _ => [double.NaN]);
        bool rejected = false;
        try { invalid.PrimeParticleActionLikelihood([worlds[0]], invalid.BeliefHistory.Events.Single()); }
        catch (InvalidDataException) { rejected = true; }
        Require(rejected, "invalid batched action probabilities cannot enter a posterior");
    }

    private static void CheckParticleHistory()
    {
        OmegaRosterWorld World(string roster, params int[] deck) => new(roster,
            deck.GroupBy(x => x).ToImmutableDictionary(g => g.Key, g => g.Count()),
            deck.Select(card => new OmegaParticleCard(card, OmegaCardOrigin.Original, 0)).ToImmutableArray(),
            ImmutableDictionary<string, OmegaParticleCard>.Empty, ImmutableDictionary<string, OmegaParticleCard>.Empty);
        var prior = new OmegaWeightedWorld<OmegaRosterWorld>[] { new(World("fast", 1, 1, 2), .5), new(World("slow", 3, 2, 2), .5) };
        var filter = new OmegaParticleFilter<OmegaRosterWorld>(prior, w => w.Key, 0, 9471);
        var history = new OmegaPublicHistory();
        history.Add(1, 1, OmegaObservationKind.Draw, "11:1");
        var draw = history.Events[0];
        Require(filter.Observe(draw.Sequence, w => w.Transition(draw, [])), "hidden draw is supported");
        Require(Math.Abs(filter.Worlds.Where(w => w.World.Roster == "fast").Sum(w => w.Weight) - .5) < 1e-12,
            "unseen random draw preserves the roster prior");
        var forced = new OmegaParticleFilter<OmegaRosterWorld>(filter.Worlds, w => w.Key, 0, 9471);
        forced.Observe(1, w => [new(w, 1)]);
        Require(Math.Abs(forced.Worlds.Where(w => w.World.Roster == "fast").Sum(w => w.Weight) - .5) < 1e-12,
            "forced pass carries no soft action evidence");
        history.Add(1, 1, OmegaObservationKind.Action, detail: "pass");
        var pass = history.Events[1];
        Require(filter.Observe(pass.Sequence, w => w.Transition(pass, [], (world, _) => world.Hand.Values.Any(c => c.Card == 1) ? .1 : .9)),
            "soft public pass has positive evidence");
        Require(Math.Abs(filter.Worlds.Where(w => w.World.Roster == "fast").Sum(w => w.Weight) - 11.0 / 38) < 1e-12 &&
            Math.Abs(filter.Worlds.Where(w => w.World.Hand.Values.Any(c => c.Card == 1)).Sum(w => w.Weight) - 1.0 / 19) < 1e-12,
            "joint event posterior matches the exact 11/38 and 1/19 reference");
        string digest = history.Digest;
        history.Append(pass);
        Require(history.LastSequence == 2 && history.Digest == digest, "public replay is idempotent");
        bool conflict = false, gap = false;
        try { history.Append(pass with { Detail = "changed" }); } catch (InvalidDataException) { conflict = true; }
        try { history.Append(pass with { Sequence = 4 }); } catch (InvalidDataException) { gap = true; }
        Require(conflict && gap && history.Clone().Digest == digest, "public history rejects conflicts and gaps and clones independently");
        var generated = new OmegaPublicObservation(3, 1, 1, OmegaObservationKind.Generated, "12:1", 1);
        Require(filter.Observe(3, w => w.Transition(generated, [])) && filter.Worlds.Any(w => w.World.Roster == "slow"),
            "generated burst does not exclude a roster without original burst");
        var single = filter.Worlds.First(w => w.World.Roster == "slow").World;
        var played = single.Transition(new(4, 1, 1, OmegaObservationKind.LeaveHand, "12:1", 1), []).Single().World;
        var bounced = played.Transition(new(5, 1, 1, OmegaObservationKind.Return, "12:2", 1), []).Single().World;
        Require(bounced.Hand["12:2"].Origin == OmegaCardOrigin.Generated && !bounced.OriginalCounts.ContainsKey(1),
            "bounce preserves generated provenance without consuming an original copy");
        var inserted = bounced.Transition(new(6, 1, 1, OmegaObservationKind.InsertDeck, "12:2"), []).Single().World;
        Require(inserted.Deck.Any(c => c.Card == 1 && c.Origin == OmegaCardOrigin.Generated),
            "generated cards retain their source after shuffling into a deck");
        var replacement = inserted.Transition(new(7, 1, 2, OmegaObservationKind.ReplaceDeck, Cards: [7, 8, 8]), []).Single().World;
        Require(replacement.Epoch == 1 && replacement.Hand.SequenceEqual(inserted.Hand) && replacement.Deck.All(c => c.Epoch == 1),
            "replacement preserves old hand and isolates the new deck epoch");
        var known = replacement with { Top = [new(9, OmegaCardOrigin.Generated, 1)], Bottom = [new(10, OmegaCardOrigin.Generated, 1)] };
        var topDraw = known.Transition(new(8, 1, 2, OmegaObservationKind.Draw, "13:1"), []).Single();
        Require(topDraw.JointProbability == 1 && topDraw.World.Hand["13:1"].Card == 9 && topDraw.World.KnownBottom[0].Card == 10,
            "public top and bottom order survives a hidden draw");
        var approximate = new OmegaParticleFilter<OmegaRosterWorld>(prior, w => w.Key, 64, 9471);
        approximate.Observe(1, w => w.Transition(draw, []));
        Require(approximate.EffectiveSize > 0 && approximate.EffectiveSize <= approximate.Worlds.Count + 1e-9,
            "particle effective sample size is finite and observable");
    }

    private static void CheckAdaptiveAllocation()
    {
        var cells = new OmegaAllocationCell[]
        {
            new(0, "group", "near-a", 1, [.5, .5], 1),
            new(1, "group", "near-b", 1, [.49, .51], 1),
            new(2, "group", "high", 1, [1, 1], 1),
            new(3, "group", "low", 1, [0, 0], 1),
            new(4, "group", "known-mirror", 1, [], 1, KnownScore: .5)
        };
        var selected = OmegaAdaptiveAllocation.Allocate(cells, 400, 2049);
        Require(selected.Length == 400 && selected.All(i => i != 4) &&
            selected.Count(i => i is 0 or 1) > selected.Count(i => i is 2 or 3),
            "allocation preserves budget, skips known mirrors and favors uncertain selection boundaries");
        Require(selected.SequenceEqual(OmegaAdaptiveAllocation.Allocate(cells, 400, 2049)),
            "allocation wave plans replay from their frozen observations and seed");
        var uncovered = cells.Append(new OmegaAllocationCell(5, "group", "uncovered", 1, [], 1)).ToArray();
        Require(OmegaAdaptiveAllocation.Allocate(uncovered, 1, 2049)[0] == 5,
            "minimum coverage precedes confidence-based allocation");
        Require(OmegaAdaptiveAllocation.PairSeed(1, "a", "b", 7) == OmegaAdaptiveAllocation.PairSeed(1, "b", "a", 7) &&
            OmegaAdaptiveAllocation.PairSeed(1, "a", "b", 7) != OmegaAdaptiveAllocation.PairSeed(1, "a", "b", 8),
            "uniform and adaptive jobs share the same seed for each physical pair ordinal");
    }

    private static void CheckGatePersistence(string gameRoot, ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool,
        IReadOnlyList<Candidate> decks)
    {
        string directory = OmegaResearchRun.CreateRunDirectory(gameRoot, "contract-gates");
        string oldResume = Environment.GetEnvironmentVariable("OMEGA_EVALUATION_RESUME_FROM");
        Environment.SetEnvironmentVariable("OMEGA_EVALUATION_RESUME_FROM", null);
        try
        {
            string artifact = Path.Combine(directory, "fixture-model.bin");
            File.WriteAllBytes(artifact, [1, 2, 3]);
            string journal = Path.Combine(directory, "duels", "fixture");
            var fresh = OmegaTrainingPipeline.EvaluatePairedDuel("fixture-a", "fixture-b", [pool], decks,
                1, 997, (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
                (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
                evidenceDirectory: journal, evidenceFiles: [artifact]);
            Environment.SetEnvironmentVariable("OMEGA_EVALUATION_RESUME_FROM", directory);
            var restored = OmegaTrainingPipeline.EvaluatePairedDuel("fixture-a", "fixture-b", [pool], decks,
                1, 997, (_, _) => throw new InvalidOperationException("A completed game was replayed"),
                (_, _) => throw new InvalidOperationException("A completed game was replayed"),
                evidenceDirectory: journal, evidenceFiles: [artifact]);
            Require(JsonSerializer.Serialize(fresh) == JsonSerializer.Serialize(restored),
                "main evaluation entry restores its complete report without invoking any pilot");
            File.WriteAllBytes(artifact, [1, 2, 4]);
            bool rejected = false;
            try
            {
                using var incompatible = OmegaEvidence.OpenDuel(journal, "fixture-a", "fixture-b",
                    OmegaEvaluationProtocol.BuildSchedule(decks, 1, 0, 997), [artifact], decks);
            }
            catch (InvalidDataException) { rejected = true; }
            Require(rejected, "changed model evidence cannot resume a previous gate");
            Environment.SetEnvironmentVariable("OMEGA_EVALUATION_RESUME_FROM", null);
            string pairDirectory = Path.Combine(directory, "pair");
            var fixture = OmegaEvaluationProtocol.BuildSchedule(decks, 1, 0, 998)[0];
            var block = new OmegaDuelBlock(fixture.Index, fixture.Seed, fixture.DeckA, fixture.DeckB,
                fixture.ClanA, fixture.ClanB, [0, 1], 1);
            using (var pair = new OmegaDuelJournal(pairDirectory, "paired-inputs", gamesPerBlock: 2)) pair.Commit(block);
            using (var pair = new OmegaDuelJournal(pairDirectory, "paired-inputs", gamesPerBlock: 2))
                Require(pair.Restore(fixture).Winners.SequenceEqual(block.Winners), "paired ecology outcomes survive restart");
        }
        finally
        {
            Environment.SetEnvironmentVariable("OMEGA_EVALUATION_RESUME_FROM", oldResume);
            Directory.Delete(directory, recursive: true);
        }
    }

    private static void CheckEcologyPairPersistence(string gameRoot,
        ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool, OmegaEncoder encoder, IReadOnlyList<Candidate> decks)
    {
        string directory = OmegaResearchRun.CreateRunDirectory(gameRoot, "contract-ecology-pairs");
        try
        {
            var jobs = new[] { new OmegaPairJob(decks[0], decks[3], 997), new OmegaPairJob(decks[0], decks[3], 998) };
            var profiles = encoder.SemanticProfiles.ToDictionary();
            var firstScores = new System.Collections.Concurrent.ConcurrentDictionary<(string A, string B), List<double>>();
            using var firstModel = new YieldingPredictor(encoder.NumCards);
            using var stop = new CancellationTokenSource();
            bool interrupted = false;
            int invalid = 0;
            try
            {
                OmegaPairEvaluation.Run([pool], encoder, profiles, firstModel, jobs, 0, 900,
                    firstScores, directory, "fixture", ref invalid, stop.Token,
                    onBlock: block => { if (block.Index == 0) stop.Cancel(); });
            }
            catch (OperationCanceledException) { interrupted = true; }
            Require(interrupted && firstScores.Values.Sum(s => s.Count) == 1,
                "ecology interruption retains exactly its completed pair");
            using var resumedModel = new YieldingPredictor(encoder.NumCards);
            var resumedScores = new System.Collections.Concurrent.ConcurrentDictionary<(string A, string B), List<double>>();
            int games = OmegaPairEvaluation.Run([pool], encoder, profiles, resumedModel, jobs, 0, 900,
                resumedScores, directory, "fixture", ref invalid, CancellationToken.None,
                onBlock: block =>
                {
                    if (block.Index == 0) Require(resumedModel.Requests.Count == 0, "completed pair is restored without inference");
                });
            Require(games == 4 && invalid == 0 && resumedScores.Values.Sum(s => s.Count) == 2,
                "resumed ecology counts both unique pairs exactly once");
            using var fullModel = new YieldingPredictor(encoder.NumCards);
            var fullScores = new System.Collections.Concurrent.ConcurrentDictionary<(string A, string B), List<double>>();
            OmegaPairEvaluation.Run([pool], encoder, profiles, fullModel, jobs, 0, 900,
                fullScores, directory, "uninterrupted", ref invalid, CancellationToken.None);
            var pairKey = (jobs[0].A.Key, jobs[0].B.Key);
            Require(pairKey.Item1 != pairKey.Item2, "pair fixture uses distinct decks");
            Require(resumedScores[pairKey].SequenceEqual(fullScores[pairKey]),
                "resumed pair scores match an uninterrupted execution");
        }
        finally { Directory.Delete(directory, recursive: true); }
    }

    private static void CheckCatalogIsolation(BattleState source, CardDef original)
    {
        var parent = source.CloneFastExact(5301);
        var child = parent.CloneFastExact(5302);
        var sibling = parent.CloneFastExact(5303);
        child.RegisterCard(new CardDef { CardId = original.CardId, Name = "child-definition" });
        Require(parent.CardDefOf(original.CardId).Name == original.Name &&
            sibling.CardDefOf(original.CardId).Name == original.Name,
            "registering a card in a clone leaves parent and sibling catalogs intact");
        parent.RegisterCard(new CardDef { CardId = original.CardId, Name = "parent-definition" });
        Require(child.CardDefOf(original.CardId).Name == "child-definition" &&
            sibling.CardDefOf(original.CardId).Name == original.Name &&
            source.CardDefOf(original.CardId).Name == original.Name,
            "parent mutations detach its catalog from all previous snapshots");
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100; i++) GC.KeepAlive(source.CloneFastExact(6000 + i));
        Console.WriteLine($"Catalog clone allocation fixture: {(GC.GetAllocatedBytesForCurrentThread() - before) / 100} bytes/clone");
    }

    private static void CheckSnapshotCollections()
    {
        var entity = new RuntimeEntity { EntityId = 71, Attack = 2, Life = 3, MaxLife = 3 };
        for (int i = 0; i < 100; i++) GC.KeepAlive(entity.TakeSnapshot());
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 1000; i++) GC.KeepAlive(entity.TakeSnapshot());
        long allocatedPerSnapshot = (GC.GetAllocatedBytesForCurrentThread() - before) / 1000;
        Console.WriteLine($"Empty snapshot allocation fixture: {allocatedPerSnapshot} bytes/snapshot");
        var empty = entity.TakeSnapshot();
        var counter = new SymbolId<CounterTag>(71, "snapshot-counter");
        var keyword = new SymbolId<KeywordTag>(71, "snapshot-keyword");
        var trait = new SymbolId<TraitTag>(71, "snapshot-trait");
        var extra = new SymbolId<TraitTag>(72, "snapshot-extra");
        entity.Counters[counter] = 2;
        entity.KeywordValues[keyword] = 3;
        entity.Keywords.Add(keyword);
        entity.Traits.Add(trait);
        entity.TempModifiers.Add(new() { Attack = 1 });
        entity.EffectHistory.Add(new() { Tag = "snapshot-history" });
        entity.LostAbilities.Add(default);
        var populated = entity.TakeSnapshot(trait, extra, extra);
        entity.Counters.Clear(); entity.KeywordValues.Clear(); entity.Keywords.Clear(); entity.Traits.Clear();
        entity.TempModifiers.Clear(); entity.EffectHistory.Clear(); entity.LostAbilities.Clear(); entity.Attack = 9;
        Require(empty.Counters.Count == 0 && empty.KeywordValues.Count == 0 && empty.Keywords.Count == 0 && empty.Traits.Count == 0 &&
            empty.TempModifiers.Count == 0 && empty.EffectHistory.Count == 0 && empty.LostAbilities.Count == 0,
            "an empty snapshot never aliases subsequently populated mutable entity collections");
        Require(populated.Counters[counter] == 2 && populated.KeywordValues[keyword] == 3 && populated.Keywords.Contains(keyword) &&
            populated.Traits.Count == 2 && populated.Traits.Contains(trait) && populated.Traits.Contains(extra) &&
            populated.TempModifiers.Count == 1 && populated.EffectHistory.Count == 1 && populated.LostAbilities.Count == 1 && populated.Attack == 2,
            "a populated snapshot preserves values and deduplicated extra traits after the live entity changes");
    }

    private static void CheckAuraQueryContexts()
    {
        var state = new BattleState(seed: 9341, loadInstalledContent: false);
        var ward = state.Schema.Keyword("ward");
        var aura = new AbilityDef
        {
            Trigger = new TriggerSpec { Event = CoreEvent.PassiveAura, DuringTurn = TurnOwnerScope.Self },
            Body = [new ModifyKeywordNode { Target = TargetSpec.Self, Op = KeywordOp.Grant, Keyword = ward },
                new ModifyStatsNode { Target = TargetSpec.Self, Attack = NumExpr.Const(2) }]
        };
        var damage = new AbilityDef
        {
            Trigger = TriggerSpec.Of(CoreEvent.PassiveAura),
            Body = [new DamageModifierNode { Target = TargetSpec.Self, Amount = NumExpr.Const(3) }]
        };
        var source = new CardDef { CardId = 880001, Name = "aura-context-contract", Kind = CardKind.Follower, BaseLife = 3,
            Abilities = [new AbilityDef { Trigger = TriggerSpec.Of(CoreEvent.OnPlay), Body = [] }, aura, damage] };
        state.RegisterCard(source);
        var entity = state.CreateEntity(source.CardId, ZoneRef.Board, 0);
        Require(state.HasEffectiveKeyword(entity, ward) && state.AuraStatBonus(entity).Atk == 2 &&
            state.QueryDamageModifiers(entity).Count() == 1,
            "lazy aura scopes retain keyword, statistic, and damage effects after non-aura abilities");
        state.ActivePlayer = 1;
        Require(!state.HasEffectiveKeyword(entity, ward) && state.AuraStatBonus(entity).Atk == 0,
            "aura queries respond immediately to turn ownership");
        state.ActivePlayer = 0;
        entity.IsSilenced = true;
        Require(!state.HasEffectiveKeyword(entity, ward) && state.AuraStatBonus(entity).Atk == 0 &&
            !state.QueryDamageModifiers(entity).Any(), "silencing invalidates all three aura query paths");
        entity.IsSilenced = false;
        entity.Def = new CardDef { CardId = source.CardId, Name = "plain-form", Kind = CardKind.Follower, BaseLife = 3 };
        Require(!state.HasEffectiveKeyword(entity, ward) && state.AuraStatBonus(entity).Atk == 0 &&
            !state.QueryDamageModifiers(entity).Any(), "transforming to a plain definition cannot retain an aura cache");
        entity.Def = source;
        Require(state.HasEffectiveKeyword(entity, ward), "restoring the aura source restores its effect");
    }

    private static void CheckWorldProvider(ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool,
        OmegaEncoder encoder, IReadOnlyList<Candidate> decks)
    {
        var state = pool.CreateBattleState(4815, pool.ToCardPoolView(), loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        runner.StartWithProfiles(0, decks[0].Deck, decks[0].Profile, decks[3].Deck, decks[3].Profile);
        using var model = new YieldingPredictor(encoder.NumCards);
        var pilot = new GumbelSearchPilot(pool, encoder, model, decks[0].Deck, simulationBudget: 4,
            enableExactLethalVerifier: true, rosterBelief: new OpponentRosterBelief(decks), rosterParticles: true);
        var sampler = pilot.CreateOpeningWorldSampler(state, 0);
        Require(sampler != null, "opening search has a roster-prior world provider");
        var world = sampler(9183);
        Require(world != null && world.Hand.Count == state.Players[1].Hand.Count &&
            world.Deck.Count == state.Players[1].Deck.Count, "opening world preserves public zone counts");
        string before = JsonSerializer.Serialize(world);
        CardDef different = pool.AllCards.Values.First(c => !c.IsToken && c.Kind == CardKind.Spell);
        foreach (var entity in state.Players[1].Hand.Concat(state.Players[1].Deck))
            entity.Def = entity.OriginalDef = different;
        var after = pilot.CreateOpeningWorldSampler(state, 0)(9183);
        Require(before == JsonSerializer.Serialize(after), "opening posterior ignores actual opposing hand and deck identities");
        int calls = 0, actualSeed = 0;
        var clone = GumbelSearchPilot.CloneSearchWorld(state, 0, 0, null, null,
            seed => { calls++; actualSeed = seed; return world; });
        Require(calls == 1 && actualSeed != 0 &&
            clone.Players[1].Hand.Select(e => e.Def.CardId).SequenceEqual(world.Hand.Select(e => e.Card.CardId)) &&
            clone.Players[1].Deck.Select(e => e.Def.CardId).SequenceEqual(world.Deck.Select(e => e.CardId)),
            "search and terminal verification clone the supplied world with a reproducible nonzero seed");
        _ = pilot.MulliganAsync(state, 0).GetAwaiter().GetResult();
        Require(model.Requests.Count > 1, "roster-aware mulligan executes its opening branches and leaf inference");

        using var secondModel = new YieldingPredictor(encoder.NumCards);
        var secondPilot = new GumbelSearchPilot(pool, encoder, secondModel, decks[3].Deck, simulationBudget: 4,
            rosterBelief: new OpponentRosterBelief(decks));
        string openingHash = OmegaClosePrefixes.StateHash(state);
        _ = secondPilot.MulliganAsync(state, 1).GetAwaiter().GetResult();
        var leaves = secondModel.Requests.Select(request => JsonSerializer.Deserialize<EncodedObservation>(request))
            .Where(obs => obs.ActionCount == 0).ToArray();
        Require(leaves.Length > 0 && leaves.All(obs => obs.EntityFeatures[1] == 0.1f && obs.EntityFeatures[2] == 0f
            && obs.EntityFeatures[6] > 0f && obs.EntityFeatures[7] > 0f),
            "second-seat mulligan leaves include both real first turns and their PP growth");
        Require(state.TurnNumber == 0 && OmegaClosePrefixes.StateHash(state) == openingHash,
            "mulligan rollouts leave the live opening untouched");
    }

    private static void CheckAsyncSearch(ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool,
        OmegaEncoder encoder, ShadowverseFan.KernelV3.Packs.ConstructedDeck deck,
        MatchRunner runner, IReadOnlyList<PlayerAction> actions)
    {
        using var first = new YieldingPredictor(encoder.NumCards);
        using var second = new YieldingPredictor(encoder.NumCards);
        GumbelSearchPilot Pilot(IOmegaInferencer model) => new(pool, encoder, model, deck,
            simulationBudget: 2, enableExactLethalVerifier: false);
        int reference = Pilot(first).ChooseActionIndex(runner, actions, 1909);
        int asynchronous = Pilot(second).ChooseActionIndexAsync(runner, actions, 1909).GetAwaiter().GetResult();
        Require(reference == asynchronous && first.Requests[0] == second.Requests[0] &&
            first.Requests.Order(StringComparer.Ordinal).SequenceEqual(second.Requests.Order(StringComparer.Ordinal)),
            "suspending search preserves its action, root request and rollout requests");
    }

    private static void CheckAsyncDagger(ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool, OmegaEncoder encoder,
        ShadowverseFan.KernelV3.Packs.ConstructedDeck deck, MatchRunner runner, IReadOnlyList<PlayerAction> actions)
    {
        using var modelA = new YieldingPredictor(encoder.NumCards);
        using var modelB = new YieldingPredictor(encoder.NumCards);
        var rowsA = new List<TrajectoryStepRecord>();
        var rowsB = new List<TrajectoryStepRecord>();
        var profiles = encoder.SemanticProfiles.ToDictionary();
        var a = new OmegaTrainingPipeline.DaggerInteractiveAgent(pool, encoder, modelA, deck, profiles,
            rowsA, .65, expertBeamWidth: 2, expertMaxDepth: 1);
        var b = new OmegaTrainingPipeline.DaggerInteractiveAgent(pool, encoder, modelB, deck, profiles,
            rowsB, .65, expertBeamWidth: 2, expertMaxDepth: 1);
        int first = a.ChooseActionIndex(runner, actions, 2999);
        int second = b.ChooseActionIndexAsync(runner, actions, 2999).GetAwaiter().GetResult();
        Require(first == second && a.StudentInControl == b.StudentInControl &&
            modelA.Requests.SequenceEqual(modelB.Requests) && JsonSerializer.Serialize(rowsA) == JsonSerializer.Serialize(rowsB),
            "asynchronous DAgger preserves student ownership, expert labels and observation dependencies");
    }

    private static void CheckBatchBroker(EncodedObservation fixture, int cards)
    {
        using var listener = new System.Net.Sockets.TcpListener(System.Net.IPAddress.Loopback, 0);
        listener.Start();
        int port = ((System.Net.IPEndPoint)listener.LocalEndpoint).Port;
        var server = Task.Run(() =>
        {
            using var connection = listener.AcceptTcpClient();
            using var stream = connection.GetStream();
            int itemBytes = 3 * OmegaEncoder.MaxEntityTokens + 4 * fixture.EntityFeatures.Length +
                2 * cards + 2 + 4 * OmegaEncoder.MaxActions + 4 * fixture.ActionFeatures.Length;
            int processed = 0;
            while (processed < 14)
            {
                var header = new byte[12];
                stream.ReadExactly(header);
                int count = System.Buffers.Binary.BinaryPrimitives.ReadInt32LittleEndian(header.AsSpan(4));
                int magic = System.Buffers.Binary.BinaryPrimitives.ReadInt32LittleEndian(header);
                bool valueOnly = magic == 0x4F4D4736;
                int stateBytes = itemBytes - 1 - 4 * OmegaEncoder.MaxActions - 4 * fixture.ActionFeatures.Length;
                int requestItemBytes = valueOnly ? stateBytes : itemBytes;
                int width = OmegaEncoder.MaxActions;
                bool policyOnly = false;
                if (magic is 0x4F4D4735 or 0x4F4D4737)
                {
                    var extension = new byte[magic == 0x4F4D4735 ? 8 : 9];
                    stream.ReadExactly(extension);
                    width = System.Buffers.Binary.BinaryPrimitives.ReadInt32LittleEndian(extension);
                    int mode = System.Buffers.Binary.BinaryPrimitives.ReadInt32LittleEndian(extension.AsSpan(4));
                    Require(mode == 2 && width == 128 && (extension.Length == 8 || extension[8] == 1),
                        "wide policy and shared model request headers");
                    policyOnly = true;
                    requestItemBytes = stateBytes + width * (4 + OmegaEncoder.ActionFeatureDim * sizeof(float));
                }
                else
                    Require(valueOnly || magic == 0x4F4D4732, "expected full or compact value frame");
                var request = new byte[requestItemBytes * count];
                stream.ReadExactly(request);
                using var writer = new BinaryWriter(stream, System.Text.Encoding.UTF8, leaveOpen: true);
                writer.Write(count);
                for (int i = 0; i < count; i++)
                {
                    short tag = System.Buffers.Binary.BinaryPrimitives.ReadInt16LittleEndian(request.AsSpan(i * requestItemBytes));
                    if (policyOnly)
                    {
                        for (int j = 0; j < width; j++) writer.Write((float)j);
                        continue;
                    }
                    writer.Write(1f - tag / 10f); writer.Write(0f); writer.Write(tag / 10f);
                    if (!valueOnly)
                        for (int j = 0; j < OmegaEncoder.MaxActions + cards + 2 * OmegaEncoder.MaxEntityTokens; j++)
                            writer.Write(0f);
                }
                writer.Flush();
                processed += count;
            }
        });
        using var client = new CudaTcpBatchClient("127.0.0.1", port, cards, maxBatch: 4, batchWaitUs: 500, maxInFlight: 2);
        var observations = Enumerable.Range(0, 8).Select(i =>
        {
            var indices = fixture.CardIndices.ToArray(); indices[0] = (short)i;
            return fixture with { CardIndices = indices };
        }).ToArray();
        var batch = client.EvaluateBatchAsync(observations.Take(4).ToArray());
        var singles = observations.Skip(4).Select(client.EvaluateAsync).ToArray();
        var states = observations.Take(4).Select(o => o with
        {
            ActionCount = 0, ActionKinds = [], ActionSrcTokens = [],
            ActionDstTokens = [], ActionFeatures = [], LegalActionMask = [],
        }).ToArray();
        var values = client.EvaluateBatchAsync(states, OmegaOutput.Value);
        const int wideCount = 65;
        var wide = fixture with
        {
            ActionCount = wideCount, ActionKinds = new byte[wideCount], ActionSrcTokens = new byte[wideCount],
            ActionDstTokens = new byte[wideCount], ActionFeatures = new float[wideCount * OmegaEncoder.ActionFeatureDim],
            LegalActionMask = Enumerable.Repeat(true, wideCount).ToArray(),
        };
        var policies = new[] { client.SubmitAsync(wide, OmegaOutput.Policy), client.SubmitAsync(wide, OmegaOutput.Policy, 1) };
        Task.WhenAll(singles.Cast<Task>().Concat(policies).Append(batch).Append(values).Append(server))
            .WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult();
        Require(policies.All(p => p.Result.PolicyLogits.Length == wideCount && p.Result.PolicyLogits[^1] == 64),
            "wide transport returns the complete action policy in order");
        Require(batch.Result.Concat(singles.Select(t => t.Result)).Select(p => p.WinProb)
            .SequenceEqual(Enumerable.Range(0, 8).Select(i => i / 10f)),
            "mixed singleton and batch requests preserve prediction ownership");
        Require(values.Result.Select(p => p.WinProb).SequenceEqual(Enumerable.Range(0, 4).Select(i => i / 10f)) &&
            values.Result.All(p => p.PolicyLogits.Length == 0 && p.OpponentDeckPosterior.Length == 0),
            "conditional value responses share the broker without misreading full responses");
        Require(client.PeakInFlight == 2 && client.InFlightLimit == 2 && client.ReservedPayloadByteLimit > 0,
            "broker bounds queued and dispatched requests together under concurrent batch submission");

        using var failingListener = new System.Net.Sockets.TcpListener(System.Net.IPAddress.Loopback, 0);
        failingListener.Start();
        int failingPort = ((System.Net.IPEndPoint)failingListener.LocalEndpoint).Port;
        var disconnect = Task.Run(() =>
        {
            using var connection = failingListener.AcceptTcpClient();
            var header = new byte[12];
            connection.GetStream().ReadExactly(header);
            failingListener.Stop();
        });
        using var failingClient = new CudaTcpBatchClient("127.0.0.1", failingPort, cards, maxBatch: 4, maxInFlight: 2);
        var pending = observations.Select(failingClient.EvaluateAsync).ToArray();
        try { Task.WhenAll(pending).WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult(); }
        catch (IOException) { }
        catch (System.Net.Sockets.SocketException) { }
        disconnect.WaitAsync(TimeSpan.FromSeconds(10)).GetAwaiter().GetResult();
        Require(pending.All(t => t.IsFaulted), "disconnect wakes every queued and in-flight request");
    }

    private sealed class YieldingPredictor(int cards) : IOmegaInferencer
    {
        public int NumCards => cards;
        public string BackendName => "contract-yield";
        public string WeightFingerprint => "contract-yield-v1";
        public List<string> Requests { get; } = [];
        public OmegaPrediction Evaluate(in EncodedObservation obs)
        {
            string request = JsonSerializer.Serialize(obs);
            lock (Requests) Requests.Add(request);
            return new(new float[obs.ActionCount], 0.5f, 0, 0.5f, 0.5f,
                new float[cards], new float[OmegaEncoder.MaxEntityTokens],
                Enumerable.Repeat((short)-1, OmegaEncoder.MaxEntityTokens).ToArray());
        }
        public async Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs)
        {
            await Task.Yield();
            return Evaluate(obs);
        }
        public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
            => batch.Select(o => Evaluate(o)).ToArray();
        public async Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch)
        {
            await Task.Yield();
            return EvaluateBatch(batch);
        }
        public void Dispose() { }
    }

    private static void CheckDuelRecovery(string gameRoot, OmegaScheduleBlock fixture, OmegaDuelBlock block)
    {
        string directory = OmegaResearchRun.CreateRunDirectory(gameRoot, "contract-duel");
        try
        {
            using (var journal = new OmegaDuelJournal(directory, "frozen-inputs"))
            {
                Require(journal.Restore(fixture) == null, "uncommitted block is absent");
                journal.Commit(block);
            }
            using (var resumed = new OmegaDuelJournal(directory, "frozen-inputs"))
            {
                Require(resumed.Restore(fixture).Winners.SequenceEqual(block.Winners), "completed block survives restart");
                bool rejected = false;
                try { resumed.Restore(fixture with { Seed = fixture.Seed + 1 }); }
                catch (InvalidDataException) { rejected = true; }
                Require(rejected, "resume rejects a changed schedule");
                resumed.Commit(block with { Index = block.Index + 1, Winners = [0, -1, 1, 0] });
                Require(resumed.Restore(fixture with { Index = fixture.Index + 1 }) == null,
                    "invalid attempt is retained separately and retried");
                bool conflict = false;
                try { resumed.Commit(block with { Winners = [1, 1, 0, 1] }); }
                catch (InvalidDataException) { conflict = true; }
                Require(conflict && resumed.Restore(fixture).Winners.SequenceEqual(block.Winners),
                    "a conflicting retry cannot overwrite committed results");
            }
            bool mismatch = false;
            try { using var changed = new OmegaDuelJournal(directory, "other-weights"); }
            catch (InvalidDataException) { mismatch = true; }
            Require(mismatch, "resume rejects changed inputs");
        }
        finally { Directory.Delete(directory, recursive: true); }
    }

    private static void CheckInterruptedCapture(string gameRoot, int cards, TrajectoryStepRecord row)
    {
        string temp = OmegaResearchRun.CreateRunDirectory(gameRoot, "contract-episode");
        try
        {
            using (var memory = new MemoryStream())
            using (var writer = new BinaryWriter(memory, System.Text.Encoding.UTF8, leaveOpen: true))
            {
                bool rejected = false;
                try { TrajectorySerializer.AppendMatchSteps(writer, [row], -1, cards); }
                catch (InvalidDataException) { rejected = true; }
                Require(rejected && memory.Length == 0, "undeclared nonterminal labels are rejected before writing");
                TrajectorySerializer.AppendMatchSteps(writer, [row], -1, cards, allowTruncated: true);
                var encoded = memory.ToArray();
                Require(encoded.AsSpan(0, 8).SequenceEqual("OTRAJ008"u8) && (encoded[23] & 12) == 12,
                    "truncated rows explicitly mask terminal-dependent heads");
            }
            using (var memory = new MemoryStream())
            using (var writer = new BinaryWriter(memory, System.Text.Encoding.UTF8, leaveOpen: true))
            {
                const int width = OmegaEncoder.MaxActions;
                var obs = row.Obs with
                {
                    ActionCount = width + 1,
                    ActionKinds = new byte[width + 1],
                    ActionSrcTokens = new byte[width + 1],
                    ActionDstTokens = new byte[width + 1],
                    LegalActionMask = Enumerable.Repeat(true, width + 1).ToArray(),
                    ActionFeatures = new float[(width + 1) * OmegaEncoder.ActionFeatureDim],
                };
                var target = new float[width + 1];
                target[width] = 1f;
                TrajectorySerializer.AppendMatchSteps(writer, [row with { Obs = obs, TargetPolicy = target,
                    PolicyTargetValid = true }], 0, cards);
                var bytes = memory.ToArray();
                int rowWidth = (bytes.Length - 20) / 2;
                Require(BitConverter.ToInt32(bytes, 16) == 2 && bytes[22] == width && bytes[22 + rowWidth] == 1
                    && (bytes[23] & 128) == 0 && (bytes[23 + rowWidth] & 128) == 128,
                    "wide offline catalog writes two pages with one decision head");
                int policyOffset = rowWidth - (16 + 2 * OmegaEncoder.MaxEntityTokens + cards + 4 * width);
                Require(BitConverter.ToSingle(bytes, 20 + rowWidth + policyOffset) == 1f,
                    "offline teacher target keeps the action in the second page");
            }
            string interrupted = Path.Combine(temp, "interrupted.otraj");
            string resumed = Path.Combine(temp, "resumed.otraj");
            string reference = Path.Combine(temp, "reference.otraj");
            int seedA = Seeds.Combine(919, 0), seedB = Seeds.Combine(919, 1);
            new OmegaTrajectoryShards(interrupted, cards).Commit(0, seedA, [row], 0);
            var recover = new OmegaTrajectoryShards(resumed, cards);
            Require(recover.Restore(0, seedA, interrupted) == 1 && recover.Restore(1, seedB, interrupted) == 0,
                "resume uses only atomically committed episodes");
            recover.Commit(1, seedB, [row], 1);
            recover.Assemble(2, 919);
            var complete = new OmegaTrajectoryShards(reference, cards);
            complete.Commit(1, seedB, [row], 1);
            complete.Commit(0, seedA, [row], 0);
            complete.Assemble(2, 919);
            Require(File.ReadAllBytes(reference).SequenceEqual(File.ReadAllBytes(resumed)),
                "assembled trajectories are byte-identical after recovery despite a different capture order");
            var teacherFrames = OmegaTeacherCorpus.ValidateFrames(reference, cards, 2, 919);
            Require(teacherFrames == (2, 2), "portable teacher corpora retain complete episode identities and row counts");
            bool changedTeacherSeedRejected = false;
            try { OmegaTeacherCorpus.ValidateFrames(reference, cards, 2, 920); }
            catch (InvalidDataException) { changedTeacherSeedRejected = true; }
            Require(changedTeacherSeedRejected, "teacher data cannot silently change its registered sampling seed");
            byte[] portable = File.ReadAllBytes(reference);
            File.WriteAllBytes(reference, portable[..^1]);
            bool partialTeacherRejected = false;
            try { OmegaTeacherCorpus.ValidateFrames(reference, cards, 2, 919); }
            catch (InvalidDataException) { partialTeacherRejected = true; }
            Require(partialTeacherRejected, "partial teacher episodes cannot be imported as completed CPU work");
            File.WriteAllBytes(reference, portable);
            string legacy = Path.Combine(temp, "legacy.otraj");
            var legacyShards = new OmegaTrajectoryShards(legacy, cards);
            legacyShards.Commit(0, seedA, [row with { Source = LabelSource.TacticalDrill }], 0);
            string legacyFrame = Path.Combine(legacy + ".episodes", "00000000.episode");
            var legacyBytes = File.ReadAllBytes(legacyFrame);
            "OTRAJ002"u8.CopyTo(legacyBytes);
            legacyBytes[23] &= 0xF3;
            File.WriteAllBytes(legacyFrame, legacyBytes);
            legacyShards.Assemble(1, 919);
            var upgraded = File.ReadAllBytes(legacy);
            Require(upgraded.AsSpan(0, 8).SequenceEqual("OTRAJ008"u8) && (upgraded[23] & 12) == 12,
                "legacy drill shards retain policy data with ambiguous outcome heads masked");
            string capture = Path.Combine(temp, "parallel-template.otraj");
            var templates = new OmegaTrajectoryShards(capture, cards, new { model = "frozen", seed = 919 });
            Parallel.For(0, 2, index =>
            {
                using var episode = templates.Capture(index, Seeds.Combine(919, index));
                TrajectorySerializer.AppendMatchSteps(episode.Writer, [row], index, cards);
            });
            templates.Assemble(2, 919);
            Require(File.ReadAllBytes(capture).SequenceEqual(File.ReadAllBytes(reference)),
                "parallel template episodes retain the serial byte order and logical identity");
            var templatesResume = new OmegaTrajectoryShards(Path.Combine(temp, "templates-resumed.otraj"), cards,
                new { model = "frozen", seed = 919 }, capture);
            Require(templatesResume.Restore(0, seedA) == 1, "capture identity permits matching episode recovery");
            bool identityRejected = false;
            try { _ = new OmegaTrajectoryShards(Path.Combine(temp, "changed.otraj"), cards, new { model = "changed", seed = 919 }, capture); }
            catch (InvalidDataException) { identityRejected = true; }
            Require(identityRejected, "capture identity rejects changed model inputs");
            var ownBag = new byte[cards]; ownBag[0] = 1;
            var foeBag = new byte[cards]; foeBag[1] = 1;
            var clean = row with { Obs = row.Obs with { OwnDeckBag = ownBag, ObservedOppBag = new byte[cards],
                CardIndices = Enumerable.Repeat((short)-1, OmegaEncoder.MaxEntityTokens).ToArray(),
                PadMask = Enumerable.Repeat(true, OmegaEncoder.MaxEntityTokens).ToArray() }, TrueOpponentHiddenBag = foeBag };
            var mechanism = new OmegaTrajectoryShards(Path.Combine(temp, "mechanism.otraj"), cards,
                excludedCores: [[0, 1]]);
            Require(mechanism.Commit(0, seedA, [clean], 0), "cards belonging to different players are not conflated into a held-out combo");
            ownBag = ownBag.ToArray(); ownBag[1] = 1;
            Require(!mechanism.Commit(1, seedB, [clean with { Obs = clean.Obs with { OwnDeckBag = ownBag } }], 0),
                "a generated or mutated held-out core excludes its complete episode from training");
            var strictCard = new OmegaTrajectoryShards(Path.Combine(temp, "unseen.otraj"), cards, excludedCores: [[1]]);
            Require(!strictCard.Commit(0, seedA, [clean], 0), "held-out card supervision is excluded even when it exists only in hidden ground truth");
        }
        finally { Directory.Delete(temp, recursive: true); }
    }

    private static void CheckV2Upgrades(
        ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool,
        OmegaEncoder encoder,
        ShadowverseFan.KernelV3.Packs.ConstructedDeck sampleDeck,
        MatchRunner runner,
        IReadOnlyList<PlayerAction> actions)
    {
        // 1. V4 特征契约 + S0 分页编码与审计
        Require(OmegaEncoder.EntityFeatureDim == 56 && OmegaEncoder.ActionFeatureDim == 28,
            "V4 feature contract is 56 entity and 28 action features");
        OmegaActionAudit.Reset();
        var paginated = encoder.EncodeMainPhasePaginated(runner, actions, 0, includeCanonicalKeys: true);
        Require(paginated.TotalLegalActions == actions.Count && paginated.CanonicalKeys.Length == actions.Count,
            "S0 paginated encoder preserves every legal action and canonical key");

        // 2. AlphaDefect 中后期焦灼局断点重采样池与可学习度权重
        var closePool = new OmegaCloseStatePool(capacity: 32, minTurn: 1, maxTurn: 20);
        Require(closePool.TryCapture(runner, 0, 0.50f, 777), "close-state pool captures valid midgame state");
        Require(!closePool.TryCapture(runner, 0, 0.05f, 778), "close-state pool rejects one-sided garbage-time state");
        Require(closePool.TrySampleResumedRunner(888, out var resumed, out var snap) && resumed != null && snap != null,
            "close-state pool resamples a fresh playable MatchRunner");
        var badClosePool = new OmegaCloseStatePool(capacity: 2);
        badClosePool.Store(snap with
        {
            SnapshotState = null,
            LazyRestore = new Lazy<OmegaCloseStatePool.CloseStateSnapshot>(() => null),
        });
        Require(!badClosePool.TrySampleSnapshot(888, out _) && badClosePool.Count == 0,
            "an invalid lazy restore is removed from the reservoir");
        badClosePool.Store(snap);
        Require(badClosePool.TrySampleSnapshot(888, out var pairedSnapshot) && pairedSnapshot.SampledCount >= 2,
            "a usable snapshot records reuse after an invalid slot is removed");
        var pairedFirst = OmegaCloseStatePool.ResumeSnapshot(pairedSnapshot, 888);
        var pairedSecond = OmegaCloseStatePool.ResumeSnapshot(pairedSnapshot, 888);
        Require(!ReferenceEquals(pairedFirst.State, pairedSecond.State)
                && OmegaClosePrefixes.StateHash(pairedFirst.State) == OmegaClosePrefixes.StateHash(pairedSecond.State),
            "paired continuations clone the same snapshot with the same shuffled deck order");

        // 2b. 跨轮残局前缀持久化异常注入测试：跨版本 EngineHash/RosterHash 拒载 + 篡改种子/状态哈希拒载
        CheckClosePrefixFaultInjection(pool, sampleDeck);

        // 3. S3 母子共享种子解耦 + 多卡联动包替换 + 第二驾驶员翻转检测
        int sA = OmegaDeckEditStudy.SharedParentChildSeed("exp-s3", 3, 2);
        int sB = OmegaDeckEditStudy.SharedParentChildSeed("exp-s3", 3, 2);
        int sC = OmegaDeckEditStudy.SharedParentChildSeed("exp-s3", 3, 3);
        Require(sA == sB && sA != sC, "S3 shared parent-child seed is deterministic and decoupled from deck keys");
        var cmp = OmegaDeckEditStudy.EvaluateWeightedImprovement(
            "exp-s3", "parent", "child",
            new[] { 0.6, 0.4 }, new[] { 0.50, 0.50 }, new[] { 0.60, 0.55 },
            new[] { 0.50, 0.50 }, new[] { 0.45, 0.45 });
        Require(cmp.WeightedDelta > 0.05 && cmp.RankingReversedBySecondPilot,
            "S3 weighted improvement and second-pilot ranking reversal detection work");

        // 4. S4 动态多轮 7-忠诚 + 1-流动生态质量守恒与职业底线约束
        var payoff = new double[7, 7];
        for (int i = 0; i < 7; i++)
            for (int j = 0; j < 7; j++)
                payoff[i, j] = i == j ? 0.5 : (((i - j + 7) % 7) <= 3 ? 0.58 : 0.42);
        var clans = Enumerable.Range(0, 7).ToArray();
        var floors = Enumerable.Repeat(0.04, 7).ToArray();
        var eco = OmegaRouteAnalysis.RunDynamicEcology(payoff, clans, floors, epochs: 10, inertiaEta: 0.4, classSwitchCost: 0.02, infoLag: 1);
        Require(eco.Trajectory.Length == 10 && eco.Trajectory.All(st => Math.Abs(st.TotalMass - 1.0) < 1e-6 && st.MaxClanDeviation < 1e-9),
            "S4 dynamic 8-group ecology preserves exact total mass and loyal clan floors");

        // 5. S1/S2 配对 bootstrap 95% 区间判定
        var bs = OmegaChallengeStudy.ComputePairedBootstrap(Enumerable.Repeat(0.08, 12).ToArray(), practicalMargin: 0.02);
        Require(bs.Status == "passed" && bs.CiLow95 > 0.02, "S1 paired bootstrap passes positive practical margin");
        Require(Math.Abs(OmegaChallengeStudy.ComputeSkillGap(0.62, 0.51) - 0.11) < 1e-9, "S2 skill_gap computes specialist minus universal");

        // 6. 227.md P1-1 战争迷雾隔离回归：固定公开观测与种子，替换对手真实暗手/牌库后 history 搜索根分布与动作完全一致
        var mockInf = new DeterministicFixtureInferencer(encoder.NumCards);
        var stateA = runner.State.CloneDeterminized(0, 1001, Array.Empty<(CardDef, double)>());
        var stateB = runner.State.CloneDeterminized(0, 9999, Array.Empty<(CardDef, double)>());
        // 强制改变 stateB 中对手暗牌库顺序/卡面（不触碰玩家 0 可见信息）
        if (stateB.Players[1].Deck.Count >= 2)
        {
            var tmp = stateB.Players[1].Deck[0];
            stateB.Players[1].Deck[0] = stateB.Players[1].Deck[^1];
            stateB.Players[1].Deck[^1] = tmp;
        }
        var runA = MatchRunner.AttachPlaying(stateA, runner);
        var runB = MatchRunner.AttachPlaying(stateB, runner);
        var actsA = Arena.SmartLegalActions(runA);
        var actsB = Arena.SmartLegalActions(runB);
        var histA = new OmegaHistoryPilot(encoder, mockInf, simulationBudget: 8, leafBatchSize: 2, maxSearchDepth: 2);
        var histB = new OmegaHistoryPilot(encoder, mockInf, simulationBudget: 8, leafBatchSize: 2, maxSearchDepth: 2);
        int pickA = histA.ChooseActionIndex(runA, actsA, 424242);
        int pickB = histB.ChooseActionIndex(runB, actsB, 424242);
        Require(pickA == pickB && histA.LastRootSamplingProbs.SequenceEqual(histB.LastRootSamplingProbs),
            "227 P1-1: OmegaHistoryPilot decision and root distribution must be invariant to opponent hidden cards");

        // 7. 227.md P1-5 换牌 EntityId 契约回归
        var mullIds = histA.Mulligan(stateA, 0);
        var handEntityIds = stateA.Players[0].Hand.Select(e => e.EntityId).ToHashSet();
        Require(mullIds.All(handEntityIds.Contains),
            "227 P1-5: OmegaHistoryPilot.Mulligan must return actual hand EntityIds, not slot indices");

        // 8. 227.md P1-3 精确采样分布回归（贪心返回 one-hot，温度缩放后严格归一）
        var greedyDist = OmegaHistoryPilot.BuildExactSamplingDistribution(new[] { 0.6f, 0.4f }, stochastic: false, temperature: 1.0f);
        Require(MathF.Abs(greedyDist[0] - 1f) < 1e-6f && MathF.Abs(greedyDist[1]) < 1e-6f,
            "227 P1-3: greedy sampling distribution must assign probability 1.0 to argmax");
        var tempDist = OmegaHistoryPilot.BuildExactSamplingDistribution(new[] { 0.6f, 0.4f }, stochastic: true, temperature: 0.5f);
        Require(MathF.Abs(tempDist[0] + tempDist[1] - 1f) < 1e-5f && tempDist[0] > 0.65f,
            "227 P1-3: temperature-scaled sampling distribution must sharpen and sum to 1");
    }

    private static void CheckClosePrefixFaultInjection(
        ShadowverseFan.KernelV3.Packs.CardPoolRuntime pool,
        ShadowverseFan.KernelV3.Packs.ConstructedDeck sampleDeck)
    {
        var view = pool.ToCardPoolView();
        var decks = new[] { sampleDeck, sampleDeck };
        int matchSeed = 918273;
        var state = pool.CreateBattleState(matchSeed, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        runner.StartWithProfiles(0, sampleDeck, ShadowverseFan.KernelV3.Packs.DeckRuleResolver.ResolveAndValidate(sampleDeck, view),
            sampleDeck, ShadowverseFan.KernelV3.Packs.DeckRuleResolver.ResolveAndValidate(sampleDeck, view));
        var trace = new OmegaReplayTrace();
        while (runner.PendingChoice is { } opening)
        {
            var pick = opening.Candidates.Take(opening.MinSelect).ToArray();
            trace.Choice(opening, pick, opening: true);
            Require(runner.SubmitChoice(opening.ChoiceId, pick), "fault-injection fixture opening choice failed");
        }
        for (int seat = 0; seat < 2; seat++)
        {
            trace.Mulligan(state, seat, []);
            runner.Mulligan(seat, []);
        }
        runner.ConfirmMulligan();
        string validHash = OmegaClosePrefixes.StateHash(state);
        var validPrefix = new ClosePrefix(1, matchSeed, 0, 0, 1, runner.ActivePlayer, 42, 0.5f, 100L, "0-1", validHash, trace.Events.ToArray());

        // 1. 合法前缀精确恢复（含手牌/牌库与追踪器）
        var (restored, trackers) = OmegaClosePrefixes.Restore(pool, view, decks, validPrefix);
        Require(OmegaClosePrefixes.StateHash(restored.State) == validHash && trackers.Length == 2,
            "OmegaClosePrefixes must restore identical state and trackers for valid prefix");

        // 2. 随机种子篡改异常注入必须拒绝
        bool seedRejected = false;
        try { OmegaClosePrefixes.Restore(pool, view, decks, validPrefix with { MatchSeed = matchSeed + 17 }); }
        catch (InvalidDataException) { seedRejected = true; }
        Require(seedRejected, "OmegaClosePrefixes must reject tampered MatchSeed");

        // 3. 状态哈希篡改（追踪器/手牌错位模拟）必须拒绝
        bool hashRejected = false;
        try { OmegaClosePrefixes.Restore(pool, view, decks, validPrefix with { StateHash = "tampered-hash" }); }
        catch (InvalidDataException) { hashRejected = true; }
        Require(hashRejected, "OmegaClosePrefixes must reject tampered StateHash");

        bool eventRejected = false;
        try { OmegaClosePrefixes.Restore(pool, view, decks, validPrefix with { Events = [null] }); }
        catch (InvalidDataException) { eventRejected = true; }
        Require(eventRejected, "invalid replay events must reach the recoverable close-state fallback");

        // 4. 跨版本 EngineHash / RosterHash 错配文件必须拒载
        string workDir = Path.Combine(Stage1SelfTest.FindGameRoot(), ".omega-work");
        Directory.CreateDirectory(workDir);
        string tempFile = Path.Combine(workDir, $"close-prefix-fault-{Guid.NewGuid():N}.json");
        try
        {
            var poolObj = new ClosePrefixPool("omega-close-prefix-v1", "engine-v1", "roster-v1", [validPrefix]);
            File.WriteAllText(tempFile, System.Text.Json.JsonSerializer.Serialize(poolObj, SearchSettings.JsonOptions));
            Require(OmegaClosePrefixes.Load(tempFile, "engine-v1", "roster-v1").Length == 1,
                "OmegaClosePrefixes.Load accepts matching engine and roster hash");
            bool engineRejected = false;
            try { OmegaClosePrefixes.Load(tempFile, "engine-v2", "roster-v1"); }
            catch (InvalidDataException) { engineRejected = true; }
            Require(engineRejected, "OmegaClosePrefixes.Load must reject mismatched EngineHash");
            bool rosterRejected = false;
            try { OmegaClosePrefixes.Load(tempFile, "engine-v1", "roster-v2"); }
            catch (InvalidDataException) { rosterRejected = true; }
            Require(rosterRejected, "OmegaClosePrefixes.Load must reject mismatched RosterHash");
        }
        finally
        {
            if (File.Exists(tempFile)) File.Delete(tempFile);
        }
    }

    private sealed class DeterministicFixtureInferencer(int numCards) : IOmegaInferencer
    {
        public int NumCards { get; } = numCards;
        public string BackendName => "DeterministicFixture";
        public string WeightFingerprint => "fixture-v2";
        public OmegaPrediction Evaluate(in EncodedObservation obs)
        {
            var logits = new float[obs.ActionCount];
            for (int i = 0; i < obs.ActionCount; i++) logits[i] = (obs.ActionCount - i) * 0.15f;
            var post = new float[NumCards];
            for (int c = 0; c < Math.Min(10, NumCards); c++) post[c] = 1.5f;
            return new OmegaPrediction(logits, 0.3f, 0.1f, 0.6f, 0.65f, post, new float[OmegaEncoder.MaxEntityTokens], new short[OmegaEncoder.MaxEntityTokens]);
        }
        public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch) => batch.Select(o => Evaluate(o)).ToArray();
        public void Dispose() { }
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
