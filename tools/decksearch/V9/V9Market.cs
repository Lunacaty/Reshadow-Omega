using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

internal sealed partial class V9Maturity
{
    // The trial asks "spend this option or leave it intact?" at *every*
    // recurrence. It is intentionally a rolling decision, not a fixed
    // cooldown. Forecasts themselves use the original policy, avoiding
    // infinite regress. Neither the true result nor either actual future
    // is consulted. Paired estimates and receipts live outside V9Batch.
    internal sealed class Quote
    {
        internal int When, Ordinary, Alternative;
        internal float Price;
        internal bool First;
        internal int[] Order;
        internal readonly double?[] Payoff=new double?[4];
        internal int Resolved;
        internal bool Ready=>Resolved==15;
        internal void Finish(int branch,double? value)
        {
            if((uint)branch>=4 || (Resolved&(1<<branch))!=0 ||
               (value.HasValue && value.Value!=0 && value.Value!=.5 && value.Value!=1))
                throw new InvalidDataException("Repeated or invalid terminal forecast");
            Payoff[branch]=value;
            Resolved|=1<<branch;
        }
        // Never extrapolate an absent, aborted or unpaired world.
        public bool FavorsKeep(float previousGap,double floor)
        {
            if(!Ready || Payoff.Any(x=>x==null))return false;
            var z=Payoff;
            if(z[1].Value<z[0].Value || z[3].Value<z[2].Value)return false;
            double kept=(z[1].Value+z[3].Value)*.5;
            if(kept<.5 || kept<floor)return false;
            // A tie permits intervention only if the original policy also
            // regards the substitute as cheap. Strict dominance can pay for
            // an initially unpopular substitution.
            return z[1].Value>z[0].Value || z[3].Value>z[2].Value ||
                   Price<=MathF.Min(.07f,previousGap+.025f);
        }
    }
    private double _quality;
    private readonly List<object> _quoted=new();
    internal object[] Quotes()=>_quoted.ToArray();

    internal Quote Ask(V9MatchWorld w,int[] ranked,int pick,float[] scores)
    {
        if(_released || scores==null || ranked.Length!=scores.Length || scores.Length!=w.ActionCount ||
           ranked.Length==0 || ranked[0]!=pick || scores.Any(x=>!float.IsFinite(x)) ||
           !ranked.SequenceEqual(Enumerable.Range(0,scores.Length).OrderByDescending(j=>scores[j])) ||
           w.CurrentPrompt!=null || w.CurrentActor!=w.Runner.ActivePlayer || w.MulliganCount!=2)
            throw new InvalidDataException("Invalid price request");
        int seat=w.CurrentActor;
        int now=w.State.PlayerTurnNumber(seat);
        int next;
        if(!Split)
        {
            // Preserve the common initial opportunity window for comparison
            // with the one-move intervention. No limit after entry.
            if(now<1 || now>6)return null;
            var copy=new V9Maturity(true);
            var outcome=copy.Step(w,ranked,pick);
            if(outcome.Free==0)return null;
            next=outcome.Take;
            if(next==pick || outcome.Free!=7)throw new InvalidDataException("Invalid first use");
        }
        else
        {
            if(now<_lastDelay || _resource==null)throw new InvalidDataException("Option clock reversed");
            if(!w.State.Players[seat].Hand.Any(Same)){_reason="gone";_released=true;return null;}
            var actions=w.CurrentLegal;
            bool Used(int i)=>Same(actions[i].Subject)||actions[i].Materials?.Any(Same)==true;
            if(!Used(pick))return null;
            bool direct=actions[pick].Kind==PlayerActionKind.PlayCard && Same(actions[pick].Subject);
            if(now>_turn)_lateOffers++;
            if(_use!=direct || !direct && actions[pick].Materials?.Any(Same)!=true)
            { _reason="different_use";_released=true;return null; }
            next=Array.FindIndex(ranked,j=>!Used(j));
            if(next<0){_reason="no_alternative";_released=true;return null;}
            next=ranked[next];
        }
        return new Quote { When=now,Ordinary=pick,Alternative=next,Order=ranked,First=!Split,
                           Price=scores[pick]-scores[next] };
    }

    internal (int Take,int Free) Settle(V9MatchWorld w,Quote q,bool sharedEntry=false)
    {
        if(q.First==Split || q.When!=w.State.PlayerTurnNumber(w.CurrentActor) || q.Ordinary==q.Alternative ||
           !q.Ready || _released || sharedEntry && !q.First)throw new InvalidDataException("Quote changed");
        bool keep=q.FavorsKeep(q.First ? .045f : _quote, q.First ? 0.0 : _quality-.25);
        _quoted.Add(new {when=q.When, cost=q.Price, arm=q.Payoff, keep, first=q.First, shared=sharedEntry});
        if(!keep)
        {
            _released=true;
            _reason=q.Payoff.Any(x=>x==null)?"incomplete":"repriced";
            return(q.Ordinary,0);
        }
        if(q.First)
        {
            var ret=Step(w,q.Order,q.Ordinary);
            if(ret.Free!=7 || ret.Take!=q.Alternative)throw new InvalidDataException("Changed first offer");
            _quality=(q.Payoff[1].Value+q.Payoff[3].Value)/2;
            _quote=q.Price;_lastDelay=q.When;
            return ret;
        }
        _held++;
        if(q.When==_turn)_same++;
        else
        {
            if(q.When!=_lastDelay)_turns.Add(q.When);
            _later++;
        }
        _lastDelay=q.When;
        return (q.Alternative,0);
    }
}
