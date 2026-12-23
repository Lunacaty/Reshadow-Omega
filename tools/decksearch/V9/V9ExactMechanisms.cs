using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

/// <summary>
/// File 3 observer only. These IDs are acceptance definitions, not proposal,
/// opportunity sampling, network features, rewards, or promotion rules.
/// </summary>
public sealed class V9IsolatedMechanismTracker
{
    private const int Insect = 10113140, Replace = 10104120, Climb = 10134310, Judgment = 90004310;
    private static readonly int[] Products = {90073110,90073120,90073130,90074110};
    private readonly int _seat, _deck;
    private int _turn=-1, _startLife, _eventStart, _epoch, _def, _id, _paid, _pp, _max;
    private bool _play, _attackFace, _fuse, _closed, _lethal, _ownMeaningful;
    private HashSet<(int,int)> _old = new();
    private HashSet<int> _bugPlayed = new();
    private bool _oldPresent, _oldAttacker, _copiedLater, _otherWhilePlayable;
    private int _unattributed;
    private List<object> _fusionChoices = new();
    private bool _judgmentDrawn, _judgmentPlayed, _afterBonus;
    private int _oldDamage, _bugDamage, _zeros, _carriedZeros;
    private bool _zCan, _zHold, _zTwo, _zCash, _zCashTwo, _iCan, _iTwo, _iCashed, _reused;
    private Dictionary<(int,int),int> _bug = new(), _zero = new();
    private bool _multi, _sameMaterial, _deferred, _retained, _later, _copy, _originalPlayed, _originalSpent, _heldToEnd;
    private Dictionary<(int,int),int> _products = new(), _playable = new();
    private HashSet<(int,int)> _materials = new();
    private HashSet<int> _boardBefore = new(), _choices = new();
    private List<string> _productLog = new();
    private bool _ten, _replaced, _ordered, _five, _extra, _tenWindow;
    private int _replacementTurn=-1, _climbTurn=-1, _fiveTurn=-1, _replaceCost=-1, _climbCost=-1;
    private int _draws, _drawBurns, _postActions, _normalAtReplace;
    private bool _extraAtReplace;

