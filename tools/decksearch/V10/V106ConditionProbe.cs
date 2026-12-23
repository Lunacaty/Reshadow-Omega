using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V10;

/// <summary>
/// V10.6 Condition Probe Ablation: pure-AST, read-only 8-dimensional counterfactual
/// marginal resource-capacity labeler built on top of V9Debt.Atlas.Capacity.
///
/// Fixed 8-dim protocol (NEVER reorder):
///   0: LowBase  (P_L = min(MaxPpCap, MaxPp+1), +0F, +0R)
///   1: LowF     (P_L, +1F, +0R)
///   2: LowR     (P_L, +0F, +1R)
///   3: LowFR    (P_L, +1F, +1R)
///   4: HighBase (P_H = min(MaxPpCap, MaxPp+3), +0F, +0R)
///   5: HighF    (P_H, +1F, +0R)
///   6: HighR    (P_H, +0F, +1R)
///   7: HighFR   (P_H, +1F, +1R)
/// </summary>
internal static class V106ConditionProbe
{
    internal const int ProbeDim = 8;
    internal const float ClipBound = 8.0f;

    internal static readonly string[] ProbeNames =
    {
        "LowBase", "LowF", "LowR", "LowFR",
        "HighBase", "HighF", "HighR", "HighFR",
    };

    internal readonly record struct ResourceUnit(
        V9Debt.Face Face,
        int Price,
        int InstanceKey,
        int HandIndex,
        bool IsVirtual);

    internal readonly record struct LedgerItem(
        int CardId,
        int Remaining,
        bool Known);

    internal sealed class ProbeSnapshot
    {
        public required int HandCount { get; init; }
        public required int[] HandRows { get; init; }
        public required bool[] HandParsed { get; init; }
        public required int[] HandEffCost { get; init; }
        public required int[] HandAstRole { get; init; } // -1=unparsed, 0=other, 1=finisher, 2=recycler, 3=both
        public required List<ResourceUnit> HandUnits { get; init; }
        public required List<LedgerItem> Ledger { get; init; }
        public required bool LedgerKnown { get; init; }
        public required int MaxPp { get; init; }
        public required int MaxPpCap { get; init; }
        public required int Room { get; init; }
        public required int MaxHandSize { get; init; }
        public int TurnNumber { get; init; }
        public int LegalZeroPlayCount { get; init; }
    }

    internal sealed class ProbeResult
    {
        public required int HandCount { get; init; }
        public required int[] HandRows { get; init; }
        public required int[] HandAstRole { get; init; }
        public required int[] HandEffCost { get; init; }
        public required float[] RawDelta { get; init; }       // [H * 8] row-major
        public required float[] NormTarget { get; init; }     // [H * 8] clip(RawDelta, -8, 8) / 8
        public required byte[] Valid { get; init; }           // [H * 8] 0 or 1
        public required float[] BaseCapacity { get; init; }   // [8]
        public required byte[] CondValid { get; init; }       // [8]
        public required int NegativeDeltaCount { get; init; }
        public required int HandHasFinisher { get; init; }
        public required int LegalZeroPlayCount { get; init; }
        public required int LedgerRemFinisher { get; init; }
        public required int LedgerRemRecycler { get; init; }
        public required int MaxPp { get; init; }
        public required int Room { get; init; }
        public required int IsCriticalZero { get; init; }
    }

    internal readonly record struct VirtualCase(double Weight, V9Debt.Face[] VirtualFaces);

    internal static bool IsFinisher(V9Debt.Face f) => f != null && f.Strike >= 0;
    internal static bool IsRecycler(V9Debt.Face f) => f != null && f.Recycle;

    internal static int ClassifyAstRole(V9Debt.Face f)
    {
        if (f == null) return -1;
        int role = 0;
        if (IsFinisher(f)) role |= 1;
        if (IsRecycler(f)) role |= 2;
        return role;
    }

