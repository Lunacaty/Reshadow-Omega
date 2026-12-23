using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.KernelV3.Battle;
namespace ShadowverseFan.DeckSearch.V9;

// Compile the first three resource interactions of the wincondition prototype
// from the kernel, not names, deck labels or decimal card ids. Missing
// expressions are not guessed. This class has no live game or random tape.
internal sealed class V9AxisCatalog
{
    internal readonly V9RuleGraph Graph;
    internal readonly V9Debt.Atlas Scale;
    internal readonly HashSet<int> Replace=new(),Refresh=new(),Products=new();
    internal sealed record Copy(int Source,CoreEvent Trigger,TargetSpec Filter);
    internal readonly Dictionary<int,List<Copy>> Copies=new();
    public int Skipped;
    public V9AxisCatalog(V9RuleGraph graph)
    {
        Graph=graph;Scale=new V9Debt.Atlas(graph);
        foreach(var op in graph.Operators)
        {
            if(op.IsCoreEngineRule || op.IsAlternateForm || op.GrantTemplate!=null)continue;
            foreach(var f in op.FuseBranches)
                if(f.TargetCardId>0 && f.TargetCardId!=op.CardId)Products.Add(f.TargetCardId);
            foreach(var ab in op.ExpandedAbilities)
            {
                if(ab.Trigger==null || ab.Body==null)continue;
                var trigger=ab.Trigger.Event;
                if(trigger is not (CoreEvent.OnPlay or CoreEvent.OnEvolve or CoreEvent.OnSuperEvolve))continue;
                if(trigger==CoreEvent.OnPlay && ab.Condition is null or ConstBoolExpr{Value:true})
                {
                    if(ab.Body.Any(x=>x is ReplaceDeckNode{Owner:ZoneScope.Self} n &&
                        !string.IsNullOrEmpty(n.DeckName)))Replace.Add(op.CardId);
                    bool refresh=ab.Body.Any(x=>x is ModifyCounterNode{ Op:CounterOp.Set,Counter.Name:"pp",
                           Delta:{Op:NumOp.Counter,Counter.Name:"max_pp"}} || x is GrantExtraTurnNode{Owner:ZoneScope.Self});
                    if(refresh && op.Edges.Any(x=>x.FieldPath=="self.draw" &&
                           x.Kind==V9DependencyEdgeKind.Write))Refresh.Add(op.CardId);
                }
                var bindings=new Dictionary<string,TargetSpec>();
                foreach(var node in ab.Body)
                {
                    if(node is SelectTargetNode s && !string.IsNullOrEmpty(s.OutSlot))
                        bindings[s.OutSlot]=s.Target;
                    if(node is not SpawnCardNode {SourceKind:CardSourceKind.CopyOfTarget,
                        ToOwner:ZoneScope.Self,ToZone:ZoneRef.Board} copy || copy.CopyFrom==null)continue;
                    var from=copy.CopyFrom;
                    var demand=from.SourceKind==TargetSourceKind.Slot ? bindings.GetValueOrDefault(from.Slot) : from;
                    if(demand==null || demand.Zone!=ZoneRef.Hand || demand.Owner!=ZoneScope.Self ||
                       demand.History!=HistoryScope.None || demand.TopN!=0 || demand.DuplicatesOnly ||
                       demand.CardId>0 || !string.IsNullOrEmpty(demand.CardName) || !Supports(demand.Where))
                    {Skipped++;continue;}
                    if(!Copies.TryGetValue(op.CardId,out var cs))Copies[op.CardId]=cs=new();
                    if(!cs.Any(z=>z.Trigger==trigger && ReferenceEquals(z.Filter,demand)))
                        cs.Add(new Copy(op.CardId,trigger,demand));
                }
            }
        }
        // Resolve recipes whose material card is itself a generated form.
        // Every intermediate product still needs a legal live fusion to exist.
        Products.RemoveWhere(id=>!graph.CompiledCards.ContainsKey(id));
    }
    private static bool Item(TargetSpec t)=>t==null ||
        t.SourceKind==TargetSourceKind.Slot && t.Slot==TargetSpec.SlotItem;
    private static bool Supports(BoolExpr e)=>e switch{
        null or ConstBoolExpr=>true,
        AndExpr a=>a.Items.All(Supports),OrExpr o=>o.Items.All(Supports),
        NotExpr n=>Supports(n.Inner),
        HasTraitExpr tr=>Item(tr.Of),HasKindExpr k=>Item(k.Of),
        CompareExpr{Left:{Op:NumOp.Property,Stat:StatKey.Cost or StatKey.BaseCost} l,
                    Right:{Op:NumOp.Const}}=>Item(l.Of),
        _=>false};
    // A static, printed-product prefilter only. The actual current hand is
    // checked again by VmEval (effective cost and live traits) and actual menu.
    private static bool Printed(BoolExpr e,CardDef def)=>e switch{
        null=>true,ConstBoolExpr v=>v.Value,
        AndExpr a=>a.Items.All(z=>Printed(z,def)), OrExpr o=>o.Items.Any(z=>Printed(z,def)),
        NotExpr n=>!Printed(n.Inner,def),
        HasTraitExpr tr=>def.Traits?.Contains(tr.Trait)==true,HasKindExpr k=>def.Kind==k.Kind,
        CompareExpr c=>c.Op switch{
          CompareOp.Le=>def.BaseCost<=c.Right.Value,CompareOp.Lt=>def.BaseCost<c.Right.Value,
          CompareOp.Ge=>def.BaseCost>=c.Right.Value,CompareOp.Gt=>def.BaseCost>c.Right.Value,
          CompareOp.Eq=>def.BaseCost==c.Right.Value,CompareOp.Ne=>def.BaseCost!=c.Right.Value,_=>false},
        _=>false};
    internal bool MayCopy(Copy use,int product)=>Products.Contains(product) &&
        Graph.CompiledCards.TryGetValue(product,out var face) && Printed(use.Filter.Where,face);
    internal List<RuntimeEntity> Live(Copy use,BattleState st,int seat)
    {
        // An allow-listed positive copy predicate over the owner's hand.
        // No random choice or other zones in this query.
        var demand=new TargetSpec{Owner=ZoneScope.Self,Zone=ZoneRef.Hand,Mode=SelectMode.All,
            SourceKind=TargetSourceKind.Zone,Where=use.Filter.Where};
        return new VmEval(st).Resolve(demand,new VmScope{Controller=seat,Owner=ZoneScope.Self})
            .Where(x=>x.Def!=null && Products.Contains(x.Def.CardId)).ToList();
    }
    internal int Product(PlayerAction a,BattleState s)
    {
        if(a.Kind!=PlayerActionKind.FuseCards || a.Subject?.Def==null || a.Materials==null)return -1;
        var x=a.Subject;
        int id=Graph.PredictFuseProductCardId(x.Def,x.Counters.GetValueOrDefault(s.Schema.Counter("fuse_count")),
            x.Counters.GetValueOrDefault(s.Schema.Counter("fuse_cost")),x.FusedKinds,
            a.Materials.Select(h=>h.Def).ToArray(),a.Materials.Sum(h=>h.Cost));
        return Products.Contains(id) && id!=x.Def.CardId?id:-1;
    }
    public object Report()=>new{scaled=Scale.Terminals,generators=Scale.Pumps,replace=Replace.Count,
        refresh=Refresh.Count,products=Products.Count,copiers=Copies.Count,
        compatible=Copies.Values.SelectMany(c=>c).Count(u=>Products.Any(k=>MayCopy(u,k))),skipped=Skipped};
}
