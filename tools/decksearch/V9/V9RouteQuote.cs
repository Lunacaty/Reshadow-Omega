using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// Training-only certificate for a proposed route, NOT a tactical evaluation
// that can replace the network by itself. Pair the same public hypotheses,
// simulate both replies, ignore an unknown endpoint and keep resource intent
// alive if later visible evidence changes the comparison.
internal sealed class V9RouteQuote
{
    private readonly V9AxisCatalog _catalog;
    private readonly V9AtlasProfiles _profiles;
    private readonly bool _adaptive,_isolate;
    private int _isolated,_isolatedComplete,_redundant,_executable,_coupled,_coupledRejected;
    private int _extended,_fullExtension,_rejectedExtension;
    private readonly List<object> _quotes=new();
    private int _turn=-1,_used,_q,_reject,_defer,_ready,_verified,_coverage;
    private const int MaxCalls=14;
    private readonly record struct End(bool Complete,int Status,int Stage,double Point,int Plies,int OppMoves);
    public V9RouteQuote(V9AxisCatalog catalog,V9AtlasProfiles profiles,bool adaptive=false,bool isolate=false){_catalog=catalog;_profiles=profiles;_adaptive=adaptive;_isolate=isolate;}

    // These basis names describe typed rule edges, not individual cards or
    // decks. Non-strategic tempo/response choices aren't "quotes".
    private static bool Structured(string reason)=>reason!=null &&
        (reason.StartsWith("bound-",StringComparison.Ordinal) || reason.StartsWith("portfolio-",StringComparison.Ordinal) ||
         reason.StartsWith("protect-",StringComparison.Ordinal) || reason.StartsWith("guard-",StringComparison.Ordinal) ||
         reason is "boost-discount" or "enable-token" or "grow-budget");
    private static bool Temporary(string motive)=>motive is "copy-now" or "target" or "activate" or "place-activate" or
        "finish-assembly" or "cash-assembly";

    private sealed class Reel
    {
        public V9MatchWorld World;
        public readonly int Seat,Start;
        public readonly V9RouteProgram Program;
        public readonly V9Assembly Assembly;
        public readonly V9AtlasProfiles.Axis[] Axes;
        public int Stage,Plies=1,OppMoves;
        public End? Terminal;
        public bool Invalid,AtMenu;
        public Reel(V9MatchWorld w,int u,int t, V9RouteProgram program,V9Assembly assembly,V9AtlasProfiles.Axis[] axes)
        {World=w;Seat=u;Start=t;Program=program;Assembly=assembly;Axes=axes;}
    }

    private Reel Begin(V9MatchWorld at,int selected,int noise,bool commit,V9AtlasProfiles.Axis[] axes)
    {
        int u=at.CurrentActor,t=at.State.PlayerTurnNumber(u);
        var w=at.ForecastOutcomeAfter(selected,noise,_adaptive?116:68);
        return new Reel(w,u,t,commit?new V9RouteProgram(_catalog,true,true):null,
            commit?new V9Assembly(_catalog,9):null,axes);
    }

