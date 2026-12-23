using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// A route is a revocable search option, not a card reservation or a score
// bonus. The real game never inherits the sampled deal or a hidden binding.
internal sealed class V9LiveCampaign
{
    internal const int PlyCap=36, TurnDepth=2, ContinuationLength=5, ShadowProofBudget=12;
    internal sealed record Move(int Pick,string Axis,string Why,int Focus=0);
    internal sealed record Witness(string Root,int Pick);
    private readonly V9AxisCatalog _catalog;
    private readonly V9AtlasProfiles _book;
    private readonly V9Assembly _assembly;
    private readonly V9Requirement _requirement;
    private readonly V9StrategicAtlas _strategic;
    private readonly Queue<Witness> _witness=new();
    private readonly List<object> _decisions=new();
    private string _axis;
    private int _focus,_foeEpoch=-1,_lastThreat=-1,_answers;
    private bool _quoteAgain;
    private int _resourceReprices,_stockTurn=-1;
    private Dictionary<(int,int),int> _stock=new();
    private bool IsMaterial(RuntimeEntity e,int price)
    {
        int id=e.Def?.CardId??0;
        if(id<=0)return false;
        return _axis switch
        {
            V9AtlasProfiles.Combo=>_catalog.Scale.Faces.TryGetValue(id,out var f)&&
                (f.Strike>=0||f.Makes>0||f.Recycle||price==0),
            V9AtlasProfiles.Forge=>_catalog.Products.Contains(id)||_catalog.Copies.ContainsKey(id),
            V9AtlasProfiles.Refresh=>_catalog.Refresh.Contains(id)||_catalog.Replace.Contains(id),
            V9StrategicAtlas.Develop=>id==_focus||_strategic.ConnectsMaterial(id,_focus),
            _=>false
        };
    }
    private static bool AddedOrDiscounted(Dictionary<(int,int),int> before,Dictionary<(int,int),int> after)=>
        after.Any(r=>!before.TryGetValue(r.Key,out int old)||r.Value<old);
    private void TrackStock(V9MatchWorld w,bool mayReprice)
    {
        int t=Turn(w);
        var hand=w.State.Players[w.CurrentActor].Hand;
        var now=_axis!=null?hand.Select(x=>(entity:x,cost:Math.Max(0,w.State.EffectiveCost(x))))
            .Where(x=>IsMaterial(x.entity,x.cost)).ToDictionary(x=>(x.entity.EntityId,x.entity.EntrySerial),x=>x.cost):
            new Dictionary<(int,int),int>();
        if(mayReprice&&_axis!=null&&_stockTurn==t&&_turn==t&&_answers<2&&
           AddedOrDiscounted(_stock,now))
        {
            _witness.Clear();_quoteAgain=true;_resourceReprices++;
            _decisions.Add(new{turn=t,kind="reprice",axis=_axis,reason="new-or-discounted-observed-plan-material"});
        }
        _stock=now;_stockTurn=t;
    }
    internal static void MaterialSmoke()
    {
        var stock=new Dictionary<(int,int),int>{{(1,2),3}};
        if(AddedOrDiscounted(stock,new(){{(1,2),4}})||AddedOrDiscounted(stock,new())||
           !AddedOrDiscounted(stock,new(){{(1,2),2}})||!AddedOrDiscounted(stock,new(){{(2,3),3}}))
            throw new InvalidOperationException("material reprice cannot distinguish a new witness from loss or cost increase");
    }
    private V9PublicState.DeckHypothesis[] _opponents=Array.Empty<V9PublicState.DeckHypothesis>();
    private int _epoch=-1,_mulligan,_turn=-1,_own=-1;
    private bool _hadMulligan;
    private long _clock;
    private int _clockTurn;
    private readonly List<double> _turnMs=new();
    internal void StartDecision(V9MatchWorld w)
    {
        if(_clock!=0)return;
        _clock=Stopwatch.GetTimestamp();
        _clockTurn=Turn(w);
    }
    internal void EndDecision(V9MatchWorld w)
    {
        if(_clock==0)return;
        if(!w.Stopped && w.Runner.ActivePlayer==_own && _clockTurn>0 &&
           w.State.PlayerTurnNumber(_own)==_clockTurn)return;
        _turnMs.Add(Stopwatch.GetElapsedTime(_clock).TotalMilliseconds);
        _clock=0;
    }
    private int _opened,_held,_switch,_drop,_continued,_exact,_miss,_plotted,_openChanged,_checkpoints,_practice,_courseFollow;
    private readonly List<object> _contract=new();
    private readonly int _course;
    internal static bool IsPreparation(Move m)=>m!=null &&
        (m.Why.StartsWith("guard-",StringComparison.Ordinal)||m.Why=="create-matching-trigger-entity"||
         m.Axis is V9AtlasProfiles.Forge or V9AtlasProfiles.Refresh);
    internal bool CanPractice(V9MatchWorld w)
    {
        if(_course<2||_practice>=5||w.CurrentLegal==null||w.CurrentIsMulligan)return false;
        var own=w.State.Players[w.CurrentActor];var foe=w.State.Players[1-w.CurrentActor];
        return own.Leader.Life>foe.Board.Sum(x=>Math.Max(0,x.Attack))+3 &&
               own.Hand.Count<w.State.Rules.MaxHandSize;
    }

