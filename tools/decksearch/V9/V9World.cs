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
// Reshadow V9 — IWorld Engine Wrapper (Fork), Stateful Guide (T), and
// Strictly Isolated Evaluation Mechanism Observer
// (Sections 2.1, 3.2, 3.4, 7.3, 8 & Appendix)
// ============================================================================

public sealed class V9MatchWorld
{
    public const int DefaultStepLimit = 320;

    private readonly CardPoolRuntime _pool;
    private readonly List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> _roster;
    private readonly V9RuleGraph _graph;
    private readonly V9RuleGraphIndex _ruleIndex;
    private readonly int _cell;
    private readonly int _gameSeed;
    private readonly int _stepLimit;
    private readonly List<int> _actionHistory = new();
    private bool _v10CancelNotInLegacyReplay;
    private readonly List<(int StepIdx, int ForkSeed)> _forkSeeds = new();
    private readonly V9SeatTracker[] _trackers;
    private readonly PublicHandTracker[] _handTrackers;
    private readonly (ConstructedDeck Deck, double PriorWeight)[] _metaRoster;
    private readonly int[] _mulliganTossCounts = new int[2];
    // Training-only intervention on future chance. The two transcript sizes
    // come from public deck COUNTs only. These fields never enter an observation,
    // search or policy. Shuffle at a legal opening boundary, not in mid-game.
    private sealed record TailDraw(int Seed,int Count0,int Count1);
    private TailDraw _tailDraw;
    // Offline V12 sensitivity analysis only. Reuses the same post-mulligan
    // chance boundary as ReplayTogether. Never change a running game's deck.
    internal void SetOpeningTailForPricing(int seed,int count0,int count1)
    {
        if (MulliganCount!=0 || StepsTaken!=0 || _tailDraw!=null || seed<=0 ||
            count0<0 || count1<0 || Math.Max(count0,count1)<2)
            throw new InvalidOperationException("Invalid opening suffix experiment");
        _tailDraw=new TailDraw(seed,count0,count1);
    }
    private sealed record DeckChance(int Boundary,int Seed);
    private DeckChance _deckChance;
    internal void TraceBackplayDeckChance()
    {
        if (MulliganCount!=0 || StepsTaken!=0 || _deckChance!=null)
            throw new InvalidOperationException("offline chance tracing must precede mulligans");
        _deckChance=new(0,0);
    }
    private void ResampleOpeningTail()
    {
        if (_tailDraw==null) return;
        for (int seat=0;seat<2;seat++)
        {
            // A permutation of a suffix of the post-mulligan shuffled deck.
            // No card filtering, sorting, or identity-dependent permutation.
            var deck=State.Players[seat].Deck;
            int n=Math.Min(deck.Count,seat==0?_tailDraw.Count0:_tailDraw.Count1);
            var rng=new Random(unchecked(_tailDraw.Seed^((seat+1)*0x1d39cdf)));
            for(int i=deck.Count-1;i>deck.Count-n;i--)
            {
                int j=rng.Next(deck.Count-n,i+1);
                (deck[i],deck[j])=(deck[j],deck[i]);
            }
        }
    }

    public BattleState State { get; private set; }
    public MatchRunner Runner { get; private set; }
    public int Reason { get; private set; }
    public int StepsTaken { get; private set; }
    public int MainActions { get; private set; }
    public int ChoiceActions { get; private set; }
    public int MulliganCount { get; private set; }

    // Current prepared decision point
    public int CurrentActor { get; private set; } = -1;
    public PendingChoice CurrentPrompt { get; private set; }
    internal V8PromptMenu CurrentPromptMenu { get; private set; }
    public List<PlayerAction> CurrentLegal { get; private set; }
    public bool CurrentIsMulligan { get; private set; }
    internal bool CurrentIncrementalAr { get; private set; }
    public V9EncodedObservation CurrentObs { get; private set; }
    public bool Stopped => Runner.Phase == MatchPhase.Finished || Reason != 0;

    internal V9RuleGraph Graph => _graph;
    internal V9RuleGraphIndex RuleIndex => _ruleIndex;

    internal IEnumerable<(int Card,int Start,int Remaining,bool Known)> OwnVisibleLedger()
        => _trackers[CurrentActor].DeckView(State);