    private End Advance(Reel reel,int horizon)
    {
        if(reel.Invalid || reel.World==null)return default;
        if(reel.Terminal.HasValue)return reel.Terminal.Value;
        var w=reel.World;int u=reel.Seat,t0=reel.Start,limit=_adaptive?116:68;
        End Void(){reel.Invalid=true;return default;}
        while(reel.Plies<limit)
        {
            if(w.State.UnresolvedSpawnCount!=0 || w.Runner.Vm.StateCorrupted ||
               w.Runner.Vm.Status==VmStatus.Faulted)return Void();
            if(w.Runner.Phase==MatchPhase.Finished)
            {
                var score=w.Score(u);
                if(!score.HasValue)return Void();
                var edge=new End(true,score==1?1:score==0?-1:0,reel.Stage,score.Value,reel.Plies,reel.OppMoves);
                reel.Terminal=edge;return edge;
            }
            if(!reel.AtMenu)
            {
                if(!w.PrepareDecision() || w.ActionCount==0)return Void();
                reel.AtMenu=true;
            }
            int side=w.CurrentActor;
            if(w.CurrentPrompt==null && side==u && w.State.PlayerTurnNumber(u)>=t0+horizon)
            {
                if(reel.OppMoves==0)return Void();
                var us=w.State.Players[u];var them=w.State.Players[1-u];
                double Board(int who)
                {
                    var p=w.State.Players[who];
                    return p.Board.Sum(x=>.72*Math.Max(0,x.Attack)+.32*Math.Max(0,x.Life))+.18*p.Hand.Count;
                }
                double m=(us.Leader.Life-them.Leader.Life)*.055+(Board(u)-Board(1-u))*.037;
                // This world remains positioned at this real menu. The next
                // slice continues it, without resampling or replaying prefix.
                return new End(true,0,reel.Stage,.5+.45*Math.Tanh(m),reel.Plies,reel.OppMoves);
            }
            int next=w.CurrentPrompt!=null?
                V9Guide.SelectPublicPendingChoiceIndex(w.CurrentPrompt,w.CurrentPromptMenu,w.State,side,w.Runner):
                V9Guide.PickGreedyPublicAction(w.Runner,w.CurrentLegal);
            if(side!=u)reel.OppMoves++;
            if(reel.Program!=null && side==u && w.ActionCount>1)
            {
                int alt=reel.Program.Suggest(w,next,-1);
                var linked=reel.Program.Justified;
                if(w.CurrentPrompt==null)
                {
                    int producer=reel.Assembly.Suggest(w,alt,out string how);
                    if(producer>=0 && producer!=alt)
                    {
                        alt=producer;linked=how;
                        if(how is "new-ingredient" or "build-station" or "fund-assembly")reel.Stage=Math.Max(reel.Stage,1);
                        if(how is "finish-assembly" or "cash-assembly")reel.Stage=Math.Max(reel.Stage,3);
                    }
                    else if(linked==null)
                    {
                        var a=_profiles.Step(w,reel.Axes,alt,true);
                        alt=a.index;linked=a.reason;
                    }
                }
                if(alt!=next)
                {
                    next=alt;
                    if(linked is "convert" or "replace-then-refresh" or "use-new-pool" or "copy" or "rebind")reel.Stage=Math.Max(reel.Stage,3);
                    else if(linked is "unlock" or "fill-copy-slot" or "prepare" or "enable-token")reel.Stage=Math.Max(reel.Stage,2);
                }
            }
            if((uint)next>=w.ActionCount || !w.Apply(next))return Void();
            reel.Plies++;reel.AtMenu=false;
        }
        return Void();
    }

