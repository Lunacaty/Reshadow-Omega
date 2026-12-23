using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Serialization;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

// A hypothesis generator, not an evaluation function. The public relation
// identifies what to delay *trying*. No action is rewarded, ruled out in
// the actor, or even nominated until the counterfactual witness passes.
internal sealed class V9Opportunity
{
    private sealed class Role
    {
        public readonly HashSet<string> Writes=new(),Reads=new();
        public bool Goal,Replica,Replaces,Deferred,Enters,Changes,Material,Draw;
    }
    private readonly Dictionary<int,Role> _role=new();
    private readonly V9Debt.Atlas _atlas;
    public V9Opportunity(V9RuleGraph graph,bool measureCapacity=false)
    {
        if(measureCapacity)_atlas=new V9Debt.Atlas(graph);
        foreach(var (key,ops)in graph.OperatorsByCardId)
        {
            var r=_role[key]=new Role();
            foreach(var op in ops)
            {
                if(op.IsCoreEngineRule || op.GrantTemplate!=null || op.IsAlternateForm)continue;
                r.Goal|=op.TerminalModes.Any(m=>m!=V9TerminalMode.SurvivalTurnEnd);
                r.Replaces|=op.ReplacedDeckNames.Count>0;
                r.Material|=op.HasFuse || op.FuseBranches.Count>0;
                foreach(var edge in op.Edges)
                {
                    var v=edge.Variable;
                    if(v.Scope!=ZoneScope.Self)continue;
                    if(v.Domain=="counter" && !v.IsEntityScoped && v.Key!="pp")
                    {
                        var name=V9RuleGraph.VarLookupKey(v);
                        if(edge.Kind==V9DependencyEdgeKind.Write)r.Writes.Add(name);
                        if(edge.Kind==V9DependencyEdgeKind.Read)r.Reads.Add(name);
                    }
                    if(edge.Kind!=V9DependencyEdgeKind.Write)continue;
                    r.Replica|=edge.FieldPath is "board.spawn_copy" or "hand.spawn_copy";
                    r.Deferred|=v.Domain=="turn" && v.Key=="extra_turns" ||
                                v.Domain=="counter" && v.Key=="pp";
                    r.Draw|=edge.FieldPath=="self.draw";
                    r.Enters|=v.Domain=="zone" && v.Key=="board_follower";
                    r.Changes|=v.Domain=="stat" && v.Key=="attack";
                }
            }
        }
    }

    // Shallow type links only allocate the two probes. A false link, e.g.
    // a replica effect requiring a particular trait, must still pass the
    // exact run, actual expenditure, and single-instance omission checks.
    private static string Link(Role a,Role b)
    {
        if(a==null||b==null)return null;
        static string Read(Role pay,Role asset)
        {
            if(pay.Goal && pay.Reads.Overlaps(asset.Writes))return "reads-write";
            if(pay.Replaces && (asset.Deferred||asset.Draw))return "new-pool";
            if(pay.Replica && (asset.Enters||asset.Material))return "copy-source";
            if(pay.Changes && asset.Enters)return "stat-source";
            return null;
        }
        return Read(a,b)??Read(b,a);
    }

    // Training exploration only. Measure potential in the sampled future,
    // never import a live deck, position in a rival hand or the game RNG.
    // Count compatible physical pairs only once. Affordability is necessary,
    // not sufficient: actual play and victory are left to the real engine.
    internal string[] Account(BattleState st,int us)
    {
        var hand=st.Players[us].Hand;
        var names=new List<string>();
        int pp=st.ReadCounter(us,st.Schema.Counter("pp"))+st.Players[us].BonusPp;
        for(int i=0;i<hand.Count;i++)
        {
            var a=hand[i];if(a.Def==null)continue;
            int cost=Math.Max(0,st.EffectiveCost(a));
            if(cost>pp)continue;
            var left=_role.GetValueOrDefault(a.Def.CardId);
            for(int j=i+1;j<hand.Count;j++)
            {
                var b=hand[j];if(b.Def==null || cost+Math.Max(0,st.EffectiveCost(b))>pp)continue;
                var right=_role.GetValueOrDefault(b.Def.CardId);
                var key=Link(left,right);
                if(key!=null)names.Add(key);
            }
        }
        if(_atlas!=null)
        {
            // A hypothetical resource ceiling is a reason to open a fork,
            // never a target. Count each real copy once. Do not hypothesize
            // an additional draw beyond the actual sampled next hand.
            var pool=hand.Select((c,i)=>new V9Debt.Atlas.Unit(
                _atlas.Faces.GetValueOrDefault(c.Def?.CardId??0),Math.Max(0,st.EffectiveCost(c)),i))
                .Where(x=>x.F!=null).ToList();
            var them=st.Players[1-us];
            if(pool.Any(x=>x.F.Strike>=0) &&
               !them.Board.Any(x=>st.HasEffectiveKeyword(x,st.Schema.Keyword("ward"))) &&
               !st.HasEffectiveKeyword(them.Leader,st.Schema.Keyword("barrier")) &&
               !st.HasEffectiveKeyword(them.Leader,st.Schema.Keyword("immune_damage")))
            {
                var q=V9Debt.Atlas.Capacity(pool,pp,st.Rules.MaxBoardSize-st.Players[us].Board.Count,
                    st.ReadCounter(us,st.Schema.Counter("combo")),null);
                if(q.Steps>0)names.AddRange(Enumerable.Repeat("scalable-strike",Math.Clamp(q.Damage,0,50)));
            }
        }
        return names.ToArray();
    }