    internal int EvalPlayIndex(int cid) => _ruleIndex.GetPlayRule(cid);
    // Isolated evaluator only. For a matched deterministic deal an identical action
    // prefix (both seats, every menu) is stricter than "same turn and mana".
    internal string EvalActionPrefix() => Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
        System.Runtime.InteropServices.MemoryMarshal.AsBytes(
            System.Runtime.InteropServices.CollectionsMarshal.AsSpan(_actionHistory))));
    internal static bool Ordered(PendingChoice prompt,MatchRunner runner)
    {
        if(prompt.MaxSelect<2) return false;
        // Discover spawns in submitted order (including overflow). Modes
        // explicitly sort their answers. Damage amounts bind to positions.
        if(prompt.Kind==ChoiceKind.DiscoverCard) return true;
        return prompt.Kind==ChoiceKind.SelectTarget &&
            V9Guide.PendingProgram(runner,prompt.Kind).OfType<DealDamageNode>().Any(n=>n.OrderedAmounts!=null);
    }
    internal static int FindChoice(V8PromptMenu menu,IReadOnlyList<int> desired)
    {
        for(int i=0;i<menu.Choices.Count;i++)
            if(menu.Choices[i].SequenceEqual(desired)) return i;
        return menu.Find(desired.ToArray()); // genuinely unordered mode/material bindings
    }
    // One complete menu for the live policy, lookahead and prefix replay.
    internal static V8PromptMenu FullMenu(PendingChoice prompt,MatchRunner runner=null,bool? ordered=null)
    {
        var menu = new V8PromptMenu();
        bool permutations=ordered??Ordered(prompt,runner);
        int[] ids = prompt.Candidates.Distinct().ToArray();
        int min=Math.Max(0,prompt.MinSelect), max=Math.Min(prompt.MaxSelect,ids.Length);
        var path=new List<int>();
        void Visit(int begin)
        {
            if (path.Count>=min) menu.Choices.Add(path.ToArray());
            if (path.Count>=max) return;
            for (int i=begin; i<ids.Length; i++)
            {
                if(permutations && path.Contains(ids[i])) continue;
                path.Add(ids[i]);
                Visit(permutations?0:i+1);
                path.RemoveAt(path.Count-1);
            }
        }
        if (min<=max) Visit(0);
        return menu;
    }

    // Linear-size prompt menu for incremental AR seats: 1-element entry per distinct
    // candidate plus an empty entry when MinSelect == 0 (no combinatorial explosion).
    internal static V8PromptMenu IncrementalMenu(PendingChoice prompt)
    {
        var menu = new V8PromptMenu();
        int[] ids = prompt.Candidates.Distinct().ToArray();
        int min = Math.Max(0, prompt.MinSelect), max = Math.Min(prompt.MaxSelect, ids.Length);
        if (min > max) return menu;
        if (max > 0)
            foreach (int id in ids) menu.Choices.Add(new[] { id });
        if (min == 0) menu.Choices.Add(Array.Empty<int>());
        return menu;
    }

    public int Deck0Index => (_cell / 2) / _roster.Count;
    public int Deck1Index => (_cell / 2) % _roster.Count;
    public int FirstPlayer => _cell % 2;

    public V9MatchWorld(
        CardPoolRuntime pool,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,
        V9RuleGraphIndex ruleIndex,
        int cell,
        int gameSeed,
        int stepLimit = DefaultStepLimit, bool extended=false, CardPool cachedPoolView=null, int? legacyObserverSeat=null)
    {
        _pool = pool ?? throw new ArgumentNullException(nameof(pool));
        _roster = roster ?? throw new ArgumentNullException(nameof(roster));
        _graph = graph ?? throw new ArgumentNullException(nameof(graph));
        _ruleIndex = ruleIndex ?? throw new ArgumentNullException(nameof(ruleIndex));
        _cell = cell;
        _gameSeed = gameSeed!=0 ? gameSeed : throw new ArgumentException("V9 requires a deterministic nonzero opening seed.");
        _stepLimit = stepLimit;

        var d0 = _roster[Deck0Index];
        var d1 = _roster[Deck1Index];
        _trackers = new[]
        {
            new V9SeatTracker(0, ExpandDeckCardIds(d0.Deck), extended, exactTimeline:legacyObserverSeat.HasValue && legacyObserverSeat.Value!=0),
            new V9SeatTracker(1, ExpandDeckCardIds(d1.Deck), extended, exactTimeline:legacyObserverSeat.HasValue && legacyObserverSeat.Value!=1),
        };
        _handTrackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };
        _metaRoster = _roster.Select(r => (r.Deck, 1.0)).ToArray();

        State = _pool.CreateBattleState(_gameSeed, cachedPoolView ?? _pool.ToCardPoolView(), loadInstalledContent: false, captureBattleLogs: false);
        Runner = new MatchRunner(State);
        Runner.StartWithProfiles(FirstPlayer, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        foreach(var t in _trackers) t.ResetOpening(State);
        foreach(var ht in _handTrackers) ht.RecordPreMulliganHand(State);
    }

    private V9MatchWorld(
        CardPoolRuntime pool,
        MatchRunner liveRunner,
        V9RuleGraph graph,
        V9RuleGraphIndex ruleIndex,
        ConstructedDeck deck0,
        ConstructedDeck deck1)
    {
        _pool = pool ?? throw new ArgumentNullException(nameof(pool));
        Runner = liveRunner ?? throw new ArgumentNullException(nameof(liveRunner));
        State = liveRunner.State ?? throw new ArgumentNullException(nameof(liveRunner.State));
        _graph = graph ?? throw new ArgumentNullException(nameof(graph));
        _ruleIndex = ruleIndex ?? throw new ArgumentNullException(nameof(ruleIndex));
        var prof0 = deck0 != null ? DeckRuleResolver.ResolveAndValidate(deck0, _pool.ToCardPoolView()) : null;
        var prof1 = deck1 != null ? DeckRuleResolver.ResolveAndValidate(deck1, _pool.ToCardPoolView()) : null;
        _roster = new List<(string, ConstructedDeck, EffectiveDeckProfile)>
        {
            ("live_d0", deck0, prof0),
            ("live_d1", deck1, prof1),
        };
        _cell = 2 * (0 * 2 + 1) + State.FirstPlayer;
        _gameSeed = 1;
        _stepLimit = 10000;
        var emptyIds = Array.Empty<int>();
        _trackers = new[]
        {
            new V9SeatTracker(0, deck0 != null ? ExpandDeckCardIds(deck0) : emptyIds, extended: true, exactTimeline: true),
            new V9SeatTracker(1, deck1 != null ? ExpandDeckCardIds(deck1) : emptyIds, extended: true, exactTimeline: true),
        };
        _handTrackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };
        _metaRoster = Array.Empty<(ConstructedDeck, double)>();
        foreach (var t in _trackers) t.ResetOpening(State);
        foreach (var ht in _handTrackers) ht.RecordPreMulliganHand(State);
    }

    internal static V9MatchWorld AttachLive(
        CardPoolRuntime pool,
        MatchRunner liveRunner,
        V9RuleGraph graph,
        V9RuleGraphIndex ruleIndex,
        ConstructedDeck deck0,
        ConstructedDeck deck1)
        => new(pool, liveRunner, graph, ruleIndex, deck0, deck1);

    private int _liveEventCursor;
    private bool _livePostMulliganRecorded;

    internal void RebindLiveRunner(MatchRunner liveRunner)
    {
        Runner = liveRunner ?? throw new ArgumentNullException(nameof(liveRunner));
        State = liveRunner.State ?? throw new ArgumentNullException(nameof(liveRunner.State));
    }

    internal void SyncLive(int seat, int mulliganSeat = -1)
    {
        if (mulliganSeat >= 0) MulliganCount = mulliganSeat;
        if (Runner.Phase != MatchPhase.Mulligan)
        {
            if (!_livePostMulliganRecorded)
            {
                foreach (var ht in _handTrackers) ht.RecordPostMulliganHand(State);
                _livePostMulliganRecorded = true;
            }
            if (_liveEventCursor < State.EventLog.Count)
            {
                foreach (var t in _trackers) t.ObserveKernel(State, _liveEventCursor, _ruleIndex, -1);
                _liveEventCursor = State.EventLog.Count;
            }
            if (Runner.Phase == MatchPhase.Playing)
                foreach (var ht in _handTrackers) ht.Sync(State, Runner.IsWaitingForInput);
        }
    }

    /// <summary>
    /// Creates a strictly fog-of-war determinized clone for within-turn tree search.
    /// Preserves actor's exact visible event memory while legally shuffling hidden zones
    /// and giving the opponent seat a cold public-only tracker (zero private leakage).
    /// </summary>
    internal V9MatchWorld CloneForWithinTurnSearch(int actor, int seed)
    {
        int safeSeed = seed == 0 ? 1 : seed;
        var detState = State.CloneDeterminized(actor, safeSeed);
        var attached = MatchRunner.AttachPlaying(detState, Runner);
        var clone = new V9MatchWorld(this, detState, attached)
        {
            _liveEventCursor = detState.EventLog.Count,
            _livePostMulliganRecorded = _livePostMulliganRecorded,
        };
        int opp = 1 - actor;
        clone._trackers[opp] = new V9SeatTracker(opp, null, _trackers[actor].Extended, exactTimeline: true);
        clone._handTrackers[opp] = new PublicHandTracker(opp);
        clone._handTrackers[actor].ResetEventCursor();
        return clone;
    }

    /// <summary>
    /// Exact read-only clone of the live match state (no hidden-zone resampling) used strictly
    /// by post-hoc forensic auditors to verify whether a solver-found lethal path also succeeds
    /// on the unmodified real world state. Never exposed to policies or live search.
    /// </summary>
    internal V9MatchWorld CloneExactForReadOnlyAudit(int seed)
    {
        int safeSeed = seed == 0 ? 1 : seed;
        var exactState = State.CloneFastExact(safeSeed);
        var attached = MatchRunner.AttachPlaying(exactState, Runner);
        var clone = new V9MatchWorld(this, exactState, attached)
        {
            _liveEventCursor = exactState.EventLog.Count,
            _livePostMulliganRecorded = _livePostMulliganRecorded,
        };
        clone._handTrackers[0].ResetEventCursor();
        clone._handTrackers[1].ResetEventCursor();
        return clone;
    }

    private V9MatchWorld(
        V9MatchWorld src,
        BattleState clonedState,
        MatchRunner attachedRunner,
        int? appliedForkSeed = null)
    {
        _pool = src._pool;
        _roster = src._roster;
        _graph = src._graph;
        _ruleIndex = src._ruleIndex;
        _cell = src._cell;
        _gameSeed = src._gameSeed;
        _tailDraw = src._tailDraw;
        _deckChance = src._deckChance;
        _stepLimit = src._stepLimit;
        _actionHistory = new List<int>(src._actionHistory);
        _v10CancelNotInLegacyReplay = src._v10CancelNotInLegacyReplay;
        _forkSeeds = new List<(int, int)>(src._forkSeeds);
        if (appliedForkSeed.HasValue)
            _forkSeeds.Add((src.StepsTaken, appliedForkSeed.Value));
        _trackers = new[] { src._trackers[0].Clone(), src._trackers[1].Clone() };
        _handTrackers = new[] { src._handTrackers[0].CloneForRollout(), src._handTrackers[1].CloneForRollout() };
        _metaRoster = src._metaRoster;
        _mulliganTossCounts[0] = src._mulliganTossCounts[0];
        _mulliganTossCounts[1] = src._mulliganTossCounts[1];
        State = clonedState;
        Runner = attachedRunner;
        Reason = src.Reason;
        _firstTaint=src._firstTaint;
        StepsTaken = src.StepsTaken;
        MainActions = src.MainActions;
        ChoiceActions = src.ChoiceActions;
        MulliganCount = src.MulliganCount;
    }

    // A network playout is not a continuation of the opponent's real
    // information set. Give that seat a cold tracker, not its original
    // private record, roster or hand. The owner's visible memory is exact.
    // Even the rollout clock starts here (no private prompt-count signal).
    private V9MatchWorld(V9MatchWorld at, int seed, int forecastLimit,bool allowMulligan=false,
        IReadOnlyList<(CardDef Card,double ExpectedCopies)> posterior=null)
    {
        int us=at.CurrentActor,them=1-us;
        bool opening=allowMulligan && at.CurrentIsMulligan && at.Runner.Phase==MatchPhase.Mulligan &&
                     at.MulliganCount is 0 or 1 && !at.Runner.IsWaitingForInput;
        if (!opening && (at.MulliganCount!=2 || at.CurrentPrompt!=null || at.CurrentLegal==null ||
            at.Runner.IsWaitingForInput || at.Runner.Phase!=MatchPhase.Playing))
            throw new ArgumentException("The neural forecast requires an idle main menu or authorized opening");
        _pool=at._pool; _roster=at._roster; _graph=at._graph; _ruleIndex=at._ruleIndex;
        _metaRoster=at._metaRoster; _gameSeed=seed; _cell=0; _stepLimit=forecastLimit;
        State=V9Guide.DeterminizePublicState(at,us,seed,posterior);
        Runner=opening?MatchRunner.AttachMulligan(State):MatchRunner.AttachPlaying(State,at.Runner);
        _trackers=new V9SeatTracker[2];
        _trackers[us]=at._trackers[us].Clone();
        _trackers[them]=new V9SeatTracker(them,null,at._trackers[us].Extended);
        _handTrackers=new PublicHandTracker[2];
        _handTrackers[us]=at._handTrackers[us].CloneForRollout();
        _handTrackers[them]=new PublicHandTracker(them);
        MulliganCount=at.MulliganCount;
        CurrentActor=us;CurrentObs=at.CurrentObs;
        if(opening)
        {
            // The other seat's real prior choice/toss count is still private.
            // Public sampling already invented that seat's hand and future.
            // A hypothetical second seat chooses via the same policy later.
            _trackers[them].ResetOpening(State);
            _handTrackers[them].RecordPreMulliganHand(State);
            CurrentIsMulligan=true;
            CurrentPrompt=V8PrefixStreams.MulliganPrompt(Runner,MulliganCount);
            CurrentPromptMenu=FullMenu(CurrentPrompt,Runner,Ordered(CurrentPrompt,Runner));
        }
        else
        {
            _handTrackers[them].Sync(State);
            CurrentLegal=Arena.LegalActions(Runner);
        }
    }

    internal V9MatchWorld ForecastAfter(int index,int seed)=>ForecastOutcomeAfter(index,seed,54);
    internal V9MatchWorld ForecastOutcomeAfter(int index,int seed,int forecastLimit,bool allowMulligan=false,
        IReadOnlyList<(CardDef Card,double ExpectedCopies)> posterior=null)
    {
        if(forecastLimit<1 || forecastLimit>256)throw new ArgumentException("Wrong virtual horizon");
        var branch=new V9MatchWorld(this,seed,forecastLimit,allowMulligan,posterior);
        if(branch.CurrentIsMulligan)
        {
            var legal=branch.CurrentPromptMenu.Choices;var actual=CurrentPromptMenu.Choices;
            if(legal.Count!=actual.Count||(uint)index>=actual.Count||!legal[index].SequenceEqual(actual[index]))
                return null;
            return branch.Apply(index)?branch:null;
        }
        // The already encoded menu is shared read-only for this one action.
        // Do not re-encode the root (would duplicate visible events).
        if (branch.CurrentLegal.Count!=CurrentLegal.Count ||
            V9Guide.RebindPublicAction(branch.CurrentLegal,CurrentLegal[index])!=index ||
            !branch.Apply(index)) return null;
        return branch;
    }

    private static IEnumerable<int> ExpandDeckCardIds(ConstructedDeck deck)
    {
        foreach (var (cid, cnt) in deck.Cards)
            for (int i = 0; i < cnt; i++)
                yield return cid;
    }

    public bool PrepareDecision() => PrepareDecision(true, false);
    internal bool PrepareDecision(bool emitLegacyOpponentRows, bool incrementalAr = false)
    {
        var observationRoster=emitLegacyOpponentRows ? _metaRoster : Array.Empty<(ConstructedDeck,double)>();
        CurrentObs = null;
        CurrentPrompt = null;
        CurrentPromptMenu = null;
        CurrentLegal = null;
        CurrentIsMulligan = false;
        CurrentIncrementalAr = incrementalAr;

        if (Runner.Phase == MatchPhase.Finished || Reason != 0)
            return false;
        if (StepsTaken >= _stepLimit)
        {
            Reason = 1;
            return false;
        }

        var p = Runner.PendingChoice;
        if (p == null && Runner.Phase == MatchPhase.Mulligan)
        {
            if (MulliganCount >= 2)
            {
                Reason = 2;
                return false;
            }
            p = V8PrefixStreams.MulliganPrompt(Runner, MulliganCount);
            CurrentIsMulligan = true;
        }

        if (p != null)
        {
            CurrentActor = p.PlayerId;
            CurrentPrompt = p;
            bool ordered=Ordered(p,Runner);
            CurrentPromptMenu = incrementalAr ? IncrementalMenu(p) : FullMenu(p,Runner,ordered);
            if (CurrentPromptMenu.Choices.Count == 0)
            {
                Reason = 4;
                return false;
            }
            CurrentObs = V9ObservationEncoder.EncodeChoicePrompt(
                State, CurrentActor, CurrentPrompt, CurrentPromptMenu, _trackers[CurrentActor], _graph, _ruleIndex,
                V9PublicState.PromptSource.Of(Runner) with { Ordered=ordered }, CurrentIsMulligan ? null : _handTrackers[CurrentActor], observationRoster,
                compactOwnGraveyard: false);
            return true;
        }

        if (Runner.Phase != MatchPhase.Playing)
        {
            Reason = 3;
            return false;
        }

        CurrentActor = Runner.ActivePlayer;
        CurrentLegal = incrementalAr ? Runner.GetLegalActions(includeExtraPpCancellation: true) : Arena.LegalActions(Runner);
        if (CurrentLegal.Count == 0)
        {
            Reason = 4;
            return false;
        }
        CurrentObs = V9ObservationEncoder.EncodeMainPhase(
            State, CurrentActor, CurrentLegal, _trackers[CurrentActor], _graph, _ruleIndex,
            _handTrackers[CurrentActor], observationRoster,
            compactOwnGraveyard: false);
        return true;
    }

    public int ActionCount => CurrentObs?.ActionCount ?? 0;

    // The same publicly tracked slots as the network. Never sync across the
    // simultaneous mulligan boundary, including an alternate-world probe.
    internal V9PublicHand PublicOpponentSlots() =>
        CurrentIsMulligan || Runner.Phase == MatchPhase.Mulligan ? null :
        _trackers[CurrentActor].OpponentSlots(State, _handTrackers[CurrentActor], CurrentPrompt!=null);

    internal V9PublicState.DeckHypothesis[] OpponentHypotheses()
    {
        var hand=PublicOpponentSlots();
        var infer=V9PublicState.InferOpponent(State,CurrentActor,_metaRoster,hand?.Entries,
            _trackers[CurrentActor].Receipts);
        return infer?.Profiles??Array.Empty<V9PublicState.DeckHypothesis>();
    }

    public bool Apply(int menuIndex, bool replay = false) => Apply(menuIndex, replay, null, null);

    internal bool Apply(int menuIndex, bool replay, PlayerAction overrideFuse, int[] overrideChoice)
    {
        if (Stopped || CurrentObs == null) return false;
        if ((uint)menuIndex >= (uint)CurrentObs.ActionCount)
        {
            Reason = 8;
            return false;
        }
        V9WorkMeter.Tick(replay: replay);

        int actor = CurrentActor;
        int eventStart=State.EventLog.Count;
        var pending=Runner.PreAction;
        int pendingCost=0;
        if(pending?.ActionKind == PlayerActionKind.EngageAmulet)
            Runner.Turns.CanEngageAmulet(actor,pending.Subject,out pendingCost);
        if(pending?.ActionKind == PlayerActionKind.PlayCard)
        {
            var source=V9PublicState.PromptSource.Of(Runner);
            pendingCost=source.AlternateOwner>0 ? source.Face.BaseCost : Runner.Turns.PlayCost(actor,pending.Subject).Cost;
        }
        // Capture rules before effects transform, retire or conceal the source/target.
        var announced = CurrentPrompt==null ? (overrideFuse ?? CurrentLegal[menuIndex]) : null;
        int subjectBefore=announced?.Kind is PlayerActionKind.PlayCard or PlayerActionKind.EngageAmulet or PlayerActionKind.FuseCards
            ? CurrentObs.ActionRules[menuIndex] : V9PublicState.PlayRule(_ruleIndex,announced?.Subject?.Def);
        int targetBefore=V9PublicState.PlayRule(_ruleIndex,announced?.Target?.Def);
        int committedRule=pending==null ? -1 :
            CurrentPrompt.Kind==ChoiceKind.PlayVariant ? CurrentObs.ProductRules[menuIndex] : CurrentObs.ActionRules[menuIndex];
        List<int> overrideSelectedRows = null;
        if (CurrentPrompt != null && overrideChoice != null)
        {
            overrideSelectedRows = new List<int>(overrideChoice.Length);
            foreach (int cid in overrideChoice)
            {
                int ci = CurrentPromptMenu.Choices.FindIndex(c => c.Length == 1 && c[0] == cid);
                if (ci < 0) ci = CurrentPromptMenu.Choices.FindIndex(c => Array.IndexOf(c, cid) >= 0);
                if (ci >= 0 && ci < CurrentObs.ActionCount)
                {
                    int row = CurrentObs.TargetIdx[ci] >= 0
                        ? CurrentObs.TargetIdx[ci]
                        : (CurrentObs.MaterialPtr[ci + 1] > CurrentObs.MaterialPtr[ci]
                            ? CurrentObs.MaterialIdx[CurrentObs.MaterialPtr[ci]]
                            : -1);
                    if (row >= 0) overrideSelectedRows.Add(row);
                }
            }
        }
        else if (CurrentPrompt == null && overrideFuse?.Materials != null && CurrentLegal != null)
        {
            overrideSelectedRows = new List<int>(overrideFuse.Materials.Count);
            foreach (var mat in overrideFuse.Materials)
            {
                if (mat == null) continue;
                int row = -1;
                for (int li = 0; li < CurrentLegal.Count && li < CurrentObs.ActionCount; li++)
                {
                    var la = CurrentLegal[li];
                    if (la.Subject?.EntityId == mat.EntityId && CurrentObs.SubjectIdx[li] >= 0)
                    {
                        row = CurrentObs.SubjectIdx[li];
                        break;
                    }
                    if (la.Kind == PlayerActionKind.FuseCards && la.Materials != null)
                    {
                        int first = CurrentObs.MaterialPtr[li];
                        int cnt = CurrentObs.MaterialPtr[li + 1] - first;
                        if (cnt == la.Materials.Count)
                        {
                            int mi = 0;
                            foreach (var lm in la.Materials)
                            {
                                if (lm?.EntityId == mat.EntityId) { row = CurrentObs.MaterialIdx[first + mi]; break; }
                                mi++;
                            }
                            if (row >= 0) break;
                        }
                    }
                }
                if (row >= 0) overrideSelectedRows.Add(row);
            }
        }
        _trackers[actor].RecordVisibleBinding(CurrentObs,menuIndex,CurrentPrompt!=null,overrideSelectedRows);
        int turnBefore = State.PlayerTurnNumber(actor);
        int oppLifeBefore = State.Players[1 - actor].Leader?.Life ?? 0;
        int ownLifeBefore = State.Players[actor].Leader?.Life ?? 0;
        int ownHandBefore = State.Players[actor].Hand.Count;
        int otherHandBefore = State.Players[1-actor].Hand.Count;
        int ppBefore = State.ReadCounter(actor, State.Schema.Counter("pp"));

        int opCode = 8;
        RuntimeEntity subject = null;
        RuntimeEntity target = null;
        int actCost = 0;
        bool isTurnBoundary = false;
        bool isPublicAction = false;

        if (CurrentPrompt != null)
        {
            var ids = overrideChoice ?? CurrentPromptMenu.Choices[menuIndex];
            if (CurrentIsMulligan)
            {
                var hand = State.Players[actor].Hand;
                var ret = hand.Where(e => ids.Contains(e.EntityId)).ToList();
                Runner.Mulligan(actor, ret);
                foreach (var hidden in ret) _trackers[actor].ForgetIdentity(hidden.EntityId);
                _mulliganTossCounts[actor] = ret.Count;
                _trackers[actor].ResetOpening(State);
                eventStart=State.EventLog.Count;
                if (++MulliganCount == 2)
                {
                    ResampleOpeningTail();
                    Runner.ConfirmMulligan();
                    if (_deckChance is { } plan)
                        State.EnableOfflineDeckChance(plan.Boundary,plan.Seed);
                _trackers[0].RecordOpponentMulliganToss(_mulliganTossCounts[1],actor==1 ? ownHandBefore : otherHandBefore);
                _trackers[1].RecordOpponentMulliganToss(_mulliganTossCounts[0],actor==0 ? ownHandBefore : otherHandBefore);
                    foreach (var ht in _handTrackers) ht.RecordPostMulliganHand(State);
                }
                opCode = 9; // mulligan
                isPublicAction = false;
            }
            else
            {
                if (!V8PromptMenu.Submit(Runner, CurrentPrompt, ids) && Runner.Phase != MatchPhase.Finished)
                {
                    Reason = 5;
                    return false;
                }
                ChoiceActions++;
                opCode = 8; // choice
                isPublicAction = false;
            }
        }
        else
        {
            var act = overrideFuse ?? CurrentLegal[menuIndex];
            opCode = Math.Clamp((int)act.Kind, 0, 7);
            subject = act.Subject;
            target = act.Target;
            actCost=(int)Math.Round(CurrentObs.LegalFeats[menuIndex*V9ObservationEncoder.LegalDim+10]*10f);
            isTurnBoundary = act.Kind == PlayerActionKind.EndTurn;
            // FuseCards happens privately in hand — NEVER leak subject or effective cost to opponent!
            isPublicAction = act.Kind is PlayerActionKind.PlayCard or PlayerActionKind.Attack
                or PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve
                or PlayerActionKind.EngageAmulet or PlayerActionKind.UseExtraPp or PlayerActionKind.EndTurn;
            if (!Runner.Execute(act) && Runner.Phase != MatchPhase.Finished)
            {
                Reason = 6;
                return false;
            }
            isPublicAction &= Runner.PreAction==null;
            MainActions++;
        }

        _actionHistory.Add(menuIndex);
        StepsTaken++;

        int oppLifeAfter = State.Players[1 - actor].Leader?.Life ?? 0;
        int ownLifeAfter = State.Players[actor].Leader?.Life ?? 0;
        int ownHandAfter = State.Players[actor].Hand.Count;
        int ppAfter = State.ReadCounter(actor, State.Schema.Counter("pp"));
        int dmg = Math.Max(0, oppLifeBefore - oppLifeAfter);
        int heal = Math.Max(0, ownLifeAfter - ownLifeBefore);
        int cardDelta = ownHandAfter - ownHandBefore;
        int ppDelta = ppAfter - ppBefore;

        // Record visible event for BOTH seats (strictly hiding private info from non-acting seat!)
        int ownSubjRule = subject==null ? -1 : subjectBefore;
        int ownTargRule = target==null ? -1 : targetBefore;
        _trackers[actor].RecordVisibleEvent(
            actor, turnBefore, opCode, subject, target, actCost, 0, dmg, heal, cardDelta, ppDelta,
            isReveal: false, isTurnBoundary: isTurnBoundary, subjRule: ownSubjRule, targRule: ownTargRule);

        // Non-acting seat ONLY sees publicly revealed actions (PlayCard/Attack/Evolve/SuperEvolve/Engage/EndTurn),
        // NEVER hidden FuseCards base/cost, Mulligan, or hidden hand PendingChoice!
        // A pre-commit modal chain becomes public once, on commitment. Never relay its private choices.
        if (pending!=null && Runner.PreAction==null)
        {
            isPublicAction=true;
            subject=pending.Subject;
            opCode=Math.Clamp((int)pending.ActionKind,0,7);
            actCost=pendingCost;
        }
        RuntimeEntity oppVisibleSubj = isPublicAction ? subject : null;
        RuntimeEntity oppVisibleTarg = (isPublicAction && target != null && (target.Zone != ZoneRef.Hand || target.IsRevealed)) ? target : null;
        int oppVisibleCost = isPublicAction ? actCost : 0;
        int oppSubjRule = oppVisibleSubj==null ? -1 : pending!=null ? committedRule : subjectBefore;
        int oppTargRule = oppVisibleTarg==null ? -1 : targetBefore;
        CaptureTaint(isPublicAction,oppSubjRule,opCode);
        // The number and ordering of private prompts itself can reveal the hidden card.
        // tree-v1 emits only public actions; public deltas are observed on next access.
        if (isPublicAction || !_trackers[1 - actor].Extended)
            _trackers[1 - actor].RecordVisibleEvent(
                actor, turnBefore, opCode, oppVisibleSubj, oppVisibleTarg, oppVisibleCost, 0, dmg, heal, cardDelta, ppDelta,
                isReveal: false, isTurnBoundary: isTurnBoundary, subjRule: oppSubjRule, targRule: oppTargRule);
        foreach(var t in _trackers) t.ObserveKernel(State,eventStart,_ruleIndex,
            CurrentIsMulligan ? -1 : t.Seat==actor ? otherHandBefore : ownHandBefore);
        if (Runner.Phase == MatchPhase.Playing)
            foreach (var ht in _handTrackers) ht.Sync(State, Runner.IsWaitingForInput);
        _trackers[0].ForgetConcealed(State);
        _trackers[1].ForgetConcealed(State);

        return true;
    }

    /// <summary>
    /// Appendix Item 3 Fork contract:
    /// - Idle main phase: AttachPlaying(State.CloneFastExact(forkSeed), Runner).
    /// - PendingChoice or Mulligan: replay exact action prefix from start (respecting any prior idle fork seeds)
    ///   and verify prompt, actor, menu count, GlobalVec, and LegalFeats parity.
    /// </summary>
    public V9MatchWorld Fork(int forkSeed)
    {
        if (forkSeed==0) throw new ArgumentException("V9 requires a deterministic nonzero fork seed.");
        if (!Runner.IsWaitingForInput && Runner.Phase == MatchPhase.Playing && !CurrentIsMulligan)
        {
            var clonedState = State.CloneFastExact(forkSeed);
            var attached = MatchRunner.AttachPlaying(clonedState, Runner);
            var fork = new V9MatchWorld(this, clonedState, attached, appliedForkSeed: forkSeed);
            if (!fork.PrepareDecision())
                throw new InvalidOperationException("V9MatchWorld.Fork failed to prepare playing decision.");
            VerifyForkParity(this, fork);
            return fork;
        }

        return ReplayExact();
    }

    // Exit ladders keep their original lane live. Reseeding the RNG in just
    // one child would turn a later cut into a different draw experiment.
    // Replay uses the same recorded edges and all prior RNG resets, and is
    // charged against the engine budget like any other reconstructed prefix.
    // No card/PP or public event is committed by this native rollback.
    // The legacy replay journal has only native menu-row indices; it cannot
    // represent cancellation without recording the entire incremental tree.
    internal bool ApplyPendingCancel()
    {
        if (!CurrentIncrementalAr || CurrentPrompt is not { CanCancel: true } prompt ||
            Runner.PreAction == null || Runner.PendingChoice?.ChoiceId != prompt.ChoiceId)
            return false;
        if (!Runner.CancelPendingChoice()) return false;
        _v10CancelNotInLegacyReplay = true;
        return true;
    }

    internal V9MatchWorld ReplayExact() => ReplayTogether(0,out _);

    // A primary replay remains exact. The optional sibling may replace the
    // outcome of one actual in-game shuffle (offline curriculum only), or an
    // opening suffix. Reject on the first changed visible decision for either
    // seat. Do not independently reshuffle an arbitrary late live position.
    internal V9MatchWorld ReplayTogether(int tailSeed,out V9MatchWorld sibling,bool preferLateDeckChance=false)
    {
        if (_v10CancelNotInLegacyReplay)
            throw new InvalidOperationException("Legacy menu-index replay cannot reconstruct a V10 pre-action cancellation.");
        var replay=new V9MatchWorld(_pool,_roster,_graph,_ruleIndex,_cell,_gameSeed,
            _stepLimit,_trackers[0].Extended){_tailDraw=_tailDraw,_deckChance=_deckChance};
        sibling=null;
        if(tailSeed!=0)
        {
            if (MulliganCount!=2 || _forkSeeds.Count!=0 || _tailDraw!=null || _deckChance?.Boundary>0)
                throw new InvalidOperationException("conditional deal must start on the original post-mulligan spine");
            int boundary=State.OfflineDeckChanceCount;
            if(preferLateDeckChance && _deckChance!=null && boundary>0)
                sibling=new V9MatchWorld(_pool,_roster,_graph,_ruleIndex,_cell,_gameSeed,
                    _stepLimit,_trackers[0].Extended){_deckChance=new DeckChance(boundary,tailSeed)};
            else
            {
                var experiment=new TailDraw(tailSeed,State.Players[0].Deck.Count,State.Players[1].Deck.Count);
                if(experiment.Count0>=2 || experiment.Count1>=2)
                    sibling=new V9MatchWorld(_pool,_roster,_graph,_ruleIndex,_cell,_gameSeed,
                        _stepLimit,_trackers[0].Extended){_tailDraw=experiment,_deckChance=_deckChance};
            }
        }
        int forkCursor=0;
        for (int sIdx = 0; sIdx < _actionHistory.Count; sIdx++)
        {
            while (forkCursor < _forkSeeds.Count && _forkSeeds[forkCursor].StepIdx == sIdx)
            {
                if (!replay.Runner.IsWaitingForInput && replay.Runner.Phase == MatchPhase.Playing)
                {
                    var st = replay.State.CloneFastExact(_forkSeeds[forkCursor].ForkSeed);
                    replay.Runner = MatchRunner.AttachPlaying(st, replay.Runner);
                    replay.State = st;
                    replay._handTrackers[0].ResetEventCursor();
                    replay._handTrackers[1].ResetEventCursor();
                    replay._forkSeeds.Add(_forkSeeds[forkCursor]);
                }
                forkCursor++;
            }
            if(!replay.PrepareDecision())
                throw new InvalidOperationException($"primary prefix ended at step {sIdx}");
            if(sibling!=null)
            {
                if(!sibling.PrepareDecision() || !Compatible(replay,sibling)) sibling=null;
                else if(!sibling.Apply(_actionHistory[sIdx],replay:true)) sibling=null;
            }
            if (!replay.Apply(_actionHistory[sIdx], replay: true))
                throw new InvalidOperationException($"V9MatchWorld.Fork replay failed at step {sIdx}/{_actionHistory.Count}.");
        }
        if (!replay.PrepareDecision())
            throw new InvalidOperationException("V9MatchWorld.Fork replay failed at handoff point.");
        VerifyForkParity(this, replay);
        if(sibling!=null && (!sibling.PrepareDecision() || !Compatible(replay,sibling) ||
           (sibling._deckChance is { Boundary: >0 } late && sibling.State.OfflineDeckChanceCount!=late.Boundary)))
            sibling=null;
        return replay;
    }

    /// <summary>
    /// Internal test helper for Section 8 unrevealed two-world invariance:
    /// produces a valid V9MatchWorld with identical public history/state but completely different
    /// unrevealed opponent hand/deck cards and shuffled own deck order.
    /// </summary>
    internal V9MatchWorld CloneWithAltHiddenWorld(int altHiddenSeed)
    {
        var detState=V9PublicState.Sample(State,CurrentActor,altHiddenSeed,PublicOpponentSlots());
        detState.Players[CurrentActor].Deck.Reverse();
        var attached = MatchRunner.AttachPlaying(detState, Runner);
        var alt = new V9MatchWorld(this, detState, attached);
        if (!alt.PrepareDecision(true, CurrentIncrementalAr))
            throw new InvalidOperationException("CloneWithAltHiddenWorld failed to prepare decision.");
        return alt;
    }

    private sealed class ForkMismatch(string message) : InvalidOperationException(message);
    private static bool Compatible(V9MatchWorld expected,V9MatchWorld actual)
    {
        try { VerifyForkParity(expected,actual);return true; }
        catch (ForkMismatch) { return false; }
    }
    private static void VerifyForkParity(V9MatchWorld expected, V9MatchWorld actual)
    {
        if (expected.CurrentObs == null || actual.CurrentObs == null) throw new ForkMismatch("unprepared");
        if (actual.CurrentActor != expected.CurrentActor
            || actual.ActionCount != expected.ActionCount
            || actual.CurrentIsMulligan != expected.CurrentIsMulligan
            || actual.CurrentPrompt?.Kind != expected.CurrentPrompt?.Kind)
        {
            throw new ForkMismatch(
                $"V9MatchWorld.Fork mismatch: actor {actual.CurrentActor}/{expected.CurrentActor}, " +
                $"actions {actual.ActionCount}/{expected.ActionCount}, mull={actual.CurrentIsMulligan}/{expected.CurrentIsMulligan}, " +
                $"prompt={actual.CurrentPrompt?.Kind}/{expected.CurrentPrompt?.Kind}");
        }
        var a = actual.CurrentObs;
        var b = expected.CurrentObs;
        if (!a.GlobalVec.SequenceEqual(b.GlobalVec) || !a.LegalFeats.SequenceEqual(b.LegalFeats)
            || !a.EntityFeats.SequenceEqual(b.EntityFeats) || !a.EntityRules.SequenceEqual(b.EntityRules)
            || !a.EventFeats.SequenceEqual(b.EventFeats)
            || !a.EventSubjectRules.SequenceEqual(b.EventSubjectRules)
            || !a.EventTargetRules.SequenceEqual(b.EventTargetRules)
            || !a.SubjectIdx.SequenceEqual(b.SubjectIdx)
            || !a.TargetIdx.SequenceEqual(b.TargetIdx) || !a.ActionRules.SequenceEqual(b.ActionRules)
            || !a.ProductRules.SequenceEqual(b.ProductRules) || !a.MaterialPtr.SequenceEqual(b.MaterialPtr)
            || !a.MaterialIdx.SequenceEqual(b.MaterialIdx) || !a.SummarySnapshot.SequenceEqual(b.SummarySnapshot))
            throw new ForkMismatch("V9MatchWorld.Fork observation/menu parity mismatch.");
        for (int seat=0; seat<2; seat++)
        {
            var e1 = actual._trackers[seat].Events; var e2 = expected._trackers[seat].Events;
            if (e1.Count != e2.Count || !e1.Zip(e2).All(e => e.First.SequenceEqual(e.Second)))
                throw new ForkMismatch("V9MatchWorld.Fork seat history mismatch.");
        }
        if (expected.CurrentPromptMenu != null &&
            (actual.CurrentPromptMenu == null || actual.CurrentPromptMenu.Choices.Count!=expected.CurrentPromptMenu.Choices.Count
             || !actual.CurrentPromptMenu.Choices.Zip(expected.CurrentPromptMenu.Choices)
             .All(pair => pair.First.SequenceEqual(pair.Second))))
            throw new ForkMismatch("V9MatchWorld.Fork ordered prompt bindings mismatch.");
    }

    // The terminal score deliberately remains unknown on a VM fault. Carry only
    // the first public action family and the fixed reason category to file 3:
    // no prompt payload, private cards, diagnostic free text or order data.
    private string _firstTaint;
    private void CaptureTaint(bool revealed,int rule,int kind)
    {
        if (_firstTaint!=null || (State.UnresolvedSpawnCount==0 &&
            !Runner.Vm.StateCorrupted && Runner.Vm.Status!=VmStatus.Faulted)) return;
        string why="unresolved_spawn";
        if (Runner.Vm.StateCorrupted || Runner.Vm.Status==VmStatus.Faulted)
        {
            var msg=Runner.Vm.FaultMessage??"";
            why=msg.Contains("上限") ? "vm_limit"
                : msg.StartsWith("机制宏") ? "vm_macro" : msg.StartsWith("未定义的具名牌组") ? "vm_named"
                : msg.StartsWith("未知") ? "vm_op" : "vm_fault";
        }
        _firstTaint=why+(revealed ? $":public:{kind}:{rule}" : ":private");
    }
    internal string UnknownReason =>
        _firstTaint ?? (Reason!=0 ? $"stop:{Reason}" : State.UnresolvedSpawnCount!=0
        ? "unresolved_spawn" : Runner.Vm.StateCorrupted || Runner.Vm.Status==VmStatus.Faulted
        ? "vm_fault" : "no_winner");

    /// <summary>Fixed learning seat score: win=1.0, draw=0.5, loss=0.0, unknown=null.</summary>
    public double? Score(int owner)
    {
        if (Reason != 0) return null;
        if (Runner.Vm.StateCorrupted || Runner.Vm.Status == VmStatus.Faulted || State.UnresolvedSpawnCount != 0)
            return null;
        int w = Runner.Winner();
        if (Runner.Phase != MatchPhase.Finished || w == -1) return null;
        if (w == -2) return 0.5;
        return w == owner ? 1.0 : 0.0;
    }
}