    internal static ProbeSnapshot CaptureSnapshot(V9Debt.Atlas atlas, V9MatchWorld world, int[] ownHandRows)
    {
        var st = world.State;
        int us = world.CurrentActor;
        var me = st.Players[us];
        int handCount = me.Hand.Count;
        if (ownHandRows == null || ownHandRows.Length != handCount)
            throw new InvalidDataException($"V10.6 probe hand row mismatch: rows={ownHandRows?.Length ?? -1} hand={handCount}");

        var handRows = (int[])ownHandRows.Clone();
        var handParsed = new bool[handCount];
        var handEffCost = new int[handCount];
        var handAstRole = new int[handCount];
        var units = new List<ResourceUnit>(handCount);

        for (int i = 0; i < handCount; i++)
        {
            var card = me.Hand[i];
            int price = Math.Max(0, st.EffectiveCost(card));
            handEffCost[i] = price;
            if (card?.Def != null && atlas.Faces.TryGetValue(card.Def.CardId, out var face))
            {
                handParsed[i] = true;
                handAstRole[i] = ClassifyAstRole(face);
                units.Add(new ResourceUnit(face, price, card.EntityId, i, IsVirtual: false));
            }
            else
            {
                handParsed[i] = false;
                handAstRole[i] = -1;
            }
        }

        var ledgerList = new List<LedgerItem>();
        bool anyEntry = false;
        bool allKnown = true;
        foreach (var z in world.OwnVisibleLedger())
        {
            anyEntry = true;
            if (!z.Known) allKnown = false;
            ledgerList.Add(new LedgerItem(z.Card, z.Remaining, z.Known));
        }
        bool ledgerKnown = anyEntry && allKnown && me.ReplacedDeckEpoch == 0;

        int maxPp = Math.Max(0, st.ReadCounter(us, st.Schema.Counter("max_pp")));
        int maxPpCap = Math.Max(1, st.Rules.MaxPpCap);
        int room = Math.Max(0, st.Rules.MaxBoardSize - me.Board.Count);
        int maxHand = Math.Max(1, st.Rules.MaxHandSize);
        int turnNum = st.PlayerTurnNumber(us);

        // Count distinct legal 0-cost PlayCard physical hand entities (strictly from public legal list)
        int legalZero = 0;
        if (world.CurrentPrompt == null && !world.CurrentIsMulligan && world.CurrentLegal != null)
        {
            var seenZero = new HashSet<int>();
            foreach (var act in world.CurrentLegal)
            {
                if (act.Kind == PlayerActionKind.PlayCard && act.Subject is { } sub &&
                    sub.PlayerId == us && st.EffectiveCost(sub) == 0 && me.Hand.Contains(sub))
                {
                    if (seenZero.Add(sub.EntityId)) legalZero++;
                }
            }
        }

        return new ProbeSnapshot
        {
            HandCount = handCount,
            HandRows = handRows,
            HandParsed = handParsed,
            HandEffCost = handEffCost,
            HandAstRole = handAstRole,
            HandUnits = units,
            Ledger = ledgerList,
            LedgerKnown = ledgerKnown,
            MaxPp = maxPp,
            MaxPpCap = maxPpCap,
            Room = room,
            MaxHandSize = maxHand,
            TurnNumber = turnNum,
            LegalZeroPlayCount = legalZero,
        };
    }

    internal static ProbeResult Evaluate(V9Debt.Atlas atlas, V9MatchWorld world, int[] ownHandRows)
    {
        var snap = CaptureSnapshot(atlas, world, ownHandRows);
        return EvaluateSnapshot(atlas, snap);
    }

