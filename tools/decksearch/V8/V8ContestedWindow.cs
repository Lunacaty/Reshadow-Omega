using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V8;

// R69. Intervene on a real attempted irreversible use of a resource
// produced or modified on this turn. In contrast to R67 the event has
// already happened and the first action under test consumes that object.
// Both sides of each continuation may recover a terminal program before
// the evaluator declares the preparation a waste.
internal sealed partial class V8TerminalNavigator
{
    internal bool ContestedWindow;
    internal V8TransactionMap QueryMap;
    private int _relevant,_extraApproved,_extraReserved,_extraLast=-1,
        _narrowed,_extraInference,_extraFirst=-1,_extraOnset=-1;
    private Claim _contested;
    private int _contractCalls,_overlap,_introduced,_altered,
        _internalGames,_internalQueries,_internalStates,_internalOwner,
        _internalAgainst,_internalApplied,_internalRenewals,_internalReplaced;
    internal object WindowStats=>!SecondPass && !ContestedWindow && QueryMap==null?null:new
    {
        calls=_contractCalls,offered=_overlap,appeared=_introduced,
        scored=_relevant,declined=_narrowed,accepted=_extraApproved,held=_extraReserved,
        first=_extraFirst,onset=_extraOnset,inner_rollouts=_extraInference,
        changed=_altered,simulations=_internalGames,attempted=_internalQueries,
        states=_internalStates,owner=_internalOwner,opponent=_internalAgainst,
        moves=_internalApplied,repairs=_internalRenewals,canceled=_internalReplaced
    };
    private bool AtWindow(V8Wave.Lane l,int actor,ref int other)
    {
        if(l.Main<=_arrivalStep || _openingAt!=_turn || _contractCalls>=2 || _extraLast==_turn)return false;
        var item=ChangeAtSpend(l,actor,_firstInventory,out bool appeared);
        if(item.Id==0)return false;
        _overlap++;
        int alt=NoSpend(l,other,item);
        if(alt<0)return false;
        if(QueryMap!=null)
        {
            _relevant++;
            int e=Math.Max(1,l.View.VisibleEntities.Count);
            if(QueryMap.Score(Encode(l),e,actor,alt)<QueryMap.Cut)
                {_narrowed++;return false;}
        }
        _extraLast=_turn;_contractCalls++;
        if(appeared)_introduced++;else _altered++;
        other=alt;_contested=item;
        return true;
    }

    // R71. Only use the spare query after the ordinary controller's
    // slot has elapsed. In its absence the two arms are identical.
    private int Reconsider(V8Wave.Lane l,int actor,int second,out int record)
    {
        record=0;
        if(QueryMap==null || !AtWindow(l,actor,ref second))return -1;
        int e=Math.Max(1,l.View.VisibleEntities.Count);
        int seed=V8Seeds.Mix(_key,_turn,l.Main,723551);
        var now=new Experiment(actor,default);
        var reference=new Move(actor,Mark(Encode(l),e,actor));
        _tSeen++;_tCalls++;
        int rounds=_tRolls;
        ContestedWindow=true;
        try
        {
            int answer=CompareMenu(l,second,seed,now,reference,out record);
            if(answer>=0)
            {
                _extraApproved++;
                if(_extraFirst<0){_extraFirst=l.Main;_extraOnset=l.Runner.State.PlayerTurnNumber(_seat);}
                if(_defer.Id!=0)_extraReserved++;
            }
            return answer;
        }
        finally
        {
            _extraInference+=_tRolls-rounds;
            ContestedWindow=false;
        }
    }

    private sealed class InnerPolicy
    {
        private readonly V8TerminalNavigator _owner;
        private readonly V8TerminalNavigator[] _sides=new V8TerminalNavigator[2];
        private readonly int _key;
        internal InnerPolicy(V8TerminalNavigator parent,int seed)
        {
            _owner=parent;_key=seed;parent._internalGames++;
        }
        internal bool Issue(V8Wave.Lane l,out int proposal)
        {
            proposal=-1;
            int a=l.Actor;
            if(a!=l.Runner.ActivePlayer || (uint)a>1)return false;
            // No strategy or comparison calls inside this object. In
            // particular this is not recursive information-set search.
            var p=_sides[a]??=new V8TerminalNavigator(_owner._model,_owner._encoder,
                _owner._pool,a,Math.Min(6,_owner._budget),V8Seeds.Mix(_key,85117,a))
                {TimePolicy=_owner.TimePolicy,Adaptive=true};
            int old=p._adaptCalls,states=p._adaptNodes,
                receipts=p._adaptAccepted,renew=p._adaptRenewed;
            if(p._turn!=l.Runner.TurnNumber)
            {
                p._turn=l.Runner.TurnNumber;p._liveContinuation=null;
            }
            p.Pick=-1;
            if(p._liveContinuation!=null)p.ContinueAdaptive(l);
            if(p.Pick<0 && p._adaptCalls<2)p.TryAdaptive(l);
            _owner._internalQueries+=p._adaptCalls-old;
            _owner._internalStates+=p._adaptNodes-states;
            _owner._internalRenewals+=p._adaptRenewed-renew;
            if(a==_owner._seat)_owner._internalOwner+=p._adaptAccepted-receipts;
            else _owner._internalAgainst+=p._adaptAccepted-receipts;
            proposal=p.Pick;
            if(proposal<0)return false;
            _owner._internalApplied++;
            return true;
        }
    }
}