/// <summary>
/// Section 3.2 Stateful Guide (Teacher T):
/// Strictly consumes actor-observable state only (never peeks at hidden deck/opponent hand).
/// Combines V9BackwardSolver verified fragments (same-turn & cross-turn), structural rule diversity,
/// and prior-independent rotation over untested legal moves (EndTurn equal status).
/// </summary>
public sealed class V9Guide
{
    private readonly V9RuleGraph _graph;
    private readonly int _ownerSeat;
    private readonly int _seed;
    private readonly int _solverBudget;
    private readonly int _maxTurnSpan;
    private readonly double _tacticalMargin;
    private readonly HashSet<string> _triedMoveKeys = new(StringComparer.Ordinal);
    private List<V9SolvedActionStep> _activePlan;
    private int _planCursor;
    private int _lastSolverTurn = -1;
    private int _turnSolverCalls;
    private int _turnSolverBudgetCalls;
    private int _lastHandSig;
    private int _stepCounter;
    internal bool ConsultedTactical { get; private set; }

    public int ProposalsAttempted { get; private set; }
    public int ProposalsFound { get; private set; }
    public int RebindsSucceeded { get; private set; }
    public int RebindsFailed { get; private set; }
    private Queue<int[]> _boundChoices = new();
    private V9TerminalMode? _expectedGoal;
    private string _expectedObservation;
    private int _checkedAge;
    public int SuffixChecks { get; private set; }
    public int SuffixRejections { get; private set; }
    public int SuffixTransitions { get; private set; }
    internal void InvalidateBinding()
    {
        _activePlan=null; _planCursor=0; _boundChoices.Clear();
        _expectedGoal=null; _expectedObservation=null; _checkedAge=0;
    }
    internal void InstallPlan(V9SolveResult proof, int turn, bool repair)
    {
        if (!proof.Solved || proof.VerifiedPrefix.Count==0 || proof.WinningTerminalMode is null)
            throw new ArgumentException("Expected a verified plan and its goal");
        _activePlan=proof.VerifiedPrefix.ToList();
        _expectedGoal=proof.WinningTerminalMode; _expectedObservation=proof.ObservationBranch?.ObservationKind;
        _planStart=turn; _resumedOnce=repair;
        _planCursor=0; _checkedAge=0;
        ConsumeStep(_activePlan[0]);
    }
    // A legal first action need not still win. Recheck the entire unspent tail
    // once at the first discretionary play after an opponent (or extra) turn.
    // Use a fresh public sample and the real engine; an incompatible witness
    // gives control to the ordinary current-root search, not a replay of history.
    private bool CheckReturnedPlan(V9MatchWorld world, int age)
    {
        if (age==0 || age==_checkedAge) return true;
        SuffixChecks++;
        var remaining=new V9SolvedActionStep[_activePlan.Count-_planCursor];
        for (int i=0;i<remaining.Length;i++)
        {
            var old=_activePlan[_planCursor+i];
            remaining[i]=old with { StepIndex=i, TurnOffset=old.TurnOffset-age };
        }
        int transitions=0;
        using var verifier=new V9BackwardSolver(_graph,world.PublicOpponentSlots());
        bool accepted=_expectedGoal is {} goal &&
            verifier.VerifyPrefixInEngine(world.Runner,_ownerSeat,remaining,goal,
                _expectedObservation!=null,true,unchecked((int)DecisionDraw(world,0x4e0601a1u))|1,
                ref transitions,out _,out _,out _,_expectedObservation);
        SuffixTransitions+=transitions;
        if (accepted) _checkedAge=age;
        else SuffixRejections++;
        return accepted;
    }
    private void ConsumeStep(V9SolvedActionStep step)
    {
        _boundChoices=new Queue<int[]>(step.ChoiceSelections);
        _planCursor++;
    }
    internal void AdvanceForced(V9MatchWorld w)
    {
        if (w.CurrentActor!=_ownerSeat || w.ActionCount!=1) return;
        if (w.CurrentPrompt!=null)
        {
            if (_boundChoices.Count>0)
            {
                if (V9MatchWorld.FindChoice(w.CurrentPromptMenu,_boundChoices.Dequeue())<0)
                { RebindsFailed++; InvalidateBinding(); }
            }
            return;
        }
        if (_activePlan==null || _planCursor>=_activePlan.Count) return;
        var step=_activePlan[_planCursor];
        if (step.TurnOffset==w.State.PlayerTurnNumber(_ownerSeat)-_planStart &&
            BindStepToLegalMenu(step,w.CurrentLegal,w.State)==0)
            ConsumeStep(step);
        else { RebindsFailed++; InvalidateBinding(); }
    }
    public int CrossTurnAttempts { get; private set; }
    public int CrossTurnFound { get; private set; }
    public int UnresolvedTasks { get; private set; }
    public int TasksResumed { get; private set; }
    public int CrossTurnExecuted { get; private set; }
    private int _planStart;
    internal bool ContinuesAfter(int now) => _activePlan!=null &&
        _activePlan.Skip(_planCursor).Any(s=>_planStart+s.TurnOffset>now);
    private bool _resumedOnce;
    private V9SolveResult Search(V9BackwardSolver solver, MatchRunner root, int budget, int span, int minTurnSpan = 0, int verifySeed = 0)
    {
        int first = Math.Max(1, budget / 2);
        var result = solver.Solve(root, _ownerSeat, first, span, simulateActiveOpponent: true, minTurnSpan: minTurnSpan, verifySeed: verifySeed);
        // Continuation is only for this very information root/rollout. Never substitute the
        // position of another decision or cache the answer to a sampled hidden world.
        if (!result.Solved && budget > first && solver.UnresolvedBudgetTasks.Count != 0)
        {
            TasksResumed += solver.UnresolvedBudgetTasks.Count;
            result = solver.Solve(root, _ownerSeat, budget - first, span,
                                  resumeExistingQueue: true, simulateActiveOpponent: true, minTurnSpan: minTurnSpan, verifySeed: verifySeed);
        }
        if (!result.Solved) UnresolvedTasks += solver.UnresolvedBudgetTasks.Count;
        return result;
    }

