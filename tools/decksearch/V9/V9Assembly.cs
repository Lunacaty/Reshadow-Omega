using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

// TRAIN ONLY. A resource graph *nominates* a different continuation for a
// paired experiment. Predicted conversions are not rewards or an exact prune.
// Only a live legal action can be chosen. Record resulting identities and the
// actual outcome separately to distinguish availability from play strength.
internal sealed class V9Assembly
{
    private readonly V9AxisCatalog _catalog;
    private readonly bool _saver,_charter;
    private sealed record Need(int Host,int[] Inputs,int Result,HashSet<int> Factory,
        HashSet<int> Raw,Dictionary<int,int> Sources);
    private readonly List<Need> _plans=new();
    private int _offered,_cheaper,_cancel,_pair,_all,_complete,_done,_seen,_raw,_prepared;
    private readonly Dictionary<string,int> _issued=new();
    private readonly List<(int Turn,int Cardinality)> _frontiers=new();


    private static bool Alternatives(BoolExpr x,HashSet<int> ids)
    {
        // A finite exact disjunction of material identities comes from
        // the typed rules, not a hand-entered list of recipe names.
        switch(x)
        {
            case HasCardNameExpr a when a.CardId>0:ids.Add(a.CardId);return true;
            case OrExpr o:return o.Items.Count>0 && o.Items.All(i=>Alternatives(i,ids));
            case AndExpr a:
                foreach(var item in a.Items)
                {
                    if(item is ConstBoolExpr {Value:true})continue;
                    if(!Alternatives(item,ids))return false;
                }
                return a.Items.Count(i=>i is not ConstBoolExpr { Value:true })==1;
            default:return false;
        }
    }
    internal V9Assembly(V9AxisCatalog book,int arm)
    {
        _catalog=book;_saver=arm is 7 or 9;_charter=arm is 8 or 9;
        var ops=book.Graph.Operators.Where(o=>!o.IsCoreEngineRule && !o.IsAlternateForm &&
            o.GrantTemplate==null && o.ActionKind==PlayerActionKind.FuseCards).ToArray();
        foreach(var host in ops)
        foreach(var branch in host.FuseBranches.Where(f=>f.MinFuseKinds>1 && f.TargetCardId>0))
        {
            var names=new HashSet<int>();
            if(!Alternatives(host.FuseMaterialFilter?.Where,names) || names.Count!=branch.MinFuseKinds ||
               names.Contains(host.CardId) || names.Contains(branch.TargetCardId))continue;
            names.Add(host.CardId);
            var factory=ops.Where(o=>o.FuseBranches.Any(f=>names.Contains(f.TargetCardId)))
                           .Select(o=>o.CardId).Except(names).ToHashSet();
            var raw=ops.Where(o=>o.FuseBranches.Any(f=>factory.Contains(f.TargetCardId)))
                       .Select(o=>o.CardId).Except(factory).Except(names).ToHashSet();
            if(factory.Count==0 || raw.Count==0)continue;
            var adds=new Dictionary<int,int>();
            foreach(var c in book.Graph.Operators.Where(z=>z.ActionKind==PlayerActionKind.PlayCard &&
                        !z.IsCoreEngineRule && !z.IsAlternateForm && z.GrantTemplate==null))
            {
                int n=0;
                foreach(var ab in c.ExpandedAbilities)
                {
                    if(ab.Trigger?.Event!=CoreEvent.OnPlay || ab.Condition is not (null or ConstBoolExpr {Value:true}) || ab.Body==null)continue;
                    foreach(var node in ab.Body.OfType<SpawnCardNode>())
                        if(node.If is null or ConstBoolExpr {Value:true} && node.SourceKind==CardSourceKind.CardId &&
                           node.ToOwner==ZoneScope.Self && node.ToZone==ZoneRef.Hand && raw.Contains(node.CardId))
                            n+=node.Count is { Op:NumOp.Const } v?Math.Max(0,v.Value):1;
                }
                if(n>0)adds[c.CardId]=n;
            }
            _plans.Add(new(host.CardId,names.ToArray(),branch.TargetCardId,factory,raw,adds));
        }
    }
    private static int Id(RuntimeEntity x)=>x?.Def?.CardId??-1;
    private static bool Spends(PlayerAction a,HashSet<int> ids)=>
       (a.Kind is PlayerActionKind.PlayCard or PlayerActionKind.FuseCards) &&
       (ids.Contains(a.Subject?.EntityId??-1) || a.Materials?.Any(m=>ids.Contains(m.EntityId))==true);
    private int Issued(int j,string tag,out string reason)
    {reason=tag;_issued[tag]=_issued.GetValueOrDefault(tag)+1;return j;}

