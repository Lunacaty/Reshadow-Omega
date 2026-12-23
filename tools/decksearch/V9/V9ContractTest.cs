using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — Strict Engine Contract Verification (`--v9-contract-test`)
//
// Verifies Section 8 mandatory checks on real KernelV3 matches:
//   1. Observation fog-of-war invariance (shuffling hidden deck & swapping
//      opponent hidden hand yields byte-for-byte identical encoded tensors).
//   2. V9MatchWorld Fork invariance (both Mulligan/PendingChoice replay fork
//      and idle Playing CloneFastExact fork produce identical observations,
//      menus, and deterministic replay scores).
//   3. Guide unrevealed two-world invariance (identical public history under
//      two different hidden worlds produces identical action suggestions).
//   4. RuleGraphExporter round-trip JSON export & RulesDigest stability.
// ============================================================================

public static class V9ContractTest
{
    public static int Run()
    {
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var pool = V9WaveServer.LoadStandardPool(gameRoot);
        var roster = V9WaveServer.Load14DeckRoster(pool, gameRoot);
        var rootIds = roster.SelectMany(r => r.Deck.Cards.Select(e => e.cardId)).Distinct().ToArray();
        var graph = V9RuleGraphCompiler.Compile(pool, rootIds, permuteSeed: 0);

        string tmpGraph = Path.Combine(gameRoot, "..", "tools", "decksearch", "obj", $"v9_rule_graph_test_{Guid.NewGuid():N}.json");
        V9RuleGraphIndex ruleIndex;
        string exportedJsonText;
        try
        {
            ruleIndex = V9RuleGraphExporter.BuildIndexAndExportJson(graph, tmpGraph);
            bool fileOk = File.Exists(tmpGraph) && new FileInfo(tmpGraph).Length > 1000;
            if (!fileOk) throw new Exception("RuleGraph JSON export failed.");
            exportedJsonText = File.ReadAllText(tmpGraph);
        }
        finally
        {
            if (File.Exists(tmpGraph)) File.Delete(tmpGraph);
        }

        int passed = 0;
        int total = 8;

        // Test 1: Observation Fog-of-War Invariance (including full opponent card replacement!)
        {
            var w = new V9MatchWorld(pool, roster, graph, ruleIndex, cell: 0, gameSeed: 123456, extended:true);
            w.PrepareDecision();
            // Advance past mulligan into Playing phase
            for (int step = 0; step < 6 && !w.Stopped && (w.CurrentIsMulligan || w.Runner.Phase != MatchPhase.Playing); step++)
            {
                w.Apply(0);
                w.PrepareDecision();
            }
            var obsBefore = w.CurrentObs;
            int actor = w.CurrentActor;
            // Replace hidden opponent hand & deck with different cards from public pool via empty posterior!
            var det = w.State.CloneDeterminized(actor, 999888, opponentDeckPosterior: Array.Empty<(CardDef, double)>());
            var detRunner = ShadowverseFan.KernelV3.Battle.MatchRunner.AttachPlaying(det, w.Runner);
            var legalDet = Arena.LegalActions(detRunner);
            var tracker1 = new V9SeatTracker(actor, extended:true);
            var tracker2 = new V9SeatTracker(actor, extended:true);
            var obsClean = V9ObservationEncoder.EncodeMainPhase(w.State, actor, w.CurrentLegal, tracker1, graph, ruleIndex);
            var obsAfter = V9ObservationEncoder.EncodeMainPhase(det, actor, legalDet, tracker2, graph, ruleIndex);

            bool sameGlobal = obsClean.GlobalVec.SequenceEqual(obsAfter.GlobalVec);
            bool sameEntity = obsClean.EntityFeats.SequenceEqual(obsAfter.EntityFeats) && obsClean.EntityRules.SequenceEqual(obsAfter.EntityRules);
            bool sameActions = obsClean.ActionCount == obsAfter.ActionCount;
            bool sameLegal = obsClean.LegalFeats.SequenceEqual(obsAfter.LegalFeats);
            // Once an entity passes through a concealed region, global ID continuity is not evidence.
            var tracked=w.State.Players[actor].Hand.First();
            var oldRef=tracker1.GetOrAllocateLocalRef(tracked);
            var copied=tracker1.Clone();
            copied.DropInvisible(new System.Collections.Generic.HashSet<int>());
            var fresh=copied.GetOrAllocateLocalRef(tracked);
            bool reset=oldRef.Ref!=fresh.Ref && fresh.Version==1 && tracker1.GetOrAllocateLocalRef(tracked)==oldRef;
            bool ok = sameGlobal && sameEntity && sameActions && sameLegal && reset;
            Console.WriteLine($"[V9-Contract 1] Fog-of-War Observation Invariance: {(ok ? "PASS" : "FAIL")} | global={sameGlobal}, entity={sameEntity}, actions={sameActions}({obsBefore.ActionCount}), legal={sameLegal}");
            if (ok) passed++;
        }

        // Test 2: Mulligan Replay Fork & Idle Playing CloneFastExact Fork
        {
            var w = new V9MatchWorld(pool, roster, graph, ruleIndex, cell: 17, gameSeed: 777123, extended:true);
            w.PrepareDecision();
            bool mullOk = w.CurrentIsMulligan;
            var mullFork = w.Fork(forkSeed: 555111);
            bool mullSame = mullFork.ActionCount == w.ActionCount && mullFork.CurrentActor == w.CurrentActor;

            // Advance to idle Playing
            while (!w.Stopped && (w.CurrentIsMulligan || w.Runner.IsWaitingForInput || w.Runner.Phase != MatchPhase.Playing))
            {
                w.Apply(0);
                if (!w.PrepareDecision()) break;
            }
            var forkA = w.Fork(forkSeed: 888222);
            var forkB = w.Fork(forkSeed: 888222);
            bool playSame = forkA.ActionCount == forkB.ActionCount
                && forkA.CurrentObs.GlobalVec.SequenceEqual(forkB.CurrentObs.GlobalVec)
                && forkA.CurrentObs.LegalFeats.SequenceEqual(forkB.CurrentObs.LegalFeats);

            // Execute identical deterministic greedy playout on both forks and check identical scores
            for (int step = 0; step < 40 && !forkA.Stopped && !forkB.Stopped; step++)
            {
                forkA.Apply(0);
                forkB.Apply(0);
                forkA.PrepareDecision();
                forkB.PrepareDecision();
            }
            bool detPlay = forkA.StepsTaken == forkB.StepsTaken && forkA.Score(0) == forkB.Score(0);
            bool ok = mullOk && mullSame && playSame && detPlay;
            Console.WriteLine($"[V9-Contract 2] Mulligan Replay & Idle Exact Fork: {(ok ? "PASS" : "FAIL")} | mullFork={mullSame}, playFork={playSame}, detPlayout={detPlay}");
            if (ok) passed++;
        }

        // Test 3: Unrevealed Two-World Guide & Q-Estimate Invariance (TRUE opponent card replacement + reversed own deck!)
        {
            var w = new V9MatchWorld(pool, roster, graph, ruleIndex, cell: 24, gameSeed: 314159, extended:true);
            w.PrepareDecision();
            while (!w.Stopped && (w.CurrentIsMulligan || w.Runner.IsWaitingForInput || w.Runner.Phase != MatchPhase.Playing || w.ActionCount <= 1))
            {
                w.Apply(0);
                if (!w.PrepareDecision()) break;
            }
            var f1 = w.Fork(forkSeed: 1001);
            var f2 = w.CloneWithAltHiddenWorld(altHiddenSeed: 777666);
            int actor = f1.CurrentActor;

            var g1 = new V9Guide(graph, actor, seed: 4242, solverBudget: 120, maxTurnSpan: 1);
            var g2 = new V9Guide(graph, actor, seed: 4242, solverBudget: 120, maxTurnSpan: 1);
            int p1 = g1.SuggestAction(f1, studentPick: 0, allowExploreAlternative: true);
            int p2 = g2.SuggestAction(f2, studentPick: 0, allowExploreAlternative: true);
            int fb1 = g1.SuggestAction(f1, studentPick: -1, allowExploreAlternative: false);
            int fb2 = g2.SuggestAction(f2, studentPick: -1, allowExploreAlternative: false);
            var (ci1, q1) = g1.EstimateActionQValues(f1, new[] { 0, Math.Min(1, f1.ActionCount - 1) }, worldsPerAction: 2);
            var (ci2, q2) = g2.EstimateActionQValues(f2, new[] { 0, Math.Min(1, f2.ActionCount - 1) }, worldsPerAction: 2);
            bool qSame = ci1.Length >= 2 && ci1.SequenceEqual(ci2) && q1.SequenceEqual(q2);
            bool obsSame=f1.CurrentObs.EntityFeats.SequenceEqual(f2.CurrentObs.EntityFeats)
                && f1.CurrentObs.EntityRules.SequenceEqual(f2.CurrentObs.EntityRules)
                && f1.CurrentObs.EventFeats.SequenceEqual(f2.CurrentObs.EventFeats)
                && f1.CurrentObs.GlobalVec.SequenceEqual(f2.CurrentObs.GlobalVec)
                && f1.CurrentObs.LegalFeats.SequenceEqual(f2.CurrentObs.LegalFeats)
                && f1.CurrentObs.MaterialIdx.SequenceEqual(f2.CurrentObs.MaterialIdx);
            bool ok = obsSame && p1 == p2 && fb1 == fb2 && qSame && p1 >= 0 && p1 < f1.ActionCount;
            Console.WriteLine($"[V9-Contract 3] Unrevealed Two-World Guide & Q Invariance: {(ok ? "PASS" : "FAIL")} | actions={f1.ActionCount}, pick={p1}/{p2}, fb={fb1}/{fb2}, qSame={qSame}");
            if (ok) passed++;
        }

        // Test 4: RulesDigest, Zero-CardId JSON, & 14-Deck / 272-Train-Cell Alignment + 50/50 First-Player Balance
        {
            var decks = roster.Select(r => r.Deck).ToArray();
            var ordered = ShadowverseFan.DeckSearch.V8.V8BlindBenchHarness.OrderedCells(decks);
            var trainCells = ordered.Where(c =>
                ShadowverseFan.DeckSearch.V8.V8BlindBenchHarness.ComputeDeckPairSplit(decks[(c / 2) / 14], decks[(c / 2) % 14]) == "train").ToArray();
            int trainCount = trainCells.Length;
            int trainFirstCount = trainCells.Count(c => (c % 2) == 0);
            string rosterSha = ShadowverseFan.DeckSearch.V8.V8RouteArchive.Roster(decks);
            bool noCardIdLeak = !exportedJsonText.Contains("rule_id_map", StringComparison.Ordinal)
                && !exportedJsonText.Contains("card:", StringComparison.Ordinal);
            bool ok = roster.Count == 14 && trainCount == 272 && trainFirstCount == 136 && ruleIndex.RuleCount > 150
                && noCardIdLeak
                && string.Equals(rosterSha, V9WaveServer.ExpectedRosterHash, StringComparison.OrdinalIgnoreCase);
            Console.WriteLine($"[V9-Contract 4] Roster, Zero-CardId JSON & 50/50 Parity: {(ok ? "PASS" : "FAIL")} | decks={roster.Count}, trainCells={trainCount}(fp0={trainFirstCount}), rules={ruleIndex.RuleCount}, zeroCardIdJson={noCardIdLeak}");
            if (ok) passed++;
        }

        // Test 5: Choice-Prompt Menu Permutation Equivariance (No raw index leakage!)
        {
            var w = new V9MatchWorld(pool, roster, graph, ruleIndex, cell: 5, gameSeed: 98765, extended:true);
            w.PrepareDecision();
            bool isMull = w.CurrentIsMulligan && w.CurrentPrompt != null && w.ActionCount > 2;
            bool noIndexLeak = false;
            if (isMull)
            {
                // Reverse the menu choices and verify LegalFeats rows are exact reversals (zero raw index feature!)
                var revMenu = new ShadowverseFan.DeckSearch.V8.V8PromptMenu();
                revMenu.Choices.AddRange(w.CurrentPromptMenu.Choices.AsEnumerable().Reverse());
                var obsOrig = V9ObservationEncoder.EncodeChoicePrompt(w.State, w.CurrentActor, w.CurrentPrompt, w.CurrentPromptMenu, new V9SeatTracker(w.CurrentActor, extended:true), graph, ruleIndex);
                var obsRev = V9ObservationEncoder.EncodeChoicePrompt(w.State, w.CurrentActor, w.CurrentPrompt, revMenu, new V9SeatTracker(w.CurrentActor, extended:true), graph, ruleIndex);
                noIndexLeak = true;
                int A = obsOrig.ActionCount;
                for (int i = 0; i < A; i++)
                {
                    int ri = A - 1 - i;
                    for (int d = 0; d < V9ObservationEncoder.LegalDim; d++)
                    {
                        if (Math.Abs(obsOrig.LegalFeats[i * V9ObservationEncoder.LegalDim + d] - obsRev.LegalFeats[ri * V9ObservationEncoder.LegalDim + d]) > 1e-6f)
                        {
                            noIndexLeak = false;
                            break;
                        }
                    }
                    if (!noIndexLeak) break;
                }
            }
            Console.WriteLine($"[V9-Contract 5] Choice-Prompt Menu Permutation Equivariance: {(noIndexLeak ? "PASS" : "FAIL")} | isMull={isMull}, equivariant={noIndexLeak}");
            if (noIndexLeak) passed++;
        }

        V9PublicContract.Run(pool,roster,graph,ruleIndex);
        passed++;

        // Test 7: Simultaneous Mulligan Isolation, HandTracker Origin & Symbolic Rush/Evolve/ExtraPP Soundness
        {
            // 7a. Simultaneous Mulligan isolation: Seat 1's mulligan obs must be bit-for-bit identical
            //     regardless of what Seat 0 keeps vs returns during Seat 0's Mulligan!
            var wmKeep = new V9MatchWorld(pool, roster, graph, ruleIndex, cell: 3, gameSeed: 246810, extended: true);
            var wmToss = new V9MatchWorld(pool, roster, graph, ruleIndex, cell: 3, gameSeed: 246810, extended: true);
            wmKeep.PrepareDecision();
            wmToss.PrepareDecision();
            int keepIdx = Enumerable.Range(0, wmKeep.ActionCount).First(i => wmKeep.CurrentPromptMenu.Choices[i].Length == 0);
            int tossIdx = Enumerable.Range(0, wmToss.ActionCount).OrderByDescending(i => wmToss.CurrentPromptMenu.Choices[i].Length).First();
            wmKeep.Apply(keepIdx);
            wmToss.Apply(tossIdx);
            wmKeep.PrepareDecision();
            wmToss.PrepareDecision();
            bool mullIso = wmKeep.CurrentIsMulligan && wmToss.CurrentIsMulligan
                && wmKeep.CurrentActor == wmToss.CurrentActor
                && System.Text.Json.JsonSerializer.Serialize(wmKeep.CurrentObs)==System.Text.Json.JsonSerializer.Serialize(wmToss.CurrentObs);
            wmToss.State.Players[wmToss.CurrentActor].Deck.Reverse();
            var options=Enumerable.Range(0,wmKeep.ActionCount).Take(4).ToArray();
            var guide=new V9Guide(graph,wmKeep.CurrentActor,20261214);
            var left=guide.EstimateActionQValues(wmKeep,options);
            var right=guide.EstimateActionQValues(wmToss,options);
            mullIso &= left.ComparedIndices.Length==4 && left.ComparedIndices.SequenceEqual(right.ComparedIndices)
                && left.QValues.SequenceEqual(right.QValues) && left.QValues.All(float.IsFinite)
                && wmToss.Runner.Phase==MatchPhase.Mulligan && wmKeep.Runner.Phase==MatchPhase.Mulligan;

            // 7b. Symbolic Rush vs Storm, Evolve/SuperEvolve unlock turns, & First-Player Extra-PP guard
            var sym = new SymbolicWorldState
            {
                Rules = MatchRules.CreateStandard(),
                CurrentPlayerTurn = 3,
                IsSecondPlayer = false,
                CanActivateExtraPp = false,
                Ep = 2,
                Sep = 2,
            };
            var rushFlw = new SymbolicEntityState
            {
                Id = new EntityVersionId(10, 1, 1),
                CardId = 1,
                Kind = CardKind.Follower,
                Owner = ZoneScope.Self,
                Zone = ZoneRef.Board,
                Attack = 3,
                Life = 3,
                CanAttackFollower = true,
                CanAttackLeader = false,
                HasRush = true,
            };
            sym.Entities.Add(rushFlw);
            var atkLdrOp = graph.Operators.First(o => o.OperatorId == "core:attack_leader");
            var atkFlwOp = graph.Operators.First(o => o.OperatorId == "core:attack_follower");
            var evoOp = graph.Operators.First(o => o.OperatorId == "core:evolve");
            var sevoOp = graph.Operators.First(o => o.OperatorId == "core:super_evolve");

            bool rushOk = V9SymbolicConstraints.ValidateActionPreconditions(sym, atkFlwOp, rushFlw, null, out _)
                && !V9SymbolicConstraints.ValidateActionPreconditions(sym, atkLdrOp, rushFlw, null, out _);
            bool evoLockT3 = !V9SymbolicConstraints.ValidateActionPreconditions(sym, evoOp, rushFlw, null, out _)
                && !V9SymbolicConstraints.ValidateActionPreconditions(sym, sevoOp, rushFlw, null, out _);
            V9SymbolicConstraints.AdvanceAcrossOwnTurnBoundary(sym); // Turn 4 (first player)
            V9SymbolicConstraints.AdvanceAcrossOwnTurnBoundary(sym); // Turn 5 (first player)
            bool firstNoExtraPp = !sym.CanActivateExtraPp;
            bool evoUnlockT5 = V9SymbolicConstraints.ValidateActionPreconditions(sym, evoOp, rushFlw, null, out _)
                && !V9SymbolicConstraints.ValidateActionPreconditions(sym, sevoOp, rushFlw, null, out _);
            V9SymbolicConstraints.AdvanceAcrossOwnTurnBoundary(sym); // Turn 6
            V9SymbolicConstraints.AdvanceAcrossOwnTurnBoundary(sym); // Turn 7
            bool sevoUnlockT7 = V9SymbolicConstraints.ValidateActionPreconditions(sym, sevoOp, rushFlw, null, out _);

            bool ok = mullIso && rushOk && evoLockT3 && firstNoExtraPp && evoUnlockT5 && sevoUnlockT7;
            Console.WriteLine($"[V9-Contract 7] Mulligan Isolation & Symbolic Soundness: {(ok ? "PASS" : "FAIL")} | mullIso={mullIso}, rush={rushOk}, evoLock={evoLockT3}/{evoUnlockT5}/{sevoUnlockT7}, fpNoExtraPp={firstNoExtraPp}");
            if (ok) passed++;
        }

        V9AuditContract.Run(pool,roster,graph,ruleIndex);
        passed++;
        sw.Stop();
        Console.WriteLine($"[V9-Contract] Summary: {passed}/{total} passed in {sw.Elapsed.TotalMilliseconds:F1}ms.");
        return passed == total ? 0 : 1;
    }
}