    public V9Guide(V9RuleGraph graph, int ownerSeat, int seed, int solverBudget = 240, int maxTurnSpan = 1, double tacticalMargin = 0.0)
    {
        _graph = graph ?? throw new ArgumentNullException(nameof(graph));
        _ownerSeat = ownerSeat;
        _seed = seed;
        _solverBudget = solverBudget;
        _maxTurnSpan = maxTurnSpan;
        _tacticalMargin = tacticalMargin;
    }

    public V9Guide Clone()
    {
        var c = new V9Guide(_graph, _ownerSeat, _seed, _solverBudget, _maxTurnSpan, _tacticalMargin)
        {
            _activePlan = _activePlan != null ? new List<V9SolvedActionStep>(_activePlan) : null,
            _planCursor = _planCursor,
            _boundChoices = new Queue<int[]>(_boundChoices),
            _lastSolverTurn = _lastSolverTurn,
            _turnSolverCalls = _turnSolverCalls,
            _turnSolverBudgetCalls = _turnSolverBudgetCalls,
            _lastHandSig = _lastHandSig,
            _stepCounter = _stepCounter,
            _planStart = _planStart, _resumedOnce = _resumedOnce,
            _expectedGoal=_expectedGoal, _expectedObservation=_expectedObservation, _checkedAge=_checkedAge,
            SuffixChecks=SuffixChecks, SuffixRejections=SuffixRejections, SuffixTransitions=SuffixTransitions,
            CrossTurnAttempts = CrossTurnAttempts, CrossTurnFound = CrossTurnFound,
            CrossTurnExecuted = CrossTurnExecuted, UnresolvedTasks = UnresolvedTasks, TasksResumed = TasksResumed,
            ProposalsAttempted = ProposalsAttempted,
            ProposalsFound = ProposalsFound,
            RebindsSucceeded = RebindsSucceeded,
            RebindsFailed = RebindsFailed,
        };
        foreach (var k in _triedMoveKeys) c._triedMoveKeys.Add(k);
        return c;
    }

    // Don't seed teacher rollouts from the engine's total step count: it includes
    // the opponent's private prompts. Only the preassigned seed, owner's public
    // turn and own guide queries may select the draws. Independent streams keep
    // proposal search, Q comparisons and uniform alternatives apart.
    private uint DecisionDraw(V9MatchWorld world, uint stream, int draw = 0)
    {
        unchecked
        {
            uint x = (uint)_seed ^ stream ^ (uint)world.State.PlayerTurnNumber(_ownerSeat) * 0x9E3779B9u;
            x += (uint)_stepCounter * 0x85EBCA6Bu + (uint)draw * 0xC2B2AE35u;
            // Mix before range reduction: the 272-cell training grid repeats
            // the low 4 bits of a linear parent seed on every 16-way menu.
            x ^= x >> 16; x *= 0x7FEB352Du;
            x ^= x >> 15; x *= 0x846CA68Bu;
            return x ^ (x >> 16);
        }
    }

    internal static BattleState DeterminizePublicState(V9MatchWorld world, int actor, int detSeed,
        IReadOnlyList<(CardDef Card,double ExpectedCopies)> posterior=null)
    {
        if (actor != world.CurrentActor) throw new ArgumentException("World sampled for non-acting seat.");
        return DeterminizePublicState(world.State,actor,detSeed,world.PublicOpponentSlots(),posterior);
    }

    internal static BattleState DeterminizePublicState(BattleState src, int actor, int detSeed, V9PublicHand slots=null,
        IReadOnlyList<(CardDef Card,double ExpectedCopies)> posterior=null)
    {
        // CloneFastExact treats seed zero as wall-clock randomness.
        if (detSeed == 0) detSeed = 0x4F425331;
        // Strictly public-prior determinization: NEVER peeks at real opponent hidden hand/deck,
        // AND canonically sorts viewer's own deck multiset before shuffling with detSeed so the
        // determinized rollout is strictly order-invariant to hidden own-deck order even per-seed!
        var det = V9PublicState.Sample(src,actor,detSeed,slots,posterior);
        var ownDeck = det.Players[actor].Deck;
        if (ownDeck.Count > 1)
        {
            // Equal faces may have different public modifiers. Keep copies stable
            // under a hidden permutation; IDs are tie-breakers, never policy inputs.
            ownDeck.Sort((a,b)=>{
                int face=(a.Def?.CardId ?? 0).CompareTo(b.Def?.CardId ?? 0);
                return face!=0 ? face : a.EntityId.CompareTo(b.EntityId);
            });
            var shufRng = new Random(unchecked(detSeed ^ 0x51F15E2D));
            for (int i = ownDeck.Count - 1; i > 0; i--)
            {
                int j = shufRng.Next(i + 1);
                (ownDeck[i], ownDeck[j]) = (ownDeck[j], ownDeck[i]);
            }
        }
        return det;
    }