    internal static ProbeResult EvaluateSnapshot(V9Debt.Atlas atlas, ProbeSnapshot snap)
    {
        int hCount = snap.HandCount;
        var rawDelta = new float[hCount * ProbeDim];
        var normTarget = new float[hCount * ProbeDim];
        var valid = new byte[hCount * ProbeDim];
        var baseCap = new float[ProbeDim];
        var condValid = new byte[ProbeDim];

        int pLow = Math.Min(snap.MaxPpCap, snap.MaxPp + 1);
        int pHigh = Math.Min(snap.MaxPpCap, snap.MaxPp + 3);

        // Aggregate remaining deck counts strictly by CardId from the read-only public ledger
        var remByCard = new Dictionary<int, int>();
        if (snap.LedgerKnown)
        {
            foreach (var item in snap.Ledger)
            {
                if (!item.Known || item.Remaining <= 0) continue;
                remByCard[item.CardId] = remByCard.TryGetValue(item.CardId, out int cur)
                    ? cur + item.Remaining
                    : item.Remaining;
            }
        }

        var finishers = new List<(int CardId, int Rem, V9Debt.Face Face)>();
        var recyclers = new List<(int CardId, int Rem, V9Debt.Face Face)>();
        int totalRemF = 0, totalRemR = 0;
        if (snap.LedgerKnown)
        {
            foreach (var (cid, rem) in remByCard.OrderBy(kv => kv.Key))
            {
                if (!atlas.Faces.TryGetValue(cid, out var f)) continue;
                if (IsFinisher(f)) { finishers.Add((cid, rem, f)); totalRemF += rem; }
                if (IsRecycler(f)) { recyclers.Add((cid, rem, f)); totalRemR += rem; }
            }
        }

        // Fixed 8-dim order: 0=LowBase, 1=LowF, 2=LowR, 3=LowFR, 4=HighBase, 5=HighF, 6=HighR, 7=HighFR
        ReadOnlySpan<(int Pp, bool NeedF, bool NeedR)> conds = stackalloc (int, bool, bool)[ProbeDim]
        {
            (pLow,  false, false),
            (pLow,  true,  false),
            (pLow,  false, true),
            (pLow,  true,  true),
            (pHigh, false, false),
            (pHigh, true,  false),
            (pHigh, false, true),
            (pHigh, true,  true),
        };

        // Prebuild virtual case distributions for the 4 role combinations (base, +F, +R, +FR)
        var casesNone = BuildVirtualCases(snap, needF: false, needR: false, finishers, recyclers);
        var casesF    = BuildVirtualCases(snap, needF: true,  needR: false, finishers, recyclers);
        var casesR    = BuildVirtualCases(snap, needF: false, needR: true,  finishers, recyclers);
        var casesFR   = BuildVirtualCases(snap, needF: true,  needR: true,  finishers, recyclers);

        var projected = new List<V9Debt.Atlas.Unit>(snap.HandUnits.Count + 2);
        var reduced = new List<V9Debt.Atlas.Unit>(snap.HandUnits.Count + 2);
        int negCount = 0;

        for (int k = 0; k < ProbeDim; k++)
        {
            var (pp, needF, needR) = conds[k];
            var cases = (needF, needR) switch
            {
                (false, false) => casesNone,
                (true,  false) => casesF,
                (false, true)  => casesR,
                (true,  true)  => casesFR,
            };
            if (cases == null || cases.Count == 0)
            {
                condValid[k] = 0;
                continue;
            }
            condValid[k] = 1;

            double expectedBase = 0.0;
            var expectedDiff = new double[hCount];

            foreach (var vc in cases)
            {
                projected.Clear();
                int pos = 0;
                // Real hand units preserve exact snapshotted EffectiveCost and physical InstanceKey
                foreach (var u in snap.HandUnits)
                    projected.Add(new V9Debt.Atlas.Unit(u.Face, u.Price, pos++, Hypothetical: false));
                // Virtual units use AST BaseCost and distinct positions
                foreach (var vf in vc.VirtualFaces)
                    projected.Add(new V9Debt.Atlas.Unit(vf, Math.Max(0, vf.Cost), pos++, Hypothetical: true));

                // Explicit virtual cards in projectedHand; pass future: null so double-finisher probes work!
                int before = V9Debt.Atlas.Capacity(projected, pp, snap.Room, start: 0, future: null).Damage;
                expectedBase += vc.Weight * before;

                // Remove one real physical entity at a time; never touch virtual units or other copies
                for (int ui = 0; ui < snap.HandUnits.Count; ui++)
                {
                    var target = snap.HandUnits[ui];
                    reduced.Clear();
                    int rpos = 0;
                    for (int j = 0; j < snap.HandUnits.Count; j++)
                    {
                        if (j == ui) continue;
                        var other = snap.HandUnits[j];
                        reduced.Add(new V9Debt.Atlas.Unit(other.Face, other.Price, rpos++, Hypothetical: false));
                    }
                    foreach (var vf in vc.VirtualFaces)
                        reduced.Add(new V9Debt.Atlas.Unit(vf, Math.Max(0, vf.Cost), rpos++, Hypothetical: true));

                    int after = V9Debt.Atlas.Capacity(reduced, pp, snap.Room, start: 0, future: null).Damage;
                    expectedDiff[target.HandIndex] += vc.Weight * (before - after);
                }
            }

            baseCap[k] = (float)expectedBase;
            for (int hi = 0; hi < hCount; hi++)
            {
                if (!snap.HandParsed[hi])
                {
                    valid[hi * ProbeDim + k] = 0;
                    continue;
                }
                float d = (float)expectedDiff[hi];
                if (d < -1e-5f) negCount++;
                rawDelta[hi * ProbeDim + k] = d;
                normTarget[hi * ProbeDim + k] = Math.Clamp(d, -ClipBound, ClipBound) / ClipBound;
                valid[hi * ProbeDim + k] = 1;
            }
        }

        int handHasFinisher = snap.HandUnits.Any(u => IsFinisher(u.Face)) ? 1 : 0;
        bool hasValidFProbe = condValid[1] == 1 || condValid[3] == 1 || condValid[5] == 1 || condValid[7] == 1;
        int isCriticalZero = (snap.TurnNumber is >= 3 and <= 6 &&
                              handHasFinisher == 0 &&
                              snap.LegalZeroPlayCount >= 1 &&
                              totalRemF > 0 &&
                              hasValidFProbe) ? 1 : 0;

        return new ProbeResult
        {
            HandCount = hCount,
            HandRows = snap.HandRows,
            HandAstRole = snap.HandAstRole,
            HandEffCost = snap.HandEffCost,
            RawDelta = rawDelta,
            NormTarget = normTarget,
            Valid = valid,
            BaseCapacity = baseCap,
            CondValid = condValid,
            NegativeDeltaCount = negCount,
            HandHasFinisher = handHasFinisher,
            LegalZeroPlayCount = snap.LegalZeroPlayCount,
            LedgerRemFinisher = totalRemF,
            LedgerRemRecycler = totalRemR,
            MaxPp = snap.MaxPp,
            Room = snap.Room,
            IsCriticalZero = isCriticalZero,
        };
    }