    internal sealed record Item(int Entity,int Serial,int Face)
    {
        internal bool Is(RuntimeEntity e)=>e!=null && e.EntityId==Entity && e.EntrySerial==Serial && e.Def.CardId==Face;
        internal bool Uses(PlayerAction a)=>
            ((a.Kind is PlayerActionKind.PlayCard or PlayerActionKind.FuseCards)&&Is(a.Subject)) ||
            a.Materials?.Any(Is)==true;
    }
    internal sealed class Option
    {
        public string Role{get;init;}
        public int Costs{get;init;}
        public int Count=>Tracked.Length;
        public int PublicRemainder{get;init;}
        public int Alternatives{get;init;}
        public int Epoch{get;init;}
        [JsonIgnore] internal Item[] Tracked{get;init;}
        internal bool Allows(PlayerAction a)=>!Tracked.Any(x=>x.Uses(a));
        internal bool Intact(V9MatchWorld w)
        {
            var me=w.State.Players[w.CurrentActor];
            return me.ReplacedDeckEpoch==Epoch && Tracked.All(x=>me.Hand.Any(x.Is));
        }
    }
    internal IEnumerable<Option> Proposals(V9MatchWorld w,PlayerAction current)
    {
        var me=w.State.Players[w.CurrentActor];
        var hand=me.Hand.Where(x=>x.Def!=null).ToList();
        // Recompute from the current public ledger including replacement
        // epoch; never count generated names against the initial deck.
        var remain=w.OwnVisibleLedger().ToArray();
        if(remain.Any(x=>!x.Known))yield break;
        int next=Math.Min(w.State.Rules.MaxPpCap,w.State.ReadCounter(w.CurrentActor,w.State.Schema.Counter("max_pp"))+1);
        Item Id(RuntimeEntity e)=>new(e.EntityId,e.EntrySerial,e.Def.CardId);
        int Cost(RuntimeEntity e)=>Math.Max(0,w.State.EffectiveCost(e));
        Role Face(RuntimeEntity e)=>_role.GetValueOrDefault(e.Def.CardId);
        // Up to two probes: one physical instance, then a second resource
        // with a printed interaction or another affordable copy. No same-face
        // substitution is presumed; printed copies are context only.
        var paid=hand.Where(x=>Id(x).Uses(current)).OrderBy(Cost).ToArray();
        if(paid.Length==0)yield break;
        var first=paid[0];
        Option Plan(string link,params RuntimeEntity[] xs)
        {
            var keys=xs.Select(x=>x.Def.CardId).ToHashSet();
            return new Option{Role=link,Epoch=me.ReplacedDeckEpoch,Costs=xs.Sum(Cost),
                Alternatives=hand.Count(x=>keys.Contains(x.Def.CardId) && !xs.Contains(x)),
                PublicRemainder=remain.Where(x=>keys.Contains(x.Card)).Sum(x=>x.Remaining),
                Tracked=xs.Select(Id).ToArray()};
        }
        var companions=hand.Where(x=>x!=first && Cost(x)+Cost(first)<=next)
            .Select(x=>(card:x,role:Link(Face(x),Face(first))??(x.Def.CardId==first.Def.CardId?"copy":null)))
            .Where(x=>x.role!=null).OrderBy(x=>Cost(x.card)).ToArray();
        yield return Plan(companions.Length==0?"use-later":companions[0].role,first);
        if(companions.Length>0)yield return Plan(companions[0].role,first,companions[0].card);
    }
}