    /// <summary>
    /// Nominates a legal menu index for the current observable state, or -1 to fall back to student.
    /// Strictly uses public information only (invariant across different unrevealed hidden worlds!).
    /// NEVER blindly returns menu index 0 when no symbolic plan exists and allowExploreAlternative == false!
    /// </summary>
    // Training comparison: bind the CURRENT part of a public two-turn
    // proof. Two independently sampled active responses must support that
    // exact sequence. Never transplant a future move or summon a tactic
    // once the actual continuation no longer supports its bindings.
    internal int ProposePreparation(V9MatchWorld w,bool locked)
    {
        if(w==null || w.CurrentActor!=_ownerSeat || w.ActionCount<=1 ||
           w.MulliganCount!=2 || w.Runner.ActivePlayer!=_ownerSeat || w.Stopped)
            return -1;
        int turn=w.State.PlayerTurnNumber(_ownerSeat);
        if (turn is <3 or >8) return -1;
        if (_activePlan!=null && _planStart!=turn) InvalidateBinding();
        if(w.CurrentPrompt!=null)
        {
            if (_boundChoices.Count==0)return -1;
            int j=V9MatchWorld.FindChoice(w.CurrentPromptMenu,_boundChoices.Dequeue());
            if(j<0){RebindsFailed++;InvalidateBinding();}
            return j;
        }
        if(w.CurrentLegal==null || w.Runner.Phase!=MatchPhase.Playing || w.Runner.IsWaitingForInput)return -1;
        if(_boundChoices.Count>0){RebindsFailed++;InvalidateBinding();}
        if(_activePlan!=null)
        {
            if(_planCursor>=_activePlan.Count || _activePlan[_planCursor].TurnOffset!=0)return -1;
            var step=_activePlan[_planCursor];
            int j=BindStepToLegalMenu(step,w.CurrentLegal,w.State);
            if(j<0){RebindsFailed++;InvalidateBinding();return -1;}
            ConsumeStep(step);
            return j;
        }
        if(locked || _lastSolverTurn==turn || _solverBudget<=0)return -1;
        _lastSolverTurn=turn;CrossTurnAttempts++;
        int seed=unchecked(_seed*16777619^0x39af340b^(turn*397))|1;
        var shadow=MatchRunner.AttachPlaying(DeterminizePublicState(w,_ownerSeat,seed),w.Runner);
        using var verifier=new V9BackwardSolver(_graph,w.PublicOpponentSlots());
        var proof=Search(verifier,shadow,_solverBudget,1,1,seed);
        if(!proof.Solved || proof.ObservationBranch!=null || proof.WinningTerminalMode is not {} mode ||
           !proof.VerifiedPrefix.Any(a=>a.TurnOffset==1) ||
           !proof.VerifiedPrefix.Any(a=>a.TurnOffset==0 && a.ActionKind!=PlayerActionKind.EndTurn))return -1;
        int cost=0;
        if(!verifier.VerifyPrefixInEngine(w.Runner,_ownerSeat,proof.VerifiedPrefix,mode,false,true,
               unchecked(seed ^ 0x56fab203)|1,ref cost,out int accepted,out _,out _) ||
           accepted!=proof.VerifiedPrefix.Count)return -1;
        // If we already found a finish now, this is not preparatory evidence.
        using var today=new V9BackwardSolver(_graph,w.PublicOpponentSlots());
        var same=Search(today,shadow,Math.Max(80,_solverBudget/2),0,0,seed);
        if(same.Solved && same.ObservationBranch==null)return -1;
        int pick=BindStepToLegalMenu(proof.VerifiedPrefix[0],w.CurrentLegal,w.State);
        if(pick<0)return -1;
        InstallPlan(proof,turn,false);
        CrossTurnFound++;
        return pick;
    }

    public int SuggestAction(V9MatchWorld world, int studentPick, bool allowExploreAlternative = false, bool forceSolver = false, bool proofOnly = false)
    {
        ConsultedTactical=false;
        if (world == null || world.Stopped || world.CurrentObs == null) return -1;
        if (world.CurrentActor != _ownerSeat || world.ActionCount <= 1) return -1;
        if (proofOnly && (_maxTurnSpan!=0 || world.MulliganCount!=2)) return -1;
        _stepCounter++;

        // Pending choice or mulligan:
        if (world.CurrentPrompt != null || world.CurrentLegal == null)
        {
            if (world.CurrentIsMulligan)
                return SelectPublicMulliganAction(world);
            if (_boundChoices.Count>0)
            {
                int binding=V9MatchWorld.FindChoice(world.CurrentPromptMenu,_boundChoices.Dequeue());
                if (binding>=0) { RebindsSucceeded++; return binding; }
                RebindsFailed++;
                InvalidateBinding();
            }
            if(proofOnly)return -1;
            if (!allowExploreAlternative)
            {
                int chPick = SelectPublicPendingChoiceIndex(world.CurrentPrompt, world.CurrentPromptMenu, world.State, _ownerSeat, world.Runner);
                if (chPick >= 0 && chPick < world.ActionCount) return chPick;
            }
            if (allowExploreAlternative)
                return SuggestExploreAlternative(world, studentPick);
            return studentPick >= 0 && studentPick < world.ActionCount ? studentPick : -1;
        }

        // Binding must agree on time, target and all materials, not just card type.
        // A changed observation may remove an expected prompt; never carry its
        // target forward into a different effect.
        bool repair = false;
        if (_boundChoices.Count>0) { InvalidateBinding(); RebindsFailed++; repair=!_resumedOnce; }
        if (_activePlan != null && _planCursor < _activePlan.Count)
        {
            var next = _activePlan[_planCursor];
            int age = world.State.PlayerTurnNumber(_ownerSeat) - _planStart;
            int bound = next.TurnOffset == age ? BindStepToLegalMenu(next, world.CurrentLegal, world.State) : -1;
            if (bound >= 0 && CheckReturnedPlan(world,age))
            {
                if (age > 0) CrossTurnExecuted++;
                ConsumeStep(next);
                RebindsSucceeded++;
                return bound;
            }
            RebindsFailed++;
            repair = !_resumedOnce;
            InvalidateBinding();
        }

        // 2. Run zero-cheat V9BackwardSolver on a strictly public-prior determinized clone
        //    (Finds exact verified same-turn/cross-turn lethals and deck-replace setups!)
        int curTurn = world.State.PlayerTurnNumber(_ownerSeat);
        var meState = world.State.Players[_ownerSeat];
        int handSig = unchecked((meState.Hand.Count * 31) ^ (meState.ReplacedDeckEpoch * 997));
        foreach (var h in meState.Hand)
            handSig = unchecked((handSig * 131) ^ (h.Def?.CardId ?? 0) ^ (world.State.EffectiveCost(h) * 17));
        if (curTurn != _lastSolverTurn)
        {
            _lastSolverTurn = curTurn;
            _turnSolverCalls = 0;
            _turnSolverBudgetCalls = 0;
            _lastHandSig = handSig;
        }
        else if (handSig != _lastHandSig)
        {
            _lastHandSig = handSig;
            // Re-enable solver after mid-turn draws / fusions / deck-replace up to a safe per-turn cap
            if (_turnSolverBudgetCalls < 4)
                _turnSolverCalls = 0;
        }
        bool canRunSolver = forceSolver || ((_turnSolverCalls < 2 || repair) && _turnSolverBudgetCalls < 5);
        if (!world.Runner.IsWaitingForInput && world.Runner.Phase == MatchPhase.Playing && _solverBudget > 0 && canRunSolver)
        {
            ProposalsAttempted++;
            _turnSolverCalls++;
            _turnSolverBudgetCalls++;
            int detSeed = unchecked(_seed * 16777619 ^ (curTurn * 397) ^ _stepCounter);
            var detState = DeterminizePublicState(world, _ownerSeat, detSeed);
            var detRunner = MatchRunner.AttachPlaying(detState, world.Runner);
            using var solver = new V9BackwardSolver(_graph,world.PublicOpponentSlots());

            // Public complexity-adaptive budget: compress trivial early/low-branch turns,
            // concentrate up to 2x budget (capped 768) on high-branching mid/late combo turns.
            int effBudget = _solverBudget;
            if (world.ActionCount <= 3 || curTurn <= 3)
                effBudget = Math.Max(64, _solverBudget / 2);
            else if (world.ActionCount >= 8 && curTurn >= 5)
                effBudget = Math.Min(768, _solverBudget * 2);

            // 1) Exact same-turn lethal / deck-replace (100% opponent-independent)
            var res = Search(solver, detRunner, effBudget, span: 0, minTurnSpan: 0, verifySeed: detSeed);
            if (res.Solved && res.VerifiedPrefix.Count > 0 && res.VerifiedPrefix[0].ActionKind != PlayerActionKind.EndTurn)
            {
                if(proofOnly)
                {
                    // A second public draw must support this full turn, not
                    // merely its opening. Unknown future prompts aren't proofs.
                    int charged=0;
                    if(res.ObservationBranch!=null || res.WinningTerminalMode is not {} goal ||
                        !solver.VerifyPrefixInEngine(world.Runner,_ownerSeat,res.VerifiedPrefix,goal,false,true,
                            unchecked(detSeed ^ 0x49F83A1D)|1,ref charged,out int verified,out _,out _) ||
                        verified!=res.VerifiedPrefix.Count) return -1;
                }
                int firstIdx = BindStepToLegalMenu(res.VerifiedPrefix[0], world.CurrentLegal, world.State);
                if (firstIdx >= 0)
                {
                    ProposalsFound++;
                    InstallPlan(res,curTurn,repair);
                    return firstIdx;
                }
            }

            // 2) Cross-turn preparation verified against an ACTIVE public opponent turn (NEVER assumes AFK opponent!)
            //    minTurnSpan: 1 ensures we don't waste budget re-searching TurnSpan=0 goals that already failed above!
            if (_maxTurnSpan >= 1)
            {
                int crossSeed = unchecked(detSeed ^ 0x2C1B3C6D);
                var detState2 = DeterminizePublicState(world, _ownerSeat, crossSeed);
                var detRunner2 = MatchRunner.AttachPlaying(detState2, world.Runner);
                CrossTurnAttempts++;
                var crossRes = Search(solver, detRunner2, effBudget, span: _maxTurnSpan, minTurnSpan: 1, verifySeed: crossSeed);
                if (crossRes.Solved && crossRes.VerifiedPrefix.Count > 0 && crossRes.VerifiedPrefix.Any(s => s.TurnOffset > 0))
                {
                    bool startsWithEndTurn = crossRes.VerifiedPrefix[0].ActionKind == PlayerActionKind.EndTurn;
                    // Recheck THIS complete line in an independent public world, rather than
                    // accepting a second unrelated answer that merely starts with EndTurn.
                    bool acceptCross = !startsWithEndTurn;
                    if (startsWithEndTurn && !world.CurrentLegal.Any(la => la.Kind == PlayerActionKind.Attack)
                        && crossRes.ObservationBranch == null && crossRes.WinningTerminalMode is { } goal)
                    {
                        int transitions = 0;
                        acceptCross = solver.VerifyPrefixInEngine(world.Runner, _ownerSeat,
                            crossRes.VerifiedPrefix, goal, false, true,
                            unchecked(crossSeed ^ 0x51F15E2D), ref transitions, out var verified, out _, out _)
                            && crossRes.VerifiedPrefix.Take(verified).Any(step => step.TurnOffset > 0);
                    }
                    if (acceptCross)
                    {
                        int firstIdx = BindStepToLegalMenu(crossRes.VerifiedPrefix[0], world.CurrentLegal, world.State);
                        if (firstIdx >= 0)
                        {
                            ProposalsFound++;
                            InstallPlan(crossRes,curTurn,repair);
                            CrossTurnFound++;
                            return firstIdx;
                        }
                    }
                }
            }
        }

        if (proofOnly)return -1;
        // 3. Zero-cheat public-prior tactical lookahead (general card-game lookahead, ZERO card-name rules,
        //    strictly empty-posterior determinization -> 100% invariant across unrevealed hidden worlds!)
        if (!world.Runner.IsWaitingForInput && world.Runner.Phase == MatchPhase.Playing && world.ActionCount > 1)
        {
            ConsultedTactical=true;
            int tactical = SelectBestPublicTacticalAction(world);
            if (tactical >= 0 && tactical < world.ActionCount)
            {
                if (!allowExploreAlternative || tactical != studentPick)
                    return tactical;
            }
        }

        // 4. Structural / prior-independent exploration (EndTurn equal status, zero card-name bias!)
        if (allowExploreAlternative && world.ActionCount > 1)
            return SuggestExploreAlternative(world, studentPick);

        return studentPick >= 0 && studentPick < world.ActionCount ? studentPick : -1;
    }

    /// <summary>
    /// General mana-curve mulligan heuristic (zero card-name rules):
    /// Return cards costing >= 4 PP so opening hand has playable early curve.
    /// </summary>
    private static int SelectPublicMulliganAction(V9MatchWorld world)
    {
        if (world.CurrentPromptMenu == null || world.CurrentPromptMenu.Choices.Count == 0)
            return -1;
        var hand = world.State.Players[world.CurrentActor].Hand;
        var wantReturn = new HashSet<int>();
        foreach (var c in hand)
        {
            int cost = c.Def?.BaseCost ?? c.Cost;
            if (cost >= 4) wantReturn.Add(c.EntityId);
        }
        int bestIdx = 0;
        int bestScore = int.MinValue;
        for (int i = 0; i < world.CurrentPromptMenu.Choices.Count; i++)
        {
            var choice = world.CurrentPromptMenu.Choices[i];
            int match = 0;
            foreach (int id in choice)
                match += wantReturn.Contains(id) ? 2 : -2;
            // Exact match gets highest score
            int sc = match - Math.Abs(choice.Length - wantReturn.Count);
            if (sc > bestScore)
            {
                bestScore = sc;
                bestIdx = i;
            }
        }
        return bestIdx;
    }

    private enum ChoicePolarity { Unknown = 0, Harmful, Helpful, Discard }