    private static List<VirtualCase> BuildVirtualCases(
        ProbeSnapshot snap,
        bool needF,
        bool needR,
        List<(int CardId, int Rem, V9Debt.Face Face)> finishers,
        List<(int CardId, int Rem, V9Debt.Face Face)> recyclers)
    {
        int extra = (needF ? 1 : 0) + (needR ? 1 : 0);
        // Validity is determined strictly on the ORIGINAL hand size (removing a card never reopens a masked probe).
        if (snap.HandCount + extra > snap.MaxHandSize)
            return null;

        if (!needF && !needR)
            return new List<VirtualCase> { new(1.0, Array.Empty<V9Debt.Face>()) };

        if (!snap.LedgerKnown)
            return null;

        if (needF && !needR)
        {
            long sum = 0;
            foreach (var f in finishers) sum += f.Rem;
            if (sum <= 0) return null;
            var list = new List<VirtualCase>(finishers.Count);
            foreach (var f in finishers)
                list.Add(new VirtualCase((double)f.Rem / sum, new[] { f.Face }));
            return list;
        }

        if (!needF && needR)
        {
            long sum = 0;
            foreach (var r in recyclers) sum += r.Rem;
            if (sum <= 0) return null;
            var list = new List<VirtualCase>(recyclers.Count);
            foreach (var r in recyclers)
                list.Add(new VirtualCase((double)r.Rem / sum, new[] { r.Face }));
            return list;
        }

        // Both F and R: without-replacement weighted enumeration w_ij \propto n_i * (n_j - 1[i == j])
        long totalW = 0;
        var pairs = new List<(long W, V9Debt.Face F, V9Debt.Face R)>();
        foreach (var f in finishers)
        {
            foreach (var r in recyclers)
            {
                int remR = r.Rem - (f.CardId == r.CardId ? 1 : 0);
                if (remR <= 0) continue;
                long w = (long)f.Rem * remR;
                totalW += w;
                pairs.Add((w, f.Face, r.Face));
            }
        }
        if (totalW <= 0) return null;
        var outList = new List<VirtualCase>(pairs.Count);
        foreach (var (w, f, r) in pairs)
            outList.Add(new VirtualCase((double)w / totalW, new[] { f, r }));
        return outList;
    }

