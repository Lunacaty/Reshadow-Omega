using System;
using System.Linq;
using System.Collections.Generic;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

// TRAIN only. Compare consuming a resource with using it as a reusable
// operand (including activation via play -> evolution), and with a complete
// higher recipe. No face, deck, ladder seat, replay or observed outcome is a
// policy constant. All virtual branches start in paired PUBLIC worlds.
internal sealed class V9Portfolio
{
    private readonly V9AxisCatalog _book;
    private readonly bool _copy,_reserve;
    private readonly V9Assembly _assembly;
    private readonly HashSet<int> _hosts=new();
    private readonly List<object> _changes=new();
    private int _tested,_comparable,_immediate,_next,_made,_abort,_announced,_turn=-1,_asked;
    private Plan _follow;
    private sealed record Plan(int Index,string Kind,int Owner=0,int Face=0,int[] Targets=null,bool Promote=false,
                     int[] Protect=null,int Final=0);
    public V9Portfolio(V9AxisCatalog book,int arm,bool assembly=false)
    {
        _book=book;_copy=assembly || arm is 7 or 9;_reserve=!assembly && arm is 8 or 9;
        if(assembly)_assembly=new V9Assembly(book,arm);
        foreach(var o in book.Graph.Operators)
            if(o.FuseBranches.Any(x=>x.MinFuseKinds>1 && x.TargetCardId>0))_hosts.Add(o.CardId);
    }
    private static int Id(RuntimeEntity x)=>x?.Def?.CardId??0;
    private static bool Hits(PlayerAction a,HashSet<int> reserve)
       => a.Kind is PlayerActionKind.PlayCard or PlayerActionKind.FuseCards &&
          (reserve.Contains(a.Subject?.EntityId??-1) || a.Materials?.Any(m=>reserve.Contains(m.EntityId))==true);
    private IEnumerable<Plan> Ready(BattleState s,int u,List<PlayerAction> legal,bool allowUpgrade)
    {
        var me=s.Players[u];
        for(int j=0;j<legal.Count;j++)
        {
            var a=legal[j];var x=a.Subject;int cid=Id(x);
            if(allowUpgrade && a.Kind==PlayerActionKind.FuseCards && _hosts.Contains(cid))
            {
                int outId=_book.Product(a,s);
                if(outId>0 && outId!=cid)
                    yield return new(j,"combine",x.EntityId,cid,Final:outId);
            }
            if(!_book.Copies.TryGetValue(cid,out var uses))continue;
            foreach(var use in uses)
            {
                bool via=a.Kind==PlayerActionKind.PlayCard && use.Trigger!=CoreEvent.OnPlay;
                bool matches=use.Trigger switch {
                    CoreEvent.OnPlay=>a.Kind==PlayerActionKind.PlayCard,
                    CoreEvent.OnEvolve=>a.Kind is PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve,
                    CoreEvent.OnSuperEvolve=>a.Kind==PlayerActionKind.SuperEvolve,_=>false};
                if(!via && !matches)continue;
                int room=s.Rules.MaxBoardSize-me.Board.Count-(a.Kind==PlayerActionKind.PlayCard&&x.Def.Kind==CardKind.Follower?1:0);
                if(room<=0)continue;
                var q=_book.Live(use,s,u).Where(h=>h!=x).ToArray();
                if(q.Length==0)continue;
                // One highest-coverage subset, then alternative individual
                // occupants. Printed cost does not stand in for runtime cost.
                int count=Math.Min(room,use.Filter.Count is {Op:NumOp.Const} n?Math.Max(1,n.Value):1);
                foreach(var q0 in q.Take(count==1?3:1))
                {
                    var target=q.OrderByDescending(h=>h==q0).Take(count).Select(h=>h.EntityId).ToArray();
                    yield return new(j,via?"place-activate":"copy-now",x.EntityId,cid,target,via);
                }
            }
        }
    }
    private static int Promote(List<PlayerAction> a,Plan p)
        =>a.FindIndex(x=>x.Subject?.EntityId==p.Owner && Id(x.Subject)==p.Face &&
             x.Kind is PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve);
    private static int Best(IReadOnlyList<int[]> choices,int[] ids)
    {
        int pick=-1,n=0;
        for(int k=0;k<choices.Count;k++)
        {
            int met=choices[k].Count(x=>ids.Contains(x));
            if(met>n){pick=k;n=met;}
        }
        return pick;
    }
    // Verify that this is a usable copy, rather than a printed promise:
    // the original is still present and a new matching body actually exists.
    private static bool Execute(MatchRunner sim,int us,List<PlayerAction> actions,Plan p)
    {
        var me=sim.State.Players[us];
        var before=me.Board.Select(h=>(h.EntityId,h.EntrySerial)).ToHashSet();
        var requested=me.Hand.Where(h=>p.Targets?.Contains(h.EntityId)==true)
            .Select(h=>(h.EntityId,h.EntrySerial,Face:Id(h))).ToArray();
        if((uint)p.Index>=actions.Count)return false;
        V9WorkMeter.Tick(speculative:true);
        if(!sim.Execute(actions[p.Index]))return false;
        bool activated=!p.Promote;
        for(int k=0;k<5;k++)
        {
            if(sim.Phase!=MatchPhase.Playing || sim.ActivePlayer!=us || sim.Vm.StateCorrupted ||
               sim.Vm.Status==VmStatus.Faulted || sim.State.UnresolvedSpawnCount>0)return false;
            if(sim.PendingChoice is {} pc)
            {
                if(pc.PlayerId!=us || p.Targets==null || pc.Kind!=ChoiceKind.SelectTarget ||
                    V9PublicState.PromptSource.Of(sim).Face?.CardId!=p.Face)return false;
                var list=V9MatchWorld.FullMenu(pc,sim);
                int ix=Best(list.Choices,p.Targets);
                if(ix<0)return false;
                V9WorkMeter.Tick(speculative:true);
                if(!V8PromptMenu.Submit(sim,pc,list.Choices[ix]))return false;
                continue;
            }
            if(!activated)
            {
                var choices=Arena.LegalActions(sim);int pick=Promote(choices,p);
                if(pick<0)return false;
                V9WorkMeter.Tick(speculative:true);
                if(!sim.Execute(choices[pick]))return false;
                activated=true;continue;
            }
            if(p.Final>0)return me.Hand.Any(h=>Id(h)==p.Final && h.EntityId==p.Owner);
            return requested.Any(x=>me.Hand.Any(h=>h.EntityId==x.EntityId && h.EntrySerial==x.EntrySerial && Id(h)==x.Face)
                 && me.Board.Any(h=>Id(h)==x.Face && !before.Contains((h.EntityId,h.EntrySerial))));
        }
        return false;
    }
    private double Trial(V9MatchWorld w,int u,int turn,int key,Plan q)
    {
        var s=V9Guide.DeterminizePublicState(w,u,key);
        var sim=MatchRunner.AttachPlaying(s,w.Runner);
        var a=Arena.LegalActions(sim);
        int j=V9Guide.RebindPublicAction(a,w.CurrentLegal[q.Index]);
        if(j<0 || w.CurrentLegal.Count!=a.Count)return double.NaN;
        if(q.Kind=="original" || q.Protect!=null)
        {
            V9WorkMeter.Tick(speculative:true);
            if(!sim.Execute(a[j]) && sim.Phase!=MatchPhase.Finished)return double.NaN;
            if(q.Protect!=null)
            {
                var ids=q.Protect.ToHashSet();
                int t=0;
                if(sim.ActivePlayer==u)
                    V9Guide.PlaySinglePublicTurnFor(sim,u,ref t,turn,x=>!Hits(x,ids));
                if(sim.Phase==MatchPhase.Playing && sim.ActivePlayer!=u)
                    V9Guide.PlaySinglePublicTurnFor(sim,1-u,ref t,s.PlayerTurnNumber(1-u));
                if(sim.Phase!=MatchPhase.Playing || sim.ActivePlayer!=u || sim.PendingChoice!=null ||
                   s.PlayerTurnNumber(u)!=turn+1 || sim.Vm.StateCorrupted || s.UnresolvedSpawnCount!=0)
                    return double.NaN;
                var legal=Arena.LegalActions(sim);
                var finish=Ready(s,u,legal,true).FirstOrDefault(r=>
                    r.Final>0 ? ids.Contains(r.Owner) || legal[r.Index].Materials.Any(e=>ids.Contains(e.EntityId)):
                    r.Targets.Any(ids.Contains));
                if(finish==null || !Execute(sim,u,legal,finish))return double.NaN;
            }
        }
        else if(!Execute(sim,u,a,q with {Index=j}))return double.NaN;
        return V9Guide.FastHeuristicPlayout(sim,u,52,turn+2);
    }
    internal void DiscardProposal()=>_follow=null;