    // The VM is paused at the exact instruction. A preflight prompt has no VM frame:
    // follow only the triggering abilities and already selected modes. Do not inspect
    // hidden predicate truth. Ambiguous alternative paths abstain instead of borrowing
    // a target effect from another mode, another trigger, or an unrelated ability.
    internal static IReadOnlyList<EffectNode> PendingProgram(MatchRunner runner, ChoiceKind kind)
    {
        if (runner==null) return Array.Empty<EffectNode>();
        static IReadOnlyList<EffectNode> Slice(IReadOnlyList<EffectNode> nodes,int i)
        {
            if (nodes[i] is not SelectTargetNode sel) return new[] {nodes[i]};
            string slot=string.IsNullOrEmpty(sel.OutSlot) ? TargetSpec.SlotSelected : sel.OutSlot;
            var effects=new List<EffectNode>();
            for (int j=i+1;j<nodes.Count;j++)
            {
                var n=nodes[j];
                if(n is SelectTargetNode or BranchModeNode) break;
                var target=PreChoiceInspector.ChooseTargetOf(n);
                if(target?.SourceKind==TargetSourceKind.Slot && target.Slot==slot) effects.Add(n);
            }
            return effects;
        }
        if(runner.PreAction is not { } pre)
        {
            var frame=runner.Vm?.Frames.LastOrDefault();
            return frame?.Code!=null && (uint)frame.Ip<(uint)frame.Code.Count
                ? Slice(frame.Code,frame.Ip) : Array.Empty<EffectNode>();
        }
        var ps=V9PublicState.PromptSource.Of(runner);
        var face=ps.Face;
        if (face?.Abilities==null && ps.Grant==null) return Array.Empty<EffectNode>();
        // This is a valuation fallback, not a second interpreter. Only use a program
        // if the unambiguous public path points to the requested prompt.
        int used=0;
        IReadOnlyList<EffectNode> Walk(IReadOnlyList<EffectNode> list)
        {
            if(list==null) return null;
            for(int i=0;i<list.Count;i++)
            {
                var node=list[i];
                if(node is ConditionalNode cond)
                {
                    int before=used;
                    var a=Walk(cond.Then);
                    int thenUsed=used; used=before;
                    var b=Walk(cond.Else);
                    if(a!=null && b!=null || used!=thenUsed) return Array.Empty<EffectNode>();
                    if(a!=null || b!=null) return a??b;
                }
                if(node is BranchModeNode { Kind:ModeDispatchKind.Choose, Options.Count:>0 } bm)
                {
                    if(used>=pre.Answers.Count) return kind==ChoiceKind.SelectMode ? Slice(list,i) : Array.Empty<EffectNode>();
                    foreach(int id in pre.Answers[used++].Order())
                        if ((uint)id<(uint)bm.Options.Count && Walk(bm.Options[id]) is { } hit) return hit;
                    continue;
                }
                var spec=PreChoiceInspector.ChooseTargetOf(node);
                if(spec==null || spec.Mode!=SelectMode.Choose || spec.SourceKind==TargetSourceKind.Slot) continue;
                if(used<pre.Answers.Count) { used++; continue; }
                if(kind!=ChoiceKind.SelectTarget) continue;
                string name=node is SelectTargetNode t && !string.IsNullOrEmpty(t.OutSlot)
                    ? t.OutSlot : spec.Slot ?? TargetSpec.SlotSelected;
                if(pre.CurrentPrompt?.Slot==name) return Slice(list,i);
            }
            return null;
        }
        var abilities = ps.Grant != null
            ? (face?.Abilities ?? Array.Empty<AbilityDef>()).Concat(new[] { ps.Grant })
            : (IEnumerable<AbilityDef>)face.Abilities;
        foreach(var ab in abilities)
        {
            if(ab?.Trigger==null || ab.Body==null || pre.Subject.IsAbilityLost(ab)) continue;
            var subject=ab.Trigger.SubjectFilter;
            if(subject!=null && !(subject.SourceKind==TargetSourceKind.Slot && subject.Slot==TargetSpec.SlotSelf)) continue;
            bool active=pre.ActionKind switch
            {
                PlayerActionKind.SuperEvolve => ab.Trigger.Event is CoreEvent.OnSuperEvolve or CoreEvent.OnEvolve,
                PlayerActionKind.Evolve => ab.Trigger.Event==CoreEvent.OnEvolve,
                PlayerActionKind.EngageAmulet => ab.Trigger.Event==CoreEvent.OnEngage,
                _ => ab.Trigger.Event==CoreEvent.OnPlay
            };
            if(active && Walk(ab.Body) is { } result) return result;
        }
        return Array.Empty<EffectNode>();
    }

