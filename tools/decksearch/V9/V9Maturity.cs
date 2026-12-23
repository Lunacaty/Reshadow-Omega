using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

/// An unlabelled, owner-visible timing intervention. Admit only an actual
/// commitment of an otherwise unplayable-now object whose quoted cost could
/// be met next turn. No future deck order, face ID constant or payoff is used.
/// Free branch 7 is spawned only when the first policy decision changes.
/// Free branch 8 is spawned only if a *new* legal opportunity differs from pi.
internal sealed partial class V9Maturity
{
    private RuntimeEntity _resource;
    private CardDef _face;
    private int _entry,_turn,_price,_before,_held,_at;
    private bool _released,_present,_offered,_matched,_priority,_use;
    private readonly bool _exchange;
    internal V9Maturity(bool exchange=false)=>_exchange=exchange;
    internal void RecordPlan(int turn)
    {
        if(!_exchange || turn is <3 or >8 || (_held!=0 && _turn!=turn) || _resource!=null)
            throw new InvalidDataException("Mismatched preparatory prefix");
        _turn=turn;
        _held++;
    }
    public bool Split => _held>0;
    public bool Finished => _released;

    private bool Same(RuntimeEntity x)=>x!=null && ReferenceEquals(x,_resource) &&
        x.EntrySerial==_entry && ReferenceEquals(x.Def,_face);

    public (int Take,int Free) Step(V9MatchWorld w,int[] ranked,int pick)
    {
        var legal=w.CurrentLegal;
        if (_released || w.MulliganCount!=2 || w.CurrentPrompt!=null || legal==null ||
                w.CurrentActor!=w.Runner.ActivePlayer || ranked.Length!=legal.Count || ranked.Length==0 ||
                ranked[0]!=pick || ranked.Any(i=>(uint)i>=legal.Count) || ranked.Distinct().Count()!=legal.Count)
            throw new InvalidDataException("Bad resource window");
        int seat=w.CurrentActor;
        var state=w.State;
        var me=state.Players[seat];
        int now=state.PlayerTurnNumber(seat);
        if (!Split)
        {
            // Material conversion and voluntary use of a discounted/free
            // resource are two observable opportunities. They nominate a fork,
            // never an outcome. Do not inspect cards that have not been seen.
            if (_exchange && legal[pick].Kind==PlayerActionKind.PlayCard &&
                    legal[pick].Subject is { Def:not null } card && me.Hand.Contains(card))
            {
                int due=state.EffectiveCost(card);
                if (due<=0 || due<card.Def.BaseCost)
                {
                    int other=Array.FindIndex(ranked,i=>legal[i].Subject!=card &&
                                                legal[i].Materials?.Contains(card)!=true);
                    if(other>0)
                    {
                        _resource=card;_face=card.Def;_entry=card.EntrySerial;
                        _price=due;_before=state.ReadCounter(seat,state.Schema.Counter("pp"))+me.BonusPp;
                        _turn=now;_held=1;_use=true;
                        return(ranked[other],7);
                    }
                }
            }
            var mats=legal[pick].Materials;
            if (mats==null || mats.Count==0)return (pick,0);
            int pp=state.ReadCounter(seat,state.Schema.Counter("pp"))+me.BonusPp;
            int cap=Math.Min(state.ReadCounter(seat,state.Schema.Counter("max_pp"))+1,state.Rules.MaxPpCap);
            foreach(var h in me.Hand)
            {
                // Public printed prohibition only. Actual later eligibility
                // is decided exclusively by the engine's current legal menu.
                if (h.Def==null || !mats.Contains(h) ||
                    h.Def.InnateKeywords.Contains(state.Schema.Keyword("cannot_be_played"))) continue;
                int price=state.EffectiveCost(h);
                if (price<=pp || price>cap || legal.Any(m=>m.Kind==PlayerActionKind.PlayCard && m.Subject==h)) continue;
                int alt=Array.FindIndex(ranked,i=>legal[i].Materials?.Contains(h)!=true);
                if(alt<=0)continue;
                _resource=h;_face=h.Def;_entry=h.EntrySerial;
                _price=price;_before=pp;_turn=now;_held=1;
                return (ranked[alt],7);
            }
            return (pick,0);
        }
        if (now<_turn)throw new InvalidDataException("Turn clock reversed");
        bool still=me.Hand.Any(Same);
        if(now==_turn)
        {
            if (!still){_released=true;return (pick,0);}
            // No control of prompts, attacks, alternate subjects, or immediate
            // direct play if it becomes legal. Only consumption as material.
            bool Consumes(int i)=>legal[i].Materials?.Any(Same)==true || _use && Same(legal[i].Subject);
            if(!Consumes(pick))return (pick,0);
            int alt=Array.FindIndex(ranked,i=>!Consumes(i));
            if(alt<0){_released=true;return (pick,0);}
            _held++;
            return (ranked[alt],0);
        }
        _released=true;_present=still;_at=now;
        if (!still || now!=_turn+1)return (pick,0);
        int j=Array.FindIndex(ranked,i=>legal[i].Kind==PlayerActionKind.PlayCard && Same(legal[i].Subject));
        if (j<0)return (pick,0);
        _offered=true;_matched=j==0;
        if(j==0)return (pick,0);
        _priority=true;
        return (ranked[j],8);
    }

