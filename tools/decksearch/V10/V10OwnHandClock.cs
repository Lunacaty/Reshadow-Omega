using System;
using System.Collections.Generic;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

// Lane-local. Internal identity is only the join key; neither it nor the
// nonacting seat's clock is emitted. Create anew/reset on each natural match.
internal sealed class V10OwnHandClock
{
    private readonly record struct Entry(int Entity, int Serial);
    private readonly Dictionary<Entry, int>[] _entered = { new(), new() };
    private readonly HashSet<Entry>[] _present = { new(), new() };
    private readonly List<Entry> _removed = new();

    public void Reset(BattleState state)
    {
        foreach (var seat in _entered) seat.Clear();
        Observe(state);
    }

    // One call after each successful native transition, not AR prefix picks.
    public void Observe(BattleState state)
    {
        ArgumentNullException.ThrowIfNull(state);
        for (int seat = 0; seat < 2; seat++)
        {
            var present = _present[seat];
            var entered = _entered[seat];
            int now = state.PlayerTurnNumber(seat);
            present.Clear();
            foreach (var card in state.Players[seat].Hand)
            {
                var entry = new Entry(card.EntityId, card.EntrySerial);
                present.Add(entry);
                entered.TryAdd(entry, now);
            }
            _removed.Clear();
            foreach (var entry in entered.Keys)
                if (!present.Contains(entry)) _removed.Add(entry);
            foreach (var entry in _removed) entered.Remove(entry);
        }
    }

    // Exact physical iteration order used by V9 AddZone(me.Hand, 0, true).
    // -1 is genuinely unobserved; zero marks a known current-turn entry.
    public int[] CaptureAges(BattleState state, int actor)
    {
        ArgumentNullException.ThrowIfNull(state);
        if ((uint)actor >= 2) throw new ArgumentOutOfRangeException(nameof(actor));
        var hand = state.Players[actor].Hand;
        var ages = new int[hand.Count];
        CaptureAges(state, actor, ages);
        return ages;
    }

    public void CaptureAges(BattleState state, int actor, Span<int> dst)
    {
        ArgumentNullException.ThrowIfNull(state);
        if ((uint)actor >= 2) throw new ArgumentOutOfRangeException(nameof(actor));
        var hand = state.Players[actor].Hand;
        if (dst.Length < hand.Count) throw new ArgumentException("Destination span shorter than hand count.", nameof(dst));
        int now = state.PlayerTurnNumber(actor);
        for (int i = 0; i < hand.Count; i++)
        {
            var c = hand[i];
            dst[i] = _entered[actor].TryGetValue(new(c.EntityId, c.EntrySerial), out int then)
                && now >= then ? now - then : -1;
        }
    }

    public int GetHeldTurns(BattleState state, int actor, RuntimeEntity card)
    {
        if (state == null || card == null || (uint)actor >= 2) return -1;
        int now = state.PlayerTurnNumber(actor);
        return _entered[actor].TryGetValue(new(card.EntityId, card.EntrySerial), out int then) && now >= then
            ? now - then
            : -1;
    }

    public V10OwnHandClock Clone()
    {
        var copy = new V10OwnHandClock();
        copy.CopyFrom(this);
        return copy;
    }

    public void CopyFrom(V10OwnHandClock src)
    {
        if (src == null) return;
        for (int seat = 0; seat < 2; seat++)
        {
            _entered[seat].Clear();
            foreach (var kv in src._entered[seat])
                _entered[seat][kv.Key] = kv.Value;
        }
    }
}