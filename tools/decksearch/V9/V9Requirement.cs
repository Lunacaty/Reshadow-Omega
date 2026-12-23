using System;
using System.Linq;
using System.Collections.Generic;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

// A public, short-lived resource contract. Not a scalar reward or an action
// script. Re-enumerate all distinct assignments, keep fungible substitutes
// free, release on observed failure, and never bypass the live legal menu.
internal sealed class V9Requirement
{
    private readonly V9AxisCatalog _graph;
    private readonly V9AtlasProfiles _profiles;
    internal bool Enabled {get;}
    private int _started=-1,_version=-1;
    private readonly List<object> _facts=new();
    internal V9Requirement(V9AxisCatalog graph,V9AtlasProfiles profiles,bool persist)
        { _graph=graph;_profiles=profiles;Enabled=persist; }
    private sealed record Pocket(int At,int Price,int Size,int Makes,int Gate,int Strike,bool Return,int Inc,int Choice);
    private sealed record Set(int Source,int Mask,int Payment,int Seats,int Quota,int First,int Gain);
    internal int Check(V9MatchWorld w,int proposed,string motive,out string why)
    {
        why=null;
        var s=w.State;int u=w.CurrentActor;var me=s.Players[u];var them=s.Players[1-u];var legal=w.CurrentLegal;
        if(legal==null || w.CurrentPrompt!=null || w.Runner.ActivePlayer!=u || legal.Count<2 || me.Hand.Count>11)
            return proposed;
        if(_version!=me.ReplacedDeckEpoch){_started=-1;_version=me.ReplacedDeckEpoch;}
        int t=s.PlayerTurnNumber(u);int h=me.Leader.Life;int room=s.Rules.MaxBoardSize-me.Board.Count;
        int pp=s.ReadCounter(u,s.Schema.Counter("pp"))+me.BonusPp;
        int income=Math.Min(s.Rules.MaxPpCap,s.ReadCounter(u,s.Schema.Counter("max_pp"))+1);
        int combo=s.ReadCounter(u,s.Schema.Counter("combo")),spare=s.Rules.MaxHandSize-me.Hand.Count;
        bool live(int i)=>_graph.Scale.Faces.TryGetValue(i,out var f)&&f.Strike>=0;
        int held=me.Hand.Count(x=>live(x.Def?.CardId??0));
        var ledger=w.OwnVisibleLedger().ToArray();
        if(held==0 && (ledger.Any(z=>!z.Known)||!ledger.Any(z=>z.Remaining>0&&live(z.Card)))){_started=-1;return proposed;}
        var threat=them.Board.Sum(x=>(long)Math.Max(x.Attack,0));
        if(threat+3>=h || spare<=0 || motive is "open-face" or "bound-convert" or "defend" or "trade-threat" ||
           legal[proposed].Kind==PlayerActionKind.Attack && (legal[proposed].Target==null || legal[proposed].Target.Zone==ZoneRef.Leader))
            return proposed;
        var stock=new List<Pocket>();
        for(int i=0;i<me.Hand.Count;i++)
        {
            var x=me.Hand[i];int id=x.Def?.CardId??0;
            if(!_graph.Scale.Faces.TryGetValue(id,out var f))continue;
            var g=_profiles.Lookup(id);
            int j=legal.FindIndex(a=>a.Kind==PlayerActionKind.PlayCard && a.Subject==x);
            stock.Add(new(i,Math.Max(0,s.EffectiveCost(x)),f.Size,f.Makes,f.At,f.Strike,f.Recycle,
                (g?.Gift.Length??0)+(g?.Draw??0),j));
        }
        if(!stock.Any(x=>x.Makes>0)){_started=-1;return proposed;}
        int Use(int i)
        {
            var a=legal[i];int mask=0;
            for(int j=0;j<me.Hand.Count;j++)if(
                (a.Kind==PlayerActionKind.PlayCard && a.Subject==me.Hand[j]) || a.Materials?.Contains(me.Hand[j])==true)
                mask|=1<<j;
            return mask;
        }
        List<Set> Plans(bool now)
        {
            var choices=new List<Set>();
            foreach(var c in stock)
            {
                if(c.Makes<=0 || c.Gate<=0 || now && c.Choice<0)continue;
                int n=Math.Max(0,c.Gate-1-(now?combo:0));
                var free=stock.Where(x=>x!=c && x.Strike<0 && x.Makes==0 && !x.Return &&
                                             (!now || x.Choice>=0) && x.Price>0).ToArray();
                if(n>free.Length)continue;
                for(int m=0;m<1<<free.Length;m++)
                {
                    if(System.Numerics.BitOperations.PopCount((uint)m)!=n)continue;
                    int bill=c.Price,slots=c.Size,mask=1<<c.At,first=n==0?c.Choice:-1,incoming=c.Inc;
                    for(int j=0;j<free.Length;j++)if((m&(1<<j))!=0)
                    {
                        var f=free[j];mask|=1<<f.At;bill+=f.Price;slots+=f.Size;incoming+=f.Inc;
                        if(first==-1||f.Choice==proposed)first=f.Choice;
                    }
                    if(bill>(now?pp:income) || slots>room || incoming>spare+n+(now?1:0))continue;
                    choices.Add(new(c.At,mask,bill,slots,n,first,c.Makes));
                }
            }
            return choices;
        }
        int use=Use(proposed);
        var current=Plans(true);
        var next=Plans(false);
        var choice=current.Any()?current:next;
        if(choice.Count==0 && !stock.Any(x=>x.Makes>0 && x.Gate>combo+1 && (use&(1<<x.At))!=0))return proposed;
        var aim=choice.OrderByDescending(x=>x.Gain).ThenBy(x=>x.Payment).ThenBy(x=>x.Seats)
           .ThenByDescending(x=>x.First==proposed).FirstOrDefault();
        int first=proposed;string reason=null;
        if(current.Count>0)
        {
            if(!current.Any(x=>x.First==proposed))
            {
                first=aim.First;
                reason=aim.Quota>0?"lay-foundation":"meet-condition";
            }
        }
        else
        {
            bool Breaks(int i)
            {
                int cost=Use(i);
                if(cost==0)return false;
                if(next.Count>0 && !next.Any(x=>(x.Mask&cost)==0 && x.Gain>=aim.Gain))return true;
                return stock.Any(x=>x.Makes>0 && x.Gate>combo+1 && (cost&(1<<x.At))!=0) &&
                       (next.Count==0 || !next.Any(x=>(x.Mask&cost)==0));
            }
            if(!Breaks(proposed))return proposed;
            // A future upper bound is a reason to try the branch, not an
            // obligation to pass into an immediate threat for lack of a play.
            // Do not pass just to protect a speculative line if the board
            // already threatens a short race or the next draw would overfill.
            int option=Enumerable.Range(0,legal.Count).Where(i=>i!=proposed && !Breaks(i) &&
                     legal[i].Kind is PlayerActionKind.Attack or PlayerActionKind.PlayCard or PlayerActionKind.EndTurn)
                .Where(i=>!stock.Any(x=>x.Choice==i && (x.Strike>=0 || x.Price==0 || x.Return)))
                .Where(i=>legal[i].Kind!=PlayerActionKind.EndTurn || (threat*2<h && spare>1))
                .OrderByDescending(i=>legal[i].Kind==PlayerActionKind.Attack)
                .ThenByDescending(i=>legal[i].Kind==PlayerActionKind.PlayCard &&
                    stock.Any(x=>x.Choice==i && x.Size==0))
                .ThenBy(i=>legal[i].Kind==PlayerActionKind.EndTurn).FirstOrDefault(-1);
            if(option>=0)
            {
                first=option;reason=next.Count>0?"protect-joint-cover":"defer-source";
            }
        }
        if(first==proposed)return proposed;
        if(_started<0)_started=t;
        why="guard-"+reason;
        _facts.Add(new{turn=t,from=_started,reason,motive,cash=pp,combo,room,spare,future=income,open=current.Count,next=next.Count,
            pieces=aim?.Quota+1,bill=aim?.Payment,replaces=proposed,pick=first,original=legal[proposed].Subject?.Def?.CardId??0});
        return first;
    }
    private int _parent,_gate,_obtained,_satisfied,_count,_below,_fulfilled;
    private HashSet<(int,int)> _prior;
    private static HashSet<(int,int)> Stock(V9MatchWorld w,int seat)
    {
        var h=w.State.Players[seat].Hand;
        return h.Where(x=>w.State.EffectiveCost(x)==0).Select(x=>(x.EntityId,x.EntrySerial)).ToHashSet();
    }
    internal void Before(V9MatchWorld w,int pick)
    {
        if(w.CurrentPrompt!=null || w.CurrentLegal==null)return;
        var a=w.CurrentLegal[pick];
        if(a.Kind!=PlayerActionKind.PlayCard ||
           !_graph.Scale.Faces.TryGetValue(a.Subject?.Def?.CardId??0,out var f) || f.Makes==0)return;
        _prior=Stock(w,w.CurrentActor);
        _parent=w.CurrentActor;_gate=f.At;
        _satisfied=w.State.ReadCounter(w.CurrentActor,w.State.Schema.Counter("combo"))+1>=f.At?1:0;
    }
    internal void After(V9MatchWorld w,int us)
    {
        if(_prior==null)return;
        if(us!=_parent || _gate<=0)throw new InvalidOperationException("missing condition");
        _count++;
        if(_satisfied==0)_below++;
        int added=Stock(w,us).Except(_prior).Count();
        if(added>0){_obtained++;if(_satisfied!=0)_fulfilled++;}
        _prior=null;
    }
    internal object Trace()=>new {enabled=Enabled,changes=_facts,played=_count,below=_below,created=_obtained,matched=_fulfilled};
}