    internal V9LiveCampaign(V9AxisCatalog catalog,V9AtlasProfiles book,V9Assembly assembly,V9StrategicAtlas strategic,int course=0)
    {
        _catalog=catalog;_book=book;_assembly=assembly.Fork();_strategic=strategic;_course=course;
        _requirement=new V9Requirement(catalog,book,true);
    }
    internal bool CanOpen(V9MatchWorld w)=>w.CurrentIsMulligan?!_hadMulligan:
        w.CurrentLegal!=null && w.MulliganCount==2 && (Turn(w)!=_turn||_answers<2&&_quoteAgain);
    private static int Turn(V9MatchWorld w)=>w.CurrentIsMulligan?0:w.State.PlayerTurnNumber(w.CurrentActor);
    internal void Open(V9MatchWorld w)
    {
        Observe(w);
        if(!CanOpen(w))throw new InvalidOperationException("route quote already opened at this decision boundary");
        if(w.CurrentIsMulligan){_mulligan++;_hadMulligan=true;}
        else
        {
            if(_turn!=Turn(w))_answers=0;
            _turn=Turn(w);_answers++;_quoteAgain=false;
        }
        _opponents=w.OpponentHypotheses();
        _opened++;
        _witness.Clear();
    }

    private void Observe(V9MatchWorld w)
    {
        if(_own<0)_own=w.CurrentActor;
        if(w.CurrentActor!=_own)throw new InvalidOperationException("wrong actor for route memory");
        if(w.CurrentIsMulligan)return;
        var my=w.State.Players[_own];var other=w.State.Players[1-_own];
        int epoch=my.ReplacedDeckEpoch,foeEpoch=other.ReplacedDeckEpoch;
        int threat=other.Board.Sum(t=>Math.Max(0,t.Attack));
        int band=my.Leader.Life<=threat?2:my.Leader.Life<=2*threat?1:0;
        if(_epoch>=0 && _epoch!=epoch)
        {Cancel(w,"own deck changed");_quoteAgain=true;}
        if(_foeEpoch>=0 && _foeEpoch!=foeEpoch)
        {Cancel(w,"opponent deck changed");_quoteAgain=true;}
        if(_lastThreat>=0&&_lastThreat!=band)
        {_witness.Clear();_quoteAgain=true;}
        _epoch=epoch;_foeEpoch=foeEpoch;_lastThreat=band;
        if(_course is not (3 or 6))TrackStock(w,true);
    }

    private void Cancel(V9MatchWorld w,string reason)
    {
        _witness.Clear();
        if(_axis==null)return;
        _decisions.Add(new{turn=Turn(w),kind="abandon",axis=_axis,reason});
        _drop++;
        _axis=null;_focus=0;_stock.Clear();_stockTurn=-1;
    }

    internal int Continue(V9MatchWorld w,int verified)
    {
        Observe(w);
        if(verified>=0)
        {
            Cancel(w,"verified-outcome");_exact++;
            return -1;
        }
        if(w.CurrentIsMulligan || w.ActionCount<=1 || _witness.Count==0)return -1;
        var item=_witness.Peek();
        if(item.Root!=Key(w) || (uint)item.Pick>=w.ActionCount)
        {
            _witness.Clear();_miss++;
            return -1;
        }
        _witness.Dequeue();_continued++;
        return item.Pick;
    }

