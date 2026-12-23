using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V8;

// Training only. All four lanes start with the same draw, both policies,
// decision substreams and seats. Before the first qualifying expenditure
// the lane assignment can affect no action or search. Eligibility is the
// first attempted consumption of an item new/changed since turn opening.
// Exact public subject continuity stays inside the game engine.
internal sealed partial class V8TerminalNavigator
{
    internal int Panel=-1;
    private Dictionary<int,(int Card,int Cost)> _firstInventory;
    private int _openingAt=-1,_requestedWindow,_opportunities,_panelStep=-1,
        _panelTurn=-1,_original=-1,_counteroffer=-1,_changedCost,_fresh,
        _panelExtras,_renewedExtra,_rescue,_lastSkip,_spentLater=-1,
        _arrivalStep=-1,_originalSpent,_slot=-1;
    private Claim _target;
    private bool _resourceGone;
    private ulong _preHash;
    internal object PanelAudit=>Panel<0?null:new
    {
        arm=Panel,eligible=_opportunities,window=_requestedWindow,step=_panelStep,
        turn=_panelTurn,first=_original,alternative=_counteroffer,created=_fresh,
        changed=_changedCost,extra=_panelExtras,later=_renewedExtra,
        superseded=_rescue,last_blocked=_lastSkip,spent=_spentLater,entry_step=_arrivalStep,
        direct=_originalSpent,subject=_slot,pre_hash=_preHash.ToString("x16")
    };

    private void SnapshotWindow(V8Wave.Lane l)
    {
        if(l.Actor!=_seat || l.P!=null || l.Runner.ActivePlayer!=_seat ||
           l.Runner.Phase!=MatchPhase.Playing)return;
        if(_target.Id!=0 && !Present(l,_target))_resourceGone=true;
        if(_openingAt!=_turn)
        {
            _firstInventory=new();
            var state=l.Runner.State;
            foreach(var x in state.Players[_seat].Hand)
                _firstInventory[x.EntityId]=(x.Def.CardId,state.EffectiveCost(x));
            _openingAt=_turn;
            // Entry belongs to the trigger turn; later arm lengths are outcomes.
            if(_panelStep<0)_arrivalStep=l.Main;
            if(_requestedWindow<1)_requestedWindow=1+Math.Max(0,V8Seeds.Mix(_key,101061)%4-1);
        }
    }
    private int PanelExchange(V8Wave.Lane l,int index,int second,out int note)
    {
        note=0;
        if(Panel<0 || Panel>3 || l.Actor!=_seat || l.P!=null || l.Runner.ActivePlayer!=_seat ||
            _openingAt!=_turn || Pick>=0 || l.Runner.IsWaitingForInput)return -1;
        int now=l.Runner.State.PlayerTurnNumber(_seat);
        if(_panelStep>=0)
        {
            if(Settlement)return Joint(l,index,second,now);
            if(_resourceGone || now>=_panelTurn+Panel-1 || !Uses(l.Legal[index],_target))
                return -1;
            int other=NoSpend(l,second,_target);
            if(other<0)return -1;
            if(now>_panelTurn)_renewedExtra++;
            _lastSkip=now;_panelExtras++;
            Pick=other;_planned=true;return other;
        }
        if(l.Main<=_arrivalStep)return -1;
        // The trigger depends only on an action the real policy was about
        // to issue. A subject or any material can be the affected object.
        var state=l.Runner.State;
        foreach(var x in state.Players[_seat].Hand)
        {
            var c=new Claim(x.EntityId,x.Def.CardId);
            if(!Uses(l.Legal[index],c))continue;
            bool exists=_firstInventory.TryGetValue(c.Id,out var before) && before.Card==c.Card;
            if(exists && before.Cost==state.EffectiveCost(x))continue;
            int other=NoSpend(l,second,c);
            if(other<0)continue;
            if(++_opportunities<_requestedWindow)break;
            _panelStep=l.Main;_panelTurn=now;_original=index;_counteroffer=other;
            _changedCost=exists?1:0;_fresh=exists?0:1;
            _target=c;
            _slot=l.View.VisibleEntities.ToList().FindIndex(q=>q.IsSelf && q.Zone=="hand" && q.EntityId==c.Id);
            if(_slot<0)throw new InvalidDataException("Window outside visible hand");
            _preHash=Observation(Encode(l),Math.Max(1,l.View.VisibleEntities.Count),l.Actions.Count);
            note=1;
            if(!Settlement && Panel==0)return -1;
            Pick=other;_planned=true;return other;
        }
        return -1;
    }
    private int NoSpend(V8Wave.Lane l,int second,Claim c)
    {
        if(!Uses(l.Legal[second],c))return second;
        int n=l.Actions.Count;
        Span<float> rank=n<=128?stackalloc float[n]:new float[n];
        TimePolicy.Choose(Encode(l),Math.Max(1,l.View.VisibleEntities.Count),n,default,rank,out _,out _);
        return Other(l,rank,c);
    }
    internal void ObservePanelAction(V8Wave.Lane l,int i)
    {
        if(Settlement && _otherAsset.Id!=0 && !_otherGone && _rightSpent<0 &&
            l.Actor==_seat && l.P==null && Uses(l.Legal[i],_otherAsset))
            _rightSpent=l.Runner.State.PlayerTurnNumber(_seat)-_panelTurn;
        if(Panel<0 || _target.Id==0 || _resourceGone || l.Actor!=_seat || l.P!=null ||
           !Uses(l.Legal[i],_target))return;
        int now=l.Runner.State.PlayerTurnNumber(_seat);
        if(l.Main==_panelStep)_originalSpent++;
        if(_spentLater<0)_spentLater=now-_panelTurn;
        if(now<_panelTurn+(Settlement?2:Panel-1) && Pick>=0 && (!_planned || (Settlement && _lastSkip!=now)))_rescue++;
    }
}