    // =========================================================================
    //  Step 2: 12-item Unit & Contract Test Suite (Section 3.2 of V10.6 Spec)
    // =========================================================================
    internal static int RunContractTests()
    {
        static void Assert(bool cond, string msg)
        {
            if (!cond) throw new InvalidDataException($"V10.6 Probe Contract FAILED: {msg}");
        }
        static bool Approx(float a, float b, float eps = 1e-4f) => Math.Abs(a - b) <= eps;

        var root = Stage1SelfTest.FindGameRoot();
        var pool = V9WaveServer.LoadStandardPool(root);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster = V9WaveServer.Load14DeckRoster(pool, root, Path.Combine(root, "build", "decks", "ladder-sv2-01"));
        var graph = V9RuleGraphCompiler.Compile(
            pool,
            roster.SelectMany(x => x.Deck.Cards.Select(c => c.cardId)).Distinct().ToArray(),
            permuteSeed: 0);
        var index = V9RuleGraphExporter.BuildIndexOnly(graph);
        var atlas = new V9Debt.Atlas(graph);

        Assert(atlas.CostContract(), "Base V9Debt.Atlas.CostContract failed");

        // Synthetic pure-AST faces for exact mathematical tests
        var fFin = new V9Debt.Face(90001, Cost: 2, Size: 1, Strike: 0, Makes: 0, At: 0, Recycle: false);
        var fZero = new V9Debt.Face(90002, Cost: 0, Size: 0, Strike: -1, Makes: 0, At: 0, Recycle: false);
        var fBounce = new V9Debt.Face(90003, Cost: 1, Size: 0, Strike: -1, Makes: 0, At: 0, Recycle: true);
        var fVanilla = new V9Debt.Face(90004, Cost: 3, Size: 1, Strike: -1, Makes: 0, At: 0, Recycle: false);
        var fDual = new V9Debt.Face(90005, Cost: 2, Size: 1, Strike: 0, Makes: 0, At: 0, Recycle: true);

        atlas.Faces[fFin.Id] = fFin;
        atlas.Faces[fZero.Id] = fZero;
        atlas.Faces[fBounce.Id] = fBounce;
        atlas.Faces[fVanilla.Id] = fVanilla;
        atlas.Faces[fDual.Id] = fDual;

        ProbeSnapshot MakeSnap(
            (V9Debt.Face Face, int Price, int Key)[] hand,
            (int CardId, int Rem, bool Known)[] ledger,
            bool ledgerKnown = true,
            int maxPp = 4,
            int room = 1,
            int maxHand = 9,
            int turn = 4,
            int legalZero = 1)
        {
            int n = hand.Length;
            var rows = new int[n];
            var parsed = new bool[n];
            var costs = new int[n];
            var roles = new int[n];
            var units = new List<ResourceUnit>(n);
            for (int i = 0; i < n; i++)
            {
                rows[i] = i;
                parsed[i] = hand[i].Face != null;
                costs[i] = hand[i].Price;
                roles[i] = ClassifyAstRole(hand[i].Face);
                if (hand[i].Face != null)
                    units.Add(new ResourceUnit(hand[i].Face, hand[i].Price, hand[i].Key, i, IsVirtual: false));
            }
            return new ProbeSnapshot
            {
                HandCount = n,
                HandRows = rows,
                HandParsed = parsed,
                HandEffCost = costs,
                HandAstRole = roles,
                HandUnits = units,
                Ledger = ledger.Select(x => new LedgerItem(x.CardId, x.Rem, x.Known)).ToList(),
                LedgerKnown = ledgerKnown,
                MaxPp = maxPp,
                MaxPpCap = 10,
                Room = room,
                MaxHandSize = maxHand,
                TurnNumber = turn,
                LegalZeroPlayCount = legalZero,
            };
        }

        // Test 1: No finisher in hand and no virtual finisher -> capacity = 0, valid zero label
        {
            var s = MakeSnap(
                new[] { (fZero, 0, 10), (fBounce, 1, 11) },
                new[] { (fFin.Id, 3, true), (fBounce.Id, 2, true) },
                maxPp: 4, room: 2);
            var r = EvaluateSnapshot(atlas, s);
            Assert(r.CondValid[0] == 1 && Approx(r.BaseCapacity[0], 0f), "T1 LowBase should be valid 0");
            Assert(r.CondValid[2] == 1 && Approx(r.BaseCapacity[2], 0f), "T1 LowR should be valid 0");
            Assert(r.CondValid[4] == 1 && Approx(r.BaseCapacity[4], 0f), "T1 HighBase should be valid 0");
            Assert(r.CondValid[6] == 1 && Approx(r.BaseCapacity[6], 0f), "T1 HighR should be valid 0");
            Assert(r.Valid[0 * 8 + 0] == 1 && Approx(r.RawDelta[0 * 8 + 0], 0f), "T1 zero label must be valid");
            Assert(r.IsCriticalZero == 1, "T1 should flag critical T3-T6 zero-cost state");
            // Test 2: Zero-cost + virtual finisher -> positive marginal value!
            Assert(r.CondValid[1] == 1 && r.RawDelta[0 * 8 + 1] > 0f, $"T2 LowF zero-cost marginal should be >0, got {r.RawDelta[0 * 8 + 1]}");
            Assert(r.CondValid[3] == 1 && r.RawDelta[0 * 8 + 3] > 0f, $"T2 LowFR zero-cost marginal should be >0, got {r.RawDelta[0 * 8 + 3]}");
            Assert(r.NegativeDeltaCount == 0, "T1/T2 negative delta count must be 0");
            Console.WriteLine($"[T1/T2 PASS] No-finisher Base=0, LowF D(0c)={r.RawDelta[0 * 8 + 1]:F2}, LowFR D(0c)={r.RawDelta[0 * 8 + 3]:F2}, HighFR D(0c)={r.RawDelta[0 * 8 + 7]:F2}");
        }

        // Test 3 & Test 4: Double 0-cost + finisher + bounce -> 5 PP (MaxPp=4 => P_L=5), room=1 -> cap=8; remove one 0-cost -> cap=6 (D=2)
        {
            var s = MakeSnap(
                new[] { (fFin, 2, 100), (fZero, 0, 101), (fZero, 0, 102), (fBounce, 1, 103) },
                new[] { (fFin.Id, 2, true), (fBounce.Id, 2, true) },
                maxPp: 4, room: 1);
            var r = EvaluateSnapshot(atlas, s);
            Assert(Approx(r.BaseCapacity[0], 8f), $"T3 LowBase(5PP,1room) expected 8, got {r.BaseCapacity[0]}");
            Assert(Approx(r.RawDelta[1 * 8 + 0], 2f), $"T4 remove ZeroA expected D=2 (8->6), got {r.RawDelta[1 * 8 + 0]}");
            Assert(Approx(r.RawDelta[2 * 8 + 0], 2f), $"T4 remove ZeroB expected D=2 (8->6), got {r.RawDelta[2 * 8 + 0]}");
            // Also verify double-finisher probe (HighF at 7PP, room=2) works with future:null
            var s2 = MakeSnap(
                new[] { (fFin, 2, 100), (fZero, 0, 101), (fZero, 0, 102), (fBounce, 1, 103) },
                new[] { (fFin.Id, 2, true), (fBounce.Id, 2, true) },
                maxPp: 4, room: 2);
            var r2 = EvaluateSnapshot(atlas, s2);
            Assert(r2.BaseCapacity[5] >= r2.BaseCapacity[4], "T3 double-finisher HighF must be >= HighBase");
            Console.WriteLine($"[T3/T4 PASS] 5PP/1room Cap={r.BaseCapacity[0]:F1}, D(ZeroA)={r.RawDelta[1 * 8 + 0]:F1}, D(ZeroB)={r.RawDelta[2 * 8 + 0]:F1}, HighF={r2.BaseCapacity[5]:F1}");
        }

        // Test 5: Zero board room -> finisher needing 1 slot cannot cash out -> capacity = 0
        {
            var s = MakeSnap(
                new[] { (fFin, 2, 200), (fZero, 0, 201), (fBounce, 1, 202) },
                new[] { (fFin.Id, 2, true), (fBounce.Id, 2, true) },
                maxPp: 6, room: 0);
            var r = EvaluateSnapshot(atlas, s);
            for (int k = 0; k < ProbeDim; k++)
                Assert(Approx(r.BaseCapacity[k], 0f), $"T5 room=0 dim {k} expected 0, got {r.BaseCapacity[k]}");
            Console.WriteLine("[T5 PASS] room=0 => all capacities 0");
        }

        // Test 6 & Test 7: Same CardId different EffectiveCost (0 vs 3), distinct physical entities, removing one preserves other's cost
        {
            var s = MakeSnap(
                new[] { (fFin, 2, 300), (fVanilla, 0, 301), (fVanilla, 3, 302) },
                new[] { (fFin.Id, 1, true), (fBounce.Id, 1, true) },
                maxPp: 2, room: 2); // P_L = 3: finisher(2) + discounted vanilla(0) = 2 PP -> cap=2; expensive vanilla(3) can't fit
            var r = EvaluateSnapshot(atlas, s);
            Assert(Approx(r.BaseCapacity[0], 2f), $"T6 expected LowBase=2, got {r.BaseCapacity[0]}");
            Assert(Approx(r.RawDelta[1 * 8 + 0], 1f), $"T6 discounted copy(0) expected D=1, got {r.RawDelta[1 * 8 + 0]}");
            Assert(Approx(r.RawDelta[2 * 8 + 0], 0f), $"T6 expensive copy(3) expected D=0, got {r.RawDelta[2 * 8 + 0]}");
            Assert(s.HandUnits[1].Price == 0 && s.HandUnits[2].Price == 3, "T7 snapshotted prices immutable");
            Console.WriteLine($"[T6/T7 PASS] Same CardId diff price: D(cost0)={r.RawDelta[1 * 8 + 0]:F1} vs D(cost3)={r.RawDelta[2 * 8 + 0]:F1}");
        }

        // Test 8: Unknown ledger -> virtual probes masked (1,2,3,5,6,7), base probes (0,4) remain valid
        {
            var s = MakeSnap(
                new[] { (fFin, 2, 400), (fZero, 0, 401) },
                new[] { (fFin.Id, 2, false) },
                ledgerKnown: false, maxPp: 4, room: 2);
            var r = EvaluateSnapshot(atlas, s);
            Assert(r.CondValid[0] == 1 && r.CondValid[4] == 1, "T8 base probes must stay valid");
            foreach (int k in new[] { 1, 2, 3, 5, 6, 7 })
            {
                Assert(r.CondValid[k] == 0, $"T8 virtual probe {k} must be masked");
                Assert(r.Valid[0 * 8 + k] == 0 && r.Valid[1 * 8 + k] == 0, $"T8 hand valid[{k}] must be 0");
            }
            Console.WriteLine("[T8 PASS] Unknown ledger masks all virtual dims while keeping Base dims");
        }

        // Test 9: Shuffling hidden deck order on a REAL V9MatchWorld yields bit-identical probe outputs!
        {
            var poolView = pool.ToCardPoolView();
            int cell = (8 * roster.Count + 4) * 2 + 0; // Deck 08 Roach vs Deck 04 Rune
            var w = new V9MatchWorld(pool, roster, graph, index, cell, 20261223, extended: true, cachedPoolView: poolView);
            // Complete both mulligans deterministically (keep all -> index 0)
            while (!w.Stopped && w.CurrentIsMulligan)
            {
                Assert(w.PrepareDecision(false, true), "T9 prepare mulligan");
                Assert(w.Apply(0), "T9 apply mulligan");
            }
            Assert(w.PrepareDecision(false, true), "T9 prepare T1 main");
            var pkt0 = V10FullObservation.Capture(w.CurrentObs);
            var res0 = Evaluate(atlas, w, pkt0.OwnHandRows);

            // Shuffle hidden own deck AND opponent deck in-place on cloned worlds (or same state's deck order)
            var rng = new Random(999111);
            var ownDeck = w.State.Players[w.CurrentActor].Deck;
            var oppDeck = w.State.Players[1 - w.CurrentActor].Deck;
            for (int trial = 0; trial < 5; trial++)
            {
                for (int i = ownDeck.Count - 1; i > 0; i--)
                {
                    int j = rng.Next(i + 1);
                    (ownDeck[i], ownDeck[j]) = (ownDeck[j], ownDeck[i]);
                }
                for (int i = oppDeck.Count - 1; i > 0; i--)
                {
                    int j = rng.Next(i + 1);
                    (oppDeck[i], oppDeck[j]) = (oppDeck[j], oppDeck[i]);
                }
                var resShuf = Evaluate(atlas, w, pkt0.OwnHandRows);
                Assert(res0.RawDelta.SequenceEqual(resShuf.RawDelta), $"T9 deck shuffle trial {trial} changed RawDelta!");
                Assert(res0.Valid.SequenceEqual(resShuf.Valid), $"T9 deck shuffle trial {trial} changed Valid!");
                Assert(res0.BaseCapacity.SequenceEqual(resShuf.BaseCapacity), $"T9 deck shuffle trial {trial} changed BaseCapacity!");
            }
            Console.WriteLine($"[T9 PASS] Real Deck 08 match: 5 hidden-deck shuffles bit-exact identical (remF={res0.LedgerRemFinisher}, remR={res0.LedgerRemRecycler})");
        }

        // Test 10: Permuting hand order yields entity-aligned identical labels!
        {
            var orig = new[] { (fFin, 2, 500), (fZero, 0, 501), (fVanilla, 1, 502), (fBounce, 1, 503), (fZero, 0, 504) };
            var perm = new[] { (fBounce, 1, 503), (fZero, 0, 504), (fFin, 2, 500), (fVanilla, 1, 502), (fZero, 0, 501) };
            var led = new[] { (fFin.Id, 2, true), (fBounce.Id, 3, true) };
            var rOrig = EvaluateSnapshot(atlas, MakeSnap(orig, led, maxPp: 5, room: 2));
            var rPerm = EvaluateSnapshot(atlas, MakeSnap(perm, led, maxPp: 5, room: 2));
            for (int k = 0; k < ProbeDim; k++)
                Assert(Approx(rOrig.BaseCapacity[k], rPerm.BaseCapacity[k]), $"T10 BaseCapacity[{k}] changed under hand perm");
            for (int pi = 0; pi < perm.Length; pi++)
            {
                int oi = Array.FindIndex(orig, x => x.Item3 == perm[pi].Item3);
                for (int k = 0; k < ProbeDim; k++)
                {
                    Assert(rOrig.Valid[oi * 8 + k] == rPerm.Valid[pi * 8 + k], $"T10 Valid mismatch key={perm[pi].Item3} dim={k}");
                    Assert(Approx(rOrig.RawDelta[oi * 8 + k], rPerm.RawDelta[pi * 8 + k]),
                        $"T10 RawDelta mismatch key={perm[pi].Item3} dim={k}: {rOrig.RawDelta[oi * 8 + k]} vs {rPerm.RawDelta[pi * 8 + k]}");
                }
            }
            Console.WriteLine("[T10 PASS] Hand permutation invariance verified across all 8 dims");
        }

        // Test 11: MaxHandSize overflow masking (original hand size decides validity; removal never reopens)
        {
            var hand8 = Enumerable.Range(0, 8).Select(i => (fZero, 0, 600 + i)).ToArray();
            var hand9 = Enumerable.Range(0, 9).Select(i => (fZero, 0, 700 + i)).ToArray();
            var led = new[] { (fFin.Id, 3, true), (fBounce.Id, 3, true) };
            var r8 = EvaluateSnapshot(atlas, MakeSnap(hand8, led, maxPp: 5, room: 2, maxHand: 9));
            var r9 = EvaluateSnapshot(atlas, MakeSnap(hand9, led, maxPp: 5, room: 2, maxHand: 9));
            Assert(r8.CondValid[0] == 1 && r8.CondValid[1] == 1 && r8.CondValid[2] == 1 && r8.CondValid[3] == 0, "T11 hand=8 must mask +2 (FR)");
            Assert(r9.CondValid[0] == 1 && r9.CondValid[1] == 0 && r9.CondValid[2] == 0 && r9.CondValid[3] == 0, "T11 hand=9 must mask +1 and +2");
            Console.WriteLine("[T11 PASS] MaxHandSize overflow masking verified");
        }

        // Test 12: Without-replacement dual F+R card (n=1 masked, n=2 valid) + AST unparsed card masked
        {
            var s1 = MakeSnap(new[] { (fZero, 0, 800), ((V9Debt.Face)null, 1, 801) }, new[] { (fDual.Id, 1, true) }, maxPp: 5, room: 2);
            var r1 = EvaluateSnapshot(atlas, s1);
            Assert(r1.CondValid[1] == 1 && r1.CondValid[2] == 1 && r1.CondValid[3] == 0, "T12 single dual card must mask FR");
            for (int k = 0; k < ProbeDim; k++) Assert(r1.Valid[1 * 8 + k] == 0, "T12 unparsed hand card must have valid=0");
            var s2 = MakeSnap(new[] { (fZero, 0, 800) }, new[] { (fDual.Id, 2, true) }, maxPp: 5, room: 2);
            var r2 = EvaluateSnapshot(atlas, s2);
            Assert(r2.CondValid[3] == 1 && r2.CondValid[7] == 1, "T12 two copies of dual card must allow FR");
            Console.WriteLine("[T12 PASS] Without-replacement dual F+R and unparsed AST masking verified");
        }

        // Diagnostic check: Verify AST Face coverage on real Deck 08 (Roach) and Deck 04 (Spellboost Rune)
        var d8Cards = roster[8].Deck.Cards.Select(c => c.cardId).Distinct().ToArray();
        var d4Cards = roster[4].Deck.Cards.Select(c => c.cardId).Distinct().ToArray();
        int d8Parsed = d8Cards.Count(id => atlas.Faces.ContainsKey(id));
        int d8F = d8Cards.Count(id => atlas.Faces.TryGetValue(id, out var f) && IsFinisher(f));
        int d8R = d8Cards.Count(id => atlas.Faces.TryGetValue(id, out var f) && IsRecycler(f));
        int d4Parsed = d4Cards.Count(id => atlas.Faces.ContainsKey(id));
        Console.WriteLine($"[AST Coverage] Deck08: parsed={d8Parsed}/{d8Cards.Length} (Finishers={d8F}, Recyclers={d8R}) | Deck04: parsed={d4Parsed}/{d4Cards.Length}");
        Assert(d8F >= 1 && d8R >= 1, "Deck08 must have pure-AST detected Finisher and Recycler");

        Console.WriteLine("V10.6 Condition Probe Contract Suite (12/12): ALL PASS");
        return 0;
    }
}