    // Reprice both alternatives with the same controller and scenario budget.
    // Existing intent is only a nomination preference, never a bonus in Q.
    private Move Commitment(V9MatchWorld w,int raw,int[] rank,string route)
    {
        if(_course!=5||route!=V9AtlasProfiles.Combo)return null;
        var q=V9CarryRoute.Propose(w,_catalog.Scale,raw,rank);
        return q!=null?new Move(q.Pick,route,"guard-joint-future-capacity"):null;
    }
    internal int ContinueCourse(V9MatchWorld w,int raw)
    {
        if(_course!=5||_axis!=V9AtlasProfiles.Combo||_courseFollow>=12)return raw;
        var q=V9CarryRoute.Propose(w,_catalog.Scale,raw,new[]{raw});
        if(q==null)return raw;
        _courseFollow++;
        _contract.Add(new{turn=Turn(w),raw,chosen=q.Pick,keep=q.Keep,spend=q.Spend,conditional_draw=q.Future,pp=q.Price});
        return q.Pick;
    }
    internal Move[] Nominate(V9MatchWorld w,int raw,int[] ranked)
    {
        Observe(w);
        if(w.CurrentIsMulligan)
        {
            var deck=_book.Opening(w);
            var probe=_book.OpeningChoice(w,raw,deck,new Dictionary<int,float>(),true);
            var focus=deck.FirstOrDefault(a=>probe.motive=="mull-"+a.AxisId)?.AxisId;
            return focus!=null||probe.pick!=raw?new[]{new Move(probe.pick,focus,probe.motive)}:Array.Empty<Move>();
        }
        if(w.CurrentLegal==null || w.Runner.ActivePlayer!=w.CurrentActor)return Array.Empty<Move>();
        var hold=Commitment(w,raw,ranked,_axis);
        var choices=(hold!=null?new[]{hold}.Concat(Moves(w,raw,null,0)):Moves(w,raw,null,0))
            .DistinctBy(x=>(x.Axis,x.Focus))
            .OrderByDescending(x=>x.Why=="guard-joint-future-capacity")
            .ThenByDescending(x=>_course!=0 && IsPreparation(x))
            .ThenByDescending(x=>x.Axis==_axis && x.Focus==_focus)
            .ThenByDescending(x=>x.Pick!=raw).ThenByDescending(x=>!ranked.Contains(x.Pick)).ToArray();
        if(choices.Length==0)return choices;
        var a=choices[0];
        var c=choices.Skip(1).OrderByDescending(x=>x.Axis!=a.Axis)
            .ThenByDescending(x=>x.Axis==V9StrategicAtlas.Break)
            .ThenByDescending(x=>x.Pick!=a.Pick).FirstOrDefault();
        return c!=null?new[]{a,c}:new[]{a};
    }

    internal int Follow(V9MatchWorld w,int raw,Move hypothesis)
    {
        if(hypothesis.Axis==null||
           w.Runner.ActivePlayer!=w.CurrentActor||w.MulliganCount!=2)return raw;
        if(w.CurrentPrompt?.Kind==ChoiceKind.SelectTarget && hypothesis.Axis==V9StrategicAtlas.Break)
        {
            // The engine has already built the legal prompt. An inferred
            // hidden resource cannot become a binding; only a visible board face.
            var foe=w.State.Players[1-w.CurrentActor];
            var wants=foe.Board.Where(x=>x.Def?.CardId==hypothesis.Focus).Select(x=>x.EntityId).ToHashSet();
            var i=Enumerable.Range(0,w.ActionCount).Where(j=>w.CurrentPromptMenu.Choices[j].Any(wants.Contains))
                .OrderBy(j=>w.CurrentPromptMenu.Choices[j].Length).FirstOrDefault(-1);
            return i>=0?i:raw;
        }
        if(w.CurrentLegal==null||w.CurrentPrompt!=null)return raw;
        // Reconstruct in the hypothetical observer's current information
        // set. The previous board, resources and epoch do not authorize a move.
        var hold=Commitment(w,raw,new[]{raw},hypothesis.Axis);
        return hold?.Pick??Moves(w,raw,hypothesis.Axis,hypothesis.Focus).FirstOrDefault()?.Pick??raw;
    }

