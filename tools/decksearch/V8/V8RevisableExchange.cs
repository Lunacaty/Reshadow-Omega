using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V8;

// An R65 plan keeps the visible *difference* made by a move, not an
// action index observed in a speculative rollout. On a new turn even a
// profitable reservation can expire. All choices return to the pilot
// unless the fresh comparison is favorable.
internal sealed partial class V8TerminalNavigator
{
    internal bool Revisable;
    private int _waitChecks,_waitProof,_waitGain,_waitLoss,_waitMiss,
        _revisited,_reauthorized,_abandoned,_spentReview,_ledgerMoves,
        _linkedQueries,_linkedOrders,_linkedWins,_linkedAlive;
    private int _renewedAt=-1,_savedAt=-1;
    private Dictionary<int,int> _beforeChange;
    private readonly Dictionary<int,(Claim Item,int Born)> _carry=new();
    internal object RevisionStats=>!Revisable?null:new {
        controlled=_waitChecks,confirmed=_waitProof,positive=_waitGain,
        negative=_waitLoss,unknown=_waitMiss,reviews=_revisited,
        renewed=_reauthorized,withdrawn=_abandoned,review_worlds=_spentReview,
        changes=_ledgerMoves,observed=_linkedAlive,queries=_linkedQueries,
        offers=_linkedOrders,accepted=_linkedWins
    };

    // A comparison can name an asset the other action would have consumed.
    // It can also make a new one. Learn its identity only after it actually
    // appears, never from a simulated card draw or enemy's view.
    private void Remember(V8Wave.Lane at,int previous,int selected)
    {
        _ledgerMoves++;
        var hand=at.Runner.State.Players[_seat].Hand;
        _savedAt=at.Runner.State.PlayerTurnNumber(_seat);
        _beforeChange=hand.ToDictionary(p=>p.EntityId,p=>p.Def.CardId);
        foreach(var item in hand)
        {
            var c=new Claim(item.EntityId,item.Def.CardId);
            if(Uses(at.Legal[previous],c) && !Uses(at.Legal[selected],c))_carry[c.Id]=(c,_savedAt);
        }
    }
    private void Observe(V8Wave.Lane at)
    {
        // Only finished public actions can produce a commitment.
        if(at.Actor!=_seat || at.P!=null || at.Runner.ActivePlayer!=_seat)return;
        int own=at.Runner.State.PlayerTurnNumber(_seat);
        if(_beforeChange!=null)
        {
            if(own==_savedAt)
                foreach(var item in at.Runner.State.Players[_seat].Hand)
                {
                    var c=new Claim(item.EntityId,item.Def.CardId);
                    if(!_beforeChange.TryGetValue(c.Id,out int old) || old!=c.Card)_carry[c.Id]=(c,own);
                }
            _beforeChange=null;
        }
        if(_carry.Count>0)
            foreach(var v in _carry.Values.ToArray())
                if(own-v.Born>2 || !Present(at,v.Item))_carry.Remove(v.Item.Id);
    }

    private int Link(V8Wave.Lane l,int primary,ReadOnlySpan<float> rank)
    {
        int own=l.Runner.State.PlayerTurnNumber(_seat),index=-1;
        foreach(var v in _carry.Values)
        {
            if(own<=v.Born || !Present(l,v.Item) || Uses(l.Legal[primary],v.Item))continue;
            for(int i=0;i<rank.Length;i++)
                if(Uses(l.Legal[i],v.Item) && (index<0 || rank[i]>rank[index]))index=i;
        }
        return index;
    }
    private bool Review(V8Wave.Lane l,int original,int alternate)
    {
        // Only one review of an actual request to consume the same, still
        // available resource. Ignore speculative futures of the old plan.
        if(_deferTurn==_turn || _renewedAt==_turn)return true;
        _revisited++;_renewedAt=_turn;
        int key=V8Seeds.Mix(_key,_turn,l.Main,72111);
        int e=Math.Max(1,l.View.VisibleEntities.Count);
        var wire=Encode(l);
        var sa=new Move(original,Mark(wire,e,original));
        var sb=new Move(alternate,Mark(wire,e,alternate));
        int better=0,worse=0,missing=0;
        for(int j=0;j<3;j++)
        {
            var deal=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(key,72221,j));
            int seed=V8Seeds.Mix(key,72223,j);
            int old=FinishTrial(deal,seed,new(original,default,0),sa,j);
            int alt=FinishTrial(deal,seed,new(alternate,_defer,1),sb,j);
            _spentReview++;
            if(old<0 || alt<0)missing++;
            else if(alt>old)better++;
            else if(alt<old)worse++;
        }
        if(missing==0 && worse==0 && better>0){_reauthorized++;return true;}
        _abandoned++;
        _defer=default;
        return false;
    }
}
