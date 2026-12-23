using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// A relaxed legal continuation can nominate a set of resources. It cannot
// provide the value of that set. The ballot independently replays adversarial
// responses without using this relaxed world, its draw order or its actions.
internal sealed class V8DeferredLine
{
    private readonly Dictionary<int,int> _items=new();
    private readonly HashSet<(int,int)> _seen=new();
    private int _due=-1,_turn=-1,_queries;
    private Dictionary<int,int> _before;
    internal int Due => _due;
    internal int Count => _items.Count;

    // A controlled exchange binds the *difference* between the resource
    // sets. In either arm, identify hand objects spent by its alternative
    // and any new objects produced by the executed operation. Each fork
    // resolves these identities on its own observation, including prompts.
    internal static V8DeferredLine Exchange(V8Wave.Lane lane,PlayerAction alternative)
    {
        var s=lane.Runner.State;
        var line=new V8DeferredLine {
            _turn=s.PlayerTurnNumber(lane.Owner),
            _before=s.Players[lane.Owner].Hand.ToDictionary(c=>c.EntityId,c=>c.Def.CardId)
        };
        line._due=line._turn+2;
        void Note(RuntimeEntity e)
        {
            if(e!=null && line._before.TryGetValue(e.EntityId,out int value))
                line._items[e.EntityId]=value;
        }
        Note(alternative.Subject);
        if(alternative.Materials!=null)foreach(var c in alternative.Materials)Note(c);
        return line;
    }

    internal V8DeferredLine Fork()
    {
        var child=new V8DeferredLine{_due=_due};
        foreach(var pair in _items)child._items.Add(pair.Key,pair.Value);
        return child;
    }
    internal void Retire(V8Wave.Lane lane)
    {
        var hand=lane.Runner.State.Players[lane.Owner].Hand;
        if(_before!=null)
        {
            if(lane.Runner.ActivePlayer==lane.Owner && lane.Runner.State.PlayerTurnNumber(lane.Owner)==_turn)
                foreach(var c in hand)
                    if(!_before.TryGetValue(c.EntityId,out int old) || old!=c.Def.CardId)
                        _items[c.EntityId]=c.Def.CardId;
            if(lane.Runner.PendingChoice==null || lane.Runner.ActivePlayer!=lane.Owner)_before=null;
        }
        if(_items.Count==0)return;
        foreach(var (id,card) in _items.ToArray())
            if(!hand.Any(c=>c.EntityId==id && c.Def.CardId==card))_items.Remove(id);
    }
    private bool Uses(PlayerAction action) =>
        (action.Subject!=null && _items.ContainsKey(action.Subject.EntityId)) ||
        (action.Materials!=null && action.Materials.Any(c=>_items.ContainsKey(c.EntityId)));

    internal void Describe(V8Wave.Lane lane,Span<float> channel)
    {
        if(lane.P!=null || lane.Actor!=lane.Owner)return;
        int t=lane.Runner.State.PlayerTurnNumber(lane.Owner);
        if(_due<=t || _items.Count==0)return;
        for(int k=0;k<lane.Legal.Count;k++)if(Uses(lane.Legal[k]))channel[2*k+1]=_due-t;
    }

    internal void Find(V8Wave.Lane lane,(CardDef Card,double ExpectedCopies)[] prior,
        Dictionary<int,V8Reachability.Profile> profiles,byte[] guide)
    {
        int owner=lane.Owner;
        int t=lane.Runner.State.PlayerTurnNumber(owner);
        if(t>=_due)_items.Clear();
        if(_items.Count>0)return;
        if(t!=_turn){_turn=t;_seen.Clear();_queries=0;}
        var hand=lane.Runner.State.Players[owner].Hand;
        if(_queries>=2 || hand.Count==0 || hand.All(c=>_seen.Contains((c.EntityId,c.Def.CardId))))return;
        if(!lane.Legal.Any(a=>a.Subject!=null && hand.Contains(a.Subject)))return;
        foreach(var c in hand)_seen.Add((c.EntityId,c.Def.CardId));
        _queries++;
        // Different streams from those used to test the proposed plan.
        var world=V8Prospect.Project(lane.Runner,owner,prior,V8Seeds.Mix(941885,t,_queries));
        var objects=hand.ToDictionary(c=>c.EntityId,c=>c.Def.CardId);
        for(int i=0;i<4;i++)
        {
            // Do not invent responses to prompts or manufacture resources.
            var end=Arena.LegalActions(world).FirstOrDefault(a=>a.Kind==PlayerActionKind.EndTurn);
            if(end==null || !world.Execute(end) || world.Phase!=MatchPhase.Playing || world.IsWaitingForInput)return;
            var visible=world.State.Players[owner].Hand;
            foreach(var (id,card) in objects.ToArray())
                if(!visible.Any(c=>c.EntityId==id && c.Def.CardId==card))objects.Remove(id);
            if(objects.Count==0)return;
            if(world.ActivePlayer!=owner)continue;
            int due=world.State.PlayerTurnNumber(owner);
            if(due<=t || due>t+2)return;
            var probe=new V8Wave.Lane(world,lane.Id){Owner=owner};
            if(!probe.Ready())return;
            var check=new V8Reachability(profiles,guide,lane.Id){Consumed=new()};
            check.Propose(probe);
            if(check.Win==0)continue;
            foreach(int id in check.Consumed)
                if(objects.TryGetValue(id,out int card))_items.Add(id,card);
            if(_items.Count>0){_due=due;return;}
        }
    }
}
