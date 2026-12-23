using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V8;

// R67. Nominate a contingent policy *before* its future input exists.
// E.g. "if I later try to use a changed hand object, reconsider it".
// No projected identity, card code, position or hidden hand crosses the
// simulation boundary. The live state supplies the binding, if any.
internal sealed partial class V8TerminalNavigator
{
    internal bool Futures;
    private Dictionary<int,(int Card,int Cost)> _futureAtIssue;
    private int _issuanceTurn,_futureClock,_sameFirst,_futureBindings,
        _prospects,_unexercised,_canceledAtIssue,_newObject,_priceChanged,
        _seenCreators,_examined,_sameIntroduction,_deferredWins,_filtered;
    internal object FutureStats=>!Futures?null:new
    {
        comparisons=_examined,productive=_seenCreators,elided=_filtered,
        proposed_for_reference=_sameIntroduction,issued=_prospects,
        unchanged_first=_sameFirst,triggered=_futureBindings,passed=_unexercised,
        superseded=_canceledAtIssue,created=_newObject,repriced=_priceChanged,
        delay_wins=_deferredWins
    };
    private sealed class ProspectReceipt
    {
        internal bool WouldExercise;
    }
    private Dictionary<int,(int Card,int Cost)> Inventory(V8Wave.Lane l)
    {
        var state=l.Runner.State;
        var m=new Dictionary<int,(int Card,int Cost)>();
        foreach(var x in state.Players[_seat].Hand)
            m[x.EntityId]=(x.Def.CardId,state.EffectiveCost(x));
        return m;
    }
    private Claim ChangeAtSpend(V8Wave.Lane l,int i,
                  Dictionary<int,(int Card,int Cost)> start,out bool appeared)
    {
        appeared=false;
        if(start==null || l.P!=null || l.Actor!=_seat || l.Runner.ActivePlayer!=_seat ||
           i<0 || i>=l.Actions.Count || l.Runner.IsWaitingForInput)return default;
        var state=l.Runner.State;
        foreach(var item in state.Players[_seat].Hand)
        {
            var c=new Claim(item.EntityId,item.Def.CardId);
            if(!Uses(l.Legal[i],c))continue;
            bool newItem=!start.TryGetValue(c.Id,out var entry) || entry.Card!=c.Card;
            if(!newItem && entry.Cost==state.EffectiveCost(item))continue;
            appeared=newItem;
            return c;
        }
        return default;
    }
    private void OfferFuture(V8Wave.Lane l,Experiment option,bool identical)
    {
        _futureAtIssue=Inventory(l);
        _issuanceTurn=_turn;_futureClock=option.Duration;
        _prospects++;if(identical)_sameFirst++;
    }
    private void ExpireFuture(V8Wave.Lane l)
    {
        if(_futureAtIssue==null)return;
        if(_issuanceTurn!=_turn || l.Runner.ActivePlayer!=_seat)
        {
            _futureAtIssue=null;_unexercised++;
        }
        else if(Pick>=0)
        {
            // A proven immediate finish outranks a contingent reservation.
            _futureAtIssue=null;_canceledAtIssue++;
        }
    }
    private int ExerciseFuture(V8Wave.Lane l,int played,int second)
    {
        var held=ChangeAtSpend(l,played,_futureAtIssue,out bool appeared);
        if(held.Id==0)return -1;
        int substitute=NoSpend(l,second,held);
        if(substitute<0)return -1;
        _futureAtIssue=null;_futureBindings++;
        if(appeared)_newObject++;else _priceChanged++;
        _defer=held;_deferTurn=_turn;
        _releaseAt=l.Runner.State.PlayerTurnNumber(_seat)+_futureClock;
        _carry[held.Id]=(held,l.Runner.State.PlayerTurnNumber(_seat));
        _tLater++;Pick=substitute;_planned=true;return Pick;
    }
}
