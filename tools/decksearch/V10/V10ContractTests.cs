using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

internal static class V10ContractTests
{
    public static int Run()
    {
        V10ActionOption P(V10ActionStep kind, int id) => new(kind, id, 0);
        var cases = new (int, V10ActionOption[])[]
        {
            (0, Array.Empty<V10ActionOption>()),
            (1, new[] { P(V10ActionStep.Mulligan, 51) }),
            (2, new[] { P(V10ActionStep.Mulligan, 51), P(V10ActionStep.Mulligan, 52) }),
            (3, new[] { P(V10ActionStep.Target, 52), P(V10ActionStep.Target, 51) }),
            (4, new[] { P(V10ActionStep.Target, 51), P(V10ActionStep.Target, 52) }),
            (5, new[] { P(V10ActionStep.Material, 51), P(V10ActionStep.Material, 52) }),
            (6, new[] { P(V10ActionStep.Material, 51), P(V10ActionStep.Material, 53) }),
            (7, new[] { P(V10ActionStep.Mode, 51) }),
        };
        AssertCoverage(cases);
        AssertCoverage(new[] { (0, new[] { P(V10ActionStep.Target, 1) }), (1, new[] { P(V10ActionStep.Target, 1) }) });
        AssertCoverage(Enumerable.Range(0, 80)
            .Select(i => (i, new[] { P(V10ActionStep.Main, i) })).ToArray());
        var mode = new V10ActionOption(V10ActionStep.Mode, 3, 0, EntityIndex: 9, ModeId: 3);
        var adapter = new V10ActionAdapter(new[] { (0, new[]{mode}),
            (1, new[]{mode, P(V10ActionStep.Mode, 1)}) });
        if (adapter.Options.Single().NativeIndex != -1 || adapter.Options.Single().ProductRule != -1 ||
            adapter.Options.Single().IsChosen || adapter.Pick(0) != null)
            throw new InvalidOperationException("Incomplete option exposed a leaf or was marked chosen.");
        if (adapter.Prefix.Single().ModeId != 3 || adapter.Prefix.Single().EntityIndex != 9 ||
            !adapter.Prefix.Single().IsChosen || adapter.Prefix.Single().IsAction ||
            !adapter.Options.Any(o => o.Step == V10ActionStep.Stop && o.NativeIndex == 0))
            throw new InvalidOperationException("Mode, chosen prefix, or legal STOP was lost.");

        AssertV10HistoryRejectsOverflow();
        Console.WriteLine("V10 4096 exact history and explicit overflow: PASS");
        AssertEventWindowBounded();
        AssertLiveIncrementalAndLeaderFeatures();
        Console.WriteLine("V10 action contracts passed: exact leaves, ordered picks, visible mode prefix, dynamic width, bounded events, incremental AR equivalence, leader redirect.");
        return 0;
    }

    private static void AssertV10HistoryRejectsOverflow()
    {
        var tracker = new V9.V9SeatTracker(0, extended: true, exactTimeline: true);
        const int cap = 4096;
        void Write(int i) => tracker.RecordVisibleEvent(0, 1 + i / 20, 1, null, null,
            1, 0, 0, 0, 0, 0, false, false, i, -1);
        for (int i = 0; i < cap; i++) Write(i);
        bool rejected = false;
        try { Write(cap); }
        catch (InvalidOperationException ex) when (ex.Message.Contains("visible history exceeded"))
        { rejected = true; }
        if (!rejected || tracker.Events.Count != cap || tracker.EventSubjectRules.Count != cap ||
            tracker.EventTargetRules.Count != cap || tracker.EventSubjectRules[0] != 0 ||
            tracker.EventSubjectRules[^1] != cap - 1)
            throw new InvalidDataException("V10 history dropped an event or mutated after reaching its exact cap.");
    }
    private static void AssertEventWindowBounded()
    {
        var tracker = new V9.V9SeatTracker(0, extended: true);
        for (int i = 0; i < 300; i++)
            tracker.RecordVisibleEvent(0, 1 + i / 20, 1, null, null, 1, 0, 0, 0, 0, 0, false, false, i, -1);
        if (tracker.Events.Count != V9.V9SeatTracker.MaxExtendedEvents)
            throw new InvalidOperationException($"Expected bounded window {V9.V9SeatTracker.MaxExtendedEvents}, got {tracker.Events.Count}.");
        if (tracker.Archive.Count != 0)
            throw new InvalidOperationException($"Expected empty Archive, got {tracker.Archive.Count}.");
        if (tracker.EventSubjectRules[0] != 300 - V9.V9SeatTracker.MaxExtendedEvents || tracker.EventSubjectRules[^1] != 299)
            throw new InvalidOperationException("Sliding event window dropped wrong end.");
    }

