using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — Strict Actor-Local Public Observation & Tensor Encoder
// (Sections 3.1, 4.1, 4.2, 8 & Appendix)
//
// Invariants enforced by construction:
//   1. Never reads opponent hidden hand or either player's hidden deck order.
//   2. Raw EntityId / CardId NEVER appear in float features; actor-local Ref
//      and Version are allocated strictly per seat in visible encounter order.
//   3. All fusion materials are preserved via CSR (material_ptr, material_idx).
//   4. Deterministic fusion products are derived strictly via V9RuleGraph AST
//      (ZERO hypothetical engine forks / rollouts).
// ============================================================================

public sealed class V9SeatTracker
{
    public const int MaxStoredEvents = 96;
    public const int MaxExtendedEvents = 192;
    public const int MaxV10VisibleEvents = 4096;

    private readonly int _seat;
    private readonly Dictionary<int, int> _entityToLocalRef = new();
    private readonly Dictionary<int, int> _entityToSeenSerial = new();
    private readonly Dictionary<int, int> _entityToVersion = new();
    private readonly Dictionary<int, int> _ownInitialDeckCounts = new();
    // The queue bounds hot updates. Older immutable receipts remain part of the
    // actual prefix (also on forks), not a hidden state from a different network.
    internal readonly List<(float[] Row,int Subject,int Target)> Archive=new();
    private readonly List<float[]> _events = new();
    private readonly List<int> _eventSubjRules = new();
    private readonly List<int> _eventTargRules = new();
    private int _nextLocalRef;
    private readonly Dictionary<int,(int Version,int Zone,int Cost,bool Own)> _lastVisible = new();
    private int _oppMulliganTossCount;
    // Slot identities are implementation details, not public hand coordinates.
    // A named departure can only invalidate a matching face. The union of two
    // different public names is NOT a wildcard. Zero is reserved for opaque loss.
    private readonly Dictionary<(int Id,int Entry),HashSet<int>> _ambiguous = new();
    internal V9HandEvidence Receipts { get; private set; } = new();
    private readonly HashSet<(int Id,int Entry)> _postDraw = new();
    private int _postLow, _postHigh;

    internal bool Extended { get; }
    private readonly bool _exactTimeline;
    private float EventTurn(int turn) => _exactTimeline ? turn/12f : Math.Clamp(turn/12f,0f,2f);
    public V9SeatTracker(int seat, IEnumerable<int> ownInitialDeckCardIds = null, bool extended=false, bool exactTimeline=false)
    {
        _seat = seat; Extended=extended; _exactTimeline=exactTimeline;
        if (ownInitialDeckCardIds != null)
        {
            foreach (int cid in ownInitialDeckCardIds)
                _ownInitialDeckCounts[cid] = _ownInitialDeckCounts.GetValueOrDefault(cid) + 1;
        }
    }

    public int Seat => _seat;
    public IReadOnlyList<float[]> Events => _events;
    public IReadOnlyList<int> EventSubjectRules => _eventSubjRules;
    public IReadOnlyList<int> EventTargetRules => _eventTargRules;
    public int OpponentMulliganTossCount => _oppMulliganTossCount;
    internal void RecordOpponentMulliganToss(int count,int opening=0)
    {
        _oppMulliganTossCount = Math.Max(0,count);
        Receipts.Opening(opening,_oppMulliganTossCount);
    }

    private void PushEvent(float[] row, int subjRule = -1, int targRule = -1)
    {
        // V10 keeps its complete captured timeline within an explicit lane cap.
        // Reject before mutating any of the three aligned lists.
        if (_exactTimeline && _events.Count >= MaxV10VisibleEvents)
            throw new InvalidOperationException("V10 visible history exceeded its lane limit; no events were dropped.");
        _events.Add(row);
        _eventSubjRules.Add(subjRule);
        _eventTargRules.Add(targRule);
        int cap = Extended ? MaxExtendedEvents : MaxStoredEvents;
        if (!_exactTimeline && _events.Count > cap)
        {
            // Fixed sliding window: drop oldest event instead of unbounded Archive growth.
            _events.RemoveAt(0);
            _eventSubjRules.RemoveAt(0);
            _eventTargRules.RemoveAt(0);
        }
    }

    public V9SeatTracker Clone()
    {
        var c = new V9SeatTracker(_seat, extended: Extended, exactTimeline: _exactTimeline);
        foreach (var kv in _entityToLocalRef) c._entityToLocalRef[kv.Key] = kv.Value;
        foreach (var kv in _entityToSeenSerial) c._entityToSeenSerial[kv.Key] = kv.Value;
        foreach (var kv in _entityToVersion) c._entityToVersion[kv.Key] = kv.Value;
        foreach (var kv in _ownInitialDeckCounts) c._ownInitialDeckCounts[kv.Key] = kv.Value;
        foreach (var kv in _remaining) c._remaining[kv.Key] = kv.Value;
        c._known=_known;
        c._oppMulliganTossCount = _oppMulliganTossCount;
        c.Archive.AddRange(Archive);
        foreach (var ev in _events) c._events.Add((float[])ev.Clone());
        c._eventSubjRules.AddRange(_eventSubjRules);
        c._eventTargRules.AddRange(_eventTargRules);
        c._nextLocalRef = _nextLocalRef;
        foreach(var kv in _ambiguous) c._ambiguous.Add(kv.Key,new(kv.Value));
        c.Receipts=Receipts.Clone();
        c._postDraw.UnionWith(_postDraw);
        c._postLow=_postLow; c._postHigh=_postHigh;
        foreach(var kv in _lastVisible) c._lastVisible.Add(kv.Key,kv.Value);
        return c;
    }

    public (int Ref, int Version) GetOrAllocateLocalRef(RuntimeEntity ent)
    {
        if (ent == null) return (-1, 0);
        if (!_entityToLocalRef.TryGetValue(ent.EntityId, out int lref))
        {
            lref = _nextLocalRef++;
            _entityToLocalRef[ent.EntityId] = lref;
            _entityToSeenSerial[ent.EntityId] = ent.EntrySerial;
            _entityToVersion[ent.EntityId] = 1;
        }
        else if (_entityToSeenSerial.TryGetValue(ent.EntityId, out int prevSerial) && prevSerial != ent.EntrySerial)
        {
            _entityToSeenSerial[ent.EntityId] = ent.EntrySerial;
            _entityToVersion[ent.EntityId] = _entityToVersion.GetValueOrDefault(ent.EntityId, 1) + 1;
        }
        return (lref, _entityToVersion[ent.EntityId]);
    }

    internal V9PublicHand OpponentSlots(BattleState state, PublicHandTracker hand, bool pending)
    {
        if (hand == null) return null;
        var slots=hand.SnapshotHandViews(state,midAbilityPending:pending);
        int[] epochs=state.Players[1-_seat].ReplacedDeckEpoch>0 ? new int[slots.Length] : null;
        for(int i=0;i<slots.Length;i++)
        {
            var s=slots[i]; var key=(s.EntityId,s.EntrySerial);
            if(epochs!=null) epochs[i]=_postDraw.Contains(key) ? 1 : 0;
            if(s.IsCurrentlyRevealed) continue;
            // Even *sorted* turns-held/boost/origin tokens leak which material
            // was consumed if we take the surviving IDs from the live kernel.
            // Preserve an independent, publicly known face on an unrelated play.
            if(_ambiguous.TryGetValue(key,out var possible) &&
               (possible.Contains(0) || s.KnownCardId is not int face || (possible.Contains(face) || state.CardDefOf(face)?.PlayVariants?.Any(v=>possible.Contains(v.CardId))==true)))
            {
                if(epochs!=null) epochs[i]=-1;
                s=s with { TurnEntered=0, TurnsHeld=0, KeptInMulligan=false, Origin=HandSlotOrigin.Unknown,
                           SpellboostCountReceived=0, KnownCardId=null };
            }
            slots[i]=s with { FuseCountOnSlot=0, OriginalDeckCardId=null };
        }
        return new V9PublicHand(slots,epochs,_postLow,_postHigh);
    }

