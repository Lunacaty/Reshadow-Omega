using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

/// <summary>Per-rule-graph immutable lookups. These carry no live state, card
/// strategy or search results. A grant is never a writer until actually bound
/// to an owned visible instance. An alternate face is a separate program.</summary>
internal sealed class V9SolverPrograms
{
    private static readonly ConditionalWeakTable<V9RuleGraph,V9SolverPrograms> Cache=new();
    internal static V9SolverPrograms For(V9RuleGraph g)=>Cache.GetValue(g,static x=>new(x));
    private readonly Dictionary<string,V9RuleOperator> _core=new(StringComparer.Ordinal);
    private readonly Dictionary<CardDef,V9RuleOperator> _alternate=new(ReferenceEqualityComparer.Instance);
    private readonly HashSet<CardDef> _faces=new(ReferenceEqualityComparer.Instance);
    private readonly Dictionary<int,V9RuleOperator> _printed=new();
    private readonly Dictionary<(TriggerSpec,IReadOnlyList<EffectNode>),V9RuleOperator> _grants=new();
    internal V9RuleOperator Core(string name)=>_core.GetValueOrDefault(name);
    internal bool IsAlternate(CardDef face)=>face!=null && _faces.Contains(face);
    internal V9RuleOperator Activation(SymbolicEntityState e)
        => e.HasLiveActivationBinding ? e.LiveActivation : _printed.GetValueOrDefault(e.CardId);

    private readonly HashSet<int> _boost = new();
    private readonly Dictionary<int, int> _boostPrice = new();
    private readonly Dictionary<int, LeaveFee[]> _leavePrice = new();
    internal readonly record struct LeaveFee(ZoneScope Side, CardKind? Kind, int Delta);

    // Compile only unconditional, permanent changes to the observer's OWN
    // price. An edge mentioning a price and spellboost is not such a program.
    // Unknown predicates, granted powers and capped watches stay with the VM.
    private static bool Always(BoolExpr b)=>b is null or ConstBoolExpr {Value:true};
    private void CompileHandRules(int id, CardDef def)
    {
        if (TurnRunner.ReadsSpellboost(def)) _boost.Add(id);
        foreach(var a in def.Abilities ?? Array.Empty<AbilityDef>())
        {
            if(a?.Trigger is not { } t || t.MaxTriggersPerTurn!=0 || t.SecondaryFilter!=null ||
               t.ManualEvolveOnly || t.DuringTurn==TurnOwnerScope.Opponent ||
               a.Costs?.Count>0 || !Always(a.Condition) || a.Body is not {Count:1} ||
               a.Body[0] is not ModifyCostNode { Op:CostModOp.Add, Duration:DurationKind.Permanent,
                   Target:{SourceKind:TargetSourceKind.Slot,Slot:TargetSpec.SlotSelf},
                   Value:{Op:NumOp.Const} amount } m || !Always(m.If))continue;
            if (t.Event==CoreEvent.OnSpellboost && t.SubjectFilter==null)
            {
                _boostPrice[id]=_boostPrice.GetValueOrDefault(id)+amount.Value;
                continue;
            }
            if (t.Event!=CoreEvent.OnLeaveField || t.ActiveZone!=ActiveZoneScope.Hand ||
                t.SubjectFilter is not { SourceKind:TargetSourceKind.Zone,Zone:ZoneRef.Board } f ||
                f.CardId>0 || !string.IsNullOrEmpty(f.CardName) || f.IncludeLeader || f.DuplicatesOnly ||
                f.History!=HistoryScope.None || f.DistinctByName || f.TopN>0)continue;
            CardKind? kind=null;
            if(!Always(f.Where))
            {
                if(f.Where is not HasKindExpr {Of:{SourceKind:TargetSourceKind.Slot,Slot:TargetSpec.SlotItem}} k)continue;
                kind=k.Kind;
            }
            var next=new LeaveFee(f.Owner,kind,amount.Value);
            _leavePrice[id]=_leavePrice.TryGetValue(id,out var list)?list.Append(next).ToArray():new[]{next};
        }
    }
    internal bool Receives(int id)=>_boost.Contains(id);
    internal int BoostPrice(int id)=>_boostPrice.GetValueOrDefault(id);
    internal LeaveFee[] Leave(int id)=>_leavePrice.GetValueOrDefault(id);
    internal bool TracksHandPrice(int id)=>_leavePrice.ContainsKey(id) || _boostPrice.ContainsKey(id);

    private V9SolverPrograms(V9RuleGraph graph)
    {
        foreach (var (id,def) in graph.CompiledCards) CompileHandRules(id,def);
        foreach(var op in graph.Operators)
        {
            if(op.IsCoreEngineRule || op.OperatorId.StartsWith("core:",StringComparison.Ordinal))
                _core.TryAdd(op.OperatorId,op);
            if(op.AlternateTemplate!=null) _faces.Add(op.AlternateTemplate);
            if(op.ActionKind!=PlayerActionKind.EngageAmulet) continue;
            if(op.GrantTemplate is { } grant)
                _grants.TryAdd((grant.Trigger,grant.Body),op);
            else if(op.AlternateTemplate is { } alt) _alternate.TryAdd(alt,op);
            else if(!op.IsAlternateForm) _printed.TryAdd(op.CardId,op);
        }
    }

    internal V9RuleOperator Bind(BattleState state,RuntimeEntity host)
    {
        if(host?.Def==null || host.IsSilenced) return null;
        var printed=IsAlternate(host.Def)?_alternate.GetValueOrDefault(host.Def):_printed.GetValueOrDefault(host.Def.CardId);
        V9RuleOperator first=null;
        List<AbilityDef> live=null;
        List<string> ids=null;
        int index=0;
        foreach(var a in host.Def.Abilities??Array.Empty<AbilityDef>())
        {
            if(a?.Trigger?.Event!=CoreEvent.OnEngage) continue;
            int i=index++;
            if(host.IsAbilityLost(a)) continue;
            if(printed==null || i>=printed.ExpandedAbilities.Count) return null;
            first??=printed;
            (live??=new()).Add(printed.ExpandedAbilities[i]);
            (ids??=new()).Add(printed.OperatorId+"#"+i);
        }
        foreach(var (owner,ability) in state.GrantedAbilities)
        {
            if(owner!=host || ability?.Trigger?.Event!=CoreEvent.OnEngage || host.IsAbilityLost(ability)) continue;
            if(!_grants.TryGetValue((ability.Trigger,ability.Body),out var grant)) return null;
            first??=grant;
            (live??=new()).AddRange(grant.ExpandedAbilities);
            (ids??=new()).Add(grant.OperatorId);
        }
        if(first==null) return null;
        if(first==printed && ids.Count==index && live.Count==printed.ExpandedAbilities.Count &&
           live.SequenceEqual(printed.ExpandedAbilities)) return printed;
        if(first!=printed && ids.Count==1) return first;
        return first with { OperatorId=string.Join("|",ids),ExpandedAbilities=live.ToArray() };
    }

    // TurnRunner.CanEngageAmulet selects the first non-lost printed or granted
    // trigger. Its UsePp amount is unrelated to the hand cost of that card.
    internal static int Fee(V9RuleOperator op)
    {
        int pp=0;
        var active=op?.ExpandedAbilities.FirstOrDefault(a=>a?.Trigger?.Event==CoreEvent.OnEngage);
        if(active==null) return int.MaxValue;
        foreach(var price in active.Costs??Array.Empty<CostSpec>())
            if(price.Kind==CostKind.UsePp && price.Amount?.Op==NumOp.Const) pp=price.Amount.Value;
        return Math.Max(0,pp);
    }
}