    internal int Choose(V9MatchWorld w,V9Guide g,int proposal,int proof,out string why)
    {
        why=null;
        if(!_copy && !_reserve)return proposal;
        int u=w.CurrentActor;var s=w.State;int t=s.PlayerTurnNumber(u);
        var me=s.Players[u];var enemy=s.Players[1-u];var legal=w.CurrentLegal;
        if(t!=_turn || proof>=0 || w.Runner.ActivePlayer!=u)
        {
            if(_follow!=null){_abort++;_follow=null;}
            if(t!=_turn){_asked=0;_turn=t;}
            if(proof>=0 || w.Runner.ActivePlayer!=u)return proposal;
        }
        int Record(int i,string reason,double? delta=null)
        {
            if(i!=proposal)_changes.Add(new{turn=t,original=proposal,selected=i,why=reason,delta});
            return i;
        }
        if(_follow is {} pending)
        {
            _follow=null;
            if(w.CurrentPrompt is { Kind:ChoiceKind.SelectTarget } &&
               V9PublicState.PromptSource.Of(w.Runner).Face?.CardId==pending.Face)
            {
                var live=me.Hand.Select(h=>h.EntityId).Where(k=>pending.Targets.Contains(k)).ToArray();
                int j=Best(w.CurrentPromptMenu.Choices,live);
                if(j>=0){why="target";return Record(j,why);}
            }
            else if(legal!=null && pending.Promote)
            {
                int j=Promote(legal,pending);
                if(j>=0 && me.Hand.Any(h=>pending.Targets.Contains(h.EntityId)))
                {
                    _follow=pending with {Promote=false};why="activate";return Record(j,why);
                }
            }
            _abort++;
        }
        if(_assembly!=null)
        {
            int pick=_assembly.Suggest(w,proposal,out string purpose);
            if(pick>=0 && pick!=proposal){why=purpose;return Record(pick,purpose);}
        }
        if(w.CurrentPrompt!=null || legal==null || _asked>=3 || me.Hand.Count==0)return proposal;
        if(legal[proposal].Kind==PlayerActionKind.Attack || legal.Any(a=>a.Kind==PlayerActionKind.Attack &&
             (a.Target==null || a.Target.Zone==ZoneRef.Leader) && a.Subject.Attack>=enemy.Leader.Life))return proposal;
        var pool=me.Hand.Where(h=>_book.Products.Contains(Id(h))).ToList();
        if(pool.Count==0)return proposal;
        var plans=new List<Plan>();
        if(_copy)plans.AddRange(Ready(s,u,legal,false).Take(5));
        if(_reserve)
        {
            plans.AddRange(Ready(s,u,legal,true).Where(r=>r.Final>0).Take(2));
            var protectedIds=new HashSet<int>();int income=Math.Min(s.Rules.MaxPpCap,s.ReadCounter(u,s.Schema.Counter("max_pp"))+1);
            foreach(var h in me.Hand.Where(h=>_book.Copies.ContainsKey(Id(h)) && s.EffectiveCost(h)<=income))
            foreach(var use in _book.Copies[Id(h)])
            {
                var stock=_book.Live(use,s,u).Where(x=>x!=h).ToList();
                if(stock.Count==0)continue;
                foreach(var x in stock)protectedIds.Add(x.EntityId);
                protectedIds.Add(h.EntityId);
            }
            foreach(var h in pool.Where(h=>_hosts.Contains(Id(h))))
            {
                var want=pool.Where(x=>x!=h && me.Hand.Contains(x) &&
                    w.Runner.Turns.CanFuseCards(u,h,new[]{x},out _)).ToList();
                if(want.Count>0){protectedIds.Add(h.EntityId);foreach(var x in want)protectedIds.Add(x.EntityId);}
            }
            if(Hits(legal[proposal],protectedIds))
            {
                var available=legal.Where(a=>!Hits(a,protectedIds) && a.Kind!=PlayerActionKind.UseExtraPp).ToList();
                if(available.Count>0)
                {
                    int other=legal.IndexOf(available[V9Guide.PickGreedyPublicAction(w.Runner,available)]);
                    plans.Add(new(other,"defer-for-witness",Protect:protectedIds.ToArray()));
                }
            }
        }
        if(plans.Count==0)return proposal;
        _asked++;
        var keys=new[]{g.TacticalSeed(w,0),g.TacticalSeed(w,1)};
        var baseline=keys.Select(k=>Trial(w,u,t,k,new(proposal,"original"))).ToArray();
        if(baseline.Any(x=>!double.IsFinite(x)))return proposal;
        double best=0;Plan selected=null;
        foreach(var q in plans)
        {
            _tested++;
            var trial=keys.Select(k=>Trial(w,u,t,k,q)).ToArray();
            if(trial.Any(x=>!double.IsFinite(x)))continue;
            _comparable++;
            if(q.Final>0)_made++;
            else if(q.Protect!=null)_next++;
            else _immediate++;
            double lift=trial.Average()-baseline.Average();
            if(lift<=best || trial.Where((x,k)=>x==0 && baseline[k]>0 || x<1 && baseline[k]==1).Any())continue;
            best=lift;selected=q;
        }
        if(selected==null)return proposal;
        if(selected.Targets!=null)_follow=selected;
        _announced++;why=selected.Kind;
        return Record(selected.Index,selected.Kind,best);
    }
    public object Trace()=>new{copy=_copy,reserve=_reserve,assembly=_assembly?.Trace(),proposed=_tested,verified=_comparable,
        ready=_immediate,next=_next,upgrades=_made,selected=_announced,abort=_abort,changes=_changes};
}