    private void ObserveHandBoundary(BattleState state,int start,int before)
    {
        var other=state.Players[1-_seat];
        int barrier=-1, replaceAt=-1, incoming=0, disclosed=0, preReplaceDisclosed=0;
        HashSet<int> possible=null;
        // Any unknown departure breaks the link to the preceding multiset.
        // Decide that from public events and counts, never the removed entity.
        void Loss(int index,int face)
        {
            barrier=index;
            (possible??=new()).Add(face);
        }
        bool named=other.ReplacedDeckEpoch>0;
        for(int j=start;j<state.EventLog.Count;j++)
        {
            var ev=state.EventLog[j];
            if(ev==null) continue;
            var snap=ev.Subject?.Snapshot;
            int owner=ev.PlayerId is 0 or 1 ? ev.PlayerId : snap?.PlayerId??-1;
            if(owner!=1-_seat) continue;
            switch(ev.Kind)
            {
                case CoreEvent.OnDeckReplaced:
                    replaceAt=j; preReplaceDisclosed=disclosed; _postLow=_postHigh=0; _postDraw.Clear(); break;
                case CoreEvent.OnDeckToHand when named:
                    _postLow++; _postHigh++; break;
                case CoreEvent.OnAddToHand:
                    incoming++; break;
                case CoreEvent.OnPlay:
                case CoreEvent.OnDiscard:
                    disclosed++; Loss(j,Math.Max(0,snap?.CardId??0));
                    if(ev.Kind==CoreEvent.OnPlay && snap?.BaseCardId>0 &&
                       state.CardDefOf(snap.BaseCardId) is { } def &&
                       (ReferenceEquals(def.CrystallizeDef,snap.Def) || def.AccelerateDefs?.Contains(snap.Def)==true))
                        Loss(j,def.CardId);
                    break;
                case CoreEvent.OnFuse:
                case CoreEvent.OnFusedMaterial:
                case CoreEvent.OnAddToDeck:
                case CoreEvent.OnCardRevealed:
                case CoreEvent.OnBanish when ev.SecondaryAmount==(int)ZoneRef.Hand:
                    Loss(j,0); break;
            }
        }
        int leaving=before>=0 ? Math.Max(0,before+incoming-other.Hand.Count) : 0;
        if(leaving>disclosed && possible?.Contains(0)!=true) Loss(state.EventLog.Count,0);
        if(Extended) Receipts.Observe(state,1-_seat,start,leaving,barrier);
        int postLeaving = replaceAt >= 0 ? Math.Max(0, leaving - preReplaceDisclosed) : leaving;
        _postLow=Math.Clamp(_postLow-postLeaving,0,other.Hand.Count);
        _postHigh=Math.Min(_postHigh,other.Hand.Count);
        if(barrier>=0)
        {
            foreach(var h in other.Hand)
            {
                if(h.IsRevealed) continue;
                var key=(h.EntityId,h.EntrySerial);
                if(!_ambiguous.TryGetValue(key,out var prior)) _ambiguous.Add(key,prior=new());
                prior.UnionWith(possible);
            }
        }
        // Fresh receipts *after* the ambiguous action are independent facts.
        // Never reconnect an old concealed card using a surviving physical ID.
        for(int j=Math.Max(start,barrier+1);j<state.EventLog.Count;j++)
        {
            var ev=state.EventLog[j];
            if(ev?.Subject is not { } r || ev.PlayerId!=1-_seat) continue;
            if(ev.Kind is CoreEvent.OnAddToHand or CoreEvent.OnDeckToHand or CoreEvent.OnReturnToHand)
            {
                var key=(r.EntityId,r.EntrySerial);
                _ambiguous.Remove(key);
                if(named && ev.Kind==CoreEvent.OnDeckToHand && j>replaceAt) _postDraw.Add(key);
            }
        }
    }

    // Only what this seat knows: printed list + own draw/return receipts, never Deck contents.
    // A generated card with the same name as a real copy must not deplete the list twice.
    private readonly Dictionary<int,int> _remaining = new();
    private bool _known;

    internal void ResetOpening(BattleState state)
    {
        _remaining.Clear();
        foreach (var (id,n) in _ownInitialDeckCounts) _remaining[id]=n;
        _known = _remaining.Count>0;
        foreach(var card in state.Players[_seat].Hand) Adjust(card.Def?.CardId??0,-1);
        CheckCount(state);
    }

    private void Adjust(int id,int change)
    {
        int count=_remaining.GetValueOrDefault(id)+change;
        if(id<=0 || count<0) { _known=false; return; }
        _remaining[id]=count;
    }

    private void CheckCount(BattleState state)
    {
        // For an unobserved transfer (e.g. an invoke), mark unknown, not a fake zero.
        if(_remaining.Values.Sum()!=state.Players[_seat].Deck.Count) _known=false;
    }

    internal void ObserveKernel(BattleState state, int firstEvent, V9RuleGraphIndex ruleIndex = null,
                                int previousOpponentHand=-1)
    {
        ObserveHandBoundary(state,firstEvent,previousOpponentHand);
        // Suppress AddToHand only when a real Draw receipt exists. A deck tutor
        // emits DeckToHand + AddToHand but no Draw, and must remain visible once.
        Dictionary<int,int> unaccountedSummons = null;
        HashSet<int> accountedDepartures = null;
        HashSet<(int EntityId, int EntrySerial)> drawnKeysInBatch = null;
        if (Extended)
        {
            for (int j = firstEvent; j < state.EventLog.Count; j++)
            {
                var ej = state.EventLog[j];
                if (ej != null && ej.Kind == CoreEvent.OnDraw && ej.Subject is { } dr)
                    (drawnKeysInBatch ??= new()).Add((dr.EntityId, dr.EntrySerial));
            }
        }

        for(int i=firstEvent;i<state.EventLog.Count;i++)
        {
            var ev=state.EventLog[i];
            if (ev == null) continue;
            var snap=ev.Subject?.Snapshot;
            int evOwner = ev.PlayerId is 0 or 1 ? ev.PlayerId : (snap != null && snap.PlayerId is 0 or 1 ? snap.PlayerId : -1);
            // Interruption of visibility is an event, not a property of the
            // final snapshot. A single effect may shuffle AND redraw a copy.
            if (ev.Kind==CoreEvent.OnAddToDeck && ev.Subject is { } hidden)
                ForgetIdentity(hidden.EntityId);

            if(evOwner==_seat)
            {
                switch(ev.Kind)
                {
                    case CoreEvent.OnDeckReplaced:
                        _remaining.Clear();
                        unaccountedSummons?.Clear();
                        accountedDepartures?.Clear();
                        var list=string.IsNullOrEmpty(ev.CounterName) ? null : state.DeckDefs?.Expand(ev.CounterName);
                        _known=list!=null && list.Count()==ev.Amount;
                        if(_known) foreach(int cid in list) Adjust(cid,1);
                        break;
                    case CoreEvent.OnAddToDeck:
                        if(_known) Adjust(snap?.CardId??0,1);
                        break;
                    case CoreEvent.OnCardBurned when snap?.Zone==ZoneRef.Deck:
                    case CoreEvent.OnDeckToHand:
                    case CoreEvent.OnInvoke:
                    case CoreEvent.OnDestroy when snap?.Zone==ZoneRef.Deck:
                    case CoreEvent.OnBanish when (ZoneRef)ev.SecondaryAmount==ZoneRef.Deck || snap?.Zone==ZoneRef.Deck:
                        if (_known) Adjust(snap?.CardId ?? 0, -1);
                        if (ev.Subject is { } departed)
                            (accountedDepartures ??= new()).Add(departed.EntityId);
                        break;
                    case CoreEvent.OnSummon when snap?.Zone == ZoneRef.Board && ev.SecondaryAmount != 0:
                        // MoveEntity emits both EnterField and Summon *after* the move.
                        // Only the latter distinguishes a non-played entry. Do not count
                        // a generated body, invoke, or summon from the visible hand twice.
                        if (_known && ev.Subject is { } arrival && !_entityToLocalRef.ContainsKey(arrival.EntityId)
                            && _remaining.GetValueOrDefault(snap.CardId) > 0)
                            (unaccountedSummons ??= new())[arrival.EntityId] = snap.CardId;
                        break;
                }
            }
            if(!Extended) continue;

            // Complete public Battle Log mirroring FogOfWarSanitizer (strictly zero hidden opponent identity leak!)
            if (evOwner is not (0 or 1)) continue;
            bool isOwn = evOwner == _seat;
            int turn = state.PlayerTurnNumber(evOwner);

            int RuleOf(EntitySnapshot s)
            {
                if (ruleIndex == null || s?.Def == null) return -1;
                if (s.Def.Kind == CardKind.Crest)
                {
                    int cr = ruleIndex.GetCrestRule(s.Def.CardId, s.Def.ArtCardId);
                    if (cr >= 0) return cr;
                }
                else if (s.Def.Kind == CardKind.Faith)
                {
                    int fr = ruleIndex.GetFaithRule(s.Def.CardId, s.Def.ArtCardId);
                    if (fr >= 0) return fr;
                }
                return V9PublicState.PlayRule(ruleIndex, s.Def);
            }
            int VisibleObjectRule()
            {
                if (ev.Object is not { } obj || obj.Snapshot is not { } s) return -1;
                // ObjectEntityId is not an exposed card face. A damage source or ability
                // target may be an unrevealed hand card, even when the subject is public.
                if (s.Zone is ZoneRef.Leader or ZoneRef.Board or ZoneRef.CrestArea ||
                    s.PlayerId == _seat && s.Zone is ZoneRef.Hand or ZoneRef.ExArea ||
                    state.GetLive(obj.EntityId, obj.EntrySerial)?.IsRevealed == true)
                    return RuleOf(s);
                return -1;
            }
            int RefOf(EntityRef? er)
            {
                if (er is not { } r) return -1;
                var live = state.GetLive(r.EntityId, r.EntrySerial);
                return live != null && _entityToLocalRef.TryGetValue(live.EntityId, out int lr) ? lr : -1;
            }

            if(ev.Kind is CoreEvent.OnSelectMode or CoreEvent.OnBuff or CoreEvent.OnTransform ||
               ev.Kind==CoreEvent.OnKeywordModified && ev.CounterName=="barrier" && ev.Amount<0)
            {
                // SelectMode exposes an occurrence, not the other player's private answers.
                bool mode=ev.Kind==CoreEvent.OnSelectMode;
                if(!mode && !(snap?.Zone is ZoneRef.Board or ZoneRef.CrestArea or ZoneRef.Leader ||
                    snap?.PlayerId==_seat && snap.Zone is ZoneRef.Hand or ZoneRef.ExArea)) continue;
                var row=new float[V9ObservationEncoder.EventDim];
                row[11]=1; row[16]=isOwn?1:-1; row[17]=turn/12f; row[26]=1;
                row[30]=ev.Kind switch { CoreEvent.OnSelectMode=>0.25f,CoreEvent.OnBuff=>0.5f,
                    CoreEvent.OnTransform=>0.75f,_=>1f };
                if(!mode)
                {
                    row[18]=(RefOf(ev.Subject)+1)/32f;
                    row[20]=ev.Amount/10f; row[21]=ev.SecondaryAmount/10f;
                }
                PushEvent(row,mode?-1:RuleOf(snap),mode?-1:VisibleObjectRule());
            }
            else if (ev.Kind == CoreEvent.OnAbilityActivated)
            {
                // Public if on Board/CrestArea/Leader, or own seat (skip noisy hand-passive ticks)
                if (snap?.Zone == ZoneRef.Hand && !isOwn) continue;
                bool pub = isOwn || snap?.Zone is ZoneRef.Board or ZoneRef.CrestArea or ZoneRef.Leader;
                if (!pub) continue;
                var row = new float[V9ObservationEncoder.EventDim];
                row[11] = 1f; // AbilityActivated
                row[16] = isOwn ? 1f : -1f;
                row[17] = EventTurn(turn);
                int sRef = RefOf(ev.Subject);
                if (sRef >= 0) row[18] = (sRef + 1) / 32f;
                row[26] = 1f; // isReveal/public
                row[28] = snap?.Zone == ZoneRef.CrestArea ? 1f : (snap?.Zone == ZoneRef.Board ? 0.5f : 0f);
                PushEvent(row, RuleOf(snap), VisibleObjectRule());
            }
            else if (ev.Kind is CoreEvent.OnDamaged or CoreEvent.OnHealed
                     && snap?.Zone is ZoneRef.Leader or ZoneRef.Board)
            {
                int tgtOwner = snap.PlayerId is 0 or 1 ? snap.PlayerId : evOwner;
                var row = new float[V9ObservationEncoder.EventDim];
                row[12] = 1f; // DamageOrHeal
                row[16] = tgtOwner == _seat ? 1f : -1f;
                row[17] = EventTurn(state.PlayerTurnNumber(tgtOwner));
                int sRef = RefOf(ev.Subject);
                if (sRef >= 0) row[18] = (sRef + 1) / 32f;
                row[22] = ev.Kind == CoreEvent.OnDamaged ? Math.Clamp(ev.Amount / 10f, 0f, 2f) : 0f;
                row[23] = ev.Kind == CoreEvent.OnHealed ? Math.Clamp(ev.Amount / 10f, 0f, 2f) : 0f;
                row[25] = snap.Zone == ZoneRef.Leader ? 1f : 0f;
                row[26] = 1f;
                PushEvent(row, RuleOf(snap), VisibleObjectRule());
            }
            else if (ev.Kind is CoreEvent.OnDestroy or CoreEvent.OnBanish or CoreEvent.OnDiscard
                     or CoreEvent.OnReturnToHand or CoreEvent.OnCardRevealed or CoreEvent.OnInvoke or CoreEvent.OnDeckReplaced)
            {
                // P0-B4: Account for KernelV3 post-move snapshot zones (OnBanish uses SecondaryAmount; OnReturnToHand is always board->hand; ExpireCrest sets Zone=None!)
                bool pub = isOwn
                    || ev.Kind is CoreEvent.OnDiscard or CoreEvent.OnReturnToHand or CoreEvent.OnCardRevealed or CoreEvent.OnInvoke or CoreEvent.OnDeckReplaced
                    || (ev.Kind == CoreEvent.OnBanish && (ZoneRef)ev.SecondaryAmount is ZoneRef.Board or ZoneRef.CrestArea)
                    || (ev.Kind == CoreEvent.OnDestroy && (snap?.Zone is ZoneRef.Board or ZoneRef.CrestArea || snap?.Def?.Kind is CardKind.Crest or CardKind.Faith));
                if (!pub) continue;
                var row = new float[V9ObservationEncoder.EventDim];
                row[13] = 1f; // ZoneTransferPublic
                row[16] = isOwn ? 1f : -1f;
                row[17] = EventTurn(turn);
                int sRef = RefOf(ev.Subject);
                if (sRef >= 0) row[18] = (sRef + 1) / 32f;
                row[20] = snap != null ? Math.Clamp(snap.Cost / 10f, 0f, 2f) : 0f;
                row[21] = Math.Clamp(ev.Amount / 10f, -2f, 2f);
                row[26] = 1f;
                row[28] = ev.Kind switch
                {
                    CoreEvent.OnDestroy => 0.15f,
                    CoreEvent.OnBanish => 0.30f,
                    CoreEvent.OnDiscard => 0.45f,
                    CoreEvent.OnReturnToHand => 0.60f,
                    CoreEvent.OnCardRevealed => 0.75f,
                    CoreEvent.OnInvoke => 0.90f,
                    _ => 1.0f, // OnDeckReplaced
                };
                int sr = ev.Kind == CoreEvent.OnDeckReplaced ? -1 : RuleOf(snap);
                PushEvent(row, sr, -1);
            }
            else if (ev.Kind is CoreEvent.OnCardBurned or CoreEvent.OnDraw or CoreEvent.OnAddToHand or CoreEvent.OnFuse)
            {
                // Deduplicate only an AddToHand paired with a visible OnDraw.
                if (ev.Kind == CoreEvent.OnAddToHand && drawnKeysInBatch != null && ev.Subject is { } addR
                    && drawnKeysInBatch.Contains((addR.EntityId, addR.EntrySerial)))
                    continue;
                // STRICT FOG-OF-WAR: Never expose hidden opponent card identity on draw/burn/add-to-hand/fuse!
                var row = new float[V9ObservationEncoder.EventDim];
                row[14] = 1f; // CardFlowOrBurn
                row[16] = isOwn ? 1f : -1f;
                row[17] = EventTurn(turn);
                row[24] = ev.Kind == CoreEvent.OnCardBurned ? 1f : 0f;
                row[21] = Math.Clamp(Math.Max(1, ev.Amount) / 5f, 0f, 2f);
                row[26] = 1f;
                row[28] = ev.Kind switch
                {
                    CoreEvent.OnDraw => 0.25f,
                    CoreEvent.OnAddToHand => 0.50f,
                    CoreEvent.OnCardBurned => 0.75f,
                    _ => 1.0f, // OnFuse
                };
                int sr = (isOwn && ev.Kind != CoreEvent.OnFuse) ? RuleOf(snap) : -1;
                PushEvent(row, sr, -1);
            }
        }
        if (_known && unaccountedSummons != null)
        {
            if (accountedDepartures != null)
                foreach (int id in accountedDepartures) unaccountedSummons.Remove(id);
            int missing = _remaining.Values.Sum() - state.Players[_seat].Deck.Count;
            // Only public, uniquely accountable transfers. On ambiguity CheckCount
            // must mark the ledger unknown; never inspect a hidden deck to repair it.
            if (missing > 0 && unaccountedSummons.Count == missing)
                foreach (int id in unaccountedSummons.Values) Adjust(id, -1);
        }
        CheckCount(state);
    }