    private IEnumerable<Move> Moves(V9MatchWorld w,int raw,string restrict,int focus)
    {
        int u=w.CurrentActor;
        bool May(string axis)=>restrict==null||axis==restrict;
        if(w.CurrentLegal==null || w.CurrentPrompt!=null || w.MulliganCount!=2 ||
           w.Runner.ActivePlayer!=u || w.ActionCount<2)yield break;
        int Self(int i)=>i>=0&&(uint)i<w.ActionCount?i:raw;
        if(restrict==null||restrict is V9StrategicAtlas.Develop or V9StrategicAtlas.Break or V9StrategicAtlas.Stabilize)
            foreach(var a in _strategic.Nominate(w,raw,restrict,focus))yield return a;
        if(May(V9AtlasProfiles.Combo))
        {
            int a=Self(_requirement.Check(w,raw,"actor",out string why));
            if(why!=null)yield return new(a,V9AtlasProfiles.Combo,why);
        }
        if(May(V9AtlasProfiles.Forge))
        {
            int a=Self(_assembly.Suggest(w,raw,out string why));
            if(why!=null)yield return new(a,V9AtlasProfiles.Forge,why);
        }
        var p=new V9RouteProgram(_catalog,true,true,requiredAxis:restrict);
        if(_course is not (3 or 6))p.Reconsider(w,restrict??_axis);
        int r=Self(p.Suggest(w,raw,-1));
        if(p.Justified!=null&&p.ActiveAxis!=null)yield return new(r,p.ActiveAxis,p.Justified);
        if(restrict==null && _course is not (3 or 6) && _axis is (V9AtlasProfiles.Combo or V9AtlasProfiles.Forge or V9AtlasProfiles.Refresh))
        {
            var focusPlan=new V9RouteProgram(_catalog,true,true,requiredAxis:_axis);
            focusPlan.Reconsider(w,_axis);
            r=Self(focusPlan.Suggest(w,raw,-1));
            if(focusPlan.Justified!=null&&focusPlan.ActiveAxis!=null)yield return new(r,focusPlan.ActiveAxis,focusPlan.Justified);
        }

        // Independent, rule-derived pressure/closure branch. Decks are not
        // assigned to it and fusion is not assumed to be the only win route.
        // Ranking here just allocates budget: only real engine rollouts value it.
        if(May(V9AtlasProfiles.Hit))
        {
            var menu=w.CurrentLegal;
            int a=Enumerable.Range(0,menu.Count).Select(i=>
            {
                var act=menu[i];
                var f=_book.Lookup(act.Subject?.Def?.CardId??0);
                int n=act.Kind switch
                {
                    PlayerActionKind.Attack when act.Target==null||act.Target.Zone==ZoneRef.Leader
                        =>2+Math.Max(0,act.Subject?.Attack??0),
                    PlayerActionKind.PlayCard or PlayerActionKind.EngageAmulet when f!=null
                        =>Math.Max(0,f.Burn)+Math.Max(0,f.Team)+Math.Max(0,f.Dash),
                    _=>0
                };
                return (n,i);
            }).Where(x=>x.n>0).OrderByDescending(x=>x.n).ThenByDescending(x=>x.i!=raw)
              .Select(x=>x.i).FirstOrDefault(-1);
            if(a>=0)yield return new(a,V9AtlasProfiles.Hit,"ast-pressure-or-burst");
        }
    }

    internal void Accept(V9MatchWorld w,V9LiveLook.Quote q)
    {
        if(q.Practice)
        {
            if(!CanPractice(w)||!IsPreparation(q.ChosenMove))throw new InvalidOperationException("unbound practice");
            _practice++;
        }
        var m=q.ChosenMove;
        if(m==null)
        {
            if(q.Plans.Any(x=>x!=null))Cancel(w,"paired-alternative-was-not-better");
        }
        else
        {
            if(w.CurrentIsMulligan&&m.Pick!=q.Actions[0])_openChanged++;
            if(m.Axis!=_axis ||m.Focus!=_focus || _axis==null)
            {
                if(_axis!=null)_switch++;
                _decisions.Add(new {turn=Turn(w),kind="adopt",axis=m.Axis,why=m.Why,focus=m.Focus,from=_axis});
            }
            else _held++;
            _axis=m.Axis;_focus=m.Focus;
            _plotted++;
        }
        if(_course is not (3 or 6) && !w.CurrentIsMulligan)TrackStock(w,false);
        foreach(var v in q.CommonWitnesses())_witness.Enqueue(v);
        _checkpoints+=_witness.Count;
    }

    // Two siblings get the same chosen archetype and posterior-weighted
    // hidden sampling. Uncertainty is not replaced by the top candidate.
    internal IReadOnlyList<(CardDef Card,double ExpectedCopies)> AssumedDeck(V9MatchWorld w,int k,int seed)
    {
        if(_opponents.Length==0)return null;
        if(k is <-1 or >1)throw new InvalidDataException("unknown public posterior sampling band");
        double uniform=new Random(unchecked(seed^0x6f2dbc8d)).NextDouble();
        double x=k<0?uniform:uniform*.5+k*.5;
        var chosen=_opponents[^1];
        foreach(var d in _opponents)
        {
            if(x<=d.Weight){chosen=d;break;}
            x-=d.Weight;
        }
        return chosen.Cards.OrderBy(t=>t.Key).Where(t=>t.Value>0)
            .Select(t=>(Card:w.State.CardDefOf(t.Key),ExpectedCopies:(double)t.Value))
            .Where(t=>t.Card!=null).ToArray();
    }

