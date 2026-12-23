using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

// Counts follow receipts, not physical survivors. A public departure constrains
// each possible group but does not tell us which hidden card was actually used.
internal sealed class V9HandEvidence
{
    internal readonly record struct Cohort(int Origin,int Turn,int Spells,int Low,int High);
    private readonly List<Cohort> _groups=new();
    private readonly Dictionary<int,int> _returns=new(), _replayed=new();
    private int _spells;
    internal bool Inserted {get; private set;}
    internal int ReplayCredit(int face)=>_replayed.GetValueOrDefault(face);
    internal V9HandEvidence Clone()
    {
        var c=new V9HandEvidence{_spells=_spells,Inserted=Inserted};
        c._groups.AddRange(_groups);
        foreach(var e in _returns) c._returns.Add(e.Key,e.Value);
        foreach(var e in _replayed) c._replayed.Add(e.Key,e.Value);
        return c;
    }
    internal void Opening(int count,int redraw)
    {
        _groups.Clear();
        if(count>redraw) _groups.Add(new(1,0,0,count-redraw,count-redraw));
        if(redraw>0 && redraw<=count) _groups.Add(new(2,0,0,redraw,redraw));
    }
    internal void Observe(BattleState state,int seat,int start,int leaving,int barrier)
    {
        var foe=state.Players[seat];
        int hand=foe.Hand.Count;
        for(int k=_groups.Count-1;k>=0;k--)
        {
            var g=_groups[k]; int hi=Math.Min(hand,g.High);
            if(hi==0) _groups.RemoveAt(k);
            else _groups[k]=g with {Low=Math.Clamp(g.Low-leaving,0,hi),High=hi};
        }
        // Pair event types *within a single arrival*, never across concealed intervals.
        for(int i=start;i<state.EventLog.Count;i++)
        {
            var e=state.EventLog[i];
            if(e==null || e.PlayerId!=seat) continue;
            if(e.Kind==CoreEvent.OnDeckReplaced) Inserted=false;
            if(e.Kind==CoreEvent.OnAddToDeck) Inserted=true;
            if(e.Kind==CoreEvent.OnReturnToHand && e.Subject?.Snapshot is { CardId:>0 } face)
                _returns[face.CardId]=_returns.GetValueOrDefault(face.CardId)+1;
            if(e.Kind==CoreEvent.OnPlay && e.Subject?.Snapshot is { } play)
            {
                if(play.Kind==CardKind.Spell) _spells++;
                if(_returns.GetValueOrDefault(play.CardId)>0)
                {
                    _returns[play.CardId]--;
                    _replayed[play.CardId]=_replayed.GetValueOrDefault(play.CardId)+1;
                }
            }
            if(hand==0 || e.Kind!=CoreEvent.OnAddToHand || e.Subject is not { } card) continue;
            int origin=4; // public addition, source not inferred from the concealed definition
            for(int j=start;j<state.EventLog.Count;j++)
            {
                var evt=state.EventLog[j];
                if(evt?.PlayerId!=seat || evt.Subject is not { } r ||
                   r.EntityId!=card.EntityId || r.EntrySerial!=card.EntrySerial) continue;
                if(evt.Kind==CoreEvent.OnReturnToHand){origin=5;break;}
                if(evt.Kind==CoreEvent.OnDraw){origin=3;break;}
                if(evt.Kind==CoreEvent.OnDeckToHand) origin=6;
            }
            int turn=state.PlayerTurnNumber(seat);
            int n=_groups.FindIndex(g=>g.Origin==origin && g.Turn==turn && g.Spells==_spells);
            var before=n<0 ? new Cohort(origin,turn,_spells,0,0) : _groups[n];
            var after=before with {Low=Math.Min(hand,before.Low+(i>barrier ? 1:0)), High=Math.Min(hand,before.High+1)};
            if(n<0) _groups.Add(after); else _groups[n]=after;
        }
    }
    internal void Append(List<V9PublicState.Fact> rows,int turn)
    {
        foreach(var g in _groups)
            rows.Add(new(V9PublicState.Role.Cohort,-1,false,N:g.Origin,F0:g.Low/9f,F1:g.High/9f,
                F2:Math.Max(0,turn-g.Turn)/12f,F3:(_spells-g.Spells)/15f));
    }
}