    private static ChoicePolarity InferPromptPolarity(MatchRunner runner, out int faceDamage)
    {
        var nodes=PendingProgram(runner, ChoiceKind.SelectTarget);
        faceDamage=nodes.OfType<DealDamageNode>().Where(d=>d.If==null && d.Amount?.Op==NumOp.Const)
            .Select(d=>Math.Max(0,d.Amount.Value)).DefaultIfEmpty().Max();
        if(nodes.Count==0) return ChoicePolarity.Unknown;

        bool harmful = false, helpful = false, discard = false;
        void Scan(IReadOnlyList<EffectNode> list, int depth)
        {
            if (list == null || depth > 4) return;
            foreach (var n in list)
            {
                switch (n)
                {
                    case BurialRiteNode:
                        discard = true; break;
                    case MoveZoneNode mv:
                        if (mv.Target?.Zone == ZoneRef.Hand && mv.ToZone is ZoneRef.Cemetery or ZoneRef.Banished)
                            discard = true;
                        else if (mv.IsDestroy || mv.ToZone == ZoneRef.Banished)
                            harmful = true;
                        else if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Board)
                            helpful = true;
                        break;
                    case DealDamageNode:
                        harmful = true; break;
                    case ModifyStatsNode ms:
                        if ((ms.Attack?.Op == NumOp.Const && ms.Attack.Value < 0) || (ms.Life?.Op == NumOp.Const && ms.Life.Value < 0))
                            harmful = true;
                        else
                            helpful = true;
                        break;
                    case RestoreLifeNode or EvolveNode or ResetAttackNode:
                        helpful = true; break;
                    case ModifyKeywordNode mk:
                        if (mk.Op == KeywordOp.Grant) helpful = true;
                        else harmful = true;
                        break;
                    case SpawnCardNode sp when sp.SourceKind == CardSourceKind.CopyOfTarget:
                        helpful = true; break;
                    case ConditionalNode cn:
                        Scan(cn.Then, depth + 1); Scan(cn.Else, depth + 1); break;
                    case LoopNode lp:
                        Scan(lp.Body, depth + 1); break;
                    case BranchModeNode bm when bm.Options != null:
                        foreach (var opt in bm.Options) Scan(opt, depth + 1); break;
                }
            }
        }
        Scan(nodes, 0);
        if (discard && !harmful) return ChoicePolarity.Discard;
        if (helpful && !harmful) return ChoicePolarity.Helpful;
        if (harmful && !helpful) return ChoicePolarity.Harmful;
        return ChoicePolarity.Unknown;
    }

    private static int ScoreEffectNodesForMode(IReadOnlyList<EffectNode> nodes, BattleState state, int actor, int depth = 0)
    {
        if (nodes == null || depth > 3) return 0;
        var me = state.Players[actor];
        var opp = state.Players[1 - actor];
        int myLife = me.Leader?.Life ?? 20;
        int oppLife = opp.Leader?.Life ?? 20;
        int sc = 0;
        foreach (var n in nodes)
        {
            switch (n)
            {
                case DealDamageNode d:
                {
                    int amt = d.Amount?.Op == NumOp.Const ? Math.Max(1, d.Amount.Value) : 2;
                    if (d.Target?.Owner==ZoneScope.Self && d.Target.Zone==ZoneRef.Leader)
                        sc -= myLife<=amt ? 400 : amt*10;
                    else if (d.Target == null || d.Target.Zone == ZoneRef.Leader || d.Target.IncludeLeader)
                        sc += (oppLife <= amt ? 200 : amt * (oppLife <= 10 ? 18 : 12));
                    else if (opp.Board.Count > 0)
                        sc += Math.Min(opp.Board.Count, 3) * amt * 8;
                    else
                        sc -= 15;
                    break;
                }
                case MoveZoneNode mv:
                {
                    if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Deck)
                        sc += me.Hand.Count <= 7 ? 28 : -10;
                    else if (mv.IsDestroy || mv.ToZone == ZoneRef.Banished)
                        sc += opp.Board.Count > 0 ? 35 + opp.Board.Count * 12 : -20;
                    break;
                }
                case RestoreLifeNode r:
                    sc += myLife <= 14 ? (20 - myLife) * 4 : 5;
                    break;
                case SpawnCardNode sp:
                    if (sp.ToZone == ZoneRef.Board)
                        sc += me.Board.Count < state.Rules.MaxBoardSize ? 32 : -10;
                    else
                        sc += me.Hand.Count < state.Rules.MaxHandSize ? 20 : -10;
                    break;
                case ModifyStatsNode:
                    sc += me.Board.Count > 0 ? 25 + me.Board.Count * 8 : -10;
                    break;
                case ModifyCounterNode mc:
                    string cn = mc.Counter.Name ?? "";
                    sc += cn is "pp" or "max_pp" ? 30 : 14;
                    break;
                case ConditionalNode condNode:
                    sc += Math.Min(ScoreEffectNodesForMode(condNode.Then,state,actor,depth+1),
                        ScoreEffectNodesForMode(condNode.Else,state,actor,depth+1));
                    break;
                case LoopNode lp:
                    sc += ScoreEffectNodesForMode(lp.Body, state, actor, depth + 1);
                    break;
            }
        }
        return sc;
    }

    /// <summary>
    /// General public-only PendingChoice selector (zero card-name rules):
    /// Polarity-aware SelectTarget (never buffs enemies or discards top finisher) + AST-scored
    /// SelectMode / DiscoverCard / PlayVariant selection!
    /// </summary>
    internal static int SelectPublicPendingChoiceIndex(PendingChoice prompt, V8PromptMenu menu, BattleState state, int actor, MatchRunner runner = null)
    {
        if (prompt == null || menu == null || menu.Choices.Count == 0) return -1;
        if (menu.Choices.Count == 1) return 0;

        var me = state.Players[actor];
        var opp = state.Players[1 - actor];
        int oppLife = opp.Leader?.Life ?? 20;
        var wardKw = state.Schema.Keyword("ward");

        if (prompt.Kind == ChoiceKind.SelectTarget)
        {
            var polarity = InferPromptPolarity(runner,out int faceDamage);
            int bestIdx = 0;
            int bestSc = int.MinValue;
            for (int i = 0; i < menu.Choices.Count; i++)
            {
                var ids = menu.Choices[i];
                if (ids.Length == 0)
                {
                    if (-10 > bestSc) { bestSc = -10; bestIdx = i; }
                    continue;
                }
                int sc = 0;
                foreach (int eid in ids)
                {
                    var foeB = opp.Board.FirstOrDefault(e => e.EntityId == eid);
                    if (foeB != null)
                    {
                        int threat = 60 + foeB.Attack * 10 + foeB.Life * 6 + (state.HasEffectiveKeyword(foeB, wardKw) ? 25 : 0);
                        sc += polarity == ChoicePolarity.Helpful ? -threat : threat;
                        continue;
                    }
                    if (opp.Leader != null && opp.Leader.EntityId == eid)
                    {
                        bool urgent=polarity==ChoicePolarity.Harmful && faceDamage>=oppLife
                            && !state.HasEffectiveKeyword(opp.Leader,state.Schema.Keyword("barrier"))
                            && !state.HasEffectiveKeyword(opp.Leader,state.Schema.Keyword("immune_damage"));
                        int faceSc = urgent ? 10000 : oppLife <= 6 ? 180 : (oppLife <= 10 ? 115 : 70);
                        sc += polarity == ChoicePolarity.Helpful ? -faceSc : faceSc;
                        continue;
                    }
                    var ownB = me.Board.FirstOrDefault(e => e.EntityId == eid);
                    if (ownB != null)
                    {
                        int allyVal = 40 + ownB.Attack * 8 + ownB.Life * 6;
                        if (polarity == ChoicePolarity.Harmful) sc -= allyVal;
                        else if (polarity == ChoicePolarity.Discard) sc += 30 - ownB.Attack * 5 - ownB.Life * 4;
                        else if (polarity == ChoicePolarity.Helpful) sc += allyVal + 40;
                        else sc += 20 + ownB.Attack * 4 + ownB.Life * 3;
                        continue;
                    }
                    if (me.Leader != null && me.Leader.EntityId == eid)
                    {
                        sc += polarity == ChoicePolarity.Harmful ? -120 : 50;
                        continue;
                    }
                    var ownH = me.Hand.FirstOrDefault(e => e.EntityId == eid);
                    if (ownH != null)
                    {
                        int cost = Math.Max(0, state.EffectiveCost(ownH));
                        if (polarity == ChoicePolarity.Helpful)
                            sc += 35 + cost * 6 + ownH.Attack * 3;
                        else
                            // Discard/sacrifice/unknown hand selection: prefer cheapest card so finishers aren't thrown away!
                            sc += 50 - cost * 6;
                    }
                }
                if (sc > bestSc) { bestSc = sc; bestIdx = i; }
            }
            return bestIdx;
        }

        if (prompt.Kind == ChoiceKind.DiscoverCard || prompt.Kind == ChoiceKind.PlayVariant)
        {
            int availPp = state.ReadCounter(actor, state.Schema.Counter("pp")) + me.BonusPp;
            int bestIdx = 0;
            int bestSc = int.MinValue;
            for (int i = 0; i < menu.Choices.Count; i++)
            {
                var ids = menu.Choices[i];
                if (ids.Length == 0) continue;
                int sc=0;
                foreach(int id in ids)
                {
                    var def = state.CardDefOf(id);
                    if (def == null) continue;
                    sc += def.BaseAttack * 4 + def.BaseLife * 3 + Math.Min(def.BaseCost, 8) * 6;
                    if (def.BaseCost <= availPp) sc += 25;
                    if (def.InnateKeywords != null)
                    {
                        foreach (var kw in def.InnateKeywords)
                        {
                            string kn = kw.Name ?? "";
                            if (kn.Equals("storm", StringComparison.OrdinalIgnoreCase)) sc += 22;
                            else if (kn.Equals("ward", StringComparison.OrdinalIgnoreCase)) sc += 14;
                            else if (kn.Equals("rush", StringComparison.OrdinalIgnoreCase)) sc += 12;
                            else if (kn.Equals("bane", StringComparison.OrdinalIgnoreCase) || kn.Equals("drain", StringComparison.OrdinalIgnoreCase)) sc += 10;
                        }
                    }
                }
                if (sc > bestSc) { bestSc = sc; bestIdx = i; }
            }
            return bestIdx;
        }

        if (prompt.Kind == ChoiceKind.SelectMode && runner != null)
        {
            var bm=PendingProgram(runner,ChoiceKind.SelectMode).OfType<BranchModeNode>().FirstOrDefault();
            if (bm != null)
            {
                int bestIdx = 0;
                int bestSc = int.MinValue;
                for (int i = 0; i < menu.Choices.Count; i++)
                {
                    var ids = menu.Choices[i];
                    if (ids.Length == 0) continue;
                    int sc = 0;
                    foreach (int mIdx in ids)
                        if (mIdx >= 0 && mIdx < bm.Options.Count)
                            sc += ScoreEffectNodesForMode(bm.Options[mIdx], state, actor);
                    if (sc > bestSc) { bestSc = sc; bestIdx = i; }
                }
                return bestIdx;
            }
        }

        // Fallback: first non-empty option
        for (int i = 0; i < menu.Choices.Count; i++)
            if (menu.Choices[i].Length > 0) return i;
        return 0;
    }

    // A legal menu is not ordered state. Rebind both the tactical rollout and
    // Group A's comparison to the same live objects, even if indices change.
    internal static int RebindPublicAction(List<PlayerAction> legal,PlayerAction original)
    {
        static bool Same(RuntimeEntity a,RuntimeEntity b) =>
            a?.EntityId==b?.EntityId && a?.EntrySerial==b?.EntrySerial;
        static IEnumerable<(int,int)> MaterialIds(PlayerAction x) => x.Materials == null
            ? Enumerable.Empty<(int,int)>() : x.Materials.Select(e=>(e.EntityId,e.EntrySerial)).Order();
        return legal.FindIndex(move=>move.Kind==original.Kind && Same(move.Subject,original.Subject)
            && Same(move.Target,original.Target) && (move.Materials?.Count??0)==(original.Materials?.Count??0)
            && ((move.Materials?.Count??0)==0 || MaterialIds(move).SequenceEqual(MaterialIds(original))));
    }

    /// <summary>
    /// Public-prior tactical lookahead: selects up to 8 diverse legal moves across
    /// Attack/Play/Evolve/Fuse/Engage/EndTurn and evaluates each via 1-step engine execution +
    /// turn-aligned public-prior determinized playout (strictly invariant to unrevealed hidden worlds!).
    /// </summary>
    private int SelectBestPublicTacticalAction(V9MatchWorld world)
    {
        var legal = world.CurrentLegal;
        if (legal == null || legal.Count <= 1) return -1;
        int actor = world.CurrentActor;

        // Rank legal actions by fast public-only static priority to pick top diverse candidates for lookahead
        var scored = new List<(int Idx, int Pri, PlayerActionKind Kind)>(legal.Count);
        int oppLife = world.State.Players[1 - actor].Leader?.Life ?? 20;
        var wardKw = world.State.Schema.Keyword("ward");
        for (int i = 0; i < legal.Count; i++)
        {
            var la = legal[i];
            int pri = la.Kind switch
            {
                PlayerActionKind.Attack when la.Target == null || la.Target.Zone == ZoneRef.Leader =>
                    ((la.Subject?.Attack ?? 0) >= oppLife ? 600 : (oppLife <= 10 ? 155 : 120)) + (la.Subject?.Attack ?? 0) * 10,
                PlayerActionKind.Attack =>
                    115
                    + (la.Target != null && world.State.HasEffectiveKeyword(la.Target, wardKw) ? 45 : 0)
                    + ((la.Subject?.Attack ?? 0) >= (la.Target?.Life ?? 99) && (la.Subject?.Life ?? 0) > (la.Target?.Attack ?? 0) ? 55 : 0)
                    + ((la.Subject?.Attack ?? 0) >= (la.Target?.Life ?? 99) ? 30 : 0)
                    + ((la.Target?.Attack ?? 0) * 10)
                    - ((la.Subject?.Life ?? 0) <= (la.Target?.Attack ?? 0) ? (la.Subject?.Attack ?? 0) * 4 : 0),
                PlayerActionKind.PlayCard =>
                    130 + (la.Subject != null ? Math.Max(0, world.State.EffectiveCost(la.Subject)) * 12 : 0),
                PlayerActionKind.SuperEvolve => 145 + (la.Subject?.Attack ?? 0) * 5,
                PlayerActionKind.Evolve => 140 + (la.Subject?.Attack ?? 0) * 5,
                PlayerActionKind.EngageAmulet => 110,
                PlayerActionKind.FuseCards => 60 + (la.Materials?.Count ?? 0) * 3,
                PlayerActionKind.UseExtraPp => 95,
                PlayerActionKind.EndTurn => 5,
                _ => 20,
            };
            scored.Add((i, pri, la.Kind));
        }

        var cands = new List<int>(8);
        foreach (var item in scored.OrderByDescending(x => x.Pri).ThenBy(x => x.Idx))
        {
            if (cands.Count < 4)
                cands.Add(item.Idx);
            else if (cands.Count < 5 && !cands.Any(ci => legal[ci].Kind == item.Kind))
                cands.Add(item.Idx);
        }
        // Guarantee up to 2 distinct-product FuseCards candidates so Teacher actively evaluates fusion choices!
        if (world.CurrentObs != null)
        {
            var seenProducts = new HashSet<int>();
            foreach (var item in scored.Where(x => x.Kind == PlayerActionKind.FuseCards).OrderByDescending(x => x.Pri).ThenBy(x => x.Idx))
            {
                if (seenProducts.Count >= 2 || cands.Count >= 7) break;
                int pr = item.Idx < world.CurrentObs.ProductRules.Length ? world.CurrentObs.ProductRules[item.Idx] : -1;
                if (pr >= 0 && seenProducts.Add(pr) && !cands.Contains(item.Idx))
                    cands.Add(item.Idx);
            }
        }
        int endIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.EndTurn);
        if (endIdx >= 0 && !cands.Contains(endIdx))
            cands.Add(endIdx);

        int bestIdx = -1;
        double bestVal = double.NegativeInfinity;
        double sumVal = 0.0;
        int validCands = 0;
        int wSeed = unchecked((int)DecisionDraw(world, 0x54414354u));

        for (int ci = 0; ci < cands.Count; ci++)
        {
            int actIdx = cands[ci];
            double val = TacticalValue(world,actIdx,wSeed);
            if (double.IsFinite(val))
            {
                sumVal += val;
                validCands++;
            }
            if (val > bestVal + 1e-6)
            {
                bestVal = val;
                bestIdx = actIdx;
            }
        }
        // Margin gate: defer ambiguous mid-game turns to the neural policy instead of forcing a noisy heuristic pick.
        if (_tacticalMargin > 0.0 && validCands >= 2 && bestVal < 0.99 && (bestVal - sumVal / validCands) < _tacticalMargin)
            return -1;
        return bestIdx;
    }

    // The stop experiment records the same short-horizon estimate as the
    // tactical proposal, AFTER nomination. It cannot steer either action.
    internal int ReservationSeed(V9MatchWorld world,int decisions,int wi)
        => unchecked((int)DecisionDraw(world,0x3861a9d3u,decisions*2+wi));
    internal int PortfolioValidationSeed(V9MatchWorld world,int decisions)
        => unchecked((int)DecisionDraw(world,0x9cf38e0bu,decisions));
    internal int TacticalSeed(V9MatchWorld world,int wi) =>
        unchecked((int)DecisionDraw(world,0x54414354u) ^ (wi*16777619));

    internal double? TacticalContrast(V9MatchWorld world,int nominated,int control)
    {
        int seed = TacticalSeed(world,0);
        double v = TacticalValue(world,nominated,seed) - TacticalValue(world,control,seed);
        return double.IsFinite(v) ? v : null;
    }

    private double TacticalValue(V9MatchWorld world,int actIdx,int wSeed)
    {
        var legal=world.CurrentLegal;
        int actor=world.CurrentActor;
        int targetActorTurn = world.State.PlayerTurnNumber(actor) + 2;
        double totalVal = 0.0;
        int okWorlds = 0;
        const int nWorlds = 2;
        for (int wi = 0; wi < nWorlds; wi++)
        {
            var detState = DeterminizePublicState(world, actor, unchecked(wSeed ^ (wi * 16777619)));
            var sim = MatchRunner.AttachPlaying(detState, world.Runner);
            var detLegal = Arena.LegalActions(sim);
            int rebound = RebindPublicAction(detLegal,legal[actIdx]);
            if (rebound < 0) break;
            V9WorkMeter.Tick(speculative: true);
            if (sim.Execute(detLegal[rebound]) || sim.Phase == MatchPhase.Finished)
            {
                double pv = FastHeuristicPlayout(sim, actor, maxPlies: 52, targetActorTurn: targetActorTurn);
                if (double.IsFinite(pv))
                {
                    totalVal += pv;
                    okWorlds++;
                }
            }
        }
        // Don't compare a lucky surviving rollout with someone else's two-world mean.
        return okWorlds == nWorlds ? totalVal / nWorlds : double.NegativeInfinity;
    }

    /// <summary>
    /// Prior-independent alternative selector across ALL decision types (MainPhase, Mulligan, PendingChoice).
    /// Guaranteed != excludeIdx whenever ActionCount > 1.
    /// </summary>
    public int SuggestExploreAlternative(V9MatchWorld world, int excludeIdx)
    {
        if (world == null || world.Stopped || world.ActionCount <= 1) return -1;
        int count = world.ActionCount;
        bool exclude = (uint)excludeIdx < (uint)count;
        int span = exclude ? count - 1 : count;
        int start = (int)(((ulong)DecisionDraw(world, 0x4558504Cu) * (uint)span) >> 32);
        int turn = world.State.PlayerTurnNumber(_ownerSeat);
        int initial = -1;
        for (int offset = 0; offset < span; offset++)
        {
            int i = (start + offset) % span;
            if (exclude && i >= excludeIdx) i++;
            if (offset == 0) initial = i;
            // Live object keys only test "already tried"; they never seed a draw.
            // Equal faces need not have equal targets, discounts or materials.
            string moveKey;
            if (world.CurrentLegal != null && world.CurrentPrompt == null)
            {
                var la = world.CurrentLegal[i];
                string materials = la.Materials == null ? "" : string.Join(',',la.Materials.Select(Key).Order());
                moveKey = $"{turn}:m:{(int)la.Kind}:{Key(la.Subject)}:{Key(la.Target)}:{materials}";
            }
            else
            {
                moveKey = $"{turn}:q:{world.CurrentPrompt?.Kind}:{string.Join(',',world.CurrentPromptMenu.Choices[i])}";
            }
            if (_triedMoveKeys.Add(moveKey)) return i;
        }
        return initial;

        static string Key(RuntimeEntity e) => e == null ? "-" : $"{e.EntityId}/{e.EntrySerial}";
    }

    /// <summary>
    /// Section 7.2 Group A pre-execution Q_T estimation over candidate legal actions using independent
    /// public-prior determinized rollouts (NEVER peeks at real hidden future or opponent real hand/deck).
    /// Supports idle MainPhase and Mulligan. Unreconstructable in-flight choices abstain.
    /// </summary>
    public (int[] ComparedIndices, float[] QValues) EstimateActionQValues(
        V9MatchWorld world,
        int[] candidateIndices,
        int worldsPerAction = 2)
    {
        if (worldsPerAction < 1) throw new ArgumentOutOfRangeException(nameof(worldsPerAction));
        if (world == null || world.Stopped || candidateIndices == null || candidateIndices.Length == 0)
            return (Array.Empty<int>(), Array.Empty<float>());

        var uniq = candidateIndices.Where(i => i >= 0 && i < world.ActionCount).Distinct().Take(6).ToArray();
        if (uniq.Length == 0)
            return (Array.Empty<int>(), Array.Empty<float>());

        var qVals = new float[uniq.Length];
        int actor = world.CurrentActor;
        bool isIdlePlaying = !world.Runner.IsWaitingForInput && world.Runner.Phase == MatchPhase.Playing && !world.CurrentIsMulligan;

        // An in-flight hidden prompt cannot be publicly redetermined by merely
        // shuffling the deck. Don't invent tied / privileged Q labels for it.
        if (!isIdlePlaying && !world.CurrentIsMulligan) return (Array.Empty<int>(), Array.Empty<float>());
        int targetActorTurn = world.State.PlayerTurnNumber(actor) + 1;
        for (int ci = 0; ci < uniq.Length; ci++)
        {
            int actIdx = uniq[ci];
            double total = 0.0;
            for (int wi = 0; wi < worldsPerAction; wi++)
            {
                int wSeed = unchecked((int)DecisionDraw(world, 0x51504149u, wi));
                if (isIdlePlaying)
                {
                    var detState = DeterminizePublicState(world, actor, wSeed);
                    var sim = MatchRunner.AttachPlaying(detState, world.Runner);
                    var legal = Arena.LegalActions(sim);
                    int rebound=RebindPublicAction(legal,world.CurrentLegal[actIdx]);
                    if(rebound<0) { total=double.NaN; break; }
                    V9WorkMeter.Tick(speculative: true);
                    if (sim.Execute(legal[rebound]) || sim.Phase == MatchPhase.Finished)
                        total += FastHeuristicPlayout(sim, actor, maxPlies: 36, targetActorTurn: targetActorTurn);
                    else
                        total = double.NaN;
                }
                else
                {
                    // Never replay the real opening to label a counterfactual. Mask both
                    // opposing zones and replace the RNG BEFORE any redraw/turn-start effect.
                    try
                    {
                        var det = DeterminizePublicState(world, actor, wSeed);
                        var sim = MatchRunner.AttachMulligan(det);
                        var selected = world.CurrentPromptMenu.Choices[actIdx];
                        var returning = det.Players[actor].Hand.Where(e => selected.Contains(e.EntityId)).ToArray();
                        if (returning.Length != selected.Length) { total = double.NaN; break; }
                        V9WorkMeter.Tick(speculative: true);
                        sim.Mulligan(actor, returning);
                        if (world.MulliganCount == 0)
                        {
                            V9WorkMeter.Tick(speculative: true);
                            sim.Mulligan(1 - actor, Array.Empty<RuntimeEntity>());
                        }
                        sim.ConfirmMulligan();
                        // Both seats must get to PLAY their first turn, including the second seat.
                        total += FastHeuristicPlayout(sim, actor, maxPlies: 36, targetActorTurn: 2);
                    }
                    catch (Exception ex) when (!V9WorkMeter.IsLimit(ex))
                    {
                        total = double.NaN;
                    }
                }
            }
            qVals[ci] = (float)(total / Math.Max(1, worldsPerAction));
        }
        var accepted = Enumerable.Range(0,uniq.Length).Where(i=>float.IsFinite(qVals[i])).ToArray();
        return (accepted.Select(i=>uniq[i]).ToArray(), accepted.Select(i=>qVals[i]).ToArray());
    }

    /// <summary>
    /// Executes a single active public tactical turn for `player` (used by cross-turn V9BackwardSolver
    /// verification so opponent NEVER acts AFK!).
    /// </summary>
    internal static void PlaySinglePublicTurnFor(MatchRunner sim, int player, ref int transitions,int? stopAfter=null,
        Func<PlayerAction,bool> allowed=null,Action<PlayerAction> observe=null)
    {
        int guard = 0;
        while (sim.Phase == MatchPhase.Playing && sim.ActivePlayer == player && ++guard <= 20 &&
            (stopAfter==null || sim.State.PlayerTurnNumber(player)==stopAfter.Value))
        {
            int choiceGuard = 0;
            while (sim.PendingChoice is { } pc && sim.Phase == MatchPhase.Playing && ++choiceGuard <= 24)
            {
                var menu = V9MatchWorld.FullMenu(pc,sim);
                if (menu.Choices.Count == 0) return;
                int chPick = SelectPublicPendingChoiceIndex(pc, menu, sim.State, pc.PlayerId, sim);
                if (chPick < 0 || chPick >= menu.Choices.Count) chPick = 0;
                V9WorkMeter.Tick(speculative: true);
                if (!V8PromptMenu.Submit(sim, pc, menu.Choices[chPick]) && sim.Phase != MatchPhase.Finished)
                    return;
                transitions++;
            }
            if (sim.Phase != MatchPhase.Playing || sim.ActivePlayer != player) break;
            if (sim.PendingChoice != null) return;
            var legal = Arena.LegalActions(sim);
            if(allowed!=null)legal=legal.Where(allowed).ToList();
            if (legal.Count == 0) return;
            int pick = PickGreedyPublicAction(sim, legal);
            observe?.Invoke(legal[pick]);
            V9WorkMeter.Tick(speculative: true);
            if (!sim.Execute(legal[pick]) && sim.Phase != MatchPhase.Finished) return;
            transitions++;
        }
    }

    internal static int PickGreedyPublicAction(MatchRunner sim, List<PlayerAction> legal)
    {
        int pick = legal.Count - 1;
        int bestScore = int.MinValue;
        int cur = sim.ActivePlayer;
        var me = sim.State.Players[cur];
        int foeLife = sim.State.Players[1 - cur].Leader?.Life ?? 20;
        int combo = sim.State.ReadCounter(cur, sim.State.Schema.Counter("combo"));
        var wardKw = sim.State.Schema.Keyword("ward");
        for (int i = 0; i < legal.Count; i++)
        {
            var la = legal[i];
            int sc = la.Kind switch
            {
                PlayerActionKind.Attack when la.Target == null || la.Target.Zone == ZoneRef.Leader =>
                    ((la.Subject?.Attack ?? 0) >= foeLife ? 600 : (foeLife <= 10 ? 135 : 95)) + (la.Subject?.Attack ?? 0) * 8,
                PlayerActionKind.Attack =>
                    80
                    + (la.Target != null && sim.State.HasEffectiveKeyword(la.Target, wardKw) ? 35 : 0)
                    + ((la.Subject?.Attack ?? 0) >= (la.Target?.Life ?? 99) && (la.Subject?.Life ?? 0) > (la.Target?.Attack ?? 0) ? 55 : 0)
                    + ((la.Subject?.Attack ?? 0) >= (la.Target?.Life ?? 99) ? 25 : 0)
                    + (la.Target?.Attack ?? 0) * 8
                    - ((la.Subject?.Life ?? 0) <= (la.Target?.Attack ?? 0) ? (la.Subject?.Attack ?? 0) * 3 : 0),
                PlayerActionKind.PlayCard =>
                    ScoreGreedyPlayCard(sim.State, la.Subject, combo, foeLife, me.Hand.Count),
                PlayerActionKind.SuperEvolve => 112 + (la.Subject?.Attack ?? 0) * 4,
                PlayerActionKind.Evolve => 108 + (la.Subject?.Attack ?? 0) * 4,
                PlayerActionKind.EngageAmulet => 75,
                PlayerActionKind.FuseCards => me.Hand.Count >= 4 ? 55 + (la.Materials?.Count ?? 0) * 2 : 18,
                PlayerActionKind.UseExtraPp => 40,
                PlayerActionKind.EndTurn => 0,
                _ => 10,
            };
            if (sc > bestScore) { bestScore = sc; pick = i; }
        }
        return pick;
    }

    private static int ScoreGreedyPlayCard(BattleState state, RuntimeEntity card, int combo, int foeLife, int handCount)
    {
        if (card == null) return 90;
        int effCost = Math.Max(0, state.EffectiveCost(card));
        // Avoid blindly dumping 0-cost combo pieces or 0-attack combo storm finishers on empty low-combo turns
        if (effCost == 0 && combo == 0 && foeLife > 8 && handCount <= 7
            && (card.Def?.Kind != CardKind.Follower || card.Attack <= 0))
            return 42;
        if (card.Def?.Kind == CardKind.Follower && card.Attack <= 0 && combo < 3 && foeLife > 8
            && state.HasEffectiveKeyword(card, state.Schema.Keyword("storm")))
            return 35;
        return 90 + effCost * 10;
    }

    internal static double FastHeuristicPlayout(MatchRunner sim, int actor, int maxPlies, int targetActorTurn = -1)
    {
        int plies = 0;
        while (sim.Phase == MatchPhase.Playing && plies < maxPlies)
        {
            // Turn-aligned horizon: stop cleanly at the start of actor's target turn so ALL candidates
            // (including EndTurn vs PlayCard) are compared on the EXACT same turn boundary!
            if (targetActorTurn > 0 && sim.PendingChoice == null
                && sim.ActivePlayer == actor
                && sim.State.PlayerTurnNumber(actor) >= targetActorTurn)
            {
                break;
            }

            int choiceGuard = 0;
            while (sim.PendingChoice is { } pc && sim.Phase == MatchPhase.Playing && ++choiceGuard <= 24)
            {
                var menu = V9MatchWorld.FullMenu(pc,sim);
                if (menu.Choices.Count == 0) return double.NaN;
                int chPick = SelectPublicPendingChoiceIndex(pc, menu, sim.State, pc.PlayerId, sim);
                if (chPick < 0 || chPick >= menu.Choices.Count) chPick = 0;
                V9WorkMeter.Tick(speculative: true);
                if (!V8PromptMenu.Submit(sim, pc, menu.Choices[chPick]) && sim.Phase != MatchPhase.Finished)
                    return double.NaN;
            }
            if (sim.Phase != MatchPhase.Playing) break;
            if (sim.PendingChoice != null) return double.NaN;
            if (targetActorTurn > 0 && sim.ActivePlayer == actor && sim.State.PlayerTurnNumber(actor) >= targetActorTurn)
                break;

            var legal = Arena.LegalActions(sim);
            if (legal.Count == 0) return double.NaN;

            int pick = PickGreedyPublicAction(sim, legal);
            V9WorkMeter.Tick(speculative: true);
            if (!sim.Execute(legal[pick]) && sim.Phase != MatchPhase.Finished) return double.NaN;
            plies++;
        }

        if(sim.Vm.StateCorrupted || sim.Vm.Status==VmStatus.Faulted || sim.State.UnresolvedSpawnCount!=0)
            return double.NaN;
        int w = sim.Winner();
        if (w == actor) return 1.0;
        if (w == 1 - actor) return 0.0;
        if (w == -2) return 0.5;
        if (targetActorTurn > 0 && (sim.ActivePlayer != actor || sim.PendingChoice != null ||
            sim.State.PlayerTurnNumber(actor) < targetActorTurn)) return double.NaN;

        // Smooth public state evaluation at turn-aligned horizon (life + weighted board + ward + hand + evo resources)
        var me = sim.State.Players[actor];
        var opp = sim.State.Players[1 - actor];
        var scSchema = sim.State.Schema;
        var wKw = scSchema.Keyword("ward");
        int myLife = me.Leader?.Life ?? 0;
        int opLife = opp.Leader?.Life ?? 0;
        double lifeDiff = (myLife - opLife) / 20.0 + (myLife <= 6 ? -0.35 : 0.0) + (opLife <= 6 ? 0.35 : 0.0);
        double myBoard = me.Board.Sum(e => e.Attack * 1.4 + e.Life + (sim.State.HasEffectiveKeyword(e, wKw) ? 1.5 : 0.0));
        double opBoard = opp.Board.Sum(e => e.Attack * 1.4 + e.Life + (sim.State.HasEffectiveKeyword(e, wKw) ? 1.5 : 0.0));
        double boardDiff = (myBoard - opBoard) / 16.0;
        double handDiff = (me.Hand.Count - opp.Hand.Count) / 12.0;
        double evoDiff = (sim.State.ReadCounter(actor, scSchema.Counter("ep")) + sim.State.ReadCounter(actor, scSchema.Counter("sep")) * 1.3
                        - sim.State.ReadCounter(1 - actor, scSchema.Counter("ep")) - sim.State.ReadCounter(1 - actor, scSchema.Counter("sep")) * 1.3) / 5.0;
        double score = 1.0 / (1.0 + Math.Exp(-(1.9 * lifeDiff + 1.35 * boardDiff + 0.35 * handDiff + 0.30 * evoDiff)));
        return Math.Clamp(score, 0.05, 0.95);
    }

    internal static int BindStepToLegalMenu(V9SolvedActionStep step, List<PlayerAction> legal, BattleState state)
    {
        if (step == null || legal == null) return -1;
        // A spell's target lives in the subsequent SelectTarget menu; unlike an
        // attack, PlayCard itself has only a Subject (MatchRunner.GetLegalActions).
        // Bind the requested id later, never accept an unaccounted target.
        bool deferred = step.ActionKind != PlayerActionKind.Attack && step.TargetEntityId > 0
            && step.ChoiceSelections.Any(ids => ids.Contains(step.TargetEntityId));
        for (int pass = 0; pass < 2; pass++)
        {
            // Only a freshly synthesized symbolic object lacks a live identity.
            // Never silently substitute another same-face copy for a lost real card.
            if (pass==1 && (step.SubjectCardId<=0 || step.SubjectEntityId is >0 and <900_000)) break;
            for (int i = 0; i < legal.Count; i++)
            {
                var move = legal[i];
                if (move.Kind != step.ActionKind) continue;
                if (move.Kind is PlayerActionKind.EndTurn or PlayerActionKind.UseExtraPp) return i;
                if (pass == 0 && step.SubjectEntityId > 0 && move.Subject?.EntityId != step.SubjectEntityId) continue;
                if (step.SubjectCardId > 0 && move.Subject?.Def?.CardId != step.SubjectCardId) continue;
                if (step.TargetEntityId > 0 && move.Target?.EntityId != step.TargetEntityId
                    && !(deferred && move.Target == null)) continue;
                if (move.Kind == PlayerActionKind.Attack && step.TargetEntityId < 0
                    && move.Target?.Zone != ZoneRef.Leader) continue;
                if (move.Kind == PlayerActionKind.FuseCards &&
                    (move.Materials == null || move.Materials.Count == 0 ||
                     !move.Materials.Select(x => x.EntityId).Order().SequenceEqual(step.MaterialEntityIds.Order()))) continue;
                return i;
            }
        }
        return -1;
    }
}