    // Hash only tensors already provided to the acting player's neural model.
    // Requiring byte-for-byte equality is conservative. A different draw,
    // response, legal menu, public history or cost discards the suffix.
    internal static string Key(V9MatchWorld w)
    {
        var o=w.CurrentObs;
        using var h=IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        void Float(float[] a)
        {
            int[] n={a.Length};h.AppendData(MemoryMarshal.AsBytes(n.AsSpan()));
            h.AppendData(MemoryMarshal.AsBytes(a.AsSpan()));
        }
        void Int(int[] a)
        {
            int[] n={a.Length};h.AppendData(MemoryMarshal.AsBytes(n.AsSpan()));
            h.AppendData(MemoryMarshal.AsBytes(a.AsSpan()));
        }
        Int(new[]{o.Seat,o.TurnNumber,o.ActionCount,(int?)w.CurrentPrompt?.Kind??-1,w.CurrentIsMulligan?1:0});
        Float(o.GlobalVec);Float(o.EntityFeats);Int(o.EntityRules);Float(o.EventFeats);
        Int(o.EventSubjectRules);Int(o.EventTargetRules);Float(o.LegalFeats);
        Int(o.SubjectIdx);Int(o.TargetIdx);Int(o.ActionRules);Int(o.ProductRules);
        Int(o.MaterialPtr);Int(o.MaterialIdx);
        // Live prompt choices often share action feature vectors. Include the
        // stable legal rebind token (not the identity of any unseen card).
        if(w.CurrentPrompt!=null)
            foreach(var a in w.CurrentPromptMenu.Choices)Int(a);
        return Convert.ToHexString(h.GetCurrentHash());
    }

    internal const int PlanSlots=4,PlanWidth=16;
    internal static float[] VisibleCue(V9MatchWorld w,string axis,int focus)
    {
        var x=new float[PlanSlots*PlanWidth];
        if(axis==null||w.CurrentIsMulligan)return x;
        // Keys are a typed vocabulary, not deck/card identifiers. Focus is
        // never given to the model. It permits a visible holding-count fact.
        int kind=axis switch
        {
            V9AtlasProfiles.Combo=>0,V9AtlasProfiles.Forge=>1,V9AtlasProfiles.Refresh=>2,
            V9StrategicAtlas.Develop or V9AtlasProfiles.Hit=>3,V9StrategicAtlas.Break=>4,
            V9StrategicAtlas.Stabilize=>5,_=>6
        };
        var s=w.State;var me=s.Players[w.CurrentActor];var foe=s.Players[1-w.CurrentActor];
        float Norm(int n,int m)=>Math.Clamp(n/(float)m,0f,1f);
        x[0]=1;x[5+kind]=1;x[13]=Norm(foe.Leader.Life,30);x[14]=Norm(s.PlayerTurnNumber(w.CurrentActor),12);
        x[16+1]=1;x[16+5]=Norm(s.ReadCounter(w.CurrentActor,s.Schema.Counter("pp"))+me.BonusPp,12);
        x[16+6]=Norm(s.ReadCounter(w.CurrentActor,s.Schema.Counter("max_pp")),10);
        x[16+7]=Norm(s.Rules.MaxBoardSize-me.Board.Count,8);
        x[16+8]=Norm(s.Rules.MaxHandSize-me.Hand.Count,12);
        x[16+9]=Norm(me.ReplacedDeckEpoch,4);
        x[32+2]=1;x[32+5]=Norm(me.Hand.Count(e=>s.EffectiveCost(e)==0),8);
        if(focus!=0)
        {
            x[32+6]=Norm(me.Hand.Count(e=>e.Def?.CardId==focus),8);
            x[32+7]=Norm(me.Board.Count(e=>e.Def?.CardId==focus),8);
        }
        x[48+4]=1;x[48+5]=Norm(me.Leader.Life,30);
        x[48+6]=Norm(foe.Board.Sum(e=>Math.Max(0,e.Attack)),30);
        x[48+7]=Norm(foe.ReplacedDeckEpoch,4);
        return x;
    }
    internal float[] VisibleCue(V9MatchWorld w)=>VisibleCue(w,_axis,_focus);
    internal object Receipt()=>new {open=_opened,mulligan=_mulligan,opening_changes=_openChanged,
        plan_accepted=_plotted,renewed=_held,switched=_switch,abandoned=_drop,
        witnesses=_checkpoints,executed_suffix=_continued,suffix_discarded=_miss,verified=_exact,course=_course,practice=_practice,resource_reprices=_resourceReprices,course_follows=_courseFollow,
        continuations=_contract,turn_ms=_turnMs,changes=_decisions};
}