    private static void AssertLiveIncrementalAndLeaderFeatures()
    {
        var root = Stage1SelfTest.FindGameRoot();
        var pool = V9.V9WaveServer.LoadStandardPool(root);
        V9.V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster = V9.V9WaveServer.Load14DeckRoster(pool, root, Path.Combine(root, "build", "decks", "ladder-sv2-01"));
        var graph = V9.V9RuleGraphCompiler.Compile(pool, roster.SelectMany(x => x.Deck.Cards.Select(c => c.cardId)).Distinct().ToArray(), permuteSeed: 0);
        var index = V9.V9RuleGraphExporter.BuildIndexOnly(graph);
        var catalog = pool.ToCardPoolView();

        var failures = new List<string>();
        void Check(string name, Action test)
        {
            try { test(); Console.WriteLine($"V10 {name}: PASS"); }
            catch (Exception ex)
            {
                failures.Add($"{name}: {ex.Message}");
                Console.Error.WriteLine($"V10 {name}: FAIL: {ex}");
            }
        }
        Check("native unpaid cancel (synthetic definitions)", () =>
        {
        // A legal card with native play variants opens a reversible pre-action.
        var cancelWorld = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0,
            gameSeed: 202612171, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
        while (cancelWorld.PrepareDecision(true, false) && cancelWorld.CurrentIsMulligan)
        {
            int keep = cancelWorld.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
            if (keep < 0 || !cancelWorld.Apply(keep)) throw new InvalidDataException("Cancel fixture mulligan failed.");
        }
        int cancelActor = cancelWorld.CurrentActor;
        // Follow KernelV3's ChoosePlayVariant regression: register synthetic definitions in this fixture only. The actual
        // MatchRunner must create the pending choice; no prompt is fabricated.
        CardDef variant;
        {
            const int sourceId = 96920001, formA = 96920002, formB = 96920003;
            CardDef F(int id, string name) => new CardDef
                { CardId = id, Name = name, Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 };
            cancelWorld.State.RegisterCard(F(formA, "Cancel form A"));
            cancelWorld.State.RegisterCard(F(formB, "Cancel form B"));
            variant = new CardDef { CardId = sourceId, Name = "Cancel source fixture", Kind = CardKind.Follower,
                BaseCost = 1, BaseAttack = 1, BaseLife = 1, PlayVariants = new[] { new PlayVariant(formA), new PlayVariant(formB) } };
            cancelWorld.State.RegisterCard(variant);
        }
        var ppKey = cancelWorld.State.Schema.Counter("pp");
        cancelWorld.State.WriteCounter(cancelActor, ppKey, 10);
        var variantCard = cancelWorld.State.CreateEntity(variant.CardId, ZoneRef.Hand, cancelActor);
        int eventsBefore = cancelWorld.State.EventLog.Count;
        int ppBefore = cancelWorld.State.ReadCounter(cancelActor, ppKey);
        if (!cancelWorld.Runner.PlayCard(variantCard) || cancelWorld.Runner.PreAction == null ||
            !cancelWorld.PrepareDecision(true, true) || cancelWorld.CurrentPrompt?.CanCancel != true)
            throw new InvalidDataException("Expected native unpaid cancellable play-variant prompt.");
        if (new V10ActionAdapter(cancelWorld).Options.Any(o => o.Step == V10ActionStep.Cancel))
            throw new InvalidDataException("Native/legacy contract exposed opt-in CANCEL by default.");
        var cancelAdapter = new V10ActionAdapter(cancelWorld, enableCancel: true);
        int cancelSlot = Enumerable.Range(0, cancelAdapter.Options.Count)
            .Single(i => cancelAdapter.Options[i].Step == V10ActionStep.Cancel);
        if (cancelAdapter.Pick(cancelSlot).HasValue || !cancelAdapter.CommittedCancel ||
            !cancelWorld.ApplyPendingCancel() || cancelWorld.Runner.PendingChoice != null ||
            cancelWorld.State.EventLog.Count != eventsBefore || cancelWorld.State.ReadCounter(cancelActor, ppKey) != ppBefore ||
            !cancelWorld.State.Players[cancelActor].Hand.Any(c => c.EntityId == variantCard.EntityId))
            throw new InvalidDataException("Unpaid cancellation committed a play, altered PP, or emitted a game event.");

        });
        Check("native incremental/menu parity including paid rejection", () =>
        {
        // Deterministic Kernel fixture, not a natural roster-card trigger.
        (V9.V9MatchWorld World, int[] Material) BurialWorld(bool reverseHidden)
        {
            var w = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 202612170,
                extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
            while (w.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) && w.CurrentIsMulligan)
            {
                int keep = w.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
                if (keep < 0 || !w.Apply(keep)) throw new InvalidDataException("Burial fixture mulligan failed.");
            }
            int actor = w.CurrentActor;
            var me = w.State.Players[actor];
            var foe = w.State.Players[1 - actor];
            if (me.Board.Count != 0 || me.Hand.Count > 6 || foe.Deck.Count < 2)
                throw new InvalidDataException("Unexpected burial fixture initial state.");
            var hiddenOrder = foe.Deck.Select(c => c.Def.CardId).ToArray();
            if (hiddenOrder.SequenceEqual(Enumerable.Reverse(hiddenOrder)))
                throw new InvalidDataException("Burial fixture has no hidden-order contrast.");
            if (reverseHidden) foe.Deck.Reverse();
            var follower = me.Deck.Concat(me.Hand).First(c => c.Def.Kind == CardKind.Follower);
            me.Hand.Clear(); // isolate the declared three legal burial materials from the random opening hand
            var source = w.State.CreateEntity(follower.Def.CardId, ZoneRef.Board, actor);
            var materials = Enumerable.Range(0, 3)
                .Select(k => { var e = w.State.CreateEntity(follower.Def.CardId, ZoneRef.Hand, actor); e.Cost += k + 1; return e.EntityId; }).ToArray();
            w.Runner.Vm.PushBody(new EffectNode[] { new BurialRiteNode { Count = NumExpr.Const(2), OutSlot = "$buried" } },
                new VmScope { Controller = actor, Owner = ZoneScope.Self, Source = EntityRef.From(source) });
            w.Runner.Vm.StepUntilBlocked();
            if (w.Runner.PendingChoice is not { MinSelect: 2, MaxSelect: 2 } ||
                !w.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
                throw new InvalidDataException("BurialRite did not produce its native exact-two pending choice.");
            if (!w.CurrentPrompt.Candidates.Order().SequenceEqual(materials.Order()))
                throw new InvalidDataException($"Burial fixture candidates=[{string.Join(",",w.CurrentPrompt.Candidates)}] expected=[{string.Join(",",materials)}].");
            if (V9.V9MatchWorld.Ordered(w.CurrentPrompt, w.Runner))
                throw new InvalidDataException("Burial fixture unexpectedly uses ordered targets.");
            static string PairKey(int[] c) => string.Join(",",c.Order());
            var oracle = V9.V9MatchWorld.FullMenu(w.CurrentPrompt, w.Runner).Choices
                .Select(PairKey).Order().ToArray();
            var leaves = EnumerateIncrementalChoices(w);
            var arPairs = leaves.Select(PairKey).Distinct().Order().ToArray();
            if (oracle.Length != 3 || leaves.Count != 6 || !arPairs.SequenceEqual(oracle))
                throw new InvalidDataException($"Burial pairs mismatch: candidates=[{string.Join(",",w.CurrentPrompt.Candidates)}]; native_pairs={oracle.Length}; AR_paths={leaves.Count}; missing=[{string.Join(";",oracle.Except(arPairs))}]; extra=[{string.Join(";",arPairs.Except(oracle))}]; paths=[{string.Join(";",leaves.Select(x=>string.Join(",",x)))}].");
            foreach(var group in leaves.GroupBy(PairKey))
            {
                var pair=group.ToArray();
                if(pair.Length!=2 || pair.Any(c=>c.Length!=2 || c[0]==c[1]) ||
                    !pair[0].SequenceEqual(Enumerable.Reverse(pair[1])))
                    throw new InvalidDataException("Each native burial pair must commit once in each click order.");
            }
            return (w, materials);
        }

        var burialA = BurialWorld(false);
        var burialB = BurialWorld(true);
        if (new V10ActionAdapter(burialA.World, enableCancel: true).Options.Any(o => o.Step == V10ActionStep.Cancel))
            throw new InvalidDataException("A committed Kernel pending effect exposed V10 cancellation.");
        int actorA = burialA.World.CurrentActor;
        if (actorA != burialB.World.CurrentActor ||
            CompareRole(burialA.World, burialB.World, new int[burialA.World.State.Players[actorA].Hand.Count]) < 1)
            throw new InvalidDataException("Burial fixture did not compare an incomplete native prefix.");
        void SubmitBurial(V9.V9MatchWorld w, int[] ids, int left, bool reverse=false)
        {
            var ad = new V10ActionAdapter(w);
            int? commit = null;
            var picks = ids.Where(x => x != left).Order().ToArray();
            if(reverse) Array.Reverse(picks);
            foreach (int id in picks)
            {
                int slot = Enumerable.Range(0, ad.Options.Count).Single(i => ad.Options[i].Value == id);
                commit = ad.Pick(slot);
            }
            if (!commit.HasValue || ad.CommittedChoice == null ||
                !ad.CommittedChoice.Order().SequenceEqual(ids.Where(x => x != left).Order()) ||
                !w.Apply(commit.Value, false, null, ad.CommittedChoice))
                throw new InvalidDataException("Burial fixture did not commit the selected legal pair.");
            var hand = w.State.Players[actorA].Hand;
            if (!hand.Any(c => c.EntityId == left) ||
                hand.Any(c => ids.Contains(c.EntityId) && c.EntityId != left) ||
                w.State.Players[actorA].DestroyedThisMatch.Count != 2)
                throw new InvalidDataException("Burial physical effects differed from chosen pair.");
        }
        SubmitBurial(burialA.World, burialA.Material, burialA.Material[2]);
        SubmitBurial(burialB.World, burialB.Material, burialB.Material[2], reverse:true);
        var burialC = BurialWorld(false);
        SubmitBurial(burialC.World, burialC.Material, burialC.Material[1]);

        // 1. Incremental Mulligan (multi-select PendingChoice) order-independence & equivalence
        var mullWorldFull = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261217, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
        var mullWorldInc = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261217, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
        if (!mullWorldFull.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) ||
            !mullWorldInc.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
            throw new InvalidOperationException("Failed to prepare mulligan equivalence test.");
        var fullMullSigs = mullWorldFull.CurrentPromptMenu.Choices
            .Select(c => string.Join(",", c.Select(id => mullWorldFull.State.Players[mullWorldFull.CurrentActor].Hand.First(e => e.EntityId == id).Def.CardId).Order()))
            .Distinct().Order().ToArray();
        var incMullSigs = EnumerateIncrementalChoices(mullWorldInc)
            .Select(c => string.Join(",", c.Select(id => mullWorldInc.State.Players[mullWorldInc.CurrentActor].Hand.First(e => e.EntityId == id).Def.CardId).Order()))
            .Distinct().Order().ToArray();
        if (!fullMullSigs.SequenceEqual(incMullSigs))
            throw new InvalidOperationException($"Incremental mulligan multiset choices ({incMullSigs.Length}) differ from FullMenu ({fullMullSigs.Length}).");
        var mullProbeAd = new V10ActionAdapter(mullWorldInc);
        for (int s = 0; s < mullProbeAd.Options.Count; s++)
            if (mullProbeAd.Options[s].NativeIndex != -1 || mullProbeAd.NativeIndicesAt(s).Length != 0)
                throw new InvalidOperationException("Incremental mulligan option leaked placeholder NativeIndex/NativeIndices.");
        if (mullWorldInc.CurrentObs.SummarySnapshot.Length != 16 || mullWorldInc.CurrentObs.SummarySnapshot.Any(v => v != 0f))
            throw new InvalidOperationException("SummarySnapshot must be 16-dim zero placeholder.");

        // 1b. Order-independent unordered multiselect + visible-equivalence symmetry merging + RecordVisibleBinding full selection
        {
            var symWorld = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261221, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
            while (symWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) && symWorld.CurrentIsMulligan)
            {
                int keep = symWorld.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
                if (keep < 0 || !symWorld.Apply(keep)) throw new InvalidDataException("Symmetry fixture mulligan failed.");
            }
            int sActor = symWorld.CurrentActor;
            var sMe = symWorld.State.Players[sActor];
            var sampleFollower = sMe.Deck.Concat(sMe.Hand).First(c => c.Def.Kind == CardKind.Follower);
            sMe.Hand.Clear();
            // Two identical copies of sampleFollower + one discounted copy + one distinct follower
            var copy1 = symWorld.State.CreateEntity(sampleFollower.Def.CardId, ZoneRef.Hand, sActor);
            var copy2 = symWorld.State.CreateEntity(sampleFollower.Def.CardId, ZoneRef.Hand, sActor);
            var discounted = symWorld.State.CreateEntity(sampleFollower.Def.CardId, ZoneRef.Hand, sActor);
            discounted.Cost = Math.Max(0, discounted.Cost + 2);
            var otherFollower = sMe.Deck.First(c => c.Def.Kind == CardKind.Follower && c.Def.CardId != sampleFollower.Def.CardId);
            var distinctCopy = symWorld.State.CreateEntity(otherFollower.Def.CardId, ZoneRef.Hand, sActor);
            var srcEnt = symWorld.State.CreateEntity(sampleFollower.Def.CardId, ZoneRef.Board, sActor);
            symWorld.Runner.Vm.PushBody(new EffectNode[] { new BurialRiteNode { Count = NumExpr.Const(2), OutSlot = "$buried" } },
                new VmScope { Controller = sActor, Owner = ZoneScope.Self, Source = EntityRef.From(srcEnt) });
            symWorld.Runner.Vm.StepUntilBlocked();
            if (!symWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true) || symWorld.CurrentPrompt == null)
                throw new InvalidDataException("Failed to prepare symmetry/unordered multiselect fixture.");
            var symAd = new V10ActionAdapter(symWorld);
            if (symAd.Options.Count != 4 || symAd.Options.Any(o => o.Multiplicity != 1))
                throw new InvalidOperationException("Visible copies were merged without a behavioral equivalence proof.");
            int firstSlot = Enumerable.Range(0,symAd.Options.Count).Single(i=>symAd.Options[i].Value==distinctCopy.EntityId);
            if (symAd.Pick(firstSlot) != null)
                throw new InvalidOperationException("Unordered multiselect committed after 1st of 2 picks.");
            if (symAd.Options.Count != 3 || !symAd.Options.Any(o=>o.Value==copy2.EntityId) || !symAd.Options.Any(o=>o.Value==discounted.EntityId))
                throw new InvalidOperationException("An unselected physical candidate was hidden.");
            int? symLeaf = symAd.Pick(Enumerable.Range(0,symAd.Options.Count).Single(i=>symAd.Options[i].Value==copy1.EntityId));
            if (!symLeaf.HasValue || symAd.CommittedChoice == null || symAd.CommittedChoice.Length != 2 ||
                !symAd.CommittedChoice.Contains(distinctCopy.EntityId) || !symAd.CommittedChoice.Contains(copy1.EntityId))
                throw new InvalidOperationException("Unordered multiselect did not commit both chosen entities.");
            if (!symWorld.Apply(symLeaf.Value, false, null, symAd.CommittedChoice))
                throw new InvalidOperationException("Failed to apply unordered multiselect choice.");
            // Verify RecordVisibleBinding recorded ALL 2 selected entities (not just 1)
            if (!symWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
                throw new InvalidOperationException("Failed to prepare post-discard decision.");
            var postObs = symWorld.CurrentObs;
            int bindEvents = 0;
            bool sawCountTwo = false;
            for (int evi = 0; evi < postObs.EventCount; evi++)
            {
                int eoff = evi * V9.V9ObservationEncoder.EventDim;
                if (postObs.EventFeats[eoff + 15] > 0.5f)
                {
                    if (postObs.EventFeats[eoff + 28] > 0.75f && Math.Abs(postObs.EventFeats[eoff + 24] - 0.5f) < 1e-4f)
                        sawCountTwo = true;
                    else if (Math.Abs(postObs.EventFeats[eoff + 28] - 0.5f) < 1e-4f)
                        bindEvents++;
                }
            }
            if (!sawCountTwo || bindEvents < 2)
                throw new InvalidOperationException($"RecordVisibleBinding did not record all selected entities (sawCountTwo={sawCountTwo}, bindEvents={bindEvents}).");
        }

        // 2. Leader redirect_damage_to_enemy_leader visibility (EntityFeats[off + 95])
        var leaderWorld = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261218, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
        leaderWorld.State.Players[1].Leader.Keywords.Add(leaderWorld.State.Schema.Keyword("redirect_damage_to_enemy_leader"));
        if (!leaderWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
            throw new InvalidOperationException("Failed to prepare leader feature test.");
        var lobs = leaderWorld.CurrentObs;
        bool sawOwnLeader = false, sawOppRedirect = false;
        for (int i = 0; i < lobs.EntityCount; i++)
        {
            int off = i * V9.V9ObservationEncoder.EntityDim;
            if (lobs.EntityFeats[off + 60] <= 0f) continue;
            bool isSelf = lobs.EntityFeats[off + 7] > 0f;
            float redir = lobs.EntityFeats[off + 95];
            if (isSelf) { if (redir != 0f) throw new InvalidOperationException("Own leader unexpectedly marked redirect."); sawOwnLeader = true; }
            else { if (redir != 1f) throw new InvalidOperationException("Opponent leader missing redirect_damage_to_enemy_leader at slot 95."); sawOppRedirect = true; }
        }
        if (!sawOwnLeader || !sawOppRedirect)
            throw new InvalidOperationException("Leader rows missing from observation.");

        // 3. Incremental FuseCards equivalence against Arena.LegalActions (including >8 materials)
        (V9.V9MatchWorld World, RuntimeEntity Host) FuseWorld(int materialCount)
        {
            var w = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 202612190 + materialCount,
                extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
            while (w.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) && w.CurrentIsMulligan)
            {
                int keep = w.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
                if (keep < 0 || !w.Apply(keep)) throw new InvalidDataException("Fuse fixture mulligan failed.");
            }
            int actor = w.CurrentActor;
            var me = w.State.Players[actor];
            var follower = me.Deck.Concat(me.Hand).First(c => c.Def.Kind == CardKind.Follower);
            me.Hand.Clear();
            w.State.RegisterCard(new CardDef { CardId = 998112, Name = "TestFuseHost", Kind = CardKind.Follower, BaseCost = 2, BaseAttack = 2, BaseLife = 2, HasFuse = true });
            var host = w.State.CreateEntity(998112, ZoneRef.Hand, actor);
            for (int m = 0; m < materialCount; m++)
            {
                var mat = w.State.CreateEntity(follower.Def.CardId, ZoneRef.Hand, actor);
                mat.Cost = m + 1;
                if (mat.Zone != ZoneRef.Hand)
                {
                    w.State.Players[actor].Cemetery.Remove(mat);
                    mat.Zone = ZoneRef.Hand;
                    me.Hand.Add(mat);
                }
            }
            if (!w.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
                throw new InvalidDataException("Failed to prepare FuseCards decision.");
            return (w, host);
        }

        var (fw4, host4) = FuseWorld(4);
        var nativeFuse4 = Arena.LegalActions(fw4.Runner)
            .Where(a => a.Kind == KernelV3.Battle.PlayerActionKind.FuseCards)
            .Select(a => $"{a.Subject.EntityId}:{string.Join(",", a.Materials.Select(m => m.EntityId).Order())}")
            .Order().ToArray();
        var incFuse4 = EnumerateIncrementalFuses(fw4)
            .Select(a => $"{a.Subject.EntityId}:{string.Join(",", a.Materials.Select(m => m.EntityId).Order())}")
            .Distinct().Order().ToArray();
        if (nativeFuse4.Length != 15 || !nativeFuse4.SequenceEqual(incFuse4))
            throw new InvalidOperationException($"Incremental FuseCards ({incFuse4.Length}) differ from Arena.LegalActions ({nativeFuse4.Length}).");

        // Verify incremental FuseCards commit updates fuse_count accurately
        var fuseAd = new V10ActionAdapter(fw4);
        int fuseRootSlot = Enumerable.Range(0, fuseAd.Options.Count).Single(i => fuseAd.Options[i].ActionKind == (int)KernelV3.Battle.PlayerActionKind.FuseCards);
        if (fuseAd.Pick(fuseRootSlot) != null) throw new InvalidOperationException("Fuse root unexpectedly committed immediately.");
        if (fuseAd.Pick(0) != null) throw new InvalidOperationException("First fuse material unexpectedly committed immediately.");
        int secondMatSlot = Enumerable.Range(0, fuseAd.Options.Count).First(i => fuseAd.Options[i].Step == V10ActionStep.Material);
        if (fuseAd.Pick(secondMatSlot) != null) throw new InvalidOperationException("Second fuse material unexpectedly committed immediately.");
        int stopFuseSlot = Enumerable.Range(0, fuseAd.Options.Count).Single(i => fuseAd.Options[i].Step == V10ActionStep.Stop);
        int? fuseLeaf = fuseAd.Pick(stopFuseSlot);
        if (!fuseLeaf.HasValue || fuseAd.CommittedFuse == null || fuseAd.CommittedFuse.Materials.Count != 2 ||
            !fw4.Apply(fuseLeaf.Value, replay: false, fuseAd.CommittedFuse, fuseAd.CommittedChoice) ||
            fw4.State.ReadEntityCounter(host4, fw4.State.Schema.Counter("fuse_count")) != 2)
            throw new InvalidOperationException("Incremental FuseCards commit did not execute 2-material fusion properly.");

        // 3b. Dynamic FuseCards ProductRule & product stats recalculation across 2+ materials + SelectMode & Attack arithmetic checks
        {
            var realFuseCards = pool.AllCards.Values
                .Where(c => c.HasFuse && graph.CompiledCards.ContainsKey(c.CardId))
                .Where(c => c.Abilities != null && c.Abilities.Any(ab => ab?.Trigger?.Event == CoreEvent.OnFuse))
                .ToList();
            bool verifiedDynamicFuse = false;
            foreach (var fHostDef in realFuseCards)
            {
                var w = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261222, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
                while (w.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) && w.CurrentIsMulligan)
                {
                    int keep = w.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
                    if (keep < 0 || !w.Apply(keep)) throw new InvalidDataException("Dynamic fuse mulligan failed.");
                }
                int fActor = w.CurrentActor;
                var fMe = w.State.Players[fActor];
                fMe.Hand.Clear();
                var hostEnt = w.State.CreateEntity(fHostDef.CardId, ZoneRef.Hand, fActor);
                var candidateMats = pool.AllCards.Values
                    .Where(c => c.CardId != fHostDef.CardId && graph.CompiledCards.ContainsKey(c.CardId))
                    .Take(300)
                    .Select(c => w.State.CreateEntity(c.CardId, ZoneRef.Hand, fActor))
                    .Where(e => { bool ok = w.Runner.Turns.CanFuseCards(fActor, hostEnt, new[] { e }, out _); fMe.Hand.Remove(e); return ok; })
                    .GroupBy(e => e.Def.CardId)
                    .Select(g => g.First().Def.CardId)
                    .Take(10)
                    .ToList();
                if (candidateMats.Count < 2) continue;
                RuntimeEntity m1 = null, m2 = null;
                for (int ci = 0; ci < candidateMats.Count && m2 == null; ci++)
                {
                    var e1 = w.State.CreateEntity(candidateMats[ci], ZoneRef.Hand, fActor);
                    for (int cj = ci + 1; cj < candidateMats.Count; cj++)
                    {
                        var e2 = w.State.CreateEntity(candidateMats[cj], ZoneRef.Hand, fActor);
                        if (w.Runner.Turns.CanFuseCards(fActor, hostEnt, new[] { e1, e2 }, out _))
                        {
                            m1 = e1;
                            m2 = e2;
                            break;
                        }
                        fMe.Hand.Remove(e2);
                    }
                    if (m2 == null) fMe.Hand.Remove(e1);
                }
                if (m1 == null || m2 == null) continue;
                if (!w.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true)) continue;
                var ad = new V10ActionAdapter(w);
                int rSlot = Enumerable.Range(0, ad.Options.Count).FirstOrDefault(i => ad.Options[i].ActionKind == (int)KernelV3.Battle.PlayerActionKind.FuseCards, -1);
                if (rSlot < 0) continue;
                if (ad.Options[rSlot].ProductRule != -1)
                    throw new InvalidOperationException("Fuse root option should not have premature ProductRule before materials are chosen.");
                ad.Pick(rSlot);
                // Check material options have dynamically computed ProductRule matching PredictFuseProductCardId
                foreach (var opt in ad.Options.Where(o => o.Step == V10ActionStep.Material))
                {
                    var matEnt = opt.Value == m1.EntityId ? m1 : m2;
                    int expectedCid = graph.PredictFuseProductCardId(fHostDef, 0, 0, Array.Empty<int>(), new[] { matEnt.Def }, matEnt.Cost);
                    int expectedRule = expectedCid > 0 && graph.CompiledCards.ContainsKey(expectedCid) ? index.GetPlayRule(expectedCid) : -1;
                    if (opt.ProductRule != expectedRule)
                        throw new InvalidOperationException($"Material option ProductRule {opt.ProductRule} != expected {expectedRule}.");
                }
                int m1Slot = Enumerable.Range(0, ad.Options.Count).Single(i => ad.Options[i].Step == V10ActionStep.Material && ad.Options[i].Value == m1.EntityId);
                int? afterFirst = ad.Pick(m1Slot);
                if (!afterFirst.HasValue)
                {
                    var stopOpt = ad.Options.Single(o => o.Step == V10ActionStep.Stop);
                    int expStop1 = graph.PredictFuseProductCardId(fHostDef, 0, 0, Array.Empty<int>(), new[] { m1.Def }, m1.Cost);
                    int expStopRule1 = expStop1 > 0 && graph.CompiledCards.ContainsKey(expStop1) ? index.GetPlayRule(expStop1) : -1;
                    if (stopOpt.ProductRule != expStopRule1)
                        throw new InvalidOperationException($"Stop option ProductRule after 1 mat {stopOpt.ProductRule} != {expStopRule1}.");
                    var m2Opt = ad.Options.Single(o => o.Step == V10ActionStep.Material && o.Value == m2.EntityId);
                    int expMat2 = graph.PredictFuseProductCardId(fHostDef, 0, 0, Array.Empty<int>(), new[] { m1.Def, m2.Def }, m1.Cost + m2.Cost);
                    int expMat2Rule = expMat2 > 0 && graph.CompiledCards.ContainsKey(expMat2) ? index.GetPlayRule(expMat2) : -1;
                    if (m2Opt.ProductRule != expMat2Rule)
                        throw new InvalidOperationException($"Second material ProductRule {m2Opt.ProductRule} != {expMat2Rule}.");
                    int? leaf2 = ad.Pick(stopFuseSlot = Enumerable.Range(0, ad.Options.Count).Single(i => ad.Options[i].Step == V10ActionStep.Stop));
                    if (!leaf2.HasValue || !w.Apply(leaf2.Value, false, ad.CommittedFuse, ad.CommittedChoice))
                        throw new InvalidOperationException("Failed to execute dynamic fuse.");
                    int actualRule = index.GetPlayRule(hostEnt.Def.CardId);
                    if (expStopRule1 >= 0 && actualRule != expStopRule1)
                        throw new InvalidOperationException($"Executed fuse card rule {actualRule} != predicted Stop ProductRule {expStopRule1}.");
                }
                verifiedDynamicFuse = true;
                break;
            }
            if (!verifiedDynamicFuse)
                throw new InvalidOperationException("Could not find a roster fuse host to verify dynamic ProductRule.");

            // Attack arithmetic & SelectMode SourceRule checks
            var atkWorld = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261223, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
            while (atkWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) && atkWorld.CurrentIsMulligan)
            {
                int keep = atkWorld.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
                if (keep < 0 || !atkWorld.Apply(keep)) throw new InvalidDataException("Attack fixture mulligan failed.");
            }
            int aSeat = atkWorld.CurrentActor;
            var aMe = atkWorld.State.Players[aSeat];
            var aOpp = atkWorld.State.Players[1 - aSeat];
            var fDef = aMe.Deck.Concat(aMe.Hand).First(c => c.Def.Kind == CardKind.Follower).Def;
            var attacker = atkWorld.State.CreateEntity(fDef.CardId, ZoneRef.Board, aSeat);
            attacker.Attack = 5; attacker.Life = 4; attacker.EnteredTurn = 0;
            var wardGuard = atkWorld.State.CreateEntity(fDef.CardId, ZoneRef.Board, 1 - aSeat);
            wardGuard.Attack = 2; wardGuard.Life = 3;
            wardGuard.Keywords.Add(atkWorld.State.Schema.Keyword("ward"));
            if (!atkWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
                throw new InvalidOperationException("Failed to prepare attack arithmetic test.");
            var atkAd = new V10ActionAdapter(atkWorld);
            int atkSlot = Enumerable.Range(0, atkAd.Options.Count).Single(i => atkAd.Options[i].ActionKind == (int)KernelV3.Battle.PlayerActionKind.Attack && atkAd.Options[i].EntityIndex >= 0);
            var atkOpt = atkAd.Options[atkSlot];
            if (atkOpt.Step == V10ActionStep.Main)
            {
                if (atkOpt.NativeIndex != -1 || atkOpt.TargetRule != -1 || atkOpt.ProductRule != -1)
                    throw new InvalidOperationException("Unfinished attack exposed an unselected native leaf, target or product.");
                var native = atkAd.NativeIndicesAt(atkSlot);
                if (native.Length == 0) throw new InvalidOperationException("Attack root has no legal support.");
                foreach (int i in native)
                {
                    if (atkOpt.OperatorRule != atkWorld.CurrentObs.ActionRules[i] ||
                        atkOpt.Opt0 != atkWorld.CurrentObs.LegalFeats[i * V9.V9ObservationEncoder.LegalDim + 10])
                        throw new InvalidOperationException("Attack root dropped shared public effect facts.");
                }
                if (atkAd.Pick(atkSlot) != null)
                    throw new InvalidOperationException("Attack root committed before target selection.");
                atkOpt = atkAd.Options.Single(o => o.Step == V10ActionStep.Target);
            }
            if (atkOpt.Opt11 != 1f || atkOpt.Opt12 != 1f || atkOpt.Opt13 != 1f || atkOpt.Opt14 != 0f)
                throw new InvalidOperationException($"Attack arithmetic flags mismatch: kills={atkOpt.Opt11}, surv={atkOpt.Opt12}, ward={atkOpt.Opt13}, lethal={atkOpt.Opt14}.");

            // SelectMode SourceRule & distinct ModeId check
            var modeCard = pool.AllCards.Values.FirstOrDefault(c =>
                graph.CompiledCards.ContainsKey(c.CardId) &&
                c.Abilities != null && c.Abilities.Any(ab => ab?.Body != null && ab.Body.OfType<BranchModeNode>().Any(bm => bm.Kind == ModeDispatchKind.Choose && bm.Options?.Count >= 2)));
            if (modeCard != null)
            {
                var modeWorld = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261224, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
                while (modeWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) && modeWorld.CurrentIsMulligan)
                {
                    int keep = modeWorld.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
                    if (keep < 0 || !modeWorld.Apply(keep)) throw new InvalidDataException("Mode fixture mulligan failed.");
                }
                int mSeat = modeWorld.CurrentActor;
                var mMe = modeWorld.State.Players[mSeat];
                modeWorld.State.WriteCounter(mSeat, modeWorld.State.Schema.Counter("pp"), 10);
                modeWorld.State.WriteCounter(mSeat, modeWorld.State.Schema.Counter("max_pp"), 10);
                var mEnt = modeWorld.State.CreateEntity(modeCard.CardId, ZoneRef.Hand, mSeat);
                if (modeWorld.Runner.PlayCard(mEnt) && modeWorld.Runner.PendingChoice is { Kind: ChoiceKind.SelectMode } &&
                    modeWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
                {
                    var modeAd = new V10ActionAdapter(modeWorld);
                    if (modeAd.Options.Any(o => o.SourceRule < 0) || modeAd.Options.Select(o => o.ModeId).Distinct().Count() < 2)
                        throw new InvalidOperationException("SelectMode incremental options missing SourceRule or distinct ModeId.");
                }
            }
        }

        // Verify >8 materials preserves all (2^9 - 1 = 511) subsets without 255-cap truncation
        var (fw9, _) = FuseWorld(9);
        var incFuse9 = EnumerateIncrementalFuses(fw9)
            .Select(a => $"{a.Subject.EntityId}:{string.Join(",", a.Materials.Select(m => m.EntityId).Order())}")
            .Distinct().ToArray();
        if (incFuse9.Length != (1 << 9) - 1)
            throw new InvalidOperationException($"Expected 511 incremental FuseCards subsets for 9 materials, got {incFuse9.Length}.");

        });
        Check("cemetery/banishment and hidden twin", () => {
            var gWorld = new V9.V9MatchWorld(pool, roster, graph, index, cell: 0, gameSeed: 20261225, extended: true, cachedPoolView: catalog, legacyObserverSeat: -1);
            while (gWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false) && gWorld.CurrentIsMulligan)
            {
                int keep = gWorld.CurrentPromptMenu.Choices.FindIndex(c => c.Length == 0);
                if (keep < 0 || !gWorld.Apply(keep)) throw new InvalidDataException("Compact graveyard mulligan failed.");
            }
            int gActor = gWorld.CurrentActor;
            var gMe = gWorld.State.Players[gActor];
            var tokenDef = pool.AllCards.Values.First(c => c.IsToken && graph.CompiledCards.ContainsKey(c.CardId));
            // Add 25 deck cards + 3 copies of tokenDef to own Cemetery and 2 copies of tokenDef to own Banished
            while (gMe.Deck.Count > 10)
            {
                var dCard = gMe.Deck[^1];
                gMe.Deck.RemoveAt(gMe.Deck.Count - 1);
                dCard.Zone = ZoneRef.Cemetery;
                gMe.Cemetery.Add(dCard);
            }
            var cemToken1 = gWorld.State.CreateEntity(tokenDef.CardId, ZoneRef.Cemetery, gActor);
            gWorld.State.CreateEntity(tokenDef.CardId, ZoneRef.Cemetery, gActor);
            gWorld.State.CreateEntity(tokenDef.CardId, ZoneRef.Cemetery, gActor);
            gWorld.State.CreateEntity(tokenDef.CardId, ZoneRef.Banished, gActor);
            gWorld.State.CreateEntity(tokenDef.CardId, ZoneRef.Banished, gActor);

            if (!gWorld.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: true))
                throw new InvalidOperationException("Failed to prepare V10 graveyard observation.");
            var cObs = gWorld.CurrentObs;
            int cemRows=0,banRows=0;
            for(int r=0;r<cObs.EntityCount;r++)
            {
                int off=r*V9.V9ObservationEncoder.EntityDim;
                if(cObs.EntityFeats[off+7]<=0) continue;
                if(cObs.EntityFeats[off+5]>.5f) cemRows++;
                if(cObs.EntityFeats[off+47]>.5f) banRows++;
            }
            if(cemRows!=gMe.Cemetery.Count || banRows!=gMe.Banished.Count)
                throw new InvalidOperationException($"V10 grave zones lost instances: cemetery={cemRows}, banished={banRows}.");
            var gTwin=gWorld.CloneWithAltHiddenWorld(20261227);
            if(!gTwin.PrepareDecision(emitLegacyOpponentRows:false,incrementalAr:true))
                throw new InvalidOperationException("Failed to prepare graveyard hidden twin.");
            CompareRole(gWorld,gTwin,new int[gMe.Hand.Count]);
            if (!gWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: false))
                throw new InvalidOperationException("Failed to prepare legacy graveyard observation.");
            var legObs=gWorld.CurrentObs;
            int legacyGraveRows=0;
            for(int r=0;r<legObs.EntityCount;r++)
            {
                int off=r*V9.V9ObservationEncoder.EntityDim;
                if(legObs.EntityFeats[off+5]>.5f || legObs.EntityFeats[off+47]>.5f) legacyGraveRows++;
            }
            if(legacyGraveRows!=cemRows+banRows)
                throw new InvalidOperationException("Legacy V9 graveyard rows drifted.");
            // The prompt must bind the same full cemetery entity rows, not duplicate them.
            gWorld.Runner.Vm.PushBody(
                new EffectNode[]
                {
                    new SelectTargetNode
                    {
                        Target = new TargetSpec
                        {
                            Mode = SelectMode.Choose,
                            Owner = ZoneScope.Self,
                            Zone = ZoneRef.Cemetery,
                            Count = NumExpr.Const(1),
                        },
                        OutSlot = "$cem_pick",
                    }
                },
                new VmScope { Controller = gActor, Owner = ZoneScope.Self, Source = EntityRef.From(gWorld.State.Players[gActor].Leader) });
            gWorld.Runner.Vm.StepUntilBlocked();
            if (!gWorld.PrepareDecision(emitLegacyOpponentRows: true, incrementalAr: true))
                throw new InvalidOperationException("Failed to prepare zone=6 cemetery candidate prompt.");
            var promptObs = gWorld.CurrentObs;
            var graveMenu=new V10ActionAdapter(gWorld);
            var gravePicks=graveMenu.Options.Where(o=>o.Step==V10ActionStep.Target).ToArray();
            if(gravePicks.Length!=gMe.Cemetery.Count || !gravePicks.Any(o=>o.Value==cemToken1.EntityId) ||
                gravePicks.Any(o=>o.EntityIndex<0 ||
                    promptObs.EntityFeats[o.EntityIndex*V9.V9ObservationEncoder.EntityDim+5]<=.5f))
                throw new InvalidOperationException("Cemetery prompt did not bind the full visible cemetery entities.");
        });
        Check("extra PP toggle and spent rejection", () => {
            var pp=new V9.V9MatchWorld(pool,roster,graph,index,cell:0,gameSeed:60204,extended:true,cachedPoolView:catalog);
            int Native(PlayerActionKind k) => pp.CurrentLegal.FindIndex(x=>x.Kind==k);
            while(pp.PrepareDecision(false,true) && pp.CurrentIsMulligan)
            {
                int keep=pp.CurrentPromptMenu.Choices.FindIndex(c=>c.Length==0);
                if(keep<0 || !pp.Apply(keep)) throw new InvalidDataException("Extra-PP fixture opening failed.");
            }
            if(pp.CurrentActor==pp.FirstPlayer)
            {
                int end=Native(PlayerActionKind.EndTurn);
                if(end<0 || !pp.Apply(end) || !pp.PrepareDecision(false,true))
                    throw new InvalidDataException("Extra-PP fixture cannot reach second seat.");
            }
            int second=pp.CurrentActor;
            bool Toggle()
            {
                int ix=Native(PlayerActionKind.UseExtraPp);
                if(ix<0) return false;
                var menu=new V10ActionAdapter(pp);
                int slot=menu.PathToNative(ix);
                return menu.Pick(slot)==ix && pp.Apply(ix) && pp.PrepareDecision(false,true);
            }
            if(second==pp.FirstPlayer || !Toggle() || !pp.Runner.Turns.CanCancelExtraPp(second) ||
               !Toggle() || pp.State.Players[second].BonusPp!=0 || !Toggle())
                throw new InvalidOperationException("V10 extra PP did not expose native unused cancellation.");
            var sc=pp.State.Schema;
            int basePp=pp.State.ReadCounter(second,sc.Counter("pp"));
            if(!pp.Runner.Turns.SpendPp(second,basePp+1) || !pp.PrepareDecision(false,true) ||
               pp.Runner.Turns.CanCancelExtraPp(second) || Native(PlayerActionKind.UseExtraPp)>=0)
                throw new InvalidOperationException("V10 exposed extra-PP toggle after consuming the bonus.");
        });
        if (failures.Count != 0) throw new InvalidDataException(string.Join("; ", failures));
    }

    private static List<int[]> EnumerateIncrementalChoices(V9.V9MatchWorld world)
    {
        var results = new List<int[]>();
        void Visit(int[] path)
        {
            var ad = new V10ActionAdapter(world);
            foreach (int slot in path)
            {
                if (ad.Pick(slot).HasValue)
                {
                    results.Add(ad.CommittedChoice);
                    return;
                }
            }
            for (int slot = 0; slot < ad.Options.Count; slot++)
                Visit(path.Append(slot).ToArray());
        }
        Visit(Array.Empty<int>());
        return results;
    }

    private static List<KernelV3.Battle.PlayerAction> EnumerateIncrementalFuses(V9.V9MatchWorld world)
    {
        var results = new List<KernelV3.Battle.PlayerAction>();
        var rootAd = new V10ActionAdapter(world);
        for (int rootSlot = 0; rootSlot < rootAd.Options.Count; rootSlot++)
        {
            if (rootAd.Options[rootSlot].ActionKind != (int)KernelV3.Battle.PlayerActionKind.FuseCards) continue;
            var visitedStates = new HashSet<string>();
            void Visit(int[] path)
            {
                var ad = new V10ActionAdapter(world);
                foreach (int slot in path)
                {
                    if (ad.Pick(slot).HasValue)
                    {
                        if (ad.CommittedFuse != null) results.Add(ad.CommittedFuse);
                        return;
                    }
                }
                var stateKey = string.Join(",", ad.Prefix.Where(p => p.Step == V10ActionStep.Material).Select(p => p.Value).Order());
                if (!visitedStates.Add(stateKey)) return;
                for (int slot = 0; slot < ad.Options.Count; slot++)
                    Visit(path.Append(slot).ToArray());
            }
            Visit(new[] { rootSlot });
        }
        return results;
    }

    public static int RunFog()
    {
        var root=Stage1SelfTest.FindGameRoot();
        var pool=V9.V9WaveServer.LoadStandardPool(root);
        V9.V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster=V9.V9WaveServer.Load14DeckRoster(pool,root,Path.Combine(root,"build","decks","ladder-sv2-01"));
        var graph=V9.V9RuleGraphCompiler.Compile(pool,roster.SelectMany(x=>x.Deck.Cards.Select(c=>c.cardId)).Distinct().ToArray(),permuteSeed:0);
        var index=V9.V9RuleGraphExporter.BuildIndexOnly(graph);
        var catalog=pool.ToCardPoolView();
        var rng=new Random(2026121801);
        int rootsVisited=0,realTerminals=0,truncated=0,invalid=0,attempts=0,pending=0,main=0,prefix=0,pendingPrefix=0,changed=0,maxEvents=0;
        var seats=new HashSet<int>();
        var types=new SortedSet<string>();
        const int TargetGames=32;
        for(int game=0;game<TargetGames;game++)
        {
            int cell=(((game*3+1)%14)*14+(game*5+2)%14)*2+game%2;
            var world=new V9.V9MatchWorld(pool,roster,graph,index,cell,781900+game,extended:true,cachedPoolView:catalog,legacyObserverSeat:-1);
            var clock=new V10OwnHandClock();clock.Reset(world.State);
            int turnActions=0,episodeSubsteps=0,turnSeat=-1,turnNum=-1;
            while(!world.Stopped && world.PrepareDecision(emitLegacyOpponentRows:true,incrementalAr:true))
            {
                if(world.CurrentObs.EventCount>V9.V9SeatTracker.MaxV10VisibleEvents)
                    throw new InvalidDataException($"V10 event window exceeded bound: {world.CurrentObs.EventCount}");
                maxEvents=Math.Max(maxEvents,world.CurrentObs.EventCount);
                int curSeat=world.State.ActivePlayer,curTurn=world.State.PlayerTurnNumber(curSeat);
                if(curSeat!=turnSeat || curTurn!=turnNum) { turnActions=0;turnSeat=curSeat;turnNum=curTurn; }
                var adapter=new V10ActionAdapter(world);
                int actor=world.CurrentActor;
                bool probeFog=world.CurrentPrompt==null && attempts<512 && rng.Next(4)==0;
                V9.V9MatchWorld alt=null;
                if(probeFog)
                {
                    attempts++;
                    alt=world.CloneWithAltHiddenWorld(91934+attempts);
                    if(!alt.PrepareDecision(emitLegacyOpponentRows:true,incrementalAr:true))
                        throw new InvalidDataException("V10 twin lost pre-action decision.");
                    var age=clock.CaptureAges(world.State,actor);
                    prefix+=CompareRole(world,alt,age);
                    main++;
                    seats.Add(actor);
                }
                if (turnActions >= V10Live.MaxTurnActions || episodeSubsteps >= V10Live.MaxEpisodeSteps)
                { truncated++; break; }
                int? leaf=null;
                while (!leaf.HasValue)
                {
                    turnActions++;
                    episodeSubsteps++;
                    leaf=adapter.Pick(rng.Next(adapter.Options.Count));
                    if (!leaf.HasValue &&
                        (turnActions >= V10Live.MaxTurnActions || episodeSubsteps >= V10Live.MaxEpisodeSteps))
                        break;
                }
                if (!leaf.HasValue) { truncated++; break; }
                if(!world.Apply(leaf.Value,replay:false,adapter.CommittedFuse,adapter.CommittedChoice))
                { invalid++; break; }
                if(world.Stopped)
                {
                    if(world.Score(0) is 0 or .5 or 1) realTerminals++;
                    else invalid++;
                    break;
                }
                if(episodeSubsteps >= V10Live.MaxEpisodeSteps) { truncated++; break; }
                if(turnActions >= V10Live.MaxTurnActions &&
                   world.State.ActivePlayer == turnSeat && world.State.PlayerTurnNumber(turnSeat) == turnNum)
                { truncated++; break; }
                clock.Observe(world.State);
                if(alt==null || world.Runner.PendingChoice==null || world.Runner.PendingChoice.PlayerId!=actor) continue;
                if(!world.PrepareDecision(emitLegacyOpponentRows:true,incrementalAr:true)
                    || !alt.Apply(leaf.Value,replay:false,adapter.CommittedFuse,adapter.CommittedChoice)
                    || !alt.PrepareDecision(emitLegacyOpponentRows:true,incrementalAr:true)
                    || alt.CurrentActor!=actor || alt.CurrentPrompt?.Kind!=world.CurrentPrompt?.Kind)
                { changed++;continue; }
                pendingPrefix+=CompareRole(world,alt,clock.CaptureAges(world.State,actor));
                pending++; types.Add(world.CurrentPrompt.Kind.ToString()); seats.Add(actor);
            }
            rootsVisited++;
        }
        Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new {
            schema="reshadow.v10.fog/3", games=rootsVisited, real_terminals=realTerminals, truncated, invalid, main_twins=main, pending_twins=pending, prefix_twins=prefix,
            pending_prefix_twins=pendingPrefix, actors=seats.Count, kinds=types, public_prompt_changed=changed, max_events=maxEvents
        }));
        if(rootsVisited<TargetGames || pending<6 || pendingPrefix<1 || prefix<4 || seats.Count!=2 || types.Count<2 || maxEvents>V9.V9SeatTracker.MaxV10VisibleEvents)
            throw new InvalidDataException("V10 fog audit had insufficient valid coverage.");
        return 0;
    }

    private static int CompareRole(V9.V9MatchWorld a,V9.V9MatchWorld b,int[] ownAges)
    {
        static byte[] Bytes(V9.V9EncodedObservation obs,int[] age)
        {
            using var buffer=new MemoryStream();
            using var writer=new BinaryWriter(buffer);
            V10FullObservation.Capture(obs,age).WriteTo(writer);
            return buffer.ToArray();
        }
        if(!Bytes(a.CurrentObs,ownAges).SequenceEqual(Bytes(b.CurrentObs,ownAges)))
            throw new InvalidDataException($"V10 full role twin differed at prompt={a.CurrentPrompt?.Kind}, actor={a.CurrentActor}.");
        var x=new V10ActionAdapter(a); var y=new V10ActionAdapter(b);
        // Compare serialized (visible) option fields; do not compare internal engine entity IDs.
        int n=0;
        while(true)
        {
            if(!x.Options.Select(VisibleOption).SequenceEqual(y.Options.Select(VisibleOption)))
                throw new InvalidDataException("V10 visible legal options mismatched under hidden changes.");
            for(int j=0;j<x.Options.Count;j++)
                if(!x.NativeIndicesAt(j).SequenceEqual(y.NativeIndicesAt(j)))
                    throw new InvalidDataException("V10 legal leaf support changed under hidden changes.");
            int slot=Enumerable.Range(0,x.Options.Count).FirstOrDefault(i=>x.Options[i].Step!=V10ActionStep.Stop && x.Options[i].NativeIndex<0,-1);
            if(slot<0) break;
            int? rx=x.Pick(slot), ry=y.Pick(slot);
            if(rx.HasValue!=ry.HasValue)
                throw new InvalidDataException("V10 twin commit boundary disagreed under hidden changes.");
            if(rx.HasValue) break;
            if(++n>32)
                throw new InvalidDataException("V10 twin prefix exceeded depth bound.");
            if(!x.Prefix.Select(VisibleOption).SequenceEqual(y.Prefix.Select(VisibleOption)))
                throw new InvalidDataException("V10 visible selected prefix changed under hidden changes.");
        }
        return n;
    }

    private static V10ActionOption VisibleOption(V10ActionOption value) => value with { Value=value.ModeId };

    private static void AssertCoverage((int, V10ActionOption[])[] paths)
    {
        var reached = new List<int>();
        void Visit(int[] prefix)
        {
            var a = new V10ActionAdapter(paths);
            foreach (int slot in prefix)
            {
                if (a.Pick(slot) is int index)
                {
                    reached.Add(index);
                    return;
                }
            }
            for (int slot = 0; slot < a.Options.Count; slot++)
                Visit(prefix.Append(slot).ToArray());
        }
        Visit(Array.Empty<int>());
        if (!reached.Order().SequenceEqual(paths.Select(x => x.Item1).Order()))
            throw new InvalidOperationException("AR paths differ from the exact native menu.");
    }
}
