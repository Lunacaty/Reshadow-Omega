using System;
using System.Collections.Generic;
using ShadowverseFan.DeckSearch.V8;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

// Dynamic obligations, not a reservation of arbitrary card ids. Each proposal
// is a fresh legal witness. Slots are re-filled using public substitutes and
// the authority to switch is never delegated to an inferred future hand.
internal sealed class V9RouteProgram
{
    private readonly V9AxisCatalog _book;
    private readonly bool _retain,_all,_readyOnly;
    internal string Justified {get;private set;}
    private readonly string _requiredAxis;
    internal string ActiveAxis=>_axis;
    private readonly List<object> _updates=new();
    private readonly List<object> _cancels=new();
    private int _version=-1,_origin=-1,_cost,_asked,_bound,_executed,_drops,_keep,_retarget,_spent,_maxSpan;
    private int _releaseTurn=-1,_replyTurn=-1,_ready=-1,_attempts;
    private string _axis;
    private int[] _desired;
    private V9Settlement _execution;
    private sealed record Offer(int Index,string Route,string Purpose,int Stage,int Need,int Other,int Supply,int Value,int[] Target=null);
    private const string Scale="COMBO_SCALING_OTK",Forge="FUSE_SYNTHESIS_AND_COPY_ENGINE",Refresh="SPELLBOOST_CHEAT_AND_DECK_REPLACE";
    public V9RouteProgram(V9AxisCatalog book,bool retain,bool all=false,bool readyOnly=false,string requiredAxis=null)
    {_book=book;_retain=retain;_all=all;_readyOnly=readyOnly;_requiredAxis=requiredAxis;}
    private void Cancel(int turn,string why)
    {
        if(_axis!=null)
        {
            _drops++;
            _cancels.Add(new{turn,why,axis=_axis,started=_origin});
        }
        _axis=null;_execution=null;_desired=null;_releaseTurn=-1;_ready=-1;
    }
    internal void Decline(int turn)=>Cancel(turn,"quote-veto");
    // Bind only the already selected condition family. No forecast's card
    // picks or identities are imported; the live menu recomputes capacity.
    internal void Reconsider(V9MatchWorld w,string prior)
    {
        if(prior==null)return;
        _axis=prior;_origin=w.State.PlayerTurnNumber(w.CurrentActor);
        _version=w.State.Players[w.CurrentActor].ReplacedDeckEpoch;
    }