    public V9IsolatedMechanismTracker(int ownerSeat, int deckIdx) { _seat=ownerSeat; _deck=deckIdx; }
    public V9IsolatedMechanismTracker Clone()
    {
        var c=(V9IsolatedMechanismTracker)MemberwiseClone();
        c._old=new(_old); c._bugPlayed=new(_bugPlayed); c._bug=new(_bug); c._zero=new(_zero);
        c._products=new(_products); c._playable=new(_playable); c._materials=new(_materials);
        c._boardBefore=new(_boardBefore); c._choices=new(_choices); c._productLog=new(_productLog);
        c._fusionChoices=new(_fusionChoices);
        return c;
    }
    private static (int,int) Key(RuntimeEntity e) => (e.EntityId,e.EntrySerial);
    private static int Slot(int card) => Array.IndexOf(Products,card);
    private static int Product(V9MatchWorld w, int i)
    {
        if (w.CurrentLegal==null || w.CurrentPrompt!=null ||
            w.CurrentLegal[i].Kind!=PlayerActionKind.FuseCards || w.CurrentObs.ProductRules[i]<0)
            return -1;
        return Array.FindIndex(Products,id=>w.EvalPlayIndex(id)==w.CurrentObs.ProductRules[i]);
    }
    private static string MaterialKey(PlayerAction a) =>
        a.Materials==null ? "" : string.Join(",",a.Materials.Select(e=>e.EntityId).Order());
    internal static object CompareProducts(V9MatchWorld w, int a, int b)
    {
        int x=Product(w,a), y=Product(w,b);
        if (x<0 || y<0 || x==y) return null;
        return new { selectedA=x, selectedB=y, same_available_pool=true,
            same_host=w.CurrentLegal[a].Subject==w.CurrentLegal[b].Subject,
            exact_materials=MaterialKey(w.CurrentLegal[a])==MaterialKey(w.CurrentLegal[b]) };
    }
    public void ObserveBeforeOwnerAction(V9MatchWorld w,int chosen)
    {
        _ownMeaningful=false;
        if (_deck is not (4 or 8 or 12 or 13) || w.CurrentActor!=_seat || w.CurrentIsMulligan
            || w.Runner.ActivePlayer!=_seat || w.Stopped) return;
        var st=w.State;
        var me=st.Players[_seat]; var opp=st.Players[1-_seat];
        int turn=st.PlayerTurnNumber(_seat);
        _ownMeaningful=true;
        _eventStart=st.EventLog.Count; _epoch=me.ReplacedDeckEpoch;
        _pp=st.ReadCounter(_seat,st.Schema.Counter("pp"));
        _max=st.ReadCounter(_seat,st.Schema.Counter("max_pp"));
        if (_turn!=turn)
        {
            _startLife=opp.Leader?.Life??0; _turn=turn; _oldDamage=_bugDamage=_zeros=_carriedZeros=0;
            _old=me.Board.Select(Key).ToHashSet();
            _unattributed=0;
            _iCashed=_reused=_lethal=_extra=false;
            _bugPlayed.Clear();
            _play=_attackFace=_fuse=_oldAttacker=false;
            _id=_def=-1; _materials.Clear(); _choices.Clear();
            foreach (var h in me.Hand)
            {
                var k=Key(h);
                if (_zero.TryGetValue(k,out var z) && st.EffectiveCost(h)==0)
                {
                    _zHold|=turn>z; _zTwo|=turn-z>=2;
                }
                if (_bug.TryGetValue(k,out var t) && h.Def?.CardId==Insect) _iTwo|=turn-t>=2;
                if (_products.TryGetValue(k,out var u) && turn>u)
                {
                    _retained=true;
                    _deferred|=_playable.TryGetValue(k,out var p) && turn>p;
                }
            }
        }
        _oldPresent=me.Board.Any(e=>_old.Contains(Key(e)));
        _extra=me.UsedExtraPpThisTurn || me.BonusPp>0;
        if (w.CurrentPrompt is { } prompt)
        {
            // Keep enclosing main-phase action flags (_play, _attackFace, _fuse, _id, _def, _boardBefore, _choices)
            // intact across nested prompts (e.g. OnAttack prompts or multi-prompt copy/target chains).
            if (_deck==13 && prompt.Kind is not (ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant or ChoiceKind.SelectMode))
                _choices.UnionWith(w.CurrentPromptMenu.Choices[chosen]);
            return;
        }
        _play=_attackFace=_fuse=false; _id=_def=-1;
        _materials.Clear(); _choices.Clear();
        if (_deck==13) _boardBefore=me.Board.Select(e=>e.EntityId).ToHashSet();
        if ((_deck is 4 or 12) && _max>=10)
        {
            _ten=true;
            if (!_extra && me.BonusPp==0 && _pp==10 && _max==10) _tenWindow=true;
        }
        if (w.CurrentLegal==null) { _ownMeaningful=false; return; }
        var act=w.CurrentLegal[chosen];
        _def=act.Subject?.Def?.CardId??-1; _id=act.Subject?.EntityId??-1;
        _play=act.Kind==PlayerActionKind.PlayCard && act.Subject!=null;
        _paid=_play ? Math.Max(0,st.EffectiveCost(act.Subject)) : -1;
        _attackFace=act.Kind==PlayerActionKind.Attack && (act.Target==null || act.Target.Zone==ZoneRef.Leader);
        _fuse=act.Kind==PlayerActionKind.FuseCards;
        _oldAttacker=_attackFace && act.Subject!=null && _old.Contains(Key(act.Subject));

        if (_deck==8)
        {
            foreach (var a in w.CurrentLegal)
            {
                if (a.Kind!=PlayerActionKind.PlayCard || a.Subject==null) continue;
                if (a.Subject.Def?.CardId==Insect) { _iCan=true; _bug.TryAdd(Key(a.Subject),turn); }
                else if (st.EffectiveCost(a.Subject)==0) { _zCan=true; _zero.TryAdd(Key(a.Subject),turn); }
            }
            if (_play && _def==Insect)
            {
                _reused|=!_bugPlayed.Add(_id);
                _iCashed|=_bug.TryGetValue(Key(act.Subject),out int it) && turn-it>=2;
            }
            if (_play && _def!=Insect && _paid==0 && _zero.TryGetValue(Key(act.Subject),out int when))
            {
                _zeros++; _zCash|=turn>when; if (turn-when>=2){_zCashTwo=true;_carriedZeros++;}
            }
        }
        if (_deck==13)
        {
            var options=new Dictionary<string,HashSet<int>>();
            var all=new HashSet<int>();
            for(int i=0;i<w.CurrentLegal.Count;i++)
            {
                var a=w.CurrentLegal[i];
                int p=Product(w,i);
                if (p>=0)
                {
                    string key=MaterialKey(a);
                    if (!options.TryGetValue(key,out var set)) options[key]=set=new HashSet<int>();
                    set.Add(p); all.Add(p);
                }
                if (a.Kind==PlayerActionKind.PlayCard && a.Subject!=null && _products.ContainsKey(Key(a.Subject)))
                    {
                    _playable.TryAdd(Key(a.Subject),turn);
                    if (act.Subject!=a.Subject && act.Materials?.Contains(a.Subject)!=true) _otherWhilePlayable=true;
                }
            }
            _multi|=all.Count>1; _sameMaterial|=options.Values.Any(v=>v.Count>1);
            if (_play && _products.TryGetValue(Key(act.Subject),out var made))
            {
                _originalPlayed=true; _later|=turn>made;
                _productLog.Add($"{turn}:play:{Slot(_def)}");
            }
            if (_fuse)
            {
                if (act.Materials!=null) foreach(var x in act.Materials) _materials.Add(Key(x));
                int selected=Product(w,chosen);
                _productLog.Add($"{turn}:options:{string.Join(',',all.Order())}:selected:{selected}");
                if (all.Count>1 && selected>=0)
                    _fusionChoices.Add(new { turn, prefix=w.EvalActionPrefix(), options=all.Order().ToArray(), selected });
            }
        }
    }

