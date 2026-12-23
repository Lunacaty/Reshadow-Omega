using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

internal static class V9LiveEvidence
{
    // Fixed vocabulary of semantic traits, not CardIds or SymbolRegistry allocation order.
    private static readonly string[] Traits={"安纳提玛","财宝","创造物","海洋","巨像","雷维翁","猎境者",
        "鲁米那斯","玛纳利亚","侵蚀者","人偶","士兵","式神","弑灭者","土之印","亡者","妖精","证据"};
    internal static void Live(BattleState state,RuntimeEntity e,Span<float> x)
    {
        var sc=state.Schema;
        if(e.Zone==ZoneRef.Board)
        {
            int rank=1;
            // Rank only current public occupants, not the internal serial of past entries.
            foreach(var p in state.Players) foreach(var b in p.Board)
                if(b.BoardEntryOrder<e.BoardEntryOrder) rank++;
            x[90]=rank/10f;
        }
        x[91]=state.ReadEntityCounter(e,sc.Counter("skybound_gauge"))/15f;
        x[92]=e.KeywordValues.GetValueOrDefault(sc.Keyword("damage_taken_bonus"))/10f;
        x[93]=state.HasEffectiveKeyword(e,sc.Keyword("ignores ward")) ? 1 : 0;
        x[94]=state.ReadEntityCounter(e,sc.Counter("union_burst_gauge"))/15f;
        foreach(var tr in e.Traits)
        {
            int k=Array.IndexOf(Traits,tr.Name);
            x[k<0?114:96+k]=1;
        }
    }

    // Mirrors TurnRunner.FindEngageAbility: printed, then first non-lost granted trigger.
    internal static AbilityDef EngageGrant(RuntimeEntity e,IReadOnlyList<(RuntimeEntity e,AbilityDef ab)> grants)
    {
        if(e==null || e.Def?.Abilities?.Any(a=>a?.Trigger?.Event==CoreEvent.OnEngage && !e.IsAbilityLost(a))==true) return null;
        for(int i=0;i<grants.Count;i++)
        {
            var (host,ab)=grants[i];
            if(host==e && ab?.Trigger?.Event==CoreEvent.OnEngage && !e.IsAbilityLost(ab)) return ab;
        }
        return null;
    }
    internal readonly record struct Attached(int Rule,int Local,bool Own,int Type,
        TemporaryModifier Modifier=null,AbilityDef Grant=null,int Ordinal=0,int CasterSign=0)
    {
        internal void Write(Span<float> x)
        {
            x[Type]=1; x[15]=(Local+1)/32f; x[7]=Own ? 1 : -1;
            x[124]=(Ordinal+1)/16f;
            if(Modifier is { } m)
            {
                x[16]=m.Attack/10f; x[18]=m.Life/10f;
                x[20]=((int)m.Duration+1)/10f; x[21]=m.ExpiresAtOwnTurn/12f;
                x[22]=m.IsKeywordGrant?1:0; x[23]=m.IsCostMod?1:0;
                x[24]=m.IsCounterMod?1:0; x[25]=m.IsStatSet?1:0;
                x[26]=m.SetAttack?1:0; x[27]=m.SetLife?1:0;
                x[28]=m.PrevMaxLife/20f; x[29]=m.WasEvolved?1:0;
                x[30]=CasterSign;
                x[31]=m.Cost/10f; x[32]=m.CounterDelta/10f;
                if(m.IsKeywordGrant) x[33]=(1+Array.IndexOf(GameSchema.BuiltinKeywords,m.Keyword.Name))/64f;
                if(m.IsCounterMod) x[34]=(1+Array.FindIndex(GameSchema.BuiltinCounterDefs,k=>k.name==m.Counter.Name))/128f;
                x[123]=m.IsKeywordGrant && x[33]==0 || m.IsCounterMod && x[34]==0 ? 1 : 0;
            }
            else
            {
                x[123]=Rule<0?1:0;
                if(Grant?.Trigger is { } t)
                {
                    x[20]=((int)t.Event+1)/64f; x[21]=((int)t.ActiveZone+1)/8f;
                    x[22]=t.MaxTriggersPerTurn/4f;
                    x[23]=Grant.ExpiresAtOwnTurn/12f;
                    x[24]=Grant.DamageChargesRemaining/10f;
                }
            }
        }
    }
    internal static List<Attached> Attach(List<(RuntimeEntity Ent,int ZoneCode,bool IsSelf)> visible,
        IReadOnlyList<(RuntimeEntity e,AbilityDef ab)> grants,V9SeatTracker tracker,V9RuleGraphIndex index)
    {
        var rows=new List<Attached>();
        foreach(var (entity,zone,own) in visible)
        {
            // A transient target prompt exposes the face, not hidden attachments.
            if(!own && entity.Zone is not (ZoneRef.Board or ZoneRef.Leader or ZoneRef.CrestArea)) continue;
            if(zone==6) continue;
            int local=tracker.GetOrAllocateLocalRef(entity).Ref;
            int n=0;
            foreach(var m in entity.TempModifiers)
                rows.Add(new(-1,local,own,115,Modifier:m,Ordinal:n++,CasterSign:m.CasterPlayerId is 0 or 1 ? (m.CasterPlayerId==tracker.Seat?1:-1) : 0));
            n=0;
            for(int i=0;i<grants.Count;i++)
            {
                var (e,ab)=grants[i];
                if(e==entity && ab!=null && !entity.IsAbilityLost(ab))
                    rows.Add(new(index.GetGrantRule(ab),local,own,116,Grant:ab,Ordinal:n++));
            }
            if(own && entity.Zone==ZoneRef.Hand && entity.FusedKinds.Count!=0)
                foreach(int rule in entity.FusedKinds.Select(index.GetPlayRule).Order())
                    rows.Add(new(rule,local,true,117));
        }
        return rows;
    }
}
