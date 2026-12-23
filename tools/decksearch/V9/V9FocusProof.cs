using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

// Research-only causal intervention. The immutable anchor names an actor's
// previously recorded public observation in a TRAIN start. It cannot be used
// as a policy feature or a label. A mismatch aborts, rather than moving to a
// nicer root. The actor never uses the real opponent's hidden cards.
internal sealed class V9FocusProof
{
    internal sealed record Anchor(int Origin,int Ordinal,int Turn,int Menu,int Pick,int Card,
        int Pp,int Hp,int Foe,string Opening,int[][] Stock);
    private readonly Anchor _origin;
    private readonly V9Debt.Atlas _rule;
    private bool _started,_released;
    private int _id,_entry,_steps,_last;
    private string _why;
    private readonly List<object> _decisions=new();

    internal V9FocusProof(Anchor root,V9Debt.Atlas rule){_origin=root;_rule=rule;}
    internal static Anchor[] Read(string path)
    {
        if(string.IsNullOrEmpty(path)||new FileInfo(path).Length>24000)throw new InvalidDataException("unbound causal anchor");
        var entries=JsonSerializer.Deserialize<Anchor[]>(File.ReadAllBytes(path))??Array.Empty<Anchor>();
        if(entries.Length is <1 or >12||entries.Select(x=>x.Origin).Distinct().Count()!=entries.Length||
           entries.Any(x=>x.Origin is <0 or >=272 || x.Ordinal<1 || x.Menu<2 || (uint)x.Pick>=x.Menu ||
               x.Turn<2 || x.Card<=0||x.Opening?.Length!=64||x.Stock==null||x.Stock.Length>12 ||
               x.Stock.Any(v=>v==null||v.Length!=2)||!x.Stock.Any(v=>v[0]==x.Card&&v[1]==0)))
            throw new InvalidDataException("invalid precommitted causal anchor");
        return entries;
    }
    internal bool QuoteAlternate(V9MatchWorld w,int ordinal,int proof)
    {
        if(w.CurrentLegal==null||w.CurrentPrompt!=null||w.CurrentIsMulligan||w.ActionCount<2)return false;
        if(!_started)
        {
            if(ordinal>_origin.Ordinal)throw new InvalidDataException($"missed archived menu {_origin.Origin}");
            if(ordinal!=_origin.Ordinal)return false;
            if(proof>=0)throw new InvalidDataException("new proof changed natural prefix at anchor");
            return true;
        }
        if(_released)return false;
        if(proof>=0){_released=true;_why="verified-legal-fulfillment";return false;}
        var s=w.State;
        var me=s.Players[w.CurrentActor];var foe=s.Players[1-w.CurrentActor];
        bool still=me.Hand.Any(e=>e.EntityId==_id&&e.EntrySerial==_entry&&s.EffectiveCost(e)==0);
        _last=s.PlayerTurnNumber(w.CurrentActor);
        if(!still||foe.Board.Sum(x=>Math.Max(0,x.Attack))+3>=me.Leader.Life||
           !me.Hand.Any(h=>_rule.Faces.GetValueOrDefault(h.Def?.CardId??0)?.Strike>=0) &&
           !w.OwnVisibleLedger().Any(z=>z.Known&&z.Remaining>0&&_rule.Faces.GetValueOrDefault(z.Card)?.Strike>=0))
        {
            _released=true;_why=still?"conditions-no-longer-support-carry":"physical-material-no-longer-available";
            return false;
        }
        return true;
    }

    internal int Explore(V9MatchWorld w,int raw,int[] ranked,bool first)
    {
        var s=w.State;int u=w.CurrentActor;
        var me=s.Players[u];var foe=s.Players[1-u];var menu=w.CurrentLegal;
        if(first)
        {
            if(_started)throw new InvalidOperationException("duplicate causal anchor");
            var h=me.Hand.Select(e=>(id:e.Def?.CardId??0,price:s.EffectiveCost(e))).Order().ToArray();
            if(_origin.Turn!=s.PlayerTurnNumber(u)||_origin.Menu!=w.ActionCount||_origin.Pick!=raw||
               _origin.Hp!=me.Leader.Life||_origin.Foe!=foe.Leader.Life||_origin.Pp!=s.ReadCounter(u,s.Schema.Counter("pp"))+me.BonusPp||
               !h.SequenceEqual(_origin.Stock.Select(a=>(id:a[0],price:a[1])).Order())||
               menu[raw].Kind!=PlayerActionKind.PlayCard||menu[raw].Subject?.Def?.CardId!=_origin.Card)
                throw new InvalidDataException($"archived observer mismatch: {_origin.Origin}");
            var e=menu[raw].Subject;
            if(s.EffectiveCost(e)!=0)throw new InvalidDataException("archived resource is now different");
            _id=e.EntityId;_entry=e.EntrySerial;_last=_origin.Turn;_started=true;
        }
        if(_released)return raw;
        var pinned=me.Hand.FirstOrDefault(e=>e.EntityId==_id&&e.EntrySerial==_entry);
        if(pinned==null)return raw;
        bool Spends(int j)=> menu[j].Kind==PlayerActionKind.PlayCard&&ReferenceEquals(menu[j].Subject,pinned)||
                             menu[j].Materials?.Contains(pinned)==true;
        if(!Spends(raw))return raw;
        int alt=ranked.Concat(Enumerable.Range(0,menu.Count)).Distinct().Where(i=>i!=raw&&!Spends(i))
            .OrderBy(i=>menu[i].Kind==PlayerActionKind.EndTurn).FirstOrDefault(-1);
        if(alt<0)
        {
            _released=true;_why="no-legal-keeping-alternative";
            return raw;
        }
        _steps++;
        _decisions.Add(new{turn=s.PlayerTurnNumber(u),raw,pick=alt,foe=foe.Leader.Life,
            life=me.Leader.Life,pp=s.ReadCounter(u,s.Schema.Counter("pp"))+me.BonusPp});
        return alt;
    }
    internal bool Started=>_started;
    internal object Receipt()=>new{origin=_origin.Origin,ordinal=_origin.Ordinal,turn=_origin.Turn,final_turn=_last,
        started=_started,released=_released,reason=_why,edits=_steps,decisions=_decisions};
}