    // Diagnostic only; a reservation can be renewed on an actual, new
    // discretionary consumption of the *same incarnation*. A refusal ends
    // the contract; the solver can only veto, never select an action.
    private int _later,_same,_paid,_lastDelay,_lateOffers;
    private string _reason="";
    private float _quote;
    private readonly List<int> _turns=new();
    public (int Take,int Free) Renew(V9MatchWorld w,int[] ranked,int pick,float[] scores,V9Guide guide)
    {
        var legal=w.CurrentLegal;
        if(scores==null || ranked==null || ranked.Length!=scores.Length ||
           scores.Length!=w.ActionCount || ranked.Length==0 || ranked[0]!=pick ||
           scores.Any(s=>!float.IsFinite(s)) || !ranked.SequenceEqual(
             Enumerable.Range(0,ranked.Length).OrderByDescending(k=>scores[k])))
            throw new InvalidDataException("Invalid reservation prices");
        int seat=w.CurrentActor;
        var me=w.State.Players[seat];
        int now=w.State.PlayerTurnNumber(seat);
        if(!Split)
        {
            if(now<1 || now>6)return (pick,0);
            var first=Step(w,ranked,pick);
            if(first.Free==7){_quote=scores[pick]-scores[first.Take];_lastDelay=now;}
            return first;
        }
        if(_released || _resource==null || now<_turn || now<_lastDelay || w.CurrentPrompt!=null ||
           w.Runner.ActivePlayer!=seat || w.MulliganCount!=2)
            throw new InvalidDataException("Unsafe option renewal");
        (int,int) End(string why)
        {
            _reason=why;_released=true;
            return (pick,0);
        }
        if(!me.Hand.Any(Same))return End("gone");
        bool Spent(int j)=>Same(legal[j].Subject)||legal[j].Materials?.Any(Same)==true;
        if(now>_turn+2)return End("expired");
        if(!Spent(pick))return (pick,0);
        // A changed use (direct play instead of material or vice versa)
        // has new strategic meaning. Never forbid such a conversion.
        bool direct=legal[pick].Kind==PlayerActionKind.PlayCard && Same(legal[pick].Subject);
        if(direct)_paid=now;
        if(now>_turn)_lateOffers++;
        if(_use!=direct || !direct && legal[pick].Materials?.Any(Same)!=true)return End("mode");
        if(w.State.EffectiveCost(_resource)!=_price)return End("cost");
        if(me.Hand.Count>=w.State.Rules.MaxHandSize)return End("capacity");
        if(w.State.Players[1-seat].Board.Sum(x=>Math.Max(0,x.Attack))>=(me.Leader?.Life??0))
            return End("pressure");
        int next=Array.FindIndex(ranked,j=>!Spent(j));
        if(next<1)return End("forced");
        float current=scores[pick]-scores[ranked[next]];
        if(current>MathF.Min(.18f,_quote+.045f))return End("gap");
        bool fatal;
        V9WorkMeter.IsProposal=true;
        try { fatal=guide.SuggestAction(w,-1,forceSolver:true,proofOnly:true)>=0; }
        finally { V9WorkMeter.IsProposal=false; }
        if(fatal)return End("proof");
        if(guide.ConsultedTactical)throw new InvalidDataException("Private override");
        _held++;_paid=0;
        if(now==_turn)_same++;
        else
        {
            if(now!=_lastDelay){_turns.Add(now);}
            _later++;
        }
        _lastDelay=now;
        return (ranked[next],0);
    }

    public object RenewalReceipt()=>new {renewed_turns=_turns.ToArray(),early=_same,later=_later,
        later_offers=_lateOffers,direct_after=_paid,reason=_reason,quote=_quote};

    // Measurements below are not read by a policy. Bind only through the
    // owner's own observed hand before the point of divergence. Use the
    // destination world's object and entry serial after exact replay.
    public sealed class Use
    {
        private readonly int _seat,_serial;
        private readonly RuntimeEntity _subject;
        private readonly CardDef _def;
        public int turn { get; private set; }
        public string kind { get; private set; } = "";
        public Use(int seat, RuntimeEntity card)
        {
            _seat=seat; _subject=card; _serial=card.EntrySerial; _def=card.Def;
        }
        public bool Trace(V9MatchWorld w,int id)
        {
            if(kind!="" || w.CurrentActor!=_seat)return w.Apply(id);
            var me=w.State.Players[_seat];
            bool Present()=>_serial==_subject.EntrySerial && ReferenceEquals(_def,_subject.Def)
                    && me.Hand.Contains(_subject);
            if(!Present()){ kind="gone";return w.Apply(id); }
            int before=w.State.EventLog.Count;
            int which=w.State.PlayerTurnNumber(_seat);
            bool material=w.CurrentPrompt==null && w.CurrentLegal[id].Materials?.Contains(_subject)==true;
            bool accepted=w.Apply(id);
            if(accepted)
            {
                if(w.State.EventLog.Skip(before).Any(e=>e.Kind==CoreEvent.OnPlay &&
                        e.Subject?.EntityId==_subject.EntityId))
                {kind="played";turn=which;}
                else if(!Present()){kind=material?"material":"left";turn=which;}
            }
            return accepted;
        }
    }
    public Use BindUse(V9MatchWorld source,V9MatchWorld destination)
    {
        int seat=source.CurrentActor;
        var hand=destination.State.Players[seat].Hand;
        int j=source.State.Players[seat].Hand.ToList().FindIndex(Same);
        if(j<0 || j>=hand.Count || hand[j].Def?.CardId!=_face.CardId ||
           destination.CurrentActor!=seat || !Split)
            throw new InvalidDataException("Unbound owned resource");
        return new Use(seat,hand[j]);
    }

    public bool Later(int now)=>_turn<now;
    public bool FirstOfPhase(int now)=>Later(now)?_later==1:_same==1;

    public object Receipt()=>new {voluntary=_use,start=_turn,price=_price,pp=_before,changes=_held,arrived=_at,
        present=_present,offered=_offered,usual=_matched,priority=_priority};
}
