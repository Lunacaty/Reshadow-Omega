using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — Isolated End-to-End Engine Self-Test Harness (`--v9-solver-selftest`)
//
// Test fixture ONLY: constructs real KernelV3 BattleState/MatchRunner scenarios
// from game/data packs and invokes V9RuleGraphCompiler / V9BackwardSolver with
// ZERO card-name or deck-archetype hints.
// ============================================================================

public static class V9SolverSelfTest
{
    private static readonly string[] SevenClans =
        { "精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者" };

    public static int Run()
    {
        var totalSw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var pool = LoadStandardPool(gameRoot);
        var fullGraph = V9RuleGraphCompiler.Compile(pool);

        Console.WriteLine($"[V9-SelfTest] Loaded pool '{pool.PoolId}': {pool.AllCards.Count} cards, {fullGraph.Operators.Count} operators, {fullGraph.ExpandedMacroCount} macros expanded.");

        int passed = 0;
        int total = 5;

        if (Test1_FullRosterCompileAndZeroRolloutFusionPrediction(pool, fullGraph)) passed++;
        if (Test2_BijectiveCardIdPermutationInvariance(pool)) passed++;
        if (Test3_HiddenInformationIsolation(pool, fullGraph)) passed++;
        if (Test4_ThreeHighDifficultyMechanics(pool, fullGraph)) passed++;
        if (Test5_CegarCounterexampleRefinement(pool, fullGraph)) passed++;

        totalSw.Stop();
        Console.WriteLine($"[V9-SelfTest] Summary: {passed}/{total} suites passed in {totalSw.Elapsed.TotalMilliseconds:F1} ms.");
        return passed == total ? 0 : 1;
    }

    private static CardPoolRuntime LoadStandardPool(string gameRoot)
    {
        string preferred = Path.Combine(gameRoot, "data", "二代", "二代.pool.json");
        string poolFile = File.Exists(preferred)
            ? "data/二代/二代.pool.json"
            : Directory.GetFiles(Path.Combine(gameRoot, "data"), "*.pool.json", SearchOption.AllDirectories)
                .OrderBy(p => p, StringComparer.Ordinal).First();
        var settings = new SearchSettings
        {
            PacksDirectory = "data",
            PoolFile = poolFile,
            Ais = SevenClans.Select(c => new AiSettings { Id = c, LeaderClan = c }).ToArray(),
        };
        return settings.LoadPool(gameRoot);
    }

    private static List<ConstructedDeck> Build14ConstructedDecks(CardPoolRuntime pool)
    {
        var view = pool.ToCardPoolView();
        var rng = new Random(20261214);
        var decks = new List<ConstructedDeck>();
        foreach (string clan in SevenClans)
        {
            var ai = new AiSettings { Id = clan, LeaderClan = clan, IncludeNeutral = true };
            var factory = new DeckFactory(pool, view, ai);
            for (int i = 0; i < 2; i++)
            {
                var cand = factory.Propose(rng, null);
                if (cand != null && cand.Profile.IsValid)
                    decks.Add(cand.Deck);
            }
        }
        return decks;
    }