    public bool Allow(V9MatchWorld w,V9Guide gd,int original,int choice,string why,V9AtlasProfiles.Axis[] axes)
    {
        if(original==choice || w.CurrentPrompt!=null || w.CurrentLegal==null || !Structured(why))return true;
        string reason=why.StartsWith("portfolio-",StringComparison.Ordinal)?why["portfolio-".Length..]:"";
        // A currently legal use is not an early reservation. This experiment
        // tests the cost of recommending the preparation, not the payoff move.
        if(Temporary(reason))return true;
        int now=w.State.PlayerTurnNumber(w.CurrentActor);
        if(_turn!=now){_turn=now;_used=0;}
        if(_q>=MaxCalls || _used>=2){_defer++;return false;}
        _q++;_used++;
        var noise=Enumerable.Range(0,2).Select(k=>gd.TacticalSeed(w,k+2)).ToArray();
        var neutral=new Reel[2];var launched=new Reel[2];
        var old=new End[2];var take=new End[2];
        for(int k=0;k<2;k++)
        {
            int seed=noise[k];
            neutral[k]=Begin(w,original,seed,false,axes);launched[k]=Begin(w,choice,seed,true,axes);
            old[k]=Advance(neutral[k],2);take[k]=Advance(launched[k],2);
        }
        int horizon=2;bool extended=false;
        int lower=take.Min(x=>x.Stage),upper=take.Max(x=>x.Stage);
        if(_adaptive && old.All(x=>x.Complete) && take.All(x=>x.Complete&&x.Status>=0) &&
           launched.Any(x=>!x.Terminal.HasValue) && upper>0 && lower<3 &&
           Enumerable.Range(0,2).All(k=>take[k].Point>=old[k].Point-.22))
        {
            // Evidence of progress without payoff, not a blanket longer
            // horizon or a second set of lucky draws. Reuse both worlds.
            horizon=lower==0?3:4;_extended++;
            var left=neutral.Select(x=>Advance(x,horizon)).ToArray();
            var right=launched.Select(x=>Advance(x,horizon)).ToArray();
            if(left.All(x=>x.Complete)&&right.All(x=>x.Complete))
            {
                old=left;take=right;extended=true;_fullExtension++;
            }
            else {horizon=2;_rejectedExtension++;} // incomplete fourth cell cannot change depth
        }
        var paired=Enumerable.Range(0,2).All(k=>old[k].Complete&&take[k].Complete);
        _coverage+=paired?1:0;
        bool hazard=Enumerable.Range(0,2).Any(k=>old[k].Complete&&take[k].Complete&&take[k].Status<0&&old[k].Status>=0);
        bool rescue=Enumerable.Range(0,2).Any(k=>old[k].Complete&&take[k].Complete&&old[k].Status<0&&take[k].Status>=0);
        bool gain=paired&&Enumerable.Range(0,2).All(k=>take[k].Point>=old[k].Point-.08);
        int progress=paired?take.Min(x=>x.Stage):0;
        bool witness=progress>=2;
        bool direct=paired&&take.All(x=>x.Status==1);
        // Errors or missing responses are not wins. With no witness, only a
        // supported public gain or actual rescue warrants this spending.
        bool promote=!hazard && (direct||paired&&rescue||gain&&(witness||
                    Enumerable.Range(0,2).All(k=>take[k].Point>=old[k].Point+.035)));
        End[] rawWithPlan=null,firstOnly=null;
        string split=null;
        if(_isolate && promote)
        {
            // Four cells isolate what was achieved by changing this move
            // from what was achieved by giving only that side a planner.
            // Same visible start, start entropy, horizon and opponent.
            _isolated++;
            rawWithPlan=noise.Select(seed=>Advance(Begin(w,original,seed,true,axes),horizon)).ToArray();
            firstOnly=noise.Select(seed=>Advance(Begin(w,choice,seed,false,axes),horizon)).ToArray();
            if(!rawWithPlan.All(x=>x.Complete)||!firstOnly.All(x=>x.Complete))
            {split="unknown";promote=false;}
            else
            {
                _isolatedComplete++;
                static bool NotWorse(End a,End b,double floor)=>
                    a.Status>=b.Status && (a.Status!=b.Status || a.Point>=b.Point-floor);
                static bool Better(End a,End b,double floor)=>
                    a.Status>b.Status || a.Status==b.Status && a.Point>b.Point+floor;
                bool margin(End[] a,End[] b,double eps)=>Enumerable.Range(0,2).All(k=>NotWorse(a[k],b[k],eps))
                    && Enumerable.Range(0,2).Any(k=>Better(a[k],b[k],eps));
                bool firstSafe=Enumerable.Range(0,2).All(k=>NotWorse(firstOnly[k],old[k],.035));
                bool ownMarginal=margin(firstOnly,old,.035);
                bool planMarginal=margin(take,rawWithPlan,.035);
                if(!ownMarginal&&!planMarginal){split="no-first-effect";promote=false;_redundant++;}
                else if(firstSafe){split="recoverable-without-plan";_executable++;}
                else if(planMarginal && margin(take,firstOnly,.08) &&
                        (take.All(x=>x.Stage>=3) || take.All(x=>x.Status==1)))
                {split="requires-completion";_coupled++;}
                else {split="unrealized-joint";promote=false;_coupledRejected++;}
            }
        }
        if(promote){_verified++;if(witness)_ready++;}
        else _reject++;
        _quotes.Add(new{turn=now,original,choice,basis=why,paired,hazard,rescue,witness,progress,promote,
            horizon,extended,split,old=Cell(old),with_same_plan=Cell(rawWithPlan),without_next_plan=Cell(firstOnly),
            choice_world=Cell(take)});
        static object Cell(End[] a)=>a?.Select(v=>new{done=v.Complete,terminal=v.Status,stage=v.Stage,value=v.Point,ply=v.Plies,reply=v.OppMoves}).ToArray();
        return promote;
    }
    public object Receipt()=>new{adaptive=_adaptive,isolate=_isolate,isolated=_isolated,isolated_complete=_isolatedComplete,redundant=_redundant,recoverable=_executable,coupled=_coupled,coupled_rejected=_coupledRejected,extended=_extended,extended_complete=_fullExtension,extension_unknown=_rejectedExtension,quotes=_q,covered=_coverage,accepted=_verified,progress=_ready,rejected=_reject,budget_declined=_defer,instances=_quotes};
}