/// <summary>
/// Section 7.3 Strictly Isolated Mechanism Observer (Evaluation ONLY, NEVER feeds training!).
/// Tracks 08 Roach, 13 Artifact, 12 Pure Spellboost separately from 04 Hybrid Earth-Spellboost,
/// plus Draws & UnknownGames so unresolved games are never hidden.
/// All members are public properties so System.Text.Json serializes cleanly!
/// </summary>
public sealed class V9IsolatedMechanismStats
{
    public int TotalGames { get; set; }
    public int Wins { get; set; }
    public int Draws { get; set; }
    public int UnknownGames { get; set; }
    public double ScoreSum { get; set; }

    // 08 Roach (strict entity-level zero-cost & Storm carryover across >=2 own turn boundaries!)
    public int RoachGames { get; set; }
    public int RoachWins { get; set; }
    public int RoachCanZero { get; set; }
    public int RoachDeferZero { get; set; }
    public int RoachDeferredTwoOwnTurns { get; set; }
    public int RoachCashZero { get; set; }
    public int RoachBurstFrom20 { get; set; }
    public int RoachBurstFrom20AfterTwoTurnCarry { get; set; }
    public int RoachOldBoardMixedWins { get; set; }
    public int RoachCanInsect { get; set; }
    public int RoachInsectCarriedTwoTurns { get; set; }
    public int RoachBothCarriedAndCashedFrom20 { get; set; }
    public int RoachReplaySameInsect { get; set; }
    public int RoachAmbiguousOldBoardDamageWins { get; set; }
    public int ArtifactExactMaterialsMultiProduct { get; set; }
    public int ArtifactOriginalPlayed { get; set; }
    public int ArtifactOriginalSpentAsMaterial { get; set; }
    public int ArtifactOriginalHeldToEnd { get; set; }
    public int ArtifactCopyWithOriginalHeld { get; set; }
    public int ArtifactCopyOnLaterTurn { get; set; }
    public int ArtifactPlayableButOtherAction { get; set; }
    public int PureSpellboostClimbFiveAfterReplace { get; set; }

    // 13 Artifact (multi-option fuse, playable-but-deferred original retention & later reuse)
    public int ArtifactGames { get; set; }
    public int ArtifactWins { get; set; }
    public int ArtifactMultiFuseOptions { get; set; }
    public int ArtifactPlayableButDeferred { get; set; }
    public int ArtifactRetainedProduct { get; set; }
    public int ArtifactLaterPlayedOrFused { get; set; }

    // 12 Pure Spellboost (strictly separate from 04 Hybrid; verified engine ReplacedDeckName -> PP/Draw4+ -> Lethal!)
    public int PureSpellboostGames { get; set; }
    public int PureSpellboostWins { get; set; }
    public int PureSpellboostReached10Pp { get; set; }
    public int PureSpellboostVerifiedDeckReplace { get; set; }
    public int PureSpellboostReplaceThenClimbSameTurn { get; set; }
    public int PureSpellboostFinishFrom20SameTurn { get; set; }

    // 04 Hybrid (separate accounting)
    public int HybridGames { get; set; }
    public int HybridWins { get; set; }
    public int HybridReached10Pp { get; set; }
    public int HybridVerifiedDeckReplace { get; set; }
    public int HybridReplaceThenClimbSameTurn { get; set; }
    public int HybridClimbFiveAfterReplace { get; set; }
    public int HybridFinishFrom20SameTurn { get; set; }
    public int RoachUnknown { get; set; }
    public int ArtifactUnknown { get; set; }
    public int PureSpellboostUnknown { get; set; }
    public int HybridUnknown { get; set; }
}

// Isolated observers live in V9ExactMechanisms.cs. Neither their IDs nor counters are training inputs.