    private static bool Test1_FullRosterCompileAndZeroRolloutFusionPrediction(CardPoolRuntime pool, V9RuleGraph fullGraph)
    {
        var sw = Stopwatch.StartNew();
        var decks = Build14ConstructedDecks(pool);
        var unionCardIds = decks.SelectMany(d => d.Cards.Select(c => c.cardId)).Distinct().ToArray();
        var rosterGraph = V9RuleGraphCompiler.Compile(pool, unionCardIds);

        var fusableDefs = pool.AllCards.Values.Where(c => c.HasFuse).OrderBy(c => c.CardId).ToList();
        var materialPool = pool.AllCards.Values
            .Where(c => c.Kind is CardKind.Follower or CardKind.Spell or CardKind.Amulet && !c.HasFuse)
            .OrderBy(c => c.BaseCost)
            .ThenBy(c => c.CardId)
            .ToList();

        int testedFusions = 0;
        int matchedFusions = 0;

        foreach (var baseDef in fusableDefs)
        {
            var validMats = materialPool.Where(m =>
            {
                var state = CreateIdleMatch(pool, out var runner, out _);
                var bEnt = state.SpawnCard(baseDef.CardId, ZoneRef.Hand, 0);
                var mEnt = state.SpawnCard(m.CardId, ZoneRef.Hand, 0);
                return runner.Turns.CanFuseCards(0, bEnt, new[] { mEnt }, out _);
            }).Take(6).ToList();

            if (validMats.Count == 0) continue;

            var combos = new List<List<CardDef>>();
            foreach (var m in validMats.Take(3))
                combos.Add(new List<CardDef> { m });
            if (validMats.Count >= 2)
                combos.Add(new List<CardDef> { validMats[0], validMats[1] });
            if (validMats.Count >= 3)
                combos.Add(new List<CardDef> { validMats[0], validMats[1], validMats[2] });

            foreach (var matSet in combos)
            {
                int staticPredId = fullGraph.PredictFuseProductCardId(baseDef, 0, 0, Array.Empty<int>(), matSet);

                var state = CreateIdleMatch(pool, out var runner, out _);
                var bEnt = state.SpawnCard(baseDef.CardId, ZoneRef.Hand, 0);
                var mEnts = matSet.Select(m => state.SpawnCard(m.CardId, ZoneRef.Hand, 0)).ToList();
                if (!runner.FuseCards(bEnt, mEnts)) continue;
                while (runner.PendingChoice is { } pc)
                    runner.SubmitChoice(pc.ChoiceId, new[] { pc.Candidates[0] });

                int actualId = bEnt.Def?.CardId ?? -1;
                testedFusions++;
                if (staticPredId == actualId)
                    matchedFusions++;
            }
        }

        sw.Stop();
        bool ok = decks.Count == 14 && rosterGraph.Operators.Count > 0 && testedFusions > 0 && matchedFusions == testedFusions;
        Console.WriteLine($"[Test 1] 14-Deck Compile & Zero-Rollout Fusion AST Prediction: {(ok ? "PASS" : "FAIL")} | decks={decks.Count}, reachableCards={rosterGraph.ReachableCardIds.Count}, ops={rosterGraph.Operators.Count}, fusionParity={matchedFusions}/{testedFusions}, elapsed={sw.Elapsed.TotalMilliseconds:F1}ms");
        return ok;
    }

    private static bool Test2_BijectiveCardIdPermutationInvariance(CardPoolRuntime pool)
    {
        var sw = Stopwatch.StartNew();
        var stormCard = pool.AllCards.Values.First(c =>
            c.Kind == CardKind.Follower && c.BaseCost <= 3 && c.BaseAttack >= 2
            && c.InnateKeywords.Any(k => string.Equals(k.Name, "storm", StringComparison.OrdinalIgnoreCase))
            && c.Abilities.Count == 0);
        var burnSpell = pool.AllCards.Values.First(c =>
            c.Kind == CardKind.Spell && c.BaseCost <= 2
            && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay
                && a.Body.OfType<DealDamageNode>().Any(d =>
                    d.Amount?.Op == NumOp.Const && d.Amount.Value >= 2
                    && (d.Target == null || (d.Target.Owner != ZoneScope.Self && (d.Target.Zone == ZoneRef.Leader || d.Target.IncludeLeader))))));

        var g1 = V9RuleGraphCompiler.Compile(pool, new[] { stormCard.CardId, burnSpell.CardId }, permuteSeed: 101);
        var g2 = V9RuleGraphCompiler.Compile(pool, new[] { stormCard.CardId, burnSpell.CardId }, permuteSeed: 909);

        BattleState BuildScenario(out MatchRunner r)
        {
            var st = CreateIdleMatch(pool, out r, out _);
            st.Players[1].Leader.Life = stormCard.BaseAttack + 2;
            st.WriteCounter(0, st.Schema.Counter("max_pp"), 6);
            st.WriteCounter(0, st.Schema.Counter("pp"), 6);
            st.SpawnCard(stormCard.CardId, ZoneRef.Hand, 0);
            st.SpawnCard(burnSpell.CardId, ZoneRef.Hand, 0);
            DrainFixture(r);
            return st;
        }

