namespace ShadowverseFan.DeckSearch.V8;

// R121. Keep a public inventory diary from one observed own main menu
// to the next. Distinguish a newly acquired action option from an ordinary
// turn-opening draw. Emit hand-position masks only; identities stay local.
internal sealed class V8Cohort
{
    private readonly record struct Seen(int Entity,int Kind);
    private HashSet<Seen> _prior=new();
    private readonly HashSet<Seen> _new=new(),_signed=new();
    private int _turn=-1;
    private Dictionary<int,int> _slots;
    private readonly HashSet<Seen> _just=new();
    internal void Note(V8Wave.Lane l,Dictionary<int,int> slots,Span<float> result)
    {
        if(l.PerspectiveSlot!=0 || l.Actor!=l.Owner || l.P!=null || l.Runner.ActivePlayer!=l.Actor)return;
        int turn=l.View.TurnNumber;
        var now=new HashSet<Seen>();
        foreach(var e in l.View.VisibleEntities)
            if(e.IsSelf && e.Zone=="hand")now.Add(new Seen(e.EntityId,e.CardId));
        if(now.Count!=slots.Count || now.Count>10)throw new InvalidDataException("public inventory width");
        _new.IntersectWith(now);_signed.IntersectWith(now);
        if(turn==_turn)foreach(var key in now)if(!_prior.Contains(key))_new.Add(key);
        _just.Clear();
        if(turn==_turn)foreach(var k in now)if(!_prior.Contains(k))_just.Add(k);
        _turn=turn;_prior=now;_slots=slots;
        int Pack(HashSet<Seen> xs)
        {
            int value=0;foreach(var key in xs)value|=slots[key.Entity];return value;
        }
        int bits=Pack(_new)|(Pack(_signed)<<10)|(1<<20);
        for(int j=0;j<l.Legal.Count;j++)result[2*j+1]=bits;
        // Reuse the second duplicate metadata word to distinguish just
        // issued options from the entire live acquisition history.
        if(l.Legal.Count>=2)result[3]=Pack(_just);
    }
    internal void Bind(int mask)
    {
        if(_new.Count==0 || _signed.Count!=0)throw new InvalidDataException("empty or duplicate cohort");
        if(mask==0){_signed.UnionWith(_new);return;}
        if(mask<0 || mask>1023 || (mask&(mask-1))!=0)throw new InvalidDataException("one live option");
        foreach(var k in _new)if(_slots[k.Entity]==mask)_signed.Add(k);
        if(_signed.Count!=1)throw new InvalidDataException("unsupported hand binding");
    }
}