    internal IEnumerable<(int Card,int Start,int Remaining,bool Known)> DeckView(BattleState state)
    {
        bool known = _known && _remaining.Values.Sum()==state.Players[_seat].Deck.Count;
        foreach(var id in _ownInitialDeckCounts.Keys.Union(known ? _remaining.Keys : Enumerable.Empty<int>()))
            yield return (id,_ownInitialDeckCounts.GetValueOrDefault(id),known ? _remaining.GetValueOrDefault(id) : 0,known);
    }

    public float EstimateOwnRemainingDeckRatio(BattleState state, int cardId)
    {
        if(!_known || cardId<=0) return 0;
        int n=state.Players[_seat].Deck.Count;
        return n>0 && _remaining.Values.Sum()==n ? _remaining.GetValueOrDefault(cardId)/(float)n : 0f;
    }

    public void RecordVisibleEvent(
        int actorSeat,
        int turnNumber,
        int opCode,
        RuntimeEntity subject,
        RuntimeEntity target,
        int cost,
        int value,
        int dmg,
        int heal,
        int cardDelta,
        int ppDelta,
        bool isReveal,
        bool isTurnBoundary,
        int subjRule = -1,
        int targRule = -1)
    {
        var ev = new float[V9ObservationEncoder.EventDim];
        if (opCode is >= 0 and < 16) ev[opCode] = 1f;
        ev[16] = actorSeat == _seat ? 1f : -1f;
        ev[17] = EventTurn(turnNumber);
        int sRef = subject != null ? GetOrAllocateLocalRef(subject).Ref : -1;
        int tRef = target != null ? GetOrAllocateLocalRef(target).Ref : -1;
        ev[18] = sRef >= 0 ? (Extended ? (sRef+1)/32f : Math.Clamp((sRef+1)/32f,0f,2f)) : 0f;
        ev[19] = tRef >= 0 ? (Extended ? (tRef+1)/32f : Math.Clamp((tRef+1)/32f,0f,2f)) : 0f;
        ev[20] = Math.Clamp(cost / 10f, 0f, 2f);
        ev[21] = Math.Clamp(value / 10f, -2f, 2f);
        ev[22] = Math.Clamp(dmg / 10f, 0f, 2f);
        ev[23] = Math.Clamp(heal / 10f, 0f, 2f);
        ev[24] = Math.Clamp(cardDelta / 5f, -2f, 2f);
        ev[25] = Math.Clamp(ppDelta / 10f, -2f, 2f);
        ev[26] = isReveal ? 1f : 0f;
        ev[27] = isTurnBoundary ? 1f : 0f;

        PushEvent(ev, subjRule, targRule);
    }

    // Never reconnect an entity solely because the internal engine ID survived a
    // hand concealment or a shuffle. Keep old events and never recycle viewer refs.
    internal void ForgetIdentity(int id)
    {
        _entityToLocalRef.Remove(id);
        _entityToSeenSerial.Remove(id);
        _entityToVersion.Remove(id);
    }