    public void ObserveAfterOwnerAction(V9MatchWorld w)
    {
        if (!_ownMeaningful || w.Reason!=0) return;
        var st=w.State; var me=st.Players[_seat]; var opp=st.Players[1-_seat];
        _lethal=st.ActivePlayer==_seat && opp.Leader?.Life<=0 && w.Score(_seat)>0.75;
        if (_deck==8)
        {
            // Attribution by the engine's attacking entity and leader, not all
            // damage in the same prompt window. A bounced card is a new entry.
            int lost=0, direct=0;
            for (int i=_eventStart;i<st.EventLog.Count;i++)
            {
                var ev=st.EventLog[i];
                if (ev.Kind==CoreEvent.OnDamaged && ev.Subject?.EntityId==opp.Leader?.EntityId)
                    lost+=Math.Max(0,ev.Amount);
                if (_attackFace && ev.Kind==CoreEvent.OnAttackDamage && ev.Subject?.EntityId==_id &&
                    ev.Object?.EntityId==opp.Leader?.EntityId) direct+=Math.Max(0,ev.Amount);
            }
            direct=Math.Min(direct,lost);
            if (_oldAttacker) _oldDamage+=direct;
            else if (_def==Insect && _bugPlayed.Contains(_id)) _bugDamage+=direct;
            // OnDamaged alone does not name the source. Do not certify a clean
            // burst if a prior board might have contributed unassigned damage.
            if (_oldPresent) _unattributed+=lost-direct;
        }
        if (_deck==13)
        {
            foreach(var m in _materials)
                if (_products.TryGetValue(m,out int birth) && !me.Hand.Any(h=>Key(h)==m))
                {
                    _originalSpent=true; _later|=_turn>birth; _productLog.Add($"{_turn}:spent");
                }
            foreach(var h in me.Hand)
            {
                int p=Slot(h.Def?.CardId??-1);
                if (p<0) continue;
                var k=Key(h);
                if (_fuse && h.EntityId==_id && h.Def.CardId!=_def)
                {
                    _products[k]=_turn; _productLog.Add($"{_turn}:made:{p}");
                }
                if (_products.TryGetValue(k,out int made) && _turn>=made && _choices.Contains(h.EntityId)
                    && me.Board.Any(b=>!_boardBefore.Contains(b.EntityId) && b.EntityId!=h.EntityId && b.Def?.CardId==h.Def.CardId))
                {
                    _copy=true; _copiedLater|=_turn>made; _productLog.Add($"{_turn}:copy:{p}");
                }
            }
            _heldToEnd=me.Hand.Any(h=>_products.ContainsKey(Key(h)));
        }
        if (_deck is 4 or 12)
        {
            if (_fiveTurn==_turn)
            {
                _postActions++;
                _judgmentPlayed|=_play && _def==Judgment;
                _afterBonus|=me.UsedExtraPpThisTurn && me.BonusPp==0;
            }
            if (_play && _def==Replace && me.ReplacedDeckEpoch>_epoch)
            {
                _replacementTurn=_turn; _replaced=true; _replaceCost=_paid;
                _normalAtReplace=_pp; _extraAtReplace=_extra;
                _draws=_drawBurns=_postActions=0;
                _judgmentDrawn=_judgmentPlayed=_afterBonus=false;
                _climbTurn=_fiveTurn=-1;
            }
            else if (_play && _def==Climb && _replacementTurn==_turn && me.ReplacedDeckEpoch==_epoch)
            {
                _ordered=true; _climbTurn=_turn; _climbCost=_paid;
                var events=st.EventLog.Skip(_eventStart).Where(e=>e.PlayerId==_seat).ToList();
                _draws=events.Count(e=>e.Kind==CoreEvent.OnDraw);
                _judgmentDrawn=events.Any(e=>e.Kind==CoreEvent.OnDraw && e.Subject?.Snapshot?.CardId==Judgment);
                _drawBurns=events.Count(e=>e.Kind==CoreEvent.OnCardBurned);
                if (_draws==5) { _five=true; _fiveTurn=_turn; }
            }
        }
    }
    internal void RecordFinal(V9MatchWorld w)
    {
        _closed=w.Runner.Phase==MatchPhase.Finished && w.Reason==0;
        if (_deck==13) _heldToEnd=w.State.Players[_seat].Hand.Any(h=>_products.ContainsKey(Key(h)));
    }
    private bool Burst => _startLife==20 && _lethal && _bugDamage>0 && _oldDamage==0 && _unattributed==0;
    private bool Finish => _startLife==20 && _tenWindow && _normalAtReplace==10 && _replaceCost==10 &&
        !_extraAtReplace && _replacementTurn==_turn && _climbTurn==_turn && _fiveTurn==_turn && _lethal;
    internal object Snapshot() => _deck switch
    {
        8 => new { zero_legal=_zCan, insect_legal=_iCan, held_zero_two=_zTwo, held_insect_two=_iTwo,
            held_zero_one=_zHold, spent_zero_later=_zCash, spent_zero_after_two=_zCashTwo,
                    zero_plays=_zeros, zero_cashed_two=_carriedZeros, insect_cashed_two=_iCashed,
            same_insect_replayed=_reused, attack_window_old_damage=_oldDamage,
            insect_attack_window_damage=_bugDamage, possible_old_effect_damage=_unattributed,
                   start_life=_startLife, own_turn=_turn,
            from20=Burst, both_and_from20=Burst && _iCashed && _carriedZeros>0 },
        13 => new { multiple=_multi, same_materials=_sameMaterial, playable_deferred=_deferred,
            used_original=_originalPlayed, spent_original=_originalSpent, copied_held=_copy,
            held_to_terminal=_closed && _heldToEnd, events=_productLog, copied_later=_copiedLater,
                    playable_other_action=_otherWhilePlayable, multi_choices=_fusionChoices },
        4 or 12 => new { ten=_ten, regular_window=_tenWindow, turn=_replacementTurn, extra_pp=_extraAtReplace,
                    regular_at_replacement=_normalAtReplace, used_bonus_after=_afterBonus,
                    judgment_drawn=_judgmentDrawn, judgment_played=_judgmentPlayed,
            replace_cost=_replaceCost, replacement=_replaced, climb_turn=_climbTurn, climb_cost=_climbCost,
            draws=_draws, burns=_drawBurns, five_turn=_fiveTurn, actions_after=_postActions, from20=Finish,
                    first_life_this_turn=_startLife, last_owner_turn=_turn,
                    lethal_after_conversion=_closed && _lethal && _fiveTurn==_turn },
        _ => null
    };
    public void CommitOnFinish(V9IsolatedMechanismStats s,double? score)
    {
        bool won=score>0.75;
        if (_deck==8) s.RoachGames++;
        if (_deck==13) s.ArtifactGames++;
        if (_deck==12) s.PureSpellboostGames++;
        if (_deck==4) s.HybridGames++;
        if (!score.HasValue)
        {
            s.UnknownGames++;
            if (_deck==8) s.RoachUnknown++;
            if (_deck==13) s.ArtifactUnknown++;
            if (_deck==12) s.PureSpellboostUnknown++;
            if (_deck==4) s.HybridUnknown++;
            return;
        }
        s.TotalGames++; s.ScoreSum+=score.Value;
        if (won) s.Wins++; else if (score==.5) s.Draws++;
        if (_deck==8)
        {
            if (won) s.RoachWins++;
            if (_iCan) s.RoachCanInsect++;
            if (_iTwo) s.RoachInsectCarriedTwoTurns++;
            if (_reused) s.RoachReplaySameInsect++;
            if (_zCan) s.RoachCanZero++;
            if (_zHold) s.RoachDeferZero++;
            if (_zTwo) s.RoachDeferredTwoOwnTurns++;
            if (_zCash) s.RoachCashZero++;
            if (won && Burst)
            {
                s.RoachBurstFrom20++;
                if (_carriedZeros>0) s.RoachBurstFrom20AfterTwoTurnCarry++;
                if (_carriedZeros>0 && _iCashed) s.RoachBothCarriedAndCashedFrom20++;
            }
            if (won && _oldDamage>0 && _startLife==20 && _lethal) s.RoachOldBoardMixedWins++;
            else if (won && _unattributed>0 && _startLife==20 && _lethal) s.RoachAmbiguousOldBoardDamageWins++;
        }
        if (_deck==13)
        {
            if (won) s.ArtifactWins++;
            if (_multi) s.ArtifactMultiFuseOptions++;
            if (_sameMaterial) s.ArtifactExactMaterialsMultiProduct++;
            if (_deferred) s.ArtifactPlayableButDeferred++;
            if (_retained) s.ArtifactRetainedProduct++;
            if (_later) s.ArtifactLaterPlayedOrFused++;
            if (_originalPlayed) s.ArtifactOriginalPlayed++;
            if (_originalSpent) s.ArtifactOriginalSpentAsMaterial++;
            if (_heldToEnd) s.ArtifactOriginalHeldToEnd++;
            if (_copy) s.ArtifactCopyWithOriginalHeld++;
            if (_copiedLater) s.ArtifactCopyOnLaterTurn++;
            if (_otherWhilePlayable) s.ArtifactPlayableButOtherAction++;
        }
        if (_deck==12)
        {
            if (won) s.PureSpellboostWins++;
            if (_ten) s.PureSpellboostReached10Pp++;
            if (_replaced) s.PureSpellboostVerifiedDeckReplace++;
            if (_ordered) s.PureSpellboostReplaceThenClimbSameTurn++;
            if (_five) s.PureSpellboostClimbFiveAfterReplace++;
            if (won && Finish) s.PureSpellboostFinishFrom20SameTurn++;
        }
        if (_deck==4)
        {
            if (won) s.HybridWins++;
            if (_ten) s.HybridReached10Pp++;
            if (_replaced) s.HybridVerifiedDeckReplace++;
            if (_ordered) s.HybridReplaceThenClimbSameTurn++;
            if (_five) s.HybridClimbFiveAfterReplace++;
            if (won && Finish) s.HybridFinishFrom20SameTurn++;
        }
    }
}