    internal V9Assembly Fork()=>new(this);
    private V9Assembly(V9Assembly src)
    {
        _catalog=src._catalog;_saver=src._saver;_charter=src._charter;
        // Recipes are initialized once and thereafter read-only. Per-game and
        // speculative usage counters stay owned by each fork.
        _plans=src._plans;
    }

    internal int Suggest(V9MatchWorld w,int offer,out string reason)
    {
        reason=null;
        if(_plans.Count==0 || w.CurrentPrompt!=null || w.CurrentLegal==null)return -1;
        var s=w.State;int us=w.CurrentActor;var me=s.Players[us];var enemy=s.Players[1-us];
        var actions=w.CurrentLegal;var current=actions[offer];var hand=me.Hand;
        int turn=s.PlayerTurnNumber(us);
        var ix=Enumerable.Range(0,actions.Count).ToArray();
        foreach(var plan in _plans)
        {
            var hosts=hand.Where(h=>Id(h)==plan.Host).OrderByDescending(h=>h.FusedKinds?.Count??0).ToArray();
            var stored=hosts.FirstOrDefault()?.FusedKinds;
            var pending=plan.Inputs.Where(c=>stored?.Contains(c)!=true || c==plan.Host).ToArray();
            var missing=pending.Where(c=>!hand.Any(h=>Id(h)==c)).ToHashSet();
            int cardinality=plan.Inputs.Length-missing.Count;
            if(hand.Any(h=>Id(h)==plan.Result)){_done++;if(!_charter)continue;}
            _seen=Math.Max(_seen,cardinality);
            if(cardinality>=2)_pair++;
            if(cardinality==plan.Inputs.Length)_all++;
            if(_frontiers.Count==0 || _frontiers[^1].Cardinality!=cardinality)
                _frontiers.Add((turn,cardinality));
            if(!_charter && !_saver)continue;
            if(current.Kind==PlayerActionKind.Attack || actions.Any(a=>a.Kind==PlayerActionKind.Attack &&
                (a.Target==null || a.Target.Zone==ZoneRef.Leader) && a.Subject.Attack>=enemy.Leader.Life))continue;
            var fuse=ix.Where(i=>actions[i].Kind==PlayerActionKind.FuseCards)
                .Select(i=>(j:i,x:actions[i],y:_catalog.Product(actions[i],s))).ToArray();
            if(fuse.Length>0)_offered++;
            int slim=-1;
            if(_saver && current.Kind==PlayerActionKind.FuseCards)
            {
                // Same subject, same predicted transform, a strict subset of
                // these exact ingredients. This is a candidate, not a theorem:
                // hand space, OnFuse effects and timing can still favor bulk.
                var obj=fuse.First(x=>x.j==offer);
                if(obj.y>0)slim=fuse.Where(x=>x.y==obj.y && x.x.Subject==current.Subject &&
                         x.x.Materials.Count<current.Materials.Count &&
                         x.x.Materials.All(m=>current.Materials.Contains(m)))
                       .OrderBy(x=>x.x.Materials.Count).Select(x=>x.j).FirstOrDefault(-1);
                if(slim>=0)_cheaper++;
            }
            if(_charter)
            {
                int use=ix.FirstOrDefault(j=>actions[j].Kind==PlayerActionKind.PlayCard && Id(actions[j].Subject)==plan.Result,-1);
                if(use>=0)return Issued(use,"cash-assembly",out reason);
                if(hand.Any(h=>Id(h)==plan.Result))continue;
                int close=fuse.Where(x=>x.y==plan.Result).OrderBy(x=>x.x.Materials.Count).Select(x=>x.j).FirstOrDefault(-1);
                if(close>=0){_complete++;return Issued(close,"finish-assembly",out reason);}
            }
            if(enemy.Board.Sum(x=>(long)Math.Max(0,x.Attack))>=me.Leader.Life)
            {_cancel++;continue;}
            if(!_charter)
            {
                if(slim>=0)return Issued(slim,"spare-inputs",out reason);
                continue;
            }
            var held=pending.Select(c=>c==plan.Host?hosts.FirstOrDefault():hand.FirstOrDefault(h=>Id(h)==c))
                        .Where(h=>h!=null).Select(h=>h.EntityId).ToHashSet();
            var stage=hand.Where(x=>plan.Factory.Contains(Id(x))).ToList();
            int loose=hand.Count(x=>plan.Raw.Contains(Id(x)));
            _raw=Math.Max(_raw,loose);_prepared=Math.Max(_prepared,stage.Count);
            int producers=hand.Sum(x=>plan.Sources.GetValueOrDefault(Id(x)));
            var remaining=w.OwnVisibleLedger().ToArray();
            // No draw-order inspection. Supply in a visible construction is
            // an opportunity only; neither arrival nor survival is assumed.
            bool viable=loose!=0 || producers!=0 || stage.Count>=2 ||
                remaining.All(z=>z.Known) && remaining.Any(z=>z.Remaining>0 && plan.Sources.ContainsKey(z.Card));
            if(!viable || (cardinality==0 && stage.Count==0 && loose<2 && producers==0))
            {continue;}

            var upgrades=fuse.Where(x=>missing.Contains(x.y) && !Spends(x.x,held)).ToArray();
            if(upgrades.Length>0)
            {
                // Preserve earlier milestones. Prefer a valid low-loss menu;
                // retain control's selected result on genuinely equal merit.
                int j=upgrades.OrderBy(x=>x.x.Materials.Count(h=>plan.Factory.Contains(Id(h))))
                    .ThenBy(x=>_saver?x.x.Materials.Count:0).ThenBy(x=>x.j==offer?0:1)
                    .ThenBy(x=>x.y==plan.Host?0:1).First().j;
                return Issued(j,"new-ingredient",out reason);
            }
            // Form a missing intermediate. Do not merge two material lots
            // into a duplicate if an idle factory can use the lot next turn.
            var factory=fuse.Where(x=>plan.Factory.Contains(x.y)&&!Spends(x.x,held)).ToArray();
            if(factory.Length>0 && stage.Count<missing.Count && (stage.Count==0 || loose>2))
            {
                int j=factory.OrderBy(x=>_saver?x.x.Materials.Count:0).ThenBy(x=>x.j==offer?0:1).First().j;
                return Issued(j,"build-station",out reason);
            }
            // A ready immediate copy can use an ingredient without consuming it.
            if(_catalog.Copies.ContainsKey(Id(current.Subject)) && current.Kind is PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve)
                continue;
            if(me.Hand.Count>=s.Rules.MaxHandSize && !Spends(current,held))continue;
            var supplier=ix.Where(i=>actions[i].Kind==PlayerActionKind.PlayCard &&
                        !Spends(actions[i],held) && plan.Sources.GetValueOrDefault(Id(actions[i].Subject))>0 &&
                        plan.Sources[Id(actions[i].Subject)]<=s.Rules.MaxHandSize-me.Hand.Count+1)
                        .OrderByDescending(i=>plan.Sources[Id(actions[i].Subject)]).ThenBy(i=>i==offer?0:1).FirstOrDefault(-1);
            if(supplier>=0 && (current.Kind==PlayerActionKind.EndTurn || Spends(current,held) ||
                current.Kind==PlayerActionKind.FuseCards || stage.Count==0 && cardinality==0 && loose<2))
                return Issued(supplier,"fund-assembly",out reason);
            foreach(var h in stage.Take(missing.Count))held.Add(h.EntityId);
            if(held.Count>0 && Spends(current,held))
            {
                var safe=actions.Where(x=>!Spends(x,held) && x.Kind!=PlayerActionKind.UseExtraPp &&
                       !(x.Kind==PlayerActionKind.FuseCards && plan.Raw.Contains(Id(x.Subject)))).ToList();
                if(safe.Count!=0)
                    return Issued(actions.IndexOf(safe[V9Guide.PickGreedyPublicAction(w.Runner,safe)]),"reserve-assembly",out reason);
            }
            if(slim>=0)return Issued(slim,"spare-inputs",out reason);
        }
        return -1;
    }
    public object Trace()=>new{lean=_saver,staged=_charter,recipes=_plans.Count,
          producers=_plans.Sum(x=>x.Sources.Count),offered=_offered,subset=_cheaper,cancel=_cancel,
          maxDistinct=_seen,maxRaw=_raw,maxStaged=_prepared,two=_pair,all=_all,final=_complete,
          holding=_done,issued=_issued,frontier=_frontiers.Select(z=>new[]{z.Turn,z.Cardinality}).ToArray()};
}