    internal void DropInvisible(HashSet<int> currentlyVisible)
    {
        foreach (int id in _entityToLocalRef.Keys.Where(id=>!currentlyVisible.Contains(id)).ToArray())
            ForgetIdentity(id);
    }
    internal void ForgetConcealed(BattleState state)
    {
        if(_ambiguous.Count>0 || _postDraw.Count>0)
        {
            var foe=state.Players[1-_seat];
            foreach(var key in _ambiguous.Keys.Where(k=>!foe.Hand.Any(h=>
                h.EntityId==k.Id && h.EntrySerial==k.Entry && !h.IsRevealed)).ToArray())
                _ambiguous.Remove(key);
            _postDraw.RemoveWhere(k=>!foe.Hand.Any(h=>h.EntityId==k.Id && h.EntrySerial==k.Entry));
        }
        if (!Extended || _entityToLocalRef.Count==0) return;
        var visible = new HashSet<int>();
        for (int i=0;i<2;i++)
        {
            var p=state.Players[i];
            if (p.Leader!=null) visible.Add(p.Leader.EntityId);
            foreach (var e in p.Hand) if (i==_seat || e.IsRevealed) visible.Add(e.EntityId);
            foreach (var e in p.ExArea) if (i==_seat || e.IsRevealed) visible.Add(e.EntityId);
            foreach (var e in p.Board) visible.Add(e.EntityId);
            if(i==_seat)
            {
                foreach (var e in p.Cemetery) visible.Add(e.EntityId);
                foreach (var e in p.Banished) visible.Add(e.EntityId);
            }
            foreach (var e in p.CrestArea) visible.Add(e.EntityId);
        }
        DropInvisible(visible);
    }

    internal void RecordVisibleChanges(List<(RuntimeEntity Ent,int ZoneCode,bool IsSelf)> visible,
        BattleState state, int turn, V9RuleGraphIndex ruleIndex = null)
    {
        if (!Extended) return;
        var updated = new HashSet<int>();
        foreach (var (entity,zone,self) in visible)
        {
            if (zone == 6) continue; // Transient prompt-injected candidates never enter _lastVisible
            var (reference,version)=GetOrAllocateLocalRef(entity);
            int cost=state.EffectiveCost(entity);
            updated.Add(reference);
            if (_lastVisible.TryGetValue(reference,out var was) && was!=(version,zone,cost,self))
                Change(reference,was,version,zone,cost,self, ruleIndex != null ? V9PublicState.EntityRule(ruleIndex, entity) : -1);
            _lastVisible[reference]=(version,zone,cost,self);
        }
        foreach (int lost in _lastVisible.Keys.Where(i=>!updated.Contains(i)).ToArray())
        {
            var was=_lastVisible[lost];
            // No inference about a hidden destination, hidden mutations or its current owner.
            Change(lost,was,0,-1,0,was.Own, -1);
            _lastVisible.Remove(lost);
        }
        void Change(int key,(int Version,int Zone,int Cost,bool Own) prior,int version,int zone,int cost,bool self, int subjRule)
        {
            var ev=new float[V9ObservationEncoder.EventDim];
            ev[10]=1; ev[26]=1; ev[16]=self?1:-1; ev[17]=turn/12f;
            ev[18]=(key+1)/32f; ev[29]=version/4f; ev[20]=prior.Cost/10f; ev[21]=cost/10f;
            ev[22]=(prior.Zone+1)/8f; ev[23]=(zone+1)/8f; ev[24]=prior.Version/4f;
            ev[25]=prior.Own?1:-1;
            PushEvent(ev, subjRule, -1);
        }
    }

    // Selected private entities are visible only to their owner. Copy their *old* local
    // references/version from the actual pre-action menu. Raw choice IDs are never features.
    internal void RecordVisibleBinding(V9EncodedObservation obs, int selected, bool prompt, IReadOnlyList<int> overrideSelectedRows = null)
    {
        if (!Extended || obs == null) return;
        int off = selected * V9ObservationEncoder.LegalDim;
        if (prompt)
        {
            var e = new float[V9ObservationEncoder.EventDim];
            e[15] = 1f; e[16] = 1f; e[17] = obs.TurnNumber / 12f;
            e[20] = obs.LegalFeats[off+27]; e[21] = obs.LegalFeats[off+12];
            e[22] = obs.LegalFeats[off+16]; e[23] = obs.LegalFeats[off+17];
            e[24] = overrideSelectedRows != null
                ? Math.Clamp(overrideSelectedRows.Count / 4f, 0f, 2f)
                : obs.LegalFeats[off+18];
            e[25] = obs.LegalFeats[off+22];
            e[28] = 1f; // prompt binding subkind
            PushEvent(e, obs.ActionRules[selected], obs.ProductRules[selected]);
        }
        if (overrideSelectedRows != null)
        {
            for (int idx = 0; idx < overrideSelectedRows.Count; idx++)
            {
                int mid = overrideSelectedRows[idx];
                if ((uint)mid >= (uint)obs.EntityCount) continue;
                int o = mid * V9ObservationEncoder.EntityDim;
                var e = new float[V9ObservationEncoder.EventDim];
                e[15] = 1f; e[16] = 1f; e[17] = obs.TurnNumber / 12f;
                e[18] = obs.EntityFeats[o+15]; e[29] = obs.EntityFeats[o+12];
                e[20] = obs.EntityFeats[o+13]; e[21] = (idx + 1) / 8f;
                e[28] = 0.5f; // material binding subkind
                if (obs.EntityFeats[o+68]>0) { e[24]=1; e[25]=obs.EntityFeats[o+69]; }
                PushEvent(e, obs.EntityRules[mid], -1);
            }
            return;
        }
        for (int m = obs.MaterialPtr[selected]; m < obs.MaterialPtr[selected+1]; m++)
        {
            int mid = obs.MaterialIdx[m];
            int o = mid * V9ObservationEncoder.EntityDim;
            var e = new float[V9ObservationEncoder.EventDim];
            e[15] = 1f; e[16] = 1f; e[17] = obs.TurnNumber / 12f;
            e[18] = obs.EntityFeats[o+15]; e[29] = obs.EntityFeats[o+12];
            e[20] = obs.EntityFeats[o+13]; e[21] = (m-obs.MaterialPtr[selected]+1)/8f;
            e[28] = 0.5f; // material binding subkind
            if (obs.EntityFeats[o+68]>0) { e[24]=1; e[25]=obs.EntityFeats[o+69]; }
            PushEvent(e, obs.EntityRules[mid], -1);
        }
    }
}

public sealed class V9EncodedObservation
{
    public int Seat { get; init; }
    public int TurnNumber { get; init; }
    public bool IsChoicePrompt { get; init; }
    public float[] GlobalVec { get; init; } = Array.Empty<float>();        // [GlobalDim]
    public float[] EntityFeats { get; init; } = Array.Empty<float>();      // [E * EntityDim]
    public int[] EntityRules { get; init; } = Array.Empty<int>();          // [E]
    public int EntityCount { get; init; }
    public float[] EventFeats { get; init; } = Array.Empty<float>();       // [T * 32]
    public int[] EventSubjectRules { get; init; } = Array.Empty<int>();    // [T]
    public int[] EventTargetRules { get; init; } = Array.Empty<int>();     // [T]
    public int EventCount { get; init; }
    public float[] LegalFeats { get; init; } = Array.Empty<float>();       // [A * 36]
    public int[] SubjectIdx { get; init; } = Array.Empty<int>();           // [A]
    public int[] TargetIdx { get; init; } = Array.Empty<int>();            // [A]
    public int[] ActionRules { get; init; } = Array.Empty<int>();          // [A]
    public int[] ProductRules { get; init; } = Array.Empty<int>();         // [A]
    public int[] MaterialPtr { get; init; } = Array.Empty<int>();          // [A + 1]
    public int[] MaterialIdx { get; init; } = Array.Empty<int>();          // [M]
    public int ActionCount { get; init; }
    public float[] SummarySnapshot { get; init; } = Array.Empty<float>();  // [16] for computing L_event delta
}

public static class V9ObservationEncoder
{
    public const string ObservationSchema = "reshadow.v9.public/7";
    public const int GlobalDim = 98;
    public const int EntityDim = 128;
    public const int EventDim = 32;
    public const int LegalDim = 36;
    public const int EventTargetDim = 16;
    public static int[] Layout => [GlobalDim, EntityDim, EventDim, LegalDim, EventTargetDim];

    /// <summary>
    /// Pre-registers all counters & keywords queried by V9 on the shared GameSchema
    /// before entering Parallel.For wave loops (prevents SymbolRegistry dictionary races!).
    /// </summary>
    public static void PrewarmSchema(GameSchema sc)
    {
        if (sc == null) return;
        string[] counters = { "pp", "max_pp", "ep", "sep", "combo", "rally", "shadow", "fuse_count", "fuse_cost", "fuse_kinds", "spellboost", "countdown", "earth_sigil", "earth_sigil_consumed",
            "x","faith","clues","crest","evolve_count","evolutions_this_turn","leader_damaged_this_turn","leader_healed_this_turn",
            "mode_activated_mask","mode_count","skybound_gauge","union_burst_gauge" };
        foreach (var c in counters) sc.Counter(c);
        string[] keywords = { "storm", "rush", "ward", "bane", "drain", "ambush", "intimidate", "aura", "barrier", "max_attacks_per_turn",
            "cannot_attack","cannot_attack_next_turn","cannot_attack_leaders","cannot_attack_followers","cannot_destroy",
            "immune_damage","immune_combat_damage","free_evolve","free_super_evolve","damage_cap","combat_damage_by_life","maneuver","damage_taken_bonus","ignores ward","redirect_damage_to_enemy_leader" };
        foreach (var k in keywords) sc.Keyword(k);
        string[] traits = { "创造物", "亡者", "证据", "妖精", "土之印", "人偶", "士兵", "指挥官" };
        foreach (var tr in traits) sc.Trait(tr);
    }

    private static int LeaderClanBucket(RuntimeEntity leader)
    {
        string name = leader?.Def?.Clan.IsValid == true ? (leader.Def.Clan.Name ?? "") : "";
        if (string.IsNullOrEmpty(name)) return 7;
        return name switch
        {
            "精灵" or "Forestcraft" or "forest" => 0,
            "皇家护卫" or "皇家" or "Swordcraft" or "sword" => 1,
            "巫师" or "Runecraft" or "rune" => 2,
            "龙族" or "Dragoncraft" or "dragon" => 3,
            "梦魇" or "死灵法师" or "吸血鬼" or "Abysscraft" or "abyss" or "shadow" or "blood" => 4,
            "主教" or "Havencraft" or "haven" => 5,
            "超越者" or "复仇者" or "Portalcraft" or "portal" => 6,
            _ => 7,
        };
    }

