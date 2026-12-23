using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// 128-bit lossless canonical turn-state signature for intra-turn isomorphic state deduplication.
/// Covers global counters, Extra PP flags, CrestArea/ExArea contents, order-independent canonicalized Hand
/// (including spellboost, fuse_count, FusedThisTurn, FusedMaterials, temporary cost/stats),
/// and insertion-order-preserving Board state (for LastWords/TurnEnd ordering fidelity).
/// </summary>
internal readonly record struct TurnStateKey128(ulong H1, ulong H2);

internal static class TurnStateSignature
{
    private static void Mix(ref ulong h1, ref ulong h2, long v)
    {
        unchecked
        {
            ulong uv = (ulong)v;
            h1 ^= uv;
            h1 *= 1099511628211UL;
            h2 ^= uv + 0x9E3779B97F4A7C15UL + (h1 << 6) + (h1 >> 2);
            h2 *= 0xBF58476D1CE4E5B9UL;
            h2 ^= h2 >> 27;
        }
    }

    public static TurnStateKey128 Compute(BattleState s, int viewer)
    {
        unchecked
        {
            ulong h1 = 14695981039346656037UL;
            ulong h2 = 0x517CC1B727220A95UL;

            var own = s.Players[viewer];
            var foe = s.Players[1 - viewer];

            var sbCounter = s.Schema.Counter("spellboost");
            var xCounter = s.Schema.Counter("x");
            var fuseCounter = s.Schema.Counter("fuse_count");
            var wardKw = s.Schema.Keyword("ward");
            var barrierKw = s.Schema.Keyword("barrier");
            var stormKw = s.Schema.Keyword("storm");
            var rushKw = s.Schema.Keyword("rush");
            var ambushKw = s.Schema.Keyword("ambush");
            var baneKw = s.Schema.Keyword("bane");
            var cannotAtkKw = s.Schema.Keyword("cannot_attack");
            var maxAtkKw = s.Schema.Keyword("max_attacks_per_turn");

            Mix(ref h1, ref h2, s.TurnNumber);
            Mix(ref h1, ref h2, s.ActivePlayer);
            Mix(ref h1, ref h2, own.Leader.Life);
            Mix(ref h1, ref h2, own.Leader.MaxLife);
            Mix(ref h1, ref h2, foe.Leader.Life);
            Mix(ref h1, ref h2, foe.Leader.MaxLife);
            Mix(ref h1, ref h2, s.ReadCounter(viewer, s.Schema.Counter("pp")));
            Mix(ref h1, ref h2, own.BonusPp);
            Mix(ref h1, ref h2, own.UsedExtraPpThisTurn ? 1 : 0);
            Mix(ref h1, ref h2, own.UsedEarlyExtraPp ? 1 : 0);
            Mix(ref h1, ref h2, own.UsedLateExtraPp ? 1 : 0);
            Mix(ref h1, ref h2, s.ReadCounter(viewer, s.Schema.Counter("combo")));
            Mix(ref h1, ref h2, s.ReadCounter(viewer, s.Schema.Counter("ep")));
            Mix(ref h1, ref h2, s.ReadCounter(viewer, s.Schema.Counter("sep")));
            Mix(ref h1, ref h2, s.ReadCounter(viewer, s.Schema.Counter("shadow")));
            Mix(ref h1, ref h2, s.ReadCounter(viewer, s.Schema.Counter("rally")));
            Mix(ref h1, ref h2, s.ReadCounter(viewer, s.Schema.Counter("earth_sigil")));
            Mix(ref h1, ref h2, s.ReadCounter(1 - viewer, s.Schema.Counter("shadow")));
            Mix(ref h1, ref h2, s.ReadCounter(1 - viewer, s.Schema.Counter("rally")));
            Mix(ref h1, ref h2, s.ReadCounter(1 - viewer, s.Schema.Counter("earth_sigil")));
            Mix(ref h1, ref h2, own.ManualEvolvedThisTurn ? 1 : 0);
            Mix(ref h1, ref h2, own.Deck.Count);
            Mix(ref h1, ref h2, own.Cemetery.Count);
            Mix(ref h1, ref h2, foe.Deck.Count);
            Mix(ref h1, ref h2, foe.Cemetery.Count);
            Mix(ref h1, ref h2, foe.Hand.Count);

            // Crests (order-preserving)
            Mix(ref h1, ref h2, own.CrestArea.Count);
            foreach (var cr in own.CrestArea)
            {
                Mix(ref h1, ref h2, cr.Def?.CardId ?? 0);
                Mix(ref h1, ref h2, s.ReadEntityCounter(cr, xCounter));
            }
            Mix(ref h1, ref h2, foe.CrestArea.Count);
            foreach (var cr in foe.CrestArea)
            {
                Mix(ref h1, ref h2, cr.Def?.CardId ?? 0);
                Mix(ref h1, ref h2, s.ReadEntityCounter(cr, xCounter));
            }

            // ExArea (canonical sorted)
            Mix(ref h1, ref h2, own.ExArea.Count);
            foreach (var ex in own.ExArea.OrderBy(e => e.Def?.CardId ?? 0).ThenBy(e => s.EffectiveCost(e)))
            {
                Mix(ref h1, ref h2, ex.Def?.CardId ?? 0);
                Mix(ref h1, ref h2, s.EffectiveCost(ex));
            }
            Mix(ref h1, ref h2, foe.ExArea.Count);
            foreach (var ex in foe.ExArea.OrderBy(e => e.Def?.CardId ?? 0).ThenBy(e => s.EffectiveCost(e)))
            {
                Mix(ref h1, ref h2, ex.Def?.CardId ?? 0);
                Mix(ref h1, ref h2, s.EffectiveCost(ex));
            }

            // Own Board (preserves insertion/board slot order for LastWords & TurnEnd trigger order)
            Mix(ref h1, ref h2, own.Board.Count);
            foreach (var b in own.Board)
            {
                int kwBits = (b.IsEvolved ? 1 : 0) | (b.IsSuperEvolved ? 2 : 0) | (s.HasEffectiveKeyword(b, wardKw) ? 4 : 0)
                    | (s.HasEffectiveKeyword(b, stormKw) ? 8 : 0) | (s.HasEffectiveKeyword(b, rushKw) ? 16 : 0)
                    | (s.HasEffectiveKeyword(b, ambushKw) ? 32 : 0) | (s.HasEffectiveKeyword(b, barrierKw) ? 64 : 0)
                    | (s.HasEffectiveKeyword(b, baneKw) ? 128 : 0) | (s.HasEffectiveKeyword(b, cannotAtkKw) ? 256 : 0)
                    | (b.EngagedThisTurn ? 512 : 0);
                int maxAtk = b.KeywordValues.TryGetValue(maxAtkKw, out int ma) ? ma : 1;
                Mix(ref h1, ref h2, b.Def?.CardId ?? 0);
                Mix(ref h1, ref h2, ((long)b.Attack << 24) ^ ((long)b.Life << 16) ^ ((long)b.MaxLife << 8) ^ kwBits);
                Mix(ref h1, ref h2, ((long)b.AttacksThisTurn << 16) ^ ((long)maxAtk << 10) ^ ((long)b.EnteredTurn << 4) ^ s.ReadEntityCounter(b, xCounter));
            }

            // Foe Board (preserves insertion/board slot order)
            Mix(ref h1, ref h2, foe.Board.Count);
            foreach (var b in foe.Board)
            {
                int kwBits = (b.IsEvolved ? 1 : 0) | (b.IsSuperEvolved ? 2 : 0) | (s.HasEffectiveKeyword(b, wardKw) ? 4 : 0)
                    | (s.HasEffectiveKeyword(b, barrierKw) ? 8 : 0) | (s.HasEffectiveKeyword(b, ambushKw) ? 16 : 0);
                Mix(ref h1, ref h2, b.Def?.CardId ?? 0);
                Mix(ref h1, ref h2, ((long)b.Attack << 20) ^ ((long)b.Life << 12) ^ ((long)b.MaxLife << 4) ^ kwBits);
            }

            // Own Hand (canonical order-independent multiset over all card-private properties)
            var handEntries = new List<(int Cid, int EffCost, int Atk, int Life, int Sb, int X, int Fuse, int FusedTurn, int MatHash)>(own.Hand.Count);
            foreach (var hCard in own.Hand)
            {
                int matHash = 0;
                if (hCard.FusedKinds != null && hCard.FusedKinds.Count > 0)
                {
                    foreach (var m in hCard.FusedKinds.OrderBy(x => x))
                        matHash = unchecked(matHash * 31 + m);
                }
                handEntries.Add((
                    hCard.Def?.CardId ?? 0,
                    s.EffectiveCost(hCard),
                    hCard.Attack,
                    hCard.Life,
                    s.ReadEntityCounter(hCard, sbCounter),
                    s.ReadEntityCounter(hCard, xCounter),
                    s.ReadEntityCounter(hCard, fuseCounter),
                    hCard.FusedThisTurn ? 1 : 0,
                    matHash));
            }
            handEntries.Sort();
            Mix(ref h1, ref h2, handEntries.Count);
            foreach (var he in handEntries)
            {
                Mix(ref h1, ref h2, he.Cid);
                Mix(ref h1, ref h2, ((long)he.EffCost << 24) ^ ((long)he.Atk << 16) ^ ((long)he.Life << 8) ^ (he.FusedTurn << 4) ^ he.Fuse);
                Mix(ref h1, ref h2, ((long)he.Sb << 32) ^ ((long)he.X << 16) ^ (uint)he.MatHash);
            }

            return new TurnStateKey128(h1, h2);
        }
    }

    public static long Compute64(BattleState s, int viewer)
    {
        var k = Compute(s, viewer);
        return unchecked((long)(k.H1 ^ (k.H2 * 0x9E3779B97F4A7C15UL)));
    }
}
