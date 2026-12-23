using System;
using System.Buffers;
using System.Collections.Generic;
using System.Runtime.CompilerServices;

namespace ShadowverseFan.DeckSearch.V9;

/// <summary>
/// Search-local, reversible integer keys for two independent equivalences.
/// Never infer dominance from mana, life or material counts. A hash is an
/// address hint, not a proof. Every positive hit compares the complete key.
/// Mutable solver objects are snapshotted as words, never held as live keys.
/// </summary>
internal sealed class V9SearchIndex : IDisposable
{
    private struct Entry
    {
        public ulong Hash;
        public int Stamp, Offset, Count;
    }

    private readonly Dictionary<string,int> _names=new(StringComparer.Ordinal);
    private readonly ulong _hashMask;
    private int[] _words=Array.Empty<int>();
    private Entry[] _entries=Array.Empty<Entry>();
    private int _start,_cursor,_used,_stamp=1,_size;
    private ulong _rolling;
    private bool _disposed;

    internal V9SearchIndex(ulong hashMask=ulong.MaxValue) => _hashMask=hashMask;
    internal int Keys=>_used;

    public void Reset()
    {
        ObjectDisposedException.ThrowIf(_disposed,this);
        _cursor=_start=_used=0;
        _names.Clear();
        if (_stamp==int.MaxValue) { Array.Clear(_entries); _stamp=1; }
        else _stamp++;
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed=true;
        if (_entries.Length!=0) ArrayPool<Entry>.Shared.Return(_entries);
        if (_words.Length!=0) ArrayPool<int>.Shared.Return(_words);
        _entries=Array.Empty<Entry>(); _words=Array.Empty<int>();
        _names.Clear();
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private void Grow()
    {
        int len=_size==0?256:checked(_size*2);
        var table=ArrayPool<Entry>.Shared.Rent(len);
        Array.Clear(table,0,len);
        for(int i=0;i<_size;i++)
        {
            ref readonly var e=ref _entries[i];
            if (e.Stamp!=_stamp) continue;
            int slot=(int)(e.Hash & (uint)(len-1));
            while(table[slot].Stamp==_stamp) slot=(slot+1)&(len-1);
            table[slot]=e;
        }
        if (_size!=0) ArrayPool<Entry>.Shared.Return(_entries);
        _entries=table; _size=len;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private void GrowWords()
    {
        var larger=ArrayPool<int>.Shared.Rent(Math.Max(4096,checked(_words.Length*2)));
        _words.AsSpan(0,_cursor).CopyTo(larger);
        if (_words.Length!=0) ArrayPool<int>.Shared.Return(_words);
        _words=larger;
    }

    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    private void Put(int x)
    {
        if(_cursor>=_words.Length) GrowWords();
        _words[_cursor++]=x;
        _rolling=unchecked((_rolling^(uint)x)*1099511628211UL);
    }

    private void Name(string x)
    {
        if(x==null){Put(-1);return;}
        if(!_names.TryGetValue(x,out int id)) _names.Add(x,id=_names.Count);
        Put(id);
    }

    private void Begin(int tag)
    {
        ObjectDisposedException.ThrowIf(_disposed,this);
        _cursor=_start;
        _rolling=14695981039346656037UL;
        Put(tag);
    }

    private bool End()
    {
        if((_used+1)*10>=_size*7) Grow();
        int len=_cursor-_start;
        ulong hash=(_rolling^(_rolling>>32))&_hashMask;
        int slot=(int)(hash & (uint)(_size-1));
        while(_entries[slot].Stamp==_stamp)
        {
            ref readonly var e=ref _entries[slot];
            if(e.Hash==hash && e.Count==len &&
               _words.AsSpan(e.Offset,len).SequenceEqual(_words.AsSpan(_start,len)))
            {
                _cursor=_start;
                return false;
            }
            slot=(slot+1)&(_size-1);
        }
        _entries[slot]=new Entry{Stamp=_stamp,Offset=_start,Count=len,Hash=hash};
        _used++; _start=_cursor;
        return true;
    }

    private void Menu(IReadOnlyList<int[]> selections)
    {
        Put(selections.Count);
        for(int i=0;i<selections.Count;i++)
        {
            var a=selections[i]; Put(a.Length);
            foreach(int m in a) Put(m);
        }
    }

    internal bool AddWriter(V9BackwardTask t)
    {
        Begin(0);
        Put((int)t.Bucket.TerminalMode); Put(t.TurnSpan);
        Put(t.ResidualPrefix?1:0);
        if(t.ResidualPrefix) Put(t.State.EnemyLeaderLife);
        Put(t.PendingPlay); Menu(t.Modes);
        Put(t.PrefixSteps.Count);
        foreach(var s in t.PrefixSteps)
        {
            Put(s.TurnOffset); Put((int)s.ActionKind); Name(s.OperatorId);
            Put(s.SubjectEntityId); Put(s.SubjectCardId); Put(s.TargetEntityId);
            Put(s.MaterialEntityIds.Count);
            for(int i=0;i<s.MaterialEntityIds.Count;i++) Put(s.MaterialEntityIds[i]);
            Menu(s.ChoiceSelections);
        }
        return End();
    }

    // Only called between observation boundaries and within one ruleset and
    // one solve. Preserve entity order and all symbolic fields, including
    // immutable kind, traits and next synthetic id absent from old text keys.
    internal bool AddPosition(V9BackwardTask task)
    {
        Begin(1);
        var s=task.State;
        Put((int)task.Bucket.TerminalMode);
        Put(s.TurnOffset); Put(s.CurrentPlayerTurn);
        Put(s.Pp); Put(s.MaxPp); Put(s.BonusPp); Put(s.Ep); Put(s.Sep);
        Put(s.Combo); Put(s.Shadow); Put(s.Rally); Put(s.EarthSigil); Put(s.ModeBonus);
        Put(s.SelfLeaderLife); Put(s.EnemyLeaderLife); Put(s.EnemyLeaderEntityId);
        Put(s.SelfDeckCount); Put(s.EnemyDeckCount); Put(s.NextSyntheticEntityId);
        Put((s.IsSecondPlayer?1:0)|(s.UsedEarlyExtraPp?2:0)|(s.UsedLateExtraPp?4:0)
            |(s.CanActivateExtraPp?8:0)|(s.UsedExtraPpThisTurn?16:0)|(s.ManualEvolvedThisTurn?32:0)
            |(s.SelfHasVictoryCard?64:0)|(s.SelfEffectWin?128:0)|(s.SelfGrantedExtraTurn?256:0));
        Name(s.SelfReplacedDeckName);
        Put(s.Entities.Count);
        foreach(var e in s.Entities)
        {
            Put(e.Id.EntityId); Put(e.Id.Version); Put(e.Id.EntrySerial);
            Put(e.CardId); Put((int)e.Kind); Put((int)e.Owner); Put((int)e.Zone);
            Put(e.BaseCost); Put(e.EffectiveCost); Put(e.StoredCost.HasValue?1:0); Put(e.StoredCost.GetValueOrDefault());
            Put(e.Attack); Put(e.Life); Put(e.AttacksThisTurn); Put(e.MaxAttacksPerTurn);
            Put(e.FuseCount); Put(e.FuseCost); Put(e.Spellboost);
            Put((e.CanAttackFollower?1:0)|(e.CanAttackLeader?2:0)|(e.HasWard?4:0)|(e.HasStorm?8:0)|(e.HasRush?16:0)
               |(e.IsEvolved?32:0)|(e.IsSuperEvolved?64:0)|(e.FusedThisTurn?128:0)|(e.EngagedThisTurn?256:0)|(e.HandPriceSuppressed?512:0));
            Put(e.HasLiveActivationBinding?1:0); Name(e.LiveActivation?.OperatorId);
            int tiers=e.EnhanceTiers?.Count??0; Put(tiers);
            for(int j=0;j<tiers;j++) Put(e.EnhanceTiers[j]);
            int n=e.Traits?.Count??0; Put(n);
            for(int j=0;j<n;j++) Name(e.Traits[j]);
            int count=e.FusedKinds.Count; Put(count);
            // Unordered set. Sort its primitive payload only; other fields
            // (including explicit prompt order) are never reordered.
            if(count==1){foreach(int kind in e.FusedKinds) Put(kind);}
            else if(count>1)
            {
                var before=_rolling;
                int begin=_cursor;
                foreach(int kind in e.FusedKinds) Put(kind);
                _words.AsSpan(begin,count).Sort();
                _rolling=before;
                for(int j=begin;j<_cursor;j++)
                    _rolling=unchecked((_rolling^(uint)_words[j])*1099511628211UL);
            }
        }
        return End();
    }
}