    internal static V9EncodedObservation EncodeMainPhase(
        BattleState state,
        int actor,
        IReadOnlyList<PlayerAction> legal,
        V9SeatTracker tracker,
        V9RuleGraph graph,
        V9RuleGraphIndex ruleIndex,
        PublicHandTracker handTracker = null,
        IReadOnlyList<(ConstructedDeck Deck, double PriorWeight)> metaRoster = null,
        bool compactOwnGraveyard = false)
    {
        return EncodeCore(state, actor, legal, null, default, tracker, graph, ruleIndex, handTracker, metaRoster, compactOwnGraveyard);
    }

    internal static V9EncodedObservation EncodeChoicePrompt(
        BattleState state,
        int actor,
        PendingChoice prompt,
        V8PromptMenu menu,
        V9SeatTracker tracker,
        V9RuleGraph graph,
        V9RuleGraphIndex ruleIndex,
        V9PublicState.PromptSource promptSource = default,
        PublicHandTracker handTracker = null,
        IReadOnlyList<(ConstructedDeck Deck, double PriorWeight)> metaRoster = null,
        bool compactOwnGraveyard = false)
    {
        return EncodeCore(state, actor, null, (prompt, menu), promptSource, tracker, graph, ruleIndex, handTracker, metaRoster, compactOwnGraveyard);
    }

    private static readonly float[] ZeroSummarySnapshot = new float[EventTargetDim];
    private readonly record struct ActionDupKey(int Kind, int SubjectCardId, int EffCost, int TargetCardId, int MaterialCount);

    public static float[] ComputeEventTargetDelta(float[] beforeSummary, float[] afterSummary)
    {
        var d = new float[EventTargetDim];
        if (beforeSummary == null || afterSummary == null || beforeSummary.Length < EventTargetDim || afterSummary.Length < EventTargetDim)
            return d;
        for (int i = 0; i < EventTargetDim - 1; i++)
            d[i] = Math.Clamp(afterSummary[i] - beforeSummary[i], -2f, 2f);
        d[EventTargetDim - 1] = Math.Abs(afterSummary[EventTargetDim - 1] - beforeSummary[EventTargetDim - 1]) > 1e-4f ? 1f : 0f;
        return d;
    }

    public static float[] CaptureSummarySnapshot(BattleState state, int actor)
    {
        var me = state.Players[actor];
        var opp = state.Players[1 - actor];
        var s = new float[EventTargetDim];
        s[0] = (me.Leader?.Life ?? 0) / 20f;
        s[1] = (opp.Leader?.Life ?? 0) / 20f;
        s[2] = state.ReadCounter(actor, state.Schema.Counter("pp")) / 10f;
        s[3] = state.ReadCounter(actor, state.Schema.Counter("combo")) / 10f;
        s[4] = me.Hand.Count / 9f;
        s[5] = opp.Hand.Count / 9f;
        s[6] = me.Board.Count / 5f;
        s[7] = opp.Board.Count / 5f;
        s[8] = me.Deck.Count / 40f;
        s[9] = opp.Deck.Count / 40f;
        s[10] = me.Hand.Sum(h => Math.Max(0, state.EffectiveCost(h))) / 40f;
        s[11] = me.Board.Sum(b => Math.Max(0, b.Attack)) / 20f;
        s[12] = opp.Board.Sum(b => Math.Max(0, b.Attack)) / 20f;
        s[13] = me.Board.Sum(b => Math.Max(0, b.Life)) / 20f;
        s[14] = opp.Board.Sum(b => Math.Max(0, b.Life)) / 20f;
        s[15] = state.PlayerTurnNumber(actor) / 12f;
        return s;
    }