    internal int Suggest(V9MatchWorld w,int actor,int proof)
    {
        Justified=null;
        int us=w.CurrentActor;
        if(w.MulliganCount!=2 || w.Runner.ActivePlayer!=us)return actor;
        var s=w.State;var me=s.Players[us];var enemy=s.Players[1-us];int turn=s.PlayerTurnNumber(us);
        if(proof>=0){Cancel(turn,"verified-close");return proof;}
        if(!_all && (turn<2 || _cost>=12))return actor;
        int epoch=me.ReplacedDeckEpoch;
        if(_version!=epoch)
        {
            if(_version>=0)
            {
                bool expected=_axis==Refresh && _replyTurn==turn;
                Cancel(turn,expected?"new-pool-ready":"new-pool-replan");
                if(expected)_ready=turn;
            }
            _version=epoch;
        }
        if(w.CurrentPrompt!=null)
        {
            if(_desired!=null && _replyTurn==turn && w.CurrentPrompt.Kind==ChoiceKind.SelectTarget)
            {
                var a=_desired.ToHashSet();_desired=null;
                int best=-1,k=0;
                for(int i=0;i<w.ActionCount;i++)
                {
                    var c=w.CurrentPromptMenu.Choices[i];
                    int n=c.Count(x=>a.Contains(x));if(n>k){k=n;best=i;}
                }
                if(best>=0)return Rebind(best,Forge,k);
            }
            if(_execution?.NeedsChoice==true && _releaseTurn==turn)
            {
                int i=_execution.Maybe(w,actor,out _);
                if(i>=0)return Rebind(i,Scale,1);
            }
            return actor;
        }
        _desired=null;
        if(w.CurrentLegal==null || !_all && turn>12 || w.ActionCount<2)return actor;
        _asked++;
        var live=w.OwnVisibleLedger().ToArray();
        if(live.Any(x=>!x.Known)){Cancel(turn,"ledger");return actor;}
        var actions=w.CurrentLegal;
        int pp=s.ReadCounter(us,s.Schema.Counter("pp"))+me.BonusPp;
        int cap=Math.Min(s.Rules.MaxPpCap,s.ReadCounter(us,s.Schema.Counter("max_pp"))+2);
        int room=s.Rules.MaxBoardSize-me.Board.Count;
        int hp=me.Leader.Life,goal=enemy.Leader.Life;
        long pressure=enemy.Board.Sum(x=>(long)Math.Max(0,x.Attack));
        if(pressure>=hp || me.Hand.Count>=s.Rules.MaxHandSize)
        {Cancel(turn,pressure>=hp?"exposed":"hand-pressure");return actor;}
        var menu=Enumerable.Range(0,actions.Count).ToArray();
        var rank=menu.OrderBy(i=>i==actor?0:1).ToArray();
        int[] FaceList=menu.Where(i=>actions[i].Kind==PlayerActionKind.Attack &&
            (actions[i].Target==null || actions[i].Target.Zone==ZoneRef.Leader)).ToArray();
        if(FaceList.Any(i=>actions[i].Subject?.Attack>=goal))
        {Cancel(turn,"cash-window");return actor;}
        var hand=me.Hand.Where(x=>x.Def!=null).ToArray();
        int Id(RuntimeEntity h)=>h?.Def?.CardId??-1;
        int Cost(RuntimeEntity h)=>Math.Max(0,s.EffectiveCost(h));
        bool Spends(int i,RuntimeEntity h)=>h!=null && (actions[i].Subject==h &&
             actions[i].Kind is PlayerActionKind.PlayCard or PlayerActionKind.FuseCards ||
             actions[i].Materials?.Contains(h)==true);
        int At(RuntimeEntity h)=>actions.FindIndex(a=>a.Subject==h && a.Kind==PlayerActionKind.PlayCard);
        int Rem(Func<int,bool> f)=>live.Where(x=>x.Remaining>0 && f(x.Card)).Sum(x=>x.Remaining);
        var list=new List<Offer>();
        void Protect(string axis,string why,RuntimeEntity[] pieces,int gap,int reserve)
        {
            // Find alternatives that really preserve all required instances;
            // same-faced cards are not substituted at a fictitious price.
            if(!pieces.Any(h=>Spends(actor,h)))return;
            foreach(int j in menu)
            {
                var a=actions[j];
                if(j==actor || pieces.Any(h=>Spends(j,h)) || a.Kind==PlayerActionKind.UseExtraPp ||
                    a.Kind==PlayerActionKind.FuseCards || a.Kind==PlayerActionKind.EndTurn && pressure*2>=hp)continue;
                int priority=a.Kind==PlayerActionKind.Attack?4:a.Kind==PlayerActionKind.PlayCard?3:
                    a.Kind==PlayerActionKind.EndTurn?1:2;
                list.Add(new(j,axis,why,1,gap,pieces.Length,reserve,priority));
            }
        }
        // Unconditional actual card-price reset behind a named replacement.
        // The replacement itself is NOT presumed to have drawn any payoff.
        var change=hand.Where(h=>_book.Replace.Contains(Id(h))).OrderBy(Cost).ToArray();
        var refill=hand.Where(h=>_book.Refresh.Contains(Id(h))).OrderBy(Cost).ToArray();
        if(refill.Length>0)
        {
            int av=Rem(_book.Replace.Contains);
            if(_ready==turn || epoch>0 && change.Length==0)
            {
                foreach(var h in refill)if(At(h)is int j && j>=0)
                    list.Add(new(j,Refresh,"use-new-pool",4,0,refill.Length,0,1));
            }
            else if(change.Length+av>0)
            {
                int gap=change.Length==0?1:Cost(refill[0])+Cost(change[0])-pp;
                foreach(var h in change)
                {
                    int j=At(h);
                    if(j>=0 && Cost(h)+Cost(refill[0])<=pp)
                        list.Add(new(j,Refresh,"replace-then-refresh",3,0,refill.Length,av,1));
                }
                if(gap>0)
                {
                    if(refill.Length==1)Protect(Refresh,"save-refresh",refill,gap,Rem(_book.Refresh.Contains));
                    if(change.Length==1 && gap>1)
                        Protect(Refresh,"wait-discount",change,gap,Rem(_book.Replace.Contains));
                    if(_retain && _axis==Refresh && gap==1 && change.Length>0)
                        foreach(int i in menu.Where(i=>actions[i].Kind==PlayerActionKind.UseExtraPp))
                            list.Add(new(i,Refresh,"bridge-budget",2,1,refill.Length,av,1));
                }
            }
        }
        // Producer and consumer are separate physical resources. Match the
        // compiler's real trait/kind/cost filter, not all generated followers.
        var consumers=hand.Concat(me.Board).Where(h=>_book.Copies.ContainsKey(Id(h))).ToList();
        if(consumers.Count>0)
        {
            var fusions=menu.Where(i=>actions[i].Kind==PlayerActionKind.FuseCards)
                .Select(i=>(j:i,key:_book.Product(actions[i],s))).Where(z=>z.key>0).ToArray();
            foreach(var x in consumers)
            foreach(var use in _book.Copies[Id(x)])
            {
                int j=menu.FirstOrDefault(i=>actions[i].Subject==x && (use.Trigger switch{
                    CoreEvent.OnPlay=>actions[i].Kind==PlayerActionKind.PlayCard,
                    CoreEvent.OnEvolve=>actions[i].Kind==PlayerActionKind.Evolve,
                    CoreEvent.OnSuperEvolve=>actions[i].Kind==PlayerActionKind.SuperEvolve,_=>false}),-1);
                if(use.Trigger==CoreEvent.OnPlay && !me.Hand.Contains(x))continue;
                if(use.Trigger!=CoreEvent.OnPlay && !me.Board.Contains(x) && !me.Hand.Contains(x))continue;
                var current=_book.Live(use,s,us).Where(h=>h!=x).ToArray();
                int demand=Math.Max(1,use.Filter.Count is {Op:NumOp.Const} n?n.Value:1);
                int need=Math.Max(0,demand-current.Length);
                if(j>=0 && current.Length>0 && room>(use.Trigger==CoreEvent.OnPlay && x.Def.Kind==CardKind.Follower?1:0))
                    list.Add(new(j,Forge,"copy",3,need,current.Length,0,current.Length,current.Select(h=>h.EntityId).ToArray()));
                if(current.Length==0 || _retain && _axis==Forge && need>0)
                {
                    foreach(var f in fusions)
                    {
                        if(Spends(f.j,x)||current.Any(h=>Spends(f.j,h))||!_book.MayCopy(use,f.key))continue;
                        // Prefer a way of filling the missing role that uses
                        // fewer materials. Never grant a reward for fusing.
                        list.Add(new(f.j,Forge,"fill-copy-slot",2,need,current.Length,0,-actions[f.j].Materials.Count));
                    }
                    if(current.Length==0 && consumers.Count==1 && fusions.Length>0)
                        Protect(Forge,"save-consumer",new[]{x},1,Rem(_book.Copies.ContainsKey));
                }
                if(current.Length>0 && actions[actor].Kind==PlayerActionKind.FuseCards &&
                   current.All(h=>Spends(actor,h)))
                    Protect(Forge,"save-operand",current,need,0);
            }
        }
        // Use the rule-derived guarded producer and distinct resource
        // accounting. The release controller rebinds legal targets each step.
        bool Role(int id)=>_book.Scale.Faces.TryGetValue(id,out var f)&&f.Strike>=0;
        if(hand.Any(x=>Role(Id(x))) || me.Board.Any(x=>Role(Id(x))) || Rem(Role)>0)
        {
            var request=_book.Scale.Examine(w,rank);
            if(request!=null && request.Kind!="cash")
                list.Add(new(request.Alt,Scale,request.Kind,request.Kind=="unlock"?2:1,
                    Math.Max(0,request.Needed-request.Counter),request.Keep.Steps,Rem(Role),request.Keep.Damage));
            // Re-observe price/slots. Release without a symbolic proof is
            // an experiment only and is deliberately measured separately.
            var pool=hand.Select((h,i)=>new V9Debt.Atlas.Unit(_book.Scale.Faces.GetValueOrDefault(Id(h)),Cost(h),i))
                .Where(u=>u.F!=null).ToList();
            var now=V9Debt.Atlas.Capacity(pool,pp,room,s.ReadCounter(us,s.Schema.Counter("combo")),null);
            var later=V9Debt.Atlas.Capacity(pool,cap,room,0,null);
            int open=FaceList.GroupBy(k=>actions[k].Subject).Sum(g=>Math.Max(0,g.Key?.Attack??0));
            if(now.Strikes>0 && now.Damage+open>=goal ||
                _retain && _axis==Scale && now.Strikes>0 &&
                now.Damage>=later.Damage && (now.Loop || now.Strikes>1 || pressure*2>=hp) ||
                _releaseTurn==turn && _execution!=null)
            {
                _execution??=new V9Settlement(_book.Scale,2);
                int j=_execution.Maybe(w,actor,out _);
                if(j>=0){_releaseTurn=turn;list.Add(new(j,Scale,"convert",4,
                    Math.Max(0,goal-now.Damage-open),now.Steps,Rem(Role),now.Damage));}
            }
            if(_retain && _axis==Scale && _releaseTurn!=turn && later.Strikes>0 &&
               pressure*2<hp && later.Damage>now.Damage && open+now.Damage<goal)
            {
                var reduced=pool.Where(x=>!Spends(actor,hand[x.Pos])).ToList();
                int lost=later.Damage-V9Debt.Atlas.Capacity(reduced,cap,room,0,null).Damage;
                if(lost>0)
                {
                    foreach(int i in menu.Where(i=>i!=actor))
                    {
                        if(actions[i].Kind is PlayerActionKind.UseExtraPp or PlayerActionKind.FuseCards)continue;
                        var after=pool.Where(x=>!Spends(i,hand[x.Pos])).ToList();
                        if(V9Debt.Atlas.Capacity(after,cap,room,0,null).Damage<later.Damage)continue;
                        list.Add(new(i,Scale,"guard-capacity",1,goal-now.Damage,lost,Rem(Role),
                            actions[i].Kind==PlayerActionKind.EndTurn?0:1));
                    }
                }
            }
        }
        if(_readyOnly)list.RemoveAll(x=>x.Stage<3);
        if(_requiredAxis!=null)list.RemoveAll(x=>x.Route!=_requiredAxis);
        if(list.Count==0)
        {
            if(_axis==Scale && !hand.Any(x=>Role(Id(x))) && !me.Board.Any(x=>Role(Id(x))) && Rem(Role)==0 ||
               _axis==Refresh && refill.Length==0 || _axis==Forge && consumers.Count==0)
                Cancel(turn,"no-route");
            return actor;
        }
        _attempts++;
        // The persistent policy binds a *condition*, never a hand position.
        var q=list.OrderByDescending(a=>a.Stage)
             .ThenByDescending(a=>_retain && _axis==a.Route).ThenByDescending(a=>a.Value)
             .ThenByDescending(a=>a.Index==actor).ThenBy(a=>a.Index).First();
        if(q.Route!=_axis){if(_axis!=null){_retarget++;Cancel(turn,"retarget");}_origin=turn;_axis=q.Route;}
        else if(_origin<turn)_keep++;
        int span=turn-_origin;_maxSpan=Math.Max(_maxSpan,span);
        if(q.Stage>=3)_executed++;
        if(q.Target!=null){_desired=q.Target;_replyTurn=turn;}
        if(q.Route==Refresh && q.Stage==3)_replyTurn=turn;
        Justified=q.Purpose;
        if(actor!=q.Index)_cost++;
        _bound++;
        _updates.Add(new{turn,epoch,axis=q.Route,why=q.Purpose,phase=q.Stage,span,original=actor,selected=q.Index,
             need=q.Need,current=q.Other,substitutes=q.Supply,capacity=q.Value,
             legal=actions.Count,nominated=list.Select(a=>a.Index).Distinct().Count()});
        if(!_retain)_axis=null;
        return q.Index;
        int Rebind(int j,string why,int n)
        {
            Justified="rebind";
            if(j!=actor)_cost++;
            _spent++;
            _updates.Add(new{turn,epoch,axis=why,why="rebind",phase=4,span=Math.Max(0,turn-_origin),original=actor,selected=j,
               need=0,current=n,substitutes=0,capacity=0,legal=w.ActionCount,nominated=1});
            return j;
        }
    }
    internal object Report(int parent,int role)=>new{parent,role,persistent=_retain,edits=_cost,attempts=_attempts,
        queries=_asked,orders=_bound,replies=_spent,converted=_executed,retarget=_retarget,
        retained=_keep,max_span=_maxSpan,aborted=_drops,changes=_updates,cancels=_cancels};
}