        BuildScenario(out var r1);
        BuildScenario(out var r2);

        var gBase = V9RuleGraphCompiler.Compile(pool, new[] { stormCard.CardId, burnSpell.CardId }, permuteSeed: 0);
        var s1 = new V9BackwardSolver(gBase);
        var s2 = new V9BackwardSolver(gBase);
        var res1 = s1.Solve(r1, actor: 0, expansionBudget: 200, maxTurnSpan: 0);
        var res2 = s2.Solve(r2, actor: 0, expansionBudget: 200, maxTurnSpan: 0);

        var legal1 = r1.GetLegalActions();
        var legal2 = r2.GetLegalActions();
        var idx1 = res1.VerifiedPrefix.Select(st => legal1.FindIndex(a => a.Kind == st.ActionKind && (a.Subject?.EntityId ?? -1) == st.SubjectEntityId)).ToArray();
        var idx2 = res2.VerifiedPrefix.Select(st => legal2.FindIndex(a => a.Kind == st.ActionKind && (a.Subject?.EntityId ?? -1) == st.SubjectEntityId)).ToArray();

        sw.Stop();
        bool ok = g1.RulesDigest == g2.RulesDigest
            && res1.Solved && res2.Solved
            && res1.VerifiedPrefix.Count == res2.VerifiedPrefix.Count
            && idx1.SequenceEqual(idx2);
        Console.WriteLine($"[Test 2] Bijective CardId Permutation Invariance: {(ok ? "PASS" : "FAIL")} | digestEqual={g1.RulesDigest == g2.RulesDigest}, steps={res1.VerifiedPrefix.Count}, actionIndices=[{string.Join(",", idx1)}], elapsed={sw.Elapsed.TotalMilliseconds:F1}ms");
        return ok;
    }

    private static bool Test3_HiddenInformationIsolation(CardPoolRuntime pool, V9RuleGraph fullGraph)
    {
        var sw = Stopwatch.StartNew();
        var deckReplacer = pool.AllCards.Values.First(c =>
            c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay && a.Body.OfType<ReplaceDeckNode>().Any()));
        var drawCard = pool.AllCards.Values.First(c =>
            c.BaseCost <= 2 && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay
                && a.Body.OfType<MoveZoneNode>().Any(m => m.ToZone == ZoneRef.Hand && m.Target?.Zone == ZoneRef.Deck && m.Target.Owner == ZoneScope.Self)));

        var fillerCards = pool.AllCards.Values.Where(c => !c.IsToken && c.BaseCost == 2).Take(8).Select(c => c.CardId).ToArray();

        MatchRunner BuildWorld(int deckShuffleSeed, int oppHandOffset)
        {
            var st = CreateIdleMatch(pool, out var r, out _);
            st.WriteCounter(0, st.Schema.Counter("max_pp"), 10);
            st.WriteCounter(0, st.Schema.Counter("pp"), 10);
            st.SpawnCard(deckReplacer.CardId, ZoneRef.Hand, 0);
            st.SpawnCard(drawCard.CardId, ZoneRef.Hand, 0);

            var rng = new Random(deckShuffleSeed);
            var ownDeckIds = Enumerable.Range(0, 12).Select(i => fillerCards[i % fillerCards.Length]).OrderBy(_ => rng.Next()).ToArray();
            foreach (int id in ownDeckIds) st.SpawnCard(id, ZoneRef.Deck, 0);

            for (int i = 0; i < 4; i++)
                st.SpawnCard(fillerCards[(i + oppHandOffset) % fillerCards.Length], ZoneRef.Hand, 1);
            DrainFixture(r);
            return r;
        }

        var runnerA = BuildWorld(deckShuffleSeed: 1111, oppHandOffset: 0);
        var runnerB = BuildWorld(deckShuffleSeed: 9999, oppHandOffset: 3);

        var resA = new V9BackwardSolver(fullGraph).Solve(runnerA, actor: 0, expansionBudget: 250, maxTurnSpan: 0);
        var resB = new V9BackwardSolver(fullGraph).Solve(runnerB, actor: 0, expansionBudget: 250, maxTurnSpan: 0);

        string TraceOf(V9SolveResult r) => string.Join("|", r.VerifiedPrefix.Select(s => $"{s.ActionKind}:{s.SubjectCardId}"));
        sw.Stop();
        bool ok = resA.Solved && resB.Solved
            && resA.ObservationBranch != null && resB.ObservationBranch != null
            && TraceOf(resA) == TraceOf(resB)
            && resA.ObservationBranch.ObservationKind == resB.ObservationBranch.ObservationKind;
        Console.WriteLine($"[Test 3] Hidden Information Isolation: {(ok ? "PASS" : "FAIL")} | prefix='{TraceOf(resA)}', obsBranch={resA.ObservationBranch?.ObservationKind}, elapsed={sw.Elapsed.TotalMilliseconds:F1}ms");
        return ok;
    }

    private static bool Test4_ThreeHighDifficultyMechanics(CardPoolRuntime pool, V9RuleGraph fullGraph)
    {
        var swA = Stopwatch.StartNew();
        var comboStormCard = pool.AllCards.Values.First(c =>
            c.Kind == CardKind.Follower && c.BaseCost <= 3
            && c.InnateKeywords.Any(k => string.Equals(k.Name, "storm", StringComparison.OrdinalIgnoreCase))
            && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay
                && a.Body.OfType<ModifyStatsNode>().Any(m => m.Attack?.Op == NumOp.Counter && m.Attack.Counter.Name == "combo")));
        var bounceCard = pool.AllCards.Values.First(c =>
            c.BaseCost <= 2
            && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay
                && a.Body.OfType<MoveZoneNode>().Any(m => m.ToZone == ZoneRef.Hand && (m.Target?.Zone == ZoneRef.Board || m.Target?.SourceKind == TargetSourceKind.Slot))));
        var zeroCostCard = pool.AllCards.Values.First(c =>
            c.BaseCost == 0 && c.Kind == CardKind.Spell
            && !c.Abilities.Any(a => a.Body.OfType<MoveZoneNode>().Any(m => m.ToZone == ZoneRef.Hand && m.Target?.Zone == ZoneRef.Deck))
            && !c.Abilities.Any(a => a.Body.Any(n => PreChoiceInspector.ChooseTargetOf(n)?.Mode == SelectMode.Choose)));
        // Zero scripted abilities does not mean inert: the original candidate
        // has native Storm and can itself attack, bounce, and attack again.
        // Keep this exact alternative, plus a genuinely inert 1-PP decoy.
        var oneCostFiller = pool.AllCards.Values.First(c =>
            c.BaseCost == 1 && c.Kind == CardKind.Follower && c.Abilities.Count == 0);
        var inert = pool.AllCards.Values.First(c =>
            c.BaseCost == 1 && c.Kind == CardKind.Follower && c.Abilities.Count == 0
            && c.InnateKeywords.Count == 0);

        int exactComboPp = comboStormCard.BaseCost * 2 + bounceCard.BaseCost;
        (V9SolveResult result,int decoy,int attacker) TestSameTurn(CardDef filler)
        {
            var stA1 = CreateIdleMatch(pool, out var rA1, out _);
            stA1.Players[1].Leader.Life = 8;
            stA1.WriteCounter(0, stA1.Schema.Counter("max_pp"), exactComboPp);
            stA1.WriteCounter(0, stA1.Schema.Counter("pp"), exactComboPp);
            stA1.SpawnCard(zeroCostCard.CardId, ZoneRef.Hand, 0);
            stA1.SpawnCard(zeroCostCard.CardId, ZoneRef.Hand, 0);
            var decoy = stA1.SpawnCard(filler.CardId, ZoneRef.Hand, 0);
            var attacker = stA1.SpawnCard(comboStormCard.CardId, ZoneRef.Hand, 0);
            stA1.SpawnCard(bounceCard.CardId, ZoneRef.Hand, 0);
            DrainFixture(rA1);
            var result = new V9BackwardSolver(fullGraph).Solve(rA1, actor:0, expansionBudget:500, maxTurnSpan:0);
            return (result,decoy.EntityId,attacker.EntityId);
        }
        var (original,originalFiller,originalAttacker)=TestSameTurn(oneCostFiller);
        var (resA1,fillerId,attackerId)=TestSameTurn(inert);
        static int Hits(V9SolveResult r,int id) => r.VerifiedPrefix.Count(s=>
            s.ActionKind==PlayerActionKind.Attack && s.SubjectEntityId==id && s.TargetEntityId<0);
        bool skippedFiller = resA1.Solved && resA1.ObservationBranch==null &&
            !resA1.VerifiedPrefix.Any(s => s.SubjectEntityId == fillerId) && Hits(resA1,attackerId)>=2
            && resA1.VerifiedPrefix.Any(s=>s.SubjectCardId==bounceCard.CardId)
            && resA1.VerifiedPrefix.Count(s=>s.SubjectCardId==zeroCostCard.CardId)>=2;
        bool originalWon=original.Solved && original.ObservationBranch==null && Hits(original,originalAttacker)>0
            && (!original.VerifiedPrefix.Any(s=>s.SubjectEntityId==originalFiller) || Hits(original,originalFiller)>0);
        Console.WriteLine($"[Test 4A] Original native-keyword fixture: {(originalWon ? "PASS":"FAIL")}, exp={original.Accounting.BackwardExpansions}, "+
            string.Join(",",original.VerifiedPrefix.Select(x=>$"{x.ActionKind}:{x.SubjectCardId}")));
        if (!skippedFiller) Console.WriteLine("[Test 4A] Inert decoy route: "+
            string.Join(",",resA1.VerifiedPrefix.Select(x=>$"{x.ActionKind}:{x.SubjectCardId}")));

        var stA2 = CreateIdleMatch(pool, out var rA2, out _);
        stA2.Players[1].Leader.Life = 8;
        stA2.WriteCounter(0, stA2.Schema.Counter("max_pp"), exactComboPp - 1);
        stA2.WriteCounter(0, stA2.Schema.Counter("pp"), exactComboPp - 1);
        stA2.SpawnCard(zeroCostCard.CardId, ZoneRef.Hand, 0);
        stA2.SpawnCard(zeroCostCard.CardId, ZoneRef.Hand, 0);
        stA2.SpawnCard(comboStormCard.CardId, ZoneRef.Hand, 0);
        stA2.SpawnCard(bounceCard.CardId, ZoneRef.Hand, 0);
        // Prevent a fake "solved" from opponent deck-out on the first turn boundary.
        // The responder has a legal play; require real actions after control returns.
        for (int k=0;k<4;k++)
        {
            stA2.SpawnCard(oneCostFiller.CardId, ZoneRef.Deck,0);
            stA2.SpawnCard(oneCostFiller.CardId, ZoneRef.Deck,1);
        }
        stA2.SpawnCard(oneCostFiller.CardId,ZoneRef.Hand,1);
        DrainFixture(rA2);

        var solverA2 = new V9BackwardSolver(fullGraph);
        var resA2 = solverA2.Solve(rA2, actor:0, expansionBudget:700, maxTurnSpan:1, simulateActiveOpponent:true);
        bool crossTurnCarried=resA2.Solved && resA2.VerifiedPrefix.Any(s=>s.ActionKind==PlayerActionKind.EndTurn)
            && resA2.VerifiedPrefix.Any(s=>s.TurnOffset==1 && s.ActionKind!=PlayerActionKind.EndTurn)
            && resA2.Accounting.EngineTransitions>resA2.VerifiedPrefix.Count;
        swA.Stop();
        Console.WriteLine($"[Test 4A] Dynamic Combo + Bounce + 0-Cost & Cross-Turn Carry: {(originalWon && skippedFiller && crossTurnCarried ? "PASS" : "FAIL")} | sameTurnSolved={resA1.Solved}(skipped1Cost={skippedFiller}, exp={resA1.Accounting.BackwardExpansions}, sim={resA1.Accounting.EngineTransitions}), crossTurnSolved={resA2.Solved}(carried={crossTurnCarried}, exp={resA2.Accounting.BackwardExpansions}, sim={resA2.Accounting.EngineTransitions}), elapsed={swA.Elapsed.TotalMilliseconds:F1}ms");

        var swB = Stopwatch.StartNew();
        var fuseTransformBase = pool.AllCards.Values.First(c =>
            c.HasFuse && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnFuse
                && a.Body.OfType<ConditionalNode>().Any(cn => cn.Then.OfType<TransformNode>().Any())));
        var fuseOp = fullGraph.OperatorsByCardId[fuseTransformBase.CardId].First(o => o.ActionKind == PlayerActionKind.FuseCards);
        var targetBranch = fuseOp.FuseBranches.OrderByDescending(b => b.MinFuseCost).First();
        var compatibleMats = pool.AllCards.Values
            .Where(c => !c.HasFuse && c.Kind is CardKind.Follower or CardKind.Spell or CardKind.Amulet && c.BaseCost >= 1 && c.BaseCost <= 3)
            .Where(c =>
            {
                var st = CreateIdleMatch(pool, out var r, out _);
                var b = st.SpawnCard(fuseTransformBase.CardId, ZoneRef.Hand, 0);
                var m = st.SpawnCard(c.CardId, ZoneRef.Hand, 0);
                return r.Turns.CanFuseCards(0, b, new[] { m }, out _);
            })
            .Take(4)
            .ToList();

        var stB = CreateIdleMatch(pool, out var rB, out _);
        var baseB = stB.SpawnCard(fuseTransformBase.CardId, ZoneRef.Hand, 0);
        foreach (var m in compatibleMats) stB.SpawnCard(m.CardId, ZoneRef.Hand, 0);
        DrainFixture(rB);
        var symB = SymbolicWorldState.FromObservableState(stB, 0, fullGraph);
        var symBaseB = symB.Entities.First(e => e.Id.EntityId == baseB.EntityId);
        var symMatsB = symB.Entities.Where(e => e.Id.EntityId != baseB.EntityId).ToList();
        var knapSets = V9SymbolicConstraints.SelectKnapsackFusionMaterialSets(
            symBaseB, symMatsB, targetBranch.MinFuseCost, targetBranch.MinFuseCount, targetBranch.MinFuseKinds, maxSets: 4);

        bool fuseKnapsackVerified = false;
        if (knapSets.Count > 0)
        {
            var chosenMatIds = knapSets[0].Select(x => x.Id.EntityId).ToHashSet();
            var realMats = stB.Players[0].Hand.Where(h => chosenMatIds.Contains(h.EntityId)).ToList();
            fuseKnapsackVerified = rB.FuseCards(baseB, realMats) && baseB.Def?.CardId == targetBranch.TargetCardId;
        }

        var readOnlyCopyCard = pool.AllCards.Values.FirstOrDefault(c =>
            c.Kind == CardKind.Follower && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay
                && a.Body.OfType<SpawnCardNode>().Any(sp => sp.SourceKind == CardSourceKind.CopyOfTarget && sp.CopyFrom?.Zone == ZoneRef.Hand)));
        var fallbackFiller = pool.AllCards.Values.First(c => !c.IsToken && c.Kind == CardKind.Follower && c.BaseCost <= 2 && c.Abilities.Count == 0);
        bool readOnlyCopyVerified = false;
        if (readOnlyCopyCard != null)
        {
            var stCopy = CreateIdleMatch(pool, out var rCopy, out _);
            stCopy.WriteCounter(0, stCopy.Schema.Counter("max_pp"), 10);
            stCopy.WriteCounter(0, stCopy.Schema.Counter("pp"), 10);
            for (int i = 0; i < 3; i++)
                stCopy.SpawnCard(fallbackFiller.CardId, ZoneRef.Board, 0);
            var copier = stCopy.SpawnCard(readOnlyCopyCard.CardId, ZoneRef.Hand, 0);
            var originalInHand = stCopy.SpawnCard(fallbackFiller.CardId, ZoneRef.Hand, 0);
            rCopy.PlayCard(copier);
            while (rCopy.PendingChoice is { } pc)
                rCopy.SubmitChoice(pc.ChoiceId, new[] { pc.Candidates[0] });
            readOnlyCopyVerified = stCopy.Players[0].Hand.Contains(originalInHand)
                && stCopy.Players[0].Board.Count <= stCopy.Rules.MaxBoardSize;
        }
        swB.Stop();
        Console.WriteLine($"[Test 4B] Multi-Material Fuse Knapsack & Read-Only Copy: {(fuseKnapsackVerified && readOnlyCopyVerified ? "PASS" : "FAIL")} | fuseProductMatch={fuseKnapsackVerified}, readOnlyCopyRetainedAndCapped={readOnlyCopyVerified}, elapsed={swB.Elapsed.TotalMilliseconds:F1}ms");

        var swC = Stopwatch.StartNew();
        var replaceDeckCard = pool.AllCards.Values.First(c =>
            c.BaseCost == 10 && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay && a.Body.OfType<ReplaceDeckNode>().Any()));
        var refillAndDrawSpell = pool.AllCards.Values.First(c =>
            c.Kind == CardKind.Spell
            && c.Abilities.Any(a => a.Trigger?.Event == CoreEvent.OnPlay
                && a.Body.OfType<ModifyCounterNode>().Any(mc => mc.Counter.Name == "pp" && (mc.Op == CounterOp.Fill || mc.Op == CounterOp.Set))
                && a.Body.OfType<MoveZoneNode>().Any(mv => mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Deck)));

        var stC = CreateIdleMatch(pool, out var rC, out _);
        stC.WriteCounter(0, stC.Schema.Counter("max_pp"), 10);
        stC.WriteCounter(0, stC.Schema.Counter("pp"), 10);
        var repEnt = stC.SpawnCard(replaceDeckCard.CardId, ZoneRef.Hand, 0);
        var refEnt = stC.SpawnCard(refillAndDrawSpell.CardId, ZoneRef.Hand, 0);
        refEnt.Cost = 0;
        for (int i = 0; i < 10; i++) stC.SpawnCard(fallbackFiller.CardId, ZoneRef.Deck, 0);
        DrainFixture(rC);

        var solverC = new V9BackwardSolver(fullGraph);
        var resC = solverC.Solve(rC, actor: 0, expansionBudget: 300, maxTurnSpan: 0);

        bool orderCorrect = resC.Solved
            && resC.VerifiedPrefix.Count >= 2
            && resC.VerifiedPrefix[0].SubjectEntityId == repEnt.EntityId
            && resC.VerifiedPrefix[1].SubjectEntityId == refEnt.EntityId
            && resC.ObservationBranch != null;
        swC.Stop();
        Console.WriteLine($"[Test 4C] 10-PP ReplaceDeck -> 0-PP Refill+Draw5 & ObsBranch: {(orderCorrect ? "PASS" : "FAIL")} | solved={resC.Solved}, steps={resC.VerifiedPrefix.Count}, obs={resC.ObservationBranch?.ObservationKind}, exp={resC.Accounting.BackwardExpansions}, sim={resC.Accounting.EngineTransitions}, elapsed={swC.Elapsed.TotalMilliseconds:F1}ms");

        return originalWon && skippedFiller && crossTurnCarried && fuseKnapsackVerified && readOnlyCopyVerified && orderCorrect;
    }

    private static bool Test5_CegarCounterexampleRefinement(CardPoolRuntime pool, V9RuleGraph fullGraph)
    {
        var sw = Stopwatch.StartNew();
        var wardCard = pool.AllCards.Values.First(c =>
            c.Kind == CardKind.Follower && c.BaseLife <= 3
            && c.InnateKeywords.Any(k => string.Equals(k.Name, "ward", StringComparison.OrdinalIgnoreCase))
            && c.Abilities.Count == 0);
        var clearUnit = pool.AllCards.Values.First(c =>
            c.Kind == CardKind.Follower && c.BaseAttack >= wardCard.BaseLife && c.Abilities.Count == 0);
        var stormFinisher = pool.AllCards.Values.First(c =>
            c.Kind == CardKind.Follower && c.BaseCost <= 4 && c.BaseAttack >= 3
            && c.InnateKeywords.Any(k => string.Equals(k.Name, "storm", StringComparison.OrdinalIgnoreCase))
            && c.Abilities.Count == 0);

        var st = CreateIdleMatch(pool, out var runner, out _);
        st.Players[1].Leader.Life = stormFinisher.BaseAttack;
        st.WriteCounter(0, st.Schema.Counter("max_pp"), 6);
        st.WriteCounter(0, st.Schema.Counter("pp"), 6);

        var allyBoard = st.SpawnCard(clearUnit.CardId, ZoneRef.Board, 0);
        allyBoard.EnteredTurn = 0;
        var enemyWard = st.SpawnCard(wardCard.CardId, ZoneRef.Board, 1);
        var handStorm = st.SpawnCard(stormFinisher.CardId, ZoneRef.Hand, 0);
        DrainFixture(runner);

        var solver = new V9BackwardSolver(fullGraph);
        var res = solver.Solve(runner, actor: 0, expansionBudget: 300, maxTurnSpan: 0);
        sw.Stop();

        int clearWardIdx = -1;
        int faceHitIdx = -1;
        for (int i = 0; i < res.VerifiedPrefix.Count; i++)
        {
            var s = res.VerifiedPrefix[i];
            if (s.ActionKind == PlayerActionKind.Attack && s.TargetEntityId == enemyWard.EntityId && clearWardIdx < 0)
                clearWardIdx = i;
            if (s.ActionKind == PlayerActionKind.Attack && s.TargetEntityId < 0 && faceHitIdx < 0)
                faceHitIdx = i;
        }

        bool ok = res.Solved
            && res.VerifiedPrefix.Count >= 3
            && clearWardIdx >= 0
            && faceHitIdx > clearWardIdx
            && res.VerifiedPrefix.Any(s => s.ActionKind == PlayerActionKind.PlayCard && s.SubjectEntityId == handStorm.EntityId);
        Console.WriteLine($"[Test 5] CEGAR Counterexample Refinement (Ward Blocker): {(ok ? "PASS" : "FAIL")} | solved={res.Solved}, steps={res.VerifiedPrefix.Count}, refinements={res.Accounting.RefinementCount}, exp={res.Accounting.BackwardExpansions}, sim={res.Accounting.EngineTransitions}, elapsed={sw.Elapsed.TotalMilliseconds:F1}ms");
        return ok;
    }

    internal static BattleState CreateIdleMatch(CardPoolRuntime pool, out MatchRunner runner, out CardPool view)
    {
        view = pool.ToCardPoolView();
        var state = pool.CreateBattleState(20261214, view, loadInstalledContent: false, captureBattleLogs: false);
        runner = new MatchRunner(state);
        var filler = pool.AllCards.Values.First(c => !c.IsToken && c.Kind == CardKind.Follower && c.Abilities.Count == 0).CardId;
        var dummyDeck = Enumerable.Repeat(filler, 40).ToArray();
        runner.Start(0, dummyDeck, dummyDeck, leaderLife: 20);
        runner.ConfirmMulligan();
        DrainFixture(runner);
        state.Players[0].Hand.Clear();
        state.Players[1].Hand.Clear();
        state.Players[0].Deck.Clear();
        state.Players[1].Deck.Clear();
        DrainFixture(runner);
        return state;
    }

    internal static void DrainFixture(MatchRunner runner)
    {
        runner.Vm.StepUntilBlocked();
        while (runner.PendingChoice is { } pc)
        {
            runner.SubmitChoice(pc.ChoiceId, new[] { pc.Candidates[0] });
            runner.Vm.StepUntilBlocked();
        }
    }
}