    private static V9EncodedObservation EncodeCore(
        BattleState state,
        int actor,
        IReadOnlyList<PlayerAction> legal,
        (PendingChoice Prompt, V8PromptMenu Menu)? choice,
        V9PublicState.PromptSource promptSource,
        V9SeatTracker tracker,
        V9RuleGraph graph,
        V9RuleGraphIndex ruleIndex,
        PublicHandTracker handTracker,
        IReadOnlyList<(ConstructedDeck Deck, double PriorWeight)> metaRoster,
        bool compactOwnGraveyard = false)
    {
        var me = state.Players[actor];
        var opp = state.Players[1 - actor];
        int turnNum = state.PlayerTurnNumber(actor);
        var sc = state.Schema;

        // 1. Per-view counters from the same rules as the client.
        var g = new float[GlobalDim];
        g[0] = Math.Clamp(turnNum / 12f, 0f, 2f);
        g[1] = Math.Clamp((me.Leader?.Life ?? 0) / 20f, 0f, 2f);
        g[2] = Math.Clamp((opp.Leader?.Life ?? 0) / 20f, 0f, 2f);
        int pp = state.ReadCounter(actor, sc.Counter("pp"));
        int maxPp = state.ReadCounter(actor, sc.Counter("max_pp"));
        g[3] = Math.Clamp(pp / 10f, 0f, 2f);
        g[4] = Math.Clamp(maxPp / 10f, 0f, 2f);
        g[5] = Math.Clamp(me.BonusPp / 2f, 0f, 2f);
        g[6] = Math.Clamp(state.ReadCounter(actor, sc.Counter("ep")) / 3f, 0f, 2f);
        g[7] = Math.Clamp(state.ReadCounter(actor, sc.Counter("sep")) / 3f, 0f, 2f);
        g[8] = Math.Clamp(state.ReadCounter(actor, sc.Counter("combo")) / 10f, 0f, 2f);
        g[9] = Math.Clamp(state.ReadCounter(actor, sc.Counter("rally")) / 20f, 0f, 2f);
        g[10] = Math.Clamp(state.ReadCounter(actor, sc.Counter("shadow")) / 20f, 0f, 2f);
        g[11] = me.Hand.Count / 9f;
        g[12] = opp.Hand.Count / 9f;
        g[13] = me.Board.Count / 5f;
        g[14] = opp.Board.Count / 5f;
        g[15] = me.Deck.Count / 40f;
        g[16] = opp.Deck.Count / 40f;
        g[17] = Math.Clamp(me.Cemetery.Count / 30f, 0f, 2f);
        g[18] = Math.Clamp(opp.Cemetery.Count / 30f, 0f, 2f);
        g[19] = actor == state.FirstPlayer ? 1f : -1f;
        var turns = new TurnRunner(state);
        bool canExtra = turns.CanUseExtraPp(actor);
        g[20] = canExtra ? 1f : 0f;
        g[21] = me.UsedExtraPpThisTurn ? 1f : 0f;
        g[22] = me.ManualEvolvedThisTurn ? 1f : 0f;
        g[23] = state.IsEvolveUnlocked(actor) ? 1f : 0f;
        g[24] = state.IsSuperEvolveUnlocked(actor) ? 1f : 0f;
        g[25] = state.IsEvolveUnlocked(1-actor) ? 1f : 0f;
        g[26] = state.IsSuperEvolveUnlocked(1-actor) ? 1f : 0f;
        g[27] = me.HasVictoryCard ? 1f : 0f;
        g[28] = opp.HasVictoryCard ? 1f : 0f;
        g[29] = !string.IsNullOrEmpty(me.ReplacedDeckName) ? 1f : 0f;
        g[30] = !string.IsNullOrEmpty(opp.ReplacedDeckName) ? 1f : 0f;
        g[31] = choice.HasValue ? 1f : 0f;

        // Extended public HUD (everything a human sees on both sides, including Mulligan opponent class!)
        int oppSeat = 1 - actor;
        g[32] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("pp")) / 10f, 0f, 2f);
        g[33] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("max_pp")) / 10f, 0f, 2f);
        g[34] = Math.Clamp(opp.BonusPp / 2f, 0f, 2f);
        g[35] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("ep")) / 3f, 0f, 2f);
        g[36] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("sep")) / 3f, 0f, 2f);
        g[37] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("shadow")) / 20f, 0f, 2f);
        g[38] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("rally")) / 20f, 0f, 2f);
        g[39] = Math.Clamp(state.ReadCounter(actor, sc.Counter("earth_sigil")) / 10f, 0f, 2f);
        g[40] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("earth_sigil")) / 10f, 0f, 2f);
        g[41] = me.UsedEarlyExtraPp ? 1f : 0f;
        g[42] = me.UsedLateExtraPp ? 1f : 0f;
        g[43] = opp.UsedEarlyExtraPp ? 1f : 0f;
        g[44] = opp.UsedLateExtraPp ? 1f : 0f;
        g[45] = Math.Clamp(me.Banished.Count / 20f, 0f, 2f);
        g[46] = Math.Clamp(opp.Banished.Count / 20f, 0f, 2f);
        g[47] = Math.Clamp((me.Leader?.MaxLife ?? 20) / 20f, 0f, 2f);
        g[48] = Math.Clamp((opp.Leader?.MaxLife ?? 20) / 20f, 0f, 2f);
        g[49] = me.PendingExtraTurns > 0 ? 1f : 0f;
        g[50] = opp.PendingExtraTurns > 0 ? 1f : 0f;
        g[51] = Math.Clamp(state.ReadCounter(actor, sc.Counter("earth_sigil_consumed")) / 10f, 0f, 2f);
        g[52 + LeaderClanBucket(me.Leader)] = 1f;
        g[60 + LeaderClanBucket(opp.Leader)] = 1f;
        V9PublicState.Counters(state,actor,g.AsSpan(68,6));
        V9PublicState.Counters(state,1-actor,g.AsSpan(74,6));
        // P1 public HUD counters (g[80..95])
        g[80] = state.ActivePlayer == actor ? 1f : 0f;
        g[81] = opp.ExArea.Count / 5f;
        g[82] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("combo")) / 10f, 0f, 2f);
        g[83] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("earth_sigil_consumed")) / 10f, 0f, 2f);
        g[84] = Math.Clamp(state.ReadCounter(actor, sc.Counter("clues")) / 10f, 0f, 2f);
        g[85] = Math.Clamp(state.ReadCounter(oppSeat, sc.Counter("clues")) / 10f, 0f, 2f);
        g[86] = Math.Clamp(me.PlayedSnapshotsThisTurn.Count / 10f, 0f, 2f);
        g[87] = Math.Clamp(opp.PlayedSnapshotsThisTurn.Count / 10f, 0f, 2f);
        g[88] = Math.Clamp(me.DestroyedThisTurn.Count / 10f, 0f, 2f);
        g[89] = Math.Clamp(opp.DestroyedThisTurn.Count / 10f, 0f, 2f);
        g[90] = Math.Clamp(me.DestroyedThisMatch.Count / 30f, 0f, 2f);
        g[91] = Math.Clamp(opp.DestroyedThisMatch.Count / 30f, 0f, 2f);
        g[92] = Math.Clamp(me.DiscardedThisTurn.Count / 5f, 0f, 2f);
        g[93] = Math.Clamp(opp.DiscardedThisTurn.Count / 5f, 0f, 2f);
        int? lastOppUnspent = handTracker?.LastOpponentUnspentPp;
        g[94] = lastOppUnspent.HasValue ? Math.Clamp((lastOppUnspent.Value + 1f) / 11f, 0f, 2f) : 0f;
        g[95] = Math.Clamp(tracker.OpponentMulliganTossCount / 4f, 0f, 1f);
        g[96]=state.ReadCounter(actor,sc.Counter("mode_count"))/4f;
        g[97]=state.ReadCounter(oppSeat,sc.Counter("mode_count"))/4f;

        // 2. Visible entities (STRICT fog of war: own Hand/Board/Crest/Ex + opp Board/Crest/Ex + revealed opp Hand)
        var visibleList = new List<(RuntimeEntity Ent, int ZoneCode, bool IsSelf)>();
        var entityIdToIdx = new Dictionary<int, int>();

        void AddZone(IEnumerable<RuntimeEntity> list, int zoneCode, bool isSelf, bool requireRevealed = false)
        {
            if (list == null) return;
            foreach (var e in list)
            {
                if (e == null) continue;
                if (requireRevealed && !e.IsRevealed) continue;
                int idx = visibleList.Count;
                visibleList.Add((e, zoneCode, isSelf));
                entityIdToIdx[e.EntityId] = idx;
            }
        }

        // Zone codes: 0=Hand, 1=Board, 2=Crest, 3=Ex, 4=RevealedOppHand, 5=OwnCemeteryTop, 6=OppCemeteryTop
        AddZone(me.Hand, 0, true);
        AddZone(me.Board, 1, true);
        AddZone(me.CrestArea, 2, true);
        AddZone(me.ExArea, 3, true);
        AddZone(opp.Board, 1, false);
        AddZone(opp.CrestArea, 2, false);
        AddZone(opp.ExArea, 3, false, requireRevealed: true);
        // Public faces are a set, not coordinates in an opponent's hand.
        AddZone(opp.Hand.Where(e=>e.IsRevealed).OrderBy(e=>e.Def?.CardId)
            .ThenBy(e=>e.Cost).ThenBy(e=>e.Attack).ThenBy(e=>e.Life), 4, false);
        // The remote client gets counts and public play/destruction records, not
        // a full graveyard/banish dump. A burn is not a public revelation.
        if (!compactOwnGraveyard)
        {
            AddZone(me.Cemetery, 5, true);
            AddZone(me.Banished, 7, true);
        }
        AddZone(new[] { me.Leader }, 8, true);
        AddZone(new[] { opp.Leader }, 8, false);

        // P0-6 & P1: Inject explicitly prompt-exposed entities into unused zone slot 6 (excluded from RecordVisibleChanges!)
        if (choice.HasValue)
        {
            var pr = choice.Value.Prompt;
            if (pr.Kind != ChoiceKind.Mulligan && promptSource.Live is { } srcLive && !entityIdToIdx.ContainsKey(srcLive.EntityId))
                AddZone(new[] { srcLive }, 6, srcLive.PlayerId == actor);
            if (pr.Kind is not (ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant or ChoiceKind.SelectMode))
            {
                foreach (int candId in pr.Candidates)
                {
                    if (entityIdToIdx.ContainsKey(candId)) continue;
                    RuntimeEntity found = me.Deck.FirstOrDefault(x => x.EntityId == candId)
                        ?? me.Cemetery.FirstOrDefault(x => x.EntityId == candId)
                        ?? me.Banished.FirstOrDefault(x => x.EntityId == candId)
                        ?? opp.Cemetery.FirstOrDefault(x => x.EntityId == candId)
                        ?? opp.Banished.FirstOrDefault(x => x.EntityId == candId);
                    if (found != null)
                        AddZone(new[] { found }, 6, found.PlayerId == actor);
                }
            }
        }

        // P0-B1 & P1-B1: NEVER sync/snapshot opponent hand during simultaneous Mulligan; pass midAbilityPending!
        var oppHandSlots = (choice?.Prompt.Kind == ChoiceKind.Mulligan)
            ? null
            : tracker.OpponentSlots(state,handTracker,choice.HasValue);
        tracker.RecordVisibleChanges(visibleList, state, turnNum, ruleIndex);
        var facts = V9PublicState.Context(state, actor, tracker, graph, ruleIndex, choice?.Prompt, visibleList.Count,
            oppHandSlots?.Entries, metaRoster, out var modeRows, compactOwnGraveyard);
        var activeGrants=state.GrantedAbilities;
        var attached=V9LiveEvidence.Attach(visibleList,activeGrants,tracker,ruleIndex);
        int E = visibleList.Count + facts.Count + attached.Count;
        var entityFeats = new float[E * EntityDim];
        var entityRules = new int[E];

        // P0-5 & P1-12: Read actual permissions via legal when available, CombatResolver on own-turn PendingChoice, and opp threat!
        var attacks=new HashSet<int>(); var face=new HashSet<int>();
        if(legal!=null)
        {
            foreach(var act in legal)
                if (act.Kind==PlayerActionKind.Attack && act.Subject!=null)
                {
                    attacks.Add(act.Subject.EntityId);
                    if(act.Target==null || act.Target.Zone==ZoneRef.Leader) face.Add(act.Subject.EntityId);
                }
        }
        else if (state.ActivePlayer == actor)
        {
            var combat = new CombatResolver(state, sc);
            foreach (var f in me.Board)
            {
                if (f.Def?.Kind != CardKind.Follower) continue;
                bool canFace = opp.Leader != null && combat.CanAttack(f, opp.Leader, out _);
                bool canAny = canFace || opp.Board.Any(d => d.Def?.Kind == CardKind.Follower && combat.CanAttack(f, d, out _));
                if (canAny) attacks.Add(f.EntityId);
                if (canFace) face.Add(f.EntityId);
            }
        }
        // Current permission and prospective next-turn threat are distinct. A
        // defending player's choice can arrive during the attacker's own turn.
        if (state.ActivePlayer != actor)
        {
            var combat = new CombatResolver(state, sc);
            foreach (var attacker in opp.Board.Where(f => f.Def?.Kind == CardKind.Follower))
            {
                bool leader = me.Leader != null && combat.CanAttack(attacker, me.Leader, out _);
                if (leader || me.Board.Any(target => target.Def?.Kind == CardKind.Follower &&
                    combat.CanAttack(attacker, target, out _))) attacks.Add(attacker.EntityId);
                if (leader) face.Add(attacker.EntityId);
            }
        }
        var nextThreat = new HashSet<int>(); var nextFace = new HashSet<int>();
        foreach (var of in opp.Board)
        {
            if (of.Def?.Kind != CardKind.Follower) continue;
            bool dmgByLife = state.HasEffectiveKeyword(of, sc.Keyword("combat_damage_by_life"));
            if ((dmgByLife ? of.Life : of.Attack) <= 0) continue;
            if (state.HasEffectiveKeyword(of, sc.Keyword("maneuver")) && !of.IsManeuvering) continue;
            if (state.HasEffectiveKeyword(of, sc.Keyword("cannot_attack"))
                || state.HasEffectiveKeyword(of, sc.Keyword("cannot_attack_next_turn"))) continue;
            nextThreat.Add(of.EntityId);
            if (!state.HasEffectiveKeyword(of, sc.Keyword("cannot_attack_leaders")))
                nextFace.Add(of.EntityId);
        }

        // Reuse the already filtered snapshot of grants in all live rows.
        var liveVmEval = new VmEval(state);
        for (int i = 0; i < visibleList.Count; i++)
        {
            var (ent, zc, isSelf) = visibleList[i];
            int off = i * EntityDim;
            var (local, ver) = tracker.GetOrAllocateLocalRef(ent);
            var def = ent.Def;
            int cid = def?.CardId ?? -1;
            entityRules[i] = V9PublicState.EntityRule(ruleIndex, ent);

            if (zc is >= 0 and < 7) entityFeats[off + zc] = 1f;
            entityFeats[off + 7] = isSelf ? 1f : -1f;
            int kindIdx = def != null ? Math.Clamp((int)def.Kind, 0, 3) : 0;
            entityFeats[off + 8 + kindIdx] = 1f;
            entityFeats[off + 12] = tracker.Extended ? ver/4f : Math.Clamp(ver / 4f, 0f, 2f);
            int effCost = state.EffectiveCost(ent);
            int baseCost = def?.BaseCost ?? ent.Cost;
            entityFeats[off + 13] = Math.Clamp(effCost / 10f, 0f, 2f);
            entityFeats[off + 14] = Math.Clamp(baseCost / 10f, 0f, 2f);
            // Both encoders recover cost delta from fields 13 and 14. Use
            // the same local key to bind owner-visible dynamic facts.
            entityFeats[off+15]=(local+1)/32f;
            entityFeats[off + 16] = Math.Clamp(ent.Attack / 10f, 0f, 2f);
            entityFeats[off + 17] = Math.Clamp((def?.BaseAttack ?? 0) / 10f, 0f, 2f);
            entityFeats[off + 18] = Math.Clamp(ent.Life / 10f, 0f, 2f);
            entityFeats[off + 19] = Math.Clamp(ent.MaxLife / 10f, 0f, 2f);

            bool hasStorm = state.HasEffectiveKeyword(ent, sc.Keyword("storm"));
            bool hasRush = state.HasEffectiveKeyword(ent, sc.Keyword("rush"));
            int maxAtk = ent.KeywordValues.TryGetValue(sc.Keyword("max_attacks_per_turn"), out int ma) && ma > 0 ? ma : 1;
            entityFeats[off + 20] = attacks.Contains(ent.EntityId) ? 1f : 0f;
            entityFeats[off + 21] = Math.Clamp(ent.AttacksThisTurn / 2f, 0f, 2f);
            entityFeats[off + 22] = Math.Clamp(maxAtk / 2f, 0f, 2f);
            entityFeats[off + 23] = ent.IsEvolved ? 1f : 0f;
            entityFeats[off + 24] = ent.IsSuperEvolved ? 1f : 0f;
            entityFeats[off + 25] = ent.IsSilenced ? 1f : 0f;
            entityFeats[off + 26] = state.HasEffectiveKeyword(ent, sc.Keyword("ward")) ? 1f : 0f;
            entityFeats[off + 27] = hasStorm ? 1f : 0f;
            entityFeats[off + 28] = hasRush ? 1f : 0f;
            entityFeats[off + 29] = state.HasEffectiveKeyword(ent, sc.Keyword("bane")) ? 1f : 0f;
            entityFeats[off + 30] = state.HasEffectiveKeyword(ent, sc.Keyword("drain")) ? 1f : 0f;
            entityFeats[off + 31] = state.HasEffectiveKeyword(ent, sc.Keyword("ambush")) ? 1f : 0f;
            entityFeats[off + 32] = state.HasEffectiveKeyword(ent, sc.Keyword("intimidate")) ? 1f : 0f;
            entityFeats[off + 33] = state.HasEffectiveKeyword(ent, sc.Keyword("aura")) ? 1f : 0f;
            entityFeats[off + 34] = state.HasEffectiveKeyword(ent, sc.Keyword("barrier")) ? 1f : 0f;
            entityFeats[off + 35] = ent.FusedThisTurn ? 1f : 0f;
            entityFeats[off + 36] = ent.EngagedThisTurn ? 1f : 0f;
            entityFeats[off + 37] = Math.Clamp(ent.Counters.GetValueOrDefault(sc.Counter("fuse_count")) / 5f, 0f, 2f);
            entityFeats[off + 38] = Math.Clamp(ent.Counters.GetValueOrDefault(sc.Counter("fuse_cost")) / 10f, 0f, 2f);
            entityFeats[off + 39] = Math.Clamp(ent.Counters.GetValueOrDefault(sc.Counter("fuse_kinds")) / 4f, 0f, 2f);
            entityFeats[off + 40] = Math.Clamp(ent.Counters.GetValueOrDefault(sc.Counter("spellboost")) / 15f, 0f, 2f);
            entityFeats[off + 41] = Math.Clamp(ent.Counters.GetValueOrDefault(sc.Counter("countdown")) / 10f, 0f, 2f);
            entityFeats[off + 42] = isSelf ? tracker.EstimateOwnRemainingDeckRatio(state, cid) : 0f;
            entityFeats[off + 43] = Math.Clamp((turnNum - ent.EnteredTurn) / 6f, -1f, 2f);
            entityFeats[off + 44] = Math.Clamp(ent.Counters.GetValueOrDefault(sc.Counter("earth_sigil")) / 10f, 0f, 2f);
            entityFeats[off + 45] = ent.IsFaith || def?.Kind==CardKind.Faith ? 1f : 0f;
            entityFeats[off + 46] = face.Contains(ent.EntityId) ? 1f : 0f;
            entityFeats[off + 47] = zc == 7 ? 1f : 0f;
            V9PublicState.Live(state, ent, entityFeats.AsSpan(off, EntityDim), activeGrants, liveVmEval);
            V9LiveEvidence.Live(state,ent,entityFeats.AsSpan(off,EntityDim));
            // Slot 87 reserved: no opponent hand position, even for a known face.
            entityFeats[off + 88] = nextThreat.Contains(ent.EntityId) ? 1f : 0f;
            entityFeats[off + 89] = nextFace.Contains(ent.EntityId) ? 1f : 0f;
        }
        for(int j=0;j<facts.Count;j++)
        {
            int slot=visibleList.Count+j;
            entityRules[slot]=facts[j].Rule;
            facts[j].Write(entityFeats.AsSpan(slot*EntityDim,EntityDim));
        }

        for(int j=0;j<attached.Count;j++)
        {
            int slot=visibleList.Count+facts.Count+j;
            entityRules[slot]=attached[j].Rule;
            attached[j].Write(entityFeats.AsSpan(slot*EntityDim,EntityDim));
        }

        // 3. Public event history [T * 32] + per-event card rule indices [T] (bounded sliding window)
        int T = tracker.Events.Count;
        var eventFeats = new float[T * EventDim];
        var eventSubjRules = new int[T];
        var eventTargRules = new int[T];
        for (int t = 0; t < T; t++)
        {
            Array.Copy(tracker.Events[t], 0, eventFeats, t * EventDim, EventDim);
            eventSubjRules[t] = tracker.EventSubjectRules[t];
            eventTargRules[t] = tracker.EventTargetRules[t];
        }

        // 4. Dynamic legal menu encoding (main phase OR choice prompt)
        int A = choice.HasValue ? choice.Value.Menu.Choices.Count : (legal?.Count ?? 0);
        var legalFeats = new float[A * LegalDim];
        var subjectIdx = new int[A];
        var targetIdx = new int[A];
        var actionRules = new int[A];
        var productRules = new int[A];
        var matPtr = new int[A + 1];
        var matIdxList = new List<int>();

        // Precompute duplicate counts across identical action shapes (zero heap allocation struct key)
        Dictionary<ActionDupKey, int> dupCounts = null;
        if (!choice.HasValue && legal != null && legal.Count > 0)
        {
            dupCounts = new Dictionary<ActionDupKey, int>(legal.Count);
            foreach (var la in legal)
            {
                int effC = la.Subject != null ? state.EffectiveCost(la.Subject) : 0;
                var dk = new ActionDupKey((int)la.Kind, la.Subject?.Def?.CardId ?? -1, effC, la.Target?.Def?.CardId ?? -1, la.Materials?.Count ?? 0);
                dupCounts[dk] = dupCounts.GetValueOrDefault(dk) + 1;
            }
        }

        int availPp = pp + me.BonusPp;

        for (int i = 0; i < A; i++)
        {
            matPtr[i] = matIdxList.Count;
            int off = i * LegalDim;
            subjectIdx[i] = -1;
            targetIdx[i] = -1;
            actionRules[i] = -1;
            productRules[i] = -1;

            if (choice.HasValue)
            {
                var (prompt, menu) = choice.Value;
                var pickedIds = menu.Choices[i];
                legalFeats[off + 8] = 1f; // choice action kind slot
                legalFeats[off + 9] = 1f; // is_choice_prompt
                legalFeats[off + 18] = Math.Clamp(pickedIds.Length / 4f, 0f, 2f);
                // Strictly permutation-equivariant: NEVER encode raw menu index i!
                legalFeats[off + 27] = Math.Clamp(((int)prompt.Kind + 1f) / 8f, 0f, 1f);
                legalFeats[off+28]=promptSource.Ordered || prompt.Kind==ChoiceKind.DiscoverCard && prompt.MaxSelect>1 ? 1f : 0f;
                // P0-6: Expose prompt source Action, Trigger, MinSelect, MaxSelect cleanly!
                legalFeats[off + 32] = promptSource.Action.HasValue ? Math.Clamp(((int)promptSource.Action.Value + 1f) / 9f, 0f, 1f) : 0f;
                legalFeats[off + 33] = promptSource.Trigger.HasValue ? ((int)promptSource.Trigger.Value + 1f) / 64f : 0f;
                legalFeats[off + 34] = Math.Clamp(prompt.MinSelect / 4f, 0f, 2f);
                legalFeats[off + 35] = Math.Clamp(prompt.MaxSelect / 4f, 0f, 2f);

                if (prompt.Kind == ChoiceKind.DiscoverCard || prompt.Kind == ChoiceKind.PlayVariant)
                {
                    if (prompt.Kind == ChoiceKind.PlayVariant && promptSource.Live is { } pvSrc
                        && entityIdToIdx.TryGetValue(pvSrc.EntityId, out int pvIdx))
                    {
                        subjectIdx[i] = pvIdx;
                        legalFeats[off + 14] = 1f;
                    }
                    actionRules[i]=promptSource.Operator(ruleIndex);
                    foreach(int cardId in pickedIds)
                    {
                        matIdxList.Add(modeRows[cardId]);
                        int rule=ruleIndex.GetPlayRule(cardId);
                        if(rule<0) legalFeats[off+31]=1;
                        if(pickedIds.Length==1)
                        {
                            productRules[i]=rule;
                            if(actionRules[i]<0) actionRules[i]=rule;
                        }
                        var def=state.CardDefOf(cardId);
                        if(def==null) continue;
                        legalFeats[off+21]=1;
                        legalFeats[off+22]+=Math.Clamp(def.BaseCost/10f,0f,2f)/pickedIds.Length;
                        legalFeats[off+23]+=Math.Clamp(def.BaseAttack/10f,0f,2f)/pickedIds.Length;
                        legalFeats[off+24]+=Math.Clamp(def.BaseLife/10f,0f,2f)/pickedIds.Length;
                    }
                }
                else if (prompt.Kind == ChoiceKind.SelectMode)
                {
                    actionRules[i]=promptSource.Operator(ruleIndex);
                    if (promptSource.Live is { } src && entityIdToIdx.TryGetValue(src.EntityId, out int srcIdx))
                    {
                        subjectIdx[i]=srcIdx;
                        legalFeats[off+14]=1;
                    }
                    // Semantic branch numbers, not the order of the enumerated menu.
                    // The variable-length CSR also carries indices beyond the one-hot range.
                    foreach (int m in pickedIds)
                    {
                        matIdxList.Add(modeRows[m]);
                        if (m is >=0 and <4) legalFeats[off+21+m]=1;
                    }
                    if (pickedIds.Length==1) legalFeats[off+12]=(pickedIds[0]+1f)/6f;
                }
                else
                {
                    bool withSource=prompt.Kind!=ChoiceKind.Mulligan;
                    if (withSource) actionRules[i]=promptSource.Operator(ruleIndex);
                    if (withSource && promptSource.Live is { } src && entityIdToIdx.TryGetValue(src.EntityId,out int source))
                    {
                        subjectIdx[i]=source;
                        legalFeats[off+14]=1;
                    }
                    if (pickedIds.Length>=1 && entityIdToIdx.TryGetValue(pickedIds[0], out int pick))
                    {
                        targetIdx[i]=pick;
                        legalFeats[off+15]=1;
                        legalFeats[off+16]=visibleList[pick].Ent.Zone==ZoneRef.Leader ? 1f:0f;
                        legalFeats[off+17]=visibleList[pick].IsSelf ? 1f:-1f;
                    }
                    foreach (int pid in pickedIds)
                    {
                        if (entityIdToIdx.TryGetValue(pid, out int mi))
                            matIdxList.Add(mi);
                    }
                }
                continue;
            }

            var act = legal[i];
            int akIdx = Math.Clamp((int)act.Kind, 0, 7);
            legalFeats[off + akIdx] = 1f;

            int actCost = 0;
            bool enhanceActive = false;
            int enhanceTier = 0;
            if (act.Kind == PlayerActionKind.PlayCard && act.Subject != null)
            {
                var quote = turns.PlayCost(actor,act.Subject);
                var other = turns.SelectAlternatePlayForm(act.Subject,availPp,quote.Cost,me.Board.Count>=state.Rules.MaxBoardSize);
                actCost=other?.BaseCost ?? quote.Cost;
                enhanceTier = other==null ? quote.EnhanceTier : 0;
                enhanceActive = enhanceTier>0;
                legalFeats[off+27]=other==null ? 0 : other.Kind==CardKind.Spell ? 1f : -1f;
                // P0-8: Bind Accelerate/Crystallize PlayCard directly to compiled alternate-form operator!
                int exact=ruleIndex.Alternate(other);
                actionRules[i] = other==null ? V9PublicState.PlayRule(ruleIndex,act.Subject.Def)
                    : exact>=0 ? exact : ruleIndex.GetAltPlayRule(act.Subject.Def?.CardId??-1,other.Kind,other.BaseCost,other.CardId);
            }
            else if (act.Kind == PlayerActionKind.FuseCards && act.Subject != null)
            {
                actionRules[i] = ruleIndex.GetFuseRule(act.Subject.Def?.CardId ?? -1);
            }
            else if (act.Kind == PlayerActionKind.EngageAmulet && act.Subject != null)
            {
                actionRules[i]=ruleIndex.Engage(act.Subject.Def,V9LiveEvidence.EngageGrant(act.Subject,activeGrants));
                if(actionRules[i]<0) legalFeats[off+31]=1;
                if (!turns.CanEngageAmulet(actor,act.Subject,out actCost))
                    throw new InvalidOperationException("Legal engage action disagrees with the kernel.");
            }
            else if (act.Kind == PlayerActionKind.Attack)
            {
                actionRules[i] = ruleIndex.GetOperatorRule(act.Target == null || act.Target.Zone == ZoneRef.Leader ? "core:attack_leader" : "core:attack_follower");
            }
            else if (act.Kind == PlayerActionKind.Evolve) actionRules[i] = ruleIndex.GetOperatorRule("core:evolve");
            else if (act.Kind == PlayerActionKind.SuperEvolve) actionRules[i] = ruleIndex.GetOperatorRule("core:super_evolve");
            else if (act.Kind == PlayerActionKind.UseExtraPp) actionRules[i] = ruleIndex.GetOperatorRule("core:use_extra_pp");
            else if (act.Kind == PlayerActionKind.EndTurn) actionRules[i] = ruleIndex.GetOperatorRule("core:end_turn");

            if (act.Subject != null && entityIdToIdx.TryGetValue(act.Subject.EntityId, out int sIdx))
            {
                subjectIdx[i] = sIdx;
                legalFeats[off + 14] = 1f;
            }
            if (act.Target != null && entityIdToIdx.TryGetValue(act.Target.EntityId, out int tIdx))
            {
                targetIdx[i] = tIdx;
                legalFeats[off + 15] = 1f;
                legalFeats[off + 17] = act.Target.PlayerId == actor ? 1f : -1f;
            }
            legalFeats[off + 16] = (act.Kind == PlayerActionKind.Attack && (act.Target == null || act.Target.Zone == ZoneRef.Leader)) ? 1f : 0f;

            // Exact CSR materials + zero-rollout deterministic fusion product projection!
            if (act.Materials != null && act.Materials.Count > 0)
            {
                int costSum = 0;
                var distinctIds = new HashSet<int>();
                var matDefs = new List<CardDef>(act.Materials.Count);
                foreach (var m in act.Materials)
                {
                    if (m == null) continue;
                    if (entityIdToIdx.TryGetValue(m.EntityId, out int mi))
                        matIdxList.Add(mi);
                    costSum += m.Cost;
                    if (m.Def != null)
                    {
                        distinctIds.Add(m.Def.CardId);
                        matDefs.Add(m.Def);
                    }
                }
                legalFeats[off + 18] = Math.Clamp(act.Materials.Count / 5f, 0f, 2f);
                legalFeats[off + 19] = Math.Clamp(costSum / 10f, 0f, 2f);
                legalFeats[off + 20] = Math.Clamp(distinctIds.Count / 4f, 0f, 2f);

                if (act.Kind == PlayerActionKind.FuseCards && act.Subject?.Def != null)
                {
                    int exCnt = act.Subject.Counters.GetValueOrDefault(sc.Counter("fuse_count"));
                    int exCost = act.Subject.Counters.GetValueOrDefault(sc.Counter("fuse_cost"));
                    int predCid = graph.PredictFuseProductCardId(act.Subject.Def, exCnt, exCost, act.Subject.FusedKinds, matDefs, costSum);
                    if (predCid > 0 && graph.CompiledCards.TryGetValue(predCid, out var prodDef))
                    {
                        productRules[i] = ruleIndex.GetPlayRule(predCid);
                        legalFeats[off + 21] = 1f;
                        legalFeats[off + 22] = Math.Clamp(prodDef.BaseCost / 10f, 0f, 2f);
                        legalFeats[off + 23] = Math.Clamp(prodDef.BaseAttack / 10f, 0f, 2f);
                        legalFeats[off + 24] = Math.Clamp(prodDef.BaseLife / 10f, 0f, 2f);
                    }
                    if (productRules[i]<0)
                    {
                        legalFeats[off+31]=1; // not determined or uncompiled, never treat as known unchanged
                    }
                }
            }

            int effSubjCost = act.Subject != null ? state.EffectiveCost(act.Subject) : 0;
            var dupKey = new ActionDupKey((int)act.Kind, act.Subject?.Def?.CardId ?? -1, effSubjCost, act.Target?.Def?.CardId ?? -1, act.Materials?.Count ?? 0);
            legalFeats[off + 10] = Math.Clamp(actCost / 10f, 0f, 2f);
            legalFeats[off + 11] = enhanceActive ? 1f : 0f;
            legalFeats[off + 12] = Math.Clamp(enhanceTier / 10f, 0f, 2f);
            legalFeats[off + 13] = Math.Clamp((availPp - actCost) / 10f, -1f, 2f);
            legalFeats[off + 25] = Math.Clamp((dupCounts != null ? dupCounts.GetValueOrDefault(dupKey, 1) : 1) / 4f, 0f, 2f);
            legalFeats[off + 26] = act.Kind == PlayerActionKind.EndTurn ? 1f : 0f;
            legalFeats[off + 29] = Math.Clamp((state.Rules.MaxBoardSize - me.Board.Count) / 5f, 0f, 1f);
            legalFeats[off + 30] = Math.Clamp((state.Rules.MaxHandSize - me.Hand.Count) / 9f, 0f, 1f);
        }
        matPtr[A] = matIdxList.Count;

        return new V9EncodedObservation
        {
            Seat = actor,
            TurnNumber = turnNum,
            IsChoicePrompt = choice.HasValue,
            GlobalVec = g,
            EntityFeats = entityFeats,
            EntityRules = entityRules,
            EntityCount = E,
            EventFeats = eventFeats,
            EventSubjectRules = eventSubjRules,
            EventTargetRules = eventTargRules,
            EventCount = T,
            LegalFeats = legalFeats,
            SubjectIdx = subjectIdx,
            TargetIdx = targetIdx,
            ActionRules = actionRules,
            ProductRules = productRules,
            MaterialPtr = matPtr,
            MaterialIdx = matIdxList.ToArray(),
            ActionCount = A,
            SummarySnapshot = ZeroSummarySnapshot,
        };
    }
}
